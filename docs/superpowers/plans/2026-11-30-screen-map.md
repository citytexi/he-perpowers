# 화면 지도 Implementation Plan (#10)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 등록부·`raw/` 화면 모델·`wiki/sources/` 판본 상태로 `wiki/화면-지도.md`를 결정적으로 만들고, 고아 화면·연결 불일치·자동 순환·지도 최신 여부를 lint `SM-01`~`SM-04`로 낸다.

**Architecture:** 순수 계산 모듈 `model/flowmap.py`가 노드·간선·자동 간선·알림을 `FlowMap` 값으로 낸다(`ctx.memo("sm.map")`). `map_cmd.py`가 그 값으로 페이지 문자열을 만들어 `outfile.write`로 쓰고, `lint/sm_map.py`가 같은 값을 Issue로 낸다. 페이지 표식 `<!-- screen-spec-map X.Y.Z -->`와 `MAP_VERSION`이 SM-04 판정의 근거다.

**Tech Stack:** Python 3.10+ 표준 라이브러리(동봉 PyYAML), unittest, Markdown + mermaid 텍스트.

**Spec:** `docs/superpowers/specs/2026-11-30-screen-map-design.md` (모든 태스크가 함께 읽는다. 절 번호는 이 문서의 것)

## Global Constraints

- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec` (CI: Python 3.10, 3.13). 외부 패키지 없음.
- 같은 입력이면 페이지 바이트가 같다. `set`·`dict` 순회 결과를 출력 순서에 쓰지 않는다. 화면은 화면 ID 순, 앱은 설정 `apps` 순, 알림은 `lint.core.sort_key` 순.
- 화면 ID·이름·경로 비교는 NFC(`ctx.nfc`).
- 기존 lint 규칙(SS·WK·DS)의 결과, 기존 render·diff 산출물 바이트를 바꾸지 않는다. `RENDERER_VERSION`(0.3.0)이 걸린 파일(`test_renderer_version.renderer_sources()`)은 고치지 않는다. 고치게 되면 그 태스크가 렌더러 버전 규칙을 따른다.
- 위키 생성 원본(`templates/wiki-claude.md`, `templates/wiki/*.md`, `docs/wiki-conventions.md`, `templates/retired.yaml`, `wikigen.py`)은 고치지 않는다.
- 수준 문자열은 `compat.ERROR`·`compat.WARNING`·`compat.NOTE`. 출력 줄은 `outfile.line`.
- 지도 본문에 lint 메시지 문장을 옮기지 않는다(§6.1). 지도 문장은 이 계획의 `Alert.text`다.
- `MAP_VERSION = "0.1.0"`. 이 PR 안에서는 `tests/screen-spec/map-versions.txt`의 `0.1.0` 줄 digest만 고친다(아직 배포 전).
- 커밋: Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. 푸시·PR은 사용자 요청 때만.

## Review Focus

1. 같은 화면 ID의 폴더가 `raw/` 두 앱에 있거나 등록부 `app`과 다른 앱 폴더에 있음 → 지도는 예외 없이 첫 폴더(정렬 순)를 쓰고, 등록부 `app`을 노드 앱으로 쓴다(Task 2 `test_folder_app_differs_from_registry`).
2. `next[].to`·`entry[].from`이 목록이 아니거나 문자열이 아닌 항목(SS-09가 잡는 모델이지만 0.1이라 스키마 검사가 없는 경우) → 그 값은 건너뛰고 예외 없음(Task 2 `test_malformed_flow_values_ignored`).
3. `when`에 `"`, `|`, 줄바꿈, `<`가 든 조건 → mermaid 라벨과 표 칸이 깨지지 않는다(Task 5 `test_label_escaping`).
4. 기존 지도 프론트매터의 `updated`가 날짜가 아니거나 프론트매터가 깨짐 → 본문이 같아도 오늘 날짜로 다시 쓴다. 예외 없음(Task 5 `test_bad_existing_updated`).
5. 등록부가 없거나 읽을 수 없음 → 지도는 화면 0개로 쓰지 않고 `오류` 한 줄(등록부 오류는 기존 규칙이 보고), SM 규칙은 아무것도 내지 않는다(Task 6 `test_registry_missing`, Task 7 `test_sm_silent_without_registry`).

---

## 파일 구조

| 파일 | 역할 |
|---|---|
| Modify `plugins/screen-spec/scripts/screen_spec/lint/wk_sources.py` | `_load`를 memo된 공개 함수 `load(ctx)`로. WK 결과 불변 |
| Create `plugins/screen-spec/scripts/screen_spec/model/flowmap.py` | §5 그래프와 알림. 파일 쓰기 없음 |
| Create `plugins/screen-spec/scripts/screen_spec/map_cmd.py` | §6 페이지 문자열, §7.1 명령, `MAP_VERSION` |
| Create `plugins/screen-spec/scripts/screen_spec/lint/sm_map.py` | SM-01~04 |
| Modify `plugins/screen-spec/scripts/screen_spec/lint/__init__.py` | `RULES` 끝에 `sm_map.check` |
| Modify `plugins/screen-spec/scripts/screen_spec/cli.py` | `map` 하위 명령 |
| Create `tests/screen-spec/fixtures/screen-map/` | 완료 조건 예제 앱(대상 저장소 트리) |
| Create `tests/screen-spec/test_flowmap.py`, `test_map_page.py`, `test_map_cmd.py`, `test_lint_sm.py`, `test_map_version.py`, `test_map_example.py` | |
| Create `tests/screen-spec/map-versions.txt` | `<버전> <digest>` 기록 |
| Modify `tests/screen-spec/lintcase.py` | `make_repo(..., map=True)` 지도 다시 만들기 |
| Create `plugins/screen-spec/docs/examples/wiki/화면-지도.md` | `map`으로 만든 예제 지도 |
| Modify 문서 | `docs/storage-rules.md`(두 벌: `plugins/screen-spec/docs/`와 저장소 `docs/screen-spec/`가 같은지 Task 9에서 확인), `install.md`, `wiki-rules.md`, `skills/ingest/SKILL.md`, `templates/target/wiki/index.md` |

---

### Task 1: 판본 상태 읽기 공개

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/wk_sources.py:113-133`
- Test: `tests/screen-spec/test_lint_wk_sources.py`

**Interfaces:**
- Produces: `wk_sources.load(ctx) -> dict[str, dict]` — stem(NFC가 아닐 수 있는 원래 stem, `_stem(rel)` 그대로) → `{"rel", "readable", "status" (VALID 값 | None), "raw_status", "scope", "superseded_by", "supersedes", "errors", "malformed"}`. `ctx.memo("wk.sources", "load", ...)`. 기존 `_load` 호출부는 모두 `load`를 쓴다.

- [ ] **Step 1: 테스트** `test_load_is_memoized_and_public`: 예제 저장소(`lintcase.make_repo`)의 `build_context`로 `load(ctx)`를 두 번 불러 같은 객체(`is`)이고, `load(ctx)["A-001-스플래시-기획-v0.0.1"]["status"] == "current"`.
- [ ] **Step 2: 실행** `python3 -m unittest tests/screen-spec/test_lint_wk_sources.py -k load_is_memoized` → FAIL(`load` 없음).
- [ ] **Step 3: 구현** 기존 `_load` 본문을 `_read(ctx)`로 옮기고, `load(ctx)`는 `ctx.memo("wk.sources", "load", lambda: _read(ctx))`만 한다. 기존 호출부를 `load`로 바꾼다.
- [ ] **Step 4: 실행** 전체 `python3 -m unittest discover -s tests/screen-spec` → PASS(WK 결과 불변).
- [ ] **Step 5: 커밋** `refactor: 판본 상태 읽기를 wk_sources.load로 공개 (#10)`

---

### Task 2: 노드와 간선

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/model/flowmap.py`
- Test: `tests/screen-spec/test_flowmap.py`

**Interfaces:**
- Consumes: `wk_sources.load`, `screens.scan`, `ss_model.load_model`, `ss_model.check`, `ss_refs.check`, `ss_model.MODEL_RULES`, `normal.flow`, `ctx.registry`, `ctx.config["apps"]`.
- Produces (모두 `@dataclass(frozen=True)`, 목록은 `tuple`):
  - `Node(screen_id: str, name: str, app: str, status: str, reason: str | None, model_rel: str | None, doc_stem: str | None, start: bool)` — `status`는 `CURRENT = "current"`, `PENDING = "pending"`, `UNPLANNED = "unplanned"` 상수.
  - `Edge(src: str, dst: str, labels: tuple[str, ...])` — `dst`는 화면 ID 또는 `EXTERNAL = "external"`. 앱 밖 진입은 `Edge(EXTERNAL, B, labels)`.
  - `FlowMap(nodes: tuple[Node, ...], retired: tuple[tuple[str, str, str], ...], edges: tuple[Edge, ...], entries: dict, auto: dict, unknown: tuple[tuple[str, str], ...], alerts: tuple)` — `entries`: 현행 화면 ID → `frozenset` 진입 화면 ID(`external`·`back` 제외). `auto`·`unknown`·`alerts`는 Task 3·4가 채운다(이 태스크에서는 빈 값).
  - `build(ctx) -> FlowMap | None` — `ctx.memo("sm.map", "all", ...)`. 등록부가 `None`이면 `None`.

규칙(§5.1·§5.2):
- 노드: 등록부의 `retired: true`가 아닌 ID마다 하나, 화면 ID 순. `name`·`app`은 등록부 값. `retired`는 `(id, name, app)`.
- `start`: 현행 모델 `entry[].from`에 `external`이 있다.
- `reason` 문장(PENDING일 때만, 정확히 이 문자열): `정리 전(sources 페이지 없음)`, `현행 판본 없음`, `현행 판본이 둘 이상`, `현행 모델을 읽을 수 없음`.
  - sources 페이지가 그 폴더의 어느 `.md` stem에도 없으면 첫째, 있는데 `status == "current"`가 0개면 둘째, 2개 이상이면 셋째, 하나인데 그 버전 모델이 없거나 `load_model` 오류이거나 `MODEL_RULES` 오류가 그 경로에 있으면 넷째.
- 간선: 현행 화면의 `normal.flow(next, "to")` 순서대로. 같은 `(src, dst)`는 하나로 모으고 라벨은 항목 순서. 라벨은 `when`, 원본 항목에 `transition`이 있으면 `f"{when} · {transition}"`. `back`은 버린다. `to`가 목록이 아니거나 문자열이 아닌 값은 버린다.
- 진입 간선: `entry[].from`에 `external`이 있는 항목마다 `Edge(EXTERNAL, 화면, (when,))`로 모은다(같은 규칙으로 합침).
- 간선 정렬 키: `(src != EXTERNAL, src, dst)`. 앱 밖 진입 간선이 먼저, 그다음 `(src, dst)` 순.

- [ ] **Step 1: 테스트** (`lintcase.make_repo`의 edits로 작은 저장소를 만든다)
  - `test_example_nodes`: 예제 → 노드 `A-001`(CURRENT, start True, doc_stem `A-001-스플래시-기획-v0.0.1`), `A-002`·`H-001`(UNPLANNED). 간선 `A-001→H-001`, `A-001→A-002` 라벨이 예제 `when`과 같다. 진입 간선 `external→A-001` 라벨 둘.
  - `test_pending_reasons`: 네 경우 각각 `reason` 문자열 일치.
  - `test_retired_excluded`: `retired: true` 화면은 `nodes`에 없고 `retired`에 있다.
  - `test_same_pair_merged`, `test_transition_in_label`, `test_back_dropped`.
  - `test_folder_app_differs_from_registry`, `test_malformed_flow_values_ignored` (Review Focus 1·2).
  - `test_registry_none`: 등록부 파일 삭제 → `build(ctx) is None`.
- [ ] **Step 2: 실행** `python3 -m unittest tests/screen-spec/test_flowmap.py` → FAIL(모듈 없음).
- [ ] **Step 3: 구현** 위 Interfaces와 규칙대로.
- [ ] **Step 4: 실행** → PASS.
- [ ] **Step 5: 커밋** `feat: 화면 지도 그래프 노드와 간선 (#10)`

---

### Task 3: 자동 간선과 자동 순환

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/model/flowmap.py`
- Test: `tests/screen-spec/test_flowmap.py`

**Interfaces:**
- Produces:
  - `auto_targets(model: dict) -> tuple[str, ...] | str` — 정렬된 대상 화면 ID 튜플, 판정 불가면 이유 문자열: `화면 모델 0.1`, `상태 전이가 없음`, `kind: default 상태가 없음`.
  - `cycles(graph: dict[str, tuple[str, ...]]) -> list[tuple[str, ...]]` — 순환마다 `("A-001", "M-001", "A-001")`. 요소의 가장 작은 ID 순으로 정렬.
  - `FlowMap.auto`: 현행 화면 ID → 현행 대상만 남긴 튜플. `FlowMap.unknown`: `(화면 ID, 이유)` 화면 ID 순.

규칙(§5.3): `schema_version != "0.2"`면 0.1 이유. 어떤 상태에도 `transitions` 키가 없으면 둘째. `kind: default` 상태가 없으면 셋째. 출발은 모델 순서상 첫 `kind: default` 상태. `by`가 없는 전이만 따라 넓힌다. `to: next` → 그 모델 `next[].to`의 화면 ID 전부, `to: <화면 ID 정규식>` → 그 화면, 상태 ID면 그 상태로 넓힘, `back`·`external`은 버림.

순환 경로 알고리즘(본문이 정해지지 않으므로 고정):

```
SCC(Tarjan, 반복형, 노드·이웃은 정렬 순) → 노드 둘 이상이거나 자기 간선이 있는 요소만
요소마다 S = min(요소). BFS from S, 이웃을 정렬 순으로 큐에 넣고 요소 밖 노드는 건너뛴다.
처음으로 S로 가는 간선을 만나는 노드 u에서 parent를 따라 경로를 복원: S → … → u → S
```

- [ ] **Step 1: 테스트** `test_auto_next_expands_all_next`, `test_auto_direct_screen`, `test_auto_skips_user_action`(`by`가 있는 전이 뒤의 `to: next`는 대상 아님), `test_auto_back_external_ignored`, `test_auto_unknown_reasons`(세 이유 문자열), `test_cycle_shortest_lexicographic`(간선 `A→B, B→C, C→B, C→D, D→A, A→D` → `("A","D","A")`), `test_cycle_self_loop`(`("A","A")`), `test_cycle_reviewer_case`(간선 `A→B, B→C, C→B, C→D, D→A` → `("A","B","C","D","A")`), `test_user_cycle_not_reported`(로그인↔홈이 `by`로만 이어짐 → `cycles(auto)` 빈 목록).
- [ ] **Step 2: 실행** → FAIL.
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 실행** → PASS.
- [ ] **Step 5: 커밋** `feat: 화면 지도 자동 이동 순환 판정 (#10)`

---

### Task 4: 알림

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/model/flowmap.py`
- Test: `tests/screen-spec/test_flowmap.py`

**Interfaces:**
- Produces: `Alert(rule: str, level: str, path: str, screen_id: str, text: str, message: str)`. `FlowMap.alerts`는 `lint.core.sort_key`와 같은 순서(`Issue(rule, level, path, message)`로 바꿔 정렬).
  - `to_issue(alert) -> Issue`.

알림 문장(`text`는 지도, `message`는 lint. 정확히 이 꼴):

| rule | 조건(§) | path | text | message |
|---|---|---|---|---|
| SS-20 | 현행 모델의 `next[].to`·`entry[].from`이 등록만 되고 `raw/`에 없음 | 그 현행 모델 | `{B}: 기획 없음` | SS-20의 기존 문장 그대로(`{B}는 등록만 되고 raw/에 아직 없다`). lint로 내지 않는다(아래) |
| SS-20 | 같은 자리가 `retired: true` 화면 | 그 현행 모델 | `{B}: 빠진 화면을 가리킴` | `{B}는 등록부에서 retired: true인 화면이다` |
| SM-01 | §5.5 | B의 현행 모델 | `고아` | `{B}로 들어오는 화면이 없다. 다른 화면의 next나 이 화면의 entry.from에 출발 화면을 적거나, 앱 밖 진입이면 entry.from에 external을 적는다` |
| SM-02 | §5.4 A.next에 B, B.entry에 A 없음 | B의 현행 모델 | `{A} → {B}: 진입에 없음` | `{A}의 다음 화면에 {B}가 있지만 {B}의 진입에 {A}가 없다` |
| SM-02 | §5.4 B.entry에 A, A.next에 B 없음 | A의 현행 모델 | `{A} → {B}: 다음 화면에 없음` | `{B}의 진입에 {A}가 있지만 {A}의 다음 화면에 {B}가 없다` |
| SM-03 | §5.3 | 요소 최소 ID의 현행 모델 | `{A} → … → {A}` (화살표 ` → `로 이음) | `사용자 행동 없이 자동 이동만으로 도는 순환이다: {경로}. 상태 전이에 사용자 행동(by)을 두거나 next 조건을 나눈다` |

- SS-20 알림은 지도 표에만 쓰고 `sm_map`이 Issue로 내지 않는다(lint SS-20은 `ss_model`이 이미 낸다). 같은 현행 모델·같은 대상은 한 번.
- 알림 `screen_id`는 표의 "화면" 칸: SS-20·SM-01·SM-02는 path의 화면, SM-03은 요소 최소 ID.
- 수준: 전부 `compat.WARNING`.

- [ ] **Step 1: 테스트** `test_alert_orphan`, `test_alert_orphan_external_start_excluded`, `test_alert_orphan_entry_only_counts_as_inbound`(B.entry.from에 A만 있고 A.next에 B 없음 → SM-02 하나, SM-01 없음), `test_alert_self_entry_only_is_orphan`, `test_alert_mismatch_both_directions`, `test_alert_mismatch_skipped_when_pending`, `test_alert_cross_app_same_rules`, `test_alert_ss20_current_only`(옛 판본 모델의 기획 없는 대상은 알림에 없음), `test_alert_cycle_message`. 각 테스트는 `(rule, path, text, message)` 튜플 목록 전체를 비교한다.
- [ ] **Step 2: 실행** → FAIL.
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 실행** → PASS.
- [ ] **Step 5: 커밋** `feat: 화면 지도 알림 (#10)`

---

### Task 5: 페이지 문자열과 지도 버전

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/map_cmd.py`
- Create: `tests/screen-spec/test_map_page.py`, `tests/screen-spec/test_map_version.py`, `tests/screen-spec/map-versions.txt`

**Interfaces:**
- Consumes: `flowmap.build`, `FlowMap`, `Node`, `Edge`, `Alert`.
- Produces:
  - `MAP_VERSION = "0.1.0"`, `MAP_REL = "wiki/화면-지도.md"`, `MARKER_RE = re.compile(r"<!-- screen-spec-map ([0-9]+\.[0-9]+\.[0-9]+) -->")`.
  - `body(fm: FlowMap, apps: list[str]) -> str` — 표식 줄부터 끝까지(§6.1). 끝은 `\n` 하나.
  - `page(body: str, today: datetime.date, old: str | None) -> str` — §6.3. `old`의 프론트매터 밖 본문이 `body`와 같고 `old`의 `updated`가 유효 날짜면 그 날짜, 아니면 `today`.
  - `split(text: str) -> tuple[dict | None, str | None, str]` — `(프론트매터 dict | None, 표식 버전 | None, 본문)`. 본문은 프론트매터 닫는 `---\n` 다음부터.

페이지 고정 문자열:
- 프론트매터: `---\ntags: [screen-map]\nupdated: YYYY-MM-DD\n---\n`.
- 본문 첫 줄 `<!-- screen-spec-map 0.1.0 -->`, 빈 줄, `# 화면 지도`, 빈 줄, `> \`screen-spec map\`이 만든 페이지다. 손으로 고치지 않는다. 연결의 정본은 각 화면 모델의 \`entry\`·\`next\`다.`
- 앱마다 `## <앱>` → `### 화면`(표 머리 `| 화면 ID | 이름 | 현행 버전 | 상태 |`) → `### 흐름`(mermaid). 앱이 설정 `apps`에 없지만 노드가 있으면 `apps` 뒤에 이름순.
- 상태 칸: `현행`(+ ` · 시작 화면`), `정리 전: <reason>`, `기획 없음`. 현행 버전 칸: `[[<doc_stem>]]`, 아니면 빈칸.
- `## 알림`(머리 `| 규칙 | 화면 | 내용 |`), `## 자동 이동 판정 불가`(`- <ID> <이름>: <이유>`), `## 빠진 화면`(`- <ID> <이름> (<앱>)`). 비면 `없음` 한 줄.
- mermaid: `flowchart TD`, 노드 ID `n_` + 화면 ID의 `-`를 `_`로(`n_A_001`), 라벨 `["A-001 스플래시"]`. 앱 밖 노드 `ext((앱 밖))`(진입 간선이 있는 앱만). 간선 `src -->|"라벨1<br>라벨2"| dst`. 다른 앱 노드는 `["H-001 홈 · <앱>"]`과 클래스 `other`. 클래스: `classDef unplanned stroke-dasharray: 5 5`, `classDef pending stroke-dasharray: 2 2`, `classDef other fill:#eee`, 해당 노드에 `class n_X unplanned` 줄(노드 ID 순). 앱 블록에는 그 앱 노드 전부와, 그 앱 노드에서 나가는 간선이 닿는 다른 앱 노드만 둔다.
- 이스케이프: mermaid 라벨은 `"`→`#quot;`, `<`→`#lt;`, `>`→`#gt;`, 줄바꿈→공백, 그 뒤 항목 사이 `<br>`. 표 칸은 `|`→`\|`, 줄바꿈→공백.

`test_map_version.py`: `test_renderer_version.py`와 같은 구조. `map_sources()`는 `scripts/screen_spec/model/flowmap.py`, `scripts/screen_spec/map_cmd.py`, `scripts/screen_spec/model/normal.py`, `scripts/screen_spec/lint/screens.py`, `scripts/screen_spec/lint/wk_sources.py`, `scripts/screen_spec/lint/ss_model.py`, `scripts/screen_spec/lint/ss_refs.py`, `scripts/screen_spec/lint/wiki.py`, `scripts/screen_spec/yamlio.py`, `scripts/screen_spec/lint/core.py`(구현 뒤 `flowmap`·`map_cmd`의 실제 import로 목록을 맞춘다). `map-versions.txt` 첫 줄은 이 목록과 규칙을 적은 `#` 주석.

- [ ] **Step 1: 테스트**
  - `test_example_body_snapshot`: 예제 저장소 `body`가 `tests/screen-spec/snapshots/map-example.md`와 같다(처음 실행에서 스냅숏을 만들고 눈으로 §6.1과 대조해 커밋).
  - `test_deterministic`: 두 번 → 같은 문자열.
  - `test_updated_kept_when_body_same`, `test_updated_today_when_body_differs`, `test_bad_existing_updated`(Review Focus 4).
  - `test_label_escaping`(Review Focus 3), `test_empty_sections_say_none`, `test_cross_app_node_drawn_in_source_block`, `test_links_outside_fence`(`wiki.visible_lines`로 본 링크에 `[[A-001-스플래시-기획-v0.0.1]]`가 있다).
  - `test_split_roundtrip`: `split(page(body, d, None))` → `({"tags": ["screen-map"], "updated": d}, "0.1.0", body)`.
  - `test_map_version.py`: `test_sources_exist`, `test_record_is_current`(digest가 마지막 줄과 같고 버전이 `MAP_VERSION`. 실패 메시지에 새 digest).
- [ ] **Step 2: 실행** → FAIL.
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 실행** → PASS.
- [ ] **Step 5: 커밋** `feat: 화면 지도 페이지 생성 (#10)`

---

### Task 6: `screen-spec map` 명령

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/map_cmd.py`, `plugins/screen-spec/scripts/screen_spec/cli.py`
- Test: `tests/screen-spec/test_map_cmd.py`

**Interfaces:**
- Produces: `map_cmd.run(root, check: bool, today: datetime.date | None = None) -> tuple[list[str], int]` — `today=None`이면 `datetime.date.today()`. 종료 코드는 `오류`나 `갱신 필요` 줄이 있으면 1.
- CLI: `screen-spec map [--root R] [--check]`. render 분기와 같이 `root.is_dir()` 확인, `sys.stdout.reconfigure(errors="backslashreplace")`, 줄 출력, 종료 코드 반환.

순서와 `오류` 줄(정확한 메시지):
1. 설정 없음 → `outfile.line("오류", compat.CONFIG_FILE, ctx.config_error)`.
2. `wiki.state(ctx) != STATE_READY` → `("오류", "wiki/", "위키가 초기화되지 않았다. screen-spec init 또는 sync를 먼저 실행한다")`.
3. `flowmap.build(ctx) is None` → `("오류", "screen-ids.yaml", "등록부를 읽을 수 없어 지도를 만들지 않았다")`.
4. 기존 `MAP_REL`이 있고 표식이 없음 → `("오류", MAP_REL, "screen-spec map이 만든 페이지가 아니다(표식 없음). 옮긴 뒤 다시 실행한다")`.
5. 표식 버전 > `MAP_VERSION`(`compat.version_key`) → `("오류", MAP_REL, f"더 새 플러그인({v})이 만든 지도다. 플러그인을 업데이트한다")`. `--check`에서도.
6. 계산·페이지 만들기 예외 → `("오류", MAP_REL, outfile.exc_line(exc))`, 기존 파일 유지.
7. 그 밖에는 `outfile.write(root, MAP_REL, page(...).encode("utf-8"), check)`.

- [ ] **Step 1: 테스트** `test_create_then_keep`(첫 실행 `생성`, 둘째 `유지`), `test_update`, `test_check_reports_needed`(쓰지 않고 `갱신 필요`, 코드 1), `test_refuse_unmarked`, `test_refuse_newer`(check·비check 모두), `test_wiki_uninit`, `test_registry_missing`(Review Focus 5), `test_exception_keeps_old`(`flowmap.build`를 mock으로 예외 → 기존 바이트 그대로), `test_symlink_refused`, `test_cli_map`(하위 프로세스 `CLI + ["map", "--root", root]`, stderr 빈 문자열).
- [ ] **Step 2: 실행** → FAIL.
- [ ] **Step 3: 구현**.
- [ ] **Step 4: 실행** → PASS.
- [ ] **Step 5: 커밋** `feat: screen-spec map 명령 (#10)`

---

### Task 7: 예제 지도와 make_repo 지도 갱신

**Files:**
- Create: `plugins/screen-spec/docs/examples/wiki/화면-지도.md`
- Modify: `tests/screen-spec/lintcase.py:72-104`, 깨지는 기존 테스트

**Interfaces:**
- Produces: `make_repo(tmp, edits=None, *, git=True, subdir=None, wiki=True, src=EXAMPLE, map=True)`. `map=True`이고 대상에 `wiki/`가 있으면 edits 적용 뒤 `map_cmd.run(dest, False, MAP_DATE)`를 부른다(`MAP_DATE = datetime.date(2026, 11, 30)`, 예제 지도의 `updated`와 같다). git이면 `git add -A` 다음에 부르고 다시 `git add -A` 한 뒤 커밋한다(새 파일이 `ctx.files`에 잡히게). 출력 줄과 실패는 무시한다.

- [ ] **Step 1:** 예제 저장소에서 `python3 plugins/screen-spec/bin/screen-spec map --root plugins/screen-spec/docs/examples`로 지도를 만들고 `updated`를 `2026-11-30`으로 맞춘다. 예제 lint: `screen-spec lint --root plugins/screen-spec/docs/examples` 결과가 `BASE_OUT`과 같고 SM 줄 없음.
- [ ] **Step 2:** `test_map_cmd.py`에 `test_example_map_is_current`(예제 저장소에 `map_cmd.run(EXAMPLE, True, MAP_DATE)` → `유지`) 추가.
- [ ] **Step 3:** `make_repo`에 `map` 인자 구현.
- [ ] **Step 4:** SM 규칙이 아직 없으므로 기존 테스트 결과는 그대로여야 한다. 예제 트리에 지도 파일이 하나 더 생겨 깨지는 테스트(파일 목록·WK 링크 수 비교 등)가 있으면 그 기대값만 고친다.
- [ ] **Step 5:** `python3 -m unittest discover -s tests/screen-spec` → 전부 PASS.
- [ ] **Step 6: 커밋** `test: 예제 화면 지도와 make_repo 지도 갱신 (#10)`

---

### Task 8: lint SM-01~04

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/lint/sm_map.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/lint/__init__.py`
- Test: `tests/screen-spec/test_lint_sm.py`

**Interfaces:**
- Consumes: Task 7의 `make_repo(map=)`, `flowmap.build`, `flowmap.to_issue`, `map_cmd.body`, `map_cmd.split`, `map_cmd.MAP_VERSION`, `MAP_REL`.
- Produces: `sm_map.check(ctx) -> Iterable[Issue]`. `wiki.state(ctx) != STATE_READY`이거나 `build(ctx) is None`이면 아무것도 내지 않는다. SM-01~03은 `alerts` 중 `rule.startswith("SM-")`만.

SM-04(§7.4, path `wiki/화면-지도.md`, 정확한 메시지):

| 경우 | 수준 | message |
|---|---|---|
| 파일 없음 | WARNING | `화면 지도가 없다. screen-spec map으로 만든다` |
| 표식 없음 | ERROR | `screen-spec map이 만든 페이지가 아니다(표식 없음). 옮긴 뒤 screen-spec map을 실행한다` |
| 표식 < MAP_VERSION | WARNING | `플러그인이 바뀌어 지도 모양이 바뀌었다(지도 {v}, 지금 {MAP_VERSION}). screen-spec map을 다시 실행한다` |
| 표식 = 이고 본문 다름 | ERROR | `지도가 화면 모델과 어긋난다. screen-spec map을 실행한다` |
| 표식 > MAP_VERSION | WARNING | `더 새 플러그인({v})이 만든 지도다. 비교하지 않았다` |

- 파일 읽기는 `ctx.read_wiki_text`. 읽기 실패는 ERROR `지도를 읽을 수 없다: {이유}`.

- [ ] **Step 1: 테스트** SM-01~03 각 한 사례(`lintcase.lint(root, base, rules=("SM-",))`의 Counter 비교), SM-04 다섯 경우, `test_sm_silent_without_registry`, `test_sm_silent_when_wiki_uninit`, `test_updated_only_difference_is_fresh`. 지도 파일을 직접 다루는 SM-04 테스트는 `make_repo(..., map=False)`와 edits로 지도를 넣고 뺀다. `test_example_has_fresh_map`(예제 lint 전체 줄에 SM 없음)을 `test_lint_example.py`에 더한다.
- [ ] **Step 2: 실행** → FAIL.
- [ ] **Step 3: 구현** 그리고 `RULES.append(sm_map.check)`를 `ds_ready.check` 뒤에.
- [ ] **Step 4: 실행** 새 테스트 PASS. 전체 실행에서 남는 실패는 SM-01~03 줄이 새로 생긴 사례다(`make_repo`가 지도를 갱신하므로 SM-04는 나지 않는다). 하나씩 보고, 사례 의도와 맞으면 기대값에 더한다. 고친 테스트 목록을 커밋 메시지 본문에 적는다. 그 뒤 `python3 -m unittest discover -s tests/screen-spec` 전부 PASS.
- [ ] **Step 5: 커밋** `feat: 화면 지도 lint SM-01~SM-04 (#10)`

---

### Task 9: 완료 조건 예제 앱

**Files:**
- Create: `tests/screen-spec/fixtures/screen-map/` (대상 저장소 트리: 설정, `screen-ids.yaml`, `raw/`, `wiki/`)
- Create: `tests/screen-spec/test_map_example.py`

fixture 화면(앱 `shop` 하나, 마지막 하나만 앱 `admin`):

| ID | 이름 | 모델 | 담는 경우 |
|---|---|---|---|
| A-001 | 스플래시 | 0.2, `entry.from: [external]`과 `[M-001]`, `next` → A-002·M-001, 기본 상태 자동 `to: next` | 시작 화면 |
| A-002 | 로그인 | 0.2, `entry.from: [A-001]`, `next` → H-001·S-002, 전이는 모두 `by` 있음 | 기획 없는 다음 화면(H-001) |
| H-001 | 홈 | 등록만 | SS-20 |
| M-001 | 점검 | 0.2, 자동 `to: next` → A-001, `entry.from: [A-001]` | 자동 순환 A-001 → M-001 → A-001 |
| P-001 | 프로필 | 0.2, `entry.from: []`, 아무 데서도 안 옴 | 고아 |
| S-001 | 설정 | 0.2, `entry.from: [A-002]`(A-002.next에 없음), `next` → S-002 | SM-02 `A-002 → S-001: 다음 화면에 없음` |
| S-002 | 알림 설정 | 0.2, `entry.from: [S-001]`(A-002가 없음), A-002.next에 있음 | SM-02 `A-002 → S-002: 진입에 없음` |
| L-001 | 레거시 | 0.1 | 판정 불가 |
| D-001 | 초안 | `raw/`에만, sources 없음 | 정리 전 |
| X-001 | 옛 화면 | `retired: true` | 빠진 화면 |
| Z-001 | 관리자 | 앱 `admin`, `entry.from: [external]` | 다른 앱 블록 |

(빌더는 이 표의 경우를 모두 담는 한 `when` 문장과 요소를 자유롭게 정한다. 각 화면은 SS·WK 오류 없이 lint를 통과해야 한다.)

- [ ] **Step 1: 테스트** `test_expected_graph`(노드 상태·reason·start, `auto`, `unknown`, `retired`가 기대 값과 같다), `test_expected_alerts`(`(rule, screen_id, text)` 목록 전체가 기대 목록과 같다), `test_expected_lint`(`lintcase.lint(root, None, rules=("SM-", "SS-20"))` Counter가 기대와 같고, 오류 수준은 없다), `test_page_snapshot`(`snapshots/map-fixture.md`).
- [ ] **Step 2: 실행** → fixture가 SS·WK 오류를 내면 fixture를 고친다.
- [ ] **Step 3: 실행** → PASS.
- [ ] **Step 4: 커밋** `test: 화면 지도 완료 조건 예제 앱 (#10)`

---

### Task 10: 문서

**Files:**
- Modify: `plugins/screen-spec/docs/storage-rules.md`(그리고 `docs/screen-spec/storage-rules.md`가 같은 내용의 사본이면 같이), `plugins/screen-spec/docs/install.md`, `plugins/screen-spec/docs/wiki-rules.md`, `plugins/screen-spec/skills/ingest/SKILL.md`, `plugins/screen-spec/templates/target/wiki/index.md`
- Test: 기존 문서 테스트(`test_docs_model.py`, `test_wiki_skills.py`, `test_no_reference_strings.py`)

- [ ] **Step 1:** storage-rules §3 표의 `(내용은 #10이 정한다)`를 `(내용과 명령은 [install.md](install.md) "화면 지도")`로. §9에 "화면 지도 검사 (SM)" 표: SM-01~04, 각 한 줄 뜻·수준(§5.7, §7.4), "기획 없는 다음 화면은 SS-20" 한 줄.
- [ ] **Step 2:** install.md "화면 지도" 절: `screen-spec map [--check]`, 출력 줄, 표식과 덮어쓰지 않는 두 경우, `updated` 규칙, CI 예 `screen-spec map --check`.
- [ ] **Step 3:** wiki-rules ingest 끝 단계와 ingest SKILL "끝낸다"에 "`screen-spec map`을 실행한다. 지도 페이지는 손으로 고치지 않는다". wiki-rules index 규칙에 "개요에 `[[화면-지도]]` 줄을 둔다". `templates/target/wiki/index.md` 개요에 `- [[화면-지도]] — 화면 목록과 흐름` 줄.
- [ ] **Step 4:** 전체 테스트 PASS. `test_init_wiki.py` 등 init 스냅숏이 index 템플릿을 비교하면 기대값을 갱신한다.
- [ ] **Step 5: 커밋** `docs: 화면 지도 명령과 SM 규칙 (#10)`
