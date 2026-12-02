"""screen-spec save: 사전 검사와 --check, 쓰기·되돌리기·초안 지우기."""
import os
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
from test_draft_check import (D, DOC_TEXT, ENV, H_DIR, H_DOC, H_MODEL, H_STEM, MAP_FIXTURE, MODEL_TEXT,  # noqa: E402
                              pair, one, snapshot)

sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from screen_spec import draft_cmd, fsutil, save_cmd  # noqa: E402

REAL_IDS = ("+brand-area, +feedback-area, ~logo, ~status-message, ~retry-button, ~default, ~loading, "
            "~check-failed, ~offline, ~next")
RAW_DIR = "raw/sample/A-001_스플래시/"
PARENT_SOURCE = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
H_RAW = "raw/shop/H-001_홈/"
REAL_UNLINK = os.unlink
LINT_IDS = ("SS-", "WK-", "SM-", "DS-")


def nth_fails(n, exc):
    """n번째 create 호출에서 exc를 올리고 나머지는 진짜 create를 부르는 side_effect."""
    calls = []
    real = save_cmd.create   # patch가 걸리기 전에 부른다

    def fake(path, data):
        calls.append(path)
        if len(calls) == n:
            raise exc
        return real(path, data)
    return fake


def not_lint(out):
    return [ln for ln in out if not ln.split("\t")[0].startswith(LINT_IDS)]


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

    # --- 쓰기 ---

    def h_repo(self, edits=None):
        files = {H_DIR + H_STEM + ".md": H_DOC, H_DIR + H_STEM + ".screen.yaml": H_MODEL}
        self.root, _ = lintcase.make_repo(Path(self.tmp) / "r", {**files, **(edits or {})}, git=True, src=MAP_FIXTURE)
        return self.root

    def test_save_writes_pair_and_removes_draft(self):
        root = self.repo({**pair(), D + "progress.yaml": "step: 9\n"})
        code, out = self.run_cli()
        self.assertEqual(code, 0, out)
        self.assertEqual(not_lint(out), [
            f"생성\t{RAW_DIR}{STEM02}.md",
            f"생성\t{RAW_DIR}{STEM02}.screen.yaml",
            f"삭제\t{D}{STEM02}.md", f"삭제\t{D}{STEM02}.screen.yaml",
            f"삭제\t{D}progress.yaml", f"삭제\t{D}"])
        self.assertEqual((root / RAW_DIR / (STEM02 + ".md")).read_text(encoding="utf-8"), DOC_TEXT)
        self.assertEqual((root / RAW_DIR / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8"), MODEL_TEXT)
        self.assertFalse((root / D).exists())
        self.assertTrue((root / "drafts/sample").is_dir())

    def test_save_lists_files_once(self):
        # check·bump·parent_of가 같은 lint 파일 목록을 쓴다. 검사 중 실제 트리는 바뀌지 않으므로 한 번만 계산한다
        root = self.repo()
        from screen_spec import draft_folder
        real = draft_folder.lint_core._collect
        here = []

        def counted(ctx):
            if Path(ctx.root).resolve() == Path(root).resolve():   # check가 lint를 돌리는 사본은 세지 않는다
                here.append(ctx.root)
            return real(ctx)
        with mock.patch.object(draft_folder.lint_core, "_collect", counted):
            draft, lines = save_cmd.preflight(root, D)
            draft_folder.listed_files(root)   # 사전 검사 밖에서는 다시 계산한다
        self.assertIsNotNone(draft, lines)
        self.assertEqual(len(here), 2)   # 사전 검사 1번 + 밖 1번

    def test_saved_tree_passes_lint(self):
        root = self.repo()
        draft = draft_cmd.load_draft(root, D)
        out, code = save_cmd.save(root, D)
        self.assertEqual(code, 0, out)
        # ingest를 흉내 낸다: draft check의 overlay와 같은 모양으로 sources 페이지 두 개를 고친다
        stem = draft.md[:-len(".md")]
        parent_stem = "A-001-스플래시-기획-v0.0.1"
        page = root / PARENT_SOURCE
        page.write_text(draft_cmd._supersede(page.read_text(encoding="utf-8"), stem), encoding="utf-8")
        (root / draft_cmd.SOURCES / (stem + ".md")).write_text(draft_cmd._source_page(draft, parent_stem),
                                                               encoding="utf-8")
        _code, found = lintcase.lint(root, None, rules=("SS-",))
        self.assertFalse([k for k in found if k[1] == "오류"], found)

    def test_new_screen_creates_folder(self):
        root = self.h_repo()
        self.assertFalse((root / H_RAW).exists())
        out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 0, out)
        self.assertEqual(not_lint(out)[:2], [f"생성\t{H_RAW}{H_STEM}.md", f"생성\t{H_RAW}{H_STEM}.screen.yaml"])
        self.assertEqual((root / H_RAW / (H_STEM + ".md")).read_text(encoding="utf-8"), H_DOC)
        self.assertEqual((root / H_RAW / (H_STEM + ".screen.yaml")).read_text(encoding="utf-8"), H_MODEL)
        self.assertFalse((root / H_DIR).exists())

    def test_second_write_fails_rolls_back(self):
        root = self.h_repo()
        with mock.patch.object(save_cmd, "create", side_effect=nth_fails(2, OSError("disk full"))):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], r"^오류\traw/shop/H-001_홈/H-001-홈-기획-v0\.0\.1\.screen\.yaml\t쓰지 못했다: OSError: disk full$")
        self.assertFalse([ln for ln in out if ln.startswith(("생성\t", "삭제\t"))], out)
        self.assertFalse((root / H_RAW).exists())
        self.assertTrue((root / "raw/shop").is_dir())
        self.assertTrue((root / H_DIR / (H_STEM + ".md")).is_file())   # 초안은 그대로
        self.assertTrue((root / H_DIR / (H_STEM + ".screen.yaml")).is_file())

    def test_raw_dirs_created_and_rolled_back(self):
        # raw/<앱>/도 없던 경우: 이번에 만든 raw/shop/까지 되돌린다. raw/는 원래 있었으므로 남는다
        root = self.h_repo()
        shutil.rmtree(root / "raw/shop")
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), \
                mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.0.1", "바뀐 ID\t" + ", ".join(
                    sorted(save_cmd.claimed_ids(H_DOC)))], 0)), \
                mock.patch.object(save_cmd, "create", side_effect=nth_fails(1, OSError("disk full"))):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1, out)
        self.assertFalse((root / "raw/shop").exists())
        self.assertTrue((root / "raw").is_dir())

    def test_rollback_keeps_existing_folder(self):
        root = self.repo()
        before = snapshot(root / RAW_DIR)
        with mock.patch.object(save_cmd, "create", side_effect=nth_fails(2, OSError("disk full"))):
            out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], rf"^오류\t{re.escape(RAW_DIR + STEM02)}\.screen\.yaml\t쓰지 못했다: ")
        self.assertEqual(snapshot(root / RAW_DIR), before)
        self.assertTrue((root / D / (STEM02 + ".md")).is_file())

    def test_first_write_exists_refused(self):
        root = self.repo()
        before = snapshot(root / "raw")
        with mock.patch.object(save_cmd, "create", side_effect=FileExistsError(17, "File exists")):
            out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], rf"^오류\t{re.escape(RAW_DIR + STEM02)}\.md\t쓰지 못했다: FileExistsError: ")
        self.assertEqual(snapshot(root / "raw"), before)
        self.assertTrue((root / D / (STEM02 + ".md")).is_file())

    def test_create_refuses_existing_and_removes_partial(self):
        target = Path(self.tmp) / "x.md"
        target.write_bytes(b"old")
        with self.assertRaises(FileExistsError):
            save_cmd.create(target, b"new")
        self.assertEqual(target.read_bytes(), b"old")
        fresh = Path(self.tmp) / "y.md"
        with mock.patch("os.fdopen", side_effect=OSError("boom")), self.assertRaises(OSError):
            save_cmd.create(fresh, b"data")
        self.assertFalse(fresh.exists())

    def test_symlinked_raw_dir_refused(self):
        root = self.h_repo()
        elsewhere = Path(self.tmp) / "elsewhere"
        elsewhere.mkdir()
        shutil.rmtree(root / "raw/shop")
        (root / "raw/shop").symlink_to(elsewhere, target_is_directory=True)
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), \
                mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.0.1", "바뀐 ID\t" + ", ".join(
                    sorted(save_cmd.claimed_ids(H_DOC)))], 0)):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1, out)
        self.assertEqual(out[-1], "오류\traw/shop/\t심볼릭 링크다")
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.assertTrue((root / H_DIR / (H_STEM + ".md")).is_file())

    def test_unknown_file_keeps_folder(self):
        root = self.repo({**pair(), D + "메모.txt": "메모\n"})
        out, code = save_cmd.save(root, D)
        self.assertEqual(code, 0, out)
        self.assertNotIn(f"삭제\t{D}", out)
        self.assertEqual(not_lint(out)[-2:], [f"삭제\t{D}{STEM02}.md", f"삭제\t{D}{STEM02}.screen.yaml"])
        self.assertTrue((root / D / "메모.txt").is_file())
        self.assertTrue((root / RAW_DIR / (STEM02 + ".md")).is_file())

    def test_draft_delete_failure_reported(self):
        root = self.repo()

        def fake_unlink(path, *a, **kw):
            p = Path(path)
            if p.name == STEM02 + ".md" and p.parent.parent.name == "sample" and p.parent.parent.parent.name == "drafts":
                raise PermissionError(13, "Permission denied")
            return REAL_UNLINK(path, *a, **kw)
        with mock.patch("os.unlink", side_effect=fake_unlink):
            out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1, out)
        self.assertTrue((root / RAW_DIR / (STEM02 + ".md")).is_file())
        self.assertTrue((root / RAW_DIR / (STEM02 + ".screen.yaml")).is_file())
        errors = [ln for ln in out if ln.startswith("오류\t")]
        self.assertEqual(len(errors), 1, out)
        self.assertRegex(errors[0], rf"^오류\t{re.escape(D + STEM02)}\.md\t지우지 못했다: PermissionError: .*"
                                    r"raw/에는 저장됐다\. 이 파일은 직접 지운다$")
        self.assertIn(f"삭제\t{D}{STEM02}.screen.yaml", out)
        self.assertNotIn(f"삭제\t{D}", out)
        self.assertTrue((root / D / (STEM02 + ".md")).is_file())
        # 다시 save하면 거부한다. 남은 초안 문서만으로는 한 쌍이 아니고, raw/는 그대로다
        before = snapshot(root / "raw")
        out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1)
        self.assertRegex(out[-1], rf"^오류\t{re.escape(D)}\t.*한 쌍이어야 한다")
        self.assertEqual(snapshot(root / "raw"), before)

    def h_bumps(self):
        return mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.0.1", "바뀐 ID\t" + ", ".join(
            sorted(save_cmd.claimed_ids(H_DOC)))], 0))

    def test_keyboard_interrupt_rolls_back(self):
        root = self.h_repo()
        before = snapshot(root / "raw")
        with mock.patch.object(save_cmd, "create", side_effect=nth_fails(2, KeyboardInterrupt())), \
                self.assertRaises(KeyboardInterrupt):
            save_cmd.save(root, H_DIR)
        self.assertEqual(snapshot(root / "raw"), before)
        self.assertFalse((root / H_RAW).exists())
        self.assertTrue((root / H_DIR / (H_STEM + ".md")).is_file())

    def test_rollback_failure_reported(self):
        root = self.h_repo()
        first = root / H_RAW / (H_STEM + ".md")

        def fake_unlink(path, *a, **kw):
            if Path(path) == first:
                raise PermissionError(13, "Permission denied")
            return REAL_UNLINK(path, *a, **kw)
        with mock.patch.object(save_cmd, "create", side_effect=nth_fails(2, OSError("disk full"))), \
                mock.patch("os.unlink", side_effect=fake_unlink):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1, out)
        self.assertIn(f"오류\t{H_RAW}{H_STEM}.md\t되돌리지 못했다: PermissionError: [Errno 13] Permission denied", out)
        self.assertRegex(out[-1], r"쓰지 못했다: OSError: disk full$")
        self.assertTrue(first.is_file())   # 지우지 못한 파일과 그 폴더는 남는다

    def test_ensure_dirs_refuses_symlink_without_bad_parent(self):
        root = self.h_repo()
        elsewhere = Path(self.tmp) / "elsewhere"
        elsewhere.mkdir()
        shutil.rmtree(root / "raw/shop")
        (root / "raw/shop").symlink_to(elsewhere, target_is_directory=True)
        with mock.patch.object(fsutil, "bad_parent", return_value=None), self.h_bumps(), \
                mock.patch.object(draft_cmd, "check", return_value=([], 0)):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1, out)
        self.assertEqual(out[-1], "오류\traw/shop/\t심볼릭 링크다")
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_symlinked_draft_folder_not_rmdir(self):
        root = self.h_repo()
        real_dir = Path(self.tmp) / "realdraft"
        shutil.move(str(root / H_DIR.rstrip("/")), real_dir)
        (root / H_DIR.rstrip("/")).symlink_to(real_dir, target_is_directory=True)
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), self.h_bumps():
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 0, out)
        self.assertTrue((root / H_RAW / (H_STEM + ".md")).is_file())
        self.assertNotIn(f"삭제\t{H_DIR}", out)
        self.assertFalse([ln for ln in out if ln.startswith("오류\t")], out)
        self.assertTrue((root / H_DIR.rstrip("/")).is_symlink())

    def test_draft_changed_during_check_refused(self):
        # bump 뒤 모델이 바뀌면 preflight는 못 잡는다. _write의 전후 비교만 잡는다
        root = self.repo()
        real_bump = draft_cmd.bump

        def bump_then_edit(r, a):
            out = real_bump(r, a)
            with open(root / D / (STEM02 + ".screen.yaml"), "a", encoding="utf-8") as f:
                f.write("# 바뀜\n")
            return out
        before = snapshot(root / "raw")
        with mock.patch.object(draft_cmd, "bump", side_effect=bump_then_edit):
            out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1, out)
        self.assertEqual(out[-1], f"오류\t{D}\t초안이 검사 중 바뀌었다. 다시 저장한다")
        self.assertEqual(snapshot(root / "raw"), before)
        self.assertTrue((root / D / (STEM02 + ".md")).is_file())
        self.assertTrue((root / D / (STEM02 + ".screen.yaml")).is_file())

    def test_mkdir_failure_names_folder(self):
        root = self.h_repo()
        shutil.rmtree(root / "raw/shop")
        with mock.patch.object(draft_cmd, "check", return_value=([], 0)), \
                mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.0.1", "바뀐 ID\t" + ", ".join(
                    sorted(save_cmd.claimed_ids(H_DOC)))], 0)), \
                mock.patch.object(Path, "mkdir", side_effect=PermissionError(13, "Permission denied")):
            out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1, out)
        self.assertRegex(out[-1], r"^오류\traw/shop/\t폴더를 만들지 못했다: PermissionError")
        self.assertFalse((root / "raw/shop").exists())

    def test_read_failure_at_write_reported(self):
        root = self.repo()
        real_read = save_cmd._read_one
        calls = []

        def flaky(r, src):
            calls.append(src)
            if len(calls) > 2:   # 처음 두 번은 save 앞의 스냅숏
                raise PermissionError(13, "Permission denied")
            return real_read(r, src)
        before = snapshot(root / "raw")
        with mock.patch.object(save_cmd, "_read_one", side_effect=flaky):
            out, code = save_cmd.save(root, D)
        self.assertEqual(code, 1, out)
        self.assertRegex(out[-1], r"^오류\t" + re.escape(D) + r"[^\t]+\t읽지 못했다: PermissionError")
        self.assertEqual(snapshot(root / "raw"), before)

    def run_cli_for(self, folder):
        res = subprocess.run(CLI + ["save", folder, "--root", str(self.root)],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, check=False)
        return res.returncode, res.stdout.splitlines()


if __name__ == "__main__":
    unittest.main()
