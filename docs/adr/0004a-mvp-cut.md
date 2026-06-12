# ADR-0004 부속: 발표 MVP cut (D-2026-06-17)

> ⚠️ **코드 미구현, 계획 단계 (2026-06-12 기준)** — 본 ADR이 기술한 `AdministrativeAction`(행정처분) 모델·시그널·`citation.py`·broker_detail 카드는 현재 코드에 **0건**입니다. 아래 내용은 전부 "구현 예정" 계획이며, 착수 시 Status를 Accepted로 승격합니다.

## Status

Proposed / 계획 (2026-06-12) — 본문 산출물(행정처분 기능) 코드 미구현.

> ADR-0004(국가 검증 데이터 우선)의 7개 결정 중 **발표 D-10일 안에 시연 가능한 최소 단위**만 잘라낸 합의 문서. 펼치자마자 "지금 뭐 해야 해?"가 답이 나와야 한다.

---

## 1. 발표 컨텍스트

| 항목 | 값 |
|---|---|
| 발표일 (D-day) | 2026-06-17 |
| 빌드 마감 | 2026-06-16 (노트북 반납) |
| 가용 일수 | 오늘 2026-06-07 기준 **D-10** |
| 개발 인원 | 1인 (형, 포모도로 25/5 운영) |
| 환경 | 노트북 = 개발 / EC2 = 배포 (계정 HYKIM8282) |
| 기준 매트릭스 | `project_priority_matrix` MUST/SHOULD/NICE/DO-NOT-DO |

발표 첫 질문은 거의 확실히 **"왜 신뢰할 수 있냐"**. ADR-0004의 7개 결정 중 이 질문을 막아주는 축만 살리고, 나머지는 정직하게 P1로 미룬다. 발표는 EC2 라이브가 1순위, 노트북 로컬 SQLite + 스크린 녹화 mp4가 폴백.

---

## 2. MVP cut 표 — ADR-0004 7개 결정 × {MVP / P1 / P2 / 보류}

전문용어 1줄 풀이 — **MVP**(Minimum Viable Product, 최소 시연 단위) / **P1**(발표 직후 1순위) / **P2**(2순위)

| # | 결정 | 분류 | 근거 |
|---|---|---|---|
| ① 모델 위치 (`brokers.AdministrativeAction` 신설) | **MVP** | 모델 1개 신설 + makemigrations/migrate 1회. 비용 최소, 다른 결정 전부의 토대. `jurirno` 부분 unique 인덱스 자리만 잡고 NULL 허용 |
| ② 출처 보존 5종 메타 | **MVP** (null=False만) | ADR L179 명예훼손 방어선. 자동 스냅샷 파이프라인은 ADR L195가 P1로 분류 |
| ③ 시효 정책 (`effective_until` + 게이트 + `is_revoked`) | **MVP** | `update_agent_ribbon`에 if문. 이게 빠지면 "사실은 곱셈" §5가 무효 |
| ④ 동일인 매칭 (`jurirno`/`crqfc_no` + 격리 큐) | **P1** | 시드는 손 FK로 우회. 검수큐 어드민 UI는 ADR L195가 P1 |
| ⑤ AI 모델 분리 (사실은 곱셈, AI는 텍스트만) | **MVP** | "행동이 없는" 결정 — `AdministrativeAction`에 AI 필드를 **안 만드는** 것 |
| ⑥ 출처 우선순위 + 약관/robots/KOGL 사전 확인 | **MVP 일부** + **P1 일부** | 약관 PDF 1장은 ADR L194 강제 → **6/08로 당김**(아래 §4 참조) |
| ⑦ 정정·이의 워크플로 (48h SLA, 임시조치) | **P1** | 단, **MVP 절대선**으로 화면 하단 "정정 요청 → heeyoungs9210@gmail.com" 한 줄 + 슬라이드에 "운영 시 48h SLA 예정" 명시 |

추가 절대선:
- `brokers/utils/citation.py` (출처 라이선스 라벨 헬퍼) — **MVP**. ADR L54·L205 강제. **출처별 라이선스 분기**: data.seoul/공공데이터포털 → KOGL 1유형, land.seoul 스크래핑 → "출처표시 + 재배포 제한 확인 중". 일괄 KOGL 라벨링 금지.
- `docs/adr/0004-sources-tos.md` 약관 확인 PDF — **MVP**. 미작성 상태로 크롤링 push 시 ADR 자기모순.
- `post_save` 시그널 한 줄 — **MVP**. `AdministrativeAction` 저장 시 `update_agent_ribbon` 자동 호출. 없으면 "사실 변경 → 점수 변경" 라이브 시연 불가.

---

## 3. MVP 시연 시나리오 (5단계, 약 3분)

발표 데모는 **목록 → 상세 → 토글**의 변화 흐름으로 구성. 정적인 1장이 아니라 움직임을 보여준다.

1. **사무소 목록 진입 (임팩트 증폭)**
   `/brokers/` 목록에 빨강 처분 배지가 달린 사무소 2~3개가 먼저 눈에 들어옴. 그중 1개 클릭 → 상세 진입.

2. **info-grid (사실 — 위쪽)**
   상호 · 등록번호 · 대표자 · 영업연수 · 공제 시작/종료. 공제 만료 임박 배지(주황)가 이미 노출. **시드는 가명**(상호 "○○부동산", 등록번호 마지막 4자리 마스킹 `41117-2024-****`, 대표자 "김○").

3. **🚨 행정처분 row (사실 — 신규 자리)** ← MVP 하이라이트
   `broker_detail.html` L173↔L178 사이에 카드 1개:
   - **시각 스펙**: 배경 `#FFF1F0`, 좌측 두꺼운 색띠 `#D32F2F` 6px, 카드 패딩 16px, 본문 폰트 16px/줄간격 1.6 (뒷줄 청중 가독성)
   - 헤더: "🚨 업무정지 3개월 / 시효 2026-09-12까지"
   - 4줄 출처 라벨: **출처: land.seoul.go.kr / 결재문서 2025-송파-1287(합성) / 수집일 2026-06-16 / [원문 보기]**(시연 시드 row는 disabled 처리)
   - 라이선스 표기: 출처별 분기(land.seoul = "출처표시")
   - 화면 하단 작은 글씨: "정정 요청 → heeyoungs9210@gmail.com / 운영 시 48h SLA 예정"

4. **🤖 AI 종합 신뢰점수 (해석 — 아래쪽)**
   점수 카드에 **계산식 1줄 노출**: `공공50 × 0(시효 게이트 OFF) = 0 → LEVEL_NONE`. 툴팁에 "업무정지 = 게이트 OFF" 매핑 표 일부 노출. 청중 눈에 "왜 0인지"가 직접 닿게.

5. **토글 시연 (변화 보여주기)**
   어드민에서 해당 행정처분 row를 `is_revoked=True`로 토글 → 새로고침 → 점수가 LEVEL_LEAF로 즉시 복원. **"처분이 살아있는 동안만 0, 취소되면 원복"** = 무고 케이스 방어 동시 시연. 시드 5~10건 중 **1건은 `is_revoked=True` 상태로 미리 박아 대조군** 확보.

핵심 멘트 한 줄: *"공공 사실은 위에, AI 해석은 아래에. 처분이 살아있는 동안만 점수는 0."*

---

## 4. D-10 일정표 (6/07 ~ 6/16)

하루 = 포모도로 단위(25/5). 한 칸 = 한 포모도로 = 한 파일 원칙 유지. 약관 PDF와 EC2 배포 처녀항해를 앞당겨 슬랙 확보.

| 날짜 | 작업 | 산출물 | 비고 |
|---|---|---|---|
| **6/07 (오늘)** | 본 부속 합의 + ADR-0004 §2 모델 스키마 재확인 | `docs/adr/0004a-mvp-cut.md` | 형 승인 후 진입 |
| **6/08** | (오전) `AdministrativeAction` 모델 추가 (5종 메타 null=False, `effective_until`, `is_revoked`, `jurirno` 인덱스 자리) / (오후) **약관·robots·라이선스 확인 PDF 작성** | 모델 1개 + `0004-sources-tos.md` | 약관 D-2에서 D-9로 당김. 시드 짜기 전에 재배포 제한 조항 확인 필수 |
| **6/09** | `makemigrations brokers` + `migrate` + admin 미등록 유지 + `post_save` 시그널 한 줄 (시드→자동 재계산) | 마이그레이션 + signal | `/migrate` 스킬. 디버깅 슬랙 확보 |
| **6/10** | `brokers/utils/citation.py` 신설 — 출처별 라이선스 분기 함수 + 템플릿 import 자리 | utils 1개 | KOGL 1유형은 data.seoul/공공데이터포털만 |
| **6/11** | `sentiment/services.py:170` `update_agent_ribbon`에 **시효 게이트 + `is_revoked` 분기 + `effective_until is None` 처리** + 처분 종류별 감점 표 import. 정본 `ribbon_score_formula.md`에 **"처분 표 섹션 신설"**(추가, 변경 X) | services.py + formula md 표 | None = 영구 차단으로 명시. NoneType 비교 에러 방지 |
| **6/12** | (오전) **EC2 첫 배포 처녀항해** / (오후) `broker_detail.html` L173↔L178 사이에 처분 row 카드 + 점수 카드에 계산식 1줄 + 정정 메일 한 줄 | 템플릿 + EC2 라이브 1차 | 첫 배포 반나절 슬랙 확보 |
| **6/13** | `seed_admin_actions.json` 5~10건 손작성: **가명 데이터** + 종류 다양성(업무정지 1 + 과태료 1 + 자격취소 1) + **시효 미래** + `is_revoked=True` 1건(대조군). 시연 시드의 `source_snapshot_path`에 실제 PDF/HTML 1~2개 동봉 | fixtures JSON + 샘플 출처 파일 | 실명 사무소 금지. 슬라이드 캡처도 동일 가명 |
| **6/14** | `loaddata` → `recalc_ribbon_levels` → **노트북/EC2/USB 3곳 DB dump 백업** + 시그널로 자동 재계산되는지 확인 | DB row + dump 3부 | `/sync` 스킬. 적재 깨지면 즉시 복구 가능 |
| **6/15** | (오전) **발표 슬라이드 작성** — "왜 신뢰할 수 있냐" 슬라이드에 가명 데이터로 출처 4줄 캡처 / (오후) 폴백 영상(스크린 녹화 mp4) 촬영 | 슬라이드 + mp4 1개 | 슬라이드와 리허설을 분리 |
| **6/16 (빌드 마감)** | (오전) 시연 직전 `last_verified_at = now()` 일괄 갱신 + EC2 라이브 확인 / (오후) **리허설 3회 + 네트워크 차단 모의 1회** | 리허설 로그 | "원문 보기 클릭 안 함" 체크리스트 박제. 노트북 반납 직전 mp4 USB 보관 |

여유 = 0. 한 칸 밀리면 P1 후보로 즉시 이월.

---

## 5. 발표 후 후속(P1) 로드맵

발표 끝난 다음 주부터 순서대로:

1. **§7 정정·이의 폼** — 메일 → 정식 폼 + 48h SLA 큐 + 정통망법 임시조치 트랙.
2. **§4 매칭 자동화 + 격리 큐 어드민** — `jurirno` 정규화 + 부분 unique 인덱스 + `pending_match=True` 검수 큐. (MVP에서 인덱스 자리만 잡아둬 ALTER 충돌 회피)
3. **§2 스냅샷 자동 저장 파이프라인** — `source_snapshot_path`에 실제 HTML/PDF 떨어뜨리는 Celery 잡.
4. **§6 본 크롤러** — land.seoul 1순위. 시범 1~3개 구 → 송파 전수 → 25개 구 확장.
5. **brokers admin 등록** — `@admin.register(AdministrativeAction)` 폼 추가.
6. **상세 페이지 캐시 무효화 경로** — 처분 추가 시 화면이 stale로 남지 않도록 키 invalidate.

P2 (한 달 뒤): 처분 종류별 가중치 A/B / 자격취소 결격 3년 분기 / KISO 신고 딥링크 / 매칭 큐 더미 노출(P1 직후).

---

## 6. 절대 발표 전 손대지 말 것 (DO-NOT-DO)

스코프 보호용. 아래 줄에 손대는 순간 D-10이 D-3으로 줄어든다.

- ❌ **§7 정정·이의 폼 / 48h SLA 큐** — 메일 한 줄과 슬라이드 명시까지만. 폼은 P1.
- ❌ **§4 자동 매칭 함수 + 격리 큐 어드민 UI** — 발표 화면에 빈 큐를 보여주지 않는다(질문 유도 위험).
- ❌ **`source_snapshot_path` 자동 저장 파이프라인** — null=False 유지하되 시연 시드 row의 "원문 보기"는 **disabled 처리**. 더미 경로 클릭 → 404 = 신뢰성 자해.
- ❌ **`brokers/admin.py` 어드민 폼 작성** — 단, 시연 5번 토글용 최소 등록은 예외 허용(시연 끝나면 주석 처리).
- ❌ **본 크롤러 코드 push** — 약관 PDF(6/08 산출물) 첨부 전에는 절대 불가.
- ❌ **AI 모델을 `AdministrativeAction`에 붙이는 어떤 시도** — ADR §5 핵심. 위반 시 ADR 자체가 무효.
- ❌ **`ribbon_score_formula.md` 기존 공식 변경** — 공공50/소통50 비중은 **변경 금지**. "처분 감점 표 섹션 신설"은 **추가로 간주**하여 허용.
- ❌ **새로운 앱/모델 추가** — `AdministrativeAction` 1개로 끝. 마이그레이션 충돌 회피.
- ❌ **실명 사무소·실제 등록번호로 시드 작성** — 명예훼손/개인정보 직격. 가명+마스킹 강제.
- ❌ **발표 영상·슬라이드 외부 공개(유튜브/포트폴리오) 전 데이터 가명화 재검토 생략** — 빌드 마감 이후 사후 유출 경로 차단. 공개 전 fixtures·캡처 전수 재확인.

---

## [관련 문서]

- 본 ADR — `docs/adr/0004-national-verified-data.md`
- 출처 약관·robots·라이선스 확인 — `docs/adr/0004b-sources-license-check.md`
- 리본 점수 정본 — `docs/ribbon_score_formula.md`
- 통합 진입점 — `DRF/sentiment/services.py:170` `update_agent_ribbon`
- 시연 화면 — `DRF/templates/brokers/broker_detail.html` L173↔L178
- 발표 컨텍스트 — vault `프로젝트-4차-발표-스프린트.md`, `둥지날아-로드맵.md`