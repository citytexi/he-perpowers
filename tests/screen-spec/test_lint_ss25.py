"""SS-25: 개정 이력 새 버전 행의 바뀐 ID 칸 토큰이 어느 항목에든 있다.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ss25.py'
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, DOC2, FIXTURE02, STEM02, bump, only, with_v010  # noqa: E402

DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
OLD = "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음"
FULL = ("`+brand-area, +feedback-area` 묶음<br>"
        "`~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next` 속성")
BAD = "`+brand-area, +feedback-area` 묶음<br>문구 다듬음"


class Ss25Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_lint(self, content=None):
        edits = {}
        if content is not None:
            assert DOC_TEXT.count(OLD) == 1
            edits[DOC2] = DOC_TEXT.replace(OLD, content)
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010(edits))
        _, got = lintcase.lint(root, sha)
        _, text = lintcase._lint_in_process(root, sha)
        msgs = sorted(l.split("\t")[3] for l in text.splitlines() if l.startswith("SS-25\t"))
        return got, msgs

    def test_full_coverage_passes(self):
        got, msgs = self.run_lint(FULL)
        self.assertEqual(only(got, "SS-25"), Counter())
        self.assertEqual(msgs, [])

    def test_unmentioned_ids(self):
        got, msgs = self.run_lint("`+brand-area` 묶음<br>`~logo` 속성")
        self.assertEqual(only(got, "SS-25"), Counter({("SS-25", "오류", DOC2): 8}))
        self.assertIn("개정 이력 v0.1.0 행의 ~next가 어느 항목에도 없다", msgs)

    def test_sign_must_match(self):
        got, msgs = self.run_lint(FULL.replace("~logo", "-logo"))
        self.assertEqual(len([m for m in msgs if "~logo" in m]), 1)

    def test_no_br_row_passes(self):
        got, _ = self.run_lint()
        self.assertEqual(only(got, "SS-25"), Counter())

    def test_example_unchanged(self):
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)))
        _, got = lintcase.lint(root, sha)
        self.assertEqual(got, BASE_OUT)


if __name__ == "__main__":
    unittest.main()
