"""뷰어 compare 패널 데이터와 직전 버전 연결 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py' -v
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import EXAMPLE, V001, with_v010  # noqa: E402
from screen_spec import render  # noqa: E402
from screen_spec.lint.core import build_context  # noqa: E402
from screen_spec.model import diff  # noqa: E402
from screen_spec.render import data, source  # noqa: E402


def collect(edits, screen_ids=None):
    with tempfile.TemporaryDirectory() as tmp:
        root, _ = lintcase.make_repo(tmp, edits)
        return source.collect(build_context(root, None), screen_ids)


def html_of(inp):
    return render.BACKENDS[render.DEFAULT_FORMAT].screen(inp)


class CompareTest(unittest.TestCase):
    def test_first_version_disabled(self):
        first = collect(with_v010()).inputs[0]
        self.assertEqual(data.panel_data(first)["compare"], {"available": False, "reason": "첫 버전이다"})

    def test_second_version_has_diff(self):
        first, second = collect(with_v010()).inputs
        self.assertIs(second.parent, first)
        got = data.panel_data(second)["compare"]
        want = diff.compare(first.model, second.model, second.doc.history,
                            from_version="v0.0.1", to_version="v0.1.0", screen_id="A-001")
        self.assertTrue(got["available"])
        self.assertEqual(got["diff"], want)
        self.assertEqual(got["before"]["version"], "v0.0.1")

    def test_before_has_only_listed_keys(self):
        got = data.panel_data(collect(with_v010()).inputs[1])["compare"]
        self.assertEqual(set(got["before"]), {"version", "default_state", "states", "layers", "visibility"})

    def test_parent_failed_disables_compare(self):
        text = (EXAMPLE / V001).read_text(encoding="utf-8")
        self.assertEqual(text.count('schema_version: "0.1"'), 1)
        col = collect(with_v010({V001: text.replace('schema_version: "0.1"', 'schema_version: "9.9"')}))
        self.assertEqual(len(col.inputs), 1)
        second = col.inputs[0]
        self.assertTrue(second.parent_failed)
        self.assertIsNone(second.parent)
        self.assertIn('data-mode="compare" disabled title="직전 버전 v0.0.1 모델에 검증 오류가 있다"', html_of(second))

    def test_mode_tabs_from_panels(self):
        html = html_of(collect(with_v010()).inputs[1])
        self.assertEqual(re.findall(r'data-mode="(\w+)"', html), ["inspect", "compare"])
        self.assertNotIn('data-mode="compare" disabled>비교', html)

    def test_screen_filter_still_links_parent(self):
        second = collect(with_v010(), {"A-001"}).inputs[1]
        self.assertTrue(data.panel_data(second)["compare"]["available"])


if __name__ == "__main__":
    unittest.main()
