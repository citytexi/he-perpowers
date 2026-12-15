"""요소 그리기 함수 테스트. 종류마다 스냅샷 하나.

스냅샷 갱신: SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_elements.py'
"""
import os
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from screen_spec.model.normal import normalize  # noqa: E402
from screen_spec.model.schema import ELEMENT_TYPES  # noqa: E402
from screen_spec.render import elements, visibility  # noqa: E402

SNAPSHOTS = Path(__file__).resolve().parent / "snapshots"
TEXT = {"default": "안녕 <b>", "other": "다른 상태"}
PROPS = {
    "text": {"text": TEXT, "max_length": {"chars": 40, "lines": 2}, "i18n_key": "k.text"},
    "button": {"label": "확인", "max_length": {"chars": 10}, "i18n_key": "k.btn", "disabled_in": ["default"]},
    "link": {"label": "약관 보기", "max_length": {"lines": 1}, "i18n_key": "k.link", "disabled_in": ["other"]},
    "input": {"label": "이메일", "placeholder": "a@b.c", "input_kind": "email", "max_length": {"chars": 50},
              "validation": "이메일 형식", "i18n_key": "k.in"},
    "image": {"asset": "logo.json", "alt": "a'b<c", "dark_asset": "logo_dark.json",
              "animation": {"kind": "lottie", "duration_ms": 3500, "loop": False}},
    "list": {"count_hint": "20개 안팎", "empty_state": "other"},
    "loading": {"indicator": "spinner"},
    "icon": {"name": "chevron-right"},
    "custom": {"html": "<b>x</b>", "reason": "차트"},
}


def minimal(t):
    """종류 하나만 든 최소 모델의 (정규화 모델, 상태 ID, 노출 계산 결과). 상태는 default 하나."""
    el = {"id": "el", "type": t, "visible_in": ["default"]}
    version = "0.2"
    if t == "legacy":
        el["type"], version = "lottie", "0.1"
        el.pop("visible_in")
    elif t == "container":
        el["layout"] = {"direction": "horizontal", "align": "center"}
        el["scroll"] = True
        el["children"] = [{"id": "kid", "type": "text", "visible_in": ["default"], "props": {"text": "자식"}}]
    elif t == "list":
        el["props"] = PROPS[t]
        el["item"] = {"id": "row", "type": "text", "visible_in": ["default"], "props": {"text": "항목"}}
    else:
        el["props"] = PROPS[t]
    norm = normalize({"schema_version": version, "elements": [el], "states": [{"id": "default", "kind": "default"}]})
    return norm, "default", visibility.compute(norm, ["default"])["default"]


class SnapshotCase(unittest.TestCase):
    def assertSnapshot(self, rel, got):
        path = SNAPSHOTS / rel
        if os.environ.get("SCREEN_SPEC_UPDATE_SNAPSHOTS") == "1":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(got.encode("utf-8"))
            self.skipTest("스냅샷 갱신")
        self.assertEqual(got.encode("utf-8"), path.read_bytes())


class ElementsTest(SnapshotCase):
    def test_drawers_cover_types(self):
        self.assertEqual(set(elements.DRAWERS), set(ELEMENT_TYPES) | {"legacy"})

    def test_snapshot_per_type(self):
        for t in sorted(elements.DRAWERS):
            with self.subTest(type=t):
                self.assertSnapshot(f"elements/{t}.html", elements.wireframe(*minimal(t)))

    def test_wrapper_classes(self):
        norm = normalize({"schema_version": "0.2", "elements": [
            {"id": "a", "type": "text", "visible_in": ["x"]}, {"id": "b", "type": "text", "visible_in": ["y"]},
            {"id": "c", "type": "text"}], "states": []})
        vis = visibility.compute(norm, ["x", "y"])["x"]
        out = elements.wireframe(norm, "x", vis)
        self.assertIn('class="ss-el ss-text is-shown" data-el="a"', out)
        self.assertIn('class="ss-el ss-text is-hidden" data-el="b"', out)
        self.assertIn('class="ss-el ss-text is-unspecified" data-el="c"', out)

    def test_text_value_choice(self):
        norm, _, _ = minimal("text")
        other = elements.wireframe(norm, "other", {"el": "shown"})
        self.assertIn("다른 상태", other)
        missing = elements.wireframe(norm, "none", {"el": "shown"})
        self.assertIn('<span class="ss-missing">문구 없음</span>', missing)

    def test_list_copies_are_inert(self):
        out = elements.wireframe(*minimal("list"))
        self.assertEqual(out.count('data-el="row"'), 1)
        self.assertEqual(out.count('<div class="ss-item" aria-hidden="true">'), 2)
        self.assertEqual(out.count("항목"), 3)

    def test_list_rows_are_items(self):
        out = elements.wireframe(*minimal("list"))
        self.assertEqual(out.count('<div class="ss-item'), 3)
        self.assertNotIn("ss-row", out)

    def test_input_head_and_empty_placeholder(self):
        norm = normalize({"schema_version": "0.2", "elements": [
            {"id": "a", "type": "input", "props": {"label": "메모", "input_kind": "multiline"}}],
            "states": [{"id": "default", "kind": "default"}]})
        out = elements.wireframe(norm, "default", {"a": "shown"})
        self.assertIn('<span class="ss-input-head"><span class="ss-label">메모</span><small class="ss-kind">multiline</small></span>', out)
        self.assertIn('<span class="ss-field is-multiline"></span>', out)
        self.assertNotIn("ss-missing", out)

    def test_input_without_head(self):
        norm = normalize({"schema_version": "0.2", "elements": [{"id": "a", "type": "input", "props": {"placeholder": "p"}}],
                          "states": [{"id": "default", "kind": "default"}]})
        out = elements.wireframe(norm, "default", {"a": "shown"})
        self.assertNotIn("ss-input-head", out)
        self.assertIn('<span class="ss-field">p</span>', out)

    def test_loading_indicator_map(self):
        for name, cls in (("spinner", "is-spinner"), ("skeleton", "is-skeleton"), ("progress", "is-progress")):
            norm = normalize({"schema_version": "0.2", "elements": [{"id": "a", "type": "loading", "props": {"indicator": name}}],
                              "states": [{"id": "default", "kind": "default"}]})
            out = elements.wireframe(norm, "default", {"a": "shown"})
            self.assertIn(f'class="ss-indicator {cls}"', out)
            self.assertIn(f'<small class="ss-kind">{name}</small>', out)
        norm = normalize({"schema_version": "0.2", "elements": [{"id": "a", "type": "loading", "props": {"indicator": 'x" y'}}],
                          "states": [{"id": "default", "kind": "default"}]})
        out = elements.wireframe(norm, "default", {"a": "shown"})
        self.assertNotIn("ss-indicator", out)
        self.assertIn('<span class="ss-placeholder">x&quot; y</span>', out)

    def test_svg_marks_are_hidden(self):
        for t in ("image", "icon"):
            out = elements.wireframe(*minimal(t))
            self.assertIn('<svg aria-hidden="true" focusable="false"', out, t)
        self.assertIn('<span class="ss-caption">logo.json <small class="ss-kind">lottie</small></span>', elements.wireframe(*minimal("image")))
        self.assertIn('<span class="ss-caption">chevron-right</span>', elements.wireframe(*minimal("icon")))

    def test_inner_classes_not_kind_classes(self):
        """종류 안쪽 마크업은 종류 클래스(ss-<종류>)를 쓰지 않는다. 쓰면 `.ss-el .ss-<x>` 규칙이 중첩된 요소의 바깥 상자에 걸린다."""
        kinds = {"ss-" + k for k in elements.DRAWERS}
        for t in sorted(elements.DRAWERS):
            out = elements.wireframe(*minimal(t))
            inner = re.sub(r'<div class="ss-el [^"]*"', "", out)
            used = {c for attr in re.findall(r'class="([^"]*)"', inner) for c in attr.split()}
            self.assertEqual(used & kinds, set(), t)

    def test_escape_everything(self):
        out = elements.wireframe(*minimal("image"))
        self.assertNotIn("a'b<c", out)
        self.assertIn("a&#x27;b&lt;c", out)


if __name__ == "__main__":
    unittest.main()
