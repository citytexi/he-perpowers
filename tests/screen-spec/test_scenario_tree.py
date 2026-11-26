"""ingest·query 시나리오 입력과 절차 검사. 결과 트리 검사는 Task 3에서 더한다."""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402,F401  (scripts 경로를 sys.path에 둔다)
from screen_spec.lint import wiki  # noqa: E402

SCN = Path(__file__).resolve().parent / "scenarios" / "ingest-query"
INPUT = SCN / "input"
RES = SCN / "result"
RECORD = SCN / "record.md"
POL_FILE = INPUT / "A-001-스플래시-정책-v0.1.md"


class InputTest(unittest.TestCase):
    def test_input_clean(self):
        raw = POL_FILE.read_bytes()
        self.assertNotIn(b"\r", raw)
        text = raw.decode("utf-8")
        self.assertEqual(unicodedata.normalize("NFC", text), text)
        self.assertEqual(wiki.sensitive_hits(text), [])
        for needle in ("G-001", "A-002", "3.5"):
            self.assertIn(needle, text)
        for needle in ("Parfait", "DSN-"):
            self.assertNotIn(needle, text)

    def test_readme_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("--plugin-dir", "git update-ref refs/remotes/origin/develop HEAD",
                       "--base-ref origin/develop", "--exclude .git/", "screen-spec sync --root"):
            self.assertIn(needle, readme)


if __name__ == "__main__":
    unittest.main()
