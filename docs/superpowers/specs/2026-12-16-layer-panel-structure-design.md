# 화면 뷰어 레이어 패널을 Figma처럼 구조가 보이게 (#77)

상위 이슈 #66. 화면 뷰어 왼쪽 열의 레이어 줄과 왼쪽 열 섹션(레이어, 상태 전이, 검사)을 바꾼다. #84의 흐림 레이어 줄(`.ss-layer.is-dim`) 대비 지적도 여기서 정한다. 시안은 `.superpowers/brainstorm/79756-1797403308/content/layer-row-v2.html`이다(커밋하지 않는다).

## 왜

- 레이어 줄이 `이름 <small>종류</small>` 글자뿐이다. 깊이는 들여쓰기로만 보여 깊은 트리에서 어느 그룹 소속인지 읽기 어렵다. 들여쓰기 CSS는 `data-depth` 6까지만 있어 더 깊은 줄은 들여쓰지 않는다.
- 검사 배지(⚠)가 이름 바로 뒤에 붙어 줄마다 위치가 다르다.
- 왼쪽 열 섹션이 경계 없이 쌓여 레이어가 많으면 아래 섹션이 밀려난다.
- 흐림 줄(`opacity: .4`)의 글자 대비가 이름 3.1:1, 종류 2.1:1로 WCAG AA(4.5:1) 미달이다(#84, `impeccable detect`). 배지까지 같이 흐려진다.

## 목표

- 레이어 줄 한 줄의 구조를 고정한다: `[깊이 안내선 × 깊이][접기 열][종류 아이콘][이름 · ID][숨김 표시][⚠ 배지 또는 비교 배지]`. 비교 모드의 삭제된 요소 줄(`is-removed`)도 같은 구조다.
- 요소 종류 아이콘을 표 하나로 둔다. 종류가 늘면 한 줄만 더하고, 모르는 종류는 기본 아이콘으로 그린다.
- 선택 줄은 띠 전체를 칠하고, 선택한 요소의 조상 줄은 옅게 칠한다.
- 지금 상태에서 숨김인 줄은 이름·아이콘을 `text-dim` 색으로 하고 오른쪽에 숨김 표시(눈 감김)를 둔다. 색에만 기대지 않는다(#84 판단: C안).
- 왼쪽 열 섹션마다 제목 줄(오른쪽 `prop-section` 제목과 같은 모양)과 구분선을 두고, 제목 줄을 눌러 접는다.
- 레이어가 많아도 상태 전이·검사 섹션이 밀려나지 않게 레이어 섹션 본문만 따로 스크롤한다.

## 하지 않는 것

- 화면 모델 형식, `raw/`, 패널 데이터(`data.layers`, `data.visibility`, `data.compare` 등)의 키는 바꾸지 않는다.
- 레이어 이름 바꾸기, 끌어서 순서 바꾸기, 노출 토글처럼 모델을 고치는 동작은 넣지 않는다(뷰어는 읽기 전용).
- 키보드 ←/→로 접기·펼치기는 넣지 않는다. 지금 키보드 동작(↑/↓ 줄 이동, Esc)은 그대로다.
- 섹션·레이어 접힘을 저장하지 않는다(화면 목록 열 폭과 같다). 새로 열면 모두 펼쳐져 있다.
- 오른쪽 속성 패널 섹션은 바꾸지 않는다(고정 섹션, #78에서 정함).
- 섹션 제목 줄에 개수를 붙이지 않는다. 패널마다 개수 규칙이 달라 패널 표에 새 계약이 필요하다. 필요하면 따로 다룬다.

## 실패로 보는 것

- 같은 입력에서 출력 바이트가 달라진다. 외부 자원이나 웹 폰트가 들어간다.
- 모르는 요소 종류의 줄이 아이콘 없이 그려지거나 렌더가 실패한다.
- 흐림 줄의 이름, ID, 배지가 AA 대비 아래로 떨어진다.
- 패널 닫기 동작(창 넓힘, Esc, 캔버스 클릭)이 바뀐다. `panels.test.mjs`가 지킨다.
- 레이어 줄 클릭·마우스 강조·↑/↓ 이동·접기, 비교 모드 삭제 줄 선택이 지금과 다르게 동작한다.
- 누르는 대상(레이어 줄, 접기 단추, 섹션 제목 단추)이 24px 미만이다.

## 지킬 것

- 단일 파일, 외부 자원 0개, 웹 폰트 없음. 아이콘은 인라인 SVG다. 같은 입력이면 바이트까지 같은 출력.
- `RENDERER_VERSION` 0.10.0 → 0.11.0, `tests/screen-spec/renderer-versions.txt`에 줄을 더한다. 스냅샷을 갱신한다.
- `DESIGN.md` 규칙: 새 모양은 앞머리 `components`에 키로 더하고 같은 PR에서 `viewer.css`에 `.ss-<키>` 기본 규칙을 더한다. 값은 토큰 참조만. 토큰을 더하면 `DESIGN.md`와 `viewer.css` `:root`를 같이 바꾼다. 이름 색 금지, `@` 규칙은 `@media`·`@keyframes`만, `wire-*`는 와이어프레임 안에서만, 그림자·그러데이션 금지, `:root` 밖 원값 금지.
- 노출 표시에 `.ss-chip` 노출 변형을 되살리지 않는다. 새 컴포넌트 `layer-vis`로 한다.
- 새 JS 동작은 `tests/screen-spec/js`의 jsdom 테스트로 지킨다. jsdom 창(1024px)에서는 오른쪽 패널이 접히므로 포커스 테스트는 `narrow: true`로 연다.

## 접근 방식

검토한 것:

1. **Python이 줄을 다 그리고 JS는 클래스만 붙인다(고름).** `layer_rows`가 줄 구조 전체를 그리고, 아이콘은 페이지마다 SVG `symbol` 묶음 하나에 넣어 줄은 `<use>`로 가져다 쓴다. JS는 `is-ancestor`·`is-dim` 클래스와 섹션 접힘만 다룬다. 섹션 접기는 제목 `h2` 안의 `button`(`aria-expanded`)과 JS다.
2. 1과 같지만 섹션 접기를 `<details>`/`<summary>`로. JS가 필요 없지만, `summary` 안 `h2`의 제목 의미가 보조 기술마다 다르게 읽히고 접힘 표시와 포커스가 레이어 접기와 다른 방식이 된다.
3. JS가 `data.layers`로 줄을 그린다. 줄 구조가 스냅샷에서 빠져 Python 테스트가 변경을 못 보고, 삭제 줄 끼우기(`_removed_after`)를 JS에 다시 만들어야 한다.

1을 고른 이유(안정성·확장성): 줄 구조와 아이콘이 Python 출력과 스냅샷으로 지켜진다. 종류는 아이콘 표에, 왼쪽 패널은 패널 표에 한 줄을 더하는 것으로 끝나고 기존 줄의 뜻은 바뀌지 않는다. 섹션 접기가 `_left`에 있어 나중에 더하는 왼쪽 패널(#80 등)도 같은 구조를 받는다.

## 설계

### 레이어 줄 마크업 (`html_viewer.py`)

- 줄 하나를 그리는 함수 하나를 지금 버전 줄과 삭제된 요소 줄(`_removed_row`)이 같이 쓴다. 화면 줄도 같은 구조다(깊이 0, 접기 열은 빈칸, 아이콘 `screen`, ID 없음).
- 줄 마크업(지금 `li` 속성 `class`, `data-el`, `data-parent`, `data-depth`, `hidden`은 그대로):

  ```html
  <li class="ss-layer" data-el="login_button" data-parent="login_form" data-depth="3">
    <span class="ss-layer-guide"></span>×깊이
    <span class="ss-layer-fold">[<button type="button" class="ss-fold" aria-expanded="true" aria-label="접기·펼치기">▾</button>]</span>
    <svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-button"/></svg>
    <span class="ss-layer-label"><span class="ss-layer-name">로그인</span><small>login_button</small></span>
    <svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>
    [<span class="ss-badge">⚠2</span>]
  </li>
  ```

- 안내선 수는 `data-depth` 값과 같다(화면 줄 0, 최상위 요소 1). 깊이 제한이 없어진다. 지금의 `data-depth` 들여쓰기 규칙 6개는 지운다.
- 접기 열은 자식이 없어도 빈 칸으로 둔다(아이콘 위치가 깊이마다 일정하게).
- 이름: 모델 `name`이 비어 있지 않은 문자열이면 이름, 아니면 ID. ID `small`은 이름이 ID와 다를 때만 둔다.
- 종류 글자(`<small>종류</small>`)는 아이콘으로 바뀌어 없어진다. 종류 이름은 속성 패널의 종류 줄에서 본다. 아이콘은 `aria-hidden`이다. 레이어 줄은 지금도 포커스를 받지 않고(↑/↓는 문서 단위 키 처리) 화면 밖 숨김 글자는 `:root` 밖 원값 없이 만들 수 없어 두지 않는다. (내 판단)
- 삭제된 요소 줄의 접기 열은 늘 빈칸이다(지금도 단추가 없다). 옛 버전 `has_children`은 자식이 지금 버전 줄로 옮겨 갔을 수 있어 단추 조건으로 쓰지 않는다. `rowCollapsed`는 지금처럼 `data-parent` 사슬로 접힘을 따진다. (내 판단)
- 숨김 표시 `ss-layer-vis`는 모든 요소 줄에 넣고(화면 줄 제외), CSS가 `is-dim`일 때만 보인다. JS가 마크업을 더하지 않아도 되게 하려는 것이다.
- ⚠ 배지(`_badge`)는 지금처럼 실패 수가 있을 때만 둔다. 앞 공백 글자는 지운다(flex 줄이라 간격은 CSS가 준다).

### 아이콘 표

- `html_viewer.py`(또는 새 모듈)에 `LAYER_ICONS = {"container": "<path …/>", "text": …, …}` 하나. 키: `screen`, `container`, `text`, `button`, `link`, `input`, `image`, `list`, `loading`, `icon`, `custom`, `legacy`, `default`, 그리고 숨김 표시용 `hidden`. 모양은 시안(`layer-row-v2.html`의 `symbol`)을 따른다. 16×16 viewBox, `fill="none" stroke="currentColor"`, 색은 CSS가 준다.
- 레이어 목록 앞에 `<svg class="ss-icons" aria-hidden="true"><defs><symbol id="ss-i-<키>" viewBox="0 0 16 16">…</symbol>…</defs></svg>`를 한 번 넣는다. 표의 모든 키를 표 순서대로 넣는다(쓰는 종류만 고르지 않는다: 출력이 입력과 무관하게 일정하고, 비교 모드 삭제 줄의 종류도 빠지지 않는다).
- 줄의 종류 → 아이콘 키: 표에 있으면 그 키, 아니면(빈 종류, 모르는 종류) `default`. `use`의 `href`에는 표 키만 들어가므로 모델 문자열이 id에 들어가지 않는다.
- 종류를 더할 때: 표에 한 줄. `elements.py`의 `@drawer`와 별개다(와이어프레임 모양과 레이어 아이콘은 따로 바뀔 수 있다).
- CSP(`img-src data:`, `default-src 'none'`)에서 같은 문서 안 `<use href="#…">`는 막히지 않는다. 헤드리스 Chrome에서 확인한다.

### 왼쪽 열 섹션 (`_left`)

- 섹션 마크업:

  ```html
  <section class="ss-panel" data-panel="layers">
    <h2><button type="button" class="ss-panel-toggle" aria-expanded="true" aria-controls="ss-panel-layers">레이어</button></h2>
    <div class="ss-panel-body" id="ss-panel-layers">…패널 본문…</div>
  </section>
  ```

- 제목 줄 모양은 `prop-section` 제목과 같다: `caption` 크기, `title` 굵기, `text-dim`, 최소 높이 `xl`. 섹션 사이 위 `line` 1px 구분선, 첫 섹션은 없음. 앞에 접힘 표시 ▾/▸(접기 단추와 같은 글자). 단추는 제목 줄 폭 전체다.
- 접으면 `.ss-panel-body`에 `hidden`. 섹션마다 따로, 처음엔 모두 펼침, 저장하지 않음.
- 레이어 섹션이 접혀 있어도 캔버스 클릭·↑/↓·검사 항목 클릭으로 선택하는 동작은 그대로이고, 섹션을 저절로 펼치지 않는다(사용자가 접은 것을 존중). (내 판단)
- 스크롤(사용자 결정: B안): 왼쪽 열 `.ss-left`는 세로 flex다. 레이어 섹션(`data-panel="layers"`)이 남는 높이를 채우고(`flex: 1 1 auto`, `min-height: 0`), 그 본문이 안에서 스크롤한다. 다른 섹션은 제 높이(`flex: none`). 레이어 섹션을 접으면 제목 줄 높이만 남고 그 자리를 아래 섹션이 쓴다. 상태 전이도·검사 목록이 길어 남는 높이가 없으면 왼쪽 열 전체가 지금처럼 스크롤한다. 그러려면 펼친 레이어 섹션이 0으로 줄지 않아야 해서 최소 높이 `calc(var(--ss-space-xl) * 6)`을 둔다(기존 토큰, 최종 리뷰에서 바꿈). 접힌 레이어 섹션은 최소 높이 0.
  - 어느 섹션이 남는 높이를 채우는지는 CSS가 `data-panel` 값으로 정한다. 패널 표에 새 계약을 더하지 않는다. (내 판단)
  - 선택 줄 `scrollIntoView({block: "nearest"})`는 가장 가까운 스크롤 영역(레이어 본문)을 기준으로 움직이므로 JS는 그대로다.
  - 1100px 미만 겹침 패널은 지금 `body.is-panels-open .ss-left { display: block }`이다. 이 규칙도 flex로 바꿔 넓은 창과 같게 한다.
- 가운데 아래 슬롯(`center-bottom`)의 `.ss-panel`은 바꾸지 않는다. 새 규칙은 `.ss-left` 아래에만 건다.

### 상태와 색

- 선택(`is-selected`): 띠 전체 `primary-bg`, 아이콘 `primary`. 지금과 같은 바탕.
- 선택의 조상(`is-ancestor`): 새 토큰 `primary-faint` `#0d99ff14` 바탕. `text`·`text-dim`이 그 바탕(`panel`에 섞은 색) 위에서 AA인지 테스트로 지킨다(계산상 `text-dim` 약 5.3:1). 화면 줄도 요소가 선택되면 조상이다. 상태 어휘는 그대로 다섯 개이고, `is-ancestor`는 "선택" 어휘의 변형으로 `DESIGN.md`에 적는다.
- 올림: `raise`(지금과 같음). 규칙 순서는 `is-ancestor` → 올림 → `is-selected`. 조상 줄에 마우스를 올리면 `raise`가 보이고, 선택 줄은 올려도 선택 바탕을 유지한다(지금 순서와 같다). (내 판단)
- 흐림(`is-dim`, 지금 상태에서 숨김): `opacity`를 쓰지 않는다. 이름·ID·아이콘 `text-dim`, 숨김 표시 `layer-vis` 보임(`text-dim`). 배지 색은 그대로. 이 바뀐 모양을 `DESIGN.md` `layer` 줄에 적는다.
- 삭제된 요소(`is-removed`): `opacity`를 쓰지 않는다. 이름 `text-dim`과 취소선. 같은 줄 구조.
- 비교 배지(`.ss-layer.d-*::after`)와 ⚠ 배지, 숨김 표시는 이름 칸(`ss-layer-label`, flex 1, 넘치면 말줄임) 뒤에 오므로 줄 오른쪽 끝에 모인다. 비교 모드에서 ⚠ 배지는 지금처럼 숨긴다.

### `DESIGN.md`·`viewer.css`

- 토큰: `colors.primary-faint: "#0d99ff14"`, `:root`에 `--ss-primary-faint`. `## Colors`에 쓰는 곳(레이어 조상 줄 바탕)을 적는다.
- `layer` 컴포넌트: 앞머리 값은 새 기본 규칙과 맞춘다(`typography.label`, 새 padding). 본문 표에 줄 구조, 선택·조상·흐림·삭제 모양, 아이콘 표 위치를 적는다. 레이어 들여쓰기 문장(`calc(var(--ss-space-md) * n + …)`)은 안내선 설명으로 바꾼다.
- 새 컴포넌트 `layer-vis`(`.ss-layer-vis`): `textColor: "{colors.text-dim}"`. 숨김 표시. 평소 감춤, `is-dim` 줄에서 보임.
- `panel` 컴포넌트: 왼쪽 열 섹션 제목 줄 모양과 접기 단추(`.ss-panel-toggle`)를 본문 표에 적는다. 앞머리 값이 바뀌면 같이 바꾼다.
- 크기: 안내선 폭 `md`, 접기 열 `xl`, 아이콘 `lg`, 줄 최소 높이 `xl`, 단추 최소 `xl`. 모두 `--ss-space-*`.

### JS (`viewer.js`)

- `select()`: 지금처럼 `is-selected`를 붙인 뒤, 선택한 줄의 `data-parent`를 따라 조상 줄과 화면 줄에 `is-ancestor`를 붙인다. 선택이 바뀌면 지난 `is-ancestor`를 모두 지운다. 화면 선택(`null`)이면 조상 없음. 삭제된 요소 줄을 고르면 그 줄의 `data-parent` 사슬을 쓴다.
- `applyFold()`: 접기 단추 글자(▾/▸)와 `aria-expanded`는 지금과 같다. 단추 부모가 `li`가 아니라 `span.ss-layer-fold`가 되므로 클릭 처리에서 줄은 `closest(".ss-layer")`로 찾는다.
- 섹션 접기: `.ss-panel-toggle` 클릭 → `aria-expanded`와 본문 `hidden`, 단추 앞 ▾/▸를 바꾼다. 레이어 줄 클릭 처리보다 먼저 본다.
- `applyState()`의 `is-dim` 토글은 그대로(CSS만 바뀐다).

## 테스트

- Python(`test_render_html.py`, `test_render_compare.py`): 줄 구조(안내선 수 = 깊이, 접기 열 항상, 아이콘 `use` 키, 이름·ID 규칙), 모르는 종류와 빈 종류 → `default`, 아이콘 묶음이 페이지에 한 번, 삭제 줄이 같은 구조, 섹션 제목 단추와 본문 `id`/`aria-controls`. 기존 단언 중 마크업 문자열을 통째로 비교하는 것은 새 구조로 고친다.
- `test_viewer_design.py`: `primary-faint` 토큰 대비(`text`, `text-dim` on `primary-faint`+`panel`), `layer-vis` 컴포넌트 대조, `.ss-layer.is-dim`·`.is-removed`에 `opacity`가 없음, `data-depth` 들여쓰기 규칙이 없음, 누르는 대상 최소 `xl`(줄, `.ss-fold`, `.ss-panel-toggle`).
- jsdom(`tests/screen-spec/js/`, 새 `layers.test.mjs` 또는 기존 파일): 요소 선택 시 조상 줄과 화면 줄에만 `is-ancestor`, 선택 바꾸면 갱신, 화면 선택이면 없음. 비교 모드 삭제 줄 선택 시 조상. 레이어 접기 단추가 새 위치에서도 동작. 섹션 제목 단추 클릭으로 본문 `hidden`·`aria-expanded` 토글, 다시 누르면 펼침. 섹션 단추 포커스 테스트는 `narrow: true`. 레이어 본문이 스크롤 영역인지(`.ss-left` flex, 레이어 섹션 채움)는 `test_viewer_design.py`에서 CSS로 본다.
- 헤드리스 Chrome으로 검사·비교 모드와 1100px 미만 겹침 패널을 실제로 그려 본다. 레이어가 많은 화면에서 검사 섹션이 보이는지, 레이어 섹션을 접으면 아래 섹션이 올라오는지 본다. 디자인 스킬(impeccable, antislop-ui)로 검토한다.

## 이어받을 것 (머지 뒤 이슈에 남김)

- #84: `is-dim` 판단 결과(C안: `text-dim` + 숨김 표시 `layer-vis`, opacity 없음).
- #80: 왼쪽 열 섹션 구조(`_left`가 제목 단추와 본문을 감싼다. 왼쪽 패널을 더하면 접기를 그대로 받는다).
