import re
from datetime import date

from django.test import Client, TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.constants import GROUP_BROKER
from brokers.models import RealEstateAgent
from interactions.models import Question, Review

User = get_user_model()


def make_agent(jurirno="1111"):
    """테스트용 중개사무소 1개 — 필수 필드만 채움."""
    return RealEstateAgent.objects.create(
        ld_code="11680", ld_code_nm="강남구", jurirno=jurirno,
        bsnm_cmpnm="테스트공인", brkr_nm="홍길동",
        sttus_se_code="01", sttus_se_code_nm="영업중",
        regist_de=date(2020, 1, 1), last_updt_dt=date(2026, 1, 1),
    )


def _items(resp):
    """페이지네이션(dict) / 비페이지(list) 양쪽에서 목록 꺼내기."""
    data = resp.data
    return data["results"] if isinstance(data, dict) and "results" in data else data


class QnaAnonymousConsultTest(TestCase):
    """❓ 중개사 Q&A — 익명 1:1 상담 (2026-06-11)."""

    def setUp(self):
        self.agent  = make_agent()
        self.member = User.objects.create_user("member1", password="x")   # 질문자
        self.other  = User.objects.create_user("other1",  password="x")   # 무관한 회원
        self.broker = User.objects.create_user("broker1", password="x")   # 중개사
        self.broker.groups.add(Group.objects.get(name=GROUP_BROKER))
        self.staff  = User.objects.create_user("staff1",  password="x", is_staff=True)

    def _post(self, user, **extra):
        c = APIClient(); c.force_authenticate(user=user)
        payload = {"agent": self.agent.id, "content": "상담 문의", **extra}
        return c.post("/interactions/api/questions/", payload, format="json")

    def _list(self, user=None):
        c = APIClient()
        if user:
            c.force_authenticate(user=user)
        return c.get(f"/interactions/api/questions/?agent={self.agent.id}")

    # ── 조건 수집 ────────────────────────────────────────────
    def test_create_with_conditions(self):
        r = self._post(self.member, deal_type="전세",
                       wish_conditions={"household": "신혼", "must_have": ["주차", "반려동물"], "budget": "2억"})
        self.assertEqual(r.status_code, 201, r.content)
        q = Question.objects.get()
        self.assertEqual(q.author, self.member)          # DB엔 진짜 author 저장
        self.assertEqual(q.deal_type, "전세")
        self.assertEqual(q.wish_conditions["must_have"], ["주차", "반려동물"])

    def test_invalid_deal_type_rejected(self):
        self.assertEqual(self._post(self.member, deal_type="없는값").status_code, 400)

    def test_invalid_must_have_rejected(self):
        self.assertEqual(self._post(self.member, wish_conditions={"must_have": ["존재안함"]}).status_code, 400)

    # ── 익명 ────────────────────────────────────────────────
    def test_author_name_is_anonymous(self):
        self._post(self.member, deal_type="전세")
        items = _items(self._list(self.member))   # 본인이 봐도 이름은 '익명'
        self.assertEqual(items[0]["author_name"], "익명")
        self.assertTrue(items[0]["is_mine"])       # 본인 구분은 is_mine 으로

    def test_author_id_is_not_exposed(self):
        self._post(self.member)
        for user in (self.member, self.other, self.broker, self.staff):
            with self.subTest(user=user.username):
                self.assertNotIn("author", _items(self._list(user))[0])   # 작성자 번호는 누구에게도 안 나감

    # ── 1:1 비공개 (건수는 공개, 내용은 가림) ────────────────
    def test_privacy_other_member_sees_count_but_not_content(self):
        self._post(self.member, deal_type="전세", wish_conditions={"budget": "2억"})
        items = _items(self._list(self.other))
        self.assertEqual(len(items), 1)                            # 건수는 보임
        self.assertFalse(items[0]["is_mine"])
        self.assertEqual(items[0]["content"], "🔒 비공개 상담입니다")   # 내용은 가림
        self.assertEqual(items[0]["answer"], "🔒 비공개 답변입니다")
        self.assertEqual(items[0]["deal_type"], "")
        self.assertEqual(items[0]["wish_conditions"], {})

    def test_privacy_broker_sees_all(self):
        self._post(self.member)
        self.assertEqual(len(_items(self._list(self.broker))), 1)  # 중개사는 전체

    def test_privacy_staff_sees_all(self):
        self._post(self.member)
        self.assertEqual(len(_items(self._list(self.staff))), 1)   # 관리자는 전체

    def test_privacy_anon_sees_none(self):
        self._post(self.member)
        self.assertEqual(len(_items(self._list(None))), 0)         # 비로그인 차단

    # ── 질문 수정·삭제 차단 ─────────────────────────────────
    def test_update_and_delete_are_rejected_for_everyone(self):
        self._post(self.member)
        q = Question.objects.get()
        url = f"/interactions/api/questions/{q.id}/"
        cases = [
            ("작성자 본인", self.member, 405),
            ("다른 회원",   self.other,  405),
            ("중개사",      self.broker, 405),
            ("관리자",      self.staff,  405),
            ("비로그인",    None,        401),
        ]
        for who, user, expected in cases:
            c = APIClient()
            if user:
                c.force_authenticate(user=user)
            for method in ("put", "patch", "delete"):
                with self.subTest(who=who, method=method):
                    r = getattr(c, method)(url, {"agent": self.agent.id, "content": "바꾼 내용"}, format="json")
                    self.assertEqual(r.status_code, expected)
        q = Question.objects.get()                       # 지워지지 않았고
        self.assertEqual(q.content, "상담 문의")          # 내용도 그대로

    def test_write_list_and_answer_still_work(self):
        self.assertEqual(self._post(self.member).status_code, 201)            # 질문 쓰기
        q = Question.objects.get()
        self.assertEqual(_items(self._list(self.member))[0]["content"], "상담 문의")   # 목록 보기
        c = APIClient(); c.force_authenticate(user=self.broker)
        r = c.post(f"/interactions/api/questions/{q.id}/answer/", {"answer": "답변입니다"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)                       # 중개사 답변
        self.assertEqual(_items(self._list(self.member))[0]["answer"], "답변입니다")   # 작성자가 답변을 읽음

    # ── 답변 권한: 첫 답변은 중개사, 다시 답변은 관리자 ──────
    def _answer_status(self, user, first_answer):
        q = Question.objects.create(agent=self.agent, author=self.member, content="상담 문의", answer=first_answer)
        c = APIClient()
        if user:
            c.force_authenticate(user=user)
        r = c.post(f"/interactions/api/questions/{q.id}/answer/", {"answer": "새 답변"}, format="json")
        q.refresh_from_db()
        self.assertEqual(q.answer, "새 답변" if r.status_code == 200 else first_answer)   # 거절되면 그대로
        return r.status_code

    def test_first_answer_only_by_broker(self):
        for who, user, expected in [("본인", self.member, 403), ("다른 회원", self.other, 403), ("중개사", self.broker, 200),
                                    ("관리자", self.staff, 403), ("비로그인", None, 401)]:
            with self.subTest(who=who):
                self.assertEqual(self._answer_status(user, first_answer=""), expected)

    def test_reanswer_only_by_staff(self):
        for who, user, expected in [("본인", self.member, 403), ("다른 회원", self.other, 403), ("중개사", self.broker, 403),
                                    ("관리자", self.staff, 200), ("비로그인", None, 401)]:
            with self.subTest(who=who):
                self.assertEqual(self._answer_status(user, first_answer="첫 답변"), expected)

    # ── 답변 권한 (IsBroker) ────────────────────────────────
    def test_answer_requires_broker(self):
        self._post(self.member)
        q = Question.objects.get()
        # 일반 회원 → 403
        c = APIClient(); c.force_authenticate(user=self.other)
        self.assertEqual(c.post(f"/interactions/api/questions/{q.id}/answer/", {"answer": "x"}, format="json").status_code, 403)
        # 중개사 → 200
        c2 = APIClient(); c2.force_authenticate(user=self.broker)
        r = c2.post(f"/interactions/api/questions/{q.id}/answer/", {"answer": "답변입니다"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        q.refresh_from_db()
        self.assertTrue(q.is_answered)


class ReviewDeleteTest(TestCase):
    """후기 삭제 — 본인만, POST 로만, CSRF 토큰이 있어야."""

    def setUp(self):
        self.agent  = make_agent()
        self.owner  = User.objects.create_user("owner1",  password="x")
        self.other  = User.objects.create_user("other1",  password="x")
        self.broker = User.objects.create_user("broker1", password="x")
        self.broker.groups.add(Group.objects.get(name=GROUP_BROKER))
        self.staff  = User.objects.create_user("staff1",  password="x", is_staff=True)
        self.users  = {"본인": self.owner, "다른 회원": self.other, "중개사": self.broker, "관리자": self.staff, "비로그인": None}

    def _request(self, user, method):
        """새 후기를 만들어 요청하고 (상태 코드, 후기가 남아 있는지) 를 돌려준다."""
        review = Review.objects.create(agent=self.agent, author=self.owner, content="후기")
        c = Client()
        if user:
            c.force_login(user)
        r = getattr(c, method)(reverse("interactions:review_delete", args=[review.pk]), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        return r.status_code, Review.objects.filter(pk=review.pk).exists()

    def test_get_and_delete_methods_are_rejected(self):
        for who, user in self.users.items():
            for method in ("get", "delete"):
                with self.subTest(who=who, method=method):
                    self.assertEqual(self._request(user, method), (405, True))

    def test_post_only_by_owner(self):
        expected = {"본인": (200, False), "다른 회원": (403, True), "중개사": (403, True),
                    "관리자": (403, True), "비로그인": (302, True)}   # 302 = 로그인 화면으로 이동
        for who, user in self.users.items():
            with self.subTest(who=who):
                self.assertEqual(self._request(user, "post"), expected[who])

    def test_post_requires_csrf_token(self):
        review = Review.objects.create(agent=self.agent, author=self.owner, content="후기")
        url = reverse("interactions:review_delete", args=[review.pk])
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.owner)
        self.assertEqual(c.post(url).status_code, 403)                     # 토큰 없음 → 거절
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())
        c.cookies["csrftoken"] = "a" * 32
        r = c.post(url, HTTP_X_CSRFTOKEN="a" * 32, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.status_code, 200)                               # 토큰 있음 → 삭제
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_screen_request_gets_json_response(self):
        """broker_detail.js 의 apiClient 와 같은 헤더로 삭제하면 화면 이동(302)이 아니라 JSON 이 온다."""
        for who, user, status, success in [("본인", self.owner, 200, True), ("다른 회원", self.other, 403, False)]:
            with self.subTest(who=who):
                review = Review.objects.create(agent=self.agent, author=self.owner, content="후기")
                c = Client(enforce_csrf_checks=True)
                c.force_login(user)
                page = c.get(reverse("brokers:broker1_detail", args=[self.agent.pk])).content.decode()
                token = re.search(r'"csrfToken"\s*:\s*"([^"]+)"', page).group(1)   # 화면이 JS 에 넘기는 토큰
                r = c.post(
                    reverse("interactions:review_delete", args=[review.pk]),
                    content_type="application/json",
                    HTTP_ACCEPT="application/json",
                    HTTP_X_CSRFTOKEN=token,
                    HTTP_X_REQUESTED_WITH="XMLHttpRequest",
                )
                self.assertEqual(r.status_code, status)
                self.assertEqual(r["Content-Type"], "application/json")
                self.assertEqual(r.json()["success"], success)
                self.assertEqual(Review.objects.filter(pk=review.pk).exists(), not success)
