"""WK-03, 04, 05, 07 테스트."""
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, EXAMPLE, replace, tally, with_settings  # noqa: E402

CON = "wiki/concepts/A-001-스플래시.md"
IDX = "wiki/index.md"
LOCAL = "wiki/conventions.local.md"
LOG = "wiki/log.md"
REPORT = "wiki/synthesis/lint-2026-11-25.md"
ORPHAN = "wiki/concepts/고아.md"
ANALYSIS = "wiki/synthesis/분석.md"
ERR, WARN, NOTE = "오류", "경고", "참고"
FM = "---\ntags: [synthesis]\nupdated: 2026-11-25\n---\n\n"
ORPHAN_TEXT = "---\ntags: [concept]\nsources: []\nupdated: 2026-11-25\n---\n\n# 고아\n"
IMPL = ["app/docs/"]
# git 없이 lint하면 raw/ 변경 검사를 건너뛴다는 경고가 하나 붙는다. WK 규칙은 대부분 git과 상관없고 git 없는 쪽이 몇 배 빠르다
BASE = BASE_OUT + Counter({("SS-16", WARN, "raw/"): 1})


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def append(rel, *lines):
    return rel, read(rel) + "".join(line + "\n" for line in lines)


def hit(rule, level, path, n=1):
    return Counter({(rule, level, path): n})


def by_line(lines, rel, first):
    """rel의 (규칙, 덧붙인 줄 순번) 목록. 순번은 append한 첫 줄이 0이다."""
    return sorted((rule, int(msg.split("행", 1)[0]) - first) for rule, _, path, msg in lines if path == rel)


class Base(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def lines(self, edits, *, notes=False, git=False):
        """(종료 코드, 출력 줄). 한 테스트에서 한 번만 부른다."""
        root, sha = lintcase.make_repo(self.dir, edits, git=git)
        return lintcase.lint_lines(root, sha if git else None, notes=notes)

    def lint(self, edits, **kw):
        code, lines = self.lines(edits, **kw)
        return code, tally(lines, None)


class BrokenLinkTest(Base):
    def test_broken(self):
        # 콘텐츠와 index.md는 오류, 그 밖의 페이지는 경고, log.md와 보고서는 검사하지 않는다. 생성 페이지는 대상이 아니다.
        # 같은 줄의 같은 대상은 똑같은 줄이 되므로 한 번만 낸다(lint.run이 같은 줄을 합친다)
        added = ["[[없는-페이지]]", "[[conventions]]", "[[없는]] [[없는]]", "[[없는]]"]
        edits = dict([append(CON, *added), append(IDX, "- [[없는]]"), append(LOCAL, "[[없는]]"), append(LOG, "[[없는]]")])
        edits[REPORT] = FM + "[[없는]]\n"
        code, lines = self.lines(edits)
        self.assertEqual((code, tally(lines, None)),
                         (1, BASE + hit("WK-03", ERR, CON, 4) + hit("WK-03", ERR, IDX) + hit("WK-03", WARN, LOCAL)))
        first = len(read(CON).split("\n"))
        self.assertEqual(by_line(lines, CON, first), [("WK-03", n) for n in range(4)])
        self.assertIn("없는-페이지", next(m for _, _, path, m in lines if path == CON and m.startswith(f"{first}행")))

    def test_private_page_link(self):
        # git이 무시하는 비공개 페이지는 검사 대상도 링크 대상도 아니다
        edits = dict([append(CON, "[[비밀]]"), append(".gitignore", "wiki/personal-private/")])
        edits["wiki/personal-private/비밀.md"] = FM + "# 비밀\n"
        self.assertEqual(self.lint(edits, git=True), (1, BASE_OUT + hit("WK-03", ERR, CON)))

    def test_not_links(self):
        edits = dict([append(CON, "<!-- [[x]] -->", "```", "[[x]]", "```", "`[[x]]`",
                             "[[A-001-스플래시-기획-v0.0.1\\|v1]]", "[[A-001-스플래시-기획-v0.0.1|v1]]",
                             "[[A-001-스플래시-기획-v0.0.1#핵심]]", "![[logo.png]]")])
        edits["raw/assets/logo.png"] = b"\x89PNG"
        self.assertEqual(self.lint(edits), (0, BASE))

    def test_nfd_page(self):
        nfd = unicodedata.normalize("NFD", CON)
        self.assertNotEqual(nfd, CON)
        edits = {CON: None, nfd: read(CON)}
        self.assertEqual(self.lint(edits, git=True), (0, BASE_OUT))


class ImplLinkTest(Base):
    def test_direction(self):
        # (줄, 나와야 할 규칙). 앞 `/`·`./`를 떼고 접두사를 본다. app/docs2/는 app/docs/ 아래가 아니어서 위키 링크는
        # stem 해석을 받고(x라는 페이지가 없어 WK-03), 마크다운 링크는 아무것도 내지 않는다(설계 5.3 "링크 해석")
        cases = [("[[app/docs/x]]", ["WK-04"]), ("[[/app/docs/x]]", ["WK-04"]), ("[[./app/docs/x]]", ["WK-04"]),
                 ("[[app/docs/none]]", ["WK-03", "WK-04"]), ("[a](../../app/docs/y.md)", ["WK-04"]),
                 ("[a](../../../app/docs/y.md)", []), ("[b](https://x/app/docs/y.md)", []),
                 ("[[app/docs2/x]]", ["WK-03"]), ("[a](../../app/docs2/x.md)", [])]
        edits = with_settings(dict([append(CON, *[line for line, _ in cases]), append(IDX, "- [[app/docs/x]]")]),
                              impl_paths=IMPL)
        edits.update({"app/docs/x.md": "# x\n", "app/docs2/x.md": "# x\n"})
        code, lines = self.lines(edits)
        # index.md의 구현 문서 링크는 허용이다
        self.assertEqual((code, tally(lines, None)), (1, BASE + hit("WK-03", ERR, CON, 2) + hit("WK-04", ERR, CON, 5)))
        self.assertEqual(by_line(lines, CON, len(read(CON).split("\n"))),
                         sorted((rule, n) for n, (_, rules) in enumerate(cases) for rule in rules))

    def test_invalid_settings_skip(self):
        # WK-14이면 WK-04는 돌지 않는다. impl 해석도 없으니 stem 해석으로 x를 찾지 못해 WK-03만 남는다
        edits = dict([append(CON, "[[app/docs/x]]")])
        edits[lintcase.CFG] = read(lintcase.CFG).replace("impl_paths: []", "impl_paths: app/docs/")
        self.assertEqual(self.lint(edits), (1, BASE + hit("WK-03", ERR, CON) + hit("WK-14", ERR, lintcase.CFG)))


class OrphanTest(Base):
    def test_orphan(self):
        # log.md, 자기 자신, 보고서의 링크는 인바운드로 세지 않는다
        in_log, by_self = "wiki/concepts/로그만.md", "wiki/concepts/자기만.md"
        edits = dict([append(LOG, "[[로그만]]")])
        edits.update({ORPHAN: ORPHAN_TEXT, in_log: ORPHAN_TEXT, by_self: ORPHAN_TEXT + "[[자기만]]\n",
                      REPORT: FM + "[[자기만]]\n", ANALYSIS: FM + "# 분석\n"})
        want = BASE + sum((hit("WK-05", ERR, rel) for rel in (ORPHAN, in_log, by_self, ANALYSIS)), Counter())
        self.assertEqual(self.lint(edits), (1, want))

    def test_notes(self):
        # 약연결(WK-05)과 콘텐츠가 아닌 페이지의 구현 문서 링크(WK-04)는 참고다. 두 페이지가 링크하면 약연결이 아니다.
        # index.md의 구현 문서 링크는 참고 줄도 없다
        two = "wiki/concepts/둘.md"
        edits = with_settings(dict([append(LOG, "[[고아]]"), append(IDX, "- [[고아]]", "- [[고아]]", "- [[둘]]", "- [[app/docs/x]]"),
                                    append(LOCAL, "[[둘]]", "[[app/docs/x]]")]), impl_paths=IMPL)
        edits.update({ORPHAN: ORPHAN_TEXT, two: ORPHAN_TEXT, "app/docs/x.md": "# x\n"})
        self.assertEqual(self.lint(edits, notes=True), (0, BASE + lintcase.DS_EXAMPLE + hit("WK-05", NOTE, ORPHAN)
                                                        + hit("WK-04", NOTE, LOCAL)))
        self.assertEqual(lintcase.lint(self.dir, None, rules=None), (0, BASE))


class SourceTraceTest(Base):
    def test_missing_source(self):
        rel, text = replace(CON, "sources: [A-001-스플래시-기획-v0.0.1.md, ", "sources: [")
        links = text.split("---\n", 2)[2].count("[[A-001-스플래시-기획-v0.0.1]]")
        self.assertGreater(links, 0)
        code, lines = self.lines({rel: text})
        self.assertEqual((code, tally(lines, None)), (1, BASE + hit("WK-07", ERR, CON, links)))
        msgs = [m for rule, _, _, m in lines if rule == "WK-07"]
        self.assertTrue(all("A-001-스플래시-기획-v0.0.1.md" in m and "행" in m for m in msgs))


if __name__ == "__main__":
    unittest.main()
