/* ══════════════════════════════════════════════════════════════
   broker1_list.js  —  부동산 중개업사무소 목록 페이지 로직
   경로: static/js/broker1_list.js
   
   기능:
   - Kakao Maps 초기화 및 마커 렌더링
   - 주소 기반 지오코딩 큐
   - 드롭다운/행 선택 및 프리뷰
   - 검색 필터링
   ══════════════════════════════════════════════════════════════ */

// ─────────────────────────────────────
// 전역 변수
// ─────────────────────────────────────
var detailBaseUrl = "/brokers/detail1/";  // 상세 페이지 URL 베이스
var mapAgents = null;         // 지도용 마커 데이터
var mapAgentsAddr = null;         // 주소 기반 마커 데이터
var mapInstance = null;         // Kakao Maps 인스턴스
var mapInitialized = false;        // 지도 초기화 여부
var markerMap = {};           // 마커 ID 매핑
var openInfoWindow = null;         // 열린 정보 윈도우
var tempMarker = null;         // 임시 마커


// ─────────────────────────────────────
// DOM 로드 완료 후 실행
// ─────────────────────────────────────
document.addEventListener("DOMContentLoaded", function () {
  // map-data 스크립트 파싱
  var mapDataEl = document.getElementById("map-data");
  if (mapDataEl) {
    mapAgents = JSON.parse(mapDataEl.textContent);
  }

  // map-addr-data 스크립트 파싱
  var mapAddrDataEl = document.getElementById("map-addr-data");
  if (mapAddrDataEl) {
    mapAgentsAddr = JSON.parse(mapAddrDataEl.textContent);
  }

  // 행 클릭 이벤트 등록
  document.querySelectorAll(".al-tr[data-id]").forEach(function (row) {
    var singleClickTimer = null;
    var clickCount = 0;

    function handleClick() {
      clickCount++;
      if (clickCount === 1) {
        singleClickTimer = setTimeout(function () {
          // 단일 클릭: 행 선택
          document.querySelectorAll(".al-tr.selected").forEach(function (r) { r.classList.remove("selected"); });
          row.classList.add("selected");

          // 프리뷰 바 표시
          var previewBar = document.getElementById("preview-bar");
          previewBar.innerHTML = '<div class="pb-inner">' +
            '<span class="pb-title">' + row.querySelector(".al-agent-name").textContent + '</span>' +
            '<span class="pb-addr">' + (row.querySelector(".al-agent-addr")?.textContent || "주소 없음") + '</span>' +
            '<span class="pb-hint">더블클릭으로 상세보기</span>' +
            '</div>';
          previewBar.style.display = "block";

          // 클릭한 행에 포커스
          focusSingleMarker(
            row.dataset.id,
            row.querySelector(".al-agent-addr")?.textContent,
            row.querySelector(".al-agent-name").textContent,
            row.dataset.sttus
          );

          clickCount = 0;
        }, 220);
      } else if (clickCount === 2) {
        clearTimeout(singleClickTimer);
        // 더블 클릭: 상세 페이지로 이동
        window.location.href = detailBaseUrl + row.dataset.id + "/";
        clickCount = 0;
      }
    }

    row.addEventListener("click", handleClick);
  });

  // ── 매핑 JSON 로드 (구코드 → 동 목록) ────────────────
  var DONGS_BY_CODE = {};
  try {
    var dEl = document.getElementById("dongs-by-code");
    if (dEl) DONGS_BY_CODE = JSON.parse(dEl.textContent);
  } catch (e) { /* noop */ }

  // ── 동 드롭다운 아이템 클릭 핸들러 등록 ───────────────
  function bindDongItem(link) {
    link.addEventListener("click", function (e) {
      e.preventDefault();
      var v = this.dataset.dong || "";
      document.getElementById("dong").value = v;
      document.getElementById("dongLabel").textContent = v || "동 선택";
    });
  }
  // 초기 렌더된 동 아이템들에 바인딩
  document.querySelectorAll("#dongDropdownMenu .al-dropdown-item")
    .forEach(bindDongItem);

  // ── 시군구 변경 시 동 드롭다운 옵션 재렌더 ──────────
  function rebuildDongMenu(ldcode) {
    var menu = document.getElementById("dongDropdownMenu");
    if (!menu) return;
    var dongs = DONGS_BY_CODE[ldcode] || [];

    // 기본 "전체 동" 항목만 남기고 비우기
    menu.innerHTML = '<li><a class="al-dropdown-item" href="#" data-dong="">전체 동</a></li>';

    if (dongs.length) {
      var divider = document.createElement("li");
      divider.innerHTML = '<div class="al-dropdown-divider"></div>';
      menu.appendChild(divider);

      dongs.forEach(function (d) {
        var li = document.createElement("li");
        var a = document.createElement("a");
        a.className = "al-dropdown-item";
        a.href = "#";
        a.dataset.dong = d;
        a.textContent = d;
        li.appendChild(a);
        menu.appendChild(li);
      });
    }

    // 새로 그린 모든 항목에 클릭 핸들러 재바인딩
    menu.querySelectorAll(".al-dropdown-item").forEach(bindDongItem);

    // 동 선택값/라벨 초기화
    document.getElementById("dong").value = "";
    document.getElementById("dongLabel").textContent = "동 선택";
  }

  // 시군구 드롭다운 선택 이벤트
  document.querySelectorAll("#districtDropdownBtn ~ .al-dropdown-menu .al-dropdown-item")
    .forEach(function (link) {
      link.addEventListener("click", function (e) {
        e.preventDefault();
        var code = this.dataset.code || "";
        document.getElementById("ldcode").value = code;
        document.getElementById("districtLabel").textContent =
          code ? this.textContent.trim() : "구 선택";
        // 구가 바뀌면 동 드롭다운 자동 갱신
        rebuildDongMenu(code);
      });
    });

  // 페이지 들어오면 지도 자동 표시 (서울 전체). 구 선택 시 그 동네로 줌.
  kakao.maps.load(function () { ensureMap(); });
});


// ─────────────────────────────────────
// 지도 표시/숨김 토글
// ─────────────────────────────────────
function toggleMap() {
  var mapDiv = document.getElementById("mapWrap");
  if (mapDiv.style.display === "none") {
    mapDiv.style.display = "block";
    if (!mapInitialized) kakao.maps.load(function () { initMap(); });
  } else {
    mapDiv.style.display = "none";
  }
}


// ─────────────────────────────────────
// 지도 보장 초기화
// ─────────────────────────────────────
function ensureMap() {
  document.getElementById("mapWrap").style.display = "block";
  if (!mapInitialized) initMap();
}


// ─────────────────────────────────────
// 지도 초기화
// ─────────────────────────────────────
function initMap() {
  mapInstance = new kakao.maps.Map(document.getElementById("map"), {
    center: new kakao.maps.LatLng(37.5665, 126.9780),
    level: 8,
  });
  // ① 확대/축소 컨트롤 (카카오 기본) — 지도 오른쪽에 +/- 버튼
  mapInstance.addControl(
    new kakao.maps.ZoomControl(),
    kakao.maps.ControlPosition.RIGHT
  );
  mapInitialized = true;

  var params = new URLSearchParams(window.location.search);
  if (params.get("ldcode") || params.get("ld_code_nm")) {
    // 구 선택됨 → 마커 표시 + 그 동네로 줌 (기존 동작)
    renderAllMarkers();
    if (mapAgentsAddr && mapAgentsAddr.length > 0) geocodeQueue(mapAgentsAddr.slice());
  } else {
    // 구 미선택(중개사무소 클릭) → 서울 25구가 가독성있게 (마커 X = 가벼움)
    //   layout 안정 후 맞춤(setTimeout) + 여백 최소화로 더 꽉 차게
    setTimeout(function () {
      mapInstance.relayout();
      mapInstance.setBounds(
        new kakao.maps.LatLngBounds(
          new kakao.maps.LatLng(37.43, 126.79),   // 남서
          new kakao.maps.LatLng(37.70, 127.18)    // 북동
        ),
        8, 8, 8, 8   // 여백(px) 최소화 → 서울이 화면에 꽉 차게
      );
    }, 250);
  }
}


// ─────────────────────────────────────
// ② 내 위치(GPS)로 이동 — "내 위치" 버튼이 호출
//   HTTPS / localhost 에서만 동작 (브라우저 위치 권한 필요)
// ─────────────────────────────────────
function moveToMyLocation() {
  ensureMap();  // 지도 안 떠 있으면 먼저 띄움
  if (!navigator.geolocation) {
    alert("이 브라우저는 위치 기능을 지원하지 않아요.");
    return;
  }
  navigator.geolocation.getCurrentPosition(
    function (pos) {
      var loc = new kakao.maps.LatLng(pos.coords.latitude, pos.coords.longitude);
      mapInstance.panTo(loc);   // 부드럽게 이동
      mapInstance.setLevel(4);  // 동네 단위로 확대
      new kakao.maps.Marker({ map: mapInstance, position: loc });  // 내 위치 마커
    },
    function () {
      alert("위치를 가져오지 못했어요. 브라우저에서 위치 권한을 허용해 주세요.");
    },
    { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }  // GPS 우선 — 모바일에서 정확도↑
  );
}


// ─────────────────────────────────────
// 리본 라벨 매핑 (단계 → 한글이름) — Phase B (2026-05-27)
// 백엔드(brokers/views.py)가 map_agents 에 ribbon_level(3=top/2/1)을 내려주면
// InfoWindow 에서 사람이 읽을 수 있는 이름으로 변환.
// ─────────────────────────────────────
var RIBBON_LABEL_BY_LEVEL = { 3: 'Dark blue (top)', 2: 'Blue (gem)', 1: 'Sky blue (rich)' };


// ─────────────────────────────────────
// 정보 윈도우 HTML 생성
// ─────────────────────────────────────
function makeInfoContent(agent) {
  var url = detailBaseUrl + agent.id + "/";
  var status = agent.sttus_se_code === "1"
    ? '<span style="color:#1A7C5E;font-weight:700;">● 영업중</span>'
    : '<span style="color:#94A3B8;">● 폐업</span>';

  // 리본 정보 블록 — ribbon_level 있을 때만 추가 (Phase B)
  var ribbonHtml = '';
  if (agent.ribbon_level && agent.ribbon_svg_url) {
    var ribbonName = RIBBON_LABEL_BY_LEVEL[agent.ribbon_level] || '';
    var scoreText = (agent.ribbon_score != null) ? (' (' + agent.ribbon_score.toFixed(1) + '점)') : '';
    ribbonHtml = '<div style="display:flex;align-items:center;gap:6px;margin-bottom:8px;'
      + 'padding:6px 10px;background:#F5F7FB;border-radius:6px;">'
      + '<img src="' + agent.ribbon_svg_url + '" alt="" style="width:18px;height:18px;">'
      + '<span style="font-size:12px;color:#0B1D3A;font-weight:600;">'
      + ribbonName + scoreText + '</span></div>';
  }

  return '<div style="padding:14px 16px;font-family:Pretendard,Noto Sans KR,sans-serif;min-width:220px;">'
    + '<div style="font-size:14px;font-weight:700;color:#0B1D3A;margin-bottom:4px;">' + agent.bsnm_cmpnm + '</div>'
    + '<div style="font-size:12px;color:#7090B8;margin-bottom:6px;">' + (agent.rdnmadr || '주소 없음') + '</div>'
    + '<div style="font-size:12px;margin-bottom:10px;">' + status + '</div>'
    + ribbonHtml
    + '<a href="' + url + '" style="display:block;text-align:center;background:#C9952A;color:#fff;'
    + 'border-radius:6px;padding:7px 0;font-size:13px;font-weight:700;text-decoration:none;">상세보기 →</a>'
    + '</div>';
}


// ─────────────────────────────────────
// 작은 점 마커 — 리본 없는 broker 용 (data URI SVG, 10x10 원)
// 색: brand gold(#C9952A) 외곽 + 흰색 테두리 → 일반 broker 표시.
// 외부 파일 안 만들고 인라인 data URI 라 네트워크 비용 0.
// ─────────────────────────────────────
var DOT_MARKER_SRC =
  'data:image/svg+xml;utf8,'
  + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
    + '<circle cx="5" cy="5" r="3.5" fill="#C9952A" stroke="white" stroke-width="1"/>'
    + '</svg>'
  );


// ─────────────────────────────────────
// InfoWindow 열기 헬퍼 — Marker / CustomOverlay 둘 다 지원
// kakao.maps.InfoWindow.open(map, marker) 는 marker 인자가 Marker 만 받음.
// CustomOverlay 는 안 되니까 setPosition + open(map) 패턴으로 통일.
// 단점: Marker 위 자동 anchoring 없어짐 (좌표 위에 직접 떠서 살짝 겹침)
// 장점: 두 마커 종류 코드 분기 없이 처리 → DRY
// ─────────────────────────────────────
function openIw(entry) {
  if (openInfoWindow) openInfoWindow.close();
  entry.iw.setPosition(entry.position);
  entry.iw.open(mapInstance);
  openInfoWindow = entry.iw;
}


// ─────────────────────────────────────
// 마커 생성 (2026-05-27 이원화) — Phase B 후속
//   1) 리본 보유 broker → kakao.maps.CustomOverlay (HTML+CSS 애니메이션)
//                          큰 SVG(48x48) + 펄스 효과로 시선 집중
//   2) 리본 없는 broker → kakao.maps.Marker + 작은 점(10x10)
//                          지도 과밀 방지하면서 위치 정보는 유지
// ─────────────────────────────────────
function createMarker(lat, lng, agent) {
  var position = new kakao.maps.LatLng(lat, lng);
  var iw = new kakao.maps.InfoWindow({ content: makeInfoContent(agent), removable: true });
  var entry;   // markerMap 에 저장될 통일 구조

  if (agent.ribbon_svg_url) {
    // ───── 리본 보유 broker: CustomOverlay ─────
    var contentEl = document.createElement('div');
    contentEl.className = 'ribbon-marker pulse';   // CSS 애니메이션 클래스
    // data-level: model level (3=top, 2=gem, 1=rich) — CSS 가 단계별 사이즈 적용
    contentEl.dataset.level = String(agent.ribbon_level);
    contentEl.innerHTML =
      '<img src="' + agent.ribbon_svg_url + '" '
      + 'alt="' + (agent.bsnm_cmpnm || '') + '" '
      + 'title="' + (agent.bsnm_cmpnm || '') + '">';

    var overlay = new kakao.maps.CustomOverlay({
      map: mapInstance,
      position: position,
      content: contentEl,
      yAnchor: 0.5,    // 좌표 = overlay 중앙 (점이 아니라 SVG 가운데에 위치)
      clickable: true,
    });
    entry = { agent: agent, marker: overlay, iw: iw, position: position };
    contentEl.addEventListener('click', function () { openIw(entry); });
  } else {
    // ───── 리본 없는 broker: 작은 점 마커 ─────
    var dotSize = new kakao.maps.Size(10, 10);
    var dotImage = new kakao.maps.MarkerImage(DOT_MARKER_SRC, dotSize, { offset: new kakao.maps.Point(5, 5) });
    var marker = new kakao.maps.Marker({
      map: mapInstance, position: position, image: dotImage, title: agent.bsnm_cmpnm || "",
    });
    entry = { agent: agent, marker: marker, iw: iw, position: position };
    kakao.maps.event.addListener(marker, "click", function () { openIw(entry); });
  }

  markerMap[String(agent.id)] = entry;
}


// ─────────────────────────────────────
// 서울 범위 밖(지오코딩 오류 등) 좌표는 줌 계산에서 제외 — 한 점 때문에 멀어지는 것 방지
// ─────────────────────────────────────
function inSeoulRange(lat, lng) {
  return lat > 37.30 && lat < 37.80 && lng > 126.60 && lng < 127.30;
}


// ─────────────────────────────────────
// 모든 마커 렌더링
// ─────────────────────────────────────
function renderAllMarkers() {
  if (!mapAgents || !mapAgents.length) return;
  var bounds = new kakao.maps.LatLngBounds();
  mapAgents.forEach(function (agent) {
    if (!agent.lat || !agent.lng) return;
    if (!markerMap[String(agent.id)]) createMarker(agent.lat, agent.lng, agent);
    else markerMap[String(agent.id)].marker.setMap(mapInstance);
    if (inSeoulRange(agent.lat, agent.lng)) bounds.extend(new kakao.maps.LatLng(agent.lat, agent.lng));
  });
  Object.keys(markerMap).forEach(function (id) { markerMap[id].marker.setMap(mapInstance); });
  if (Object.keys(markerMap).length > 0) {
    mapInstance.relayout();      // ★ 숨겨졌던 지도가 보일 때 크기 재계산 (안 하면 줌이 멀리 어긋남)
    mapInstance.setBounds(bounds);
  }
}


// ─────────────────────────────────────
// 전체 마커(좌표 + 지오코딩) 범위로 지도 맞춤 — 선택 동네에 꽉 차게
// ─────────────────────────────────────
function refitToAllMarkers() {
  var ids = Object.keys(markerMap);
  if (!ids.length) return;
  var b = new kakao.maps.LatLngBounds();
  var n = 0;
  ids.forEach(function (id) {
    var p = markerMap[id].position;
    if (inSeoulRange(p.getLat(), p.getLng())) { b.extend(p); n++; }   // outlier 제외
  });
  if (!n) return;
  mapInstance.relayout();
  mapInstance.setBounds(b);
}


// ─────────────────────────────────────
// 단일 마커에 포커스
// ─────────────────────────────────────
function focusSingleMarker(agentId, addr, name, sttus) {
  if (openInfoWindow) { openInfoWindow.close(); openInfoWindow = null; }
  if (tempMarker) { tempMarker.setMap(null); tempMarker = null; }
  Object.keys(markerMap).forEach(function (id) { markerMap[id].marker.setMap(null); });

  if (markerMap[String(agentId)]) {
    var entry = markerMap[String(agentId)];
    entry.marker.setMap(mapInstance);   // Marker / CustomOverlay 둘 다 setMap 지원
    mapInstance.setCenter(entry.position);
    mapInstance.setLevel(3);
    openIw(entry);                       // 헬퍼로 통일 (위 createMarker 와 동일 패턴)
    document.getElementById("pb-finding").style.display = "none";
    return;
  }

  if (!addr || addr === "주소 없음") return;
  document.getElementById("pb-finding").style.display = "inline";
  var statusHtml = sttus === "1"
    ? '<span style="color:#1A7C5E;font-weight:700;">● 영업중</span>'
    : '<span style="color:#94A3B8;">● 폐업</span>';
  var geocoder = new kakao.maps.services.Geocoder();
  geocoder.addressSearch(addr, function (result, status) {
    document.getElementById("pb-finding").style.display = "none";
    if (status !== kakao.maps.services.Status.OK || !result.length) return;
    var pos = new kakao.maps.LatLng(parseFloat(result[0].y), parseFloat(result[0].x));
    mapInstance.setCenter(pos);
    mapInstance.setLevel(3);
    tempMarker = new kakao.maps.Marker({ map: mapInstance, position: pos, title: name });
    var tmpIw = new kakao.maps.InfoWindow({
      content: '<div style="padding:14px 16px;font-family:Pretendard,Noto Sans KR,sans-serif;min-width:200px;">'
        + '<div style="font-size:14px;font-weight:700;color:#0B1D3A;margin-bottom:4px;">' + name + '</div>'
        + '<div style="font-size:12px;color:#7090B8;margin-bottom:6px;">' + addr + '</div>'
        + '<div style="font-size:12px;">' + statusHtml + '</div></div>',
      removable: true,
    });
    tmpIw.open(mapInstance, tempMarker);
    openInfoWindow = tmpIw;
  });
}


// ─────────────────────────────────────
// 모든 마커 표시
// ─────────────────────────────────────
function showAllMarkers() {
  if (!mapInitialized) return;
  if (openInfoWindow) { openInfoWindow.close(); openInfoWindow = null; }
  if (tempMarker) { tempMarker.setMap(null); tempMarker = null; }
  renderAllMarkers();
  document.getElementById("btn-show-all").style.display = "none";
}


// ─────────────────────────────────────
// 프리뷰 닫기
// ─────────────────────────────────────
function closePreview() {
  document.getElementById("preview-bar").style.display = "none";
  document.getElementById("btn-show-all").style.display = "none";
  document.getElementById("map").classList.remove("map-expanded");
  document.querySelectorAll(".al-tr.selected").forEach(function (r) { r.classList.remove("selected"); });
  if (openInfoWindow) { openInfoWindow.close(); openInfoWindow = null; }
  if (tempMarker) { tempMarker.setMap(null); tempMarker = null; }
  if (mapInitialized) renderAllMarkers();
}


// ─────────────────────────────────────
// 주소 기반 지오코딩 큐
// ─────────────────────────────────────
function geocodeQueue(queue) {
  var total = queue.length;
  var statusDiv = document.getElementById("geocode-status");
  var progressEl = document.getElementById("geocode-progress");
  statusDiv.style.display = "flex";
  function processBatch(remaining) {
    if (!remaining || remaining.length === 0) {
      statusDiv.style.display = "none";
      refitToAllMarkers();   // ★ 지오코딩 끝 → 좌표+지오코딩 마커 전체로 지도 맞춤
      return;
    }
    var batch = remaining.splice(0, 5);
    var geocoder = new kakao.maps.services.Geocoder();
    var done = 0;
    batch.forEach(function (agent) {
      if (!agent.rdnmadr) { done++; return; }
      geocoder.addressSearch(agent.rdnmadr, function (result, status) {
        if (status === kakao.maps.services.Status.OK && result.length > 0) {
          createMarker(parseFloat(result[0].y), parseFloat(result[0].x), agent);
        }
        done++;
        if (done === batch.length) {
          progressEl.textContent = "(" + (total - remaining.length) + " / " + total + ")";
          setTimeout(function () { processBatch(remaining); }, 400);
        }
      });
    });
  }
  processBatch(queue);
}
