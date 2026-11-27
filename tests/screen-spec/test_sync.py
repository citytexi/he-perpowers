"""screen-spec sync 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from screen_spec import compat, fsutil, init_cmd, manifest, sync_cmd, wikigen  # noqa: E402

CLI = [sys.executable, str(PLUGIN / "bin" / "screen-spec")]
MAN = manifest.MANIFEST
CONV = "wiki/conventions.md"
CFG = compat.CONFIG_FILE
SOURCE = "wiki/templates/source.md"
OLD = "wiki/templates/old.md"
GENERATED = sorted(wikigen.generate(wikigen.WikiSettings()))


def snapshot(root):
    """경로 → 내용 해시. .git 은 뺀다. 심볼릭 링크는 링크 대상 문자열로 본다."""
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if ".git" in rel.parts:
            continue
        if p.is_symlink():
            out[rel.as_posix()] = "link:" + os.readlink(p)
        elif p.is_file():
            out[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def git(root, *args):
    # 사용자 git 설정과 훅이 끼어들지 않게 한다
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                   check=True, capture_output=True, env=lintcase._ENV)


def kinds(lines):
    """출력 줄을 (종류, 경로) 다중집합으로 바꾼다."""
    return Counter(tuple(line.split("\t")[:2]) for line in lines)


class SyncTest(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q")
        init_cmd.run(self.root, "sample", ["A"], base_ref="origin/develop")
        self.fresh()

    def tearDown(self):
        self.tmp.cleanup()

    def fresh(self):
        """생성 파일과 목록 파일을 모두 지운다. init이 생성 파일을 만들게 된 뒤에도 같은 출발점이 된다."""
        for rel in GENERATED + [MAN]:
            p = self.root / rel
            if os.path.lexists(p):
                p.unlink()
        templates = self.root / "wiki" / "templates"
        if templates.is_dir() and not templates.is_symlink() and not any(templates.iterdir()):
            templates.rmdir()

    def sync(self, **kw):
        return sync_cmd.run(self.root, **kw)

    def read(self, rel):
        return (self.root / rel).read_bytes()

    def write(self, rel, data):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def config(self, old, new):
        p = self.root / CFG
        text = p.read_text(encoding="utf-8")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new), encoding="utf-8")

    def man(self):
        return manifest.load(self.root)

    def save_man(self, m):
        self.write(MAN, manifest.dumps(m))

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "c")

    def assertNoWrites(self, before):
        self.assertEqual(snapshot(self.root), before)

    # 행 2
    def test_row2_creates_all(self):
        out, err = self.sync()
        expected = Counter({("생성", rel): 1 for rel in GENERATED})
        expected[("생성", MAN)] = 1
        self.assertEqual(kinds(out), expected)
        self.assertEqual(err, [])
        for line in out:
            self.assertEqual(len(line.split("\t")), 3, line)
        gen = wikigen.generate(wikigen.WikiSettings())
        m = self.man()
        version = compat.plugin_version()
        for rel, data in gen.items():
            self.assertEqual(self.read(rel), data)
            self.assertEqual(m.files[rel]["sha256"], manifest.lf_sha256(data))
            self.assertEqual(m.files[rel]["plugin_version"], version)
        self.assertEqual(m.files[CONV]["config_sha256"], wikigen.fingerprint(wikigen.WikiSettings()))
        self.assertNotIn("config_sha256", m.files[SOURCE])
        self.assertEqual(self.read(MAN).decode("utf-8"), manifest.dumps(m))
        before = snapshot(self.root)
        self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)

    def test_dry_run(self):
        before = snapshot(self.root)
        out, _ = self.sync(dry_run=True)
        self.assertNoWrites(before)
        self.assertFalse((self.root / "wiki/templates").exists())
        real, _ = self.sync()
        self.assertEqual(kinds(out), kinds(real))

    # 행 0
    def test_row0_newer_manifest_version(self):
        self.sync()
        self.config_man_version(2)
        before = snapshot(self.root)
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", MAN): 1}))
        self.assertNoWrites(before)
        self.assertEqual(self.cli()[0], 1)

    def test_row0_newer_manifest_other_shape(self):
        self.sync()
        self.write(MAN, f"{manifest.HEADER}\nmanifest_version: 2\nfiles: []\n")
        before = snapshot(self.root)
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", MAN): 1}))
        self.assertIn("플러그인 업데이트 필요", out[0])
        self.assertNoWrites(before)

    def config_man_version(self, n):
        p = self.root / MAN
        p.write_text(p.read_text(encoding="utf-8").replace("manifest_version: 1", f"manifest_version: {n}"),
                     encoding="utf-8")

    def cli(self, *args):
        proc = subprocess.run(CLI + ["sync", "--root", str(self.root), *args], capture_output=True, text=True,
                              encoding="utf-8")
        return proc.returncode, proc.stdout, proc.stderr

    # 행 1
    def test_row1_newer_plugin_version(self):
        self.sync()
        m = self.man()
        m.files[SOURCE]["plugin_version"] = "99.0.0"
        self.save_man(m)
        self.write(SOURCE, "사람이 고침\n")
        self.config("private_pages: false", "private_pages: true")
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out)[("오류", SOURCE)], 1)
        self.assertEqual(kinds(out)[("갱신", CONV)], 1)
        self.assertEqual(self.read(SOURCE), "사람이 고침\n".encode())
        self.assertEqual(self.man().files[SOURCE]["plugin_version"], "99.0.0")

    def test_row1_even_when_content_matches(self):
        self.sync()
        m = self.man()
        m.files[SOURCE]["plugin_version"] = "99.0.0"
        self.save_man(m)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))

    # 행 3
    def test_row3_registers_when_manifest_missing(self):
        self.sync()
        (self.root / MAN).unlink()
        before = {rel: self.read(rel) for rel in GENERATED}
        out, _ = self.sync()
        expected = Counter({("등록", rel): 1 for rel in GENERATED})
        expected[("생성", MAN)] = 1
        self.assertEqual(kinds(out), expected)
        self.assertEqual({rel: self.read(rel) for rel in GENERATED}, before)
        self.assertEqual(set(self.man().files), set(GENERATED))

    def test_row3_fingerprint_mismatch(self):
        self.sync()
        m = self.man()
        m.files[CONV]["config_sha256"] = "0" * 64
        self.save_man(m)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("등록", CONV): 1}))
        self.assertEqual(self.man().files[CONV]["config_sha256"], wikigen.fingerprint(wikigen.WikiSettings()))

    def test_row3_old_version_only_is_kept(self):
        """해시와 지문이 맞으면 버전이 옛것이어도 항목을 바꾸지 않는다(계획 결정 6)."""
        self.sync()
        m = self.man()
        m.files[SOURCE]["plugin_version"] = "0.0.1"
        self.save_man(m)
        before = snapshot(self.root)
        self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)

    def test_row3_keeps_unknown_entry_keys(self):
        self.sync()
        m = self.man()
        m.files[CONV]["config_sha256"] = "0" * 64
        m.files[CONV]["future"] = "x"
        self.save_man(m)
        self.sync()
        self.assertEqual(self.man().files[CONV]["future"], "x")

    # 행 4
    def test_row4_config_change_updates(self):
        self.sync()
        self.config("private_pages: false", "private_pages: true")
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("갱신", CONV): 1, ("추가", ".gitignore"): 1}))
        self.assertIn("추가\t.gitignore\twiki/personal-private/", out)
        settings = wikigen.WikiSettings(private_pages=True)
        self.assertEqual(self.read(CONV), wikigen.generate(settings)[CONV])
        self.assertEqual(self.man().files[CONV]["config_sha256"], wikigen.fingerprint(settings))
        self.assertTrue(self.read(".gitignore").endswith(b"# screen-spec\nwiki/personal-private/\n"))
        before = snapshot(self.root)
        self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)

    def test_gitignore_not_added_when_already_ignored(self):
        self.sync()
        self.write(".gitignore", "wiki/\n")
        self.config("mask_names: false", "mask_names: true")
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("갱신", CONV): 1}))

    def test_gitignore_added_when_only_partly_ignored(self):
        # 확장자 없는 이름만 무시하는 화이트리스트는 notes.md를 무시하지 않는다. 줄을 더한다
        self.config("mask_names: false", "mask_names: true")
        for ignore in ("wiki/personal-private/*\n!wiki/personal-private/*.*\n",
                       "wiki/personal-private/**/*.md\n"):
            with self.subTest(ignore=ignore):
                self.fresh()
                self.write(".gitignore", ignore)
                out, _ = self.sync()
                self.assertEqual(kinds(out)[("추가", ".gitignore")], 1)

    # 행 5
    def edit_conv_and_commit(self):
        self.sync()
        self.write(CONV, self.read(CONV) + "사람이 더한 줄\n".encode())
        self.commit()

    def test_row5_edited_refused(self):
        self.edit_conv_and_commit()
        self.config("private_pages: false", "private_pages: true")
        before = self.read(CONV)
        out, _ = self.sync()
        self.assertEqual(kinds(out)[("오류", CONV)], 1)
        self.assertEqual(self.read(CONV), before)
        self.assertEqual(self.cli()[0], 1)
        # lint WK-09와 같은 방법을 안내한다
        msg = next(line.split("\t", 2)[2] for line in out if line.startswith(f"오류\t{CONV}\t"))
        self.assertIn(manifest.hand_edited_fix(CONV), msg)

    def test_row5_force_committed(self):
        self.edit_conv_and_commit()
        self.config("private_pages: false", "private_pages: true")
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out)[("갱신", CONV)], 1)
        self.assertNotIn(("오류", CONV), kinds(out))
        self.assertEqual(self.read(CONV), wikigen.generate(wikigen.WikiSettings(private_pages=True))[CONV])

    def test_row5_force_uncommitted(self):
        self.sync()
        self.commit()
        self.write(CONV, self.read(CONV) + "커밋 안 한 줄\n".encode())
        before = self.read(CONV)
        out, err = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", CONV): 1}))
        self.assertTrue(any("커밋 안 한 줄" in line for line in err), err)
        self.assertEqual(self.read(CONV), before)

    def test_row5_force_ignored_or_untracked(self):
        # .gitignore로 무시되거나 추적하지 않는 생성 파일은 커밋된 것이 아니다. 고친 내용을 --force로 덮지 않는다
        for ignore in (True, False):
            with self.subTest(ignore=ignore):
                self.fresh()
                (self.root / ".gitignore").write_text("wiki/templates/\n" if ignore else "", encoding="utf-8")
                self.sync()
                git(self.root, "add", "-A")
                git(self.root, "rm", "-q", "--cached", "--ignore-unmatch", SOURCE)
                git(self.root, "commit", "-q", "--allow-empty", "-m", "c")
                self.write(SOURCE, "손으로 고친 템플릿\n")
                out, err = self.sync(force=True)
                self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))
                self.assertEqual(self.read(SOURCE), "손으로 고친 템플릿\n".encode())
                self.assertTrue(any(SOURCE in line for line in err), err)
                self.assertNotIn("커밋됨", "\n".join(out))

    def test_row5_force_outside_git(self):
        shutil.rmtree(self.root / ".git")
        self.sync()
        self.write(CONV, "고침\n")
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", CONV): 1}))
        self.assertEqual(self.read(CONV), "고침\n".encode())

    def test_row5_force_assume_unchanged(self):
        # git status가 비어도(assume-unchanged·skip-worktree) 작업 트리 내용이 HEAD와 다르면 덮지 않는다
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                self.fresh()
                self.sync()
                git(self.root, "add", "-A")
                git(self.root, "commit", "-q", "--allow-empty", "-m", "c")
                git(self.root, "update-index", flag, CONV)
                self.write(CONV, self.read(CONV) + "숨긴 변경\n".encode())
                before = self.read(CONV)
                out, err = self.sync(force=True)
                self.assertEqual(kinds(out), Counter({("오류", CONV): 1}))
                self.assertEqual(self.read(CONV), before)
                self.assertTrue(any(CONV in line for line in err), err)
                git(self.root, "update-index", flag.replace("--", "--no-"), CONV)

    def test_row5_force_show_untracked_no(self):
        # 사용자 설정 status.showUntrackedFiles=no가 git status를 깨뜨려도 추적하지 않는 파일이라고 알린다
        git(self.root, "config", "status.showUntrackedFiles", "no")
        self.sync()
        git(self.root, "add", "-A")
        git(self.root, "rm", "-q", "--cached", SOURCE)
        git(self.root, "commit", "-q", "-m", "c")
        self.write(SOURCE, "손으로 고친 템플릿\n")
        out, err = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))
        self.assertEqual(self.read(SOURCE), "손으로 고친 템플릿\n".encode())
        self.assertTrue(any("추적하지 않" in line for line in err), err)
        self.assertFalse(any("git 저장소가 아니" in line for line in err), err)

    def test_row5_force_no_head(self):
        # 커밋이 하나도 없으면 되살릴 내용이 없다
        self.sync()
        git(self.root, "add", "-A")
        self.write(CONV, "고침\n")
        out, err = self.sync(force=True)
        self.assertEqual(kinds(out), Counter({("오류", CONV): 1}))
        self.assertEqual(self.read(CONV), "고침\n".encode())

    # 행 6
    def test_row6_user_file(self):
        self.sync()
        m = self.man()
        del m.files[SOURCE]
        self.save_man(m)
        self.write(SOURCE, "사용자 파일\n")
        for force in (False, True):
            with self.subTest(force=force):
                out, _ = self.sync(force=force)
                self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))
                self.assertEqual(self.read(SOURCE), "사용자 파일\n".encode())
                self.assertNotIn(SOURCE, self.man().files)

    # 은퇴
    def retire_setup(self, content):
        self.sync()
        self.write(OLD, content)
        m = self.man()
        m.files[OLD] = {"plugin_version": "0.1.0", "sha256": manifest.lf_sha256(b"old\n")}
        self.save_man(m)

    def test_retired_deleted(self):
        self.retire_setup("old\n")
        with mock.patch.object(wikigen, "retired", return_value=[OLD]):
            out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("삭제", OLD): 1}))
        self.assertFalse((self.root / OLD).exists())
        # 항목은 지우지 않고 묘비로 남긴다(#16)
        self.assertEqual(self.man().files[OLD], {"plugin_version": compat.plugin_version(), "retired": True})
        # 두 번째 실행은 아무것도 바꾸지 않는다
        before = snapshot(self.root)
        with mock.patch.object(wikigen, "retired", return_value=[OLD]):
            self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)

    def test_retired_missing_becomes_tombstone(self):
        self.retire_setup("old\n")
        (self.root / OLD).unlink()
        with mock.patch.object(wikigen, "retired", return_value=[OLD]):
            out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("삭제", OLD): 1}))
        self.assertEqual(self.man().files[OLD], {"plugin_version": compat.plugin_version(), "retired": True})

    def test_tombstone_blocks_older_plugin(self):
        # 더 새 플러그인이 은퇴시킨 파일을 그 파일을 아직 만드는 옛 플러그인이 되살리지 않는다
        self.sync()
        (self.root / SOURCE).unlink()
        m = self.man()
        m.files[SOURCE] = {"plugin_version": "0.9.0", "retired": True}
        self.save_man(m)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))
        self.assertFalse((self.root / SOURCE).exists())
        self.assertEqual(self.man().files[SOURCE], {"plugin_version": "0.9.0", "retired": True})

    def test_tombstone_revived(self):
        # 은퇴했던 경로를 플러그인이 다시 만들면 묘비 표시를 뗀 보통 항목이 된다
        self.sync()
        want = self.man().files[SOURCE]
        (self.root / SOURCE).unlink()
        m = self.man()
        m.files[SOURCE] = {"plugin_version": compat.plugin_version(), "retired": True}
        self.save_man(m)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("생성", SOURCE): 1}))
        self.assertEqual(self.man().files[SOURCE], want)

    def test_tombstone_path_with_user_file(self):
        # 묘비 경로에 있는 파일은 플러그인이 쓴 기록이 없으므로 행 3(내용이 같으면 등록)과 행 6(다르면 사용자 파일)을 따른다
        self.sync()
        want = self.man().files[SOURCE]
        generated = self.read(SOURCE)
        m = self.man()
        m.files[SOURCE] = {"plugin_version": compat.plugin_version(), "retired": True}
        self.save_man(m)
        self.write(SOURCE, "사용자 파일\n")
        for force in (False, True):
            with self.subTest(force=force):
                out, _ = self.sync(force=force)
                self.assertEqual(kinds(out), Counter({("오류", SOURCE): 1}))
                self.assertEqual(self.read(SOURCE), "사용자 파일\n".encode())
        (self.root / SOURCE).write_bytes(generated)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("등록", SOURCE): 1}))
        self.assertEqual(self.man().files[SOURCE], want)

    def test_retired_edited_kept(self):
        self.retire_setup("old 고침\n")
        with mock.patch.object(wikigen, "retired", return_value=[OLD]):
            out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("알림", OLD): 1}))
        self.assertTrue((self.root / OLD).exists())
        self.assertIn(OLD, self.man().files)

    # 모르는 항목
    def test_unknown_entry_kept(self):
        self.sync()
        m = self.man()
        m.files["wiki/future.md"] = {"plugin_version": "0.9.0", "sha256": "b" * 64}
        self.save_man(m)
        before = snapshot(self.root)
        self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)
        self.assertIn("wiki/future.md", self.man().files)

    def test_unknown_entry_kept_when_manifest_rewritten(self):
        self.sync()
        m = self.man()
        m.files["wiki/future.md"] = {"plugin_version": "0.9.0", "sha256": "b" * 64}
        m.extra["future_key"] = {"a": 1}
        self.save_man(m)
        self.config("private_pages: false", "private_pages: true")
        self.sync()
        m = self.man()
        self.assertIn("wiki/future.md", m.files)
        self.assertEqual(m.extra, {"future_key": {"a": 1}})

    # CRLF
    def test_crlf_checkout_no_writes(self):
        self.sync()
        for rel in GENERATED + [MAN]:
            self.write(rel, self.read(rel).replace(b"\n", b"\r\n"))
        before = snapshot(self.root)
        self.assertEqual(self.sync(), ([], []))
        self.assertNoWrites(before)

    # 설정
    def test_config_missing(self):
        (self.root / CFG).unlink()
        before = snapshot(self.root)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", CFG): 1}))
        self.assertIn("screen-spec init", out[0])
        self.assertNoWrites(before)

    def test_config_wiki_type_error(self):
        self.config("impl_paths: []", 'impl_paths: "docs"')
        before = snapshot(self.root)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", CFG): 1}))
        self.assertNoWrites(before)
        code, stdout, stderr = self.cli()
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", stdout + stderr)

    def test_config_impl_path_bad_char(self):
        # YAML 이스케이프로 쓴 홀로 선 서로게이트·줄 구분 문자는 wiki 설정 형식 오류다
        for bad in ('"a\\ud800"', '"a\\u2028b"', '"a\\x85b"'):
            with self.subTest(bad=bad):
                p = self.root / CFG
                text = p.read_text(encoding="utf-8")
                start = text.index("impl_paths:")
                end = text.index("\n", start)
                p.write_text(text[:start] + f"impl_paths: [{bad}]" + text[end:], encoding="utf-8")
                before = snapshot(self.root)
                out, _ = self.sync()
                self.assertEqual(kinds(out), Counter({("오류", CFG): 1}))
                self.assertNoWrites(before)
                code, stdout, stderr = self.cli()
                self.assertEqual(code, 1)
                self.assertNotIn("Traceback", stdout + stderr)

    def test_manifest_corrupt(self):
        self.write(MAN, "files: [\n")
        before = snapshot(self.root)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", MAN): 1}))
        self.assertNoWrites(before)

    def test_manifest_non_string_key(self):
        self.sync()
        self.write(MAN, self.read(MAN).decode("utf-8") + "1: x\n")
        before = snapshot(self.root)
        out, _ = self.sync()
        self.assertEqual(kinds(out), Counter({("오류", MAN): 1}))
        self.assertNoWrites(before)

    # 심볼릭 링크
    def test_symlinked_dir_outside(self):
        outside = Path(self.tmp.name) / "outside"
        outside.mkdir()
        (self.root / "wiki" / "templates").symlink_to(outside, target_is_directory=True)
        out, _ = self.sync()
        under = [rel for rel in GENERATED if rel.startswith("wiki/templates/")]
        self.assertTrue(under)
        for rel in under:
            self.assertEqual(kinds(out)[("오류", rel)], 1, rel)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertEqual(kinds(out)[("생성", CONV)], 1)

    def test_symlinked_dir_inside(self):
        # 저장소 안을 가리키는 폴더 링크(wiki/templates → raw/)도 따라가 쓰지 않는다
        (self.root / "raw").mkdir(exist_ok=True)
        before = sorted(p.name for p in (self.root / "raw").iterdir())
        (self.root / "wiki" / "templates").symlink_to(self.root / "raw", target_is_directory=True)
        out, _ = self.sync()
        under = [rel for rel in GENERATED if rel.startswith("wiki/templates/")]
        for rel in under:
            self.assertEqual(kinds(out)[("오류", rel)], 1, rel)
        self.assertEqual(sorted(p.name for p in (self.root / "raw").iterdir()), before)

    def test_unreadable_entry_version(self):
        # plugin_version을 읽을 수 없는 항목은 더 새것으로 보고 쓰지 않는다. 메시지는 따로 낸다
        self.sync()
        m = self.man()
        m.files[SOURCE]["plugin_version"] = "abc"
        self.save_man(m)
        self.config("private_pages: false", "private_pages: true")
        out, _ = self.sync()
        line, = [l for l in out if l.startswith(f"오류\t{SOURCE}\t")]
        self.assertIn("plugin_version을 읽을 수 없다", line)

    def test_symlinked_file(self):
        self.sync()
        target = self.root / "conv-copy.md"
        target.write_bytes(self.read(CONV))
        (self.root / CONV).unlink()
        (self.root / CONV).symlink_to(target)
        self.config("private_pages: false", "private_pages: true")
        out, _ = self.sync(force=True)
        self.assertEqual(kinds(out)[("오류", CONV)], 1)
        self.assertTrue((self.root / CONV).is_symlink())
        self.assertEqual(target.read_bytes(), wikigen.generate(wikigen.WikiSettings())[CONV])

    def test_cli_ok(self):
        code, stdout, _ = self.cli("--dry-run")
        self.assertEqual(code, 0)
        self.assertIn(f"생성\t{CONV}\t", stdout)
        self.assertFalse((self.root / CONV).exists())


class AppendGitignoreTest(unittest.TestCase):
    def test_keeps_mode_and_content(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / ".gitignore"
            path.write_bytes(b"a/\r\nb/")
            os.chmod(path, 0o640)
            fsutil.append_gitignore(d, ["wiki/personal-private/"])
            self.assertEqual(path.read_bytes(), b"a/\r\nb/\r\n# screen-spec\r\nwiki/personal-private/\r\n")
            self.assertEqual(path.stat().st_mode & 0o777, 0o640)
            self.assertEqual([p.name for p in Path(d).iterdir()], [".gitignore"])


if __name__ == "__main__":
    unittest.main()
