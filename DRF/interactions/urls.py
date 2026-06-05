from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

app_name = 'interactions'

# ❓ 중개사 Q&A API — /interactions/api/questions/ (목록·등록·답변)
router = DefaultRouter()
router.register('api/questions', views.QuestionViewSet, basename='question')

urlpatterns = [
    # ✅ 리뷰 작성: /interactions/<agent_pk>/create/
    path('<int:agent_pk>/create/', views.review_create, name='review_create'),

    # ✅ 리뷰 삭제: /interactions/<review_pk>/delete/
    path('<int:review_pk>/delete/', views.review_delete, name='review_delete'),
    # ✅ 추가
    path('<int:review_pk>/update/', views.review_update, name='review_update'),

    # ❓ Q&A API (router)
    path('', include(router.urls)),
]