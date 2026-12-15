# 화면 목록 index.html에 뷰어와 같은 스타일 입히기 (#71)

상위 이슈 #66. `screen-spec render`가 만드는 화면 목록 `build/screens/index.html`을 뷰어와 같은 어두운 테마와 `DESIGN.md` 토큰으로 그린다. 시안은 `.superpowers/brainstorm/559-1797311085/content/index-table-v4.html`(표와 열 경계 끌기), `index-menu-v5.html`(버전 메뉴 B안)이다. 커밋하지 않는다.

## 왜

- 지금 목록은 스타일이 거의 없다. `h2`(앱), `h3`(화면), `ul`(버전마다 `li`) 구조에 어두운 바탕, 링크색, `.ss-failed` 흐림만 받는다(`html_viewer.render_index`, `viewer.css` "목록 페이지" 절).
- 목록에서 뷰어로 넘어갈 때 다른 도구처럼 보인다. 목록은 기획자가 렌더 결과에서 화면과 버전을 골라 뷰어를 여는 첫 화면이다.
- 버전이 많아지면 버전마다 한 줄인 지금 목록은 길어지고, 칩으로 늘어놓아도 칸이 여러 줄로 늘어난다.

## 목표

- 앱마다 제목과 표를 두고, 표는 열 머리(ID · 화면 · 버전)가 있어서 각 칸이 무엇인지 읽힌다.
- 현행 버전은 한 번 눌러 연다. 다른 버전은 메뉴에서 고른다. 버전 수가 늘어도 줄 높이가 늘지 않는다.
- 열 경계를 끌어 열 폭을 조절한다. 한 표에서 바꾸면 모든 앱 표가 같이 바뀐다.
- 뷰어와 같은 토큰·칩을 쓴다. 새 UI는 `DESIGN.md` 컴포넌트로 더한다.

## 하지 않는 것

- 목록 항목(`IndexEntry`), 항목을 모으는 `render_cmd._index_entries`, 링크 경로(`href`)는 바꾸지 않는다. 화면 모델 형식과 `raw/`도 바꾸지 않는다.
- 뷰어에서 목록으로 돌아가는 링크, 화면 간 링크는 #80 범위다.
- 열 폭을 저장하지 않는다(새로 고침하면 기본 폭). 검색·정렬·필터는 없다.

## 실패로 보는 것

- 같은 입력에서 출력 바이트가 달라진다(시간, 난수, 해시 순서가 들어간다).
- 스크립트가 없거나 실패하면 버전을 열 수 없다.
- 외부 자원이 하나라도 들어간다. 웹 폰트를 쓴다.
- 메뉴 항목이 링크가 아니라서 새 탭 열기나 가운데 클릭이 안 된다.

## 지킬 것

- 단일 파일, 외부 자원 0개. CSP는 지금 그대로(`script-src 'unsafe-inline'`이 이미 있다).
- 같은 입력이면 바이트까지 같은 출력. 스크립트가 만드는 것(열 경계 손잡이, 열 폭)은 출력 HTML에 들어가지 않는다.
- `RENDERER_VERSION` 0.8.0 → 0.9.0, `tests/screen-spec/renderer-versions.txt`에 줄을 더한다. 스냅샷을 갱신한다.
- `DESIGN.md` 규칙: 컴포넌트 값은 토큰 참조만, `.ss-<키>` 기본 규칙과 앞머리 값이 같다, `:root` 밖 원값 금지(`font-size`·`border-radius`·`padding`·`margin`·`gap`), 이름 색 금지, `@` 규칙은 `@media`·`@keyframes`만, `wire-*` 토큰은 와이어프레임 안에서만.
- JS 동작은 `tests/screen-spec/js`의 jsdom 테스트로 지킨다.

## 접근 방식

사용자와 시안으로 고른 것이다.

| 결정 | 고른 것 | 버린 것과 이유 |
|---|---|---|
| 화면 줄 배치 | 표(열 머리 있음), 앱마다 제목과 자기 표 | 열 머리 없는 줄 목록: 칸이 무엇인지 읽히지 않는다. 표 하나에 앱 묶음 머리 줄: 앱마다 열 머리가 있어야 한다는 사용자 판단 |
| 버전 표시 | 현행 칩 하나 + "전체 N" 메뉴 | 칩 나열: 버전이 많으면 줄이 늘어난다. 메뉴 하나(버튼에 현행 표시): 가장 자주 여는 현행이 두 번 눌러야 열린다 |
| 메뉴 구현 | `<details>`/`<summary>` 안에 진짜 링크 목록 | `<select>`: 항목이 링크가 아니라 스크립트 없이는 이동하지 않고 새 탭 열기가 안 된다 |
| 열 폭 | 끌어서 조절, 모든 앱 표 같이, 저장 안 함 | `localStorage` 저장: `file://`에서 브라우저마다 동작이 달라 숨은 상태가 된다. 저장 키는 나중에 바꾸기 어렵다(안정성) |

## 설계

### 마크업 (`render_index`)

```html
<body class="ss-index">
<h1 class="ss-index-title">화면 목록</h1>
<section class="ss-app-group">
<h2>sample</h2>
<div class="ss-index-table">
<table>
<colgroup><col class="is-id"><col class="is-name"><col class="is-versions"></colgroup>
<thead><tr><th scope="col">ID</th><th scope="col">화면</th><th scope="col">버전</th></tr></thead>
<tbody>
<tr class="ss-index-row"><td class="ss-index-id">A-002</td><td>로그인</td><td><div class="ss-index-versions">
  <a class="ss-chip is-current" href="…">v0.2.0 <b>현행</b></a>
  <details class="ss-menu"><summary>전체 3</summary><ul class="ss-menu-list">
    <li><a href="…">v0.2.1</a></li>
    <li class="is-current"><a href="…">v0.2.0 <em>현행</em></a></li>
    <li class="is-dim"><span>v0.1.0 <em>그리지 못함</em></span></li>
  </ul></details>
</div></td></tr>
</tbody>
</table>
</div>
</section>
<script>…index.js…</script>
</body>
```

- 묶음: 지금처럼 입력 순서대로 앱(`e.app`), 화면(`(screen_id, screen_name)`)으로 묶는다. 앱이 바뀌면 `section`, 화면이 바뀌면 `tr` 하나.
- 화면 줄의 버전 칸:
  - 현행 칩: 그 화면 항목 중 `current`가 참인 것의 마지막(입력 순서). 링크가 있으면 `<a class="ss-chip is-current">버전 <b>현행</b></a>`, `href`가 `None`이면 `<span class="ss-chip is-current is-dim">버전 <b>현행</b> 그리지 못함</span>`.
  - 현행이 없고 버전이 하나: 그 버전 칩 하나(`<a class="ss-chip">` 또는 `<span class="ss-chip is-dim">버전 그리지 못함</span>`).
  - 현행이 없고 버전이 둘 이상: `<span class="ss-index-none">현행 없음</span>`과 메뉴.
  - 버전이 둘 이상이면 메뉴를 둔다. 버전이 하나면 메뉴를 두지 않는다.
- 메뉴: 요약은 `전체 N`(N은 그 화면 항목 수, 그리지 못한 버전 포함). 목록은 입력 순서의 역순(입력이 오름차순이라 최신이 맨 위). 링크가 있는 항목은 `<a>`, 없는 항목은 `<li class="is-dim"><span>… <em>그리지 못함</em></span>`. 현행 항목은 `li.is-current`와 `<em>현행</em>`. 현행인데 그리지 못한 항목은 `li.is-current.is-dim`과 `<em>현행 · 그리지 못함</em>`. 한 화면에 `current`가 참인 항목이 여럿이면(`render_cmd._is_current`는 버전마다 따로 본다) 칩은 마지막 하나지만 메뉴는 참인 항목 모두에 표시한다. 목록이 데이터를 고쳐 읽지 않아야 현행이 겹친 문제가 보인다. (내 판단) 스냅샷 입력에 이 경우를 넣는다.
- 링크: `href`는 지금처럼 `quote(e.href, safe="/")`를 `esc`한다. 값은 그대로다.
- 빈 목록: 항목이 없으면 `h1` 아래에 `<p class="ss-index-empty">그린 화면이 없다.</p>`만 둔다. 표는 없다.
- 목록 페이지 끝에 `<script>`로 새 자산 `renderer/assets/index.js`를 인라인한다. `viewer.js`와 `#ss-data`는 넣지 않는다.
- 클래스 `.ss-failed`, `.ss-current`, `body.ss-index a` 규칙은 지운다(목록 페이지에서만 썼다).

### 모양 (`viewer.css`)

- 바탕: `body.ss-index`는 지금처럼 문서 흐름(`display: block; height: auto`), 여백 `xl`. 제목 `h1`은 `title`.
- 앱 제목 `h2`: `label` 크기, `title` 굵기, `text`. 앱 사이 간격 `xl`.
- 표: `width: 100%`, `table-layout: fixed`, `border-collapse: collapse`. 기본 열 폭은 ID `6em`, 화면 `40%`, 버전 나머지(`col.is-id`, `col.is-name`). 열 머리 `th`는 `caption`, `text-dim`, 굵기 `caption`, 아래 `line` 1px. 화면 줄 `td`는 여백 `sm`, 아래 `line` 1px, `vertical-align: middle`. ID 칸은 `label`·`text-dim`, 줄바꿈 안 함. 화면 이름은 칸 안에서 줄을 바꾼다(`overflow-wrap: anywhere`).
- 줄 전체에는 올림(hover) 모양이 없다. 누를 수 있는 것은 칩과 메뉴뿐이다.
- 칩: 기존 `.ss-chip`. 링크 칩은 밑줄 없음. 새 변형 둘(기존 뜻은 그대로):
  - `is-current`: 테두리 `primary`, 바탕 `primary-bg`, 글자 `text`, `<b>현행</b>`은 `primary`.
  - `is-dim`: 점선 테두리, 바탕 없음, 글자 `text-dim`, `cursor: default`.
- 메뉴 `.ss-menu`: 요약 단추는 `tool`과 같은 크기 감(`caption`, 여백 `0 sm`, 모서리 `sm`, `line` 테두리, 바탕 `bg`), 끝에 `▾`(`text-dim`). 올림 `raise`, 열림은 테두리 `primary`. 브라우저 기본 삼각형은 감춘다(`list-style: none`, `::-webkit-details-marker`). 목록 `.ss-menu-list`는 요약 아래 `xs` 띄워 겹쳐 뜬다(`position: absolute`, `z-index`), 바탕 `panel`, `line` 테두리, 모서리 `md`, 안쪽 여백 `xs`, 최소 폭 `12em`, 최대 높이 `15em`을 넘으면 세로 스크롤. 항목은 `label`, 여백 `xs sm`, 모서리 `sm`, 올림 `raise`. 항목 오른쪽 꼬리표(`em`)는 `caption`, `text-dim`, 기울임 없음. 현행 꼬리표는 `primary`. 그리지 못한 항목은 `text-dim`.
- 열 경계 손잡이 `.ss-index-grip`(스크립트가 만든다): 표 감싸개 `.ss-index-table`(`position: relative`) 안에서 경계 위치에 표 높이 전체로 선다. 잡는 폭 `sm`, 커서 `col-resize`, `touch-action: none`. 평소 안 보인다. 올림이면 `text-dim` 1px 선, 끄는 중(`is-active`)과 키보드 포커스(`:focus-visible`)면 `primary` 2px 선. 끄는 동안 `body.is-resizing`은 커서 `col-resize`, 글 선택 막음.
- 원값: 위 크기는 모두 토큰이다. `6em`·`40%`·`12em`·`15em`은 `width`·`min-width`·`max-height`라 원값 금지 범위 밖이고 em·%다. 새 토큰은 없다.

### 동작 (`index.js`)

`viewer.js`와 따로 둔다. 목록 페이지에만 들어가고 뷰어에는 들어가지 않는다.

- 열 폭 조절:
  - 시작 때 `.ss-index-table`마다 손잡이 둘(ID|화면, 화면|버전)을 만든다. `role="separator"`, `aria-orientation="vertical"`, `aria-label`("ID와 화면 열 경계", "화면과 버전 열 경계"), `tabindex="0"`, `aria-valuenow`·`aria-valuemin`·`aria-valuemax`(경계 왼쪽 열 폭, px 정수).
  - 끌기: 포인터 이벤트와 `setPointerCapture`. 경계 양옆 열만 폭을 주고받는다(ID|화면은 ID와 화면, 화면|버전은 화면과 버전).
  - 키보드: 손잡이에 포커스가 있을 때 ←/→로 16px씩 움직인다.
  - 처음 폭: 어느 손잡이든 두 번 누르면 두 경계 모두 기본 폭(CSS 값)으로 돌아간다. `col`의 인라인 폭을 지운다.
  - 최소 폭: ID `4em`, 화면 `6em`, 버전 `8em`(목록 글자 크기 기준). 넘치면 끝까지 밀지 않고 멈춘다. 창 크기가 바뀌면 다시 맞추고 손잡이 위치를 다시 잡는다.
  - 폭은 페이지 하나의 상태다. 한 표에서 바꾸면 모든 표의 `col.is-id`·`col.is-name`에 같은 px 폭을 넣는다. 저장하지 않는다.
- 메뉴:
  - 열고 닫기는 `<details>` 기본 동작이다. 스크립트는 다음만 더한다.
  - 하나를 열면 다른 열린 메뉴를 닫는다.
  - 메뉴 밖을 누르면 닫는다.
  - Esc를 누르면 열린 메뉴를 닫고 그 요약으로 포커스를 돌린다.
- 스크립트가 없으면 고정 기본 폭의 표와 열고 닫히는 메뉴(닫기는 요약을 다시 눌러서)로 모든 버전을 열 수 있다.

### `DESIGN.md`

- `components`에 둘을 더한다(값은 각 기본 규칙과 같게):
  - `index-row`: 목록 페이지 화면 줄 `.ss-index-row`. `textColor: "{colors.text}"`, `typography: "{typography.body}"`.
  - `menu`: 버전 메뉴 `.ss-menu`. `textColor: "{colors.text}"`, `typography: "{typography.caption}"`.
- Components 표에 두 줄을 더하고, "목록 페이지의 목록 줄은 #71에서 더한다." 줄을 지운다.
  - `index-row`: 목록 페이지 표의 화면 줄. 표 감싸개 `.ss-index-table`, 열 머리, ID 칸 `.ss-index-id`, 버전 칸 `.ss-index-versions`, 열 경계 손잡이 `.ss-index-grip`, 현행 없음 글자 `.ss-index-none`, 빈 목록 `.ss-index-empty`, 제목 `.ss-index-title`이 이 컴포넌트에 속한다.
  - `menu`: 요약 단추와 떠 있는 링크 목록 `.ss-menu-list`. 항목 현행(`is-current`), 그리지 못함(`is-dim`).
  - `chip` 줄에 버전 변형 `is-current`(현행), `is-dim`(그리지 못함)을 적는다.
- Layout 절에 목록 페이지 한 단락: 문서 흐름, 앱마다 제목과 표, 열 폭 기본값과 최소값, 끌어서 조절(저장 안 함).
- 토큰은 더하거나 바꾸지 않는다.

### 테스트

- `test_render_html.RenderIndexTest`: 표 구조(앱마다 `section`·`table`·`thead`), 열 머리 글, 현행 칩, 메뉴 유무(버전 1개면 없음), 메뉴 순서(역순), 그리지 못한 버전(링크 없음), 현행 없음, 빈 목록 문장, 링크 경로 그대로, `<script>` 하나(지금 "스크립트 없음" 단언을 바꾼다), 같은 입력이면 같은 바이트.
- 목록 페이지 스냅샷: `tests/screen-spec/snapshots/index/`에 대표 입력 하나의 출력을 둔다. 빌더가 기존 스냅샷 방식(`snapshots/compare`, `snapshots/elements`)을 따른다.
- `test_viewer_design.py`: 새 컴포넌트는 기존 테스트(`test_components_have_selectors`, `test_components_match_css`, 원값·이름 색 금지)가 그대로 본다. 더할 것: 손잡이 평소 투명, 메뉴 목록 `position: absolute`와 `max-height`, 표 `table-layout: fixed`.
- jsdom(`tests/screen-spec/js/index.test.mjs`, 픽스처 `index.html`을 `render_fixtures.py`에 더한다): 손잡이 생성과 aria 속성, 끌기(포인터 이벤트)로 두 열 폭이 바뀌고 다른 앱 표도 같이 바뀜, 최소 폭에서 멈춤, ←/→, 두 번 눌러 초기화, 메뉴 하나만 열림, 바깥 클릭·Esc로 닫힘과 포커스 복귀. jsdom은 배치를 계산하지 않으므로 폭 계산은 `offsetWidth`·`getBoundingClientRect` 대역으로 본다.
- `test_render_cmd.py`의 목록 단언(`>v0.0.1</a>` 개수)은 새 마크업에 맞춘다.

### 검토

- 디자인 스킬 `impeccable`, `antislop-ui`로 검토한다.
- 헤드리스 Chrome으로 실제 렌더 결과를 넓은 창과 좁은 창(390px)에서 찍어 본다. 메뉴를 연 모습, 끈 뒤 모습도 본다.

## 빌더에게 맡기는 것

- CSS 선택자 세부 이름(위에서 정한 클래스 밖), 손잡이 위치 계산 방식.
- `index.js` 안의 함수 나눔. jsdom 하네스(`harness.mjs`)를 목록 페이지에도 쓸 수 있게 넓히는 방식.
- 스냅샷 입력의 구성(현행, 그리지 못함, 버전 여럿, 앱 둘이 들어가게).
