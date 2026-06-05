"""나라소식(정책 정보) 시드글 적재 — 발표 데모용.

실행: docker compose exec web python manage.py seed_news_content

- 공식 자료의 '사실'만 요약 + 출처 표기 (저작권 안전 — 원문 복붙 X).
- 둥지날아 ②단계 '공식 링크 안내' 컨셉.
- gov_news 탭 = SUB_POLARITY 'neutral'(정보형)이라 리본 안 달림(정상).
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from community.models import Post

CASES = [
    {
        "title": "[정보] 전세사기 예방 교육·체크리스트 (서울시 공식)",
        "content": (
            "서울주거포털에 전세사기 예방 교육영상(3강)과 e-book이 있어요. "
            "계약 전 단계별 확인법, 등기부등본 보는 법까지 정리돼 있으니 "
            "첫 계약 앞둔 분들 꼭 보세요. (출처: 서울주택도시공사 SH)\n"
            "→ 공식 안내: housing.seoul.go.kr"
        ),
        "tab": "gov_news", "subcategory": "policy_announce",
    },
    {
        "title": "[정보] 악성임대인 명단, 안심전세포털에서 조회하세요",
        "content": (
            "상습적으로 보증금을 안 돌려준 임대인(상습 채무불이행자) 명단을 "
            "안심전세포털에서 직접 조회할 수 있어요. 계약 전 집주인 확인에 "
            "도움돼요. (출처: 주택도시보증공사 HUG)"
        ),
        "tab": "gov_news", "subcategory": "policy_news",
    },
    {
        "title": "[정보] 전세보증금 반환보증, 가입하면 안전해요",
        "content": (
            "HUG·SGI 전세보증금 반환보증에 가입하면 집주인이 보증금을 못 줘도 "
            "보증기관이 대신 돌려줘요. 가입 조건·방법은 안심전세포털에서 "
            "확인하세요. 깡통전세 걱정될 때 특히 유용해요."
        ),
        "tab": "gov_news", "subcategory": "tax_loan_subscription",
    },
]


class Command(BaseCommand):
    help = "나라소식(정책 정보) 시드글 적재 (공식 링크 안내, 출처 표기)"

    def handle(self, *args, **options):
        User = get_user_model()
        author = User.objects.filter(is_superuser=True).first() or User.objects.first()
        if author is None:
            self.stdout.write(self.style.ERROR(
                "작성자로 쓸 user 가 없습니다. admin 계정을 먼저 만들어주세요."
            ))
            return

        created = 0
        for case in CASES:
            post, is_new = Post.objects.get_or_create(
                title=case["title"],
                defaults={
                    "content":     case["content"],
                    "tab":         case["tab"],
                    "subcategory": case["subcategory"],
                    "author":      author,
                },
            )
            if is_new:
                created += 1
            self.stdout.write(f"  [{'생성' if is_new else '이미있음'}] {post.title}")

        self.stdout.write(self.style.SUCCESS(
            f"완료 — 새로 {created}건 적재 (작성자: {author.username})"
        ))
