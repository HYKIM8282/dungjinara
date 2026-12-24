# 둥지날아 (가제)

[![Django CI](https://github.com/HYKIM8282/dungjinara/actions/workflows/django-check.yml/badge.svg?branch=main)](https://github.com/HYKIM8282/dungjinara/actions/workflows/django-check.yml)

공공데이터와 이용자 후기로 공인중개사 정보를 확인하는 웹 서비스입니다.
부트캠프에서 시작한 개인 프로젝트입니다.

[개발 기록(velog)](https://velog.io/@hy_1023/series)

| 감정분석 결과 | 리본 점수 | API 문서 |
|---|---|---|
| ![감정분석 결과](docs/images/screen-sentiment.png) | ![리본 점수](docs/images/screen-ribbon.png) | ![API 문서](docs/images/screen-swagger.png) |

## 만든 이유

집을 처음 구하는 사람은 중개사무소를 믿어도 되는지 판단할 근거가 부족합니다.
흩어진 공공데이터와 이용자 후기를 한곳에 모아 그 판단을 돕고 싶었습니다.

## 핵심 기능

- **중개사무소 조회:** V-World 공공데이터를 카카오맵과 목록으로 보여줍니다.
- **신뢰 리본:** 공공데이터 30점과 커뮤니티 활동 70점을 합산하고, 같은 구 안의 순위로 등급을 매깁니다(상대평가). ([점수 공식](docs/ribbon_score_formula.md))
- **감정분석:** 글, 후기, 댓글의 긍정·부정을 분석해 저장합니다. 리본 점수에는 중개사무소와 연결된 커뮤니티 글의 결과만 반영합니다.
- **커뮤니티:** 게시판과 댓글을 제공합니다.
- **1:1 비공개 상담(일부 구현):** 이용자가 익명으로 질문을 남기면 화면에서는 작성자만 내용을 볼 수 있습니다. 중개사가 질문을 읽는 기능은 아직 없습니다.

일반 이용자는 평가하지 않습니다. 중개사무소의 등급은 공공데이터와 커뮤니티 글·반응으로 정합니다.

## 내가 한 일

- **직접 한 일:** 기획, 화면·API·DB 설계, 서비스 연결, Docker와 모니터링 구성, 동작 검증
- **테스트:** 역할별 권한 테스트를 만들고 GitHub Actions로 자동 실행
- **공개 모델 사용:** 감정분석은 공개된 KoELECTRA 모델을 그대로 썼고, 직접 학습하지 않았습니다.
- **AI 도구 사용:** 구현에 Claude Code를 활용했습니다.

## 구조

```mermaid
flowchart LR
    U[브라우저] --> W[Django + DRF]
    W --> D[(PostgreSQL)]
    W -->|분석 요청| R[(Redis)]
    R --> C[Celery]
    C -->|글| F[FastAPI + KoELECTRA]
    F -->|점수| C
    C --> D
```

감정분석은 오래 걸리므로 글 저장과 분리해 뒤에서 처리합니다.
분석 서버가 멈춰도 글과 후기는 저장됩니다.

## 기술 스택

| 영역 | 기술 |
|---|---|
| 백엔드 | Django, Django REST Framework, JWT |
| 감정분석 | FastAPI, Transformers, PyTorch |
| 비동기 처리 | Celery, Redis |
| 데이터베이스 | PostgreSQL |
| 화면 | Django Templates, JavaScript, Kakao Maps |
| 실행·모니터링 | Docker Compose, Prometheus, Grafana, Flower |

## 실행 방법

```bash
git clone https://github.com/HYKIM8282/dungjinara.git
cd dungjinara
cp .env.example .env   # 키와 비밀번호를 모두 채웁니다
docker compose up -d --build
```

- 필요한 외부 키: V-World API 키, 카카오 JavaScript 키(지도), 카카오 REST 키(주소를 좌표로 변환)
- 처음 실행할 때 감정분석 모델(약 420MB)을 내려받습니다.

처음에는 중개사무소 데이터가 비어 있습니다. 아래 명령으로 한 구의 데이터를 가져옵니다. (예: 강남구 `11680`)

```bash
docker compose exec web python manage.py fetch_broker --ldcode 11680 --size 1000 --all-pages   # 중개사무소
docker compose exec web python manage.py fetch_broker2 --ldcode 11680                          # 소속 중개사
docker compose exec web python manage.py recalc_ribbon_levels --ldcode 11680                   # 리본 등급
```

관리자 계정을 만들거나 자동 테스트를 실행할 때는 아래 명령을 씁니다.

```bash
docker compose exec web python manage.py createsuperuser   # 관리자 계정
docker compose exec web python manage.py test              # 자동 테스트
```

| 화면 | 주소 |
|---|---|
| 웹사이트 | http://localhost:8000 |
| API 문서 | http://localhost:8000/api/docs/ |
| 관리자 | http://localhost:8000/admin/ |
| Grafana (요청 수·응답 시간) | http://localhost:3000 |
| Flower (분석 작업 상태) | http://localhost:5555 |

## 현재 한계

- 감정분석 모델의 정확도를 이 서비스의 데이터로 측정하지 않았습니다.
- 감정분석과 회원 기능의 자동 테스트가 없습니다.
- 분석 서버가 꺼져 있는 동안 저장된 글은 나중에 자동으로 다시 분석되지 않습니다.
- Django와 FastAPI 사이의 내부 키 검증이 아직 없습니다.
- 컨테이너별 자원 지표가 수집되지 않고, 요청 수가 실제보다 크게 집계됩니다.
- 위 리본 화면 사진의 점수 범위 표시(`91~100`)는 실제 점수와 맞지 않습니다. 등급은 점수 구간이 아니라 같은 구 안의 순위로 정합니다.
- 구 안의 순위는 `recalc_ribbon_levels` 명령을 실행할 때만 다시 매깁니다. 그 전에 글이나 좋아요가 추가된 중개사무소는 고정 점수 기준의 등급으로 바뀝니다.
- 중개사 계정과 중개사무소를 연결하는 기능이 없습니다. 중개사는 상담 질문을 볼 수 없고, 답변 권한도 사무소별로 나뉘지 않습니다.
- 시연용 예시 글을 넣는 명령(`seed_*`)이 있습니다. 이 글들은 실제 이용 후기가 아닙니다.
- 외부 서버에 배포하지 않았으며, 내 컴퓨터에서만 실행을 확인했습니다.

## 데이터와 개인정보

- 중개사 정보 출처: 국토교통부 V-World
- 감정분석 모델: `Copycats/koelectra-base-v3-generalized-sentiment-analysis`
- 회원 계정 정보와 이용자가 쓴 글, 후기, 상담 내용을 저장합니다.

## 문서와 연락처

- [DB 구조](docs/erd.md) · [리본 점수 공식](docs/ribbon_score_formula.md) · [설계 결정 기록](docs/adr/)
- 김희영 · heeyoungs9210@gmail.com
