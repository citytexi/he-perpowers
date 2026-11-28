"""화면 모델 비교 코어(구조 차이) 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model_diff"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec.model import diff  # noqa: E402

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


def cmp(old, new):
    return diff.compare(old, new, None, from_version="v0.0.1", to_version="v0.0.2", screen_id="A-001")


def only_change(old, new):
    r = cmp(old, new)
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


if __name__ == "__main__":
    unittest.main()
