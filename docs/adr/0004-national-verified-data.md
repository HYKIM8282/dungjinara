# ADR-0004: 국가 확인 데이터 통합 원칙

## Status

Accepted (2026-06-07)

## Context

BOOTCAMP_HY의 `brokers` 앱은 V-WORLD NED API를 통해 `RealEstateAgent`(사무소)와 `EBBrokerInfo`(자격자)의 **등록·자격 사실 스냅샷**만 보유한다. V-WORLD는 "현재 상태"만 제공하고 **과거 행정처분 이력**(업무정지·등록취소·과태료 등)은 담지 않아, `AgentRibbon` 점수 계산의 위험 감점 항목이 비어 있다.

행정처분 데이터를 추가하면 신뢰도가 올라가지만, V-WORLD 스냅샷 필드에 덮어쓰면 다음 문제가 생긴다.

1. **이력 손실** — `sttus_se_code`가 "영업중"으로 갱신되면 과거 업무정지 기록이 사라진다.
2. **출처 추적 불가** — 어느 기관·어느 문서에서 온 사실인지 보존되지 않아 명예훼손 분쟁 시 진실성 입증이 어렵다.
3. **시효 판정 불가** — 처분일·효력기간이 row로 살아 있어야 코드에서 게이트 판정이 가능하다.
4. **레이어 혼선** — `SentimentResult`(해석)와 행정처분(사실)이 한 화면에 섞이면 명예훼손 위험이 커진다.

여기에 **세 가지 법적 리스크**가 동시에 들어온다.

- **명예훼손**(형법 307조 / 정보통신망법 70조) — 형법 310조 "공공의 이익" 면책은 사실적시 명예훼손에만 직접 적용되며, 정통망법 70조는 "비방의 목적" 부재 입증이 별도로 필요하다. 두 조문의 방어선은 같지 않다.
- **공인중개사법** — 제40조 폐업 후 재처분 차단 기간은 **운영 시효 참고용**이며, 일반 공개 시효 자체의 법적 근거는 아니다. 업무정지(제39조)·등록취소(제38조)·과태료(제51조)는 각각 별도 트랙이다.
- **개인정보보호법** — 이미 공개된 정보의 처리라도 **원본 공개 범위·목적을 초과**하면 별도 근거가 필요하다(대법원 2014다235080 법리는 "공적 직업 + 공개 의도 충족"이라는 좁은 조건 위에서만 작동).

또한 `AgentRibbon`처럼 여러 신호가 한 사무소에 붙는 구조에서는 **동일인 매칭 오류 = 명예훼손 직격**이다. 등록번호(`jurirno`)·자격증번호(`crqfc_no`) — 둘 다 개인정보 — 로 매칭한다.

더 멀리 보면 HUG 보증사고·분쟁조정·판례·정비사업 인허가 같은 "외부 기관 확인 사실" 카테고리가 줄줄이 합류한다. 모두 출처 보존·시효 게이트·동일인 매칭이라는 같은 모양의 문제를 가지므로, 본 ADR은 **사실 데이터(Fact) 추상화의 초석**이 되도록 짠다(지금은 모델 1개 — 추상화는 두 번째 모델 합류 시점에 후속 ADR로).

## Decision

**국가 확인 데이터는 `brokers` 앱 내부에 별도 이력 모델로 적재하되, 출처 증빙·시효 게이트·보수적 동일인 매칭을 통과한 row만 점수에 반영한다. V-WORLD 스냅샷 필드는 절대 덮어쓰지 않는다.**

### 1) 모델 위치 — `brokers` 앱 내 신설

신뢰 도메인이 `brokers`에 모여 있으므로 같은 앱 안에 둔다. 새 앱 금지.

- `brokers.AdministrativeAction` — 사무소·자격자 행정처분 row
- `db_table = 'brokers_administrative_action'` 명시(후속 추상화 시 마이그레이션 단순화)
- `sttus_se_code` 등 V-WORLD 스냅샷 필드를 본 모델에서 재선언 금지(SSOT 유지)

자격(개인) 단위 처분 발생 가능성 때문에 대상 FK는 두 칸으로 분리한다 — 둘 다 `null=True`, `CheckConstraint`로 "둘 중 하나는 채워져 있거나 격리 큐(`pending_match=True`)"를 강제. `sentiment`의 GFK 패턴과 형태가 다른 이유: 격리 큐 운영·인덱스 성능·법적 책임 추적성을 명확히 하기 위함이며, 두 번째 사실 모델 합류 시점에 GFK 통일 여부를 재검토한다.

### 2) 출처 보존 — 명예훼손 1차 방어선

모든 row는 아래 메타가 **null 불가**다.

| 필드 | 의미 | 누락 시 |
|---|---|---|
| `source_url` | 원본 페이지 URL | 적재 거부 |
| `source_doc_no` | 결재문서/공시번호 | 적재 거부 |
| `fetched_at` | 최초 수집 시각 | `auto_now_add` 자동 |
| `last_verified_at` | 마지막 재검증 시각 | 주간 배치로 갱신 |
| `source_snapshot_path` | 원문 HTML/PDF 스냅샷 경로 | 적재 거부 |

`source_url`만으로는 사이트 개편 시 증거가 증발한다. 수집 시점 **원문 스냅샷을 함께 저장**한다(웹아카이브 URL 또는 자체 S3/로컬 경로). 화면 표시 시 "출처: 새올전자민원창구(시군구), 2026" 같은 **KOGL 1유형 가시적 라벨**을 row 옆에 부착한다 — `config/responses.py`가 아닌 `brokers/utils/citation.py`로 격리.

**원칙: 원문 링크·스냅샷·출처 라벨이 없으면 표시도 점수 반영도 하지 않는다.**

### 3) 시효 정책 — DB는 보존, 점수·표시는 게이트

법정 시효(공인중개사법 제40조 1년)는 **재처분 차단**이지 공개 차단이 아니다. 본 프로젝트는 운영 시효를 다음과 같이 구분한다.

| 처분 종류 | 점수 반영 기간 | 화면 표시 기간 | 비고 |
|---|---|---|---|
| 업무정지 | 처분일 +1년 | +1년 | 공인중개사법 제39조 |
| 자격정지 | 정지 기간 | 정지 기간 | 자격자 단위 |
| 등록취소 | 결격 3년 | 결격 3년 | 제10조 결격사유 기간 |
| 자격취소 | 영구 | 영구 | 제35조 자격 박탈 |
| 과태료 | 점수 반영 안 함 | 본인 페이지 비공개 | 행정질서벌(공익성 약함) |

- `effective_until`을 **저장 시점에 미리 계산**해 채운다(쿼리타임 계산 금지 — 인덱스 활용 위해).
- 점수 게이트는 `effective_until > today` 단일 조건 + 인덱스.
- 시효 경과분은 **점수 제외 + 비로그인 노출 차단**. 본인·관리자·내부 통계용으로만 열람.
- 행정심판·소송으로 처분이 **취소/집행정지**되면 `is_revoked=True` + `revoked_at` 기록 → 즉시 점수·표시 차단.
- DB row는 절대 삭제하지 않는다. 정정·삭제 요구는 별도 절차(아래 §7).

**원칙: 시효는 처분 종류별로 분리. DB는 보존, 점수·표시는 게이트.**

### 4) 동일인 매칭 — 출처 단위 매칭 + 격리 큐

| 단계 | 키 | 처리 |
|---|---|---|
| 사무소 처분 | `jurirno` 일치 | `RealEstateAgent`와 자동 매칭 |
| 자격자 처분 | `crqfc_no` 일치(non-empty) | `EBBrokerInfo`와 자동 매칭 |
| 매칭 실패 | 둘 다 미통과 | `pending_match=True` 격리 |

- **사무소 처분을 자격증번호로, 자격자 처분을 등록번호로 OR 폴백 매칭하는 것은 금지**(차원이 다른 식별자 — false match는 곧 명예훼손).
- `jurirno`·`crqfc_no`는 출처별 포맷(하이픈/공백/0-padding) 정규화 함수를 적용한 뒤 비교.
- `EBBrokerInfo`의 `jurirno`/`crqfc_no`에 부분 unique 인덱스(빈값 제외) 추가.
- 매칭 확정 후 정보주체가 본인확인 + 소명자료와 함께 이의 제기하면 `match_status='disputed'` → 점수·표시 차단. 일방적 주장만으로는 차단하지 않는다(시스템 무력화 방지).

**원칙: 등록번호·자격증번호 둘 다 잡히지 않으면 사람이 검수할 때까지 격리한다.**

### 5) AI 모델 분리 — 사실은 곱셈, 해석은 텍스트만

- `AdministrativeAction` row에는 AI 해석(위험도 라벨·자연어 요약)을 붙이지 않는다.
- `AgentRibbon` 점수는 **처분 종류별 고정 감점 × 시효 가중치** 곱셈으로만 반영(공식 정본은 `docs/ribbon_score_formula.md`).
- `sentiment` 앱은 **리뷰·게시글 텍스트 전용**으로 유지한다. UI 상에서도 행정처분 row와 감정점수가 한 카드에 묶여 표시되지 않도록 시각적 분리.
- 처분 row 추가/매칭확정/dispute 전환 시 Celery 시그널로 `update_agent_ribbon` 재계산(stale 방지).

### 6) 데이터 출처 우선순위 — 약관/라이선스 사전 확인

수집 파이프라인은 아래 순서로 시도하되, **각 출처의 robots.txt·이용약관·KOGL 적용 여부를 사전 확인**한 결과를 ADR 채택과 함께 별도 문서로 첨부한다. 약관 위반 시 정보통신망법 48조 리스크 + KOGL 미적용 시 상업적 재배포 불가.

1. **새올전자민원창구**(`eminwon.{시군구}.go.kr`) — 시군구별 HTML 미세 차이 존재. 발표 시연용은 **송파/강남 등 1~3개 구로 한정** 명시.
2. **land.seoul.go.kr 영업이력** — 본인 동의 공개분 식별 알고리즘 확정 후에만 사용. 식별 불가 시 수집 중단.
3. **opengov.seoul.go.kr 결재문서** — **출처 증명용으로만 사용**, 본문 저장 금지(담당 공무원·내부 검토의견 포함 가능성).
4. **open.go.kr 정보공개청구** — 1년 이상 과거/비서울 확장 시.

`reason` 원문 발췌는 **PII 마스킹 파이프라인 통과 후**에만 저장(피해자·신고인·제3자 실명/주소/연락처 제거). `jurirno`/`crqfc_no`는 화면·API 응답 노출 금지(매칭 키 내부 사용만, 표시는 마스킹).

### 7) 정정·이의 워크플로

- 어드민에 "본인 정정·삭제 요청" 폼 신설. SLA: **접수 후 48시간 내 임시 노출 중단**, 처리는 7영업일.
- 정통망법 제44조의2 임시조치(30일 블라인드) 트랙은 별도 채널.
- 개인정보보호법 35·36조 거부 사유(공익 목적 공개 데이터)는 표준 응답 + 이의신청 통로 동시 제공.
- 폐업·자격취소·사망 중개사 row는 후속 ADR에서 N년 후 식별정보 익명화 규칙을 정의한다.

### 모델 스키마 골격

```python
class AdministrativeAction(models.Model):
    # 대상 — 둘 중 하나는 채워지거나 pending_match
    agent = models.ForeignKey(RealEstateAgent, on_delete=SET_NULL,
                              null=True, blank=True,
                              related_name='administrative_actions')
    broker_person = models.ForeignKey(EBBrokerInfo, on_delete=SET_NULL,
                                      null=True, blank=True,
                                      related_name='actions_as_person')
    pending_match = models.BooleanField(default=True, db_index=True)
    match_status = models.CharField(max_length=15, default='pending',
                                    choices=MATCH_STATUS_CHOICES)

    # 처분 사실
    action_type = models.CharField(max_length=20, choices=ACTION_TYPE_CHOICES)
    action_date = models.DateField()
    effective_until = models.DateField(null=True)   # 저장 시 종류별 계산
    reason = models.TextField()                     # PII 마스킹 후 저장
    issuing_authority = models.CharField(max_length=200)
    is_revoked = models.BooleanField(default=False)
    revoked_at = models.DateField(null=True, blank=True)

    # 매칭 보조키 (비정규화 — 사무소 재적재 후에도 보존)
    jurirno_snapshot = models.CharField(max_length=50, blank=True)
    crqfc_no_snapshot = models.CharField(max_length=50, blank=True)
    ld_code_snapshot = models.CharField(max_length=10, blank=True)

    # 출처 증빙 (모두 필수)
    source_url = models.URLField()
    source_doc_no = models.CharField(max_length=100)
    source_snapshot_path = models.CharField(max_length=500)
    fetched_at = models.DateTimeField(auto_now_add=True)
    last_verified_at = models.DateTimeField(null=True, blank=True)
    parser_version = models.CharField(max_length=20)

    class Meta:
        db_table = 'brokers_administrative_action'
        constraints = [
            UniqueConstraint(fields=['source_url', 'source_doc_no'],
                             name='uniq_source_doc'),
            CheckConstraint(check=Q(agent__isnull=False)
                                  | Q(broker_person__isnull=False)
                                  | Q(pending_match=True),
                            name='target_or_pending'),
        ]
        indexes = [
            Index(fields=['agent', 'effective_until']),
            Index(fields=['broker_person', 'effective_until']),
            Index(fields=['action_date']),
            Index(fields=['jurirno_snapshot']),
            Index(fields=['ld_code_snapshot']),
        ]
```

## Consequences

### 좋은 점

- **발표 시연 가능**: 1순위(새올) 1~3개 구만 동작하면 사무소 상세 페이지에 처분 row가 뜬다. D-2026-06-17 안에 동작 화면 확보.
- **명예훼손 방어선**: `source_url`·`source_doc_no`·`source_snapshot_path`·`last_verified_at` 4종 + KOGL 출처 라벨 + PII 마스킹이 모든 row에 강제되어, 분쟁 시 진실성·공익성 입증 자료 확보.
- **이력 보존**: V-WORLD 스냅샷이 갱신돼도 과거 처분이 살아남고, 매칭 보조키 비정규화로 사무소 재적재 후에도 처분 row가 고아되지 않는다.
- **레이어 분리**: 사실(brokers)·해석(sentiment)을 모델 단위·UI 단위로 분리. `ribbon_score_formula.md`의 사실 점수(보증·자격자 비율) 항목에 깔끔히 연결.
- **삭제 요구 대응**: row 삭제 대신 `match_status='disputed'`·`is_revoked`로 점수·표시만 차단 → 정보주체 권리와 공익 보존 동시 충족.
- **확장 자리**: `broker_person` FK·매칭 보조키·시효 정책 분리 덕에 자격자 처분·HUG 보증사고·분쟁조정 등 후속 사실 모델 합류 시 같은 패턴으로 확장 가능.

### 나쁜 점 / 주의할 점

- **법적 리스크 잔존**: 게이트를 다 걸어도 시효 내 실명 표시는 분쟁 대상이 될 수 있다. 약관·소개에 "소비자 사기 예방 공익" 명시, 정통망법 70조 방어(비방 목적 부재 입증)는 별도 트랙으로 운영.
- **공익성 vs 평가 자기모순**: 점수 산정 자체가 가공·평가다. "고정 감점 곱셈은 가공 아님" 논리는 법원에서 통하지 않을 수 있다 → 약관 동의·정당한 이익 등 근거 보강 필요.
- **시효 정합성 위험**: `effective_until` 자동 계산 로직이 처분 종류별로 다르므로 `action_type` 오타 시 전체가 깨진다 → `TextChoices` 강제 + 크롤러 정규화 단계 필수.
- **출처 사이트 변경**: `source_url` 깨지면 표시가 죽는다 → `source_snapshot_path`가 대체 증거선. 스냅샷 저장 실패 시 적재 거부.
- **`pending_match` 누적**: 1인 검수자 환경에서 자동 매칭률이 낮으면 적체 폭증. 자동 confirm 임계(사무소명 100% + 도로명 100%) 보강 + 주간 처리량 모니터링.
- **개인정보 식별자 노출**: `jurirno`/`crqfc_no` 매칭 키는 저장 OK지만 화면·API 응답 노출 금지. 시리얼라이저 단계에서 명시적 제외.
- **결재문서 위험**: opengov 결재문서는 출처 증명용으로만 사용, 본문 저장 금지(부수 개인정보 수집 책임).
- **약관/라이선스 미확인 위험**: 새올·land.seoul·opengov 각각의 robots.txt·이용약관·KOGL 적용 여부 사전 확인 결과를 ADR 채택과 동시에 첨부해야 한다. 미확인 상태로 크롤링 착수 금지.
- **발표 범위 자르기 필수**: 모델 신설·매칭 함수·검수 큐 UI·sentiment 합산·재계산 배치·스냅샷 저장·정정 폼·모니터링 — 발표 D-10에 전부는 비현실적. **발표용 MVP cut**: 모델+1순위 1~3개 구 시드+사무소 상세 표시. 나머지(스냅샷 자동화·정정 워크플로·25개 구 확장·KPI 알람)는 발표 후 P1.
- **추상화 유보**: `SourcedFactMixin`·`EffectiveUntilPolicy`는 두 번째 사실 모델 합류 시점에 후속 ADR로 분리한다. 지금 미리 추출하면 단일 사용처 추상화로 [dry_guide.md](../dry_guide.md) 원칙 위반.
- **개인정보보호법 인용 정정**: 시행령 제15조의3(연 5만 명 민감/고유식별정보 등)의 추가 의무와 법 제34조(유출 통지)는 별도 트랙. 임계 근접 시 별도 ADR로 통지·책임자 체계 신설.

### 영향 받는 컴포넌트

- `brokers/models.py` — `AdministrativeAction` 신설, 매칭 보조키 비정규화
- `brokers/services.py` — `match_action_to_agent`, `apply_effective_until_policy` 신설
- `brokers/admin.py` — `pending_match` 검수 큐, 본인 정정·삭제 요청 워크플로
- `brokers/scrapers/` — 새올 1~3개 구(1순위), 약관/스냅샷/PII 마스킹 포함
- `brokers/utils/citation.py` — KOGL 출처 라벨 헬퍼
- `sentiment/services.py` `update_agent_ribbon` — 시효 게이트 통과 row만 곱셈 합산
- `docs/ribbon_score_formula.md` — 위험 감점 표에 행정처분 행 추가
- `config/responses.py` — 변경 없음(표준 응답 유지)

## 관련 문서

- [ADR-0005: 공공 데이터 우선 원칙](0005-public-data-first.md) — 본 ADR은 공공 데이터 우선 원칙을 행정처분 도메인에 구체화한 것
- [ribbon_score_formula.md](../ribbon_score_formula.md) — 사실 점수 항목에 본 ADR의 처분 신호가 연결됨 (정본, 사실30/활동70)
- [principles.md](../principles.md) — 신뢰 약속 1번(투명한 공식)·3번(조합 신호) 준수
- [dry_guide.md](../dry_guide.md) — `SourcedFactMixin` 추출을 두 번째 사실 모델 합류 시점으로 미루는 근거