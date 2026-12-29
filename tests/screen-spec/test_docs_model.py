"""화면 모델 문서(docs/screen-model.md)가 검증된 fixture·스키마와 어긋나지 않는지 본다.

실행: python3 -m unittest discover -s tests/screen-spec -k docs_model
"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "screen-spec"
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec.model import readiness  # noqa: E402
from screen_spec.model.schema import ELEMENT_TYPES, OVERLAY_KINDS, SCHEMA_VERSION  # noqa: E402

DOC = PLUGIN / "docs" / "screen-model.md"
FX = Path(__file__).resolve().parent / "fixtures" / "model-0.2" / "A-001-스플래시-기획-v0.1.0.screen.yaml"
TYPES_HEADING = "## 요소 종류"


def _first_yaml_block(text):
    m = re.search(r"^```yaml\n(.*?)^```$", text, re.S | re.M)
    return m.group(1) if m else None


def _types_column(text):
    """`## 요소 종류` 섹션 첫 표의 첫 열 값(백틱 제거). 섹션이나 표가 없으면 None."""
    lines = text.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if ln.strip() == TYPES_HEADING)
    except StopIteration:
        return None
    rows = []
    for ln in lines[start + 1:]:
        if ln.startswith("## "):
            break
        if ln.startswith("|"):
            rows.append([c.strip() for c in ln.strip().strip("|").split("|")])
        elif rows:
            break
    if len(rows) < 3:
        return None
    return [r[0].strip("`") for r in rows[2:]]


class DocsModelTest(unittest.TestCase):
    def setUp(self):
        self.assertTrue(DOC.is_file(), f"{DOC} 가 없다")
        self.text = DOC.read_text(encoding="utf-8")

    def test_doc_example_matches_fixture(self):
        block = _first_yaml_block(self.text)
        self.assertIsNotNone(block, "첫 ```yaml 블록이 없다")
        self.assertEqual(block, FX.read_text(encoding="utf-8"))

    def test_doc_lists_all_types(self):
        col = _types_column(self.text)
        self.assertIsNotNone(col, f"{TYPES_HEADING} 표가 없다")
        self.assertEqual(len(col), len(set(col)), "요소 종류 표에 같은 종류가 두 번 있다")
        self.assertEqual(set(col), set(ELEMENT_TYPES))

    def test_storage_rules_lists_all_ds_rules(self):
        text = (PLUGIN / "docs" / "storage-rules.md").read_text(encoding="utf-8")
        for rule, (level, _title) in readiness.RULES.items():
            row = re.search(rf"^\| {rule} \| (\S+) \|", text, re.M)
            self.assertIsNotNone(row, f"storage-rules.md DS 표에 {rule}가 없다")
            self.assertEqual(row.group(1), level, f"{rule} 수준이 문서와 다르다")

    def test_overlay_documented(self):
        section = self.text.split("### `overlay`", 1)[1].split("\n### ", 1)[0]
        for word in (*OVERLAY_KINDS, "blocks_behind", "close_on_outside"):
            self.assertIn(f"`{word}`", section)

    def test_current_schema_version(self):
        self.assertIn(f'지금 형식은 `schema_version: "{SCHEMA_VERSION}"`다', self.text)

    def test_storage_rules_overlay(self):
        rules = (PLUGIN / "docs" / "storage-rules.md").read_text(encoding="utf-8")
        self.assertIn("overlay는 최상위 요소에만 쓴다", rules)
        self.assertIn("(바깥 누름) → ", rules)


if __name__ == "__main__":
    unittest.main()
