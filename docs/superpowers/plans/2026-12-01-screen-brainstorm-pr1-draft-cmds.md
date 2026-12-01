# 화면 기획 브레인스토밍 PR 1: 변경 계산과 `draft` 명령 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 초안 한 쌍을 승인 전에 검사하는 `screen-spec draft check`와, 올릴 버전·`바뀐 ID`를 계산하는 `screen-spec draft bump`를 만든다.

**Architecture:** 버전 단위와 바뀐 ID 계산을 순수 모듈 `model/changes.py`로 두고, lint SS-14·SS-15의 정규화 비교가 같은 쌍 목록을 쓰게 한다. `draft_cmd.py`가 초안 폴더를 해석하고, `bump`는 `changes`를, `check`는 임시 폴더 격리 사본에 실제 `lint.run`과 `flowmap.build`를 돌려 초안 관련 줄만 낸다.

**Tech Stack:** Python 3.10+, 표준 라이브러리, 동봉 YAML(`yamlio`), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-01-screen-brainstorm-design.md` §5.1, §5.2, §10 PR 1

## Global Constraints

- 외부 패키지 없음. 테스트는 `python -m unittest discover -s tests/screen-spec -v`(CI와 같다).
- 기존 lint(SS·WK·DS·SM) 결과, render·diff·map 산출물이 바뀌지 않는다. 기존 테스트가 하나도 고쳐지지 않고 통과해야 한다.
- `model/diff.py`, `model/compare.py`, `model/normal.py` 등 `tests/screen-spec/renderer-versions.txt`·`map-versions.txt` 주석에 적힌 원본 파일은 고치지 않는다. 고치면 RENDERER_VERSION·MAP_VERSION을 올려야 하고 기존 산출물이 바뀐다. 필요한 함수는 import만 한다.
- 출력 줄은 탭으로 나눈다. 검사 줄은 lint 형식 `<규칙 ID>\t<수준>\t<경로>\t<메시지>`(`lint.format_issue`), 그 밖은 `<종류>\t<값>[\t<메시지>]`.
- 종료 코드: `오류`가 하나라도 있으면 1, 아니면 0.
- 경로·이름은 NFC로 비교한다.
- 초안 폴더: `drafts/<앱>/<화면ID>_<화면이름>/`. 초안 파일명은 `raw/`와 같다(`<화면ID>-<화면이름>-기획-vX.Y.Z.md`·`.screen.yaml`).
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 초안 폴더에 버전이 다른 쌍이 둘 남음(이름 바꾸기 전 파일이 남은 경우): 추측하지 말고 `오류`로 멈춰야 한다. → Task 2 `test_two_versions_error`
- 부모가 0.1 모델이고 초안이 0.2: 정규화 비교로 단위와 ID를 내야 하며 0.1끼리 원본 비교 경로를 타면 안 된다. → Task 1 `test_example_pair_matches_fixture_row`
- `draft check`가 실제 저장소에 파일을 하나라도 쓰거나 남김(임시 폴더 정리 실패 포함). → Task 3 `test_real_tree_untouched`
- 다른 화면의 기존 위반이 초안 탓으로 나와 `save`를 막음. → Task 3 `test_other_screen_issue_hidden`
- 인자로 준 초안 경로가 끝 `/` 없이, 또는 NFD로 들어옴. → Task 2 `test_path_forms`

---

### Task 1: `model/changes.py`와 SS-14·SS-15 공용화

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/model/changes.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/ss_history.py` (`_bump`의 정규화 분기, `_changes`의 정규화 분기)
- Test: `tests/screen-spec/test_model_changes.py`

**Interfaces:**
- Produces:
  - `MAJOR, MINOR, PATCH = "major", "minor", "patch"`
  - `flow_pairs(n, pn) -> tuple[tuple[str, object, object], ...]`: `(("entry", flow(n.entry,"from"), flow(pn.entry,"from")), ("next", flow(n.next,"to"), flow(pn.next,"to")))`. `n`, `pn`은 `normal.normalize` 결과.
  - `full_pairs(n, pn) -> tuple[...]`: `ss_history._bump` 패치 분기의 다섯 쌍과 같은 순서·키(`entry`, `next`, `elements`, `elements`(siblings), `states`).
  - `sets(cur, old) -> tuple[set[str], set[str], set[str]]`: (추가, 삭제, 내용 변경). 입력은 `{"elements"|"states": {ID: 필드}}`. SS-15 `_compare`의 집합 계산을 옮긴 것.
  - `shape_sets(n, pn) -> tuple[set[str], set[str], set[str], set[str]]`: `sets(...)`의 셋에 바뀐 흐름 키 집합을 더한 넷.
  - `unit(model, pmodel) -> str`: 둘을 정규화해 `flow_pairs` 중 하나라도 다르면 MAJOR, 아니고 `full_pairs` 중 하나라도 다르면 MINOR, 아니면 PATCH. 정규화 실패는 `ValueError`를 그대로 올린다.
  - `changed_ids(model, pmodel) -> list[str]`: 부호 붙은 ID. `shape_sets` 결과에 `model.diff._orders(n, pn)`의 키(순서가 바뀐 요소)를 `~`로 더한다. 흐름 키는 `~entry`·`~next`. 정렬: `+` 묶음, `~` 묶음, `-` 묶음 순, 묶음 안은 ID 사전순.
  - `next_version(parent: tuple[int,int,int] | None, unit: str) -> tuple[int,int,int]`: 부모 없음 → `(0,0,1)`. MAJOR `(x+1,0,0)`, MINOR `(x,y+1,0)`, PATCH `(x,y,z+1)`.
  - `compute(model, pmodel | None, parent: tuple | None) -> tuple[tuple[int,int,int], str]`: (버전, `바뀐 ID` 칸 값). 부모 없음 → `((0,0,1), "최초")`. PATCH → `"없음"`. 아니면 `", ".join(changed_ids(...))`.

- [ ] **Step 1: 실패하는 테스트 작성** (`tests/screen-spec/test_model_changes.py`, `lintcase`의 `EXAMPLE`, `FIXTURE02`, `STEM02`, `MODEL_DIR` 사용, 모델은 `yamlio.load_text_strict`로 읽는다)

```python
def test_example_pair_matches_fixture_row(self):
    # 예시 v0.0.1(0.1) → fixture v0.1.0(0.2). fixture 개정 이력 마지막 행과 같아야 한다
    self.assertEqual(changes.unit(v010, v001), changes.MINOR)
    self.assertEqual(changes.changed_ids(v010, v001), [
        "+brand-area", "+feedback-area", "~check-failed", "~default", "~loading",
        "~logo", "~next", "~offline", "~retry-button", "~status-message"])

def test_same_model_is_patch(self):
    self.assertEqual(changes.compute(v010, v010, (0, 1, 0)), ((0, 1, 1), "없음"))

def test_first_version(self):
    self.assertEqual(changes.compute(v010, None, None), ((0, 0, 1), "최초"))

def test_flow_target_change_is_major(self):
    # next[0].to를 [H-001] → [A-002]로 바꾼 v010
    self.assertEqual(changes.compute(changed, v010, (0, 1, 0)), ((1, 0, 0), "~next"))

def test_transition_only_is_minor(self):
    # next[0].transition replace → push
    self.assertEqual(changes.compute(changed, v010, (0, 1, 0)), ((0, 2, 0), "~next"))

def test_order_swap_listed(self):
    # feedback-area 안 status-message와 retry-button 순서를 바꾼 v010
    version, ids = changes.compute(swapped, v010, (0, 1, 0))
    self.assertEqual(version, (0, 2, 0))
    res = diff.compare(v010, swapped, None, from_version="v0.1.0", to_version="v0.2.0", screen_id="A-001")
    moved = {"~" + e["id"] for e in res["elements"] if e["order"]}
    self.assertTrue(moved)
    self.assertLessEqual(moved, set(ids.split(", ")))

def test_removed_sorted_last(self):
    # retry-button 삭제(visible_in·transitions 참조도 함께 정리한 모델)
    ids = changes.changed_ids(removed, v010)
    self.assertEqual(ids[-1], "-retry-button")
```

- [ ] **Step 2: 실패 확인**

Run: `python -m unittest tests/screen-spec/test_model_changes.py -v` (저장소 루트, `-s` 없이 실행해도 테스트 파일이 `sys.path`를 맞춘다 — 기존 테스트 머리말과 같게 쓴다)
Expected: FAIL, `ModuleNotFoundError: No module named 'screen_spec.model.changes'`

- [ ] **Step 3: `model/changes.py` 구현** — 위 Interfaces 그대로. `_orders`는 `from .diff import _orders`로 가져온다(diff.py는 렌더러 원본이라 고치지 않는다; 주석으로 이유를 적는다).

- [ ] **Step 4: `ss_history.py`가 `changes`를 쓰게 고친다**
  - `_bump` 정규화 분기: `pairs` 두 갈래를 `changes.flow_pairs(n, pn)`(마이너) / `changes.full_pairs(n, pn)`(패치)로 바꾼다. 메시지와 루프는 그대로.
  - `_compare`: `added`·`removed`·`changed`(흐름 제외) 계산을 `changes.sets(cur, old) -> tuple[set, set, set]`로 옮기고 `_compare`는 그 결과에 `changed |= flows`를 한다. `cur`·`old` 모양은 지금과 같다(`{"elements"|"states": {ID: 필드}}`). 0.1 원본 분기와 정규화 분기 모두 이 함수를 쓴다.
  - `changes.shape_sets(n, pn)`은 `sets({"elements": n.elements, "states": n.states}, {"elements": pn.elements, "states": pn.states})`에 흐름 키 집합(`{k for k in ("entry","next") if not same(getattr(n,k), getattr(pn,k))}`)을 더해 돌려준다.

- [ ] **Step 5: 새 테스트와 전체 테스트 통과 확인**

Run: `python -m unittest discover -s tests/screen-spec -v 2>&1 | tail -3`
Expected: `OK` (기존 테스트 수 + 7, 실패 0)

- [ ] **Step 6: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/model/changes.py plugins/screen-spec/scripts/screen_spec/lint/ss_history.py tests/screen-spec/test_model_changes.py
git commit -m "refactor: #8 버전 단위·바뀐 ID 계산을 model/changes로 꺼냄"
```

---

### Task 2: 초안 폴더 해석과 `screen-spec draft bump`

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/draft_cmd.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/cli.py` (하위 명령 `draft`, 그 아래 `bump`·`check`; 모듈 docstring 사용법 두 줄)
- Test: `tests/screen-spec/test_draft_bump.py`

**Interfaces:**
- Consumes: `changes.compute(model, pmodel, parent)`, `lint.screens.parse_folder/parse_file/version_label`, `yamlio.load_text_strict`.
- Produces:
  - `class DraftError(Exception)`: `args[0]`는 `(경로, 메시지)`가 아니라 메시지 한 줄, 속성 `rel`은 문제 경로.
  - `@dataclass(frozen=True) class Draft`: `rel: str`(`"drafts/<앱>/<폴더>/"`, NFC), `app: str`, `folder: str`, `screen_id: str`, `name: str`, `version: tuple[int,int,int]`, `md: str`, `model: str`(파일명), 프로퍼티 `raw_dir -> str`(`"raw/<앱>/<폴더>/"`), `md_rel`·`model_rel`(초안 경로), `raw_md`·`raw_model`(가정 raw 경로).
  - `load_draft(root: Path, arg: str) -> Draft`: 인자를 루트 기준 상대 경로로 NFC 정규화하고 끝 `/`를 맞춘다. 모양이 `drafts/<앱>/<폴더>/`가 아니거나, 폴더가 없거나, 화면 파일(`parse_file`이 해석하는 것, ID·이름이 폴더와 같은 것)이 정확히 같은 버전의 `md`+`model` 한 쌍이 아니면 `DraftError`. `progress.yaml` 등 다른 파일은 무시.
  - `parent_of(root: Path, draft: Draft) -> tuple[tuple[int,int,int] | None, str | None]`: `raw_dir`의 버전 중 가장 큰 것과 그 모델 경로. 폴더가 없으면 `(None, None)`.
  - `bump(root: Path, arg: str) -> tuple[list[str], int]`: 성공 줄 `버전\tvX.Y.Z`, `바뀐 ID\t<값>`. 실패 `오류\t<경로>\t<메시지>` 한 줄과 1.
  - CLI: `screen-spec draft bump <초안 폴더> [--root .]`.

- [ ] **Step 1: 실패하는 테스트 작성** (`make_repo(..., git=False)`로 예시 트리를 만들고 `drafts/sample/A-001_스플래시/`에 파일을 둔다; CLI는 `test_diff_cmd.run_cli`처럼 하위 프로세스로)

```python
def test_first_version_new_screen(self):
    # A-002_로그인 초안 v0.0.1(등록부에 A-002 있음), raw 폴더 없음
    self.assertEqual(run(["draft", "bump", "drafts/sample/A-002_로그인/"]),
                     (0, ["버전\tv0.0.1", "바뀐 ID\t최초"]))

def test_revision_from_example(self):
    # 초안 = fixture v0.1.0 한 쌍, 부모 = 예시 v0.0.1
    code, out = run(["draft", "bump", "drafts/sample/A-001_스플래시"])
    self.assertEqual(code, 0)
    self.assertEqual(out[0], "버전\tv0.1.0")
    self.assertTrue(out[1].startswith("바뀐 ID\t+brand-area, +feedback-area, ~check-failed"))

def test_two_versions_error(self):
    # 초안 폴더에 v0.1.0 쌍과 v0.2.0 쌍
    code, out = run(["draft", "bump", "drafts/sample/A-001_스플래시/"])
    self.assertEqual(code, 1)
    self.assertRegex(out[0], r"^오류\tdrafts/sample/A-001_스플래시/\t")

def test_missing_half_error(self):       # .md만 있음 → 오류, 종료 1
def test_not_drafts_path_error(self):    # "raw/sample/A-001_스플래시/" → 오류, 종료 1
def test_unreadable_model_error(self):   # 모델 YAML 깨짐 → 오류\t<초안 모델 경로>\t..., 종료 1

def test_path_forms(self):
    # 끝 "/" 없음, NFD 인자, 절대 경로가 모두 같은 출력
```

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_draft_bump.py -v` / Expected: FAIL(`invalid choice: 'draft'`)

- [ ] **Step 3: `draft_cmd.py`의 `DraftError`, `Draft`, `load_draft`, `parent_of`, `bump` 구현.** 모델을 못 읽거나 `normalize`가 `ValueError`면 그 파일 경로로 `오류`. 부모 모델을 못 읽으면 부모 경로로 `오류`.

- [ ] **Step 4: `cli.py`에 `draft` 하위 명령 그룹** (`p_draft = sub.add_parser("draft", help="승인 전 초안을 검사하고 버전을 계산한다")`, 그 아래 `add_subparsers(dest="draft_command", required=True)`, `bump`·`check` 각각 위치 인자 `folder`와 `--root`). 실행부는 `diff`와 같은 모양(루트 확인, `reconfigure`, 줄 출력, 코드 반환). `check`는 Task 3에서 채운다; 이 Task에서는 파서만 두고 `draft_cmd.check`를 부른다.

- [ ] **Step 5: 통과 확인** — Run: `python -m unittest tests/screen-spec/test_draft_bump.py -v` / Expected: OK

- [ ] **Step 6: 커밋** — `git commit -m "feat: #8 screen-spec draft bump"`

---

### Task 3: `screen-spec draft check`와 문서

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_cmd.py` (`overlay`, `check`)
- Modify: `plugins/screen-spec/docs/install.md` (새 절 "초안 검사와 버전 계산 (draft)"을 "버전 비교 (diff)" 절 뒤에)
- Test: `tests/screen-spec/test_draft_check.py`

**Interfaces:**
- Consumes: `Draft`, `load_draft`, `parent_of`(Task 2), `lint.run(root, base=None)`, `lint.format_issue`, `lint.build_context`, `model.flowmap.build(ctx)`(`.alerts`의 `Alert.rule/text/path/level/message`), `lint.Issue`.
- Produces:
  - `overlay(root: Path, draft: Draft, dest: Path) -> None`: `dest`에 `screen-spec.config.yaml`, `screen-ids.yaml`, `raw/`, `wiki/`를 있으면 복사(심볼릭 링크는 따라가지 않고 복사하지 않는다), 초안 한 쌍을 `dest/raw_dir`에 복사, 가짜 sources 페이지를 쓴다.
  - 가짜 sources 페이지 `wiki/sources/<초안 stem>.md` 본문(정확히):

    ```
    ---
    tags: [source]
    sources: [<md 파일명>, <model 파일명>]
    updated: <오늘 YYYY-MM-DD>
    status: current
    ---

    # draft check
    ```
    부모 stem의 sources 페이지가 있으면 프론트매터의 `status:` 줄을 `status: superseded`로 바꾸고 바로 뒤에 `superseded_by: <초안 stem>` 줄을 넣는다(기존 `superseded_by` 줄이 있으면 그 값을 바꾼다).
  - `check(root: Path, arg: str) -> tuple[list[str], int]`.

**낼 줄(설계 §5.1):**
1. `lint.run(dest)`의 Issue 중 경로가 `raw_md`, `raw_model`, `raw_dir`, `screen-ids.yaml`인 것. 앞의 셋은 경로를 `md_rel`, `model_rel`, `rel`로 바꿔 적는다.
2. 1에서 SS-16과, 경로가 `.`인 줄은 뺀다(격리 사본은 git 저장소가 아니다).
3. `flowmap.build(build_context(dest, None))`의 `SM-02` 알림 중 `text`가 `"<초안 ID> → "`로 시작하거나 `" → <초안 ID>:"`를 담은 것. 경로가 `raw_model`이면 `model_rel`로 바꾼다. 1의 SM 줄과 같은 줄은 한 번만 낸다.
4. 정렬은 `lint.core.sort_key`, 출력은 `lint.format_issue`. 오류 수준이 있으면 종료 1.
- `DraftError`는 `오류\t<rel>\t<메시지>`와 1.
- 임시 폴더는 `tempfile.TemporaryDirectory(prefix="screen-spec-draft-")`로 만들고 예외가 나도 지운다.

- [ ] **Step 1: 실패하는 테스트 작성** (`make_repo(..., git=True)`; 실제 트리 상태를 `sorted(p.relative_to(root) for p in root.rglob("*"))`와 파일 바이트로 기록해 비교)

```python
def test_clean_revision_passes(self):
    # 초안 = fixture v0.1.0 쌍(부모 예시 v0.0.1, sources 있음) → 오류 줄 없음, 종료 0
    code, out = run(["draft", "check", D])
    self.assertEqual(code, 0)
    self.assertFalse([l for l in out if l.split("\t")[1] == "오류"])
    self.assertFalse([l for l in out if l.startswith("WK-06")])

def test_path_remapped(self):
    # 초안 모델의 retry-button visible_in에 없는 상태 ID → SS-22 오류, 경로는 drafts/... 모델
    self.assertIn(f"SS-22\t오류\t{D}A-001-스플래시-기획-v0.1.0.screen.yaml\t", "\n".join(out))

def test_other_screen_issue_hidden(self):
    # 실제 raw에 다른 화면(H-001) 폴더를 SS-12 위반으로 둠 → 그 줄이 나오지 않음
def test_registry_issue_shown(self):
    # 등록부에 형식이 틀린 ID 항목 → screen-ids.yaml 경로 줄이 나옴
def test_wrong_history_ids(self):
    # 초안 개정 이력 마지막 행에서 ~offline을 뺌 → SS-15 오류, 종료 1
def test_neighbor_mismatch_sm02(self):
    # screen-map fixture 위: 초안이 next에 기획된 B를 적었는데 B의 entry.from에 초안 ID 없음
    # → "SM-02\t경고\t<B 모델 raw 경로>\t..." 한 줄, 종료 0
def test_real_tree_untouched(self):
    # check 전후 실제 트리의 파일 목록과 바이트가 같다. 임시 폴더 접두사 screen-spec-draft- 가 남지 않는다
def test_draft_error(self):
    # 초안 폴더 없음 → "오류\tdrafts/sample/A-009_없음/\t..." 종료 1
```

`test_neighbor_mismatch_sm02`는 `tests/screen-spec/fixtures/screen-map/`을 `make_repo(src=...)`로 복사해 쓴다. 그 안에서 기획돼 있고 현행인 화면 하나를 B로 고르고, 새 화면 초안의 `next`에 B를 넣는다(필요하면 등록부에 새 ID를 edits로 더한다).

- [ ] **Step 2: 실패 확인** — Run: `python -m unittest tests/screen-spec/test_draft_check.py -v` / Expected: FAIL(`check` 미구현)

- [ ] **Step 3: `overlay`, `check` 구현**

- [ ] **Step 4: 통과 확인** — Run: `python -m unittest tests/screen-spec/test_draft_check.py -v` / Expected: OK

- [ ] **Step 5: `install.md`에 절 추가.** 담을 것: 두 명령의 사용법, 초안 폴더 모양, 출력 줄 형식(`버전`·`바뀐 ID`·lint 형식·`오류`), 종료 코드, `check`가 "저장하고 정리까지 끝난 상태"를 임시 사본으로 흉내 내며 실제 트리에 쓰지 않는다는 것, 내는 줄의 범위(초안 한 쌍·등록부·초안 관련 SM-02), SS-16을 내지 않는 이유. `cli.py` docstring 사용법 두 줄도 맞춘다.

- [ ] **Step 6: 전체 테스트** — Run: `python -m unittest discover -s tests/screen-spec -v 2>&1 | tail -3` / Expected: `OK`

- [ ] **Step 7: 커밋** — `git commit -m "feat: #8 screen-spec draft check"`
