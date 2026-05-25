from django.apps import AppConfig


class CommunityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "community"
    verbose_name = "커뮤니티"

    def ready(self):
        """앱 로드 완료 시 시그널 연결 (Post.post_save → 자동 감정분석)."""
        from . import signals  # noqa: F401