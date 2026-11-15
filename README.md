<div align="center">

# 🪺 둥지날아 <sub>*(가제 / working title)*</sub>

### 3D/XR로 공간을 **만들던** 사람이, 그 공간을 **작동시키는 AI·백엔드 시스템** 구현을 하는 중.

공공데이터(사실) + AI(해석) 하이브리드로 **부동산 정보 비대칭·사기 피해**를 막는 신뢰 검증 플랫폼.
설계 → 구현 → 비동기화 → 컨테이너화 → 모니터링까지 **한 명이 끝까지 한 바퀴**를 처음시도해봤습니다.

<br/>

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django%204.2.11-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF%203.14-A30000?logo=django&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI%200.115-009688?logo=fastapi&logoColor=white)
![Celery](https://img.shields.io/badge/Celery%205.6-37814A?logo=celery&logoColor=white)
![Redis](https://img.shields.io/badge/Redis%207-DC382D?logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL%2016-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker%20Compose%209%20services-2496ED?logo=docker&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)

![Unity](https://img.shields.io/badge/Unity-실무경력-000000?logo=unity&logoColor=white)
![Unreal](https://img.shields.io/badge/Unreal%20Engine-실무경력-0E1128?logo=unrealengine&logoColor=white)
![XR](https://img.shields.io/badge/VR%2FAR%2FXR%20%C2%B7%203D%20Animation-실무경력-5A45FF)

</div>

---

## 👋 30초 요약 (채용담당자용)

> **"3D/XR로 보이는 결과물을 만들 줄 알고, 그 뒤에서 돌아가는 AI 추론·백엔드 시스템에 관심이 많아 부트캠프를 통해 만들었습니다.."**

- **저는** 김희영, 3D Maya 애니메이션 3년차 — **Unity · Unreal · VR/AR/XR목표** 
- 이번 프로젝트 **둥지날아**에서는 화면 뒤에서 작동하는 시스템을 직접 구현했습니다: Django(DRF)와 **FastAPI**를 분리한 **MSA 구조**, **Celery + Redis** 비동기 추론, 감정분석 파이프라인, **Task 상태 추적 API**, Docker Compose **9개 서비스** + Grafana 모니터링.
- 그래서 저는 **디자이너와 엔지니어 양쪽을 모두 경험해, 둘 사이의 소통을 원활하게 하는역할**입니다.

<br/>

| 보여줄 수 있는 것 (3D / XR) | 만들 수 있는 것 (AI / 백엔드) |
|---|---|
| 3D 애니메이션 · 실시간 렌더 파이프라인 | FastAPI AI 추론 서비스 (MSA 분리) |
| Unity · Unreal Engine | Celery + Redis 비동기 + Task 상태 추적 API |
| VR / AR / XR 공간 제작 | KoELECTRA 감정분석 모델 서빙 + 결과 중앙저장 |
| → **데모릴 · 회사/개인 작업 영상** *(아래)* | → **이 저장소 코드 · 웹사이트 시연 영상 · Swagger 문서** |

> 산업의 방향(디지털트윈 · 게임 내 LLM NPC · 실시간 3D)은 **3D와 AI가 합쳐지는 지점**으로 가고 있다고 봅니다. 저는 그 두 역량을 **한 프로젝트로 동시에** 증명하려 했지만 아직 만들어가는 중입니다.

---

## 🎬 데모 한눈에

### 3D / XR 데모릴 (비주얼 역량)

[![데모릴 영상 보기](https://vumbnail.com/1201694215_large.jpg)](https://vimeo.com/1201694215)

> ▶ **[데모릴 영상 (Vimeo)](https://vimeo.com/1201694215)** · 3D 애니메이션 · Unity/Unreal · VR/AR/XR 작업물

| 작업 영상 | 링크 |
|---|---|
| 🏢 **회사 작업 포트폴리오** (에스에이엠지엔터테인먼트) | 🔒 보안상 비공개 — [열람 요청](REMOVED_LINK) 시 확인 후 공유 |
| 🎨 **개인 작업 포트폴리오** | [Google Drive에서 보기](REMOVED_LINK) |

### 둥지날아 플랫폼 — 실제 작동 화면 (엔지니어링 역량)

> 🎥 **[웹사이트 시연 영상 보기 (Google Drive)](REMOVED_LINK)** — 둥지날아 웹사이트의 실제 동작 시연

| 감정분석 결과 | 리본 점수 | Swagger API 문서 |
|---|---|---|
| ![감정분석 결과](docs/images/screen-sentiment.png) | ![리본 점수](docs/images/screen-ribbon.png) | ![Swagger](docs/images/screen-swagger.png) |

| 자산 | 링크 |
|---|---|
| 📝 **기술 블로그 (velog 시리즈)** | [velog.io/@hy_1023/series](https://velog.io/@hy_1023/series) |
| 📖 **API 문서 (Swagger UI)** | `http://localhost:8000/api/docs/` *(로컬 실행 시 · drf-spectacular 자동 생성)* |
| 🗂️ **ERD · 설계 결정 기록(ADR)** | [docs/erd.md](docs/erd.md) · [docs/adr/](docs/adr/) |
| 🚀 **라이브 데모 (AWS EC2)** | 배포 준비 중 — 현재는 로컬·Docker Compose 전체 구동까지 검증 |

---

## 🎯 왜 만들었나 (문제 정의 — STAR)

> **상황(S)** — 전세사기·깡통전세처럼 **부동산 정보 비대칭**으로 피해를 보는 사람이 많습니다. 첫 집을 구하는 사회초년생·어르신·1인가구는 "이 매물이, 이 중개사가 믿을 만한가"를 판단할 근거가 부족합니다.
>
> **과제(T)** — 흩어진 **공공데이터(사실)**, 이웃의 **경험(후기)**, 그리고 **AI의 해석**을 한곳에 모아 "믿어도 될까?"라는 판단을 돕고 싶었습니다.
>
> **행동(A)** — Django+DRF 백엔드와 FastAPI 추론 서비스를 분리한 MSA를 설계하고, Celery+Redis로 추론을 비동기화하고, 감정분석 결과를 한 테이블에 중앙 저장하고, 중개사 신뢰 '리본' 점수 엔진(게이트+가중합+구 단위 상대평가)을 직접 모델링했습니다.
>
> **결과(R)** — **공공=사실 / AI=해석**을 코드로 분리·결합한, 혼자서 한 바퀴를 완성한 시스템. 주요 의사결정은 [docs/adr/](docs/adr/)에 기록으로 남겼습니다.

> ⚖️ **설계 원칙 — 사람을 점수 매기지 않습니다.** 글·경험·문서에만 **리본(신뢰 등급)** 을 답니다. 이 원칙은 `interactions/models.py`의 `Ribbon.clean()`에서 User 객체 부여를 `ValidationError`로 **DB 검증 레벨에서 차단**하도록 강제했습니다(명예훼손·공정성 리스크를 코드로 방지).

**왜 "3D 하던 사람"이 이걸 만들었나** — 저는 공간을 만드는 일을 해왔지만, 정작 그 공간(부동산)을 둘러싼 정보는 사람들에게 불투명하고 위험했습니다. "공간을 다루는 감각"과 "그 공간의 데이터를 신뢰 가능하게 만드는 엔지니어링"을 한 프로젝트에서 잇고 싶었습니다.

---

## ✨ 핵심 기능

| 기능 | 설명 |
|---|---|
| 🤖 **AI 감정분석 파이프라인** | 커뮤니티 글·후기·댓글을 공개 사전학습 모델 **KoELECTRA**(2-class)로 분석. softmax 확률로 `score = P(긍정) − P(부정)`(−1~+1) 산출, `\|score\| < 0.3`이면 **neutral**, `confidence = round(\|score\|, 4)`(중립 경계로부터의 거리)와 `model_version`까지 함께 저장. |
| ⚙️ **비동기 추론 + Task 상태 추적** | 무거운 추론을 **Celery + Redis**로 비동기화해 사용자 응답을 막지 않음. `GET /sentiment/task-status/<task_id>/` 로 **PENDING / STARTED / SUCCESS / FAILURE** 4단계 상태를 폴링. |
| 📊 **AI 결과 조회 API** | `ReadOnlyModelViewSet` — `/sentiment/results/?target_model=&target_id=` 필터로 저장된 분석 결과 조회. |
| 🎀 **중개사 신뢰 '리본' 점수** | **게이트(공공 사실로 먼저 컷) + 가중합(사실 30 / 활동 70)** 구조. 등급(색)은 절대점수가 아니라 **구(區) 단위 상대평가**(`recalc_ribbon_levels` 배치)로 결정. |
| 🏢 **공인중개사 검증** | **V-World NED API**(`getEBOfficeInfo` / `getEBBrokerInfo`)로 중개사 정보를 수집하고, 카카오 지오코딩으로 지도 표시. `coverage_alert`(보증 만료 normal/warning/expired) 배지. |
| 💬 **커뮤니티 + 익명 상담** | 5탭·15서브 카테고리 게시판(CRUD·좋아요·북마크·조회수), GFK 기반 범용 댓글, **익명 1:1 비공개 중개사 Q&A**. |
| 🗺️ **지도 기반 조회** | Kakao Maps SDK + 지오코딩으로 동네별 중개사·정보 탐색, 구/동별 집계 대시보드. |

---

## 🏗️ 시스템 아키텍처

Django(DRF)와 FastAPI를 **별도 서비스로 분리한 MSA형 구조**입니다.
`web`(Django)은 화면·DB·점수계산·CRUD를, `fastapi_ai`는 오직 **"텍스트 → 감정점수" 추론만** 담당합니다.
무거운 `torch`/모델(약 420MB) 의존성을 웹 서버에서 격리해 **독립 배포·확장**이 가능합니다.

```mermaid
flowchart LR
    User([사용자 / 브라우저<br/>Templates · JS · Kakao Maps]) -->|HTTP| Web

    subgraph App[Docker Compose · 9개 서비스]
        Web[web<br/>Django + DRF + gunicorn<br/>CRUD · 점수계산 · JWT · OpenAPI]
        Redis[(redis<br/>브로커 /0 · 결과 /1)]
        Worker[celery worker<br/>비동기 추론 호출]
        FastAPI[fastapi<br/>KoELECTRA 추론 전용<br/>torch ~420MB 격리]
        DB[(PostgreSQL 16<br/>· SQLite 폴백)]
    end

    Web -->|① 글·댓글 저장 후<br/>on_commit → task.delay| Redis
    Redis -->|② 큐| Worker
    Worker -->|③ httpx POST /sentiment/analyze| FastAPI
    FastAPI -->|④ score·label·confidence·model_version| Worker
    Worker -->|⑤ SentimentResult GFK 중앙저장| DB
    Web -->|조회| DB

    Prom[prometheus] --- Graf[grafana<br/>provisioning 자동로드]
    Web -.->|/metrics| Prom
    Flower[flower] -.-> Worker
    Cadvisor[cadvisor] -.-> App
```

```
[글/후기/댓글 저장] → post_save signal(신규 created=True 만)
   → transaction.on_commit  (커밋 후에만 enqueue → race condition 방지)
   → Celery task.delay(pk)  (응답 meta에 task_id 실어 보냄 → 프론트 폴링)
   → Redis 큐 → Worker가 PK로 객체 조회 → FastAPI httpx 호출
   → 결과를 SentimentResult(GFK) 한 테이블에 저장 (Review·Post·Comment 공용)
   → 집계 시 (target_type, target_id)별 최신 1건만 사용, label='error' 제외
```

> 9개 서비스: `redis · db · web · celery · flower · fastapi · cadvisor · prometheus · grafana` — 단일 `docker-compose.yml`로 오케스트레이션.
> 이 "무거운 추론을 비동기로 분리·관측하는" 패턴은 게임 내 LLM NPC·실시간 디지털트윈의 추론 파이프라인과 동일한 구조라고 생각합니다(도메인만 다름).

---

## 🛠️ 기술 스택

| 영역 | 스택 |
|---|---|
| **Backend** | Django 4.2.11 + Django REST Framework 3.14.0 (ViewSet 기반) |
| **인증** | djangorestframework-simplejwt 5.3.0 (Access 1h / Refresh 7d, 로그아웃 시 refresh 블랙리스트) + Django 세션 병행 |
| **API 문서** | drf-spectacular 0.29.0 — `/api/schema/` · `/api/docs/`(Swagger) · `/api/redoc/` 자동 생성 |
| **AI 추론 서버** | FastAPI 0.115.0 + uvicorn + pydantic 2 (별도 서비스, thin router / fat service) |
| **AI 모델** | transformers 4.45.0 + torch 2.4.0(CPU 휠) — `Copycats/koelectra-base-v3-generalized-sentiment-analysis`(약 420MB, **공개 사전학습 모델 서빙**) |
| **비동기** | Celery 5.6.3 + Redis(서버 `redis:7-alpine`, python 클라이언트 `redis==5.3.1`) — 브로커 `/0`·결과 백엔드 `/1` 분리 |
| **DB** | PostgreSQL 16(컨테이너) / SQLite(로컬 폴백) — `POSTGRES_DB` env 유무로 settings 자동 분기 |
| **서비스 간 통신** | httpx (DRF → FastAPI HTTP POST), Pydantic 스키마 ↔ DRF Serializer 1:1 계약 |
| **배포/정적** | gunicorn + whitenoise 6.6.0, Docker / Docker Compose(9서비스), AWS EC2(배포 준비 단계) |
| **모니터링/관측성** | django-prometheus 2.3.1(`/metrics`) + Prometheus + Grafana(provisioning) + cAdvisor + Flower 2.0.1 |
| **Frontend** | Django Templates + Vanilla JS + axios, Kakao Maps SDK |
| **외부 데이터** | V-World NED API(공인중개사), 공공데이터(KOGL 1유형) |

### 🎨 작성자 보유 역량 (융합 포지션)

| 영역 | 보유 기술 |
|---|---|
| **3D / 애니메이션** | 3D 애니메이션 실무 경력, 비주얼 워크플로 |
| **실시간 엔진 / XR** | Unity · Unreal Engine · VR / AR / XR |
| **AI / 백엔드** | 본 프로젝트(Django+DRF · FastAPI · Celery · Docker · AI 모델 서빙 파이프라인) — 단독 설계·구현 |

> 💡 **확장 연결고리(향후 트랙):** 둥지날아의 "공공데이터=사실 / AI=해석" 구조는 **부동산 3D 시각화·디지털트윈**으로 확장 가능하다고 봅니다. *현재 코드 범위 밖의 방향으로만 언급합니다(이 프로젝트 자체에는 3D 요소가 없습니다).*

---

## 📁 디렉토리 / 앱 구조

```
Demo_Reel/
├── DRF/                    # Django 메인 프로젝트 (manage.py 위치)
│   ├── config/             # settings(env 분기·JWT·CELERY·SPECTACULAR) · celery.py · urls.py(schema/docs/metrics)
│   ├── accounts/           # 회원 · 인증(JWT)
│   ├── brokers/            # 공인중개사 정보 · 검증 배지 · V-World 수집 command
│   ├── community/          # 커뮤니티 게시판(Post) · 좋아요/북마크/조회수 · 리본 부여 task
│   ├── interactions/       # GFK 공통 인프라 · Comment · Ribbon/AgentRibbon · Review · Question
│   ├── sentiment/          # AI 감정분석 연동 · Celery task · SentimentResult(GFK) · 상태/결과 API
│   ├── templates/ static/  # 프론트엔드
│   └── requirements.txt
├── fastapi_ai/             # AI 추론 서버 (main · core · routers(thin) · services(fat) · schemas(Pydantic))
├── monitoring/             # prometheus.yml + grafana provisioning(datasource·dashboards 자동로드)
├── docs/                   # adr/(설계 결정 기록) · erd.md · ribbon_score_formula.md · 기획의도.md
├── .env.example            # 환경변수 양식 (복사해서 .env 로 사용)
└── docker-compose.yml      # 9개 서비스 오케스트레이션
```

---

## 🚀 빠른 시작 (Getting Started)

### 방법 A. Docker로 한 번에 (권장)

```bash
git clone https://github.com/HYKIM8282/Demo_Reel.git
cd Demo_Reel

# 1. 환경변수 파일 생성 — 저장소 루트의 .env (docker-compose 가 읽음)
cp .env.example .env                # 값은 아래 '환경변수' 표 참고

# 2. 전체 서비스 실행 (9개: redis·db·web·celery·flower·fastapi·cadvisor·prometheus·grafana)
docker compose up -d --build        # requirements 변경 시 --build 필수 (안 하면 옛 이미지로 뜸)

# 3. 접속
#    웹:         http://localhost:8000
#    Swagger:    http://localhost:8000/api/docs/     ← API 문서 자동 생성
#    Flower:     http://localhost:5555               ← Celery 작업(AI 추론) 모니터링
#    Grafana:    http://localhost:3000               ← 대시보드(provisioning 자동로드)
#    Prometheus: http://localhost:9090
```

### 방법 B. 로컬에서 직접 (Django만 빠르게, SQLite)

```bash
cd Demo_Reel/DRF
cp ../.env.example .env             # 로컬 실행은 DRF/.env 를 읽음 — POSTGRES_* 값을 비워 두면 SQLite 로 동작

python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver          # http://localhost:8000
```

> 💡 AI 감정분석까지 동작시키려면 `fastapi_ai/`(별도 requirements) + Redis + Celery가 함께 떠 있어야 합니다 → **방법 A(Docker) 권장.**
> 모델을 로드하지 않고 흐름만 확인하려면 `USE_DUMMY=true`로 더미 응답을 쓸 수 있습니다(개발 토글).

### 🔑 환경변수 (`.env.example` 기준)

| 변수 | 설명 |
|---|---|
| `SECRET_KEY` | Django 비밀키 (필수, 외부 노출 금지) |
| `DEBUG` / `DJANGO_ALLOWED_HOSTS` | 개발 `True` / 배포 `False`, 허용 호스트 |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | PostgreSQL 접속 정보 (`POSTGRES_DB`가 비어 있으면 SQLite 폴백) |
| `INTERNAL_API_KEY` | Django ↔ FastAPI 내부 통신용 키 *(요청 검증 로직은 미구현 — 아래 '솔직한 현재 상태' 참고)* |
| `USE_DUMMY` | `true`면 모델 없이 더미 응답 (개발 토글) |
| `VWORLD_API_KEY` 외 `VWORLD_*` · `BASE_URLS*` | V-World 공인중개사 API 키·엔드포인트 |
| `KAKAO_JS_KEY` / `KAKAO_REST_KEY` | Kakao Maps SDK · 지오코딩 키 |

> `FASTAPI_URL`(`http://fastapi:8001`) · `CELERY_BROKER_URL` · `CELERY_RESULT_BACKEND` · DB 호스트는 `docker-compose.yml`이 컨테이너 주소로 자동 주입합니다.
> ⚠️ `.env`는 절대 GitHub에 올리지 않습니다(`.gitignore` 포함). 운영 배포 시 `INTERNAL_API_KEY`·`SECRET_KEY`는 기본값을 반드시 교체합니다.

---

## 🧭 기술적 의사결정 (왜 그렇게 만들었나)

> "어떻게"보다 "**왜 그 선택을 했나**"가 중요하다고 생각해 의사결정을 ADR로 남겼습니다. 정본은 [docs/adr/](docs/adr/).

- **왜 ViewSet 기반 DRF인가** — [ADR 0001](docs/adr/0001-viewset-based-drf-structure.md). CRUD 반복을 줄이고 라우팅을 일관화하기 위함.
- **왜 AI를 FastAPI 별도 서비스로 분리(MSA)했나** — [ADR 0007](docs/adr/0007-sentiment-pipeline.md). `torch`/모델(약 420MB)을 웹 서버에서 격리해 **응답 지연·배포 무게를 해소**하고 독립 확장이 가능하도록.
- **왜 Celery + Redis 비동기인가** — 추론이 사용자 글·댓글 작성 응답을 막지 않도록. signals는 `transaction.on_commit` 후 enqueue 해 **race condition을 방지**합니다. Celery `autoretry_for`(지수 백오프 1→2→4s, 최대 30s, jitter, 최대 3회)는 예상하지 못한 예외에 대비한 설정이고, FastAPI 연결 실패는 서비스 계층에서 잡아 **재시도 없이 실패를 기록**합니다.
- **장애에도 본 데이터는 안 깨지게 (회복력을 고려한 설계)** — 작업 등록(Redis)이나 추론 서버(FastAPI)가 실패해도 **글·후기 저장은 막히지 않도록 `try/except`로 격리**했습니다. FastAPI 장애 시 후기(Review)는 `label='error'` 결과로 실패 흔적을 DB에 남깁니다.
- **계약(contract) 관리** — DRF Serializer(`sentiment/serializers.py`) ↔ FastAPI Pydantic 스키마(`fastapi_ai/schemas/`)를 **1:1 쌍**으로 관리해 두 서비스 간 응답 모양 변경을 함께 추적.
- **법적 리스크를 코드로 강제** — `Ribbon.clean()`이 `User`(사람) 객체에 리본 부여를 `ValidationError`로 차단. "사람을 평가하지 않고 글·경험·문서에만 리본을 단다"는 원칙을 DB 검증 레벨에서 보장.

---

## 🔍 솔직한 현재 상태 (과장하지 않음)

채용 신뢰를 위해 **아직 안 된 것 / 한계**도 명시합니다.

- **AI 모델:** 공개 사전학습 모델(`Copycats/koelectra-base-v3`)을 **그대로 서빙**한 것입니다. 직접 학습/파인튜닝/정량 평가(F1 등)는 수행하지 않았습니다. 제 작업은 "**모델 학습**"이 아니라 "**모델 서빙·연동·비동기 파이프라인 구축**"입니다.
- **confidence:** `round(|score|, 4)` 즉 `|P(긍정)−P(부정)|`(점수 절댓값)을 확신도 **프록시**로 사용합니다. calibration된 학술적 confidence가 아닙니다.
- **AI 실패 기록:** FastAPI 장애 시 후기(Review)는 `label='error'`로 DB에 실패 흔적이 남지만, 글(Post)은 실패 로그만 남고 DB 기록은 없습니다. 후기와 같은 방식으로 맞출 예정입니다.
- **테스트:** `interactions`(테스트 메서드 9개)·`community`(5개)·`brokers`(1개)에는 단위 테스트가 있으나, **`sentiment`·`accounts`는 미작성**이고 커버리지가 충분하지 않습니다. "테스트 충실"을 강점으로 내세우지는 않습니다.
- **내부 인증:** `INTERNAL_API_KEY`는 양쪽 env에 정의(기본값 `dev-key-change-me` 폴백)되어 있으나 실제 요청 검증 로직은 미구현입니다.
- **댓글 점수 합산:** 댓글(Comment)의 AI 점수는 `SentimentResult`에 저장되지만, `AgentRibbon` 종합점수에는 아직 미합산입니다.
- **모니터링 수치:** web은 gunicorn 워커 3개로 동작하는데 django-prometheus 멀티프로세스 모드가 아직 설정되지 않아, 워커별 카운터가 번갈아 수집되면서 Grafana의 요청 수(RPS)가 실제보다 크게 집계됩니다. 원인을 확인했고 수정 예정입니다.
- **컨테이너 자원 지표:** cAdvisor(v0.49.1)가 현재 Docker 환경(containerd 이미지 저장소)의 컨테이너를 인식하지 못해, 컨테이너별 CPU·메모리 지표는 수집되지 않습니다.
- **배포:** AWS EC2는 **준비 단계**이며, 현재 검증된 것은 로컬 및 Docker Compose 전체 구동까지입니다.
- **리본 등급:** 절대 임계값은 초기값일 뿐이고, 최종 색(등급)은 `recalc_ribbon_levels` 배치(구 단위 상대평가)가 덮어씁니다. 배치를 돌리지 않으면 색이 최신이 아닙니다.

> 모르는 척하지 않고 갭을 문서로 추적하는 것 또한 엔지니어링 태도라고 생각합니다.

---

## 📊 모니터링 / 관측성

| 도구 | 주소 | 용도 |
|---|---|---|
| Flower | `:5555` | Celery 작업(AI 추론) 실시간 상태 |
| Grafana | `:3000` | 요청 수·응답시간(p50/p95)·상태코드별 응답 대시보드 (provisioning 자동로드) |
| Prometheus | `:9090` | 메트릭 수집 (`django-prometheus`가 `/metrics` 노출) |
| cAdvisor | `:8080` | 컨테이너 리소스 메트릭 *(현재 컨테이너별 수집 안 됨 — '솔직한 현재 상태' 참고)* |

---

## 👤 작성자 — *3D를 아는 AI 백엔드 엔지니어*

- **이름:** 김희영
- **경력:** 3D 애니메이션 3년차 / 에스에이엠지엔터테인먼트 R&D 파트 — 극장판 *티니핑* 1편, *룰루팝* 모션캡처 레이아웃·키 애니메이션 등
- **포지션:** 3D/XR 아티스트 출신 → **AI 모델 서빙·백엔드 시스템 엔지니어링**(MLOps 지향)으로 확장 중인 융합 인재
- **본 프로젝트 기여:** MSA 구조 설계, 감정분석 비동기 파이프라인 연동, 리본 점수 엔진 모델링, Docker Compose·모니터링 구성까지 **단독 설계·구현** *(부트캠프 과정에서 시작한 개인 주도 프로젝트)*

**전이 가능 역량 (3D → 개발 매핑)**
- Unity/Unreal 기초단계 → 실시간 렌더링·3D 파이프라인·공간 데이터 감각
- 애니메이션 워크플로 → 디테일·반복 개선·납기 감각 (리비전 최소화 습관을 코드 품질에 적용)
- 룰/리깅 설계 기초단계 → 도메인 규칙을 코드 가능한 가중치로 번역 (리본 점수 엔진)

**기여 가능한 분야:** 게임(AI NPC·콘텐츠 파이프라인) · XR/메타버스(공간컴퓨팅) · 디지털트윈 · PropTech(부동산 3D 시각화) · AI 백엔드/서빙.
동일한 핵심 역량(**3D 감각 + AI 서빙/백엔드 엔지니어링**)을 각 분야의 언어로 풀어 **빠르게 적응해 기여**할 수 있습니다.

| 채널 | 링크 |
|---|---|
| 🎬 데모릴 영상 | [vimeo.com/1201694215](https://vimeo.com/1201694215) |
| 🏢 회사 작업 포트폴리오 | 🔒 [열람 요청](REMOVED_LINK) (보안상 비공개 · 요청 시 공유) |
| 🎨 개인 작업 포트폴리오 | [Google Drive](REMOVED_LINK) |
| 🎥 웹사이트 시연 영상 | [Google Drive](REMOVED_LINK) |
| 📝 기술 블로그 | [velog.io/@hy_1023/series](https://velog.io/@hy_1023/series) |
| 💼 LinkedIn | [linkedin.com/in/heeyoung-kim-4a1768337](https://www.linkedin.com/in/heeyoung-kim-4a1768337) |
| 📧 Email | heeyoungs9210@gmail.com |
| 🐙 GitHub | [github.com/HYKIM8282](https://github.com/HYKIM8282) |

---

## 📄 데이터 출처 & 라이선스

- 공공데이터(V-World 등)는 **공공누리(KOGL) 제1유형** 등 이용약관에 따라 **출처를 표시**하고 활용합니다.
- 감정분석 모델은 HuggingFace 공개 모델 **`Copycats/koelectra-base-v3-generalized-sentiment-analysis`** 을 사용합니다(해당 모델/KoELECTRA 라이선스 준수).
- 개인정보는 저장하지 않으며, 민감정보는 마스킹 처리합니다.
- 본 플랫폼은 **사람을 평가하지 않고 글·경험·문서에만 리본**을 답니다.

<sub>⚠️ **둥지날아**는 현재 가제(working title)입니다. KIPRIS 동일·유사 상표검색 및 변리사 검토 후 정식 상표 출원 예정입니다.</sub>
