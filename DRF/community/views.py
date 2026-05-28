from datetime import timedelta

from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.db.models import F
from django.shortcuts import render
from django.utils import timezone

from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from interactions.models import Image
from interactions.serializers import ImageSerializer

from .models import Post, PostLike, PostBookmark, PostView
from .serializers import PostSerializer


# =========================================================
# 커뮤니티 게시판 페이지 (HTML 렌더링) — 로그인 없이 접근 가능
# =========================================================

def board_view(request):
    """커뮤니티 게시판 페이지: /community/ — 로그인 없이도 목록 조회 가능."""
    return render(request, "community/board.html")


# =========================================================
# Post ViewSet — CRUD 전체 제공
#   - 목록/상세 조회: 누구나 가능 (AllowAny)
#   - 작성/수정/삭제: 로그인 필요 (IsAuthenticated) + 본인 글만 수정/삭제
# =========================================================

class PostViewSet(viewsets.ModelViewSet):
    """
    /community/api/posts/         GET   목록
    /community/api/posts/         POST  작성 (로그인 필요)
    /community/api/posts/<pk>/    GET   상세 (조회수 +1)
    /community/api/posts/<pk>/    PATCH 수정 (작성자 본인만)
    /community/api/posts/<pk>/    DELETE 삭제 (작성자 본인만)
    /community/api/posts/<pk>/like/   POST 좋아요 +1 (로그인 필요)
    """
    # 🏢 select_related("related_agent") — serializer 가 부동산 표시 3종(name/rep/region)을
    #    참조하므로 미리 JOIN 해서 N+1 쿼리 회피. nullable FK 라 LEFT OUTER JOIN.
    queryset           = Post.objects.all().select_related("author", "related_agent")
    serializer_class   = PostSerializer
    parser_classes     = [JSONParser]

    PAGE_SIZE = 10

    # ─────────────────────────────────────────────────────
    # 권한: 읽기는 누구나, 쓰기는 로그인 필요
    # ─────────────────────────────────────────────────────
    def get_permissions(self):
        # 누구나 읽기 가능: 목록/상세/가상탭(hot=인기, recent=최신).
        # 로그인 필요: bookmarked(본인 북마크), 작성/수정/삭제/like/bookmark/이미지 등.
        # ⚠️ get_permissions 가 override 되면 @action(permission_classes=...) 데코레이터가
        # 무시되므로 여기에 action 이름을 명시해야 한다.
        if self.action in ("list", "retrieve", "hot", "recent"):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    # ─────────────────────────────────────────────────────
    # 목록: ?tab=&subcategory=&category=&page= + 페이지네이션
    # ─────────────────────────────────────────────────────
    # 필터 우선순위 (AND 결합):
    #   - ?tab=         5탭 중 하나 (commune / neighborhood / gov_news / ...)
    #   - ?subcategory= 15서브 중 하나
    #   - ?category=    레거시 호환 (다음 sprint 제거 예정)
    # 정합성 검증은 서버에서 안 함 — 프론트가 보낸 값 그대로 필터. 잘못된 값이면 빈 결과.
    # 응답 형식은 CLAUDE.md API 표준에 맞춤.
    # ─────────────────────────────────────────────────────
    def list(self, request, *args, **kwargs):
        tab         = request.query_params.get("tab", "").strip()
        subcategory = request.query_params.get("subcategory", "").strip()
        category    = request.query_params.get("category", "").strip()  # 레거시
        # 🏢 부동산별 필터 — "이 부동산 관련 글" 보기 (brokers 상세에서 링크할 때)
        #   예: /community/api/posts/?agent=1768
        agent_id    = request.query_params.get("agent", "").strip()
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1

        qs = self.get_queryset()
        if tab:
            qs = qs.filter(tab=tab)
        if subcategory:
            qs = qs.filter(subcategory=subcategory)
        if category:
            qs = qs.filter(category=category)
        if agent_id and agent_id.isdigit():
            qs = qs.filter(related_agent_id=int(agent_id))

        total = qs.count()
        start = (page - 1) * self.PAGE_SIZE
        end   = start + self.PAGE_SIZE
        items = qs[start:end]

        return Response({
            "success": True,
            # context 필수 — PostSerializer.get_is_bookmarked() 가 request.user 참조.
            # 누락 시 새로고침마다 모든 글이 is_bookmarked=False 로 보여 북마크 표시가 사라진다.
            "data": PostSerializer(items, many=True, context={"request": request}).data,
            "meta": {
                "total":     total,
                "page":      page,
                "page_size": self.PAGE_SIZE,
                "has_next":  end < total,
            },
        }, status=status.HTTP_200_OK)

    # ─────────────────────────────────────────────────────
    # 가상탭 — 글 작성 X, 필터링 뷰만 (홈 화면 상단 줄)
    #   GET /community/api/posts/hot/      🔥 인기글
    #   GET /community/api/posts/recent/   🆕 최근글
    # saved (⭐ 저장글) 는 PostBookmark 모델 신규 필요 → 다음 sprint.
    # ─────────────────────────────────────────────────────
    @action(detail=False, methods=["get"], permission_classes=[permissions.AllowAny])
    def hot(self, request):
        """🔥 인기글 — 좋아요+조회수 합이 50 이상인 글만, 합계 내림차순."""
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1

        # 인기 점수 = 좋아요 + 조회수, 50 이상만 인기글로 분류
        qs = self.get_queryset().annotate(
            popularity=F("like_count") + F("view_count")
        ).filter(popularity__gte=50).order_by("-popularity", "-created_at")

        total = qs.count()
        start = (page - 1) * self.PAGE_SIZE
        end   = start + self.PAGE_SIZE
        items = qs[start:end]

        return Response({
            "success": True,
            "data": PostSerializer(items, many=True, context={"request": request}).data,
            "meta": {
                "total":     total,
                "page":      page,
                "page_size": self.PAGE_SIZE,
                "has_next":  end < total,
            },
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], permission_classes=[permissions.AllowAny])
    def recent(self, request):
        """🆕 최신글 — 최근 7일 이내 작성된 글만 최신순으로."""
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
        except (TypeError, ValueError):
            page = 1

        # 7일 컷오프 — timezone-aware 비교 (settings.USE_TZ=True 기준)
        cutoff = timezone.now() - timedelta(days=7)
        qs = self.get_queryset().filter(created_at__gte=cutoff).order_by("-created_at")

        total = qs.count()
        start = (page - 1) * self.PAGE_SIZE
        end   = start + self.PAGE_SIZE
        items = qs[start:end]

        return Response({
            "success": True,
            "data": PostSerializer(items, many=True, context={"request": request}).data,
            "meta": {
                "total":     total,
                "page":      page,
                "page_size": self.PAGE_SIZE,
                "has_next":  end < total,
            },
        }, status=status.HTTP_200_OK)

    # ─────────────────────────────────────────────────────
    # 상세: 조회수 +1 — 단, 24시간 윈도우 내 중복 방문은 카운트 안 함
    # ─────────────────────────────────────────────────────
    # 식별 정책:
    #   - 로그인: PostView.user 외래키
    #   - 익명:   PostView.session_key (Django 세션 — 없으면 즉석 생성)
    # 24시간 윈도우: 같은 식별자의 24h 이내 PostView 기록이 있으면 카운트 스킵.
    # 24h 후 재방문은 새 카운트(트래픽 통계 의미 유지).
    # ─────────────────────────────────────────────────────
    def retrieve(self, request, *args, **kwargs):
        post = self.get_object()
        cutoff = timezone.now() - timedelta(hours=24)

        # 식별자 분기
        if request.user.is_authenticated:
            already_viewed = PostView.objects.filter(
                post=post, user=request.user, created_at__gte=cutoff
            ).exists()
            view_log_kwargs = {"post": post, "user": request.user}
        else:
            # 익명 — 세션 키가 없으면 강제 생성(쿠키 셋팅)
            if not request.session.session_key:
                request.session.save()
            sk = request.session.session_key
            already_viewed = PostView.objects.filter(
                post=post, session_key=sk, created_at__gte=cutoff
            ).exists()
            view_log_kwargs = {"post": post, "session_key": sk}

        # 첫 조회(24h 윈도우 외)만 카운트 +1 + 로그 기록
        if not already_viewed:
            PostView.objects.create(**view_log_kwargs)
            Post.objects.filter(pk=post.pk).update(view_count=F("view_count") + 1)

        post.refresh_from_db()
        return Response(
            # context — is_bookmarked 정확히 응답하려면 필수
            {"success": True, "data": PostSerializer(post, context={"request": request}).data},
            status=status.HTTP_200_OK,
        )

    # ─────────────────────────────────────────────────────
    # 작성: author = 로그인 사용자, nickname은 요청 데이터에서
    # ─────────────────────────────────────────────────────
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": _first_error(serializer.errors)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        post = serializer.save(author=request.user)
        return Response(
            {"success": True, "data": PostSerializer(post, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )

    # ─────────────────────────────────────────────────────
    # 수정/삭제: 본인 글만 가능
    # ─────────────────────────────────────────────────────
    def update(self, request, *args, **kwargs):
        del args, kwargs  # DRF router 호환용 시그니처 — 본문은 직접 처리
        post = self.get_object()
        if not self._is_owner(request.user, post):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "수정 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = self.get_serializer(post, data=request.data, partial=False)
        if not serializer.is_valid():
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": _first_error(serializer.errors)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer.save()
        return Response(
            {"success": True, "data": PostSerializer(post).data},
            status=status.HTTP_200_OK,
        )

    def partial_update(self, request, *args, **kwargs):
        del args, kwargs  # DRF router 호환용 시그니처 — 본문은 직접 처리
        post = self.get_object()
        if not self._is_owner(request.user, post):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "수정 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = self.get_serializer(post, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": _first_error(serializer.errors)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer.save()
        post.refresh_from_db()
        return Response(
            {"success": True, "data": PostSerializer(post).data},
            status=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        post = self.get_object()
        if not self._is_owner(request.user, post):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "삭제 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        post.delete()
        return Response({"success": True}, status=status.HTTP_200_OK)

    # ─────────────────────────────────────────────────────
    # 좋아요 토글 — 1인 1회 (DB 유니크 제약으로 보장)
    #   처음 누르면 +1, 같은 사람이 다시 누르면 -1
    # ─────────────────────────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def like(self, request, pk=None):
        post = self.get_object()
        user = request.user

        # ⚠️ atomic 블록 안에서 IntegrityError 가 나면 outer 트랜잭션이 broken 상태가 되어
        # 이후 쿼리가 TransactionManagementError 를 던진다. 따라서 try 를 atomic 바깥으로 두고
        # 실패 시 새 atomic 블록을 다시 열어 언라이크 처리한다.
        try:
            with transaction.atomic():
                PostLike.objects.create(post=post, user=user)
                Post.objects.filter(pk=post.pk).update(like_count=F("like_count") + 1)
            liked = True
        except IntegrityError:
            # 이미 좋아요를 누른 사용자 → 취소(언라이크)
            with transaction.atomic():
                PostLike.objects.filter(post=post, user=user).delete()
                Post.objects.filter(pk=post.pk, like_count__gt=0).update(
                    like_count=F("like_count") - 1
                )
            liked = False

        post.refresh_from_db()
        return Response(
            {"success": True, "data": {"like_count": post.like_count, "liked": liked}},
            status=status.HTTP_200_OK,
        )

    # ─────────────────────────────────────────────────────
    # 북마크 토글 — 1인 1글 1북마크
    #   POST /community/api/posts/<pk>/bookmark/
    # 동작: 없으면 추가, 있으면 삭제 (toggle). PostLike 와 동일 패턴.
    # ─────────────────────────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def bookmark(self, request, pk=None):
        post = self.get_object()
        user = request.user

        # unique_together(post, user) 위반 시 IntegrityError → toggle 해제
        try:
            with transaction.atomic():
                PostBookmark.objects.create(post=post, user=user)
            bookmarked = True
        except IntegrityError:
            with transaction.atomic():
                PostBookmark.objects.filter(post=post, user=user).delete()
            bookmarked = False

        return Response(
            {"success": True, "data": {"bookmarked": bookmarked}},
            status=status.HTTP_200_OK,
        )

    # ─────────────────────────────────────────────────────
    # 북마크 목록 — 로그인 사용자가 저장한 글들 (최근 저장순)
    #   GET /community/api/posts/bookmarked/
    # 사용처: pocket_menu.html '🔖 북마크' 가상탭
    # ─────────────────────────────────────────────────────
    @action(detail=False, methods=["get"], permission_classes=[permissions.IsAuthenticated])
    def bookmarked(self, request):
        # PostBookmark.Meta.ordering = ["-created_at"] 가 저장순 정렬 보장
        post_ids = PostBookmark.objects.filter(user=request.user).values_list("post_id", flat=True)
        qs = self.get_queryset().filter(pk__in=list(post_ids))
        # 저장순 유지 — Case/When 으로 post_ids 순서 그대로
        from django.db.models import Case, When, IntegerField
        ordered_ids = list(PostBookmark.objects.filter(user=request.user).values_list("post_id", flat=True))
        if ordered_ids:
            preserved = Case(*[When(pk=pk, then=pos) for pos, pk in enumerate(ordered_ids)], output_field=IntegerField())
            qs = qs.annotate(_ord=preserved).order_by("_ord")

        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True)
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True)
        return Response({"success": True, "data": ser.data})

    # ─────────────────────────────────────────────────────
    # 이미지 업로드 — 게시글에 사진 첨부 (다중 가능)
    #   POST /community/api/posts/<pk>/upload_image/
    #   Content-Type: multipart/form-data (image, caption?, is_primary?)
    #   본인 글만 첨부 가능
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["post"],
        permission_classes=[permissions.IsAuthenticated],
        parser_classes=[MultiPartParser, FormParser],
    )
    def upload_image(self, request, pk=None):
        post = self.get_object()
        if not self._is_owner(request.user, post):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "이미지 추가 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ImageSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": _first_error(serializer.errors)}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        img = serializer.save(
            content_type=ContentType.objects.get_for_model(Post),
            object_id=post.pk,
            uploaded_by=request.user,
        )
        return Response(
            {"success": True, "data": ImageSerializer(img, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )

    # ─────────────────────────────────────────────────────
    # 이미지 삭제
    #   DELETE /community/api/posts/<pk>/images/<image_pk>/
    #   본인 글의 이미지만 삭제 가능
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["delete"],
        url_path=r"images/(?P<image_pk>[^/.]+)",
        permission_classes=[permissions.IsAuthenticated],
        parser_classes=[JSONParser],
    )
    def delete_image(self, request, pk=None, image_pk=None):
        post = self.get_object()
        if not self._is_owner(request.user, post):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "이미지 삭제 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        img = Image.objects.filter(
            pk=image_pk,
            content_type=ContentType.objects.get_for_model(Post),
            object_id=post.pk,
        ).first()
        if not img:
            return Response(
                {"success": False, "error": {"code": "NOT_FOUND", "message": "이미지를 찾을 수 없습니다."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        img.image.delete(save=False)
        img.delete()
        return Response({"success": True}, status=status.HTTP_200_OK)

    # ─────────────────────────────────────────────────────
    @staticmethod
    def _is_owner(user, post):
        return post.author_id == user.id or user.is_staff


def _first_error(errors):
    """DRF errors dict → 첫 번째 메시지 한 줄로."""
    first = next(iter(errors.values()), ["유효성 검사 실패"])
    if isinstance(first, list) and first:
        return str(first[0])
    return str(first)
