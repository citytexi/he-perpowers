// 흐름 바 조건(.ss-flow-when): 두 줄을 넘쳐 잘린 조건만 탭으로 닿는다(tabindex). 창 크기가 바뀌면 다시 잰다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

// jsdom은 배치를 하지 않으므로 scrollHeight·clientHeight를 요소마다 정한다
function size(el, scroll, client) {
  Object.defineProperty(el, "scrollHeight", { configurable: true, get: () => scroll });
  Object.defineProperty(el, "clientHeight", { configurable: true, get: () => client });
}

test("static markup has no tabindex on conditions", async () => {
  const { document } = await open("inspect.html");
  const whens = [...document.querySelectorAll(".ss-flow-when")];
  assert.ok(whens.length >= 2);
  assert.ok(whens.every((w) => !w.hasAttribute("tabindex")));
  assert.ok(whens.every((w) => w.getAttribute("title")));
});

test("only clipped condition gets tabindex, and loses it when no longer clipped", async () => {
  const { window, document } = await open("inspect.html");
  const [clipped, fits] = document.querySelectorAll(".ss-flow-when");
  size(clipped, 60, 34);
  size(fits, 17, 17);
  window.dispatchEvent(new window.Event("resize"));
  assert.equal(clipped.getAttribute("tabindex"), "0");
  assert.ok(!fits.hasAttribute("tabindex"));
  size(clipped, 34, 34);
  window.dispatchEvent(new window.Event("resize"));
  assert.ok(!clipped.hasAttribute("tabindex"));
});

test("focused condition keeps tabindex while expanded", async () => {
  const { window, document } = await open("inspect.html");
  const [when] = document.querySelectorAll(".ss-flow-when");
  size(when, 60, 34);
  window.dispatchEvent(new window.Event("resize"));
  when.focus();
  assert.equal(document.activeElement, when);
  size(when, 60, 60);   // 포커스로 펼치면 안 잘린다
  window.dispatchEvent(new window.Event("resize"));
  assert.equal(when.getAttribute("tabindex"), "0");
  size(when, 60, 34);   // 포커스를 잃으면 다시 두 줄로 잘린다
  when.blur();
  assert.equal(when.getAttribute("tabindex"), "0");
});
