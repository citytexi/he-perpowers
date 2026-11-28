"""screen-spec diff 명령: JSON 산출물 쓰기·유지·--check·인자 오류·참고·경고·render와 공존."""
import json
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
sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from lintcase import CLI, DOC2, MODEL_DIR, fixture02, make_repo, with_v010  # noqa: E402
from screen_spec import diff_cmd  # noqa: E402

APP = "build/screens/sample/A-001_스플래시/"
J = APP + "A-001-비교-v0.0.1-v0.1.0.diff.json"
ENV = dict(os.environ, **lintcase.GIT_ISOLATION)
ARGS = ("A-001", "--from", "v0.0.1", "--to", "v0.1.0")


def run_cli(root, command, *args):
    res = subprocess.run(CLI + [command, "--root", str(root), *args], capture_output=True, text=True,
                         encoding="utf-8", env=ENV, check=False)
    return res.returncode, res.stdout.splitlines(), res.stderr


class DiffCmdCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-diff-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp
        self.root, _ = make_repo(Path(tmp) / "r", with_v010())

    def diff(self, *args, root=None):
        code, out, err = run_cli(root or self.root, "diff", *args)
        self.assertEqual(err, "")
        return code, out

    def test_out_stem(self):
        nfd = unicodedata.normalize("NFD", MODEL_DIR + "A-001-스플래시-기획-v0.1.0.screen.yaml")
        self.assertEqual(diff_cmd.out_stem(nfd, "A-001", "v0.0.1", "v0.1.0"), J[:-len(".diff.json")])

    def test_writes_json_then_keeps(self):
        code, out = self.diff(*ARGS)
        self.assertEqual(code, 0, out)
        self.assertIn(["생성", J], [l.split("\t")[:2] for l in out])
        data = json.loads((self.root / J).read_text("utf-8"))
        self.assertEqual(data["format"], "screen-spec-diff")
        code, out = self.diff(*ARGS)
        self.assertEqual(code, 0)
        self.assertTrue(any(l.startswith("유지\t" + J) for l in out), out)

    def test_check_reports_needed(self):
        code, out = self.diff(*ARGS, "--check")
        self.assertEqual(code, 1)
        self.assertIn("갱신 필요\t" + J, out)
        self.assertFalse((self.root / "build").exists())
        self.diff(*ARGS)
        code, out = self.diff(*ARGS, "--check")
        self.assertEqual(code, 0)

    def test_bad_args(self):
        cases = [("A-009", "--from", "v0.0.1", "--to", "v0.1.0"),
                 ("A-001", "--from", "v0.0.1", "--to", "v0.9.0"),
                 ("A-001", "--from", "v0.0.1", "--to", "1.0"),
                 ("A-001", "--from", "v0.1.0", "--to", "v0.0.1"),
                 ("A-001", "--from", "v0.1.0", "--to", "v0.1.0")]
        for args in cases:
            code, out = self.diff(*args)
            self.assertEqual(code, 1, args)
            self.assertTrue(any(l.startswith("오류\t") for l in out), (args, out))
            self.assertFalse((self.root / "build").exists(), args)

    def test_unexplained_is_note(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        self.assertEqual(doc.count("~logo, "), 1)
        root, _ = make_repo(Path(self.tmp) / "u", with_v010({DOC2: doc.replace("~logo, ", "")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        self.assertIn("참고\t" + J + "\t이유 없는 변경 1건", out)

    def test_unreadable_history_warns(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        root, _ = make_repo(Path(self.tmp) / "w", with_v010({DOC2: doc.replace("## 개정 이력", "## 개정")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(l.startswith("경고\t" + DOC2 + "\t") for l in out), out)
        self.assertTrue((root / J).exists())

    def test_unreadable_open_items_no_warning(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        self.assertEqual(doc.count("## 미확정 사항"), 1)
        root, _ = make_repo(Path(self.tmp) / "o", with_v010({DOC2: doc.replace("## 미확정 사항", "## 미정")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        self.assertFalse(any(l.startswith("경고\t") for l in out), out)
        self.assertTrue((root / J).exists())

    def test_non_error_model_issue_still_writes(self):
        from screen_spec.lint import ss_model
        from screen_spec.lint.core import Issue
        real = ss_model.check
        rel = MODEL_DIR + "A-001-스플래시-기획-v0.1.0.screen.yaml"
        fake = lambda ctx: [*real(ctx), Issue("SS-09", "경고", rel, "비오류 시험")]
        ss_model.check = fake
        try:
            lines, code = diff_cmd.run(self.root, "A-001", "v0.0.1", "v0.1.0", False)
        finally:
            ss_model.check = real
        self.assertEqual(code, 0, lines)
        self.assertTrue(any(l.startswith("SS-09\t경고\t") for l in lines), lines)
        self.assertTrue((self.root / J).exists())

    def test_render_keeps_diff_outputs(self):
        self.diff(*ARGS)
        code, out, _ = run_cli(self.root, "render")
        self.assertEqual(code, 0, out)
        self.assertTrue((self.root / J).exists())
        self.assertFalse(any(l.startswith("삭제\t") for l in out), out)

    def test_diff_keeps_render_outputs(self):
        run_cli(self.root, "render")
        base = self.root / "build/screens"
        before = {p.relative_to(base).as_posix(): p.read_bytes() for p in base.rglob("*") if p.is_file()}
        self.diff(*ARGS)
        for rel, data in before.items():
            self.assertEqual((base / rel).read_bytes(), data, rel)

    def test_nfd_folder_output_nfc(self):
        nfc = self.root / "raw/sample/A-001_스플래시"
        nfd = self.root / ("raw/sample/" + unicodedata.normalize("NFD", "A-001_스플래시"))
        os.rename(nfc, nfd)
        if not any(unicodedata.normalize("NFD", p.name) == p.name for p in (self.root / "raw/sample").iterdir()):
            self.skipTest("파일 시스템이 NFD 이름을 정규화한다")
        code, out = self.diff(*ARGS)
        self.assertEqual(code, 0, out)
        for l in out:
            self.assertEqual(l, unicodedata.normalize("NFC", l))
        self.assertIn(["생성", J], [l.split("\t")[:2] for l in out])
        run_cli(self.root, "render")
        self.assertTrue((self.root / J).exists())

    def test_invalid_model_reports_issue(self):
        bad = fixture02("kind: offline", "kind: ofline")
        root, _ = make_repo(Path(self.tmp) / "b", with_v010({bad[0]: bad[1]}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith(("SS-09\t", "SS-10\t")) for l in out), out)
        self.assertFalse((root / "build").exists())


if __name__ == "__main__":
    unittest.main()
