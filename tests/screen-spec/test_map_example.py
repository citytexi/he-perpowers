"""화면 지도 완료 조건 예제 앱. 모든 알림 사례를 담은 대상 저장소 fixture의 그래프·알림·lint·페이지를 고정한다.

실행: python3 -m unittest discover -s tests/screen-spec -k map_example
"""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from screen_spec import map_cmd  # noqa: E402
from screen_spec.lint import core  # noqa: E402
from screen_spec.model import flowmap  # noqa: E402
from screen_spec.model.flowmap import CURRENT, PENDING, UNPLANNED  # noqa: E402

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures" / "screen-map"
SNAPSHOT = HERE / "snapshots" / "map-fixture.md"
WARN, ERR = "경고", "오류"


def model(sid, app, name):
    folder = f"raw/{app}/{sid}_{name}/"
    return f"{folder}{sid}-{name}-기획-v0.0.1.screen.yaml"


A1, A2 = model("A-001", "shop", "스플래시"), model("A-002", "shop", "로그인")
P1, S2 = model("P-001", "shop", "프로필"), model("S-002", "shop", "알림-설정")
D1_DOC = "raw/shop/D-001_초안/D-001-초안-기획-v0.0.1.md"

# (화면 ID, 앱, 상태, 이유, 시작 화면)
NODES = [
    ("A-001", "shop", CURRENT, None, True),
    ("A-002", "shop", CURRENT, None, False),
    ("D-001", "shop", PENDING, "정리 전(sources 페이지 없음)", False),
    ("H-001", "shop", UNPLANNED, None, False),
    ("L-001", "shop", CURRENT, None, True),
    ("M-001", "shop", CURRENT, None, False),
    ("P-001", "shop", CURRENT, None, False),
    ("S-001", "shop", CURRENT, None, False),
    ("S-002", "shop", CURRENT, None, False),
    ("Z-001", "admin", CURRENT, None, True),
]
ALERTS = [
    ("SM-03", "A-001", "A-001 → M-001 → A-001"),
    ("SM-02", "A-002", "A-002 → S-001: 다음 화면에 없음"),
    ("SS-20", "A-002", "H-001: 기획 없음"),
    ("SM-01", "P-001", "고아"),
    ("SM-02", "S-002", "A-002 → S-002: 진입에 없음"),
]
# 지도의 알림과 같은 문장이 lint 경고로도 나오고, D-001의 sources 페이지 없음이 오류 하나다
LINT = Counter({
    ("SM-01", WARN, P1): 1,
    ("SM-02", WARN, A2): 1,
    ("SM-02", WARN, S2): 1,
    ("SM-03", WARN, A1): 1,
    ("SS-20", WARN, A2): 1,
    ("WK-06", ERR, D1_DOC): 1,
})


class MapExampleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.first = lintcase.make_repo(tmp.name, src=FIXTURE)
        self.fm = flowmap.build(core.build_context(self.root, None))

    def test_expected_graph(self):
        fm = self.fm
        self.assertEqual([(n.screen_id, n.app, n.status, n.reason, n.start) for n in fm.nodes], NODES)
        self.assertEqual(fm.retired, (("X-001", "옛-화면", "shop"),))
        self.assertEqual(fm.unknown, (("L-001", "화면 모델 0.1"),))
        self.assertEqual(fm.auto, {"A-001": ("A-002", "M-001"), "A-002": (), "M-001": ("A-001",),
                                   "P-001": (), "S-001": (), "S-002": (), "Z-001": ()})
        self.assertEqual(fm.entries["A-001"], frozenset({"M-001"}))
        self.assertEqual(fm.entries["S-001"], frozenset({"A-002", "S-002"}))
        self.assertEqual(fm.entries["S-002"], frozenset({"S-001"}))
        self.assertEqual(fm.entries["P-001"], frozenset())
        self.assertEqual([(e.src, e.dst) for e in fm.edges],
                         [("external", "A-001"), ("external", "L-001"), ("external", "Z-001"),
                          ("A-001", "A-002"), ("A-001", "M-001"), ("A-002", "H-001"), ("A-002", "S-002"),
                          ("M-001", "A-001"), ("S-001", "S-002"), ("S-002", "S-001")])

    def test_expected_alerts(self):
        self.assertEqual([(a.rule, a.screen_id, a.text) for a in self.fm.alerts], ALERTS)

    def test_user_action_cycle_not_alerted(self):
        # S-001 <-> S-002는 두 쪽 모두 by 전이로만 오가므로 자동 순환이 아니다
        self.assertEqual(self.fm.auto["S-001"], ())
        self.assertEqual(self.fm.auto["S-002"], ())
        self.assertIn(("S-002", "S-001"), [(e.src, e.dst) for e in self.fm.edges])
        self.assertFalse([a for a in self.fm.alerts if a.rule == "SM-03" and ("S-001" in a.text or "S-002" in a.text)])
        _, out = lintcase.lint(self.root, self.first, rules=("SM-03",))
        self.assertEqual(sum(out.values()), 1)   # A-001 순환 하나뿐이다

    def test_expected_lint(self):
        code, out = lintcase.lint(self.root, self.first, rules=None)
        self.assertEqual(out, LINT)
        self.assertEqual(code, 1)   # WK-06 오류 하나뿐이다. 다른 오류는 위 Counter에 없다
        self.assertEqual(Counter(k[1] for k in out.elements() if k[1] == ERR), Counter({ERR: 1}))

    def test_expected_lint_rule_filter(self):
        _, out = lintcase.lint(self.root, self.first, rules=("SM-", "SS-20"))
        self.assertEqual(out, Counter({k: v for k, v in LINT.items() if k[0] != "WK-06"}))

    def test_page_snapshot(self):
        self.assertTrue(SNAPSHOT.is_file(), f"스냅숏이 없다: {SNAPSHOT}")
        want = SNAPSHOT.read_text(encoding="utf-8")
        self.assertEqual((self.root / map_cmd.MAP_REL).read_text(encoding="utf-8"), want)
        self.assertEqual((FIXTURE / map_cmd.MAP_REL).read_text(encoding="utf-8"), want)   # 커밋된 지도도 같다


if __name__ == "__main__":
    unittest.main()
