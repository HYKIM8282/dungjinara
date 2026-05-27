from django.contrib import admin

from .models import Post, PostLike, PostBookmark, PostView


# ─────────────────────────────────────────────────────────
# PostAdmin: 시드 콘텐츠 작성 편의에 초점
# ─────────────────────────────────────────────────────────
# 역할: 운영자(=사용자님)가 카테고리 5종에 시드 글 20개 빠르게 입력하기 위함
# 영향: community/models.py 의 Post 필드 변경 시 list_display 같이 점검 필요
# 주의: save_as=True 는 "다른 이름으로 저장" 버튼을 추가 — 비슷한 시드를 복사 작성할 때 편함
# ─────────────────────────────────────────────────────────
@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display  = ("id", "title", "tab_label", "subcategory_label", "author", "created_at")
    list_filter   = ("tab", "subcategory", "created_at")
    search_fields = ("title", "content", "author__username")
    ordering      = ("-created_at",)
    readonly_fields = ("created_at", "updated_at", "like_count", "view_count")
    save_as = True   # 복사해서 새 글 만들기 (시드 작성 편의)

    fieldsets = (
        ("분류 (필수)", {
            "fields": ("tab", "subcategory", "extra_fields"),
            "description": "5탭+15서브 — constants.py 단일 출처. 탭↔서브 정합성은 serializer 가 검증.",
        }),
        ("기본", {
            "fields": ("title", "content"),
        }),
        ("작성자 / 표시", {
            "fields": ("author", "nickname"),
            "description": "시스템 봇 시드 글은 gov_bot 계정으로 작성하세요.",
        }),
        ("레거시 (DEPRECATED)", {
            "fields": ("category",),
            "classes": ("collapse",),
            "description": "다음 sprint 제거 예정 — 새 글에는 위 tab/subcategory 사용.",
        }),
        ("자동 집계 (수정 불가)", {
            "fields": ("like_count", "view_count", "created_at", "updated_at"),
            "classes": ("collapse",),
        }),
    )

    @admin.display(description="탭", ordering="tab")
    def tab_label(self, obj):
        # 목록에서 이모지 포함 한글 이름 (예: "🏡 소통소통")
        return obj.get_tab_display()

    @admin.display(description="서브", ordering="subcategory")
    def subcategory_label(self, obj):
        # 목록에서 한글 서브 이름 (예: "집 보러 다닌 후기")
        return obj.get_subcategory_display()


@admin.register(PostLike)
class PostLikeAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "user", "created_at")
    list_filter  = ("created_at",)
    search_fields = ("user__username", "post__title")


@admin.register(PostBookmark)
class PostBookmarkAdmin(admin.ModelAdmin):
    # 역할: 사용자가 어떤 글을 북마크 했는지 운영자가 확인용. PostLike 와 동일 패턴.
    list_display  = ("id", "post", "user", "created_at")
    list_filter   = ("created_at",)
    search_fields = ("user__username", "post__title")


@admin.register(PostView)
class PostViewAdmin(admin.ModelAdmin):
    # 역할: 조회수 중복 차단 로그 — 누가/언제/어떤 식별자로 봤는지 디버깅.
    list_display  = ("id", "post", "user", "session_key_short", "created_at")
    list_filter   = ("created_at",)
    search_fields = ("user__username", "post__title", "session_key")
    readonly_fields = ("created_at",)

    @admin.display(description="세션키(앞 8자)")
    def session_key_short(self, obj):
        return obj.session_key[:8] + "…" if obj.session_key else "—"
