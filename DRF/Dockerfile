# DRF (Django) 이미지 — web · celery 가 공유
# build context = ./DRF (docker-compose.yml 기준)
FROM python:3.12-slim

# 파이썬 로그 즉시 출력 + .pyc 안 만들기
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# psycopg(Postgres 드라이버) 빌드용 시스템 패키지
#   libpq-dev/gcc : psycopg2 컴파일에 필요 (psycopg2-binary 쓰면 생략 가능)
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq-dev gcc libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# 의존성 먼저 복사 → 레이어 캐시 (코드만 바뀌면 pip 재설치 안 함)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir gunicorn

# 앱 코드 복사
COPY . .

# 엔트리포인트: web 만 migrate/collectstatic 실행 (아래 entrypoint.sh 참고)
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]

EXPOSE 8000
# web 기본 실행 명령(celery 는 compose 에서 command 로 덮어씀)
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
