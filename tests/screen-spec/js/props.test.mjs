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
function pick(v, id) {
  v.click(v.document.querySelector('.ss-layer[data-el="' + id + '"]:not(.is-removed)'));
}

test("screen sections in inspect mode", async () => {
  const { document } = await open("inspect.html");
  assert.deepEqual(sections(document), ["basic", "entry", "next", "summary", "checks"]);
  assert.deepEqual(keys(document, "basic"), ["ID", "이름", "제목", "앱", "버전", "schema"]);
  assert.deepEqual(keys(document, "entry"), ["external", "external"]);
  assert.equal(vals(document, "entry")[0], "앱 아이콘으로 실행");
  assert.equal(keys(document, "next")[0], "앱 버전이 지원 범위이고 로그인 토큰이 유효함");
  assert.equal(vals(document, "next")[0], "H-001 (replace)");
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
  assert.equal(vals(document, "next")[0], "H-001 (-)");
});

test("element sections follow table order", async () => {
  const v = await open("inspect.html");
  pick(v, "retry-button");
  assert.deepEqual(sections(v.document), ["basic", "props", "actions", "checks", "history"]);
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

test("removed element draws basic and diff only", async () => {
  const v = await open("removed.html", { hash: "compare/default" });
  v.click(v.document.querySelector('.ss-layer.is-removed[data-el="status-message"]'));
  assert.deepEqual(sections(v.document), ["basic", "diff"]);
  assert.deepEqual(keys(v.document, "basic"), ["ID", "종류", "부모"]);
  assert.equal(vals(v.document, "basic")[1], "text");
});

test("leaving compare drops removed selection", async () => {
  const v = await open("removed.html", { hash: "compare/default" });
  v.click(v.document.querySelector('.ss-layer.is-removed[data-el="status-message"]'));
  const moved = nextHash(v.window);
  v.click(v.document.querySelector('.ss-mode[data-mode="inspect"]'));
  await moved;
  assert.deepEqual(sections(v.document), ["basic", "entry", "next", "summary", "checks"]);
});
