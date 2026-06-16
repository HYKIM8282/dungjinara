# 둥지날아 API 명세서 · v1.0.0

> 자동 생성 산출물입니다. 원본 기계판독용 스펙: [api-schema.yaml](api-schema.yaml) (OpenAPI 3, 37 엔드포인트)
> 이 문서는 발표·리뷰용 **사람이 읽는 인덱스**입니다.

---

## 보는 법 (3가지)

| 방법 | 주소 / 명령 | 용도 |
|---|---|---|
| **Swagger UI** | `http://localhost:8000/api/docs/` | 브라우저에서 클릭·테스트 (발표 캡처용 ★) |
| **Redoc** | `http://localhost:8000/api/redoc/` | 읽기 좋은 문서형 |
| **원본 스키마** | `http://localhost:8000/api/schema/` 또는 [api-schema.yaml](api-schema.yaml) | Postman/코드 임포트 |

> 재생성: `SECRET_KEY=... python manage.py spectacular --file ../docs/api-schema.yaml`

---

## 엔드포인트 요약 (도메인별 37개)

### 🔐 accounts — 회원·인증 (JWT)
| Method | Path | 설명 |
|---|---|---|
| POST | `/accounts/api/signup/` | 회원가입 |
| POST | `/accounts/api/login/` | 로그인 (토큰 발급) |
| POST | `/accounts/api/logout/` | 로그아웃 |
| POST | `/accounts/api/token/refresh/` | 액세스 토큰 갱신 |

### 🏛 brokers — 공인중개사 (공공데이터)
| Method | Path | 설명 |
|---|---|---|
| GET | `/brokers/api/agents/` | 중개사 목록 |
| GET | `/brokers/api/agents/{id}/` | 중개사 상세 (리뷰·리본 포함) |
| POST | `/brokers/api/agents/sync/` | 공공데이터 동기화 |
| GET | `/brokers/api/eb-brokers/` `…/search/` `…/sync/` | 중개업자 자격정보 조회·검색·동기화 |
| POST/DELETE | `/brokers/detail1/{id}/images/upload/` · `/brokers/images/{image_pk}/delete/` | 중개사 이미지 |

### 🌳 community — 커뮤니티 게시판·댓글
| Method | Path | 설명 |
|---|---|---|
| GET/POST | `/community/api/posts/` | 글 목록 / **작성(응답 `meta.task_id` ★비동기 데모)** |
| GET/PUT/DELETE | `/community/api/posts/{id}/` | 글 상세·수정·삭제 |
| GET | `/community/api/posts/hot/` `…/recent/` `…/bookmarked/` | 인기·최신·북마크 |
| POST | `/community/api/posts/{id}/like/` `…/bookmark/` `…/metoo/` | 좋아요·북마크·나도겪음 |
| GET/POST | `/community/api/posts/{id}/comments/` | 댓글 목록 / **작성(응답 `meta.task_id`)** |
| POST | `…/comments/{comment_pk}/like/` `…/bookmark/` | 댓글 반응 |
| POST | `…/upload_image/` (글·댓글) | 이미지 업로드 (GFK) |

### 💬 interactions — 중개사 Q&A
| Method | Path | 설명 |
|---|---|---|
| GET/POST | `/interactions/api/questions/` | 질문 목록·작성 |
| GET | `/interactions/api/questions/{id}/` | 질문 상세 |
| POST | `/interactions/api/questions/{id}/answer/` | 중개사 답변 |

### 🤖 sentiment — AI 감정분석 결과·비동기 상태 ★발표 핵심
| Method | Path | 설명 |
|---|---|---|
| GET | `/sentiment/results/` | AI 분석 결과 목록 (`?target_model=post&target_id=5` 필터) |
| GET | `/sentiment/results/{id}/` | 분석 결과 하나 |
| GET | `/sentiment/task-status/{task_id}/` | **Celery task 상태 폴링** (PENDING→SUCCESS/FAILURE) |

---

## 발표 연결 포인트
- **AI 슬라이드(7장):** `GET /sentiment/results/` 캡처 = "AI 결과가 응답으로 안 끝나고 DB에 저장됨" 증빙
- **비동기 슬라이드(8장):** 글 작성 응답 `meta.task_id` → `GET /sentiment/task-status/<id>/` 폴링 = "비동기 진짜 돈다"
- **산출물 슬라이드(14장):** 이 문서 + Swagger `/api/docs/` 화면 캡처

> ⚠️ 인증: 대부분의 쓰기(글·댓글·질문·반응)는 JWT 로그인 필요. 조회는 공개. 상세는 Swagger에서 자물쇠 아이콘으로 확인.
