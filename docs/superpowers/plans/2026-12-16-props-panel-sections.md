# 속성 패널 섹션 (#78) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 뷰어 오른쪽 속성 탭을 섹션 표로 그리고, 노출 상태를 상태 칩 줄로 보이며, 키 열을 고정 폭 격자로 맞춘다.

**Architecture:** `viewer.js`에 섹션 표 두 개(`ELEMENT_SECTIONS`, `SCREEN_SECTIONS`)를 두고 `renderSections`가 줄마다 `draw`를 불러 비지 않은 섹션만 붙인다. 모양은 새 컴포넌트 `prop-section`, `vis`와 격자로 바꾼 `prop-row`다. Python 마크업과 패널 데이터는 그대로다.

**Tech Stack:** 바닐라 ES5 스타일 JS(`viewer.js`), CSS, Python unittest, Node `node --test` + jsdom 31.3.0.

**Spec:** `docs/superpowers/specs/2026-12-16-props-panel-sections-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. 같은 입력이면 바이트까지 같은 출력.
- 화면 모델 형식, `raw/`, 패널 데이터 키(`data.props` 등), `_props_body` 마크업은 바꾸지 않는다.
- `viewer.js`에 `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `localStorage`, `fetch(`를 쓰지 않는다(`test_js_contract`). 요소는 `make()`로 만든다.
- `viewer.css`: `:root` 밖 원값 금지(`font-size`·`border-radius`·`padding`·`margin`·`gap`), 이름 색 금지, `@` 규칙은 `@media`·`@keyframes`만, `wire-*` 토큰은 와이어프레임 밖 금지, 그림자·그러데이션 금지. 새 토큰 없음.
- 새 컴포넌트는 `DESIGN.md` 앞머리 `components`에 키로 더하고 같은 커밋에서 `viewer.css`에 `.ss-<키>` 기본 규칙을 더한다. 앞머리 값은 토큰 참조만.
- 누르는 대상은 최소 24px(`min-height: var(--ss-space-xl)`).
- 섹션 순서. 요소: `basic, visibility, props, layout, actions, checks, diff, open, history`. 화면: `basic, entry, next, summary, checks, diff`. 제목: 기본, 노출 상태, 기획 속성, 배치, 동작, 검사, 변경, 미확정, 이력 / 기본, 진입, 다음 화면, 요약, 검사, 변경.
- `RENDERER_VERSION` 0.9.0 → 0.10.0.
- 테스트: `python3 -m unittest discover -s tests/screen-spec`, `cd tests/screen-spec/js && npm test`.

## Review Focus

1. 비교 모드에서 지금 상태가 요소 버전에 없음(`missing.html`의 `empty`) → 칩 줄에 그 상태 없음, `is-current` 칩 없음, 예외 없음. (Task 2 테스트)
2. 첫 버전(`first.html`): 노출이 모두 `"unspecified"` 문자열, `next[].transition`이 `null` → 칩은 점선 미지정, 다음 화면 값은 `"H-001 (-)"`처럼 `show()`의 `-`. (Task 1·2 테스트)
3. 상태 칩을 누른 뒤에도 선택한 요소가 그대로이고, 패널이 열린 좁은 창에서 칩 클릭이 패널을 닫지 않는다(속성 패널은 `.ss-center` 밖). (Task 2 테스트)
4. 모르는 기획 속성 키(라벨 없음)가 키 그대로 나온다. (Task 1 테스트)
5. 삭제된 요소를 고른 채 검사 모드로 돌아가면 선택이 화면으로 풀리고 섹션이 화면 표로 다시 그려진다(`applyMode`의 기존 흐름). (Task 1 테스트)

---

### Task 1: 섹션 표와 격자 줄

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (속성 패널 절: `row`, `checkRows`, `reasonRows`, `compareRows`, `renderRemoved`, `renderProps`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` ("속성 줄(prop-row), 칩(chip)" 절)
- Modify: `plugins/screen-spec/renderer/DESIGN.md` (앞머리 `components`, Components 표)
- Modify: `tests/screen-spec/js/harness.mjs` (`NAMES`, `open()` 옵션 `data`)
- Modify: `tests/screen-spec/js/render_fixtures.py` (`removed.html`)
- Create: `tests/screen-spec/js/props.test.mjs`
- Modify: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Produces (viewer.js, IIFE 안):
  - `row(parent, key, value, cls)`: 지금과 같고 `parent`는 섹션 몸통.
  - `checkRows(box, kind, target)`, `compareRows(box, id)`, `reasonRows(box, e)`: 부모를 첫 인자로 받는다.
  - `ELEMENT_SECTIONS`, `SCREEN_SECTIONS`: `[{ id: string, title: string, draw: function (box, ctx) }]`.
  - `ctx = { id: string|null, p: object|null, removed: boolean, layer: object|null }`.
  - `renderSections(list, ctx)`: 섹션마다 `<section class="ss-prop-section" data-section="<id>"><h3>제목</h3>…</section>`. `draw` 뒤에 몸통에 `h3` 말고 자식이 없으면 붙이지 않는다.
  - 요소 `visibility` 줄은 Task 2가 채운다. 이 태스크에서는 `draw: drawVisibility`를 빈 함수로 둔다(아무것도 안 그림 → 섹션 없음).
- Produces (테스트 도우미): `open(name, { data })`. `data(obj)`는 `#ss-data` JSON 객체를 받아 고친다. JSDOM에 넘기기 전에 HTML 문자열에서 바꾼다(`JSON.stringify` 뒤 `</`를 `<\/`로).
- Produces (픽스처): `removed.html`. `with_v010()` 위에 `bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 상태 문구 삭제 | `-status-message` |", model_sub=[(<v0.1.0 모델의 `      - id: status-message` 블록 전체(retry-button 줄 앞까지)>, "")], base=with_v010())`를 만들고 그 v0.1.1 입력을 `render_screen`한다. `collect(...).inputs`에서 v0.1.1 입력의 인덱스는 실행해 확인한다.

- [ ] **Step 1: 픽스처와 도우미를 더한다**

`render_fixtures.py`에 `removed_input()`과 `"removed.html"`을, `harness.mjs` `NAMES`에 `"removed.html"`을, `open()`에 `data` 옵션을 더한다. 확인: `python3 tests/screen-spec/js/render_fixtures.py <scratch>`가 끝나고, `removed.html`의 `#ss-data`에서 `compare.diff.elements`에 `["status-message","removed"]`가 있다.

- [ ] **Step 2: 실패하는 테스트를 쓴다 (`props.test.mjs`)**

도우미: `sections(document) = [...document.querySelectorAll('[data-panel-body="props"] .ss-prop-section')].map(s => s.dataset.section)`, `keys(document, id)`는 그 섹션의 `.ss-prop-key` 글자 목록.

```js
test("screen sections in inspect mode", ...)      // inspect.html: deepEqual(sections, ["basic","entry","next","summary","checks"])
                                                  // keys basic = ["ID","이름","제목","앱","버전","schema"]
                                                  // entry: 2줄, 키 "external", 값 "앱 아이콘으로 실행"
                                                  // next: 2줄, 키 "앱 버전이 지원 범위이고 로그인 토큰이 유효함", 값 "H-001 (replace)"
                                                  // summary keys = ["요소","상태","미확정"]
test("screen sections in compare mode end with diff", ...)   // hash "compare/default": 마지막이 "diff", 첫 키 "버전"
test("first version next without transition", ...)            // first.html: next 첫 값 "H-001 (-)"
test("element sections follow table order", ...)  // retry-button 레이어 클릭: ["basic","props","actions","checks","history"] (visibility는 Task 2 전이라 없음)
                                                  // basic keys = ["ID","종류","부모"]; props에 "설명","접근성" 키 있음
                                                  // .ss-prop-head 글자 = 이름(없으면 ID)
test("container shows layout section", ...)       // brand-area: "layout" 포함, keys = ["배치","스크롤","자식"]; logo: "layout" 없음
test("compare mode element has diff", ...)        // compare/default에서 logo: "diff" 포함, 첫 키 "변경"
test("open items section", ...)                   // data: d => d.props["retry-button"].open = ["a", "b"]; open keys = ["1","2"]
test("unknown plan prop key shown as is", ...)    // data: d => d.props.logo.props.zz_memo = "메모"; props 섹션 키에 "zz_memo"
test("removed element draws basic and diff only", ...)   // removed.html, compare/default, status-message 삭제 줄 클릭:
                                                  // deepEqual(sections, ["basic","diff"]) (visibility는 Task 2)
test("leaving compare drops removed selection", ...)     // 위 상태에서 검사 모드 버튼 클릭: sections가 화면 표
```

진입 줄은 `entry` 항목마다 한 줄이다. 키는 `show(from)`, 값은 `when`이다(`entry`는 `{from, when}` 목록이라 스펙의 "진입 한 줄"을 항목마다 한 줄로 읽는다). 다음 화면 줄은 키가 `show(when)`, 값이 `show(to) + " (" + show(transition) + ")"`이다.

- [ ] **Step 3: 실패 확인**

Run: `cd tests/screen-spec/js && node --test props.test.mjs`
Expected: 섹션이 없어 FAIL.

- [ ] **Step 4: 섹션 표를 구현한다 (viewer.js)**

설계 문서 "섹션 내용" 표대로 `draw` 함수를 만든다. 비었는지 보는 함수는 `empty(v)`: `null`·`undefined`·`""`·빈 배열·키 없는 객체면 참. 검사 줄 키는 `"✓ " + rule`·`"⚠ " + rule`, 값은 `title`·`message`. 클래스는 지금 그대로 `ss-check-row is-pass|is-fail`. 이력 섹션은 지금 "요소 이력" 칩 묶음을 키 없는 줄로 둔다(줄 키 `"버전"`). `renderRemoved`는 지우고 `renderProps`가 `ctx.removed`로 같은 요소 표를 쓴다. 기본 섹션의 종류·부모는 `ctx.layer`에서 읽는다.

- [ ] **Step 5: 테스트 통과 확인**

Run: `cd tests/screen-spec/js && npm test`
Expected: 모든 파일 PASS(`panels.test.mjs` 포함).

- [ ] **Step 6: 모양과 DESIGN.md**

- `viewer.css`:
  - `.ss-prop-section { padding: var(--ss-space-xs) 0 var(--ss-space-sm); border-top: 1px solid var(--ss-line); }`
  - `.ss-prop-section:first-of-type { border-top: 0; }`
  - `.ss-prop-section h3`: `display: flex; align-items: center; min-height: var(--ss-space-xl); margin: 0;`. 글자는 `caption` 크기, `title` 굵기, `caption` 줄 높이, `text-dim`.
  - `.ss-prop-row`: `display: grid; grid-template-columns: 6em 1fr; column-gap: var(--ss-space-sm);`. 여백 `xs 0`과 글자 `label`은 그대로.
  - `.ss-prop-key`: `overflow-wrap: anywhere`. `flex` 선언은 지운다.
  - `.ss-prop-val`: `pre-line`, `anywhere`. `flex` 선언은 지운다.
- `DESIGN.md`:
  - 앞머리에 `prop-section: { padding: "{spacing.xs} 0 {spacing.sm}" }`를 더한다.
  - 표에 `prop-section` 줄을 더한다. 내용: 위 `line` 1px(첫 섹션 없음), 제목 `h3`은 `caption`·`title` 굵기·`text-dim`, 최소 높이 `xl`. 값이 없는 섹션은 그리지 않는다. 섹션 종류는 `viewer.js`의 섹션 표가 정한다.
  - `prop-row` 설명에 "2열 격자, 키 열 6em, 키·값 칸 안 줄바꿈"을 더한다.
- `test_viewer_design.py`에 두 테스트를 더한다.
  - `test_prop_row_grid`: `.ss-prop-row` 규칙에 `display: grid`와 `grid-template-columns: 6em 1fr`.
  - `test_prop_section_head_min_target`: `.ss-prop-section h3` 규칙에 `min-height: var(--ss-space-xl)`.

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py'`
Expected: PASS. `test_components_match_css`도 통과한다.

- [ ] **Step 7: 커밋**

```bash
git add plugins/screen-spec/renderer tests/screen-spec/js/props.test.mjs tests/screen-spec/js/harness.mjs tests/screen-spec/js/render_fixtures.py tests/screen-spec/test_viewer_design.py
git commit -m "feat: #78 속성 패널을 섹션 표로 그리고 키 열을 격자로"
```

(`test_renderer_version`은 Task 3에서 맞춘다. 그 전까지는 실패한다.)

### Task 2: 노출 상태 칩

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (`drawVisibility`, 클릭 처리)
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`
- Modify: `plugins/screen-spec/renderer/DESIGN.md`
- Modify: `tests/screen-spec/js/props.test.mjs`, `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Consumes: `ELEMENT_SECTIONS`의 `visibility` 줄, `ctx`, `gotoState(id)`, `make()`.
- Produces: 칩 마크업 `<button type="button" class="ss-vis is-shown|is-hidden|is-unspecified[ is-current]" data-state="<상태>" title="보임|숨김|노출 미지정"><상태><small>지금</small></button>`. `<small>`은 `is-current`에만 붙는다. 칩 줄은 `<div class="ss-vis-list">`이고 키 없이 섹션 몸통에 바로 넣는다. 모델 `visible_in`이 비지 않았으면 아래에 `row(box, "지정", p.visible_in)`.

- [ ] **Step 1: 실패하는 테스트를 더한다**

```js
test("visibility chips per state", ...)        // inspect.html, retry-button: chips data-state = ["default","loading","check-failed","offline"]
                                               // 클래스: hidden, hidden, shown, shown; is-current 하나 = "default"; 그 칩만 small "지금"
                                               // "지정" 키 값 = "check-failed, offline"; 섹션 순서에서 basic 다음이 "visibility"
test("first version chips are unspecified", ...)   // first.html, logo: 4칩 모두 is-unspecified, "지정" 줄 없음
test("chip click moves state, keeps selection", ...) // retry-button 선택 뒤 "offline" 칩 클릭(nextHash 기다림):
                                               // location.hash "#offline", is-current 칩 = "offline", 선택 레이어 여전히 retry-button
test("chip click with panels open keeps panels", ...) // narrow + 패널 열기 + 칩 클릭 → is-panels-open 그대로, 상태 바뀜
test("removed element chips use old version", ...)    // removed.html compare: status-message 칩 = 옛 버전 상태 4개, 값은 cmp.before.visibility
                                               // sections = ["basic","visibility","diff"]
test("current state missing from element version", ...) // missing.html hash "compare/empty", retry-button 선택:
                                               // 칩에 "empty" 없음, .ss-vis.is-current 0개
```

Task 1의 `"element sections follow table order"` 기대값에 `"visibility"`를 넣고(`basic` 다음), `"removed element draws basic and diff only"`를 위 테스트로 바꾼다.

- [ ] **Step 2: 실패 확인**

Run: `cd tests/screen-spec/js && node --test props.test.mjs`
Expected: 칩이 없어 FAIL.

- [ ] **Step 3: 구현**

- `drawVisibility`:
  - 상태 목록: `ctx.removed`이면 `cmp.before.states`, 아니면 `(data.states || []).map(s => s.id)`.
  - 노출 값: `ctx.removed`이면 `cmp.before.visibility`, 아니면 `data.visibility`. `[상태][id]`가 `"shown"`·`"hidden"`이 아니면 미지정이다.
- 문서 `click` 처리기 맨 앞에서 `.ss-vis[data-state]`를 받아 `gotoState`를 부르고 `return`한다.

- [ ] **Step 4: 모양**

- `viewer.css`:
  - `.ss-vis-list { display: flex; flex-wrap: wrap; gap: var(--ss-space-xs); }`
  - `.ss-vis`:
    - 상자: `appearance: none; box-sizing: border-box; display: inline-flex; align-items: center; gap: var(--ss-space-xs); min-height: var(--ss-space-xl);`
    - 모양: `padding: 0 var(--ss-space-sm); border: 1px solid var(--ss-line); border-radius: var(--ss-radius-full); background: var(--ss-panel);`
    - 글자: `color: var(--ss-text); font: inherit; font-size: var(--ss-text-caption); line-height: var(--ss-leading-caption); cursor: pointer;`
  - `.ss-vis:hover`: `background: var(--ss-raise)`.
  - 노출 변형:
    - `.ss-vis.is-shown`: `border-color` `ok`, `color` `ok`.
    - `.ss-vis.is-hidden`: `color` `text-dim`.
    - `.ss-vis.is-unspecified`: `border-style: dashed; color` `text-dim`.
  - 지금 상태:
    - `.ss-vis.is-current`: `background` `primary-bg`.
    - `.ss-vis.is-current small`: `color` `primary`, `font-size` `caption`.
  - 속성 패널 칩 높이: `[data-panel-body="props"] .ss-chip`에 `box-sizing: border-box; display: inline-flex; align-items: center; min-height: var(--ss-space-xl);`.
- `DESIGN.md`:
  - 앞머리에 `vis`를 더한다: `backgroundColor {colors.panel}`, `textColor {colors.text}`, `typography {typography.caption}`, `rounded {rounded.full}`, `padding "0 {spacing.sm}"`.
  - 표에 `vis` 줄을 더한다. 노출 상태 섹션의 상태 칩이다. 테두리로 보임(`ok`)·숨김(`text-dim` 글자)·미지정(점선)을 나타내고, 지금 상태는 `primary-bg` 바탕과 `primary` "지금" 꼬리표다. 그 요소의 버전에 있는 상태만 보이고, 누르면 그 상태로 간다. 최소 높이 `xl`.
- `test_viewer_design.py`에 `test_props_targets_min_24px`를 더한다. `.ss-vis`와 `[data-panel-body="props"] .ss-chip` 규칙에 `min-height: var(--ss-space-xl)`이 있는지 본다.

- [ ] **Step 5: 통과 확인**

Run: `cd tests/screen-spec/js && npm test && cd ../../.. && python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py'`
Expected: PASS.

- [ ] **Step 6: 커밋**

```bash
git add plugins/screen-spec/renderer tests/screen-spec/js/props.test.mjs tests/screen-spec/test_viewer_design.py
git commit -m "feat: #78 노출 상태를 상태 칩 줄로"
```

### Task 3: 렌더러 버전, 스냅샷, 실제 렌더 확인

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.10.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt` (줄 `0.10.0 <sources_sha256()>`)
- Modify: `tests/screen-spec/test_render_data.py:53` (`"0.10.0"`)
- Modify: `tests/screen-spec/snapshots/**` (갱신)

- [ ] **Step 1: 버전을 올리고 해시 줄을 더한다**

해시는 `python3 -c "import sys; sys.path.insert(0,'tests/screen-spec'); import test_renderer_version as t; print(t.sources_sha256())"`로 얻는다(버전을 올린 뒤에 잰다).

- [ ] **Step 2: 스냅샷 갱신**

Run: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py'`와 `-p 'test_render_elements.py'`. `git diff --stat tests/screen-spec/snapshots`로 바뀐 것이 인라인 CSS·JS와 버전 표시뿐인지 본다.

- [ ] **Step 3: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec && (cd tests/screen-spec/js && npm test)`
Expected: 모두 PASS.

- [ ] **Step 4: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/__init__.py tests/screen-spec/renderer-versions.txt tests/screen-spec/test_render_data.py tests/screen-spec/snapshots
git commit -m "test: #78 렌더러 버전 0.10.0과 스냅샷"
```

- [ ] **Step 5: 헤드리스 Chrome과 디자인 검토**

- `render_fixtures.py`로 만든 `inspect.html`·`list.html`·`removed.html`·`first.html`을 헤드리스 Chrome(1440×900, 1000×800)으로 찍는다.
  - 화면 선택
  - `retry-button`
  - `brand-area`
  - 비교 모드 `logo`
  - 삭제된 `status-message`
  - 좁은 창에서 패널을 연 상태
- `impeccable`·`antislop-ui`로 속성 패널을 검토한다.
- 지적은 고치거나 PR 본문 "Deferred items"에 이유와 함께 남긴다. 고친 것은 커밋한다. 렌더러 원본을 다시 고치면 Step 1의 해시 줄을 같은 버전으로 다시 잰다. 아직 머지 전이라 0.10.0 줄을 바꾼다.
