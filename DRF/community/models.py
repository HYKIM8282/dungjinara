from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

# ─────────────────────────────────────────────────────────
# 카테고리 단일 출처 (SSOT) — constants.py 한 곳만 고치면
# models/serializers/views/admin/templates 5곳이 자동 일치.
# ─────────────────────────────────────────────────────────
from .constants import TAB_CHOICES, SUB_CHOICES


class Post(models.Model):
    """커뮤니티 게시글 — 제목·본문·카테고리·좋아요·조회수.

    역할: 사용자가 작성하는 커뮤니티 글.
    영향:
    - community/PostLike 와 1:N (좋아요)
    - community/views.py PostViewSet 에서 CRUD
    - templates/community/board.html 에서 렌더링

    향후 확장: 댓글 모델 추가, 공유링크 필드 추가 검토 중
    """

    # ─────────────────────────────────────────────────────────
    # [DEPRECATED] 레거시 카테고리 — 다음 sprint 제거 예정
    # ─────────────────────────────────────────────────────────
    # 역할: 기존 36개 글의 호환성 유지용. 새 글은 tab/subcategory 를 사용.
    # 영향: migration 0005 에서 LEGACY_TO_NEW 로 tab/subcategory 자동 채움.
    # 제거 시점: 모든 글이 tab/subcategory 채워진 후 + admin/template 정리 후.
    # ─────────────────────────────────────────────────────────
    CATEGORY_CHOICES = [
        ("first_home_story",   "🌱 첫집 일기"),
        ("is_this_normal",     "❓ 이게 정상인가요?"),
        ("check_with_me",      "📋 계약서 같이 봐요"),
        ("neighborhood_story", "📍 우리 동네 이야기"),
        ("gov_news",           "📢 나라소식"),
        ("latest", "최신글 (이전)"),
        ("hot",    "인기글 (이전)"),
        ("region", "관심동네 (이전)"),
    ]

    title    = models.CharField(max_length=80,  verbose_name="제목")
    content  = models.TextField(verbose_name="본문")

    # ─────────────────────────────────────────────────────────
    # 새 분류 체계 — constants.py 단일 출처 (2026-05-28 추가)
    # ─────────────────────────────────────────────────────────
    # 역할: 5탭(목적별) + 15서브(형태별) 2축 분리.
    # 영향:
    #   - serializers.validate(): TAB_TO_SUBS 로 정합성 검증
    #   - views.list(): ?tab=&subcategory= 필터
    #   - admin: list_filter / fieldsets
    #   - pocket_menu.html: 탭 버튼 data-tab/data-subcategory
    # 주의: tab↔subcategory 정합성(예: commune 탭에 contract_review 금지)은
    #       DB 가 아닌 serializer 가 검증. choices 만으론 매핑 강제 불가.
    # ─────────────────────────────────────────────────────────
    tab = models.CharField(
        max_length=20,
        choices=TAB_CHOICES,
        default="commune",
        verbose_name="메인 탭",
        help_text="5탭 중 하나 — constants.TAB_CHOICES",
    )
    subcategory = models.CharField(
        max_length=30,
        choices=SUB_CHOICES,
        default="viewing_review",
        verbose_name="서브 카테고리",
        help_text="15서브 중 하나 — constants.SUB_CHOICES. 탭 정합성은 serializer 가 검증",
    )
    extra_fields = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="서브별 추가 입력",
        help_text="피해유형·계약유형 등 서브별 dict — REQUIRED_EXTRA_FIELDS 참조",
    )

    # ─────────────────────────────────────────────────────────
    # 🏢 관련 부동산 — 2026-05-28 추가
    # ─────────────────────────────────────────────────────────
    # 역할: 글이 특정 부동산 중개사에 대한 것이면 매칭. 선택사항(부동산 무관한 글 허용).
    # 영향:
    #   - serializers.PostSerializer: related_agent_id(write) + related_agent_*(read)
    #   - views.PostViewSet.list(): ?agent=<id> 필터로 "이 부동산 관련 글" 추출
    #   - frontend(board.js): 글쓰기 모달 안 브로커 검색·선택 UI → payload 동봉
    # 정책: SET_NULL — 부동산이 삭제돼도 글은 살림 (작성자 글 유실 방지).
    # 인덱스: db_index=True — ?agent=<id> 필터 조회 최적화 (게시판 부동산별 필터 빈번 예상).
    # ─────────────────────────────────────────────────────────
    related_agent = models.ForeignKey(
        "brokers.RealEstateAgent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_index=True,
        related_name="community_posts",
        verbose_name="관련 부동산",
        help_text="이 글이 관련된 부동산 중개사 (선택)",
    )

    # ─── 레거시 (deprecated, 다음 sprint 제거 예정) ───
    category = models.CharField(
        max_length=20,
        choices=CATEGORY_CHOICES,
        default="first_home_story",
        verbose_name="카테고리 (레거시)",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="작성자",
    )
    nickname = models.CharField(
        max_length=30,
        blank=True,
        default="",
        verbose_name="익명 닉네임",
        help_text="입력 시 이 닉네임으로 표시. 비우면 회원 username 사용.",
    )
    like_count    = models.PositiveIntegerField(default=0, verbose_name="좋아요수")
    view_count    = models.PositiveIntegerField(default=0, verbose_name="조회수")
    # 💬 댓글 수 비정규화 캐시 — Comment 생성/삭제 시 +/- (like_count 패턴).
    #    목록에서 매번 COUNT 쿼리 안 날리려고 미리 세어둠.
    comment_count = models.PositiveIntegerField(default=0, verbose_name="댓글수")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="작성일")
    updated_at = models.DateTimeField(auto_now=True,     verbose_name="수정일")

    # 통합 이미지(GFK) 역방향 — post.images.all() 가능. DB 스키마 변경 없음.
    images = GenericRelation("interactions.Image")
    # 댓글(GFK) 역방향 — post.comments.all() 가능. DB 스키마 변경 없음.
    comments = GenericRelation("interactions.Comment")

    class Meta:
        db_table            = "community_post"
        ordering            = ["-created_at"]   # ★ 최신글이 항상 상위
        verbose_name        = "커뮤니티 글"
        verbose_name_plural = "커뮤니티 글 목록"

    def __str__(self):
        # 새 tab 표시명 우선, 없으면 레거시 category fallback
        if self.tab:
            return f"[{self.get_tab_display()}] {self.title}"
        return f"[{self.get_category_display()}] {self.title}"


class PostLike(models.Model):
    """글 좋아요 — 1인 1회 제한을 DB 레벨에서 보장."""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="likes",
        verbose_name="게시글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_likes",
        verbose_name="사용자",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="작성일")

    class Meta:
        db_table        = "community_post_like"
        unique_together = [("post", "user")]  # ★ 1인 1좋아요
        verbose_name        = "글 좋아요"
        verbose_name_plural = "글 좋아요 목록"

    def __str__(self):
        return f"{self.user} → {self.post_id}"


class PostBookmark(models.Model):
    """글 북마크 — 1인 1회 제한. PostLike 패턴 그대로 차용."""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="bookmarks",
        verbose_name="게시글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_bookmarks",
        verbose_name="사용자",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="저장일")

    class Meta:
        db_table        = "community_post_bookmark"
        unique_together = [("post", "user")]  # ★ 1인 1북마크
        ordering        = ["-created_at"]     # 최근 저장 순 — bookmarked list 에서 활용
        verbose_name        = "글 북마크"
        verbose_name_plural = "글 북마크 목록"

    def __str__(self):
        return f"{self.user} 🔖 {self.post_id}"


class PostMeToo(models.Model):
    """글 '나도 겪었어요' — 1인 1회 제한. PostLike 패턴 그대로 차용.

    '나만 당한 게 아니구나'를 숫자로 보여주기 위한 공감 집계.
    글 안 쓰는 사람도 클릭 1번으로 사례에 자기 경험을 보탤 수 있다.
    """

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="metoos",
        verbose_name="게시글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_metoos",
        verbose_name="사용자",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="작성일")

    class Meta:
        db_table        = "community_post_metoo"
        unique_together = [("post", "user")]  # ★ 1인 1회
        verbose_name        = "나도 겪었어요"
        verbose_name_plural = "나도 겪었어요 목록"

    def __str__(self):
        return f"{self.user} ✋ {self.post_id}"


class PostView(models.Model):
    """글 조회 기록 — 중복 카운트 차단용.

    식별 방식:
      - 로그인 사용자: user 외래키
      - 익명 사용자: Django 세션 키 (request.session.session_key)

    24시간 윈도우 정책: 같은 식별자가 24시간 안에 같은 글을 재방문해도 view_count +1 안 함.
    24시간 후 재방문은 신규 카운트(트래픽 통계 의미 유지).
    """

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="view_logs",
        verbose_name="게시글",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_views",
        null=True,
        blank=True,
        verbose_name="로그인 사용자",
    )
    session_key = models.CharField(
        max_length=40,
        blank=True,
        default="",
        verbose_name="익명 세션 키",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="조회일")

    class Meta:
        db_table = "community_post_view"
        # 24시간 윈도우 조회 최적화 — (post, user|session_key, 시간) 조합 인덱스
        indexes = [
            models.Index(fields=["post", "user", "-created_at"]),
            models.Index(fields=["post", "session_key", "-created_at"]),
        ]
        verbose_name        = "글 조회 기록"
        verbose_name_plural = "글 조회 기록 목록"

    def __str__(self):
        who = self.user.username if self.user_id else f"anon({self.session_key[:6]})"
        return f"{who} → 글#{self.post_id}"
