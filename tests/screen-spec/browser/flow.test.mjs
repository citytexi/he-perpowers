// 흐름 바 배치: 가로 넘침·잘림이 없는지, 조건 없는 줄이 있어도 칸이 맞는지, 현재 노드가 보이는지, 낮은 창에서 캔버스 높이가 남고 흐름 바 끝 줄에 닿는지
import assert from "node:assert/strict";
import { test } from "node:test";
import { EPS, near, rect, rects, withPage as onPage } from "./harness.mjs";

const BAR = ".ss-flow-bar";
const WIDTHS = [900, 1100, 1280, 1300, 1400]; // 900: 패널이 접히는 좁은 창, 1300: 세 칸 최소 폭은 되지만 스크롤 막대 몫이 모자란 폭

const withPage = (opts, fn) => onPage("layout.html", opts, fn);

// 흐름 바의 grid 열 개수(3이면 3열, 1이면 세로 쌓기)
function columns(page) {
  return page.locator(BAR).evaluate((el) => getComputedStyle(el).gridTemplateColumns.trim().split(/\s+/).length);
}

for (const width of WIDTHS) {
  test(`flow bar fits, no node is clipped, and hops line up in each column at ${width}px`, async () => {
    await withPage({ width, height: 800 }, async (page) => {
      const size = await page.locator(BAR).evaluate((el) => ({ scroll: el.scrollWidth, client: el.clientWidth }));
      assert.ok(size.scroll <= size.client + EPS, `scrollWidth ${size.scroll} > clientWidth ${size.client}`);
      const bar = await rect(page, BAR);
      const nodes = await rects(page, ".ss-flow-node");
      assert.ok(nodes.length > 0);
      for (const n of nodes) {
        assert.ok(n.left >= bar.left - EPS, `node left ${n.left} < bar left ${bar.left}`);
        assert.ok(n.right <= bar.right + EPS, `node right ${n.right} > bar right ${bar.right}`);
      }
      // 노드는 min-width: 0에 줄임표라, 상자가 바 안에 있어도 아이콘만 남게 줄어 글이 잘릴 수 있다
      const texts = await page.locator(".ss-flow-node").evaluateAll((els) => els.map((el) => ({ text: el.textContent.trim(), scroll: el.scrollWidth, client: el.clientWidth })));
      for (const t of texts) {
        assert.ok(t.scroll - t.client <= EPS, `node text clipped: "${t.text}" scrollWidth ${t.scroll} > clientWidth ${t.client}`);
      }

      // 조건 없는 줄이 있어도 칸이 맞는다
      for (const side of ["in", "out"]) assert.equal(await page.locator(`.ss-flow-col.is-${side} .ss-flow-row:not(:has(.ss-flow-when))`).count(), 1);
      const out = await rects(page, ".ss-flow-col.is-out .ss-flow-hop");
      assert.equal(out.length, 6);
      for (const h of out) near(h.left, out[0].left, "is-out hop left");

      const hops = await rects(page, ".ss-flow-col.is-in .ss-flow-hop");
      assert.equal(hops.length, 6);
      const cols = await columns(page);
      assert.ok(cols === 3 || cols === 1, `unexpected column count ${cols}`);
      if (cols === 3) for (const h of hops) near(h.right, hops[0].right, "is-in hop right (three columns)");
      else for (const h of hops) near(h.left, hops[0].left, "is-in hop left (stacked)");
      // 쌓으면 진입 · 이 화면 · 다음이 위에서 아래로 이어지므로 화살표도 아래를 향한다
      const turned = await page.locator(".ss-flow-arrow").evaluateAll((els) => els.every((el) => Math.round(new DOMMatrixReadOnly(getComputedStyle(el).transform).b) === 1 && getComputedStyle(el).display !== "inline"));
      assert.equal(turned, cols === 1, "arrows point down only when stacked");
    });
  });
}

test("current node stays visible after scrolling the flow bar to the end (three columns)", async () => {
  await withPage({ width: 1600, height: 800 }, async (page) => {
    assert.equal(await columns(page), 3);
    const size = await page.locator(BAR).evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight }));
    assert.ok(size.scroll > size.client + EPS, `flow bar does not scroll: ${size.scroll} vs ${size.client}`);
    await page.locator(BAR).evaluate((el) => { el.scrollTop = el.scrollHeight; });
    const bar = await rect(page, BAR);
    const cur = await rect(page, ".ss-flow-node.is-current");
    assert.ok(cur.top >= bar.top - EPS, `current top ${cur.top} < bar top ${bar.top}`);
    assert.ok(cur.bottom <= bar.bottom + EPS, `current bottom ${cur.bottom} > bar bottom ${bar.bottom}`);
  });
});

// #92 "창 높이 350~700px에서 흐름 바 끝 줄에 닿는다". DESIGN.md(#91): 캔버스 최소 높이와 흐름 바가 다 들어가지 않으면
// 가운데 열(.ss-center) 전체가 세로로 스크롤한다. 그래서 가운데 열과 흐름 바를 끝까지 스크롤한 뒤 잰다
for (const height of [350, 500, 700]) {
  test(`canvas keeps height and the last flow line is reachable at ${height}px tall`, async () => {
    await withPage({ width: 1280, height }, async (page) => {
      const stage = await page.locator(".ss-stage").first().evaluate((el) => ({
        height: el.getBoundingClientRect().height,
        min: parseFloat(getComputedStyle(el).getPropertyValue("--ss-space-xl")) * 8, // DESIGN.md: 캔버스 최소 높이는 xl × 8
      }));
      assert.ok(stage.min > 0, `--ss-space-xl × 8 is ${stage.min}`);
      assert.ok(stage.height >= stage.min - EPS, `stage height ${stage.height} < xl × 8 = ${stage.min}`);

      const b = await page.locator(BAR).evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight, oy: getComputedStyle(el).overflowY }));
      // 이 픽스처의 흐름 바는 최대 높이를 넘으므로 늘 흐름 바 안에서 스크롤해야 한다
      assert.ok(b.scroll > b.client + EPS, `flow bar does not scroll: ${b.scroll} vs ${b.client}`);
      assert.ok(["auto", "scroll"].includes(b.oy), `bar overflow-y ${b.oy}`);
      // scrollTop 대입은 overflow: hidden에서도 움직이므로, 사용자가 스크롤할 수 있는지는 overflow-y로 따로 본다
      const c = await page.locator(".ss-center").evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight, oy: getComputedStyle(el).overflowY }));
      if (c.scroll > c.client) assert.ok(["auto", "scroll"].includes(c.oy), `center overflow-y ${c.oy}`);

      await page.evaluate((sel) => {
        const bar = document.querySelector(sel);
        bar.scrollTop = bar.scrollHeight;
        const center = document.querySelector(".ss-center");
        center.scrollTop = center.scrollHeight;
      }, BAR);
      const inner = await page.evaluate(() => window.innerHeight);
      const bar = await rect(page, BAR);
      assert.ok(bar.bottom <= inner + EPS, `bar bottom ${bar.bottom} > window ${inner}`);
      const nodes = await rects(page, ".ss-flow-node");
      const last = nodes[nodes.length - 1];
      assert.ok(last.top >= bar.top - EPS && last.bottom <= bar.bottom + EPS, `last node ${last.top}..${last.bottom} outside bar ${bar.top}..${bar.bottom}`);
      assert.ok(last.top >= 0 && last.bottom <= inner + EPS, `last node ${last.top}..${last.bottom} outside window ${inner}`);
    });
  });
}

test("a clipped condition is shown whole when focused", async () => {
  await withPage({ width: 1100, height: 800 }, async (page) => {
    // 글꼴마다 글자 폭이 달라, 어디서나 잘리도록 문구를 늘리고 창 크기를 바꿔 다시 재게 한다
    const when = page.locator(".ss-flow-when").first();
    await when.evaluate((el) => { el.textContent = "아주 긴 조건 문구 ".repeat(60); el.removeAttribute("tabindex"); });
    await page.setViewportSize({ width: 1120, height: 800 });
    await page.waitForFunction(() => document.querySelector(".ss-flow-when").hasAttribute("tabindex"));
    const hidden = () => when.evaluate((el) => el.scrollHeight - el.clientHeight);
    assert.ok(await hidden() > EPS, "the long condition is not clipped");
    await when.focus();
    assert.ok(await hidden() <= EPS, "the focused condition is still clipped");
  });
});

// 긴 화면 이름은 줄임표로 줄고, 조건은 8em, 노드 덩이는 12em 밑으로 줄지 않는다(이 화면 칸이 넓어도)
test("long screen names squeeze neither the conditions nor the nodes", async () => {
  for (const width of [900, 1100, 1300, 1600]) {
    await withPage({ width, height: 800 }, async (page) => {
      const got = await page.evaluate((sel) => {
        for (const n of document.querySelectorAll(".ss-flow-node")) n.lastChild.textContent = " 아주 긴 화면 이름".repeat(8);
        const bar = document.querySelector(sel);
        const em = (el) => el.getBoundingClientRect().width / parseFloat(getComputedStyle(bar).fontSize);
        return { over: bar.scrollWidth - bar.clientWidth, whens: [...bar.querySelectorAll(".ss-flow-when")].map(em), hops: [...bar.querySelectorAll(".ss-flow-hop")].map(em) };
      }, BAR);
      assert.ok(got.over <= EPS, `${width}: bar overflows by ${got.over}`);
      assert.ok(Math.min(...got.whens) >= 7.9, `${width}: condition ${Math.min(...got.whens)}em`);
      assert.ok(Math.min(...got.hops) >= 11.9, `${width}: node ${Math.min(...got.hops)}em`);
      if (await columns(page) === 3) {   // 한쪽 줄이 적어도 두 칸 머리는 같은 줄에 있다
        await page.evaluate(() => document.querySelectorAll(".ss-flow-col.is-in .ss-flow-row ~ .ss-flow-row").forEach((r) => r.remove()));
        const heads = await rects(page, ".ss-flow-col:not(.is-me) .ss-flow-head");
        near(heads[0].top, heads[1].top, "heads of both sides");
      }
    });
  }
});
