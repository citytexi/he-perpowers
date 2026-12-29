// 와이어프레임 요소 클릭과 목록 행.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

test("wireframe element click selects it", async () => {
  const { document, click } = await open("inspect.html");
  const el = document.querySelector('.ss-row[data-row="after"] .ss-wire .ss-el[data-el]');
  const id = el.getAttribute("data-el");
  click(el);
  assert.equal(document.querySelector(".ss-layer.is-selected").getAttribute("data-el"), id);
  assert.ok(el.classList.contains("is-selected"));
});

test("list rows are not canvas rows", async () => {
  const { document, click, window } = await open("list.html");
  const items = [...document.querySelectorAll(".ss-item")];
  assert.ok(items.length >= 3);
  assert.equal(document.querySelectorAll(".ss-el .ss-row").length, 0);
  const waiting = nextHash(window);
  click(document.querySelector('[data-mode="compare"]'));
  await waiting;
  assert.ok(document.body.classList.contains("is-compare"));
  assert.ok(items.every((n) => !n.hidden));
});
