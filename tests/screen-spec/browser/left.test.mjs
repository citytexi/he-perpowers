// 왼쪽 패널 배치(#94): 상태 전이·검사 섹션이 제 안에서 스크롤하고 제목이 남는지, 현재 상태가 보이게 옮겨지는지,
// 낮은 창에서 끝까지 닿는지, 짧은 화면의 배치는 그대로인지
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { EPS, launch, open, rect } from "./harness.mjs";

const LAST = "step-16"; // states.html의 마지막 상태
const STATES = "#ss-panel-states";
const SCROLLS = ["auto", "scroll"];

let browser;
before(async () => { browser = await launch(); });
after(async () => { await browser?.close(); });

// 페이지를 열고 테스트가 끝나면 context를 닫는다. 좁은 창이면 "패널" 버튼으로 패널을 연다
async function withPage(name, opts, fn) {
  const { page, errors } = await open(browser, name, opts);
  try {
    if (opts.width < 1100 && opts.openPanels !== false) await page.click("#ss-panels");
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

// 왼쪽 패널과 섹션마다의 상자·스크롤 값
function measure(page) {
  return page.evaluate(() => {
    const box = (el) => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, height: r.height }; };
    const scroll = (el) => ({ scroll: el.scrollHeight, client: el.clientHeight, top: el.scrollTop, oy: getComputedStyle(el).overflowY });
    const left = document.querySelector(".ss-left");
    const out = { left: { ...box(left), ...{ s: scroll(left) } } };
    for (const p of left.querySelectorAll(".ss-panel")) {
      const body = p.querySelector(".ss-panel-body");
      out[p.dataset.panel] = { ...box(p), head: box(p.querySelector("h2")), body: { ...box(body), ...{ s: scroll(body) } } };
    }
    return out;
  });
}

function near(a, b, what) {
  assert.ok(Math.abs(a - b) <= EPS, `${what}: ${a} vs ${b}`);
}
function inside(inner, outer, what) {
  assert.ok(inner.top >= outer.top - EPS && inner.bottom <= outer.bottom + EPS, `${what}: ${inner.top}..${inner.bottom} outside ${outer.top}..${outer.bottom}`);
}
function toggle(page, id) { return page.click(`[aria-controls="ss-panel-${id}"]`); }

// 현재 상태 노드가 상태 전이 본문의 보이는 영역 안에 있는지
async function assertCurrentVisible(page, id) {
  const node = await page.evaluate(() => {
    const n = document.querySelector(".ss-node.is-current");
    const r = n.querySelector("rect").getBoundingClientRect();
    return { id: n.getAttribute("data-state"), top: r.top, bottom: r.bottom };
  });
  assert.equal(node.id, id);
  assert.ok(node.bottom > node.top, "current node has no box");
  inside(node, (await measure(page)).states.body, "current node");
}
function setScroll(page, selector, value) {
  return page.locator(selector).evaluate((el, v) => { el.scrollTop = v === "end" ? el.scrollHeight : v; }, value);
}

for (const [width, height] of [[1440, 900], [1440, 500], [375, 667]]) {
  test(`states and checks scroll inside themselves and keep their heads at ${width}x${height}`, async () => {
    await withPage("states.html", { width, height }, async (page) => {
      const m = await measure(page);
      assert.ok(m.left.s.scroll <= m.left.s.client + EPS, `left panel scrolls: ${m.left.s.scroll} > ${m.left.s.client}`);
      for (const id of ["states", "checks"]) {
        const { s } = m[id].body;
        assert.ok(s.scroll > s.client + EPS, `${id} does not overflow: ${s.scroll} vs ${s.client}`);
        assert.ok(SCROLLS.includes(s.oy), `${id} overflow-y ${s.oy}`);
        await setScroll(page, `#ss-panel-${id}`, "end");
        const moved = await measure(page);
        assert.ok(moved[id].body.s.top > 0, `${id} did not scroll`);
        near(moved[id].head.top, m[id].head.top, `${id} head top`);
        inside(moved[id].head, moved.left, `${id} head`);
        near(moved.layers.top, m.layers.top, "layers top");
        const last = await page.evaluate((sel) => {
          const all = document.querySelectorAll(sel);
          const r = all[all.length - 1].getBoundingClientRect();
          return { top: r.top, bottom: r.bottom };
        }, id === "states" ? ".ss-node rect" : ".ss-check");
        // 쌓인 패널의 본문은 마지막 노드와 아래 여백보다 낮을 수 있어 끝(바닥)에 닿는지만 본다
        inside(width <= 581 ? { top: last.bottom, bottom: last.bottom } : last, moved[id].body, `${id} last item`);
      }
    });
  });
}

test("the whole left panel still scrolls to the last check in a very short window", async () => {
  await withPage("states.html", { width: 1440, height: 300 }, async (page) => {
    const m = await measure(page);
    assert.ok(m.left.s.scroll > m.left.s.client + EPS, "left panel does not overflow");
    assert.ok(SCROLLS.includes(m.left.s.oy), `left overflow-y ${m.left.s.oy}`);
    // 섹션이 제목만 남게 줄지 않는다
    for (const id of ["layers", "states", "checks"]) assert.ok(m[id].body.height >= m[id].head.height, `${id} body ${m[id].body.height}`);
    // 섹션들이 최소 높이로 줄어 있다: 섹션 안에서 스크롤하고, 패널은 그 합만큼만 스크롤한다
    for (const id of ["states", "checks"]) assert.ok(m[id].body.s.scroll > m[id].body.s.client + EPS, `${id} does not scroll inside`);
    await setScroll(page, "#ss-panel-checks", "end");
    await setScroll(page, ".ss-left", "end");
    const end = await measure(page);
    inside(end.checks, end.left, "checks section");
    const last = await page.locator(".ss-check").last().evaluate((el) => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom }; });
    // 두 줄 경고는 최소 본문 높이보다 클 수 있어 끝(바닥)에 닿는지만 본다
    inside({ top: last.bottom, bottom: last.bottom }, end.checks.body, "last check bottom");
  });
});

test("current state is revealed on load, on state change, and only when hidden", async () => {
  await withPage("states.html", { width: 1440, height: 900, hash: LAST }, async (page) => {
    await assertCurrentVisible(page, LAST);
    await page.click('.ss-center .ss-tab[data-state="default"]');
    await page.waitForFunction(() => document.querySelector(".ss-node.is-current")?.getAttribute("data-state") === "default");
    await assertCurrentVisible(page, "default");
    // 이미 다 보이는 상태를 누르면 움직이지 않는다
    const before = (await measure(page)).states.body.s.top;
    await page.click('.ss-node[data-state="loading"]');
    await page.waitForFunction(() => document.querySelector(".ss-node.is-current")?.getAttribute("data-state") === "loading");
    near((await measure(page)).states.body.s.top, before, "scrollTop after picking a visible state");
  });
});

test("current state is revealed when the section is unfolded", async () => {
  await withPage("states.html", { width: 1440, height: 900 }, async (page) => {
    await toggle(page, "states");
    await page.click(`.ss-center .ss-tab[data-state="${LAST}"]`);
    await page.waitForFunction((id) => document.querySelector(".ss-node.is-current")?.getAttribute("data-state") === id, LAST);
    await toggle(page, "states");
    await assertCurrentVisible(page, LAST);
  });
});

test("current state is revealed when narrow panels open", async () => {
  await withPage("states.html", { width: 375, height: 667, hash: LAST }, async (page) => {
    await assertCurrentVisible(page, LAST);
  });
});

test("current state is revealed when a narrow window widens", async () => {
  await withPage("states.html", { width: 900, height: 700, hash: LAST, openPanels: false }, async (page) => {
    await page.setViewportSize({ width: 1440, height: 700 });
    await page.waitForFunction((sel) => document.querySelector(sel).scrollTop > 0, STATES, { timeout: 5000 });
    await assertCurrentVisible(page, LAST);
  });
});

test("reveal does not scroll the whole left panel, and resizing keeps the user's position", async () => {
  await withPage("states.html", { width: 1440, height: 300, hash: LAST }, async (page) => {
    assert.equal((await measure(page)).left.s.top, 0);
  });
  await withPage("states.html", { width: 1440, height: 900, hash: LAST }, async (page) => {
    await setScroll(page, STATES, 0);
    await page.setViewportSize({ width: 1440, height: 600 });
    // resize 이벤트와 그 뒤 그리기까지 기다린다
    await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
    assert.equal((await measure(page)).states.body.s.top, 0);
  });
});

test("folding layers gives its room to the others without stretching them", async () => {
  await withPage("states.html", { width: 1440, height: 1200 }, async (page) => {
    const open = await measure(page);
    await toggle(page, "layers");
    const m = await measure(page);
    near(m.layers.height, m.layers.head.height, "folded layers height");
    assert.ok(m.states.height > open.states.height + EPS, "states did not grow");
    assert.ok(m.left.s.scroll <= m.left.s.client + EPS, "left panel scrolls");
    await toggle(page, "checks");
    const only = await measure(page);
    near(only.states.body.s.scroll, only.states.body.s.client, "states body fits its content");
    assert.ok(only.checks.bottom < only.left.bottom - EPS, "sections are stretched to fill the panel");
  });
});

test("a short screen keeps its layout: layers fill the rest and nothing else scrolls", async () => {
  await withPage("inspect.html", { width: 1440, height: 900 }, async (page) => {
    const m = await measure(page);
    assert.ok(m.left.s.scroll <= m.left.s.client + EPS, "left panel scrolls");
    for (const id of ["states", "checks"]) assert.ok(m[id].body.s.scroll <= m[id].body.s.client + EPS, `${id} scrolls`);
    near(m.layers.top, m.left.top, "layers top");
    near(m.states.top, m.layers.bottom, "states top");
    near(m.checks.top, m.states.bottom, "checks top");
    near(m.checks.bottom, m.left.bottom, "checks bottom");
    assert.ok(m.layers.height > m.states.height, "layers do not fill the rest");
  });
});

// 막대가 폭을 줄이면 경고 글의 줄이 늘어, 자리가 충분해진 뒤에도 막대가 남을 수 있다(막대가 폭을 차지하는 환경)
test("sections lose their scrollbar once there is room again", async () => {
  await withPage("first.html", { width: 1440, height: 1100 }, async (page) => {
    const fresh = await measure(page);
    assert.ok(fresh.checks.body.s.scroll <= fresh.checks.body.s.client + EPS, "checks overflow in a fresh 1100px window");
    await page.setViewportSize({ width: 1440, height: 700 });
    const low = await measure(page);
    assert.ok(low.checks.body.s.scroll > low.checks.body.s.client + EPS, "checks do not overflow at 700px");
    await page.setViewportSize({ width: 1440, height: 1100 });
    const back = await measure(page);
    for (const id of ["layers", "states", "checks"]) {
      near(back[id].height, fresh[id].height, `${id} height`);
      assert.ok(back[id].body.s.scroll <= back[id].body.s.client + EPS, `${id} still scrolls: ${back[id].body.s.scroll} > ${back[id].body.s.client}`);
    }
  });
});

test("nothing in the sections is cut off sideways", async () => {
  await withPage("states.html", { width: 1440, height: 500 }, async (page) => {
    const cut = await page.evaluate(() => {
      const out = [];
      for (const body of document.querySelectorAll("#ss-panel-states, #ss-panel-checks")) {
        const right = body.getBoundingClientRect().left + body.clientLeft + body.clientWidth;
        const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
        while (walker.nextNode()) {
          if (walker.currentNode.parentElement.closest("title")) continue;
          const range = document.createRange();
          range.selectNodeContents(walker.currentNode);
          for (const r of range.getClientRects()) if (r.right > right + 1) out.push(`${walker.currentNode.data}: ${r.right} > ${right}`);
        }
      }
      return out;
    });
    assert.deepEqual(cut, []);
  });
});

for (const width of [1440, 375]) {
  test(`section content is as wide as the panel minus its padding at ${width}px`, async () => {
    await withPage("inspect.html", { width, height: 900 }, async (page) => {
      const w = await page.evaluate(() => {
        const body = document.getElementById("ss-panel-checks"), cs = getComputedStyle(body);
        return { content: body.firstElementChild.getBoundingClientRect().width, room: body.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight) };
      });
      near(w.content, w.room, "content width");
      assert.ok(Math.abs(w.content - w.room) < 0.5, `content ${w.content} vs room ${w.room}`);
    });
  });
}

test("unfolding another section keeps the user's position in states", async () => {
  await withPage("states.html", { width: 1440, height: 500 }, async (page) => {
    await toggle(page, "layers");
    await setScroll(page, STATES, 150);
    await toggle(page, "layers");
    near((await measure(page)).states.body.s.top, 150, "states scrollTop");
  });
});

test("arrow keys scroll a focused section instead of moving the layer selection", async () => {
  await withPage("states.html", { width: 1440, height: 500 }, async (page) => {
    await page.focus('[aria-controls="ss-panel-states"]');
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(() => document.activeElement.id), "ss-panel-states");
    await page.keyboard.press("ArrowDown");
    await page.waitForFunction((sel) => document.querySelector(sel).scrollTop > 0, STATES, { timeout: 5000 });
    assert.equal(await page.locator(".ss-layer.is-selected.is-screen").count(), 1);
  });
});

test("the next node's border stands out from the panel", async () => {
  await withPage("states.html", { width: 1440, height: 900 }, async (page) => {
    const ratio = await page.evaluate(() => {
      const lum = (css) => {
        const c = css.match(/\d+(\.\d+)?/g).slice(0, 3).map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
      };
      const a = lum(getComputedStyle(document.querySelector(".ss-node.is-outside rect")).stroke);
      const b = lum(getComputedStyle(document.querySelector(".ss-left")).backgroundColor);
      return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    });
    assert.ok(ratio >= 3, `contrast ${ratio}`); // WCAG 비텍스트 대비
  });
});

// 좌우 패널 폭의 합보다 좁은 창에서는 위아래로 쌓는다. 겹치면 왼쪽 패널이 가려진다(#97)
for (const [width, height] of [[320, 568], [375, 667], [581, 700], [582, 700], [900, 700]]) {
  test(`open panels do not cover each other at ${width}x${height}`, async () => {
    await withPage("states.html", { width, height, openPanels: false }, async (page) => {
      const main = await rect(page, ".ss-main");
      const center = await rect(page, ".ss-center");
      await page.click("#ss-panels");
      const left = await rect(page, ".ss-left");
      const right = await rect(page, ".ss-right");
      if (width <= 581) {
        near(left.top, main.top, "left top");
        near(right.top, left.bottom, "right top");
        near(right.bottom, main.bottom, "right bottom");
        // 패널이 넓어져도 전이도는 원래 크기쯤에 머문다
        const scale = await page.locator(".ss-flow").evaluate((s) => s.getBoundingClientRect().width / s.viewBox.baseVal.width);
        assert.ok(scale <= 1.1, `graph scale ${scale}`);
        for (const p of [left, right]) { near(p.left, 0, "panel left"); near(p.right, width, "panel right"); }
      } else {
        assert.ok(left.right <= right.left + EPS, `overlap: ${left.right} > ${right.left}`);
        near(left.height, main.height, "left height");
        near(right.height, main.height, "right height");
      }
      // 캔버스는 패널을 열어도 그대로다
      const after = await rect(page, ".ss-center");
      for (const k of ["left", "top", "width", "height"]) near(after[k], center[k], `canvas ${k}`);
      // 왼쪽 패널에서 보이는 단추는 오른쪽 패널에 가려지지 않는다
      const covered = await page.evaluate(() => [...document.querySelectorAll(".ss-left button")].filter((b) => {
        const r = b.getBoundingClientRect();
        const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        const box = document.querySelector(".ss-left").getBoundingClientRect();
        return r.width > 0 && r.top + r.height / 2 < box.bottom && hit && hit.closest(".ss-right");
      }).length);
      assert.equal(covered, 0);
    });
  });
}

// 막대가 전이도 폭을 줄이면 높이도 줄어, 자리가 충분해진 뒤에도 막대가 남는다(#97)
test("the state graph is as wide with a scrollbar as without one", async () => {
  await withPage("states.html", { width: 1440, height: 500 }, async (page) => {
    const m = await page.evaluate(() => {
      const box = document.getElementById("ss-panel-states");
      return { bar: box.offsetWidth - box.clientWidth, svg: box.querySelector("svg").getBoundingClientRect().width,
        checks: document.querySelector("#ss-panel-checks > *").getBoundingClientRect().width };
    });
    assert.ok(m.bar > 0, "no classic scrollbar: this test cannot see the problem");
    near(m.svg, m.checks, "graph width");
  });
});

test("sections never keep an empty scrollbar after many resizes", async () => {
  await withPage("inspect.html", { width: 1440, height: 900 }, async (page) => {
    const bad = [];
    let seed = 7;
    for (let i = 0; i < 80; i += 1) {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      const height = 150 + Math.round((seed / 2147483648) * 850);
      await page.setViewportSize({ width: 1440, height });
      const empty = await page.evaluate(() => [...document.querySelectorAll(".ss-left .ss-panel-body")]
        .filter((b) => b.offsetWidth > b.clientWidth && b.scrollHeight <= b.clientHeight).map((b) => b.id));
      if (empty.length) bad.push(`${height}: ${empty}`);
    }
    assert.deepEqual(bad, []);
  });
});

test("the focused states section is announced by its title", async () => {
  await withPage("states.html", { width: 1440, height: 500 }, async (page) => {
    for (const name of ["레이어", "상태 전이", "검사"]) assert.equal(await page.getByRole("group", { name, exact: true }).count(), 1, name);
    await page.focus('[aria-controls="ss-panel-states"]');
    await page.keyboard.press("Tab");
    assert.ok(await page.getByRole("group", { name: "상태 전이", exact: true }).evaluate((el) => el === document.activeElement));
  });
});

// 이름이 길어도 전이도를 줄이지 않는다. 글자 크기는 화면마다 같고, 긴 이름은 노드 안에서 줄을 바꾼다(#97)
for (const name of ["inspect.html", "states.html", "longname.html"]) {
  test(`state names stay readable and inside their nodes in ${name}`, async () => {
    await withPage(name, { width: 1440, height: 900 }, async (page) => {
      const m = await page.evaluate(() => {
        const svg = document.querySelector(".ss-flow");
        const box = (el) => { const r = el.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom }; };
        return { scale: svg.getBoundingClientRect().width / svg.viewBox.baseVal.width,
          nodes: [...svg.querySelectorAll(".ss-node")].map((n) => ({ text: n.textContent, label: box(n.querySelector("text")), rect: box(n.querySelector("rect")) })) };
      });
      assert.ok(12 * m.scale >= 10, `state name font ${12 * m.scale}px`);
      m.nodes.forEach(({ text, label, rect: r }, i) => {
        assert.ok(label.left >= r.left && label.right <= r.right && label.top >= r.top && label.bottom <= r.bottom, `${text}: ${JSON.stringify(label)} outside ${JSON.stringify(r)}`);
        if (i) assert.ok(r.top > m.nodes[i - 1].rect.bottom, `${text} overlaps the node above`);
      });
    });
  });
}

test("a single long state leaves no blank room in its section", async () => {
  await withPage("longname.html", { width: 1440, height: 900 }, async (page) => {
    const blank = await page.evaluate(() => {
      const body = document.getElementById("ss-panel-states");
      return body.getBoundingClientRect().bottom - parseFloat(getComputedStyle(body).paddingBottom) - body.querySelector("svg").getBoundingClientRect().bottom;
    });
    near(blank, 0, "blank room");
  });
});
