"""진행 기록 형식: storage-rules.md의 예시가 설계대로 읽히는지."""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
from screen_spec import yamlio  # noqa: E402

RULES = (PLUGIN / "docs" / "storage-rules.md").read_text(encoding="utf-8")
CHECKLIST = PLUGIN / "docs" / "checklist.yaml"


def section(text, heading):
    m = re.search(r"^### " + re.escape(heading) + r"\n(.*?)(?=^#{1,3} |\Z)", text, re.S | re.M)
    return m.group(1) if m else None


class ProgressFormatTest(unittest.TestCase):
    def test_storage_rules_progress_example(self):
        body = section(RULES, "진행 기록")
        self.assertIsNotNone(body, "### 진행 기록 소절 없음")
        block = re.search(r"```yaml\n(.*?)```", body, re.S)
        self.assertIsNotNone(block)
        value = yamlio.load_text_strict(block.group(1))
        checklist = yamlio.load_text_strict(CHECKLIST.read_text(encoding="utf-8"))
        checklist_ids = {c["id"] for c in checklist["categories"]}
        self.assertEqual(value["progress_version"], 1)
        self.assertIn(value["mode"], ("new", "revise"))
        self.assertEqual(set(value), {"progress_version", "mode", "screen", "parent", "input",
                                      "checklist", "asked", "registered"})
        self.assertEqual(set(value["input"]), {"name", "action", "entry", "next"})
        for item in value["checklist"]:
            self.assertIn(item["status"], ("open", "closed", "na", "undecided"))
            self.assertIn(item["id"], checklist_ids)

    def test_storage_rules_committed_ids_line(self):
        body = section(RULES, "화면 ID 등록부")
        self.assertIsNotNone(body)
        self.assertIn("커밋된 ID", body)
        self.assertIn("HEAD", body)


if __name__ == "__main__":
    unittest.main()
