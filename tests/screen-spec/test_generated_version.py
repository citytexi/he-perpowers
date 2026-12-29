"""생성 원본이 바뀌면 플러그인 버전도 바뀌었는지 본다(#16). 실행: python3 -m unittest discover -s tests/screen-spec

마켓플레이스는 develop을 배포한다. 생성 원본이 바뀌었는데 plugin.json 버전이 그대로면, 서로 다른 시점에 설치한
팀원들이 같은 버전 표기로 서로의 sync 결과를 되돌린다. 목록 항목의 plugin_version 비교(sync 행 1)가 막지 못한다.

generated-versions.txt에 `<버전> <생성 원본 해시>`를 한 줄씩 쌓는다. 마지막 줄은 현재 버전·해시와 같아야 하고,
한 버전에 해시는 하나다. 그래서 생성 원본을 바꾸면 plugin.json 버전을 올리고 새 줄을 더해야 한다.
"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat  # noqa: E402

RECORD = HERE / "generated-versions.txt"


def generator_sources():
    """생성 파일의 내용과 은퇴 목록을 정하는 파일(PLUGIN 기준 경로). wikigen.generate·retired가 읽는 것과 그 코드."""
    fixed = ["templates/wiki-claude.md", "docs/wiki-conventions.md", "templates/retired.yaml",
             "scripts/screen_spec/wikigen.py"]
    templates = sorted(p.relative_to(PLUGIN).as_posix() for p in (PLUGIN / "templates" / "wiki").glob("*.md"))
    return sorted(fixed + templates)


def sources_sha256():
    """경로와 내용(CRLF를 LF로)을 이어 붙인 sha256. Windows 체크아웃에서도 같다."""
    h = hashlib.sha256()
    for rel in generator_sources():
        h.update(rel.encode("utf-8") + b"\0")
        h.update((PLUGIN / rel).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def read_record():
    rows = []
    for line in RECORD.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            version, digest = line.split()
            rows.append((version, digest))
    return rows


class GeneratedVersionTest(unittest.TestCase):
    def test_sources_exist(self):
        for rel in generator_sources():
            self.assertTrue((PLUGIN / rel).is_file(), rel)

    def test_record_is_current(self):
        version, digest = compat.plugin_version(), sources_sha256()
        rows = read_record()
        self.assertTrue(rows, f"{RECORD.name}가 비어 있다")
        last = rows[-1]
        if last == (version, digest):
            return
        if last[0] == version:
            self.fail(f"생성 원본이 바뀌었는데 플러그인 버전이 {version} 그대로다. "
                      f"plugins/screen-spec/.claude-plugin/plugin.json의 version을 올리고 "
                      f"{RECORD.name} 끝에 `<새 버전> {digest}`를 더한다")
        self.fail(f"플러그인 버전이 {version}인데 {RECORD.name}의 마지막 줄이 {last[0]}이다. "
                  f"끝에 `{version} {digest}`를 더한다")

    def test_one_digest_per_version(self):
        # 한 버전에 해시를 둘 두면 같은 버전 표기로 다른 내용을 쓰게 된다. 버전은 늘어나기만 한다
        rows = read_record()
        versions = [v for v, _ in rows]
        self.assertEqual(len(versions), len(set(versions)), "같은 버전이 두 줄에 있다")
        keys = [compat.version_key(v) for v in versions]
        self.assertNotIn(None, keys, "X.Y.Z 형식이 아닌 버전이 있다")
        self.assertEqual(keys, sorted(keys), "버전이 늘어나는 순서가 아니다")

    def test_marketplace_has_no_version(self):
        # 버전은 plugin.json 한 곳에만 둔다. 마켓플레이스에 따로 적으면 둘이 어긋날 수 있다
        market = json.loads((HERE.parents[1] / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        for plugin in market["plugins"]:
            self.assertNotIn("version", plugin)


if __name__ == "__main__":
    unittest.main()
