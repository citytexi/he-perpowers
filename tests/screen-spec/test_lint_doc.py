"""SS-11·SS-12·SS-17·SS-18(기획 문서) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k doc"""
import datetime
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, EXAMPLE, only, replace  # noqa: E402

RULES = ("SS-11", "SS-12", "SS-17", "SS-18")
D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
MODEL = D + "A-001-스플래시-기획-v0.0.1.screen.yaml"
ERR = "오류"
TEXT = (EXAMPLE / MD).read_text(encoding="utf-8")


def md_edit(old, new):
    return dict([replace(MD, old, new)])


def line_of(prefix):
    """MD에서 prefix로 시작하는 줄(개행 포함)."""
    lines = [l for l in TEXT.splitlines(keepends=True) if l.startswith(prefix)]
    assert len(lines) == 1, prefix
    return lines[0]


def section(title, nxt):
    start = TEXT.index(f"## {title}\n")
    return TEXT[start:TEXT.index(f"## {nxt}\n")]


def one(rule):
    return Counter({(rule, ERR, MD): 1})


class DocTest(unittest.TestCase):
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

    def full(self, edits):
        root, sha = lintcase.make_repo(self.dir, edits)
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))

    # --- SS-11
    def test_key_missing(self):
        self.check(md_edit("app: sample\n", ""), one("SS-11"))

    def test_key_extra(self):
        self.check(md_edit("type: screen-spec\n", "type: screen-spec\nstatus: current\n"), one("SS-11"))

    def test_date_format(self):
        self.check(md_edit("date: 2026-11-25", "date: 2026/11/25"), one("SS-11"))

    def test_date_object_ok(self):
        # 예시의 date: 는 따옴표 없는 YAML 날짜라 datetime.date로 읽히고, 그대로 통과한다
        from screen_spec.lint import specdoc
        self.assertIsInstance(specdoc.parse(TEXT).frontmatter["date"], datetime.date)
        self.full({})

    def test_date_string_ok(self):
        self.full(md_edit("date: 2026-11-25", 'date: "2026-11-25"'))

    def test_version_number(self):
        self.check(md_edit("version: v0.0.1\nscreen_id", "version: 0.0.1\nscreen_id"), one("SS-11"))

    def test_screen_model_link(self):
        self.check(md_edit("기획-v0.0.1.screen.yaml]]", "기획-v0.0.2.screen.yaml]]"), one("SS-11"))

    def test_entry_order(self):
        a = "  - when: 앱 아이콘으로 실행\n    from: [external]\n"
        b = "  - when: 푸시 알림이나 딥링크로 실행\n    from: [external]\n"
        self.check(md_edit(a + b, b + a), one("SS-11"))

    def test_frontmatter_yaml_error(self):
        # 프론트매터 한 줄만 보고하고, 본문 검사는 계속하지만 본문은 정상이라 더 없다
        self.check(md_edit("app: sample\n", "app: [\n"), one("SS-11"))

    def test_unreadable_md(self):
        self.check({MD: TEXT.encode("utf-8") + b"\xff"}, one("SS-11"))

    def test_model_missing_skips_comparisons(self):
        # 모델 비교(entry/next, SS-17, SS-18)는 건너뛴다. 쌍이 없는 것은 SS-06이 보고한다
        self.check({MODEL: None}, Counter())

    # --- SS-12
    def test_section_order(self):
        spec = section("확정 스펙", "상태")
        state = section("상태", "화면 구성 요소")
        self.check(md_edit(spec + state, state + spec), one("SS-12"))

    def test_other_section(self):
        self.check(md_edit("## 개발자 메모\n", "## 참고\n\n없음\n\n## 개발자 메모\n"), one("SS-12"))

    def test_empty_section(self):
        self.check(md_edit(section("개발자 메모", "미확정 사항"), "## 개발자 메모\n\n\n"), one("SS-12"))

    def test_no_move_section(self):
        self.check(md_edit(section("이동과 중단", "개발자 메모"), "## 이동과 중단\n\n없음\n\n"), one("SS-12"))

    # --- SS-17
    def test_state_row_missing(self):
        # 기본 세트 8행 조건 하나만 위반(권한 거부는 모델에 없는 종류)
        self.check(md_edit(line_of("| 권한 거부 |"), ""), one("SS-17"))

    def test_kind_mismatch(self):
        # 3줄: 오프라인 행의 check-failed가 kind 불일치, 모델 상태 offline이 표에 없음,
        # check-failed가 표에 두 번
        self.check(md_edit("| 오프라인 | offline |", "| 오프라인 | check-failed |"),
                   Counter({("SS-17", ERR, MD): 3}))

    def test_na_misuse(self):
        # 3줄: loading 종류가 모델에 있는데 해당 없음, 모델 상태 loading이 표에 없음,
        # 해당 없음 행인데 자동 전이 칸이 차 있음
        self.check(md_edit("| 로딩 | loading |", "| 로딩 | 해당 없음 |"), Counter({("SS-17", ERR, MD): 3}))

    def test_na_tbd_rows_leave_action_cells_empty(self):
        # 해당 없음 행 하나(사용자 행동 채움), 미확정 행 하나(자동 전이 채움): 행마다 SS-17 한 줄
        na = line_of("| 빈 |")
        tbd = line_of("| 에러(사용자가 해결 불가) |")
        edited = md_edit(na, na.replace("| | |\n", "| 없음 | |\n"))
        self.check(edited, one("SS-17"))
        both = {MD: TEXT.replace(na, na.replace("| | |\n", "| 없음 | |\n"))
                         .replace(tbd, tbd.replace("| | |\n", "| | 없음 |\n"))}
        self.check(both, Counter({("SS-17", ERR, MD): 2}))

    def test_na_row_with_empty_content(self):
        row = line_of("| 권한 거부 |")
        self.check(md_edit(row, "| 권한 거부 | 해당 없음 | | | |\n"), one("SS-17"))

    def test_state_id_not_in_model(self):
        # 기타 행의 상태 ID가 모델에 없다. 다른 위반은 없다
        row = line_of("| 권한 거부 |")
        self.check(md_edit(row, row + "| 기타 | ghost | 모델에 없는 상태 | | |\n"), one("SS-17"))

    def test_extra_row_must_be_custom_label(self):
        # 기본 세트 8행 뒤에 기타가 아닌 라벨의 행이 온다
        row = line_of("| 권한 거부 |")
        self.check(md_edit(row, row + "| 빈 | 해당 없음 | 또 다른 빈 상태 | | |\n"), one("SS-17"))

    def test_tbd_without_section(self):
        self.check(md_edit(TEXT[TEXT.index("## 미확정 사항"):],
                           "## 미확정 사항\n\n없음\n"), one("SS-17"))

    def test_pipe_in_cell(self):
        self.full(md_edit("토큰·버전 확인 | 없음 |", "토큰·버전 확인 \\| 추가 | 없음 |"))

    # --- SS-18
    def test_element_missing(self):
        self.check(md_edit(line_of("| retry-button |"), ""), one("SS-18"))

    def test_element_duplicate(self):
        row = line_of("| logo |")
        self.check(md_edit(row, row + row), one("SS-18"))

    def test_element_not_in_model(self):
        row = line_of("| retry-button |")
        self.check(md_edit(row, row + "| spinner | x |\n"), one("SS-18"))


if __name__ == "__main__":
    unittest.main()
