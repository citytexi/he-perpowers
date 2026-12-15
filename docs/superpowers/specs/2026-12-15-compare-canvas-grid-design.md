# 비교 모드 캔버스: 버전은 행, 상태는 열 (#72)

상위 설계: `docs/superpowers/specs/2026-12-14-screen-viewer-ui-design.md` "비교 모드 (#72)" 절. 이 문서는 그 절에서 정하지 않은 구조와 동작을 정한다.

## 왜

비교 화면(검사 페이지의 비교 탭, `.diff.html`)은 지금 as-is 상자 하나(`.ss-before`)와 to-be 칸 하나만 보인다. 뷰어 캔버스는 #69에서 상태를 나란히 놓게 됐다. 두 화면이 같은 캔버스 규칙(행 = 버전, 열 = 상태)을 쓰면 상태나 버전을 더할 때 열이나 행을 더하기만 하면 된다(확장성).

## 목표

- 비교 모드에서 as-is 행과 to-be 행을 위아래로 두고, 각 행에 상태마다 칸 하나를 같은 열 순서로 놓는다.
- 상태 칩으로 열을 이동한다. 뷰어 검사 모드와 같은 동작이다.
- 변경 표시(`d-add` `d-mod` `d-mov` `d-del` `d-warn`)의 클래스, 색, 배지 글자는 그대로다.

## 범위 밖

- 비교 결과 계산(`model/diff.py`, `compare.py`), `compare` 패널 데이터, 화면 모델 형식, `raw/`.
- #76의 지적. 단, 이 PR이 다시 쓰는 규칙에 걸린 중복 `[hidden]` 규칙은 정리한다. 나머지는 #72 뒤 따로 한다(사용자 결정). 스냅샷과 동작 변화의 원인을 PR 하나에 하나로 두기 위해서다.

## 지킬 것

- 단일 파일, 외부 자원 0개, 같은 입력이면 같은 바이트.
- `RENDERER_VERSION` 0.5.0 → 0.6.0, `tests/screen-spec/renderer-versions.txt`에 더한다. `tests/screen-spec/snapshots/compare/` 갱신.
- 토큰을 더하면 `DESIGN.md`와 `viewer.css` `:root`를 같이 바꾼다. 새 컴포넌트는 `DESIGN.md`에 먼저 더한다.

## 방안

- **A. 행 요소 (선택)**: `.ss-frames` > `.ss-row[data-row][data-version]` > 행 머리 + `.ss-cell`들. 검사 페이지도 to-be 행 하나로 감싼다. 버전이 늘면 행을 더한다. 기기 폭이 고정이고 두 행의 열 목록이 같아 격자 계산 없이 열이 맞는다.
- B. CSS grid 하나: 칸을 모두 `.ss-frames`의 grid 자식으로 두고 열 개수를 인라인 스타일로 넣는다. 행이 늘면 `grid-row` 배정을 바꿔야 한다. 더하기만으로 끝나지 않는다.
- C. `.ss-before`를 두고 안에 칸만 나열한다. 두 행 구조가 달라 규칙이 하나가 되지 않는다.

사용자가 A를 골랐다.

## 설계

### 마크업 (Python, `html_viewer._center`)

```
.ss-frames
  .ss-row[data-row="before"][data-version="v0.0.1"]   비교할 수 있을 때만. 처음엔 hidden
    p.ss-row-head  "as-is · v0.0.1"
    .ss-cell[data-state=…] (.is-missing)
      p.ss-frame-label
      .ss-frame[data-state][data-version]
        section.ss-wire-before[data-state] (.is-missing)
  .ss-row[data-row="after"][data-version="v0.0.2"]
    p.ss-row-head  "to-be · v0.0.2"                     검사 모드에서는 감춘다
    .ss-cell[data-state=…] (.is-missing)
      p.ss-frame-label
      .ss-frame[data-state][data-version]
        section.ss-wire[data-state] (.is-missing)
```

- 열 목록은 한 번만 계산한다: 지금 버전 상태 순서, 그 뒤 직전 버전에만 있는 상태. 두 행이 이 목록을 그대로 쓴다.
- 칸이 그 버전에 없는 상태면 `.ss-cell.is-missing`이고 안에 `MISSING_STATE`("이 버전에 없는 상태") 섹션이 있다.
- 이름표의 종류 라벨: 지금 버전에 있는 상태는 지금 버전의 `kind`, 직전 버전에만 있는 상태는 직전 버전의 `kind`. 두 행에 같은 이름표가 붙는다.
- 섹션 클래스 `.ss-wire`·`.ss-wire-before`는 그대로다. 변경 표시 선택자가 바뀌지 않는다.
- `.ss-before` 상자와 프레임 안 `::before` 머리 띠("as-is · …", "to-be · …")는 없앤다. 행 머리가 대신한다.
- 비교 전용 페이지와 검사 페이지는 계속 같은 `_center`를 쓴다. `compare_center`는 before 행을 만드는 함수가 된다.
- 칩 줄: `.ss-chipbar` 안에 `.ss-tabs`(tablist)와 `.ss-legend`를 나란히 둔다. 범례는 칩 줄 오른쪽 끝이다. 범례를 tablist 안에 넣지 않는다(탭이 아니다).

### 동작 (`viewer.js`)

- 검사 모드: before 행과 행 머리를 감추고, to-be 행의 `.is-missing` 칸을 감춘다. 지금 모양과 같다.
- 비교 모드: 두 행과 모든 칸을 보인다.
- 현재 상태(열): 그 상태의 칸 모두에 `is-current`. 두 모드 모두 현재 칸 테두리와 이름표 강조색을 쓴다(`body:not(.is-compare)` 예외를 없앤다).
- 칩, 전이도 노드, 해시, 칸 안 누르기로 현재 열이 바뀌고 그 열로 가로 스크롤한다(`revealCell`). 비교 모드에서도 `pickCell`이 동작한다. 두 행은 같은 가로 위치라 함께 보인다.
- 해시 규칙 `#compare/<상태>`는 그대로다.
- 변경 표시: 지금처럼 `.ss-wire .ss-el`에 추가·속성·위치, `.ss-wire-before .ss-el`에 삭제를 붙인다. 모든 열에 한꺼번에 보인다.
- 맞춤: 모드마다 처음 한 번, `.ss-frames` 폭(두 행 중 넓은 쪽) 기준. 50% 아래면 현재 열을 왼쪽에 둔다. 지금 규칙 그대로다.
- 드래그 이동을 시작하지 않는 곳: `.ss-frame`과 `.ss-row-head`가 아니라 `.ss-frame`만. 행 머리 위에서는 이동한다(빈 캔버스와 같다). `.ss-before` 선택자는 없앤다.

### 모양 (`viewer.css`, `DESIGN.md`)

- `.ss-frames`: 세로로 행을 쌓는다(`flex-direction: column`, 행 사이 `--ss-space-xl`). `.ss-row`: 지금 `.ss-frames`의 가로 줄 규칙(줄바꿈 없음, 칸 사이 `--ss-space-xl`, `align-items: flex-start`). 행 머리는 행의 첫 줄 전체 폭이다(행을 `flex-wrap: wrap`으로 두고 머리에 `flex-basis: 100%`를 주거나, 행 안에 칸 줄을 하나 더 둔다. 구현에서 고른다).
- 새 컴포넌트 `row-head`(`.ss-row-head`): `text` 색, `label` 글자, 여백 `{spacing.sm}`. `DESIGN.md` 앞머리 `components`와 Components 표에 더한다. 새 토큰은 없다.
- 빈칸 프레임(`.ss-cell.is-missing .ss-frame`): 점선 테두리(`--ss-wire-line`), 안 문구는 지금 모양.
- 중복 `[hidden]` 규칙(`.ss-before[hidden]`, `.ss-wire-before[hidden]`, `.ss-wire.is-missing[hidden]`, `.ss-cell[hidden]`, `.ss-legend[hidden]` 등)은 전역 `[hidden]`이 있으므로 지운다.

### 테스트

- `test_render_compare.py`: before 행 스냅샷(`compare/before-frame.html`을 before 행으로 갱신), 열 순서가 두 행에서 같은지, 한쪽에만 있는 상태가 빈칸인지, 검사 페이지에 before 행이 없는지(첫 버전), 행 머리 글자.
- `test_render_html.py`: 칸이 `.ss-row` 안에 있는지, JS 소스 검사(비교 모드에서 칸을 모두 보임, `pickCell`이 비교 모드에서 돌아감, `.ss-before` 선택자 없음).
- `test_viewer_design.py`: 새 컴포넌트 `row-head`가 `DESIGN.md`와 CSS에 있는지(기존 테스트가 컴포넌트 목록을 맞춰 보면 그대로 걸린다).
- 브라우저 확인: 비교 탭과 `.diff.html`에서 두 행, 열 정렬, 칩 이동, 빈칸, 변경 표시, 50% 맞춤. 디자인 스킬(impeccable, antislop-ui)로 검사.

## 구현자에게 남긴 것

- 행 머리를 행 첫 줄에 두는 CSS 방법(위 두 가지 중).
- 스냅샷 파일 이름은 `compare/before-frame.html`을 유지해도 되고 `compare/before-row.html`로 바꿔도 된다(내 판단: 내용이 행이므로 바꾼다).
