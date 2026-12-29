"""체크리스트 검사: 범주 순서·형식, ID가 지워지지 않는지."""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[1] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
from screen_spec import yamlio  # noqa: E402

CHECKLIST = PLUGIN / "docs" / "checklist.yaml"
IDS_FILE = HERE / "checklist-ids.txt"
SPEC_IDS = ["data-loading", "timing", "assets", "error-offline", "empty", "permission", "dark-mode",
            "size-orientation-font", "a11y", "back-reentry", "transition-stack", "deeplink-push",
            "copy-i18n", "interruption", "input-during-loading", "keyboard"]


def load():
    return yamlio.load_text_strict(CHECKLIST.read_text(encoding="utf-8"))


def str_list(v):
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) and x.strip() for x in v)


class ChecklistTest(unittest.TestCase):
    def test_spec_categories_in_order(self):
        data = load()
        self.assertEqual(data["checklist_version"], 1)
        self.assertEqual([c["id"] for c in data["categories"]][:16], SPEC_IDS)

    def test_category_shape(self):
        seen = set()
        for c in load()["categories"]:
            keys = set(c)
            self.assertTrue({"id", "name", "hints", "record"} <= keys <= {"id", "name", "hints", "record", "retired"}, c)
            self.assertRegex(c["id"], r"^[a-z][a-z0-9-]*$")
            self.assertFalse(c["id"].startswith("local-"), c["id"])
            self.assertNotIn(c["id"], seen)
            seen.add(c["id"])
            self.assertTrue(isinstance(c["name"], str) and c["name"].strip(), c["id"])
            self.assertTrue(str_list(c["hints"]), c["id"])
            self.assertTrue(str_list(c["record"]), c["id"])
            if "retired" in c:
                self.assertIs(c["retired"], True)

    def test_ids_never_removed(self):
        listed = [ln.strip() for ln in IDS_FILE.read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.lstrip().startswith("#")]
        self.assertEqual(len(listed), len(set(listed)))
        in_file = [c["id"] for c in load()["categories"]]
        self.assertEqual(set(listed), set(in_file))

    def test_record_places_match_spec_table(self):
        rec = {c["id"]: c["record"] for c in load()["categories"]}
        self.assertEqual(rec["assets"], ["요소 `props`(asset, animation)"])
        self.assertEqual(rec["copy-i18n"], ["요소 `props.text`·`i18n_key`·`max_length`"])

    def test_example_hint_in_assets_and_timing(self):
        by = {c["id"]: c for c in load()["categories"]}
        self.assertTrue(any("로띠" in h for h in by["assets"]["hints"]))
        self.assertTrue(any("3초" in h for h in by["timing"]["hints"]))


if __name__ == "__main__":
    unittest.main()
