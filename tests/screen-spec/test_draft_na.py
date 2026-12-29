"""DC-00·DC-01·DC-02: progress.yaml에서 na로 닫은 범주의 "해당 없음" 표기와 이유 (draft check)."""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lintcase import lint_lines, make_repo  # noqa: E402
from screen_spec import draft_cmd, draft_na, save_cmd  # noqa: E402
from test_draft_check import H_DIR, H_DOC, H_MODEL, H_STEM, MAP_FIXTURE, one  # noqa: E402

RAW = H_DIR.replace("drafts/", "raw/", 1)
NEXT = H_STEM.replace("v0.0.1", "v0.0.2")
LOCAL = """checklist_version: 1
categories:
  - {id: local-share, name: 공유, hints: [공유하는가], record: [확정 스펙]}
  - {id: local-old, name: 옛 범주, hints: [쓰는가], record: [확정 스펙], retired: true}
"""


def doc(spec="", rows=None, tbd=""):
    """H_DOC에 확정 스펙 줄을 더하고, 상태 표 행의 내용 칸(rows)과 미확정 사항(tbd)을 바꾼다."""
    text = one(H_DOC, "  - 이유: 이웃 연결 검사에 필요한 연결만 갖춘다.\n",
               "  - 이유: 이웃 연결 검사에 필요한 연결만 갖춘다.\n" + (spec + "\n" if spec else ""))
    out = []
    for line in text.split("\n"):
        label = line.split(" | ")[0].lstrip("| ")
        if rows and label in rows and line.startswith("| "):
            line = f"| {label} | {rows[label]} | | |"
        out.append(line)
    text = "\n".join(out)
    return text.replace("## 미확정 사항\n\n없음\n", f"## 미확정 사항\n\n{tbd}\n") if tbd else text


def progress(statuses):
    items = "".join(f"  - {{id: {i}, status: {s}, note: 답}}\n" for i, s in statuses.items())
    return ("progress_version: 1\nmode: new\nscreen: H-001\nparent: none\n"
            "input: {name: 홈, action: 보여 준다, entry: [], next: []}\n"
            f"checklist:\n{items}asked: ''\nregistered: []\n")


def bumped(text):
    return text.replace("version: v0.0.1", "version: v0.0.2").replace(H_STEM, NEXT)


class NaCase(unittest.TestCase):
    def repo(self, text, statuses=None, parent=None, extra=None):
        tmp = tempfile.mkdtemp(prefix="ss-na-")
        self.addCleanup(shutil.rmtree, tmp, True)
        if parent is None:
            edits = {H_DIR + H_STEM + ".md": text, H_DIR + H_STEM + ".screen.yaml": H_MODEL}
        else:
            edits = {RAW + H_STEM + ".md": parent, RAW + H_STEM + ".screen.yaml": H_MODEL,
                     H_DIR + NEXT + ".md": bumped(text), H_DIR + NEXT + ".screen.yaml": bumped(H_MODEL)}
        if statuses is not None:
            edits[H_DIR + "progress.yaml"] = statuses if isinstance(statuses, str) else progress(statuses)
        self.root, _ = make_repo(tmp, {**edits, **(extra or {})}, git=False, map=False, src=MAP_FIXTURE)
        return self.root

    def run_na(self, text, statuses=None, parent=None, extra=None):
        """draft check의 DC 줄 [(ID, 수준)]. 종료 코드는 self.code, 메시지는 self.text."""
        self.repo(text, statuses, parent, extra)
        out, self.code = draft_cmd.check(self.root, H_DIR)
        lines = [line.split("\t") for line in out if line.startswith("DC-")]
        self.paths = {line[2] for line in lines}
        self.text = "\n".join(line[3] for line in lines)
        return [(line[0], line[1]) for line in lines]

    def test_spec_line_forms(self):
        for spec in ("- 키보드: 해당 없음. 이유: 받을 값이 없다",
                     "- 해당 없음(키보드): 받을 값이 없다. 이유: 보기만 한다",
                     "- 키보드: 쓰지 않는다 (해당 없음)\n  - 이유: 보기만 한다",
                     "- 해당 없는 범주\n  - **키보드**: 해당 없음. 이유: 보기만 한다"):
            with self.subTest(spec=spec):
                self.assertEqual(self.run_na(doc(spec), {"keyboard": "na"}), [])
                self.assertEqual(self.code, 0)
        for spec in ("- 해당 없음(키보드): 입력 칸이 없다", "- 키보드: 해당 없음. 이유: 미확정",
                     "- 키보드: 해당 없음. 이유: 이유 미확정", "- 키보드: 해당 없음. 이유:"):
            with self.subTest(spec=spec):
                self.assertEqual(self.run_na(doc(spec), {"keyboard": "na"}), [("DC-02", "오류")])
                self.assertEqual((self.code, self.paths), (1, {H_DIR + H_STEM + ".md"}))
                self.assertIn("키보드(keyboard)", self.text)

    def test_undecided_is_not_a_reason(self):
        for why in ("미확정(사용자가 정하지 못함)", "미확정 (나중에)", "미확정이다", "미확정, 나중에 정한다", "(미확정)",
                    '"미확정"', "**미확정**", "미확정 - 나중", "\n  - 미확정", "\n  - 이유 미확정."):
            with self.subTest(why=why):
                self.assertEqual(self.run_na(doc(f"- 키보드: 해당 없음. 이유: {why}"), {"keyboard": "na"}),
                                 [("DC-02", "오류")])
        self.assertEqual(self.run_na(doc(rows={"권한 거부": "해당 없음 | 이유: 미확정<br>나중"}), {"permission": "na"}),
                         [("DC-02", "오류")])
        for why in ("미확정 화면이라 입력을 받지 않는다", "\n  - 입력 칸이 없다", "(기획) 입력 칸이 없다"):
            with self.subTest(why=why):
                self.assertEqual(self.run_na(doc(f"- 키보드: 해당 없음. 이유: {why}"), {"keyboard": "na"}), [])

    def test_suggested_tbd_line_passes(self):
        # 메시지가 알려 준 줄을 그대로 붙이면 통과한다
        bare = "해당 없음 | 쓰지 않는다"
        rows = {label: bare for label in ("로딩", "빈", "부분 성공", "에러(사용자가 해결 가능)",
                                          "에러(사용자가 해결 불가)", "오프라인", "권한 거부")}
        cats = draft_na.load_categories(Path(tempfile.gettempdir()))
        spec = "\n".join(f"- {c.name}: 해당 없음" for c in cats.values() if not c.na_states)
        statuses = dict.fromkeys(cats, "na")
        found = self.run_na(doc(spec, rows=rows), statuses)
        self.assertEqual(found, [("DC-02", "오류")] * sum(len(c.na_states) or 1 for c in cats.values()))
        lines = re.findall(r"`(- [^`]*: 이유 미확정)`", self.text)
        self.assertEqual(len(set(lines)), len(found))
        self.assertEqual(self.run_na(doc(spec, rows=rows, tbd="\n".join(lines)), statuses), [])

    def test_reason_belongs_to_its_item(self):
        # 다음 항목이나 이웃 하위 항목의 이유를 끌어 쓰지 않는다
        spec = "- 묶음\n  - 키보드: 해당 없음\n  - 다크 모드: 해당 없음. 이유: 색이 하나다"
        self.assertEqual(self.run_na(doc(spec), {"keyboard": "na", "dark-mode": "na"}), [("DC-02", "오류")])
        self.assertIn("키보드(keyboard)", self.text)

    def test_tbd_line_forms(self):
        spec = "- 해당 없음(키보드): 입력 칸이 없다"
        for tbd in ("- 키보드: 해당 없음: 이유 미확정", "- 해당 없음(키보드): 이유 미확정",
                    "- 키보드: 이유 미확정", "- 키보드 해당 없음: 이유 미확정", "- 입력 칸이 없다: 이유 미확정",
                    "- 해당 없음(키보드): 입력 칸이 없다: 이유 미확정"):
            with self.subTest(tbd=tbd):
                self.assertEqual(self.run_na(doc(spec, tbd=tbd), {"keyboard": "na"}), [])
        for tbd in ("- 다크 모드: 이유 미확정", "- 키보드 단축키: 이유 미확정", "- 키보드 단축키 해당 없음: 이유 미확정",
                    "- 키보드: 입력 칸이 있는지"):
            with self.subTest(tbd=tbd):
                self.assertEqual(self.run_na(doc(spec, tbd=tbd), {"keyboard": "na"}), [("DC-02", "오류")])

    def test_missing_mark(self):
        for spec in ("", "- 키보드: 입력 칸이 없다", "- 키보드 단축키: 해당 없음. 이유: 없다"):
            with self.subTest(spec=spec):
                self.assertEqual(self.run_na(doc(spec), {"keyboard": "na"}), [("DC-01", "오류")])

    def test_state_rows(self):
        ok = "해당 없음 | 이유: 보여 줄 목록이 없다"
        self.assertEqual(self.run_na(doc(rows={"빈": ok, "부분 성공": ok}), {"empty": "na"}), [])
        self.assertEqual(self.run_na(doc(rows={"빈": ok}), {"empty": "na"}), [("DC-02", "오류")])
        self.assertIn("부분 성공", self.text)
        self.assertEqual(self.run_na(doc(rows={"빈": ok, "부분 성공": "미확정 |"}, tbd="- 부분 성공"), {"empty": "na"}), [])
        self.assertEqual(self.run_na(doc(), {"error-offline": "na"}), [("DC-02", "오류")] * 3)
        self.assertEqual(self.run_na(doc(rows={"권한 거부": "미확정 |"}, tbd="- 권한 거부"), {"permission": "na"}),
                         [("DC-01", "오류")])
        for tbd in ("- 권한 거부: 이유 미확정", "- 권한 거부 해당 없음: 이유 미확정", "- 권한: 해당 없음: 이유 미확정",
                    "- 기기 권한을 요청하지 않는다: 이유 미확정"):
            with self.subTest(tbd=tbd):
                self.assertEqual(self.run_na(doc(tbd=tbd), {"permission": "na"}), [])

    def test_only_na_checked(self):
        self.assertEqual(self.run_na(doc(), {"keyboard": "closed", "dark-mode": "undecided", "empty": "open"}), [])

    def test_retired_and_local(self):
        extra = {"screen-spec.checklist.local.yaml": LOCAL}
        for cid, name in (("local-share", "공유"), ("local-old", "옛 범주")):
            with self.subTest(cid=cid):
                self.assertEqual(self.run_na(doc(f"- {name}: 해당 없음. 이유: 쓰지 않는다"), {cid: "na"}, extra=extra), [])
                self.assertEqual(self.run_na(doc(), {cid: "na"}, extra=extra), [("DC-01", "오류")])

    def test_unknown_category_warns(self):
        for extra in ({}, {"screen-spec.checklist.local.yaml": "categories: ["},
                      {"screen-spec.checklist.local.yaml": "categories: [1, {id: [x]}]\n"}):
            with self.subTest(extra=extra):
                self.assertEqual(self.run_na(doc(), {"local-share": "na"}, extra=extra), [("DC-00", "경고")])
                self.assertEqual((self.code, self.paths), (0, {H_DIR + "progress.yaml"}))
                self.assertIn("local-share", self.text)

    def test_unreadable_progress_warns(self):
        for text in ("a: [", "- 1\n", "step: 9\n", "progress_version: 2\nchecklist: []\n",
                     "progress_version: 1\nchecklist: 3\n"):
            with self.subTest(text=text):
                self.assertEqual(self.run_na(doc(), text), [("DC-00", "경고")])
                self.assertEqual(self.code, 0)

    def test_odd_items_skipped(self):
        # 항목 형식은 draft progress가 본다. 읽을 수 있는 na 범주는 그래도 검사한다
        text = "progress_version: 1\nchecklist: [1, {id: [x], status: na}, {id: keyboard, status: na}]\n"
        self.assertEqual(self.run_na(doc(), text), [("DC-01", "오류")])

    def test_no_progress(self):
        self.assertEqual(self.run_na(doc()), [])

    def test_revision(self):
        bare = "- 키보드: 해당 없음. 입력 칸이 없다"
        na, tbd = {"keyboard": "na"}, "- 키보드: 해당 없음: 이유 미확정"
        cases = ((doc(bare), doc(bare), "경고"),                              # 부모에도 이유가 없었다
                 (doc(bare), doc(bare + "고 정했다"), "오류"),                  # 이번에 고친 줄
                 (doc(bare, tbd=tbd), doc(bare), "오류"))                     # 부모의 이유 미확정을 지웠다
        for parent, text, level in cases:
            with self.subTest(level=level, text=text[-80:]):
                self.assertEqual(self.run_na(text, na, parent=parent), [("DC-02", level)])
        self.assertEqual(self.run_na(doc(bare, tbd=tbd), na, parent=doc(bare, tbd=tbd)), [])
        self.assertEqual(self.run_na(doc(), {"permission": "na"}, parent=doc()), [("DC-02", "경고")])
        self.assertEqual(self.run_na(doc(rows={"권한 거부": "해당 없음 | 권한이 없다"}), {"permission": "na"}, parent=doc()),
                         [("DC-02", "오류")])
        self.assertEqual(self.run_na(doc(), na, parent=doc()), [("DC-01", "오류")])

    def test_broken_sections_left_to_lint(self):
        # 섹션이나 표가 없으면 SS-12·SS-17이 보고한다. DC 줄을 겹쳐 내지 않는다
        text = one(H_DOC, "## 확정 스펙", "## 스펙").replace("| 상태 | 상태 ID |", "| 상태 | ID |")
        self.assertEqual(self.run_na(text, {"keyboard": "na", "permission": "na"}), [])
        self.assertEqual(self.code, 1)

    def test_saved_doc_not_reported(self):
        root = self.repo(doc("- 해당 없음(키보드): 입력 칸이 없다"), {"keyboard": "na"},
                         parent=doc("- 해당 없음(키보드): 입력 칸이 없다"))
        self.assertFalse([line for line in lint_lines(root, None)[1] if line[0].startswith("DC-")])

    def test_save_blocked(self):
        root = self.repo(doc("- 해당 없음(키보드): 입력 칸이 없다"), {"keyboard": "na"})
        out, code = save_cmd.save(root, H_DIR)
        self.assertEqual(code, 1)
        self.assertTrue([line for line in out if line.startswith("DC-02\t오류\t")], out)
        self.assertFalse((root / RAW).exists())


class BulletsTest(unittest.TestCase):
    def test_nested_and_fenced(self):
        body = "글\n- 가\n  - 나\n    이어짐\n  - 다\n```\n- 펜스\n```\n* 라\n\n  라의 둘째 문단\n끝"
        self.assertEqual(draft_na.bullets(body), [
            "가\n- 나\n이어짐\n- 다", "나\n이어짐", "다", "라\n라의 둘째 문단"])


if __name__ == "__main__":
    unittest.main()
