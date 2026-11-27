/* screen-spec 뷰어 스크립트. #ss-data를 읽어 클래스·hidden·textContent만 바꾼다(마크업을 새로 만들지 않는다). */
(function () {
  "use strict";
  var node = document.getElementById("ss-data");
  if (!node) { return; }
  var data = JSON.parse(node.textContent);
  var body = document.body;
  var DEVICE_CLASSES = { phone: "device-phone", small: "device-small", tablet: "device-tablet", font200: "font-200", dark: "dark" };
  var ZOOM_MIN = 25, ZOOM_MAX = 400, ZOOM_STEP = 10;

  var states = Array.prototype.map.call(document.querySelectorAll(".ss-wire"), function (w) { return w.getAttribute("data-state"); });
  var wires = document.querySelectorAll(".ss-wire");
  var frame = document.querySelector(".ss-frame");
  var scaler = document.querySelector(".ss-scaler");
  var stage = document.querySelector(".ss-stage");
  var center = document.querySelector(".ss-center");
  var layerRows = document.querySelectorAll(".ss-layer");
  var propsBody = document.querySelector('[data-panel-body="props"]');
  var historyBody = document.querySelector('[data-panel-body="history"]');
  var labels = {};
  if (propsBody) { try { labels = JSON.parse(propsBody.getAttribute("data-labels") || "{}"); } catch (e) { labels = {}; } }

  var current = null;   // 현재 상태 ID
  var selected = null;  // 선택한 요소 ID. null이면 화면
  var zoom = 100;

  function each(list, fn) { Array.prototype.forEach.call(list, fn); }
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

  /* 상태 전환 */
  function stateFromHash() {
    var id;
    try { id = decodeURIComponent(location.hash.replace(/^#/, "")); } catch (e) { id = null; }
    return states.indexOf(id) >= 0 ? id : (data.default_state || states[0] || null);
  }
  function applyState(id) {
    current = id;
    each(wires, function (w) { w.hidden = w.getAttribute("data-state") !== id; });
    each(document.querySelectorAll(".ss-center .ss-tab[data-state]"), function (t) { t.classList.toggle("is-active", t.getAttribute("data-state") === id); });
    each(document.querySelectorAll(".ss-node[data-state]"), function (n) { n.classList.toggle("is-current", n.getAttribute("data-state") === id); });
    var vis = (data.visibility || {})[id] || {};
    each(layerRows, function (row) {
      var eid = row.getAttribute("data-el");
      if (eid) { row.classList.toggle("is-dim", vis[eid] === "hidden"); }
    });
    renderProps();
    setZoom(zoom);
  }
  function gotoState(id) {
    if (location.hash.replace(/^#/, "") === id) { applyState(stateFromHash()); } else { location.hash = id; }
  }

  /* 레이어 접기·펼치기 */
  var collapsed = {};
  function parentOf(id) {
    var p = null;
    each(layerRows, function (row) { if (row.getAttribute("data-el") === id) { p = row.getAttribute("data-parent"); } });
    return p;
  }
  function rowCollapsed(row) {
    var p = row.getAttribute("data-parent");
    while (p) { if (collapsed[p]) { return true; } p = parentOf(p); }
    return false;
  }
  function applyFold() {
    each(layerRows, function (row) {
      row.hidden = rowCollapsed(row);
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

  /* 선택 */
  function select(id) {
    selected = id && data.props && data.props[id] ? id : null;
    each(document.querySelectorAll(".is-selected"), function (n) { n.classList.remove("is-selected"); });
    var screenRow = document.querySelector(".ss-layer.is-screen");
    if (selected === null) {
      if (screenRow) { screenRow.classList.add("is-selected"); }
    } else {
      expandAncestors(selected);
      elNodes(selected).forEach(function (n) { n.classList.add("is-selected"); });
      var row = document.querySelector(".ss-layer.is-selected");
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
    var chip = t.closest(".ss-chip[data-pick]");
    if (chip) { if (data.props && data.props[chip.getAttribute("data-pick")]) { select(chip.getAttribute("data-pick")); } return; }
    var fold = t.closest(".ss-fold");
    if (fold) {
      var fid = fold.parentNode.getAttribute("data-el");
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
    var el = t.closest(".ss-wire .ss-el[data-el]");
    if (el) { select(el.getAttribute("data-el")); return; }
    if (t.closest(".ss-frame, .ss-center")) {
      if (t.closest(".ss-tab, .ss-zoom, .ss-help")) { return; }
      select(null);
    }
  });

  /* 상태 탭·전이도 */
  each(document.querySelectorAll(".ss-center .ss-tab[data-state]"), function (t) {
    t.addEventListener("click", function () { gotoState(t.getAttribute("data-state")); });
  });
  each(document.querySelectorAll(".ss-node[data-state]"), function (n) {
    n.addEventListener("click", function () { gotoState(n.getAttribute("data-state")); });
  });
  window.addEventListener("hashchange", function () { applyState(stateFromHash()); });

  /* 확대·축소 */
  function setZoom(value) {
    zoom = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round(value)));
    if (frame && scaler) {
      frame.style.transform = "scale(" + zoom / 100 + ")";
      scaler.style.width = Math.round(frame.offsetWidth * zoom / 100) + "px";
      scaler.style.height = Math.round(frame.offsetHeight * zoom / 100) + "px";
    }
    var out = document.querySelector(".ss-zoom output");
    if (out) { out.textContent = zoom + "%"; }
  }
  function fit() {
    if (!frame || !stage) { return; }
    var w = frame.offsetWidth, h = frame.offsetHeight;
    if (!w || !h) { return; }
    setZoom(Math.min((stage.clientWidth - 24) / w, (stage.clientHeight - 24) / h) * 100);
  }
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

  /* 키보드 */
  function visibleRows() {
    var vis = (data.visibility || {})[current] || {};
    return Array.prototype.filter.call(layerRows, function (row) {
      var eid = row.getAttribute("data-el");
      return !row.hidden && (!eid || vis[eid] !== "hidden");
    });
  }
  document.addEventListener("keydown", function (e) {
    var tag = e.target && e.target.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") { return; }
    if (e.ctrlKey || e.metaKey) {
      if (e.key === "=" || e.key === "+") { e.preventDefault(); setZoom(zoom + ZOOM_STEP); }
      else if (e.key === "-") { e.preventDefault(); setZoom(zoom - ZOOM_STEP); }
      else if (e.key === "0") { e.preventDefault(); setZoom(100); }
      return;
    }
    if (e.key === "Escape") { select(null); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      var rows = visibleRows();
      var at = rows.indexOf(document.querySelector(".ss-layer.is-selected"));
      var next = rows[Math.max(0, Math.min(rows.length - 1, at + (e.key === "ArrowDown" ? 1 : -1)))];
      if (next) { e.preventDefault(); select(next.getAttribute("data-el")); }
    }
  });

  /* 상단 막대 */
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

  /* 속성 패널 */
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
  function checkRows(kind, target) {
    var items = ((data.checks || {}).items || []).filter(function (c) {
      return c.kind === kind && (kind === "screen" || c.target === target);
    });
    items.forEach(function (c) {
      row(propsBody, "검사", c.passed ? "\u2713 " + c.rule + " " + c.title : "\u26A0 " + c.rule + " " + c.message,
        "ss-check-row " + (c.passed ? "is-pass" : "is-fail"));
    });
  }
  function renderProps() {
    if (!propsBody) { return; }
    propsBody.textContent = "";
    var sc = data.screen || {};
    if (selected === null) {
      propsBody.appendChild(make("div", "ss-prop-head", "화면"));
      row(propsBody, "ID", sc.id);
      row(propsBody, "이름", sc.name);
      row(propsBody, "제목", sc.title);
      row(propsBody, "앱", sc.app);
      row(propsBody, "버전", sc.version + (sc.parent_version ? " (부모 " + sc.parent_version + ")" : ""));
      row(propsBody, "schema_version", sc.schema_version);
      row(propsBody, "진입", sc.entry);
      var nx = (sc.next || []).map(function (n) { return show(n.when) + " → " + show(n.to) + " (" + show(n.transition) + ")"; });
      row(propsBody, "다음 화면", nx.length ? nx.join("\n") : "-");
      var c = sc.counts || {};
      row(propsBody, "요약", "요소 " + c.elements + " · 상태 " + c.states + " · 미확정 " + (c.open === null ? "알 수 없음" : c.open));
      checkRows("screen", null);
      return;
    }
    var p = data.props[selected];
    var vis = ((data.visibility || {})[current] || {})[selected];
    propsBody.appendChild(make("div", "ss-prop-head", show(p.name) === "-" ? selected : show(p.name)));
    row(propsBody, "ID", sc.id + "#" + selected);
    row(propsBody, "종류", show(p.type) + (p.legacy_type ? " (" + p.legacy_type + ")" : ""));
    row(propsBody, "부모", p.parent || "-");
    row(propsBody, "노출", chip(vis === "shown" ? "노출" : vis === "hidden" ? "숨김" : "노출 미지정", null, "is-" + (vis || "unspecified")));
    if (p.visible_in !== null && p.visible_in !== undefined) { row(propsBody, "노출 상태", p.visible_in); }
    var pv = p.props && typeof p.props === "object" ? p.props : {};
    Object.keys(pv).forEach(function (k) { row(propsBody, labels[k] || k, pv[k]); });
    if (p.description) { row(propsBody, "설명", p.description); }
    if (p.a11y) { row(propsBody, "접근성", p.a11y); }
    if (p.type === "container") {
      var lay = p.layout && typeof p.layout === "object" ? p.layout : {};
      row(propsBody, "배치", Object.keys(lay).length ? lay : "-");
      row(propsBody, "스크롤", p.scroll === true ? "예" : "아니오");
      var kids = (data.layers || []).filter(function (l) { return l.parent === selected; });
      var kidBox = make("span");
      kids.forEach(function (l) { kidBox.appendChild(chip(l.id, l.id)); });
      row(propsBody, "자식", kids.length ? kidBox : "-");
    }
    if (p.actions && p.actions.length) {
      row(propsBody, "동작", p.actions.map(function (a) { return a.state + ": " + show(a.when) + " → " + show(a.to); }).join("\n"));
    }
    if (p.open && p.open.length) { row(propsBody, "미확정", p.open.join("\n")); }
    var hb = make("span");
    (p.history || []).forEach(function (v) { hb.appendChild(make("span", "ss-chip", v)); });
    var all = make("button", "ss-chip", "전체 보기");
    all.type = "button";
    all.addEventListener("click", function () { openTab("history"); });
    hb.appendChild(all);
    row(propsBody, "요소 이력", hb);
    checkRows("element", selected);
  }

  /* 이력 패널 */
  var BUMP = { major: "메이저", minor: "마이너", patch: "패치" };
  function renderHistory() {
    if (!historyBody) { return; }
    historyBody.textContent = "";
    var h = data.history || {};
    if (h.error) { historyBody.appendChild(make("p", "ss-hist-error", "개정 이력을 읽을 수 없음: " + h.error)); }
    (h.rows || []).forEach(function (r) {
      var box = make("section", "ss-hist-row");
      box.appendChild(make("h3", "", r.version + " · " + r.kind + (r.bump ? " · " + BUMP[r.bump] : "") + " · " + (r.date || "")));
      (r.items || []).forEach(function (it) {
        var related = selected !== null && (it.ids || []).some(function (t) { return t.slice(1) === selected; });
        var line = make("div", "ss-hist-item" + (related ? " is-related" : ""));
        line.appendChild(make("span", "", it.text));
        (it.ids || []).forEach(function (t) { line.appendChild(chip(t, t.slice(1))); });
        box.appendChild(line);
      });
      historyBody.appendChild(box);
    });
  }

  setZoom(100);
  select(null);
  applyState(stateFromHash());
})();
