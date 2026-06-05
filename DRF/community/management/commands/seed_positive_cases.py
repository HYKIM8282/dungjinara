"""긍정·칭찬 시드글 적재 — 발표 데모용.

실행: docker compose exec web python manage.py seed_positive_cases

- 감정분석 '긍정' 데모 균형(피해사례=부정과 짝).
- 칭찬글 2개는 related_agent(중개사) 연결 → 블루리본 점수에 흘러감.
- get_or_create(title) 로 중복 적재 방지.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from brokers.models import RealEstateAgent
from community.models import Post


class Command(BaseCommand):
    help = "긍정·칭찬 시드글 적재 (감정분석 긍정 데모 + 칭찬글 중개사 연결)"

    def handle(self, *args, **options):
        User = get_user_model()
        author = User.objects.filter(is_superuser=True).first() or User.objects.first()
        if author is None:
            self.stdout.write(self.style.ERROR(
                "작성자로 쓸 user 가 없습니다. admin 계정을 먼저 만들어주세요."
            ))
            return

        # 칭찬글 연결용 중개사(첫 번째). 없으면 연결 없이 진행.
        agent = RealEstateAgent.objects.first()

        cases = [
            {
                "title": "드디어 첫 전셋집 계약했어요 😭",
                "content": (
                    "3개월 발품 끝에 좋은 사장님 만나 계약했어요. 등기부등본도 꼼꼼히 "
                    "짚어주시고, 깡통전세 걱정된다니까 보증보험까지 챙겨주셔서 마음 놓고 "
                    "도장 찍었습니다. 첫집이라 떨렸는데 정말 감사했어요!"
                ),
                "tab": "commune", "subcategory": "contract_moving_story",
                "related_agent": None,
            },
            {
                "title": "송파 첫 자취 1년차, 동네 너무 만족 🥰",
                "content": (
                    "처음엔 낯설었는데 이제 단골 카페도 생기고 골목골목 정들었어요. "
                    "교통도 편하고 조용해서 첫 독립 고민하는 분들께 강력 추천합니다!"
                ),
                "tab": "neighborhood", "subcategory": "town_pros_cons",
                "related_agent": None,
            },
            {
                "title": "이 부동산 사장님 진짜 친절해요 👍",
                "content": (
                    "집 보러 다니면서 여러 곳 갔는데, 여기 사장님이 제일 꼼꼼하셨어요. "
                    "등기부 같이 봐주시고 시세도 솔직하게 알려주셔서 믿음이 갔어요. "
                    "첫 계약인데 든든했습니다."
                ),
                "tab": "neighborhood", "subcategory": "praise_broker",
                "related_agent": agent,
            },
            {
                "title": "발품 끝에 만난 좋은 중개사무소 🌟",
                "content": (
                    "급하게 이사해야 했는데 매물도 빨리 찾아주시고, 계약 과정도 하나하나 "
                    "설명해주셔서 안심됐어요. 사후에 문제 생겼을 때도 바로 도와주셔서 "
                    "감사했습니다."
                ),
                "tab": "neighborhood", "subcategory": "praise_broker",
                "related_agent": agent,
            },
        ]

        created = 0
        for case in cases:
            post, is_new = Post.objects.get_or_create(
                title=case["title"],
                defaults={
                    "content":        case["content"],
                    "tab":            case["tab"],
                    "subcategory":    case["subcategory"],
                    "related_agent":  case["related_agent"],
                    "author":         author,
                },
            )
            if is_new:
                created += 1
            link = f" → 중개사#{post.related_agent_id}" if post.related_agent_id else ""
            self.stdout.write(f"  [{'생성' if is_new else '이미있음'}] {post.title}{link}")

        self.stdout.write(self.style.SUCCESS(
            f"완료 — 새로 {created}건 적재 (작성자: {author.username})"
        ))
