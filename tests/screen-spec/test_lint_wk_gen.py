"""WK-09, 10 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k wk_gen"""
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import CFG, CONV, EXAMPLE, MAN, only, with_settings  # noqa: E402
from screen_spec import compat, init_cmd, manifest, wikigen  # noqa: E402

ERR, WARN = "오류", "경고"
SOURCE_T = "wiki/templates/source.md"
SCREEN_T = "wiki/templates/screen.md"
PRIVATE = wikigen.PRIVATE_DIR
SECRET = PRIVATE + "a.md"
SECRET_TEXT = "---\ntags: [private]\nupdated: 2026-11-25\n---\n\n# 비공개\n\n연락처 kim@example.com\n"


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def man_with(fn):
    """예시 MAN을 읽어 fn(Manifest)로 고친 직렬화."""
    man = manifest.load(EXAMPLE)
    fn(man)
    return manifest.dumps(man)


def hit(rule, level, path, n=1):
    return Counter({(rule, level, path): n})


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=lintcase._ENV)


class Base(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.n = 0

    def new_dir(self):
        self.n += 1
        d = self.dir / str(self.n)
        d.mkdir()
        return d

    def lint(self, edits=None, **kw):
        root, sha = lintcase.make_repo(self.new_dir(), edits, **kw)
        return lintcase.lint(root, sha, rules=None)

    def wk(self, edits=None, **kw):
        return only(self.lint(edits, **kw)[1], "WK-09", "WK-10")


class GeneratedTest(Base):
    def test_example_clean(self):
        self.assertEqual(self.wk(), Counter())

    def test_hand_edited(self):
        self.assertEqual(self.wk({CONV: read(CONV) + "손으로 더한 줄\n"}), hit("WK-09", WARN, CONV))

    def test_not_listed(self):
        def drop(man):
            del man.files[SOURCE_T]
        self.assertEqual(self.wk({MAN: man_with(drop)}), hit("WK-09", WARN, SOURCE_T))

    def test_missing(self):
        self.assertEqual(self.wk({SCREEN_T: None}), hit("WK-09", WARN, SCREEN_T))

    def test_config_changed(self):
        cfg = with_settings(mask_names=True)
        edits = {CFG: cfg[CFG], ".gitignore": cfg[".gitignore"]}
        self.assertEqual(self.wk(edits), hit("WK-09", ERR, CONV))

    def test_fingerprint_only_stale(self):
        # 내용은 현재 설정으로 만든 것과 같고 목록 지문만 옛것이거나 없다: 계약 파일이 옛 설정을 말하지 않으므로 경고
        old_fp = wikigen.fingerprint(wikigen.WikiSettings())
        for mode in ("old", "missing"):
            with self.subTest(mode=mode):
                edits = with_settings(mask_names=True)
                from screen_spec import yamlio
                files = yamlio.load_text(edits[MAN])["files"]
                if mode == "old":
                    files[CONV]["config_sha256"] = old_fp
                else:
                    del files[CONV]["config_sha256"]
                edits[MAN] = manifest.dumps(manifest.Manifest(1, files, {}))
                root, sha = lintcase.make_repo(self.new_dir(), edits)
                from screen_spec import lint as lintpkg
                got = [(i.level, i.path, i.message) for i in lintpkg.run(root, sha) if i.rule == "WK-09"]
                self.assertEqual([g[:2] for g in got], [(WARN, CONV)], got)
                self.assertIn("목록만 옛 지문", got[0][2])

    def test_fingerprint_missing_content_differs(self):
        # config_sha256 키가 없는 옛 항목은 플러그인 업데이트 차이로 본다. 내용이 달라도 오류가 아니라 경고
        cfg = with_settings(mask_names=True)

        def drop(man):
            del man.files[CONV]["config_sha256"]
        edits = {CFG: cfg[CFG], ".gitignore": cfg[".gitignore"], MAN: man_with(drop)}
        self.assertEqual(self.wk(edits), hit("WK-09", WARN, CONV))

    def test_hand_edited_and_config_changed(self):
        # 설계 5.3 표 순서: 해시(손으로 고침) 행이 설정 지문 행보다 먼저다. sync는 손으로 고친 파일을 거부한다
        cfg = with_settings(mask_names=True)
        edits = {CFG: cfg[CFG], ".gitignore": cfg[".gitignore"], CONV: read(CONV) + "손으로 더한 줄\n"}
        root, sha = lintcase.make_repo(self.new_dir(), edits)
        from screen_spec import lint as lintpkg
        got = [(i.level, i.path, i.message) for i in lintpkg.run(root, sha) if i.rule == "WK-09"]
        self.assertEqual(len(got), 1, got)
        self.assertEqual(got[0][:2], (WARN, CONV))
        self.assertIn("사람이 고친 생성 파일", got[0][2])
        # sync 행 5와 같은 방법을 안내한다: 커밋 전이면 git에서 되돌리고 sync, 커밋했으면 sync --force
        from screen_spec import manifest
        self.assertIn(manifest.hand_edited_fix(CONV), got[0][2])
        self.assertIn(f"`git checkout -- {CONV}`", got[0][2])
        self.assertIn("`screen-spec sync --force`", got[0][2])

    def test_newer_manifest_version(self):
        text = read(MAN).replace("manifest_version: 1\n", "manifest_version: 2\n")
        # 생성 파일 하나를 지워도 다른 WK-09 줄은 없다(목록을 이해할 수 없으므로 파일별 판정을 하지 않는다)
        self.assertEqual(self.wk({MAN: text, SCREEN_T: None}), hit("WK-09", WARN, MAN))

    def test_newer_manifest_version_other_shape(self):
        # 더 새 형식의 files 모양은 모른다. 모양을 보기 전에 버전을 보고 경고 하나만 낸다
        text = f"{manifest.HEADER}\nmanifest_version: 2\nfiles: []\n"
        self.assertEqual(self.wk({MAN: text}), hit("WK-09", WARN, MAN))

    def test_newer_entry_version(self):
        def newer(man):
            man.files[CONV]["plugin_version"] = "99.0.0"
        # 손으로 고쳐도 버전 줄 하나만 낸다(첫 행만)
        edits = {MAN: man_with(newer), CONV: read(CONV) + "더 새 플러그인 내용\n"}
        self.assertEqual(self.wk(edits), hit("WK-09", WARN, CONV))

    def test_unreadable_entry_version(self):
        def bad(man):
            man.files[CONV]["plugin_version"] = "abc"
        root, sha = lintcase.make_repo(self.new_dir(), {MAN: man_with(bad)})
        from screen_spec import lint as lintpkg
        got = [(i.level, i.path, i.message) for i in lintpkg.run(root, sha) if i.rule == "WK-09"]
        self.assertEqual([g[:2] for g in got], [(WARN, CONV)], got)
        self.assertIn("plugin_version을 읽을 수 없다", got[0][2])

    def test_old_generated_content(self):
        old = (read(CONV) + "옛 플러그인이 만든 내용\n").encode("utf-8")

        def rehash(man):
            man.files[CONV]["sha256"] = manifest.lf_sha256(old)
        got = self.wk({CONV: old, MAN: man_with(rehash)})
        self.assertEqual(got, hit("WK-09", WARN, CONV))

    def test_unknown_entry(self):
        def future(man):
            man.files["wiki/future.md"] = {"plugin_version": "99.0.0", "sha256": "0" * 64}
        self.assertEqual(self.wk({MAN: man_with(future)}), Counter())

    def test_unknown_entry_is_generated_page(self):
        # 더 새 플러그인이 만든 생성 파일은 일반 페이지가 아니다. 프론트매터·링크 검사를 하지 않고 WK-01만 본다
        def future(man):
            man.files["wiki/README.md"] = {"plugin_version": "99.0.0", "sha256": "0" * 64}
        edits = {MAN: man_with(future), "wiki/README.md": "# 안내\n\n[[nothere]] kim@example.com\n"}
        _, got = self.lint(edits)
        mine = Counter({k: v for k, v in got.items() if k[2] == "wiki/README.md"})
        self.assertEqual(mine, hit("WK-01", ERR, "wiki/README.md"))

    def test_tombstone_entry(self):
        # 묘비 항목은 은퇴 기록이다. 모르는 항목으로 경고하지 않고, 그 경로의 파일은 일반 페이지로 검사한다(#16)
        page = "wiki/concepts/bad.md"
        for version in (compat.plugin_version(), "99.0.0"):
            with self.subTest(version=version):
                def add(man):
                    man.files[page] = {"plugin_version": version, "retired": True}
                self.assertEqual(self.wk({MAN: man_with(add)}), Counter())
                _, got = self.lint({MAN: man_with(add), page: "# 나쁨\n\n[[nothere]]\n"})
                mine = Counter({k: v for k, v in got.items() if k[2] == page})
                self.assertEqual(only(mine, "WK-09"), Counter())
                self.assertIn(("WK-02", ERR, page), mine)

    def test_tombstone_on_generated_path(self):
        # 생성 파일 경로의 묘비: 더 새 플러그인이 은퇴시켰으면 업데이트 안내, 아니면 목록에 없는 생성 파일과 같다
        def newer(man):
            man.files[CONV] = {"plugin_version": "99.0.0", "retired": True}
        self.assertEqual(self.wk({MAN: man_with(newer)}), hit("WK-09", WARN, CONV))

        def current(man):
            man.files[CONV] = {"plugin_version": compat.plugin_version(), "retired": True}
        _, got = self.lint({MAN: man_with(current)})
        self.assertEqual(only(got, "WK-09"), hit("WK-09", WARN, CONV))

    def test_current_version_unknown_entry_not_generated(self):
        # 현재 버전으로 적힌 모르는 항목은 더 새 플러그인의 것이 아니다. 일반 페이지로 검사하고 WK-09 경고를 더한다
        bad = "wiki/concepts/bad.md"
        for version, generated in ((compat.plugin_version(), False), ("99.0.0", True)):
            with self.subTest(version=version):
                def add(man):
                    man.files[bad] = {"plugin_version": version, "sha256": "0" * 64}
                _, got = self.lint({MAN: man_with(add), bad: "# 나쁨\n\n[[nothere]]\n"})
                mine = Counter({k: v for k, v in got.items() if k[2] == bad})
                if generated:
                    self.assertEqual(mine, Counter())
                else:
                    self.assertEqual(only(mine, "WK-09"), hit("WK-09", WARN, bad))
                    self.assertIn(("WK-02", ERR, bad), mine)
                    self.assertIn(("WK-03", ERR, bad), mine)

    def test_broken_manifest(self):
        self.assertEqual(self.wk({MAN: "files: [\n", SCREEN_T: None}), hit("WK-09", ERR, MAN))

    def test_crlf(self):
        edits = {}
        for rel in list(wikigen.generate(wikigen.WikiSettings())) + [MAN]:
            edits[rel] = (EXAMPLE / rel).read_bytes().replace(b"\n", b"\r\n")
        self.assertEqual(self.wk(edits), Counter())

    def test_bad_wiki_settings_skip(self):
        # WK-14가 설정 오류를 낸다. WK-09·10은 돌지 않는다
        edits = {CFG: read(CFG).replace("  impl_paths: []\n", "  impl_paths: docs\n"), SCREEN_T: None}
        self.assertNotEqual(edits[CFG], read(CFG))
        _, got = self.lint(edits)
        self.assertEqual(only(got, "WK-09", "WK-10"), Counter())
        self.assertEqual(only(got, "WK-14"), hit("WK-14", ERR, CFG))


class PrivateTest(Base):
    def test_not_ignored(self):
        edits = with_settings(private_pages=True)
        edits[".gitignore"] = read(".gitignore")
        self.assertEqual(self.wk(edits), hit("WK-10", ERR, PRIVATE))

    def test_partly_ignored(self):
        # 폴더 안의 어떤 이름이라도 무시되지 않으면 오류다. 확장자 없는 이름만 보면 notes.md가 새어 나간다
        for ignore in ("wiki/personal-private/*\n!wiki/personal-private/*.*\n",
                       "wiki/personal-private/**/*.md\n"):
            with self.subTest(ignore=ignore):
                edits = with_settings(private_pages=True)
                edits[".gitignore"] = read(".gitignore") + ignore
                self.assertEqual(self.wk(edits), hit("WK-10", ERR, PRIVATE))

    def test_untracked_not_ignored_file(self):
        # 폴더 규칙과 별개로, 무시되지 않은 채 추적되지 않는 파일이 있으면 그 파일에 오류
        edits = with_settings(private_pages=True)
        edits[".gitignore"] = read(".gitignore") + "wiki/personal-private/*\n!wiki/personal-private/*.*\n"
        root, sha = lintcase.make_repo(self.new_dir(), edits)
        (root / PRIVATE / "notes.txt").parent.mkdir(parents=True, exist_ok=True)
        (root / PRIVATE / "notes.txt").write_text("비공개\n", encoding="utf-8")
        _, got = lintcase.lint(root, sha, rules=None)
        self.assertEqual(only(got, "WK-10"), hit("WK-10", ERR, PRIVATE) + hit("WK-10", ERR, PRIVATE + "notes.txt"))

    def test_personal_excludes_not_counted(self):
        # 전역 excludesFile이나 .git/info/exclude는 사람마다 달라 팀원 컴퓨터에서는 무시되지 않는다(#16).
        # 저장소 .gitignore로 무시되지 않으면 오류다
        for where in ("excludesFile", "info/exclude"):
            with self.subTest(where=where):
                edits = with_settings(private_pages=True)
                edits[".gitignore"] = read(".gitignore")
                root, sha = lintcase.make_repo(self.new_dir(), edits)
                if where == "excludesFile":
                    personal = root.parent / f"{root.name}-personal-ignore"
                    personal.write_text("wiki/personal-private/\n", encoding="utf-8")
                    git(root, "config", "core.excludesFile", str(personal))
                else:
                    (root / ".git/info/exclude").write_text("wiki/personal-private/\n", encoding="utf-8")
                (root / PRIVATE / "notes.md").parent.mkdir(parents=True, exist_ok=True)
                (root / PRIVATE / "notes.md").write_text("비공개\n", encoding="utf-8")
                _, got = lintcase.lint(root, sha, rules=None)
                self.assertEqual(only(got, "WK-10"),
                                 hit("WK-10", ERR, PRIVATE) + hit("WK-10", ERR, PRIVATE + "notes.md"))

    def test_nested_gitignore_counts(self):
        # 하위 폴더의 .gitignore도 저장소에 커밋되므로 무시로 센다
        edits = with_settings(private_pages=True)
        edits[".gitignore"] = read(".gitignore")
        edits["wiki/.gitignore"] = "personal-private/\n"
        self.assertEqual(self.wk(edits), Counter())

    def test_tracked(self):
        root, sha = lintcase.make_repo(self.new_dir(), with_settings(mask_names=True))
        (root / SECRET).parent.mkdir(parents=True, exist_ok=True)
        (root / SECRET).write_text(SECRET_TEXT, encoding="utf-8")
        git(root, "add", "-f", SECRET)
        git(root, "commit", "-q", "-m", "secret")
        _, got = lintcase.lint(root, sha, rules=None)
        self.assertEqual(only(got, "WK-09", "WK-10"), hit("WK-10", ERR, SECRET))
        # 추적되는 비공개 페이지는 일반 위키 페이지처럼 검사한다
        self.assertEqual(only(got, "WK-01"), hit("WK-01", ERR, SECRET))

    def test_off(self):
        self.assertEqual(self.wk(), Counter())
        self.assertNotIn(PRIVATE, read(".gitignore"))

    def test_not_git(self):
        _, got = self.lint(with_settings(private_pages=True), git=False)
        self.assertEqual(only(got, "WK-09", "WK-10"), hit("WK-10", WARN, PRIVATE))
        self.assertEqual(only(got, "SS-16"), hit("SS-16", WARN, "raw/"))


class InitLintTest(Base):
    def init_repo(self):
        root = self.new_dir()
        git(root, "init", "-q")
        init_cmd.run(root, app="sample", prefixes=["A"], base_ref=None)
        return root

    def errors(self, root):
        code, got = lintcase.lint(root, None, rules=None)
        return code, Counter({k: v for k, v in got.items() if k[1] == ERR})

    def test_init_lint_clean(self):
        self.assertEqual(self.errors(self.init_repo()), (0, Counter()))

    def test_init_with_report(self):
        root = self.init_repo()
        text = (compat.PLUGIN_ROOT / "templates" / "wiki" / "synthesis-lint.md").read_text(encoding="utf-8")
        (root / "wiki/synthesis/lint-2026-11-25.md").write_text(text.replace("YYYY-MM-DD", "2026-11-25"),
                                                                encoding="utf-8")
        self.assertEqual(self.errors(root), (0, Counter()))


if __name__ == "__main__":
    unittest.main()
