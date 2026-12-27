"""화면 모델 0.1→0.2 변환과 정규화 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model_normal"""
import copy
import subprocess
import sys
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import yamlio  # noqa: E402
from screen_spec.model.migrate import to_latest  # noqa: E402
from screen_spec.model.normal import all_element_ids, flow, normalize, shared_path  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures" / "model-0.2" / "A-001-스플래시-기획-v0.1.0.screen.yaml"
M1 = (PLUGIN / "docs" / "examples" / "raw" / "sample" / "A-001_스플래시"
      / "A-001-스플래시-기획-v0.0.1.screen.yaml")


class MigrateTest(unittest.TestCase):
    def test_migrate_known_types(self):
        old = yamlio.load_file(M1)
        self.assertEqual(old["schema_version"], "0.1")
        new = to_latest(old)
        self.assertEqual(new["schema_version"], "0.3")
        self.assertEqual([e["type"] for e in new["elements"]], [e["type"] for e in old["elements"]])
        self.assertEqual(old["schema_version"], "0.1")

    def test_migrate_unknown_type(self):
        old = {"schema_version": "0.1", "elements": [{"id": "a", "type": "lottie"}, {"id": "b", "type": "text"}]}
        snapshot = copy.deepcopy(old)
        new = to_latest(old)
        self.assertEqual(new["elements"][0]["type"], "legacy")
        self.assertEqual(new["elements"][0]["legacy_type"], "lottie")
        self.assertEqual(new["elements"][1], {"id": "b", "type": "text"})
        self.assertEqual(old, snapshot)

    def test_migrate_shared_element_once(self):
        el = {"id": "a", "type": "lottie"}
        new = to_latest({"schema_version": "0.1", "elements": [el, el]})
        self.assertEqual(new["elements"][1], {"id": "a", "type": "legacy", "legacy_type": "lottie"})

    def test_latest_is_copy_and_unknown_version_raises(self):
        m = {"schema_version": "0.3", "elements": [{"id": "a", "type": "text"}]}
        c = to_latest(m)
        self.assertEqual(c, m)
        c["elements"][0]["id"] = "z"
        self.assertEqual(m["elements"][0]["id"], "a")
        with self.assertRaises(ValueError):
            to_latest({"schema_version": "9.9"})


class NormalizeTest(unittest.TestCase):
    def test_normalize_fixture(self):
        n = normalize(yamlio.load_file(FX))
        self.assertEqual(n.siblings, {None: ["brand-area", "feedback-area"], "brand-area": ["logo"],
                                      "feedback-area": ["status-message", "retry-button"]})
        self.assertEqual(n.elements["logo"]["parent"], "brand-area")
        self.assertIsNone(n.elements["brand-area"]["parent"])
        self.assertNotIn("children", n.elements["brand-area"])
        self.assertEqual(len(n.entry), 2)
        self.assertEqual(len(n.next), 2)
        self.assertIn("default", n.states)

    def test_list_item(self):
        m = {"schema_version": "0.2",
             "elements": [{"id": "rows", "type": "list", "item": {"id": "row", "type": "text"}}]}
        n = normalize(m)
        self.assertEqual(n.siblings["rows"], ["row"])
        self.assertNotIn("item", n.elements["rows"])
        self.assertEqual(all_element_ids(m), ["rows", "row"])

    def test_total_over_malformed(self):
        m = {"schema_version": "0.2", "elements": [
            "x", {"id": 3}, {"id": "a", "type": "text"}, {"id": "a", "type": "button"},
            {"id": "c", "type": "container", "children": ["y", {"id": "d"}, {"id": None}]}]}
        n = normalize(m)
        self.assertEqual(n.elements["a"]["type"], "text")
        self.assertEqual(n.siblings["c"], ["d"])
        self.assertEqual(all_element_ids(m), ["a", "a", "c", "d"])

    def test_flow_projection(self):
        self.assertEqual(flow([{"when": "a", "to": ["H-001"], "transition": "replace"}], "to"),
                         [{"when": "a", "to": ["H-001"]}])
        self.assertEqual(flow(["x"], "from"), ["x"])

    def test_depth_limit(self):
        node = {"id": "e69", "type": "container"}
        for i in range(68, -1, -1):
            node = {"id": f"e{i}", "type": "container", "children": [node]}
        n = normalize({"schema_version": "0.2", "elements": [node]})
        self.assertEqual(len(n.elements), 65)
        self.assertEqual(len(all_element_ids({"schema_version": "0.2", "elements": [node]})), 65)

    def test_shared_nodes_walked_once(self):
        """앵커·별칭으로 겹친 요소는 한 번만 돈다. 지수적으로 펼치지 않고 자기 자신을 품어도 끝난다."""
        node = {"id": "x0", "type": "text"}
        for i in range(1, 41):
            node = {"id": f"x{i}", "type": "container", "children": [node, node]}
        m = {"schema_version": "0.2", "elements": [node]}
        start = time.monotonic()
        self.assertEqual(all_element_ids(m), [f"x{i}" for i in range(40, -1, -1)])
        self.assertEqual(len(normalize(m).elements), 41)
        self.assertLess(time.monotonic() - start, 1.0)
        loop = {"id": "loop", "type": "container", "children": []}
        loop["children"].append(loop)
        self.assertEqual(all_element_ids({"schema_version": "0.2", "elements": [loop]}), ["loop"])

    def test_shared_path(self):
        a = {"id": "a", "type": "text"}
        self.assertIsNone(shared_path({"elements": [a, {"id": "b", "type": "text"}], "x": "s", "y": "s"}))
        self.assertEqual(shared_path({"elements": [a, {"id": "c", "type": "container", "children": [a]}]}),
                         "elements[1].children[0]")
        loop = {"id": "loop", "type": "container", "children": []}
        loop["children"].append(loop)
        self.assertEqual(shared_path({"elements": [loop]}), "elements[0].children[0]")

    def test_shared_path_merge_key(self):
        # 병합 키(`<<: *x`)는 기준의 값을 그대로 옮긴다. 스칼라만 있으면 겹치지 않고, 중첩 매핑·목록은 같은 노드가 된다
        def load(text):
            return shared_path(yamlio.load_text_strict(text))
        self.assertIsNone(load("a: &b {x: 1, y: 2}\nc:\n  <<: *b\n  z: 3\n"))
        self.assertEqual(load("a: &b {x: 1, p: {q: 1}}\nc:\n  <<: *b\n"), "c.p")
        self.assertEqual(load("a: &b {x: 1, p: [1]}\nc:\n  <<: *b\n"), "c.p")
        # 병합한 자리에서 그 키를 다시 적으면 새 노드라 겹치지 않는다
        self.assertIsNone(load("a: &b {x: 1, p: [1]}\nc:\n  <<: *b\n  p: [2]\n"))


class VersionCliTest(unittest.TestCase):
    def test_version_cli(self):
        out = subprocess.run([sys.executable, "-B", str(PLUGIN / "bin" / "screen-spec"), "version"],
                             capture_output=True, text=True, check=True).stdout
        self.assertIn("schema_version\t0.3", out)
        self.assertIn("readable_schema_versions\t0.1,0.2,0.3", out)


if __name__ == "__main__":
    unittest.main()
