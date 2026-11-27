"""WK-03, 04, 05, 07 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k wk_links"""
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
from lintcase import BASE_OUT, EXAMPLE, replace, with_settings  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402

SRC = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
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


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def append(rel, *lines, base=None):
    text = read(rel) if base is None else base[rel]
    return rel, text + "".join(line + "\n" for line in lines)


def hit(rule, level, path, n=1):
    return Counter({(rule, level, path): n})


class Base(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.n = 0

    def repo(self, edits):
        self.n += 1
        d = self.dir / str(self.n)
        d.mkdir()
        return lintcase.make_repo(d, edits)

    def lint(self, edits=None, *, notes=False):
        root, sha = self.repo(edits)
        return lintcase.lint(root, sha, rules=None, notes=notes)

    def issues(self, edits=None, notes=False):
        root, sha = self.repo(edits)
        return lintpkg.run(root, sha, notes=notes)


class BrokenLinkTest(Base):
    def test_content(self):
        self.assertEqual(self.lint(dict([append(CON, "[[없는-페이지]]")])), (1, BASE_OUT + hit("WK-03", ERR, CON)))

    def test_index(self):
        self.assertEqual(self.lint(dict([append(IDX, "- [[없는]]")])), (1, BASE_OUT + hit("WK-03", ERR, IDX)))

    def test_other(self):
        self.assertEqual(self.lint(dict([append(LOCAL, "[[없는]]")])), (0, BASE_OUT + hit("WK-03", WARN, LOCAL)))

    def test_log_and_report_not_checked(self):
        edits = dict([append(LOG, "[[없는]]")])
        edits[REPORT] = FM + "[[없는]]\n"
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_generated_page_not_target(self):
        self.assertEqual(self.lint(dict([append(CON, "[[conventions]]")])), (1, BASE_OUT + hit("WK-03", ERR, CON)))

    def test_private_page_link(self):
        edits = dict([append(CON, "[[비밀]]"), append(".gitignore", "wiki/personal-private/")])
        edits["wiki/personal-private/비밀.md"] = FM + "# 비밀\n"
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-03", ERR, CON)))

    def test_message_has_line_and_target(self):
        rel, text = append(CON, "[[없는-페이지]]")
        line = len(text.split("\n")) - 1
        msgs = [i.message for i in self.issues({rel: text}) if i.rule == "WK-03"]
        self.assertEqual(len(msgs), 1)
        self.assertIn(f"{line}행", msgs[0])
        self.assertIn("없는-페이지", msgs[0])

    def test_one_line_per_link(self):
        # 같은 줄의 같은 대상은 똑같은 줄이 되므로 한 번만 낸다(lint.run이 같은 줄을 합친다)
        self.assertEqual(self.lint(dict([append(CON, "[[없는]] [[없는]]", "[[없는]]")])),
                         (1, BASE_OUT + hit("WK-03", ERR, CON, 2)))

    def test_not_links(self):
        edits = dict([append(CON, "<!-- [[x]] -->", "```", "[[x]]", "```", "`[[x]]`",
                             "[[A-001-스플래시-기획-v0.0.1\\|v1]]", "[[A-001-스플래시-기획-v0.0.1|v1]]",
                             "[[A-001-스플래시-기획-v0.0.1#핵심]]", "![[logo.png]]")])
        edits["raw/assets/logo.png"] = b"\x89PNG"
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_nfd_page(self):
        nfd = unicodedata.normalize("NFD", CON)
        self.assertNotEqual(nfd, CON)
        edits = {CON: None, nfd: read(CON)}
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_untracked_private(self):
        edits = dict([append(".gitignore", "wiki/personal-private/")])
        edits["wiki/personal-private/a.md"] = FM + "# a\n"
        self.assertEqual(self.lint(edits), (0, BASE_OUT))


class ImplLinkTest(Base):
    def test_leading_slash_or_dot(self):
        # `[[/app/docs/x]]`, `[[./app/docs/x]]`도 구현 문서 링크다(앞 `/`·`./`를 떼고 접두사를 본다)
        for target in ("/app/docs/x", "./app/docs/x"):
            with self.subTest(target=target):
                edits = with_settings(dict([append(CON, f"[[{target}]]")]), impl_paths=IMPL)
                edits["app/docs/x.md"] = "# x\n"
                self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-04", ERR, CON)))

    def test_missing(self):
        edits = with_settings(dict([append(CON, "[[app/docs/x]]")]), impl_paths=IMPL)
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-03", ERR, CON) + hit("WK-04", ERR, CON)))

    def test_present(self):
        edits = with_settings(dict([append(CON, "[[app/docs/x]]")]), impl_paths=IMPL)
        edits["app/docs/x.md"] = "# x\n"
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-04", ERR, CON)))

    def test_markdown(self):
        edits = with_settings(dict([append(CON, "[a](../../app/docs/y.md)")]), impl_paths=IMPL)
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-04", ERR, CON)))

    def test_markdown_outside_repo_ignored(self):
        edits = with_settings(dict([append(CON, "[a](../../../app/docs/y.md)", "[b](https://x/app/docs/y.md)")]),
                              impl_paths=IMPL)
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_index_allowed(self):
        edits = with_settings(dict([append(IDX, "- [[app/docs/x]]")]), impl_paths=IMPL)
        edits["app/docs/x.md"] = "# x\n"
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_other_note(self):
        edits = with_settings(dict([append(LOCAL, "[[app/docs/x]]")]), impl_paths=IMPL)
        edits["app/docs/x.md"] = "# x\n"
        self.assertEqual(self.lint(edits, notes=True), (0, BASE_OUT + lintcase.DS_EXAMPLE + hit("WK-04", NOTE, LOCAL)))
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_boundary(self):
        # app/docs2/는 app/docs/ 아래가 아니다: WK-04가 없다. 위키 링크는 구현 링크가 아니라 stem 해석을 받으므로
        # x라는 위키 페이지·raw 파일이 없어 WK-03은 난다(설계 5.3 "링크 해석")
        edits = with_settings(dict([append(CON, "[[app/docs2/x]]")]), impl_paths=IMPL)
        edits["app/docs2/x.md"] = "# x\n"
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-03", ERR, CON)))

    def test_boundary_markdown(self):
        edits = with_settings(dict([append(CON, "[a](../../app/docs2/x.md)")]), impl_paths=IMPL)
        edits["app/docs2/x.md"] = "# x\n"
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_invalid_settings_skip(self):
        # WK-14이면 WK-04는 돌지 않는다. impl 해석도 없으니 stem 해석으로 x를 찾지 못해 WK-03만 남는다
        edits = dict([append(CON, "[[app/docs/x]]")])
        edits[lintcase.CFG] = read(lintcase.CFG).replace("impl_paths: []", "impl_paths: app/docs/")
        self.assertEqual(self.lint(edits),
                         (1, BASE_OUT + hit("WK-03", ERR, CON) + hit("WK-14", ERR, lintcase.CFG)))


class OrphanTest(Base):
    def test_orphan(self):
        self.assertEqual(self.lint({ORPHAN: ORPHAN_TEXT}), (1, BASE_OUT + hit("WK-05", ERR, ORPHAN)))

    def test_log_only(self):
        edits = dict([append(LOG, "[[고아]]")])
        edits[ORPHAN] = ORPHAN_TEXT
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-05", ERR, ORPHAN)))

    def test_self_and_report_not_counted(self):
        edits = {ORPHAN: ORPHAN_TEXT + "[[고아]]\n", REPORT: FM + "[[고아]]\n"}
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-05", ERR, ORPHAN)))

    def test_weak(self):
        edits = dict([append(LOG, "[[고아]]"), append(IDX, "- [[고아]]", "- [[고아]]")])
        edits[ORPHAN] = ORPHAN_TEXT
        self.assertEqual(self.lint(edits, notes=True), (0, BASE_OUT + lintcase.DS_EXAMPLE + hit("WK-05", NOTE, ORPHAN)))
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_two_pages(self):
        edits = dict([append(IDX, "- [[고아]]"), append(LOCAL, "[[고아]]")])
        edits[ORPHAN] = ORPHAN_TEXT
        self.assertEqual(self.lint(edits, notes=True), ((0, BASE_OUT + lintcase.DS_EXAMPLE)))

    def test_synthesis(self):
        self.assertEqual(self.lint({ANALYSIS: FM + "# 분석\n"}), (1, BASE_OUT + hit("WK-05", ERR, ANALYSIS)))


class SourceTraceTest(Base):
    def test_missing_source(self):
        rel, text = replace(CON, "sources: [A-001-스플래시-기획-v0.0.1.md, ", "sources: [")
        links = text.split("---\n", 2)[2].count("[[A-001-스플래시-기획-v0.0.1]]")
        self.assertGreater(links, 0)
        self.assertEqual(self.lint({rel: text}), (1, BASE_OUT + hit("WK-07", ERR, CON, links)))
        msgs = [i.message for i in self.issues({rel: text}) if i.rule == "WK-07"]
        self.assertTrue(all("A-001-스플래시-기획-v0.0.1.md" in m and "행" in m for m in msgs))


if __name__ == "__main__":
    unittest.main()
