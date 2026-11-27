# 디자인 준비 검사(DS) Implementation Plan (#22, #7 PR 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 모델에서 "디자이너가 작업하기 전에 빠진 것"을 DS-01~DS-09로 계산해, 같은 함수로 lint 줄과 뷰어 검사 데이터(검사 섹션, `⚠n` 배지, 왼쪽 요약)를 만든다.

**Architecture:** 검사 계산은 순수 함수 하나 `model/readiness.evaluate(norm, screen_id, max_percent)`가 맡는다. lint 규칙 모듈 `lint/ds_ready.py`는 화면 폴더마다 가장 큰 버전의 모델에 이 함수를 돌려 실패 항목만 `Issue`로 낸다. 렌더러는 새 패널 `checks`(왼쪽 자리)가 같은 함수 결과를 패널 데이터 `checks` 키에 넣고, Python이 요약·배지 마크업을, JS가 속성 패널 "검사" 섹션을 그린다. 노출 계산은 lint도 쓰므로 `render/visibility.py`의 본문을 `model/visibility.py`로 옮기고 렌더러 쪽은 다시 내보내기만 한다.

**Tech Stack:** Python 3.10+(외부 패키지 없음, PyYAML 동봉), unittest, 고정 JS·CSS 자산.

**Spec:** `docs/superpowers/specs/2026-11-27-screen-model-renderer-design.md`. 범위는 4.4의 PR 3 행, 5.7, 6.2, 7.3의 검사 부분(속성 패널 "검사", 레이어 `⚠n`, 왼쪽 검사 요약), 8.5의 DS·설정 키 문서, 10절의 DS 행이다. 이슈 #22 본문과 코멘트(PR 1·2에서 이어받을 것)가 완료 조건이다.

## Global Constraints

- 수준: DS-01~DS-07, DS-09는 `compat.NOTE`(`참고`), DS-08만 `compat.WARNING`(`경고`). DS는 `오류`를 내지 않는다.
- lint는 DS를 화면 폴더마다 **가장 큰 버전**(`max(sf.versions)`)의 모델에만 낸다. 그 버전에 모델이 없으면 그 폴더는 DS가 없다. 옛 버전에는 내지 않는다.
- 출력 경로는 그 화면 모델 파일 경로(`sf.versions[v]["model"]`, 다른 규칙과 같은 rel), 메시지는 `<대상 ID>: <내용>`. 화면 대상 규칙(DS-06·DS-08)의 대상 ID는 화면 ID(`A-001`), 상태 대상(DS-07)은 상태 ID다.
- 설정 키 `lint.custom_element_max_percent`: 정수 1~100(bool 제외), 기본 20. 키가 없거나 `lint`가 매핑이 아니면 기본값. 키가 있는데 틀리면 SS-00 `오류` 한 줄이고, DS-08은 기본값 20으로 계속 검사한다.
- DS-08 판정은 정수 비교 `count * 100 > max_percent * total`. 분모 `total`은 컨테이너를 뺀 요소 수(`legacy` 포함), 분자는 `type == "custom"` 요소 수(`legacy`는 세지 않는다). `total == 0`이면 DS-08 항목을 만들지 않는다.
- 0.2 여부는 `ss_model.schema_checked(model)`로 정한다. `== "0.2"` 문자열 비교를 쓰지 않는다. 요소 순회는 `normal.walk_elements`(정규화 모델의 `elements` 순서)만 쓴다.
- 0.1만 있는 저장소의 **기본 lint 출력(`--notes` 없이)과 종료 코드는 바뀌지 않는다.** 기존 `tests/screen-spec/test_lint_*.py` 중 `notes=False` 기대값은 고치지 않는다. `notes=True` 기대값만 DS 참고 줄을 더해 고친다.
- 규칙 ID의 뜻은 한번 정하면 바꾸지 않는다. 규칙을 더할 때는 새 ID를 쓴다.
- 패널 데이터 최상위 키 `checks`는 이 PR이 채운다. 다른 키의 이름과 값 모양은 바꾸지 않는다.
- 렌더러 원본이 바뀌므로 `RENDERER_VERSION`을 `0.2.0`으로 올리고 `tests/screen-spec/renderer-versions.txt` 끝에 `0.2.0 <해시>` 한 줄을 더한다. `0.1.0` 줄은 고치지 않는다. 이 PR 안에서 렌더러 원본을 더 고치면 아직 머지되지 않은 `0.2.0` 줄의 해시만 갱신한다(해시는 `test_renderer_version` 실패 메시지에 나온다).
- 생성 원본(`templates/wiki-claude.md`, `templates/wiki/*.md`, `docs/wiki-conventions.md`, `templates/retired.yaml`, `scripts/screen_spec/wikigen.py`)은 고치지 않는다. 그래서 플러그인 버전은 올리지 않는다.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`. CI는 Python 3.10·3.13.
- 커밋은 Conventional Commits(`feat:`, `test:`, `docs:`), 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. 가장 큰 버전이 스키마 오류나 앵커·별칭으로 겹친 노드가 있는 0.2 모델이면, DS는 조용히 건너뛰어야 한다(SS-09만 남고 `LINT-ERR`나 DS 줄이 없다). Task 3이 테스트한다.
2. 가장 큰 버전에 `.md`만 있고 모델이 없으면, 그보다 작은 버전 모델에 DS가 나오면 안 된다. Task 3이 테스트한다.
3. 컨테이너만 있거나 요소가 하나도 없는 모델에서 DS-08이 0으로 나누지 않고 항목을 만들지 않는다. DS-07은 모든 상태에 나온다. Task 1이 테스트한다.
4. 조상 `visible_in` 안에서만 보이는 요소의 문구 매핑은 보이는 상태만 요구한다. 숨은 상태의 값이 없다고 DS-02가 나오면 안 된다. Task 1이 테스트한다.
5. 설정 값이 틀린 저장소에서 `render`는 실패하지 않고 `경고` 줄 하나를 낸 뒤 기본값 20으로 검사 데이터를 만든다. 종료 코드는 그 경고로 바뀌지 않는다. Task 4가 테스트한다.

---

### Task 1: 검사 계산 함수 `model/readiness.py`

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/model/visibility.py` (본문은 지금 `render/visibility.py`의 것을 그대로 옮긴다)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/visibility.py` (`from ..model.visibility import HIDDEN, SHOWN, UNSPECIFIED, compute  # noqa: F401`와 모듈 설명 한 줄만 남긴다)
- Create: `plugins/screen-spec/scripts/screen_spec/model/readiness.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.2.0"`)
- Modify: `tests/screen-spec/test_renderer_version.py` (`renderer_sources()`에 `scripts/screen_spec/model/visibility.py`, `scripts/screen_spec/model/readiness.py` 추가)
- Modify: `tests/screen-spec/renderer-versions.txt` (끝에 `0.2.0 <해시>`), 주석 줄의 원본 목록에 두 파일을 더한다
- Modify: `tests/screen-spec/test_render_data.py:53` (`"0.1.0"` → `"0.2.0"`)
- Test: `tests/screen-spec/test_readiness.py`

**Interfaces:**
- Produces:
  - `readiness.DEFAULT_MAX_PERCENT = 20`, `readiness.CONFIG_KEY = "custom_element_max_percent"`
  - `readiness.RULES: dict[str, tuple[str, str]]` — 규칙 ID → (수준, 제목). 제목: DS-01 `노출 상태`, DS-02 `문구`, DS-03 `최대 길이`, DS-04 `대체 텍스트`, DS-05 `동작`, DS-06 `이동 방식`, DS-07 `상태 내용`, DS-08 `예외 요소 비율`, DS-09 `애니메이션 길이`.
  - `class Check(NamedTuple): rule: str; level: str; kind: str  # "screen" | "element" | "state"; target: str; passed: bool; message: str | None  # 실패일 때만`
  - `readiness.evaluate(norm: Normalized, screen_id: str, max_percent: int) -> list[Check]` — 적용되는 (규칙, 대상)마다 통과·실패 항목 하나. 순서: 화면 대상(DS-06, DS-08) → 요소(`norm.elements` 순서, 요소마다 규칙 ID 순) → 상태(`norm.states` 순서).
  - `readiness.custom_ratio(norm) -> tuple[int, int]` — (custom 수, 컨테이너 뺀 요소 수).
  - `readiness.max_percent(config) -> tuple[int, str | None]` — (쓸 값, 틀렸을 때 SS-00 메시지).
  - `model.visibility.compute`, `SHOWN`, `HIDDEN`, `UNSPECIFIED` (기존 `render.visibility`와 같은 이름·동작)

적용 대상과 실패 메시지(정확한 문구):

| ID | 대상 | 실패 조건 | 메시지 |
|---|---|---|---|
| DS-01 | `type != "container"`인 요소 | 어느 상태에서든 `visibility.compute` 값이 `unspecified` | `노출 상태(visible_in)가 정해지지 않았다` |
| DS-02 | text(`text`), button·link·input(`label`) | 키가 없다 / 매핑이면 그 요소가 `hidden`이 아닌 상태 중 키가 없는 상태가 있다(상태 순서) | `문구(<키>)가 없다` / `문구(<키>)에 보이는 상태 <s1, s2>의 값이 없다` |
| DS-03 | text·button·link·input | `props`에 `max_length`가 없다 | `최대 길이(max_length)가 없다` |
| DS-04 | image | `props`에 `alt` 키가 없다(`""`는 통과) | `대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다` |
| DS-05 | button·link | 어느 상태의 `transitions[].by`도 이 ID가 아니다 | `이 요소를 조작하는 상태 전이(transitions[].by)가 없다` |
| DS-06 | 화면 | `transition` 키가 없는 `next` 항목(dict)이 있다(인덱스 0부터) | `next[0], next[1]에 이동 방식(transition)이 없다` |
| DS-07 | 상태 | 그 상태에서 `hidden`이 아닌 요소가 하나도 없다 | `이 상태에서 보이는 요소가 없다` |
| DS-08 | 화면, `total > 0`일 때만 | `count * 100 > max_percent * total` | `예외 요소(custom)가 <count>/<total>개로 기준 <max>%를 넘는다` |
| DS-09 | image 중 `props.animation`이 매핑인 것 | `kind`가 있고 `"none"`이 아닌데 `duration_ms`가 없다 | `애니메이션 길이(animation.duration_ms)가 없다` |

`props`·`animation`이 매핑이 아니면 빈 매핑으로 본다(0.1 모델은 `props`가 없다). 통과 항목의 `message`는 `None`이다.

`max_percent` 메시지: `lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 <repr>)`.

- [ ] **Step 1: 노출 계산을 `model/visibility.py`로 옮긴다**

본문을 옮기고 `render/visibility.py`는 다시 내보내기만 남긴다. `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'` → 모두 PASS(동작이 같다).

- [ ] **Step 2: 실패하는 테스트를 쓴다** (`tests/screen-spec/test_readiness.py`)

모델은 dict로 만들어 `normalize`에 넣는다. 도우미 `run(elements, states=None, next_=None, pct=20)`이 `evaluate(normalize(model), "A-001", pct)`를 돌려준다. 기본 상태는 `[{"id": "default", "kind": "default"}, {"id": "offline", "kind": "offline"}]`.

```python
def failed(checks): return sorted((c.rule, c.target, c.message) for c in checks if not c.passed)
def passed(checks): return sorted((c.rule, c.target) for c in checks if c.passed)

def test_complete_fixture_has_no_failure(self):
    # tests/screen-spec/fixtures/model-0.2/ 의 v0.1.0 모델
    self.assertEqual(failed(evaluate(normalize(load(M2_MODEL)), "A-001", 20)), [])

def test_example_v001_failures(self):
    # docs/examples 의 0.1 모델
    self.assertEqual(failed(...), sorted([
        ("DS-01", "logo", "노출 상태(visible_in)가 정해지지 않았다"),
        ("DS-04", "logo", '대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다'),
        ("DS-01", "status-message", ...), ("DS-02", "status-message", "문구(text)가 없다"),
        ("DS-03", "status-message", "최대 길이(max_length)가 없다"),
        ("DS-01", "retry-button", ...), ("DS-02", "retry-button", "문구(label)가 없다"),
        ("DS-03", "retry-button", ...),
        ("DS-05", "retry-button", "이 요소를 조작하는 상태 전이(transitions[].by)가 없다"),
        ("DS-06", "A-001", "next[0], next[1]에 이동 방식(transition)이 없다")]))
```

규칙마다 위반·통과 사례 하나씩(이름 `test_ds01_unspecified`, `test_ds01_visible_in_passes`, … `test_ds09_none_kind_passes`). 위 표의 메시지를 그대로 단언한다. 그 밖에:

- `test_container_not_target`: 컨테이너는 DS-01 항목이 없다.
- `test_ds01_inherited_scope_is_unspecified`: 자기 `visible_in`이 없고 부모 컨테이너에 `visible_in: [offline]`이 있는 text → DS-01 실패.
- `test_ds02_map_missing_state`: `visible_in: [default, offline]`, `text: {default: 가}` → `문구(text)에 보이는 상태 offline의 값이 없다`.
- `test_ds02_map_only_visible_states`(Review Focus 4): 부모 `visible_in: [offline]`, 자식 text `visible_in: [offline]`, `text: {offline: 가}` → DS-02 통과.
- `test_ds04_empty_alt_passes`: `alt: ""` → 통과.
- `test_ds06_no_next_passes`: `next: []` → DS-06 통과 항목 하나.
- `test_ds07_state_without_visible`: 모든 요소 `visible_in: [default]` → `("DS-07", "offline", "이 상태에서 보이는 요소가 없다")`, default는 통과.
- `test_ds08_boundary`: 컨테이너 아닌 요소 5개 중 custom 1개(20%) → 통과, 2개 → `예외 요소(custom)가 2/5개로 기준 20%를 넘는다`, 같은 2개에 `pct=50` → 통과. 실패 항목의 `level == compat.WARNING`.
- `test_ds08_legacy_not_counted`: 0.1 모델의 모르는 type 요소(legacy) 2개 + text 1개 → DS-08 통과, `custom_ratio == (0, 3)`.
- `test_no_elements`(Review Focus 3): `elements: []` → DS-08 항목 없음, 상태마다 DS-07 실패.
- `test_levels`: DS-08 말고 모든 항목의 `level == compat.NOTE`.
- `test_order`: 항목 순서가 화면 → 요소(모델 순서) → 상태다.
- `test_max_percent`: `None`·`{}`·`{"lint": 3}`·`{"lint": {}}` → `(20, None)`; `1`·`100` → `(v, None)`; `0`, `101`, `"20"`, `True`, `20.5` → `(20, "lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 <repr>)")`.

- [ ] **Step 3: 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_readiness.py'`
Expected: FAIL, `ModuleNotFoundError: No module named 'screen_spec.model.readiness'`

- [ ] **Step 4: `model/readiness.py`를 구현한다**

`evaluate`는 `visibility.compute(norm, list(norm.states))`를 한 번 부르고 위 표대로 항목을 만든다. 규칙마다 작은 함수를 두고 `evaluate`가 순서대로 부른다(규칙을 더할 때 함수 하나와 `RULES` 한 줄만 더한다). 모듈 설명에 "규칙은 더하기만 한다. 한번 정한 ID의 뜻은 바꾸지 않는다"를 적는다.

- [ ] **Step 5: 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_readiness.py'` → PASS.

- [ ] **Step 6: 렌더러 버전을 올린다**

`RENDERER_VERSION = "0.2.0"`, `renderer_sources()`에 두 파일을 더하고, `python3 -m unittest discover -s tests/screen-spec -p 'test_renderer_version.py'` 실패 메시지의 해시로 `renderer-versions.txt` 끝에 `0.2.0 <해시>`를 더한다. `test_render_data.py:53`의 기대값을 `"0.2.0"`으로 바꾼다. 전체 테스트 → PASS.

- [ ] **Step 7: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/model plugins/screen-spec/scripts/screen_spec/render tests/screen-spec
git commit -m "feat: 디자인 준비 검사 DS-01~DS-09 계산 함수"
```

---

### Task 2: 설정 키 검사 (SS-00)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/ss_layout.py` (`_config` 끝)
- Test: `tests/screen-spec/test_lint_ds.py` (새 파일. Task 3도 여기에 더한다)

**Interfaces:**
- Consumes: `readiness.max_percent(config)` (Task 1)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`lintcase.make_repo`에 예시 설정(`screen-spec.config.yaml`)의 `lint:` 블록에 `  custom_element_max_percent: <값>` 줄을 더한 edits를 넣는다(`lintcase.replace(CFG, "  base_ref: origin/develop\n", "  base_ref: origin/develop\n  custom_element_max_percent: <값>\n")`).

```python
def test_config_key_valid(self):
    for v in ("1", "20", "100"):
        code, got = lint_with_pct(v)
        self.assertEqual((code, only(got, "SS-00")), (0, Counter()))

def test_config_key_invalid(self):
    for v in ("0", "101", '"20"', "true", "20.5"):
        code, got = lint_with_pct(v)
        self.assertEqual((code, only(got, "SS-00")), (1, Counter({("SS-00", "오류", CFG): 1})))
    # 메시지 하나를 고정한다
    self.assertIn("lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 0)", text_for("0"))

def test_config_key_absent_is_default(self):
    self.assertEqual(lintcase.lint(root, sha), (0, BASE_OUT))
```

- [ ] **Step 2: 실패를 확인한다** — `python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ds.py'` → `test_config_key_invalid` FAIL(SS-00 없음).

- [ ] **Step 3: `_config`에 검사를 더한다** — `_, err = readiness.max_percent(ctx.config)`, `err`가 있으면 `_issue("SS-00", ERROR, CFG, err)`.

- [ ] **Step 4: 통과를 확인한다** — 같은 명령 PASS, 전체 테스트 PASS.

- [ ] **Step 5: 커밋** — `git commit -m "feat: 설정 키 lint.custom_element_max_percent 검사"`

---

### Task 3: lint 규칙 `lint/ds_ready.py`

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/lint/ds_ready.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/__init__.py` (`RULES.append(ds_ready.check)`)
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/ss_model.py` (공개 함수 `legacy_structure_ok(rel, model) -> bool` = `not any(_structure(rel, model))`)
- Modify: `tests/screen-spec/test_lint_example.py` (`test_example_lint_notes`, `test_example_lint_notes_weak`의 `notes=True` 기대값에 `DS_EXAMPLE` 더하기)
- Modify: `tests/screen-spec/lintcase.py` (`DS_EXAMPLE` 상수)
- Test: `tests/screen-spec/test_lint_ds.py`

**Interfaces:**
- Consumes: `readiness.evaluate`, `readiness.max_percent` (Task 1); `ss_model.load_model`, `schema_checked`, `structure_ok`, `legacy_structure_ok`; `screens.scan`; `core.guarded`
- Produces: `ds_ready.check(ctx)` — lint 규칙. `lintcase.DS_EXAMPLE: Counter` — 예시 v0.0.1 모델의 DS 참고 줄:
  `Counter({("DS-01","참고",V001): 3, ("DS-02","참고",V001): 2, ("DS-03","참고",V001): 2, ("DS-04","참고",V001): 1, ("DS-05","참고",V001): 1, ("DS-06","참고",V001): 1})`, `V001 = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"`

규칙 동작: 화면 폴더마다 `top = max(sf.versions)`, `rel = sf.versions[top].get("model")`. `rel`이 없으면 건너뛴다. 모델을 읽을 수 없거나, `schema_version`이 `READABLE_SCHEMA_VERSIONS`에 없거나, `schema_checked(model)`인데 `structure_ok`가 거짓이거나, 0.1인데 `legacy_structure_ok`가 거짓이면 건너뛴다. 아니면 `evaluate(normalize(model), sf.screen_id, max_percent(ctx.config)[0])`의 실패 항목마다 `Issue(c.rule, c.level, rel, f"{c.target}: {c.message}")`. 파일마다 `guarded`로 감싼다.

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`test_lint_ds.py`에 더한다)

```python
def test_example_default_output_unchanged(self):     # 완료 조건: 0.1만 있는 저장소
    self.assertEqual(lintcase.lint(root, sha, rules=None), (0, BASE_OUT))

def test_example_notes(self):
    self.assertEqual(lintcase.lint(root, sha, rules=None, notes=True), (0, BASE_OUT + DS_EXAMPLE))

def test_example_message(self):
    # _lint_in_process 출력에 이 줄이 있다
    "DS-06\t참고\t" + V001 + "\tA-001: next[0], next[1]에 이동 방식(transition)이 없다"

def test_only_largest_version(self):
    # with_v010(): v0.1.0이 가장 크고 결함이 없다 → DS 0건, v0.0.1에도 0건
    self.assertEqual(only(lint(with_v010(), notes=True), *DS_IDS), Counter())

def test_largest_version_failure(self):
    # M2에서 retry-button의 max_length 줄을 지운다 → ("DS-03","참고",M2): 1, 다른 DS 0건
def test_ds08_warning_without_notes(self):
    # M2의 elements 끝에 custom 요소 2개(props: html, reason)를 더한다 → 컨테이너 아닌 요소 5개 중 2개(40%)
    # notes=False에서도 only(got, "DS-08") == Counter({("DS-08","경고",M2): 1}). 기획 문서 표와 어긋난 SS-18 오류는 이 테스트가 보지 않는다
def test_ds08_threshold_config(self):
    # 같은 모델 + custom_element_max_percent: 50 → DS-08 없음
def test_invalid_config_uses_default(self):
    # 같은 모델 + 값 0 → SS-00 오류 1건 + DS-08 경고 1건(기본 20으로 검사)
def test_broken_model_skipped(self):                  # Review Focus 1
    # M2를 schema 오류(예: elements[0].type: 3)로 → SS-09만, DS 0건, LINT-ERR 0건
    # M2를 앵커·별칭 겹침(같은 요소 매핑을 &a / *a로 두 번)으로 → 같은 결과
def test_top_version_without_model(self):             # Review Focus 2
    # with_v010(edits)에서 M2를 None으로 지운다(DOC2만 남김) → DS 0건(v0.0.1에도 없음)
def test_unknown_schema_version_skipped(self):
    # M2의 schema_version을 "0.9"로 → DS 0건, LINT-ERR 0건
```

`DS_IDS = tuple(f"DS-0{n}" for n in range(1, 10))`. 사례 모델은 `M2` fixture 텍스트를 문자열 치환으로 만든다(치환 대상이 한 번만 있는지 단언한다).

- [ ] **Step 2: 실패를 확인한다** — `python3 -m unittest discover -s tests/screen-spec -p 'test_lint_ds.py'` → `test_example_notes` 등 FAIL.

- [ ] **Step 3: `ds_ready.py`, `legacy_structure_ok`를 구현하고 규칙을 등록한다.** 모듈 설명에 "가장 큰 버전만 보는 이유(옛 버전은 `raw/`라 고칠 수 없다)"와 "건너뛰는 모델"을 적는다.

- [ ] **Step 4: 예시 `notes=True` 기대값을 고친다** — `lintcase.DS_EXAMPLE`을 더하고 `test_lint_example.py`의 두 `notes=True` 단언을 `BASE_OUT + DS_EXAMPLE`(+ `note`)로 바꾼다. `notes=False` 단언은 그대로다.

- [ ] **Step 5: 통과를 확인한다** — 전체 테스트 PASS. `git diff --stat tests/screen-spec/test_lint_*.py`에 `test_lint_example.py`와 새 `test_lint_ds.py`만 있는지 본다.

- [ ] **Step 6: 커밋** — `git commit -m "feat: lint DS 규칙을 화면 폴더의 가장 큰 버전에 낸다"`

---

### Task 4: 뷰어 검사 데이터와 화면

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/source.py` (`ScreenInput.custom_max_percent: int = readiness.DEFAULT_MAX_PERCENT`, `collect`가 설정에서 채우고 틀린 값이면 경고)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/panels.py` (`Panel("checks", "left", "검사", _checks)`를 `states` 뒤에)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/data.py` (리터럴 `"checks": {}` 삭제. 패널 반복이 채운다)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_checks_body`, `_layers_body` 배지, `PANEL_BODIES["checks"]`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (속성 패널 "검사" 섹션, 검사 목록 클릭)
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`.ss-badge`, `.ss-check`, `.ss-check-row.is-pass`, `.is-fail`)
- Modify: `tests/screen-spec/renderer-versions.txt` (`0.2.0` 줄 해시만 갱신)
- Test: `tests/screen-spec/test_render_data.py`, `tests/screen-spec/test_render_html.py`, `tests/screen-spec/test_render_cmd.py`

**Interfaces:**
- Consumes: `readiness.evaluate`, `readiness.custom_ratio`, `readiness.max_percent`, `readiness.RULES` (Task 1)
- Produces: 패널 데이터 `checks` 값:
  ```
  {"items": [{"rule", "level", "kind", "target", "passed", "title", "message"}],   # evaluate 순서
   "summary": {"failed": int, "passed": int},
   "custom": {"count": int, "total": int, "max_percent": int}}
  ```
  `render.source` 경고 문장: `<SS-00 메시지>. 기본값 20으로 검사했다`, 경로 `screen-spec.config.yaml`.

마크업(Python):
- 왼쪽 검사 요약 `<div data-panel-body="checks">`: `<p class="ss-check-sum">경고 {failed} · 통과 {passed}</p>`, `<p class="ss-check-custom">예외 요소 {count}/{total} (기준 {max}%)</p>`, 실패 항목마다 `<button type="button" class="ss-check" data-kind="{kind}" data-target="{target}">⚠ {rule} {target}: {message}</button>`(목록 `<ul class="ss-check-list">`의 `<li>`). 실패가 없으면 `<li class="ss-check-none">경고 없음</li>`. 모든 값은 `esc`.
- 레이어 줄: 그 요소의 실패 수 n > 0이면 줄 끝에 `<span class="ss-badge">⚠{n}</span>`. 화면 줄은 `kind == "screen"` 실패 수.

JS:
- `.ss-check` 클릭: `data-kind`가 `element`면 `select(target)`, `state`면 `gotoState(target)`, `screen`이면 `select(null)`.
- `renderProps`: 요소 선택이면 `kind == "element"`이고 `target == selected`인 항목, 화면 선택이면 `kind == "screen"`인 항목을 "검사" 행으로 보인다. 통과 `✓ {rule} {title}`, 실패 `⚠ {rule} {message}`. 항목이 없으면 행을 넣지 않는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_render_data.py`:
- 기존 `self.assertEqual(self.d["checks"], {})`를 `self.assertEqual(self.d["checks"]["summary"]["failed"], 0)`(0.2 fixture)로 바꾼다.
- `test_checks_match_lint`: 예시 v0.0.1 입력의 `checks.items` 중 실패 항목 `(rule, f"{target}: {message}")` 집합이, 같은 저장소 `lint --notes`의 DS 줄 `(rule, message)` 집합과 같다(같은 함수라는 계약).
- `test_checks_passed_listed`: 0.2 fixture의 `retry-button` 항목 규칙 목록이 `["DS-01", "DS-02", "DS-03", "DS-05"]`, 모두 `passed`.
- `test_checks_custom`: `custom == {"count": 0, "total": 3, "max_percent": 20}`(0.2 fixture: logo, status-message, retry-button).
- `test_invalid_config_warning`(Review Focus 5): 설정 값 `0` → `col.warnings`에 `("screen-spec.config.yaml", "lint.custom_element_max_percent는 1~100 사이의 정수여야 한다(지금 0). 기본값 20으로 검사했다")`, 입력의 `custom_max_percent == 20`, `col.issues`에 SS-00 없음.

`test_render_html.py`:
- `test_layer_badge`: 예시 v0.0.1 출력에서 `data-el="retry-button"` 레이어 줄에 `<span class="ss-badge">⚠4</span>`, `data-el="logo"` 줄에 `⚠2`, 화면 줄에 `⚠1`. 0.2 fixture 출력에는 `ss-badge`가 없다.
- `test_checks_summary`: 예시 출력에 `경고 10 · 통과`와 `data-kind="element" data-target="retry-button"`이 있다. 0.2 fixture 출력에 `경고 없음`.
- `test_checks_panel_left`: `data-panel="checks"`가 `data-slot="left"` 안에, `data-panel="states"` 뒤에 있다.
- 이스케이프: 요소 ID는 패턴상 안전하지만, `message`에 상태 ID가 들어가므로 기존 이스케이프 테스트 방식대로 출력에 실행 가능한 `<script`가 하나(뷰어 자산)뿐인지 본다.

`test_render_cmd.py`:
- `test_invalid_config_render_ok`: 설정 값 `0`인 예시 트리 `render` → `경고\tscreen-spec.config.yaml\t…기본값 20으로 검사했다` 한 줄, 종료 코드 0, `생성` 2줄.

- [ ] **Step 2: 실패를 확인한다** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'` → 새 테스트 FAIL.

- [ ] **Step 3: 데이터(`source`, `panels`, `data`)를 구현한다.** `_checks(inp, vis)`는 `readiness.evaluate(inp.norm, inp.screen_id, inp.custom_max_percent)` 결과를 위 모양으로 바꾼다. `title`은 `RULES[rule][1]`.

- [ ] **Step 4: 마크업(`html_viewer`)과 JS·CSS를 구현한다.** JS는 마크업을 새로 만들지 않는다는 규칙대로, 속성 패널 행(이미 JS가 채우는 영역)만 더한다.

- [ ] **Step 5: 통과를 확인한다** — 렌더 테스트 PASS. `test_renderer_version`이 실패하면 메시지의 해시로 `0.2.0` 줄만 갱신한다. 전체 테스트 PASS.

- [ ] **Step 6: 브라우저로 확인한다** — 0.2 fixture를 얹은 트리와 예시 트리를 render해 헤드리스 브라우저로 연다. 확인 항목: 왼쪽 검사 요약 수, 실패 항목 클릭 시 요소 선택·레이어 스크롤, 상태 항목 클릭 시 상태 전환, 레이어 `⚠n`, 속성 패널 "검사" ✓/⚠, JS 오류 0. 결과를 PR 본문용으로 적어 둔다.

- [ ] **Step 7: 커밋** — `git commit -m "feat: 뷰어 검사 섹션, 레이어 배지, 검사 요약"`

---

### Task 5: 문서, 예시 확인, #7 완료 조건

**Files:**
- Modify: `plugins/screen-spec/docs/storage-rules.md` (§9 "실행"의 "SS 규칙은 `참고`를 내지 않는다" 뒤에 DS 문장, §9 "검사" 뒤에 DS 표 절)
- Modify: `plugins/screen-spec/docs/install.md` (설정 키 표에 `lint.custom_element_max_percent` 행, lint 절에 DS 설명 한 문단)
- Modify: `plugins/screen-spec/docs/screen-model.md` (패널 데이터 절의 `checks` 설명을 실제 모양으로, 패널 목록에 `checks`, "요소 종류 더하기" 6단계의 "PR 3 이후" 문구를 `model/readiness.py`에 규칙 함수와 `RULES` 줄을 더하는 방법으로, 새 절 "디자인 준비 검사")
- Modify: `plugins/screen-spec/docs/wiki-rules.md` ("lint" 표에 `| 디자인 준비 | DS-01~DS-09 |`, 처리 원칙에 DS 줄)
- Test: `tests/screen-spec/test_docs_model.py` (필요하면 문서 단언 추가)

문서 내용(설계 6.2를 옮긴다):
- storage-rules §9 DS 표: 설계 6.2 표의 ID·수준·대상·내용 그대로, 그리고 "가장 큰 버전에만", "출력 경로·메시지 형식", "기본 수준이 참고인 이유", "DS-08 기준 키".
- wiki-rules 처리 원칙: `DS: raw/를 고치지 않는다(고칠 수 없다). 보고서 "데이터 공백"에 화면별로 모아 적고, 다음 버전을 기획할 때 채운다. DS-08 경고는 예외 요소를 아는 종류로 바꿀 수 있는지 검토하자고 사용자에게 알린다.`
- install.md 표 행: `| lint.custom_element_max_percent | 아니오 | 20 | 화면 하나에서 예외 요소(custom) 수 / 컨테이너를 뺀 요소 수가 이 비율(%)을 넘으면 DS-08 경고. 정수 1~100. 틀리면 SS-00 | 설계 5.7 |`

- [ ] **Step 1: 문서를 고친다.**

- [ ] **Step 2: 예시를 확인한다**

```bash
python3 -m unittest discover -s tests/screen-spec
tmp=$(mktemp -d) && cp -R plugins/screen-spec/docs/examples/. "$tmp" && git -C "$tmp" init -q && git -C "$tmp" add -A && git -C "$tmp" -c user.name=t -c user.email=t@e commit -qm x
plugins/screen-spec/bin/screen-spec lint --root "$tmp" --base HEAD; echo "exit $?"
plugins/screen-spec/bin/screen-spec render --root "$tmp"; echo "exit $?"
```
Expected: 테스트 모두 OK. lint는 `SS-20 경고` 2줄만, exit 0. render는 `생성` 2줄, exit 0.

- [ ] **Step 3: #7 완료 조건을 대조한다** — `gh issue view 7`의 완료 조건을 하나씩 확인해 PR 본문용 목록으로 적는다(#22 완료 조건 포함: DS fixture·수준·설정 키, 옛 버전 DS 없음, 기본 출력 불변, 예시 lint·render, `renderer-versions.txt`).

- [ ] **Step 4: 커밋** — `git commit -m "docs: 디자인 준비 검사 DS 규칙과 설정 키 문서"`
