"""겹쳐 뜨는 요소(overlay): 스키마 0.3, lint, 초안, 비교, 와이어프레임.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_overlay.py' -v
"""
import copy
import html
import json
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
import overlaycase  # noqa: E402
from lintcase import make_repo, with_v010  # noqa: E402
from overlaycase import HDIR, model_text, overlay_input, stem, with_overlay  # noqa: E402
from screen_spec import draft_cmd, save_cmd  # noqa: E402
from screen_spec.model import diff, flowmap, schema  # noqa: E402
from screen_spec.model.migrate import to_latest  # noqa: E402
from screen_spec.model.validate import validate  # noqa: E402
from screen_spec.render import layer_icons, overlays  # noqa: E402
from screen_spec.render.data import panel_data  # noqa: E402
from screen_spec.render import html_viewer  # noqa: E402
from screen_spec.render.html_viewer import render_screen  # noqa: E402
from screen_spec.yamlio import load_text  # noqa: E402
from test_render_data import V001, collect  # noqa: E402
from test_render_elements import SNAPSHOTS, SnapshotCase  # noqa: E402
from test_render_html import layer_row, second_input  # noqa: E402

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


WIRE = re.compile(r'<section class="(ss-wire(?:-before)?)[ "].*?</section>', re.S)
KINDS = ["is-dialog", "is-bottom-sheet", "is-toast", "is-snackbar"]
# v0.1.0의 상태 -> 와이어 영역 바로 아래 덩이의 순서
ORDER = {
    "default": ["body", *KINDS],
    "saved": ["body", *KINDS],
    "deleted": ["body", *KINDS],
    "confirm-delete": ["body", "scrim", *KINDS],
    "sort": ["body", "is-dialog", "scrim", "is-bottom-sheet", "is-toast", "is-snackbar"],
}


def wires(out):
    """렌더 결과의 와이어 영역(.ss-wire, .ss-wire-before)만 문서 순서로 이은 것."""
    found = "\n".join(m.group(0) for m in WIRE.finditer(out))
    assert found
    return found


def rows(out):
    """비교할 수 있는 렌더 결과의 (as-is 영역들, to-be 영역들)."""
    found = [(m.group(1), m.group(0)) for m in WIRE.finditer(out)]
    return tuple([html for cls, html in found if cls == want] for want in ("ss-wire-before", "ss-wire"))


class _Children(HTMLParser):
    """section 바로 아래 요소의 class와, 그 안 .is-overlay 요소의 ID를 모은다."""
    def __init__(self):
        super().__init__()
        self.depth, self.classes, self.overlay_ids = 0, [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if self.depth == 1:
            self.classes.append(attrs["class"])
        if "is-overlay" in attrs.get("class", "").split():
            self.overlay_ids.append((self.depth, attrs["data-el"]))
        self.depth += 1

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        self.depth -= 1


def children_of(inp, state):
    html = next(h for h in rows(render_screen(inp))[1] if f'data-state="{state}"' in h[:h.index(">")])
    parser = _Children()
    parser.feed(html)
    assert parser.depth == 0
    return parser


def layout_of(inp, state):
    """그 상태 와이어 영역 바로 아래 덩이: body, scrim, 층은 종류 클래스."""
    names = {"ss-wire-body": "body", "ss-scrim": "scrim"}
    return [names.get(c) or c.removeprefix("ss-over ") for c in children_of(inp, state).classes]


def model_010(old, new):
    """v0.1.0 fixture 모델에서 old(한 번 나온다)를 new로 바꾼 입력."""
    text = model_text("v0.1.0")
    assert text.count(old) == 1, old
    return overlay_input(edits={MODEL_010: text.replace(old, new)})


def both_input():
    """delete-dialog와 sort-sheet가 sort 상태에 함께 뜨는 입력."""
    return model_010("visible_in: [confirm-delete]", "visible_in: [confirm-delete, sort]")


def input_01(overlay=None):
    """0.1 모델(예시 A-001 v0.0.1)의 입력. overlay를 주면 최상위 요소 status-message에 그 값을 뜻 없는 키로 넣는다."""
    text = (lintcase.EXAMPLE / V001).read_text(encoding="utf-8")
    old = "  - id: status-message\n"
    assert 'schema_version: "0.1"' in text and text.count(old) == 1
    if overlay is not None:
        text = text.replace(old, old + f"    overlay: {json.dumps(overlay)}\n")
    return collect({V001: text}).inputs[0]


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

    def bump_error(self, old, new):
        """v0.1.0 초안의 schema_version 줄에서 old를 new로 바꾸고 draft bump를 돌린 오류 줄."""
        text = model_text("v0.1.0")
        self.assertEqual(text.count(old), 1)
        edits = with_overlay(upto="v0.0.1")
        edits[DRAFT_DIR + stem("v0.1.0") + ".screen.yaml"] = text.replace(old, new, 1)
        edits[DRAFT_DIR + stem("v0.1.0") + ".md"] = overlaycase.doc_text("v0.1.0")
        root, _ = make_repo(Path(self.tmp) / "r", edits, git=False)
        lines, code = draft_cmd.bump(root, DRAFT_DIR)
        self.assertEqual((code, len(lines)), (1, 1), lines)
        return lines[0]

    def test_bump_newer_schema_says_update(self):
        # 정규화가 먼저 실패하면 업데이트 안내가 나오지 않는다
        self.assertIn("플러그인을 업데이트한다", self.bump_error('schema_version: "0.3"', 'schema_version: "0.4"'))

    def test_bump_unquoted_schema(self):
        line = self.bump_error('schema_version: "0.3"', "schema_version: 0.3")
        self.assertIn('schema_version이 "0.2"나 "0.3"이 아니다', line)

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


class WireSnapshotTest(SnapshotCase):
    def assertBytes(self, name, got):
        """스냅샷 파일과 바이트를 직접 맞춰 본다. assertSnapshot과 달리 SCREEN_SPEC_UPDATE_SNAPSHOTS=1이어도 파일을 쓰지 않는다."""
        self.assertEqual(got.encode("utf-8"), (SNAPSHOTS / name).read_bytes())

    def test_wire_markup_unchanged(self):
        """겹쳐 뜨는 요소가 없는 모델의 와이어 영역은 렌더러 0.15.0과 바이트까지 같다. 이 스냅샷은 갱신하지 않는다."""
        self.assertBytes("wire/second.html", wires(render_screen(second_input())))
        self.assertBytes("wire/first.html", wires(render_screen(collect(with_v010()).inputs[0])))


class WireTest(unittest.TestCase):
    def test_kind_labels(self):
        self.assertEqual(tuple(overlays.KIND_LABELS), schema.OVERLAY_KINDS)
        self.assertEqual(list(overlays.KIND_LABELS.values()), ["다이얼로그", "바텀시트", "토스트", "스낵바"])

    def test_of_keeps_model_order(self):
        got = overlays.of(overlay_input())
        self.assertEqual(list(got), ["delete-dialog", "sort-sheet", "saved-toast", "undo-snackbar"])
        self.assertEqual(got["delete-dialog"], {"kind": "dialog", "blocks_behind": True, "close_on_outside": False})
        self.assertEqual(overlays.of(overlay_input("v0.0.1")), {})

    def test_layers_and_scrim(self):
        inp = overlay_input()
        self.assertEqual({s["id"] for s in inp.states}, set(ORDER))
        for state, order in ORDER.items():
            with self.subTest(state=state):
                self.assertEqual(layout_of(inp, state), order)

    def test_only_top_level_overlay_is_lifted(self):
        """층마다 겹쳐 뜨는 요소가 하나씩 바로 안에 있고, 본문 묶음에는 나머지 최상위 요소가 모델 순서로 있다."""
        inp = overlay_input()
        self.assertEqual(children_of(inp, "sort").overlay_ids, [(2, eid) for eid in overlays.of(inp)])
        section = rows(render_screen(inp))[1][0]
        body = section[section.index('<div class="ss-wire-body">'):section.index('<div class="ss-over ')]
        self.assertEqual(re.findall(r'data-el="([^"]+)"', body), ["todo-title", "todo-list", "todo-row", "add-button"])

    def test_overlay_element_classes(self):
        out = wires(render_screen(overlay_input()))
        self.assertIn('<div class="ss-over is-bottom-sheet"><div class="ss-el ss-container is-shown is-overlay" data-el="sort-sheet">', out)
        self.assertIn('<div class="ss-over is-dialog"><div class="ss-el ss-container is-hidden is-overlay" data-el="delete-dialog">', out)
        self.assertNotRegex(out, r">\s+<div")

    def test_no_overlay_no_new_markup(self):
        out = wires(render_screen(overlay_input("v0.0.1")))
        for cls in ("has-overlay", "ss-wire-body", "ss-over", "ss-scrim", "is-overlay"):
            self.assertNotIn(cls, out)

    def test_free_form_overlay_in_01(self):
        """0.1 모델에 이미 있던 overlay 키는 뜻이 없다. 키가 없을 때와 똑같이 그린다."""
        plain_out = wires(render_screen(input_01()))
        for value in ("dialog", {"kind": "dialog"}, {"kind": "dialog", "blocks_behind": True}):
            with self.subTest(overlay=value):
                inp = input_01(value)
                self.assertEqual(inp.norm.elements["status-message"]["overlay"], value)
                self.assertEqual(overlays.of(inp), {})
                self.assertEqual(wires(render_screen(inp)), plain_out)

    def test_one_scrim_under_topmost_blocker(self):
        self.assertEqual(layout_of(both_input(), "sort"),
                         ["body", "is-dialog", "scrim", "is-bottom-sheet", "is-toast", "is-snackbar"])

    def test_scrim_needs_blocks_behind_true(self):
        """막는지 적지 않았거나 막지 않으면 어두운 면이 없다. 노출 미지정이면 숨은 것이 아니라 어둡게 한다."""
        sheet = "      kind: bottom-sheet\n      blocks_behind: true\n"
        for new in ("      kind: bottom-sheet\n", "      kind: bottom-sheet\n      blocks_behind: false\n"):
            self.assertEqual(layout_of(model_010(sheet, new), "sort"), ["body", *KINDS])
        unspecified = model_010("    visible_in: [sort]\n", "")
        self.assertEqual(layout_of(unspecified, "default"), ORDER["sort"])

    def test_compare_uses_each_model(self):
        """as-is 행은 직전 버전 모델대로, to-be 행은 지금 모델대로 그린다."""
        before, after = rows(render_screen(overlay_input("v0.1.0")))
        self.assertEqual((len(before), len(after)), (5, 5))
        self.assertFalse([h for h in before if "has-overlay" in h or "ss-over" in h])
        self.assertTrue(all(h.startswith('<section class="ss-wire has-overlay" ') for h in after))
        before, after = rows(render_screen(overlay_input("v0.2.0")))
        shown = [h for h in before if 'data-state="confirm-delete"' in h][0]
        self.assertTrue(shown.startswith('<section class="ss-wire-before has-overlay" '))
        self.assertIn('<div class="ss-scrim"></div><div class="ss-over is-dialog">', shown)
        self.assertFalse([h for h in after if "is-dialog" in h])


class PanelTest(unittest.TestCase):
    def test_layer_row(self):
        row = layer_row(render_screen(overlay_input()), 'data-el="delete-dialog"')
        self.assertIn('href="#ss-i-overlay"', row)
        self.assertRegex(row, r'</span><span class="ss-layer-tag">다이얼로그</span>')   # 이름 칸(.ss-layer-label) 바로 뒤

    def test_layer_tag_per_kind(self):
        out = render_screen(overlay_input())
        for eid, label in (("sort-sheet", "바텀시트"), ("saved-toast", "토스트"), ("undo-snackbar", "스낵바")):
            self.assertIn(f'<span class="ss-layer-tag">{label}</span>', layer_row(out, f'data-el="{eid}"'))
        self.assertNotIn("ss-layer-tag", layer_row(out, 'data-el="todo-title"'))
        self.assertNotIn("ss-i-overlay", layer_row(out, 'data-el="todo-title"'))

    def test_unknown_kind_tag_is_escaped(self):
        """표에 없는 종류는 모델 값을 그대로 쓰되 HTML로 꺼내지 않는다."""
        d = {"layers": [{"id": "x", "parent": None, "depth": 0, "name": "x", "type": "container", "has_children": False,
                         "overlay": {"kind": '<b>"k"'}}], "checks": {"items": []}}
        row = layer_row(html_viewer.layer_rows(d), 'data-el="x"')
        self.assertIn('<span class="ss-layer-tag">&lt;b&gt;&quot;k&quot;</span>', row)
        self.assertNotIn("<b>", row)

    def test_removed_row_has_tag_from_old_version(self):
        out = render_screen(overlay_input("v0.2.0"))
        row = layer_row(out, 'data-el="delete-dialog"')
        self.assertIn("is-removed", row)
        self.assertIn('<span class="ss-layer-tag">다이얼로그</span>', row)
        self.assertIn('href="#ss-i-overlay"', row)

    def test_panel_data(self):
        d = panel_data(overlay_input())
        self.assertEqual(d["props"]["saved-toast"]["overlay"], {"kind": "toast"})
        self.assertIsNone(d["props"]["todo-title"]["overlay"])
        self.assertEqual({l["id"]: l["overlay"] for l in d["layers"] if l["overlay"]},
                         {k: v for k, v in overlays.of(overlay_input()).items()})
        self.assertEqual([l["overlay"] for l in d["compare"]["before"]["layers"] if l["overlay"]], [])

    def test_before_layers_use_old_model(self):
        before = panel_data(overlay_input("v0.2.0"))["compare"]["before"]["layers"]
        self.assertEqual(next(l for l in before if l["id"] == "delete-dialog")["overlay"]["kind"], "dialog")

    def test_free_form_01_panel_data(self):
        """0.1 모델의 뜻 없는 overlay 키는 패널 데이터에서도 없는 것과 같다."""
        for value in ("dialog", {"kind": "dialog"}):
            d = panel_data(input_01(overlay=value))
            self.assertIsNone(d["props"]["status-message"]["overlay"])
            self.assertEqual([l["overlay"] for l in d["layers"]], [None] * len(d["layers"]))

    def test_diff_field(self):
        inp = overlay_input("v0.1.0")
        self.assertEqual(inp.parent_version, "v0.0.1")
        diff_els = panel_data(inp)["compare"]["diff"]["elements"]
        self.assertEqual(next(e for e in diff_els if e["id"] == "sort-sheet")["props"], ["overlay"])

    def test_kinds_for_props_panel(self):
        out = render_screen(overlay_input())
        m = re.search(r'data-overlay-kinds="([^"]*)"', out)
        self.assertEqual(json.loads(html.unescape(m.group(1))), overlays.KIND_LABELS)

    def test_icon(self):
        self.assertEqual(layer_icons.icon_key("overlay"), "default")
        self.assertEqual(list(layer_icons.ICONS)[-4:], ["overlay", "default", "hidden", "external"])


if __name__ == "__main__":
    unittest.main()
