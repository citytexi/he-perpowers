"""lint 골격 테스트."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import compat  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402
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
        def rule():
            yield Issue("SS-13", compat.ERROR, MD, "먼저 낸 위반")
            raise ValueError("boom")

        got = core.guarded(None, "screen_spec.lint.ss_fake", MD, rule)
        self.assertEqual([(i.rule, i.path) for i in got], [("SS-13", MD), ("LINT-ERR", MD)])
        self.assertEqual(got[0].message, "먼저 낸 위반")
        self.assertIn("ss_fake", got[1].message)
        self.assertIn("ValueError: boom", got[1].message)

    def test_rule_exception_becomes_issue(self):
        root, _ = lintcase.make_repo(self.dir, git=False, wiki=False)

        def boom(ctx):
            raise ValueError("첫 줄\n둘째 줄")
            yield  # noqa: unreachable

        with mock.patch.object(lintpkg, "RULES", [boom, lintpkg.ss_layout.check]):
            errs = [i for i in lintpkg.run(root, None) if i.rule == "LINT-ERR"]
        self.assertEqual([(i.level, i.path) for i in errs], [(compat.ERROR, ".")])
        self.assertIn("ValueError: 첫 줄", errs[0].message)
        self.assertNotIn("둘째", errs[0].message)
        self.assertIn("플러그인 저장소에 이슈를 연다", errs[0].message)


class ConfigCodeTest(unittest.TestCase):
    """설정 위반은 메시지 글이 아니라 코드로 고른다."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _findings(self, text):
        (self.dir / compat.CONFIG_FILE).write_text(text, encoding="utf-8")
        return compat.config_findings(self.dir)

    def test_codes(self):
        base = "apps:\n  a: {id_prefixes: [A]}\n"
        self.assertEqual([f.code for f in self._findings("config_version: 2\n" + base)], [compat.CODE_VERSION])
        self.assertEqual([f.code for f in self._findings("config_version: 1\napps: {}\n")], [compat.CODE_APPS])
        legacy = self._findings("config_version: 1\n" + base + "wiki: {privacy_policy: true}\n")
        self.assertEqual([(f.level, f.code) for f in legacy], [(compat.WARNING, compat.CODE_LEGACY)])
        self.assertEqual([f.code for f in compat.config_findings(self.dir / "none")], [compat.CODE_READ])

    def test_ss00_selects_by_code_not_text(self):
        # 메시지가 "config_version"으로 시작하지 않아도, 앱 위반은 SS-00 버전 줄로 새지 않는다
        root, _ = lintcase.make_repo(self.dir, {compat.CONFIG_FILE: "config_version: 9\napps:\n  sample: {id_prefixes: [A, H]}\n"},
                                   git=False, wiki=False)
        out = [i for i in lintpkg.run(root) if i.rule == "SS-00"]
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].message.startswith("config_version 9"))


class CollectFilesTest(unittest.TestCase):
    """lint 파일 목록의 공개 함수. 다른 모듈은 비공개 _collect 대신 이것을 쓴다."""

    def test_non_git_root_walks(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.md").write_text("x", encoding="utf-8")
            Path(d, ".hidden").write_text("x", encoding="utf-8")
            self.assertEqual(core.collect_files(d), ["a.md"])


if __name__ == "__main__":
    unittest.main()
