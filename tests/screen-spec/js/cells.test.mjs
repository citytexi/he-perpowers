// 칸·행·패널 버튼: viewer.js를 jsdom에서 돌려 렌더 결과 HTML 위 동작을 본다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextHash, open } from "./harness.mjs";

function row(document, name) {
  return document.querySelector('.ss-row[data-row="' + name + '"]');
}

test("inspect shows only after row cells", async () => {
  const { document } = await open("inspect.html");
  assert.equal(row(document, "before").hidden, true);
  const cells = [...row(document, "after").querySelectorAll(".ss-cell")].filter((c) => !c.classList.contains("is-missing"));
  assert.equal(cells.length, 4);
  for (const c of cells) assert.equal(c.hidden, false, c.getAttribute("data-state"));
  // is-current는 viewer.js만 붙인다: 스크립트가 처음에 돌았다는 증거
  const current = [...document.querySelectorAll('.ss-row[data-row="after"] .ss-cell.is-current')];
  assert.deepEqual(current.map((c) => c.getAttribute("data-state")), ["default"]);
});

test("compare shows both rows", async () => {
  const { document, body } = await open("inspect.html", { hash: "compare/default" });
  assert.equal(row(document, "before").hidden, false);
  assert.equal(row(document, "after").hidden, false);
  assert.ok(body.classList.contains("is-compare"));
});

test("missing cell visible only in compare", async () => {
  const sel = '.ss-cell.is-missing[data-state="empty"]';
  const inspect = await open("missing.html");
  assert.equal(inspect.document.querySelector(sel).hidden, true);
  const compare = await open("missing.html", { hash: "compare/empty" });
  const cell = compare.document.querySelector(sel);
  assert.equal(cell.hidden, false);
  assert.ok(cell.classList.contains("is-current"));
});

test("panels button toggles", async () => {
  const { document, body, click } = await open("inspect.html");
  const btn = document.getElementById("ss-panels");
  assert.equal(body.classList.contains("is-panels-open"), false);
  click(btn);
  assert.ok(body.classList.contains("is-panels-open"));
  assert.equal(btn.getAttribute("aria-expanded"), "true");
  click(btn);
  assert.equal(body.classList.contains("is-panels-open"), false);
  assert.equal(btn.getAttribute("aria-expanded"), "false");
});

test("first version has no before row", async () => {
  const { document } = await open("first.html");
  assert.equal(row(document, "before"), null);
});

test("handler errors after open fail the test", async () => {
  const { window, document, body, click, key, setNarrow } = await open("inspect.html");
  window.document.addEventListener("click", () => { throw new Error("click boom"); }, { once: true });
  assert.throws(() => click(body), /click boom/);
  click(document.getElementById("ss-panels"));   // 오류를 비웠으므로 다음 이벤트는 깨끗하다
  window.document.addEventListener("keydown", () => { throw new Error("key boom"); }, { once: true });
  assert.throws(() => key("x"), /key boom/);
  window.matchMedia("(max-width: 1099px)").addEventListener("change", () => { throw new Error("narrow boom"); });
  assert.throws(() => setNarrow(true), /narrow boom/);
});

test("frame label moves the state and keeps the selection; blank frame selects the screen", async () => {
  for (const hash of ["", "compare/default"]) {
    const v = await open("inspect.html", { hash });
    const cell = (id) => row(v.document, "after").querySelector(`.ss-cell[data-state="${id}"]`);
    const look = () => [v.document.querySelector(".ss-layer.is-selected").getAttribute("data-el"),
      row(v.document, "after").querySelector(".ss-cell.is-current").getAttribute("data-state")];
    v.click(v.document.querySelector('.ss-layer[data-el="logo"]'));
    let moved = nextHash(v.window);
    v.click(cell("offline").querySelector(".ss-frame-label"));   // 이름표는 선택을 그대로 둔다(#74)
    await moved;
    assert.deepEqual(look(), ["logo", "offline"], hash);
    moved = nextHash(v.window);
    v.click(cell("loading").querySelector(".ss-frame"));
    await moved;
    assert.deepEqual(look(), [null, "loading"], hash);
  }
});
