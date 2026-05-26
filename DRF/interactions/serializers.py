from rest_framework import serializers
from .models import Review, Image, Ribbon
from .constants import RIBBON_SVG_PATH, RIBBON_SVG_FILENAMES


class ImageSerializer(serializers.ModelSerializer):
    """범용 Image(GFK) 시리얼라이저 — 입력 검증과 응답 직렬화를 모두 담당.

    write 필드: image, caption, is_primary
    read 필드 : id, image_url, caption, is_primary, uploaded_by, uploaded_at
    GFK 필드(content_type, object_id) 와 uploaded_by 는 뷰에서 .save(**kwargs)로 주입.
    응답 필드는 기존 BrokerImageSerializer와 호환 → 프론트엔드 JS 변경 없이 전환.
    """

    ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
    MAX_SIZE      = 5 * 1024 * 1024  # 5MB

    image_url   = serializers.SerializerMethodField()
    uploaded_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model  = Image
        fields = ["id", "image", "image_url", "caption", "is_primary", "uploaded_by", "uploaded_at"]
        read_only_fields = ["id", "image_url", "uploaded_by", "uploaded_at"]
        extra_kwargs = {
            "image":      {"write_only": True, "required": True},
            "caption":    {"required": False},
            "is_primary": {"required": False},
        }

    def get_image_url(self, obj):
        request = self.context.get("request")
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        return obj.image.url if obj.image else None

    def validate_image(self, value):
        if value.content_type not in self.ALLOWED_TYPES:
            raise serializers.ValidationError("JPG·PNG·WEBP·GIF 형식만 업로드 가능합니다.")
        if value.size > self.MAX_SIZE:
            raise serializers.ValidationError("파일 크기는 5MB 이하여야 합니다.")
        return value


class ReviewSerializer(serializers.ModelSerializer):

    # ✅ 작성자 이름 읽기 전용
    author_name = serializers.CharField(
        source='author.username',
        read_only=True
    )

    # ✅ 통합 이미지(GFK) — 댓글에 붙은 사진들 (다중 가능). 응답 전용.
    images = ImageSerializer(many=True, read_only=True)

    class Meta:
        model  = Review
        fields = [
            'id',
            'agent',
            'author',
            'author_name',
            'content',          # 50자 제한 (Review.content max_length)
            'images',
            'created_at',
            'updated_at',
        ]
        # ✅ author, agent 는 자동 처리 (직접 입력 불필요)
        read_only_fields = ['author', 'agent', 'created_at', 'updated_at']


# ─────────────────────────────────────────────────────────
# RibbonSerializer: 글 상세/목록에 리본 표시할 때 사용 (3단계 통합 — 2026-05-27)
# ─────────────────────────────────────────────────────────
# 역할: Post 응답에 포함되는 리본 정보를 직렬화 (단계 + SVG URL).
# 영향: community/serializers.py 의 PostSerializer.ribbons 필드에서 nested 사용.
# 주의: 응답 전용 (read_only). 리본 생성은 Admin 또는 Celery analyze_post_task 에서.
# 변경 (2026-05-27): color_class 필드 폐기 → svg_url 도입.
#   SVG 파일 자체에 색이 들어가있어서 CSS 클래스 매핑 불필요.
#   board.js 가 svg_url 그대로 <img src> 에 박음.
# ─────────────────────────────────────────────────────────
class RibbonSerializer(serializers.ModelSerializer):
    """글 응답에 포함되는 리본 — 3단계 코드키 + 한글이름 + SVG URL."""

    ribbon_label = serializers.CharField(source='get_ribbon_type_display', read_only=True)
    svg_url      = serializers.SerializerMethodField()

    class Meta:
        model  = Ribbon
        fields = [
            'id',
            'ribbon_type',    # 'top' / 'gem' / 'rich'
            'ribbon_label',   # '으뜸 리본' / '보석 리본' / '알찬 리본'
            'svg_url',        # 예: '/static/img/interactions/ribbon/level3_top.svg'
            'is_manual',
            'model_name',
            'reason',
            'created_at',
        ]

    def get_svg_url(self, obj):
        # constants.py 단일 출처로 SVG URL 조립.
        # RIBBON_SVG_FILENAMES dict 로 ribbon_type → 파일명 매핑.
        # 파일명 못 찾으면 (잘못된 ribbon_type 값) 빈 문자열 → 프론트가 안 그림.
        filename = RIBBON_SVG_FILENAMES.get(obj.ribbon_type)
        return RIBBON_SVG_PATH + filename if filename else ""