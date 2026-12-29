"""화면 지도 페이지 문자열 테스트."""
import datetime
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import map_cmd  # noqa: E402
from screen_spec.lint import core, wiki  # noqa: E402
from screen_spec.model import flowmap  # noqa: E402
from screen_spec.model.flowmap import CURRENT, EXTERNAL, UNPLANNED, Alert, Edge, FlowMap, Node  # noqa: E402

SNAPSHOT = Path(__file__).resolve().parent / "snapshots" / "map-example.md"
D1, D2 = datetime.date(2026, 11, 1), datetime.date(2026, 11, 30)


def node(sid, name="이름", app="a", status=CURRENT, **kw):
    base = dict(reason=None, model_rel=None, doc_stem=None, start=False)
    base.update(kw)
    return Node(sid, name, app, status, **base)


def fmap(nodes=(), edges=(), retired=(), unknown=(), alerts=()):
    return FlowMap(tuple(nodes), tuple(retired), tuple(edges), {}, {}, tuple(unknown), tuple(alerts))


class MapPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = lintcase.make_repo(tmp, git=False)
            cls.example = flowmap.build(core.build_context(root, None))   # 고칠 수 없는 값이라 함께 쓴다

    def test_example_body_snapshot(self):
        self.assertTrue(SNAPSHOT.is_file(), f"스냅숏이 없다: {SNAPSHOT}")
        # 스냅숏은 본문이 같으면 다시 만들지 않으므로 표식 줄은 비교하지 않는다
        got = map_cmd.body(self.example, ["sample"])
        self.assertTrue(map_cmd.same_body(got, SNAPSHOT.read_text(encoding="utf-8")))
        self.assertTrue(got.startswith(f"<!-- screen-spec-map {map_cmd.MAP_VERSION} -->\n"))

    def test_updated_kept_when_body_same(self):
        b = map_cmd.body(self.example, ["sample"])
        old = map_cmd.page(b, D1, None)
        self.assertIn("updated: 2026-11-01\n", old)
        self.assertEqual(map_cmd.page(b, D2, old), old)

    def test_updated_today_when_body_differs(self):
        b = map_cmd.body(self.example, ["sample"])
        old = map_cmd.page(b + "\n", D1, None)
        self.assertIn("updated: 2026-11-30\n", map_cmd.page(b, D2, old))

    def test_bad_existing_updated(self):
        b = map_cmd.body(self.example, ["sample"])
        for bad in ("updated: 어제", "updated: [", "tags: [screen-map]"):
            old = f"---\ntags: [screen-map]\n{bad}\n---\n{b}"
            self.assertIn("updated: 2026-11-30\n", map_cmd.page(b, D2, old), bad)
        self.assertIn("updated: 2026-11-30\n", map_cmd.page(b, D2, "frontmatter 없음\n"))

    def test_label_escaping(self):
        fm = fmap([node("A-001", 'a"b<c>\nd|e', start=True, doc_stem='s|t'), node("A-002", status=UNPLANNED)],
                  [Edge("A-001", "A-002", ('x"<y>\nz', "둘째"))],
                  alerts=[Alert("SS-20", "warning", "p", "A-001", "a|b\nc", "m")])
        out = map_cmd.body(fm, ["a"])
        self.assertIn('n_A_001["A-001 a#quot;b#lt;c#gt; d|e"]', out)
        self.assertIn('n_A_001 -->|"x#quot;#lt;y#gt; z<br>둘째"| n_A_002', out)
        self.assertIn("| SS-20 | A-001 | a\\|b c |", out)
        self.assertIn('| A-001 | a"b\\<c\\> d\\|e | [[s\\|t]] |', out)

    def test_backticks_and_brackets_do_not_break_page(self):
        """when의 백틱 세 개는 코드 블록을, 이름의 [[·]]는 위키 링크를 만들지 않는다."""
        name = "로그인 [[홈]] `코드` ```"
        fm = fmap([node("A-001", name, app="a[[b]]", start=True, doc_stem="A-001-x[[y]]-기획-v0.0.1"),
                   node("A-002", app="a[[b]]", status=UNPLANNED, doc_stem="ok#h")],
                  [Edge("A-001", "A-002", ("```\n탈출 `x` #lt; a#b",))],
                  retired=[("X-001", "옛 [[이름]]", "앱`")], unknown=[("A-001", "이유")])
        out = map_cmd.body(fm, ["a[[b]]"])
        lines = out.splitlines()
        self.assertEqual([ln for ln in lines if ln.lstrip().startswith("```")], ["```mermaid", "```"])
        fence = lines[lines.index("```mermaid"):lines.index("```") + 1]
        self.assertFalse(any("`" in ln for ln in fence[1:-1]))
        self.assertIn('n_A_001 -->|"#96;#96;#96; 탈출 #96;x#96; #35;lt; a#35;b"| n_A_002', out)
        self.assertIn('n_A_001["A-001 로그인 [[홈]] #96;코드#96; #96;#96;#96;"]', out)
        visible = [ln for ln in lines if ln not in fence]
        self.assertFalse(any("[[" in ln for ln in visible), [ln for ln in visible if "[[" in ln])
        self.assertIn("## a\\[\\[b\\]\\]", lines)
        self.assertIn("| A-001 | 로그인 \\[\\[홈\\]\\] \\`코드\\` \\`\\`\\` | A-001-x\\[\\[y\\]\\]-기획-v0.0.1 |"
                      " 현행 · 시작 화면 |", lines)
        self.assertIn("| A-002 | 이름 | ok\\#h | 기획 없음 |", lines)
        self.assertIn("- A-001 로그인 \\[\\[홈\\]\\] \\`코드\\` \\`\\`\\`: 이유", lines)
        self.assertIn("- X-001 옛 \\[\\[이름\\]\\] (앱\\`)", lines)

    def test_empty_sections_say_none(self):
        out = map_cmd.body(fmap(), ["x"])
        for head in ("## x\n\n### 화면\n\n없음\n\n### 흐름\n\n없음\n", "## 알림\n\n없음\n",
                     "## 자동 이동 판정 불가\n\n없음\n", "## 빠진 화면\n\n없음\n"):
            self.assertIn(head, out)
        self.assertTrue(out.endswith("없음\n") and not out.endswith("\n\n"))

    def test_cross_app_node_drawn_in_source_block(self):
        fm = fmap([node("A-001", "시작", "a", start=True), node("H-001", "홈", "h")],
                  [Edge(EXTERNAL, "A-001", ("실행",)), Edge("A-001", "H-001", ("로그인",)),
                   Edge("H-001", EXTERNAL, ("종료",))],
                  retired=[("X-001", "옛", "a")])
        out = map_cmd.body(fm, ["a", "h"])
        a_block = out[out.index("## a\n"):out.index("## h\n")]
        h_block = out[out.index("## h\n"):out.index("## 알림")]
        self.assertIn('n_H_001["H-001 홈 · h"]', a_block)
        self.assertIn("class n_H_001 other", a_block)
        self.assertIn("  ext((앱 밖))\n", a_block)
        self.assertNotIn("n_A_001[", h_block.split("### 흐름")[1])
        self.assertIn("n_H_001 -->|\"종료\"| ext", h_block)
        self.assertIn("- X-001 옛 (a)", out)
        # 빠진 화면과 등록부에 없는 화면으로 가는 전이도 이름표가 있는 노드로 그린다
        out = map_cmd.body(fmap([node("A-001")], [Edge("A-001", "X-001", ()), Edge("A-001", "Y-001", ())],
                                retired=[("X-001", "옛", "a")]), ["a"])
        self.assertIn('n_X_001["X-001 옛 · a"]', out)
        self.assertIn('n_Y_001["Y-001"]', out)
        for cd in map_cmd.CLASS_DEFS:
            self.assertIn(cd, a_block)

    def test_apps_order(self):
        fm = fmap([node("A-001", app="z"), node("B-001", app="m"), node("C-001", app="b")])
        heads = [ln for ln in map_cmd.body(fm, ["z", "q"]).splitlines() if ln.startswith("## ")]
        self.assertEqual(heads[:4], ["## z", "## q", "## b", "## m"])

    def test_links_outside_fence(self):
        fm = self.example
        text = map_cmd.page(map_cmd.body(fm, ["sample"]), D2, None)
        self.assertTrue(any("[[A-001-스플래시-기획-v0.0.1]]" in ln for ln in wiki.visible_lines(text)))

    def test_split_roundtrip(self):
        b = map_cmd.body(self.example, ["sample"])
        self.assertEqual(map_cmd.split(map_cmd.page(b, D2, None)), ({"tags": ["screen-map"], "updated": D2}, map_cmd.MAP_VERSION, b))

    def test_split_malformed(self):
        self.assertEqual(map_cmd.split("본문\n"), (None, None, "본문\n"))
        front, ver, rest = map_cmd.split("---\na: [\n---\n<!-- screen-spec-map 0.1.0 -->\n")
        self.assertEqual((front, ver, rest), (None, "0.1.0", "<!-- screen-spec-map 0.1.0 -->\n"))
        self.assertEqual(map_cmd.split("---\nno close\n")[0], None)


if __name__ == "__main__":
    unittest.main()
