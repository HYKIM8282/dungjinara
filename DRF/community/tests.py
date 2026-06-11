# community/tests.py — 글쓰기 권한 자동 테스트
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, AnonymousUser

from community.permissions import can_write, user_role, WRITE_RULES

User = get_user_model()


class WritePermissionTest(TestCase):
    def setUp(self):
        # 테스트용 가짜 유저 3명 (실제 DB 아님 — 임시 테스트DB에 만들어짐)
        self.member = User.objects.create_user("t_member", password="x")
        self.admin  = User.objects.create_user("t_admin",  password="x", is_staff=True)
        self.broker = User.objects.create_user("t_broker", password="x")
        broker_group, _ = Group.objects.get_or_create(name="broker")
        self.broker.groups.add(broker_group)

    def test_역할판정(self):
        self.assertEqual(user_role(AnonymousUser()), "anon")
        self.assertEqual(user_role(self.member),     "member")
        self.assertEqual(user_role(self.broker),     "broker")
        self.assertEqual(user_role(self.admin),      "admin")

    def test_나라소식은_운영자만(self):
        self.assertFalse(can_write(self.member, "gov_news"))  # 회원 X
        self.assertFalse(can_write(self.broker, "gov_news"))  # 중개사도 X
        self.assertTrue(can_write(self.admin,  "gov_news"))   # 운영자 O

    def test_일반탭은_로그인하면_누구나(self):
        self.assertTrue(can_write(self.member, "commune"))
        self.assertTrue(can_write(self.broker, "commune"))

    def test_비로그인은_전부_차단(self):
        for tab in WRITE_RULES:
            self.assertFalse(can_write(AnonymousUser(), tab))

    def test_모르는_탭은_차단(self):
        self.assertFalse(can_write(self.admin, "없는탭"))
