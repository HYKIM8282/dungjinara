#!/bin/sh
# Django 컨테이너 공통 엔트리포인트.
# web 과 celery 가 같은 이미지를 쓰므로, DB 준비 작업은 "마이그레이션 인자"가
# 들어오는 web(기본 CMD=gunicorn)에서만 의미가 있다.
#
# 동작:
#   1) celery 명령이면 → DB 마이그레이션/collectstatic 건너뛰고 바로 실행
#   2) 그 외(web/gunicorn) → migrate + collectstatic 후 CMD 실행
#
# depends_on: db service_healthy 로 이미 DB가 떠 있지만,
# 첫 부팅 시 권한/롤 생성 타이밍 대비 migrate 실패해도 로그만 남기고 진행하지 않음(set -e).
set -e

# 첫 인자가 celery 면 DB 준비 스킵 (worker 는 web 이 migrate 끝낸 뒤 같은 DB 사용)
case "$1" in
  celery)
    echo "[entrypoint] celery worker — skip migrate/collectstatic"
    exec "$@"
    ;;
esac

echo "[entrypoint] running migrate..."
python manage.py migrate --noinput

echo "[entrypoint] running collectstatic..."
python manage.py collectstatic --noinput

echo "[entrypoint] starting: $@"
exec "$@"
