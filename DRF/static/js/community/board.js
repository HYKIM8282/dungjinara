/**
 * community/board.js
 * - 게시판 목록/작성/상세/수정/삭제/좋아요 (ViewSet 연동)
 * - 로그인 없이도 목록은 조회 가능. 글쓰기는 로그인 필요.
 */
(function () {
  // ─────────────────────────────────────────────────────
  // 설정값
  // ─────────────────────────────────────────────────────
  const cfgEl = document.getElementById('boardConfig');
  if (!cfgEl) return;
  const CFG = JSON.parse(cfgEl.textContent);

  const $ = (id) => document.getElementById(id);

  // ─────────────────────────────────────────────────────
  // 카테고리 매핑 — constants.py TAB_TO_SUBS + SUB_CHOICES 라벨 미러
  // ─────────────────────────────────────────────────────
  // 역할: 글쓰기 모달에서 bfTab 변경 시 bfSubcategory 옵션을 동적 갱신.
  // DRY 주의: community/constants.py 가 단일 출처지만, 클라이언트가 매번 API 호출하는
  // 것보다 정적 미러가 빠름. 다음 sprint 에서 /community/api/categories/ 로 빼기 권장.
  // 동기화: constants.py 의 TAB_CHOICES/SUB_CHOICES/TAB_TO_SUBS 변경 시 여기도 같이 수정.
  // ─────────────────────────────────────────────────────
  const TAB_TO_SUBS = {
    commune: [
      ['always_searching', '늘 구하는 집'],
      ['viewing_review', '집 보러 다닌 후기'],
      ['contract_moving_story', '계약 ~ 이사 경험담'],
    ],
    neighborhood: [
      ['praise_broker', '칭찬하고 싶은 부동산'],
      ['town_pros_cons', '우리 동네 자랑·단점'],
      ['town_news', '동네 새로운 소식'],
      ['redev_channel', '재건축·재개발 소통방'],
    ],
    gov_news: [
      ['policy_announce', '정책 발표·해석'],
      ['tax_loan_subscription', '세금·대출·청약'],
      ['policy_news', '정책뉴스'],
    ],
    is_this_normal: [
      ['owner_normal', '집주인이 이래도 되나요?'],
      ['broker_normal', '부동산이 이래도 되나요?'],
      ['damage_share', '피해 사례 공유'],
    ],
    check_with_me: [
      ['contract_review', '계약 전 검토 요청'],
      ['contract_follow_up', '계약 후속: 갱신·보증금·중도해지'],
    ],
  };

  // ─────────────────────────────────────────────────────
  // 상태
  // ─────────────────────────────────────────────────────
  // 필터 우선순위: virtualTab (hot/recent) > (tab + subcategory)
  // - virtualTab 이 'hot'/'recent' 이면 /api/posts/{virtualTab}/ 호출, tab/subcategory 무시
  // - 빈값이면 일반 list 호출 + ?tab=&subcategory= 파라미터
  // ─────────────────────────────────────────────────────
  const state = {
    page: 1,
    pageSize: 10,
    total: 0,
    tab: '',                   // 메인 5탭 (commune/neighborhood/gov_news/is_this_normal/check_with_me) — 빈값=전체
    subcategory: '',           // 15서브 (현재 화면엔 없음 — payload 전용)
    virtualTab: '',            // 'hot' | 'recent' | '' (가상탭, 글 작성 X)
    items: [],
    mode: 'create',   // 'create' | 'edit'
    editId: null,
    currentDetail: null,
    replyToId: null,          // 답글 작성 중인 부모 댓글 id (null=일반 댓글)
    pendingFiles: [],          // 작성/수정 모달에서 등록 대기 중인 이미지 파일들 (누적)
    pendingObjectUrls: [],     // 미리보기용 ObjectURL — 모달 닫을 때 일괄 revoke
    existingImages: [],        // 수정 모달에서 보여줄 기존 첨부 ({id, image_url, caption}[])
    lightboxImages: [],        // 라이트박스에 표시할 사진 배열
    lightboxIndex: 0,          // 현재 라이트박스 인덱스
    selectedExistingIds: new Set(),  // 다중 선택: 기존 사진 i
    pendingCommentFiles: [],         // 💬 댓글에 첨부할 사진 (등록 시 업로드)d
    selectedNewIdxs: new Set(),      // 다중 선택: 새 파일 인덱스
    // 🏢 글에 매칭할 brokers 부동산 — 모달에서 검색·선택 시 채워짐, 폼 제출 시 함께 전송
    //   - selectedAgentId: brokers.RealEstateAgent.id (없으면 null)
    //   - selectedAgentLabel: 표시용 "상호: X · 대표: Y · 지역: Z"
    selectedAgentId: null,
    selectedAgentLabel: '',
  };

  // ─────────────────────────────────────────────────────
  // bfTab 변경 → bfSubcategory 옵션 자동 갱신
  // ─────────────────────────────────────────────────────
  // 역할: 글쓰기 모달에서 사용자가 탭 바꿀 때 그 탭의 서브만 노출.
  // 효과: serializer 의 TAB_TO_SUBS 정합성 검증을 피할 수 있게 클라이언트에서 가이드.
  // 정합성 강제는 backend (이중 안전망).
  // ─────────────────────────────────────────────────────
  function fillSubcategoryOptions(tab, selectedValue) {
    const select = $('bfSubcategory');
    if (!select) return;
    select.innerHTML = '';
    (TAB_TO_SUBS[tab] || []).forEach(([value, label]) => {
      const opt = document.createElement('option');
      opt.value = value;
      opt.textContent = label;
      if (selectedValue && selectedValue === value) opt.selected = true;
      select.appendChild(opt);
    });
    toggleDamageFields();   // 서브 옵션 갱신 후 피해유형 칸 표시 여부 재평가
  }

  // ⚠️ 피해유형 칸(bfDamageWrap)은 서브=피해사례공유(damage_share)일 때만 노출
  function toggleDamageFields() {
    const sub  = $('bfSubcategory');
    const wrap = $('bfDamageWrap');
    if (wrap) wrap.hidden = !(sub && sub.value === 'damage_share');
    // 🏆 칭찬 부동산(praise_broker) 칸도 같이 토글
    const praiseWrap = $('bfPraiseWrap');
    if (praiseWrap) praiseWrap.hidden = !(sub && sub.value === 'praise_broker');
    // ❓ 집주인/부동산 이래도(owner_normal/broker_normal) 문제유형 토글
    const ownerWrap = $('bfOwnerWrap');
    if (ownerWrap) ownerWrap.hidden = !(sub && sub.value === 'owner_normal');
    const brokerWrap = $('bfBrokerWrap');
    if (brokerWrap) brokerWrap.hidden = !(sub && sub.value === 'broker_normal');
    // 🔍 늘 구하는 집(always_searching) 매물조건 토글
    const searchWrap = $('bfSearchWrap');
    if (searchWrap) searchWrap.hidden = !(sub && sub.value === 'always_searching');
    // 📍 동네자랑 / 🏠 집보기후기 토글
    const townWrap = $('bfTownWrap');
    if (townWrap) townWrap.hidden = !(sub && sub.value === 'town_pros_cons');
    const viewingWrap = $('bfViewingWrap');
    if (viewingWrap) viewingWrap.hidden = !(sub && sub.value === 'viewing_review');
    // 📋 계약 전 검토 요청(contract_review) 토글
    const contractWrap = $('bfContractWrap');
    if (contractWrap) contractWrap.hidden = !(sub && sub.value === 'contract_review');
    // 📢 정책 발표·해석(policy_announce) 토글
    const policyWrap = $('bfPolicyWrap');
    if (policyWrap) policyWrap.hidden = !(sub && sub.value === 'policy_announce');
    // 🏗️ 재건축·재개발 소통방(redev_channel) 토글
    const redevWrap = $('bfRedevWrap');
    if (redevWrap) redevWrap.hidden = !(sub && sub.value === 'redev_channel');
  }

  // ─────────────────────────────────────────────────────
  // 서브탭 동적 렌더링 — 메인탭 클릭 시 그 탭의 서브 목록을 #boardSubTabs 에 그림
  // ─────────────────────────────────────────────────────
  // 역할: 5탭 → 15서브 게시판 진입점. '전체' 탭이면 서브탭 숨김.
  // 첫 버튼은 항상 "(탭 이름) 전체" — 서브 필터 해제용.
  // ─────────────────────────────────────────────────────
  function renderSubTabs(tab) {
    const wrap = $('boardSubTabs');
    if (!wrap) return;
    const subs = TAB_TO_SUBS[tab] || [];
    if (!tab || subs.length === 0) {
      wrap.hidden = true;
      wrap.innerHTML = '';
      return;
    }
    // 첫 버튼: 탭 전체 (서브 해제)
    let html = `<button type="button" class="board-tab board-tab--sub is-active" data-sub="" role="tab" aria-selected="true" style="--enter-delay:0ms">전체</button>`;
    subs.forEach(([value, label], idx) => {
      // 각 서브탭에 지연 — 좌→우 순차 등장 효과 (CSS animation 으로 즉시 fade-up)
      const delay = (idx + 1) * 40;
      html += `<button type="button" class="board-tab board-tab--sub" data-sub="${value}" role="tab" aria-selected="false" data-tip="${label} 게시판" style="--enter-delay:${delay}ms">${label}</button>`;
    });
    wrap.innerHTML = html;
    wrap.hidden = false;
    // CSS 키프레임 재시작을 위해 강제 reflow
    wrap.querySelectorAll('.board-tab--sub').forEach((el) => {
      el.classList.remove('is-entering');
      void el.offsetWidth;
      el.classList.add('is-entering');
    });
  }

  // ─────────────────────────────────────────────────────
  // 유틸
  // ─────────────────────────────────────────────────────
  function getCsrf() {
    const m = document.cookie.match(/csrftoken=([^;]+)/);
    return (m && m[1]) || CFG.csrfToken || '';
  }

  async function api(url, opts = {}) {
    // 1차: Django 세션 인증 우선 사용 (로그인 폼 흐름)
    //   - 만료된 JWT 가 localStorage 에 남아 있으면 401 을 유발하므로
    //     세션 쿠키 + CSRF 만으로 먼저 시도한다.
    const baseHeaders = {
      'Content-Type': 'application/json',
      'X-CSRFToken': getCsrf(),
      ...(opts.headers || {}),
    };

    let res = await fetch(url, {
      credentials: 'same-origin',
      ...opts,
      headers: baseHeaders,
    });

    // 세션 인증이 실패했을 때만 JWT 로 폴백 (있을 경우)
    if (res.status === 401) {
      const access = localStorage.getItem('access_token');
      if (access) {
        res = await fetch(url, {
          credentials: 'same-origin',
          ...opts,
          headers: { ...baseHeaders, Authorization: 'Bearer ' + access },
        });
        // JWT 도 만료/무효라면 정리
        if (res.status === 401) {
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
        }
      }
    }

    let data = null;
    try { data = await res.json(); } catch (_) { }
    return { ok: res.ok, status: res.status, data };
  }

  // multipart 업로드 전용 — Content-Type 헤더는 브라우저가 boundary 포함해 자동 설정 (수동 설정 금지)
  async function apiUpload(url, formData) {
    const baseHeaders = { 'X-CSRFToken': getCsrf() };
    let res = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      body: formData,
      headers: baseHeaders,
    });
    if (res.status === 401) {
      const access = localStorage.getItem('access_token');
      if (access) {
        res = await fetch(url, {
          method: 'POST',
          credentials: 'same-origin',
          body: formData,
          headers: { ...baseHeaders, Authorization: 'Bearer ' + access },
        });
      }
    }
    let data = null;
    try { data = await res.json(); } catch (_) { }
    return { ok: res.ok, status: res.status, data };
  }

  function fmtDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso);
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return `${d.getFullYear()}-${mm}-${dd}`;
  }

  function escapeHtml(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  // ─────────────────────────────────────────────────────
  // 첨부 이미지 — 누적 선택 + 미리보기 + 제거
  // (파일 input은 매번 value 비워서 같은 파일도 다시 추가 가능하게)
  // ─────────────────────────────────────────────────────
  function revokePendingObjectUrls() {
    state.pendingObjectUrls.forEach((url) => URL.revokeObjectURL(url));
    state.pendingObjectUrls = [];
  }

  function clearPendingFiles() {
    revokePendingObjectUrls();
    state.pendingFiles = [];
    state.existingImages = [];
    state.selectedExistingIds = new Set();
    state.selectedNewIdxs = new Set();
    const preview = $('bfImagePreview');
    if (preview) preview.innerHTML = '';
    updateSelectionBar();
  }

  function renderImagePreview() {
    const preview = $('bfImagePreview');
    if (!preview) return;
    revokePendingObjectUrls();
    preview.innerHTML = '';

    // 1) 기존 사진 — 클릭 또는 드래그로 선택, 일괄 삭제는 액션바
    state.existingImages.forEach((img) => {
      const wrap = document.createElement('div');
      wrap.className = 'bf-preview-item bf-preview-item--existing';
      wrap.dataset.existingId = img.id;
      if (state.selectedExistingIds.has(String(img.id))) wrap.classList.add('is-selected');
      wrap.innerHTML = `
        <img src="${escapeHtml(img.image_url)}" alt="${escapeHtml(img.caption || '')}">
        <div class="bf-preview-check" aria-hidden="true"></div>
      `;
      preview.appendChild(wrap);
    });

    // 2) 새로 첨부할 파일
    state.pendingFiles.forEach((file, idx) => {
      const url = URL.createObjectURL(file);
      state.pendingObjectUrls.push(url);
      const wrap = document.createElement('div');
      wrap.className = 'bf-preview-item bf-preview-item--new';
      wrap.dataset.newIdx = idx;
      if (state.selectedNewIdxs.has(idx)) wrap.classList.add('is-selected');
      wrap.innerHTML = `
        <img src="${url}" alt="${escapeHtml(file.name)}">
        <div class="bf-preview-check" aria-hidden="true"></div>
      `;
      preview.appendChild(wrap);
    });

    updateSelectionBar();
  }

  function updateSelectionBar() {
    const bar = $('bfImagePreviewBar');
    const cnt = $('bfImagePreviewCount');
    if (!bar) return;
    const total = state.selectedExistingIds.size + state.selectedNewIdxs.size;
    if (total === 0) {
      bar.hidden = true;
    } else {
      bar.hidden = false;
      if (cnt) cnt.textContent = `선택 ${total}장`;
    }
  }

  function toggleItemSelection(item) {
    const isSelected = item.classList.toggle('is-selected');
    if (item.dataset.existingId !== undefined) {
      const id = String(item.dataset.existingId);
      if (isSelected) state.selectedExistingIds.add(id);
      else state.selectedExistingIds.delete(id);
    } else if (item.dataset.newIdx !== undefined) {
      const idx = Number(item.dataset.newIdx);
      if (isSelected) state.selectedNewIdxs.add(idx);
      else state.selectedNewIdxs.delete(idx);
    }
    updateSelectionBar();
  }

  async function deleteSelectedImages() {
    const existingIds = Array.from(state.selectedExistingIds);
    const newIdxs = Array.from(state.selectedNewIdxs);
    const total = existingIds.length + newIdxs.length;
    if (total === 0) return;

    const msg = existingIds.length > 0
      ? `선택한 ${total}장(이미 저장된 ${existingIds.length}장 포함)을 정말 삭제할까요?`
      : `선택한 ${total}장을 삭제할까요?`;
    if (!confirm(msg)) return;

    // 새 파일 — 클라이언트 상태에서만 제거 (큰 인덱스부터 splice)
    newIdxs.sort((a, b) => b - a).forEach((i) => state.pendingFiles.splice(i, 1));

    // 기존 — DELETE API 차례 호출
    const failed = [];
    for (const id of existingIds) {
      if (!state.editId) break;
      const url = CFG.listUrl + state.editId + '/images/' + id + '/';
      const { ok, data } = await api(url, { method: 'DELETE' });
      if (ok && data && data.success) {
        state.existingImages = state.existingImages.filter((x) => String(x.id) !== String(id));
      } else {
        failed.push(id);
      }
    }

    state.selectedExistingIds = new Set();
    state.selectedNewIdxs = new Set();
    renderImagePreview();
    if (failed.length > 0) alert(`${failed.length}장 삭제 실패 (나머지는 정상 삭제)`);
  }

  function onImageInputChange(event) {
    const picked = Array.from(event.target.files || []);
    if (picked.length === 0) return;
    state.pendingFiles = state.pendingFiles.concat(picked);
    event.target.value = '';
    renderImagePreview();
  }

  // ─────────────────────────────────────────────────────
  // 목록 렌더링 (빈 행은 7행까지 채움 — 이미지 형식)
  // ─────────────────────────────────────────────────────
  function render() {
    const tbody = $('boardTbody');
    tbody.innerHTML = '';

    const rows = state.items.slice(0, state.pageSize);
    const startNo = state.total - (state.page - 1) * state.pageSize;

    rows.forEach((p, i) => {
      const tr = document.createElement('tr');
      tr.className = 'board-row board-row--data';
      tr.dataset.id = p.id;
      // 게시판 리본 표시 보류 (2026-05-27) — DB/API 는 그대로, 화면만 끔.
      // 정책: 리본의 진짜 목표는 broker 리스트 + 카카오맵 마커. 게시판 표시는 보류.
      // 복구: 아래 빈 문자열을 git log eefed71 의 렌더 코드로 되돌리면 즉시 다시 보임.
      const ribbonsHtml = '';

      // NEW 뱃지: 작성 24h 이내면 빨간 알약. backend serializers.get_is_new() 가 판정.
      const newBadge = p.is_new ? '<span class="board-badge board-badge--new">NEW</span>' : '';
      // 카테고리 배지: 서브 라벨(subcategory_display)을 제목 앞에 — 둥지날아 게시판 디자인(.dc.html)
      const catBadge = p.subcategory_display
        ? `<span class="board-rowcat">${escapeHtml(p.subcategory_display)}</span>`
        : '';
      // 북마크 버튼: 활성(is-on)이면 진한 색. data-bookmark-id 로 위임 핸들러가 식별.
      tr.innerHTML = `
        <td class="col-no">${startNo - i}</td>
        <td class="col-title">${ribbonsHtml}${catBadge}${escapeHtml(p.title)}${newBadge}</td>
        <td class="col-author">${escapeHtml(p.author_name)}</td>
        <td class="col-date">${fmtDate(p.created_at)}</td>
        <td class="col-view">${p.view_count}</td>
        <td class="col-like">${p.like_count}</td>
        <td class="col-comment">💬 ${p.comment_count}</td>
        <td class="col-bookmark">
          <button type="button" class="board-bookmark-btn ${p.is_bookmarked ? 'is-on' : ''}"
                  data-bookmark-id="${p.id}"
                  title="${p.is_bookmarked ? '북마크 해제' : '북마크 추가'}">🔖</button>
        </td>
      `;
      tr.addEventListener('click', () => openDetail(p.id));
      tbody.appendChild(tr);
    });

    // 7행까지 빈 행 채우기 (col 8개로 보정 — No/제목/작성자/작성일/조회수/좋아요/댓글/북마크)
    const pad = Math.max(0, 7 - rows.length);
    for (let i = 0; i < pad; i++) {
      const tr = document.createElement('tr');
      tr.className = 'board-row board-row--empty';
      tr.innerHTML = `<td>&nbsp;</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td>`;
      tbody.appendChild(tr);
    }

    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    $('boardPageInfo').textContent = `${state.page} / ${totalPages}`;
    $('boardPrev').disabled = state.page <= 1;
    $('boardNext').disabled = state.page >= totalPages;
  }

  // ─────────────────────────────────────────────────────
  // 목록 가져오기
  // ─────────────────────────────────────────────────────
  async function loadList() {
    // URL 분기:
    //   - virtualTab === 'hot' / 'recent' → /api/posts/{virtualTab}/ (action endpoint)
    //   - 빈값 → /api/posts/ + ?tab=&subcategory=
    let url;
    if (state.virtualTab === 'hot' || state.virtualTab === 'recent') {
      url = new URL(CFG.listUrl + state.virtualTab + '/', window.location.origin);
    } else {
      url = new URL(CFG.listUrl, window.location.origin);
      if (state.tab) url.searchParams.set('tab', state.tab);
      if (state.subcategory) url.searchParams.set('subcategory', state.subcategory);
    }
    url.searchParams.set('page', state.page);

    const { ok, data } = await api(url.toString());
    if (!ok || !data || !data.success) {
      $('boardTbody').innerHTML =
        `<tr class="board-row board-row--empty"><td colspan="8">불러오기 실패</td></tr>`;
      return;
    }
    state.items = data.data || [];
    state.total = (data.meta && data.meta.total) || 0;
    state.pageSize = (data.meta && data.meta.page_size) || 10;
    render();
  }

  // ─────────────────────────────────────────────────────
  // 모달
  // ─────────────────────────────────────────────────────
  function openModal({ mode, post }) {
    state.mode = mode;
    state.editId = post ? post.id : null;

    const isForm = mode === 'create' || mode === 'edit';
    const isDetail = mode === 'detail';

    $('boardForm').style.display = isForm ? 'block' : 'none';
    $('boardDetail').style.display = isDetail ? 'block' : 'none';
    $('boardModalTitle').textContent =
      mode === 'create' ? '새 글 작성' :
        mode === 'edit' ? '글 수정' : '글 상세보기';

    if (isForm) {
      $('bfTitle').value = post ? post.title : '';
      // 새 분류 — tab 먼저 세팅 후 그 탭의 서브 옵션 채우기, 마지막에 서브 선택
      const initTab = post ? (post.tab || 'commune') : 'commune';
      const initSub = post ? (post.subcategory || '') : '';
      $('bfTab').value = initTab;
      fillSubcategoryOptions(initTab, initSub);
      $('bfNickname').value = post ? (post.nickname || '') : '';
      $('bfContent').value = post ? post.content : '';
      $('bfFeedback').textContent = '';
      // 파일 input 및 누적 미리보기 초기화 (이전 선택 잔존 방지)
      if ($('bfImages')) $('bfImages').value = '';
      clearPendingFiles();
      // 수정 모달이면 기존 첨부 사진을 미리보기에 함께 표시
      if (mode === 'edit' && post && Array.isArray(post.images) && post.images.length > 0) {
        state.existingImages = post.images.slice();
        renderImagePreview();
      }
      // 🏢 부동산 선택 초기화 — 새 모달이면 깨끗하게, 수정이면 기존 매칭 복원
      resetBrokerPick();
      if (mode === 'edit' && post && post.related_agent_id) {
        applyBrokerSelection({
          id: post.related_agent_id,
          bsnm_cmpnm: post.related_agent_name || '',
          brkr_nm: post.related_agent_rep || '',
          ld_code_nm: post.related_agent_region || '',
        });
      }
    }

    $('boardModal').classList.add('is-open');
  }

  function closeModal() {
    $('boardModal').classList.remove('is-open');
    state.editId = null;
    state.currentDetail = null;
    clearPendingFiles();             // 미리보기 ObjectURL 누수 방지 + 다음 모달 깨끗하게
  }

  // ─────────────────────────────────────────────────────
  // 글쓰기 버튼
  // ─────────────────────────────────────────────────────
  $('boardWriteBtn').addEventListener('click', () => {
    if (!CFG.isAuthenticated) {
      alert('글쓰기는 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    openModal({ mode: 'create' });
  });

  // 서브 드롭다운 직접 변경 시에도 피해유형 칸 토글 (같은 탭 안에서 서브만 바꿀 때)
  $('bfSubcategory').addEventListener('change', toggleDamageFields);

  // ─────────────────────────────────────────────────────
  // 등록 / 수정 제출
  // ─────────────────────────────────────────────────────
  $('bfSubmit').addEventListener('click', async () => {
    const payload = {
      title: $('bfTitle').value.trim(),
      // 새 분류 — backend 가 read_only category 는 무시함. tab/subcategory 가 정답.
      tab: $('bfTab').value,
      subcategory: $('bfSubcategory').value,
      nickname: $('bfNickname').value.trim(),
      content: $('bfContent').value.trim(),
      // 🏢 선택한 부동산 ID (없으면 null — backend 에서 nullable FK 로 처리)
      related_agent_id: state.selectedAgentId,
    };
    // ⚠️ 피해사례공유(damage_share)면 피해유형(체크박스)·발생시기를 extra_fields 로 수집
    if (payload.subcategory === 'damage_share') {
      const types = Array.from(
        document.querySelectorAll('#bfDamageTypes input:checked')
      ).map(c => c.value);
      payload.extra_fields = {
        '피해유형': types,
        '발생시기': $('bfDamageWhen').value.trim(),
      };
    }
    // 🏆 칭찬 부동산(praise_broker)이면 중개사명·좋았던점을 extra_fields 로 수집
    if (payload.subcategory === 'praise_broker') {
      const points = Array.from(
        document.querySelectorAll('#bfPraisePoints input:checked')
      ).map(c => c.value);
      payload.extra_fields = {
        '중개사명': $('bfPraiseAgent').value.trim(),
        '좋았던점': points,
      };
    }
    // ❓ 집주인/부동산 이래도면 문제유형(체크박스)을 extra_fields 로 수집
    if (payload.subcategory === 'owner_normal' || payload.subcategory === 'broker_normal') {
      const typesSel = payload.subcategory === 'owner_normal' ? '#bfOwnerTypes' : '#bfBrokerTypes';
      const problems = Array.from(
        document.querySelectorAll(typesSel + ' input:checked')
      ).map(c => c.value);
      payload.extra_fields = { '문제유형': problems };
    }
    // 🔍 늘 구하는 집이면 집유형·가구형태·희망지역을 extra_fields 로 수집
    if (payload.subcategory === 'always_searching') {
      payload.extra_fields = {
        '집유형':   $('bfSearchHomeType').value,
        '가구형태': $('bfSearchLifestage').value,
        '희망지역': $('bfSearchRegion').value.trim(),
      };
    }
    // 📍 동네 자랑·단점이면 동네명·동네특징 수집
    if (payload.subcategory === 'town_pros_cons') {
      const feats = Array.from(
        document.querySelectorAll('#bfTownFeatures input:checked')
      ).map(c => c.value);
      payload.extra_fields = { '동네명': $('bfTownName').value.trim(), '동네특징': feats };
    }
    // 🏠 집 보러 다닌 후기면 동네·집유형·후기포인트 수집
    if (payload.subcategory === 'viewing_review') {
      const pts = Array.from(
        document.querySelectorAll('#bfViewingPoints input:checked')
      ).map(c => c.value);
      payload.extra_fields = {
        '동네': $('bfViewingTown').value.trim(),
        '집유형': $('bfViewingHomeType').value,
        '후기포인트': pts,
      };
    }
    // 📋 계약 전 검토 요청이면 계약유형·체크포인트 수집 (필수 — serializer가 빈 값 차단)
    if (payload.subcategory === 'contract_review') {
      const points = Array.from(
        document.querySelectorAll('#bfContractPoints input:checked')
      ).map(c => c.value);
      payload.extra_fields = {
        '계약유형':   $('bfContractType').value,
        '체크포인트': points,
      };
    }
    // 📢 정책 발표·해석이면 정책명 수집
    if (payload.subcategory === 'policy_announce') {
      payload.extra_fields = { '정책명': $('bfPolicyName').value.trim() };
    }
    // 🏗️ 재건축·재개발 소통방이면 구역명·진행상황 수집
    if (payload.subcategory === 'redev_channel') {
      payload.extra_fields = {
        '구역명':   $('bfRedevZone').value.trim(),
        '진행상황': $('bfRedevStage').value,
      };
    }

    if (!payload.title) { $('bfFeedback').textContent = '제목을 입력하세요.'; alert('⚠️ 제목을 입력하세요.'); return; }
    if (!payload.content) { $('bfFeedback').textContent = '내용을 입력하세요.'; alert('⚠️ 내용을 입력하세요.'); return; }

    let url, method;
    if (state.mode === 'edit' && state.editId) {
      url = CFG.listUrl + state.editId + '/';
      method = 'PATCH';
    } else {
      url = CFG.listUrl;
      method = 'POST';
    }

    const { ok, status, data } = await api(url, { method, body: JSON.stringify(payload) });

    if (status === 401) {
      $('bfFeedback').textContent = '로그인이 만료됐어요. 다시 로그인합니다…';
      setTimeout(() => { window.location.href = CFG.loginUrl; }, 800);
      return;
    }
    if (!ok || !data || !data.success) {
      const msg = (data && data.error && data.error.message) || '저장 실패';
      $('bfFeedback').textContent = msg;
      // 🔔 저장 실패 사유를 팝업으로도 — 작은 피드백 텍스트는 놓치기 쉬워서 (가독성)
      alert('⚠️ 등록에 실패했어요\n\n' + msg);
      return;
    }

    // 글 저장 성공 후 누적된 첨부 이미지가 있으면 차례로 업로드
    const savedPost = data.data;
    if (savedPost && state.pendingFiles.length > 0) {
      const total = state.pendingFiles.length;
      $('bfFeedback').textContent = `이미지 업로드 중… (0/${total})`;
      let done = 0;
      for (const file of state.pendingFiles) {
        const fd = new FormData();
        fd.append('image', file);
        const up = await apiUpload(CFG.listUrl + savedPost.id + '/upload_image/', fd);
        done += 1;
        $('bfFeedback').textContent = `이미지 업로드 중… (${done}/${total})`;
        if (!up.ok || !up.data || !up.data.success) {
          $('bfFeedback').textContent = (up.data && up.data.error && up.data.error.message) || '이미지 업로드 일부 실패';
          // 부분 실패해도 글은 이미 저장됨 — 계속 진행
        }
      }
    }

    closeModal();
    state.page = 1;
    await loadList();
  });

  // ─────────────────────────────────────────────────────
  // 상세
  // ─────────────────────────────────────────────────────
  async function openDetail(id) {
    const { ok, data } = await api(CFG.listUrl + id + '/');
    if (!ok || !data || !data.success) return alert('글을 불러올 수 없습니다.');
    const p = data.data;
    state.currentDetail = p;

    // 새 분류 표시: "🏡 소통소통 · 집 보러 다닌 후기" 형식. 빈 값은 점 표시도 생략.
    $('bdCategory').textContent = [p.tab_display, p.subcategory_display]
      .filter(Boolean).join(' · ') || (p.category_display || '');
    $('bdAuthor').textContent = p.author_name;
    $('bdDate').textContent = fmtDate(p.created_at);
    $('bdView').textContent = p.view_count;
    $('bdLike').textContent = p.like_count;
    $('bdTitle').textContent = p.title;
    $('bdContent').textContent = p.content;

    // 🏢 관련 부동산 배지 — 글에 매칭된 부동산이 있으면 제목 옆에 표시
    //   응답 필드: related_agent_id / related_agent_name / related_agent_rep / related_agent_region
    //   (community/serializers.py PostSerializer 의 read-only SerializerMethodField)
    const bdBroker = $('bdBroker');
    if (bdBroker) {
      if (p.related_agent_id) {
        $('bdBrokerName').textContent = p.related_agent_name || '—';
        $('bdBrokerRep').textContent = p.related_agent_rep || '—';
        $('bdBrokerRegion').textContent = p.related_agent_region || '—';
        bdBroker.hidden = false;
      } else {
        bdBroker.hidden = true;
      }
    }

    const isMine = CFG.isAuthenticated && (p.author_name === CFG.currentUser || (p.nickname === '' && p.author && CFG.currentUser));
    $('bdEditBtn').style.display = isMine ? 'inline-block' : 'none';
    $('bdDeleteBtn').style.display = isMine ? 'inline-block' : 'none';

    // 상세 모달 북마크 버튼 — 현재 상태 반영 (is-on 클래스 + 라벨)
    const bdBookmarkBtn = $('bdBookmarkBtn');
    if (bdBookmarkBtn) {
      bdBookmarkBtn.classList.toggle('is-on', !!p.is_bookmarked);
      bdBookmarkBtn.textContent = p.is_bookmarked ? '🔖 북마크됨' : '🔖 북마크';
    }

    // ✋ '나도 겪었어요' 버튼 — 카운트 + 내가 눌렀는지(is-on) 반영
    $('bdMetoo').textContent = p.metoo_count;
    const bdMetooBtn = $('bdMetooBtn');
    if (bdMetooBtn) {
      bdMetooBtn.classList.toggle('is-on', !!p.is_metoo);
    }

    renderImages(p);

    // 💬 댓글 — 로그인 여부에 따라 작성폼/안내 토글 + 목록 로드
    const cForm = $('bdCommentForm');
    const cLogin = $('bdCommentLogin');
    if (cForm) cForm.hidden = !CFG.isAuthenticated;   // 비로그인은 폼 숨김
    if (cLogin) cLogin.hidden = CFG.isAuthenticated;   // 비로그인만 안내 노출
    const cInput = $('bdCommentInput');
    if (cInput) cInput.value = '';
    const cLoginLink = $('bdCommentLoginLink');
    if (cLoginLink) cLoginLink.href = CFG.loginUrl;
    loadComments(p.id);

    openModal({ mode: 'detail', post: p });
  }

  // 상세 보기 갤러리 — 사진 표시 + 클릭 시 라이트박스 확대 (삭제는 수정 모달에서)
  function renderImages(post) {
    const gallery = $('bdImages');
    if (!gallery) return;
    gallery.innerHTML = '';
    const imgs = (post && post.images) || [];
    if (imgs.length === 0) return;

    imgs.forEach((img, idx) => {
      const item = document.createElement('div');
      item.className = 'bd-image-item';
      const safeUrl = escapeHtml(img.image_url || '');
      const safeCaption = escapeHtml(img.caption || '');
      item.innerHTML = `<img src="${safeUrl}" alt="${safeCaption}">`;
      item.addEventListener('click', () => openLightbox(imgs, idx));
      gallery.appendChild(item);
    });
  }

  // 라이트박스 — 사진 배열 + 현재 인덱스로 띄움. ← → 로 넘김.
  function openLightbox(images, index) {
    const lb = $('boardLightbox');
    if (!lb || !Array.isArray(images) || images.length === 0) return;
    state.lightboxImages = images;
    state.lightboxIndex = Math.max(0, Math.min(index || 0, images.length - 1));
    showLightboxImage();
    lb.classList.add('is-open');
  }
  function closeLightbox() {
    const lb = $('boardLightbox');
    const img = $('boardLightboxImg');
    if (!lb) return;
    lb.classList.remove('is-open');
    if (img) img.src = '';
    state.lightboxImages = [];
  }
  function showLightboxImage() {
    const img = $('boardLightboxImg');
    const counter = $('boardLightboxCount');
    const prev = $('boardLightboxPrev');
    const next = $('boardLightboxNext');
    const cur = state.lightboxImages[state.lightboxIndex];
    if (img && cur) img.src = cur.image_url;
    const total = state.lightboxImages.length;
    if (counter) counter.textContent = total > 1 ? `${state.lightboxIndex + 1} / ${total}` : '';
    // 한 장이면 네비 숨김
    if (prev) prev.style.display = total > 1 ? 'flex' : 'none';
    if (next) next.style.display = total > 1 ? 'flex' : 'none';
  }
  function lightboxPrev() {
    const total = state.lightboxImages.length;
    if (total === 0) return;
    state.lightboxIndex = (state.lightboxIndex - 1 + total) % total;
    showLightboxImage();
  }
  function lightboxNext() {
    const total = state.lightboxImages.length;
    if (total === 0) return;
    state.lightboxIndex = (state.lightboxIndex + 1) % total;
    showLightboxImage();
  }

  $('bdEditBtn').addEventListener('click', () => {
    if (!state.currentDetail) return;
    openModal({ mode: 'edit', post: state.currentDetail });
  });

  $('bdDeleteBtn').addEventListener('click', async () => {
    if (!state.currentDetail) return;
    if (!confirm('정말 삭제하시겠습니까?')) return;
    const { ok, data } = await api(CFG.listUrl + state.currentDetail.id + '/', { method: 'DELETE' });
    if (!ok || !data || !data.success) return alert((data && data.error && data.error.message) || '삭제 실패');
    closeModal();
    await loadList();
  });

  $('bdLikeBtn').addEventListener('click', async () => {
    if (!CFG.isAuthenticated) {
      alert('좋아요는 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    if (!state.currentDetail) return;
    const { ok, data } = await api(CFG.listUrl + state.currentDetail.id + '/like/', { method: 'POST' });
    if (ok && data && data.success) {
      $('bdLike').textContent = data.data.like_count;
      state.currentDetail.like_count = data.data.like_count;
      loadList();
    }
  });

  // ─────────────────────────────────────────────────────
  // 북마크 토글 — 상세 모달 버튼
  // ─────────────────────────────────────────────────────
  $('bdBookmarkBtn').addEventListener('click', async () => {
    if (!CFG.isAuthenticated) {
      alert('북마크는 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    if (!state.currentDetail) return;
    const { ok, data } = await api(CFG.listUrl + state.currentDetail.id + '/bookmark/', { method: 'POST' });
    if (ok && data && data.success) {
      const on = data.data.bookmarked;
      const btn = $('bdBookmarkBtn');
      btn.classList.toggle('is-on', on);
      btn.textContent = on ? '🔖 북마크됨' : '🔖 북마크';
      state.currentDetail.is_bookmarked = on;
      // 표 행도 동기화 — 같은 글의 표 행 버튼 클래스 갱신
      const rowBtn = document.querySelector(`.board-bookmark-btn[data-bookmark-id="${state.currentDetail.id}"]`);
      if (rowBtn) {
        rowBtn.classList.toggle('is-on', on);
        rowBtn.title = on ? '북마크 해제' : '북마크 추가';
      }
    }
  });

  // ─────────────────────────────────────────────────────
  // ✋ '나도 겪었어요' 토글 — 상세 모달 버튼 (좋아요/북마크 패턴 복붙)
  // ─────────────────────────────────────────────────────
  $('bdMetooBtn').addEventListener('click', async () => {
    if (!CFG.isAuthenticated) {
      alert("'나도 겪었어요'는 로그인이 필요합니다.");
      window.location.href = CFG.loginUrl;
      return;
    }
    if (!state.currentDetail) return;
    const { ok, data } = await api(CFG.listUrl + state.currentDetail.id + '/metoo/', { method: 'POST' });
    if (ok && data && data.success) {
      $('bdMetoo').textContent = data.data.metoo_count;
      const btn = $('bdMetooBtn');
      btn.classList.toggle('is-on', data.data.marked);
      state.currentDetail.metoo_count = data.data.metoo_count;
      state.currentDetail.is_metoo = data.data.marked;
    }
  });

  // ─────────────────────────────────────────────────────
  // 북마크 토글 — 게시판 표 행 위임 (행 클릭 → 상세 열림과 충돌 방지: stopPropagation)
  // ─────────────────────────────────────────────────────
  $('boardTbody').addEventListener('click', async (e) => {
    const btn = e.target.closest('.board-bookmark-btn');
    if (!btn) return;
    e.stopPropagation();   // 같은 tr 의 openDetail 트리거 차단
    if (!CFG.isAuthenticated) {
      alert('북마크는 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    const postId = btn.dataset.bookmarkId;
    if (!postId) return;
    const { ok, data } = await api(CFG.listUrl + postId + '/bookmark/', { method: 'POST' });
    if (ok && data && data.success) {
      const on = data.data.bookmarked;
      btn.classList.toggle('is-on', on);
      btn.title = on ? '북마크 해제' : '북마크 추가';
      // state.items 동기화 — 모달 재오픈 시 정합성
      const item = state.items.find((p) => String(p.id) === String(postId));
      if (item) item.is_bookmarked = on;
    }
  });

  // ─────────────────────────────────────────────────────
  // 💬 댓글 — 목록 로드 / 렌더 / 작성 / 좋아요·북마크·삭제 (2026-06-02)
  // ─────────────────────────────────────────────────────
  // 엔드포인트 (community/views.py PostViewSet @action):
  //   GET/POST  {listUrl}{postId}/comments/
  //   DELETE    {listUrl}{postId}/comments/{commentId}/
  //   POST      {listUrl}{postId}/comments/{commentId}/like/
  //   POST      {listUrl}{postId}/comments/{commentId}/bookmark/
  // 좋아요/북마크는 AI 점수 신호용 별도 테이블(CommentLike/CommentBookmark)에 기록됨.
  // ─────────────────────────────────────────────────────
  function commentsUrl(postId) { return CFG.listUrl + postId + '/comments/'; }

  async function loadComments(postId) {
    const list = $('bdCommentList');
    if (!list) return;
    list.innerHTML = '<li class="bd-comment bd-comment--loading">불러오는 중…</li>';
    const { ok, data } = await api(commentsUrl(postId));
    if (!ok || !data || !data.success) {
      list.innerHTML = '<li class="bd-comment bd-comment--loading">댓글을 불러오지 못했습니다.</li>';
      return;
    }
    renderComments(data.data || []);
  }

  function renderComments(items) {
    const list = $('bdCommentList');
    const empty = $('bdCommentEmpty');
    const countEl = $('bdCommentCount');
    if (countEl) countEl.textContent = items.length;
    if (empty) empty.hidden = items.length > 0;
    // 현재 글 캐시도 동기화 (모달 재오픈 정합성)
    if (state.currentDetail) state.currentDetail.comment_count = items.length;
    if (!list) return;
    state.lastComments = items;   // 답글 클릭 시 재렌더용 캐시
    // 대댓글: 부모별 자식 그룹화 → 재귀로 무한 깊이 중첩 + 답글모드면 그 댓글 밑에 인라인 폼
    const byParent = {};
    items.forEach((c) => {
      const key = c.parent || 0;   // parent 없으면 최상위(0) 그룹
      (byParent[key] = byParent[key] || []).push(c);
    });
    function renderTree(parentId) {
      return (byParent[parentId] || []).map((c) => {
        const inlineForm = (String(state.replyToId) === String(c.id)) ? renderReplyForm(c.id) : '';
        const inner = inlineForm + renderTree(c.id);   // 인라인폼 + 자식 답글(재귀)
        return renderCommentRow(c) + (inner ? `<div class="bd-comment__replies">${inner}</div>` : '');
      }).join('');
    }
    list.innerHTML = renderTree(0);
  }

  function renderCommentRow(c) {
    // 본인 댓글만 삭제 버튼 노출 — 서버 권위값(is_mine) 사용 (닉네임 문자열 비교 X).
    // 백엔드 delete_comment 가 한 번 더 author_id 로 검증 (이중 안전망).
    const mine = !!c.is_mine;
    const likedCls = c.is_liked ? ' is-on' : '';
    const replyBtn = '<button type="button" class="bd-comment__btn" data-act="reply" title="답글">↩ 답글</button>';
    const delBtn = mine
      ? '<button type="button" class="bd-comment__btn bd-comment__btn--del" data-act="delete">삭제</button>'
      : '';
    return `
      <li class="bd-comment" data-comment-id="${c.id}">
        <div class="bd-comment__head">
          <span class="bd-comment__author">${escapeHtml(c.author_name)}</span>
          <span class="bd-comment__time">${escapeHtml(c.time_ago || '')}</span>
        </div>
        <p class="bd-comment__content">${escapeHtml(c.content)}</p>
        ${(c.images && c.images.length) ? `<div class="bd-comment__imgs">${c.images.map((im) => `<img src="${escapeHtml(im.image_url)}" alt="댓글 이미지">`).join('')}</div>` : ''}
        <div class="bd-comment__actions">
          <button type="button" class="bd-comment__btn${likedCls}" data-act="like" title="좋아요">♡ <em>${c.like_count}</em></button>
          ${replyBtn}
          ${delBtn}
        </div>
      </li>`;
  }

  // 인라인 답글 입력폼 HTML — 해당 댓글 바로 밑에 뜸 (글자만, 🖼️사진은 맨아래 댓글창)
  function renderReplyForm(parentId) {
    return `
      <div class="bd-reply-form" data-reply-form="${parentId}">
        <textarea class="bd-reply-input" rows="2" maxlength="300" placeholder="답글을 입력하세요 (최대 300자)"></textarea>
        <button type="button" class="board-btn board-btn--primary bd-reply-submit" data-reply-submit="${parentId}">등록</button>
      </div>`;
  }

  // 인라인 답글 등록 — 인라인 폼의 '등록' 클릭 시
  async function submitReply(submitBtn) {
    if (!CFG.isAuthenticated) {
      alert('답글은 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    if (!state.currentDetail) return;
    const parentId = submitBtn.dataset.replySubmit;
    const formEl = submitBtn.closest('.bd-reply-form');
    const input = formEl && formEl.querySelector('.bd-reply-input');
    const content = ((input && input.value) || '').trim();
    if (!content) { if (input) input.focus(); return; }
    const { ok, data } = await api(commentsUrl(state.currentDetail.id), {
      method: 'POST',
      body: JSON.stringify({ content, parent: parentId }),
    });
    if (!ok || !data || !data.success) {
      return alert((data && data.error && data.error.message) || '답글 작성 실패');
    }
    state.replyToId = null;
    await loadComments(state.currentDetail.id);
  }

  // 댓글 작성
  $('bdCommentSubmit').addEventListener('click', async () => {
    if (!CFG.isAuthenticated) {
      alert('댓글은 로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }
    if (!state.currentDetail) return;
    const input = $('bdCommentInput');
    const content = (input.value || '').trim();
    if (!content) { input.focus(); return; }

    const { ok, data } = await api(commentsUrl(state.currentDetail.id), {
      method: 'POST',
      body: JSON.stringify({ content }),   // 맨아래 입력창은 항상 최상위 댓글 (답글은 인라인 폼이 처리)
    });
    if (!ok || !data || !data.success) {
      return alert((data && data.error && data.error.message) || '댓글 작성 실패');
    }
    // 🖼️ 첨부한 사진들을 방금 만든 댓글에 업로드 (있으면)
    const newComment = data.data;
    if (newComment && state.pendingCommentFiles.length) {
      for (const file of state.pendingCommentFiles) {
        const fd = new FormData();
        fd.append('image', file);
        await apiUpload(commentsUrl(state.currentDetail.id) + newComment.id + '/upload_image/', fd);
      }
    }
    state.pendingCommentFiles = [];
    renderCommentImagePreview();

    input.value = '';
    await loadComments(state.currentDetail.id);
  });

  // 댓글 입력창 Enter = 전송 / Shift+Enter = 줄바꿈
  $('bdCommentInput').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();             // textarea 기본 줄바꿈 막기
      $('bdCommentSubmit').click();   // 위의 '등록' 버튼과 똑같이 동작
    }
  });

  // ─── 💬 댓글 사진 첨부 (🖼️) ───
  const cImgBtn = $('bdCommentImageBtn');
  const cImgInput = $('bdCommentImageInput');
  if (cImgBtn && cImgInput) {
    // 🖼️ 클릭 → 숨긴 파일창 열기
    cImgBtn.addEventListener('click', () => cImgInput.click());
    // 파일 선택 → 보관함에 누적 + 미리보기
    cImgInput.addEventListener('change', (e) => {
      state.pendingCommentFiles = state.pendingCommentFiles.concat(Array.from(e.target.files || []));
      e.target.value = '';   // 같은 파일도 다시 선택 가능하게 비움
      renderCommentImagePreview();
    });
  }

  // 미리보기 ✕ 클릭 → 그 사진만 제거 (위임)
  const cImgPrev = $('bdCommentImagePreview');
  if (cImgPrev) {
    cImgPrev.addEventListener('click', (e) => {
      const x = e.target.closest('[data-rm]');
      if (!x) return;
      state.pendingCommentFiles.splice(Number(x.dataset.rm), 1);
      renderCommentImagePreview();
    });
  }

  // 고른 사진 썸네일 그리기 (✕ 포함)
  function renderCommentImagePreview() {
    const box = $('bdCommentImagePreview');
    if (!box) return;
    if (!state.pendingCommentFiles.length) {
      box.hidden = true;
      box.innerHTML = '';
      return;
    }
    box.hidden = false;
    box.innerHTML = state.pendingCommentFiles.map((f, i) =>
      `<span class="bd-cimg"><img src="${URL.createObjectURL(f)}" alt=""><button type="button" class="bd-cimg__x" data-rm="${i}">✕</button></span>`
    ).join('');
  }

  // 댓글 좋아요 / 북마크 / 삭제 — 목록 위임 (행마다 핸들러 안 붙임)
  $('bdCommentList').addEventListener('click', async (e) => {
    // 인라인 답글 '등록' 버튼 먼저 처리 (별도 클래스)
    const replySubmitBtn = e.target.closest('.bd-reply-submit');
    if (replySubmitBtn) { await submitReply(replySubmitBtn); return; }
    const btn = e.target.closest('.bd-comment__btn');
    if (!btn) return;
    const li = btn.closest('.bd-comment');
    const commentId = li && li.dataset.commentId;
    const postId = state.currentDetail && state.currentDetail.id;
    if (!postId || !commentId) return;

    if (!CFG.isAuthenticated) {
      alert('로그인이 필요합니다.');
      window.location.href = CFG.loginUrl;
      return;
    }

    const act = btn.dataset.act;
    if (act === 'like') {
      const { ok, data } = await api(commentsUrl(postId) + commentId + '/like/', { method: 'POST' });
      if (ok && data && data.success) {
        btn.classList.toggle('is-on', data.data.liked);
        const em = btn.querySelector('em');
        if (em) em.textContent = data.data.like_count;
      }
    } else if (act === 'delete') {
      if (!confirm('댓글을 삭제할까요?')) return;
      const { ok, data } = await api(commentsUrl(postId) + commentId + '/', { method: 'DELETE' });
      if (ok && data && data.success) {
        await loadComments(postId);
      } else {
        alert((data && data.error && data.error.message) || '삭제 실패');
      }
    } else if (act === 'reply') {
      // ↩ 답글 버튼 → 토글(같은 댓글 또 누르면 닫힘) + 재렌더로 그 댓글 밑 인라인 폼 노출
      state.replyToId = (String(state.replyToId) === String(commentId)) ? null : commentId;
      renderComments(state.lastComments || []);
      const f = $('bdCommentList').querySelector(`[data-reply-form="${commentId}"] .bd-reply-input`);
      if (f) f.focus();
    }
  });

  // ─────────────────────────────────────────────────────
  // 페이저 / 카테고리 / 닫기
  // ─────────────────────────────────────────────────────
  // 페이저 — 페이지 변경 시 표 상단으로 부드럽게 스크롤
  function scrollToBoardTop() {
    const wrap = document.querySelector('.board-table-wrap');
    if (wrap) wrap.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  $('boardPrev').addEventListener('click', () => {
    if (state.page > 1) { state.page -= 1; loadList(); scrollToBoardTop(); }
  });
  $('boardNext').addEventListener('click', () => {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.page < totalPages) { state.page += 1; loadList(); scrollToBoardTop(); }
  });
  // 메인 탭 — data-tab="" / "commune" / "neighborhood" / ... — backend ?tab= 필터
  // 클릭 시 메인 active 갱신 + 가상탭 active 해제 (상호 배타).
  $('boardTabs').addEventListener('click', (e) => {
    const btn = e.target.closest('.board-tab');
    if (!btn) return;
    document.querySelectorAll('#boardTabs .board-tab').forEach((b) => {
      const active = b === btn;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    document.querySelectorAll('#boardVirtualTabs .board-tab').forEach((b) => {
      b.classList.remove('is-active');
      b.setAttribute('aria-selected', 'false');
    });
    state.tab = btn.dataset.tab || '';
    state.subcategory = '';            // 메인탭 바뀌면 서브 선택 리셋
    state.virtualTab = '';
    state.page = 1;
    renderSubTabs(state.tab);          // 해당 탭의 서브탭 동적 노출 (전체면 숨김)
    loadList();
  });

  // 서브탭 — data-sub="always_searching" 같은 15서브 슬러그 — backend ?subcategory= 필터
  // 위임 패턴: nav 자체에 한 번만 리스너 부착. 동적 버튼 변경에도 대응.
  const subTabsEl = $('boardSubTabs');
  if (subTabsEl) subTabsEl.addEventListener('click', (e) => {
    const btn = e.target.closest('.board-tab--sub');
    if (!btn) return;
    subTabsEl.querySelectorAll('.board-tab--sub').forEach((b) => {
      const active = b === btn;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    state.subcategory = btn.dataset.sub || '';
    state.page = 1;
    loadList();
  });

  // 가상 탭 — data-virtual="hot" / "recent" — backend hot/recent action 호출
  // 클릭 시 가상탭 active 갱신 + 메인 active 해제.
  const virtualTabsEl = $('boardVirtualTabs');
  if (virtualTabsEl) virtualTabsEl.addEventListener('click', (e) => {
    const btn = e.target.closest('.board-tab');
    if (!btn) return;
    document.querySelectorAll('#boardVirtualTabs .board-tab').forEach((b) => {
      const active = b === btn;
      b.classList.toggle('is-active', active);
      b.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    document.querySelectorAll('#boardTabs .board-tab').forEach((b) => {
      b.classList.remove('is-active');
      b.setAttribute('aria-selected', 'false');
    });
    state.tab = '';
    state.virtualTab = btn.dataset.virtual || '';
    state.page = 1;
    loadList();
  });

  // 글쓰기 모달: 탭 변경 → 서브 옵션 동적 갱신 (TAB_TO_SUBS 미러 참조)
  const bfTabEl = $('bfTab');
  if (bfTabEl) bfTabEl.addEventListener('change', () => {
    fillSubcategoryOptions(bfTabEl.value);
  });
  document.querySelectorAll('[data-board-close]').forEach((el) =>
    el.addEventListener('click', closeModal)
  );

  // 파일 input: 선택할 때마다 누적 + 미리보기 갱신
  const imagesInput = $('bfImages');
  if (imagesInput) imagesInput.addEventListener('change', onImageInputChange);

  // 미리보기 다중 선택 — 클릭 토글 + 마우스 드래그 박스 선택 + 일괄 삭제
  const previewEl = $('bfImagePreview');
  const deleteSelectedBtn = $('bfImagePreviewDelete');
  if (deleteSelectedBtn) deleteSelectedBtn.addEventListener('click', deleteSelectedImages);

  let dragState = null;
  if (previewEl) {
    previewEl.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      const rect = previewEl.getBoundingClientRect();
      dragState = {
        startClientX: e.clientX,
        startClientY: e.clientY,
        rect,
        dragging: false,
        target: e.target.closest('.bf-preview-item'),
        boxEl: null,
      };
      e.preventDefault();   // 드래그 중 텍스트 선택 방지
    });
  }
  document.addEventListener('mousemove', (e) => {
    if (!dragState) return;
    const dx = Math.abs(e.clientX - dragState.startClientX);
    const dy = Math.abs(e.clientY - dragState.startClientY);
    if (!dragState.dragging) {
      if (dx + dy < 5) return;             // 임계점 미만이면 클릭 후보 유지
      dragState.dragging = true;
      const box = document.createElement('div');
      box.className = 'bf-drag-box';
      previewEl.appendChild(box);
      dragState.boxEl = box;
    }
    const rect = previewEl.getBoundingClientRect();
    const x1 = Math.min(dragState.startClientX, e.clientX) - rect.left;
    const y1 = Math.min(dragState.startClientY, e.clientY) - rect.top;
    const x2 = Math.max(dragState.startClientX, e.clientX) - rect.left;
    const y2 = Math.max(dragState.startClientY, e.clientY) - rect.top;
    dragState.boxEl.style.left = x1 + 'px';
    dragState.boxEl.style.top = y1 + 'px';
    dragState.boxEl.style.width = (x2 - x1) + 'px';
    dragState.boxEl.style.height = (y2 - y1) + 'px';
    // 박스와 교차하는 썸네일 선택
    previewEl.querySelectorAll('.bf-preview-item').forEach((item) => {
      const ir = item.getBoundingClientRect();
      const ix1 = ir.left - rect.left;
      const iy1 = ir.top - rect.top;
      const ix2 = ir.right - rect.left;
      const iy2 = ir.bottom - rect.top;
      const intersects = !(ix2 < x1 || ix1 > x2 || iy2 < y1 || iy1 > y2);
      const id = item.dataset.existingId;
      const idx = item.dataset.newIdx;
      if (intersects) {
        item.classList.add('is-selected');
        if (id !== undefined) state.selectedExistingIds.add(String(id));
        if (idx !== undefined) state.selectedNewIdxs.add(Number(idx));
      } else {
        item.classList.remove('is-selected');
        if (id !== undefined) state.selectedExistingIds.delete(String(id));
        if (idx !== undefined) state.selectedNewIdxs.delete(Number(idx));
      }
    });
    updateSelectionBar();
  });
  document.addEventListener('mouseup', () => {
    if (!dragState) return;
    if (dragState.dragging) {
      if (dragState.boxEl && dragState.boxEl.parentNode) dragState.boxEl.parentNode.removeChild(dragState.boxEl);
    } else if (dragState.target) {
      // 임계점 못 넘기면 클릭으로 처리 — 썸네일 토글
      toggleItemSelection(dragState.target);
    }
    dragState = null;
  });

  // 라이트박스: 배경/✕ 클릭 + ESC/← → 키
  document.querySelectorAll('[data-lightbox-close]').forEach((el) =>
    el.addEventListener('click', closeLightbox)
  );
  const lbEl = $('boardLightbox');
  if (lbEl) lbEl.addEventListener('click', (e) => {
    if (e.target === lbEl) closeLightbox();     // 배경 클릭 시 닫기 (이미지/버튼은 안 닫힘)
  });
  const lbPrev = $('boardLightboxPrev');
  const lbNext = $('boardLightboxNext');
  if (lbPrev) lbPrev.addEventListener('click', (e) => { e.stopPropagation(); lightboxPrev(); });
  if (lbNext) lbNext.addEventListener('click', (e) => { e.stopPropagation(); lightboxNext(); });
  document.addEventListener('keydown', (e) => {
    if (!lbEl || !lbEl.classList.contains('is-open')) return;
    if (e.key === 'Escape') closeLightbox();
    else if (e.key === 'ArrowLeft') lightboxPrev();
    else if (e.key === 'ArrowRight') lightboxNext();
  });

  // ─────────────────────────────────────────────────────
  // 🏢 글쓰기 모달 내 부동산 검색·선택
  // ─────────────────────────────────────────────────────
  // 흐름:
  //   1) 모달 안 input 에 키워드 입력 → 검색 버튼 / Enter
  //   2) GET /brokers/api/agents/?q=키워드  (4필드 OR — brokers/views.py:list)
  //   3) 결과 카드 라디오 리스트 노출 (동명이인·동일상호 여러 건이면 다 표시)
  //   4) 라디오 선택 → state.selectedAgentId 저장 + "선택됨" 배지 표시
  //   5) 폼 제출 시 payload.related_agent_id 로 함께 전송
  // 백엔드:
  //   - brokers/views.py:RealEstateAgentViewSet.list ?q= 통합 검색
  //   - community/serializers.py:PostSerializer related_agent_id (write) + related_agent_* (read)
  // ─────────────────────────────────────────────────────
  const BROKER_API_URL = '/brokers/api/agents/';

  // XSS 방지 — DB 값을 innerHTML 로 박기 전 escape 필수
  function escapeHtml(s) {
    return String(s ?? '').replace(/[&<>"']/g, (c) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
    ));
  }

  // 지역 라벨: "서울특별시 송파구" → "송파구" 만 추출 (시·군·구 마지막 토큰)
  function shortRegion(ldCodeNm) {
    if (!ldCodeNm) return '';
    const parts = String(ldCodeNm).split(/\s+/).filter(Boolean);
    for (let i = parts.length - 1; i >= 0; i--) {
      if (parts[i].endsWith('구') || parts[i].endsWith('시') || parts[i].endsWith('군')) {
        return parts[i];
      }
    }
    return ldCodeNm;
  }

  // 모달 닫기/새로 열기 시 호출 — input 비우고 결과·선택 영역 모두 초기 상태로
  function resetBrokerPick() {
    state.selectedAgentId = null;
    state.selectedAgentLabel = '';
    const qInput = $('bfBrokerQuery');
    const sel = $('bfBrokerSelected');
    const results = $('bfBrokerResults');
    const list = $('bfBrokerResultsList');
    const empty = $('bfBrokerResultsEmpty');
    const cnt = $('bfBrokerResultsCount');
    if (qInput) qInput.value = '';
    if (sel) sel.hidden = true;
    if (results) results.hidden = true;
    if (list) list.innerHTML = '';
    if (empty) empty.hidden = true;
    if (cnt) cnt.textContent = '0';
  }

  function applyBrokerSelection(agent) {
    state.selectedAgentId = agent.id;
    const region = shortRegion(agent.ld_code_nm);
    const parts = [];
    if (agent.bsnm_cmpnm) parts.push(`상호: ${agent.bsnm_cmpnm}`);
    if (agent.brkr_nm) parts.push(`대표: ${agent.brkr_nm}`);
    if (agent.jurirno) parts.push(`등록번호: ${agent.jurirno}`);
    if (region) parts.push(`지역: ${region}`);
    state.selectedAgentLabel = parts.join(' · ');

    const txt = $('bfBrokerSelectedText');
    const sel = $('bfBrokerSelected');
    if (txt) txt.textContent = state.selectedAgentLabel || `ID: ${agent.id}`;
    if (sel) sel.hidden = false;
    // 선택 완료 — 결과 목록은 접어 화면 정리
    const results = $('bfBrokerResults');
    if (results) results.hidden = true;
  }

  function clearBrokerSelection() {
    state.selectedAgentId = null;
    state.selectedAgentLabel = '';
    const sel = $('bfBrokerSelected');
    if (sel) sel.hidden = true;
    document
      .querySelectorAll('input[name="bfBrokerPick"]:checked')
      .forEach((r) => { r.checked = false; });
  }

  function renderBrokerPickRow(agent) {
    const region = shortRegion(agent.ld_code_nm);
    const name = agent.bsnm_cmpnm || '(상호 미상)';
    const rep = agent.brkr_nm || '—';
    const regno = agent.jurirno || '—';   // 등록번호 (jurirno)
    const addr = agent.rdnmadr || agent.mnnmadr || '';
    const checked = state.selectedAgentId === agent.id ? 'checked' : '';
    // 카드 1줄: [라디오] 상호 X | 대표명 Y | 등록번호 W | 지역 Z
    return `
      <label class="broker-pick__row">
        <input type="radio" name="bfBrokerPick" value="${agent.id}" ${checked}>
        <span class="broker-pick__row-grid">
          <span class="broker-pick__row-cell"><em>상호</em>${escapeHtml(name)}</span>
          <span class="broker-pick__row-cell"><em>대표명</em>${escapeHtml(rep)}</span>
          <span class="broker-pick__row-cell"><em>등록번호</em>${escapeHtml(regno)}</span>
          <span class="broker-pick__row-cell"><em>지역</em>${escapeHtml(region || '—')}</span>
        </span>
        ${addr ? `<span class="broker-pick__row-addr">📍 ${escapeHtml(addr)}</span>` : ''}
      </label>
    `;
  }

  async function runBrokerPickSearch(q) {
    const list = $('bfBrokerResultsList');
    const box = $('bfBrokerResults');
    const empty = $('bfBrokerResultsEmpty');
    const cnt = $('bfBrokerResultsCount');
    if (!box || !list) return;

    box.hidden = false;
    if (empty) empty.hidden = true;
    list.innerHTML = '<div class="broker-pick__loading">🔍 부동산 검색 중…</div>';
    if (cnt) cnt.textContent = '…';

    const url = `${BROKER_API_URL}?q=${encodeURIComponent(q)}`;
    const { ok, data } = await api(url);
    if (!ok || !data) {
      list.innerHTML = '<div class="broker-pick__error">검색 실패. 잠시 후 다시 시도해 주세요.</div>';
      if (cnt) cnt.textContent = '0';
      return;
    }
    const items = Array.isArray(data.results) ? data.results : [];
    if (cnt) cnt.textContent = items.length;
    if (items.length === 0) {
      list.innerHTML = '';
      if (empty) empty.hidden = false;
      return;
    }
    list.innerHTML = items.map(renderBrokerPickRow).join('');
  }

  // 검색 버튼 클릭 + 입력창 Enter
  const $bfBrokerSearchBtn = $('bfBrokerSearch');
  const $bfBrokerQuery = $('bfBrokerQuery');
  if ($bfBrokerSearchBtn && $bfBrokerQuery) {
    const submitSearch = () => {
      const q = ($bfBrokerQuery.value || '').trim();
      if (!q) {
        $bfBrokerQuery.focus();
        return;
      }
      runBrokerPickSearch(q);
    };
    $bfBrokerSearchBtn.addEventListener('click', submitSearch);
    $bfBrokerQuery.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); submitSearch(); }
    });
  }

  // 라디오 변경 (event delegation) — 동적으로 렌더된 카드도 잡음
  const $bfBrokerResultsList = $('bfBrokerResultsList');
  if ($bfBrokerResultsList) {
    $bfBrokerResultsList.addEventListener('change', (e) => {
      const radio = e.target.closest('input[name="bfBrokerPick"]');
      if (!radio || !radio.checked) return;
      // 카드 셀에서 이미 표시 중인 텍스트를 그대로 라벨화 (재요청 안 함)
      const row = radio.closest('.broker-pick__row');
      const cells = row ? row.querySelectorAll('.broker-pick__row-cell') : [];
      const get = (i) => {
        if (!cells[i]) return '';
        const em = cells[i].querySelector('em');
        // <em>라벨</em>값 구조에서 값만 떼내기
        return cells[i].textContent.slice(em ? em.textContent.length : 0).trim();
      };
      applyBrokerSelection({
        id: Number(radio.value),
        bsnm_cmpnm: get(0),
        brkr_nm: get(1),
        ld_code_nm: get(2),
      });
    });
  }

  // "✕ 해제" 버튼
  const $bfBrokerClear = $('bfBrokerClear');
  if ($bfBrokerClear) {
    $bfBrokerClear.addEventListener('click', clearBrokerSelection);
  }

  // 초기 로드
  loadList();
})();
