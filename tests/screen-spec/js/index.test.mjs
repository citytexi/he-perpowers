// 화면 목록(index.html): 열 경계 끌기, 키보드, 초기화, 메뉴 닫기.
// jsdom은 배치를 계산하지 않는다. offsetWidth 대역: 표 감싸개는 layout.total, 열 머리는 col의 인라인 폭(px)이 있으면 그 값, 없으면 기본값.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

const DEFAULTS = [78, 209, 313];

async function openIndex() {
  const layout = { total: 600 };
  const page = await open("index.html", {
    setup(w) {
      Object.defineProperty(w.HTMLElement.prototype, "offsetWidth", {
        configurable: true,
        get() {
          if (this.classList.contains("ss-index-table")) return layout.total;
          if (this.tagName === "TH") {
            const i = [...this.parentNode.children].indexOf(this);
            const col = this.closest("table").querySelectorAll("col")[i];
            const px = parseFloat(col.style.width);
            return Number.isFinite(px) ? px : DEFAULTS[i];
          }
          return 0;
        },
      });
    },
  });
  const { window, document } = page;
  const em = parseFloat(window.getComputedStyle(document.body).fontSize) || 16;
  const pointer = (el, type, x) => {
    const ev = new window.MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, button: 0 });
    el.dispatchEvent(ev);
    return ev;
  };
  const widths = (sel) => [...document.querySelectorAll("col." + sel)].map((c) => c.style.width);
  const grips = () => [...document.querySelectorAll(".ss-index-table")].map((t) => [...t.querySelectorAll(".ss-index-grip")]);
  return { ...page, layout, em, pointer, widths, grips };
}

function drag(p, grip, dx) {
  p.pointer(grip, "pointerdown", 100);
  p.pointer(p.document, "pointermove", 100 + dx);
  p.pointer(p.document, "pointerup", 100 + dx);
}

test("grips created with aria", async () => {
  const p = await openIndex();
  const all = p.grips();
  assert.equal(all.length, 2);
  for (const pair of all) {
    assert.equal(pair.length, 2);
    for (const g of pair) {
      assert.equal(g.getAttribute("role"), "separator");
      assert.equal(g.getAttribute("aria-orientation"), "vertical");
      assert.equal(g.getAttribute("tabindex"), "0");
      assert.ok(g.getAttribute("aria-label"));
      assert.match(g.getAttribute("aria-valuenow"), /^\d+$/);
    }
  }
  assert.equal(all[0][0].getAttribute("aria-valuenow"), "78");
});

test("drag id|name moves both columns in every table", async () => {
  const p = await openIndex();
  const g = p.grips()[0][0];
  p.pointer(g, "pointerdown", 100);
  assert.ok(g.classList.contains("is-active"));
  assert.ok(p.body.classList.contains("is-resizing"));
  p.pointer(p.document, "pointermove", 140);
  p.pointer(p.document, "pointerup", 140);
  assert.deepEqual(p.widths("is-id"), ["118px", "118px"]);
  assert.deepEqual(p.widths("is-name"), ["169px", "169px"]);
  assert.ok(!g.classList.contains("is-active"));
  assert.ok(!p.body.classList.contains("is-resizing"));
});

test("drag name|versions changes name only", async () => {
  const p = await openIndex();
  drag(p, p.grips()[0][1], 50);
  assert.deepEqual(p.widths("is-name"), ["259px", "259px"]);
  assert.deepEqual(p.widths("is-id"), ["78px", "78px"]);
});

test("minimum widths stop the drag", async () => {
  const p = await openIndex();
  drag(p, p.grips()[0][0], -500);
  assert.equal(p.widths("is-id")[0], p.em * 4 + "px");
  drag(p, p.grips()[1][1], 500);
  const id = parseFloat(p.widths("is-id")[1]);
  const name = parseFloat(p.widths("is-name")[1]);
  assert.ok(600 - id - name >= p.em * 8, `${id} + ${name}`);
});

test("arrow keys move by 16px", async () => {
  const p = await openIndex();
  const g = p.grips()[0][0];
  const ev = p.key("ArrowRight", { target: g });
  assert.ok(ev.defaultPrevented);
  assert.equal(p.widths("is-id")[0], "94px");
  p.key("ArrowLeft", { target: g });
  p.key("ArrowLeft", { target: g });
  assert.equal(p.widths("is-id")[0], Math.max(62, p.em * 4) + "px");
});

test("double click resets both boundaries", async () => {
  const p = await openIndex();
  drag(p, p.grips()[0][0], 40);
  drag(p, p.grips()[0][1], 30);
  p.grips()[1][1].dispatchEvent(new p.window.MouseEvent("dblclick", { bubbles: true }));
  assert.deepEqual([...p.widths("is-id"), ...p.widths("is-name")], ["", "", "", ""]);
});

test("resize below minimum keeps minimums", async () => {
  const p = await openIndex();
  drag(p, p.grips()[0][0], 40);
  p.layout.total = 200;
  p.window.dispatchEvent(new p.window.Event("resize"));
  assert.ok(parseFloat(p.widths("is-id")[0]) >= p.em * 4);
  assert.ok(parseFloat(p.widths("is-name")[0]) >= p.em * 6);
});

test("widening after a narrow window restores the dragged widths", async () => {
  const p = await openIndex();
  drag(p, p.grips()[0][0], 40);
  p.layout.total = 200;
  p.window.dispatchEvent(new p.window.Event("resize"));
  p.layout.total = 600;
  p.window.dispatchEvent(new p.window.Event("resize"));
  assert.deepEqual(p.widths("is-id"), ["118px", "118px"]);
  assert.deepEqual(p.widths("is-name"), ["169px", "169px"]);
});

test("lost pointer capture ends the drag", async () => {
  const p = await openIndex();
  const g = p.grips()[0][0];
  p.pointer(g, "pointerdown", 100);
  g.dispatchEvent(new p.window.Event("lostpointercapture"));
  assert.ok(!p.body.classList.contains("is-resizing"));
  assert.ok(!g.classList.contains("is-active"));
  p.pointer(p.document, "pointermove", 300);
  assert.deepEqual(p.widths("is-id"), ["", ""]);
});

function menus(document) {
  return [...document.querySelectorAll("details.ss-menu")];
}

function openMenu(p, m) {
  m.open = true;
  m.dispatchEvent(new p.window.Event("toggle"));
}

test("opening one menu closes others", async () => {
  const p = await openIndex();
  const [a, b] = menus(p.document);
  assert.ok(a && b);
  openMenu(p, a);
  openMenu(p, b);
  assert.equal(a.open, false);
  assert.equal(b.open, true);
});

test("outside click closes menu", async () => {
  const p = await openIndex();
  const [a] = menus(p.document);
  openMenu(p, a);
  p.click(p.document.querySelector(".ss-index-title"));
  assert.equal(a.open, false);
});

test("click inside menu does not close or prevent", async () => {
  const p = await openIndex();
  const [a] = menus(p.document);
  openMenu(p, a);
  const link = a.querySelector(".ss-menu-list a");
  const ev = new p.window.MouseEvent("click", { bubbles: true, cancelable: true });
  // jsdom이 실제로 이동하지 않게 문서 끝에서 기본 동작을 막되, 페이지 스크립트가 먼저 막았는지는 따로 본다
  let preventedByPage = null;
  p.window.addEventListener("click", (e) => { preventedByPage = e.defaultPrevented; e.preventDefault(); });
  link.dispatchEvent(ev);
  assert.equal(preventedByPage, false);
  assert.equal(a.open, true);
});

test("escape closes menu and focuses summary", async () => {
  const p = await openIndex();
  p.key("Escape");
  const [a] = menus(p.document);
  openMenu(p, a);
  p.key("Escape");
  assert.equal(a.open, false);
  assert.equal(p.document.activeElement, a.querySelector("summary"));
});
