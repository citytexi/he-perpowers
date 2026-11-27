"""개정 이력 항목 나누기와 미확정 사항 목록 (specdoc.history_items, open_items).

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_specdoc_history.py'
"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from lintcase import FIXTURE02, STEM02  # noqa: E402
from screen_spec.lint import specdoc  # noqa: E402
from screen_spec.lint.specdoc import HistoryItem  # noqa: E402

FIXTURE_DOC2_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")


class HistoryItemsTest(unittest.TestCase):
    def test_split_br_and_ids(self):
        items = specdoc.history_items("`+brand-area` 추가<br>`~logo, ~status-message` 속성<BR />문구만",
                                      "`+brand-area, ~logo, ~status-message`")
        self.assertEqual(items, [HistoryItem("`+brand-area` 추가", ("+brand-area",)),
                                 HistoryItem("`~logo, ~status-message` 속성", ("~logo", "~status-message")),
                                 HistoryItem("문구만", ())])

    def test_no_br_takes_changed_ids(self):
        self.assertEqual(specdoc.history_items("첫 승인본", "`최초`"), [HistoryItem("첫 승인본", ())])
        self.assertEqual(specdoc.history_items("묶음", "`+a, ~b`"), [HistoryItem("묶음", ("+a", "~b"))])

    def test_unsigned_ticks_are_not_ids(self):
        self.assertEqual(specdoc.history_items("`logo` 길이<br>x", "`~logo`")[0].ids, ())

    def test_ids_deduplicated_in_order(self):
        items = specdoc.history_items("`+a` 와 `+a, ~b`<br>끝", "`+a, ~b`")
        self.assertEqual(items[0].ids, ("+a", "~b"))

    def test_open_items(self):
        doc = specdoc.parse(FIXTURE_DOC2_TEXT)
        self.assertEqual(len(specdoc.open_items(doc)), 5)
        self.assertEqual(specdoc.open_items(specdoc.parse("---\na: 1\n---\n## 미확정 사항\n\n없음\n")), [])
        self.assertIsNone(specdoc.open_items(specdoc.parse("---\na: 1\n---\n## 상태\n\nx\n")))

    def test_open_items_continuation(self):
        doc = specdoc.parse("## 미확정 사항\n\n- 첫째\n  이어짐\n* 둘째\n")
        self.assertEqual(specdoc.open_items(doc), ["첫째\n이어짐", "둘째"])


if __name__ == "__main__":
    unittest.main()
