"""SS-09·SS-10·SS-19·SS-20(화면 모델) 사례 테스트.

한 규칙의 서로 가리지 않는 위반은 모델 하나에 모아 메시지까지 정확히 비교한다.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402

RULES = ("SS-09", "SS-10", "SS-19", "SS-20", "LINT-ERR")
MODEL = lintcase.V001
REG = "screen-ids.yaml"
TEXT = (lintcase.EXAMPLE / MODEL).read_text(encoding="utf-8")
ELEMENTS = TEXT[TEXT.index("elements:\n"):TEXT.index("states:\n")]
STATES = TEXT[TEXT.index("states:\n"):]
PLANNED = [("SS-20", "A-002는 등록만 되고 raw/에 아직 없다"), ("SS-20", "H-001은 등록만 되고 raw/에 아직 없다")]


def edit(*subs):
    text = TEXT
    for old, new in subs:
        assert text.count(old) == 1, f"{old!r} 가 {text.count(old)}번 있다"
        text = text.replace(old, new)
    return text


class ModelTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def check(self, text, *expected, edits=None):
        """모델을 text로 바꾸면 RULES에서 expected((규칙, 메시지))만 난다."""
        root, _ = lintcase.make_repo(self.dir, {MODEL: text, **(edits or {})}, git=False, wiki=False)
        code, lines = lintcase.lint_lines(root, None)
        got = [l for l in lines if l[0] in RULES]
        self.assertEqual({l[2] for l in got} - {MODEL}, set())
        self.assertEqual(sorted((l[0], l[3]) for l in got), sorted(expected))
        for l in got:
            self.assertEqual(l[1], "경고" if l[0] == "SS-20" else "오류", l)
        if any(rule != "SS-20" for rule, _ in expected):
            self.assertEqual(code, 1)

    def test_not_a_mapping(self):
        self.check("- not a mapping\n", ("SS-09", "화면 모델을 읽을 수 없다: 최상위가 매핑이 아니다"))

    def test_fields(self):
        self.check(edit(('schema_version: "0.1"', "schema_version: 0.1"), ("  id: A-001", "  id: A-002"),
                        ("version: v0.0.1", "version: v0.0.2"), (ELEMENTS, "elements:\n"), (STATES, "")),
                   ("SS-09", 'schema_version이 문자열이 아니다. 따옴표로 감싼다(예: "0.1")'),
                   ("SS-09", "screen.id A-002이 경로·파일명의 A-001와 다르다"),
                   ("SS-09", "version v0.0.2이 파일명의 v0.0.1와 다르다"),
                   ("SS-09", "필수 필드 elements가 없거나 목록이 아니다(비면 `[]`)"),
                   ("SS-09", "필수 필드 states가 없거나 목록이 아니다(비면 `[]`)"), *PLANNED)

    def test_empty_list_allowed(self):
        self.check(edit((ELEMENTS, "elements: []\n")), *PLANNED)

    def test_ids_and_kinds(self):
        # kind가 목록이어도(해시할 수 없는 값) 내부 오류가 아니라 SS-10이다
        self.check(edit(("id: retry-button", "id: Retry"), ("id: logo", "id: next"),
                        ("id: offline", "id: status-message"), ("kind: offline", "kind: network"),
                        ("kind: loading", "kind: default"), ("kind: error-recoverable", "kind: [offline]")),
                   ("SS-10", "elements의 ID 'Retry'이 `^[a-z][a-z0-9-]*$`에 맞지 않는다"),
                   ("SS-10", "elements의 ID next는 예약어다"),
                   ("SS-10", "ID status-message가 요소·상태 합쳐 2번 쓰였다"),
                   ("SS-10", "상태 kind 'network'이 허용 값이 아니다"),
                   ("SS-10", "상태 kind ['offline']이 허용 값이 아니다"),
                   ("SS-10", "kind: default 상태가 2개다. 정확히 하나여야 한다"), *PLANNED)

    def test_targets(self):
        # 형식이 틀린 값, 등록되지 않은 화면, 예약값(back), 같은 대상 두 번(SS-20은 한 줄)
        self.check(edit(("to: [A-002]", "to: [login, A-009, back, H-001, H-001]")),
                   ("SS-19", "next.to의 'login'이 예약값(external, back)도 화면 ID도 아니다"),
                   ("SS-19", "next.to의 화면 ID A-009가 등록부에 없다"), PLANNED[1])

    def test_retired(self):
        rel, reg = lintcase.replace(REG, "H-001: {name: 홈, app: sample}", "H-001: {name: 홈, app: sample, retired: true}")
        self.check(TEXT, PLANNED[0], ("SS-20", "H-001은 등록부에서 retired: true인 화면이다"), edits={rel: reg})


if __name__ == "__main__":
    unittest.main()
