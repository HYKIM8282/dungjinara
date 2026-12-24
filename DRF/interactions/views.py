from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST
from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from django.utils import timezone

from brokers.models import RealEstateAgent
from accounts.permissions import IsBroker, is_broker   # 중개사 판정 부품 재사용 (복붙 금지)
from .models import Image, Review, Question
from .forms import ReviewForm
from .serializers import ImageSerializer, ReviewSerializer, QuestionSerializer


# ────────────────────────────────────────────────
# DRF API ViewSet (선택 - API 용도)
# ────────────────────────────────────────────────

class ReviewViewSet(viewsets.ModelViewSet):
    """리뷰 API ViewSet"""

    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        # ✅ agent_pk 기준으로 필터링
        return Review.objects.filter(
            agent_id=self.kwargs.get('agent_pk')
        )

    def perform_create(self, serializer):
        agent = get_object_or_404(
            RealEstateAgent,
            pk=self.kwargs.get('agent_pk')
        )
        # ✅ 작성자, 중개업소 자동 저장
        serializer.save(author=self.request.user, agent=agent)


class QuestionViewSet(viewsets.ModelViewSet):
    """❓ 중개사 Q&A API — 질문 등록·목록·답변. (2026-06-05)

    - 목록: GET  /interactions/api/questions/?agent=<id>
    - 질문: POST /interactions/api/questions/   {agent, content}
    - 답변: POST /interactions/api/questions/<pk>/answer/   {answer}
    """

    serializer_class   = QuestionSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]
    # 질문 수정(PUT·PATCH)·삭제(DELETE)는 화면에서 쓰지 않으므로 막는다. 답변(answer)은 POST 라 영향 없음.
    http_method_names  = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        qs = Question.objects.all()
        agent_id = self.request.query_params.get('agent')
        if agent_id:
            qs = qs.filter(agent_id=agent_id)

        # ── 익명 1:1 비공개 (2026-06-11) ─────────────────────────
        # 건수는 공개하고 내용은 가린다. 가리는 일은 QuestionSerializer.to_representation 이 한다.
        #   - 비로그인      → 아무것도 안 보임
        #   - 로그인 사용자 → 목록(건수)은 모두 보이고, 내용은 작성자 본인만 볼 수 있음
        #   - 중개사·관리자 → 지금은 다른 로그인 사용자와 같음 (내용이 가려짐, README '현재 한계' 참고)
        user = self.request.user
        if not user.is_authenticated:
            return qs.none()
        if user.is_staff or is_broker(user):
            return qs
        return qs

    def perform_create(self, serializer):
        # ✅ 질문자(author) 자동 저장 — agent 는 body 로 받음
        serializer.save(author=self.request.user)

    @action(detail=True, methods=['post'],
            permission_classes=[permissions.IsAuthenticated])
    def answer(self, request, pk=None):
        """중개사(대표) 답변 — 답변 본문을 채우고 답변일을 기록.

        권한: 첫 답변은 중개사(broker 그룹)만, 이미 답변이 있으면 관리자만. 그 외 403.
        """
        question = self.get_object()
        if question.is_answered:
            if not request.user.is_staff:
                raise PermissionDenied("이미 답변이 달린 질문은 관리자만 다시 답변할 수 있습니다.")
        elif not is_broker(request.user):
            raise PermissionDenied(IsBroker.message)
        question.answer      = (request.data.get('answer') or '').strip()
        question.answered_at = timezone.now()
        question.save(update_fields=['answer', 'answered_at', 'updated_at'])
        return Response(self.get_serializer(question).data)


# ────────────────────────────────────────────────
# 템플릿 뷰 (화면용)
# ────────────────────────────────────────────────

@login_required(login_url='/accounts/login/')
def review_create(request, agent_pk):
    """리뷰 작성 — 텍스트/별점은 ReviewForm, 이미지는 GFK 통합 Image 로 별도 저장."""
    agent = get_object_or_404(RealEstateAgent, pk=agent_pk)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.agent  = agent
            review.author = request.user
            review.save()

            # 첨부 이미지가 있으면 ImageSerializer 로 검증 후 Image(GFK) 저장
            image_file = request.FILES.get('image')
            if image_file:
                img_ser = ImageSerializer(data={'image': image_file})
                if img_ser.is_valid():
                    img_ser.save(
                        content_type=ContentType.objects.get_for_model(Review),
                        object_id=review.pk,
                        uploaded_by=request.user,
                    )
            return redirect('brokers:broker1_detail', pk=agent_pk)
    else:
        form = ReviewForm()

    return render(request, 'interactions/review_form.html', {
        'form': form,
        'agent': agent,
    })


@require_POST       # 링크를 여는 것(GET)만으로는 지워지지 않게
@csrf_protect
@login_required(login_url='/accounts/login/')
def review_delete(request, review_pk):
    """리뷰 삭제 (본인만 가능, POST 만 허용)

    - AJAX POST (axios apiClient) → JSON 응답
    - 일반 POST → redirect
    """
    review = get_object_or_404(Review, pk=review_pk)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    # ✅ 본인 리뷰만 삭제 가능
    if review.author != request.user:
        if is_ajax:
            return JsonResponse(
                {"success": False, "error": "삭제 권한이 없습니다."},
                status=403,
            )
        return redirect('brokers:broker1_detail', pk=review.agent.pk)

    agent_pk = review.agent.pk
    review.delete()

    if is_ajax:
        return JsonResponse({"success": True}, status=200)
    return redirect('brokers:broker1_detail', pk=agent_pk)

@login_required(login_url='/accounts/login/')
def review_update(request, review_pk):
    """리뷰 수정 (본인만 가능)"""
    review = get_object_or_404(Review, pk=review_pk)

    # ✅ 본인 리뷰만 수정 가능
    if review.author != request.user:
        return redirect('brokers:broker1_detail', pk=review.agent.pk)

    if request.method == 'POST':
        form = ReviewForm(request.POST, instance=review)
        if form.is_valid():
            form.save()

            # 새 이미지가 올라오면 기존 이미지를 교체 (단일 이미지 UX 유지)
            image_file = request.FILES.get('image')
            if image_file:
                img_ser = ImageSerializer(data={'image': image_file})
                if img_ser.is_valid():
                    for old in review.images.all():
                        old.image.delete(save=False)
                        old.delete()
                    img_ser.save(
                        content_type=ContentType.objects.get_for_model(Review),
                        object_id=review.pk,
                        uploaded_by=request.user,
                    )
            return redirect('brokers:broker1_detail', pk=review.agent.pk)
    else:
        form = ReviewForm(instance=review)  # ✅ GET: 기존 내용 채워서 보여줌

    return render(request, 'interactions/review_update.html', {
        'form':   form,
        'review': review,
        'agent':  review.agent,
    })