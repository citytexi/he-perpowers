# llm-wiki 스킬 세트 이식 설계 (#6)

상위 이슈 #3, 이 이슈 #6. 선행 #4(저장 규칙, PR #11), #5(배포, PR #12).
설계 판단 기준은 저장소 `CLAUDE.md`의 "설계 판단 기준"(확장성, 안정성)이다.

## 1. 의도

화면 기획 확정본은 `raw/`에 쌓이고, 디자이너·개발자는 정리된 `wiki/`를 본다(#3).
team-yg-pesonal-agent(이하 "참고 위키", 저장소 `citytexi/team-yg-pesonal-agent`)에서 쓰던 llm-wiki 운영 방식(ingest, query, lint, 미결 동기화)을
플러그인 `screen-spec`으로 옮겨, 어떤 대상 저장소에서도 같은 규칙으로 위키를 운영하게 한다.
동시에 #4 저장 규칙의 기계 검사(SS-00~SS-21)를 구현한다.

## 2. 목표, 비목표, 반목표

목표
- 위키 운영 스킬 `ingest`, `query`, `lint`, `sync-open-questions`를 플러그인에서 제공한다.
- `screen-spec lint` 한 명령이 저장 규칙(SS)과 위키 규칙(WK)을 모두 검사한다.
- 화면 기획 문서를 ingest하면 sources 페이지, 화면 단위 개념 페이지, 미결 항목이 갱신된다.
- 범용 위키 규칙은 플러그인 업데이트와 `screen-spec sync`로 모든 대상 저장소에 반영된다.
- 플러그인이 없는 외부 소비자(다른 저장소 CI가 `wiki/`만 받아 읽는 경우)도 `wiki/conventions.md`와 `wiki/conventions.local.md`만으로 계약을 읽고, 플러그인 체크아웃으로 검증할 수 있다.

비목표
- 화면 모델 형식 확정, 렌더러(#7). lint는 storage-rules §7의 필수 필드만 본다.
- 브레인스토밍 스킬(#8), 비교(#9), 화면 지도(#10).
- 실명 자동 탐지. 기계로 판정할 수 없다.

반목표 (동작해도 실패로 본다)
- 플러그인 업데이트만으로 기존 대상 저장소의 lint 결과가 예고 없이 바뀐다. 허용하는 예외는 둘이고, 둘 다 릴리스 노트에 적는다: 새 검사 규칙 추가, 생성 원본 변경·추가로 생기는 WK-09 경고(sync 안내 포함).
- 도구가 사용자가 쓴 파일이나 더 새 플러그인이 만든 파일을 덮어쓰거나 지운다.
- 옛 플러그인이 새 플러그인이 만든 생성 파일을 옛 내용으로 되돌린다.
- 이식한 파일에 참고 위키 전용 문자열이 남는다.

## 3. 제약

- #3 결정 사항: 배포는 Claude Code 플러그인, 스크립트는 Python 3, 파일 복사 배포 기각.
- `plugins/screen-spec/docs/storage-rules.md`(#4): SS 규칙, 실행 방식, 출력 형식, 종료 코드, fixture 범주. 이 설계는 §1 예시 설정과 §9 출력 수준(`참고` 추가, 5.3) 말고는 바꾸지 않는다.
- `plugins/screen-spec/docs/install.md`(#5):
  - init은 하나이고 없는 파일만 만든다. 예외는 `.gitignore`와 이 설계의 생성 목록 파일(5.2)뿐이다.
  - 설정 파일이 이미 있으면 init 옵션이 아니라 기존 설정 값을 따른다(`build.commit` 규칙). 새 `wiki.*` 키도 같다.
  - 새 명령은 `cli.py` 하위 명령 + `scripts/screen_spec/<모듈>.py`. 출력은 한 줄에 하나, 탭 구분, 첫 칸이 종류. 오류가 있으면 종료 코드 1.
  - YAML 입출력은 `screen_spec.yamlio`(쓰기 함수는 이 이슈가 더한다). 읽기 오류는 `yamlio.READ_ERRORS`·`error_line`으로 그 파일만 오류로 알리고 계속 검사한다.
  - `schema_version` 검사는 `compat.check_schema_value`를 재사용한다(SS-09).
  - 대상 저장소 밖을 가리키는 심볼릭 링크로는 쓰지 않는다. init의 경로 검사를 sync에도 적용한다.
  - 설정 새 키는 선택 키+기본값. Python 3.10+, 외부 패키지 없음(PyYAML 동봉).
- 테스트는 `tests/screen-spec/`, `python3 -m unittest discover -s tests/screen-spec`.

## 4. 접근

### 4.1 범용 규칙을 어디에 두나 — 선택: 생성 파일

| 안 | 내용 | 판단 |
|---|---|---|
| 1. 전부 플러그인 | 대상 저장소엔 프로젝트 소유 파일만 | 외부 소비자가 데이터 계약을 못 읽는다. 계약이 데이터와 떨어진다 |
| **2. 생성 파일** | 정본은 플러그인. `init`·`sync`가 대상 저장소에 만들고 목록 파일에 기록. lint가 낡음을 알린다 | 계약이 데이터와 함께 있다(안정성). sync 한 번으로 업데이트가 반영된다(확장성). 덮어쓰는 것은 목록에 있고 사람이 고치지 않은 파일뿐이다 |
| 3. 템플릿 복사 | 참고 위키 방식 | #3·#5에서 기각. 저장소마다 규칙이 따로 논다 |

사용자가 2를 골랐다.

### 4.2 lint 구조 — 선택: 한 명령, 규칙 ID

`screen-spec lint`가 SS 규칙과 WK 규칙을 같은 출력 형식으로 보고한다.
참고 위키처럼 `lint.py`, `check-status.py`를 따로 두면 출력 계약이 둘이 되고, 테스트가 규칙 ID로 비교할 수 없다.
새 검사는 ID 하나를 더하는 것으로 끝난다.

### 4.3 개인정보·의존 방향 설정 — 선택: 규칙 하나에 키 하나

`wiki.privacy_policy`(#5가 자리만 만든 키)는 없앤다. 묶음 키는 규칙이 늘 때 뜻이 바뀌어 기존 저장소의 lint 결과가 달라지기 때문이다.
키 이름은 저장소의 성질이 아니라 켜는 규칙 하나를 가리킨다. 값이 필요한 규칙은 처음부터 목록으로 둔다.
각 키의 뜻은 아래 표에서 고정한다. 규칙을 더할 때는 키를 새로 만들고, 기존 키에 붙이지 않는다(install.md 키 설명에도 적는다).

| 키 | 형식 | 기본값 | 켜는 규칙 |
|---|---|---|---|
| `wiki.impl_paths` | 문자열 목록 | `[]` | 위키 콘텐츠 페이지가 이 경로 아래를 링크하지 않는다(WK-04). 저장소 루트 기준 경로 접두사. 비면 검사하지 않는다 |
| `wiki.private_pages` | 불리언 | `false` | 개인정보 페이지는 `wiki/personal-private/`에만 두고, 그 폴더는 git이 무시한다(WK-10) |
| `wiki.mask_names` | 불리언 | `false` | ingest가 원문의 실명을 역할 코드(예: `PM-A`, `DES-A`)로 바꿔 적는다. 코드와 실명 매핑은 `wiki/personal-private/`에 두므로 이 폴더도 git이 무시해야 한다(WK-10) |

- `impl_paths` 정규화: NFC, 앞의 `./`·`/` 제거, 끝에 `/` 하나, 중복 제거, 정렬. 비교는 경로 조각 경계로 한다(`app/docs/`는 `app/docs2/x`에 맞지 않는다). 생성 내용과 목록 파일의 설정 지문은 정규화한 값으로 만든다.
- init 옵션 `--privacy-policy`는 `--private-pages`, `--mask-names`, `--impl-path <경로>`(여러 번)로 바꾼다. init 스킬의 질문도 바꾼다.
- 남은 옛 키: `develop`이 기본 브랜치라 마켓플레이스 설치는 이미 0.1.0을 준다. 그 버전으로 만든 설정에 `wiki.privacy_policy`가 있을 수 있다. 조용히 무시하지 않는다. `screen-spec check`와 lint WK-12가 경고하고 새 키로 옮기라고 안내한다(옛 값이 `true`였으면 `private_pages`·`mask_names`를 확인하라고 적는다). `config_version`은 올리지 않는다(필수 키 추가나 기존 키 뜻 변경이 아니다).
- install.md 설정 키 표, storage-rules §1 예시, `docs/examples/screen-spec.config.yaml`, 기존 테스트(`test_init_compat.py`의 `privacy_policy` 기대값)를 고친다.
- 민감 패턴 검사(WK-01)는 설정과 무관하게 항상 오류다.

### 4.4 PR 나누기

| PR | 내용 | 이슈 |
|---|---|---|
| 1 | 설정 키 교체, `screen-spec lint` 골격과 SS-00~21, SS fixture, init 스킬 예시 범용화, `test_no_reference_strings`, 이 설계 문서 | `Refs #6` |
| 2 | 생성 파일 장치(목록 파일, `screen-spec sync`, init 확장), `wiki-conventions.md`·`wiki-rules.md`·템플릿 내용, 소유 파일 템플릿, WK-00~12, 예시 위키, WK fixture, install.md·storage-rules 갱신 | `Refs #6` |
| 3 | 스킬 `ingest`·`query`·`lint`, 시나리오(5.7) | `Refs #6` |
| 4 | `oq_sync` 이식(`screen-spec oq`), WK-13, 스킬 `sync-open-questions` | `Closes #6` |

## 5. 설계

### 5.1 파일 배치

플러그인(`plugins/screen-spec/` 기준)

| 위치 | 내용 |
|---|---|
| `docs/wiki-rules.md` | 운영 규칙(에이전트 지시). 참고 위키 `wiki/CLAUDE.md`의 범용 부분 전부(5.6 목록). 스킬이 `${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`로 읽는다 |
| `docs/wiki-conventions.md` | 데이터 계약 정본. 참고 위키 `conventions.md`를 범용화한 것(5.6). 대상 저장소 `wiki/conventions.md`의 생성 원본 |
| `templates/wiki/` | 페이지 템플릿 `source.md`, `concept.md`, `entity.md`, `synthesis-analysis.md`, `synthesis-lint.md`, 새 `screen.md`(화면 개념 페이지). 대상 저장소 `wiki/templates/`의 생성 원본 |
| `templates/target/` | init이 없을 때만 만드는 소유 파일(아래) |
| `templates/retired.yaml` | 은퇴한 생성 파일 목록(5.2). 처음엔 빈 목록 |
| `skills/{ingest,query,lint,sync-open-questions}/SKILL.md` | `/screen-spec:<스킬>` |
| `scripts/screen_spec/` | lint, 생성, oq 모듈 |

대상 저장소 — 생성 파일 (`sync`가 갱신, 목록 파일에 기록)

| 파일 | 내용 |
|---|---|
| `wiki/conventions.md` | 데이터 계약. 설정 `wiki.*`에 따라 개인정보·의존 방향 절이 달라진다 |
| `wiki/CLAUDE.md` | 짧은 안내: 이 폴더는 screen-spec 위키다, 작업은 `/screen-spec:<스킬>`로 한다, 계약은 `conventions.md`와 `conventions.local.md`, 이 파일과 `conventions.md`는 `screen-spec sync`가 만든다 |
| `wiki/templates/*.md` | 페이지 템플릿. 설정과 무관하다. Obsidian 템플릿으로도 쓴다 |
| `wiki/.screen-spec-generated.yaml` | 생성 목록 파일(5.2). 커밋한다 |

대상 저장소 — 소유 파일 (init이 없을 때만 만든다, 이후 도구가 손대지 않는다)

| 파일 | 내용 |
|---|---|
| `wiki/index.md` | 프론트매터(`tags`, `updated`)와 빈 카탈로그 절, `[[overview]]`·`[[open-questions]]`·`[[conventions.local]]` 링크 |
| `wiki/log.md` | 빈 이력 |
| `wiki/overview.md` | 프론트매터와 빈 개요 |
| `wiki/synthesis/open-questions.md` | 프론트매터, 항목 형식 안내 주석, `<!-- oq-next: 1 -->` |
| `wiki/conventions.local.md` | 프론트매터, 프로젝트 전용 계약 자리(동음이의 사례, 도메인 태그 표). 에이전트 지시는 두지 않는다 |
| `wiki/{sources,concepts,entities}/.gitkeep` | 폴더 골격 |

- 기존 `templates/target/wiki/.gitkeep`은 위 파일로 대체한다.
- 프로젝트별 템플릿이 필요하면 소유 폴더 `wiki/templates.local/`에 같은 이름으로 둔다. 스킬은 `wiki/templates.local/<이름>`이 있으면 그것을, 없으면 `wiki/templates/<이름>`을 쓴다. 생성 파일을 고치지 않고 확장하기 위해서다.
- `.gitignore` 줄 `wiki/personal-private/`: `wiki.private_pages` 또는 `wiki.mask_names`가 켜져 있고 아직 무시되지 않으면 init과 sync가 더한다(기존 `build/screens/` 처리와 같은 방식).
- init 직후 트리는 lint 오류 0이어야 한다(테스트, 5.8).

### 5.2 생성 파일 장치

생성 내용
- 생성 파일의 내용은 (플러그인 버전의 원본, 정규화한 설정 `wiki.*` 값)만으로 정해진다. 같은 입력이면 바이트까지 같다. 줄 끝은 LF.
- 설정에 따라 달라지는 파일은 `wiki/conventions.md`뿐이다.
- 사람이 읽는 안내("이 파일은 `screen-spec sync`가 만든다. 프로젝트 규칙은 `conventions.local.md`에 적는다")는 `conventions.md`, `CLAUDE.md` 내용 안에 문장으로 둔다. 템플릿에는 두지 않는다. 템플릿을 복사해 만든 페이지에 따라 들어가지 않게 하기 위해서다.
- 생성 입력은 언제나 설정 파일 하나다. init이 설정 파일을 새로 만드는 경우에는 쓰려는 설정 값이 입력이다.

목록 파일 `wiki/.screen-spec-generated.yaml`

```yaml
# screen-spec sync가 관리한다. 고치지 않는다
manifest_version: 1
files:
  wiki/CLAUDE.md: {plugin_version: "0.2.0", sha256: "…"}
  wiki/conventions.md: {plugin_version: "0.2.0", sha256: "…", config_sha256: "…"}
  wiki/templates/source.md: {plugin_version: "0.2.0", sha256: "…"}
```

- `sha256`: 마지막으로 쓴(또는 등록한) 내용의 해시. 해시 전에 CRLF를 LF로 바꾼다. Windows `core.autocrlf` 체크아웃이 "손으로 고침"으로 보이지 않게 하기 위해서다.
- `plugin_version`: 그 파일 내용을 마지막으로 쓴 플러그인 버전. 내용을 실제로 다시 쓸 때만 바뀐다.
- `config_sha256`: 설정 의존 파일만. 그 내용을 만든 정규화 설정의 지문.
- 묘비 항목 `{plugin_version, retired: true}`: 은퇴한 생성 파일을 지운 뒤 남기는 항목(#16). `plugin_version`은 은퇴시킨 플러그인 버전이다. 그 파일을 아직 만드는 옛 플러그인은 항목이 더 새 버전이라 행 1에 걸려 되살리지 않는다. 옛 플러그인도 모르는 항목 키를 보존하므로 `manifest_version`은 올리지 않는다. 행 2~6과 WK-09는 묘비를 항목이 없는 것으로 본다. 다시 생성 파일이 된 경로는 쓰거나 등록할 때 묘비 표시를 뗀다.
- 직렬화는 결정적이다: 키 정렬, 문자열은 큰따옴표. 바뀐 항목이 있을 때만 다시 쓴다.
- 모르는 최상위 키와 항목 키는 무시하되 다시 쓸 때 보존한다.
- `manifest_version`이 플러그인이 아는 값보다 크면 sync는 아무것도 쓰지 않고 오류, lint WK-09는 "플러그인 업데이트 필요"로 알린다. 형식을 바꿀 때만 이 값을 올린다.
- 이름이 `.`으로 시작해 lint의 일반 검사 대상이 아니다. WK-00·WK-09만 읽는다.
- 이 파일이 있는 것이 "위키가 초기화됐다"는 판정 기준이다(5.3 WK-00).

`screen-spec sync [--root] [--dry-run] [--force]`
- 하는 일: 생성 파일과 목록 파일, `.gitignore`의 `wiki/personal-private/` 줄만 다룬다. 소유 파일, 설정, 등록부는 만들지 않는다.
- 설정 파일이 없거나 읽을 수 없으면 아무것도 쓰지 않고 오류("먼저 `screen-spec init`").
- 생성 파일마다 위에서부터 첫 번째로 맞는 행을 적용한다.

| # | 상태 | 동작 |
|---|---|---|
| 0 | 목록 파일의 `manifest_version`이 플러그인보다 새것 | 전체 중단, 오류 "플러그인 업데이트 필요" |
| 1 | 목록 항목의 `plugin_version`이 실행 중인 플러그인보다 새것(semver 비교, `compat`에 둔다) | 그 파일은 쓰지 않음, 오류 "플러그인 업데이트 필요" |
| 2 | 파일 없음 | 만들고 목록에 등록 |
| 3 | 현재 내용(LF 정규화)이 새로 만들 내용과 같음 | 쓰지 않음. 목록에 없거나 해시·버전·지문이 다르면 목록만 등록·갱신 |
| 4 | 목록에 있고 해시가 현재 내용과 맞음(사람이 안 고침) | 덮어쓰고 목록 갱신 |
| 5 | 목록에 있고 해시가 현재 내용과 다름(사람이 고침) | 쓰지 않음, 오류. `--force`면 덮어쓰되, git이 추적하는 파일이고 내용(LF 기준)이 HEAD에 커밋된 내용과 같을 때만이다. 아니면 `--force`여도 거부하고 diff나 이유를 보여 준다 |
| 6 | 목록에 없음(사용자 파일) | 쓰지 않음, 오류. `--force`여도 쓰지 않는다 |

- 행 3이 중단 뒤 재실행, 머지 충돌 뒤 파일과 목록이 어긋난 경우를 복구한다. 내용이 이미 맞으면 출처를 따지지 않는다.
- 은퇴: 플러그인이 생성 파일을 없애거나 이름을 바꾸면 그 경로를 `templates/retired.yaml`에 적는다. 한번 적은 경로는 빼지 않는다. sync는 목록에 있고 해시가 맞는 은퇴 파일만 지우고, 항목은 지우지 않고 묘비 항목으로 바꾼다. 파일이 이미 없어도 묘비로 바꾼다. 해시가 다르면 남기고 알림.
- 현재 플러그인이 모르는 목록 항목(생성 원본에도 은퇴 목록에도 없음)은 더 새 플러그인이 만든 것으로 보고 그대로 둔다. 지우지 않는다.
- 거부된 파일은 건너뛰고 나머지는 처리한다. 하나라도 오류가 있으면 종료 코드 1.
- 출력: init과 같은 줄 형식(`생성`, `갱신`, `등록`, `삭제`, `유지`, `알림`, `오류`, `추가` + 탭 + 경로 + 메시지).
- 쓰는 순서: 생성 파일 → 목록 파일 → `.gitignore`. 중간에 실패해도 다시 실행하면 행 3으로 맞춰진다.
- 두 번 실행해도 결과가 같다.

init과의 관계
- init은 같은 생성기로 **없는** 생성 파일만 만든다(행 2만 적용). 이미 있는 생성 파일은 고치지 않는다.
- 목록 파일은 `.gitignore`처럼 init이 고칠 수 있는 예외다: 새로 만든 생성 파일의 항목만 더한다. 이 예외를 install.md에 적는다.
- 순서: 소유 파일 → 생성 파일 → 목록 파일 → `.gitignore` → 설정 파일(마지막, #5 규칙 유지).
- 설정 파일이 이미 있으면 `--private-pages`·`--mask-names`·`--impl-path`는 무시하고 기존 설정을 입력으로 쓴다. 옵션이 설정과 다르면 `알림` 줄을 낸다.

이전(참고 위키에서 옮겨 오는 저장소)
- 손으로 쓴 `wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md`는 목록에 없으므로 sync가 거부한다(행 6, 내용이 다르면). 프로젝트 부분을 `conventions.local.md`·`templates.local/`로 옮기고 지운 뒤 sync한다.
- `wiki/script/`는 더 쓰지 않는다. 지운다.
- `OQ-P-*` 같은 다른 계열 미결 이슈는 sync-open-questions가 `orphan`으로 계속 보고한다. 닫을지는 사람이 정한다.
- 이 절차를 install.md "참고 위키에서 옮기기"에 적는다.

### 5.3 `screen-spec lint`

```
screen-spec lint [--root <경로>] [--base <ref>] [--notes]
```

실행 계약
- 루트, 검사 대상 파일(git이 보는 파일, `.`으로 시작하는 이름 제외), NFC, 정렬, 종료 코드는 storage-rules §9 "실행"을 따르고 WK 규칙에도 적용한다.
- 출력 수준은 `오류`, `경고`, 그리고 `--notes`일 때만 나오는 `참고`다. `참고`는 종료 코드에 영향이 없다. storage-rules §9 출력 문장에 이 세 번째 수준을 더한다.
- 한 (ID, 경로)에 여러 줄이 나올 수 있다(예: index 투영 불일치). 정렬은 경로, ID, 메시지 순.
- 설정 파일을 읽지 못하거나 `config_version`을 이 플러그인이 읽지 못하면(SS-00 오류) 설정이 필요한 WK-04·WK-09·WK-10·WK-12·WK-14는 건너뛴다. 나머지는 돈다.
- 파일 하나를 읽지 못하면(YAML·UTF-8 오류) 그 파일에 해당 규칙 오류를 내고 계속한다.

SS 규칙: storage-rules §9 표 SS-00~SS-21 그대로. SS-09는 `compat.check_schema_value`를 쓴다. SS-17·SS-18이 이슈 본문의 "기획 문서와 화면 모델의 요소·상태 ID 집합 일치" 검사다.

페이지 분류 (WK 규칙이 쓰는 말)
- 위키 페이지: `wiki/` 아래 검사 대상 `.md`. 단 `wiki/templates/`, `wiki/templates.local/`은 템플릿이라 WK-01만 받는다.
- 생성 페이지: `wiki/CLAUDE.md`, `wiki/conventions.md`, 그리고 더 새 플러그인이 목록 파일에 적은 `wiki/templates/` 밖 경로(목록의 `manifest_version`이 더 새것이거나, 항목의 `plugin_version`이 더 새것이거나 읽을 수 없음). WK-01, WK-09만 받는다.
- 콘텐츠 페이지: `wiki/sources/`, `wiki/concepts/`, `wiki/entities/` 아래 페이지, `wiki/overview.md`, `wiki/synthesis/open-questions.md`.
- 보고서: `wiki/synthesis/lint-*.md`.
- `wiki/personal-private/`: git이 무시하면 검사 대상이 아니다. 추적되면 일반 위키 페이지와 같이 검사한다(WK-01 포함).

링크 해석 (WK-03·WK-04·WK-05·WK-07 공통)
- 위키 링크: `[[대상]]`, `[[대상|별칭]]`, `[[대상#절]]`, `![[대상]]`(임베드). `대상`을 NFC로 정규화한다. HTML 주석, 코드 펜스(인용 `>` 안의 펜스 포함), 들여쓴 코드 블록(빈 줄 뒤 4칸 이상. 목록 안의 들여쓰기는 코드가 아니다), 인라인 코드 안은 링크가 아니다.
- `대상`이 `impl_paths` 접두사로 시작하면 구현 문서 링크다: 저장소 루트 기준 `대상` 또는 `대상.md`가 있는지만 본다(없으면 WK-03). stem 해석을 하지 않는다.
- 그 밖에는 마지막 `/` 뒤 조각을 이름으로 쓰고, 끝의 `.md`는 뗀다. 다음 순서로 찾는다: ① 위키 페이지 stem(생성 페이지·템플릿 제외), ② `raw/` 안 파일명(확장자 포함, 예: `….screen.yaml`), ③ `raw/` 안 `.md`의 stem, ④ `raw/assets/` 안 파일명(이미지 임베드). 이미지는 `raw/assets/`에만 둔다(wiki-rules 이미지 규칙).
- 추적되지 않는 `wiki/personal-private/` 페이지로 가는 링크는 찾을 수 없으므로 깨진 링크다. 추적되는 페이지는 비공개 페이지를 링크하지 않는다.
- 마크다운 링크 `[t](경로)`: 스킴이 있거나(`https:` 등) `#`으로 시작하면 무시한다. 상대 경로는 그 페이지의 폴더 기준으로 풀고 저장소 루트 기준으로 정규화한다. WK-04에만 쓴다(존재 검사는 하지 않는다).

WK 규칙

| ID | 검사 | 수준 | 위반을 붙이는 경로 |
|---|---|---|---|
| WK-00 | 목록 파일 `wiki/.screen-spec-generated.yaml`이 없는데 `wiki/` 아래에 `.md`가 있다. 이 경우 WK-01만 돌리고 나머지 WK 규칙은 돌리지 않는다. 목록 파일도 `.md`도 없으면 WK 규칙 전체를 돌리지 않고 아무것도 출력하지 않는다 | 경고 | `wiki/` |
| WK-01 | 민감 패턴: 이메일, 휴대전화 번호, 키·비밀번호·토큰 대입, JWT, 주민등록번호, 홈 디렉터리 절대 경로(`/Users/<이름>`, 아래 경로가 더 있는 `/home/<이름>/…`. `{`·`:`로 시작하는 조각은 이름이 아니다. `/home/feed`·`/home/:id` 같은 라우트를 홈 디렉터리로 잘못 보지 않기 위해서다). 대상: 모든 위키 페이지(생성 페이지·템플릿·보고서 포함). 메시지에는 종류와 줄 번호만 적고 찾은 원문은 적지 않는다 | 오류 | 그 파일 |
| WK-02 | 프론트매터: 대상은 위키 페이지 중 생성 페이지, 템플릿, `wiki/log.md`를 뺀 전부. 첫 줄 `---`로 시작하는 YAML 매핑이고 파싱된다. `tags`(비지 않은 목록), `updated`(`YYYY-MM-DD` 문자열)가 있다. 콘텐츠 페이지 중 `sources/`·`concepts/`·`entities/`는 `sources`(목록)도 있다. `status`는 WK-08이 본다 | 오류 | 그 파일 |
| WK-03 | 깨진 링크: 위 해석으로 찾지 못한 위키 링크. 콘텐츠 페이지와 `wiki/index.md`에서는 오류, 그 밖의 위키 페이지(`log.md`·보고서 제외)는 경고. `log.md`와 보고서는 검사하지 않는다 | 오류/경고 | 링크가 있는 파일 |
| WK-04 | 의존 방향: 콘텐츠 페이지가 `impl_paths` 아래를 위키 링크나 마크다운 링크로 가리킨다. `wiki/index.md`는 허용. 그 밖의 위키 페이지는 `--notes`일 때 `참고` | 오류 | 링크가 있는 파일 |
| WK-05 | 고아: 대상은 `sources/`·`concepts/`·`entities/` 페이지와 보고서가 아닌 `synthesis/` 페이지(open-questions 제외). 인바운드는 `log.md`, 보고서, 생성 페이지, 자기 자신을 뺀 위키 페이지에서 센다. 0이면 오류. 1이면 `--notes`일 때 `참고`(약연결) | 오류 | 그 파일 |
| WK-06 | raw↔sources(stem 기준): `raw/` 아래(하위 폴더 포함, `raw/assets/` 제외) 모든 `.md`에 `wiki/sources/<stem>.md`가 있다(없으면 raw 파일에 붙임). sources 페이지마다 같은 stem의 raw `.md`가 있다(없으면 sources 페이지에 붙임). sources 페이지 프론트매터 `sources:`는 `raw/` 안 파일명(경로 없이, `.md`나 `.screen.yaml`) 목록이고 자기 원본 파일명을 포함한다. 화면 모델은 sources 페이지를 요구하지 않는다. sources 페이지는 `wiki/sources/` 바로 아래 페이지다. 하위 폴더 안 페이지는 짝짓지 않고 그 페이지에 오류를 붙인다 | 오류 | 위 |
| WK-07 | 출처 추적: `concepts/`·`entities/` 본문이 링크한 sources 페이지 stem이 프론트매터 `sources:`에 원본 파일명으로 있다 | 오류 | 그 파일 |
| WK-08 | 판본 상태: 아래 "WK-08 상세" | 오류/경고 | 아래 |
| WK-09 | 생성 파일: 아래 "WK-09 상세" | 경고/오류 | 그 생성 파일 |
| WK-10 | `wiki.private_pages` 또는 `wiki.mask_names`가 켜져 있는데 `wiki/personal-private/`가 git에서 무시되지 않는다(`git check-ignore`. 대표 이름 `x`, `x.md`, `x.yaml`, `d/x.md`가 모두 무시되어야 한다), 또는 그 폴더 안 파일이 이미 추적되고 있거나 무시되지 않는 추적 전 파일이 있다. git 저장소가 아니면 경고 하나로 생략 | 오류 | `wiki/personal-private/` 또는 추적되는 파일 |
| WK-11 | stem 고유성: `raw/` 안 `.md` stem이 겹친다(모든 하위 폴더 포함). 위키 페이지 stem이 겹친다(템플릿 제외). 위키 링크와 sources 짝짓기가 stem 기준이기 때문이다 | 오류 | 겹치는 파일마다 |
| WK-12 | 설정에 없앤 키 `wiki.privacy_policy`가 남아 있다 | 경고 | `screen-spec.config.yaml` |
| WK-13 | open-questions 형식: `### [YYYY-MM-DD] …` 제목, 항목마다 `- **상태**:` 필드, `- **ID**: OQ-W-<n>` 줄이 있으면 형식이 맞고 ID가 문서 안에서 중복되지 않는다, `oq-next` 마커가 하나이고 가장 큰 ID보다 크다. oq_sync의 파서를 그대로 쓴다(PR 4) | 오류 | `wiki/synthesis/open-questions.md` |

WK-08 상세
- 대상: `wiki/sources/` 페이지.
- 참고 `check-status.py`의 검사를 모두 옮긴다. 붙이는 경로:
  - `status` 누락·값 오류(`current`·`superseded`·`partial`), `superseded`·`partial`인데 `superseded_by` 없음, `partial`인데 `scope` 없음, `current`인데 `superseded_by` 있음, `superseded_by`·`supersedes` 대상 페이지 없음 → 그 페이지.
  - 체인이 `current`에서 끝나지 않음, 사이클 → 체인을 시작한 페이지마다 한 줄.
  - `supersedes: [B]`인데 B의 `superseded_by`에 이 페이지가 없음 → 오류, `supersedes`를 가진 페이지. `superseded_by: [B]`인데 B의 `supersedes`에 없음 → 경고, `superseded_by`를 가진 페이지.
  - index 투영: `wiki/index.md`에 `- [[<stem>]]`으로 시작하는 줄이 없거나, 토큰이 `status`와 맞지 않음(`current` → `**현행 정본**`, `superseded` → `🔁`만, `partial` → 둘 다) → `wiki/index.md`, 페이지마다 한 줄.
- 화면 기획 판본(원본이 설정 `apps`에 있는 `raw/<앱>/<화면 폴더>/`의 기획 문서)에 더하는 검사. 화면은 원본의 화면 폴더로 묶고, 버전은 파일명의 `vX.Y.Z`를 정수 세 개로 비교한다. sources 페이지가 없는 버전은 WK-06만 보고하고 여기서는 건너뛴다:
  - `status`는 `current`·`superseded`만. `partial`이면 그 페이지.
  - `current`가 없으면 가장 큰 버전의 페이지. `current`가 가장 큰 버전이 아니면 그 페이지.
  - `superseded_by`는 원소 하나이고, 같은 화면 폴더의 바로 다음 버전 stem이다. 아니면 그 페이지.

WK-09 상세 (목록 파일이 있을 때)

| 상황 | 수준 | 메시지 요지 |
|---|---|---|
| 목록 `manifest_version` 또는 항목 `plugin_version`이 실행 중인 플러그인보다 새것 | 경고 | 플러그인 업데이트 필요 |
| 현재 플러그인의 생성 파일이 없거나 목록에 없음 | 경고 | `screen-spec sync` 필요 |
| 해시가 현재 내용과 다름(손으로 고침) | 경고 | 고친 내용을 `*.local`로 옮기고 sync |
| 설정 의존 파일의 `config_sha256`이 현재 설정 지문과 다르고 내용(LF 기준)도 현재 설정으로 만든 내용과 다름 | 오류 | 설정이 바뀌었는데 계약 파일이 옛 설정을 말한다. sync 필요 |
| 설정 의존 파일의 `config_sha256`이 다르거나 없지만 내용은 현재 설정으로 만든 내용과 같음 | 경고 | 내용은 현재 설정과 맞고 목록만 옛 지문이다. sync로 목록을 갱신한다 |
| 내용이 현재 플러그인으로 만든 내용과 다름(그 밖. `config_sha256`이 없는 옛 항목 포함) | 경고 | `screen-spec sync` 필요 |
| (생성 파일과 따로) 목록 항목인데 현재 플러그인의 생성 파일·은퇴 목록에 없고 더 새 플러그인이 쓴 것도 아님 | 경고 | 현재 플러그인이 모르는 목록 항목이다. 그 경로는 일반 페이지로 검사한다 |

설정 변경은 그 저장소 스스로의 변경이라 오류로 둔다. 플러그인 업데이트로 생기는 차이는 경고로 둔다(반목표 예외). 지문만 다르고 내용이 맞으면(지문 규칙이 바뀐 플러그인 업데이트, `config_sha256` 키가 없는 옛 항목) 계약 파일이 옛 설정을 말하는 것이 아니므로 경고다.

### 5.4 스킬

공통
- 규칙은 `${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`와 대상 저장소 `wiki/conventions.md`, `wiki/conventions.local.md`에서 읽는다. 템플릿은 `wiki/templates.local/` → `wiki/templates/` 순.
- 작업 끝에 `screen-spec lint`를 돌려 오류 0까지 고친다(참고 위키의 "lint 돌려줘를 기다리지 않는다" 유지). **WK-01은 예외**: 고치지 않고 파일과 줄을 사용자에게 보고해 처리 방법(삭제, 마스킹, `personal-private` 이동)을 확인한다. 처리 전에는 커밋하지 않는다.
- 두 번째 예외는 이번 ingest 대상이 아닌 원본의 WK-06이다. 그 원본의 페이지를 대신 만들지 않고, ingest할 원본이 남았다고 보고한다.
- `raw/`는 읽기만 한다. `raw/<앱>/` 쓰기는 #8 스킬만 한다(storage-rules §4).
- 실명 마스킹은 `wiki.mask_names`, 개인정보 페이지 위치는 `wiki.private_pages`가 켜졌을 때만 적용한다.
- 등록부(`screen-ids.yaml`)에 있지만 개념 페이지가 아직 없는 화면은 링크 없이 `` `<화면ID>` <이름> (미기획) ``처럼 적는다. 등록부에 없으면 링크와 이름 없이 ID만 코드 서식으로 적는다(예: 시나리오의 `` `G-001` ``).

`ingest` — 참고 스킬의 분석 → 생성 2단계, 단일·배치 모드를 유지한다.
- 분석 단계는 화면 기획 문서에도 계열 간 대체 관계(정책 원본이 화면 기획 문서로 대체되는지, 그 범위가 일부인지)를 반드시 검토한다. 화면 폴더 안의 판본 관계는 폴더와 버전이 정하지만(storage-rules §5), 다른 계열과의 관계는 명시 필드만 근거다.
- 화면 기획 문서(`raw/<앱>/…/*.md`, `type: screen-spec`)일 때 더하는 일:
  - sources 페이지 `wiki/sources/<stem>.md`, `status: current`, `sources: [<원본 파일명>, <같은 버전 화면 모델 파일명>]`. 같은 화면 폴더의 직전 버전 페이지를 `status: superseded`, `superseded_by: [<새 stem>]`으로 바꾸고, 새 페이지에 `supersedes: [<직전 stem>]`. `partial`은 쓰지 않는다.
  - 화면 개념 페이지 `wiki/concepts/<화면ID>-<화면이름>.md`(템플릿 `screen.md`). 페이지 생성 임계 기준과 무관하게 화면마다 하나. 내용: 현행 판본 링크, 진입·다음 화면, 상태·요소 요약(화면 모델 ID로), 버전 이력, `## 미결`, `## 연관`. 새 버전마다 갱신.
  - 어떤 화면을 처음 ingest하면, 그 화면을 링크 없이 적어 둔 다른 개념 페이지를 찾아 링크로 바꾼다.
  - 기획 문서의 "미확정 사항"을 open-questions에 반영한다(아래 "미확정 항목").
  - 화면 모델은 sources 페이지를 만들지 않는다. 개념 페이지와 sources 페이지에서 링크한다.
  - 화면 폴더에 정리 안 된 판본이 여럿이면 버전 순서대로 처리한다.

미확정 항목
- 형식(wiki-rules open-questions 절에 둔다):
  ```markdown
  ### [<기획 문서 date>] <화면ID> <요약>
  - **출처**: [[<stem>]]
  - **상태**: 미해결
  - **해소 메모**:
  ```
  상충 항목은 참고 형식(`- **출처 A**`, `- **출처 B**`)을 유지한다. 날짜는 기획 문서 프론트매터 `date`라서 결정적이다.
- 같은 화면의 새 버전을 ingest할 때, 새 미확정 사항마다 그 화면의 기존 미결 항목(출처가 같은 화면 폴더의 판본)과 뜻이 대응하면 그 항목의 출처에 새 판본을 더하고 새 항목을 만들지 않는다. 대응이 없을 때만 새 항목을 만든다.
- 직전 버전에 있던 미확정 사항이 새 버전에서 빠졌고 개정 이력에 해소가 적혀 있으면: 상태 `해소됨`, 해소 메모에 새 판본 링크, 개념 페이지 `## 미결`에서 빼고 관련 ⚠️ 마커를 지운다(참고 위키의 하류 반영 절차).
- 빠졌는데 개정 이력에 해소 기록이 없으면 상태를 바꾸지 않고 사용자에게 확인을 요청한다(storage-rules §8 "미확정 사항" 위반 가능성).

`query` — 참고 스킬을 범용화한다. 근거 우선순위와 부정 매칭(`해소됨`이 아닌 것은 모두 미결)을 유지한다.

`lint` — `screen-spec lint --notes`를 돌린 뒤 기계 검사 밖 항목(모순, 해소분 하류 반영, 데이터 공백, stale)을 읽어서 판단한다. 보고서는 `wiki/synthesis/lint-YYYY-MM-DD.md`(템플릿 `synthesis-lint.md`), log에 한 줄. 보고서는 고아 검사 대상이 아니다.

`sync-open-questions` — 5.5.

### 5.5 미결 동기화 (`screen-spec oq`)

출처: 참고 저장소 `parfait/script/oq_sync.py`, `parfait/script/test_oq_sync.py`, 설계 `docs/superpowers/specs/2026-08-10-open-questions-github-issue-sync-design.md`. 스크립트는 `scripts/screen_spec/oq_sync.py`, 테스트는 `tests/screen-spec/test_oq_sync.py`로 이식한다.

명령: `screen-spec oq assign-ids [--check] | plan --out <경로> | apply <계획> [--limit N]`
- `plan --out`은 필수다. 계획 파일이 저장소 안에 생기지 않게 하기 위해서다. 스킬은 세션 임시 폴더를 쓴다.

일반화
- 대상 문서는 `wiki/synthesis/open-questions.md` 하나. 계열 문자는 `W` 하나. ID 형식 `OQ-W-<n>`, 라벨 `oq:wiki`와 상태 라벨(`oq:open`, `oq:partial`, `oq:blocked`, `oq:resolved`)은 유지한다. 나중에 문서를 더할 때 형식을 바꾸지 않고 계열만 더하기 위해서다. 다른 계열, 그 라벨과 설명 문자열은 지운다.
- 저장소 루트는 `--root`·`git rev-parse`로 찾는다. 문서 경로는 git 최상위 기준이다. `gh` 호출의 작업 폴더는 루트로 고정한다.
- 이슈 조회는 `--label oq:wiki --state all`로 한정한다. 일반 저장소의 평범한 이슈를 보고에 섞지 않고, 이슈가 많은 저장소에서 상한 밖 oq 이슈를 놓쳐 중복 생성하는 것을 막는다. 상한에 닿으면 계획을 만들지 않고 오류.
- `unmanaged`는 `oq:wiki` 라벨이 있는데 `oq-id` 마커가 없는 이슈다.
- 이슈 본문의 원본 링크 브랜치는 `gh repo view --json defaultBranchRef`로 얻는다(`main` 고정을 없앤다).
- `apply`는 계획의 저장소가 현재 저장소와 다르면 중단한다(참고 동작 유지). `.applied` 마커를 유지하고, 더해서 이슈를 만들기 직전에 같은 `oq-id` 마커의 이슈를 다시 조회해 있으면 건너뛴다. 다른 머신에서 같은 계획을 apply해도 중복 이슈가 생기지 않게 하기 위해서다.
- 라벨은 `gh label create --force`로 만들어 같은 이름 라벨의 색·설명을 덮는다. 대상 저장소에 `oq:*` 라벨을 다른 뜻으로 쓰고 있으면 덮인다는 점을 install.md에 적는다.
- 출력은 다른 명령과 같은 줄 형식, 오류면 종료 코드 1. 계획 JSON 형식은 그대로 둔다.

스킬 게이트
- 참고 스킬의 게이트를 유지한다: `plan`까지는 확인 없이, `apply`는 사용자 승인 뒤. `orphan`은 자동으로 닫지 않는다. 같은 계획을 두 번 apply하지 않는다.
- `assign-ids`·`plan`·`apply`는 기본 브랜치에 머지된 문서로만 실행한다. 두 브랜치가 각자 `assign-ids`를 돌려 같은 ID가 생기는 것을 막기 위해서다. 그래도 생긴 중복은 WK-13이 잡는다.
- `assign-ids`가 문서를 바꾸면 대상 저장소의 브랜치 정책대로 브랜치를 만들어 커밋한다. 참고 스킬의 브랜치 이름·커밋 메시지 고정 문구와 참고 위키 전용 스킬·저장소 언급은 지운다.

### 5.6 범용화

옮기는 범위 — 참고 위키 `wiki/CLAUDE.md`의 다음을 `wiki-rules.md`로 빠짐없이 옮긴다:
디렉터리 구조, 공통 규칙(raw 불변, 링크 형식, 의존 방향은 `impl_paths` 조건부로, frontmatter, 작업 완료 시 index·log·lint, 언어: 위키 내용은 한국어, 개인 데이터는 설정 조건부로), 근거 우선순위, 판본 상태 작업 지시(직전 판본 1건만 갱신), 페이지 생성 임계 기준, 워크플로(ingest 단일·배치, query, lint), 페이지 템플릿 공통 규약(`## 미결`, `## 연관`, `(vX 현행, [[소스]])`, 상충 마커), open-questions 형식과 상태 판정, 이미지 처리(`raw/assets/`), 확장성 경로(qmd), index·log 구조.
- 계약에 해당하는 내용(상태 의미, 부정 매칭, 마커, 의존 방향 원칙, 동음이의 원칙)은 `wiki-conventions.md`에만 두고 `wiki-rules.md`는 참조한다(참고 위키의 중복 금지 원칙).
- 파일명 규칙에 예외를 적는다: sources 페이지는 원본 stem 그대로, 화면 개념 페이지는 `<화면ID>-<화면이름>`(한글 허용, NFC).
- 도메인 태그 표는 `conventions.local.md` 몫이다. 플러그인 템플릿의 `tags`는 `[source]`, `[concept]`처럼 종류만 적는다.

`wiki-conventions.md`에서 바꾸는 것
- §1 계층: `conventions.local.md`가 계약의 일부라고 적는다. 외부 소비자는 두 파일을 함께 읽는다.
- §2 판본: `raw/<앱>/` 화면 기획 판본은 화면 폴더와 버전으로 계열이 정해지고 `status`는 `current`·`superseded`만 쓴다는 예외를 적는다(storage-rules §5). 그 밖에는 "파일명으로 계열을 추론하지 않는다, 명시 필드만 근거"를 유지한다.
- §5 동음이의: 원칙만 두고 사례는 `conventions.local.md`로 보낸다. 예시는 `sample` 앱의 가상 사례로 쓴다.
- §6 링크·의존 방향: `wiki.impl_paths`가 비어 있으면 "이 저장소는 구현 문서 경로를 지정하지 않았다", 있으면 그 목록을 적는다(설정 의존 절).
- §7 검증: 플러그인 저장소를 체크아웃해 `python3 <체크아웃>/plugins/screen-spec/bin/screen-spec lint --root <대상 저장소>`로 검증한다고 적는다. Claude Code가 없어도 된다(Python 3.10+, git).
- §8 개인정보: `wiki.private_pages`·`wiki.mask_names` 값에 따라 해당 문장만 넣는다(설정 의존 절). 역할 코드 형식 예시는 `PM-A`, `DES-A`.

템플릿에서 바꾸는 것
- `source.md`: 섹션명을 규약대로 `## 미결`, `## 연관`으로 맞춘다. 화면 기획 판본은 `partial`을 쓰지 않는다는 주석.
- `entity.md`: "플랫폼 / 담당"의 마스킹 코드·private 서브모듈 문장과 "구현" 절의 링크 금지 문장을 뺀다. 설정 조건부 지시는 `wiki-rules.md`가 갖는다. 템플릿은 설정과 무관해야 한다(5.2).
- `synthesis-lint.md`: `screen-spec lint` 출력 기준으로 다시 짠다. 절: 민감 데이터(WK-01), 저장 규칙(SS), 링크·고아(WK-03·05), raw↔sources(WK-06), 판본 상태(WK-08), 생성 파일(WK-09), 의존 방향(WK-04, `impl_paths`가 있을 때), 사람 판단 항목(모순, 하류 반영, 공백, stale), 미결 현황(부정 매칭), 결론. 옛 스크립트 실행 문구는 지운다.
- `screen.md`: 새로 만든다(5.4 화면 개념 페이지 내용).

지울 것
- 참고 위키의 제품·팀·플랫폼 고유명(앱 이름, 구현 폴더명, 저장소 이름, 역할 코드 예시, private 서브모듈 언급, 실제 사례 설명과 날짜).
- 기존 플러그인 파일의 참고 위키 문자열: `skills/init/SKILL.md`의 앱 이름 예시와 접두사 예시 `A,G,C`를 `sample`, `A,H`로 바꾼다(PR 1).

`test_no_reference_strings` (PR 1)
- `plugins/screen-spec/` 아래 모든 텍스트 파일을 NFC로 정규화해 금지 문자열 목록으로 검사한다. 목록은 테스트 파일에 둔다.
- 목록 범주: 참고 위키 앱·제품명(영문·한글), 저장소 이름 변형, 구현 폴더명, 역할 코드 접두사, 참고 위키 전용 스킬 이름, 참고 위키 사례 용어.
- 예시가 쓰는 화면 ID(`A-001`, `A-002`, `H-001`)는 목록에 넣지 않는다.
- 시나리오 정책 원본은 참고 전용 문자열을 바꾼 사본을 `tests/screen-spec/scenarios/ingest-query/input/`에 두고, 시나리오 폴더 전체를 `test_no_reference_strings`로 검사한다(#15 완료 조건). 플러그인 밖이라 설치되지는 않는다.

### 5.7 시나리오 (완료 조건 4)

입력
- 빈 대상 저장소에 `screen-spec init --app sample --prefixes A,H`, 등록부는 예시와 같다(`A-001`, `A-002`, `H-001`).
- 참고 원본 `raw/A-001-스플래시-정책-v0.1.md`: `raw/` 바로 아래의 일반 정책 원본. llm-wiki 규칙을 따른다.
- 예시 기획 문서와 화면 모델 `raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.{md,screen.yaml}`.
- 순서: 정책 원본 ingest → 기획 문서 ingest → query "스플래시가 끝나면 어느 화면으로 가나, 확정됐나?"

기대 결과 (구조로 단언하는 테스트 `test_scenario_tree`가 결과 트리에서 확인한다)
- `wiki/sources/`에 두 stem의 페이지가 있고 둘 다 `status: current`, 둘 다 `supersedes`가 없다. 두 원본은 판본 계열이 달라 서로 대체하지 않는다.
- `wiki/concepts/A-001-스플래시.md`가 있고 프론트매터 `sources`에 두 원본 파일명이 모두 있다.
- 다음 화면 상충: 정책 원본은 토큰이 유효하면 `G-001`(등록부에 없음, 링크 없이 ID만), 기획 문서는 `H-001`. 개념 페이지에 이 상충의 ⚠️ 마커가 있고, open-questions에 제목 정규식에 맞는 `A-001` 상충 항목(`출처 A`·`출처 B`)이 있다. 3.5초 노출은 양쪽이 같아 상충이 아니다.
- 기획 문서의 미확정 사항 5개가 각각 open-questions 항목(`### [2026-11-25] A-001 …`, 상태 `미해결`)으로 있다.
- 개념 페이지의 다음 화면 `H-001`, `A-002`는 링크 없이 `(미기획)`으로 적혀 있다.
- `screen-spec lint` 오류 0. 경고는 SS-20 두 줄만.
- query 답 기록에 개념 페이지와 open-questions 링크가 있고, "미확정(상충)"으로 답한다.

실행과 기록
- 시나리오는 LLM 스킬이라 사람이(또는 에이전트가) `tests/screen-spec/scenarios/ingest-query/README.md` 절차대로 실행한다.
- 실행 결과 트리를 `tests/screen-spec/scenarios/ingest-query/result/`에 커밋하고, query 답과 체크리스트 결과를 `record.md`에 남긴다. PR 3 본문에 요약한다.
- 생성 원본이 바뀌면 결과 트리에 `screen-spec sync`를 돌려 갱신한다(다시 ingest하지 않는다). 생성 파일 바이트 일치 테스트(5.8)가 갱신을 강제한다.
- 이 절차는 #3 완료 조건의 "점검 절차 문서"의 일부가 된다.

### 5.8 테스트

fixture 실행 방식
- 사례마다 새 임시 git 저장소를 만든다: 커밋 1(빈 트리) → 커밋 2(예시 사본 + 사례 overlay). `--base <커밋 1>`로 lint를 돌린다. he-perpowers 저장소의 추적 상태, `.gitignore`, 기준 ref가 결과에 섞이지 않게 하기 위해서다.
- 사례는 예시 사본 위에 바꿀 파일만 얹는 overlay로 둔다. 예시가 바뀌어도 사례가 함께 흔들리지 않게 하기 위해서다.
- 기대 출력은 (ID, 수준, 경로) 다중집합과 종료 코드다. 같은 (ID, 수준, 경로) 줄의 개수까지 비교한다.
- 정적 트리로 만들 수 없는 사례(SS-16, WK-09 해시 변조·버전, WK-10 `check-ignore`·추적 파일)는 생성 스크립트로 만든다.

사례
- SS: storage-rules §9 "#6이 만들 fixture" 그대로.
- WK: 규칙마다 위반 하나를 심은 사례. 수준이 둘인 규칙(WK-03, WK-08, WK-09)은 수준마다.
- 위반이 없어야 하는 사례(출력이 예시 기준 출력과 같아야 함): 주석·코드 펜스·인라인 코드 안 링크, `[[a|b]]`, `[[a#b]]`, `![[x.png]]`(`raw/assets/`), NFD 파일명, `index.md`의 구현 경로 링크, 추적되지 않는 `personal-private`, 템플릿 폴더, lint 보고서, 고아 제외 페이지, 판본 계열이 다른 두 `current`, `impl_paths` 경계(`app/docs` 대 `app/docs2`).

예시
- `test_example_lint`: 예시(`docs/examples/`)를 임시 저장소에서 lint하면 정확히 SS-20 경고 두 줄(A-001 화면 모델에 `A-002`, `H-001` 각각 한 줄)이고 종료 코드 0이다(storage-rules §9).
- `test_example_generated` (PR 2부터): 예시의 생성 파일과 목록 파일이 현재 생성기 출력과 바이트까지 같다. 결과 트리(5.7)에도 같은 테스트.

init·sync·compat
- `test_init_lint_clean`: 빈 저장소에 init 직후 lint 오류 0. lint 보고서 하나를 더한 트리도 오류 0.
- init: 새 옵션 세 개, 설정 파일이 있을 때 옵션 무시와 `알림`, 두 번 실행 결과 같음, 손으로 쓴 `wiki/conventions.md`가 있을 때 그대로 두고 WK-09 경고.
- sync: 동작 표 행 0~6 각각, `--force` 거부 두 경우, `--dry-run`, 목록 파일 손상·누락, 설정 변경 뒤 `conventions.md`만 다시 만들어짐, 은퇴 파일 삭제와 보존, 모르는 항목 보존, CRLF 체크아웃에서 변화 없음, `.gitignore` 줄 추가, 두 번 실행 결과 같음.
- compat: 옛 키 `wiki.privacy_policy` 경고(`check`, WK-12), 더 새 `manifest_version`.

oq (PR 4)
- 참고 테스트 이식에 더해: 루트 탐색, 계열 `W`만, 라벨 한정 조회, 기본 브랜치 링크, apply 직전 재조회로 중복 방지, `plan --out` 필수.
- 템플릿·예시·결과 트리의 `open-questions.md`가 `oq assign-ids --check`와 WK-13을 통과한다.

범용화
- `test_no_reference_strings`(5.6).

## 6. 완료 조건 대응

#6 본문의 `lint.py`는 `screen-spec lint`(4.2)로, "`init` 두 번"은 init과 sync 두 번으로 읽는다.

| #6 완료 조건 | 확인 방법 |
|---|---|
| 위반을 심은 예제 위키에서 lint가 기대 목록과 똑같이 보고 | fixture 테스트(5.8) |
| 이식 파일에 참고 위키 전용 문자열 없음 | `test_no_reference_strings`(5.6) |
| init 두 번 실행해도 결과 같음 | init·sync 테스트(5.8) |
| A-001 ingest·query 시나리오 통과 | 5.7 기대 결과 + `test_scenario_tree` |

## 7. 문서 갱신 목록

- `install.md`: 설정 키 표(새 키 셋, 키마다 "규칙을 더하지 않는다"), 옛 키 안내, init 옵션, `screen-spec sync`와 `lint` 사용법, 목록 파일 예외, "업데이트" 절(업데이트 뒤 `screen-spec sync`, `wiki/`는 sync를 실행할 때만 바뀐다, 생성 내용이 바뀐 릴리스는 WK-09 경고를 만든다), "참고 위키에서 옮기기"(5.2), `oq:*` 라벨 덮어쓰기 주의, 외부 소비자 검증 방법.
- `storage-rules.md`: §1 예시 설정, §9 출력 수준 `참고`.
- 릴리스 노트 규칙: 새 lint 규칙, 생성 원본 변경·추가, 은퇴 파일은 릴리스 노트에 적는다.

## 8. 빌더에게 남긴 것

- lint 모듈 분할과 내부 자료구조.
- 금지 문자열 목록의 구체 내용(5.6 범주를 덮을 것).
- 민감 패턴 정규식 세부(참고 위키 패턴 출발, 오탐 예시를 위반 없음 사례로).
- `wiki-rules.md`, `wiki-conventions.md`, 템플릿의 문장(5.6 범위를 빠짐없이).
- 시나리오 실행 자동화를 `claude -p`로 더 할지.

## 9. 이 설계에서 정한 것

사용자가 정한 것
- 생성 파일 방식(4.1), 한 명령 lint(4.2), 규칙 하나에 키 하나(4.3)와 키 이름 `wiki.private_pages`, 외부 소비자 검증 경로 명시(5.6 §7).

설계자 판단 (리뷰 반영 포함)
- 목록 파일로 추적, 해시는 LF 정규화, 버전은 쓸 때만 갱신, 새 플러그인 결과를 옛 플러그인이 덮지 않음, 은퇴 목록, 모르는 항목 보존(5.2).
- 위키 초기화 판정은 목록 파일 하나(WK-00).
- sources 짝짓기는 이슈 본문의 "상대경로"가 아니라 stem 기준이다. 위키 링크가 stem 기준이라 stem 고유성(WK-11)이 어차피 필요하고, 그 위에서 stem 짝짓기가 1:1을 보장한다.
- WK 규칙 번호·수준·붙이는 경로(5.3). 첫 릴리스 전까지는 번호를 바꿀 수 있다.
- 미기획·미등록 화면은 링크 없이 적고, 처음 ingest할 때 링크로 바꿈(5.4).
- 미확정 항목 형식, 날짜는 문서 `date`, 같은 미결은 갱신, 해소 기록 없이 빠지면 사용자 확인(5.4).
- oq ID 형식과 계열 유지, 라벨 한정 조회, `plan --out` 필수, 기본 브랜치에서만 실행(5.5).
- 시나리오 기대 결과(5.7).
- PR 네 개 분할(4.4).
