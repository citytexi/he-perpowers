---
version: alpha
name: screen-spec viewer
description: 화면 명세 뷰어의 어두운 테마. 흰 와이어프레임을 중립 회색 캔버스 위에 놓고 강조색은 파랑 하나만 쓴다.
colors:
  bg: "#1e1e1e"
  panel: "#2c2c2c"
  raise: "#3a3a3a"
  line: "#3a3a3a"
  text: "#e6e6e6"
  text-dim: "#a6a6a6"
  primary: "#0d99ff"
  primary-bg: "#0d99ff26"
  primary-faint: "#0d99ff14"
  warn: "#ff8a3d"
  ok: "#2fbf71"
  add: "#2fbf71"
  mod: "#f5a623"
  mov: "#b07cff"
  del: "#ff5c5c"
  wire-bg: "#ffffff"
  wire-block: "#e6e6e6"
  wire-text: "#333333"
  wire-line: "#888888"
  wire-error: "#bb3333"
  wire-pin: "#3366cc"
  wire-border: "#c4c4c4"
  wire-text-dim: "#767676"
  wire-accent: "#0b7285"
  wire-scrim: "#00000066"
  wire-scrim-dark: "#ffffff66"
typography:
  caption:
    fontSize: 11px
    fontWeight: 400
    lineHeight: 1.4
  label:
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.4
  body:
    fontSize: 13px
    fontWeight: 400
    lineHeight: 1.5
  title:
    fontSize: 15px
    fontWeight: 600
    lineHeight: 1.3
  wire-body:
    fontSize: 14px
    fontWeight: 400
    lineHeight: 1.5
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  device-phone: 360px
  device-small: 320px
  device-tablet: 768px
  device-height: 640px
  wire-tap: 44px
  wire-row: 56px
rounded:
  sm: 4px
  md: 6px
  full: 999px
  wire-frame: 16px
components:
  top:
    backgroundColor: "{colors.panel}"
    padding: "{spacing.sm} {spacing.md}"
  mode:
    textColor: "{colors.text-dim}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "{spacing.xs} {spacing.md}"
  tool:
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "{spacing.xs} {spacing.sm}"
  toggle:
    textColor: "{colors.text}"
    typography: "{typography.label}"
  select:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "{spacing.xs} {spacing.sm}"
  chip:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    typography: "{typography.caption}"
    rounded: "{rounded.full}"
    padding: "0 {spacing.sm}"
  badge:
    backgroundColor: "{colors.raise}"
    textColor: "{colors.warn}"
    typography: "{typography.caption}"
    rounded: "{rounded.full}"
    padding: "0 {spacing.xs}"
  panel:
    padding: "0 {spacing.md}"
  layer:
    typography: "{typography.label}"
    padding: "0 {spacing.md} 0 {spacing.xs}"
  layer-vis:
    textColor: "{colors.text-dim}"
  prop-row:
    typography: "{typography.label}"
    padding: "{spacing.xs} 0"
  prop-section:
    padding: "{spacing.xs} 0 {spacing.sm}"
  vis:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    typography: "{typography.caption}"
    rounded: "{rounded.full}"
    padding: "0 {spacing.sm}"
  canvasbar:
    backgroundColor: "{colors.bg}"
    padding: "{spacing.xs} {spacing.md}"
  frame-label:
    textColor: "{colors.text-dim}"
    typography: "{typography.caption}"
  row-head:
    textColor: "{colors.text}"
    typography: "{typography.label}"
  zoom:
    backgroundColor: "{colors.panel}"
    rounded: "{rounded.md}"
    padding: "{spacing.xs}"
  index-row:
    textColor: "{colors.text}"
    typography: "{typography.body}"
  menu:
    textColor: "{colors.text}"
    typography: "{typography.caption}"
  flow-bar:
    backgroundColor: "{colors.bg}"
    padding: "{spacing.sm} {spacing.md}"
  flow-node:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 {spacing.sm}"
---

# screen-spec 뷰어 디자인

이 파일은 `screen-spec render`가 만드는 화면 뷰어의 디자인 기준이다. 렌더러 입력이 아니다. 뷰어 모양은 `renderer/assets/viewer.css`의 바이트로만 정해지고, `tests/screen-spec/test_viewer_design.py`가 두 파일이 맞는지 본다. 이 파일의 설명만 고친 PR은 `RENDERER_VERSION`을 올리지 않는다. 배치 규칙(왼쪽 패널 섹션 높이·스크롤, 흐름 바 쌓기·sticky·칸 정렬, 핀 위치·간격, 목록 표 폭)을 바꾸면 `tests/screen-spec/browser/`의 해당 테스트도 함께 고친다.

## Overview

기획 검토용 도구 화면이다. 상태마다 나란히 놓인 흰 와이어프레임이 주인공이고, 뷰어는 그 주변에서 물러나 있다. 바탕은 색 기운 없는 중립 회색이고 강조색은 파랑 하나다. 와이어프레임과 비교 모드 색이 바탕 색과 섞이지 않게 하기 위해서다. 장식(그림자, 그러데이션, 큰 모서리)은 쓰지 않는다.

## Colors

- `bg`: 앱 바탕과 캔버스. `panel`: 상단 막대와 좌우 패널. `raise`: 세그먼트 선택, 버튼·줄 올림. `line`: 구분선과 칩 테두리.
- `text`는 본문, `text-dim`은 보조 글자와 키 이름. 둘 다 `bg`·`panel` 위에서 WCAG AA(4.5:1)를 넘는다. `text-dim`은 `raise`와 선택 바탕(`primary-bg`를 `panel`에 섞은 색) 위에서도 AA다.
- `primary`는 선택, 현재 상태, 링크에만 쓴다. `primary-bg`는 선택된 칩·레이어 바탕이다. `primary-faint`는 선택한 요소의 조상 레이어 줄 바탕이다(`text`·`text-dim`이 그 위에서 AA).
- `warn`은 검사 경고, `ok`는 노출 칩과 통과.
- `add` `mod` `mov` `del`은 비교 모드 변경 표시다. 값은 바꾸지 않는다.
- `wire-*`는 와이어프레임 안에서만 쓴다. 와이어프레임은 어두운 바탕 위에서도 흰색이다. `wire-pin`은 ID 핀 바탕이다(흰 글자와 AA 대비). `wire-border`는 컨테이너 점선, 목록 구분선 같은 장식 선, `wire-line`은 입력 칸 테두리와 점선 표시(흰 바탕 3:1 이상), `wire-text-dim`은 placeholder와 종류 글자(흰 바탕 AA), `wire-error`는 "문구 없음". `wire-accent`는 링크 글자에만 쓰는 와이어프레임 안의 유일한 강조색이다. 뷰어 `primary`(선택)와 비교 색과 겹치지 않는 청록이다. 흐린 와이어 글자는 흰 바탕 위에만 놓는다(겹쳐 뜨는 요소의 어두운 면 아래는 예외, "와이어프레임"의 "겹쳐 뜨는 요소"). `wire-scrim`은 그 어두운 면이고, `wire-scrim-dark`는 다크 보기에서 대신 쓰는 값이다(프레임을 반전하므로 흰색이 검게 보인다). 둘 다 불투명도 40%다.

CSS 변수 이름은 `--ss-<키>`다. 예: `colors.primary` → `--ss-primary`.

## Typography

글꼴은 시스템 글꼴만 쓴다: `system-ui, -apple-system, "Segoe UI", sans-serif`. 웹 폰트는 쓰지 않는다(외부 자원 0개). 숫자는 `font-variant-numeric: tabular-nums`. 네 스타일이 같은 글꼴이라 글꼴은 토큰으로 두지 않는다.

| 스타일 | 크기 | 굵기 | 줄 높이 | 쓰는 곳 |
|---|---|---|---|---|
| `caption` | 11px | 400 | 1.4 | 칩, 배지, 이름표, 패널 머리, 안내 |
| `label` | 12px | 500 | 1.4 | 버튼, 레이어 줄, 속성 줄 |
| `body` | 13px | 400 | 1.5 | 본문 |
| `title` | 15px | 600 | 1.3 | 화면 제목 |

CSS 변수: `--ss-text-<키>`(크기), `--ss-weight-<키>`, `--ss-leading-<키>`.

## Layout

- 뷰어 UI 간격은 `xs` 4, `sm` 8, `md` 12, `lg` 16, `xl` 24px 다섯 단만 쓴다(`--ss-space-<키>`). 와이어프레임 안에서는 이 단계에 더해 `wire-tap` 44px(버튼·입력 최소 높이)과 `wire-row` 56px(목록 행 최소 높이)을 쓴다. 레이어 깊이는 들여쓰기 대신 깊이마다 폭 `md`의 안내선(`line` 1px 세로선)으로 보인다. 깊이 제한이 없다.
- 기기 크기: `device-phone` 360, `device-small` 320, `device-tablet` 768px 폭, `device-height` 640px 최소 높이(`--ss-device-<키>`). 형식에 기기 크기 그룹이 없어 `spacing` 아래에 둔다.
- 화면은 상단 막대, 왼쪽 패널(260px), 캔버스, 오른쪽 패널(320px)이다. 왼쪽 패널은 세로로 섹션(레이어, 상태 전이, 검사)을 쌓고, 섹션마다 제목은 제자리에 두고 본문만 스크롤한다. 레이어 섹션이 남는 높이를 채운다. 다른 섹션은 제 내용 높이까지만 커지고, 자리가 모자라면 남는 높이를 똑같이 나누되 짧은 섹션이 남긴 몫은 긴 섹션이 받는다(상한 값을 따로 두지 않는다). 레이어 밖 섹션의 내용 폭은 스크롤 막대가 있어도 같다(막대는 오른쪽 여백 위에 놓인다. 막대 때문에 글 줄이 늘어 막대가 남는 일이 없게). 펼친 섹션의 최소 높이는 레이어 `xl` 여섯 줄, 나머지 `xl` 세 줄이고, 그 합이 창보다 크면 왼쪽 패널 전체가 스크롤한다. 현재 상태가 상태 전이 본문에서 가려져 있으면 상태를 적용할 때와 가려졌던 섹션이 보일 때(상태 전이 섹션 펼치기, 패널 열기, 창이 1100px 이상으로 넓어질 때) 보일 만큼만 그 본문을 옮긴다. 그 밖의 창 크기 변경에는 옮기지 않는다. 화면 밖 상태(`next`) 노드는 점선 `text-dim` 테두리에 바탕이 없다. 창 폭이 1100px 미만이면 좌우 패널을 접고, 상단 막대의 "패널" 버튼이 두 패널을 캔버스 위에 겹쳐 연다. 두 패널 폭의 합(582px)보다 좁으면 겹치지 않게 왼쪽 패널을 위, 오른쪽 패널을 아래에 3:2 높이로 쌓는다. 패널을 여닫아도 캔버스 배율은 바뀌지 않는다. 상태 전이도의 노드 폭은 고정이고 긴 이름은 노드 안에서 줄을 바꾼다(노드를 넓히면 전이도 전체가 줄어 글자가 작아진다). 전이도 폭의 상한은 `xl` 열두 개다.
- 캔버스는 비율을 바꾸지 않는다. 확대·축소, 스크롤, 드래그로 본다. 프레임 줄 둘레에 캔버스 보이는 폭·높이의 절반씩 끌 여유가 있다(검사·비교 공통). 맞춤은 내용을 가로 가운데, 세로 맨 위에 둔다.
- 캔버스는 행이 버전, 열이 상태다. 검사 모드는 지금 버전 행 하나, 비교 모드는 위 as-is·아래 to-be 두 행이고 두 행의 열 순서는 같다. 한쪽 버전에 없는 상태의 칸은 점선 빈칸이다.
- 캔버스 아래에 바닥 줄이 한 줄 있다. 왼쪽에 안내 문장, 오른쪽에 확대 막대. 캔버스 위에 뜨지 않아 칸을 가리지 않는다.
- 바닥 줄 아래에 흐름 바가 있다(`center-bottom` 자리, 캔버스 밖). 세 칸(진입 | 이 화면 | 다음 화면)이고 높이는 `xl` 다섯 줄까지, 넘치면 흐름 바만 스크롤한다. 진입·다음 칸은 `20em + sm`(조건 `8em`과 노드 덩이 `12em`), 이 화면 칸은 `10em`보다 좁아지지 않는다. 흐름 바 자리(`center-bottom`, 크기 컨테이너)가 세 칸 최소 폭(714px)에 세로 스크롤 막대 몫을 더한 `57em`보다 좁으면 진입 · 이 화면 · 다음을 한 열로 쌓고 모두 왼쪽에 맞춘다. 쌓으면 최대 높이는 `xl` 열 줄이다. 가로 스크롤은 없다(노드가 아이콘만 남거나 다음 칸이 가려지지 않게).
- 캔버스 최소 높이(`xl` × 8)와 흐름 바가 가운데 열에 다 들어가지 않으면(낮은 창, 또는 쌓은 흐름 바가 약 604px까지 넘치는 1100px 창) 가운데 열(`.ss-center`) 전체가 세로로 스크롤해 흐름 바 끝 줄까지 닿는다. 창 높이 조건은 두지 않는다(`overflow-x: hidden; overflow-y: auto`). 넘치지 않으면 스크롤 막대가 없고 배치는 그대로다.
- 화면 목록(`index.html`)은 캔버스가 아니라 문서 흐름이다. 바깥 여백 `xl`, 앱마다 제목과 표(열 머리 ID · 화면 · 버전), 앱 사이 `xl`. 표는 창 폭을 채우고 열 폭은 고정 배치다: 기본 ID `6em`, 화면 `40%`, 버전 나머지. 열 경계를 끌거나(←/→ 16px) 두 번 눌러 처음 폭으로 돌린다. 최소 폭은 ID `4em`, 화면 `6em`, 버전 `8em`. 한 표에서 바꾸면 모든 앱 표가 같이 바뀌고, 폭은 저장하지 않는다.

## Shapes

- 뷰어 UI 모서리는 `sm` 4px(버튼, 선택 상자, 세그먼트), `md` 6px(확대 막대), `full` 999px(칩, 배지) 세 단만 쓴다(`--ss-radius-<키>`). 기기 프레임만 `wire-frame` 16px이다(기기 모양을 보이려는 것이라 장식이 아니다).
- 선은 1px. 현재 상태 칸 테두리와 요소 선택 윤곽만 2px.
- 그림자는 쓰지 않는다. 확대 막대처럼 바닥 줄(`.ss-canvasbar`) 안의 묶음도 `line` 테두리로 구분한다.

## Components

뷰어 UI는 아래 닫힌 목록 안에서만 만든다. 앞머리 `components`의 키는 클래스 `.ss-<키>`에 대응한다. 변형과 상태는 여기 본문에 적는다.

앞머리 `components` 값은 각 `.ss-<키>` 기본 규칙의 선언과 같다. `padding`은 CSS 줄임 표기 순서 그대로 참조를 늘어놓는다. 기본 규칙에 선언이 없는 속성은 앞머리에 적지 않고 아래 표에 말로 적는다. `test_viewer_design.py`가 맞춰 본다.

상태 어휘는 다섯 개다. 기본, 올림(hover), 선택(`is-selected`·`is-active`·`is-current`, 그리고 선택한 요소의 조상 레이어 줄 `is-ancestor`), 꺼짐(`disabled`), 흐림(`is-dim`). 이 밖의 상태 모양을 만들지 않는다.

| 키 | 클래스 | 구성과 변형 |
|---|---|---|
| `top` | `.ss-top` | 상단 막대. 글자는 `body`, `text`(상속). 제목, 앱, 모드 세그먼트, 버전, 토글, 기기 선택, 패널 버튼 |
| `mode` | `.ss-mode` | 세그먼트. 바탕 없음, 선택은 `raise` 바탕과 `text`. 오른쪽 패널 탭(`.ss-right .ss-tab`)도 같은 모양 |
| `tool` | `.ss-tool` | 아이콘·글자 버튼. 바탕 없음(확대 막대 버튼, 패널 버튼). 접기 버튼 `.ss-fold`는 테두리 없는 변형 |
| `toggle` | `.ss-toggle` | 체크 상자와 글자. 체크 색은 `primary` |
| `select` | `.ss-select` | 선택 상자. 화살표는 브라우저 것을 쓴다 |
| `chip` | `.ss-chip` | 노출 표시는 `vis`가 맡는다. 버전 변형: 현행(`is-current`, `primary` 테두리·`primary-bg` 바탕, "현행" 글자 `primary`), 그리지 못함(`is-dim`, 점선, 바탕 없음, `text-dim`, 링크 없음). 상태 변형은 캔버스 위 칩 줄의 `.ss-center .ss-tab`이고 현재 상태는 `primary-bg`와 `primary` |
| `badge` | `.ss-badge`, `.ss-dk` | 경고 개수 배지(`warn`). 비교 표시 배지 `.ss-dk`는 `add` `mod` `mov` `del` `warn` 바탕에 `bg` 글자 |
| `tag` | `.ss-tag` | 이력 행 머리의 종류·올림 표시(`caption`, `text-dim`). `raise` 바탕에 테두리가 없다(누를 수 있는 ID 칩 `.ss-chip`과 구분) |
| `panel` | `.ss-panel` | 패널 머리(`h2`)와 본문(`.ss-panel-body`, 아래 여백 `md`). 글자는 머리 `h2`가 정한다: `caption`, `text-dim`. 왼쪽 열 섹션 머리는 `prop-section` 제목과 같은 모양(`caption` 크기, `title` 굵기, `text-dim`, 최소 높이 `xl`)이고, 섹션 사이 위 `line` 1px 구분선(첫 섹션은 없음). 머리 전체가 접기 단추 `.ss-panel-toggle`(바탕·테두리 없음, 앞에 ▾/▸(접근 가능한 이름에는 넣지 않는다), 올림은 `text` 글자, 최소 높이 `xl`)이고 `aria-expanded`와 본문 `hidden`을 바꾼다. 접힘은 저장하지 않는다. 본문은 `role="group"`이고 이름은 제목 단추에서 온다(스크롤되는 본문은 Tab으로 포커스를 받는다). 레이어 섹션만 남는 높이를 채우고, 접힌 섹션은 제목 높이로 줄어든다. 왼쪽 열 본문은 섹션 안에서 스크롤한다 |
| `layer` | `.ss-layer` | 레이어 줄. 최소 높이 `xl`. 구성: 깊이 안내선 `.ss-layer-guide`(깊이마다 폭 `md`, 오른쪽 `line` 1px) × 깊이, 접기 열 `.ss-layer-fold`(`xl` 정사각형, 자식이 없어도 비워 둔다. 단추 `.ss-fold`는 칸을 채운다), 종류 아이콘 `.ss-layer-icon`(`lg`, `text-dim`), 이름 칸 `.ss-layer-label`(이름 `.ss-layer-name`, 이름이 ID와 다르면 ID `small` `caption` `text-dim`. 남는 폭을 채우고 넘치면 말줄임), 겹침 꼬리표 `layer-tag`(겹쳐 뜨는 요소 줄만), 숨김 표시 `layer-vis`, 경고 배지·비교 배지(줄 오른쪽 끝). 아이콘은 `scripts/screen_spec/render/layer_icons.py`의 표 한 곳에서 오고(종류를 더하면 표에 한 줄, 모르는 종류는 기본 아이콘), 페이지마다 숨긴 SVG 묶음 `.ss-icons` 하나를 `use`로 쓴다. 상태: 올림 `raise`, 선택 `primary-bg`와 아이콘 `primary`, 선택의 조상 `is-ancestor`는 `primary-faint`(올림이 조상 바탕을 덮고, 선택 바탕은 올림이 덮지 않는다), 흐림 `is-dim`(지금 상태에서 숨김)은 이름·아이콘 `text-dim`과 숨김 표시. 삭제된 요소 줄(비교 모드 `is-removed`)은 같은 구조에 글자 `text-dim`, 이름 취소선. 흐림과 삭제에 `opacity`를 쓰지 않는다(글자 대비가 AA 아래로 떨어진다) |
| `layer-tag` | `.ss-layer-tag` | 겹쳐 뜨는 요소 레이어 줄의 종류 꼬리표(다이얼로그·바텀시트·토스트·스낵바). 이름 칸 `.ss-layer-label` 바로 뒤에 놓고 폭을 줄이지 않는다(`flex: none`). 이름이 먼저 줄어들고 말줄임이 남는다. 테두리 `line` 1px, 둥근 모서리 `sm`, 글자 `caption`·`text-dim`, 왼쪽 간격 `xs`. 올리거나 고른 줄에서는 바탕이 `line`과 밝기가 같아 테두리를 `text-dim`으로 바꾼다. 삭제된 요소 줄에도 직전 버전 값으로 붙는다 |
| `layer-vis` | `.ss-layer-vis` | 레이어 줄 숨김 표시(눈 감김 아이콘, `lg`, `text-dim`). 평소 감추고 흐림(`is-dim`) 줄에서만 보인다. 노출 표시에 `.ss-chip` 변형을 쓰지 않는다 |
| `prop-row` | `.ss-prop-row` | 속성 줄. 2열 격자, 키 열 `6em`. 키 `text-dim`, 값 `text`. 긴 키와 값은 각자 칸 안에서 줄을 바꾼다 |
| `prop-section` | `.ss-prop-section` | 속성 패널 섹션. 위 `line` 1px 구분선(첫 섹션은 없음). 제목 `h3`은 `caption` 크기, `title` 굵기, `text-dim`, 최소 높이 `xl`. 값이 없는 섹션은 그리지 않는다. 섹션 종류와 순서는 `viewer.js`의 섹션 표(`ELEMENT_SECTIONS`, `SCREEN_SECTIONS`)가 정한다 |
| `vis` | `.ss-vis` | 속성 패널 노출 상태 섹션의 상태 칩. 그 요소 버전에 있는 상태마다 하나(칩 줄 `.ss-vis-list`). 테두리가 노출이다: 보임(`is-shown`, `ok` 테두리·글자), 숨김(`is-hidden`, `text-dim` 글자), 미지정(`is-unspecified`, 점선, `text-dim`). 지금 상태(`is-current`)는 `primary-bg` 바탕과 `primary` "지금" 꼬리표. 올림 `raise`. 누르면 그 상태로 간다. 최소 높이 `xl`. 속성 패널 안 칩(`.ss-chip`)도 최소 높이 `xl` |
| `frame-label` | `.ss-frame-label` | 캔버스 칸 위 이름표. 상태 ID와 종류 라벨. 현재 상태는 `primary`. 비교 모드에서는 앞에 행 이름(`as-is · `, `to-be · `)이 붙는다 |
| `row-head` | `.ss-row-head` | 캔버스 행 머리. 비교 모드에서 행마다 "as-is · 버전", "to-be · 버전". 칸 줄 위에 떠서 행 폭을 늘리지 않는다. 검사 모드에서는 감춘다 |
| `canvasbar` | `.ss-canvasbar` | 캔버스 아래 바닥 줄. 왼쪽 안내 문장(한 줄, 넘치면 말줄임), 오른쪽 확대 막대 |
| `zoom` | `.ss-zoom` | 확대 막대. 캔버스 바닥 줄 오른쪽에 둔다. 배율 `output`은 `label`, `text-dim` |
| `flow-bar` | `.ss-flow-bar` | 캔버스 아래 흐름 바(`nav`, "화면 흐름"). 3열 격자: 진입 칸(`.ss-flow-col.is-in`, 오른쪽 정렬) · 이 화면 칸(`.ss-flow-col.is-me`, 머리 "이 화면" 아래 노드) · 다음 화면 칸(`.ss-flow-col.is-out`). 열 최소 폭: 진입·다음 `calc(20em + sm)`, 이 화면 `10em`. 좁은 캔버스(`@container (max-width: 57em)`)에서는 한 열로 쌓는다: 진입 칸은 `minmax(8em, max-content)` 조건 열로 왼쪽 맞춤, 이 화면 노드도 왼쪽(칸의 `sticky`도 푼다), 화살표 `.ss-flow-arrow`는 90° 돌려 아래를 향한다(위에서 아래로 이어진다), 최대 높이 `xl` × 10. 칸 머리 `.ss-flow-head`(`caption`, `title` 굵기, `text-dim`), 빈 칸 `.ss-flow-none` "없음". 줄 `.ss-flow-row`: 진입은 `조건 · [노드 · →]`, 다음은 `[→ · 노드 · 전환 방식] · 조건`. 칸 머리에 개수(`.ss-flow-count`, `text-dim`)를 두고, 조건은 한 열로 맞추고 포커스·호버로 펼친다. 줄은 격자에 녹아(`display: contents`) 조건과 노드가 각각 한 열에 줄 맞춰 선다. 조건이 없는 줄도 뒤 칸을 밀지 않도록 조건·덩이는 격자 열을 명시한다(진입 조건 1열·덩이 2열, 다음 덩이 1열·조건 2열). 대괄호 묶음 `.ss-flow-hop`은 줄바꿈하지 않는다(화살표가 노드와 떨어지지 않는다). 전환 방식 `.ss-flow-tr`은 한국어 표시 이름(`flow.py`의 `TRANSITION_LABELS`, 표에 없으면 모델 값 그대로)을 `caption` `text` 글자로 보이고 모델 값은 `data-transition`에 남기며 테두리가 없다(누를 수 있는 칩과 구분). 조건 `.ss-flow-when`은 `caption` `text-dim`, 두 줄까지 보이고 넘치면 말줄임(전체는 `title`, 포커스·호버하면 펼침, 포커스 윤곽 `primary` 2px). 잘린 조건만 탭으로 닿는다: `viewer.js`가 불러온 뒤와 창 크기가 바뀔 때 재서 잘린 조건에만 `tabindex="0"`을 붙이고 안 잘리면 뗀다(포커스·호버 중인 조건은 펼쳐져 있어 그대로 두고, 포커스를 잃거나 마우스가 떠나면 다시 잰다). 위 `line` 1px, 최대 높이 `xl` × 5 스크롤. 진입·다음이 모두 없으면 그리지 않는다 |
| `flow-node` | `.ss-flow-node` | 흐름 노드. 최소 높이 `xl`, `line` 테두리, 모서리 `md`, 앞에 아이콘 `.ss-flow-icon`(`lg`, `text-dim`, `layer_icons` 묶음), ID는 `b`. 종류는 `scripts/screen_spec/render/flow.py`의 `FLOW_KINDS` 표 한 곳에서 온다: 화면(`a`, 그 화면 뷰어로 링크, 올림은 `raise` 바탕, 포커스 `primary` 2px 윤곽), 기획 없음(`is-missing`, 점선, 바탕 없음, `text-dim`, "기획 없음" 꼬리표), 앱 밖(`is-external`, 바탕 없음, `text-dim`). 이 화면(`is-current`, `aria-current="page"`)은 `primary` 테두리와 `primary-bg` 바탕, 링크 아님, 바가 스크롤해도 보이게 `sticky`(이 화면 칸 `.ss-flow-col.is-me`에 건다. 노드만 걸면 칸이 노드 높이뿐이라 듣지 않는다). 노드는 줄어들면 이름 끝을 말줄임한다 |
| `index-row` | `.ss-index-row` | 화면 목록 표의 화면 줄. 칸 여백 `sm`, 아래 `line` 1px, 줄 올림 없음(누를 수 있는 것은 칩과 메뉴뿐). ID 칸 `.ss-index-id`(`label`, `text-dim`), 화면 이름은 칸 안에서 줄바꿈, 버전 칸 `.ss-index-versions`(현행 칩, 현행 없으면 `.ss-index-none` "현행 없음", 버전이 둘 이상이면 메뉴). 칩과 메뉴 단추 글자는 줄바꿈하지 않는다(좁은 버전 칸에서 글자마다 끊기지 않게). 같은 컴포넌트에 속하는 것: 제목 `.ss-index-title`(`title`), 앱 제목 `.ss-app-group h2`(`label`), 표 감싸개 `.ss-index-table`(overflow를 두지 않는다. 메뉴 목록이 잘리지 않게. 표는 `24em`보다 좁아지지 않고(기본 열 폭 ID `6em`, 화면 `40%`에서 버전 열이 최소 `8em`을 받는 폭: (6 + 8) / 0.6 ≈ 23.3em을 올림), 좁은 창에서는 페이지가 가로로 스크롤한다), 열 머리 `th`(`caption`, `text-dim`), 빈 목록 `.ss-index-empty`, 열 경계 손잡이 `.ss-index-grip`(평소 투명, 올림 `text-dim` 1px, 끄는 중·포커스 `primary` 2px) |
| `menu` | `.ss-menu` | 버전 메뉴(`details`). 요약 단추 "전체 N"(`line` 테두리, `bg` 바탕, 모서리 `sm`, 끝에 `▾`), 올림 `raise`, 열림은 `primary` 테두리. 링크 목록 `.ss-menu-list`는 요약 아래 떠서 열린다(`panel` 바탕, `line` 테두리, 모서리 `md`, 최대 높이 `15em` 스크롤). 최신이 맨 위, 항목 `label`, 꼬리표 `caption` `text-dim`. 현행(`is-current`)은 꼬리표 `primary`, 그리지 못함(`is-dim`)은 링크 없는 `text-dim`, 현행인데 그리지 못한 항목은 둘 다 붙고 꼬리표가 "현행 · 그리지 못함". 한 번에 하나만 열리고 바깥 클릭·Esc로 닫힌다 |

### 와이어프레임

캔버스 칸 안 흰 기기 프레임(`.ss-frame`)과 그 안의 요소(`.ss-el.ss-<종류>`)다. 저충실도를 유지한다: 회색 단계와 강조색 하나, 시스템 글꼴, 실제 문구, 움직이지 않는 그림. 와이어프레임 클래스는 뷰어 UI 컴포넌트가 아니라서 앞머리 `components`에 넣지 않는다. 요소 종류를 더할 때는 `elements.py`의 `@drawer` 함수 하나와 그 종류의 CSS 규칙을 더한다.

- 프레임: 모서리 `wire-frame`, 위에 상태 표시줄 띠(높이 `xl`), 아래 홈 인디케이터. 와이어 영역(`.ss-wire`, `.ss-wire-before`) 안쪽 여백은 위 `xl + lg`(상태 표시줄 아래 핀 자리), 좌우 `lg`, 요소 간격 `xl`. 글자는 `wire-body`, 작은 글자(라벨, 종류, 캡션)는 em이라 폰트 200% 보기에서 같이 커진다. 이 버전에 없는 상태의 빈칸은 바탕 없는 점선 칸이고 상태 표시줄과 홈 인디케이터를 그리지 않는다.
- 배치: `align`은 가로 정렬로 읽는다. 세로 배치(방향 없음 포함)에서 글자·링크·아이콘·로딩은 `align` 쪽에 모이고, 입력·버튼·이미지·목록·컨테이너·커스텀(`custom`)은 폭을 채운다. 가로 배치에서 글자·입력·이미지·목록·컨테이너·커스텀(`custom`)은 남는 폭을 고르게 나누고 버튼·링크·아이콘·로딩은 내용 폭이다. 가로 줄이 넘치면 스크롤하지 않고 다음 줄로 감는다(스크롤이면 그 줄 안 핀과 윤곽이 잘린다). `align`은 자식 묶음의 가로 위치다. 겹침(`stack`)은 자식을 한 칸에 겹친다.
- 긴 문구: 끊을 수 없는 문구는 요소 안에서 줄을 바꾼다. 가로 배치의 내용 폭 요소는 컨테이너 폭까지만 넓어진다. 넘치면 프레임이 잘라 읽을 수 없다.
- "숨은 요소 보기"의 숨은 요소는 흐리게(`opacity`) 그린다. 고른 숨은 요소와 그 조상은 흐리지 않는다. `opacity`는 선택 윤곽까지 흐리기 때문이다.
- 컨테이너: 바탕 없이 1px 점선 `wire-border` 윤곽, 안쪽 여백 `lg`. 겹쳐도 바탕이 쌓이지 않는다. 스크롤 컨테이너는 오른쪽 3px 실선.
- ID 핀은 요소 위 바깥 4px부터 놓는다. 요소 위 0~4px은 비교·미지정 윤곽 자리라 핀이 윤곽을 덮지 않는다. 핀은 요소 위 4~16px, 윗 요소의 윤곽 띠는 윗 요소 아래 0~4px이라 요소 간격이 20px 이상이어야 겹치지 않는다. 그래서 요소 간격은 `xl`(24px)이고, 안쪽 여백은 `lg`라 첫 자식의 핀(4~16px)이 여백 안에 든다. 아이콘·로딩은 내용 폭이라 핀을 가운데에 놓는다. 선택하거나 마우스를 올려 핀을 펼치면 다른 핀처럼 왼쪽 맞춤으로 돌아간다(가운데에서 양쪽으로 자라면 프레임 왼쪽 끝에서 잘린다). 노출 미지정은 점선 `wire-line` 윤곽(컨테이너는 윤곽을 더하지 않고 자기 점선 테두리를 `wire-line`으로 진하게)과 핀 자리의 회색 "노출 미지정" 글자표다. 핀을 켜면 "<ID> · 노출 미지정" 하나로 합친다. 핀과 글자표는 요소 폭을 넘지 않고 줄임표로 잘린다. 가로 줄에서 이웃 핀과 겹치지 않게 하려는 것이고, 선택하거나 마우스를 올리면 전체를 위에 보인다. 미지정 점선은 선택·마우스·비교 윤곽에 진다. 문구 없음은 흰 칩에 `wire-error` 글자와 점선 테두리다.

#### 겹쳐 뜨는 요소

모델 최상위 요소에 `overlay`가 있으면 와이어 영역(`has-overlay`)을 본문 묶음 `.ss-wire-body`와 요소마다 층 `.ss-over.is-<종류>`로 나눠 같은 격자 칸에 겹친다. 모델에서 뒤에 있는 층이 위다. 본문 묶음의 여백과 간격은 와이어 영역과 같아, 겹쳐 뜨는 요소가 있어도 본문 배치는 바뀌지 않는다. 겹쳐 뜨는 요소가 없는 모델은 이 클래스를 쓰지 않는다.

자리의 기준은 프레임 위쪽부터 `device-height`까지다. 본문이 길면 시트 아래로 이어지고, 요소가 기준보다 크면 층과 프레임이 늘어난다. 층 위쪽 여백은 모두 `xl + lg`라 큰 요소의 핀도 프레임 안에 남는다.

| 종류 | 자리와 폭 |
|---|---|
| `dialog` | 기준 높이의 가운데(아래 여백도 `xl + lg`). 좌우 여백 `xl`, 최대 폭 `device-small` |
| `bottom-sheet` | 기준 높이의 아래에 붙음, 프레임 폭 전체. 위 모서리만 `wire-frame`, 위쪽 가운데 손잡이 막대(36x4px, `wire-border`) |
| `toast` | 기준 높이의 아래에서 `xl` 위 가운데. 내용 폭, 좌우 여백 `lg` |
| `snackbar` | 기준 높이의 아래에서 `xl` 위. 좌우 여백 `lg`를 뺀 폭 전체 |

- 면은 `wire-bg` 바탕에 `wire-line` 1px 실선 테두리다. 노출 미지정이면 점선이다. 안쪽 배치는 컨테이너와 같고, 끊을 수 없는 긴 문구는 면 안에서 줄을 바꾼다(본문과 같은 규칙).
- 어두운 면 `.ss-scrim`은 뒤를 막는(`blocks_behind: true`) 요소가 숨지 않았을 때 프레임 전체를 덮는다. 그런 요소가 둘이면 맨 위 것 바로 아래에 한 장만 둔다. 어두운 면 아래에서 `wire-text`는 라이트·다크 보기 모두 AA다. `wire-text-dim`, `wire-accent`, `wire-error`는 AA 아래로 떨어지는 예외다. 조작할 수 없는 뒤 화면이라 그대로 둔다. 다크 보기는 바탕이 이미 검어 내용만 흐려지고 면은 테두리로 구분된다.
- 홈 인디케이터는 어두운 면과 바텀시트 위에 그대로 보이고 어두워지지 않는다.
- 층과 어두운 면은 클릭을 받지 않고 겹쳐 뜨는 요소만 받는다. 본문 요소는 어두워져도 고를 수 있다. 아래 층의 핀은 위 층 위로 올라오지 않는다.
- 바텀시트의 선택·마우스·비교 윤곽은 두께만큼 안쪽에 그린다. 프레임이 넘친 부분을 자르기 때문이다.
- 비교에서 삭제된 겹침 요소는 반투명하게 하지 않는다. 뒤 본문이 비치면 읽을 수 없다.
- "숨은 요소 보기"에서 숨은 겹침 요소는 제자리에 외곽선만 그리고 클릭을 받지 않는다. 레이어 패널에서 안쪽 요소를 고르면 그 요소만 보인다. 고른 동안에는 외곽선도 흐리지 않다.

#### 요소 종류

| 종류 | 모양 |
|---|---|
| text | 실제 문구. 줄바꿈 그대로 |
| button | 높이 `wire-tap`, `wire-text` 면에 `wire-bg` 글자. 모든 버튼이 한 모양이다(모델에 강조 정보가 없다). 비활성은 흰 면, 점선 `wire-line` 테두리, `wire-text-dim` 글자 |
| link | `wire-accent` 글자와 밑줄. 비활성은 `wire-text-dim` |
| input | 머리 줄(라벨, 오른쪽에 입력 종류), 아래 칸: 높이 `wire-tap`, 흰 바탕, `wire-line` 테두리, placeholder `wire-text-dim`. placeholder가 없으면 빈 칸. multiline은 두 배 높이 |
| image | 16:9 `wire-block` 면 가운데 그림 아이콘, 아래 에셋 이름 캡션 |
| icon | 원 안 X 표시(글자 크기를 따라 커진다)와 아래 이름 |
| loading | spinner(원호), skeleton(막대 세 줄), progress(막대) 그림과 아래 종류 글자 |
| list | 행 높이 `wire-row`, `wire-border` 구분선. 첫 행은 실제 항목, 2·3행은 반복 표시라 흐리다 |
| custom | 점선 칸 안 sandbox iframe |

## Do's and Don'ts

- Do: 새 UI가 필요하면 이 파일에 컴포넌트를 먼저 더하고, 같은 PR에서 `viewer.css`에 `.ss-<키>`를 더한다.
- Do: 토큰 값을 바꾸면 이 파일과 `viewer.css`의 `:root`를 같이 바꾼다.
- Don't: 기존 컴포넌트나 토큰의 뜻을 바꾸지 않는다. 기존 저장소의 뷰어 모양이 예고 없이 달라진다.
- Don't: `viewer.css`에서 `:root` 밖에 색, 글자 크기, 모서리, 여백 원값을 쓰지 않는다(와이어프레임 안 규칙의 크기 값은 예외).
- Don't: 와이어프레임을 실제 앱처럼 꾸미지 않는다. 구조와 실제 문구가 먼저 읽혀야 한다.
- Don't: 그림자, 그러데이션을 쓰지 않는다(와이어프레임 안도 같다). 뷰어 UI에 강조색 두 번째 색을 쓰지 않는다. 와이어프레임 안 강조색은 `wire-accent` 하나뿐이다.
