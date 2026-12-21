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

- [ ] `states_input()`을 더하고 등록한다.
- [ ] 테스트를 쓴다: 창 3종의 섹션 스크롤·제목 고정, 1440x300 끝까지 닿기, 자동 스크롤 시점, 창 크기 변경 때 위치 유지, 레이어 접기, 짧은 화면 배치, `next` 테두리 대비 3:1.
- [ ] `cd tests/screen-spec/browser && npm test`: 새 동작 테스트는 실패하고, 짧은 화면 배치 테스트는 통과한다(지금 배치를 지키는 테스트).

### Task 2: CSS, JS, 문서, 버전

**Files:** Modify `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js`, `plugins/screen-spec/renderer/DESIGN.md`, `plugins/screen-spec/scripts/screen_spec/render/__init__.py`, `tests/screen-spec/renderer-versions.txt`, `tests/screen-spec/test_viewer_design.py`, `tests/screen-spec/test_render_data.py`(버전 값).

**Interfaces:** Produces `revealState(): void`(`viewer.js`). `#ss-panel-states`의 `scrollTop`만 바꾼다. 부르는 곳은 `applyState`, 섹션 펼치기, "패널" 버튼 열기, `onNarrowChange`(넓어짐).

- [ ] `test_viewer_design.py`를 새 규칙으로 고치고 실패를 확인한다.
- [ ] 스펙 "설계" 1~4를 구현한다.
- [ ] `DESIGN.md`의 Layout 왼쪽 패널 규칙과 `panel` 줄을 고친다.
- [ ] 버전과 해시를 올린다.
- [ ] 브라우저, jsdom, Python 테스트가 모두 통과한다.
- [ ] 새 CSS와 JS를 각각 되돌리면 새 테스트가 실패하는지 확인하고 아래에 적는다.

## 진행 기록
