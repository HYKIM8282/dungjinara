# 등급 이름에서 점수 구간을 뺀 변경 — choices 만 바뀌고 DB 구조는 그대로다.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('interactions', '0016_question_deal_type_question_wish_conditions'),
    ]

    operations = [
        migrations.AlterField(
            model_name='agentribbon',
            name='level',
            field=models.PositiveSmallIntegerField(choices=[(0, '리본 없음 (No color)'), (1, '🎀 Sky blue'), (2, '🎀 Blue'), (3, '🎀 Dark blue')], default=0, verbose_name='리본 단계'),
        ),
    ]
