// Space 이동: 마우스가 캔버스 위일 때만 첫 keydown부터 동작한다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

test("space pans without moving first", async () => {
  const { body, key, document } = await open("inspect.html", { hover: true });
  const ev = key(" ");
  assert.ok(body.classList.contains("is-space"));
  assert.equal(ev.defaultPrevented, true);
  // 떼는 것도 막는다. 막지 않으면 포커스가 남은 버튼이 눌리는 브라우저가 있다
  let up = null;
  document.defaultView.addEventListener("keyup", (e) => { up = e.defaultPrevented; });
  key(" ", { up: true });
  assert.equal(up, true);
  assert.ok(!body.classList.contains("is-space"));
});

test("space off stage keeps default", async () => {
  const { body, key } = await open("inspect.html", { hover: false });
  const ev = key(" ");
  assert.ok(!body.classList.contains("is-space"));
  assert.equal(ev.defaultPrevented, false);
});
