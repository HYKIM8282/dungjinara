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
        # 상대평가 컷 (상위 누적 비율) — 필요하면 발표 때 조정
        parser.add_argument("--blue", type=float, default=0.10, help="상위 ~10% 블루")
        parser.add_argument("--green", type=float, default=0.30, help="상위 ~30% 라벤더")
        parser.add_argument("--sky", type=float, default=0.60, help="상위 ~60% 하늘")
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
            # 게이트 통과(score>0)면 상대평가 대상 — 절대등급(level)이 NONE이어도 동네 순위로 재할당.
            # (A 상대평가 핵심: 절대 61 미달이어도 "우리 동네 상위 10%"는 블루)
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

        # ── ② 시군구별 백분위 → 등급 재할당 ──
        self.stdout.write("② 시군구별 상대평가 등급 재할당...")
        blue, green, sky = opts["blue"], opts["green"], opts["sky"]
        for ld_code, ribbons in sorted(groups.items()):
            ribbons.sort(key=lambda r: r.score, reverse=True)   # 높은 점수 먼저
            n = len(ribbons)
            n_blue = n_green = n_sky = 0
            for rank, r in enumerate(ribbons):
                pct = rank / n                  # 0=최상위, 1=최하위
                if pct < blue:
                    r.level = AgentRibbon.LEVEL_BLUE
                    n_blue += 1
                elif pct < green:
                    r.level = AgentRibbon.LEVEL_GREEN
                    n_green += 1
                elif pct < sky:
                    r.level = AgentRibbon.LEVEL_RED
                    n_sky += 1
                else:
                    r.level = AgentRibbon.LEVEL_NONE
                r.save(update_fields=["level"])
            self.stdout.write(
                f"  {ld_code}: {n}명 → 블루 {n_blue} / 라벤더 {n_green} / 하늘 {n_sky}"
            )

        self.stdout.write(self.style.SUCCESS(f"✅ {len(groups)}개 구 상대평가 완료"))
