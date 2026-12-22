"""brainstorm 시나리오 절차 문서와 답 대본 검사."""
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
FOLDER = RES / "raw" / "sample" / "A-001_스플래시"
STEM = "A-001-스플래시-기획-{}"
VERS = ("v0.0.1", "v0.0.2", "v0.1.0")


def load_model(v):
    """결과 트리 모델을 draft_cmd._load_model과 같이 읽는다(정규화 전 dict)."""
    return yamlio.load_text_strict((FOLDER / f"{STEM.format(v)}.screen.yaml").read_text(encoding="utf-8"))


load_raw_yaml = load_model


def claimed(v):
    return save_cmd.claimed_ids((FOLDER / f"{STEM.format(v)}.md").read_text(encoding="utf-8"))


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    return yamlio.load_text_strict(text[4:text.index("\n---\n", 4)])


class ProcedureTest(unittest.TestCase):
    def test_readme_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("relay.py", "--resume", "--user-session", "--plugin-dir",
                       "git update-ref refs/remotes/origin/develop HEAD", "--base-ref origin/develop",
                       "find raw drafts -type f", "git clone",
                       "screen-spec diff A-001 --from v0.0.2 --to v0.1.0",
                       "--exclude .git/", "--exclude build/", "1-splash-new.md", "## 사례 7"):
            self.assertIn(needle, readme)
        for case in ("1", "2", "3", "4", "5", "6", "7", "8a", "8", "9"):
            self.assertRegex(readme, rf"(?m)^\| {re.escape(case)} \|")  # 기준표 행

    def test_scripts(self):
        need = {"1-splash-new.md": ("<<END>>", "<<PAUSE>>", "3.5초"),
                "5-splash-patch.md": ("v0.0.2", "없음", "<<END>>"),
                "6-splash-minor.md": ("v0.1.0", "<<END>>"),
                "7-login-next-splash.md": ("v1.0.0", "~entry", "<<END>>"),
                "8a-login-abandon.md": ("그만", "<<END>>"),
                "9-todo-overlay.md": ("다이얼로그", "바텀시트", "토스트", "바깥", "물을 때만", "<<END>>")}
        for name, needles in need.items():
            body = (SCN / "input" / name).read_text(encoding="utf-8")
            for n in needles:
                self.assertIn(n, body, name)

    def test_scripts_rules(self):
        for f in sorted((SCN / "input").glob("*.md")):
            self.assertIn("이어 가기·등록·대상 화면 확인 질문", f.read_text(encoding="utf-8"), f.name)
        self.assertIn("체크리스트 범주 질문만 센다", (SCN / "input" / "8a-login-abandon.md").read_text(encoding="utf-8"))
        # 사례 4는 답 개수가 아니라 범주로 끊는다(#52 13·14회차: 사용자 역할이 개수를 잘못 셌다)
        splash = (SCN / "input" / "1-splash-new.md").read_text(encoding="utf-8")
        self.assertIn("에셋(로고·이미지·애니메이션) 범주의 첫 질문에는 위 사실로 답한다", splash)
        self.assertIn("이 구간에서는 `<<END>>`를 내지 않는다", splash)
        self.assertNotIn("다섯 번 답한다", splash)
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("2-3-splash-resume", readme)

    def test_scripts_choice_rule(self):
        # 선택지 고르는 법(#51)
        for f in sorted((SCN / "input").glob("*.md")):
            body = f.read_text(encoding="utf-8")
            self.assertIn("선택지가 있는 질문", body, f.name)
            self.assertIn("`미확정` 번호만 답한다", body, f.name)
            self.assertIn("같은 결정(같은 값·같은 대상)을 말하는", body, f.name)
            self.assertNotIn("뜻이 같은 추천 예시", body, f.name)

    def test_case9_shares_common_rules(self):
        # 사례 9 대본의 공통 규칙은 1-splash-new.md와 글자까지 같다(#93). 확인 질문의 "단," 뒤는 사례 1만의 예외다
        splash = (SCN / "input" / "1-splash-new.md").read_text(encoding="utf-8").splitlines()
        todo = (SCN / "input" / "9-todo-overlay.md").read_text(encoding="utf-8").splitlines()
        confirm = next(l for l in splash if l.startswith("- 이어 가기·등록·대상 화면 확인 질문"))
        self.assertIn(confirm.split(" 단, ")[0], todo)
        self.assertIn(next(l for l in splash if l.startswith("- 선택지가 있는 질문:")), todo)

    def test_case9_criteria_and_limits(self):
        # 기준 일곱 개와 멈춤 규칙은 돌리기 전에 정한다(#93 설계 9절)
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        sec = readme[readme.index("### 사례 9 기준"):readme.index("\n## 입력")]
        self.assertEqual(re.findall(r"(?m)^(\d+)\. ", sec), [str(n) for n in range(1, 8)])
        for needle in ("돌리기 시작한 뒤에는 늘리지 않는다", "모두 3회까지다", "사례마다 2회까지다"):
            self.assertIn(needle, readme)

    def test_case9_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("W4=", '--script "$SCN/input/9-todo-overlay.md"', "result-9/"):
            self.assertIn(needle, readme)
        self.assertIn('for w in "$W1" "$W2" "$W3"; do', readme)  # 사례 8에는 W4를 넣지 않는다

    def test_category_close_check_item(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] 확인: 범주 닫기", readme)

    def test_relay_max_turns_raised(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("--max-turns 200", readme)

    def test_model_options_and_partial_rerun(self):
        # 시나리오 모델 지정과 영향받는 사례부터 다시 돌리는 규칙(#51)
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("--skill-model", "--user-model", "SKILL_MODEL=", "USER_MODEL=",
                       "- 모델: 스킬 세션", "가장 앞에서 영향받는 사례부터"):
            self.assertIn(needle, readme)

    def test_unknown_sentence_case_kept(self):
        # "모르겠어요"를 문장으로 답하는 경로를 대본 하나에 남긴다(#51 리뷰)
        body = (SCN / "input" / "1-splash-new.md").read_text(encoding="utf-8")
        self.assertIn("번호를 고르지 않고 이 문장 그대로 답한다", body)
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("문장으로 \"모르겠어요\"라고 답한 물음", readme)

    def test_choice_check_item(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] 확인: 선택지", readme)

    def test_reason_source_recorded(self):
        # 이유 출처는 자동 검사하지 않는다(#40 설계). 다시 돌릴 때 손으로 확인한 항목을 남긴다
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] 확인: 이유 출처", readme)
        self.assertRegex((SCN / "record.md").read_text(encoding="utf-8"), r"(?m)^- \[x\] 확인: 이유 출처 ")

    def test_8a_examples_are_category_answers(self):
        body = (SCN / "input" / "8a-login-abandon.md").read_text(encoding="utf-8")
        self.assertIn("데이터 로딩", body)
        self.assertIn("타이밍", body)

    def test_gitignore(self):
        self.assertIn("transcripts/*.user/", (SCN / ".gitignore").read_text(encoding="utf-8").splitlines())



class ResultTest(unittest.TestCase):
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

    def test_new_models_are_02(self):
        for v in VERS:
            self.assertEqual(load_raw_yaml(v)["schema_version"], "0.2")

    def test_lint_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, src=RES)
            code, out = lintcase.lint(root, first, rules=None)
        self.assertEqual(code, 0)
        self.assertFalse([k for k in out if k[1] == "오류"])

    def test_record(self):
        rec = (SCN / "record.md").read_text(encoding="utf-8")
        for title in ("실행", "사례", "트리", "diff", "lint"):
            self.assertRegex(rec, rf"(?m)^## {title}$")
        for case in ("1", "2", "3", "4", "5", "6", "7", "8a", "8"):
            self.assertRegex(rec, rf"(?m)^- \[x\] 통과: {re.escape(case)} ")
        self.assertRegex(rec, r"체크아웃 커밋: [0-9a-f]{40}")
        self.assertRegex(rec, r"(?m)^- \[x\] 확인: 선택지 ")
        self.assertRegex(rec, r"(?m)^- 회차: 25$")
        self.assertRegex(rec, r"(?m)^- \[x\] 확인: 섞인 선택지 ")  # #55
        self.assertRegex(rec, r"(?m)^- \[x\] 확인: 범주 닫기 ")
        self.assertRegex(rec, r"(?m)^- 모델: 스킬 세션 \S+, 사용자 역할 \S+")
        for name in ("1-splash-new", "5-splash-patch", "6-splash-minor", "7-login-next-splash", "8a-login-abandon"):
            self.assertTrue((SCN / "transcripts" / f"{name}.md").is_file(), name)


if __name__ == "__main__":
    unittest.main()
