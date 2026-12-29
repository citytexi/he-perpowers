// 브라우저 도우미 자체 시험: 페이지 예외를 놓치면 다른 테스트의 예외 확인이 모두 헛것이 된다
import assert from "node:assert/strict";
import { test } from "node:test";
import { withPage } from "./harness.mjs";

test("page script errors fail the test", async () => {
  await assert.rejects(withPage("inspect.html", {}, (page) => Promise.all([
    page.waitForEvent("pageerror"),
    page.evaluate(() => setTimeout(() => { throw new Error("boom"); })),
  ])), /boom/);
});
