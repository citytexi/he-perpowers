# screen-spec 스킬 프롬프트 다시 쓰기 구현 계획 (#52)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** screen-spec 스킬 다섯 개의 SKILL.md를 목적·적용 범위·할 일 위주로 다시 쓰고, brainstorm에 `<example>` 5개와 #53에서 넘긴 새 규칙을 넣은 뒤 시나리오로 확인한다.

**Architecture:** 각 SKILL.md는 혼자 읽혀도 되게 쓴다(`## 목적` → 시작하기 전에 → 절차 → 질문하는 법 → 예시). 테스트는 문구 검사를 새 문장에 맞추고 구조 검사를 더한다. 시나리오 장치는 대본 선택지 지시와 확인 항목만 고친다.

**Tech Stack:** Markdown 프롬프트, Python `unittest`, `relay.py`(claude CLI 중계).

**Spec:** `docs/superpowers/specs/2026-12-04-skill-prompt-rewrite-design.md`

## Global Constraints

- frontmatter(`name`, `description`)는 다섯 스킬 모두 바꾸지 않는다.
- 문서 인용 형식 `` `wiki-rules.md` "<절>" ``, `` `storage-rules.md` "<절>" ``, `` `install.md` "<절>" ``을 유지한다.
- 강조어(`MUST`, `CRITICAL`)를 쓰지 않는다. 순서가 중요한 단계는 번호 목록.
- `storage-rules.md`, `screen-model.md`, `checklist.yaml`, `install.md`, `wiki-rules.md`, `bin/`, lint 코드는 고치지 않는다.
- 뜻이 바뀌는 것은 spec "바뀌는 뜻" 1~8뿐이다. 그 밖의 기존 규칙 뜻은 하나도 빼지 않는다.
- 예시 화면은 스플래시·로그인·홈을 쓰지 않는다.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`
- 커밋: Conventional Commits, 한국어 요약, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 시나리오가 실패하면 멈추고 사용자에게 원인과 고칠 방안을 보고한다. 11회차는 사용자가 정한다.

## Review Focus

1. 예시 선택지 문장이 시나리오 화면의 선택지로 그대로 베껴짐 → 스킬은 화면에 맞는 선택지를 만든다. Task 4 "확인: 선택지"에서 원문의 선택지가 예시 문장과 같은지 본다.
2. 개정에서 부모 문서에 답이 있는 `hints`를 다시 물음 → 사례 5·6에서 바꾸는 결정과 답 없는 `hints`만 묻는다. Task 1 문구 검사(`부모 문서에 적힌 결정도 답으로 친다`)와 Task 4 사례 5 판정.
3. 범주 안 질문 하나의 `미확정`으로 범주 전체를 `undecided`로 닫음(#51 7회차 회귀) → 그 결정만 미확정. Task 1 문구 검사 유지(`그 결정만 미확정 사항에 적고`).
4. 닫는 조건 때문에 이미 답한 `hints`를 다시 물음 → 앞 답에 든 것은 묻지 않는다. Task 1 문구 검사(`앞 답에 이미 들어 있으면 다시 묻지 않는다`)와 Task 4 "확인: 범주 닫기".
5. 다듬은 예시 문장을 확인 없이 적음 → 글자 그대로 적거나 다듬은 문장을 확인받는다. Task 1 문구 검사와 Task 4 "확인: 선택지".

---

### Task 1: brainstorm SKILL.md 다시 쓰기

**Files:**
- Modify: `plugins/screen-spec/skills/brainstorm/SKILL.md` (전체)
- Test: `tests/screen-spec/test_brainstorm_skill.py`

**Interfaces:**
- Produces: `## 목적` 절(첫 `##`), `## 질문하는 법` 안 주제별 `###` 소절, 그 끝의 `<examples>` 블록. Task 2의 `test_skill_structure.py`가 `## 목적` 위치를 검사한다.

- [ ] **Step 1: 새 검사 테스트를 `test_brainstorm_skill.py`에 더한다**

```python
def examples(t: str) -> list[str]:
    m = re.search(r"<examples>(.*?)</examples>", t, re.S)
    return re.findall(r"<example>(.*?)</example>", m.group(1), re.S) if m else []

def test_purpose_first(self):
    t = text()
    self.assertEqual(re.findall(r"(?m)^## .+$", t)[0], "## 목적")
    purpose = t[t.index("## 목적"):t.index("\n## ", t.index("## 목적") + 1)]
    self.assertIn("정본", purpose)
    self.assertIn("사용자가 정한", purpose)

def test_examples(self):
    ex = examples(text())
    self.assertEqual(text().count("<examples>"), 1)
    self.assertGreaterEqual(len(ex), 5)
    for e in ex:
        self.assertNotRegex(e, "스플래시|로그인|A-001")

def test_example_options_format(self):
    for e in examples(text()):
        nums = re.findall(r"(?m)^(\d+)\. (.+)$", e)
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

def test_new_meanings(self):
    t = text()
    for needle in ("`hints` 항목마다 답이 있어야",            # 바뀌는 뜻 1
                   "앞 답에 이미 들어 있으면 다시 묻지 않는다",
                   "부모 문서에 적힌 결정도 답으로 친다",
                   "결정이 둘 이상이면 결정마다 따로 적",        # 2
                   "개정 이력 `내용` 칸에 `이유 미확정`",         # 3
                   "`data-loading`, `error-offline`, `empty`, `permission`",  # 4
                   "글자 그대로",                              # 6
                   "결정 하나에 선택지 하나",                    # 7
                   "표기법은 묻지 않는다"):                      # 8
        with self.subTest(needle=needle):
            self.assertIn(needle, t)
    self.assertNotIn("답이 대충이면 그 범주를 파고든다", t)        # 5
```

예시 표기 규약(Step 3에서 지킨다): 각 `<example>` 안에서 어시스턴트 메시지는 `어시스턴트:`, 사용자 답은 `사용자:`, 스킬의 처리 설명은 `처리:`로 시작하는 줄로 쓴다.

- [ ] **Step 2: 실행해 새 테스트가 실패하는지 본다**

Run: `python3 -m unittest discover -s tests/screen-spec -p test_brainstorm_skill.py 2>&1 | tail -5`
Expected: `test_purpose_first`, `test_examples`, `test_new_meanings` FAIL. 기존 테스트는 PASS.

- [ ] **Step 3: SKILL.md를 다시 쓴다**

spec "정한 것"의 brainstorm 부분대로.
- `## 목적`: spec 목적 문장(정본, 사용자가 정한 것만, 정하지 못한 것은 미확정 사항). 지금 8행 문장은 여기로 옮긴다.
- `## 질문하는 법` 아래 `###` 소절 9개(spec 순서). 소절마다 할 일 → 적용 범위 → 이유.
- 새 기획 2의 물음 하나 규칙은 "한 메시지에 물음 하나" 소절을 가리키게 줄인다.
- 바뀌는 뜻 1(개정 문장 포함)·2·3·4·6·7·8을 해당 소절에 쓰고 59행은 뺀다.
- 소절 끝에 `<examples>`와 `<example>` 5개(spec "brainstorm 예시" 1~5).
- 절차(새 기획 1~10, 버릴 때, 개정 1~7, 지키는 것)는 뜻을 유지하고, 금지에는 이유를 붙인다.

- [ ] **Step 4: 기존 문구 검사를 새 문장에 맞춘다**

기존 테스트 중 실패하는 것만 고친다. 고칠 때마다 같은 뜻의 새 문장을 `assertIn`으로 검사한다. 뜻이 바뀐 것(59행)만 Step 1 검사로 바꾼다. 테스트를 지우지 않는다. `"\"질문하는 법\"의 선택지"` 개수 4 검사는 새 기획 2·5, 개정 2·5가 선택지 소절을 가리키는 문구로 맞춘다.

- [ ] **Step 5: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec 2>&1 | tail -3`
Expected: `OK`

- [ ] **Step 6: 뜻 대조**

`git diff develop -- plugins/screen-spec/skills/brainstorm/SKILL.md`의 지운 줄마다 새 파일에 같은 뜻의 문장이 있는지 대조해 `.superpowers/sdd/task1-meaning-map.md`에 "옛 행 → 새 소절" 표로 남긴다(커밋하지 않는다). 대응이 없는 줄이 spec "바뀌는 뜻" 밖이면 고친다.

- [ ] **Step 7: 커밋**

```bash
git add plugins/screen-spec/skills/brainstorm/SKILL.md tests/screen-spec/test_brainstorm_skill.py
git commit -m "feat: #52 brainstorm 스킬을 목적·적용 범위·예시 중심으로 다시 쓰기"
```

### Task 2: ingest·lint·query·init SKILL.md 다시 쓰기

**Files:**
- Modify: `plugins/screen-spec/skills/{ingest,lint,query,init}/SKILL.md`
- Create: `tests/screen-spec/test_skill_structure.py`
- Test: `tests/screen-spec/test_wiki_skills.py`

**Interfaces:**
- Consumes: Task 1의 brainstorm `## 목적`.

- [ ] **Step 1: `test_skill_structure.py`를 쓴다**

```python
SKILLS = ("brainstorm", "ingest", "init", "lint", "query")

def test_purpose_is_first_section(self):
    for name in SKILLS:
        t = skill_text(name)
        with self.subTest(skill=name):
            self.assertEqual(re.findall(r"(?m)^## .+$", t)[0], "## 목적")

def test_no_shouting(self):
    for name in SKILLS:
        with self.subTest(skill=name):
            self.assertNotRegex(skill_text(name), r"\b(MUST|CRITICAL|IMPORTANT)\b")

def test_frontmatter_unchanged(self):
    # develop의 frontmatter와 같다. 기준 문자열은 테스트에 상수로 둔다(지금 다섯 파일의 1~4행)
    ...
```

`test_frontmatter_unchanged`는 다섯 스킬의 현재 `---`~`---` 블록을 상수 `FRONTMATTER: dict[str, str]`로 복사해 비교한다.

- [ ] **Step 2: 실행해 실패를 본다**

Run: `python3 -m unittest discover -s tests/screen-spec -p test_skill_structure.py`
Expected: `test_purpose_is_first_section`이 ingest·init·lint·query에서 FAIL.

- [ ] **Step 3: 네 SKILL.md를 다시 쓴다**

spec "위키 스킬과 init"대로. `## 목적`(spec 목적 문장), 규칙에 이유, 할 일로 바꿀 수 있는 금지는 바꾸고 "지키는 것"의 금지는 이유를 붙여 남긴다. 절차 순서·번호·인용 절은 유지한다. ingest의 `/screen-spec:brainstorm` 언급은 남긴다(`test_ingest_links_back`).

- [ ] **Step 4: 전체 테스트, 실패한 `test_wiki_skills.py` 문구 검사만 같은 뜻 새 문장으로 고친다**

Run: `python3 -m unittest discover -s tests/screen-spec 2>&1 | tail -3`
Expected: `OK`

- [ ] **Step 5: 뜻 대조** (Task 1 Step 6과 같은 방식, `.superpowers/sdd/task2-meaning-map.md`)

- [ ] **Step 6: 커밋**

```bash
git add plugins/screen-spec/skills tests/screen-spec/test_skill_structure.py tests/screen-spec/test_wiki_skills.py
git commit -m "feat: #52 위키 스킬과 init에 목적과 규칙 이유 더하기"
```

### Task 3: 시나리오 장치와 지난 문서 회차 표기

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/input/*.md` (5개, 선택지 지시 줄)
- Modify: `tests/screen-spec/scenarios/brainstorm/README.md` ("실행"의 relay 명령, 확인 항목)
- Modify: `docs/superpowers/specs/2026-12-04-brainstorm-choice-options-design.md`, `docs/superpowers/plans/2026-12-04-brainstorm-choice-options.md` (회차 표기)
- Test: `tests/screen-spec/test_brainstorm_scenario.py`

- [ ] **Step 1: 테스트를 고친다**

```python
def test_scripts_choice_rule(self):
    for f in sorted((SCN / "input").glob("*.md")):
        body = f.read_text(encoding="utf-8")
        self.assertIn("선택지가 있는 질문", body, f.name)
        self.assertIn("`미확정` 번호만 답한다", body, f.name)
        self.assertIn("같은 결정(같은 값·같은 대상)을 말하는", body, f.name)
        self.assertNotIn("뜻이 같은 추천 예시", body, f.name)

def test_category_close_check_item(self):
    readme = (SCN / "README.md").read_text(encoding="utf-8")
    self.assertIn("- [ ] 확인: 범주 닫기", readme)

def test_relay_max_turns_raised(self):
    readme = (SCN / "README.md").read_text(encoding="utf-8")
    self.assertIn("--max-turns 200", readme)
```

- [ ] **Step 2: 실행해 세 테스트가 실패하는지 본다**

Run: `python3 -m unittest discover -s tests/screen-spec -p test_brainstorm_scenario.py 2>&1 | tail -5`
Expected: 위 세 테스트 FAIL.

- [ ] **Step 3: 고친다**

- 대본 5개의 "뜻이 같은 추천 예시가 있으면 그 번호만 답한다"를 "위 사실과 같은 결정(같은 값·같은 대상)을 말하는 추천 예시가 있으면 그 번호만 답한다. 그런 예시가 없으면 번호 없이 위 사실의 문장을 그대로 답한다"로 바꾼다.
- README "실행"의 모든 relay 호출에 `--max-turns 200`을 더한다(판정 기준은 그대로).
- README 확인 항목에 `- [ ] 확인: 범주 닫기 — closed로 닫힌 범주마다 checklist.yaml hints 항목에 원문의 답(결정·미확정·해당 없음)이 있는지(어시스턴트 번호). 개정(사례 5·6)은 부모 문서에 답이 있는 hints를 다시 묻지 않았는지`를 더한다.
- 지난 spec "구현 중 바뀐 것" 끝과 지난 plan 머리에 "마지막 회차는 9회차(#53 머지). 본문의 7회차 표기는 처음 계획 값이다" 한 줄을 더한다.

- [ ] **Step 4: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec 2>&1 | tail -3`
Expected: `OK`

- [ ] **Step 5: 커밋**

```bash
git add tests/screen-spec docs/superpowers
git commit -m "test: #52 시나리오 대본 선택지 지시와 범주 닫기 확인 항목"
```

### Task 4: brainstorm 시나리오 10회차

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/{record.md,result/,transcripts/}`
- Test: `tests/screen-spec/test_brainstorm_scenario.py` (`test_record`)

- [ ] **Step 1: `test_record`를 10회차로**

`self.assertRegex(rec, r"(?m)^- 회차: 10$")`과 `self.assertRegex(rec, r"(?m)^- \[x\] 확인: 범주 닫기 ")`.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p test_brainstorm_scenario.py 2>&1 | tail -3`
Expected: `test_record` FAIL.

- [ ] **Step 3: 처음부터 다시 돌린다**

`RES`와 `SCN/transcripts/`(`.user/` 포함)를 지우고, 작업 폴더 셋을 지워지지 않는 새 경로(세션 scratchpad 아님)에 만들어 README "준비"~"결과 저장"을 차례로 한다. `SKILL_MODEL=sonnet`, `USER_MODEL=sonnet`. 세션 ID 변수는 `USESS`처럼 `USER`가 아닌 이름을 쓰고 두 ID가 비었거나 같으면 멈춘다. relay 종료 코드가 0이 아니면 그 사례는 판정하지 않고 원인을 본다.

- [ ] **Step 4: 판정하고 `record.md`를 쓴다**

`- 회차: 10`, `- 모델: 스킬 세션 sonnet, 사용자 역할 sonnet`, 체크아웃 커밋 40자, 회차 이력에 10회차 줄(#52: 스킬 다시 쓰기, 범주 닫는 조건, 대본 선택지 지시). 사례 1~8 판정과 확인 항목 셋(이유 출처, 선택지, 범주 닫기)을 어시스턴트·사용자 번호와 함께 채운다. Review Focus 1·2·4·5를 원문에서 본 결과를 "확인: 선택지"·"확인: 범주 닫기"에 적는다.

**어느 사례든 실패하면 여기서 멈춘다.** 통과로 적지 않고, 실패 원인과 고칠 방안을 사용자에게 보고한 뒤 결정을 기다린다.

- [ ] **Step 5: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec 2>&1 | tail -3`
Expected: `OK`

- [ ] **Step 6: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm tests/screen-spec/test_brainstorm_scenario.py
git commit -m "test: #52 brainstorm 시나리오 10회차"
```

### Task 5: ingest-query 시나리오 다시 돌리기

**Files:**
- Modify: `tests/screen-spec/scenarios/ingest-query/{record.md,result/}`
- Test: `tests/screen-spec/test_scenario_tree.py`

- [ ] **Step 1: 다시 돌린다**

작업 폴더와 결과 트리를 지우고 `ingest-query/README.md` "준비"부터 다시 한다. 플러그인 폴더는 이 브랜치 체크아웃.

- [ ] **Step 2: 판정하고 `record.md`를 8회차로 쓴다**

"이 결과는 7회차다"를 8회차로, 회차 이력에 8회차 줄(#52: ingest·query 스킬 다시 쓰기). README "목적"의 확인 항목마다 판정. 실패하면 Task 4 Step 4처럼 멈추고 보고한다.

- [ ] **Step 3: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec 2>&1 | tail -3`
Expected: `OK`

- [ ] **Step 4: 커밋**

```bash
git add tests/screen-spec/scenarios/ingest-query
git commit -m "test: #52 ingest-query 시나리오 8회차"
```

### Task 6: 마무리 확인

- [ ] **Step 1: 고친 범위 확인**

Run: `git diff --stat develop -- plugins/screen-spec | grep -v 'skills/.*/SKILL.md'`
Expected: 요약 줄 외 출력 없음(스킬 밖 플러그인 파일이 안 바뀜 → 기존 `raw/` lint 결과 그대로).

- [ ] **Step 2: 플러그인 예시 lint**

Run: `cd plugins/screen-spec/docs/examples && python3 ../../bin/screen-spec lint; echo $?`
Expected: develop에서 같은 명령을 돌린 출력과 같다.

- [ ] **Step 3: PR 본문 초안**

`.superpowers/sdd/pr-body.md`에 쓴다(커밋하지 않는다). spec "바뀌는 뜻" 1~8을 따로 적고, 시나리오 10회차·ingest-query 8회차 결과, 다시 돌리지 않은 acceptance와 그 이유를 적는다. 푸시와 PR 생성은 사용자가 요청할 때만 한다.
