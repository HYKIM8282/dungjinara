# ─────────────────────────────────────────────────────────
# community 카테고리·규칙 단일 출처 (2026-05-26 신규)
# ─────────────────────────────────────────────────────────
# 역할: 6탭(메인 5탭 + 가상 1줄) + 서브 15개 + 글 규칙을 한 곳에 박는다.
# 영향:
#   - community/models.py        → Post.category/subcategory choices
#   - community/serializers.py   → 탭↔서브 검증, 50자 제한, 필수입력 체크
#   - community/views.py         → 가상탭(인기/최근/저장) 필터·정렬
#   - community/admin.py         → 드롭다운
#   - templates/community/       → 메뉴·폼 렌더링
# 왜 별도 파일인가:
#   - 같은 choices를 5개 파일이 동시에 참조 → DRY 위반 위험
#   - 카테고리 한 글자만 바꿔도 5곳 동시 수정해야 했음
#   - constants.py 단일 출처면 import 한 줄로 끝
# 주의: 여기엔 "상수"만 둔다. 함수·로직은 services.py / serializers.py 로.
# ─────────────────────────────────────────────────────────


# ─────────────────────────────────────────────────────────
# 1) 메인 탭 5개 (사용자가 글 쓸 때 고르는 큰 분류)
# ─────────────────────────────────────────────────────────
# 가상탭(🔥인기 / 🆕최근 / ⭐저장)은 글쓰기 X — DB에 저장 안 됨, view 액션으로만.
# 그래서 여기엔 메인 5탭만 박는다.
TAB_CHOICES = [
    ("commune",        "🏡 소통소통"),
    ("neighborhood",   "📍 우리 동네 이야기"),
    ("gov_news",       "📢 나라소식"),
    ("is_this_normal", "❓ 잠깐만! 이게 정상인가요?"),
    ("check_with_me",  "📋 계약서 같이 봐요"),
]


# ─────────────────────────────────────────────────────────
# 2) 서브 카테고리 15개 (탭 안에서 더 세분화)
# ─────────────────────────────────────────────────────────
# 슬러그(영문)는 DB에 저장될 값. 라벨(한글)은 화면에 표시될 값.
# 탭별 분포: commune 3 / neighborhood 4 / gov_news 3 / is_this_normal 3 / check_with_me 2 = 15
SUB_CHOICES = [
    # 🏡 commune (3)
    ("always_searching",      "늘 구하는 집"),
    ("viewing_review",        "집 보러 다닌 후기"),
    ("contract_moving_story", "계약 ~ 이사 경험담"),

    # 📍 neighborhood (4) — '소통의 창'
    ("praise_broker",   "칭찬하고 싶은 부동산"),       # brokers 앱 링크연동
    ("town_pros_cons",  "우리 동네 자랑·단점"),
    ("town_news",       "동네 새로운 소식"),           # 공사·시설
    ("redev_channel",   "재건축·재개발 소통방"),       # 단지·구역별 채널

    # 📢 gov_news (3) — '정책 정보마당'
    ("policy_announce",     "정책 발표·해석"),         # "뉴스와 반대로" 역발상 의견 가능
    ("tax_loan_subscription", "세금·대출·청약"),
    ("policy_news",         "정책뉴스"),

    # ❓ is_this_normal (3) — '호구인가요? 사기?'
    ("owner_normal",  "집주인이 이래도 되나요?"),     # 시설·하자·관리비 흡수
    ("broker_normal", "부동산이 이래도 되나요?"),     # brokers 링크연동
    ("damage_share",  "피해 사례 공유"),               # 행정처분 DB·신고 가이드

    # 📋 check_with_me (2) — '다들 알고 나만 몰라'
    ("contract_review",   "계약 전 검토 요청"),       # 체크리스트 자동 생성
    ("contract_follow_up","계약 후속: 갱신·보증금·중도해지"),
]


# ─────────────────────────────────────────────────────────
# 3) 탭 ↔ 서브 매핑 (정합성 검증용)
# ─────────────────────────────────────────────────────────
# serializer에서 "이 탭에 이 서브가 속하나?" 검증할 때 사용.
# 예: tab=commune 인데 sub=contract_review 면 차단.
TAB_TO_SUBS = {
    "commune": [
        "always_searching",
        "viewing_review",
        "contract_moving_story",
    ],
    "neighborhood": [
        "praise_broker",
        "town_pros_cons",
        "town_news",
        "redev_channel",
    ],
    "gov_news": [
        "policy_announce",
        "tax_loan_subscription",
        "policy_news",
    ],
    "is_this_normal": [
        "owner_normal",
        "broker_normal",
        "damage_share",
    ],
    "check_with_me": [
        "contract_review",
        "contract_follow_up",
    ],
}


# ─────────────────────────────────────────────────────────
# 4) 서브별 추가 입력 필드 (extra_fields JSONField 에 들어갈 키)
# ─────────────────────────────────────────────────────────
# memory [project-community-policy-board] 2단계 SHOULD:
#   - 필수 입력은 "피해사례공유" + "계약전검토요청" 2개 서브만 강제
#   - 나머지는 권장(회색 표시, 미입력도 저장 가능)
# 사용처: serializer.validate() 에서 빈 값 차단(필수) or 회색 표시(권장)
REQUIRED_EXTRA_FIELDS = {
    "damage_share":     ["피해유형", "발생시기"],
    "contract_review":  ["계약유형", "체크포인트"],
}

OPTIONAL_EXTRA_FIELDS = {
    "policy_announce":  ["정책명"],
    "praise_broker":    ["중개사명", "좋았던점"],   # 중개사명→related_agent 연결 + 칭찬 포인트(PRAISE_POINT_CHOICES)
    "always_searching": ["집유형", "가구형태", "희망지역"],   # 매물 조건 (HOME_TYPE/LIFESTAGE_CHOICES)
    "owner_normal":     ["문제유형"],          # 집주인 문제 (OWNER_PROBLEM_CHOICES)
    "broker_normal":    ["문제유형"],          # 부동산 문제 (BROKER_PROBLEM_CHOICES)
    "town_pros_cons":   ["동네명", "동네특징"],               # 동네 자랑·단점 (TOWN_FEATURE_CHOICES)
    "viewing_review":   ["동네", "집유형", "후기포인트"],     # 집 보러 다닌 후기 (HOME_TYPE/VIEWING_POINT)
    "redev_channel":    ["구역명", "진행상황"],               # 재건축·재개발 소통방 (REDEV_STAGE_CHOICES)
}


# ─────────────────────────────────────────────────────────
# 4-1) 피해유형 선택지 (2026-06-04) — damage_share extra_fields['피해유형'] 허용 값
# ─────────────────────────────────────────────────────────
# 단일 출처: 글쓰기 폼 체크박스 + serializer 화이트리스트 검증 + AI 정답 라벨로 동시 사용.
DAMAGE_TYPE_CHOICES = [
    "깡통전세",
    "이중계약",
    "보증금미반환",
    "지주택조합비",
    "허위매물",
]


# ─────────────────────────────────────────────────────────
# 4-2) 칭찬 포인트 선택지 (2026-06-05) — praise_broker extra_fields['좋았던점'] 허용 값
# ─────────────────────────────────────────────────────────
# 단일 출처: 칭찬 부동산 폼 체크박스 + serializer 검증. 중개사 연결(related_agent)과 함께 리본 신호.
PRAISE_POINT_CHOICES = [
    "친절해요",
    "꼼꼼해요",
    "시세 정직",
    "사후관리 좋음",
    "응답 빠름",
]


# ─────────────────────────────────────────────────────────
# 4-3) 문제유형 선택지 (2026-06-05) — '이게 정상인가요?' 탭 구조화 입력
# ─────────────────────────────────────────────────────────
# 단일 출처: 글쓰기 폼 체크박스 + serializer 검증. 유형별 모아보기(필터)에 사용.
# owner_normal(집주인) / broker_normal(부동산) extra_fields['문제유형'] 허용 값.
OWNER_PROBLEM_CHOICES = [
    "시설수리 미흡",
    "하자 방치",
    "관리비 과다·불투명",
    "보증금 분쟁",
    "일방적 계약변경",
]
BROKER_PROBLEM_CHOICES = [
    "과장·허위 광고",
    "이중계약",
    "수수료 과다",
    "설명 불충분",
    "미끼매물",
]


# ─────────────────────────────────────────────────────────
# 4-4) 늘 구하는 집 선택지 (2026-06-05) — always_searching 매물 조건(드롭다운)
# ─────────────────────────────────────────────────────────
# 단일 출처: 글쓰기 폼 드롭다운 + serializer 검증. 조건별 매칭(필터)에 사용.
HOME_TYPE_CHOICES = ["전세", "월세", "매매"]
LIFESTAGE_CHOICES = ["1인가구", "신혼부부", "노년", "아이있음", "5인이상"]


# ─────────────────────────────────────────────────────────
# 4-5) 동네 특징(town_pros_cons) + 집보기 후기 포인트(viewing_review) (2026-06-05)
# ─────────────────────────────────────────────────────────
TOWN_FEATURE_CHOICES  = ["교통 편리", "조용함", "편의시설 많음", "치안 좋음", "학군 좋음"]
VIEWING_POINT_CHOICES = ["채광 좋음", "구조 좋음", "수압 좋음", "방음 잘됨", "옵션 많음"]


# ─────────────────────────────────────────────────────────
# 4-6) 계약 전 검토(contract_review) + 재개발(redev_channel) 선택지 (2026-06-06)
# ─────────────────────────────────────────────────────────
# 단일 출처: 글쓰기 폼 체크박스/드롭다운 + serializer 검증으로 동시 사용.
# 기획 의도: "계약 전 10분 체크리스트"(안전장치) + "단지·구역별 소통방".
CONTRACT_TYPE_CHOICES       = ["전세", "월세", "매매"]   # 계약유형 (HOME_TYPE_CHOICES 와 동일)
CONTRACT_CHECKPOINT_CHOICES = ["등기부등본", "근저당", "보증금 보증보험", "전입신고", "특약사항"]
REDEV_STAGE_CHOICES         = ["조합설립인가", "사업시행인가", "관리처분인가", "이주·철거", "착공·분양"]


# ─────────────────────────────────────────────────────────
# 5) 레거시 카테고리 → 새 (탭, 서브) 매핑
# ─────────────────────────────────────────────────────────
# memory Q3 = (A) 일괄 이전. 기존 36개 글의 category 필드 값을
# 데이터 마이그레이션(RunPython)에서 자동 변환할 때 이 dict 참조.
# 변환 후엔 모델에서 레거시 choices 항목 제거 가능.
LEGACY_TO_NEW = {
    # 기존 새 5종 (subcategory 채우기)
    "first_home_story":   ("commune",        "viewing_review"),
    "is_this_normal":     ("is_this_normal", "owner_normal"),
    "check_with_me":      ("check_with_me",  "contract_review"),
    "neighborhood_story": ("neighborhood",   "town_pros_cons"),
    "gov_news":           ("gov_news",       "policy_announce"),
    # 진짜 레거시 3종 (기본값으로 commune 흡수)
    "latest":             ("commune", "viewing_review"),
    "hot":                ("commune", "viewing_review"),
    "region":             ("commune", "viewing_review"),
}


# ─────────────────────────────────────────────────────────
# 6) 글 성격 제한 상수
# ─────────────────────────────────────────────────────────
# memory 1단계 MUST: 본문 50자 제한 + 욕설필터 + 링크 자동추출 + 제목 prefix
# 여기엔 길이 상수만. 욕설 사전은 sentiment/lexicons/slang.py 에서 import.
CONTENT_MAX_LENGTH = 1000   # 본문 1000자 (2026-06-04 50→1000 확대. community 규칙 — brokers 댓글에도 같은 값 재활용 예정)
TITLE_MAX_LENGTH   = 80   # 제목 (현재 Post.title 과 동일 — 단일 출처로 끌어옴)


# ─────────────────────────────────────────────────────────
# 7) 카테고리별 점수 극성 — 리본 자동 부여 시 방향 결정 (2026-05-26 신규)
# ─────────────────────────────────────────────────────────
# 역할: sentiment AI 점수(-1~+1) 가 나올 때, 카테고리에 따라
#       "긍정 점수가 좋은 글" vs "부정 점수가 가치 있는 글" 을 구분.
# 사용처: interactions/services.py::score_to_ribbon() (예정) 에서 import.
# 분류 기준:
#   - positive: 글이 긍정적일수록 가치 있음 (칭찬·후기·경험담)
#   - negative: 글이 부정적일수록 가치 있음 (피해 경고·문제 제기)
#                → 절댓값 기준으로 RIBBON_LEVELS 임계값 매핑
#   - neutral : 점수 극성보다 정보량이 중요 (정책·계약 정보형)
#                → 1단계에서는 일단 절댓값 매핑, 향후 글자수·구체성 가중치 추가 예정
# 주의: 여기에 명시 안 한 서브는 DEFAULT_POLARITY("positive") 로 자동 처리.
#       DRY — 7개만 명시하면 나머지 8개는 기본값 흡수.
# ─────────────────────────────────────────────────────────
SUB_POLARITY = {
    # 🔻 negative — 부정 점수가 클수록 "가치 있는 글" (피해/경고 글)
    "damage_share":  "negative",   # 피해 사례 공유
    "broker_normal": "negative",   # 부동산이 이래도 되나요?
    "owner_normal":  "negative",   # 집주인이 이래도 되나요?

    # ⚪ neutral — 정보형 (점수 극성보다 정보량 중요)
    "policy_announce":       "neutral",   # 정책 발표·해석
    "tax_loan_subscription": "neutral",   # 세금·대출·청약
    "policy_news":           "neutral",   # 정책뉴스
    "contract_review":       "neutral",   # 계약 전 검토 요청
    "contract_follow_up":    "neutral",   # 계약 후속

    # 🔺 positive (명시 생략) — 명시 안 한 7개 서브는 DEFAULT_POLARITY 흡수:
    #   praise_broker / town_pros_cons / town_news / redev_channel /
    #   always_searching / viewing_review / contract_moving_story
}

# 위 dict 에 없는 서브카테고리의 기본 극성
DEFAULT_POLARITY = "positive"
