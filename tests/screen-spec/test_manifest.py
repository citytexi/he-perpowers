"""생성 목록 파일과 버전 비교 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat, manifest, yamlio  # noqa: E402

H = "a" * 64


def write(root, text):
    p = Path(root) / manifest.MANIFEST
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class ManifestTest(unittest.TestCase):
    def test_lf_sha256(self):
        self.assertEqual(manifest.lf_sha256(b"a\r\nb\n"), manifest.lf_sha256(b"a\nb\n"))
        self.assertNotEqual(manifest.lf_sha256(b"a\nb"), manifest.lf_sha256(b"a\nb\n"))

    def test_round_trip_preserves_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "manifest_version: 1\nfuture: {x: 1}\nfiles:\n"
                     f"  wiki/CLAUDE.md: {{plugin_version: '0.1.0', sha256: {H}, note: n}}\n")
            m = manifest.load(d)
            write(d, manifest.dumps(m))
            m2 = manifest.load(d)
        self.assertEqual(m2.extra, {"future": {"x": 1}})
        self.assertEqual(m2.files["wiki/CLAUDE.md"]["note"], "n")
        self.assertEqual(m2.files["wiki/CLAUDE.md"]["sha256"], H)

    def test_dumps_deterministic(self):
        a = {"plugin_version": "0.1.0", "sha256": H}
        b = {"plugin_version": "0.1.0", "sha256": "b" * 64}
        m1 = manifest.Manifest(1, {"wiki/CLAUDE.md": a, "wiki/conventions.md": b}, {})
        m2 = manifest.Manifest(1, {"wiki/conventions.md": b, "wiki/CLAUDE.md": a}, {})
        self.assertEqual(manifest.dumps(m1), manifest.dumps(m2))
        lines = manifest.dumps(m1).splitlines()
        self.assertEqual(lines[0], "# screen-spec sync가 관리한다. 고치지 않는다")
        self.assertEqual(lines[3], f'  wiki/CLAUDE.md: {{"plugin_version": "0.1.0", "sha256": "{H}"}}')

    def test_load_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(manifest.load(d))

    def test_empty_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, manifest.dumps(manifest.empty()))
            m = manifest.load(d)
        self.assertEqual((m.version, m.files, m.extra), (1, {}, {}))

    def test_load_errors(self):
        for text in ("manifest_version: 1\nfiles: []\n", "manifest_version: '1'\nfiles: {}\n",
                     "a: [\n", "- x\n", "manifest_version: 1\nfiles:\n  wiki/a.md: 3\n",
                     # 문자열이 아닌 키는 다시 쓸 때 dumps가 TypeError를 낸다. 읽을 때 형식 오류로 본다
                     "manifest_version: 1\nfiles: {}\n1: x\n",
                     "manifest_version: 1\nfiles:\n  wiki/a.md: {1: 2, a: 3}\n",
                     "manifest_version: 1\nfiles: {}\nx: {1: 2, a: 3}\n",
                     "manifest_version: 1\nfiles: {}\nx: [{1: 2}]\n"):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as d:
                write(d, text)
                with self.assertRaises(manifest.ManifestError) as cm:
                    manifest.load(d)
                self.assertNotIn("\n", str(cm.exception))

    def test_aliases_rejected(self):
        # 목록 파일은 기계가 쓰고 앵커·별칭을 쓰지 않는다. 별칭 폭탄도 빨리 거부한다
        import time
        bomb = "manifest_version: 1\nfiles: {}\na: &a [x, x, x, x, x, x, x, x, x]\n" + "".join(
            f"{chr(98 + i)}: &{chr(98 + i)} [" + ", ".join([f"*{chr(97 + i)}"] * 9) + "]\n" for i in range(9))
        for text in (bomb, "manifest_version: 1\nfiles: {}\nx: &a [*a]\n",
                     "manifest_version: 1\nfiles: {}\nx: &a 1\n", "manifest_version: &v 1\nfiles: {}\ny: *v\n",
                     "manifest_version: 1\nfiles: {}\nx: " + "[" * 5000 + "]" * 5000 + "\n"):
            with self.subTest(text=text[:60]), tempfile.TemporaryDirectory() as d:
                write(d, text)
                start = time.monotonic()
                with self.assertRaises(manifest.ManifestError) as cm:
                    manifest.load(d)
                self.assertLess(time.monotonic() - start, 5)
                self.assertNotIn("\n", str(cm.exception))

    def test_size_cap(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "manifest_version: 1\nfiles: {}\n# " + "x" * manifest.MAX_BYTES + "\n")
            with self.assertRaises(manifest.ManifestError):
                manifest.load(d)

    def test_symlink_or_special_rejected(self):
        import os
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as out:
            target = Path(out) / "m.yaml"
            target.write_text(manifest.dumps(manifest.empty()), encoding="utf-8")
            (Path(d) / "wiki").mkdir()
            os.symlink(target, Path(d) / manifest.MANIFEST)
            with self.assertRaises(manifest.ManifestError):
                manifest.load(d)
        if hasattr(os, "mkfifo"):
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "wiki").mkdir()
                os.mkfifo(Path(d) / manifest.MANIFEST)
                with self.assertRaises(manifest.ManifestError):
                    manifest.load(d)

    def test_unknown_value_round_trip(self):
        # 모르는 값의 C1 제어 문자·서로게이트는 이스케이프해 쓴다. 다시 읽으면 같은 값이다
        with tempfile.TemporaryDirectory() as d:
            write(d, 'manifest_version: 1\nfiles: {}\nfuture: {a: "x\\x85y\\u0080z", b: "\\ud800"}\n'
                     '"키 \\x85": 1\n')
            m = manifest.load(d)
            text = manifest.dumps(m)
            self.assertFalse(any(0x80 <= ord(c) <= 0x9f for c in text), text)
            write(d, text)
            self.assertEqual(manifest.load(d).extra, m.extra)

    def test_non_json_values_rejected(self):
        # 다시 쓰면 다른 값이 되는 값(날짜, 이진, NaN·무한대)은 읽을 때 거부한다
        for value in ("2026-11-25", "!!binary aGVsbG8=", ".nan", ".inf", "2026-11-25T10:00:00"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as d:
                write(d, f"manifest_version: 1\nfiles: {{}}\nfuture: {value}\n")
                with self.assertRaises(manifest.ManifestError):
                    manifest.load(d)

    def test_nfc_keys(self):
        import unicodedata
        nfd = unicodedata.normalize("NFD", "wiki/한글.md")
        with tempfile.TemporaryDirectory() as d:
            write(d, f'manifest_version: 1\nfiles:\n  "{nfd}": {{}}\n')
            self.assertEqual(list(manifest.load(d).files), [unicodedata.normalize("NFC", nfd)])


    def test_nfc_colliding_keys_rejected(self):
        import unicodedata
        nfc = "wiki/한글.md"
        nfd = unicodedata.normalize("NFD", nfc)
        with tempfile.TemporaryDirectory() as d:
            write(d, f'manifest_version: 1\nfiles:\n  "{nfd}": {{}}\n  "{nfc}": {{}}\n')
            with self.assertRaises(manifest.ManifestError):
                manifest.load(d)


class GitEnvTest(unittest.TestCase):
    def test_drops_repo_location_vars(self):
        import os
        from unittest import mock
        from screen_spec import gitenv
        # develop과 같은 넷만 뺀다. GIT_INDEX_FILE 등은 pre-commit 훅의 임시 인덱스를 읽으려고 남긴다
        drop = {k: "/x" for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_PREFIX", "GIT_COMMON_DIR")}
        keep = {k: "/y" for k in ("GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                                  "GIT_QUARANTINE_PATH")}
        with mock.patch.dict(os.environ, dict(drop, **keep), clear=False):
            os.environ.pop("GIT_SSH_COMMAND", None)
            env = gitenv.git_env()
        for k in drop:
            self.assertNotIn(k, env)
        for k, v in keep.items():
            self.assertEqual(env[k], v)
        # ssh 설정은 git_env가 바꾸지 않는다(init의 ls-remote만 따로 정한다)
        self.assertNotIn("GIT_SSH_COMMAND", env)


class SshBatchTest(unittest.TestCase):
    def test_batch_only_when_unconfigured(self):
        import os
        import subprocess
        from unittest import mock
        from screen_spec import init_cmd
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["git", "init", "-q", d], check=True)
            clean = {k: v for k, v in os.environ.items() if k not in ("GIT_SSH", "GIT_SSH_COMMAND")}
            with mock.patch.dict(os.environ, clean, clear=True):
                os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
                os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
                self.assertEqual(init_cmd._ssh_args(d), ["-c", "core.sshCommand=ssh -o BatchMode=yes"])
                for var in ("GIT_SSH", "GIT_SSH_COMMAND"):
                    with mock.patch.dict(os.environ, {var: "my-ssh"}):
                        self.assertEqual(init_cmd._ssh_args(d), [], var)
                subprocess.run(["git", "-C", d, "config", "core.sshCommand", "my-ssh"], check=True)
                self.assertEqual(init_cmd._ssh_args(d), [])


class FsutilTest(unittest.TestCase):
    def test_listed_unreadable_gitignore(self):
        import os
        from screen_spec import fsutil
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root는 권한 000 파일도 읽는다")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".gitignore"
            p.write_text("wiki/personal-private/\n", encoding="utf-8")
            p.chmod(0)
            try:
                self.assertFalse(fsutil.listed(d, "wiki/personal-private/"))
            finally:
                p.chmod(0o644)


class VersionTest(unittest.TestCase):
    def test_is_newer(self):
        self.assertTrue(compat.is_newer("0.10.0", "0.9.9"))
        self.assertFalse(compat.is_newer("0.1.0", "0.1.0"))
        self.assertTrue(compat.is_newer("x", "0.1.0"))
        self.assertFalse(compat.is_newer("0.1.0", "0.2.0"))

    def test_version_key(self):
        self.assertEqual(compat.version_key("0.2.0"), (0, 2, 0))
        self.assertIsNone(compat.version_key("0.2"))
        self.assertIsNone(compat.version_key(None))

    def test_dump_flow(self):
        self.assertEqual(yamlio.dump_flow({"b": "한", "a": 1}), '{"a": 1, "b": "한"}')


if __name__ == "__main__":
    unittest.main()
