"""SS-09·SS-10의 화면 모델 0.2 처리와 SS-22(0.2 참조) 사례 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -k model02
SS-11·SS-14·SS-15·SS-18의 0.2와 0.1·0.2 섞인 쌍 처리도 다룬다(v0.1.0 위에 v0.2.0·v0.1.1을 얹는 사례).
"""
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, DOC2, FIXTURE02, M2, MODEL_DIR, STEM02, bump, fixture02, only, with_v010  # noqa: E402

ERR = "오류"
BASE2 = BASE_OUT + Counter({("SS-20", "경고", M2): 2})
MODEL_RULES = ("SS-09", "SS-10", "SS-22")
SS22 = Counter({("SS-22", ERR, M2): 1})
HISTORY_RULES = ("SS-13", "SS-14", "SS-15")
V001_MODEL = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
DOC2_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
TRANSITION = ("to: [H-001]\n    transition: replace", "to: [H-001]\n    transition: push")
RETRY = ("      - id: retry-button\n        type: button\n        description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n"
         "        visible_in: [check-failed, offline]\n        a11y: {label: 다시 시도}\n        props:\n"
         "          label: 다시 시도\n          max_length: {chars: 10, lines: 1}\n")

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
    # visible_in이 없는 중간 컨테이너를 건너 가장 가까운 visible_in 있는 조상과 비교한다
    "outside_ancestor": (
        "states:\n",
        "  - id: outer\n    type: container\n    visible_in: [default]\n    children:\n"
        "      - id: middle\n        type: container\n        children:\n"
        "          - id: inner\n            type: text\n            visible_in: [check-failed]\nstates:\n",
        "inner: visible_in이 조상 outer의 visible_in 밖이다: check-failed"),
    # visible_in이 없는 요소는 조상의 visible_in 안에서만 보인다
    "copy_key_outside_ancestor": (
        "      - id: retry-button\n",
        "      - id: hint\n        type: text\n        props:\n          text: {offline: 연결 없음, loading: 확인 중}\n"
        "      - id: retry-button\n",
        "hint: props.text의 키 loading는 이 요소가 보이는 상태가 아니다"),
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
        self.assertEqual(text.count(old), 1)
        code, got = self.run_lint(with_v010({M2: text.replace(old, new)}))
        self.assertEqual(only(got, "SS-09"), Counter({("SS-09", ERR, M2): 1}))
        self.assertEqual(only(got, "SS-22"), Counter())
        self.assertEqual(code, 1)

    def test_fixture_clean_all(self):
        """v0.0.1(0.1) 위의 v0.1.0(0.2) fixture는 SS-* 전체가 BASE2와 같다(SS-11·14·15·18 포함)."""
        _, got = self.run_lint(with_v010())
        self.assertEqual(got, BASE2)

    def bumped(self, version, row, **kw):
        """with_v010() 위에 version을 얹고 lint한다. (Counter, 새 기획 문서 경로, 새 모델 경로)."""
        edits = bump(version, f"| {version} | 2026-11-28 | 변경 | `{row}` |", date="2026-11-28",
                     base=with_v010(), **kw)
        doc, model = list(edits)[-2:]
        _, got = self.run_lint(edits)
        return got, doc, model

    def history_messages(self, doc):
        _, text = lintcase._lint_in_process(self.root, self.sha)
        return sorted(tuple(line.split("\t")[::3]) for line in text.splitlines()
                      if line.startswith(HISTORY_RULES) and line.split("\t")[2] == doc)

    def assert_clean_bump(self, got, model):
        """새 버전이 더하는 줄은 새 모델의 SS-20 두 줄뿐이다."""
        self.assertEqual(got, BASE2 + Counter({("SS-20", "경고", model): 2}))

    def test_transition_only_minor(self):
        got, _, model = self.bumped("v0.2.0", "~next", model_sub=(TRANSITION,))
        self.assert_clean_bump(got, model)

    def test_transition_only_patch_rejected(self):
        _, doc, _ = self.bumped("v0.1.1", "~next", model_sub=(TRANSITION,))
        self.assertEqual(self.history_messages(doc), [("SS-14", "패치 올림인데 next가 부모 v0.1.0와 다르다")])

    def test_transition_missing_tilde_next(self):
        _, doc, _ = self.bumped("v0.2.0", "~logo", model_sub=(
            TRANSITION, ("description: 앱 로고 애니메이션. 화면 중앙", "description: 앱 로고. 화면 중앙")))
        self.assertEqual(self.history_messages(doc), [("SS-15", "바뀐 ID가 실제와 다르다: 변경된 ID가 빠졌다: next")])

    def test_move_child_is_parent_change(self):
        top = RETRY.replace("\n    ", "\n").replace("    - id", "- id", 1)
        got, _, model = self.bumped("v0.2.0", "~retry-button",
                                    model_sub=((RETRY, ""), ("states:\n", top + "states:\n")))
        self.assert_clean_bump(got, model)

    def test_insert_sibling_no_cascade(self):
        hint = "      - id: hint\n        type: text\n        visible_in: [check-failed, offline]\n"
        got, _, model = self.bumped(
            "v0.2.0", "+hint",
            model_sub=(("      - id: status-message\n", hint + "      - id: status-message\n"),),
            doc_sub=(("| feedback-area |", "| hint | 안내 영역 첫 줄 힌트 |\n| feedback-area |"),))
        self.assert_clean_bump(got, model)

    def test_mixed_legacy_parent(self):
        """0.1 부모의 logo type을 lottie로 바꿔도 v0.1.0의 ~logo 판정은 그대로다(logo는 다른 필드도 바뀌었다).

        type만 다른 경우의 legacy 대응은 test_legacy_type_only_change가 본다.
        """
        old = lintcase.replace(V001_MODEL, "  - id: logo\n    type: image", "  - id: logo\n    type: lottie")
        for row, want in (("~logo, ", []),
                          ("", [("SS-15", "바뀐 ID가 실제와 다르다: 변경된 ID가 빠졌다: logo")])):
            with self.subTest(row=row):
                doc = DOC2_TEXT.replace("+feedback-area, ~logo, ", "+feedback-area, " + row)
                self.run_lint(with_v010(dict([old, (DOC2, doc)])))
                self.assertEqual(self.history_messages(DOC2), want)

    def test_legacy_type_only_change(self):
        """0.1 부모와 0.2 자식이 logo의 type만 다를 때: lottie→image는 logo 변경, lottie→legacy+legacy_type은 변경 아님.

        개정 이력에는 logo를 적지 않는다(`~next`는 바뀌지 않았어도 적을 수 있다). logo가 바뀐 것으로 보이면 SS-15가 빠졌다고 알린다.
        """
        md = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
        base = dict([(md, (lintcase.EXAMPLE / md).read_text(encoding="utf-8")),
                     lintcase.replace(V001_MODEL, "  - id: logo\n    type: image", "  - id: logo\n    type: lottie")])
        to02 = ('schema_version: "0.1"', 'schema_version: "0.2"')
        cases = (("    type: image", [("SS-15", "바뀐 ID가 실제와 다르다: 변경된 ID가 빠졌다: logo")]),
                 ("    type: legacy\n    legacy_type: lottie", []))
        for new_type, want in cases:
            with self.subTest(new_type=new_type):
                edits = bump("v0.1.0", "| v0.1.0 | 2026-11-28 | 변경 | `~next` |", date="2026-11-28", base=base,
                             model_sub=(to02, ("    type: lottie", new_type)))
                self.run_lint(edits)
                doc = list(edits)[-2]
                self.assertEqual(self.history_messages(doc), want)

    def test_shared_nodes_rejected_quickly(self):
        """앵커·별칭으로 같은 요소를 겹쳐 쓰면 SS-09 한 줄만 내고 곧 끝난다(지수적으로 펼치지 않는다)."""
        lines = ["  - &a0 {id: x0, type: text}\n"]
        for i in range(1, 41):
            lines.append(f"  - &a{i} {{id: x{i}, type: container, children: [*a{i-1}, *a{i-1}]}}\n")
        edits = with_v010(dict([fixture02("states:\n", "".join(lines) + "states:\n")]))
        start = time.monotonic()
        code, got = self.run_lint(edits)
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertEqual(code, 1)
        self.assertEqual(only(got, "SS-10", "SS-22"), Counter())
        self.assertEqual(self.messages(edits, "SS-09"),
                         ["elements[3].children[0]: 앵커·별칭으로 같은 노드를 여러 번 쓰지 않는다"])

    def test_frontmatter_without_transition(self):
        _, got = self.run_lint(with_v010())
        self.assertEqual(only(got, "SS-11"), Counter())
        self.assertEqual(DOC2_TEXT.count("    to: [H-001]\n"), 1)
        doc = DOC2_TEXT.replace("    to: [H-001]\n", "    to: [H-001]\n    transition: replace\n")
        self.assertEqual(self.messages(with_v010({DOC2: doc}), "SS-11"),
                         ["next가 화면 모델과 다르다(순서까지 같아야 한다)"])

    def test_ss18_nested(self):
        row = "| brand-area | 브랜드 영역. `logo`를 담는다 |\n"
        self.assertEqual(DOC2_TEXT.count(row), 1)
        msgs = self.messages(with_v010({DOC2: DOC2_TEXT.replace(row, "")}), "SS-18")
        self.assertEqual(msgs, ["모델 요소 brand-area이 표에 없다"])

    def test_v01_unchanged(self):
        code, got = self.run_lint(None)
        self.assertEqual(got, BASE_OUT)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
