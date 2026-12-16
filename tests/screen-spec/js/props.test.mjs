// 속성 패널: 섹션 표, 키 열 격자, 노출 상태 칩.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

const PANEL = '[data-panel-body="props"]';

function sections(document) {
  return [...document.querySelectorAll(PANEL + " .ss-prop-section")].map((s) => s.getAttribute("data-section"));
}
function section(document, id) {
  return document.querySelector(PANEL + ' .ss-prop-section[data-section="' + id + '"]');
}
function keys(document, id) {
  return [...section(document, id).querySelectorAll(".ss-prop-key")].map((k) => k.textContent);
}
function vals(document, id) {
  return [...section(document, id).querySelectorAll(".ss-prop-val")].map((k) => k.textContent);
}
function vis(document) {
  return [...document.querySelectorAll(PANEL + " .ss-vis")];
}
function pick(v, id) {
  v.click(v.document.querySelector('.ss-layer[data-el="' + id + '"]:not(.is-removed)'));
}

test("screen sections in inspect mode", async () => {
  const { document } = await open("inspect.html");
  assert.deepEqual(sections(document), ["basic", "entry", "next", "summary", "checks"]);
  assert.deepEqual(keys(document, "basic"), ["ID", "이름", "제목", "앱", "버전", "schema"]);
  assert.deepEqual(keys(document, "entry"), ["external", "external"]);
  assert.equal(vals(document, "entry")[0], "앱 아이콘으로 실행");
  assert.equal(keys(document, "next")[0], "H-001");
  assert.equal(vals(document, "next")[0], "앱 버전이 지원 범위이고 로그인 토큰이 유효함 (replace)");
  assert.deepEqual(keys(document, "summary"), ["요소", "상태", "미확정"]);
  assert.equal(document.querySelector(PANEL + " .ss-prop-head").textContent, "화면");
});

test("screen sections in compare mode end with diff", async () => {
  const { document } = await open("inspect.html", { hash: "compare/default" });
  const s = sections(document);
  assert.equal(s[s.length - 1], "diff");
  assert.equal(keys(document, "diff")[0], "버전");
});

test("first version next without transition", async () => {
  const { document } = await open("first.html");
  assert.equal(vals(document, "next")[0], "앱 버전이 지원 범위이고 로그인 토큰이 유효함");   // 전환 방식이 없으면 괄호를 붙이지 않는다
});

test("element sections follow table order", async () => {
  const v = await open("inspect.html");
  pick(v, "retry-button");
  assert.deepEqual(sections(v.document), ["basic", "visibility", "props", "actions", "checks", "history"]);
  assert.deepEqual(keys(v.document, "basic"), ["ID", "종류", "부모"]);
  const pk = keys(v.document, "props");
  assert.ok(pk.includes("설명") && pk.includes("접근성"), pk.join(","));
  assert.equal(v.document.querySelector(PANEL + " .ss-prop-head").textContent, "retry-button");
});

test("container shows layout section", async () => {
  const v = await open("inspect.html");
  pick(v, "brand-area");
  assert.ok(sections(v.document).includes("layout"));
  assert.deepEqual(keys(v.document, "layout"), ["배치", "스크롤", "자식"]);
  assert.equal(v.document.querySelector(PANEL + " .ss-prop-head").textContent, "브랜드 영역");
  pick(v, "logo");
  assert.ok(!sections(v.document).includes("layout"));
});

test("compare mode element has diff", async () => {
  const v = await open("inspect.html", { hash: "compare/default" });
  pick(v, "logo");
  assert.ok(sections(v.document).includes("diff"));
  assert.equal(keys(v.document, "diff")[0], "변경");
});

test("open items section", async () => {
  const v = await open("inspect.html", { data: (d) => { d.props["retry-button"].open = ["a", "b"]; } });
  pick(v, "retry-button");
  assert.deepEqual(keys(v.document, "open"), ["1", "2"]);
  assert.deepEqual(vals(v.document, "open"), ["a", "b"]);
});

test("unknown plan prop key shown as is", async () => {
  const v = await open("inspect.html", { data: (d) => { d.props.logo.props.zz_memo = "메모"; } });
  pick(v, "logo");
  assert.ok(keys(v.document, "props").includes("zz_memo"));
});

test("removed element draws basic, old visibility and diff", async () => {
  const v = await open("removed.html", { hash: "compare/default" });
  v.click(v.document.querySelector('.ss-layer.is-removed[data-el="status-message"]'));
  assert.deepEqual(sections(v.document), ["basic", "visibility", "diff"]);
  assert.deepEqual(keys(v.document, "basic"), ["ID", "종류", "부모"]);
  assert.equal(vals(v.document, "basic")[1], "text");
  const old = JSON.parse(v.document.getElementById("ss-data").textContent).compare.before;
  const chips = vis(v.document);
  assert.deepEqual(chips.map((c) => c.getAttribute("data-state")), old.states);
  for (const c of chips) {
    assert.ok(c.classList.contains("is-" + old.visibility[c.getAttribute("data-state")]["status-message"]));
  }
});

test("leaving compare drops removed selection", async () => {
  const v = await open("removed.html", { hash: "compare/default" });
  v.click(v.document.querySelector('.ss-layer.is-removed[data-el="status-message"]'));
  const moved = nextHash(v.window);
  v.click(v.document.querySelector('.ss-mode[data-mode="inspect"]'));
  await moved;
  assert.deepEqual(sections(v.document), ["basic", "entry", "next", "summary", "checks"]);
});

test("visibility chips per state", async () => {
  const v = await open("inspect.html");
  pick(v, "retry-button");
  const chips = vis(v.document);
  assert.deepEqual(chips.map((c) => c.getAttribute("data-state")), ["default", "loading", "check-failed", "offline"]);
  assert.deepEqual(chips.map((c) => ["is-shown", "is-hidden", "is-unspecified"].find((k) => c.classList.contains(k))),
    ["is-hidden", "is-hidden", "is-shown", "is-shown"]);
  assert.deepEqual(chips.map((c) => c.getAttribute("title")), ["숨김", "숨김", "보임", "보임"]);
  const cur = chips.filter((c) => c.classList.contains("is-current"));
  assert.deepEqual(cur.map((c) => c.getAttribute("data-state")), ["default"]);
  assert.deepEqual(chips.map((c) => c.querySelector("small") && c.querySelector("small").textContent), ["지금", null, null, null]);
  assert.equal(chips[0].tagName, "BUTTON");
  assert.equal(chips[0].type, "button");
  assert.deepEqual(keys(v.document, "visibility"), ["지정"]);
  assert.deepEqual(vals(v.document, "visibility"), ["check-failed, offline"]);
});

test("first version chips are unspecified", async () => {
  const v = await open("first.html");
  pick(v, "logo");
  const chips = vis(v.document);
  assert.equal(chips.length, 4);
  assert.ok(chips.every((c) => c.classList.contains("is-unspecified") && c.getAttribute("title") === "노출 미지정"));
  assert.deepEqual(keys(v.document, "visibility"), []);
});

test("chip click moves state, keeps selection", async () => {
  const v = await open("inspect.html");
  pick(v, "retry-button");
  const moved = nextHash(v.window);
  v.click(vis(v.document).find((c) => c.getAttribute("data-state") === "offline"));
  await moved;
  assert.equal(v.window.location.hash, "#offline");
  assert.deepEqual(vis(v.document).filter((c) => c.classList.contains("is-current")).map((c) => c.getAttribute("data-state")), ["offline"]);
  assert.equal(v.document.querySelector(".ss-layer.is-selected").getAttribute("data-el"), "retry-button");
});

test("chip click with panels open keeps panels", async () => {
  const v = await open("inspect.html", { narrow: true });
  v.click(v.document.getElementById("ss-panels"));
  pick(v, "retry-button");
  const moved = nextHash(v.window);
  v.click(vis(v.document).find((c) => c.getAttribute("data-state") === "loading"));
  await moved;
  assert.ok(v.body.classList.contains("is-panels-open"));
  assert.equal(v.window.location.hash, "#loading");
});

test("current state missing from element version", async () => {
  const v = await open("missing.html", { hash: "compare/empty" });
  pick(v, "retry-button");
  const chips = vis(v.document);
  assert.ok(chips.length > 0);
  assert.ok(!chips.some((c) => c.getAttribute("data-state") === "empty"));
  assert.equal(chips.filter((c) => c.classList.contains("is-current")).length, 0);
});

test("chip keeps keyboard focus after moving state", async () => {
  // jsdom 창 폭(1024px)에서는 오른쪽 패널이 접혀 있어 포커스가 들어가지 않는다. 좁은 창에서 패널을 연 상태로 본다
  const v = await open("inspect.html", { narrow: true });
  v.click(v.document.getElementById("ss-panels"));
  pick(v, "retry-button");
  const target = vis(v.document).find((c) => c.getAttribute("data-state") === "offline");
  target.focus();
  const moved = nextHash(v.window);
  v.click(target);
  await moved;
  const a = v.document.activeElement;
  assert.ok(a.classList.contains("ss-vis"), a.tagName);
  assert.equal(a.getAttribute("data-state"), "offline");
});

test("chip accessible name carries visibility and current", async () => {
  const v = await open("inspect.html");
  pick(v, "retry-button");
  const chips = vis(v.document);
  assert.deepEqual(chips.map((c) => c.getAttribute("aria-label")),
    ["default · 숨김 · 지금", "loading · 숨김", "check-failed · 보임", "offline · 보임"]);
  assert.deepEqual(chips.map((c) => c.getAttribute("aria-current")), ["true", null, null, null]);
});

test("non-object entry item is shown as is", async () => {
  const { document } = await open("inspect.html", { data: (d) => { d.screen.entry = ["앱 아이콘으로 실행", { from: ["external"], when: "딥링크" }]; } });
  assert.deepEqual(keys(document, "entry"), ["진입", "external"]);
  assert.deepEqual(vals(document, "entry"), ["앱 아이콘으로 실행", "딥링크"]);
});
