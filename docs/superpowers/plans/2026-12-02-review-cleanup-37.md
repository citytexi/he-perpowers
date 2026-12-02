# #37 코드 지적 정리 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** #36·#38에서 넘긴 파이썬 코드 지적 9개를 설계대로 고친다.

**Architecture:** 구조 정리 세 작업(changes 통합, draft 모듈 나누기)을 먼저 하고 기존 테스트만으로 판정한다. 그다음 동작 변경 네 작업을 각각 새 테스트와 함께 넣는다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`. 실행: `python -m unittest discover -s tests/screen-spec -v` (CI와 같다).

**Spec:** `docs/superpowers/specs/2026-12-02-review-cleanup-37-design.md`

## Global Constraints

- 기존 테스트 파일의 기존 테스트는 고치지 않는다. 새 테스트만 더한다.
- SS-14·SS-15 결과가 바뀌면 안 된다.
- `tests/screen-spec/renderer-versions.txt`·`map-versions.txt`가 해시로 고정한 원본(`model/diff.py` 등)은 고치지 않는다. 작업마다 `test_renderer_version`·`test_map_version`류 테스트가 통과하는지로 확인한다.
- 출력 줄은 탭 구분, 첫 칸이 종류(`오류` 등)인 기존 형식을 따른다. traceback을 내지 않는다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. macOS NFD 파일명: `git ls-files` 목록과 디렉터리 항목을 비교할 때 양쪽을 NFC로 맞춰야 부모를 놓치지 않는다. → Task 5 `test_parent_nfd_listed`.
2. 위키 루트가 git 저장소의 하위 폴더일 때 목록 경로가 위키 루트 기준이어야 한다. → Task 5 `test_ignored_parent_in_subdir_repo`.
3. git 저장소가 아닌 루트: 지금처럼 폴더 전체를 본다(결과 불변). → 기존 `test_draft_bump.py`가 `git=False`로 덮는다.
4. CRLF 프론트매터에서 블록 목록 지우기. → Task 3 `test_supersede_block_list_crlf`.
5. 숨김 파일(`wiki/.screen-spec-generated.yaml`)은 lint 목록에 없지만 lint가 직접 읽는다. 사본에서 빠지면 안 된다. → Task 5 `test_overlay_keeps_hidden_and_drops_ignored`.

---

### Task 1: changes.py 하나로 모으기 (지적 1, 2)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/model/changes.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/ss_history.py:14-18, 269-296`
- Test: `tests/screen-spec/test_model_changes.py`

**Interfaces:**
- Produces:
  - `changes.sets(cur, old) -> (added, removed, changed, in_cur, in_old)` (튜플 다섯 개로 늘린다. 호출처는 `shape_sets`, `ss_history._compare` 둘뿐이다)
  - `changes.flow_keys(n, pn) -> set[str]`: `FLOW` 중 정규화 값이 다른 키
  - `changes.shape_sets(n, pn) -> (added, removed, changed)` (흐름 키를 빼고 셋만)
  - 내부: `_unit(n, pn)`, `_changed_ids(n, pn)`는 정규화된 값을 받는다. 공개 `unit(model, pmodel)`·`changed_ids(model, pmodel)`는 정규화 후 이것을 부른다. `compute`는 한 번 정규화해 내부 함수를 부른다.
  - `ss_history`는 `from ..model.changes import FLOW, SHAPE, FIRST, NONE`을 쓰고 자기 정의를 지운다.

- [ ] **Step 1: 새 인터페이스 테스트를 쓴다** (`test_model_changes.py`에 더한다)

```python
# 파일 위에 `from unittest import mock`, `from screen_spec.model.normal import normalize`를 더한다
def test_flow_keys_and_sets(self):
    n, pn = normalize(self.v010), normalize(self.v001)
    self.assertEqual(changes.flow_keys(n, n), set())
    added, removed, changed, in_cur, in_old = changes.sets(
        {"elements": n.elements, "states": n.states}, {"elements": pn.elements, "states": pn.states})
    self.assertEqual(added, in_cur - in_old)
    self.assertEqual(removed, in_old - in_cur)

def test_compute_normalizes_once(self):
    with mock.patch.object(changes, "normalize", wraps=changes.normalize) as spy:
        changes.compute(self.v010, self.v001, (0, 0, 1))
    self.assertEqual(spy.call_count, 2)   # 모델 하나에 한 번
```

- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests/screen-spec -p test_model_changes.py -v`. Expected: `flow_keys` 없음, `normalize` 호출 4회로 FAIL.
- [ ] **Step 3: `changes.py`를 위 인터페이스대로 고친다.** `ss_history._changes`의 0.2 분기는 `changes.flow_keys(n, pn)`, `_compare`는 `sets`가 돌려준 `in_cur`·`in_old`를 쓴다. 0.1 분기(`_index`, 원본 비교)는 그대로다.
- [ ] **Step 4: 전체 테스트 통과 확인** — `python -m unittest discover -s tests/screen-spec`. Expected: OK (기존 SS-14·SS-15 테스트 포함).
- [ ] **Step 5: 커밋** — `refactor: changes 상수와 집합 계산을 한 곳에 둔다 (#37)`

### Task 2: draft 모듈 나누기 (지적 3)

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/draft_folder.py` — 폴더 해석: `DRAFTS`, `RAW`, `_nfc`, `DraftError`, `Draft`, `real`, `_entries`, `_relative`, `load_draft`, `parent_of`, `_saved`, `_load_model`, `_schema_error`, `_error`, `ensure_dir`
- Create: `plugins/screen-spec/scripts/screen_spec/draft_check.py` — 사본과 check: `OVERLAY_ITEMS`, `SOURCES`, `TEMP_PREFIX`, `GIT_ONLY_RULES`, `MODEL_SUFFIX`, `_skip_links`, `_target`, `_source_page`, `_FRONT`, `_supersede`, `overlay`, `_supersede_parent`, `_git_ceiling`, `_involves`, `check`
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_cmd.py` — `bump`만 정의하고, 위 두 모듈의 이름을 다시 내보낸다
- Test: 기존 `test_draft_check.py`, `test_draft_bump.py`, `test_save_cmd.py`, `test_brainstorm_scenario.py`

**설계와 다른 점(구현 판단):** 설계는 두 모듈이었지만 세 모듈로 한다. 기존 테스트가 `draft_cmd.overlay`·`draft_cmd._supersede`·`draft_cmd._source_page`·`draft_cmd.SOURCES`·`draft_cmd._load_model`을 부르고, `mock.patch.object(draft_cmd, "check")`로 `save_cmd`의 호출을 바꾼다. 테스트를 고치지 않으려면 `draft_cmd`가 이 이름을 그대로 내보내고 `save_cmd`는 계속 `draft_cmd.check`·`draft_cmd.bump`로 불러야 한다. `draft_check`가 `draft_cmd`를 가져오면 순환 import가 되므로 공통 부분을 `draft_folder`로 뺀다.

**Interfaces:**
- Produces: `draft_cmd`의 공개 이름은 지금과 같다(`check`, `bump`, `overlay`, `load_draft`, `parent_of`, `real`, `ensure_dir`, `DraftError`, `Draft`, `SOURCES`, `MODEL_SUFFIX`, `_supersede`, `_source_page`, `_load_model`). 의존 방향: `draft_folder` ← `draft_check` ← `draft_cmd`. `cli.py`·`save_cmd.py`는 바꾸지 않는다.
- 모듈 docstring: `draft_cmd.py`의 사용법 docstring은 그대로 두고, 새 두 모듈에는 한 줄 docstring으로 책임을 적는다.

- [ ] **Step 1: 옮기기 전 전체 테스트 통과를 기록한다** — `python -m unittest discover -s tests/screen-spec`. Expected: OK.
- [ ] **Step 2: 함수를 옮기고 `draft_cmd`에서 다시 내보낸다.** 본문은 바꾸지 않는다.
- [ ] **Step 3: 전체 테스트 통과 확인** — 같은 명령. Expected: OK. `wc -l`로 `draft_cmd.py`가 bump와 다시 내보내기만 남았는지 본다.
- [ ] **Step 4: 커밋** — `refactor: draft_cmd를 폴더 해석과 check 모듈로 나눈다 (#37)`

### Task 3: `_supersede` 블록 목록 (지적 4)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_check.py` (`_supersede`)
- Test: `tests/screen-spec/test_draft_check.py`

**Interfaces:**
- Consumes: Task 2의 `draft_check._supersede(text, stem) -> str` (`draft_cmd._supersede`로도 보인다)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```python
def test_supersede_block_list(self):
    from screen_spec import draft_cmd
    text = "---\ntags: [source]\nstatus: partial\nsuperseded_by:\n  - A-old\n  - A-old2\nupdated: 2026-12-01\n---\n\n본문\n"
    out = draft_cmd._supersede(text, "A-new")
    self.assertEqual(out, "---\ntags: [source]\nstatus: superseded\nsuperseded_by: [A-new]\nupdated: 2026-12-01\n---\n\n본문\n")

def test_supersede_block_list_crlf(self):
    from screen_spec import draft_cmd
    text = "---\r\nstatus: partial\r\nsuperseded_by:\r\n  - A-old\r\n---\r\n"
    self.assertEqual(draft_cmd._supersede(text, "A-new"),
                     "---\r\nstatus: superseded\r\nsuperseded_by: [A-new]\r\n---\r\n")
```

- [ ] **Step 2: 실패 확인** — `python -m unittest discover -s tests/screen-spec -p test_draft_check.py -k supersede -v`. Expected: `  - A-old` 줄이 남아 FAIL.
- [ ] **Step 3: `superseded_by:` 줄을 지울 때 바로 뒤에 이어지는, 공백이나 탭으로 시작하는 줄도 함께 지운다.**
- [ ] **Step 4: 통과 확인** — 같은 명령, 그다음 전체. Expected: OK.
- [ ] **Step 5: 커밋** — `fix: draft check가 블록 목록 superseded_by를 깨뜨리지 않는다 (#37)`

### Task 4: 사본 만들기 OSError (지적 5)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_check.py` (`check`)
- Test: `tests/screen-spec/test_draft_check.py`

**Interfaces:**
- Consumes: Task 2의 `draft_check.overlay(root, draft, dest)`.
- 출력: `오류\t<경로>\t사본을 만들지 못했다: <outfile.exc_line(exc)>`, 종료 1. `<경로>`는 예외의 `filename`이 루트 아래면 루트 기준 NFC 상대 경로, 아니면 `draft.rel`.

- [ ] **Step 1: 실패하는 테스트를 쓴다** — CLI가 아니라 in-process로 부르고, `shutil.copyfile`을 처음 한 번만 `PermissionError(13, "Permission denied", str(root / "raw/sample/..."))`로 실패하게 patch한다.

```python
def test_overlay_oserror_one_line(self):
    from screen_spec import draft_cmd
    root = self.repo(pair())
    with mock.patch("shutil.copyfile", side_effect=PermissionError(13, "Permission denied", str(root / D / "x"))):
        out, code = draft_cmd.check(root, D)
    self.assertEqual(code, 1)
    self.assertEqual(len(out), 1, out)
    self.assertRegex(out[0], r"^오류\tdrafts/sample/A-001_스플래시/x\t사본을 만들지 못했다: PermissionError")
```

- [ ] **Step 2: 실패 확인** — Expected: PermissionError가 테스트까지 올라와 ERROR.
- [ ] **Step 3: `check`에서 `overlay` 호출을 `except OSError`로 감싸 위 줄을 낸다.** 임시 폴더는 `TemporaryDirectory`가 지운다.
- [ ] **Step 4: 통과 확인** — 해당 테스트, 그다음 전체. Expected: OK.
- [ ] **Step 5: 커밋** — `fix: draft check가 사본 실패를 오류 한 줄로 낸다 (#37)`

### Task 5: lint와 같은 파일 목록 (지적 8)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/core.py` (`_collect`에서 목록 계산을 꺼낸다)
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_folder.py` (`parent_of`, `_saved`)
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_check.py` (`overlay`)
- Test: `tests/screen-spec/test_draft_bump.py`, `tests/screen-spec/test_draft_check.py`

**Interfaces:**
- Produces: `lint.core.listed_files(root) -> frozenset[str]` — `Context(root=Path(root), base=None)`로 `_collect`를 돌린 `ctx.files`(NFC로 맞춘 루트 기준 posix 경로). `_collect`는 그대로 두고 `listed_files`가 그것을 부른다. 그래야 lint 결과가 바뀌지 않는다.
- `parent_of(root, draft)`, `_saved(root, draft)`: `draft.raw_dir` 아래 항목 중 `_nfc(draft.raw_dir + entry)`가 `listed_files(root)`에 든 것만 본다. 호출 모양은 그대로다.
- `overlay`: `raw/`·`wiki/` 복사에서, 숨김이 아닌 파일인데 `listed_files`에 없는 것은 건너뛴다. 숨김 파일과 심볼릭 링크 규칙은 지금과 같다.
- `save_cmd`의 "이미 있다. raw/는 덮어쓰지 않는다" 검사는 파일 시스템 기준 그대로 둔다(무시된 파일도 덮어쓰지 않는다).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_draft_bump.py` (git 저장소로 만든다: `make_repo(..., git=True)`, `lintcase.isolate_git(self)`):
```python
def test_ignored_parent_not_used(self):
    # raw/에 .gitignore된 v0.1.0 문서·모델이 있어도 부모는 lint처럼 v0.0.1이다
    # edits: pair("raw/sample/A-001_스플래시/", "v0.1.0") + ".gitignore": "raw/**/*v0.1.0*\n" + pair(D, "v0.1.0")
    self.assertEqual(code, 0, out)
    self.assertEqual(out[0], "버전\tv0.1.0")

def test_ignored_parent_in_subdir_repo(self):
    # 같은 상황을 make_repo(..., subdir="wiki-root")로. 결과도 같다

def test_parent_nfd_listed(self):
    # raw 화면 폴더와 파일명을 NFD로 만든 git 저장소에서 v0.0.1 부모를 찾는다(버전 v0.1.0, 바뀐 ID가 최초가 아니다)
```

`test_draft_check.py`:
```python
def test_overlay_keeps_hidden_and_drops_ignored(self):
    # git 저장소, .gitignore: "raw/**/*v0.1.0*\n"에 걸리는 raw 파일 하나
    # overlay 뒤: 무시된 파일은 dest에 없다, wiki/.screen-spec-generated.yaml은 dest에 있다
```

- [ ] **Step 2: 실패 확인** — `-p test_draft_bump.py -k ignored`, `-p test_draft_check.py -k hidden`. Expected: 부모가 v0.1.0으로 잡혀 버전·`_saved` 오류, 사본에 무시된 파일이 남아 FAIL. NFD 테스트는 이미 통과할 수 있다(회귀 방지용).
- [ ] **Step 3: `listed_files`를 만들고 세 곳에 쓴다.** 한 번의 `check`·`bump` 안에서는 목록을 한 번만 계산해 넘긴다(`parent_of`·`_saved`에 선택 인자 `files=None`, 없으면 계산).
- [ ] **Step 4: 통과 확인** — 해당 테스트, 그다음 전체. Expected: OK. 특히 `test_lint_*`와 `test_draft_*` 기존 테스트가 그대로 통과한다.
- [ ] **Step 5: 커밋** — `fix: draft·save가 lint와 같은 파일 목록으로 부모를 정한다 (#37)`

### Task 6: save 다시 읽기와 폴더 경로 (지적 6, 7)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/save_cmd.py` (`save`, `_write`, `_ensure_dirs`)
- Test: `tests/screen-spec/test_save_cmd.py`

**Interfaces:**
- `save(root, arg, check=False)`: `preflight` 전에 초안 두 파일 바이트를 읽어 둔다(`load_draft`가 실패하거나 읽지 못하면 `None`, 그 경우 `preflight`가 오류를 낸다). `_write(root, draft, before)`는 다시 읽은 바이트가 `before`와 다르면 아무것도 쓰지 않고 `오류\t<draft.rel>\t초안이 검사 중 바뀌었다. 다시 저장한다`를 낸다. 같으면 다시 읽은 바이트를 쓴다.
- `_ensure_dirs`: `mkdir`이 `OSError`를 내면 그때까지 만든 폴더를 되돌리고 `오류\t<그 폴더 상대 경로>/\t폴더를 만들지 못했다: <outfile.exc_line(exc)>`를 낸다. 파일 쓰기 실패 줄(`쓰지 못했다:`)은 지금과 같다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```python
def test_draft_changed_during_check_refused(self):
    root = self.repo()
    real_check = draft_cmd.check
    def check_then_edit(r, a):
        out = real_check(r, a)
        (root / D / (STEM02 + ".md")).write_text("바뀜\n", encoding="utf-8")
        return out
    before = snapshot(root / "raw")
    with mock.patch.object(draft_cmd, "check", side_effect=check_then_edit):
        out, code = save_cmd.save(root, D)
    self.assertEqual(code, 1)
    self.assertRegex(out[-1], rf"^오류\t{re.escape(D)}\t초안이 검사 중 바뀌었다")
    self.assertEqual(snapshot(root / "raw"), before)

def test_mkdir_failure_names_folder(self):
    root = self.h_repo()
    shutil.rmtree(root / "raw/shop")
    with mock.patch.object(draft_cmd, "check", return_value=([], 0)), \
            mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.0.1", "바뀐 ID\t" + ", ".join(
                sorted(save_cmd.claimed_ids(H_DOC)))], 0)), \
            mock.patch.object(Path, "mkdir", side_effect=PermissionError(13, "Permission denied")):
        out, code = save_cmd.save(root, H_DIR)
    self.assertEqual(code, 1)
    self.assertRegex(out[-1], r"^오류\traw/shop/\t폴더를 만들지 못했다: PermissionError")
```

- [ ] **Step 2: 실패 확인** — `-p test_save_cmd.py -k "changed_during or mkdir_failure"`. Expected: 바뀐 초안이 raw/에 써지고, 경로가 `raw/shop/…md`라서 FAIL.
- [ ] **Step 3: 위 인터페이스대로 고친다.**
- [ ] **Step 4: 통과 확인** — 해당 테스트, 그다음 전체. Expected: OK.
- [ ] **Step 5: 커밋** — `fix: save가 검사 뒤 바뀐 초안을 쓰지 않고 실패한 폴더를 적는다 (#37)`

### Task 7: 마무리

- [ ] **Step 1:** 전체 테스트 `python -m unittest discover -s tests/screen-spec`. Expected: OK.
- [ ] **Step 2:** 설계 문서 끝에 "구현에서 정한 것"으로 세 모듈 나눔(Task 2)과 오류 문구 두 개를 적는다. 커밋 `docs: #37 설계에 구현 판단을 적는다`.
