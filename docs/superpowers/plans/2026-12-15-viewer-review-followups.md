# 화면 뷰어 리뷰 지적 정리 (#76) 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** #76의 지적을 항목마다 고치거나 닫고, viewer.js를 jsdom 위에서 돌리는 테스트 기반을 들인다.

**Architecture:** 디자인 테스트(`test_viewer_design.py`)를 먼저 단단하게 하고(파서, 선언 분리, 이름 색, 컴포넌트 값), 그 다음 JS 테스트 기반(`tests/screen-spec/js/`, jsdom + `node --test`, CI 작업 `js`)을 들인다. 그 위에서 렌더러 동작(패널, Space, 해시)과 화면(캔버스 바닥 줄, `text-dim`)을 테스트 먼저 고친다.

**Tech Stack:** Python 3.10+ `unittest`, 바닐라 JS(ES5 스타일, 빌드 없음), Node LTS `node:test`, `jsdom`, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-15-viewer-review-followups-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 같은 입력이면 바이트까지 같은 출력.
- 렌더러 원본(`renderer/assets/*`, `scripts/screen_spec/render/*.py` 등 `test_renderer_version.renderer_sources()`)을 고치면 `RENDERER_VERSION` 0.6.0 → 0.7.0, `tests/screen-spec/renderer-versions.txt` 끝에 `0.7.0 <해시>`. 0.7.0으로 올린 뒤 원본을 또 고치면 같은 줄의 해시만 바꾼다(PR 안에서 0.7.0은 아직 배포 전이다). `test_render_data.test_constants`의 `"0.6.0"`도 같이 바꾼다.
- 토큰을 바꾸거나 컴포넌트를 더하면 `plugins/screen-spec/renderer/DESIGN.md` 앞머리와 `viewer.css` `:root`를 같이 바꾼다.
- `:root` 밖 CSS에서 색·글자 크기·모서리·여백 원값 금지(와이어프레임 규칙 예외는 지금 그대로).
- 화면 모델 형식, `model/diff.py`, `compare.py`, `raw/`는 바꾸지 않는다.
- JS 테스트 의존성은 `tests/screen-spec/js/` 밖에 두지 않는다. `plugins/screen-spec/` 아래에 `package.json`이 생기면 안 된다.
- `viewer.js` 금지어(`innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `localStorage`, `fetch(`)는 그대로 금지.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 전체 Python 테스트: `python3 -m unittest discover -s tests/screen-spec`. JS 테스트: `cd tests/screen-spec/js && npm test`.

## Review Focus

- 패널이 열린 채 상단 막대의 체크 상자·모드 탭·기기 선택을 누르면 평소처럼 동작하고 패널은 열린 채다. → Task 4 `panels.test.mjs` "top bar click keeps panels"
- 패널을 연 채 창을 넓혔다 다시 좁히면 패널은 닫혀 있고 `aria-expanded="false"`다. → Task 4 "widen closes panels"
- 패널이 닫힌 상태의 Esc는 지금처럼 화면 선택으로 돌아간다(선택 해제). → Task 4 "esc without panels selects screen"
- 해시가 없는 첫 진입은 주소창을 바꾸지 않는다(`location.hash === ""`). → Task 5 "no hash stays empty"
- 바닥 줄에서 확대 버튼이 지금처럼 배율을 바꾼다(`output` 글자 110%). → Task 6 "zoom buttons in canvasbar"

---

### Task 1: CSS 파서, 선언 분리, 이름 색 금지

**Files:**
- Modify: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Produces: `css_rules(text) -> list[tuple[str, str]]`(허용 밖 `@` 규칙이면 `ValueError`), `declarations(body) -> list[tuple[str, str]]`, `AT_RULES = {"@media": "expand", "@keyframes": "frames"}`, `NAMED_COLORS: frozenset[str]`(CSS 이름 색 148개, 소문자), `COLOR_PROPS`. Task 2가 `declarations`와 `css_rules`를 쓴다.

- [ ] **Step 1: 실패하는 테스트 작성** — 새 클래스 `CssParserTest`:
  - `test_media_expanded`: `css_rules("@media (x) { .a { color: red; } } .b { c: d; }") == [(".a", "color: red;"), (".b", "c: d;")]`
  - `test_keyframes_expanded`: `css_rules("@keyframes spin { from { opacity: 0; } 50% { opacity: 1; } }") == [("@keyframes spin from", "opacity: 0;"), ("@keyframes spin 50%", "opacity: 1;")]`
  - `test_unknown_at_rule_fails`: `@supports (x) { .a { b: c; } }`, `@import "x.css"; .a { b: c; }`, `@charset "utf-8"; .a {}`, `@media (x) { @supports (y) { .a {} } }` 각각 `assertRaises(ValueError)`.
  - `test_unbalanced_fails`: `"@media (x) { .a { b: c; }"` → `ValueError`.
  - `test_declarations_respect_quotes_and_parens`: `declarations('content: "a:b;c"; background: url(data:x;y); color: var(--ss-text)') == [("content", '"a:b;c"'), ("background", "url(data:x;y)"), ("color", "var(--ss-text)")]`
  - `test_named_color_detected`: 도우미 `named_colors_in(sel, body)`가 `".a", "color: white"` → `["white"]`, `"border: 1px solid Black"` → `["black"]`, `'content: "white"'` → `[]`, `"color: currentColor; background: transparent"` → `[]`, `"color: var(--ss-text)"` → `[]`.
  - `ViewerCssTest.test_no_named_colors`: 모든 규칙(`:root` 제외)에서 `named_colors_in`이 빈 목록.
- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v` → 새 테스트들 FAIL/ERROR(`named_colors_in` 없음, `@supports`가 예외 없이 지나감).
- [ ] **Step 3: 구현** — `css_rules`: 블록 앞 머리가 `@`로 시작하면 첫 낱말을 `AT_RULES`에서 찾는다. 없으면 `ValueError(머리)`. `expand`는 안쪽을 재귀로 펼치되 안쪽에 `@`가 있으면 `ValueError`. `frames`는 안쪽 블록마다 선택자 `"@keyframes <이름> <블록 머리>"`. 블록 밖에 남은 `@…;` 문(`{` 앞 머리에 `;`가 있음)도 `ValueError`. 짝 안 맞는 괄호는 `ValueError`. `declarations`: 따옴표(`"`, `'`)와 괄호 깊이를 따라 최상위 `;`로 나누고, 각 조각을 첫 최상위 `:`에서 나눈다. `named_colors_in`: 이름이 `COLOR_PROPS`(설계 7절 목록, `border-*`·`outline-*`·`column-rule*`는 접두어)인 선언에서 따옴표 문자열과 `var(--ss-…)`를 지우고 `[a-z]+` 낱말 중 `NAMED_COLORS`에 있는 것. 허용어(`transparent`, `currentcolor`, `inherit`, `initial`, `unset`, `none`)는 `NAMED_COLORS`에 없으므로 따로 처리할 것 없음.
- [ ] **Step 4: 통과 확인** — 같은 명령 → 전부 PASS(지금 `viewer.css`는 이름 색이 없다).
- [ ] **Step 5: 커밋** — `git commit -m "test: #76 CSS 파서가 모르는 @ 규칙에서 실패하고 이름 색을 막기" -- tests/screen-spec/test_viewer_design.py`

### Task 2: DESIGN.md 컴포넌트 값을 CSS와 맞추기

**Files:**
- Modify: `tests/screen-spec/test_viewer_design.py`, `plugins/screen-spec/renderer/DESIGN.md`

**Interfaces:**
- Consumes: Task 1의 `css_rules`, `declarations`.
- Produces: `component_rule(key) -> str`(선언 본문), `padding_refs(css_value) -> str`. Task 6이 `canvasbar` 컴포넌트를 더할 때 이 테스트를 받는다.

- [ ] **Step 1: 실패하는 테스트 작성**
  - `test_component_values_are_refs` 넓히기: `padding`은 `^(0|\{spacing\.[\w-]+\})( (0|\{spacing\.[\w-]+\})){0,3}$`, 나머지 속성은 지금처럼 단일 참조. 참조 키는 앞머리에 있어야 한다.
  - `test_component_rule_lookup`: `component_rule("mode")`가 `.ss-mode, .ss-right .ss-tab` 규칙 본문, `component_rule("panel")`이 `.ss-left .ss-panel` 규칙 본문. 규칙 찾기: 쉼표로 나눈 선택자 하나가 정규식 `\.ss-<키>$`로 끝나는 첫 규칙. 없으면 실패.
  - `test_components_match_css`: 컴포넌트마다 `backgroundColor`→`background`/`background-color` == `var(--ss-<색>)`, `textColor`→`color` == `var(--ss-<색>)`, `typography`→`font-size` == `var(--ss-text-<스타일>)`, `rounded`→`border-radius` == `var(--ss-radius-<키>)`, `padding`→ `padding_refs(css padding)` == 앞머리 값. `padding_refs`는 `var(--ss-space-xs)`→`{spacing.xs}`, `0`→`0`. 컴포넌트에 없는 속성은 보지 않는다. 실패 메시지에 `컴포넌트.속성`과 CSS 값을 넣는다.
- [ ] **Step 2: 실패 확인** — 같은 명령. `test_components_match_css`가 불일치(예: `mode.padding`, `tool.backgroundColor`, `chip.padding`)로 FAIL.
- [ ] **Step 3: `DESIGN.md` 앞머리를 CSS에 맞춘다** — CSS는 바꾸지 않는다. 테스트가 알려 주는 컴포넌트 값을 하나씩 고친다(값이 없는 CSS 선언이면 키를 지운다. 예: `tool.backgroundColor`). Components 본문 표 위에 한 줄: "앞머리 `components` 값은 각 `.ss-<키>` 기본 규칙의 선언과 같다. `padding`은 CSS 줄임 표기 순서 그대로 참조를 늘어놓는다. `test_viewer_design.py`가 맞춰 본다."
- [ ] **Step 4: 통과 확인** — 같은 명령 → PASS. `DESIGN.md`는 렌더러 입력이 아니므로 `RENDERER_VERSION`은 그대로(`test_renderer_version` PASS).
- [ ] **Step 5: 커밋** — `docs: #76 DESIGN.md 컴포넌트 값을 viewer.css와 맞추고 테스트로 지키기`

### Task 3: JS 테스트 기반 (jsdom + node --test, CI)

**Files:**
- Create: `tests/screen-spec/js/package.json`, `tests/screen-spec/js/package-lock.json`, `tests/screen-spec/js/render_fixtures.py`, `tests/screen-spec/js/harness.mjs`, `tests/screen-spec/js/cells.test.mjs`, `tests/screen-spec/js/.gitignore`(`node_modules/`)
- Modify: `.github/workflows/screen-spec.yml`

**Interfaces:**
- Produces:
  - `render_fixtures.py <출력 폴더>`: 파일 `inspect.html`(`second_input()`, 비교 가능), `first.html`(첫 버전, 비교 불가), `missing.html`(`test_missing_cell_starts_hidden`과 같은 입력: 직전 버전에만 `empty` 상태가 있음), `diff.html`(비교 전용 페이지, `screen-spec diff` CLI를 `lintcase.make_repo` 저장소에 돌려 나온 `.diff.html`을 복사)을 쓴다. 기존 도우미(`lintcase`, `test_render_data.collect`, `test_render_html.second_input`)를 import해서 쓴다.
  - `harness.mjs`:
    - `fixtures(): Promise<Record<name, path>>` — 한 번만 `python3 render_fixtures.py <임시 폴더>` 실행(`node:child_process` `execFileSync`), 결과 캐시.
    - `open(name, { hash = "", narrow = false, hover = false } = {}): Promise<{ window, document, body, setNarrow(bool), click(el), key(k) }>` — `new JSDOM(html, { runScripts: "dangerously", url: "file:///fixture/" + name + (hash ? "#" + hash : "") , beforeParse(w) { …대역… } })`. 대역: `w.matchMedia`(조건 `(max-width: 1099px)`이면 `narrow`를 따르고 `setNarrow`가 `change` 이벤트를 보냄), `w.Element.prototype.scrollIntoView = () => {}`. `hover: true`면 스크립트 실행 뒤 `.ss-stage`의 `matches(":hover")`가 `true`를 돌려주게 덮는다(다른 선택자는 원래 `matches`).
    - `click(el)`: `MouseEvent("click", { bubbles: true, cancelable: true })`. `key(k)`: `document`에 `KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true })`, Space면 keyup도.
  - `package.json`: `{"private": true, "type": "module", "scripts": {"test": "node --test"}, "devDependencies": {"jsdom": "<정확한 버전, ^ 없이>"}, "engines": {"node": ">=22"}}`.

- [ ] **Step 1: 실패하는 테스트 작성** — `cells.test.mjs`:
  - "inspect shows only after row cells": `open("inspect.html")` → before 행 `hidden === true`, after 행 칸 중 `is-missing` 아닌 칸 4개가 모두 `!hidden`.
  - "compare shows both rows": `open("inspect.html", { hash: "compare/default" })` → 두 행 `!hidden`, `body.classList.contains("is-compare")`.
  - "missing cell visible only in compare": `missing.html` 검사 모드에서 `.ss-cell.is-missing[data-state="empty"]` `hidden`, `#compare/empty`에서 `!hidden`이고 `is-current`.
  - "panels button toggles": `#ss-panels` 클릭 → `body.is-panels-open`, `aria-expanded="true"`, 다시 클릭 → 둘 다 원래대로.
  - "first version has no before row": `first.html`에 `.ss-row[data-row="before"]` 없음.
- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec/js && npm install jsdom@<버전> --save-exact --save-dev && npm test` → harness/fixtures가 없어 FAIL.
- [ ] **Step 3: `render_fixtures.py`, `harness.mjs` 구현** — 시간·임시 경로가 HTML에 들어가지 않는지 확인(결정성은 Python 테스트가 이미 본다).
- [ ] **Step 4: 통과 확인** — `npm test` → 5개 PASS. `python3 -m unittest discover -s tests/screen-spec` → 그대로 PASS(Node 없이 돈다). `git status`에 `node_modules`가 없다.
- [ ] **Step 5: CI 작업 추가** — `screen-spec.yml`에 작업 `js`: `runs-on: ubuntu-latest`, `actions/checkout`(기존과 같은 해시), `actions/setup-python`(같은 해시, `python-version: "3.13"`), `actions/setup-node`(최신 릴리스 커밋 해시 고정, 주석에 태그, `node-version: "22"`, `cache: npm`, `cache-dependency-path: tests/screen-spec/js/package-lock.json`), `npm ci`, `npm test`, 둘 다 `working-directory: tests/screen-spec/js`. 기존 `test` 작업은 손대지 않는다. YAML 문법은 `python3 -c "import yaml…"` 대신 `gh` 없이 눈으로, 또는 `actionlint`가 있으면 그것으로 본다.
- [ ] **Step 6: 커밋** — `test: #76 viewer.js를 jsdom에서 돌리는 테스트 기반과 CI 작업 추가`

### Task 4: 좁은 창 패널 (창 넓힘, Esc, 캔버스 클릭)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`, `plugins/screen-spec/scripts/screen_spec/render/__init__.py`(`RENDERER_VERSION = "0.7.0"`), `tests/screen-spec/renderer-versions.txt`, `tests/screen-spec/test_render_data.py`(`"0.7.0"`), `tests/screen-spec/test_render_html.py`(`test_js_panels_toggle` 범위 조정이 필요하면)
- Create: `tests/screen-spec/js/panels.test.mjs`

**Interfaces:**
- Consumes: Task 3 `open`, `click`, `key`, `setNarrow`.
- Produces: `viewer.js` 안 `closePanels(focusButton: boolean)`, `panelsOpen(): boolean`. 이후 태스크는 쓰지 않는다.

- [ ] **Step 1: 실패하는 테스트 작성** — `panels.test.mjs`(모두 `narrow: true`로 열고 패널 버튼으로 연 상태에서 시작):
  - "widen closes panels": `setNarrow(false)` → `is-panels-open` 없음, `aria-expanded="false"`. 이어서 `setNarrow(true)` → 여전히 닫힘.
  - "esc closes panels first": 레이어 줄 하나를 눌러 선택 → Esc → 패널 닫힘, 선택(`.ss-layer.is-selected`의 `data-el`)은 그대로, `document.activeElement.id === "ss-panels"`. 한 번 더 Esc → 화면 선택(`.ss-layer.is-screen.is-selected`).
  - "esc without panels selects screen": 패널을 열지 않고 요소 선택 → Esc → 화면 선택.
  - "canvas click closes panels and does nothing else": 현재 상태가 `default`일 때 `loading` 칸의 이름표 클릭 → 패널 닫힘, 해시·현재 칸(`is-current`)은 그대로 `default`. 칩(`.ss-chipbar .ss-tab[data-state="loading"]`) 클릭도 같음.
  - "top bar click keeps panels": `#ss-pin` 클릭 → `body.show-ids`가 켜지고 패널은 열린 채. 모드 탭 `[data-mode="compare"]` 클릭 → 비교 모드가 되고 패널은 열린 채.
  - "click inside panel keeps panels": 레이어 줄 클릭 → 선택되고 패널은 열린 채.
- [ ] **Step 2: 실패 확인** — `npm test` → 새 테스트 FAIL.
- [ ] **Step 3: 구현** — `viewer.js`:
  - `var narrowMq = window.matchMedia ? window.matchMedia("(max-width: 1099px)") : null;` `change`에서 `!e.matches`면 `closePanels(false)`. `resize` 리스너는 건드리지 않는다.
  - Esc 처리(키보드 keydown): `panelsOpen()`이면 `closePanels(true)` 하고 끝, 아니면 `select(null)`.
  - `document.addEventListener("click", …, true)`(캡처): `panelsOpen()`이고 대상이 `.ss-center` 안이면 `closePanels(false)`, `stopPropagation()`, `preventDefault()`. 패널 버튼·패널 안·상단 막대는 그대로 통과.
  - `closePanels(focusButton)`: `is-panels-open` 제거, `aria-expanded="false"`, `focusButton`이면 `panelsBtn.focus()`.
  - `RENDERER_VERSION` 0.7.0, `renderer-versions.txt`에 `0.7.0 <해시>`(해시는 `test_record_is_current` 실패 메시지에 나온다), `test_constants` 갱신.
- [ ] **Step 4: 통과 확인** — `npm test` PASS, `python3 -m unittest discover -s tests/screen-spec` PASS.
- [ ] **Step 5: 커밋** — `fix: #76 좁은 창 패널을 창 넓힘·Esc·캔버스 클릭으로 닫기`

### Task 5: Space 첫 동작, 검사 모드 해시, `old_kind`

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`, `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py`, `tests/screen-spec/test_render_html.py`(`test_space_only_over_stage`), `tests/screen-spec/renderer-versions.txt`(0.7.0 해시 갱신)
- Create: `tests/screen-spec/js/hash.test.mjs`, `tests/screen-spec/js/space.test.mjs`

**Interfaces:**
- Consumes: Task 3 `open(name, { hash, hover })`, `key`.

- [ ] **Step 1: 실패하는 테스트 작성**
  - `space.test.mjs` "space pans without moving first": `open("inspect.html", { hover: true })` → `key(" ")` keydown 직후 `body.classList.contains("is-space")`(keydown만 보내는 변형을 harness에 두거나 keydown 뒤 바로 검사). `hover: false`면 `is-space`가 생기지 않고 기본 동작이 막히지 않음(`defaultPrevented === false`).
  - `hash.test.mjs`:
    - "back to inspect normalizes hash": `missing.html`, `hash: "compare/empty"` → 검사 탭(`.ss-mode[data-mode="inspect"]`) 클릭 → `hashchange`를 기다린 뒤(`await new Promise(r => setTimeout(r, 0))`) `location.hash === "#" + 기본 상태`.
    - "unknown state hash normalized": `hash: "nope"` → `location.hash === "#default"`.
    - "no hash stays empty": 해시 없이 열기 → `location.hash === ""`.
    - "diff page keeps hash": `diff.html`, `hash: "nope"` → `location.hash === "#nope"`.
  - `test_render_html.test_space_only_over_stage`를 바꾼다: 가드에 `stage.matches(":hover")`가 있고, `overStage`와 `pointerenter`가 소스에 없다.
  - `test_render_html`에 `test_compare_center_no_unused_kind`: `html_viewer.py` 소스에 `old_kind`가 없다.
- [ ] **Step 2: 실패 확인** — `npm test`, Python 테스트 → 새 테스트 FAIL.
- [ ] **Step 3: 구현**
  - Space keydown 가드: `if (!stage || !stage.matches(":hover")) { return; }`. `overStage` 변수와 `pointerenter`·`pointerleave` 리스너 삭제.
  - `applyHash` 끝: `if (!cmpOnly && location.hash) { var want = hashFor(mode, current); if (location.hash.replace(/^#/, "") !== want && window.history && history.replaceState) { history.replaceState(null, "", "#" + want); } }`. 인코딩: 지금 `readHash`가 `decodeURIComponent`를 쓰므로 비교는 디코딩한 값끼리, 쓸 때는 `encodeURIComponent`(상태 ID에 `/`가 없어 `compare/` 접두는 그대로 붙인다).
  - `compare_center`: `old_kind` 줄 삭제, 그 자리에 주석 "종류 라벨은 _columns의 것(지금 버전에 있으면 지금 버전 것)을 두 행이 같이 쓴다".
  - `renderer-versions.txt`의 0.7.0 해시 갱신.
- [ ] **Step 4: 통과 확인** — `npm test`, Python 전체 PASS. 스냅샷 테스트(`compare/before-row.html`)가 그대로 PASS(출력 바이트 변화 없음).
- [ ] **Step 5: 커밋** — `fix: #76 Space 이동 첫 동작, 검사 모드 복귀 해시, 쓰지 않는 old_kind`

### Task 6: 캔버스 바닥 줄과 `text-dim` 대비

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py`(`_center`), `plugins/screen-spec/renderer/assets/viewer.css`, `plugins/screen-spec/renderer/DESIGN.md`, `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_html.py`, `tests/screen-spec/renderer-versions.txt`, 바뀌는 스냅샷(`tests/screen-spec/snapshots/compare/*.html`에 바닥 줄이 들어 있으면)
- Create: `tests/screen-spec/js/canvasbar.test.mjs`

**Interfaces:**
- Consumes: Task 2 `test_components_match_css`(새 `canvasbar` 컴포넌트도 받는다).

- [ ] **Step 1: 실패하는 테스트 작성**
  - `test_render_html`: `test_canvasbar_markup` — 출력에 `'<div class="ss-canvasbar"><p class="ss-help">클릭 선택 · ⌘/Ctrl+휠 확대 · ↑↓ 레이어 이동 · Esc 화면 선택</p><div class="ss-zoom">'`가 있고, 순서가 `class="ss-stage"` < `class="ss-canvasbar"` < `data-slot="center-bottom"`. `test_no_bare_buttons`의 꼬리 기준을 `<div class="ss-canvasbar">`로 바꾼다.
  - `test_viewer_design`:
    - `test_canvasbar_not_floating`: `.ss-zoom`, `.ss-help` 규칙에 `position: absolute`가 없다. `.ss-canvasbar`에 `display: flex`, `border-top: 1px solid var(--ss-line)`. `.ss-help`에 `text-overflow: ellipsis`, `white-space: nowrap`, `overflow: hidden`, `min-width: 0`.
    - `test_contrast_aa` 쌍에 `("text-dim", "raise")` 추가, 새 `test_dim_on_selected`: `contrast(text-dim, blend(primary-bg, panel)) >= 4.5`.
    - `test_spec_values`에 `v["--ss-text-dim"] == "#a6a6a6"`.
  - `canvasbar.test.mjs` "zoom buttons in canvasbar": `[data-zoom="in"]` 클릭 → `.ss-zoom output` 글자가 클릭 전 값 + 10%.
- [ ] **Step 2: 실패 확인** — Python·`npm test` 새 테스트 FAIL.
- [ ] **Step 3: 구현**
  - `_center`: `zoom`과 `ss-help`를 `<div class="ss-canvasbar">` 하나로 감싸 `.ss-stage` 다음에 둔다(help 먼저, zoom 다음). 다른 마크업은 그대로.
  - `viewer.css`: `.ss-canvasbar { flex: none; display: flex; align-items: center; gap: var(--ss-space-md); padding: var(--ss-space-xs) var(--ss-space-md); background: var(--ss-bg); border-top: 1px solid var(--ss-line); }`. `.ss-zoom`에서 `position`·`right`·`bottom`·`z-index` 제거, `margin-left: auto` 대신 `flex: none`(help가 `flex: 1`로 남은 폭을 갖는다). `.ss-help`에서 `position`·`left`·`bottom`·`z-index`·`background`·`border-radius`·`padding` 제거, `flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;` 추가. `:root`의 `--ss-text-dim: #a6a6a6`.
  - `DESIGN.md`: `colors.text-dim: "#a6a6a6"`. `components.canvasbar`(`backgroundColor: "{colors.bg}"`, `padding: "{spacing.xs} {spacing.md}"`) 추가, Components 표에 `canvasbar` 줄("캔버스 아래 바닥 줄. 왼쪽 안내 문장(한 줄, 넘치면 말줄임), 오른쪽 확대 막대"), `zoom` 줄을 "캔버스 바닥 줄 오른쪽", Layout에 바닥 줄 한 줄, Colors에 "`text-dim`은 `raise`와 선택 바탕 위에서도 AA"를 적는다.
  - 스냅샷이 바닥 줄을 담고 있으면 갱신 방법(기존 스냅샷 테스트의 안내대로)으로 다시 쓴다. `renderer-versions.txt` 0.7.0 해시 갱신.
- [ ] **Step 4: 통과 확인** — Python 전체, `npm test` PASS.
- [ ] **Step 5: 커밋** — `fix: #76 확대 막대와 안내 문장을 캔버스 바닥 줄로 옮기고 보조 글자 대비 올리기`

### Task 7: 화면 검토와 마무리 확인

**Files:**
- Modify: 검토에서 나온 지적이 있으면 해당 파일(렌더러를 고치면 0.7.0 해시 갱신)

- [ ] **Step 1: 헤드리스 Chrome 확인** — 예시 저장소로 렌더한 검사·비교 페이지를 1440px, 1000px, 600px에서 연다. 확인: 바닥 줄이 가로 스크롤바·서로와 겹치지 않음, 600px에서 안내 문장 말줄임, 1000px에서 패널 열기 → 캔버스 클릭으로 닫힘 → 1440px로 넓혔다 1000px로 좁혀도 닫힘, 끌 여유·맞춤이 #82와 같음(맞춤 가로 가운데, 세로 맨 위).
- [ ] **Step 2: 디자인 스킬 검토** — `.claude/skills/impeccable/scripts/impeccable detect`를 렌더한 HTML에 돌리고, `antislop-ui` 체크리스트로 바닥 줄·대비를 본다. 기존 결정(11px 캡션)과 #79 범위(프레임 안 여백) 지적은 넘긴다고 적는다.
- [ ] **Step 3: 전체 확인** — 중복 `[hidden]` 항목은 `test_no_redundant_hidden_rules` PASS로 닫는다. `python3 -m unittest discover -s tests/screen-spec`, `cd tests/screen-spec/js && npm ci && npm test` 모두 PASS. `git status` 깨끗, `node_modules` 커밋 없음.
- [ ] **Step 4: 커밋(지적을 고쳤을 때만)** — `fix: #76 화면 검토 지적 반영`
