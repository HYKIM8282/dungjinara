from django.contrib import admin

from .models import Post, PostLike


# ─────────────────────────────────────────────────────────
# PostAdmin: 시드 콘텐츠 작성 편의에 초점
# ─────────────────────────────────────────────────────────
# 역할: 운영자(=사용자님)가 카테고리 5종에 시드 글 20개 빠르게 입력하기 위함
# 영향: community/models.py 의 Post 필드 변경 시 list_display 같이 점검 필요
# 주의: save_as=True 는 "다른 이름으로 저장" 버튼을 추가 — 비슷한 시드를 복사 작성할 때 편함
# ─────────────────────────────────────────────────────────
@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display  = ("id", "title", "category_label", "author", "created_at")
    list_filter   = ("category", "created_at")
    search_fields = ("title", "content", "author__username")
    ordering      = ("-created_at",)
    readonly_fields = ("created_at", "updated_at", "like_count", "view_count")
    save_as = True   # 복사해서 새 글 만들기 (시드 작성 편의)

    fieldsets = (
        ("기본", {
            "fields": ("category", "title", "content"),
        }),
        ("작성자 / 표시", {
            "fields": ("author", "nickname"),
            "description": "시스템 봇 시드 글은 gov_bot 계정으로 작성하세요.",
        }),
        ("자동 집계 (수정 불가)", {
            "fields": ("like_count", "view_count", "created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    @admin.display(description="카테고리", ordering="category")
    def category_label(self, obj):
        # 목록에서 이모지 포함 한글 이름으로 보이게 (예: "🌱 첫집 일기")
        return obj.get_category_display()


@admin.register(PostLike)
class PostLikeAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "user", "created_at")
    list_filter  = ("created_at",)
    search_fields = ("user__username", "post__title")
