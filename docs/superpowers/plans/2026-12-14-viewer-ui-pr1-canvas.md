# 뷰어 캔버스 B안 (#69) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 검사 캔버스가 상태마다 프레임 하나를 가로 한 줄에 나란히 보여 주고, 칩·전이도·해시·프레임 클릭으로 현재 상태를 바꾸며, 폭 기준 맞춤(하한 50%)과 드래그 이동을 지원한다.

**Architecture:** `html_viewer._center`가 상태마다 `.ss-cell`(이름표 + `.ss-frame` + 와이어프레임) 하나를 만든다. `viewer.js`는 검사 모드에서 모든 칸을 보이고 현재 칸만 표시하며, 비교 모드에서는 지금처럼 현재 상태 칸 하나만 보인다. 스타일은 배치에 필요한 최소한만 더한다(시각 디자인은 #70).

**Tech Stack:** Python 3 표준 라이브러리, `unittest`, 바닐라 JS(ES5 스타일, 지금 `viewer.js`와 같음), CSS.

**Spec:** `docs/superpowers/specs/2026-12-14-screen-viewer-ui-design.md` ("화면 구성", "캔버스", "비교 모드"의 "#69와 #72 사이", "테스트"의 구조(#69), "PR 나누기" 1행)

## Global Constraints

- 단일 파일, 외부 자원 0개. 같은 입력이면 바이트까지 같은 출력.
- JS는 마크업을 새로 만들지 않는다: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(`, `localStorage`, `fetch(` 금지(`test_js_contract`).
- 와이어프레임 요소 마크업과 `tests/screen-spec/snapshots/elements/`는 바뀌지 않는다.
- 비교 모드 동작은 바꾸지 않는다. `tests/screen-spec/snapshots/compare/`는 바뀌지 않는다.
- 패널 데이터 JSON(`#ss-data`)의 키와 값 모양은 바꾸지 않는다.
- `RENDERER_VERSION` `0.3.0` → `0.4.0`, `tests/screen-spec/renderer-versions.txt` 끝에 `0.4.0 <해시>`.
- 배율 범위 25~400%, 단계 10(지금 값). 맞춤 하한 50%.
- 드래그 이동 문턱 4px. 터치(`pointerType === "touch"`)는 다루지 않는다.
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec -v`

## Review Focus

1. 비교 모드(검사 페이지의 비교 탭, `.diff.html`)에서 칸이 여러 개 보이는 회귀: 현재 상태 칸 하나와 as-is 프레임만 보여야 한다. → Task 2 테스트 `test_compare_shows_one_cell`(JS 계약)과 Task 4 브라우저 확인.
2. 직전 버전에만 있는 상태(`.ss-cell.is-missing`)가 검사 모드 캔버스에 나타나는 것: 검사 모드에서는 늘 숨어야 한다. → Task 1 `test_missing_cell_starts_hidden`.
3. 드래그 뒤 손을 뗄 때 클릭이 나가 선택이 풀리거나 바뀌는 것: 4px 넘게 움직였으면 그 클릭을 버린다. → Task 3 브라우저 확인 항목.
4. 입력 칸(`INPUT`/`SELECT`)에서 Space를 누를 때 이동 모드가 켜지는 것: 입력 칸에서는 Space를 가로채지 않는다. → Task 3 JS 계약 테스트.
5. 상태가 하나뿐이거나 캔버스가 넓을 때 맞춤이 100% 위로 키우는 것: 맞춤은 100%를 넘지 않는다(내 판단: 설계는 하한만 정했다. 작은 화면을 크게 키우면 기기 크기 감각이 흐려진다). → Task 3 JS 계약 테스트.

---

### Task 1: 상태마다 칸 하나 (Python 마크업)

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_center`, 상수)
- Test: `tests/screen-spec/test_render_html.py`

**Interfaces:**
- Consumes: `screen_spec.lint.specdoc.STATE_LABELS` (`kind` → 한국어 라벨, `custom` 포함).
- Produces (Task 2·3과 #72가 쓰는 마크업):
  - `.ss-frames` 안에 (비교 가능하면 `compare_center` 결과, 지금과 같음) 다음 상태 순서대로 칸:
    `<div class="ss-cell" data-state="<id>"><p class="ss-frame-label"><b><id></b> <라벨></p><div class="ss-frame" data-state="<id>" data-version="<버전>">\n<section class="ss-wire" data-state="<id>">…</section>\n</div></div>`
  - 직전 버전에만 있는 상태: `<div class="ss-cell is-missing" data-state="<id>" hidden>` 안에 같은 구조, 와이어프레임 자리는 `<section class="ss-wire is-missing" data-state="<id>">이 버전에 없는 상태</section>`.
  - `kind`가 `STATE_LABELS`에 없으면 라벨은 `kind` 그대로, `kind`가 없으면 라벨 생략(`<b><id></b>`만).
  - 와이어프레임 `section`에는 더 이상 `hidden`이 없다.

- [ ] **Step 1: 실패하는 테스트 쓰기** (`RenderScreenTest`에 더한다)

```python
def test_one_cell_per_state(self):
    out = self.out
    cells = re.findall(r'<div class="ss-cell" data-state="([^"]+)">', out)
    self.assertEqual(cells, ["default", "loading", "check-failed", "offline"])
    self.assertEqual(len(re.findall(r'<div class="ss-frame" data-state="[^"]+" data-version="v0\.1\.0">', out)), 4)
    self.assertNotRegex(out, r'<section class="ss-wire" data-state="[^"]+" hidden>')

def test_frame_label(self):
    self.assertIn('<p class="ss-frame-label"><b>default</b> 기본</p>', self.out)
    self.assertIn('<p class="ss-frame-label"><b>check-failed</b> 에러(사용자가 해결 가능)</p>', self.out)

def test_missing_cell_starts_hidden(self):
    """직전 버전에만 있는 상태(empty)는 숨은 칸으로 그린다."""
    added = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 빈 상태 추가 | `+empty` |",
                 model_sub=[("states:\n", "states:\n  - id: empty\n    kind: empty\n")], base=with_v010())
    removed = bump("v0.1.2", "| v0.1.2 | 2026-11-29 | 빈 상태 삭제 | `-empty` |",
                   model_sub=[("  - id: empty\n    kind: empty\n", "")], base=added)
    out = render_screen(collect(removed).inputs[3])
    cell = re.search(r'<div class="ss-cell is-missing" data-state="empty" hidden>.*?</div></div>', out, re.S).group(0)
    self.assertIn('<section class="ss-wire is-missing" data-state="empty">이 버전에 없는 상태</section>', cell)
    self.assertIn('<p class="ss-frame-label"><b>empty</b> 빈</p>', cell)
```

`bump`는 `lintcase`에서 가져온다(`from lintcase import M2, bump, with_v010`). `collect`는 이 파일이 이미 `test_render_data`에서 가져온다. 개정 이력 행 형식이 lint에 걸려 `collect`가 그 버전을 빼면, `test_render_compare.test_missing_state_in_before`가 쓰는 행 형식에 맞춘다.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v`
Expected: 새 테스트 3개 FAIL, 나머지 PASS.

- [ ] **Step 3: `_center(inp, d) -> str` 고치기** — 위 Interfaces의 마크업을 만든다. `_cell(st_id: str, kind: str | None, version_label: str, inner: str, missing: bool) -> str` 도우미를 같은 파일에 둔다. 칩 줄(`.ss-tabs`)·범례·확대 막대·안내·`center-bottom`은 지금 그대로.

- [ ] **Step 4: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -v`
Expected: `test_renderer_version`만 FAIL(Task 4에서 고친다), 나머지 PASS. 특히 `test_meta_and_shape`(`class="ss-wire"` 4개), `test_render_compare` 전체, 요소 스냅샷 테스트가 PASS.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/html_viewer.py tests/screen-spec/test_render_html.py
git commit -m "feat: #69 상태마다 캔버스 칸 하나로 그리기"
```

### Task 2: 현재 상태와 칸 (JS)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Test: `tests/screen-spec/test_render_html.py` (`ViewerAssetTest`)

**Interfaces:**
- Consumes: Task 1의 `.ss-cell[data-state]`, `.ss-cell.is-missing`.
- Produces: `cells`(모든 `.ss-cell`), `function cellOf(id)`(그 상태의 `.ss-cell` 또는 `null`), `function revealCell(id)`(칸이 보이게 `.ss-stage`를 스크롤). Task 3이 `revealCell`과 `stage`를 쓴다.

동작:
- `states` = `.ss-cell:not(.is-missing)`의 `data-state`, `compareStates` = 모든 `.ss-cell`의 `data-state`(지금 `.ss-wire` 기준을 칸 기준으로 바꾼다).
- `applyState(id)`: 칸마다 `is-current` 토글. 검사 모드: `is-missing` 칸만 `hidden`, 나머지는 보인다. 비교 모드: 현재 상태 칸만 보이고 나머지 `hidden`(지금 동작과 같은 모양). `beforeWires` 처리는 그대로. 검사 모드에서 `revealCell(id)`.
- `applyMode`가 바뀌면 `applyState(current)`를 다시 불러 칸 보이기를 맞춘다.
- 클릭: `.ss-cell` 안의 요소를 누르면 `select(요소)` 뒤 그 칸이 현재 상태가 아니면 `gotoState(칸)`. 칸 안의 빈 곳이면 `select(null)` 뒤 `gotoState(칸)`. 레이어·검사·이력 칩에서 고르면 현재 상태를 바꾸지 않는다(지금과 같음). 비교 모드에서는 칸 클릭으로 상태를 바꾸지 않는다.
- `revealCell(id)`: `cell.scrollIntoView({ block: "nearest", inline: "nearest" })`.
- 비교 모드 변경 클래스 선택자(`.ss-wire .ss-el`)는 그대로 둔다(모든 칸의 요소에 붙는다; 보이는 칸은 하나다).

- [ ] **Step 1: 실패하는 테스트 쓰기**

```python
def test_js_cells(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    for needle in ('".ss-cell:not(.is-missing)"', "function cellOf(", "function revealCell(", '"is-current"'):
        self.assertIn(needle, js)
    self.assertNotIn('stateIds(".ss-wire', js)
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v` / Expected: `test_js_cells` FAIL.
- [ ] **Step 3: 위 동작대로 `viewer.js` 고치기.**
- [ ] **Step 4: 통과 확인** — 같은 명령, `test_js_cells`와 `test_js_contract` PASS.
- [ ] **Step 5: 커밋** — `git commit -am "feat: #69 칸 단위로 현재 상태 바꾸기"`

### Task 3: 맞춤과 드래그 이동 (JS)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js`
- Test: `tests/screen-spec/test_render_html.py` (`ViewerAssetTest`)

**Interfaces:**
- Consumes: Task 2의 `stage`, `cellOf`.
- Produces: 상수 `FIT_MIN = 50`, `FIT_MAX = 100`, `DRAG_SLOP = 4`. `function fit()`.

동작:
- `fit()`: `frame`(`.ss-frames`)의 폭만 본다. `z = (stage.clientWidth - 24) / frame.offsetWidth * 100`을 `[FIT_MIN, FIT_MAX]`로 자른다. `z`가 `FIT_MIN`에서 잘렸으면 `setZoom` 뒤 기본 상태 칸(`data.default_state`)의 왼쪽이 캔버스 왼쪽에 오게 `stage.scrollLeft`를 맞춘다.
- 처음 열 때 `applyHash()` 다음에 `fit()` 한 번. 창 크기가 바뀌어도 다시 부르지 않는다. "맞춤" 버튼은 `fit()`.
- 이동: `stage`에서 `pointerdown`(왼쪽 버튼, `pointerType !== "touch"`)이 빈 캔버스(`.ss-frame` 밖)이거나 Space가 눌린 상태면 이동 후보. `pointermove`에서 누른 곳부터 `DRAG_SLOP`px 넘게 움직이면 이동 시작: `setPointerCapture`, `stage.scrollLeft/Top`을 움직인 만큼 바꾸고 `stage`에 `is-panning`. `pointerup`에서 이동했으면 다음 `click` 하나를 캡처 단계에서 막는다(`stopPropagation`, `preventDefault`).
- Space: `keydown`에서 대상이 `INPUT`/`SELECT`/`TEXTAREA`가 아니고 `e.key === " "`면 `preventDefault` 하고 `body`에 `is-space`; `keyup`에서 뗀다. `blur` 때도 뗀다.

- [ ] **Step 1: 실패하는 테스트 쓰기**

```python
def test_js_fit_and_pan(self):
    js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    for needle in ("FIT_MIN = 50", "FIT_MAX = 100", "DRAG_SLOP = 4", "pointerdown", "setPointerCapture",
                   'pointerType === "touch"', '"is-panning"', '"is-space"'):
        self.assertIn(needle, js)
    fit_body = js[js.index("function fit()"):js.index("}", js.index("function fit()") + 200)]
    self.assertNotIn("clientHeight", fit_body)
```

- [ ] **Step 2: 실패 확인** — `test_js_fit_and_pan` FAIL.
- [ ] **Step 3: 위 동작대로 구현.** 지금 `fit()`의 높이 비교는 지운다.
- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v` PASS.
- [ ] **Step 5: 커밋** — `git commit -am "feat: #69 폭 기준 맞춤과 드래그 이동"`

### Task 4: 최소 스타일, 렌더러 버전, 브라우저 확인

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.4.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt`

CSS(지금 색·크기 체계 안에서, 새 토큰 없이):
- `.ss-cell { flex: none; }`, `.ss-cell[hidden] { display: none; }`
- `.ss-frame-label { margin: 0 0 4px; font-size: 11px; color: #666; } .ss-frame-label b { color: #222; }`, `.ss-cell.is-current .ss-frame-label b { color: #36c; }`, `.ss-cell.is-current .ss-frame { outline: 2px solid #36c; outline-offset: 3px; }`
- 비교 모드에서는 `.ss-frame-label`을 감춘다(as-is/to-be 머리가 이미 있다): `body.is-compare .ss-frame-label { display: none; }`
- `.ss-stage.is-panning, body.is-space .ss-stage { cursor: grab; } .ss-stage.is-panning { cursor: grabbing; user-select: none; }`
- `.ss-wire[hidden]` 규칙은 `.ss-wire-before`가 아직 쓰므로 남긴다.

- [ ] **Step 1: CSS 더하기.**
- [ ] **Step 2: `RENDERER_VERSION = "0.4.0"`으로 올리고 해시 기록**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_renderer_version.py' -v`
Expected: FAIL 메시지에 `<새 버전> <해시>`가 나온다. `renderer-versions.txt` 끝에 `0.4.0 <그 해시>`를 더한다.

- [ ] **Step 3: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec -v`
Expected: 전부 PASS. `snapshots/compare/`, `snapshots/elements/` 파일이 바뀌지 않았다(`git status`로 확인).

- [ ] **Step 4: 브라우저 확인** — 예시 저장소를 렌더링해 연다.

두 버전이 있어야 비교 모드를 볼 수 있으므로 테스트 도우미로 임시 저장소를 만든다.

```bash
python3 -c "
import sys, tempfile; sys.path[:0] = ['tests/screen-spec', 'plugins/screen-spec/scripts']
from lintcase import make_repo, with_v010
root, _ = make_repo(tempfile.mkdtemp(), with_v010()); print(root)"
plugins/screen-spec/bin/screen-spec render --root <출력된 경로> && open <출력된 경로>/build/screens/index.html
```

`make_repo`가 돌려주는 루트가 예시 저장소 위치와 다르면(`subdir`) `--root`를 그 예시 폴더로 준다.

확인할 것(하나라도 틀리면 Task 2·3으로 돌아간다):
1. 검사 모드: 상태 칸이 가로 한 줄, 이름표, 현재 칸 테두리. 처음 열면 폭 맞춤(100% 이하).
2. 칩·전이도 노드를 누르면 그 칸으로 스크롤되고 현재 상태가 바뀐다. `#<상태>` 해시로 열어도 같다.
3. 다른 칸의 요소를 누르면 그 칸이 현재 상태가 되고, 같은 요소가 모든 칸에서 선택 표시.
4. 빈 캔버스 드래그, Space+드래그로 이동. 드래그 뒤 선택이 바뀌지 않는다. 선택 상자에서 Space가 이동을 켜지 않는다.
5. 비교 탭과 `.diff.html`: as-is 한 장 + to-be 한 장, 상태 칩으로 바뀐다. 직전 버전에만 있는 상태는 to-be 자리에 "이 버전에 없는 상태".
6. 기기 보기 태블릿: 칸이 줄을 바꾸지 않고, 맞춤이 50%에서 멈추며 기본 상태 칸이 왼쪽에 온다.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/viewer.css plugins/screen-spec/scripts/screen_spec/render/__init__.py tests/screen-spec/renderer-versions.txt
git commit -m "feat: #69 캔버스 칸 최소 스타일과 렌더러 0.4.0"
```
