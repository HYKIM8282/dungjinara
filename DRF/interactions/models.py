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


class Question(models.Model):
    """중개사 Q&A — 사용자가 중개사에 질문하고, 중개사 대표가 답변. (2026-06-05)

    역할: 사용자 → 중개사 질문 + 중개사 답변 (양방향 소통 MVP).
    Review(소통 댓글)와 달리 '질문 ↔ 답변' 쌍 구조.
    answer 가 비어있으면 '미답변' 상태.
    """

    agent = models.ForeignKey(
        RealEstateAgent,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='질문 대상 중개사',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='질문자',
    )
    content = models.TextField(verbose_name='질문 내용')

    # ── 손님 조건 수집 (2026-06-11 — 익명 1:1 상담 개편) ──────────
    # 선택지 단일 출처: interactions/qna_constants.py (검증은 serializers.py 에서).
    # deal_type 만 별도 컬럼인 이유: "전세 문의만 모아보기" 같은 필터를 살리려고.
    #   나머지(입주시기·가구·주택유형·필수조건·예산·지역)는 wish_conditions 하나에 모아,
    #   항목을 바꿔도 마이그레이션 없이 qna_constants.py 한 줄만 고치면 되게 한다.
    deal_type = models.CharField(
        max_length=10, blank=True, default='',
        verbose_name='거래유형',           # 매매/전세/월세 (DEAL_TYPE_CHOICES)
    )
    wish_conditions = models.JSONField(
        default=dict, blank=True,
        verbose_name='희망 조건',
        # 예: {"budget":"보증금2억/대출1억", "region":"강남구 역삼동",
        #      "move_in":"1개월 내", "household":"신혼", "home_type":"아파트",
        #      "must_have":["주차","반려동물"]}
    )

    # 중개사(대표) 답변 — 비어있으면 '미답변'
    answer      = models.TextField(blank=True, default='', verbose_name='중개사 답변')
    answered_at = models.DateTimeField(null=True, blank=True, verbose_name='답변일')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering            = ['-created_at']  # 최신 질문 먼저
        verbose_name        = '중개사 질문'
        verbose_name_plural = '중개사 질문 목록'

    @property
    def is_answered(self):
        return bool(self.answer.strip())

    def __str__(self):
        mark = '✅' if self.is_answered else '❓'
        return f"{mark} {self.agent.bsnm_cmpnm} - {self.author.username}"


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
# Comment: 범용 댓글 (GFK) — Post·Review 등 어디든 붙음 (2026-06-02 신규)
# ─────────────────────────────────────────────────────────
# 역할: 사용자가 커뮤니티 글(Post)에 다는 댓글. Attachable 상속으로 GFK 인프라
#       (content_type/object_id/index)를 자동 획득 → 지금은 Post, 향후 Review/agent 도 재사용.
# 영향:
#   - community/models.py Post.comments (GenericRelation 역참조)
#   - community/views.py PostViewSet 댓글 @action (목록/작성/삭제/좋아요/북마크)
#   - interactions/serializers.py CommentSerializer
#   - interactions/tasks.py analyze_comment_task → sentiment.SentimentResult (AI 긍정점수)
# 데이터 분산 방지(사용자 의도):
#   - AI 긍정점수는 새 필드/테이블 X → 기존 sentiment.SentimentResult(GFK)에 저장.
#   - 좋아요/북마크는 형 요청대로 별도 테이블(CommentLike/CommentBookmark) — AI 신호용.
# DRY: PostLike/PostBookmark 패턴을 그대로 차용 (1인 1회 DB 제약 + 토글).
# ─────────────────────────────────────────────────────────
class Comment(Attachable):
    """💬 범용 댓글 — 어떤 모델에든 붙음 (GFK).

    필드:
    - author:     작성자 (User)
    - content:    댓글 내용 (300자 — 글보다 길게 허용)
    - like_count: 좋아요 수 캐시 (♡ 표시용, Post.like_count 패턴)
    - GFK 필드(content_type/object_id): Attachable 에서 자동 → 지금은 Post 를 가리킴
    """

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="작성자",
    )

    # 대댓글(답글) — 자기 자신을 가리키는 FK. null이면 일반(최상위) 댓글. 1단계 깊이.
    #   parent.replies.all() 로 답글 조회. 부모 삭제 시 답글도 함께 삭제(CASCADE).
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="replies",
        verbose_name="부모 댓글",
    )

    content = models.CharField(max_length=300, verbose_name="댓글 내용")

    # 좋아요 수 비정규화 캐시 — CommentLike 변동 시 +/- (Post.like_count 패턴)
    like_count = models.PositiveIntegerField(default=0, verbose_name="좋아요수")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="작성일")
    updated_at = models.DateTimeField(auto_now=True,     verbose_name="수정일")

    # 통합 이미지(GFK) 역방향 — comment.images.all() 가능 (Review 패턴 동일)
    images = GenericRelation('interactions.Image')

    class Meta(Attachable.Meta):
        abstract = False
        db_table = "interactions_comment"
        ordering = ["created_at"]   # 댓글은 오래된→최신 순(대화 흐름). 글 목록과 반대.
        # Attachable.Meta.indexes (content_type, object_id) 자동 흡수 → 대상별 댓글 조회 최적화
        verbose_name        = "댓글"
        verbose_name_plural = "댓글 목록"

    def __str__(self):
        return f"댓글#{self.pk} by {self.author_id} → {self.content_type}({self.object_id})"


class CommentLike(models.Model):
    """댓글 좋아요 — 1인 1회 제한 (PostLike 패턴 그대로). AI 신호용 별도 테이블."""

    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="likes",
        verbose_name="댓글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_likes",
        verbose_name="사용자",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="작성일")

    class Meta:
        db_table        = "interactions_comment_like"
        unique_together = [("comment", "user")]   # ★ 1인 1좋아요
        verbose_name        = "댓글 좋아요"
        verbose_name_plural = "댓글 좋아요 목록"

    def __str__(self):
        return f"{self.user_id} → 댓글#{self.comment_id}"


class CommentBookmark(models.Model):
    """댓글 북마크 — 1인 1회 제한 (PostBookmark 패턴 그대로). AI 신호용 별도 테이블."""

    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="bookmarks",
        verbose_name="댓글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_bookmarks",
        verbose_name="사용자",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="저장일")

    class Meta:
        db_table        = "interactions_comment_bookmark"
        unique_together = [("comment", "user")]   # ★ 1인 1북마크
        ordering        = ["-created_at"]
        verbose_name        = "댓글 북마크"
        verbose_name_plural = "댓글 북마크 목록"

    def __str__(self):
        return f"{self.user_id} 🔖 댓글#{self.comment_id}"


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
    """🏷️ 글·댓글 단위 리본 (GFK) — 호명 감지·메타용.

    ⚠️ AgentRibbon 과 헷갈리지 말 것:
    ┌─────────────────┬───────────────────────────────────────────────┐
    │ Ribbon (이 모델) │ 글(Post)·댓글(Review) 1개에 GFK 로 붙음        │
    │                 │ 호명/감정 분석 결과 메타 표시. 1글당 여러 개 가능 │
    ├─────────────────┼───────────────────────────────────────────────┤
    │ AgentRibbon     │ 부동산(RealEstateAgent) 1곳에 1:1 캐시          │
    │  (아래 클래스)  │ 부동산 종합 신뢰 점수 — brokers 페이지 표시용   │
    └─────────────────┴───────────────────────────────────────────────┘

    역사 (2026-05-27): 처음엔 Ribbon 하나로 글·중개사 모두 처리하려 했으나,
    중개사 종합 점수는 캐시(1:1)가 더 효율적이라 AgentRibbon 으로 분리.
    Ribbon 의 RealEstateAgent 매칭은 더 이상 사용 안 함 — 부동산 점수는 AgentRibbon 단일 출처.

    단계 정의는 interactions/constants.py RIBBON_LEVELS 단일 출처.
    색 진할수록 높은 등급: top(Dark blue) > gem(Blue) > rich(Sky blue).
    DB 저장값: 'top' / 'gem' / 'rich' (코드키).

    필드:
    - score:   sentiment 점수 (-1~+1)
    - confidence/model_name/model_version: AI 판정 메타
    - is_manual: 운영자 수동 부여 여부
    - User 객체에는 절대 부여 금지 (clean() 에서 차단 — 법적 안전)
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
    """🎀 부동산(중개사) 단위 종합 신뢰 점수 리본 — 메인 리본 시스템.

    ⚠️ 위의 Ribbon 클래스와 헷갈리지 말 것 — 두 모델 비교는 Ribbon docstring 참고.

    이 모델 = 부동산 종합 점수:
    - 부동산 1곳 ↔ AgentRibbon 1개 (OneToOne)
    - score (0~100) 가 핵심. 등급(level)은 score 임계값으로 자동 결정.
    - brokers 목록 페이지에 표시되는 리본의 데이터 원천.

    점수 공식 (정본: docs/ribbon_score_formula.md / 구현: sentiment/services.py:update_agent_ribbon):
      ① 게이트(영업 중·보증 유효) 통과 못 하면 → 리본 없음(LEVEL_NONE)
      ② 사실 30 (AI 없음): 보증 유효 15 + 자격자 비율 15 (연차 점수 없음 — 신입 차별 방지)
      ③ 활동 70: 긍정언급 30(AI) + 좋아요 15 + 답변율 10 + 질문 6 + 공감 6 + 북마크 3
      → 0~100 점수. 등급(색)은 recalc_ribbon_levels 가 구별 상대평가(순위)로 결정.

    등급 임계값 — update_agent_ribbon 의 "초기" 절대 매핑 (sentiment/services.py 209~214):
      91~100 → LEVEL_DARK_BLUE → ribbon_key='top'  (Dark blue, 최상위)
      81~ 90 → LEVEL_BLUE      → ribbon_key='gem'  (Blue, 중간)
      61~ 80 → LEVEL_SKY_BLUE  → ribbon_key='rich' (Sky blue, 최하위)
      0~ 60 → LEVEL_NONE      → 리본 표시 안 함 (No color, 빈칸)
    ⚠️ 위 절대값은 "초기"일 뿐 — 최종 등급은 recalc_ribbon_levels 가 구별 상대평가(순위)로 덮어씀(405줄).

    재계산 트리거:
    - Review 작성/수정 → sentiment/signals.py → analyze_review_task → update_agent_ribbon
    - Post 작성/수정 (related_agent 있을 때) → community/tasks.py → update_agent_ribbon
    - PostLike/PostBookmark 변동 → community/signals.py → update_agent_ribbon
    """

    # 리본 단계 (숫자 클수록 높은 등급 — SVG 파일명 level3/2/1 과 일치, 2026-06-10):
    #   3=Dark blue(91~100, 최상위) / 2=Blue(81~90) / 1=Sky blue(61~80) / 0=No color(0~60, 빈칸)
    LEVEL_NONE      = 0   # 0~60점   → 리본 없음 (No color, 빈칸 — 모양 표시 안 함)
    LEVEL_SKY_BLUE  = 1   # 61~80점  → rich (Sky blue, 최하위)
    LEVEL_BLUE      = 2   # 81~90점  → gem  (Blue, 중간)
    LEVEL_DARK_BLUE = 3   # 91~100점 → top  (Dark blue, 최상위)

    # 화면에 보이는 이름 — 점수 구간은 적지 않는다.
    #   최종 등급은 구 안의 순위로 정해져서, 예컨대 69.4점도 Dark blue 가 될 수 있다.
    LEVEL_CHOICES = [
        (LEVEL_NONE,      "리본 없음 (No color)"),
        (LEVEL_SKY_BLUE,  "🎀 Sky blue"),
        (LEVEL_BLUE,      "🎀 Blue"),
        (LEVEL_DARK_BLUE, "🎀 Dark blue"),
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

    # ✅ 사실/활동 점수 분리 저장 (2026-06-10 — 투명성 + 상대평가 활동 게이트용)
    public_score = models.FloatField(
        default=0.0,
        verbose_name='사실 점수(0~30)',
    )
    community_score = models.FloatField(
        default=0.0,
        verbose_name='활동 점수(0~70)',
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
    # AgentRibbon.level (3/2/1) → 글용 코드키 (top/gem/rich) 매핑.
    # interactions/constants.py 의 RIBBON_SVG_PATH/RIBBON_SVG_FILENAMES 단일 출처 재활용.
    # ─────────────────────────────────────────────────────
    RIBBON_KEY_BY_LEVEL = {
        LEVEL_DARK_BLUE: "top",    # 91~100 → top  (Dark blue, 최상위)
        LEVEL_BLUE:      "gem",    # 81~ 90 → gem  (Blue, 중간)
        LEVEL_SKY_BLUE:  "rich",   # 61~ 80 → rich (Sky blue, 최하위)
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