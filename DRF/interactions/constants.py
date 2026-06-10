# ─────────────────────────────────────────────────────────
# interactions 앱 단일 출처 — 리본 단계·SVG·임계값 (2026-05-26 신규, 2026-05-27 갱신)
# ─────────────────────────────────────────────────────────
# 역할: 3단계 리본(top/gem/rich)의 코드키·한글이름·SVG파일명·임계값(글용·중개사용)을 한 곳에.
# 영향:
#   - interactions/models.py       → Ribbon.RIBBON_CHOICES 가 여기를 import
#   - community/tasks.py           → 글 점수→단계 매핑이 RIBBON_LEVELS 임계값 참조
#   - sentiment/services.py        → 중개사 점수→단계 매핑이 AGENT_THRESHOLDS 참조
#   - static/js/community/board.js → SVG 파일명/경로가 여기서 내려보내는 값 사용
# 왜 별도 파일인가:
#   - 같은 리본 정의를 모델/태스크/JS 4곳이 참조 → DRY 위반 위험
#   - 단계 1개 추가/이름 1개 교체에 4곳 동시 수정해야 했음
#   - constants.py 단일 출처면 import 한 줄로 끝
# 주의: 여기엔 "상수"만 둔다. 점수→단계 변환 같은 함수는 interactions/services.py 로.
# ─────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────
# 1) 리본 3단계 정의 (사용자 결정 2026-05-26, 통합 2026-05-27)
# ─────────────────────────────────────────────────────────
# 등급 (코드키): top > gem > rich  (top 이 최상위)
# 시각 매핑   : 색이 진할수록 높은 등급
#   - top  → level3_top.svg  (Dark blue) → 최상위
#   - gem  → level2_gem.svg  (Blue)      → 중간
#   - rich → level1_rich.svg (Sky blue)  → 최하위
# 파일명 prefix(level1/2/3)은 "색 진하기 순서(연→진)"라 등급(낮은→높은)과 동일.
#
# 글용 임계값 의미: sentiment score(0~1, positive 기준)가 이 값 "이상"이면 해당 단계.
#   예) score=0.95 → top      (0.9 이상)
#       score=0.80 → gem      (0.7 이상, 0.9 미만)
#       score=0.60 → rich     (0.5 이상, 0.7 미만)
#       score=0.30 → 리본 없음 (0.5 미만 — 약한 점수엔 안 달아 리본 가치 보존)
# 주의: negative 극성 카테고리(피해사례 등)는 score 의 절댓값으로 동일 매핑 적용.
#       극성 판단은 community/constants.py SUB_POLARITY 에서.
RIBBON_LEVELS = [
    # (코드키, 한글이름,   SVG파일명,           글용 임계값[이상이면 이 단계])
    ("top",  "으뜸 리본", "level3_top.svg",  0.9),
    ("gem",  "보석 리본", "level2_gem.svg",  0.7),
    ("rich", "알찬 리본", "level1_rich.svg", 0.5),
]


# ─────────────────────────────────────────────────────────
# 2) 모델 choices 용 추출 (코드키, 한글이름) 짝
# ─────────────────────────────────────────────────────────
# 사용처: interactions/models.py Ribbon.ribbon_type 필드의 choices=...
# DRY: RIBBON_LEVELS 한 군데만 고치면 자동 반영.
RIBBON_CHOICES = [(key, label) for key, label, _, _ in RIBBON_LEVELS]


# ─────────────────────────────────────────────────────────
# 3) SVG 파일명 매핑 (조립 공식 없이 직접 사용)
# ─────────────────────────────────────────────────────────
# 사용처: interactions/serializers.py RibbonSerializer 에서 svg_url 필드 만들 때
#         또는 board.js 가 응답에 포함된 svg_filename 그대로 사용.
# 형태  : {"top": "level3_top.svg", "gem": "level2_gem.svg", "rich": "level1_rich.svg"}
# DRY   : RIBBON_LEVELS 한 곳에서 자동 추출.
RIBBON_SVG_FILENAMES = {key: filename for key, _, filename, _ in RIBBON_LEVELS}


# ─────────────────────────────────────────────────────────
# 4) SVG 정적 경로
# ─────────────────────────────────────────────────────────
# 사용처: interactions/serializers.py 에서 svg_url = RIBBON_SVG_PATH + filename 조립.
#         board.js 는 응답으로 받은 svg_url 그대로 <img src> 에 박음.
# 변경 시: Django STATIC_URL 및 실제 파일 위치(static/img/interactions/ribbon/)와 일치 필요.
RIBBON_SVG_PATH = "/static/img/interactions/ribbon/"


# ─────────────────────────────────────────────────────────
# 5) 중개사용 임계값 (AgentRibbon 통합 후 — 2026-05-27)
# ─────────────────────────────────────────────────────────
# 글용(RIBBON_LEVELS 4번 칼럼)은 -1~+1 sentiment score 척도.
# 중개사용은 0~100 종합점수(리뷰 평균 - 패널티) 척도라 임계값이 다름.
# AgentRibbon 등급(LEVEL_DARK_BLUE/BLUE/SKY_BLUE)의 점수 구간과 동일:
#   - 91~100점 → top  (LEVEL_DARK_BLUE=3)
#   - 81~ 90점 → gem  (LEVEL_BLUE=2)
#   - 61~ 80점 → rich (LEVEL_SKY_BLUE=1)
#   - 60점 미만 → 리본 부여 안 함 (Ribbon row 자체 미생성)
# 사용처: sentiment/services.py 의 score→ribbon_type 변환 로직.
AGENT_THRESHOLDS = {
    "top":  91,   # 91~100
    "gem":  81,   # 81~ 90
    "rich": 61,   # 61~ 80
}                  # 60 미만 → 리본 없음 (Ribbon 미생성)

# ─────────────────────────────────────────────────────────
# 7) 음의 신호 감점 (2026-06-05 — B 제한장치 b1)
# ─────────────────────────────────────────────────────────
# 보증(공제) 만료 "임박"(coverage_alert status="warning", 30일 이내)이면 공공점수에서 차감.
# 게이트(만료=expired)는 '컷', 임박(warning)은 이 '감점'으로 처리한다.
# 사용처: sentiment/services.py update_agent_ribbon()
COVERAGE_WARNING_PENALTY = 6.0

    
# ── E+ 공공 바닥 cap (2026-06-05 — 자연 방어선 명문화) ──
# 소통 활동이 0이면(community_score=0) 공공점수만으론 리본 컷(61)을 못 넘게 cap.
# 지금은 공공 50 < 61 이라 자동 보장 → 미래에 공공 비중 올려도 안 깨지게 하는 보험.
PUBLIC_ONLY_CAP = 60.0   # 리본 컷(rich=61) 바로 아래


# ─────────────────────────────────────────────────────────
# 8) 리본 점수 가중치 (2026-06-10 — 활동 중심 재설계)
# ─────────────────────────────────────────────────────────
# 정본: docs/ribbon_score_formula.md
# 사실 30 (AI 없음): 보증 유효 + 자격자 비율 (연차 점수 제거 → 신입 차별 방지)
# 활동 70: 긍정 글 언급(AI) + 좋아요 + Q&A 답변율 + 질문 + 공감 + 북마크 (활동 비중 높임)
# 구별 차등(상대평가)은 recalc_ribbon_levels 가 순위로 처리 → 점수 자체는 절대 카운트.
# 숫자만 여기서 바꾸면 공식 조정 끝 (DRY).
SCORE_BOJEUNG        = 15.0   # 보증(공제) 유효 시 만점 (게이트 통과 = 유효)
SCORE_LICENSED_RATIO = 15.0   # 자격자 비율 만점 (자격자/사람전체 × 15)
# 자격자 비율 분류 (EBBrokerInfo.brkr_asort_code_nm 값 기준, 2026-06-10):
#   분자=자격자(공인중개사+중개인) / 분모=사람 전체(+중개보조원). '법인' 行은 사람 아님 → 제외.
LICENSED_TYPES = ['공인중개사', '중개인']               # 자격자 (분자)
STAFF_TYPES    = ['공인중개사', '중개인', '중개보조원']   # 사람 전체 (분모)
SCORE_MENTION        = 30.0   # 긍정 글 언급(AI 긍정도) 만점
SCORE_LIKE           = 15.0   # 좋아요 만점
SCORE_ANSWER_RATE    = 10.0   # Q&A 답변율 만점 (답변 기능 전엔 0 — 잠자는 점수)
SCORE_QUESTION       = 6.0    # 질문 수 만점
SCORE_EMPATHY        = 6.0    # 공감(나도 겪었어요) 만점
SCORE_BOOKMARK       = 3.0    # 북마크 만점
# 만점 도달 기준 (raw 카운트) — 좋아요 등은 절대 카운트, 구별 순위는 recalc 상대평가가 담당
LIKE_FULL_MARK       = 50     # 좋아요 N개 이상이면 만점
QUESTION_FULL_MARK   = 10     # 질문 N개 이상이면 만점
EMPATHY_FULL_MARK    = 5      # 공감 N개 이상이면 만점
BOOKMARK_FULL_MARK   = 10     # 북마크 N개 이상이면 만점

# 상대평가 작은 구 처리 (recalc_ribbon_levels):
#   이 인원 미만인 구는 백분위 대신 순위 3등분 → Dark blue/Blue/Sky blue 가 다 나오게.
SMALL_DISTRICT_SIZE  = 10

# ─────────────────────────────────────────────────────────
# 6) 글 호명 기반 가산 점수 (2026-05-26 신규)
# ─────────────────────────────────────────────────────────
# 흐름: 커뮤니티 글이 sentiment=positive 로 판정되면
#       본문에서 RealEstateAgent.bsnm_cmpnm(사업자상호) 문자열을 매칭하여
#       해당 중개사의 AgentRibbon.score 에 가산점을 누적한다.
# 단위: 한 글에서 같은 중개사가 여러 번 호명돼도 최대 MAX_MENTIONS_PER_POST 회까지만
#       카운트(애국판 조작/점수 폭등 방지). 한 글당 가산 상한 = 0.25 × 4 = +1.0점.
# 사용처: sentiment/services.py extract_mentioned_agents() / bump_agent_score()
#         community/tasks.py     analyze_post_task() positive 분기
# 튜닝 시: 이 값만 바꾸면 끝 (호출부 수정 불필요).
AGENT_SCORE_PER_MENTION = 0.25   # 호명 1회당 가산 점수 (AgentRibbon.score 누적 단위)
MAX_MENTIONS_PER_POST   = 4      # 한 글에서 같은 중개사 호명 최대 카운트 횟수
