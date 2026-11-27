"""model.compare.same 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import sys
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from screen_spec import yamlio  # noqa: E402
from screen_spec.model.compare import same  # noqa: E402


def chain(depth, leaf="x: 1"):
    """별칭으로 단계마다 두 배로 겹친 YAML. 펼치면 노드가 2^depth개다."""
    lines = [f"a0: &a0 {{{leaf}}}"]
    lines += [f"a{i}: &a{i} [*a{i-1}, *a{i-1}]" for i in range(1, depth + 1)]
    return yamlio.load_text_strict("\n".join(lines) + "\n")


class SameTest(unittest.TestCase):
    def test_matches_equality(self):
        cases = [1, 1.0, True, "a", None, [], {}, [1, 2], [2, 1], {"a": 1}, {"a": 1, "b": [1, {"c": 2}]},
                 {"a": 2}, {"b": 1}, [1, [2, 3]], [1, [2, 4]], [[1]], [{"a": 1}], {"a": [1]}, {"a": {"a": 1}}]
        for a in cases:
            for b in cases:
                with self.subTest(a=a, b=b):
                    self.assertEqual(same(a, b), a == b)

    def test_deep_aliases_in_two_files(self):
        a, b = chain(40), chain(40)
        start = time.monotonic()
        self.assertTrue(same(a, b))
        self.assertFalse(same(a, chain(40, "x: 2")))
        self.assertLess(time.monotonic() - start, 1.0)

    def test_self_reference(self):
        a = yamlio.load_text_strict("a: &a [1, *a]\n")
        b = yamlio.load_text_strict("a: &a [1, *a]\n")
        c = yamlio.load_text_strict("a: &a [2, *a]\n")
        self.assertTrue(same(a, b))
        self.assertFalse(same(a, c))


    def test_scalar_nan(self):
        nan = float("nan")
        self.assertFalse(same(nan, nan))
        self.assertTrue(same([nan], [nan]))   # `==`도 목록 안의 같은 객체는 같다고 본다
        self.assertFalse(same([nan], [float("nan")]))

    def test_cycle_result_independent_of_call_order(self):
        def pair(y):
            a, c = {"y": y}, {}
            a["x"], c["z"] = c, a
            return a, c
        a1, c1 = pair(1)
        a2, c2 = pair(2)
        self.assertFalse(same(a1, a2))
        self.assertFalse(same(c1, c2))
        self.assertFalse(same(c1, c2))
        b1, d1 = pair(1)
        self.assertTrue(same(a1, b1))
        self.assertTrue(same(c1, d1))

if __name__ == "__main__":
    unittest.main()
