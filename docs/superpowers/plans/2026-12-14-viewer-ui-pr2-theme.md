# 뷰어 어두운 테마와 `DESIGN.md` (#70) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 뷰어에 어두운 테마를 입힌다. 토큰과 컴포넌트를 `DESIGN.md`에 고정하고, `viewer.css`가 그것을 벗어나면 테스트가 실패하게 한다. 창 폭 1100px 미만에서는 좌우 패널을 접는다.

**Architecture:** `plugins/screen-spec/renderer/DESIGN.md`(렌더러 입력 아님)와 `viewer.css`의 `:root`를 각각 손으로 쓴다. 새 테스트 파일 `test_viewer_design.py`가 둘의 일치, 원값 금지, 컴포넌트 선택자, 대비를 본다. `viewer.css`를 토큰만 쓰게 다시 쓰고, 컴포넌트 클래스가 없던 상단 막대 컨트롤·확대 버튼에 클래스를 붙인다. 패널 버튼은 마크업 한 개와 JS 몇 줄, CSS 미디어 쿼리로 만든다.

**Tech Stack:** Python 3 표준 라이브러리, `unittest`, PyYAML(`screen_spec.yamlio`), 바닐라 JS(ES5 스타일), CSS.

**Spec:** `docs/superpowers/specs/2026-12-14-screen-viewer-ui-design.md` ("화면 구성"의 좁은 창, "기기 보기", "색과 토큰", "컴포넌트 정책", "`DESIGN.md`", "테스트", "PR 나누기" 2행)

## Global Constraints

- 단일 파일, 외부 자원 0개. 웹 폰트 불가, 시스템 폰트만: `system-ui, -apple-system, "Segoe UI", sans-serif`. 숫자는 `tabular-nums`.
- 같은 입력이면 바이트까지 같은 출력.
- 와이어프레임 요소 마크업과 `tests/screen-spec/snapshots/elements/`, `tests/screen-spec/snapshots/compare/`는 바뀌지 않는다.
- 지금 클래스 이름(`.ss-cell[data-state]`, `.is-current`, `.is-missing`, `.ss-frame-label`, `.ss-stage.is-panning`, `body.is-space`, `.ss-tab`, `.ss-chip` 등)은 그대로 둔다. 스타일만 바꾼다. 새 클래스는 컴포넌트 클래스가 없던 곳에만 붙인다.
- 패널 데이터 JSON(`#ss-data`), 화면 모델 형식, `raw/`는 바꾸지 않는다.
- JS는 마크업을 새로 만들지 않는다(`test_js_contract` 금지 목록 그대로).
- `RENDERER_VERSION` `0.4.0` → `0.5.0`. `tests/screen-spec/renderer-versions.txt` 끝에 `0.5.0 <해시>`를 더하고, `test_render_data.test_constants`의 값도 바꾼다.
- `DESIGN.md`는 `renderer/assets/` 밖에 둔다. 설명만 고친 PR은 `RENDERER_VERSION`을 올리지 않는다.
- 토큰 이름: `colors.<k>` → `--ss-<k>`, `spacing.<xs|sm|md|lg|xl>` → `--ss-space-<k>`, `spacing.device-<k>` → `--ss-device-<k>`, `rounded.<k>` → `--ss-radius-<k>`, `typography.<k>.fontSize|fontWeight|lineHeight` → `--ss-text-<k>`, `--ss-weight-<k>`, `--ss-leading-<k>`.
- 좁은 창 경계: `@media (max-width: 1099px)`.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec -v`

## 설계 문서에 없어서 이 계획이 정한 것

- **색 토큰 2개 추가**: `wire-line` `#888888`(노출 미지정 점선과 글자, iframe 점선), `wire-error` `#bb3333`(와이어프레임 "문구 없음"). 와이어프레임 색은 `--ss-*` 토큰만 쓴다는 규칙을 지금 값 그대로 지키려면 필요하다. iframe 점선은 `#999`에서 `#888888`로 한 단계 합친다.
- **마우스 올림과 선택 색**: 와이어프레임 요소 올림은 `1px solid var(--ss-primary)`, 선택은 `2px solid var(--ss-primary)`. 지금의 주황 올림(`#f90`)은 토큰이 없고, 어두운 바탕에서 경고색(`warn`)과 헷갈린다. 레이어 줄 올림은 `raise` 바탕.
- **`components` 키는 기본 컴포넌트 이름만 쓴다.** 변형과 상태(`is-*`)는 `DESIGN.md` 본문 Components 절에 적는다. 설계 테스트가 "각 이름에 `.ss-<이름>` 선택자"를 보므로, `chip-shown` 같은 변형 키는 대응 선택자가 없다.
- **컴포넌트 이름과 클래스**(12개): `top`(`.ss-top`), `mode`(세그먼트, `.ss-mode`. 오른쪽 `.ss-right .ss-tab`도 같은 모양), `tool`(아이콘 버튼, 새 클래스 `.ss-tool`), `toggle`(체크 상자, 새 클래스 `.ss-toggle`), `select`(선택 상자, 새 클래스 `.ss-select`), `chip`(`.ss-chip`. 상태 변형은 `.ss-center .ss-tab`), `badge`(`.ss-badge`, `.ss-dk`), `panel`(패널 머리, `.ss-panel`), `layer`(`.ss-layer`), `prop-row`(`.ss-prop-row`), `frame-label`(`.ss-frame-label`), `zoom`(`.ss-zoom`). `.ss-button`·`.ss-icon`·`.ss-btn`은 와이어프레임 요소 클래스라 쓰지 않는다.
- **목록 줄은 #71로 넘긴다.** 목록 페이지 마크업에 컴포넌트 클래스가 없다. #71이 `DESIGN.md`에 `index-row`를 더하고 스타일을 입힌다. 이 PR에서 목록 페이지는 어두운 바탕과 기본 글자만 받는다.
- **`fontFamily`는 앞머리에 넣지 않는다.** 네 스타일이 같은 값이라 토큰으로 두면 같은 변수 네 개가 생긴다. 본문 Typography 절에 적고, CSS는 `body`에 글꼴 목록을 그대로 쓴다(원값 금지 대상이 아니다).
- **글자 스타일 값**: `caption` 11px/400/1.4, `label` 12px/500/1.4, `body` 13px/400/1.5, `title` 15px/600/1.3.
- **패널 버튼**: 버튼 하나(`#ss-panels`, 글자 "패널")가 왼쪽·오른쪽 패널을 함께 캔버스 위에 겹쳐 연다. 1100px 이상에서는 버튼을 감추고 `is-panels-open`은 아무 효과가 없다.
- **선택 상자와 체크 상자**: `:root`에 `color-scheme: dark`를 두어 브라우저 기본 컨트롤과 스크롤바를 어둡게 한다. 체크 상자는 `accent-color: var(--ss-primary)`. 선택 상자는 바탕·테두리·모서리·여백만 토큰으로 바꾸고 화살표는 브라우저 것을 둔다(외부 자원 없이 화살표를 그리려면 data URI가 필요하다). 와이어프레임 프레임은 `color-scheme: light`.
- **전이도 SVG**: Python이 넣는 `fill="#f2f2f2"`, `stroke="#555"` 속성은 그대로 두고 CSS(`.ss-flow rect`, `.ss-flow path`, `.ss-flow text`, `#ss-arrow path`)로 덮는다. CSS 속성이 SVG 표현 속성보다 우선한다. 마크업을 바꾸지 않기 위해서다.

## #74 지적 중 이번 PR에서 고치는 것

| 지적 | 판단 | 이유 |
|---|---|---|
| Space가 패널 스크롤을 막음 | 고친다 (Task 4) | 좁은 창에서는 패널이 캔버스 위에 겹친다. 그 패널을 Space로 스크롤하지 못하면 이 PR이 문제를 키운다. |
| 칸 보임 판정에 세로 스크롤바 폭 포함 | 고친다 (Task 4) | `color-scheme: dark`로 스크롤바 모양이 바뀌는 PR이다. 같은 렌더러 버전 안에서 고치면 버전을 한 번만 올린다. |
| 다른 칸 이름표를 누르면 선택이 풀림 | 고친다 (Task 4) | 이 PR이 이름표에 모양을 입히면서 누를 대상으로 보이게 만든다. |
| 브라우저 없이 JS를 돌리는 테스트 없음 | #74에 남긴다 | 테스트 실행기(node, 가짜 DOM) 도입은 CI 의존성 결정이다. 이 PR 범위가 아니다. |

PR 본문은 `Closes #70`, `Refs #74`. #74는 남은 한 항목 때문에 열어 둔다.

## Review Focus

1. **와이어프레임 글자가 사라짐**: 본문 글자색이 밝은 색(`text`)으로 바뀌면, 색을 정하지 않은 와이어프레임 글자가 흰 프레임 위에서 보이지 않는다. 프레임은 `wire-bg` 바탕에 `wire-text` 글자여야 한다. → Task 2 `test_frame_uses_wire_colors`.
2. **기기 보기 "다크"가 뷰어 전체를 바꿈**: 지금 `body.dark`는 바탕·버튼·레이어 색까지 바꾼다. 이제는 프레임만 반전해야 한다. → Task 2 `test_dark_device_inverts_frames_only`.
3. **창 폭이 1100px을 넘나들 때 패널이 남거나 사라짐**: 좁은 창에서 패널을 연 채 창을 넓히면 패널이 제자리(그리드 열)로 돌아가야 하고, 버튼은 숨어야 한다. 패널을 여닫아도 배율이 바뀌지 않아야 한다. → Task 3 `test_panels_overlay_only_when_narrow`와 Task 5 브라우저 확인 6.
4. **비교 모드 색이 어두운 바탕에서 묻힘**: 변경 표시(`+ ~ ↕ − !`)와 윤곽선 색은 지금 값 그대로여야 하고 글자는 읽혀야 한다. → Task 1 `test_diff_colors_unchanged`, Task 5 브라우저 확인 5.
5. **브라우저 기본 버튼 모양이 남음**: 클래스 없는 `<button>`은 기본 모양으로 나온다. → Task 2 `test_no_bare_buttons`.

---

### Task 1: `DESIGN.md`와 토큰 일치

**Files:**
- Create: `plugins/screen-spec/renderer/DESIGN.md`
- Create: `tests/screen-spec/test_viewer_design.py`
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (맨 위에 `:root` 블록만 더한다. 나머지는 Task 2)

**Interfaces:**
- Produces (Task 2·3이 같은 테스트 파일에서 쓴다):
  - `DESIGN = PLUGIN_DIR / "renderer/DESIGN.md"`, `CSS = PLUGIN_DIR / "renderer/assets/viewer.css"` (`PLUGIN_DIR`은 `test_render_html`과 같은 방식으로 구한다)
  - `front_matter() -> dict`: `DESIGN.md`의 첫 `---` 사이를 `yamlio.load_text`로 읽는다.
  - `expected_vars() -> dict[str, str]`: 위 Global Constraints의 이름 규칙으로 만든 `{"--ss-primary": "#0d99ff", ...}`. 값은 `str(v).strip().lower()`.
  - `css_rules(text: str) -> list[tuple[str, str]]`: 주석을 지우고 `(선택자, 선언 본문)` 목록을 돌려준다. `@media … { … }` 안의 규칙은 한 단계 펼쳐 같은 목록에 넣는다.
  - `root_vars() -> dict[str, str]`: 선택자가 `:root`인 규칙의 `--ss-*` 선언.
  - `contrast(a: str, b: str) -> float`: WCAG 2.x 대비(6자리 hex).

토큰 값 (`colors`):

| 키 | 값 | 키 | 값 |
|---|---|---|---|
| `bg` | `#1e1e1e` | `warn` | `#ff8a3d` |
| `panel` | `#2c2c2c` | `ok` | `#2fbf71` |
| `raise` | `#3a3a3a` | `add` | `#2fbf71` |
| `line` | `#3a3a3a` | `mod` | `#f5a623` |
| `text` | `#e6e6e6` | `mov` | `#b07cff` |
| `text-dim` | `#9a9a9a` | `del` | `#ff5c5c` |
| `primary` | `#0d99ff` | `wire-bg` | `#ffffff` |
| `primary-bg` | `#0d99ff26` | `wire-block` | `#e6e6e6` |
| `wire-text` | `#333333` | `wire-line` | `#888888` |
| `wire-error` | `#bb3333` | | |

`spacing`: `xs` 4px, `sm` 8px, `md` 12px, `lg` 16px, `xl` 24px, `device-phone` 360px, `device-small` 320px, `device-tablet` 768px, `device-height` 640px. `rounded`: `sm` 4px, `md` 6px, `full` 999px. `typography`: 위 "글자 스타일 값".

`DESIGN.md` 형식: 앞머리 `version: alpha`, `name: screen-spec viewer`, `description`, `colors`, `typography`, `spacing`, `rounded`, `components`(12개, 값은 `"{colors.panel}"` 같은 토큰 참조만, 속성은 `backgroundColor`·`textColor`·`typography`·`rounded`·`padding`·`height` 중에서). 본문 절은 Overview, Colors, Typography, Layout, Shapes, Components, Do's and Don'ts 순서. Components 절에 컴포넌트마다 구성·변형·상태(상태 어휘 5개: 기본, 올림, 선택, 꺼짐, 흐림)와 대응 클래스를 적는다. Do's and Don'ts에 "새 UI는 컴포넌트를 먼저 더한다", "기존 컴포넌트의 뜻을 바꾸지 않는다", "와이어프레임을 꾸미지 않는다"를 넣는다.

- [ ] **Step 1: 실패하는 테스트 쓰기** (`DesignTokenTest`)

```python
def test_sections_in_order(self):
    text = DESIGN.read_text(encoding="utf-8")
    heads = re.findall(r"^## (.+)$", text, re.M)
    self.assertEqual(heads, ["Overview", "Colors", "Typography", "Layout", "Shapes", "Components", "Do's and Don'ts"])
    self.assertEqual(front_matter()["version"], "alpha")

def test_tokens_match_root(self):
    self.assertEqual(root_vars(), expected_vars())   # 양방향: 빠진 것도, 남는 것도 실패

def test_spec_values(self):
    v = expected_vars()
    self.assertEqual(v["--ss-primary-bg"], "#0d99ff26")
    self.assertEqual(v["--ss-space-xl"], "24px")
    self.assertEqual(v["--ss-radius-full"], "999px")
    self.assertEqual(v["--ss-text-body"], "13px")
    self.assertEqual(v["--ss-device-tablet"], "768px")

def test_diff_colors_unchanged(self):
    v = expected_vars()
    self.assertEqual([v["--ss-" + k] for k in ("add", "mod", "mov", "del", "warn")],
                     ["#2fbf71", "#f5a623", "#b07cff", "#ff5c5c", "#ff8a3d"])

def test_component_values_are_refs(self):
    fm = front_matter()
    for name, props in fm["components"].items():
        for prop, val in props.items():
            m = re.fullmatch(r"\{(colors|spacing|rounded|typography)\.([\w-]+)\}", str(val))
            self.assertIsNotNone(m, f"{name}.{prop}")
            self.assertIn(m.group(2), fm[m.group(1)], f"{name}.{prop}")

def test_contrast_aa(self):
    c = front_matter()["colors"]
    for fg, bg in (("text", "bg"), ("text", "panel"), ("text", "raise"), ("text-dim", "bg"), ("text-dim", "panel"),
                   ("primary", "bg"), ("primary", "panel"), ("wire-text", "wire-bg")):
        self.assertGreaterEqual(contrast(c[fg], c[bg]), 4.5, f"{fg} on {bg}")
```

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v`
Expected: `DESIGN.md`가 없어 전부 ERROR.

- [ ] **Step 3: `DESIGN.md`를 쓰고 `viewer.css` 맨 위에 `:root { color-scheme: dark; --ss-…; }`를 더한다.** `:root`의 변수 순서는 `DESIGN.md` 앞머리 순서와 같게 한다.

- [ ] **Step 4: 통과 확인**

Run: 같은 명령. Expected: PASS. 이어서 `npx @google/design.md lint plugins/screen-spec/renderer/DESIGN.md`를 참고로 한 번 돌린다(CI에 넣지 않는다). 숫자 키나 8자리 hex 경고는 받아들이고, 형식 오류만 고친다.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/DESIGN.md plugins/screen-spec/renderer/assets/viewer.css tests/screen-spec/test_viewer_design.py
git commit -m "feat: #70 뷰어 DESIGN.md와 토큰 일치 테스트"
```

### Task 2: `viewer.css` 다시 쓰기와 원값 금지

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`:root` 아래 전부)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_top`, `_center`의 확대 버튼)
- Test: `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_html.py`

**Interfaces:**
- Consumes: Task 1의 `css_rules`, `front_matter`.
- Produces: 마크업 클래스 `ss-tool`(확대 버튼 4개), `ss-toggle`(상단 막대 체크 상자 `<label>` 2개), `ss-select`(`#ss-device`). Task 3의 패널 버튼도 `ss-tool`을 쓴다.

와이어프레임 규칙: 쉼표로 나눈 선택자 **하나하나가** `.ss-el`, `.ss-box`, `.ss-placeholder`, `.ss-field`, `.ss-btn`, `.ss-link-text` 중 하나를 담은 규칙. 이 목록은 테스트 안에 상수 `WIRE_MARKERS`로 고정한다. `.ss-missing` 규칙은 선택자를 `.ss-el .ss-missing`으로 바꿔 이 범위에 넣는다(지금 `.ss-missing`은 요소 안에서만 쓴다).

CSS 작성 기준:
- 뷰어 UI 규칙의 색·`font-size`·`border-radius`·`padding`·`margin`·`gap`은 `var(--ss-…)`만. 단계 밖 지금 값(배지 10px, 3·5·6px 여백)은 가까운 단계로 옮긴다.
- 레이어 들여쓰기: `data-depth` d(1~6)에 `padding-left: calc(var(--ss-space-md) * (d - 1) + var(--ss-space-sm))`(숫자는 펼쳐 쓴다).
- 와이어프레임 규칙은 크기 값을 지금 그대로 두고 색만 `--ss-wire-*`·`--ss-primary`·비교 색 토큰으로 바꾼다. 값 대응: `#fff`→`wire-bg`, `#e6e6e6`→`wire-block`, `#888`→`wire-line`, `#b33`→`wire-error`, `#36c`→`primary`, `#f90`→`primary`(1px), 비교 색→`add`/`mod`/`mov`/`del`/`warn`.
- `.ss-frame, .ss-before`: `background: var(--ss-wire-bg)`, `color: var(--ss-wire-text)`, `color-scheme: light`, 폭 `var(--ss-device-phone|small|tablet)`, `min-height: var(--ss-device-height)`.
- 기기 보기 "다크": `body.dark`은 `.ss-frame`과 `.ss-before`의 `filter: invert(1) hue-rotate(180deg)`만 남긴다.
- 현재 칸 테두리: `body:not(.is-compare) .ss-cell.is-current .ss-frame`에 `outline: 2px solid var(--ss-primary)`. 비교 모드에서는 쓰지 않는다(지금 규칙 유지).
- 버튼 모양: `.ss-tool`, `.ss-mode`, `.ss-tab`, `.ss-chip`, `.ss-check`, `.ss-fold`에 `appearance: none`, `font: inherit`, 토큰 바탕·테두리. 상태 어휘 밖의 모양(예: 누름 효과, 그림자, 그러데이션)은 만들지 않는다.
- 전이도: 위 "설계 문서에 없어서 이 계획이 정한 것"의 SVG 덮기. 현재 상태 노드는 `primary-bg` 바탕과 `primary` 선.

- [ ] **Step 1: 실패하는 테스트 쓰기**

`test_viewer_design.py`(`ViewerCssTest`):

```python
WIRE_MARKERS = (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text")
SIZED = ("font-size", "border-radius", "padding", "margin", "gap")   # padding-left 등 접두어 포함

def test_no_raw_colors(self):          # 와이어프레임 포함 :root 밖 전부
    for sel, body in css_rules(CSS.read_text(encoding="utf-8")):
        if sel.strip() == ":root": continue
        rest = re.sub(r"var\(--ss-[\w-]+\)", "", body)
        self.assertNotRegex(rest, r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", sel)

def test_no_raw_sizes_outside_wireframe(self):
    # SIZED 속성 값에서 var(--ss-…)를 지운 뒤 px/rem 수치는 0·1·2만 허용
    ...

def test_wire_markers_fixed(self):
    self.assertEqual(WIRE_MARKERS, (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text"))

def test_components_have_selectors(self):
    css = CSS.read_text(encoding="utf-8")
    for name in front_matter()["components"]:
        self.assertRegex(css, r"\.ss-" + re.escape(name) + r"(?![\w-])", name)

def test_frame_uses_wire_colors(self):
    body = dict(css_rules(CSS.read_text(encoding="utf-8")))[".ss-frame, .ss-before"]
    self.assertIn("background: var(--ss-wire-bg)", body)
    self.assertIn("color: var(--ss-wire-text)", body)

def test_dark_device_inverts_frames_only(self):
    dark = [s for s, _ in css_rules(CSS.read_text(encoding="utf-8")) if "body.dark" in s]
    self.assertEqual(dark, ["body.dark .ss-frame, body.dark .ss-before"])
```

`test_no_raw_sizes_outside_wireframe`의 본문은 위 주석대로 쓴다: 와이어프레임 규칙(선택자 하나하나가 `WIRE_MARKERS` 중 하나를 담음)은 건너뛰고, 선언마다 속성 이름이 `SIZED` 중 하나로 시작하면 값에서 `var(--ss-[\w-]+)`를 지운 뒤 `(?<![\w.-])(\d*\.?\d+)(px|rem)\b`의 수치가 `0`·`1`·`2`가 아니면 실패.

`test_render_html.py`(`RenderScreenTest`):

```python
def test_no_bare_buttons(self):
    head = self.out[:self.out.index('<div class="ss-stage">')]   # 와이어프레임 밖
    tail = self.out[self.out.index('<div class="ss-zoom">'):]
    for chunk in (head, tail):
        for tag in re.findall(r"<button[^>]*>", chunk):
            self.assertRegex(tag, r'class="ss-', tag)

def test_top_controls_have_component_classes(self):
    self.assertIn('<label class="ss-toggle"><input type="checkbox" id="ss-pin"> ID 핀</label>', self.out)
    self.assertIn('<select id="ss-device" class="ss-select" aria-label="기기 보기">', self.out)
    self.assertIn('<button type="button" class="ss-tool" data-zoom="fit">맞춤</button>', self.out)
```

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v` 와 `-p 'test_render_html.py'`
Expected: 새 테스트 FAIL(원값, 컴포넌트 `tool`·`toggle`·`select`, 프레임 색, 다크, 버튼 클래스).

- [ ] **Step 3: `_top`과 확대 막대 마크업에 클래스를 붙이고, `viewer.css`의 `:root` 아래를 위 기준대로 다시 쓴다.** 지금 규칙의 선택자는 모두 살린다(JS·스냅샷이 쓰는 클래스). 브레인스토밍 목업 `.superpowers/brainstorm/96914-1795745445/content/viewer-v6.html`을 배치·밀도 참고로 쓴다(값은 토큰만).

- [ ] **Step 4: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -v`
Expected: `test_renderer_version`만 FAIL(Task 5에서 고친다). `git status tests/screen-spec/snapshots`에 변경 없음.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/viewer.css plugins/screen-spec/scripts/screen_spec/render/html_viewer.py tests/screen-spec/test_viewer_design.py tests/screen-spec/test_render_html.py
git commit -m "feat: #70 viewer.css를 토큰으로 다시 쓰고 원값 금지 테스트"
```

### Task 3: 좁은 창에서 패널 접기

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_top`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`
- Test: `tests/screen-spec/test_render_html.py`, `tests/screen-spec/test_viewer_design.py`

**Interfaces:**
- Consumes: Task 2의 `.ss-tool`, `css_rules`.
- Produces: 마크업 `<button type="button" class="ss-tool" id="ss-panels" aria-expanded="false">패널</button>`(상단 막대의 `#ss-device` 바로 뒤). `body.is-panels-open`.

동작:
- JS: `#ss-panels`를 누르면 `body.is-panels-open`을 토글하고 `aria-expanded`를 맞춘다. 배율(`zoom`)과 `fit()`은 건드리지 않는다.
- CSS 기본: `#ss-panels { display: none; }`.
- `@media (max-width: 1099px)`: `#ss-panels`를 보인다. `.ss-main`은 `grid-template-columns: 1fr`, `position: relative`. `.ss-left`·`.ss-right`는 기본 `display: none`, `body.is-panels-open`이면 `position: absolute; top: 0; bottom: 0; z-index: 2`로 왼쪽(폭 260px)·오른쪽(폭 320px)에 겹친다. `.ss-center`는 열 하나를 다 쓴다.

- [ ] **Step 1: 실패하는 테스트 쓰기**

```python
# test_render_html.py RenderScreenTest
def test_panels_button(self):
    self.assertIn('<button type="button" class="ss-tool" id="ss-panels" aria-expanded="false">패널</button>', self.out)

# test_render_html.py ViewerAssetTest
def test_js_panels_toggle(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    start = js.index('getElementById("ss-panels")')
    block = js[start:start + 600]
    self.assertIn('"is-panels-open"', block)
    self.assertIn('"aria-expanded"', block)
    self.assertNotIn("setZoom", block)
    self.assertNotIn("fit(", block)

# test_viewer_design.py ViewerCssTest
def test_panels_overlay_only_when_narrow(self):
    css = CSS.read_text(encoding="utf-8")
    self.assertIn("@media (max-width: 1099px)", css)
    outside = css[:css.index("@media (max-width: 1099px)")]
    self.assertNotIn("is-panels-open", outside)
    self.assertIn("#ss-panels { display: none; }", outside)
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_*.py' -k panels -v` / Expected: 3개 FAIL.
- [ ] **Step 3: 위 동작대로 마크업, JS, CSS를 더한다.**
- [ ] **Step 4: 통과 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -v` / Expected: `test_renderer_version`만 FAIL.
- [ ] **Step 5: 커밋** — `git commit -am "feat: #70 창 폭 1100px 미만에서 좌우 패널 접기"`

### Task 4: #74 지적 세 가지 (JS)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Test: `tests/screen-spec/test_render_html.py` (`ViewerAssetTest`)

**Interfaces:**
- Consumes: 지금의 `revealCell`, `pickCell`, `stage`, 전역 `click` 처리, Space `keydown`.
- Produces: 변수 `overStage`(마우스가 `.ss-stage` 위에 있으면 `true`).

동작:
- Space: `stage`의 `pointerenter`·`pointerleave`(마우스만, `pointerType !== "touch"`)로 `overStage`를 맞춘다. `keydown`에서 입력 칸 검사 다음에 `if (!overStage) { return; }`. 마우스가 캔버스 밖(패널 위)이면 Space가 브라우저 기본 동작(스크롤)을 한다. `keyup`·`blur` 처리는 그대로.
- `revealCell`: 보이는 영역 오른쪽 끝을 `s.left + stage.clientLeft + stage.clientWidth`로 계산한다. `s.right`는 쓰지 않는다.
- 이름표: 전역 `click`에서 `select(null)` 전에 `if (t.closest(".ss-frame-label")) { pickCell(t); return; }`. 이름표를 누르면 선택은 그대로 두고 현재 상태만 바꾼다.

- [ ] **Step 1: 실패하는 테스트 쓰기**

```python
def test_space_only_over_stage(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    start = js.index('if (e.key === " ") { e.preventDefault(); body.classList.add("is-space"); }')
    guard = js[js.rfind("function", 0, start):start]
    self.assertIn("if (!overStage) { return; }", guard)
    self.assertIn('addEventListener("pointerleave"', js)

def test_reveal_cell_excludes_scrollbar(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    start = js.index("function revealCell(")
    body = js[start:js.index("\n  }\n", start)]
    self.assertIn("stage.clientLeft + stage.clientWidth", body)
    self.assertNotIn("s.right", body)

def test_label_click_keeps_selection(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    start = js.index('document.addEventListener("click"')
    handler = js[start:js.index("\n  });\n", start)]
    self.assertLess(handler.index('t.closest(".ss-frame-label")'), handler.index("select(null);\n      pickCell(t);"))
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v` / Expected: 새 테스트 3개 FAIL, `test_space_ignored_in_inputs` 등 기존 PASS.
- [ ] **Step 3: 위 동작대로 고친다.**
- [ ] **Step 4: 통과 확인** — 같은 명령, PASS.
- [ ] **Step 5: 커밋** — `git commit -am "fix: #74 Space 가로채기·칸 보임 판정·이름표 클릭 고치기"`

### Task 5: 렌더러 버전, 시각 검사, 브라우저 확인

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.5.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt`
- Modify: `tests/screen-spec/test_render_data.py` (`test_constants`의 `"0.4.0"` → `"0.5.0"`)
- Modify (검사 결과에 따라): `plugins/screen-spec/renderer/DESIGN.md`, `plugins/screen-spec/renderer/assets/viewer.css`

- [ ] **Step 1: 예시 렌더링**

#69 계획 Task 4 Step 4와 같은 방법으로 두 버전짜리 임시 저장소를 만들고 렌더링한다.

```bash
python3 -c "
import sys, tempfile; sys.path[:0] = ['tests/screen-spec', 'plugins/screen-spec/scripts']
from lintcase import make_repo, with_v010
root, _ = make_repo(tempfile.mkdtemp(), with_v010()); print(root)"
plugins/screen-spec/bin/screen-spec render --root <출력된 경로>
```

- [ ] **Step 2: `impeccable`·`antislop-ui` 시각 검사**

- `.claude/skills/impeccable/scripts/impeccable shot <검사 페이지 경로>`를 창 폭 1440px과 1000px에서 찍는다(옵션은 `impeccable shot --help`로 확인). 같은 페이지에 `impeccable detect`를 돌린다. `hooks on`은 쓰지 않는다. 실행 파일 내려받기가 막히면 멈추고 사용자에게 알린다.
- `.claude/skills/antislop-ui/SKILL.md`의 "UI Skill Checklist"를 `viewer.css`와 스크린샷에 대어 본다. Operate 모드(도구 UI) 기준이다: 정밀함과 절제.
- 고칠 것이 나오면 한 번에 모아 고친다. 토큰 값을 바꾸면 `DESIGN.md`와 `:root`를 같이 바꾸고 `test_viewer_design.py`를 다시 돌린다. 컴포넌트 목록 밖의 새 모양은 만들지 않는다. 검사 결과와 반영 여부를 PR 본문 "시각 검사" 절에 적는다.

- [ ] **Step 3: 브라우저 확인** (하나라도 틀리면 해당 Task로 돌아간다)

1. 검사 모드 1440px: 어두운 바탕, 흰 와이어프레임, 글자가 보인다. 현재 칸 이름표와 테두리가 `primary`. 브라우저 기본 버튼 모양이 없다.
2. 레이어 올림·선택, 요소 올림·선택이 상태 어휘대로 보인다. 숨은 요소 보기, ID 핀이 지금처럼 동작한다.
3. 전이도 노드와 선이 어두운 패널에서 보이고 현재 상태 노드가 강조된다.
4. 기기 보기 "다크": 프레임만 반전되고 뷰어는 그대로. 폰트 200%, 작은 폰, 태블릿이 지금처럼 동작한다.
5. 비교 탭과 `.diff.html`: as-is·to-be 머리, 변경 윤곽선과 범례 배지 색이 지금 값이고 배지 글자가 읽힌다.
6. 창 폭 1000px: 좌우 패널이 접히고 "패널" 버튼이 보인다. 버튼으로 두 패널이 캔버스 위에 열리고 닫힌다. 여닫아도 배율 표시가 그대로다. 연 채로 창을 1200px로 넓히면 패널이 제자리로 돌아오고 버튼이 숨는다.
7. #74: 마우스를 레이어 패널 위에 두고 Space를 누르면 패널이 스크롤된다. 캔버스 위에서는 Space+드래그 이동이 된다. 세로 스크롤바가 있을 때 맨 오른쪽 칸 칩을 누르면 칸이 스크롤바에 가리지 않는다. 다른 칸 이름표를 눌러도 선택이 유지된다.
8. 목록 페이지(`index.html`): 어두운 바탕에서 글자와 링크가 읽힌다(모양은 #71).

- [ ] **Step 4: 렌더러 버전 올리기**

`RENDERER_VERSION = "0.5.0"`, `test_constants`를 `"0.5.0"`으로 바꾼다.
Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_renderer_version.py' -v`
Expected: FAIL 메시지에 `0.5.0 <해시>`. `renderer-versions.txt` 끝에 그 줄을 더한다(지난 줄은 고치지 않는다).

- [ ] **Step 5: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec -v`
Expected: 전부 PASS. `git status tests/screen-spec/snapshots`에 변경 없음.

- [ ] **Step 6: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/__init__.py tests/screen-spec/renderer-versions.txt tests/screen-spec/test_render_data.py plugins/screen-spec/renderer/DESIGN.md plugins/screen-spec/renderer/assets/viewer.css
git commit -m "feat: #70 시각 검사 반영과 렌더러 0.5.0"
```
