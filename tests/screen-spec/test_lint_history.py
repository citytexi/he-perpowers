"""SS-13·SS-14·SS-15(개정 이력·버전) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k history"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, bump, only, replace  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402

RULES = ("SS-13", "SS-14", "SS-15")
D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
ERR = "오류"
ROW1 = "| v0.0.1 | 2026-11-25 | 첫 승인본 | `최초` |"


def md_of(v):
    return D + f"A-001-스플래시-기획-{v}.md"


def model_of(v):
    return D + f"A-001-스플래시-기획-{v}.screen.yaml"


def row(v, ids, text="변경"):
    return f"| {v} | 2026-11-26 | {text} | `{ids}` |"


NOTE = [("## 개발자 메모\n", "## 개발자 메모\n\n- 추가 메모\n")]
HELP_MODEL = [("states:\n", "  - id: help-link\n    type: button\n    description: 도움말 링크\nstates:\n")]
HELP_DOC = [("| retry-button |", "| help-link | 도움말 링크 |\n| retry-button |")]
NEXT_MODEL = [("앱 버전이 지원 범위이고 로그인 토큰이 유효함", "앱 버전이 지원 범위이고 토큰이 유효함")]
NEXT_DOC = NEXT_MODEL
STATE_MODEL = [("네트워크 없음. 안내 문구와 재시도 버튼", "네트워크 없음. 안내 문구만")]


def one(rule, path):
    return Counter({(rule, ERR, path): 1})


class HistoryTest(unittest.TestCase):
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

    def full(self, edits, version):
        # 종료 코드 0을 본다. 새 기획 문서의 sources 페이지(WK-06)는 이 검사 밖이라 위키 없이 만든다
        root, sha = lintcase.make_repo(self.dir, edits, wiki=False)
        want = BASE_OUT + Counter({("SS-20", "경고", model_of(version)): 2})
        self.assertEqual(lintcase.lint(root, sha), (0, want))

    def minor(self, ids="+help-link", **kw):
        return bump("v0.1.0", row("v0.1.0", ids), model_sub=HELP_MODEL, doc_sub=HELP_DOC, **kw)

    def test_patch_ok(self):
        self.full(bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE), "v0.0.2")

    def test_minor_ok(self):
        self.full(self.minor(), "v0.1.0")

    def test_first_row_not_first(self):
        self.check(dict([replace(MD, "`최초`", "`없음`")]), one("SS-13", MD))

    def test_row_missing(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=[(ROW1 + "\n", "")]), one("SS-13", n))

    def test_parent_row_changed(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=[("첫 승인본", "처음")]), one("SS-13", n))

    def test_rows_out_of_order(self):
        # v0.0.3 문서의 이력에 행은 모두 있는데 v0.0.2와 v0.0.3 행의 순서가 바뀌었다
        base = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        edits = bump("v0.0.3", row("v0.0.3", "없음"), base=base)
        n = md_of("v0.0.3")
        lines = edits[n].split("\n")
        a = next(i for i, l in enumerate(lines) if l.startswith("| v0.0.2 |"))
        self.assertTrue(lines[a + 1].startswith("| v0.0.3 |"))
        lines[a], lines[a + 1] = lines[a + 1], lines[a]
        edits[n] = "\n".join(lines)
        root, sha = lintcase.make_repo(self.dir, edits)
        code, got = lintcase.lint(root, sha)
        self.assertEqual((code, only(got, *RULES)), (1, one("SS-13", n)))
        msgs = [i.message for i in lintpkg.run(root, sha) if i.rule == "SS-13"]
        self.assertEqual(len(msgs), 1)
        self.assertIn("행의 버전이 v0.0.1, v0.0.2, v0.0.3가 아니다", msgs[0])

    def test_format(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "+Help")), one("SS-13", n))

    def test_no_backtick(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", "| v0.0.2 | 2026-11-26 | 변경 | 없음 |"), one("SS-13", n))

    def test_header_mismatch(self):
        edits = dict([replace(MD, "| 바뀐 ID |", "| 바뀐 아이디 |")])
        self.check(edits, one("SS-13", MD))

    def test_none_on_minor(self):
        n = md_of("v0.1.0")
        self.check(bump("v0.1.0", row("v0.1.0", "없음"), model_sub=HELP_MODEL, doc_sub=HELP_DOC),
                   Counter({("SS-13", ERR, n): 1, ("SS-15", ERR, n): 1}))

    def test_first_marker_twice(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "최초")), one("SS-13", n))

    def test_two_steps(self):
        n = md_of("v0.0.3")
        self.check(bump("v0.0.3", row("v0.0.3", "없음")), one("SS-14", n))

    def test_low_unit_not_zero(self):
        base = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        edits = bump("v0.1.1", row("v0.1.1", "~logo"), base=base)
        self.check(edits, one("SS-14", md_of("v0.1.1")))

    def test_patch_but_model_changed(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "없음"), model_sub=STATE_MODEL),
                   Counter({("SS-14", ERR, n): 1, ("SS-15", ERR, n): 1}))

    def test_minor_but_next_changed(self):
        n = md_of("v0.1.0")
        self.check(bump("v0.1.0", row("v0.1.0", "~next"), model_sub=NEXT_MODEL, doc_sub=NEXT_DOC),
                   one("SS-14", n))

    def test_missing_id(self):
        n = md_of("v0.1.0")
        self.check(self.minor("~logo"), one("SS-15", n))

    def test_tilde_on_unknown_id(self):
        # ghost는 부모에도 지금도 없다. 행에 ~ghost만 더하고 모델은 안 바꾼 패치 올림
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "~ghost"), doc_sub=NOTE), one("SS-15", n))

    def test_removed_id_missing_from_row(self):
        # 마이너 올림에서 retry-button이 사라졌는데 행이 다른 변경(~logo)이나 다른 ID만 적는다
        n = md_of("v0.1.0")
        model_sub = [("  - id: retry-button\n    type: button\n    description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n", "")]
        doc_sub = [("| retry-button | 토큰·버전 확인 다시 시도. `check-failed`, `offline`에서만 보인다 |\n", "")]
        for ids in ("~logo", "+help-link"):
            with self.subTest(ids=ids):
                sub = self.dir / ids.strip("~+")
                sub.mkdir()
                root, sha = lintcase.make_repo(sub, bump("v0.1.0", row("v0.1.0", ids),
                                                         model_sub=model_sub, doc_sub=doc_sub))
                code, got = lintcase.lint(root, sha)
                got = only(got, *RULES)
                # 삭제 누락은 항상 나온다. ~logo는 logo가 안 바뀌었으니 ~logo 자체도 어긋나지 않는다(양쪽에 있음)
                want = Counter({("SS-15", ERR, n): 1}) if ids == "~logo" else Counter({("SS-15", ERR, n): 2})
                self.assertEqual(got, want)
                self.assertEqual(code, 1)

    def test_wrong_plus(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "+logo")), one("SS-15", n))

    def test_unchanged_tilde_ok(self):
        self.full(bump("v0.0.2", row("v0.0.2", "~logo"), doc_sub=NOTE), "v0.0.2")

    def test_minus_needs_removal(self):
        n = md_of("v0.0.2")
        self.check(bump("v0.0.2", row("v0.0.2", "-logo")), one("SS-15", n))

    def test_next_change_needs_tilde(self):
        n = md_of("v0.1.0")
        self.check(bump("v0.1.0", row("v0.1.0", "없음"), model_sub=NEXT_MODEL, doc_sub=NEXT_DOC),
                   Counter({("SS-13", ERR, n): 1, ("SS-14", ERR, n): 1, ("SS-15", ERR, n): 1}))

    def test_unreadable_parent_skips(self):
        edits = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        edits[model_of("v0.0.1")] = b"\xff"
        self.check(edits, Counter())


if __name__ == "__main__":
    unittest.main()
