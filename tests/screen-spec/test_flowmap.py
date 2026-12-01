"""화면 지도 노드·간선 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k flowmap"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import EXAMPLE, MODEL_DIR  # noqa: E402
from screen_spec.lint import core  # noqa: E402
from screen_spec.model import flowmap  # noqa: E402
from screen_spec.model.flowmap import CURRENT, EXTERNAL, PENDING, UNPLANNED, Edge  # noqa: E402

MODEL = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
DOC = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
PAGE = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
REG = "screen-ids.yaml"
STEM = "A-001-스플래시-기획-v0.0.1"


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def with_next(block):
    """예제 모델의 next 블록(`next:`부터 `elements:` 앞까지)을 block으로 바꾼다."""
    text = read(MODEL)
    head, rest = text.split("next:\n", 1)
    tail = rest[rest.index("elements:\n"):]
    return head + "next:\n" + block + tail


class FlowmapCase(unittest.TestCase):
    def build(self, edits=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root, _ = lintcase.make_repo(tmp.name, edits)
        return flowmap.build(core.build_context(root, None))

    def edges(self, fm):
        return {(e.src, e.dst): e.labels for e in fm.edges}

    def test_example_nodes(self):
        fm = self.build()
        self.assertEqual([n.screen_id for n in fm.nodes], ["A-001", "A-002", "H-001"])
        a = fm.nodes[0]
        self.assertEqual((a.status, a.start, a.doc_stem, a.model_rel, a.reason, a.name, a.app),
                         (CURRENT, True, STEM, MODEL, None, "스플래시", "sample"))
        self.assertEqual([n.status for n in fm.nodes[1:]], [UNPLANNED, UNPLANNED])
        self.assertEqual(fm.edges[0], Edge(EXTERNAL, "A-001", ("앱 아이콘으로 실행", "푸시 알림이나 딥링크로 실행")))
        self.assertEqual(self.edges(fm)[("A-001", "H-001")], ("앱 버전이 지원 범위이고 로그인 토큰이 유효함",))
        self.assertEqual(self.edges(fm)[("A-001", "A-002")], ("앱 버전이 지원 범위이고 로그인 토큰이 없거나 만료됨",))
        self.assertEqual([(e.src, e.dst) for e in fm.edges],
                         [(EXTERNAL, "A-001"), ("A-001", "A-002"), ("A-001", "H-001")])
        self.assertEqual(fm.entries, {"A-001": frozenset()})
        self.assertEqual([(a.rule, a.text) for a in fm.alerts],
                         [("SS-20", "A-002: 기획 없음"), ("SS-20", "H-001: 기획 없음")])
        self.assertEqual((fm.auto, fm.unknown, fm.retired), ({}, (("A-001", "화면 모델 0.1"),), ()))

    def pending(self, edits):
        n = self.build(edits).nodes[0]
        self.assertEqual((n.screen_id, n.status), ("A-001", PENDING))
        self.assertEqual((n.model_rel, n.doc_stem, n.start), (None, None, False))
        return n.reason

    def test_pending_reasons(self):
        self.assertEqual(self.pending({PAGE: None}), "sources 페이지 없음")
        self.assertEqual(self.pending({PAGE: read(PAGE).replace("status: current", "status: partial")}),
                         "현행 판본 없음")
        stem2 = "A-001-스플래시-기획-v0.0.2"
        two = {MODEL_DIR + stem2 + ".md": read(DOC),
               MODEL_DIR + stem2 + ".screen.yaml": read(MODEL).replace("v0.0.1", "v0.0.2"),
               f"wiki/sources/{stem2}.md": read(PAGE).replace("v0.0.1", "v0.0.2")}
        self.assertEqual(self.pending(two), "현행 판본이 둘 이상")
        self.assertEqual(self.pending({MODEL: "a: [\n"}), "현행 모델을 읽을 수 없음")
        self.assertEqual(self.pending({MODEL: None}), "현행 모델을 읽을 수 없음")
        bad = read(MODEL).replace("id: A-001", "id: A-009", 1)
        self.assertEqual(self.pending({MODEL: bad}), "현행 모델을 읽을 수 없음")

    def test_retired_excluded(self):
        fm = self.build({REG: read(REG).replace("H-001: {name: 홈, app: sample}",
                                                "H-001: {name: 홈, app: sample, retired: true}")})
        self.assertEqual([n.screen_id for n in fm.nodes], ["A-001", "A-002"])
        self.assertEqual(fm.retired, (("H-001", "홈", "sample"),))

    def test_same_pair_merged(self):
        fm = self.build({MODEL: with_next("  - when: 가\n    to: [H-001]\n  - when: 나\n    to: [A-002, H-001]\n")})
        self.assertEqual(self.edges(fm)[("A-001", "H-001")], ("가", "나"))
        self.assertEqual(self.edges(fm)[("A-001", "A-002")], ("나",))
        self.assertEqual(len(fm.edges), 3)

    def test_transition_in_label(self):
        fm = self.build({MODEL: with_next("  - when: 가\n    to: [H-001]\n    transition: push\n")})
        self.assertEqual(self.edges(fm)[("A-001", "H-001")], ("가 · push",))

    def test_back_dropped(self):
        fm = self.build({MODEL: with_next("  - when: 가\n    to: [back]\n  - when: 나\n    to: [back, H-001]\n")})
        self.assertEqual([(e.src, e.dst) for e in fm.edges if e.src != EXTERNAL], [("A-001", "H-001")])

    def test_folder_app_differs_from_registry(self):
        fm = self.build({REG: read(REG).replace("A-001: {name: 스플래시, app: sample}",
                                                "A-001: {name: 스플래시, app: other}")})
        self.assertEqual(fm.nodes[0].app, "other")

    def test_malformed_flow_values_ignored(self):
        # lint는 이런 모델을 SS-09 오류로 막는다. 방어 코드가 그래도 안 터지는지 오류 검사를 건너뛰고 본다
        with mock.patch.object(flowmap, "_broken_models", return_value=set()):
            fm = self.build({MODEL: with_next("  - when: 가\n    to: H-001\n  - when: 나\n    to: [3, null, A-002]\n"
                                              "  - 문자열\n")})
        self.assertEqual([(e.src, e.dst) for e in fm.edges if e.src != EXTERNAL], [("A-001", "A-002")])

    def test_repeated_target_labelled_once(self):
        # 같은 항목 안의 중복 대상은 SS 규칙이 막을 수 있다. 오류 검사를 건너뛰고 라벨 중복만 본다
        text = with_next("  - when: 가\n    to: [H-001, H-001]\n")
        text = text.replace("    from: [external]\n", "    from: [external, external]\n", 1)
        with mock.patch.object(flowmap, "_broken_models", return_value=set()):
            fm = self.build({MODEL: text})
        self.assertEqual(self.edges(fm)[("A-001", "H-001")], ("가",))
        self.assertEqual(fm.edges[0], Edge(EXTERNAL, "A-001", ("앱 아이콘으로 실행", "푸시 알림이나 딥링크로 실행")))

    def test_entries_from_screens(self):
        text = read(MODEL).replace("    from: [external]\n  - when: 푸시", "    from: [external, A-002, back]\n  - when: 푸시", 1)
        fm = self.build({MODEL: text})
        self.assertEqual(fm.entries, {"A-001": frozenset({"A-002"})})
        self.assertTrue(fm.nodes[0].start)

    def test_build_auto_keeps_current_targets_only(self):
        with mock.patch.object(flowmap, "auto_targets", return_value=("A-001", "A-002", "H-001")):
            fm = self.build()
        self.assertEqual((fm.auto, fm.unknown), ({"A-001": ("A-001",)}, ()))
        with mock.patch.object(flowmap, "auto_targets", return_value=("A-002",)):
            self.assertEqual(self.build().auto, {"A-001": ()})

    def test_registry_none(self):
        self.assertIsNone(self.build({REG: None}))


CONFIG = "screen-spec.config.yaml"
NAMES = {"A-001": "스플래시", "A-002": "로그인", "A-003": "설정", "H-001": "홈", "B-001": "다른앱"}
ORPHAN = ("{0}{1} 들어오는 화면이 없다. 다른 화면의 next나 이 화면의 entry.from에 출발 화면을 적거나, "
          "앱 밖 진입이면 entry.from에 external을 적는다")


def screen_files(sid, frm, nxt, app="sample", ver="v0.0.1"):
    """현행 화면 하나(원본 문서·모델·sources 페이지)를 만드는 edits. frm·nxt는 ID 목록."""
    name = NAMES[sid]
    stem = f"{sid}-{name}-기획-{ver}"
    swap = lambda t: (t.replace("A-001", sid).replace("스플래시", name).replace("v0.0.1", ver)
                      .replace("raw/sample/", f"raw/{app}/").replace("app: sample", f"app: {app}"))
    head, rest = swap(read(MODEL)).split("entry:\n", 1)
    tail = rest[rest.index("elements:\n"):]
    body = f"entry:\n  - when: 진입\n    from: [{', '.join(frm)}]\n" if frm else "entry: []\n"
    body += f"next:\n  - when: 이동\n    to: [{', '.join(nxt)}]\n" if nxt else "next: []\n"
    folder = f"raw/{app}/{sid}_{name}/"
    return {folder + stem + ".md": swap(read(DOC)), folder + stem + ".screen.yaml": head + body + tail,
            f"wiki/sources/{stem}.md": swap(read(PAGE))}


def reg(*ids, other=(), retired=()):
    return "".join(f"{sid}: {{name: {NAMES[sid]}, app: {'other' if sid in other else 'sample'}"
                   f"{', retired: true' if sid in retired else ''}}}\n" for sid in ids)


class AlertCase(FlowmapCase):
    def screens(self, specs, ids=None, extra=None, **kw):
        """specs: (ID, entry.from, next.to[, 앱]) 목록. 예시 화면은 지우고 다시 만든다."""
        edits = {MODEL: None, DOC: None, PAGE: None, "wiki/concepts/A-001-스플래시.md": None}
        for spec in specs:
            edits.update(screen_files(*spec))
        edits[REG] = reg(*(ids or [spec[0] for spec in specs]), **kw)
        edits.update(extra or {})
        return self.build(edits)

    def tuples(self, fm):
        return [(a.rule, a.path, a.text, a.message) for a in fm.alerts]

    def rel(self, sid, app="sample", ver="v0.0.1"):
        return f"raw/{app}/{sid}_{NAMES[sid]}/{sid}-{NAMES[sid]}-기획-{ver}.screen.yaml"

    def test_alert_orphan(self):
        fm = self.screens([("A-001", ["external"], ["A-002"]), ("A-002", ["A-001"], []), ("H-001", [], [])])
        self.assertEqual(self.tuples(fm), [("SM-01", self.rel("H-001"), "고아", ORPHAN.format("H-001", "로"))])

    def test_alert_orphan_external_start_excluded(self):
        fm = self.screens([("A-001", ["external"], []), ("H-001", ["external"], [])])
        self.assertEqual(self.tuples(fm), [])

    def test_alert_orphan_entry_only_counts_as_inbound(self):
        fm = self.screens([("A-001", ["external"], []), ("A-002", ["A-001"], [])])
        self.assertEqual(self.tuples(fm), [("SM-02", self.rel("A-001"), "A-001 → A-002: 다음 화면에 없음",
                                            "A-002의 진입에 A-001이 있지만 A-001의 다음 화면에 A-002가 없다")])

    def test_alert_self_entry_only_is_orphan(self):
        fm = self.screens([("A-001", ["external"], []), ("H-001", ["H-001"], ["H-001"])])
        self.assertEqual(self.tuples(fm), [("SM-01", self.rel("H-001"), "고아", ORPHAN.format("H-001", "로"))])

    def test_alert_mismatch_both_directions(self):
        fm = self.screens([("A-001", ["external"], ["A-002"]), ("A-002", ["H-001"], []), ("H-001", ["external"], [])])
        self.assertEqual(self.tuples(fm), [
            ("SM-02", self.rel("A-002"), "A-001 → A-002: 진입에 없음",
             "A-001의 다음 화면에 A-002가 있지만 A-002의 진입에 A-001이 없다"),
            ("SM-02", self.rel("H-001"), "H-001 → A-002: 다음 화면에 없음",
             "A-002의 진입에 H-001이 있지만 H-001의 다음 화면에 A-002가 없다")])

    def test_alert_mismatch_skipped_when_pending(self):
        stale = {"wiki/sources/A-002-로그인-기획-v0.0.1.md": read(PAGE).replace("A-001", "A-002")
                 .replace("스플래시", "로그인").replace("status: current", "status: partial")}
        fm = self.screens([("A-001", ["external"], ["A-002"]), ("A-002", [], [])], extra=stale)
        self.assertEqual([n.status for n in fm.nodes], [CURRENT, PENDING])
        self.assertEqual(self.tuples(fm), [])

    def test_alert_cross_app_same_rules(self):
        extra = {CONFIG: read(CONFIG).replace("build:", "  other:\n    id_prefixes: [B]\nbuild:")}
        fm = self.screens([("A-001", ["external"], ["B-001"]), ("B-001", [], [], "other")],
                          other=("B-001",), extra=extra)
        self.assertEqual(self.tuples(fm), [
            ("SM-02", self.rel("B-001", "other"), "A-001 → B-001: 진입에 없음",
             "A-001의 다음 화면에 B-001이 있지만 B-001의 진입에 A-001이 없다")])

    def test_alert_ss20_variants(self):
        fm = self.screens([("A-001", ["external"], ["A-002", "A-002", "H-001"]), ("A-002", ["A-001", "H-001"], [])],
                          ids=["A-001", "A-002", "H-001"], retired=("A-002",))
        rel = self.rel("A-001")
        self.assertEqual(self.tuples(fm), [("SS-20", rel, "A-002: 빠진 화면을 가리킴", "A-002는 등록부에서 retired: true인 화면이다"),
                                           ("SS-20", rel, "H-001: 기획 없음", "H-001은 등록만 되고 raw/에 아직 없다")])

    def test_alert_particles_follow_final_sound(self):
        # 받침 있는 ID(A-003: 삼)는 으로·이·은, ㄹ 받침(A-001: 일)은 로·이, 받침 없는 ID(A-002: 이)는 로·가
        fm = self.screens([("A-001", ["external"], ["A-002"]), ("A-002", [], []), ("A-003", [], [])])
        self.assertEqual(self.tuples(fm), [
            ("SM-02", self.rel("A-002"), "A-001 → A-002: 진입에 없음",
             "A-001의 다음 화면에 A-002가 있지만 A-002의 진입에 A-001이 없다"),
            ("SM-01", self.rel("A-003"), "고아", ORPHAN.format("A-003", "으로"))])
        fm = self.screens([("A-001", ["external"], ["A-003", "H-001"]), ("A-003", ["A-001"], [])],
                          ids=["A-001", "A-003", "H-001"], retired=("A-003",))
        self.assertEqual([a.message for a in fm.alerts if a.rule == "SS-20"],
                         ["A-003은 등록부에서 retired: true인 화면이다", "H-001은 등록만 되고 raw/에 아직 없다"])

    def test_alert_ss20_same_as_lint(self):
        """지도의 SS-20 알림은 현행 모델에 대한 lint SS-20과 같은 판정·메시지다(ss_model 한 곳에서 판정)."""
        from screen_spec.lint import ss_model
        edits = {MODEL: None, DOC: None, PAGE: None, "wiki/concepts/A-001-스플래시.md": None,
                 REG: reg("A-001", "A-002", "A-003", "H-001", retired=("A-002",))}
        for spec in (("A-001", ["external", "A-003"], ["A-002", "A-002", "H-001", "A-003"]), ("A-003", ["A-001"], ["A-001"])):
            edits.update(screen_files(*spec))
        for case in (None, edits):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            root, _ = lintcase.make_repo(tmp.name, case)
            ctx = core.build_context(root, None)
            fm = flowmap.build(ctx)
            rels = {n.model_rel for n in fm.nodes if n.status == CURRENT}
            lint = sorted((i.path, i.message) for i in ss_model.check(ctx) if i.rule == "SS-20" and i.path in rels)
            self.assertTrue(lint)
            self.assertEqual(sorted((a.path, a.message) for a in fm.alerts if a.rule == "SS-20"), lint)

    def test_alert_ss20_current_only(self):
        # v0.0.1은 지난 판본이라 그 모델의 기획 없는 대상(A-002, H-001)은 알림에 없고, 현행 v0.0.2의 H-001만 있다
        old = read(PAGE).replace("status: current", "status: superseded")
        extra = {PAGE: old, **screen_files("A-001", ["external"], ["H-001"], ver="v0.0.2")}
        fm = self.build({**extra, REG: reg("A-001", "H-001")})
        self.assertEqual(self.tuples(fm), [("SS-20", self.rel("A-001", ver="v0.0.2"), "H-001: 기획 없음",
                                            "H-001은 등록만 되고 raw/에 아직 없다")])

    def test_alert_cycle_message(self):
        auto = {"A-001": ("A-002",), "A-002": ("A-001",), "H-001": ()}
        with mock.patch.object(flowmap, "auto_targets", side_effect=lambda m: auto[m["screen"]["id"]]):
            fm = self.screens([("A-001", ["external", "A-002"], ["A-002"]), ("A-002", ["A-001"], ["A-001"]),
                               ("H-001", ["external"], [])])
        self.assertEqual(self.tuples(fm), [("SM-03", self.rel("A-001"), "A-001 → A-002 → A-001",
            "사용자 행동 없이 자동 이동만으로 도는 순환이다: A-001 → A-002 → A-001. "
            "상태 전이에 사용자 행동(by)을 두거나 next 조건을 나눈다")])
        self.assertEqual(fm.alerts[0].screen_id, "A-001")
        self.assertEqual(flowmap.to_issue(fm.alerts[0]).level, "경고")


def model(states, nxt=("A-002", "H-001"), version="0.2"):
    return {"schema_version": version,
            "next": [{"when": "w", "to": list(nxt)}],
            "states": states}


def st(sid, kind, *trs):
    d = {"id": sid, "kind": kind}
    if trs is not None and trs != (None,):
        d["transitions"] = [{"when": "w", **tr} for tr in trs]
    return d


class AutoTargetsCase(unittest.TestCase):
    def test_auto_next_expands_all_next(self):
        m = model([st("default", "default", {"to": "next"})])
        self.assertEqual(flowmap.auto_targets(m), ("A-002", "H-001"))

    def test_auto_direct_screen(self):
        m = model([st("default", "default", {"to": "loading"}, {"to": "H-001"}),
                   st("loading", "loading", {"to": "A-002"}, {"to": "default"})], nxt=("B-001",))
        self.assertEqual(flowmap.auto_targets(m), ("A-002", "H-001"))

    def test_auto_skips_user_action(self):
        m = model([st("default", "default", {"to": "retry"}),
                   st("retry", "error-recoverable", {"to": "next", "by": "btn"}, {"to": "H-001", "by": "btn"})])
        self.assertEqual(flowmap.auto_targets(m), ())

    def test_auto_back_external_ignored(self):
        m = model([st("default", "default", {"to": "back"}, {"to": "external"}, {"to": "A-002"})],
                  nxt=("back", "H-001"))
        self.assertEqual(flowmap.auto_targets(m), ("A-002",))

    def test_auto_unknown_reasons(self):
        ok = [st("default", "default", {"to": "next"})]
        self.assertEqual(flowmap.auto_targets(model(ok, version="0.1")), "화면 모델 0.1")
        self.assertEqual(flowmap.auto_targets(model(ok, version="0.3")), "화면 모델 0.3")
        self.assertEqual(flowmap.auto_targets(model([st("default", "default", None)])), "상태 전이가 없음")
        self.assertEqual(flowmap.auto_targets(model([st("x", "loading", {"to": "next"})])),
                         "kind: default 상태가 없음")


class CyclesCase(unittest.TestCase):
    def graph(self, *pairs):
        g = {}
        for a, b in pairs:
            g[a] = (*g.get(a, ()), b)
        return g

    def test_cycle_shortest_lexicographic(self):
        g = self.graph(("A", "B"), ("B", "C"), ("C", "B"), ("C", "D"), ("D", "A"), ("A", "D"))
        self.assertEqual(flowmap.cycles(g), [("A", "D", "A")])

    def test_cycle_self_loop(self):
        self.assertEqual(flowmap.cycles({"A": ("A",)}), [("A", "A")])

    def test_cycle_reviewer_case(self):
        g = self.graph(("A", "B"), ("B", "C"), ("C", "B"), ("C", "D"), ("D", "A"))
        self.assertEqual(flowmap.cycles(g), [("A", "B", "C", "D", "A")])

    def test_user_cycle_not_reported(self):
        login = model([st("default", "default", {"to": "H-001", "by": "go"})], nxt=("H-001",))
        home = model([st("default", "default", {"to": "A-002", "by": "go"})], nxt=("A-002",))
        auto = {"A-002": flowmap.auto_targets(login), "H-001": flowmap.auto_targets(home)}
        self.assertEqual(flowmap.cycles(auto), [])

    def test_cycles_independent_and_sorted(self):
        g = {"Z": ("Y",), "Y": ("Z",), "B": ("C",), "C": ("B",), "D": ("B",)}
        self.assertEqual(flowmap.cycles(g), [("B", "C", "B"), ("Y", "Z", "Y")])


if __name__ == "__main__":
    unittest.main()
