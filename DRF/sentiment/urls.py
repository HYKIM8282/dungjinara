# from rest_framework.routers import DefaultRouter

# from .views import SentimentResultViewSet

# router = DefaultRouter()
# router.register(r"results", SentimentResultViewSet, basename="sentiment-result")

# urlpatterns = router.urls

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import SentimentResultViewSet, TaskStatusView

router = DefaultRouter()
router.register(r"results", SentimentResultViewSet, basename="sentiment-result")

urlpatterns = router.urls + [
    path("task-status/<str:task_id>/", TaskStatusView.as_view(), name="task-status"),
]
