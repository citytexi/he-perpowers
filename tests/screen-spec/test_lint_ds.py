"""SS-00 설정 키 lint.custom_element_max_percent 검사와 디자인 준비 검사.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ds.py'
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, CFG, DS_EXAMPLE, M2, V001, only, with_v010  # noqa: E402

BASE_REF = "  base_ref: origin/develop\n"
DS_IDS = tuple(f"DS-0{n}" for n in range(1, 10))


class LintDsConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def repo(self, value=None):
        edits = {}
        if value is not None:
            rel, text = lintcase.replace(
                CFG, BASE_REF, BASE_REF + f"  custom_element_max_percent: {value}\n")
            edits[rel] = text
        return lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits)

    def lint_with_pct(self, value):
        root, sha = self.repo(value)
        return lintcase.lint(root, sha)

    def text_for(self, value):
        root, sha = self.repo(value)
        return lintcase._lint_in_process(root, sha)[1]

    def test_config_key_valid(self):
        for v in ("1", "20", "100"):
            code, got = self.lint_with_pct(v)
            self.assertEqual((code, only(got, "SS-00")), (0, Counter()), v)

    def test_config_key_invalid(self):
        for v in ("0", "101", '"20"', "true", "20.5"):
            code, got = self.lint_with_pct(v)
            self.assertEqual((code, only(got, "SS-00")),
                             (1, Counter({("SS-00", "오류", CFG): 1})), v)
        self.assertIn("lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 0)",
                      self.text_for("0"))

    def test_config_key_absent_is_default(self):
        root, sha = self.repo()
        self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))


CUSTOM2 = """  - id: extra-a
    type: custom
    props: {html: "<b>a</b>", reason: 자체 그림}
  - id: extra-b
    type: custom
    props: {html: "<b>b</b>", reason: 자체 그림}
"""
ANCHOR = """  - &dup
    id: dup-el
    type: text
    props: {text: 안녕}
  - *dup
"""
LOGO_IMAGE = "  - id: logo\n    type: image\n"
LOGO_CUSTOM = "  - id: logo\n    type: custom\n"
# 예시 v0.0.1의 retry-button을 컨테이너로 바꾸고 그 아래에 같은 ID를 다시 둔다(retry-button > wrap > retry-button).
NESTED_DUP = ("  - id: retry-button\n    type: button\n",
              "  - id: retry-button\n    type: container\n    children:\n      - id: wrap\n        type: container\n"
              "        children:\n          - id: retry-button\n            type: button\n")


class LintDsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_edits(self, edits, **kw):
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), edits)
        return lintcase.lint(root, sha, rules=None, **kw)

    def m2(self, old, new, count=1):
        return with_v010(dict([lintcase.fixture02(old, new, count)]))

    def m2_custom(self, extra=None):
        """M2의 elements 끝에 custom 요소 2개를 더한 edits. extra가 있으면 그것을 설정 파일 내용으로 쓴다."""
        rel, text = lintcase.fixture02("\nstates:\n", "\n" + CUSTOM2 + "states:\n")
        edits = {CFG: extra} if extra else {}
        edits[rel] = text
        return with_v010(edits)

    def test_model_rules_run_once(self):
        """lint 한 번에 SS-09·SS-10(ss_model)과 SS-22(ss_refs) 검사는 모델마다 한 번만 돈다. DS 건너뛰기 판정은 그 결과를 다시 쓴다(#25)."""
        from screen_spec import lint
        from screen_spec.lint import ss_model, ss_refs
        root, _ = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)), with_v010())
        calls = Counter()
        saved = ss_model._model, ss_refs._model

        def count(name, fn):
            def wrapped(ctx, *args):
                calls[name] += 1
                return fn(ctx, *args)
            return wrapped
        ss_model._model, ss_refs._model = count("ss_model", saved[0]), count("ss_refs", saved[1])
        try:
            lint.run(root, None, notes=True)
        finally:
            ss_model._model, ss_refs._model = saved
        self.assertEqual(calls, Counter({"ss_model": 2, "ss_refs": 2}))   # 모델 두 개(v0.0.1, v0.1.0)

    def test_example_default_output_unchanged(self):
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)))
        self.assertEqual(lintcase.lint(root, sha, rules=None), (0, BASE_OUT))

    def test_example_notes(self):
        self.assertEqual(self.run_edits({}, notes=True), (0, BASE_OUT + DS_EXAMPLE))

    def test_example_message(self):
        root, sha = lintcase.make_repo(Path(tempfile.mkdtemp(dir=self.dir)))
        text = lintcase._lint_in_process(root, sha, True)[1]
        self.assertIn("DS-06\t참고\t" + V001 + "\tA-001: next[0], next[1]에 이동 방식(transition)이 없다", text)

    def test_only_largest_version(self):
        _, got = self.run_edits(with_v010(), notes=True)
        self.assertEqual(only(got, *DS_IDS), Counter())

    def test_largest_version_failure(self):
        _, got = self.run_edits(self.m2("          max_length: {chars: 10, lines: 1}\n", ""), notes=True)
        self.assertEqual(only(got, *DS_IDS), Counter({("DS-03", "참고", M2): 1}))

    def test_ds08_warning_without_notes(self):
        _, got = self.run_edits(self.m2_custom())
        self.assertEqual(only(got, "DS-08"), Counter({("DS-08", "경고", M2): 1}))
        self.assertEqual(only(got, "SS-09", "SS-10", "SS-22", "LINT-ERR"), Counter())

    def test_ds08_threshold_config(self):
        rel, text = lintcase.replace(CFG, BASE_REF, BASE_REF + "  custom_element_max_percent: 50\n")
        edits = self.m2_custom()
        edits[rel] = text
        _, got = self.run_edits(edits)
        self.assertEqual(only(got, "DS-08"), Counter())

    def test_invalid_config_uses_default(self):
        rel, text = lintcase.replace(CFG, BASE_REF, BASE_REF + "  custom_element_max_percent: 0\n")
        edits = self.m2_custom()
        edits[rel] = text
        code, got = self.run_edits(edits)
        self.assertEqual((code, only(got, "SS-00", "DS-08")),
                         (1, Counter({("SS-00", "오류", CFG): 1, ("DS-08", "경고", M2): 1})))

    def test_broken_model_skipped(self):
        for old, new in (("  - id: brand-area\n    type: container\n", "  - id: brand-area\n    type: 3\n"),
                         ("\nstates:\n", "\n" + ANCHOR + "states:\n")):
            _, got = self.run_edits(self.m2(old, new), notes=True)
            self.assertEqual(only(got, *DS_IDS, "LINT-ERR"), Counter(), new)
            self.assertEqual(only(got, "SS-09")["SS-09", "오류", M2] >= 1, True, new)

    def test_top_version_without_model(self):
        edits = with_v010()
        del edits[M2]   # v0.1.0에 문서만 둔다(모델은 v0.0.1에만 있다)
        _, got = self.run_edits(edits, notes=True)
        self.assertEqual(only(got, *DS_IDS), Counter())

    def test_legacy_broken_structure_skipped(self):
        text = (lintcase.EXAMPLE / V001).read_text(encoding="utf-8")
        self.assertEqual(text.count("\nstates:\n"), 1)
        _, got = self.run_edits({V001: text.replace("\nstates:\n", "\nstatez:\n")}, notes=True)
        self.assertEqual(only(got, *DS_IDS, "LINT-ERR"), Counter())
        self.assertGreaterEqual(only(got, "SS-09")["SS-09", "오류", V001], 1)

    def test_legacy_self_nested_duplicate(self):
        # 0.1 SS-10은 최상위만 보므로 검사가 돈다. 노출 계산이 끝나야 하고 기본 출력은 그대로다
        edits = dict([lintcase.replace(V001, *NESTED_DUP)])
        self.assertEqual(self.run_edits(edits), (0, BASE_OUT))
        _, got = self.run_edits(edits, notes=True)
        self.assertEqual(only(got, "LINT-ERR"), Counter())

    def test_legacy_custom_no_ds08(self):
        # 0.1의 자유 문자열 type: custom은 DS-08 대상이 아니다. 0.1만 있는 저장소의 기본 출력은 그대로다
        edits = dict([lintcase.replace(V001, LOGO_IMAGE, LOGO_CUSTOM)])
        self.assertEqual(self.run_edits(edits), (0, BASE_OUT))

    def test_ref_error_model_skipped(self):
        # 가장 큰 버전의 0.2 모델에 SS-22 오류(없는 요소를 가리키는 by)가 있으면 render처럼 DS를 내지 않는다
        _, got = self.run_edits(self.m2("        by: retry-button\n", "        by: ghost-button\n", 2), notes=True)
        self.assertEqual(only(got, *DS_IDS, "LINT-ERR"), Counter())
        self.assertGreaterEqual(only(got, "SS-22")["SS-22", "오류", M2], 1)
        self.assertEqual(only(got, "SS-09"), Counter())

    def test_duplicate_id_model_skipped(self):
        # 가장 큰 버전의 0.2 모델에 SS-10 오류(같은 ID)가 있으면 render처럼 DS를 내지 않는다
        dup = "  - id: extra\n    type: text\n  - id: extra\n    type: text\n"
        _, got = self.run_edits(self.m2("\nstates:\n", "\n" + dup + "states:\n"), notes=True)
        self.assertEqual(only(got, *DS_IDS, "LINT-ERR"), Counter())
        self.assertGreaterEqual(only(got, "SS-10")["SS-10", "오류", M2], 1)
        self.assertEqual(only(got, "SS-09"), Counter())

    def test_unknown_schema_version_skipped(self):
        _, got = self.run_edits(self.m2('schema_version: "0.2"', 'schema_version: "0.9"'), notes=True)
        self.assertEqual(only(got, *DS_IDS, "LINT-ERR"), Counter())


if __name__ == "__main__":
    unittest.main()
