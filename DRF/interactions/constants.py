# ─────────────────────────────────────────────────────────
# interactions 앱 단일 출처 — 리본 단계·이모지·임계값 (2026-05-26 신규)
# ─────────────────────────────────────────────────────────
# 역할: 3단계 리본(으뜸/보석/알찬)의 코드키·한글이름·SVG파일명·기본 임계값을 한 곳에.
# 영향:
#   - interactions/models.py     → Ribbon.RIBBON_CHOICES 가 여기를 import
#   - community/tasks.py         → 점수→단계 매핑 함수가 여기 임계값 참조
#   - static/js/community/board.js → SVG 파일명 규칙(top/gem/rich.svg) 일치
# 왜 별도 파일인가:
#   - 같은 리본 정의를 모델/태스크/JS 3곳이 동시에 참조 → DRY 위반 위험
#   - 단계 1개 추가/이모지 1개 교체에 3곳을 동시 수정해야 했음
#   - constants.py 단일 출처면 import 한 줄로 끝
# 주의: 여기엔 "상수"만 둔다. 점수→단계 변환 같은 함수는 interactions/services.py 로.
# ─────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────
# 1) 리본 3단계 정의 (사용자 결정 2026-05-26)
# ─────────────────────────────────────────────────────────
# 색이 진할수록 높은 등급:
#   top  (짙은남색) > gem (라벤더) > rich (하늘)
# 임계값 의미: sentiment score(0~1, positive 기준) 가 이 값 "이상"이면 해당 단계.
#   예) score=0.85 → top 부여 (0.7 이상)
#       score=0.5  → gem 부여 (0.4 이상, 0.7 미만)
#       score=0.1  → rich 부여 (0.0 이상, 0.4 미만)
# 주의: negative 극성 카테고리(피해사례 등)는 score 의 절댓값으로 동일 매핑 적용.
#       극성 판단은 community/constants.py SUB_POLARITY 에서.
RIBBON_LEVELS = [
    # (코드키, 한글이름,    SVG파일명,  기본 임계값[이상이면 이 단계])
    ("top",  "으뜸 리본", "top.svg",  0.7),
    ("gem",  "보석 리본", "gem.svg",  0.4),
    ("rich", "알찬 리본", "rich.svg", 0.0),
]


# ─────────────────────────────────────────────────────────
# 2) 모델 choices 용 추출 (코드키, 한글이름) 짝
# ─────────────────────────────────────────────────────────
# 사용처: interactions/models.py Ribbon.ribbon_type 필드의 choices=...
# DRY: RIBBON_LEVELS 한 군데만 고치면 자동 반영.
RIBBON_CHOICES = [(key, label) for key, label, _, _ in RIBBON_LEVELS]


# ─────────────────────────────────────────────────────────
# 3) SVG 정적 경로 (board.js 에서 조립)
# ─────────────────────────────────────────────────────────
# 사용처: static/js/community/board.js
#   `<img src="${RIBBON_SVG_PATH}${ribbon_type}.svg">` 형태로 조립.
# 변경 시: Django STATIC_URL 및 static/img/ribbon/ 폴더 위치와 일치 필요.
RIBBON_SVG_PATH = "/static/img/ribbon/"