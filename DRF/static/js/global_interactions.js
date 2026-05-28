/* ================================================================
   global_interactions.js
   전역 스크롤/호버 인터랙션 (SM 오디션 사이트 스타일)
   - .reveal 요소가 뷰포트에 들어오면 .is-visible 추가
   - 헤더 스크롤 축소 효과
   - 부드러운 마우스 추적 패럴랙스
   ================================================================ */

(function () {
  'use strict';

  // 1) Reveal on scroll - IntersectionObserver 활용
  const revealObserver = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          revealObserver.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12, rootMargin: '0px 0px -8% 0px' }
  );

  function observeAllReveals() {
    document.querySelectorAll('.reveal:not(.is-visible)').forEach((el) => {
      revealObserver.observe(el);
    });
  }

  // 2) 활성 nav 링크 자동 표시 (현재 path와 매칭)
  function highlightActiveNav() {
    const path = window.location.pathname;
    document.querySelectorAll('.main-header .mh-nav__link').forEach((link) => {
      const href = link.getAttribute('href');
      if (!href || href === '/') return;
      if (path.startsWith(href)) link.classList.add('active');
    });
  }

  // 3) 헤더 스크롤 시 약간 축소
  function setupHeaderShrink() {
    const header = document.querySelector('.main-header');
    if (!header) return;
    let lastY = 0;
    let ticking = false;
    const onScroll = () => {
      const y = window.scrollY;
      if (!ticking) {
        window.requestAnimationFrame(() => {
          if (y > 30) header.classList.add('is-scrolled');
          else header.classList.remove('is-scrolled');
          ticking = false;
        });
        ticking = true;
      }
      lastY = y;
    };
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  // 4) data-parallax 요소의 부드러운 마우스 추적
  function setupMouseParallax() {
    const parallaxEls = document.querySelectorAll('[data-parallax]');
    if (!parallaxEls.length) return;
    document.addEventListener('mousemove', (e) => {
      const x = (e.clientX / window.innerWidth - 0.5) * 2;
      const y = (e.clientY / window.innerHeight - 0.5) * 2;
      parallaxEls.forEach((el) => {
        const depth = parseFloat(el.dataset.parallax) || 10;
        el.style.transform = `translate(${x * depth}px, ${y * depth}px)`;
      });
    });
  }

  // 5) 글자 단위 스플릿 애니메이션 (data-split 속성을 가진 텍스트)
  function setupSplitText() {
    document.querySelectorAll('[data-split]').forEach((el) => {
      if (el.dataset.splitDone) return;
      const text = el.textContent;
      el.textContent = '';
      [...text].forEach((ch, i) => {
        const span = document.createElement('span');
        span.className = 'split-char';
        span.textContent = ch === ' ' ? ' ' : ch;
        span.style.transitionDelay = (i * 0.04) + 's';
        el.appendChild(span);
      });
      el.dataset.splitDone = '1';
    });
  }

  // 초기화
  function init() {
    observeAllReveals();
    highlightActiveNav();
    setupHeaderShrink();
    setupMouseParallax();
    setupSplitText();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  // 동적 추가 요소도 다시 관측할 수 있도록 전역 노출
  window.__GlobalReveal = { rescan: observeAllReveals, splitText: setupSplitText };
})();
