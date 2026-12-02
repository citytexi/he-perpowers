"""버전 단위·바뀐 ID 계산(model/changes) 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model_changes"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402,F401  (screen_spec 경로를 sys.path에 넣는다)
from lintcase import EXAMPLE, FIXTURE02, MODEL_DIR, STEM02  # noqa: E402
from screen_spec import yamlio  # noqa: E402
from screen_spec.model import changes, diff  # noqa: E402
from screen_spec.model.normal import normalize  # noqa: E402

V010_TEXT = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
V001_TEXT = (EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")


def load(text):
    return yamlio.load_text_strict(text)


def edit(old, new):
    """v0.1.0 원문에서 old를 new로 바꾼 모델. old는 원문에 한 번만 나와야 한다."""
    assert V010_TEXT.count(old) == 1, old
    return load(V010_TEXT.replace(old, new))


class ChangesTest(unittest.TestCase):
    def setUp(self):
        self.v001 = load(V001_TEXT)
        self.v010 = load(V010_TEXT)

    def test_example_pair_matches_fixture_row(self):
        # 예시 v0.0.1(0.1) -> fixture v0.1.0(0.2). fixture 개정 이력 마지막 행과 같아야 한다
        self.assertEqual(changes.unit(self.v010, self.v001), changes.MINOR)
        self.assertEqual(changes.changed_ids(self.v010, self.v001), [
            "+brand-area", "+feedback-area", "~check-failed", "~default", "~loading",
            "~logo", "~next", "~offline", "~retry-button", "~status-message"])

    def test_flow_keys_and_sets(self):
        n, pn = normalize(self.v010), normalize(self.v001)
        self.assertEqual(changes.flow_keys(n, n), set())
        added, removed, changed, in_cur, in_old = changes.sets(
            {"elements": n.elements, "states": n.states}, {"elements": pn.elements, "states": pn.states})
        self.assertEqual(added, in_cur - in_old)
        self.assertEqual(removed, in_old - in_cur)

    def test_flow_keys_catches_next(self):
        # 예시 v0.0.1 -> fixture v0.1.0은 흐름 중 next만 바뀌었다(개정 이력 행의 ~next)
        self.assertEqual(changes.flow_keys(normalize(self.v010), normalize(self.v001)), {"next"})

    def test_compute_normalizes_once(self):
        with mock.patch.object(changes, "normalize", wraps=changes.normalize) as spy:
            changes.compute(self.v010, self.v001, (0, 0, 1))
        self.assertEqual(spy.call_count, 2)   # 모델 하나에 한 번

    def test_next_version(self):
        nv = changes.next_version
        self.assertEqual(nv((1, 2, 3), changes.MAJOR), (2, 0, 0))
        self.assertEqual(nv((1, 2, 3), changes.MINOR), (1, 3, 0))
        self.assertEqual(nv((1, 2, 3), changes.PATCH), (1, 2, 4))
        self.assertEqual(nv(None, changes.MAJOR), (0, 0, 1))
        self.assertEqual(nv(None, changes.PATCH), (0, 0, 1))

    def test_same_model_is_patch(self):
        self.assertEqual(changes.compute(self.v010, self.v010, (0, 1, 0)), ((0, 1, 1), "없음"))

    def test_first_version(self):
        self.assertEqual(changes.compute(self.v010, None, None), ((0, 0, 1), "최초"))

    def test_flow_target_change_is_major(self):
        changed = edit("    to: [H-001]\n", "    to: [A-002]\n")
        self.assertEqual(changes.compute(changed, self.v010, (0, 1, 0)), ((1, 0, 0), "~next"))

    def test_transition_only_is_minor(self):
        changed = edit("    to: [H-001]\n    transition: replace\n", "    to: [H-001]\n    transition: push\n")
        self.assertEqual(changes.compute(changed, self.v010, (0, 1, 0)), ((0, 2, 0), "~next"))

    def test_order_swap_listed(self):
        # feedback-area 안 status-message와 retry-button 순서를 바꾼다
        text = V010_TEXT
        a = text.index("      - id: status-message")
        b = text.index("      - id: retry-button")
        c = text.index("states:\n")
        swapped = load(text[:a] + text[b:c] + text[a:b] + text[c:])
        version, ids = changes.compute(swapped, self.v010, (0, 1, 0))
        self.assertEqual(version, (0, 2, 0))
        res = diff.compare(self.v010, swapped, None, from_version="v0.1.0", to_version="v0.2.0", screen_id="A-001")
        moved = {"~" + e["id"] for e in res["elements"] if e["order"]}
        self.assertTrue(moved)
        self.assertLessEqual(moved, set(ids.split(", ")))

    def test_removed_sorted_last(self):
        # retry-button 삭제. 상태의 by·요소 참조도 함께 정리한다
        text = V010_TEXT
        a = text.index("      - id: retry-button")
        c = text.index("states:\n")
        text = text[:a] + text[c:]
        text = text.replace("        by: retry-button\n", "")
        removed = load(text)
        ids = changes.changed_ids(removed, self.v010)
        self.assertEqual(ids[-1], "-retry-button")
        self.assertEqual([i for i in ids if i.startswith("-")], ["-retry-button"])


if __name__ == "__main__":
    unittest.main()
