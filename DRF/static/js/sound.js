/* ============================================================
   sound.js — 사이트 전체 공통 효과음 엔진 (gateway 포함 모든 페이지)
     · WebAudio 합성음 (음원 파일 불필요)
       - hover: 880Hz 짧은 틱(삑)
       - click: 523Hz + 784Hz 두 음(띵딩)
       - transition: 196Hz 낮고 긴 음 (gateway 페이지 전환 커튼용)
     · 헤더 우측에 SOUND on/off 버튼을 JS가 만들어 끼워넣음 (HTML 수정 0)
     · on/off 는 localStorage 'gwSoundOn' 에 저장
     · window.Sound 로 노출 → gateway_fx.js 등이 그대로 재사용
       (★ 소리 코드는 이제 이 파일 '한 곳'에만 있다 = 중복 0)
   ============================================================ */
(function () {
  "use strict";

  // 1) on/off 상태 (기본 ON)
  var on = localStorage.getItem("gwSoundOn") !== "0";

  // 2) WebAudio 합성
  var ctx = null;
  function ensureCtx() {
    if (ctx) return;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (AC) ctx = new AC();
  }
  // 짧은 블립 한 번 (freq=음높이, dur=길이초, vol=볼륨, type=파형)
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
  // 첫 사용자 입력 때 오디오 깨우기(자동재생 정책)
  function unlock() {
    ensureCtx();
    if (ctx && ctx.state === "suspended") ctx.resume();
  }

  // 3) 바깥에서 쓰는 API (window.Sound)
  var Sound = {
    hover:      function () { blip(880, 0.05, 0.04, "sine"); },       // 호버: 아주 작은 틱
    click:      function () { blip(523, 0.06, 0.07, "triangle");       // 클릭: 두 음 살짝
                              setTimeout(function () { blip(784, 0.08, 0.06, "triangle"); }, 40); },
    transition: function () { blip(196, 0.5, 0.06, "sine"); },        // 전환: 낮고 긴 음 (gateway 커튼)
    wake:  unlock,
    isOn:  function () { return on; },
    toggle: function () {
      on = !on;
      localStorage.setItem("gwSoundOn", on ? "1" : "0");
      if (on) unlock();
      return on;
    }
  };
  window.Sound = Sound;

  // 4) 효과음 자동 연결 (이벤트 위임 → 동적 버튼도 자동 적용)
  var HOVER_SEL = "a, button, .gw-card, .gw-cta__btn, .mh-nav__link";
  var lastHover = null;
  document.addEventListener("mouseover", function (e) {
    var el = e.target.closest(HOVER_SEL);
    if (el && el !== lastHover) { lastHover = el; Sound.hover(); }
    else if (!el) { lastHover = null; }
  });
  document.addEventListener("click", function (e) {
    if (e.target.closest("#gwSound")) return;     // SOUND 버튼은 아래 토글에서 따로 처리
    if (e.target.closest("a, button")) Sound.click();
  });
  document.addEventListener("pointerdown", unlock, { once: true });
  document.addEventListener("keydown",     unlock, { once: true });

  // 5) SOUND 버튼을 헤더(.mh-auth)에 직접 만들어 끼워넣기 (header.html 수정 0)
  function initButton() {
    var auth = document.querySelector(".main-header .mh-auth");
    if (!auth || document.getElementById("gwSound")) return;   // 이미 있으면(중복) 생성 안 함

    var btn = document.createElement("button");
    btn.className = "gw-sound" + (on ? " is-on" : "");
    btn.id = "gwSound";
    btn.type = "button";
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.setAttribute("aria-label", "사운드 켜기/끄기");
    btn.innerHTML =
      '<span class="gw-sound__bars"><i></i><i></i><i></i><i></i></span>' +
      '<span class="gw-sound__label">SOUND</span>';

    var meta = auth.querySelector(".mh-meta");
    if (meta) auth.insertBefore(btn, meta.nextSibling);
    else auth.insertBefore(btn, auth.firstChild);

    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var now = Sound.toggle();
      btn.classList.toggle("is-on", now);
      btn.setAttribute("aria-pressed", now ? "true" : "false");
      if (now) Sound.click();           // 켤 때만 띵딩으로 확인음
    });
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initButton);
  } else {
    initButton();
  }
})();
