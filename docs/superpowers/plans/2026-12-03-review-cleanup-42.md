# #42 시나리오 장치와 #41 코드 지적 정리 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** brainstorm 시나리오 relay·테스트 장치의 빈틈을 막고, #41에서 넘긴 코드 지적 둘을 고친다.

**Architecture:** relay(`tests/screen-spec/scenarios/brainstorm/relay.py`)는 호출 검증·타임아웃·경로 검사를 더하고 허용 목록에서 `python3`를 뺀다. `save` preflight는 lint 파일 목록을 한 번 계산해 `check`·`bump`·`parent_of`에 넘긴다. 나머지는 테스트와 문서다.

**Tech Stack:** Python 3(표준 라이브러리, unittest), Claude Code CLI 권한 규칙.

**Spec:** `docs/superpowers/specs/2026-12-03-review-cleanup-40-design.md` "PR A: 장치 (#42)"

## Global Constraints

- 브랜치 `feature/42-harness-cleanup`, PR 대상 `develop`, 본문에 `Closes #42`, `Refs #40`.
- `map-versions.txt`·`renderer-versions.txt`·`generated-versions.txt`가 고정한 원본(`lint/core.py`, `model/*.py` 등)은 고치지 않는다. `model/changes.py`도 고치지 않는다(테스트만 더한다).
- 기존 테스트는 고치지 않는다. 예외: `test_brainstorm_relay.py`의 `FAKE` shebang과 `test_error_result_exits_1_and_keeps_transcript`(이 둘이 고칠 대상이다).
- `SKILL.md`, `storage-rules.md`는 건드리지 않는다(#43).
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 전체 테스트: `python3 -m unittest discover -s tests/screen-spec` (저장소 루트에서).

## Review Focus

- 원문 경로가 작업 폴더를 가리키는 심볼릭 링크 아래이거나 `..`를 담은 상대 경로: 해석(`resolve`) 뒤 비교해 거부해야 한다. Task 3 테스트가 `..` 경로를 다룬다.
- 원문은 작업 폴더 밖인데 작업 폴더가 원문 폴더 안인 경우(예: 작업 폴더 `transcripts/w`): 막을 이유가 없으므로 통과한다. Task 3 테스트.
- claude가 타임아웃되면 그 전 턴까지의 원문이 남아야 한다(운영자가 원인을 본다). Task 2 테스트.
- `result`가 빈 문자열(`""`)인 응답: 어시스턴트가 아무것도 말하지 않은 것은 정상이 아니므로 오류다. Task 2 테스트.
- `save --check`의 출력이 파일 목록 한 번 계산으로 바뀌지 않아야 한다: 기존 `test_save_cmd.py`가 그대로 통과하는 것으로 확인한다(Task 5).

---

### Task 1: 설계 문서 커밋과 relay 테스트 장치 수정

**Files:**
- Add: `docs/superpowers/specs/2026-12-03-review-cleanup-40-design.md`, `docs/superpowers/plans/2026-12-03-review-cleanup-42.md` (이미 작업 트리에 있음)
- Modify: `tests/screen-spec/test_brainstorm_relay.py`

**Interfaces:**
- Produces: `FAKE`가 환경 변수 `FAKE_SLEEP`(초)이 있으면 스킬 호출에서 그만큼 잔다. `FAKE_RESULT_JSON`이 있으면 스킬 호출의 `result` 값을 그 JSON 값으로 바꾼다. Task 2가 쓴다. `run_relay(..., extra_env=None, extra_args=())`.

- [ ] **Step 1: 설계·계획 문서 커밋**

```bash
git add docs/superpowers/specs/2026-12-03-review-cleanup-40-design.md docs/superpowers/plans/2026-12-03-review-cleanup-42.md
git commit -m "docs: #40 설계와 #42 계획"
```

- [ ] **Step 2: shebang을 실행 중인 파이썬으로**

`setUp`에서 `self.claude.write_text(f"#!{sys.executable}\n" + FAKE_BODY)` 꼴로 쓴다. `FAKE`의 첫 줄 `#!/usr/bin/env python3`을 빼고 이름을 `FAKE_BODY`로 바꾼다. 같은 단계에서 `FAKE_BODY`에 `FAKE_SLEEP`(스킬 호출만, `time.sleep(float(...))`)과 `FAKE_RESULT_JSON`(스킬 호출만, `out["result"] = json.loads(...)`) 처리를 더하고, `run_relay`에 `extra_env`(env에 합침)와 `extra_args`(cmd 끝에 붙임) 인자를 더한다.

- [ ] **Step 3: 늘 참인 테스트를 내용 보존 검사로**

```python
def test_error_result_exits_1_and_keeps_transcript(self):
    before = "### 어시스턴트 1\n\n이전 실행\n\n### 사용자 1\n\n이전 답\n\n"
    self.transcript_path.write_text(before, encoding="utf-8")
    code, _ = self.run_relay(user_replies=[], prompt="p", skill_error=True)
    self.assertEqual(code, 1)
    self.assertEqual(self.transcript(), before)   # 오류 결과는 적지 않고 이전 내용은 그대로
```

- [ ] **Step 4: 실행**

Run: `python3 -m unittest tests/screen-spec/test_brainstorm_relay.py -v`
Expected: 모두 PASS(이 단계는 동작을 바꾸지 않는다). `before` 검사가 실패하면 relay가 오류 결과를 원문에 적고 있다는 뜻이니 relay를 보고 멈춘다.

- [ ] **Step 5: Commit** — `test: relay 테스트의 가짜 claude shebang과 원문 보존 검사 고침 (#42)`

### Task 2: relay 호출 검증과 타임아웃

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/relay.py`
- Test: `tests/screen-spec/test_brainstorm_relay.py`

**Interfaces:**
- Consumes: Task 1의 `FAKE_SLEEP`, `FAKE_RESULT_JSON`, `extra_env`, `extra_args`.
- Produces: `call(cmd, cwd, timeout=None) -> tuple[str, str]`, CLI `--timeout <초>`(int, 기본 1800).

- [ ] **Step 1: 실패하는 테스트**

```python
def test_timeout_exits_1_and_keeps_turns(self):
    code, _ = self.run_relay(user_replies=["답"], prompt="p",
                             extra_env={"FAKE_SLEEP": "5"}, extra_args=("--timeout", "1"))
    self.assertEqual(code, 1)
    self.assertIn("1초", self.stderr)
    self.assertNotIn("Traceback", self.stderr)

def test_null_result_is_error(self):
    code, _ = self.run_relay(user_replies=["답"], prompt="p", extra_env={"FAKE_RESULT_JSON": "null"})
    self.assertEqual(code, 1)
    self.assertNotIn("Traceback", self.stderr)

def test_empty_result_is_error(self):
    code, _ = self.run_relay(user_replies=["답"], prompt="p", extra_env={"FAKE_RESULT_JSON": '""'})
    self.assertEqual(code, 1)

def test_non_string_session_is_error(self):
    done = subprocess.CompletedProcess([], 0, '{"result": "r", "session_id": 7}', "")
    with mock.patch.object(relay.subprocess, "run", return_value=done):
        with self.assertRaises(RuntimeError):
            relay.call(["x"], ".")

def test_timeout_passed_to_subprocess(self):
    done = subprocess.CompletedProcess([], 0, '{"result": "r", "session_id": "s"}', "")
    with mock.patch.object(relay.subprocess, "run", return_value=done) as run:
        relay.call(["x"], ".", timeout=30)
    self.assertEqual(run.call_args.kwargs.get("timeout"), 30)
```

타임아웃 테스트의 "턴이 남는다"는 첫 스킬 호출에서 잠들므로 남을 턴이 없다. 원문 보존은 Task 1 Step 3이 본다.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest tests/screen-spec/test_brainstorm_relay.py -v`
Expected: 새 테스트 5개 FAIL(`--timeout` 알 수 없음, `null` result에서 traceback 등).

- [ ] **Step 3: 구현**

- `call(cmd, cwd, timeout=None)`: `subprocess.run(..., timeout=timeout)`. `subprocess.TimeoutExpired`면 `RuntimeError(f"claude가 {timeout}초 안에 끝나지 않았다")`.
- `result`와 `session_id`가 `str`이고 비어 있지 않을 때만 통과. 아니면 `RuntimeError("claude 출력의 result 또는 session_id가 비어 있지 않은 문자열이 아니다")`. 기존 "없다" 판정을 이것으로 바꾼다(기존 `test_missing_session_id_exits_1`는 그대로 통과).
- `main`: `p.add_argument("--timeout", type=int, default=1800)`, 두 `call`에 `timeout=a.timeout`. 모듈 docstring의 종료 코드 설명에 타임아웃(1)을 더한다.

- [ ] **Step 4: 통과 확인** — 같은 명령, 모두 PASS.

- [ ] **Step 5: Commit** — `fix: relay에 호출 타임아웃과 응답 형식 검증 (#42)`

### Task 3: relay 권한과 원문 위치

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/relay.py`, `tests/screen-spec/scenarios/brainstorm/README.md`
- Test: `tests/screen-spec/test_brainstorm_relay.py`

**Interfaces:**
- Produces: `inside(path, folder) -> bool`(둘 다 `Path(...).resolve()` 뒤 `is_relative_to`).

- [ ] **Step 1: 실패하는 테스트**

```python
def test_allowed_tools_exclude_python3(self):
    # python3 -c로 raw/에 쓸 수 있다(2026-12-03 실제 실행). screen-spec은 플러그인 bin으로 PATH에 있다
    allowed = relay.allowed_tools("/c")
    self.assertNotIn("python3", allowed)
    self.assertIn("Bash(screen-spec *)", allowed.split(","))

def test_transcript_inside_workdir_refused(self):
    self.transcript_path = self.dir / "work" / "t.md"
    code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
    self.assertEqual(code, 1)
    self.assertIn("작업 폴더", self.stderr)
    self.assertFalse((self.dir / "calls.jsonl").exists())   # claude를 부르기 전에 멈춘다
    self.assertFalse(self.transcript_path.exists())

def test_transcript_inside_workdir_via_dotdot_refused(self):
    (self.dir / "other").mkdir()
    self.transcript_path = self.dir / "other" / ".." / "work" / "t.md"
    code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
    self.assertEqual(code, 1)

def test_workdir_inside_transcript_folder_allowed(self):
    # 원문 폴더 안에 작업 폴더가 있는 것은 막지 않는다
    self.transcript_path = self.dir / "t.md"   # 작업 폴더 self.dir/work는 원문 폴더 안
    code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
    self.assertEqual(code, 0)
```

- [ ] **Step 2: 실패 확인** — 처음 셋 FAIL, 넷째 PASS.

- [ ] **Step 3: 구현**

- `allowed_tools`에서 `Bash(python3 *),`를 뺀다.
- `main`에서 `tpath.parent.mkdir` 전에 `inside(tpath, a.workdir)`면 stderr에 `오류: 원문이 작업 폴더 안에 있다. 스킬 세션이 고칠 수 있으므로 작업 폴더 밖에 둔다: <경로>`를 쓰고 1을 돌려준다(argparse 오류의 2는 `--max-turns` 초과와 겹치므로 쓰지 않는다). `.user/` 폴더는 원문 옆이므로 같은 검사로 함께 막힌다.
- README "권한":
  - 표의 `Bash(screen-spec *)`, `Bash(python3 *)` 행을 `Bash(screen-spec *)` 하나로 바꾸고, 이유는 "`--plugin-dir`로 띄우면 플러그인 `bin/`이 PATH에 있어 스킬이 `screen-spec`으로 부른다"로 쓴다.
  - `--disallowedTools` 문단 끝 "`Bash(python3 *)`로 쓰는 길은 막지 않는다."를 지운다. 그 자리에 실제 실행 확인(2026-12-03)을 한 문단으로 적는다. `Write(raw/a.txt)`가 거부됐다. 허용 목록에 `Bash(python3 *)`가 있을 때는 `python3 -c`로 `raw/`에 쓸 수 있어서 뺐다. `command -v screen-spec`이 플러그인 `bin/screen-spec`을 찾았다.
  - "중계기" 사용법 블록에 `[--timeout 1800]`을 더하고, 항목에 "`--timeout`: claude 호출 하나의 제한(초). 넘기면 종료 1"을 더한다. 원문은 작업 폴더 밖에 둔다는 한 줄을 더한다.

- [ ] **Step 4: 통과 확인** — `python3 -m unittest tests/screen-spec/test_brainstorm_relay.py tests/screen-spec/test_brainstorm_scenario.py -v` 모두 PASS(`test_readme_commands`의 문자열이 남아 있는지 함께 본다).

- [ ] **Step 5: Commit** — `fix: relay 허용 목록에서 python3를 빼고 작업 폴더 안 원문을 거부 (#42)`

### Task 4: 대본 8a와 record.md 이유 출처 항목

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/input/8a-login-abandon.md`, `tests/screen-spec/scenarios/brainstorm/README.md`
- Test: `tests/screen-spec/test_brainstorm_scenario.py`

- [ ] **Step 1: 실패하는 테스트**

```python
def test_reason_source_recorded(self):
    # 이유 출처는 자동 검사하지 않는다(#40 설계). 다시 돌릴 때 손으로 확인한 항목을 남긴다
    readme = (SCN / "README.md").read_text(encoding="utf-8")
    self.assertIn("- [ ] 확인: 이유 출처", readme)
    self.assertRegex((SCN / "record.md").read_text(encoding="utf-8"), r"(?m)^- \[x\] 확인: 이유 출처 ")

def test_8a_examples_are_category_answers(self):
    body = (SCN / "input" / "8a-login-abandon.md").read_text(encoding="utf-8")
    self.assertIn("데이터 로딩", body)
    self.assertIn("타이밍", body)
```

`ProcedureTest`에 둔다.

- [ ] **Step 2: 실패 확인** — 두 테스트 FAIL.

- [ ] **Step 3: 고치기**

- 8a 대본의 `(예: 아이디와 비밀번호로 로그인한다, 실패하면 오류 문구를 보여 준다)`를 체크리스트 첫 두 범주의 답 모양으로 바꾼다: 데이터 로딩 질문에는 "로그인 버튼을 누르면 확인하는 동안 버튼에 로딩 표시를 한다", 타이밍 질문에는 "따로 정한 최소 시간은 없다". 다른 문장은 그대로 둔다.
- README "record.md" 형식 블록의 사례 목록 끝에 `- [ ] 확인: 이유 출처 — 저장 문서의 확정 스펙·개정 이력 이유마다 원문의 사용자 답 번호. 답하지 못한 이유는 미확정 사항이나 \`이유 미확정\`에 있는지`를 더한다.

- [ ] **Step 4: 통과 확인** — `python3 -m unittest tests/screen-spec/test_brainstorm_scenario.py -v` 모두 PASS.

- [ ] **Step 5: Commit** — `test: 대본 8a 예시 답과 record.md 이유 출처 항목 (#42)`

### Task 5: save 한 번에 파일 목록 한 번

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/save_cmd.py`, `draft_check.py`, `draft_cmd.py`
- Test: `tests/screen-spec/test_save_cmd.py`

**Interfaces:**
- Produces: `draft_check.check(root, arg, files=None)`, `draft_cmd.bump(root, arg, files=None)`. `files`는 `draft_folder.listed_files(root)`의 결과(frozenset). `None`이면 지금처럼 스스로 계산한다. CLI 경로는 바뀌지 않는다.

- [ ] **Step 1: 실패하는 테스트** (`test_save_cmd.py`, 기존 저장 성공 테스트와 같은 `self.repo()` 준비)

```python
def test_save_lists_files_once(self):
    root = self.repo()
    from screen_spec import draft_check, draft_folder
    calls = []
    real = draft_folder.listed_files
    def counted(r):
        calls.append(r)
        return real(r)
    with mock.patch.object(draft_folder, "listed_files", counted), \
         mock.patch.object(draft_check, "listed_files", counted), \
         mock.patch.object(draft_cmd, "listed_files", counted):
        draft, lines = save_cmd.preflight(root, D)
    self.assertIsNotNone(draft, lines)
    self.assertEqual(len(calls), 1)
```

`D`가 `preflight`의 `arg`로 맞지 않으면 기존 테스트가 `run_cli`에 넘기는 초안 인자와 같은 값을 쓴다.

- [ ] **Step 2: 실패 확인** — `python3 -m unittest tests/screen-spec/test_save_cmd.py -k lists_files_once -v`, `3 != 1`.

- [ ] **Step 3: 구현**

- `check`와 `bump`에 `files=None`을 더하고, 안에서 `files = listed_files(root)` 하던 곳을 `if files is None:`으로 감싼다. `check`는 받은 `files`를 `overlay`에도 넘긴다.
- `preflight`: `load_draft` 다음에 `files = draft_folder.listed_files(root)`를 한 번 부르고 `draft_cmd.check(root, arg, files)`, `draft_cmd.bump(root, arg, files)`, `draft_cmd.parent_of(root, draft, files)`에 넘긴다. 목록은 검사하는 동안 실제 트리를 바꾸지 않으므로 한 번이면 된다. `preflight` docstring에 그 이유를 한 줄로 적는다.

- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec` 전체 OK(기존 save·draft 테스트 그대로).

- [ ] **Step 5: Commit** — `refactor: save 사전 검사에서 lint 파일 목록을 한 번만 계산 (#42)`

### Task 6: flow_keys 양성 사례

**Files:**
- Test: `tests/screen-spec/test_model_changes.py`

- [ ] **Step 1: 테스트 더하기** (`test_flow_keys_and_sets` 바로 뒤)

```python
def test_flow_keys_catches_next(self):
    # 예시 v0.0.1 -> fixture v0.1.0은 next만 바뀌었다(개정 이력 행의 ~next)
    self.assertEqual(changes.flow_keys(normalize(self.v010), normalize(self.v001)), {"next"})
```

- [ ] **Step 2: 실행** — `python3 -m unittest tests/screen-spec/test_model_changes.py -v`, PASS. (이미 맞는 동작을 고정하는 테스트다. 일부러 `flow_keys`가 빈 집합을 돌려주게 바꿔 FAIL을 한 번 보고 되돌린다.)

- [ ] **Step 3: Commit** — `test: flow_keys가 next 변경을 잡는 사례 (#42)`

### Task 7: 마무리

- [ ] **Step 1:** `python3 -m unittest discover -s tests/screen-spec` 전체 OK, 개수를 적어 둔다.
- [ ] **Step 2:** `git diff develop --stat`에 `SKILL.md`, `storage-rules.md`, 버전 고정 원본이 없는지 본다.
- [ ] **Step 3:** 푸시와 PR은 사용자가 요청할 때 한다(git-flow 스킬).
