// 캔버스 바닥 줄: 확대 버튼이 그대로 배율을 바꾼다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

test("zoom buttons in canvasbar", async () => {
  const { document, click } = await open("inspect.html");
  const out = document.querySelector(".ss-canvasbar .ss-zoom output");
  assert.ok(out);
  const before = parseInt(out.textContent, 10);
  click(document.querySelector('.ss-canvasbar [data-zoom="in"]'));
  assert.equal(out.textContent, before + 10 + "%");
});

test("canvasbar blank click keeps selection and current", async () => {
  const { document, click } = await open("inspect.html");
  const row = document.querySelector(".ss-layer[data-el]:not(.is-screen):not(.is-removed)");
  const id = row.getAttribute("data-el");
  click(row);
  const current = () => [...document.querySelectorAll('.ss-row[data-row="after"] .ss-cell.is-current')].map((c) => c.getAttribute("data-state"));
  const before = current();
  const bar = document.querySelector(".ss-canvasbar");
  assert.ok(bar);
  click(bar);
  assert.equal(document.querySelector(".ss-layer.is-selected").getAttribute("data-el"), id);
  assert.deepEqual(current(), before);
});
