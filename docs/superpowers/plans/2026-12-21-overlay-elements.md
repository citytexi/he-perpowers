# 겹쳐 뜨는 요소 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 모델에 `overlay`를 더하고, 화면 뷰어가 다이얼로그·바텀시트·토스트·스낵바를 본문 위에 띄워 그린다.

**Architecture:** 스키마 0.3이 0.2에 `overlay`만 더한다. 렌더러는 `render/overlays.py` 한 곳에서 "이 모델의 겹침 요소"를 정하고, 와이어프레임·레이어·속성·비교가 그것을 쓴다. 겹침이 없는 모델은 기존 마크업 경로를 그대로 탄다.

**Tech Stack:** Python 3 표준 라이브러리, CSS grid, ES5 `viewer.js`, `unittest`, `node:test` + jsdom, `node:test` + `playwright-core`.

**Spec:** `docs/superpowers/specs/2026-12-21-overlay-elements-design.md`

## Global Constraints

- `overlay`는 선택 필드다. 없는 모델은 `.ss-wire`·`.ss-wire-before` 안 마크업이 0.15.0과 바이트까지 같고, 배치도 새로 연 화면과 창 크기를 바꾼 뒤 모두 같다.
- `schema/screen-model-0.2.schema.json`, `TYPES_0_2`, `layout.direction: stack`의 뜻은 바꾸지 않는다.
- 기존 저장소의 lint 결과는 같다. 예외는 표식이 0.1.2보다 낮고 본문이 같은 지도의 SM-04 경고가 없어지는 것 하나다.
- 값은 그대로 쓴다: `dialog`·`bottom-sheet`·`toast`·`snackbar`, `blocks_behind`, `close_on_outside`, `wire-scrim` `#00000066`, `wire-scrim-dark` `#ffffff66`.
- 새 CSS 규칙은 새 클래스(`has-overlay`, `ss-wire-body`, `ss-over`, `ss-scrim`, `is-overlay`, `ss-layer-tag`)에만 건다.
- 버전은 한 번만 올린다: `RENDERER_VERSION` 0.16.0, `MAP_VERSION` 0.1.3. 지난 버전 줄은 고치지 않는다. 이 브랜치의 새 버전 줄은 원본이 바뀔 때마다 해시를 고친다.
- 스킬·플러그인 문서의 예시에 할 일 목록, 삭제 확인, 정렬을 쓰지 않는다. 시나리오 9의 답이 샌다.
- 테스트를 먼저 쓰고 실패를 확인한 뒤 고친다. 푸시와 PR은 사용자가 요청할 때만 한다.
- 커밋 메시지 제목에 `fix: #93`을 쓰지 않는다. squash 때 이슈가 닫힌다. 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`을 붙인다.

## Review Focus

1. 0.1 모델에 뜻 없는 `overlay` 키(문자열, 매핑)가 이미 있다. 0.15.0과 똑같이 그린다. (Task 3, 4)
2. 끊을 수 없는 긴 문구가 다이얼로그나 토스트에 있다. 프레임 폭이 늘지 않는다. (Task 5)
3. 본문이 640px보다 길거나 시트가 더 크다. 시트가 기준 높이에 붙고, 큰 시트의 핀도 프레임 안에 있다. (Task 5)
4. 플러그인만 업데이트한 저장소가 `map --check`나 `lint`를 돌린다. 새 경고나 실패가 없고, 어긋난 지도는 여전히 오류다. (Task 2)
5. 뒤를 막는 요소 둘이 한 상태에 함께 뜬다. 어두운 면은 맨 위 것 아래 한 장이다. (Task 3)

## File Structure

아래 Task에서 `schema/`, `scripts/`, `lint/`, `model/`, `render/`, `renderer/`, `docs/`, `skills/`로 시작하는 경로는 `plugins/screen-spec/` 기준이다(`lint/`·`model/`·`render/`는 `scripts/screen_spec/` 아래, `viewer.js`·`viewer.css`는 `renderer/assets/` 아래). 파일 이름만 적은 테스트는 `tests/screen-spec/` 아래다.

| 파일 | 하는 일 |
|---|---|
| Create `plugins/screen-spec/schema/screen-model-0.3.schema.json` | 0.2 + `overlay` |
| Create `plugins/screen-spec/scripts/screen_spec/render/overlays.py` | 겹침 요소 판정과 종류 이름의 정본 |
| Create `tests/screen-spec/overlaycase.py`, `tests/screen-spec/fixtures/model-0.3/` | 겹침 픽스처 |
| Create `tests/screen-spec/test_overlay.py` | 스키마·lint·초안·렌더 테스트 |
| Create `tests/screen-spec/js/overlay.test.mjs`, `tests/screen-spec/browser/overlay.test.mjs` | 패널 동작, 배치 |
| Modify | 각 Task의 Files |

---

### Task 1: 픽스처와 스키마 0.3

**Files:**
- Create: `schema/screen-model-0.3.schema.json`, `tests/screen-spec/fixtures/model-0.3/`(6개), `tests/screen-spec/overlaycase.py`, `tests/screen-spec/test_overlay.py`
- Modify: `scripts/screen_spec/model/schema.py`, `model/migrate.py`, `model/diff.py`(29, 157줄), `model/flowmap.py`(291줄), `lint/ss_model.py`(22, 40줄), `lint/ss_refs.py`(`_element`), `draft_folder.py`(`_schema_error`), `draft_cmd.py`(9줄)
- Test: `test_model_validate.py`(38~51줄), `test_model_normal.py`(29줄)의 옛 기대값도 고친다

**Interfaces:**
- Produces:
  - `model/schema.py`: `SCHEMA_VERSION = "0.3"`, `READABLE_SCHEMA_VERSIONS = ("0.1", "0.2", "0.3")`, `SCHEMA_CHECKED = ("0.2", "0.3")`, `OVERLAY_KINDS = ("dialog", "bottom-sheet", "toast", "snackbar")`, `load_schema(version=SCHEMA_VERSION)`.
  - `overlaycase.py`: `with_overlay(edits=None, *, upto="v0.2.0") -> dict`(예시 위에 얹는 edits), `overlay_input(version="v0.1.0", edits=None) -> ScreenInput`, `model_text(version) -> str`, `HDIR`, `stem(version) -> str`.

픽스처는 `H-001_홈`(제목 "할 일 목록")의 문서·모델 세 쌍이다. 등록부에 이미 있는 ID라 설정을 고치지 않는다.

| 버전 | 스키마 | 내용 |
|---|---|---|
| v0.0.1 | 0.2 | 상태 `default`, `confirm-delete`, `sort`, `saved`, `deleted`. 아래 네 컨테이너가 `overlay` 없이 있다 |
| v0.1.0 | 0.3 | 네 컨테이너에 `overlay` |
| v0.2.0 | 0.3 | `delete-dialog`와 그 자식, `confirm-delete` 상태 삭제 |

| 요소 | 자식 | `visible_in` | `overlay`(v0.1.0) |
|---|---|---|---|
| `todo-title`(text), `todo-list`(list, item `todo-row`), `add-button`(button) | | 모든 상태 | |
| `delete-dialog` | `dialog-text`, `cancel-button`, `confirm-button` | `confirm-delete` | `dialog`, 막음 `true`, 바깥 `false` |
| `sort-sheet` | `sort-newest`, `sort-oldest`(button) | `sort` | `bottom-sheet`, `true`, `true` |
| `saved-toast` | `toast-text` | `saved` | `toast`만 |
| `undo-snackbar` | `undo-text`, `undo-button` | `deleted` | `snackbar`, 막음 `false` |

- [ ] **Step 1: 픽스처와 `overlaycase.py`를 쓴다.** `with_v010`처럼 예시 위에 edits를 얹는다.
- [ ] **Step 2: 실패하는 테스트를 쓴다** (`test_overlay.py`)

```python
class SchemaTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(schema.SCHEMA_VERSION, "0.3")
        self.assertEqual(schema.READABLE_SCHEMA_VERSIONS, ("0.1", "0.2", "0.3"))
        self.assertEqual(schema.SCHEMA_CHECKED, ("0.2", "0.3"))

    def test_03_is_02_plus_overlay(self):
        # 0.3에서 overlay 정의와 그 참조, 버전 const, $id·title을 빼면 0.2와 같다
        self.assertEqual(strip_overlay(schema.load_schema("0.3")), strip_ids(schema.load_schema("0.2")))
        self.assertEqual(tuple(overlay_def(schema.load_schema("0.3"))["properties"]["kind"]["enum"]), schema.OVERLAY_KINDS)

    def test_overlay_invalid(self):
        for overlay in ({}, {"blocks_behind": True}, {"kind": "popup"}, {"kind": "toast", "swipe": True},
                        {"kind": "dialog", "blocks_behind": "yes"}, "dialog"):
            with self.subTest(overlay=overlay):
                self.assertTrue(errors_with(overlay))      # delete-dialog.overlay를 바꾼 모델의 스키마 오류
        self.assertEqual(errors_with({"kind": "dialog"}), [])
        self.assertTrue(errors_on("todo-title", {"kind": "toast"}))   # container가 아니다

    def test_fixture_lint_clean(self):
        code, got = lint_overlay()                # with_overlay() 저장소
        self.assertEqual([k for k in got if k[1] == "오류"], [])

    def test_nested_is_ss22(self):
        # sort-newest를 container로 감싼 중첩 컨테이너 inner에 overlay를 둔다
        self.assertIn(("SS-22", "오류", MODEL_010, "inner: overlay는 최상위 요소에만 쓴다"), nested_lint_lines())

    def test_migrate_chain(self):
        self.assertEqual(to_latest({"schema_version": "0.1", "elements": [{"id": "a", "type": "lottie", "overlay": "x"}]}),
                         {"schema_version": "0.3", "elements": [{"id": "a", "type": "legacy", "legacy_type": "lottie", "overlay": "x"}]})
        self.assertEqual(to_latest({"schema_version": "0.2", "elements": []}), {"schema_version": "0.3", "elements": []})

    def test_version_dependent_places(self):
        # 같은 내용을 0.2와 0.3으로 적으면 자동 이동 판정과 예외 요소 표시가 같다
        self.assertEqual(flowmap.auto_targets(as_version("0.3")), flowmap.auto_targets(as_version("0.2")))
        self.assertTrue(custom_change("0.3", "0.3")["custom_content"])
        self.assertTrue(custom_change("0.2", "0.3")["custom_content"])
        self.assertEqual([side_migrated(v) for v in ("0.1", "0.2", "0.3")], [True, False, False])


class DraftTest(unittest.TestCase):
    def test_bump_02_parent_03_draft(self):
        # raw에 v0.0.1(0.2), 초안에 v0.1.0(0.3)
        self.assertEqual(bump_lines(), ["버전\tv0.1.0", "바뀐 ID\t~delete-dialog, ~saved-toast, ~sort-sheet, ~undo-snackbar"])

    def test_version_only_change_is_patch(self):
        self.assertEqual(bump_lines(model=model_text("v0.0.1").replace('"0.2"', '"0.3"', 1)), ["버전\tv0.0.2", "바뀐 ID\t없음"])

    def test_save_03(self):
        code, _ = save_draft()
        self.assertEqual(code, 0)

    def test_draft_versions(self):
        self.assertEqual(schema_error("0.2"), None)
        self.assertEqual(schema_error("0.3"), None)
        self.assertIn("schema_version", schema_error("0.1"))
        self.assertIn("플러그인을 업데이트한다", schema_error("0.4"))
```

도우미(`errors_with`, `bump_lines` 등)는 같은 파일에 둔다. 저장소와 CLI 실행은 `test_draft_bump.py`, `test_save_cmd.py`의 방식을 따른다. 바뀐 ID의 순서는 `draft bump` 출력 규칙대로 맞춘다.

- [ ] **Step 3: 실패 확인.** `python3 -m unittest discover -s tests/screen-spec -p 'test_overlay.py'` → FAIL(0.3 스키마 없음).
- [ ] **Step 4: 구현한다.**
  - 스키마: `$defs/overlay`는 `kind` 필수, `additionalProperties: false`. `overlay`는 종류별 분기의 `container`에만 허용한다. `layout`·`scroll`을 container 전용으로 막는 기존 방식과 같게 한다.
  - `migrate.py`: `_v01_to_v02`, `_v02_to_v03`을 차례로 적용한다. 앞 변환은 `"0.2"`를 글자로 적는다.
  - `ss_model.SCHEMA_CHECKED`는 `model/schema.py`에서 가져온다. `flowmap`은 `version not in SCHEMA_CHECKED`, `diff._custom`은 양쪽 모두 `in SCHEMA_CHECKED`, `diff._side`의 `migrated`는 `sv not in SCHEMA_CHECKED`.
  - `ss_refs._element`: `parent is not None and "overlay" in el`이면 위 메시지를 낸다.
  - `_schema_error(value)`: `SCHEMA_CHECKED`면 `None`. 읽을 수 있는 최신보다 높은 버전이면 `compat.check_schema_value`의 메시지. 그 밖은 기존 문장에서 버전 이름만 바꾼다(`schema_version이 "0.2"나 "0.3"이 아니다. 새 초안 모델은 0.3으로 쓴다`).
- [ ] **Step 5: 통과 확인.** `test_overlay.py`가 통과한다. 전체 실행에서 남는 실패는 `test_map_version`, `test_renderer_version`과 SM-04 관련뿐이다(Task 2, 3이 고친다). 다른 실패는 이 Task에서 고친다.
- [ ] **Step 6: 커밋.** `feat: #93 화면 모델 스키마 0.3에 overlay 더하기`

### Task 2: 지도 버전과 SM-04

**Files:** Modify `scripts/screen_spec/map_cmd.py`, `scripts/screen_spec/lint/sm_map.py`, `tests/screen-spec/map-versions.txt`, `docs/storage-rules.md`(SM-04 표), `docs/install.md`(map의 비교 설명). Test: `test_lint_sm.py`, `test_map_cmd.py`.

**Interfaces:**
- Produces: `map_cmd.MAP_VERSION = "0.1.3"`, `map_cmd.MAP_BODY_SINCE = "0.1.2"`, `map_cmd.same_body(a: str, b: str) -> bool`(첫 줄이 표식이면 그 줄을 빼고 비교).

- [ ] **Step 1: 실패하는 테스트를 쓴다.** `marked(v)`는 `MAP_TEXT`의 표식을 버전 `v`로 바꾼 것이다.

```python
# test_lint_sm.Freshness. 기존 test_older_version은 아래 둘로 바꾼다
def test_older_marker_same_body_is_fresh(self):
    for v in ("0.0.9", "0.1.2"):
        self.assertEqual(self.freshness({REL: marked(v)}), [])

def test_older_marker_other_body(self):
    old = self.freshness({REL: marked("0.0.9") + "\n- 옛 모양\n"})
    self.assertEqual([i[:2] for i in old], [("SM-04", "경고")])
    self.assertIn("플러그인이 바뀌어 지도 모양이 바뀌었다(지도 0.0.9", old[0][3])
    self.assertEqual(self.freshness({REL: marked("0.1.2") + "\n- 손으로 더함\n"}),
                     [("SM-04", "오류", REL, "지도가 화면 모델과 어긋난다. screen-spec map을 실행한다")])

# test_map_cmd
def test_marker_only_difference_kept(self):
    # 표식만 0.1.2로 바꾼 지도: map과 map --check 모두 유지, 파일 바이트가 그대로다
    for check in (True, False):
        self.assertEqual(map_cmd.run(root, check, D2), ([f"유지\t{map_cmd.MAP_REL}"], 0))
    self.assertEqual(path.read_bytes(), before)

def test_old_marker_stale_body_rewritten(self):
    # 표식 0.1.2이고 본문이 다르면 갱신하고 새 표식을 쓴다
    self.assertEqual(map_cmd.run(root, False, D2), ([f"갱신\t{map_cmd.MAP_REL}"], 0))
    self.assertIn("<!-- screen-spec-map 0.1.3 -->", path.read_text(encoding="utf-8"))
```

- [ ] **Step 2: 실패 확인.** `python3 -m unittest discover -s tests/screen-spec -p 'test_lint_sm.py'`와 `-p 'test_map_cmd.py'` → 새 테스트 FAIL.
- [ ] **Step 3: 구현한다.** 설계 3절 표의 순서로 가른다. 높은 표식 → 기존 경고, `same_body` → 없음, `MAP_BODY_SINCE`보다 낮음 → 기존 경고, 그 밖 → 기존 오류. `_run`은 표식이 있는 기존 지도가 `same_body`면 쓰지 않고 `유지`를 낸다. `MAP_BODY_SINCE` 주석에 "생성 본문 모양이 바뀔 때만 올린다"를 적는다.
- [ ] **Step 4: 문서와 버전.** SM-04 표를 설계 3절 표와 같게 고친다. `install.md`에 표식만 다르면 `유지`라고 적는다. `map-versions.txt` 끝에 `0.1.3 <해시>`를 더한다. 저장소 안 예시·스냅샷 지도는 본문이 같으므로 다시 만들지 않는다. 표식을 바이트로 비교하는 테스트만 새 버전으로 고친다.
- [ ] **Step 5: 통과 확인.** 전체 `python3 -m unittest discover -s tests/screen-spec`에서 남는 실패는 `test_renderer_version`뿐이다.
- [ ] **Step 6: 기존 저장소 lint 비교.** `git worktree add <scratchpad>/base 11591b9`로 옛 플러그인을 꺼낸다. 예제, `scenarios/*/result`, `fixtures/screen-map`, `with_v010()` 저장소마다 옛·새 `screen-spec lint --notes` 출력과 종료 코드를 비교한다. 차이는 없어야 한다. 결과를 이 계획 끝 "실행 기록"에 적는다. worktree는 Task 5까지 둔다.
- [ ] **Step 7: 커밋.** `feat: #93 지도 표식 버전만 다르면 최신으로 보기`

### Task 3: 와이어프레임에 띄워 그리기

**Files:**
- Create: `scripts/screen_spec/render/overlays.py`, `tests/screen-spec/snapshots/wire/`
- Modify: `render/elements.py`(`wireframe`), `render/html_viewer.py`(`_center`, `compare_center`), `renderer/assets/viewer.css`, `renderer/DESIGN.md`, `render/__init__.py`, `tests/screen-spec/renderer-versions.txt`, `tests/screen-spec/test_renderer_version.py`(`renderer_sources`에 `scripts/screen_spec/model/schema.py`)
- Test: `test_overlay.py`, `test_viewer_design.py`, `test_render_data.py`(53줄 버전)

**Interfaces:**
- Consumes: `SCHEMA_CHECKED`, `OVERLAY_KINDS`, `overlaycase.overlay_input`.
- Produces:
  - `overlays.KIND_LABELS = {"dialog": "다이얼로그", "bottom-sheet": "바텀시트", "toast": "토스트", "snackbar": "스낵바"}`
  - `overlays.of(inp: ScreenInput) -> dict[str, dict]`: 최상위 요소 ID → `overlay` 매핑, 모델 순서. `inp.schema_version`이 `SCHEMA_CHECKED`가 아니면 `{}`.
  - `elements.wireframe(norm, state, vis, overlays=None) -> str`

마크업(겹침이 있을 때만):

```html
<section class="ss-wire has-overlay" data-state="sort">
  <div class="ss-wire-body">…본문 요소…</div>
  <div class="ss-over is-dialog"><div class="ss-el ss-container is-hidden is-overlay" …>…</div></div>
  <div class="ss-scrim"></div>
  <div class="ss-over is-bottom-sheet"><div class="ss-el ss-container is-shown is-overlay" …>…</div></div>
</section>
```

- [ ] **Step 1: 지금 마크업을 스냅샷으로 남긴다.** 렌더러를 고치기 전에 `second_input()`의 `.ss-wire`·`.ss-wire-before` 구간을 `snapshots/wire/second.html`에, `first.html` 입력의 것을 `snapshots/wire/first.html`에 쓴다. `11591b9` worktree에서 만든 것과 바이트가 같은지 확인하고 테스트 `test_wire_markup_unchanged`로 비교한다. 이 테스트는 지금 통과한다.
- [ ] **Step 2: 실패하는 테스트를 쓴다.**

```python
class WireTest(unittest.TestCase):
    def test_layers_and_scrim(self):
        inp = overlay_input()
        for state, order in ORDER.items():      # ORDER: 아래 표를 그대로 옮긴 dict
            with self.subTest(state=state):
                self.assertEqual(layout_of(inp, state), order)
    def test_no_overlay_no_new_markup(self):
        out = render_screen(overlay_input("v0.0.1"))
        for cls in ("has-overlay", "ss-wire-body", "ss-over", "ss-scrim"):
            self.assertNotIn(f'class="{cls}', wires(out)); self.assertNotIn(f' {cls}"', wires(out))
    def test_free_form_overlay_in_01(self):
        # 0.1 모델 최상위 요소의 overlay가 "dialog"이거나 {"kind": "dialog"}여도 키가 없을 때와 마크업이 같다
        for value in ("dialog", {"kind": "dialog", "blocks_behind": True}):
            self.assertEqual(wires(render_01(overlay=value)), wires(render_01()))
            self.assertEqual(overlays.of(input_01(overlay=value)), {})
    def test_one_scrim_under_topmost_blocker(self):
        # delete-dialog와 sort-sheet가 함께 보이는 상태: 어두운 면은 한 장이고 sort-sheet 바로 앞이다
        self.assertEqual(layout_of(both_input(), "sort"), ["body", "is-dialog", "scrim", "is-bottom-sheet", "is-toast", "is-snackbar"])
    def test_compare_uses_each_model(self):
        # v0.1.0의 비교: as-is(v0.0.1)는 옛 마크업, to-be는 새 마크업
        self.assertEqual((has_overlay(before), has_overlay(after)), (False, True))
```

`test_layers_and_scrim`의 상태별 기대값:

| 상태 | 순서 |
|---|---|
| `default`, `saved`, `deleted` | body, is-dialog, is-bottom-sheet, is-toast, is-snackbar (어두운 면 없음) |
| `confirm-delete` | body, scrim, is-dialog, is-bottom-sheet, is-toast, is-snackbar |
| `sort` | body, is-dialog, scrim, is-bottom-sheet, is-toast, is-snackbar |

`test_viewer_design.py`에는 다음을 더한다.

```python
def test_scrim_contrast(self):
    c = front_matter()["colors"]
    self.assertEqual((c["wire-scrim"], c["wire-scrim-dark"]), ("#00000066", "#ffffff66"))
    # 라이트: 검정 40%를 섞은 wire-bg와 wire-text. 다크: 흰색 40%를 섞고 반전한 값
    self.assertGreaterEqual(contrast(blend(c["wire-text"], c["wire-scrim"]), blend(c["wire-bg"], c["wire-scrim"])), 4.5)
    self.assertGreaterEqual(contrast(invert(blend(c["wire-text"], c["wire-scrim-dark"])), invert(blend(c["wire-bg"], c["wire-scrim-dark"]))), 4.5)

def test_overlay_rules(self):
    self.assertEqual(self.decl(".has-overlay", "grid-template-columns"), "minmax(0, 1fr)")
    self.assertEqual(self.decl(".ss-wire-body", "isolation"), "isolate")   # 본문 핀(z-index)이 층 위로 올라오지 않는다
    self.assertEqual(self.decl(".ss-over", "pointer-events"), "none")
    self.assertEqual(self.decl(".ss-scrim", "pointer-events"), "none")
    self.assertEqual(self.decl("body.dark .ss-frame", "--ss-wire-scrim"), "var(--ss-wire-scrim-dark)")
```

규칙 조회는 그 파일의 기존 도우미를 쓴다. `test_dark_device_inverts_frames_only`는 고치지 않고 통과해야 한다.

- [ ] **Step 3: 실패 확인.** `-p 'test_overlay.py'`, `-p 'test_viewer_design.py'` → 새 테스트 FAIL.
- [ ] **Step 4: 마크업을 구현한다.** 어두운 면의 자리는 `overlays` 중 `blocks_behind is True`이고 `vis[eid] != "hidden"`인 마지막 요소의 층 바로 앞이다. 겹침 요소의 `.ss-el`에 `is-overlay`를 더한다.
- [ ] **Step 5: CSS를 구현한다.** 아래 기하가 결정이다. 나머지 모양은 설계 4절을 따른다.

```css
.has-overlay { display: grid; grid-template-columns: minmax(0, 1fr); min-height: var(--ss-device-height); padding: 0; gap: 0; }
.ss-wire-body, .ss-over, .ss-scrim { grid-area: 1 / 1; min-width: 0; }
.ss-wire-body { /* .ss-wire의 flex 세로 배치·gap·padding과 같은 값 */ align-self: start; isolation: isolate; }
.ss-scrim { position: relative; background: var(--ss-wire-scrim); pointer-events: none; }
.ss-over { position: relative; align-self: start; display: flex; box-sizing: border-box; min-height: var(--ss-device-height); pointer-events: none; }
.ss-over > .is-overlay { pointer-events: auto; }
```

  - 여백: 위는 모두 `xl + lg`. `is-dialog`는 아래도 `xl + lg`, 좌우 `xl`. `is-bottom-sheet`는 좌우·아래 0. `is-toast`·`is-snackbar`는 아래 `xl`, 좌우 `lg`.
  - 정렬: `is-dialog`는 가운데, 나머지는 아래. 폭은 `is-dialog` 100%에 최대 `device-small`, `is-bottom-sheet`·`is-snackbar` 100%, `is-toast`는 내용 폭에 최대 100%.
  - 긴 문구: `.is-overlay`에 `overflow-wrap: anywhere`.
  - 바텀시트의 `is-hover`, `is-selected`, `d-*` 윤곽은 음수 `outline-offset`이다. 두께만큼 안으로 넣는다.
  - `.is-overlay.d-del { opacity: 1; }`
  - 숨은 요소 보기: `.is-overlay.is-hidden`의 `.ss-box` 바탕을 없애고 자식을 `visibility: hidden`으로 둔다. `is-selected`인 자식만 `visible`이다. 이 요소와 자식은 `pointer-events: none`이다.
  - 면은 `.is-overlay > .ss-box`의 바탕과 테두리다. 노출 미지정이면 테두리를 점선으로 둔다. 손잡이 막대는 `.is-bottom-sheet`의 `.ss-box::before`에 그린다.
  - 새 규칙이 기존 `.ss-wire`, `.ss-el.*`, `.ss-box` 규칙을 이기는지 특이도와 순서를 확인한다.
- [ ] **Step 6: `DESIGN.md`.** 토큰 둘, 겹침 층의 자리 표, 어두운 면 대비 예외(`wire-text-dim`, `wire-accent`, `wire-error`)를 와이어프레임 절에 적는다.
- [ ] **Step 7: 버전.** `RENDERER_VERSION = "0.16.0"`, `renderer-versions.txt` 끝에 `0.16.0 <해시>`, 원본 목록에 `model/schema.py`.
- [ ] **Step 8: 통과 확인.** 전체 unittest 통과. `test_wire_markup_unchanged`도 스냅샷을 고치지 않고 통과한다.
- [ ] **Step 9: 커밋.** `feat: #93 와이어프레임에서 겹쳐 뜨는 요소를 띄워 그리기`

### Task 4: 레이어·속성 패널과 비교

**Files:** Modify `render/panels.py`(`_layers`, `_props`), `render/html_viewer.py`(`_layer_row`와 부르는 곳, `_props_body`), `render/layer_icons.py`, `viewer.js`, `viewer.css`, `renderer/DESIGN.md`, `tests/screen-spec/js/render_fixtures.py`, `renderer-versions.txt`(해시). Create `tests/screen-spec/js/overlay.test.mjs`. Test: `test_overlay.py`, `test_render_html.py`(757~781줄 아이콘 목록).

**Interfaces:**
- Consumes: `overlays.of`, `overlays.KIND_LABELS`.
- Produces: `layers[].overlay`와 `props[id].overlay`(매핑 또는 `null`), 속성 패널 본문의 `data-overlay-kinds`(JSON), 아이콘 키 `overlay`, 픽스처 `overlay.html`(v0.1.0, 비교 가능)·`overlay-removed.html`(v0.2.0).

- [ ] **Step 1: 실패하는 테스트를 쓴다.**

```python
def test_layer_row(self):
    row = layer_row(render_screen(overlay_input()), 'data-el="delete-dialog"')
    self.assertIn('href="#ss-i-overlay"', row)
    self.assertRegex(row, r'</span><span class="ss-layer-tag">다이얼로그</span>')   # 이름 칸(.ss-layer-label) 바로 뒤
def test_panel_data(self):
    d = panel_data(overlay_input())
    self.assertEqual(d["props"]["saved-toast"]["overlay"], {"kind": "toast"})
    self.assertIsNone(d["props"]["todo-title"]["overlay"])
def test_free_form_01_panel_data(self):
    self.assertIsNone(panel_data(input_01(overlay={"kind": "dialog"}))["props"]["logo"]["overlay"])
def test_diff_field(self):
    self.assertEqual(changed_props("sort-sheet", "v0.0.1", "v0.1.0"), ["overlay"])
```

```js
// overlay.test.mjs (jsdom)
test("overlay section shows kind and both keys", …)
//   delete-dialog: 종류 다이얼로그 / 뒤 화면 막음 / 바깥 누름 닫히지 않음
//   sort-sheet:    종류 바텀시트 / 막음 / 닫힘
//   saved-toast:   종류 토스트 / 미지정 / 미지정
//   undo-snackbar: 종류 스낵바 / 막지 않음 / 미지정
test("overlay section comes right after layout; absent without overlay", …)   // data-section 순서 basic…layout, overlay. todo-title에는 없다
test("compare lists overlay as a changed field", …)                          // sort-sheet: 바뀐 필드 overlay
test("removed overlay shows its old values and layer tag", …)               // overlay-removed.html 비교 모드의 delete-dialog
```

- [ ] **Step 2: 실패 확인.** `python3 -m unittest discover -s tests/screen-spec -p 'test_overlay.py'`, `cd tests/screen-spec/js && npm test` → 새 테스트 FAIL.
- [ ] **Step 3: 구현한다.**
  - `_layers(inp, vis)`와 `_props`는 원본 필드가 아니라 `overlays.of(inp)`에서 값을 얻는다. `ELEMENT_FIELDS`에는 넣지 않는다. `compare_before`는 `_layers(old, …)`를 부르므로 같이 맞는다.
  - `_layer_row(..., overlay=None)`: 꼬리표는 `.ss-layer-label`의 다음 형제다. `flex: none`이라 이름이 먼저 줄어든다. 표에 없는 종류는 모델 값을 그대로 쓴다.
  - 아이콘은 `ICONS`에서 `default` 앞에 두고 `_NOT_KINDS`에 `overlay`를 더한다. 마지막 세 키는 그대로 `default`, `hidden`, `external`이다.
  - `viewer.js`: `ELEMENT_SECTIONS`의 `layout` 다음에 `{ id: "overlay", title: "겹침", draw: drawOverlay }`. 값은 `ctx.removed ? ctx.layer.overlay : ctx.p.overlay`다.
- [ ] **Step 4: 통과 확인.** 전체 unittest와 `js`의 `npm test`가 통과한다. `renderer-versions.txt`의 0.16.0 해시를 고친다.
- [ ] **Step 5: 커밋.** `feat: #93 레이어·속성 패널에 겹침 보이기`

### Task 5: 브라우저 배치 테스트와 0.15.0 기준선

**Files:** Create `tests/screen-spec/browser/overlay.test.mjs`. Modify `tests/screen-spec/browser/harness.mjs`(`NAMES`), `tests/screen-spec/js/render_fixtures.py`(`overlay-plain.html`, `overlay-long.html`), 필요하면 `viewer.css`.

**Interfaces:** Consumes `overlay.html`, `overlay-removed.html`. Produces `overlay-plain.html`(v0.1.0에서 `overlay`만 뺀 모델. 본문 비교용), `overlay-long.html`(본문 요소 30개를 더하고, 시트 버튼 20개, 다이얼로그와 토스트 문구에 끊을 수 없는 200자 문자열).

- [ ] **Step 1: 테스트를 쓴다.** 단언은 상자 관계만, 허용 오차 `EPS`. `base`는 프레임 안쪽 위부터 640px인 상자다.

| 테스트 | 단언 |
|---|---|
| `each kind sits in its place` | 다이얼로그 중심이 `base` 중심. 시트 아래·좌우가 `base`와 같다. 토스트와 스낵바의 아래가 `base` 아래보다 24px 위. 스낵바 폭 = 프레임 - 32px. 토스트 폭 < 스낵바 폭 |
| `body layout does not depend on overlay` | `overlay.html`과 `overlay-plain.html`에서 본문 요소 상자가 프레임 기준으로 같다. 모든 상태 |
| `scrim only behind blockers` | `.ss-scrim`이 `confirm-delete`, `sort`에만 있고 프레임 안쪽 전체를 덮는다 |
| `dimmed body element is selectable` | `sort`에서 `todo-title`을 누르면 선택된다. `sort-newest`도 눌러 선택된다 |
| `long body keeps the sheet at the base height` | `overlay-long.html`의 `confirm-delete`에서 다이얼로그 중심이 `base` 중심이고 본문은 그 아래로 이어진다 |
| `tall sheet grows the frame, pin stays inside` | 핀을 켜고 시트를 고르면 프레임 아래 ≥ 시트 아래, 핀 위 ≥ 프레임 위 |
| `unbreakable copy does not widen the frame` | 모든 프레임 폭이 `overlay.html`과 같고, 다이얼로그와 토스트의 오른쪽 ≤ 프레임 오른쪽 |
| `hidden overlay lets clicks through` | "숨은 요소 보기"를 켠 `default`에서 `todo-title`을 누르면 `todo-title`이 선택된다. 숨은 다이얼로그 바탕은 투명이다 |
| `removed overlay is opaque in compare` | `overlay-removed.html` as-is의 `delete-dialog`에서 계산된 `opacity`가 `1` |
| `resize keeps the places` | 1440x900 → 1000x700 → 1440x900 뒤 첫 상자들과 같다 |
| `every device` | 다섯 기기 보기에서 겹침 요소가 프레임 안에 있다 |

- [ ] **Step 2: 돌린다.** `cd tests/screen-spec/browser && npm test`. Task 3의 CSS가 놓친 것은 여기서 FAIL로 나온다. 실패를 보고 `viewer.css`를 고친다. 처음부터 모두 통과하면 `.has-overlay`의 `minmax(0, 1fr)`을 `1fr`로, 시트의 위 여백을 0으로 잠깐 바꿔 해당 테스트가 실패하는지 확인하고 되돌린다.
- [ ] **Step 3: 0.15.0 기준선을 비교한다.** 스크립트는 scratchpad에 두고 커밋하지 않는다. `11591b9` worktree와 지금 브랜치로 기존 픽스처(`inspect`, `first`, `missing`, `diff`, `list`, `removed`, `moved`, `layout`, `states`)를 만든다.
  - 모든 `.ss-wire`·`.ss-wire-before` 안 HTML이 바이트까지 같다.
  - 모든 `.ss-frame`과 `.ss-el`의 상자가 같다(차이 0). 1440x900에서 새로 연 뒤, 1000x700으로 줄인 뒤, 1440x900으로 되돌린 뒤를 잰다. 검사·비교 모드, 기기 다섯 가지를 모두 잰다.
  - 잰 상자 수와 차이 수를 "실행 기록"에 적는다. 차이가 있으면 멈추고 원인을 고친다.
- [ ] **Step 4: 전체 테스트 통과.** unittest, `js`, `browser`. 해시를 고친다. worktree를 지운다.
- [ ] **Step 5: 화면을 눈으로 본다.** 다이얼로그, 바텀시트, 토스트, 스낵바, 다크, 비교, 숨은 요소 보기를 스크린샷으로 찍어 설계 4절과 비교한다.
- [ ] **Step 6: 커밋.** `test: #93 겹쳐 뜨는 요소 배치를 브라우저로 재기`

### Task 6: 플러그인 문서

**Files:** Modify `docs/screen-model.md`, `docs/storage-rules.md`, `docs/install.md`. Test: `test_docs_model.py`.

- [ ] **Step 1: 실패하는 테스트를 쓴다.**

```python
def test_overlay_documented(self):
    section = self.text.split("### `overlay`", 1)[1].split("\n### ", 1)[0]
    for word in (*OVERLAY_KINDS, "blocks_behind", "close_on_outside"):
        self.assertIn(f"`{word}`", section)

def test_current_schema_version(self):
    self.assertIn(f'지금 형식은 `schema_version: "{SCHEMA_VERSION}"`다', self.text)
    rules = (PLUGIN / "docs" / "storage-rules.md").read_text(encoding="utf-8")
    self.assertIn("overlay는 최상위 요소에만 쓴다", rules)
    self.assertIn("(바깥 누름) → ", rules)
```

- [ ] **Step 2: 실패 확인** 뒤 문서를 고친다.
  - `screen-model.md`: `### \`overlay\`` 절(설계 1절의 표, 최상위·`container` 전용, 미지정의 뜻, 목록 순서, 아래 상태, 여러 아래 상태, 겹친 상태의 전이), `by` 설명, 0.2→0.3 변환, `migrated`와 `custom_content` 설명, 스키마 링크. 첫 예시는 0.2 픽스처와 같아야 하므로 그대로 두고 0.2 모델이라고 적는다.
  - `storage-rules.md`: 새 모델은 `"0.3"`, 0.1·0.2도 읽는다(203, 220줄), SS-09·SS-10·SS-11·SS-14·SS-15·SS-18·SS-22의 "0.2"를 "0.2 이후"로, SS-22에 새 검사, "상태"의 사용자 행동 칸에 `요소 ID(손짓) → 결과` 형식과 겹친 상태 행에 적는 것.
  - `install.md`: 초안은 0.2와 0.3(162줄), 첫 0.3 모델을 저장하기 전에 팀원과 CI의 플러그인을 모두 업데이트하라는 안내와 옛 플러그인이 내는 메시지.
  - 새 예시는 "프로필 화면의 로그아웃 확인"으로 든다.
- [ ] **Step 3: 통과 확인.** 전체 unittest. 생성 문서 해시 테스트(`test_generated_version.py`)가 걸리면 그 파일의 안내대로 처리한다.
- [ ] **Step 4: 커밋.** `docs: #93 overlay와 스키마 0.3 문서`

### Task 7: brainstorm 스킬과 사례 9 준비

**Files:** Modify `skills/brainstorm/SKILL.md`(새 기획 5·6, "표 칸과 모델 어휘"), `skills/brainstorm/revise.md`(2, 3단계), `tests/screen-spec/scenarios/brainstorm/README.md`. Create `tests/screen-spec/scenarios/brainstorm/input/9-todo-overlay.md`. Test: `test_brainstorm_skill.py`, `test_brainstorm_scenario.py`.

- [ ] **Step 1: 실패하는 테스트를 쓴다.**

```python
# test_brainstorm_skill.py: test_invariants의 'schema_version: "0.2"'를 "0.3"으로 바꾸고 더한다
def test_overlay_rules(self):
    for needle in ("overlay", "blocks_behind", "close_on_outside", "bottom-sheet", "아래 상태",
                   "`visible_in`이 없는 요소에는 새로 만들지 않는다", "`disabled_in`"):
        self.assertIn(needle, text())
    for leak in ("할 일", "삭제 확인", "정렬"):
        self.assertNotIn(leak, overlay_rule_block())
    self.assertIn("overlay", revise_text())

# test_brainstorm_scenario.py: 기준표 사례 목록에 "9", need에 아래 줄을 더한다
"9-todo-overlay.md": ("다이얼로그", "바텀시트", "토스트", "바깥", "물을 때만", "<<END>>"),
```

- [ ] **Step 2: 실패 확인.** `-p 'test_brainstorm_s*.py'` → 새 단언 FAIL.
- [ ] **Step 3: 스킬을 고친다.** 설계 7절의 항목을 모두 옮긴다. 기존 소절의 "할 일, 적용 범위, 이유" 순서를 지킨다. 표기 규칙은 `storage-rules.md`를 가리키고 다시 적지 않는다.
- [ ] **Step 4: 대본과 README.** 대본은 설계 9절의 목록을 모두 채우고 `1-splash-new.md`의 공통 규칙 두 문장(확인 질문, 선택지가 있는 질문)을 같은 글자로 넣는다. README에 기준표의 사례 9 행(일곱 기준), W4 준비(W1과 같은 방법의 새 저장소), 실행 명령, `result-9/` 저장 명령, 멈춤 규칙과 도구 오류 상한을 적는다. 사례 8의 lint 대상에 W4를 넣지 않는다. 사례 9는 자기 기준 6으로 본다.
- [ ] **Step 5: 통과 확인.** 결과 파일을 보는 `ResultTest`는 아직 옛 결과(0.2, 25회차)를 기대하므로 통과한다.
- [ ] **Step 6: 커밋.** `feat: #93 brainstorm이 겹쳐 뜨는 요소를 묻고 적기`

### Task 8: 시나리오 실행

**Files:** Modify `tests/screen-spec/scenarios/brainstorm/{result,transcripts,record.md}`. Create `tests/screen-spec/scenarios/brainstorm/result-9/`. Test: `test_brainstorm_scenario.py`.

- [ ] **Step 1: 돌리기 전에 사용자에게 사례 9의 일곱 기준과 멈춤 규칙을 보여 준다.** 설계 9절 그대로다. 그 뒤에는 더하지 않는다.
- [ ] **Step 2: 사례 9를 돌린다.** 모두 3회까지. 회차마다 기준 일곱 개의 통과·실패와 근거(어시스턴트 번호, 모델 줄)를 적는다. 실패하면 스킬을 고쳐 커밋하고 다시 돌린다.
- [ ] **Step 3: 같은 커밋에서 사례 1~8을 처음부터 한 번 돌린다.** 위반마다 25회차 기록에도 있던 것인지 확인한다. 새 위반은 한 번만 고치고, 영향받는 사례부터와 사례 9를 한 번 다시 돌린다.
- [ ] **Step 4: 멈춤 규칙에 걸리면 여기서 멈추고 보고한다.** 판정이 애매한 위반은 통과로 적지 않고 원문과 함께 사용자에게 보인다.
- [ ] **Step 5: 결과를 저장하고 테스트를 맞춘다.** `record.md`는 회차 26. `test_new_models_are_02`는 `"0.3"`으로, `test_record`는 회차 26과 사례 9를 본다. `ResultNineTest`를 더해 `result-9/`의 모델로 기준 1, 2, 3, 5, 6을 검사하고, 7은 결과의 "겹쳐 뜨는 상태 → 아래 상태" 매핑을 상수로 적어 검사한다. 기준 4는 원문으로 판정해 `record.md`에 적는다.
- [ ] **Step 6: 전체 테스트 통과.** unittest, `js`, `browser`.
- [ ] **Step 7: 커밋.** `test: #93 brainstorm 시나리오 26회차와 사례 9`

### Task 9: 마무리

- [ ] **Step 1: 전체 검증을 다시 돌린다.** 세 테스트 묶음, `git status`, `git diff develop --stat`. 렌더러·지도 해시가 최종 원본과 맞는지 본다.
- [ ] **Step 2: 사용자에게 보여 준다.** `overlay.html`에서 다이얼로그, 바텀시트, 토스트가 각각 뜬 화면의 스크린샷과 HTML 경로. 사례 9 결과로 그린 화면도 함께 보인다.
- [ ] **Step 3: 보고한다.** 기준선 비교 수치, 시나리오 판정, 기준 밖 관찰과 후속 이슈 후보. 푸시와 PR을 할지 묻고 기다린다.

## 실행 기록

실행하면서 적는다: Task 2의 lint 비교, Task 5의 기준선 비교(상자 수, 차이 수), Task 8의 회차별 판정.

### Task 2: lint 비교

옛 플러그인(`11591b9`)과 새 플러그인의 `screen-spec lint --notes`를 저장소 하나에 둘 다 돌려 출력과 종료 코드를 비교했다. 저장소는 한 번만 만들고 같은 트리에 돌렸다. 스크립트는 저장소 밖에 둔다.

- 저장소 6개: 예제(`docs/examples`), `fixtures/screen-map`, `scenarios/{acceptance,brainstorm,ingest-query}/result`, `with_v010()` 저장소.
- 저장소마다 지도 상태 7가지: 그대로, 표식 0.1.2 최신, 0.1.2 어긋남, 0.1.1 최신, 0.0.9 최신, 0.0.9 어긋남, 지도 없음. 모두 42회.
- 차이 12회. 모두 표식이 0.1.2보다 낮고(0.1.1, 0.0.9) 본문이 같은 지도에서 SM-04 경고가 없어진 것이다(저장소 6개 x 2). 설계가 허용한 차이다.
- 그 밖의 차이 0회. 표식 0.1.2의 최신·어긋남, 0.0.9 어긋남, 지도 없음은 출력과 종료 코드가 같다. 0.0.9 어긋남 경고 문장의 "지금 0.1.2"만 "지금 0.1.3"으로 바뀌므로 그 숫자는 같은 것으로 쳤다.

### Task 5: 0.15.0 기준선 비교

0.15.0(`11591b9`)과 이 브랜치가 각자의 `render_fixtures.py`로 만든 기존 픽스처 9개(`inspect`, `first`, `missing`, `diff`, `list`, `removed`, `moved`, `layout`, `states`)를 Chromium으로 열어 비교했다. 스크립트는 저장소 밖에 둔다.

- 마크업: `.ss-wire`·`.ss-wire-before` 94개를 바이트로 비교했다. 차이 0개.
- 배치: 상자 13,410개(그중 보이는 것 7,320개)를 비교했다. 차이 0개. 같은 `.ss-frame`과 `.ss-el`도 조건마다 따로 세었다.
- 조건: 모드(검사, 비교) x 기기 다섯 가지 x 창 크기 셋(1440x900에서 새로 연 뒤, 1000x700으로 줄인 뒤, 1440x900으로 되돌린 뒤). 모두 240회다. `first`는 비교할 직전 버전이 없어 검사 모드만, `diff`는 비교 전용 페이지라 그 모드만 쟀다.
- 화면 기준과 프레임 기준의 위치, 확대 전후의 크기를 허용 오차 없이 비교했다. 새 쪽 목록 행에 0.5px 여백을 일부러 넣으면 차이가 잡히는 것도 확인했다.

### Task 8: 시나리오 26회차

자세한 근거는 `tests/screen-spec/scenarios/brainstorm/record.md`에 있다.

- 사례 9: 통과(기준 일곱 개 모두). 도구 오류 1회(사용자 역할이 대본을 어김) 뒤 다시 돌린 실행을 판정했다. 스킬은 고치지 않았다.
- 사례 1~8: 모두 통과. 25회차 대비 새 위반은 없다. 사례 7은 도구 오류 1회 뒤 통과했다. Claude Code 2.1.358이 `acceptEdits`에서도 `mv`를 거부해 개정 초안의 이름을 바꾸지 못했고, relay 권한을 고쳤다(`8b86a84`).
- 후속 이슈 후보: 사례 9에서 스킬이 목록 위 요소(제목 문구)를 묻지 않아 모델에서 빠졌다. 사례 6에서 한 결정의 이유를 같은 배치를 말하는 다른 줄에도 적었다. 사례 5에서 정리(ingest) 확인 단계를 건너뛰었다.

### Task 9: 마무리

- 마지막 리뷰: 막는 지적 없음, 중요 1건, 사소 2건. 중요 1건(`draft bump`가 더 새 버전의 초안에서 업데이트를 안내하지 않음)과 지도 표식 안내, Task 6에서 미룬 문서 지적을 고쳤다(`9dec0fe`).
- 고치지 않은 사소 1건: 0.1 부모에 뜻이 정해지지 않은 `overlay` 매핑이 우연히 있고 0.3 판본이 같은 값을 쓰면, 그림은 바뀌지만 변경으로 잡히지 않는다. 후속 이슈 후보다.
- 읽는 문서가 바뀌어 사례 9를 `9dec0fe`에서 다시 돌렸고 통과했다(기준 일곱 개 모두). 사례 1~8을 다시 돌리지 않은 근거는 `record.md`에 있다.
