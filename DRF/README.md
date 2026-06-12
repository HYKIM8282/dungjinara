# DRF (Django 메인 프로젝트)

이 폴더는 **둥지날아** 플랫폼의 Django + DRF 백엔드입니다. (`manage.py`가 여기 있습니다.)

> 📖 **앱 구조 · 기술 스택 · 시스템 구조 · 환경변수 · Docker 실행법 등 전체 내용은
> 저장소 루트의 [README.md](../README.md) (`🪺 둥지날아`) 가 정본입니다.**
>
> 이 파일에는 더 이상 옛 정보(4앱 / SQLite / Uvicorn ASGI / Jinja2)를 적지 않습니다.
> 중복을 막기 위해 스택·앱표·환경변수는 루트 README 한 곳에만 둡니다. (SSOT)

---

## 로컬에서 Django만 빠르게 실행

```bash
# (현재 위치: 저장소루트/DRF)
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser     # 관리자 계정 (선택)
python manage.py runserver           # http://localhost:8000
```

> 💡 AI 감정분석(FastAPI) · Celery · Redis · PostgreSQL 까지 포함한 전체 실행은
> 루트 README의 **「방법 A. Docker로 한 번에」** 를 따르세요 (`docker-compose up -d`).
> 로컬 Django 단독 실행은 루트 README **「방법 B. 로컬에서 직접」** 과 동일합니다.
