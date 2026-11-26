"""위키 생성기 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import sys
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))

from screen_spec import compat, wikigen, yamlio  # noqa: E402

TEXT = ("a\n<!-- screen-spec:if private_pages -->\nP\n<!-- screen-spec:end -->\n"
        "<!-- screen-spec:if not private_pages -->\nN\n<!-- screen-spec:end -->\n"
        "<!-- screen-spec:impl_paths -->\nz\n")


class RenderTest(unittest.TestCase):
    def test_render_markers(self):
        self.assertEqual(wikigen.render(TEXT, wikigen.WikiSettings()),
                         "a\nN\n이 저장소는 구현 문서 경로를 지정하지 않았다.\nz\n")
        s = wikigen.WikiSettings(impl_paths=("app/docs/",), private_pages=True)
        self.assertEqual(wikigen.render(TEXT, s), "a\nP\n- `app/docs/`\nz\n")

    def test_render_errors(self):
        d = wikigen.WikiSettings()
        for bad in ("<!-- screen-spec:if private_pages -->\nx\n",
                    "x\n<!-- screen-spec:end -->\n",
                    "<!-- screen-spec:if unknown_key -->\nx\n<!-- screen-spec:end -->\n"):
            with self.assertRaises(ValueError):
                wikigen.render(bad, d)


class SettingsTest(unittest.TestCase):
    def test_settings_from_config(self):
        d = wikigen.WikiSettings()
        for cfg in (None, {}, {"wiki": {}}):
            self.assertEqual(wikigen.settings_from_config(cfg), d)
        s = wikigen.settings_from_config({"wiki": {"impl_paths": ["./a", "a/"]}})
        self.assertEqual(s.impl_paths, ("a/",))
        for bad in ({"impl_paths": "a"}, {"impl_paths": [1]}, {"impl_paths": [".."]},
                    {"private_pages": "yes"}, {"mask_names": 1}):
            with self.assertRaises(wikigen.WikiSettingsError):
                wikigen.settings_from_config({"wiki": bad})

    def test_fingerprint(self):
        a = wikigen.settings_from_config({"wiki": {"impl_paths": ["a", "b"]}})
        b = wikigen.settings_from_config({"wiki": {"impl_paths": ["b", "a"]}})
        self.assertEqual(wikigen.fingerprint(a), wikigen.fingerprint(b))
        c = wikigen.settings_from_config({"wiki": {"impl_paths": ["a", "b"], "mask_names": True}})
        self.assertNotEqual(wikigen.fingerprint(a), wikigen.fingerprint(c))

    def test_fingerprint_pinned(self):
        # 공식이 바뀌면 대상 저장소의 config_sha256이 모두 어긋나 WK-09 오류가 난다. 값을 고정해 실수로 바꾸지 않게 한다
        cases = [
            (wikigen.WikiSettings(), "44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"),
            (wikigen.WikiSettings(mask_names=True),
             "ba09c80101d2d7177a2de1392efb089cf1ac823748bfbe1ffc03393f87eb6504"),
            (wikigen.WikiSettings(impl_paths=("app/", "src/"), private_pages=True),
             "5f0f6970fca240bc97076f84b21c1289210eba60a5d1ed785b1abfdce0c5700f"),
        ]
        for s, want in cases:
            self.assertEqual(wikigen.fingerprint(s), want, s)

    def test_needs_private_dir(self):
        self.assertFalse(wikigen.WikiSettings().needs_private_dir)
        self.assertTrue(wikigen.WikiSettings(mask_names=True).needs_private_dir)


class GenerateTest(unittest.TestCase):
    def test_generate_deterministic_and_lf(self):
        s = wikigen.WikiSettings()
        a, b = wikigen.generate(s), wikigen.generate(s)
        self.assertEqual(a, b)
        self.assertIn("wiki/conventions.md", a)
        self.assertIn("wiki/CLAUDE.md", a)
        self.assertIn("wiki/templates/source.md", a)
        ver = compat.plugin_version().encode()
        for key, data in a.items():
            self.assertNotIn(b"\r", data, key)
            self.assertNotIn(ver, data, key)
            self.assertNotIn(b"<!-- screen-spec:", data, key)

    def test_only_conventions_depends_on_config(self):
        a = wikigen.generate(wikigen.WikiSettings())
        b = wikigen.generate(wikigen.WikiSettings(("x/",), True, True))
        self.assertEqual({k for k in a if a[k] != b[k]}, set(wikigen.CONFIG_DEPENDENT))

    def test_retired(self):
        self.assertEqual(wikigen.retired(), [])

    @staticmethod
    def retired_problems(entries):
        """은퇴 목록 항목 중 sync가 지우면 안 되는 것: (항목, 이유) 목록."""
        made = set()
        for s in (wikigen.WikiSettings(), wikigen.WikiSettings(("x/",), True, True)):
            made |= set(wikigen.generate(s))
        out = []
        for raw in entries:
            if not isinstance(raw, str):
                out.append((raw, "문자열이 아님"))
                continue
            rel = unicodedata.normalize("NFC", raw)
            if not rel.startswith("wiki/"):
                out.append((raw, "wiki/ 밖"))
            elif ".." in rel.split("/"):
                out.append((raw, ".. 조각"))
            elif rel in made:
                out.append((raw, "지금 만드는 생성 파일"))
        return out

    def test_shipped_retired_entries(self):
        # 은퇴 목록은 sync가 지우는 경로다. wiki/ 밖이거나 지금 만드는 파일이면 사람 파일·생성 파일을 지운다
        self.assertEqual(self.retired_problems(wikigen.retired()), [])

    def test_retired_validator_catches_bad_entries(self):
        # 위 검사가 빈 목록에서만 통과하는 검사가 아님을 보인다
        bad = [3, "raw/a.md", "wiki/../raw/a.md", "wiki/conventions.md", "wiki/templates/source.md"]
        self.assertEqual([b for b, _ in self.retired_problems(bad)], bad)
        self.assertEqual(self.retired_problems(["wiki/templates/old.md"]), [])

    def test_template_has_no_sensitive_pattern(self):
        from screen_spec.lint import wiki
        for flags in ((False, False), (True, False), (False, True), (True, True)):
            for paths in ((), ("docs/", "src/a/")):
                s = wikigen.WikiSettings(paths, *flags)
                for key, data in wikigen.generate(s).items():
                    with self.subTest(settings=s, file=key):
                        self.assertEqual(wiki.sensitive_hits(data.decode("utf-8")), [])


RULES_HEADINGS = ["디렉터리 구조", "공통 규칙", "근거 우선순위", "판본 상태 작업", "페이지 생성 기준", "파일명",
                  "ingest", "query", "lint", "페이지 템플릿 공통 규약", "open-questions", "이미지", "확장성 경로",
                  "index와 log"]
TEMPLATE_KIND = {"source.md": "source", "concept.md": "concept", "entity.md": "entity",
                 "synthesis-analysis.md": "synthesis", "synthesis-lint.md": "synthesis", "screen.md": "concept"}
CONV_HEADINGS = ["1. 계층과 신뢰도", "2. 판본 상태", "3. 미결 상태", "4. 상충 마커", "5. 동음이의",
                 "6. 링크와 의존 방향", "7. 검증", "8. 개인정보"]
LINT_CMD = "python3 <체크아웃>/plugins/screen-spec/bin/screen-spec lint --root"


def _headings(text):
    """코드 펜스 밖의 `## ` 제목 줄을 차례로 돌려준다."""
    out, fence = [], False
    for line in text.split("\n"):
        if line.startswith("```"):
            fence = not fence
        elif not fence and line.startswith("## "):
            out.append(line[3:].strip())
    return out


def _frontmatter(text):
    lines = text.split("\n")
    if lines[0] != "---":
        raise AssertionError("프론트매터가 없다")
    end = lines.index("---", 1)
    return yamlio.load_text("\n".join(lines[1:end]))


class ContentTest(unittest.TestCase):
    def test_rules_headings(self):
        text = (PLUGIN / "docs" / "wiki-rules.md").read_text(encoding="utf-8")
        self.assertEqual(_headings(text), RULES_HEADINGS)

    def test_conventions_variants(self):
        base = wikigen.generate(wikigen.WikiSettings())["wiki/conventions.md"].decode("utf-8")
        self.assertIn("이 저장소는 구현 문서 경로를 지정하지 않았다", base)
        self.assertNotIn("personal-private", base)
        self.assertNotIn("PM-A", base)
        full = wikigen.generate(wikigen.WikiSettings(("app/docs/",), True, True))["wiki/conventions.md"]
        full = full.decode("utf-8")
        for needle in ("`app/docs/`", "wiki/personal-private/", "PM-A", "DES-A"):
            self.assertIn(needle, full)
        for text in (base, full):
            for needle in ("conventions.local.md", "screen-spec sync", LINT_CMD):
                self.assertIn(needle, text)
        self.assertEqual(_headings(base), CONV_HEADINGS)
        for text in (base, full):
            self.assertNotIn("Task 3", text)

    def test_conventions_mixed_privacy(self):
        for flags in ((False, True), (True, False)):
            text = wikigen.generate(wikigen.WikiSettings((), *flags))["wiki/conventions.md"].decode("utf-8")
            self.assertIn("wiki/personal-private/", text, flags)
            self.assertIn("git이 무시", text, flags)
            self.assertNotIn("모든 페이지는 추적", text, flags)
            self.assertNotIn("폴더를 쓰지 않는다", text, flags)
        both_off = wikigen.generate(wikigen.WikiSettings())["wiki/conventions.md"].decode("utf-8")
        self.assertNotIn("git이 무시", both_off)

    def test_partial_projection_tokens(self):
        text = (PLUGIN / "docs" / "wiki-conventions.md").read_text(encoding="utf-8")
        row = next(line for line in text.split("\n") if line.startswith("| `partial` |"))
        self.assertIn("**현행 정본**", row)
        self.assertIn("🔁", row)

    def test_claude_md(self):
        text = wikigen.generate(wikigen.WikiSettings())["wiki/CLAUDE.md"].decode("utf-8")
        for needle in ("/screen-spec:", "conventions.md", "conventions.local.md", "screen-spec sync"):
            self.assertIn(needle, text)

    def test_templates(self):
        folder = PLUGIN / "templates" / "wiki"
        self.assertEqual({p.name for p in folder.glob("*.md")}, set(TEMPLATE_KIND))
        for name, kind in TEMPLATE_KIND.items():
            text = (folder / name).read_text(encoding="utf-8")
            fm = _frontmatter(text)
            self.assertIsInstance(fm, dict, name)
            self.assertEqual(fm["tags"][0], kind, name)
            self.assertLessEqual(len(fm["tags"]), 2, name)
            if name in ("source.md", "concept.md", "screen.md"):
                self.assertIn("\n## 미결", text, name)
                self.assertIn("\n## 연관", text, name)
            for bad in ("lint.py", "check-status", "screen-spec sync"):
                self.assertNotIn(bad, text, name)


if __name__ == "__main__":
    unittest.main()
