/* screen-spec 화면 목록 동작. 외부 참조 없이 인라인된다. 열 경계 끌기와 버전 메뉴 닫기만 맡는다. */
(function () {
  "use strict";
  var MIN_EM = { id: 4, name: 6, versions: 8 };   // 열 최소 폭(목록 글자 크기 em). DESIGN.md Layout과 같다
  var STEP = 16;                                   // ←/→ 한 번에 움직이는 px
  var doc = document;
  var wraps = Array.prototype.slice.call(doc.querySelectorAll(".ss-index-table"));
  var widths = null;                               // 사용자가 정한 폭. null이면 CSS 기본 폭. 저장하지 않는다

  function em() {
    var v = parseFloat(window.getComputedStyle(doc.body).fontSize);
    return v > 0 ? v : 16;
  }

  function mins() {
    var e = em();
    return { id: MIN_EM.id * e, name: MIN_EM.name * e, versions: MIN_EM.versions * e };
  }

  function heads(wrap) { return wrap.querySelectorAll("thead th"); }

  // 첫 표 기준 지금 폭. 모든 표의 열 폭은 같다
  function measure() {
    var h = heads(wraps[0]);
    return { total: wraps[0].offsetWidth, id: h[0].offsetWidth, name: h[1].offsetWidth };
  }

  // 최소 폭을 지키게 맞춘다. 버전 열 자리가 모자라면 화면 열부터 줄인다
  function clamp(w, total) {
    var m = mins();
    var room = total - m.versions;
    var id = Math.max(m.id, w.id), name = Math.max(m.name, w.name);
    if (id + name > room) { name = Math.max(m.name, room - id); }
    if (id + name > room) { id = Math.max(m.id, room - name); }
    return { id: Math.round(id), name: Math.round(name) };
  }

  // 경계 key("id": ID|화면, "name": 화면|버전)를 d px 옮긴 폭. 경계 양옆 열만 폭을 주고받는다
  function moved(key, base, d) {
    var m = mins();
    if (key === "id") {
      var sum = base.id + base.name;
      var id = Math.min(Math.max(base.id + d, m.id), sum - m.name);
      return { id: id, name: sum - id };
    }
    var name = Math.min(Math.max(base.name + d, m.name), base.total - base.id - m.versions);
    return { id: base.id, name: name };
  }

  // 사용자가 정한 폭(widths)은 그대로 두고, 지금 창에 맞춘 값만 그린다. 창을 다시 넓히면 정한 폭으로 돌아온다
  function apply() {
    var shown = widths ? clamp(widths, wraps[0].offsetWidth) : null;
    var m = mins();
    wraps.forEach(function (wrap) {
      var cols = wrap.querySelectorAll("col");
      cols[0].style.width = shown ? shown.id + "px" : "";
      cols[1].style.width = shown ? shown.name + "px" : "";
      var h = heads(wrap), g = wrap.querySelectorAll(".ss-index-grip");
      var a = h[0].offsetWidth, b = h[1].offsetWidth, total = wrap.offsetWidth;
      g[0].style.left = a + "px";
      g[1].style.left = a + b + "px";
      g[0].setAttribute("aria-valuenow", String(Math.round(a)));
      g[0].setAttribute("aria-valuemin", String(Math.round(m.id)));
      g[0].setAttribute("aria-valuemax", String(Math.max(Math.round(m.id), Math.round(a + b - m.name))));
      g[1].setAttribute("aria-valuenow", String(Math.round(b)));
      g[1].setAttribute("aria-valuemin", String(Math.round(m.name)));
      g[1].setAttribute("aria-valuemax", String(Math.max(Math.round(m.name), Math.round(total - a - m.versions))));
    });
  }

  function grip(wrap, key, label) {
    var g = doc.createElement("div");
    g.className = "ss-index-grip";
    g.tabIndex = 0;
    g.setAttribute("role", "separator");
    g.setAttribute("aria-orientation", "vertical");
    g.setAttribute("aria-label", label);
    g.addEventListener("pointerdown", function (ev) {
      if (ev.button !== 0) { return; }
      ev.preventDefault();
      // 캡처가 있으면 창 밖에서 떼도 pointerup을 받는다. 캡처를 잃으면(lostpointercapture) 끌기를 끝낸다
      if (g.setPointerCapture && ev.pointerId !== undefined) {
        try { g.setPointerCapture(ev.pointerId); } catch (e) { /* 캡처를 못 하면 document 리스너만 쓴다 */ }
      }
      var start = ev.clientX, base = measure();
      g.classList.add("is-active");
      doc.body.classList.add("is-resizing");
      function move(e) { widths = moved(key, base, e.clientX - start); apply(); }
      function up() {
        doc.removeEventListener("pointermove", move);
        doc.removeEventListener("pointerup", up);
        doc.removeEventListener("pointercancel", up);
        g.removeEventListener("lostpointercapture", up);
        g.classList.remove("is-active");
        doc.body.classList.remove("is-resizing");
      }
      doc.addEventListener("pointermove", move);
      doc.addEventListener("pointerup", up);
      doc.addEventListener("pointercancel", up);
      g.addEventListener("lostpointercapture", up);
    });
    g.addEventListener("keydown", function (ev) {
      var d = ev.key === "ArrowLeft" ? -STEP : ev.key === "ArrowRight" ? STEP : 0;
      if (!d) { return; }
      ev.preventDefault();
      widths = moved(key, measure(), d);
      apply();
    });
    g.addEventListener("dblclick", function () { widths = null; apply(); });
    wrap.appendChild(g);
  }

  if (wraps.length) {
    wraps.forEach(function (wrap) {
      grip(wrap, "id", "ID와 화면 열 경계");
      grip(wrap, "name", "화면과 버전 열 경계");
    });
    apply();
    window.addEventListener("resize", apply);
  }

  /* 버전 메뉴: 열고 닫기는 <details> 기본 동작. 하나만 열고, 바깥 클릭과 Esc로 닫는다 */
  function openMenus() {
    return Array.prototype.slice.call(doc.querySelectorAll("details.ss-menu[open]"));
  }

  doc.addEventListener("toggle", function (ev) {
    var d = ev.target;
    if (!d.matches || !d.matches("details.ss-menu") || !d.open) { return; }
    openMenus().forEach(function (m) { if (m !== d) { m.open = false; } });
  }, true);

  doc.addEventListener("click", function (ev) {
    openMenus().forEach(function (m) { if (!m.contains(ev.target)) { m.open = false; } });
  });

  doc.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") { return; }
    openMenus().forEach(function (m) {
      m.open = false;
      m.querySelector("summary").focus();
    });
  });
})();
