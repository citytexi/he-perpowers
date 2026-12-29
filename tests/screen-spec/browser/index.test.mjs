// 화면 목록 버전 메뉴: 좁은 창에서도 열린 메뉴 목록이 조상의 overflow에 잘리지 않고 마지막 항목이 눌린다
import assert from "node:assert/strict";
import { test } from "node:test";
import { EPS, withPage } from "./harness.mjs";

test("version menu of the last row with a menu is not clipped at 240px", async () => {
  await withPage("index.html", { width: 240, height: 600 }, async (page) => {
    // 버전이 여럿이라 메뉴가 있는 A-002 줄
    const row = page.locator("tr.ss-index-row").filter({ has: page.locator("td.ss-index-id", { hasText: /^A-002$/ }) });
    assert.equal(await row.count(), 1, "A-002 row");
    const menu = row.locator("details.ss-menu");
    assert.equal(await menu.count(), 1, "A-002 menu");
    const height = await row.evaluate((el) => el.offsetHeight);
    await menu.locator("summary").click();
    assert.equal(await row.evaluate((el) => el.offsetHeight), height, "the open menu pushes the row");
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
    // 끊을 수 없는 긴 이름은 칸 안에서 줄을 바꾸고 열 폭을 바꾸지 않는다
    const cut = await page.evaluate(() => {
      const [id, name] = document.querySelectorAll("tr.ss-index-row td");
      const width = id.offsetWidth;
      name.textContent = "w".repeat(80);
      const ids = [...document.querySelectorAll("td.ss-index-id")].map((td) => td.offsetWidth);   // 앱마다 다른 표도 열이 맞는다
      return [id.offsetWidth - width, name.scrollWidth - name.clientWidth, Math.max(...ids) - Math.min(...ids)];
    });
    assert.deepEqual(cut, [0, 0, 0]);
    // 버전 열이 좁아도 칩·메뉴 단추 글자는 "v0 .1. 0"처럼 끊기지 않는다
    await page.evaluate(() => document.querySelectorAll("col.is-name").forEach((c) => { c.style.width = "80%"; }));
    const lines = await page.locator(".ss-index-versions .ss-chip, .ss-menu > summary").evaluateAll((els) => els.map((el) => {
      const range = document.createRange();
      range.selectNodeContents(el.firstChild);
      return range.getClientRects().length;
    }));
    assert.ok(lines.length > 0 && lines.every((n) => n === 1), `chip lines ${lines}`);
  });
});
