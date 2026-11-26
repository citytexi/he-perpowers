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
