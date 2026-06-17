# 고객 심사 분석 Slack 봇 이미지
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 의존성 먼저 설치 (레이어 캐시 활용)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 애플리케이션 코드
COPY . .

# 학습된 기준(criteria.json)을 보존하기 위한 볼륨
VOLUME ["/app/data"]

# 기본 실행: Socket Mode 봇
CMD ["python", "app.py"]
