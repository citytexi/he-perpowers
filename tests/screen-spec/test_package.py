"""배포물 검사: 마켓플레이스·플러그인 매니페스트, 동봉 라이브러리, 플러그인에 실리는 파일."""
import hashlib
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
VENDOR = PLUGIN / "scripts" / "_vendor"


class ManifestTest(unittest.TestCase):
    def test_marketplace_points_to_plugin(self):
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual(market["name"], "he-perpowers")
        self.assertTrue(market["owner"]["name"])
        entries = {p["name"]: p for p in market["plugins"]}
        entry = entries["screen-spec"]
        self.assertTrue(entry["source"].startswith("./"))
        self.assertEqual((REPO / entry["source"]).resolve(), PLUGIN)
        self.assertNotIn("version", entry, "버전은 plugin.json 한 곳에만 둔다")

    def test_plugin_manifest(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "screen-spec")
        self.assertRegex(manifest["version"], r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
        self.assertEqual(manifest["license"], "MIT")
        self.assertTrue((PLUGIN / "LICENSE").is_file())

    def test_skills_have_frontmatter(self):
        for skill in PLUGIN.glob("skills/*/SKILL.md"):
            with self.subTest(skill=skill.parent.name):
                text = skill.read_text(encoding="utf-8")
                m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
                self.assertIsNotNone(m)
                self.assertRegex(m.group(1), r"(?m)^name: " + re.escape(skill.parent.name) + "$")
                self.assertRegex(m.group(1), r"(?m)^description: .+")

    def test_docs_ship_with_plugin(self):
        """스킬과 메시지가 가리키는 문서는 플러그인 폴더 안에 있어야 한다. 캐시에는 플러그인 폴더만 복사된다."""
        for name in ["storage-rules.md", "install.md", "wiki-rules.md", "wiki-conventions.md",
                     "checklist.yaml"]:
            self.assertTrue((PLUGIN / "docs" / name).is_file(), name)
        for path in list(PLUGIN.glob("skills/*/SKILL.md")) + list(PLUGIN.glob("scripts/screen_spec/*.py")):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("docs/screen-spec/", text, path)

    def test_no_tests_or_bytecode_in_plugin(self):
        """GitHub 설치는 추적 파일만 받는다. 플러그인 폴더에 테스트와 바이트코드가 추적되면 안 된다."""
        tracked = subprocess.run(["git", "-C", str(REPO), "ls-files", "plugins/screen-spec"],
                                 capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertTrue(tracked)
        self.assertEqual([f for f in tracked if f.endswith(".pyc") or "/tests/" in f], [])


class VendorTest(unittest.TestCase):
    def test_vendored_files_match_checksums(self):
        expected = {}
        for line in (VENDOR / "SHA256SUMS").read_text().splitlines():
            digest, rel = line.split(maxsplit=1)
            expected[rel] = digest
        actual = {
            p.relative_to(VENDOR).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((VENDOR / "yaml").rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts
        }
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
