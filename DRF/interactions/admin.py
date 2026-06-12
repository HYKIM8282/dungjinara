from django.contrib import admin
from .models import Review, Image, Ribbon, AgentRibbon, Question


# ─────────────────────────────────────────────────────────
# QuestionAdmin — 익명 1:1 상담 검수 (2026-06-11)
# 화면(API)엔 '익명'이지만 admin 에선 실제 author 를 봐야 신고·검수가 가능.
# ─────────────────────────────────────────────────────────
@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display   = ['id', 'agent', 'author', 'deal_type', 'is_answered', 'created_at']
    list_filter    = ['deal_type', 'created_at']
    search_fields  = ['content', 'answer', 'author__username', 'agent__bsnm_cmpnm']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):

    # ✅ 목록에 표시할 컬럼 (별점 폐기 — 2026-05-26)
    list_display = [
        'id',
        'agent',
        'author',
        'content_preview',  # 내용 미리보기 (50자 댓글)
        'created_at',
    ]

    # ✅ 오른쪽 필터 패널
    list_filter = [
        'created_at',   # 날짜 필터
    ]

    # ✅ 검색 기능
    search_fields = [
        'agent__bsnm_cmpnm',   # 상호명 검색
        'author__username',    # 작성자 검색
        'content',             # 내용 검색
    ]

    # ✅ 읽기 전용 필드
    readonly_fields = ['created_at', 'updated_at']

    # ✅ 최신순 정렬
    ordering = ['-created_at']

    # ✅ 내용 미리보기 (30자 이상이면 ... 처리)
    def content_preview(self, obj):
        if len(obj.content) > 30:
            return obj.content[:30] + '...'
        return obj.content
    content_preview.short_description = '내용 미리보기'


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    """범용 이미지(GFK) 관리. 대상 모델/객체ID로 필터·검색."""

    list_display  = ['id', 'content_type', 'object_id', 'is_primary', 'uploaded_by', 'uploaded_at']
    list_filter   = ['content_type', 'is_primary', 'uploaded_at']
    search_fields = ['caption', 'object_id']
    readonly_fields = ['uploaded_at']
    ordering      = ['-uploaded_at']


# ─────────────────────────────────────────────────────────
# RibbonAdmin: 운영자가 글에 리본을 수동 부여 (AI 자동 부여 전 검증용)
# ─────────────────────────────────────────────────────────
# 역할: 2단계-A 단위에서 수동으로 리본을 붙여보고 board.html 표시 동작 확인
# 주의: ⚠ User 에는 부여 불가 — Ribbon.clean() 에서 ValidationError 발생
# ─────────────────────────────────────────────────────────
@admin.register(Ribbon)
class RibbonAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'ribbon_type', 'content_type', 'object_id',
        'is_manual', 'model_name', 'created_at',
    ]
    list_filter   = ['ribbon_type', 'is_manual', 'content_type', 'created_at']
    search_fields = ['object_id', 'reason', 'model_name']
    readonly_fields = ['created_at']
    ordering      = ['-created_at']

    fieldsets = (
        ("어디에 붙일지 (GFK)", {
            "fields": ("content_type", "object_id"),
            "description": "예: community | post + id=3 → 3번 글에 리본 부여",
        }),
        ("어떤 리본", {
            "fields": ("ribbon_type", "is_manual"),
            "description": "수동 부여 시 is_manual=True 체크",
        }),
        ("AI 메타 (자동 부여 시만)", {
            "fields": ("score", "confidence", "model_name", "model_version", "reason"),
            "classes": ("collapse",),
        }),
        ("자동 집계", {
            "fields": ("created_at",),
            "classes": ("collapse",),
        }),
    )


# ─────────────────────────────────────────────────────────
# AgentRibbonAdmin: 중개사 단위 3단계 리본 캐시 확인
# ─────────────────────────────────────────────────────────
# 역할: 자동 갱신된 리본 결과(점수/패널티/리뷰수)를 운영자가 한눈에 검토
# 주의: 사용자 직접 수정보다는 sentiment 분석 결과로 자동 갱신되는 게 정상 흐름
# ─────────────────────────────────────────────────────────
@admin.register(AgentRibbon)
class AgentRibbonAdmin(admin.ModelAdmin):
    list_display = [
        'agent', 'level', 'score', 'penalty', 'review_count', 'updated_at',
    ]
    list_filter   = ['level', 'updated_at']
    search_fields = ['agent__bsnm_cmpnm', 'agent__jurirno']
    readonly_fields = ['updated_at']
    ordering      = ['-score']