"""brainstorm 시나리오 원문에서 결정 선택지에 섞인 이유를 세는 count_mixed.py(#55)."""
import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parent / "scenarios" / "brainstorm" / "count_mixed.py"
spec = importlib.util.spec_from_file_location("brainstorm_count_mixed", SCRIPT)
cm = importlib.util.module_from_spec(spec)
sys.modules["brainstorm_count_mixed"] = cm
spec.loader.exec_module(cm)


def msg(n: int, question: str, options: list[str], choice: bool = True) -> str:
    """어시스턴트 메시지 하나. choice면 끝에 미확정·직접 입력을 붙인다."""
    opts = options + (["미확정", "직접 입력"] if choice else [])
    lines = [f"### 어시스턴트 {n}", "", question, ""]
    lines += [f"{i}. {o}" for i, o in enumerate(opts, 1)]
    return "\n".join(lines) + f"\n\n### 사용자 {n}\n\n1\n\n"


class CountMixedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, body: str, name: str = "t.md") -> Path:
        p = Path(self.tmp.name) / name
        p.write_text("# 원문\n\n" + body, encoding="utf-8")
        return p

    def run_count(self, body: str):
        return cm.count(self.write(body))

    def test_two_sentences(self):
        o = "스플래시를 교체한다(replace). 스플래시는 스택에 남지 않는다"
        hits = self.run_count(msg(54, "어떻게 전환하나요?", [o, "스플래시 위에 쌓는다"]))
        self.assertEqual(hits, [(54, "가", o)])

    def test_reason_word(self):
        o = "한국어만 지원해서 길이 차이가 없다"
        hits = self.run_count(msg(58, "문구 길이는 어떻게 할까요?", ["버튼이 늘어난다", o]))
        self.assertEqual(hits, [(58, "나", o)])

    def test_clean_options(self):
        hits = self.run_count(msg(3, "다크 모드에서 달라지나요?", ["없다", "다크 모드에서 달라지는 것이 없다"]))
        self.assertEqual(hits, [])

    def test_manner_adverb_not_reason(self):
        # "반복해서"·"계속해서"는 방식을 말한다. 까닭이 아니다(23회차 1-splash-new 어시스턴트 22).
        hits = self.run_count(msg(22, "로고 애니메이션은 몇 번 재생하나요?",
                                  ["다음 화면으로 갈 때까지 반복해서 재생한다", "계속해서 보여 준다", "한 번만 재생한다"]))
        self.assertEqual(hits, [])

    def test_reason_question_ignored(self):
        hits = self.run_count(msg(5, "그렇게 정한 이유는 무엇인가요?",
                                  ["주요 기능이 홈에서 시작되기 때문에", "사용자가 기다리지 않게 하려고"]))
        self.assertEqual(hits, [])

    def test_quoted_copy_ignored(self):
        hits = self.run_count(msg(7, "실패 문구는 무엇으로 할까요?",
                                  ['"로그인하지 못했어요. 다시 시도해 주세요."', "`splash.retry` 키를 쓴다",
                                   "“연결이 끊겼어요. 잠시 뒤 다시 해 주세요.”"]))
        self.assertEqual(hits, [])

    def test_non_choice_list_ignored(self):
        body = msg(9, "다음에 할 일을 정리했습니다.",
                   ["로그인 개정: 요소가 없기 때문에 정해야 합니다", "홈 기획"], choice=False)
        self.assertEqual(self.run_count(body), [])

    def test_user_block_ignored(self):
        body = msg(2, "무엇을 보여 줄까요?", ["안내를 보여 준다", "목록을 보여 준다"])
        body += "### 사용자 3\n\n1. 이건 비어 있기 때문에 안내를 보여 준다\n2. 미확정\n3. 직접 입력\n"
        self.assertEqual(self.run_count(body), [])

    def test_eo_seo_reason(self):
        # "-어서/-아서" 까닭(#62)
        for o in ("입력 칸이 없어서 안내만 보여 준다", "문구가 길어서 두 줄로 쓴다", "항목이 많아서 접어 둔다",
                  "글자가 어려워서 쉬운 말로 바꾼다"):
            hits = self.run_count(msg(4, "문구는 어떻게 보여 주나요?", [o, "한 줄로 쓴다"]))
            self.assertEqual(hits, [(4, "나", o)], o)

    def test_action_manner_not_reason(self):
        # 탭해서·선택해서·입력해서는 조작 방식이고 이어서는 진행 방식이다. 까닭이 아니다(#62, 24회차 1-splash-new 어시스턴트 57)
        hits = self.run_count(msg(6, "다시 시도는 어떻게 하나요?",
                                  ["버튼을 탭해서 다시 시도한다", "목록에서 선택해서 바꾼다", "코드를 입력해서 확인한다",
                                   "버튼을 눌러서 닫는다", "목록에서 골라서 넣는다", "끊긴 지점부터 이어서 진행한다"]))
        self.assertEqual(hits, [])

    def test_display_manner_not_reason(self):
        # 줄바꿈해서·스크롤해서는 보여 주는 방식이다. 까닭이 아니다(25회차 1-splash-new 48·61, 6-splash-minor 12)
        hits = self.run_count(msg(48, "폰트를 키웠을 때 버튼 문구가 넘치면 어떻게 하나요?",
                                  ["버튼 문구를 줄바꿈해서 모두 보여 준다", "상태 메시지 영역을 스크롤해서 보여 준다"]))
        self.assertEqual(hits, [])

    def test_reason_question_without_word(self):
        # "이유"라는 말이 없는 이유 질문(#62)
        for q in ("왜 그렇게 정했나요?", "그렇게 정한 까닭은 무엇인가요?"):
            hits = self.run_count(msg(8, q, ["홈에서 시작하기 때문에", "기다리지 않게 하려고"]))
            self.assertEqual(hits, [], q)

    def test_guide_line_between_question_and_list(self):
        # 물음과 목록 사이에 안내 줄이 끼어도 물음을 본다(#62)
        reason = msg(8, "그렇게 정한 이유는 무엇인가요?\n\n아래에서 고르거나 직접 적어 주세요.",
                     ["홈에서 시작하기 때문에", "기다리지 않게 하려고"])
        self.assertEqual(self.run_count(reason), [])
        o = "한국어만 지원해서 길이 차이가 없다"
        decision = msg(9, "문구 길이는 어떻게 할까요?\n\n아래에서 고르세요.", ["버튼이 늘어난다", o])
        self.assertEqual(self.run_count(decision), [(9, "나", o)])

    def test_ellipsis_and_deung_one_sentence(self):
        # 따옴표 밖 줄임표와 "등. "은 문장을 나누지 않는다(#62)
        hits = self.run_count(msg(10, "확인 중에는 무엇을 보여 주나요?",
                                  ["로딩 중... 표시를 띄운다", "로고, 진행 막대 등. 모두 보여 준다"]))
        self.assertEqual(hits, [])

    def test_cli_output_and_exit(self):
        p = self.write(msg(58, "문구 길이는?", ["늘어난다", "한국어만 지원해서 차이가 없다"]), "1-splash-new.md")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cm.main([str(p)])
        self.assertEqual(code, 0)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[0], "1-splash-new.md\t어시스턴트 58\t나\t한국어만 지원해서 차이가 없다")
        self.assertEqual(lines[-1], "합계\t1")

    def test_cli_errors(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cm.main([]), 2)
            self.assertEqual(cm.main([str(Path(self.tmp.name) / "없음.md")]), 2)


if __name__ == "__main__":
    unittest.main()
