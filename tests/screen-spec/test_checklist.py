"""체크리스트 검사: 범주 형식, ID가 지워지지 않는지."""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
from screen_spec import yamlio  # noqa: E402
from screen_spec.lint import specdoc  # noqa: E402

CHECKLIST = PLUGIN / "docs" / "checklist.yaml"
IDS_FILE = HERE / "checklist-ids.txt"


def load():
    return yamlio.load_text_strict(CHECKLIST.read_text(encoding="utf-8"))


def str_list(v):
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) and x.strip() for x in v)


class ChecklistTest(unittest.TestCase):
    def test_category_shape(self):
        data, seen = load(), set()
        self.assertEqual(data["checklist_version"], 1)
        for c in data["categories"]:
            keys = set(c)
            self.assertTrue({"id", "name", "hints", "record"} <= keys <= {"id", "name", "hints", "record", "retired", "na_states"}, c)
            self.assertRegex(c["id"], r"^[a-z][a-z0-9-]*$")
            self.assertFalse(c["id"].startswith("local-"), c["id"])
            self.assertNotIn(c["id"], seen)
            seen.add(c["id"])
            self.assertTrue(isinstance(c["name"], str) and c["name"].strip(), c["id"])
            self.assertTrue(str_list(c["hints"]), c["id"])
            self.assertTrue(str_list(c["record"]), c["id"])
            if "retired" in c:
                self.assertIs(c["retired"], True)

    def test_na_states(self):
        # draft check가 na 범주의 "해당 없음"을 찾을 상태 표 행. 값은 상태 표 라벨이 있는 종류여야 한다
        got = {c["id"]: c["na_states"] for c in load()["categories"] if "na_states" in c}
        self.assertEqual(got, {
            "data-loading": ["loading"],
            "error-offline": ["error-recoverable", "error-unrecoverable", "offline"],
            "empty": ["empty", "partial"],
            "permission": ["permission-denied"]})
        for kinds in got.values():
            self.assertLessEqual(set(kinds), set(specdoc.STATE_LABELS) - {"default", "custom"})

    def test_ids_never_removed(self):
        listed = [ln.strip() for ln in IDS_FILE.read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.lstrip().startswith("#")]
        self.assertEqual(len(listed), len(set(listed)))
        in_file = [c["id"] for c in load()["categories"]]
        self.assertEqual(set(listed), set(in_file))


if __name__ == "__main__":
    unittest.main()
