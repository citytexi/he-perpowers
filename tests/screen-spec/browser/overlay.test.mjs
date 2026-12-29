// 겹쳐 뜨는 요소(#93) 배치: 종류별 자리, 본문 배치가 그대로인지, 어두운 면, 클릭, 긴 내용과 긴 문구, 창 크기와 기기 보기
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open } from "./harness.mjs";

const BASE = 640; // 자리의 기준 높이(device-height)
const GAP = 24; // xl
const SIDE = 16; // lg
const KINDS = { "confirm-delete": "delete-dialog", sort: "sort-sheet", saved: "saved-toast", deleted: "undo-snackbar" };
const STATES = ["default", ...Object.keys(KINDS)];
const DEVICES = ["phone", "small", "tablet", "font200", "dark"];
const CLICK = { timeout: 5000 };

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

async function withPage(name, fn, opts = {}) {
  const { page, errors } = await open(browser, name, { width: 1440, height: 900, ...opts });
  try {
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

// 상태마다 프레임과 그 안 요소의 상자. 프레임 안쪽(테두리 안) 왼쪽 위가 원점이고 확대 전 px이다.
// els는 보이는 요소 전부(같은 ID가 여럿일 수 있어 배열), body는 그중 본문 요소, over는 보이는 겹침 요소, scrim은 어두운 면이다
function measure(page) {
  return page.evaluate((overlayIds) => {
    const out = {};
    for (const cell of document.querySelectorAll('.ss-row[data-row="after"] .ss-cell')) {
      const frame = cell.querySelector(".ss-frame");
      const f = frame.getBoundingClientRect();
      const scale = f.width / frame.offsetWidth;
      const x0 = f.left + frame.clientLeft * scale, y0 = f.top + frame.clientTop * scale;
      const box = (el) => {
        const r = el.getBoundingClientRect();
        return { left: (r.left - x0) / scale, top: (r.top - y0) / scale, right: (r.right - x0) / scale, bottom: (r.bottom - y0) / scale };
      };
      const els = [...cell.querySelectorAll(".ss-el[data-el]")].filter((el) => el.getBoundingClientRect().height > 0)
        .map((el) => ({ id: el.dataset.el, body: !el.closest(overlayIds.map((id) => `[data-el="${id}"]`).join(", ")), ...box(el) }));
      out[cell.dataset.state] = {
        frame: { left: 0, top: 0, right: frame.clientWidth, bottom: frame.clientHeight },
        els,
        body: els.filter((e) => e.body),
        over: els.filter((e) => overlayIds.includes(e.id)),
        scrim: [...cell.querySelectorAll(".ss-scrim")].map(box),
      };
    }
    return out;
  }, Object.values(KINDS));
}

function near(a, b, what) {
  assert.ok(Math.abs(a - b) <= EPS, `${what}: ${a} vs ${b}`);
}
function sameBox(a, b, what) {
  for (const side of ["left", "top", "right", "bottom"]) { near(a[side], b[side], `${what} ${side}`); }
}
function sameBoxes(a, b, what) {
  assert.ok(a.length > 0, `${what}: nothing to compare`);
  assert.deepEqual(a.map((e) => e.id), b.map((e) => e.id), what);
  a.forEach((e, i) => sameBox(e, b[i], `${what} ${e.id}`));
}
function inside(inner, outer, what) {
  assert.ok(inner.left >= outer.left - EPS && inner.right <= outer.right + EPS && inner.top >= outer.top - EPS && inner.bottom <= outer.bottom + EPS,
    `${what}: ${JSON.stringify(inner)} outside ${JSON.stringify(outer)}`);
}
// 그 상태에 뜬 겹침 요소 하나의 상자
function overlayOf(m, state) {
  assert.deepEqual(m[state].over.map((e) => e.id), [KINDS[state]], state);
  return m[state].over[0];
}
const center = (b) => ({ x: (b.left + b.right) / 2, y: (b.top + b.bottom) / 2 });
const width = (b) => b.right - b.left;

function el(page, state, id, row = "after") {
  return page.locator(`.ss-row[data-row="${row}"] .ss-cell[data-state="${state}"] .ss-el[data-el="${id}"]`).first();
}
// 상자가 제자리에 있어도 글자가 상자 밖으로 넘칠 수 있다
async function assertCopyFits(locator, what) {
  const [scroll, client] = await locator.evaluate((n) => [n.scrollWidth, n.clientWidth]);
  assert.ok(client > 0 && scroll <= client + EPS, `${what}: copy overflows its box: ${scroll} > ${client}`);
}
function selectedLayer(page) {
  return page.locator(".ss-layer.is-selected").evaluateAll((rows) => rows.map((r) => r.dataset.el));
}

test("each kind sits in its place", async () => {
  await withPage("overlay.html", async (page) => {
    const m = await measure(page);
    const frame = m.default.frame;
    const dialog = overlayOf(m, "confirm-delete"), sheet = overlayOf(m, "sort");
    const toast = overlayOf(m, "saved"), snackbar = overlayOf(m, "deleted");
    near(center(dialog).x, center(frame).x, "dialog center x");
    near(center(dialog).y, BASE / 2, "dialog center y");
    near(sheet.bottom, BASE, "sheet bottom");
    near(sheet.left, frame.left, "sheet left");
    near(sheet.right, frame.right, "sheet right");
    near(toast.bottom, BASE - GAP, "toast bottom");
    near(center(toast).x, center(frame).x, "toast center x");
    near(snackbar.bottom, BASE - GAP, "snackbar bottom");
    near(width(snackbar), width(frame) - 2 * SIDE, "snackbar width");
    assert.ok(width(toast) < width(snackbar) - EPS, `toast ${width(toast)} is not narrower than snackbar ${width(snackbar)}`);
  });
});

test("body layout does not depend on overlay", async () => {
  let plain;
  await withPage("overlay-plain.html", async (page) => { plain = await measure(page); });
  await withPage("overlay.html", async (page) => {
    const m = await measure(page);
    assert.deepEqual(Object.keys(m), STATES);
    for (const s of STATES) { sameBoxes(m[s].body, plain[s].body, s); }
  });
});

test("scrim only behind blockers, over the whole frame", async () => {
  for (const name of ["overlay.html", "overlay-long.html"]) {
    await withPage(name, async (page) => {
      const m = await measure(page);
      assert.deepEqual(STATES.filter((s) => m[s].scrim.length > 0), ["confirm-delete", "sort"], name);
      for (const s of ["confirm-delete", "sort"]) {
        assert.equal(m[s].scrim.length, 1);
        sameBox(m[s].scrim[0], m[s].frame, `${name} ${s} scrim`);
      }
    });
  }
});

test("dimmed body element is selectable", async () => {
  await withPage("overlay.html", async (page) => {
    for (const id of ["todo-title", "sort-newest"]) {
      await el(page, "sort", id).click(CLICK);
      assert.deepEqual(await selectedLayer(page), [id]);
    }
  });
});

test("long body keeps the dialog at the base height", async () => {
  await withPage("overlay-long.html", async (page) => {
    const m = await measure(page);
    near(center(overlayOf(m, "confirm-delete")).y, BASE / 2, "dialog center y");
    near(overlayOf(m, "saved").bottom, BASE - GAP, "toast bottom");
    const last = m["confirm-delete"].body.at(-1);
    assert.ok(last.top > BASE, `body ends at ${last.bottom}, not below the base height`);
    inside(last, m["confirm-delete"].frame, "last body element");
  });
});

test("tall sheet grows the frame, pin stays inside", async () => {
  await withPage("overlay-long.html", async (page) => {
    await page.locator("#ss-pin").check();
    await page.locator('.ss-layer[data-el="sort-sheet"]').click();
    const m = await measure(page);
    const sheet = overlayOf(m, "sort"), frame = m.sort.frame;
    assert.ok(sheet.bottom > BASE + EPS, `sheet ends at ${sheet.bottom}, not taller than the base height`);
    assert.ok(m.sort.body.every((e) => e.bottom < sheet.bottom), "the body, not the sheet, grows the frame");
    inside(sheet, frame, "sheet");
    // 핀 ::before는 DOM 상자가 없어 계산값으로 만든다. 핀 바닥 = 요소 아래 - bottom
    const pin = await el(page, "sort", "sort-sheet").evaluate((n) => {
      const s = getComputedStyle(n, "::before");
      return { content: s.content, up: parseFloat(s.bottom) + parseFloat(s.height), height: parseFloat(s.height) };
    });
    assert.equal(pin.content, '"sort-sheet"');
    assert.ok(pin.height > 0, "pin has no box");
    assert.ok(sheet.bottom - pin.up >= frame.top - EPS, `pin top ${sheet.bottom - pin.up} is above the frame`);
  });
});

test("unbreakable copy does not widen the frame", async () => {
  let normal;
  await withPage("overlay.html", async (page) => { normal = await measure(page); });
  await withPage("overlay-long.html", async (page) => {
    const m = await measure(page);
    for (const s of STATES) { near(width(m[s].frame), width(normal[s].frame), `${s} frame width`); }
    for (const [s, copy] of [["confirm-delete", "dialog-text"], ["saved", "toast-text"]]) {
      const o = overlayOf(m, s);
      assert.ok(o.left >= m[s].frame.left - EPS && o.right <= m[s].frame.right + EPS, `${s}: ${o.left}..${o.right} outside the frame`);
      inside(m[s].els.find((e) => e.id === copy), o, copy);
      await assertCopyFits(el(page, s, copy), copy);
    }
    // 본문의 긴 문구가 격자 열을 넓히면 겹침 요소의 자리가 밀린다
    near(center(overlayOf(m, "confirm-delete")).x, center(m["confirm-delete"].frame).x, "dialog center x");
  });
});

test("unbreakable button and link labels stay inside a horizontal overlay", async () => {
  await withPage("overlay-long.html", async (page) => {
    const m = await measure(page);
    const snackbar = overlayOf(m, "deleted");
    near(width(snackbar), width(m.deleted.frame) - 2 * SIDE, "snackbar width");
    inside(m.deleted.els.find((e) => e.id === "undo-button"), snackbar, "undo-button");
    await assertCopyFits(el(page, "deleted", "undo-button").locator(".ss-btn"), "undo-button");
    inside(m.deleted.els.find((e) => e.id === "undo-link"), snackbar, "undo-link");
    await assertCopyFits(el(page, "deleted", "undo-link"), "undo-link");
  });
});

test("hidden overlay lets clicks through", async () => {
  await withPage("overlay.html", async (page) => {
    await page.locator("#ss-show-hidden").check();
    const m = await measure(page);
    const dialog = m.default.over.find((e) => e.id === "delete-dialog"), add = m.default.body.find((e) => e.id === "add-button");
    const c = center(add);
    assert.ok(c.x > dialog.left && c.x < dialog.right && c.y > dialog.top && c.y < dialog.bottom, "add-button is not under the hidden dialog");
    // todo-title은 층 아래, add-button은 숨은 다이얼로그 바로 아래다
    for (const id of ["todo-title", "add-button"]) {
      await el(page, "default", id).click(CLICK);
      assert.deepEqual(await selectedLayer(page), [id]);
    }
    const background = await el(page, "default", "delete-dialog").locator("> .ss-box").evaluate((n) => getComputedStyle(n).backgroundColor);
    assert.equal(background, "rgba(0, 0, 0, 0)");
    assert.deepEqual(m.default.scrim, []);
  });
});

test("removed overlay is opaque in compare", async () => {
  await withPage("overlay-removed.html", async (page) => {
    const dialog = el(page, "confirm-delete", "delete-dialog", "before");
    const got = await dialog.evaluate((n) => ({ removed: n.classList.contains("d-del"), opacity: getComputedStyle(n).opacity, height: n.offsetHeight }));
    assert.ok(got.height > 0, "removed dialog is not shown");
    assert.ok(got.removed, "dialog is not marked removed");
    assert.equal(got.opacity, "1");
  }, { hash: "compare/default" });
});

test("resize keeps the places", async () => {
  await withPage("overlay.html", async (page) => {
    const first = await measure(page);
    for (const [w, h] of [[1000, 700], [1440, 900]]) {
      await page.setViewportSize({ width: w, height: h });
      const now = await measure(page);
      for (const s of STATES) {
        sameBox(now[s].frame, first[s].frame, `${w}x${h} ${s} frame`);
        sameBoxes(now[s].els, first[s].els, `${w}x${h} ${s}`);
        assert.equal(now[s].scrim.length, first[s].scrim.length, `${w}x${h} ${s} scrim count`);
        now[s].scrim.forEach((b) => sameBox(b, now[s].frame, `${w}x${h} ${s} scrim`));
      }
    }
  });
});

test("every device keeps overlays inside the frame", async () => {
  for (const name of ["overlay.html", "overlay-long.html"]) {
    await withPage(name, async (page) => {
      for (const d of DEVICES) {
        await page.selectOption("#ss-device", d);
        const m = await measure(page);
        for (const s of Object.keys(KINDS)) { inside(overlayOf(m, s), m[s].frame, `${name} ${d} ${s}`); }
      }
    });
  }
});
