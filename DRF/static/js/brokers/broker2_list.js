// ─────────────────────────────────────────────────────────
// broker2_list.js — 중개사 목록 행 클릭 → 상세 이동
// ─────────────────────────────────────────────────────────
// 역할: <tr class="b2-row" data-href="..."> 를 클릭하면 그 주소로 이동
// 이유: HTML 의 인라인 onclick 을 제거하고 동작을 JS 로 분리 (자산 분리)
// 영향: templates/brokers/broker2_list.html (b2-row / data-href 사용)
// ─────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".b2-table tbody tr.b2-row").forEach((row) => {
    row.addEventListener("click", () => {
      const href = row.dataset.href;       // data-href 속성 읽기
      if (href) location.href = href;       // 주소 있으면 이동
    });
  });
});
