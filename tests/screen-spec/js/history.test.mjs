// 이력 탭 타임라인. 픽스처 값: inspect.html v0.1.0(parent v0.0.1, 행 v0.1.0 수정 minor · v0.0.1 생성),
// first.html v0.0.1(비교 불가), diff.html v0.1.0 비교 전용. 어느 픽스처에도 unexplained 요소가 없어 data로 넣는다.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

const hist = (d) => d.querySelector('[data-panel-body="history"]');
const rows = (d) => [...hist(d).querySelectorAll("ol.ss-timeline > li.ss-hist-row")];
const tags = (el) => [...el.querySelectorAll(".ss-hist-head .ss-tag")].map((t) => t.textContent);
const markUnexplained = (o) => { o.compare.diff.elements.push({ id: "ghost", change: "modified", unexplained: true }); };

test("timeline rows newest first, current row marked", async () => {
  const { document } = await open("inspect.html");
  const r = rows(document);
  assert.deepEqual(r.map((x) => x.getAttribute("data-version")), ["v0.1.0", "v0.0.1"]);
  assert.ok(r[0].classList.contains("is-current"));
  assert.equal(r[0].getAttribute("aria-current"), "true");
  assert.ok(!r[1].classList.contains("is-current"));
  assert.equal(r[1].getAttribute("aria-current"), null);
});

test("head tags and date", async () => {
  const { document } = await open("inspect.html");
  const r = rows(document);
  assert.deepEqual(tags(r[0]), ["수정", "마이너"]);
  assert.equal(r[0].querySelector(".ss-hist-head .ss-hist-version").textContent, "v0.1.0");
  assert.ok(r[0].querySelector(".ss-hist-head .ss-hist-date"));
  assert.deepEqual(tags(r[1]), ["생성"]);
});

test("compare button only on current row in inspect mode", async () => {
  const { document } = await open("inspect.html");
  const btns = hist(document).querySelectorAll(".ss-hist-compare");
  assert.equal(btns.length, 1);
  assert.ok(rows(document)[0].contains(btns[0]));
  assert.equal(btns[0].textContent, "v0.0.1과 비교");
  assert.equal(btns[0].type, "button");
});

test("compare button enters compare mode", async () => {
  const { document, window, body, click } = await open("inspect.html");
  const btn = hist(document).querySelector(".ss-hist-compare");
  const p = nextHash(window);
  click(btn);
  await p;
  assert.ok(body.classList.contains("is-compare"));
  assert.ok(window.location.hash.startsWith("#compare/"));
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 0);
});

test("button returns after leaving compare", async () => {
  const { document, window, click } = await open("inspect.html", { hash: "compare/" });
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 0);
  const p = nextHash(window);
  click(document.querySelector('.ss-mode[data-mode="inspect"]'));
  await p;
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 1);
});

test("unexplained under current row in compare mode", async () => {
  const { document } = await open("inspect.html", { hash: "compare/", data: markUnexplained });
  const r = rows(document);
  const box = r[0].querySelector(".ss-hist-unexplained");
  assert.ok(box);
  assert.ok([...box.querySelectorAll(".ss-chip")].some((c) => c.textContent === "ghost"));
  assert.equal(hist(document).querySelectorAll(".ss-hist-unexplained").length, 1);
});

test("no matching row: no current, unexplained above timeline", async () => {
  const { document } = await open("inspect.html", {
    hash: "compare/",
    data: (o) => { o.screen.version = "v9.9.9"; markUnexplained(o); },
  });
  const h = hist(document);
  assert.equal(h.querySelectorAll(".is-current").length, 0);
  assert.equal(h.querySelectorAll(".ss-hist-compare").length, 0);
  const box = h.querySelector(".ss-hist-unexplained");
  assert.equal(box.parentNode, h);
  const ol = h.querySelector("ol.ss-timeline");
  assert.ok(box.compareDocumentPosition(ol) & 4); // ol이 box 뒤
});

test("diff page: no compare button, unexplained under current row", async () => {
  const { document } = await open("diff.html", { data: markUnexplained });
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 0);
  assert.ok(rows(document)[0].querySelector(".ss-hist-unexplained"));
});

test("first version: no button, no bump tag", async () => {
  const { document } = await open("first.html");
  const r = rows(document);
  assert.equal(r.length, 1);
  assert.ok(r[0].classList.contains("is-current"));
  assert.deepEqual(tags(r[0]), ["생성"]);
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 0);
});

test("history error only", async () => {
  const { document } = await open("inspect.html", { data: (o) => { o.history = { rows: [], error: "표를 읽을 수 없다" }; } });
  assert.ok(hist(document).querySelector(".ss-hist-error").textContent.includes("표를 읽을 수 없다"));
  assert.equal(rows(document).length, 0);
});

test("related item highlighted", async () => {
  const { document, click } = await open("inspect.html");
  const chip = rows(document)[0].querySelector(".ss-hist-item .ss-chip");
  assert.ok(chip, "fixture row has an id chip");
  const id = chip.getAttribute("data-pick");
  click(document.querySelector('.ss-layer[data-el="' + id + '"]'));
  // 선택하면 이력을 다시 그리므로 처음 칩 노드는 낡았다. 다시 찾는다
  const item = rows(document)[0].querySelector(".ss-hist-item");
  assert.ok(item.classList.contains("is-related"));
});

test("josa by last digit", async () => {
  for (const [v, want] of [["v0.0.2", "v0.0.2와 비교"], ["v0.0.3", "v0.0.3과 비교"], ["v1.0.0", "v1.0.0과 비교"]]) {
    const { document } = await open("inspect.html", { data: (o) => { o.screen.parent_version = v; } });
    assert.equal(hist(document).querySelector(".ss-hist-compare").textContent, want);
  }
});

test("josa fallback when parent_version is null", async () => {
  const { document } = await open("inspect.html", { data: (o) => { o.screen.parent_version = null; } });
  assert.equal(hist(document).querySelector(".ss-hist-compare").textContent, "직전 버전과 비교");
});

test("compare button keeps keyboard focus on the compare mode button", async () => {
  const { document, window, click } = await open("inspect.html");
  const p = nextHash(window);
  click(hist(document).querySelector(".ss-hist-compare"));
  await p;
  assert.equal(document.activeElement, document.querySelector('.ss-mode[data-mode="compare"]'));
});

test("version is a heading", async () => {
  const { document } = await open("inspect.html");
  const v = rows(document)[0].querySelector(".ss-hist-head .ss-hist-version");
  assert.equal(v.tagName, "H3");
});

test("inspect mode without a matching row: no button", async () => {
  const { document } = await open("inspect.html", { data: (o) => { o.screen.version = "v9.9.9"; } });
  assert.equal(hist(document).querySelectorAll(".ss-hist-compare").length, 0);
});

test("compare mode: history unavailable shows 판정 불가 under current row", async () => {
  const { document } = await open("inspect.html", { hash: "compare/", data: (o) => { o.compare.diff.history = { available: false, error: "x" }; } });
  const box = rows(document)[0].querySelector(".ss-hist-unexplained");
  assert.ok(box);
  assert.ok(box.textContent.includes("판정 불가: x"));
});

test("compare mode: no unexplained shows 없음 under current row", async () => {
  const { document } = await open("inspect.html", { hash: "compare/" });
  const box = rows(document)[0].querySelector(".ss-hist-unexplained");
  assert.ok(box);
  assert.ok(box.textContent.includes("없음"));
});

test("josa fallback when parent_version does not end in a digit", async () => {
  const { document } = await open("inspect.html", { data: (o) => { o.screen.parent_version = "draft"; } });
  assert.equal(hist(document).querySelector(".ss-hist-compare").textContent, "직전 버전과 비교");
});

test("row without kind has no empty tag", async () => {
  let row = null;
  const { document } = await open("inspect.html", { data: (o) => { row = o.history.rows[0]; delete row.kind; } });
  const head = rows(document).find((x) => x.getAttribute("data-version") === row.version).querySelector(".ss-hist-head");
  const all = [...head.querySelectorAll(".ss-tag")];
  // 종류가 없으면 종류 꼬리표가 없다. 남는 꼬리표는 버전 올림(bump)뿐이고, 픽스처에 bump가 있든 없든 맞다
  assert.equal(all.length, row.bump ? 1 : 0);
  assert.ok(all.every((t) => t.textContent !== ""));
});
