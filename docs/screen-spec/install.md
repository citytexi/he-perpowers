# screen-spec 설치와 배포

화면 기획 플러그인 `screen-spec`을 대상 저장소에 설치하고 초기화하는 방법이다.
저장 규칙은 [storage-rules.md](storage-rules.md)에 있다.

## 구성

| 위치 | 내용 |
|---|---|
| `.claude-plugin/marketplace.json` | 마켓플레이스 `he-perpowers`. 이 저장소의 플러그인 목록 |
| `plugins/screen-spec/` | 플러그인 `screen-spec` |
| `plugins/screen-spec/skills/` | 스킬. `/screen-spec:<스킬>`로 부른다 |
| `plugins/screen-spec/bin/screen-spec` | 명령. 플러그인이 켜져 있으면 Bash 도구의 PATH에 들어간다 |
| `plugins/screen-spec/scripts/` | Python 3 스크립트. YAML 파서는 `_vendor/`에 동봉했다 |
| `plugins/screen-spec/templates/target/` | init이 대상 저장소에 복사하는 골격 |

스킬, 스크립트, 스키마, 렌더러, 위키 규칙의 범용 부분은 모두 플러그인에 둔다. 대상 저장소에는 설정, 등록부, 기획 데이터만 둔다.

## 필요한 것

- Claude Code 2.1.275 이상
- Python 3.9 이상(`python3`). 외부 패키지는 필요 없다. PyYAML은 플러그인에 동봉했다(`plugins/screen-spec/scripts/_vendor/VENDOR.md`).
- 이 저장소는 private이다. 설치하는 사람의 git이 GitHub에 접근할 수 있어야 한다(`gh auth login` 또는 SSH 키).

## 설치

대상 저장소 루트에서 실행한다.

```bash
claude plugin marketplace add citytexi/he-perpowers --scope project
claude plugin install screen-spec@he-perpowers --scope project
```

- `--scope project`는 대상 저장소의 `.claude/settings.json`에 마켓플레이스(`extraKnownMarketplaces`)와 플러그인(`enabledPlugins`)을 적는다. 이 파일을 커밋하면 팀원도 같은 플러그인을 쓴다.
- 팀원은 저장소를 받은 뒤 한 번 `claude plugin install screen-spec@he-perpowers --scope project`를 실행한다. 설정 파일은 플러그인을 켜기만 하고 내려받지는 않기 때문이다.
- Claude Code 세션 안에서는 `/plugin marketplace add citytexi/he-perpowers`, `/plugin install screen-spec@he-perpowers`로도 된다. 설치 뒤 `/reload-plugins`를 실행하거나 세션을 다시 연다.

## 초기화

Claude Code에서 `/screen-spec:init`을 부르면 스킬이 앱 이름과 접두사를 묻고 초기화한다. 직접 실행하려면:

```bash
screen-spec init --app <앱> --prefixes <접두사,...> [--commit-build] [--privacy-policy] [--base-ref <ref>] [--dry-run]
```

`screen-spec`이 PATH에 없는 셸(Claude Code 밖)에서는 설치 경로의 `bin/screen-spec`을 `python3`으로 실행한다.

init이 만드는 것(없는 것만 만든다):

| 파일 | 내용 |
|---|---|
| `screen-spec.config.yaml` | 설정(아래) |
| `screen-ids.yaml` | 빈 화면 ID 등록부(storage-rules §2) |
| `raw/.gitkeep`, `wiki/.gitkeep` | 폴더 골격. 위키 규칙 파일은 #6이 `templates/target/`에 더한다 |
| `.gitignore` | `--commit-build`가 없으면 `build/screens/` 한 줄을 더한다 |

이미 있는 파일은 읽지도 고치지도 않는다. `.gitignore`만 빠진 줄을 끝에 더한다. 설정을 바꾸려면 파일을 직접 고친다.

### 설정 파일

```yaml
config_version: 1
apps:
  sample:
    id_prefixes: [A, H]
build:
  commit: false
lint:
  base_ref: origin/develop
wiki:
  privacy_policy: false
```

| 키 | 뜻 | 정한 곳 |
|---|---|---|
| `config_version` | 설정 파일 형식 버전. 아래 "버전 호환" 참고 | #5 |
| `apps.<앱>.id_prefixes` | 앱과 화면 ID 접두사 | storage-rules §1 |
| `build.commit` | `build/screens/`를 커밋하는가 | storage-rules §1 |
| `lint.base_ref` | `raw/` 변경 검사(SS-16)의 비교 기준. init이 `origin/HEAD`로 채운다. 없으면 `origin/main` | storage-rules §1 |
| `wiki.privacy_policy` | 위키 개인정보 정책(실명 마스킹 등)을 켜는가. 규칙 내용은 #6이 정한다 | #5 |

## 업데이트

```bash
claude plugin marketplace update he-perpowers
claude plugin update screen-spec@he-perpowers
```

- 업데이트는 플러그인 캐시(`~/.claude/plugins/cache/`)만 바꾼다. 대상 저장소의 설정, 등록부, `raw/`, `wiki/`는 바꾸지 않는다.
- 새 버전이 골격 파일을 더했으면 `screen-spec init`을 다시 실행한다. 없는 파일만 더하고 기존 파일은 그대로 둔다.
- 플러그인 버전은 `plugins/screen-spec/.claude-plugin/plugin.json`의 `version`이다. 이 값이 바뀌어야 설치된 사람에게 업데이트가 간다. 릴리스할 때 올린다.

## 버전 호환

플러그인과 대상 저장소 데이터는 따로 버전을 갖는다. `screen-spec version`이 플러그인 쪽 값을 보여 준다.

| 버전 | 어디에 | 언제 올리나 |
|---|---|---|
| 플러그인 `version` | `plugin.json` | 플러그인을 릴리스할 때 |
| `config_version` | 대상 저장소 설정 파일 | 설정 키의 뜻이 바뀔 때 |
| `schema_version` | 화면 모델마다 | 화면 모델 형식(#7)이 바뀔 때 |

`screen-spec check`가 맞지 않는 곳을 알린다. 오류가 있으면 종료 코드 1이다.

| 상황 | 처리 |
|---|---|
| 대상 저장소의 버전이 플러그인이 아는 것보다 새것 | 오류. 플러그인을 업데이트한다 |
| 플러그인이 읽을 수 있는 옛 버전 | 통과. 그대로 읽는다 |
| 플러그인이 더 이상 읽지 않는 옛 버전 | 오류. 설정 파일은 직접 옮긴다. 화면 모델은 고칠 수 없으므로 플러그인 쪽 문제로 이슈를 연다 |

- `raw/`는 고칠 수 없다. 그래서 플러그인은 `raw/`에 남은 모든 `schema_version`을 계속 읽어야 한다. 옛 버전 읽기를 빼려면 그 버전을 메모리에서 새 형식으로 바꾸는 변환기를 먼저 플러그인에 둔다.
- 플러그인은 버전을 맞추려고 대상 저장소 파일을 고치지 않는다.
- 새 화면 모델은 플러그인의 현재 `schema_version`으로 저장한다.

## CI

대상 저장소 CI에서 lint의 `raw/` 변경 검사(SS-16)를 돌리려면 전체 이력이 필요하다.

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0
```

## Obsidian

위키를 Obsidian으로 열 때:

- 설정 → 파일 및 링크 → "모든 파일 확장자 감지"를 켠다. 기획 문서의 `screen_model: "[[…screen.yaml]]"` 링크를 열기 위해서다.
- 설정 → 파일 및 링크 → "제외된 파일"에 `drafts/`, `build/`를 넣는다. 초안이 원본과 같은 파일명을 써서 링크가 헷갈리기 때문이다.

## 이 저장소에서 개발할 때

```bash
python3 -m unittest discover -s plugins/screen-spec/tests
claude plugin validate .
claude --plugin-dir plugins/screen-spec   # 설치 없이 작업 중인 플러그인을 불러온다
```
