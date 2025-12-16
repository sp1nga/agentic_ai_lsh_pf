"""
Filesearch Module - Ephemeral RAG 파일 검색 기능
PDF 업로드 → Docling 청킹 → TEI 임베딩 → FAISS 인덱싱 → 검색
"""

import requests
import json
import os
import tempfile
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# ─────────────────────────────────────
# 환경 변수
# ─────────────────────────────────────
FAISS_SERVER_URL = os.getenv("FAISS_SERVER_URL", "http://192.168.10.226:8002")
TEI_ENDPOINT = os.getenv("TEI_ENDPOINT", "http://192.168.10.226:8001/embed")
HWP_CONVERTER_URL = os.getenv("HWP_CONVERTER_URL", "http://192.168.10.226:8003")

# 지원 파일 형식
SUPPORTED_EXTENSIONS = ['.pdf', '.docx', '.pptx', '.hwp']


# ─────────────────────────────────────
# HWP → PDF 변환 함수
# ─────────────────────────────────────
def convert_hwp_to_pdf(hwp_path: str) -> str:
    """
    HWP 파일을 PDF로 변환 (hwp-converter API 호출)
    
    Returns:
        변환된 PDF 파일 경로
    """
    try:
        with open(hwp_path, "rb") as f:
            response = requests.post(
                f"{HWP_CONVERTER_URL}/convert",
                files={"file": f},
                timeout=120
            )
        
        if response.status_code == 200:
            # PDF를 임시 파일로 저장
            pdf_path = hwp_path.replace(".hwp", ".pdf")
            with open(pdf_path, "wb") as f:
                f.write(response.content)
            logger.info(f"✅ HWP → PDF 변환 완료: {pdf_path}")
            return pdf_path
        else:
            logger.error(f"❌ HWP 변환 실패: {response.text}")
            return None
    except Exception as e:
        logger.error(f"❌ HWP 변환 오류: {e}")
        return None

# ─────────────────────────────────────
# FAISS Server 클라이언트 함수
# ─────────────────────────────────────
def faiss_create_index(epid: str, embeddings: List[List[float]], chunks: List[Dict], ttl_seconds: int = 86400) -> Dict:
    """FAISS Server에 인덱스 생성"""
    try:
        response = requests.post(
            f"{FAISS_SERVER_URL}/create_index",
            json={
                "epid": epid,
                "embeddings": embeddings,
                "chunks": chunks,
                "ttl_seconds": ttl_seconds
            },
            timeout=60
        )
        if response.status_code == 200:
            logger.info(f"✅ FAISS 인덱스 생성 완료: {epid}")
            return response.json()
        else:
            logger.error(f"❌ FAISS 인덱스 생성 실패: {response.text}")
            return {"success": False, "error": response.text}
    except Exception as e:
        logger.error(f"❌ FAISS 서버 연결 오류: {e}")
        return {"success": False, "error": str(e)}


def faiss_search(epid: str, query_vector: List[float], top_k: int = 5) -> List[Dict]:
    """FAISS Server에서 벡터 검색"""
    try:
        response = requests.post(
            f"{FAISS_SERVER_URL}/search",
            json={
                "epid": epid,
                "query_vector": query_vector,
                "top_k": top_k
            },
            timeout=30
        )
        if response.status_code == 200:
            results = response.json()
            logger.info(f"🔍 FAISS 검색 완료: {epid} (결과 {len(results)}개)")
            return results
        else:
            logger.error(f"❌ FAISS 검색 실패: {response.text}")
            return []
    except Exception as e:
        logger.error(f"❌ FAISS 서버 연결 오류: {e}")
        return []


def faiss_delete_index(epid: str) -> bool:
    """FAISS Server에서 인덱스 삭제"""
    try:
        response = requests.delete(f"{FAISS_SERVER_URL}/index/{epid}", timeout=30)
        if response.status_code == 200:
            logger.info(f"🗑️ FAISS 인덱스 삭제 완료: {epid}")
            return True
        else:
            logger.error(f"❌ FAISS 인덱스 삭제 실패: {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ FAISS 서버 연결 오류: {e}")
        return False


def faiss_get_indexes() -> List[Dict]:
    """활성 인덱스 목록 조회"""
    try:
        response = requests.get(f"{FAISS_SERVER_URL}/indexes", timeout=10)
        if response.status_code == 200:
            return response.json()
        return []
    except Exception as e:
        logger.error(f"❌ FAISS 서버 연결 오류: {e}")
        return []


# ─────────────────────────────────────
# TEI 임베딩 함수
# ─────────────────────────────────────
def embed_texts(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    """텍스트 리스트를 임베딩 벡터로 변환 (배치 처리)"""
    all_embeddings = []
    
    try:
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            logger.info(f"📊 임베딩 배치 {i//batch_size + 1}/{(len(texts)-1)//batch_size + 1} ({len(batch)}개)")
            
            response = requests.post(
                TEI_ENDPOINT,
                json={"inputs": batch},
                timeout=120  # 배치당 2분 타임아웃
            )
            if response.status_code == 200:
                batch_embeddings = response.json()
                all_embeddings.extend(batch_embeddings)
            else:
                logger.error(f"❌ TEI 임베딩 실패: {response.text}")
                return []
        
        logger.info(f"✅ 임베딩 생성 완료: {len(all_embeddings)}개")
        return all_embeddings
        
    except Exception as e:
        logger.error(f"❌ TEI 서버 연결 오류: {e}")
        return []


# ─────────────────────────────────────
# Docling 청킹 (간소화 버전)
# ─────────────────────────────────────
def chunk_pdf_with_docling(file_path: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[Dict]:
    """
    PDF를 Docling으로 파싱하고 청킹
    
    Returns:
        List of {"text": "...", "metadata": {"page": 1, "headings": [...]}}
    """
    try:
        from docling.document_converter import DocumentConverter
        from docling_core.transforms.chunker import HybridChunker
        
        logger.info(f"📄 Docling 파싱 시작: {file_path}")
        
        # PDF 변환 (Docling이 자동으로 GPU 감지)
        converter = DocumentConverter()
        doc_result = converter.convert(file_path)
        doc = doc_result.document
        
        # 청킹
        chunker = HybridChunker(
            tokenizer="intfloat/multilingual-e5-small",
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            keep_structure=True
        )
        
        raw_chunks = list(chunker.chunk(doc))
        logger.info(f"📊 청킹 완료: {len(raw_chunks)}개")
        
        # 청크 처리
        processed_chunks = []
        for idx, chunk in enumerate(raw_chunks):
            text = chunk.text.strip()
            if len(text) == 0:
                continue
            
            # 메타데이터 추출
            page_numbers = set()
            headings = []
            
            if hasattr(chunk, "meta") and chunk.meta:
                if hasattr(chunk.meta, "headings") and chunk.meta.headings:
                    headings = chunk.meta.headings
                
                if hasattr(chunk.meta, "doc_items"):
                    for item in chunk.meta.doc_items:
                        if hasattr(item, "prov") and item.prov:
                            for p in item.prov:
                                if hasattr(p, "page_no"):
                                    page_numbers.add(p.page_no)
            
            processed_chunks.append({
                "text": text,
                "metadata": {
                    "chunk_id": idx,
                    "pages": sorted(list(page_numbers)),
                    "headings": headings
                }
            })
        
        logger.info(f"✅ 청크 처리 완료: {len(processed_chunks)}개")
        return processed_chunks
        
    except ImportError:
        logger.error("❌ Docling 라이브러리가 설치되지 않았습니다. pip install docling docling-core")
        return []
    except Exception as e:
        logger.error(f"❌ Docling 청킹 오류: {e}")
        import traceback
        traceback.print_exc()
        return []


# ─────────────────────────────────────
# 메인 파이프라인 함수
# ─────────────────────────────────────
def process_uploaded_file(file_path: str, user_id: str, task_id: str, ttl_seconds: int = 86400) -> Dict:
    """
    파일 업로드 처리 파이프라인
    
    1. HWP인 경우 PDF로 변환
    2. Docling으로 PDF 파싱/청킹
    3. TEI로 임베딩 생성
    4. FAISS Server에 인덱스 생성
    
    Returns:
        {"success": True, "epid": "...", "chunk_count": N}
    """
    epid = f"{user_id}__{task_id}"
    converted_pdf = None  # HWP → PDF 변환 시 임시 파일
    
    try:
        # 0. HWP 파일인 경우 PDF로 변환
        if file_path.lower().endswith('.hwp'):
            logger.info(f"📄 HWP 파일 감지: PDF로 변환 시작")
            converted_pdf = convert_hwp_to_pdf(file_path)
            if not converted_pdf:
                return {"success": False, "error": "HWP → PDF 변환 실패"}
            file_path = converted_pdf
        
        # 1. 청킹
        chunks = chunk_pdf_with_docling(file_path)
        if not chunks:
            return {"success": False, "error": "파일 청킹 실패"}
        
        # 2. 임베딩
        texts = [c["text"] for c in chunks]
        embeddings = embed_texts(texts)
        if not embeddings:
            return {"success": False, "error": "임베딩 생성 실패"}
        
        # 3. FAISS 인덱스 생성
        result = faiss_create_index(epid, embeddings, chunks, ttl_seconds)
        
        if result.get("success"):
            return {
                "success": True,
                "epid": epid,
                "chunk_count": len(chunks),
                "dim": result.get("dim"),
                "expiration_at": result.get("expiration_at")
            }
        else:
            return {"success": False, "error": result.get("error", "인덱스 생성 실패")}
            
    except Exception as e:
        logger.error(f"❌ 파일 처리 오류: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def search_file_content(epid: str, query: str, top_k: int = 5) -> List[Dict]:
    """
    파일 내용 검색
    
    1. 쿼리 임베딩
    2. FAISS 검색
    
    Returns:
        List of search results
    """
    # 1. 쿼리 임베딩
    embeddings = embed_texts([query])
    if not embeddings:
        logger.error("❌ 쿼리 임베딩 실패")
        return []
    
    query_vector = embeddings[0]
    
    # 2. FAISS 검색
    results = faiss_search(epid, query_vector, top_k)
    
    return results


def get_user_active_epid(user_id: str, task_id: str) -> Optional[str]:
    """사용자의 활성 epid 확인"""
    epid = f"{user_id}__{task_id}"
    
    # FAISS Server에서 확인
    indexes = faiss_get_indexes()
    for idx in indexes:
        if idx.get("epid") == epid:
            return epid
    
    return None
