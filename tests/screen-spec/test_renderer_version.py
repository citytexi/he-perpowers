"""렌더러 원본이 바뀌면 RENDERER_VERSION도 바뀌었는지 본다. 실행: python3 -m unittest discover -s tests/screen-spec

생성 파일 버전을 지키는 test_generated_version.py와 같은 구조다. 렌더러 원본이 바뀌면 같은 RENDERER_VERSION으로
다른 바이트가 나와, 배포 뒤 --check가 서로 다른 결과를 낸다. renderer-versions.txt에 `<버전> <원본 해시>`를 쌓는다.
"""
import hashlib
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat  # noqa: E402
from screen_spec.render import RENDERER_VERSION  # noqa: E402

RECORD = HERE / "renderer-versions.txt"


def renderer_sources():
    """출력 바이트를 정하는 파일(PLUGIN 기준 경로, 정렬)."""
    out = [p.relative_to(PLUGIN).as_posix() for pattern in ("scripts/screen_spec/render/*.py", "renderer/assets/*")
           for p in PLUGIN.glob(pattern) if p.is_file()]
    out += ["scripts/screen_spec/model/normal.py", "scripts/screen_spec/model/migrate.py", "scripts/screen_spec/model/schema.py",
            "scripts/screen_spec/lint/specdoc.py",
            "scripts/screen_spec/render_cmd.py", "scripts/screen_spec/lint/screens.py",
            "scripts/screen_spec/model/visibility.py", "scripts/screen_spec/model/readiness.py",
            "scripts/screen_spec/levels.py", "scripts/screen_spec/model/diff.py", "scripts/screen_spec/model/compare.py",
            "scripts/screen_spec/diff_cmd.py", "scripts/screen_spec/outfile.py", "scripts/screen_spec/compat.py"]
    return sorted(out)


def sources_sha256():
    """경로와 내용(CRLF를 LF로)을 이어 붙인 sha256. Windows 체크아웃에서도 같다."""
    h = hashlib.sha256()
    for rel in renderer_sources():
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


class RendererVersionTest(unittest.TestCase):
    def test_sources_exist(self):
        for rel in renderer_sources():
            self.assertTrue((PLUGIN / rel).is_file(), rel)
        self.assertIn("renderer/assets/viewer.js", renderer_sources())

    def test_record_is_current(self):
        digest = sources_sha256()
        rows = read_record()
        self.assertTrue(rows, f"{RECORD.name}가 비어 있다")
        last = rows[-1]
        if last == (RENDERER_VERSION, digest):
            return
        if last[0] == RENDERER_VERSION:
            self.fail(f"렌더러 원본이 바뀌었는데 RENDERER_VERSION이 {RENDERER_VERSION} 그대로다. "
                      f"RENDERER_VERSION을 올리고 {RECORD.name} 끝에 `<새 버전> {digest}`를 더한다")
        self.fail(f"RENDERER_VERSION이 {RENDERER_VERSION}인데 {RECORD.name}의 마지막 줄이 {last[0]}이다. "
                  f"RENDERER_VERSION을 올리고 `<새 버전> {digest}`를 더한다")

    def test_one_digest_per_version(self):
        rows = read_record()
        versions = [v for v, _ in rows]
        self.assertEqual(len(versions), len(set(versions)), "같은 버전이 두 줄에 있다")
        keys = [compat.version_key(v) for v in versions]
        self.assertNotIn(None, keys, "X.Y.Z 형식이 아닌 버전이 있다")
        self.assertEqual(keys, sorted(keys), "버전이 늘어나는 순서가 아니다")


if __name__ == "__main__":
    unittest.main()
