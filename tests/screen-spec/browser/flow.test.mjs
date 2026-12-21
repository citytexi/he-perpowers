// 흐름 바 배치: 가로 넘침·잘림이 없는지, 조건 없는 줄이 있어도 칸이 맞는지, 현재 노드가 보이는지, 낮은 창에서 캔버스 높이가 남고 흐름 바 끝 줄에 닿는지
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open, rect, rects } from "./harness.mjs";

const BAR = ".ss-flow-bar";
const WIDTHS = [900, 1100, 1280, 1300, 1400]; // 900: 패널이 접히는 좁은 창, 1300: 세 칸 최소 폭은 되지만 스크롤 막대 몫이 모자란 폭

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

// 페이지를 열고 테스트가 끝나면 context를 닫는다
async function withPage(opts, fn) {
  const { page, errors } = await open(browser, "layout.html", opts);
  try {
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

// 흐름 바의 grid 열 개수(3이면 3열, 1이면 세로 쌓기)
function columns(page) {
  return page.locator(BAR).evaluate((el) => getComputedStyle(el).gridTemplateColumns.trim().split(/\s+/).length);
}

function near(a, b, what) {
  assert.ok(Math.abs(a - b) <= EPS, `${what}: ${a} vs ${b}`);
}

for (const width of WIDTHS) {
  test(`flow bar has no horizontal overflow and no clipped node at ${width}px`, async () => {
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
    });
  });

  test(`flow hops line up in each column even with a row without condition at ${width}px`, async () => {
    await withPage({ width, height: 800 }, async (page) => {
      const out = await rects(page, ".ss-flow-col.is-out .ss-flow-hop");
      assert.equal(out.length, 6);
      for (const h of out) near(h.left, out[0].left, "is-out hop left");

      const hops = await rects(page, ".ss-flow-col.is-in .ss-flow-hop");
      assert.equal(hops.length, 6);
      const cols = await columns(page);
      assert.ok(cols === 3 || cols === 1, `unexpected column count ${cols}`);
      if (cols === 3) for (const h of hops) near(h.right, hops[0].right, "is-in hop right (three columns)");
      else for (const h of hops) near(h.left, hops[0].left, "is-in hop left (stacked)");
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
