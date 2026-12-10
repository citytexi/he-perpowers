"""SS-24: 개정 이력 새 버전 행의 모든 항목에 바뀐 ID가 있다.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ss24.py'
"""
import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import DOC2, FIXTURE02, STEM02, bump, only, with_v010  # noqa: E402

DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
OLD = "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음"
FULL = ("`+brand-area, +feedback-area` 묶음<br>"
        "`~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next` 속성")
BAD = "`+brand-area, +feedback-area` 묶음<br>문구 다듬음"


def _coverage_rows():
    from screen_spec.lint import ss_history
    return ss_history._coverage(("v0.0.1", "2026-11-01", "첫 승인본<br>메모", "`최초`"))


class Ss24Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_lint(self, content=None, edits=None, git=True):
        edits = dict(edits or {})
        if content is not None:
            assert DOC_TEXT.count(OLD) == 1
            edits[DOC2] = DOC_TEXT.replace(OLD, content)
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010(edits), git=git)
        _, got = lintcase.lint(root, sha if git else None)
        _, text = lintcase._lint_in_process(root, sha if git else None)
        msgs = sorted(l.split("\t")[3] for l in text.splitlines() if l.startswith("SS-24\t"))
        return got, msgs

    def test_full_coverage_passes(self):
        got, msgs = self.run_lint(FULL)
        self.assertEqual(only(got, "SS-24"), Counter())
        self.assertEqual(msgs, [])

    def test_item_without_id(self):
        got, msgs = self.run_lint(FULL + "<br>문구 다듬음")
        self.assertEqual(only(got, "SS-24"), Counter({("SS-24", "오류", DOC2): 1}))
        self.assertEqual(msgs, ["개정 이력 v0.1.0 행 항목 3에 바뀐 ID가 없다"])
        self.assertEqual(only(got, "SS-25"), Counter())

    def test_unsigned_tick_item(self):
        got, msgs = self.run_lint(FULL + "<br>`logo` 정리")
        self.assertEqual(only(got, "SS-24"), Counter({("SS-24", "오류", DOC2): 1}))
        self.assertEqual(msgs, ["개정 이력 v0.1.0 행 항목 3에 바뀐 ID가 없다"])

    def test_no_br_row_passes(self):
        got, _ = self.run_lint()
        self.assertEqual(only(got, "SS-24"), Counter())

    def test_none_row_skipped(self):
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 문구 다듬음<br>오타 고침 | `없음` |", base=with_v010())
        got, _ = self.run_lint(edits=edits)
        self.assertEqual(only(got, "SS-24", "SS-25"), Counter())

    def test_committed_version_skipped(self):
        bad = DOC_TEXT.replace(OLD, BAD)
        root, _ = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010({DOC2: bad}))
        root, base = lintcase.make_repo(root, {"memo.txt": "unrelated"})
        _, got = lintcase.lint(root, base)
        self.assertEqual(only(got, "SS-24", "SS-25"), Counter())

    def test_no_git_only_largest(self):
        bad = DOC_TEXT.replace(OLD, BAD)
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 문구 다듬음 | `없음` |", base=with_v010({DOC2: bad}))
        root, _ = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits, git=False)
        _, got = lintcase.lint(root, None)
        self.assertEqual(only(got, "SS-24"), Counter())
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits, git=True)
        _, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, "SS-24"), Counter({("SS-24", "오류", DOC2): 1}))

    def test_git_unknown_base_not_checked(self):
        bad = DOC_TEXT.replace(OLD, BAD)
        root, _ = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010({DOC2: bad}))
        _, got = lintcase.lint(root, "origin/nope")
        self.assertEqual(only(got, "SS-24"), Counter())
        self.assertEqual(only(got, "SS-25"), Counter())

    def test_first_row_with_br_not_checked(self):
        rows = list(_coverage_rows())
        self.assertEqual(rows, [])

    def test_storage_rules_lists_rules(self):
        path = Path(__file__).resolve().parents[2] / "plugins/screen-spec/docs/storage-rules.md"
        text = path.read_text(encoding="utf-8")
        for rule in ("SS-24", "SS-25"):
            self.assertTrue(re.search(rf"(?m)^\| {rule} \|", text), rule)


if __name__ == "__main__":
    unittest.main()
