from rest_framework.routers import DefaultRouter

from .views import SentimentResultViewSet

router = DefaultRouter()
router.register(r"results", SentimentResultViewSet, basename="sentiment-result")

urlpatterns = router.urls
