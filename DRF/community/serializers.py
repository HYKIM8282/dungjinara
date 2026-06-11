from django.contrib.contenttypes.models import ContentType
from django.utils.timesince import timesince
from rest_framework import serializers

from brokers.models import RealEstateAgent
from interactions.models import Ribbon
from interactions.serializers import ImageSerializer, RibbonSerializer
from .permissions import can_write


from .constants import (
    CONTENT_MAX_LENGTH,
    REQUIRED_EXTRA_FIELDS,
    TAB_TO_SUBS,
    TITLE_MAX_LENGTH,
)
from .models import Post, PostBookmark, PostMeToo


class PostSerializer(serializers.ModelSerializer):
    """커뮤니티 글 직렬화 — JSON 응답 + 입력 검증.

    검증 항목 (constants.py 단일 출처):
    - title 길이 (TITLE_MAX_LENGTH)
    - content 길이 (CONTENT_MAX_LENGTH = 50자, community 규칙)
    - tab↔subcategory 정합성 (TAB_TO_SUBS)
    - 서브별 필수 extra_fields (REQUIRED_EXTRA_FIELDS)
    """

    author_name         = serializers.SerializerMethodField()
    tab_display         = serializers.CharField(source="get_tab_display",         read_only=True)
    subcategory_display = serializers.CharField(source="get_subcategory_display", read_only=True)
    # 레거시 — 응답에만 노출 (다음 sprint 제거 예정)
    category_display    = serializers.CharField(source="get_category_display",    read_only=True)
    time_ago            = serializers.SerializerMethodField()
    # 통합 이미지(GFK) — 글에 붙은 사진들 (다중 가능). 응답 전용.
    images              = ImageSerializer(many=True, read_only=True)
    # ★ 리본(GFK) — 글에 붙은 색상 리본. 응답 전용 (생성은 Admin/AI 태스크에서).
    ribbons             = serializers.SerializerMethodField()
    # 로그인 사용자가 이 글을 북마크 했는지 — 프론트에서 🔖 활성/비활성 토글에 사용
    is_bookmarked       = serializers.SerializerMethodField()
    # ✋ '나도 겪었어요' — 누른 사람 수 + 내가 눌렀는지 (프론트 버튼 숫자·활성 표시)
    metoo_count         = serializers.SerializerMethodField()
    is_metoo            = serializers.SerializerMethodField()
    # 작성 후 24시간 내 글에 NEW 뱃지 — 프론트에서 작은 빨간 표시
    is_new              = serializers.SerializerMethodField()

    # ─────────────────────────────────────────────────────
    # 🏢 관련 부동산 — 글쓰기 모달의 브로커 검색·선택 결과
    # ─────────────────────────────────────────────────────
    # 입출력: related_agent_id (INT) — JS 의 payload 키와 일치 (source 로 모델 필드 매핑)
    #   - 쓰기: 클라이언트 → DRF 자동 검증(존재 여부) + Post.related_agent FK 저장
    #   - 읽기: 응답에 부동산 ID 노출
    # 읽기 전용: 부동산 표시 정보 (게시판/모달 별도 호출 없이 카드에 바로 표시)
    # ─────────────────────────────────────────────────────
    related_agent_id = serializers.PrimaryKeyRelatedField(
        source="related_agent",
        queryset=RealEstateAgent.objects.all(),
        required=False,
        allow_null=True,
        help_text="brokers.RealEstateAgent.id (선택)",
    )
    related_agent_name   = serializers.SerializerMethodField()
    related_agent_rep    = serializers.SerializerMethodField()
    related_agent_region = serializers.SerializerMethodField()

    class Meta:
        model  = Post
        fields = [
            "id",
            "title",
            "content",
            # 새 분류 — 입력 + 응답
            "tab",
            "tab_display",
            "subcategory",
            "subcategory_display",
            "extra_fields",
            # 레거시 — 응답만 (read_only)
            "category",
            "category_display",
            "author",
            "author_name",
            "nickname",
            "like_count",
            "view_count",
            "comment_count",   # 💬 댓글 수 (서버 관리, read-only)
            "created_at",
            "updated_at",
            "time_ago",
            "images",
            "ribbons",
            "is_bookmarked",
            "metoo_count",
            "is_metoo",
            "is_new",
            # 🏢 관련 부동산 (write: related_agent_id / read: id + 표시 3종)
            "related_agent_id",
            "related_agent_name",
            "related_agent_rep",
            "related_agent_region",
        ]
        read_only_fields = [
            "author",
            "category",   # 레거시 — 새 글은 tab/subcategory 로만 받음
            "like_count",
            "view_count",
            "comment_count",
            "created_at",
            "updated_at",
        ]

    def get_author_name(self, obj):
        # 닉네임을 입력했으면 닉네임, 비웠으면 회원 username
        if obj.nickname:
            return obj.nickname
        return obj.author.username if obj.author else "익명"

    def get_time_ago(self, obj):
        # 예) "1분", "3시간", "2일" 뒤에 "전" 부가
        return f"{timesince(obj.created_at).split(',')[0]} 전"

    def get_ribbons(self, obj):
        # 이 글에 붙은 리본들 (GFK 역방향 조회)
        ct = ContentType.objects.get_for_model(Post)
        qs = Ribbon.objects.filter(content_type=ct, object_id=obj.id)
        return RibbonSerializer(qs, many=True, context=self.context).data

    def get_is_bookmarked(self, obj):
        # 비로그인은 무조건 False — 프론트에선 클릭 시 로그인 페이지로 안내
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return PostBookmark.objects.filter(post=obj, user=request.user).exists()

    def get_metoo_count(self, obj):
        # ✋ '나도 겪었어요' 누른 총 인원 ("312명도 겪음")
        return obj.metoos.count()

    def get_is_metoo(self, obj):
        # 로그인 사용자가 이 글에 '나도 겪었어요'를 눌렀는지 (버튼 활성 표시용)
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return PostMeToo.objects.filter(post=obj, user=request.user).exists()

    def get_is_new(self, obj):
        # 작성 후 24시간 이내 글에 NEW 뱃지 — 한국시간 기준 timezone-aware 비교
        from datetime import timedelta
        from django.utils import timezone
        return obj.created_at >= timezone.now() - timedelta(hours=24)

    # ─── 🏢 관련 부동산 표시 필드 (모두 read-only) ───
    # 게시판 카드/모달 복원에 사용 — 별도 brokers API 호출 없이 한 번에 표시.
    # related_agent_id 가 None 이면 모두 None 반환.

    def get_related_agent_name(self, obj):
        # 상호명 (bsnm_cmpnm) — "세로공인중개사사무소"
        return obj.related_agent.bsnm_cmpnm if obj.related_agent_id else None

    def get_related_agent_rep(self, obj):
        # 대표자명 (brkr_nm) — "김희영"
        return obj.related_agent.brkr_nm if obj.related_agent_id else None

    def get_related_agent_region(self, obj):
        # 지역 — "서울특별시 송파구" 의 마지막 "구"/"시"/"군" 토큰만 추출
        if not obj.related_agent_id:
            return None
        name = obj.related_agent.ld_code_nm or ""
        for token in reversed(name.split()):
            if token.endswith(("구", "시", "군")):
                return token
        return name or None

    # ─── 단일 필드 검증 ───

    def validate_title(self, value):
        v = (value or "").strip()
        if not v:
            raise serializers.ValidationError("제목을 입력해주세요.")
        if len(v) > TITLE_MAX_LENGTH:
            raise serializers.ValidationError(f"제목은 {TITLE_MAX_LENGTH}자 이내여야 합니다.")
        return v

    def validate_content(self, value):
        # constants.CONTENT_MAX_LENGTH (50자) 적용 — community 규칙
        v = (value or "").strip()
        if not v:
            raise serializers.ValidationError("내용을 입력해주세요.")
        if len(v) > CONTENT_MAX_LENGTH:
            raise serializers.ValidationError(f"본문은 {CONTENT_MAX_LENGTH}자 이내여야 합니다.")
        return v

    # ─── 다중 필드 검증: 탭↔서브 정합성 + 필수 extra_fields ───

    def validate(self, attrs):
        """탭↔서브카테고리 매핑과 서브별 필수 추가입력을 검증.

        partial=True (PATCH) 케이스: attrs 에 없는 필드는 instance fallback 으로 채움.
        새 글(create): instance=None → getattr 가 None 반환 → 검증 통과(필드 없음).
        """
        tab          = attrs.get("tab",          getattr(self.instance, "tab",          None))
        subcategory  = attrs.get("subcategory",  getattr(self.instance, "subcategory",  None))
        extra_fields = attrs.get("extra_fields", getattr(self.instance, "extra_fields", {}) or {})

        # 0) 글쓰기 권한 — 이 사용자가 이 탭에 쓸 수 있나 (작성·수정 공통)
        write_tab = tab or "commune"          # tab 미지정 새 글은 모델 기본값 commune
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user is not None and not can_write(user, write_tab):
            raise serializers.ValidationError({
                "tab": "이 카테고리에는 글을 쓸 권한이 없어요."
            })

        # 1) 탭↔서브 정합성 — 예: tab=commune 인데 subcategory=contract_review 차단
        if tab and subcategory:
            allowed_subs = TAB_TO_SUBS.get(tab, [])
            if subcategory not in allowed_subs:
                raise serializers.ValidationError({
                    "subcategory": (
                        f"'{tab}' 탭에는 '{subcategory}' 서브를 사용할 수 없습니다. "
                        f"허용 서브: {', '.join(allowed_subs)}"
                    )
                })

        # 2) 서브별 필수 extra_fields — 예: damage_share 면 피해유형/발생시기 필수
        required_keys = REQUIRED_EXTRA_FIELDS.get(subcategory, [])
        if required_keys:
            missing = [k for k in required_keys if not extra_fields.get(k)]
            if missing:
                raise serializers.ValidationError({
                    "extra_fields": (
                        f"'{subcategory}' 서브는 다음 필드가 필수입니다: {', '.join(missing)}"
                    )
                })

        return attrs
