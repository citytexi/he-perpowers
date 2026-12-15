// 좁은 창 패널: 창 넓힘, Esc, 캔버스 클릭으로 닫기.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

// 좁은 창으로 열고 패널 버튼으로 패널을 연 상태
async function openPanels(opts = {}) {
  const v = await open("inspect.html", { narrow: true, ...opts });
  const btn = v.document.getElementById("ss-panels");
  v.click(btn);
  assert.ok(v.body.classList.contains("is-panels-open"));
  return { ...v, btn };
}

function layer(document) {
  return document.querySelector(".ss-layer[data-el]:not(.is-screen):not(.is-removed)");
}
function selectedEl(document) {
  const r = document.querySelector(".ss-layer.is-selected");
  return r && r.getAttribute("data-el");
}
function current(document) {
  return [...document.querySelectorAll('.ss-row[data-row="after"] .ss-cell.is-current')].map((c) => c.getAttribute("data-state"));
}

test("widen closes panels", async () => {
  const { setNarrow, body, btn } = await openPanels();
  setNarrow(false);
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  setNarrow(true);
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(btn.getAttribute("aria-expanded"), "false");
});

test("esc closes panels first", async () => {
  const { document, body, click, key } = await openPanels();
  const row = layer(document);
  const id = row.getAttribute("data-el");
  click(row);
  assert.equal(selectedEl(document), id);
  key("Escape");
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(selectedEl(document), id);
  assert.equal(document.activeElement.id, "ss-panels");
  key("Escape");
  assert.ok(document.querySelector(".ss-layer.is-screen.is-selected"));
});

test("esc closes panels from top bar checkbox focus", async () => {
  const { document, body, click, key, btn } = await openPanels();
  const row = layer(document);
  click(row);
  const id = selectedEl(document);
  const pin = document.getElementById("ss-pin");
  click(pin);
  assert.ok(body.classList.contains("is-panels-open"));
  key("Escape", { target: pin });
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  assert.equal(selectedEl(document), id);
});

test("esc without panels selects screen", async () => {
  const { document, click, key } = await open("inspect.html", { narrow: true });
  click(layer(document));
  assert.ok(selectedEl(document));
  key("Escape");
  assert.ok(document.querySelector(".ss-layer.is-screen.is-selected"));
});

test("canvas click closes panels and does nothing else", async () => {
  const { document, body, click, window } = await openPanels();
  const hash = window.location.hash;
  assert.deepEqual(current(document), ["default"]);
  const label = document.querySelector('.ss-row[data-row="after"] .ss-cell[data-state="loading"] .ss-frame-label');
  assert.ok(label);
  click(label);
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.deepEqual(current(document), ["default"]);
  assert.equal(window.location.hash, hash);

  click(document.getElementById("ss-panels"));
  assert.ok(body.classList.contains("is-panels-open"));
  click(document.querySelector('.ss-chipbar .ss-tab[data-state="loading"]'));
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.deepEqual(current(document), ["default"]);
  assert.equal(window.location.hash, hash);

  // 와이어프레임 요소를 눌러도 패널만 닫히고 선택은 그대로다(#84)
  click(document.getElementById("ss-panels"));
  const el = document.querySelector('.ss-row[data-row="after"] .ss-wire .ss-el[data-el]');
  assert.ok(el);
  const sel = selectedEl(document);
  click(el);
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(selectedEl(document), sel);
  assert.ok(!el.classList.contains("is-selected"));

  // 확대 버튼을 눌러도 패널만 닫히고 배율은 그대로다(#84)
  click(document.getElementById("ss-panels"));
  const out = document.querySelector(".ss-canvasbar .ss-zoom output");
  const zoom = out.textContent;
  click(document.querySelector('.ss-canvasbar [data-zoom="in"]'));
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(out.textContent, zoom);
});

test("top bar click keeps panels", async () => {
  const { document, body, click, window } = await openPanels();
  click(document.getElementById("ss-pin"));
  assert.ok(body.classList.contains("show-ids"));
  assert.ok(body.classList.contains("is-panels-open"));
  const waiting = nextHash(window);   // 해시 바뀜은 jsdom에서 비동기로 온다
  click(document.querySelector('[data-mode="compare"]'));
  await waiting;
  assert.ok(body.classList.contains("is-compare"));
  assert.ok(body.classList.contains("is-panels-open"));
});

test("click inside panel keeps panels", async () => {
  const { document, body, click } = await openPanels();
  const row = layer(document);
  click(row);
  assert.equal(selectedEl(document), row.getAttribute("data-el"));
  assert.ok(body.classList.contains("is-panels-open"));
});
