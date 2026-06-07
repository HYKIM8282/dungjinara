/* ============================================================
   sound.js — 사이트 공통 효과음 (gateway 제외 모든 페이지)
     · 소리는 gateway(gateway_fx.js)와 '똑같은' WebAudio 합성음으로 통일
       - hover: 880Hz 짧은 틱(삑)
       - click: 523Hz + 784Hz 두 음(띵딩)
     · 헤더 우측에 SOUND on/off 버튼을 JS가 만들어 끼워넣음 (HTML 수정 0)
     · on/off 는 localStorage 'gwSoundOn' 에 저장 (gateway 와 공유)

   ★ gateway 페이지(.gw-root)는 자체 사운드가 이미 같은 소리를 내므로
     여기선 맨 처음에 빠져나간다 → 소리 두 번/버튼 중복 방지.
   ============================================================ */
(function () {
  "use strict";

  // gateway 페이지면 자체(동일한) 사운드가 담당 → 아무것도 안 함
  if (document.querySelector(".gw-root")) return;

  // 1) on/off 상태 (기본 ON, gateway 와 키 공유)
  var on = localStorage.getItem("gwSoundOn") !== "0";

  // 2) WebAudio 합성 — gateway_fx.js 와 완전히 동일한 소리 (통일의 핵심)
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

  // 3) 바깥에서 쓰는 API — gateway 와 똑같은 두 가지 소리
  var Sound = {
    hover: function () { blip(880, 0.05, 0.04, "sine"); },          // 호버: 아주 작은 틱
    click: function () { blip(523, 0.06, 0.07, "triangle");          // 클릭: 두 음 살짝
                         setTimeout(function () { blip(784, 0.08, 0.06, "triangle"); }, 40); },
    isOn:  function () { return on; },
    toggle: function () {
      on = !on;
      localStorage.setItem("gwSoundOn", on ? "1" : "0");
      if (on) unlock();
      return on;
    }
  };
  window.Sound = Sound;

  // 4) 효과음 자동 연결 (이벤트 위임)
  var HOVER_SEL = "a, button, .mh-nav__link";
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
    if (!auth || document.getElementById("gwSound")) return;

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
