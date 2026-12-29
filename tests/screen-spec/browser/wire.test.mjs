// 와이어프레임 본문과 선택 표시(#99): 끊을 수 없는 긴 문구, 숨은 요소의 선택 윤곽, 레이어 줄의 종류 꼬리표
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open } from "./harness.mjs";

const NAMES = ["text", "button", "link", "input", "icon", "image"];
const DEVICES = ["phone", "small", "tablet", "font200", "dark"];

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

async function withPage(name, fn, opts = {}) {
  const { page, errors } = await open(browser, name, { width: 1440, height: 900, ...opts });
  page.setDefaultTimeout(5000);
  try {
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

for (const direction of ["horizontal", "vertical", "stack"]) {
  test(`unbreakable copy stays inside a ${direction} body container`, async () => {
    await withPage("longlabel.html", async (page) => {
      for (const d of DEVICES) {
        await page.selectOption("#ss-device", d);
        const got = await page.evaluate((id) => {
          const x = (el) => { const r = el.getBoundingClientRect(); return { left: r.left, right: r.right }; };
          const outer = document.querySelector(`.ss-row[data-row="after"] .ss-cell .ss-el[data-el="${id}"]`);
          return {
            frame: x(outer.closest(".ss-frame")), box: x(outer),
            // 글자가 상자 밖으로 나가는지는 안쪽 요소까지 봐야 안다. 인라인 요소는 clientWidth가 0이라 상자만 본다
            els: [...outer.querySelectorAll(".ss-el")].map((el) => ({
              id: el.dataset.el, ...x(el), over: Math.max(...[el, ...el.querySelectorAll("*")].map((n) => n.clientWidth ? n.scrollWidth - n.clientWidth : 0)),
            })),
          };
        }, `long-${direction}`);
        assert.deepEqual(got.els.map((e) => e.id), NAMES.map((n) => `long-${direction}-${n}`));
        for (const e of [{ id: "container", over: 0, ...got.box }, ...got.els]) {
          const outer = e.id === "container" ? got.frame : got.box;
          assert.ok(e.right > e.left, `${d} ${e.id} has no box`);
          assert.ok(e.left >= outer.left - EPS && e.right <= outer.right + EPS, `${d} ${e.id}: ${e.left}..${e.right} outside ${outer.left}..${outer.right}`);
          assert.ok(e.over <= EPS, `${d} ${e.id}: copy overflows by ${e.over}`);
        }
      }
    });
  });
}

// 보이는 상태마다 요소에서 프레임까지 opacity를 곱한 값
function strength(page, id) {
  return page.locator(`.ss-row[data-row="after"] .ss-el[data-el="${id}"]`).evaluateAll((els) => els.map((el) => {
    let product = 1;
    for (let n = el; n && !n.classList.contains("ss-frame"); n = n.parentElement) { product *= Number(getComputedStyle(n).opacity); }
    return { hidden: el.classList.contains("is-hidden"), visible: getComputedStyle(el).visibility === "visible" && el.offsetHeight > 0, product };
  }));
}

// 겹침 요소의 안쪽, 겹침 요소 자신, 본문 요소(숨은 컨테이너의 자식이라 흐림이 두 번 걸리던 것)
for (const [name, id, other] of [["overlay.html", "dialog-text", null], ["overlay.html", "delete-dialog", "sort-sheet"], ["inspect.html", "status-message", "retry-button"]]) {
  test(`selection outline of a hidden ${id} is not faded`, async () => {
    await withPage(name, async (page) => {
      await page.locator("#ss-show-hidden").check();
      const faded = (list) => list.filter((e) => e.hidden).every((e) => e.product < 1);
      const before = await strength(page, id);
      assert.ok(before.some((e) => e.hidden), `${id} is never hidden`);
      assert.ok(faded(before), "an unselected hidden element is not faded");
      await page.locator(`.ss-layer[data-el="${id}"]`).click();
      for (const e of await strength(page, id)) {
        assert.ok(e.visible, `${id} is not visible`);
        assert.equal(e.product, 1, `${id} opacity`);
      }
      if (other) { assert.ok(faded(await strength(page, other)), `${other} lost its fade`); }   // 고르지 않은 요소는 그대로 흐리다
    });
  });
}

// 꼬리표 테두리와 줄 바탕의 WCAG 대비. 선택 바탕은 반투명이라 불투명한 조상까지 겹쳐 합친다
function tagContrast(row) {
  return row.evaluate((n) => {
    const rgba = (c) => { const v = c.match(/[\d.]+/g).map(Number); return v.length === 3 ? [...v, 1] : v; };
    const lum = (c) => c.slice(0, 3).map((v) => v / 255).map((v) => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
      .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    const layers = [];
    for (let e = n; e; e = e.parentElement) {
      layers.unshift(rgba(getComputedStyle(e).backgroundColor));
      if (layers[0][3] === 1) { break; }
    }
    const ground = layers.reduce((under, [r, g, b, a]) => [r, g, b].map((v, i) => v * a + under[i] * (1 - a)), [0, 0, 0]);
    const a = lum(rgba(getComputedStyle(n.querySelector(".ss-layer-tag")).borderTopColor)), b = lum(ground);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  });
}

test("layer tag border stands out on hovered and selected rows", async () => {
  await withPage("overlay.html", async (page) => {
    const row = page.locator('.ss-layer[data-el="sort-sheet"]');
    await row.hover();
    const hovered = await tagContrast(row);
    await row.click();
    await page.mouse.move(700, 5);
    const selected = await tagContrast(row);
    assert.ok(hovered >= 3 && selected >= 3, `hovered ${hovered}, selected ${selected}`);
  });
});
