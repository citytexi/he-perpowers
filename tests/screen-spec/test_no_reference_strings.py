"""범용화 검사: 플러그인 파일 내용과 경로에 참고 위키 전용 문자열이 없는지 본다."""
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
# 설계 5.6의 FORBIDDEN 범주. 화면 ID(A-001 등)와 ios-는 예시·일반 문장에 쓰여서 넣지 않는다.
FORBIDDEN: tuple[str, ...] = (
    "parfait", "파르페",
    "team-yg", "teamyg", "pesonal-agent", "teamyg-android",
    "dsn-", "aos-",
    "토핑", "무한파르페",
    "sync-teamyg",
)


def _norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def find_forbidden(root: Path) -> list[tuple[str, str]]:
    """root 아래 파일의 경로와 UTF-8 내용에서 FORBIDDEN 문자열을 찾는다. _vendor/는 건너뛴다."""
    needles = [_norm(f) for f in FORBIDDEN]
    hits: list[tuple[str, str]] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if "_vendor" in rel.parts:
            continue
        rel_text = unicodedata.normalize("NFC", rel.as_posix())
        for needle in needles:
            if needle in _norm(rel_text):
                hits.append((rel_text, needle))
        try:
            body = _norm(path.read_bytes().decode("utf-8"))
        except UnicodeDecodeError:
            continue  # 바이너리 파일은 내용 검사에서 뺀다
        for needle in needles:
            if needle in body:
                hits.append((rel_text, needle))
    return hits


class ReferenceStringTest(unittest.TestCase):
    def test_plugin_has_no_reference_strings(self):
        hits = find_forbidden(PLUGIN)
        self.assertEqual(hits, [], "참고 위키 전용 문자열이 플러그인에 있다 (파일, 문자열): %r" % (hits,))

    def test_scenarios_have_no_reference_strings(self):
        hits = find_forbidden(REPO / "tests" / "screen-spec" / "scenarios")
        self.assertEqual(hits, [], "참고 위키 전용 문자열이 시나리오에 있다 (파일, 문자열): %r" % (hits,))

    def test_forbidden_list_catches(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("Parfait", encoding="utf-8")
            (root / "b.md").write_text(unicodedata.normalize("NFD", "파르페"), encoding="utf-8")
            (root / unicodedata.normalize("NFD", "파르페.txt")).write_text("ok", encoding="utf-8")
            hits = find_forbidden(root)
        self.assertCountEqual(hits, [
            ("a.md", "parfait"),
            ("b.md", "파르페"),
            ("파르페.txt", "파르페"),
        ])


if __name__ == "__main__":
    unittest.main()
