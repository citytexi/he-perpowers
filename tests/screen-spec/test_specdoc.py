"""specdoc 해석 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k specdoc"""
import datetime
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from screen_spec.lint import specdoc  # noqa: E402


class SpecDocTest(unittest.TestCase):
    def test_escaped_pipe(self):
        self.assertEqual(specdoc.first_table("| a \\| b | c |\n"), (["a | b", "c"], []))

    def test_header_only(self):
        self.assertEqual(specdoc.first_table("| x | y |\n| --- | --- |\n"), (["x", "y"], []))

    def test_rows_and_first_table_only(self):
        body = "글\n\n| x | y |\n|---|:-:|\n| 1 | 2 |\n\n| z |\n| 9 |\n"
        self.assertEqual(specdoc.first_table(body), (["x", "y"], [["1", "2"]]))

    def test_no_table(self):
        self.assertIsNone(specdoc.first_table("없음\n"))

    def test_date_object(self):
        doc = specdoc.parse("---\ndate: 2026-11-25\n---\n\n## 상태\n\n본문\n")
        self.assertIsNone(doc.fm_error)
        self.assertEqual(doc.frontmatter["date"], datetime.date(2026, 11, 25))
        self.assertEqual(doc.sections, [("상태", "\n본문")])
        self.assertEqual(doc.section("상태"), "\n본문")
        self.assertIsNone(doc.section("없는 것"))

    def test_front_errors(self):
        self.assertIsNotNone(specdoc.parse("본문\n").fm_error)
        self.assertIsNotNone(specdoc.parse("---\na: [\n---\n").fm_error)
        self.assertIsNotNone(specdoc.parse("---\n- a\n---\n").fm_error)
        self.assertIsNotNone(specdoc.parse("---\na: 1\n").fm_error)

    def test_heading_in_fence_ignored(self):
        doc = specdoc.parse("---\na: 1\n---\n앞\n## 가\n```\n## 나\n```\n## 다\n")
        self.assertEqual([t for t, _ in doc.sections], ["가", "다"])


if __name__ == "__main__":
    unittest.main()
