# 화면 뷰어 와이어프레임 다듬기 (#79)

상위 이슈 #66. 캔버스의 와이어프레임을 저충실도 와이어프레임의 공통 규칙대로 다시 그린다. 그래서 구조, 상태별 노출, 실제 문구가 먼저 읽히게 한다. 시안은 `.superpowers/brainstorm/42566-1797306368/content/wireframe-v3.html`(커밋하지 않음)이다. 디자인(impeccable·antislop-ui), 접근성·대비, 기획자 사용성, 구현 가능성 네 관점의 리뷰를 반영했다.

## 왜

- 기획 검토는 상태마다 무엇이 보이고 문구가 무엇인지 보는 일이다. 그런데 지금 와이어프레임은 이것을 읽을 수 없다.
  - 모든 요소가 같은 회색 칩이다.
  - 정렬(`layout.align`)이 무시되어 왼쪽 위에 몰린다.
  - 컨테이너 경계가 없다.
  - 프레임은 여백 없는 각진 흰 상자다.
- 목록 행 클래스 `.ss-row`가 캔버스 행 클래스와 같다(`elements._list`, `viewer.css`의 `.ss-row`). 그래서 목록 항목에 캔버스 행 규칙(flex, 간격 24px)이 걸리는 결함이 있다.

## 목표

- 요소 종류(버튼, 링크, 입력, 이미지, 아이콘, 로딩, 목록, 글자, 컨테이너)를 모양으로 구분한다.
- `layout.direction`(vertical·horizontal·stack)과 `layout.align`(start·center·end)을 CSS로 반영한다.
- 프레임을 기기처럼 그린다: 둥근 모서리, 상태 표시줄 띠, 홈 인디케이터, 안쪽 여백.
- ID 핀을 요소 밖에 붙여 깊이별 `top` 땜질을 없앤다. "노출 미지정"과 "문구 없음"을 또렷하게 한다.
- 와이어프레임 토큰을 `DESIGN.md`와 `viewer.css` `:root`에 더한다.

## 범위 밖

- 화면 모델 형식, 그리기 함수 입력(`Draw`), 비교 결과 계산(`model/diff.py`, `compare.py`), `raw/`.
- 레이어(#77), 속성(#78), 흐름 바·이력(#80), 목록 페이지(#71).
- #84의 다른 세 항목(말줄임 안내 문장, `#compare/x` 테스트, 흐림 레이어 대비). 단 #84의 "캔버스 클릭 테스트의 assert 부족"은 이 작업의 `.ss-el` 구조와 겹치므로 여기서 한다.
- 처음 열 때 맞춤 배율(50%)에서 글자가 작은 문제.
- 선택 윤곽(파랑)이 비교 윤곽(초록·주황 등)을 덮는 문제. 비교 표시는 레이어 줄 배지에 남는다. 둘을 같이 보이려면 그림자가 필요한데, 그림자는 `DESIGN.md`가 금지한다.
- 캔버스 범례.

## 지킬 것

- 단일 파일, 외부 자원 0개, 같은 입력이면 바이트까지 같은 출력. 그림은 인라인 SVG나 CSS로만 그린다.
- 렌더러 원본을 고치므로 `RENDERER_VERSION`을 0.7.0에서 0.8.0으로 올리고 `tests/screen-spec/renderer-versions.txt`에 줄을 더한다. 스냅샷을 갱신한다.
- 토큰을 더하거나 바꾸면 `DESIGN.md` 앞머리와 `viewer.css` `:root`를 같이 바꾼다. 이름 색을 쓰지 않는다. CSS `@` 규칙은 `@media`와 `@keyframes`만 쓴다(이번에는 `@keyframes`도 쓰지 않는다).
- JS 동작을 바꾸거나 #84 assert를 더하는 것은 `tests/screen-spec/js`의 jsdom 테스트로 지킨다.
- 저충실도를 유지한다. 실제 앱처럼 보이지 않게 하고, 실제 문구는 그대로 보인다. 손글씨 글꼴과 본문 회색 막대는 쓰지 않는다.
- 디자인 스킬(impeccable, antislop-ui)로 검토하고, 헤드리스 Chrome으로 실제 렌더 결과를 확인한다.

## 방안

### 버튼 강조

모델의 button props에는 강조 정보가 없다(`label`, `max_length`, `i18n_key`, `disabled_in`).

- **A. 모든 버튼을 한 모양으로(선택)**: 채운 진회색으로 그린다. 비활성만 다르게 그린다. 모델이 말하지 않는 강조를 짐작하지 않는다(안정성). 나중에 스키마에 강조 키가 생기면 변형 클래스만 더하면 되고 기본 모양의 뜻은 그대로다(확장성).
- B. 형제 중 첫 버튼만 주 버튼: 모델에서 버튼 순서만 바꿔도 강조가 바뀌어 의도가 아닌 것이 의도처럼 보인다.
- C. 모든 버튼을 테두리로: 짐작은 없지만 입력 칸과 모양이 가까워 버튼과 입력을 구분하기 어렵다.

사용자가 A를 골랐다.

### 구현 방식

대부분 CSS로 하고, 그리기 함수는 클래스와 작은 마크업만 바꾼다. 다른 길(그리기 함수가 모양별 마크업을 크게 만들기)은 스냅샷과 `Draw` 밖 정보가 늘어 바꿀 곳이 많아지기만 하고 얻는 것이 없다. 요소 종류를 더할 때는 `@drawer` 함수 하나와 그 종류의 CSS 규칙만 더하면 된다는 확장 규칙도 그대로 지킨다.

### 컨테이너 경계

- **점선 윤곽(선택)**: 깊이가 몇이든 바탕색이 쌓이지 않는다.
- 반투명 면(시안 v1): 두 겹이면 `wire-block`과 같은 색(`#e6e6e6`)이 된다. 그러면 이미지·비활성 버튼과 섞이고, 깊어질수록 흐린 글자·강조색 대비가 AA 아래로 떨어진다. 실제 앱 카드처럼도 보인다. 리뷰에서 버렸다.

## 설계

### 1. 토큰

`DESIGN.md` 앞머리와 `viewer.css` `:root`에 더한다. 이름 규칙은 기존과 같다: `colors.<키>` → `--ss-<키>`, `spacing.<키>` → `--ss-space-<키>`(`device-`로 시작하면 `--ss-<키>`), `rounded.<키>` → `--ss-radius-<키>`, `typography.<키>` → `--ss-text-<키>`·`--ss-weight-<키>`·`--ss-leading-<키>`.

| 그룹 | 키 | 값 | 쓰는 곳 |
|---|---|---|---|
| colors | `wire-border` | `#c4c4c4` | 컨테이너 점선, 목록 구분선, 홈 인디케이터, 스크롤 선 |
| colors | `wire-text-dim` | `#767676` | placeholder, 입력 종류·로딩 종류 글자, 아이콘 이름, 비활성 글자(흰 바탕 4.54:1) |
| colors | `wire-accent` | `#0b7285` | 링크 글자와 밑줄만. 와이어프레임 안의 유일한 강조색(흰 바탕 5.59:1) |
| spacing | `wire-tap` | `44px` | 버튼·입력 최소 높이 |
| spacing | `wire-row` | `56px` | 목록 행 최소 높이 |
| rounded | `wire-frame` | `16px` | 기기 프레임 모서리 |
| typography | `wire-body` | `14px` / 400 / 1.5 | 프레임 바탕 글자 |

기존 토큰은 값과 뜻을 바꾸지 않는다. `wire-pin`은 `#3366cc` 그대로다. 여백·간격은 기존 단계를 쓴다:

- 프레임 좌우 여백과 요소 간격: `lg` 16
- 상태 표시줄 높이: `xl` 24
- 컨트롤 모서리: `radius-md` 6

프레임 안 작은 글자(라벨, 종류 글자, 캡션)는 em으로 쓴다(라벨 `0.857em`, 종류·캡션 `0.786em`). 그래야 `body.font-200`에서 같이 커진다. em 값은 와이어프레임 규칙 안의 크기라서 토큰으로 두지 않는다(아래 7절의 예외). ID 핀과 노출 미지정 글자표는 주석이라 뷰어 `caption`(11px)으로 고정하고, 폰트 200% 보기에서도 커지지 않는다.

`test_contrast_aa`에 `wire-text-dim`/`wire-bg`, `wire-accent`/`wire-bg`, `wire-error`/`wire-bg`를 더한다. 흐린 글자는 모두 흰 바탕 위에만 놓는다. 이미지 캡션은 회색 면 밖에, 비활성 버튼은 흰 면이다. 비텍스트 대비 3:1을 넘는 것: 입력 테두리 `wire-line` `#888`(3.54:1). 장식 선(`wire-border`, `wire-block`)은 대비 검사 대상이 아니다.

### 2. 프레임

- `.ss-frame`: 모서리 `--ss-radius-wire-frame`, `overflow: hidden`(모서리 밖으로 내용이 나오지 않게), `position: relative`. 바탕·글자색은 지금 그대로. 글자는 `--ss-text-wire-body`·`--ss-leading-wire-body`.
- 상태 표시줄 띠: `.ss-wire:not(.is-missing)::before`와 `.ss-wire-before:not(.is-missing)::before`. 프레임 위 높이 `xl`, 아래 1px `wire-block` 선. 띠 안에 막대 그림은 넣지 않는다(그러데이션 금지, 가상 요소 부족).
- 홈 인디케이터: 같은 선택자의 `::after`. 아래 가운데, 폭 120px, 높이 4px, `wire-border`, `radius-full`.
- 와이어 영역(`.ss-wire`, `.ss-wire-before`)이 배치 상자다: 세로 flex, 간격 `lg`, 안쪽 여백 위 `xl + lg`(상태 표시줄 아래 핀 자리, 구현 뒤 검토에서 `xl + md`에서 바꿈), 좌우 `lg`, 아래 `xl`. 최상위 요소는 폭을 채운다.
- 빈칸(`.ss-cell.is-missing .ss-frame`)은 지금처럼 바탕 없음, 점선 `wire-line`이다. 상태 표시줄과 홈 인디케이터는 `:not(.is-missing)` 때문에 그리지 않는다. 빈칸 글자 "이 버전에 없는 상태"의 `font-style: italic`을 뺀다(한글 가짜 기울임).
- 기기 폭(phone 360, small 320, tablet 768)은 지금 그대로다. 프레임 이름표(`.ss-frame-label`)도 지금 그대로다.

### 3. 배치

`align`은 "가로 정렬"로 읽는다.

- 세로 배치(`direction-vertical`이거나 방향 없음): 글자·링크·아이콘·로딩은 `align`(start·center·end)대로 모이고 글자도 그쪽으로 정렬된다. 입력·버튼·이미지·목록·컨테이너는 폭을 채운다(`align-self: stretch`). 기본(`align` 없음)은 start.
- 가로 배치(`direction-horizontal`): 세로로는 가운데 정렬한다. 폭은 종류로 나눈다(설계자 판단):
  - 남는 폭을 고르게 나눠 채움(`flex: 1 1 0; min-width: 0`): 글자·입력·이미지·목록·컨테이너. 이미지가 0 폭으로 줄지 않고, 긴 문구는 그 칸 안에서 줄을 바꾼다.
  - 내용 폭(`flex: none`): 버튼·링크·아이콘·로딩.
  - `align`(`justify-content`)은 채움 자식이 없을 때만 눈에 보인다. 예: 버튼 두 개를 오른쪽 끝에 모으기.
- 겹침(`direction-stack`): grid 한 칸에 자식을 모두 놓는다(`grid-area: 1 / 1`). `align`은 가로 위치로 쓴다.
- 클래스는 지금 `elements._container`가 붙이는 `direction-*`, `align-*`를 그대로 쓴다. 모델 값이 enum 밖이면 클래스는 붙지만 규칙이 없어 기본 배치가 된다(지금과 같다).
- 폭 채움 판정은 바깥 클래스 `.ss-el.ss-<종류>`로 한다. 쉼표로 묶지 않고 종류마다 한 줄씩 쓴다. `is_wire_rule`이 쉼표로 선택자를 나눠 보기 때문이다.

### 4. 요소 종류별 모양

| 종류 | 모양 | 그리기 함수 변경 |
|---|---|---|
| text | `p.ss-body`, 여백 0, 줄바꿈 그대로(긴 문구가 몇 줄인지 보인다) | 없음 |
| button | 최소 높이 `wire-tap`, 모서리 `radius-md`, 바탕 `wire-text`, 글자 `wire-bg`, 굵게, 가운데. 비활성(`is-disabled`): 바탕 `wire-bg`, 점선 `wire-line` 테두리, 글자 `wire-text-dim` | 없음 |
| link | 글자 `wire-accent`, 밑줄. 비활성: 글자 `wire-text-dim`, 밑줄 유지 | 없음 |
| input | 라벨 줄(`.ss-input-head`: 왼쪽 라벨, 오른쪽 입력 종류 글자), 그 아래 칸(`.ss-field`): 최소 높이 `wire-tap`, 바탕 `wire-bg`, 테두리 1px `wire-line`, 모서리 `radius-md`, placeholder `wire-text-dim`. `multiline`이면 칸 최소 높이 `wire-tap`의 2배, 글자 위 정렬 | 라벨과 종류 글자를 칸 밖 머리 줄로. `input_kind == "multiline"`이면 칸에 `is-multiline` |
| image | 16:9 `wire-block` 면 가운데 그림 아이콘(인라인 SVG, `aria-hidden="true"`, `currentColor`). 에셋 이름과 애니메이션 종류는 면 아래 캡션(`wire-text`) | SVG 넣기, 캡션을 면 밖으로. `role="img"`·`aria-label`은 지금처럼 면에 |
| icon | 글자 크기를 따르는 원 안 X 표시(`1.715em`, 인라인 SVG, `aria-hidden`) + 아래 이름(`wire-text-dim`). 체크박스와 구분된다 | SVG와 이름 |
| loading | 정지 그림 + 아래 종류 글자. spinner: 28px 원, `wire-block` 테두리에 위쪽만 `wire-text`. skeleton: `wire-block` 막대 세 줄(마지막 60%). progress: `wire-block` 트랙에 자식 요소로 40% 칠함. 모르는 값이나 값 없음: 지금처럼 이름 글자만 | indicator를 고정 사전으로 클래스에 매핑(`is-spinner`·`is-skeleton`·`is-progress`). 모델 문자열을 클래스에 그대로 넣지 않는다 |
| list | 행(`.ss-item`) 최소 높이 `wire-row`, 위아래 여백 `lg`, 아래 1px `wire-border` 선. 첫 행은 실제 자식, 2·3행은 복사본(`aria-hidden`, `data-el` 없음)이라 `opacity: .45` | 행 클래스 `.ss-row` → `.ss-item` |
| container | 아래 5절 | 없음 |
| custom | 지금처럼 점선 iframe | 없음 |
| legacy | 지금처럼 이름 글자 자리 | 없음 |

로딩은 움직이지 않는다. `@keyframes`를 쓰지 않으므로 스크린샷과 스냅샷이 늘 같다.

`.ss-placeholder`는 legacy, 모르는 로딩 값, 이미지 면에서 쓰던 회색 자리다. legacy와 모르는 로딩 값에만 남는다.

### 5. 컨테이너

- `.ss-box`: 테두리 1px 점선 `wire-border`, 모서리 `radius-md`, 안쪽 여백 `lg`, 간격 `lg`. 바탕 없음.
- 스크롤(`is-scroll`): 오른쪽 테두리만 3px 실선 `wire-border`. `overflow: auto`를 지금처럼 두되, 핀이 잘리지 않게 핀 자리(여백 `lg`)가 안에 있다.
- 깊이 구분은 겹친 윤곽과 여백으로 한다. 깊이별 규칙은 없다.

### 6. ID 핀, 노출 미지정, 문구 없음

- ID 핀(`body.show-ids .ss-el[data-el]::before`): 요소 위 바깥 4px부터(`bottom: calc(100% + 4px)`, `left: 0`). 글자 `caption` 11px, 줄 높이 12px, 바탕 `wire-pin`, 글자 `wire-bg`, 모서리 `radius-sm`, `pointer-events: none`.
  - 요소 위 0–4px은 윤곽 띠다. 비교 윤곽(2px, offset 2)과 노출 미지정 윤곽(1px, offset 2)이 여기 들어간다. 핀은 4–16px을 차지하므로 윤곽을 덮지 않는다.
  - 요소 간격, 컨테이너 여백, 목록 행 위아래 여백(`.ss-item`의 `padding: lg 0`)이 모두 `lg` 16이라 핀이 들어갈 자리가 늘 있다. 그래서 핀끼리 겹치지 않고, 핀이 컨테이너 점선 밖으로 나가거나 스크롤 컨테이너에서 잘리지 않는다. 목록 자신의 핀과 첫 행 자식의 핀도 겹치지 않는다. 가로 줄과 겹쳐 놓기(stack)에서는 핀이 요소 폭에서 줄임표로 잘려 이웃 핀과 겹치지 않고, 선택·마우스 때 전체를 위에 보인다(최종 리뷰 반영).
  - 핀을 켜도 배치가 바뀌지 않는다. `data-el`이 없는 목록 복사본에는 핀이 없다. 깊이별 `top` 규칙 세 줄을 지운다.
- 노출 미지정(`.ss-el.is-unspecified`): 점선 1px `wire-line` 윤곽(`outline-offset` 2px, 윤곽 띠 안). 컨테이너는 윤곽을 더하지 않고 자기 점선 테두리를 `wire-line`으로 진하게 한다(점선 두 겹 방지, 구현 뒤 검토에서 정함). 핀과 같은 자리에 "노출 미지정" 글자표를 둔다: `wire-block` 바탕, `wire-text` 글자, 테두리 없음. 지금의 `::after` 오른쪽 위 안쪽 글자를 `::before` 왼쪽 위 바깥으로 옮긴다. 핀을 켜면 한 글자표 "<ID> · 노출 미지정"으로 합친다(`body.show-ids .ss-el.is-unspecified[data-el]::before`의 `content`). 마크업의 `.ss-badge` "노출 미지정" span은 그대로 두고 지금처럼 CSS로 숨긴다.
- 문구 없음(`.ss-missing`): 글자 `wire-error`, 점선 1px `wire-error` 테두리, 바탕 `wire-bg`, 기울임 없음, 크기 `0.857em`. 진한 버튼 면 위에서도 보인다.
- 문구 없음을 띄우는 곳(사용성 리뷰의 오경보 지적): 글자 `text`, 버튼·링크 `label`, 입력 `label`(키가 있을 때, 지금과 같다)에 띄운다. 입력 `placeholder`는 선택 항목이라 값이 없으면 빈 칸으로 그리고 경고하지 않는다. 문구 매핑에서 그 상태 키가 없을 때는 지금처럼 경고한다.
- 비교 윤곽(`.ss-el.d-*`, 2px, offset 2)과 선택 윤곽은 지금 그대로다. 핀과 글자표는 윤곽 띠(0–4px) 위에 있어 윤곽을 덮지 않는다.

### 7. 테스트와 `DESIGN.md`

- `DESIGN.md`:
  - 앞머리에 1절 토큰을 더한다.
  - Colors 절에 새 와이어 색을 설명한다.
  - Layout·Shapes 절에 와이어프레임 크기와 모서리를 적는다.
  - "강조색 두 번째 색 금지", "모서리 세 단", "간격 다섯 단", "와이어프레임 안 크기 값은 그대로 둔다" 문장의 범위를 뷰어 UI로 좁힌다. 와이어프레임 안 규칙은 Components 절 아래 새 하위 절 "와이어프레임"에 적는다: 강조색은 `wire-accent` 하나, 종류별 모양 표, 배치 해석, 핀·미지정·문구 없음.
  - 와이어프레임 클래스는 앞머리 `components`에 넣지 않는다. 뷰어 UI 컴포넌트 목록과 섞이면 `test_components_match_css`의 기본 규칙 찾기와 부딪힌다.
- `test_viewer_design.py`:
  - `WIRE_MARKERS`에 `.ss-wire`, `.ss-item`을 더하고 `test_wire_markers_fixed`를 같이 고친다. `.ss-wire`는 `.ss-wire-before`도 포함한다.
  - `test_id_pin_uses_wire_pin` 선택자 키를 새 선택자로 바꾼다.
  - 대비 쌍을 더한다.
  - 새 검사: 프레임 모서리 토큰 사용, 빈칸에 상태 표시줄 없음(`:not(.is-missing)`), `linear-gradient`·`box-shadow` 없음, `@keyframes` 없음, 깊이별 핀 `top` 규칙 없음.
- `test_render_elements.py`:
  - 종류별 스냅샷을 갱신한다.
  - 목록 행 클래스 `ss-item`과 `ss-row` 없음을 확인한다.
  - 로딩 indicator 사전 매핑(모르는 값은 클래스 없이 글자)을 확인한다.
  - placeholder가 없으면 `ss-missing`이 없음을 확인한다.
  - multiline 클래스를 확인한다.
  - 이미지·아이콘 SVG는 `aria-hidden`이다. 목록 복사본의 `aria-hidden` 개수 검사(`test_list_copies_are_inert`)는 SVG를 빼고 세도록 고친다.
- `snapshots/elements`, `snapshots/compare`, HTML 스냅샷을 갱신한다.
- jsdom(`tests/screen-spec/js/`):
  - #84 assert: 패널이 열린 상태에서 와이어프레임 요소(`.ss-el[data-el]`)를 누르면 패널만 닫히고 선택은 그대로다. 확대 버튼을 누르면 배율이 그대로다. 기존 테스트 "canvas click closes panels and does nothing else"에 더한다.
  - 와이어프레임 요소를 누르면 그 요소가 선택되고 레이어 줄이 맞춰진다. 아직 테스트가 없으면 더한다.
  - 비교 모드를 켜고 꺼도 목록 행(`.ss-item`)의 `hidden`이 바뀌지 않는다. 픽스처에 목록이 없으면 `render_fixtures.py`의 입력 하나에 list 요소를 더한다.
- `viewer.js`: 와이어프레임 마크업에 기대는 곳은 `.ss-row` 질의뿐이다. 이름을 나누면 고칠 것이 없다. 바꿀 일이 생기면 jsdom 테스트를 같이 더한다.

## 빌더에게 맡기는 것

- 세부 px 값(스피너 28px, skeleton 막대 10px, 아이콘 24px, 홈 인디케이터 크기, SVG 경로)은 와이어프레임 규칙 안의 크기라 시안 값을 기본으로 하되 조정해도 된다.
- 규칙 순서. 단 `component_rule("badge")`가 와이어프레임 쪽 `.ss-badge` 규칙을 기본 규칙으로 잡지 않게 한다.
- 구현 뒤 디자인 스킬 검토와 헤드리스 Chrome 확인에서 나온 작은 조정.
