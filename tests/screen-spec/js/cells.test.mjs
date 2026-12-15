// 칸·행·패널 버튼: viewer.js를 jsdom에서 돌려 렌더 결과 HTML 위 동작을 본다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

function row(document, name) {
  return document.querySelector('.ss-row[data-row="' + name + '"]');
}

test("inspect shows only after row cells", async () => {
  const { document } = await open("inspect.html");
  assert.equal(row(document, "before").hidden, true);
  const cells = [...row(document, "after").querySelectorAll(".ss-cell")].filter((c) => !c.classList.contains("is-missing"));
  assert.equal(cells.length, 4);
  for (const c of cells) assert.equal(c.hidden, false, c.getAttribute("data-state"));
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
