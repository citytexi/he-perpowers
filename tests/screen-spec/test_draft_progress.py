"""screen-spec draft progress: 진행 기록 progress.yaml이 YAML로 읽히고 형식(storage-rules.md "진행 기록")에 맞는지."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
from lintcase import CLI  # noqa: E402
from screen_spec import draft_progress, yamlio  # noqa: E402

ENV = dict(os.environ, **lintcase.GIT_ISOLATION)
D = "drafts/sample/A-001_스플래시/"
P = D + "progress.yaml"

GOOD = """\
progress_version: 1
mode: new
screen: A-001
parent: none
input:
  name: 스플래시
  action: 로고를 보여 주고 로그인 상태를 확인한다
  entry: [{when: 앱 아이콘으로 실행, from: [external]}]
  next: [{when: 로그인됨, to: [H-001]}, {when: 로그인 안 됨, to: [A-002]}]
checklist:
  - id: data-loading
    status: closed
    note: 토큰·버전 확인. 애니메이션과 동시에 시작
  - id: dark-mode
    status: na
    note: 로고 하나뿐이고 배경색은 시스템을 따른다
  - id: timing
    status: open
    note:
asked: 데이터가 먼저 받아와져도 3.5초를 유지하나요?
registered: [A-001]
"""


class DraftProgressCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="ss-progress-"))
        self.addCleanup(shutil.rmtree, self.root, True)

    def write(self, text, rel=P):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run_cmd(self, arg=D):
        return draft_progress.run(self.root, arg)[::-1]

    def run_cli(self, arg=D):
        res = subprocess.run(CLI + ["draft", "progress", arg, "--root", str(self.root)],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, check=False)
        self.assertEqual(res.stderr, "")
        return res.returncode, res.stdout.splitlines()

    def errors(self, text):
        self.write(text)
        code, out = self.run_cmd()
        self.assertEqual(code, 1, out)
        return out

    def assert_error(self, text, *needles):
        out = self.errors(text)
        for line in out:
            self.assertRegex(line, r"^(오류|경고)\t")
        joined = "\n".join(out)
        for needle in needles:
            self.assertIn(needle, joined)
        return out

    def test_good_and_cli(self):
        self.write(GOOD)
        self.assertEqual(self.run_cmd(), (0, ["통과"]))
        self.assertEqual(self.run_cli(), (0, ["통과"]))
        self.write("- 1\n")
        self.assertEqual(self.run_cli(), (1, ["오류\t" + P + "\t최상위가 매핑이 아니다"]))

    def test_good_storage_rules_example(self):
        rules = (lintcase.PLUGIN / "docs" / "storage-rules.md").read_text(encoding="utf-8")
        body = rules[rules.index("### 진행 기록"):]
        block = body[body.index("```yaml\n") + 8:body.index("```", body.index("```yaml\n") + 8)]
        self.write(block)
        self.assertEqual(self.run_cmd(), (0, ["통과"]))
        checklist = yamlio.load_text_strict((lintcase.PLUGIN / "docs" / "checklist.yaml").read_text(encoding="utf-8"))
        self.assertLessEqual({c["id"] for c in yamlio.load_text_strict(block)["checklist"]},
                             {c["id"] for c in checklist["categories"]})

    def test_good_revise_and_no_trailing_slash(self):
        self.write(GOOD.replace("mode: new", "mode: revise").replace("parent: none", "parent: v0.1.0")
                   .replace("registered: [A-001]", "registered: []"))
        self.assertEqual(self.run_cmd(D.rstrip("/")), (0, ["통과"]))

    def test_good_asked_empty_and_unknown_checklist_id(self):
        # 재개는 지금 체크리스트에 없는 ID를 지우지 않고 남긴다(SKILL.md 새 기획 1)
        self.write(GOOD.replace("id: dark-mode", "id: retired-category")
                   .replace("asked: 데이터가 먼저 받아와져도 3.5초를 유지하나요?", "asked:"))
        self.assertEqual(self.run_cmd(), (0, ["통과"]))

    def test_broken_yaml_missing_space_after_colon(self):
        # #52 17회차 사례 4: `note:"…"`
        out = self.errors(GOOD.replace("note: 토큰·버전 확인. 애니메이션과 동시에 시작",
                                       'note:"토큰·버전 확인"'))
        self.assertEqual(len(out), 1, out)
        # 원인 행(13행 note)과 PyYAML이 알아챈 행(14행)을 함께 적는다
        self.assertRegex(out[0], r"^오류\t" + P + r"\tYAML로 읽지 못했다\(13~14행\): ")

    def test_duplicate_key(self):
        out = self.errors(GOOD.replace("asked:", "mode: new\nasked:"))
        self.assertEqual(len(out), 1, out)
        self.assertIn("YAML로 읽지 못했다", out[0])
        self.assertIn("중복 키", out[0])

    def test_missing_file(self):
        (self.root / D).mkdir(parents=True)
        self.assertEqual(self.run_cmd(), (1, ["오류\t" + P + "\t없다"]))

    def test_bad_folder_shape(self):
        self.write(GOOD, "drafts/sample/progress.yaml")
        code, out = self.run_cmd("drafts/sample/")
        self.assertEqual(code, 1)
        self.assertEqual(out, ["오류\tdrafts/sample/\tdrafts/<앱>/<화면ID>_<화면이름>/ 모양이 아니다"])

    def test_missing_folder(self):
        self.assertEqual(self.run_cmd(), (1, ["오류\t" + D + "\t초안 폴더가 없다"]))

    def test_unknown_progress_version_stops(self):
        out = self.errors(GOOD.replace("progress_version: 1", "progress_version: 2").replace("mode: new", "mode: x"))
        self.assertEqual(out, ["오류\t" + P + "\tprogress_version: 모르는 값 2. 이 플러그인은 1을 읽는다. "
                               "덮어쓰지 않는다"])

    def test_progress_version_missing_or_not_int(self):
        self.assert_error(GOOD.replace("progress_version: 1\n", ""), "progress_version: 없다")
        self.assert_error(GOOD.replace("progress_version: 1", 'progress_version: "1"'),
                          "progress_version: 모르는 값")
        self.assert_error(GOOD.replace("progress_version: 1", "progress_version: true"),
                          "progress_version: 모르는 값")

    def test_missing_keys(self):
        for key in ("mode", "screen", "parent", "input", "checklist", "asked", "registered"):
            with self.subTest(key=key):
                lines = GOOD.splitlines(keepends=True)
                start = next(i for i, ln in enumerate(lines) if ln.startswith(key + ":"))
                end = next((i for i in range(start + 1, len(lines)) if not lines[i].startswith((" ", "-"))),
                           len(lines))
                out = self.errors("".join(lines[:start] + lines[end:]))
                self.assertIn("오류\t" + P + "\t" + key + ": 없다", out)

    def test_unknown_status(self):
        out = self.assert_error(GOOD.replace("status: na", "status: done"),
                                "checklist[2].status: 모르는 값 'done'(open, closed, na, undecided 중 하나)")
        self.assertEqual(len(out), 1, out)

    def test_checklist_item_keys(self):
        self.assert_error(GOOD.replace("    note: 로고 하나뿐이고 배경색은 시스템을 따른다\n", ""),
                          "checklist[2].note: 없다")
        self.assert_error(GOOD.replace("  - id: dark-mode\n    status: na", "  - status: na"),
                          "checklist[2].id: 없다")
        self.assert_error(GOOD.replace("id: dark-mode", "id: 3"), "checklist[2].id: 문자열이 아니다")
        self.assert_error(GOOD.replace("note: 로고 하나뿐이고 배경색은 시스템을 따른다", "note: [a]"),
                          "checklist[2].note: 문자열이 아니다")
        self.assert_error(GOOD.replace("  - id: timing\n    status: open\n    note:\n", "  - timing\n"),
                          "checklist[3]: 매핑이 아니다")

    def test_duplicate_checklist_id(self):
        self.assert_error(GOOD.replace("id: dark-mode", "id: data-loading"),
                          "checklist[2].id: 'data-loading' 중복. checklist[1]에 먼저 있다")

    def test_checklist_not_list(self):
        self.assert_error(GOOD.replace("checklist:\n", "checklist: x\nold:\n"), "checklist: 목록이 아니다")

    def test_mode_screen_parent(self):
        self.assert_error(GOOD.replace("mode: new", "mode: edit"), "mode: 모르는 값 'edit'(new, revise 중 하나)")
        self.assert_error(GOOD.replace("screen: A-001", "screen: A-002"),
                          "screen: 초안 폴더의 화면 ID와 다르다(screen 'A-002', 폴더 A-001)")
        self.assert_error(GOOD.replace("parent: none", "parent: v0.1.0"),
                          "parent: mode new는 none이어야 한다")
        self.assert_error(GOOD.replace("mode: new", "mode: revise"),
                          "parent: mode revise는 부모 버전(vX.Y.Z)이어야 한다")

    def test_input(self):
        self.assert_error(GOOD.replace("  name: 스플래시\n", ""), "input.name: 없다")
        self.assert_error(GOOD.replace("  action: 로고를 보여 주고 로그인 상태를 확인한다", "  action: [x]"),
                          "input.action: 문자열이 아니다")
        self.assert_error(GOOD.replace("  entry: [{when: 앱 아이콘으로 실행, from: [external]}]", "  entry: 없다"),
                          "input.entry: 목록이 아니다")
        self.assert_error(GOOD.replace("input:\n  name", "input: x\nold:\n  name"), "input: 매핑이 아니다")

    def test_asked_and_registered(self):
        self.assert_error(GOOD.replace("asked: 데이터가 먼저 받아와져도 3.5초를 유지하나요?", "asked: [x]"),
                          "asked: 문자열이 아니다")
        self.assert_error(GOOD.replace("registered: [A-001]", "registered: A-001"),
                          "registered: 목록이 아니다")
        self.assert_error(GOOD.replace("registered: [A-001]", "registered: [1]"),
                          "registered[1]: 문자열이 아니다")

    def test_unknown_top_key_warns(self):
        self.write(GOOD + "extra: 1\n")
        self.assertEqual(self.run_cmd(), (0, ["경고\t" + P + "\textra: 모르는 키다"]))

    def test_alias_rejected(self):
        self.assert_error(GOOD.replace("registered: [A-001]", "registered: &r [A-001]\nx: *r"), "YAML로 읽지 못했다")

    def test_reports_all_errors_without_writing(self):
        text = GOOD.replace("mode: new", "mode: x").replace("status: na", "status: y")
        self.assertEqual(len(self.errors(text)), 2)
        self.assertEqual((self.root / P).read_text(encoding="utf-8"), text)
        self.assertEqual(list((self.root / D).iterdir()), [self.root / P])


if __name__ == "__main__":
    unittest.main()
