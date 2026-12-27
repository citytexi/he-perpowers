"""brainstorm 스킬 테스트. 실행: python3 -m unittest discover -s tests/screen-spec"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
DOCS = PLUGIN / "docs"
SKILL_DIR = PLUGIN / "skills" / "brainstorm"
SKILL = SKILL_DIR / "SKILL.md"
# 모드별 절차를 담은 참고 파일(#57). SKILL.md가 그 모드일 때만 읽게 한다.
REFS = ("revise.md", "abandon.md")


def text() -> str:
    return SKILL.read_text(encoding="utf-8")


def ref(name: str) -> str:
    return (SKILL_DIR / name).read_text(encoding="utf-8")


def revise() -> str:
    return ref("revise.md")


def abandon() -> str:
    return ref("abandon.md")


def all_text() -> str:
    """SKILL.md와 참고 파일 전체. 규칙이 어느 파일에 있든 빠지지 않았는지 볼 때 쓴다."""
    return "\n".join([text()] + [ref(n) for n in REFS])


def check_step(t: str) -> str:
    return t[t.index("6. **검사한다.**"):t.index("7. **승인을 받는다.**")]


def overlay_rule_block() -> str:
    """겹쳐 뜨는 요소 규칙을 담은 글 전체. "표 칸과 모델 어휘"의 묶음과, 겹침을 말하는 다른 줄(참고 파일 포함)이다.

    묶음을 찾지 못하면 실패한다. 빈 글에서 누출 검사가 통과하지 않게 한다.
    """
    t = text()
    sec = t[t.index("### 표 칸과 모델 어휘"):t.index("### 개발자 메모")]
    m = re.search(r"(?m)^- [^\n]*`overlay`[^\n]*\n(?:  - [^\n]+\n)+", sec)
    if m is None or m.group(0).count("\n") < 5:
        raise AssertionError("\"표 칸과 모델 어휘\"에서 겹쳐 뜨는 요소 규칙 묶음을 찾지 못했다")
    others = [l for l in all_text().splitlines()
              if re.search(r"overlay|겹쳐|겹침|다이얼로그|바텀시트|토스트", l) and l not in m.group(0)]
    return m.group(0) + "\n".join(others)


def rev_steps(r: str) -> list[str]:
    return re.split(r"(?m)^(?=\d+\. )", r)


def refs(skill_text: str, doc: str) -> list[str]:
    """스킬이 `<doc>` "<제목>" 형식으로 인용한 절 제목 목록."""
    return re.findall(r"`" + re.escape(doc) + r'` "([^"]+)"', skill_text)


def missing(titles: list[str], doc_text: str) -> list[str]:
    """문서에 `##`~`####` 제목으로 없는 인용 제목."""
    return [t for t in titles
            if not re.search(r"^#{2,4} " + re.escape(t) + r"$", doc_text, re.M)]


def examples(t: str) -> list[str]:
    m = re.search(r"<examples>(.*?)</examples>", t, re.S)
    return re.findall(r"<example>(.*?)</example>", m.group(1), re.S) if m else []


class BrainstormSkillTest(unittest.TestCase):
    def test_purpose_first(self):
        t = text()
        self.assertEqual(re.findall(r"(?m)^## .+$", t)[0], "## 목적")
        purpose = t[t.index("## 목적"):t.index("\n## ", t.index("## 목적") + 1)]
        self.assertIn("정본", purpose)
        self.assertIn("사용자가 정한", purpose)

    def test_examples(self):
        ex = examples(text())
        self.assertEqual(text().count("<examples>"), 1)
        self.assertGreaterEqual(len(ex), 3)
        self.assertLessEqual(len(ex), 5)
        for e in ex:
            self.assertNotRegex(e, "스플래시|로그인|A-001")

    def test_examples_cover_failure_areas(self):
        # 시나리오 실패가 몰린 상태 표 칸과 개정 "그대로" 답을 예시가 다룬다(#57)
        ex = examples(text())
        self.assertTrue(any("상태 표 칸" in e and "자동 전이 칸" in e and "`미확정`" in e for e in ex))
        self.assertTrue(any("개정" in e and "그대로예요" in e and "부모 답을 그대로 둔 것으로 받는다" in e
                            and "되묻는다" in e for e in ex))

    def test_example_options_format(self):
        for e in examples(text()):
            for msg in re.findall(r"어시스턴트:(.*?)(?=\n사용자:|\n처리:|\Z)", e, re.S):
                nums = re.findall(r"(?m)^(\d+)\. (.+)$", msg)
                if not nums:
                    continue
                self.assertEqual([int(n) for n, _ in nums], list(range(1, len(nums) + 1)))
                self.assertEqual([s for _, s in nums[-2:]], ["미확정", "직접 입력"])
                self.assertGreaterEqual(len(nums), 4)

    def test_example_one_question(self):
        # 예시의 어시스턴트 메시지는 `어시스턴트:`로 시작하는 블록이고 물음표가 하나다
        for e in examples(text()):
            for msg in re.findall(r"어시스턴트:(.*?)(?=\n사용자:|\n처리:|\Z)", e, re.S):
                self.assertEqual(msg.count("?"), 1, msg)

    def test_reference_files(self):
        # 참고 파일은 있고, SKILL.md는 언제 읽는지 적고, 참고 파일은 다른 참고 파일을 가리키지 않는다(한 단계)
        t = text()
        for name in REFS:
            with self.subTest(ref=name):
                self.assertTrue((SKILL_DIR / name).is_file())
                self.assertIn("${CLAUDE_PLUGIN_ROOT}/skills/brainstorm/" + name, t)
                for other in REFS:
                    self.assertNotIn("skills/brainstorm/" + other, ref(name))
                self.assertNotRegex(ref(name), r"\b(MUST|CRITICAL|IMPORTANT)\b|반드시")
        rev = t[t.index("## 개정"):t.index("## 지키는 것")]
        self.assertIn("`mode: revise`", rev)
        self.assertIn("먼저 읽고", rev)
        self.assertIn("\"새 기획\" 5~10", rev)
        self.assertNotRegex(rev, r"(?m)^\d+\. ")       # 절차 본문은 revise.md에 있다
        ab = t[t.index("## 기획을 버릴 때"):t.index("## 개정")]
        self.assertIn("그만두면", ab)
        self.assertNotIn("git show", ab)
        new1 = t[t.index("1. **이어서 할지 본다.**"):t.index("2. **입력을 받는다.**")]
        self.assertIn("`mode: revise`면 잇기 전에", new1)
        self.assertLess(len(t.splitlines()), 500)

    def test_revise_steps_kept(self):
        heads = [s.split(" ", 1)[0] for s in rev_steps(revise()) if re.match(r"\d+\. ", s)]
        self.assertEqual(heads, [f"{n}." for n in range(1, 8)])

    def test_step6_numbered(self):
        # 새 기획 6의 검사는 번호 목록이고 차례는 이유 → 없음 칸 → 부모 미확정 → na 표기 → 개정 이유 → 겹쳐 뜨는 요소(#93) → bump·check(#57)
        s = check_step(text())
        subs = re.findall(r"(?m)^   (\d+)\. \*\*(.+?)\*\*", s)
        self.assertEqual([int(n) for n, _ in subs], list(range(1, 8)))
        self.assertEqual([h for _, h in subs],
                         ["이유.", "\"없음\" 칸.", "부모 미확정 사항.", "`na` 범주 표기.", "개정 이유.",
                          "겹쳐 뜨는 요소.", "bump와 check."])

    def test_new_meanings(self):
        t = text()
        for needle in ("`hints` 항목마다 답이 있어야",            # 바뀌는 뜻 1
                       "앞 답에 이미 들어 있으면 다시 묻지 않는다",
                       "부모 문서에 적힌 결정·`미확정`·해당 없음도 그 `hints`의 답으로 친다",
                       "결정이 둘 이상이면 결정마다 따로 적",        # 2
                       "개정 이력 `내용` 칸에 `이유 미확정`",         # 3
                       "`data-loading`, `error-offline`, `empty`, `permission`",  # 4
                       "글자 그대로",                              # 6
                       "결정 하나에 선택지 하나",                    # 7
                       "표기법은 묻지 않는다",                       # 8
                       "특정 조건으로 좁히지 않고 묻는다",            # 9
                       "사용자가 없다고 할 때까지 이어 묻는다",
                       "다음 메시지에서 다른 진입(다음 화면이면 다른 다음 화면)이 있는지 따로 묻는다",   # 9
                       "진입은 사용자가 \"없다\"고 답한 뒤에 다음 화면으로 넘어간다",
                       "이유를 물은 뒤에도 3을 건너뛰지 않는다",
                       "이미 닫힌 범주(`progress.yaml`, `raw/` 문서)는 다시 열지 않는다",  # 1
                       "해당 여부가 `미확정`이면 범주를 `undecided`로 닫고, 그 범주에 대응하는 상태 표 행의 상태 ID 칸에 `미확정`을 적고",  # 4
                       "화면 ID를 끼워 넣거나 어미를 바꾸지 않는다",   # 6
                       "다듬은 문장을 다음 메시지에서 보여 주고"):
            with self.subTest(needle=needle):
                self.assertIn(needle, t)
        self.assertNotIn("답이 대충이면 그 범주를 파고든다", t)        # 5

    def test_frontmatter(self):
        m = re.match(r"---\n(.*?)\n---\n", text(), re.S)
        self.assertIsNotNone(m)
        self.assertRegex(m.group(1), r"(?m)^name: brainstorm$")
        self.assertRegex(m.group(1), r"(?m)^description: Use when the user wants to plan a new screen")
        for kw in ("화면 기획", "브레인스토밍", "개정", "기획 이어서"):
            self.assertIn(kw, m.group(1))

    def test_reads_docs(self):
        for doc in ("storage-rules.md", "screen-model.md", "checklist.yaml", "install.md"):
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/docs/" + doc, text())

    def test_section_refs_exist(self):
        for doc in ("storage-rules.md", "install.md"):
            found = refs(all_text(), doc)
            self.assertTrue(found, doc)
            self.assertEqual(missing(found, (DOCS / doc).read_text(encoding="utf-8")), [])

    def test_section_refs_detect_missing(self):
        self.assertEqual(missing(refs('`install.md` "없는 절"', "install.md"), "## 저장 (save)\n"),
                         ["없는 절"])

    def test_commands(self):
        for cmd in ("screen-spec draft bump", "screen-spec draft check", "screen-spec draft progress", "--check",
                    "screen-spec save", "screen-spec render", "screen-spec map", "screen-spec lint"):
            self.assertIn(cmd, text())

    def test_after_save_order(self):
        t = text()
        i = t.index("screen-spec save <초안 폴더>`")  # --check 없는 호출
        order = [t.index(s, i) for s in ("ingest", "screen-spec render", "screen-spec map",
                                         "screen-spec lint")]
        self.assertEqual(order, sorted(order))

    def test_invariants(self):
        for needle in ("한 번에 질문 하나", "답마다", "승인 전", "progress_version", "registered",
                       "HEAD", "SM-02", "자동으로 개정하지 않는다", "WK-00", "/screen-spec:init",
                       "screen-spec.checklist.local.yaml", "local-", "로컬 범주 없이", "retired",
                       'schema_version: "0.3"', "그대로 보여 준다", "WK-01", "커밋하지 않는다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, all_text())

    def test_overlay_rules(self):
        # 겹쳐 뜨는 요소를 묻고 적기(#93)
        for needle in ("overlay", "blocks_behind", "close_on_outside", "bottom-sheet", "아래 상태",
                       "`visible_in`이 없는 요소에는 새로 만들지 않는다", "`disabled_in`"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text())
        block = overlay_rule_block()
        for needle in ("메시지를 나누어", "이미 답한 것은 다시 묻지 않는다", "사용자가 말한 경우에만",
                       "문구 없는 `text` 자식", "미확정 사항에 적는다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, block)
        for leak in ("할 일", "삭제 확인", "정렬"):  # 시나리오 9의 답
            with self.subTest(leak=leak):
                self.assertNotIn(leak, block)
        check = check_step(text())
        self.assertLess(check.index("`close_on_outside`"), check.index("screen-spec draft bump"))
        self.assertIn("overlay", revise())
        self.assertIn('`"0.3"`', revise())

    def test_reasons_come_from_user(self):
        t = text()
        self.assertIn("이유를 지어내지 않는다", t)
        self.assertIn("이유 미확정", t)
        self.assertIn("결정과 이유를 한 메시지에서 함께 묻지 않는다", t)
        self.assertIn("해당 없다는 답에 까닭이 없을 때만", t)

    def test_input_items_are_decisions(self):
        # 확정 스펙의 동작·진입·다음 화면도 결정이라 이유나 `이유 미확정`이 있어야 한다(#45). 이름은 아니다
        t = text()
        self.assertIn("확정 스펙에 적는 동작·진입·다음 화면도 결정이다", t)
        self.assertIn("이름은 화면을 가리키는 식별자라 결정으로 보지 않는다", t)
        self.assertIn("확정 스펙의 결정마다(동작·진입·다음 화면 포함)", t)
        self.assertIn("입력 항목의 답에 이유가 없으면 다음 메시지에서 그 이유를 묻는다", t)

    def test_decisions_come_from_user(self):
        t = text()
        self.assertIn("결정도 지어내지 않는다", t)
        self.assertIn("다르면 알려 주세요", t)
        self.assertIn("물음 하나로 끝난다", t)
        self.assertIn("승인 요청에 확인받지 않은 결정을 끼워 넣지 않는다", t)

    def test_choice_options(self):
        # 이유·동작 질문의 번호 선택지(#51)
        t = text()
        for needle in ("추천 예시를 2개 이상",
                       "`미확정`과 `직접 입력`은 늘 마지막 두 번호다",
                       "사용자가 고르기 전에는 초안·모델·`progress.yaml`에 적지 않는다",
                       "그 예시 문장을 사용자의 답으로 보고 바꾸지 않고 적는다",
                       "번호 없이 문장으로 답하면 직접 입력으로 받는다",
                       "`직접 입력` 번호만 고르면 다음 메시지에서",
                       "없는 번호",
                       "예·아니오 확인 질문에는 선택지를 붙이지 않는다"):
            self.assertIn(needle, t)
        self.assertGreaterEqual(all_text().count("\"질문하는 법\"의 \"선택지\""), 4)  # 새 기획 2·5, 개정 2·5
        self.assertGreaterEqual(revise().count("\"질문하는 법\"의 \"선택지\""), 2)

    def test_choice_options_round7_fixes(self):
        # 7회차에서 드러난 선택지 규칙 해석 문제(#51)
        t = text()
        self.assertIn("그 결정만 미확정 사항에 적고 범주의 나머지는 계속 묻는다", t)
        self.assertIn("범주를 통째로 정하지 못했을 때만", t)
        self.assertIn("이유를 묻는 질문에 문장으로 답하면 그 문장을 이유로 받는다", t)
        self.assertIn("결정을 묻는 선택지에는 이유를 섞지 않는다", t)
        self.assertNotIn("결정이면 미확정 사항에 적고, 범주는 `undecided`로 닫는다", t)

    def test_choice_options_no_reason_check(self):
        # 결정 선택지에 이유를 섞는 일 줄이기(#55)
        t = text()
        choice = t[t.index("### 선택지"):t.index("### 답을 받는 법")]
        todo = choice[:choice.index("적용 범위:")]
        self.assertLess(todo.index("결정을 묻는 선택지에는 이유를 섞지 않는다"), todo.index("형식:"))
        self.assertIn("결정 예시는 결정 문장 하나로 끝낸다", todo)
        self.assertIn("보내기 전에", todo)
        for w in ("해서", "라서", "니까", "때문", "므로", "위해", "려고"):
            self.assertIn(w, todo)
        # 점검 대상은 이유 질문을 뺀 모든 선택지 질문이다(#62)
        check = next(l for l in todo.splitlines() if "보내기 전에" in l)
        self.assertIn("이유 질문이 아닌, 선택지를 붙인 질문", check)
        for w in ("동작·진입·다음 화면", "해당 여부", "상태 표 칸", "되묻는 질문", "개정 2의 바꿀 내용",
                  "…어서·…아서", "방식을 말하는 말은 까닭 말이 아니다"):
            self.assertIn(w, check)
        na = t[t.index("### 해당 없음"):t.index("### 범주를 닫는 조건")]
        self.assertIn("\"없다\" 선택지에 까닭을 붙이지 않는다", na)
        ex2 = examples(t)[1]
        self.assertIn("까닭을 붙이지 않는다", ex2.split("어시스턴트:")[0])

    def test_choice_options_review_fixes(self):
        # 최종 리뷰 Important 1·2(#51)
        t = text()
        self.assertIn("범주가 해당하는지 묻는 질문도 범주의 결정이라 선택지를 붙인다", t)
        self.assertIn("모른다·정하지 못했다는 뜻의 문장은 `미확정`을 고른 것으로 본다", t)

    def test_prefix_comes_from_user(self):
        t = text()
        self.assertIn("접두사가 둘 이상이면", t)
        self.assertIn("접두사를 고르지 않는다", t)

    def test_undecided_cells_are_not_none(self):
        t = text()
        self.assertIn("사용자가 정하지 않은 칸은", t)
        self.assertIn("\"없음\"은 사용자가 없다고 말했을 때만", t)
        self.assertIn("사용자 행동 칸에", t)
        self.assertIn("`by`", t)

    def test_abandon_git_show_without_dash_c(self):
        self.assertIn("`-C` 없이", abandon())

    def test_abandon_git_show_from_wiki_root(self):
        # 위키 루트가 git 저장소의 하위 폴더여도 등록부를 찾도록 ./로 위키 루트 기준 경로를 준다
        t = abandon()
        self.assertIn("git show HEAD:./screen-ids.yaml", t)
        self.assertNotIn("git show HEAD:screen-ids.yaml", t)
        self.assertIn("위키 루트에서", t)

    def test_undecided_cells_follow_storage_rules(self):
        t = text()
        self.assertIn('`storage-rules.md` "상태"', t)
        self.assertNotIn("모든 표 칸이 같다", t)
        self.assertIn("`해당 없음`·`미확정` 행", t)
        rules = (DOCS / "storage-rules.md").read_text(encoding="utf-8")
        state = rules[rules.index("\n### 상태\n"):rules.index("\n### 화면 구성 요소\n")]
        for form in ("`미확정`", "`미확정 → 결과", "`요소 ID → 미확정`", "떠나는 길이 아직 정해지지 않은"):
            with self.subTest(form=form):
                self.assertIn(form, state)

    def test_revise_progress_written_early(self):
        t = text()
        steps = rev_steps(revise())
        step2 = next(s for s in steps if s.startswith("2. "))
        self.assertIn("`mode: revise`", step2)
        self.assertIn("`parent: <부모 버전>`", step2)
        step4 = next(s for s in steps if s.startswith("4. "))
        self.assertIn("`progress.yaml`을 새로 만들지 않는다", step4)

    def test_state_table_cells_asked_and_checked(self):
        t = text()
        q = t[t.index("## 질문하는 법"):]
        choice = q[q.index("### 선택지"):q.index("\n### ", q.index("### 선택지") + 1)]
        self.assertIn("상태 표의 사용자 행동·자동 전이 칸을 묻는 질문도", choice)
        cells = q[q.index("### 표 칸과 모델 어휘"):q.index("\n### ", q.index("### 표 칸과 모델 어휘") + 1)]
        for needle in ("행마다 두 칸을 따로 묻는다",
                       "한 칸의 답을 받았다고 다른 칸을 \"없음\"으로 채우지 않는다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, cells)
        step6 = check_step(t)
        for needle in ("사용자가 없다고(해당 없다고) 말한 답이 있는지 확인한다",
                       "5로 돌아가 그 칸을 묻는다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, step6)
        # 없음 칸 검사는 bump 전에 한다
        self.assertLess(step6.index("말한 답이 있는지 확인한다"), step6.index("draft bump"))

    def test_revise_keep_answer_and_clarify_question(self):
        t = text()
        q = t[t.index("## 질문하는 법"):]
        recv = q[q.index("### 답을 받는 법"):q.index("\n### ", q.index("### 답을 받는 법") + 1)]
        for needle in ("부모 답을 그대로 둔 것으로 받는다",
                       "부모 문서에 그 질문의 답이 없으면",
                       "되묻는 질문도 \"선택지\" 형식(추천 예시 2개 이상, `미확정`, `직접 입력`)을 따른다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, recv)
        choice = q[q.index("### 선택지"):q.index("\n### ", q.index("### 선택지") + 1)]
        self.assertIn("사용자 답의 뜻을 되묻는 질문", choice)

    def test_step6_checks_na_categories_in_doc(self):
        t = text()
        step6 = check_step(t)
        for needle in ("`na`로 닫은 범주마다 문서에 \"해당 없음\"이 있는지 확인한다",
                       "상태 표의 `해당 없음` 행",
                       "확정 스펙의 한 줄"):
            with self.subTest(needle=needle):
                self.assertIn(needle, step6)
        self.assertLess(step6.index("`na`로 닫은 범주마다"), step6.index("draft bump"))

    def test_revise_partly_decided_undecided_kept(self):
        t = text()
        rev = revise()
        for needle in ("한 항목의 일부만 정했으면 그 항목을 지우지 않는다",
                       "정하지 않은 나머지로 문구를 좁혀 미확정 사항에 남긴다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, rev)
        step6 = check_step(t)
        self.assertIn("빠진 부분 전체를 정한 사용자 답이 이번 대화에 있는지 확인한다", step6)
        self.assertLess(step6.index("빠진 부분 전체를 정한"), step6.index("draft bump"))

    def test_write_each_answer_before_next_question(self):
        t = text()
        q = t[t.index("## 질문하는 법"):]
        heads = re.findall(r"(?m)^### .+$", q)
        self.assertIn("### 답을 적는 때", heads)
        self.assertEqual(heads[heads.index("### 답을 받는 법") + 1], "### 답을 적는 때")
        sec = q[q.index("### 답을 적는 때"):q.index("\n### ", q.index("### 답을 적는 때") + 1)]
        order = [sec.index(s) for s in ("할 일:", "적용 범위:", "이유:")]
        self.assertEqual(order, sorted(order))
        for needle in ("다음 물음을 보내기 전에", "`note`", "`asked`", "범주를 닫을 때까지",
                       "첫 범주를 묻기 전에", "`미확정`", "해당 없음",
                       "새 기획 3~7", "개정 2~6", "끊길 수 있다", "같은 물음을 다시", "건너뛴다"):
            with self.subTest(needle=needle):
                self.assertIn(needle, sec)
        new5 = t[t.index("5. **초안을 쓴다.**"):t.index("\n6. ", t.index("5. **초안을 쓴다.**"))]
        self.assertIn('"답을 적는 때"', new5)
        self.assertNotIn("그래야 중간에 끊겨도 1의 재개로 잇는다", new5)
        rev6 = next(s for s in rev_steps(revise()) if s.startswith("6. "))
        self.assertIn('"답을 적는 때"', rev6)
        self.assertIn("`mode: revise`와 `parent`는 바꾸지 않는다", rev6)

    def test_progress_checked_after_each_write(self):
        # #56: progress.yaml을 만들거나 고칠 때마다 draft progress로 검사하고, 오류면 형식만 고쳐 다시 검사한다
        t = text()
        sec = t[t.index("### 답을 적는 때"):t.index("\n### ", t.index("### 답을 적는 때") + 1)]
        todo = sec[sec.index("할 일:"):sec.index("적용 범위:")]
        scope = sec[sec.index("적용 범위:"):sec.index("이유:")]
        reason = sec[sec.index("이유:"):]
        for needle in ("`screen-spec draft progress <초안 폴더>`", "다음 물음을 보내기 전에", "`통과`",
                       "형식만 고친다", "적은 답은 바꾸지 않는다", "다시 검사한다",
                       "`progress_version` 오류면 고치지 않고 멈춰서"):
            with self.subTest(needle=needle):
                self.assertIn(needle, todo)
        for needle in ("새 기획 3", "개정 2", "개정 3·4"):
            with self.subTest(needle=needle):
                self.assertIn(needle, scope)
        self.assertIn("YAML로 읽히지 않으면", reason)

    def test_local_checklist_format_in_install(self):
        t = text()
        self.assertIn('`install.md` "로컬 체크리스트"', t)
        self.assertNotIn("^local-[a-z][a-z0-9-]*$", t)
        install = (DOCS / "install.md").read_text(encoding="utf-8")
        self.assertRegex(install, r"(?m)^### 로컬 체크리스트$")
        self.assertIn("^local-[a-z][a-z0-9-]*$", install)

    def test_neighbor_without_plan(self):
        t = text()
        self.assertIn("`targets()`·`ss20()`", t)
        self.assertIn("SS-20", t)

    def test_saved_but_draft_left_removes_progress_first(self):
        t = text()
        i = t.index("raw/에는 저장됐다")
        branch = t[i:t.index("그 밖의 `오류`", i)]
        self.assertIn("`progress.yaml`", branch)
        self.assertIn("다른 일보다 먼저", branch)

    def test_warnings_do_not_block(self):
        self.assertIn("경고는 저장을 막지 않는다", text())

    def test_save_delete_failure_guidance(self):
        self.assertIn("raw/에는 저장됐다", text())
        self.assertIn("다시 부르지 않는다", text())

    def test_abandon_without_head_registry(self):
        self.assertIn("git show HEAD:./screen-ids.yaml", abandon())
        self.assertIn("HEAD에 등록부가 없으면", abandon())
        self.assertIn("rm -r drafts/<앱>/<화면ID>_<화면이름>", abandon())

    def test_resume_keeps_unknown_ids(self):
        self.assertIn("지우지 않고", text())

    def test_raw_written_only_by_save(self):
        self.assertNotRegex(all_text(), r"(?m)^\s*(cp|mv|rm)\b.*raw/")

    def test_ingest_links_back(self):
        self.assertIn("/screen-spec:brainstorm",
                      (PLUGIN / "skills/ingest/SKILL.md").read_text(encoding="utf-8"))

    def test_install_lists_skill(self):
        install = (DOCS / "install.md").read_text(encoding="utf-8")
        self.assertRegex(install, r"(?m)^## 기획 스킬$")
        self.assertIn("/screen-spec:brainstorm", install)

    def test_input_step_one_question(self):
        t = text()
        step2 = t[t.index("2. **입력을 받는다.**"):t.index("3. **등록한다.**")]
        self.assertIn("메시지 하나에 네 항목 중 하나만 묻는다", step2)
        self.assertIn("\"질문하는 법\"의 \"한 메시지에 물음 하나\"", step2)
        one = t[t.index("### 한 메시지에 물음 하나"):t.index("### 선택지")]
        self.assertIn("…알려 주세요", one)
        self.assertIn("\"다른 경로도 있는지\"를 함께 묻지 않는다", one)
        self.assertIn("해당하는지와 해당 없는 이유를 한 메시지에서 함께 묻지 않는다", t)

    def test_reason_check_before_save(self):
        t = text()
        step6 = check_step(t)
        self.assertIn("`<결정>: 이유 미확정`", step6)
        self.assertIn("미확정 사항에도", step6)
        self.assertLess(step6.index("이유"), step6.index("screen-spec draft bump"))

    def test_revision_items_name_ids(self):
        # `<br>`로 나눈 개정 이력 `내용` 항목은 백틱 안 부호 붙은 ID만 가리킨다(#52 11회차 사례 6)
        t = text()
        step5 = next(s for s in rev_steps(revise()) if s.startswith("5. "))
        self.assertIn('`storage-rules.md` "개정 이력"', step5)
        self.assertIn("항목마다 그 항목이 가리키는 부호 붙은 ID를 백틱으로 감싸 적는다", step5)
        self.assertIn("`바뀐 ID`의 ID마다 어느 한 항목의 백틱 안에 있어야 한다", step5)
        step6 = check_step(t)
        self.assertIn("항목마다 백틱으로 적은 ID도 bump 값의 `바뀐 ID`와 맞춘다", step6)
        self.assertIn("`바뀐 ID`의 ID는 모두 어느 한 항목에 있어야 한다", step6)

    def test_revise_keeps_parent_undecided(self):
        # 개정은 부모의 `미확정`도 답으로 치고, 이번 개정과 닿을 때만 다시 묻는다(#52 12회차 사례 6)
        t = text()
        close = t[t.index("### 범주를 닫는 조건"):t.index("### 표 칸과 모델 어휘")]
        self.assertIn("부모 답이 `미확정`인 `hints`는 이번 개정이 그 `hints`가 다루는 것을 바꿀 때나", close)
        self.assertIn("다시 묻지 않은 부모의 `미확정` 항목은 초안의 미확정 사항에 그대로 남긴다", close)
        self.assertIn("개정은 사용자가 바꾸려는 것 안에서만 묻는다", close)
        steps = rev_steps(revise())
        step2 = next(s for s in steps if s.startswith("2. "))
        self.assertIn("부모 문서의 결정·`미확정`·해당 없음은 모두 답으로 친다", step2)
        step3 = next(s for s in steps if s.startswith("3. "))
        self.assertIn("초안의 미확정 사항에 그대로 남긴다", step3)

    def test_vocabulary_mapping_rule(self):
        t = text()
        self.assertIn("한 종류로만 옮겨지면", t)
        self.assertIn("둘 이상으로 옮겨질 수 있으면", t)

    def test_developer_memo_not_asked(self):
        t = text()
        self.assertIn("개발자 메모는 체크리스트 범주가 아니다", t)
        self.assertIn("개발자 메모에 `미확정`을 쓰지 않고", t)

    def test_category_status_matches_doc(self):
        self.assertIn("`undecided`로 닫은 범주는 미확정 사항에 적고", text())

    def test_saved_but_draft_left_skill_removes(self):
        t = text()
        i = t.index("raw/에는 저장됐다")
        branch = t[i:t.index("그 밖의 `오류`", i)]
        self.assertLess(branch.index("rm -r drafts/<앱>/<화면ID>_<화면이름>"),
                        branch.index("`rm`이 실패하면"))

    def test_command_fallback_only_when_not_found(self):
        self.assertIn("`command not found`", text())

    def test_revise_input_in_storage_rules(self):
        rules = (DOCS / "storage-rules.md").read_text(encoding="utf-8")
        self.assertIn("개정(`mode: revise`)은 부모 기획의 이름·동작·진입·다음 화면", rules)
        self.assertNotIn("갈음한다", rules)


if __name__ == "__main__":
    unittest.main()
