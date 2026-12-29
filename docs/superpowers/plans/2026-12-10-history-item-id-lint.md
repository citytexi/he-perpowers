# 개정 이력 항목 ID 누락 lint (SS-24·SS-25) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 개정 이력 마지막 행의 `<br>` 항목이 ID를 가리키지 않는 경우를 새 lint 규칙 SS-24·SS-25로 알린다. 새로 더한 기획 문서에만 낸다.

**Architecture:** `lint/ss_history.py`의 SS-23(`_items`) 옆에 `_coverage(row)`를 둔다. `_issues`가 문서가 대상인지(`_is_new`) 정해 `_history`에 넘기고, 대상일 때만 `_coverage`를 부른다. `draft check`는 lint를 격리 사본에서 돌리므로 따로 고치지 않는다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-10-history-item-id-lint-design.md`

## Global Constraints

- SS-23과 기존 규칙의 뜻·메시지는 바꾸지 않는다. 새 ID만 더한다.
- 두 규칙 모두 수준은 `오류`(`compat.ERROR`)다. `_doc`이 모든 줄을 ERROR로 내므로 그대로 쓴다.
- SS-24 메시지: `개정 이력 <버전> 행 항목 <n>에 바뀐 ID가 없다` (`n`은 1부터, `history_items` 순서).
- SS-25 메시지: `개정 이력 <버전> 행의 <토큰><josa.iga(토큰)> 어느 항목에도 없다` (토큰은 `바뀐 ID` 칸 순서대로 한 줄씩).
- 검사하지 않는 경우: `<br>` 없는 행, `바뀐 ID`가 `최초`·`없음`, `바뀐 ID` 칸 형식 오류(`_value`가 None).
- 대상 문서: `ss_git.added(ctx)`에 기획 문서 경로가 있으면 대상. `added`가 None이면 그 화면 폴더의 가장 큰 버전만 대상.
- 스킬 파일(`plugins/screen-spec/skills/**`)은 고치지 않는다.
- 전체 테스트: `python3 -m unittest discover -s tests/screen-spec` 통과, 예시 저장소 결과(`BASE_OUT`) 그대로.

## Review Focus

- `raw/`에 이미 커밋된 위반 판본(기준 커밋에 있음)은 SS-24·SS-25가 나오지 않아야 한다. → Task 1 `test_committed_version_skipped`
- git이 아닌 폴더에서 옛 버전이 위반이고 가장 큰 버전이 깨끗하면 아무것도 나오지 않아야 한다. → Task 1 `test_no_git_only_largest`
- 패치 행 `없음`에 `<br>`로 메모를 나눠도 위반이 아니어야 한다. → Task 1 `test_none_row_skipped`
- 부호 없는 백틱(`` `logo` ``)만 있는 항목은 ID 없는 항목이다. → Task 1 `test_unsigned_tick_item`
- `draft check`(git 아닌 격리 사본)에서 초안이 위반이면 초안 경로로 나와야 한다. → Task 1 `test_history_item_without_id`

---

### Task 1: SS-24·SS-25 규칙과 대상 문서 판별

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/ss_history.py` (모듈 docstring, `_issues`, `_history`, 새 `_is_new`·`_coverage`)
- Create: `tests/screen-spec/test_lint_ss24.py`
- Create: `tests/screen-spec/test_lint_ss25.py`
- Modify: `tests/screen-spec/test_draft_check.py` (테스트 하나 추가)

**Interfaces:**
- Consumes: `specdoc.history_items(content, changed) -> list[HistoryItem]` (`.ids`: 부호 붙은 토큰 튜플), `ss_git.added(ctx) -> frozenset | None`, `josa.iga(word) -> str`, 기존 `_value(cell)`, `FIRST`, `NONE`.
- Produces: `_is_new(ctx, sf, v) -> bool`, `_coverage(row) -> Iterator[tuple[str, str]]` (`(규칙 ID, 메시지)`), `_history(ctx, sf, v, parent, rows, pdoc, new)`.

테스트 공통 준비(SS-23 테스트와 같은 방식): `lintcase.make_repo(dir, with_v010({DOC2: DOC_TEXT.replace(OLD, content)}))`, `lintcase.lint(root, sha)`, `only(got, "SS-24")`. `OLD`는 `test_lint_ss23.py`의 것과 같다. 아래에서 쓰는 상수:

```python
FULL = ("`+brand-area, +feedback-area` 묶음<br>"
        "`~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next` 속성")
BAD = "`+brand-area, +feedback-area` 묶음<br>문구 다듬음"   # SS-24 항목 2 (SS-25도 난다)
```

- [ ] **Step 1: `test_lint_ss24.py` 작성**

```python
def test_full_coverage_passes(self):          # content=FULL → only(got,"SS-24")==Counter()
def test_item_without_id(self):              # content=FULL+"<br>문구 다듬음"
    # only(got,"SS-24")==Counter({("SS-24","오류",DOC2):1})
    # msgs==["개정 이력 v0.1.0 행 항목 3에 바뀐 ID가 없다"]; only(got,"SS-25")==Counter()
def test_unsigned_tick_item(self):           # content=FULL+"<br>`logo` 정리" → SS-24 1건, 항목 3
def test_no_br_row_passes(self):             # content=None(원본 행) → SS-24 없음
def test_none_row_skipped(self):             # edits=bump("v0.1.1","| v0.1.1 | 2026-11-28 | 문구 다듬음<br>오타 고침 | `없음` |", base=with_v010())
    # lint(root, sha) → SS-24·SS-25 모두 Counter()
def test_committed_version_skipped(self):    # root,_=make_repo(d, with_v010({DOC2: bad})); root,base=make_repo(root, with_v010({DOC2: bad}))
    # lint(root, base) → SS-24·SS-25 모두 Counter()
def test_no_git_only_largest(self):          # edits=bump("v0.1.1","| v0.1.1 | 2026-11-28 | 문구 다듬음 | `없음` |", base=with_v010({DOC2: bad}))
    # make_repo(d, edits, git=False); lint(root, None) → SS-24 Counter()
    # 같은 edits로 git=True, lint(root, sha) → SS-24 == Counter({("SS-24","오류",DOC2):1})
def test_storage_rules_lists_rules(self):    # storage-rules.md에 r"^\| SS-24 \|", r"^\| SS-25 \|" 행이 있다 (Task 2에서 통과)
```

`bad = DOC_TEXT.replace(OLD, BAD)`. `test_storage_rules_lists_rules`는 이 Task에서 실패로 둔다(Task 2 문서 작업이 통과시킨다). 이 Task의 Step 4는 이 테스트를 뺀 결과를 본다.

- [ ] **Step 2: `test_lint_ss25.py` 작성**

```python
def test_full_coverage_passes(self):         # content=FULL → only(got,"SS-25")==Counter()
def test_unmentioned_ids(self):              # content="`+brand-area` 묶음<br>`~logo` 속성"
    # only(got,"SS-25")==Counter({("SS-25","오류",DOC2):8})
    # "개정 이력 v0.1.0 행의 ~next가 어느 항목에도 없다" in msgs
def test_sign_must_match(self):              # content=FULL.replace("~logo","-logo") → SS-25 메시지에 "~logo" 1건
def test_no_br_row_passes(self):             # content=None → SS-25 Counter()
def test_example_unchanged(self):            # make_repo(d) 그대로 → got == BASE_OUT
```

- [ ] **Step 3: `test_draft_check.py`에 `test_history_item_without_id` 추가**

`self.repo(pair(doc=one(DOC_TEXT, "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음", "`+brand-area, +feedback-area` 묶음<br>문구 다듬음")))`, `code, out = self.run_check(D)` → `code == 1`, `f"SS-24\t오류\t{D + STEM02}.md\t개정 이력 v0.1.0 행 항목 2에 바뀐 ID가 없다"`가 `out`에 있다.

- [ ] **Step 4: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ss2[45].py'` 와 `python3 -m unittest tests/screen-spec/test_draft_check.py -k history_item`
Expected: 위반 기대 테스트가 FAIL(SS-24·SS-25 줄 없음). 통과 기대 테스트는 이미 PASS.

- [ ] **Step 5: `ss_history.py` 구현**

- `_is_new(ctx, sf, v) -> bool`: `added = ss_git.added(ctx)`; None이면 `v == max(sf.versions)`, 아니면 `sf.versions[v].get("md") in added`.
- `_coverage(row)`: `version, _, content, cell = row`. `_value(cell)`이 None이거나 `FIRST`·`NONE`이면 끝. `specdoc`의 `_BR`로 `content`에 `<br>`가 없으면 끝(`history_items`는 그때 칸 전체를 항목으로 돌려주므로 먼저 거른다; `_BR`을 import하거나 `history_items`와 같은 정규식을 쓴다). 항목마다 `ids`가 비면 SS-24. `바뀐 ID` 토큰 중 어느 항목의 `ids`에도 없는 것마다 SS-25.
- `_issues`: `new = _is_new(ctx, sf, v)`를 구해 `_history(..., pdoc, new)`로 넘긴다.
- `_history`: `yield from _items(rows[-1])` 바로 뒤에 `if new: yield from _coverage(rows[-1])`.
- 모듈 docstring 첫 줄에 SS-24·SS-25를 더한다.

- [ ] **Step 6: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ss2[345].py'` 와 `python3 -m unittest tests/screen-spec/test_draft_check.py`
Expected: `test_storage_rules_lists_rules` 하나만 FAIL, 나머지 PASS.

- [ ] **Step 7: Commit**

```bash
git add plugins/screen-spec/scripts/screen_spec/lint/ss_history.py tests/screen-spec/test_lint_ss24.py tests/screen-spec/test_lint_ss25.py tests/screen-spec/test_draft_check.py
git commit -m "feat: #54 개정 이력 항목 ID 누락을 알리는 SS-24·SS-25"
```

### Task 2: 규칙 문서

**Files:**
- Modify: `plugins/screen-spec/docs/storage-rules.md` §8 "개정 이력"(SS-23 줄 아래), §9 표(SS-23 행 아래)
- Modify: `plugins/screen-spec/docs/wiki-rules.md:205` (`SS-00~SS-23` → `SS-00~SS-25`)

**Interfaces:**
- Consumes: Task 1의 규칙 동작과 메시지.

- [ ] **Step 1: §8에 두 줄 추가** (SS-23 줄 바로 아래)
  - `<br>`로 나눈 마지막 행의 항목마다 부호 붙은 ID가 하나 이상 있어야 한다(SS-24).
  - `<br>`로 나눈 마지막 행의 `바뀐 ID` 칸의 ID마다 그것을 같은 부호로 가리키는 항목이 하나 이상 있어야 한다(SS-25). 없으면 `screen-spec diff`가 그 변경을 이유 없는 변경으로 낸다.
  - 두 규칙은 이번에 새로 더한 기획 문서에만 적용한다는 것과 그 이유(`raw/`의 옛 판본은 고칠 수 없다)를 한 줄로 적는다.

- [ ] **Step 2: §9 표에 SS-24·SS-25 행 추가** (근거 `§8`). 내용 칸에 Global Constraints의 검사하지 않는 경우와 대상 문서 조건(git `added`, 없으면 폴더의 가장 큰 버전)을 SS-23 행 문체로 적는다.

- [ ] **Step 3: `wiki-rules.md` 범위 수정**

- [ ] **Step 4: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 모두 PASS (`test_storage_rules_lists_rules` 포함).

- [ ] **Step 5: Commit**

```bash
git add plugins/screen-spec/docs/storage-rules.md plugins/screen-spec/docs/wiki-rules.md
git commit -m "docs: #54 storage-rules에 SS-24·SS-25"
```
