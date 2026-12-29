"""SS-16(raw/ 변경 금지) 사례 테스트."""
import os
import shutil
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
from lintcase import CLI, only  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402
from screen_spec.lint import ss_git  # noqa: E402

D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
ERR, WARN = "오류", "경고"
RULE = "SS-16"
NONE = Counter()
SHALLOW_MSG = "얕은 clone이라 raw/ 변경을 검사할 수 없다. CI는 fetch-depth: 0으로 받는다"


def hit(level, path):
    return Counter({(RULE, level, path): 1})


def git(root, *args):
    lintcase._git(root, *args)


def head(root):
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                          capture_output=True, text=True).stdout.strip()


def ss16(root, base):
    """(종료 코드, SS-16 줄의 (수준, 경로, 메시지) 목록)."""
    code, lines = lintcase.lint_lines(root, base)
    return code, sorted(l[1:] for l in lines if l[0] == RULE)


def ss16_lines(stdout):
    """CLI 출력의 SS-16 줄을 (수준, 경로, 메시지)로."""
    return sorted(tuple(l.split("\t")[1:]) for l in stdout.splitlines() if l.startswith(RULE + "\t"))


def run_lint(args, env=None, cwd=None):
    res = subprocess.run(CLI + ["lint", *args], capture_output=True, text=True, encoding="utf-8",
                         env=lintcase._ENV if env is None else env, cwd=cwd, check=False)
    assert res.stderr == "", res.stderr
    return res


class LintGitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.template, cls.c1 = lintcase.make_repo(tmp.name, wiki=False)
        cls.c2 = head(cls.template)

    def setUp(self):
        # 커밋까지 끝난 저장소를 한 번만 만들고 테스트마다 폴더째 복사한다
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / "repo"
        shutil.copytree(self.template, self.root)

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

    def test_index_and_worktree(self):
        # 스테이지한 수정과 스테이지하지 않은 수정. HEAD=기준이고 upstream이 없어 경고가 함께 난다
        self.append()
        git(self.root, "add", MD)
        with open(self.root / lintcase.V001, "a", encoding="utf-8") as f:
            f.write("# 추가\n")
        self.assertEqual(ss16(self.root, self.c2), (1, [
            (WARN, "raw/", f"HEAD가 기준 ref {self.c2}와 같고 upstream이 없어 커밋 범위 검사를 생략한다"),
            (ERR, MD, "raw/의 기존 파일이 인덱스에서 수정되었다"),
            (ERR, lintcase.V001, "raw/의 기존 파일이 작업 트리에서 수정되었다")]))

    def test_missing_base_ref(self):
        self.check("no-such-ref", hit(WARN, "raw/"))

    def test_shallow_clone(self):
        # 기준 ref가 없어도, 받아 두었어도 오류다. 인덱스·작업 트리 범위는 얕은 clone에서도 검사한다
        shallow = self.tmp / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.root}", str(shallow)],
                       check=True, capture_output=True, env=lintcase._ENV)
        git(shallow, "fetch", "-q", "--depth", "1", "origin", f"{self.c1}:refs/remotes/origin/base")
        with open(shallow / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        for base in ("origin/none", "origin/base"):
            with self.subTest(base=base):
                self.assertEqual(ss16(shallow, base), (1, [
                    (ERR, "raw/", SHALLOW_MSG), (ERR, MD, "raw/의 기존 파일이 작업 트리에서 수정되었다")]))

    def branch_point(self):
        """c2에서 feat 브랜치를 만들고 기본 브랜치 이름을 돌려준다."""
        main = subprocess.run(["git", "-C", str(self.root), "branch", "--show-current"], check=True,
                              capture_output=True, text=True).stdout.strip()
        git(self.root, "checkout", "-q", "-b", "feat")
        return main

    def test_merge_base_violation_not_blamed(self):
        main = self.branch_point()
        git(self.root, "checkout", "-q", main)
        self.append()  # 기준 브랜치에 이미 있는 위반(분기 뒤 커밋)
        self.commit3()
        dev_tip = head(self.root)
        git(self.root, "checkout", "-q", "feat")
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
        self.commit3()
        git(self.root, "merge", "-q", "--no-ff", "--no-edit", main)
        self.check(dev_tip, NONE, 0)

    def test_merge_after_own_violation(self):
        main = self.branch_point()
        git(self.root, "checkout", "-q", main)
        (self.root / "dev.txt").write_text("d", encoding="utf-8")
        self.commit3()
        dev_tip = head(self.root)
        git(self.root, "checkout", "-q", "feat")
        self.append()
        self.commit3()
        git(self.root, "merge", "-q", "--no-ff", "--no-edit", main)
        self.check(dev_tip, hit(ERR, MD), 1)

    def test_user_git_config_ignored(self):
        # 출력 모양을 바꾸는 사용자 설정이 있어도 SS-16을 그대로 읽는다
        for key, value in (("color.ui", "always"), ("log.showSignature", "true"),
                           ("diff.noprefix", "true"), ("diff.relative", "true")):
            git(self.root, "config", key, value)
        # 서명한 커밋이면 log.showSignature가 커밋마다 서명 확인 줄을 끼워 넣는다
        keygen = shutil.which("ssh-keygen")
        if keygen is None:
            self.skipTest("ssh-keygen이 없다")
        key = self.tmp / "key"
        subprocess.run([keygen, "-q", "-t", "ed25519", "-N", "", "-f", str(key)], check=True, capture_output=True)
        git(self.root, "config", "gpg.format", "ssh")
        git(self.root, "config", "user.signingkey", str(key) + ".pub")
        self.append()
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-S", "-m", "signed")
        self.assertEqual(ss16(self.root, self.c1),
                         (1, [(ERR, MD, f"raw/의 기존 파일이 커밋 {head(self.root)[:7]}에서 수정되었다")]))

    def test_ours_merge_drops_base_changes(self):
        # 기준 브랜치가 raw/에 파일을 더하고 기존 파일을 고친 뒤, feat가 `-s ours`로 병합해 둘 다 버린다
        note = D + "note.txt"
        main = self.branch_point()
        git(self.root, "checkout", "-q", main)
        (self.root / note).write_text("n\n", encoding="utf-8")
        self.append()
        self.commit3()
        dev_tip = head(self.root)
        git(self.root, "checkout", "-q", "feat")
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
        self.commit3()
        git(self.root, "merge", "-q", "--no-edit", "-s", "ours", main)
        self.assertEqual(ss16(self.root, dev_tip), (1, [
            (ERR, MD, "raw/의 기존 파일이 기준과 비교해 수정되었다"),
            (ERR, note, "raw/의 기존 파일이 기준과 비교해 삭제되었다")]))

    def test_every_commit_checked(self):
        # 뒤 커밋에서 되돌려 기준과 트리가 같아도, 고친 커밋이 범위에 있으면 위반이다
        before = (self.root / MD).read_bytes()
        self.append()
        self.commit3()
        (self.root / MD).write_bytes(before)
        self.commit3()
        self.check(self.c1, hit(ERR, MD), 1)

    def test_changes_outside_raw_are_ignored(self):
        (self.root / "README.md").write_text("a\n", encoding="utf-8")
        (self.root / "other.txt").write_text("b\n", encoding="utf-8")
        self.commit3()
        (self.root / "README.md").write_text("a2\n", encoding="utf-8")
        self.commit3()
        (self.root / "other.txt").unlink()
        self.commit3()
        (self.root / "README.md").write_text("a3\n", encoding="utf-8")  # 작업 트리 변경
        git(self.root, "add", "README.md")
        (self.root / "README.md").write_text("a4\n", encoding="utf-8")  # 인덱스와 작업 트리 모두
        self.check(self.c1, NONE, 0)

    def test_message_kinds(self):
        def rename():
            git(self.root, "mv", MD, D + "x.md")

        def retype():
            (self.root / MD).unlink()
            os.symlink("elsewhere", self.root / MD)

        git(self.root, "config", "diff.renames", "false")  # -M이 없으면 이름 변경이 삭제+추가로 보이는 설정
        for kind, change in (("이름 변경", rename), ("타입 변경", retype), ("삭제", (self.root / MD).unlink)):
            with self.subTest(kind=kind):
                change()
                self.commit3()
                self.assertEqual(ss16(self.root, self.c1), (1, [
                    (ERR, MD, f"raw/의 기존 파일이 커밋 {head(self.root)[:7]}에서 {kind}되었다")]))
                git(self.root, "reset", "-q", "--hard", self.c2)

    def mono(self, edits=None):
        """예시를 하위 폴더 mono/에 둔 저장소. (git 최상위, 커밋1 sha)."""
        tmp = self.tmp / "top"
        tmp.mkdir()
        return lintcase.make_repo(tmp, edits, subdir="mono", wiki=False)

    def test_special_names_under_subfolder_root(self):
        # 경로는 따옴표 없이, 탭과 역슬래시만 이스케이프해 --root 기준으로 나온다(storage-rules §9 실행)
        quote, tab, back = D + 'a"b.md', D + "t\tb.md", D + "b\\c.md"
        top, c1 = self.mono({quote: "q\n", tab: "t\n", back: "b\n"})
        root = top / "mono"
        (root / quote).write_text("q2\n", encoding="utf-8")
        git(top, "add", "-A")
        git(top, "commit", "-q", "-m", "third")
        (root / tab).write_text("t2\n", encoding="utf-8")
        git(top, "add", "-A")
        (root / back).write_text("b2\n", encoding="utf-8")
        got = [(lv, path) for lv, path, _ in ss16(root, c1)[1]]
        self.assertEqual(got, sorted([(ERR, quote), (ERR, D + "t\\tb.md"), (ERR, D + "b\\\\c.md")]))

    def fake_git(self, body):
        bindir = self.tmp / "fakebin"
        bindir.mkdir()
        script = bindir / "git"
        script.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        script.chmod(0o755)
        return dict(lintcase._ENV, PATH=str(bindir))

    def test_ls_files_failure_keeps_ss16(self):
        real = shutil.which("git")
        env = self.fake_git('for a in "$@"; do [ "$a" = ls-files ] && { echo "fatal: boom" >&2; exit 128; }; done\n'
                            f'exec "{real}" "$@"\n')
        self.append()
        self.commit3()
        res = run_lint(["--root", str(self.root), "--base", self.c1], env=env)
        self.assertEqual([(lv, p) for lv, p, _ in ss16_lines(res.stdout)], [(ERR, MD)])
        ss01 = [ln for ln in res.stdout.splitlines() if ln.startswith("SS-01\t") and "\t.\t" in ln]
        self.assertEqual(len(ss01), 1, res.stdout)
        self.assertTrue(ss01[0].startswith(f"SS-01\t{WARN}\t.\tgit ls-files 실패로 파일 시스템 전체를 검사했다: "),
                        ss01[0])
        self.assertIn("fatal: boom", ss01[0])

    def test_git_missing(self):
        empty = self.tmp / "nobin"
        empty.mkdir()
        env = dict(lintcase._ENV, PATH=str(empty))
        res = run_lint(["--root", str(self.root)], env=env)
        lines = ss16_lines(res.stdout)
        self.assertEqual([(lv, p) for lv, p, _ in lines], [(WARN, "raw/")])
        self.assertTrue(lines[0][2].startswith("git 실행 파일을 찾을 수 없어"), lines[0][2])

    def test_hook_env(self):
        # 훅이 물려주는 GIT_DIR·GIT_INDEX_FILE. git은 상대 GIT_INDEX_FILE을 작업 트리 최상위 기준으로 푼다.
        # 실행 위치와 무관하게 같은 저장소와 인덱스를 봐야 한다
        top, c1 = self.mono()
        with open(top / "mono" / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        git(top, "add", "-A")
        for extra, cwd in (({"GIT_DIR": str(top / ".git")}, None), ({"GIT_INDEX_FILE": ".git/index"}, top),
                           ({"GIT_INDEX_FILE": ".git/index"}, top / "mono")):
            with self.subTest(extra=extra, cwd=cwd):
                res = run_lint(["--root", str(top / "mono"), "--base", c1], env=dict(lintcase._ENV, **extra), cwd=cwd)
                self.assertEqual(ss16_lines(res.stdout), [(ERR, MD, "raw/의 기존 파일이 인덱스에서 수정되었다")])
                self.assertEqual(res.returncode, 1)

    def test_hook_env_absolute_temp_index(self):
        # pre-commit 훅처럼 GIT_INDEX_FILE이 임시 인덱스를 가리키면 그 인덱스의 변경을 본다(develop과 같다).
        # 작업 트리와 기본 인덱스는 HEAD와 같고, 임시 인덱스에만 raw/ 변경이 있다
        temp_index = self.tmp / "temp-index"
        shutil.copy(self.root / ".git" / "index", temp_index)
        env = dict(lintcase._ENV, GIT_INDEX_FILE=str(temp_index))
        before = (self.root / MD).read_bytes()
        self.append()
        subprocess.run(["git", "-C", str(self.root), "add", MD], check=True, capture_output=True, env=env)
        (self.root / MD).write_bytes(before)
        res = run_lint(["--root", str(self.root), "--base", self.c1], env=env)
        # develop(ed440fb)에서 같은 조작으로 본 줄
        self.assertEqual(ss16_lines(res.stdout), [(ERR, MD, "raw/의 기존 파일이 인덱스에서 수정되었다")], res.stdout)
        self.assertEqual(ss16(self.root, self.c1), (0, []))

    def test_failing_git_command_warns(self):
        """git 호출 하나가 실패하면 그 검사만 생략한다는 경고 한 줄(stderr 첫 줄 포함)을 낸다."""
        def worktree_diff(args):
            return ("diff" in args and "--name-status" in args and "--cached" not in args
                    and not any(".." in a for a in args))

        cases = (("raw/ 변경 검사를 생략", lambda args: "--show-prefix" in args),
                 ("커밋 범위 검사를 생략", lambda args: "log" in args and "--reverse" in args),
                 ("작업 트리 검사를 생략", worktree_diff),
                 ("트리 비교를 생략", lambda args: "diff" in args and any(a.endswith("..HEAD") for a in args)))
        for text, fails in cases:
            with self.subTest(text):
                ctx = lintpkg.build_context(self.root, self.c1)
                real = ctx.git
                ctx.git = lambda *args: (subprocess.CompletedProcess(args, 128, "", "fatal: broken\nmore")
                                         if fails(args) else real(*args))
                issue, = ss_git.check(ctx)
                self.assertEqual((issue.level, issue.path), (WARN, "raw/"))
                self.assertIn("(종료 코드 128, fatal: broken)", issue.message)
                self.assertIn(text, issue.message)

    def test_not_git(self):
        root = self.tmp / "plain"
        root.mkdir()
        lintcase.make_repo(root, git=False)
        self.assertEqual(only(lintcase.lint(root, None)[1], RULE), hit(WARN, "raw/"))


if __name__ == "__main__":
    unittest.main()
