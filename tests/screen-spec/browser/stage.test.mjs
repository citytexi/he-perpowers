// 캔버스: 맞춤, 끌 여유, 현재 칸 보이기, 드래그·Space 이동, 기기 보기, 비교 모드 행·열
import assert from "node:assert/strict";
import { test } from "node:test";
import { EPS, near, rect, rects, withPage } from "./harness.mjs";

const STAGE = ".ss-stage";
const WIDE = { width: 1440, height: 900 };

const cell = (state, row = "after") => `.ss-row[data-row="${row}"] .ss-cell[data-state="${state}"]`;
const zoom = (page) => page.locator(".ss-zoom output").textContent().then((t) => parseInt(t, 10));
// 캔버스의 보이는 영역(스크롤 막대 제외)과 스크롤 값
const view = (page) => page.locator(STAGE).evaluate((el) => {
  const r = el.getBoundingClientRect();
  const left = r.left + el.clientLeft, top = r.top + el.clientTop;
  return { left, top, right: left + el.clientWidth, bottom: top + el.clientHeight, x: el.scrollLeft, y: el.scrollTop, center: el.closest(".ss-center").scrollTop };
});
const scrollTo = (page, x, y) => page.locator(STAGE).evaluate((el, p) => { [el.scrollLeft, el.scrollTop] = p; }, [x, y]);
async function pickState(page, state) {
  await page.click(`.ss-center .ss-tab[data-state="${state}"]`);
  await page.waitForFunction((s) => document.querySelector(".ss-center .ss-tab.is-active")?.dataset.state === s, state);
}

test("fit centers the row of frames and starts at its top; later state changes keep the zoom", async () => {
  await withPage("inspect.html", WIDE, async (page) => {
    const z = await zoom(page), v = await view(page), frames = await rect(page, ".ss-frames");
    assert.ok(z > 50 && z < 100, `zoom ${z}`);
    near((frames.left + frames.right) / 2, (v.left + v.right) / 2, "frames center");
    assert.ok(frames.left >= v.left && frames.right <= v.right, "frames do not fit");
    assert.ok(frames.top >= v.top && frames.top <= v.top + 24, `frames start ${frames.top - v.top}px below the top`);
    await scrollTo(page, 0, 0);
    await page.click('[data-zoom="fit"]');
    assert.deepEqual(await rect(page, ".ss-frames"), frames);
    await page.click('[data-zoom="in"]');
    await pickState(page, "offline");
    assert.equal(await zoom(page), z + 10);
  });
});

test("at the smallest fit the current state is on the left", async () => {
  await withPage("inspect.html", { width: 1100, height: 700, hash: "check-failed" }, async (page) => {
    assert.equal(await zoom(page), 50);
    near((await rect(page, cell("check-failed"))).left, (await view(page)).left + 12, "current cell left");
  });
});

test("half a canvas of room on every side, and a resize moves neither the content nor the zoom", async () => {
  await withPage("inspect.html", WIDE, async (page) => {
    const v = await view(page), w = v.right - v.left, h = v.bottom - v.top;
    await scrollTo(page, 0, 0);
    let f = await rect(page, ".ss-frames");
    assert.ok(f.left >= v.left + w / 2 - EPS && f.top >= v.top + h / 2 - EPS, "no room on the left or top");
    await scrollTo(page, 1e6, 1e6);
    f = await rect(page, ".ss-frames");
    assert.ok(f.right <= v.left + w / 2 + EPS && f.bottom <= v.top + h / 2 + EPS, "no room on the right or bottom");

    await scrollTo(page, w / 2 + 30, h / 2 + 40);
    const before = await rect(page, ".ss-frames"), z = await zoom(page);
    await page.setViewportSize({ width: 1240, height: 700 });
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    const after = await rect(page, ".ss-frames");
    near(after.left, before.left, "content left");
    near(after.top, before.top, "content top");
    assert.equal(await zoom(page), z);
  });
});

test("picking a state brings its cell into view beside the scrollbar, sideways only", async () => {
  for (const hash of ["", "compare/default"]) {
    await withPage("inspect.html", { width: 1440, height: 400, hash }, async (page) => {
      await page.click('[data-zoom="100"]');
      const start = await view(page);
      for (const state of ["offline", "default", "loading"]) {
        await pickState(page, state);
        const c = await rect(page, cell(state)), v = await view(page);
        assert.ok(c.left >= v.left - EPS && c.right <= v.right + EPS, `${hash} ${state}: ${c.left}..${c.right} outside ${v.left}..${v.right}`);
        assert.deepEqual([v.y, v.center], [start.y, start.center], `${hash} ${state}: scrolled down`);
      }
    });
  }
});

test("dragging the blank canvas pans; frames pan only with Space, and that click keeps the selection", async () => {
  await withPage("inspect.html", WIDE, async (page) => {
    const drag = async (x, y) => {
      const from = await view(page);
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x + 60, y + 40, { steps: 3 });
      await page.mouse.up();
      const to = await view(page);
      return [to.x - from.x, to.y - from.y];
    };
    const v = await view(page), f = await rect(page, ".ss-frames");
    assert.deepEqual(await drag(v.left + 40, (f.bottom + v.bottom) / 2), [-60, -40]);
    const el = await rect(page, `${cell("default")} .ss-el[data-el="logo"]`);
    const x = (el.left + el.right) / 2, y = (el.top + el.bottom) / 2;
    assert.deepEqual(await drag(x, y), [0, 0]);
    await page.click('.ss-layer[data-el="brand-area"]');
    await page.mouse.move(x, y);
    await page.keyboard.down("Space");
    assert.deepEqual(await drag(x, y), [-60, -40]);
    await page.keyboard.up("Space");
    assert.equal(await page.locator(".ss-layer.is-selected").getAttribute("data-el"), "brand-area");

    // 버튼을 캔버스 밖에서 떼어 pointerup을 놓쳐도 이동이 이어지지 않는다
    const moved = await page.locator(STAGE).evaluate((s) => {
      const send = (type, clientX, buttons) => s.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, pointerType: "mouse", clientX, clientY: 0, button: 0, buttons }));
      const at = s.scrollLeft;
      send("pointerdown", 0, 1);
      send("pointermove", 90, 0);
      return s.scrollLeft - at;
    });
    assert.equal(moved, 0);
  });
});

test("Space over the canvas does not press the focused button, but works in a checkbox", async () => {
  await withPage("inspect.html", WIDE, async (page) => {
    const v = await view(page), z = await zoom(page);
    await page.mouse.move(v.left + 40, v.top + 40);
    await page.focus('[data-zoom="in"]');
    await page.keyboard.press("Space");
    assert.equal(await zoom(page), z);
    assert.equal(await page.locator("body.is-space").count(), 0);
    await page.focus("#ss-pin");
    await page.keyboard.press("Space");
    assert.ok(await page.locator("#ss-pin").isChecked());
  });
});

test("each device changes the frame only", async () => {
  await withPage("inspect.html", WIDE, async (page) => {
    const look = () => page.evaluate(() => {
      const s = getComputedStyle(document.querySelector(".ss-frame"));
      return [document.querySelector('.ss-row[data-row="after"] .ss-frame').offsetWidth, s.fontSize, s.filter !== "none", getComputedStyle(document.body).filter];
    });
    const border = 2;
    for (const [device, w, font, dark] of [["small", 320, "14px", false], ["tablet", 768, "14px", false], ["font200", 360, "28px", false], ["dark", 360, "14px", true], ["phone", 360, "14px", false]]) {
      await page.selectOption("#ss-device", device);
      const [gotW, gotFont, gotDark, bodyFilter] = await look();
      assert.ok(Math.abs(gotW - w) <= border, `${device}: ${gotW}`);
      assert.deepEqual([gotFont, gotDark, bodyFilter], [font, dark, "none"], device);
    }
  });
});

test("compare stacks the versions, keeps states in one line, and names the version on every cell", async () => {
  await withPage("inspect.html", { ...WIDE, hash: "compare/default" }, async (page) => {
    const [before, after] = await Promise.all(["before", "after"].map((r) => rects(page, `.ss-row[data-row="${r}"] .ss-cell`)));
    assert.equal(before.length, after.length);
    before.forEach((b, i) => {
      near(b.top, before[0].top, "before row top");
      near(after[i].top, after[0].top, "after row top");
      near(b.left, after[i].left, "column left");
      assert.ok(b.bottom < after[i].top, "rows overlap");
    });
    assert.deepEqual(await page.locator(".ss-row-head:visible").allTextContents(), ["as-is · v0.0.1", "to-be · v0.1.0"]);
    const names = (r) => page.locator(`.ss-row[data-row="${r}"] .ss-frame-label`).evaluateAll((els) => [...new Set(els.map((el) => getComputedStyle(el, "::before").content))]);
    assert.deepEqual([await names("before"), await names("after")], [['"as-is · "'], ['"to-be · "']]);
  });
});
