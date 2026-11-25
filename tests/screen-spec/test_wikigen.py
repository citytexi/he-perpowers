"""위키 생성기 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat, wikigen  # noqa: E402

TEXT = ("a\n<!-- screen-spec:if private_pages -->\nP\n<!-- screen-spec:end -->\n"
        "<!-- screen-spec:if not private_pages -->\nN\n<!-- screen-spec:end -->\n"
        "<!-- screen-spec:impl_paths -->\nz\n")


class RenderTest(unittest.TestCase):
    def test_render_markers(self):
        self.assertEqual(wikigen.render(TEXT, wikigen.WikiSettings()),
                         "a\nN\n이 저장소는 구현 문서 경로를 지정하지 않았다.\nz\n")
        s = wikigen.WikiSettings(impl_paths=("app/docs/",), private_pages=True)
        self.assertEqual(wikigen.render(TEXT, s), "a\nP\n- `app/docs/`\nz\n")

    def test_render_errors(self):
        d = wikigen.WikiSettings()
        for bad in ("<!-- screen-spec:if private_pages -->\nx\n",
                    "x\n<!-- screen-spec:end -->\n",
                    "<!-- screen-spec:if unknown_key -->\nx\n<!-- screen-spec:end -->\n"):
            with self.assertRaises(ValueError):
                wikigen.render(bad, d)


class SettingsTest(unittest.TestCase):
    def test_settings_from_config(self):
        d = wikigen.WikiSettings()
        for cfg in (None, {}, {"wiki": {}}):
            self.assertEqual(wikigen.settings_from_config(cfg), d)
        s = wikigen.settings_from_config({"wiki": {"impl_paths": ["./a", "a/"]}})
        self.assertEqual(s.impl_paths, ("a/",))
        for bad in ({"impl_paths": "a"}, {"impl_paths": [1]}, {"impl_paths": [".."]},
                    {"private_pages": "yes"}, {"mask_names": 1}):
            with self.assertRaises(wikigen.WikiSettingsError):
                wikigen.settings_from_config({"wiki": bad})

    def test_fingerprint(self):
        a = wikigen.settings_from_config({"wiki": {"impl_paths": ["a", "b"]}})
        b = wikigen.settings_from_config({"wiki": {"impl_paths": ["b", "a"]}})
        self.assertEqual(wikigen.fingerprint(a), wikigen.fingerprint(b))
        c = wikigen.settings_from_config({"wiki": {"impl_paths": ["a", "b"], "mask_names": True}})
        self.assertNotEqual(wikigen.fingerprint(a), wikigen.fingerprint(c))

    def test_needs_private_dir(self):
        self.assertFalse(wikigen.WikiSettings().needs_private_dir)
        self.assertTrue(wikigen.WikiSettings(mask_names=True).needs_private_dir)


class GenerateTest(unittest.TestCase):
    def test_generate_deterministic_and_lf(self):
        s = wikigen.WikiSettings()
        a, b = wikigen.generate(s), wikigen.generate(s)
        self.assertEqual(a, b)
        self.assertIn("wiki/conventions.md", a)
        self.assertIn("wiki/CLAUDE.md", a)
        self.assertIn("wiki/templates/source.md", a)
        ver = compat.plugin_version().encode()
        for key, data in a.items():
            self.assertNotIn(b"\r", data, key)
            self.assertNotIn(ver, data, key)
            self.assertNotIn(b"<!-- screen-spec:", data, key)

    def test_only_conventions_depends_on_config(self):
        a = wikigen.generate(wikigen.WikiSettings())
        b = wikigen.generate(wikigen.WikiSettings(("x/",), True, True))
        self.assertEqual({k for k in a if a[k] != b[k]}, set(wikigen.CONFIG_DEPENDENT))

    def test_retired(self):
        self.assertEqual(wikigen.retired(), [])


if __name__ == "__main__":
    unittest.main()
