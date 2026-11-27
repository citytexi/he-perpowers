"""lint 규칙 정확성 회귀 테스트(리뷰 지적 사항). 실행: python3 -m unittest discover -s tests/screen-spec -k regress"""
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, EXAMPLE, bump, replace  # noqa: E402
from screen_spec import compat, yamlio  # noqa: E402
from screen_spec.lint import Issue, format_issue  # noqa: E402

D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
MODEL = D + "A-001-스플래시-기획-v0.0.1.screen.yaml"
REG = "screen-ids.yaml"
CFG = "screen-spec.config.yaml"
ERR = "오류"
NOTE = [("## 개발자 메모\n", "## 개발자 메모\n\n- 추가 메모\n")]


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def nfd(s):
    return unicodedata.normalize("NFD", s)


def md_of(v):
    return D + f"A-001-스플래시-기획-{v}.md"


def row(v, ids):
    return f"| {v} | 2026-11-26 | 변경 | `{ids}` |"


def second_screen(md_extra=""):
    """A-002_로그인 화면 폴더(예시를 이름만 바꿔 복사)."""
    edits = {}
    for rel in (MD, MODEL):
        text = read(rel).replace("A-001", "A-002").replace("스플래시", "로그인")
        if rel == MD:
            text += md_extra
        edits[rel.replace("A-001", "A-002").replace("스플래시", "로그인")] = text
    return edits


def run_lines(root, base, cwd=None, env=None):
    """(종료 코드, Counter[(ID, 수준, 경로, 메시지)]). 모든 줄이 정확히 4칸인지도 본다."""
    cmd = lintcase.CLI + ["lint"] + (["--root", str(root)] if root else []) + (["--base", base] if base else [])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=cwd,
                         env=lintcase._ENV if env is None else env, check=False)
    assert res.stderr == "", res.stderr
    out = Counter()
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        assert len(parts) == 4, repr(line)
        out[tuple(parts)] += 1
    return res.returncode, out


def pick(c, *rules):
    return Counter({k: v for k, v in c.items() if k[0] in rules})


def base_lines():
    """예시 트리의 기본 출력(SS-20 경고 두 줄)."""
    return Counter({k + (m,): 1 for k, m in (
        (("SS-20", "경고", MODEL), "A-002는 등록만 되고 raw/에 아직 없다"),
        (("SS-20", "경고", MODEL), "H-001는 등록만 되고 raw/에 아직 없다"))})


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def lint(self, edits, git=True, wiki=True):
        root, sha = lintcase.make_repo(self.dir, edits, git=git, wiki=wiki)
        return run_lines(root, sha)


TIMEOUT_MODEL = ("  - id: offline\n", "  - id: timeout\n    kind: error-recoverable\n    description: 시간 초과\n"
                 "  - id: offline\n")
TIMEOUT_ROW = "| 에러(사용자가 해결 가능) | timeout | 시간 초과 | `retry-button` → `loading` | 없음 |"


class StateRepeatTest(Base):
    """1. 같은 종류의 상태는 같은 라벨로 행을 반복한다(§7, §8)."""

    def test_repeated_label_ok(self):
        edits = dict([replace(MODEL, *TIMEOUT_MODEL),
                      replace(MD, "| 에러(사용자가 해결 불가) |", TIMEOUT_ROW + "\n| 에러(사용자가 해결 불가) |")])
        self.assertEqual(self.lint(edits), (0, base_lines()))

    def test_repeat_out_of_place(self):
        edits = dict([replace(MODEL, *TIMEOUT_MODEL),
                      replace(MD, "| 권한 거부 |", TIMEOUT_ROW + "\n| 권한 거부 |")])
        code, got = self.lint(edits)
        self.assertEqual(pick(got, "SS-17"), Counter({("SS-17", ERR, MD, "상태 표에 기본 세트 8행이 순서대로 없다"
                                                       "(그 아래는 `기타` 행만 올 수 있다)"): 1}))


HELP_MODEL = [("states:\n", "  - id: help-link\n    type: button\n    description: 도움말 링크\nstates:\n")]
HELP_DOC = [("| retry-button |", "| help-link | 도움말 링크 |\n| retry-button |")]
LOGO_MODEL = [("앱 로고 애니메이션. 화면 중앙", "앱 로고 애니메이션. 화면 가운데")]
H13 = ("SS-13", "SS-14", "SS-15")


def neutral(v, w):
    return f"{v}와 {w}의 개정 이력이 어긋난다. 이번에 추가한 쪽을 최신 버전을 부모로 다시 만든다"


class DivergedTest(Base):
    """2. 같은 부모에서 갈라진 두 버전: 이번 범위에서 추가한 쪽이 위반이다(§5). git으로 정할 수 없으면 양쪽에 낸다."""

    def two_step(self, before, after):
        """before를 기준 커밋으로 만들고 after 파일을 그 뒤 커밋에 더한다. lint를 기준 커밋에 대해 돌린다."""
        root, _ = lintcase.make_repo(self.dir, before)
        base = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                              capture_output=True, text=True).stdout.strip()
        for rel, text in after.items():
            (root / rel).write_text(text, encoding="utf-8")
        lintcase._git(root, "add", "-A")
        lintcase._git(root, "commit", "-q", "-m", "after")
        return run_lines(root, base)

    def test_smaller_added_in_range(self):
        # v0.0.1·v0.1.0은 기준에 이미 있고, 이번에 v0.0.1을 부모로 v0.0.2를 만들었다
        minor = bump("v0.1.0", row("v0.1.0", "~logo"), model_sub=LOGO_MODEL)
        patch = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        after = {k: v for k, v in patch.items() if "v0.0.2" in k}
        code, got = self.two_step(minor, after)
        self.assertEqual(pick(got, *H13), Counter({
            ("SS-13", ERR, md_of("v0.0.2"),
             "v0.0.2는 더 큰 버전 v0.1.0의 개정 이력에 없다. 최신 버전을 부모로 다시 만든다"): 1}))
        self.assertEqual(code, 1)

    def test_larger_added_in_range(self):
        # v0.0.1·v0.0.2는 기준에 있고, 이번에 v0.0.2를 복사해 v0.1.0을 만들면서 v0.0.2 행을 지웠다
        patch = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        minor = bump("v0.1.0", row("v0.1.0", "+help-link"), model_sub=HELP_MODEL, doc_sub=HELP_DOC, base=patch)
        n = md_of("v0.1.0")
        minor[n] = "\n".join(l for l in minor[n].split("\n") if not l.startswith("| v0.0.2 |"))
        after = {k: v for k, v in minor.items() if "v0.1.0" in k}
        code, got = self.two_step(patch, after)
        self.assertEqual(pick(got, *H13), Counter({
            ("SS-13", ERR, n, "개정 이력 행의 버전이 v0.0.1, v0.0.2, v0.1.0가 아니다(현재 v0.0.1, v0.1.0)"): 1}))
        self.assertEqual(code, 1)

    def test_both_added_in_range(self):
        minor = bump("v0.1.0", row("v0.1.0", "~logo"), model_sub=LOGO_MODEL)
        patch = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        msg = neutral("v0.0.2", "v0.1.0")
        want = Counter({("SS-13", ERR, md_of("v0.0.2"), msg): 1, ("SS-13", ERR, md_of("v0.1.0"), msg): 1})
        code, got = self.lint({**minor, **patch})
        self.assertEqual((code, pick(got, *H13)), (1, want))
        # git 정보가 없을 때도 같다
        self.dir = self.dir / "nogit"
        self.dir.mkdir()
        code, got = self.lint({**minor, **patch}, git=False)
        self.assertEqual((code, pick(got, *H13)), (1, want))

    def test_linear_history_clean(self):
        patch = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        minor = bump("v0.1.0", row("v0.1.0", "+help-link"), model_sub=HELP_MODEL, doc_sub=HELP_DOC, base=patch)
        after = {k: v for k, v in minor.items() if "v0.1.0" in k}
        code, got = self.two_step(patch, after)
        self.assertEqual(pick(got, *H13), Counter())


class NfcValueTest(Base):
    """3. YAML 값과 프론트매터의 한글은 NFC로 쓴다(§0)."""

    def test_model(self):
        code, got = self.lint(dict([replace(MODEL, "  name: 스플래시", "  name: " + nfd("스플래시"))]))
        self.assertEqual(pick(got, "SS-09"), Counter({("SS-09", ERR, MODEL, "NFC가 아닌 값이 있다: screen.name"): 1}))

    def test_frontmatter(self):
        code, got = self.lint(dict([replace(MD, "screen_name: 스플래시", "screen_name: " + nfd("스플래시"))]))
        self.assertEqual(pick(got, "SS-11"), Counter({("SS-11", ERR, MD, "NFC가 아닌 값이 있다: screen_name"): 1}))

    def test_registry(self):
        code, got = self.lint(dict([replace(REG, "A-001: {name: 스플래시", "A-001: {name: " + nfd("스플래시"))]))
        self.assertEqual(pick(got, "SS-08"), Counter({("SS-08", ERR, REG, "NFC가 아닌 값이 있다: A-001.name"): 1}))

    def test_config(self):
        code, got = self.lint(dict([replace(CFG, "impl_paths: []", "impl_paths: [" + nfd("문서") + "]")]))
        self.assertEqual(pick(got, "SS-00"),
                         Counter({("SS-00", ERR, CFG, "NFC가 아닌 값이 있다: wiki.impl_paths[1]"): 1}))


REC = ("entry:\n  - when: 앱 아이콘으로 실행", "entry: &a\n  - *a\n  - when: 앱 아이콘으로 실행")


class PerFileGuardTest(Base):
    """4. 파일 하나의 내부 오류가 다른 파일 검사를 막지 않는다."""

    def test_recursive_doc_compared(self):
        """자기 자신을 품은 entry도 프론트매터와 모델을 끝까지 비교한다(#25 전에는 RecursionError로 LINT-ERR였다)."""
        edits = dict([replace(MD, *REC), replace(MODEL, *REC)])
        other = second_screen("\n## 기타\n\n내용\n")
        edits.update(other)
        code, got = self.lint(edits)
        self.assertFalse(pick(got, "LINT-ERR"), got)
        self.assertFalse([k for k in pick(got, "SS-11") if k[2] == MD], got)
        other_md = next(k for k in other if k.endswith(".md"))
        self.assertEqual(pick(got, "SS-12"),
                         Counter({("SS-12", ERR, other_md, "양식에 없는 `##` 섹션: 기타"): 1}))
        self.assertFalse(pick(got, "SS-ERR"))


class SchemaDigitsTest(Base):
    """5. 아주 긴 숫자의 schema_version은 형식 오류다."""

    def test_long_digits(self):
        value = "1." + "9" * 5000
        code, got = self.lint(dict([replace(MODEL, 'schema_version: "0.1"', f'schema_version: "{value}"')]))
        self.assertEqual(pick(got, "SS-09", "LINT-ERR"), Counter({
            ("SS-09", ERR, MODEL, f"schema_version {value!r}의 형식이 `<숫자>.<숫자>`가 아니다"): 1}))


class EscapeTest(Base):
    """6. 출력 한 줄은 언제나 탭으로 나뉜 4칸이다."""

    def test_format_issue_escapes(self):
        line = format_issue(Issue("SS-01", compat.ERROR, "a\tb\\c", "x\ny\rz\x01"))
        self.assertEqual(line, "SS-01\t오류\ta\\tb\\\\c\tx\\ny\\rz\\x01")

    def test_tab_in_folder(self):
        code, got = self.lint({"raw/sample/bad\tdir/x.md": "x"})
        self.assertEqual(pick(got, "SS-01"), Counter({
            ("SS-01", ERR, "raw/sample/bad\\tdir/", "앱 폴더 아래 폴더 이름이 `<화면ID>_<화면이름>`이 아니다"): 1}))


class DuplicateKeyTest(Base):
    """7. YAML 중복 키."""

    def test_strict_loader(self):
        with self.assertRaises(yamlio.DuplicateKeyError) as cm:
            yamlio.load_text_strict("a: 1\nb: 2\na: 3\n")
        self.assertIn("'a'", str(cm.exception).splitlines()[0])
        self.assertIn("3행", str(cm.exception).splitlines()[0])
        self.assertEqual(yamlio.load_text_strict("x: &m {a: 1}\ny:\n  <<: *m\n  a: 2\n"),
                         {"x": {"a": 1}, "y": {"a": 2}})

    def test_registry_flow_duplicate(self):
        text = "{A-001: {name: 스플래시, app: sample}, A-001: {name: 스플래시, app: sample}, " \
               "A-002: {name: 로그인, app: sample}, H-001: {name: 홈, app: sample}}\n"
        code, got = self.lint({REG: text})
        self.assertEqual(pick(got, "SS-08"), Counter({
            ("SS-08", ERR, REG, "DuplicateKeyError: 중복 키 'A-001'(1행)"): 1}))

    def test_registry_quoted_multiline_ok(self):
        text = read(REG).replace("A-001: {name: 스플래시, app: sample}\n",
                                 "A-001:\n  name: 스플래시\n  app: sample\n  note: \"첫 줄\nA-001: 둘째\"\n")
        self.assertEqual(self.lint({REG: text}), (0, base_lines()))

    def test_model_duplicate(self):
        code, got = self.lint(dict([replace(MODEL, "version: v0.0.1\n", "version: v0.0.1\nversion: v0.0.1\n")]))
        self.assertEqual(pick(got, "SS-09"), Counter({
            ("SS-09", ERR, MODEL, "화면 모델을 읽을 수 없다: DuplicateKeyError: 중복 키 'version'(8행)"): 1}))

    def test_frontmatter_duplicate(self):
        code, got = self.lint(dict([replace(MD, "version: v0.0.1\n", "version: v0.0.1\nversion: v0.0.1\n")]))
        self.assertEqual(pick(got, "SS-11"), Counter({
            ("SS-11", ERR, MD, "프론트매터를 읽을 수 없다: DuplicateKeyError: 중복 키 'version'(4행)"): 1}))

    def test_config_duplicate(self):
        code, got = self.lint(dict([replace(CFG, "config_version: 1\n", "config_version: 1\nconfig_version: 1\n")]))
        self.assertEqual(pick(got, "SS-00"), Counter({
            ("SS-00", ERR, CFG, "설정 파일을 읽을 수 없다: DuplicateKeyError: 중복 키 'config_version'(2행)"): 1}))


class SpecdocParseTest(Base):
    """8. 기획 문서 해석(CommonMark에 가깝게)."""

    def test_unicode_line_breaks_in_cells(self):
        edits = {MD: read(MD).replace("| 첫 승인본 |", "| 첫\x85승인본 |")
                 .replace("앱 로고 애니메이션. 화면 중앙", "앱 로고 애니메이션. 화면 중앙")}
        self.assertEqual(self.lint(edits), (0, base_lines()))

    def test_closing_hashes(self):
        self.assertEqual(self.lint(dict([replace(MD, "## 개발자 메모\n", "## 개발자 메모 ##\n")])), (0, base_lines()))

    def test_heading_indent_and_tab(self):
        edits = {MD: read(MD).replace("## 개발자 메모\n", "  ##\t개발자 메모\n")}
        self.assertEqual(self.lint(edits), (0, base_lines()))

    def test_fenced_table_skipped(self):
        fence = "## 상태\n\n````\n| a | b |\n```\n| c | d |\n````\n\n"
        edits = dict([replace(MD, "## 상태\n\n", fence)])
        self.assertEqual(self.lint(edits), (0, base_lines()))

    def test_nfd_body(self):
        text = read(MD)
        end = text.index("\n---\n", 4) + 5
        edits = {MD: text[:end] + nfd(text[end:])}
        self.assertEqual(self.lint(edits), (0, base_lines()))

    def test_crlf(self):
        self.assertEqual(self.lint({MD: read(MD).replace("\n", "\r\n")}), (0, base_lines()))


class NonCanonicalVersionTest(Base):
    """9. 버전 문자열이 정규형이 아닌 파일은 정규형 파일을 가리지 않는다."""

    def test_no_shadow(self):
        bad = D + "A-001-스플래시-기획-v00.0.1.md"
        edits = {bad: read(MD), MD: read(MD) + "\n## 기타\n\n내용\n"}
        code, got = self.lint(edits)
        self.assertEqual(pick(got, "SS-12"), Counter({("SS-12", ERR, MD, "양식에 없는 `##` 섹션: 기타"): 1}))
        self.assertEqual(pick(got, "SS-05"),
                         Counter({("SS-05", ERR, bad, "버전 v00.0.1이 vX.Y.Z 형식(앞자리 0 없음)이 아니다"): 1}))


class OtherAppTest(Base):
    """10. 화면 폴더 모양(엄격)의 하위 폴더가 있어야 설정에 없는 앱으로 본다."""

    def test_meeting_folder(self):
        # raw/ 안 .md라 위키가 있으면 WK-06이 sources 페이지를 요구한다. 여기서는 SS-00만 본다
        self.assertEqual(self.lint({"raw/meetings/Q-3_회의/x.md": "x"}, wiki=False), (0, base_lines()))

    def test_real_app_folder(self):
        code, got = self.lint({"raw/other/B-001_시작/x.md": "x"})
        self.assertEqual(pick(got, "SS-00"),
                         Counter({("SS-00", ERR, "raw/other/", "raw/에 쓰인 앱 other이 설정 apps에 없다"): 1}))


def _empty_section(text, title, nxt):
    return re.sub(rf"## {title}\n.*?(?=## {nxt}\n)", f"## {title}\n\n", text, flags=re.DOTALL)


class DoubleReportTest(Base):
    """11. 빈 섹션·중복 섹션은 SS-12만 보고한다."""

    def test_empty_sections(self):
        text = read(MD)
        text = _empty_section(text, "개정 이력", "확정 스펙")
        text = _empty_section(text, "상태", "화면 구성 요소")
        text = _empty_section(text, "화면 구성 요소", "이동과 중단")
        code, got = self.lint({MD: text})
        self.assertEqual(pick(got, "SS-12", "SS-13", "SS-17", "SS-18"), Counter({
            ("SS-12", ERR, MD, "개정 이력 섹션이 비어 있다"): 1,
            ("SS-12", ERR, MD, "상태 섹션이 비어 있다"): 1,
            ("SS-12", ERR, MD, "화면 구성 요소 섹션이 비어 있다"): 1}))

    def test_duplicate_section(self):
        edits = dict([replace(MD, "## 상태\n", "## 상태\n\n메모\n\n## 상태\n")])
        code, got = self.lint(edits)
        self.assertEqual(pick(got, "SS-12", "SS-17"),
                         Counter({("SS-12", ERR, MD, "중복된 섹션: 상태"): 1}))


class EarlierRowsTest(Base):
    """12. 개정 이력의 앞 행도 바뀐 ID 형식과 `최초` 위치를 지킨다."""

    def test_first_row_plus_parent_unreadable(self):
        edits = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=[("`최초`", "`+x`")] + NOTE)
        edits[MD] = b"\xff"
        code, got = self.lint(edits)
        self.assertEqual(pick(got, "SS-13"), Counter({
            ("SS-13", ERR, md_of("v0.0.2"), "첫 행 v0.0.1의 바뀐 ID는 `최초`여야 한다"): 1}))

    def test_middle_row_format(self):
        p1 = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE)
        p2 = bump("v0.0.3", row("v0.0.3", "없음"), base=p1, doc_sub=[("`없음` |\n| v0.0.3", "없음 |\n| v0.0.3")])
        code, got = self.lint(p2)
        self.assertEqual(pick(got, "SS-13"), Counter({
            ("SS-13", ERR, md_of("v0.0.3"),
             "v0.0.2 행의 바뀐 ID '없음'가 형식에 맞지 않는다(백틱 안 `최초`·`없음`·`+~-ID` 목록)"): 1,
            ("SS-13", ERR, md_of("v0.0.3"), "개정 이력의 앞 행이 부모 v0.0.2 문서의 행과 다르다"): 1}))


def alias_chain(depth, indent="    "):
    """0.1 요소에 둘 `meta` 키. 별칭으로 단계마다 두 배로 겹쳐, 펼치면 노드가 2^depth개다."""
    lines = [f"{indent}meta:", f"{indent}  a0: &a0 {{x: 1}}"]
    lines += [f"{indent}  a{i}: &a{i} [*a{i-1}, *a{i-1}]" for i in range(1, depth + 1)]
    return "\n".join(lines) + "\n"


class DeepAliasCompareTest(Base):
    """14. 따로 읽은 두 버전의 모델이 모두 별칭으로 깊게 겹쳐 있어도 SS-14·SS-15 비교가 곧 끝난다(#25)."""

    def test_patch_bump_with_deep_aliases(self):
        logo = "    description: 앱 로고 애니메이션. 화면 중앙\n"
        base = dict([(MD, read(MD)), replace(MODEL, logo, logo + alias_chain(40))])
        patch = bump("v0.0.2", row("v0.0.2", "없음"), doc_sub=NOTE, base=base)
        start = time.monotonic()
        code, got = self.lint(patch)
        self.assertLess(time.monotonic() - start, 10.0)
        self.assertEqual(pick(got, *H13), Counter())


class FindRootEnvTest(Base):
    """13. --root 없이 훅 환경(GIT_DIR)에서 실행해도 저장소 최상위를 찾는다."""

    def test_git_dir_from_subfolder(self):
        root, sha = lintcase.make_repo(self.dir)
        env = dict(lintcase._ENV, GIT_DIR=str(root / ".git"))
        code, got = run_lines(None, sha, cwd=root / "raw", env=env)
        self.assertEqual((code, got), (0, base_lines()))


if __name__ == "__main__":
    unittest.main()
