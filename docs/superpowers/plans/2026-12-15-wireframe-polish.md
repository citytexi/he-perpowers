# 화면 뷰어 와이어프레임 다듬기 (#79) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 캔버스 와이어프레임을 요소 종류별로 구분되는 저충실도 그림으로 다시 그리고, `layout.align`·`direction`을 반영하고, ID 핀·노출 미지정·문구 없음을 또렷하게 한다.

**Architecture:** 대부분 `viewer.css` 규칙으로 하고, `elements.py` 그리기 함수는 클래스와 작은 마크업(SVG, 머리 줄, 캡션, 로딩 클래스)만 바꾼다. 토큰은 `DESIGN.md` 앞머리와 `:root`에 같이 더한다. `Draw`, 화면 모델 형식, diff 계산, `raw/`는 그대로다.

**Tech Stack:** Python 3 unittest(스냅샷), CSS, jsdom + `node --test`, 헤드리스 Chrome.

**Spec:** `docs/superpowers/specs/2026-12-15-wireframe-polish-design.md` (시안: `.superpowers/brainstorm/42566-1797306368/content/wireframe-v3.html`, 커밋하지 않음)

## Global Constraints

- 단일 파일, 외부 자원 0개. 같은 입력이면 바이트까지 같은 출력. 그림은 인라인 SVG나 CSS만.
- `RENDERER_VERSION` 0.7.0 → 0.8.0(`plugins/screen-spec/scripts/screen_spec/render/__init__.py`). `tests/screen-spec/renderer-versions.txt` 끝에 `0.8.0 <digest>` 한 줄. 지난 줄은 고치지 않는다. 렌더러 원본을 고치는 태스크마다 이 0.8.0 줄의 digest를 `test_renderer_version` 실패 메시지가 알려 주는 값으로 바꾼다(이 줄은 아직 머지되지 않은 줄이다).
- 토큰은 `DESIGN.md` 앞머리와 `viewer.css` `:root`를 같이 바꾼다. 이름 색 금지. CSS `@` 규칙은 `@media`·`@keyframes`만(이번엔 `@keyframes`도 쓰지 않는다). `linear-gradient`, `box-shadow` 쓰지 않는다.
- 기존 토큰 값과 뜻은 바꾸지 않는다(`wire-pin` `#3366cc` 그대로).
- 모델 문자열은 모두 `esc`를 거친다. 모델 문자열을 클래스 이름에 그대로 넣지 않는다(고정 사전 매핑).
- 쉼표로 묶은 선택자는 조각마다 `WIRE_MARKERS` 하나를 담아야 와이어프레임 규칙으로 인정된다(`is_wire_rule`). `:is(...)` 쓰지 않는다.
- 커밋: Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- 테스트 명령: Python `python3 -m unittest discover -s tests/screen-spec -p '<파일>'`(전체는 `-p` 없이), 스냅샷 갱신 `SCREEN_SPEC_UPDATE_SNAPSHOTS=1` 앞에 붙임, JS `cd tests/screen-spec/js && npm test`.

## Review Focus

1. 깊게 중첩된 컨테이너(깊이 3 이상)와 스크롤 컨테이너 안에서 ID 핀이 잘리거나 서로 겹치지 않아야 한다 → Task 4 헤드리스 Chrome 확인에 깊이 3 견본을 넣는다.
2. 비교 모드 두 행(`.ss-wire-before`도)에 상태 표시줄·홈 인디케이터·핀 규칙이 똑같이 걸리고, 빈칸에는 걸리지 않아야 한다 → Task 3 `test_status_bar_skips_missing`.
3. `body.font-200`에서 프레임 안 글자(라벨·종류·캡션)가 같이 커져야 한다 → Task 3 `test_wire_small_text_em`.
4. 로딩 indicator가 enum 밖 값이거나 없을 때 지금처럼 글자 자리로 그려지고 클래스가 생기지 않아야 한다 → Task 2 `test_loading_indicator_map`.
5. `body.dark` 반전에서 강조색·핀이 보여야 한다(반전 규칙은 `.ss-frame` 하나 그대로) → Task 3 `test_dark_device_inverts_frames_only` 유지, Task 4 Chrome 확인.

---

### Task 1: 와이어프레임 토큰과 DESIGN.md

**Files:**
- Modify: `plugins/screen-spec/renderer/DESIGN.md`
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`:root`만)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.8.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt`
- Test: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Produces: CSS 변수 `--ss-wire-border` `#c4c4c4`, `--ss-wire-text-dim` `#767676`, `--ss-wire-accent` `#0b7285`, `--ss-space-wire-tap` `44px`, `--ss-space-wire-row` `56px`, `--ss-radius-wire-frame` `16px`, `--ss-text-wire-body` `14px`, `--ss-weight-wire-body` `400`, `--ss-leading-wire-body` `1.5`. 이후 태스크는 이 이름만 쓴다.

- [ ] **Step 1: 실패하는 테스트 쓰기** (`DesignTokenTest`에 더함)

```python
    def test_wire_tokens(self):
        v = expected_vars()
        self.assertEqual(v["--ss-wire-border"], "#c4c4c4")
        self.assertEqual(v["--ss-wire-text-dim"], "#767676")
        self.assertEqual(v["--ss-wire-accent"], "#0b7285")
        self.assertEqual(v["--ss-space-wire-tap"], "44px")
        self.assertEqual(v["--ss-space-wire-row"], "56px")
        self.assertEqual(v["--ss-radius-wire-frame"], "16px")
        self.assertEqual(v["--ss-text-wire-body"], "14px")
        self.assertEqual(v["--ss-wire-pin"], "#3366cc")   # 기존 값 그대로

    def test_wire_contrast(self):
        c = front_matter()["colors"]
        for fg in ("wire-text-dim", "wire-accent", "wire-error"):
            self.assertGreaterEqual(contrast(c[fg], c["wire-bg"]), 4.5, fg)
        self.assertGreaterEqual(contrast(c["wire-line"], c["wire-bg"]), 3.0)   # 입력 칸 테두리(비텍스트)

    def test_design_has_wireframe_section(self):
        text = DESIGN.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^### 와이어프레임$")
```

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py'` → `KeyError: '--ss-wire-border'` 등으로 FAIL.

- [ ] **Step 3: 토큰 더하기** — `DESIGN.md` 앞머리 `colors`에 `wire-border`, `wire-text-dim`, `wire-accent`; `spacing`에 `wire-tap`, `wire-row`; `rounded`에 `wire-frame`; `typography`에 `wire-body`(fontSize 14px, fontWeight 400, lineHeight 1.5). `viewer.css` `:root`에 같은 값을 기존 줄 묶음 규칙대로 더한다.

- [ ] **Step 4: DESIGN.md 본문** — 절 순서(`test_sections_in_order`)는 바꾸지 않는다.
  - Colors: 새 와이어 색 세 개 설명. `wire-accent`는 링크에만 쓰는 와이어프레임 안 유일한 강조색.
  - Layout·Shapes: "간격 다섯 단", "모서리 세 단" 문장을 뷰어 UI 범위로 좁히고 와이어 크기(`wire-tap`, `wire-row`, `wire-frame`)를 적는다.
  - Do's and Don'ts: "와이어프레임 안 규칙의 크기 값은 그대로 둔다"를 지우고, "강조색 두 번째 색 금지"를 "뷰어 UI에서"로 좁힌다. 원값 예외 문장(와이어프레임 안 크기 값)은 남긴다.
  - Components 절 끝에 `### 와이어프레임` 하위 절: 종류별 모양 표(설계 4절), 배치 해석(설계 3절), 컨테이너(5절), 핀·미지정·문구 없음(6절). 와이어프레임 클래스는 앞머리 `components`에 넣지 않는다고 적는다.

- [ ] **Step 5: 렌더러 버전** — `RENDERER_VERSION = "0.8.0"`. `python3 -m unittest discover -s tests/screen-spec -p 'test_renderer_version.py'`를 돌려 메시지의 digest로 `renderer-versions.txt` 끝에 `0.8.0 <digest>`를 더한다.

- [ ] **Step 6: 통과 확인** — `test_viewer_design.py`, `test_renderer_version.py` PASS.

- [ ] **Step 7: 커밋** — `feat: #79 와이어프레임 토큰과 DESIGN.md 와이어프레임 절`

---

### Task 2: 그리기 함수 마크업

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/elements.py`
- Modify: `tests/screen-spec/renderer-versions.txt` (0.8.0 줄 digest)
- Test: `tests/screen-spec/test_render_elements.py`, `tests/screen-spec/snapshots/elements/*.html`

**Interfaces:**
- Produces(마크업 계약, Task 3 CSS가 씀):
  - list: 행 `<div class="ss-item">…</div>`, 복사본 `<div class="ss-item" aria-hidden="true">…</div>`. `ss-row` 문자열은 요소 마크업에 없다.
  - input: `<span class="ss-input-head">{label span 있으면}{kind small 있으면}</span>` 다음 `<span class="ss-field{ is-multiline}">{placeholder 또는 빈 문자열}</span>`. 라벨도 종류도 없으면 머리 줄을 넣지 않는다. 종류 글자는 `<small class="ss-kind">`(앞 공백 없이).
  - image: `<span class="ss-image"{role/aria-label}>{IMAGE_SVG}</span>` 다음 캡션 `<span class="ss-caption">{asset}{ <small class="ss-kind">kind</small>}</span>`. asset과 kind가 모두 없으면 캡션을 넣지 않는다.
  - icon: `<span class="ss-icon-mark">{ICON_SVG}</span>` 다음 이름이 있으면 `<span class="ss-caption">{name}</span>`.
  - loading: indicator가 `LOADING_KINDS = {"spinner": "is-spinner", "skeleton": "is-skeleton", "progress": "is-progress"}`의 키면 `<span class="ss-indicator {cls}">{그림}</span><small class="ss-kind">{name}</small>`. 그림: spinner 빈 문자열, skeleton `<i></i><i></i><i></i>`, progress `<i></i>`. 아니면 지금처럼 `<span class="ss-placeholder">{name 또는 ""}</span>`.
  - `IMAGE_SVG`, `ICON_SVG`: 모듈 상수, `aria-hidden="true" focusable="false"`, `fill="none" stroke="currentColor"`. 값은 시안 v3의 SVG(이미지: 사각형·원·산 경로, 아이콘: 원 + X).
  - 문구 없음: input `placeholder`가 없으면 `MISSING` 대신 빈 문자열. 그 밖(`text`, button·link `label`, input `label`)은 지금처럼 `_phrase`.

- [ ] **Step 1: 실패하는 테스트 쓰기**

```python
    def test_list_rows_are_items(self):
        out = elements.wireframe(*minimal("list"))
        self.assertEqual(out.count('class="ss-item"'), 3)
        self.assertNotIn("ss-row", out)

    def test_list_copies_are_inert(self):   # 기존 테스트 교체: SVG의 aria-hidden은 세지 않는다
        out = elements.wireframe(*minimal("list"))
        self.assertEqual(out.count('data-el="row"'), 1)
        self.assertEqual(out.count('<div class="ss-item" aria-hidden="true">'), 2)
        self.assertEqual(out.count("항목"), 3)

    def test_input_head_and_empty_placeholder(self):
        norm = normalize({"schema_version": "0.2", "elements": [
            {"id": "a", "type": "input", "props": {"label": "메모", "input_kind": "multiline"}}],
            "states": [{"id": "default", "kind": "default"}]})
        out = elements.wireframe(norm, "default", {"a": "shown"})
        self.assertIn('<span class="ss-input-head"><span class="ss-label">메모</span><small class="ss-kind">multiline</small></span>', out)
        self.assertIn('<span class="ss-field is-multiline"></span>', out)
        self.assertNotIn("ss-missing", out)

    def test_loading_indicator_map(self):
        for name, cls in (("spinner", "is-spinner"), ("skeleton", "is-skeleton"), ("progress", "is-progress")):
            norm = normalize({"schema_version": "0.2", "elements": [{"id": "a", "type": "loading", "props": {"indicator": name}}],
                              "states": [{"id": "default", "kind": "default"}]})
            out = elements.wireframe(norm, "default", {"a": "shown"})
            self.assertIn(f'class="ss-indicator {cls}"', out)
            self.assertIn(f'<small class="ss-kind">{name}</small>', out)
        norm = normalize({"schema_version": "0.2", "elements": [{"id": "a", "type": "loading", "props": {"indicator": "x\" y"}}],
                          "states": [{"id": "default", "kind": "default"}]})
        out = elements.wireframe(norm, "default", {"a": "shown"})
        self.assertNotIn("ss-indicator", out)
        self.assertIn('<span class="ss-placeholder">x&quot; y</span>', out)

    def test_svg_marks_are_hidden(self):
        for t in ("image", "icon"):
            out = elements.wireframe(*minimal(t))
            self.assertIn('<svg aria-hidden="true" focusable="false"', out, t)
        self.assertIn('<span class="ss-caption">logo.json <small class="ss-kind">lottie</small></span>', elements.wireframe(*minimal("image")))
        self.assertIn('<span class="ss-caption">chevron-right</span>', elements.wireframe(*minimal("icon")))
```

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_elements.py'` → 새 테스트 FAIL.

- [ ] **Step 3: 구현** — 위 마크업 계약대로 `_list`, `_input`, `_image`, `_icon`, `_loading`을 고치고 `LOADING_KINDS`, `IMAGE_SVG`, `ICON_SVG`를 더한다. `Draw`, `wireframe`, `_element`, `drawer`는 그대로. 모듈 docstring 첫 줄 "저충실도 회색 상자"를 "저충실도 와이어프레임"으로.

- [ ] **Step 4: 스냅샷 갱신과 통과 확인** — `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_elements.py'`, 그다음 갱신 없이 다시 돌려 PASS. `git diff tests/screen-spec/snapshots/elements`를 읽어 바뀐 것이 계약대로인지 본다(text·button·link·custom·legacy·container 스냅샷은 바뀌지 않아야 한다).

- [ ] **Step 5: 버전 digest** — `test_renderer_version.py` 메시지의 digest로 0.8.0 줄을 바꾼다. PASS 확인.

- [ ] **Step 6: 커밋** — `feat: #79 와이어프레임 그리기 함수 마크업(목록 행 ss-item, 입력 머리 줄, 이미지·아이콘 SVG, 로딩 그림)`

---

### Task 3: 와이어프레임 CSS

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` ("기기 프레임", "와이어프레임 요소", "숨은 요소 보기, ID 핀", 비교 모드 빈칸 절)
- Modify: `tests/screen-spec/renderer-versions.txt` (0.8.0 줄 digest)
- Test: `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Consumes: Task 1 토큰 이름, Task 2 마크업 계약.
- Produces: `WIRE_MARKERS = (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text", ".ss-wire", ".ss-item")`.

설계 2~6절의 값을 그대로 쓴다. 정할 것만 적는다:
- 와이어 영역 선택자: `.ss-wire, .ss-wire-before`(둘 다 `.ss-wire` 표시를 담는다). 배치: `display: flex; flex-direction: column; gap: var(--ss-space-lg); padding: calc(var(--ss-space-xl) + var(--ss-space-md)) var(--ss-space-lg) var(--ss-space-xl)`. 빈칸(`.is-missing`)의 기존 규칙(`min-height: 600px`, 가운데 정렬)은 남기고 `font-style: italic`만 지운다.
- 상태 표시줄 `::before`, 홈 인디케이터 `::after` 선택자: `.ss-wire:not(.is-missing)::before, .ss-wire-before:not(.is-missing)::before`(그리고 `::after` 짝). `.ss-frame`에 `position: relative; overflow: hidden; border-radius: var(--ss-radius-wire-frame); font-size: var(--ss-text-wire-body); line-height: var(--ss-leading-wire-body)`.
- 세로 배치 폭 채움: 컨테이너가 가로가 아닐 때 `.ss-box:not(.direction-horizontal) > .ss-el.ss-input { align-self: stretch; }` 같은 줄을 input·button·image·list·container·custom에 하나씩. 최상위는 `.ss-wire > .ss-el`, `.ss-wire-before > .ss-el`이 stretch(기본 flex column).
- 가로 배치: `.ss-box.direction-horizontal { flex-direction: row; align-items: center; }`, 채움 종류(text·input·image·list·container) `flex: 1 1 0; min-width: 0`, 내용 폭 종류(button·link·icon·loading) `flex: none`. `align-*`: 세로면 `align-items` + `text-align`, 가로면 `justify-content`. stack: `display: grid`, 자식 `grid-area: 1 / 1`, `align-*`는 `justify-items`.
- 핀: 선택자 `body.show-ids .ss-el[data-el]::before`. 깊이별 `top` 규칙 세 줄을 지운다. 노출 미지정 글자표는 `.ss-el.is-unspecified::before`(지금 `::after`를 옮김), 핀이 켜지면 `body.show-ids .ss-el.is-unspecified[data-el]::before { content: attr(data-el) " · 노출 미지정"; }`.
- `.ss-badge`가 들어간 와이어 규칙은 `.ss-badge` 컴포넌트 기본 규칙(`/* 배지(badge) */` 절)보다 뒤에 있지 않아도 되지만, 선택자가 `.ss-el.is-unspecified > .ss-badge` 형태(결합자 포함)여야 `component_rule("badge")`가 건너뛴다. 지금 규칙을 그대로 둔다.

- [ ] **Step 1: 실패하는 테스트 쓰기** (`ViewerCssTest`)

```python
    def test_wire_markers_fixed(self):   # 기존 교체
        self.assertEqual(WIRE_MARKERS, (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text", ".ss-wire", ".ss-item"))

    def test_id_pin_uses_wire_pin(self):   # 기존 교체
        body = dict(self.rules())["body.show-ids .ss-el[data-el]::before"]
        self.assertIn("background: var(--ss-wire-pin)", body)
        self.assertIn("bottom: calc(100% + 4px)", body)
        self.assertIn("pointer-events: none", body)

    def test_no_depth_pin_hacks(self):
        self.assertFalse([s for s, _ in self.rules() if ".ss-el .ss-el::before" in s])

    def test_status_bar_skips_missing(self):
        sels = [s for s, _ in self.rules()]
        for part in ("::before", "::after"):
            self.assertIn(f".ss-wire:not(.is-missing){part}, .ss-wire-before:not(.is-missing){part}", sels)
        self.assertNotIn(".ss-frame::before", " ".join(sels))

    def test_frame_shape(self):
        body = dict(self.rules())[".ss-frame"]
        self.assertIn("border-radius: var(--ss-radius-wire-frame)", body)
        self.assertIn("overflow: hidden", body)

    def test_no_gradient_shadow_keyframes(self):
        css = CSS.read_text(encoding="utf-8")
        for word in ("gradient(", "box-shadow", "@keyframes"):
            self.assertNotIn(word, css)

    def test_align_rules_exist(self):
        css = CSS.read_text(encoding="utf-8")
        for cls in ("align-start", "align-center", "align-end", "direction-stack", "direction-horizontal"):
            self.assertIn(".ss-box." + cls, css)

    def test_wire_small_text_em(self):
        rules = dict(self.rules())
        for sel in (".ss-el .ss-label", ".ss-el .ss-kind", ".ss-el .ss-caption"):
            self.assertRegex(rules[sel], r"font-size: [\d.]+em", sel)

    def test_link_uses_accent(self):
        self.assertIn("color: var(--ss-wire-accent)", dict(self.rules())[".ss-link-text"])

    def test_missing_copy_style(self):
        body = dict(self.rules())[".ss-el .ss-missing"]
        self.assertIn("var(--ss-wire-error)", body)
        self.assertIn("dashed", body)
        self.assertIn("background: var(--ss-wire-bg)", body)
        self.assertNotIn("italic", body)

    def test_list_item_rule(self):
        body = dict(self.rules())[".ss-item"]
        self.assertIn("min-height: var(--ss-space-wire-row)", body)
        self.assertIn("var(--ss-wire-border)", body)
```

`test_rows_stack_cells_inline`, `test_missing_frame_dashed`, `test_dark_device_inverts_frames_only`, `test_frame_uses_wire_colors`는 그대로 통과해야 한다.

- [ ] **Step 2: 실패 확인** — `test_viewer_design.py` → 새 테스트 FAIL.

- [ ] **Step 3: 구현** — `WIRE_MARKERS`를 바꾸고 위 규칙과 설계 4절 표대로 CSS를 쓴다. 쓸모없어진 규칙(`.ss-placeholder, .ss-field, .ss-btn` 공통 회색 칩, `.ss-el.is-unspecified::after`, 깊이별 핀)을 지운다. 와이어 절 머리 주석 "크기 값은 지금 그대로 두고 색만 토큰으로 쓴다"를 새 규칙에 맞게 고친다.

- [ ] **Step 4: 통과 확인** — `test_viewer_design.py` 전체 PASS. 이어서 `python3 -m unittest discover -s tests/screen-spec -p 'test_render*.py'` PASS.

- [ ] **Step 5: 버전 digest** — 0.8.0 줄 갱신, `test_renderer_version.py` PASS.

- [ ] **Step 6: 커밋** — `feat: #79 와이어프레임 CSS(배치, 종류별 모양, 프레임, 핀 자리)`

---

### Task 4: jsdom 테스트, 전체 확인, 실제 렌더 검토

**Files:**
- Modify: `tests/screen-spec/js/panels.test.mjs`, `tests/screen-spec/js/canvasbar.test.mjs`
- Modify: `tests/screen-spec/js/render_fixtures.py`, `tests/screen-spec/js/harness.mjs` (`NAMES`에 `"list.html"`)
- Create: `tests/screen-spec/js/wireframe.test.mjs`
- Modify(필요할 때만): `tests/screen-spec/snapshots/compare/*.html`

**Interfaces:**
- Consumes: Task 2 마크업(`.ss-item`), 기존 `open`, `click`, `key`.
- Produces: 픽스처 `list.html` = `render_screen(collect(with_v010({M2: <fixture 모델에서 feedback-area children 끝에 list 요소 하나를 더한 텍스트>})).inputs[1])`. list 요소: `id: todo-list`, `type: list`, `visible_in: [check-failed, offline]`, `item: {id: todo-row, type: text, visible_in: [check-failed, offline], props: {text: 항목}}`. 비교 가능(직전 버전 있음).

- [ ] **Step 1: 실패하는 테스트 쓰기**

`panels.test.mjs`의 "canvas click closes panels and does nothing else" 끝에 더한다(#84):

```js
  click(document.getElementById("ss-panels"));
  const el = document.querySelector('.ss-row[data-row="after"] .ss-wire .ss-el[data-el]');
  assert.ok(el);
  const sel = selectedEl(document);
  click(el);
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(selectedEl(document), sel);

  click(document.getElementById("ss-panels"));
  const out = document.querySelector(".ss-canvasbar .ss-zoom output");
  const zoom = out.textContent;
  click(document.querySelector('.ss-canvasbar [data-zoom="in"]'));
  assert.ok(!body.classList.contains("is-panels-open"));
  assert.equal(out.textContent, zoom);
```

`wireframe.test.mjs`:

```js
// 와이어프레임 요소 클릭과 목록 행.
import { test } from "node:test";
import assert from "node:assert/strict";
import { open, nextHash } from "./harness.mjs";

test("wireframe element click selects it", async () => {
  const { document, click } = await open("inspect.html");
  const el = document.querySelector('.ss-row[data-row="after"] .ss-wire .ss-el[data-el]');
  const id = el.getAttribute("data-el");
  click(el);
  assert.equal(document.querySelector(".ss-layer.is-selected").getAttribute("data-el"), id);
  assert.ok(el.classList.contains("is-selected"));
});

test("list rows are not canvas rows", async () => {
  const { document, click, window } = await open("list.html");
  const items = [...document.querySelectorAll(".ss-item")];
  assert.ok(items.length >= 3);
  assert.equal(document.querySelectorAll(".ss-el .ss-row").length, 0);
  const waiting = nextHash(window);
  click(document.querySelector('[data-mode="compare"]'));
  await waiting;
  assert.ok(items.every((n) => !n.hidden));
});
```

- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec/js && npm test`. #84 assert는 이미 통과할 수 있다(동작 고정 테스트). `list.html`이 없어 `unknown fixture` FAIL.

- [ ] **Step 3: 픽스처** — `render_fixtures.py`에 `list_input()`과 `"list.html"`을 더하고 docstring 목록에 한 줄. `harness.mjs` `NAMES`에 더한다.

- [ ] **Step 4: 통과 확인** — `npm test` 전체 PASS.

- [ ] **Step 5: 전체 Python 테스트** — `python3 -m unittest discover -s tests/screen-spec`. compare 스냅샷이 바뀌면 `SCREEN_SPEC_UPDATE_SNAPSHOTS=1`로 갱신하고 diff가 `ss-row` → `ss-item`과 Task 2 마크업뿐인지 읽는다. 전체 PASS.

- [ ] **Step 6: 헤드리스 Chrome 확인** — scratchpad에 `tests/screen-spec/scenarios/acceptance/result`를 복사해 git init·커밋 후 `plugins/screen-spec/bin/screen-spec render --root .`. 거기에 깊이 3 컨테이너(스크롤 포함), 가로 배치(아이콘·글자·버튼), stack, 목록, 로딩 세 종류, 이미지, multiline 입력, 비활성 버튼, 노출 미지정 요소가 든 견본 화면 모델 하나를 더해 렌더한다. `"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --hide-scrollbars --window-size=1500,1000 --screenshot=<png> <file URL>`로 검사 모드, `#compare`, ID 핀 켬(`body.show-ids`를 더한 사본), `font-200`, `dark`를 찍고 본다. 확인할 것: 핀끼리·핀과 윤곽 겹침 없음, 스크롤 컨테이너에서 핀 안 잘림, 빈칸에 상태 표시줄 없음, 200%에서 작은 글자 커짐.

- [ ] **Step 7: 디자인 스킬 검토** — `impeccable`, `antislop-ui` 스킬 기준으로 찍은 화면을 검토한다. 고친 것이 있으면 Task 3 테스트를 다시 돌리고 0.8.0 digest를 갱신한다.

- [ ] **Step 8: 커밋** — `test: #79 와이어프레임 클릭·목록 행 jsdom 테스트와 #84 캔버스 클릭 assert`
