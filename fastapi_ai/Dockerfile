# FastAPI (KoELECTRA 감정분석) 이미지
# build context = ./fastapi_ai
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/models

WORKDIR /app

# torch/transformers 휠 설치엔 보통 추가 빌드툴 불필요(slim+wheel).
# 의존성 먼저 → 캐시
COPY requirements.txt .
# ★ torch 는 CPU 전용 휠을 전용 인덱스에서 먼저 설치 (CUDA 휠 수GB 폭증 방지)
#   --index-url 은 requirements.txt 줄에 못 붙임 → 여기 pip 명령에 붙여야 함
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.4.0
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001
# main.py 의 app (uvicorn) — lifespan 에서 모델 1회 로드
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
