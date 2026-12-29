"""init과 호환성 검사 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True  # 테스트가 플러그인 폴더에 __pycache__ 를 만들지 않게 한다
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

import lintcase  # noqa: E402
from screen_spec import compat, init_cmd, yamlio  # noqa: E402

CLI = [sys.executable, str(PLUGIN / "bin" / "screen-spec")]
ERR = compat.ERROR
CFG = compat.CONFIG_FILE
MODEL = "raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml"


def snapshot(root):
    """경로 → 내용 해시. .git 은 뺀다."""
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, **kw):
        args = dict(app="sample", prefixes=["A", "H"], base_ref="origin/develop")
        args.update(kw)
        return init_cmd.run(self.root, **args)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


class InitTest(Tmp):
    def test_empty_repo(self):
        lines = self.init()
        self.assertEqual(lines, [
            "지정\tlint.base_ref\torigin/develop",
            "생성\traw/.gitkeep",
            "생성\twiki/concepts/.gitkeep",
            "생성\twiki/conventions.local.md",
            "생성\twiki/entities/.gitkeep",
            "생성\twiki/index.md",
            "생성\twiki/log.md",
            "생성\twiki/overview.md",
            "생성\twiki/sources/.gitkeep",
            "생성\twiki/synthesis/open-questions.md",
            "생성\tscreen-ids.yaml",
            "생성\twiki/CLAUDE.md",
            "생성\twiki/conventions.md",
            "생성\twiki/templates/concept.md",
            "생성\twiki/templates/entity.md",
            "생성\twiki/templates/screen.md",
            "생성\twiki/templates/source.md",
            "생성\twiki/templates/synthesis-analysis.md",
            "생성\twiki/templates/synthesis-lint.md",
            "생성\twiki/.screen-spec-generated.yaml",
            "추가\t.gitignore\tbuild/screens/",
            f"생성\t{CFG}",
        ])
        self.assertEqual(yamlio.load_file(self.root / CFG), {
            "config_version": compat.CONFIG_VERSION,
            "apps": {"sample": {"id_prefixes": ["A", "H"]}},
            "build": {"commit": False},
            "lint": {"base_ref": "origin/develop"},
            "wiki": {"impl_paths": [], "private_pages": False, "mask_names": False},
        })
        self.assertEqual(yamlio.load_file(self.root / "screen-ids.yaml"), {})
        self.assertEqual((self.root / ".gitignore").read_text(), "# screen-spec\nbuild/screens/\n")
        self.assertEqual(compat.check(self.root), [])

    def test_flags(self):
        self.init(commit_build=True, private_pages=True, mask_names=True,
                  impl_paths=["app/docs", "./app/docs/", "lib"])
        cfg = yamlio.load_file(self.root / CFG)
        self.assertIs(cfg["build"]["commit"], True)
        self.assertEqual(cfg["wiki"], {"impl_paths": ["app/docs/", "lib/"], "private_pages": True, "mask_names": True})
        # build/screens/는 커밋하므로 무시하지 않고, 개인정보 폴더만 무시한다
        self.assertEqual((self.root / ".gitignore").read_text(), "# screen-spec\nwiki/personal-private/\n")

    def test_rerun_changes_nothing(self):
        self.init()
        self.write("screen-ids.yaml", "A-001: {name: 스플래시, app: sample}\n")
        before = snapshot(self.root)
        lines = self.init(app="other", prefixes=["Z"], private_pages=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(lines, [
            "유지\tscreen-ids.yaml\t이미 있어서 그대로 둔다",
            f"유지\t{CFG}\t이미 있어서 그대로 둔다. 값을 바꾸려면 파일을 직접 고친다",
            f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다(impl_paths=[], private_pages=false, mask_names=false)",
        ])

    def test_normalize_impl_paths(self):
        self.assertEqual(init_cmd.normalize_impl_paths(["b", "/a/", "./a", "b/"]), ["a/", "b/"])
        self.assertEqual(init_cmd.normalize_impl_paths(["a//b", "./a/b"]), ["a/b/"])
        for bad in ["", "..", "a/../b", "a\nb", ".", "./", "  ", " a", "a ", "a/./b",
                    "docs/\x80x", "a\x9f", "a\ud800", "a\u2028b", "a\u2029b", "a\ufffe", "a\uffff"]:
            with self.assertRaises(init_cmd.InitError):
                init_cmd.normalize_impl_paths([bad])

    def test_rerun_with_different_wiki_options_notifies(self):
        self.init()
        lines = self.init(private_pages=True)
        self.assertIn(f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다(impl_paths=[], private_pages=false, mask_names=false)", lines)

    def test_wiki_notice_conditions(self):
        notice = f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다(impl_paths=[], private_pages=false, mask_names=false)"
        self.init()
        self.assertNotIn(notice, self.init())
        self.assertIn(notice, self.init(impl_paths=["x"]))
        self.assertIn(notice, self.init(mask_names=True))
        self.assertNotIn(notice, self.init(impl_paths=[]))

    def test_wiki_notice_without_wiki_block(self):
        notice = f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다(impl_paths=[], private_pages=false, mask_names=false)"
        self.write(CFG, 'config_version: 1\napps:\n  sample:\n    id_prefixes: [A]\nbuild:\n  commit: false\n')
        self.assertNotIn(notice, self.init())
        self.assertIn(notice, self.init(private_pages=True))

    def test_wiki_notice_compares_normalized(self):
        self.init(impl_paths=["a"])
        self.assertFalse([l for l in self.init(impl_paths=["./a"]) if "wiki 값" in l])

    def test_wiki_notice_names_existing_values(self):
        self.init(impl_paths=["b", "a"], private_pages=True)
        self.assertIn(f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다"
                      "(impl_paths=[a/, b/], private_pages=true, mask_names=false)", self.init())

    def test_legacy_privacy_policy_notice(self):
        self.init()
        text = (self.root / CFG).read_text().replace("  mask_names: false\n", "  mask_names: false\n  privacy_policy: true\n")
        (self.root / CFG).write_text(text)
        self.assertIn(f"알림\t{CFG}\twiki.privacy_policy는 없어진 키다. wiki.private_pages, wiki.mask_names로 옮긴다",
                      self.init())

    def test_string_impl_paths_is_different_not_iterated(self):
        self.write(CFG, 'config_version: 1\napps:\n  sample:\n    id_prefixes: [A]\nbuild:\n  commit: false\n'
                        'wiki:\n  impl_paths: docs\n')
        # 글자 단위로 돌면 ["d/","o/","c/","s/"]와 비교되던 값. 목록이 아니므로 다르다고 본다
        lines = self.init(impl_paths=["d", "o", "c", "s"])
        self.assertIn(f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다"
                      "(impl_paths='docs', private_pages=false, mask_names=false)", lines)

    def test_rerun_follows_existing_build_commit(self):
        """처음 --commit-build로 만든 저장소에서 플래그 없이 다시 실행해도 .gitignore에 build/screens/를 넣지 않는다."""
        self.init(commit_build=True)
        before = snapshot(self.root)
        lines = self.init()
        self.assertEqual(snapshot(self.root), before)
        self.assertIn(f"알림\t{CFG}\t옵션 대신 기존 설정의 build.commit=true을 따른다", lines)

    def test_existing_gitignore_gets_only_missing_line(self):
        self.write(".gitignore", "node_modules/")
        self.init()
        self.init()
        self.assertEqual((self.root / ".gitignore").read_text(), "node_modules/\n# screen-spec\nbuild/screens/\n")

    def test_gitignore_already_covers_build(self):
        for existing in ["/build/screens\n", "build/\n", "build/screens/  \n"]:
            with self.subTest(existing=existing):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    (root / ".gitignore").write_text(existing)
                    init_cmd.run(root, "sample", ["A"], base_ref="origin/develop")
                    self.assertEqual((root / ".gitignore").read_text(), existing)

    def test_personal_exclude_does_not_cover_build(self):
        """.git/info/exclude로만 무시되면 팀원 컴퓨터에서는 커밋되므로 저장소 .gitignore에 줄을 더한다(#16)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "-C", tmp, "init", "-q"], check=True, env=lintcase._ENV)
            (root / ".git/info/exclude").write_text("build/screens/\n")
            init_cmd.run(root, "sample", ["A"], base_ref="origin/develop")
            self.assertEqual((root / ".gitignore").read_text(), "# screen-spec\nbuild/screens/\n")

    def test_crlf_gitignore_keeps_crlf(self):
        (self.root / ".gitignore").write_bytes(b"node_modules/\r\n")
        self.init()
        self.assertEqual((self.root / ".gitignore").read_bytes(), b"node_modules/\r\n# screen-spec\r\nbuild/screens/\r\n")

    def test_partial_init_is_completed(self):
        """설정 파일이 없으면 초기화가 끝나지 않은 것이다. 다시 실행하면 빠진 것만 만든다."""
        self.write("screen-ids.yaml", "A-001: {name: 스플래시, app: sample}\n")
        before = snapshot(self.root)
        self.init()
        after = snapshot(self.root)
        self.assertEqual(after["screen-ids.yaml"], before["screen-ids.yaml"])
        self.assertIn(CFG, after)

    def test_config_written_last_on_failure(self):
        """쓰다가 실패하면 설정 파일은 만들어지지 않는다."""
        self.write("raw", "일반 파일")
        with self.assertRaises(init_cmd.InitError):
            self.init()
        self.assertFalse((self.root / CFG).exists())

    def test_dry_run_writes_nothing(self):
        lines = self.init(dry_run=True)
        self.assertEqual(snapshot(self.root), {})
        self.assertEqual(lines[-1], f"생성\t{CFG}")

    def test_invalid_input(self):
        for kw in [dict(app="Sample"), dict(app="1app"), dict(app="on"), dict(app="demo\n"),
                   dict(prefixes=[]), dict(prefixes=["a"]), dict(prefixes=["ABCD"]),
                   dict(prefixes=["A", "A"]), dict(prefixes=["ON"]), dict(prefixes=["Y"]),
                   dict(base_ref="a: b"), dict(base_ref="x\nwiki: {privacy_policy: true}"),
                   dict(base_ref="@"), dict(base_ref="origin/../x"), dict(base_ref="ref#1")]:
            with self.subTest(**kw), self.assertRaises(init_cmd.InitError):
                self.init(**kw)
        self.assertEqual(snapshot(self.root), {})

    def test_generated_config_always_passes_check(self):
        for kw in [dict(base_ref="2024"), dict(base_ref="origin/feature/x.y"),
                   dict(app="a-1", prefixes=["NUL", "B"], base_ref="origin/develop")]:
            with self.subTest(**kw), tempfile.TemporaryDirectory() as tmp:
                args = dict(app="sample", prefixes=["A"])
                args.update(kw)
                init_cmd.run(Path(tmp), **args)
                self.assertEqual(compat.check(Path(tmp)), [])
                cfg = yamlio.load_file(Path(tmp) / CFG)
                self.assertEqual(cfg["lint"]["base_ref"], args["base_ref"])
                self.assertEqual(list(cfg["apps"]), [args["app"]])

    def test_root_must_exist(self):
        with self.assertRaises(init_cmd.InitError):
            init_cmd.run(self.root / "없는-폴더", "sample", ["A"], base_ref="origin/develop")
        self.assertFalse((self.root / "없는-폴더").exists())
        self.write("file", "x")
        with self.assertRaises(init_cmd.InitError):
            init_cmd.run(self.root / "file", "sample", ["A"], base_ref="origin/develop")

    def test_missing_templates_is_error(self):
        with mock.patch.object(init_cmd, "TEMPLATES", self.root / "없음"), self.assertRaises(init_cmd.InitError):
            self.init()

    def test_symlink_outside_root_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, self.root / "raw")
            with self.assertRaises(init_cmd.InitError):
                self.init()
            self.assertEqual(os.listdir(outside), [])

    def test_broken_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "cfg.yaml"
            os.symlink(target, self.root / CFG)
            self.init()
            self.assertFalse(target.exists())

    def test_plugin_update_keeps_target_data(self):
        """플러그인 템플릿이 바뀐 뒤 init을 다시 실행해도 기존 파일은 그대로이고 새 템플릿 파일만 더해진다."""
        self.init()
        before = snapshot(self.root)
        with tempfile.TemporaryDirectory() as tpl:
            tpl = Path(tpl)
            (tpl / "raw").mkdir()
            (tpl / "raw" / ".gitkeep").write_text("changed", encoding="utf-8")
            (tpl / "wiki").mkdir()
            (tpl / "wiki" / "index.md").write_text("# changed index\n", encoding="utf-8")
            (tpl / "wiki" / "new-owned.md").write_text("---\nupdated: __TODAY__\n---\n", encoding="utf-8")
            with mock.patch.object(init_cmd, "TEMPLATES", tpl):
                self.init()
        after = snapshot(self.root)
        self.assertEqual({k: after[k] for k in before}, before)
        self.assertEqual(set(after) - set(before), {"wiki/new-owned.md"})
        self.assertNotIn(b"__TODAY__", (self.root / "wiki" / "new-owned.md").read_bytes())


class BaseRefTest(Tmp):
    def test_from_origin_head(self):
        git(self.root, "init", "-q")
        git(self.root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/develop")
        self.assertEqual(init_cmd.detect_base_ref(self.root), ("origin/develop", "origin/HEAD"))

    def test_from_remote_head(self):
        with tempfile.TemporaryDirectory() as remote:
            git(Path(remote), "init", "-q", "-b", "develop")
            git(Path(remote), "-c", "user.name=t", "-c", "user.email=t@example.com",
                "commit", "-q", "--allow-empty", "-m", "x")
            git(self.root, "init", "-q")
            git(self.root, "remote", "add", "origin", remote)
            self.assertEqual(init_cmd.detect_base_ref(self.root), ("origin/develop", "원격 HEAD"))

    def test_fallback(self):
        ref, source = init_cmd.detect_base_ref(self.root)
        self.assertEqual(ref, "origin/main")
        self.assertIn("기본값", source)
        lines = self.init(base_ref=None)
        self.assertEqual(lines[0], f"감지\tlint.base_ref\torigin/main\t{source}")

    def test_git_missing(self):
        with mock.patch.object(init_cmd.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.assertEqual(init_cmd.detect_base_ref(self.root), ("origin/main", "git을 실행할 수 없어 기본값"))


class CompatTest(Tmp):
    def setUp(self):
        super().setUp()
        self.init(prefixes=["A"])

    def model(self, text, rel=MODEL):
        self.write(rel, text)

    def config(self, old, new):
        p = self.root / CFG
        p.write_text(p.read_text().replace(old, new), encoding="utf-8")

    def assertIssues(self, expected):
        """(수준, 경로, 메시지에 들어 있어야 할 구절) 목록과 정확히 같은지 본다."""
        issues = compat.check(self.root)
        self.assertEqual([(lvl, rel) for lvl, rel, _ in issues], [(lvl, rel) for lvl, rel, _ in expected], issues)
        for (_, _, msg), (_, _, phrase) in zip(issues, expected):
            self.assertIn(phrase, msg)
            self.assertNotIn("\n", msg)

    def test_no_config(self):
        (self.root / CFG).unlink()
        self.assertIssues([(ERR, CFG, "먼저 `screen-spec init`을 실행한다")])

    def test_config_versions(self):
        cases = [("99", "플러그인을 업데이트한다"), ("0", "docs/install.md의 형식으로 직접 옮긴다"),
                 ("true", "정수가 아니다"), ('"1"', "정수가 아니다")]
        for value, phrase in cases:
            with self.subTest(value=value):
                self.config(f"config_version: {compat.CONFIG_VERSION}", f"config_version: {value}")
                self.assertIssues([(ERR, CFG, phrase)])
                self.config(f"config_version: {value}", f"config_version: {compat.CONFIG_VERSION}")

    def test_broken_config(self):
        for text, phrase in [("[1, 2]\n", "최상위가 매핑이 아니다"), ("a: [\n", "설정 파일을 읽을 수 없다"),
                             ("config_version: 1\napps: []\n", "apps가")]:
            with self.subTest(text=text):
                self.write(CFG, text)
                self.assertIssues([(ERR, CFG, phrase)])
        (self.root / CFG).write_bytes("config_version: 1 # 한글\n".encode("cp949"))
        self.assertIssues([(ERR, CFG, "설정 파일을 읽을 수 없다: UnicodeDecodeError")])

    def test_config_error_stops_model_check(self):
        self.model('schema_version: "9.0"\n')
        self.config("config_version: 1", "config_version: 99")
        self.assertIssues([(ERR, CFG, "플러그인을 업데이트한다")])

    def test_readable_schema(self):
        self.model('schema_version: "0.1"\n')
        self.assertIssues([])

    def test_older_readable_schema_passes(self):
        self.model('schema_version: "0.1"\n')
        with mock.patch.object(compat, "SCHEMA_VERSION", "0.2"), \
                mock.patch.object(compat, "READABLE_SCHEMA_VERSIONS", ("0.1", "0.2")):
            self.assertIssues([])

    def test_schema_values(self):
        cases = [("schema_version: 0.1", "따옴표로 감싼다"), ('schema_version: "9.0"', "플러그인을 업데이트한다"),
                 ('schema_version: "0.10"', "플러그인을 업데이트한다"), ('schema_version: "0.0"', "변환기가 필요하다"),
                 ('schema_version: "abc"', "형식이"), ('schema_version: "1"', "형식이"),
                 ('schema_version: "01.0"', "형식이"), ("schema_version: |\n  0.1", "형식이"),
                 ("# 없음", "schema_version이 없다"), ("a: [", "화면 모델을 읽을 수 없다")]
        for text, phrase in cases:
            with self.subTest(text=text):
                self.model(text + "\n")
                self.assertIssues([(ERR, MODEL, phrase)])

    def test_unreadable_model_does_not_stop_others(self):
        bad = "raw/sample/A-002_로그인/A-002-로그인-기획-v0.0.1.screen.yaml"
        self.model('schema_version: "9.0"\n')
        (self.root / bad).parent.mkdir(parents=True)
        (self.root / bad).write_bytes("schema_version: \"0.1\" # 한글\n".encode("cp949"))
        self.assertIssues([(ERR, MODEL, "플러그인을 업데이트한다"), (ERR, bad, "UnicodeDecodeError")])

    def test_only_configured_apps(self):
        self.model('schema_version: "9.0"\n', "raw/assets/x/foo.screen.yaml")
        self.model('schema_version: "9.0"\n', "raw/other/A-001_x/A-001-x-기획-v0.0.1.screen.yaml")
        self.assertIssues([])

    def test_check_does_not_modify(self):
        self.model('schema_version: "9.0"\n')
        before = snapshot(self.root)
        compat.check(self.root)
        self.assertEqual(snapshot(self.root), before)

    def test_legacy_privacy_policy_warns(self):
        self.init()
        text = (self.root / CFG).read_text().replace("  mask_names: false\n", "  mask_names: false\n  privacy_policy: true\n")
        (self.root / CFG).write_text(text)
        issues = compat.check(self.root)
        self.assertEqual([(l, r) for l, r, _ in issues], [(compat.WARNING, CFG)])
        self.assertIn("wiki.private_pages", issues[0][2])

    def test_safe_loader(self):
        with self.assertRaises(yamlio.YAMLError):
            yamlio.load_text("!!python/object/apply:os.system ['true']")


class CliTest(Tmp):
    def cli(self, *args, **kw):
        env = dict(os.environ, **kw.pop("env", {}))
        return subprocess.run(CLI + list(args), capture_output=True, text=True, env=env, **kw)

    def test_init_and_check(self):
        r = self.cli("init", "--root", str(self.root), "--app", "sample", "--prefixes", "A,H",
                     "--base-ref", "origin/develop")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0], f"대상\t{self.root.resolve()}")
        r = self.cli("check", "--root", str(self.root))
        self.assertEqual((r.returncode, r.stdout), (0, "통과\n"))

    def test_init_wiki_options(self):
        r = self.cli("init", "--root", str(self.root), "--app", "sample", "--prefixes", "A", "--base-ref", "origin/x",
                     "--private-pages", "--mask-names", "--impl-path", "app/docs", "--impl-path", "lib")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(yamlio.load_file(self.root / CFG)["wiki"],
                         {"impl_paths": ["app/docs/", "lib/"], "private_pages": True, "mask_names": True})

    def test_init_impl_path_bad_char_no_traceback(self):
        # 설정 파일을 다시 읽을 수 없는 글자(C1 제어 문자 등)는 오류 한 줄로 거부한다
        for bad in ("docs/\x80x", "a\u2028b"):
            with self.subTest(bad=bad):
                r = self.cli("init", "--root", str(self.root), "--app", "sample", "--prefixes", "A",
                             "--base-ref", "origin/x", "--impl-path", bad, "--dry-run")
                self.assertNotEqual(r.returncode, 0)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertFalse((self.root / CFG).exists())

    def test_privacy_policy_option_removed(self):
        r = self.cli("init", "--root", str(self.root), "--app", "sample", "--prefixes", "A", "--privacy-policy")
        self.assertEqual(r.returncode, 2)

    def test_check_error_exit_code(self):
        init_cmd.run(self.root, "sample", ["A"], base_ref="origin/develop")
        self.write(MODEL, 'schema_version: "9.0"\n')
        r = self.cli("check", "--root", str(self.root))
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stdout.startswith(f"{ERR}\t{MODEL}\t"), r.stdout)

    def test_init_error_exit_code(self):
        r = self.cli("init", "--root", str(self.root), "--app", "BAD", "--prefixes", "A")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stderr.startswith("오류\t"))
        r = self.cli("check", "--root", str(self.root / "없음"))
        self.assertEqual(r.returncode, 1)

    def test_version(self):
        r = self.cli("version")
        self.assertEqual(r.stdout.splitlines(), [
            f"plugin\t{compat.plugin_version()}",
            f"config_version\t{compat.CONFIG_VERSION}",
            f"schema_version\t{compat.SCHEMA_VERSION}",
            f"readable_schema_versions\t{','.join(compat.READABLE_SCHEMA_VERSIONS)}",
        ])

    def test_vendored_yaml_wins_over_installed(self):
        """환경에 다른 yaml 패키지가 있어도 동봉본을 쓴다."""
        fake = self.root / "fake"
        (fake / "yaml").mkdir(parents=True)
        (fake / "yaml" / "__init__.py").write_text("raise ImportError('가짜 yaml을 가져왔다')\n")
        init_cmd.run(self.root, "sample", ["A"], base_ref="origin/develop")
        r = self.cli("check", "--root", str(self.root), env={"PYTHONPATH": str(fake)})
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "통과\n", ""))

    def test_no_bytecode_written(self):
        for cache in PLUGIN.rglob("__pycache__"):
            shutil.rmtree(cache)
        self.cli("init", "--root", str(self.root), "--app", "sample", "--prefixes", "A", "--base-ref", "origin/x")
        self.cli("check", "--root", str(self.root))
        self.assertEqual(list(PLUGIN.rglob("__pycache__")), [])


if __name__ == "__main__":
    unittest.main()
