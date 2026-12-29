"""lint 구조 계약 테스트: 캐시 이름공간, 참고 수준 거르기, 설정 위반 코드."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import compat, lint  # noqa: E402
from screen_spec.lint import Issue, build_context, screens, ss_doc, ss_model, specdoc  # noqa: E402

MD = lintcase.MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
MODEL = lintcase.MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class MemoTest(Base):
    def test_memo_caches_per_namespace_and_key(self):
        root, _ = lintcase.make_repo(self.dir)
        ctx = build_context(root, None)
        calls = []
        self.assertEqual(ctx.memo("t.a", 1, lambda: calls.append(1) or "x"), "x")
        self.assertEqual(ctx.memo("t.a", 1, lambda: calls.append(2) or "y"), "x")
        self.assertEqual(ctx.memo("t.b", 1, lambda: calls.append(3) or "z"), "z")
        self.assertEqual(calls, [1, 3])
        self.assertEqual(ctx.cache["t.a"], {1: "x"})

    def test_loaders_return_value_and_error(self):
        root, _ = lintcase.make_repo(self.dir, {MD: b"\xff\xfe bad", MODEL: "- not a mapping\n"})
        ctx = build_context(root, None)
        doc, derr = specdoc.load_doc(ctx, MD)
        model, merr = ss_model.load_model(ctx, MODEL)
        self.assertIsNone(doc)
        self.assertTrue(derr)
        self.assertIsNone(model)
        self.assertEqual(merr, "최상위가 매핑이 아니다")
        ok, err = specdoc.load_doc(ctx, MD)
        self.assertEqual((ok, err), (doc, derr))

    def test_ss11_doc_rule_alone_without_prior_load(self):
        root, _ = lintcase.make_repo(self.dir, {MD: b"\xff\xfe bad"})
        ctx = build_context(root, None)
        self.assertEqual(ctx.cache, {})
        sf = screens.scan(ctx)[0]
        got = list(ss_doc._doc(ctx, sf, sorted(sf.versions)[0], MD))
        self.assertEqual([(i.rule, i.path) for i in got], [("SS-11", MD)])
        self.assertIn("기획 문서를 읽을 수 없다", got[0].message)


class NoteLevelTest(Base):
    def setUp(self):
        super().setUp()
        self.root, _ = lintcase.make_repo(self.dir)
        self.note = Issue("XX-01", compat.NOTE, "a.md", "참고 메시지")
        self.fake = lambda ctx: [self.note]
        lint.RULES.append(self.fake)
        self.addCleanup(lint.RULES.remove, self.fake)

    def test_filtered_by_default(self):
        self.assertNotIn(self.note, lint.run(self.root))
        self.assertNotIn(self.note, lint.run(self.root, notes=False))

    def test_kept_with_notes(self):
        self.assertIn(self.note, lint.run(self.root, notes=True))

    def test_context_flag(self):
        self.assertFalse(build_context(self.root, None).notes)
        self.assertTrue(build_context(self.root, None, notes=True).notes)

    def test_exit_code_ignores_notes(self):
        for notes in (False, True):
            issues = lint.run(self.root, notes=notes)
            self.assertFalse(any(i.level == compat.ERROR for i in issues))


class ConfigCodeTest(Base):
    def _findings(self, text):
        (self.dir / compat.CONFIG_FILE).write_text(text, encoding="utf-8")
        return compat.config_findings(self.dir)

    def test_codes(self):
        base = "apps:\n  a: {id_prefixes: [A]}\n"
        self.assertEqual([f.code for f in self._findings("config_version: 2\n" + base)], [compat.CODE_VERSION])
        self.assertEqual([f.code for f in self._findings("config_version: 1\napps: {}\n")], [compat.CODE_APPS])
        legacy = self._findings("config_version: 1\n" + base + "wiki: {privacy_policy: true}\n")
        self.assertEqual([(f.level, f.code) for f in legacy], [(compat.WARNING, compat.CODE_LEGACY)])
        self.assertEqual([f.code for f in compat.config_findings(self.dir / "none")], [compat.CODE_READ])

    def test_check_config_keeps_triples(self):
        self._findings("config_version: 1\napps:\n  a: {id_prefixes: [A]}\nwiki: {privacy_policy: true}\n")
        got = compat.check_config(self.dir)
        self.assertEqual([len(t) for t in got], [3])

    def test_ss00_selects_by_code_not_text(self):
        # 메시지가 "config_version"으로 시작하지 않아도, 앱 위반은 SS-00 버전 줄로 새지 않는다
        root, _ = lintcase.make_repo(self.dir, {compat.CONFIG_FILE: "config_version: 9\napps:\n  sample: {id_prefixes: [A, H]}\n"})
        out = [i for i in lint.run(root) if i.rule == "SS-00"]
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].message.startswith("config_version 9"))

    def test_lint_does_not_emit_legacy_key(self):
        text = (lintcase.EXAMPLE / compat.CONFIG_FILE).read_text(encoding="utf-8") + "wiki:\n  privacy_policy: true\n"
        root, _ = lintcase.make_repo(self.dir, {compat.CONFIG_FILE: text})
        self.assertFalse([i for i in lint.run(root) if "privacy_policy" in i.message])


if __name__ == "__main__":
    unittest.main()
