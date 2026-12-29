# 화면 뷰어 배치 브라우저 테스트 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 뷰어 렌더 결과를 버전 고정 Chromium으로 열어 배치(넘침, 잘림, 보임, 칸 정렬)를 재는 테스트와 CI 작업 `browser`를 더한다.

**Architecture:** `tests/screen-spec/browser/`에 `playwright-core` 하나를 의존성으로 둔 `node:test` 묶음을 만든다. 픽스처는 기존 `tests/screen-spec/js/render_fixtures.py`가 쓴 HTML을 `file://`로 연다. 단언은 픽셀 값이 아니라 상자 사이 관계다. CI는 `ubuntu-24.04`에서 브라우저 캐시를 복원하고, 없을 때만 받아 곧바로 저장한다.

**Tech Stack:** Node 22, `node:test`, `playwright-core` 1.66.1(정확한 고정), Chromium headless shell, Python 3.13(픽스처), GitHub Actions(`actions/cache/restore`·`save` v6.1.0).

**Spec:** `docs/superpowers/specs/2026-12-21-viewer-layout-browser-test-design.md`

## Global Constraints

- 의존성은 `playwright-core` 하나, devDependency, `"1.66.1"`(`^` 없음). `@playwright/test`는 쓰지 않는다.
- 브라우저 설치 명령: `npx playwright-core install --only-shell chromium`. `--with-deps`는 CI 첫 실행에서 셸이 뜨지 않을 때만 넣는다.
- `tests/screen-spec/js/`의 파일·픽스처 이름·내용, CI `test`·`js` 작업은 바꾸지 않는다. `render_fixtures.py`에는 새 이름을 더하기만 한다.
- 스크린샷·픽셀 비교 금지. 단언은 관계, 허용 오차 `EPS = 1`(px).
- "어느 폭에서 어느 모드(세로 쌓기/3열)인가"는 단언하지 않는다. 모드 전제가 필요한 테스트는 전제를 먼저 단언한다.
- 고정 `sleep` 금지. `reducedMotion: "reduce"`.
- 브라우저가 없으면 건너뛰지 않고 실패하며, 메시지에 설치 명령을 적는다.
- 새 테스트가 지금 develop에서 실패하면 테스트가 아니라 `plugins/screen-spec/renderer/assets/viewer.css`를 고친다(사용자 결정). 이때:
  - 이 PR에서 처음 CSS를 바꾸는 태스크가 `RENDERER_VERSION`(`plugins/screen-spec/scripts/screen_spec/render/__init__.py`)을 `0.14.0` → `0.15.0`으로 올리고 `tests/screen-spec/renderer-versions.txt` 끝에 `0.15.0 <해시>` 한 줄을 더한다. 같은 PR의 다음 CSS 변경은 그 `0.15.0` 줄의 해시만 고친다(아직 배포 전 줄). `0.14.0` 이전 줄은 고치지 않는다. 해시 값은 `python3 -m unittest tests/screen-spec/test_renderer_version.py`의 실패 메시지가 알려 준다.
  - 바꾼 규칙을 `plugins/screen-spec/renderer/DESIGN.md`와 `tests/screen-spec/test_viewer_design.py`에 반영한다.
  - 무엇이 어느 폭·환경에서 깨졌는지를 `docs/superpowers/plans/` 이 파일 끝 "진행 기록"에 적는다(PR 본문 재료).
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. 패널이 접히는 좁은 창(1099px 이하, 예: 900px)에서도 흐름 바가 가로로 넘치지 않아야 한다. 스펙 폭 목록(1100·1280·1400)에 없으므로 Task 3 테스트의 폭 목록에 900을 더한다.
2. 페이지 스크립트 예외가 나면 배치가 맞아도 실패해야 한다. Task 1에 도우미 테스트를 둔다.
3. 브라우저 미설치 시 "건너뜀"이 아니라 설치 명령을 담은 실패여야 한다. Task 1에 도우미 테스트를 둔다.
4. 흐름 바의 진입 칸 쪽(오른쪽 정렬)도 조건 없는 줄에서 밀리지 않아야 한다. Task 3 칸 정렬 테스트가 `is-in`·`is-out` 둘 다 잰다.
5. CI 캐시가 실제로 다음 실행에서 맞는지. Task 6 검증 단계에서 두 번째 실행 로그로 확인한다.

---

### Task 1: 브라우저 테스트 기반

**Files:**
- Create: `tests/screen-spec/browser/package.json`, `tests/screen-spec/browser/package-lock.json`(`npm install`이 만든다), `tests/screen-spec/browser/harness.mjs`
- Test: `tests/screen-spec/browser/harness.test.mjs`
- Create: `tests/screen-spec/browser/.gitignore`(`node_modules/` 한 줄. `tests/screen-spec/js/.gitignore`와 같은 방식)

**Interfaces:**
- Produces (`harness.mjs`):
  - `EPS = 1`
  - `fixtures(): Promise<Record<string, string>>` — 이름 → 파일 경로. 프로세스마다 `../js/render_fixtures.py`를 한 번 돌린다(`process.env.PYTHON || "python3"`). 이름 목록 상수 `NAMES`는 이 파일에 따로 둔다(처음엔 `inspect.html`, `index.html`. Task 2가 `layout.html`을 더한다).
  - `launch(): Promise<Browser>` — `chromium.launch()`. 실행 파일이 없다는 오류면 `Error("Chromium이 없습니다. tests/screen-spec/browser에서 npx playwright-core install --only-shell chromium")`로 바꿔 던진다.
  - `open(browser, name, { width = 1280, height = 800, hash = "" } = {}): Promise<{ page, errors }>` — 새 context(`viewport`, `reducedMotion: "reduce"`), `pageerror`를 `errors` 배열에 모은 뒤 `file://` URL로 연다(`load` 대기).
  - `rect(page, selector): Promise<{left, top, right, bottom, width, height}>`, `rects(page, selector): Promise<Array<…>>` — `getBoundingClientRect()` 값.
- 머리 주석: 로컬 실행 방법 두 줄(`npm ci && npx playwright-core install --only-shell chromium`, `npm test`)과 "단언은 관계만, 픽셀 값 금지" 원칙.

- [ ] **Step 1: `package.json` 작성과 설치**

`{"private": true, "type": "module", "scripts": {"test": "node --test"}, "engines": {"node": ">=22"}, "devDependencies": {"playwright-core": "1.66.1"}}`

Run: `cd tests/screen-spec/browser && npm install && npx playwright-core install --only-shell chromium`
Expected: `package-lock.json` 생성, 브라우저 설치 완료.

- [ ] **Step 2: 실패하는 도우미 테스트 작성 (`harness.test.mjs`)**

```js
test("opens inspect fixture in a real browser and lays out the flow bar", async () => {
  const { page, errors } = await open(browser, "inspect.html");
  const bar = await rect(page, ".ss-flow-bar");
  assert.ok(bar.width > 0 && bar.height > 0);   // jsdom이면 0
  assert.deepEqual(errors, []);
});

test("page script errors are collected", async () => {
  const { page, errors } = await open(browser, "inspect.html");
  await page.evaluate(() => setTimeout(() => { throw new Error("boom"); }));
  await page.waitForEvent("pageerror");
  assert.ok(errors.some((e) => String(e).includes("boom")));
});

test("missing browser fails with the install command", async () => {
  // PLAYWRIGHT_BROWSERS_PATH를 빈 임시 폴더로 둔 자식 프로세스에서 launch()를 부른다
  // 자식 종료 코드 ≠ 0, stderr에 "npx playwright-core install --only-shell chromium"
});
```

`browser`는 파일 위 `before(async () => browser = await launch())`, `after(() => browser.close())`.

- [ ] **Step 3: 실패 확인**

Run: `cd tests/screen-spec/browser && npm test`
Expected: FAIL(`harness.mjs` 없음).

- [ ] **Step 4: `harness.mjs` 구현** (Interfaces 그대로)

- [ ] **Step 5: 통과 확인**

Run: `cd tests/screen-spec/browser && npm test`
Expected: PASS 3/3.

- [ ] **Step 6: 커밋**

```bash
git add tests/screen-spec/browser/.gitignore tests/screen-spec/browser/package.json tests/screen-spec/browser/package-lock.json tests/screen-spec/browser/harness.mjs tests/screen-spec/browser/harness.test.mjs
git commit -m "test: #92 화면 뷰어 브라우저 테스트 기반"
```

---

### Task 2: 배치 픽스처 `layout.html`

**Files:**
- Modify: `tests/screen-spec/js/render_fixtures.py`(새 함수와 `pages`에 한 줄, 모듈 독스트링에 한 줄), `tests/screen-spec/browser/harness.mjs`(`NAMES`에 `"layout.html"`)
- Test: `tests/screen-spec/browser/harness.test.mjs`

**Interfaces:**
- Produces: 픽스처 `layout.html` — `render_screen(layout_input())`. `layout_input()`은 `list_input()`처럼 `FIXTURE02/(STEM02 + ".screen.yaml")` 텍스트를 고쳐 `collect(with_v010({M2: model})).inputs[1]`을 돌려준다. 고침:
  - `entry`: 6줄. 그중 1줄(셋째)은 `when` 없이 `from: [external]`.
  - `next`: 6줄, `to`는 서로 다른 화면 ID, `transition: replace`. 그중 1줄(셋째)은 `when` 없음. 하나 이상은 조건 글이 두 줄을 넘게 길다.
  - `brand-area` 자식 끝에 `type: icon`(`props: {name: chevron-right}`) 하나와 `type: loading`(`props: {indicator: spinner}`) 하나. 둘 다 `visible_in`은 `logo`와 같게.
- 기존 픽스처 8개는 바이트가 그대로여야 한다.

- [ ] **Step 1: 실패하는 테스트 작성**

```js
test("layout fixture has many flow rows, a row without condition per side, icon and loading", async () => {
  const { page } = await open(browser, "layout.html");
  assert.equal(await page.locator(".ss-flow-col.is-in .ss-flow-row").count(), 6);
  assert.equal(await page.locator(".ss-flow-col.is-out .ss-flow-row").count(), 6);
  assert.equal(await page.locator(".ss-flow-col.is-in .ss-flow-row:not(:has(.ss-flow-when))").count(), 1);
  assert.equal(await page.locator(".ss-flow-col.is-out .ss-flow-row:not(:has(.ss-flow-when))").count(), 1);
  assert.ok(await page.locator(".ss-el.ss-icon[data-el]").count() >= 1);
  assert.ok(await page.locator(".ss-el.ss-loading[data-el]").count() >= 1);
});
```

- [ ] **Step 2: 실패 확인** — Run: `cd tests/screen-spec/browser && npm test` / Expected: FAIL(`unknown fixture: layout.html` 또는 개수 불일치).

- [ ] **Step 3: `layout_input()` 구현과 등록.** 렌더가 `when` 없는 줄을 받지 않으면(모델 검증 오류) 멈추고 진행 기록에 적은 뒤 보고한다. 스펙상 조건 없는 줄은 뷰어가 이미 그리는 입력이다(`test_render_data.py`의 `{"from": ["external"]}`).

- [ ] **Step 4: 통과와 기존 테스트 확인**

Run: `cd tests/screen-spec/browser && npm test` → PASS.
Run: `cd tests/screen-spec/js && npm test` → 기존 jsdom 테스트 전부 PASS.
Run: `python3 -m unittest discover -s tests/screen-spec` → 전부 PASS.

- [ ] **Step 5: 커밋** — `test: #92 배치 테스트용 뷰어 픽스처 추가`

---

### Task 3: 흐름 바 배치

**Files:**
- Create: `tests/screen-spec/browser/flow.test.mjs`
- Modify(실패 시에만): `viewer.css`, 렌더러 버전 두 파일, `DESIGN.md`, `test_viewer_design.py`

**Interfaces:**
- Consumes: Task 1 `open`, `rect`, `rects`, `EPS`, `launch`; Task 2 `layout.html`.

- [ ] **Step 1: 테스트 작성** (픽스처 `layout.html`, 창 높이 800)

```js
const WIDTHS = [900, 1100, 1280, 1400];   // 900: Review Focus 1

for (const width of WIDTHS) {
  test(`flow bar has no horizontal overflow and no clipped node at ${width}px`, async () => {
    // bar = .ss-flow-bar
    // assert bar.scrollWidth <= bar.clientWidth + EPS
    // 모든 .ss-flow-node 상자: left >= barRect.left - EPS, right <= barRect.right + EPS
  });

  test(`flow hops line up in each column even with a row without condition at ${width}px`, async () => {
    // .is-out: 모든 .ss-flow-hop의 left가 첫 hop left와 EPS 안
    // .is-in: 3열일 때 모든 .ss-flow-hop의 right가 같고, 세로 쌓기일 때 left가 같다
    //   (모드 판정: getComputedStyle(bar).gridTemplateColumns를 공백으로 나눈 개수 === 3)
  });
}

test("current node stays visible after scrolling the flow bar to the end (three columns)", async () => {
  // width 1600, height 800
  // 전제: gridTemplateColumns 개수 === 3, bar.scrollHeight > bar.clientHeight + EPS
  // bar.scrollTop = bar.scrollHeight
  // .ss-flow-node.is-current 상자가 bar 상자 안(top >= bar.top - EPS, bottom <= bar.bottom + EPS)
});

for (const height of [350, 500, 700]) {
  test(`canvas keeps height and flow bar fits the window at ${height}px tall`, async () => {
    // width 1280
    // .ss-stage 높이 >= getComputedStyle(stage).minHeight(px) - EPS  (캔버스 최소 높이가 남는다)
    // bar.bottom <= window.innerHeight + EPS
    // bar.scrollHeight > bar.clientHeight이면 bar의 overflow-y가 auto/scroll(흐름 바 안에서 스크롤)
  });
}
```

- [ ] **Step 2: 실행** — Run: `cd tests/screen-spec/browser && node --test flow.test.mjs`
  - PASS면 Step 4로.
  - FAIL이면 실패한 테스트·폭과 상자 값을 "진행 기록"에 적고 Step 3.

- [ ] **Step 3: (실패 시) `viewer.css` 수정.** Global Constraints의 렌더러 버전·`DESIGN.md`·`test_viewer_design.py` 규칙을 따른다. 테스트는 고치지 않는다. 다시 실행해 PASS.

- [ ] **Step 4: 회귀를 잡는지 확인.** 하나씩 되돌리고 실행해 해당 테스트가 FAIL인지 본 뒤 원래대로 돌린다(`git diff`가 비어야 한다):
  - `@container (max-width: 57em)` 블록 삭제 → 1100px 넘침 테스트 FAIL
  - `.ss-flow-col.is-me { position: sticky; … }` 삭제 → 현재 노드 테스트 FAIL
  - `.ss-flow-col.is-in .ss-flow-when, .ss-flow-col.is-out .ss-flow-hop { grid-column: 1; }`와 다음 줄 삭제 → 칸 정렬 테스트 FAIL
  - `[data-slot="center-bottom"]`의 `min-height: 0` 삭제 → 높이 350px 테스트 FAIL
  결과(FAIL 확인 여부)를 진행 기록에 적는다. 되돌려도 통과하는 테스트는 단언을 고친다.

- [ ] **Step 5: 전체 확인** — `npm test`(browser), `python3 -m unittest discover -s tests/screen-spec` 모두 PASS.

- [ ] **Step 6: 커밋** — `test: #92 흐름 바 배치를 브라우저로 재기` (CSS를 고쳤으면 `fix: #92 …`로 따로 먼저 커밋한다)

---

### Task 4: 와이어프레임 ID 핀

**Files:**
- Create: `tests/screen-spec/browser/pins.test.mjs`
- Modify(실패 시에만): Task 3과 같다.

**Interfaces:**
- Consumes: Task 1, Task 2 `layout.html`.
- Produces (`pins.test.mjs` 안 지역 함수): `pinBox(page, selector): Promise<Array<{el, pin}>>` — 각 요소 상자와 `::before` 상자. `::before`는 DOM 상자가 없으므로 `getComputedStyle(el, "::before")`의 `width`·`height`(패딩 포함 여부는 `box-sizing`에 맞춰 더함), `left`, `bottom`, `transform` 행렬의 `e`(translateX)로 계산한다: `pin.left = el.left + left + tx`, `pin.bottom = el.top - 4`처럼 `bottom: calc(100% + 4px)`를 반영한다. 기준 상자는 `::before`의 containing block(`position: relative`인 `.ss-el` 자신)이다.

- [ ] **Step 1: 테스트 작성** (픽스처 `layout.html`, `page.evaluate(() => document.body.classList.add("show-ids"))` 뒤)

```js
test("icon and loading pins are centered on their element", async () => {
  // .ss-el.ss-icon[data-el], .ss-el.ss-loading[data-el] 중 보이는 것(높이 > 0)마다
  // |(pin.left + pin.right) / 2 - (el.left + el.right) / 2| <= EPS
});

test("a pin does not overlap the element above it", async () => {
  // 보이는 .ss-el[data-el] 중 부모가 .direction-horizontal이 아니고 바로 앞 형제가 보이는 .ss-el인 것마다
  // pin.top >= prevRect.bottom - EPS
});
```

창 크기 1280×800, 확대는 기본(맞춤).

- [ ] **Step 2: 실행** — Task 3 Step 2와 같다.
- [ ] **Step 3: (실패 시) CSS 수정** — Task 3 Step 3과 같다.
- [ ] **Step 4: 회귀를 잡는지 확인**
  - `.ss-el.ss-icon::before, .ss-el.ss-loading::before, …{ left: 50%; transform: translateX(-50%); }` 삭제 → 가운데 테스트 FAIL
  - `.ss-box`·`.ss-wire`의 자식 간격을 `xl`에서 `xs`로 바꾸기 → 겹침 테스트 FAIL
- [ ] **Step 5: 전체 확인** — Task 3 Step 5와 같다.
- [ ] **Step 6: 커밋** — `test: #92 와이어프레임 ID 핀 위치를 브라우저로 재기`

---

### Task 5: 화면 목록 버전 메뉴

**Files:**
- Create: `tests/screen-spec/browser/index.test.mjs`
- Modify(실패 시에만): Task 3과 같다.

**Interfaces:**
- Consumes: Task 1. 픽스처 `index.html`(A-002 줄에 버전 3개 메뉴).

- [ ] **Step 1: 테스트 작성**

```js
test("version menu of the last row with a menu is not clipped at 240px", async () => {
  // open(browser, "index.html", { width: 240, height: 600 })
  // row = tr.ss-index-row 중 td.ss-index-id 글이 "A-002"
  // row 안 summary 클릭 → details[open]
  // 메뉴 목록 .ss-menu-list의 마지막 li를 scrollIntoViewIfNeeded
  // 그 li 상자 가운데 점의 document.elementFromPoint가 li 자신이거나 그 자손
  // 메뉴 목록의 모든 조상 중 overflow가 visible이 아닌 요소마다: 목록 상자가 그 조상 상자 안(EPS)
});
```

- [ ] **Step 2: 실행** — Task 3 Step 2와 같다.
- [ ] **Step 3: (실패 시) CSS 수정** — Task 3 Step 3과 같다.
- [ ] **Step 4: 회귀를 잡는지 확인** — `.ss-index-table { position: relative; }`에 `overflow-x: auto;`를 더하면 FAIL. 되돌린다.
- [ ] **Step 5: 전체 확인** — Task 3 Step 5와 같다.
- [ ] **Step 6: 커밋** — `test: #92 화면 목록 버전 메뉴 잘림을 브라우저로 재기`

---

### Task 6: CI 작업과 문서

**Files:**
- Modify: `.github/workflows/screen-spec.yml`(작업 `browser` 추가. `test`·`js`와 트리거는 그대로), `plugins/screen-spec/renderer/DESIGN.md`(배치 규칙 근처에 한 줄)

**Interfaces:**
- Consumes: Task 1~5의 `npm test`.

- [ ] **Step 1: 작업 추가.** 스펙 "8. CI"의 YAML 그대로. 해시 고정:
  - `actions/checkout`, `actions/setup-python`, `actions/setup-node`: 같은 파일의 기존 해시와 주석을 그대로 쓴다.
  - `actions/cache/restore@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0`, `actions/cache/save@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0`
  - `runs-on: ubuntu-24.04`, 복원 앞에 `- id: image` / `run: echo "os=${ImageOS:?}" >> "$GITHUB_OUTPUT"` 단계, 키 `playwright-${{ steps.image.outputs.os }}-${{ hashFiles('tests/screen-spec/browser/package-lock.json') }}`, 설치·저장 단계는 `if: steps.browsers.outputs.cache-hit != 'true'`, 저장 키는 `${{ steps.browsers.outputs.cache-primary-key }}`.

- [ ] **Step 2: `DESIGN.md`에 한 줄.** "배치 규칙(흐름 바 쌓기·sticky·칸 정렬, 핀 위치·간격, 목록 표 폭)을 바꾸면 `tests/screen-spec/browser/`의 해당 테스트도 함께 고친다."

- [ ] **Step 3: YAML 문법 확인** — Run: `python3 -c "import yaml,sys; yaml.safe_load(open('.github/workflows/screen-spec.yml'))"` (PyYAML이 없으면 `ruby -ryaml -e 'YAML.load_file(".github/workflows/screen-spec.yml")'`) / Expected: 오류 없음.

- [ ] **Step 4: 커밋** — `ci: #92 화면 뷰어 브라우저 테스트 작업 추가`

- [ ] **Step 5: CI 확인(푸시 후, 사용자가 푸시·PR을 요청했을 때만)**
  - 첫 실행: `browser` 작업에서 설치·저장 단계가 돌고 테스트 PASS. 셸이 공유 라이브러리 오류로 뜨지 않으면 설치 명령에 `--with-deps`를 더하고 진행 기록에 적는다.
  - 같은 커밋 재실행(`gh run rerun <id> --job <browser job id>`): 복원 단계 `Cache restored from key: playwright-ubuntu24-…`, 설치·저장 단계 skipped. 이 로그 줄을 진행 기록에 적는다.

---

## 진행 기록

(구현 중 채운다: CSS를 고친 경우와 깨졌던 폭·환경, Task 3~5 Step 4 회귀 확인 결과, CI 캐시 확인 로그)

### Task 3: 흐름 바 배치 (`flow.test.mjs`, 12개)

- CSS는 고치지 않았다. 넘침·칸 정렬(900·1100·1280·1400px)과 현재 노드(1600px, 3열 전제 확인)는 처음부터 PASS.
- 낮은 창 테스트는 계획 그대로("창 높이 350·500px에서 흐름 바 바닥이 창 안")면 FAIL이었다: 1280px 폭에서 흐름 바 `bottom` 589.4px, 창 350·500px. 700px에서는 PASS.
  - 원인: 흐름 바는 `center-bottom` 안의 `.ss-panel`(줄지 않는 블록)에 들어 있다. `center-bottom`은 `min-height: 0`으로 18px까지 줄지만 안의 패널은 257px 그대로 넘친다. 가운데 열(`.ss-center`, `overflow-y: auto`)의 `scrollHeight`가 536px로 늘어 가운데 열이 스크롤한다.
  - 이는 DESIGN.md의 의도된 규칙이다(#91 "낮은 창: 가운데 열이 늘 세로로 스크롤한다. 창이 낮아도 흐름 바 끝 줄에 닿는다"). #92의 원래 확인 항목도 "창 높이 350~700px에서 흐름 바 끝 줄에 닿는다"이다. 스펙 5절 4번("흐름 바가 창 바닥 안에 들어오고 흐름 바 안에서 스크롤")은 #91 리뷰 전 동작을 옮긴 문장이다. 350px에서 그대로 맞추면 흐름 바 내용 높이가 약 1px로 줄어 쓸 수 없다.
  - 그래서 CSS 대신 단언을 #92·DESIGN.md 의도로 고쳤다: 캔버스가 최소 높이를 지키고, 흐름 바와 가운데 열이 넘치면 `overflow-y`가 auto/scroll이며, 둘을 끝까지 스크롤한 뒤 흐름 바 바닥과 마지막 노드가 창 안·흐름 바 안에 있다. 컨트롤러 판단: 스펙 5.4 문장이 `DESIGN.md`의 #91 규칙(가운데 열 전체 스크롤)을 잘못 옮긴 것이라 스펙 문장을 고쳤다.
- Step 4 회귀 확인(되돌리고 실행 → 원복, `git diff` 비어 있음):
  - `@container (max-width: 57em)` 블록 삭제 → 넘침 테스트 1100·1280px FAIL (900·1400px은 PASS: 900은 패널이 접혀 캔버스가 넓고, 1400은 원래 3열).
  - `.ss-flow-col.is-me { position: sticky; … }` 삭제 → 현재 노드 테스트 FAIL.
  - `grid-column: 1`·`grid-column: 2` 두 줄 삭제 → 칸 정렬 테스트 4개 폭 모두 FAIL.
  - `[data-slot="center-bottom"]`의 `min-height: 0` 삭제 → FAIL 없음. 위 원인대로 줄어드는 것은 `center-bottom` 상자뿐이고 흐름 바 배치는 같아, 지금 CSS에서 효과가 없는 선언이다. 대신 아래 둘을 확인했다.
  - (추가) `.ss-center`의 `overflow-y: auto` → `hidden` → 350·500px FAIL. 처음엔 PASS였다(코드의 `scrollTop` 대입은 hidden에서도 움직인다). 그래서 가운데 열 `overflow-y` 단언을 더했다.
  - (추가) `.ss-stage`의 `min-height` 삭제 → 낮은 창 3개 FAIL. `.ss-flow-bar`의 `overflow: auto` → `visible` → 낮은 창 3개 FAIL.
- 최종 리뷰 반영: 넘침 테스트에 모든 `.ss-flow-node`의 `scrollWidth - clientWidth <= EPS`(글이 잘리지 않음) 단언을 더했다. 노드가 아이콘만 남게 줄어도 상자는 바 안이라 전에는 통과했다. 고치지 않은 CSS는 900·1100·1280·1400px 모두 PASS.
  - `@container (max-width: 57em)` 블록 삭제 + `.ss-flow-bar`의 `grid-template-columns`를 `minmax(0,1fr) minmax(0,auto) minmax(0,1fr)`로 바꾸기 → 1100px FAIL(`"앱 밖" scrollWidth 60 > clientWidth 46`), 1280px FAIL(`"H-001 기획 없음" scrollWidth 119 > clientWidth 104`), 900·1400px은 PASS. 원복 뒤 `viewer.css`의 `git diff` 비어 있음.

### Task 4: 와이어프레임 ID 핀 (`pins.test.mjs`, 2개)

- CSS는 고치지 않았다. 1280×800, 기본 확대(맞춤, 배율 약 0.5)에서 두 테스트 모두 처음부터 PASS.
- 핀 상자 계산: `::before`는 DOM 상자가 없어 `getComputedStyle(el, "::before")`의 `width`·`height`·`left`·`bottom`(px로 풀린 값)과 `transform` 행렬의 `e`로 요소 패딩 상자 기준 위치를 구하고, 프레임이 `transform: scale`로 줄어 있어 요소 상자 폭 / `offsetWidth` 배율을 곱한다.
- 대상: 가운데 테스트는 보이는 아이콘·로딩(next-icon, wait-indicator), 겹침 테스트는 세로 배치에서 바로 앞 형제가 보이는 요소(next-icon, wait-indicator, feedback-area 등).
- Step 4 회귀 확인(되돌리고 실행 → 원복, `git diff` 비어 있음):
  - `.ss-el.ss-icon::before, .ss-el.ss-loading::before, …{ left: 50%; transform: translateX(-50%); }` 줄 삭제 → 가운데 테스트 FAIL(`next-icon: pin center off by -3.59`), 겹침 테스트는 PASS.
  - `.ss-wire, .ss-wire-before`와 `.ss-box`의 `gap`을 `xl` → `xs` → 겹침 테스트 FAIL(`next-icon: pin top 235.29 < element above bottom 241.02`), 가운데 테스트는 PASS.
- 최종 리뷰 반영: 맞춤 확대(약 0.5배) 때문에 어긋남이 절반으로 보여 여유가 얇았다. 가운데 테스트를 확대 전 px(어긋남 / 배율)로 견주게 고쳤다. 같은 가운데 맞춤 줄을 다시 삭제하면 FAIL(`next-icon: pin center off by -7.20 unscaled px`, 전에는 화면 px로 -3.59). 원복 뒤 `git diff` 비어 있음.

### Task 5: 화면 목록 버전 메뉴 (`index.test.mjs`, 1개)

- CSS는 고치지 않았다. 240×600px에서 A-002 메뉴(버전 3개)를 열면 처음부터 PASS: 마지막 항목 가운데 점이 항목 자신에 맞고, overflow가 visible이 아닌 조상 상자 안에 목록이 있다.
- Step 4 회귀 확인(되돌리고 실행 → 원복, `git diff` 비어 있음): `.ss-index-table`에 `overflow-x: auto` 추가 → FAIL(`list x 78.8..220.8 outside DIV.ss-index-table (auto/auto) 24..216`).

- Task 6: CI 캐시 복원·저장과 첫 실행 확인은 푸시 전이라 보류. 푸시 후 첫 실행(설치·저장 단계, 셸 기동)과 같은 커밋 재실행(`Cache restored from key: playwright-ubuntu24-…`, 설치·저장 skipped) 로그를 여기에 적는다.

### 분야별 리뷰 반영

- CSS는 고치지 않았다. 고친 단언은 원래 `viewer.css`에서 모두 PASS(21개).
- 회귀 확인(`viewer.css`를 바꾸고 실행 → 원복, `git diff` 비어 있음):
  - `.ss-box`의 `gap` 24px → 16px, 14px → 겹침 테스트 FAIL(`next-icon`이 윗 요소 아래 0.54px, -1.47px. 윤곽 띠 4px 필요).
  - 아이콘·로딩 핀 `transform: translate(-50%, -20px)` → 겹침 테스트 FAIL(-11.44px).
  - `.ss-stage { min-height: 1px }` → 낮은 창 350·500px FAIL(캔버스 1px, 102.6px < 192px). 700px은 자리가 남아 PASS.
  - 쌓은 흐름 바 `max-height: none` → 낮은 창 350·500·700px FAIL(`flow bar does not scroll: 441 vs 441`).
  - `57em` → `55em` → 넘침 테스트 1300px FAIL(`scrollWidth 714 > clientWidth 705`).
- 스크롤 막대: `--hide-scrollbars`를 빼면 이 맥(설정 "자동", 마우스 연결)에서 막대가 15px을 차지한다(빼기 전 0px). macOS 설정에 따라 달라진다: "항상" 15px, "스크롤할 때" 0px. 0px이면 테스트는 통과하지만 1300px의 막대 몫은 재지 못한다. Linux 러너의 막대 폭은 푸시 뒤 CI에서 확인한다.
