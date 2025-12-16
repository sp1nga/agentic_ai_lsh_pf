FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV TZ=Asia/Seoul

# 시스템 패키지 설치
RUN apt-get update && apt-get install -y \
    libreoffice \
    libreoffice-writer \
    fonts-nanum \
    fonts-noto-cjk \
    fonts-unfonts-core \
    python3 \
    python3-pip \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# H2Orestart extension 복사 및 설치
COPY H2Orestart-0.6.6.oxt /tmp/H2Orestart.oxt

# Extension 설치 (unopkg를 직접 호출)
RUN mkdir -p /root/.config/libreoffice && \
    /usr/lib/libreoffice/program/unopkg add --shared /tmp/H2Orestart.oxt || echo "Extension install attempted"

# Python 앱 설정
WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

COPY main.py .

EXPOSE 8003

CMD ["python3", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]
