# 화면 뷰어 이력 타임라인 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 화면 뷰어 이력 탭을 세로 타임라인으로 바꾸고, 이 페이지 버전 행에 비교 버튼과 "이력에 없는 변경" 경고를 둔다.

**Architecture:** 이력은 지금처럼 `viewer.js`가 페이지 데이터(`data.history`, `data.screen`, `data.compare`)로 그린다. 패널 데이터·Python 쪽은 바꾸지 않는다. 마크업은 `renderHistory`/`renderUnexplained`, 모양은 `viewer.css`의 `.ss-hist-*`만 고친다.

**Tech Stack:** ES5 스타일 `viewer.js`, CSS 토큰(`DESIGN.md`), node:test + jsdom(`tests/screen-spec/js`), Python unittest(스냅샷·렌더러 버전).

**Spec:** `docs/superpowers/specs/2026-12-17-history-timeline-design.md`

## Global Constraints

- 단일 파일, 외부 자원 0개, 같은 입력이면 바이트까지 같은 출력.
- 색·간격·글자 크기는 `DESIGN.md` 토큰(`--ss-*`)으로.
- 화면 모델 형식, `raw/`, 개정 이력 파싱, 패널 데이터의 기존 키 뜻은 바꾸지 않는다.
- 렌더러 버전 0.12.0 → 0.13.0, `tests/screen-spec/renderer-versions.txt`에 줄을 더한다(해시는 `test_renderer_version.sources_sha256()`).
- 옛 버전 행에는 비교 버튼도 "이 버전 열기"도 두지 않는다.
- 기존 클래스 `ss-hist-row`, `ss-hist-item`, `is-related`, `is-unexplained`, `ss-hist-error`는 이름을 유지한다.

## Review Focus

1. 이력 행 중 이 페이지 버전과 같은 행이 없을 때(문서·모델 어긋남): 강조 없음, 비교 모드 경고는 타임라인 위에 따로. → Task 1 `no matching row`.
2. 비교 전용 페이지(`diff.html`): 비교 버튼이 없고 경고는 현재 행 아래. → Task 1 `diff page`.
3. 첫 버전(`first.html`, 비교 불가): 버튼 없음, 단위 태그 없음. → Task 1 `first version`.
4. 개정 이력 오류(`history.error`)가 있고 행이 없음: 오류 문장만, 예외 없음. → Task 1 `history error`.
5. 비교 모드에서 검사 모드로 돌아오면 버튼이 다시 생김(모드 전환마다 다시 그려짐). → Task 1 `button returns`.

---

### Task 1: 이력 타임라인 마크업과 동작

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.js` (`renderHistory`, `renderUnexplained`, `BUMP` 근처)
- Test: `tests/screen-spec/js/history.test.mjs` (새 파일)

**Interfaces:**
- Consumes: `make(tag, cls, text)`, `chip(text, pick, cls)`, `go(m, id)`, `current`, `mode`, `cmp`, `cmpOnly`, `selected`, `historyBody`(모두 `viewer.js` 안), 픽스처 `open(name, {hash, data})`, `nextHash(window)`(`harness.mjs`).
- Produces (Task 2의 CSS가 기대는 마크업):
  - `historyBody > ol.ss-timeline > li.ss-hist-row[data-version]` (최신순). 이 페이지 버전 행은 `.is-current`와 `aria-current="true"`.
  - 행 머리 `div.ss-hist-head`: `b.ss-hist-version`(버전), `span.ss-tag`(종류: 생성·수정), 단위가 있으면 `span.ss-tag`(메이저·마이너·패치), `span.ss-hist-date`(날짜, 없으면 두지 않음).
  - 항목 `div.ss-hist-item(.is-related)`: 지금과 같다(글자 `span` + ID 칩).
  - 비교 버튼 `button.ss-hist-compare[type=button]`, 글자 `"<parent_version>" + 조사 + " 비교"`.
  - 경고 묶음 `section.ss-hist-row.is-unexplained` → `div.ss-hist-unexplained`로 바꾸고, 현재 행 `li` 안(항목 뒤)에 둔다. 같은 행이 없으면 `ol` 앞에 둔다. 제목 문장(`"이력에 없는 변경 · from → to"`)과 줄 내용은 그대로.

- [ ] **Step 1: 실패하는 테스트 작성** — `history.test.mjs`. 이력 탭 몸체는 `document.querySelector('[data-panel-body="history"]')`.

```js
// 픽스처 값: inspect.html v0.1.0(parent v0.0.1, 행 v0.1.0 수정 minor · v0.0.1 생성), first.html v0.0.1(비교 불가),
// diff.html v0.1.0 비교 전용. 어느 픽스처에도 unexplained 요소가 없어 data로 넣는다.
const hist = (d) => d.querySelector('[data-panel-body="history"]');
const rows = (d) => [...hist(d).querySelectorAll("ol.ss-timeline > li.ss-hist-row")];
const markUnexplained = (o) => { o.compare.diff.elements.push({ id: "ghost", change: "modified", unexplained: true }); };

test("timeline rows newest first, current row marked", ...)
  // inspect.html: rows의 data-version == ["v0.1.0","v0.0.1"]; rows[0] .is-current, aria-current "true"; rows[1] 둘 다 없음

test("head tags and date", ...)
  // rows[0] .ss-hist-head 안 .ss-tag 글자 == ["수정","마이너"], .ss-hist-version == "v0.1.0", .ss-hist-date 존재
  // rows[1] .ss-tag 글자 == ["생성"]

test("compare button only on current row in inspect mode", ...)
  // inspect.html: .ss-hist-compare 1개, rows[0] 안, textContent == "v0.0.1과 비교", type "button"

test("compare button enters compare mode", ...)
  // const p = nextHash(window); click(btn); await p; body.classList.contains("is-compare"); location.hash startsWith "#compare/"
  // 비교 모드: .ss-hist-compare 0개

test("button returns after leaving compare", ...)
  // open("inspect.html", {hash:"compare/" + 기본 상태}) → 상단 검사 버튼(`.ss-mode[data-mode="inspect"]`) 클릭, nextHash → .ss-hist-compare 1개

test("unexplained under current row in compare mode", ...)
  // open("inspect.html", {hash:"compare/", data: markUnexplained}): rows[0] 안에 .ss-hist-unexplained, 그 안에 "ghost" 칩; ol 밖에는 없음

test("no matching row: no current, unexplained above timeline", ...)
  // data: o => { o.screen.version = "v9.9.9"; markUnexplained(o); }, hash "compare/":
  // .is-current 0개, .ss-hist-compare 0개, .ss-hist-unexplained 가 hist의 자식이고 ol 앞

test("diff page: no compare button, unexplained under current row", ...)
  // open("diff.html", {data: markUnexplained}): .ss-hist-compare 0개, rows[0] 안에 .ss-hist-unexplained

test("first version: no button, no bump tag", ...)
  // first.html: rows 1개 .is-current, .ss-tag 글자 == ["생성"], .ss-hist-compare 0개

test("history error only", ...)
  // data: o => { o.history = { rows: [], error: "표를 읽을 수 없다" } }: .ss-hist-error 글자에 "표를 읽을 수 없다", rows 0개, 예외 없음

test("related item highlighted", ...)
  // inspect.html: rows[0]의 첫 ID 칩이 가리키는 요소를 레이어(`.ss-layer[data-el="<id>"]`)에서 클릭 → 그 항목 .is-related

test("josa by last digit", ...)
  // data로 parent_version을 바꿔 버튼 글자 확인: "v0.0.2" → "v0.0.2와 비교", "v0.0.3" → "v0.0.3과 비교", "v1.0.0" → "v1.0.0과 비교"
```

- [ ] **Step 2: 실패 확인**

Run: `cd tests/screen-spec/js && node --test history.test.mjs`
Expected: FAIL (`ol.ss-timeline` 없음).

- [ ] **Step 3: 구현** — `viewer.js`.
  - `renderHistory()`: 위 Produces 마크업. 현재 행 = `r.version === (data.screen || {}).version`. 현재 행에서 항목 뒤에: `mode === "compare"`면 `renderUnexplained(li)`, 아니면 `cmp && !cmpOnly`일 때 비교 버튼(`click` → `go("compare", current)`).
  - 현재 행이 없고 `mode === "compare"`면 `renderUnexplained(historyBody)`를 `ol`보다 먼저 부른다.
  - `renderUnexplained(parent)`: 지금 내용 그대로, 묶음을 `div.ss-hist-unexplained`(제목은 `h3`)로 만들어 `parent`에 붙인다.
  - 버튼 글자 `function compareLabel(v)`: `v`의 끝 글자가 숫자면 `v + JOSA[끝 숫자] + " 비교"`, 표 `JOSA = {0:"과",1:"과",2:"와",3:"과",4:"와",5:"와",6:"과",7:"과",8:"과",9:"와"}`(영·일·이·삼·사·오·육·칠·팔·구의 받침). `v`가 없거나(`null`) 끝 글자가 숫자가 아니면 `"직전 버전과 비교"`.
  - 점과 선은 CSS 가상 요소로만 그린다(읽기 도구에 안 읽힘. 따로 `aria-hidden` 요소를 만들지 않는다).

- [ ] **Step 4: 통과 확인**

Run: `cd tests/screen-spec/js && node --test`
Expected: 전부 PASS (기존 테스트 포함).

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/viewer.js tests/screen-spec/js/history.test.mjs
git commit -m "feat: #80 이력 탭을 타임라인 마크업으로"
```

---

### Task 2: 타임라인 모양, 렌더러 버전, 스냅샷

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css` (`.ss-hist-*`, `.ss-timeline`, `.ss-tag` 없으면 새로)
- Modify: `plugins/screen-spec/scripts/screen_spec/render/__init__.py` (`RENDERER_VERSION = "0.13.0"`)
- Modify: `tests/screen-spec/renderer-versions.txt` (줄 `0.13.0 <해시>` 추가)
- Modify: `tests/screen-spec/snapshots/**` (갱신)

**Interfaces:**
- Consumes: Task 1의 마크업 클래스.
- Produces: 없음.

- [ ] **Step 1: CSS** — 세로 선(`ol.ss-timeline` 왼쪽, `--ss-line`), 행마다 점(`li::before`, 장식), `.is-current` 점·버전 글자 강조(`--ss-primary` 계열), `.ss-tag` 작은 칩, `.ss-hist-date` 보조 글자(`--ss-text-label`, 흐린 글자 토큰), 행 사이 간격으로 경계, `.ss-hist-unexplained` 경고색(`--ss-warn`), `.ss-hist-compare`는 기존 버튼 토큰. `.ss-hist-row.is-unexplained`·`.ss-hist-row h3` 규칙은 새 구조에 맞게 바꾼다. 값은 모두 `var(--ss-*)`; `grep -nE '#[0-9a-fA-F]{3,6}|[0-9]px' ` 새 줄에 원시 값이 없어야 한다(토큰 정의부 제외).
- [ ] **Step 2: 디자인 검토** — `impeccable`·`antislop-ui` 스킬로 이력 탭을 검토하고 지적을 고친다(새 대비 문제 없음 확인). 고치지 않은 지적은 PR 본문에 적는다.
- [ ] **Step 3: 렌더러 버전** — `RENDERER_VERSION = "0.13.0"`. 해시를 구해 줄을 더한다.

Run: `cd tests/screen-spec && python3 -c "import test_renderer_version as t; print(t.sources_sha256())"`
Expected: 64자 hex. `renderer-versions.txt` 끝에 `0.13.0 <hex>`.

- [ ] **Step 4: 스냅샷 갱신**

Run: `SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py'`
그 뒤 `git diff --stat tests/screen-spec/snapshots`로 바뀐 것이 렌더러 버전·자산 차이뿐인지 본다.

- [ ] **Step 5: 전체 테스트**

Run: `python3 -m unittest discover -s tests/screen-spec` 와 `cd tests/screen-spec/js && node --test`
Expected: 둘 다 OK / PASS.

- [ ] **Step 6: 커밋**

```bash
git add plugins/screen-spec/renderer/assets/viewer.css plugins/screen-spec/scripts/screen_spec/render/__init__.py tests/screen-spec/renderer-versions.txt tests/screen-spec/snapshots
git commit -m "feat: #80 이력 타임라인 모양과 렌더러 0.13.0"
```
