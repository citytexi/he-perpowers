# 화면 뷰어 왼쪽 섹션 자체 스크롤 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 상태 전이·검사 섹션이 자기 안에서 스크롤하고, 현재 상태가 가려지면 보이게 옮긴다.

**Architecture:** 왼쪽 패널을 grid로 바꿔 남는 높이를 섹션이 나눈다. `viewer.js`의 `revealState()`가 상태 전이 본문만 스크롤한다.

**Tech Stack:** CSS grid, ES5 `viewer.js`, `node:test` + `playwright-core`, Python `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-21-viewer-panel-scroll-design.md`

## Global Constraints

- 왼쪽 패널 전체 스크롤은 남긴다. 넘치지 않는 화면의 배치는 그대로다.
- 단언은 관계만, 허용 오차 `EPS`. 스크롤 영역은 `overflow-y`가 `auto`나 `scroll`인지도 본다.
- 기존 픽스처는 바꾸지 않는다.
- `RENDERER_VERSION`은 0.15.0 한 번만 올린다. 지난 버전 줄은 고치지 않는다.
- 푸시와 PR은 사용자가 요청할 때만 한다.

## Review Focus

1. 레이어를 접었을 때 아래 섹션이 제 내용보다 커지거나 제목이 잘리지 않는다.
2. 좁은 창은 패널이 접힌 채 로드된다. 연 뒤에 현재 상태가 보여야 한다.
3. 사용자가 스크롤해 둔 위치가 창 크기 변경으로 바뀌지 않는다.
4. 아주 낮은 창(1440x300)에서 마지막 섹션 끝까지 닿는다.
5. 짧은 화면(`inspect.html`)은 섹션 안 스크롤이 생기지 않고 레이어가 남는 높이를 채운다.

---

### Task 1: 픽스처와 실패하는 테스트

**Files:** Modify `tests/screen-spec/js/render_fixtures.py`, `tests/screen-spec/browser/harness.mjs`(`NAMES`). Create `tests/screen-spec/browser/left.test.mjs`.

**Interfaces:** Produces `states.html`(상태 16개, 마지막 `step-16`, `next` 전이 있음).

- [x] `states_input()`을 더하고 등록한다.
- [x] 테스트를 쓴다: 창 3종의 섹션 스크롤·제목 고정, 1440x300 끝까지 닿기, 자동 스크롤 시점, 창 크기 변경 때 위치 유지, 레이어 접기, 짧은 화면 배치, `next` 테두리 대비 3:1.
- [x] `cd tests/screen-spec/browser && npm test`: 새 동작 테스트는 실패하고, 짧은 화면 배치 테스트는 통과한다(지금 배치를 지키는 테스트).

### Task 2: CSS, JS, 문서, 버전

**Files:** Modify `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js`, `plugins/screen-spec/renderer/DESIGN.md`, `plugins/screen-spec/scripts/screen_spec/render/__init__.py`, `tests/screen-spec/renderer-versions.txt`, `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_data.py`(버전 값).

**Interfaces:** Produces `revealState(): void`(`viewer.js`). `#ss-panel-states`의 `scrollTop`만 바꾼다. 부르는 곳은 `applyState`, 섹션 펼치기, "패널" 버튼 열기, `onNarrowChange`(넓어짐).

- [x] `test_viewer_design.py`를 새 규칙으로 고치고 실패를 확인한다.
- [x] 스펙 "설계" 1~4를 구현한다.
- [x] `DESIGN.md`의 Layout 왼쪽 패널 규칙과 `panel` 줄을 고친다.
- [x] 버전과 해시를 올린다.
- [x] 브라우저, jsdom, Python 테스트가 모두 통과한다.
- [x] 새 CSS와 JS를 각각 되돌리면 새 테스트가 실패하는지 확인하고 아래에 적는다.

## 진행 기록

- 넘치지 않는 화면의 배치: 픽스처 9개를 창 4종(1440x900, 1280x700, 1440x500, 375x667)에서 0.14.0과 0.15.0으로 열어 왼쪽 패널 안 요소와 가운데·오른쪽 열의 상자를 비교했다. 섹션 본문 상자(`.ss-panel-body`)는 여백 구조가 바뀌어 뺐다. 0.14.0에서 왼쪽 패널이 넘치지 않던 조합은 바뀐 상자가 모두 0개다.
- CSS만 되돌리면 새 테스트 12개 중 7개가 실패한다. JS만 되돌리면 자동 스크롤 테스트 4개가 실패한다. 본문을 `overflow: hidden`으로 바꾸면 3개가 실패한다.
- 1440x300 테스트의 마지막 경고는 바닥이 보이는지만 본다. 두 줄 경고(44px)와 아래 여백이 최소 본문 높이(48px)보다 크다.
- 남은 것: 375px 창에서는 오른쪽 패널(320px)이 왼쪽 패널(260px)을 덮는다. 0.14.0도 같다. 이 폭의 테스트는 왼쪽 패널 안의 배치만 재고, 오른쪽 패널에 가려지는지는 재지 않는다.
- 리뷰(서브에이전트) 반영: 창을 키우거나 섹션을 접어 자리가 생겨도 검사 섹션 막대가 남던 문제, 다른 섹션을 펼치면 상태 전이의 스크롤 위치가 사라지던 문제, 상태 전이·검사 본문에 포커스가 있을 때 ↑↓가 레이어 선택을 옮기던 문제를 고치고 테스트를 더했다.
- 받아들인 한계: 상태가 하나이고 `next`가 없으며 이름이 아주 길면(약 54자 넘게) 상태 전이 섹션이 최소 높이 때문에 몇 px 늘어난다.
- 받아들인 한계: 왼쪽 패널 전체가 스크롤하는 아주 낮은 창(약 290px 이하)을 거쳐 여러 번 크기를 바꾸면, 상태 전이 섹션에 움직일 것이 없는 빈 스크롤 막대가 남을 때가 있다. 높이와 위치는 새로 연 것과 같다. 350px 이상에서만 무작위로 1200번 바꿨을 때는 한 번도 없었다(막대가 폭을 차지하는 Chromium).
