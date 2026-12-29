# #7 PR 1 (#20): 화면 모델 스키마 0.2와 lint 확장 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 모델 형식 0.2를 JSON Schema와 검증기로 정의하고, 0.1을 메모리에서 0.2로 바꿔 읽으며, lint(SS-09·10·11·14·15·18, 새 SS-22)가 0.2와 중첩 요소를 다루게 한다. 0.1 데이터의 lint 결과는 바뀌지 않는다.

**Architecture:** 새 패키지 `scripts/screen_spec/model/`이 형식을 소유한다. `schema.py`(버전 상수, 스키마 읽기), `validate.py`(부분 JSON Schema 검증기), `migrate.py`(0.1→0.2), `normal.py`(정규화 모델과 흐름 투영)다. lint 규칙 모듈은 이 패키지만 거쳐 모델을 읽는다. **두 모델이 모두 0.1이면 기존 코드 경로를 그대로 탄다.** 0.2가 하나라도 끼면 정규화 모델로 비교한다. 그래서 0.1 결과 불변이 코드 구조로 보장된다.

**Tech Stack:** Python 3.10+ 표준 라이브러리(`json`), 동봉 PyYAML(`screen_spec.yamlio`), unittest.

**Spec:** `docs/superpowers/specs/2026-11-27-screen-model-renderer-design.md`. 이 PR의 범위는 4.3, 4.4의 PR 1 행, 5절 전체, 6.1(SS-09·SS-10·SS-22), 9절(아래 "설계와 다른 점" 참고), 10절의 해당 행이다. 규칙 본문은 `plugins/screen-spec/docs/storage-rules.md` §5~§9에 있다.

## Global Constraints

- Python 3.10+, 외부 패키지 없음. YAML은 `screen_spec.yamlio`만 거친다. 플러그인 폴더에 `__pycache__`를 만들지 않는다.
- lint 출력 계약은 그대로다(`<ID>\t<수준>\t<경로>\t<메시지>`, 정렬, 종료 코드). 새 규칙 ID는 `SS-22` 하나다. 이 PR은 DS 규칙, `render`, SS-23을 만들지 않는다.
- **0.1끼리의 결과 불변**: 기존 `tests/screen-spec/test_lint_*.py`는 기대값을 한 줄도 고치지 않고 통과해야 한다.
- 스키마 정본 경로는 `plugins/screen-spec/schema/screen-model-0.2.schema.json`이다. `$schema`는 `https://json-schema.org/draft/2020-12/schema`이다. 이 문자열은 식별자일 뿐 네트워크로 읽지 않는다.
- 지원 키워드: `type`, `required`, `properties`, `additionalProperties`, `enum`, `const`, `pattern`, `items`, `minItems`, `minLength`, `maxLength`, `minimum`, `maximum`, `minProperties`, `$ref`(`#/$defs/…`만), `oneOf`, `allOf`, `if`, `then`, 불리언 스키마(`true`/`false`). 주석 키워드 `$schema`, `$id`, `$defs`, `$comment`, `title`, `description`은 검사하지 않는다. 그 밖의 키워드가 있으면 `UnsupportedKeyword` 예외를 낸다.
- 스키마는 요소·상태 ID의 정규식과 `kind` 값을 검사하지 않는다(`type: string`만). 그 검사는 SS-10이 맡는다. 한 위반이 SS-09·SS-10으로 두 번 나오지 않게 하기 위해서다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. PR 본문에는 `Closes #20`, `Refs #7`을 적는다. 릴리스와 `plugin.json` 버전 변경은 하지 않는다.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`.

## 설계와 다른 점 (이 PR에서 설계 문서 9절을 고친다)

설계 9절은 `docs/examples`에 v0.1.0을 더한다고 했다. 그런데 `docs/examples`는 lint 테스트 16개 파일의 기준 트리다(`lintcase.make_repo`, `BASE_OUT`). 버전을 하나 더하면 모든 사례의 기준 출력과 `bump()`의 부모 버전이 바뀐다. 그래서 다음처럼 바꾼다.
- `docs/examples`는 v0.0.1(0.1) 그대로 둔다. 0.1 읽기 회귀의 기준으로 남긴다.
- 0.2 예시 한 쌍(v0.1.0 문서와 모델)은 `tests/screen-spec/fixtures/model-0.2/`에 둔다. 테스트는 예시 트리 위에 이 쌍을 얹어 검사한다.
- 같은 모델 전문을 `docs/screen-model.md`에 예시로 싣는다.
- PR 2는 이 쌍을 얹은 트리로 렌더링을 검증한다.
Task 5에서 설계 9절과 #21 본문에 이 내용을 반영한다.

## Review Focus

1. **YAML 불리언을 정수로 받음** — 파이썬에서 `True`는 `int`다. `max_length: {chars: true}`는 "정수여야 한다" 오류여야 한다. Task 1이 `type: integer`와 `minimum`에서 `bool`을 제외하는 테스트로 고정한다.
2. **따옴표 없는 숫자 문구** — `label: 404`, `text: {offline: 1.0}`은 문자열이 아니다. 문자열이어야 한다는 오류가 경로와 함께 나와야 한다. Task 1에서 고정한다.
3. **아주 깊은 중첩** — `children`를 수백 단계 쌓으면 재귀가 터져 `LINT-ERR`가 된다. 검증기는 깊이 64를 넘으면 그 지점에서 `너무 깊게 중첩됐다(64단계 초과)`를 하나 내고 내려가지 않는다. 정규화도 같은 한도에서 멈춘다. Task 1·2에서 고정한다.
4. **0.1 부모 + 0.2 자식, 부모에 모르는 `type`** — 부모 `type: lottie` → `legacy`, 자식 `type: image`. 자식 개정 이력에 `~logo`가 없으면 SS-15 오류, 있으면 통과해야 한다. Task 4에서 고정한다.
5. **중첩 단계가 다른 같은 ID** — 컨테이너 자식 ID가 최상위 요소나 상태 ID와 같으면 SS-10 "ID x가 요소·상태 합쳐 2번 쓰였다"가 나와야 한다. Task 3에서 고정한다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `plugins/screen-spec/schema/screen-model-0.2.schema.json` (새) | 0.2 형식 정본 |
| `plugins/screen-spec/scripts/screen_spec/model/__init__.py` (새) | 패키지. 공개 이름 재수출 |
| `…/model/schema.py` (새) | `SCHEMA_VERSION`, `READABLE_SCHEMA_VERSIONS`, `ELEMENT_TYPES`, `load_schema()` |
| `…/model/validate.py` (새) | 부분 검증기 `validate()`, `UnsupportedKeyword` |
| `…/model/migrate.py` (새) | `to_latest()` |
| `…/model/normal.py` (새) | `Normalized`, `normalize()`, `flow()`, `all_element_ids()` |
| `…/compat.py` (수정) | 버전 상수를 `model.schema`에서 가져온다 |
| `…/lint/ss_model.py` (수정) | SS-09 0.2 분기, SS-10 중첩 |
| `…/lint/ss_refs.py` (새) | SS-22 |
| `…/lint/__init__.py` (수정) | `ss_refs.check` 등록 |
| `…/lint/ss_doc.py` (수정) | SS-11 흐름 투영, SS-18 전체 요소 |
| `…/lint/ss_history.py` (수정) | SS-14·SS-15 이중 경로 |
| `tests/screen-spec/fixtures/model-0.2/` (새) | v0.1.0 문서·모델, 검증기 오류 사례 |
| `tests/screen-spec/test_model_validate.py`, `test_model_normal.py`, `test_lint_model02.py` (새) | 아래 Task 참고 |
| `plugins/screen-spec/docs/screen-model.md` (새), `storage-rules.md` (수정), `README.md` (수정) | 문서 |

경로 약어: `D` = `raw/sample/A-001_스플래시/`, `M1` = `D` + `A-001-스플래시-기획-v0.0.1.screen.yaml`, `M2` = `D` + `A-001-스플래시-기획-v0.1.0.screen.yaml`, `DOC2` = `D` + `A-001-스플래시-기획-v0.1.0.md`, `FX` = `tests/screen-spec/fixtures/model-0.2/`.

---

### Task 1: 스키마 문서와 부분 검증기

**Files:**
- Create: `plugins/screen-spec/schema/screen-model-0.2.schema.json`
- Create: `plugins/screen-spec/scripts/screen_spec/model/__init__.py`, `model/schema.py`, `model/validate.py`
- Create: `FX/A-001-스플래시-기획-v0.1.0.screen.yaml`
- Test: `tests/screen-spec/test_model_validate.py`, `FX/invalid/*.yaml`

**Interfaces:**
- Produces:
  - `model.schema.SCHEMA_VERSION = "0.2"`, `READABLE_SCHEMA_VERSIONS = ("0.1", "0.2")`
  - `model.schema.ELEMENT_TYPES = ("container", "text", "button", "link", "input", "image", "list", "loading", "icon", "custom")`
  - `model.schema.load_schema(version: str = "0.2") -> dict`: 플러그인 루트의 `schema/screen-model-<version>.schema.json`을 읽는다. 프로세스 안에서 캐시한다.
  - `model.validate.validate(instance, schema: dict) -> list[tuple[str, str]]`: `(경로, 이유)` 목록. 문서 순서대로 낸다. 빈 목록이면 유효하다.
  - `model.validate.UnsupportedKeyword(Exception)`
  - 경로 문자열: 최상위는 `(최상위)`, 키는 `.`로 잇고 목록 인덱스는 `[n]`(0부터)이다. 예: `elements[1].children[0].props.max_length.chars`.

스키마 내용(설계 5.2~5.4, 5.7을 그대로 옮긴다):
- 최상위 `required`: `schema_version`, `screen`, `version`, `entry`, `next`, `elements`, `states`. `additionalProperties: false`. `schema_version`은 `const: "0.2"`.
- `screen`: `id`·`name`·`title`·`app` 필수 문자열, 추가 키 금지.
- `entry[]`: `when`(문자열), `from`(문자열 목록). `next[]`: `when`, `to`(문자열 목록), 선택 `transition`(`push`·`replace`·`modal`·`reset`).
- `$defs/element`: 공통 `id`(문자열), `type`(`ELEMENT_TYPES` enum), 선택 `name`, `description`, `visible_in`(문자열 목록, `minItems: 1`), `a11y`(`role`, `label`, `live`: `polite`·`assertive`), `props`. 컨테이너 전용 `layout`(`direction`: `vertical`·`horizontal`·`stack`, `align`: `start`·`center`·`end`), `scroll`(불리언), `children`(`$defs/element` 목록, `minItems: 1`). 리스트 전용 `item`(`$defs/element` 하나). `additionalProperties: false`.
- 종류별 제약은 `allOf` 안의 `if: {properties: {type: {const: <종류>}}}` / `then`이다.
  - `then`에 그 종류의 `props` 스키마(`$defs/props-<종류>`, `additionalProperties: false`)를 둔다.
  - 그 종류에 없는 전용 필드는 `false`로 둔다(예: `text`면 `children: false`, `layout: false`, `scroll: false`, `item: false`).
  - `container`는 `children`이 필수다. `list`는 `item`이 필수다. `custom`은 `props`가 필수이고, `props`의 `html`·`reason`이 필수다.
- 문구 값 `$defs/copy`: `oneOf: [{type: string}, {type: object, additionalProperties: {type: string}}]`. 이 정의 하나를 위해 `additionalProperties`에 스키마를 넣는 것도 지원한다.
- `$defs/max-length`: `chars`·`lines`는 `type: integer, minimum: 1`이다. `minProperties: 1`(이유 문구: `필드가 1개 이상 있어야 한다`), `additionalProperties: false`.
- `states[]`: `id`, `kind`(문자열), 선택 `description`, `transitions`(항목: `when` 필수 문자열, `to` 필수 문자열, 선택 `by` 문자열).

모델 `FX/…v0.1.0.screen.yaml` 내용:
- 설계 5.1의 예시를 기준으로 예시 v0.0.1의 모든 정보를 담는다.
- `screen`·`entry`는 v0.0.1과 같다. `next`는 두 항목 모두 v0.0.1과 같고 `transition: replace`만 더한다.
- `elements`: `brand-area`(container, `logo`), `feedback-area`(container, `visible_in: [check-failed, offline]`, 자식 `status-message`, `retry-button`). 속성은 설계 5.1과 같다. `logo.visible_in`은 상태 네 개 모두다.
- `states`: v0.0.1의 네 상태와 `kind`·`description`이 같다. `transitions`는 v0.0.1 문서 상태 표의 "자동 전이"·"사용자 행동" 칸을 옮긴다.
  - `default` → `next` / `loading` / `check-failed` / `offline`
  - `loading` → `next` / `check-failed` / `offline`
  - `check-failed`·`offline` → `by: retry-button`, `to: loading`

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_model_validate.py`
  - `test_fixture_valid`: 위 `FX` 모델에 대해 `validate(...) == []`.
  - `test_invalid_cases`: `FX/invalid/` 파일마다 첫 줄 주석 `# expect: <경로>: <이유>`(여러 줄 가능)를 읽어 `validate` 결과와 정확히 비교한다. 사례 파일과 기대값은 다음과 같다.

| 파일 | 기대 |
|---|---|
| `missing-required.yaml`(`states` 없음) | `(최상위): 필수 필드 states가 없다` |
| `unknown-field.yaml`(최상위 `foo: 1`) | `(최상위): 모르는 필드 foo` |
| `bool-as-int.yaml` | `elements[0].props.max_length.chars: 정수여야 한다` |
| `number-label.yaml`(`label: 404`) | `elements[0].props.label: 문자열 또는 문자열 매핑이어야 한다` |
| `bad-enum.yaml`(`transition: jump`) | `next[0].transition: 'jump'은 허용 값이 아니다(push, replace, modal, reset)` |
| `children-on-text.yaml` | `elements[0].children: text 종류에는 쓸 수 없다` |
| `container-no-children.yaml` | `elements[0]: 필수 필드 children이 없다` |
| `custom-no-reason.yaml` | `elements[0].props: 필수 필드 reason이 없다` |
| `props-wrong-key.yaml`(image에 `label`) | `elements[0].props: 모르는 필드 label` |
| `zero-chars.yaml` | `elements[0].props.max_length.chars: 1 이상이어야 한다` |
| `legacy-type.yaml`(`type: legacy`) | `elements[0].type: 'legacy'는 허용 값이 아니다(container, text, button, link, input, image, list, loading, icon, custom)` |

  - `test_depth_limit`: 컨테이너를 70단계 중첩한 dict를 코드로 만들어 검증한다. 오류가 정확히 하나이고, 이유가 `너무 깊게 중첩됐다(64단계 초과)`다.
  - `test_unsupported_keyword`: `validate(1, {"type": "integer", "multipleOf": 2})`가 `UnsupportedKeyword`를 낸다.
  - `test_schema_uses_only_supported`: 동봉 스키마를 `validate(None, schema)` 식으로 한 번 훑어 예외가 없다(검증기가 스키마 전체를 미리 훑는 함수 `check_schema(schema)`를 둔다).
- [ ] **Step 2: 실행해 실패를 확인한다** — `python3 -m unittest tests/screen-spec/test_model_validate.py -v` → ImportError.
- [ ] **Step 3: 구현한다.**
  - 불리언 스키마 `false`의 이유는 `<부모 type> 종류에는 쓸 수 없다`이다. `if`/`then`이 `type` const로 고른 분기 안에서만 나오므로, 검증기는 `then`을 적용할 때 그 `const` 값을 문맥으로 넘긴다. 문맥이 없으면 `이 위치에 쓸 수 없다`.
  - `oneOf`가 모두 실패하면 이유 하나를 낸다. 하위 스키마들이 전부 `type`만 다르면 `<타입1> 또는 <타입2>여야 한다`이고, 문구 정의는 `title: 문자열 또는 문자열 매핑`을 그대로 쓴다. 둘 이상이 맞으면 `여러 형식에 동시에 맞는다`.
  - `type` 이름: string 문자열, integer 정수, number 숫자, boolean 불리언, array 목록, object 매핑. `integer`와 `number`는 `bool`을 제외한다.
  - `additionalProperties: false`는 키를 정렬해 하나씩 `모르는 필드 <키>`로 낸다.
- [ ] **Step 4: 테스트 통과를 확인한다** — 같은 명령, 전부 PASS.
- [ ] **Step 5: 커밋한다** — `feat: 화면 모델 0.2 스키마와 부분 검증기 (#20)`

### Task 2: 0.1→0.2 변환, 정규화 모델, compat 연결

**Files:**
- Create: `…/model/migrate.py`, `…/model/normal.py`
- Modify: `…/compat.py:19-24`(버전 상수)
- Test: `tests/screen-spec/test_model_normal.py`

**Interfaces:**
- Consumes: `model.schema.SCHEMA_VERSION`, `ELEMENT_TYPES`
- Produces:
  - `model.migrate.to_latest(model: dict) -> dict`: 새 dict를 돌려준다. 입력은 바꾸지 않는다. `"0.1"`이면 `schema_version`을 `"0.2"`로 바꾸고, `elements[].type`이 `ELEMENT_TYPES`에 없으면 `type: "legacy"`, `legacy_type: <원래 값>`으로 바꾼다. `"0.2"`면 깊은 복사만 한다. 그 밖의 버전이면 `ValueError`.
  - `model.normal.Normalized`(dataclass, frozen 아님): `elements: dict[str, dict]`, `siblings: dict[str | None, list[str]]`, `states: dict[str, dict]`, `entry: list`, `next: list`
  - `model.normal.normalize(model: dict) -> Normalized`: `to_latest` 뒤에 펼친다. 요소 고유 필드에서 `children`·`item`을 빼고 `parent`(최상위는 `None`)를 넣는다. `siblings`는 부모 ID → 자식 ID 목록이고, `list.item`은 그 리스트의 유일한 자식으로 본다. dict가 아닌 항목, `id`가 문자열이 아닌 항목은 건너뛴다. 같은 ID는 처음 것만 쓴다(기존 `_index`의 `setdefault`와 같다). 깊이 64를 넘는 아래는 펼치지 않는다.
  - `model.normal.flow(items: list, key: str) -> list`: `key`는 `"from"` 또는 `"to"`. 항목마다 `when`과 `key`만 남긴 dict 목록. dict가 아닌 항목은 그대로 둔다(비교가 다르다고 판정하게).
  - `model.normal.all_element_ids(model: dict) -> list[str]`: 깊이 우선, 모델 순서의 모든 요소 ID(`item` 포함). 0.1이면 최상위 `elements`의 ID 목록과 같다.
  - `compat.SCHEMA_VERSION`, `compat.READABLE_SCHEMA_VERSIONS`는 `from .model.schema import …`로 같은 이름을 둔다. `compat.check_schema_value`는 지금처럼 모듈 전역 이름을 읽는다(`test_init_compat`의 `mock.patch.object(compat, …)`가 계속 동작해야 한다).

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_model_normal.py`
  - `test_migrate_known_types`: 예시 `M1`을 읽어 `to_latest` → `schema_version == "0.2"`, 요소 `type`이 그대로다.
  - `test_migrate_unknown_type`: `type: lottie` → `{"type": "legacy", "legacy_type": "lottie"}`. 원본 dict는 바뀌지 않는다.
  - `test_normalize_fixture`: `FX` 모델 → `siblings == {None: ["brand-area", "feedback-area"], "brand-area": ["logo"], "feedback-area": ["status-message", "retry-button"]}`, `elements["logo"]["parent"] == "brand-area"`, `"children" not in elements["brand-area"]`.
  - `test_list_item`: `list` 요소(`id: rows`, `item: {id: row, type: text}`) → `siblings["rows"] == ["row"]`, `all_element_ids == ["rows", "row"]`.
  - `test_flow_projection`: `flow([{"when": "a", "to": ["H-001"], "transition": "replace"}], "to") == [{"when": "a", "to": ["H-001"]}]`.
  - `test_depth_limit`: 70단계 중첩 → 예외 없이 끝나고 `len(elements) == 65`(깊이 0~64).
  - `test_version_cli`: `screen-spec version` 출력에 `schema_version\t0.2`, `readable_schema_versions\t0.1,0.2`.
- [ ] **Step 2: 실패를 확인한다** — `python3 -m unittest tests/screen-spec/test_model_normal.py -v`.
- [ ] **Step 3: 구현한다.** compat.py 주석("정본은 #7이 정하는 스키마 모듈로 옮기고…")을 "정본은 `model/schema.py`다"로 바꾼다.
- [ ] **Step 4: 통과를 확인한다** — 새 테스트와 전체 스위트(`python3 -m unittest discover -s tests/screen-spec`)가 모두 PASS다. `test_init_compat`의 schema 사례가 바뀌지 않았는지 본다.
- [ ] **Step 5: 커밋한다** — `feat: 화면 모델 0.1→0.2 변환과 정규화 (#20)`

### Task 3: SS-09·SS-10의 0.2 처리와 SS-22

**Files:**
- Modify: `…/lint/ss_model.py`(`_model`, `_fields`, `_ids`)
- Create: `…/lint/ss_refs.py`
- Modify: `…/lint/__init__.py`(`RULES.append(ss_refs.check)`를 `ss_model.check` 다음에 둔다)
- Test: `tests/screen-spec/test_lint_model02.py`

**Interfaces:**
- Consumes: `validate`, `load_schema`, `normalize`, `all_element_ids`, `ss_model.load_model(ctx, rel)`
- Produces: `ss_refs.check(ctx) -> Iterable[Issue]`, `lintcase` 도우미 `with_v010(edits=None) -> dict`(예시 위에 `FX`의 v0.1.0 두 파일을 `D`로 얹는 edits. 아래 Step 1)

동작:
- `ss_model._model`에서 `schema_version == "0.2"`이면 `_fields`의 구조 검사(필수 필드, 목록 여부, 항목 필수 필드) 대신 `validate(model, load_schema())` 결과를 SS-09 오류로 하나씩 낸다. 메시지는 `<경로>: <이유>`다. 경로·파일명 일치 검사(`screen.id`·`name`·`app`, `version`)와 `schema_version` 값 검사는 두 버전 모두 지금 코드 그대로 돈다. `_fields`를 `_identity`(공통)와 `_structure`(0.1 전용)로 나눈다. 0.1의 메시지와 순서는 바뀌면 안 된다.
- `_ids`는 요소 ID를 `all_element_ids`가 도는 순서와 같은 깊이 우선으로 모은다. 0.1에서는 지금과 같은 순서다.
- `ss_refs.check`: 0.2 모델이고 그 파일에 SS-09 오류가 없을 때만 검사한다(같은 `validate` 결과를 `ctx.memo("ss.schema", rel, …)`로 나눠 쓴다). 메시지(설계 5.3·5.5, 앞의 `<ID>:`는 그 요소나 상태의 ID):
  - `<요소>: visible_in의 <x>는 이 모델의 상태 ID가 아니다` (`disabled_in`, `props.empty_state`도 같은 꼴로 필드 이름만 바꾼다)
  - `<요소>: visible_in이 부모 <p>의 visible_in 밖이다: <x, y>` (부모에 `visible_in`이 있을 때만)
  - `<요소>: props.<text|label|placeholder>의 키 <x>는 이 요소가 보이는 상태가 아니다` (`visible_in`이 없으면 상태 ID 전체가 허용된다)
  - `<상태>: transitions[<n>].by <x>는 이 모델의 요소 ID가 아니다`
  - `<상태>: transitions[<n>].to <x>는 상태 ID, next, back, external, next[].to의 화면 ID 중 하나가 아니다`

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_lint_model02.py`. `lintcase`에 `with_v010`을 더한다(`FX`의 두 파일을 읽어 `{DOC2: 텍스트, M2: 텍스트}`에 인자 edits를 합친다). 기준 `BASE2 = BASE_OUT + Counter({("SS-20", "경고", M2): 2})`.
  - `test_fixture_clean`: `with_v010()` → SS 줄이 `BASE2`와 같다. 종료 코드 0.
  - `test_schema_error`: `M2`의 `transition: replace`를 `transition: jump`로 → `BASE2 + {("SS-09", 오류, M2)}`.
  - `test_nested_duplicate_id`: 자식 `logo`의 ID를 `default`로(상태 ID와 같음) → SS-10 오류 하나. 이때 SS-18도 나오므로 `only(got, "SS-10")`으로 비교한다.
  - `test_refs`: 다음 각 변경 → `BASE2 + {("SS-22", 오류, M2)}` 하나:
    - `visible_in`에 없는 상태
    - 자식 `visible_in`이 부모 밖
    - 문구 매핑 키가 보이지 않는 상태
    - `by`가 상태 ID
    - `to: H-999`(`next`에 없음)
  - `test_refs_skipped_on_schema_error`: 스키마 오류와 참조 오류를 같이 넣으면 SS-22는 나오지 않는다.
  - `test_v01_unchanged`: `with_v010()` 없이 기존 예시 → `BASE_OUT` 그대로(회귀 확인).
- [ ] **Step 2: 실패를 확인한다** — `python3 -m unittest tests/screen-spec/test_lint_model02.py -v`.
- [ ] **Step 3: 구현한다.** storage-rules §9 검사 표에 SS-22 행을 더하고, SS-09·SS-10 행에 0.2 설명(스키마 검증, 중첩 포함)을 더한다.
- [ ] **Step 4: 통과를 확인한다** — 새 테스트와 전체 스위트가 PASS다. 기존 `test_lint_model.py` 기대값은 고치지 않는다.
- [ ] **Step 5: 커밋한다** — `feat: lint SS-09·SS-10 화면 모델 0.2 처리와 SS-22 (#20)`

### Task 4: SS-11·SS-14·SS-15·SS-18 이중 경로

**Files:**
- Modify: `…/lint/ss_doc.py:86-89`(SS-11), `ss_doc.py:182-196`(SS-18)
- Modify: `…/lint/ss_history.py:211-270`(`_bump`, `_changes`)
- Test: `tests/screen-spec/test_lint_model02.py`(이어서)

**Interfaces:**
- Consumes: `to_latest`, `normalize`, `flow`, `all_element_ids`
- Produces: `ss_history.legacy_pair(model, pmodel) -> bool`(둘 다 `schema_version == "0.1"`이면 True)

동작(설계 5.3 `next[]` 버전 올림, 5.6, 5.9):
- `legacy_pair`가 True면 `_bump`와 `_changes`는 지금 코드 그대로다.
- 아니면 두 모델을 `normalize`한다. 그 뒤:
  - `_bump` 패치 판정: `entry`, `next`(전체), `elements`, `siblings`, `states`가 모두 같아야 한다.
  - `_bump` 마이너 판정: `flow(entry, "from")`, `flow(next, "to")`가 같아야 한다. 메시지는 지금과 같다(`마이너 올림인데 next가 부모 …와 다르다`).
  - `_changes`: `cur`/`old`를 정규화 `elements`·`states`로 만든다. `siblings`는 보지 않는다. `FLOW` 변경은 `entry`·`next` 전체 비교다.
- SS-11: 모델이 0.2면 프론트매터 `entry`를 `flow(model.entry, "from")`, `next`를 `flow(model.next, "to")`와 비교한다. 0.1이면 지금처럼 원본과 비교한다.
- SS-18: 모델이 0.2면 `want = all_element_ids(model)`, 0.1이면 지금 코드다.

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_lint_model02.py`에 v0.1.0 위에 v0.2.0·v0.1.1을 얹는 사례를 더한다. 새 버전 파일은 `FX` 쌍을 복사해 고친다(`lintcase.bump(..., base=with_v010())` 방식을 따른다).
  - `test_transition_only_minor`: v0.2.0에서 `transition: replace` → `push`. 개정 이력 `~next` → SS-13·14·15 위반 없음.
  - `test_transition_only_patch_rejected`: 같은 변경을 v0.1.1로 하면 → SS-14 오류(`패치 올림인데 next가 …`).
  - `test_transition_missing_tilde_next`: 마이너, 개정 이력에 `~next`를 빼면 → SS-15 오류(`변경된 ID가 빠졌다: next`).
  - `test_move_child_is_parent_change`: `retry-button`을 `feedback-area`에서 최상위로 옮김(마이너), `~retry-button`만 적음 → 위반 없음. `~feedback-area`를 요구하지 않는다.
  - `test_insert_sibling_no_cascade`: `feedback-area` 맨 앞에 새 자식 `hint`를 넣고 `+hint`만 적음 → SS-15 위반 없음(뒤 형제가 `~`로 잡히지 않는다).
  - `test_mixed_legacy_parent`(Review Focus 4): 0.1 v0.0.1의 `logo` `type`을 `lottie`로 바꾼 예시 위에 v0.1.0을 얹는다. 개정 이력에 `~logo`가 있으면 SS-15 통과, 빼면 SS-15 오류.
  - `test_frontmatter_without_transition`: `DOC2` 프론트매터에 `transition`이 없어도 SS-11 통과(fixture 그대로), 프론트매터 `next`에 `transition: replace`를 넣으면 SS-11 오류.
  - `test_ss18_nested`: `DOC2` 구성 요소 표에서 `brand-area` 행을 빼면 SS-18 오류(`모델 요소 brand-area이 표에 없다`).
- [ ] **Step 2: 실패를 확인한다.**
- [ ] **Step 3: 구현한다.** storage-rules §5 올림 기준 표의 마이너 행 예에 "다음 화면 이동 방식(`transition`) 변경"을 더하고, 표 아래에 "올림 단위는 `entry`·`next`의 `when`·`from`·`to`로 정한다" 한 줄을 더한다. §8 "화면 구성 요소" 규칙에 "중첩 요소(`children`, `list.item`)와 컨테이너를 포함한 모든 요소"를 적는다. §8 프론트매터 규칙에 "`entry`·`next`에는 `when`·`from`·`to`만 적는다"를 적는다.
- [ ] **Step 4: 통과를 확인한다** — 전체 스위트 PASS. `test_lint_history.py`·`test_lint_doc.py` 기대값은 고치지 않는다.
- [ ] **Step 5: 커밋한다** — `feat: lint 버전 비교를 정규화 모델과 흐름 투영으로 (#20)`

### Task 5: 0.2 예시 한 쌍, 문서, 설계 반영

**Files:**
- Create: `FX/A-001-스플래시-기획-v0.1.0.md`
- Create: `plugins/screen-spec/docs/screen-model.md`
- Modify: `plugins/screen-spec/docs/storage-rules.md` §6·§7, `README.md` 문서 목록
- Modify: `docs/superpowers/specs/2026-11-27-screen-model-renderer-design.md` 9절
- Test: `tests/screen-spec/test_lint_model02.py::test_fixture_clean`(Task 3), `tests/screen-spec/test_docs_model.py`(새)

모델 `FX/…v0.1.0.screen.yaml`은 Task 1에서 만든 것을 쓴다.

문서 `FX/…v0.1.0.md`:
- v0.0.1 문서를 복사한다. 프론트매터 `version`·`date`·`screen_model`을 바꾸고, `entry`·`next`는 v0.0.1과 같다(흐름 투영).
- 개정 이력에 다음 행을 더한다.
  `| v0.1.0 | 2026-11-27 | 요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음 | `+brand-area, +feedback-area, ~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next` |`
- 화면 구성 요소 표에 `brand-area`, `feedback-area` 행을 더한다.
- 나머지 섹션은 그대로 둔다. `test_fixture_clean`이 SS 위반 0을 확인한다. 바뀐 ID가 실제와 다르면 SS-15 메시지대로 행을 고친다.

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_docs_model.py`
  - `test_doc_example_matches_fixture`: `docs/screen-model.md`의 첫 ```` ```yaml ```` 블록이 `FX` 모델 파일 내용과 같다(문서 예시가 검증된 fixture와 어긋나지 않게).
  - `test_doc_lists_all_types`: `screen-model.md` 요소 종류 표의 첫 열 집합이 `ELEMENT_TYPES`와 같다.
- [ ] **Step 2: 실패를 확인한다.**
- [ ] **Step 3: 문서를 쓴다.**
  - `screen-model.md`에는 다음을 담는다.
    - 0.2 필드 표(설계 5.2~5.4)
    - 예시(`FX` 모델 전문)
    - 노출 미지정의 뜻, 상태 전이의 `to` 값, 예외 요소
    - 0.1→0.2 변환(`legacy`)
    - 정규화 모델의 `siblings` 설명(#9가 읽는다)
    - "요소 종류 더하기"는 이 PR에서는 스키마 단계(설계 8.3의 1·5)만 적고, 렌더러 단계는 PR 2가 채운다고 적는다.
  - storage-rules §6의 "#7이 이 필드를 화면 모델에 정하기 전까지는…" 문장은 이렇게 바꾼다: "상태 전이(`states[].transitions`), 상태별 노출(`visible_in`), 이동 방식(`next[].transition`)은 0.2 화면 모델이 정본이다. 0.1 모델에서는 기획 문서의 상태 표와 '이동과 중단'이 정본으로 남는다."
  - §7 첫 문단은 `screen-model.md`를 가리키게 하고, "예시의 `type` 값은 임시이고…" 문장을 지운다.
  - 설계 9절 첫 항목을 위 "설계와 다른 점"대로 고친다.
  - #21 본문의 "`docs/examples` render 성공"을 "`docs/examples`와, 거기에 `tests/screen-spec/fixtures/model-0.2/`를 얹은 트리의 render 성공"으로 고친다(`gh issue edit 21`).
- [ ] **Step 4: 통과를 확인한다** — 전체 스위트 PASS. 예시 lint는 `python3 plugins/screen-spec/bin/screen-spec lint --root plugins/screen-spec/docs/examples`로 실행하고, 결과가 이 PR 전과 같은지 본다.
- [ ] **Step 5: 커밋한다** — `docs: 화면 모델 0.2 문서와 예시 한 쌍 (#20)`

---

## 마무리

- [ ] 전체 스위트 PASS, `git status` 깨끗.
- [ ] `superpowers:requesting-code-review`로 브랜치 전체 리뷰를 받고 지적을 반영한다. 반영하지 않은 지적은 PR 본문 "남겨 둔 지적"에 적는다.
- [ ] 푸시와 PR 생성은 사용자가 요청할 때 한다. PR 대상은 `develop`, 제목은 `feat: 화면 모델 스키마 0.2와 lint 확장 (#7 PR 1)`, 본문에 `Closes #20`, `Refs #7`, 설계와 다른 점(예시 위치)을 적는다.
