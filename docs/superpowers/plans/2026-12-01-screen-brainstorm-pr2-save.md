# 화면 기획 브레인스토밍 PR 2: `save` 명령, 체크리스트, 진행 기록 형식 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 승인된 초안 한 쌍을 `raw/<앱>/`에 쓰는 유일한 길 `screen-spec save`, 플러그인 체크리스트 `docs/checklist.yaml`, 진행 기록 `progress.yaml` 형식과 그 문서를 만든다.

**Architecture:** 새 모듈 `save_cmd.py`가 PR 1의 `draft_cmd.check`·`draft_cmd.bump`·`load_draft`·`parent_of`를 그대로 불러 네 가지 사전 검사를 하고, 통과하면 두 파일을 `O_EXCL`로 만든다. 실패하면 이번 호출이 만든 파일과 폴더만 되돌린다. 체크리스트와 진행 기록은 코드가 아니라 데이터 형식이다. 형식을 지키는지는 테스트가 확인하고, 읽는 쪽은 PR 3의 스킬이다.

**Tech Stack:** Python 3.10+, 표준 라이브러리, 동봉 YAML(`yamlio`), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-01-screen-brainstorm-design.md` §4.3, §4.4, §5.3, §6, §7, §10 PR 2 행

## Global Constraints

- 외부 패키지 없음. 테스트: `python -m unittest discover -s tests/screen-spec -v`(CI와 같다).
- 기존 lint(SS·WK·DS·SM) 결과, render·diff·map 산출물이 바뀌지 않는다. 기존 테스트를 하나도 고치지 않고 통과해야 한다.
- `tests/screen-spec/renderer-versions.txt`·`map-versions.txt` 주석에 적힌 원본 파일은 고치지 않는다.
- `init` 산출물을 바꾸지 않는다. `drafts/`를 `.gitignore`에 넣지 않는다(§4.4).
- 출력 줄은 탭으로 나눈다. 검사 줄은 lint 형식 `<규칙 ID>\t<수준>\t<경로>\t<메시지>`, 그 밖은 `outfile.line(종류, 경로, 메시지)`.
- 종료 코드: `오류`가 하나라도 있으면 1, 아니면 0.
- 경로·이름은 NFC로 비교한다. 새로 만드는 폴더·파일 이름은 NFC다.
- `raw/`의 기존 파일은 수정·삭제·이름 변경하지 않는다. 지워도 되는 것은 이번 `save` 호출이 방금 만든 파일과 폴더뿐이다.
- 체크리스트 ID는 한번 정하면 뜻을 바꾸지 않고, 지우지 않는다. 쓰지 않게 되면 `retired: true`를 단다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 둘째 파일 쓰기가 실패하면 첫 파일뿐 아니라 이번 호출이 새로 만든 `raw/<앱>/<화면 폴더>/` 폴더도 남지 않아야 한다. 이미 있던 폴더는 남긴다. → Task 2 `test_second_write_fails_rolls_back`, `test_rollback_keeps_existing_folder`
- 저장할 경로의 상위 폴더(`raw/`, `raw/<앱>/`, 화면 폴더) 중 하나가 심볼릭 링크면 링크를 따라가 쓰지 않고 거부해야 한다. → Task 2 `test_symlinked_raw_dir_refused`
- `raw/`에는 썼는데 초안을 지우지 못한 경우: 저장 성공은 그대로 두고, 지우지 못한 경로를 `오류`로 알려 종료 1. 다시 `save`를 돌리면 "이미 저장돼 있다"가 나온다. → Task 2 `test_draft_delete_failure_reported`
- 초안 폴더에 사람이 둔 다른 파일(메모 등)이 있으면 그 파일과 폴더는 남긴다. 초안 한 쌍과 `progress.yaml`만 지운다. → Task 2 `test_unknown_file_keeps_folder`
- `--check`도 네 가지 사전 검사를 모두 한다. 부모 판본이 정리되지 않았는데 `생성 예정`이 나오면 안 된다. → Task 1 `test_check_mode_runs_all_checks`

---

### Task 1: `save` 사전 검사, `--check`, CLI

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/save_cmd.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_cmd.py` (`_real` → `real`, `_ensure_dir` → `ensure_dir`로 이름만 바꾸고 파일 안 호출부를 맞춘다. 동작은 그대로)
- Modify: `plugins/screen-spec/scripts/screen_spec/cli.py` (최상위 하위 명령 `save`, 모듈 docstring 사용법 한 줄)
- Test: `tests/screen-spec/test_save_cmd.py`

**Interfaces:**
- Consumes (PR 1, `draft_cmd`): `load_draft(root, arg) -> Draft`, `parent_of(root, draft) -> (version | None, model_rel | None)`, `DraftError(rel, message)`, `check(root, arg) -> (lines, code)`, `bump(root, arg) -> (lines, code)`(성공 줄 `버전\tvX.Y.Z`, `바뀐 ID\t<값>`), `real(root, rel) -> Path | None`. 그리고 `lint.specdoc.parse(text)`, `lint.specdoc.history_table(doc) -> (rows | None, err)`(행은 `(버전, 날짜, 내용, 바뀐 ID)` 튜플), `lint.screens.version_label`.
- Produces:
  - `save_cmd.save(root: Path, arg: str, check: bool) -> tuple[list[str], int]`
  - `save_cmd.preflight(root: Path, arg: str) -> tuple[Draft | None, list[str]]`: 네 검사를 순서대로 한다. 앞에는 `draft check` 줄(경고 포함, lint 형식 그대로), 실패하면 끝에 `오류` 한 줄을 붙인다. 통과하면 `(draft, 검사 줄)`, 실패하면 `(None, 줄)`.
  - `save_cmd.claimed_ids(text: str) -> frozenset[str] | None`: 기획 문서 개정 이력 마지막 행 `바뀐 ID` 칸의 백틱 안 값을 `", "`로 나눈 집합. `최초`·`없음`은 원소 하나짜리 집합. 표나 칸을 읽을 수 없으면 None.
  - CLI: `screen-spec save <초안 폴더> [--root .] [--check]`.

**검사 순서와 실패 줄(설계 §5.3).** 처음 실패한 곳에서 멈춘다.
1. `load_draft` 실패 → `오류\t<rel>\t<메시지>`.
2. `draft_cmd.check`의 줄을 모두 낸다. 종료 코드가 1이면 여기서 멈춘다(오류 줄은 이미 그 안에 있다. `오류` 줄을 더 붙이지 않는다).
3. `draft_cmd.bump`가 1이면 그 줄을 내고 멈춘다. 초안 버전 라벨이 bump 버전과 다르면 `오류\t<초안 폴더>\t초안 버전이 draft bump와 다르다(초안 <vA>, draft bump <vB>)`. 초안 문서의 `claimed_ids`가 None이거나 bump `바뀐 ID` 집합과 다르면 `오류\t<초안 문서 경로>\t개정 이력 마지막 행의 바뀐 ID가 draft bump의 값과 다르다(draft bump: <값>)`.
4. 부모가 있으면 `wiki/sources/<부모 stem>.md`가 있어야 한다. 없으면 `오류\t<부모 문서 raw 경로>\t부모 <vX><이/가> 정리되지 않았다. ingest로 정리한 뒤 저장한다`(조사는 `josa.iga(vX)`). 부모 stem은 `parent_of`가 준 모델 경로에서 `.screen.yaml`을 뺀 파일명이다.
5. `draft.raw_md`·`draft.raw_model` 중 하나라도 있으면(`fsutil.exists`, 끊어진 링크 포함) `오류\t<그 raw 경로>\t이미 있다. raw/는 덮어쓰지 않는다`. (`draft check`의 `_saved`가 보통 먼저 막는다. 이 검사는 그 사이에 생긴 파일을 위한 것이다.)

`--check`: 통과하면 검사 줄 뒤에 `생성 예정\t<raw_md>`, `생성 예정\t<raw_model>`을 내고 종료 0. 아무것도 쓰거나 지우지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성** (`test_draft_check.py`처럼 `make_repo(tmp, edits, git=True)`와 `pair()` 모양의 초안을 쓴다. CLI 테스트는 하위 프로세스, 나머지는 `save_cmd.save(root, D, check)`를 직접 부른다. 실제 트리는 `snapshot(root)`로 전후 비교)

```python
def test_check_mode_lists_targets(self):
    # 초안 = fixture v0.1.0 쌍, 부모 예시 v0.0.1(sources 있음)
    code, out = run(["save", D, "--check"])
    self.assertEqual(code, 0)
    self.assertEqual(out[-2:], [f"생성 예정\traw/sample/A-001_스플래시/{STEM02}.md",
                                f"생성 예정\traw/sample/A-001_스플래시/{STEM02}.screen.yaml"])
    self.assertEqual(snapshot(root), before)

def test_check_errors_stop(self):
    # 초안 모델 retry-button visible_in에 없는 상태 ID → SS-22 오류 줄이 나오고 종료 1, 생성 예정 줄 없음
def test_version_mismatch_refused(self):
    # mock.patch.object(draft_cmd, "bump", return_value=(["버전\tv0.2.0", "바뀐 ID\t~logo"], 0))
    self.assertEqual(out[-1], f"오류\t{D}\t초안 버전이 draft bump와 다르다(초안 v0.1.0, draft bump v0.2.0)")
def test_changed_ids_mismatch_refused(self):
    # bump를 버전은 v0.1.0, 바뀐 ID는 실제 값에서 ~logo를 뺀 값으로 mock
    self.assertRegex(out[-1], rf"^오류\t{re.escape(D + STEM02)}\.md\t개정 이력 마지막 행의 바뀐 ID가 draft bump")
def test_changed_ids_compared_as_set(self):
    # bump를 실제 값의 토큰 순서만 뒤집어 mock → 통과, 종료 0
def test_parent_not_ingested_refused(self):
    # 실제 트리에서 wiki/sources/A-001-스플래시-기획-v0.0.1.md를 지움
    self.assertRegex(out[-1], r"^오류\traw/sample/A-001_스플래시/A-001-스플래시-기획-v0\.0\.1\.md\t부모 v0\.0\.1이 정리되지 않았다")
def test_check_mode_runs_all_checks(self):
    # 위와 같은 부모 미정리 상태에서 --check → 같은 오류, 종료 1, "생성 예정" 줄 없음
def test_claimed_ids(self):
    self.assertEqual(save_cmd.claimed_ids(DOC_TEXT), frozenset({"+brand-area", ..., "~status-message"}))  # fixture 마지막 행 그대로
    self.assertIsNone(save_cmd.claimed_ids("# 표 없음\n"))
def test_draft_error(self):
    # 초안 폴더 없음 → "오류\tdrafts/sample/A-009_없음/\t..." 종료 1
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_save_cmd.py -v` / Expected: FAIL(`ModuleNotFoundError: No module named 'screen_spec.save_cmd'`, CLI는 `invalid choice: 'save'`)

- [ ] **Step 3: `draft_cmd.py`에서 `_real`·`_ensure_dir`를 `real`·`ensure_dir`로 이름 바꾸기.** 그다음 `save_cmd.py`에 `claimed_ids`, `preflight`, `save`(이 Task에서는 `check=False`면 `NotImplementedError`를 올린다. 쓰기는 Task 2에서 한다)를 만든다. 모듈 docstring에 사용법과 "`raw/<앱>/`에 쓰는 유일한 길"을 적는다.

- [ ] **Step 4: `cli.py`에 `save` 추가.** `p_save = sub.add_parser("save", help="승인된 초안 한 쌍을 raw/에 저장한다")`, 위치 인자 `folder`, `--root`, `--check`. 실행부는 `draft`와 같은 모양(루트 확인, `reconfigure`, 줄 출력, 코드 반환).

- [ ] **Step 5: 통과 확인** — Run: `python -m unittest tests/screen-spec/test_save_cmd.py tests/screen-spec/test_draft_check.py tests/screen-spec/test_draft_bump.py -v` / Expected: OK

- [ ] **Step 6: 커밋** — `git commit -m "feat: #8 screen-spec save 사전 검사와 --check"`

---

### Task 2: `save` 쓰기, 되돌리기, 초안 지우기, install.md

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/save_cmd.py`
- Modify: `plugins/screen-spec/docs/install.md` (새 절 "저장 (save)"을 "초안 검사와 버전 계산 (draft)" 절 뒤에)
- Test: `tests/screen-spec/test_save_cmd.py`

**Interfaces:**
- Consumes: Task 1의 `preflight`, `draft_cmd.real`, `draft_cmd.ensure_dir`, `fsutil.bad_parent(root, rel) -> (sub, 이유) | None`, `fsutil.exists`, `fsutil._default_mode()`.
- Produces:
  - `save_cmd.create(path: Path, data: bytes) -> None`: `os.open(path, O_WRONLY | O_CREAT | O_EXCL, _default_mode())`로 만들고 다 쓴다. 쓰다가 실패하면 그 파일을 지우고 예외를 다시 올린다. 테스트가 이 함수를 mock한다.
  - `save(root, arg, check=False)`의 성공 출력: 검사 줄, `생성\t<raw_md>`, `생성\t<raw_model>`, 지운 것마다 `삭제\t<drafts 경로>`(초안 문서, 초안 모델, `progress.yaml`(있을 때), 마지막으로 빈 초안 폴더 `drafts/<앱>/<폴더>/`). 종료 0.

**쓰기 순서:**
1. `fsutil.bad_parent(root, draft.raw_md)`가 None이 아니면 `오류\t<그 조각 경로>/\t<이유>`. 아무것도 쓰지 않는다.
2. `raw/`, `raw/<앱>/`, 화면 폴더 중 없는 것을 위에서부터 만든다(이미 있는 항목은 NFC가 같은 이름을 따른다: `ensure_dir`과 같은 규칙). 이번에 만든 폴더를 기록한다.
3. 초안 바이트를 그대로(`read_bytes`) 문서, 모델 순으로 `create`한다.
4. 2·3에서 `OSError`가 나면 이번에 만든 파일을 지우고, 이번에 만든 폴더를 깊은 것부터 비어 있을 때만 지운다. 출력은 `오류\t<실패한 raw 경로>\t쓰지 못했다: <outfile.exc_line(exc)>`, 종료 1.
5. 성공하면 초안 문서, 초안 모델, `progress.yaml`(있으면)을 지우고, 초안 폴더가 비었으면 지운다. 하나라도 지우지 못하면 `오류\t<그 drafts 경로>\t지우지 못했다: <exc_line>. raw/에는 저장됐다. 이 파일은 직접 지운다`. 나머지는 계속 지운다. 종료 1.
- `drafts/<앱>/`는 비어도 지우지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_save_writes_pair_and_removes_draft(self):
    # 초안 폴더에 progress.yaml도 둔다
    code, out = run(["save", D])
    self.assertEqual(code, 0)
    self.assertEqual([l for l in out if not l.split("\t")[0].startswith(("SS-", "WK-", "SM-", "DS-"))], [
        f"생성\traw/sample/A-001_스플래시/{STEM02}.md",
        f"생성\traw/sample/A-001_스플래시/{STEM02}.screen.yaml",
        f"삭제\t{D}{STEM02}.md", f"삭제\t{D}{STEM02}.screen.yaml",
        f"삭제\t{D}progress.yaml", f"삭제\t{D}"])
    self.assertEqual((root / "raw/sample/A-001_스플래시" / (STEM02 + ".md")).read_text(encoding="utf-8"), DOC_TEXT)
    self.assertFalse((root / D).exists())
    self.assertTrue((root / "drafts/sample").is_dir())

def test_saved_tree_passes_lint(self):
    # save 뒤 ingest를 흉내 내 sources 페이지 두 개를 draft check의 overlay와 같은 모양으로 고친 다음
    # lintcase.lint(root, base, rules=("SS-",))에 오류 수준 줄이 없다
def test_new_screen_creates_folder(self):
    # H-001 초안(test_draft_check의 H_MODEL/H_DOC, screen-map fixture) → raw/shop/H-001_홈/ 이 생기고 두 파일이 있다
def test_second_write_fails_rolls_back(self):
    # H-001 사례에서 create를 두 번째 호출에서 OSError("disk full")로 mock
    self.assertEqual(code, 1)
    self.assertRegex(out[-1], r"^오류\traw/shop/H-001_홈/H-001-홈-기획-v0\.0\.1\.screen\.yaml\t쓰지 못했다: ")
    self.assertFalse((root / "raw/shop/H-001_홈").exists())
    self.assertTrue((root / H_DIR).is_dir())   # 초안은 그대로
def test_rollback_keeps_existing_folder(self):
    # A-001 개정 사례에서 두 번째 create 실패 → raw/sample/A-001_스플래시/ 는 남고 내용은 저장 전과 같다
def test_first_write_exists_refused(self):
    # create를 FileExistsError로 mock → 오류 줄, raw는 저장 전과 같다
def test_symlinked_raw_dir_refused(self):
    # H-001 사례에서 raw/shop 을 다른 임시 폴더를 가리키는 심볼릭 링크로 만든다 → 오류, 링크 대상 폴더는 비어 있다
def test_unknown_file_keeps_folder(self):
    # 초안 폴더에 메모.txt → 저장 성공, 메모.txt와 폴더는 남고 "삭제\t{D}" 줄은 없다
def test_draft_delete_failure_reported(self):
    # os.unlink를 초안 문서 경로에서만 PermissionError로 mock → raw 두 파일은 있고, 오류 줄 하나, 종료 1
    # 이어서 다시 save → "이미 ... 저장돼 있다" 오류
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_save_cmd.py -v` / Expected: 새 테스트 FAIL(`NotImplementedError`)

- [ ] **Step 3: `create`와 `save`의 쓰기·되돌리기·지우기 구현**

- [ ] **Step 4: 통과 확인** — Run: `python -m unittest tests/screen-spec/test_save_cmd.py -v` / Expected: OK

- [ ] **Step 5: `install.md`에 "저장 (save)" 절 추가.** 담을 것: 사용법, `raw/<앱>/`에 쓰는 유일한 길, 검사 네 가지와 순서(위 표의 실패 줄 그대로), `--check`, 출력 줄(`생성`·`생성 예정`·`삭제`·`오류`·앞에 오는 lint 줄), 종료 코드, 실패 시 이번 호출이 만든 파일·폴더만 지운다는 것, 초안 삭제 실패 때의 상태, `save`는 ingest·render·map을 부르지 않는다는 것(스킬이 순서대로 부른다). 같은 절에 "`drafts/` 커밋 여부": 플러그인은 `drafts/`를 `.gitignore`에 넣지 않는다. 재개는 같은 작업 폴더 기준이다. 대상 저장소가 `drafts/`를 커밋하면 다른 기기에서도 이어 갈 수 있다. 커밋하지 않으려면 대상 저장소가 직접 `.gitignore`에 넣는다. `cli.py` docstring 사용법 줄도 맞춘다.

- [ ] **Step 6: 전체 테스트** — Run: `python -m unittest discover -s tests/screen-spec 2>&1 | tail -3` / Expected: `OK`

- [ ] **Step 7: 커밋** — `git commit -m "feat: #8 screen-spec save 쓰기와 되돌리기"`

---

### Task 3: 체크리스트 `checklist.yaml`

**Files:**
- Create: `plugins/screen-spec/docs/checklist.yaml`
- Create: `tests/screen-spec/checklist-ids.txt` (지금까지 낸 ID 목록. 한 줄에 하나, `#` 주석 머리말에 "줄을 지우거나 고치지 않는다. 범주를 더하면 줄을 더한다")
- Modify: `plugins/screen-spec/docs/install.md` ("확장" 절에 로컬 체크리스트 한 단락)
- Modify: `tests/screen-spec/test_package.py` (`test_docs_ship_with_plugin`의 목록에 `checklist.yaml` 추가. 기존 단언은 그대로)
- Test: `tests/screen-spec/test_checklist.py`

**형식:**

```yaml
# 화면 기획 체크리스트. ID는 뜻을 바꾸지 않고 지우지 않는다. 더하기만 한다.
checklist_version: 1
categories:
  - id: data-loading
    name: 데이터 로딩
    hints:                      # 질문 실마리. 스킬이 문장을 만든다
      - 화면에 들어올 때 불러오는 데이터가 있는가
      - 데이터가 먼저 오면 애니메이션·최소 표시 시간을 지키는가
    record: [상태(로딩), 확정 스펙]   # 설계 §6.1 "기록 위치"
    # retired: true             # 쓰지 않게 된 범주에만 단다
```

- 범주 16개를 설계 §6.1 표의 순서·ID·이름·기록 위치 그대로 둔다. 기록 위치는 표의 쉼표로 나눈 항목을 목록 원소로 옮긴다(`요소 props(asset, animation)`처럼 괄호 안 쉼표는 나누지 않는다).
- `hints`는 범주마다 1개 이상. 문구는 빌더가 정한다(설계 §11). #8 본문의 예(로띠인가 → 데이터가 먼저 오면 3초를 유지하나)를 `assets`·`timing`에 반영한다.
- 상태 종류에 대응하는 범주(`data-loading`, `error-offline`, `empty`, `permission`)의 `na` 기록은 상태 표의 `해당 없음` 행, 나머지는 확정 스펙의 한 줄이라는 규칙(설계 §6.1)을 파일 머리 주석에 적는다.

**로컬 파일 규칙(install.md에 적는다):** 대상 저장소 루트의 `screen-spec.checklist.local.yaml`(선택). 형식은 플러그인 파일과 같다. ID는 `local-`로 시작한다. 플러그인 범주를 지우거나 고치지 않고 더하기만 한다. 형식이 틀리면 스킬은 로컬 범주 없이 진행하고 그 사실을 알린다.

- [ ] **Step 1: 실패하는 테스트 작성** (`yamlio.load_text_strict`로 읽는다)

```python
SPEC_IDS = ["data-loading", "timing", "assets", "error-offline", "empty", "permission", "dark-mode",
            "size-orientation-font", "a11y", "back-reentry", "transition-stack", "deeplink-push",
            "copy-i18n", "interruption", "input-during-loading", "keyboard"]

def test_spec_categories_in_order(self):
    self.assertEqual(data["checklist_version"], 1)
    self.assertEqual([c["id"] for c in data["categories"]][:16], SPEC_IDS)

def test_category_shape(self):
    # 각 범주: 키는 {id, name, hints, record} ⊆ keys ⊆ {id, name, hints, record, retired}
    # id는 ^[a-z][a-z0-9-]*$이고 local-로 시작하지 않으며 중복 없음, name은 비지 않은 문자열
    # hints·record는 비지 않은 문자열 목록, retired가 있으면 True

def test_ids_never_removed(self):
    # checklist-ids.txt의 모든 ID가 파일에 있고(retired여도 있다), 파일의 모든 ID가 목록에 있다
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_checklist.py -v` / Expected: FAIL(파일 없음)

- [ ] **Step 3: `checklist.yaml`, `checklist-ids.txt` 작성, `test_package.py` 목록에 더하기, install.md "확장" 절에 로컬 파일 단락 추가**

- [ ] **Step 4: 통과 확인** — Run: `python -m unittest tests/screen-spec/test_checklist.py tests/screen-spec/test_package.py tests/screen-spec/test_no_reference_strings.py -v` / Expected: OK

- [ ] **Step 5: 커밋** — `git commit -m "feat: #8 화면 기획 체크리스트 범주"`

---

### Task 4: 진행 기록 형식과 storage-rules

**Files:**
- Modify: `plugins/screen-spec/docs/storage-rules.md` §2 "화면 ID 등록부", §3 "경로"의 `drafts/` 항목 뒤에 새 소절 "### 진행 기록"
- Test: `tests/screen-spec/test_progress_format.py`

**문서 변경:**
- §2: "등록한 ID는 지우거나 다른 화면에 다시 주지 않는다" 줄 아래에 한 줄. "지우지 않는다"는 커밋된 ID에 적용한다. 브레인스토밍이 기획을 시작할 때 작업 트리 등록부에 등록한 ID는, 기획을 버리면 기준 커밋(`HEAD`) 등록부에 없는 것만 되돌린다.
- §3 `drafts/` 항목: "#8은 진행 기록 같은 다른 파일을 더할 수 있다. 형식과 이름은 #8이 정한다" 줄을 "진행 기록 `progress.yaml`을 둔다(아래 진행 기록)"로 바꾼다.
- §3 "### 진행 기록" 소절: 설계 §7의 YAML 예를 그대로 코드 블록(```` ```yaml ````)으로 싣고, 아래를 적는다.
  - 경로 `drafts/<앱>/<화면ID>_<화면이름>/progress.yaml`. 스킬이 답을 받을 때마다 초안 한 쌍과 함께 갱신한다.
  - 키: `progress_version`(1), `mode`(`new`|`revise`), `screen`, `parent`(`none` 또는 부모 버전), `input`(`name`, `action`, `entry`, `next`), `checklist`(`id`, `status`, `note`), `asked`, `registered`.
  - `status`: `open`(아직 묻지 않음·답 기다림), `closed`(답을 받아 기획에 반영), `na`(해당 없음, 이유를 `note`와 기획 문서에), `undecided`(사용자가 정하지 못함, 기획 문서 미확정 사항에). 저장은 `open`이 하나도 없을 때만 한다.
  - 재개: 화면 폴더에 `progress.yaml`이 있으면 `asked`부터 이어 간다.
  - 키는 더하기만 한다. 형식을 바꿔야 하면 `progress_version`을 올린다. 스킬은 모르는 `progress_version`을 만나면 덮어쓰지 않고 멈춘다.
  - lint는 이 파일을 검사하지 않는다. `screen-spec save`가 저장에 성공하면 지운다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_storage_rules_progress_example(self):
    # storage-rules.md의 "### 진행 기록" 소절 안 첫 ```yaml 블록을 yamlio.load_text_strict로 읽는다
    self.assertEqual(value["progress_version"], 1)
    self.assertIn(value["mode"], ("new", "revise"))
    self.assertEqual(set(value), {"progress_version", "mode", "screen", "parent", "input",
                                  "checklist", "asked", "registered"})
    self.assertEqual(set(value["input"]), {"name", "action", "entry", "next"})
    for item in value["checklist"]:
        self.assertIn(item["status"], ("open", "closed", "na", "undecided"))
        self.assertIn(item["id"], checklist_ids)   # docs/checklist.yaml의 ID

def test_storage_rules_committed_ids_line(self):
    # §2 소절에 "커밋된 ID"와 "HEAD"가 있다
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_progress_format.py -v` / Expected: FAIL(소절 없음)

- [ ] **Step 3: storage-rules §2·§3 수정**

- [ ] **Step 4: 전체 테스트** — Run: `python -m unittest discover -s tests/screen-spec 2>&1 | tail -3` / Expected: `OK`. 그리고 `git diff develop --stat -- plugins/screen-spec/renderer plugins/screen-spec/scripts/screen_spec/model plugins/screen-spec/scripts/screen_spec/lint` 출력이 비어 있다(기존 산출물 원본 불변).

- [ ] **Step 5: 커밋** — `git commit -m "docs: #8 진행 기록 형식과 커밋된 ID 해석"`
