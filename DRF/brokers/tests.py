from django.test import TestCase


class BrokerReadOnlyTest(TestCase):
    """brokers API가 읽기 전용(쓰기 차단)인지 자동 검증."""

    def test_agent_post_blocked(self):
        """중개사무소 목록에 POST하면 405여야 한다 (쓰기 잠금 ③)."""
        res = self.client.post("/brokers/api/agents/", {})
        self.assertEqual(res.status_code, 405)
