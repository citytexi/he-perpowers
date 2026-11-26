# #6 PR 2: 위키 생성 파일 장치와 위키 lint(WK) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 범용 위키 규칙을 생성 파일(`wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md`)로 대상 저장소에 배포·갱신하는 장치(`screen-spec sync`, 목록 파일, init 확장)를 만들고, `screen-spec lint`에 WK-00~WK-12를 더한다.

**Architecture:** 생성 내용은 `wikigen.py`가 (플러그인 원본, 정규화한 `wiki.*` 설정)만으로 만든다. 목록 파일 입출력은 `manifest.py`, 덮어쓰기 판정은 `sync_cmd.py`의 동작 표(설계 5.2 행 0~6)가 맡고, init은 같은 생성기로 없는 파일만 만든다. WK 규칙은 PR 1의 lint 패키지에 규칙 모듈로 더하고, 페이지 분류·링크 해석은 `lint/wiki.py`가 공유한다.

**Tech Stack:** Python 3.10+ 표준 라이브러리, 동봉 PyYAML(`screen_spec.yamlio`), git, unittest.

**Spec:** `docs/superpowers/specs/2026-11-25-llm-wiki-port-design.md`. 이 PR 범위는 4.4의 PR 2 행이다: 5.1(스킬 제외), 5.2 전체, 5.3의 `--notes`·페이지 분류·링크 해석·WK-00~WK-12, 5.6(wiki-rules·wiki-conventions·템플릿 내용), 5.8의 WK fixture·`test_example_generated`·init·sync·compat 테스트, 7의 install.md·storage-rules 갱신. 선행 결과는 PR #14 본문 "이 PR에서 정한 것"이다.

## Global Constraints

- PR 1 계획의 Global Constraints를 그대로 따른다: Python 3.10+, YAML은 `screen_spec.yamlio`만 거친다. 출력 형식은 `<ID>\t<수준>\t<경로>\t<메시지>`이고 정렬은 경로, ID, 메시지 순이다. NFC 비교, git 호출 규칙, `sys.dont_write_bytecode = True`도 같다.
- 수준 문자열은 `compat.ERROR`, `compat.WARNING`, `compat.NOTE`(`"참고"`)다. `참고`는 `--notes`일 때만 출력하고, 종료 코드에 세지 않는다.
- 생성 파일 내용은 (원본, 정규화한 설정)만으로 정한다. 플러그인 버전, 날짜, 경로를 넣지 않는다. 줄 끝은 LF다. 같은 입력이면 바이트까지 같다.
- 도구는 목록 파일에 없는 파일, 사람이 고친 생성 파일, 더 새 플러그인이 쓴 파일을 덮어쓰거나 지우지 않는다(설계 2 반목표).
- 대상 저장소 밖을 가리키는 심볼릭 링크로는 쓰지 않는다. 생성 파일 경로 자체가 심볼릭 링크여도 쓰지 않는다.
- 이 PR은 스킬 `ingest`·`query`·`lint`, 시나리오(PR 3), `oq`·WK-13(PR 4)을 만들지 않는다. `plugin.json`의 `version`은 올리지 않는다. 릴리스는 PR 1~3을 묶어 따로 한다.
- 브랜치는 `feature/6-wiki-generated-lint`다. 커밋은 Conventional Commits 형식이고, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`를 붙인다. PR 본문에는 `Refs #6`을 적는다.
- 테스트 실행 명령은 `python3 -m unittest discover -s tests/screen-spec`다. 각 태스크는 끝날 때 전체 스위트가 통과해야 한다.

## 이 계획에서 정하는 것 (설계가 빌더에게 남겼거나 열어 둔 값)

1. **설정 의존 절 표기**: `docs/wiki-conventions.md` 안에 줄 단위 표지를 둔다. 생성기가 표지를 풀고, 표지 줄은 지운다.
   - `<!-- screen-spec:if private_pages -->` … `<!-- screen-spec:end -->`
   - `<!-- screen-spec:if not mask_names -->` … `<!-- screen-spec:end -->` (키는 `private_pages`, `mask_names`. 중첩은 없다)
   - `<!-- screen-spec:impl_paths -->`: 이 한 줄을 바꾼다. 비면 "이 저장소는 구현 문서 경로를 지정하지 않았다.", 있으면 경로마다 `` - `<경로>` `` 한 줄이다.
   - 모르는 표지, 짝이 없는 `if`나 `end`가 있으면 생성기가 `ValueError`를 낸다(플러그인 버그다).
2. **`wiki/CLAUDE.md` 원본 위치**: `templates/wiki-claude.md`.
3. **은퇴 목록 형식**: `templates/retired.yaml` = `retired: []`(대상 저장소 기준 경로 목록).
4. **설정 지문**: 정규화한 설정에서 값이 기본값과 다른 키만 모은 매핑(`impl_paths` 기본 `[]`, `mask_names`·`private_pages` 기본 `false`, 모두 기본값이면 `{}`)을 `json.dumps(..., sort_keys=True, ensure_ascii=False, separators=(",", ":"))`로 직렬화한 UTF-8 sha256 hex. 기본값인 키를 빼는 까닭: 나중에 `wiki.*` 키를 기본값으로 더해도 기존 저장소의 `config_sha256`이 그대로라서 플러그인 업데이트가 WK-09 오류를 만들지 않는다(설계 반목표 "플러그인 업데이트만으로 기존 대상 저장소의 lint 결과가 예고 없이 바뀐다"를 막는다). 새 키는 기본값 표에 기본값만 더한다. 지문 값은 테스트에 고정한다.
5. **목록 파일 직렬화**: 머리 주석 한 줄, `manifest_version: 1`, `files:` 아래 경로마다 흐름 매핑 한 줄(키 정렬)을 둔다. 값은 `yamlio.dump_flow`(JSON 문법. JSON은 YAML 흐름 문법의 부분집합이다)로 쓴다. 경로는 NFC로 정렬한다. 모르는 최상위 키는 `files:` 뒤에 키 정렬로 쓴다.
6. **행 3의 `plugin_version`**: 해시와 지문이 맞으면 목록 항목을 바꾸지 않는다. 버전만 옛것이어도 바꾸지 않는다. 설계의 "내용을 실제로 다시 쓸 때만 바뀐다"를 따르되, 목록에 새로 등록할 때도 현재 버전을 적는다(설계 문장은 그대로 둔다). 항목이 없거나 해시·지문이 다르면 현재 버전으로 등록한다.
7. **`--force` 거부 조건**: 덮어쓰는 것은 git이 추적하는 파일(`git ls-files`)이고 지금 내용(LF 기준)이 `HEAD:./<경로>` blob과 같을 때뿐이다. 그 밖(커밋하지 않은 변경, 추적 전 파일, git이 무시하는 파일, 커밋이 없는 저장소)은 거부한다. git 저장소가 아니면 커밋 여부를 알 수 없으므로 거부한다. `git status`는 assume-unchanged·skip-worktree·낡은 fsmonitor에서 변경을 놓치므로 판정에 쓰지 않고 거부 이유를 고르는 데만 쓴다(`-unormal --ignored=matching`). diff(`git diff --no-textconv HEAD -- <경로>`)나 이유는 stderr에 쓴다. stdout은 줄 형식을 지킨다.
8. **변화 없는 파일**: sync는 줄을 내지 않는다. 출력이 비고 종료 코드가 0이면 "이미 최신"이다.
9. **설정 `wiki.*` 값 형식 오류**: 새 규칙 **WK-14**(오류, `screen-spec.config.yaml`)를 둔다. `impl_paths`가 문자열 목록이 아니거나 정규화에 실패한 경우, `private_pages`·`mask_names`가 불리언이 아닌 경우다. 이때 WK-04·WK-09·WK-10은 돌지 않는다. sync는 아무것도 쓰지 않고 오류로 끝난다. init은 생성 파일을 만들지 않고 `알림`을 낸다. SS-00은 storage-rules 소관이라 넓히지 않고, 규칙 ID를 하나 더하는 쪽을 골랐다(확장성).
10. **소유 파일의 날짜**: `templates/target/` 안 `.md` 파일의 `__TODAY__`를 init 실행일(`date.today().isoformat()`)로 바꿔 쓴다. 다른 파일은 바이트 그대로 복사한다.
11. **WK-01 이메일 오탐**: 도메인의 마지막 조각이 `png|jpg|jpeg|gif|svg|webp|pdf|md|yaml|yml`이면 이메일로 보지 않는다(`logo@2x.png`).
12. **PR 1 사례 테스트와 예시 위키**: 예시에 위키가 생기면 SS 사례(파일 이동·삭제)가 WK 줄도 만든다. `lintcase.lint`의 기본값은 `SS-`·`LINT-ERR` 줄만 남기고, WK 사례와 예시 전체 검사는 `rules=None`으로 모든 줄을 본다.

## Review Focus

1. **Windows `core.autocrlf` 체크아웃**: 생성 파일과 목록 파일이 CRLF로 바뀌어도 sync는 아무것도 쓰지 않아야 하고, WK-09도 아무것도 내지 않아야 한다. Task 4와 Task 9에서 고정한다.
2. **사람이 고친 생성 파일에 `--force`**: 내용이 HEAD에 커밋된 내용과 다르면(커밋하지 않은 변경, git status에 보이지 않는 변경 포함) `--force`여도 덮어쓰지 않아야 한다. HEAD와 같으면 덮어쓴다. Task 4에서 고정한다.
3. **이미지 파일명 `logo@2x.png`**: WK-01 이메일로 잡히면 안 된다. 버전·날짜·짧은 `token: x`도 마찬가지다. Task 6에서 고정한다.
4. **설정 `wiki.*` 형식 오류**: `impl_paths: docs`(문자열), `private_pages: "yes"` 같은 값에서 traceback이 나면 안 된다. lint는 WK-14, sync는 `오류`를 낸다. Task 4와 Task 6에서 고정한다.
5. **macOS NFD 파일명 위키 페이지**: NFD로 저장한 `concepts/` 페이지를 NFC 링크로 찾아야 하고, WK-03·WK-05가 나오면 안 된다. Task 7에서 고정한다.

---

## 파일 구조

플러그인 경로는 `plugins/screen-spec/` 기준이다.

| 파일 | 책임 |
|---|---|
| `scripts/screen_spec/yamlio.py` (수정) | `dump_flow` |
| `scripts/screen_spec/compat.py` (수정) | `version_key`, `is_newer` |
| `scripts/screen_spec/fsutil.py` (새) | init·sync 공용: 존재 판정, 저장소 안 판정, `.gitignore` 판정과 줄 추가 (init_cmd에서 옮김) |
| `scripts/screen_spec/wikigen.py` (새) | 설정 정규화, 지문, 표지 렌더링, 생성 파일 내용 |
| `scripts/screen_spec/manifest.py` (새) | 목록 파일 읽기·쓰기, LF 해시 |
| `scripts/screen_spec/sync_cmd.py` (새) | `screen-spec sync` |
| `scripts/screen_spec/init_cmd.py` (수정) | 소유 파일, 생성 파일(행 2), 목록 파일, `personal-private` 무시 줄 |
| `scripts/screen_spec/cli.py` (수정) | `sync`, `lint --notes` |
| `scripts/screen_spec/lint/wiki.py` (새) | 위키 상태(WK-00 판정), 페이지 분류, 프론트매터, 링크 추출·해석 |
| `scripts/screen_spec/lint/wk_pages.py` (새) | WK-00, 01, 02, 11, 12, 14 |
| `scripts/screen_spec/lint/wk_links.py` (새) | WK-03, 04, 05, 07 |
| `scripts/screen_spec/lint/wk_sources.py` (새) | WK-06, 08 |
| `scripts/screen_spec/lint/wk_gen.py` (새) | WK-09, 10 |
| `docs/wiki-rules.md`, `docs/wiki-conventions.md` (새) | 운영 규칙, 데이터 계약 원본 |
| `templates/wiki/*.md`, `templates/wiki-claude.md`, `templates/retired.yaml` (새) | 생성 원본 |
| `templates/target/wiki/**` (교체) | 소유 파일 |
| `docs/examples/wiki/**` (새) | 예시 위키 |
| `docs/install.md`, `docs/storage-rules.md`, `skills/init/SKILL.md` (수정) | 문서 |
| `tests/screen-spec/lintcase.py` (수정) | `rules` 거르기, `wiki=` 옵션, `with_settings` |
| `tests/screen-spec/test_wikigen.py`, `test_manifest.py`, `test_sync.py`, `test_init_wiki.py`, `test_lint_wk_pages.py`, `test_lint_wk_links.py`, `test_lint_wk_sources.py`, `test_lint_wk_gen.py` (새) | 태스크별 테스트 |

이 문서 안에서만 쓰는 경로 약어:
- `MAN` = `wiki/.screen-spec-generated.yaml`, `CONV` = `wiki/conventions.md`, `LOCAL` = `wiki/conventions.local.md`, `IDX` = `wiki/index.md`, `OQ` = `wiki/synthesis/open-questions.md`, `CFG` = `screen-spec.config.yaml`
- `MD` = `raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md`
- `SRC` = `wiki/sources/A-001-스플래시-기획-v0.0.1.md`, `CON` = `wiki/concepts/A-001-스플래시.md`

---

### Task 1: 기반 함수 (yamlio 쓰기, 버전 비교, 목록 파일)

**Files:**
- Modify: `scripts/screen_spec/yamlio.py`, `scripts/screen_spec/compat.py`
- Create: `scripts/screen_spec/manifest.py`
- Test: `tests/screen-spec/test_manifest.py`

**Interfaces:**
- Produces:
  ```python
  # yamlio
  def dump_flow(value) -> str   # json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
  # compat
  def version_key(v: str) -> tuple[int, int, int] | None   # "0.2.0" → (0,2,0). 형식이 X.Y.Z가 아니면 None
  def is_newer(v: str, than: str) -> bool                    # version_key 비교. v를 읽을 수 없으면 True(모르는 것은 더 새것으로 본다)
  # manifest
  MANIFEST = "wiki/.screen-spec-generated.yaml"
  MANIFEST_VERSION = 1
  class ManifestError(Exception): ...     # 읽을 수 없음, 최상위가 매핑 아님, manifest_version이 정수 아님, files가 매핑 아님
  @dataclass
  class Manifest:
      version: int
      files: dict[str, dict]   # 경로(NFC) → {"plugin_version", "sha256", ["config_sha256"], 모르는 키...}
      extra: dict              # 모르는 최상위 키
  def lf_sha256(data: bytes) -> str          # b"\r\n" → b"\n" 뒤 sha256 hex
  def load(root: Path) -> Manifest | None    # 없으면 None
  def dumps(m: Manifest) -> str
  def empty() -> Manifest                     # version=MANIFEST_VERSION, files={}, extra={}
  ```

- [ ] **Step 1: 실패하는 테스트를 쓴다** (`test_manifest.py`)
  - `test_lf_sha256`: `lf_sha256(b"a\r\nb\n") == lf_sha256(b"a\nb\n")`이고, `b"a\nb"`의 값과는 다르다.
  - `test_round_trip_preserves_unknown`: 최상위 `future: {x: 1}`과 항목 키 `note: "n"`이 든 목록 파일을 `load` → `dumps` → `load`해도 둘 다 남는다.
  - `test_dumps_deterministic`: 항목 순서를 뒤집어 만든 두 `Manifest`의 `dumps`가 같다. 첫 줄은 `# screen-spec sync가 관리한다. 고치지 않는다`다. 항목 줄은 `  wiki/CLAUDE.md: {"plugin_version": "0.1.0", "sha256": "…"}` 모양이다.
  - `test_load_errors`: `files: []`, `manifest_version: "1"`, YAML 깨짐에서 `ManifestError`가 나고, 메시지는 한 줄이다.
  - `test_is_newer`: `is_newer("0.10.0", "0.9.9")`가 참, `is_newer("0.1.0", "0.1.0")`이 거짓, `is_newer("x", "0.1.0")`이 참이다.
- [ ] **Step 2: 실패를 확인한다.** `python3 -m unittest discover -s tests/screen-spec -k manifest`를 실행한다. 기대: FAIL(`ModuleNotFoundError: screen_spec.manifest`).
- [ ] **Step 3: 구현한다.** 위 인터페이스대로 만든다. `load`는 `yamlio.load_text_strict`로 읽고, `READ_ERRORS`를 `ManifestError(yamlio.error_line(exc))`로 바꾼다. 경로 키는 NFC로 정규화한다.
- [ ] **Step 4: 통과를 확인한다.** 같은 명령과 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: 생성 목록 파일 입출력과 플러그인 버전 비교"`

---

### Task 2: 생성기와 최소 원본

**Files:**
- Create: `scripts/screen_spec/wikigen.py`
- Create: `templates/wiki-claude.md`, `templates/retired.yaml`, `docs/wiki-conventions.md`(이 태스크에서는 표지 셋과 §1~§8 제목만 둔다. 본문은 Task 3에서 채운다), `templates/wiki/{source,concept,entity,synthesis-analysis,synthesis-lint,screen}.md`(같은 방식으로 프론트매터와 제목만 둔다)
- Modify: `scripts/screen_spec/init_cmd.py`(`normalize_impl_paths`가 `wikigen`을 감싸게 한다)
- Test: `tests/screen-spec/test_wikigen.py`

**Interfaces:**
- Consumes: `manifest.lf_sha256`.
- Produces:
  ```python
  class WikiSettingsError(ValueError): ...
  @dataclass(frozen=True)
  class WikiSettings:
      impl_paths: tuple[str, ...] = ()
      private_pages: bool = False
      mask_names: bool = False
      @property
      def needs_private_dir(self) -> bool    # private_pages or mask_names
  def normalize_impl_paths(paths) -> list[str]           # PR 1 init_cmd 규칙 그대로. 실패하면 WikiSettingsError
  def settings_from_config(cfg: dict | None) -> WikiSettings  # wiki 블록이 없거나 키가 없으면 기본값. 형식 오류면 WikiSettingsError
  def fingerprint(s: WikiSettings) -> str                # "이 계획에서 정하는 것" 4
  def render(text: str, s: WikiSettings) -> str          # 표지 처리. 오류면 ValueError
  def generate(s: WikiSettings) -> dict[str, bytes]      # 대상 경로 → LF 바이트. 정렬된 dict
  CONFIG_DEPENDENT = frozenset({"wiki/conventions.md"})
  def retired() -> list[str]                             # templates/retired.yaml
  PRIVATE_DIR = "wiki/personal-private/"
  ```
  `generate` 키: `wiki/CLAUDE.md`(← `templates/wiki-claude.md`), `wiki/conventions.md`(← `render(docs/wiki-conventions.md)`), `wiki/templates/<이름>.md`(← `templates/wiki/<이름>.md`. `templates/wiki/` 아래 `.md` 전부다).
- `init_cmd.normalize_impl_paths`는 이름과 `InitError`를 유지한다(PR 1 테스트가 쓴다). 안에서 `wikigen.normalize_impl_paths`를 부르고 `WikiSettingsError`를 `InitError`로 바꾼다.

- [ ] **Step 1: 테스트를 쓴다** (`test_wikigen.py`)
  - `test_render_markers`: 문자열 `"a\n<!-- screen-spec:if private_pages -->\nP\n<!-- screen-spec:end -->\n<!-- screen-spec:if not private_pages -->\nN\n<!-- screen-spec:end -->\n<!-- screen-spec:impl_paths -->\nz\n"`를 렌더링한다. 기본 설정이면 결과는 `"a\nN\n이 저장소는 구현 문서 경로를 지정하지 않았다.\nz\n"`다. `private_pages=True, impl_paths=("app/docs/",)`이면 결과는 ``"a\nP\n- `app/docs/`\nz\n"``다.
  - `test_render_errors`: 짝 없는 `if`, 짝 없는 `end`, `if unknown_key`에서 `ValueError`가 난다.
  - `test_settings_from_config`: `None`과 `{}`, `{"wiki": {}}`는 기본값이다. `{"wiki": {"impl_paths": ["./a", "a/"]}}`의 `impl_paths`는 `("a/",)`다. `impl_paths: "a"`, `[1]`, `[".."]`, `private_pages: "yes"`는 `WikiSettingsError`다.
  - `test_generate_deterministic_and_lf`: 같은 설정으로 두 번 만든 결과가 바이트까지 같다. 어느 값에도 `b"\r"`와 `compat.plugin_version()`의 바이트가 없고, 남은 `b"<!-- screen-spec:"` 표지도 없다.
  - `test_only_conventions_depends_on_config`: 기본 설정과 `WikiSettings(("x/",), True, True)`로 만든 결과를 비교하면, 다른 키는 `{"wiki/conventions.md"}`뿐이다.
  - `test_fingerprint`: `impl_paths` 순서만 다른 두 원본을 정규화한 뒤의 지문이 같다. `mask_names`만 다르면 지문이 다르다.
- [ ] **Step 2: 실패를 확인한다.** `-k wikigen`을 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** 원본 파일의 CRLF는 LF로 바꿔 읽는다. 원본 폴더는 `compat.PLUGIN_ROOT` 기준이다.
- [ ] **Step 4: 통과를 확인한다.** `-k wikigen -k init`과 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: 위키 생성 파일 생성기"`

---

### Task 3: 위키 규칙·계약·템플릿 내용

**Files:**
- Create: `docs/wiki-rules.md`
- Fill: `docs/wiki-conventions.md`, `templates/wiki-claude.md`, `templates/wiki/*.md`
- Test: `tests/screen-spec/test_wikigen.py`(내용 테스트 추가)

참고 원본은 참고 위키 저장소의 파일이다. 다음 명령으로 받는다: `gh api repos/citytexi/team-yg-pesonal-agent/contents/<경로> -H "Accept: application/vnd.github.raw"`. 경로는 `wiki/CLAUDE.md`, `wiki/conventions.md`, `wiki/templates/*.md`이고, 파일은 세션 임시 폴더에 둔다. 무엇을 옮기고 바꾸고 지울지는 설계 5.6이 정본이다. 문장은 빌더가 쓴다(설계 8).

**Interfaces:**
- Produces: `docs/wiki-rules.md`의 `##` 제목 목록(PR 3 스킬이 절 이름으로 가리킨다). 순서대로 다음과 같다. `디렉터리 구조`, `공통 규칙`, `근거 우선순위`, `판본 상태 작업`, `페이지 생성 기준`, `파일명`, `ingest`, `query`, `lint`, `페이지 템플릿 공통 규약`, `open-questions`, `이미지`, `확장성 경로`, `index와 log`.
- Produces: `docs/wiki-conventions.md`의 §1~§8 제목(`## 1. 계층과 신뢰도` … `## 8. 개인정보`). 표지는 §6에 `impl_paths` 하나, §8에 `if private_pages`·`if mask_names` 블록(켜졌을 때 문장)과 둘 다 꺼졌을 때 문장을 둔다. `if not` 둘을 연달아 두면 된다. 맨 위에는 "이 파일은 `screen-spec sync`가 만든다. 프로젝트 규칙은 `conventions.local.md`에 적는다" 문장을 둔다.
- Produces: `templates/wiki-claude.md` 내용. 설계 5.1 표의 `wiki/CLAUDE.md` 행 네 가지를 담는다. 같은 생성 안내 문장도 넣는다.

- [ ] **Step 1: 내용 테스트를 쓴다**
  - `test_rules_headings`: `wiki-rules.md`의 `## ` 제목 목록이 위 목록과 순서까지 같다.
  - `test_conventions_variants`: 기본 설정으로 만든 `wiki/conventions.md`에는 "이 저장소는 구현 문서 경로를 지정하지 않았다"가 있고, `personal-private`와 `PM-A`는 없다. `WikiSettings(("app/docs/",), True, True)`로 만들면 `` `app/docs/` ``, `wiki/personal-private/`, `PM-A`, `DES-A`가 모두 있다. 두 경우 모두 `conventions.local.md`, `screen-spec sync`, `python3 <체크아웃>/plugins/screen-spec/bin/screen-spec lint --root`가 있다.
  - `test_templates`: `templates/wiki/`의 파일 이름 집합이 `{source, concept, entity, synthesis-analysis, synthesis-lint, screen}.md`와 같다. 각 파일의 프론트매터는 `yamlio.load_text`로 읽히고, `tags` 첫 원소는 각각 `source`, `concept`, `entity`, `synthesis`, `synthesis`, `concept`이다. `tags` 원소는 2개 이하다(종류만 적는다). `source.md`와 `concept.md`, `screen.md`에 `## 미결`, `## 연관`이 있다. 템플릿 어디에도 `lint.py`, `check-status`, `screen-spec sync`가 없다(생성 안내는 템플릿에 넣지 않는다).
  - `test_template_has_no_sensitive_pattern`: 생성 결과 전부에 WK-01 패턴이 없다. 이 테스트는 Task 6의 `wiki.SENSITIVE`가 생긴 뒤에 켠다. Task 6 Step 1에서 더한다.
- [ ] **Step 2: 실패를 확인한다.** `-k wikigen`을 실행한다. 기대: 내용 테스트가 FAIL이다.
- [ ] **Step 3: 내용을 쓴다.** 설계 5.6 "옮기는 범위"를 빠짐없이 옮긴다. 계약 내용은 `wiki-conventions.md`에만 두고, `wiki-rules.md`는 그 절을 가리킨다. 템플릿 변경은 5.6 "템플릿에서 바꾸는 것"을 따른다. `screen.md`는 5.4 "화면 개념 페이지" 내용을 담는다. open-questions 항목 형식(5.4 "미확정 항목")은 `wiki-rules.md`의 `open-questions` 절에 둔다. 예시는 `sample` 앱과 화면 ID `A-001`, `A-002`, `H-001`만 쓴다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다. 특히 `test_no_reference_strings`가 통과해야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: 위키 운영 규칙, 데이터 계약, 페이지 템플릿"`

---

### Task 4: `screen-spec sync`

**Files:**
- Create: `scripts/screen_spec/fsutil.py`, `scripts/screen_spec/sync_cmd.py`
- Modify: `scripts/screen_spec/init_cmd.py`(`_exists`, `_inside`, `.gitignore` 판정·쓰기를 `fsutil`로 옮긴다. 동작은 그대로다), `scripts/screen_spec/cli.py`
- Test: `tests/screen-spec/test_sync.py`

**Interfaces:**
- Consumes: `wikigen.generate/settings_from_config/fingerprint/retired/CONFIG_DEPENDENT/PRIVATE_DIR`, `manifest.*`, `compat.is_newer/plugin_version/load_config`.
- Produces:
  ```python
  # fsutil
  def exists(path) -> bool                      # os.path.lexists
  def inside(root, path) -> bool                # realpath 기준
  def is_ignored(root, rel_probe: str) -> bool | None   # git check-ignore -q --no-index. git이 없거나 실패하면 None
  def gitignore_newline(root) -> str            # 기존 .gitignore가 CRLF면 "\r\n"
  def append_gitignore(root, lines: list[str]) -> None  # "# screen-spec" 블록으로 끝에 더한다. 심볼릭 링크면 OSError
  # sync_cmd
  def run(root: Path, dry_run: bool = False, force: bool = False) -> tuple[list[str], list[str]]
      # (stdout 줄, stderr 줄). stdout 줄은 "<종류>\t<경로>\t<메시지>"
  ```
- CLI: `screen-spec sync [--root] [--dry-run] [--force]`. 종료 코드는 `오류` 줄이 있으면 1, 없으면 0이다.

- [ ] **Step 1: 테스트를 쓴다** (`test_sync.py`)

  고정 장치(fixture): 임시 git 저장소에 `init_cmd.run(root, "sample", ["A"])`을 실행한다. 이 시점의 init은 아직 생성 파일을 만들지 않는다. Task 5 뒤에는 init이 이미 만든 상태가 된다. 그래서 사례는 "생성 파일을 모두 지운 뒤"부터 시작한다(헬퍼 `fresh()`). 출력은 (종류, 경로) 다중집합으로 비교한다.

  | 사례 | 조작 | 기대 |
  |---|---|---|
  | 행 2 | 없음 | 생성 파일마다 `생성`. MAN 생성. 두 번째 실행의 출력은 비고 트리가 같다 |
  | 행 0 | MAN의 `manifest_version: 2` | `오류\tMAN`, 아무것도 쓰지 않음, 종료 코드 1 |
  | 행 1 | 한 항목의 `plugin_version: "99.0.0"` 후 그 파일을 고침 | `오류` 그 파일. 다른 파일은 처리 |
  | 행 3 | MAN 삭제 | 파일마다 `등록`, 내용은 그대로 |
  | 행 3 지문 | MAN의 CONV 항목 `config_sha256`만 바꿈 | `등록\tCONV` |
  | 행 4 | CFG에서 `private_pages: true`로 바꿈 | `갱신\tCONV`, `추가\t.gitignore`(`wiki/personal-private/`). 다른 파일은 줄 없음 |
  | 행 5 | CONV를 고치고 커밋한 뒤 CFG를 바꿈 | `오류\tCONV`, 파일 그대로 |
  | 행 5 `--force` 커밋됨 | 위 + `--force` | `갱신\tCONV` |
  | 행 5 `--force` 미커밋 | CONV를 고치고 커밋하지 않음 + `--force` | `오류\tCONV`, stderr에 diff, 파일 그대로 |
  | 행 6 | MAN에서 `wiki/templates/source.md` 항목을 지우고 그 파일 내용을 바꿈 | `오류`, `--force`여도 같음 |
  | 은퇴 | `wikigen.retired`를 `["wiki/templates/old.md"]`로 패치. MAN에 맞는 해시로 등록된 그 파일이 있음 | `삭제`, MAN에서 빠짐 |
  | 은퇴 고침 | 위인데 내용이 다름 | `알림`, 파일과 항목 남음 |
  | 모르는 항목 | MAN에 `wiki/future.md` 항목 추가 | 줄 없음, 항목 보존 |
  | CRLF | 생성 파일과 MAN을 모두 CRLF로 다시 씀 | 출력 없음, 바이트 그대로 |
  | 설정 없음 | CFG 삭제 | `오류\tCFG`, 아무것도 쓰지 않음 |
  | 설정 wiki 형식 | `impl_paths: "docs"` | `오류\tCFG`, 아무것도 쓰지 않음, traceback 없음 |
  | MAN 손상 | MAN을 `"files: [\n"` | `오류\tMAN`, 아무것도 쓰지 않음 |
  | `--dry-run` | 행 2 상황 | 행 2와 같은 줄, 파일 변화 없음 |
  | 심볼릭 링크 | `wiki/templates`를 저장소 밖 폴더로 가는 링크로 | 그 아래 파일마다 `오류`, 밖 폴더에 파일 없음 |
  | 링크 파일 | CONV를 같은 내용 파일로 가는 심볼릭 링크로 | `오류\tCONV` |

- [ ] **Step 2: 실패를 확인한다.** `-k sync`를 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** 설계 5.2 동작 표를 위에서부터 적용하고, "이 계획에서 정하는 것" 6·7·8을 따른다. 쓰는 순서는 생성 파일, 목록 파일(바뀐 항목이 있을 때만), `.gitignore` 순이다. `.gitignore` 줄은 `settings.needs_private_dir`이고 `fsutil.is_ignored(root, "wiki/personal-private/x")`가 참이 아닐 때만 더한다. 행 0·설정·MAN 손상은 쓰기 전에 판정한다. 파일 쓰기는 같은 폴더의 임시 파일에 쓴 뒤 `os.replace`로 바꾼다. `cli.py`의 모듈 docstring 사용법에 `sync`를 더한다.
- [ ] **Step 4: 통과를 확인한다.** `-k sync -k init`과 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: screen-spec sync로 위키 생성 파일 갱신"`

---

### Task 5: init 확장과 소유 파일

**Files:**
- Delete: `templates/target/wiki/.gitkeep`
- Create: `templates/target/wiki/{index,log,overview,conventions.local}.md`, `templates/target/wiki/synthesis/open-questions.md`, `templates/target/wiki/{sources,concepts,entities}/.gitkeep`
- Modify: `scripts/screen_spec/init_cmd.py`
- Test: `tests/screen-spec/test_init_wiki.py`, `tests/screen-spec/test_init_compat.py`(`test_empty_repo`의 기대 줄, `test_plugin_update_keeps_target_data`)

**Interfaces:**
- Consumes: `wikigen`, `manifest`, `fsutil`.
- Produces: `init_cmd.run(...)`의 시그니처는 그대로다. 출력 줄은 기존 종류에 생성 파일마다 `생성`, `생성\tMAN` 또는 `갱신\tMAN`, `추가\t.gitignore\twiki/personal-private/`를 더한다.
- 소유 파일 내용(설계 5.1): `index.md`는 프론트매터 `tags: [index]`, `updated: __TODAY__`와 절 `## 개요`, `## Sources`, `## Concepts`, `## Entities`, `## Synthesis`를 두고, `[[overview]]`, `[[open-questions]]`, `[[conventions.local]]` 링크를 넣는다. `log.md`는 `# Wiki Log` 한 줄이다. `overview.md`, `conventions.local.md`, `open-questions.md`는 프론트매터와 설계 5.1의 내용을 담는다. `open-questions.md`에는 항목 형식 안내 주석과 `<!-- oq-next: 1 -->`를 넣는다. 에이전트 지시는 넣지 않는다.

- [ ] **Step 1: 테스트를 쓴다** (`test_init_wiki.py`)
  - `test_creates_owned_generated_manifest`: 빈 저장소에서 init을 실행한다. 소유 파일 전부와 `wikigen.generate(WikiSettings())`의 키 전부, MAN이 생긴다. MAN 항목의 해시는 파일과 맞고, `config_sha256`은 CONV에만 있다. 소유 `.md`에 `__TODAY__`가 남지 않고 오늘 날짜가 있다.
  - `test_order_config_last`: `init_cmd.apply`의 쓰기 순서를 기록한다(`fsutil`·`open` 패치). 순서는 소유 파일, 생성 파일, MAN, `.gitignore`, CFG다.
  - `test_existing_config_drives_generation`: CFG를 `private_pages: true`로 미리 두고 `init(private_pages=False)`를 실행한다. CONV에 `wiki/personal-private/`가 있고, `.gitignore`에 그 줄이 있으며, `알림\tCFG\t옵션 대신 기존 설정의 wiki 값을 따른다…` 줄이 나온다.
  - `test_rerun_same`: init을 두 번 실행해도 트리 바이트가 같다. 두 번째 실행에는 `생성` 줄이 없다.
  - `test_missing_generated_file_added`: init 뒤 `wiki/templates/screen.md`를 지우고 다시 init을 실행한다. 그 파일만 생기고, MAN에는 그 항목만 다시 생긴다. 다른 항목은 바이트 그대로다.
  - `test_handwritten_conventions_kept`: init 전에 CONV를 손으로 쓴다. init 뒤 CONV는 그대로이고 MAN에 CONV 항목이 없다. lint는 Task 9 뒤에 `(WK-09, 경고, CONV)`를 낸다. 이 단언은 Task 9 Step 1에서 더한다.
  - `test_bad_wiki_config_skips_generated`: CFG의 `impl_paths: "docs"`. 생성 파일과 MAN을 만들지 않고 `알림\twiki/\t…screen-spec sync` 한 줄을 낸다. 소유 파일은 만든다.
  - `test_newer_manifest_untouched`: MAN의 `manifest_version: 2`. MAN과 생성 파일을 건드리지 않고 `알림\tMAN` 줄을 낸다.
  - `test_init_options`: `--private-pages`, `--mask-names`, `--impl-path` 조합이 CONV 내용과 `.gitignore`에 반영된다.
- [ ] **Step 2: 실패를 확인한다.** `-k init`을 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** `plan()`은 소유 파일 목록(기존 루프), 생성 파일(`generate`에서 `fsutil.exists`가 아닌 것만), MAN 갱신 내용(기존 항목은 그대로 두고 새로 만든 파일의 항목만 더함), `.gitignore` 줄(`build/screens/`와 `wiki/personal-private/`)을 계산한다. 설정 입력은 CFG가 있으면 `settings_from_config(cfg)`, 없으면 옵션 값이다. `apply()`는 위 순서로 쓴다. 소유 파일과 생성 파일은 없을 때만 만들므로 `xb` 모드로 쓴다(그 사이에 생긴 파일을 덮지 않는다). MAN은 이미 있을 수 있으므로 임시 파일에 쓴 뒤 `os.replace`로 바꾼다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다. `test_sync`의 `fresh()`가 init 결과에서도 동작해야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: init이 위키 소유 파일과 생성 파일을 만든다"`

---

### Task 6: 위키 lint 골격, 예시 위키, WK-00·01·02·11·12·14

**Files:**
- Create: `scripts/screen_spec/lint/wiki.py`, `lint/wk_pages.py`
- Modify: `lint/__init__.py`(`RULES`), `cli.py`(`lint --notes`)
- Create: `docs/examples/wiki/**` (아래)
- Modify: `tests/screen-spec/lintcase.py`
- Test: `tests/screen-spec/test_lint_wk_pages.py`, `test_wikigen.py`(`test_template_has_no_sensitive_pattern`)

**Interfaces:**
- Produces (`lint/wiki.py`):
  ```python
  STATE_ABSENT, STATE_UNINIT, STATE_READY = "absent", "uninit", "ready"
  def state(ctx) -> str                        # MAN이 있으면 READY. 없고 wiki/ 아래 검사 대상 .md가 있으면 UNINIT. 둘 다 없으면 ABSENT
  def settings(ctx) -> WikiSettings | None     # 설정이 없거나 WK-14 대상이면 None. ctx.memo("wk.settings", …)
  KINDS = ("generated", "template", "content", "report", "other")   # wiki/ 밖 .md는 None
  def kind(rel: str) -> str | None             # 설계 5.3 "페이지 분류". NFC 비교
  def pages(ctx) -> list[str]                  # 검사 대상 중 wiki/ 아래 .md
  @dataclass
  class Page: rel: str; text: str | None; error: str | None; frontmatter: dict | None; fm_error: str | None; body_start: int
  def page(ctx, rel) -> Page                   # 메모. UTF-8 실패면 text None
  @dataclass(frozen=True)
  class Link: target: str; line: int; kind: str   # kind "wiki" | "md"
  def links(text: str) -> list[Link]           # 주석·코드 펜스(``` ~~~)·인라인 코드 안은 제외. 줄 번호는 원문 기준
  def resolve(ctx, target: str) -> str | None  # 설계 5.3 "링크 해석" ①~④와 impl_paths 규칙. 찾으면 루트 기준 경로
  SENSITIVE: dict[str, re.Pattern]             # 종류 이름(한국어) → 정규식
  def sensitive_hits(text: str) -> list[tuple[str, int]]   # (종류, 줄 번호). "이 계획에서 정하는 것" 11
  ```
- Produces (`lintcase.py`):
  ```python
  def lint(root, base, env=None, *, rules=("SS-", "LINT-ERR"), notes=False)  # rules=None이면 모든 줄. notes면 --notes
  def make_repo(tmp, edits=None, *, git=True, subdir=None, wiki=True)        # wiki=False면 예시의 wiki/를 복사하지 않는다
  def with_settings(edits: dict | None = None, *, impl_paths=(), private_pages=False, mask_names=False) -> dict
      # edits에 CFG wiki 블록, 그 설정으로 만든 CONV, 갱신된 MAN을 더해 돌려준다. private 디렉터리가 필요하면 .gitignore 줄도 더한다
  BASE_OUT  # 그대로: SS-20 두 줄
  ```
- 예시 위키 `docs/examples/wiki/`(설정은 예시 CFG 기본값):
  - 생성 파일 전부와 MAN: `wikigen.generate`와 sync 결과 그대로다. 손으로 쓰지 않는다. `screen-spec sync --root <예시 사본>`으로 만들어 복사한다.
  - 소유 파일: init 템플릿에서 `__TODAY__`를 `2026-11-25`로 바꾼 것이다.
  - `SRC`: `source.md` 템플릿을 따른다. `status: current`, `sources: [A-001-스플래시-기획-v0.0.1.md, A-001-스플래시-기획-v0.0.1.screen.yaml]`이고, `[[A-001-스플래시]]`를 링크한다.
  - `CON`: `screen.md` 템플릿을 따른다. `sources`에 두 파일명을 넣고, `[[A-001-스플래시-기획-v0.0.1]]`과 `[[A-001-스플래시-기획-v0.0.1.screen.yaml]]`을 링크한다. 다음 화면은 `` `H-001` <이름> (미기획) ``처럼 링크 없이 적고, `## 미결`은 `[[open-questions]]`를 가리킨다.
  - `IDX`: `- [[A-001-스플래시-기획-v0.0.1]] **현행 정본** …` 한 줄과 `- [[A-001-스플래시]]` 한 줄을 둔다.
  - `OQ`: 예시 기획 문서 "미확정 사항" 항목마다 설계 5.4 형식의 항목을 둔다(`### [2026-11-25] A-001 …`, 출처 `[[A-001-스플래시-기획-v0.0.1]]`, 상태 `미해결`).
  - `wiki/log.md`: ingest 한 줄.

- [ ] **Step 1: 테스트를 쓴다**
  - `lintcase` 변경 뒤에도 PR 1 사례 테스트는 고치지 않고 통과해야 한다. 기본값 `rules`가 WK 줄을 거른다. `test_lint_git.py`·`test_lint_regress.py`처럼 CLI를 직접 부르는 테스트가 WK 줄 때문에 깨지면, 그 테스트만 `SS-`·`LINT-ERR`로 거른다.
  - `test_lint_example.py::test_example_lint`를 `rules=None`으로 바꾼다. 기대: `(0, BASE_OUT)`. `--notes`일 때는 `참고`가 있어도 종료 코드가 0이다.
  - `test_lint_wk_pages.py`(`rules=None`. 기대는 `BASE_OUT + 적은 줄`이다. "WK만"이라고 적은 사례는 `only(out, ...)`로 그 ID만 비교한다):

  | 사례 | edits | 기대 |
  |---|---|---|
  | 위키 없음 | `make_repo(wiki=False)` | BASE만 |
  | 미초기화 | MAN 삭제 | `(WK-00, 경고, wiki/)`. 다른 WK 없음 |
  | 미초기화 + 민감 | MAN 삭제, SRC 끝에 `메일 someone@example.org` | WK-00 + `(WK-01, 오류, SRC)`. 메시지에 `someone`이 없고 `이메일`과 줄 번호가 있다 |
  | 종류별 | SRC 끝에 휴대전화 `010-1234-5678`, `api_key = abcdefghijklmnop1234`, JWT 모양 문자열, `900101-1234567`, `/home/kim/x`를 한 줄씩 | `(WK-01, 오류, SRC)` 5줄 |
  | 템플릿 폴더 | `wiki/templates.local/x.md`에 `/Users/kim/a` | `(WK-01, 오류, 그 파일)`. WK-02 없음 |
  | 오탐 없음 | CON 끝에 `logo@2x.png`, `v0.0.1`, `2026-11-25`, `token: short` | BASE만 |
  | tags 없음 | SRC 프론트매터에서 `tags` 줄 삭제 | `(WK-02, 오류, SRC)` |
  | updated 형식 | CON `updated: 2026/11/25` | `(WK-02, 오류, CON)` |
  | updated 날짜 객체 | (예시가 따옴표 없는 날짜다) | 위반 없음 |
  | sources 없음 | CON 프론트매터에서 `sources` 삭제 | `(WK-02, 오류, CON)`. WK-07도 나온다. WK-02만 비교 |
  | 프론트매터 없음 | `wiki/overview.md`를 `# 개요\n`로 | `(WK-02, 오류, wiki/overview.md)` |
  | log 예외 | `wiki/log.md` 프론트매터 없음(예시 그대로) | 위반 없음 |
  | 위키 stem 중복 | `wiki/entities/A-001-스플래시.md`(프론트매터 있음, IDX가 링크) | `(WK-11, 오류, CON)`, `(WK-11, 오류, 그 파일)`. WK-11만 비교 |
  | raw stem 중복 | `raw/a/x.md`, `raw/b/x.md` | `(WK-11, 오류, …)` 두 줄. WK-11만 비교 |
  | 옛 키 | CFG `wiki:` 블록에 `  privacy_policy: true` | `(WK-12, 경고, CFG)` |
  | wiki 형식 | CFG `impl_paths: "docs"` | `(WK-14, 오류, CFG)`. WK-09 없음 |
  | 설정 깨짐 | CFG `"apps: [\n"` | SS-00 + WK-04·09·10·12·14 없음. stderr 빈 문자열 |
  | 생성 결과 민감 | `test_wikigen::test_template_has_no_sensitive_pattern` | `generate`의 모든 값에서 `sensitive_hits`가 빈 목록 |

- [ ] **Step 2: 실패를 확인한다.** `-k wk_pages -k example`을 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** WK-00 판정은 `wiki.state`다. `ABSENT`이면 WK 규칙 전부(12·14 포함)를 건너뛴다. `UNINIT`이면 WK-00과 WK-01만 돈다. 다른 WK 모듈은 처음에 `state(ctx) != READY`이면 아무것도 내지 않는다. 설정이 필요한 규칙(04·09·10·12·14)은 `ctx.config is None`이면 건너뛴다. WK-12는 `compat.config_findings`의 `CODE_LEGACY`를 쓴다. 민감 패턴은 참고 위키 `lint.py`의 `SENSITIVE`에서 출발한다. 홈 경로는 `/Users/<이름>`과 `/home/<이름>`이다. `cli.py`에 `--notes`를 더하고 `lint.run(root, base, notes)`로 넘긴다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: 위키 lint 골격과 예시 위키, WK-00·01·02·11·12·14"`

---

### Task 7: 링크 규칙 WK-03, 04, 05, 07

**Files:**
- Create: `lint/wk_links.py`; Modify: `lint/__init__.py`
- Test: `tests/screen-spec/test_lint_wk_links.py`

**Interfaces:**
- Consumes: `wiki.links/resolve/kind/pages/page/settings`.

- [ ] **Step 1: 사례 테스트를 쓴다** (`rules=None`. 기대는 BASE + 적은 줄이다. 설정을 바꾸는 사례는 `with_settings`를 쓴다)

  | 사례 | 조작 | 기대 |
  |---|---|---|
  | 콘텐츠 깨진 링크 | CON 끝에 `[[없는-페이지]]` | `(WK-03, 오류, CON)` |
  | index 깨진 링크 | IDX 끝에 `- [[없는]]` | `(WK-03, 오류, IDX)` |
  | 그 밖 깨진 링크 | LOCAL 끝에 `[[없는]]` | `(WK-03, 경고, LOCAL)` |
  | log·보고서 | `wiki/log.md`와 `wiki/synthesis/lint-2026-11-25.md`(프론트매터 있음)에 `[[없는]]` | 위반 없음 |
  | 생성 페이지 링크 | CON 끝에 `[[conventions]]` | `(WK-03, 오류, CON)`. 생성 페이지는 링크 대상이 아니다 |
  | 비공개 링크 | CON에 `[[비밀]]`. `wiki/personal-private/비밀.md`는 무시됨(`.gitignore`) | `(WK-03, 오류, CON)` |
  | 구현 링크 없음 | `impl_paths=["app/docs/"]`, CON에 `[[app/docs/x]]` | `(WK-03, 오류, CON)`, `(WK-04, 오류, CON)` |
  | 구현 링크 있음 | 위 + `app/docs/x.md` 파일 | `(WK-04, 오류, CON)` |
  | 마크다운 구현 링크 | 같은 설정, CON에 `[a](../../app/docs/y.md)` | `(WK-04, 오류, CON)` |
  | index 허용 | 같은 설정, IDX에 `[[app/docs/x]]` + 파일 | 위반 없음 |
  | 그 밖 참고 | 같은 설정, LOCAL에 `[[app/docs/x]]` + 파일, `--notes` | `(WK-04, 참고, LOCAL)`. 종료 코드 0. `--notes` 없이는 줄 없음 |
  | 경계 | 같은 설정, CON에 `[[app/docs2/x]]` + 파일 `app/docs2/x.md` | 위반 없음 |
  | 고아 | `wiki/concepts/고아.md`(프론트매터, `sources: []`) | `(WK-05, 오류, 그 파일)` |
  | log만 링크 | 위 + `wiki/log.md`에 `[[고아]]` | 같은 줄 |
  | 약연결 | 위 + IDX에 `- [[고아]]`, `--notes` | `(WK-05, 참고, 그 파일)` |
  | synthesis 고아 | `wiki/synthesis/분석.md`(프론트매터) | `(WK-05, 오류, 그 파일)` |
  | 출처 추적 | CON 프론트매터 `sources`에서 `A-001-스플래시-기획-v0.0.1.md` 삭제 | `(WK-07, 오류, CON)` |
  | 위반 없음 묶음 | CON 끝에 `<!-- [[x]] -->`, 펜스 안 `[[x]]`, `` `[[x]]` ``, `[[A-001-스플래시-기획-v0.0.1\|v1]]`, `[[A-001-스플래시-기획-v0.0.1#핵심]]`, `![[logo.png]]` + `raw/assets/logo.png` | BASE만 |
  | NFD 페이지 | CON 파일명을 NFD로 저장(내용 그대로, `core.precomposeunicode=false`) | BASE만(WK-03·05 없음) |
  | 추적 안 된 비공개 | `wiki/personal-private/a.md`가 무시됨, 링크 없음 | BASE만 |

- [ ] **Step 2: 실패를 확인한다.** `-k wk_links`를 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** 설계 5.3 WK-03·04·05·07 행과 "링크 해석"을 따른다. 인바운드는 (출발 페이지, 도착 경로) 쌍으로 센다. 같은 페이지에서 여러 번 링크해도 1이다. 마크다운 링크의 상대 경로는 `posixpath.normpath`로 풀고, 저장소 밖으로 나가면 무시한다. WK-07은 본문 링크가 `sources/` 페이지로 풀리면 그 stem + `.md`가 프론트매터 `sources`에 있어야 한다. 위반은 링크마다 한 줄이고, 메시지에 줄 번호와 대상을 적는다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: lint WK-03·04·05·07 위키 링크 검사"`

---

### Task 8: raw↔sources와 판본 상태 WK-06, 08

**Files:**
- Create: `lint/wk_sources.py`; Modify: `lint/__init__.py`
- Test: `tests/screen-spec/test_lint_wk_sources.py`

**Interfaces:**
- Consumes: `screens.scan`, `screens.parse_file`, `wiki.page`.
- 사례용 일반 계열(`G`): `raw/정책-v1.md`, `raw/정책-v2.md`가 있고, 각각의 sources 페이지(`status` 필드)와 IDX 줄 `- [[정책-v1]] 🔁 …`, `- [[정책-v2]] **현행 정본** …`이 있다. v1은 `superseded`, `superseded_by: [정책-v2]`이고, v2는 `current`, `supersedes: [정책-v1]`이다. 두 페이지는 서로를 링크한다(WK-05 회피). 헬퍼 `series(**overrides)`가 edits를 만든다.

- [ ] **Step 1: 사례 테스트를 쓴다** (`rules=None`. 기대는 BASE + 적은 줄이다. 결과가 다른 규칙까지 흔드는 사례는 WK-06·WK-08만 비교한다)

  | 사례 | 조작 | 기대 |
  |---|---|---|
  | 계열 정상 | `series()` | BASE만 |
  | raw에 sources 없음 | `raw/메모.md` | `(WK-06, 오류, raw/메모.md)` |
  | sources에 raw 없음 | `wiki/sources/없음.md`(프론트매터 완비, IDX 링크) | `(WK-06, 오류, 그 페이지)` |
  | 자기 원본 누락 | SRC `sources`에서 `.md` 파일명 삭제 | `(WK-06, 오류, SRC)` |
  | assets 제외 | `raw/assets/a.md` | WK-06 없음 |
  | status 없음 | `series()`의 v2 `status` 삭제 | `(WK-08, 오류, v2 페이지)` |
  | status 값 | v2 `status: draft` | `(WK-08, 오류, v2)` |
  | superseded_by 없음 | v1 `superseded_by` 삭제 | `(WK-08, 오류, v1)` |
  | partial scope 없음 | v1 `status: partial`, `scope` 없음 | `(WK-08, 오류, v1)`. IDX 토큰도 어긋나 `(WK-08, 오류, IDX)` |
  | current인데 superseded_by | v2에 `superseded_by: [정책-v1]` | WK-08만 비교: v2 줄이 하나 이상 있다(값 오류와 사이클) |
  | 대상 없음 | v1 `superseded_by: [정책-v9]` | `(WK-08, 오류, v1)` |
  | 역방향 누락(경고) | v2의 `supersedes` 삭제(v1의 `superseded_by: [정책-v2]`는 그대로) | `(WK-08, 경고, v1)` |
  | 역방향 누락(오류) | `raw/정책-부록.md`와 그 sources 페이지(`current`, `supersedes: [정책-v1]`, IDX 줄, v2가 링크) 추가 | `(WK-08, 오류, wiki/sources/정책-부록.md)` (v1의 `superseded_by`에 부록이 없다) |
  | index 줄 없음 | IDX에서 v2 줄 삭제 | `(WK-08, 오류, IDX)` |
  | index 토큰 | IDX v1 줄에 `**현행 정본**` 추가 | `(WK-08, 오류, IDX)` |
  | 화면 partial | SRC `status: partial`, `scope: x`(superseded_by 없음) | WK-08만 비교: SRC 줄이 하나 이상(화면 판본 partial 금지, superseded_by 없음), IDX 줄 하나(토큰 불일치) |
  | 화면 두 current | `lintcase.bump("v0.0.2", …)` + v0.0.2 sources 페이지 `current`, SRC도 `current` | `(WK-08, 오류, SRC)` (가장 큰 버전 아님) |
  | 화면 정상 두 버전 | 위인데 SRC `superseded`, `superseded_by: [<v0.0.2 stem>]`, v0.0.2 `supersedes`, IDX 맞춤 | BASE + 새 모델 SS-20 두 줄만 |
  | 화면 건너뜀 | 세 버전(v0.0.2, v0.0.3) 중 v0.0.1 `superseded_by: [<v0.0.3 stem>]` | `(WK-08, 오류, SRC)` (바로 다음 버전이 아님) |
  | sources 없는 버전 | bump v0.0.2만 하고 sources 페이지 없음 | `(WK-06, 오류, 새 MD)`. WK-08은 그 버전을 건너뛴다 |
  | 다른 계열 두 current | `series()` + 예시 | BASE만(설계 5.8 위반 없음 사례) |

- [ ] **Step 2: 실패를 확인한다.** `-k wk_sources`를 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** 설계 5.3 WK-06 행과 "WK-08 상세"를 그대로 따른다. 체인 판정은 `superseded_by` 첫 원소를 따라가고, 방문한 페이지를 다시 만나면 사이클이다. 화면 판본은 `screens.scan`의 화면 폴더와 버전으로 묶는다. IDX 투영 줄은 `- [[<stem>]]`으로 시작하는 첫 줄이다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: lint WK-06·08 raw↔sources와 판본 상태 검사"`

---

### Task 9: 생성 파일과 비공개 폴더 WK-09, 10

**Files:**
- Create: `lint/wk_gen.py`; Modify: `lint/__init__.py`
- Test: `tests/screen-spec/test_lint_wk_gen.py`, `tests/screen-spec/test_init_wiki.py`(`test_handwritten_conventions_kept`의 lint 단언)

**Interfaces:**
- Consumes: `manifest.load/lf_sha256`, `wikigen.generate/fingerprint/CONFIG_DEPENDENT/PRIVATE_DIR`, `wiki.settings`, `compat.is_newer`.

- [ ] **Step 1: 사례 테스트를 쓴다** (`rules=None`)

  | 사례 | 조작 | 기대 |
  |---|---|---|
  | 손으로 고침 | CONV 끝에 한 줄 | `(WK-09, 경고, CONV)` |
  | 목록에 없음 | MAN에서 `wiki/templates/source.md` 항목 삭제 | `(WK-09, 경고, wiki/templates/source.md)` |
  | 파일 없음 | `wiki/templates/screen.md` 삭제 | `(WK-09, 경고, 그 경로)` |
  | 설정 바뀜 | CFG만 `mask_names: true`(CONV·MAN 그대로) + `.gitignore`에 `wiki/personal-private/` | `(WK-09, 오류, CONV)` |
  | 지문만 옛것 | `with_settings(mask_names=True)`에서 MAN의 CONV `config_sha256`만 옛 지문(또는 키 없음) | `(WK-09, 경고, CONV)`(목록만 갱신) |
  | 목록 형식 새것 | MAN `manifest_version: 2` | `(WK-09, 경고, MAN)`. 다른 WK-09 없음 |
  | 항목 버전 새것 | CONV 항목 `plugin_version: "99.0.0"` | `(WK-09, 경고, CONV)` |
  | 옛 생성 내용 | CONV 내용을 바꾸고 MAN 해시를 그 내용에 맞춤 | `(WK-09, 경고, CONV)`(sync 필요) |
  | 모르는 항목 | MAN에 `wiki/future.md` 항목 | 위반 없음 |
  | 모르는 항목(현재 버전) | MAN에 현재 `plugin_version`으로 `wiki/concepts/bad.md` 항목 | `(WK-09, 경고, 그 경로)`. 그 페이지는 일반 검사(WK-02·03)를 받는다 |
  | MAN 손상 | MAN `"files: [\n"` | `(WK-09, 오류, MAN)` |
  | CRLF | 생성 파일과 MAN을 CRLF로 커밋 | 위반 없음 |
  | 비공개 무시 안 됨 | `with_settings(private_pages=True)`에서 `.gitignore` 줄을 뺌 | `(WK-10, 오류, wiki/personal-private/)` |
  | 비공개 추적됨 | `with_settings(mask_names=True)` + `git add -f wiki/personal-private/a.md`(프론트매터 있음) | `(WK-10, 오류, wiki/personal-private/a.md)`. 그 페이지는 일반 검사도 받는다 |
  | 꺼짐 | 기본 설정, `.gitignore` 줄 없음 | 위반 없음 |
  | git 아님 | `make_repo(git=False)` + `with_settings(private_pages=True)` | `(WK-10, 경고, wiki/personal-private/)` 한 줄(+ 기존 SS-16 경고) |
  | init 직후 | 빈 git 저장소에 `init_cmd.run` → `lint(rules=None)` | 종료 코드 0, 오류 줄 없음(`test_init_lint_clean`) |
  | init + 보고서 | 위 + `wiki/synthesis/lint-2026-11-25.md`(템플릿 `synthesis-lint.md`를 채운 최소 내용) | 오류 없음 |

- [ ] **Step 2: 실패를 확인한다.** `-k wk_gen -k init_wiki`를 실행한다. 기대: FAIL.
- [ ] **Step 3: 구현한다.** 설계 5.3 "WK-09 상세" 표를 따른다. 한 파일에는 표에서 처음 맞는 한 줄만 낸다. 순서는 버전 새것, 없음·목록에 없음, 해시, 지문, 내용 순이다. 지문 행은 내용(LF 기준)도 현재 설정으로 만든 내용과 다를 때만 오류다. 내용이 같으면 경고(목록만 옛 지문)이고, `config_sha256` 키가 없으면 플러그인 업데이트 차이로 보아 내용 행으로 넘긴다. MAN을 읽지 못하면 그 한 줄만 낸다. WK-10은 `fsutil.is_ignored`와 `git ls-files -- wiki/personal-private/`를 쓴다. `.screen-spec-generated.yaml`은 숨김 파일이라 `ctx.files`에 없다. 그래서 WK-00·09는 경로로 직접 읽는다.
- [ ] **Step 4: 통과를 확인한다.** 전체 스위트가 PASS여야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "feat: lint WK-09·10 생성 파일과 비공개 폴더 검사"`

---

### Task 10: 예시 생성 파일 일치, 문서

**Files:**
- Modify: `tests/screen-spec/test_lint_example.py`(`test_example_generated`), `tests/screen-spec/test_package.py`(`test_docs_ship_with_plugin`에 `wiki-rules.md`, `wiki-conventions.md`)
- Modify: `docs/install.md`, `docs/storage-rules.md`, `skills/init/SKILL.md`

- [ ] **Step 1: 테스트를 쓴다**
  - `test_example_generated`: `docs/examples/`를 임시 폴더에 복사하고 `sync_cmd.run(root)`을 실행한다. stdout 줄이 비어 있어야 하고(바꿀 것이 없음), 복사본의 `wiki/` 바이트는 원본과 같아야 한다. `wikigen.generate(settings_from_config(예시 CFG))`의 각 값은 예시 파일 바이트와 같아야 한다.
  - `test_docs_ship_with_plugin`에 두 문서를 더한다.
- [ ] **Step 2: 실패를 확인한다.** 예시가 이미 맞으면 통과한다. 그때는 생성 원본 한 글자를 바꿔 이 테스트가 실패하는지 손으로 한 번 확인하고 되돌린다.
- [ ] **Step 3: 문서를 고친다**
  - `install.md`(설계 7): 구성 표(`templates/wiki/`, `templates/target/`, `docs/wiki-*.md`), init이 만드는 것 표(소유·생성·목록 파일), 목록 파일 예외, `## 검사`에 `--notes`와 `참고` 수준, WK 규칙 목록(설계 5.3 표 + WK-14), 새 절 `## 위키 생성 파일과 sync`(동작 표 요약, `--force`·`--dry-run`), "업데이트" 절(업데이트 뒤 `screen-spec sync`, `wiki/`는 sync를 실행할 때만 바뀐다, 생성 내용이 바뀐 릴리스는 WK-09 경고를 만든다), "참고 위키에서 옮기기"(설계 5.2 "이전"), 외부 소비자 검증 방법, 릴리스 노트 규칙(새 lint 규칙, 생성 원본 변경·추가, 은퇴 파일). 설정 키 표의 "PR 2에서 더하는" 문구를 지우고, "없앤 키"의 "지금 `lint`는 이 경고를 내지 않는다"도 지운다.
  - `storage-rules.md` §9: 출력 수준에 `참고`를 더한다(`--notes`일 때만 출력하고 종료 코드에 영향이 없다). 출력 형식의 `<SS-ID>`를 `<규칙 ID>`로 바꾼다. "위키 lint가 맡는 규칙" 절에 WK-06·WK-08을 가리키는 문장을 더한다.
  - `skills/init/SKILL.md`: 초기화 결과에 위키 골격이 생긴다고 적는다. 4번 단계에 `screen-spec lint` 결과에서 오류가 없어야 한다는 것을 더한다. "지키는 것"에 플러그인 업데이트 뒤 `screen-spec sync`를 더하고, 사람이 고친 생성 파일은 `--force` 전에 사용자에게 확인한다고 적는다. 출력 종류 목록에 `갱신`, `등록`, `삭제`를 더한다.
- [ ] **Step 4: 전체를 확인한다.** `python3 -m unittest discover -s tests/screen-spec`와 `claude plugin validate .`를 실행한다. 둘 다 통과해야 한다.
- [ ] **Step 5: 커밋한다.** `git commit -m "docs: 위키 생성 파일·sync·WK 규칙 사용법"`

---

## 끝난 뒤

- 푸시와 PR 생성은 사용자가 요청할 때만 한다(git-flow). PR 제목은 `feat: 위키 생성 파일 장치와 위키 lint(WK) (#6 PR 2)`다. 본문에는 "이 계획에서 정하는 것" 요약(특히 WK-14 추가, 행 3의 `plugin_version`, `--force` 거부 조건), 남겨 둔 지적, `Refs #6`, 릴리스 메모를 적는다. 릴리스 메모 내용은 다음과 같다: PR 1~3을 함께 릴리스하고 0.2.0으로 올린다. 이 PR은 새 lint 규칙 WK-00~12·14와 생성 원본을 처음 더한다.
- 다음 계획은 PR 3(스킬 `ingest`·`query`·`lint`, 시나리오 5.7)이다.
