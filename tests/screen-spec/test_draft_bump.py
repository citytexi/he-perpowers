"""screen-spec draft bump: 초안 폴더 해석, 부모 raw 버전, 새 버전과 바뀐 ID 계산."""
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
from lintcase import CLI, FIXTURE02, STEM02, make_repo  # noqa: E402

ENV = dict(os.environ, **lintcase.GIT_ISOLATION)
D = "drafts/sample/A-001_스플래시/"
V001_MODEL = (lintcase.EXAMPLE / lintcase.MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")
MODEL_TEXT = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")


def pair(folder, version, model=MODEL_TEXT, doc=DOC_TEXT, sid="A-001", name="스플래시"):
    stem = f"{folder}{sid}-{name}-기획-{version}"
    return {stem + ".md": doc, stem + ".screen.yaml": model}


class DraftBumpCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-bump-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp

    def repo(self, edits):
        self.root, _ = make_repo(Path(self.tmp) / "r", edits, git=False)
        return self.root

    def run_bump(self, arg, root=None):
        res = subprocess.run(CLI + ["draft", "bump", arg, "--root", str(root or self.root)],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, check=False)
        self.assertEqual(res.stderr, "")
        return res.returncode, res.stdout.splitlines()

    def test_first_version_new_screen(self):
        self.repo(pair("drafts/sample/A-002_로그인/", "v0.0.1", sid="A-002", name="로그인"))
        self.assertEqual(self.run_bump("drafts/sample/A-002_로그인/"), (0, ["버전\tv0.0.1", "바뀐 ID\t최초"]))

    def test_revision_from_example(self):
        self.repo(pair(D, "v0.1.0"))
        code, out = self.run_bump("drafts/sample/A-001_스플래시")
        self.assertEqual(code, 0, out)
        self.assertEqual(out[0], "버전\tv0.1.0")
        self.assertTrue(out[1].startswith("바뀐 ID\t+brand-area, +feedback-area, ~check-failed"), out)

    def test_two_versions_error(self):
        self.repo({**pair(D, "v0.1.0"), **pair(D, "v0.2.0")})
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1)
        self.assertRegex(out[0], r"^오류\tdrafts/sample/A-001_스플래시/\t")

    def test_missing_half_error(self):
        self.repo({k: v for k, v in pair(D, "v0.1.0").items() if k.endswith(".md")})
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertRegex(out[0], r"^오류\t")

    def test_ignores_other_files(self):
        self.repo({**pair(D, "v0.1.0"), D + "progress.yaml": "a: 1\n"})
        self.assertEqual(self.run_bump(D)[0], 0)

    def test_not_drafts_path_error(self):
        self.repo(pair(D, "v0.1.0"))
        code, out = self.run_bump("raw/sample/A-001_스플래시/")
        self.assertEqual(code, 1)
        self.assertRegex(out[0], r"^오류\traw/sample/A-001_스플래시/\t")

    def test_missing_folder_error(self):
        self.repo({})
        code, out = self.run_bump("drafts/sample/A-001_스플래시/")
        self.assertEqual(code, 1)
        self.assertRegex(out[0], r"^오류\t")

    def test_unreadable_model_error(self):
        self.repo(pair(D, "v0.1.0", model="a: [\n"))
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertRegex(out[0], r"^오류\t" + D + "A-001-스플래시-기획-v0.1.0.screen.yaml\t")

    def test_unreadable_parent_error(self):
        parent = "raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml"
        self.repo({**pair(D, "v0.1.0"), parent: "a: [\n"})
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertRegex(out[0], r"^오류\t" + parent + "\t")

    def test_draft_schema_01_error(self):
        # 새 모델은 0.2다. 0.1 초안은 bump와 SS-14가 다르게 셀 수 있으므로 거절한다
        self.repo(pair(D, "v0.1.0", model=V001_MODEL))
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + D + "A-001-스플래시-기획-v0.1.0.screen.yaml\tschema_version")

    def test_parent_may_be_schema_01(self):
        self.repo(pair(D, "v0.1.0"))   # 부모는 예시 v0.0.1(0.1)
        self.assertEqual(self.run_bump(D)[0], 0)

    def test_largest_parent_version_wins(self):
        raw = "raw/sample/A-001_스플래시/"
        self.repo({**pair(raw, "v0.1.0"), **pair(D, "v0.2.0")})
        code, out = self.run_bump(D)
        self.assertEqual((code, out), (0, ["버전\tv0.1.1", "바뀐 ID\t없음"]))

    def test_largest_parent_md_only_error(self):
        raw = "raw/sample/A-001_스플래시/"
        md = {k: v for k, v in pair(raw, "v0.2.0").items() if k.endswith(".md")}
        self.repo({**pair(raw, "v0.1.0"), **md, **pair(D, "v0.3.0")})
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + raw + "A-001-스플래시-기획-v0.2.0.md\t")

    def test_draft_already_saved_error(self):
        raw = "raw/sample/A-001_스플래시/"
        self.repo({**pair(raw, "v0.1.0"), **pair(D, "v0.1.0")})
        code, out = self.run_bump(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + D + "\t")

    def test_path_forms(self):
        self.repo(pair(D, "v0.1.0"))
        want = self.run_bump(D)
        self.assertEqual(want[0], 0)
        self.assertEqual(self.run_bump(D.rstrip("/")), want)
        self.assertEqual(self.run_bump(unicodedata.normalize("NFD", D)), want)
        self.assertEqual(self.run_bump(str(self.root.resolve() / D)), want)


if __name__ == "__main__":
    unittest.main()
