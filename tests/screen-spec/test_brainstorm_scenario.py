"""brainstorm 시나리오의 명령·대본과 저장된 결과 트리 검사."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lintcase  # noqa: E402  (scripts 경로를 sys.path에 둔다)
from screen_spec import save_cmd, yamlio  # noqa: E402
from screen_spec.model import changes  # noqa: E402

SCN = HERE / "scenarios" / "brainstorm"
RES = SCN / "result"
RES9 = SCN / "result-9"
FOLDER = RES / "raw" / "sample" / "A-001_스플래시"
STEM = "A-001-스플래시-기획-{}"
VERS = ("v0.0.1", "v0.0.2", "v0.1.0")


def load_model(v):
    """결과 트리 모델을 draft_cmd._load_model과 같이 읽는다(정규화 전 dict)."""
    return yamlio.load_text_strict((FOLDER / f"{STEM.format(v)}.screen.yaml").read_text(encoding="utf-8"))



def claimed(v):
    return save_cmd.claimed_ids((FOLDER / f"{STEM.format(v)}.md").read_text(encoding="utf-8"))


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    return yamlio.load_text_strict(text[4:text.index("\n---\n", 4)])


class ProcedureTest(unittest.TestCase):
    def test_readme_commands_exist(self):
        # README대로 실행할 때 없는 옵션이나 대본으로 멈추지 않는다
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        relay = (SCN / "relay.py").read_text(encoding="utf-8")
        calls = re.findall(r"(?m)^(?:relay |python3 \S*relay\.py)(?:.*\\\n)*.*$", readme)
        self.assertTrue(calls)
        for option in sorted({o for c in calls for o in re.findall(r"(?<!\S)[\[(]?(--[a-z-]+)", c)}):
            self.assertIn(f'"{option}"', relay)
        self.assertEqual(set(re.findall(r'--script "\$SCN/input/([^"]+)"', readme)),
                         {f.name for f in (SCN / "input").glob("*.md")})

    def test_scripts_can_end(self):
        # 멈추는 표식이 없는 대본은 --max-turns까지 돈다
        for f in (SCN / "input").glob("*.md"):
            self.assertIn("<<END>>", f.read_text(encoding="utf-8"), f.name)

    def test_case9_shares_common_rules(self):
        # 사례 9 대본의 공통 규칙은 1-splash-new.md와 글자까지 같다(#93). 확인 질문의 "단," 뒤는 사례 1만의 예외다
        splash = (SCN / "input" / "1-splash-new.md").read_text(encoding="utf-8").splitlines()
        todo = (SCN / "input" / "9-todo-overlay.md").read_text(encoding="utf-8").splitlines()
        confirm = next(l for l in splash if l.startswith("- 이어 가기·등록·대상 화면 확인 질문"))
        self.assertIn(confirm.split(" 단, ")[0], todo)
        self.assertIn(next(l for l in splash if l.startswith("- 선택지가 있는 질문:")), todo)


class ResultTest(unittest.TestCase):
    """결과 트리의 합격 기준. lint와 바뀐 ID 계산은 지금 코드로 돌리므로 회귀도 잡고, 나머지는 결과를 다시 만들 때 잡는다."""

    def test_raw_pairs(self):
        names = sorted(p.name for p in FOLDER.iterdir())
        self.assertEqual(names, sorted(f"{STEM.format(v)}{ext}" for v in VERS for ext in (".md", ".screen.yaml")))

    def test_no_drafts_left(self):
        d = RES / "drafts"
        self.assertFalse(d.exists() and any(p.is_file() for p in d.rglob("*")))

    def test_registry(self):
        reg = yamlio.load_text_strict((RES / "screen-ids.yaml").read_text(encoding="utf-8"))
        self.assertEqual(set(reg), {"A-001", "A-002", "H-001"})

    def test_history_claims_match_changes(self):
        self.assertEqual(claimed("v0.0.2"), frozenset({"없음"}))
        ver, ids = changes.compute(load_model("v0.1.0"), load_model("v0.0.2"), (0, 0, 2))
        self.assertEqual(ver, (0, 1, 0))
        self.assertEqual(claimed("v0.1.0"), frozenset(ids.split(", ")))

    def test_sources_status(self):
        for v in VERS:
            fm = frontmatter(RES / "wiki" / "sources" / f"{STEM.format(v)}.md")
            self.assertEqual(fm["status"], "current" if v == "v0.1.0" else "superseded", v)

    def test_new_models_are_03(self):
        for v in VERS:
            self.assertEqual(load_model(v)["schema_version"], "0.3")

    def test_lint_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, src=RES)
            code, out = lintcase.lint(root, first, rules=None)
        self.assertEqual(code, 0)
        self.assertFalse([k for k in out if k[1] == "오류"])


class ResultNineTest(unittest.TestCase):
    """사례 9 결과의 README "사례 9 기준" 검사. 기준 4(따로 묻기)는 원문으로 판정해 record.md에 적는다."""
    STEM9 = RES9 / "raw" / "sample" / "A-001_할-일-목록" / "A-001-할-일-목록-기획-v0.0.1"
    # 겹쳐 뜨는 요소 셋의 아래 상태(아무것도 하지 않고 닫았을 때 돌아가는 상태). 대본에서는 모두 기본 상태다
    BELOW = "default"

    @classmethod
    def setUpClass(cls):
        cls.model = yamlio.load_text_strict(Path(f"{cls.STEM9}.screen.yaml").read_text(encoding="utf-8"))
        cls.doc = Path(f"{cls.STEM9}.md").read_text(encoding="utf-8")
        cls.over = {e["overlay"]["kind"]: e for e in cls.model["elements"] if "overlay" in e}
        # 상태 ID는 실행마다 스킬이 새로 짓는다
        cls.over_states = {s for e in cls.over.values() for s in e["visible_in"]}

    def test_1_kinds_on_top_level_containers(self):
        self.assertEqual(set(self.over), {"dialog", "bottom-sheet", "toast"})
        self.assertEqual({e["type"] for e in self.over.values()}, {"container"})

    def test_2_3_keys(self):
        self.assertEqual(self.over["dialog"]["overlay"], {"kind": "dialog", "blocks_behind": True})
        self.assertEqual(self.over["bottom-sheet"]["overlay"],
                         {"kind": "bottom-sheet", "blocks_behind": True, "close_on_outside": True})
        self.assertEqual(self.over["toast"]["overlay"], {"kind": "toast"})
        undecided = self.doc.split("## 미확정 사항", 1)[1]
        self.assertRegex(undecided, r"(?m)^- (?=.*(다이얼로그|확인 창)).*바깥을 (누르|눌렀)")

    def test_5_outside_tap_transition(self):
        sheet = self.over["bottom-sheet"]
        state = next(s for s in self.model["states"] if s["id"] in sheet["visible_in"])
        hits = [t for t in state["transitions"] if t.get("by") == sheet["id"]]
        self.assertEqual([t["to"] for t in hits], [self.BELOW])

    def test_6_schema_and_lint(self):
        self.assertEqual(self.model["schema_version"], "0.3")
        # result-9에는 raw/만 있다. 등록부는 사례 9가 등록한 세 화면으로, 설정은 같은 init으로 만든 result/의 것으로 채운다
        edits = {"screen-ids.yaml": "A-001: {name: 할-일-목록, app: sample}\n"
                                    "A-002: {name: 할-일-상세, app: sample}\n"
                                    "H-001: {name: 홈, app: sample}\n",
                 "screen-spec.config.yaml": (RES / "screen-spec.config.yaml").read_text(encoding="utf-8")}
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, edits, src=RES9)
            code, out = lintcase.lint(root, first, rules=None)
        self.assertEqual(code, 0)
        self.assertFalse([k for k in out if k[1] == "오류"])

    def test_7_body_stays_under_overlay(self):
        def walk(els):
            for e in els:
                yield e
                yield from walk(e.get("children", []))
                if "item" in e:
                    yield from walk([e["item"]])
        for e in walk([e for e in self.model["elements"] if "overlay" not in e]):
            seen = set(e.get("visible_in", []))
            if not seen:
                continue
            self.assertTrue(seen - self.over_states, e["id"])
            if self.BELOW in seen:
                self.assertLessEqual(self.over_states, seen, e["id"])


if __name__ == "__main__":
    unittest.main()
