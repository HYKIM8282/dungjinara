from django.utils.timesince import timesince
from rest_framework import serializers
from .models import Review, Image, Ribbon, Comment, CommentLike, CommentBookmark, Question
from .constants import RIBBON_SVG_PATH, RIBBON_SVG_FILENAMES
from . import qna_constants   # 손님 조건 수집 선택지(거래유형/입주시기/… ) 단일 출처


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
# QuestionSerializer: 중개사 Q&A 직렬화 (2026-06-05 신규)
# ─────────────────────────────────────────────────────────
# write: agent(어느 중개사) + content(질문). author 는 뷰에서 자동.
# read : author_name, agent_name, answer, is_answered, answered_at
# answer 는 read_only — 'answer' 액션으로만 채움(중개사 대표 답변).
# ─────────────────────────────────────────────────────────
class QuestionSerializer(serializers.ModelSerializer):
    """❓ 중개사 Q&A 직렬화 — 익명 1:1 상담 (2026-06-11 개편).

    - author_name 은 항상 '익명' — 질문자/중개사 양쪽 익명 소통.
      (DB 엔 진짜 author 가 저장됨 → admin 에서만 실명 검수)
    - is_mine 으로 작성자 본인은 '내 질문' 을 구분.
    - deal_type / wish_conditions = 손님 조건 7종 (qna_constants.py 화이트리스트 검증).
    """

    author_name = serializers.SerializerMethodField()   # 익명 고정
    agent_name  = serializers.CharField(source='agent.bsnm_cmpnm', read_only=True)
    is_answered = serializers.BooleanField(read_only=True)
    is_mine     = serializers.SerializerMethodField()

    class Meta:
        model  = Question
        fields = [
            'id', 'agent', 'author_name', 'agent_name', 'is_mine',
            'content', 'deal_type', 'wish_conditions',
            'answer', 'answered_at', 'is_answered', 'created_at',
        ]
        # author 번호는 익명 상담이라 응답에 넣지 않음 (저장은 뷰에서 자동, 본인 구분은 is_mine)
        # answer·answered_at 은 'answer' 액션으로만 채움
        read_only_fields = ['answer', 'answered_at', 'created_at']

    def get_author_name(self, obj):
        # 익명 1:1 상담 — 화면엔 항상 '익명'. 본인 구분은 is_mine 으로.
        return "익명"

    def get_is_mine(self, obj):
        # 로그인 사용자가 이 질문의 작성자인가 (비로그인 False) — Comment.get_is_mine 과 동일 패턴
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.author_id == request.user.id

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.get_is_mine(instance):
            data['content'] = "🔒 비공개 상담입니다"
            data['deal_type'] = ""
            data['wish_conditions'] = {}
            data['answer'] = "🔒 비공개 답변입니다"
        return data

    def validate_deal_type(self, value):
        # 빈 값(선택 안 함) 허용. 값이 있으면 화이트리스트 안이어야 함.
        if value and value not in qna_constants.DEAL_TYPE_CHOICES:
            raise serializers.ValidationError("거래유형 값이 올바르지 않습니다.")
        return value

    def validate_wish_conditions(self, value):
        # JSONField — dict 만 허용, 각 키를 qna_constants.WISH_CONDITION_SPEC 규칙으로 검사.
        # 모르는 키는 조용히 버려서(잔재 방지) 항목이 바뀌어도 옛 데이터가 에러 안 나게.
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("희망 조건 형식이 올바르지 않습니다.")
        spec = qna_constants.WISH_CONDITION_SPEC
        cleaned = {}
        for key, raw in value.items():
            rule = spec.get(key)
            if rule is None:
                continue
            kind = rule["kind"]
            if kind == "single":
                if raw and raw not in rule["choices"]:
                    raise serializers.ValidationError(f"'{key}' 값이 선택지에 없습니다.")
                cleaned[key] = raw
            elif kind == "multi":
                if not isinstance(raw, list):
                    raise serializers.ValidationError(f"'{key}' 는 목록이어야 합니다.")
                bad = [v for v in raw if v not in rule["choices"]]
                if bad:
                    raise serializers.ValidationError(f"'{key}' 에 선택지 밖 값: {bad}")
                cleaned[key] = raw
            elif kind == "free":
                text = (raw or "").strip()
                if len(text) > qna_constants.WISH_FREETEXT_MAX_LENGTH:
                    raise serializers.ValidationError(
                        f"'{key}' 는 {qna_constants.WISH_FREETEXT_MAX_LENGTH}자 이내로 적어주세요."
                    )
                cleaned[key] = text
        return cleaned


# ─────────────────────────────────────────────────────────
# CommentSerializer: 범용 댓글 직렬화 (2026-06-02 신규)
# ─────────────────────────────────────────────────────────
# 역할: 댓글 JSON 응답 + 입력 검증. ReviewSerializer 패턴 차용.
# write: content 만 (author·GFK 대상은 뷰에서 .save(**kwargs)로 주입)
# read : id, author_name, content, like_count, is_liked, is_bookmarked, time_ago ...
# context['request'] 필수 — is_liked/is_bookmarked 가 로그인 사용자를 참조.
# 주의(N+1): is_liked/is_bookmarked 가 댓글마다 쿼리 1번씩 → 현 규모(글당 댓글 수십)
#            에선 무시 가능. 트래픽 늘면 뷰에서 liked/bookmarked id 집합 prefetch 로 전환.
# ─────────────────────────────────────────────────────────
class CommentSerializer(serializers.ModelSerializer):
    """💬 댓글 직렬화 — 응답 + 입력 검증."""

    author_name   = serializers.CharField(source="author.username", read_only=True)
    is_liked      = serializers.SerializerMethodField()
    is_bookmarked = serializers.SerializerMethodField()
    # 본인 댓글 여부 — 프론트 삭제버튼 노출 판정을 문자열 비교 대신 서버 권위값으로.
    is_mine       = serializers.SerializerMethodField()
    time_ago      = serializers.SerializerMethodField()
    images        = ImageSerializer(many=True, read_only=True)   # ← 추가: 댓글에 붙은 사진들


    class Meta:
        model  = Comment
        fields = [
            "id",
            "author",
            "author_name",
            "content",
            "like_count",
            "is_liked",
            "is_bookmarked",
            "is_mine",
            "created_at",
            "updated_at",
            "time_ago",
            "images",
            "parent",  # ← 추가
        ]
        read_only_fields = ["author", "like_count", "created_at", "updated_at"]

    def validate_content(self, value):
        # Comment.content max_length=300 과 동일 기준
        v = (value or "").strip()
        if not v:
            raise serializers.ValidationError("댓글 내용을 입력해주세요.")
        if len(v) > 50:
            raise serializers.ValidationError("댓글은 50자 이내여야 합니다.")
        return v

    def get_is_liked(self, obj):
        # 비로그인은 항상 False (프론트가 클릭 시 로그인 안내).
        # 목록 뷰가 context['liked_comment_ids'] 집합을 넘기면 O(1) in-set 조회로 N+1 회피.
        # 단건(작성 응답 등) context 에 집합이 없으면 단일 .exists() 폴백.
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        ids = self.context.get("liked_comment_ids")
        if ids is not None:
            return obj.id in ids
        return CommentLike.objects.filter(comment=obj, user=request.user).exists()

    def get_is_bookmarked(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        ids = self.context.get("bookmarked_comment_ids")
        if ids is not None:
            return obj.id in ids
        return CommentBookmark.objects.filter(comment=obj, user=request.user).exists()

    def get_is_mine(self, obj):
        # 로그인 사용자가 이 댓글의 작성자인가 — 삭제 권한(뷰에서 한 번 더 검증)과 동일 기준
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return obj.author_id == request.user.id

    def get_time_ago(self, obj):
        # 예) "1분 전", "3시간 전" — PostSerializer 와 동일 포맷
        return f"{timesince(obj.created_at).split(',')[0]} 전"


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