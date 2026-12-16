# 화면 뷰어 속성 패널을 섹션으로 나누고 라벨 열 고정 (#78)

상위 이슈 #66. 화면 뷰어 오른쪽 "속성" 탭(`renderer/assets/viewer.js` `renderProps`)을 섹션으로 나눈다. 시안은 `.superpowers/brainstorm/39053-1797397545/content/props-sections.html`의 A안(고정 섹션)과 C(화면 선택 + 비교 모드)다. 시안은 커밋하지 않는다.

## 왜

- 지금 `renderProps()`는 이름·ID·종류·부모·노출·기획 속성·배치·동작·미확정·이력·검사·비교를 키와 값 줄로 이어 붙인다. 섹션 제목도 구분선도 없어 어디까지가 어떤 정보인지 경계가 흐리다.
- 노출은 지금 고른 상태 하나만 보인다. 기획 검토에서 가장 먼저 묻는 "이 요소가 어느 상태에서 보이는가"를 한 번에 볼 수 없다.
- 키 열은 `flex: 0 0 6em`이지만 `schema_version`처럼 끊을 곳 없는 긴 키는 칸을 밀어내서, 값이 시작하는 위치가 줄마다 다르다.

## 목표

- 섹션마다 제목 줄과 구분선을 둔다. 값이 없는 섹션은 그리지 않는다.
- 노출 상태 섹션에 모든 상태를 칩으로 늘어놓는다. 칩 모양은 보임·숨김·미지정을 나타내고, 지금 상태 칩은 따로 표시한다. 칩을 누르면 그 상태로 간다.
- 키 열은 고정 폭 2열 격자다. 긴 키와 긴 값은 각자 칸 안에서 줄을 바꾼다.
- 비교 모드의 옛 값·새 값, 이유, 이력에 없는 변경 경고는 "변경" 섹션 안에 둔다.
- 섹션 종류를 표로 정의해, 섹션을 더할 때 표에 한 줄만 더한다. #80(이력 타임라인)은 이 표의 `history` 줄로 들어온다.

## 하지 않는 것

- 화면 모델 형식, `raw/`, 패널 데이터(`data.props`, `data.visibility`, `data.compare` 등)의 키와 Python 쪽 마크업(`_props_body`)은 바꾸지 않는다.
- 섹션 접기는 하지 않는다(아래 "접근 방식").
- 이력 탭(`renderHistory`)과 레이어 패널은 바꾸지 않는다. 각각 #80, #77 범위다.

## 실패로 보는 것

- 같은 입력에서 출력 바이트가 달라진다.
- 외부 자원이나 웹 폰트가 들어간다.
- 검사 경고나 미확정 항목이 화면에 있는데 보이지 않는다(접힘, 빈 섹션으로 잘못 판정).
- 모르는 기획 속성 키가 패널에서 사라진다.
- 패널 닫기 동작(창 넓힘, Esc, 캔버스 클릭)이 바뀐다. `panels.test.mjs`가 지킨다.

## 지킬 것

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. 섹션은 실행 중에 JS가 그리므로 출력 HTML은 인라인된 `viewer.js`·`viewer.css` 바이트와 버전 표시만 바뀐다.
- `RENDERER_VERSION` 0.9.0 → 0.10.0, `tests/screen-spec/renderer-versions.txt`에 줄을 더한다. 스냅샷을 갱신한다.
- `DESIGN.md` 규칙: 새 컴포넌트는 앞머리 `components`에 키로 더하고, 같은 PR에서 `viewer.css`에 `.ss-<키>` 기본 규칙을 더한다. 값은 토큰 참조만 쓴다. `:root` 밖에 원값을 쓰지 않고, 이름 색도 쓰지 않는다. `@` 규칙은 `@media`·`@keyframes`만 쓴다. `wire-*` 토큰은 와이어프레임 밖에서 쓰지 않는다. 그림자는 쓰지 않는다. 이번 변경은 새 토큰이 필요 없다.
- 누르는 대상(상태 칩, 이력 칩, 자식 칩)은 최소 24px(`--ss-space-xl`)이다.
- 새 JS 동작은 `tests/screen-spec/js`의 jsdom 테스트로 지킨다.

## 접근 방식

| 결정 | 고른 것 | 버린 것과 이유 |
|---|---|---|
| 섹션을 정하는 곳 | JS의 섹션 표. 화면용과 요소용 두 개를 두고, 줄 하나가 `{id, title, draw}`다 | Python이 섹션 틀을 만들고 JS가 채운다: 섹션 정의가 두 파일로 나뉘어 하나를 더할 때 두 곳을 고친다(확장성). Python이 요소마다 패널을 미리 렌더한다: 상태 × 모드 조합만큼 출력이 커지고, 선택할 때마다 다시 그리는 지금 구조와 맞지 않는다 |
| 섹션 머리 | 고정 섹션(제목 줄 + 위 구분선, 접지 않음). 사용자가 A안으로 골랐다 | 접는 섹션(B안): 요소를 바꿔도 접힘이 남아 검사 경고·미확정을 놓친다(안정성). 섹션마다 접힘 상태를 기억해야 해서 섹션이 늘수록 상태도 는다. 나중에 접기가 필요하면 표에 키 하나를 더한다 |
| 지금 상태 표시 | 새 컴포넌트 `vis`(`.ss-vis`): 테두리는 노출, 지금 상태는 `primary-bg` 바탕과 "지금" 꼬리표 | `.ss-chip.is-current`를 다시 쓴다: 이미 버전 "현행"의 뜻(`primary` 테두리)이라 노출 테두리를 덮는다. 기존 컴포넌트의 뜻을 바꾸지 않는다(`DESIGN.md` Don't) |

## 설계

### 섹션 표 (`viewer.js`)

```js
// 섹션 종류. 섹션을 더하려면 줄 하나를 더한다. draw(box, ctx)가 아무것도 넣지 않으면 섹션을 그리지 않는다
var ELEMENT_SECTIONS = [
  { id: "basic",      title: "기본",      draw: drawElementBasic },
  { id: "visibility", title: "노출 상태", draw: drawVisibility },
  { id: "props",      title: "기획 속성", draw: drawElementProps },
  { id: "layout",     title: "배치",      draw: drawLayout },      // container만
  { id: "actions",    title: "동작",      draw: drawActions },
  { id: "checks",     title: "검사",      draw: drawElementChecks },
  { id: "diff",       title: "변경",      draw: drawDiff },        // 비교 모드만
  { id: "open",       title: "미확정",    draw: drawOpen },
  { id: "history",    title: "이력",      draw: drawElementHistory }  // #80이 이 draw를 바꾼다
];
var SCREEN_SECTIONS = [
  { id: "basic",   title: "기본",      draw: drawScreenBasic },
  { id: "entry",   title: "진입",      draw: drawEntry },
  { id: "next",    title: "다음 화면", draw: drawNext },
  { id: "summary", title: "요약",      draw: drawSummary },
  { id: "checks",  title: "검사",      draw: drawScreenChecks },
  { id: "diff",    title: "변경",      draw: drawDiff }
];
```

- `ctx`는 `{ id, p, removed, layer }`다. `id`는 선택한 요소 ID이고 화면이면 `null`이다. `p`는 `data.props[id]`이고, 삭제된 요소이면 `null`이다. `removed`는 비교 모드에서 삭제된 요소인지, `layer`는 삭제된 요소의 옛 레이어 줄(`cmp.before.layers`)이다.
- `renderSections(list, ctx)`는 섹션마다 `<section class="ss-prop-section" data-section="<id>">`과 `<h3>` 제목을 만들고 `draw(box, ctx)`를 부른다. 몸통이 비었으면 그 섹션을 붙이지 않는다.
- `renderProps()`는 패널 머리 `.ss-prop-head`(이름. 이름이 없으면 ID. 화면이면 "화면")를 그대로 두고, 그 아래를 섹션 표로 그린다. 삭제된 요소(`renderRemoved`)도 같은 요소 표를 쓴다. 그래서 그릴 데이터가 없는 섹션(기획 속성 등)은 저절로 빠진다.
- 줄을 그리는 `row(parent, key, value, cls)`는 지금처럼 쓰되, 부모를 `propsBody` 대신 섹션 몸통으로 받는다. `checkRows`와 `compareRows`도 부모를 인자로 받는다.

### 섹션 내용

요소:

| 섹션 | 줄 | 그리지 않는 경우 |
|---|---|---|
| 기본 | ID(`<화면>#<요소>`), 종류(`legacy_type`이 있으면 괄호), 부모 | 없음 |
| 노출 상태 | 상태 칩 줄. 모델의 `visible_in`이 있으면 아래에 "지정" 줄 | 상태가 없을 때 |
| 기획 속성 | `props`의 키마다 한 줄(라벨은 `data-labels`, 모르는 키는 키 그대로), 설명, 접근성 | 모두 비었을 때, 삭제된 요소 |
| 배치 | 배치, 스크롤, 자식 칩(지금과 같다) | container가 아닐 때 |
| 동작 | 동작마다 한 줄: 키는 상태 ID, 값은 `when → to` | 동작이 없을 때 |
| 검사 | 검사 항목마다 한 줄: 키 `✓ <규칙>`·`⚠ <규칙>`, 값은 제목이나 메시지 | 항목이 없을 때 |
| 변경 | 지금 `compareRows(id)`의 줄. "바뀌지 않음"도 줄로 둔다 | 검사 모드 |
| 미확정 | 항목마다 한 줄(키는 순번 1, 2, …) | 항목이 없을 때 |
| 이력 | 요소가 들어간 버전 칩과 "전체 보기" 칩(이력 탭을 연다) | 삭제된 요소 |

화면:

| 섹션 | 줄 | 그리지 않는 경우 |
|---|---|---|
| 기본 | ID, 이름, 제목, 앱, 버전(부모 버전), schema(`schema_version`) | 없음 |
| 진입 | 항목마다 한 줄: 키는 `from`, 값은 `when`. 객체가 아닌 항목은 키 "진입"에 내용 그대로 | `entry`가 비었을 때 |
| 다음 화면 | 항목마다 한 줄: 키는 `to`(목적지), 값은 `when (transition)`(전환 방식이 없으면 괄호 없이 `when`). 조건 문장은 길어서 6em 키 열에 두지 않는다(구현 중 렌더 확인에서 바꿈) | 항목이 없을 때 |
| 요약 | 요소, 상태, 미확정(모르면 "알 수 없음") 세 줄 | 없음 |
| 검사 | 화면 검사 항목 | 항목이 없을 때 |
| 변경 | 지금 `compareRows(null)`의 줄 | 검사 모드 |

- 값이 `null`·`undefined`·빈 문자열·빈 배열이면 "비었다"로 본다. 기본 섹션의 줄처럼 늘 보이는 줄은 지금처럼 `-`를 쓴다.
- 이유 줄(`.ss-reason`, `is-warn`)과 경고 색 클래스는 지금 그대로 쓰고, 변경 섹션 안에 둔다.

### 노출 상태 칩

- 상태 목록과 노출 값: 지금 버전 요소는 `data.states`의 순서와 `data.visibility[상태][요소]`를 쓴다. 삭제된 요소는 `cmp.before.states`와 `cmp.before.visibility`를 쓴다.
- 칩은 `<button type="button" class="ss-vis is-<shown|hidden|unspecified>" data-state="<상태>">`이다. 글자는 상태 ID다. 지금 상태 칩에는 `is-current`를 더하고 뒤에 "지금" 꼬리표(`<small>`)를 붙인다. 어떤 칩이 어떤 노출인지 글자로도 읽히게 `title`에 "보임"·"숨김"·"노출 미지정"을 둔다. 화면 읽기 이름(`aria-label`)은 `<상태> · <노출>[ · 지금]`이고 지금 상태 칩에는 `aria-current="true"`를 단다. 칩을 눌러 다시 그려도 키보드 포커스는 같은 상태 칩에 남는다.
- 칩은 그 요소의 버전에 있는 상태만 보인다(사용자 결정). 비교 모드에서 지금 상태가 그 버전에 없으면(as-is에만 있는 `empty`를 보는 중의 지금 버전 요소, to-be에만 있는 상태를 보는 중의 삭제된 요소) "지금" 칩이 하나도 없다. 칩 모양은 보임·숨김·미지정 셋뿐이고 "이 버전에 없음" 모양은 만들지 않는다. 상태 어휘를 늘리지 않고, 칩 줄은 그 요소의 버전에 있는 사실만 보인다.
- 칩을 누르면 `gotoState(상태)`. 칩의 상태는 늘 지금 모드에서 갈 수 있는 상태다(검사 모드의 칩은 `states`와 같고, 삭제된 요소는 비교 모드에서만 고르며 `compareStates`가 옛 버전 상태를 담는다). 그래서 꺼짐 칩은 없다.
- 상태가 바뀌면 `applyState`가 `renderProps()`를 다시 부르므로 "지금" 칩이 따라간다(지금도 같은 흐름이다).
- 지금의 노출 줄(`노출` 칩 하나)과 "노출 상태" 원값 줄은 이 섹션으로 대신한다.

### 모양 (`viewer.css`, `DESIGN.md`)

- 새 컴포넌트 `prop-section`(`.ss-prop-section`): 위 `line` 1px 구분선(첫 섹션은 없음), 위아래 여백 `xs`·`sm`. 제목 `h3`은 `caption` 크기, `title` 굵기, `text-dim`이고 최소 높이 `xl`로 세로 가운데. 패널 머리 `h2`와 같은 글자다.
- 새 컴포넌트 `vis`(`.ss-vis`): 칩 모양(`panel` 바탕, `line` 테두리, 모서리 `full`, 글자 `caption`, 가로 여백 `sm`), 최소 높이 `xl`. 보임 `ok` 테두리·글자, 숨김 `text-dim` 글자, 미지정 점선 테두리·`text-dim` 글자, 지금 상태 `primary-bg` 바탕과 `primary` 꼬리표. 칩 줄은 `flex-wrap`이고 간격 `xs`.
- 앞머리 대조 테스트(`test_components_match_css`)는 기본 규칙의 `padding`·색·글자 크기·모서리만 본다. 섹션 제목 `h3`의 글자와 `min-height`는 `DESIGN.md` 컴포넌트 표에 말로 적는다(내 판단).
- `prop-row` 바꿈: `.ss-prop-row`를 `display: grid; grid-template-columns: 6em 1fr`로 바꾼다. 키·값 모두 `overflow-wrap: anywhere`, 값은 `white-space: pre-line`(지금과 같다). 앞머리 `prop-row` 값(`label`, 여백 `xs 0`)은 그대로라 뜻이 바뀌지 않는다. `DESIGN.md` 표의 설명에 "2열 격자, 키 열 6em"을 더한다. `6em`은 `test_no_raw_sizes_outside_wireframe`이 보는 속성(`font-size`·`padding`·`margin`·`gap`·`border-radius`)이 아니다.
- 속성 패널 안 칩(`.ss-chip`)과 상태 칩은 최소 높이 `xl`. 속성 패널의 `.ss-chip`은 `[data-panel-body="props"] .ss-chip` 규칙으로 높이만 더하고 `chip` 기본 규칙은 바꾸지 않는다.
- `.ss-prop-head`는 그대로 둔다.

### #80과 맞물리는 곳

- 이력 섹션은 요소 표의 `history` 줄이다. #80은 이 줄의 `draw`를 바꾸거나 화면 표에 `history` 줄을 더한다. 다른 줄은 손대지 않는다.
- #80의 흐름 바는 캔버스 쪽이다. 화면 표의 `entry`·`next` 섹션은 그대로 남겨도 되고, 흐름 바가 같은 정보를 보이면 #80이 이 두 줄을 빼면 된다.

## 테스트

- jsdom(`tests/screen-spec/js/props.test.mjs` 새 파일):
  - 화면 선택: 섹션 ID 순서가 `basic, …`이고 검사 모드에서 `diff`가 없다. 비교 모드에서는 `diff`가 마지막이다.
  - 요소 선택: 섹션 ID가 표 순서를 따른다. container가 아니면 `layout`이 없고, container이면 있다. 비어 있는 섹션은 DOM에 없다.
  - 노출 칩: 칩 수가 그 요소 버전의 상태 수와 같다. 각 칩의 `is-shown/hidden/unspecified`가 `data.visibility`와 맞는다. 지금 상태가 그 버전에 있으면 `is-current`가 하나이고 지금 상태다.
  - `missing.html` 비교 모드에서 as-is에만 있는 `empty`를 지금 상태로 두면, 지금 버전 요소의 칩 줄에 `empty`가 없고 `is-current` 칩도 없다.
  - 칩을 누르면 해시가 그 상태로 바뀌고 `is-current`가 옮겨 간다. 선택은 그대로다.
  - 비교 모드의 삭제된 요소: `basic`, `visibility`(옛 버전 값), `diff`만 그린다.
  - 모르는 기획 속성 키가 기획 속성 섹션에 키 그대로 나온다(라벨 없는 키를 가진 픽스처 요소를 찾아 쓰고, 없으면 `data-labels`를 비운 페이지로 본다).
- 지금 픽스처에는 삭제된 요소도, 미확정 항목(`open`)이 있는 요소도 없다. `tests/screen-spec/js/render_fixtures.py`에 픽스처를 더하거나(`harness.mjs` `NAMES`에도 더한다) `open()`의 `setup`에서 `#ss-data`를 고쳐 시험한다. 어느 쪽인지는 빌더가 정한다.
- Python(`test_viewer_design.py`): `prop-section`·`vis` 컴포넌트 값과 CSS 대조(기존 `test_components_match_css`가 자동으로 본다), `.ss-prop-row` 격자 열, `.ss-vis`와 속성 패널 칩의 `min-height: var(--ss-space-xl)`.
- 기존 `panels.test.mjs`가 그대로 통과한다.
- 헤드리스 Chrome으로 렌더 결과를 열어 화면 선택, 요소 선택, container 선택, 비교 모드를 확인한다. 디자인 검토는 `impeccable`·`antislop-ui`로 한다.

## 빌더에게 맡기는 것

- 함수 이름과 파일 안 위치, 테스트 픽스처 안에서 어떤 요소를 고를지.
- "지금" 꼬리표의 간격, 칩 줄 아래 여백처럼 토큰 안에서 고르는 세부값.
