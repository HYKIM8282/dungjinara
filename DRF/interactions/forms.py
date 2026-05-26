from django import forms
from .models import Review


class ReviewForm(forms.ModelForm):
    """중개사 댓글 검증용 (별점 폐기 — 2026-05-26). 이미지는 interactions.Image GFK 별도 흐름."""

    class Meta:
        model  = Review
        fields = ['content']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # 댓글 본문 위젯
        self.fields['content'].widget = forms.Textarea(
            attrs={
                'class': 'form-control form-control-sm',
                'rows': 3,
                'placeholder': '댓글을 작성해주세요.',
            }
        )