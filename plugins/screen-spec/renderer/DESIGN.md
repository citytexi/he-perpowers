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
rounded:
  sm: 4px
  md: 6px
  full: 999px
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
    padding: "0 {spacing.md} {spacing.md}"
  layer:
    typography: "{typography.label}"
    padding: "{spacing.xs} {spacing.md} {spacing.xs} {spacing.sm}"
  prop-row:
    typography: "{typography.label}"
    padding: "{spacing.xs} 0"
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
---

# screen-spec 뷰어 디자인

이 파일은 `screen-spec render`가 만드는 화면 뷰어의 디자인 기준이다. 렌더러 입력이 아니다. 뷰어 모양은 `renderer/assets/viewer.css`의 바이트로만 정해지고, `tests/screen-spec/test_viewer_design.py`가 두 파일이 맞는지 본다. 이 파일의 설명만 고친 PR은 `RENDERER_VERSION`을 올리지 않는다.

## Overview

기획 검토용 도구 화면이다. 상태마다 나란히 놓인 흰 와이어프레임이 주인공이고, 뷰어는 그 주변에서 물러나 있다. 바탕은 색 기운 없는 중립 회색이고 강조색은 파랑 하나다. 와이어프레임과 비교 모드 색이 바탕 색과 섞이지 않게 하기 위해서다. 장식(그림자, 그러데이션, 큰 모서리)은 쓰지 않는다.

## Colors

- `bg`: 앱 바탕과 캔버스. `panel`: 상단 막대와 좌우 패널. `raise`: 세그먼트 선택, 버튼·줄 올림. `line`: 구분선과 칩 테두리.
- `text`는 본문, `text-dim`은 보조 글자와 키 이름. 둘 다 `bg`·`panel` 위에서 WCAG AA(4.5:1)를 넘는다. `text-dim`은 `raise`와 선택 바탕(`primary-bg`를 `panel`에 섞은 색) 위에서도 AA다.
- `primary`는 선택, 현재 상태, 링크에만 쓴다. `primary-bg`는 선택된 칩·레이어 바탕이다.
- `warn`은 검사 경고, `ok`는 노출 칩과 통과.
- `add` `mod` `mov` `del`은 비교 모드 변경 표시다. 값은 바꾸지 않는다.
- `wire-*`는 와이어프레임 안에서만 쓴다. 와이어프레임은 어두운 바탕 위에서도 흰색이다. `wire-pin`은 ID 핀 바탕이다(흰 글자와 AA 대비).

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

- 간격은 `xs` 4, `sm` 8, `md` 12, `lg` 16, `xl` 24px 다섯 단만 쓴다(`--ss-space-<키>`). 레이어 들여쓰기는 `calc(var(--ss-space-md) * n + var(--ss-space-sm))`.
- 기기 크기: `device-phone` 360, `device-small` 320, `device-tablet` 768px 폭, `device-height` 640px 최소 높이(`--ss-device-<키>`). 형식에 기기 크기 그룹이 없어 `spacing` 아래에 둔다.
- 화면은 상단 막대, 왼쪽 패널(260px), 캔버스, 오른쪽 패널(320px)이다. 창 폭이 1100px 미만이면 좌우 패널을 접고, 상단 막대의 "패널" 버튼이 두 패널을 캔버스 위에 겹쳐 연다. 패널을 여닫아도 캔버스 배율은 바뀌지 않는다.
- 캔버스는 비율을 바꾸지 않는다. 확대·축소, 스크롤, 드래그로 본다. 프레임 줄 둘레에 캔버스 보이는 폭·높이의 절반씩 끌 여유가 있다(검사·비교 공통). 맞춤은 내용을 가로 가운데, 세로 맨 위에 둔다.
- 캔버스는 행이 버전, 열이 상태다. 검사 모드는 지금 버전 행 하나, 비교 모드는 위 as-is·아래 to-be 두 행이고 두 행의 열 순서는 같다. 한쪽 버전에 없는 상태의 칸은 점선 빈칸이다.
- 캔버스 아래에 바닥 줄이 한 줄 있다. 왼쪽에 안내 문장, 오른쪽에 확대 막대. 캔버스 위에 뜨지 않아 칸을 가리지 않는다.

## Shapes

- 모서리는 `sm` 4px(버튼, 선택 상자, 세그먼트), `md` 6px(확대 막대), `full` 999px(칩, 배지) 세 단만 쓴다(`--ss-radius-<키>`).
- 선은 1px. 현재 상태 칸 테두리와 요소 선택 윤곽만 2px.
- 그림자는 쓰지 않는다. 확대 막대처럼 바닥 줄(`.ss-canvasbar`) 안의 묶음도 `line` 테두리로 구분한다.

## Components

뷰어 UI는 아래 닫힌 목록 안에서만 만든다. 앞머리 `components`의 키는 클래스 `.ss-<키>`에 대응한다. 변형과 상태는 여기 본문에 적는다.

앞머리 `components` 값은 각 `.ss-<키>` 기본 규칙의 선언과 같다. `padding`은 CSS 줄임 표기 순서 그대로 참조를 늘어놓는다. 기본 규칙에 선언이 없는 속성은 앞머리에 적지 않고 아래 표에 말로 적는다. `test_viewer_design.py`가 맞춰 본다.

상태 어휘는 다섯 개다. 기본, 올림(hover), 선택(`is-selected`·`is-active`·`is-current`), 꺼짐(`disabled`), 흐림(`is-dim`). 이 밖의 상태 모양을 만들지 않는다.

| 키 | 클래스 | 구성과 변형 |
|---|---|---|
| `top` | `.ss-top` | 상단 막대. 글자는 `body`, `text`(상속). 제목, 앱, 모드 세그먼트, 버전, 토글, 기기 선택, 패널 버튼 |
| `mode` | `.ss-mode` | 세그먼트. 바탕 없음, 선택은 `raise` 바탕과 `text`. 오른쪽 패널 탭(`.ss-right .ss-tab`)도 같은 모양 |
| `tool` | `.ss-tool` | 아이콘·글자 버튼. 바탕 없음(확대 막대 버튼, 패널 버튼). 접기 버튼 `.ss-fold`는 테두리 없는 변형 |
| `toggle` | `.ss-toggle` | 체크 상자와 글자. 체크 색은 `primary` |
| `select` | `.ss-select` | 선택 상자. 화살표는 브라우저 것을 쓴다 |
| `chip` | `.ss-chip` | 노출(`is-shown`, `ok`), 숨김(`is-hidden`, 흐림), 미지정(`is-unspecified`, 점선), 버전 변형. 상태 변형은 캔버스 위 칩 줄의 `.ss-center .ss-tab`이고 현재 상태는 `primary-bg`와 `primary` |
| `badge` | `.ss-badge`, `.ss-dk` | 경고 개수 배지(`warn`). 비교 표시 배지 `.ss-dk`는 `add` `mod` `mov` `del` `warn` 바탕에 `bg` 글자 |
| `panel` | `.ss-panel` | 패널 머리(`h2`)와 본문. 글자는 머리 `h2`가 정한다: `caption`, `text-dim` |
| `layer` | `.ss-layer` | 레이어 줄. 올림 `raise`, 선택 `primary-bg`, 흐림 `is-dim` |
| `prop-row` | `.ss-prop-row` | 속성 줄. 키 `text-dim`, 값 `text` |
| `frame-label` | `.ss-frame-label` | 캔버스 칸 위 이름표. 상태 ID와 종류 라벨. 현재 상태는 `primary`. 비교 모드에서는 앞에 행 이름(`as-is · `, `to-be · `)이 붙는다 |
| `row-head` | `.ss-row-head` | 캔버스 행 머리. 비교 모드에서 행마다 "as-is · 버전", "to-be · 버전". 칸 줄 위에 떠서 행 폭을 늘리지 않는다. 검사 모드에서는 감춘다 |
| `canvasbar` | `.ss-canvasbar` | 캔버스 아래 바닥 줄. 왼쪽 안내 문장(한 줄, 넘치면 말줄임), 오른쪽 확대 막대 |
| `zoom` | `.ss-zoom` | 확대 막대. 캔버스 바닥 줄 오른쪽에 둔다. 배율 `output`은 `label`, `text-dim` |

목록 페이지의 목록 줄은 #71에서 더한다.

## Do's and Don'ts

- Do: 새 UI가 필요하면 이 파일에 컴포넌트를 먼저 더하고, 같은 PR에서 `viewer.css`에 `.ss-<키>`를 더한다.
- Do: 토큰 값을 바꾸면 이 파일과 `viewer.css`의 `:root`를 같이 바꾼다.
- Don't: 기존 컴포넌트나 토큰의 뜻을 바꾸지 않는다. 기존 저장소의 뷰어 모양이 예고 없이 달라진다.
- Don't: `viewer.css`에서 `:root` 밖에 색, 글자 크기, 모서리, 여백 원값을 쓰지 않는다(와이어프레임 안 규칙의 크기 값은 예외).
- Don't: 와이어프레임을 실제 앱처럼 꾸미지 않는다. 와이어프레임 안 규칙의 크기 값은 그대로 둔다.
- Don't: 그림자, 그러데이션, 강조색 두 번째 색을 쓰지 않는다.
