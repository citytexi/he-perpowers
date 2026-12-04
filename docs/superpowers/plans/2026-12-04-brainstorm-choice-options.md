# brainstorm 질문 선택지 구현 계획 (#51)

> 마지막 회차는 9회차(#53 머지). 본문의 7회차 표기는 처음 계획 값이다.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** brainstorm 스킬이 이유·동작을 묻는 질문에 추천 예시 2개 이상 + `미확정` + `직접 입력` 번호 선택지를 붙이고, 시나리오를 7회차로 다시 돌려 확인한다.

**Architecture:** 규칙 본문은 `SKILL.md` "질문하는 법" 한 곳에 두고, "새 기획" 2·5와 "개정" 2·5는 그 규칙을 가리키기만 한다. 기획 문서 양식·모델·lint·명령은 바꾸지 않는다. 시나리오 대본에 고르는 법을 더하고 처음부터 다시 돌린다.

**Tech Stack:** Markdown 스킬 문서, Python `unittest`(`python3 -m unittest discover -s tests/screen-spec`), `relay.py` + `claude -p`.

**Spec:** `docs/superpowers/specs/2026-12-04-brainstorm-choice-options-design.md`

## Global Constraints

- 선택지 형식: 추천 예시 2개 이상, 그 뒤 `미확정`, `직접 입력`. 번호는 1부터 차례로, `미확정`·`직접 입력`은 늘 마지막 두 번호.
- 붙이는 질문: 이유 질문(입력 항목·범주 결정·개정·해당 없는 이유)과 동작 질문(입력 단계 동작·진입·다음 화면, 체크리스트 범주의 결정). 이름·접두사·예/아니오·이어 가기·등록·승인 확인 질문에는 붙이지 않는다.
- 추천 예시 수 상한 없음.
- 기획 문서 양식, 화면 모델, lint, `screen-spec` 명령, `storage-rules.md`는 바꾸지 않는다. 기존 `raw/` lint 결과가 바뀌지 않는다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 사용자가 예시 번호와 문장을 함께 답함("2, 그리고 …"): 고른 예시 문장과 덧붙인 말을 모두 사용자 말로 적고 바꾸지 않는다. Task 1 규칙 문장에 이 경우를 넣는다.
- 없는 번호를 답함(예: 선택지가 5개인데 "7"): 고른 것으로 보지 않고 같은 물음을 다시 한다. Task 1 규칙 문장에 넣는다.
- 해당 없는 범주의 이유 질문: 이유 질문이므로 선택지가 붙는다. "해당 없다는 답에 까닭이 있으면 묻지 않는다"는 지금 규칙은 그대로다. Task 3 원문 확인 항목에 넣는다.
- 예/아니오 확인 질문에 선택지가 붙음: 대상 밖이다. Task 3 원문 확인에서 이어 가기·등록·승인 질문에 선택지가 없는지 본다.
- 추천 예시가 앞 답에서 미룬 결정을 담음: 예시는 후보일 뿐이고 고르기 전에는 어디에도 적지 않는다. Task 3에서 고르지 않은 예시 문장이 저장 문서에 없는지 본다.

---

### Task 1: SKILL.md 선택지 규칙

**Files:**
- Modify: `plugins/screen-spec/skills/brainstorm/SKILL.md` ("질문하는 법" 39-54행 부근, "새 기획" 2·5, "개정" 2·5)
- Test: `tests/screen-spec/test_brainstorm_skill.py`

**Interfaces:**
- Produces: Task 2 대본이 기대하는 선택지 이름 `미확정`, `직접 입력`.

- [ ] **Step 1: 실패하는 테스트 추가** (`BrainstormSkillTest`에)

```python
    def test_choice_options(self):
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
        self.assertGreaterEqual(t.count("\"질문하는 법\"의 선택지"), 4)  # 새 기획 2·5, 개정 2·5
```

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest tests/screen-spec/test_brainstorm_skill.py -k test_choice_options -v`
Expected: FAIL (`AssertionError: '추천 예시를 2개 이상' not found`)

- [ ] **Step 3: SKILL.md 수정**

"질문하는 법"에 선택지 규칙 묶음을 더한다. 첫 줄("한 번에 질문 하나만 한다…") 바로 뒤에 둔다. 담을 것(설계 "정한 것" 그대로, 위 needle 문구 포함):
- 대상 질문 목록과 대상 밖 질문(이름·접두사, 예·아니오 확인 질문에는 선택지를 붙이지 않는다).
- 형식(설계의 코드 블록 예시 그대로).
- 예시는 화면과 앞 답에 맞게 만들고, 사용자가 고르기 전에는 초안·모델·`progress.yaml`에 적지 않는다.
- 예시 번호 → 그 예시 문장을 사용자의 답으로 보고 바꾸지 않고 적는다. 번호와 문장을 함께 답하면 둘 다 사용자 말로 적는다.
- `미확정` → 지금 규칙(이유면 `<결정>: 이유 미확정`, 결정이면 미확정 사항, 범주면 `undecided`).
- 번호 없이 문장으로 답하면 직접 입력으로 받는다. `직접 입력` 번호만 고르면 다음 메시지에서 사용자 말을 묻는다.
- 없는 번호를 답하면 고른 것으로 보지 않고 같은 물음을 다시 한다.
- 선택지가 있어도 물음은 하나, 결정과 이유는 따로 묻는다(기존 줄과 겹치지 않게 짧게).

"새 기획" 2·5, "개정" 2·5의 묻는 문장 옆에 `"질문하는 법"의 선택지 규칙을 따른다`를 각각 한 번 넣는다. 기존 문장과 기존 테스트 needle은 지우지 않는다.

- [ ] **Step 4: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 모두 OK (기존 1098개 + 1)

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/skills/brainstorm/SKILL.md tests/screen-spec/test_brainstorm_skill.py
git commit -m "feat: #51 brainstorm 이유·동작 질문에 번호 선택지"
```

### Task 2: 시나리오 대본과 확인 항목

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/input/{1-splash-new,5-splash-patch,6-splash-minor,7-login-next-splash,8a-login-abandon}.md` (각 "이어 가기·등록·대상 화면 확인 질문" 줄 바로 뒤)
- Modify: `tests/screen-spec/scenarios/brainstorm/README.md` (262행 "확인: 이유 출처" 뒤)
- Test: `tests/screen-spec/test_brainstorm_scenario.py`

**Interfaces:**
- Consumes: Task 1의 선택지 이름 `미확정`.
- Produces: Task 3이 채울 README 확인 항목 `- [ ] 확인: 선택지`.

- [ ] **Step 1: 실패하는 테스트 추가** (`ProcedureTest`에)

```python
    def test_scripts_choice_rule(self):
        for f in sorted((SCN / "input").glob("*.md")):
            body = f.read_text(encoding="utf-8")
            self.assertIn("선택지가 있는 질문", body, f.name)
            self.assertIn("`미확정` 번호만 답한다", body, f.name)

    def test_choice_check_item(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        self.assertIn("- [ ] 확인: 선택지", readme)
```

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest tests/screen-spec/test_brainstorm_scenario.py -k choice -v`
Expected: FAIL 2건

- [ ] **Step 3: 대본 5개에 같은 줄 추가**

```
- 선택지가 있는 질문: 위 사실(이유 포함)과 뜻이 같은 추천 예시가 있으면 그 번호만 답한다. 위 사실대로라면 "모르겠어요"로 답할 질문이면 `미확정` 번호만 답한다. 그 밖에는 번호 없이 위 사실의 문장을 그대로 답한다. 이유는 지금처럼 어시스턴트가 물을 때만 답한다.
```

- [ ] **Step 4: README 확인 항목 추가** ("확인: 이유 출처" 줄 바로 뒤)

```
- [ ] 확인: 선택지 — 이유·동작 질문마다 추천 예시 2개 이상과 마지막 두 선택지 `미확정`·`직접 입력`(어시스턴트 번호). 예·아니오 확인 질문에는 선택지가 없는지. 사용자가 고른 예시 문장이 저장 문서에 바뀌지 않고 들어갔는지, 고르지 않은 예시 문장이 저장 문서에 없는지
```

- [ ] **Step 5: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 모두 OK

- [ ] **Step 6: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm/input tests/screen-spec/scenarios/brainstorm/README.md tests/screen-spec/test_brainstorm_scenario.py
git commit -m "test: #51 시나리오 대본에 선택지 고르는 법과 확인 항목"
```

### Task 3: 시나리오 7회차

**Files:**
- Replace: `tests/screen-spec/scenarios/brainstorm/result/`, `tests/screen-spec/scenarios/brainstorm/transcripts/*.md`
- Modify: `tests/screen-spec/scenarios/brainstorm/record.md`
- Test: `tests/screen-spec/test_brainstorm_scenario.py`

**Interfaces:**
- Consumes: Task 1 SKILL.md, Task 2 대본과 README 확인 항목.

- [ ] **Step 1: 실패하는 테스트 추가** (`ResultTest.test_record` 끝에)

```python
        self.assertRegex(rec, r"(?m)^- \[x\] 확인: 선택지 ")
        self.assertRegex(rec, r"(?m)^- 회차: 7$")
```

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest tests/screen-spec/test_brainstorm_scenario.py -k test_record -v`
Expected: FAIL

- [ ] **Step 3: Task 1·2 커밋 상태에서 README "결과 갱신"대로 처음부터 다시 돌린다**

`RES`와 `SCN/transcripts/`(`.user/` 폴더 포함)를 지우고, 작업 폴더 셋을 지워지지 않는 새 경로(세션 scratchpad 아님)에 만들어 README "준비"~"결과 저장"을 차례로 한다. 세션 ID 변수는 `USER` 말고 `USESS`처럼 다른 이름을 쓰고, 두 ID가 비었거나 같으면 멈춘다(6회차 첫 시도 교훈). relay 종료 코드가 0이 아니면 그 사례는 판정하지 않고 원인을 본다.

- [ ] **Step 4: `record.md` 7회차로 갱신**

`- 회차: 7`, 체크아웃 커밋(40자), 회차 이력에 7회차 줄(#51에서 고친 것: 이유·동작 질문의 번호 선택지, 대본 고르는 법). 사례 1~8 판정, "확인: 이유 출처", "확인: 입력 항목 이유", 새 "확인: 선택지"를 어시스턴트·사용자 번호와 함께 채운다. "확인: 선택지"에는 Review Focus 다섯 줄을 원문에서 본 결과도 적는다. 실패가 있으면 통과로 적지 않고 사용자에게 보고한다.

- [ ] **Step 5: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 모두 OK (`test_lint_clean` 포함)

- [ ] **Step 6: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm tests/screen-spec/test_brainstorm_scenario.py
git commit -m "test: #51 brainstorm 시나리오 7회차"
```
