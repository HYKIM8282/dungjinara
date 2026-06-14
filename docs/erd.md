# 둥지날아 ERD (데이터 구조) · 2026-06-15

> GitHub·VSCode에서 자동 렌더. 발표 6장(데이터 구조)·창업 기술문서 9장에 그대로 사용.
> **3축 구조:** 🏛 brokers(사실·공공데이터) / 🌳 community(경험·글) / 🤖 interactions+sentiment(AI·연결)

---

## 1. 핵심 ERD (발표 슬라이드용 — 8개)

```mermaid
erDiagram
    USER ||--o{ POST : "글 작성"
    USER ||--o{ REVIEW : "중개사 댓글"
    USER ||--o{ COMMENT : "댓글 작성"
    REALESTATEAGENT ||--o{ REVIEW : "대상"
    REALESTATEAGENT ||--o| AGENTRIBBON : "1:1 종합신뢰점수"
    REALESTATEAGENT ||--o{ POST : "관련(선택)"
    POST ||--o{ COMMENT : "GFK 댓글"
    POST ||--o{ RIBBON : "GFK 글리본"
    POST ||--o{ SENTIMENTRESULT : "GFK AI분석"
    REVIEW ||--o{ SENTIMENTRESULT : "GFK AI분석"
    COMMENT ||--o{ SENTIMENTRESULT : "GFK AI분석"

    USER {
        int id PK
        string username
    }
    REALESTATEAGENT {
        int id PK
        string jurirno UK "등록번호(공공데이터)"
        string bsnm_cmpnm "상호"
        string sttus_se_code_nm "영업상태"
        date estbs_end_de "보증종료일"
    }
    POST {
        int id PK
        string title "제목"
        string tab "5탭"
        int author_id FK
        int related_agent_id FK "관련 중개사(선택)"
    }
    REVIEW {
        int id PK
        int agent_id FK
        int author_id FK
        string content "50자"
    }
    COMMENT {
        int id PK
        int author_id FK
        int object_id "GFK 대상(글)"
        string content "300자"
    }
    SENTIMENTRESULT {
        int id PK
        int target_id "GFK 대상"
        float score "점수"
        string label "positive/neutral/negative"
        float ai_probability "FastAPI 결과"
    }
    RIBBON {
        int id PK
        string ribbon_type "top/gem/rich"
        int object_id "GFK 대상(글)"
        float score
    }
    AGENTRIBBON {
        int id PK
        int agent_id FK "1:1"
        int level "0~3"
        float score "0~100"
    }
```

**한 줄 스토리:** 사용자가 글·댓글·중개사댓글을 쓰면 → **AI가 SentimentResult로 분석·저장** → 글엔 **Ribbon(GFK)**, 중개사엔 **AgentRibbon(1:1)** 등급이 붙는다. RealEstateAgent는 **공공데이터(사실)**.

---

## 2. 전체 ERD (산출물용 — 전 모델)

```mermaid
erDiagram
    USER ||--o{ POST : "작성"
    USER ||--o{ REVIEW : "작성"
    USER ||--o{ QUESTION : "질문"
    USER ||--o{ COMMENT : "작성"
    USER ||--o{ POSTLIKE : "좋아요"
    USER ||--o{ POSTBOOKMARK : "북마크"
    USER ||--o{ POSTMETOO : "공감"
    USER ||--o{ POSTVIEW : "조회"
    USER ||--o{ COMMENTLIKE : "좋아요"
    USER ||--o{ COMMENTBOOKMARK : "북마크"
    USER ||--o{ IMAGE : "업로드"

    REALESTATEAGENT ||--o{ REVIEW : "대상"
    REALESTATEAGENT ||--o{ QUESTION : "Q&A 대상"
    REALESTATEAGENT ||--o{ POST : "관련(선택)"
    REALESTATEAGENT ||--o| AGENTRIBBON : "1:1 신뢰점수"

    POST ||--o{ POSTLIKE : "좋아요"
    POST ||--o{ POSTBOOKMARK : "북마크"
    POST ||--o{ POSTMETOO : "나도겪음"
    POST ||--o{ POSTVIEW : "조회"
    POST ||--o{ COMMENT : "GFK 댓글"
    POST ||--o{ RIBBON : "GFK 리본"

    COMMENT ||--o{ COMMENTLIKE : "좋아요"
    COMMENT ||--o{ COMMENTBOOKMARK : "북마크"
    COMMENT ||--o{ COMMENT : "대댓글(self)"

    POST ||--o{ IMAGE : "GFK"
    REVIEW ||--o{ IMAGE : "GFK"
    COMMENT ||--o{ IMAGE : "GFK"
    REALESTATEAGENT ||--o{ IMAGE : "GFK"

    POST ||--o{ SENTIMENTRESULT : "GFK 분석"
    REVIEW ||--o{ SENTIMENTRESULT : "GFK 분석"
    COMMENT ||--o{ SENTIMENTRESULT : "GFK 분석"

    USER {
        int id PK
        string username
        string email
    }
    REALESTATEAGENT {
        int id PK
        string jurirno UK "등록번호"
        string bsnm_cmpnm "상호"
        string brkr_nm "중개업자명"
        string sttus_se_code_nm "영업상태"
        date estbs_end_de "보증종료일"
        float lat
        float lng
    }
    EBBROKERINFO {
        int id PK
        string jurirno "등록번호"
        string bsnm_cmpnm "상호"
        string brkr_asort_code_nm "종별"
        string crqfc_no "자격증번호"
        date crqfc_acqdt "자격취득일"
    }
    POST {
        int id PK
        string title "제목"
        text content "본문"
        string tab "5탭"
        string subcategory "15서브"
        int author_id FK
        int related_agent_id FK "선택"
        int like_count
        int comment_count
    }
    REVIEW {
        int id PK
        int agent_id FK
        int author_id FK
        string content "50자"
    }
    QUESTION {
        int id PK
        int agent_id FK
        int author_id FK
        text content "질문"
        string deal_type "거래유형"
        json wish_conditions "희망조건"
        text answer "중개사 답변"
    }
    COMMENT {
        int id PK
        int author_id FK
        int parent_id FK "대댓글"
        string content "300자"
        int content_type_id FK "GFK"
        int object_id "GFK 대상"
    }
    IMAGE {
        int id PK
        image image
        bool is_primary "대표"
        int uploaded_by_id FK
        int content_type_id FK "GFK"
        int object_id "GFK 대상"
    }
    RIBBON {
        int id PK
        string ribbon_type "top/gem/rich"
        float score
        string model_name "AI모델"
        bool is_manual "수동부여"
        int content_type_id FK "GFK"
        int object_id "GFK 대상(글)"
    }
    AGENTRIBBON {
        int id PK
        int agent_id FK "1:1"
        int level "0~3 등급"
        float score "0~100"
        float public_score "사실30"
        float community_score "활동70"
        int review_count
    }
    SENTIMENTRESULT {
        int id PK
        int target_type_id FK "GFK"
        int target_id "GFK 대상"
        string method "keyword/ai/hybrid"
        float score "종합점수"
        string label "positive/neutral/negative"
        float ai_probability "AI 긍정확률"
        json raw_response "FastAPI 원본"
    }
    POSTLIKE {
        int id PK
        int post_id FK
        int user_id FK
    }
    POSTBOOKMARK {
        int id PK
        int post_id FK
        int user_id FK
    }
    POSTMETOO {
        int id PK
        int post_id FK
        int user_id FK
    }
    POSTVIEW {
        int id PK
        int post_id FK
        int user_id FK "null=익명"
        string session_key "익명세션"
    }
    COMMENTLIKE {
        int id PK
        int comment_id FK
        int user_id FK
    }
    COMMENTBOOKMARK {
        int id PK
        int comment_id FK
        int user_id FK
    }
```

> **EBBROKERINFO**는 공공데이터(중개업자 자격·종별) 독립 테이블 — 위 그림엔 관계선 없이 따로 떠 있음(정상).

---

## 3. 읽는 법 (발표 멘트 포인트)
- **3축:** 🏛 `RealEstateAgent`(공공데이터=사실) → 🌳 `Post`/`Review`/`Comment`(사용자 경험) → 🤖 `SentimentResult`(AI 해석)
- **⭐ GFK(Attachable) 패턴 = 아키텍처 자랑거리:** `Image`·`Comment`·`Ribbon`·`SentimentResult` 네 모델이 **content_type + object_id** 로 *"어디에든 붙는다"*. 글·댓글·중개사 어디든 같은 인프라 재사용 (DRY). → *"리본은 글에든 댓글에든 붙일 수 있는 확장 구조"*
- **AI 파이프라인 흐름:** `Post/Review/Comment` → (Celery+FastAPI) → **`SentimentResult` 저장** → `Ribbon`(글)·`AgentRibbon`(중개사 1:1) 등급
- **법적 안전선:** `Ribbon.clean()`이 **User(사람)에는 리본 부여 차단** → 사람 평가 X, 글·경험에만 도장
