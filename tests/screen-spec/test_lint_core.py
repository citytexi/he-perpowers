"""lint 골격 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k lint_core"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import compat  # noqa: E402
from screen_spec.lint import core  # noqa: E402
from screen_spec.lint import Issue, build_context, format_issue, sort_key  # noqa: E402

MD = "raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md"


class LintCoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_in_process_matches_cli(self):
        # 사례 대부분은 속도 때문에 같은 프로세스에서 lint를 돌린다(#16). 출력과 종료 코드가 CLI와 같아야 한다
        edits = lintcase.with_settings(private_pages=True)
        edits[".gitignore"] = (lintcase.EXAMPLE / ".gitignore").read_text(encoding="utf-8")
        edits["wiki/concepts/깨짐.md"] = "# 깨짐\n\n[[없는-페이지]] kim@example.com\n"
        for case_edits in ({}, edits):
            with self.subTest(edits=sorted(case_edits)):
                root, sha = lintcase.make_repo(tempfile.mkdtemp(dir=self.dir), case_edits)
                for notes in (False, True):
                    cli = lintcase._lint_cli(root, sha, lintcase._ENV, notes)
                    self.assertEqual(lintcase._lint_in_process(root, sha, notes), cli)
                    self.assertTrue(cli[1])

    def test_issue_format_and_sort(self):
        issues = [Issue("SS-03", compat.ERROR, "b", "m"), Issue("SS-01", compat.WARNING, "b", "m"),
                  Issue("SS-09", compat.ERROR, "a", "m")]
        got = sorted(issues, key=sort_key)
        self.assertEqual([(i.path, i.rule) for i in got], [("a", "SS-09"), ("b", "SS-01"), ("b", "SS-03")])
        self.assertEqual(format_issue(got[1]), "SS-01\t경고\tb\tm")
        self.assertTrue(all(format_issue(i).count("\t") == 3 for i in got))

    def test_files_skip_dot_and_ignored(self):
        root, _ = lintcase.make_repo(self.dir, {
            ".hidden/x.md": "x", "wiki/.x": "x", "build/screens/x.html": "x"})
        files = build_context(root, None).files
        self.assertIn(MD, files)
        for gone in (".hidden/x.md", "wiki/.x", "build/screens/x.html", ".gitignore"):
            self.assertNotIn(gone, files)

    def test_files_walk_without_git(self):
        root, sha = lintcase.make_repo(self.dir, {".hidden/x.md": "x"}, git=False)
        self.assertIsNone(sha)
        ctx = build_context(root, None)
        self.assertFalse(ctx.is_git)
        self.assertIn(MD, ctx.files)
        self.assertNotIn(".hidden/x.md", ctx.files)
        self.assertIsNone(ctx.config_error)
        self.assertIsNotNone(ctx.registry)

    def test_make_repo_commits_and_edits(self):
        root, sha = lintcase.make_repo(self.dir, {"screen-ids.yaml": None, "n.bin": b"\xff"})
        log = subprocess.run(["git", "-C", str(root), "log", "--format=%H"], capture_output=True,
                             text=True, check=True).stdout.split()
        self.assertEqual(len(log), 2)
        self.assertEqual(log[1], sha)
        ctx = build_context(root, None)
        self.assertNotIn("screen-ids.yaml", ctx.files)
        self.assertIsNotNone(ctx.registry_error)
        self.assertIn("n.bin", ctx.files)

    def test_cli_empty_folder_exits_1_with_ss00(self):
        res = subprocess.run(lintcase.CLI + ["lint", "--root", str(self.dir)], capture_output=True,
                             text=True, encoding="utf-8", check=False)
        self.assertEqual(res.stderr, "")
        self.assertEqual(res.returncode, 1)
        lines = [l.split("\t") for l in res.stdout.splitlines()]
        self.assertTrue(lines)
        self.assertTrue(all(len(f) == 4 for f in lines), lines)
        self.assertIn(("SS-00", "오류", "screen-spec.config.yaml"), [tuple(f[:3]) for f in lines])

    def test_guarded_keeps_issues_before_crash(self):
        from screen_spec.lint import core

        def rule():
            yield Issue("SS-13", compat.ERROR, MD, "먼저 낸 위반")
            raise ValueError("boom")

        got = core.guarded(None, "screen_spec.lint.ss_fake", MD, rule)
        self.assertEqual([(i.rule, i.path) for i in got], [("SS-13", MD), ("LINT-ERR", MD)])
        self.assertEqual(got[0].message, "먼저 낸 위반")
        self.assertIn("ss_fake", got[1].message)
        self.assertIn("ValueError: boom", got[1].message)

    def test_helpers(self):
        rel, text = lintcase.replace(MD, "A-001", "A-009", count=2)
        self.assertIn("A-009", text)
        with self.assertRaises(AssertionError):
            lintcase.replace(MD, "없는문자열-zzz", "x")
        c = lintcase.BASE_OUT
        self.assertEqual(lintcase.only(c, "SS-20"), c)
        self.assertEqual(len(lintcase.only(c, "SS-01")), 0)

    def test_lint_lines_matches_lint(self):
        # lint_lines는 거르지 않은 줄 전체이고, tally로 센 값이 lint와 같다(#62)
        root, sha = lintcase.make_repo(tempfile.mkdtemp(dir=self.dir))
        code, lines = lintcase.lint_lines(root, sha, notes=True)
        _, text = lintcase._lint_in_process(root, sha, True)
        self.assertEqual(["\t".join(l) for l in lines], text.splitlines())
        for rules in (("SS-", "LINT-ERR"), ("DS-",), None):
            self.assertEqual(lintcase.lint(root, sha, rules=rules, notes=True), (code, lintcase.tally(lines, rules)))


class CollectFilesTest(unittest.TestCase):
    """lint 파일 목록의 공개 함수. 다른 모듈은 비공개 _collect 대신 이것을 쓴다."""

    def test_same_as_build_context(self):
        root = Path(__file__).resolve().parent / "fixtures" / "screen-map"
        self.assertEqual(core.collect_files(root), build_context(root, None).files)

    def test_non_git_root_walks(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.md").write_text("x", encoding="utf-8")
            Path(d, ".hidden").write_text("x", encoding="utf-8")
            self.assertEqual(core.collect_files(d), ["a.md"])

if __name__ == "__main__":
    unittest.main()
