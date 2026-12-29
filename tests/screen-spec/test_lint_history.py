"""SS-13·SS-14·SS-15(개정 이력·버전) 사례 테스트.

갈라진 버전과 앞 행 형식은 test_lint_regress의 DivergedTest·EarlierRowsTest가 본다.
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, MODEL_DIR, bump, only, replace  # noqa: E402

RULES = ("SS-13", "SS-14", "SS-15")
MD = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
ERR = "오류"


def md_of(v):
    return MODEL_DIR + f"A-001-스플래시-기획-{v}.md"


def model_of(v):
    return MODEL_DIR + f"A-001-스플래시-기획-{v}.screen.yaml"


def row(v, ids):
    return f"| {v} | 2026-11-26 | 변경 | `{ids}` |"


NOTE = [("## 개발자 메모\n", "## 개발자 메모\n\n- 추가 메모\n")]
LOGO_MODEL = [("앱 로고 애니메이션. 화면 중앙", "앱 로고 애니메이션. 화면 가운데")]
HELP_MODEL = [("states:\n", "  - id: help-link\n    type: button\n    description: 도움말 링크\nstates:\n")]
HELP_DOC = [("| retry-button |", "| help-link | 도움말 링크 |\n| retry-button |")]
NO_RETRY_MODEL = [("  - id: retry-button\n    type: button\n    description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n", "")]
NO_RETRY_DOC = [("| retry-button | 토큰·버전 확인 다시 시도. `check-failed`, `offline`에서만 보인다 |\n", "")]
NEXT = [("앱 버전이 지원 범위이고 로그인 토큰이 유효함", "앱 버전이 지원 범위이고 토큰이 유효함")]
STATE_MODEL = [("네트워크 없음. 안내 문구와 재시도 버튼", "네트워크 없음. 안내 문구만")]


class HistoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def check(self, edits, path, *rules):
        """RULES에서 rules마다 path의 오류 한 줄씩만 난다. 메시지는 {규칙: [메시지]}로 돌려준다."""
        root, _ = lintcase.make_repo(self.dir, edits, git=False, wiki=False)
        code, lines = lintcase.lint_lines(root, None)
        self.assertEqual(only(lintcase.tally(lines), *RULES), Counter((r, ERR, path) for r in rules))
        self.assertEqual(code, 1 if rules else 0)
        return {r: sorted(l[3] for l in lines if l[0] == r) for r in rules}

    def full(self, edits, version):
        # 종료 코드 0을 본다. 새 기획 문서의 sources 페이지(WK-06)는 이 검사 밖이라 위키 없이 만든다
        root, sha = lintcase.make_repo(self.dir, edits, wiki=False)
        want = BASE_OUT + Counter({("SS-20", "경고", model_of(version)): 2})
        self.assertEqual(lintcase.lint(root, sha), (0, want))

    def test_patch_ok(self):
        self.full(bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE), "v0.0.2")

    def test_minor_ok(self):
        self.full(bump("v0.1.0", row("v0.1.0", "+help-link, -retry-button, ~logo"),
                       model_sub=HELP_MODEL + NO_RETRY_MODEL + LOGO_MODEL, doc_sub=HELP_DOC + NO_RETRY_DOC), "v0.1.0")

    def test_major_tilde_entry_ok(self):
        self.full(bump("v1.0.0", row("v1.0.0", "~entry")), "v1.0.0")

    # --- SS-13
    def test_first_row_not_first(self):
        self.check(dict([replace(MD, "`최초`", "`없음`")]), MD, "SS-13")

    def test_first_row_missing(self):
        # 첫 버전은 부모가 없어 갈라진 버전으로 보지 않는다. 행이 빠진 것으로 알린다
        self.check(bump("v0.0.2", row("v0.0.2", "없음"),
                        doc_sub=[("| v0.0.1 | 2026-11-25 | 첫 승인본 | `최초` |\n", "")]), md_of("v0.0.2"), "SS-13")

    def test_rows_out_of_order(self):
        # v0.0.3 문서의 이력에 행은 모두 있는데 v0.0.2와 v0.0.3 행의 순서가 바뀌었다
        base = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        edits = bump("v0.0.3", row("v0.0.3", "없음"), base=base)
        n, a, b = md_of("v0.0.3"), row("v0.0.2", "없음"), row("v0.0.3", "없음")
        self.assertEqual(edits[n].count(f"{a}\n{b}\n"), 1)
        edits[n] = edits[n].replace(f"{a}\n{b}\n", f"{b}\n{a}\n")
        msg, = self.check(edits, n, "SS-13")["SS-13"]
        self.assertIn("행의 버전이 v0.0.1, v0.0.2, v0.0.3가 아니다", msg)

    def test_format(self):
        self.check(bump("v0.0.2", row("v0.0.2", "+Help")), md_of("v0.0.2"), "SS-13")

    def test_header_mismatch(self):
        self.check(dict([replace(MD, "| 바뀐 ID |", "| 바뀐 아이디 |")]), MD, "SS-13")

    def test_first_marker_twice(self):
        self.check(bump("v0.0.2", row("v0.0.2", "최초")), md_of("v0.0.2"), "SS-13")

    def test_duplicate_id(self):
        self.check(bump("v0.1.0", row("v0.1.0", "+a, +a")), md_of("v0.1.0"), "SS-13")

    # --- SS-14
    def test_two_steps(self):
        self.check(bump("v0.0.3", row("v0.0.3", "없음")), md_of("v0.0.3"), "SS-14")

    def test_low_unit_not_zero(self):
        base = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        self.check(bump("v0.1.1", row("v0.1.1", "~logo"), base=base), md_of("v0.1.1"), "SS-14")

    def test_patch_but_model_changed(self):
        self.check(bump("v0.0.2", row("v0.0.2", "없음"), model_sub=STATE_MODEL), md_of("v0.0.2"), "SS-14", "SS-15")

    def test_minor_but_next_changed(self):
        self.check(bump("v0.1.0", row("v0.1.0", "~next"), model_sub=NEXT, doc_sub=NEXT), md_of("v0.1.0"), "SS-14")

    def test_next_change_needs_tilde(self):
        # 마이너 행의 `없음`은 SS-13이다
        self.check(bump("v0.1.0", row("v0.1.0", "없음"), model_sub=NEXT, doc_sub=NEXT), md_of("v0.1.0"),
                   "SS-13", "SS-14", "SS-15")

    # --- SS-15
    def test_wrong_claims(self):
        got = self.check(bump("v0.0.2", row("v0.0.2", "+logo, -status-message, ~ghost, +entry")), md_of("v0.0.2"),
                         *["SS-15"] * 4)
        self.assertEqual(got["SS-15"], [f"바뀐 ID가 실제와 다르다: {t}" for t in (
            "`+`는 부모에 없고 지금 있어야 한다: logo", "`-`는 부모에 있고 지금 없어야 한다: status-message",
            "`~`는 부모와 지금 양쪽에 있어야 한다: ghost", "entry·next에는 `~`만 쓴다: +entry")])

    def test_missing_ids(self):
        # 행에는 바뀌지 않은 ~logo만 있다. 양쪽에 있는 ID의 `~`는 바뀌지 않았어도 위반이 아니다
        got = self.check(bump("v0.1.0", row("v0.1.0", "~logo"), model_sub=HELP_MODEL + NO_RETRY_MODEL + STATE_MODEL),
                         md_of("v0.1.0"), *["SS-15"] * 3)
        self.assertEqual(got["SS-15"], [f"바뀐 ID가 실제와 다르다: {t}" for t in (
            "변경된 ID가 빠졌다: offline", "삭제된 ID가 빠졌다: retry-button", "추가된 ID가 빠졌다: help-link")])

    def test_unreadable_parent_skips(self):
        edits = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        edits[model_of("v0.0.1")] = b"\xff"
        root, _ = lintcase.make_repo(self.dir, edits, git=False, wiki=False)
        self.assertEqual(only(lintcase.lint(root, None)[1], *RULES), Counter())


if __name__ == "__main__":
    unittest.main()
