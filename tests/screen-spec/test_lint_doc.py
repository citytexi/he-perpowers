"""SS-11·SS-12·SS-17·SS-18(기획 문서) 사례 테스트.

한 규칙의 서로 가리지 않는 위반은 문서 하나에 모아 메시지까지 정확히 비교한다.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, EXAMPLE  # noqa: E402

RULES = ("SS-11", "SS-12", "SS-17", "SS-18")
MD = lintcase.MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
ERR = "오류"
TEXT = (EXAMPLE / MD).read_text(encoding="utf-8")


def edit(*subs):
    """TEXT에서 (옛 문자열, 새 문자열)을 차례로 정확히 한 번씩 바꾼다."""
    text = TEXT
    for old, new in subs:
        assert text.count(old) == 1, f"{old!r} 가 {text.count(old)}번 있다"
        text = text.replace(old, new)
    return text


def line_of(prefix):
    """MD에서 prefix로 시작하는 줄(개행 포함)."""
    lines = [l for l in TEXT.splitlines(keepends=True) if l.startswith(prefix)]
    assert len(lines) == 1, prefix
    return lines[0]


def section(title, nxt):
    start = TEXT.index(f"## {title}\n")
    return TEXT[start:TEXT.index(f"## {nxt}\n")]


class DocTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def check(self, text, rule, *messages):
        """문서를 text로 바꾸면 RULES에서 rule의 messages만 MD에 난다."""
        root, _ = lintcase.make_repo(self.dir, {MD: text}, git=False, wiki=False)
        code, lines = lintcase.lint_lines(root, None)
        self.assertEqual(sorted(l for l in lines if l[0] in RULES), sorted((rule, ERR, MD, m) for m in messages))
        self.assertEqual(code, 1)

    def test_valid_variants(self):
        # 따옴표를 붙인 날짜와 칸 안의 이스케이프한 `|`
        root, sha = lintcase.make_repo(self.dir, {MD: edit(
            ("date: 2026-11-25", 'date: "2026-11-25"'),
            ("토큰·버전 확인 | 없음 |", "토큰·버전 확인 \\| 추가 | 없음 |"))}, wiki=False)
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))

    # --- SS-11
    def test_frontmatter(self):
        a = "  - when: 앱 아이콘으로 실행\n    from: [external]\n"
        b = "  - when: 푸시 알림이나 딥링크로 실행\n    from: [external]\n"
        self.check(edit(("app: sample\n", ""), ("type: screen-spec\n", "type: screen-spec\nstatus: current\n"),
                        ("date: 2026-11-25", "date: 2026/11/25"),
                        ("version: v0.0.1\nscreen_id", "version: 0.0.1\nscreen_id"),
                        ("기획-v0.0.1.screen.yaml]]", "기획-v0.0.2.screen.yaml]]"), (a + b, b + a)),
                   "SS-11",
                   "프론트매터에 키가 없다: app",
                   "프론트매터에 허용되지 않은 키가 있다: status",
                   "date가 YYYY-MM-DD가 아니다: '2026/11/25'",
                   "version '0.0.1'이 문자열 v0.0.1와 같지 않다",
                   "screen_model '[[A-001-스플래시-기획-v0.0.2.screen.yaml]]'이 문자열 "
                   "[[A-001-스플래시-기획-v0.0.1.screen.yaml]]와 같지 않다",
                   "entry가 화면 모델과 다르다(순서까지 같아야 한다)")

    def test_unreadable(self):
        # 읽을 수 없는 문서와 프론트매터는 SS-11 한 줄만 낸다. 본문이 정상이면 다른 규칙은 조용하다
        for data in (TEXT.encode("utf-8") + b"\xff", edit(("app: sample\n", "app: [\n"))):
            with self.subTest(kind=type(data).__name__):
                root, _ = lintcase.make_repo(tempfile.mkdtemp(dir=self.dir), {MD: data}, git=False, wiki=False)
                code, got = lintcase.lint(root, None, rules=RULES)
                self.assertEqual((code, got), (1, {("SS-11", ERR, MD): 1}))

    # --- SS-12
    def test_sections(self):
        spec = section("확정 스펙", "상태")
        state = section("상태", "화면 구성 요소")
        self.check(edit((spec + state, state + spec),
                        (section("이동과 중단", "개발자 메모"), "## 이동과 중단\n\n없음\n\n"),
                        (section("개발자 메모", "미확정 사항"), "## 참고\n\n없음\n\n")),
                   "SS-12",
                   "없는 섹션: 개발자 메모",
                   "양식에 없는 `##` 섹션: 참고",
                   "섹션 순서가 양식과 다르다",
                   "이동과 중단 섹션에 `없음`을 쓸 수 없다")

    # --- SS-17
    def test_state_rows(self):
        na, tbd, denied = line_of("| 빈 |"), line_of("| 에러(사용자가 해결 불가) |"), line_of("| 권한 거부 |")
        self.check(edit(("| 로딩 | loading |", "| 로딩 | 해당 없음 |"),
                        (na, na.replace("| | |\n", "| 없음 | |\n")),
                        (tbd, tbd.replace("| | |\n", "| | 없음 |\n")),
                        ("| 오프라인 | offline |", "| 오프라인 | check-failed |"),
                        (denied, "| 권한 거부 | 해당 없음 | | | |\n| 기타 | ghost | 모델에 없는 상태 | | |\n")),
                   "SS-17",
                   "loading 종류가 모델에 있는데 해당 없음를 썼다",
                   "상태 표 2번째 행(로딩)이 해당 없음인데 사용자 행동·자동 전이 칸이 비어 있지 않다",
                   "모델 상태 loading이 표에 없다",
                   "상태 표 3번째 행(빈)이 해당 없음인데 사용자 행동·자동 전이 칸이 비어 있지 않다",
                   "상태 표 6번째 행(에러(사용자가 해결 불가))이 미확정인데 사용자 행동·자동 전이 칸이 비어 있지 않다",
                   "상태 ID check-failed의 kind가 error-recoverable라 오프라인 행과 맞지 않다",
                   "모델 상태 offline이 표에 없다",
                   "모델 상태 check-failed이 표에 2번 나온다",
                   "권한 거부 행이 해당 없음인데 내용 칸이 비어 있다",
                   "상태 ID 'ghost'가 모델에 없다")

    def test_extra_row_must_be_custom_label(self):
        # 기본 세트 8행 뒤에 기타가 아닌 라벨의 행이 온다
        row = line_of("| 권한 거부 |")
        self.check(edit((row, row + "| 빈 | 해당 없음 | 또 다른 빈 상태 | | |\n")), "SS-17",
                   "상태 표에 기본 세트 8행이 순서대로 없다(그 아래는 `기타` 행만 올 수 있다)")

    def test_tbd_without_section(self):
        self.check(edit((TEXT[TEXT.index("## 미확정 사항"):], "## 미확정 사항\n\n없음\n")), "SS-17",
                   "상태 ID에 미확정가 있는데 미확정 사항 섹션이 비었다")

    # --- SS-18
    def test_elements(self):
        logo = line_of("| logo |")
        self.check(edit((logo, logo + logo), (line_of("| retry-button |"), "| spinner | x |\n")), "SS-18",
                   "요소 logo이 표에 2번 나온다",
                   "모델 요소 retry-button이 표에 없다",
                   "표의 요소 'spinner'가 모델에 없다")


if __name__ == "__main__":
    unittest.main()
