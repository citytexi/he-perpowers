"""겹쳐 뜨는 요소(overlay): 스키마 0.3, lint, 초안, 비교.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_overlay.py' -v
"""
import copy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
import overlaycase  # noqa: E402
from lintcase import make_repo  # noqa: E402
from overlaycase import HDIR, model_text, stem, with_overlay  # noqa: E402
from screen_spec import draft_cmd, save_cmd  # noqa: E402
from screen_spec.model import diff, flowmap, schema  # noqa: E402
from screen_spec.model.migrate import to_latest  # noqa: E402
from screen_spec.model.validate import validate  # noqa: E402
from screen_spec.yamlio import load_text  # noqa: E402

MODEL_010 = HDIR + stem("v0.1.0") + ".screen.yaml"
DRAFT_DIR = "drafts/sample/H-001_홈/"


def with_overlay_of(element_id, overlay):
    """v0.1.0 모델에서 element_id 요소의 overlay를 바꾼 모델 dict. overlay가 None이면 키를 뺀다."""
    model = load_text(model_text("v0.1.0"))
    stack = list(model["elements"])
    while stack:
        el = stack.pop()
        if el["id"] == element_id:
            if overlay is None:
                el.pop("overlay", None)
            else:
                el["overlay"] = overlay
        stack.extend(el.get("children", []))
    return model


def errors_on(element_id, overlay):
    return validate(with_overlay_of(element_id, overlay), schema.load_schema("0.3"))


def errors_with(overlay):
    return errors_on("delete-dialog", overlay)


def overlay_def(s):
    return s["$defs"]["overlay"]


def plain(s):
    """제목과 schema_version 값을 뺀 사본."""
    out = copy.deepcopy(s)
    out["title"] = ""
    out["properties"]["schema_version"] = {}
    return out


def strip_overlay(s):
    """0.3 스키마에서 overlay 정의와 그 참조를 뺀 사본."""
    out = plain(s)
    del out["$defs"]["overlay"]
    element = out["$defs"]["element"]
    del element["properties"]["overlay"]
    for branch in element["allOf"]:
        branch["then"]["properties"].pop("overlay", None)
    return out


def lint_overlay(edits=None):
    with tempfile.TemporaryDirectory(prefix="ss-overlay-") as tmp:
        root, _ = make_repo(tmp, with_overlay(edits), git=False)
        return lintcase.lint(root, None, rules=("SS-",))


def nested_lint_lines():
    inner = ("      - id: inner\n        type: container\n        overlay:\n          kind: toast\n        children:\n"
             "          - id: sort-newest\n            type: button\n            props:\n              label: 최신순\n")
    old = "      - id: sort-newest\n        type: button\n        props:\n          label: 최신순\n"
    text = model_text("v0.1.0")
    assert text.count(old) == 1
    with tempfile.TemporaryDirectory(prefix="ss-overlay-") as tmp:
        root, _ = make_repo(tmp, with_overlay({MODEL_010: text.replace(old, inner)}), git=False)
        return lintcase.lint_lines(root, None)[1]


def as_version(version):
    """v0.1.0 모델에 자동 이동 하나를 더하고 schema_version을 바꾼 것."""
    model = load_text(model_text("v0.1.0"))
    model["schema_version"] = version
    model["next"] = [{"when": "자동", "to": ["A-002"]}]
    model["states"][0]["transitions"].append({"when": "자동", "to": "A-002"})
    return model


def compare_models(old_version, new_version):
    """custom 요소의 html만 바뀐 두 모델의 비교 결과."""
    def model(version, html):
        el = {"id": "c", "type": "custom", "props": {"html": html, "reason": "r"}}
        return {"schema_version": version, "elements": [el], "states": [{"id": "default", "kind": "default"}],
                "entry": [], "next": []}
    return diff.compare(model(old_version, "1"), model(new_version, "2"), None,
                        from_version="v0.0.1", to_version="v0.0.2", screen_id="H-001")


class SchemaTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(schema.SCHEMA_VERSION, "0.3")
        self.assertEqual(schema.READABLE_SCHEMA_VERSIONS, ("0.1", "0.2", "0.3"))
        self.assertEqual(schema.SCHEMA_CHECKED, ("0.2", "0.3"))
        self.assertEqual(schema.load_schema()["properties"]["schema_version"], {"const": "0.3"})

    def test_03_is_02_plus_overlay(self):
        # 0.3에서 overlay 정의와 그 참조, 버전 const, 제목을 빼면 0.2와 같다
        self.assertEqual(strip_overlay(schema.load_schema("0.3")), plain(schema.load_schema("0.2")))
        self.assertEqual(tuple(overlay_def(schema.load_schema("0.3"))["properties"]["kind"]["enum"]),
                         schema.OVERLAY_KINDS)

    def test_overlay_invalid(self):
        for overlay in ({}, {"blocks_behind": True}, {"kind": "popup"}, {"kind": "toast", "swipe": True},
                        {"kind": "dialog", "blocks_behind": "yes"}, {"kind": "dialog", "close_on_outside": 1},
                        "dialog"):
            with self.subTest(overlay=overlay):
                self.assertTrue(errors_with(overlay))
        for kind in schema.OVERLAY_KINDS:
            self.assertEqual(errors_with({"kind": kind}), [])
        self.assertEqual(errors_with({"kind": "dialog", "blocks_behind": False, "close_on_outside": True}), [])
        self.assertEqual(errors_with(None), [])

    def test_overlay_only_on_container(self):
        for element_id in ("todo-title", "todo-list", "add-button", "sort-newest"):
            with self.subTest(element=element_id):
                self.assertTrue(errors_on(element_id, {"kind": "toast"}))

    def test_02_schema_rejects_overlay(self):
        model = with_overlay_of("sort-sheet", {"kind": "bottom-sheet"})
        model["schema_version"] = "0.2"
        self.assertTrue(validate(model, schema.load_schema("0.2")))


class LintTest(unittest.TestCase):
    def test_fixture_lint_clean(self):
        code, got = lint_overlay()
        self.assertEqual([k for k in got if k[1] == "오류"], [])

    def test_nested_is_ss22(self):
        self.assertIn(("SS-22", "오류", MODEL_010, "inner: overlay는 최상위 요소에만 쓴다"), nested_lint_lines())

    def test_top_level_is_not_ss22(self):
        self.assertNotIn("SS-22", [k[0] for k in lint_overlay()[1]])


class MigrateTest(unittest.TestCase):
    def test_migrate_chain(self):
        old = {"schema_version": "0.1", "elements": [{"id": "a", "type": "lottie", "overlay": "x"}]}
        self.assertEqual(to_latest(old), {"schema_version": "0.3", "elements": [
            {"id": "a", "type": "legacy", "legacy_type": "lottie", "overlay": "x"}]})
        self.assertEqual(old["schema_version"], "0.1")
        self.assertEqual(to_latest({"schema_version": "0.2", "elements": []}), {"schema_version": "0.3", "elements": []})
        self.assertEqual(to_latest({"schema_version": "0.3", "elements": []}), {"schema_version": "0.3", "elements": []})

    def test_01_overlay_mapping_kept(self):
        old = {"schema_version": "0.1", "elements": [{"id": "a", "type": "container", "overlay": {"kind": "popup"}}]}
        self.assertEqual(to_latest(old)["elements"][0]["overlay"], {"kind": "popup"})

    def test_version_dependent_places(self):
        # 같은 내용을 0.2와 0.3으로 적으면 자동 이동 판정과 예외 요소 표시가 같다
        targets = flowmap.auto_targets(as_version("0.3"))
        self.assertEqual(tuple(targets), ("A-002",))
        self.assertEqual(targets, flowmap.auto_targets(as_version("0.2")))
        self.assertIsInstance(flowmap.auto_targets(as_version("0.4")), str)
        for old, new in (("0.3", "0.3"), ("0.2", "0.3"), ("0.3", "0.2"), ("0.2", "0.2")):
            with self.subTest(old=old, new=new):
                self.assertTrue(compare_models(old, new)["elements"][0]["custom_content"])
        self.assertFalse(compare_models("0.1", "0.3")["elements"][0]["custom_content"])
        migrated = [compare_models(v, "0.3")["from"]["migrated"] for v in ("0.1", "0.2", "0.3")]
        self.assertEqual(migrated, [True, False, False])


class DraftTest(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        self.tmp = tempfile.mkdtemp(prefix="ss-overlay-draft-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def bump_lines(self, version="v0.1.0", model=None, doc=None):
        """raw에 H-001 v0.0.1(0.2), 초안에 version 쌍을 두고 draft bump를 돌린 출력 줄."""
        edits = with_overlay(upto="v0.0.1")
        s = stem(version)
        edits[DRAFT_DIR + s + ".screen.yaml"] = model or model_text(version)
        edits[DRAFT_DIR + s + ".md"] = doc or overlaycase.doc_text(version)
        root, _ = make_repo(Path(self.tmp) / "r", edits, git=False)
        lines, code = draft_cmd.bump(root, DRAFT_DIR)
        self.assertEqual(code, 0, lines)
        return lines

    def test_bump_02_parent_03_draft(self):
        self.assertEqual(self.bump_lines(),
                         ["버전\tv0.1.0", "바뀐 ID\t~delete-dialog, ~saved-toast, ~sort-sheet, ~undo-snackbar"])

    def test_version_only_change_is_patch(self):
        base = model_text("v0.0.1")
        self.assertEqual(base.count('"0.2"'), 1)
        model = base.replace('"0.2"', '"0.3"', 1).replace("version: v0.0.1", "version: v0.0.2", 1)
        doc = overlaycase.doc_text("v0.0.1").replace("v0.0.1", "v0.0.2")
        self.assertEqual(self.bump_lines("v0.0.2", model, doc), ["버전\tv0.0.2", "바뀐 ID\t없음"])

    def test_save_03(self):
        # A-001 v0.1.0 fixture를 0.3으로 적은 초안을 저장한다
        fixture = (lintcase.FIXTURE02 / (lintcase.STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
        self.assertEqual(fixture.count('"0.2"'), 1)
        edits = {lintcase.MODEL_DIR.replace("raw", "drafts") + lintcase.STEM02 + ".screen.yaml":
                 fixture.replace('"0.2"', '"0.3"', 1),
                 lintcase.MODEL_DIR.replace("raw", "drafts") + lintcase.STEM02 + ".md":
                 (lintcase.FIXTURE02 / (lintcase.STEM02 + ".md")).read_text(encoding="utf-8")}
        root, _ = make_repo(Path(self.tmp) / "r", edits, git=True)
        out, code = save_cmd.save(root, "drafts/sample/A-001_스플래시/")
        self.assertEqual(code, 0, out)
        self.assertIn('schema_version: "0.3"', (root / (lintcase.MODEL_DIR + lintcase.STEM02 + ".screen.yaml"))
                      .read_text(encoding="utf-8"))

    def test_draft_versions(self):
        error = draft_cmd._schema_error
        self.assertIsNone(error({"schema_version": "0.2"}))
        self.assertIsNone(error({"schema_version": "0.3"}))
        self.assertIn("schema_version", error({"schema_version": "0.1"}))
        self.assertIn("플러그인을 업데이트한다", error({"schema_version": "0.4"}))
        self.assertIn("schema_version", error({"schema_version": 0.3}))
        self.assertIn("schema_version", error({}))


if __name__ == "__main__":
    unittest.main()
