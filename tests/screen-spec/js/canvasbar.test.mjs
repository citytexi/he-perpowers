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
