"""렌더 입력 수집(source)과 노출 계산(visibility) 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -v
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import DOC2, FIXTURE02, M2, MODEL_DIR, STEM02, fixture02, with_v010  # noqa: E402
from screen_spec import render  # noqa: E402
from screen_spec.lint.core import build_context  # noqa: E402
from screen_spec.model.normal import normalize  # noqa: E402
from screen_spec.render import source, visibility  # noqa: E402
from screen_spec.yamlio import load_text  # noqa: E402

V001 = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
M2_MODEL = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")


def drop_section(title):
    """DOC2 fixture에서 `## <title>` 섹션을 뺀 (경로, 텍스트)."""
    text = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
    out, skip = [], False
    for line in text.split("\n"):
        if line.startswith("## "):
            skip = line[3:].strip() == title
        if not skip:
            out.append(line)
    assert len(out) < len(text.split("\n")), title
    return DOC2, "\n".join(out)


def collect(edits, screen_ids=None, *, remove=None):
    tmp = tempfile.TemporaryDirectory()
    try:
        root, _ = lintcase.make_repo(tmp.name, edits)
        if remove:
            (Path(root) / remove).unlink()
        return source.collect(build_context(root, None), screen_ids)
    finally:
        tmp.cleanup()


class CollectTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((render.RENDERER_VERSION, render.DEFAULT_FORMAT, render.BACKENDS), ("0.1.0", "html-viewer", {}))

    def test_collect_fixture_tree(self):
        col = collect(with_v010())
        self.assertEqual([i.model_rel for i in col.inputs], [V001, M2])
        self.assertEqual((col.issues, col.failed, col.warnings), ([], [], []))
        second = col.inputs[1]
        self.assertEqual(second.doc.history[-1].version, "v0.1.0")
        self.assertEqual(second.version, (0, 1, 0))
        self.assertEqual(second.schema_version, "0.2")
        self.assertEqual(col.inputs[0].schema_version, "0.1")
        self.assertEqual([s["id"] for s in second.states], ["default", "loading", "check-failed", "offline"])
        self.assertEqual(second.doc_rel, DOC2)
        self.assertIsInstance(second.doc.open_items, list)

    def test_only_model_rules_block(self):
        self.assertEqual(collect(with_v010()).issues, [])   # 예시의 SS-20 경고는 모으지 않는다

    def test_invalid_model_skipped(self):
        path, text = fixture02("kind: offline", "kind: nope")
        col = collect(with_v010({path: text}))
        self.assertEqual(col.failed, [M2])
        self.assertEqual([i.model_rel for i in col.inputs], [V001])
        self.assertTrue(col.issues)
        self.assertTrue(all(i.rule in ("SS-09", "SS-10", "SS-22") for i in col.issues))

    def test_missing_doc_warns(self):
        col = collect(with_v010(), remove=DOC2)
        self.assertEqual(col.warnings, [(DOC2, "기획 문서를 읽을 수 없어 이력과 미확정 사항을 비우고 그렸다: 파일이 없다")])
        self.assertIsNone(col.inputs[1].doc.history)
        self.assertIsNone(col.inputs[1].doc.open_items)
        self.assertIsNone(col.inputs[1].doc_rel)

    def test_missing_history_section_warns(self):
        col = collect(with_v010(dict([drop_section("개정 이력")])))
        self.assertEqual(col.warnings, [(DOC2, source.DOC_WARNING + "개정 이력 섹션을 읽을 수 없다")])
        doc = col.inputs[1].doc
        self.assertIsNone(doc.history)
        self.assertIsInstance(doc.open_items, list)
        self.assertEqual(doc.error, "개정 이력 섹션을 읽을 수 없다")

    def test_missing_open_items_section_warns(self):
        col = collect(with_v010(dict([drop_section("미확정 사항")])))
        self.assertEqual(col.warnings, [(DOC2, source.DOC_WARNING + "미확정 사항 섹션을 읽을 수 없다")])
        doc = col.inputs[1].doc
        self.assertEqual(doc.history[-1].version, "v0.1.0")
        self.assertIsNone(doc.open_items)

    def test_both_sections_missing_one_warning(self):
        text = drop_section("개정 이력")[1]
        lines, skip = [], False
        for line in text.split("\n"):
            if line.startswith("## "):
                skip = line[3:].strip() == "미확정 사항"
            if not skip:
                lines.append(line)
        col = collect(with_v010({DOC2: "\n".join(lines)}))
        self.assertEqual(col.warnings, [(DOC2, source.DOC_WARNING + "개정 이력 섹션을 읽을 수 없다, 미확정 사항 섹션을 읽을 수 없다")])

    def test_bad_history_header_warns(self):
        text = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
        self.assertIn("| 버전 | 날짜 |", text)
        col = collect(with_v010({DOC2: text.replace("| 버전 | 날짜 |", "| 판 | 날짜 |", 1)}))
        self.assertEqual(col.warnings, [(DOC2, source.DOC_WARNING + "개정 이력 표의 헤더가 양식과 다르다")])
        self.assertIsNone(col.inputs[1].doc.history)

    def test_screen_filter(self):
        self.assertEqual(collect(with_v010(), ["Z-999"]).inputs, [])
        self.assertEqual(len(collect(with_v010(), ["A-001"]).inputs), 2)


def el(eid, vis=None, kids=()):
    d = {"id": eid, "type": "container" if kids else "text"}
    if vis is not None:
        d["visible_in"] = vis
    if kids:
        d["children"] = list(kids)
    return d


def norm_of(*elements, version="0.2"):
    return normalize({"schema_version": version, "elements": list(elements), "states": []})


class VisibilityTest(unittest.TestCase):
    def test_visibility_fixture(self):
        vis = visibility.compute(normalize(load_text(M2_MODEL)), ["default", "loading", "check-failed", "offline"])
        self.assertEqual(vis["default"]["retry-button"], "hidden")
        self.assertEqual(vis["offline"]["retry-button"], "shown")
        self.assertEqual(vis["default"]["brand-area"], "shown")
        self.assertEqual(vis["default"]["feedback-area"], "hidden")

    def test_unspecified_leaf_and_container(self):
        vis = visibility.compute(norm_of(el("box", kids=[el("leaf")])), ["a", "b"])
        for s in "ab":
            self.assertEqual(vis[s], {"box": "unspecified", "leaf": "unspecified"})

    def test_leaf_under_visible_in_container(self):
        vis = visibility.compute(norm_of(el("box", ["a"], [el("leaf")])), ["a", "b"])
        self.assertEqual(vis["a"], {"box": "shown", "leaf": "unspecified"})
        self.assertEqual(vis["b"], {"box": "hidden", "leaf": "hidden"})

    def test_container_sum(self):
        n = norm_of(el("box", kids=[el("x", ["a"]), el("y", ["b"])]))
        vis = visibility.compute(n, ["a", "b", "c"])
        self.assertEqual([vis[s]["box"] for s in "abc"], ["shown", "shown", "hidden"])
        n = norm_of(el("box", kids=[el("x", ["a"]), el("y")]))
        self.assertEqual(visibility.compute(n, ["a", "c"])["c"]["box"], "unspecified")
        self.assertEqual(visibility.compute(n, ["a"])["a"]["box"], "unspecified")

    def test_model_01_all_unspecified(self):
        n = normalize({"schema_version": "0.1", "elements": [
            {"id": "a", "type": "text"}, {"id": "b", "type": "container", "children": [{"id": "c", "type": "text"}]}]})
        vis = visibility.compute(n, ["s1", "s2"])
        self.assertTrue(all(v == "unspecified" for per in vis.values() for v in per.values()))


if __name__ == "__main__":
    unittest.main()
