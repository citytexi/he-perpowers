"""SS-21과 예시 전체 lint 사례 테스트."""
import shutil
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

    def test_drafts(self):
        # 이미 raw/에 있는 버전의 초안만 알린다. 새 버전과 설정에 없는 앱은 조용하다
        code, out = run({D + RAW_NAME: "x", D + "A-001-스플래시-기획-v0.0.2.md": "x",
                         "drafts/other/A-001_스플래시/" + RAW_NAME: "x"})
        self.assertEqual((code, out), (0, BASE_OUT + Counter({("SS-21", "경고", D + RAW_NAME): 1})))


if __name__ == "__main__":
    unittest.main()
