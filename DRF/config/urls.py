from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView, TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView


urlpatterns = [
    path("admin/", admin.site.urls),

    # API 명세서 (drf-spectacular 자동생성)
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),                          # 원본 스키마
    path("api/docs/",  SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),  # Swagger UI 화면 ★
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),         # Redoc(선택)

    # Prometheus 메트릭 (/metrics) — django-prometheus 가 자동 노출
    path("", include("django_prometheus.urls")),

    # 회원 관련
    path("accounts/", include("accounts.urls")),

    # brokers 앱은 /brokers/ prefix 로 연결
    path("brokers/", include(("brokers.urls", "brokers"), namespace="brokers")),

    # review / interaction 쪽이 따로 있으면 그대로 유지
    path("interactions/", include("interactions.urls")),

    # 커뮤니티 (게시판/CRUD API)
    path("community/", include(("community.urls", "community"), namespace="community")),

    # 감정분석 결과 조회 API
    path("sentiment/", include("sentiment.urls")),

    # 게이트웨이 (시작 페이지, 공개) — 둥지날아 에디토리얼 홈 렌더 (dashboard.html 재사용, 로그인 불필요)
    path("gateway/", TemplateView.as_view(template_name="brokers/dashboard.html"), name="gateway"),

    # 신뢰 리본 가이드 (공개) — '둥지날아 리본 가이드.dc.html' 디자인
    path("ribbon-guide/", TemplateView.as_view(template_name="brokers/ribbon_guide.html"), name="ribbon_guide"),

    # 루트("/") → 게이트웨이로 리다이렉트
    path("", RedirectView.as_view(url="/gateway/", permanent=False)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

