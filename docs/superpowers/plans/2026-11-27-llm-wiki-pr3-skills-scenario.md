# #6 PR 3: 위키 스킬 ingest·query·lint와 시나리오 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 플러그인에 위키 운영 스킬 `/screen-spec:ingest`, `/screen-spec:query`, `/screen-spec:lint`를 더한다. 그리고 A-001 ingest·query 시나리오를 실행해 결과 트리를 구조 단언 테스트로 고정한다.

**Architecture:** 운영 규칙의 정본은 PR 2가 만든 `docs/wiki-rules.md`다. 스킬은 그 절을 이름으로 가리키는 얇은 진입점으로 둔다. 스킬마다 다른 것은 읽는 순서, 모드, 끝내는 조건(lint 오류 0, WK-01 예외)뿐이다. 시나리오는 LLM이 실행하므로 결과를 결정적으로 다시 만들 수 없다. 그래서 실행 결과 트리를 커밋하고, 설계 5.7 "기대 결과"를 그 트리에 대한 구조 단언(`test_scenario_tree`)으로 확인한다.

**Tech Stack:** Markdown 스킬(Claude Code 플러그인), Python 3.10+ unittest, git, `claude` CLI(시나리오 실행).

**Spec:** `docs/superpowers/specs/2026-11-25-llm-wiki-port-design.md`. 이 PR의 범위는 4.4의 PR 3 행이다: 5.4(스킬. `sync-open-questions` 제외), 5.7(시나리오), 5.8의 "결과 트리에도 같은 테스트", 5.6의 `test_no_reference_strings` 확장. 이슈는 #15이고, 선행 결과는 PR #17 본문 "이 PR에서 정한 것"이다.

## Global Constraints

- PR 1·2 계획의 Global Constraints를 그대로 따른다. Python 3.10+, `sys.dont_write_bytecode = True`, NFC 비교, 테스트 명령은 `python3 -m unittest discover -s tests/screen-spec`다. 각 태스크가 끝날 때 전체 스위트가 통과해야 한다.
- 스킬은 규칙을 `${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`, 대상 저장소의 `wiki/conventions.md`와 `wiki/conventions.local.md`에서 읽는다. 템플릿은 `wiki/templates.local/<이름>`이 있으면 그것을, 없으면 `wiki/templates/<이름>`을 쓴다(설계 5.4 공통).
- 스킬은 작업 끝에 `screen-spec lint`를 돌려 오류가 0이 될 때까지 고친다. **WK-01은 예외다.** 고치지 않고 파일과 줄을 사용자에게 보고하고, 처리 방법(삭제, 마스킹, `personal-private` 이동)을 확인받는다. 처리 전에는 커밋하지 않는다.
- `raw/`는 읽기만 한다.
- 스킬 문서는 `wiki-rules.md`의 내용을 복제하지 않고 절 이름으로 가리킨다. 두 곳에 두면 어긋난다(wiki-rules "페이지 템플릿 공통 규약"과 같은 원칙).
- 플러그인 파일과 시나리오 폴더 전체(입력, 결과 트리, 기록)에 참고 위키 전용 문자열이 없어야 한다(`test_no_reference_strings`).
- 이 PR은 `sync-open-questions`, `screen-spec oq`, WK-13(PR 4)을 만들지 않는다. `plugin.json`의 `version`은 올리지 않는다. 릴리스는 PR 1~3을 묶어 0.2.0으로 따로 한다.
- 브랜치는 `feature/llm-wiki-skills`다(develop `5920c4d`에서 분기했다). 커밋은 Conventional Commits 형식이고, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`를 붙인다. PR 본문에는 `Closes #15`와 `Refs #6`을 적는다.
- Orca 터미널(`$ORCA_WORKTREE_ID`가 있음)에서 실행하면 `orca-plan-ledger` 스킬로 진행 상황을 남긴다(사용자 전역 지시).

## 이 계획에서 정하는 것 (설계가 빌더에게 남겼거나 열어 둔 값)

1. **스킬의 절 인용 형식**: 스킬은 운영 규칙의 절을 `` `wiki-rules.md` "<제목>" ``으로 가리킨다. 제목은 `wiki-rules.md`의 `##`이나 `###` 제목 문자열 그대로다(예: `` `wiki-rules.md` "화면 기획 문서" ``). 테스트가 인용한 제목이 실제로 있는지 확인한다. 그래서 규칙 문서의 제목을 바꾸면 스킬이 조용히 낡지 않는다(안정성). 새 절을 인용할 때도 같은 형식으로 더하면 된다(확장성).
2. **시나리오 정책 원본 범용화**: 참고 원본 `raw/A-001-스플래시-정책-v0.1.md`(참고 저장소 HEAD)를 그대로 쓰지 않고, 아래만 바꾼 사본을 시나리오 입력으로 둔다.
   - 로고 글자 `Parfait`를 `Sample`로 바꾼다. 글자 목록은 `` `S` `a` `m` `p` `l` `e` ``로, "글자 **7개**"는 "글자 **6개**"로 바꾼다.
   - 작성자 `DSN-A`를 `DES-A`로 바꾼다.
   - `> 🔒 **실명 마스킹됨**: …` 인용 줄과 그 앞뒤 빈 줄 하나를 지운다(참고 저장소 공개 여부와 비공개 매핑 위치를 말하는 줄이다).
   - "정식 제품명인지" 항목의 `` `Parfait` ``를 `` `Sample` ``로 바꾼다.
   - 나머지(날짜, 3.5초, `G-001`·`A-002` 분기 서술, 연관 문서 이름, "원문에 명시되지 않은 사항")는 그대로 둔다.

   이렇게 하는 이유: 결과 트리의 `raw/`는 입력과 바이트까지 같아야 한다(raw 불변). 그런데 이슈 #15 완료 조건은 결과 트리에 참고 전용 문자열이 없어야 한다고 한다. 설계 5.6은 원본이 `tests/` 아래라 검사 대상이 아니라고 했지만, 이슈 완료 조건이 더 나중에 정해졌으므로 이슈를 따른다. 바꾸는 값은 시나리오 기대 결과(분기 상충, 3.5초 일치)에 영향이 없다. 바꾼 내용은 README "입력" 절에 표로 적는다.
3. **결과 트리 범위**: 시나리오 저장소에서 `.git/`만 뺀 전부다. `.gitignore`, `screen-spec.config.yaml`, `screen-ids.yaml`, `raw/`, `wiki/`(숨김 파일인 목록 파일 포함)가 들어간다.
4. **시나리오 저장소의 기준 ref**: 빈 첫 커밋을 만든 뒤 `git update-ref refs/remotes/origin/develop HEAD`로 기준 ref를 만든다. init은 `--base-ref origin/develop`으로 실행한다. 이렇게 하면 스킬이 인자 없이 부르는 `screen-spec lint`가 "기준 ref를 찾을 수 없다" 경고를 내지 않는다. 설정 파일도 예시와 같아진다.
5. **실행 방법**: 스킬은 마켓플레이스 설치본이 아니라 이 브랜치 체크아웃에서 불러야 한다(`claude --plugin-dir <체크아웃>/plugins/screen-spec`). 대화형 실행과 `claude -p` 실행 모두 허용한다. `-p`일 때 단일 모드 ingest의 "사용자와 논의" 단계는 프롬프트에 "분석 결과를 보여 주고 그대로 진행한다"를 넣어 대신한다. `record.md`에는 실행 방법, 명령, 플러그인 체크아웃 커밋 sha(40자리), 실행일을 적는다. 시나리오 실행자는 계획과 설계를 읽지 않은 새 세션이어야 한다. 스킬과 플러그인 문서만으로 결과가 나오는지가 이 시나리오의 검증 대상이기 때문이다.
6. **기대 결과의 판정식** (`test_scenario_tree`. `POL` = `A-001-스플래시-정책-v0.1`, `PLAN` = `A-001-스플래시-기획-v0.0.1`, `CON` = `wiki/concepts/A-001-스플래시.md`, `OQ` = `wiki/synthesis/open-questions.md`):
   - OQ 항목은 `### ` 줄부터 다음 `### ` 줄 앞까지다. `<!-- … -->` 주석 안은 항목이 아니다.
   - 상충 항목: 제목이 `^### \[\d{4}-\d{2}-\d{2}\] A-001 `에 맞고, `- **출처 A**:`와 `- **출처 B**:` 줄이 있으며, 두 줄의 링크를 합치면 `[[POL]]`과 `[[PLAN]]`이 모두 있고, `- **상태**:` 값이 `해소됨`으로 시작하지 않는다. 이런 항목이 하나 이상 있어야 한다.
   - 미확정 항목: 제목이 `^### \[2026-11-25\] A-001 `에 맞고, `- **출처**: [[PLAN]]` 줄이 있고, 상태가 `미해결`이다. 이런 항목이 정확히 5개여야 한다. 정책 원본의 "원문에 명시되지 않은 사항"으로 만든 다른 항목은 있어도 되고 세지 않는다.
   - ⚠️ 마커: CON에 `> ⚠️ ` 또는 `- ⚠️ `로 시작하고, `G-001`이나 `H-001`과 `[[open-questions]]`를 함께 담은 줄이 있다(다음 화면 상충의 마커. conventions §4는 목록형과 인용형을 같은 것으로 본다).
   - 미기획 표기: CON에 `` `H-001` 홈 (미기획) ``, `` `A-002` 로그인 (미기획) ``, `` `G-001` ``이 있다. `[[H-001`, `[[A-002`, `[[G-001`은 없다.
   - query 기록: `record.md`의 `## query` 절에 `[[A-001-스플래시]]`, `[[open-questions]]`, `미확정(상충)`이 있다.

## Review Focus

1. **ingest가 `raw/`를 고침**: 원본 이름 정리, 프론트매터 추가, 줄 끝 변환으로 `raw/`가 바뀌면 안 된다. 결과 트리의 `raw/` 파일은 입력과 바이트까지 같아야 한다. Task 3 `test_raw_is_input`이 고정한다.
2. **규칙 문서 제목 변경**: `wiki-rules.md`의 절 이름이 바뀌면, 그 절을 가리키는 스킬이 없는 절을 따르게 된다. Task 1 `test_section_refs_exist`가 고정한다.
3. **실행 중 WK-01 적중**: 원본에 역할 코드나 연락처가 있으면 스킬은 바로 고치지 말고 멈춰서 보고해야 한다. Task 1 `test_wk01_exception`이 스킬 문장을 고정한다. 시나리오 입력에는 민감 패턴이 없다(Task 2 `test_input_clean`).
4. **같은 원본을 다시 ingest**: 이미 sources 페이지가 있는 원본을 다시 정리할 때 페이지나 미결 항목을 새로 만들면 안 되고, 기존 것을 갱신해야 한다. Task 1에서 ingest 스킬 문장(`이미 정리된 원본`)과 테스트로 고정한다.
5. **설치본으로 시나리오 실행**: 마켓플레이스의 develop 설치본으로 실행하면, 이 브랜치의 스킬이 아니라 옛 스킬을 검증하게 된다. README가 `--plugin-dir`를 지시하고, Task 3 `test_record_fields`가 `record.md`에 체크아웃 커밋 sha가 있는지 확인한다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `plugins/screen-spec/skills/ingest/SKILL.md` (새) | 원본 → 위키 정리 진입점 |
| `plugins/screen-spec/skills/query/SKILL.md` (새) | 위키 질의 진입점 |
| `plugins/screen-spec/skills/lint/SKILL.md` (새) | 위키 점검·보고서 진입점 |
| `plugins/screen-spec/docs/install.md` (수정) | 위키 스킬 사용법 절, 시나리오 결과 갱신 규칙("이 저장소에서 개발할 때") |
| `tests/screen-spec/test_wiki_skills.py` (새) | 스킬 문서 구조 검사 |
| `tests/screen-spec/scenarios/ingest-query/README.md` (새) | 실행 절차 |
| `tests/screen-spec/scenarios/ingest-query/input/A-001-스플래시-정책-v0.1.md` (새) | 범용화한 정책 원본 |
| `tests/screen-spec/scenarios/ingest-query/result/**` (새) | 실행 결과 트리 |
| `tests/screen-spec/scenarios/ingest-query/record.md` (새) | 실행 기록, query 답, 체크리스트 |
| `tests/screen-spec/test_scenario_tree.py` (새) | 결과 트리 구조 단언 |
| `tests/screen-spec/lintcase.py` (수정) | `make_repo(src=)` |
| `tests/screen-spec/test_no_reference_strings.py` (수정) | 시나리오 폴더도 검사 |

경로 약어: `SCN` = `tests/screen-spec/scenarios/ingest-query/`, `RES` = `SCN/result/`.

---

### Task 1: 위키 스킬 세 개

**Files:**
- Create: `plugins/screen-spec/skills/{ingest,query,lint}/SKILL.md`
- Modify: `plugins/screen-spec/docs/install.md`(구성 절 다음에 `## 위키 스킬` 절을 새로 둔다)
- Test: `tests/screen-spec/test_wiki_skills.py`

**Interfaces:**
- Consumes: `docs/wiki-rules.md`의 제목. 인용할 절은 `공통 규칙`, `근거 우선순위`, `판본 상태 작업`, `페이지 생성 기준`, `파일명`, `ingest`, `화면 기획 문서`, `배치`, `query`, `lint`, `페이지 템플릿 공통 규약`, `open-questions`, `미확정 항목`, `이미지`, `index와 log`다.
- Produces: 스킬 이름 `ingest`, `query`, `lint`(`/screen-spec:<이름>`). `templates/wiki-claude.md`가 이미 이 이름을 가리킨다.

스킬 내용(설계 5.4. 규칙 본문은 인용만 한다):
- 공통 머리: 처음에 읽을 것(`${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`, `wiki/conventions.md`, `wiki/conventions.local.md`, `screen-spec.config.yaml`의 `wiki.*`), 템플릿 찾는 순서, 명령 실행법(PATH의 `screen-spec`, 없으면 `python3 "${CLAUDE_PLUGIN_ROOT}/bin/screen-spec"`), 위키 미초기화(WK-00)이면 `/screen-spec:init`을 안내하고 멈춘다.
- `ingest`: `description`은 원본 정리 요청과 `raw/` 경로를 줄 때를 트리거로 적는다(키워드: ingest, 위키에 정리, 소스 추가, 배치로). 본문에는 모드 판단(단일·배치), 분석 → 생성 2단계(`` `wiki-rules.md` "ingest" ``), 화면 기획 문서(`type: screen-spec`)이면 `` `wiki-rules.md` "화면 기획 문서" ``와 "미확정 항목", 계열 간 대체 관계 검토, 이미 정리된 원본(같은 stem의 sources 페이지가 있음)이면 새 페이지·미결 항목을 만들지 않고 기존 것을 갱신한다는 것, `wiki.mask_names`·`wiki.private_pages` 조건부 처리, 끝내는 조건, 배치 완료 보고 형식을 적는다.
- `query`: `description`은 위키 기반 질문, 비교, 분석, 발표 자료 요청이다. 본문에는 `` `wiki-rules.md` "query" ``와 "근거 우선순위", 부정 매칭(`해소됨`으로 시작하지 않는 항목은 모두 미결)과 미결이 걸린 결론은 조건부로 답한다는 것, 답에는 근거 페이지 링크를 단다는 것, synthesis 저장 여부 판단, 저장했을 때만 lint를 돈다는 것을 적는다.
- `lint`: `description`은 위키 점검, 위키 lint, 위키 상태 확인이다. 본문에는 `screen-spec lint --notes` 실행, 규칙별 처리(`` `wiki-rules.md` "lint" ``), 사람 판단 항목 다섯 가지, 보고서 `wiki/synthesis/lint-YYYY-MM-DD.md`(템플릿 `synthesis-lint.md`, 같은 날 두 번째면 `# N차 점검` 절), log 한 줄, 보고서를 쓴 뒤 lint를 한 번 더 돌린다는 것을 적는다.
- 세 스킬 모두 "지키는 것" 절을 둔다: `raw/`는 읽기만, 생성 파일(`wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/`) 고치지 않음, WK-01 예외, 위키 링크는 `[[파일명]]`만.

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`test_wiki_skills.py`. `SKILLS = ("ingest", "query", "lint")`)
  - `test_skills_exist`: 세 `SKILL.md`가 있고 프론트매터 `name`이 폴더 이름과 같다.
  - `test_reads_rules_and_contract`: 각 스킬에 `${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`, `wiki/conventions.md`, `wiki/conventions.local.md`가 있다.
  - 도우미 `refs(skill_text: str) -> list[str]`(`` `wiki-rules.md` "([^"]+)" `` 인용 제목 목록)와 `missing_refs(skill_text: str, rules_text: str) -> list[str]`(`rules_text`에 `^#{2,3} <제목>$` 줄이 없는 인용 제목)을 테스트 파일에 둔다.
  - `test_section_refs_exist`: 각 스킬의 `refs`가 비어 있지 않고, `missing_refs(스킬, wiki-rules.md) == []`다.
  - `test_section_refs_detect_missing`: `missing_refs('`wiki-rules.md` "없는 절"', "## ingest\n") == ["없는 절"]`이다(도우미 자체 검사).
  - `test_templates_order`: 각 스킬에서 `wiki/templates.local/`이 처음 나오는 위치가 `wiki/templates/<`나 `wiki/templates/`가 처음 나오는 위치보다 앞이다.
  - `test_wk01_exception`: 각 스킬에 `WK-01`과 `커밋하지 않는다`가 있다.
  - `test_ingest_specifics`: ingest에 `raw/`는 읽기만, `type: screen-spec`, `이미 정리된 원본`, `배치`, `"미확정 항목"` 인용이 있다.
  - `test_query_specifics`: query에 `부정 매칭`, `해소됨`, `[[open-questions]]` 또는 `open-questions.md`가 있다.
  - `test_lint_specifics`: lint에 `screen-spec lint --notes`, `wiki/synthesis/lint-YYYY-MM-DD.md`, `synthesis-lint.md`가 있다.
- [ ] **Step 2: 실패를 확인한다.** `python3 -m unittest tests/screen-spec/test_wiki_skills.py`를 실행한다. 기대: FAIL(파일 없음).
- [ ] **Step 3: 스킬을 쓴다.** 위 "스킬 내용"대로 쓴다. 스킬 작성 원칙은 `superpowers:writing-skills`를 따른다: description은 언제 쓰는지만 적고 절차를 요약하지 않는다. 본문은 `wiki-rules.md`의 절을 인용하고, 같은 규칙을 다시 풀어 쓰지 않는다. 동작 검증은 Task 3 시나리오가 맡는다.
- [ ] **Step 4: install.md를 고친다.** `## 위키 스킬` 절을 둔다. 스킬 셋의 이름, 부르는 법, 각 스킬이 끝에 lint를 돈다는 것, WK-01 예외를 적는다. "업데이트" 절의 "`ingest` 스킬로 위키에 정리하면"을 `/screen-spec:ingest`로 바꾼다.
- [ ] **Step 5: 통과를 확인한다.** 전체 스위트와 `claude plugin validate plugins/screen-spec`가 통과해야 한다. 특히 `test_package`, `test_no_reference_strings`도 통과해야 한다.
- [ ] **Step 6: 커밋한다.** `git commit -m "feat: 위키 스킬 ingest·query·lint"`

---

### Task 2: 시나리오 입력과 절차

**Files:**
- Create: `SCN/input/A-001-스플래시-정책-v0.1.md`, `SCN/README.md`
- Modify: `tests/screen-spec/lintcase.py`, `tests/screen-spec/test_no_reference_strings.py`
- Test: `tests/screen-spec/test_scenario_tree.py`(이 태스크에서는 입력 검사만 둔다)

**Interfaces:**
- Produces:
  ```python
  # lintcase
  def make_repo(tmp, edits=None, *, git=True, subdir=None, wiki=True, src=EXAMPLE)
      # src 트리를 복사한다. wiki=False는 src가 EXAMPLE일 때와 같은 뜻(src 바로 아래 wiki/ 제외)
  # test_scenario_tree
  SCN: Path; INPUT: Path; RES: Path; RECORD: Path
  ```
- 정책 원본은 참고 저장소에서 받는다: `gh api 'repos/citytexi/team-yg-pesonal-agent/contents/raw/A-001-스플래시-정책-v0.1.md' -H "Accept: application/vnd.github.raw"`. 세션 임시 폴더에 둔 뒤 "이 계획에서 정하는 것" 2대로 고친다. 줄 끝은 LF이고 UTF-8 NFC다.

README 절(정확한 명령을 적는다. 경로는 `<체크아웃>`과 `<작업 폴더>`로 쓴다):
1. `## 목적`: 설계 5.7과 이 시나리오가 확인하는 것.
2. `## 입력`: 세 파일과 출처. 정책 원본을 범용화하며 바꾼 내용 표.
3. `## 준비`: 새 빈 폴더, `git init`, 사용자 설정, 빈 커밋, `git update-ref refs/remotes/origin/develop HEAD`, `screen-spec init --app sample --prefixes A,H --base-ref origin/develop`, `screen-ids.yaml`을 예시 것으로 덮기, 입력 세 파일 복사(정책 원본은 `raw/` 바로 아래, 기획 문서와 화면 모델은 예시의 `raw/sample/A-001_스플래시/`), `git add -A && git commit`.
4. `## 실행`: 새 Claude Code 세션을 `claude --plugin-dir <체크아웃>/plugins/screen-spec`으로 연다. 계획과 설계 문서는 주지 않는다. 순서는 ① `/screen-spec:ingest raw/A-001-스플래시-정책-v0.1.md`, ② `/screen-spec:ingest raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md`, ③ `/screen-spec:query 스플래시가 끝나면 어느 화면으로 가나, 확정됐나?`다. `claude -p`로 실행할 때의 명령 예와, 분석 단계 진행 문구도 적는다. 스킬이 WK-01로 멈추면 실패로 기록하고 입력을 확인한다.
5. `## 확인과 기록`: `screen-spec lint` 출력(기대: 오류 0, 경고는 SS-20 두 줄), `.git/`을 뺀 트리를 `RES`로 복사하는 명령(`rsync -a --delete --exclude .git/ <작업 폴더>/ RES/`), `record.md` 형식(`## 실행`: 방법·명령·체크아웃 커밋 sha·실행일, `## query`: 질문과 답 원문, `## 체크리스트`: 설계 5.7 기대 결과 항목마다 통과·실패, `## lint`: 출력 원문).
6. `## 결과 갱신`: 생성 원본(`docs/wiki-conventions.md`, `templates/wiki*.md`, `templates/wiki/`)이 바뀌면 다시 ingest하지 않고 `screen-spec sync --root RES`만 실행한다. 스킬이나 운영 규칙이 바뀌어 다시 실행할 때는 `RES`를 지우고 처음부터 한다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**
  - `test_scenario_tree.py::InputTest.test_input_clean`: 입력 파일이 UTF-8 NFC이고 `\r`가 없다. `wiki.sensitive_hits(text) == []`다. `G-001`, `A-002`, `3.5`가 있고, `Parfait`·`DSN-`이 없다.
  - `InputTest.test_readme_commands`: README에 `--plugin-dir`, `git update-ref refs/remotes/origin/develop HEAD`, `--base-ref origin/develop`, `--exclude .git/`, `screen-spec sync --root`가 있다.
  - `test_no_reference_strings.py::test_scenarios_have_no_reference_strings`: `find_forbidden(REPO / "tests/screen-spec/scenarios")`가 빈 목록이다.
  - `test_lint_example.py`에 `test_make_repo_src`를 더한다: `make_repo(tmp, src=<예시 사본 폴더>)`가 예시와 같은 lint 결과 `(0, BASE_OUT)`를 낸다.
- [ ] **Step 2: 실패를 확인한다.** `-k scenario -k reference -k make_repo`를 실행한다. 기대: FAIL.
- [ ] **Step 3: 입력과 README를 쓰고 `make_repo(src=)`를 구현한다.**
- [ ] **Step 4: 설계 문서를 고친다.** 설계 5.6 마지막 줄 "시나리오 원본(…)은 `tests/screen-spec/scenarios/` 아래에 두므로 검사 대상이 아니다"를 "시나리오 정책 원본은 참고 전용 문자열을 바꾼 사본을 `tests/screen-spec/scenarios/ingest-query/input/`에 두고, 시나리오 폴더 전체를 `test_no_reference_strings`로 검사한다(#15 완료 조건)"로 바꾼다.
- [ ] **Step 5: 통과를 확인한다.** 전체 스위트가 PASS여야 한다.
- [ ] **Step 6: 커밋한다.** `git commit -m "test: ingest·query 시나리오 입력과 실행 절차"`

---

### Task 3: 시나리오 실행과 결과 트리 단언

**Files:**
- Create: `RES/**`, `SCN/record.md`
- Modify: `tests/screen-spec/test_scenario_tree.py`, `plugins/screen-spec/docs/install.md`("이 저장소에서 개발할 때"에 시나리오 갱신 규칙 한 줄)

**Interfaces:**
- Consumes: `lintcase.make_repo(src=)`, `lintcase.lint(rules=None)`, `lintcase.BASE_OUT`, `sync_cmd.run`, `wikigen.generate/settings_from_config`, `compat.load_config`, "이 계획에서 정하는 것" 6의 판정식.

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`test_scenario_tree.py::ResultTest`. 결과 트리가 없으면 `setUpClass`가 실패한다. 건너뛰지 않는다)
  - `test_raw_is_input`: `RES/raw/A-001-스플래시-정책-v0.1.md`가 `INPUT/…`과 바이트까지 같다. `RES/raw/sample/A-001_스플래시/`의 두 파일이 예시와 바이트까지 같다. `RES/raw/` 아래 파일은 이 셋뿐이다. `RES/screen-ids.yaml`은 예시와 같다.
  - `test_sources_pages`: `wiki/sources/`의 `.md` stem 집합이 `{POL, PLAN}`이다. 둘 다 프론트매터 `status: current`이고 `supersedes`·`superseded_by`가 없다. PLAN의 `sources`는 `[PLAN.md, PLAN.screen.yaml]`을 포함한다.
  - `test_concept_page`: CON이 있고 프론트매터 `sources`에 `POL.md`와 `PLAN.md`가 모두 있다.
  - `test_conflict_marked`: ⚠️ 마커와 상충 항목 판정식(정하는 것 6)이 참이다.
  - `test_unconfirmed_items`: 미확정 항목이 정확히 5개다.
  - `test_unplanned_screens`: 미기획 표기 판정식이 참이다.
  - `test_lint_clean`: `make_repo(tmp, src=RES)` 뒤 `lint(root, first, rules=None)`이 `(0, BASE_OUT)`다.
  - `test_result_generated`: `RES` 사본에 `sync_cmd.run(root)`을 실행하면 stdout 줄이 비어 있다. `wikigen.generate(settings_from_config(RES 설정))`의 각 값이 `RES`의 파일 바이트와 같다(설계 5.8 "결과 트리에도 같은 테스트").
  - `test_log_entries`: `wiki/log.md`에 `## [YYYY-MM-DD] ingest | ` 줄이 2개, `## [YYYY-MM-DD] query | ` 줄이 1개 이상 있다.
  - `test_record_fields`: `record.md`에 `## 실행`, `## query`, `## 체크리스트`, `## lint` 절이 있다. `## 실행`에 40자리 16진 sha와 `--plugin-dir`가 있다. query 판정식(정하는 것 6)이 참이다. `## 체크리스트`에 `실패`가 없다.
- [ ] **Step 2: 실패를 확인한다.** `python3 -m unittest tests/screen-spec/test_scenario_tree.py`를 실행한다. 기대: `ResultTest`가 FAIL(결과 트리 없음)이다. `InputTest`는 PASS다.
- [ ] **Step 3: 시나리오를 실행한다.** 계획과 설계를 읽지 않은 새 실행자(새 Claude Code 세션이나 `claude -p`)가 `SCN/README.md`를 그대로 따른다. 지금까지의 커밋을 체크아웃한 상태에서 실행한다. 실행자에게는 README 경로만 준다.
- [ ] **Step 4: 기록한다.** README "확인과 기록"대로 `RES`를 채우고 `record.md`를 쓴다. 체크리스트에 실패가 있으면 결과를 고치지 않는다. 원인을 판단해 스킬(Task 1 파일)이나 README를 고치고, `RES`를 지운 뒤 Step 3부터 다시 한다. 결과 트리를 손으로 고쳐 테스트를 맞추지 않는다. 다시 실행했으면 그 횟수와 고친 것을 `record.md` `## 실행`에 적는다.
- [ ] **Step 5: 통과를 확인한다.** 전체 스위트가 PASS여야 한다. `test_no_reference_strings`의 시나리오 검사도 통과해야 한다(결과 트리 포함).
- [ ] **Step 6: install.md에 한 줄 더한다.** "이 저장소에서 개발할 때"에 다음을 적는다. 생성 원본을 바꾸면 `screen-spec sync --root tests/screen-spec/scenarios/ingest-query/result`를 실행한다. 스킬이나 운영 규칙을 바꾸면 시나리오를 다시 실행한다(README "결과 갱신").
- [ ] **Step 7: 커밋한다.** `git commit -m "test: A-001 ingest·query 시나리오 결과와 구조 단언"`

---

## 끝난 뒤

- 푸시와 PR 생성은 사용자가 요청할 때만 한다(git-flow). PR 제목은 `feat: 위키 스킬 ingest·query·lint와 시나리오 (#6 PR 3)`다.
- PR 본문에 적을 것:
  - `Closes #15`, `Refs #6`.
  - "이 계획에서 정하는 것" 요약. 특히 정책 원본 범용화(2)가 설계 5.6 문장과 다르다는 것과 그 이유를 적는다.
  - 시나리오 결과 요약: 체크리스트, query 답 한 줄, lint 출력, 다시 실행한 횟수.
  - 릴리스 메모: PR 1~3을 함께 0.2.0으로 릴리스한다. 이 PR은 스킬 셋을 처음 더한다. #16의 세 항목(WK-01 정규식, 은퇴 묘비, develop 버전 표기)을 릴리스 전에 정한다.
- 다음 작업은 #16 정리, 그다음 PR 4(`screen-spec oq`, WK-13, `sync-open-questions`, `Closes #6`)다.
