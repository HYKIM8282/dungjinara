// ─────────────────────────────────────────────────────────
// broker2_list.js — 중개사 목록 행 클릭 + 시군구 드롭다운
// ─────────────────────────────────────────────────────────
// 역할 ①: <tr class="b2-row" data-href="..."> 클릭 → 상세 이동
// 역할 ②: 시군구 드롭다운 선택 → hidden input(코드) + 라벨(구 이름) 갱신
// ─────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  // ── ① 행 클릭 → 상세 페이지 이동 ──
  document.querySelectorAll(".b2-table tbody tr.b2-row").forEach((row) => {
    row.addEventListener("click", () => {
      const href = row.dataset.href;
      if (href) location.href = href;
    });
  });

  // ── ② 시군구 드롭다운 ──
  const ldCodeInput = document.getElementById("b2_ld_code");
  const districtLabel = document.getElementById("b2DistrictLabel");
  if (ldCodeInput && districtLabel) {
    const items = document.querySelectorAll(".b2-dropdown-item");

    items.forEach((item) => {
      item.addEventListener("click", (e) => {
        e.preventDefault();                       // a 태그 기본 이동(#) 막기
        const code = item.dataset.code || "";     // 예: "11710"
        ldCodeInput.value = code;                 // 폼 제출용 코드 저장
        districtLabel.textContent = code ? item.textContent.trim() : "구 선택";
      });
    });

    // 새로고침 후: 코드값으로 구 이름 라벨 복원
    if (ldCodeInput.value) {
      const matched = [...items].find((i) => i.dataset.code === ldCodeInput.value);
      if (matched) districtLabel.textContent = matched.textContent.trim();
    }
  }
});
