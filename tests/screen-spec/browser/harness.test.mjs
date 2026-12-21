// 브라우저 도우미 자체 시험: 실제 배치가 나오는지, 페이지 예외를 모으는지, 브라우저가 없으면 실패하는지
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { launch, open, rect } from "./harness.mjs";

const INSTALL = "npx playwright-core install --only-shell chromium";
let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

test("opens inspect fixture in a real browser and lays out the flow bar", async () => {
  const { page, errors } = await open(browser, "inspect.html");
  const bar = await rect(page, ".ss-flow-bar");
  assert.ok(bar.width > 0 && bar.height > 0); // jsdom이면 0
  assert.deepEqual(errors, []);
});

test("page script errors are collected", async () => {
  const { page, errors } = await open(browser, "inspect.html");
  await Promise.all([
    page.waitForEvent("pageerror"),
    page.evaluate(() => setTimeout(() => { throw new Error("boom"); })),
  ]);
  assert.ok(errors.some((e) => String(e).includes("boom")));
});

test("missing browser fails with the install command", () => {
  // 빈 브라우저 폴더를 가리킨 자식 프로세스에서 launch()를 부른다
  const empty = mkdtempSync(join(tmpdir(), "ss-no-browser-"));
  try {
    const url = pathToFileURL(join(import.meta.dirname, "harness.mjs")).href;
    const r = spawnSync(process.execPath, ["--input-type=module", "-e", `import { launch } from ${JSON.stringify(url)}; await launch();`], {
      env: { ...process.env, PLAYWRIGHT_BROWSERS_PATH: empty },
      encoding: "utf-8",
      timeout: 60000,
    });
    assert.notEqual(r.status, 0);
    assert.ok(r.stderr.includes(INSTALL), r.stderr);
  } finally {
    rmSync(empty, { recursive: true, force: true });
  }
});

test("layout fixture has many flow rows, a row without condition per side, icon and loading", async () => {
  const { page } = await open(browser, "layout.html");
  assert.equal(await page.locator(".ss-flow-col.is-in .ss-flow-row").count(), 6);
  assert.equal(await page.locator(".ss-flow-col.is-out .ss-flow-row").count(), 6);
  assert.equal(await page.locator(".ss-flow-col.is-in .ss-flow-row:not(:has(.ss-flow-when))").count(), 1);
  assert.equal(await page.locator(".ss-flow-col.is-out .ss-flow-row:not(:has(.ss-flow-when))").count(), 1);
  assert.ok(await page.locator(".ss-el.ss-icon[data-el]").count() >= 1);
  assert.ok(await page.locator(".ss-el.ss-loading[data-el]").count() >= 1);
});
