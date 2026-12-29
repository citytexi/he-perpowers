# 화면 뷰어 리뷰 지적 정리 2 (#84) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** #83·#85·#86·#88·#89·#90에서 넘긴 지적 중 고치기로 한 것을 고치고, 렌더러를 0.14.0으로 올린다.

**Architecture:** 흐름 바는 `render/flow.py`(데이터)와 `render/html_viewer.py`(마크업), 나머지는 `renderer/assets/viewer.{css,js}`와 `index.js` 쪽 CSS를 고친다. 출력 경로·NFC 사본은 `render/source.py`의 것 하나로 모은다. 렌더러 버전과 스냅샷은 마지막 작업에서 한 번 갱신한다.

**Tech Stack:** Python 3 unittest(`tests/screen-spec`), ES5 스타일 `viewer.js`, node:test + jsdom(`tests/screen-spec/js`), CSS 토큰(`DESIGN.md`).

**Spec:** `docs/superpowers/specs/2026-12-18-viewer-review-followups-2-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 같은 입력이면 바이트까지 같은 출력. `--screen` 일부 렌더도 같은 바이트.
- 색·간격·글자 크기는 `DESIGN.md` 토큰(`--ss-*`)으로. 토큰·컴포넌트를 바꾸면 `DESIGN.md`와 `viewer.css` `:root`를 같이.
- 화면 모델 형식, `raw/`, 비교 계산(`model/diff.py`, `compare.py`), 패널 데이터 기존 키의 뜻은 바꾸지 않는다.
- 출력 경로 규칙(`source.out_rel`)의 결과는 바꾸지 않는다.
- 렌더러 버전 0.13.0 → 0.14.0, `tests/screen-spec/renderer-versions.txt`에 줄을 더한다. Task 1~5 동안 `test_renderer_version`은 실패해도 된다. Task 6에서 맞춘다.
- 화면을 바꾸므로 마지막에 디자인 스킬(impeccable, antislop-ui)로 검토한다.

## Review Focus

1. 표시 이름 표에 없는 `transition` 값(예: `fade`): 모델 값 그대로 보이고 예외 없음. → Task 1 `test_flow_unknown_transition_as_is`.
2. `when`이 `0`·`false`: 빈 값으로 버리지 않고 `"0"`·`"false"`로 보임. → Task 1 `test_flow_scalar_when`.
3. NFD로 저장된 화면 폴더의 흐름 링크·비교 페이지 경로: 사본 정리 뒤에도 같은 경로. → Task 3 기존 NFD 테스트 + 스냅샷 불변.
4. 삭제된 요소의 옛 부모가 지금 버전에서 다른 부모 아래로 옮겨졌을 때: 옛 사슬만 칠함. → Task 5 `removed row uses old chain`.
5. 레이어 이름에 `"`·`<`가 들어 있을 때 `title` 속성이 깨지지 않음. → Task 5 `test_layer_name_title_escaped`.

---

### Task 1: 흐름 바 데이터와 마크업

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/flow.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_flow_node`, `_flow_when`, `_flow_chip`, `_flow_col`, `_flow_body`)
- Test: `tests/screen-spec/test_render_html.py` (흐름 바 테스트 묶음, `flow_bar()` 근처)

**Interfaces:**
- Produces:
  - `flow.LABELS: dict[str, str]` — 모델 값 → 표시 이름. 줄: `"external": "앱 밖"`, `"push": "쌓기"`, `"replace": "바꾸기"`, `"modal": "모달"`, `"reset": "처음부터"`. 주석에 "값 하나에 줄 하나. 기존 키의 뜻은 바꾸지 않는다"를 단다.
  - `flow.label(value: str) -> str` — `LABELS.get(value, value)`.
  - `flow._text(value) -> str | None`: `str`은 그대로, `bool`은 `"true"`/`"false"`, `int`·`float`은 `str(value)`, 그 밖은 `None`. (`bool`을 `int`보다 먼저 본다.)
  - 마크업(Task 2 CSS가 기댄다):
    - 칸 머리: `<p class="ss-flow-head">진입 <span class="ss-flow-count">N</span></p>`, `다음 화면 <span class="ss-flow-count">N</span>`. N은 그 칸의 줄 수. 줄이 없으면 개수 span 없이 지금과 같다.
    - 이 화면 칸: `<div class="ss-flow-col is-me"><p class="ss-flow-head">이 화면</p>{지금의 me span}</div>`.
    - 조건: `<span class="ss-flow-when" tabindex="0" title="…">…</span>`.
    - 외부 노드 글자: `esc(flow.label("external"))`. 원래 값은 `data-kind="external"`에 남는다. 전환 칩 글자: `flow.label(transition)`, 원값은 `data-transition="…"`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_flow_labels(self):              # 기존 test_flow_bar_nodes 픽스처
    bar = self.bar
    self.assertEqual(bar.count('<span class="ss-flow-tr" data-transition="replace">바꾸기</span>'), 2)
    self.assertIn('data-kind="external">', bar)
    self.assertNotIn('>external<', bar)
    self.assertIn('앱 밖', bar)

def test_flow_heads_count_and_me(self):
    self.assertRegex(self.bar, r'<p class="ss-flow-head">진입 <span class="ss-flow-count">\d+</span></p>')
    self.assertRegex(self.bar, r'<p class="ss-flow-head">다음 화면 <span class="ss-flow-count">\d+</span></p>')
    self.assertIn('<div class="ss-flow-col is-me"><p class="ss-flow-head">이 화면</p><span class="ss-flow-node is-current"', self.bar)

def test_flow_when_focusable(self):
    self.assertIn('<span class="ss-flow-when" tabindex="0" title="앱 아이콘으로 실행">', self.bar)

def test_flow_scalar_when(self):         # flow._rows 직접
    rows = flow._rows({"when": 0, "to": "A-002"}, "to", {}, True)
    self.assertEqual(rows[0]["when"], "0")
    self.assertEqual(flow._rows({"when": False, "to": "A-002"}, "to", {}, True)[0]["when"], "false")
    self.assertIsNone(flow._rows({"when": ["x"], "to": "A-002"}, "to", {}, True)[0]["when"])

def test_flow_unknown_transition_as_is(self):
    self.assertEqual(flow.label("fade"), "fade")
```

기존 `test_flow_bar_nodes`의 `ss-flow-tr">replace<`·`ss-flow-head">진입<` 단정은 새 마크업에 맞게 고친다.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest tests.screen-spec.test_render_html -k flow` (또는 `cd tests/screen-spec && python3 -m unittest test_render_html -k flow`)
Expected: 새 테스트 FAIL.

- [ ] **Step 3: 구현** — 위 Interfaces대로. `flow.py` 모듈 설명에 `LABELS`를 더하는 법을 한 줄 적는다.

- [ ] **Step 4: 통과 확인** — Step 2 명령, PASS.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render/flow.py plugins/screen-spec/scripts/screen_spec/render/html_viewer.py tests/screen-spec/test_render_html.py
git commit -m "feat: #84 흐름 바에 한국어 이름, 칸 머리 개수, 키보드로 읽는 조건"
```

### Task 2: 흐름 바 배치와 낮은 뷰포트

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (흐름 바 절, `.ss-stage`, `[data-slot="center-bottom"]`)
- Modify: `plugins/screen-spec/renderer/DESIGN.md` (흐름 바 컴포넌트 문장)
- Test: `tests/screen-spec/test_viewer_design.py` (`ViewerCssTest`)

**Interfaces:**
- Consumes: Task 1 마크업(`.ss-flow-col.is-me`, `.ss-flow-count`, `.ss-flow-when[tabindex]`).
- 정한 값:
  - 조건 열 정렬: `.ss-flow-col.is-in, .ss-flow-col.is-out { display: grid; }`, 진입은 `grid-template-columns: minmax(0, 1fr) auto`, 다음은 `auto minmax(0, 1fr)`. `.ss-flow-row { display: contents; }`. 머리·"없음"은 `grid-column: 1 / -1`. 이렇게 하면 한 칸의 조건이 한 열에 줄 맞춰 선다.
  - 잘린 조건 펼치기: `.ss-flow-when:focus, .ss-flow-when:hover { -webkit-line-clamp: unset; }`(지금 2줄 자르기 규칙을 끄는 쪽) + `:focus-visible` 윤곽 `2px solid var(--ss-primary)`.
  - `.ss-stage { min-height: calc(var(--ss-space-xl) * 8); }`, `[data-slot="center-bottom"] { flex: 0 1 auto; min-height: 0; }`, `.ss-flow-bar { max-height: 100% }`은 두지 않고 지금 `max-height`를 유지한다. 창이 낮으면 바닥 칸이 줄고 흐름 바가 자기 안에서 스크롤한다.
  - `.ss-flow-count { color: var(--ss-text-dim); font-variant-numeric: tabular-nums; }`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_flow_when_column_aligned(self):
    r = dict(self.rules())
    self.assertIn("display: contents", r[".ss-flow-row"])
    self.assertIn("grid-template-columns: minmax(0, 1fr) auto", r[".ss-flow-col.is-in"])
    self.assertIn("grid-template-columns: auto minmax(0, 1fr)", r[".ss-flow-col.is-out"])

def test_flow_when_expands_on_focus(self):
    r = dict(self.rules())
    self.assertIn("-webkit-line-clamp: unset", r[".ss-flow-when:focus, .ss-flow-when:hover"])

def test_stage_min_height(self):
    r = dict(self.rules())
    self.assertIn("min-height: calc(var(--ss-space-xl) * 8)", r[".ss-stage"])
    self.assertIn("flex: 0 1 auto", r['[data-slot="center-bottom"]'])
```

- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec && python3 -m unittest test_viewer_design -k flow -k stage`, FAIL.
- [ ] **Step 3: 구현** — 위 값대로. `DESIGN.md` 흐름 바 문장에 "칸 머리에 개수, 조건은 한 열로 맞추고 포커스·호버로 펼친다"를 더한다. `test_viewer_design`의 `DESIGN.md`↔CSS 대조가 통과해야 한다.
- [ ] **Step 4: 통과 확인** — `python3 -m unittest test_viewer_design`, PASS.
- [ ] **Step 5: 커밋** — `feat: #84 흐름 바 조건 열 정렬과 캔버스 최소 높이`

### Task 3: 출력 경로·NFC 사본 정리

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/flow.py` (`unicodedata` 직접 호출 → `source.nfc`)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/source.py` (`target_of(targets, value) -> FlowTarget | None` 추가)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_flow_href`가 `source.target_of` 사용)
- Modify: `plugins/screen-spec/scripts/screen_spec/diff_cmd.py` (`OUT_DIR`, `_nfc` 삭제 → `source.OUT_DIR`, `source.nfc`)
- Modify: `plugins/screen-spec/scripts/screen_spec/render_cmd.py` (`_nfc` 삭제 → `source.nfc`)

**Interfaces:**
- Produces: `source.target_of(targets: dict, value: str) -> FlowTarget | None` — `targets.get(nfc(value))`. `flow.flow_kind`, `flow._rows`, `html_viewer._flow_href`가 이것을 쓴다.
- `flow.py`가 `source`를 import할 때 순환 import가 생기면 `target_of`를 `flow.py`에 두고 `html_viewer`가 `flow.target_of`를 쓴다. 어느 쪽이든 조회 함수는 하나다.

- [ ] **Step 1: 사본이 없음을 지키는 테스트 작성** — `tests/screen-spec/test_render_cmd.py`:

```python
def test_no_out_dir_or_nfc_copies(self):
    for mod in (diff_cmd, render_cmd):
        self.assertFalse(hasattr(mod, "_nfc"), mod.__name__)
    self.assertIs(diff_cmd.source.OUT_DIR, source.OUT_DIR)
    self.assertFalse("OUT_DIR = \"build/screens/\"" in (PLUGIN / "scripts/screen_spec/diff_cmd.py").read_text())
```

- [ ] **Step 2: 실패 확인** — `python3 -m unittest test_render_cmd -k copies`, FAIL.
- [ ] **Step 3: 구현** — 사본을 지우고 호출을 바꾼다. `render_cmd.OUT_DIR = source.OUT_DIR` 별칭은 다른 모듈·테스트가 쓰면 남긴다(`grep -rn "render_cmd.OUT_DIR"`로 확인).
- [ ] **Step 4: 출력 불변 확인** — `python3 -m unittest discover -s tests/screen-spec -p 'test_*.py'`에서 `test_renderer_version` 말고 모두 PASS. 스냅샷 갱신 없이 통과해야 한다(경로·바이트 불변).
- [ ] **Step 5: 렌더 중 예외 확인** — 설계 6번은 지금 동작으로 충족된다: 렌더 예외는 `오류` 줄과 종료 코드 1로 알린다(`test_render_cmd.test_backend_exception_isolated`). 코드 변경 없음. 이 테스트가 PASS인지만 본다.
- [ ] **Step 6: 커밋** — `refactor: #84 출력 경로·NFC·흐름 대상 조회를 source 하나로`

### Task 4: 바닥 줄 안내, 해시·모드 테스트, 이력 다듬기

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py:165` (`.ss-help`에 `title`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`.ss-help`에서 `pointer-events: none` 삭제, `.ss-hist-row::before`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.js:740` (`kind`가 비면 태그 생략)
- Test: `tests/screen-spec/js/hash.test.mjs`, `tests/screen-spec/js/history.test.mjs`, `tests/screen-spec/test_render_compare.py`, `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_html.py`

**Interfaces:**
- 바닥 줄: `<p class="ss-help" title="{같은 문장}">{문장}</p>`. 문장은 상수 하나(`HELP_TEXT`)로 두고 두 곳에 쓴다.
- 이력 선: `.ss-hist-row::before`의 `left: calc(var(--ss-space-xs) - 0.5px)`(점 중심 4px과 1px 선 중심을 맞춘다). `bottom` 앞에 주석: "행 간격만큼 아래로 늘려 다음 행 점까지 잇는다".

- [ ] **Step 1: 실패하는 테스트 작성**

```js
// hash.test.mjs
test("first version page reads compare hash as inspect", async () => {
  const { window } = await open("first.html", { hash: "compare/x" });
  await tick();
  assert.equal(window.location.hash, "#default");
});
// history.test.mjs
test("row without kind has no empty tag", async () => {
  const { document } = await open("inspect.html", { data: (o) => { delete o.history.rows[0].kind; } });
  const head = document.querySelector('[data-panel-body="history"] .ss-hist-row .ss-hist-head');
  assert.ok([...head.querySelectorAll(".ss-tag")].every((t) => t.textContent !== ""));
});
```

```python
# test_render_compare.py: test_mode_tabs_from_panels가 마크업만 본다
markup = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
self.assertEqual(re.findall(r'data-mode="(\w+)"', markup), ["inspect", "compare"])
# test_render_html.py
def test_help_has_title(self):
    self.assertRegex(self.out, r'<p class="ss-help" title="([^"]+)">\1</p>')
# test_viewer_design.py
def test_help_readable(self):
    self.assertNotIn("pointer-events", dict(self.rules())[".ss-help"])
def test_hist_line_centered(self):
    self.assertIn("left: calc(var(--ss-space-xs) - 0.5px)", dict(self.rules())[".ss-hist-row::before"])
```

`harness.mjs` `open`의 `data` 옵션 모양(함수인지 객체인지)은 기존 `history.test.mjs` 사용례를 따른다.

- [ ] **Step 2: 실패 확인** — `cd tests/screen-spec/js && npm test`, Python은 해당 모듈 `-k`. `first version...` 테스트는 지금 코드 경로가 맞으므로 처음부터 PASS일 수 있다(빠진 것은 테스트뿐이었다). 나머지는 FAIL.
- [ ] **Step 3: 구현**
- [ ] **Step 4: 통과 확인** — 같은 명령, PASS. 픽스처를 다시 만들어야 하면 `render_fixtures.py` 사용법(파일 머리 주석)을 따른다.
- [ ] **Step 5: 커밋** — `fix: #84 바닥 줄 안내 title, 이력 선 정렬, 빈 종류 태그`

### Task 5: 와이어프레임·목록 표·레이어

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`.ss-box`, 가로 배치 절, 핀·글자표 절 193~198줄, `.ss-index-table`)
- Modify: `plugins/screen-spec/renderer/DESIGN.md` (238·240줄 배치·핀 문장)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/layer_icons.py` (`_NOT_KINDS`에 `"screen"`)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` (`_layer_row`에 `title`, `layer_rows`·`_removed_row`에 `data-chain`)
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (`markAncestors`)
- Modify: `tests/screen-spec/js/render_fixtures.py` (픽스처 `moved.html`)
- Test: `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_html.py`, `tests/screen-spec/js/layers.test.mjs`

**Interfaces / 정한 값:**
- 핀과 윗 요소 윤곽: `.ss-box`의 `gap`을 `var(--ss-space-lg)` → `var(--ss-space-xl)`(24px). 핀은 요소 위 4~16px, 윗 요소 윤곽 띠는 윗 요소 아래 0~4px이라 간격이 20px 이상이어야 겹치지 않는다. `padding`은 `lg` 그대로(첫 자식 핀 4~16px이 16px 여백 안에 든다). `DESIGN.md` 240줄 "간격과 여백이 `lg`라" 문장을 이 계산으로 바꾼다.
- 넓은 가로 줄: `.ss-box.direction-horizontal { flex-wrap: wrap; }`. 스크롤로 두면 그 줄 안 핀·윤곽이 잘리므로 다음 줄로 감는다(설계 문서도 이렇게 고친다).
- `custom` 가로 폭: `.ss-box.direction-horizontal > .ss-el.ss-custom { flex: 1 1 0; }`. `DESIGN.md` 238줄 두 목록(세로 채움, 가로 나눔)에 "예외(custom)"를 넣는다.
- 핀 선언 중복: 공통 위치·모양 선언을 `.ss-el.is-unspecified::before, body.show-ids .ss-el[data-el]::before { … }` 한 규칙으로 모으고, 두 원래 규칙에는 `content`·`background`·`color`만 남긴다.
- 아이콘·로딩 핀: `.ss-el.ss-icon::before, .ss-el.ss-loading::before { left: 50%; transform: translateX(-50%); }`. 위 공통 규칙보다 뒤에 둔다.
- 목록 표: `.ss-index-table { overflow-x: auto; }`, `.ss-index-table table { min-width: 18em; }`. 18은 `index.js` `MIN_EM` 값의 합이다.
- 레이어 이름: `<span class="ss-layer-name" title="{esc(label)}">`. 모든 줄(화면 줄·삭제 줄 포함).
- 삭제 줄 사슬: `_removed_row`가 `data-chain="{부모 ID} {조부모 ID} …"`(가까운 순, 공백 구분)을 단다. 사슬은 `cmp["before"]["layers"]`의 `parent`로 옛 트리를 거슬러 구한다. 함수: `html_viewer._before_chain(before_layers: list[dict], el_id: str) -> list[str]`. `markAncestors(row)`는 `row`에 `data-chain`이 있으면 그 ID들만 칠하고(화면 줄 포함), 없으면 지금처럼 `parentOf`로 거슬러 간다.
- 픽스처 `moved.html`: 직전 버전 `outer > mid > gone`, 지금 버전은 `gone`을 지우고 `mid`를 `other` 아래로 옮긴다. `removed_input()` 옆에 `moved_input()`으로 만든다.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
# test_viewer_design.py
def test_box_gap_clears_pin(self):
    self.assertIn("gap: var(--ss-space-xl)", dict(self.rules())[".ss-box"])
def test_horizontal_wraps_and_custom_grows(self):
    r = dict(self.rules())
    self.assertIn("flex-wrap: wrap", r[".ss-box.direction-horizontal"])
    self.assertIn("flex: 1 1 0", r[".ss-box.direction-horizontal > .ss-el.ss-custom"])
def test_pin_position_declared_once(self):
    hits = [s for s, b in self.rules() if "bottom: calc(100% + 4px)" in b]
    self.assertEqual(hits, [".ss-el.is-unspecified::before, body.show-ids .ss-el[data-el]::before"])
def test_icon_loading_pin_centered(self):
    self.assertIn("left: 50%", dict(self.rules())[".ss-el.ss-icon::before, .ss-el.ss-loading::before"])
def test_index_table_scrolls(self):
    r = dict(self.rules())
    self.assertIn("overflow-x: auto", r[".ss-index-table"])
    em = sum(int(x) for x in re.findall(r"\d+", re.search(r"MIN_EM\s*=\s*\{([^}]*)\}", INDEX_JS).group(1)))
    self.assertIn(f"min-width: {em}em", r[".ss-index-table table"])
# test_render_html.py
def test_screen_kind_gets_default_icon(self):
    self.assertEqual(layer_icons.icon_key("screen"), "default")
def test_layer_name_title_escaped(self):   # 이름 'a"<b' 인 요소 하나 넣은 모델
    self.assertIn('<span class="ss-layer-name" title="a&quot;&lt;b">a&quot;&lt;b</span>', out)
def test_before_chain(self):
    layers = [{"id": "outer", "parent": None}, {"id": "mid", "parent": "outer"}, {"id": "gone", "parent": "mid"}]
    self.assertEqual(html_viewer._before_chain(layers, "gone"), ["mid", "outer"])
```

```js
// layers.test.mjs
test("removed row uses old chain", async () => {
  const { document, click } = await open("moved.html", { hash: "compare/default" });
  click(document.querySelector('.ss-layer.is-removed[data-el="gone"]'));
  assert.deepEqual(ancestors(document).sort(), ["(screen)", "mid", "outer"].sort());
});
```

`MIN_EM` 모양이 객체가 아니면 정규식을 그 모양에 맞춘다(`index.js`에서 확인). `test_icon_key`의 기존 단정과 충돌하면 `"screen"` 줄을 고친다.

- [ ] **Step 2: 실패 확인** — Python `-k` 각 테스트, `npm test`. FAIL.
- [ ] **Step 3: 구현** — 위 값대로. `DESIGN.md`↔CSS 대조 테스트가 통과하도록 문장·컴포넌트 값을 같이 고친다.
- [ ] **Step 4: 통과 확인** — `python3 -m unittest discover -s tests/screen-spec`(`test_renderer_version`·스냅샷 실패는 Task 6에서), `npm test` PASS.
- [ ] **Step 5: 커밋** — `feat: #84 와이어프레임 핀 간격·가로 줄 감기, 목록 표 스크롤, 레이어 옛 사슬`

### Task 6: 렌더러 0.14.0, 스냅샷, 디자인 검토

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.14.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt`
- Modify: `tests/screen-spec/snapshots/**`

- [ ] **Step 1: 렌더러 버전** — `RENDERER_VERSION = "0.14.0"`.

Run: `cd tests/screen-spec && python3 -c "import test_renderer_version as t; print(t.sources_sha256())"`
Expected: 64자 hex. `renderer-versions.txt` 끝에 `0.14.0 <hex>`.

- [ ] **Step 2: 스냅샷 갱신**

Run: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'`
그 뒤 `git diff --stat tests/screen-spec/snapshots`로 바뀐 것이 버전·자산·흐름 바·레이어 `title`/`data-chain`·바닥 줄 `title`뿐인지 본다. 출력 파일 경로가 바뀌었으면 Task 3 회귀다.

- [ ] **Step 3: 디자인 검토** — 픽스처 페이지(`inspect.html`, `moved.html`, 흐름 바가 있는 페이지, 목록)를 헤드리스 Chrome으로 열어 `impeccable`·`antislop-ui` 기준으로 본다: 핀이 윗 요소 윤곽과 겹치지 않음, 가로 줄 감김, 낮은 창(높이 500px)에서 캔버스가 남음, 조건 포커스 펼침, 좁은 창(240px)에서 목록 표가 페이지 밖으로 넘치지 않음. 지적은 고치거나 PR 본문 "Deferred items"에 적는다.

- [ ] **Step 4: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec` 와 `cd tests/screen-spec/js && npm test`
Expected: 둘 다 OK / PASS.

- [ ] **Step 5: 커밋** — `chore: #84 렌더러 0.14.0과 스냅샷 갱신`
