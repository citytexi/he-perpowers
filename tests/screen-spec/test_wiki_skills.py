"""위키 스킬(ingest, query, lint) 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
SKILLS = ("ingest", "query", "lint")
RULES = PLUGIN / "docs" / "wiki-rules.md"


def refs(skill_text: str) -> list[str]:
    """스킬이 `wiki-rules.md` "<제목>" 형식으로 인용한 절 제목 목록."""
    return re.findall(r'`wiki-rules\.md` "([^"]+)"', skill_text)


def missing_refs(skill_text: str, rules_text: str) -> list[str]:
    """규칙 문서에 `##`이나 `###` 제목으로 없는 인용 제목."""
    return [t for t in refs(skill_text)
            if not re.search(r"^#{2,3} " + re.escape(t) + r"$", rules_text, re.M)]


def skill_text(name: str) -> str:
    return (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


class WikiSkillsTest(unittest.TestCase):
    def test_skills_exist(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                path = PLUGIN / "skills" / name / "SKILL.md"
                self.assertTrue(path.is_file())
                m = re.match(r"---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S)
                self.assertIsNotNone(m)
                self.assertRegex(m.group(1), r"(?m)^name: " + re.escape(name) + "$")

    def test_reads_rules_and_contract(self):
        for name in SKILLS:
            text = skill_text(name)
            for needle in ("${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md", "wiki/conventions.md",
                           "wiki/conventions.local.md"):
                with self.subTest(skill=name, needle=needle):
                    self.assertIn(needle, text)

    def test_section_refs_exist(self):
        rules = RULES.read_text(encoding="utf-8")
        for name in SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                self.assertTrue(refs(text))
                self.assertEqual(missing_refs(text, rules), [])

    def test_section_refs_detect_missing(self):
        self.assertEqual(missing_refs('`wiki-rules.md` "없는 절"', "## ingest\n"), ["없는 절"])

    def test_templates_order(self):
        for name in SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                local = text.find("wiki/templates.local/")
                generated = min(i for i in (text.find("wiki/templates/<"), text.find("wiki/templates/"))
                                if i >= 0)
                self.assertGreaterEqual(local, 0)
                self.assertLess(local, generated)

    def test_wk01_exception(self):
        for name in SKILLS:
            text = skill_text(name)
            with self.subTest(skill=name):
                self.assertIn("WK-01", text)
                self.assertIn("커밋하지 않는다", text)

    def test_ingest_specifics(self):
        text = skill_text("ingest")
        for needle in ("`raw/`는 읽기만", "type: screen-spec", "이미 정리된 원본", "배치",
                       '`wiki-rules.md` "미확정 항목"'):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_query_specifics(self):
        text = skill_text("query")
        for needle in ("부정 매칭", "해소됨"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)
        self.assertTrue("[[open-questions]]" in text or "open-questions.md" in text)

    def test_lint_specifics(self):
        text = skill_text("lint")
        for needle in ("screen-spec lint --notes", "wiki/synthesis/lint-YYYY-MM-DD.md",
                       "synthesis-lint.md"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


if __name__ == "__main__":
    unittest.main()
