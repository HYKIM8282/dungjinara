"""피해사례 가상 시드글 적재 — 발표 데모용.

실행: docker compose exec web python manage.py seed_damage_cases

- 모두 [가상사례] 라벨 명시 + 개인정보 없음(저작권·개인정보 안전).
- 깡통전세는 폼으로 이미 넣어 제외 — 나머지 4유형.
- get_or_create(title) 로 중복 적재 방지(여러 번 실행해도 안전).
- Post 저장 시 community/signals 가 감정분석을 자동 트리거함.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from community.models import Post

CASES = [
    {
        "title": "[가상사례] 한 집을 두 명한테 계약한 부동산 😡",
        "content": (
            "중개사 믿고 전세 계약했는데, 알고 보니 같은 집을 다른 사람한테도 "
            "계약했더라고요. 입주하려니 이미 다른 세입자가… 중개사는 연락두절. "
            "계약서 쓰면 확정일자 받고 전입신고 바로 하세요."
        ),
        "extra_fields": {"피해유형": ["이중계약"], "발생시기": "2024년 겨울"},
    },
    {
        "title": "[가상사례] 계약 끝났는데 보증금 6개월째 안 줘요",
        "content": (
            "전세 만기라 나가는데 집주인이 '다음 세입자 안 구해졌다'며 보증금을 안 줘요. "
            "새집 계약금도 걸어놔서 돈이 묶였어요. 내용증명 보내고 임차권등기명령 "
            "신청했습니다. 비슷한 분들 꼭 증거 모으세요."
        ),
        "extra_fields": {"피해유형": ["보증금미반환"], "발생시기": "2025년 여름"},
    },
    {
        "title": "[가상사례] 지역주택조합 분담금 폭탄 맞았어요",
        "content": (
            "'곧 아파트 지어진다'는 말에 지역주택조합 가입하고 조합비 냈는데, 몇 년째 "
            "토지확보율 미달로 사업이 안 굴러가요. 추가 분담금만 계속 늘고, 탈퇴하려니 "
            "낸 돈도 못 돌려준대요. 지주택은 사업 진행상황 꼭 확인!"
        ),
        "extra_fields": {"피해유형": ["지주택조합비"], "발생시기": "2023~2025년"},
    },
    {
        "title": "[가상사례] 싸게 올라온 매물이 보러 가니 없대요",
        "content": (
            "부동산 앱에서 시세보다 싼 매물 보고 연락했더니 '방금 나갔다'며 더 비싼 "
            "매물을 보여주더라고요. 미끼매물에 낚인 거였어요. 너무 싼 매물은 일단 "
            "의심하고 등록번호 확인하세요."
        ),
        "extra_fields": {"피해유형": ["허위매물"], "발생시기": "2025년 봄"},
    },
]


class Command(BaseCommand):
    help = "피해사례 가상 시드글 적재 (발표 데모용, [가상사례] 라벨)"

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
                    "content": case["content"],
                    "tab": "is_this_normal",
                    "subcategory": "damage_share",
                    "extra_fields": case["extra_fields"],
                    "author": author,
                },
            )
            if is_new:
                created += 1
            self.stdout.write(f"  [{'생성' if is_new else '이미있음'}] {post.title}")

        self.stdout.write(self.style.SUCCESS(
            f"완료 — 새로 {created}건 적재 (작성자: {author.username})"
        ))
