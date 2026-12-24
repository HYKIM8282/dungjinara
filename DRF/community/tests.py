# community/tests.py — 글쓰기 권한 자동 테스트
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, AnonymousUser

from brokers.models import RealEstateAgent
from community.management.commands import seed_positive_cases
from community.models import Post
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


class SeedPositiveCasesTest(TestCase):
    """예시 칭찬글 — 실제 후기로 보이거나 실제 중개사무소의 점수를 올리면 안 된다."""

    def setUp(self):
        self.author = User.objects.create_superuser("t_root", password="x")
        self.agent  = RealEstateAgent.objects.create(
            ld_code="11680", ld_code_nm="강남구", jurirno="T-SEED-0001",
            bsnm_cmpnm="테스트중개사무소", brkr_nm="홍길동",
            sttus_se_code="1", sttus_se_code_nm="영업중",
            regist_de=date(2020, 1, 1), last_updt_dt=date(2026, 1, 1),
        )

    def _run(self):
        call_command("seed_positive_cases", stdout=StringIO())

    def _assert_all_labeled_and_unlinked(self):
        self.assertEqual(Post.objects.count(), 4)
        for post in Post.objects.all():
            with self.subTest(title=post.title):
                self.assertTrue(post.title.startswith(seed_positive_cases.LABEL))
                self.assertIsNone(post.related_agent_id)

    def test_라벨이_붙고_중개사와_연결되지_않는다(self):
        self._run()
        self._assert_all_labeled_and_unlinked()

    def test_두번_실행해도_늘어나지_않는다(self):
        self._run()
        self._run()
        self._assert_all_labeled_and_unlinked()

    def test_예전에_넣은_글은_고쳐진다(self):
        self._run()
        old = Post.objects.get(title__contains="진짜 친절해요")
        # 예전 버전이 넣던 모양으로 되돌린다 — 라벨 없음 + 실제 중개사 연결
        Post.objects.filter(pk=old.pk).update(
            title=old.title.replace(seed_positive_cases.LABEL, ""), related_agent=self.agent,
        )
        self._run()
        self._assert_all_labeled_and_unlinked()
        self.assertTrue(Post.objects.filter(pk=old.pk).exists())   # 지우지 않고 고친다
