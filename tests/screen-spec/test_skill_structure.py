"""스킬 문서가 가리키는 명령·파일·절·규칙 ID가 실제로 있는지 본다. 문장 자체는 검사하지 않는다."""
import contextlib
import io
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
from screen_spec import cli  # noqa: E402

DOCS = PLUGIN / "docs"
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


def cli_help(words: tuple[str, ...]) -> str | None:
    """하위 명령의 --help 글. 없는 명령이면 None."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        try:
            cli.main([*words, "--help"])
        except SystemExit as exc:
            return out.getvalue() if exc.code == 0 else None


class SkillStructureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 스킬 이름 -> SKILL.md와 옆 참고 파일을 이은 글
        cls.texts = {n: "\n".join(p.read_text(encoding="utf-8") for p in sorted((PLUGIN / "skills" / n).glob("*.md")))
                     for n in SKILLS}

    def check_each(self, pattern, check):
        """pattern에 걸린 (스킬, 찾은 것)마다 check(찾은 것)를 부른다. 하나도 없으면 실패한다."""
        found = sorted({(n, m) for n, t in self.texts.items() for m in re.findall(pattern, t)})
        self.assertTrue(found, pattern)
        for name, hit in found:
            with self.subTest(skill=name, hit=hit):
                check(hit)

    def test_frontmatter_unchanged(self):
        for name in SKILLS:
            m = re.match(r"---\n(.*?)\n---\n", skill_text(name), re.S)
            with self.subTest(skill=name):
                self.assertIsNotNone(m)
                self.assertEqual(m.group(0), FRONTMATTER[name])

    def test_plugin_paths_exist(self):
        self.check_each(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", lambda rel: self.assertTrue((PLUGIN / rel).is_file()))

    def test_templates_exist(self):
        self.check_each(r"`(synthesis-[a-z]+\.md)`",
                        lambda name: self.assertTrue((PLUGIN / "templates" / "wiki" / name).is_file()))

    def test_section_refs_exist(self):
        def check(hit):
            doc, title = hit
            self.assertRegex((DOCS / doc).read_text(encoding="utf-8"), r"(?m)^#{2,4} " + re.escape(title) + "$")
        self.check_each(r'`([a-z-]+\.md)` "([^"]+)"', check)

    def test_skill_names_exist(self):
        self.check_each(r"/screen-spec:([a-z]+)", lambda name: self.assertIn(name, SKILLS))

    def test_commands_exist(self):
        def check(hit):
            words, rest = hit
            text = cli_help(tuple(words.split()))
            self.assertIsNotNone(text)
            for option in re.findall(r"--[a-z-]+", rest):
                self.assertIn(option, text)
        self.check_each(r"(?m)(?:^\s*|`)screen-spec ((?:draft )?[a-z]+)([^`\n]*)", check)

    def test_rule_ids_exist(self):
        code = "\n".join(p.read_text(encoding="utf-8") for p in (PLUGIN / "scripts" / "screen_spec").rglob("*.py")
                         if "_vendor" not in p.parts)
        self.check_each(r"\b(?:SS|WK|SM|DS)-\d\d\b", lambda rule: self.assertIn(f'"{rule}"', code))

    def test_wiki_writers_mention_wk01(self):
        # 위키를 고치는 스킬은 민감 패턴(WK-01) 예외를 다룬다
        for name in ("brainstorm", "ingest", "lint", "query"):
            with self.subTest(skill=name):
                self.assertIn("WK-01", self.texts[name])


if __name__ == "__main__":
    unittest.main()
