"""SS-09·SS-10의 화면 모델 0.2 처리와 SS-22(0.2 참조) 사례 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -k model02
SS-11·SS-14·SS-18의 0.2 처리는 따로 다룬다. 그래서 사례마다 그 사례가 겨누는 규칙의 줄만 비교한다.
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, M2, fixture02, only, with_v010  # noqa: E402

ERR = "오류"
BASE2 = BASE_OUT + Counter({("SS-20", "경고", M2): 2})
MODEL_RULES = ("SS-09", "SS-10", "SS-22")
SS22 = Counter({("SS-22", ERR, M2): 1})

# 각 변경은 SS-22 한 줄을 낸다: (fixture의 옛 문자열, 새 문자열, 기대 메시지)
REFS = {
    "visible_in_unknown": (
        "visible_in: [default, loading, check-failed, offline]",
        "visible_in: [default, loading, check-failed, offline, ghost]",
        "logo: visible_in의 ghost는 이 모델의 상태 ID가 아니다"),
    "child_outside_parent": (
        "        visible_in: [check-failed, offline]\n        a11y: {role: status",
        "        visible_in: [check-failed, offline, loading, default]\n        a11y: {role: status",
        "status-message: visible_in이 부모 feedback-area의 visible_in 밖이다: loading, default"),
    "copy_key_not_visible": (
        "            offline: 인터넷에 연결되어 있지 않아요.\n",
        "            offline: 인터넷에 연결되어 있지 않아요.\n            loading: 확인 중이에요.\n",
        "status-message: props.text의 키 loading는 이 요소가 보이는 상태가 아니다"),
    "by_is_state": (
        "        by: retry-button\n        to: loading\n  - id: offline",
        "        by: loading\n        to: loading\n  - id: offline",
        "check-failed: transitions[0].by loading는 이 모델의 요소 ID가 아니다"),
    "to_not_in_next": (
        "      - when: 확인 끝남\n        to: next",
        "      - when: 확인 끝남\n        to: H-999",
        "loading: transitions[0].to H-999는 상태 ID, next, back, external, next[].to의 화면 ID 중 하나가 아니다"),
    "disabled_in_unknown": (
        "          label: 다시 시도\n",
        "          label: 다시 시도\n          disabled_in: [ghost]\n",
        "retry-button: props.disabled_in의 ghost는 이 모델의 상태 ID가 아니다"),
    "empty_state_unknown": (
        "states:\n",
        "  - id: history\n    type: list\n    props: {empty_state: ghost}\n"
        "    item: {id: history-row, type: text}\nstates:\n",
        "history: props.empty_state의 ghost는 이 모델의 상태 ID가 아니다"),
}


class Model02Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_lint(self, edits):
        """(종료 코드, Counter). 사례마다 새 하위 폴더에 저장소를 만들고 self.root, self.sha에 둔다."""
        self.root, self.sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits)
        return lintcase.lint(self.root, self.sha)

    def messages(self, edits, rule):
        """rule 줄의 메시지 목록(정렬). 출력 넷째 칸을 같은 프로세스 lint로 읽는다."""
        self.run_lint(edits)
        _, text = lintcase._lint_in_process(self.root, self.sha)
        return sorted(line.split("\t")[3] for line in text.splitlines() if line.startswith(rule + "\t"))

    def test_fixture_clean(self):
        _, got = self.run_lint(with_v010())
        self.assertEqual(only(got, *MODEL_RULES), only(BASE2, *MODEL_RULES))
        self.assertEqual(only(got, "SS-19", "SS-20"), only(BASE2, "SS-19", "SS-20"))

    def test_schema_error(self):
        code, got = self.run_lint(with_v010(dict([fixture02(
            "to: [H-001]\n    transition: replace", "to: [H-001]\n    transition: jump")])))
        self.assertEqual(only(got, "SS-09"), only(BASE2, "SS-09") + Counter({("SS-09", ERR, M2): 1}))
        self.assertEqual(code, 1)

    def test_schema_error_message(self):
        msgs = self.messages(with_v010(dict([fixture02(
            "          max_length: {chars: 10, lines: 1}", "          max_length: {chars: 0, lines: 1}")])), "SS-09")
        self.assertEqual(len(msgs), 1, msgs)
        self.assertTrue(msgs[0].startswith("elements[1].children[1].props.max_length.chars: "), msgs)

    def test_identity_still_checked(self):
        """경로·파일명 일치 검사는 0.2에도 그대로 돈다."""
        msgs = self.messages(with_v010(dict([fixture02("  id: A-001", "  id: A-002")])), "SS-09")
        self.assertEqual(msgs, ["screen.id A-002이 경로·파일명의 A-001와 다르다"])

    def test_nested_duplicate_id(self):
        edits = with_v010(dict([fixture02("      - id: logo\n", "      - id: default\n")]))
        code, got = self.run_lint(edits)
        self.assertEqual(only(got, "SS-10"), Counter({("SS-10", ERR, M2): 1}))
        self.assertEqual(code, 1)
        self.assertEqual(self.messages(edits, "SS-10"), ["ID default가 요소·상태 합쳐 2번 쓰였다"])

    def test_refs(self):
        for name, (old, new, msg) in REFS.items():
            with self.subTest(name):
                edits = with_v010(dict([fixture02(old, new)]))
                code, got = self.run_lint(edits)
                self.assertEqual(only(got, "SS-22"), only(BASE2, "SS-22") + SS22)
                self.assertEqual(code, 1)
                self.assertEqual(self.messages(edits, "SS-22"), [msg])

    def test_refs_skipped_on_schema_error(self):
        _, text = fixture02("to: [H-001]\n    transition: replace", "to: [H-001]\n    transition: jump")
        old, new, _ = REFS["visible_in_unknown"]
        assert text.count(old) == 1
        code, got = self.run_lint(with_v010({M2: text.replace(old, new)}))
        self.assertEqual(only(got, "SS-09"), Counter({("SS-09", ERR, M2): 1}))
        self.assertEqual(only(got, "SS-22"), Counter())
        self.assertEqual(code, 1)

    def test_v01_unchanged(self):
        code, got = self.run_lint(None)
        self.assertEqual(got, BASE_OUT)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
