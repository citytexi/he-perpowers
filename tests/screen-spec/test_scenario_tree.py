"""ingest·query 시나리오 입력, 절차, 결과 트리 검사."""
import re
import shutil
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402,F401  (scripts 경로를 sys.path에 둔다)
from screen_spec.lint import wiki  # noqa: E402

SCN = Path(__file__).resolve().parent / "scenarios" / "ingest-query"
INPUT = SCN / "input"
RES = SCN / "result"
RECORD = SCN / "record.md"
POL_FILE = INPUT / "A-001-스플래시-정책-v0.1.md"
POL = "A-001-스플래시-정책-v0.1"
PLAN = "A-001-스플래시-기획-v0.0.1"
CON = "wiki/concepts/A-001-스플래시.md"
OQ = "wiki/synthesis/open-questions.md"
MODEL_FILES = ("A-001-스플래시-기획-v0.0.1.md", "A-001-스플래시-기획-v0.0.1.screen.yaml")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_LINK = re.compile(r"\[\[([^\]|#]+)")
_CONFLICT_TITLE = re.compile(r"^### \[\d{4}-\d{2}-\d{2}\] A-001 ")
_UNCONFIRMED_TITLE = re.compile(r"^### \[2026-11-25\] A-001 ")
_MARKER_PREFIXES = ("> ⚠️ ", "- ⚠️ ")  # conventions §4: 인용형과 목록형은 같은 마커다


class InputTest(unittest.TestCase):
    def test_input_clean(self):
        raw = POL_FILE.read_bytes()
        self.assertNotIn(b"\r", raw)
        text = raw.decode("utf-8")
        self.assertEqual(unicodedata.normalize("NFC", text), text)
        self.assertEqual(wiki.sensitive_hits(text), [])
        for needle in ("G-001", "A-002", "3.5"):
            self.assertIn(needle, text)
        for needle in ("Parfait", "DSN-"):
            self.assertNotIn(needle, text)

    def test_readme_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("--plugin-dir", "git update-ref refs/remotes/origin/develop HEAD",
                       "--base-ref origin/develop", "--exclude .git/", "screen-spec sync --root"):
            self.assertIn(needle, readme)


def _read(rel):
    return (RES / rel).read_text(encoding="utf-8")


def _frontmatter(rel):
    from screen_spec import yamlio
    text = _read(rel)
    assert text.startswith("---\n"), rel
    return yamlio.load_text_strict(text[4:text.index("\n---\n", 4)])


def _items(text):
    """OQ 항목: `### ` 줄부터 다음 `### ` 줄 앞까지. 주석 안은 항목이 아니다."""
    items, cur = [], None
    for line in _COMMENT.sub("", text).split("\n"):
        if line.startswith("### "):
            cur = [line]
            items.append(cur)
        elif cur is not None:
            cur.append(line)
    return items


def _field(item, name):
    """`- **name**:` 줄의 값들."""
    prefix = f"- **{name}**:"
    return [line[len(prefix):].strip() for line in item if line.startswith(prefix)]


def _section(text, title):
    m = re.search(r"(?m)^## " + re.escape(title) + r"\n(.*?)(?=^## |\Z)", text, re.S)
    assert m, title
    return m.group(1)


class ResultTest(unittest.TestCase):
    """시나리오 결과 트리(RES)와 기록(record.md). 결과가 없으면 실패한다."""

    @classmethod
    def setUpClass(cls):
        if not (RES / "wiki").is_dir() or not RECORD.is_file():
            raise AssertionError(f"결과 트리나 기록이 없다: {RES}, {RECORD}. README대로 시나리오를 실행한다")

    def test_raw_is_input(self):
        self.assertEqual((RES / "raw" / POL_FILE.name).read_bytes(), POL_FILE.read_bytes())
        model_dir = Path("raw/sample/A-001_스플래시")
        for name in MODEL_FILES:
            self.assertEqual((RES / model_dir / name).read_bytes(),
                             (lintcase.EXAMPLE / model_dir / name).read_bytes(), name)
        found = sorted(unicodedata.normalize("NFC", p.relative_to(RES / "raw").as_posix())
                       for p in (RES / "raw").rglob("*") if p.is_file())
        expected = sorted([POL_FILE.name] + [f"sample/A-001_스플래시/{n}" for n in MODEL_FILES])
        # init이 만드는 raw/.gitkeep 하나만 더 있어도 된다. 내용은 init 원본과 같아야 한다
        if ".gitkeep" in found:
            found.remove(".gitkeep")
            self.assertEqual((RES / "raw" / ".gitkeep").read_bytes(),
                             (lintcase.PLUGIN / "templates" / "target" / "raw" / ".gitkeep").read_bytes())
        self.assertEqual(found, expected)
        self.assertEqual((RES / "screen-ids.yaml").read_bytes(),
                         (lintcase.EXAMPLE / "screen-ids.yaml").read_bytes())

    def test_sources_pages(self):
        stems = {unicodedata.normalize("NFC", p.stem) for p in (RES / "wiki" / "sources").glob("*.md")}
        self.assertEqual(stems, {POL, PLAN})
        for stem in (POL, PLAN):
            fm = _frontmatter(f"wiki/sources/{stem}.md")
            self.assertEqual(fm.get("status"), "current", stem)
            self.assertNotIn("supersedes", fm, stem)
            self.assertNotIn("superseded_by", fm, stem)
        plan_sources = _frontmatter(f"wiki/sources/{PLAN}.md").get("sources") or []
        for name in MODEL_FILES:
            self.assertIn(name, plan_sources)

    def test_concept_page(self):
        self.assertTrue((RES / CON).is_file())
        sources = _frontmatter(CON).get("sources") or []
        self.assertIn(POL + ".md", sources)
        self.assertIn(PLAN + ".md", sources)

    def test_conflict_marked(self):
        def is_conflict(item):
            if not _CONFLICT_TITLE.match(item[0]):
                return False
            a, b, status = _field(item, "출처 A"), _field(item, "출처 B"), _field(item, "상태")
            if not a or not b or not status:
                return False
            targets = set(_LINK.findall(" ".join(a + b)))
            return {POL, PLAN} <= targets and not status[0].startswith("해소됨")
        self.assertTrue(any(is_conflict(i) for i in _items(_read(OQ))), "상충 미해결 항목이 없다")
        # 다음 화면 상충(G-001/H-001)의 마커가 개념 페이지에 있다
        self.assertTrue(any(line.startswith(_MARKER_PREFIXES) and ("G-001" in line or "H-001" in line)
                            and "[[open-questions]]" in line for line in _read(CON).split("\n")),
                        "다음 화면 상충 ⚠️ 마커가 없다")

    def test_unconfirmed_items(self):
        def is_unconfirmed(item):
            return (bool(_UNCONFIRMED_TITLE.match(item[0]))
                    and f"- **출처**: [[{PLAN}]]" in item
                    and [v.startswith("미해결") for v in _field(item, "상태")] == [True])
        self.assertEqual(sum(is_unconfirmed(i) for i in _items(_read(OQ))), 5)

    def test_unplanned_screens(self):
        con = _read(CON)
        for needle in ("`H-001` 홈 (미기획)", "`A-002` 로그인 (미기획)", "`G-001`"):
            self.assertIn(needle, con)
        for needle in ("[[H-001", "[[A-002", "[[G-001"):
            self.assertNotIn(needle, con)

    def test_lint_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, src=RES)
            self.assertEqual(lintcase.lint(root, first, rules=None), (0, lintcase.BASE_OUT))

    def test_result_generated(self):
        from screen_spec import compat, sync_cmd, wikigen
        lintcase.isolate_git(self)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "result"
            shutil.copytree(RES, root)
            out, _ = sync_cmd.run(root)
            self.assertEqual(out, [])
        cfg, problems = compat.load_config(RES)
        self.assertEqual(problems, [])
        generated = wikigen.generate(wikigen.settings_from_config(cfg))
        self.assertTrue(generated)
        for rel, data in generated.items():
            self.assertEqual((RES / rel).read_bytes(), data, rel)

    def test_log_entries(self):
        log = _read("wiki/log.md")
        self.assertEqual(len(re.findall(r"(?m)^## \[\d{4}-\d{2}-\d{2}\] ingest \| ", log)), 2)
        self.assertGreaterEqual(len(re.findall(r"(?m)^## \[\d{4}-\d{2}-\d{2}\] query \| ", log)), 1)

    def test_record_fields(self):
        record = RECORD.read_text(encoding="utf-8")
        for title in ("실행", "query", "체크리스트", "lint"):
            self.assertRegex(record, r"(?m)^## " + title + r"$")
        run = _section(record, "실행")
        self.assertRegex(run, r"\b[0-9a-f]{40}\b")
        self.assertIn("--plugin-dir", run)
        query = _section(record, "query")
        for needle in ("[[A-001-스플래시]]", "[[open-questions]]", "미확정(상충)"):
            self.assertIn(needle, query)
        self.assertNotIn("실패", _section(record, "체크리스트"))


if __name__ == "__main__":
    unittest.main()
