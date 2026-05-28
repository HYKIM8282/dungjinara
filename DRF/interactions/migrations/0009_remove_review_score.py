from django.db import migrations


class Migration(migrations.Migration):
    """Review.score 컬럼 제거 — 별점 폐기(2026-05-26) 후속 마이그레이션.

    모델에선 진작 빠졌지만 DB 테이블에는 NOT NULL 컬럼이 남아 INSERT 실패.
    """

    dependencies = [
        ('interactions', '0008_alter_ribbon_model_name_alter_ribbon_model_version'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='review',
            name='score',
        ),
    ]
