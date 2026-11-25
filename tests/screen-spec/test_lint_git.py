"""SS-16(raw/ 변경 금지) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k lint_git"""
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import CLI, only  # noqa: E402

D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
ERR, WARN = "오류", "경고"
RULE = "SS-16"
NONE = Counter()


def hit(level, path):
    return Counter({(RULE, level, path): 1})


def git(root, *args):
    lintcase._git(root, *args)


def head(root):
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()


class LintGitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "repo"
        self.root.mkdir()
        self.root, self.c1 = lintcase.make_repo(self.root)
        self.c2 = head(self.root)

    def check(self, base, expected, code=None):
        got_code, out = lintcase.lint(self.root, base)
        self.assertEqual(only(out, RULE), expected)
        if code is not None:
            self.assertEqual(got_code, code)

    def commit3(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "third")

    def append(self):
        with open(self.root / MD, "a", encoding="utf-8") as f:
            f.write("\n추가 한 줄\n")

    def test_additions_only(self):
        self.check(self.c1, NONE)

    def test_committed_modify(self):
        self.append()
        self.commit3()
        self.check(self.c1, hit(ERR, MD), 1)

    def test_committed_delete(self):
        (self.root / MD).unlink()
        self.commit3()
        self.check(self.c1, hit(ERR, MD), 1)

    def test_rename(self):
        git(self.root, "mv", MD, D + "x.md")
        self.commit3()
        self.check(self.c1, hit(ERR, MD), 1)

    def test_type_change(self):
        (self.root / MD).unlink()
        os.symlink("elsewhere", self.root / MD)
        self.commit3()
        self.check(self.c1, hit(ERR, MD), 1)

    def test_worktree_modify(self):
        self.append()
        self.check(self.c2, hit(ERR, MD) + hit(WARN, "raw/"), 1)  # HEAD=기준, upstream 없음 경고가 함께 난다

    def test_staged_only(self):
        self.append()
        git(self.root, "add", MD)
        self.check(self.c2, hit(ERR, MD) + hit(WARN, "raw/"), 1)  # HEAD=기준, upstream 없음 경고가 함께 난다

    def test_missing_base_ref(self):
        self.check("no-such-ref", hit(WARN, "raw/"))

    def test_no_upstream_head_is_base(self):
        self.check(self.c2, hit(WARN, "raw/"))

    def test_shallow_clone(self):
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
        self.commit3()
        shallow = self.tmp / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.root}", str(shallow)],
                       check=True, capture_output=True)
        git(shallow, "fetch", "-q", "--depth", "1", "origin", f"{self.c1}:refs/remotes/origin/base")
        code, out = lintcase.lint(shallow, "origin/base")
        self.assertEqual(only(out, RULE), hit(ERR, "raw/"))
        self.assertEqual(code, 1)

    def test_subfolder_run(self):
        self.append()
        self.commit3()
        res = subprocess.run(CLI + ["lint", "--base", self.c1], cwd=self.root / D,
                             capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(res.stderr, "")
        lines = [ln for ln in res.stdout.splitlines() if ln.split("\t")[0] == RULE]
        self.assertEqual(lines, [f"{RULE}\t{ERR}\t{MD}\traw/의 기존 파일이 커밋 {head(self.root)[:7]}에서 수정되었다"])

    def test_not_git(self):
        root = self.tmp / "plain"
        root.mkdir()
        lintcase.make_repo(root, git=False)
        self.assertEqual(only(lintcase.lint(root, None)[1], RULE), hit(WARN, "raw/"))


if __name__ == "__main__":
    unittest.main()
