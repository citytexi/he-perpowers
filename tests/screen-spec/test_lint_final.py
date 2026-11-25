"""전체 브랜치 리뷰에서 나온 회귀 사례. 실행: python3 -m unittest discover -s tests/screen-spec -k lint_final"""
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, MODEL_DIR, bump, only, replace  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402
from screen_spec.lint import ss_git  # noqa: E402

ERR, WARN = "오류", "경고"
CFG = "screen-spec.config.yaml"
MD = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
MODEL = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
RULES = ("SS-13", "SS-14", "SS-15")


def md_of(v):
    return MODEL_DIR + f"A-001-스플래시-기획-{v}.md"


def row(v, ids):
    return f"| {v} | 2026-11-26 | 변경 | `{ids}` |"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class CrashTest(Base):
    def test_non_scalar_kind(self):
        for n, kind in enumerate(("[offline]", "{a: 1}")):
            with self.subTest(kind=kind):
                d = self.dir / f"k{n}"
                d.mkdir()
                root, sha = lintcase.make_repo(d, dict([replace(MODEL, "    kind: offline", f"    kind: {kind}")]))
                code, got = lintcase.lint(root, sha)
                self.assertEqual(code, 1)
                self.assertEqual(only(got, "SS-10", "LINT-ERR")[("SS-10", ERR, MODEL)], 1)
                self.assertFalse(only(got, "LINT-ERR"))


class GuardTest(Base):
    def test_rule_exception_becomes_issue(self):
        root, _ = lintcase.make_repo(self.dir)

        def boom(ctx):
            raise ValueError("첫 줄\n둘째 줄")
            yield  # noqa: unreachable

        with mock.patch.object(lintpkg, "RULES", [boom, lintpkg.ss_layout.check]):
            issues = lintpkg.run(root, None)
        errs = [i for i in issues if i.rule == "LINT-ERR"]
        self.assertEqual(len(errs), 1)
        self.assertEqual((errs[0].level, errs[0].path), (ERR, "."))
        self.assertIn("ValueError: 첫 줄", errs[0].message)
        self.assertNotIn("둘째", errs[0].message)
        self.assertIn("플러그인 저장소에 이슈를 연다", errs[0].message)


class SubfolderRootTest(Base):
    def test_root_below_toplevel(self):
        mono, c1 = lintcase.make_repo(self.dir, subdir="app")
        app = mono / "app"
        with open(app / MD, "a", encoding="utf-8") as f:
            f.write("\n추가\n")
        lintcase._git(mono, "add", "-A")
        lintcase._git(mono, "commit", "-q", "-m", "third")
        code, got = lintcase.lint(app, c1)
        self.assertEqual(only(got, "SS-16"), Counter({("SS-16", ERR, MD): 1}))
        self.assertEqual(code, 1)


class ConfigVersionTest(Base):
    def check(self, value):
        root, sha = lintcase.make_repo(self.dir, dict([replace(CFG, "config_version: 1", f"config_version: {value}")]))
        code, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, "SS-00"), Counter({("SS-00", ERR, CFG): 1}))
        self.assertEqual(code, 1)

    def test_newer(self):
        self.check("99")

    def test_string(self):
        self.check('"1"')


class BomTest(Base):
    def test_bom_doc_has_no_ss11(self):
        data = (lintcase.EXAMPLE / MD).read_bytes()
        root, sha = lintcase.make_repo(self.dir, {MD: b"\xef\xbb\xbf" + data})
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))


class GitFailureTest(Base):
    def test_failing_range_git_warns(self):
        root, c1 = lintcase.make_repo(self.dir)
        ctx = lintpkg.build_context(root, c1)
        real = ctx.git

        def flaky(*args):
            if "log" in args and "--reverse" in args:
                return subprocess.CompletedProcess(args, 128, "", "fatal: broken\nmore")
            return real(*args)

        ctx.git = flaky
        out = list(ss_git.check(ctx))
        warns = [i for i in out if i.level == WARN and i.path == "raw/"]
        self.assertEqual(len(warns), 1)
        self.assertIn("128", warns[0].message)
        self.assertIn("생략", warns[0].message)
        self.assertIn("fatal: broken", warns[0].message)
        self.assertNotIn("more", warns[0].message)

    def test_failing_worktree_diff_warns(self):
        root, c1 = lintcase.make_repo(self.dir)
        ctx = lintpkg.build_context(root, c1)
        real = ctx.git

        def flaky(*args):
            # 작업 트리 diff만 실패시킨다(인덱스 diff와 기준 트리 비교 `<시작>..HEAD`는 그대로)
            if ("diff" in args and "--name-status" in args and "--cached" not in args
                    and not any(".." in a for a in args)):
                return subprocess.CompletedProcess(args, 127, "", "TimeoutExpired")
            return real(*args)

        ctx.git = flaky
        warns = [i for i in ss_git.check(ctx) if i.level == WARN]
        self.assertEqual(len(warns), 1)
        self.assertIn("작업 트리", warns[0].message)

    def test_failing_tree_diff_warns(self):
        root, c1 = lintcase.make_repo(self.dir)
        ctx = lintpkg.build_context(root, c1)
        real = ctx.git

        def flaky(*args):
            if "diff" in args and any(a.endswith("..HEAD") for a in args):
                return subprocess.CompletedProcess(args, 128, "", "fatal: tree")
            return real(*args)

        ctx.git = flaky
        warns = [i for i in ss_git.check(ctx) if i.level == WARN]
        self.assertEqual(len(warns), 1)
        self.assertIn("트리 비교", warns[0].message)
        self.assertIn("fatal: tree", warns[0].message)


class BuildIgnoreTest(Base):
    def test_missing_commit_key_warns(self):
        root, sha = lintcase.make_repo(self.dir, {
            **dict([replace(CFG, "build:\n  commit: false\n", "build: {}\n")]), ".gitignore": None})
        code, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, "SS-00"), Counter({("SS-00", WARN, CFG): 1}))


class AcceptTest(Base):
    def check(self, edits, expect_rules):
        root, sha = lintcase.make_repo(self.dir, edits)
        code, got = lintcase.lint(root, sha)
        self.assertEqual(sorted({k[0] for k in only(got, *RULES)}), sorted(expect_rules), got)

    def test_minor_removes_element(self):
        edits = bump("v0.1.0", row("v0.1.0", "-retry-button"), model_sub=[(
            "  - id: retry-button\n    type: button\n    description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n", "")],
            doc_sub=[("| retry-button | 토큰·버전 확인 다시 시도. `check-failed`, `offline`에서만 보인다 |\n", "")])
        self.check(edits, [])

    def test_minor_add_and_change(self):
        from test_lint_history import HELP_DOC, HELP_MODEL
        edits = bump("v0.1.0", row("v0.1.0", "+help-link, ~logo"),
                     model_sub=HELP_MODEL + [("앱 로고 애니메이션. 화면 중앙", "앱 로고 애니메이션. 화면 가운데")],
                     doc_sub=HELP_DOC)
        self.check(edits, [])

    def test_major_tilde_entry(self):
        self.check(bump("v1.0.0", row("v1.0.0", "~entry")), [])

    def test_plus_entry(self):
        self.check(bump("v1.0.0", row("v1.0.0", "+entry")), ["SS-15"])

    def test_duplicate_id(self):
        edits = bump("v0.1.0", row("v0.1.0", "+a, +a"))
        root, sha = lintcase.make_repo(self.dir, edits)
        got = lintcase.lint(root, sha)[1]
        self.assertEqual(only(got, "SS-13"), Counter({("SS-13", ERR, md_of("v0.1.0")): 1}))


class CliHelpTest(unittest.TestCase):
    def test_base_help_mentions_fallbacks(self):
        res = subprocess.run(lintcase.CLI + ["lint", "--help"], capture_output=True, text=True, encoding="utf-8")
        text = " ".join(res.stdout.split())
        self.assertIn("lint.base_ref", text)
        self.assertIn("origin/HEAD", text)


if __name__ == "__main__":
    unittest.main()
