"""SS-16(raw/ 변경 금지) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k lint_git"""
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


def ss16_lines(stdout):
    """SS-16 출력 줄을 (수준, 경로, 메시지)로. 경로에 탭이 있어도 앞 두 칸과 마지막 칸으로 가른다."""
    out = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        if parts[0] == RULE:
            out.append((parts[1], "\t".join(parts[2:-1]), parts[-1]))
    return sorted(out)


def run_lint(args, env=None, cwd=None):
    res = subprocess.run(CLI + ["lint", *args], capture_output=True, text=True, encoding="utf-8",
                         env=lintcase._ENV if env is None else env, cwd=cwd, check=False)
    assert res.stderr == "", res.stderr
    return res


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

    def test_shallow_without_base(self):
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
        self.commit3()
        shallow = self.tmp / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.root}", str(shallow)],
                       check=True, capture_output=True, env=lintcase._ENV)
        res = run_lint(["--root", str(shallow), "--base", "origin/base"])
        self.assertEqual(ss16_lines(res.stdout), [(ERR, "raw/", SHALLOW_MSG)])
        self.assertEqual(res.returncode, 1)
        # 인덱스·작업 트리 범위는 얕은 clone에서도 검사한다
        with open(shallow / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        code, out = lintcase.lint(shallow, None)
        self.assertEqual(only(out, RULE), hit(ERR, "raw/") + hit(ERR, MD))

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
        res = run_lint(["--root", str(self.root), "--base", self.c1])
        self.assertEqual(ss16_lines(res.stdout),
                         [(ERR, MD, f"raw/의 기존 파일이 커밋 {head(self.root)[:7]}에서 수정되었다")])
        self.assertEqual(res.returncode, 1)

    def ours_merge(self, base_change):
        """기준 브랜치가 base_change()를 커밋한 뒤 feat가 기준을 `-s ours`로 병합한다. 기준 tip을 돌려준다."""
        main = self.branch_point()
        git(self.root, "checkout", "-q", main)
        base_change()
        self.commit3()
        dev_tip = head(self.root)
        git(self.root, "checkout", "-q", "feat")
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
        self.commit3()
        git(self.root, "merge", "-q", "--no-edit", "-s", "ours", main)
        return dev_tip

    def test_ours_merge_drops_base_addition(self):
        note = D + "note.txt"
        dev_tip = self.ours_merge(lambda: (self.root / note).write_text("n\n", encoding="utf-8"))
        res = run_lint(["--root", str(self.root), "--base", dev_tip])
        self.assertEqual(ss16_lines(res.stdout), [(ERR, note, "raw/의 기존 파일이 기준과 비교해 삭제되었다")])
        self.assertEqual(res.returncode, 1)

    def test_ours_merge_reverts_base_edit(self):
        dev_tip = self.ours_merge(self.append)
        res = run_lint(["--root", str(self.root), "--base", dev_tip])
        self.assertEqual(ss16_lines(res.stdout), [(ERR, MD, "raw/의 기존 파일이 기준과 비교해 수정되었다")])
        self.assertEqual(res.returncode, 1)

    def test_every_commit_checked(self):
        self.append()
        self.commit3()
        (self.root / "extra.txt").write_text("x", encoding="utf-8")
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
        def kinds(base):
            return ss16_lines(run_lint(["--root", str(self.root), "--base", base]).stdout)

        git(self.root, "config", "diff.renames", "false")  # -M이 없으면 이름 변경이 삭제+추가로 보이는 설정
        git(self.root, "mv", MD, D + "x.md")
        self.commit3()
        (level, path, msg), = kinds(self.c1)
        self.assertEqual((level, path), (ERR, MD))
        self.assertIn("이름 변경", msg)
        self.assertNotIn("삭제", msg)
        git(self.root, "reset", "-q", "--hard", self.c2)
        (self.root / MD).unlink()
        os.symlink("elsewhere", self.root / MD)
        self.commit3()
        (level, path, msg), = kinds(self.c1)
        self.assertEqual((level, path), (ERR, MD))
        self.assertIn("타입 변경", msg)

    def special_names(self, subdir=None):
        quote, tab, back = D + 'a"b.md', D + "t\tb.md", D + "b\\c.md"
        tmp = self.tmp / ("sp-" + (subdir or "top"))
        tmp.mkdir()
        top, c1 = lintcase.make_repo(tmp, {quote: "q\n", tab: "t\n", back: "b\n"}, subdir=subdir)
        root = top / subdir if subdir else top
        (root / quote).write_text("q2\n", encoding="utf-8")
        git(top, "add", "-A")
        git(top, "commit", "-q", "-m", "third")
        (root / tab).write_text("t2\n", encoding="utf-8")
        git(top, "add", "-A")
        (root / back).write_text("b2\n", encoding="utf-8")
        res = run_lint(["--root", str(root), "--base", c1])
        got = [(lv, path) for lv, path, _ in ss16_lines(res.stdout)]
        # 출력은 경로의 탭과 역슬래시를 이스케이프한다(storage-rules §9 실행)
        esc_tab, esc_back = D + "t\\tb.md", D + "b\\\\c.md"
        self.assertEqual(got, sorted([(ERR, quote), (ERR, esc_tab), (ERR, esc_back)]))

    def test_special_names_unquoted(self):
        self.special_names()

    def test_special_names_under_subfolder_root(self):
        self.special_names("mono")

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

    def test_hook_env_git_dir(self):
        tmp = self.tmp / "hook"
        tmp.mkdir()
        top, c1 = lintcase.make_repo(tmp, subdir="mono")
        with open(top / "mono" / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        git(top, "add", "-A")
        git(top, "commit", "-q", "-m", "third")
        env = dict(lintcase._ENV, GIT_DIR=str(top / ".git"))
        code, out = lintcase.lint(top / "mono", c1, env=env)
        self.assertEqual(only(out, RULE), hit(ERR, MD))
        self.assertEqual(code, 1)

    def test_hook_env_relative_index_file(self):
        tmp = self.tmp / "hook2"
        tmp.mkdir()
        top, c1 = lintcase.make_repo(tmp, subdir="mono")
        with open(top / "mono" / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        git(top, "add", "-A")
        # git은 상대 GIT_INDEX_FILE을 작업 트리 최상위 기준으로 푼다. 실행 위치와 무관하게 같은 인덱스를 봐야 한다
        env = dict(lintcase._ENV, GIT_INDEX_FILE=".git/index")
        for cwd in (top, top / "mono"):
            res = run_lint(["--root", str(top / "mono"), "--base", c1], env=env, cwd=cwd)
            self.assertEqual([(lv, p) for lv, p, _ in ss16_lines(res.stdout)], [(ERR, MD)], cwd)

    def test_hook_env_absolute_temp_index(self):
        # pre-commit 훅처럼 GIT_INDEX_FILE이 임시 인덱스를 가리키면 그 인덱스의 변경을 본다(develop과 같다).
        # 작업 트리와 기본 인덱스는 HEAD와 같고, 임시 인덱스에만 raw/ 변경이 있다
        tmp = self.tmp / "hook3"
        tmp.mkdir()
        top, c1 = lintcase.make_repo(tmp)
        temp_index = self.tmp / "hook3-index"
        shutil.copy(top / ".git" / "index", temp_index)
        path = top / MD
        before = path.read_bytes()
        path.write_bytes(before + "\n추가\n".encode())
        subprocess.run(["git", "-C", str(top), "add", MD], check=True, capture_output=True,
                       env=dict(lintcase._ENV, GIT_INDEX_FILE=str(temp_index)))
        path.write_bytes(before)
        env = dict(lintcase._ENV, GIT_INDEX_FILE=str(temp_index))
        res = run_lint(["--root", str(top), "--base", c1], env=env)
        # develop(ed440fb)에서 같은 조작으로 본 줄
        self.assertEqual(ss16_lines(res.stdout), [(ERR, MD, "raw/의 기존 파일이 인덱스에서 수정되었다")], res.stdout)
        res = run_lint(["--root", str(top), "--base", c1])
        self.assertEqual(ss16_lines(res.stdout), [], res.stdout)

    def test_show_prefix_failure_warns(self):
        self.append()
        self.commit3()
        ctx = lintpkg.build_context(self.root, self.c1)
        real = ctx.git

        def flaky(*args):
            if "--show-prefix" in args:
                return subprocess.CompletedProcess(args, 128, "", "fatal: prefix broken")
            return real(*args)

        ctx.git = flaky
        out = list(ss_git.check(ctx))
        self.assertEqual([(i.level, i.path) for i in out], [(WARN, "raw/")])
        self.assertIn("fatal: prefix broken", out[0].message)

    def test_not_git(self):
        root = self.tmp / "plain"
        root.mkdir()
        lintcase.make_repo(root, git=False)
        self.assertEqual(only(lintcase.lint(root, None)[1], RULE), hit(WARN, "raw/"))


if __name__ == "__main__":
    unittest.main()
