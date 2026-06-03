<!-- 로고/대표 이모지는 추후 캐릭터로 교체 예정 (현재 임시: 🪺) -->
# 🪺 늘구둥지 <sub>*(가제 / working title)*</sub>

> **믿고 깃들 수 있는, 우리 동네 집 둥지.**
> 공공데이터로 사실을 확인하고, AI가 어려운 정보를 풀어주고, 글·경험·문서에 **'리본'**을 달아 신뢰를 눈에 보이게 만드는 **부동산 신뢰 검증 플랫폼**입니다.

<!-- 발표용 스크린샷/데모 GIF 자리 (추후 추가)
![데모](docs/screenshot.png)
-->

---

## 🎯 왜 만들었나 (문제 정의)

전세사기·깡통전세처럼 **부동산 정보 비대칭**으로 피해를 보는 사람들이 많습니다.
특히 **첫 집을 구하는 사회초년생·어르신·1인가구**는 어떤 매물이, 어떤 중개사가 믿을 만한지 판단하기 어렵습니다.

**늘구둥지**는 흩어져 있는 **공공데이터(사실)** 와 **이웃의 경험(후기)**, 그리고 **AI의 해석**을 한곳에 모아,
"이 집/이 중개사, 믿어도 될까?"에 대한 판단을 돕습니다.

> ⚖️ **원칙:** 사람을 직접 점수 매기지 않습니다. 글·경험·문서에만 **리본(신뢰 등급)** 을 답니다. (명예훼손·공정성 리스크 회피)

---

## ✨ 핵심 기능

| 기능 | 설명 |
|---|---|
| 🎀 **리본 신뢰 시스템** | 게시글·경험·문서에 등급 리본을 부여. 중개사에는 후기 기반 `AgentRibbon` 표시 |
| 🤖 **AI 감정분석** | 리뷰·글을 KoELECTRA 기반 모델로 분석해 신뢰 신호로 환산 (FastAPI + Celery 비동기) |
| 🏢 **공인중개사 검증** | 공공데이터(V-World 등) 기반 중개사 정보 조회 + 영업연수·이상징후 배지 |
| 💬 **커뮤니티** | 5개 카테고리(첫집일기·이게정상·계약서같이봐요·우리동네·나라소식) 게시판 + 댓글·좋아요 |
| 🗺️ **지도 기반 조회** | Kakao Maps로 동네별 중개사·정보 탐색 |

---

## 🛠️ 기술 스택

- **Backend**: Django 4.2 + Django REST Framework (ViewSet 기반), SimpleJWT 인증
- **AI Server**: FastAPI (감정분석 추론 전용, 별도 서비스)
- **Async**: Celery + Redis (AI 추론 비동기 처리)
- **DB**: PostgreSQL 16 (개발 초기 SQLite → 전환)
- **Frontend**: Vanilla JavaScript + axios, Django Templates
- **Infra**: Docker / Docker Compose (9개 서비스)
- **Monitoring**: Prometheus + Grafana + cAdvisor + Flower
- **External**: Kakao Maps SDK, V-World 등 공공데이터 API

---

## 🏗️ 시스템 구조

```
┌────────────┐   비동기 작업   ┌────────────┐
│  web        │ ───────────▶  │  celery     │  (AI 추론 워커)
│ (Django+DRF)│ ◀─────────── │             │
└─────┬───────┘    Redis 큐   └─────┬───────┘
      │                              │ HTTP
      │                       ┌──────▼──────┐
      ▼                       │  fastapi    │  (KoELECTRA 감정분석)
┌────────────┐                └─────────────┘
│ PostgreSQL │
└────────────┘
모니터링: prometheus ─ grafana ─ cadvisor ─ flower
```

---

## 📁 디렉토리 / 앱 구조

```
bootcamp_HY/
├── DRF/                    # Django 메인 프로젝트 (manage.py 여기 있음)
│   ├── config/             # settings · urls · celery 설정
│   ├── accounts/           # 회원 · 인증(JWT)
│   ├── brokers/            # 공인중개사 정보 · 검증 배지
│   ├── community/          # 커뮤니티 게시판 · 댓글
│   ├── interactions/       # 리본 신뢰 표식 · 좋아요 · 북마크 (공통 GFK)
│   ├── sentiment/          # AI 감정분석 연동 · Celery task
│   ├── templates/ static/  # 프론트엔드
│   └── requirements.txt
├── fastapi_ai/             # AI 추론 서버 (core/routers/schemas/services)
├── monitoring/             # prometheus.yml
├── docs/                   # ADR(설계 결정 기록) · 가이드
└── docker-compose.yml      # 전체 서비스 오케스트레이션
```

---

## 🚀 설치 및 실행

### 방법 A. Docker로 한 번에 (권장)

```bash
git clone https://github.com/HYKIM8282/bootcamp_HY.git
cd bootcamp_HY

# 1. 환경변수 파일 만들기 (아래 '환경변수' 표 참고)
#    DRF/.env 를 직접 생성해서 채웁니다.

# 2. 전체 서비스 실행 (web/db/redis/celery/fastapi/grafana 등 9개)
docker-compose up -d

# 3. 접속
#    - 웹:        http://localhost:8000
#    - Flower:    http://localhost:5555   (Celery 작업 모니터링)
#    - Grafana:   http://localhost:3000   (대시보드)
```

### 방법 B. 로컬에서 직접 (Django만)

```bash
cd bootcamp_HY/DRF

python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser    # 관리자 계정
python manage.py runserver          # http://localhost:8000
```

> 💡 AI 감정분석까지 쓰려면 `fastapi_ai/`(별도 requirements)와 Redis·Celery가 함께 떠 있어야 합니다. → 방법 A(Docker) 권장.

---

## 🔑 환경변수 (`DRF/.env`)

| 변수 | 설명 |
|---|---|
| `SECRET_KEY` | Django 비밀키 (필수, 외부 노출 금지) |
| `DEBUG` | 개발 `True` / 배포 `False` |
| `INTERNAL_API_KEY` | Django ↔ FastAPI 내부 통신 키 |
| `CELERY_BROKER_URL` | 예: `redis://redis:6379/0` |
| `CELERY_RESULT_BACKEND` | 예: `redis://redis:6379/1` |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | PostgreSQL 접속 정보 |
| `KAKAO_MAP_KEY` | Kakao Maps SDK 키 |

> ⚠️ `.env`는 절대 GitHub에 올리지 마세요 (`.gitignore`에 포함). 팀원에겐 빈 양식인 `.env.example`만 공유하는 것을 권장합니다.

---

## 📊 모니터링

| 도구 | 주소 | 용도 |
|---|---|---|
| Flower | `:5555` | Celery 작업(AI 추론) 실시간 상태 |
| Grafana | `:3000` | 요청 수·응답시간·자원 사용량 대시보드 |
| Prometheus | `:9090` | 메트릭 수집 |

---

## 📄 데이터 출처 & 라이선스

- 공공데이터(V-World 등)는 **공공누리(KOGL) 제1유형** 등 이용약관에 따라 **출처를 표시**하고 활용합니다.
- 개인정보는 저장하지 않으며, 민감정보는 마스킹 처리합니다.

---

<sub>⚠️ **늘구둥지**는 현재 가제(working title)입니다. 정식 서비스명·상표는 KIPRIS 상표검색 및 변리사 검토 후 확정 예정입니다.</sub>
