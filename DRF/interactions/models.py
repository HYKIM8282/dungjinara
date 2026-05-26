from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models

from brokers.models import RealEstateAgent
from interactions.constants import RIBBON_CHOICES   # 3단계 리본 단일 출처 (top/gem/rich)


class Review(models.Model):
    """중개사 댓글(구 Review) — 짧은 텍스트(50자) + 작성자. (별점 폐기 — 2026-05-26)

    역할: 사용자가 부동산 중개업소(RealEstateAgent)에 남기는 짧은 의견/소통.
    영향:
    - brokers/RealEstateAgent 와 FK 연결 (agent_id)
    - brokers/views.py BrokerDetailView 에서 표시
    - brokers/serializers.py RealEstateAgentDetailSerializer 에 nested 포함
    별점(score) 폐기 사유: project-ribbon-system 피벗 — 사람 직접 평가 X.
    ⚠ 다음 포모도로에 클래스명 Review → Comment 로 rename 예정 (호출처 16곳 일괄).
    """

    # ✅ 어떤 중개업소에 대한 댓글인지 (broker pk 연동)
    agent    = models.ForeignKey(
        RealEstateAgent,
        on_delete=models.CASCADE,
        related_name='reviews'
    )

    # ✅ 누가 작성했는지
    author   = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reviews'
    )

    # ✅ 댓글 내용 (50자 제한 — community 패턴 차용)
    content  = models.CharField(max_length=50)

    # ✅ 통합 이미지(GFK) 역방향 — review.images.all() 가능. 기존 단일 image 필드는 제거됨.
    images = GenericRelation('interactions.Image')

    # ✅ 작성일 / 수정일
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']  # 최신순 정렬

    def __str__(self):
        return f"{self.agent.bsnm_cmpnm} - {self.author.username}"


class Attachable(models.Model):
    """GFK 공통 추상 베이스 — 다른 모델에 "붙는" 패턴을 한 곳에 정의.

    abstract=True 라 DB 테이블 안 생김. Image, (향후) Like, Comment, Bookmark 등이
    이 클래스를 상속하면 content_type / object_id / GenericForeignKey 와
    (content_type, object_id) 복합 인덱스가 자동 제공됨.

    상속 예시:
        class Like(Attachable):
            user = models.ForeignKey(settings.AUTH_USER_MODEL, ...)
            # GFK 필드는 자동
    """

    content_type   = models.ForeignKey(ContentType, on_delete=models.CASCADE, verbose_name='대상 모델')
    object_id      = models.PositiveIntegerField(verbose_name='대상 PK')
    content_object = GenericForeignKey('content_type', 'object_id')

    class Meta:
        abstract = True
        indexes  = [models.Index(fields=['content_type', 'object_id'])]


class Image(Attachable):
    """범용 이미지 첨부.

    어떤 모델에든 붙음. 예: 중개업소(RealEstateAgent), 리뷰(Review), 커뮤니티 글(Post).
    GFK 필드(content_type/object_id)는 Attachable 에서 자동 제공.
    """

    image      = models.ImageField(upload_to='images/%Y/%m/', verbose_name='이미지')
    caption    = models.CharField(max_length=200, blank=True, verbose_name='설명')
    is_primary = models.BooleanField(default=False, verbose_name='대표 이미지')

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        verbose_name='업로더',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='업로드일시')

    class Meta(Attachable.Meta):
        abstract = False
        db_table = 'interactions_image'
        ordering = ['-is_primary', '-uploaded_at']
        # Attachable.Meta.indexes (content_type, object_id) 자동 흡수
        verbose_name        = '이미지'
        verbose_name_plural = '이미지 목록'

    def __str__(self):
        return f"Image {self.pk} → {self.content_type}({self.object_id})"

    def save(self, *args, **kwargs):
        # 같은 대상에서 is_primary=True 인 이미지는 1장만 유지 (BrokerImage 버그 흡수 수정)
        if self.is_primary:
            type(self).objects.filter(
                content_type=self.content_type,
                object_id=self.object_id,
                is_primary=True,
            ).exclude(pk=self.pk).update(is_primary=False)
        super().save(*args, **kwargs)


# ─────────────────────────────────────────────────────────
# Ribbon: 글·중개사에 붙는 3단계 리본 (2026-05-22 신규, 2026-05-27 AgentRibbon 통합)
# ─────────────────────────────────────────────────────────
# 역할: AI 또는 운영자가 글(Post) 또는 중개사(RealEstateAgent)에 "등급"을 표시.
#       단계는 3개 — top(최상위) > gem(중간) > rich(최하위).
# 영향:
#   - community/serializers.py    → PostSerializer.ribbons (글 응답에 포함)
#   - brokers/views.py            → BrokerListView 에서 prefetch (중개사 목록에 표시)
#   - templates/brokers/...html   → 표 맨 앞 컬럼에 리본 표시
#   - sentiment/services.py       → 리뷰 분석 후 중개사용 Ribbon 갱신
#   - community/tasks.py          → 글 분석 후 글용 Ribbon 부여
# 단일 출처: interactions/constants.py 의 RIBBON_LEVELS / AGENT_THRESHOLDS.
# 주의: ⚠ User(사람) 객체에 절대 부여 금지 — clean() 에서 차단됨.
#       법적 안전(명예훼손/평가 X) 보장하는 핵심 장치.
# DRY: Attachable 상속으로 GFK 인프라(content_type/object_id/index) 자동.
# ─────────────────────────────────────────────────────────
class Ribbon(Attachable):
    """글(Post) 또는 중개사(RealEstateAgent)에 붙는 3단계 리본 — 사람한테 절대 X.

    단계 정의는 interactions/constants.py RIBBON_LEVELS 단일 출처.
    색 진할수록 높은 등급: top(짙은남색) > gem(라벤더) > rich(하늘).
    DB 저장값: 'top' / 'gem' / 'rich' (코드키).

    글용 vs 중개사용 구분:
    - 글용:      score 가 -1~+1 (sentiment), review_count/penalty 는 0 (사용 X)
    - 중개사용:  score 가 0~100 (집계+패널티), review_count 와 penalty 채워짐
    구분 기준: content_type 이 Post 면 글용, RealEstateAgent 면 중개사용.
    """

    # choices 는 constants.py 에서 import — 단계 추가/변경 시 그 파일 1곳만 수정
    ribbon_type = models.CharField(
        max_length=10,            # 가장 긴 'rich'(4자) + 향후 확장 여유
        choices=RIBBON_CHOICES,
        verbose_name="리본 단계",
    )

    # AI 판정 메타 (수동 부여 시엔 비워둠)
    score         = models.FloatField(null=True, blank=True, verbose_name="점수(0~1)")
    confidence    = models.FloatField(null=True, blank=True, verbose_name="AI 신뢰도")
    model_name    = models.CharField(max_length=100, blank=True, verbose_name="AI 모델명")
    model_version = models.CharField(max_length=100, blank=True, verbose_name="AI 모델 버전")
    reason        = models.TextField(blank=True, verbose_name="부여 사유")

    # 메타
    is_manual  = models.BooleanField(default=False, verbose_name="운영자 수동 부여")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="부여 시각")

    class Meta(Attachable.Meta):
        abstract = False
        db_table = 'interactions_ribbon'
        ordering = ['-created_at']
        constraints = [
            # 같은 글에 같은 (리본 단계 + 같은 모델)이 중복 부여되는 것을 방지
            models.UniqueConstraint(
                fields=['content_type', 'object_id', 'ribbon_type', 'model_name'],
                name='unique_ribbon_per_target',
            ),
        ]
        verbose_name        = '리본'
        verbose_name_plural = '리본 목록'

    def clean(self):
        # ⚠ User에는 리본 절대 부여 금지 (법적 안전 — 사람 평가 X)
        from django.contrib.auth import get_user_model
        from django.core.exceptions import ValidationError

        UserModel = get_user_model()
        if self.content_type_id and self.content_type.model_class() is UserModel:
            raise ValidationError({
                "content_type": "리본은 사용자(User)에게 부여할 수 없습니다. "
                                "글/경험/문서에만 부여 가능합니다."
            })

    def save(self, *args, **kwargs):
        # 모든 저장 경로(Admin/API/shell)에서 clean() 검증 강제
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_ribbon_type_display()} → {self.content_type}({self.object_id})"


# ─────────────────────────────────────────────────────────
# AgentRibbon: 중개사(RealEstateAgent) 단위 3단계 리본 캐시 (2026-05-22 신규)
# ─────────────────────────────────────────────────────────
# 역할: 중개사에 대한 리뷰들의 AI 감정점수 평균을 0~100 으로 환산한 결과를
#       3단계(빨강/녹색/블루) 리본으로 표시하기 위한 캐시 테이블.
# 영향:
#   - brokers/views.py BrokerListView → prefetch_related('ribbon') 으로 N+1 방지
#   - templates/brokers/broker1_list.html → 표 맨 앞 컬럼에 이모지 표시
#   - sentiment/tasks.py → Review 분석 완료 후 update_for_agent() 호출
# 왜 별도 모델인가 (위 Ribbon 과 다른 이유):
#   - 위 Ribbon: community.Post 등 글 1건에 GFK 로 붙는 5단계 (글 평가)
#   - 아래 AgentRibbon: RealEstateAgent 1건에 1:1 로 붙는 3단계 캐시 (집계)
#   - 공공데이터(V-WORLD NED API) 로 갱신되는 RealEstateAgent 본체에는 손대지 않음
# ─────────────────────────────────────────────────────────
class AgentRibbon(models.Model):
    """중개사 1명당 1개의 리본 캐시 — 리뷰가 갱신될 때마다 재계산."""

    # 리본 단계: 0=없음(0~60점), 1=블루(91~100), 2=녹색(81~90), 3=빨강(61~80)
    # 1단계가 가장 높은 등급 (블루) — 사용자 요청 사양
    LEVEL_NONE  = 0
    LEVEL_BLUE  = 1   # 91~100점
    LEVEL_GREEN = 2   # 81~90점
    LEVEL_RED   = 3   # 61~80점

    LEVEL_CHOICES = [
        (LEVEL_NONE,  "리본 없음"),
        (LEVEL_BLUE,  "🎀 1단계 (블루)"),
        (LEVEL_GREEN, "🎀 2단계 (녹색)"),
        (LEVEL_RED,   "🎀 3단계 (빨강)"),
    ]

    # ✅ 어느 중개사의 리본인지 (1:1 — 중개사당 1개)
    agent = models.OneToOneField(
        RealEstateAgent,
        on_delete=models.CASCADE,
        related_name='ribbon',
        verbose_name='중개사',
    )

    # ✅ 리본 단계 (0~3)
    level = models.PositiveSmallIntegerField(
        choices=LEVEL_CHOICES,
        default=LEVEL_NONE,
        verbose_name='리본 단계',
    )

    # ✅ 최종 점수 (0~100) — 디버깅/투명성용. 표시는 level 만 사용.
    score = models.FloatField(
        default=0.0,
        verbose_name='최종 점수(0~100)',
    )

    # ✅ 부정글 패널티 차감량 (디버깅용)
    penalty = models.FloatField(
        default=0.0,
        verbose_name='부정글 패널티',
    )

    # ✅ 분석된 리뷰 개수 (몇 건 기반인지)
    review_count = models.PositiveIntegerField(
        default=0,
        verbose_name='기반 리뷰 수',
    )

    updated_at = models.DateTimeField(auto_now=True, verbose_name='갱신 시각')

    class Meta:
        db_table = 'interactions_agent_ribbon'
        verbose_name        = '중개사 리본'
        verbose_name_plural = '중개사 리본 목록'

    def __str__(self):
        return f"{self.agent.bsnm_cmpnm} → {self.get_level_display()} ({self.score:.1f}점)"

    # ─────────────────────────────────────────────────────
    # 글용 Ribbon 과 동일한 SVG 시스템 사용 (2026-05-27 통합)
    # AgentRibbon.level (1/2/3) → 글용 코드키 (top/gem/rich) 매핑.
    # interactions/constants.py 의 RIBBON_SVG_PATH/RIBBON_SVG_FILENAMES 단일 출처 재활용.
    # ─────────────────────────────────────────────────────
    RIBBON_KEY_BY_LEVEL = {
        LEVEL_BLUE:  "top",    # 91~100 → top (최상위, 짙은남색)
        LEVEL_GREEN: "gem",    # 81~ 90 → gem (중간, 라벤더)
        LEVEL_RED:   "rich",   # 61~ 80 → rich (최하위, 하늘)
    }

    @property
    def ribbon_key(self) -> str:
        """level → 글용 Ribbon 과 동일한 코드키 ('top'/'gem'/'rich'). 없으면 빈 문자열."""
        return self.RIBBON_KEY_BY_LEVEL.get(self.level, "")

    @property
    def svg_url(self) -> str:
        """리본 SVG 파일 URL — 단계 없으면 빈 문자열.

        템플릿에서 <img src="{{ agent.ribbon_cache.svg_url }}"> 형태로 사용.
        SVG 파일 자체에 색이 들어있어서 별도 CSS 색상 클래스 불필요.
        """
        from interactions.constants import RIBBON_SVG_PATH, RIBBON_SVG_FILENAMES
        filename = RIBBON_SVG_FILENAMES.get(self.ribbon_key)
        return RIBBON_SVG_PATH + filename if filename else ""