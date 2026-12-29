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

    def test_option_kinds(self):
        for want, options in {
            "가": ("스플래시를 교체한다(replace). 스플래시는 스택에 남지 않는다",),
            "나": ("한국어만 지원해서 길이 차이가 없다", "입력 칸이 없어서 안내만 보여 준다",      # "-어서" 까닭(#62)
                   "글자가 어려워서 쉬운 말로 바꾼다"),
            None: ("다크 모드에서 달라지는 것이 없다",
                   "반복해서 재생한다", "버튼을 탭해서 다시 시도한다", "끊긴 지점부터 이어서 진행한다",   # 방식(#62)
                   '"로그인하지 못했어요. 다시 시도해 주세요."', "`splash.retry` 키를 쓴다",          # 따옴표 안 문구
                   "로딩 중... 표시를 띄운다", "로고, 진행 막대 등. 모두 보여 준다"),                 # 문장 하나(#62)
        }.items():
            for o in options:
                with self.subTest(option=o):
                    self.assertEqual(cm.kind(o), want)

    def test_reason_question_ignored(self):
        reasons = ["홈에서 시작하기 때문에", "기다리지 않게 하려고"]
        for q in ("그렇게 정한 이유는 무엇인가요?", "왜 그렇게 정했나요?",
                  "그렇게 정한 까닭은 무엇인가요?\n\n아래에서 고르거나 직접 적어 주세요."):   # 안내 줄이 끼어도(#62)
            with self.subTest(question=q):
                self.assertEqual(self.run_count(msg(8, q, reasons)), [])
        self.assertEqual(self.run_count(msg(9, "길이는 어떻게 할까요?\n\n아래에서 고르세요.", ["늘어난다", reasons[0]])),
                         [(9, "나", reasons[0])])

    def test_only_assistant_choice_lists(self):
        body = msg(9, "다음에 할 일을 정리했습니다.", ["로그인 개정: 요소가 없기 때문에 정해야 합니다", "홈 기획"], choice=False)
        body += "### 사용자 10\n\n1. 비어 있기 때문에 안내를 보여 준다\n2. 미확정\n3. 직접 입력\n"
        self.assertEqual(self.run_count(body), [])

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
