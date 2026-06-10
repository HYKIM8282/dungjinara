# ─────────────────────────────────────────────────────────
# accounts/permissions.py — 역할 기반 권한 판별 (재사용 부품 "현관 도장")
# ─────────────────────────────────────────────────────────
# 역할: "이 사용자가 무슨 역할인가?"를 판단하는 로직을 한 곳에 모은다.
#       뷰마다 user.groups.filter(...) 를 복붙하지 않고, 여기서 import 해서 쓴다(DRY).
# 영향: 다음 단계 A 에서 interactions/views.py 의 QuestionViewSet.answer() 에
#       IsBroker 를 끼워 "중개사만 답변" 을 적용한다.
# 주의: 그룹 이름을 코드에 "broker" 라고 직접 쓰지 말고, 항상
#       accounts/constants.py 의 GROUP_BROKER 를 import 해서 쓴다(단일 출처).
# ─────────────────────────────────────────────────────────

from rest_framework.permissions import BasePermission

from accounts.constants import GROUP_BROKER


# ── 헬퍼 함수 ─────────────────────────────────────────────
def is_broker(user):
    """이 사용자가 'broker' 그룹(부동산중개사)에 속하는가? (True / False)

    - 비로그인(익명)이면 False
    - is_staff / superuser 라고 해서 broker 인 것은 아니다 (별개 판정)
    """
    return (
        user.is_authenticated
        and user.groups.filter(name=GROUP_BROKER).exists()
    )


# ── DRF 권한 클래스 ───────────────────────────────────────
# 역할: 뷰/ViewSet 의 permission_classes 에 넣으면 broker 그룹만 통과시킨다.
# 사용 예(다음 단계 A 에서):
#     from accounts.permissions import IsBroker
#     class QuestionViewSet(...):
#         @action(detail=True, methods=["post"],
#                 permission_classes=[IsAuthenticated, IsBroker])
#         def answer(self, request, pk=None): ...
class IsBroker(BasePermission):
    """부동산중개사(broker 그룹)만 허용하는 권한."""

    message = "부동산중개사만 사용할 수 있는 기능입니다."

    def has_permission(self, request, view):
        return is_broker(request.user)
