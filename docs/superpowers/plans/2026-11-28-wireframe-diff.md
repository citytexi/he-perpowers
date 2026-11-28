# 와이어프레임 as-is / to-be 비교 Implementation Plan (#9)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 같은 화면의 두 화면 모델 버전을 결정적으로 비교해 변경과 그 이유(개정 이력)를 JSON·뷰어 비교 모드·비교 전용 HTML로 낸다.

**Architecture:** 비교 코어 `model/diff.py`가 정규화 모델 두 개와 개정 이력 행에서 JSON 값을 만든다. `render`는 각 버전을 직전 버전과 비교해 뷰어 `compare` 패널(모드 탭)로 넣고, 새 명령 `screen-spec diff`는 임의 두 버전의 `.diff.json`·`.diff.html`을 만든다. 마크업은 Python, 상호작용은 `viewer.js`.

**Tech Stack:** Python 3.10+ 표준 라이브러리(동봉 PyYAML), unittest, 정적 HTML/CSS/JS.

**Spec:** `docs/superpowers/specs/2026-11-28-wireframe-diff-design.md` (모든 태스크가 함께 읽는다. 절 번호는 이 문서의 것)

## Global Constraints

- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec` (CI: Python 3.10, 3.13). 외부 패키지 없음.
- 같은 입력이면 출력 바이트가 같다. `set`·`dict` 순회 결과를 출력 순서에 쓰지 않는다.
- 값 비교는 `model/compare.same`. `==`로 모델 값을 비교하지 않는다.
- 출력 줄: 한 줄에 하나, 탭 구분, 첫 칸이 종류(`생성`·`갱신`·`유지`·`갱신 필요`·`오류`·`경고`·`참고`). 수준 문자열은 `scripts/screen_spec/levels.py`.
- 뷰어·비교 페이지는 외부 자원을 불러오지 않는다(`html_viewer.CSP`). `custom` HTML은 빈 `sandbox` iframe `srcdoc`에만.
- 기존 패널 키(`layers`, `states`, `checks`, `props`, `history`, `inspect`, `screen`, `default_state`, `visibility`)의 이름·값 모양은 바꾸지 않는다. 기존 lint 결과를 바꾸지 않는다.
- 렌더러 버전: 이 PR에서 `RENDERER_VERSION = "0.3.0"`. 렌더러 원본을 처음 고치는 태스크가 `tests/screen-spec/renderer-versions.txt` 끝에 `0.3.0 <digest>` 줄을 더하고, 뒤 태스크는 **그 마지막 줄의 digest만** 새 값으로 바꾼다(0.3.0은 아직 배포 전이다). `0.2.1` 이하 줄은 고치지 않는다. digest는 `test_renderer_version.py`의 실패 메시지가 알려 준다.
- 커밋: Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. 푸시·PR은 사용자 요청 때만.

## Review Focus

1. YAML 앵커·별칭으로 같은 요소 dict가 여러 자리에 있는 모델 → `normalize`가 처음 자리만 쓰므로 비교도 끝나고 예외 없이 결과를 낸다(Task 1 `test_aliased_elements`).
2. 개정 이력 행의 버전 칸이 `vX.Y.Z` 형식이 아닌 행 → 범위 판정에서 건너뛰고 예외 없음(Task 2 `test_malformed_history_version`).
3. 직전 버전 모델이 검증 오류(그려지지 않음) → 지금 버전 뷰어는 그려지고 비교 탭만 비활성, 이유가 `title`에(Task 4 `test_parent_failed_disables_compare`).
4. NFD로 저장된 한글 화면 폴더 이름 → `diff` 산출물 경로는 NFC이고 `render`의 정리가 지우지 않는다(Task 3 `test_nfd_folder_output_nfc`).
5. `type`이 `custom`에서 다른 종류로 바뀐 요소 → `custom_content: false`, `props`에 `type`(Task 2 `test_custom_type_changed`).

---

## 파일 구조

| 파일 | 역할 |
|---|---|
| Create `plugins/screen-spec/scripts/screen_spec/model/diff.py` | 비교 코어(5절·6절). 파일 I/O 없음 |
| Create `plugins/screen-spec/scripts/screen_spec/diff_cmd.py` | `screen-spec diff` 명령(8절) |
| Create `plugins/screen-spec/scripts/screen_spec/outfile.py` | `render_cmd._write`·`_line`·`_exc_line`을 옮긴 공용 쓰기. 동작 불변 |
| Modify `plugins/screen-spec/scripts/screen_spec/render_cmd.py` | `outfile` 사용, `_stale`이 `.diff.html` 제외 |
| Modify `plugins/screen-spec/scripts/screen_spec/cli.py` | `diff` 하위 명령 |
| Modify `plugins/screen-spec/scripts/screen_spec/render/source.py` | `ScreenInput.parent`, 직전 버전 연결 |
| Modify `plugins/screen-spec/scripts/screen_spec/render/panels.py` | `Panel("compare", "mode", "비교", _compare)` |
| Modify `plugins/screen-spec/scripts/screen_spec/render/html_viewer.py` | 하드코딩 비교 버튼 제거, as-is 프레임, 삭제 레이어 줄, 비교 전용 페이지 |
| Modify `plugins/screen-spec/scripts/screen_spec/render/__init__.py` | `RENDERER_VERSION = "0.3.0"` |
| Modify `plugins/screen-spec/renderer/assets/viewer.js`, `viewer.css` | 모드 전환, 배지, 비교 섹션 |
| Modify `tests/screen-spec/test_renderer_version.py`, `renderer-versions.txt` | 해시 목록에 `model/diff.py`, `model/compare.py`, `diff_cmd.py`, `outfile.py` |
| Create `tests/screen-spec/test_model_diff.py` | 코어 단위 테스트 |
| Create `tests/screen-spec/fixtures/diff/example-v0.0.1-v0.1.0.json` | 예시 쌍 기대 JSON(골든) |
| Create `tests/screen-spec/test_diff_cmd.py` | 명령 테스트 |
| Create `tests/screen-spec/test_render_compare.py`, `tests/screen-spec/snapshots/compare/*.html` | 비교 모드 마크업 |
| Modify `plugins/screen-spec/docs/screen-model.md`, `install.md`, `storage-rules.md` | 10절 |

---

### Task 1: 비교 코어 — 구조 차이

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/model/diff.py`
- Test: `tests/screen-spec/test_model_diff.py`

**Interfaces:**
- Consumes: `model.normal.normalize(model) -> Normalized`(`elements`, `siblings`, `states`, `entry`, `next`), `model.compare.same(a, b) -> bool`, `model.migrate.to_latest`(`ValueError` on unknown version).
- Produces:
  - `class DiffRefused(Exception)` — `.reason: str`
  - `compare(old_model: dict, new_model: dict, history_rows: list | None, *, from_version: str, to_version: str, screen_id: str) -> dict` — 5.1 모양. 이 태스크에서는 `history_rows`를 무시하고 모든 `reasons: []`, `unexplained: None`, `history: {"available": False, "error": None}`. Task 2가 채운다.
  - `to_json(result: dict) -> str` — `json.dumps(result, ensure_ascii=False, indent=2) + "\n"`.
  - `FORMAT = "screen-spec-diff"`, `FORMAT_VERSION = "1"`.

테스트는 최소 모델 dict를 쓴다(스키마 검증 안 함): `{"schema_version": "0.2", "elements": [...], "states": [{"id": "default", "kind": "default"}], "entry": [], "next": []}`. 헬퍼 `m(elements, **kw)`, `el(id, type="text", children=None, **props)`.

- [ ] **Step 1: 실패하는 테스트 작성** — `test_model_diff.py`의 `StructureTest`:

```python
def test_added_removed(self):
    r = diff.compare(m([el("a"), el("b")]), m([el("a"), el("c")]), None, from_version="v0.0.1", to_version="v0.0.2", screen_id="A-001")
    self.assertEqual([(e["id"], e["change"]) for e in r["elements"]], [("c", "added"), ("b", "removed")])
    self.assertEqual(r["summary"], {"added": 1, "removed": 1, "changed": 0, "moved": 0, "unexplained": 0})

def test_props_changed_fields_sorted(self):
    old = m([el("a", text="x", a11y={"label": "1"})]); new = m([el("a", text="y", a11y={"label": "2"}, alt="n")])
    e = only_change(old, new)            # elements 하나를 꺼내는 헬퍼
    self.assertEqual((e["change"], e["props"], e["parent"], e["order"]), ("changed", ["a11y", "alt", "text"], None, None))

def test_parent_change_not_order(self):
    old = m([el("g1", "container", [el("x")]), el("g2", "container")])
    new = m([el("g1", "container"), el("g2", "container", [el("x")])])
    e = only_change(old, new)
    self.assertEqual((e["id"], e["parent"], e["order"], e["props"]), ("x", {"from": "g1", "to": "g2"}, None, []))

def test_insert_does_not_move_siblings(self):
    r = cmp(m([el("a"), el("b"), el("c")]), m([el("a"), el("n"), el("b"), el("c")]))
    self.assertEqual([(e["id"], e["change"], e["order"]) for e in r["elements"]], [("n", "added", None)])

def test_swap_moves_one_deterministically(self):
    r = cmp(m([el("a"), el("b"), el("c")]), m([el("b"), el("a"), el("c")]))
    self.assertEqual([(e["id"], e["order"]) for e in r["elements"]], [("b", {"parent": None, "from_index": 1, "to_index": 0})])

def test_id_rename_is_remove_plus_add(self):
    r = cmp(m([el("logo")]), m([el("brand-logo")]))
    self.assertEqual([(e["id"], e["change"]) for e in r["elements"]], [("brand-logo", "added"), ("logo", "removed")])

def test_states_and_flow(self):
    old = m([], states=[{"id": "default", "kind": "default"}, {"id": "loading", "kind": "loading"}], next=[{"when": "a", "to": ["B-001"]}])
    new = m([], states=[{"id": "default", "kind": "default", "description": "d"}], next=[{"when": "b", "to": ["B-001"]}])
    r = cmp(old, new)
    self.assertEqual([(s["id"], s["change"], s["fields"]) for s in r["states"]], [("default", "changed", ["description"]), ("loading", "removed", [])])
    self.assertEqual([f["id"] for f in r["flow"]], ["next"])

def test_schema_01_migrated(self):
    old = {"schema_version": "0.1", "elements": [{"id": "a", "type": "lottie"}], "states": [], "entry": [], "next": []}
    r = cmp(old, m([el("a", "image")]))
    self.assertEqual((r["from"], r["to"]["migrated"]), ({"version": "v0.0.1", "schema_version": "0.1", "migrated": True}, False))
    self.assertEqual(only_change(old, m([el("a", "image")]))["props"], ["legacy_type", "type"])

def test_refused(self):
    with self.assertRaises(diff.DiffRefused) as cm:
        cmp({"schema_version": "9.9"}, m([]))
    self.assertIn("9.9", cm.exception.reason)

def test_aliased_elements(self):   # Review Focus 1
    shared = el("s"); r = cmp(m([shared, el("g", "container", [shared])]), m([el("s")]))
    self.assertEqual(r["format"], "screen-spec-diff")

def test_deterministic_bytes(self):
    a, b = m([el("a"), el("b")]), m([el("b"), el("a"), el("c")])
    self.assertEqual(diff.to_json(cmp(a, b)), diff.to_json(cmp(a, b)))
```

`cmp(old, new)`는 `diff.compare(old, new, None, from_version="v0.0.1", to_version="v0.0.2", screen_id="A-001")`.

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_model_diff.py'` Expected: `ModuleNotFoundError ... diff`

- [ ] **Step 3: `diff.py` 구현** — 5.1~5.3 모양, 6절 순서. 요소 출력 순서: `normalize(new)`의 깊이 우선 순서(=`siblings`를 최상위부터 도는 순서) → 삭제는 old의 같은 순서. 순서 판정은 공통 부모마다, 양쪽에 있고 **부모가 같은** 형제만 남긴 두 목록의 LCS 밖 to 원소. 되짚기 규칙(설계 4.3):

```python
def _moved(a, b):
    L = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(b)):
            L[i + 1][j + 1] = L[i][j] + 1 if a[i] == b[j] else max(L[i][j + 1], L[i + 1][j])
    keep, i, j = set(), len(a), len(b)
    while i and j:
        if a[i - 1] == b[j - 1]:
            keep.add(b[j - 1]); i -= 1; j -= 1
        elif L[i][j - 1] >= L[i - 1][j]:
            j -= 1
        else:
            i -= 1
    return [x for x in b if x not in keep]
```

`order.from_index`/`to_index`는 원래 `siblings[parent]` 목록(필터 전) 속 인덱스. `props`는 `parent`를 뺀 키 합집합 중 `same`이 거짓인 것, 사전순. `custom_content`는 이 태스크에서 `False`. `summary`는 5.1 정의. `to_latest`의 `ValueError`는 `DiffRefused(str(exc))`로.

- [ ] **Step 4: 통과 확인** — 같은 명령, Expected: `OK`

- [ ] **Step 5: 커밋** — `git commit -m "feat: 화면 모델 비교 코어 구조 차이 (#9)"`

---

### Task 2: 비교 코어 — 이유 연결과 예외 요소

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/model/diff.py`
- Test: `tests/screen-spec/test_model_diff.py`, Create `tests/screen-spec/fixtures/diff/example-v0.0.1-v0.1.0.json`

**Interfaces:**
- Consumes: 행은 `render.source.HistoryRow(version: str, date: str, items: list[specdoc.HistoryItem], changed: tuple)`, `specdoc.HistoryItem(text: str, ids: tuple)`(부호 붙은 토큰 `"+logo"`). `diff.py`는 이 둘을 import하지 않고 속성(`version`, `items`, `.text`, `.ids`)만 읽는다.
- Produces: Task 1의 `compare`가 5.4대로 `reasons`·`unexplained`·`history`를 채우고, 5.2대로 `custom_content`를 채운다.

규칙 요약(설계 5.4): 범위 `(from, to]` 행(버전 숫자 비교, 형식이 아닌 행은 건너뜀). `history_rows is None` → `available: False, error: "개정 이력을 읽을 수 없다"`. 범위 안에 `from_version` 다음 행이 없어 to 문서에 `from_version` 행이 없으면 → `available: False, error: "개정 이력에 <from> 행이 없다"`. `available: False`면 `reasons: []`, `unexplained: None`, `summary.unexplained: 0`. 범위가 한 행이면 부호 일치(`added↔+`, `removed↔-`, `changed↔~`, 흐름 `~entry`/`~next`), 여러 행이면 ID만 일치. reason은 `{"version", "sign", "text"}`, 행 순서·항목 순서.

- [ ] **Step 1: 실패하는 테스트 작성** — `ReasonTest`. `row(version, *items)`·`item(text, *ids)` 헬퍼는 `source.HistoryRow`/`specdoc.HistoryItem`을 만든다.

```python
def test_reason_attached(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("문구 수정", "~a"))]
    e = only_change(m([el("a", text="x")]), m([el("a", text="y")]), rows)
    self.assertEqual((e["reasons"], e["unexplained"]), ([{"version": "v0.0.2", "sign": "~", "text": "문구 수정"}], False))

def test_unexplained_order_change(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("없음"))]
    r = cmp(m([el("a"), el("b")]), m([el("b"), el("a")]), rows)
    self.assertEqual([(e["id"], e["unexplained"]) for e in r["elements"]], [("b", True)])
    self.assertEqual(r["summary"]["unexplained"], 1)

def test_parent_tilde_not_reason_for_child_order(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("묶음", "~g"))]
    r = cmp(m([el("g", "container", [el("a"), el("b")])]), m([el("g", "container", [el("b"), el("a")])]), rows)
    self.assertTrue(r["elements"][0]["unexplained"])

def test_sign_must_match_single_step(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("잘못", "~n"))]
    self.assertTrue(only_change(m([]), m([el("n")]), rows)["unexplained"])

def test_multi_version_range_ignores_sign(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("추가", "+n")), row("v0.0.3", item("수정", "~n"))]
    e = only_change(m([]), m([el("n", text="z")]), rows, to_version="v0.0.3")
    self.assertEqual([x["version"] for x in e["reasons"]], ["v0.0.2", "v0.0.3"])

def test_flow_reason(self):
    rows = [row("v0.0.1", item("첫", "최초")), row("v0.0.2", item("이동", "~next"))]
    r = cmp(m([], next=[{"when": "a", "to": ["B-001"]}]), m([], next=[{"when": "b", "to": ["B-001"]}]), rows)
    self.assertFalse(r["flow"][0]["unexplained"])

def test_no_history(self):
    r = cmp(m([el("a")]), m([el("b")]), None)
    self.assertEqual(r["history"], {"available": False, "error": "개정 이력을 읽을 수 없다"})
    self.assertTrue(all(e["unexplained"] is None for e in r["elements"]))

def test_from_row_missing(self):      # 갈라진 체인
    rows = [row("v0.0.2", item("x", "~a"))]
    self.assertEqual(cmp(m([el("a")]), m([el("a", text="q")]), rows)["history"]["error"], "개정 이력에 v0.0.1 행이 없다")

def test_malformed_history_version(self):   # Review Focus 2
    rows = [row("v0.0.1", item("첫", "최초")), row("0.0.2", item("x", "~a")), row("v0.0.2", item("y", "~a"))]
    self.assertEqual([x["text"] for x in only_change(m([el("a")]), m([el("a", text="q")]), rows)["reasons"]], ["y"])

def test_custom_content(self):
    old = m([el("c", "custom", html="<b>1</b>", reason="차트")]); new = m([el("c", "custom", html="<b>2</b>", reason="차트")])
    self.assertTrue(only_change(old, new)["custom_content"])

def test_custom_01_not_exception(self):
    old = {"schema_version": "0.1", "elements": [{"id": "c", "type": "custom", "props": {"html": "1"}}], "states": [], "entry": [], "next": []}
    self.assertFalse(only_change(old, m([el("c", "custom", html="2", reason="r")]))["custom_content"])

def test_custom_type_changed(self):   # Review Focus 5
    e = only_change(m([el("c", "custom", html="1", reason="r")]), m([el("c", "text", text="t")]))
    self.assertEqual((e["custom_content"], "type" in e["props"]), (False, True))

def test_example_pair_golden(self):
    # 예시 v0.0.1 모델 + fixtures/model-0.2 v0.1.0 모델 + v0.1.0 문서의 개정 이력(source._doc_info와 같은 파싱)
    self.assertEqual(json.loads(diff.to_json(example_result())), json.loads(GOLDEN.read_text(encoding="utf-8")))
```

`el(id, type, **props)`에서 `html`·`reason`·`text`·`alt`는 `props` 아래로 들어가게 헬퍼를 짠다(`a11y`·`layout` 등 최상위 키는 그대로). Task 1 테스트와 어긋나지 않게 헬퍼를 맞춘다.

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_model_diff.py'` Expected: `ReasonTest` 실패

- [ ] **Step 3: 구현** — 위 규칙. 골든 파일은 구현 후 `example_result()`를 `to_json`으로 써서 만들고, **손으로 검토**한다: v0.1.0 이력 행 `+brand-area, +feedback-area, ~logo, ~status-message, ~retry-button, ~default, ~loading, ~check-failed, ~offline, ~next`의 ID는 모두 `unexplained: false`여야 하고, `unexplained: true`가 있으면 그 요소가 실제로 이력에 없는지(예: 순서·부모 변경) 확인해 PR 본문에 적는다.

- [ ] **Step 4: 통과 확인** — 같은 명령, `OK`

- [ ] **Step 5: 커밋** — `git commit -m "feat: 비교 결과에 개정 이력 이유 연결 (#9)"`

---

### Task 3: `screen-spec diff` 명령 (JSON)과 공용 쓰기

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/outfile.py`, `plugins/screen-spec/scripts/screen_spec/diff_cmd.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/render_cmd.py`, `cli.py`(사용법 docstring 포함), `tests/screen-spec/test_renderer_version.py`, `renderer-versions.txt`, `render/__init__.py`
- Test: `tests/screen-spec/test_diff_cmd.py`

**Interfaces:**
- Consumes: Task 2 `diff.compare`, `diff.to_json`, `diff.DiffRefused`; `lint.screens.scan(ctx)`·`sf.versions[v]` (`"model"`, `"md"`), `ss_model.load_model`, `ss_model.MODEL_RULES`, `render.source._doc_info(ctx, rel) -> (DocInfo, reason)`.
- Produces:
  - `outfile.write(root, rel, data: bytes, check: bool) -> str`, `outfile.line(kind, rel, message=None) -> str`, `outfile.exc_line(exc) -> str` (`render_cmd._write`/`_line`/`_exc_line`을 그대로 옮김. `render_cmd`는 이것을 import해 쓰고 옛 이름은 지운다)
  - `diff_cmd.out_stem(model_rel_to: str, screen_id: str, v_from: str, v_to: str) -> str` — `build/screens/<앱>/<화면 폴더>/<화면ID>-비교-<vA>-<vB>` (NFC)
  - `diff_cmd.run(root, screen_id: str, v_from: str, v_to: str, check: bool) -> tuple[list[str], int]` — 이 태스크는 `.diff.json`만 쓴다. Task 6이 `.diff.html`을 더한다.
  - `render_cmd.DIFF_SUFFIXES = (".diff.html", ".diff.json")` — `_stale`이 이 끝 이름을 건너뛴다.

- [ ] **Step 1: 실패하는 테스트 작성** — `test_diff_cmd.py`, `make_repo(..., with_v010())` 사용(예시 v0.0.1 + v0.1.0 한 폴더). `cli(root, *args)`는 `CLI + ["diff", "--root", root, ...]`.

```python
J = APP + "A-001-비교-v0.0.1-v0.1.0.diff.json"
def test_writes_json_then_keeps(self):
    code, out = run(self.root, "A-001", "--from", "v0.0.1", "--to", "v0.1.0")
    self.assertEqual(code, 0); self.assertIn(["생성", J], [l.split("\t")[:2] for l in out])
    self.assertEqual(json.loads((self.root / J).read_text("utf-8"))["format"], "screen-spec-diff")
    code, out = run(self.root, "A-001", "--from", "v0.0.1", "--to", "v0.1.0")
    self.assertTrue(any(l.startswith("유지\t" + J) for l in out))
def test_check_reports_needed(self):  # 쓰기 전 --check → "갱신 필요", 종료 1, 파일 없음
def test_bad_args(self):              # 없는 화면 ID / 없는 버전 / --from >= --to → "오류" 줄, 종료 1, 파일 없음
def test_unexplained_is_note(self):   # v0.1.0 문서 이력에서 ~logo를 뺀 repo → "참고\t<J>\t이유 없는 변경 1건" 형식, 종료 0
def test_unreadable_history_warns(self):  # v0.1.0 문서의 "## 개정 이력"을 깨뜨린 repo → "경고\t<문서 경로>\t..." , 종료 0
def test_render_keeps_diff_outputs(self):  # diff 후 render → J 그대로 존재, render 출력에 J "삭제" 없음
def test_diff_keeps_render_outputs(self):  # render 후 diff → build/screens 의 render 파일 바이트 불변
def test_nfd_folder_output_nfc(self):      # Review Focus 4: 화면 폴더를 NFD 이름으로 만든 repo → 출력 경로 NFC, 다음 render 후에도 존재
def test_invalid_model_reports_issue(self):  # v0.1.0 모델을 SS-09 오류로 만든 repo → 그 이슈 줄 출력, 종료 1, 파일 없음
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_diff_cmd.py'` Expected: `invalid choice: 'diff'`

- [ ] **Step 3: 구현** — `outfile.py`로 옮기고(동작 불변, `test_render_cmd.py` 그대로 통과), `diff_cmd.run`(설계 8절의 출력 줄·종료 코드), `cli.py`의 `diff` 하위 명령(`screen_id` 위치 인자, `--from`·`--to` 필수, `--root`, `--check`), `render_cmd._stale`의 접미사 제외. 이유 없는 변경 줄 메시지: `f"이유 없는 변경 {n}건"`. 버전 인자는 `vX.Y.Z` 형식이 아니면 `오류`.

- [ ] **Step 4: 렌더러 버전** — `render/__init__.py`의 `RENDERER_VERSION = "0.3.0"`. `test_renderer_version.renderer_sources`의 목록에 `scripts/screen_spec/model/diff.py`, `scripts/screen_spec/model/compare.py`, `scripts/screen_spec/diff_cmd.py`, `scripts/screen_spec/outfile.py`를 더하고, `renderer-versions.txt` 머리 주석의 목록에도 같은 파일을 더한 뒤 끝에 `0.3.0 <digest>`.

- [ ] **Step 5: 전체 통과 확인** — Run: `python3 -m unittest discover -s tests/screen-spec` Expected: `OK`

- [ ] **Step 6: 커밋** — `git commit -m "feat: screen-spec diff 명령과 비교 JSON 산출물 (#9)"`

---

### Task 4: 뷰어 `compare` 패널 데이터와 직전 버전 연결

**Files:**
- Modify: `render/source.py`, `render/panels.py`, `render/html_viewer.py`(`_top`만), `renderer-versions.txt`
- Test: Create `tests/screen-spec/test_render_compare.py`

**Interfaces:**
- Consumes: Task 2 `diff.compare`; `source.collect`, `ScreenInput`.
- Produces:
  - `ScreenInput.parent: ScreenInput | None = None` — 같은 폴더 바로 아래 버전 입력. 그 버전이 `failed`면 `None`, 그리고 `ScreenInput.parent_failed: bool = False`가 `True`.
  - `panels.Panel("compare", "mode", "비교", _compare)` — `PANELS`에서 `inspect` 바로 뒤.
  - 패널 값(설계 7절): `{"available": False, "reason": "첫 버전이다"}` | `{"available": False, "reason": "직전 버전 v… 모델에 검증 오류가 있다"}` | `{"available": False, "reason": <DiffRefused.reason>}` | `{"available": True, "diff": <compare 결과>, "before": {"version", "default_state", "states", "layers", "visibility"}}`.
  - `_top`: 모드 탭을 `PANELS`의 `mode` 패널로만 그린다(하드코딩 줄 삭제). `compare`가 `available: False`면 그 버튼에 `disabled title="<reason>"`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_first_version_disabled(self):   # v0.0.1 입력의 panel_data["compare"] == {"available": False, "reason": "첫 버전이다"}
def test_second_version_has_diff(self):  # v0.1.0: available True, diff == diff.compare(...) 직접 호출 결과, before["version"] == "v0.0.1"
def test_before_has_only_listed_keys(self):  # set(before) == {"version", "default_state", "states", "layers", "visibility"}
def test_parent_failed_disables_compare(self):  # Review Focus 3: v0.0.1을 SS-09 오류로 → v0.1.0 html에 'data-mode="compare" disabled title="직전 버전 v0.0.1 모델에 검증 오류가 있다"'
def test_mode_tabs_from_panels(self):    # html의 data-mode 버튼 순서 == ["inspect", "compare"], 하드코딩 문자열 없음
def test_screen_filter_still_links_parent(self):  # render --screen A-001에서도 v0.1.0 compare available True
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py'` Expected: `KeyError: 'compare'` 등

- [ ] **Step 3: 구현** — `collect`가 폴더별로 버전 순으로 모은 뒤 `parent`를 연결(같은 `sf`의 `sf.parent(v)` 버전 입력). 이력은 지금 버전 `doc.history`를 `diff.compare`에 넘긴다.

- [ ] **Step 4: 렌더러 digest 갱신 후 전체 통과** — `renderer-versions.txt` 마지막 `0.3.0` 줄 digest만 교체. Run: `python3 -m unittest discover -s tests/screen-spec` Expected: `OK`

- [ ] **Step 5: 커밋** — `git commit -m "feat: 뷰어 비교 패널 데이터와 직전 버전 연결 (#9)"`

---

### Task 5: 비교 모드 마크업과 상호작용

**Files:**
- Modify: `render/html_viewer.py`, `renderer/assets/viewer.js`, `renderer/assets/viewer.css`, `renderer-versions.txt`
- Test: `tests/screen-spec/test_render_compare.py`, Create `tests/screen-spec/snapshots/compare/before-frame.html`, `layers-removed.html`

**Interfaces:**
- Consumes: Task 4 `inp.parent`, `d["compare"]`.
- Produces (마크업 계약, JS·Task 6이 쓴다):
  - `_center`: `compare.available`이면 `.ss-frame` 옆에 `<div class="ss-before" data-version="v…" hidden>` 안에 직전 버전 상태마다 `<section class="ss-wire-before" data-state="…" hidden>`(직전 버전 `elements.wireframe`). 지금 버전에만 있는 상태는 `<section class="ss-wire-before is-missing" data-state="…" hidden>이 버전에 없는 상태</section>`.
  - `_layers_body`: `compare.available`이고 삭제 요소가 있으면 목록 끝에 `<li class="ss-layer is-removed-head" hidden>삭제됨</li>`와 삭제 요소마다 `<li class="ss-layer is-removed" data-el="…" hidden>`.
  - 함수 `compare_center(inp, d) -> str`, `removed_layers(d) -> str`(Task 6 비교 전용 페이지가 재사용).
  - JS: 해시 `#<state>`(검사) / `#compare/<state>`(비교). 비교 모드에서 `body.is-compare`, `.ss-before`·`.is-removed*` 보이기, `d["compare"]["diff"]`로 요소·레이어에 클래스 `d-add`·`d-mod`·`d-mov`·`d-del`·`d-warn`(`unexplained`가 우선) 토글, 속성 탭에 "비교" 섹션(변경 종류, `props`, 부모·순서, `reasons`, `custom_content`면 "내용 비교 불가"), 이력 탭에 "이력에 없는 변경" 목록. 범례: `+ 추가 · ~ 속성 · ↕ 위치 · − 삭제 · ! 이유 없음`.

- [ ] **Step 1: 실패하는 테스트 작성**

```python
def test_before_frame_snapshot(self):   # v0.1.0 html에서 .ss-before 블록을 잘라 snapshots/compare/before-frame.html과 비교(SCREEN_SPEC_UPDATE_SNAPSHOTS=1로 갱신, test_render_elements와 같은 방식)
def test_removed_layers_snapshot(self): # 요소 하나를 지운 v0.1.1을 bump로 만든 repo → layers-removed.html
def test_first_version_has_no_before(self):  # v0.0.1 html에 'class="ss-before"' 없음
def test_no_external_resources(self):   # v0.1.0 html에 http:, https:, //, src=" 외부 없음(기존 외부 자원 검사 함수 재사용)
def test_custom_in_before_is_sandboxed(self):  # 직전 버전의 custom 요소가 iframe sandbox="" srcdoc 안에만
def test_js_knows_compare_hash(self):   # viewer.js에 "compare/" 문자열과 "is-compare" 존재(정적 확인)
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py'` Expected: 새 테스트 실패

- [ ] **Step 3: 구현** — 마크업은 Python, JS는 클래스·hidden·textContent와 패널 몸통 채우기만(#7 규칙). 검사 모드의 기존 동작(해시 `#<state>`, 선택, 확대)은 그대로.

- [ ] **Step 4: 브라우저로 직접 확인** — 임시 repo에서 `render` 후 `build/screens/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html`을 연다. 확인: 비교 탭 → 두 프레임 나란히, `brand-area`에 `+`, 상태 탭 전환이 두 프레임에 같이 적용, 요소 클릭 → 속성 탭 비교 섹션과 이유, 해시가 `#compare/default`, 새로고침 후 비교 모드 유지, 검사 탭 복귀. v0.0.1 html은 비교 탭 비활성.

- [ ] **Step 5: digest 갱신 후 전체 통과** — Run: `python3 -m unittest discover -s tests/screen-spec` Expected: `OK`

- [ ] **Step 6: 커밋** — `git commit -m "feat: 뷰어 비교 모드 (#9)"`

---

### Task 6: 비교 전용 페이지 `.diff.html`

**Files:**
- Modify: `render/html_viewer.py`, `diff_cmd.py`, `renderer-versions.txt`
- Test: `tests/screen-spec/test_diff_cmd.py`

**Interfaces:**
- Consumes: Task 5 `compare_center`, `removed_layers`, Task 3 `diff_cmd.run`.
- Produces: `html_viewer.render_diff_page(new_inp: ScreenInput, old_inp: ScreenInput, result: dict) -> str` — `<meta name="screen-spec-diff" content="<RENDERER_VERSION>">`(그리고 `screen-spec-renderer` 표식 **없음**), 같은 CSS·JS, 처음부터 `body.is-compare`, 모드 탭 없음. 패널 데이터는 뷰어와 같은 키에 `compare = {"available": True, "diff": result, "before": …}`. `diff_cmd.run`이 `.diff.json`과 함께 쓴다. `diff_cmd`가 `ScreenInput`을 만들 때 `source`의 같은 함수를 쓴다(`source.collect(ctx, [screen_id])`에서 두 버전을 고른다).

- [ ] **Step 1: 실패하는 테스트 작성**

```python
H = APP + "A-001-비교-v0.0.1-v0.1.0.diff.html"
def test_writes_html_with_diff_marker(self):  # 생성 줄에 H, 파일에 'name="screen-spec-diff"' 있고 'name="screen-spec-renderer"' 없음, 'class="ss-before"' 있음
def test_render_never_deletes_diff_html(self):  # diff → render → render: H 바이트 불변
def test_non_adjacent_pair(self):  # bump로 v0.1.1을 더한 repo에서 --from v0.0.1 --to v0.1.1 → 생성, JSON reasons에 v0.1.0·v0.1.1 행 모두
def test_html_deterministic(self):  # 두 번 실행 → 유지
```

- [ ] **Step 2: 실패 확인** — Run: `python3 -m unittest discover -s tests/screen-spec -p 'test_diff_cmd.py'` Expected: 새 테스트 실패

- [ ] **Step 3: 구현**

- [ ] **Step 4: digest 갱신 후 전체 통과** — Run: `python3 -m unittest discover -s tests/screen-spec` Expected: `OK`

- [ ] **Step 5: 커밋** — `git commit -m "feat: 비교 전용 페이지 diff.html (#9)"`

---

### Task 7: 문서

**Files:**
- Modify: `plugins/screen-spec/docs/screen-model.md`, `plugins/screen-spec/docs/install.md`, `plugins/screen-spec/docs/storage-rules.md`
- Test: 기존 `tests/screen-spec/test_docs_model.py`(문서 예시 일치), 전체 테스트

**Interfaces:**
- Consumes: Task 1~6의 이름과 값.

- [ ] **Step 1: `screen-model.md`** — "비교" 절: 5절 데이터 모양(키, 순서, `format_version` 규칙), 판정 규칙(ID 변경 = 삭제 + 추가, LCS 순서 판정, `custom_content` 원본 기준), 5.4 이유 연결. "패널 더하기"의 키 목록에 `compare`와 값 모양.
- [ ] **Step 2: `install.md`** — `screen-spec diff` 사용법, 출력 줄과 종료 코드(설계 8절), 산출물 경로.
- [ ] **Step 3: `storage-rules.md`** — §5 "스키마와 렌더러 버전" 옆에 비교 산출물 경로 한 줄. §8 "개정 이력"에 작성 안내(설계 5.4 "작성 안내" 문장 그대로). §9 "검사하지 않는 규칙"에 "순서·부모 변경의 `~id`는 lint가 강제하지 않는다(#9 비교가 `!`로 보인다)" 한 줄.
- [ ] **Step 4: 전체 통과** — Run: `python3 -m unittest discover -s tests/screen-spec` Expected: `OK`. `screen-spec lint`를 예시 저장소에 돌려 결과가 develop과 같음(`test_lint_example.py`가 지킨다).
- [ ] **Step 5: 커밋** — `git commit -m "docs: 비교 데이터·diff 명령·이력 작성 안내 (#9)"`

---

## 마무리

- PR 본문: `Closes #9`, 정한 값 요약(설계 4절 선택, `format_version` 1, 출력 계약, `RENDERER_VERSION` 0.3.0, 골든 JSON의 `unexplained` 항목 설명), #8로 넘기는 것(작성 안내, `diff` 명령 계약).
