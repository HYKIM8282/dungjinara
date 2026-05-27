/**
 * pocket_menu.js — 정찰 전용(조회만). 글쓰기는 board.html 에서만.
 * 경로 : static/js/community/pocket_menu.js
 *
 * - 데이터 송수신 : JSON 전용 (axios)
 * - 가상탭 3종: recent / hot / bookmarked (backend action 호출)
 * - 손잡이 클릭 → 좌측 패널 슬라이드 in/out
 *
 * 엔드포인트
 *   GET    /community/api/posts/recent/        → 최신글
 *   GET    /community/api/posts/hot/           → 인기글
 *   GET    /community/api/posts/bookmarked/    → 북마크(로그인 필요)
 *   DELETE /community/api/posts/<pk>/          → 본인 글 삭제
 */
(function () {
  "use strict";

  /* ── 0. 설정값 로드 ────────────────────────────────── */
  var _cfgEl = document.getElementById("pktConfig");
  if (!_cfgEl) return;
  var CFG;
  try { CFG = JSON.parse(_cfgEl.textContent); }
  catch (e) { console.error("[pkt] pktConfig parse 실패", e); return; }

  /* ── 1. axios 인스턴스 ─────────────────────────────── */
  if (typeof axios === "undefined") {
    console.error("[pkt] axios 미로드 — base.html extra_js 에 axios 가 포함됐는지 확인");
    return;
  }
  var apiClient = axios.create({
    headers: {
      "Content-Type":     "application/json",
      "Accept":           "application/json",
      "X-CSRFToken":      CFG.csrfToken,
      "X-Requested-With": "XMLHttpRequest",
    },
  });

  // 응답 인터셉터 — success:false 200 응답도 에러로 변환
  apiClient.interceptors.response.use(
    function (res) {
      if (res.data && res.data.success === false) {
        return Promise.reject(new Error(res.data.error || "서버 오류"));
      }
      return res;
    },
    function (err) {
      var msg =
        (err.response && err.response.data && err.response.data.error) ||
        err.message || "알 수 없는 오류";
      return Promise.reject(new Error(msg));
    }
  );

  /* ── 2. DOM 캐시 ──────────────────────────────────── */
  function $(id) { return document.getElementById(id); }

  var handle      = $("pktHandle");
  var panel       = $("pktPanel");
  var closeBtn    = $("pktClose");
  var listEl      = $("pktList");
  var moreBtn     = $("pktMoreBtn");
  var searchInput = $("pktSearchInput");
  var searchBtn   = $("pktSearchBtn");

  if (!panel || !handle) return;

  /* ── 3. 상태 ─────────────────────────────────────── */
  // 정찰 전용 — virtualTab 3종 (recent/hot/bookmarked).
  // 글쓰기 제거(2026-05-27) — 메인 5탭/15서브는 board.html 에서만.
  var state = {
    page:       1,
    virtualTab: "recent",   // 'recent' | 'hot' | 'bookmarked' — 기본 최신글
    keyword:    "",
    loaded:     false,
  };

  /* ── 4. 패널 열고 닫기 ────────────────────────────── */
  function openPanel() {
    panel.classList.add("is-open");
    panel.setAttribute("aria-hidden", "false");
    handle.setAttribute("aria-expanded", "true");
    document.body.classList.add("pkt-open");
    if (!state.loaded) { fetchPosts(true); }   // 첫 오픈 시 1회 로드
  }
  function closePanel() {
    panel.classList.remove("is-open");
    panel.setAttribute("aria-hidden", "true");
    handle.setAttribute("aria-expanded", "false");
    document.body.classList.remove("pkt-open");
  }
  function togglePanel() {
    panel.classList.contains("is-open") ? closePanel() : openPanel();
  }

  handle.addEventListener("click", togglePanel);
  if (closeBtn) closeBtn.addEventListener("click", closePanel);
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (panel.classList.contains("is-open")) closePanel();
  });

  /* ── 5. 탭 / 검색 ─────────────────────────────────── */
  // 가상탭 클릭 — data-virtual 으로 recent/hot/bookmarked 분기
  document.querySelectorAll(".pkt-tab").forEach(function (tab) {
    tab.addEventListener("click", function () {
      document.querySelectorAll(".pkt-tab").forEach(function (t) { t.classList.remove("is-active"); });
      tab.classList.add("is-active");
      state.virtualTab = tab.dataset.virtual || "recent";
      state.page       = 1;
      fetchPosts(true);
    });
  });

  if (searchBtn) {
    searchBtn.addEventListener("click", function () {
      state.keyword = (searchInput && searchInput.value || "").trim();
      state.page    = 1;
      fetchPosts(true);
    });
  }
  if (searchInput) {
    searchInput.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); searchBtn.click(); }
    });
  }

  /* ── 6. 카드 한 개 렌더 ──────────────────────────── */
  function escapeHtml(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function renderPost(p) {
    var canDelete = CFG.currentUser && (CFG.currentUser === p.author_name);
    var html = ''
      + '<article class="pkt-post" data-id="' + p.id + '">'
      +   '<header class="pkt-post__head">'
      +     '<span class="pkt-post__cat">'  + escapeHtml(p.tab_display || p.category_display || '') + ' · ' + escapeHtml(p.author_name) + '</span>'
      +     '<span class="pkt-post__time">' + escapeHtml(p.time_ago)         + '</span>'
      +   '</header>'
      +   '<h3 class="pkt-post__title">'    + escapeHtml(p.title)            + '</h3>'
      +   '<p class="pkt-post__body">'      + escapeHtml(p.content)          + '</p>'
      +   '<footer class="pkt-post__foot">'
      +     '<span class="pkt-post__stat">❤ ' + p.like_count + '</span>'
      +     '<span class="pkt-post__stat">👁 ' + p.view_count + '</span>'
      +     (canDelete
            ? '<button type="button" class="pkt-post__delete" data-id="' + p.id + '">삭제</button>'
            : '')
      +   '</footer>'
      + '</article>';
    return html;
  }

  function bindDeleteButtons() {
    listEl.querySelectorAll(".pkt-post__delete").forEach(function (btn) {
      if (btn.dataset.bound === "1") return;
      btn.dataset.bound = "1";
      btn.addEventListener("click", function () {
        if (!confirm("이 글을 삭제할까요?")) return;
        var pk  = this.dataset.id;
        var url = CFG.listUrl + pk + "/";
        apiClient.delete(url)
          .then(function () {
            var card = listEl.querySelector('.pkt-post[data-id="' + pk + '"]');
            if (card) card.remove();
          })
          .catch(function (err) {
            alert("❌ " + err.message);
          });
      });
    });
  }

  /* ── 7. 목록 fetch ────────────────────────────────── */
  // URL 분기:
  //   - 'recent'     → /community/api/posts/recent/
  //   - 'hot'        → /community/api/posts/hot/
  //   - 'bookmarked' → /community/api/posts/bookmarked/  (비로그인은 401 → 안내)
  function fetchPosts(replace) {
    if (state.virtualTab === "bookmarked" && !CFG.isAuthenticated) {
      listEl.innerHTML = '<div class="pkt-empty">🔖 북마크는 로그인 후 이용할 수 있습니다.</div>';
      if (moreBtn) moreBtn.style.display = "none";
      state.loaded = true;
      return;
    }

    if (replace) {
      listEl.innerHTML = '<div class="pkt-empty">불러오는 중…</div>';
    }

    var url    = CFG.listUrl + state.virtualTab + "/";
    var params = { page: state.page };

    apiClient.get(url, { params: params })
      .then(function (res) {
        var d = res.data || {};
        // PostViewSet 응답 형식: { success, data: [...], meta: { total, page, page_size, has_next } }
        var rows    = d.data || d.results || [];
        var hasNext = (d.meta && d.meta.has_next) || d.has_next || false;

        var items = rows.filter(function (p) {
          if (!state.keyword) return true;
          var kw = state.keyword.toLowerCase();
          return (p.title || "").toLowerCase().indexOf(kw)   !== -1
              || (p.content || "").toLowerCase().indexOf(kw) !== -1;
        });

        var html = items.map(renderPost).join("");
        if (replace) {
          listEl.innerHTML = html || '<div class="pkt-empty">등록된 글이 없습니다.</div>';
        } else {
          var loading = listEl.querySelector(".pkt-empty");
          if (loading) loading.remove();
          listEl.insertAdjacentHTML("beforeend", html);
        }
        bindDeleteButtons();

        if (moreBtn) moreBtn.style.display = hasNext ? "" : "none";
        state.loaded = true;
      })
      .catch(function (err) {
        listEl.innerHTML = '<div class="pkt-empty pkt-empty--error">❌ ' + escapeHtml(err.message) + '</div>';
      });
  }

  /* ── 8. 더보기 ────────────────────────────────────── */
  if (moreBtn) {
    moreBtn.addEventListener("click", function () {
      state.page += 1;
      fetchPosts(false);
    });
  }
})();
