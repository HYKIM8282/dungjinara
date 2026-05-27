/* ================================================================
   gateway_fx.js — 메인 페이지 인터랙션 연출 [style-a · DFY 리디자인]
   ----------------------------------------------------------------
   담당:
     1) 펜슬 느낌 커스텀 커서
     2) 다크 인트로 로딩 화면
     3) 사운드 엔진 (WebAudio 합성 — 음원 파일 불필요) + on/off 토글
     4) 카드 클릭 → 페이지 전환 커튼 → 이동
   - 기존 gateway.js / global_interactions.js 와 분리 (충돌 없음)
   - 모션 끄기(prefers-reduced-motion) / 터치 기기 자동 비활성
   ================================================================ */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var canHover = window.matchMedia("(hover: hover) and (pointer: fine)").matches;


  /* ============================================================
     0. 사운드 엔진 — AudioContext를 첫 사용자 입력 때 깨운다
        (브라우저 자동재생 정책상 사용자 제스처 전엔 소리 못 냄)
     ============================================================ */
  var Sound = (function () {
    var ctx = null;
    // 저장된 설정 불러오기 (기본 ON)
    var on = localStorage.getItem("gwSoundOn") !== "0";

    function ensureCtx() {
      if (ctx) return;
      var AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ctx = new AC();
    }

    // 짧은 블립 한 번 재생 (freq=음높이, dur=길이초, vol=볼륨, type=파형)
    function blip(freq, dur, vol, type) {
      if (!on || !ctx) return;
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.type = type || "sine";
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0, ctx.currentTime);
      gain.gain.linearRampToValueAtTime(vol, ctx.currentTime + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + dur);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + dur);
    }

    return {
      // 사용자 첫 제스처 때 호출 → 오디오 활성화
      wake: function () { ensureCtx(); if (ctx && ctx.state === "suspended") ctx.resume(); },
      hover: function () { blip(880, 0.05, 0.04, "sine"); },      // 호버: 아주 작은 틱
      click: function () { blip(523, 0.06, 0.07, "triangle");      // 클릭: 두 음 살짝
                           setTimeout(function(){ blip(784, 0.08, 0.06, "triangle"); }, 40); },
      transition: function () { blip(196, 0.5, 0.06, "sine"); },   // 전환: 낮고 긴 음
      isOn: function () { return on; },
      toggle: function () {
        on = !on;
        localStorage.setItem("gwSoundOn", on ? "1" : "0");
        if (on) this.wake();
        return on;
      }
    };
  })();


  /* ============================================================
     1. 커스텀 커서 — 빨강 점 + 부드러운 링 + 펜슬 궤적 선
        (DFY식: SVG polyline으로 마우스 궤적을 그렸다가 사라지게)
     ============================================================ */
  function initCursor() {
    if (!canHover) return;

    document.body.classList.add("gw-cursor-on");

    // 점 + 링 (DOM)
    var dot = document.createElement("div");
    var ring = document.createElement("div");
    dot.className = "gw-cursor-dot";
    ring.className = "gw-cursor-ring";
    document.body.appendChild(dot);
    document.body.appendChild(ring);

    // 펜슬 궤적 (SVG polyline)
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "gw-cursor-trail");
    var poly = document.createElementNS(NS, "polyline");
    svg.appendChild(poly);
    document.body.appendChild(svg);

    var mouseX = 0, mouseY = 0, ringX = 0, ringY = 0;
    var trail = [];                 // {x, y, t}
    var LIFE = 850;                 // 궤적이 남아있는 시간(ms)

    document.addEventListener("mousemove", function (e) {
      mouseX = e.clientX; mouseY = e.clientY;
      dot.style.left = mouseX + "px";
      dot.style.top = mouseY + "px";
      trail.push({ x: mouseX, y: mouseY, t: performance.now() });
    });

    function loop() {
      // 링: 부드럽게 지연 추적
      ringX += (mouseX - ringX) * 0.18;
      ringY += (mouseY - ringY) * 0.18;
      ring.style.left = ringX + "px";
      ring.style.top = ringY + "px";

      // 궤적: 오래된 점 제거 → 멈추면 선이 짧아지다 사라짐(펜슬 느낌)
      var now = performance.now();
      while (trail.length && now - trail[0].t > LIFE) trail.shift();
      poly.setAttribute(
        "points",
        trail.length > 1 ? trail.map(function (p) { return p.x + "," + p.y; }).join(" ") : ""
      );

      requestAnimationFrame(loop);
    }
    requestAnimationFrame(loop);

    document.querySelectorAll("a, button, .gw-card, .gw-cta__btn").forEach(function (el) {
      el.addEventListener("mouseenter", function () {
        ring.classList.add("is-hover");
        dot.classList.add("is-hover");
        Sound.hover();
      });
      el.addEventListener("mouseleave", function () {
        ring.classList.remove("is-hover");
        dot.classList.remove("is-hover");
      });
    });

    document.addEventListener("mouseleave", function () {
      dot.style.opacity = "0"; ring.style.opacity = "0";
    });
    document.addEventListener("mouseenter", function () {
      dot.style.opacity = "1"; ring.style.opacity = "1";
    });
  }


  /* ============================================================
     2. 다크 인트로 로딩 화면 — 0→100 후 위로 슬라이드 아웃 (세션 1회)
     ============================================================ */
  function initIntro() {
    var intro = document.getElementById("gwIntro");
    if (!intro) return;
    var countEl = document.getElementById("gwIntroCount");

    if (reduceMotion || sessionStorage.getItem("gwIntroSeen")) {
      intro.parentNode && intro.parentNode.removeChild(intro);
      return;
    }

    document.body.style.overflow = "hidden";
    var duration = 1600, start = null;

    function step(ts) {
      if (start === null) start = ts;
      var p = Math.min((ts - start) / duration, 1);
      if (countEl) countEl.textContent = Math.round(p * 100);
      if (p < 1) requestAnimationFrame(step);
      else finish();
    }
    requestAnimationFrame(step);

    function finish() {
      setTimeout(function () {
        intro.classList.add("is-done");
        document.body.style.overflow = "";
        sessionStorage.setItem("gwIntroSeen", "1");
        setTimeout(function () {
          intro.parentNode && intro.parentNode.removeChild(intro);
        }, 1100);
      }, 280);
    }
  }


  /* ============================================================
     3. 사운드 토글 버튼
     ============================================================ */
  function initSoundToggle() {
    var btn = document.getElementById("gwSound");
    if (!btn) return;

    // 저장된 상태 반영
    btn.classList.toggle("is-on", Sound.isOn());
    btn.setAttribute("aria-pressed", Sound.isOn() ? "true" : "false");

    btn.addEventListener("click", function () {
      var nowOn = Sound.toggle();
      btn.classList.toggle("is-on", nowOn);
      btn.setAttribute("aria-pressed", nowOn ? "true" : "false");
      if (nowOn) Sound.click();
    });
  }


  /* ============================================================
     4. 페이지 전환 커튼 — 카드/CTA 클릭 시 먹색 화면이 덮은 뒤 이동
     ============================================================ */
  function initCurtain() {
    var curtain = document.getElementById("gwCurtain");
    var txt = document.getElementById("gwCurtainTxt");
    if (!curtain) return;

    var links = document.querySelectorAll(".gw-card[href], .gw-cta__btn[href]");
    links.forEach(function (link) {
      link.addEventListener("click", function (e) {
        var href = link.getAttribute("href");
        // 외부창/모디파이어 클릭/모션끄기 땐 기본 동작 그대로
        if (!href || reduceMotion || e.metaKey || e.ctrlKey || e.shiftKey) return;

        e.preventDefault();

        // 커튼에 띄울 문구: 카드 제목 or 버튼 텍스트
        var titleEl = link.querySelector(".gw-card__title");
        if (txt) txt.textContent = (titleEl ? titleEl.textContent : link.textContent).trim();

        Sound.transition();
        curtain.classList.add("is-active");

        // 커튼이 다 덮이면 이동
        setTimeout(function () { window.location.href = href; }, 720);
      });
    });
  }


  /* ============================================================
     5. 필름 그레인 — 작은 노이즈 타일을 반복+흔들기 (가벼움)
     ============================================================ */
  function initGrain() {
    var canvas = document.getElementById("gwGrain");
    if (!canvas) return;
    var ctx = canvas.getContext("2d");
    if (!ctx) return;

    var TILE = 140;                         // 노이즈 타일 한 변(px)
    var tile = document.createElement("canvas");
    tile.width = tile.height = TILE;
    var tctx = tile.getContext("2d");
    var pattern = null;

    // 타일에 흑백 난수 채우고 패턴 갱신
    function rebuildPattern() {
      var img = tctx.createImageData(TILE, TILE);
      var d = img.data;
      for (var i = 0; i < d.length; i += 4) {
        var v = (Math.random() * 255) | 0;
        d[i] = d[i + 1] = d[i + 2] = v;
        d[i + 3] = 255;
      }
      tctx.putImageData(img, 0, 0);
      pattern = ctx.createPattern(tile, "repeat");
    }

    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener("resize", resize);

    // 모션 끄기면 정적 grain 1회만 (애니메이션 X)
    if (reduceMotion) {
      rebuildPattern();
      ctx.fillStyle = pattern;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      return;
    }

    // 약 20fps로 갱신 + 위치 흔들어 살아있는 grain
    var last = 0;
    function frame(ts) {
      if (ts - last > 50) {
        last = ts;
        rebuildPattern();
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        var ox = (Math.random() * TILE) | 0;
        var oy = (Math.random() * TILE) | 0;
        ctx.translate(-ox, -oy);
        ctx.fillStyle = pattern;
        ctx.fillRect(0, 0, canvas.width + TILE, canvas.height + TILE);
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }


  /* ── 첫 사용자 제스처에 오디오 깨우기 ── */
  function bindFirstGesture() {
    function wake() {
      Sound.wake();
      window.removeEventListener("pointerdown", wake);
      window.removeEventListener("keydown", wake);
    }
    window.addEventListener("pointerdown", wake);
    window.addEventListener("keydown", wake);
  }


  /* ── 실행 ── */
  function run() {
    initIntro();
    initCursor();
    initSoundToggle();
    initCurtain();
    initGrain();
    bindFirstGesture();

    // 전역 클릭음 (버튼/링크 눌렀을 때)
    document.addEventListener("click", function (e) {
      if (e.target.closest("a, button")) Sound.click();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", run);
  } else {
    run();
  }
})();
