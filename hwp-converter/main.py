"""
HWP to PDF Converter API
LibreOffice + H2Orestart를 사용한 HWP → PDF 변환 서버
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import subprocess
import tempfile
import os
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="HWP Converter API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    """서버 상태 확인"""
    # LibreOffice 버전 확인
    try:
        result = subprocess.run(
            ["libreoffice", "--version"],
            capture_output=True,
            text=True,
            timeout=10
        )
        lo_version = result.stdout.strip()
    except Exception as e:
        lo_version = f"Error: {e}"
    
    return {
        "status": "healthy",
        "libreoffice": lo_version
    }


@app.post("/convert")
async def convert_hwp_to_pdf(file: UploadFile = File(...)):
    """
    HWP 파일을 PDF로 변환
    
    - HWP 파일 업로드
    - LibreOffice로 PDF 변환
    - PDF 파일 반환
    """
    # 파일 확장자 확인
    if not file.filename.lower().endswith('.hwp'):
        raise HTTPException(status_code=400, detail="HWP 파일만 지원됩니다")
    
    # 고정 작업 디렉토리
    WORK_DIR = Path("/app/work")
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    
    # 기존 파일 정리
    for old_file in WORK_DIR.glob("*"):
        try:
            old_file.unlink()
        except:
            pass
    
    hwp_path = WORK_DIR / file.filename
    pdf_filename = hwp_path.stem + ".pdf"
    pdf_path = WORK_DIR / pdf_filename
    
    try:
        # HWP 파일 저장
        with open(hwp_path, "wb") as f:
            content = await file.read()
            f.write(content)
        
        logger.info(f"📄 HWP 파일 저장: {hwp_path}")
        
        # LibreOffice로 변환
        cmd = [
            "libreoffice",
            "--headless",
            "--infilter=Hwp2002_File",
            "--convert-to", "pdf:writer_pdf_Export",
            "--outdir", str(WORK_DIR),
            str(hwp_path)
        ]
        
        logger.info(f"🔄 변환 시작: {file.filename}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        
        # LibreOffice 출력 로그
        logger.info(f"📝 LibreOffice stdout: {result.stdout}")
        logger.info(f"📝 LibreOffice stderr: {result.stderr}")
        logger.info(f"📝 Return code: {result.returncode}")
        
        # 디렉토리 파일 목록 확인
        files_in_dir = list(WORK_DIR.glob("*"))
        logger.info(f"📂 작업 디렉토리 파일 목록: {[f.name for f in files_in_dir]}")
        
        if not pdf_path.exists():
            logger.error(f"❌ PDF 파일 없음: {pdf_path}")
            raise HTTPException(status_code=500, detail=f"PDF 파일이 생성되지 않았습니다. LibreOffice stderr: {result.stderr}")
        
        logger.info(f"✅ 변환 완료: {pdf_path}")
        
        # PDF 파일 읽어서 반환 (파일 삭제 후에도 문제 없도록)
        with open(pdf_path, "rb") as f:
            pdf_content = f.read()
        
        # 파일 정리
        hwp_path.unlink(missing_ok=True)
        pdf_path.unlink(missing_ok=True)
        
        from fastapi.responses import Response
        return Response(
            content=pdf_content,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={pdf_filename}"}
        )
    
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="변환 시간 초과 (60초)")
    except Exception as e:
        logger.error(f"❌ 오류: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/convert-return-bytes")
async def convert_hwp_to_pdf_bytes(file: UploadFile = File(...)):
    """
    HWP 파일을 PDF로 변환하고 바이트로 반환 (API 연동용)
    """
    if not file.filename.lower().endswith('.hwp'):
        raise HTTPException(status_code=400, detail="HWP 파일만 지원됩니다")
    
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            hwp_path = Path(tmpdir) / file.filename
            
            with open(hwp_path, "wb") as f:
                content = await file.read()
                f.write(content)
            
            cmd = [
                "libreoffice",
                "--headless",
                "--infilter=Hwp2002_File",
                "--convert-to", "pdf:writer_pdf_Export",
                "--outdir", tmpdir,
                str(hwp_path)
            ]
            
            subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            
            pdf_path = Path(tmpdir) / (hwp_path.stem + ".pdf")
            
            if not pdf_path.exists():
                raise HTTPException(status_code=500, detail="PDF 파일이 생성되지 않았습니다")
            
            # 바이트로 읽어서 반환
            with open(pdf_path, "rb") as f:
                pdf_bytes = f.read()
            
            return {
                "filename": pdf_path.name,
                "size": len(pdf_bytes),
                "content_base64": __import__('base64').b64encode(pdf_bytes).decode()
            }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
