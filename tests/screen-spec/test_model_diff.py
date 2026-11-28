"""화면 모델 비교 코어(구조 차이) 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model_diff"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import yamlio  # noqa: E402
from screen_spec.lint import specdoc  # noqa: E402
from screen_spec.model import diff  # noqa: E402
from screen_spec.render import source  # noqa: E402

import json  # noqa: E402

GOLDEN = REPO / "tests" / "screen-spec" / "fixtures" / "diff" / "example-v0.0.1-v0.1.0.json"
NEW_DIR = REPO / "tests" / "screen-spec" / "fixtures" / "model-0.2"
OLD_MODEL = PLUGIN / "docs" / "examples" / "raw" / "sample" / "A-001_스플래시" / "A-001-스플래시-기획-v0.0.1.screen.yaml"

PROPS_KEYS = ("text", "alt", "html", "reason", "label")


def el(id, type="text", children=None, **kw):
    """요소 dict. text·alt·html·reason·label은 props 안에, 나머지(a11y 등)는 최상위에 둔다."""
    out = {"id": id, "type": type}
    props = {k: kw.pop(k) for k in PROPS_KEYS if k in kw}
    if props:
        out["props"] = props
    out.update(kw)
    if children is not None:
        out["children"] = children
    return out


def m(elements, **kw):
    model = {"schema_version": "0.2", "elements": elements,
             "states": [{"id": "default", "kind": "default"}], "entry": [], "next": []}
    model.update(kw)
    return model


def row(version, *items):
    return source.HistoryRow(version, "2026-11-28", list(items), ())


def item(text, *ids):
    return specdoc.HistoryItem(text, tuple(ids))


def cmp(old, new, rows=None, to_version="v0.0.2"):
    return diff.compare(old, new, rows, from_version="v0.0.1", to_version=to_version, screen_id="A-001")


def only_change(old, new, rows=None, to_version="v0.0.2"):
    r = cmp(old, new, rows, to_version)
    assert len(r["elements"]) == 1, r["elements"]
    return r["elements"][0]


class StructureTest(unittest.TestCase):
    def test_added_removed(self):
        r = cmp(m([el("a"), el("b")]), m([el("a"), el("c")]))
        self.assertEqual([(e["id"], e["change"]) for e in r["elements"]], [("c", "added"), ("b", "removed")])
        self.assertEqual(r["summary"], {"added": 1, "removed": 1, "changed": 0, "moved": 0, "unexplained": 0})

    def test_props_changed_fields_sorted(self):
        old = m([el("a", text="x", a11y={"label": "1"})])
        new = m([el("a", text="y", a11y={"label": "2"}, alt="n")])
        e = only_change(old, new)
        self.assertEqual((e["change"], e["props"], e["parent"], e["order"]), ("changed", ["a11y", "props"], None, None))

    def test_parent_change_not_order(self):
        old = m([el("g1", "container", [el("x")]), el("g2", "container")])
        new = m([el("g1", "container"), el("g2", "container", [el("x")])])
        e = only_change(old, new)
        self.assertEqual((e["id"], e["parent"], e["order"], e["props"]), ("x", {"from": "g1", "to": "g2"}, None, []))
        self.assertEqual(cmp(old, new)["summary"]["moved"], 1)

    def test_insert_does_not_move_siblings(self):
        r = cmp(m([el("a"), el("b"), el("c")]), m([el("a"), el("n"), el("b"), el("c")]))
        self.assertEqual([(e["id"], e["change"], e["order"]) for e in r["elements"]], [("n", "added", None)])

    def test_swap_moves_one_deterministically(self):
        r = cmp(m([el("a"), el("b"), el("c")]), m([el("b"), el("a"), el("c")]))
        self.assertEqual([(e["id"], e["order"]) for e in r["elements"]],
                         [("a", {"parent": None, "from_index": 0, "to_index": 1})])
        self.assertEqual(r["summary"], {"added": 0, "removed": 0, "changed": 1, "moved": 1, "unexplained": 0})

    def test_id_rename_is_remove_plus_add(self):
        r = cmp(m([el("logo")]), m([el("brand-logo")]))
        self.assertEqual([(e["id"], e["change"]) for e in r["elements"]],
                         [("brand-logo", "added"), ("logo", "removed")])

    def test_states_and_flow(self):
        old = m([], states=[{"id": "default", "kind": "default"}, {"id": "loading", "kind": "loading"}],
                next=[{"when": "a", "to": ["B-001"]}])
        new = m([], states=[{"id": "default", "kind": "default", "description": "d"}],
                next=[{"when": "b", "to": ["B-001"]}])
        r = cmp(old, new)
        self.assertEqual([(s["id"], s["change"], s["fields"]) for s in r["states"]],
                         [("default", "changed", ["description"]), ("loading", "removed", [])])
        self.assertEqual([f["id"] for f in r["flow"]], ["next"])
        self.assertEqual(r["summary"], {"added": 0, "removed": 1, "changed": 2, "moved": 0, "unexplained": 0})

    def test_schema_01_migrated(self):
        old = {"schema_version": "0.1", "elements": [{"id": "a", "type": "lottie"}], "states": [], "entry": [], "next": []}
        r = cmp(old, m([el("a", "image")]))
        self.assertEqual((r["from"], r["to"]["migrated"]),
                         ({"version": "v0.0.1", "schema_version": "0.1", "migrated": True}, False))
        self.assertEqual(only_change(old, m([el("a", "image")]))["props"], ["legacy_type", "type"])

    def test_refused(self):
        with self.assertRaises(diff.DiffRefused) as cm:
            cmp({"schema_version": "9.9"}, m([]))
        self.assertIn("9.9", cm.exception.reason)

    def test_aliased_elements(self):
        shared = el("s")
        r = cmp(m([shared, el("g", "container", [shared])]), m([el("s")]))
        self.assertEqual(r["format"], "screen-spec-diff")

    def test_deterministic_bytes(self):
        a, b = m([el("a"), el("b")]), m([el("b"), el("a"), el("c")])
        self.assertEqual(diff.to_json(cmp(a, b)), diff.to_json(cmp(a, b)))


def example_result():
    base = "A-001-스플래시-기획-v0.1.0"
    doc = specdoc.parse((NEW_DIR / (base + ".md")).read_text(encoding="utf-8"))
    table, _ = specdoc.history_table(doc)
    rows = [source.HistoryRow(v, d, specdoc.history_items(c, ch), specdoc._tokens(ch)) for v, d, c, ch in table]
    return diff.compare(yamlio.load_file(OLD_MODEL), yamlio.load_file(NEW_DIR / (base + ".screen.yaml")), rows,
                        from_version="v0.0.1", to_version="v0.1.0", screen_id="A-001")


class ReasonTest(unittest.TestCase):
    def test_reason_attached(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("문구 수정", "~a"))]
        e = only_change(m([el("a", text="x")]), m([el("a", text="y")]), rows)
        self.assertEqual((e["reasons"], e["unexplained"]), ([{"version": "v0.0.2", "sign": "~", "text": "문구 수정"}], False))

    def test_unexplained_order_change(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("없음"))]
        r = cmp(m([el("a"), el("b")]), m([el("b"), el("a")]), rows)
        self.assertEqual([(e["id"], e["unexplained"]) for e in r["elements"]], [("a", True)])
        self.assertEqual(r["summary"]["unexplained"], 1)

    def test_parent_tilde_not_reason_for_child_order(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("묶음", "~g"))]
        r = cmp(m([el("g", "container", [el("a"), el("b")])]), m([el("g", "container", [el("b"), el("a")])]), rows)
        self.assertTrue(r["elements"][0]["unexplained"])

    def test_sign_must_match_single_step(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("잘못", "~n"))]
        self.assertTrue(only_change(m([]), m([el("n")]), rows)["unexplained"])

    def test_multi_version_range_ignores_sign(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("추가", "+n")), row("v0.0.3", item("수정", "~n"))]
        e = only_change(m([]), m([el("n", text="z")]), rows, to_version="v0.0.3")
        self.assertEqual([x["version"] for x in e["reasons"]], ["v0.0.2", "v0.0.3"])

    def test_same_version_rows_count_as_one_version(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("잘못", "~n")), row("v0.0.2", item("또", "~n"))]
        self.assertTrue(only_change(m([]), m([el("n")]), rows)["unexplained"])
        rows[2] = row("v0.0.2", item("추가", "+n"))
        e = only_change(m([]), m([el("n")]), rows)
        self.assertEqual([(x["sign"], x["text"]) for x in e["reasons"]], [("+", "추가")])

    def test_flow_reason(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("이동", "~next"))]
        r = cmp(m([], next=[{"when": "a", "to": ["B-001"]}]), m([], next=[{"when": "b", "to": ["B-001"]}]), rows)
        self.assertFalse(r["flow"][0]["unexplained"])

    def test_no_history(self):
        r = cmp(m([el("a")]), m([el("b")]), None)
        self.assertEqual(r["history"], {"available": False, "error": "개정 이력을 읽을 수 없다"})
        self.assertTrue(all(e["unexplained"] is None for e in r["elements"]))
        self.assertEqual(r["summary"]["unexplained"], 0)

    def test_from_row_missing(self):
        rows = [row("v0.0.2", item("x", "~a"))]
        r = cmp(m([el("a")]), m([el("a", text="q")]), rows)
        self.assertEqual(r["history"]["error"], "개정 이력에 v0.0.1 행이 없다")
        self.assertEqual(r["elements"][0]["reasons"], [])

    def test_malformed_history_version(self):
        rows = [row("v0.0.1", item("첫", "최초")), row("0.0.2", item("x", "~a")), row("v0.0.2", item("y", "~a"))]
        e = only_change(m([el("a")]), m([el("a", text="q")]), rows)
        self.assertEqual([x["text"] for x in e["reasons"]], ["y"])

    def test_custom_content(self):
        old = m([el("c", "custom", html="<b>1</b>", reason="차트")])
        new = m([el("c", "custom", html="<b>2</b>", reason="차트")])
        self.assertTrue(only_change(old, new)["custom_content"])

    def test_custom_01_not_exception(self):
        old = {"schema_version": "0.1", "elements": [{"id": "c", "type": "custom", "props": {"html": "1"}}],
               "states": [], "entry": [], "next": []}
        self.assertFalse(only_change(old, m([el("c", "custom", html="2", reason="r")]))["custom_content"])

    def test_custom_type_changed(self):
        e = only_change(m([el("c", "custom", html="1", reason="r")]), m([el("c", "text", text="t")]))
        self.assertEqual((e["custom_content"], "type" in e["props"]), (False, True))

    def test_example_pair_golden(self):
        self.assertEqual(json.loads(diff.to_json(example_result())), json.loads(GOLDEN.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
