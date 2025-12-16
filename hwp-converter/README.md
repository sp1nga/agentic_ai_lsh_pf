# HWP to PDF Converter API

LibreOffice + H2Orestart를 사용한 HWP → PDF 변환 Docker 서버

## 사전 준비

1. **H2Orestart extension 다운로드**
   - https://extensions.libreoffice.org/ 에서 "H2Orestart" 검색
   - `H2Orestart-0.6.6.oxt` 파일을 이 폴더에 복사

## 배포 방법

```bash
# 1. 서버로 폴더 전송
scp -r hwp-converter user@192.168.10.226:~/

# 2. 서버 접속
ssh user@192.168.10.226
cd ~/hwp-converter

# 3. Docker 빌드 및 실행
docker compose up -d --build

# 4. 로그 확인
docker logs -f hwp-converter
```

## API 사용법

### 상태 확인
```bash
curl http://192.168.10.226:8003/health
```

### HWP → PDF 변환
```bash
# PDF 파일 다운로드
curl -X POST http://192.168.10.226:8003/convert \
  -F "file=@sample.hwp" \
  -o output.pdf

# Base64로 반환
curl -X POST http://192.168.10.226:8003/convert-return-bytes \
  -F "file=@sample.hwp"
```

## 포트

- **8003**: HWP Converter API

## 문제 해결

### Extension 설치 실패
```bash
# 컨테이너 접속
docker exec -it hwp-converter bash

# 수동 설치
libreoffice --headless --accept="socket,host=localhost,port=2002;urp;" &
sleep 5
unopkg add --shared /tmp/H2Orestart.oxt
pkill -f soffice
```
