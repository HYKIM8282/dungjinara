# ─────────────────────────────────────────────────────────
# accounts/constants.py — 사용자 역할(권한) 단일 출처(SSOT)
# ─────────────────────────────────────────────────────────
# 역할: 이 프로젝트의 "사용자 역할" 이름을 한 곳에서만 정의한다.
#       (community/constants.py 의 TAB_CHOICES 와 동일한 "단일 출처" 패턴)
# 영향: 이 파일이 바뀌면 아래가 같이 영향받는다.
#       - accounts/permissions.py      (is_broker / IsBroker 가 GROUP_BROKER 를 참조)
#       - accounts/views.py            (가입 시 역할 처리)
#       - accounts/migrations/..setup_roles  (이 상수를 보고 그룹을 생성)
# 주의: 4개 역할 중 "실제로 만드는 장고 Group 은 broker 하나"뿐이다.
#       - admin  → 장고 기본 is_staff / is_superuser 로 처리 (그룹 안 만듦)
#       - broker → 장고 Group "broker"          (유일하게 생성하는 그룹)
#       - member → 그룹 없음 = 로그인한 일반 사용자 (기본값, 그룹 안 만듦)
#       - anon   → 비로그인                       (그룹 아님, 정책상의 구분)
# ─────────────────────────────────────────────────────────

# 역할 코드(영문) — 코드에서는 문자열 "broker" 를 직접 쓰지 말고
# 항상 이 상수(ROLE_BROKER)를 import 해서 쓴다. (오타 방지 + 한 곳에서 관리)
ROLE_ADMIN = "admin"
ROLE_BROKER = "broker"
ROLE_MEMBER = "member"
ROLE_ANON = "anon"

# (코드, 화면에 보일 한글 라벨) — community/constants.py 의 TAB_CHOICES 와 같은 형식
ROLE_CHOICES = [
    (ROLE_ADMIN, "관리자"),
    (ROLE_BROKER, "부동산중개사"),
    (ROLE_MEMBER, "일반사용자"),
    (ROLE_ANON, "익명"),
]

# ─────────────────────────────────────────────────────────
# 장고 Group 으로 "실제 생성"하는 역할만 모은 목록
# ─────────────────────────────────────────────────────────
# 역할: 데이터 마이그레이션(setup_roles)이 이 목록을 보고 그룹을 만든다.
# 주의: 지금은 broker 하나뿐. 나중에 그룹이 필요한 역할이 생기면
#       여기에만 추가하면 마이그레이션이 자동으로 만들어 준다.
#       (admin / member / anon 은 그룹을 만들지 않으므로 넣지 않는다.)
# ─────────────────────────────────────────────────────────
GROUP_BROKER = ROLE_BROKER  # "broker"

GROUPS_TO_CREATE = [
    GROUP_BROKER,
]
