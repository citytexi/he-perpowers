// 와이어프레임 ID 핀 위치: 아이콘·로딩 핀이 요소 가운데에 놓이는지, 핀이 바로 위 요소와 겹치지 않는지
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open } from "./harness.mjs";

const OUTLINE = 4; // 요소 아래 윤곽 띠 높이(확대 전 px)

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

// layout.html을 1280×800, 기본 확대(맞춤)로 열고 핀을 켠다. 테스트가 끝나면 context를 닫는다
async function withPage(fn) {
  const { page, errors } = await open(browser, "layout.html", { width: 1280, height: 800 });
  try {
    await page.evaluate(() => document.body.classList.add("show-ids"));
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

// 보이는(높이 > 0) 요소마다 요소 상자(el)와 ::before 핀 상자(pin), 바로 앞 형제 상자(prev, 보이는 .ss-el일 때만), 확대 배율(scale).
// ::before는 DOM 상자가 없어 계산값으로 만든다. 기준 상자는 containing block인 .ss-el(position: relative)의 패딩 상자다.
// 계산값은 확대 전 px이라 요소 상자 폭 / offsetWidth로 구한 배율을 곱한다(프레임은 transform: scale로 확대된다)
function pinBox(page, selector) {
  return page.locator(selector).evaluateAll((els) => {
    const box = (r) => ({ left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height });
    const visible = (el) => el && el.matches(".ss-el") && el.getBoundingClientRect().height > 0;
    return els.filter(visible).map((el) => {
      const r = el.getBoundingClientRect();
      const s = getComputedStyle(el, "::before");
      const px = (v) => parseFloat(v) || 0;
      const scale = r.width / el.offsetWidth;
      const content = s.boxSizing === "border-box";
      const w = px(s.width) + (content ? 0 : px(s.paddingLeft) + px(s.paddingRight) + px(s.borderLeftWidth) + px(s.borderRightWidth));
      const h = px(s.height) + (content ? 0 : px(s.paddingTop) + px(s.paddingBottom) + px(s.borderTopWidth) + px(s.borderBottomWidth));
      const { e: tx, f: ty } = new DOMMatrixReadOnly(s.transform === "none" ? "" : s.transform);
      // bottom: calc(100% + 4px)은 패딩 상자 높이 + 4px로 풀려 있다: 핀 바닥 = 패딩 상자 위 - 4px
      const localLeft = el.clientLeft + px(s.left) + tx;
      const localBottom = el.clientTop + el.clientHeight - px(s.bottom) + ty;
      const pin = {
        left: r.left + localLeft * scale,
        right: r.left + (localLeft + w) * scale,
        top: r.top + (localBottom - h) * scale,
        bottom: r.top + localBottom * scale,
      };
      const p = el.previousElementSibling;
      return {
        id: el.dataset.el,
        horizontal: el.parentElement.classList.contains("direction-horizontal"),
        content: s.content,
        scale,
        el: box(r),
        pin,
        prev: visible(p) ? box(p.getBoundingClientRect()) : null,
      };
    });
  });
}

test("icon and loading pins are centered on their element", async () => {
  await withPage(async (page) => {
    const items = await pinBox(page, ".ss-el.ss-icon[data-el], .ss-el.ss-loading[data-el]");
    assert.ok(items.length > 0, "no visible icon or loading element");
    for (const { id, content, scale, el, pin } of items) {
      assert.notEqual(content, "none", `${id}: pin is not shown`);
      // 맞춤 확대(약 0.5배)로 어긋남이 작아 보이지 않게 확대 전 px로 되돌려 견준다
      const d = ((pin.left + pin.right) / 2 - (el.left + el.right) / 2) / scale;
      assert.ok(Math.abs(d) <= EPS, `${id}: pin center off by ${d} unscaled px (pin ${pin.left}..${pin.right}, el ${el.left}..${el.right})`);
    }
  });
});

test("a pin does not overlap the element above it or its outline band", async () => {
  await withPage(async (page) => {
    const items = (await pinBox(page, ".ss-el[data-el]")).filter((i) => !i.horizontal && i.prev);
    assert.ok(items.length > 0, "no visible element with a visible element above it");
    for (const { id, scale, pin, prev } of items) {
      // DESIGN.md: 윗 요소 아래 0~4px은 윤곽 띠 자리다. 확대 전 px로 견준다
      const d = (pin.top - prev.bottom) / scale;
      assert.ok(d >= OUTLINE - EPS, `${id}: pin is ${d} unscaled px below the element above, needs ${OUTLINE}`);
    }
  });
});
