"""screen-spec save: 사전 검사와 --check."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
from lintcase import CLI, EXAMPLE, STEM02  # noqa: E402
from test_draft_check import (D, DOC_TEXT, ENV, MODEL_TEXT, pair, one, snapshot)  # noqa: E402

sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from screen_spec import draft_cmd, save_cmd  # noqa: E402

REAL_IDS = ("+brand-area, +feedback-area, ~logo, ~status-message, ~retry-button, ~default, ~loading, "
            "~check-failed, ~offline, ~next")
RAW_DIR = "raw/sample/A-001_스플래시/"
PARENT_SOURCE = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"


class SaveCase(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.mkdtemp(prefix="ss-save-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp

    def repo(self, edits=None):
        self.root, _ = lintcase.make_repo(Path(self.tmp) / "r", pair() if edits is None else edits, git=True)
        return self.root

    def run_cli(self, *args):
        res = subprocess.run(CLI + ["save", D, "--root", str(self.root), *args],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, check=False)
        self.assertEqual(res.stderr, "")
        return res.returncode, res.stdout.splitlines()

    def bump_mock(self, version="v0.1.0", ids=REAL_IDS):
        return mock.patch.object(draft_cmd, "bump", return_value=([f"버전\t{version}", f"바뀐 ID\t{ids}"], 0))

    def test_check_mode_lists_targets(self):
        root = self.repo()
        before = snapshot(root)
        code, out = self.run_cli("--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(out[-2:], [f"생성 예정\t{RAW_DIR}{STEM02}.md", f"생성 예정\t{RAW_DIR}{STEM02}.screen.yaml"])
        self.assertEqual(snapshot(root), before)

    def test_check_errors_stop(self):
        model = one(MODEL_TEXT, "description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n        visible_in: [check-failed, offline]",
                    "description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n        visible_in: [check-failed, nowhere]")
        self.repo(pair(model=model))
        code, out = self.run_cli("--check")
        self.assertEqual(code, 1, out)
        self.assertTrue([ln for ln in out if ln.startswith("SS-22\t오류")], out)
        self.assertFalse([ln for ln in out if ln.startswith("생성 예정")], out)

    def test_version_mismatch_refused(self):
        root = self.repo()
        with self.bump_mock("v0.2.0", "~logo"):
            out, code = save_cmd.save(root, D, True)
        self.assertEqual(code, 1)
        self.assertEqual(out[-1], f"오류\t{D}\t초안 버전이 draft bump와 다르다(초안 v0.1.0, draft bump v0.2.0)")

    def test_changed_ids_mismatch_refused(self):
        root = self.repo()
        with self.bump_mock(ids=REAL_IDS.replace(", ~logo", "")):
            out, code = save_cmd.save(root, D, True)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], rf"^오류\t{re.escape(D + STEM02)}\.md\t개정 이력 마지막 행의 바뀐 ID가 draft bump")

    def test_changed_ids_compared_as_set(self):
        root = self.repo()
        with self.bump_mock(ids=", ".join(reversed(REAL_IDS.split(", ")))):
            out, code = save_cmd.save(root, D, True)
        self.assertEqual(code, 0, out)

    def test_parent_not_ingested_refused(self):
        root = self.repo({**pair(), PARENT_SOURCE: None})
        out, code = save_cmd.save(root, D, False)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], r"^오류\traw/sample/A-001_스플래시/A-001-스플래시-기획-v0\.0\.1\.md\t부모 v0\.0\.1이 정리되지 않았다")

    def test_check_mode_runs_all_checks(self):
        self.repo({**pair(), PARENT_SOURCE: None})
        code, out = self.run_cli("--check")
        self.assertEqual(code, 1, out)
        self.assertRegex(out[-1], r"^오류\t.*부모 v0\.0\.1이 정리되지 않았다")
        self.assertFalse([ln for ln in out if ln.startswith("생성 예정")], out)

    def test_existing_raw_file_refused(self):
        root = self.repo()
        raw = root / RAW_DIR / (STEM02 + ".md")
        # check·bump의 저장 여부 검사를 통과시켜 그 사이에 생긴 파일 상황을 만든다
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), self.bump_mock():
            raw.write_text("x", encoding="utf-8")
            out, code = save_cmd.save(root, D, True)
        self.assertEqual(code, 1)
        self.assertEqual(out[-1], f"오류\t{RAW_DIR}{STEM02}.md\t이미 있다. raw/는 덮어쓰지 않는다")

    def test_dangling_link_refused(self):
        root = self.repo()
        link = root / RAW_DIR / (STEM02 + ".screen.yaml")
        link.symlink_to(root / "nowhere")
        # check·bump의 저장 여부 검사를 통과시켜 그 사이에 생긴 파일 상황을 만든다
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), self.bump_mock():
            out, code = save_cmd.save(root, D, True)
        self.assertEqual(code, 1)
        self.assertEqual(out[-1], f"오류\t{RAW_DIR}{STEM02}.screen.yaml\t이미 있다. raw/는 덮어쓰지 않는다")

    def test_claimed_ids(self):
        self.assertEqual(save_cmd.claimed_ids(DOC_TEXT), frozenset(REAL_IDS.split(", ")))
        self.assertIsNone(save_cmd.claimed_ids("# 표 없음\n"))

    def test_draft_error(self):
        root = self.repo()
        code, out = self.run_cli_for("drafts/sample/A-009_없음/")
        self.assertEqual(code, 1)
        self.assertTrue(out[0].startswith("오류\tdrafts/sample/A-009_없음/\t"), out)

    def run_cli_for(self, folder):
        res = subprocess.run(CLI + ["save", folder, "--root", str(self.root)],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, check=False)
        return res.returncode, res.stdout.splitlines()


if __name__ == "__main__":
    unittest.main()
