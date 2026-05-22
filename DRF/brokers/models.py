from django.contrib.contenttypes.fields import GenericRelation
from django.db import models
from django.utils import timezone


class RealEstateAgent(models.Model):
    ld_code          = models.CharField(max_length=10,  verbose_name="시군구코드")
    ld_code_nm       = models.CharField(max_length=50,  verbose_name="시군구명")
    jurirno          = models.CharField(max_length=20,  unique=True, verbose_name="등록번호")
    bsnm_cmpnm       = models.CharField(max_length=100, verbose_name="사업자상호")
    brkr_nm          = models.CharField(max_length=50,  verbose_name="중개업자명")
    sttus_se_code    = models.CharField(max_length=5,   verbose_name="상태구분코드")
    sttus_se_code_nm = models.CharField(max_length=20,  verbose_name="상태구분명")
    regist_de        = models.DateField(verbose_name="등록일자")
    estbs_begin_de   = models.DateField(blank=True, null=True, verbose_name="보증설정시작일")
    estbs_end_de     = models.DateField(blank=True, null=True, verbose_name="보증설정종료일")
    last_updt_dt     = models.DateField(verbose_name="데이터기준일자")
    mnnmadr          = models.CharField(max_length=200, blank=True, verbose_name="지번주소")
    rdnmadr          = models.CharField(max_length=200, blank=True, verbose_name="도로명주소")
    rdnmadr_code     = models.CharField(max_length=25,  blank=True, verbose_name="도로명주소코드")

    # ✅ [추가] 카카오맵 마커 표시용 좌표 필드
    # 카카오 주소검색 API로 rdnmadr → 좌표 변환 후 저장
    lat = models.FloatField(null=True, blank=True, verbose_name="위도")
    lng = models.FloatField(null=True, blank=True, verbose_name="경도")
    # ✅ [추가 끝]

    # 통합 이미지 모델(interactions.Image) 역방향 접근 — agent.images.all() 가능
    # 문자열 'interactions.Image' 로 참조해 순환 import 회피
    images = GenericRelation('interactions.Image')

    class Meta:
        db_table         = "real_estate_agent"
        verbose_name     = "부동산 중개업소"
        verbose_name_plural = "부동산 중개업소 목록"
        ordering         = ["-regist_de"]

    def __str__(self):
        return f"{self.bsnm_cmpnm} / {self.brkr_nm}"

    @property
    def years_in_business(self):
        # 등록일(regist_de)부터 오늘까지의 영업 햇수 (소수점 1자리)
        # 등록일이 없거나 미래 날짜면 None 반환
        if not self.regist_de:
            return None
        today = timezone.localdate()
        days = (today - self.regist_de).days
        if days < 0:
            return None
        return round(days / 365.25, 1)

    @property
    def coverage_alert(self):
        # 공제(보증) 만료 임박/경과 판정.
        # status: "normal" | "warning"(30일 이내) | "expired"
        # days: warning일 땐 남은 일수, expired일 땐 경과 일수
        if not self.estbs_end_de:
            return None
        today = timezone.localdate()
        days_left = (self.estbs_end_de - today).days
        if days_left < 0:
            return {"status": "expired", "days": abs(days_left)}
        if days_left <= 30:
            return {"status": "warning", "days": days_left}
        return {"status": "normal", "days": days_left}


class EBBrokerInfo(models.Model):
    ld_code             = models.CharField(max_length=10,  verbose_name="시군구코드", db_index=True)
    ld_code_nm          = models.CharField(max_length=100, verbose_name="시군구명",   blank=True, default="")
    jurirno             = models.CharField(max_length=50,  verbose_name="등록번호",   blank=True, default="", db_index=True)
    bsnm_cmpnm          = models.CharField(max_length=200, verbose_name="사업자상호", blank=True, default="")
    brkr_nm             = models.CharField(max_length=100, verbose_name="중개업자명", blank=True, default="")
    brkr_asort_code     = models.CharField(max_length=10,  verbose_name="중개업자종별코드", blank=True, default="")
    brkr_asort_code_nm  = models.CharField(max_length=50,  verbose_name="중개업자종별명",   blank=True, default="")
    crqfc_no            = models.CharField(max_length=50,  verbose_name="자격증번호", blank=True, default="")
    crqfc_acqdt         = models.DateField(verbose_name="자격증취득일", null=True, blank=True)
    ofcps_se_code       = models.CharField(max_length=10,  verbose_name="직위구분코드", blank=True, default="")
    ofcps_se_code_nm    = models.CharField(max_length=50,  verbose_name="직위구분명",   blank=True, default="")
    last_updt_dt        = models.DateField(verbose_name="데이터기준일자", null=True, blank=True)
    fetched_at          = models.DateTimeField(auto_now_add=True, verbose_name="수집일시")

    class Meta:
        db_table         = "eb_broker_info"
        verbose_name     = "부동산중개업자정보"
        verbose_name_plural = "부동산중개업자정보 목록"
        indexes = [
            models.Index(fields=["ld_code", "brkr_nm"], name="idx_broker_code_name"),
            models.Index(fields=["bsnm_cmpnm"],          name="idx_broker_company"),
        ]

    def __str__(self):
        return f"[{self.ld_code_nm}] {self.bsnm_cmpnm} - {self.brkr_nm}"


# BrokerImage 모델은 interactions.Image (GFK 통합) 로 흡수됨 — 4단계에서 제거
