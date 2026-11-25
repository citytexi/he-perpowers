"""init과 호환성 검사 테스트. 실행: python3 -m unittest discover -s plugins/screen-spec/tests"""
import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat, init_cmd, yamlio  # noqa: E402

CLI = [sys.executable, str(PLUGIN / "bin" / "screen-spec")]


def snapshot(root):
    """경로 → 내용 해시. .git 은 뺀다."""
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


class InitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, **kw):
        args = dict(app="sample", prefixes=["A", "H"], base_ref="origin/develop")
        args.update(kw)
        return init_cmd.run(self.root, **args)

    def test_empty_repo_gets_config_registry_and_folders(self):
        self.init()
        cfg = yamlio.load_file(self.root / "screen-spec.config.yaml")
        self.assertEqual(cfg["config_version"], compat.CONFIG_VERSION)
        self.assertEqual(cfg["apps"], {"sample": {"id_prefixes": ["A", "H"]}})
        self.assertEqual(cfg["build"], {"commit": False})
        self.assertEqual(cfg["lint"], {"base_ref": "origin/develop"})
        self.assertEqual(cfg["wiki"], {"privacy_policy": False})
        self.assertEqual(yamlio.load_file(self.root / "screen-ids.yaml"), {})
        self.assertTrue((self.root / "raw" / ".gitkeep").exists())
        self.assertTrue((self.root / "wiki" / ".gitkeep").exists())
        self.assertIn("build/screens/", (self.root / ".gitignore").read_text().splitlines())
        self.assertEqual(compat.check(self.root), [])

    def test_flags(self):
        self.init(commit_build=True, privacy_policy=True)
        cfg = yamlio.load_file(self.root / "screen-spec.config.yaml")
        self.assertTrue(cfg["build"]["commit"])
        self.assertTrue(cfg["wiki"]["privacy_policy"])
        self.assertFalse((self.root / ".gitignore").exists())

    def test_rerun_changes_nothing(self):
        self.init()
        (self.root / "screen-ids.yaml").write_text("A-001: {name: 스플래시, app: sample}\n", encoding="utf-8")
        before = snapshot(self.root)
        lines = self.init(app="other", prefixes=["Z"], commit_build=True, privacy_policy=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertTrue(any(line.startswith("유지\tscreen-spec.config.yaml") for line in lines))

    def test_existing_gitignore_gets_only_missing_line(self):
        (self.root / ".gitignore").write_text("node_modules/", encoding="utf-8")
        self.init()
        self.init()
        lines = (self.root / ".gitignore").read_text().splitlines()
        self.assertEqual(lines.count("build/screens/"), 1)
        self.assertEqual(lines[0], "node_modules/")

    def test_dry_run_writes_nothing(self):
        lines = self.init(dry_run=True)
        self.assertEqual(snapshot(self.root), {})
        self.assertIn("생성\tscreen-spec.config.yaml", lines)

    def test_invalid_input(self):
        for kw in [dict(app="Sample"), dict(app="1app"), dict(prefixes=[]),
                   dict(prefixes=["a"]), dict(prefixes=["ABCD"]), dict(prefixes=["A", "A"])]:
            with self.subTest(**kw), self.assertRaises(init_cmd.InitError):
                self.init(**kw)
        self.assertEqual(snapshot(self.root), {})

    def test_plugin_update_keeps_target_data(self):
        """플러그인 템플릿이 바뀐 뒤 init을 다시 실행해도 기존 파일은 그대로이고 새 템플릿 파일만 더해진다."""
        self.init()
        before = snapshot(self.root)
        with tempfile.TemporaryDirectory() as tpl:
            tpl = Path(tpl)
            (tpl / "raw").mkdir()
            (tpl / "raw" / ".gitkeep").write_text("changed", encoding="utf-8")
            (tpl / "wiki").mkdir()
            (tpl / "wiki" / "index.md").write_text("# index\n", encoding="utf-8")
            old = init_cmd.TEMPLATES
            init_cmd.TEMPLATES = tpl
            try:
                self.init()
            finally:
                init_cmd.TEMPLATES = old
        after = snapshot(self.root)
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual(set(after) - set(before), {"wiki/index.md"})


class CompatTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        init_cmd.run(self.root, "sample", ["A"], base_ref="origin/develop")

    def tearDown(self):
        self.tmp.cleanup()

    def model(self, schema_line):
        d = self.root / "raw" / "sample" / "A-001_스플래시"
        d.mkdir(parents=True, exist_ok=True)
        (d / "A-001-스플래시-기획-v0.0.1.screen.yaml").write_text(schema_line + "\nversion: v0.0.1\n", encoding="utf-8")

    def messages(self):
        return [(level, msg) for level, _, msg in compat.check(self.root)]

    def test_no_config(self):
        (self.root / "screen-spec.config.yaml").unlink()
        self.assertIn("init", self.messages()[0][1])

    def test_newer_config_version(self):
        p = self.root / "screen-spec.config.yaml"
        p.write_text(p.read_text().replace("config_version: 1", "config_version: 99"), encoding="utf-8")
        self.assertIn("업데이트", self.messages()[0][1])

    def test_readable_schema(self):
        self.model('schema_version: "0.1"')
        self.assertEqual(self.messages(), [])

    def test_unquoted_schema(self):
        self.model("schema_version: 0.1")
        self.assertIn("문자열", self.messages()[0][1])

    def test_newer_schema(self):
        self.model('schema_version: "9.0"')
        self.assertIn("업데이트", self.messages()[0][1])

    def test_older_unreadable_schema(self):
        self.model('schema_version: "0.0"')
        self.assertIn("변환기", self.messages()[0][1])

    def test_missing_schema(self):
        self.model("# 없음")
        self.assertIn("없다", self.messages()[0][1])

    def test_check_does_not_modify(self):
        self.model('schema_version: "9.0"')
        before = snapshot(self.root)
        compat.check(self.root)
        self.assertEqual(snapshot(self.root), before)


class CliTest(unittest.TestCase):
    def test_init_check_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(CLI + ["init", "--root", tmp, "--app", "sample", "--prefixes", "A,H",
                                      "--base-ref", "origin/develop"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run(CLI + ["check", "--root", tmp], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "통과"))
            r = subprocess.run(CLI + ["init", "--root", tmp, "--app", "BAD", "--prefixes", "A"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
        r = subprocess.run(CLI + ["version"], capture_output=True, text=True)
        self.assertIn(f"plugin\t{compat.plugin_version()}", r.stdout)

    def test_vendored_yaml_is_used(self):
        self.assertTrue(yamlio.yaml.__file__.startswith(str(PLUGIN / "scripts" / "_vendor")))


if __name__ == "__main__":
    unittest.main()
