# 레이어 패널 구조 (#77) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 뷰어 왼쪽 열의 레이어 줄을 Figma처럼(종류 아이콘, 깊이 안내선, 접기 열, 오른쪽 배지, 선택·조상 칠하기, 숨김 표시) 바꾸고, 왼쪽 열 섹션에 접는 제목 줄과 레이어 본문 스크롤을 둔다.

**Architecture:** Python(`html_viewer.py`)이 줄 구조 전체와 SVG 아이콘 묶음을 그린다. 아이콘 표는 새 모듈 `layer_icons.py` 하나다. JS(`viewer.js`)는 `is-ancestor`·`is-dim` 클래스와 섹션 접힘만 다룬다. 모양은 `viewer.css`와 `DESIGN.md`가 같이 정한다.

**Tech Stack:** Python 3 표준 라이브러리(unittest), 바닐라 JS(ES5 스타일, 기존 `viewer.js` 따름), jsdom 31 + `node --test`, CSS.

**Spec:** `docs/superpowers/specs/2026-12-16-layer-panel-structure-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. 같은 입력이면 바이트까지 같은 출력.
- 화면 모델 형식, `raw/`, 패널 데이터 키는 바꾸지 않는다.
- `RENDERER_VERSION` 0.10.0 → 0.11.0, `tests/screen-spec/renderer-versions.txt` 끝에 `0.11.0 <해시>`(마지막 작업에서 한 번).
- `viewer.css`: `:root` 밖에 색·글자 크기·모서리·여백 원값 금지, 이름 색 금지, `@` 규칙은 `@media`·`@keyframes`만, `wire-*`는 와이어프레임 안에서만, 그림자·그러데이션 금지, `opacity`로 흐림 표현 금지(레이어 줄).
- 토큰을 더하면 `DESIGN.md` 앞머리와 `viewer.css` `:root`를 같이. 새 모양은 `DESIGN.md` `components` 키 + 같은 PR의 `.ss-<키>` 기본 규칙. 값은 토큰 참조.
- 누르는 대상(레이어 줄, `.ss-fold`, `.ss-panel-toggle`) 최소 `var(--ss-space-xl)`(24px).
- `.ss-chip` 노출 변형을 되살리지 않는다.
- 새 JS 동작은 `tests/screen-spec/js` jsdom 테스트. 포커스 테스트는 `open(..., { narrow: true })`.
- 테스트 명령: `python3 -m unittest discover -s tests/screen-spec`, `cd tests/screen-spec/js && npm test`. 스냅샷 갱신: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec`.
- 커밋: Conventional Commits, 한국어 요약, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 모델 `type`이 빈 값·`None`·표에 없는 문자열(`"<x>"` 포함): 기본 아이콘 `ss-i-default`, 모델 문자열이 `id`/`href`에 들어가지 않음 → Task 1 `test_unknown_kind_uses_default`.
- 이름이 없거나 ID와 같은 요소: 이름 자리에 ID 하나만, `small` 없음 → Task 1 `test_name_and_id_rules`.
- 깊이 7 이상 트리: 안내선 수 = 깊이(지금은 6에서 들여쓰기가 멈춤) → Task 1 `test_guides_match_depth`.
- 비교 모드에서 삭제된 요소를 고르면 그 조상(지금 버전 줄)과 화면 줄에 `is-ancestor` → Task 4 `removed row ancestors`.
- 레이어 섹션을 접은 채 캔버스에서 요소 선택: 섹션은 접힌 채, 선택·속성 패널은 정상 → Task 4 `folded section keeps selection working`.

---

### Task 1: 아이콘 표와 레이어 줄 마크업

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/render/layer_icons.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_removed_row`, `layer_rows`, `_badge`, `_layers_body`)
- Test: `tests/screen-spec/test_render_html.py`, `tests/screen-spec/test_render_compare.py`

**Interfaces:**
- Produces:
  - `layer_icons.ICONS: dict[str, str]` — 키 순서 고정: `screen, container, text, button, link, input, image, list, loading, icon, custom, legacy, default, hidden`. 값은 16×16 `symbol` 안쪽 SVG 조각(`fill="none" stroke="currentColor"`). 모양은 시안 `.superpowers/brainstorm/79756-1797403308/content/layer-row-v2.html`의 `symbol`을 옮긴다. 모듈 독스트링에 "종류를 더하면 여기 한 줄"을 적는다.
  - `layer_icons.icon_key(kind: object) -> str` — `kind`가 `ICONS`의 키이고 `"hidden"`·`"default"`가 아닌 문자열이면 그 키, 아니면 `"default"`.
  - `layer_icons.sprite() -> str` — `<svg class="ss-icons" aria-hidden="true"><defs><symbol id="ss-i-<키>" viewBox="0 0 16 16">…</symbol>…</defs></svg>`, 표 순서 전부.
  - `html_viewer._layer_row(el_id: str | None, name: object, kind: object, parent: str | None, depth: int, fold: bool, fails: int, removed: bool) -> str` — 화면 줄(`el_id=None`, `kind="screen"`), 지금 버전 줄, 삭제 줄이 모두 이것을 쓴다.
  - 줄 마크업(설계 "레이어 줄 마크업" 그대로): `li` 여는 태그 속성 순서와 값은 지금과 같다(`class`, `data-el`, `data-parent`, `data-depth`, 삭제 줄 `hidden`). 안쪽: `<span class="ss-layer-guide"></span>`×`depth` → `<span class="ss-layer-fold">`(+`fold`면 지금의 `ss-fold` 단추) → `<svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-<키>"/></svg>` → `<span class="ss-layer-label"><span class="ss-layer-name">이름</span>[<small>ID</small>]</span>` → 요소 줄이면 `<svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>` → `fails`면 `<span class="ss-badge">⚠n</span>`(앞 공백 없음).
  - 삭제 줄은 `fold=False`, `fails=0`.
  - `_layers_body`는 `layer_icons.sprite() + '<ul class="ss-layers" data-panel-body="layers">…</ul>'`.

- [ ] **Step 1: 실패하는 테스트 쓰기** (`test_render_html.py`, 기존 `test_layer_badge`·`test_layer_fold_markup` 옆)

```python
def row_of(out, marker):
    return re.search(r'<li class="ss-layer[^"]*"[^>]*' + marker + r'[^>]*>.*?</li>', out).group(0)

def test_layer_row_structure(self):
    out = render_screen(second_input())
    row = row_of(out, 'data-el="logo"')
    self.assertEqual(row.count('class="ss-layer-guide"'), int(re.search(r'data-depth="(\d+)"', row).group(1)))
    self.assertRegex(row, r'</span>(<span class="ss-layer-guide"></span>)*<span class="ss-layer-fold"></span><svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-image"/></svg>')  # logo의 종류에 맞춘다
    self.assertIn('<svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>', row)
    self.assertNotIn("<small>image</small>", row)
    self.assertIn('<span class="ss-layer-fold"><button type="button" class="ss-fold" aria-expanded="true"', row_of(out, 'data-el="brand-area"'))
    screen = row_of(out, 'is-screen')
    self.assertIn('<use href="#ss-i-screen"/>', screen)
    self.assertNotIn("ss-layer-vis", screen)
    self.assertEqual(out.count('<svg class="ss-icons"'), 1)

def test_guides_match_depth(self):   # 깊이 7: d["layers"]를 직접 만든 사전으로 layer_rows 호출
    ...  # depth 7 레이어 하나 → ss-layer-guide 7개

def test_unknown_kind_uses_default(self):
    for kind in (None, "", "future_x", '"><x>'):
        rows = html_viewer.layer_rows(fake_panel_data(kind=kind))   # 레이어 하나, checks 비움
        self.assertIn('<use href="#ss-i-default"/>', rows)
        self.assertNotIn("future_x", rows.split("ss-layer-label")[0])

def test_name_and_id_rules(self):
    # name="로그인", id="login" → <span class="ss-layer-name">로그인</span><small>login</small>
    # name 없음 / name == id → <span class="ss-layer-name">login</span>, <small> 없음
    ...
```

`fake_panel_data(kind=..., name=..., depth=...)`는 같은 파일의 작은 도우미로 둔다: `{"layers": [{"id", "name", "type", "parent", "depth", "has_children": False}], "checks": {"items": []}}`(compare 키 없음). `layer_icons` 단위 테스트(`test_icon_key`: 표 키 → 자기 키, `"hidden"`·`"default"`·모르는 값 → `"default"`; `test_sprite_has_all_keys_in_order`)도 같은 파일에 둔다. 기존 `test_layer_badge`의 `'<span class="ss-badge">⚠4</span>'` 단언은 그대로 통과해야 한다.

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p test_render_html.py -k layer -k icon -k kind -k name` → 새 테스트 FAIL(`layer_icons` import 실패 또는 `ss-layer-guide` 없음).

- [ ] **Step 3: `layer_icons.py`와 `_layer_row` 구현, `layer_rows`·`_removed_row`·`_layers_body`가 쓰게 바꾸기.** 이름 규칙: `name`이 비어 있지 않은 문자열이면 이름, 아니면 ID(화면 줄은 `"화면"`). `small`은 `el_id`가 있고 이름 ≠ ID일 때만. 모든 문자열은 `esc`.

- [ ] **Step 4: 비교 줄 테스트 고치기** — `test_render_compare.py`의 `removed = '<li class="ss-layer is-removed" data-el="status-message" data-parent="feedback-area" data-depth="2" hidden>'`는 여는 태그라 그대로 통과해야 한다. 삭제 줄에 `ss-layer-guide` 2개, `<span class="ss-layer-fold"></span>`, `ss-layer-vis`가 있는지 단언을 더한다. `assertIn(f'<ul class="ss-layers" …>{rows}</ul>', html_of(third))`도 그대로 통과해야 한다.

- [ ] **Step 5: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'` → 새 테스트 PASS. 스냅샷(`compare/layers-removed.html` 등)과 `test_renderer_version`의 실패는 Task 5에서 정리하므로 여기서는 그 둘만 남아야 한다.

- [ ] **Step 6: 커밋** — `feat: #77 레이어 줄 구조와 종류 아이콘 표`

### Task 2: 왼쪽 열 섹션 제목 단추 마크업

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_left`)
- Test: `tests/screen-spec/test_render_html.py`

**Interfaces:**
- Produces: 왼쪽 섹션 마크업 `<section class="ss-panel" data-panel="<id>"><h2><button type="button" class="ss-panel-toggle" aria-expanded="true" aria-controls="ss-panel-<id>">제목</button></h2><div class="ss-panel-body" id="ss-panel-<id>">본문</div></section>`. 단추 글자에 ▾/▸는 넣지 않는다(CSS `::before`가 `aria-expanded`로 그린다, Task 3). `center-bottom` 슬롯 마크업은 그대로.

- [ ] **Step 1: 실패하는 테스트** `test_left_section_toggle_markup`: `render_screen(second_input())`에서 `layers`, `states`, `checks` 각각 위 마크업의 `h2` 줄과 `<div class="ss-panel-body" id="ss-panel-<id>">`가 있고, 순서가 `layers, states, checks`. `id="ss-panel-` 개수 = 3.
- [ ] **Step 2: 실패 확인** — 그 테스트만 FAIL.
- [ ] **Step 3: `_left` 구현.**
- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec -p test_render_html.py`(스냅샷·버전 실패만 남음).
- [ ] **Step 5: 커밋** — `feat: #77 왼쪽 열 섹션 제목을 접기 단추로`

### Task 3: 토큰, DESIGN.md, viewer.css

**Files:**
- Modify: `plugins/screen-spec/renderer/DESIGN.md`, `plugins/screen-spec/renderer/assets/viewer.css`
- Test: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Consumes: Task 1·2의 클래스(`ss-icons`, `ss-layer-guide`, `ss-layer-fold`, `ss-layer-icon`, `ss-layer-label`, `ss-layer-name`, `ss-layer-vis`, `ss-panel-toggle`, `ss-panel-body`).
- Produces: 토큰 `primary-faint` `#0d99ff14`(`--ss-primary-faint`), 컴포넌트 키 `layer-vis`, 클래스 `is-ancestor`의 모양.

CSS 값(설계 "상태와 색"·"DESIGN.md·viewer.css"):
- `.ss-icons { position: absolute; width: 0; height: 0; overflow: hidden; }`(`display: none`은 브라우저에 따라 `use` 참조를 깨므로 쓰지 않는다. `0`은 원값 검사에 걸리지 않는다).
- `.ss-layer`: `display: flex; align-items: center; min-height: var(--ss-space-xl); padding: 0 var(--ss-space-md) 0 var(--ss-space-xs);` + 기존 `label` 글자. `DESIGN.md` `layer.padding`을 `"0 {spacing.md} 0 {spacing.xs}"`로.
- `.ss-layer-guide { flex: none; align-self: stretch; width: var(--ss-space-md); border-right: 1px solid var(--ss-line); }`(`border` 선 두께는 원값 검사 대상 `SIZED` 밖).
- `.ss-layer-fold { flex: none; display: inline-flex; width: var(--ss-space-xl); height: var(--ss-space-xl); }`, `.ss-fold`는 그 칸을 채운다(`width/height: 100%`, 가운데 정렬).
- `.ss-layer-icon { flex: none; width: var(--ss-space-lg); height: var(--ss-space-lg); margin-right: var(--ss-space-xs); color: var(--ss-text-dim); }`, `.ss-layer.is-selected .ss-layer-icon { color: var(--ss-primary); }`.
- `.ss-layer-label { flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; }`, `.ss-layer-label small { margin-left: var(--ss-space-xs); color: var(--ss-text-dim); font-size: var(--ss-text-caption); }`.
- `.ss-layer-vis { display: none; flex: none; width: var(--ss-space-lg); height: var(--ss-space-lg); color: var(--ss-text-dim); }`, `.ss-layer.is-dim .ss-layer-vis { display: block; }`.
- `.ss-layer.is-dim .ss-layer-name, .ss-layer.is-dim .ss-layer-icon { color: var(--ss-text-dim); }` — `opacity: .4` 규칙 지움.
- `.ss-layer.is-removed { color: var(--ss-text-dim); }`, `.ss-layer.is-removed .ss-layer-name { text-decoration: line-through; }` — `opacity: .6` 지움.
- 규칙 순서: `.ss-layer.is-ancestor { background: var(--ss-primary-faint); }` → `:hover`/`.is-hover` → `.is-selected`.
- `.ss-layer[data-depth="1…6"]` 규칙 6개 지움. `.ss-badge` 기본 규칙의 `margin-left`는 그대로 두고(다른 곳에서 씀), 레이어 안 배지 간격은 `.ss-layer > .ss-badge`에서.
- 비교 배지 `::after`는 이미 줄 끝에 온다(라벨이 flex 1). 기존 `.ss-layer.d-*::after` 규칙의 여백만 확인.
- 왼쪽 열: `.ss-left { display: flex; flex-direction: column; }`, `.ss-left .ss-panel { flex: none; padding: 0 var(--ss-space-md); border-top: 1px solid var(--ss-line); }`, `.ss-left .ss-panel:first-child { border-top: 0; }`, `.ss-left .ss-panel[data-panel="layers"] { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }`, `.ss-left .ss-panel[data-panel="layers"] > .ss-panel-body { flex: 1 1 auto; min-height: 0; overflow: auto; }`, 접힌 레이어 섹션은 `.ss-left .ss-panel[data-panel="layers"]:has(> .ss-panel-body[hidden]) { flex: none; }`(새 상태 클래스 없이 접힘을 CSS가 읽는다. 그래야 아래 섹션이 올라온다).
- `.ss-left .ss-panel h2`: `prop-section h3`와 같은 값(`display: flex; align-items: center; min-height: var(--ss-space-xl); margin: 0;` caption 크기, title 굵기, text-dim).
- `.ss-panel-toggle`: 바탕·테두리 없음, `font: inherit; color: inherit;` 폭 100%, 최소 높이 `xl`, 왼쪽 정렬, `::before`로 ▾(`aria-expanded="true"`)/▸(`"false"`), 올림 `color: var(--ss-text)`.
- 좁은 창: `body.is-panels-open .ss-left { display: flex; … }`(지금 `display: block`).
- `DESIGN.md`: 앞머리 `colors.primary-faint`, `components.layer-vis: { textColor: "{colors.text-dim}" }`, `layer.padding` 변경. 본문: `## Colors`에 `primary-faint`(레이어 조상 줄 바탕), `## Layout`의 레이어 들여쓰기 문장 → 안내선 설명, 상태 어휘 문장의 선택 목록에 "선택의 조상 `is-ancestor`" 추가, 컴포넌트 표 `layer` 줄(줄 구조, 아이콘 표 `layer_icons.py`, 선택·조상·흐림·삭제 모양), 새 `layer-vis` 줄, `panel` 줄(왼쪽 섹션 제목 = `prop-section` 제목 모양, `.ss-panel-toggle`, 레이어 섹션만 남는 높이를 채우고 본문 스크롤).

- [ ] **Step 1: 실패하는 테스트**(`test_viewer_design.py`)

```python
def test_ancestor_contrast(self):
    c = front_matter()["colors"]
    tint = blend(c["primary-faint"], c["panel"])
    self.assertGreaterEqual(contrast(c["text"], tint), 4.5)
    self.assertGreaterEqual(contrast(c["text-dim"], tint), 4.5)

def test_layer_dim_and_removed_without_opacity(self):
    for sel, body in css_rules(CSS_TEXT):
        if ".ss-layer.is-dim" in sel or ".ss-layer.is-removed" in sel:
            self.assertNotIn("opacity", body, sel)

def test_no_depth_indent_rules(self):
    self.assertNotIn('.ss-layer[data-depth=', CSS_TEXT)

def test_layer_targets_min_24px(self):
    for key in ("layer", "layer-fold", "panel-toggle"):
        self.assertIn("var(--ss-space-xl)", component_or_rule(".ss-" + key))   # min-height 또는 height

def test_left_column_scrolls_layers_only(self):
    self.assertIn("flex-direction: column", rule(".ss-left"))
    self.assertIn("overflow: auto", rule('.ss-left .ss-panel[data-panel="layers"] > .ss-panel-body'))
    self.assertIn("display: flex", narrow_rule("body.is-panels-open .ss-left"))
    self.assertIn("flex: none", rule('.ss-left .ss-panel[data-panel="layers"]:has(> .ss-panel-body[hidden])'))

def test_ancestor_before_hover_before_selected(self):
    i = CSS_TEXT.index; self.assertLess(i(".ss-layer.is-ancestor"), i(".ss-layer:hover")); self.assertLess(i(".ss-layer:hover"), i(".ss-layer.is-selected"))
```

도우미(`rule`, `narrow_rule`, `component_or_rule`)는 파일의 기존 `css_rules`·`component_rule`로 만든다. 기존 `test_tokens_match_root`, `test_components_match_css`, `test_component_values_are_refs`, `test_no_raw_*`가 새 토큰·컴포넌트를 자동으로 검사한다.

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p test_viewer_design.py` → 새 테스트 FAIL.
- [ ] **Step 3: `DESIGN.md`·`viewer.css` 고치기.**
- [ ] **Step 4: 통과 확인** — 같은 명령 전부 PASS.
- [ ] **Step 5: 커밋** — `feat: #77 레이어 줄과 왼쪽 열 섹션 모양, primary-faint 토큰`

### Task 4: viewer.js — 조상 칠하기, 접기 단추 위치, 섹션 접기

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Create: `tests/screen-spec/js/layers.test.mjs`

**Interfaces:**
- Consumes: Task 1 마크업(`span.ss-layer-fold > .ss-fold`, `data-parent`), Task 2 마크업(`.ss-panel-toggle[aria-controls]`, `.ss-panel-body`).
- Produces: `is-ancestor` 클래스(선택 줄의 `data-parent` 사슬의 줄 전부 + 요소가 선택되면 `.ss-layer.is-screen`).

- [ ] **Step 1: 실패하는 테스트** (`layers.test.mjs`, `harness.mjs`의 `open` 사용)

```js
test("selecting an element marks its ancestors and the screen row", ...)   // inspect.html, 깊이 2 이상 요소 클릭 → is-ancestor 줄의 data-el 집합 = 부모 사슬, 화면 줄 포함, 자기 줄·형제 줄 제외
test("changing selection moves ancestors; screen selection clears them", ...)   // 다른 요소 클릭 → 집합 갱신, Esc → .is-ancestor 0개
test("removed row ancestors", ...)   // removed.html 또는 diff.html, hash "compare/<상태>" → .ss-layer.is-removed[data-el="status-message"] 클릭 → feedback-area 줄과 화면 줄에 is-ancestor
test("layer fold button still collapses children", ...)   // brand-area의 .ss-fold 클릭 → 자식 줄 hidden, aria-expanded="false", 글자 ▸, 줄 선택은 바뀌지 않음
test("section toggle hides and shows the body", ...)   // .ss-panel-toggle[aria-controls="ss-panel-checks"] 클릭 → #ss-panel-checks hidden, aria-expanded="false"; 다시 → 보임, "true"
test("folded section keeps selection working", ...)   // 레이어 섹션 접고 .ss-wire .ss-el[data-el] 클릭 → 그 요소 선택(.ss-layer.is-selected data-el), #ss-panel-layers 여전히 hidden
test("section toggle keeps focus", { narrow: true } ...)   // 단추 focus → click → document.activeElement가 그 단추
```

픽스처 이름은 `harness.mjs`의 `NAMES`에 있는 것만 쓴다. 요소 ID는 `render_fixtures.py`가 만드는 모델에서 고른다(기존 `props.test.mjs`가 `retry-button`, `status-message` 등을 쓴다).

- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec/js && node --test layers.test.mjs` → ancestor·section 테스트 FAIL. fold 테스트는 `fold.parentNode.getAttribute("data-el")`가 `span`을 봐서 FAIL해야 한다.
- [ ] **Step 3: 구현.**
  - 접기 클릭: `var fid = fold.closest(".ss-layer").getAttribute("data-el");`
  - `select()`: `is-selected` 지울 때 `.is-ancestor`도 지우고, 선택이 있으면 선택된 레이어 줄(삭제 줄이면 그 줄)의 `data-parent`부터 `parentOf`로 올라가며 `allLayerRows` 중 `data-el`이 같은 줄에 `is-ancestor`를 붙이고 화면 줄에도 붙인다. 지금 버전 줄과 삭제 줄이 같은 ID를 갖지 않으므로 ID로 찾으면 된다. 단, 삭제 줄의 조상 ID가 삭제 줄이면 비교 모드에서만 보이는 그 줄에 붙는다.
  - 섹션 접기: 문서 클릭 처리 맨 앞(`.ss-vis` 앞)에서 `t.closest(".ss-panel-toggle")` → `aria-expanded` 뒤집기, `document.getElementById(aria-controls).hidden = !open`. 선택·패널 닫기 처리로 넘기지 않고 `return`.
- [ ] **Step 4: 통과 확인** — `cd tests/screen-spec/js && npm test` 전부 PASS(기존 `panels`, `props`, `canvasbar` 등 포함).
- [ ] **Step 5: 커밋** — `feat: #77 레이어 조상 줄 칠하기와 왼쪽 섹션 접기`

### Task 5: 렌더러 버전, 스냅샷, 실제 렌더 확인과 디자인 검토

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py`(`RENDERER_VERSION = "0.11.0"`), `tests/screen-spec/renderer-versions.txt`, `tests/screen-spec/snapshots/**`

- [ ] **Step 1: 버전 올리기** — `RENDERER_VERSION = "0.11.0"`. `python3 -m unittest discover -s tests/screen-spec -p test_renderer_version.py`가 실패 메시지로 주는 `0.11.0 <해시>`를 `renderer-versions.txt` 끝에 더한다.
- [ ] **Step 2: 스냅샷 갱신** — `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec`, 그다음 변수 없이 다시 돌려 전부 PASS. `git diff --stat tests/screen-spec/snapshots`에서 바뀐 스냅샷이 레이어 줄·왼쪽 섹션·버전 표시뿐인지 본다(와이어프레임 요소 스냅샷은 바뀌면 안 된다).
- [ ] **Step 3: 같은 입력 두 번 렌더 → 바이트 같음** — 기존 결정성 테스트가 PASS인지 확인. 없으면 `render_fixtures.py`를 두 번 돌려 `cmp`.
- [ ] **Step 4: 헤드리스 Chrome 확인** — `render_fixtures.py <dir>`로 만든 `inspect.html`, `diff.html`을 `--window-size=1280,800`과 `--window-size=1024,800`(패널 버튼으로 연 상태는 해시·클릭이 필요하므로 `--remote-debugging` 없이 안 되면 CSS만 보는 1280 폭으로 충분)으로 스크린샷. 볼 것: 아이콘이 그려짐(CSP 아래 `use`), 안내선 정렬, 배지 오른쪽 끝, 선택·조상 바탕, 흐림 줄 눈 감김, 삭제 줄 취소선, 레이어가 많을 때 검사 섹션이 보임, 레이어 섹션 접으면 아래 섹션이 올라옴. 레이어가 많은 화면은 픽스처 데이터를 늘린 임시 모델로 만든다(커밋하지 않음).
- [ ] **Step 5: 디자인 검토** — `impeccable`(detect/critique)과 `antislop-ui` 스킬로 렌더 결과를 본다. 지적은 고치거나, 고치지 않는 이유를 PR 본문 "Notes for Reviewer"에 남긴다. `is-dim` 대비 지적이 사라졌는지 확인한다.
- [ ] **Step 6: 전체 테스트** — `python3 -m unittest discover -s tests/screen-spec` PASS, `cd tests/screen-spec/js && npm test` PASS.
- [ ] **Step 7: 커밋** — `chore: #77 렌더러 0.11.0, 스냅샷 갱신`
