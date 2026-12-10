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
