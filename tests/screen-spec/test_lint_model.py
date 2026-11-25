"""SS-09·SS-10·SS-19·SS-20(화면 모델) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k model"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, only, replace  # noqa: E402

RULES = ("SS-09", "SS-10", "SS-19", "SS-20")
D = lintcase.MODEL_DIR
MODEL = D + "A-001-스플래시-기획-v0.0.1.screen.yaml"
REG = "screen-ids.yaml"
ERR, WARN = "오류", "경고"
H001 = ("SS-20", WARN, MODEL)
A002 = ("SS-20", WARN, MODEL)

ELEMENTS = """elements:
  - id: logo
    type: image
    description: 앱 로고 애니메이션. 화면 중앙
  - id: status-message
    type: text
    description: 확인 실패 이유 안내. 로고 아래
  - id: retry-button
    type: button
    description: 토큰·버전 확인 다시 시도. 안내 문구 아래
"""
STATES = """states:
  - id: default
    kind: default
    description: 로고 애니메이션 1회 재생(3.5초) 중에 토큰·버전 확인
  - id: loading
    kind: loading
    description: 확인 중. 로고 마지막 프레임 유지
  - id: check-failed
    kind: error-recoverable
    description: 서버 오류, 둘 중 하나만 확인됨, 시간 초과로 확인 실패. 안내 문구와 재시도 버튼
  - id: offline
    kind: offline
    description: 네트워크 없음. 안내 문구와 재시도 버튼
"""
ONE = Counter({H001: 1})   # A-002 줄이 빠진 뒤 남는 SS-20


def model_edit(old, new):
    return dict([replace(MODEL, old, new)])


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, edits, expected):
        root, sha = lintcase.make_repo(self.dir, edits)
        code, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *RULES), Counter(expected))
        if any(k[1] == ERR for k in expected):
            self.assertEqual(code, 1)

    def test_full_output_of_example(self):
        root, sha = lintcase.make_repo(self.dir)
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))

    def test_unreadable(self):
        self.check({MODEL: "a: [\n"}, [("SS-09", ERR, MODEL)])

    def test_missing_states(self):
        self.check(model_edit(STATES, ""), [("SS-09", ERR, MODEL), A002, H001])

    def test_schema_number(self):
        self.check(model_edit('schema_version: "0.1"', "schema_version: 0.1"),
                   [("SS-09", ERR, MODEL), A002, H001])

    def test_id_mismatch(self):
        self.check(model_edit("  id: A-001", "  id: A-002"), [("SS-09", ERR, MODEL), A002, H001])

    def test_version_mismatch(self):
        self.check(model_edit("version: v0.0.1", "version: v0.0.2"), [("SS-09", ERR, MODEL), A002, H001])

    def test_list_null(self):
        self.check(model_edit(ELEMENTS, "elements:\n"), [("SS-09", ERR, MODEL), A002, H001])

    def test_empty_list_allowed(self):
        self.check(model_edit(ELEMENTS, "elements: []\n"), [A002, H001])

    def test_id_format(self):
        self.check(model_edit("id: retry-button", "id: Retry"), [("SS-10", ERR, MODEL), A002, H001])

    def test_reserved(self):
        self.check(model_edit("id: logo", "id: next"), [("SS-10", ERR, MODEL), A002, H001])

    def test_duplicate_id(self):
        self.check(model_edit("id: offline", "id: logo"), [("SS-10", ERR, MODEL), A002, H001])

    def test_kind_value(self):
        self.check(model_edit("kind: offline", "kind: network"), [("SS-10", ERR, MODEL), A002, H001])

    def test_two_defaults(self):
        self.check(model_edit("kind: loading", "kind: default"), [("SS-10", ERR, MODEL), A002, H001])

    def test_target_format(self):
        self.check(model_edit("to: [A-002]", "to: [login]"), [("SS-19", ERR, MODEL), H001])

    def test_unregistered_target(self):
        self.check(model_edit("to: [A-002]", "to: [A-009]"), [("SS-19", ERR, MODEL), H001])

    def test_retired(self):
        self.check(dict([replace(REG, "H-001: {name: 홈, app: sample}",
                                 "H-001: {name: 홈, app: sample, retired: true}")]),
                   [A002, H001])

    def test_retired_even_if_planned(self):
        reg = replace(REG, "A-002: {name: 로그인, app: sample}",
                      "A-002: {name: 로그인, app: sample, retired: true}")
        self.check(dict([reg]), [A002, H001])

    def test_reserved_target(self):
        self.check(model_edit("to: [A-002]", "to: [back]"), [H001])

    def test_same_target_once(self):
        self.check(model_edit("to: [A-002]", "to: [H-001, H-001]"), [H001])


if __name__ == "__main__":
    unittest.main()
