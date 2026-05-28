from django.apps import AppConfig


class BrokersConfig(AppConfig):
    name = 'brokers'
    # ✅ PK 타입을 명시 — 기존 마이그레이션(0001~0007)이 AutoField(int) 로 만들어진 상태라
    #    Django 의 새 기본값 BigAutoField 와 충돌하면서 매번 makemigrations 가
    #    PK 변경 마이그레이션을 자동 생성하던 W042 경고를 원천 차단.
    #    데이터 그대로 유지, 추후 BigAutoField 로 옮길 때만 별도 마이그레이션 작성.
    default_auto_field = "django.db.models.AutoField"
