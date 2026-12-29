# 화면 목록 index.html 스타일 (#71) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `screen-spec render`의 화면 목록을 앱마다 제목과 표(ID · 화면 · 버전), 현행 칩과 "전체 N" 버전 메뉴, 끌어서 바꾸는 열 폭으로 그린다.

**Architecture:** `html_viewer.render_index`가 표 마크업을 내고 `viewer.css`에 목록 규칙을, 새 자산 `renderer/assets/index.js`(목록 페이지 전용)에 열 폭 조절과 메뉴 닫기를 둔다. `DESIGN.md`에 컴포넌트 `index-row`, `menu`를 더한다.

**Tech Stack:** Python 3 표준 라이브러리, 인라인 CSS·JS, unittest, node:test + jsdom 31.3.0.

**Spec:** `docs/superpowers/specs/2026-12-15-index-page-style-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. CSP는 그대로.
- 같은 입력이면 바이트까지 같은 출력. 손잡이와 열 폭은 스크립트가 만들고 출력 HTML에 없다.
- `IndexEntry`, `render_cmd._index_entries`, 링크 값(`quote(e.href, safe="/")`를 `esc`)은 바꾸지 않는다. 화면 모델 형식과 `raw/`도.
- `RENDERER_VERSION` `0.8.0` → `0.9.0`, `tests/screen-spec/renderer-versions.txt` 끝에 `0.9.0 <해시>` 한 줄. 지난 줄은 고치지 않는다.
- `viewer.css`: `:root` 밖 색은 `var(--ss-…)`만, 이름 색 금지, `font-size`·`border-radius`·`padding`·`margin`·`gap`은 `var(--ss-…)`나 `0`만, 1·2px는 선 두께만, `@` 규칙은 `@media`·`@keyframes`만, `wire-*` 토큰은 와이어프레임 안에서만, 그림자·그러데이션 없음.
- 토큰은 더하거나 바꾸지 않는다. 컴포넌트 앞머리 값은 토큰 참조만이고 `.ss-<키>` 기본 규칙 선언과 같다.
- 열 폭은 저장하지 않는다(`localStorage` 없음. `external_refs`가 `localStorage`를 금지한다).
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

- 앱·화면 이름·버전에 `<`, `&`, `"`가 들어간 입력 → 새 마크업의 모든 자리에서 이스케이프된다(Task 1 `test_index_escapes`).
- 아주 긴 화면 이름(공백 없는 60자) → 칸 안에서 줄을 바꾸고 표가 넘치지 않는다(Task 2 `test_index_long_names_wrap`, Task 5 눈 확인).
- 마지막 줄의 메뉴를 연다 → 목록이 표 감싸개에 잘리지 않는다(감싸개에 `overflow` 없음: Task 2 `test_index_table_wrap_not_clipping`).
- 창을 최소 폭 합보다 좁게 줄인다 → 스크립트 오류 없이 최소 폭에서 멈춘다(Task 3 `resize below minimum keeps minimums`).
- 메뉴 안 링크를 누른다 → 바깥 클릭 닫기가 링크 이동을 막지 않는다(Task 3 `click inside menu does not close or prevent`).

---

### Task 1: 목록 마크업 (`render_index`)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`render_index`, 새 도우미)
- Create: `plugins/screen-spec/renderer/assets/index.js` (이 태스크에서는 빈 IIFE `(function () {\n  "use strict";\n})();` 한 덩이. Task 3이 채운다)
- Test: `tests/screen-spec/test_render_html.py` (`RenderIndexTest`), `tests/screen-spec/test_render_cmd.py` (목록 단언)

**Interfaces:**
- Produces: 설계 "마크업" 절의 클래스·구조 그대로. Task 2·3이 쓰는 이름: `body.ss-index`, `h1.ss-index-title`, `section.ss-app-group > h2`, `div.ss-index-table > table`, `col.is-id`·`col.is-name`·`col.is-versions`, `tr.ss-index-row`, `td.ss-index-id`, `div.ss-index-versions`, `a.ss-chip.is-current > b`, `span.ss-chip.is-dim`, `span.ss-index-none`, `details.ss-menu > summary`, `ul.ss-menu-list > li(.is-current|.is-dim)`, `p.ss-index-empty`. 페이지 끝 `<script>` + `_asset("index.js")` + `</script>` 하나.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`RenderIndexTest`의 기존 `test_index`, `test_index_groups`를 아래로 바꾼다. 도우미 `E = IndexEntry`.

```python
ENTRIES = [E("sample", "A-001", "스플래시", "v0.0.1", None, False),
           E("sample", "A-001", "스플래시", "v0.1.0", "sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html", True),
           E("sample", "A-002", "로그인", "v0.1.0", "sample/a2-010.html", False),
           E("sample", "A-002", "로그인", "v0.2.0", "sample/a2-020.html", True),
           E("sample", "A-002", "로그인", "v0.2.1", "sample/a2-021.html", False),
           E("admin", "B-001", "대시보드", "v1.0.0", "admin/b1.html", False)]

def test_index_head_and_script(self):      # HEAD_START, CSP 1개, renderer meta, schema meta 없음, </html>\n 끝
    out = render_index(ENTRIES)            # <script> 정확히 1개, "ss-data" 없음, external_refs(out) == []
def test_index_tables_per_app(self):       # section·table·thead 각 2개, thead 글 "ID","화면","버전"(th scope="col"), tr.ss-index-row 3개
def test_index_current_chip(self):         # A-002 줄에 '<a class="ss-chip is-current" href="sample/a2-020.html">v0.2.0 <b>현행</b></a>'
def test_index_menu_order_and_count(self): # A-002 메뉴 summary "전체 3", ss-menu-list 안 버전 순서 [v0.2.1, v0.2.0, v0.1.0], v0.2.0 li.is-current에 <em>현행</em>
def test_index_failed_version(self):       # A-001 메뉴의 v0.0.1은 li.is-dim, <a> 없음, "그리지 못함"
def test_index_single_version_no_menu(self):  # B-001 줄: ss-menu 없음, '<a class="ss-chip" href="admin/b1.html">v1.0.0</a>'
def test_index_no_current(self):           # 현행 없는 2버전 화면 → '<span class="ss-index-none">현행 없음</span>' + 메뉴
def test_index_failed_current(self):       # current이고 href None 하나뿐 → '<span class="ss-chip is-current is-dim">v0.0.1 <b>현행</b> 그리지 못함</span>'
def test_index_two_currents(self):         # current 둘 → 칩은 뒤엣것, 메뉴 li.is-current 2개
def test_index_href_unchanged(self):       # 기존 단언 그대로: 'href="sample/A-001_%EC%8A%A4%ED%94%8C%EB%9E%98%EC%8B%9C/A-001-%EC%8A%A4'
def test_index_escapes(self):              # app 'a<b', name 'x&"y', version 'v<1>' → 원문 '<b'·'x&"'·'v<1>' 없음, '&lt;' '&amp;' 있음
def test_index_empty(self):                # render_index([]) → h1 1개, '<p class="ss-index-empty">그린 화면이 없다.</p>', <table 없음
def test_index_deterministic(self):        # render_index(ENTRIES) 두 번이 같다
```

`test_render_cmd.py` 184~185줄 단언은 버전 링크가 하나 이상 있음을 보도록 바꾼다: `self.assertIn("v0.0.1</a>", index)`와 `self.assertIn("v0.1.0", index)` 그리고 `index.count('class="ss-index-row"') == 1`.

- [ ] **Step 2: 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -k Index -v`
Expected: 새 테스트 FAIL(`ss-index-row` 없음 등).

- [ ] **Step 3: 구현한다**

`render_index(entries) -> str`의 시그니처는 그대로. 입력 순서대로 `(app)` → `(screen_id, screen_name)`으로 묶어 화면마다 항목 목록을 만든 뒤 `_index_row(items) -> str`(한 `tr`), `_version_cell(items) -> str`, `_menu(items) -> str`, `_chip(entry, current: bool) -> str`로 나눈다. 규칙은 설계 "마크업" 절 그대로: 현행 칩은 `current`인 마지막 항목, 메뉴는 항목 2개 이상일 때만, 메뉴 항목은 입력 역순, 현행 없고 2개 이상이면 `현행 없음`. 줄바꿈은 지금처럼 `"\n".join(parts)`. `<body class="ss-index">` 다음 `<h1 class="ss-index-title">화면 목록</h1>`, 끝에 `"<script>", _asset("index.js") + "</script>"`. 빈 입력이면 표 대신 `<p class="ss-index-empty">그린 화면이 없다.</p>`.

- [ ] **Step 4: 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v && python3 -m unittest discover -s tests/screen-spec -p 'test_render_cmd.py' -v`
Expected: 모두 PASS. (`test_renderer_version`은 Task 4까지 FAIL이어도 된다.)

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/html_viewer.py plugins/screen-spec/renderer/assets/index.js tests/screen-spec/test_render_html.py tests/screen-spec/test_render_cmd.py
git commit -m "feat: #71 화면 목록을 앱마다 표와 버전 메뉴로 그리기"
```

### Task 2: 목록 모양 (`viewer.css`, `DESIGN.md`)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` ("목록 페이지" 절을 바꾼다. `.ss-chip` 변형 두 줄 더함)
- Modify: `plugins/screen-spec/renderer/DESIGN.md`
- Test: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Consumes: Task 1 클래스.
- Produces: Task 3이 쓰는 `.ss-index-grip`(`is-active`), `body.is-resizing`, `.ss-index-table { position: relative }`.

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`ViewerCssTest`에)

```python
def test_index_components_in_design(self):     # front_matter()["components"]에 "index-row", "menu"
    # index-row == {"textColor": "{colors.text}", "typography": "{typography.body}"}
    # menu == {"textColor": "{colors.text}", "typography": "{typography.caption}"}
def test_index_table_fixed(self):              # rules[".ss-index-table table"]에 "table-layout: fixed", "width: 100%"
    # rules[".ss-index-table col.is-id"]에 "width: 6em", rules[".ss-index-table col.is-name"]에 "width: 40%"
def test_index_table_wrap_not_clipping(self):  # rules[".ss-index-table"]에 "position: relative", "overflow" 없음
def test_index_long_names_wrap(self):          # 화면 이름 칸 규칙에 "overflow-wrap: anywhere"
def test_index_grip_invisible_until_hover(self):  # ".ss-index-grip::after" 규칙 background: transparent,
    # ".ss-index-grip:hover::after"에 var(--ss-text-dim), ".ss-index-grip.is-active::after, .ss-index-grip:focus-visible::after"에 var(--ss-primary)
def test_menu_list_floats_and_scrolls(self):   # rules[".ss-menu-list"]에 "position: absolute", "max-height: 15em", "overflow-y: auto"
def test_no_row_hover(self):                   # 선택자에 "ss-index-row:hover" 없음
def test_chip_version_variants(self):          # ".ss-chip.is-current"에 border-color var(--ss-primary), background var(--ss-primary-bg)
    # ".ss-chip.is-dim"에 "border-style: dashed", var(--ss-text-dim)
def test_old_index_classes_gone(self):         # css에 ".ss-failed", "body.ss-index a" 없음
```

`DesignTokenTest`에는 Components 표에 `| \`index-row\` |`, `| \`menu\` |` 줄이 있고 "#71에서 더한다" 문장이 없는지 보는 `test_design_lists_index_components`를 더한다.

- [ ] **Step 2: 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v`
Expected: 새 테스트 FAIL.

- [ ] **Step 3: 구현한다**

설계 "모양" 절의 값 그대로 CSS를 쓴다. 기본 규칙은 `.ss-index-row { color: var(--ss-text); font-size: var(--ss-text-body); }`, `.ss-menu { position: relative; display: inline-block; color: var(--ss-text); font-size: var(--ss-text-caption); }`(이 두 규칙이 `component_rule`에 잡히는 첫 규칙이어야 한다). 링크 칩은 `a.ss-chip { text-decoration: none; }`. 손잡이: `.ss-index-grip { position: absolute; top: 0; bottom: 0; width: var(--ss-space-sm); margin-left: calc(var(--ss-space-xs) * -1); cursor: col-resize; touch-action: none; z-index: 1; }`와 `::after` 선. `DESIGN.md`: 앞머리 `components`에 두 키, Components 표에 두 줄과 `chip` 줄 변형, "목록 페이지의 목록 줄은 #71에서 더한다." 삭제, Layout 절 목록 페이지 단락(설계 "DESIGN.md" 절).

- [ ] **Step 4: 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v`
Expected: 전부 PASS(기존 `test_components_match_css`, 원값·이름 색 금지 포함).

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/viewer.css plugins/screen-spec/renderer/DESIGN.md tests/screen-spec/test_viewer_design.py
git commit -m "feat: #71 화면 목록 표·메뉴 모양과 DESIGN.md 컴포넌트"
```

### Task 3: 열 폭 조절과 메뉴 닫기 (`index.js`)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/index.js`
- Modify: `tests/screen-spec/js/render_fixtures.py` (`index.html` 추가), `tests/screen-spec/js/harness.mjs` (`NAMES`에 `index.html`, 도우미 `pointer(el, type, clientX)`)
- Create: `tests/screen-spec/js/index.test.mjs`

**Interfaces:**
- Consumes: Task 1 마크업, Task 2 클래스 `.ss-index-grip`, `is-active`, `body.is-resizing`.
- Produces: 없음(마지막 동작 태스크).

픽스처 `index.html`은 `render_index(Task 1의 ENTRIES와 같은 6항목)`. `test_render_html`에서 `ENTRIES`를 모듈 수준 상수로 두고 가져온다.

jsdom은 배치를 계산하지 않는다. 테스트는 `HTMLElement.prototype.offsetWidth`를 대역으로 둔다: 표 감싸개 `.ss-index-table`는 600, `th`는 그 `col`의 `style.width`(px)가 있으면 그 값, 없으면 ID 78·화면 209·버전 313. 목록 글자 크기는 `getComputedStyle(body).fontSize`로 읽고(jsdom 기본 16px이면 em=16 → 최소 ID 64, 화면 96, 버전 128). `index.js`는 폭을 `offsetWidth`로만 읽고 `getComputedStyle(...).fontSize`로 em을 얻는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`index.test.mjs`)

```js
test("grips created with aria", ...)                // 표마다 .ss-index-grip 2개, role=separator, aria-orientation=vertical, tabindex=0, aria-label, aria-valuenow 정수
test("drag id|name moves both columns in every table", ...) // 첫 표 첫 손잡이 pointerdown(100) → pointermove(140) → pointerup:
                                                    //   모든 표 col.is-id style.width "118px", col.is-name "169px"; 끄는 중 grip.is-active·body.is-resizing, up 뒤 없음
test("drag name|versions changes name only", ...)   // 둘째 손잡이 +50 → col.is-name "259px", col.is-id "78px"
test("minimum widths stop the drag", ...)          // 첫 손잡이 -500 → col.is-id "64px"; 둘째 손잡이 +500 → 600-ID-이름 >= 128
test("arrow keys move by 16px", ...)               // 첫 손잡이 ArrowRight → col.is-id "94px"; ArrowLeft 두 번 → "62px" 아님(최소 64)
test("double click resets both boundaries", ...)   // 끈 뒤 dblclick → 모든 col style.width ""
test("resize below minimum keeps minimums", ...)   // 감싸개 폭 200으로 바꾸고 window resize → 오류 없음, ID >= 64, 이름 >= 96
test("opening one menu closes others", ...)        // 메뉴 A open=true 후 toggle 이벤트 → 메뉴 B open=true 하면 A.open false
test("outside click closes menu", ...)             // 열린 메뉴, body.ss-index-title 클릭 → open false
test("click inside menu does not close or prevent", ...) // 열린 메뉴 안 <a> 클릭 이벤트 → open true 유지, defaultPrevented false
test("escape closes menu and focuses summary", ...) // Esc keydown → open false, document.activeElement === 그 summary; 열린 메뉴 없을 때 Esc도 오류 없음
```

`render_fixtures.py`와 `harness.mjs`를 먼저 넓힌다(`NAMES`에 `"index.html"`).

- [ ] **Step 2: 실패를 확인한다**

Run: `cd tests/screen-spec/js && npm test`
Expected: `index.test.mjs` FAIL(손잡이 없음), 기존 테스트 PASS.

- [ ] **Step 3: 구현한다**

`index.js`는 IIFE 하나, `"use strict"`. 상수 `MIN_EM = { id: 4, name: 6, versions: 8 }`, `STEP = 16`. 페이지 상태 `widths = null | { id, name }`(px). 함수: `setup()`(손잡이 만들기, 이벤트), `measure() -> {total, id, name}`(첫 감싸개 기준), `clamp(w) -> {id, name}`(최소 폭 지킴, 합이 `total - 버전 최소`를 넘지 않게 이름부터 줄이고 이어 ID), `apply()`(모든 표 `col.is-id`·`col.is-name`에 `widths`를 px로, `widths === null`이면 `""`; 손잡이 `style.left`와 `aria-valuenow` 갱신), 드래그(포인터 캡처, 시작 때 `measure()` 기준), 키(←/→), `dblclick`(초기화), `resize`. 메뉴: `document`에 `toggle` 캡처(열린 다른 `.ss-menu` 닫기), `click`(대상이 열린 메뉴 밖이면 닫기, `preventDefault` 안 함), `keydown` Esc(열린 메뉴 닫고 그 `summary.focus()`).

- [ ] **Step 4: 통과를 확인한다**

Run: `cd tests/screen-spec/js && npm test`
Expected: 전부 PASS.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/index.js tests/screen-spec/js/index.test.mjs tests/screen-spec/js/render_fixtures.py tests/screen-spec/js/harness.mjs tests/screen-spec/test_render_html.py
git commit -m "feat: #71 화면 목록 열 폭 끌기와 메뉴 닫기"
```

### Task 4: 스냅샷과 렌더러 버전

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.9.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt`
- Create: `tests/screen-spec/snapshots/index/index.html`
- Test: `tests/screen-spec/test_render_html.py` (`test_index_snapshot`)

**Interfaces:**
- Consumes: Task 1의 `ENTRIES`(현행, 그리지 못함, 버전 셋, 앱 둘이 다 있다)에 현행 둘인 화면 한 줄(`E("admin", "B-002", "설정", "v0.0.1", "admin/b2-1.html", True)`, `E("admin", "B-002", "설정", "v0.0.2", "admin/b2-2.html", True)`)을 더한 `SNAPSHOT_ENTRIES`.

- [ ] **Step 1: 스냅샷 테스트를 쓴다**

`test_render_elements.py`의 스냅샷 방식 그대로: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1`이면 쓰고, 아니면 `snapshots/index/index.html`과 `render_index(SNAPSHOT_ENTRIES)`가 같은지 본다. 모듈 독스트링에 갱신 명령 한 줄.

- [ ] **Step 2: 버전을 올리고 스냅샷을 만든다**

`RENDERER_VERSION = "0.9.0"`. 해시: `python3 -c "import sys; sys.path.insert(0,'tests/screen-spec'); import test_renderer_version as t; print(t.sources_sha256())"` → `renderer-versions.txt` 끝에 `0.9.0 <해시>`. 스냅샷: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py'`. 기존 스냅샷(`snapshots/compare`, `snapshots/elements`)은 렌더러 버전을 담지 않으면 그대로다. 담으면 같은 방법으로 갱신한다.

- [ ] **Step 3: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec && (cd tests/screen-spec/js && npm test)`
Expected: 전부 PASS.

- [ ] **Step 4: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/__init__.py tests/screen-spec/renderer-versions.txt tests/screen-spec/snapshots tests/screen-spec/test_render_html.py
git commit -m "chore: #71 렌더러 0.9.0과 목록 스냅샷"
```

### Task 5: 실제 렌더 확인과 디자인 검토

**Files:**
- 고칠 것이 나오면 Task 1~3 파일. 고치면 Task 4 Step 2(해시, 스냅샷)를 다시 한다.

- [ ] **Step 1: 헤드리스 Chrome으로 찍는다**

스냅샷 HTML을 `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --screenshot=<스크래치>/index-wide.png --window-size=1280,800 file://…/snapshots/index/index.html`로 찍는다. 같은 방법으로 390×800. 메뉴를 연 모습은 `<details class="ss-menu">`에 `open`을 넣은 스크래치 사본을 찍는다. 끈 뒤 모습은 Chrome DevTools 프로토콜 없이 확인이 어려우면 사용자 브라우저(시안 서버)로 본다.

확인: 표가 넘치지 않음, 열 머리가 앱마다 있음, 현행 칩 파랑, 그리지 못함 점선, 메뉴 목록이 잘리지 않음, 390px에서 이름·칩이 칸 안에서 줄바꿈.

- [ ] **Step 2: `impeccable`, `antislop-ui` 스킬로 검토한다**

두 스킬을 불러 스크린샷과 CSS를 검토한다. 고칠 것은 고치고 테스트·해시·스냅샷을 갱신해 커밋한다(`fix: #71 …`). 고치지 않은 지적은 PR 본문에 적는다.
