"""screen-spec diff 명령: JSON 산출물 쓰기·유지·--check·인자 오류·참고·경고·render와 공존."""
import json
import os
import shutil
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from lintcase import DOC2, MODEL_DIR, bump, fixture02, make_repo, with_v010  # noqa: E402
from screen_spec import diff_cmd  # noqa: E402
from test_render_cmd import cli, run_main, tree_bytes  # noqa: E402
from test_render_html import external_refs  # noqa: E402

APP = "build/screens/sample/A-001_스플래시/"
J = APP + "A-001-비교-v0.0.1-v0.1.0.diff.json"
H = APP + "A-001-비교-v0.0.1-v0.1.0.diff.html"
ARGS = ("A-001", "--from", "v0.0.1", "--to", "v0.1.0")


class DiffCmdCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-diff-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp
        self.root = self.repo("r", with_v010())

    def repo(self, name, edits):
        """git과 새 화면 지도가 없는 저장소. git이 파일 목록에 주는 영향은 test_nfd_folder_output_nfc가 본다."""
        return make_repo(Path(self.tmp) / name, edits, git=False, map=False)[0]

    def diff(self, *args, root=None):
        code, out, err = run_main("diff", root or self.root, *args)
        self.assertEqual(err, "")
        return code, out

    def test_check_write_keep(self):
        code, out = self.diff(*ARGS, "--check")
        self.assertEqual(code, 1)
        self.assertEqual([l for l in out if l.startswith("갱신 필요\t")], ["갱신 필요\t" + J, "갱신 필요\t" + H])
        self.assertFalse((self.root / "build").exists())
        code, out = self.diff(*ARGS)
        self.assertEqual(code, 0, out)
        self.assertEqual([l.split("\t")[:2] for l in out], [["생성", J], ["생성", H]])
        self.assertEqual(json.loads((self.root / J).read_text("utf-8"))["format"], "screen-spec-diff")
        text = (self.root / H).read_text("utf-8")
        self.assertIn('<meta name="screen-spec-diff" content="', text)
        self.assertNotIn('name="screen-spec-renderer"', text)
        self.assertIn('data-row="before"', text)
        self.assertIn('<body class="device-phone is-compare" data-mode="compare">', text)
        self.assertNotIn('data-mode="inspect"', text)
        self.assertNotIn('class="ss-mode ', text)
        self.assertEqual(external_refs(text), [])
        for args in (ARGS, (*ARGS, "--check")):
            code, out = self.diff(*args)
            self.assertEqual(code, 0)
            self.assertEqual([l.split("\t")[:2] for l in out], [["유지", J], ["유지", H]])

    def test_cli(self):
        """진입점이 인자를 넘기고 종료 코드와 출력을 그대로 내보낸다."""
        code, out, err = cli("diff", self.root, *ARGS)
        self.assertEqual((code, err), (0, ""))
        self.assertIn(["생성", J], [l.split("\t")[:2] for l in out])
        code, out, err = cli("diff", self.root, "A-009", *ARGS[1:])
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(any(l.startswith("오류\t") for l in out), out)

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
        root = self.repo("u", with_v010({DOC2: doc.replace("~logo, ", "")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        self.assertIn("참고\t" + J + "\t이유 없는 변경 1건", out)

    def test_unreadable_history_warns(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        root = self.repo("w", with_v010({DOC2: doc.replace("## 개정 이력", "## 개정")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(l.startswith("경고\t" + DOC2 + "\t") for l in out), out)
        self.assertTrue((root / J).exists())

    def test_missing_from_row_warns_once(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        rows = [l for l in doc.splitlines() if l.startswith("|") and "v0.0.1" in l]
        self.assertEqual(len(rows), 1, rows)
        root = self.repo("m", with_v010({DOC2: doc.replace(rows[0] + "\n", "")}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        warns = [l for l in out if l.startswith("경고\t")]
        self.assertEqual(len(warns), 1, out)
        self.assertTrue(warns[0].startswith("경고\t" + DOC2 + "\t"), warns)
        self.assertIn("개정 이력에 v0.0.1 행이 없다", warns[0])
        self.assertFalse(json.loads((root / J).read_text(encoding="utf-8"))["history"]["available"])

    def test_unreadable_open_items_no_warning(self):
        doc = (self.root / DOC2).read_text(encoding="utf-8")
        self.assertEqual(doc.count("## 미확정 사항"), 1)
        root = self.repo("o", with_v010({DOC2: doc.replace("## 미확정 사항", "## 미정")}))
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
        before = [(self.root / rel).read_bytes() for rel in (J, H)]
        code, out, _ = run_main("render", self.root)
        self.assertEqual(code, 0, out)
        self.assertFalse(any(l.startswith("삭제\t") for l in out), out)
        self.assertEqual([(self.root / rel).read_bytes() for rel in (J, H)], before)

    def test_diff_keeps_render_outputs(self):
        run_main("render", self.root)
        before = tree_bytes(self.root / "build/screens")
        self.assertTrue(before)
        self.diff(*ARGS)
        after = tree_bytes(self.root / "build/screens")
        self.assertEqual({rel: after.get(rel) for rel in before}, before)

    def test_nfd_folder_output_nfc(self):
        root, _ = make_repo(Path(self.tmp) / "nfd", with_v010())
        nfc = root / "raw/sample/A-001_스플래시"
        nfd = root / ("raw/sample/" + unicodedata.normalize("NFD", "A-001_스플래시"))
        os.rename(nfc, nfd)
        if not any(unicodedata.normalize("NFD", p.name) == p.name for p in (root / "raw/sample").iterdir()):
            self.skipTest("파일 시스템이 NFD 이름을 정규화한다")
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 0, out)
        for l in out:
            self.assertEqual(l, unicodedata.normalize("NFC", l))
        self.assertIn(["생성", J], [l.split("\t")[:2] for l in out])
        run_main("render", root)
        self.assertTrue((root / J).exists())

    def test_invalid_model_reports_issue(self):
        bad = fixture02("kind: offline", "kind: ofline")
        root = self.repo("b", with_v010({bad[0]: bad[1]}))
        code, out = self.diff(*ARGS, root=root)
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith(("SS-09\t", "SS-10\t")) for l in out), out)
        self.assertFalse((root / "build").exists())

    def test_non_adjacent_pair(self):
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 로고를 다시 손봄 | `~logo` |", date="2026-11-28",
                     base=with_v010())
        root = self.repo("n", edits)
        code, out = self.diff("A-001", "--from", "v0.0.1", "--to", "v0.1.1", root=root)
        self.assertEqual(code, 0, out)
        stem = APP + "A-001-비교-v0.0.1-v0.1.1"
        self.assertIn(["생성", stem + ".diff.html"], [l.split("\t")[:2] for l in out])
        text = (root / (stem + ".diff.html")).read_text("utf-8")
        self.assertIn('data-version="v0.0.1"', text)
        elements = json.loads((root / (stem + ".diff.json")).read_text("utf-8"))["elements"]
        versions = {r["version"] for e in elements for r in e["reasons"]}
        self.assertTrue({"v0.1.0", "v0.1.1"} <= versions, versions)


if __name__ == "__main__":
    unittest.main()
