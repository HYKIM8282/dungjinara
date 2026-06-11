# ─────────────────────────────────────────────────────────
# community/permissions.py — 카테고리(탭)별 글쓰기 권한
# ─────────────────────────────────────────────────────────
# 역할: "어느 카테고리(탭)에 어느 역할이 글을 쓸 수 있나"를 한 곳에서 정한다(SSOT).
#       글쓰기 길목(serializers.validate)에서 can_write() 하나만 부르면 된다.
# 영향: 이 파일이 import되는 순간(서버 시작 시) WRITE_RULES 키가 실제 탭 키와
#       맞는지 자동 검사한다. 안 맞으면 서버가 아예 안 켜진다(오타 조기 차단).
# 주의: 역할 판정은 "그룹"만 보면 안 된다.
#       - admin  → Django Group이 없다! is_staff/is_superuser로 판정
#       - broker → accounts.permissions.is_broker() 재사용(복붙 금지)
#       - member → 로그인했고 위 둘 다 아님
#       - anon   → 비로그인
# ─────────────────────────────────────────────────────────

from django.core.exceptions import ImproperlyConfigured

# 역할 이름의 단일 출처(accounts) — 문자열 "broker" 직접 쓰지 말고 상수 사용
from accounts.constants import ROLE_ADMIN, ROLE_BROKER, ROLE_MEMBER, ROLE_ANON
# broker 판정은 이미 만들어둔 부품 재사용 (DRY)
from accounts.permissions import is_broker
# 카테고리 키의 단일 출처(community)
from .constants import TAB_CHOICES


# ── ① 규칙표: 어느 탭에 어느 역할이 글 쓸 수 있나 (정답 한 곳) ──────────
WRITE_RULES = {
    "commune":        {ROLE_MEMBER, ROLE_BROKER, ROLE_ADMIN},
    "neighborhood":   {ROLE_MEMBER, ROLE_BROKER, ROLE_ADMIN},
    "is_this_normal": {ROLE_MEMBER, ROLE_BROKER, ROLE_ADMIN},
    "check_with_me":  {ROLE_MEMBER, ROLE_BROKER, ROLE_ADMIN},
    "gov_news":       {ROLE_ADMIN},   # 📢 나라소식 = 운영자만 작성
}


# ── ② 시작 검증: 규칙표 키 ≠ 실제 탭 키면 서버 못 켜게 ────────────────
# TAB_CHOICES = [("commune","🏡..."), ...] 형태라 키만 뽑아 집합으로 만든다.
_VALID_TABS = {key for key, _label in TAB_CHOICES}
if set(WRITE_RULES) != _VALID_TABS:
    raise ImproperlyConfigured(
        "WRITE_RULES 와 TAB_CHOICES 키가 일치하지 않습니다. "
        f"빠진 탭={_VALID_TABS - set(WRITE_RULES)}, "
        f"잘못된 키={set(WRITE_RULES) - _VALID_TABS}"
    )


# ── ③ 역할 판정 ───────────────────────────────────────────────────
def user_role(user):
    """이 사용자의 역할 한 개를 돌려준다. (admin / broker / member / anon)"""
    if not user.is_authenticated:
        return ROLE_ANON
    if user.is_staff or user.is_superuser:   # admin은 그룹이 아니라 staff 플래그!
        return ROLE_ADMIN
    if is_broker(user):                      # broker 그룹 소속 여부 (재사용)
        return ROLE_BROKER
    return ROLE_MEMBER                        # 그 외 = 로그인한 일반 회원


# ── ④ 핵심 함수: 이 사용자가 이 탭에 글 쓸 수 있나? (True / False) ──────
def can_write(user, tab):
    """글쓰기 길목에서 이 함수 하나만 부르면 된다."""
    allowed = WRITE_RULES.get(tab)
    if allowed is None:        # 규칙표에 없는 모르는 탭 = 안전하게 차단
        return False
    return user_role(user) in allowed
