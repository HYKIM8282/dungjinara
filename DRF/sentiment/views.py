from django.contrib.contenttypes.models import ContentType
from rest_framework.viewsets import ReadOnlyModelViewSet

from .models import SentimentResult
from .serializers import SentimentResultReadSerializer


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
