/* =========================================================
   명랑농원 김대리 | 천미해 컨트롤 타워
   화면 로직 — data.json(또는 data.js)만 바꾸면 내용이 갱신됩니다.
   ========================================================= */
"use strict";

(function () {
  var DATA = null;
  var state = { route: "home", priceTab: "2027", priceCat: "전체", priceQuery: "" };
  var WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];
  var ROUTES = {
    home: { title: "홈", sub: "오늘의 요약과 챙길 일" },
    calendar: { title: "캘린더 일정", sub: "(주)명랑농원 캘린더의 업무 일정만 골랐어요" },
    docs: { title: "드라이브·사업 문서", sub: "구글 드라이브 자료와 내 작업 파일" },
    price: { title: "상품 단가·마진", sub: "2027년 공급가표와 고구마 단가표" },
    system: { title: "자동 업데이트", sub: "이 화면이 어떻게 최신으로 유지되는지" }
  };

  /* -------------------------------------------------- 도우미 */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $$(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function esc(v) {
    return String(v == null ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /* 빌더 파이썬의 fnv1a32()와 같은 값 */
  function ctHash(str) {
    var h = 0x811c9dc5;
    for (var i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return ("0000000" + h.toString(16)).slice(-8);
  }

  function won(n) {
    return (n == null) ? "—" : Number(n).toLocaleString("ko-KR");
  }
  function num(v) {
    if (v == null || v === "") return null;
    var n = Number(v);
    return isFinite(n) ? n : null;
  }
  function addDays(d, n) {
    var c = new Date(d.getTime());
    c.setDate(c.getDate() + n);
    return c;
  }
  function startOfDay(d) { return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }
  function parseDate(s) {
    var p = String(s).split("-");
    return new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
  }
  function md(d) { return (d.getMonth() + 1) + "/" + d.getDate(); }
  function mdw(d) { return md(d) + "(" + WEEKDAYS[d.getDay()] + ")"; }

  function today() { return startOfDay(new Date()); }
  function weekRange() {
    var t = today();
    var dow = t.getDay(); // 0=일
    var back = (dow + 6) % 7; // 월요일 시작
    var start = addDays(t, -back);
    return { start: start, end: addDays(start, 6) };
  }

  function eventsSorted() {
    return (DATA.events || []).slice().sort(function (a, b) {
      if (a.date === b.date) return String(a.start || "").localeCompare(String(b.start || ""));
      return a.date < b.date ? -1 : 1;
    });
  }
  function eventEnd(e) { return startOfDay(parseDate(e.endDate || e.date)); }
  function isPast(e) { return eventEnd(e) < today(); }
  function isOngoing(e) { return parseDate(e.date) <= today() && eventEnd(e) >= today(); }

  function dday(e) {
    var diff = Math.round((startOfDay(parseDate(e.date)) - today()) / 86400000);
    if (isPast(e)) return { label: "지남", cls: "past" };
    if (isOngoing(e)) return { label: "오늘", cls: "" };
    if (diff === 1) return { label: "내일", cls: "soon" };
    if (diff > 1) return { label: "D-" + diff, cls: diff <= 3 ? "soon" : "" };
    return { label: "오늘", cls: "" };
  }

  function catClass(cat) {
    if (!cat) return "plain";
    if (cat.indexOf("지원") >= 0) return "review";
    if (cat.indexOf("출장") >= 0) return "wait";
    return "plain";
  }

  /* -------------------------------------------------- 데이터 */
  function loadScript(src) {
    return new Promise(function (resolve, reject) {
      var s = document.createElement("script");
      s.src = src;
      s.onload = resolve;
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }

  function loadData() {
    return fetch("data.json", { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .catch(function (err) {
        // file://로 열었을 때는 fetch가 막혀요. 같은 내용의 data.js로 대신합니다.
        return loadScript("data.js").then(function () {
          if (window.CT_DATA) return window.CT_DATA;
          throw err;
        }).catch(function () { throw err; });
      });
  }

  /* -------------------------------------------------- 잠금 */
  var entry = "";
  var unlocking = false;

  function currentPinHash() {
    try {
      var saved = localStorage.getItem("ct_pin_hash");
      if (saved) return saved;
    } catch (e) {}
    return (DATA && DATA.meta && DATA.meta.pin && DATA.meta.pin.hash) || "";
  }

  function paintDots() {
    $$("#dots i").forEach(function (dot, i) {
      dot.classList.toggle("on", i < entry.length);
    });
  }

  function lockMessage(text, isError) {
    var el = $("#lockMsg");
    if (!el) return;
    el.textContent = text || "";
    el.classList.toggle("err", !!isError);
  }

  function pressKey(key) {
    if (unlocking) return;
    if (entry.length >= 4) return;
    entry += key;
    paintDots();
    if (entry.length === 4) {
      lockMessage("");
      window.setTimeout(verifyPin, 120);
    }
  }

  function verifyPin() {
    var pin = entry;
    var ok = ctHash(DATA.meta.pin.salt + "|" + pin + "|kim") === currentPinHash();
    if (ok) {
      unlocking = true;
      try { sessionStorage.setItem("ct-unlocked", "1"); } catch (e) {}
      document.documentElement.classList.add("is-unlocked");
      document.body.classList.remove("is-locked");
      entry = "";
      paintDots();
      window.setTimeout(function () { unlocking = false; }, 400);
    } else {
      lockMessage("번호가 맞지 않습니다. 다시 눌러 주세요.", true);
      var dots = $("#dots");
      dots.classList.add("shake");
      window.setTimeout(function () {
        dots.classList.remove("shake");
        entry = "";
        paintDots();
      }, 380);
    }
  }

  /* -------------------------------------------------- 공통 조각 */
  function chip(text, tone) {
    return '<span class="chip ' + (tone || "") + '">' + esc(text) + "</span>";
  }

  function evRow(e, compact) {
    var d = parseDate(e.date);
    var dd = dday(e);
    var time = e.allDay ? "종일" : (e.start ? e.start + (e.end ? "–" + e.end : "") : "시각 미정");
    var range = e.endDate && e.endDate !== e.date
      ? mdw(d) + " ~ " + mdw(parseDate(e.endDate)) : "";
    var metaBits = [];
    metaBits.push('<span>' + esc(time) + "</span>");
    if (range) metaBits.push('<span>' + esc(range) + "</span>");
    metaBits.push('<span class="chip ' + catClass(e.category) + '">' + esc(e.category || "일정") + "</span>");
    return '' +
      '<li class="ev' + (isPast(e) ? " is-past" : "") + '">' +
        '<div class="ev-date"><b>' + d.getDate() + "</b><span>" + WEEKDAYS[d.getDay()] + "</span></div>" +
        '<div class="ev-body">' +
          '<div class="ev-title">' + esc(e.title) +
            '<span class="dday ' + (dd.cls || "") + '">' + esc(dd.label) + "</span>" +
          "</div>" +
          '<div class="ev-meta">' + metaBits.join("") + "</div>" +
          (!compact && e.note ? '<div class="ev-note">' + esc(e.note) + "</div>" : "") +
        "</div>" +
      "</li>";
  }

  function kpiCard(label, value, unit, metaText) {
    return '<div class="kpi">' +
      '<div class="kpi-label">' + esc(label) + "</div>" +
      '<div class="kpi-value">' + esc(value) + (unit ? "<small>" + esc(unit) + "</small>" : "") + "</div>" +
      '<div class="kpi-meta">' + esc(metaText) + "</div>" +
      "</div>";
  }

  /* -------------------------------------------------- 홈 */
  function renderHome() {
    var evs = eventsSorted();
    var wr = weekRange();
    var thisWeek = evs.filter(function (e) {
      var s = startOfDay(parseDate(e.date));
      return s >= wr.start && s <= wr.end;
    });
    var upcoming = evs.filter(function (e) { return !isPast(e); });
    var names = {};
    (DATA.products2027 || []).forEach(function (p) { names[p.name] = 1; });
    var productKinds = Object.keys(names).length;
    var productRows = (DATA.products2027 || []).length;

    var soonRows = upcoming.slice(0, 5);
    var projectRows = (DATA.projects || []).map(function (p) {
      var tone = p.tone === "active" ? "" : (p.tone || "plain");
      return '<div class="proj-row">' +
        '<div class="proj-top">' +
          '<span class="proj-name">' + esc(p.name) + "</span>" +
          chip(p.status, tone) +
          '<span class="proj-when">' + esc(p.when || "") + "</span>" +
        "</div>" +
        '<div class="bar" role="img" aria-label="진행 ' + esc(p.progress || 0) + '%"><i style="width:' + Math.max(0, Math.min(100, Number(p.progress) || 0)) + '%"></i></div>' +
        '<div class="proj-next">다음: <b>' + esc(p.next || "—") + "</b></div>" +
        "</div>";
    }).join("");

    var t = new Date();
    var kicker = t.getFullYear() + "년 " + (t.getMonth() + 1) + "월 " + t.getDate() + "일 " +
      WEEKDAYS[t.getDay()] + "요일 · 해남";

    return '' +
      '<section class="hero">' +
        '<p class="hero-kicker">' + esc(kicker) + "</p>" +
        "<h2>" + esc(DATA.meta.greeting) + "</h2>" +
        "<p>" + esc(DATA.meta.intro) + "</p>" +
        '<div class="hero-actions">' +
          '<button class="btn primary" type="button" data-route="calendar">📅 다가오는 일정 ' + upcoming.length + "건</button>" +
          '<button class="btn" type="button" data-route="price">💰 단가·마진 열기</button>' +
          '<button class="btn" type="button" data-route="docs">📁 사업 문서</button>' +
        "</div>" +
      "</section>" +
      '<div class="kpis">' +
        kpiCard("이번 주 일정", thisWeek.length, "건", md(wr.start) + "~" + md(wr.end)) +
        kpiCard("다가오는 일정", upcoming.length, "건", "오늘 이후 전체") +
        kpiCard("진행 중 프로젝트", (DATA.projects || []).length, "건", "김대리가 같이 보고 있어요") +
        kpiCard("2027 공급가표 품목", productKinds, "종", "규격 " + productRows + "개") +
      "</div>" +
      '<div class="grid-2">' +
        '<section class="card">' +
          '<div class="card-head"><h2>다가오는 일정</h2>' +
            '<button class="more" type="button" data-route="calendar">전체 보기 →</button></div>' +
          '<ul class="ev-list">' + (soonRows.length ? soonRows.map(function (e) { return evRow(e, true); }).join("") :
            '<li class="empty">예정된 일정이 없습니다.</li>') + "</ul>" +
        "</section>" +
        '<section class="card">' +
          '<div class="card-head"><h2>김대리가 챙기는 일</h2></div>' +
          '<div class="proj">' + projectRows + "</div>" +
        "</section>" +
      "</div>" +
      '<section class="card">' +
        '<div class="card-head"><h2>자동 업데이트</h2>' +
          '<button class="more" type="button" data-route="system">설정 보기 →</button></div>' +
        '<dl class="kv">' +
          "<dt>마지막 갱신</dt><dd>" + esc(DATA.meta.lastUpdatedLabel) + "</dd>" +
          "<dt>다음 갱신</dt><dd>" + esc(DATA.automation.nextRunLabel) + "</dd>" +
          "<dt>주기</dt><dd>" + esc(DATA.automation.cadence) + "</dd>" +
        "</dl>" +
      "</section>";
  }

  /* -------------------------------------------------- 캘린더 */
  function renderCalendar() {
    var evs = eventsSorted();
    var groups = {};
    var order = [];
    evs.forEach(function (e) {
      var d = parseDate(e.date);
      var key = d.getFullYear() + "년 " + (d.getMonth() + 1) + "월";
      if (!groups[key]) { groups[key] = []; order.push(key); }
      groups[key].push(e);
    });
    var body = order.map(function (key) {
      return '<div class="month-head">' + esc(key) + "</div>" +
        '<div class="card"><ul class="ev-list">' + groups[key].map(function (e) { return evRow(e, false); }).join("") + "</ul></div>";
    }).join("");

    return '<section class="note" style="margin-bottom:14px">' +
        "<strong>" + evs.length + "건</strong>만 골라 담았습니다. 업무·판로·출하 일정이고, 개인 일정과 건강 기록은 이 화면에 넣지 않았어요." +
      "</section>" +
      (body || '<div class="card empty">표시할 일정이 없습니다.</div>') +
      '<p class="hint">캘린더에는 00:00·08:00 같은 자리표시 시각이 많아, 실제 시각은 제목과 함께 확인해 주세요.</p>';
  }

  /* -------------------------------------------------- 문서 */
  var DOC_ICON = { "Google 스프레드시트": "📊", "PDF": "📄", "한글 HWP": "📝", "한글 HWPX": "📝" };
  var STATUS_TONE = { "완성": "", "초안": "review", "준비 중": "idea" };

  function renderDocs() {
    var drive = (DATA.driveDocs || []).map(function (d) {
      return '<article class="doc">' +
        '<div class="doc-top">' +
          '<span class="doc-ico" aria-hidden="true">' + (DOC_ICON[d.type] || "📄") + "</span>" +
          '<span class="doc-name">' + esc(d.name) + "</span>" +
        "</div>" +
        '<div class="doc-desc">' + esc(d.desc || "") + "</div>" +
        '<div class="doc-foot"><span>' + esc(d.type) + "</span><span>·</span><span>" + esc(d.modified) + " 수정</span>" +
          '<a class="doc-link" href="' + esc(d.url) + '" target="_blank" rel="noopener noreferrer">드라이브에서 열기 ↗</a>' +
        "</div>" +
      "</article>";
    }).join("");

    var local = (DATA.localDocs || []).map(function (d) {
      return '<article class="doc">' +
        '<div class="doc-top">' +
          '<span class="doc-ico" aria-hidden="true">' + (DOC_ICON[d.kind] || "📁") + "</span>" +
          '<span class="doc-name">' + esc(d.name) + "</span>" +
          chip(d.status, STATUS_TONE[d.status] || "plain") +
        "</div>" +
        '<div class="doc-desc">' + esc(d.desc || "") + "</div>" +
        '<div class="doc-foot">' +
          '<span>' + esc(d.kind) + "</span><span>·</span><span>" + esc(d.updated) + "</span>" +
          (d.path ? '<span class="path" title="' + esc(d.path) + '">' + esc(d.path) + "</span>" : "") +
        "</div>" +
      "</article>";
    }).join("");

    return '<section class="card" style="margin-bottom:14px">' +
        '<div class="card-head"><h2>구글 드라이브 자료</h2><span class="chip plain">' + (DATA.driveDocs || []).length + "건</span></div>" +
        '<p class="card-sub">열려면 대표님 구글 계정으로 로그인해야 합니다.</p>' +
        '<div class="doc-grid">' + drive + "</div>" +
      "</section>" +
      '<section class="card">' +
        '<div class="card-head"><h2>내 작업 폴더 산출물</h2><span class="chip plain">' + (DATA.localDocs || []).length + "건</span></div>" +
        '<p class="card-sub">아직 웹에 올리지 않은 파일이라, 링크 대신 작업 폴더 위치만 적었습니다.</p>' +
        '<div class="doc-grid">' + local + "</div>" +
      "</section>" +
      '<p class="hint">접속 정보나 계정이 담긴 자료는 보안상 이 화면에서 다루지 않습니다.</p>';
  }

  /* -------------------------------------------------- 단가 */
  function priceRows() {
    var rows = state.priceTab === "2026" ? (DATA.products2026 || []) : (DATA.products2027 || []);
    var q = state.priceQuery.trim().toLowerCase();
    return rows.filter(function (r) {
      if (state.priceTab !== "2026" && state.priceCat !== "전체" && r.category !== state.priceCat) return false;
      if (!q) return true;
      return (r.name + " " + (r.spec || "") + " " + (r.category || "")).toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderPriceTable() {
    var rows = priceRows();
    if (!rows.length) return '<div class="empty">조건에 맞는 품목이 없어요.</div>';
    var body = rows.map(function (r) {
      var margin = (r.sale != null) ? r.sale - r.supply : null;
      var rate = (r.sale) ? (margin / r.sale * 100) : null;
      var note = r.note || (r.sale == null ? "판매가 미정" : (r.basis || ""));
      return "<tr>" +
        '<td class="name">' + esc(r.name) + "</td>" +
        '<td class="dim">' + esc(r.spec || "—") + "</td>" +
        "<td>" + won(r.supply) + "</td>" +
        '<td class="dim">' + won(r.sale) + "</td>" +
        "<td>" + (margin == null ? "—" : won(margin)) + "</td>" +
        '<td class="rate">' + (rate == null ? "—" : "<b>" + (Math.round(rate * 10) / 10) + "%</b>") + "</td>" +
        '<td class="dim">' + esc(note) + "</td>" +
        "</tr>";
    }).join("");

    var rates = rows.map(function (r) { return (r.sale) ? (r.sale - r.supply) / r.sale * 100 : null; })
      .filter(function (v) { return v != null; });
    var avg = rates.length ? Math.round(rates.reduce(function (a, b) { return a + b; }, 0) / rates.length * 10) / 10 : null;

    return '<div class="table-wrap"><table class="price">' +
        "<thead><tr><th>품목</th><th>규격</th><th>공급가</th><th>판매가</th><th>마진</th><th>마진율</th><th>비고</th></tr></thead>" +
        "<tbody>" + body + "</tbody></table></div>" +
        '<div class="price-foot"><span>표시 <b>' + rows.length + "건</b></span>" +
        (avg == null ? "" : "<span>평균 마진율 <b>" + avg + "%</b></span>") +
        "<span>단위: 원 · 부가세 문구는 확인 중</span></div>";
  }

  function renderPrice() {
    var cats = ["전체"];
    (DATA.products2027 || []).forEach(function (r) {
      if (cats.indexOf(r.category) < 0) cats.push(r.category);
    });
    var catBtns = cats.map(function (c) {
      return '<button class="cat" type="button" data-cat="' + esc(c) + '" aria-pressed="' + (state.priceCat === c) + '">' + esc(c) + "</button>";
    }).join("");

    var policy = (DATA.pricePolicy.rules || []).map(function (r) {
      return '<div class="policy-item"><dt>' + esc(r.label) + "</dt><dd>" + esc(r.value) + "</dd></div>";
    }).join("");
    var pending = (DATA.pricePolicy.pending || []).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("");

    return '<div class="segmented" role="group" aria-label="단가표 고르기">' +
        '<button type="button" data-tab="2027" aria-pressed="' + (state.priceTab === "2027") + '">2027년 공급가표</button>' +
        '<button type="button" data-tab="2026" aria-pressed="' + (state.priceTab === "2026") + '">2026년 고구마 단가표</button>' +
      "</div>" +
      '<div class="price-bar">' +
        '<label class="search">🔎<input type="search" id="priceSearch" placeholder="품목·규격 검색 (예: 키위, 30포)" value="' + esc(state.priceQuery) + '" aria-label="품목 검색"></label>' +
      "</div>" +
      (state.priceTab === "2027" ? '<div class="cats" role="group" aria-label="품목 분류">' + catBtns + "</div>" : "") +
      '<div id="priceTable" style="margin-top:12px">' + renderPriceTable() + "</div>" +
      '<div class="grid-2" style="margin-top:14px">' +
        '<section class="card">' +
          '<div class="card-head"><h2>가격 기준</h2></div>' +
          '<dl class="policy">' + policy + "</dl>" +
        "</section>" +
        '<section class="card">' +
          '<div class="card-head"><h2>확인 대기</h2></div>' +
          '<ul class="plain">' + pending + "</ul>" +
        "</section>" +
      "</div>";
  }

  /* -------------------------------------------------- 자동 업데이트 */
  function renderSystem() {
    var a = DATA.automation;
    var S_TAG = { connected: ["연결됨", ""], pending: ["손 필요", "review"], planned: ["예정", "idea"] };
    var sources = (a.sources || []).map(function (s) {
      var tag = S_TAG[s.status] || ["—", "plain"];
      return '<div class="status-row">' +
        '<span class="s-dot ' + esc(s.status) + '" aria-hidden="true"></span>' +
        '<div class="status-main"><div class="status-name">' + esc(s.name) + "</div>" +
          '<div class="status-detail">' + esc(s.detail) + "</div></div>" +
        '<span class="status-tag">' + chip(tag[0], tag[1]) + "</span>" +
        "</div>";
    }).join("");

    var steps = (a.steps || []).map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("");
    var excluded = (a.excluded || []).map(function (x) { return chip(x, "plain"); }).join(" ");

    return '<div class="grid-2">' +
        '<section class="card">' +
          '<div class="card-head"><h2>지금 상태</h2></div>' +
          '<dl class="kv">' +
            "<dt>마지막 갱신</dt><dd>" + esc(DATA.meta.lastUpdatedLabel) + "</dd>" +
            "<dt>다음 갱신</dt><dd>" + esc(a.nextRunLabel) + "</dd>" +
            "<dt>주기</dt><dd>" + esc(a.cadence) + "</dd>" +
            "<dt>데이터 파일</dt><dd><span class=\"path\">data.json</span></dd>" +
          "</dl>" +
        "</section>" +
        '<section class="card">' +
          '<div class="card-head"><h2>연결된 곳</h2></div>' +
          '<div class="status-list">' + sources + "</div>" +
        "</section>" +
      "</div>" +
      '<section class="card" style="margin-top:14px">' +
        '<div class="card-head"><h2>갱신 방식</h2></div>' +
        '<ol class="steps">' + steps + "</ol>" +
      "</section>" +
      '<section class="card" style="margin-top:14px">' +
        '<div class="card-head"><h2>넣지 않은 것</h2></div>' +
        '<p class="card-sub">이 화면은 공개 저장소에 올라가는 것을 전제로, 아래 항목은 처음부터 담지 않았습니다.</p>' +
        "<div>" + excluded + "</div>" +
        '<p class="note" style="margin-top:12px">' + esc(DATA.meta.visibilityNote) + "</p>" +
      "</section>" +
      '<section class="card" style="margin-top:14px">' +
        '<div class="card-head"><h2>PIN 바꾸기</h2></div>' +
        '<p class="card-sub">지금은 임시 번호입니다. 새 번호로 바꾸면 이 브라우저에 저장됩니다.</p>' +
        '<form id="pinForm" class="pin-form" autocomplete="off">' +
          '<div class="field"><label for="pinOld">지금 PIN</label><input id="pinOld" inputmode="numeric" maxlength="4" pattern="[0-9]{4}" placeholder="••••"></div>' +
          '<div class="field"><label for="pinNew">새 PIN</label><input id="pinNew" inputmode="numeric" maxlength="4" pattern="[0-9]{4}" placeholder="••••"></div>' +
          '<button class="btn primary" type="submit">바꾸기</button>' +
        "</form>" +
        '<p class="hint" id="pinMsg"></p>' +
        '<p class="hint">모든 기기와 배포본에 같은 번호를 쓰려면 <span class="path">data.json</span>의 <span class="path">meta.pin.hash</span>를 새 번호로 바꿔 다시 올리면 됩니다.</p>' +
      "</section>";
  }

  /* -------------------------------------------------- 렌더 */
  var RENDERERS = {
    home: renderHome,
    calendar: renderCalendar,
    docs: renderDocs,
    price: renderPrice,
    system: renderSystem
  };

  function go(route, opts) {
    if (!ROUTES[route]) route = "home";
    state.route = route;
    if (!(opts && opts.silentHash)) {
      var target = "#" + route;
      if (window.location.hash !== target) {
        try { history.replaceState(null, "", target); } catch (e) { window.location.hash = route; }
      }
    }
    $$(".nav-item").forEach(function (b) {
      if (b.getAttribute("data-route") === route) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    $("#pageTitle").textContent = ROUTES[route].title;
    $("#pageSub").textContent = ROUTES[route].sub;
    $("#view").innerHTML = (RENDERERS[route] || renderHome)();
    if (!(opts && opts.scroll === false)) window.scrollTo({ top: 0, behavior: "auto" });
    if (route === "price") bindPrice();
    if (route === "system") bindPin();
  }

  function bindPrice() {
    $$(".segmented button").forEach(function (b) {
      b.addEventListener("click", function () {
        state.priceTab = b.getAttribute("data-tab");
        state.priceCat = "전체";
        go("price", { silentHash: true, scroll: false });
      });
    });
    $$(".cat").forEach(function (b) {
      b.addEventListener("click", function () {
        state.priceCat = b.getAttribute("data-cat");
        go("price", { silentHash: true, scroll: false });
      });
    });
    var search = $("#priceSearch");
    if (search) {
      search.addEventListener("input", function () {
        state.priceQuery = search.value;
        var box = $("#priceTable");
        if (box) box.innerHTML = renderPriceTable();
      });
    }
  }

  function bindPin() {
    var form = $("#pinForm");
    if (!form) return;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var oldPin = ($("#pinOld").value || "").trim();
      var newPin = ($("#pinNew").value || "").trim();
      var msg = $("#pinMsg");
      function say(text, cls) { msg.textContent = text; msg.className = "hint " + (cls || ""); }
      if (!/^\d{4}$/.test(newPin)) return say("새 PIN은 숫자 4자리로 정해 주세요.", "err");
      if (ctHash(DATA.meta.pin.salt + "|" + oldPin + "|kim") !== currentPinHash()) {
        return say("지금 PIN이 맞지 않습니다.", "err");
      }
      try {
        localStorage.setItem("ct_pin_hash", ctHash(DATA.meta.pin.salt + "|" + newPin + "|kim"));
        say("이 브라우저에 새 PIN을 저장했습니다. 배포본에도 적용하려면 data.json도 함께 바꿔 주세요.", "ok");
        form.reset();
      } catch (e) {
        say("이 브라우저에 저장하지 못했습니다. (저장 공간이 막혀 있어요)", "err");
      }
    });
  }

  /* -------------------------------------------------- 테마 */
  function paintTheme() {
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    $$("#themeBtn, #themeBtnM").forEach(function (b) {
      b.textContent = dark ? "☀️" : "🌙";
      b.setAttribute("aria-label", dark ? "밝은 화면으로 바꾸기" : "어두운 화면으로 바꾸기");
    });
  }
  function toggleTheme() {
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    document.documentElement.setAttribute("data-theme", dark ? "light" : "dark");
    try { localStorage.setItem("ct-theme", dark ? "light" : "dark"); } catch (e) {}
    paintTheme();
  }

  /* -------------------------------------------------- 시작 */
  function bindGlobal() {
    document.addEventListener("click", function (ev) {
      var el = ev.target && ev.target.closest ? ev.target.closest("[data-route]") : null;
      if (el) {
        ev.preventDefault();
        go(el.getAttribute("data-route"));
      }
    });

    $("#themeBtn").addEventListener("click", toggleTheme);
    $("#themeBtnM").addEventListener("click", toggleTheme);

    var keypad = $("#keypad");
    if (keypad) {
      keypad.addEventListener("click", function (ev) {
        var btn = ev.target.closest("button[data-key]");
        if (btn) pressKey(btn.getAttribute("data-key"));
      });
    }
    var del = $("#keyDel");
    if (del) {
      del.addEventListener("click", function () {
        entry = entry.slice(0, -1);
        paintDots();
        lockMessage("");
      });
    }
    document.addEventListener("keydown", function (ev) {
      if (document.documentElement.classList.contains("is-unlocked")) return;
      if (/^[0-9]$/.test(ev.key)) { pressKey(ev.key); ev.preventDefault(); }
      else if (ev.key === "Backspace") {
        entry = entry.slice(0, -1); paintDots(); lockMessage(""); ev.preventDefault();
      }
    });

    window.addEventListener("hashchange", function () {
      var r = (window.location.hash || "").replace(/^#/, "");
      if (r && r !== state.route) go(r, { silentHash: true });
    });
  }

  function fillStatic() {
    var m = DATA.meta;
    document.title = m.siteTitle;
    if ($("#brandMain")) $("#brandMain").textContent = m.brandMain;
    if ($("#brandSub")) $("#brandSub").textContent = m.brandSub;
    if ($("#brandMainM")) $("#brandMainM").textContent = m.brandMain;
    if ($("#brandSubM")) $("#brandSubM").textContent = m.brandSub;
    if ($("#stampText")) $("#stampText").textContent = m.lastUpdatedLabel + " 갱신";
    if ($("#footStamp")) $("#footStamp").textContent = m.lastUpdatedLabel;
    if ($("#sideUpdated")) $("#sideUpdated").textContent = m.lastUpdatedLabel;
    var upcoming = (DATA.events || []).filter(function (e) { return !isPast(e); }).length;
    if ($("#badgeEvents")) $("#badgeEvents").textContent = String(upcoming);
    if ($("#badgeDocs")) $("#badgeDocs").textContent = String((DATA.driveDocs || []).length + (DATA.localDocs || []).length);
  }

  function fail(message) {
    var view = $("#view");
    if (!view) return;
    view.innerHTML = '<section class="card"><div class="card-head"><h2>데이터를 읽지 못했습니다</h2></div>' +
      '<p class="card-sub">' + esc(message) + "</p>" +
      '<p class="hint">data.json 파일이 같은 폴더에 있는지 확인하거나, 폴더에서 <span class="path">python3 -m http.server</span>로 열어 주세요.</p></section>';
  }

  function start() {
    paintTheme();
    if (!document.documentElement.classList.contains("is-unlocked")) {
      document.body.classList.add("is-locked");
    }
    loadData().then(function (data) {
      DATA = data;
      fillStatic();
      if ($("#lockHint") && data.meta.pin && data.meta.pin.hint) $("#lockHint").textContent = data.meta.pin.hint;
      if ($("#lockBrand")) $("#lockBrand").textContent = data.meta.brandMain;
      var r = (window.location.hash || "").replace(/^#/, "");
      go(ROUTES[r] ? r : "home", { silentHash: !r });
      bindGlobal();
    }).catch(function (err) {
      document.documentElement.classList.add("is-unlocked");
      document.body.classList.remove("is-locked");
      bindGlobal();
      paintTheme();
      fail("data.json 을 불러오지 못했어요. (" + (err && err.message ? err.message : "알 수 없는 오류") + ")");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
