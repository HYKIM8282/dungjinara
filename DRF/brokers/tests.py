import io
import re
import shutil
import tempfile

from PIL import Image as PilImage
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.contrib.staticfiles import finders
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.constants import GROUP_BROKER
from brokers.models import RealEstateAgent
from interactions.models import Image
from interactions.tests import make_agent

User = get_user_model()
TEST_MEDIA = tempfile.mkdtemp()   # 테스트 이미지가 실제 media 폴더에 쌓이지 않게


class BrokerReadOnlyTest(TestCase):
    """brokers API가 읽기 전용(쓰기 차단)인지 자동 검증."""

    def test_agent_post_blocked(self):
        """중개사무소 목록에 POST하면 405여야 한다 (쓰기 잠금 ③)."""
        res = self.client.post("/brokers/api/agents/", {})
        self.assertEqual(res.status_code, 405)


def png():
    buf = io.BytesIO()
    PilImage.new("RGB", (4, 4)).save(buf, "PNG")
    return SimpleUploadedFile("a.png", buf.getvalue(), "image/png")


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class BrokerImageUploadTest(TestCase):
    """중개사무소 이미지 — 이미 있으면 올린 본인과 관리자만 바꿀 수 있다."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA, ignore_errors=True)

    def setUp(self):
        self.agent  = make_agent()
        self.owner  = User.objects.create_user("owner1",  password="x")
        self.other  = User.objects.create_user("other1",  password="x")
        self.broker = User.objects.create_user("broker1", password="x")
        self.broker.groups.add(Group.objects.get(name=GROUP_BROKER))
        self.staff  = User.objects.create_user("staff1",  password="x", is_staff=True)
        self.users  = {"본인": self.owner, "다른 회원": self.other, "중개사": self.broker, "관리자": self.staff, "비로그인": None}

    def _reset_images(self, uploaded_by=None):
        self.agent.images.all().delete()
        if uploaded_by:
            return Image.objects.create(
                image=png(), uploaded_by=uploaded_by, object_id=self.agent.pk,
                content_type=ContentType.objects.get_for_model(RealEstateAgent),
            )

    def _upload(self, user):
        c = APIClient()
        if user:
            c.force_authenticate(user=user)
        return c.post(reverse("brokers:broker_image_upload", args=[self.agent.pk]), {"image": png()}, format="multipart").status_code

    def test_replace_only_by_uploader_or_staff(self):
        expected = {"본인": 201, "다른 회원": 403, "중개사": 403, "관리자": 201, "비로그인": 401}
        for who, user in self.users.items():
            with self.subTest(who=who):
                old = self._reset_images(uploaded_by=self.owner)
                self.assertEqual(self._upload(user), expected[who])
                self.assertEqual(Image.objects.filter(pk=old.pk).exists(), expected[who] != 201)   # 거절되면 기존 이미지 유지

    def test_first_upload_by_any_logged_in_user(self):
        for who, user in self.users.items():
            with self.subTest(who=who):
                self._reset_images()
                self.assertEqual(self._upload(user), 201 if user else 401)

    def test_change_button_only_for_uploader_or_staff(self):
        self._reset_images(uploaded_by=self.owner)
        for who, user in self.users.items():
            if user is None:
                continue   # 상세 화면은 로그인해야 열림
            with self.subTest(who=who):
                self.client.force_login(user)
                html = self.client.get(reverse("brokers:broker1_detail", args=[self.agent.pk])).content.decode()
                self.assertEqual('id="btnShowChangePanel"' in html, who in ("본인", "관리자"))


class ScreenPagesTest(TestCase):
    """화면이 오류 없이 열리고, 연결된 CSS·JS·이미지 파일이 실제로 있는지 검증."""

    PUBLIC = ["gateway", "ribbon_guide", "accounts:login", "accounts:signup", "community:board"]
    LOGIN_REQUIRED = ["brokers:dashboard", "brokers:broker1_list", "brokers:broker2_list"]

    def setUp(self):
        self.agent = make_agent()

    def _check(self, url):
        res = self.client.get(url)
        self.assertEqual(res.status_code, 200)
        html = res.content.decode()
        for path in set(re.findall(r'(?:href|src)="/static/([^"?]+)', html)):
            self.assertIsNotNone(finders.find(path), f"{url} 에서 찾을 수 없는 파일: {path}")
        return html

    def test_public_pages_open_without_login(self):
        for name in self.PUBLIC:
            with self.subTest(page=name):
                self._check(reverse(name))

    def test_member_pages_open_after_login(self):
        self.client.force_login(User.objects.create_user("viewer", password="pw"))
        for name in self.LOGIN_REQUIRED:
            with self.subTest(page=name):
                self._check(reverse(name))
        self._check(reverse("brokers:broker1_detail", args=[self.agent.pk]))

    def test_start_page_shows_real_office_count(self):
        """시작 화면의 업소 수는 지어낸 숫자가 아니라 DB의 실제 개수여야 한다."""
        make_agent(jurirno="2222")
        self.assertRedirects(self.client.get("/"), "/gateway/")
        self.assertRegex(self._check(reverse("gateway")), r">2</div>\s*<div[^>]*>등록 중개업소<")

    def test_external_requests_send_site_address_only(self):
        """지도 서버가 출처를 확인할 수 있도록 사이트 주소까지만 보내는 설정이어야 한다."""
        res = self.client.get(reverse("gateway"))
        self.assertEqual(res.headers["Referrer-Policy"], "strict-origin-when-cross-origin")

    def test_ribbon_guide_has_no_score_ranges(self):
        """리본 색은 구별 순위로 정하므로 점수 구간을 안내하면 안 된다."""
        html = self._check(reverse("ribbon_guide"))
        for wrong in ("91–100", "81–90", "61–80"):
            self.assertNotIn(wrong, html)
