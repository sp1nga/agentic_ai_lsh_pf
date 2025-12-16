"""
FAISS Server - Ephemeral RAG 벡터 검색 서버
Docker 배포용 FastAPI 서버
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from apscheduler.schedulers.background import BackgroundScheduler
from minio import Minio
from couchbase.cluster import Cluster
from couchbase.options import ClusterOptions
from couchbase.auth import PasswordAuthenticator
import faiss
import numpy as np
import json
import time
import os
import tempfile
import logging

# ─────────────────────────────────────
# 로깅 설정
# ─────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────
# 환경 변수
# ─────────────────────────────────────
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "192.168.10.226:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "rag-storage")

COUCHBASE_HOST = os.getenv("COUCHBASE_HOST", "192.168.10.226")
COUCHBASE_USER = os.getenv("COUCHBASE_USER", "Administrator")
COUCHBASE_PASSWORD = os.getenv("COUCHBASE_PASSWORD", "corners1234")
COUCHBASE_BUCKET = os.getenv("COUCHBASE_BUCKET", "app_db")

# ─────────────────────────────────────
# 클라이언트 초기화
# ─────────────────────────────────────
app = FastAPI(title="FAISS Server", version="1.0")

# MinIO 클라이언트
minio_client = Minio(
    MINIO_ENDPOINT,
    access_key=MINIO_ACCESS_KEY,
    secret_key=MINIO_SECRET_KEY,
    secure=False
)

# Couchbase 클라이언트
try:
    cluster = Cluster(
        f"couchbase://{COUCHBASE_HOST}",
        ClusterOptions(PasswordAuthenticator(COUCHBASE_USER, COUCHBASE_PASSWORD))
    )
    bucket = cluster.bucket(COUCHBASE_BUCKET)
    scope = bucket.scope("agentic_app")
    filesearch_collection = scope.collection("filesearch")
    logger.info("✅ Couchbase 연결 성공 (agentic_app.filesearch)")
except Exception as e:
    logger.error(f"❌ Couchbase 연결 실패: {e}")
    filesearch_collection = None

# ─────────────────────────────────────
# 인메모리 인덱스 저장소
# ─────────────────────────────────────
active_indexes: Dict[str, Dict[str, Any]] = {}

# ─────────────────────────────────────
# Pydantic 모델
# ─────────────────────────────────────
class CreateIndexRequest(BaseModel):
    epid: str  # user_id__task_id
    embeddings: List[List[float]]
    chunks: List[Dict[str, Any]]
    ttl_seconds: int = 86400  # 기본 24시간

class SearchRequest(BaseModel):
    epid: str
    query_vector: List[float]
    top_k: int = 5

class SearchResult(BaseModel):
    chunk_id: int
    score: float
    text: str
    metadata: Dict[str, Any]

# ─────────────────────────────────────
# TTL 자동 삭제 스케줄러
# ─────────────────────────────────────
def cleanup_expired_indexes():
    """TTL 만료된 인덱스 자동 삭제 (1시간마다 실행)"""
    now = time.time()
    expired = []
    
    for epid, data in list(active_indexes.items()):
        if now > data["expiration_at"]:
            expired.append(epid)
    
    for epid in expired:
        try:
            # 1. 메모리에서 삭제
            del active_indexes[epid]
            logger.info(f"🗑️ 메모리에서 삭제: {epid}")
            
            # 2. MinIO에서 삭제
            try:
                minio_client.remove_object(MINIO_BUCKET, f"indexes/{epid}/index.faiss")
                minio_client.remove_object(MINIO_BUCKET, f"indexes/{epid}/chunks.json")
                logger.info(f"🗑️ MinIO에서 삭제: {epid}")
            except Exception as e:
                logger.warning(f"MinIO 삭제 실패 (무시): {e}")
            
            # 3. Couchbase 상태 업데이트
            if filesearch_collection:
                try:
                    filesearch_collection.upsert(epid, {"status": "expired", "expired_at": now})
                    logger.info(f"📝 Couchbase 상태 업데이트: {epid} -> expired")
                except Exception as e:
                    logger.warning(f"Couchbase 업데이트 실패 (무시): {e}")
                    
        except Exception as e:
            logger.error(f"❌ 삭제 중 오류: {epid} - {e}")

    if expired:
        logger.info(f"🧹 TTL 정리 완료: {len(expired)}개 삭제됨")

scheduler = BackgroundScheduler()
scheduler.add_job(cleanup_expired_indexes, 'interval', hours=1)

# ─────────────────────────────────────
# API 엔드포인트
# ─────────────────────────────────────
@app.on_event("startup")
async def startup_event():
    """서버 시작 시 스케줄러 시작 및 인덱스 복구"""
    scheduler.start()
    logger.info("🚀 TTL 스케줄러 시작 (1시간 간격)")
    
    # MinIO 버킷 확인/생성
    if not minio_client.bucket_exists(MINIO_BUCKET):
        minio_client.make_bucket(MINIO_BUCKET)
        logger.info(f"📦 MinIO 버킷 생성: {MINIO_BUCKET}")
    
    # TODO: 서버 재시작 시 Couchbase에서 active 인덱스 목록 조회 → MinIO에서 복구
    logger.info("✅ FAISS Server 시작 완료")

@app.on_event("shutdown")
async def shutdown_event():
    scheduler.shutdown()
    logger.info("🛑 스케줄러 종료")

@app.get("/health")
async def health_check():
    """헬스 체크"""
    return {
        "status": "healthy",
        "active_indexes": len(active_indexes),
        "minio_connected": minio_client.bucket_exists(MINIO_BUCKET),
        "couchbase_connected": filesearch_collection is not None
    }

@app.post("/create_index")
async def create_index(request: CreateIndexRequest):
    """인덱스 생성"""
    epid = request.epid
    
    if epid in active_indexes:
        raise HTTPException(status_code=400, detail=f"Index already exists: {epid}")
    
    try:
        # 1. FAISS 인덱스 생성
        embeddings = np.array(request.embeddings, dtype=np.float32)
        
        # L2 정규화 (코사인 유사도용)
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        norms[norms == 0] = 1
        embeddings = embeddings / norms
        
        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)  # Inner Product (코사인 유사도)
        index.add(embeddings)
        
        now = time.time()
        expiration_at = now + request.ttl_seconds
        
        # 2. 메모리에 저장
        active_indexes[epid] = {
            "index": index,
            "chunks": request.chunks,
            "dim": dim,
            "vector_count": len(embeddings),
            "created_at": now,
            "expiration_at": expiration_at
        }
        
        # 3. MinIO에 백업
        with tempfile.TemporaryDirectory() as tmpdir:
            index_path = os.path.join(tmpdir, "index.faiss")
            chunks_path = os.path.join(tmpdir, "chunks.json")
            
            faiss.write_index(index, index_path)
            with open(chunks_path, "w", encoding="utf-8") as f:
                json.dump(request.chunks, f, ensure_ascii=False)
            
            minio_client.fput_object(MINIO_BUCKET, f"indexes/{epid}/index.faiss", index_path)
            minio_client.fput_object(MINIO_BUCKET, f"indexes/{epid}/chunks.json", chunks_path)
        
        logger.info(f"✅ 인덱스 생성 완료: {epid} (벡터 {len(embeddings)}개, TTL {request.ttl_seconds}초)")
        
        # 4. Couchbase 메타데이터 저장
        if filesearch_collection:
            filesearch_collection.upsert(epid, {
                "epid": epid,
                "vector_count": len(embeddings),
                "dim": dim,
                "created_at": now,
                "expiration_at": expiration_at,
                "ttl_seconds": request.ttl_seconds,
                "status": "active",
                "minio_index_path": f"indexes/{epid}/index.faiss",
                "minio_chunks_path": f"indexes/{epid}/chunks.json"
            })
        
        return {
            "success": True,
            "epid": epid,
            "vector_count": len(embeddings),
            "dim": dim,
            "expiration_at": expiration_at
        }
        
    except Exception as e:
        logger.error(f"❌ 인덱스 생성 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search", response_model=List[SearchResult])
async def search(request: SearchRequest):
    """벡터 검색"""
    epid = request.epid
    
    if epid not in active_indexes:
        raise HTTPException(status_code=404, detail=f"Index not found: {epid}")
    
    try:
        data = active_indexes[epid]
        index = data["index"]
        chunks = data["chunks"]
        
        # 쿼리 벡터 정규화
        query_vec = np.array([request.query_vector], dtype=np.float32)
        norm = np.linalg.norm(query_vec)
        if norm > 0:
            query_vec = query_vec / norm
        
        # 검색
        scores, neighbors = index.search(query_vec, request.top_k)
        
        results = []
        for score, idx in zip(scores[0], neighbors[0]):
            if 0 <= idx < len(chunks):
                chunk = chunks[idx]
                results.append(SearchResult(
                    chunk_id=int(idx),
                    score=float(score),
                    text=chunk.get("text", ""),
                    metadata=chunk.get("metadata", {})
                ))
        
        # 마지막 접근 시간 업데이트
        active_indexes[epid]["last_access_at"] = time.time()
        
        logger.info(f"🔍 검색 완료: {epid} (top_k={request.top_k}, 결과 {len(results)}개)")
        return results
        
    except Exception as e:
        logger.error(f"❌ 검색 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/index/{epid}")
async def delete_index(epid: str):
    """인덱스 수동 삭제"""
    if epid not in active_indexes:
        raise HTTPException(status_code=404, detail=f"Index not found: {epid}")
    
    try:
        # 1. 메모리에서 삭제
        del active_indexes[epid]
        
        # 2. MinIO에서 삭제
        try:
            minio_client.remove_object(MINIO_BUCKET, f"indexes/{epid}/index.faiss")
            minio_client.remove_object(MINIO_BUCKET, f"indexes/{epid}/chunks.json")
        except Exception as e:
            logger.warning(f"MinIO 삭제 실패 (무시): {e}")
        
        # 3. Couchbase 상태 업데이트
        if filesearch_collection:
            filesearch_collection.upsert(epid, {"status": "deleted", "deleted_at": time.time()})
        
        logger.info(f"🗑️ 인덱스 삭제 완료: {epid}")
        return {"success": True, "epid": epid}
        
    except Exception as e:
        logger.error(f"❌ 삭제 실패: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/indexes")
async def list_indexes():
    """활성 인덱스 목록"""
    result = []
    for epid, data in active_indexes.items():
        result.append({
            "epid": epid,
            "vector_count": data["vector_count"],
            "dim": data["dim"],
            "created_at": data["created_at"],
            "expiration_at": data["expiration_at"],
            "last_access_at": data.get("last_access_at")
        })
    return result

# ─────────────────────────────────────
# 메인 실행
# ─────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
