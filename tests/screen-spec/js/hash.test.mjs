// 해시 정규화: 검사 모드에서만, 해시가 이미 있을 때만 다듬는다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

const tick = () => new Promise((r) => setTimeout(r, 0));

test("back to inspect normalizes hash", async () => {
  const { window, document, click } = await open("missing.html", { hash: "compare/empty" });
  const waiting = nextHash(window);
  click(document.querySelector('.ss-mode[data-mode="inspect"]'));
  await waiting;
  await tick();
  assert.equal(window.location.hash, "#default");
});

test("first version page reads compare hash as inspect", async () => {
  const { window } = await open("first.html", { hash: "compare/x" });
  await tick();
  assert.equal(window.location.hash, "#default");
});

test("unknown state hash normalized", async () => {
  const { window } = await open("inspect.html", { hash: "nope" });
  await tick();
  assert.equal(window.location.hash, "#default");
});

test("no hash stays empty", async () => {
  const { window } = await open("inspect.html");
  await tick();
  assert.equal(window.location.hash, "");
});

test("diff page keeps hash", async () => {
  const { window } = await open("diff.html", { hash: "nope" });
  await tick();
  assert.equal(window.location.hash, "#nope");
});

test("compare prefix not encoded", async () => {
  const { window } = await open("missing.html", { hash: "compare/nope" });
  await tick();
  assert.equal(window.location.hash, "#compare/default");
});

test("malformed percent encoding falls back to the default state", async () => {
  const { window } = await open("inspect.html", { hash: "%E0%A4%A" });
  await tick();
  assert.equal(window.location.hash, "#default");
});
