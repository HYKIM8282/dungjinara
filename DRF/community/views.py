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

from interactions.models import Image, Comment, CommentLike, CommentBookmark
from interactions.serializers import ImageSerializer, CommentSerializer

from .models import Post, PostLike, PostBookmark, PostMeToo, PostView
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
        # 댓글 목록(GET)은 비로그인도 읽기 가능 — 작성(POST)부터 로그인 필요.
        # 같은 action 이름이라 메서드로 분기.
        if self.action == "comments" and self.request.method == "GET":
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
        # 비동기 감정분석 task_id — 프론트가 /sentiment/task-status/<id>/ 폴링에 사용 (라이브 데모)
        task_id = getattr(post, "_sentiment_task_id", None)
        return Response(
            {
                "success": True,
                "data": PostSerializer(post, context={"request": request}).data,
                "meta": {"task_id": task_id},
            },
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
    # '나도 겪었어요' 토글 — 1인 1글 1회 (PostBookmark 패턴 복붙)
    #   POST /community/api/posts/<pk>/metoo/
    # 동작: 없으면 추가, 있으면 삭제 (toggle).
    # 카운트("312명도 겪음")는 캐시 없이 metoos.count() 로 즉시 집계.
    # ─────────────────────────────────────────────────────
    @action(detail=True, methods=["post"], permission_classes=[permissions.IsAuthenticated])
    def metoo(self, request, pk=None):
        post = self.get_object()
        user = request.user

        # unique_together(post, user) 위반 시 IntegrityError → toggle 해제
        try:
            with transaction.atomic():
                PostMeToo.objects.create(post=post, user=user)
            marked = True
        except IntegrityError:
            with transaction.atomic():
                PostMeToo.objects.filter(post=post, user=user).delete()
            marked = False

        return Response(
            {"success": True, "data": {"metoo_count": post.metoos.count(), "marked": marked}},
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

    # =========================================================
    # 💬 댓글 (interactions.Comment — GFK 로 이 글에 붙음)
    # =========================================================
    # 모델은 interactions 에 범용으로 두고(향후 중개사 댓글 재사용), API 입구는
    # 이미지(upload_image)와 동일하게 PostViewSet @action 으로 노출 — 프론트가
    # 글 상세 모달에서 그대로 호출. GFK 대상: content_type=Post, object_id=글 pk.
    # =========================================================

    # ─────────────────────────────────────────────────────
    # 댓글 목록(GET) + 작성(POST)
    #   GET  /community/api/posts/<pk>/comments/   (비로그인 가능)
    #   POST /community/api/posts/<pk>/comments/   (로그인 필요)
    # 목록은 오래된→최신 순(Comment.Meta.ordering). 현 규모에선 전체 반환.
    # ─────────────────────────────────────────────────────
    @action(detail=True, methods=["get", "post"], url_path="comments")
    def comments(self, request, pk=None):
        post = self.get_object()

        if request.method == "GET":
            # GenericRelation 역참조 — post.comments.all() (작성자 미리 JOIN)
            comments = list(post.comments.select_related("author").all())
            # is_liked/is_bookmarked 의 댓글당 쿼리(N+1) 제거 —
            #   로그인 시 좋아요/북마크한 댓글 id 집합을 '한 번에' 로드해 context 로 넘김.
            #   CommentSerializer 가 context 집합이 있으면 O(1) in-set 조회로 처리.
            liked_ids, bookmarked_ids = set(), set()
            if request.user.is_authenticated and comments:
                ids = [c.id for c in comments]
                liked_ids = set(
                    CommentLike.objects.filter(comment_id__in=ids, user=request.user)
                    .values_list("comment_id", flat=True)
                )
                bookmarked_ids = set(
                    CommentBookmark.objects.filter(comment_id__in=ids, user=request.user)
                    .values_list("comment_id", flat=True)
                )
            data = CommentSerializer(
                comments,
                many=True,
                context={
                    "request": request,
                    "liked_comment_ids": liked_ids,
                    "bookmarked_comment_ids": bookmarked_ids,
                },
            ).data
            return Response(
                {"success": True, "data": data, "meta": {"total": len(data)}},
                status=status.HTTP_200_OK,
        )

        # POST — 댓글 작성
        serializer = CommentSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": _first_error(serializer.errors)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # 대댓글: parent 가 왔으면 '이 글의 댓글'인지 검증 (다른 글 댓글에 답글 위조 차단)
        parent = serializer.validated_data.get("parent")
        if parent and not self._get_post_comment(post, parent.pk):
            return Response(
                {"success": False, "error": {"code": "VALIDATION", "message": "답글 대상 댓글을 찾을 수 없습니다."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # author + GFK 대상(content_type/object_id)은 뷰에서 주입 (ImageSerializer 와 동일 패턴)
        comment = serializer.save(
            author=request.user,
            content_type=ContentType.objects.get_for_model(Post),
            object_id=post.pk,
        )
        # 💬 comment_count +1 과 감정분석 task 등록은 interactions/signals.py on_comment_created 가 처리.
        #    (모든 생성 경로에서 일관되게 — 뷰에서 직접 세지 않음)
        # 비동기 감정분석 task_id — 프론트가 /sentiment/task-status/<id>/ 폴링에 사용 (Post 와 동일)
        task_id = getattr(comment, "_sentiment_task_id", None)
        return Response(
            {
                "success": True,
                "data": CommentSerializer(comment, context={"request": request}).data,
                "meta": {"task_id": task_id},
            },
            status=status.HTTP_201_CREATED,
        )

    # ─────────────────────────────────────────────────────
    # 댓글 삭제 — 작성자 본인 또는 staff 만
    #   DELETE /community/api/posts/<pk>/comments/<comment_pk>/
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["delete"],
        url_path=r"comments/(?P<comment_pk>[^/.]+)",
        permission_classes=[permissions.IsAuthenticated],
    )
    def delete_comment(self, request, pk=None, comment_pk=None):
        post = self.get_object()
        comment = self._get_post_comment(post, comment_pk)
        if not comment:
            return Response(
                {"success": False, "error": {"code": "NOT_FOUND", "message": "댓글을 찾을 수 없습니다."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        # 본인 댓글 또는 staff 만 삭제
        if not (comment.author_id == request.user.id or request.user.is_staff):
            return Response(
                {"success": False, "error": {"code": "FORBIDDEN", "message": "삭제 권한이 없습니다."}},
                status=status.HTTP_403_FORBIDDEN,
            )
        comment.delete()  # CommentLike/CommentBookmark 는 FK CASCADE 로 함께 삭제.
        #   comment_count -1 + SentimentResult(GFK) 정리는 interactions/signals.py on_comment_deleted 가 처리.
        return Response({"success": True}, status=status.HTTP_200_OK)

    # ─────────────────────────────────────────────────────
    # 댓글 좋아요 토글 — 1인 1회 (PostViewSet.like 패턴 그대로)
    #   POST /community/api/posts/<pk>/comments/<comment_pk>/like/
    # AI 점수 신호용 별도 테이블(CommentLike)에 기록.
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["post"],
        url_path=r"comments/(?P<comment_pk>[^/.]+)/like",
        permission_classes=[permissions.IsAuthenticated],
    )
    def like_comment(self, request, pk=None, comment_pk=None):
        post = self.get_object()
        comment = self._get_post_comment(post, comment_pk)
        if not comment:
            return Response(
                {"success": False, "error": {"code": "NOT_FOUND", "message": "댓글을 찾을 수 없습니다."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        user = request.user

        # atomic 안 IntegrityError → outer 트랜잭션 broken 방지 위해 try 를 바깥에 둠 (like 패턴)
        try:
            with transaction.atomic():
                CommentLike.objects.create(comment=comment, user=user)
                Comment.objects.filter(pk=comment.pk).update(like_count=F("like_count") + 1)
            liked = True
        except IntegrityError:
            with transaction.atomic():
                CommentLike.objects.filter(comment=comment, user=user).delete()
                Comment.objects.filter(pk=comment.pk, like_count__gt=0).update(
                    like_count=F("like_count") - 1
                )
            liked = False

        comment.refresh_from_db()
        return Response(
            {"success": True, "data": {"like_count": comment.like_count, "liked": liked}},
            status=status.HTTP_200_OK,
        )

    # ─────────────────────────────────────────────────────
    # 댓글 북마크 토글 — 1인 1회 (PostViewSet.bookmark 패턴 그대로)
    #   POST /community/api/posts/<pk>/comments/<comment_pk>/bookmark/
    # AI 점수 신호용 별도 테이블(CommentBookmark)에 기록.
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["post"],
        url_path=r"comments/(?P<comment_pk>[^/.]+)/bookmark",
        permission_classes=[permissions.IsAuthenticated],
    )
    def bookmark_comment(self, request, pk=None, comment_pk=None):
        post = self.get_object()
        comment = self._get_post_comment(post, comment_pk)
        if not comment:
            return Response(
                {"success": False, "error": {"code": "NOT_FOUND", "message": "댓글을 찾을 수 없습니다."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        user = request.user

        try:
            with transaction.atomic():
                CommentBookmark.objects.create(comment=comment, user=user)
            bookmarked = True
        except IntegrityError:
            with transaction.atomic():
                CommentBookmark.objects.filter(comment=comment, user=user).delete()
            bookmarked = False

        return Response(
            {"success": True, "data": {"bookmarked": bookmarked}},
            status=status.HTTP_200_OK,
        )

    # ─────────────────────────────────────────────────────
    # 댓글 이미지 업로드 — 댓글에 사진 첨부 (upload_image 패턴, 대상=Comment)
    #   POST /community/api/posts/<pk>/comments/<comment_pk>/upload_image/
    #   본인 댓글만 첨부 가능
    # ─────────────────────────────────────────────────────
    @action(
        detail=True,
        methods=["post"],
        url_path=r"comments/(?P<comment_pk>[^/.]+)/upload_image",
        permission_classes=[permissions.IsAuthenticated],
        parser_classes=[MultiPartParser, FormParser],
    )
    def upload_comment_image(self, request, pk=None, comment_pk=None):
        post = self.get_object()
        comment = self._get_post_comment(post, comment_pk)
        if not comment:
            return Response(
                {"success": False, "error": {"code": "NOT_FOUND", "message": "댓글을 찾을 수 없습니다."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if comment.author_id != request.user.id:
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
            content_type=ContentType.objects.get_for_model(Comment),
            object_id=comment.pk,
            uploaded_by=request.user,
        )
        return Response(
            {"success": True, "data": ImageSerializer(img, context={"request": request}).data},
            status=status.HTTP_201_CREATED,
        )




    # ─────────────────────────────────────────────────────
    @staticmethod
    def _get_post_comment(post, comment_pk):
        """이 글(post)에 실제로 달린 댓글만 조회 — 다른 글의 댓글 pk 위조 차단.

        GFK(content_type=Post, object_id=post.pk) 로 소속을 검증해 None/객체 반환.
        """
        return Comment.objects.filter(
            pk=comment_pk,
            content_type=ContentType.objects.get_for_model(Post),
            object_id=post.pk,
        ).select_related("author").first()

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
