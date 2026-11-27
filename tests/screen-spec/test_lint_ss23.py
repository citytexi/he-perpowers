"""SS-23: 개정 이력 마지막 행의 항목 ID가 바뀐 ID 칸에 있다.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ss23.py'
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, DOC2, FIXTURE02, STEM02, only, with_v010  # noqa: E402

DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
OLD = "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음"


class Ss23Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_lint(self, content=None, edits=None):
        edits = dict(edits or {})
        if content is not None:
            assert DOC_TEXT.count(OLD) == 1
            edits[DOC2] = DOC_TEXT.replace(OLD, content)
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010(edits))
        _, got = lintcase.lint(root, sha)
        _, text = lintcase._lint_in_process(root, sha)
        msgs = sorted(l.split("\t")[3] for l in text.splitlines() if l.startswith("SS-23\t"))
        return got, msgs

    def test_item_id_in_changed_passes(self):
        got, msgs = self.run_lint("`+brand-area` 묶음<br>`~logo` 속성")
        self.assertEqual(only(got, "SS-23"), Counter())
        self.assertEqual(msgs, [])

    def test_item_id_not_in_changed(self):
        got, msgs = self.run_lint("`+brand-area` 묶음<br>`~header` 추가")
        self.assertEqual(only(got, "SS-23"), Counter({("SS-23", "오류", DOC2): 1}))
        self.assertEqual(msgs, ["개정 이력 v0.1.0 행 항목 2의 ~header가 바뀐 ID에 없다"])

    def test_sign_must_match(self):
        got, _ = self.run_lint("`+brand-area` 묶음<br>`-logo` 뺌")
        self.assertEqual(only(got, "SS-23"), Counter({("SS-23", "오류", DOC2): 1}))

    def test_no_br_row_passes(self):
        got, _ = self.run_lint()
        self.assertEqual(only(got, "SS-23"), Counter())

    def test_example_unchanged(self):
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)))
        _, got = lintcase.lint(root, sha)
        self.assertEqual(got, BASE_OUT)


if __name__ == "__main__":
    unittest.main()
