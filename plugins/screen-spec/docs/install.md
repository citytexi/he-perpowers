# screen-spec 설치와 배포

화면 기획 플러그인 `screen-spec`을 대상 저장소에 설치하고 초기화하는 방법이다.
저장 규칙은 [storage-rules.md](storage-rules.md)에 있다.

이 문서와 규칙 문서는 플러그인 폴더 안에 있어서 플러그인과 함께 설치된다. 설치된 플러그인에서는 `${CLAUDE_PLUGIN_ROOT}/docs/`로 읽는다.

## 구성

| 위치(플러그인 저장소 기준) | 내용 |
|---|---|
| `.claude-plugin/marketplace.json` | 마켓플레이스 `he-perpowers`. 이 저장소의 플러그인 목록 |
| `plugins/screen-spec/` | 플러그인 `screen-spec`. 설치하면 이 폴더만 플러그인 캐시로 복사된다 |
| `plugins/screen-spec/skills/` | 스킬. `/screen-spec:<스킬>`로 부른다 |
| `plugins/screen-spec/bin/screen-spec` | 명령. 플러그인이 켜져 있으면 Bash 도구의 PATH에 들어간다 |
| `plugins/screen-spec/scripts/screen_spec/` | Python 3 공용 코드 |
| `plugins/screen-spec/scripts/_vendor/` | 동봉한 PyYAML(`VENDOR.md`) |
| `plugins/screen-spec/templates/target/` | init이 대상 저장소에 복사하는 골격 |
| `plugins/screen-spec/docs/` | 규칙, 설치 문서, 예시 |
| `tests/screen-spec/` | 테스트. 플러그인 폴더 밖이라 설치되지 않는다 |

### 무엇을 어디에 두나

- **플러그인에 둔다:** 스킬, 스크립트, 스키마, 렌더러, 범용 규칙. 스킬과 스크립트가 `${CLAUDE_PLUGIN_ROOT}`에서 읽는다. 플러그인을 업데이트하면 모든 대상 저장소에 같이 반영된다.
- **대상 저장소에 둔다:** 설정, 화면 ID 등록부, 기획 데이터(`raw/`, `wiki/`), 그리고 그 저장소가 직접 고쳐 쓰는 파일.
- **`templates/target/`에는 대상 저장소가 소유하는 파일만 둔다.** init은 없는 파일만 복사하므로, 여기 둔 파일은 첫 init 뒤에는 플러그인 업데이트가 반영되지 않는다. 범용 규칙을 여기 두면 저장소마다 규칙이 따로 논다(#3에서 파일 복사 배포를 기각한 이유). 위키 골격 중 무엇을 플러그인에, 무엇을 템플릿에 둘지는 #6이 정한다.
- **초기화 명령은 하나다.** 위키 골격 생성도 이 init이 맡는다. #6은 별도 init을 만들지 않고 `templates/target/`에 파일을 더하거나 `init_cmd`에 단계를 더한다.

### 확장

다른 이슈가 코드를 더할 때 따르는 방식이다. 명령과 파일의 이름은 각 이슈가 정한다.

- 새 명령은 `scripts/screen_spec/cli.py`에 하위 명령으로 더하고, 구현은 `scripts/screen_spec/<모듈>.py`에 둔다. 출력은 한 줄에 하나, 칸은 탭으로 나눈다.
- YAML 입출력은 `screen_spec.yamlio`를 거친다. 쓰기(dump)가 필요한 이슈가 이 모듈에 함수를 더한다.
- 플러그인 안 데이터 파일(스키마 등)은 `screen_spec.compat.PLUGIN_ROOT` 기준 경로로 찾는다.
- 화면 모델 `schema_version` 상수의 정본은 #7이 정하는 스키마 모듈이다. `compat`은 그 모듈을 가져다 쓰도록 #7이 옮긴다. 화면 모델은 하나의 로드 함수가 변환기를 적용해 현재 형식으로 돌려준다(이름과 위치는 #7이 정한다).
- schema_version 검사는 `compat.check_schema_value`를 재사용한다(#6 lint 포함).

## 필요한 것

- Claude Code. 2.1.331에서 시험했다.
- Python 3.10 이상(`python3`). 외부 패키지는 필요 없다. PyYAML은 플러그인에 동봉했다.
- git. 루트 찾기, 기준 브랜치 감지, `.gitignore` 판정에 쓴다. 없으면 현재 폴더를 루트로 보고 기본값을 쓴다.

### private 저장소 인증

이 저장소는 private이다. Claude Code는 git을 비대화형으로 실행하므로, 비밀번호 입력 창 없이 클론할 수 있어야 한다.

- HTTPS: `gh auth login` 뒤 `gh auth setup-git`을 실행한다. SSH 키가 없으면 `export CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`도 설정한다.
- SSH: 키가 `ssh-agent`에 로드돼 있고(passphrase 입력 없음), `github.com`이 `known_hosts`에 있어야 한다.

## 검사

```bash
screen-spec lint [--root <경로>] [--base <ref>]
```

저장소가 storage-rules의 규칙을 지키는지 검사한다. 규칙 목록은 [storage-rules.md](storage-rules.md) §9다.

- 출력은 한 줄에 하나이고 칸은 탭이다: `규칙	수준	경로	메시지`. 수준은 `오류` 또는 `경고`다. 경로, 규칙, 메시지 순으로 정렬한다.
- 종료 코드는 `오류`가 하나라도 있을 때만 1이다. `경고`만 있으면 0이다.
- `--base`는 `raw/` 변경 검사(SS-16)의 비교 기준이다. 없으면 설정의 `lint.base_ref`, 그것도 없으면 `origin/HEAD`를 쓴다.
- CI에서는 전체 이력이 필요하다. [CI](#ci)의 `fetch-depth: 0`을 따른다.

## 설치

대상 저장소 루트에서 실행한다.

```bash
claude plugin marketplace add citytexi/he-perpowers --scope project
claude plugin install screen-spec@he-perpowers --scope project
```

- `--scope project`는 대상 저장소의 `.claude/settings.json`에 마켓플레이스(`extraKnownMarketplaces`)와 플러그인(`enabledPlugins`)을 적는다. 이 파일을 커밋하면 팀원도 같은 플러그인을 쓴다.
- 팀원은 저장소를 받은 뒤 한 번 `claude plugin install screen-spec@he-perpowers --scope project`를 실행한다. 설정 파일은 플러그인을 켜기만 하고 내려받지는 않기 때문이다.
- Claude Code 세션 안에서는 `/plugin marketplace add citytexi/he-perpowers`, `/plugin install screen-spec@he-perpowers`로도 된다. `/plugin install`은 상세 패널을 여니 거기서 설치를 누른다. 설치 뒤 `/reload-plugins`를 실행하거나 세션을 다시 연다.
- 플러그인에 최상위 `bin/`이 있어서 claude.ai 조직 동기화와 Cowork로는 배포되지 않는다. Claude Code CLI 설치만 지원한다.

## 초기화

Claude Code에서 `/screen-spec:init`을 부르면 스킬이 앱 이름과 접두사를 묻고, 감지한 기준 브랜치를 확인받은 뒤 초기화한다. 직접 실행하려면:

```bash
screen-spec init --app '<앱>' --prefixes '<접두사,...>' [--commit-build] [--private-pages] [--mask-names] [--impl-path '<폴더>']... [--base-ref '<ref>'] [--dry-run]
```

`screen-spec`이 PATH에 없는 셸(Claude Code 밖)에서는 설치 경로의 `bin/screen-spec`을 `python3`으로 실행한다.

init이 만드는 것(없는 것만 만든다):

| 파일 | 내용 |
|---|---|
| `raw/.gitkeep`, `wiki/.gitkeep` | 폴더 골격 |
| `screen-ids.yaml` | 빈 화면 ID 등록부(storage-rules §2) |
| `.gitignore` | 설정의 `build.commit`이 거짓이고 `build/screens/`가 아직 무시되지 않으면 그 줄을 더한다 |
| `screen-spec.config.yaml` | 설정(아래). 가장 마지막에 쓴다 |

- 이미 있는 파일은 고치지 않는다. `.gitignore`만 빠진 줄을 끝에 더한다(기존 줄 끝 형식을 따른다).
- 설정 파일이 이미 있으면 `.gitignore` 판단도 옵션이 아니라 기존 설정의 `build.commit`을 따른다. `wiki.*` 옵션이 기존 설정과 다르면 `알림` 줄로 알리고 기존 값을 따른다.
- 설정 파일은 마지막에 쓴다. 설정 파일이 있으면 초기화가 끝난 것이다. 중간에 실패하면 원인을 고치고 다시 실행한다. 빠진 것만 만든다.
- 대상 저장소 밖을 가리키는 심볼릭 링크로는 쓰지 않는다.
- 설정을 바꾸려면 파일을 직접 고친다.

### 설정 파일

```yaml
config_version: 1
apps:
  "sample":
    id_prefixes: ["A", "H"]
build:
  commit: false
lint:
  base_ref: "origin/develop"
wiki:
  impl_paths: []
  private_pages: false
  mask_names: false
```

init은 문자열 값을 큰따옴표로 감싸 쓴다. YAML이 `ON`을 참으로, `2024`를 정수로 읽지 않게 하기 위해서다. 손으로 고칠 때도 따옴표를 권한다.

| 키 | 필수 | 기본값 | 뜻 | 정한 곳 |
|---|---|---|---|---|
| `config_version` | 예 | — | 설정 파일 형식 버전. 아래 "버전 호환" | #5 |
| `apps.<앱>.id_prefixes` | 예 | — | 앱과 화면 ID 접두사. `YES`, `NO`, `ON`, `OFF`, `Y`, `N`은 쓰지 않는다 | storage-rules §1 |
| `build.commit` | 아니오 | `false` | `build/screens/`를 커밋하는가 | storage-rules §1 |
| `lint.base_ref` | 아니오 | 원격 기본 브랜치 | `raw/` 변경 검사(SS-16)의 비교 기준. init이 `origin/HEAD`, 없으면 원격 `HEAD`에서 찾고, 둘 다 없으면 `origin/main`을 쓴다 | storage-rules §1 |
| `wiki.impl_paths` | 아니오 | `[]` | 위키 콘텐츠 페이지가 이 경로 아래를 링크하지 않는다(PR 2에서 더하는 위키 lint WK-04가 검사한다). 저장소 루트 기준 경로 접두사 목록. 비면 검사하지 않는다 | #6 |
| `wiki.private_pages` | 아니오 | `false` | 개인정보 페이지는 `wiki/personal-private/`에만 두고, 그 폴더는 git이 무시한다(PR 2에서 더하는 위키 lint WK-10이 검사한다) | #6 |
| `wiki.mask_names` | 아니오 | `false` | ingest가 원문의 실명을 역할 코드(예: `PM-A`)로 바꿔 적는다. 코드와 실명 매핑은 `wiki/personal-private/`에 두므로 이 폴더도 git이 무시해야 한다(PR 2에서 더하는 위키 lint WK-10이 검사한다) | #6 |

- 위 `wiki.impl_paths`, `wiki.private_pages`, `wiki.mask_names` 세 키에는 규칙을 더하지 않는다. 새 규칙은 새 키로 더한다. 키 하나의 뜻이 바뀌면 기존 저장소의 lint 결과가 달라지기 때문이다.
- `impl_paths`는 NFC로 맞추고, 앞의 `./`·`/`를 지우고, 끝에 `/` 하나를 두고, 중복을 없애 정렬해 쓴다. init이 이렇게 써 준다.

### 없앤 키

- `wiki.privacy_policy`는 없어졌다. 0.1.0으로 만든 설정에 남아 있을 수 있다. 조용히 무시하지 않는다. `screen-spec check`가 `경고`로 알리고(PR 2에서 더하는 위키 lint WK-12도 같게 알린다. 지금 `lint`는 이 경고를 내지 않는다) 새 키로 옮기라고 안내한다. 옛 값이 `true`였으면 `wiki.private_pages`와 `wiki.mask_names`를 확인한다. `config_version`은 올리지 않는다.

### 설정 키를 더하는 규칙

- 새 키는 선택 키로 더하고, 없을 때의 기본값을 위 표에 적는다. 이때는 `config_version`을 올리지 않는다.
- 필수 키를 더하거나, 키의 뜻이나 형식을 바꾸면 `config_version`을 올린다.
- 옛 플러그인은 모르는 키를 무시한다.
- 키를 없애거나 다른 키로 바꾸면 `compat.LEGACY_KEYS`에 넣는다. `screen-spec check`와 PR 2에서 더하는 위키 lint WK-12가 그 키를 `경고`로 알린다. 필수 키의 뜻이 바뀌는 경우가 아니면 `config_version`은 올리지 않는다. 첫 사례가 위 `wiki.privacy_policy`다.

## 업데이트

```bash
claude plugin marketplace update he-perpowers
claude plugin update screen-spec@he-perpowers
```

- 이 마켓플레이스는 자동 업데이트가 기본으로 꺼져 있다. 위 명령으로 직접 업데이트하거나, `/plugin` → Marketplaces에서 자동 업데이트를 켠다. 적용하려면 `/reload-plugins`를 실행하거나 세션을 다시 연다.
- 업데이트는 플러그인 캐시(`~/.claude/plugins/cache/`)만 바꾼다. 대상 저장소의 설정, 등록부, `raw/`, `wiki/`는 바꾸지 않는다.
- 새 버전이 골격 파일을 더했으면 `screen-spec init`을 다시 실행한다. 없는 파일만 더하고 기존 파일은 그대로 둔다.
- 플러그인 버전은 `plugins/screen-spec/.claude-plugin/plugin.json`의 `version` 한 곳에만 둔다(마켓플레이스 항목에는 두지 않는다). 이 값이 바뀌어야 설치된 사람에게 업데이트가 간다. 플러그인을 바꾼 릴리스에서는 반드시 올린다.
- 설정 키를 바꾸는 릴리스는 플러그인 마이너 버전(`plugin.json`의 `version`)을 올린다. `claude plugin update`는 같은 버전 문자열이면 캐시를 새로 받지 않기 때문이다.

## 버전 호환

플러그인과 대상 저장소 데이터는 따로 버전을 갖는다. `screen-spec version`이 플러그인 쪽 값을 보여 준다.

| 버전 | 어디에 | 언제 올리나 |
|---|---|---|
| 플러그인 `version` | `plugin.json` | 플러그인을 릴리스할 때 |
| `config_version` | 대상 저장소 설정 파일 | 위 "설정 키를 더하는 규칙" |
| `schema_version` | 화면 모델마다 | 화면 모델 형식(#7)이 바뀔 때 |

`screen-spec check`가 맞지 않는 곳을 알린다. 오류가 있으면 종료 코드 1이다. 화면 모델은 설정의 `apps`에 있는 `raw/<앱>/`만 본다.

| 상황 | 처리 |
|---|---|
| 대상 저장소의 버전이 플러그인이 아는 것보다 새것 | 오류. 플러그인을 업데이트한다 |
| 플러그인이 읽을 수 있는 옛 버전 | 통과. 그대로 읽는다 |
| 플러그인이 더 이상 읽지 않는 옛 `config_version` | 오류. 설정 파일을 직접 옮긴다 |
| 플러그인이 읽지 못하는 옛 `schema_version` | 오류. 화면 모델은 고칠 수 없으므로 플러그인 저장소에 이슈를 연다 |
| 파일을 읽을 수 없음(YAML 오류, UTF-8 아님 등) | 그 파일만 오류로 알리고 나머지를 계속 검사한다 |

- `raw/`는 고칠 수 없다. 그래서 플러그인은 `raw/`에 남은 모든 `schema_version`을 계속 읽어야 한다. 옛 버전 읽기를 빼려면 그 버전을 메모리에서 새 형식으로 바꾸는 변환기를 먼저 플러그인에 둔다.
- 플러그인은 버전을 맞추려고 대상 저장소 파일을 고치지 않는다.
- 새 화면 모델은 플러그인의 현재 `schema_version`으로 저장한다.

## CI

대상 저장소 CI에서 lint의 `raw/` 변경 검사(SS-16)를 돌리려면 전체 이력이 필요하다.

```yaml
- uses: actions/checkout@<커밋 SHA>
  with:
    fetch-depth: 0
```

- `actions/checkout` 기본값(`fetch-depth: 1`)은 얕은 clone이다. 이때 SS-16은 오류를 낸다.
- SS-16의 커밋 범위 검사는 `pull_request` 검사에서 뜻이 있다. 기준 브랜치 자체에 `push`할 때는 HEAD가 기준과 같아 커밋 범위를 생략한다.
- `actions/checkout`은 `origin/HEAD`를 만들지 않는다. 설정에 `lint.base_ref`(예: `origin/develop`)를 꼭 적거나 `--base`를 준다.

## Obsidian

위키를 Obsidian으로 열 때:

- 설정 → 파일 및 링크 → "모든 파일 확장자 감지"를 켠다. 기획 문서의 `screen_model: "[[…screen.yaml]]"` 링크를 열기 위해서다.
- 설정 → 파일 및 링크 → "제외된 파일"에 `drafts/`, `build/`를 넣는다. 초안이 원본과 같은 파일명을 써서 링크가 헷갈리기 때문이다.

## 이 저장소에서 개발할 때

```bash
python3 -m unittest discover -s tests/screen-spec
claude plugin validate .
claude --plugin-dir plugins/screen-spec   # 설치 없이 작업 중인 플러그인을 불러온다
```

`plugins/screen-spec/scripts/_vendor/`의 PyYAML을 바꾸면 `SHA256SUMS`도 고친다(`VENDOR.md`).
