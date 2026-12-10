# brainstorm 결정 선택지에 이유를 섞는 일 줄이기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 결정 선택지에 이유가 섞인 곳을 세는 스크립트로 기준선을 잡고, SKILL.md에 보내기 전 점검을 더해 시나리오에서 그 수가 줄었는지 확인한다.

**Architecture:** 시나리오 폴더에 표준 라이브러리만 쓰는 계수 스크립트를 두고 단위 테스트로 고정한다. 스킬은 문구만 바꾼다("선택지" 첫 줄과 점검 줄, "해당 없음" 한 줄, 예시 2 머리 설명). 마지막으로 README 절차대로 24회차를 돌려 판정한다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`, Markdown.

**Spec:** `docs/superpowers/specs/2026-12-10-brainstorm-choice-no-reason-design.md`

## Global Constraints

- 규칙의 뜻은 바꾸지 않는다. 기존 문장 "결정을 묻는 선택지에는 이유를 섞지 않는다"와 예("없다. 입력 칸이 없다"로 두지 않고 "없다")는 남긴다.
- 예시는 5개 그대로(`test_examples`가 3~5개 요구).
- 까닭 말 목록: `해서`, `라서`, `니까`, `때문`, `므로`, `위해`, `려고`.
- 스크립트 종료 코드: 정상 0(판정하지 않음), 인자·파일 오류 2.
- 시나리오 모델: 스킬 세션 `sonnet`, 사용자 역할 `sonnet`. 처음부터 돌린다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`.

## Review Focus

- 따옴표 안 문구 후보에 마침표가 있는 선택지(`2. "로그인하지 못했어요. 다시 시도해 주세요."`, 23회차 7의 543행)는 세지 않아야 한다. Task 1 테스트 `test_quoted_copy_ignored`.
- 끝 두 줄이 `미확정`·`직접 입력`이 아닌 번호 목록(정리 분석 목록, 23회차 7의 955행)은 선택지가 아니라 세지 않는다. Task 1 `test_non_choice_list_ignored`.
- 이유 질문의 예시("…때문에", 23회차 7의 102행)는 까닭이 내용이라 세지 않는다. Task 1 `test_reason_question_ignored`.
- 괄호 뒤 마침표로 이어진 두 문장("스플래시를 교체한다(replace). 스플래시는 스택에 남지 않는다")은 (가)로 센다. Task 1 `test_two_sentences`.
- 사용자 답 블록(`### 사용자 N`)의 번호 줄은 세지 않는다. Task 1 `test_user_block_ignored`.

---

### Task 1: 계수 스크립트와 기준선

**Files:**
- Create: `tests/screen-spec/scenarios/brainstorm/count_mixed.py`
- Create: `tests/screen-spec/test_brainstorm_count_mixed.py`
- Modify: `tests/screen-spec/scenarios/brainstorm/README.md` (`## 결과 저장` 끝에 계수 명령 한 단락, `## record.md` 형식의 "확인" 아래에 `- [ ] 확인: 섞인 선택지 — count_mixed.py 합계와 걸린 줄` 한 줄)
- Modify: `tests/screen-spec/scenarios/brainstorm/record.md` (`- 회차:` 목록 끝에 24회차 기준선 항목)

**Interfaces:**
- Produces: `count(path: Path) -> list[tuple[int, str, str]]` — (어시스턴트 번호, `가`|`나`, 예시 문장). `main(argv: list[str]) -> int`. CLI: `python3 count_mixed.py <원문.md>...`, 걸린 줄마다 `원문이름<탭>어시스턴트 N<탭>가|나<탭>예시`, 끝 줄 `합계<탭>N`.

- [ ] **Step 1: Write failing tests** in `test_brainstorm_count_mixed.py` (relay 테스트처럼 `importlib`로 `count_mixed.py`를 불러온다). 원문은 `tempfile`에 `### 어시스턴트 N` / `### 사용자 N` 제목 형식으로 쓴다.

```python
def msg(n, question, options):  # options 끝에 "미확정", "직접 입력"을 붙여 번호를 매긴다
    ...
class CountMixedTest(unittest.TestCase):
    def test_two_sentences(self):
        hits = run(msg(54, "어떻게 전환하나요?", ["스플래시를 교체한다(replace). 스플래시는 스택에 남지 않는다", "스플래시 위에 쌓는다"]))
        self.assertEqual(hits, [(54, "가", "스플래시를 교체한다(replace). 스플래시는 스택에 남지 않는다")])
    def test_reason_word(self):
        hits = run(msg(58, "문구 길이는 어떻게 할까요?", ["버튼이 늘어난다", "한국어만 지원해서 길이 차이가 없다"]))
        self.assertEqual(hits, [(58, "나", "한국어만 지원해서 길이 차이가 없다")])
    def test_clean_options(self):        # "없다", "다크 모드에서 달라지는 것이 없다" → []
    def test_reason_question_ignored(self):  # 물음 "그렇게 정한 이유는 무엇인가요?", 예시 "주요 기능이 홈에서 시작되기 때문에" → []
    def test_quoted_copy_ignored(self):  # 예시 '"로그인하지 못했어요. 다시 시도해 주세요."' 와 '`a.b`' → []
    def test_non_choice_list_ignored(self):  # 끝 두 줄이 미확정·직접 입력이 아닌 목록에 "때문" → []
    def test_user_block_ignored(self):   # ### 사용자 블록의 "1. 이건 때문에" → []
    def test_cli_output_and_exit(self):  # main([파일]) == 0, stdout 끝 줄 "합계\t1", 걸린 줄 "<파일이름>\t어시스턴트 58\t나\t…"
    def test_cli_errors(self):           # main([]) == 2, main([없는 파일]) == 2
```

- [ ] **Step 2: Run** `python3 -m unittest tests/screen-spec/test_brainstorm_count_mixed.py -v` — Expected: FAIL (`count_mixed.py` 없음).

- [ ] **Step 3: Implement `count_mixed.py`.** 원문을 `### 어시스턴트 N` 제목으로 나눠 그 블록만 본다. 블록의 `^\d+\. ` 줄을 연속 목록으로 모아 마지막 두 문장이 `미확정`·`직접 입력`인 목록만 선택지로 본다. 번호 줄이 아닌 줄에 `이유`가 있으면 그 블록을 뺀다. 예시마다 `"…"`·`` `…` ``·`“…”` 안 글을 지운 뒤, `\. \S`가 있으면 `가`, 아니면 까닭 말 하나라도 있으면 `나`. 표준 라이브러리만 쓰고 맨 위에 `sys.dont_write_bytecode = True`.

- [ ] **Step 4: Run** 같은 명령 — Expected: PASS. 이어 전체 `python3 -m unittest discover -s tests/screen-spec` — Expected: OK.

- [ ] **Step 5: 기준선을 센다.** `python3 tests/screen-spec/scenarios/brainstorm/count_mixed.py tests/screen-spec/scenarios/brainstorm/transcripts/*.md`. Expected: 1-splash-new 54(가 2건)·58(나 1건)을 포함한다. 걸린 줄을 하나씩 원문과 대조해, 스크립트가 잘못 센 것이 있으면 Step 1에 사례를 더해 고친다(기준을 바꾸지 말고 오탐만 고친다).

- [ ] **Step 6: record.md와 README를 고친다.** record.md `- 회차:` 목록 끝에 `  - 24회차 기준선(#55, 23회차 원문을 count_mixed.py로 셈): 합계 N. <걸린 줄 목록>` 항목을 더한다(24회차 결과는 Task 3에서 이 항목에 잇는다). README는 Files에 적은 두 곳.

- [ ] **Step 7: Commit**

```bash
git add tests/screen-spec/scenarios/brainstorm/count_mixed.py tests/screen-spec/test_brainstorm_count_mixed.py tests/screen-spec/scenarios/brainstorm/README.md tests/screen-spec/scenarios/brainstorm/record.md
git commit -m "test: #55 결정 선택지에 섞인 이유를 세는 스크립트와 23회차 기준선"
```

### Task 2: SKILL.md 문구

**Files:**
- Modify: `plugins/screen-spec/skills/brainstorm/SKILL.md` (`### 선택지` 할 일 목록, `### 해당 없음` 첫 항목, `<examples>`의 두 번째 `<example>` 머리 설명)
- Test: `tests/screen-spec/test_brainstorm_skill.py`

**Interfaces:**
- Consumes: 없음(Task 1과 독립).

- [ ] **Step 1: Write failing test** `test_choice_options_no_reason_check` in `test_brainstorm_skill.py`:

```python
def test_choice_options_no_reason_check(self):
    # 결정 선택지에 이유를 섞는 일 줄이기(#55)
    t = text()
    choice = t[t.index("### 선택지"):t.index("### 답을 받는 법")]
    todo = choice[:choice.index("적용 범위:")]
    self.assertLess(todo.index("결정을 묻는 선택지에는 이유를 섞지 않는다"), todo.index("형식:"))
    self.assertIn("보내기 전에", todo)
    for w in ("해서", "라서", "니까", "때문", "므로", "위해", "려고"):
        self.assertIn(w, todo)
    na = t[t.index("### 해당 없음"):t.index("### 범주를 닫는 조건")]
    self.assertIn("\"없다\" 선택지에 까닭을 붙이지 않는다", na)
    ex2 = examples(t)[1]
    self.assertIn("까닭을 붙이지 않는다", ex2.split("어시스턴트:")[0])
```

- [ ] **Step 2: Run** `python3 -m unittest discover -s tests/screen-spec -p test_brainstorm_skill.py -v` — Expected: 새 테스트 FAIL, 나머지 PASS.

- [ ] **Step 3: SKILL.md를 고친다.**
  - `### 선택지` 할 일: "결정을 묻는 선택지에는 이유를 섞지 않는다…" 항목을 "형식:" 항목 앞(첫 항목 다음)으로 옮기고 첫머리를 "결정 예시는 결정 문장 하나로 끝낸다."로 시작한다. 기존 문장·예·"이유는 다음 메시지에서 따로 묻는다"는 남긴다.
  - 그 바로 다음에 점검 항목: 선택지를 붙인 결정·해당 여부 질문을 보내기 전에 추천 예시마다 문장이 하나인지와 까닭 말(…해서, …라서, …니까, 때문에, …므로, …위해, …려고)이 없는지 본다. 걸리면 까닭을 빼고 보낸다. 이유 질문의 예시는 까닭이 내용이라 점검하지 않는다.
  - `이유:` 단락 끝에: 섞인 예시를 고르면 이미 답에 든 이유를 다시 묻게 되어 묻는 횟수만 는다.
  - `### 해당 없음` 첫 항목의 "그 말이 이유다" 뒤에: 이것은 사용자가 말한 까닭에만 적용한다. 물음을 줄이려고 "없다" 선택지에 까닭을 붙이지 않는다. 까닭은 사용자 답에서만 온다.
  - 두 번째 `<example>` 머리 설명 끝에: 선택지 3은 "달라지는 것이 없다"만 두고 까닭을 붙이지 않는다. 까닭은 사용자 답에서 왔다. 선택지와 대화는 그대로.

- [ ] **Step 4: Run** `python3 -m unittest discover -s tests/screen-spec` — Expected: OK (기존 `test_choice_options_round7_fixes`, `test_examples`, `test_example_one_question` 포함).

- [ ] **Step 5: Commit**

```bash
git add plugins/screen-spec/skills/brainstorm/SKILL.md tests/screen-spec/test_brainstorm_skill.py
git commit -m "feat: #55 brainstorm 결정 선택지를 보내기 전에 까닭 말을 점검"
```

### Task 3: 24회차 시나리오와 판정

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/record.md`, `tests/screen-spec/scenarios/brainstorm/result/**`, `tests/screen-spec/scenarios/brainstorm/transcripts/*.md`

**Interfaces:**
- Consumes: Task 1 `count_mixed.py` CLI, Task 1 record.md 기준선 합계 N.

- [ ] **Step 1: 판정 기준을 고정한다.** 스펙 "시나리오 판정 기준"을 그대로 쓴다. 돌리는 동안 바꾸지 않는다.
- [ ] **Step 2: README "결과 갱신"대로 `result/`와 `transcripts/`(`*.user/` 포함)를 지우고, 저장소 밖 새 작업 폴더(`~/Documents/work_station/scenario-runs/55-r24/`)에서 README "준비"~"사례 8"을 `SKILL_MODEL=sonnet USER_MODEL=sonnet`으로 처음부터 돌린다.** 운영 스크립트는 23회차와 같은 규칙(세션 ID는 `grep`으로 읽고 `USESS`·`SSESS`, 비었거나 같으면 멈춤). relay 종료 코드가 0이 아니면 그 사례는 판정하지 않고 다시 돌린다.
- [ ] **Step 3: README "결과 저장"대로 결과 트리와 원문을 저장하고 `count_mixed.py transcripts/*.md`를 실행한다.** Expected: `합계` < N.
- [ ] **Step 4: record.md를 README "record.md" 형식으로 다시 쓴다.** 사례 1~8, 확인 세 줄, 새 "확인: 섞인 선택지"(걸린 줄과 합계, 기준선 N), #56 확인 세 가지(사례 1 원문에서 `progress.yaml`을 고친 뒤 다음 물음 전 `draft progress` 실행 여부, 사례 4 시점 `progress.yaml`의 `screen-spec draft progress` 출력, 물음 하나 규칙). `- 회차:` 24회차 항목에 결과를 잇는다.
- [ ] **Step 5: 판정.** 23회차 대비 회귀가 있거나 합계가 N 이상이면 문구를 더 고치지 않고 멈춰 사용자에게 결과를 보인다. 통과면 커밋.

```bash
git add tests/screen-spec/scenarios/brainstorm
git commit -m "test: #55 brainstorm 시나리오 24회차"
```
