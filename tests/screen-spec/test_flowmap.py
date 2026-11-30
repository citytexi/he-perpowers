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
        self.assertEqual((fm.auto, fm.unknown, fm.alerts, fm.retired), ({}, (), (), ()))

    def pending(self, edits):
        n = self.build(edits).nodes[0]
        self.assertEqual((n.screen_id, n.status), ("A-001", PENDING))
        self.assertEqual((n.model_rel, n.doc_stem, n.start), (None, None, False))
        return n.reason

    def test_pending_reasons(self):
        self.assertEqual(self.pending({PAGE: None}), "정리 전(sources 페이지 없음)")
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

    def test_entries_from_screens(self):
        text = read(MODEL).replace("    from: [external]\n  - when: 푸시", "    from: [external, A-002, back]\n  - when: 푸시", 1)
        fm = self.build({MODEL: text})
        self.assertEqual(fm.entries, {"A-001": frozenset({"A-002"})})
        self.assertTrue(fm.nodes[0].start)

    def test_registry_none(self):
        self.assertIsNone(self.build({REG: None}))


if __name__ == "__main__":
    unittest.main()
