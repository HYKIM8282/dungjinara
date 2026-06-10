# ─────────────────────────────────────────────────────────
# 0001_setup_roles — 역할용 장고 Group 자동 생성 (데이터 마이그레이션)
# ─────────────────────────────────────────────────────────
# 역할: migrate 할 때 accounts/constants.py 의 GROUPS_TO_CREATE 목록을 보고
#       장고 Group(지금은 "broker" 하나)을 자동으로 만든다.
# 영향: 실행되면 DB의 auth_group 테이블에 그룹이 생긴다.
#       accounts/permissions.py 의 is_broker() / IsBroker 가 이 그룹을 참조한다.
# 주의: ① Group 모델은 django.contrib.auth 에 있으므로, auth 의 첫 마이그레이션에
#         의존(dependency)을 걸어 Group 테이블이 "먼저" 만들어지도록 보장한다.
#       ② 마이그레이션 안에서는 from ..models import 직접 import 대신
#         apps.get_model("auth", "Group") 으로 가져와야 안전하다(장고 마이그레이션 원칙).
#       ③ get_or_create 라서 여러 번 migrate 해도 그룹이 중복 생성되지 않는다.
#       ④ 되돌릴 때(migrate accounts zero)는 만들었던 그룹을 삭제한다.
# ─────────────────────────────────────────────────────────

from django.db import migrations

# 역할 이름의 단일 출처(SSOT). 그룹 목록이 늘어도 constants.py 만 고치면 된다.
from accounts.constants import GROUPS_TO_CREATE


def create_role_groups(apps, schema_editor):
    """GROUPS_TO_CREATE 에 적힌 이름으로 Group 을 만든다(이미 있으면 그대로 둠)."""
    Group = apps.get_model("auth", "Group")
    for name in GROUPS_TO_CREATE:
        Group.objects.get_or_create(name=name)


def remove_role_groups(apps, schema_editor):
    """되돌릴 때: 이 마이그레이션이 만들었던 그룹을 삭제한다."""
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=GROUPS_TO_CREATE).delete()


class Migration(migrations.Migration):

    dependencies = [
        # auth 의 첫 마이그레이션(Group 테이블 생성) 이후에 실행되도록 보장
        ("auth", "__first__"),
    ]

    operations = [
        migrations.RunPython(create_role_groups, remove_role_groups),
    ]
