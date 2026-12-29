# na 범주 이유 검사 (DC-00~DC-02) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `na`로 닫은 범주에 "해당 없음" 표기나 이유가 없으면 `draft check`와 `save`가 잡는다.

**Architecture:** 새 모듈 `draft_na.py`가 `progress.yaml`, 체크리스트, 초안 문서, 부모 문서를 읽어 `Issue` 목록을 낸다. `draft_check.check`가 lint 줄에 이것을 더한다. lint 모듈에는 규칙을 더하지 않으므로 `raw/`에는 나올 수 없다.

**Tech Stack:** Python 3.10 표준 라이브러리, 동봉 PyYAML, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-29-draft-na-reason-check-design.md`

## Global Constraints

- DC-00 경고, DC-01 오류, DC-02 오류(부모에서 온 줄은 경고). 기존 검사 ID의 뜻과 메시지는 바꾸지 않는다.
- `screen-spec lint`의 출력은 바뀌지 않는다.
- `progress.yaml`이 없으면 DC 줄이 없다.
- `plugins/screen-spec/skills/**`는 고치지 않는다.
- 문장이 있는지만 보는 테스트는 만들지 않는다. 테스트 저장소는 `make_repo(git=False, map=False)`로 만든다.
- 고치는 동안 `python3 tests/screen-spec/run.py test_draft_na test_checklist test_draft_check test_save_cmd`, 끝에 `python3 tests/screen-spec/run.py` 한 번.
- 커밋은 Conventional Commits. 푸시와 PR은 사용자가 요청할 때만 한다.

## Review Focus

- 개정이 부모에 있던 `이유 미확정` 줄을 지움: 부모 줄과 같아도 오류여야 한다. (Task 2 `test_revision`)
- 범주 이름이 다른 이름의 앞부분임("키보드"와 "키보드 단축키"): 서로의 줄로 통과하지 않아야 한다. (Task 2 `test_name_not_prefix`)
- `이유: 미확정`이라고 적음: 이유로 치지 않아야 한다. (Task 2 `test_spec_line_forms`)
- `progress.yaml`이 깨졌거나 모르는 버전임: 조용히 넘어가지 않고 경고 한 줄을 내며 검사는 계속돼야 한다. (Task 2 `test_unreadable_progress_warns`)
- 로컬 체크리스트가 없거나 깨졌는데 `local-` 범주가 `na`임: 예외 없이 DC-00이어야 한다. (Task 2 `test_unknown_category_warns`)

---

### Task 1: 체크리스트 `na_states`

**Files:**
- Modify: `plugins/screen-spec/docs/checklist.yaml` (머리 주석, 범주 넷)
- Modify: `plugins/screen-spec/docs/install.md` ("로컬 체크리스트": `na_states`는 플러그인 범주 전용)
- Test: `tests/screen-spec/test_checklist.py`

**Interfaces:**
- Produces: 범주의 선택 키 `na_states: list[str]`. 값은 `specdoc.STATE_LABELS`의 키.

- [ ] **Step 1: 실패하는 테스트.** `test_category_shape`의 허용 키에 `na_states`를 더하고 아래를 추가한다.

```python
def test_na_states(self):
    got = {c["id"]: c["na_states"] for c in load()["categories"] if "na_states" in c}
    self.assertEqual(got, {
        "data-loading": ["loading"],
        "error-offline": ["error-recoverable", "error-unrecoverable", "offline"],
        "empty": ["empty", "partial"],
        "permission": ["permission-denied"]})
    for kinds in got.values():
        self.assertLessEqual(set(kinds), set(specdoc.STATE_LABELS) - {"default", "custom"})
```

- [ ] **Step 2:** `python3 tests/screen-spec/run.py test_checklist` → `test_na_states` 실패.
- [ ] **Step 3:** `checklist.yaml`에 위 값을 더하고, 머리 주석에 키의 뜻(상태 표에서 `해당 없음` 행을 찾을 상태 종류, 없으면 확정 스펙의 한 줄)을 적는다. `install.md`를 고친다.
- [ ] **Step 4:** 같은 명령 통과.
- [ ] **Step 5:** `git commit -m "feat: 체크리스트 범주에 na_states 추가"`

### Task 2: DC-00~DC-02 검사

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/draft_na.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/specdoc.py` (`bullets` 추가, `open_items`는 그대로)
- Modify: `plugins/screen-spec/scripts/screen_spec/draft_check.py` (`check`에서 호출)
- Modify: `plugins/screen-spec/docs/storage-rules.md` (8절), `plugins/screen-spec/docs/install.md` (`draft check`, `save`)
- Test: `tests/screen-spec/test_draft_na.py` (새 파일)

**Interfaces:**
- Consumes: `draft_folder.Draft`, `parent_of(root, draft, files) -> (버전, 모델 경로)`, `real(root, rel)`, `draft_progress.FILE`·`PROGRESS_VERSION`·`MAX_BYTES`, `specdoc.parse`·`first_table`·`HEADERS`·`STATE_LABELS`, `compat.PLUGIN_ROOT`.
- Produces:
  - `specdoc.bullets(body: str) -> list[str]`: 코드 펜스 밖의 모든 깊이의 `- `·`* ` 항목. 항목마다 첫 줄에 더 들여쓴 아래 줄을 `\n`으로 붙인다.
  - `draft_na.Category(name: str, na_states: tuple[str, ...])`
  - `draft_na.load_categories(root) -> dict[str, Category]`
  - `draft_na.check(root, draft, parent_md: str | None) -> list[Issue]`

메시지(범주는 `<이름>(<ID>)`로 적는다):

- DC-00: `na 범주의 이유를 검사하지 못했다: <까닭>`, `na 범주 <ID>의 이름을 체크리스트에서 찾을 수 없어 이유를 검사하지 못했다`
- DC-01: `na로 닫은 범주 <범주>의 "해당 없음" 표기가 <확정 스펙|상태 표>에 없다`
- DC-02: ``na로 닫은 범주 <범주>의 "해당 없음"에 이유가 없다: <줄의 첫 줄>. 사용자가 말한 이유가 있으면 `이유:` 뒤에 적고, 없으면 사용자에게 묻는다. 정하지 못했으면 미확정 사항에 `<결정>: 이유 미확정`을 적는다``. 부모에서 온 줄은 끝에 ` (부모 문서에서 온 줄)`을 붙인다.

- [ ] **Step 1: 실패하는 테스트.** `test_draft_check`의 `H_DIR`, `H_STEM`, `H_MODEL`, `H_DOC`, `MAP_FIXTURE`를 가져와 저장소를 만든다. 도우미:

```python
def run_na(self, na, spec="", rows=None, tbd="", parent=None, local=None):
    """na: 범주 ID 목록. spec: 확정 스펙에 더할 줄. rows: {상태 라벨: 내용 칸}. tbd: 미확정 사항 본문.
    draft_cmd.check의 DC 줄만 (ID, 수준, 메시지)로 낸다."""
```

테스트와 기대값:

```python
def test_spec_line_forms(self):
    ok = ("- 키보드: 해당 없음. 이유: 받을 값이 없다",
          "- 해당 없음(키보드): 받을 값이 없다. 이유: 보기만 한다",
          "- 키보드: 쓰지 않는다 (해당 없음)\n  - 이유: 보기만 한다",
          "- 해당 없는 범주\n  - **키보드**: 해당 없음. 이유: 보기만 한다")
    # ok마다 ids == []
    bad = ("- 해당 없음(키보드): 입력 칸이 없다",          # 25회차
           "- 키보드: 해당 없음. 이유: 미확정", "- 키보드: 해당 없음. 이유:")
    # bad마다 [("DC-02", "오류")], 메시지에 "키보드(keyboard)"

def test_tbd_line_forms(self):
    # spec="- 해당 없음(키보드): 입력 칸이 없다"일 때 아래 tbd마다 []
    for tbd in ("- 키보드: 해당 없음: 이유 미확정", "- 해당 없음(키보드): 이유 미확정",
                "- 키보드: 이유 미확정", "- 입력 칸이 없다: 이유 미확정"): ...
    # tbd="- 다크 모드: 이유 미확정"이면 [("DC-02", "오류")]

def test_missing_mark(self):          # spec 없음 → [("DC-01", "오류")]
def test_name_not_prefix(self):       # spec="- 키보드 단축키: 해당 없음. 이유: 없다" → [("DC-01", "오류")]
def test_state_rows(self):
    # empty: 두 행 모두 "이유: …" → []; 부분 성공만 이유 없음 → DC-02 하나, 메시지에 "부분 성공"
    # error-offline: 이유 없는 세 행 → DC-02 셋
    # permission 행의 상태 ID가 미확정 → DC-01
    # 미확정 사항 "- 권한 거부: 이유 미확정" → permission은 []
def test_only_na_checked(self):       # closed·undecided인 keyboard → []
def test_retired_and_local(self):
    # local-share(이름 "공유", na): "- 공유: 해당 없음. 이유: …" → [], 줄 없음 → DC-01
    # local-old(retired: true, na)도 같은 결과
def test_unknown_category_warns(self):  # 로컬 파일 없음 / 깨진 YAML → [("DC-00", "경고")], 종료 0
def test_unreadable_progress_warns(self):  # "a: [", "step: 9\n", "progress_version: 2\n" → DC-00 하나, 종료 0
def test_no_progress(self):           # progress.yaml 없음 → []
def test_revision(self):
    # 부모와 같은 이유 없는 줄 → [("DC-02", "경고")], 종료 0
    # 줄을 고쳤는데 이유 없음 → [("DC-02", "오류")]
    # 부모 미확정 사항에 있던 "이유 미확정"을 초안이 지움 → [("DC-02", "오류")]
    # 부모와 같은 이유 없는 상태 표 행 → 경고
def test_lint_never_reports_dc(self):
    # 이유 없는 na 문서를 raw/에 두고 lint.run → DC로 시작하는 규칙 없음
def test_save_blocked(self):          # 이유 없는 na 초안의 save → 종료 1, raw/에 파일 없음
```

- [ ] **Step 2:** `python3 tests/screen-spec/run.py test_draft_na` → `draft_na`가 없어 실패.
- [ ] **Step 3: `specdoc.bullets`와 `draft_na.py` 구현.** 비교 전 정규화는 NFC, `*`와 백틱 제거, 연속 공백 하나로. 부모에서 온 줄인지는 "정규화한 항목(상태 표는 라벨과 내용)이 부모에 있고 부모에서도 이유 검사에 걸린다"로 판정한다. 같은 이유 판정 함수를 초안과 부모에 함께 쓴다. 로컬 파일은 `fsutil.read_regular`와 `yamlio.load_text_strict`로 읽고, 실패하면 로컬 범주 없음으로 둔다.
- [ ] **Step 4: `draft_check.check`에 연결.** 이미 부르는 `parent_of`의 결과로 부모 문서 경로(모델 경로의 `.screen.yaml`을 `.md`로)를 만들고, `draft_na.check(...)`의 줄을 정렬 전 `out`에 더한다.
- [ ] **Step 5:** `python3 tests/screen-spec/run.py test_draft_na test_draft_check test_save_cmd test_draft_bump` 통과.
- [ ] **Step 6: 문서.** `storage-rules.md` 8절에 "### 확정 스펙"(`na` 표기 형식)을 "### 상태" 앞에 두고, "### 상태"의 `해당 없음` 줄에 `이유:` 표시를 더한다. 예시 자리는 `<범주 이름>`, `<이유>`로 쓰고 시나리오의 답을 적지 않는다. `install.md`의 "`check`와 `bump`는 다른 파일(`progress.yaml` 등)은 보지 않는다"를 고치고 DC 표를 더한다.
- [ ] **Step 7:** `python3 tests/screen-spec/run.py` 전체 통과. `git diff develop --stat`에 `skills/`와 기존 결과 트리가 없는지 본다.
- [ ] **Step 8:** `git commit -m "feat: na 범주의 해당 없음 이유를 draft check로 검사"`

### Task 3: 시나리오 27회차

**Files:**
- Modify: `tests/screen-spec/scenarios/brainstorm/input/1-splash-new.md` (`keyboard`), `README.md`(27회차 통과 조건), `record.md`, `transcripts/`, `result/`, `result-9/`

**Interfaces:**
- Consumes: Task 2의 커밋된 체크아웃. 통과 기준은 설계 "시나리오 판정 기준" 그대로다.

- [ ] **Step 1:** 대본 1과 README를 고쳐 실행 전에 커밋한다: `git commit -m "test: 시나리오 27회차 대본과 통과 기준"`. 이 커밋의 sha가 `record.md`의 체크아웃 커밋이다.
- [ ] **Step 2:** 새 작업 폴더에서 README "실행"대로 사례 9, 이어서 1~8을 돌린다. 스킬과 사용자 역할 모두 `sonnet`.
- [ ] **Step 3:** 설계의 통과 조건 셋으로 판정한다. 새 위반이 나오면 고치지 않고 멈춰 사용자에게 보인다.
- [ ] **Step 4:** README "결과 저장"대로 결과와 원문을 옮기고 `record.md`에 27회차를 적는다.
- [ ] **Step 5:** `python3 tests/screen-spec/run.py` 전체 통과.
- [ ] **Step 6:** `git commit -m "test: brainstorm 시나리오 27회차 결과"`

## 끝난 뒤

- 푸시와 PR은 사용자에게 묻는다. PR 본문은 한국어로 쓰고 #64를 가리킨다.
- #52를 닫기 전에 사용자에게 묻는다. "검사하는 뜻은 줄이지 않는다"는 완료 조건과 #106에서 지운 스킬 문구 검사를 어떻게 처리할지 정해야 한다. #52를 닫는 말을 커밋과 PR에 쓰지 않는다.
