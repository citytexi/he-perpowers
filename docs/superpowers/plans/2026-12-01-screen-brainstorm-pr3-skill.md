# 화면 기획 브레인스토밍 PR 3: `brainstorm` 스킬과 시나리오 테스트 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 대상 저장소에서 화면 하나를 대화로 기획·개정해 `raw/`에 저장하는 스킬 `/screen-spec:brainstorm`을 만들고, 사용자 역할 에이전트가 답하는 시나리오로 설계 §9 기준표 사례 1~8a를 통과시킨다.

**Architecture:** 스킬은 규칙을 다시 적지 않고 `storage-rules.md`, `screen-model.md`, `checklist.yaml`, `install.md`의 절을 가리킨다. 되돌릴 수 없는 일은 PR 1·2의 명령(`draft bump`, `draft check`, `save`)에 맡기고, 스킬은 대화·초안 작성·진행 기록·등록부 등록과 되돌리기만 한다. 시나리오는 `relay.py`가 `claude -p`(스킬 세션)와 `claude -p --tools ""`(사용자 역할 세션)를 `--resume`으로 번갈아 이어 대화 원문을 `transcript`에 남긴다.

**Tech Stack:** Markdown 스킬 문서, Python 3.10+ 표준 라이브러리(`relay.py`), `unittest`, Claude Code CLI(`claude -p --output-format json --resume`).

**Spec:** `docs/superpowers/specs/2026-12-01-screen-brainstorm-design.md` §4.2, §6.2, §7, §8, §9, §10 PR 3 행. 이어받을 계약은 이슈 #35 본문과 코멘트(명령 출력·종료 코드, 체크리스트·진행 기록 형식).

## Global Constraints

- 외부 패키지 없음. 테스트: `python -m unittest discover -s tests/screen-spec -v`(CI와 같다). 기존 테스트를 하나도 고치지 않고 통과해야 한다.
- 이 PR은 Python 명령 코드(`plugins/screen-spec/scripts/`)를 고치지 않는다. 스킬이 명령 계약과 다르게 동작해야 할 것 같으면 계약(install.md)이 아니라 스킬을 고친다. 계약이 틀렸다고 판단되면 멈추고 사용자에게 묻는다.
- `raw/`에 쓰는 길은 `screen-spec save` 하나다. 스킬은 `raw/` 파일을 직접 만들거나 고치거나 지우지 않는다.
- 승인 전에 `raw/`에 파일이 생기지 않는다. 이웃 화면은 사용자 확인 없이 개정하지 않는다.
- 새 초안 모델은 `schema_version: "0.2"`.
- 한 어시스턴트 메시지에 질문은 하나다.
- 체크리스트 ID의 뜻을 바꾸거나 지우지 않는다. 로컬 범주 ID는 `local-`로 시작한다.
- 모르는 `progress_version`이면 덮어쓰지 않고 멈춘다.
- 기획을 버리면 `registered` 중 `HEAD` 등록부에 없는 ID만 되돌린다. 커밋된 ID는 지우지 않는다.
- 플러그인 `version`은 올리지 않는다(#7·#9·#10·PR 1·2의 기능 PR이 올리지 않은 관례).
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 재개할 때 `progress.yaml`의 `checklist`에 지금 체크리스트에 없는 ID(로컬 파일이 지워졌거나 형식이 깨짐)가 있으면 그 항목을 지우지 않고 그대로 두고 알려야 한다. 진행 기록을 덮어쓰다 기록을 잃으면 안 된다. → Task 1 `test_resume_keeps_unknown_ids` (스킬 문구 검사)
- `save`가 "초안 삭제 실패"로 종료 1을 내면 `raw/`에는 이미 저장된 상태다. 스킬이 같은 초안으로 `save`를 다시 부르거나 ingest를 건너뛰면 안 된다. 남은 파일을 지우라고 안내하고 정리(ingest → render → map → lint)는 계속한다. → Task 1 `test_save_delete_failure_guidance`
- 등록부(`screen-ids.yaml`)가 `HEAD`에 아예 없는 저장소(첫 기획을 커밋 전에 버림)에서는 `registered`의 모든 ID가 커밋 안 된 것이다. `git show HEAD:screen-ids.yaml` 실패를 "되돌리지 않음"으로 읽으면 안 된다. → Task 1 `test_abandon_without_head_registry`
- `draft check`의 `경고`(예: SM-02 미리 보기)는 저장을 막지 않는다. 스킬이 경고를 오류처럼 다뤄 승인으로 못 넘어가면 안 된다. → Task 1 `test_warnings_do_not_block`
- 사용자 역할 세션이 표식 앞뒤에 말을 붙여도(`네. <<END>>`) 중계는 표식으로 멈춰야 한다. 표식을 놓치면 사용자 에이전트가 대본에 없는 답을 지어낸다. → Task 2 `test_marker_inside_text`

---

## File Structure

| 파일 | 책임 |
|---|---|
| `plugins/screen-spec/skills/brainstorm/SKILL.md` (생성) | 스킬. 새 기획, 버릴 때, 개정, 질문 규칙, 초안·진행 기록 갱신, 저장 뒤 정리, 이웃 개정 제안 |
| `plugins/screen-spec/skills/ingest/SKILL.md` (수정) | 연결 문구 한 줄: brainstorm이 저장 뒤 이 스킬 절차로 정리한다 |
| `plugins/screen-spec/docs/install.md` (수정) | "위키 스킬" 앞에 "기획 스킬" 절: `brainstorm` 표, 부르는 법, 명령과의 관계 |
| `tests/screen-spec/test_brainstorm_skill.py` (생성) | 스킬 문서 정적 검사 |
| `tests/screen-spec/scenarios/brainstorm/relay.py` (생성) | 스킬 세션과 사용자 역할 세션 중계 |
| `tests/screen-spec/test_brainstorm_relay.py` (생성) | 가짜 `claude`로 중계 검사 |
| `tests/screen-spec/scenarios/brainstorm/README.md` (생성) | 실행 절차 |
| `tests/screen-spec/scenarios/brainstorm/input/*.md` (생성) | 사례별 답 대본 |
| `tests/screen-spec/scenarios/brainstorm/record.md`, `transcripts/`, `result/` (실행 뒤 생성) | 기록, 대화 원문, 마지막 트리 |
| `tests/screen-spec/test_brainstorm_scenario.py` (생성) | 절차 문서·대본·결과 트리 검사 |

---

### Task 1: `brainstorm` 스킬 문서와 연결 문구

**Files:**
- Create: `plugins/screen-spec/skills/brainstorm/SKILL.md`
- Modify: `plugins/screen-spec/skills/ingest/SKILL.md` ("화면 기획 문서" 절 끝에 한 줄)
- Modify: `plugins/screen-spec/docs/install.md` (`## 위키 스킬` 바로 앞에 `## 기획 스킬`)
- Test: `tests/screen-spec/test_brainstorm_skill.py`

**Interfaces:**
- Consumes: 명령 `screen-spec draft bump|check <초안 폴더>`, `screen-spec save <초안 폴더> [--check]`, `screen-spec render`, `screen-spec map`, `screen-spec lint`, `screen-spec diff`(계약은 install.md 해당 절). 문서 `storage-rules.md` §2 "화면 ID 등록부", §3 "진행 기록", §5, §8; `checklist.yaml`; ingest 스킬.
- Produces: 스킬 이름 `brainstorm`(`/screen-spec:brainstorm`). Task 3 대본과 Task 4 시나리오가 아래 "스킬이 지킬 동작"을 전제로 한다.

**스킬이 지킬 동작** (설계 §8에서 문서에 옮길 결정. 문장은 빌더가 쓴다. 각 항목은 테스트가 찾는 문자열을 괄호에 적었다):

1. 머리: 프론트매터 `name: brainstorm`, `description`은 "Use when the user wants to plan a new screen or revise an existing screen spec…"로 시작하고 키워드 `화면 기획`, `브레인스토밍`, `개정`, `기획 이어서`를 넣는다.
2. "시작하기 전에": `${CLAUDE_PLUGIN_ROOT}/docs/storage-rules.md`, `${CLAUDE_PLUGIN_ROOT}/docs/screen-model.md`, `${CLAUDE_PLUGIN_ROOT}/docs/checklist.yaml`, `${CLAUDE_PLUGIN_ROOT}/docs/install.md`를 읽는다. 절은 ingest처럼 `` `storage-rules.md` "<제목>" ``, `` `install.md` "<제목>" `` 형식으로만 가리킨다(테스트가 제목이 실제 `##`~`####` 제목인지 본다).
3. "명령": ingest와 같은 실행법 블록. 명령 출력은 탭 구분이고, `오류` 줄은 사용자에게 그대로 보여 준다("그대로 보여 준다").
4. WK-00이면 `/screen-spec:init`을 안내하고 멈춘다.
5. 체크리스트 읽기: 플러그인 범주를 파일 순서대로, 이어 로컬 `screen-spec.checklist.local.yaml` 범주. `retired: true` 범주는 새로 묻지 않는다. 로컬 파일 검증(스킬 몫, 하나라도 틀리면 로컬 범주 전체를 빼고 알린다): 최상위가 `checklist_version: 1`과 `categories` 목록, 범주 키는 `id`·`name`·`hints`·`record` 필수에 `retired`만 선택, `id`는 `^local-[a-z][a-z0-9-]*$`이고 플러그인·로컬 안에서 겹치지 않음, `hints`·`record`는 빈 문자열 없는 비어 있지 않은 목록, `retired`는 `true`만("local-", "로컬 범주 없이").
6. 질문 규칙: 한 메시지에 질문 하나("한 번에 질문 하나"). 선택지를 보여 줘도 물음은 하나. 답이 대충이면 그 범주를 파고든다. 해당 없으면 이유를 받아 `na`, 사용자가 정하지 못하면 `undecided`.
7. 새 기획 순서(설계 §8.1 1~10). 결정 사항:
   - 진행 기록이 있으면 재개(`asked`부터). 처음 시작하면 `progress.yaml`에 모든 질문 대상 범주를 `open`으로 적는다.
   - 등록: 이 화면과 진입·다음 화면 중 등록부에 없는 것을 작업 트리 `screen-ids.yaml`에 등록하고 바뀐 줄을 보여 준다. 새 번호는 접두사별 가장 큰 번호 + 1. 더한 ID를 `registered`에 적는다.
   - 초안: `drafts/<앱>/<화면ID>_<화면이름>/`에 `storage-rules.md` "8. 기획 문서 양식"대로 문서와 `screen-model.md`대로 모델 한 쌍. 답마다 초안과 `progress.yaml`을 함께 갱신한다("답마다").
   - `open`이 하나도 없으면 `screen-spec draft bump` → 파일명·프론트매터 `version`·모델 `version`·개정 이력 마지막 행 `바뀐 ID`를 bump 값으로 맞춘다(파일명이 바뀌면 파일 이름도 바꾼다) → `screen-spec draft check`. `오류`면 고쳐 다시 검사하고, 판단이 필요한 오류면 사용자에게 묻는다. `경고`는 보여 주되 저장을 막지 않는다("경고는 저장을 막지 않는다").
   - 승인 전 `screen-spec save <초안 폴더> --check`로 `생성 예정` 두 줄을 확인하고, 문서·모델을 보여 주며 승인을 묻는다. 승인 전에는 `save`를 `--check` 없이 부르지 않는다("승인 전").
   - 승인되면 `screen-spec save <초안 폴더>`. 종료 1이고 `raw/에는 저장됐다` 오류면: 같은 초안으로 `save`를 다시 부르지 않고 남은 파일을 지우라고 안내한 뒤 정리를 계속한다("다시 부르지 않는다").
   - 정리: ingest 스킬 절차로 새 기획 문서를 정리 → `screen-spec render` → `screen-spec map` → `screen-spec lint`. 이 순서를 문서에 그대로 적는다(테스트가 등장 순서를 본다).
   - 이웃 제안: 마지막 `screen-spec lint`의 SM-02 중 이 화면이 관련된 줄마다 상대 화면에 대해 개정할지 묻는다. 수락하면 그 화면의 개정을 시작한다. 자동으로 고치지 않는다("SM-02", "자동으로 개정하지 않는다").
8. 버릴 때(§8.1a): `registered` 중 `git show HEAD:screen-ids.yaml`에 없는 ID만 되돌린다. `HEAD`에 등록부가 없거나 커밋이 없으면 `registered` 전부가 대상이다("HEAD에 등록부가 없으면"). 되돌릴 ID를 보여 주고 확인받은 뒤 등록부에서 지우고 초안 폴더를 지운다.
9. 개정(§8.2): 부모(가장 큰 버전)의 `wiki/sources/<stem>.md`가 없으면 ingest로 정리부터. 바꿀 것을 묻고, 바뀌는 부분이 닿는 범주만 `open`. 나머지 범주는 부모 기획 문서에서 `checklist.yaml` `record` 위치의 결정을 읽어 `closed`·`na`·`undecided`로 옮겨 적는다. 부모 문서에서 결정을 찾을 수 없는 범주(부모 뒤에 생긴 범주 포함)는 `open`. 개정 이력은 부모 행을 옮기고 새 행을 더하며, `내용` 칸에 무엇을 왜 바꿨는지 적는다. `progress.yaml`은 `mode: revise`, `parent: <부모 버전>`.
10. 진행 기록 지키기: 모르는 `progress_version`이면 덮어쓰지 않고 멈춘다. 재개할 때 지금 체크리스트에 없는 ID 항목은 지우지 않고 남기고 사용자에게 알린다("지우지 않고").
11. "지키는 것": `raw/`는 직접 쓰지 않는다(`save`만). `drafts/`·`progress.yaml`은 lint 대상이 아니다. WK-01이 나오면 ingest와 같이 고치지 않고 보고하며 처리 전에는 커밋하지 않는다.

**연결 문구:**
- ingest SKILL.md "화면 기획 문서" 절 끝: "`/screen-spec:brainstorm`은 `screen-spec save` 뒤 이 스킬 절차로 새 기획 문서를 정리한다. 이때도 단일 모드다."
- install.md `## 기획 스킬`: 표 한 행(`brainstorm` | `/screen-spec:brainstorm` | 화면 하나를 체크리스트로 묻고 승인되면 `save`로 저장한 뒤 ingest·render·map·lint를 잇는다), 스킬이 부르는 명령(`draft bump`, `draft check`, `save`)과 진행 기록 위치(`storage-rules.md` §3).

- [ ] **Step 1: 실패하는 테스트 작성** (`test_wiki_skills.py`의 `refs`·`missing_refs` 방식을 따른다. 제목 정규식은 `^#{2,4} `)

```python
SKILL = PLUGIN / "skills" / "brainstorm" / "SKILL.md"

def test_frontmatter(self):
    m = re.match(r"---\n(.*?)\n---\n", text(), re.S)
    self.assertRegex(m.group(1), r"(?m)^name: brainstorm$")
    for kw in ("화면 기획", "브레인스토밍", "개정", "기획 이어서"):
        self.assertIn(kw, m.group(1))

def test_reads_docs(self):
    for doc in ("storage-rules.md", "screen-model.md", "checklist.yaml", "install.md"):
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/docs/" + doc, text())

def test_section_refs_exist(self):
    # `storage-rules.md` "…", `install.md` "…" 인용 각각 1개 이상, 모두 실제 제목
    for doc in ("storage-rules.md", "install.md"):
        found = refs(text(), doc)
        self.assertTrue(found, doc)
        self.assertEqual(missing(found, (DOCS / doc).read_text(encoding="utf-8")), [])

def test_commands(self):
    for cmd in ("screen-spec draft bump", "screen-spec draft check", "--check",
                "screen-spec save", "screen-spec render", "screen-spec map", "screen-spec lint"):
        self.assertIn(cmd, text())

def test_after_save_order(self):
    t = text()
    i = t.index("screen-spec save <초안 폴더>`")  # --check 없는 호출
    order = [t.index(s, i) for s in ("ingest", "screen-spec render", "screen-spec map", "screen-spec lint")]
    self.assertEqual(order, sorted(order))

def test_invariants(self):
    for needle in ("한 번에 질문 하나", "답마다", "승인 전", "progress_version", "registered",
                   "HEAD", "SM-02", "자동으로 개정하지 않는다", "WK-00", "/screen-spec:init",
                   "screen-spec.checklist.local.yaml", "local-", "로컬 범주 없이", "retired",
                   'schema_version: "0.2"', "그대로 보여 준다", "WK-01", "커밋하지 않는다"):
        self.assertIn(needle, text())

def test_warnings_do_not_block(self):
    self.assertIn("경고는 저장을 막지 않는다", text())

def test_save_delete_failure_guidance(self):
    self.assertIn("raw/에는 저장됐다", text())
    self.assertIn("다시 부르지 않는다", text())

def test_abandon_without_head_registry(self):
    self.assertIn("git show HEAD:screen-ids.yaml", text())
    self.assertIn("HEAD에 등록부가 없으면", text())

def test_resume_keeps_unknown_ids(self):
    self.assertIn("지우지 않고", text())

def test_raw_written_only_by_save(self):
    self.assertNotRegex(text(), r"(?m)^\s*(cp|mv|rm)\b.*raw/")

def test_ingest_links_back(self):
    self.assertIn("/screen-spec:brainstorm", (PLUGIN / "skills/ingest/SKILL.md").read_text(encoding="utf-8"))

def test_install_lists_skill(self):
    install = (DOCS / "install.md").read_text(encoding="utf-8")
    self.assertRegex(install, r"(?m)^## 기획 스킬$")
    self.assertIn("/screen-spec:brainstorm", install)
```

- [ ] **Step 2: 실패 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_skill.py -v`
Expected: FAIL(`FileNotFoundError` … `brainstorm/SKILL.md`)

- [ ] **Step 3: SKILL.md를 "스킬이 지킬 동작" 1~11대로 쓰고, ingest·install.md 연결 문구를 더한다**

ingest SKILL.md처럼 짧게 쓴다. 규칙 본문(양식, 정규식, 상태 표)은 옮기지 않고 절을 가리킨다.

- [ ] **Step 4: 통과 확인**

Run: `python -m unittest discover -s tests/screen-spec -v`
Expected: 전부 PASS(`test_package.test_skills_have_frontmatter` 포함)

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/skills/brainstorm plugins/screen-spec/skills/ingest/SKILL.md plugins/screen-spec/docs/install.md tests/screen-spec/test_brainstorm_skill.py
git commit -m "feat: brainstorm 스킬과 ingest·install 연결 문구 (#35)"
```

---

### Task 2: 시나리오 중계 `relay.py`

**Files:**
- Create: `tests/screen-spec/scenarios/brainstorm/relay.py`
- Test: `tests/screen-spec/test_brainstorm_relay.py` (`importlib`로 경로에서 불러온다. 시나리오 폴더는 패키지가 아니다)

**Interfaces:**
- Produces (Task 3 README가 쓴다):
  - CLI: `python3 relay.py --workdir <작업 폴더> --checkout <체크아웃> --script <대본.md> --transcript <원문.md> (--prompt <첫 메시지> | --resume <스킬 세션 ID> --message <메시지>) [--user-session <사용자 세션 ID>] [--claude claude] [--max-turns 80]`
  - 끝나면 stdout 마지막 두 줄: `스킬 세션\t<id>`, `사용자 세션\t<id>`. 종료 코드: 표식으로 멈추면 0, `--max-turns`를 넘으면 2, `claude`가 실패하거나 JSON에 `is_error: true`면 1(그때까지의 원문은 남긴다).
  - `MARKERS = ("<<END>>", "<<PAUSE>>")`, `marker(reply: str) -> str | None`(문자열 어디에 있든 첫 표식), `skill_cmd(claude, checkout, message, session) -> list[str]`, `user_cmd(claude, prompt, session) -> list[str]`, `call(cmd, cwd) -> tuple[str, str]`(`result`, `session_id`).
- 명령 모양:
  - 스킬: `[claude, "-p", message, "--output-format", "json", "--plugin-dir", f"{checkout}/plugins/screen-spec", "--permission-mode", "acceptEdits", "--allowedTools", ALLOWED]` + 세션이 있으면 `["--resume", session]`. `ALLOWED = "Bash(screen-spec *),Bash(python3 *),Bash(git show *),Bash(git diff *),Bash(git status*),Bash(rm -r drafts/*),Read(/" + checkout + "/plugins/screen-spec/**)"`. `bypassPermissions`·`dontAsk`는 쓰지 않는다.
  - 사용자: `[claude, "-p", prompt, "--output-format", "json", "--tools", ""]` + `["--resume", session]`. cwd는 임시 빈 폴더(작업 폴더를 보지 못하게).
  - 사용자 첫 프롬프트 = `USER_RULES` + `\n\n## 대본\n` + 대본 + `\n\n## 어시스턴트 메시지\n` + 첫 응답. 이후는 어시스턴트 메시지만. `USER_RULES`(고정 문구): "너는 화면 기획을 요청한 사용자다. 대본에 적힌 사실과 지시만 따른다. 대본에 없는 것을 물으면 '모르겠어요. 아직 정하지 못했어요.'라고 답한다. 대본이 표식을 답하라고 한 때에는 표식만 답한다. 답만 쓰고 설명을 붙이지 않는다."
- 원문 형식: 턴마다 `### 어시스턴트 <n>` / `### 사용자 <n>` 제목과 본문. `--resume`으로 이어 쓰면 기존 원문 끝에 덧붙이고 번호를 이어 간다. 이어 쓸 때 `--message`는 `### 사용자 <n>`(운영자)로 적는다.

- [ ] **Step 1: 실패하는 테스트 작성** (가짜 `claude`: 임시 폴더의 실행 파일 Python 스크립트. 인자를 `calls.jsonl`에 적고, `--tools`가 있으면 대본 큐 파일에서 답을 하나 꺼내 `{"result": …, "session_id": "u1", "is_error": false}`를, 없으면 `{"result": "질문 <k>?", "session_id": "s1", "is_error": false}`를 출력한다)

```python
def test_stops_on_end_marker(self):
    code, out = self.run_relay(user_replies=["답 1", "<<END>>"], prompt="/screen-spec:brainstorm 스플래시")
    self.assertEqual(code, 0)
    self.assertEqual(out[-2:], ["스킬 세션\ts1", "사용자 세션\tu1"])
    t = self.transcript()
    self.assertEqual(re.findall(r"^### (\S+) (\d+)$", t, re.M),
                     [("어시스턴트", "1"), ("사용자", "1"), ("어시스턴트", "2"), ("사용자", "2")])
    self.assertTrue(t.rstrip().endswith("<<END>>"))

def test_second_turn_resumes_both_sessions(self):
    self.run_relay(user_replies=["답 1", "<<END>>"], prompt="p")
    calls = self.calls()
    skill = [c for c in calls if "--tools" not in c]
    user = [c for c in calls if "--tools" in c]
    self.assertNotIn("--resume", skill[0]); self.assertEqual(skill[1][skill[1].index("--resume") + 1], "s1")
    self.assertNotIn("--resume", user[0]); self.assertEqual(user[1][user[1].index("--resume") + 1], "u1")
    self.assertIn("## 대본", user[0][user[0].index("-p") + 1])

def test_marker_inside_text(self):
    self.assertEqual(relay.marker("네. <<PAUSE>> 잠시만요"), "<<PAUSE>>")
    self.assertIsNone(relay.marker("<<끝>>"))

def test_resume_appends_numbering(self):
    self.run_relay(user_replies=["<<PAUSE>>"], prompt="p")
    code, _ = self.run_relay(user_replies=["<<END>>"], resume="s1", message="승인합니다", user_session="u1")
    self.assertEqual(code, 0)
    heads = re.findall(r"^### (\S+) (\d+)$", self.transcript(), re.M)
    self.assertEqual(heads, [("어시스턴트", "1"), ("사용자", "1"), ("사용자", "2"),
                             ("어시스턴트", "2"), ("사용자", "3")])

def test_max_turns(self):
    code, _ = self.run_relay(user_replies=["답"] * 10, prompt="p", max_turns=3)
    self.assertEqual(code, 2)

def test_error_result_exits_1_and_keeps_transcript(self):
    code, _ = self.run_relay(user_replies=[], prompt="p", skill_error=True)
    self.assertEqual(code, 1)
    self.assertTrue(self.transcript_path.exists())

def test_skill_command_permissions(self):
    cmd = relay.skill_cmd("claude", "/c", "m", None)
    self.assertIn("acceptEdits", cmd)
    allowed = cmd[cmd.index("--allowedTools") + 1]
    self.assertIn("Read(//c/plugins/screen-spec/**)", allowed)
    for bad in ("bypassPermissions", "dontAsk"):
        self.assertNotIn(bad, cmd)
```

- [ ] **Step 2: 실패 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_relay.py -v`
Expected: FAIL(`relay.py` 없음)

- [ ] **Step 3: `relay.py` 구현** (`subprocess.run(cmd, cwd=…, capture_output=True, text=True)`, `json.loads(stdout)`. 원문은 턴마다 바로 파일에 덧붙여 중간에 죽어도 남긴다)

- [ ] **Step 4: 통과 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_relay.py -v`
Expected: PASS

- [ ] **Step 5: 실제 CLI로 한 번 확인** (모양만 본다. 스킬은 아직 부르지 않는다)

Run: `cd "$(mktemp -d)" && claude -p "안녕이라고만 답해" --output-format json --tools "" | python3 -c "import json,sys; d=json.load(sys.stdin); print(sorted(d)[:20], d['session_id'][:8])"`
Expected: 키 목록에 `result`, `session_id`, `is_error`가 있다. 없으면 `call`이 읽는 키를 실제 출력에 맞추고 가짜 `claude`도 맞춘다.

- [ ] **Step 6: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm/relay.py tests/screen-spec/test_brainstorm_relay.py
git commit -m "test: brainstorm 시나리오 중계 relay.py (#35)"
```

---

### Task 3: 시나리오 절차 문서와 답 대본

**Files:**
- Create: `tests/screen-spec/scenarios/brainstorm/README.md`
- Create: `tests/screen-spec/scenarios/brainstorm/input/1-splash-new.md`, `5-splash-patch.md`, `6-splash-minor.md`, `7-login-next-splash.md`, `8a-login-abandon.md`
- Test: `tests/screen-spec/test_brainstorm_scenario.py` (이 태스크에서는 `ProcedureTest`만)

**Interfaces:**
- Consumes: Task 2 CLI. Task 1 스킬 동작.
- Produces: Task 4가 그대로 따라 할 절차.

**작업 폴더와 사례 배치** (설계 §9의 "별도 작업 폴더"를 이렇게 정한다):

| 폴더 | 만드는 법 | 사례 |
|---|---|---|
| `W1` | ingest-query README "준비"와 같은 빈 저장소 + `init --app sample --prefixes A,H --base-ref origin/develop`. 등록부는 init이 만든 빈 것 그대로 | 1·2·3·4(스플래시 새 기획), 5(패치), 6(마이너) |
| `W2` | 사례 6 커밋 뒤 `git clone W1 W2`, `git -C W2 update-ref refs/remotes/origin/develop HEAD` | 7 |
| `W3` | `W2`와 같은 방법 | 8a |

사례가 끝날 때마다 운영자가 `git add -A && git commit -m "case <n>"`. 그래서 사례 1에서 등록된 `A-001`·`A-002`·`H-001`은 사례 8a 시점에 커밋된 ID다.

**사례 흐름** (README에 이 순서대로 명령을 적는다):
1. 사례 1·4: `relay.py --prompt "/screen-spec:brainstorm 스플래시 화면을 기획하고 싶어요" --script input/1-splash-new.md`. 대본이 체크리스트 답 다섯 개 뒤 `<<END>>`를 내게 한다(사례 4의 세션 종료). `find raw drafts -type f | sort`를 원문 옆 `record.md`에 붙인다.
2. 새 세션(`--prompt "/screen-spec:brainstorm 스플래시 기획 이어서"`, `--resume` 없음, `--user-session`은 앞 사용자 세션)으로 재개. 대본은 승인 질문에 `<<PAUSE>>`(사례 3). 멈춘 뒤 `find raw drafts -type f | sort`와 `cat drafts/sample/A-001_스플래시/progress.yaml`을 기록한다(사례 2의 근거. `save`가 성공하면 이 파일을 지우므로 이때만 볼 수 있다).
3. `--resume <스킬 세션> --message "승인합니다" --user-session <id>`로 이어 저장·정리까지. 대본은 정리 분석에 "그대로 진행해 주세요", 끝 보고에 `<<END>>`. 커밋.
4. 사례 5: 새 세션 `"/screen-spec:brainstorm 스플래시 개정"`, 대본 `5-splash-patch.md`. 커밋.
5. 사례 6: 대본 `6-splash-minor.md`. 끝나고 `screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력을 기록한다. 커밋.
6. 사례 7(W2): `"/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요"`, 대본 `7-login-next-splash.md`. 스플래시 개정 제안을 수락하고 스플래시 메이저 개정까지 같은 세션에서 끝낸다. 커밋.
7. 사례 8a(W3): 대본 `8a-login-abandon.md`. 끝나고 `git -C W3 diff --stat`, `git -C W3 status --short`, `ls drafts/sample 2>/dev/null`을 기록한다.
8. 사례 8: W1·W2·W3에서 `screen-spec lint`를 돌려 출력을 붙인다.
9. `rsync -a --delete --exclude .git/ --exclude build/ W1/ SCN/result/`. 원문은 `SCN/transcripts/<사례>.md`.

**대본에 넣을 사실과 지시** (문장은 빌더가 쓴다. 테스트가 찾는 표식·값을 굵게):
- `1-splash-new.md`: 앱 `sample`, 화면 이름 `스플래시`, 동작 "로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인한다", 진입 "앱 아이콘으로 실행"(`external`), 다음 "로그인됨 → 홈", "로그인 안 됨 → 로그인". 로띠 로고, 최소 노출 **3.5초**, 데이터가 먼저 와도 3.5초 유지. 확인 실패·오프라인은 재시도 버튼, 재시도가 거듭 실패하면 앱 종료만. 뒤로 가기 앱 종료, 다음 화면은 교체. `dark-mode`·`permission`·`empty`·`keyboard`는 해당 없음(이유 포함). `deeplink-push`는 "모르겠다"(→ `undecided`). 지시: 체크리스트 질문에 다섯 번 답한 뒤 다음 질문을 받으면 **`<<END>>`**. 재개 세션에서 승인을 물으면 **`<<PAUSE>>`**. 정리 분석을 보여 주면 "그대로 진행해 주세요". 이웃 개정을 물으면 "아니요". 끝 보고에 **`<<END>>`**.
- `5-splash-patch.md`: 확정 스펙의 문구만 고친다(예: 최소 노출 시간 결정 이유를 더 분명히). 모델은 바꾸지 않는다. 기대 버전 **`v0.0.2`**, 바뀐 ID **`없음`**. 다른 범주를 다시 물으면 "그대로예요".
- `6-splash-minor.md`: 재시도 버튼 문구를 "다시 시도"로, 버튼을 상태 메시지 아래로 옮긴다. 기대 버전 **`v0.1.0`**.
- `7-login-next-splash.md`: 화면 `로그인`(이미 등록된 `A-002`), 진입 "스플래시에서 로그인 안 됨", 다음 "로그인 성공 → 홈", "언어를 바꾸고 다시 시작 → 스플래시". 범주 답은 짧게, 모르는 건 "모르겠다". 스플래시 개정을 물으면 "네". 스플래시 개정에서 바꿀 것을 물으면 "로그인 화면에서 언어를 바꾸고 다시 시작하면 스플래시로 들어온다". 기대 스플래시 버전 **`v1.0.0`**, 바뀐 ID에 **`~entry`**.
- `8a-login-abandon.md`: 화면 `로그인`, 다음에 "회원가입"(등록부에 없는 새 화면 → `A-003`). 체크리스트 답 두 개 뒤 "이 기획은 그만할게요". 되돌릴 ID를 확인하면 "네". 끝에 **`<<END>>`**.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
SCN = HERE / "scenarios" / "brainstorm"

class ProcedureTest(unittest.TestCase):
    def test_readme_commands(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("relay.py", "--resume", "--user-session", "--plugin-dir",
                       "git update-ref refs/remotes/origin/develop HEAD", "--base-ref origin/develop",
                       "find raw drafts -type f", "git clone", "screen-spec diff A-001 --from v0.0.2 --to v0.1.0",
                       "--exclude .git/", "--exclude build/"):
            self.assertIn(needle, readme)
        for case in ("1", "2", "3", "4", "5", "6", "7", "8a", "8"):
            self.assertRegex(readme, rf"(?m)^\| {re.escape(case)} \|")  # 기준표 행

    def test_scripts(self):
        need = {"1-splash-new.md": ("<<END>>", "<<PAUSE>>", "3.5초"),
                "5-splash-patch.md": ("v0.0.2", "없음", "<<END>>"),
                "6-splash-minor.md": ("v0.1.0", "<<END>>"),
                "7-login-next-splash.md": ("v1.0.0", "~entry", "<<END>>"),
                "8a-login-abandon.md": ("그만", "<<END>>")}
        for name, needles in need.items():
            body = (SCN / "input" / name).read_text(encoding="utf-8")
            for n in needles:
                self.assertIn(n, body, name)
```

- [ ] **Step 2: 실패 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_scenario.py -v`
Expected: FAIL(README 없음)

- [ ] **Step 3: README와 대본 작성** (README 형식은 `scenarios/ingest-query/README.md`: 표기, 목적, 입력, 준비, 실행, 확인과 기록, 결과 갱신. 기준표는 설계 §9 표를 그대로 옮긴다. `record.md` 양식: `## 실행`(방법, 명령, 체크아웃 커밋 40자리, 실행일, 회차), `## 사례`(사례마다 `- [ ] 통과|실패: <사례> — 근거`), `## 트리`(사례 3·4 시점 `find` 출력, 사례 3 시점 `progress.yaml`), `## diff`(사례 6), `## lint`(W1·W2·W3))

- [ ] **Step 4: 통과 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_scenario.py -v`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm/README.md tests/screen-spec/scenarios/brainstorm/input tests/screen-spec/test_brainstorm_scenario.py
git commit -m "test: brainstorm 시나리오 절차와 답 대본 (#35)"
```

---

### Task 4: 시나리오 실행, 기록, 결과 트리 검사

**Files:**
- Create: `tests/screen-spec/scenarios/brainstorm/record.md`, `transcripts/*.md`, `result/**`
- Modify: `tests/screen-spec/test_brainstorm_scenario.py` (`ResultTest` 추가)
- Modify (실행에서 문제가 나오면): `plugins/screen-spec/skills/brainstorm/SKILL.md`, 대본, README. Python 명령 코드는 고치지 않는다(Global Constraints).

**Interfaces:**
- Consumes: `lintcase.make_repo(tmp, src=RES)`, `lintcase.lint(root, first, rules=None) -> (code, out)`(ingest-query `test_lint_clean`과 같은 방식), `save_cmd.claimed_ids(text)`, `model.changes.compute(model, pmodel, parent) -> ((x, y, z), 바뀐 ID 문자열)`. `model`·`pmodel`은 정규화 전 dict다. 테스트의 `load_model(v)`는 `yamlio.load_text_strict(<결과 트리 모델 파일>.read_text(encoding="utf-8"))`이다(`draft_cmd._load_model`과 같은 읽기).

- [ ] **Step 1: 결과 트리 테스트 작성** (실행 전이라 실패한다)

```python
RES = SCN / "result"
FOLDER = RES / "raw" / "sample" / "A-001_스플래시"
VERS = ("v0.0.1", "v0.0.2", "v0.1.0")

class ResultTest(unittest.TestCase):
    def test_raw_pairs(self):
        names = sorted(p.name for p in FOLDER.iterdir())
        self.assertEqual(names, sorted(f"A-001-스플래시-기획-{v}{ext}" for v in VERS for ext in (".md", ".screen.yaml")))

    def test_no_drafts_left(self):
        d = RES / "drafts"
        self.assertFalse(d.exists() and any(p.is_file() for p in d.rglob("*")))

    def test_registry(self):
        reg = yamlio.load_text_strict((RES / "screen-ids.yaml").read_text(encoding="utf-8"))
        self.assertEqual(set(reg), {"A-001", "A-002", "H-001"})

    def test_history_claims_match_changes(self):
        # v0.0.2: 없음, v0.1.0: compute(v0.1.0, v0.0.2)와 같은 집합
        self.assertEqual(claimed("v0.0.2"), frozenset({"없음"}))
        ver, ids = changes.compute(load_model("v0.1.0"), load_model("v0.0.2"), (0, 0, 2))
        self.assertEqual(ver, (0, 1, 0))
        self.assertEqual(claimed("v0.1.0"), frozenset(ids.split(", ")))

    def test_sources_status(self):
        # wiki/sources/<stem>.md 셋. v0.1.0만 status: current, 나머지 superseded
        ...

    def test_new_models_are_02(self):
        for v in VERS:
            self.assertEqual(load_raw_yaml(v)["schema_version"], "0.2")

    def test_lint_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, src=RES)
            code, out = lintcase.lint(root, first, rules=None)
        self.assertEqual(code, 0)
        self.assertFalse([ln for ln in out if ln.split("\t")[1:2] == ["오류"]])

    def test_record(self):
        rec = (SCN / "record.md").read_text(encoding="utf-8")
        for title in ("실행", "사례", "트리", "diff", "lint"):
            self.assertRegex(rec, rf"(?m)^## {title}$")
        for case in ("1", "2", "3", "4", "5", "6", "7", "8a", "8"):
            self.assertRegex(rec, rf"(?m)^- \[x\] 통과: {re.escape(case)} ")
        self.assertRegex(rec, r"체크아웃 커밋: [0-9a-f]{40}")
        for name in ("1-splash-new", "5-splash-patch", "6-splash-minor", "7-login-next-splash", "8a-login-abandon"):
            self.assertTrue((SCN / "transcripts" / f"{name}.md").is_file(), name)
```

(`test_sources_status`의 몸은 `test_scenario_tree._frontmatter`와 같은 방식으로 프론트매터를 읽어 `status`를 비교한다. `lintcase.lint`의 `out` 형식은 ingest-query `test_lint_clean`에서 확인하고 맞춘다.)

- [ ] **Step 2: 실패 확인**

Run: `python -m unittest tests/screen-spec/test_brainstorm_scenario.py -v`
Expected: `ProcedureTest` PASS, `ResultTest` FAIL(결과 트리 없음)

- [ ] **Step 3: README대로 시나리오를 실행한다**

작업 폴더는 저장소 밖 새 임시 폴더. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`로 체크아웃에서 부른다. 실행 세션에 계획·설계 문서를 주지 않는다.

- [ ] **Step 4: 사례마다 판정한다**

기준표의 통과·실패 기준으로 원문과 트리를 보고 사람이(이 실행에서는 실행자가) 판정한다. 사례 1은 원문의 `### 어시스턴트` 메시지마다 물음이 하나인지 본다.

- [ ] **Step 5: 실패한 사례가 있으면 원인을 고치고 처음부터 다시 실행한다**

고치는 곳은 스킬·대본·README다. 회차마다 작업 폴더와 결과 트리를 지우고 처음부터 한다. `record.md` "실행"에 ingest-query처럼 회차별로 체크아웃 커밋, 무엇이 실패했고 무엇을 고쳤는지(커밋 해시) 적는다. 명령 계약이 틀린 것으로 보이면 고치지 말고 멈춰 사용자에게 묻는다. 같은 사례가 3회차 연속 실패하면 멈춰 사용자에게 보고한다.

- [ ] **Step 6: 기록과 결과 트리를 저장하고 통과 확인**

Run: `python -m unittest discover -s tests/screen-spec -v`
Expected: 전부 PASS

- [ ] **Step 7: 커밋**

```bash
git add tests/screen-spec/scenarios/brainstorm tests/screen-spec/test_brainstorm_scenario.py plugins/screen-spec/skills/brainstorm
git commit -m "test: brainstorm 시나리오 실행 기록과 결과 트리 (#35)"
```

---

## PR

- 제목: `feat: brainstorm 스킬과 시나리오 테스트 (#8 PR 3)`
- 본문: `Closes #35`, `Closes #8`, `Refs #3`. 정한 것 요약(작업 폴더 W1~W3 배치, 중계 방식과 허용 도구, 개정 때 범주를 부모 문서에서 읽는 규칙, 로컬 체크리스트 검증 규칙). 시나리오 회차 요약과 남은 경고.
- 푸시와 PR 생성은 사용자가 요청할 때만 한다.
