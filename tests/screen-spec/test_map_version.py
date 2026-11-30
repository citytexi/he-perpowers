"""지도 원본이 바뀌면 MAP_VERSION도 바뀌었는지 본다. 실행: python3 -m unittest discover -s tests/screen-spec

test_renderer_version.py와 같은 구조다. map-versions.txt에 `<버전> <원본 해시>`를 쌓는다.
"""
import hashlib
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec.map_cmd import MAP_VERSION  # noqa: E402

RECORD = HERE / "map-versions.txt"


def map_sources():
    """지도 본문을 정하는 파일(PLUGIN 기준 경로, 정렬). 노드 상태를 정하는 검증·스키마·옛 형식 변환도 넣는다."""
    schemas = [f"schema/{p.name}" for p in (PLUGIN / "schema").glob("*.json")]
    return sorted(["scripts/screen_spec/model/flowmap.py", "scripts/screen_spec/map_cmd.py",
                   "scripts/screen_spec/model/normal.py", "scripts/screen_spec/model/__init__.py",
                   "scripts/screen_spec/model/validate.py", "scripts/screen_spec/model/schema.py",
                   "scripts/screen_spec/model/migrate.py", *schemas, "scripts/screen_spec/lint/screens.py",
                   "scripts/screen_spec/lint/wk_sources.py", "scripts/screen_spec/lint/ss_model.py",
                   "scripts/screen_spec/lint/ss_refs.py", "scripts/screen_spec/lint/wiki.py",
                   "scripts/screen_spec/yamlio.py", "scripts/screen_spec/lint/core.py",
                   "scripts/screen_spec/compat.py", "scripts/screen_spec/levels.py"])


def sources_sha256():
    """경로와 내용(CRLF를 LF로)을 이어 붙인 sha256. Windows 체크아웃에서도 같다."""
    h = hashlib.sha256()
    for rel in map_sources():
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


class MapVersionTest(unittest.TestCase):
    def test_sources_exist(self):
        for rel in map_sources():
            self.assertTrue((PLUGIN / rel).is_file(), rel)
        self.assertIn("scripts/screen_spec/map_cmd.py", map_sources())

    def test_sources_cover_status_modules(self):
        # 노드 상태(현행·정리 전)를 정하는 검증·스키마·옛 형식 변환도 지도 원본이다
        for rel in ["scripts/screen_spec/model/__init__.py", "scripts/screen_spec/model/validate.py",
                    "scripts/screen_spec/model/schema.py", "scripts/screen_spec/model/migrate.py",
                    *[f"schema/{p.name}" for p in sorted((PLUGIN / "schema").glob("*.json"))]]:
            self.assertIn(rel, map_sources())

    def test_record_is_current(self):
        digest = sources_sha256()
        rows = read_record()
        self.assertTrue(rows, f"{RECORD.name}가 비어 있다")
        last = rows[-1]
        if last == (MAP_VERSION, digest):
            return
        if last[0] == MAP_VERSION:
            self.fail(f"지도 원본이 바뀌었는데 MAP_VERSION이 {MAP_VERSION} 그대로다. 아직 배포 전이면 {RECORD.name}의 "
                      f"{MAP_VERSION} 줄 digest를 {digest}로 고친다. 배포 뒤면 MAP_VERSION을 올리고 `<새 버전> {digest}`를 더한다")
        self.fail(f"MAP_VERSION이 {MAP_VERSION}인데 {RECORD.name}의 마지막 줄이 {last[0]}이다. "
                  f"`{MAP_VERSION} {digest}`를 더한다")


if __name__ == "__main__":
    unittest.main()
