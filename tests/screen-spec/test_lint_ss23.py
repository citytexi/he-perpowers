"""SS-23·SS-24·SS-25: 개정 이력 행의 항목 ID와 바뀐 ID 칸이 서로 맞는다.

SS-23은 항목의 ID가 바뀐 ID 칸에 있는지, SS-24는 새 버전 행의 모든 항목에 바뀐 ID가 있는지, SS-25는 새 버전 행의
바뀐 ID가 어느 항목에든 있는지 본다. `<br>`가 없는 행이 조용한 것은 test_lint_model02의 test_fixture_clean이 본다.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import DOC2, FIXTURE02, STEM02, bump, with_v010  # noqa: E402
from screen_spec import josa  # noqa: E402
from screen_spec.lint import ss_history  # noqa: E402

DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
OLD = "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음"
FULL = ("`+brand-area, +feedback-area` 묶음<br>"
        "`~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next` 속성")
BAD = "`+brand-area, +feedback-area` 묶음<br>문구 다듬음"


def doc(content):
    """v0.1.0 행의 내용 칸을 content로 바꾼 기획 문서."""
    assert DOC_TEXT.count(OLD) == 1
    return {DOC2: DOC_TEXT.replace(OLD, content)}


class HistoryItemsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def found(self, root, base):
        """SS-23·24·25 줄의 (규칙, 경로, 메시지). 모두 오류다."""
        lines = [l for l in lintcase.lint_lines(root, base)[1] if l[0] in ("SS-23", "SS-24", "SS-25")]
        self.assertEqual({l[1] for l in lines} - {"오류"}, set())
        return sorted((l[0], l[2], l[3]) for l in lines)

    def run_lint(self, edits, git=True):
        root, sha = lintcase.make_repo(tempfile.mkdtemp(dir=self.dir), edits, git=git, wiki=False)
        return self.found(root, sha)

    def test_full_coverage_passes(self):
        self.assertEqual(self.run_lint(with_v010(doc(FULL))), [])

    def test_ids_differ(self):
        # 부호가 다른 -logo는 칸의 ~logo와 다른 ID다
        got = self.run_lint(with_v010(doc("`+brand-area` 묶음<br>`~header` 추가<br>`-logo` 뺌")))
        self.assertEqual(got, sorted(
            [("SS-23", DOC2, "개정 이력 v0.1.0 행 항목 2의 ~header가 바뀐 ID에 없다"),
             ("SS-23", DOC2, "개정 이력 v0.1.0 행 항목 3의 -logo가 바뀐 ID에 없다")]
            + [("SS-25", DOC2, f"개정 이력 v0.1.0 행의 {i}{josa.iga(i)} 어느 항목에도 없다") for i in (
                "+feedback-area", "~logo", "~status-message", "~retry-button", "~default", "~loading",
                "~check-failed", "~offline", "~next")]))

    def test_item_without_id(self):
        # 부호 없는 `logo`도 바뀐 ID가 아니다
        got = self.run_lint(with_v010(doc(FULL + "<br>문구 다듬음<br>`logo` 정리")))
        self.assertEqual(got, [("SS-24", DOC2, f"개정 이력 v0.1.0 행 항목 {n}에 바뀐 ID가 없다") for n in (3, 4)])

    def test_none_row_skipped(self):
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 문구 다듬음<br>오타 고침 | `없음` |", base=with_v010())
        self.assertEqual(self.run_lint(edits), [])

    def test_first_row_with_br_not_checked(self):
        self.assertEqual(list(ss_history._coverage(("v0.0.1", "2026-11-01", "첫 승인본<br>메모", "`최초`"))), [])

    def test_committed_version_skipped(self):
        root, _ = lintcase.make_repo(self.dir, with_v010(doc(BAD)), wiki=False)
        root, base = lintcase.make_repo(root, {"memo.txt": "unrelated"}, wiki=False)
        self.assertEqual(self.found(root, base), [])
        # 기준 ref가 없으면 무엇이 새 버전인지 알 수 없어 검사하지 않는다
        self.assertEqual(self.found(root, "origin/nope"), [])

    def test_no_git_only_largest(self):
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 문구 다듬음 | `없음` |", base=with_v010(doc(BAD)))
        self.assertEqual(self.run_lint(edits, git=False), [])
        self.assertIn(("SS-24", DOC2, "개정 이력 v0.1.0 행 항목 2에 바뀐 ID가 없다"), self.run_lint(edits))


if __name__ == "__main__":
    unittest.main()
