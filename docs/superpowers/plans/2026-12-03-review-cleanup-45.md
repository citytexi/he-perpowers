# #45 리뷰 지적 정리 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** #44·#46에서 넘긴 relay·save·lint·SKILL.md 지적을 고치고 brainstorm 시나리오를 6회차로 다시 돌린다.

**Architecture:** relay(`tests/screen-spec/scenarios/brainstorm/relay.py`)는 프로세스 그룹과 경로 비교를 고친다. `lint/core.py`에 공개 `collect_files`를 두고 `draft_folder`가 쓰게 하며 `MAP_VERSION`을 올린다. `SKILL.md`에 입력 항목도 결정이라고 적고 시나리오를 다시 돌린다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`, `claude -p`(시나리오).

**Spec:** `docs/superpowers/specs/2026-12-03-review-cleanup-45-design.md`

## Global Constraints

- 테스트 전체: `python3 -m unittest discover -s tests/screen-spec` 가 OK여야 한다.
- 기존 테스트는 고치지 않는다. 예외: `test_save_cmd.test_save_lists_files_once`(목 대상 이름), relay의 `subprocess.run` 목 테스트(`Popen`으로), 지도 머리 버전이 든 스냅샷·픽스처·예시.
- 새 `MAP_VERSION`은 `"0.1.2"`. `map-versions.txt`는 끝에 한 줄만 더하고 지난 줄은 고치지 않는다.
- 커밋은 Conventional Commits, 본문 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 문서·주석·커밋 메시지는 한국어, 기존 문체(평서문 "-다")를 따른다.

## Review Focus

- 작업 폴더가 아직 없는 상태에서 relay 실행: `inside()`는 예외 없이 지금처럼 판정해야 한다(Task 2 테스트).
- 원문 경로가 심볼릭 링크로 작업 폴더를 가리킴: 거부해야 한다(Task 2 테스트).
- 타임아웃이 아닌 정상 종료에서 프로세스 그룹 변경이 출력·종료 코드를 바꾸지 않아야 한다(기존 relay 테스트가 덮음).
- `--timeout 1`은 받아야 한다(Task 3 테스트).
- `collect_files`가 git 저장소가 아닌 루트에서도 `_walk` 결과를 내야 한다(Task 4 테스트).

---

### Task 1: `_preflight` 계약 문서화

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/save_cmd.py:67`

- [ ] **Step 1:** `_preflight`에 docstring을 단다: "`preflight`의 본체. 이 안에서 `raw/`·`wiki/`를 바꾸지 않는다. `listing_once`가 lint 파일 목록을 한 번만 계산하므로, 트리를 바꾸는 단계를 더하면 오래된 목록을 쓰고 오류도 나지 않는다."
- [ ] **Step 2:** `python3 -m unittest tests/screen-spec/test_save_cmd.py` → OK.
- [ ] **Step 3:** 커밋 `docs: _preflight가 트리를 바꾸지 않는다는 계약을 적는다`.

### Task 2: relay `inside()` 대소문자·링크

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/relay.py:36-38`
- Test: `tests/screen-spec/test_brainstorm_relay.py`

**Interfaces:**
- Produces: `inside(path, folder) -> bool` (모양 그대로)

- [ ] **Step 1: 실패하는 테스트**

```python
    def test_transcript_inside_workdir_case_variant_refused(self):
        upper = self.dir / "WORK"
        if not upper.exists() or not os.path.samefile(upper, self.dir / "work"):
            self.skipTest("대소문자를 구분하는 파일 시스템")
        self.transcript_path = upper / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("작업 폴더", self.stderr)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_transcript_via_symlink_into_workdir_refused(self):
        (self.dir / "link").symlink_to(self.dir / "work")
        self.transcript_path = self.dir / "link" / "sub" / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)

    def test_inside_missing_folder(self):
        self.assertFalse(relay.inside(self.dir / "a" / "t.md", self.dir / "nope"))
        self.assertTrue(relay.inside(self.dir / "nope" / "t.md", self.dir / "nope"))
```

(`import os`를 테스트 파일 머리에 더한다.)

- [ ] **Step 2:** `python3 -m unittest tests/screen-spec/test_brainstorm_relay.py -k case_variant` → macOS에서 FAIL(종료 0).
- [ ] **Step 3:** `inside`를 고친다. `folder`가 있으면: `Path(path).resolve()`에서 시작해 자신과 상위들을 루트까지 돌며, 존재하는 것 중 `os.path.samefile(p, folder)`가 참인 것이 있으면 True. `folder`가 없으면 지금 식(`resolve().is_relative_to`)을 쓴다. docstring에 "APFS처럼 대소문자를 가리지 않는 파일 시스템에서도 같은 폴더를 알아본다"를 적는다.
- [ ] **Step 4:** relay 테스트 전체 OK.
- [ ] **Step 5:** 커밋 `fix: relay가 대소문자만 다른 원문 경로도 작업 폴더 안으로 본다`.

### Task 3: relay 타임아웃 — 프로세스 그룹, `--timeout` 검사, 턴 보존

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/relay.py` (`call`, `main` 인자 검사)
- Test: `tests/screen-spec/test_brainstorm_relay.py`

**Interfaces:**
- Produces: `call(cmd, cwd, timeout=None) -> (str, str)` (모양 그대로), 실행은 `subprocess.Popen`.

- [ ] **Step 1: 가짜 claude 확장.** `FAKE_BODY`의 스킬 분기에서 잠들기 조건을 `FAKE_SLEEP`이 있고 `n >= int(os.environ.get("FAKE_SLEEP_FROM", "1"))`일 때로 바꾼다. `FAKE_GRANDCHILD`(파일 경로)가 있으면 잠들기 전에 손자 프로세스를 띄운다: `subprocess.Popen([sys.executable, "-c", "import time,sys; time.sleep(2); open(sys.argv[1],'w').write('x')", path])`. 머리 주석에 두 변수를 적는다.
- [ ] **Step 2: 실패하는 테스트**

```python
    def test_timeout_keeps_earlier_turns(self):
        code, _ = self.run_relay(user_replies=["답", "답2"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_SLEEP_FROM": "2"},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        t = self.transcript()
        self.assertIn("### 어시스턴트 1", t)
        self.assertIn("### 사용자 1", t)
        self.assertNotIn("### 어시스턴트 2", t)

    def test_timeout_kills_process_group(self):
        late = self.dir / "late"
        code, _ = self.run_relay(user_replies=["답"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_GRANDCHILD": str(late)},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        time.sleep(3)
        self.assertFalse(late.exists())

    def test_timeout_below_1_rejected(self):
        for bad in ("0", "-5"):
            code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p", extra_args=("--timeout", bad))
            self.assertEqual(code, 2)
            self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_timeout_1_accepted(self):
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p", extra_args=("--timeout", "1"))
        self.assertEqual(code, 0)
```

(`import time`을 머리에 더한다. `run_relay`가 인자 오류 때 claude를 부르지 않는지는 `calls.jsonl`로 본다.)

- [ ] **Step 3:** 실행 → 첫 셋 중 `kills_process_group`·`below_1` FAIL. `keeps_earlier_turns`는 이미 통과할 수 있다(보존 동작을 고정하는 테스트).
- [ ] **Step 4: `call` 고침.** `subprocess.Popen(cmd, cwd=cwd, stdin=DEVNULL, stdout=PIPE, stderr=PIPE, text=True, start_new_session=True)` → `communicate(timeout=timeout)`. `TimeoutExpired`면 `os.killpg(proc.pid, signal.SIGKILL)`(이미 없으면 `ProcessLookupError` 무시), `proc.communicate()`, 그리고 지금 문구 그대로 `RuntimeError(f"claude가 {timeout}초 안에 끝나지 않았다")`. 이후 `returncode`·JSON 검사는 그대로. 주석: "스킬 세션이 띄운 Bash까지 함께 죽이려고 새 세션(프로세스 그룹)으로 띄운다".
- [ ] **Step 5: `main` 검사.** `a.timeout < 1`이면 `p.error("--timeout은 1 이상이다")`.
- [ ] **Step 6: 기존 목 테스트 이전.** `test_claude_gets_no_stdin`·`test_timeout_passed_to_subprocess`·`test_non_string_session_is_error`를 `mock.patch.object(relay.subprocess, "Popen")`으로 바꾼다. 목의 `return_value.communicate.return_value = (stdout, "")`, `returncode = 0`. 단언: `Popen`의 `stdin`이 `DEVNULL`, `start_new_session`이 True, `communicate`의 `timeout`이 30.
- [ ] **Step 7:** relay 테스트 전체 OK.
- [ ] **Step 8:** 커밋 `fix: relay 타임아웃 때 claude 하위 프로세스까지 죽이고 1 미만 --timeout을 거부한다`.

### Task 4: `lint.core.collect_files` 공개, `MAP_VERSION` 0.1.2

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/core.py` (`_collect` 아래)
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_folder.py:136-148`
- Modify: `plugins/screen-spec/scripts/screen_spec/map_cmd.py:15`
- Modify: `tests/screen-spec/map-versions.txt` (끝에 한 줄)
- Modify: `tests/screen-spec/test_save_cmd.py:169-184`
- Regenerate: `tests/screen-spec/snapshots/map-fixture.md`, `tests/screen-spec/snapshots/map-example.md`, `tests/screen-spec/fixtures/screen-map/wiki/화면-지도.md`, `plugins/screen-spec/docs/examples/wiki/화면-지도.md`
- Test: `tests/screen-spec/test_lint_core*.py` 또는 새 `tests/screen-spec/test_collect_files.py`

**Interfaces:**
- Produces: `lint.core.collect_files(root) -> list[str]` — 루트 기준 posix 경로, 정렬, 숨김 제외. `build_context`가 `ctx.files`에 넣는 목록과 같다.

- [ ] **Step 1: 실패하는 테스트** (`tests/screen-spec/test_collect_files.py`)

```python
    def test_same_as_build_context(self):
        root = FIXTURE   # tests/screen-spec/fixtures/screen-map
        self.assertEqual(core.collect_files(root), core.build_context(root, None).files)

    def test_non_git_root_walks(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.md").write_text("x", encoding="utf-8")
            Path(d, ".hidden").write_text("x", encoding="utf-8")
            self.assertEqual(core.collect_files(d), ["a.md"])
```

- [ ] **Step 2:** 실행 → FAIL(`AttributeError: collect_files`).
- [ ] **Step 3:** `collect_files(root)`를 `core.py`에 둔다: `Context(root=Path(root), base=None)`에 `_collect`를 부르고 `ctx.files`를 돌려준다. docstring: "lint가 검사 대상으로 보는 파일 목록. 다른 모듈은 `_collect` 대신 이것을 쓴다."
- [ ] **Step 4:** `draft_folder.listed_files`가 `lint_core.collect_files(root)`를 쓰게 바꾼다. "core.py는 … 해시로 고정해서" 주석과 docstring의 `_collect` 언급을 `collect_files`로 고친다.
- [ ] **Step 5:** `test_save_lists_files_once`의 목을 `draft_folder.lint_core.collect_files`로 바꾼다. `counted(root)`는 `Path(root).resolve()`가 대상 루트일 때만 센다. 기대값 2는 그대로.
- [ ] **Step 6:** `MAP_VERSION = "0.1.2"`. `python3 -c` 로 `test_map_version.sources_sha256()`을 계산해 `map-versions.txt` 끝에 `0.1.2 <해시>`를 더한다.
- [ ] **Step 7:** 지도 머리 `0.1.1`이 든 네 파일을 다시 만든다. 픽스처·예시는 그 폴더에서 `plugins/screen-spec/bin/screen-spec map`을 돌리고, 스냅샷은 각 테스트(`test_map_example.py`, `test_map_page.py`)가 비교하는 출력으로 바꾼다. 바뀐 것이 머리 줄 버전뿐인지 `git diff`로 확인한다. 머리 말고 다른 줄이 바뀌면 멈추고 보고한다.
- [ ] **Step 8:** 테스트 전체 OK.
- [ ] **Step 9:** 커밋 `refactor: lint 파일 목록을 공개 collect_files로 내고 MAP_VERSION을 0.1.2로 올린다`.

### Task 5: SKILL.md 입력 항목의 이유

**Files:**
- Modify: `plugins/screen-spec/skills/brainstorm/SKILL.md:45`(질문하는 법), `:58`(새 기획 2), `:62`(새 기획 6)

- [ ] **Step 1:** "질문하는 법" 이유 규칙(45행) 뒤에 한 항목을 더한다: "확정 스펙에 적는 동작·진입·다음 화면도 결정이다. 다른 결정과 같이 이유를 받고, 받지 못하면 미확정 사항에 `<결정>: 이유 미확정`으로 적는다. 이름은 화면을 가리키는 식별자라 결정으로 보지 않는다."
- [ ] **Step 2:** 새 기획 2(58행)에 "입력 항목의 답에 이유가 없으면 다음 메시지에서 그 이유를 묻는다(결정과 이유를 한 메시지에서 함께 묻지 않는다). 이름은 이유를 묻지 않는다."를 더한다.
- [ ] **Step 3:** 새 기획 6(62행) "확정 스펙의 결정마다" 뒤에 "(동작·진입·다음 화면 포함)"을 넣는다.
- [ ] **Step 4:** `python3 -m unittest discover -s tests/screen-spec` OK(스킬 문구 테스트가 있으면 함께 확인).
- [ ] **Step 5:** 커밋 `fix: brainstorm이 동작·진입·다음 화면도 이유를 받는 결정으로 본다`.

### Task 6: 시나리오 6회차

**Files:**
- Regenerate: `tests/screen-spec/scenarios/brainstorm/result/`, `.../transcripts/`
- Modify: `tests/screen-spec/scenarios/brainstorm/record.md`

- [ ] **Step 1:** README "결과 갱신"대로 `result`·`transcripts`를 지우고 작업 폴더를 새로 만들어 README "준비"부터 사례 8까지 순서대로 돌린다. 실제 `claude -p` 세션이 돈다.
- [ ] **Step 2:** README "record.md" 형식으로 6회차를 쓴다. 통과 기준 외에 확인한다: 모든 저장 문서의 확정 스펙 "동작:"·진입·다음 화면 줄에 이유가 있거나 미확정 사항에 `이유 미확정`이 있다. 지도 머리가 `0.1.2`다. 범주 수 세기 오류가 다시 보이면 "판정 밖에서 본 것"에 적는다.
- [ ] **Step 3:** 사례 하나라도 실패하면 멈추고 보고한다(고쳐서 다시 돌릴지 사용자가 정한다).
- [ ] **Step 4:** 테스트 전체 OK(`test_record` 포함).
- [ ] **Step 5:** 커밋 `test: brainstorm 시나리오 6회차`.
