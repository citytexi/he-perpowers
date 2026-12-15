# 화면 뷰어 리뷰 지적 정리 (#76)

상위 이슈 #66. #75(#70) 리뷰에서 넘긴 지적, #74에서 남은 항목, #82(#72)에서 넘긴 지적을 항목마다 고치거나 닫는다. 이 문서는 항목마다 정한 처리와 그 이유를 적는다.

## 왜

- #79(와이어프레임)가 이 이슈에 막혀 있다. #79는 `viewer.css`에 `@keyframes`를 쓸 예정인데, 지금 CSS 파서는 `@media` 말고 다른 `@` 규칙을 만나면 규칙을 잘못 읽고도 오류 없이 지나간다. 디자인 테스트가 믿을 만해야 #79가 그 위에서 일할 수 있다.
- 뷰어 JS 테스트는 소스 문자열 검사뿐이다. 동작(칸 보임, 패널 여닫기, 해시)이 깨져도 잡히지 않는다.
- 좁은 창 패널, Space 이동, 대비, 겹침은 사용자가 바로 겪는 결함이다.

## 목표

- 표의 항목을 모두 고치거나 닫는다.
- 뷰어 JS를 실제 DOM API 위에서 돌리는 테스트 기반을 들이고, 이번에 바꾸는 동작을 그 위에서 테스트한다.

## 범위 밖

- 화면 모델 형식, 비교 결과 계산(`model/diff.py`, `compare.py`), `raw/`.
- 와이어프레임 안 모양(#79), 레이어(#77), 속성(#78), 흐름 바·이력(#80), 목록 페이지(#71).
- 배율·끌 여유·실제 배치 계산의 자동 테스트. jsdom에는 배치 계산이 없다. 이 부분은 지금처럼 소스 검사와 헤드리스 Chrome 수동 확인으로 본다.

## 지킬 것

- 단일 파일, 외부 자원 0개, 같은 입력이면 바이트까지 같은 출력.
- 렌더러 원본을 고치므로 `RENDERER_VERSION` 0.6.0 → 0.7.0, `tests/screen-spec/renderer-versions.txt`에 더한다. 바뀌는 스냅샷을 갱신한다.
- 토큰을 바꾸거나 컴포넌트를 더하면 `DESIGN.md`와 `viewer.css`(`:root`)를 같이 바꾼다.
- 화면을 바꾸므로 디자인 스킬(impeccable, antislop-ui)로 검토한다.
- JS 테스트 의존성은 배포되는 플러그인(`plugins/screen-spec/`)에 들어가지 않는다.

## 방안: JS 테스트 실행기

- **A. jsdom + `node --test` (선택)**: `tests/screen-spec/js/`에 `package.json`과 `package-lock.json`을 둔다. 의존성은 `jsdom` 하나(devDependency, 버전 고정). 테스트는 Python으로 HTML을 렌더하고 jsdom에서 `viewer.js`를 실행한다. CI에 Node 작업을 하나 더한다. 실제 DOM API를 쓰므로 `viewer.js`에 기능이 늘어도 테스트 파일만 더하면 된다(확장성). 배포물과 Python 테스트는 그대로다(안정성).
- B. 의존성 없는 손 가짜 DOM: 외부 패키지가 없다. 하지만 `viewer.js`가 새 DOM API를 쓸 때마다 가짜 DOM을 늘려야 해 더하기만으로 끝나지 않고, 가짜에서만 통과하는 위험이 있다.
- C. Playwright + 헤드리스 Chromium: 실제 배치까지 보지만 CI가 매번 큰 브라우저를 받고 느리고 불안정해진다. 필요하면 A 위에 나중에 더할 수 있다.
- D. 다시 넘김: 이번 동작 변경도 소스 문자열 검사로만 지켜진다.

사용자가 A를 골랐다.

## 설계

### 1. JS 테스트 기반

- 위치: `tests/screen-spec/js/`. `package.json`(`"private": true`, `"type": "module"`, `"scripts": {"test": "node --test"}`), `package-lock.json`, 테스트 파일 `*.test.mjs`, 공용 도우미 `harness.mjs`.
- 렌더: 도우미가 `python3`로 작은 Python 스크립트(`tests/screen-spec/js/render_fixtures.py`)를 실행해 임시 폴더에 HTML을 쓴다. 스크립트는 기존 테스트 도우미(`lintcase`, `test_render_data`)로 검사 페이지(비교 가능한 것과 첫 버전), 비교 전용 페이지를 만든다. 직전 버전에만 있는 상태가 있는 입력을 하나 포함한다.
- 실행: `new JSDOM(html, { runScripts: "dangerously", url: "file:///…/page.html#…" })`. CSP 메타는 jsdom이 적용하지 않으므로 그대로 둔다. `viewer.js`는 인라인되어 있어 따로 넣지 않는다.
- 대역: `window.matchMedia`(조건과 `change` 발생을 테스트가 조절), `Element.prototype.scrollIntoView`(빈 함수), `:hover` 판정이 필요한 테스트는 `stage.matches`를 덮는다. 배치 값(`clientWidth`, `offsetWidth`, `getBoundingClientRect`)은 jsdom 기본값(0)을 쓴다. 이 값에 기대는 판정은 테스트하지 않는다.
- Python 테스트에는 넣지 않는다. Python 테스트는 Node가 없어도 지금처럼 돈다.
- CI: `.github/workflows/screen-spec.yml`에 작업 `js`를 더한다. `actions/setup-node`(커밋 해시 고정, Node LTS) + `actions/setup-python`, `npm ci`, `npm test`, 작업 폴더 `tests/screen-spec/js`. 기존 `test` 작업은 그대로다.
- 첫 테스트 묶음(이번 PR에서 바꾸거나 #74가 지적한 동작):
  - 검사 모드는 to-be 행의 있는 칸만 보이고, 비교 모드는 두 행의 모든 칸이 보인다.
  - 패널 버튼이 `body.is-panels-open`과 `aria-expanded`를 바꾼다.
  - 아래 2·3·4·5절의 동작.

### 2. 패널 (좁은 창)

- 창이 넓어져 `matchMedia("(max-width: 1099px)")`가 맞지 않게 되면 패널을 닫는다(`is-panels-open` 제거, `aria-expanded="false"`). `resize` 리스너가 아니라 `matchMedia`의 `change` 리스너로 한다. `resize` 핸들러(`setZoom`이 끌 여유를 다시 잼)는 그대로다. 다시 좁혀도 패널은 닫힌 채다.
- Esc: 패널이 열려 있으면 패널만 닫고 선택은 그대로 둔다. 닫혀 있으면 지금처럼 화면 선택(`select(null)`).
- 바깥 클릭: 패널이 열려 있을 때 캔버스(`.ss-center`) 안을 누르면 패널을 닫고, 그 클릭은 다른 동작(선택, 상태 바꾸기, 칩, 확대 버튼)을 하지 않는다. 캡처 단계에서 처리해 문서의 클릭 처리기보다 먼저 막는다. 드래그 끝의 클릭은 지금처럼 버린다.
- 상단 막대(`.ss-top`) 클릭은 막지 않고 패널도 닫지 않는다(사용자 결정). 패널은 캔버스 위에만 겹치고 상단 막대는 늘 보이므로 겹친 창의 바깥으로 보지 않는다. 컨트롤마다 동작이 갈리지 않고(`<select>`는 click 전에 열린다), 상단 막대에 컨트롤을 더해도 예외가 필요 없다.
- 패널을 닫은 뒤 포커스는 패널 버튼으로 돌린다(Esc로 닫을 때만).
- 안내 문장 "Esc 화면 선택"은 그대로 둔다(빌더 확인 뒤 정함). 패널이 닫혀 있으면 문장이 맞고, 겹친 창을 Esc가 먼저 닫는 것은 흔한 규칙이다.

### 3. Space 이동 첫 동작

- `overStage` 플래그와 `pointerenter`·`pointerleave` 리스너를 지운다. keydown 때 `stage.matches(":hover")`로 마우스가 캔버스 위에 있는지 본다. 브라우저는 마우스를 움직이기 전에도 hover 상태를 갖는다.
- 기존 소스 검사 `test_space_only_over_stage`는 새 판정으로 바꾼다.

### 4. 검사 모드로 돌아갈 때 해시

- `applyHash`가 읽어 정리한 결과(`hashFor(mode, current)`)가 주소창 해시와 다르면 `history.replaceState(null, "", "#" + …)`로 고친다. 주소창에 해시가 없으면 건드리지 않는다. `replaceState`는 `hashchange`를 일으키지 않는다.
- 비교 전용 페이지(`.diff.html`)는 해시 없이도 비교 모드다. 이 페이지에서는 해시를 고치지 않는다(지금 주소 규칙을 바꾸지 않는다).
- 결과: 비교 모드에서 직전 버전에만 있는 상태를 보다가 검사 탭을 누르면 해시가 기본 상태로 바뀐다. 없는 상태 이름이 든 해시도 같은 방식으로 정리된다.

### 5. 캔버스 바닥 줄 (`.ss-help`·`.ss-zoom` 겹침)

- 캔버스 위에 떠 있던 확대 막대와 안내 문장을 없애고, `.ss-stage` 아래 flex 항목 `div.ss-canvasbar`에 둔다. 왼쪽 `p.ss-help`(한 줄, 넘치면 말줄임), 오른쪽 `div.ss-zoom`.
- 마크업 순서: `.ss-chipbar`, `.ss-stage`, `.ss-canvasbar`, `[data-slot="center-bottom"]`.
- 바닥 줄은 캔버스 밖이라 가로 스크롤바, 서로와 겹치지 않는다. 캔버스 높이가 바닥 줄만큼 줄어든다.
- 모양: `panel` 바탕이 아니라 `bg` 바탕, 위쪽 `line` 1px 선, 여백 `xs`/`md`. `.ss-zoom`은 지금 모양(테두리, `md` 모서리)을 유지하고 위치 속성만 뺀다. `.ss-help`는 바탕과 모서리를 뺀다.
- `DESIGN.md`: 컴포넌트 `canvasbar`를 더한다. `zoom` 설명을 "캔버스 바닥 줄 오른쪽"으로, Layout에 바닥 줄을 적는다.
- 확대 막대 버튼과 출력 요소의 클래스·`data-zoom`은 그대로다. JS 선택자는 바뀌지 않는다.

### 6. 보조 글자 대비

- `text-dim`을 `#9a9a9a` → `#a6a6a6`. 대비: `bg` 6.85, `panel` 5.74, `raise` 4.67, 선택 바탕(`primary-bg`를 `panel`에 섞은 색) 4.70.
- `test_contrast_aa`에 `text-dim` on `raise`, `text-dim` on 선택 바탕을 더한다.
- `DESIGN.md` Colors의 대비 설명에 `raise`와 선택 바탕을 더한다.

### 7. CSS 파서와 원값 검사 (`tests/screen-spec/test_viewer_design.py`)

- `css_rules`: 허용 `@` 규칙 표를 둔다. `@media`는 지금처럼 안쪽 규칙을 펼친다. `@keyframes <이름>`은 안쪽 블록(`from`, `50%` 등)을 선택자 `@keyframes <이름> <블록 선택자>`인 규칙으로 펼쳐 원값 검사를 똑같이 받게 한다. 표에 없는 `@` 규칙, 블록 없는 `@` 문(`@import`, `@charset`), 중첩된 `@` 규칙은 `AssertionError`(또는 `ValueError`)로 실패한다. 괄호 짝이 안 맞아도 실패한다.
- 파서 자체 테스트: `@supports` 블록이 실패하는지, `@keyframes`가 펼쳐지는지, `@import`가 실패하는지 작은 문자열로 본다.
- `declarations`: 따옴표 안과 괄호 안의 `;`·`:`는 나누지 않는 손 분리기로 바꾼다. 이름과 값은 첫 최상위 `:`에서 나눈다. `content: "a:b;c"`와 `url(data:…;…)`로 테스트한다.
- 이름 색: 색 속성(`color`, `background`, `background-color`, `border`, `border-*`, `outline`, `outline-color`, `fill`, `stroke`, `accent-color`, `caret-color`, `text-decoration`, `text-decoration-color`, `box-shadow`, `column-rule*`)의 값에서 따옴표 문자열과 `var(--ss-…)`를 지운 뒤, CSS 이름 색 148개 중 하나가 낱말로 남으면 실패. `transparent`, `currentColor`, `inherit`, `initial`, `unset`, `none`은 허용. 기존 `#…`·`rgb(`·`hsl(` 검사는 모든 선언에 그대로 둔다.

### 8. `DESIGN.md` 컴포넌트 값과 CSS 맞춤

- 테스트를 더한다: 컴포넌트마다 CSS 규칙 중 쉼표로 나눈 선택자 하나가 `.ss-<키>`로 끝나는 첫 규칙(예: `.ss-mode, .ss-right .ss-tab`, `.ss-left .ss-panel`)을 찾아, 컴포넌트 속성을 CSS 선언과 맞춰 본다.
  - `backgroundColor` → `background`(또는 `background-color`)가 `var(--ss-<색>)`.
  - `textColor` → `color`가 `var(--ss-<색>)`.
  - `typography` → `font-size`가 `var(--ss-text-<스타일>)`.
  - `rounded` → `border-radius`가 `var(--ss-radius-<키>)`.
  - `padding` → `padding` 값을 참조 목록으로 옮긴 것과 같다.
  - 컴포넌트에 없는 속성은 보지 않는다(CSS에만 있는 선언은 허용).
- `padding`은 여러 값 참조를 허용한다: `"{spacing.xs} {spacing.md}"`, `0`도 쓸 수 있다. `test_component_values_are_refs`를 이 형식까지 받도록 넓힌다(기존 단일 참조도 그대로 맞다).
- 문서를 지금 CSS에 맞춘다. CSS는 바꾸지 않는다. 예: `mode.padding` → `"{spacing.xs} {spacing.md}"`, `tool.backgroundColor`를 지움, `chip.padding` → `"0 {spacing.sm}"`. 실제 목록은 테스트가 알려 주는 대로 고친다.
- `DESIGN.md` Components 본문에 "앞머리 값은 각 `.ss-<키>` 기본 규칙과 같고 테스트가 맞춰 본다"를 적는다.

### 9. 그 밖

- `html_viewer.compare_center`의 쓰지 않는 `old_kind`를 지우고, 종류 라벨은 두 행이 `_columns`의 것을 같이 쓴다는 주석을 단다. 출력은 바뀌지 않는다.
- 중복 `[hidden]` 규칙: #82에서 지웠고 `test_no_redundant_hidden_rules`가 지킨다. 확인만 하고 닫는다.

## 정해진 것과 빌더에게 맡긴 것

- 사용자 결정: JS 실행기는 A(jsdom + `node --test`, CI Node 작업 추가). 그 밖 항목의 처리는 위 표대로(사용자 "진행"). 바깥 클릭은 캔버스 안만 막는다(사용자 결정).
- 빌더 몫: 테스트 파일 나눔, jsdom 정확한 버전, setup-node 커밋 해시, 바닥 줄 세부 여백, 스냅샷 갱신 범위.
