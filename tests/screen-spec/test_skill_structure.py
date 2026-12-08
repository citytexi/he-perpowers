"""스킬 구조 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
SKILLS = ("brainstorm", "ingest", "init", "lint", "query")

# develop의 frontmatter. 스킬이 불리는 조건이 바뀌지 않았는지 비교하는 기준이다.
FRONTMATTER: dict[str, str] = {
    'brainstorm': '---\nname: brainstorm\ndescription: Use when the user wants to plan a new screen or revise an existing screen spec, or to continue an unfinished plan. Keywords - 화면 기획, 브레인스토밍, 개정, 기획 이어서, 새 화면, 화면 추가.\n---\n',
    'ingest': '---\nname: ingest\ndescription: Use when the user asks to organize a source document into the wiki, or gives a path under raw/ to process. Keywords - ingest, 위키에 정리, 소스 추가, 배치로, 한꺼번에 정리, raw 문서 정리.\n---\n',
    'init': "---\nname: init\ndescription: Use when setting up screen-spec in a project for the first time, or when the user asks to initialize screen planning, create screen-spec.config.yaml, or check that the installed screen-spec plugin can read the project's screen data. Keywords - 화면 기획 초기화, screen-spec 설정, 설정 파일 만들기, 플러그인 버전 확인.\n---\n",
    'lint': '---\nname: lint\ndescription: Use when the user asks to check the wiki, run wiki lint, or see the state of the wiki. Keywords - 위키 점검, 위키 lint, 위키 상태 확인, 위키 건강 검진.\n---\n',
    'query': '---\nname: query\ndescription: Use when the user asks a question answered from the wiki, or asks for a comparison, analysis, or presentation material based on wiki contents. Keywords - 위키 기반 질문, 위키에서 찾아줘, 비교, 분석, 발표 자료, 슬라이드.\n---\n',
}


def skill_text(name: str) -> str:
    return (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


class SkillStructureTest(unittest.TestCase):
    def test_purpose_is_first_section(self):
        for name in SKILLS:
            t = skill_text(name)
            with self.subTest(skill=name):
                self.assertEqual(re.findall(r"(?m)^## .+$", t)[0], "## 목적")

    def test_no_shouting(self):
        for name in SKILLS:
            with self.subTest(skill=name):
                self.assertNotRegex(skill_text(name), r"\b(MUST|CRITICAL|IMPORTANT)\b|반드시")

    def test_frontmatter_unchanged(self):
        for name in SKILLS:
            m = re.match(r"---\n(.*?)\n---\n", skill_text(name), re.S)
            with self.subTest(skill=name):
                self.assertIsNotNone(m)
                self.assertEqual(m.group(0), FRONTMATTER[name])


if __name__ == "__main__":
    unittest.main()
