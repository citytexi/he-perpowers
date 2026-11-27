"""WK-00, 01, 02, 11, 12, 14와 lint/wiki.py 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k wk_pages"""
import datetime
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, CFG, EXAMPLE, MAN, only, replace  # noqa: E402
from screen_spec import lint as lintpkg  # noqa: E402
from screen_spec import yamlio  # noqa: E402
from screen_spec.lint import build_context, wiki  # noqa: E402

SRC = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
CON = "wiki/concepts/A-001-스플래시.md"
OVERVIEW = "wiki/overview.md"
ERR, WARN = "오류", "경고"


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def append(rel, *lines):
    return rel, read(rel) + "".join(line + "\n" for line in lines)


def hit(rule, level, path, n=1):
    return Counter({(rule, level, path): n})


class Base(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.n = 0

    def repo(self, edits=None, **kw):
        # 부를 때마다 새 폴더를 쓴다. 한 테스트에서 두 번 부르면 앞 저장소에 덮어쓰지 않는다
        self.n += 1
        d = self.dir / str(self.n)
        d.mkdir()
        return lintcase.make_repo(d, edits, **kw)

    def lint(self, edits=None, *, wiki_=True, notes=False):
        root, sha = self.repo(edits, wiki=wiki_)
        return lintcase.lint(root, sha, rules=None, notes=notes)

    def issues(self, edits=None):
        """같은 edits로 새 저장소를 만들어 lint.run을 직접 부른다(메시지까지 본다)."""
        with tempfile.TemporaryDirectory() as tmp:
            root, sha = lintcase.make_repo(tmp, edits)
            return lintpkg.run(root, sha)


class FrontmatterNfcTest(Base):
    def test_non_nfc_value(self):
        import unicodedata
        nfd = unicodedata.normalize("NFD", "개념")
        text = read(CON).replace("tags: [", f"tags: [{nfd}, ", 1)
        self.assertNotEqual(text, read(CON))
        code, out = self.lint({CON: text})
        self.assertEqual(only(out, "WK-02"), hit("WK-02", ERR, CON))


class SpecialFileTest(Base):
    def test_symlinked_page_not_followed(self):
        # 저장소 밖 파일을 가리키는 링크 페이지는 읽지 않는다. 링크 대상의 내용으로 판정하지 않는다
        import os
        with tempfile.TemporaryDirectory() as out:
            secret = Path(out) / "secret.md"
            secret.write_text("---\ntags: [x]\nupdated: 2026-11-25\n---\n\nkim@example.com\n", encoding="utf-8")
            root, sha = self.repo()
            link = root / "wiki/synthesis/link.md"
            os.symlink(secret, link)
            lintcase._git(root, "add", "-A")
            lintcase._git(root, "commit", "-q", "-m", "link")
            got = [i for i in lintpkg.run(root, sha) if i.path == "wiki/synthesis/link.md"]
        self.assertTrue(got)
        self.assertFalse(any("민감 정보로 보이는 값" in i.message for i in got), got)
        self.assertTrue(any("심볼릭 링크" in i.message for i in got), got)

    def test_symlinked_raw_doc_ss_unchanged(self):
        # SS 규칙은 develop(ed440fb)과 같이 raw/ 링크를 따라가 읽는다. 위키 쪽 링크 검사가 SS 결과를 바꾸지 않는다
        import os
        import shutil
        with tempfile.TemporaryDirectory() as out:
            root, sha = self.repo()
            md = root / lintcase.MODEL_DIR / "A-001-스플래시-기획-v0.0.1.md"
            copy = Path(out) / "doc.md"
            shutil.copy(md, copy)
            md.unlink()
            os.symlink(copy, md)
            lintcase._git(root, "add", "-A")
            lintcase._git(root, "commit", "-q", "-m", "link")
            code, got = lintcase.lint(root, sha)
            rel = lintcase.MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
            # develop 출력: 타입 변경 SS-16 하나와 기본 SS-20 두 줄. 기획 문서를 읽지 못한다는 줄은 없다
            self.assertEqual((code, got), (1, BASE_OUT + Counter({("SS-16", ERR, rel): 1})))

    @unittest.skipUnless(hasattr(__import__("os"), "mkfifo"), "os.mkfifo 없음")
    def test_fifo_page_not_read(self):
        import os
        root, sha = self.repo(git=False)
        os.mkfifo(root / "wiki/synthesis/pipe.md")
        got = [i for i in lintpkg.run(root, None) if i.path == "wiki/synthesis/pipe.md"]
        self.assertTrue(any("일반 파일이 아니" in i.message for i in got), got)


class StateTest(Base):
    def test_no_wiki(self):
        self.assertEqual(self.lint(wiki_=False), (0, BASE_OUT))

    def test_uninitialized(self):
        self.assertEqual(self.lint({MAN: None}), (0, BASE_OUT + hit("WK-00", WARN, "wiki/")))

    def test_uninitialized_sensitive(self):
        edits = dict([append(SRC, "메일 someone@example.org")])
        edits[MAN] = None
        code, out = self.lint(edits)
        self.assertEqual((code, out), (1, BASE_OUT + hit("WK-00", WARN, "wiki/") + hit("WK-01", ERR, SRC)))
        line = len(read(SRC).split("\n"))
        msgs = [i.message for i in self.issues(edits) if i.rule == "WK-01"]
        self.assertEqual(len(msgs), 1)
        self.assertNotIn("someone", msgs[0])
        self.assertIn("이메일", msgs[0])
        self.assertIn(f"{line}행", msgs[0])

    def test_uninitialized_gates_other_rules(self):
        # 목록 파일이 없으면 WK-00과 WK-01만 돈다. 다른 WK 규칙의 위반을 하나씩 심어도 나오지 않는다
        edits = dict([append(CON, "[[없는]]")])          # WK-03
        edits.update({
            MAN: None,
            "wiki/synthesis/no-front.md": "# 프론트매터 없음\n",      # WK-02
            "raw/메모.md": "# 메모\n",                               # WK-06(sources 페이지 없음)
            "wiki/entities/A-001-스플래시.md": read(CON),            # WK-11(개념 페이지와 stem이 겹침)
        })
        self.assertEqual(self.lint(edits), (0, BASE_OUT + hit("WK-00", WARN, "wiki/")))
        # 같은 위반이 목록 파일이 있을 때는 나온다(위 기대가 비어 있는 까닭이 위반 없음이 아니다)
        del edits[MAN]
        code, out = self.lint(edits)
        self.assertEqual(code, 1)
        for rule, path in (("WK-02", "wiki/synthesis/no-front.md"), ("WK-03", CON), ("WK-06", "raw/메모.md"),
                           ("WK-11", "wiki/entities/A-001-스플래시.md")):
            self.assertIn((rule, ERR, path), out, rule)

    def test_uninitialized_message_names_install_section(self):
        # WK-00 메시지가 가리키는 install.md 절이 실제로 있다
        import re
        msg = next(i.message for i in self.issues({MAN: None}) if i.rule == "WK-00")
        section = re.search(r'install\.md "([^"]+)"', msg).group(1)
        install = (lintcase.PLUGIN / "docs" / "install.md").read_text(encoding="utf-8")
        self.assertIn(f"\n## {section}\n", install)

    def test_state_values(self):
        root, _ = self.repo()
        self.assertEqual(wiki.state(build_context(root, None)), wiki.STATE_READY)
        (root / MAN).unlink()
        self.assertEqual(wiki.state(build_context(root, None)), wiki.STATE_UNINIT)


class SensitiveTest(Base):
    def test_kinds(self):
        jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.c2lnbmF0dXJl"
        edits = dict([append(SRC, "연락 010-1234-5678", "api_key = abcdefghijklmnop1234", jwt,
                             "번호 900101-1234567", "경로 /home/kim/x")])
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-01", ERR, SRC, 5)))
        kinds = {m for i in self.issues(edits) if i.rule == "WK-01" for m in wiki.SENSITIVE if m in i.message}
        self.assertEqual(len(kinds), 5)

    def test_template_folder(self):
        rel = "wiki/templates.local/x.md"
        self.assertEqual(self.lint({rel: "경로 /Users/kim/a\n"}), (1, BASE_OUT + hit("WK-01", ERR, rel)))

    def test_no_false_positive(self):
        edits = dict([append(CON, "이미지 logo@2x.png", "판본 v0.0.1", "날짜 2026-11-25", "token: short")])
        self.assertEqual(self.lint(edits), (0, BASE_OUT))

    def test_generated_page(self):
        edits = dict([append("wiki/CLAUDE.md", "메일 someone@example.org")])
        code, out = self.lint(edits)
        self.assertEqual(code, 1)
        self.assertEqual(only(out, "WK-01"), hit("WK-01", ERR, "wiki/CLAUDE.md"))

    def test_tracked_private_page(self):
        rel = "wiki/personal-private/a.md"
        code, out = self.lint({rel: "# 메모\n연락 010-1234-5678\n"})
        self.assertEqual(code, 1)
        self.assertEqual(only(out, "WK-01", "WK-02"), hit("WK-01", ERR, rel) + hit("WK-02", ERR, rel))
        # 이미 personal-private 안이므로 옮기라고 하지 않고 추적을 끊으라고 한다
        msg, = [i.message for i in self.issues({rel: "# 메모\n연락 010-1234-5678\n"}) if i.rule == "WK-01"]
        self.assertIn("git rm --cached", msg)
        self.assertNotIn("옮긴다", msg)

    def test_hits_unit(self):
        self.assertEqual(wiki.sensitive_hits("a\nmail a.b@example.co.kr\n"), [("이메일", 2)])
        self.assertEqual(wiki.sensitive_hits("logo@2x.png icon@3x.webp doc@v.pdf\n"), [])
        self.assertEqual(wiki.sensitive_hits("https://example.com/home/page\n"), [])
        self.assertEqual(wiki.sensitive_hits("LOGO@2X.PNG\n"), [])
        self.assertEqual(wiki.sensitive_hits("file:///Users/kim/a\n/home/김철수/x\n"),
                         [("홈 디렉터리 경로", 1), ("홈 디렉터리 경로", 2)])
        self.assertEqual(wiki.sensitive_hits("`/Users/<이름>`\n"), [])
        self.assertEqual(wiki.sensitive_hits("password: 'abcdefghijklmnopqr'\n"), [("키·비밀번호·토큰", 1)])

    def test_hits_linear_time(self):
        # 실패한 매치 뒤 같은 문자 묶음의 모든 위치에서 다시 시작하면 40 KB 한 줄에 수 초가 걸렸다(#16)
        lines = ("a-" * 20000, "a." * 20000, "x@" + "a." * 20000, "x@" + "a-" * 20000, "a." * 20000 + "@b")
        for line in lines:
            start = time.monotonic()
            self.assertEqual(wiki.sensitive_hits(line), [])
            self.assertLess(time.monotonic() - start, 1.0, line[:6])
        # 묶음 첫 위치에서만 시작해도 앞에 글자가 붙은 주소는 여전히 잡는다
        self.assertEqual(wiki.sensitive_hits("연락처kim.a+b@example.com\n"), [("이메일", 1)])
        self.assertEqual(wiki.sensitive_hits("(kim@example.com)\n"), [("이메일", 1)])

    def test_home_path_route_placeholders(self):
        # 라우트 자리표시자({id}, :id)는 사람 이름이 아니다. /home/<이름>은 그 아래 경로가 더 있을 때만 홈 디렉터리다
        for text in ("/home/feed", "/home/:id", "/home/{userId}", "/Users/{id}", "/Users/:id/x", "/home/{u}/x",
                     "라우트 /home 과 /home/feed"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [])
        for text in ("/home/alice/work", "/Users/alice", "file:///home/kim/a"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [("홈 디렉터리 경로", 1)])

    def test_secret_identifiers(self):
        key = "키·비밀번호·토큰"
        for text in ("token: access_token_value", "api_key = MY_SERVICE_API_KEY", "secret: some-config-key-name",
                     "token: Bearer_access_token_x", "password = reset-password-screen",
                     "password: password_reset_screen_v2", "secret: API_SECRET_NAME"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [])
        for text in ("token: abcd_EFGH_1234_ijkl", "비밀번호: Abcdefgh12345678", "암호=zxcvbnmasdfghjkl1",
                     "토큰: 0123456789abcdef0123", "pw: Qwertyuiop123456", "pwd=Qwertyuiop123456",
                     "api_key = abcdefghijklmnop1234",
                     # 낱말 같지 않은 조각(숫자·글자가 섞인 긴 조각, 16진 묶음)은 식별자로 보지 않는다
                     "api_key: key-3ax6xnjp29jd6fds4gc373sgvjxteol0", "secret: deadbeef-cafe-4bad-9abc-0123456789ab",
                     "secret: sk_live_abcdefghijklmnop1234",
                     "token: xoxb-123456789012-123456789012-abcdefghijklmnopqrstuvwx"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [(key, 1)])
        # pw는 낱말 앞부분이 아니면 키 이름이 아니다
        self.assertEqual(wiki.sensitive_hits("upw: Qwertyuiop123456\n"), [])

    def test_rrn_and_phone(self):
        self.assertEqual(wiki.sensitive_hits("900101-1234567\n"), [("주민등록번호", 1)])
        for text in ("901301-1234567", "900132-1234567", "900101-9234567", "900101-0234567"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [])
        phone = "휴대전화 번호"
        for text in ("010-1234-5678", "010 1234 5678", "01012345678", "+82-10-1234-5678", "+82 10 1234 5678",
                     "+821012345678", "011-123-4567"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [(phone, 1)])
        for text in ("0161234567", "0111234567", "주문번호 01012345678901"):
            with self.subTest(text=text):
                self.assertEqual(wiki.sensitive_hits(text + "\n"), [])


class FrontmatterTest(Base):
    def test_tags_missing(self):
        edits = dict([replace(SRC, "tags: [source]\n", "")])
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-02", ERR, SRC)))

    def test_updated_format(self):
        edits = dict([replace(CON, "updated: 2026-11-25", "updated: 2026/11/25")])
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-02", ERR, CON)))

    def test_updated_date_object_ok(self):
        front = read(CON).split("---\n")[1]
        self.assertIsInstance(yamlio.load_text(front)["updated"], datetime.date)
        self.assertEqual(self.lint(), (0, BASE_OUT))

    def test_sources_missing(self):
        edits = dict([replace(CON, "sources: [A-001-스플래시-기획-v0.0.1.md, A-001-스플래시-기획-v0.0.1.screen.yaml]\n",
                              "")])
        code, out = self.lint(edits)
        self.assertEqual(code, 1)
        self.assertEqual(only(out, "WK-02"), hit("WK-02", ERR, CON))

    def test_no_frontmatter(self):
        self.assertEqual(self.lint({OVERVIEW: "# 개요\n"}), (1, BASE_OUT + hit("WK-02", ERR, OVERVIEW)))

    def test_log_exempt(self):
        self.assertFalse(read("wiki/log.md").startswith("---"))
        self.assertEqual(self.lint(), (0, BASE_OUT))


class StemTest(Base):
    def test_wiki_stem_duplicate(self):
        rel = "wiki/entities/A-001-스플래시.md"
        text = ("---\ntags: [entity]\nsources: [A-001-스플래시-기획-v0.0.1.md]\nupdated: 2026-11-25\n---\n\n"
                "# 스플래시\n\n- [[A-001-스플래시-기획-v0.0.1]]\n")
        code, out = self.lint({rel: text})
        self.assertEqual(code, 1)
        self.assertEqual(only(out, "WK-11"), hit("WK-11", ERR, CON) + hit("WK-11", ERR, rel))

    def test_generated_stem_not_counted(self):
        rel = "wiki/concepts/conventions.md"
        text = ("---\ntags: [concept]\nsources: [A-001-스플래시-기획-v0.0.1.md]\nupdated: 2026-11-25\n---\n\n"
                "# 규약\n\n- [[A-001-스플래시-기획-v0.0.1]]\n")
        edits = {rel: text, **dict([append("wiki/index.md", "- [[conventions]] — 개념")])}
        code, out = self.lint(edits)
        self.assertEqual(only(out, "WK-11"), Counter())

    def test_raw_stem_duplicate(self):
        code, out = self.lint({"raw/a/x.md": "x\n", "raw/b/x.md": "y\n"})
        self.assertEqual(code, 1)
        self.assertEqual(only(out, "WK-11"), hit("WK-11", ERR, "raw/a/x.md") + hit("WK-11", ERR, "raw/b/x.md"))


class ConfigTest(Base):
    def test_legacy_key(self):
        edits = dict([replace(CFG, "  mask_names: false\n", "  mask_names: false\n  privacy_policy: true\n")])
        self.assertEqual(self.lint(edits), (0, BASE_OUT + hit("WK-12", WARN, CFG)))

    def test_wiki_value_format(self):
        edits = dict([replace(CFG, "impl_paths: []", 'impl_paths: "docs"')])
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-14", ERR, CFG)))

    def test_wiki_impl_path_bad_char(self):
        # YAML 이스케이프로 넣은 서로게이트·줄 구분 문자도 형식 오류 한 줄이다(내부 오류가 아니다)
        for bad in ('"a\\ud800"', '"a\\u2028b"'):
            with self.subTest(bad=bad):
                edits = dict([replace(CFG, "impl_paths: []", f"impl_paths: [{bad}]")])
                self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-14", ERR, CFG)))

    def test_wiki_bool_format(self):
        edits = dict([replace(CFG, "private_pages: false", 'private_pages: "yes"')])
        self.assertEqual(self.lint(edits), (1, BASE_OUT + hit("WK-14", ERR, CFG)))

    def test_config_broken(self):
        code, out = self.lint({CFG: "apps: [\n"})
        self.assertEqual(code, 1)
        self.assertIn(("SS-00", ERR, CFG), out)
        self.assertEqual(only(out, "WK-04", "WK-09", "WK-10", "WK-12", "WK-14"), Counter())

    def test_config_version_unsupported(self):
        # 읽을 수는 있지만 모르는 config_version이면 SS-00이다. 설정이 필요한 WK 규칙은 돌지 않는다
        for version in ("2", '"1"'):
            with self.subTest(version=version):
                text = (EXAMPLE / CFG).read_text(encoding="utf-8").replace("config_version: 1", f"config_version: {version}")
                text = text.replace("impl_paths: []", 'impl_paths: "docs"').replace(
                    "  mask_names: false\n", "  mask_names: true\n  privacy_policy: true\n")
                code, out = self.lint({CFG: text, "wiki/conventions.md": "바뀐 내용\n"})
                self.assertEqual(code, 1)
                self.assertIn(("SS-00", ERR, CFG), out)
                self.assertEqual(only(out, "WK-04", "WK-09", "WK-10", "WK-12", "WK-14"), Counter())


class WikiModuleTest(Base):
    def test_kind(self):
        cases = {"wiki/CLAUDE.md": "generated", "wiki/conventions.md": "generated",
                 "wiki/templates/source.md": "template", "wiki/templates.local/x.md": "template",
                 SRC: "content", CON: "content", "wiki/entities/x.md": "content", OVERVIEW: "content",
                 "wiki/synthesis/open-questions.md": "content", "wiki/synthesis/lint-2026-11-25.md": "report",
                 "wiki/index.md": "other", "wiki/log.md": "other", "wiki/synthesis/x.md": "other",
                 "wiki/personal-private/a.md": "other", "wiki/x.txt": None, "raw/a.md": None, "docs/a.md": None}
        for rel, want in cases.items():
            self.assertEqual(wiki.kind(rel), want, rel)
        self.assertEqual(wiki.kind("wiki/concepts/" + "가.md"), "content")

    def test_links_escaped_backtick_and_angle(self):
        # 이스케이프한 백틱은 인라인 코드를 열지 않는다. `<…>` 안의 마크다운 링크 경로는 공백을 품을 수 있다
        got = [(l.target, l.kind) for l in wiki.links("\\` [[x]] `y`\n[t](<a b.md>) [u](<c.md> \"제목\")\n")]
        self.assertEqual(got, [("x", "wiki"), ("a b.md", "md"), ("c.md", "md")])

    def test_links(self):
        text = ("a [[x]] [[y|별칭]]\n<!-- [[c1]]\n[[c2]] -->\n```\n[[f]]\n```\n`[[i]]` ![[img.png]]\n"
                "~~~\n[[g]]\n~~~\n[[z#절]] [t](../p.md) [u](https://e.com) [v](#h)\n")
        got = [(l.target, l.line, l.kind) for l in wiki.links(text)]
        self.assertEqual(got, [("x", 1, "wiki"), ("y", 1, "wiki"), ("img.png", 7, "wiki"),
                               ("z", 11, "wiki"), ("../p.md", 11, "md")])

    def test_links_comment_in_inline_code(self):
        got = wiki.links("표지는 `<!--` 로 시작한다\n[[after]]\n")
        self.assertEqual([(l.target, l.line) for l in got], [("after", 2)])

    def test_links_unclosed_comment_in_fence(self):
        got = wiki.links("```\n<!-- 예시\n```\n[[after]]\n")
        self.assertEqual([(l.target, l.line) for l in got], [("after", 4)])

    def test_links_indented_code(self):
        # 빈 줄 뒤 4칸 이상 들여쓴 줄은 코드 블록이다(#16). 목록 안의 들여쓰기와 문단 이어짐은 코드가 아니다
        def targets(text):
            return [(l.target, l.line) for l in wiki.links(text)]
        self.assertEqual(targets("a\n\n    [[code]]\n\t[[code2]]\n\n[[real]]\n"), [("real", 6)])
        self.assertEqual(targets("a\n    [[cont]]\n"), [("cont", 2)])
        self.assertEqual(targets("- a\n    - [[sub]]\n"), [("sub", 2)])
        self.assertEqual(targets("- a\n\n    - [[sub]]\n"), [("sub", 3)])
        self.assertEqual(targets("1. a\n\n    [[cont]]\n"), [("cont", 3)])
        self.assertEqual(targets("- a\n\n문단\n\n    [[code]]\n"), [])
        self.assertEqual(targets("- a\n## 제목\n\n    [[code]]\n"), [])
        # 프론트매터 안의 들여쓰기는 코드가 아니다
        self.assertEqual(targets("---\nsources:\n\n    - \"[[fm]]\"\n---\n[[b]]\n"), [("fm", 4), ("b", 6)])

    def test_links_fence_in_quote(self):
        # 인용 안의 펜스도 코드다. 인용이 끝나면 펜스도 닫힌다(#16)
        def targets(text):
            return [(l.target, l.line) for l in wiki.links(text)]
        self.assertEqual(targets("> ```\n> [[q]]\n> ```\n[[real]]\n"), [("real", 4)])
        self.assertEqual(targets("> > ~~~\n> > [[q]]\n> > ~~~\n"), [])
        self.assertEqual(targets("> ```\n> [[q]]\n\n[[real]]\n"), [("real", 4)])
        self.assertEqual(targets("> 참고 [[q]]\n"), [("q", 1)])

    def test_links_multiline_comment(self):
        text = "[[a]] <!-- [[b]]\n[[c]]\n`x` --> [[d]] `[[e]]`\n<!-- [[f]] --> [[g]] <!-- [[h]]\n"
        got = [(l.target, l.line) for l in wiki.links(text)]
        self.assertEqual(got, [("a", 1), ("d", 3), ("g", 4)])

    def test_links_unclosed_backtick_is_literal(self):
        got = wiki.links("a ` [[x]]\n")
        self.assertEqual([l.target for l in got], ["x"])

    def test_links_escaped_pipe(self):
        got = wiki.links("| [[t\\|별칭]] | [[u\\#절]] |\n")
        self.assertEqual([l.target for l in got], ["t", "u"])

    def test_md_target(self):
        self.assertEqual(wiki.md_target(CON, "../sources/a.md"), "wiki/sources/a.md")
        self.assertEqual(wiki.md_target(CON, "./b.md#절"), "wiki/concepts/b.md")
        self.assertEqual(wiki.md_target(CON, "../../docs/%EB%AC%B8%EC%84%9C.md?x=1"), "docs/문서.md")
        self.assertEqual(wiki.md_target(CON, "/docs/a.md"), "docs/a.md")
        self.assertIsNone(wiki.md_target(CON, "../../../out.md"))
        self.assertIsNone(wiki.md_target(CON, "#절"))

    def test_resolve(self):
        root, _ = self.repo({"docs/impl/a.md": "x\n", "raw/assets/logo.png": b"\x89"})
        ctx = build_context(root, None)
        model = "raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml"
        self.assertEqual(wiki.resolve(ctx, "A-001-스플래시"), CON)
        self.assertEqual(wiki.resolve(ctx, "concepts/A-001-스플래시.md"), CON)
        self.assertEqual(wiki.resolve(ctx, "A-001-스플래시-기획-v0.0.1"), SRC)
        self.assertEqual(wiki.resolve(ctx, "A-001-스플래시-기획-v0.0.1.screen.yaml"), model)
        self.assertEqual(wiki.resolve(ctx, "logo.png"), "raw/assets/logo.png")
        self.assertIsNone(wiki.resolve(ctx, "conventions"))      # 생성 페이지는 링크 대상이 아니다
        self.assertIsNone(wiki.resolve(ctx, "source"))           # 템플릿도
        self.assertIsNone(wiki.resolve(ctx, "없는-페이지"))
        (self.dir / "b").mkdir()
        root2, _ = lintcase.make_repo(self.dir / "b", lintcase.with_settings(
            {"docs/impl/a.md": "x\n"}, impl_paths=["docs/"]))
        ctx2 = build_context(root2, None)
        self.assertEqual(wiki.resolve(ctx2, "docs/impl/a"), "docs/impl/a.md")
        self.assertIsNone(wiki.resolve(ctx2, "docs/impl/none"))

    def test_page(self):
        root, _ = self.repo({OVERVIEW: b"\xff\n"})
        ctx = build_context(root, None)
        p = wiki.page(ctx, OVERVIEW)
        self.assertIsNone(p.text)
        self.assertIsNotNone(p.error)
        p = wiki.page(ctx, CON)
        self.assertEqual(p.frontmatter["tags"], ["concept", "screen"])
        self.assertEqual(p.text.split("\n")[p.body_start - 1], "")
        self.assertEqual(p.text.split("\n")[p.body_start - 2], "---")


if __name__ == "__main__":
    unittest.main()
