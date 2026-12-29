// 겹침 요소: 레이어 꼬리표, 속성 패널의 겹침 섹션, 비교 모드.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open } from "./harness.mjs";

const PANEL = '[data-panel-body="props"]';

function sections(document) {
  return [...document.querySelectorAll(PANEL + " .ss-prop-section")].map((s) => s.getAttribute("data-section"));
}
function section(document, id) {
  return document.querySelector(PANEL + ' .ss-prop-section[data-section="' + id + '"]');
}
function rowsOf(document, id) {
  return [...section(document, id).querySelectorAll(".ss-prop-row")].map((r) => [
    r.querySelector(".ss-prop-key").textContent,
    r.querySelector(".ss-prop-val").textContent,
  ]);
}
function pick(v, id) {
  v.click(v.document.querySelector('.ss-layer[data-el="' + id + '"]'));
}

test("overlay section shows kind and both keys", async () => {
  const v = await open("overlay.html");
  const want = {
    "delete-dialog": ["다이얼로그", "막음", "닫히지 않음"],
    "sort-sheet": ["바텀시트", "막음", "닫힘"],
    "saved-toast": ["토스트", "미지정", "미지정"],
    "undo-snackbar": ["스낵바", "막지 않음", "미지정"],
  };
  for (const [id, vals] of Object.entries(want)) {
    pick(v, id);
    assert.deepEqual(rowsOf(v.document, "overlay"), [["종류", vals[0]], ["뒤 화면", vals[1]], ["바깥 누름", vals[2]]], id);
  }
});

test("overlay section comes right after layout; absent without overlay", async () => {
  const v = await open("overlay.html");
  pick(v, "delete-dialog");
  const s = sections(v.document);
  assert.deepEqual(s.slice(0, 5), ["basic", "visibility", "props", "layout", "overlay"]);
  pick(v, "todo-title");
  assert.ok(!sections(v.document).includes("overlay"));
});

test("unknown kind is shown as written", async () => {
  const v = await open("overlay.html", {
    data: (d) => { d.props["saved-toast"].overlay = { kind: "<i>x</i>" }; },
  });
  pick(v, "saved-toast");
  assert.equal(rowsOf(v.document, "overlay")[0][1], "<i>x</i>");
  assert.equal(section(v.document, "overlay").querySelector("i"), null);
});

test("compare lists overlay as a changed field", async () => {
  const v = await open("overlay.html", { hash: "compare/default" });
  pick(v, "sort-sheet");
  const rows = rowsOf(v.document, "diff");
  assert.deepEqual(rows.find((r) => r[0] === "바뀐 필드"), ["바뀐 필드", "overlay"]);
});

test("layer rows carry the kind tag", async () => {
  const { document } = await open("overlay.html");
  const tag = (id) => document.querySelector('.ss-layer[data-el="' + id + '"] .ss-layer-tag');
  assert.equal(tag("delete-dialog").textContent, "다이얼로그");
  assert.equal(tag("undo-snackbar").textContent, "스낵바");
  assert.equal(tag("todo-title"), null);
});

test("removed overlay shows its old values and layer tag", async () => {
  const v = await open("overlay-removed.html", { hash: "compare/default" });
  const row = v.document.querySelector('.ss-layer.is-removed[data-el="delete-dialog"]');
  assert.equal(row.querySelector(".ss-layer-tag").textContent, "다이얼로그");
  v.click(row);
  assert.deepEqual(rowsOf(v.document, "overlay"), [["종류", "다이얼로그"], ["뒤 화면", "막음"], ["바깥 누름", "닫히지 않음"]]);
});
