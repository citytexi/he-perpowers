"""SS-00 설정 키 lint.custom_element_max_percent 검사와 디자인 준비 검사.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ds.py'
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, CFG, only  # noqa: E402

BASE_REF = "  base_ref: origin/develop\n"


class LintDsConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, value=None):
        edits = {}
        if value is not None:
            rel, text = lintcase.replace(
                CFG, BASE_REF, BASE_REF + f"  custom_element_max_percent: {value}\n")
            edits[rel] = text
        return lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits)

    def lint_with_pct(self, value):
        root, sha = self.repo(value)
        return lintcase.lint(root, sha)

    def text_for(self, value):
        root, sha = self.repo(value)
        return lintcase._lint_in_process(root, sha)[1]

    def test_config_key_valid(self):
        for v in ("1", "20", "100"):
            code, got = self.lint_with_pct(v)
            self.assertEqual((code, only(got, "SS-00")), (0, Counter()), v)

    def test_config_key_invalid(self):
        for v in ("0", "101", '"20"', "true", "20.5"):
            code, got = self.lint_with_pct(v)
            self.assertEqual((code, only(got, "SS-00")),
                             (1, Counter({("SS-00", "오류", CFG): 1})), v)
        self.assertIn("lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 0)",
                      self.text_for("0"))

    def test_config_key_absent_is_default(self):
        root, sha = self.repo()
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))


if __name__ == "__main__":
    unittest.main()
