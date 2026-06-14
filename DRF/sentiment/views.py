from django.contrib.contenttypes.models import ContentType
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import SentimentResult
from .serializers import SentimentResultReadSerializer

from celery.result import AsyncResult
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import serializers
from drf_spectacular.utils import extend_schema, inline_serializer


class TaskStatusView(APIView):
    """Celery 분석 작업 상태 조회 — GET /sentiment/task-status/<task_id>/

    프론트가 task_id로 "분석중 → 완료"를 폴링(주기 조회)할 때 사용.
    """

    @extend_schema(
        responses=inline_serializer("TaskStatusResponse", {
            "task_id": serializers.CharField(),
            "state": serializers.CharField(),
            "ready": serializers.BooleanField(),
        }),
        description="Celery 작업 상태 폴링 — PENDING/STARTED/SUCCESS/FAILURE",
    )
    def get(self, request, task_id):
        result = AsyncResult(task_id)
        return Response({
            "task_id": task_id,
            "state": result.state,    # PENDING(대기)/STARTED(진행)/SUCCESS(완료)/FAILURE(실패)
            "ready": result.ready(),  # 끝났으면 True
        })



class SentimentResultViewSet(ReadOnlyModelViewSet):
    """AI 감정분석 결과 조회 API (읽기 전용).

    - GET /sentiment/results/                              → 전체(최신순)
    - GET /sentiment/results/?target_model=comment&target_id=5 → 특정 대상 결과
    - GET /sentiment/results/<id>/                         → 하나
    """

    queryset = SentimentResult.objects.all()
    serializer_class = SentimentResultReadSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        target_model = self.request.query_params.get("target_model")
        target_id = self.request.query_params.get("target_id")
        if target_model and target_id:
            ct = ContentType.objects.filter(model=target_model).first()
            if ct:
                qs = qs.filter(target_type=ct, target_id=target_id)
        return qs
