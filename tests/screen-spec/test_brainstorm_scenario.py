"""brainstorm 시나리오 절차 문서와 답 대본 검사."""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
SCN = HERE / "scenarios" / "brainstorm"


class ProcedureTest(unittest.TestCase):
    def test_readme_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("relay.py", "--resume", "--user-session", "--plugin-dir",
                       "git update-ref refs/remotes/origin/develop HEAD", "--base-ref origin/develop",
                       "find raw drafts -type f", "git clone",
                       "screen-spec diff A-001 --from v0.0.2 --to v0.1.0",
                       "--exclude .git/", "--exclude build/", "1-splash-new.md", "## 사례 7"):
            self.assertIn(needle, readme)
        for case in ("1", "2", "3", "4", "5", "6", "7", "8a", "8"):
            self.assertRegex(readme, rf"(?m)^\| {re.escape(case)} \|")  # 기준표 행

    def test_scripts(self):
        need = {"1-splash-new.md": ("<<END>>", "<<PAUSE>>", "3.5초"),
                "5-splash-patch.md": ("v0.0.2", "없음", "<<END>>"),
                "6-splash-minor.md": ("v0.1.0", "<<END>>"),
                "7-login-next-splash.md": ("v1.0.0", "~entry", "<<END>>"),
                "8a-login-abandon.md": ("그만", "<<END>>")}
        for name, needles in need.items():
            body = (SCN / "input" / name).read_text(encoding="utf-8")
            for n in needles:
                self.assertIn(n, body, name)

    def test_scripts_rules(self):
        for f in sorted((SCN / "input").glob("*.md")):
            self.assertIn("이어 가기·등록·대상 화면 확인 질문", f.read_text(encoding="utf-8"), f.name)
        for n in ("1-splash-new.md", "8a-login-abandon.md"):
            self.assertIn("체크리스트 범주 질문만 센다", (SCN / "input" / n).read_text(encoding="utf-8"), n)
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("2-3-splash-resume", readme)

    def test_gitignore(self):
        self.assertIn("transcripts/*.user/", (SCN / ".gitignore").read_text(encoding="utf-8").splitlines())


if __name__ == "__main__":
    unittest.main()
