# #7 PR 2 (#21): 화면 뷰어 렌더러와 render 명령 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `screen-spec render`가 화면 모델 버전마다 외부 자원 없는 단일 파일 화면 뷰어(검사 모드)를 `build/screens/`에 결정적으로 만들고, 개정 이력 항목 나누기와 SS-23을 더한다.

**Architecture:** 새 패키지 `scripts/screen_spec/render/`가 세 단계로 나뉜다. ① `source.py`가 lint의 `Context`·`screens.scan`·모델 검사(SS-09·10·22)를 재사용해 그릴 입력을 모은다. ② `data.py`·`panels.py`가 정규화 모델과 기획 문서 정보에서 형식 무관한 패널 데이터를 만든다. ③ 백엔드 `html_viewer.py`가 패널 데이터와 `elements.py`의 요소별 그리기 함수로 HTML 한 파일을 만든다. CSS·JS는 고정 자산을 인라인으로 넣는다. 명령 쪽(`render_cmd.py`)은 쓰기·유지·삭제·`--check`만 맡는다.

**Tech Stack:** Python 3.10+ 표준 라이브러리(`html`, `json`, `hashlib`), 동봉 PyYAML(`screen_spec.yamlio`), unittest. 뷰어 JS는 프레임워크 없는 ES2017.

**Spec:** `docs/superpowers/specs/2026-11-27-screen-model-renderer-design.md`. 이 PR의 범위는 4.4의 PR 2 행, 6.1 마지막 문단(렌더러가 돌리는 검사), 7절 전체(7.3의 검사 섹션·`⚠n` 배지·검사 요약은 PR 3), 8절 전체, 10절의 스냅샷·결정성·단일 파일·이스케이프·render 명령·버전 고정·예시 행, SS-23(7.5)이다. 이슈 #21 본문이 완료 조건이다.

## Global Constraints

- Python 3.10+, 외부 패키지 없음. YAML은 `screen_spec.yamlio`만 거친다. 플러그인 폴더에 `__pycache__`를 만들지 않는다(테스트는 `sys.dont_write_bytecode = True`).
- lint 출력 계약은 그대로다. 새 lint 규칙 ID는 `SS-23` 하나다. DS 규칙과 `lint.custom_element_max_percent`는 만들지 않는다(PR 3).
- **0.1 결과 불변**: 기존 `tests/screen-spec/test_lint_*.py` 기대값을 한 줄도 고치지 않고 통과한다.
- 출력 경로: `build/screens/<앱>/<화면ID>_<화면이름>/<화면 모델 stem>.html`, 목록 `build/screens/index.html`. stem은 모델 파일명에서 `.screen.yaml`을 뗀 것. 경로 조각은 모두 NFC.
- meta 세 개를 `<head>`에 이 순서로: `<meta name="screen-spec-renderer" content="<RENDERER_VERSION>">`, `<meta name="screen-spec-schema" content="<원본 schema_version>">`, `<meta name="screen-spec-source" content="<raw/ 기준 상대 경로>">`. `index.html`은 renderer meta만 둔다.
- 자산 경로: `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js`(설계 7.2). 모든 출력에 같은 바이트로 인라인.
- 외부 참조 0개: `http:`·`https:`·`//`로 시작하는 `src`·`href`·`url()`·`@import`, `<link`, `fetch(`, `XMLHttpRequest`, `localStorage`가 출력 어디에도 없다. 폰트는 `system-ui, -apple-system, "Segoe UI", sans-serif`.
- 이스케이프: HTML에 넣는 모든 모델 문자열은 `html.escape(s, quote=True)` 뒤 U+2028→`&#x2028;`, U+2029→`&#x2029;`. 패널 데이터는 `<script type="application/json" id="ss-data">`에 `json.dumps(ensure_ascii=False, sort_keys=True, separators=(",", ":"))` 결과의 `<`·`>`·`&`·U+2028·U+2029를 `<`·`>`·`&`·` `·` `로 바꿔 넣는다. `custom.html`은 `<iframe sandbox="" srcdoc="<이스케이프한 html>">`에만 들어간다.
- 결정성: 실행 시각·절대 경로·사용자 이름·난수·`set` 순회 순서를 출력에 쓰지 않는다. 목록은 모델 순서, 사전은 키 정렬. 줄 끝 LF, 파일 끝 줄바꿈 하나.
- `RENDERER_VERSION = "0.1.0"`(`scripts/screen_spec/render/__init__.py`). 출력 바이트를 바꾸는 변경은 이 값을 올리고 `tests/screen-spec/renderer-versions.txt`에 줄을 더한다.
- render 출력 줄: 첫 칸이 `생성`·`갱신`·`유지`·`삭제`·`오류`·`경고`·`갱신 필요` 중 하나, 탭 구분, 둘째 칸이 경로(+ 탭 + 메시지). 모델 검증 오류는 `lint.format_issue` 4칸 줄 그대로. 칸 안 문자열은 `lint.core._escape`로 이스케이프한다.
- 종료 코드: `오류` 줄이나 수준 `오류`인 lint 줄이 있으면 1, `--check`에서 `갱신 필요`가 있으면 1, 아니면 0. `경고`는 영향 없음.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. PR 본문에 `Closes #21`, `Refs #7`. 릴리스와 `plugin.json` 버전 변경은 하지 않는다(생성 원본은 바꾸지 않는다).
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`.

## 설계와 다른 점·설계가 비워 둔 것 (이 계획이 정한다)

- **오류 모델의 기존 출력은 지우지 않는다.** 설계 8.1의 "이번에 만들지 않은 파일만 지운다"를 그대로 따르면, 모델에 오타 하나만 나도 그 버전의 뷰어가 사라진다. 오류 모델의 출력 경로는 "이번 실행이 아는 경로"로 쳐서 삭제 대상에서 뺀다. 오류 줄과 종료 코드 1이 갱신 안 됨을 알린다.
- **`--screen`을 주면 `index.html`도 건드리지 않는다.** 걸러진 목록으로 다시 쓰면 다른 화면이 목록에서 빠진다.
- **SS-23은 개정 이력의 마지막 행만 본다.** 앞 행은 SS-13이 부모 문서와 같음을 보장하므로, 모든 행을 보면 같은 위반이 버전마다 반복된다.
- **설정을 읽을 수 없으면** `오류\tscreen-spec.config.yaml\t<ctx.config_error>` 한 줄, 쓰기·삭제 없이 종료 코드 1.
- **`--format`**: 이슈 #21대로 `render --format <이름>`을 둔다. 값은 `argparse choices=sorted(render.BACKENDS)`, 기본 `html-viewer`.
- **검사 섹션 자리**: 패널 데이터에 `checks` 키를 빈 매핑 `{}`로 둔다. PR 3가 채운다. 속성 패널의 "검사" 섹션, 레이어 `⚠n` 배지, 왼쪽 검사 요약은 이 PR에서 그리지 않는다.

## Review Focus

1. **오류가 난 모델 버전의 기존 뷰어** — 모델을 고치다 오타를 내고 render하면, 오류 줄이 나오고 예전 HTML은 그대로 남아야 한다(`삭제` 줄 없음). Task 6에서 고정한다.
2. **`build/screens/`나 그 하위 폴더가 저장소 밖을 가리키는 심볼릭 링크** — 링크 너머에 아무것도 쓰거나 지우지 않고 `오류` 줄을 내야 한다. 링크인 HTML 파일 자체도 지우지 않는다. Task 6에서 고정한다.
3. **macOS 한글 경로 정규화** — `raw/`의 폴더 이름이 NFD로 체크아웃돼도 출력 경로는 NFC 하나이고, 두 번째 실행은 모두 `유지`, `삭제` 0줄이어야 한다. Task 6에서 NFD 폴더 이름 사례로 고정한다.
4. **`--screen`으로 한 화면만 그림** — 다른 화면의 HTML과 `index.html`은 바이트 그대로이고 `삭제` 줄이 없어야 한다. Task 6에서 고정한다.
5. **문구에 따옴표·꺾쇠가 든 속성 값** — `name`, `alt`, `asset`에 `"`, `'`, `<`가 있어도 속성 밖으로 새지 않아야 한다(`data-*`·`title` 속성 포함). Task 4의 이스케이프 테스트에 넣는다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `…/lint/specdoc.py` (수정) | `history_table()`, `history_items()`, `open_items()` 공개. lint와 렌더러가 같이 쓴다 |
| `…/lint/ss_history.py` (수정) | `_rows`가 `history_table` 사용, SS-23 |
| `…/render/__init__.py` (새) | `RENDERER_VERSION`, `DEFAULT_FORMAT`, `BACKENDS` |
| `…/render/source.py` (새) | 그릴 입력 수집(`ScreenInput`, `DocInfo`, `collect()`) |
| `…/render/visibility.py` (새) | 상태별 요소 노출 계산 |
| `…/render/panels.py` (새) | 패널 등록 목록(`Panel`, `PANELS`) |
| `…/render/data.py` (새) | 패널 데이터(`panel_data()`) |
| `…/render/elements.py` (새) | 요소 종류별 그리기 함수 등록, 상태별 와이어프레임 |
| `…/render/html_viewer.py` (새) | `html-viewer` 백엔드: 화면 뷰어, 목록 페이지, 이스케이프 |
| `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js` (새) | 뷰어 고정 자산 |
| `…/render_cmd.py` (새) | `render` 명령 실행(쓰기·유지·삭제·`--check`) |
| `…/cli.py` (수정) | `render` 하위 명령 |
| `tests/screen-spec/test_specdoc_history.py`, `test_lint_ss23.py`, `test_render_data.py`, `test_render_elements.py`, `test_render_html.py`, `test_render_cmd.py`, `test_renderer_version.py` (새) | 아래 Task 참고 |
| `tests/screen-spec/snapshots/elements/*.html` (새) | 요소 종류별 스냅샷 11개 |
| `tests/screen-spec/renderer-versions.txt` (새) | 렌더러 버전 고정 장치 |
| `plugins/screen-spec/docs/screen-model.md`, `install.md`, `storage-rules.md`, `README.md` (수정) | 문서 |

`…` = `plugins/screen-spec/scripts/screen_spec`. 경로 약어(lintcase와 같다): `MODEL_DIR` = `raw/sample/A-001_스플래시/`, `M2`·`DOC2` = 0.2 fixture 쌍, `with_v010()` = 예시 트리 위에 그 쌍을 얹는 edits.

---

### Task 1: 개정 이력 항목 나누기와 SS-23

**Files:**
- Modify: `…/lint/specdoc.py`, `…/lint/ss_history.py`
- Modify: `plugins/screen-spec/docs/storage-rules.md` §8 "개정 이력", §9 표(SS-22 아래에 SS-23 행)
- Test: `tests/screen-spec/test_specdoc_history.py`, `tests/screen-spec/test_lint_ss23.py`

**Interfaces:**
- Produces:
  - `specdoc.HistoryItem = NamedTuple(text: str, ids: tuple[str, ...])` — `ids`는 부호 붙은 토큰(`+logo`), 항목 안 순서, 중복 제거.
  - `specdoc.history_table(doc: SpecDoc) -> tuple[list[tuple[str, str, str, str]] | None, str | None]` — 지금 `ss_history._rows`의 본문을 옮긴 것. 반환·오류 문장 그대로.
  - `specdoc.history_items(content: str, changed: str) -> list[HistoryItem]` — `내용` 칸을 `<br>`, `<br/>`, `<br />`(대소문자 무관)로 나누고 앞뒤 공백을 뗀 빈 아닌 항목. 항목의 `ids`는 백틱 안 내용이 `[+~-][a-z][a-z0-9-]*(, [+~-][a-z][a-z0-9-]*)*`에 정확히 맞는 것들의 토큰. **`<br>`가 없으면** 항목 하나이고 `ids`는 `changed`(백틱을 뗀 `바뀐 ID` 칸)의 토큰 전체(`최초`·`없음`이면 빈 튜플).
  - `specdoc.open_items(doc: SpecDoc) -> list[str] | None` — "미확정 사항" 섹션의 맨 앞 `- `·`* ` 목록 항목(들여쓴 하위 줄은 그 항목에 붙임). 섹션이 없으면 None, 본문이 `없음`이면 `[]`.

- [ ] **Step 1: 실패하는 테스트를 쓴다** — `test_specdoc_history.py`

```python
def test_split_br_and_ids(self):
    items = specdoc.history_items("`+brand-area` 추가<br>`~logo, ~status-message` 속성<BR />문구만", "`+brand-area, ~logo, ~status-message`")
    self.assertEqual(items, [HistoryItem("`+brand-area` 추가", ("+brand-area",)),
                             HistoryItem("`~logo, ~status-message` 속성", ("~logo", "~status-message")),
                             HistoryItem("문구만", ())])

def test_no_br_takes_changed_ids(self):
    self.assertEqual(specdoc.history_items("첫 승인본", "`최초`"), [HistoryItem("첫 승인본", ())])
    self.assertEqual(specdoc.history_items("묶음", "`+a, ~b`"), [HistoryItem("묶음", ("+a", "~b"))])

def test_unsigned_ticks_are_not_ids(self):
    self.assertEqual(specdoc.history_items("`logo` 길이<br>x", "`~logo`")[0].ids, ())

def test_open_items(self):
    doc = specdoc.parse(FIXTURE_DOC2_TEXT)
    self.assertEqual(len(specdoc.open_items(doc)), 5)
    self.assertEqual(specdoc.open_items(specdoc.parse("---\na: 1\n---\n## 미확정 사항\n\n없음\n")), [])
```

`test_lint_ss23.py`(lintcase 사용, `with_v010` 위에 DOC2 마지막 행 `내용`만 바꾼다):
- `test_item_id_in_changed_passes`: 내용 `` `+brand-area` 묶음<br>`~logo` 속성 `` → `only(lint, "SS-23")` 빈 Counter.
- `test_item_id_not_in_changed`: 내용 `` `+brand-area` 묶음<br>`~header` 추가 `` → `{("SS-23", "오류", DOC2): 1}`, 메시지 `개정 이력 v0.1.0 행 항목 2의 ~header가 바뀐 ID에 없다`.
- `test_sign_must_match`: `` `-logo` `` (바뀐 ID에는 `~logo`) → SS-23 1건.
- `test_example_unchanged`: 예시 트리 lint 결과 == `BASE_OUT`.

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_specdoc_history.py' -v` 와 `-p 'test_lint_ss23.py'`
Expected: FAIL — `history_items` 없음, SS-23 줄 없음.

- [ ] **Step 3: 구현한다**

`history_table`로 `_rows` 본문을 옮기고 `_rows`는 이를 부른다. SS-23은 `ss_history._doc`에서 마지막 행에만 돈다: `바뀐 ID` 칸이 `_CHANGED`에 맞을 때만, 칸의 토큰 집합에 없는 항목 토큰마다 `Issue("SS-23", ERROR, rel, f"개정 이력 {버전} 행 항목 {n}의 {token}이 바뀐 ID에 없다")`(`n`은 1부터). storage-rules §8 "개정 이력"에 쓰는 법(`<br>`로 항목 나누기, 항목 안 백틱 토큰, `<br>` 없는 행의 뜻), §9에 SS-23 행(근거 §8)을 더한다.

- [ ] **Step 4: 실행해 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 전부 OK(기존 574개 포함).

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/lint plugins/screen-spec/docs/storage-rules.md tests/screen-spec/test_specdoc_history.py tests/screen-spec/test_lint_ss23.py
git commit -m "feat: 개정 이력 항목 나누기와 SS-23"
```

---

### Task 2: 렌더 입력 수집과 노출 계산

**Files:**
- Create: `…/render/__init__.py`, `…/render/source.py`, `…/render/visibility.py`
- Test: `tests/screen-spec/test_render_data.py` (Task 3이 이어 쓴다)

**Interfaces:**
- Consumes: `lint.core.build_context(root, base=None)`, `lint.screens.scan(ctx)`, `lint.ss_model.check`, `lint.ss_refs.check`, `lint.specdoc.load_doc/history_table/history_items/open_items`, `model.normal.normalize`.
- Produces:
  - `render.RENDERER_VERSION = "0.1.0"`, `render.DEFAULT_FORMAT = "html-viewer"`, `render.BACKENDS: dict[str, Backend]`(Task 4가 채운다).
  - `source.DocInfo(history: list[HistoryRow] | None, open_items: list[str] | None, error: str | None)`; `source.HistoryRow(version: str, date: str, items: list[HistoryItem], changed: tuple[str, ...])`.
  - `source.ScreenInput(app, screen_id, screen_name, version: tuple[int,int,int], model_rel: str, doc_rel: str | None, schema_version: str, norm: Normalized, states: list[dict], doc: DocInfo)` — `states`는 모델 순서 상태 목록(정규화의 `states`는 dict라 순서를 따로 둔다).
  - `source.collect(ctx, screen_ids: list[str] | None) -> Collected(inputs: list[ScreenInput], issues: list[Issue], failed: list[str], warnings: list[tuple[str, str]])` — `failed`는 검증 오류로 그리지 않은 모델 rel, `warnings`는 `(경로, 메시지)`. 입력은 `(앱, 화면ID, 버전)` 순.
  - `visibility.compute(norm, state_ids: list[str]) -> dict[str, dict[str, str]]` — `상태 ID → 요소 ID → "shown" | "hidden" | "unspecified"`.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```python
def test_collect_fixture_tree(self):       # make_repo(with_v010())
    col = source.collect(build_context(root, None), None)
    self.assertEqual([i.model_rel for i in col.inputs], [MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml", M2])
    self.assertEqual((col.issues, col.failed, col.warnings), ([], [], []))
    self.assertEqual(col.inputs[1].doc.history[-1].version, "v0.1.0")

def test_only_model_rules_block(self):     # 예시 트리에는 SS-20 경고 2건이 있다
    self.assertEqual(col.issues, [])       # SS-09·SS-10·SS-22만 모은다

def test_invalid_model_skipped(self):      # fixture02("kind: offline", "kind: nope")
    self.assertEqual(col.failed, [M2]); self.assertTrue(all(i.rule in ("SS-09","SS-10","SS-22") for i in col.issues))

def test_missing_doc_warns(self):          # DOC2 삭제
    self.assertEqual(col.warnings, [(DOC2, "기획 문서를 읽을 수 없어 이력과 미확정 사항을 비우고 그렸다: 파일이 없다")])
    self.assertIsNone(col.inputs[1].doc.history)

def test_visibility_fixture(self):
    vis = visibility.compute(normalize(M2_MODEL), ["default","loading","check-failed","offline"])
    self.assertEqual(vis["default"]["retry-button"], "hidden")
    self.assertEqual(vis["offline"]["retry-button"], "shown")
    self.assertEqual(vis["default"]["brand-area"], "shown")      # 컨테이너: 자식 합집합
    self.assertEqual(vis["default"]["feedback-area"], "hidden")

def test_visibility_unspecified(self):
    # visible_in 없는 잎 → 모든 상태 unspecified. 그 잎을 품은 visible_in 없는 컨테이너도 unspecified.
    # visible_in [a]인 컨테이너 안의 visible_in 없는 잎 → a에서 unspecified, 그 밖에서 hidden.
    # 0.1 모델(normalize 결과)은 모든 요소가 모든 상태에서 unspecified.
```

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -v`
Expected: FAIL — `screen_spec.render` 없음.

- [ ] **Step 3: 구현한다**

`collect`: `ctx.config is None`이면 호출 쪽(Task 6)이 막으므로 여기서는 가정하지 않는다. 화면 폴더마다 버전 순으로 모델 rel을 돌며 `ss_model.check(ctx)`·`ss_refs.check(ctx)` 결과 중 경로가 그 rel이고 규칙이 SS-09·SS-10·SS-22인 Issue를 모은다(두 check를 한 번만 돌려 rel별로 나눈다). 수준 `오류`가 하나라도 있으면 `failed`. 아니면 `normalize`. 기획 문서는 같은 버전의 `md`; 없거나 `load_doc` 오류·`history_table` 오류면 `warnings`에 위 메시지(이유: 파일 없음은 `파일이 없다`, 그 밖은 오류 문장 그대로)를 넣고 `history`·`open_items`를 None으로 둔다. `visibility.compute`는 설계 5.3 규칙: 자기 `visible_in` → 그 집합; 없으면 잎은 "가장 가까운 `visible_in` 조상 집합 안에서 unspecified, 밖에서 hidden(조상이 없으면 모든 상태 unspecified)"; `visible_in` 없는 컨테이너·`list`의 `item` 부모는 자식 결과의 합(하나라도 unspecified면 unspecified, 하나라도 shown이면 shown, 아니면 hidden). 자식부터 계산하도록 `siblings`를 뒤에서 돈다.

- [ ] **Step 4: 실행해 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -v`
Expected: PASS

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render tests/screen-spec/test_render_data.py
git commit -m "feat: 렌더 입력 수집과 상태별 노출 계산"
```

---

### Task 3: 패널 등록 목록과 패널 데이터

**Files:**
- Create: `…/render/panels.py`, `…/render/data.py`
- Test: `tests/screen-spec/test_render_data.py`(이어서)

**Interfaces:**
- Consumes: `ScreenInput`, `visibility.compute`.
- Produces:
  - `panels.Panel(id: str, slot: str, title: str, build: Callable[[ScreenInput, dict], object])` — `slot`은 `"mode"`·`"left"`·`"center-bottom"`·`"right-tab"` 중 하나. `build(inp, vis)`가 그 패널의 데이터 키 값을 낸다.
  - `panels.PANELS: list[Panel]` — 이 PR 등록 순서: `inspect`(mode, "검사"), `layers`(left, "레이어"), `states`(left, "상태 전이"), `props`(right-tab, "속성"), `history`(right-tab, "이력"). `center-bottom`은 비어 있다. #9·#10은 이 목록에 더한다.
  - `data.panel_data(inp: ScreenInput) -> dict` — 최상위 키: `screen`, `default_state`, `visibility`, `checks`(`{}`), 그리고 `PANELS`의 `id`마다 하나. 키 이름은 한번 정하면 바꾸지 않는다.
  - 키별 최소 내용(세부 구조는 빌더 몫, 아래 필드는 Task 5 JS가 읽는다):
    - `screen`: `id`, `name`, `title`, `app`, `version`(문자열), `parent_version`(같은 폴더의 바로 아래 버전 | null), `schema_version`, `source`(모델 rel), `entry`, `next`(`when`, `to`, `transition`|null), `counts`(`elements`, `states`, `open`).
    - `layers`: `[{id, parent, depth, name, type, has_children}]` 깊이 우선 모델 순서.
    - `states`: `[{id, kind, description, transitions:[{when, to, by}]}]` 모델 순서.
    - `props`: `{요소ID: {name, type, legacy_type, parent, visible_in, a11y, props, layout, scroll, description, actions:[{state, when, to}], history:[버전], open:[항목 문자열]}}`. `actions`는 `by`가 그 요소인 전이. `history`는 개정 이력 행 중 `changed`에 그 ID(부호 무관)가 있는 버전. `open`은 백틱으로 감싼 그 ID가 든 미확정 항목.
    - `history`: `{rows:[{version, date, kind:"생성"|"수정", bump:"patch"|"minor"|"major"|null, items:[{text, ids}], changed}], error}` 최신순. `bump`은 바로 앞 행 버전과 숫자로 비교(첫 행 null). `error`는 `DocInfo.error`.
    - `visibility`: `visibility.compute` 결과.
    - `default_state`: `kind: default`인 상태 ID.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```python
def test_top_keys(self):
    d = data.panel_data(fixture_input())
    self.assertEqual(sorted(d), ["checks","default_state","history","inspect","layers","props","screen","states","visibility"])
    self.assertEqual(d["checks"], {}); self.assertEqual(d["default_state"], "default")

def test_layers_order(self):
    self.assertEqual([(l["id"], l["depth"]) for l in d["layers"]],
                     [("brand-area",0),("logo",1),("feedback-area",0),("status-message",1),("retry-button",1)])

def test_actions_and_history(self):
    self.assertEqual(d["props"]["retry-button"]["actions"],
                     [{"state":"check-failed","when":"탭","to":"loading"},{"state":"offline","when":"탭","to":"loading"}])
    self.assertEqual(d["props"]["retry-button"]["history"], ["v0.1.0"])
    self.assertEqual([r["version"] for r in d["history"]["rows"]], ["v0.1.0","v0.0.1"])
    self.assertEqual([r["bump"] for r in d["history"]["rows"]], ["minor", None])

def test_screen_props(self):
    self.assertEqual(d["screen"]["parent_version"], "v0.0.1")
    self.assertEqual(d["screen"]["next"][0]["transition"], "replace")
    self.assertEqual(d["screen"]["counts"], {"elements":5,"states":4,"open":5})

def test_panel_registry(self):
    self.assertEqual([(p.id, p.slot) for p in panels.PANELS],
                     [("inspect","mode"),("layers","left"),("states","left"),("props","right-tab"),("history","right-tab")])

def test_json_stable(self):  # 같은 입력 두 번 → json.dumps(sort_keys=True) 같음
```

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_data.py' -v`
Expected: FAIL — `render.data` 없음.

- [ ] **Step 3: `panels.py`, `data.panel_data(inp) -> dict`를 구현한다**

`panel_data`는 `PANELS`를 돌며 `build`를 부르고 공통 키를 더한다. 값에 `set`·`tuple`을 넣지 않는다(JSON은 목록).

- [ ] **Step 4: 실행해 통과를 확인한다** — 같은 명령, PASS.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render tests/screen-spec/test_render_data.py
git commit -m "feat: 뷰어 패널 등록 목록과 패널 데이터"
```

---

### Task 4: 요소 그리기 함수와 html-viewer 백엔드

**Files:**
- Create: `…/render/elements.py`, `…/render/html_viewer.py`
- Create: `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js`(이 Task에서는 빈 뼈대: Task 5가 채운다)
- Create: `tests/screen-spec/snapshots/elements/{container,text,button,link,input,image,list,loading,icon,custom,legacy}.html`
- Test: `tests/screen-spec/test_render_elements.py`, `tests/screen-spec/test_render_html.py`

**Interfaces:**
- Consumes: `ScreenInput`, `data.panel_data`, `visibility.compute`.
- Produces:
  - `elements.DRAWERS: dict[str, Callable[[dict, Draw], str]]`, 데코레이터 `elements.drawer(type_name)`. 키는 `model.schema.ELEMENT_TYPES` 전부 + `"legacy"`(테스트가 맞춰 본다).
  - `elements.Draw(state: str, vis: dict[str, str], norm: Normalized, children: Callable[[str], str])` — `children(el_id)`가 자식 마크업을 이어 붙여 준다.
  - `elements.wireframe(norm, state: str, vis: dict) -> str` — 최상위부터 모델 순서로 그린다. 요소마다 바깥 래퍼 `<div class="ss-el ss-<type> is-<shown|hidden|unspecified>" data-el="<id>">…</div>`. 숨은 요소도 마크업에 넣는다(JS가 클래스로 보이고 숨긴다).
  - 문구 값 선택: 문자열이면 그대로, 매핑이면 그 상태 키 값, 없으면 빈 칸 표시 `<span class="ss-missing">문구 없음</span>`.
  - `html_viewer.esc(s) -> str`, `html_viewer.json_script(value) -> str`(Global Constraints 규칙).
  - `html_viewer.render_screen(inp: ScreenInput) -> str` — 전체 HTML 문서.
  - `html_viewer.render_index(entries: list[IndexEntry]) -> str`; `IndexEntry(app, screen_id, screen_name, version: str, href: str | None, current: bool)`(`href`가 None이면 "그리지 못함").
  - `render.BACKENDS = {"html-viewer": Backend(name="html-viewer", suffix=".html", screen=render_screen, index=render_index)}`.
- 문서 뼈대(순서 고정): `<!DOCTYPE html>`, `<html lang="ko">`, `<head>`(meta charset, meta viewport, meta 세 개, `<title>`= `<화면ID> <화면이름> <버전>`, `<style>`+viewer.css), `<body class="device-phone">`: 상단 막대, 왼쪽(`data-slot="left"` 안에 레이어·상태 전이도), 가운데(상태 탭, `<div class="ss-frame">` 안에 상태마다 `<section class="ss-wire" data-state="<id>" hidden>`, 확대 막대, `<div data-slot="center-bottom"></div>`), 오른쪽(`data-slot="right-tab"` 탭 [속성 | 이력]), `json_script(panel_data)`, `<script>`+viewer.js. 상태 전이도는 Python이 SVG로 그린다: 상태를 모델 순서로 위에서 아래로 한 칸씩, 전이마다 화살표 하나(`by`가 있으면 실선, 없으면 점선), 화면 밖 대상(`next`·`back`·`external`·화면 ID)은 맨 아래 한 줄.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`test_render_elements.py`:
```python
def test_drawers_cover_types(self):
    self.assertEqual(set(elements.DRAWERS), set(ELEMENT_TYPES) | {"legacy"})

def test_snapshot_per_type(self):
    for t in sorted(elements.DRAWERS):
        with self.subTest(type=t):
            got = elements.wireframe(*minimal(t))     # 종류 하나만 든 최소 모델, 상태 default
            self.assertSnapshot(f"elements/{t}.html", got)
```
`minimal(t)`: 상태 `default` 하나, 요소 하나(5.4 표의 `props` 키를 모두 채움). `container`는 자식 `text` 하나, `list`는 `item`이 `text`, `custom`은 `html: "<b>x</b>"`, `legacy`는 0.1 모델에 `type: lottie`. `assertSnapshot`은 `SCREEN_SPEC_UPDATE_SNAPSHOTS=1`이면 파일을 쓰고 `skipTest`, 아니면 바이트 비교.

`test_render_html.py`(입력은 `with_v010()` 트리의 `M2`):
```python
def test_meta_and_shape(self):
    out = html_viewer.render_screen(inp)
    self.assertTrue(out.startswith("<!DOCTYPE html>\n")); self.assertTrue(out.endswith("</html>\n"))
    self.assertIn(f'<meta name="screen-spec-renderer" content="{RENDERER_VERSION}">', out)
    self.assertIn('<meta name="screen-spec-schema" content="0.2">', out)
    self.assertIn(f'<meta name="screen-spec-source" content="{M2}">', out)
    self.assertEqual(out.count('class="ss-wire"'), 4); self.assertNotIn("\r", out)

def test_same_bytes_twice(self): self.assertEqual(render_screen(inp), render_screen(collect_again()))

def test_no_external_refs(self):
    for pat in (r'(?i)\b(src|href)\s*=\s*["\']?\s*(https?:|//)', r'(?i)url\(\s*["\']?\s*(https?:|//)',
                r'(?i)@import', r'(?i)<link\b', r'fetch\(', r'XMLHttpRequest', r'localStorage'):
        self.assertIsNone(re.search(pat, out), pat)

def test_escape(self):
    # 문구 "</script><script>alert(1)</script> x", name '"><img src=x onerror=1>', alt "a'b<c",
    # custom.html "<script>alert(2)</script>" 인 모델
    self.assertEqual(out.count("<script"), 2)                 # ss-data JSON + viewer.js
    self.assertNotIn("<img src=x", out); self.assertNotIn(" ", out)
    self.assertIn('<iframe sandbox="" srcdoc="&lt;script&gt;alert(2)&lt;/script&gt;"', out)
    self.assertEqual(json.loads(extract_ss_data(out))["props"]["msg"]["props"]["text"], "</script><script>alert(1)</script> x")

def test_index(self):
    out = html_viewer.render_index([IndexEntry("sample","A-001","스플래시","v0.1.0","sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html",True),
                                    IndexEntry("sample","A-001","스플래시","v0.0.1",None,False)])
    self.assertIn('href="sample/A-001_%EC%8A%A4…"', out)    # 상대 경로, urllib.parse.quote(safe="/")
    self.assertIn("그리지 못함", out); self.assertIn("현행", out)
```

(버전 고정 장치는 자산이 완성되는 Task 5에서 만든다. 여기서 만들면 Task 5가 해시를 바로 바꾼다.)

- 상단 막대 내용(설계 7.3): 화면 ID·이름, 앱, 모드 탭("검사"만 활성, "비교"는 `disabled`), 버전, ID 핀 토글, 숨은 요소 보기 토글, 기기 보기 `<select>`, `renderer <버전> · schema <버전>`.

Task 5로 옮긴 `test_renderer_version.py` 설명: `test_generated_version.py`와 같은 구조. 원본 목록 `renderer_sources()` = `scripts/screen_spec/render/*.py`, `renderer/assets/*`, `scripts/screen_spec/model/normal.py`, `scripts/screen_spec/model/migrate.py`, `scripts/screen_spec/lint/specdoc.py`(정렬). 해시는 경로+`\0`+내용(CRLF→LF)+`\0`의 sha256. 테스트: 원본이 있다, 마지막 줄 == `(RENDERER_VERSION, 해시)`, 버전마다 해시 하나·늘어나는 순서. 실패 메시지는 "`RENDERER_VERSION`을 올리고 `<새 버전> <해시>`를 더한다".

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_*.py' -v`
Expected: FAIL — `render.elements` 없음.

- [ ] **Step 3: 구현한다**

그리기 함수는 저충실도 회색 상자(설계 11). `image`는 `asset` 이름과 `animation.kind`를 적은 자리표시 상자(이미지를 불러오지 않는다), `loading`은 `indicator` 이름, `icon`은 `name`, `input`은 `placeholder`·`input_kind`, `button`·`link`는 그 상태가 `disabled_in`에 있으면 `is-disabled` 클래스, `list`는 `item`을 3번 반복해 그리되 두·세 번째는 `aria-hidden="true"` `data-el` 없는 사본, `legacy`는 `legacy_type` 이름을 적은 회색 상자. 모든 텍스트·속성 값은 `esc`. 속성 라벨(한국어)은 `html_viewer`의 `PROP_LABELS` 표(키 → 라벨)에 둔다. 스냅샷은 `SCREEN_SPEC_UPDATE_SNAPSHOTS=1`로 만든 뒤 눈으로 확인하고 커밋한다. 

- [ ] **Step 4: 실행해 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 전부 OK.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render plugins/screen-spec/renderer tests/screen-spec/snapshots tests/screen-spec/test_render_elements.py tests/screen-spec/test_render_html.py
git commit -m "feat: 요소 그리기 함수와 html-viewer 백엔드"
```

---

### Task 5: 뷰어 상호작용 자산 (CSS·JS)

**Files:**
- Modify: `plugins/screen-spec/renderer/assets/viewer.css`, `viewer.js`
- Create: `tests/screen-spec/renderer-versions.txt`(설명 주석 두 줄 + `0.1.0 <해시>`). 이 PR이 머지되기 전에 렌더러 원본을 다시 고치면 이 줄의 해시를 고친다. 머지 뒤에는 지난 줄을 고치지 않고 버전을 올려 줄을 더한다
- Test: `tests/screen-spec/test_render_html.py`(이어서), `tests/screen-spec/test_renderer_version.py`

**Interfaces:**
- Consumes: Task 4 마크업 훅(`data-el`, `data-state`, `data-slot`, `.ss-wire`, `.is-hidden`, `.is-unspecified`, `#ss-data`)과 Task 3 패널 데이터 키.
- Produces: 설계 7.4 동작 전부. JS는 `#ss-data`를 `JSON.parse`로 읽고, 마크업을 새로 만들지 않고 `hidden`·클래스·`textContent`만 바꾼다(속성 패널·이력 패널 내용은 `textContent`로 채운다. `innerHTML` 금지).
  - 선택: `[data-el]` 클릭, 레이어 줄, 이력 ID 칩 → 같은 요소 선택(`.is-selected`), 레이어 줄로 `scrollIntoView({block:"nearest"})`. 빈 캔버스·`Esc` → 화면 선택(속성 패널이 화면 속성).
  - 강조: 레이어 줄·요소 `mouseenter` → 양쪽 `.is-hover`.
  - 확대: `−`, `+`, 맞춤, 100% 버튼, `⌘/Ctrl+휠`, `⌘/Ctrl + =/-/0`. 범위 25~400%, `transform: scale()`.
  - `↑`/`↓`: 현재 상태에서 보이는 레이어 줄 사이 이동.
  - 상태 전환: 탭, 상태 전이도 노드, `location.hash`. 해시가 없거나 모르는 값이면 `default_state`. `hashchange`를 듣는다. localStorage는 쓰지 않는다.
  - 기기 보기 선택: `device-phone`(기본), `device-small`, `device-tablet`, `font-200`, `dark` 중 하나를 `<body>` 클래스로.
  - ID 핀 토글: 와이어프레임 위에 요소 ID 표시(`body.show-ids`). 숨은 요소 보기: `body.show-hidden`이면 `.is-hidden`을 흐리게 보인다.
  - 오른쪽 탭 [속성 | 이력], 요소 이력 "전체 보기" → 이력 탭. 선택된 요소의 ID가 든 이력 항목 `.is-related`.

- [ ] **Step 1: 실패하는 정적 테스트를 쓴다**

```python
def test_js_contract(self):
    js = (PLUGIN / "renderer/assets/viewer.js").read_text(encoding="utf-8")
    for needle in ('getElementById("ss-data")', "hashchange", "scrollIntoView", "default_state"):
        self.assertIn(needle, js)
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "localStorage", "fetch("):
        self.assertNotIn(banned, js)

def test_css_has_device_classes(self):
    css = (PLUGIN / "renderer/assets/viewer.css").read_text(encoding="utf-8")
    for cls in (".device-phone", ".device-small", ".device-tablet", ".font-200", ".dark", ".show-hidden", ".show-ids", ".is-unspecified"):
        self.assertIn(cls, css)
```

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v`
Expected: FAIL — 뼈대 자산에 계약 문자열 없음.

- [ ] **Step 3: 자산을 쓴다**

`is-unspecified` 요소는 점선 테두리와 "노출 미지정" 표시(CSS `::after`). 다크는 색 반전 수준이면 된다.

- [ ] **Step 4: 실행하고 브라우저로 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec` → 전부 OK(`renderer-versions.txt`를 만든 뒤).
Run: `make_repo(with_v010())` 트리에서 Task 6 전이면 `python3 -c` 로 `render_screen` 결과를 스크래치 폴더에 써서 `file://`로 연다. 확인 항목: 선택 연동(요소·레이어·이력 칩), 강조, 확대 4가지 방법과 범위, `↑`/`↓`, 해시 `#check-failed` 직접 열기와 모르는 해시, 기기 보기 5종, 숨은 요소 보기, 이력 탭·전체 보기. 개발자 도구 네트워크 탭 요청 0건.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/renderer tests/screen-spec/renderer-versions.txt tests/screen-spec/test_render_html.py tests/screen-spec/test_renderer_version.py
git commit -m "feat: 화면 뷰어 상호작용 자산"
```

---

### Task 6: `screen-spec render` 명령

**Files:**
- Create: `…/render_cmd.py`
- Modify: `…/cli.py`(하위 명령과 모듈 독스트링)
- Test: `tests/screen-spec/test_render_cmd.py`

**Interfaces:**
- Consumes: `source.collect`, `render.BACKENDS`, `fsutil.bad_parent`, `fsutil.replace_write`, `lint.format_issue`, `lint.core._escape`.
- Produces:
  - `render_cmd.run(root: Path, screen_ids: list[str] | None, check: bool, fmt: str) -> tuple[list[str], int]` — (출력 줄, 종료 코드).
  - CLI: `screen-spec render [--root <경로>] [--screen <화면ID>]... [--check] [--format <이름>]`. `--root`가 폴더가 아니면 lint와 같은 `오류` 줄과 1.
- 동작(설계 8.1 + 이 계획의 "다른 점"):
  1. `build_context(root, None)`. `ctx.config is None`이면 설정 오류 한 줄, 1.
  2. `--screen` 값 중 `screens.scan`에 없는 ID마다 `오류\t--screen\t<ID>는 raw/에 없는 화면 ID다`.
  3. `collect`. 검증 Issue는 `format_issue` 줄로, 경고는 `경고\t<경로>\t<메시지>`로 낸다.
  4. 입력마다 백엔드 `screen()`으로 바이트(UTF-8)를 만든다. 대상 rel마다 `bad_parent(root, rel)`이 있거나 대상이 심볼릭 링크면 `오류\t<rel>\t<조각>: <이유>. 쓰지 않았다`. 내용이 같으면 `유지`, 없으면 `생성`, 다르면 `갱신`(`--check`면 생성·갱신 대신 `갱신 필요`, 쓰지 않음).
  5. `--screen`이 없을 때만: `index.html`(현행 = 위키 `wiki/sources/<기획 문서 stem>.md` 프론트매터 `status: current`, 읽을 수 없으면 현행 표시 없음)을 같은 규칙으로 쓰고, 삭제 단계를 돈다. 삭제: `build/screens/`가 `bad_parent` 문제 없이 폴더일 때만 `os.walk(followlinks=False)`로 `.html` 일반 파일(링크 제외)을 찾아, 앞 1024바이트에 `<meta name="screen-spec-renderer"`가 있고 NFC 경로가 "이번 실행이 아는 경로"(그린 것 + `failed` 모델의 대상 + index)에 없으면 `삭제`(`--check`면 `갱신 필요`). 빈 폴더는 지우지 않는다.
  6. 줄 순서: 검증·경고 줄 → 파일 줄(경로 정렬). 종료 코드는 Global Constraints.

- [ ] **Step 1: 실패하는 테스트를 쓴다** — 모두 `make_repo(with_v010())` 트리, CLI는 `lintcase.CLI + ["render", "--root", root]`.

```python
def test_create_then_keep(self):
    out1, code1 = run(); self.assertEqual(code1, 0)
    self.assertEqual(sorted(l.split("\t")[:2] for l in out1 if l.startswith("생성")),
                     [["생성","build/screens/index.html"],
                      ["생성", "build/screens/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.html"],
                      ["생성", "build/screens/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html"]])
    out2, _ = run(); self.assertTrue(all(l.startswith("유지\t") for l in out2 if not l.startswith("SS-")))

def test_delete_only_own_files(self):   # meta 있는 옛 파일 + meta 없는 사람 파일을 build/screens에 둔다
    # 옛 파일 → "삭제", 사람 파일 → 남음
def test_check_mode(self):              # 첫 실행 --check → "갱신 필요" 3줄, 코드 1, build/screens 없음. 그린 뒤 --check → 코드 0
def test_invalid_model_keeps_old_output(self):  # 그린 뒤 M2 kind 오타 → SS-09/10 줄, 코드 1, v0.1.0.html 그대로, "삭제" 없음
def test_symlinked_build_refused(self): # build/screens → 저장소 밖 임시 폴더 링크 → "오류" 줄, 코드 1, 링크 대상 폴더 비어 있음
def test_screen_filter(self):           # 다른 화면 B 하나를 더 둔 트리(H-001 등록·폴더)에서 전체 그린 뒤 --screen A-001 → B html·index 바이트 그대로, "삭제" 없음
def test_unknown_screen(self):          # --screen Z-999 → "오류\t--screen\tZ-999는 raw/에 없는 화면 ID다", 코드 1
def test_missing_config(self):          # 설정 삭제 → "오류\tscreen-spec.config.yaml\t…", 코드 1, 아무것도 안 씀
def test_missing_doc_warns(self):       # DOC2 삭제 → "경고" 줄, v0.1.0.html 생성, 코드 0(경고는 종료 코드에 안 센다)
def test_nfd_folder(self):              # 화면 폴더 이름을 NFD로 바꾼 트리(git precomposeunicode=false) → 경로 NFC, 두 번째 실행 삭제 0
def test_deterministic_across_cwd_and_seed(self):
    a = cli(cwd=tmp1, env={"PYTHONHASHSEED": "0"}); b = cli(cwd=tmp2, env={"PYTHONHASHSEED": "4242"})  # 같은 트리 두 복사본
    self.assertEqual(read_tree_bytes(root1/"build/screens"), read_tree_bytes(root2/"build/screens"))
def test_examples_render(self):         # 예시 트리만(0.1) → 코드 0, 0.0.1 html 생성
def test_format_option(self):           # --format html-viewer 코드 0, --format nope → argparse 종료 코드 2
```

- [ ] **Step 2: 실행해 실패를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_cmd.py' -v`
Expected: FAIL — `invalid choice: 'render'`.

- [ ] **Step 3: `render_cmd.run`과 CLI 하위 명령을 구현한다**

CLI는 `sys.stdout.reconfigure(errors="backslashreplace")` 후 줄을 출력한다(lint와 같다). 경로 비교는 모두 `unicodedata.normalize("NFC", …)` 뒤에 한다.

- [ ] **Step 4: 실행해 통과를 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 전부 OK.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec/render_cmd.py plugins/screen-spec/scripts/screen_spec/cli.py tests/screen-spec/test_render_cmd.py
git commit -m "feat: screen-spec render 명령"
```

---

### Task 7: 문서

**Files:**
- Modify: `plugins/screen-spec/docs/screen-model.md` — "요소 종류 더하기"의 마지막 문단을 렌더러 단계로 바꾼다(설계 8.3의 2~5: `render/elements.py`에 `@drawer`, `html_viewer.PROP_LABELS`, DS 규칙(PR 3 이후), 스냅샷 `tests/screen-spec/snapshots/elements/<종류>.html`, `RENDERER_VERSION`과 `renderer-versions.txt`). 새 절 "출력 형식 더하기"(설계 8.4: 패널 데이터 → 백엔드, `render.BACKENDS`에 등록, `--format`). 새 절 "패널 더하기"(설계 7.6: `panels.PANELS`, 슬롯 4종, 데이터 키는 더하기만).
- Modify: `plugins/screen-spec/docs/install.md` — "검사" 앞에 `## 화면 뷰어 (render)` 절: 명령 형식, 출력 경로, 출력 줄 종류, 쓰기·삭제 규칙(오류 모델 출력 보존, `--screen`은 삭제·목록 생략), `--check`(`build.commit: true` CI용), 종료 코드, 브라우저·아티팩트로 여는 법(해시로 상태 열기).
- Modify: `plugins/screen-spec/docs/storage-rules.md` §5 "스키마와 렌더러 버전": `renderer_version`이 출력의 `screen-spec-renderer` meta에 적힌다는 문장.
- Modify: `plugins/screen-spec/scripts/screen_spec/cli.py` 독스트링(Task 6에서 안 했으면).
- Modify: `README.md` 문서 목록 — `install.md` 항목 설명에 render를 더한다(새 문서는 없다).
- Test: `tests/screen-spec/test_docs_model.py`(있는 테스트가 계속 통과), `test_no_reference_strings.py`

- [ ] **Step 1: 문서를 고친다** — 위 목록.
- [ ] **Step 2: 확인한다**

Run: `python3 -m unittest discover -s tests/screen-spec` → 전부 OK.
Run: `grep -n "render" plugins/screen-spec/docs/install.md | head` → 새 절이 보인다.

- [ ] **Step 3: 커밋**

```bash
git add plugins/screen-spec/docs README.md plugins/screen-spec/scripts/screen_spec/cli.py
git commit -m "docs: render 명령과 렌더러 확장 방법"
```

---

## PR 본문에 적을 것

- `Closes #21`, `Refs #7`.
- 완료 조건 대조(이슈 #21의 다섯 줄)와 테스트 수.
- 브라우저 확인 항목(Task 5 Step 4)과 결과.
- "설계와 다른 점" 섹션 그대로.
- 남겨 둔 지적(리뷰에서 넘긴 것).
