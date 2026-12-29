// 레이어 패널(#77): 선택한 요소의 조상 줄 칠하기, 접기 단추, 왼쪽 열 섹션 접기.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

const row = (document, id) => document.querySelector('.ss-layer[data-el="' + id + '"]:not(.is-removed)');
const ancestors = (document) =>
  [...document.querySelectorAll(".ss-layer.is-ancestor")].map((r) => r.getAttribute("data-el") || "(screen)");
const toggle = (document, id) => document.querySelector('.ss-panel-toggle[aria-controls="ss-panel-' + id + '"]');

test("selecting an element marks its ancestors and the screen row", async () => {
  const { document, click } = await open("inspect.html");
  click(row(document, "retry-button"));
  assert.deepEqual(ancestors(document), ["(screen)", "feedback-area"]);
  assert.ok(!row(document, "retry-button").classList.contains("is-ancestor"));
  assert.ok(row(document, "retry-button").classList.contains("is-selected"));
});

test("changing selection moves ancestors; screen selection clears them", async () => {
  const { document, click, key } = await open("inspect.html");
  click(row(document, "retry-button"));
  click(row(document, "logo"));
  assert.deepEqual(ancestors(document), ["(screen)", "brand-area"]);
  click(row(document, "brand-area"));
  assert.deepEqual(ancestors(document), ["(screen)"]);
  key("Escape");
  assert.deepEqual(ancestors(document), []);
});

test("removed row ancestors", async () => {
  const { document, click } = await open("removed.html", { hash: "compare/default" });
  click(document.querySelector('.ss-layer.is-removed[data-el="status-message"]'));
  assert.ok(document.querySelector('.ss-layer.is-removed[data-el="status-message"]').classList.contains("is-selected"));
  assert.deepEqual(ancestors(document), ["(screen)", "feedback-area"]);
});

test("removed row uses old chain", async () => {
  const { document, click } = await open("moved.html", { hash: "compare/default" });
  // 옛 조부모 outer는 지금 버전에도 있지만 brand-area 아래로 옮겼다. 지금 부모 사슬을 따라가면 brand-area까지 칠한다
  assert.equal(row(document, "outer").getAttribute("data-parent"), "brand-area");
  assert.equal(row(document, "feedback-area").getAttribute("data-parent"), "outer");
  const removed = document.querySelector('.ss-layer.is-removed[data-el="status-message"]');
  assert.deepEqual(JSON.parse(removed.getAttribute("data-chain")), ["feedback-area", "outer"]);
  click(removed);
  assert.deepEqual(ancestors(document).sort(), ["(screen)", "feedback-area", "outer"].sort());
  assert.ok(!row(document, "brand-area").classList.contains("is-ancestor"));
  assert.ok(row(document, "outer").classList.contains("is-ancestor"));
});

test("chain is a JSON array: IDs with spaces stay whole", async () => {
  const { document, click } = await open("moved.html", { hash: "compare/default" });
  const removed = document.querySelector('.ss-layer.is-removed[data-el="status-message"]');
  row(document, "logo").setAttribute("data-el", "logo with space");
  removed.setAttribute("data-chain", JSON.stringify(["logo with space"]));
  click(removed);
  assert.deepEqual(ancestors(document).sort(), ["(screen)", "logo with space"].sort());
});

test("unparsable chain falls back to the parent walk", async () => {
  const { document, click } = await open("moved.html", { hash: "compare/default" });
  const removed = document.querySelector('.ss-layer.is-removed[data-el="status-message"]');
  removed.setAttribute("data-chain", "feedback-area outer");
  removed.setAttribute("data-parent", "logo");
  click(removed);
  // logo의 지금 부모 사슬(brand-area)을 따라간다. 공백으로 나눈 옛 형식은 읽지 않는다
  assert.deepEqual(ancestors(document).sort(), ["(screen)", "brand-area", "logo"].sort());
});

test("layer fold button still collapses children", async () => {
  const { document, click } = await open("inspect.html");
  const before = document.querySelector(".ss-layer.is-selected");
  const btn = row(document, "feedback-area").querySelector(".ss-layer-fold > .ss-fold");
  click(btn);
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  assert.equal(btn.textContent, "▸");
  assert.ok(row(document, "retry-button").hidden);
  assert.ok(row(document, "status-message").hidden);
  assert.ok(!row(document, "logo").hidden);
  assert.equal(document.querySelector(".ss-layer.is-selected"), before);
  click(btn);
  assert.ok(!row(document, "retry-button").hidden);
});

test("section toggle hides and shows the body", async () => {
  const { document, click } = await open("inspect.html");
  const btn = toggle(document, "checks");
  const body = document.getElementById("ss-panel-checks");
  const selected = document.querySelector(".ss-layer.is-selected");
  click(btn);
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  assert.ok(body.hidden);
  assert.equal(document.querySelector(".ss-layer.is-selected"), selected);
  click(btn);
  assert.equal(btn.getAttribute("aria-expanded"), "true");
  assert.ok(!body.hidden);
});

test("folded section keeps selection working", async () => {
  const { document, click } = await open("inspect.html");
  click(toggle(document, "layers"));
  click(document.querySelector('.ss-wire .ss-el[data-el="retry-button"]'));
  assert.equal(document.querySelector(".ss-layer.is-selected").getAttribute("data-el"), "retry-button");
  assert.ok(document.getElementById("ss-panel-layers").hidden);
  assert.equal(toggle(document, "layers").getAttribute("aria-expanded"), "false");
});

test("section toggle keeps focus", async () => {
  const { document, click } = await open("inspect.html", { narrow: true });
  click(document.getElementById("ss-panels"));
  const btn = toggle(document, "states");
  btn.focus();
  click(btn);
  assert.equal(btn.getAttribute("aria-expanded"), "false");
  assert.equal(document.activeElement, btn);
  assert.ok(document.body.classList.contains("is-panels-open"));
});
