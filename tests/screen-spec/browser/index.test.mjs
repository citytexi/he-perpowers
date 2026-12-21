// 화면 목록 버전 메뉴: 좁은 창에서도 열린 메뉴 목록이 조상의 overflow에 잘리지 않고 마지막 항목이 눌린다
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open } from "./harness.mjs";

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

test("version menu of the last row with a menu is not clipped at 240px", async () => {
  const { page, errors } = await open(browser, "index.html", { width: 240, height: 600 });
  try {
    // 버전이 여럿이라 메뉴가 있는 A-002 줄
    const row = page.locator("tr.ss-index-row").filter({ has: page.locator("td.ss-index-id", { hasText: /^A-002$/ }) });
    assert.equal(await row.count(), 1, "A-002 row");
    const menu = row.locator("details.ss-menu");
    assert.equal(await menu.count(), 1, "A-002 menu");
    await menu.locator("summary").click();
    assert.equal(await menu.evaluate((el) => el.open), true, "menu is open");

    const items = menu.locator(".ss-menu-list li");
    assert.equal(await items.count(), 3, "A-002 has three versions");
    const last = items.last();
    await last.scrollIntoViewIfNeeded();

    const r = await page.evaluate(() => {
      const list = document.querySelector("tr.ss-index-row details.ss-menu[open] .ss-menu-list");
      const li = list.lastElementChild;
      const b = li.getBoundingClientRect();
      const hit = document.elementFromPoint((b.left + b.right) / 2, (b.top + b.bottom) / 2);
      const lb = list.getBoundingClientRect();
      const clips = [];
      for (let el = list.parentElement; el; el = el.parentElement) {
        const cs = getComputedStyle(el);
        if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
        const eb = el.getBoundingClientRect();
        clips.push({
          tag: el.tagName + "." + el.className, ox: cs.overflowX, oy: cs.overflowY,
          left: eb.left, top: eb.top, right: eb.right, bottom: eb.bottom,
        });
      }
      return { hitOk: !!hit && (hit === li || li.contains(hit)), list: { left: lb.left, top: lb.top, right: lb.right, bottom: lb.bottom }, clips };
    });
    assert.ok(r.hitOk, "last item center is not hit-testable (covered or clipped)");
    for (const c of r.clips) {
      const what = `${c.tag} (${c.ox}/${c.oy})`;
      if (c.ox !== "visible") assert.ok(r.list.left >= c.left - EPS && r.list.right <= c.right + EPS, `list x ${r.list.left}..${r.list.right} outside ${what} ${c.left}..${c.right}`);
      if (c.oy !== "visible") assert.ok(r.list.top >= c.top - EPS && r.list.bottom <= c.bottom + EPS, `list y ${r.list.top}..${r.list.bottom} outside ${what} ${c.top}..${c.bottom}`);
    }
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
});
