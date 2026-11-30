"""SS-21과 예시 전체 lint, CLI 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k example"""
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

    def test_example_has_fresh_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp)
            _code, out = lintcase.lint(root, first, rules=None, notes=True)
        self.assertEqual([k for k in out if k[0].startswith("SM-")], [])

    def test_make_repo_src(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            shutil.copytree(lintcase.EXAMPLE, src)
            repo = Path(tmp) / "repo"
            repo.mkdir()
            root, first = lintcase.make_repo(repo, src=src)
            self.assertEqual(lintcase.lint(root, first, rules=None), (0, BASE_OUT))

    def test_example_lint_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp)
            code, out = lintcase.lint(root, first, rules=None, notes=True)
        # 예시의 WK-05 대상(SRC, CON)은 둘 다 인바운드가 둘 이상이고 impl_paths가 비어 있어 참고 줄이 없다
        self.assertEqual((code, out), (0, BASE_OUT + lintcase.DS_EXAMPLE))

    def test_example_lint_notes_weak(self):
        # 참고 줄이 --notes에서만 나오고 종료 코드에 세지 않는지 본다(WK-05 약연결)
        page = "wiki/concepts/약연결.md"
        idx = (lintcase.EXAMPLE / "wiki/index.md").read_text(encoding="utf-8")
        edits = {page: "---\ntags: [concept]\nsources: []\nupdated: 2026-11-25\n---\n\n# 약연결\n",
                 "wiki/index.md": idx + "- [[약연결]]\n"}
        note = Counter({("WK-05", "참고", page): 1})
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, edits)
            self.assertEqual(lintcase.lint(root, first, rules=None, notes=True),
                             (0, BASE_OUT + lintcase.DS_EXAMPLE + note))
            self.assertEqual(lintcase.lint(root, first, rules=None), (0, BASE_OUT))

    def test_example_generated(self):
        """예시의 생성 파일과 목록 파일은 현재 생성 원본과 예시 설정으로 만든 것과 같다."""
        from screen_spec import compat, sync_cmd, wikigen, yamlio
        cfg = yamlio.load_text_strict((lintcase.EXAMPLE / compat.CONFIG_FILE).read_text(encoding="utf-8"))
        generated = wikigen.generate(wikigen.settings_from_config(cfg))
        self.assertTrue(generated)
        for rel, data in generated.items():
            self.assertEqual((lintcase.EXAMPLE / rel).read_bytes(), data, rel)
        # 목록 파일도 직렬화 규칙 그대로다(설계 5.8 "바이트까지")
        from screen_spec import manifest
        man_bytes = (lintcase.EXAMPLE / manifest.MANIFEST).read_bytes()
        self.assertEqual(man_bytes, manifest.dumps(manifest.load(lintcase.EXAMPLE)).encode("utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "example"
            shutil.copytree(lintcase.EXAMPLE, root)
            out, err = sync_cmd.run(root)
            self.assertEqual((out, err), ([], []))
            before = {p.relative_to(lintcase.EXAMPLE / "wiki"): p.read_bytes()
                      for p in sorted((lintcase.EXAMPLE / "wiki").rglob("*")) if p.is_file()}
            after = {p.relative_to(root / "wiki"): p.read_bytes()
                     for p in sorted((root / "wiki").rglob("*")) if p.is_file()}
            self.assertEqual(after, before)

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
