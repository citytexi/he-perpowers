"""SS-21과 예시 전체 lint, CLI 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k example"""
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT  # noqa: E402

D = "drafts/sample/A-001_스플래시/"
RAW_NAME = "A-001-스플래시-기획-v0.0.1.md"


def run(edits):
    with tempfile.TemporaryDirectory() as tmp:
        root, first = lintcase.make_repo(tmp, edits)
        return lintcase.lint(root, first)


class ExampleLint(unittest.TestCase):
    def test_example_lint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp)
            self.assertEqual(lintcase.lint(root, first, rules=None), (0, BASE_OUT))

    def test_example_lint_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp)
            code, out = lintcase.lint(root, first, rules=None, notes=True)
        self.assertEqual(code, 0)
        self.assertEqual(out - Counter({k: v for k, v in out.items() if k[1] == "참고"}), BASE_OUT)

    def test_draft_left(self):
        code, out = run({D + RAW_NAME: "x"})
        self.assertEqual(code, 0)
        self.assertEqual(out, BASE_OUT + Counter({("SS-21", "경고", D + RAW_NAME): 1}))

    def test_draft_new_version_ok(self):
        code, out = run({D + "A-001-스플래시-기획-v0.0.2.md": "x"})
        self.assertEqual((code, out), (0, BASE_OUT))

    def test_draft_unknown_app_ignored(self):
        code, out = run({"drafts/other/A-001_스플래시/" + RAW_NAME: "x"})
        self.assertEqual((code, out), (0, BASE_OUT))

    def test_cli_matches_run(self):
        from screen_spec import lint as lintpkg
        name = "A-001-스플래시-기획-v0.0.1.screen.yaml"
        bad = "raw/sample/A-001_스플래시/A-001-기획-v0.0.1.md"
        edits = {D + RAW_NAME: "x", bad: "x"}
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, edits)
            res = subprocess.run(lintcase.CLI + ["lint", "--root", str(root), "--base", first],
                                 capture_output=True, text=True, encoding="utf-8", check=False)
            expected = [lintpkg.format_issue(i) for i in lintpkg.run(root, first)]
        levels = {line.split("\t")[1] for line in expected}
        self.assertEqual(levels, {"오류", "경고"})
        self.assertEqual(res.stdout.splitlines(), expected)
        self.assertEqual(res.returncode, 1)


if __name__ == "__main__":
    unittest.main()
