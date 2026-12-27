/* screen-spec 뷰어 스크립트. #ss-data를 읽어 클래스·hidden·textContent만 바꾼다(마크업을 새로 만들지 않는다). */
(function () {
  "use strict";
  var node = document.getElementById("ss-data");
  if (!node) { return; }
  var data = JSON.parse(node.textContent);
  var body = document.body;
  var DEVICE_CLASSES = { phone: "device-phone", small: "device-small", tablet: "device-tablet", font200: "font-200", dark: "dark" };
  var ZOOM_MIN = 25, ZOOM_MAX = 400, ZOOM_STEP = 10;
  var FIT_MIN = 50, FIT_MAX = 100, DRAG_SLOP = 4;   // 맞춤 배율 범위, 드래그로 보는 최소 이동(px)

  function stateIds(selector) {
    return Array.prototype.map.call(document.querySelectorAll(selector), function (w) { return w.getAttribute("data-state"); });
  }
  var states = stateIds('.ss-row[data-row="after"] .ss-cell:not(.is-missing)');   // 지금 버전 상태
  var compareStates = stateIds('.ss-row[data-row="after"] .ss-cell');             // 비교 모드: 직전 버전에만 있는 상태도 탭이 있다
  var cells = document.querySelectorAll(".ss-cell");    // 캔버스 칸: 행(버전)마다 상태 하나씩. 두 행의 같은 열은 가로 위치가 같다
  var rows = document.querySelectorAll(".ss-row");      // 캔버스 행: after(지금 버전), 비교할 수 있으면 before(직전 버전)
  var legend = document.querySelector(".ss-legend");
  var frame = document.querySelector(".ss-frames") || document.querySelector(".ss-frame");   // 확대 대상: 모든 행
  var scaler = document.querySelector(".ss-scaler");
  var stage = document.querySelector(".ss-stage");
  var center = document.querySelector(".ss-center");
  var allLayerRows = document.querySelectorAll(".ss-layer");
  var layerRows = document.querySelectorAll(".ss-layer:not(.is-removed)");   // 지금 버전 줄(키보드 이동 대상)
  var removedRows = document.querySelectorAll(".ss-layer.is-removed");       // 삭제된 요소 줄. 옛 위치에 있고 비교 모드에서만 보인다
  var propsBody = document.querySelector('[data-panel-body="props"]');
  var historyBody = document.querySelector('[data-panel-body="history"]');
  var labels = {};
  if (propsBody) { try { labels = JSON.parse(propsBody.getAttribute("data-labels") || "{}"); } catch (e) { labels = {}; } }
  var overlayKinds = {};
  if (propsBody) { try { overlayKinds = JSON.parse(propsBody.getAttribute("data-overlay-kinds") || "{}"); } catch (e) { overlayKinds = {}; } }

  var current = null;   // 현재 상태 ID
  var selected = null;  // 선택한 요소 ID. null이면 화면
  var zoom = 100;
  var mode = "inspect"; // inspect | compare. 해시 #compare/<상태>면 비교
  var COMPARE_PREFIX = "compare/";
  var cmp = data.compare && data.compare.available === true ? data.compare : null;
  var cmpOnly = body.getAttribute("data-mode") === "compare";   // 비교 전용 페이지(.diff.html): 해시 없이도 비교 모드, 검사 모드 없음
  var diffById = {};
  if (cmp) { (cmp.diff.elements || []).forEach(function (e) { diffById[e.id] = e; }); }
  var DIFF_CLASSES = ["d-add", "d-mod", "d-mov", "d-del", "d-warn"];

  function each(list, fn) { Array.prototype.forEach.call(list, fn); }
  function cellOf(id) {
    // 보이는 행의 칸 중 첫 칸. 두 행의 같은 열은 가로 위치가 같아 어느 행이든 스크롤·맞춤에 쓸 수 있다
    return Array.prototype.filter.call(cells, function (c) { return c.getAttribute("data-state") === id && !c.closest(".ss-row").hidden; })[0] || null;
  }
  function revealCell(id) {
    // 브라우저 기본 스크롤(요소 보이기)은 overflow:hidden인 .ss-center까지 움직여 칩 줄을 가린다. 캔버스를 가로로만, 칸이 밖에 있을 때만 옮긴다
    var c = cellOf(id);
    if (!c || !stage || c.hidden) { return; }
    var r = c.getBoundingClientRect(), s = stage.getBoundingClientRect();
    var right = s.left + stage.clientLeft + stage.clientWidth;   // 세로 스크롤바 폭을 뺀 보이는 영역 끝
    if (r.left < s.left) { stage.scrollLeft += r.left - s.left - 12; }
    else if (r.right > right) { stage.scrollLeft += Math.min(r.right - right + 12, r.left - s.left - 12); }
  }
  function elNodes(id) {
    return Array.prototype.filter.call(document.querySelectorAll(".ss-el, .ss-layer[data-el]"), function (n) { return n.getAttribute("data-el") === id; });
  }
  function make(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (text !== undefined && text !== null) { n.textContent = text; }
    return n;
  }
  function show(value) {
    if (value === null || value === undefined) { return "-"; }
    if (typeof value === "string") { return value; }
    if (typeof value === "number" || typeof value === "boolean") { return String(value); }
    if (Array.isArray(value)) { return value.map(show).join(", "); }
    return Object.keys(value).map(function (k) { return k + ": " + show(value[k]); }).join(" / ");
  }

  /* 해시: #<상태>(검사) 또는 #compare/<상태>(비교). 상태 ID에는 "/"가 없다 */
  function readHash() {
    var raw;
    try { raw = decodeURIComponent(location.hash.replace(/^#/, "")); } catch (e) { raw = ""; }
    var m = "inspect";
    if (raw.indexOf(COMPARE_PREFIX) === 0) {
      raw = raw.slice(COMPARE_PREFIX.length);
      if (cmp) { m = "compare"; }
    }
    if (cmpOnly && cmp) { m = "compare"; }
    var pool = m === "compare" ? compareStates : states;
    return { mode: m, state: pool.indexOf(raw) >= 0 ? raw : (data.default_state || states[0] || null) };
  }
  function hashFor(m, id) { return (m === "compare" ? COMPARE_PREFIX : "") + (id || ""); }
  function go(m, id) {
    var h = hashFor(m, id);
    if (location.hash.replace(/^#/, "") === h) { applyHash(); } else { location.hash = h; }
  }
  var fitted = {};   // 모드마다 처음 들어갈 때 한 번만 맞춘다. 창 크기가 바뀌어도 배율을 바꾸지 않는다
  function applyHash() {
    var h = readHash();
    applyMode(h.mode);
    applyState(h.state);
    if (!fitted[mode]) { fitted[mode] = true; fit(); }
    // 해시가 이미 있을 때만, 검사 모드에서 알 수 없는 상태·남은 compare/ 접두를 현재 상태로 다듬는다. 해시 없는 첫 진입은 그대로 둔다
    if (!cmpOnly && location.hash) {
      var want = hashFor(mode, current), have;
      try { have = decodeURIComponent(location.hash.replace(/^#/, "")); } catch (e) { have = null; }
      if (have !== want && window.history && history.replaceState) {
        try { history.replaceState(null, "", "#" + (mode === "compare" ? COMPARE_PREFIX : "") + encodeURIComponent(current || "")); } catch (e) { /* 주소를 못 바꾸는 환경에서는 그대로 둔다 */ }
      }
    }
  }

  /* 상태 전이 섹션에서 현재 상태가 가려졌으면 보일 만큼만 옮긴다. 섹션 본문만 움직이고 왼쪽 열 전체는 그대로 둔다.
     상태를 적용할 때와 가려졌던 섹션이 보일 때만 부른다. 창 크기가 바뀔 때는 부르지 않는다(사용자가 스크롤해 둔 위치를 지킨다) */
  var REVEAL_GAP = 8;   // 노드 둘레에 남기는 틈(px)
  function revealState() {
    var box = document.getElementById("ss-panel-states");
    var node = document.querySelector(".ss-node.is-current");
    if (!box || !node || !box.clientHeight) { return; }   // 접혔거나 좁은 창에서 감춰져 있다
    var b = box.getBoundingClientRect(), n = node.getBoundingClientRect();
    if (n.top < b.top) { box.scrollTop -= b.top - n.top + REVEAL_GAP; }
    else if (n.bottom > b.bottom) { box.scrollTop += n.bottom - b.bottom + REVEAL_GAP; }
  }

  /* 상태 전환 */
  function applyState(id) {
    current = id;
    // 비교 모드: 두 행의 모든 칸(빈칸 포함). 검사 모드: 지금 버전 칸만(as-is 행은 applyMode가 감춘다)
    each(cells, function (c) {
      c.classList.toggle("is-current", c.getAttribute("data-state") === id);
      c.hidden = mode !== "compare" && c.classList.contains("is-missing");
    });
    each(document.querySelectorAll(".ss-center .ss-tab[data-state]"), function (t) { t.classList.toggle("is-active", t.getAttribute("data-state") === id); });
    each(document.querySelectorAll(".ss-node[data-state]"), function (n) { n.classList.toggle("is-current", n.getAttribute("data-state") === id); });
    var vis = (data.visibility || {})[id] || {};
    each(layerRows, function (row) {
      var eid = row.getAttribute("data-el");
      if (eid) { row.classList.toggle("is-dim", vis[eid] === "hidden"); }
    });
    var oldVis = cmp ? (cmp.before.visibility || {})[id] || {} : {};
    each(removedRows, function (row) {
      var eid = row.getAttribute("data-el");
      if (eid) { row.classList.toggle("is-dim", oldVis[eid] === "hidden"); }
    });
    renderProps();
    setZoom(zoom);
    revealCell(id);
    revealState();
  }
  function gotoState(id) { go(mode, id); }
  function pickCell(target) {
    // 칸 안을 누르면 그 칸의 열(상태)이 현재 상태가 된다. 비교 모드에서는 as-is 행 칸도 같다
    var c = target.closest(".ss-cell");
    if (c && c.getAttribute("data-state") !== current) { gotoState(c.getAttribute("data-state")); }
  }

  /* 모드 전환. 비교 모드는 직전 버전 행·행 머리·삭제 레이어·범례를 보이고 변경 클래스를 붙인다 */
  function diffClasses(e) {
    if (e.unexplained === true) { return ["d-warn"]; }
    if (e.change === "added") { return ["d-add"]; }
    if (e.change === "removed") { return ["d-del"]; }
    var out = [];
    if (e.props && e.props.length) { out.push("d-mod"); }
    if (e.parent || e.order) { out.push("d-mov"); }
    return out;
  }
  function nodesBy(selector, id) {
    return Array.prototype.filter.call(document.querySelectorAll(selector), function (n) { return n.getAttribute("data-el") === id; });
  }
  function applyMode(m) {
    var was = mode;
    mode = m === "compare" && cmp ? "compare" : "inspect";
    var on = mode === "compare";
    body.classList.toggle("is-compare", on);
    each(document.querySelectorAll(".ss-mode[data-mode]"), function (b) { b.classList.toggle("is-active", b.getAttribute("data-mode") === mode); });
    each(rows, function (r) { if (r.getAttribute("data-row") === "before") { r.hidden = !on; } });
    each(document.querySelectorAll(".ss-row-head"), function (h) { h.hidden = !on; });
    if (legend) { legend.hidden = !on; }
    applyFold();
    each(document.querySelectorAll(".ss-tab.is-removed-state"), function (t) { t.hidden = !on; });
    each(document.querySelectorAll(".ss-el, .ss-layer"), function (n) {
      DIFF_CLASSES.forEach(function (c) { n.classList.remove(c); });
    });
    if (on) {
      Object.keys(diffById).forEach(function (id) {
        var e = diffById[id], cls = diffClasses(e);
        var sel = e.change === "removed" ? ".ss-wire-before .ss-el, .ss-layer.is-removed" : ".ss-wire .ss-el, .ss-layer[data-el]:not(.is-removed)";
        nodesBy(sel, id).forEach(function (n) { cls.forEach(function (c) { n.classList.add(c); }); });
      });
    }
    if (was !== mode) {
      if (selected !== null && !canSelect(selected)) { select(null); } else { renderProps(); renderHistory(); }
    }
  }
  each(document.querySelectorAll(".ss-mode[data-mode]"), function (b) {
    b.addEventListener("click", function () { if (!b.disabled) { go(b.getAttribute("data-mode"), current); } });
  });

  /* 레이어 접기·펼치기 */
  var collapsed = {};
  function parentOf(id) {
    var p = null;
    each(allLayerRows, function (row) { if (row.getAttribute("data-el") === id) { p = row.getAttribute("data-parent"); } });
    return p;
  }
  function rowCollapsed(row) {
    var p = row.getAttribute("data-parent");
    while (p) { if (collapsed[p]) { return true; } p = parentOf(p); }
    return false;
  }
  function applyFold() {
    each(allLayerRows, function (row) {
      row.hidden = (row.classList.contains("is-removed") && mode !== "compare") || rowCollapsed(row);
      var btn = row.querySelector(".ss-fold");
      if (btn) {
        var open = !collapsed[row.getAttribute("data-el")];
        btn.setAttribute("aria-expanded", open ? "true" : "false");
        btn.textContent = open ? "\u25BE" : "\u25B8";
      }
    });
  }
  function expandAncestors(id) {
    var p = parentOf(id), changed = false;
    while (p) { if (collapsed[p]) { collapsed[p] = false; changed = true; } p = parentOf(p); }
    if (changed) { applyFold(); }
  }

  /* 선택. 삭제된 요소는 비교 모드에서만 고를 수 있다 */
  function removedEntry(id) {
    var e = mode === "compare" ? diffById[id] : null;
    return e && e.change === "removed" ? e : null;
  }
  function canSelect(id) { return !!(id && ((data.props && data.props[id]) || removedEntry(id))); }
  function markAncestors(row) {
    // 선택한 줄의 부모 사슬과 화면 줄을 옅게 칠한다(소속이 보이게). 삭제된 요소 줄은 그 줄의 data-chain(직전 버전 사슬)을 쓴다
    each(document.querySelectorAll(".ss-layer.is-ancestor"), function (n) { n.classList.remove("is-ancestor"); });
    if (!row) { return; }
    // data-chain은 JSON 배열이다. 읽지 못하면 data-parent에서 지금 버전 부모를 따라간다
    var chain = row.getAttribute("data-chain");
    var ids = null, p;
    if (chain) {
      try { ids = JSON.parse(chain); } catch (err) { ids = null; }
      if (!Array.isArray(ids)) { ids = null; }
    }
    if (!ids) {
      ids = [];
      p = row.getAttribute("data-parent");
      while (p) { ids.push(p); p = parentOf(p); }
    }
    each(ids, function (id) {
      each(allLayerRows, function (r) { if (r.getAttribute("data-el") === id) { r.classList.add("is-ancestor"); } });
    });
    var screen = document.querySelector(".ss-layer.is-screen");
    if (screen) { screen.classList.add("is-ancestor"); }
  }
  function select(id) {
    selected = canSelect(id) ? id : null;
    each(document.querySelectorAll(".is-selected"), function (n) { n.classList.remove("is-selected"); });
    var screenRow = document.querySelector(".ss-layer.is-screen");
    if (selected === null) {
      if (screenRow) { screenRow.classList.add("is-selected"); }
      markAncestors(null);
    } else {
      expandAncestors(selected);
      elNodes(selected).forEach(function (n) { n.classList.add("is-selected"); });
      var row = document.querySelector(".ss-layer.is-selected");
      markAncestors(row);
      if (row) { row.scrollIntoView({ block: "nearest" }); }
    }
    renderProps();
    renderHistory();
  }

  /* 강조 */
  function hover(id, on) {
    if (!id) { return; }
    elNodes(id).forEach(function (n) { n.classList.toggle("is-hover", on); });
  }
  function hoverId(target) {
    var n = target.closest && target.closest(".ss-el[data-el], .ss-layer[data-el]");
    return n ? n.getAttribute("data-el") : null;
  }
  document.addEventListener("mouseover", function (e) { hover(hoverId(e.target), true); });
  document.addEventListener("mouseout", function (e) { hover(hoverId(e.target), false); });

  document.addEventListener("click", function (e) {
    var t = e.target;
    var sectionBtn = t.closest(".ss-panel-toggle");
    if (sectionBtn) {
      // 왼쪽 열 섹션 접기. 접힘은 저장하지 않는다. 선택·패널 닫기로 넘기지 않는다
      var open = sectionBtn.getAttribute("aria-expanded") === "false";
      sectionBtn.setAttribute("aria-expanded", open ? "true" : "false");
      var sectionBody = document.getElementById(sectionBtn.getAttribute("aria-controls"));
      if (sectionBody) { sectionBody.hidden = !open; }
      if (open && sectionBody && sectionBody.id === "ss-panel-states") { revealState(); }   // 다른 섹션을 펼칠 때는 사용자가 스크롤해 둔 위치를 지킨다
      return;
    }
    var visChip = t.closest(".ss-vis[data-state]");
    if (visChip) { gotoState(visChip.getAttribute("data-state")); return; }
    var chip = t.closest(".ss-chip[data-pick]");
    if (chip) { if (canSelect(chip.getAttribute("data-pick"))) { select(chip.getAttribute("data-pick")); } return; }
    var fold = t.closest(".ss-fold");
    if (fold) {
      var fid = fold.closest(".ss-layer").getAttribute("data-el");
      collapsed[fid] = !collapsed[fid];
      applyFold();
      return;
    }
    var check = t.closest(".ss-check");
    if (check) {
      var kind = check.getAttribute("data-kind"), target = check.getAttribute("data-target");
      if (kind === "element") { select(target); } else if (kind === "state") { gotoState(target); } else { select(null); }
      return;
    }
    var layer = t.closest(".ss-layer");
    if (layer) { select(layer.getAttribute("data-el")); return; }
    var el = t.closest(".ss-wire .ss-el[data-el], .ss-wire-before .ss-el[data-el]");
    if (el) { select(el.getAttribute("data-el")); pickCell(t); return; }
    if (t.closest(".ss-frame, .ss-center")) {
      if (t.closest(".ss-tab, .ss-zoom, .ss-help, .ss-legend, .ss-canvasbar")) { return; }
      // 이름표를 누르면 현재 상태만 바꾸고 선택은 그대로 둔다
      if (t.closest(".ss-frame-label")) { pickCell(t); return; }
      select(null);
      pickCell(t);
    }
  });

  /* 상태 탭·전이도 */
  each(document.querySelectorAll(".ss-center .ss-tab[data-state]"), function (t) {
    t.addEventListener("click", function () { gotoState(t.getAttribute("data-state")); });
  });
  each(document.querySelectorAll(".ss-node[data-state]"), function (n) {
    n.addEventListener("click", function () { gotoState(n.getAttribute("data-state")); });
  });
  window.addEventListener("hashchange", applyHash);

  /* 확대·축소 */
  function panRoom() {
    // 프레임 줄 양옆의 끌 여유: 캔버스 보이는 폭의 절반씩. 내용이 캔버스보다 좁아도 캔버스 두 배 폭을 끌 수 있다
    return stage ? Math.round(stage.clientWidth / 2) : 0;
  }
  function panRoomY() {
    // 위아래 끌 여유: 캔버스 보이는 높이의 절반씩
    return stage ? Math.round(stage.clientHeight / 2) : 0;
  }
  function setZoom(value) {
    zoom = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round(value)));
    if (frame && scaler && stage) {
      // 끌 여유가 바뀐 만큼(창 크기 변경) 스크롤도 옮겨 내용이 화면에서 움직이지 않게 한다
      var rx = panRoom(), ry = panRoomY();
      var dx = rx - (parseInt(scaler.style.paddingLeft, 10) || 0), dy = ry - (parseInt(scaler.style.paddingTop, 10) || 0);
      scaler.style.paddingLeft = scaler.style.paddingRight = rx + "px";
      scaler.style.paddingTop = scaler.style.paddingBottom = ry + "px";
      frame.style.transform = "scale(" + zoom / 100 + ")";
      scaler.style.width = Math.round(frame.offsetWidth * zoom / 100) + "px";
      scaler.style.height = Math.round(frame.offsetHeight * zoom / 100) + "px";
      stage.scrollLeft += dx;
      stage.scrollTop += dy;
    }
    var out = document.querySelector(".ss-zoom output");
    if (out) { out.textContent = zoom + "%"; }
  }
  function fit() {
    // 폭만 맞춘다(프레임은 내용만큼 세로로 늘어나고 세로는 스크롤로 본다). 하한에 걸리면 현재 상태 칸(해시가 없으면 기본 상태)을 왼쪽에 둔다
    if (!frame || !stage) { return; }
    var w = frame.offsetWidth;
    if (!w) { return; }
    var z = (stage.clientWidth - 24) / w * 100;
    setZoom(Math.max(FIT_MIN, Math.min(FIT_MAX, z)));
    var c = z < FIT_MIN ? cellOf(current) : null;
    if (c) { stage.scrollLeft += c.getBoundingClientRect().left - stage.getBoundingClientRect().left - 12; }
    else { stage.scrollLeft = panRoom() + (scaler.clientWidth - 2 * panRoom() - stage.clientWidth) / 2; }
    stage.scrollTop = panRoomY();
  }
  window.addEventListener("resize", function () { setZoom(zoom); });   // 창 크기가 바뀌면 끌 여유만 다시 잰다. 배율은 그대로
  each(document.querySelectorAll("[data-zoom]"), function (b) {
    b.addEventListener("click", function () {
      var k = b.getAttribute("data-zoom");
      if (k === "in") { setZoom(zoom + ZOOM_STEP); } else if (k === "out") { setZoom(zoom - ZOOM_STEP); } else if (k === "fit") { fit(); } else { setZoom(100); }
    });
  });
  if (center) {
    center.addEventListener("wheel", function (e) {
      if (!(e.ctrlKey || e.metaKey)) { return; }
      e.preventDefault();
      setZoom(zoom - Math.sign(e.deltaY) * ZOOM_STEP);
    }, { passive: false });
  }

  /* 이동: 빈 캔버스 드래그, Space+드래그. 마우스만 다룬다(터치는 브라우저 기본 동작) */
  var pan = null, swallowClick = false;
  if (stage) {
    stage.addEventListener("pointerdown", function (e) {
      pan = null;   // 뗀 이벤트를 놓쳐 남은 이동은 버린다
      swallowClick = false;
      if (e.pointerType === "touch" || e.button !== 0) { return; }
      if (e.target === stage && (e.offsetX >= stage.clientWidth || e.offsetY >= stage.clientHeight)) { return; }   // 스크롤바
      if (!body.classList.contains("is-space") && e.target.closest(".ss-frame")) { return; }
      pan = { id: e.pointerId, x: e.clientX, y: e.clientY, left: stage.scrollLeft, top: stage.scrollTop, moving: false };
    });
    stage.addEventListener("pointermove", function (e) {
      if (!pan || e.pointerId !== pan.id) { return; }
      if ((e.buttons & 1) === 0) { endPan(e); return; }   // 버튼을 캔버스 밖에서 뗐거나 창을 바꿨다
      var dx = e.clientX - pan.x, dy = e.clientY - pan.y;
      if (!pan.moving) {
        if (Math.abs(dx) <= DRAG_SLOP && Math.abs(dy) <= DRAG_SLOP) { return; }
        pan.moving = true;
        stage.setPointerCapture(e.pointerId);
        stage.classList.add("is-panning");
      }
      stage.scrollLeft = pan.left - dx;
      stage.scrollTop = pan.top - dy;
    });
    var endPan = function (e) {
      if (!pan || e.pointerId !== pan.id) { return; }
      if (pan.moving) { swallowClick = true; stage.classList.remove("is-panning"); }
      pan = null;
    };
    stage.addEventListener("pointerup", endPan);
    stage.addEventListener("pointercancel", endPan);
    // 드래그 끝의 클릭은 선택으로 보지 않는다
    stage.addEventListener("click", function (e) {
      if (swallowClick) { swallowClick = false; e.stopPropagation(); e.preventDefault(); }
    }, true);
  }
  document.addEventListener("keydown", function (e) {
    var tag = e.target && e.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") { return; }
    // Space는 마우스가 캔버스 위에 있을 때만 이동에 쓴다. 패널 위에서는 브라우저 기본 동작(스크롤)
    if (!stage || !stage.matches(":hover")) { return; }
    if (e.key === " ") { e.preventDefault(); body.classList.add("is-space"); }
  });
  // 포커스가 남은 버튼이 Space를 뗄 때 눌리지 않게 막는다
  document.addEventListener("keyup", function (e) {
    if (e.key !== " " || !body.classList.contains("is-space")) { return; }
    e.preventDefault();
    body.classList.remove("is-space");
  });
  window.addEventListener("blur", function () { body.classList.remove("is-space"); });

  /* 키보드 */
  function visibleRows() {
    var vis = (data.visibility || {})[current] || {};
    return Array.prototype.filter.call(layerRows, function (row) {
      var eid = row.getAttribute("data-el");
      return !row.hidden && (!eid || vis[eid] !== "hidden");
    });
  }
  document.addEventListener("keydown", function (e) {
    // 패널이 열려 있으면 포커스가 어디 있든 Esc는 패널만 닫는다(상단 막대 체크박스·select 포함)
    if (e.key === "Escape" && panelsOpen()) { closePanels(true); return; }
    var tag = e.target && e.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") { return; }
    if (e.ctrlKey || e.metaKey) {
      if (e.key === "=" || e.key === "+") { e.preventDefault(); setZoom(zoom + ZOOM_STEP); }
      else if (e.key === "-") { e.preventDefault(); setZoom(zoom - ZOOM_STEP); }
      else if (e.key === "0") { e.preventDefault(); setZoom(100); }
      return;
    }
    if (e.key === "Escape") { if (panelsOpen()) { closePanels(true); } else { select(null); } }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      // 스크롤되는 상태 전이·검사 본문에 포커스가 있으면 브라우저 기본 동작(스크롤)에 맡긴다
      if (e.target.matches && e.target.matches(".ss-panel-body:not(#ss-panel-layers)")) { return; }
      var rows = visibleRows();
      var at = rows.indexOf(document.querySelector(".ss-layer.is-selected"));
      var next = rows[Math.max(0, Math.min(rows.length - 1, at + (e.key === "ArrowDown" ? 1 : -1)))];
      if (next) { e.preventDefault(); select(next.getAttribute("data-el")); }
    }
  });

  /* 상단 막대 */
  // 좁은 창(1100px 미만)에서 접힌 좌우 패널을 캔버스 위에 겹쳐 연다. 배율은 건드리지 않는다
  var panelsBtn = document.getElementById("ss-panels");
  function panelsOpen() { return body.classList.contains("is-panels-open"); }
  function closePanels(focusButton) {
    body.classList.remove("is-panels-open");
    if (panelsBtn) {
      panelsBtn.setAttribute("aria-expanded", "false");
      if (focusButton) { panelsBtn.focus(); }
    }
  }
  if (panelsBtn) {
    panelsBtn.addEventListener("click", function () {
      var open = body.classList.toggle("is-panels-open");
      panelsBtn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) { revealState(); }
    });
  }
  // 창이 넓어지면 겹쳐 연 패널을 닫는다. resize 리스너(setZoom)와 따로 둔다
  var narrowMq = window.matchMedia ? window.matchMedia("(max-width: 1099px)") : null;
  if (narrowMq) {
    var onNarrowChange = function (e) { if (!e.matches) { closePanels(false); revealState(); } };
    if (narrowMq.addEventListener) { narrowMq.addEventListener("change", onNarrowChange); }
    else if (narrowMq.addListener) { narrowMq.addListener(onNarrowChange); }
  }
  // 패널이 열린 동안 캔버스를 누르면 패널만 닫고 그 클릭은 삼킨다. 상단 막대와 패널 안은 그대로 통과
  document.addEventListener("click", function (e) {
    if (!panelsOpen()) { return; }
    var t = e.target;
    if (t.closest && t.closest(".ss-center")) {
      closePanels(false);
      swallowClick = false;   // 이 클릭이 .ss-stage 처리기에 닿지 않으므로 드래그가 남긴 삼킴 표시를 여기서 지운다
      e.stopPropagation();
      e.preventDefault();
    }
  }, true);
  var device = document.getElementById("ss-device");
  if (device) {
    device.addEventListener("change", function () {
      Object.keys(DEVICE_CLASSES).forEach(function (k) { body.classList.remove(DEVICE_CLASSES[k]); });
      body.classList.add(DEVICE_CLASSES[device.value] || DEVICE_CLASSES.phone);
      setZoom(zoom);
    });
  }
  function bindToggle(id, cls) {
    var box = document.getElementById(id);
    if (box) { box.addEventListener("change", function () { body.classList.toggle(cls, box.checked); }); }
  }
  bindToggle("ss-pin", "show-ids");
  bindToggle("ss-show-hidden", "show-hidden");
  var hiddenBox = document.getElementById("ss-show-hidden");
  if (hiddenBox) { hiddenBox.addEventListener("change", function () { setZoom(zoom); }); }

  /* 오른쪽 탭 */
  function openTab(name) {
    each(document.querySelectorAll(".ss-right [data-tab]"), function (t) { t.classList.toggle("is-active", t.getAttribute("data-tab") === name); });
    each(document.querySelectorAll(".ss-right .ss-tabpanel"), function (p) { p.hidden = p.getAttribute("data-panel") !== name; });
  }
  each(document.querySelectorAll(".ss-right [data-tab]"), function (t) {
    t.addEventListener("click", function () { openTab(t.getAttribute("data-tab")); });
  });

  /* 속성 패널. 섹션 표의 줄마다 제목과 draw(box, ctx)가 있다. draw가 아무것도 넣지 않으면 섹션을 그리지 않는다 */
  function row(parent, key, value, cls) {
    var r = make("div", "ss-prop-row" + (cls ? " " + cls : ""));
    r.appendChild(make("span", "ss-prop-key", key));
    var v = make("span", "ss-prop-val");
    if (value instanceof Node) { v.appendChild(value); } else { v.textContent = show(value); }
    r.appendChild(v);
    parent.appendChild(r);
  }
  function chip(text, pick, cls) {
    var c = make("button", "ss-chip" + (cls ? " " + cls : ""), text);
    c.type = "button";
    if (pick) { c.setAttribute("data-pick", pick); }
    return c;
  }
  function empty(v) {
    if (v === null || v === undefined || v === "") { return true; }
    if (Array.isArray(v)) { return v.length === 0; }
    return typeof v === "object" && Object.keys(v).length === 0;
  }
  function checkRows(box, kind, target) {
    var items = ((data.checks || {}).items || []).filter(function (c) {
      return c.kind === kind && (kind === "screen" || c.target === target);
    });
    items.forEach(function (c) {
      row(box, (c.passed ? "✓ " : "⚠ ") + c.rule, c.passed ? c.title : c.message,
        "ss-check-row " + (c.passed ? "is-pass" : "is-fail"));
    });
  }
  var CHANGE = { added: "추가", removed: "삭제", changed: "변경" };
  function where(id) { return id === null || id === undefined ? "화면" : id; }
  function reasonRows(box, e) {
    if (e.reasons && e.reasons.length) {
      e.reasons.forEach(function (r) { row(box, "이유", r.version + " " + r.sign + " " + r.text, "ss-reason"); });
    } else if (e.unexplained === true) {
      row(box, "이유", "이력에 없는 변경", "ss-reason is-warn");
    } else {
      row(box, "이유", "판정 불가(개정 이력을 쓸 수 없음)", "ss-reason");
    }
  }
  function compareRows(box, id) {
    if (mode !== "compare") { return; }
    var dv = cmp.diff;
    if (id === null) {
      var sm = dv.summary || {};
      row(box, "버전", (dv.from || {}).version + " → " + (dv.to || {}).version);
      row(box, "요약", "추가 " + sm.added + " · 삭제 " + sm.removed + " · 변경 " + sm.changed + " · 위치 " + sm.moved + " · 이유 없음 " + sm.unexplained);
      if (dv.history && dv.history.available === false) { row(box, "이력", "판정 불가: " + show(dv.history.error), "ss-reason is-warn"); }
      (dv.states || []).forEach(function (st) {
        row(box, "상태 " + st.id, CHANGE[st.change] + (st.fields && st.fields.length ? " (" + st.fields.join(", ") + ")" : ""),
          st.unexplained === true ? "ss-reason is-warn" : "");
      });
      (dv.flow || []).forEach(function (f) {
        row(box, f.id === "entry" ? "진입" : "다음 화면", CHANGE[f.change], f.unexplained === true ? "ss-reason is-warn" : "");
      });
      return;
    }
    var e = diffById[id];
    if (!e) { row(box, "변경", "바뀌지 않음"); return; }
    row(box, "변경", CHANGE[e.change] || e.change);
    if (e.props && e.props.length) { row(box, "바뀐 필드", e.props.join(", ")); }
    if (e.parent) { row(box, "부모", where(e.parent.from) + " → " + where(e.parent.to)); }
    if (e.order) { row(box, "순서", where(e.order.parent) + " 안에서 " + (e.order.from_index + 1) + "번째 → " + (e.order.to_index + 1) + "번째"); }
    if (e.custom_content) { row(box, "내용", "내용 비교 불가", "ss-reason is-warn"); }
    reasonRows(box, e);
  }

  /* 요소 섹션. ctx = { id, p(지금 버전 속성, 삭제된 요소면 null), removed, layer(삭제된 요소의 옛 레이어 줄) } */
  function drawElementBasic(box, ctx) {
    row(box, "ID", (data.screen || {}).id + "#" + ctx.id);
    if (ctx.removed) {
      row(box, "종류", ctx.layer.type);
      row(box, "부모", ctx.layer.parent || "-");
      return;
    }
    row(box, "종류", show(ctx.p.type) + (ctx.p.legacy_type ? " (" + ctx.p.legacy_type + ")" : ""));
    row(box, "부모", ctx.p.parent || "-");
  }
  var VIS_TITLE = { shown: "보임", hidden: "숨김", unspecified: "노출 미지정" };
  function drawVisibility(box, ctx) {
    // 그 요소 버전의 상태만 칩으로 둔다. 지금 상태가 그 버전에 없으면 "지금" 칩이 없다
    var ids = ctx.removed ? (cmp.before.states || []) : (data.states || []).map(function (s) { return s.id; });
    var visAll = ctx.removed ? (cmp.before.visibility || {}) : (data.visibility || {});
    if (!ids.length) { return; }
    var list = make("div", "ss-vis-list");
    ids.forEach(function (sid) {
      var v = (visAll[sid] || {})[ctx.id];
      if (v !== "shown" && v !== "hidden") { v = "unspecified"; }
      var c = make("button", "ss-vis is-" + v + (sid === current ? " is-current" : ""), sid);
      c.type = "button";
      c.setAttribute("data-state", sid);
      c.setAttribute("title", VIS_TITLE[v]);
      // 화면 읽기 이름에 노출 값과 "지금"을 싣는다(title만으로는 읽히지 않을 수 있다)
      c.setAttribute("aria-label", sid + " · " + VIS_TITLE[v] + (sid === current ? " · 지금" : ""));
      if (sid === current) { c.setAttribute("aria-current", "true"); c.appendChild(make("small", "", "지금")); }
      list.appendChild(c);
    });
    box.appendChild(list);
    if (!ctx.removed && !empty(ctx.p.visible_in)) { row(box, "지정", ctx.p.visible_in); }
  }
  function drawElementProps(box, ctx) {
    if (ctx.removed) { return; }
    var p = ctx.p, pv = p.props && typeof p.props === "object" ? p.props : {};
    Object.keys(pv).forEach(function (k) { row(box, labels[k] || k, pv[k]); });
    if (!empty(p.description)) { row(box, "설명", p.description); }
    if (!empty(p.a11y)) { row(box, "접근성", p.a11y); }
  }
  function drawLayout(box, ctx) {
    if (ctx.removed || ctx.p.type !== "container") { return; }
    var p = ctx.p, lay = p.layout && typeof p.layout === "object" ? p.layout : {};
    row(box, "배치", Object.keys(lay).length ? lay : "-");
    row(box, "스크롤", p.scroll === true ? "예" : "아니오");
    var kids = (data.layers || []).filter(function (l) { return l.parent === ctx.id; });
    var kidBox = make("span");
    kids.forEach(function (l) { kidBox.appendChild(chip(l.id, l.id)); });
    row(box, "자식", kids.length ? kidBox : "-");
  }
  // 겹침 섹션. 삭제된 요소는 직전 버전 레이어의 값을 쓴다. 표에 없는 종류는 모델 값을 그대로 보인다
  function flag(v, yes, no) { return v === true ? yes : (v === false ? no : "미지정"); }
  function drawOverlay(box, ctx) {
    var o = ctx.removed ? ctx.layer.overlay : ctx.p.overlay;
    if (!o || typeof o !== "object") { return; }
    var known = Object.prototype.hasOwnProperty.call(overlayKinds, o.kind);
    row(box, "종류", known ? overlayKinds[o.kind] : o.kind);
    row(box, "뒤 화면", flag(o.blocks_behind, "막음", "막지 않음"));
    row(box, "바깥 누름", flag(o.close_on_outside, "닫힘", "닫히지 않음"));
  }
  function drawActions(box, ctx) {
    if (ctx.removed) { return; }
    (ctx.p.actions || []).forEach(function (a) { row(box, a.state, show(a.when) + " → " + show(a.to)); });
  }
  function drawElementChecks(box, ctx) { if (!ctx.removed) { checkRows(box, "element", ctx.id); } }
  function drawDiff(box, ctx) { compareRows(box, ctx.id); }
  function drawOpen(box, ctx) {
    if (ctx.removed) { return; }
    (ctx.p.open || []).forEach(function (text, i) { row(box, String(i + 1), text); });
  }
  function drawElementHistory(box, ctx) {
    if (ctx.removed) { return; }
    var hb = make("span");
    (ctx.p.history || []).forEach(function (v) { hb.appendChild(make("span", "ss-chip", v)); });
    var all = make("button", "ss-chip", "전체 보기");
    all.type = "button";
    all.addEventListener("click", function () { openTab("history"); });
    hb.appendChild(all);
    row(box, "버전", hb);
  }

  /* 화면 섹션 */
  function drawScreenBasic(box) {
    var sc = data.screen || {};
    row(box, "ID", sc.id);
    row(box, "이름", sc.name);
    row(box, "제목", sc.title);
    row(box, "앱", sc.app);
    row(box, "버전", sc.version + (sc.parent_version ? " (부모 " + sc.parent_version + ")" : ""));
    row(box, "schema", sc.schema_version);
  }
  function drawSummary(box) {
    var c = (data.screen || {}).counts || {};
    row(box, "요소", c.elements);
    row(box, "상태", c.states);
    row(box, "미확정", c.open === null ? "알 수 없음" : c.open);
  }
  function drawScreenChecks(box) { checkRows(box, "screen", null); }

  // 섹션 종류. 섹션을 더하려면 표에 줄 하나를 더한다. 이력 섹션(history)은 #80 타임라인이 들어올 자리다
  var ELEMENT_SECTIONS = [
    { id: "basic", title: "기본", draw: drawElementBasic },
    { id: "visibility", title: "노출 상태", draw: drawVisibility },
    { id: "props", title: "기획 속성", draw: drawElementProps },
    { id: "layout", title: "배치", draw: drawLayout },
    { id: "overlay", title: "겹침", draw: drawOverlay },
    { id: "actions", title: "동작", draw: drawActions },
    { id: "checks", title: "검사", draw: drawElementChecks },
    { id: "diff", title: "변경", draw: drawDiff },
    { id: "open", title: "미확정", draw: drawOpen },
    { id: "history", title: "이력", draw: drawElementHistory }
  ];
  var SCREEN_SECTIONS = [
    { id: "basic", title: "기본", draw: drawScreenBasic },
    { id: "summary", title: "요약", draw: drawSummary },
    { id: "checks", title: "검사", draw: drawScreenChecks },
    { id: "diff", title: "변경", draw: drawDiff }
  ];
  function renderSections(list, ctx) {
    list.forEach(function (s) {
      var box = make("section", "ss-prop-section");
      box.setAttribute("data-section", s.id);
      box.appendChild(make("h3", "", s.title));
      s.draw(box, ctx);
      if (box.childNodes.length > 1) { propsBody.appendChild(box); }
    });
  }
  function renderProps() {
    if (!propsBody) { return; }
    // 다시 그리면 누른 상태 칩도 새로 만들어진다. 칩에 있던 키보드 포커스를 같은 상태 칩으로 옮긴다
    var focused = document.activeElement;
    var keepFocus = focused && propsBody.contains(focused) && focused.classList.contains("ss-vis") ? focused.getAttribute("data-state") : null;
    renderPropsBody();
    if (keepFocus !== null) {
      var again = Array.prototype.filter.call(propsBody.querySelectorAll(".ss-vis[data-state]"), function (c) { return c.getAttribute("data-state") === keepFocus; })[0];
      if (again) { again.focus(); }
    }
  }
  function renderPropsBody() {
    propsBody.textContent = "";
    if (selected === null) {
      propsBody.appendChild(make("div", "ss-prop-head", "화면"));
      renderSections(SCREEN_SECTIONS, { id: null, p: null, removed: false, layer: null });
      return;
    }
    var p = (data.props && data.props[selected]) || null;
    if (!p) {
      var layer = (cmp.before.layers || []).filter(function (l) { return l.id === selected; })[0] || {};
      propsBody.appendChild(make("div", "ss-prop-head", layer.name || selected));
      renderSections(ELEMENT_SECTIONS, { id: selected, p: null, removed: true, layer: layer });
      return;
    }
    propsBody.appendChild(make("div", "ss-prop-head", show(p.name) === "-" ? selected : show(p.name)));
    renderSections(ELEMENT_SECTIONS, { id: selected, p: p, removed: false, layer: null });
  }

  /* 이력 패널 */
  var BUMP = { major: "메이저", minor: "마이너", patch: "패치" };
  // "<버전>과/와 비교": 버전 끝 숫자의 받침(영·일·이·삼·사·오·육·칠·팔·구)에 맞춰 조사를 고른다
  var JOSA = { 0: "과", 1: "과", 2: "와", 3: "과", 4: "와", 5: "와", 6: "과", 7: "과", 8: "과", 9: "와" };
  function compareLabel(v) {
    var last = typeof v === "string" ? v.charAt(v.length - 1) : "";
    return /^[0-9]$/.test(last) ? v + JOSA[last] + " 비교" : "직전 버전과 비교";
  }
  function renderHistory() {
    if (!historyBody) { return; }
    historyBody.textContent = "";
    var h = data.history || {};
    var rowsData = h.rows || [];
    var thisVersion = (data.screen || {}).version;
    var hasCurrent = rowsData.some(function (r) { return r.version === thisVersion; });
    if (h.error) { historyBody.appendChild(make("p", "ss-hist-error", "개정 이력을 읽을 수 없음: " + h.error)); }
    // 이 페이지 버전과 같은 행이 없으면(문서·모델 어긋남) 경고 묶음을 타임라인 위에 따로 둔다
    if (mode === "compare" && !hasCurrent) { renderUnexplained(historyBody); }
    if (!rowsData.length) { return; }
    var list = make("ol", "ss-timeline");
    rowsData.forEach(function (r) {
      var isCur = r.version === thisVersion;
      var box = make("li", "ss-hist-row" + (isCur ? " is-current" : ""));
      box.setAttribute("data-version", r.version);
      if (isCur) { box.setAttribute("aria-current", "true"); }
      var head = make("div", "ss-hist-head");
      head.appendChild(make("h3", "ss-hist-version", r.version));
      if (r.kind) { head.appendChild(make("span", "ss-tag", r.kind)); }
      if (r.bump) { head.appendChild(make("span", "ss-tag", BUMP[r.bump])); }
      if (r.date) { head.appendChild(make("span", "ss-hist-date", r.date)); }
      box.appendChild(head);
      (r.items || []).forEach(function (it) {
        var related = selected !== null && (it.ids || []).some(function (t) { return t.slice(1) === selected; });
        var line = make("div", "ss-hist-item" + (related ? " is-related" : ""));
        line.appendChild(make("span", "", it.text));
        (it.ids || []).forEach(function (t) { line.appendChild(chip(t, t.slice(1))); });
        box.appendChild(line);
      });
      if (isCur) {
        if (mode === "compare") {
          renderUnexplained(box);
        } else if (cmp && !cmpOnly) {
          var btn = make("button", "ss-hist-compare", compareLabel((data.screen || {}).parent_version));
          btn.type = "button";
          btn.addEventListener("click", function () {
            go("compare", current);
            // 이력을 다시 그리면 이 버튼이 사라지므로 키보드 포커스를 상단 비교 모드 버튼으로 옮긴다
            var m = document.querySelector(".ss-mode[data-mode='compare']");
            if (m) { m.focus(); }
          });
          box.appendChild(btn);
        }
      }
      list.appendChild(box);
    });
    historyBody.appendChild(list);
  }

  function renderUnexplained(parent) {
    var dv = cmp.diff, box = make("div", "ss-hist-unexplained");
    box.appendChild(make("h3", "", "이력에 없는 변경 · " + (dv.from || {}).version + " → " + (dv.to || {}).version));
    if (dv.history && dv.history.available === false) {
      box.appendChild(make("div", "ss-hist-item", "판정 불가: " + show(dv.history.error)));
      parent.appendChild(box);
      return;
    }
    var n = 0;
    (dv.elements || []).forEach(function (e) {
      if (e.unexplained !== true) { return; }
      var line = make("div", "ss-hist-item" + (e.id === selected ? " is-related" : ""));
      line.appendChild(chip(e.id, e.id));
      line.appendChild(make("span", "", " " + (CHANGE[e.change] || e.change)));
      box.appendChild(line);
      n += 1;
    });
    [["상태", dv.states || []], ["흐름", dv.flow || []]].forEach(function (pair) {
      pair[1].forEach(function (e) {
        if (e.unexplained !== true) { return; }
        box.appendChild(make("div", "ss-hist-item", pair[0] + " " + e.id + " " + (CHANGE[e.change] || e.change)));
        n += 1;
      });
    });
    if (!n) { box.appendChild(make("div", "ss-hist-item", "없음")); }
    parent.appendChild(box);
  }

  /* 흐름 바 조건: 두 줄을 넘쳐 잘린 조건만 탭으로 닿게 한다(펼쳐 볼 것이 있을 때만 탭 정지).
     포커스·호버하면 펼쳐져 안 잘린 것으로 재지므로 그동안은 건드리지 않고, 포커스를 잃거나 마우스가 떠나면 다시 잰다 */
  function hovered(w) {
    try { return w.matches(":hover"); } catch (err) { return false; }
  }
  function syncWhenTab(w) {
    if (w === document.activeElement || hovered(w)) { return; }
    if (w.scrollHeight > w.clientHeight) { w.setAttribute("tabindex", "0"); } else { w.removeAttribute("tabindex"); }
  }
  function syncWhenTabs() { each(document.querySelectorAll(".ss-flow-when"), syncWhenTab); }
  document.addEventListener("focusout", function (e) {
    var w = e.target;
    if (w && w.classList && w.classList.contains("ss-flow-when")) { syncWhenTab(w); }
  });
  each(document.querySelectorAll(".ss-flow-when"), function (w) {
    w.addEventListener("mouseleave", function () { syncWhenTab(w); });
  });
  window.addEventListener("load", syncWhenTabs);
  window.addEventListener("resize", syncWhenTabs);

  setZoom(100);
  select(null);
  applyHash();
  syncWhenTabs();
})();
