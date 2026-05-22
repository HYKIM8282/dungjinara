/* ================================================================
   gateway.js — 게이트웨이 페이지 인터랙션
   - 카운트업 애니메이션 (data-count)
   - 히어로 텍스트 라인별 등장
   - 카드 호버 시 인접 카드 약간 어둡게
   ================================================================ */

(function () {
  'use strict';

  // 1) 숫자 카운트업 (뷰포트 진입 시 시작)
  function easeOutQuad(t) { return t * (2 - t); }

  function countUp(el) {
    const target = parseInt(el.dataset.count || el.textContent.replace(/[^\d]/g, ''), 10);
    if (!target) return;
    const duration = 1400;
    const start = performance.now();
    const format = (n) => target >= 1000 ? n.toLocaleString('ko-KR') : String(n);

    function tick(now) {
      const elapsed = now - start;
      const p = Math.min(elapsed / duration, 1);
      const current = Math.floor(easeOutQuad(p) * target);
      el.textContent = format(current);
      if (p < 1) requestAnimationFrame(tick);
      else el.textContent = format(target);
    }
    requestAnimationFrame(tick);
  }

  const countObserver = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        countUp(entry.target);
        countObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.6 });

  document.querySelectorAll('[data-count]').forEach((el) => {
    el.textContent = '0';
    countObserver.observe(el);
  });

  // 2) 히어로 라인별 마스크 등장
  document.querySelectorAll('.gw-hero__line').forEach((line, i) => {
    line.style.opacity = '0';
    line.style.transform = 'translateY(40px)';
    line.style.transition = 'opacity .9s cubic-bezier(.4,0,.2,1), transform .9s cubic-bezier(.4,0,.2,1)';
    line.style.transitionDelay = (0.2 + i * 0.15) + 's';
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        line.style.opacity = '1';
        line.style.transform = 'translateY(0)';
      });
    });
  });

  // 3) 카드 호버: 인접 카드 약간 어둡게 (SM 사이트 효과)
  const cards = document.querySelectorAll('.gw-card');
  cards.forEach((card) => {
    card.addEventListener('mouseenter', () => {
      cards.forEach((other) => {
        if (other !== card) other.classList.add('is-dim');
      });
    });
    card.addEventListener('mouseleave', () => {
      cards.forEach((other) => other.classList.remove('is-dim'));
    });
  });

  // 4) 키보드 접근성: 첫 카드에 포커스 가능하도록 + 화살표로 좌우 이동
  document.addEventListener('keydown', (e) => {
    const active = document.activeElement;
    if (!active || !active.classList.contains('gw-card')) return;
    const idx = Array.from(cards).indexOf(active);
    if (e.key === 'ArrowRight' && idx < cards.length - 1) {
      e.preventDefault();
      cards[idx + 1].focus();
    } else if (e.key === 'ArrowLeft' && idx > 0) {
      e.preventDefault();
      cards[idx - 1].focus();
    }
  });
})();
