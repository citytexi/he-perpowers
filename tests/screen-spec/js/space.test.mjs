// Space 이동: 마우스가 캔버스 위일 때만 첫 keydown부터 동작한다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

test("space pans without moving first", async () => {
  const { body, key } = await open("inspect.html", { hover: true });
  const ev = key(" ");
  assert.ok(body.classList.contains("is-space"));
  assert.equal(ev.defaultPrevented, true);
});

test("space off stage keeps default", async () => {
  const { body, key } = await open("inspect.html", { hover: false });
  const ev = key(" ");
  assert.ok(!body.classList.contains("is-space"));
  assert.equal(ev.defaultPrevented, false);
});
