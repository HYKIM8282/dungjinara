#!/usr/bin/env bash
# ============================================================
# 🎀 AgentRibbon 컬테스트 — 형이 직접 터미널에서 돌리는 e2e 시나리오
# ============================================================
# 목적:
#   실제 HTTP API + 시그널 + sentiment 분석 흐름이 동작하는지
#   curl 로 한 단계씩 검증. 각 단계마다 AgentRibbon 의 score/level 이
#   어떻게 변하는지 직접 확인.
#
# 사전 준비 (다른 터미널에서):
#   1) python manage.py runserver               # Django dev 서버
#   2) python manage.py runserver_celery 또는   # Celery worker (있으면)
#      celery -A config worker -l info
#   3) FastAPI sentiment 서버 (있으면 — 없어도 인터랙션 검증은 가능)
#
# 사용법:
#   bash scripts/ribbon_curl_test.sh setup      # 0~2단계 (로그인 + 임시 부동산 확인)
#   bash scripts/ribbon_curl_test.sh post       # 3단계 (Post 작성)
#   bash scripts/ribbon_curl_test.sh like       # 4단계 (좋아요)
#   bash scripts/ribbon_curl_test.sh bookmark   # 5단계 (북마크)
#   bash scripts/ribbon_curl_test.sh ribbon     # 현재 AgentRibbon 조회
#   bash scripts/ribbon_curl_test.sh all        # 전체 자동 실행
#   bash scripts/ribbon_curl_test.sh cleanup    # 테스트 데이터 정리
#
# 환경변수 (필요 시 미리 export):
#   BASE     기본값 http://127.0.0.1:8000
#   USERNAME 기본값 admin              ← 본인 admin 계정으로 바꿔도 됨
#   PASSWORD 기본값 (대화형 입력)        ← 보안상 인자로 안 받음
#   AGENT_ID 기본값 1771 (ribbon_demo 으로 만든 [DEMO] 컬테스트부동산)
#            ↳ 다른 부동산으로 테스트하려면 export AGENT_ID=123 식으로 미리 설정
# ============================================================

set -e

# ─── 환경변수 기본값 ───────────────────────────────────────
BASE=${BASE:-http://127.0.0.1:8000}
USERNAME=${USERNAME:-admin}
COOKIES=/tmp/ribbon_curl_test_cookies.txt
TOKEN_FILE=/tmp/ribbon_curl_test_token.txt
POST_ID_FILE=/tmp/ribbon_curl_test_post_id.txt
AGENT_ID_CACHE=/tmp/ribbon_curl_test_agent_id.txt

# ─── AGENT_ID 자동 결정 ────────────────────────────────────
# 우선순위: 1) export AGENT_ID=...    (형이 명시)
#          2) /tmp 캐시 파일           (지난번 doctor 가 찾아둔 값)
#          3) jurirno='DEMO-RIBBON-0001' 로 DB 자동 탐지
#          4) 없으면 0  (doctor 가 "ribbon_demo 먼저 실행" 안내)
resolve_agent_id() {
    if [ -n "${AGENT_ID:-}" ]; then
        return  # 형이 명시 — 그대로 사용
    fi
    if [ -f "$AGENT_ID_CACHE" ] && [ -s "$AGENT_ID_CACHE" ]; then
        AGENT_ID=$(cat "$AGENT_ID_CACHE")
        return
    fi
    # DB 자동 탐지 — ribbon_demo 의 임시 부동산 (jurirno prefix 매칭)
    AGENT_ID=$(python manage.py shell -c "
from brokers.models import RealEstateAgent
a = RealEstateAgent.objects.filter(jurirno='DEMO-RIBBON-0001').first()
print(a.id if a else 0)" 2>/dev/null | tail -1)
    [ -z "$AGENT_ID" ] && AGENT_ID=0
    if [ "$AGENT_ID" != "0" ]; then
        echo "$AGENT_ID" > "$AGENT_ID_CACHE"
    fi
}
resolve_agent_id

# ─── 색상 출력 헬퍼 ────────────────────────────────────────
RED='\033[0;31m';  GREEN='\033[0;32m'; YELLOW='\033[0;33m'
BLUE='\033[0;34m'; CYAN='\033[0;36m';  RESET='\033[0m'; BOLD='\033[1m'

banner() { echo -e "\n${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"
          echo -e "${BLUE}${BOLD}🎀 $1${RESET}"
          echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${RESET}"; }
ok()     { echo -e "${GREEN}✓ $1${RESET}"; }
warn()   { echo -e "${YELLOW}⚠ $1${RESET}"; }
err()    { echo -e "${RED}✗ $1${RESET}"; }
info()   { echo -e "${CYAN}→ $1${RESET}"; }
cmd()    { echo -e "${YELLOW}\$ $1${RESET}"; }


# ─── 사전 조건 체크 헬퍼 ──────────────────────────────────
# 토큰 파일과 Post ID 파일이 둘 다 있어야 진행 가능한 단계용.
# 없으면 명확하게 "어떤 명령을 순서대로 실행해야 하는지" 알려줌.
require_token_and_post() {
    local cmd="$1"
    local missing=0
    if [ ! -f "$TOKEN_FILE" ]; then
        err "JWT 토큰 파일 없음 ($TOKEN_FILE)"
        info "  → setup 단계 안 끝남. dev server 안 떠있거나 비번 틀렸을 수도."
        missing=1
    fi
    if [ ! -f "$POST_ID_FILE" ]; then
        err "Post ID 파일 없음 ($POST_ID_FILE)"
        info "  → Post 작성 단계 안 끝남."
        missing=1
    fi
    if [ "$missing" = "1" ]; then
        echo
        warn "올바른 실행 순서:"
        echo "    1) bash scripts/ribbon_curl_test.sh doctor    # 환경 사전 점검"
        echo "    2) bash scripts/ribbon_curl_test.sh setup     # JWT 토큰 발급"
        echo "    3) bash scripts/ribbon_curl_test.sh post      # Post 작성"
        echo "    4) bash scripts/ribbon_curl_test.sh $cmd      # ← 형이 부르고 싶은 단계"
        return 1
    fi
    return 0
}

require_post_only() {
    local cmd="$1"
    if [ ! -f "$POST_ID_FILE" ]; then
        err "Post ID 파일 없음 ($POST_ID_FILE)"
        info "  → 'post' 단계 먼저 실행 필요"
        echo
        warn "올바른 실행 순서:"
        echo "    1) bash scripts/ribbon_curl_test.sh doctor"
        echo "    2) bash scripts/ribbon_curl_test.sh setup"
        echo "    3) bash scripts/ribbon_curl_test.sh post"
        echo "    4) bash scripts/ribbon_curl_test.sh $cmd"
        return 1
    fi
    return 0
}


# ============================================================
# 0. 로그인 → JWT access token 발급
# ============================================================
step_0_login() {
    banner "Step 0: 로그인 + JWT 토큰 발급"
    if [ -z "$PASSWORD" ]; then
        read -srp "🔑 ${USERNAME} 의 비밀번호 입력: " PASSWORD
        echo
    fi
    info "POST ${BASE}/accounts/api/login/"

    local RESP
    RESP=$(curl -sS -X POST "${BASE}/accounts/api/login/" \
        -H "Content-Type: application/json" \
        -d "{\"username\":\"${USERNAME}\",\"password\":\"${PASSWORD}\"}")

    local TOKEN
    TOKEN=$(echo "$RESP" | python3 -c "import sys, json; d=json.load(sys.stdin); print(d.get('access',''))" 2>/dev/null)

    if [ -z "$TOKEN" ]; then
        err "로그인 실패. 응답:"
        echo "$RESP"
        return 1
    fi
    echo "$TOKEN" > "$TOKEN_FILE"
    ok "JWT access token 발급 완료 ($(echo $TOKEN | cut -c1-30)...)"
    info "토큰은 $TOKEN_FILE 에 저장됨 — 다음 단계가 자동 사용"
}


# ============================================================
# 1. AgentRibbon 초기 상태 조회 (Django shell)
# ============================================================
step_1_check_ribbon() {
    banner "AgentRibbon 현재 상태 — agent_id=${AGENT_ID}"
    info "Django shell 한 줄로 조회 (AgentRibbon 전용 API 없음)"
    cmd "python manage.py shell -c \"...\""

    python manage.py shell <<EOF 2>&1 | grep -v "W042\|HINT\|InteractionsConfig\|django.db.models" | tail -20
from interactions.models import AgentRibbon
from brokers.models import RealEstateAgent
from sentiment.services import (
    _calc_review_sentiment_part as r_part,
    _calc_post_sentiment_part as p_part,
    _calc_interaction_part as i_part,
)

try:
    agent = RealEstateAgent.objects.get(pk=${AGENT_ID})
except RealEstateAgent.DoesNotExist:
    print(f"❌ 부동산 #${AGENT_ID} 가 존재하지 않습니다.")
    print(f"   먼저 'python manage.py ribbon_demo' 으로 임시 부동산을 생성하세요.")
else:
    print(f"부동산: {agent.bsnm_cmpnm} (#{agent.id})")
    rp, rn = r_part(agent)
    pp = p_part(agent)
    ip = i_part(agent)
    def fmt(v): return f"{v:6.2f}" if v is not None else "  ─   "
    print(f"  ① Review sentiment : {fmt(rp)}  ({rn}건 분석)")
    print(f"  ② Post sentiment   : {fmt(pp)}")
    print(f"  ③ Interaction      : {fmt(ip)}")
    ribbon = AgentRibbon.objects.filter(agent=agent).first()
    if ribbon:
        emoji = {1:"🥇 BLUE(top)", 2:"💎 GREEN(gem)", 3:"🎀 RED(rich)", 0:"⚪ NONE"}.get(ribbon.level, "?")
        print(f"  ⭐ 최종: {ribbon.score:.1f}점 / {emoji} / key='{ribbon.ribbon_key}'")
    else:
        print(f"  ⚪ AgentRibbon 캐시 없음")
EOF
}


# ============================================================
# 2. 부동산 검색 (인증 X) — ?q= 통합 검색 동작 확인
# ============================================================
step_2_search_agent() {
    banner "Step 2: 부동산 검색 API 동작 확인"
    info "GET ${BASE}/brokers/api/agents/?q=DEMO"
    cmd "curl -sS '${BASE}/brokers/api/agents/?q=DEMO'"

    local RESP
    RESP=$(curl -sS "${BASE}/brokers/api/agents/?q=DEMO")
    local COUNT
    COUNT=$(echo "$RESP" | python3 -c "import sys, json; d=json.load(sys.stdin); print(d.get('count', 0))" 2>/dev/null)
    ok "검색 결과: ${COUNT}건"
    echo "$RESP" | python3 -m json.tool 2>/dev/null | head -20
}


# ============================================================
# 3. Post 작성 (인증 O) — related_agent 매칭 → 시그널 발화
# ============================================================
step_3_create_post() {
    banner "Step 3: Post 작성 (related_agent=${AGENT_ID} 매칭)"
    if [ ! -f "$TOKEN_FILE" ]; then err "먼저 'setup' 또는 'step_0_login' 실행 필요"; return 1; fi
    local TOKEN; TOKEN=$(cat "$TOKEN_FILE")

    info "POST ${BASE}/community/api/posts/"
    info "  body: { title, content, tab, subcategory, related_agent_id: ${AGENT_ID} }"

    local RESP
    RESP=$(curl -sS -X POST "${BASE}/community/api/posts/" \
        -H "Authorization: Bearer ${TOKEN}" \
        -H "Content-Type: application/json" \
        -d "{
            \"title\":\"[CURL테스트] 정말 좋은 부동산이에요\",
            \"content\":\"여기 사장님 친절하고 매물도 좋고 가격도 합리적이에요. 다음에도 또 올 거예요!\",
            \"tab\":\"neighborhood\",
            \"subcategory\":\"praise_broker\",
            \"related_agent_id\": ${AGENT_ID}
        }")

    local POST_ID
    POST_ID=$(echo "$RESP" | python3 -c "import sys, json; d=json.load(sys.stdin); print(d.get('data',{}).get('id') or '')" 2>/dev/null)

    if [ -z "$POST_ID" ]; then
        err "Post 작성 실패. 응답:"
        echo "$RESP" | python3 -m json.tool 2>/dev/null || echo "$RESP"
        return 1
    fi
    echo "$POST_ID" > "$POST_ID_FILE"
    ok "Post #${POST_ID} 작성 완료 (id 는 $POST_ID_FILE 에 저장)"
    warn "sentiment 분석은 Celery 비동기 — 결과 반영까지 3~5초 대기"
    sleep 5
    ok "대기 완료 — 이제 ribbon 조회해서 점수 변화 확인"
}


# ============================================================
# 4. 좋아요 (인증 O) — 시그널 자동 발화
# ============================================================
step_4_like_post() {
    banner "Step 4: Post 좋아요 → PostLike 시그널 → AgentRibbon 재계산"
    require_token_and_post "like" || return 1
    local TOKEN; TOKEN=$(cat "$TOKEN_FILE")
    local POST_ID; POST_ID=$(cat "$POST_ID_FILE")

    info "POST ${BASE}/community/api/posts/${POST_ID}/like/"
    cmd "curl -X POST ${BASE}/community/api/posts/${POST_ID}/like/"
    local RESP
    RESP=$(curl -sS -X POST "${BASE}/community/api/posts/${POST_ID}/like/" \
        -H "Authorization: Bearer ${TOKEN}")
    echo "$RESP" | python3 -m json.tool 2>/dev/null || echo "$RESP"
    ok "좋아요 토글 — community/signals.py 가 update_agent_ribbon 자동 호출"
}


# ============================================================
# 5. 북마크 (인증 O) — 시그널 자동 발화
# ============================================================
step_5_bookmark_post() {
    banner "Step 5: Post 북마크 → PostBookmark 시그널 → AgentRibbon 재계산"
    require_token_and_post "bookmark" || return 1
    local TOKEN; TOKEN=$(cat "$TOKEN_FILE")
    local POST_ID; POST_ID=$(cat "$POST_ID_FILE")

    info "POST ${BASE}/community/api/posts/${POST_ID}/bookmark/"
    cmd "curl -X POST ${BASE}/community/api/posts/${POST_ID}/bookmark/"
    local RESP
    RESP=$(curl -sS -X POST "${BASE}/community/api/posts/${POST_ID}/bookmark/" \
        -H "Authorization: Bearer ${TOKEN}")
    echo "$RESP" | python3 -m json.tool 2>/dev/null || echo "$RESP"
    ok "북마크 토글 — 시그널이 자동 호출"
}


# ============================================================
# 6. 글 상세 조회 (조회수 +1 트리거)
# ============================================================
step_6_view_post() {
    banner "Step 6: 글 상세 조회 → view_count +1 (24h 윈도우)"
    require_post_only "view" || return 1
    local POST_ID; POST_ID=$(cat "$POST_ID_FILE")
    local TOKEN=""
    if [ -f "$TOKEN_FILE" ]; then TOKEN=$(cat "$TOKEN_FILE"); fi

    info "GET ${BASE}/community/api/posts/${POST_ID}/"
    cmd "curl ${BASE}/community/api/posts/${POST_ID}/"
    local RESP
    if [ -n "$TOKEN" ]; then
        RESP=$(curl -sS "${BASE}/community/api/posts/${POST_ID}/" \
            -H "Authorization: Bearer ${TOKEN}")
    else
        RESP=$(curl -sS "${BASE}/community/api/posts/${POST_ID}/")
    fi
    local VIEW
    VIEW=$(echo "$RESP" | python3 -c "import sys, json; d=json.load(sys.stdin); print(d.get('data',{}).get('view_count',0))" 2>/dev/null)
    ok "view_count: ${VIEW}"
    warn "조회수는 시그널 없음 — 다음 좋아요/북마크 때 인터랙션 점수에 함께 반영됨"
}


# ============================================================
# 🩺 doctor — 환경 사전 진단 (시작 전 권장)
# ============================================================
# 자주 막히는 5가지 사전조건을 한눈에 보여줘 어디서 막혔는지 즉시 파악.
doctor() {
    banner "🩺 환경 진단 — 시작 전 사전조건 점검"
    local ok_count=0
    local total=5

    # 1) Django dev server 떠있는가
    info "1) Django dev server (${BASE}) 응답 확인…"
    if curl -sS -o /dev/null -w "%{http_code}" --max-time 2 "${BASE}/" 2>/dev/null | grep -qE "^(200|301|302|404)$"; then
        ok "   dev server OK"
        ok_count=$((ok_count+1))
    else
        err "   dev server 응답 없음 — 다른 터미널에서 'python manage.py runserver' 실행 필요"
    fi

    # 2) AGENT_ID 부동산 존재 확인 (없으면 ribbon_demo 의 [DEMO] 부동산 자동 재탐지)
    info "2) 테스트 대상 부동산 확인 (현재 AGENT_ID=${AGENT_ID})…"
    if [ "$AGENT_ID" = "0" ] || [ -z "$AGENT_ID" ]; then
        err "   AGENT_ID 결정 불가 — [DEMO] 임시 부동산이 없음"
        info "   해결:"
        info "     · 임시 부동산 만들기: python manage.py ribbon_demo --reset"
        info "     · 또는 형 자기 부동산 사용: export AGENT_ID=<번호>"
    else
        local AGENT_INFO
        AGENT_INFO=$(python manage.py shell -c "
from brokers.models import RealEstateAgent
a = RealEstateAgent.objects.filter(pk=${AGENT_ID}).first()
print(f'{a.bsnm_cmpnm}|{a.jurirno}' if a else 'NOT_FOUND')" 2>/dev/null | tail -1)
        if [ "$AGENT_INFO" = "NOT_FOUND" ] || [ -z "$AGENT_INFO" ]; then
            err "   부동산 #${AGENT_ID} 없음 — 이전에 cleanup 했을 가능성"
            info "   해결:"
            info "     · 임시 부동산 다시 만들기: python manage.py ribbon_demo --reset"
            info "     · 그 후 다시 doctor 실행 (스크립트가 새 ID 자동 탐지)"
            rm -f "$AGENT_ID_CACHE"   # 캐시 무효화
        else
            local AGENT_NAME="${AGENT_INFO%|*}"
            local AGENT_JURIRNO="${AGENT_INFO#*|}"
            ok "   '${AGENT_NAME}' (#${AGENT_ID}, jurirno=${AGENT_JURIRNO})"
            ok_count=$((ok_count+1))
        fi
    fi

    # 3) admin 계정 존재 확인
    info "3) '${USERNAME}' 사용자 계정 확인…"
    local USER_OK
    USER_OK=$(python manage.py shell -c "from django.contrib.auth import get_user_model; print('YES' if get_user_model().objects.filter(username='${USERNAME}').exists() else 'NO')" 2>/dev/null | tail -1)
    if [ "$USER_OK" = "YES" ]; then
        ok "   '${USERNAME}' 계정 OK"
        ok_count=$((ok_count+1))
    else
        err "   '${USERNAME}' 계정 없음 — 'python manage.py createsuperuser' 로 admin 생성 필요"
    fi

    # 4) JWT 토큰 파일 상태
    info "4) JWT 토큰 파일 (${TOKEN_FILE}) …"
    if [ -f "$TOKEN_FILE" ] && [ -s "$TOKEN_FILE" ]; then
        ok "   토큰 파일 존재 ($(wc -c < $TOKEN_FILE) bytes)"
        ok_count=$((ok_count+1))
    else
        warn "   토큰 파일 없음 — 'setup' 명령으로 발급 필요"
    fi

    # 5) Post ID 파일 상태
    info "5) Post ID 파일 (${POST_ID_FILE}) …"
    if [ -f "$POST_ID_FILE" ] && [ -s "$POST_ID_FILE" ]; then
        ok "   Post ID 파일 존재 → Post #$(cat $POST_ID_FILE)"
        ok_count=$((ok_count+1))
    else
        warn "   Post ID 파일 없음 — 'post' 명령으로 생성 필요"
    fi

    echo
    if [ "$ok_count" = "$total" ]; then
        ok "전체 ${total}/${total} 통과 — 모든 단계 실행 가능"
    else
        warn "통과 ${ok_count}/${total} — 위 ✗/⚠ 항목 해결 후 다시 doctor 실행"
    fi
}


# ============================================================
# 🔍 db-check — DB에 좋아요/북마크/조회수가 실제 들어갔는지 직접 확인
# ============================================================
# curl 응답만 보면 진짜 저장됐는지 모름. Django ORM 으로 DB 직접 조회.
db_check() {
    banner "🔍 DB 직접 조회 — 좋아요/북마크/조회수 실제 저장 여부"
    python manage.py shell <<EOF 2>&1 | grep -v "W042\|HINT\|InteractionsConfig\|django.db.models"
from brokers.models import RealEstateAgent
from community.models import Post, PostLike, PostBookmark
from interactions.models import AgentRibbon
from django.db.models import Sum

try:
    agent = RealEstateAgent.objects.get(pk=${AGENT_ID})
except RealEstateAgent.DoesNotExist:
    print(f"❌ 부동산 #${AGENT_ID} 없음")
else:
    print(f"\n🏢 부동산: {agent.bsnm_cmpnm} (#{agent.id})\n")

    posts = Post.objects.filter(related_agent=agent)
    print(f"📝 관련 글 (Post.related_agent FK): {posts.count()}건")
    for p in posts:
        print(f"   #{p.id} '{p.title[:30]}'")
        print(f"      view_count={p.view_count}  like_count={p.like_count}")
        print(f"      PostLike   row 수: {PostLike.objects.filter(post=p).count()}")
        print(f"      PostBookmark row 수: {PostBookmark.objects.filter(post=p).count()}")

    total_likes_row     = PostLike.objects.filter(post__related_agent=agent).count()
    total_bookmarks_row = PostBookmark.objects.filter(post__related_agent=agent).count()
    total_views         = posts.aggregate(s=Sum('view_count'))['s'] or 0
    total_interaction   = total_views + total_likes_row + total_bookmarks_row

    print(f"\n📊 인터랙션 합산 — 점수 공식 ③ 의 input")
    print(f"   조회수 합: {total_views}")
    print(f"   좋아요 row 합: {total_likes_row}")
    print(f"   북마크 row 합: {total_bookmarks_row}")
    print(f"   = 총합 {total_interaction} / 임계값 30 → {min(100, total_interaction/30*100):.1f}점")

    ribbon = AgentRibbon.objects.filter(agent=agent).first()
    if ribbon:
        emoji = {1:'🥇 BLUE(top)', 2:'💎 GREEN(gem)', 3:'🎀 RED(rich)', 0:'⚪ NONE'}.get(ribbon.level, '?')
        print(f"\n🎀 현재 AgentRibbon: {ribbon.score:.1f}점 → {emoji}")
    else:
        print(f"\n⚪ AgentRibbon 캐시 없음")
EOF
}


# ============================================================
# 정리 — 테스트 데이터 청소
# ============================================================
cleanup() {
    banner "정리 — 테스트 데이터·임시파일 삭제"
    info "1) ribbon_demo --cleanup 으로 임시 부동산 삭제"
    python manage.py ribbon_demo --cleanup 2>&1 | grep -v "W042\|HINT" | tail -3

    info "2) curl 테스트 임시파일 삭제"
    rm -f "$COOKIES" "$TOKEN_FILE" "$POST_ID_FILE" "$AGENT_ID_CACHE"
    ok "정리 완료"
}


# ============================================================
# 메인 분기 — 단계별 / 전체 / 도움말
# ============================================================
case "${1:-help}" in
    help|--help|-h|"")
        cat <<USAGE

🎀 AgentRibbon 컬테스트 — 사용법

  bash scripts/ribbon_curl_test.sh doctor     # 🩺 사전 진단 (가장 먼저 실행 권장)
  bash scripts/ribbon_curl_test.sh setup      # 로그인+검색+초기 ribbon
  bash scripts/ribbon_curl_test.sh post       # Post 작성 (sentiment 분석)
  bash scripts/ribbon_curl_test.sh like       # 좋아요 시그널
  bash scripts/ribbon_curl_test.sh bookmark   # 북마크 시그널
  bash scripts/ribbon_curl_test.sh view       # 글 조회수 +1
  bash scripts/ribbon_curl_test.sh ribbon     # AgentRibbon 현재 점수 조회
  bash scripts/ribbon_curl_test.sh db-check   # 🔍 DB 직접 조회 (저장 진짜 됐는지)
  bash scripts/ribbon_curl_test.sh all        # 전체 자동 실행
  bash scripts/ribbon_curl_test.sh cleanup    # 테스트 데이터 정리

변수 (export 로 미리 지정):
  BASE=${BASE}
  USERNAME=${USERNAME}
  AGENT_ID=${AGENT_ID}
  PASSWORD=… (대화형 입력)

권장 순서:
  1) bash scripts/ribbon_curl_test.sh ribbon   ← 시작 전 ribbon 상태
  2) bash scripts/ribbon_curl_test.sh setup    ← 로그인
  3) bash scripts/ribbon_curl_test.sh post     ← Post 작성 (5초 대기 포함)
  4) bash scripts/ribbon_curl_test.sh ribbon   ← Post sentiment 반영 확인
  5) bash scripts/ribbon_curl_test.sh like     ← 좋아요
  6) bash scripts/ribbon_curl_test.sh ribbon   ← Interaction 점수 변화
  7) bash scripts/ribbon_curl_test.sh bookmark ← 북마크
  8) bash scripts/ribbon_curl_test.sh ribbon   ← Interaction 점수 또 변화
  9) bash scripts/ribbon_curl_test.sh cleanup  ← 끝나면 정리
USAGE
        ;;
    setup)
        step_0_login
        step_1_check_ribbon
        step_2_search_agent
        ;;
    login)     step_0_login ;;
    ribbon)    step_1_check_ribbon ;;
    search)    step_2_search_agent ;;
    post)      step_3_create_post; step_1_check_ribbon ;;
    like)      step_4_like_post;   step_1_check_ribbon ;;
    bookmark)  step_5_bookmark_post; step_1_check_ribbon ;;
    view)      step_6_view_post;   step_1_check_ribbon ;;
    all)
        step_0_login
        step_1_check_ribbon
        step_2_search_agent
        step_3_create_post
        step_1_check_ribbon
        step_4_like_post
        step_1_check_ribbon
        step_5_bookmark_post
        step_1_check_ribbon
        step_6_view_post
        step_1_check_ribbon
        echo
        ok "전체 시나리오 완료 — cleanup 으로 정리하려면:"
        info "  bash scripts/ribbon_curl_test.sh cleanup"
        ;;
    doctor)    doctor ;;
    db-check|db) db_check ;;
    cleanup) cleanup ;;
    *) err "알 수 없는 명령: $1"; bash "$0" help ;;
esac
