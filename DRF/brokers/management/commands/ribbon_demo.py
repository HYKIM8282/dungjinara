"""🧪 AgentRibbon 점수 공식 컬테스트 — 4가지 트리거 시나리오 시뮬레이션.

사용법:
    python manage.py ribbon_demo                  # 시나리오 1→2→3→4 누적 실행
    python manage.py ribbon_demo --scenario 1     # 시나리오 1만
    python manage.py ribbon_demo --scenario 2     # 시나리오 2만 (1은 누적 안 됨)
    python manage.py ribbon_demo --reset          # 임시 데이터 초기화 후 시작
    python manage.py ribbon_demo --cleanup        # 임시 부동산·사용자 완전 삭제

시나리오:
    1) Review 작성/수정 트리거       — 댓글 sentiment 부분 점수 변동
    2) Post 작성/수정 트리거         — 글 sentiment 부분 점수 변동
    3) 좋아요 / 북마크 시그널        — 인터랙션 부분 점수 변동 (자동 트리거)
    4) 조회수 변동                   — 인터랙션 부분 점수 변동 (수동 트리거)

식별자:
    부동산 jurirno = 'DEMO-RIBBON-0001'  (cleanup 시 prefix 'DEMO-RIBBON-' 매칭)
    사용자 username = '__ribbon_demo_user__'

주의 — 임시 코드:
    이 명령은 컬테스트용. 실제 서비스 데이터에 영향 주지 않도록
    임시 부동산 1개를 별도로 만들고 그 안에서만 작업.
    실 데이터 테스트하려면 ribbon_demo 끝나고 --cleanup 으로 정리.
"""
from contextlib import contextmanager
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models.signals import post_save


# 임시 식별자 — cleanup 시 이 prefix 로 매칭
DEMO_JURIRNO = 'DEMO-RIBBON-0001'
DEMO_USERNAME = '__ribbon_demo_user__'


# ─────────────────────────────────────────────────────────
# 데모 동안 community Post post_save 시그널 일시 차단
# ─────────────────────────────────────────────────────────
# 이유: Post.objects.create() 가 signal → Celery → 실제 FastAPI 호출 트리거.
#       데모는 SentimentResult 를 직접 박으므로 진짜 FastAPI 호출이 끼면 충돌.
# 대상: community.signals.analyze_on_post_save (Post 생성 시 sentiment 분석)
# 유지: PostLike/PostBookmark 시그널은 그대로 — 시나리오 3 자동 트리거 필요.
# ─────────────────────────────────────────────────────────
@contextmanager
def _disconnect_post_analysis_signal():
    from community import signals as cs
    from community.models import Post

    post_save.disconnect(cs.analyze_on_post_save, sender=Post)
    try:
        yield
    finally:
        post_save.connect(cs.analyze_on_post_save, sender=Post)


class Command(BaseCommand):
    help = '🧪 AgentRibbon 점수 공식 컬테스트 — 4가지 트리거 시나리오'

    def add_arguments(self, parser):
        parser.add_argument(
            '--scenario', type=str, default='all',
            choices=['1', '2', '3', '4', 'all'],
            help='실행할 시나리오 번호 (기본: all)',
        )
        parser.add_argument(
            '--reset', action='store_true',
            help='시작 전 임시 부동산의 기존 데이터(Review/Post/Like/Bookmark/Ribbon) 청소',
        )
        parser.add_argument(
            '--cleanup', action='store_true',
            help='임시 부동산·사용자 완전 삭제 후 종료',
        )

    def handle(self, *args, **opts):
        if opts['cleanup']:
            self._cleanup_all()
            return

        agent = self._get_or_create_test_agent()
        user = self._get_or_create_test_user()

        if opts['reset']:
            self._reset_test_data(agent)
            self.stdout.write(self.style.WARNING('🔄 임시 데이터 초기화 완료\n'))

        scenarios = (
            ['1', '2', '3', '4']
            if opts['scenario'] == 'all'
            else [opts['scenario']]
        )

        with _disconnect_post_analysis_signal():
            if '1' in scenarios:
                self.scenario_1_review(agent, user)
            if '2' in scenarios:
                self.scenario_2_post(agent, user)
            if '3' in scenarios:
                self.scenario_3_interactions(agent, user)
            if '4' in scenarios:
                self.scenario_4_view(agent, user)

        self.stdout.write(self.style.SUCCESS('\n✅ 시뮬레이션 완료'))
        self.stdout.write(
            '   다른 시나리오: python manage.py ribbon_demo --scenario [1|2|3|4]'
        )
        self.stdout.write(
            '   처음부터:   python manage.py ribbon_demo --reset'
        )
        self.stdout.write(
            '   정리:       python manage.py ribbon_demo --cleanup'
        )

    # ─────────────────────────────────────────────────────
    # 시나리오 ① Review 작성/수정 트리거
    # ─────────────────────────────────────────────────────
    def scenario_1_review(self, agent, user):
        from interactions.models import Review
        from sentiment.models import SentimentResult
        from sentiment.services import update_agent_ribbon

        self._banner('시나리오 1', 'Review 작성/수정 트리거')
        self.stdout.write(
            '  → 댓글 3건 생성 (긍정 2 + 부정 1) + SentimentResult 직접 삽입'
        )

        # 이 시나리오 데이터만 청소 (Post/Like 는 다른 시나리오에서 사용)
        review_ct = ContentType.objects.get_for_model(Review)
        existing_ids = list(
            Review.objects.filter(agent=agent).values_list('id', flat=True)
        )
        if existing_ids:
            SentimentResult.objects.filter(
                target_type=review_ct, target_id__in=existing_ids
            ).delete()
            Review.objects.filter(id__in=existing_ids).delete()

        # (본문, AI 점수 -1~+1, 라벨) — 실제 FastAPI 호출 없이 fake 결과 박기
        fake_reviews = [
            ('정말 친절하게 안내해주셨어요',  0.85, 'positive'),
            ('계약 진행이 매끄러웠습니다',    0.65, 'positive'),
            ('연락이 잘 안 됨',              -0.40, 'negative'),
        ]
        for content, score, label in fake_reviews:
            review = Review.objects.create(
                agent=agent, author=user, content=content,
            )
            SentimentResult.objects.create(
                target_type=review_ct, target_id=review.id,
                score=score, label=label, method='ai',
                model_version='demo-1.0',
            )
            self.stdout.write(
                f'    + Review #{review.id} "{content[:20]}…" score={score:+.2f} ({label})'
            )

        # 점수 공식 발화
        ribbon = update_agent_ribbon(agent)
        self._report(agent, ribbon)

    # ─────────────────────────────────────────────────────
    # 시나리오 ② Post 작성/수정 트리거 (related_agent 매칭)
    # ─────────────────────────────────────────────────────
    def scenario_2_post(self, agent, user):
        from community.models import Post
        from sentiment.models import SentimentResult
        from sentiment.services import update_agent_ribbon

        self._banner('시나리오 2', 'Post 작성/수정 트리거 (related_agent FK)')
        self.stdout.write(
            '  → Post 2건 생성 (긍정 + 중립) + SentimentResult 삽입 (related_agent 매칭)'
        )

        # 이전 시나리오 2 잔재 청소 (Like/Bookmark 도 cascade 로 따라옴)
        post_ct = ContentType.objects.get_for_model(Post)
        existing_ids = list(
            Post.objects.filter(related_agent=agent).values_list('id', flat=True)
        )
        if existing_ids:
            SentimentResult.objects.filter(
                target_type=post_ct, target_id__in=existing_ids
            ).delete()
            Post.objects.filter(id__in=existing_ids).delete()

        fake_posts = [
            (
                '첫 집을 여기서 얻었어요',
                '진짜 좋은 부동산이에요 사장님 너무 친절해요!',
                0.90, 'positive',
            ),
            (
                '계약 후기',
                '평범한 진행이었습니다',
                0.10, 'neutral',
            ),
        ]
        for title, content, score, label in fake_posts:
            post = Post.objects.create(
                title=title, content=content,
                tab='neighborhood', subcategory='praise_broker',
                author=user, related_agent=agent,
            )
            SentimentResult.objects.create(
                target_type=post_ct, target_id=post.id,
                score=score, label=label, method='ai',
                model_version='demo-1.0',
            )
            self.stdout.write(
                f'    + Post #{post.id} "{title[:20]}…" score={score:+.2f} ({label})'
            )

        ribbon = update_agent_ribbon(agent)
        self._report(agent, ribbon)

    # ─────────────────────────────────────────────────────
    # 시나리오 ③ 좋아요 / 북마크 시그널 트리거 (자동)
    # ─────────────────────────────────────────────────────
    def scenario_3_interactions(self, agent, user):
        from community.models import Post, PostLike, PostBookmark
        from interactions.models import AgentRibbon

        self._banner('시나리오 3', '좋아요 / 북마크 시그널 (자동 트리거)')

        posts = list(Post.objects.filter(related_agent=agent))
        if not posts:
            self.stdout.write(self.style.WARNING(
                '  ⚠ 시나리오 2 먼저 실행 필요. `--scenario 2` 후 다시 시도'
            ))
            return

        target = posts[0]
        self.stdout.write(
            f'  → 첫 글 #{target.id} "{target.title[:20]}…" 에 좋아요 + 북마크 추가'
        )
        self.stdout.write(
            '     (community/signals.py 의 post_save 시그널이 자동으로 update_agent_ribbon 호출)'
        )

        # signal 자동 트리거 — update_agent_ribbon 직접 호출 안 함
        PostLike.objects.get_or_create(post=target, user=user)
        PostBookmark.objects.get_or_create(post=target, user=user)

        # 결과 확인
        agent.refresh_from_db()
        ribbon = AgentRibbon.objects.filter(agent=agent).first()
        self._report(agent, ribbon)

    # ─────────────────────────────────────────────────────
    # 시나리오 ④ 조회수 변동 (수동 트리거)
    # ─────────────────────────────────────────────────────
    def scenario_4_view(self, agent, user):
        from community.models import Post
        from sentiment.services import update_agent_ribbon

        self._banner('시나리오 4', '조회수 변동 (수동 트리거)')

        posts = list(Post.objects.filter(related_agent=agent))
        if not posts:
            self.stdout.write(self.style.WARNING(
                '  ⚠ 시나리오 2 먼저 실행 필요. `--scenario 2` 후 다시 시도'
            ))
            return

        target = posts[0]
        new_view = 50
        self.stdout.write(
            f'  → 첫 글 #{target.id} view_count: {target.view_count} → {new_view} 으로 직접 증가'
        )
        self.stdout.write(
            '     (조회수는 시그널 없음 — 실서비스에선 좋아요·북마크 시점에 자연스럽게 합산됨.'
        )
        self.stdout.write(
            '      여기선 효과만 보려고 update_agent_ribbon 수동 호출)'
        )

        target.view_count = new_view
        target.save(update_fields=['view_count'])

        ribbon = update_agent_ribbon(agent)
        self._report(agent, ribbon)

    # ─────────────────────────────────────────────────────
    # 출력 헬퍼
    # ─────────────────────────────────────────────────────
    def _banner(self, title, desc):
        self.stdout.write('')
        self.stdout.write(self.style.HTTP_INFO('━' * 64))
        self.stdout.write(self.style.HTTP_INFO(f'🧪 {title}: {desc}'))
        self.stdout.write(self.style.HTTP_INFO('━' * 64))

    def _report(self, agent, ribbon):
        """현재 부동산의 점수 분해 + 등급을 표 형태로 출력."""
        from sentiment.services import (
            _calc_review_sentiment_part,
            _calc_post_sentiment_part,
            _calc_interaction_part,
            _compute_mention_bonus,
        )

        rp, rn = _calc_review_sentiment_part(agent)
        pp = _calc_post_sentiment_part(agent)
        ip = _calc_interaction_part(agent)
        mention = _compute_mention_bonus(agent)

        def fmt(v):
            if v is None:
                return '   ─   '
            return f'{v:6.2f} '

        self.stdout.write('')
        self.stdout.write(f'  📊 점수 분해 — {agent.bsnm_cmpnm} (#{agent.id})')
        self.stdout.write(f'  ┌─────────────────────────────────────────┐')
        self.stdout.write(f'  │ ① Review sentiment  : {fmt(rp)}  ({rn}건)   │')
        self.stdout.write(f'  │ ② Post sentiment    : {fmt(pp)}           │')
        self.stdout.write(f'  │ ③ Interaction       : {fmt(ip)}           │')
        self.stdout.write(f'  │ ④ Mention bonus     : {fmt(mention)}           │')
        self.stdout.write(f'  └─────────────────────────────────────────┘')

        # 활성 신호 평균 계산 (logger 와 동일 로직 재현)
        parts = [x for x in (rp, pp, ip) if x is not None]
        if parts:
            base = sum(parts) / len(parts)
            self.stdout.write(
                f'  💡 활성 신호 {len(parts)}개 평균: {base:.2f} (+ mention {mention:.2f})'
            )

        if ribbon:
            level_label = {
                1: '🥇 BLUE  (top)',
                2: '💎 GREEN (gem)',
                3: '🎀 RED   (rich)',
                0: '⚪ NONE',
            }.get(ribbon.level, '?')
            self.stdout.write(self.style.SUCCESS(
                f'  ⭐ 최종: {ribbon.score:.1f}점 → {level_label} → ribbon_key="{ribbon.ribbon_key}"'
            ))
        else:
            self.stdout.write(self.style.WARNING(
                '  ⚪ AgentRibbon 캐시 없음 (모든 신호 0 → 리본 표시 안 함)'
            ))

    # ─────────────────────────────────────────────────────
    # 임시 데이터 관리
    # ─────────────────────────────────────────────────────
    def _get_or_create_test_agent(self):
        from brokers.models import RealEstateAgent

        agent, created = RealEstateAgent.objects.get_or_create(
            jurirno=DEMO_JURIRNO,
            defaults={
                'bsnm_cmpnm':      '[DEMO] 컬테스트부동산',
                'brkr_nm':         '데모대표',
                'ld_code':         '00000',
                'ld_code_nm':      '서울특별시 데모구',
                'sttus_se_code':   '1',
                'sttus_se_code_nm': '영업중',
                'regist_de':       date(2026, 1, 1),
                'last_updt_dt':    date(2026, 1, 1),
                'rdnmadr':         '서울특별시 데모구 데모로 0',
                'mnnmadr':         '서울특별시 데모구 데모동 0-0',
            },
        )
        if created:
            self.stdout.write(self.style.SUCCESS(
                f'✓ 임시 부동산 생성: {agent.bsnm_cmpnm} (#{agent.id}, jurirno={agent.jurirno})'
            ))
        else:
            self.stdout.write(
                f'· 임시 부동산 재사용: {agent.bsnm_cmpnm} (#{agent.id})'
            )
        return agent

    def _get_or_create_test_user(self):
        UserModel = get_user_model()
        user, _ = UserModel.objects.get_or_create(
            username=DEMO_USERNAME,
            defaults={'email': 'demo@ribbon.test'},
        )
        return user

    def _reset_test_data(self, agent):
        """agent 의 Review/Post/Like/Bookmark/SentimentResult/AgentRibbon 모두 삭제."""
        from interactions.models import Review, AgentRibbon
        from community.models import Post
        from sentiment.models import SentimentResult

        # Review 와 그 SentimentResult
        review_ids = list(
            Review.objects.filter(agent=agent).values_list('id', flat=True)
        )
        if review_ids:
            review_ct = ContentType.objects.get_for_model(Review)
            SentimentResult.objects.filter(
                target_type=review_ct, target_id__in=review_ids
            ).delete()
            Review.objects.filter(id__in=review_ids).delete()

        # Post 와 그 SentimentResult (PostLike/Bookmark 는 cascade)
        post_ids = list(
            Post.objects.filter(related_agent=agent).values_list('id', flat=True)
        )
        if post_ids:
            post_ct = ContentType.objects.get_for_model(Post)
            SentimentResult.objects.filter(
                target_type=post_ct, target_id__in=post_ids
            ).delete()
            Post.objects.filter(id__in=post_ids).delete()

        # AgentRibbon 캐시
        AgentRibbon.objects.filter(agent=agent).delete()

    @transaction.atomic
    def _cleanup_all(self):
        """임시 부동산·사용자 완전 삭제."""
        from brokers.models import RealEstateAgent

        UserModel = get_user_model()
        agents = list(
            RealEstateAgent.objects.filter(jurirno__startswith='DEMO-RIBBON-')
        )
        for agent in agents:
            self._reset_test_data(agent)
        deleted_agents = RealEstateAgent.objects.filter(
            jurirno__startswith='DEMO-RIBBON-'
        ).delete()[0]
        deleted_users = UserModel.objects.filter(username=DEMO_USERNAME).delete()[0]

        self.stdout.write(self.style.SUCCESS(
            f'🗑️  임시 데이터 삭제 완료 — 부동산 {deleted_agents}개, 사용자 {deleted_users}개'
        ))
