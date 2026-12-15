# 비교 모드 캔버스 행·열 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 비교 화면(검사 페이지 비교 탭, `.diff.html`) 캔버스를 버전 = 행, 상태 = 열 격자로 바꾼다.

**Architecture:** `html_viewer._center`가 `.ss-frames` 안에 `.ss-row[data-row="before"|"after"]`를 만들고, 두 행이 같은 열 목록(지금 버전 상태 → 직전 버전에만 있는 상태)으로 `.ss-cell`을 놓는다. `viewer.js`는 모드에 따라 행·칸의 `hidden`만 바꾼다. `viewer.css`는 행을 세로로 쌓고 칸은 행 안에서 가로 한 줄이다.

**Tech Stack:** Python 3 표준 라이브러리, 인라인 JS(ES5), CSS. 테스트 `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-15-compare-canvas-grid-design.md` (상위: `docs/superpowers/specs/2026-12-14-screen-viewer-ui-design.md` "비교 모드 (#72)")

## Global Constraints

- 단일 파일, 외부 자원 0개, 같은 입력이면 같은 바이트.
- 비교 결과 계산(`model/diff.py`, `compare.py`), `compare` 패널 데이터, 화면 모델 형식, `raw/`는 바꾸지 않는다.
- `RENDERER_VERSION` `0.5.0` → `0.6.0`. `tests/screen-spec/renderer-versions.txt`의 `0.6.0` 줄은 하나만 둔다. Task 1이 더하고, 뒤 태스크는 렌더러 원본을 고칠 때마다 그 줄의 해시만 바꾼다(`test_one_digest_per_version`).
- `viewer.css`에서 `:root` 밖에 색·글자 크기·모서리·여백 원값을 쓰지 않는다. 새 컴포넌트는 `DESIGN.md` 앞머리 `components`와 Components 표에 먼저 더한다. 새 토큰은 없다.
- 변경 표시 클래스(`d-add` `d-mod` `d-mov` `d-del` `d-warn`), 색, 배지 글자는 그대로다. 섹션 클래스 `.ss-wire`·`.ss-wire-before`도 그대로다.
- 해시 규칙 `#<상태>`, `#compare/<상태>`는 그대로다.
- 문구: 행 머리 `as-is · <직전 버전>`, `to-be · <지금 버전>`. 빈칸 `이 버전에 없는 상태`(`MISSING_STATE`).
- 전체 테스트: `python3 -m unittest discover -s tests/screen-spec` (저장소 루트에서).

## Review Focus

- 직전 버전에만 있는 상태와 지금 버전에만 있는 상태가 한 화면에 함께 있을 때: 두 행의 열 순서가 같고 각 행에 빈칸이 맞는 열에 있다. → Task 1 `test_columns_align_both_ways`.
- 첫 버전(직전 버전 없음)·직전 버전을 그리지 못함(`parent_failed`): before 행이 없고 검사 페이지가 지금과 같은 모양이다. → Task 1 `test_first_version_has_no_before`(갱신).
- 비교 모드에서 칸을 눌러도 `states`에 before 행 칸이 섞이지 않는다(상태 ID가 두 번 들어가 해시·칩이 어긋나지 않는다). → Task 2 `test_js_states_from_after_row`.
- 검사 모드로 돌아왔을 때 before 행과 to-be 빈칸이 다시 감춰진다. → Task 2 `test_js_compare_shows_all_cells`.
- `custom` 요소가 before 행 칸 안에서도 `sandbox` iframe이다. → 기존 `test_custom_in_before_is_sandboxed`(Task 1에서 `before_block` 갱신).

---

### Task 1: 행·열 마크업과 칩 줄

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_center`, `_cell`, `compare_center`, `LEGEND`)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.6.0"`)
- Modify: `tests/screen-spec/test_render_compare.py`, `tests/screen-spec/test_render_html.py`, `tests/screen-spec/test_diff_cmd.py`
- Modify: `tests/screen-spec/renderer-versions.txt`
- Snapshot: `tests/screen-spec/snapshots/compare/before-frame.html` → 지우고 `compare/before-row.html`로 새로 만든다

**Interfaces:**
- Produces:
  - `_columns(inp, cmp) -> list[tuple[str, str | None, bool, bool]]`: `(state_id, kind, in_now, in_before)` 목록. 지금 버전 상태 순서, 그 뒤 직전 버전에만 있는 상태. 비교할 수 없으면 지금 버전 상태만(`in_before`는 False). `kind`는 지금 버전에 있으면 지금 버전 것, 아니면 직전 버전 것.
  - `_cell(state_id, kind, version_label, inner, missing, hidden)`: `hidden` 인자를 더한다(빈칸이어도 before 행에서는 감추지 않는다). 마크업: `<div class="ss-cell[ is-missing]" data-state="…"[ hidden]>` + 이름표 + `.ss-frame`.
  - `compare_center(inp, d) -> str`: before 행 전체. `<div class="ss-row" data-row="before" data-version="v0.0.1" hidden>` + `<p class="ss-row-head">as-is · v0.0.1</p>` + 칸들 + `</div>`. 칸 안 섹션은 `<section class="ss-wire-before" data-state="…">`(hidden 없음), 빈칸은 `<section class="ss-wire-before is-missing" data-state="…">이 버전에 없는 상태</section>`. 비교할 수 없으면 `""`.
  - after 행: `<div class="ss-row" data-row="after" data-version="v0.1.0">` + `<p class="ss-row-head" hidden>to-be · v0.1.0</p>` + 지금 칸들(지금처럼 직전 버전에만 있는 상태 칸은 `hidden`) + `</div>`. 검사 페이지(비교 불가)도 같은 after 행 하나로 감싼다.
  - 칩 줄: `<div class="ss-chipbar"><div class="ss-tabs" role="tablist">…</div>{LEGEND}</div>`. 비교 불가면 LEGEND 없음.
  - `.ss-before` 클래스는 마크업에서 사라진다.

- [ ] **Step 1: 테스트를 새 구조로 고친다 (실패해야 한다)**

`test_render_compare.py`:
- `before_block(html)`: `'<div class="ss-row" data-row="before"'`부터 그 행을 닫는 `"\n</div>"`까지.
- `test_before_row_snapshot`(옛 `test_before_frame_snapshot` 대체): `block == html_viewer.compare_center(...)`, `'<div class="ss-row" data-row="before" data-version="v0.0.1" hidden>\n<p class="ss-row-head">as-is · v0.0.1</p>'`로 시작, `block.count('<section class="ss-wire-before" data-state="') == 4`, `'<div class="ss-cell" data-state="default"><p class="ss-frame-label"><b>default</b> 기본</p><div class="ss-frame" data-state="default" data-version="v0.0.1">'` 포함, 스냅샷 `compare/before-row.html`.
- `test_missing_state_in_before`: `'<div class="ss-cell is-missing" data-state="empty">'`와 `'<section class="ss-wire-before is-missing" data-state="empty">이 버전에 없는 상태</section>'`가 block 안에 있다.
- `test_first_version_has_no_before`: `'data-row="before"'`, `ss-wire-before`, `is-removed`가 없고 `'<div class="ss-row" data-row="after" data-version="v0.0.1">'`가 있다.
- 새 `test_columns_align_both_ways`: `test_render_html.test_missing_cell_starts_hidden`처럼 `bump` 두 번. v0.1.1은 `empty`(kind `empty`)를 더하고, v0.1.2는 `empty`를 지우고 `retrying`(kind `loading`)을 더한다(`model_sub=[("  - id: empty\n    kind: empty\n", "  - id: retrying\n    kind: loading\n")]`). v0.1.2 페이지(`inputs[3]`)에서 `re.findall(r'<div class="ss-cell[^"]*" data-state="([^"]+)"', 행)`이 before 행과 after 행에서 같은 목록이고 `["retrying", "default", "loading", "check-failed", "offline", "empty"]`이다(`model_sub`가 상태 목록 맨 앞에 넣으므로 지금 버전 상태 순서 → 직전 버전에만 있는 상태). before 행 `retrying` 칸은 `<div class="ss-cell is-missing" data-state="retrying">`, after 행 `empty` 칸은 `<div class="ss-cell is-missing" data-state="empty" hidden>`.
- 새 `test_row_heads`: 두 번째 버전 페이지에 `<p class="ss-row-head">as-is · v0.0.1</p>`와 `<p class="ss-row-head" hidden>to-be · v0.1.0</p>`.
- 새 `test_legend_in_chipbar`: `'<div class="ss-chipbar"><div class="ss-tabs" role="tablist">'` 있고, 범례 `<p class="ss-legend"`가 `.ss-tabs`를 닫는 `</div>` 뒤, `.ss-chipbar`를 닫기 전에 있다.

`test_render_html.py`:
- `test_one_cell_per_state`·`test_cell_nesting`: 칸이 `<div class="ss-row" data-row="after" data-version="v0.1.0">\n<p class="ss-row-head" hidden>to-be · v0.1.0</p>\n` 뒤에 온다는 단정을 더한다.
- `test_label_without_kind`: `_cell("x", None, "v1", "", False, False)`.
- `test_missing_cell_starts_hidden`: 그대로 통과해야 한다.

`test_diff_cmd.py` `test_writes_html_with_diff_marker`: `'class="ss-before"'` → `'data-row="before"'`.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py'` 그리고 `-p 'test_render_html.py'`, `-p 'test_diff_cmd.py'`
Expected: 위에서 고친 테스트들이 FAIL.

- [ ] **Step 3: `html_viewer.py` 구현**

`_columns`, `_cell(..., hidden)`, `compare_center`, `_center`를 Interfaces대로 바꾼다. 행 요소와 행 머리, 칸들은 `"\n"`으로 잇는다(스냅샷 줄 단위). `_center`의 `.ss-frames` 안은 `{before}{after}`. `RENDERER_VERSION = "0.6.0"`.

- [ ] **Step 4: 스냅샷과 버전 기록**

```bash
git rm -q tests/screen-spec/snapshots/compare/before-frame.html
SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py'
python3 -c "import sys; sys.path.insert(0,'tests/screen-spec'); import test_renderer_version as t; print('0.6.0', t.sources_sha256())" >> tests/screen-spec/renderer-versions.txt
```

`compare/layers-removed.html`과 `snapshots/elements/`는 바뀌지 않아야 한다(`git status`로 확인).

- [ ] **Step 5: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: PASS. 단, CSS·JS 문자열 검사가 `.ss-before`를 요구하는 테스트(`test_pan_ends_without_button`, `test_frame_uses_wire_colors`, `test_dark_device_inverts_frames_only`)는 아직 원본이 안 바뀌어 통과한다.

- [ ] **Step 6: Commit**

```bash
git add -A plugins/screen-spec/scripts/screen_spec/render tests/screen-spec
git commit -m "feat: #72 비교 캔버스를 버전 행·상태 열 마크업으로"
```

---

### Task 2: 모드·상태 동작 (`viewer.js`)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Modify: `tests/screen-spec/test_render_html.py`, `tests/screen-spec/renderer-versions.txt`

**Interfaces:**
- Consumes: Task 1 마크업(`.ss-row[data-row]`, `.ss-row-head`, `.ss-chipbar`, 칸의 `hidden`).
- Produces: `rows`(행 요소 목록), `afterCells`(`.ss-row[data-row="after"] .ss-cell`). `states = stateIds('.ss-row[data-row="after"] .ss-cell:not(.is-missing)')`, `compareStates = stateIds('.ss-row[data-row="after"] .ss-cell')`.

- [ ] **Step 1: 실패하는 JS 소스 테스트**

`test_render_html.py`:
- `test_js_states_from_after_row`: `'stateIds(\'.ss-row[data-row="after"] .ss-cell:not(.is-missing)\')'`와 `'stateIds(\'.ss-row[data-row="after"] .ss-cell\')'`가 js에 있다.
- `test_js_compare_shows_all_cells`: `applyState` 본문에 `c.hidden = mode !== "compare" && c.classList.contains("is-missing");`가 있고 `!on`으로 칸을 감추지 않는다(`"? !on"` 없음). `applyMode` 본문에 `data-row` 행의 hidden 처리(`r.getAttribute("data-row") === "before"`)와 `.ss-row-head` 처리가 있다.
- `test_js_no_before_box`: js에 `".ss-before"`, `beforeBox`, `beforeWires`가 없다.
- `test_pick_cell_in_compare`: `pickCell` 본문에 `mode === "compare"`가 없다. `applyState` 끝의 `revealCell(id)`가 모드 조건 없이 불린다(`if (mode !== "compare") { revealCell` 없음).
- `test_pan_ends_without_button`: `'closest(".ss-frame, .ss-before")'` → `'closest(".ss-frame")'`.
- `test_js_cells`: `'".ss-cell:not(.is-missing)"'` 단정을 위 after 행 선택자로 바꾼다.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py'`
Expected: 위 테스트 FAIL.

- [ ] **Step 3: `viewer.js` 구현**

- 위 `states`·`compareStates` 선택자. `cells`는 모든 `.ss-cell`(두 행)으로 두고 `cellOf`는 첫 일치(위 행)를 돌려준다. 두 행 칸은 가로 위치가 같으므로 `revealCell`·`fit`은 그대로 쓴다.
- `applyMode`: `beforeBox` 대신 `.ss-row[data-row="before"]`의 `hidden = !on`, 모든 `.ss-row-head`의 `hidden = !on`. 범례는 그대로.
- `applyState`: 칸 `is-current`는 상태가 같은 모든 칸. `c.hidden = mode !== "compare" && c.classList.contains("is-missing")` — before 행은 행 자체가 감춰지므로 칸 규칙은 하나다. `beforeWires` 루프를 지운다. 끝에서 모드와 상관없이 `revealCell(id)`.
- `pickCell`: 비교 모드 예외를 지운다.
- `pointerdown`: `closest(".ss-frame")`.
- 맨 위 주석 `// 확대 대상(비교 모드는 두 프레임)` → `// 확대 대상: 모든 행`.

- [ ] **Step 4: 통과 확인, 버전 기록의 `0.6.0` 해시 갱신**

```bash
python3 - <<'EOF'
import sys; sys.path.insert(0, 'tests/screen-spec'); import test_renderer_version as t
p = t.RECORD; lines = p.read_text().splitlines()
lines[-1] = '0.6.0 ' + t.sources_sha256(); p.write_text('\n'.join(lines) + '\n')
EOF
python3 -m unittest discover -s tests/screen-spec
```
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add plugins/screen-spec/renderer/assets/viewer.js tests/screen-spec
git commit -m "feat: #72 비교 모드에서 모든 열을 보이고 칩·칸으로 열 이동"
```

---

### Task 3: 모양 (`viewer.css`, `DESIGN.md`)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`
- Modify: `plugins/screen-spec/renderer/DESIGN.md`
- Modify: `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_html.py`, `tests/screen-spec/renderer-versions.txt`

**Interfaces:**
- Consumes: Task 1 마크업, Task 2 동작.

- [ ] **Step 1: 실패하는 디자인 테스트**

`test_viewer_design.py`:
- `test_frame_uses_wire_colors`: 규칙 키 `".ss-frame"`.
- `test_dark_device_inverts_frames_only`: `["body.dark .ss-frame"]`.
- 새 `test_rows_stack_cells_inline`: 규칙 `.ss-frames`에 `flex-direction: column`, `.ss-row`에 `flex-wrap: nowrap`이 없고 칸 줄이 줄바꿈하지 않는 규칙(구현이 고른 방법에 맞춰: 행 머리 `flex-basis: 100%` 방식이면 `.ss-cell`에 `flex: none`과 `.ss-row`의 `width: max-content`).
- 새 `test_no_redundant_hidden_rules`: CSS에 `[hidden]`이 들어간 선택자는 전역 `[hidden]` 하나뿐이다.
- 새 `test_missing_frame_dashed`: `.ss-cell.is-missing .ss-frame` 규칙에 `border-style: dashed`와 `var(--ss-wire-line)`.
- `test_components_have_selectors`는 `row-head`를 더하면 자동으로 `.ss-row-head`를 요구한다.

`test_render_html.py` `test_current_cell_outline_only_in_inspect` → `test_current_cell_outline_both_modes`: `".ss-cell.is-current .ss-frame {"`가 있고 `"body:not(.is-compare)"`가 CSS에 없다. `body.is-compare .ss-frame-label { display: none; }`가 없다.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py'`, `-p 'test_render_html.py'`
Expected: FAIL.

- [ ] **Step 3: `DESIGN.md`에 `row-head` 컴포넌트**

앞머리 `components`에 `frame-label` 뒤:
```yaml
  row-head:
    textColor: "{colors.text}"
    typography: "{typography.label}"
    padding: "{spacing.sm}"
```
Components 표에 `| row-head | .ss-row-head | 캔버스 행 머리. 비교 모드에서 행마다 "as-is · 버전", "to-be · 버전". 검사 모드에서는 감춘다 |`. Layout 절에 "비교 모드 캔버스는 버전이 행(위 as-is, 아래 to-be), 상태가 열이다. 두 행의 열 순서는 같다." 한 줄.

- [ ] **Step 4: `viewer.css` 구현**

- `.ss-frames`: 세로 쌓기, 행 사이 `var(--ss-space-xl)`, `width: max-content`, `transform-origin: top left`.
- `.ss-row`: 칸 가로 한 줄(칸 사이 `var(--ss-space-xl)`, `align-items: flex-start`, 줄바꿈 없음). 행 머리는 칸 줄 위 첫 줄(`flex-wrap: wrap` + `.ss-row-head { flex-basis: 100% }` + `.ss-cell { flex: none }`이면 칸이 줄을 바꾸지 않도록 `.ss-row`에 `width: max-content`).
- `.ss-row-head`: `margin: 0`, `font-size: var(--ss-text-label)`, `font-weight: var(--ss-weight-label)`, `line-height: var(--ss-leading-label)`, `color: var(--ss-text)`, 아래 여백 `var(--ss-space-sm)`.
- 현재 칸 테두리: `.ss-cell.is-current .ss-frame { outline: 2px solid var(--ss-primary); outline-offset: 3px; }`. `body:not(.is-compare)` 예외와 `body.is-compare .ss-frame-label { display: none; }` 삭제.
- `.ss-frame, .ss-before …` 선택자에서 `.ss-before` 제거(기기 폭, 다크, 폰트 200%, iframe). `body.is-compare .ss-before::before`, `body.is-compare .ss-frame::before`, 그 `content` 규칙 두 줄 삭제.
- `.ss-cell.is-missing .ss-frame { border-style: dashed; border-color: var(--ss-wire-line); }`.
- 칩 줄: `.ss-center > .ss-tabs` 규칙을 `.ss-chipbar`(flex, `flex: none`, 테두리·여백·가로 스크롤)와 그 안 `.ss-chipbar > .ss-tabs`(flex, 줄바꿈 없음, `gap: var(--ss-space-xs)`)로 나눈다. `.ss-legend`는 `margin-left: auto`, `flex: none`, `white-space: nowrap`.
- 중복 `[hidden]` 규칙 삭제: `.ss-wire[hidden], .ss-tabpanel[hidden]`, `.ss-cell[hidden]`, `.ss-layer[hidden]`, `.ss-before[hidden], .ss-legend[hidden], .ss-wire-before[hidden], .ss-wire.is-missing[hidden]`.

- [ ] **Step 5: 통과 확인, `0.6.0` 해시 갱신**

Task 2 Step 4의 스크립트를 다시 돌리고 전체 테스트.
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add plugins/screen-spec/renderer tests/screen-spec
git commit -m "feat: #72 비교 캔버스 행 머리·빈칸 모양과 칩 줄 범례"
```

---

### Task 4: 브라우저 확인과 디자인 검토

**Files:**
- 확인에서 고칠 것이 나오면 Task 1~3의 파일. 렌더러 원본을 고치면 `0.6.0` 해시 갱신.

- [ ] **Step 1: 비교 페이지와 검사 페이지 만들기**

`tests/screen-spec/test_render_compare.py`의 `removed_status()`와 `test_columns_align_both_ways` 픽스처로 스크래치 디렉터리에 저장소를 만들고 `screen-spec render`와 `screen-spec diff`로 HTML을 만든다(명령은 `test_diff_cmd.py`의 `ARGS`와 같은 형태).

- [ ] **Step 2: 브라우저에서 확인**

창 1440px과 1000px에서: 비교 탭과 `.diff.html` 모두
- 두 행, 행 머리 `as-is · …`/`to-be · …`, 열이 위아래로 맞음.
- 한쪽에만 있는 상태의 점선 빈칸.
- 칩 클릭 → 그 열로 가로 스크롤, 두 칸 모두 테두리. 칸 클릭 → 현재 열이 바뀌고 해시 `#compare/<상태>`.
- 변경 표시(`+ ~ ↕ −`)가 모든 열에 보이고 삭제 요소는 as-is 행에만.
- 처음 맞춤 50~100%. 검사 탭으로 돌아가면 before 행과 빈칸이 사라진다.

- [ ] **Step 3: 디자인 스킬 검토**

`impeccable`(`.claude/skills/impeccable/scripts/impeccable shot`·`detect`, `hooks on`은 쓰지 않는다)과 `antislop-ui`로 비교 화면을 검사한다. 지적은 이 PR에서 고치거나 PR 본문 "고치지 않은 지적"에 적는다.

- [ ] **Step 4: 전체 테스트와 결정성**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: PASS(결정성·외부 자원 테스트 포함).

- [ ] **Step 5: Commit(고친 것이 있을 때만)**

```bash
git add plugins/screen-spec tests/screen-spec
git commit -m "fix: #72 브라우저·디자인 검토 지적 반영"
```
