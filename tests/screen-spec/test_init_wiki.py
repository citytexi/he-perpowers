"""init의 위키 소유 파일·생성 파일·목록 파일 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import hashlib
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import os  # noqa: E402

import lintcase  # noqa: E402
from screen_spec import compat, fsutil, init_cmd, lint, manifest, sync_cmd, wikigen  # noqa: E402

CFG = compat.CONFIG_FILE
MAN = manifest.MANIFEST
CONV = "wiki/conventions.md"
SCREEN = "wiki/templates/screen.md"
PRIVATE = wikigen.PRIVATE_DIR
OWNED = [
    "raw/.gitkeep",
    "wiki/concepts/.gitkeep",
    "wiki/conventions.local.md",
    "wiki/entities/.gitkeep",
    "wiki/index.md",
    "wiki/log.md",
    "wiki/overview.md",
    "wiki/sources/.gitkeep",
    "wiki/synthesis/open-questions.md",
]
OWNED_MD = [r for r in OWNED if r.endswith(".md")]


def snapshot(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


class InitWikiTest(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, **kw):
        args = dict(app="sample", prefixes=["A", "H"], base_ref="origin/develop")
        args.update(kw)
        return init_cmd.run(self.root, **args)

    def read(self, rel):
        return (self.root / rel).read_bytes()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def config(self, **kw):
        args = dict(app="sample", prefixes=["A", "H"], base_ref="origin/develop", commit_build=False,
                    private_pages=False, mask_names=False, impl_paths=[])
        args.update(kw)
        self.write(CFG, init_cmd.config_text(**args))

    def test_creates_owned_generated_manifest(self):
        lines = self.init()
        generated = wikigen.generate(wikigen.WikiSettings())
        for rel in OWNED:
            self.assertTrue((self.root / rel).is_file(), rel)
            self.assertIn(f"생성\t{rel}", lines)
        for rel, data in generated.items():
            self.assertEqual(self.read(rel), data, rel)
            self.assertIn(f"생성\t{rel}", lines)
        self.assertIn(f"생성\t{MAN}", lines)
        man = manifest.load(self.root)
        self.assertEqual(set(man.files), set(generated))
        version = compat.plugin_version()
        for rel, entry in man.files.items():
            self.assertEqual(entry["sha256"], hashlib.sha256(self.read(rel)).hexdigest(), rel)
            self.assertEqual(entry["plugin_version"], version)
            self.assertEqual("config_sha256" in entry, rel == CONV, rel)
        self.assertEqual(man.files[CONV]["config_sha256"], wikigen.fingerprint(wikigen.WikiSettings()))
        # init이 자정 직전에 돌고 검사가 자정 뒤에 돌 수 있다. 실행일은 오늘이나 어제다
        today = date.today()
        days = {today.isoformat(), (today - timedelta(days=1)).isoformat()}
        for rel in OWNED_MD:
            text = self.read(rel).decode("utf-8")
            self.assertNotIn("__TODAY__", text, rel)
            if rel != "wiki/log.md":
                self.assertTrue(any(f"updated: {d}" in text for d in days), rel)
        self.assertEqual(self.read("wiki/log.md"), b"# Wiki Log\n")
        index = self.read("wiki/index.md").decode("utf-8")
        for link in ["[[overview]]", "[[open-questions]]", "[[conventions.local]]"]:
            self.assertIn(link, index)
        self.assertNotIn("[[conventions]]", index)
        self.assertIn("<!-- oq-next: 1 -->", self.read("wiki/synthesis/open-questions.md").decode("utf-8"))
        self.assertFalse((self.root / "wiki" / ".gitkeep").exists())
        self.assertNotIn(PRIVATE, self.read(".gitignore").decode("utf-8"))
        self.assertEqual(compat.check(self.root), [])

    def test_order_config_last(self):
        order = []
        real_create, real_replace = init_cmd._create, fsutil.replace_write

        def create(dest, content):
            order.append(Path(dest).relative_to(self.root).as_posix())
            return real_create(dest, content)

        def replace(path, data):
            order.append(Path(path).relative_to(self.root).as_posix())
            return real_replace(path, data)

        # append_gitignore도 replace_write로 쓰므로 .gitignore는 replace에서 잡힌다
        with mock.patch.object(init_cmd, "_create", create), mock.patch.object(fsutil, "replace_write", replace):
            self.init(private_pages=True)
        generated = sorted(wikigen.generate(wikigen.WikiSettings(private_pages=True)))
        owned = OWNED + ["screen-ids.yaml"]
        self.assertEqual(sorted(order[:len(owned)]), sorted(owned))
        self.assertEqual(order[len(owned):len(owned) + len(generated)], generated)
        self.assertEqual(order[len(owned) + len(generated):], [MAN, ".gitignore", CFG])

    def test_existing_config_drives_generation(self):
        self.config(private_pages=True)
        lines = self.init(private_pages=False)
        self.assertIn(PRIVATE, self.read(CONV).decode("utf-8"))
        self.assertEqual(self.read(CONV), wikigen.generate(wikigen.WikiSettings(private_pages=True))[CONV])
        self.assertIn(PRIVATE, self.read(".gitignore").decode("utf-8").splitlines())
        self.assertIn(f"추가\t.gitignore\t{PRIVATE}", lines)
        notices = [l for l in lines if l.startswith(f"알림\t{CFG}\t") and "private_pages=true" in l]
        self.assertEqual(len(notices), 1, lines)
        self.assertEqual(manifest.load(self.root).files[CONV]["config_sha256"],
                         wikigen.fingerprint(wikigen.WikiSettings(private_pages=True)))

    def test_rerun_same(self):
        self.init(private_pages=True)
        before = snapshot(self.root)
        lines = self.init(private_pages=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse([l for l in lines if l.startswith("생성\t") or l.startswith("갱신\t")
                          or l.startswith("추가\t")], lines)

    def test_missing_generated_file_added(self):
        self.init()
        before_man = self.read(MAN)
        before = snapshot(self.root)
        (self.root / SCREEN).unlink()
        lines = self.init()
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(self.read(MAN), before_man)
        # 항목 값이 같으므로 목록 파일은 다시 쓰지 않는다(바뀐 항목이 있을 때만 쓴다)
        self.assertEqual([l for l in lines if l.startswith(("생성\t", "갱신\t"))], [f"생성\t{SCREEN}"])

    def test_missing_generated_entry_only_added(self):
        """목록에서 빠진 항목만 다시 더하고, 다른 항목은 바이트 그대로 둔다."""
        self.init()
        man = manifest.load(self.root)
        others = {k: v for k, v in man.files.items() if k != SCREEN}
        man.files[CONV] = dict(man.files[CONV], extra_key="kept")
        del man.files[SCREEN]
        fsutil.replace_write(self.root / MAN, manifest.dumps(man).encode("utf-8"))
        (self.root / SCREEN).unlink()
        lines = self.init()
        self.assertIn(f"갱신\t{MAN}", lines)
        after = manifest.load(self.root)
        self.assertIn(SCREEN, after.files)
        self.assertEqual(after.files[CONV], dict(others[CONV], extra_key="kept"))
        for rel, entry in others.items():
            if rel != CONV:
                self.assertEqual(after.files[rel], entry)

    def test_handwritten_conventions_kept(self):
        self.write(CONV, "# 손으로 쓴 규약\n")
        lines = self.init()
        self.assertEqual(self.read(CONV), "# 손으로 쓴 규약\n".encode("utf-8"))
        self.assertNotIn(CONV, manifest.load(self.root).files)
        self.assertNotIn(f"생성\t{CONV}", lines)
        self.assertTrue([l for l in lines if l.startswith(f"알림\t{CONV}\t") and "screen-spec sync" in l], lines)
        wk09 = [(i.level, i.path) for i in lint.run(self.root) if i.rule == "WK-09"]
        self.assertEqual(wk09, [(compat.WARNING, CONV)])

    def test_interrupted_init_notifies_and_sync_registers(self):
        """생성 파일을 쓴 뒤 목록 파일·설정 파일 쓰기 전에 멈춘 init을 다시 실행하면 sync를 안내한다."""
        self.init()
        (self.root / MAN).unlink()
        (self.root / CFG).unlink()
        lines = self.init()
        generated = sorted(wikigen.generate(wikigen.WikiSettings()))
        self.assertFalse((self.root / MAN).exists())
        notices = [l for l in lines if l.startswith("알림\t")]
        self.assertEqual([l.split("\t")[1] for l in notices], generated)
        for line in notices:
            self.assertIn("screen-spec sync", line)
        self.assertIn(f"생성\t{CFG}", lines)
        out, _ = sync_cmd.run(self.root)
        self.assertEqual(sorted(l.split("\t")[1] for l in out if l.startswith("등록\t")), generated)
        self.assertEqual(set(manifest.load(self.root).files), set(generated))

    def test_manifest_symlink_or_dir_untouched(self):
        for kind in ["symlink", "dir"]:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                self.root = Path(tmp)
                target = self.root / "elsewhere.yaml"
                (self.root / "wiki").mkdir()
                if kind == "symlink":
                    os.symlink(target, self.root / MAN)
                else:
                    (self.root / MAN).mkdir()
                lines = self.init()
                self.assertFalse(target.exists())
                self.assertEqual(kind == "symlink", (self.root / MAN).is_symlink())
                self.assertFalse((self.root / CONV).exists())
                self.assertEqual(len([l for l in lines if l.startswith(f"알림\t{MAN}\t")]), 1, lines)
                for rel in OWNED:
                    self.assertTrue((self.root / rel).is_file(), rel)

    def test_generated_path_symlink_not_followed(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "screen.md"
            (self.root / "wiki" / "templates").mkdir(parents=True)
            os.symlink(target, self.root / SCREEN)
            lines = self.init()
            self.assertFalse(target.exists())
            self.assertTrue((self.root / SCREEN).is_symlink())
            self.assertNotIn(SCREEN, manifest.load(self.root).files)
            self.assertNotIn(f"생성\t{SCREEN}", lines)
            notice = [l for l in lines if l.startswith(f"알림\t{SCREEN}\t")]
            self.assertTrue(notice, lines)
            self.assertIn("심볼릭 링크", notice[0])

    def test_generated_dir_symlink_inside_not_followed(self):
        (self.root / "raw").mkdir()
        (self.root / "wiki").mkdir()
        (self.root / "wiki" / "templates").symlink_to(self.root / "raw", target_is_directory=True)
        lines = self.init()
        self.assertEqual(sorted(p.name for p in (self.root / "raw").iterdir()), [".gitkeep"])
        self.assertNotIn(f"생성\t{SCREEN}", lines)
        notice = [l for l in lines if l.startswith(f"알림\t{SCREEN}\t")]
        self.assertTrue(notice, lines)
        self.assertIn("심볼릭 링크", notice[0])

    def test_parent_is_regular_file(self):
        # 폴더 자리에 파일이 있으면 "실행 중에 생겼다"가 아니라 그 사실을 알린다
        self.write("wiki/concepts", "파일\n")
        with self.assertRaises(init_cmd.InitError) as cm:
            self.init()
        self.assertNotIn("실행 중에 생겼다", str(cm.exception))
        self.assertIn("wiki/concepts", str(cm.exception))

    def test_bad_wiki_config_skips_generated(self):
        self.write(CFG, 'config_version: 1\napps:\n  sample:\n    id_prefixes: [A]\nbuild:\n  commit: false\n'
                        'wiki:\n  impl_paths: "docs"\n')
        lines = self.init()
        for rel in wikigen.generate(wikigen.WikiSettings()):
            self.assertFalse((self.root / rel).exists(), rel)
        self.assertFalse((self.root / MAN).exists())
        notices = [l for l in lines if l.startswith("알림\twiki/\t")]
        self.assertEqual(len(notices), 1, lines)
        self.assertIn("screen-spec sync", notices[0])
        for rel in OWNED:
            self.assertTrue((self.root / rel).is_file(), rel)

    def test_newer_manifest_untouched(self):
        # 더 새 형식은 files 모양이 달라도(목록) 읽기 오류가 아니라 업데이트 필요다. 지우라고 안내하지 않는다
        for files in ("{}", "[]"):
            with self.subTest(files=files):
                man_text = f"{manifest.HEADER}\nmanifest_version: 2\nfiles: {files}\n"
                self.write(MAN, man_text)
                lines = self.init()
                self.assertEqual(self.read(MAN).decode("utf-8"), man_text)
                for rel in wikigen.generate(wikigen.WikiSettings()):
                    self.assertFalse((self.root / rel).exists(), rel)
                notes = [l for l in lines if l.startswith(f"알림\t{MAN}\t")]
                self.assertEqual(len(notes), 1, lines)
                self.assertIn("플러그인 업데이트 필요", notes[0])
                self.assertNotIn("지운", notes[0])
                for rel in OWNED:
                    self.assertTrue((self.root / rel).is_file(), rel)

    def test_broken_manifest_untouched(self):
        self.write(MAN, "files: [\n")
        lines = self.init()
        self.assertEqual(self.read(MAN), b"files: [\n")
        self.assertFalse((self.root / CONV).exists())
        self.assertEqual(len([l for l in lines if l.startswith(f"알림\t{MAN}\t")]), 1, lines)

    def test_newer_entry_not_recreated(self):
        """더 새 플러그인이 등록한 항목의 파일이 없어도 옛 플러그인의 init은 만들지 않고 항목도 바꾸지 않는다."""
        self.init()
        man = manifest.load(self.root)
        man.files[SCREEN] = dict(man.files[SCREEN], plugin_version="999.0.0")
        fsutil.replace_write(self.root / MAN, manifest.dumps(man).encode("utf-8"))
        before_man = self.read(MAN)
        (self.root / SCREEN).unlink()
        lines = self.init()
        self.assertFalse((self.root / SCREEN).exists())
        self.assertEqual(self.read(MAN), before_man)
        self.assertIn(SCREEN, "\n".join(l for l in lines if l.startswith("알림\t")))

    def test_init_options(self):
        self.init(private_pages=False, mask_names=True, impl_paths=["app/docs", "lib"])
        conv = self.read(CONV)
        settings = wikigen.WikiSettings(impl_paths=("app/docs/", "lib/"), mask_names=True)
        self.assertEqual(conv, wikigen.generate(settings)[CONV])
        self.assertIn("`app/docs/`", conv.decode("utf-8"))
        self.assertIn(PRIVATE, self.read(".gitignore").decode("utf-8").splitlines())
        self.assertEqual(manifest.load(self.root).files[CONV]["config_sha256"], wikigen.fingerprint(settings))

    def test_no_private_line_when_already_ignored(self):
        self.write(".gitignore", "wiki/\n")
        lines = self.init(private_pages=True)
        self.assertNotIn(f"추가\t.gitignore\t{PRIVATE}", lines)
        self.assertNotIn(PRIVATE, self.read(".gitignore").decode("utf-8"))

    def test_dry_run_writes_nothing(self):
        lines = self.init(dry_run=True, private_pages=True)
        self.assertEqual(snapshot(self.root), {})
        self.assertIn(f"생성\t{CONV}", lines)
        self.assertIn(f"생성\t{MAN}", lines)
        self.assertIn(f"추가\t.gitignore\t{PRIVATE}", lines)


if __name__ == "__main__":
    unittest.main()
