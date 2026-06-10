"""recalc_ribbon_levels — 시군구별 '상대평가'로 AgentRibbon 등급 재할당 (A 제한장치).

────────────────────────────────────────────────────────────────────────
A 제한 (지역 상대평가):
  같은 동네(ld_code) 안에서 score 백분위로 등급을 끊는다.
  → "우리 동네 상위 10%만 블루" (절대점수가 아니라 동네 내 순위)

왜 필요한가:
  공공점수가 다들 비슷하게 높아(보증15 + 자격경력 ≈ 27~30) 절대컷(91/81/61)
  으로는 변별이 안 됨 → 동네 내 상대순위로 변별.
  (설계 정본: vault `리본-희소성-제한장치-설계` A 항목)

DRY:
  점수 계산은 sentiment/services.py::update_agent_ribbon() 을 그대로 재사용.
  이 명령은 "계산된 score 를 동네별 백분위로 등급 매기는" 부분만 담당.
  → 잔재 함수(calc_trust_score 등)와 무관 / 기존 코드 수정 0.

사용:
  python manage.py recalc_ribbon_levels                # 전체 시군구
  python manage.py recalc_ribbon_levels --ldcode 11680 # 강남만 (빠름 — 먼저 이걸로 테스트)
────────────────────────────────────────────────────────────────────────
"""
from collections import defaultdict

from django.core.management.base import BaseCommand

from brokers.models import RealEstateAgent
from interactions.models import AgentRibbon
from sentiment.services import update_agent_ribbon


class Command(BaseCommand):
    help = "시군구별 상대평가로 AgentRibbon 등급 재할당 (A 제한장치)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--ldcode", type=str, default=None,
            help="특정 시군구코드만 (예: 11680 강남). 없으면 전체.",
        )
        # 상대평가 컷 (상위 누적 비율) — 리본 색 이름과 통일 (2026-06-10)
        parser.add_argument("--dark-blue", type=float, default=0.10, help="상위 ~10% Dark blue(최상위)")
        parser.add_argument("--blue",      type=float, default=0.30, help="상위 ~30% Blue(중간)")
        parser.add_argument("--sky-blue",  type=float, default=0.60, help="상위 ~60% Sky blue(최하위)")
        parser.add_argument(
            "--by-dong", action="store_true",
            help="동(洞) 단위 상대평가 (mnnmadr 지번주소에서 법정동 추출). 없으면 구 단위.",
        )

    def handle(self, *args, **opts):
        qs = RealEstateAgent.objects.all()
        if opts["ldcode"]:
            qs = qs.filter(ld_code=opts["ldcode"])

        # ── ① 모든 중개소 score 계산 (게이트 통과 + 점수 있는 것만 상대평가 대상) ──
        self.stdout.write("① score 계산 중 (update_agent_ribbon 재사용)...")
        groups = defaultdict(list)        # ld_code -> [AgentRibbon, ...]
        total = qs.count()
        for i, agent in enumerate(qs.iterator(), 1):
            ribbon = update_agent_ribbon(agent)        # score 계산 + 저장 (기존 함수)
            # 게이트(영업·보증) 통과 = 공공점수>0 이면 상대평가 대상 (2026-06-10 공공+활동 하이브리드).
            # 공공데이터(보증·자격)로 모든 구에 리본 부여 + 활동은 점수 부스터로 순위 상승.
            # (폐업·보증만료는 update_agent_ribbon 게이트에서 score=0 → 자동 제외 = No color)
            if ribbon and ribbon.score > 0:
                if opts["by_dong"]:
                    # mnnmadr(지번주소)에서 '동'으로 끝나는 토큰 = 법정동 (예: 강남구 역삼동 → 역삼동)
                    parts = (agent.mnnmadr or "").split()
                    dong = next((p for p in parts if p.endswith("동")), "(동없음)")
                    key = f"{agent.ld_code}·{dong}"
                else:
                    key = agent.ld_code or "(없음)"
                groups[key].append(ribbon)
            if i % 500 == 0:
                self.stdout.write(f"  {i}/{total} 처리...")

        # ── ② 시군구별 등급 재할당 ──
        # 큰 구: 상위 %로 끊기(백분위). 작은 구: 인원 3등분해 3색 모두 부여
        # (작은 동네도 기준을 낮춰 Dark blue/Blue/Sky blue 가 다 나오게 — 2026-06-10).
        # ❌ floor_score 없음: 절대 점수 미달이어도 동네 순위로 리본 (형 의도 = 상대평가).
        from interactions.constants import SMALL_DISTRICT_SIZE
        self.stdout.write("② 시군구별 상대평가 등급 재할당...")
        dark_blue, blue, sky_blue = opts["dark_blue"], opts["blue"], opts["sky_blue"]
        TIERS = [AgentRibbon.LEVEL_DARK_BLUE, AgentRibbon.LEVEL_BLUE, AgentRibbon.LEVEL_SKY_BLUE]
        for ld_code, ribbons in sorted(groups.items()):
            ribbons.sort(key=lambda r: r.score, reverse=True)   # 높은 점수 먼저
            n = len(ribbons)
            n_dark = n_blue = n_sky = 0
            for rank, r in enumerate(ribbons):
                if n < SMALL_DISTRICT_SIZE:
                    # 작은 구: 순위를 3등분 → 위에서부터 Dark blue/Blue/Sky blue 골고루
                    r.level = TIERS[min(2, rank * 3 // n)]
                else:
                    # 큰 구: 백분위 컷
                    pct = rank / n              # 0=최상위, 1=최하위
                    if   pct < dark_blue: r.level = AgentRibbon.LEVEL_DARK_BLUE
                    elif pct < blue:      r.level = AgentRibbon.LEVEL_BLUE
                    elif pct < sky_blue:  r.level = AgentRibbon.LEVEL_SKY_BLUE
                    else:             r.level = AgentRibbon.LEVEL_NONE
                # 등급별 카운트
                if   r.level == AgentRibbon.LEVEL_DARK_BLUE: n_dark += 1
                elif r.level == AgentRibbon.LEVEL_BLUE:      n_blue += 1
                elif r.level == AgentRibbon.LEVEL_SKY_BLUE:  n_sky  += 1
                r.save(update_fields=["level"])
            self.stdout.write(
                f"  {ld_code}: {n}명 → Dark blue {n_dark} / Blue {n_blue} / Sky blue {n_sky}"
            )

        self.stdout.write(self.style.SUCCESS(f"✅ {len(groups)}개 구 상대평가 완료"))
