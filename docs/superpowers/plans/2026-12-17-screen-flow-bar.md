# 화면 간 흐름 바 (#80 1번) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 모델의 `entry`·`next`를 캔버스 아래 `[data-slot="center-bottom"]`에 세 칸(진입 | 이 화면 | 다음 화면) 흐름 바로 그리고, 대상 화면 뷰어로 링크한다.

**Architecture:** `source.collect`가 전체 화면을 보고 화면 ID별 링크 대상(`ScreenInput.targets`)을 채운다. 새 모듈 `render/flow.py`가 노드 종류 표 `FLOW_KINDS`와 흐름 데이터를 만들고, `panels.PANELS`의 `flow` 패널(`center-bottom`)이 그 데이터를 `#ss-data`에 담는다. `html_viewer`가 정적 마크업(`<a>`·`<span>`)을 그린다. JS는 속성 패널에서 `entry`·`next` 섹션을 빼는 것만 바뀐다.

**Tech Stack:** Python 3 unittest, 바닐라 JS(`viewer.js`), CSS, Node `node --test` + jsdom 31.3.0.

**Spec:** `docs/superpowers/specs/2026-12-17-screen-flow-bar-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. 같은 입력이면 바이트까지 같은 출력. `--screen`으로 일부만 그려도 같은 화면 페이지는 전체 렌더와 같은 바이트.
- 화면 모델 형식과 `raw/`는 바꾸지 않는다. 흐름 바는 모델의 `entry`·`next` 값만 쓴다.
- 목록(`index.html`) 출력은 바뀌지 않는다(`test_index_href_unchanged`, `snapshots/index/index.html`).
- 흐름 바는 `[data-slot="center-bottom"]` 안. `.ss-stage` 안에 넣지 않는다.
- 아이콘은 `render/layer_icons.py` 묶음(`<use href="#ss-i-<키>">`).
- `viewer.css`: `:root` 밖 원값 금지(`font-size`·`border-radius`·`padding`·`margin`·`gap`), 이름 색 금지, `@` 규칙은 `@media`·`@keyframes`만, `wire-*` 토큰은 와이어프레임 밖 금지. 새 토큰 없음.
- 새 컴포넌트 `flow-bar`·`flow-node`는 `DESIGN.md` 앞머리 `components`와 `viewer.css` `.ss-flow-bar`·`.ss-flow-node` 기본 규칙을 같은 커밋에 더한다. 값은 토큰 참조만.
- 누르는 대상(링크 노드)은 최소 24px(`min-height: var(--ss-space-xl)`).
- `viewer.js`에 `innerHTML`·`outerHTML`·`insertAdjacentHTML`·`document.write`·`eval(`·`localStorage`·`fetch(` 금지(`test_js_contract`).
- `RENDERER_VERSION` 0.11.0 → 0.12.0, `tests/screen-spec/renderer-versions.txt`에 줄 추가, 스냅샷 갱신.
- 테스트: `python3 -m unittest discover -s tests/screen-spec`, `cd tests/screen-spec/js && npm test`.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. 모델의 대상 ID가 NFD 표기, 화면 폴더는 NFC(또는 반대) → 같은 화면으로 보고 링크한다. (Task 1 테스트)
2. 조건·이름·ID에 `<`·`"`·`&`, 경로에 한글 → 마크업은 이스케이프, `href`는 `quote(…, safe="/")` 뒤 `esc`. (Task 3 테스트)
3. 대상 화면 폴더는 있지만 모든 버전이 검증 오류 → `missing`, 링크 없음. (Task 1·2 테스트)
4. `from`·`to`가 목록이 아닌 문자열, 항목이 dict가 아님, 값이 문자열이 아님 → 예외 없이 문자열은 한 대상으로, 나머지는 건너뜀. (Task 2 테스트)
5. 진입·다음 줄이 많고 조건이 김 → 바는 높이 상한 안에서 세로 스크롤, 캔버스가 0으로 줄지 않음. (Task 3 CSS 테스트)

---

### Task 1: 링크 대상 수집(`source.targets`)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/source.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render_cmd.py`
- Test: `tests/screen-spec/test_render_data.py`

**Interfaces:**
- Produces (in `render/source.py`):
  - `OUT_DIR = "build/screens/"` (render_cmd는 `OUT_DIR = source.OUT_DIR`로 이름을 유지)
  - `out_rel(model_rel: str, suffix: str) -> str` — 지금 `render_cmd._out_rel` 그대로 옮김
  - `is_current(ctx, doc_rel: str | None) -> bool` — 지금 `render_cmd._is_current` 그대로 옮김(`SOURCES_DIR` 같이 옮김)
  - `class FlowTarget(NamedTuple): name: str; model_rel: str | None` — `model_rel`이 None이면 폴더는 있으나 그릴 수 있는 버전이 없다
  - `ScreenInput.targets: dict = field(default_factory=dict)` — `{NFC 화면 ID: FlowTarget}`
- `collect(ctx, screen_ids)`는 `screen_ids`와 상관없이 모든 화면 폴더로 `targets`를 한 번 만들어 모든 입력에 같은 사전을 넣는다.

- [ ] **Step 1: 실패하는 테스트 작성** (`test_render_data.py`에 `TargetsTest`)
  - `test_targets_cover_all_screens_even_with_filter`: `test_render_cmd.test_screen_filter`와 같은 H-001 모델을 더한 저장소에서 `collect(edits, ["A-001"]).inputs[0].targets`의 키가 `{"A-001", "H-001"}`이고 `targets["H-001"].name == "홈"`.
  - `test_target_prefers_current`: `with_v010()`(A-001 v0.0.1·v0.1.0)에서 위키 sources v0.0.1만 `status: current`이면 `targets["A-001"].model_rel`이 v0.0.1 모델 경로.
  - `test_target_falls_back_to_highest`: 현행이 없으면 v0.1.0 모델 경로(`M2`).
  - `test_target_skips_invalid_versions`: v0.1.0 모델을 검증 오류로 깨면 v0.0.1 경로. 모든 버전이 깨진 화면은 `FlowTarget(name, None)`.
  - `test_target_key_is_nfc`: 폴더·ID를 NFD로 둔 화면도 키는 NFC.
- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -k Targets -v` → `AttributeError: ... targets`.
- [ ] **Step 3: 구현.** `out_rel`·`is_current`를 옮기고 render_cmd가 그것을 쓰게 한다. "그릴 수 있음"은 `_one`과 같은 기준(모델을 읽을 수 있고 `by_path`의 그 경로에 ERROR 이슈 없음)을 함수 `_renderable(ctx, rel, issues) -> bool` 하나로 두고 `_one`도 그것을 쓴다. 버전 고르기: 그릴 수 있는 버전 중 `is_current`인 것의 마지막, 없으면 가장 높은 버전.
- [ ] **Step 4: 통과 확인** — 같은 명령 PASS, 그리고 `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'` 전부 PASS(목록 불변).
- [ ] **Step 5: 커밋** — `refactor: #80 렌더 입력에 흐름 바 링크 대상을 모은다`

### Task 2: 흐름 데이터와 노드 종류 표(`render/flow.py`)

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/render/flow.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render/panels.py` (`PANELS`에 `Panel("flow", "center-bottom", "흐름", flow.build)`를 `checks` 뒤, `props` 앞에 둔다. 모듈 머리말의 "`center-bottom` 자리는 비어 있다" 문장 고침)
- Test: `tests/screen-spec/test_render_data.py`, `tests/screen-spec/test_render_html.py` (`test_extra_panel_is_placed_without_template_edit`의 패널 id를 `"extra"`로 바꿈)

**Interfaces:**
- Consumes: `ScreenInput.targets`, `FlowTarget` (Task 1)
- Produces:
  - `class FlowKind(NamedTuple): icon: str; link: bool; note: str | None`
  - `FLOW_KINDS = {"screen": FlowKind("screen", True, None), "missing": FlowKind("screen", False, "기획 없음"), "external": FlowKind("external", False, None)}`
  - `EXTERNAL = "external"`
  - `flow_kind(value: str, targets: dict) -> str` — `value == EXTERNAL`이면 `"external"`, NFC 값의 대상에 `model_rel`이 있으면 `"screen"`, 아니면 `"missing"`
  - `build(inp, vis) -> dict` — `{"entry": [row...], "next": [row...]}`. row = `{"when": str|None, "kind": str, "id": str, "name": str|None}`, `next` row에는 `"transition": str|None`도. `name`은 대상 폴더가 있을 때 그 이름, 없으면 None. 대상 하나가 row 하나, 순서는 모델 순서.

- [ ] **Step 1: 실패하는 테스트 작성** (`test_render_data.py`에 `FlowDataTest`)
  - `test_example_flow`: `with_v010()`의 v0.1.0 입력에서 `panel_data(inp)["flow"]["entry"]`가 `[{"when": "앱 아이콘으로 실행", "kind": "external", "id": "external", "name": None}, {"when": "푸시 알림이나 딥링크로 실행", ...}]`, `next[0]`이 `{"when": "앱 버전이 지원 범위이고 로그인 토큰이 유효함", "kind": "missing", "id": "H-001", "name": None, "transition": "replace"}`.
  - `test_next_screen_kind_when_target_renders`: H-001 모델을 더하면 `next[0]["kind"] == "screen"`, `name == "홈"`.
  - `test_many_targets_make_many_rows`: `to: [H-001, A-002]` 한 항목 → 같은 `when`으로 row 둘.
  - `test_odd_values_do_not_raise`: `flow.build`에 `norm.entry = ["x", {"when": "w", "from": "H-001"}, {"when": "w", "from": [1, "external"]}]`인 가짜 입력 → `entry`가 `[{"when": "w", "kind": "missing", "id": "H-001", ...}, {"when": "w", "kind": "external", ...}]`.
  - `test_kinds_table_keys`: `list(FLOW_KINDS) == ["screen", "missing", "external"]`, 각 `icon`이 `layer_icons.ICONS`에 있음.
- [ ] **Step 2: 실패 확인** — `-k FlowData` → `ImportError`/`KeyError: 'flow'`.
- [ ] **Step 3: 구현** `flow.py`. `from`/`to`가 문자열이면 `[값]`, 목록이면 문자열 항목만, dict가 아닌 항목은 건너뛴다. `layer_icons.ICONS`에 `external` 키(16×16 선 아이콘: 상자 + 오른쪽 위 화살표)를 더하고 `_NOT_KINDS`에 넣는다. `test_sprite_has_all_keys_in_order`·`test_icon_key` 기대값을 맞춘다.
- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'` PASS.
- [ ] **Step 5: 커밋** — `feat: #80 흐름 바 데이터와 노드 종류 표`

### Task 3: 흐름 바 마크업·CSS·DESIGN.md

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_flow_body`, `PANEL_BODIES["flow"]`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`, `plugins/screen-spec/renderer/DESIGN.md`
- Test: `tests/screen-spec/test_render_html.py`, `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_cmd.py`

**Interfaces:**
- Consumes: `flow.FLOW_KINDS`, `d["flow"]` (Task 2), `source.out_rel`, `inp.targets` (Task 1)
- Produces: `_flow_body(panel, inp, d) -> str`, `_flow_href(inp, target_id) -> str` (뷰어 파일 기준 상대 경로, `posixpath.relpath(out_rel(target, ".html"), dirname(out_rel(inp.model_rel, ".html")))`를 `quote(…, safe="/")` 뒤 `esc`)

마크업(줄바꿈 없이 이어 붙임, `entry`·`next`가 모두 비면 빈 문자열):
```html
<nav class="ss-flow-bar" data-panel-body="flow" aria-label="화면 흐름">
<div class="ss-flow-col is-in"><p class="ss-flow-head">진입</p>
  <div class="ss-flow-row"><span class="ss-flow-when" title="W">W</span>NODE<span class="ss-flow-arrow" aria-hidden="true">→</span></div>
</div>
<span class="ss-flow-node is-current" aria-current="page"><svg class="ss-flow-icon" aria-hidden="true"><use href="#ss-i-screen"/></svg><b>ID</b> 이름</span>
<div class="ss-flow-col is-out"><p class="ss-flow-head">다음 화면</p>
  <div class="ss-flow-row"><span class="ss-flow-arrow" aria-hidden="true">→</span>NODE<span class="ss-chip">replace</span><span class="ss-flow-when" title="W">W</span></div>
</div></nav>
```
- 한쪽 칸이 비면 그 칸에 `<p class="ss-flow-none">없음</p>`.
- NODE: `screen` → `<a class="ss-flow-node" data-kind="screen" href="HREF">ICON<b>ID</b> 이름</a>`, `missing` → `<span class="ss-flow-node is-missing" data-kind="missing">ICON<b>ID</b> <small>기획 없음</small></span>`, `external` → `<span class="ss-flow-node is-external" data-kind="external">ICON external</span>`. 아이콘·링크·덧붙임은 `FLOW_KINDS`에서 읽는다(종류별 분기 금지). 전환 방식이 None이면 칩 없음.

CSS(값은 토큰만):
- `[data-slot="center-bottom"] { flex: none; }`
- `.ss-flow-bar`: `display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: var(--ss-space-xs) var(--ss-space-md); max-height: calc(var(--ss-space-xl) * 5); overflow: auto; padding: var(--ss-space-sm) var(--ss-space-md); background: var(--ss-bg); border-top: 1px solid var(--ss-line);`
- `.ss-flow-node`: `min-height: var(--ss-space-xl)`, 인라인 flex, `background: var(--ss-panel)`, `color: var(--ss-text)`, `font-size: var(--ss-text-label)`, `border-radius: var(--ss-radius-md)`, `padding: 0 var(--ss-space-sm)`, 테두리 `var(--ss-line)`. `.is-current` 테두리 `--ss-primary`·바탕 `--ss-primary-bg`. `.is-missing` 점선·투명·`--ss-text-dim`. `.is-external` 투명·`--ss-text-dim`. `a.ss-flow-node:hover` 테두리 `--ss-primary`. `a.ss-flow-node:focus-visible` `outline: 2px solid var(--ss-primary)`.
- `.ss-flow-when`: `--ss-text-dim`, caption, `display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;`. `.is-in .ss-flow-row` 오른쪽 정렬.
- DESIGN.md `components`: `flow-bar: {backgroundColor: "{colors.bg}", padding: "{spacing.sm} {spacing.md}"}`, `flow-node: {backgroundColor: "{colors.panel}", textColor: "{colors.text}", typography: "{typography.label}", rounded: "{rounded.md}", padding: "0 {spacing.sm}"}`, 본문 컴포넌트 설명에 두 줄 추가.

- [ ] **Step 1: 실패하는 테스트 작성**
  - `test_render_html.py` `FlowBarTest`:
    - `test_flow_bar_in_center_bottom_not_stage`: 출력에서 `<nav class="ss-flow-bar"`가 `data-slot="center-bottom"` 뒤, `.ss-stage` 블록 밖.
    - `test_flow_bar_nodes`: 예제 v0.1.0 → `data-kind="external"` 둘, `data-kind="missing"` 둘(H-001, A-002), `aria-current="page"` 하나, `<span class="ss-chip">replace</span>` 둘, `<a class="ss-flow-node"` 0개.
    - `test_flow_link_href`: H-001 모델을 더한 입력 → `href="../H-001_%ED%99%88/H-001-%ED%99%88-%EA%B8%B0%ED%9A%8D-v0.0.1.html"`.
    - `test_flow_escapes`: `when`에 `<b>"&`가 든 모델 → 원문 `<b>"` 없음, `&lt;b&gt;&quot;&amp;` 있음.
    - `test_flow_empty`: `entry: []`, `next: []` → `ss-flow-bar` 없음, `data-panel="flow"` 있음.
    - `test_flow_no_transition_no_chip`: 첫 버전(v0.0.1) 입력 → `ss-chip` 없음.
    - `test_flow_icons_in_sprite`: `#ss-i-external`·`#ss-i-screen` symbol이 페이지에 한 번씩.
  - `test_viewer_design.py`:
    - `test_flow_targets_min_24px`: `.ss-flow-node` 규칙에 `min-height: var(--ss-space-xl)`.
    - `test_flow_bar_caps_height`: `.ss-flow-bar`에 `max-height: calc(var(--ss-space-xl) * 5)`·`overflow: auto`, `[data-slot="center-bottom"]`에 `flex: none`.
    - 기존 `test_components_match_css`·`test_components_have_selectors`가 새 키를 지킨다.
  - `test_render_cmd.py` `test_screen_filter_same_bytes_with_flow_link`: `test_screen_filter` 저장소에서 전체 렌더 뒤 A-001 v0.1.0 파일 바이트를 저장, A-001 파일을 지우고 `--screen A-001` 렌더 → 같은 바이트, 파일에 H-001 링크 있음.
- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -k Flow -v` FAIL.
- [ ] **Step 3: 구현** `_flow_body`·CSS·DESIGN.md.
- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec` 전체. 스냅샷 차이(`compare/*`)가 흐름 바 때문이면 Task 5에서 갱신하므로 그 실패만 남아야 한다.
- [ ] **Step 5: 커밋** — `feat: #80 캔버스 아래 흐름 바를 그린다`

### Task 4: 속성 패널에서 진입·다음 화면 섹션 빼기

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (`SCREEN_SECTIONS`에서 `entry`·`next` 줄, `drawEntry`·`drawNext` 삭제. `drawDiff`의 진입·다음 화면 변경 줄은 그대로)
- Test: `tests/screen-spec/js/props.test.mjs`

- [ ] **Step 1: 테스트 고치기** — `screen sections in inspect mode`·화면 선택 복귀 테스트의 기대 순서를 `["basic", "summary", "checks"]`로, `entry`·`next` 키·값 단언과 `first version next without transition` 테스트를 지운다(전환 방식 없음은 Task 3 `test_flow_no_transition_no_chip`이 지킨다). 비교 모드 테스트는 `diff`가 마지막인지 그대로 본다.
- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec/js && npm test` → 순서 단언 FAIL.
- [ ] **Step 3: 구현** — 위 삭제.
- [ ] **Step 4: 통과 확인** — `npm test` PASS.
- [ ] **Step 5: 커밋** — `feat: #80 속성 패널의 진입·다음 화면을 흐름 바로 옮긴다`

### Task 5: 렌더러 0.12.0, 스냅샷, 확인

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.12.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt` (`0.12.0 <sources_sha256()>` 줄)
- Modify: `tests/screen-spec/snapshots/**` (갱신 명령으로)

- [ ] **Step 1: 버전 올리고 기록 줄 추가** — 해시는 `python3 -c 'import sys; sys.path.insert(0,"tests/screen-spec"); import test_renderer_version as t; print(t.sources_sha256())'`.
- [ ] **Step 2: 스냅샷 갱신** — `SCREEN_SPEC_UPDATE_SNAPSHOTS=1`로 `test_render_html.py`·`test_render_compare.py`·`test_render_elements.py`. `git diff --stat tests/screen-spec/snapshots`에서 `index/index.html`은 버전 메타 한 줄만, `compare/*`는 버전과 흐름 바만 바뀌었는지 본다.
- [ ] **Step 3: 전체 테스트** — `python3 -m unittest discover -s tests/screen-spec` PASS, `cd tests/screen-spec/js && npm test` PASS.
- [ ] **Step 4: 헤드리스 Chrome 확인** — 예제 + H-001 저장소를 렌더해 A-001 페이지를 1440px·1024px 폭으로 찍는다. 흐름 바가 캔버스 아래에 있고, 링크 노드를 누르면 H-001 뷰어가 열리고, 긴 조건이 두 줄에서 잘리는지 본다.
- [ ] **Step 5: impeccable·antislop-ui 검토** — 지적은 고치거나 #84 후보로 적는다.
- [ ] **Step 6: 커밋** — `chore: #80 렌더러 0.12.0과 스냅샷 갱신`
