# #6 PR 1: 설정 키 교체와 저장 규칙 lint(SS) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `wiki.privacy_policy`를 규칙별 키 셋으로 바꾸고, `screen-spec lint`가 storage-rules §9의 SS-00~SS-21을 검사하게 한다.

**Architecture:** lint는 `scripts/screen_spec/lint/` 패키지다. `core.py`가 검사 대상 파일·설정·등록부를 담은 `Context`를 만들고, 규칙 모듈의 `check(ctx)`가 `Issue`를 낸다. 화면 폴더 해석(`screens.py`)과 기획 문서 해석(`specdoc.py`)은 규칙 모듈이 공유한다. 테스트는 예시(`docs/examples/`)를 임시 git 저장소에 복사하고 사례마다 파일을 덮어쓴 뒤 lint 출력을 (ID, 수준, 경로) 다중집합으로 비교한다.

**Tech Stack:** Python 3.10+ 표준 라이브러리, 동봉 PyYAML(`screen_spec.yamlio`), git, unittest.

**Spec:** `docs/superpowers/specs/2026-11-25-llm-wiki-port-design.md`(이 PR 범위: 4.3, 4.4의 PR 1 행, 5.3의 실행 계약과 SS 규칙, 5.6의 init 스킬 예시와 `test_no_reference_strings`, 5.8의 fixture 실행 방식·`test_example_lint`). 규칙 본문: `plugins/screen-spec/docs/storage-rules.md` §9.

## Global Constraints

- Python 3.10+, 외부 패키지 없음. YAML은 `screen_spec.yamlio`만 거친다. 읽기 오류는 `yamlio.READ_ERRORS`로 잡아 `yamlio.error_line(exc)`로 한 줄 메시지를 만들고 다음 파일로 넘어간다.
- 출력: 위반 한 건에 한 줄 `<ID>\t<오류|경고>\t<저장소 루트 기준 경로>\t<메시지>`. 경로, 그다음 ID, 그다음 메시지 순 정렬. 오류가 하나라도 있으면 종료 코드 1, 경고만이면 0.
- 수준 문자열은 `compat.ERROR`(`"오류"`), `compat.WARNING`(`"경고"`)을 쓴다.
- 이름 비교는 모두 `unicodedata.normalize("NFC", …)` 뒤에 한다. 출력 경로는 git이 보여 주는 실제 경로 그대로 쓴다.
- 검사 대상 파일: `git ls-files -z --cached --others --exclude-standard`(git 저장소일 때), 아니면 파일 시스템 전체. 경로 조각 중 하나라도 `.`으로 시작하면 뺀다. git 명령은 `-c core.quotePath=false`, `GIT_TERMINAL_PROMPT=0`, timeout 15초.
- 이 PR은 WK 규칙, `--notes`, `참고` 수준, `sync`를 만들지 않는다.
- 커밋은 Conventional Commits, 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. PR 본문에는 `Refs #6`(이 PR은 #6을 닫지 않는다).
- 테스트 실행: `python3 -m unittest discover -s tests/screen-spec`. 플러그인 폴더에 `__pycache__`를 만들지 않는다(`sys.dont_write_bytecode = True`).

## Review Focus

1. **macOS NFD 경로** — git이 `core.precomposeunicode`로 경로를 NFC로 바꾸면 SS-04 NFD 사례가 재현되지 않는다. 사례 저장소는 `git config core.precomposeunicode false`로 만들고, NFD 이름을 직접 써서 SS-04 오류가 나오는지 Task 4에서 고정한다.
2. **YAML이 문자열 아닌 값으로 읽는 값** — `version: 0.0.1`(따옴표 없는 버전), `date: 2026-11-25`(YAML이 `date` 객체로 읽음), `schema_version: 0.1`(float). 프론트매터 `date`는 `datetime.date`도 허용하고 `YYYY-MM-DD` 문자열과 같게 본다. Task 6이 `date` 객체 허용과 `version` 비문자열 오류를 테스트로 고정한다.
3. **표 셀 안 `\|`** — 상태 표 셀에 `\|`가 있어도 열이 늘지 않아야 한다. Task 6에서 예시 상태 행에 `\|`를 넣어도 위반이 0인 사례로 고정한다.
4. **설정·등록부가 깨졌을 때 다른 규칙이 죽지 않음** — 설정 파싱 실패면 SS-00 오류 하나와, 설정 없이 가능한 규칙만 돈다. 예외로 프로그램이 끝나면 안 된다. Task 4에서 설정 깨짐 사례의 종료 코드 1과 traceback 없음(stderr 빈 문자열)을 고정한다.
5. **git 밖에서 실행** — git 저장소가 아니면 SS-16 경고 하나만 내고 나머지 규칙은 파일 시스템 기준으로 돈다. Task 8에서 고정한다.

---

## 파일 구조

| 파일 | 책임 |
|---|---|
| `plugins/screen-spec/scripts/screen_spec/init_cmd.py` (수정) | 새 키 셋으로 설정 생성 |
| `plugins/screen-spec/scripts/screen_spec/cli.py` (수정) | init 옵션 교체, `lint` 하위 명령 |
| `plugins/screen-spec/scripts/screen_spec/compat.py` (수정) | 옛 키 경고 |
| `plugins/screen-spec/scripts/screen_spec/lint/__init__.py` | `run`, `RULES` 목록 |
| `plugins/screen-spec/scripts/screen_spec/lint/core.py` | `Issue`, `Context`, 파일 수집, 정렬·출력 |
| `plugins/screen-spec/scripts/screen_spec/lint/screens.py` | 화면 폴더·파일명 해석, 버전 비교, 부모 버전 |
| `plugins/screen-spec/scripts/screen_spec/lint/specdoc.py` | 기획 문서 프론트매터·섹션·표 해석 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_layout.py` | SS-00~SS-08 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_model.py` | SS-09, SS-10, SS-19, SS-20 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_doc.py` | SS-11, SS-12, SS-17, SS-18 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_history.py` | SS-13, SS-14, SS-15 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_git.py` | SS-16 |
| `plugins/screen-spec/scripts/screen_spec/lint/ss_drafts.py` | SS-21 |
| `plugins/screen-spec/skills/init/SKILL.md` (수정) | 새 질문, 범용 예시 |
| `plugins/screen-spec/docs/install.md`, `storage-rules.md` (수정) | 키 표, §1 예시, lint 사용법 |
| `plugins/screen-spec/docs/examples/screen-spec.config.yaml` (수정), `docs/examples/.gitignore` (새) | 새 키, `build/screens/` 무시 |
| `tests/screen-spec/lintcase.py` | 사례 저장소 만들기·lint 실행 도우미 |
| `tests/screen-spec/test_lint_*.py` | 규칙 묶음별 사례 |
| `tests/screen-spec/test_no_reference_strings.py` | 범용화 검사 |

경로 약어(이 문서 안에서만): `D` = `raw/sample/A-001_스플래시/`, `MD` = `D` + `A-001-스플래시-기획-v0.0.1.md`, `MODEL` = `D` + `A-001-스플래시-기획-v0.0.1.screen.yaml`, `CFG` = `screen-spec.config.yaml`, `REG` = `screen-ids.yaml`.
**기준 출력 `BASE`** = `{(SS-20, 경고, MODEL), (SS-20, 경고, MODEL)}`(A-002, H-001 각 한 줄). 아래 사례의 기대 출력은 "BASE + 적은 줄"이다. 사례가 BASE의 원인을 없애면(모델을 못 읽는 등) 그렇게 적는다.

---

### Task 1: 설정 키 교체

**Files:**
- Modify: `plugins/screen-spec/scripts/screen_spec/init_cmd.py` (`config_text`, `expected_config`, `plan`, `run`)
- Modify: `plugins/screen-spec/scripts/screen_spec/cli.py` (init 옵션)
- Modify: `plugins/screen-spec/scripts/screen_spec/compat.py` (`check_config`)
- Modify: `plugins/screen-spec/skills/init/SKILL.md`, `plugins/screen-spec/docs/install.md`, `plugins/screen-spec/docs/storage-rules.md` §1, `plugins/screen-spec/docs/examples/screen-spec.config.yaml`
- Test: `tests/screen-spec/test_init_compat.py`

**Interfaces:**
- Produces: `init_cmd.run(root, app, prefixes, base_ref=None, commit_build=False, private_pages=False, mask_names=False, impl_paths=(), dry_run=False) -> list[str]`; `init_cmd.normalize_impl_paths(paths: Iterable[str]) -> list[str]`; `compat.LEGACY_KEYS = {("wiki", "privacy_policy"): "wiki.private_pages, wiki.mask_names"}`.

- [ ] **Step 1: 기존 테스트를 새 키로 고치고 새 테스트를 쓴다**

`test_empty_repo`의 기대 설정:
```python
"wiki": {"impl_paths": [], "private_pages": False, "mask_names": False},
```
`test_flags`를 `init(commit_build=True, private_pages=True, mask_names=True, impl_paths=["app/docs", "./app/docs/", "lib"])`로 바꾸고 `cfg["wiki"] == {"impl_paths": ["app/docs/", "lib/"], "private_pages": True, "mask_names": True}`.
`test_rerun_changes_nothing`의 `privacy_policy=True`를 `private_pages=True`로.
`test_invalid_input`의 `"x\nwiki: {privacy_policy: true}"` 사례는 그대로 둔다(base_ref 검증).
새 테스트:
```python
def test_normalize_impl_paths(self):
    self.assertEqual(init_cmd.normalize_impl_paths(["b", "/a/", "./a", "b/"]), ["a/", "b/"])
    for bad in ["", "..", "a/../b", "a\nb"]:
        with self.assertRaises(init_cmd.InitError):
            init_cmd.normalize_impl_paths([bad])

def test_rerun_with_different_wiki_options_notifies(self):
    self.init()
    lines = self.init(private_pages=True)
    self.assertIn(f"알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다", lines)

def test_legacy_privacy_policy_warns(self):
    self.init()
    text = (self.root / CFG).read_text().replace("  mask_names: false\n", "  mask_names: false\n  privacy_policy: true\n")
    (self.root / CFG).write_text(text)
    issues = compat.check(self.root)
    self.assertEqual([(l, r) for l, r, _ in issues], [(compat.WARNING, CFG)])
    self.assertIn("wiki.private_pages", issues[0][2])
```
`CliTest`에 `--private-pages --mask-names --impl-path app/docs --impl-path lib`가 설정에 반영되고 `--privacy-policy`는 argparse 오류(종료 코드 2)인 테스트.

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -k init -k legacy -k normalize`
Expected: FAIL (`unexpected keyword argument 'private_pages'` 등)

- [ ] **Step 3: 구현**

- `normalize_impl_paths`: NFC, 앞 `./`·`/` 반복 제거, 끝 `/` 하나로, 빈 값·`..` 조각·제어 문자는 `InitError`, 중복 제거, 정렬.
- `config_text`의 `wiki:` 블록은 `impl_paths: [<q(p)>, ...]`(빈 목록은 `[]`), `private_pages`, `mask_names` 순.
- 설정 파일이 이미 있으면 `build.commit`처럼 기존 값을 따르고, 옵션 셋 중 하나라도 기존과 다르면 `알림\t{CFG}\t옵션 대신 기존 설정의 wiki 값을 따른다` 한 줄.
- `compat.check_config`가 통과한 뒤 `LEGACY_KEYS`에 있는 키가 설정에 있으면 `(WARNING, CFG, "wiki.privacy_policy는 없어진 키다. wiki.private_pages, wiki.mask_names로 옮긴다. 옛 값이 true였으면 두 키를 확인한다")`를 더한다. 경고는 `check` 종료 코드에 영향이 없다(기존 `cli.check`는 `ERROR`만 셈).
- `cli.py` init: `--private-pages`, `--mask-names`(store_true), `--impl-path`(append, 기본 `[]`). `--privacy-policy` 삭제. 모듈 docstring의 사용법도 고친다.
- `skills/init/SKILL.md` 2번 질문: "위키 개인정보 정책" 대신 세 질문(개인정보 페이지를 `wiki/personal-private/`에만 둘지, 실명을 역할 코드로 바꿀지, 위키가 링크하면 안 되는 구현 문서 경로가 있는지). 예시 `parfait` → `sample`, `A,G,C` → `A,H`. 명령 예시의 옵션도 바꾼다.
- `install.md`: init 명령 줄, 설정 파일 예시, 키 표(4.3 표의 세 키, "이 키에는 규칙을 더하지 않는다. 새 규칙은 새 키로 더한다"), `wiki.privacy_policy` 행을 지우고 "없앤 키" 문단(WK-12·check 경고). `storage-rules.md` §1 예시의 `wiki:` 블록과 "`wiki.privacy_policy`는 install.md가 정한다" 문장을 새 키로. 예시 설정 파일도 같은 블록.

- [ ] **Step 4: 통과 확인**

Run: `python3 -m unittest discover -s tests/screen-spec`
Expected: 전부 PASS

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec tests/screen-spec
git commit -m "feat: wiki.privacy_policy를 규칙별 설정 키로 교체"
```

---

### Task 2: 범용화 검사

**Files:**
- Create: `tests/screen-spec/test_no_reference_strings.py`
- Modify: (Task 1 뒤 남은 것이 있으면) `plugins/screen-spec/**`

**Interfaces:**
- Produces: `FORBIDDEN: tuple[str, ...]` (테스트 파일 안).

- [ ] **Step 1: 테스트를 쓴다**

`plugins/screen-spec/` 아래 모든 파일 중 `_vendor/`를 빼고, UTF-8로 읽히는 파일 내용과 경로를 NFC로 정규화해 소문자 비교로 `FORBIDDEN`이 없는지 본다. 실패 메시지에 파일과 문자열을 적는다.
`FORBIDDEN` 범주(설계 5.6): 참고 위키 앱·제품명 영문 `parfait`, 한글 `파르페`, 저장소 이름 변형 `team-yg`, `teamyg`, `pesonal-agent`, 구현 폴더·플랫폼 저장소 이름 `teamyg-android`, 역할 코드 접두사 `dsn-`, `aos-`, 참고 위키 사례 용어 `토핑`, `무한파르페`, 참고 위키 전용 스킬 접두사 `sync-teamyg`. 화면 ID `A-001`, `A-002`, `H-001`과 `ios-`는 넣지 않는다(예시와 일반 문장에서 쓰인다).
보조 테스트 `test_forbidden_list_catches`: 임시 파일 내용 `"Parfait"`(NFD 아님), NFD로 쓴 `"파르페"`가 검출 함수에 걸린다.

- [ ] **Step 2: 실행**

Run: `python3 -m unittest tests/screen-spec/test_no_reference_strings.py` (`-s tests/screen-spec`로 discover)
Expected: Task 1이 init 스킬을 고쳤으면 PASS. 실패하면 걸린 파일을 고친다.

- [ ] **Step 3: 커밋**

```bash
git add tests/screen-spec/test_no_reference_strings.py plugins/screen-spec
git commit -m "test: 플러그인에 참고 위키 전용 문자열이 없는지 검사"
```

---

### Task 3: lint 골격과 사례 도우미

**Files:**
- Create: `plugins/screen-spec/scripts/screen_spec/lint/__init__.py`, `lint/core.py`
- Modify: `plugins/screen-spec/scripts/screen_spec/cli.py`
- Create: `plugins/screen-spec/docs/examples/.gitignore` (내용 `# screen-spec\nbuild/screens/\n`)
- Create: `tests/screen-spec/lintcase.py`, `tests/screen-spec/test_lint_core.py`

**Interfaces:**
- Produces (`lint/core.py`):
  ```python
  @dataclass(frozen=True)
  class Issue:
      rule: str      # "SS-03"
      level: str     # compat.ERROR | compat.WARNING
      path: str      # 루트 기준 posix 경로, 폴더는 끝에 "/"
      message: str
  def sort_key(i: Issue) -> tuple  # (path, rule, message)
  def format_issue(i: Issue) -> str  # "rule\tlevel\tpath\tmessage"
  class Context:
      root: Path; base: str | None
      files: list[str]              # 검사 대상, 실제 경로 문자열
      is_git: bool
      config: dict | None           # 읽기 실패면 None
      config_error: str | None
      registry: dict | None; registry_error: str | None
      def nfc(self, s: str) -> str
      def read_text(self, rel: str) -> str              # UTF-8, 실패 시 예외
      def load_yaml(self, rel: str) -> tuple[object, str | None]  # (값, 오류 한 줄)
      def git(self, *args) -> subprocess.CompletedProcess
      cache: dict                    # 규칙 모듈이 공유 계산을 둔다
  def build_context(root: Path, base: str | None) -> Context
  ```
- Produces (`lint/__init__.py`): `RULES: list[Callable[[Context], Iterable[Issue]]]`; `run(root: Path, base: str | None = None) -> list[Issue]` (정렬된 목록).
- Produces (cli): `screen-spec lint [--root] [--base]` → 줄 출력, 종료 코드 `1 if any(level == ERROR) else 0`. 위반이 없으면 아무것도 출력하지 않는다.
- Produces (`tests/screen-spec/lintcase.py`):
  ```python
  EXAMPLE: Path  # plugins/screen-spec/docs/examples
  def make_repo(tmp: Path, edits: dict[str, str | bytes | None] = {}, *, git: bool = True) -> tuple[Path, str]
      # 커밋1: 빈 트리(--allow-empty). 예시 복사 → edits 적용(None이면 삭제) → 커밋2. (루트, 커밋1 sha)
      # git config: user.name/email 임의, core.precomposeunicode=false, core.quotePath=false
  def lint(root: Path, base: str | None) -> tuple[int, Counter[tuple[str, str, str]]]
      # bin/screen-spec lint 를 하위 프로세스로 실행. (종료 코드, (ID, 수준, 경로) 다중집합)
  def replace(rel: str, old: str, new: str, count: int = 1) -> tuple[str, str]
      # 예시 파일 rel의 텍스트에서 old를 정확히 count번 바꾼 (rel, 새 텍스트). old가 없으면 AssertionError
  BASE_OUT: Counter  # 기준 출력 BASE
  def only(c: Counter, *rules: str) -> Counter  # 주어진 규칙 ID 줄만 남긴다
  ```

- [ ] **Step 1: 실패하는 테스트**

`test_lint_core.py`:
- `test_issue_format_and_sort`: `Issue("SS-03","오류","b","m")`, `Issue("SS-01","경고","b","m")`, `Issue("SS-09","오류","a","m")` 정렬 결과 경로 a → b(SS-01) → b(SS-03), `format_issue`가 탭 네 칸.
- `test_files_skip_dot_and_ignored`: `make_repo`에 `.hidden/x.md`, `wiki/.x`, `build/screens/x.html`(예시 `.gitignore`로 무시) 추가 → `build_context(...).files`에 셋 다 없음, `MD`는 있음.
- `test_cli_exit_codes`: 규칙을 `RULES` 대신 가짜 규칙으로 바꾸는 대신, CLI로 git 아닌 빈 폴더를 lint하면 종료 코드 1(설정 없음 SS-00은 Task 4에서 오므로 이 테스트는 Task 4 뒤에도 성립하는 형태로: 종료 코드가 1이고 stdout 모든 줄이 4칸 탭 형식).

- [ ] **Step 2: 실패 확인**

Run: `python3 -m unittest discover -s tests/screen-spec -k lint_core`
Expected: FAIL (`ModuleNotFoundError: screen_spec.lint`)

- [ ] **Step 3: 구현** — 위 인터페이스대로. `RULES`는 아직 빈 목록. 설정은 `compat.load_config`로 읽어 실패 메시지를 `config_error`에 둔다. 등록부는 `REG`를 `ctx.load_yaml`로.

- [ ] **Step 4: 통과 확인** — 같은 명령, PASS.

- [ ] **Step 5: 커밋**

```bash
git add plugins/screen-spec/scripts/screen_spec plugins/screen-spec/docs/examples/.gitignore tests/screen-spec
git commit -m "feat: screen-spec lint 골격과 사례 저장소 도우미"
```

---

### Task 4: SS-00~SS-08 (설정, 폴더·파일 배치, 등록부)

**Files:**
- Create: `lint/screens.py`, `lint/ss_layout.py`
- Modify: `lint/__init__.py` (`RULES`에 `ss_layout.check`)
- Test: `tests/screen-spec/test_lint_layout.py`

**Interfaces:**
- Produces (`screens.py`):
  ```python
  ID_RE, NAME_RE, VERSION_RE, APP_RE, PREFIX_RE  # storage-rules §1~§5 정규식 그대로
  def parse_folder(name: str) -> tuple[str, str] | None            # "A-001_스플래시" → ("A-001","스플래시")
  def parse_file(name: str) -> tuple[str, str, tuple[int,int,int], str] | None  # kind "md" | "model"
  def version_label(v: tuple[int,int,int]) -> str                   # (0,0,1) → "v0.0.1"
  @dataclass
  class ScreenFolder:
      app: str; rel: str             # "raw/sample/A-001_스플래시/"
      screen_id: str; screen_name: str
      versions: dict[tuple[int,int,int], dict[str, str]]   # kind → rel (해석된 파일만)
      def sorted_versions(self) -> list[tuple[int,int,int]]
      def parent(self, v) -> tuple[int,int,int] | None     # v보다 작은 버전 중 가장 큰 것
  def scan(ctx) -> list[ScreenFolder]   # ctx.cache["screens"]에 저장. 설정 apps의 raw/<앱>/ 만
  ```
- Consumes: `Context`, `Issue` (Task 3).

- [ ] **Step 1: 사례 테스트**

`test_lint_layout.py`는 `lintcase.make_repo` + `lint`로 각 사례의 출력이 `BASE_OUT + 기대`와 같은지 본다(종료 코드도: 오류가 있으면 1). 사례:

| 사례 | edits | 기대 추가 줄 |
|---|---|---|
| 설정 없음 | `CFG: None` | (SS-00, 오류, CFG). 설정이 없으면 `apps`를 모르므로 `scan`은 빈 목록 → BASE 없음 |
| 설정 YAML 깨짐 | `CFG: "apps: [\n"` | (SS-00, 오류, CFG), BASE 없음. stderr 빈 문자열 |
| 앱 이름 형식 | `CFG`의 `sample:`을 `Sample:` | (SS-00, 오류, CFG) + `raw/sample/`이 설정에 없음 (SS-00, 오류, `raw/sample/`) + 등록부 앱 `sample`이 설정에 없음 (SS-00, 오류, REG). BASE 없음 |
| 접두사 두 앱 | `CFG`에 앱 `other: {id_prefixes: [A]}` 추가 | (SS-00, 오류, CFG) |
| build 무시 안 됨 | `.gitignore: None` | (SS-00, 경고, CFG) |
| 앱 폴더에 파일 | `raw/sample/readme.md: "x"` | (SS-01, 오류, `raw/sample/readme.md`) |
| 화면 폴더에 하위 폴더 | `D + "sub/x.md": "x"` | (SS-01, 오류, `D + "sub/x.md"`) |
| 접두사 없음 | 폴더를 `Z-001_스플래시`로(두 파일 이동, 파일명도 `Z-001-…`), 등록부 키도 `Z-001` | (SS-02, 오류, `raw/sample/Z-001_스플래시/`) |
| 파일명 불일치 | `MD`를 `D + "A-001-스플래시-정책-v0.0.1.md"`로 이동 | (SS-03, 오류, 새 경로) + (SS-06, 오류, MODEL) |
| 화면 이름 형식 | 폴더·파일·등록부 이름을 `스플래시--화면`으로 | (SS-04, 오류, 폴더) |
| NFD 경로 | 폴더·파일 이름의 `스플래시`를 NFD로 | (SS-04, 오류, NFD 폴더 경로) (BASE는 NFD 모델 경로로 옮겨 감) |
| 버전 형식 | 두 파일을 `v0.0.01`로 | (SS-05, 오류, 두 파일 각각) |
| 최소 버전 | 두 파일을 `v0.0.2`로 이동(내용의 version도) | (SS-05, 오류, D) |
| 짝 없음 | `MODEL: None` | (SS-06, 오류, MD), BASE 없음 |
| 파일명 중복 | `raw/sample/A-001_스플래시/…md`와 같은 이름을 `raw/other.md`가 아니라 `raw/misc/A-001-스플래시-기획-v0.0.1.md`에 둠 | (SS-07, 오류, 두 경로 각각) |
| 같은 ID 두 폴더 | `raw/sample/A-001_스플래시2/` 폴더에 예시 두 파일을 `A-001-스플래시2-…` 이름으로 복사(내용의 이름도 바꿈), 등록부 그대로 | SS-07·SS-08 줄만 비교: (SS-07, 오류, `D`), (SS-07, 오류, `raw/sample/A-001_스플래시2/`), (SS-08, 오류, `raw/sample/A-001_스플래시2/`) |
| 등록부 깨짐 | `REG: "A-001: [\n"` | (SS-08, 오류, REG) |
| 등록부 키 형식 | `REG`에 `A-0001: {name: x, app: sample}` | (SS-08, 오류, REG) |
| 미등록 폴더 | `REG`에서 `A-001` 줄 삭제 | (SS-08, 오류, D) |
| 등록 이름 다름 | `REG`의 `스플래시`를 `시작` | (SS-08, 오류, D) |

- [ ] **Step 2: 실패 확인** — `python3 -m unittest discover -s tests/screen-spec -k layout`, FAIL.

- [ ] **Step 3: 구현** — `ss_layout.check(ctx) -> Iterator[Issue]`. 규칙 본문은 storage-rules §9 표 SS-00~SS-08. 위반을 붙이는 경로는 위 표가 정한다: 설정 문제 `CFG`, 설정에 없는 앱 `raw/<앱>/`, 등록부 문제 `REG`, 폴더 단위 문제는 폴더(끝 `/`), 파일 단위는 파일. SS-00의 build 무시 검사는 `git check-ignore -q --no-index build/screens/x`(git 아니면 생략). SS-07의 파일명 고유성은 `raw/` 전체 파일명(NFC)으로 본다.

- [ ] **Step 4: 통과 확인** — 같은 명령, PASS. 전체 스위트도 PASS.

- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-00~SS-08 설정·배치·등록부 검사"`

---

### Task 5: SS-09, SS-10, SS-19, SS-20 (화면 모델)

**Files:**
- Create: `lint/ss_model.py`; Modify: `lint/__init__.py`
- Test: `tests/screen-spec/test_lint_model.py`

**Interfaces:**
- Consumes: `screens.scan`, `compat.check_schema_value(value, rel) -> list[(level, rel, msg)]`.
- Produces: `ss_model.load_model(ctx, rel) -> dict | None` (`ctx.cache`에 저장, 읽기 실패면 None. 다른 모듈이 모델 값을 쓸 때 이 함수만 쓴다); `ss_model.check(ctx)`.
- 상수: `RESERVED = {"entry","next","screen","external","back","y","n","yes","no","on","off","true","false","null"}`, `KINDS = ("default","loading","empty","partial","error-recoverable","error-unrecoverable","offline","permission-denied","custom")`, `TARGET_VALUES = {"external", "back"}`.

- [ ] **Step 1: 사례 테스트** (모두 MODEL에 대한 `replace`)

| 사례 | 바꿈 | 기대 |
|---|---|---|
| 읽기 실패 | MODEL 전체를 `"a: [\n"` | (SS-09, 오류, MODEL), BASE 없음 |
| 필드 없음 | `states:` 블록 삭제 | (SS-09, 오류, MODEL) |
| schema 숫자 | `schema_version: "0.1"` → `schema_version: 0.1` | (SS-09, 오류, MODEL) |
| id 불일치 | `id: A-001` → `id: A-002` | (SS-09, 오류, MODEL) |
| version 불일치 | `version: v0.0.1` → `version: v0.0.2` | (SS-09, 오류, MODEL) |
| 목록 null | `elements:` 블록을 `elements:` 한 줄로 | (SS-09, 오류, MODEL) |
| ID 형식 | `id: retry-button` → `id: Retry` | (SS-10, 오류, MODEL) |
| 예약어 | `id: logo` → `id: next` | (SS-10, 오류, MODEL) |
| ID 중복 | `id: offline`(상태) → `id: logo` | (SS-10, 오류, MODEL) |
| kind 값 | `kind: offline` → `kind: network` | (SS-10, 오류, MODEL) |
| default 둘 | `kind: loading` → `kind: default` | (SS-10, 오류, MODEL) |
| 대상 형식 | `to: [A-002]` → `to: [login]` | (SS-19, 오류, MODEL), BASE에서 A-002 줄 빠짐 |
| 미등록 대상 | `to: [A-002]` → `to: [A-009]` | (SS-19, 오류, MODEL), BASE에서 A-002 줄 빠짐 |
| retired | REG의 `H-001` 행에 `retired: true` | BASE 그대로(H-001 줄은 미기획 이유 대신 retired 이유로 한 줄, 메시지만 다름) |
| 예약값 | `to: [A-002]` → `to: [back]` | BASE에서 A-002 줄 빠짐, 추가 없음 |

메시지: SS-20은 화면 ID를 메시지에 넣는다(`A-002는 등록만 되고 raw/에 아직 없다`).

- [ ] **Step 2: 실패 확인** — `-k model`, FAIL.
- [ ] **Step 3: 구현** — storage-rules §7, §9 SS-09·SS-10·SS-19·SS-20. 모든 위반은 모델 파일에 붙인다. 목록 필드(`entry`,`next`,`elements`,`states`)는 `list` 타입이어야 한다(`[]` 허용). `entry[].from`, `next[].to`의 각 값을 SS-19·SS-20으로 본다. SS-20은 대상이 등록부에 있고 `raw/`에 그 ID의 화면 폴더가 없거나, 등록부 항목이 `retired: true`일 때 대상마다 한 줄. 같은 모델에서 같은 대상은 한 번만.
- [ ] **Step 4: 통과 확인** — `-k model`과 전체 PASS. 이 시점부터 `lintcase.BASE_OUT`이 실제 출력과 맞는다.
- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-09·SS-10·SS-19·SS-20 화면 모델 검사"`

---

### Task 6: 기획 문서 해석과 SS-11, SS-12, SS-17, SS-18

**Files:**
- Create: `lint/specdoc.py`, `lint/ss_doc.py`; Modify: `lint/__init__.py`
- Test: `tests/screen-spec/test_lint_doc.py`, `tests/screen-spec/test_specdoc.py`

**Interfaces:**
- Produces (`specdoc.py`):
  ```python
  SECTIONS = ("개정 이력", "확정 스펙", "상태", "화면 구성 요소", "이동과 중단", "개발자 메모", "미확정 사항")
  HEADERS = {"개정 이력": ["버전","날짜","내용","바뀐 ID"],
             "상태": ["상태","상태 ID","내용","사용자 행동","자동 전이"],
             "화면 구성 요소": ["요소 ID","설명"]}
  STATE_LABELS = {"default":"기본","loading":"로딩","empty":"빈","partial":"부분 성공",
                  "error-recoverable":"에러(사용자가 해결 가능)","error-unrecoverable":"에러(사용자가 해결 불가)",
                  "offline":"오프라인","permission-denied":"권한 거부","custom":"기타"}
  FRONT_KEYS = ("type","date","version","screen_id","screen_name","app","screen_model","entry","next")
  @dataclass
  class SpecDoc:
      frontmatter: dict | None; fm_error: str | None
      sections: list[tuple[str, str]]   # (## 제목, 본문) 문서 순서. 첫 ## 앞 내용은 버린다
      def section(self, title) -> str | None
  def parse(text: str) -> SpecDoc
  def first_table(body: str) -> tuple[list[str], list[list[str]]] | None
      # 첫 표의 헤더와 행. "\|"는 셀 안 "|"로 풀고 셀 앞뒤 공백 제거, 구분 행(---) 제외
  def load_doc(ctx, rel) -> SpecDoc | None   # ctx.cache. UTF-8 실패면 None
  ```
- Consumes: `ss_model.load_model`, `screens.scan`.

- [ ] **Step 1: 테스트**

`test_specdoc.py`: `first_table`이 `| a \| b | c |`를 `["a | b", "c"]`로; 헤더만 있는 표는 행 `[]`; `parse`가 `date: 2026-11-25`를 `datetime.date`로 읽어도 `fm_error`가 None.

`test_lint_doc.py` 사례(MD에 대한 `replace`, 기대 경로는 모두 MD):

| 사례 | 바꿈 | 기대 |
|---|---|---|
| 키 없음 | `app: sample\n` 줄 삭제 | SS-11 오류 |
| 키 더 있음 | `type: screen-spec\n` 뒤에 `status: current\n` | SS-11 오류 |
| date 형식 | `date: 2026-11-25` → `date: 2026/11/25` | SS-11 오류 |
| version 숫자 | `version: v0.0.1` → `version: 0.0.1` | SS-11 오류 |
| screen_model 링크 | `screen_model:` 값의 `v0.0.1.screen.yaml` → `v0.0.2.screen.yaml` | SS-11 오류 |
| entry 순서 | 프론트매터 `entry`의 두 항목 순서를 바꿈 | SS-11 오류 |
| 섹션 순서 | `## 확정 스펙`과 그 본문을 `## 상태` 뒤로 | SS-12 오류 |
| 다른 섹션 | `## 개발자 메모` 앞에 `## 참고\n\n없음\n\n` | SS-12 오류 |
| 빈 섹션 | `## 개발자 메모` 본문을 빈 줄로 | SS-12 오류 |
| 이동 없음 | `## 이동과 중단` 본문을 `없음` | SS-12 오류 |
| 상태 행 누락 | `\| 권한 거부 \|` 행 삭제 | SS-17 오류 |
| kind 불일치 | 오프라인 행의 `offline` → `check-failed` | SS-17 오류 |
| 해당 없음 오용 | 로딩 행의 `loading` → `해당 없음` | SS-17 오류(모델에 loading이 있고, 모델 상태 loading이 표에 없음) |
| 미확정인데 섹션 없음 | `## 미확정 사항` 본문을 `없음` | SS-17 오류 |
| 셀에 `\|` | 기본 행 내용 칸 끝에 ` \| 추가` | 위반 없음(BASE만) |
| date 객체 | (예시 그대로가 date 객체로 읽힘) | 위반 없음 |
| 요소 누락 | `\| retry-button \|` 행 삭제 | SS-18 오류 |
| 요소 중복 | `\| logo \|` 행을 한 번 더 | SS-18 오류 |
| 모델에 없는 요소 | 요소 표에 `\| spinner \| x \|` | SS-18 오류 |

- [ ] **Step 2: 실패 확인** — `-k doc -k specdoc`, FAIL.
- [ ] **Step 3: 구현** — storage-rules §6, §8, §9 SS-11·SS-12·SS-17·SS-18. 프론트매터는 첫 줄 `---`부터 다음 `---`까지를 `yamlio.load_text`로. `date`는 `datetime.date`이거나 `YYYY-MM-DD` 문자열. `version`·`screen_id`·`screen_name`·`app`은 문자열이고 경로와 같다. `entry`·`next`는 모델 값과 `==`(순서 포함). 표는 해당 섹션의 `first_table`이고 헤더가 `HEADERS`와 정확히 같아야 한다(다르면 그 규칙 오류 하나). 모델을 읽지 못하면 모델과 비교하는 검사(SS-11 entry/next, SS-17, SS-18)는 건너뛴다.
- [ ] **Step 4: 통과 확인** — PASS.
- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-11·SS-12·SS-17·SS-18 기획 문서 검사"`

---

### Task 7: SS-13, SS-14, SS-15 (개정 이력, 버전 올림, 바뀐 ID)

**Files:**
- Create: `lint/ss_history.py`; Modify: `lint/__init__.py`
- Modify: `tests/screen-spec/lintcase.py` (`bump` 도우미)
- Test: `tests/screen-spec/test_lint_history.py`

**Interfaces:**
- Produces (`lintcase.py`):
  ```python
  def bump(version: str, row: str, *, model_sub: list[tuple[str,str]] = (), doc_sub: list[tuple[str,str]] = (),
           date: str = "2026-11-26") -> dict[str, str]
      # 예시 v0.0.1 두 파일을 복사해 D/A-001-스플래시-기획-<version>.{md,screen.yaml} edits를 만든다.
      # 파일명·프론트매터 version·screen_model·모델 version을 version으로, 프론트매터 date를 date로,
      # 개정 이력 표 마지막 행 뒤에 row("| v0.0.2 | 2026-11-26 | … | `없음` |")를 더하고 model_sub, doc_sub를 적용
  ```
- Consumes: `screens.ScreenFolder.parent`, `specdoc.load_doc`, `ss_model.load_model`.

- [ ] **Step 1: 사례 테스트** (N = 새 버전 MD 경로)

| 사례 | edits | 기대 |
|---|---|---|
| 정상 패치 | `bump("v0.0.2", "\| v0.0.2 \| 2026-11-26 \| 메모 추가 \| \`없음\` \|", doc_sub=[("## 개발자 메모\n", "## 개발자 메모\n\n- 추가 메모\n")])` | 새 모델의 BASE 두 줄만 더해짐(SS-20 ×2, 새 모델 경로) |
| 정상 마이너 | `bump("v0.1.0", "… \| \`+help-link\` \|", model_sub=[요소 `help-link` 추가], doc_sub=[요소 표에 행 추가])` | 새 모델 BASE만 |
| 첫 행 아님 | 예시 MD의 `` `최초` `` → `` `없음` `` | SS-13 오류, MD |
| 행 누락 | `bump("v0.0.2", …)` 후 N의 v0.0.1 행 삭제 | SS-13 오류, N |
| 부모 행 변경 | N의 v0.0.1 행 내용 `첫 승인본` → `처음` | SS-13 오류, N |
| 형식 | row의 바뀐 ID를 `` `+Help` `` | SS-13 오류, N |
| 두 단계 | `bump("v0.0.3", …패치 row…)` | SS-14 오류, N (부모 v0.0.1에서 두 단계) |
| 낮은 단위 0 아님 | v0.0.2(정상 패치) + `bump("v0.1.1", …)` | SS-14 오류, v0.1.1 MD |
| 패치인데 모델 바뀜 | `bump("v0.0.2", …없음…, model_sub=[상태 설명 변경])` | SS-14 오류, N + SS-15 오류, N |
| 마이너인데 next 바뀜 | `bump("v0.1.0", "… \`~next\` \|", model_sub·doc_sub=[next 조건 문구 변경])` | SS-14 오류, N |
| 바뀐 ID 누락 | 정상 마이너에서 row 바뀐 ID를 `` `없음` `` 대신 `` `~logo` ``(help-link 추가를 안 적음) | SS-15 오류, N |
| 잘못된 + | 정상 패치 row를 `` `+logo` `` | SS-15 오류, N (+ 패치인데 `없음` 아님은 SS-13) |

- [ ] **Step 2: 실패 확인** — `-k history`, FAIL.
- [ ] **Step 3: 구현** — storage-rules §5, §8 "개정 이력", §9 SS-13~SS-15. 위반은 해당 버전 MD에 붙인다. 부모는 `ScreenFolder.parent(v)`. 부모 문서·모델을 읽지 못하면 부모 비교(SS-13 앞 행 비교, SS-14 내용 비교, SS-15)는 건너뛴다. `~` 판정: 요소·상태는 ID가 양쪽에 있고 그 항목 dict가 다르면 변경. `entry`·`next`는 값이 다르면 `~entry`·`~next`가 있어야 한다. `~`로 적었는데 실제로 같은 것은 위반이 아니다(storage-rules가 "양쪽에 있다"만 요구).
- [ ] **Step 4: 통과 확인** — PASS.
- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-13~SS-15 개정 이력·버전 검사"`

---

### Task 8: SS-16 (`raw/` 변경 금지)

**Files:**
- Create: `lint/ss_git.py`; Modify: `lint/__init__.py`, `lint/core.py`(필요하면 base 해석 함수)
- Test: `tests/screen-spec/test_lint_git.py`

**Interfaces:**
- Produces: `ss_git.check(ctx)`. 기준 ref: `ctx.base`, 없으면 `ctx.config["lint"]["base_ref"]`, 둘 다 없으면 `origin/HEAD`.

- [ ] **Step 1: 사례 테스트** — 각 사례는 `make_repo`(커밋1 빈 트리, 커밋2 예시) 뒤 아래 조작을 하고 `lint(root, base)`. 기대 경로 P = `MD`.

| 사례 | 조작 | base | 기대 추가 |
|---|---|---|---|
| 추가만 | 없음 | 커밋1 | 없음 |
| 커밋된 수정 | MD 끝에 한 줄 추가, 커밋3 | 커밋1 | (SS-16, 오류, MD). 커밋1..HEAD 전체 diff로는 추가로만 보이므로 커밋별 검사가 잡아야 한다 |
| 커밋된 삭제 | MD 삭제, 커밋3 | 커밋1 | (SS-16, 오류, MD) |
| 이름 변경 | `git mv` MD → `D/x.md`, 커밋3 | 커밋1 | (SS-16, 오류, MD) |
| 타입 변경 | MD를 같은 이름 심볼릭 링크로, 커밋3 | 커밋1 | (SS-16, 오류, MD) |
| 작업 트리 수정 | MD에 한 줄 추가(커밋 안 함) | 커밋2 | (SS-16, 오류, MD) |
| stage만 | 위 + `git add` | 커밋2 | (SS-16, 오류, MD) |
| 기준 ref 없음 | 없음 | `no-such-ref` | (SS-16, 경고, `raw/`) |
| upstream 없음, HEAD=기준 | 없음 | 커밋2 | (SS-16, 경고, `raw/`) |
| 얕은 clone | 원본 저장소에 커밋3(아무 파일 추가)을 더한 뒤 `git clone --depth 1 file://<root> shallow`, shallow에서 `git fetch --depth 1 origin <커밋1>:refs/remotes/origin/base` | `origin/base` | (SS-16, 오류, `raw/`) (merge-base를 구할 수 없음) |
| 하위 폴더에서 실행 | `cwd=D`, `--root` 없이 CLI 실행 | 커밋1 | 추가만 사례와 같은 출력 |
| git 아님 | `make_repo(git=False)` | 없음 | (SS-16, 경고, `raw/`) |

이 파일의 단언은 SS-16 줄과 종료 코드만 비교한다(`lintcase.only(counter, "SS-16")`). 조작이 다른 규칙 줄을 만들어도 이 테스트의 관심사가 아니다.

- [ ] **Step 2: 실패 확인** — `-k lint_git`, FAIL.
- [ ] **Step 3: 구현** — storage-rules §9 "SS-16 상세"의 명령 세 개와 상황별 동작 표 그대로. 커밋 범위는 `git rev-list --reverse <merge-base>..HEAD`의 커밋마다 `git diff-tree -r --no-commit-id --name-status --diff-filter=a <c>^ <c> -- ':(top)raw/'`(첫 커밋은 `--root`). 위반 경로는 name-status의 첫 경로. 같은 경로는 한 번만. 기준 관련 경고·오류 경로는 `raw/`.
- [ ] **Step 4: 통과 확인** — PASS.
- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-16 raw/ 변경 금지 검사"`

---

### Task 9: SS-21, 예시 검사, 문서

**Files:**
- Create: `lint/ss_drafts.py`; Modify: `lint/__init__.py`
- Modify: `plugins/screen-spec/docs/install.md` (lint 절), `plugins/screen-spec/skills/init/SKILL.md`(4번 단계에 `screen-spec lint` 언급)
- Test: `tests/screen-spec/test_lint_example.py`

- [ ] **Step 1: 테스트**

- `test_example_lint`: `make_repo(tmp)` → `lint(root, 커밋1)`이 `(0, BASE_OUT)`.
- `test_draft_left`: edits `{"drafts/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md": "x"}` → BASE + (SS-21, 경고, 그 drafts 경로).
- `test_draft_new_version_ok`: drafts에 `v0.0.2` 파일 → BASE만.
- `test_cli_matches_run`: CLI stdout 줄이 `lint.run` 결과의 `format_issue`와 같다.

- [ ] **Step 2: 실패 확인** — `-k example -k draft`, FAIL(SS-21 없음).
- [ ] **Step 3: 구현** — `drafts/<앱>/<화면 폴더>/` 아래 파일명이 `raw/`의 같은 화면 폴더에 있는 파일명과 같으면 그 drafts 파일에 SS-21 경고. install.md "필요한 것" 뒤에 `## 검사` 절: `screen-spec lint [--root] [--base]`, 출력 형식, 종료 코드, CI에서 `fetch-depth: 0`(기존 CI 절과 연결), 규칙 목록은 storage-rules §9.
- [ ] **Step 4: 전체 확인**

Run: `python3 -m unittest discover -s tests/screen-spec` 와 `claude plugin validate .`
Expected: 전부 PASS, validate 통과.

- [ ] **Step 5: 커밋** — `git commit -m "feat: lint SS-21과 예시 검사, 사용법 문서"`

---

## 끝난 뒤

- PR 생성·머지는 사용자가 요청할 때만 한다(git-flow). PR 제목 `feat: 설정 키 교체와 저장 규칙 lint(SS) (#6 PR 1)`, 본문에 이 PR에서 정한 것(위반을 붙이는 경로 규칙, `--base` 기본값 순서, SS-20 메시지 형식)과 `Refs #6`.
- 다음 계획: PR 2(생성 파일 장치, WK 규칙, 예시 위키).
