"""디자인 준비 검사 DS-01~DS-09 계산 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_readiness.py' -v
"""
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import EXAMPLE, FIXTURE02, MODEL_DIR, STEM02  # noqa: E402
from screen_spec import compat  # noqa: E402
from screen_spec.model import readiness  # noqa: E402
from screen_spec.model.normal import normalize  # noqa: E402
from screen_spec.model.readiness import custom_ratio, evaluate, max_percent  # noqa: E402
from screen_spec.yamlio import load_text  # noqa: E402

M2_MODEL = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
V001 = (EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")
STATES = [{"id": "default", "kind": "default"}, {"id": "offline", "kind": "offline"}]
VIS = "노출 상태(visible_in)가 정해지지 않았다"


def failed(checks):
    return sorted((c.rule, c.target, c.message) for c in checks if not c.passed)


def passed(checks):
    return sorted((c.rule, c.target) for c in checks if c.passed)


def run(elements, states=None, next_=None, pct=20):
    model = {"schema_version": "0.2", "elements": elements, "states": STATES if states is None else states,
             "next": [] if next_ is None else next_}
    return evaluate(normalize(model), "A-001", pct)


def el(eid, typ, **extra):
    return dict({"id": eid, "type": typ, "visible_in": ["default", "offline"]}, **extra)


def rule(checks, rid):
    return [c for c in checks if c.rule == rid]


class ReadinessTest(unittest.TestCase):
    def test_complete_fixture_has_no_failure(self):
        self.assertEqual(failed(evaluate(normalize(load_text(M2_MODEL)), "A-001", 20)), [])

    def test_example_v001_failures(self):
        got = failed(evaluate(normalize(load_text(V001)), "A-001", 20))
        self.assertEqual(got, sorted([
            ("DS-01", "logo", VIS),
            ("DS-04", "logo", '대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다'),
            ("DS-01", "status-message", VIS), ("DS-02", "status-message", "문구(text)가 없다"),
            ("DS-03", "status-message", "최대 길이(max_length)가 없다"),
            ("DS-01", "retry-button", VIS), ("DS-02", "retry-button", "문구(label)가 없다"),
            ("DS-03", "retry-button", "최대 길이(max_length)가 없다"),
            ("DS-05", "retry-button", "이 요소를 조작하는 상태 전이(transitions[].by)가 없다"),
            ("DS-06", "A-001", "next[0], next[1]에 이동 방식(transition)이 없다")]))

    def test_ds01_unspecified(self):
        c = rule(run([{"id": "t", "type": "text"}]), "DS-01")
        self.assertEqual([(x.target, x.passed, x.message) for x in c], [("t", False, VIS)])

    def test_ds01_visible_in_passes(self):
        c = rule(run([el("t", "text")]), "DS-01")
        self.assertEqual([(x.target, x.passed, x.message) for x in c], [("t", True, None)])

    def test_container_not_target(self):
        c = run([{"id": "box", "type": "container", "children": [el("t", "text")]}])
        self.assertEqual([x.target for x in rule(c, "DS-01")], ["t"])

    def test_ds01_inherited_scope_is_unspecified(self):
        box = {"id": "box", "type": "container", "visible_in": ["offline"],
               "children": [{"id": "t", "type": "text"}]}
        self.assertIn(("DS-01", "t", VIS), failed(run([box])))

    def test_ds02_missing(self):
        self.assertIn(("DS-02", "t", "문구(text)가 없다"), failed(run([el("t", "text")])))
        self.assertIn(("DS-02", "b", "문구(label)가 없다"), failed(run([el("b", "button", props={"label": None})])))

    def test_ds02_present_passes(self):
        c = rule(run([el("t", "text", props={"text": "가"}), el("i", "input", props={"label": "이름"})]), "DS-02")
        self.assertEqual([(x.target, x.passed) for x in c], [("t", True), ("i", True)])

    def test_ds02_map_missing_state(self):
        c = run([el("t", "text", props={"text": {"default": "가"}})])
        self.assertIn(("DS-02", "t", "문구(text)에 보이는 상태 offline의 값이 없다"), failed(c))

    def test_ds02_map_only_visible_states(self):
        box = {"id": "box", "type": "container", "visible_in": ["offline"],
               "children": [{"id": "t", "type": "text", "visible_in": ["offline"], "props": {"text": {"offline": "가"}}}]}
        self.assertEqual([(x.passed) for x in rule(run([box]), "DS-02")], [True])

    def test_ds03_missing(self):
        self.assertIn(("DS-03", "t", "최대 길이(max_length)가 없다"), failed(run([el("t", "text")])))

    def test_ds03_passes(self):
        c = rule(run([el("t", "text", props={"max_length": {"chars": 10}})]), "DS-03")
        self.assertEqual([x.passed for x in c], [True])

    def test_ds04_missing(self):
        c = run([el("p", "image")])
        self.assertIn(("DS-04", "p", '대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다'), failed(c))

    def test_ds04_empty_alt_passes(self):
        self.assertEqual([x.passed for x in rule(run([el("p", "image", props={"alt": ""})]), "DS-04")], [True])

    def test_ds05_missing(self):
        c = run([el("b", "button")], states=[{"id": "default", "kind": "default", "transitions": [{"to": "offline"}]},
                                              {"id": "offline", "kind": "offline"}])
        self.assertIn(("DS-05", "b", "이 요소를 조작하는 상태 전이(transitions[].by)가 없다"), failed(c))

    def test_ds05_by_passes(self):
        c = run([el("b", "link")], states=[{"id": "default", "kind": "default", "transitions": [{"by": "b", "to": "offline"}]},
                                            {"id": "offline", "kind": "offline"}])
        self.assertEqual([x.passed for x in rule(c, "DS-05")], [True])

    def test_ds06_missing_transition(self):
        c = run([], next_=[{"to": ["H-001"], "transition": "push"}, {"to": ["A"]}, {"to": ["B"]}])
        self.assertIn(("DS-06", "A-001", "next[1], next[2]에 이동 방식(transition)이 없다"), failed(c))

    def test_ds06_with_transition_passes(self):
        c = rule(run([], next_=[{"to": ["H-001"], "transition": "push"}]), "DS-06")
        self.assertEqual([(x.kind, x.target, x.passed) for x in c], [("screen", "A-001", True)])

    def test_ds06_no_next_passes(self):
        c = rule(run([], next_=[]), "DS-06")
        self.assertEqual([x.passed for x in c], [True])

    def test_ds07_state_without_visible(self):
        c = run([el("t", "text", visible_in=["default"])])
        self.assertEqual([(x.rule, x.target, x.message) for x in rule(c, "DS-07") if not x.passed],
                         [("DS-07", "offline", "이 상태에서 보이는 요소가 없다")])
        self.assertIn(("DS-07", "default"), passed(c))

    def test_ds08_boundary(self):
        base = [el(f"t{i}", "text") for i in range(4)]
        one = rule(run(base + [el("c1", "custom")]), "DS-08")
        self.assertEqual([x.passed for x in one], [True])
        two = rule(run(base[:3] + [el("c1", "custom"), el("c2", "custom")]), "DS-08")
        self.assertEqual([(x.passed, x.message, x.level) for x in two],
                         [(False, "예외 요소(custom)가 2/5개로 기준 20%를 넘는다", compat.WARNING)])
        self.assertTrue(rule(run(base[:3] + [el("c1", "custom"), el("c2", "custom")], pct=50), "DS-08")[0].passed)

    def test_ds08_legacy_not_counted(self):
        model = {"schema_version": "0.1", "elements": [{"id": "a", "type": "widget"}, {"id": "b", "type": "gizmo"},
                                                        {"id": "c", "type": "text"}], "states": STATES}
        norm = normalize(model)
        self.assertEqual(custom_ratio(norm), (0, 3))
        self.assertEqual([x.passed for x in rule(evaluate(norm, "A-001", 20), "DS-08")], [True])

    def test_ds08_legacy_model_not_target(self):
        # 0.1은 type이 자유 문자열이라 custom이 0.2의 예외 요소와 뜻이 같지 않다. legacy면 DS-08 항목을 만들지 않는다
        model = {"schema_version": "0.1", "elements": [{"id": "a", "type": "custom"}, {"id": "b", "type": "text"}],
                 "states": STATES}
        norm = normalize(model)
        self.assertEqual(custom_ratio(norm), (1, 2))
        self.assertEqual(rule(evaluate(norm, "A-001", 20, legacy=True), "DS-08"), [])
        self.assertEqual([x.passed for x in rule(evaluate(norm, "A-001", 20), "DS-08")], [False])
        self.assertEqual([x.passed for x in rule(evaluate(norm, "A-001", 20, legacy=False), "DS-08")], [False])

    def test_no_elements(self):
        c = run([])
        self.assertEqual(rule(c, "DS-08"), [])
        self.assertEqual([(x.target, x.passed) for x in rule(c, "DS-07")], [("default", False), ("offline", False)])

    def test_ds09_missing_duration(self):
        c = run([el("p", "image", props={"alt": "", "animation": {"kind": "lottie"}})])
        self.assertIn(("DS-09", "p", "애니메이션 길이(animation.duration_ms)가 없다"), failed(c))

    def test_ds09_with_duration_passes(self):
        c = run([el("p", "image", props={"animation": {"kind": "lottie", "duration_ms": 300}})])
        self.assertEqual([x.passed for x in rule(c, "DS-09")], [True])

    def test_ds09_none_kind_passes(self):
        c = run([el("p", "image", props={"animation": {"kind": "none"}})])
        self.assertEqual([x.passed for x in rule(c, "DS-09")], [True])

    def test_ds09_no_animation_not_target(self):
        self.assertEqual(rule(run([el("p", "image")]), "DS-09"), [])

    def test_levels(self):
        c = run([el("t", "text"), el("c1", "custom"), el("c2", "custom")])
        for x in c:
            self.assertEqual(x.level, compat.WARNING if x.rule == "DS-08" else compat.NOTE, x)
        self.assertEqual(readiness.RULES["DS-02"][1], "문구")

    def test_order(self):
        c = run([el("t", "text", props={"text": "가"}), el("b", "button")], next_=[{"to": ["X"]}])
        self.assertEqual([(x.kind, x.target, x.rule) for x in c], [
            ("screen", "A-001", "DS-06"), ("screen", "A-001", "DS-08"),
            ("element", "t", "DS-01"), ("element", "t", "DS-02"), ("element", "t", "DS-03"),
            ("element", "b", "DS-01"), ("element", "b", "DS-02"), ("element", "b", "DS-03"), ("element", "b", "DS-05"),
            ("state", "default", "DS-07"), ("state", "offline", "DS-07")])

    def test_every_rule_reachable(self):
        # 등록된 규칙마다 통과든 실패든 항목을 하나 이상 낼 수 있어야 한다(등록만 하고 돌지 않는 규칙이 없다)
        c = run([el("t", "text"), el("b", "button"), el("p", "image", props={"animation": {"kind": "lottie"}}),
                 el("c1", "custom")], next_=[{"to": ["X"]}])
        self.assertEqual(sorted({x.rule for x in c}), sorted(readiness.RULES))

    def test_registry_is_rules(self):
        # 규칙은 REGISTRY 한 곳에 ID·수준·제목·대상 종류·함수로 한 번만 등록한다. RULES는 그 목록에서 만든다
        reg = readiness.REGISTRY
        self.assertEqual([r.id for r in reg], sorted(r.id for r in reg))
        self.assertEqual(readiness.RULES, {r.id: (r.level, r.title) for r in reg})
        self.assertEqual(list(readiness.RULES), [f"DS-0{n}" for n in range(1, 10)])
        self.assertTrue(all(r.kind in ("screen", "element", "state") and callable(r.check) for r in reg))
        self.assertEqual({r.id: r.kind for r in reg}, {
            "DS-01": "element", "DS-02": "element", "DS-03": "element", "DS-04": "element", "DS-05": "element",
            "DS-06": "screen", "DS-07": "state", "DS-08": "screen", "DS-09": "element"})

    def test_registration_errors_raise(self):
        # 등록 실수는 assert가 아니라 ValueError라 `python -O`에서도 드러난다(#25)
        with self.assertRaisesRegex(ValueError, "DS-99: 대상 종류 'page'"):
            readiness._rule("DS-99", compat.NOTE, "제목", "page")
        dup = [readiness.Rule("DS-02", compat.NOTE, "", "screen", None), readiness.Rule("DS-01", compat.NOTE, "", "screen", None),
               readiness.Rule("DS-02", compat.NOTE, "", "element", None)]
        with self.assertRaisesRegex(ValueError, "같은 규칙 ID를 두 번 등록했다: DS-02"):
            readiness._registry(dup)
        self.assertEqual([r.id for r in readiness._registry(dup[1:2] + dup[:1])], ["DS-01", "DS-02"])

    def test_registration_checks_survive_optimize(self):
        code = ("import sys; sys.path.insert(0, %r)\nfrom screen_spec.model import readiness\n"
                "try:\n    readiness._rule('DS-99', 'x', 'y', 'page')\nexcept ValueError:\n    print('raised')\n"
                % str(lintcase.PLUGIN / "scripts"))
        res = subprocess.run([sys.executable, "-O", "-c", code], capture_output=True, text=True, check=False)
        self.assertEqual(res.stdout.strip(), "raised", res.stderr)

    def test_max_percent(self):
        for cfg in (None, {}, {"lint": 3}, {"lint": {}}):
            self.assertEqual(max_percent(cfg), (20, None), cfg)
        for v in (1, 100):
            self.assertEqual(max_percent({"lint": {"custom_element_max_percent": v}}), (v, None))
        for v in (0, 101, "20", True, 20.5):
            self.assertEqual(max_percent({"lint": {"custom_element_max_percent": v}}),
                             (20, f"lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 {v!r})"))


if __name__ == "__main__":
    unittest.main()
