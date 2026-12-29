"""brainstorm 스킬이 코드·저장 규칙·시나리오와 맞아야 하는 값. 문장은 검사하지 않는다.

모든 스킬에 공통인 명령·경로·절 제목 검사는 test_skill_structure.py에 있다.
"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN / "scripts"))
from screen_spec import draft_progress, save_cmd  # noqa: E402
from screen_spec.model.schema import SCHEMA_VERSION  # noqa: E402

SKILL_DIR = PLUGIN / "skills" / "brainstorm"
SKILL = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
# 모드별 절차를 담은 참고 파일(#57). SKILL.md가 그 모드일 때만 읽게 한다.
REFS = {n: (SKILL_DIR / n).read_text(encoding="utf-8") for n in ("revise.md", "abandon.md")}
ALL = "\n".join([SKILL, *REFS.values()])


def examples() -> list[str]:
    return re.findall(r"<example>(.*?)</example>", SKILL, re.S)


class BrainstormSkillTest(unittest.TestCase):
    def test_reference_files_linked(self):
        for name in REFS:
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/skills/brainstorm/" + name, SKILL)

    def test_example_messages_follow_rules(self):
        # 예시의 어시스턴트 메시지는 물음이 하나이고, 선택지 끝 두 번호는 count_mixed.py의 TAIL과 같다
        lists = 0
        for e in examples():
            for msg in re.findall(r"어시스턴트:(.*?)(?=\n사용자:|\n처리:|\Z)", e, re.S):
                self.assertEqual(msg.count("?"), 1, msg)
                nums = re.findall(r"(?m)^(\d+)\. (.+)$", msg)
                if not nums:
                    continue
                lists += 1
                self.assertEqual([int(n) for n, _ in nums], list(range(1, len(nums) + 1)))
                self.assertEqual([s for _, s in nums[-2:]], ["미확정", "직접 입력"])
                self.assertGreaterEqual(len(nums), 4)
        self.assertGreater(lists, 0)

    def test_scenario_answers_not_leaked(self):
        # 스킬 글에 시나리오의 답이 있으면 시나리오가 스킬을 재지 못한다(사례 1~8, 사례 9 #93)
        for e in examples():
            self.assertNotRegex(e, "스플래시|로그인|A-001")
        self.assertNotRegex(ALL, "할 일 (목록|상세)|할-일|삭제 확인|정렬")

    def test_required_commands(self):
        for cmd in ("draft progress", "draft bump", "draft check", "save"):
            with self.subTest(cmd=cmd):
                self.assertIn(f"`screen-spec {cmd} <초안 폴더>`", SKILL)
        self.assertIn("`screen-spec save <초안 폴더> --check`", SKILL)

    def test_after_save_order(self):
        # map을 lint보다 먼저 돌려야 낡은 지도(SM-04)가 남지 않는다
        i = SKILL.index("screen-spec save <초안 폴더>`")  # --check 없는 호출
        order = [SKILL.index(s, i) for s in ("ingest", "screen-spec render", "screen-spec map", "screen-spec lint")]
        self.assertEqual(order, sorted(order))

    def test_schema_version_is_current(self):
        self.assertIn(f'schema_version: "{SCHEMA_VERSION}"', SKILL)

    def test_overlay_vocabulary(self):
        # 겹쳐 뜨는 요소를 적는 키(#93)는 화면 모델 문서의 것이다
        model = (PLUGIN / "docs" / "screen-model.md").read_text(encoding="utf-8")
        for key in ("overlay", "blocks_behind", "close_on_outside", "bottom-sheet", "disabled_in"):
            with self.subTest(key=key):
                self.assertIn(key, SKILL)
                self.assertIn(key, model)

    def test_progress_vocabulary(self):
        for word in ("progress_version", "registered", "asked", "note", *draft_progress.STATUSES):
            with self.subTest(word=word):
                self.assertIn(word, SKILL)

    def test_save_delete_failure_message(self):
        # save가 저장 뒤 초안을 못 지웠을 때 내는 문구로 스킬이 분기한다. 문구가 다르면 이미 저장한 것을 다시 저장하려 한다
        message = "raw/에는 저장됐다"
        self.assertIn(message, SKILL)
        self.assertIn(message, Path(save_cmd.__file__).read_text(encoding="utf-8"))

    def test_abandon_commands(self):
        # 위키 루트가 git 저장소의 하위 폴더여도 등록부를 찾도록 ./로 위키 루트 기준 경로를 준다
        self.assertIn("git show HEAD:./screen-ids.yaml", REFS["abandon.md"])
        self.assertNotIn("git show HEAD:screen-ids.yaml", REFS["abandon.md"])
        self.assertIn("rm -r drafts/<앱>/<화면ID>_<화면이름>", REFS["abandon.md"])

    def test_raw_written_only_by_save(self):
        self.assertNotRegex(ALL, r"(?m)^\s*(cp|mv|rm)\b.*raw/")


if __name__ == "__main__":
    unittest.main()
