"""렌더 입력 수집(source)과 노출 계산(visibility) 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -v
"""
import json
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
from screen_spec.render import data, flow, panels, source, visibility  # noqa: E402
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
        self.assertEqual((render.RENDERER_VERSION, render.DEFAULT_FORMAT, sorted(render.BACKENDS)), ("0.18.0", "html-viewer", ["html-viewer"]))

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
        self.assertEqual((col.inputs[0].parent_version, second.parent_version), (None, "v0.0.1"))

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
        self.assertEqual(doc.error, "미확정 사항 섹션을 읽을 수 없다")
        self.assertIsNone(doc.history_error)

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
        self.assertIsInstance(col.inputs[1].doc.open_items, list)
        self.assertEqual(col.inputs[1].doc.history_error, "개정 이력 표의 헤더가 양식과 다르다")

    def test_invalid_config_warning(self):
        rel, text = lintcase.replace(lintcase.CFG, "  base_ref: origin/develop\n",
                                     "  base_ref: origin/develop\n  custom_element_max_percent: 0\n")
        col = collect({rel: text})
        self.assertEqual(col.warnings, [("screen-spec.config.yaml",
                                         "lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 0). 기본값 20으로 검사했다")])
        self.assertEqual(col.inputs[0].custom_max_percent, 20)
        self.assertFalse([i for i in col.issues if i.rule == "SS-00"])

    def test_valid_config_percent(self):
        rel, text = lintcase.replace(lintcase.CFG, "  base_ref: origin/develop\n",
                                     "  base_ref: origin/develop\n  custom_element_max_percent: 50\n")
        col = collect({rel: text})
        self.assertEqual((col.warnings, col.inputs[0].custom_max_percent), ([], 50))

    def test_screen_filter(self):
        self.assertEqual(collect(with_v010(), ["Z-999"]).inputs, [])
        self.assertEqual(len(collect(with_v010(), ["A-001"]).inputs), 2)


class TargetsTest(unittest.TestCase):
    """흐름 바 링크 대상: 화면 ID마다 그릴 수 있는 버전 하나(현행 우선, 없으면 가장 높은 버전)."""

    def test_targets_cover_all_screens_even_with_filter(self):
        col = collect(lintcase.with_home(with_v010()), ["A-001"])
        self.assertEqual([i.screen_id for i in col.inputs], ["A-001", "A-001"])
        targets = col.inputs[0].targets
        self.assertEqual(sorted(targets), ["A-001", "H-001"])
        self.assertEqual(targets["H-001"], source.FlowTarget("홈", lintcase.HOME_MODEL))
        self.assertIs(col.inputs[1].targets, targets)

    def test_target_prefers_current(self):
        # 예시 위키는 v0.0.1을 현행으로 둔다
        self.assertEqual(collect(with_v010()).inputs[0].targets["A-001"], source.FlowTarget("스플래시", V001))

    def test_target_falls_back_to_highest(self):
        wiki = (lintcase.EXAMPLE / lintcase.WIKI_A001).read_text(encoding="utf-8").replace("status: current", "status: draft")
        targets = collect(with_v010({lintcase.WIKI_A001: wiki})).inputs[0].targets
        self.assertEqual(targets["A-001"].model_rel, M2)

    def test_target_skips_invalid_versions(self):
        wiki = (lintcase.EXAMPLE / lintcase.WIKI_A001).read_text(encoding="utf-8").replace("status: current", "status: draft")
        path, text = fixture02("kind: offline", "kind: nope")
        targets = collect(with_v010({lintcase.WIKI_A001: wiki, path: text})).inputs[0].targets
        self.assertEqual(targets["A-001"].model_rel, V001)

    def test_target_without_renderable_version(self):
        broken = {lintcase.HOME_MODEL: "schema_version: [\n"}
        targets = collect(lintcase.with_home(dict(with_v010(), **broken))).inputs[0].targets
        self.assertEqual(targets["H-001"], source.FlowTarget("홈", None))

    def test_default_targets_empty(self):
        self.assertEqual(source.ScreenInput.__dataclass_fields__["targets"].default_factory(), {})


EXT = {"when": None, "kind": "external", "id": "external", "name": None}


class FlowDataTest(unittest.TestCase):
    """흐름 바 데이터: 대상 값 하나가 줄 하나, 종류는 FLOW_KINDS 키."""

    def test_example_flow(self):
        fl = data.panel_data(fixture_input())["flow"]
        self.assertEqual(fl["entry"], [dict(EXT, when="앱 아이콘으로 실행"), dict(EXT, when="푸시 알림이나 딥링크로 실행")])
        self.assertEqual(fl["next"][0], {"when": "앱 버전이 지원 범위이고 로그인 토큰이 유효함", "kind": "missing", "id": "H-001",
                                         "name": None, "transition": "replace"})
        self.assertEqual([(r["id"], r["kind"]) for r in fl["next"]], [("H-001", "missing"), ("A-002", "missing")])

    def test_next_screen_kind_when_target_renders(self):
        row = data.panel_data(fixture_input(lintcase.with_home(with_v010())))["flow"]["next"][0]
        self.assertEqual((row["kind"], row["id"], row["name"]), ("screen", "H-001", "홈"))

    def test_folder_without_renderable_version_is_missing_with_name(self):
        edits = lintcase.with_home(dict(with_v010(), **{lintcase.HOME_MODEL: "schema_version: [\n"}))
        row = data.panel_data(fixture_input(edits))["flow"]["next"][0]
        self.assertEqual((row["kind"], row["name"]), ("missing", "홈"))

    def test_many_targets_make_many_rows(self):
        path, text = fixture02("    to: [H-001]\n", "    to: [H-001, A-002]\n")
        rows = data.panel_data(fixture_input(with_v010({path: text})))["flow"]["next"]
        self.assertEqual([(r["id"], r["when"]) for r in rows[:2]],
                         [("H-001", "앱 버전이 지원 범위이고 로그인 토큰이 유효함"), ("A-002", "앱 버전이 지원 범위이고 로그인 토큰이 유효함")])
        self.assertEqual(len(rows), 3)

    def test_odd_values_do_not_raise(self):
        inp = fixture_input()
        inp.norm.entry = ["x", {"when": "w", "from": "H-001"}, {"when": "w", "from": [1, "external"]}, {"from": ["external"]}]
        inp.norm.next = [None, {"when": "v", "to": "A-002", "transition": 3}]
        fl = flow.build(inp, None)
        self.assertEqual(fl["entry"], [{"when": "w", "kind": "missing", "id": "H-001", "name": None},
                                       dict(EXT, when="w"), EXT])
        self.assertEqual(fl["next"], [{"when": "v", "kind": "missing", "id": "A-002", "name": None, "transition": "3"}])

    def test_kind_lookup_is_nfc(self):
        import unicodedata
        targets = {unicodedata.normalize("NFC", "홈-1"): source.FlowTarget("홈", "raw/a/b/c.screen.yaml")}
        self.assertEqual(flow.flow_kind(unicodedata.normalize("NFD", "홈-1"), targets), "screen")
        self.assertEqual(flow.flow_kind("external", targets), "external")
        self.assertEqual(flow.flow_kind("Z-9", targets), "missing")

    def test_kinds_table_keys(self):
        from screen_spec.render import layer_icons
        self.assertEqual(list(flow.FLOW_KINDS), ["screen", "missing", "external"])
        self.assertEqual(flow.FLOW_KINDS["missing"].note, "기획 없음")
        self.assertEqual([k.link for k in flow.FLOW_KINDS.values()], [True, False, False])
        for kind in flow.FLOW_KINDS.values():
            self.assertIn(kind.icon, layer_icons.ICONS)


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

    def test_self_nested_duplicate_terminates(self):
        # x > y > x: siblings에는 y -> x가 생기지만 x의 부모는 최상위다. 실제 자식으로만 내려가야 끝난다
        n = norm_of(el("x", kids=[el("y", kids=[el("x")])]))
        self.assertEqual(n.siblings["y"], ["x"])
        self.assertEqual(visibility.compute(n, ["a"]), {"a": {"x": "unspecified", "y": "unspecified"}})

    def test_model_01_all_unspecified(self):
        n = normalize({"schema_version": "0.1", "elements": [
            {"id": "a", "type": "text"}, {"id": "b", "type": "container", "children": [{"id": "c", "type": "text"}]}]})
        vis = visibility.compute(n, ["s1", "s2"])
        self.assertTrue(all(v == "unspecified" for per in vis.values() for v in per.values()))


def fixture_input(edits=None, remove=None):
    return collect(edits if edits is not None else with_v010(), remove=remove).inputs[1]


class PanelDataTest(unittest.TestCase):
    def setUp(self):
        self.d = data.panel_data(fixture_input())

    def test_top_keys(self):
        self.assertEqual(sorted(self.d), ["checks", "compare", "default_state", "flow", "history", "inspect", "layers",
                                          "props", "screen", "states", "visibility"])
        self.assertEqual(self.d["checks"]["summary"]["failed"], 0)
        self.assertEqual(self.d["default_state"], "default")

    def test_checks_match_lint(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root, sha = lintcase.make_repo(tmp, {})
            _, out = lintcase._lint_in_process(root, sha, notes=True)
        lint_set = set()
        for line in out.splitlines():
            parts = line.split("\t")
            if parts[0].startswith("DS-"):
                lint_set.add((parts[0], parts[3]))
        inp = collect({}).inputs[0]
        items = data.panel_data(inp)["checks"]["items"]
        got = {(c["rule"], f'{c["target"]}: {c["message"]}') for c in items if not c["passed"]}
        self.assertEqual(len(got), 10)
        self.assertEqual(got, lint_set)

    def test_checks_passed_listed(self):
        items = [c for c in self.d["checks"]["items"] if c["target"] == "retry-button"]
        self.assertEqual([c["rule"] for c in items], ["DS-01", "DS-02", "DS-03", "DS-05"])
        self.assertTrue(all(c["passed"] and c["message"] is None and c["kind"] == "element" for c in items))
        self.assertEqual(items[0]["title"], "노출 상태")

    def test_checks_custom(self):
        self.assertEqual(self.d["checks"]["custom"], {"count": 0, "total": 3, "max_percent": 20})
        self.assertEqual(self.d["checks"]["summary"]["failed"], 0)

    def test_checks_legacy_custom_no_ds08(self):
        # 0.1 모델의 type: custom은 lint와 같이 DS-08 항목을 만들지 않는다. 수는 checks.custom에 그대로 남는다
        rel, text = lintcase.replace(V001, "  - id: logo\n    type: image\n", "  - id: logo\n    type: custom\n")
        checks = data.panel_data(collect({rel: text}).inputs[0])["checks"]
        self.assertEqual([c for c in checks["items"] if c["rule"] == "DS-08"], [])
        self.assertEqual(checks["custom"], {"count": 1, "total": 3, "max_percent": 20})

    def test_layers_order(self):
        self.assertEqual([(l["id"], l["depth"], l["parent"], l["has_children"]) for l in self.d["layers"]],
                         [("brand-area", 0, None, True), ("logo", 1, "brand-area", False),
                          ("feedback-area", 0, None, True), ("status-message", 1, "feedback-area", False),
                          ("retry-button", 1, "feedback-area", False)])

    def test_states(self):
        self.assertEqual([s["id"] for s in self.d["states"]], ["default", "loading", "check-failed", "offline"])
        self.assertEqual(self.d["states"][2]["transitions"], [{"when": "탭", "to": "loading", "by": "retry-button"}])
        self.assertEqual(self.d["states"][0]["transitions"][0], {"when": "애니메이션과 확인이 모두 끝남", "to": "next", "by": None})

    def test_actions_and_history(self):
        retry = self.d["props"]["retry-button"]
        self.assertEqual(retry["actions"], [{"state": "check-failed", "when": "탭", "to": "loading"},
                                            {"state": "offline", "when": "탭", "to": "loading"}])
        self.assertEqual(retry["history"], ["v0.1.0"])
        self.assertEqual([r["version"] for r in self.d["history"]["rows"]], ["v0.1.0", "v0.0.1"])
        self.assertEqual([r["bump"] for r in self.d["history"]["rows"]], ["minor", None])
        self.assertEqual([r["kind"] for r in self.d["history"]["rows"]], ["수정", "생성"])
        self.assertIsNone(self.d["history"]["error"])

    def test_props_fields(self):
        logo = self.d["props"]["logo"]
        self.assertEqual((logo["name"], logo["type"], logo["parent"], logo["legacy_type"]), (None, "image", "brand-area", None))
        self.assertEqual(logo["visible_in"], ["default", "loading", "check-failed", "offline"])
        self.assertEqual(logo["props"]["asset"], "splash_logo.json")
        self.assertEqual(self.d["props"]["brand-area"]["layout"], {"direction": "vertical", "align": "center"})
        self.assertEqual(self.d["props"]["status-message"]["a11y"], {"role": "status", "live": "polite"})
        self.assertEqual(sorted(logo), ["a11y", "actions", "description", "history", "layout", "legacy_type", "name",
                                        "open", "overlay", "parent", "props", "scroll", "type", "visible_in"])

    def test_element_open_items(self):
        self.assertEqual(self.d["props"]["logo"]["open"], [])
        text = "강제 업데이트가 필요한 버전일 때 `retry-button`을 숨길지"
        inp = fixture_input()
        inp.doc.open_items = ["무관한 항목", text]
        d = data.panel_data(inp)
        self.assertEqual(d["props"]["retry-button"]["open"], [text])
        self.assertEqual(d["props"]["logo"]["open"], [])

    def test_screen_props(self):
        s = self.d["screen"]
        self.assertEqual((s["id"], s["name"], s["app"], s["version"], s["schema_version"]),
                         ("A-001", "스플래시", "sample", "v0.1.0", "0.2"))
        self.assertEqual(s["parent_version"], "v0.0.1")
        self.assertEqual(s["source"], M2)
        self.assertEqual(s["next"][0], {"when": "앱 버전이 지원 범위이고 로그인 토큰이 유효함", "to": ["H-001"], "transition": "replace"})
        self.assertEqual(s["entry"][0], {"when": "앱 아이콘으로 실행", "from": ["external"]})
        self.assertEqual(s["counts"], {"elements": 5, "states": 4, "open": 5})

    def test_title_from_model(self):
        self.assertEqual(self.d["screen"]["title"], "스플래시")
        d = data.panel_data(fixture_input(with_v010(dict([fixture02("title: 스플래시", "title: 시작")]))))
        self.assertEqual((d["screen"]["name"], d["screen"]["title"]), ("스플래시", "시작"))

    def test_visibility(self):
        self.assertEqual(self.d["visibility"]["offline"]["retry-button"], "shown")

    def test_no_doc(self):
        d = data.panel_data(fixture_input(remove=DOC2))
        self.assertEqual(d["history"], {"rows": [], "error": "파일이 없다"})
        self.assertIsNone(d["screen"]["counts"]["open"])
        self.assertEqual(d["props"]["retry-button"]["history"], [])

    def test_only_open_items_missing(self):
        """미확정 사항만 못 읽으면 이력 행은 그대로, history.error는 None, 미확정 수는 알 수 없음(None)."""
        d = data.panel_data(fixture_input(with_v010(dict([drop_section("미확정 사항")]))))
        self.assertEqual([r["version"] for r in d["history"]["rows"]], ["v0.1.0", "v0.0.1"])
        self.assertIsNone(d["history"]["error"])
        self.assertIsNone(d["screen"]["counts"]["open"])

    def test_bad_history_header_keeps_open_items(self):
        text = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
        inp = fixture_input(with_v010({DOC2: text.replace("| 버전 | 날짜 |", "| 판 | 날짜 |", 1)}))
        d = data.panel_data(inp)
        self.assertEqual(d["history"], {"rows": [], "error": "개정 이력 표의 헤더가 양식과 다르다"})
        self.assertEqual(d["screen"]["counts"]["open"], 5)
        self.assertEqual(len(inp.doc.open_items), 5)

    def test_panel_registry(self):
        self.assertEqual([(p.id, p.slot, p.title) for p in panels.PANELS],
                         [("inspect", "mode", "검사"), ("compare", "mode", "비교"), ("layers", "left", "레이어"), ("states", "left", "상태 전이"), ("checks", "left", "검사"),
                          ("flow", "center-bottom", "흐름"), ("props", "right-tab", "속성"), ("history", "right-tab", "이력")])

    def test_json_stable(self):
        a = json.dumps(data.panel_data(fixture_input()), sort_keys=True, ensure_ascii=False)
        b = json.dumps(data.panel_data(fixture_input()), sort_keys=True, ensure_ascii=False)
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
