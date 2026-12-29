"""SM-01~SM-04: 화면 지도 lint 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k lint_sm"""
import os
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import map_cmd  # noqa: E402
from screen_spec.lint import core, sm_map  # noqa: E402
from screen_spec.model import flowmap  # noqa: E402
from test_flowmap import DOC, MODEL, PAGE, REG, ORPHAN, NAMES, reg, screen_files  # noqa: E402

REL = map_cmd.MAP_REL
MAP_TEXT = (lintcase.EXAMPLE / REL).read_text(encoding="utf-8")
RENAMED = (lintcase.EXAMPLE / REG).read_text(encoding="utf-8").replace("A-001: {name: 스플래시", "A-001: {name: 첫화면")
MARKER = map_cmd.MARKER_RE.search(MAP_TEXT).group(0)   # 저장소 예시 지도의 표식. 본문이 같아 새 버전으로 다시 만들지 않는다


def marked(version):
    """MAP_TEXT의 표식을 version으로 바꾼 지도."""
    return MAP_TEXT.replace(MARKER, f"<!-- screen-spec-map {version} -->", 1)


def screens(*specs, **kw):
    """예시 화면을 지우고 specs((ID, entry.from, next.to))로 다시 만드는 edits."""
    edits = {MODEL: None, DOC: None, PAGE: None, "wiki/concepts/A-001-스플래시.md": None}
    for spec in specs:
        edits.update(screen_files(*spec))
    edits[REG] = reg(*[s[0] for s in specs], **kw)
    return edits


def sm_rel(sid):
    return f"raw/sample/{sid}_{NAMES[sid]}/{sid}-{NAMES[sid]}-기획-v0.0.1.screen.yaml"


class SmCase(unittest.TestCase):
    def repo(self, edits=None, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root, first = lintcase.make_repo(tmp.name, edits, **kw)
        return Path(root), first

    def sm(self, edits=None, **kw):
        root, first = self.repo(edits, **kw)
        return lintcase.lint(root, first, rules=("SM-",))[1]

    def issues(self, root):
        return [(i.rule, i.level, i.path, i.message) for i in sm_map.check(core.build_context(root, None))]

    def freshness(self, edits, **kw):
        root, _ = self.repo(edits, map=False, **kw)
        return self.issues(root)


class AlertRules(SmCase):
    def test_sm01_orphan(self):
        edits = screens(("A-001", ["external"], ["A-002"]), ("A-002", ["A-001"], []), ("H-001", [], []))
        self.assertEqual(self.sm(edits), Counter({("SM-01", "경고", sm_rel("H-001")): 1}))

    def test_sm02_mismatch(self):
        edits = screens(("A-001", ["external"], []), ("A-002", ["A-001"], []))
        self.assertEqual(self.sm(edits), Counter({("SM-02", "경고", sm_rel("A-001")): 1}))

    def test_sm03_cycle(self):
        auto = {"A-001": ("A-002",), "A-002": ("A-001",), "H-001": ()}
        edits = screens(("A-001", ["external", "A-002"], ["A-002"]), ("A-002", ["A-001"], ["A-001"]),
                        ("H-001", ["external"], []))
        with mock.patch.object(flowmap, "auto_targets", side_effect=lambda m: auto[m["screen"]["id"]]):
            self.assertEqual(self.sm(edits), Counter({("SM-03", "경고", sm_rel("A-001")): 1}))

    def test_issues_are_to_issue_of_alerts_in_order(self):
        root, _ = self.repo(screens(("A-001", ["external"], ["A-002"]), ("A-002", ["A-001"], []),
                                    ("H-001", [], [])))
        ctx = core.build_context(root, None)
        expected = [flowmap.to_issue(a) for a in flowmap.build(ctx).alerts if a.rule.startswith("SM-")]
        self.assertEqual(expected[0].message, ORPHAN.format("H-001", "로"))
        self.assertEqual([i for i in sm_map.check(ctx) if i.rule != "SM-04"], expected)

    def test_ss20_not_emitted_as_sm(self):
        edits = screens(("A-001", ["external"], ["H-001"]))
        edits[REG] = reg("A-001", "H-001")
        self.assertEqual(self.sm(edits), Counter())


class Freshness(SmCase):
    def test_current_map_is_silent(self):
        self.assertEqual(self.sm(), Counter())

    def test_missing(self):
        self.assertEqual(self.freshness({REL: None}),
                         [("SM-04", "경고", REL, "화면 지도가 없다. screen-spec map으로 만든다")])

    def test_no_marker(self):
        self.assertEqual(self.freshness({REL: MAP_TEXT.replace(MARKER + "\n", "", 1)}),
                         [("SM-04", "오류", REL,
                           "screen-spec map이 만든 페이지가 아니다(표식 없음). 옮긴 뒤 screen-spec map을 실행한다")])

    def test_older_marker_same_body_is_fresh(self):
        for v in ("0.0.9", "0.1.2"):
            self.assertEqual(self.freshness({REL: marked(v)}), [])

    def test_older_marker_other_body(self):
        old = self.freshness({REL: marked("0.0.9") + "\n- 옛 모양\n"})
        self.assertEqual([i[:2] for i in old], [("SM-04", "경고")])
        self.assertIn("플러그인이 바뀌어 지도 모양이 바뀌었다(지도 0.0.9", old[0][3])
        self.assertEqual(self.freshness({REL: marked("0.1.2") + "\n- 손으로 더함\n"}),
                         [("SM-04", "오류", REL, "지도가 화면 모델과 어긋난다. screen-spec map을 실행한다")])

    def test_body_differs(self):
        self.assertEqual(self.freshness({REL: MAP_TEXT + "\n- 손으로 더함\n"}),
                         [("SM-04", "오류", REL, "지도가 화면 모델과 어긋난다. screen-spec map을 실행한다")])

    def test_newer_version_not_compared(self):
        text = MAP_TEXT.replace(MARKER, "<!-- screen-spec-map 9.0.0 -->", 1) + "\n- 다른 본문\n"
        self.assertEqual(self.freshness({REL: text}),
                         [("SM-04", "경고", REL, "더 새 플러그인(9.0.0)이 만든 지도다. 비교하지 않았다")])

    def test_updated_only_difference_is_fresh(self):
        text = MAP_TEXT.replace("updated: 2026-11-30", "updated: 2020-01-01", 1)
        self.assertNotEqual(text, MAP_TEXT)
        self.assertEqual(self.freshness({REL: text}), [])

    def test_crlf_bom_checkout_is_fresh(self):
        lf = MAP_TEXT.encode("utf-8")
        crlf = lf.replace(b"\n", b"\r\n")
        for data in (crlf, b"\xef\xbb\xbf" + lf, b"\xef\xbb\xbf" + crlf):
            self.assertEqual(self.freshness({REL: data}), [])

    def test_crlf_body_differs(self):
        data = (MAP_TEXT + "\n- 손으로 더함\n").replace("\n", "\r\n").encode("utf-8")
        self.assertEqual(self.freshness({REL: data}),
                         [("SM-04", "오류", REL, "지도가 화면 모델과 어긋난다. screen-spec map을 실행한다")])

    def test_stale_after_model_edit(self):
        root, _ = self.repo()
        (root / REG).write_text(RENAMED, encoding="utf-8")
        self.assertEqual([i[:3] for i in self.issues(root) if i[0] == "SM-04"], [("SM-04", "오류", REL)])

    def test_invalid_utf8(self):
        got = self.freshness({REL: b"\xff\xfe"})
        self.assertEqual([i[:3] for i in got], [("SM-04", "오류", REL)])
        self.assertTrue(got[0][3].startswith("지도를 읽을 수 없다: UnicodeDecodeError: "), got[0][3])

    def test_symlink_unreadable(self):
        root, _ = self.repo({REL: None}, map=False)
        target = root / "other.md"
        target.write_text(MAP_TEXT, encoding="utf-8")
        os.symlink(target, root / REL)
        got = self.issues(root)
        self.assertEqual([i[:3] for i in got], [("SM-04", "오류", REL)])
        self.assertTrue(got[0][3].startswith("지도를 읽을 수 없다: NotRegularFile: "), got[0][3])


class Silent(SmCase):
    def test_sm_silent_without_registry(self):
        root, _ = self.repo({REG: None, REL: None}, map=False)
        self.assertEqual(self.issues(root), [])

    def test_sm_silent_without_config(self):
        root, first = self.repo({"screen-spec.config.yaml": None})
        self.assertEqual(self.issues(root), [])
        got = lintcase.lint(root, first, rules=("SM-", "LINT-ERR"))[1]
        self.assertEqual(got, Counter())

    def test_sm_silent_when_wiki_uninit(self):
        root, _ = self.repo(wiki=False)
        self.assertEqual(self.issues(root), [])


class MakeRepoMap(SmCase):
    def test_make_repo_refreshes_map_after_edits(self):
        root, first = self.repo({REG: RENAMED})
        self.assertNotEqual((root / REL).read_text(encoding="utf-8"), MAP_TEXT)
        lines, code = map_cmd.run(root, True, lintcase.MAP_DATE)
        self.assertEqual(([l.split("\t")[0] for l in lines], code), (["유지"], 0))
        self.assertNotIn("SM-04", {k[0] for k in lintcase.lint(root, first, rules=("SM-",))[1]})


if __name__ == "__main__":
    unittest.main()
