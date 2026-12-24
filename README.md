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
- **신뢰 리본:** 공공데이터와 활동 점수를 합산하고, 같은 구 안에서 상대평가합니다.
- **후기 감정분석:** 글, 후기, 댓글의 긍정·부정을 분석해 저장합니다.
- **커뮤니티와 비공개 상담:** 게시판, 댓글, 중개사와의 1:1 비공개 상담을 제공합니다.

일반 이용자는 평가하지 않습니다. 중개사는 공공데이터와 후기로 평가합니다.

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

- 웹사이트: http://localhost:8000
- API 문서: http://localhost:8000/api/docs/

## 현재 한계

- 감정분석 모델의 정확도를 이 서비스의 데이터로 측정하지 않았습니다.
- 감정분석과 회원 기능의 자동 테스트가 없습니다.
- Django와 FastAPI 사이의 내부 키 검증이 아직 없습니다.
- 컨테이너별 자원 지표가 수집되지 않고, 요청 수가 실제보다 크게 집계됩니다.
- 리본 화면의 점수 범위 표시(`91~100`)가 실제 점수와 맞지 않습니다. 등급은 같은 구 안의 순위로 정해지며, 표시를 고칠 예정입니다.
- 중개사 계정과 중개사무소를 연결하는 기능이 없어, 중개사가 비공개 상담의 질문 내용을 볼 수 없습니다.
- 외부 서버에 배포하지 않았으며, 내 컴퓨터에서만 실행을 확인했습니다.

## 데이터와 개인정보

- 중개사 정보 출처: 국토교통부 V-World
- 감정분석 모델: `Copycats/koelectra-base-v3-generalized-sentiment-analysis`
- 회원 계정 정보와 이용자가 쓴 글, 후기, 상담 내용을 저장합니다.

## 문서와 연락처

- [DB 구조](docs/erd.md) · [설계 결정 기록](docs/adr/)
- 김희영 · heeyoungs9210@gmail.com