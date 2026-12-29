# screen-spec 설치와 배포

화면 기획 플러그인 `screen-spec`을 대상 저장소에 설치하고 초기화하는 방법이다.
저장 규칙은 [storage-rules.md](storage-rules.md)에 있다. 위키 운영 규칙은 [wiki-rules.md](wiki-rules.md), 위키 데이터 계약은 [wiki-conventions.md](wiki-conventions.md)에 있다.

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
| `plugins/screen-spec/templates/target/` | init이 대상 저장소에 없을 때만 복사하는 소유 파일(골격) |
| `plugins/screen-spec/templates/wiki/` | 위키 페이지 템플릿. 대상 저장소 `wiki/templates/*.md`의 생성 원본 |
| `plugins/screen-spec/templates/wiki-claude.md` | 대상 저장소 `wiki/CLAUDE.md`의 생성 원본 |
| `plugins/screen-spec/templates/retired.yaml` | 은퇴한 생성 파일 목록 |
| `plugins/screen-spec/docs/wiki-rules.md` | 위키 운영 규칙(에이전트 지시). 스킬이 `${CLAUDE_PLUGIN_ROOT}/docs/wiki-rules.md`로 읽는다 |
| `plugins/screen-spec/docs/wiki-conventions.md` | 위키 데이터 계약 정본. 대상 저장소 `wiki/conventions.md`의 생성 원본 |
| `plugins/screen-spec/docs/` | 그 밖의 규칙, 설치 문서, 예시(`examples/`) |
| `tests/screen-spec/` | 테스트. 플러그인 폴더 밖이라 설치되지 않는다 |

### 무엇을 어디에 두나

- **플러그인에 둔다:** 스킬, 스크립트, 스키마, 렌더러, 범용 규칙. 스킬과 스크립트가 `${CLAUDE_PLUGIN_ROOT}`에서 읽는다. 플러그인을 업데이트하면 모든 대상 저장소에 같이 반영된다.
- **대상 저장소에 둔다:** 설정, 화면 ID 등록부, 기획 데이터(`raw/`, `wiki/`), 그리고 그 저장소가 직접 고쳐 쓰는 파일.
- **`templates/target/`에는 대상 저장소가 소유하는 파일만 둔다.** init은 없는 파일만 복사하므로, 여기 둔 파일은 첫 init 뒤에는 플러그인 업데이트가 반영되지 않는다. 범용 규칙을 여기 두면 저장소마다 규칙이 따로 논다(#3에서 파일 복사 배포를 기각한 이유).
- **위키의 범용 규칙은 생성 파일로 배포한다.** `wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md`는 플러그인 원본과 설정 `wiki.*`로 만들고 `screen-spec sync`가 갱신한다. 프로젝트 전용 내용은 소유 파일 `wiki/conventions.local.md`와 소유 폴더 `wiki/templates.local/`에 둔다. 아래 [위키 생성 파일과 sync](#위키-생성-파일과-sync).
- **초기화 명령은 하나다.** 위키 골격 생성도 이 init이 맡는다. 새 골격은 별도 init을 만들지 않고 `templates/target/`에 파일을 더하거나 `init_cmd`에 단계를 더한다.

### 확장

다른 이슈가 코드를 더할 때 따르는 방식이다. 명령과 파일의 이름은 각 이슈가 정한다.

- 새 명령은 `scripts/screen_spec/cli.py`에 하위 명령으로 더하고, 구현은 `scripts/screen_spec/<모듈>.py`에 둔다. 출력은 한 줄에 하나, 칸은 탭으로 나눈다.
- YAML 입출력은 `screen_spec.yamlio`를 거친다. 쓰기(dump)가 필요한 이슈가 이 모듈에 함수를 더한다.
- 플러그인 안 데이터 파일(스키마 등)은 `screen_spec.compat.PLUGIN_ROOT` 기준 경로로 찾는다.
- 화면 모델 `schema_version` 상수의 정본은 #7이 정하는 스키마 모듈이다. `compat`은 그 모듈을 가져다 쓰도록 #7이 옮긴다. 화면 모델은 하나의 로드 함수가 변환기를 적용해 현재 형식으로 돌려준다(이름과 위치는 #7이 정한다).
- schema_version 검사는 `compat.check_schema_value`를 재사용한다(lint SS-09 포함).
- 화면 기획 체크리스트는 `docs/checklist.yaml`이다. 대상 저장소 루트에 `screen-spec.checklist.local.yaml`(선택)을 두면 범주를 더할 수 있다. 형식은 플러그인 파일과 같고 ID는 `local-`로 시작한다. 플러그인 범주를 지우거나 고치지 않고 더하기만 한다. 파일 형식이 틀리면 스킬은 로컬 범주 없이 진행하고 그 사실을 알린다. 형식은 아래 "로컬 체크리스트"에 있다.

### 로컬 체크리스트

`screen-spec.checklist.local.yaml`의 형식 계약이다. 기획 스킬은 이 파일을 쓰기 전에 아래를 모두 검사한다.

- 최상위는 `checklist_version: 1`과 `categories` 목록이다.
- 범주 키는 `id`, `name`, `hints`, `record`가 필수이고 `retired`만 선택이다. 다른 키는 쓰지 않는다. 플러그인 파일의 `na_states`도 쓰지 않는다. 로컬 범주의 "해당 없음"은 확정 스펙에 적는다.
- `id`는 `^local-[a-z][a-z0-9-]*$`에 맞고, 플러그인 범주와 로컬 범주를 통틀어 겹치지 않는다.
- `hints`와 `record`는 비어 있지 않은 목록이고, 빈 문자열 항목이 없다.
- `retired`는 `true`만 쓴다. `retired: true` 범주는 새로 묻지 않는다.
- 하나라도 틀리면 스킬은 로컬 범주 전체를 빼고, 로컬 범주 없이 진행한다는 것과 틀린 곳을 사용자에게 알린다.
- 범주는 플러그인 `checklist.yaml`의 범주 다음에, 파일에 적힌 순서대로 묻는다.

## 기획 스킬

화면 하나를 기획하는 스킬이 있다. 대상 저장소에서 `/screen-spec:<이름>`으로 부르고, 대화에서 해당하는 요청을 해도 쓰인다.

| 스킬 | 부르는 법 | 하는 일 |
|---|---|---|
| `brainstorm` | `/screen-spec:brainstorm` | 화면 하나를 체크리스트로 묻고 승인되면 `save`로 저장한 뒤 ingest·render·map·lint를 잇는다 |

- 스킬이 부르는 명령은 `draft progress`, `draft bump`, `draft check`, `save`다. 계약은 아래 "초안 검사와 버전 계산 (draft)"와 "저장 (save)"에 있다.
- 진행 기록은 `drafts/<앱>/<화면ID>_<화면이름>/progress.yaml`이다. 형식은 [storage-rules.md](storage-rules.md) §3 "진행 기록"에 있다.

## 위키 스킬

위키를 운영하는 스킬이 셋 있다. 대상 저장소에서 `/screen-spec:<이름>`으로 부르고, 대화에서 해당하는 요청을 해도 쓰인다.

| 스킬 | 부르는 법 | 하는 일 |
|---|---|---|
| `ingest` | `/screen-spec:ingest` | `raw/`의 원본을 위키에 정리한다. 단일과 배치 모드가 있다 |
| `query` | `/screen-spec:query` | 위키를 근거로 질문에 답한다. 다시 쓸 분석은 `wiki/synthesis/`에 저장한다 |
| `lint` | `/screen-spec:lint` | `screen-spec lint --notes`와 사람 판단 항목을 점검하고 보고서를 남긴다 |

- 규칙의 본문은 [wiki-rules.md](wiki-rules.md)에 있다. 스킬은 그 절을 가리키고, 대상 저장소의 `wiki/conventions.md`, `wiki/conventions.local.md`를 함께 읽는다.
- 세 스킬은 파일을 바꿨으면(`wiki/log.md` 포함) 끝에 `screen-spec lint`를 돌려 오류를 0으로 만든다. `query`도 log를 남기므로 매번 돈다.
- WK-01(민감 패턴)은 예외다. 스킬은 고치지 않고 파일과 줄을 보고한 뒤 처리 방법(삭제, 마스킹, `personal-private` 이동)을 확인받는다. 처리 전에는 커밋하지 않는다.
- 두 번째 예외는 이번 ingest 대상이 아닌 원본의 WK-06(sources 페이지 없음)이다. 스킬은 그 페이지를 대신 만들지 않고, ingest할 원본이 남았다고 보고한다.
- 위키가 초기화되지 않았으면(WK-00) 스킬은 `/screen-spec:init`을 안내하고 멈춘다.

## 필요한 것

- Claude Code. 2.1.331에서 시험했다.
- Python 3.10 이상(`python3`). 외부 패키지는 필요 없다. PyYAML은 플러그인에 동봉했다.
- git. 루트 찾기, 기준 브랜치 감지, `.gitignore` 판정에 쓴다. 없으면 현재 폴더를 루트로 보고 기본값을 쓴다.

### private 저장소 인증

이 저장소는 private이다. Claude Code는 git을 비대화형으로 실행하므로, 비밀번호 입력 창 없이 클론할 수 있어야 한다.

- HTTPS: `gh auth login` 뒤 `gh auth setup-git`을 실행한다. SSH 키가 없으면 `export CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`도 설정한다.
- SSH: 키가 `ssh-agent`에 로드돼 있고(passphrase 입력 없음), `github.com`이 `known_hosts`에 있어야 한다.

## 화면 뷰어 (render)

```bash
screen-spec render [--root <경로>] [--screen <화면ID>]... [--check] [--format html-viewer]
```

`raw/`의 화면 모델을 검증하고 읽기 전용 뷰어로 그린다. 모델은 읽기만 하고 고치지 않는다.

- 출력: `build/screens/<앱>/<화면ID>_<화면이름>/<화면 모델 stem>.html`. 화면 모델 버전 하나에 파일 하나이고, 그 버전의 모든 상태가 들어 있다. stem은 모델 파일명에서 `.screen.yaml`을 뗀 것이다. 목록은 `build/screens/index.html`이다.
- 출력 줄은 한 줄에 하나이고 칸은 탭이다: `종류	경로(	메시지)`. 종류는 `생성`, `갱신`, `유지`, `삭제`, `오류`, `경고`, `갱신 필요` 중 하나다. 모델 검증 오류는 lint와 같은 4칸 줄(`규칙	수준	경로	메시지`) 그대로 나온다.
- 내용이 같은 파일은 쓰지 않는다(`유지`). 같은 입력은 같은 바이트를 낸다.
- 삭제: `build/screens/` 아래 `.html` 중 `screen-spec-renderer` meta가 있고 이번 실행이 만들지 않은 파일만 지운다(`삭제`). meta가 없는 파일은 손대지 않는다.
- 오류가 난 모델의 기존 출력은 지우지 않는다. 모델에 오타가 나도 그 버전의 뷰어가 사라지지 않는다. 오류 줄과 종료 코드 1이 갱신되지 않았음을 알린다. 다른 모델은 계속 그린다.
- `--screen <화면ID>`는 그 화면만 그린다. 여러 번 줄 수 있다. `build/screens/index.html`을 쓰지 않고 지우기도 하지 않는다. 걸러낸 목록으로 다시 쓰면 다른 화면이 목록에서 빠지기 때문이다. `raw/`에 없는 ID는 `오류\t--screen\t<ID>는 raw/에 없는 화면 ID다` 줄을 낸다.
- `--check`: 쓰지도 지우지도 않고, 달라질 파일마다 `갱신 필요` 줄을 낸다. `build.commit: true` 저장소의 CI에서 커밋된 `build/screens/`가 최신인지 확인하는 데 쓴다.
- `--format`: 출력 형식. 지금은 `html-viewer`(기본값) 하나다. 형식을 더하는 방법은 [screen-model.md](screen-model.md)의 "출력 형식 더하기"다.
- 설정 파일을 읽을 수 없으면 `오류\tscreen-spec.config.yaml\t<이유>` 한 줄만 내고, 쓰기와 삭제 없이 종료 코드 1이다.
- 심볼릭 링크로는 쓰지 않는다. 출력 파일이나 그 상위 폴더 중 하나라도 심볼릭 링크이면 링크가 어디를 가리키든 그 파일을 쓰지 않고 `오류`를 낸다(init·sync와 같은 경로 검사).
- 두 모델이 같은 출력 경로로 가면(같은 폴더 이름을 NFC·NFD 두 표기로 둔 경우) 둘째 모델은 쓰지 않고 `오류\t<출력 경로>\t<모델 경로>: 같은 출력 경로를 다른 화면 모델이 이미 만들었다. 쓰지 않았다` 줄을 낸다.
- 모델 하나를 그리다 렌더러 내부 오류가 나면 `오류\t<모델 경로>\t렌더링 중 내부 오류: …` 줄을 내고 그 모델의 기존 출력은 남긴다. 다른 모델과 목록은 계속 그린다.
- 종료 코드: `오류` 줄이나 수준이 `오류`인 lint 줄이 있으면 1이다. `--check`에서는 `갱신 필요`가 있어도 1이다. `경고`는 영향이 없다.

### 뷰어 열기

- 출력 HTML 파일을 브라우저로 직접 연다. 서버가 필요 없다.
- 상태는 URL 해시로 바로 연다: `…/A-001-스플래시-기획-v0.1.0.html#check-failed`. 해시가 없거나 모르는 값이면 `kind: default` 상태(패널 데이터 `default_state`)가 열리고, 그런 상태가 없으면 첫 상태가 열린다.
- 외부 리소스(스크립트, 스타일, 폰트, 이미지)를 쓰지 않는다. 파일 하나가 전부라서 아티팩트나 메신저로 그대로 공유할 수 있다.
- 화면 페이지와 목록 페이지 모두 `<head>` 맨 앞(`<meta charset>` 바로 뒤)에 Content-Security-Policy meta(`default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:`)를 둔다. `custom` 요소의 HTML이 바깥 이미지나 스크립트를 가리켜도 브라우저가 불러오지 않는다. `custom` 요소의 `srcdoc` iframe도 이 정책을 물려받는다.
- 이미지 요소는 종류와 에셋 이름을 적은 자리표시 상자로 그린다. 에셋 파일은 넣지 않는다.
- 화면 페이지의 `<head>`에는 meta 세 개가 이 순서로 있다: `screen-spec-renderer`(렌더러 버전), `screen-spec-schema`(원본 화면 모델의 `schema_version`), `screen-spec-source`(모델 경로 `raw/…`, NFC). 목록 페이지에는 `screen-spec-renderer`만 있다([storage-rules.md](storage-rules.md) §5).

## 버전 비교 (diff)

```bash
screen-spec diff <화면ID> --from vX.Y.Z --to vX.Y.Z [--root <경로>] [--check]
```

한 화면의 임의의 두 버전을 비교해 `build/screens/`에 쓴다. `render`는 뷰어의 "비교" 모드에 직전 버전과의 비교를 넣는다. 그 밖의 쌍은 이 명령으로 만든다. 데이터 모양과 판정 규칙은 [screen-model.md](screen-model.md)의 "비교"다.

- 출력(화면 폴더는 `render`와 같다):
  - `build/screens/<앱>/<화면 폴더>/<화면ID>-비교-vA-vB.diff.json`
  - `build/screens/<앱>/<화면 폴더>/<화면ID>-비교-vA-vB.diff.html`: 비교 전용 페이지다. 비교 모드로 열리고 모드 탭이 없다. 뷰어와 같은 자산을 쓰고 외부 리소스가 없다.
- HTML `<head>`의 표식은 `<meta name="screen-spec-diff" content="<렌더러 버전>">`이다. `screen-spec-renderer`가 아니다. JSON의 표식은 `format: "screen-spec-diff"`다.
- 출력 줄은 `render`와 같은 형식이다(한 줄에 하나, 탭 구분, 첫 칸이 종류).
  - 파일마다 `생성`, `갱신`, `유지`, `갱신 필요`, `오류` 한 줄.
  - 이유 없는 변경이 있으면 `참고	<json 경로>	이유 없는 변경 n건`.
  - to 버전 기획 문서의 개정 이력을 읽을 수 없거나, 읽었지만 from 버전 행이 없으면(갈라진 체인 등) `경고	<문서 경로>	<이유>` 한 줄. 두 경우 모두 JSON은 쓰고 `history.available`은 false다. 미확정 사항만 못 읽은 경우는 알리지 않는다.
  - 모델 검증 이슈는 lint와 같은 줄로 나온다. 수준이 `오류`가 아닌 이슈는 줄만 내고 비교는 계속한다.
- 종료 코드: `오류` 줄이 있거나, `--check`에서 `갱신 필요`가 있으면 1이다. `참고`와 `경고`는 영향이 없다. 화면 ID나 버전이 없거나 `--from`이 `--to`보다 작지 않거나 모델에 `오류` 이슈가 있으면 `오류`다. 알 수 없는 `schema_version`이면 `비교할 수 없다: <이유>` 오류다.
- `--check`: 쓰지 않고 달라질 파일마다 `갱신 필요` 줄을 낸다.
- 이 명령은 파일을 지우지 않는다. 비교하던 버전이 사라진 산출물은 사람이 지운다. `render`도 `.diff.html`, `.diff.json`은 지우지 않고, `index.html` 목록에도 넣지 않는다.

## 초안 검사와 버전 계산 (draft)

```bash
screen-spec draft check <초안 폴더> [--root <경로>]
screen-spec draft bump <초안 폴더> [--root <경로>]
screen-spec draft progress <초안 폴더> [--root <경로>]
```

승인 전 초안을 `raw/`에 저장하기 전에 검사하고, 올릴 버전을 계산한다. `raw/`는 저장한 뒤 고칠 수 없으므로 위반은 초안일 때 잡는다.

- 초안 폴더는 `drafts/<앱>/<화면ID>_<화면이름>/`이다. 안에 파일명 버전이 같은 기획 문서(`.md`)와 화면 모델(`.screen.yaml`)이 한 쌍 있다. 파일명은 `raw/`와 같다. `bump`는 다른 파일을 보지 않는다. `check`는 `progress.yaml`이 있으면 `na`로 닫은 범주만 읽는다(아래 DC 검사). `progress.yaml`의 형식은 `draft progress`가 따로 검사한다.
- 폴더 모양이 다르거나, 폴더가 없거나, 버전이 둘 이상이거나, 한 쌍이 아니면 `오류	<초안 폴더>	<메시지>` 한 줄이다. 초안 파일명이 이미 `raw/`에 있어도(이미 저장한 초안) 같은 오류다.
- 초안 모델의 `schema_version`은 문자열 `"0.2"`나 `"0.3"`이어야 한다(새 모델은 0.3). 아니면 `오류	<초안 모델 경로>	<메시지>` 한 줄이다. 이 플러그인이 모르는 더 높은 버전이면 메시지는 lint와 같이 플러그인 업데이트를 안내한다. 부모 모델은 0.1이어도 된다.
- 경로는 루트 기준 상대 경로나 루트 아래 절대 경로다. 끝의 `/`는 있어도 없어도 된다. 이름은 NFC로 비교한다.
- 세 명령 모두 실제 저장소에 파일을 쓰거나 지우지 않는다.

`draft bump`는 부모 판본과 초안 모델을 비교해 두 줄을 낸다.

```
버전	v0.1.0
바뀐 ID	+retry-button, ~offline, ~status-message
```

- 부모는 `raw/`의 같은 화면 폴더에서 가장 큰 버전이다(lint와 같다). 그 버전에 문서만 있고 화면 모델이 없으면 `오류	<그 버전 문서 경로>	<메시지>` 한 줄이다. `raw/`에 화면 파일이 없으면 `버전	v0.0.1`, `바뀐 ID	최초`다. 바뀐 것이 없으면 패치 버전과 `바뀐 ID	없음`이다.
- 초안 모델이나 부모 모델을 읽거나 정규화할 수 없으면 `오류	<모델 경로>	<메시지>` 한 줄이다.

`draft check`는 초안 한 쌍을 `raw/`에 저장하고 정리까지 끝난 상태를 흉내 내 lint를 돌린다.

- 임시 폴더(`screen-spec-draft-` 접두사)에 설정, 등록부, `raw/`, `wiki/`를 복사한다. 심볼릭 링크는 따라가지도 복사하지도 않는다. 초안 한 쌍을 `raw/<앱>/<화면 폴더>/`에 놓는다.
- 이어서 ingest가 만들 `wiki/sources/<초안 stem>.md`를 최소 모양(프론트매터와 `status: current`)으로 쓴다. 개정이면 부모의 sources 페이지를 `status: superseded`로 바꾸고 `superseded_by: [<초안 stem>]`을 적는다. 이때 초안 페이지에도 `supersedes: [<부모 stem>]`을 적어 짝을 맞춘다. 모양은 [wiki-conventions.md](wiki-conventions.md)의 sources 프론트매터와 같다. 부모 sources 페이지가 없으면 바꾸지 않는다.
- 임시 폴더가 다른 git 저장소 안에 있어도 사본이 그 저장소로 보이지 않도록, 검사하는 동안만 `GIT_CEILING_DIRECTORIES`를 임시 폴더의 부모로 둔다(끝나면 원래 값으로 되돌린다). 사본은 git 저장소가 아니다.
- 그 사본에 `screen-spec lint`와 같은 검사를 돌린다. 규칙이 늘면 자동으로 따라간다. 임시 폴더는 끝나면 지운다. 오류가 나도 지운다.
- 내는 줄은 lint 형식 `<규칙 ID>	<수준>	<경로>	<메시지>`이고 경로 순이다.
  - 규칙 `LINT-ERR`(플러그인 내부 오류) 줄은 경로와 상관없이 낸다. 플러그인 버그이므로 막는 편이 안전하다.
  - 경로가 초안 한 쌍이거나 그 상위 폴더(화면 폴더, `raw/<앱>/`, `raw/`)인 줄. 경로는 `raw/` 가정 경로가 아니라 `drafts/` 경로로 바꿔 적는다. 예를 들어 설정 `apps`에 없는 앱의 초안이면 `SS-00	오류	drafts/<앱>/	...`이 나온다.
  - 경로가 등록부 `screen-ids.yaml`인 줄.
  - SM-02 줄 중 초안 화면이 관련된 것. 이웃 화면 모델 경로에 난 줄도 낸다. 초안 화면을 현행으로 보고 판정하므로 이웃과 연결이 어긋나는지 승인 전에 미리 볼 수 있다.
- 다른 파일의 기존 위반은 이 초안 탓이 아니므로 내지 않는다. 가짜 sources 페이지와 위키 페이지의 줄도 내지 않는다.
- SS-16(`raw/` 변경 검사)은 내지 않는다. 격리 사본은 git 저장소가 아니어서 늘 생략 경고가 나기 때문이다. 저장 뒤 실제 `screen-spec lint`가 검사한다.
- `progress.yaml`에서 `na`(해당 없음)로 닫은 범주가 문서에 이유와 함께 적혔는지 본다. lint 규칙이 아니라 `draft check`와 `save`만 내므로 저장된 판본에는 나오지 않는다. `progress.yaml`이 없으면 검사하지 않는다.

  | ID | 수준 | 내용 |
  |---|---|---|
  | DC-00 | 경고 | `progress.yaml`을 읽을 수 없거나, 범주 ID의 이름을 체크리스트에서 찾을 수 없어 검사하지 못했다 |
  | DC-01 | 오류 | 범주의 "해당 없음" 표기가 문서에 없다. `na_states`가 있는 범주는 그 종류의 상태 표 행에서, 나머지와 로컬 범주는 확정 스펙의 목록 항목(`<범주 이름>: …`, `해당 없음(<범주 이름>): …`)에서 찾는다 |
  | DC-02 | 오류·경고 | 그 표기에 `이유:`가 없고 미확정 사항에 `<결정>: 이유 미확정`도 없다. 개정에서 부모 문서의 같은 줄에도 이유가 없었으면 경고다 |

  - 이유가 사용자의 말인지는 보지 않는다. `이유:` 표시와 그 뒤의 글이 있는지만 본다.
  - `<결정>`은 범주 이름이나 상태 표의 행 라벨로 시작하거나, 문서에 적은 결정 문장과 같아야 한다.
  - `retired: true` 범주도 `na`로 기록돼 있으면 같은 규칙으로 본다.
- 종료 코드: `오류` 줄이 있으면 1, 아니면 0이다. `경고`는 영향이 없다.

`draft progress`는 초안 폴더의 진행 기록 `progress.yaml`이 YAML로 읽히고 [storage-rules.md](storage-rules.md) "진행 기록" 형식에 맞는지 검사한다. 이 파일은 세션이 끊겼을 때 답을 잇는 유일한 기록이라, brainstorm 스킬이 고칠 때마다 부른다.

- 폴더 해석은 위와 같다. 초안 한 쌍은 보지 않는다. 새 기획은 한 쌍을 만들기 전에 `progress.yaml`부터 만들기 때문이다.
- 문제가 없으면 `통과` 한 줄, 종료 0이다.
- 문제마다 `<수준>	<progress.yaml 경로>	<키>: <메시지>` 한 줄이다. 키는 `checklist[2].status`처럼 쓰고, 목록 번호는 1부터 센다.
- `오류`:
  - 파일이 없거나 읽지 못함. 심볼릭 링크나 일반 파일이 아닌 것은 읽지 않는다.
  - YAML로 읽지 못함: `YAML로 읽지 못했다(N행): <문제>`. 원인 행과 PyYAML이 알아챈 행이 다르면 `N~M행`이다. 중복 키, 앵커·별칭(`&`, `*`)도 여기에 든다. 이 줄 하나만 낸다.
  - 최상위가 매핑이 아님.
  - `progress_version`이 없거나 정수 1이 아님. 모르는 값이면 다른 키를 판정하지 않고 이 줄 하나만 낸다. 모르는 형식을 이 형식으로 판정해 고치면 그 안의 답을 잃는다.
  - 키가 없음: `mode`, `screen`, `parent`, `input`(`name`, `action`, `entry`, `next`), `checklist` 항목의 `id`·`status`·`note`, `asked`, `registered`.
  - 값이 맞지 않음: `mode`가 `new`·`revise`가 아님, `screen`이 초안 폴더의 화면 ID와 다름, `parent`가 `mode: new`인데 `none`이 아니거나 `mode: revise`인데 `vX.Y.Z`가 아님, `status`가 `open`·`closed`·`na`·`undecided`가 아님, `checklist`의 `id`가 겹침, 그 밖에 문자열·목록·매핑이어야 할 값이 아님. `note`와 `asked`는 비어 있어도 된다.
- `경고`: 형식에 없는 최상위 키. 키는 더하기만 하므로 막지 않고, 오타일 수 있으니 알린다.
- 지금 체크리스트에 없는 범주 ID는 문제로 보지 않는다. 재개할 때 지우지 않고 남기는 항목이다.
- 종료 코드: `오류` 줄이 있으면 1, 아니면 0이다.

## 저장 (save)

```bash
screen-spec save <초안 폴더> [--root <경로>] [--check]
```

승인된 초안 한 쌍을 `raw/<앱>/<화면 폴더>/`에 저장한다. 플러그인이 `raw/<앱>/`에 쓰는 유일한 길이다. `raw/`는 저장한 뒤 고칠 수 없으므로 쓰기 전에 검사를 모두 통과해야 한다. 초안 폴더 경로는 `draft`와 같은 규칙으로 해석한다.

검사는 아래 순서로 하고, 처음 실패한 곳에서 멈춘다. 실패하면 아무것도 쓰거나 지우지 않는다.

1. 초안 폴더를 해석할 수 없으면 `오류	<초안 폴더>	<메시지>` 한 줄이다(`draft`와 같은 메시지).
2. `draft check`와 같은 검사. 그 줄(경고 포함, lint 형식)을 모두 내고, `오류` 줄이 있으면 멈춘다. `오류` 줄을 더 붙이지 않는다.
3. `draft bump`와 맞는지. bump가 실패하면 그 줄을 내고 멈춘다. 초안 버전이 bump의 버전과 다르면 `오류	<초안 폴더>	초안 버전이 draft bump와 다르다(초안 <vA>, draft bump <vB>)`. 초안 문서 개정 이력 마지막 행의 `바뀐 ID`(백틱 안 값을 `, `로 나눈 집합)가 bump의 값과 다르거나 읽을 수 없으면 `오류	<초안 문서 경로>	개정 이력 마지막 행의 바뀐 ID가 draft bump의 값과 다르다(draft bump: <값>)`. 순서는 보지 않는다.
4. 저장할 파일이 이미 있는지. 둘 중 하나라도 있으면(끊어진 심볼릭 링크도 있는 것이다) `오류	<그 raw 경로>	이미 있다. raw/는 덮어쓰지 않는다`. 보통은 2의 검사가 먼저 막는다. 이 검사는 그 사이에 생긴 파일을 위한 것이다. 이미 있는 같은 버전 파일이 5에서 부모로 잡히지 않도록 5보다 먼저 본다.
5. 부모가 정리돼 있는지. 부모(화면 폴더의 가장 큰 버전)가 있으면 같은 stem의 `wiki/sources/<부모 stem>.md`가 있어야 한다. 없으면 `오류	<부모 문서 raw 경로>	부모 <vX>이(가) 정리되지 않았다. ingest로 정리한 뒤 저장한다`.

`--check`는 검사만 한다. 통과하면 검사 줄 뒤에 `생성 예정	<raw 문서 경로>`, `생성 예정	<raw 모델 경로>`를 내고 종료 0이다. 아무것도 쓰거나 지우지 않는다.

검사를 통과하면 이렇게 쓴다.

- 저장 위치의 상위 폴더(`raw/`, `raw/<앱>/`, 화면 폴더) 중 심볼릭 링크이거나 폴더가 아닌 것이 있으면 `오류	<그 경로>/	<이유>` 한 줄이고 아무것도 쓰지 않는다.
- 없는 폴더는 위에서부터 만든다. 이름이 NFC로 같은 기존 폴더가 있으면 그 폴더를 쓰고, 새로 만드는 이름은 NFC다.
- 초안 바이트를 그대로 문서, 모델 순으로 새 파일로 만든다. 같은 이름의 파일이 있으면 덮지 않고 실패한다.
- 쓰다가 실패하면 이번 호출이 만든 파일을 지우고, 이번 호출이 만든 폴더를 깊은 것부터 비어 있을 때만 지운다. 원래 있던 파일과 폴더는 건드리지 않는다. 출력은 `오류	<실패한 raw 경로>	쓰지 못했다: <예외 종류>: <메시지>`이고, 초안은 그대로 남는다. 만든 파일을 지우지 못하면 `오류	<그 raw 경로>	되돌리지 못했다: ...` 줄이 더 나온다.
- 초안 문서나 모델을 읽지 못하면 `오류	<drafts 문서/모델 경로>	읽지 못했다: ...` 한 줄이다. 이때는 raw 폴더를 만들기 전이므로 아무것도 쓰지 않는다.
- 저장에 성공하면 초안 문서, 초안 모델, `progress.yaml`(있으면)을 지운다. 초안 폴더가 비면 폴더도 지운다. 다른 파일이 있으면 그 파일과 폴더는 남긴다. `drafts/<앱>/`는 비어도 지우지 않는다.
- 초안 파일을 지우지 못하면 `오류	<그 drafts 경로>	지우지 못했다: <예외>. raw/에는 저장됐다. 이 파일은 직접 지운다`다. 나머지는 계속 지운다. 이때 `raw/`의 한 쌍은 저장된 상태다. 남은 초안 파일은 사람이 지운다. 다시 `save`해도 이미 저장했거나 한 쌍이 아니어서 거부되므로 `raw/`는 바뀌지 않는다.
- 초안 폴더가 비었는데 폴더를 지우지 못하면 `오류	<초안 폴더>	지우지 못했다: <예외>. raw/에는 저장됐다. 이 폴더는 직접 지운다`다. 초안 폴더 자체가 심볼릭 링크면 지우지 않고 `삭제` 줄도 내지 않는다.

출력 줄은 한 줄에 하나, 탭 구분이다. 앞에 검사 줄(lint 형식)이 오고, 이어서 `생성	<raw 경로>` 두 줄, 지운 것마다 `삭제	<drafts 경로>`(초안 문서, 초안 모델, `progress.yaml`, 마지막으로 빈 초안 폴더 `drafts/<앱>/<폴더>/`)가 온다. 실패하면 `오류` 줄이다.

종료 코드: `오류` 줄이 있으면 1, 아니면 0이다. 검사 줄의 `경고`는 영향이 없다.

`save`는 `raw/`에 쓰고 초안을 지울 뿐이다. ingest, `render`, `map`은 부르지 않는다. 저장 뒤 정리와 산출물 갱신은 스킬이 순서대로 부른다.

### `drafts/` 커밋 여부

플러그인은 `drafts/`를 `.gitignore`에 넣지 않는다(`init`·`sync` 모두). 작업 재개는 같은 작업 폴더의 `drafts/` 기준이다. 대상 저장소가 `drafts/`를 커밋하면 다른 기기에서도 이어 갈 수 있다. 커밋하지 않으려면 대상 저장소가 직접 `.gitignore`에 `drafts/`를 넣는다.

## 화면 지도

```bash
screen-spec map [--root <경로>] [--check]
```

화면 사이의 연결을 한 페이지 `wiki/화면-지도.md`로 만든다. 앱마다 화면 표와 mermaid 흐름도가 있고, 뒤에 알림, 자동 이동 판정 불가, 빠진 화면 섹션이 온다. 연결의 정본은 각 화면 모델의 `entry`·`next`다. 위키 판본 상태가 `current`인 화면만 연결을 그린다.

- 출력은 한 줄이다: `<생성|갱신|유지|갱신 필요|오류>\t<경로>[\t<메시지>]`. 경로는 `wiki/화면-지도.md`다. 오류가 나면 그 줄의 경로와 메시지가 이유다.
- `--check`: 쓰지 않고, 달라질 때 `갱신 필요`를 낸다. 종료 코드는 `갱신 필요`나 `오류` 줄이 있으면 1이다.
- 쓰지 않고 `오류` 한 줄을 내는 경우가 더 있다. `screen-spec.config.yaml`이 없거나 읽을 수 없으면 경로는 그 파일이고 메시지는 설정 오류다. 위키가 초기화되지 않았으면 경로는 `wiki/`이고 `screen-spec init`이나 `sync`를 안내한다. 등록부 `screen-ids.yaml`을 읽을 수 없으면 경로는 그 파일이고 기존 지도를 그대로 둔다.
- 페이지 첫 줄(프론트매터 다음)의 표식 `<!-- screen-spec-map X.Y.Z -->`이 `map`이 만든 페이지라는 뜻이다. 덮어쓰지 않는 경우가 둘이다. 둘 다 `오류` 한 줄을 내고 `--check`에서도 같다.
  - 표식이 없다. 사람이 만든 페이지가 지도 자리에 있다. 그 페이지를 옮기고 다시 실행한다.
  - 표식 버전이 지금 플러그인의 지도 버전보다 높다. 더 새 플러그인이 만든 지도다. 플러그인을 업데이트한다.
- 프론트매터 `updated`는 새로 쓸 때 오늘 날짜다. 기존 지도가 있고 본문이 새로 만든 본문과 같으면 기존 날짜를 그대로 둬 `유지`가 된다. 본문이 다르면 오늘로 바꿔 쓴다.
- 기존 지도는 BOM을 떼고 CRLF를 LF로 바꾼 뒤 비교한다. Windows `core.autocrlf` 체크아웃이나 BOM이 붙은 지도는 고친 것으로 보지 않는다. 내용이 같으면 파일을 그대로 두고 `유지`를 낸다. `--check`와 SM-04도 같은 기준이다. 표식 줄만 다르고 본문이 같은 지도(플러그인 업데이트로 표식 버전만 바뀐 경우)도 파일을 그대로 두고 `유지`를 낸다.
- 같은 입력이면 페이지 바이트가 같다. 화면은 화면 ID 순, 앱은 설정 `apps` 순이다.
- 지도 페이지는 손으로 고치지 않는다. 항상 커밋한다.
- 설정·위키 상태를 읽거나 지도를 계산하다 난 예외는 `오류` 한 줄(경로 `wiki/화면-지도.md`)로 바꾸고 기존 지도를 남긴다. 화면 모델 하나가 깨진 것은 예외가 아니다. 그 화면이 "정리 전"으로 표시될 뿐이다.
- 화면 이름·앱 이름·문서 이름·`when` 라벨에 Markdown이나 mermaid 문법 문자가 있어도 페이지가 깨지지 않게 적는다. 표와 목록에서는 `` \ ` * _ [ ] < > | ~ = # $ % ``를 백슬래시로 막는다. 흐름도 라벨에서는 `#`, `"`, `<`, `>`, 백틱을 mermaid 엔티티(`#35;`, `#quot;`, `#lt;`, `#gt;`, `#96;`)로 쓴다. 문서 이름에 `[`, `]`, `#`, `^`, 줄바꿈이 있으면 위키 링크 대신 글자로 적는다.
- `screen-spec lint`의 SM-01~SM-04가 같은 계산을 쓴다. 규칙 목록은 [storage-rules.md](storage-rules.md) "화면 지도 검사"다. SM-04는 지도가 없거나 원본과 어긋나면 알린다.

CI에서 지도가 최신인지 확인하려면 다음을 돌린다.

```bash
screen-spec map --check
```

지도가 원본과 다르면 `갱신 필요` 줄을 내고 종료 코드 1이다. 로컬에서 `screen-spec map`을 실행하고 지도를 커밋한다.

## 검사

```bash
screen-spec lint [--root <경로>] [--base <ref>] [--notes]
```

저장소가 저장 규칙(SS)과 위키 규칙(WK)을 지키는지 검사한다. SS 규칙 목록은 [storage-rules.md](storage-rules.md) §9, WK 규칙 목록은 아래 [위키 규칙](#위키-규칙)이다.

- 출력은 한 줄에 하나이고 칸은 탭이다: `규칙	수준	경로	메시지`. 경로, 규칙, 메시지 순으로 정렬한다. 한 (규칙, 경로)에 여러 줄이 나올 수 있다. 네 칸이 모두 같은 줄(한 줄에 같은 대상을 두 번 링크한 경우 등)은 한 번만 낸다.
- 수준은 `오류`, `경고`, `참고`다. `참고`는 `--notes`를 줄 때만 출력한다. 고칠 필요는 없지만 검토할 만한 곳이다(약연결 등).
- 종료 코드는 `오류`가 하나라도 있을 때만 1이다. `경고`와 `참고`는 종료 코드에 영향을 주지 않는다.
- `--base`는 `raw/` 변경 검사(SS-16)의 비교 기준이다. 없으면 설정의 `lint.base_ref`, 그것도 없으면 `origin/HEAD`를 쓴다.
- CI에서는 전체 이력이 필요하다. [CI](#ci)의 `fetch-depth: 0`을 따른다.
- 디자인 준비 검사(DS-01~DS-09)는 화면 폴더마다 가장 큰 버전의 화면 모델에만 나온다. DS-08만 `경고`이고 나머지는 `참고`라서 `--notes` 없이는 보이지 않으며, 종료 코드를 바꾸지 않는다. DS-08의 기준은 설정 키 `lint.custom_element_max_percent`다. 규칙 목록은 [storage-rules.md](storage-rules.md) "디자인 준비 검사"다.

### 위키 규칙

검사 대상, 정렬, 종료 코드는 SS 규칙과 같다. 링크 해석 순서는 [wiki-conventions.md](wiki-conventions.md) §6이다. 위키 운영에서 각 지적을 어떻게 처리하는지는 [wiki-rules.md](wiki-rules.md)의 "lint"다.

WK 규칙은 `wiki/` 아래 검사 대상 `.md`(위키 페이지)를 다섯 가지로 나눠 본다. 경로는 NFC로 비교한다. git이 무시하는 `wiki/personal-private/` 페이지는 검사 대상이 아니다. 추적되거나 무시되지 않으면 그 밖의 페이지와 같이 검사한다.

| 분류 | 페이지 | 받는 검사 |
|---|---|---|
| 생성 페이지 | `wiki/CLAUDE.md`, `wiki/conventions.md`, 그리고 더 새 플러그인이 목록 파일에 적은 `wiki/templates/` 밖 경로(목록의 `manifest_version`이 더 새것이거나, 항목의 `plugin_version`이 더 새것이거나 읽을 수 없음. 묘비 항목은 빼고 일반 페이지로 검사한다) | WK-01, WK-09 |
| 템플릿 | `wiki/templates/`, `wiki/templates.local/` 아래 | WK-01 |
| 콘텐츠 페이지 | `wiki/sources/`, `wiki/concepts/`, `wiki/entities/` 아래, `wiki/overview.md`, `wiki/synthesis/open-questions.md` | WK-03·WK-04가 오류다 |
| 보고서 | `wiki/synthesis/lint-*.md` | WK-01, WK-02, WK-11, WK-04 `참고`. 링크(WK-03)와 고아(WK-05)는 보지 않고, 인바운드로 세지 않는다 |
| 그 밖 | 위에 없는 위키 페이지(`wiki/index.md`, `wiki/log.md`, `wiki/conventions.local.md`, `wiki/synthesis/`의 분석 등) | WK-03은 경고(`wiki/index.md`는 오류, `wiki/log.md`는 보지 않음), WK-04는 `참고`(`wiki/index.md`는 허용). `wiki/synthesis/`의 분석 페이지는 고아(WK-05) 대상이다 |

| ID | 검사 | 수준 |
|---|---|---|
| WK-00 | 목록 파일 `wiki/.screen-spec-generated.yaml`이 없는데 `wiki/` 아래에 `.md`가 있다. 이때는 WK-01만 돈다. 목록 파일도 `.md`도 없으면 WK 규칙을 하나도 돌리지 않는다. 목록 파일이 생기면(init이나 sync) 모든 WK 규칙이 돈다 | 경고 |
| WK-01 | 민감 패턴(이메일, 휴대전화 번호, 키·비밀번호·토큰 대입, JWT, 주민등록번호, 홈 디렉터리 절대 경로). 생성 페이지·템플릿·보고서를 포함한 모든 위키 페이지. 메시지에는 종류와 줄 번호만 적는다. 패턴은 아래 [WK-01](#wk-01) | 오류 |
| WK-02 | 프론트매터: YAML 매핑, `tags`(비지 않은 목록), `updated`(`YYYY-MM-DD`). `sources/`·`concepts/`·`entities/`는 `sources`(목록)도 있다. 키나 값에 NFC가 아닌 문자열이 있으면 오류다(stem·파일명 비교가 NFC라 NFD 값은 다른 값으로 남는다) | 오류 |
| WK-03 | 깨진 위키 링크. 콘텐츠 페이지와 `wiki/index.md`는 오류, 그 밖의 위키 페이지는 경고. `log.md`와 lint 보고서는 보지 않는다 | 오류/경고 |
| WK-04 | 의존 방향: 콘텐츠 페이지가 `wiki.impl_paths` 아래를 링크한다. `wiki/index.md`는 허용한다. 그 밖의 위키 페이지는 `참고` | 오류/참고 |
| WK-05 | 고아: 인바운드 링크가 없는 `sources/`·`concepts/`·`entities/`·`synthesis/` 페이지(open-questions, 보고서 제외). 인바운드가 하나면 `참고`(약연결) | 오류/참고 |
| WK-06 | raw↔sources: `raw/`(하위 폴더 포함, `raw/assets/` 제외)의 `.md`마다 같은 stem의 `wiki/sources/` 페이지가 있고, 그 반대도 있다. sources 페이지는 `wiki/sources/` 바로 아래에 둔다. 하위 폴더 안 페이지는 짝짓지 않고 오류로 알린다. sources 페이지의 `sources:`는 `raw/` 안 파일명(경로 없이, `.md`나 `.screen.yaml`) 목록이고 자기 원본 파일명을 포함한다 | 오류 |
| WK-07 | 출처 추적: `concepts/`·`entities/` 본문이 링크한 sources 페이지가 프론트매터 `sources:`에 있다 | 오류 |
| WK-08 | 판본 상태: `status`·`superseded_by`·`supersedes`·`scope`, 체인이 `current`에서 끝남, 짝 맞춤, `wiki/index.md` 표기. 화면 기획 판본은 `current`·`superseded`만, `current`가 가장 큰 버전. index 줄은 코드 펜스(인용 안 펜스 포함)·들여쓴 코드 블록·HTML 주석·인라인 코드 밖의 줄만 센다. sources 페이지가 있는데 `wiki/index.md`를 읽지 못하면 오류 한 줄 | 오류/경고 |
| WK-09 | 생성 파일 상태. 아래 [WK-09](#wk-09) | 경고/오류 |
| WK-10 | `wiki.private_pages`나 `wiki.mask_names`가 켜져 있는데 `wiki/personal-private/`가 저장소 `.gitignore`(하위 폴더의 `.gitignore` 포함)로 무시되지 않는다. 사용자 전역 `core.excludesFile`과 `.git/info/exclude`는 사람마다 달라 세지 않는다. 폴더 안 대표 이름(`x`, `x.md`, `x.yaml`, `d/x.md`)이 모두 무시되어야 무시되는 것으로 보고, 아니면 무시되지 않는 이름을 메시지에 적는다. 그 폴더 안에 추적되는 파일이나 무시되지 않는 추적 전 파일이 있으면 파일마다 오류. git 저장소가 아니면 경고 하나로 생략한다 | 오류 |
| WK-11 | stem 고유성: `raw/` 안 `.md` stem이 겹치거나, 위키 페이지 stem이 겹친다(템플릿 제외) | 오류 |
| WK-12 | 설정에 없앤 키 `wiki.privacy_policy`가 남아 있다 | 경고 |
| WK-14 | 설정 `wiki.*` 값의 형식이 틀렸다(`impl_paths`가 문자열 목록이 아님, `impl_paths` 값이 저장소 안 폴더 경로로 정규화되지 않음(빈 값, 앞뒤 공백, `.`·`..` 조각, 제어 문자·서로게이트·줄 구분 문자(U+2028·U+2029)·U+FFFE·U+FFFF), `private_pages`·`mask_names`가 불리언이 아님) | 오류 |

- 설정 파일을 읽지 못하거나 `config_version`을 이 플러그인이 읽지 못하면(SS-00) 설정이 필요한 WK-04·WK-09·WK-10·WK-12·WK-14는 건너뛴다. WK-14가 있으면 WK-04·WK-09·WK-10을 건너뛴다.
- 위키 페이지가 심볼릭 링크이거나 일반 파일이 아니거나 8 MiB보다 크면 읽지 않는다. 링크 대상의 내용으로 판정하지 않고, 그 페이지에 읽지 못한 이유를 오류로 낸다.
- WK-13(open-questions 형식)은 아직 없다. 번호만 잡아 두었다.

#### WK-01

| 종류 | 잡는 것 | 잡지 않는 것 |
|---|---|---|
| 이메일 | `이름@도메인.최상위` | 도메인 끝이 이미지·문서 확장자(`png`, `jpg`, `jpeg`, `gif`, `svg`, `webp`, `pdf`, `md`, `yaml`, `yml`)인 파일명(`logo@2x.png`) |
| 휴대전화 번호 | `01X` 번호를 `-`·공백·`.`으로 나눈 것, `010` 뒤에 숫자 8개를 붙여 쓴 것, `+82 10 …` | 구분자 없는 다른 숫자열 |
| 키·비밀번호·토큰 | 키 이름(`api_key`, `secret`, `password`, `passwd`, `pw`, `pwd`, `token`, `비밀번호`, `암호`, `토큰`) 뒤 `:`나 `=`와 16자 이상의 값 | 값이 snake·kebab 식별자나 대문자 상수인 것(`token: access_token_value`, `secret = API_SECRET_NAME`). 변수 이름으로 본다 |
| JWT | `eyJ`로 시작하고 `.`으로 나뉜 조각 | |
| 주민등록번호 | `YYMMDD-NNNNNNN`. 월·일이 날짜로 맞고 뒷자리 첫 숫자가 1~8 | 날짜가 아닌 앞자리 |
| 홈 디렉터리 경로 | `/Users/<이름>`, 아래 경로가 더 있는 `/home/<이름>/…`, `file://` 뒤의 같은 경로 | `{`·`:`로 시작하는 조각(`/Users/{id}`, `/home/:id`)과 `/home/feed` 같은 한 조각 라우트 |

- 한 줄에 같은 종류는 한 번만 센다.
- `wiki/personal-private/` 안 페이지에서 걸리면 그 페이지가 git에 올라갈 수 있다는 뜻이다. 메시지가 `git rm --cached`로 추적을 끊고 `.gitignore`를 확인하라고 안내한다.

#### WK-09

목록 파일이 있을 때 현재 플러그인의 생성 파일마다 아래에서 처음 맞는 한 줄만 낸다.

| 순서 | 상황 | 수준 | 할 일 |
|---|---|---|---|
| 1 | 목록 항목의 `plugin_version`이 실행 중인 플러그인보다 새것이거나 읽을 수 없다 | 경고 | 플러그인을 업데이트한다 |
| 2 | 생성 파일이 없거나 목록에 없다 | 경고 | `screen-spec sync`. 손으로 쓴 파일이면 아래 [직접 운영하던 위키에서 옮기기](#직접-운영하던-위키에서-옮기기) |
| 3 | 생성 파일이 심볼릭 링크이거나 일반 파일이 아니거나 읽을 수 없다 | 경고 | 일반 파일로 바꾸거나 치운 뒤 `screen-spec sync` |
| 4 | 해시가 현재 내용과 다르다(사람이 고쳤다) | 경고 | 아래 [사람이 고친 생성 파일](#사람이-고친-생성-파일) |
| 5 | `wiki/conventions.md`의 `config_sha256`이 현재 설정 지문과 다르고, 내용도 현재 설정으로 만든 내용과 다르다 | 오류 | 설정이 바뀌었는데 계약 파일이 옛 설정을 말한다. `screen-spec sync` |
| 6 | `wiki/conventions.md`의 `config_sha256`이 다르거나 없지만, 내용은 현재 설정으로 만든 내용과 같다 | 경고 | 목록만 옛 지문이다. `screen-spec sync`로 목록을 갱신한다 |
| 7 | 내용이 현재 플러그인으로 만든 내용과 다르다(그 밖. `config_sha256`이 없는 옛 항목 포함) | 경고 | `screen-spec sync` |
| 따로 | 목록 항목인데 현재 플러그인의 생성 파일도 은퇴 파일도 아니고, 더 새 플러그인이 쓴 것도 아니다(그 경로에 낸다) | 경고 | 손으로 더한 항목이면 목록 파일을 git에서 되살리거나 지운 뒤 `screen-spec sync`. 그 경로는 일반 페이지로 검사한다 |

목록 파일을 읽을 수 없거나(YAML·형식 오류, 앵커·별칭, 1 MiB 초과) 일반 파일이 아니면(심볼릭 링크 포함) 파일마다 판정하지 않고 목록 파일에 WK-09 오류 한 줄만 낸다. 목록의 `manifest_version`이 실행 중인 플러그인보다 새것이면 형식을 보기 전에 경고 한 줄만 낸다. 더 새 형식은 이 플러그인이 모르기 때문이다. 목록에만 있고 현재 플러그인이 모르는 항목은 더 새 플러그인이 쓴 것(`plugin_version`이 더 새것이거나 읽을 수 없음)이면 판정하지 않고, 아니면 위 "따로" 경고만 낸다. 묘비 항목(`retired: true`)은 은퇴 기록이므로 경고하지 않고, 생성 파일 경로의 묘비는 목록에 없는 것으로 판정한다.

설정 변경은 그 저장소 스스로의 변경이라 오류다. 플러그인 업데이트로 생기는 차이는 경고다. 업데이트만으로 대상 저장소의 lint가 실패하지 않게 하기 위해서다.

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

| 종류 | 파일 | 내용 |
|---|---|---|
| 소유 | `raw/.gitkeep` | 폴더 골격 |
| 소유 | `wiki/index.md`, `wiki/log.md`, `wiki/overview.md` | 카탈로그, 이력, 개요의 빈 골격 |
| 소유 | `wiki/synthesis/open-questions.md` | 미결 목록의 빈 골격 |
| 소유 | `wiki/conventions.local.md` | 프로젝트 전용 계약 자리 |
| 소유 | `wiki/{sources,concepts,entities}/.gitkeep` | 폴더 골격 |
| 소유 | `screen-ids.yaml` | 빈 화면 ID 등록부(storage-rules §2) |
| 생성 | `wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md` | 플러그인 원본과 설정으로 만든다. 이후 `screen-spec sync`가 갱신한다 |
| 목록 | `wiki/.screen-spec-generated.yaml` | 생성 파일 목록. 커밋한다 |
| — | `.gitignore` | 설정의 `build.commit`이 거짓이면 `build/screens/`, `wiki.private_pages`나 `wiki.mask_names`가 참이면 `wiki/personal-private/`. 아직 무시되지 않을 때만 더한다 |
| 소유 | `screen-spec.config.yaml` | 설정(아래). 가장 마지막에 쓴다 |

- 소유 파일은 대상 저장소가 고쳐 쓴다. init은 없을 때만 만들고, 이후 도구는 손대지 않는다. 소유 `.md`의 `updated` 등 날짜는 init 실행일이다.
- 생성 파일은 init이 없는 것만 만든다. 이미 있는 생성 파일은 고치지 않는다. 맞추는 것은 sync다. 목록에 없는 생성 파일이 이미 있으면 `알림` 줄로 sync를 안내한다.
- 쓰는 순서는 소유 파일, 생성 파일, 목록 파일, `.gitignore`, 설정 파일이다.
- 이미 있는 파일은 고치지 않는다. 예외는 둘이다. `.gitignore`는 빠진 줄을 끝에 더한다(기존 줄 끝 형식을 따른다). 목록 파일은 init이 새로 만든 생성 파일의 항목만 더한다. 다른 항목은 그대로 둔다.
- 설정 `wiki.*` 값을 읽을 수 없거나 형식이 틀리면 생성 파일과 목록 파일을 만들지 않고 `알림` 줄을 낸다. 설정을 고친 뒤 `screen-spec sync`를 실행한다.
- 빈 저장소에서 init한 직후 트리는 `screen-spec lint` 오류가 0이다. 이미 `raw/`에 문서가 있으면 WK-06이 sources 페이지마다 오류를 낸다(아래 [업데이트](#업데이트)).
- 설정 파일이 이미 있으면 `.gitignore` 판단도 옵션이 아니라 기존 설정의 `build.commit`을 따른다. `wiki.*` 옵션이 기존 설정과 다르면 `알림` 줄로 알리고 기존 값을 따른다.
- 설정 파일은 마지막에 쓴다. 설정 파일이 있으면 초기화가 끝난 것이다. 중간에 실패하면 원인을 고치고 다시 실행한다. 빠진 것만 만든다.
- 대상 저장소 밖을 가리키는 심볼릭 링크로는 쓰지 않는다. 생성 파일이나 목록 파일의 상위 폴더가 심볼릭 링크이면(저장소 안을 가리켜도) 그 파일을 만들지 않고 `알림`을 낸다.
- 목록 파일의 `manifest_version`이 플러그인보다 새것이면 생성 파일과 목록 파일을 건드리지 않고 `알림`을 낸다.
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
| `lint.custom_element_max_percent` | 아니오 | `20` | 화면 하나에서 예외 요소(custom) 수 / 컨테이너를 뺀 요소 수가 이 비율(%)을 넘으면 DS-08 경고. 정수 1~100. 틀리면 SS-00 | 설계 5.7 |
| `wiki.impl_paths` | 아니오 | `[]` | 위키 콘텐츠 페이지가 이 경로 아래를 링크하지 않는다(lint WK-04가 검사한다). `wiki/conventions.md`의 의존 방향 절이 이 목록을 적는다. 저장소 루트 기준 경로 접두사 목록. 비면 검사하지 않는다 | #6 |
| `wiki.private_pages` | 아니오 | `false` | 개인정보 페이지는 `wiki/personal-private/`에만 두고, 그 폴더는 git이 무시한다(lint WK-10이 검사한다). `wiki/conventions.md`의 개인정보 절이 달라진다 | #6 |
| `wiki.mask_names` | 아니오 | `false` | ingest가 원문의 실명을 역할 코드(예: `PM-A`)로 바꿔 적는다. 코드와 실명 매핑은 `wiki/personal-private/`에 두므로 이 폴더도 git이 무시해야 한다(lint WK-10이 검사한다). `wiki/conventions.md`의 개인정보 절이 달라진다 | #6 |

- 위 `wiki.impl_paths`, `wiki.private_pages`, `wiki.mask_names` 세 키에는 규칙을 더하지 않는다. 새 규칙은 새 키로 더한다. 키 하나의 뜻이 바뀌면 기존 저장소의 lint 결과가 달라지기 때문이다.
- `impl_paths`는 NFC로 맞추고, 앞의 `./`·`/`를 지우고, 끝에 `/` 하나를 두고, 중복을 없애 정렬해 쓴다. init이 이렇게 써 준다.
- 세 키의 값이 틀린 형식이면 lint는 WK-14 오류를 내고, sync는 아무것도 쓰지 않고 `오류`로 끝난다.
- `wiki.*`를 바꾼 뒤에는 `screen-spec sync`를 실행한다. 실행하지 않으면 `wiki/conventions.md`가 옛 설정을 말하므로 lint WK-09가 오류를 낸다.

### 없앤 키

- `wiki.privacy_policy`는 없어졌다. 0.1.0으로 만든 설정에 남아 있을 수 있다. 조용히 무시하지 않는다. `screen-spec check`와 lint WK-12가 `경고`로 알리고 새 키로 옮기라고 안내한다. 옛 값이 `true`였으면 `wiki.private_pages`와 `wiki.mask_names`를 확인한다. `config_version`은 올리지 않는다.

### 설정 키를 더하는 규칙

- 새 키는 선택 키로 더하고, 없을 때의 기본값을 위 표에 적는다. 이때는 `config_version`을 올리지 않는다.
- 필수 키를 더하거나, 키의 뜻이나 형식을 바꾸면 `config_version`을 올린다.
- 옛 플러그인은 모르는 키를 무시한다.
- 키를 없애거나 다른 키로 바꾸면 `compat.LEGACY_KEYS`에 넣는다. `screen-spec check`와 lint WK-12가 그 키를 `경고`로 알린다. 필수 키의 뜻이 바뀌는 경우가 아니면 `config_version`은 올리지 않는다. 첫 사례가 위 `wiki.privacy_policy`다.

## 위키 생성 파일과 sync

```bash
screen-spec sync [--root <경로>] [--dry-run] [--force]
```

위키 생성 파일(`wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md`)을 현재 플러그인과 설정에 맞춘다.

- 다루는 것은 생성 파일, 목록 파일 `wiki/.screen-spec-generated.yaml`, `.gitignore`의 `wiki/personal-private/` 줄뿐이다. 소유 파일, 설정, 등록부는 만들지 않는다.
- 생성 내용은 플러그인 원본과 설정 `wiki.*` 값만으로 정해진다. 같은 입력이면 바이트까지 같다. 줄 끝은 LF다. 설정에 따라 달라지는 파일은 `wiki/conventions.md`뿐이다.
- 설정 파일이 없거나 읽을 수 없으면 아무것도 쓰지 않고 오류로 끝난다. 먼저 `screen-spec init`을 실행한다.
- 출력은 init과 같은 줄 형식이다: `종류	경로	메시지`. 종류는 `생성`, `갱신`, `등록`, `삭제`, `알림`, `오류`, `추가`다.
- 바꿀 것이 없으면 아무 줄도 내지 않는다. 출력이 비고 종료 코드가 0이면 이미 최신이다.
- 거부한 파일은 건너뛰고 나머지를 처리한다. `오류`가 하나라도 있으면 종료 코드 1이다.
- `--dry-run`은 무엇을 할지 같은 줄로 보여 주고 아무것도 쓰지 않는다.
- 쓰는 순서는 생성 파일, 목록 파일, `.gitignore`다. 중간에 실패해도 다시 실행하면 맞춰진다. 두 번 실행해도 결과가 같다.

생성 파일마다 위에서부터 처음 맞는 행을 적용한다.

| 상태 | 동작 |
|---|---|
| 목록 파일의 `manifest_version`이 플러그인보다 새것 | 아무것도 쓰지 않고 `오류`. 플러그인을 업데이트한다. 목록 파일 모양은 보지 않는다 |
| 목록 파일을 읽을 수 없다(YAML·형식 오류, 앵커·별칭, 1 MiB 초과, 심볼릭 링크 등 일반 파일이 아님) | 아무것도 쓰지 않고 `오류`. git에서 되살리거나, 지운 뒤 다시 실행하면 내용이 맞는 생성 파일을 다시 등록한다 |
| 목록 항목의 `plugin_version`이 플러그인보다 새것이거나 읽을 수 없다 | 그 파일은 쓰지 않고 `오류`. 플러그인을 업데이트한다 |
| 파일이 없다 | `생성`. 목록에 등록한다 |
| 현재 내용(LF 기준)이 새로 만들 내용과 같다 | 쓰지 않는다. 목록에 없거나 해시·설정 지문이 다르면 목록만 `등록`한다. 버전만 옛것이면 목록도 바꾸지 않는다 |
| 목록의 해시가 현재 내용과 맞다(사람이 고치지 않았다) | `갱신`. 다시 만들고 목록을 고친다 |
| 목록의 해시가 현재 내용과 다르다(사람이 고쳤다) | 쓰지 않고 `오류`. `--force`면 HEAD에 커밋된 내용과 같을 때만 덮어쓴다(아래) |
| 목록에 없다(사용자 파일) | 쓰지 않고 `오류`. `--force`여도 쓰지 않는다 |

- `--force`는 사람이 고친 생성 파일만 덮어쓴다. 덮어쓰는 것은 git이 추적하는 파일이고 지금 내용(LF 기준)이 HEAD에 커밋된 내용과 같을 때뿐이다. 아니면(커밋하지 않은 변경, 추적하지 않거나 `.gitignore`로 무시되는 파일, 커밋이 아직 없는 저장소, git 저장소가 아님) `--force`여도 거부하고 diff나 이유를 stderr에 쓴다. 고친 내용이 커밋돼 있어야 덮어쓴 뒤에도 git에서 되살릴 수 있기 때문이다.
- 판정은 `git status`가 아니라 HEAD의 내용과 직접 비교한다. `assume-unchanged`·`skip-worktree` 표시나 낡은 fsmonitor 때문에 status에 변경이 보이지 않아도 거부된다.
- 목록 파일의 해시는 CRLF를 LF로 바꾼 뒤 계산한다. Windows `core.autocrlf` 체크아웃은 사람이 고친 것으로 보지 않는다.
- 목록 항목의 `plugin_version`은 그 파일 내용을 실제로 다시 쓰거나 목록에 새로 등록할 때만 바뀐다.
- 은퇴: 플러그인이 생성 파일을 없애거나 이름을 바꾸면 `templates/retired.yaml`에 적는다. sync는 목록에 있고 해시가 맞는 은퇴 파일만 지운다(`삭제`). 목록 항목은 지우지 않고 묘비 항목 `{"plugin_version": …, "retired": true}`로 남긴다. 그래야 그 파일을 아직 만드는 옛 플러그인을 쓰는 팀원의 sync가 파일을 되살리지 않고 "플러그인 업데이트 필요"로 멈춘다. 사람이 고친 은퇴 파일은 남기고 `알림`을 낸다.
- 현재 플러그인이 모르는 목록 항목은 더 새 플러그인이 만든 것으로 보고 그대로 둔다.
- 대상 저장소 밖을 가리키는 심볼릭 링크로는 쓰지 않는다. 생성 파일 경로 자체가 심볼릭 링크이거나 상위 폴더가 심볼릭 링크이면(저장소 안을 가리켜도) 그 파일을 쓰지 않고 `오류`를 낸다. 목록 파일이면 아무것도 쓰지 않는다.
- 생성 파일은 손으로 고치지 않는다. 프로젝트 전용 계약은 `wiki/conventions.local.md`에, 프로젝트 전용 템플릿은 `wiki/templates.local/<같은 이름>`에 둔다. 스킬은 `templates.local/`에 같은 이름이 있으면 그것을 쓴다.

### 사람이 고친 생성 파일

sync는 사람이 고친 생성 파일을 덮어쓰지 않고 `오류`를 낸다. lint는 WK-09 `경고`를 낸다. 다음 순서로 맞춘다.

1. 고친 내용 중 프로젝트에 남길 것을 옮긴다. 계약은 `wiki/conventions.local.md`로, 템플릿은 `wiki/templates.local/<같은 이름>`으로 옮긴다.
2. 생성 파일을 맞춘다. 둘 중 하나다.
   - 고친 것을 커밋하지 않았으면 `git checkout -- <파일>`로 되돌린 뒤 `screen-spec sync`를 실행한다.
   - 고친 것을 커밋했으면 `screen-spec sync --force`를 실행한다. 파일이 HEAD에 커밋된 내용과 같아야 덮어쓴다.
3. `screen-spec lint`로 WK-09가 없어졌는지 본다.

목록에 없는 생성 파일(손으로 만든 파일)은 `--force`여도 쓰지 않는다. 이때는 [직접 운영하던 위키에서 옮기기](#직접-운영하던-위키에서-옮기기)를 따른다.

### 목록 파일

`wiki/.screen-spec-generated.yaml`은 sync가 관리한다. 고치지 않는다. 커밋한다.

```yaml
# screen-spec sync가 관리한다. 고치지 않는다
manifest_version: 1
files:
  wiki/CLAUDE.md: {"plugin_version": "0.2.0", "sha256": "…"}
  wiki/conventions.md: {"config_sha256": "…", "plugin_version": "0.2.0", "sha256": "…"}
```

- `sha256`은 마지막으로 쓰거나 등록한 내용의 해시(LF 기준), `config_sha256`은 `wiki/conventions.md`를 만든 설정 지문이다. 지문은 기본값과 다른 `wiki.*` 값만으로 정하므로, 플러그인이 새 `wiki.*` 키를 기본값으로 더해도 바뀌지 않는다.
- 이 파일이 있으면 위키가 초기화된 것이다(lint WK-00).
- 머지 충돌이 나면 어느 쪽이든 고른 뒤 `screen-spec sync`를 실행한다. 내용이 맞는 파일은 다시 등록된다.
- 고칠 수 있는 예외는 init뿐이다. init은 새로 만든 생성 파일의 항목만 더한다.

## 업데이트

```bash
claude plugin marketplace update he-perpowers
claude plugin update screen-spec@he-perpowers
screen-spec sync
```

- 이 마켓플레이스는 자동 업데이트가 기본으로 꺼져 있다. 위 명령으로 직접 업데이트하거나, `/plugin` → Marketplaces에서 자동 업데이트를 켠다. 적용하려면 `/reload-plugins`를 실행하거나 세션을 다시 연다.
- 업데이트는 플러그인 캐시(`~/.claude/plugins/cache/`)만 바꾼다. 대상 저장소의 설정, 등록부, `raw/`, `wiki/`는 바꾸지 않는다.
- 업데이트한 뒤 대상 저장소에서 `screen-spec sync`를 실행한다. `wiki/`의 생성 파일은 sync를 실행할 때만 바뀐다. 플러그인 업데이트만으로는 바뀌지 않는다.
- 생성 내용이 바뀐 릴리스로 업데이트하면 sync 전까지 lint WK-09가 `경고`를 낸다. 이 차이만으로는 CI가 실패하지 않는다. 새 lint 규칙이나 처음 켜지는 규칙은 오류를 낼 수 있다(아래).
- 위키 목록 파일(`wiki/.screen-spec-generated.yaml`)이 없는 저장소(0.1.0으로 초기화한 저장소 등)에서 처음 init이나 sync를 실행하면 목록 파일이 생기고 모든 WK 규칙이 켜진다. 그러면 WK-06이 `raw/`에 이미 있는 `.md`마다 sources 페이지를 요구하므로 lint가 오류로 끝난다. 그 문서들을 `/screen-spec:ingest`로 위키에 정리하면 오류가 없어진다.
- 이런 저장소는 이 업데이트 뒤 `screen-spec init`을 한 번 실행한다. 기존 설정은 바꾸지 않고(`--app`·`--prefixes`는 기존 설정을 따른다), 없는 소유 파일(`wiki/index.md`, `wiki/overview.md`, `wiki/log.md`, `wiki/synthesis/open-questions.md`, `wiki/conventions.local.md`, 폴더 골격)과 생성 파일, 목록 파일을 만든다. sync는 소유 파일을 만들지 않는다.
- 새 버전이 소유 골격 파일을 더했으면 `screen-spec init`을 다시 실행한다. 없는 파일만 더하고 기존 파일은 그대로 둔다.
- 플러그인 버전은 `plugins/screen-spec/.claude-plugin/plugin.json`의 `version` 한 곳에만 둔다(마켓플레이스 항목에는 두지 않는다). 이 값이 바뀌어야 설치된 사람에게 업데이트가 간다. 플러그인을 바꾼 릴리스에서는 반드시 올린다.
- 마켓플레이스는 `develop`을 배포한다. 그래서 생성 원본(`docs/wiki-conventions.md`, `templates/wiki-claude.md`, `templates/wiki/*.md`, `templates/retired.yaml`, `scripts/screen_spec/wikigen.py`)을 바꾸는 `develop` 머지마다 패치 버전 이상을 올린다. 같은 버전 표기로 다른 내용을 받은 팀원끼리는 sync가 서로의 생성 파일을 되돌리고, 목록 항목의 `plugin_version` 비교(sync 행 1)가 막지 못하기 때문이다. `tests/screen-spec/test_generated_version.py`가 생성 원본 해시를 `tests/screen-spec/generated-versions.txt`의 마지막 줄과 비교해 강제한다.
- 설정 키를 바꾸는 릴리스는 플러그인 마이너 버전(`plugin.json`의 `version`)을 올린다. `claude plugin update`는 같은 버전 문자열이면 캐시를 새로 받지 않기 때문이다.

### 화면 모델 0.3으로 넘어갈 때

새로 저장하는 화면 모델은 `schema_version: "0.3"`이다. 0.3을 모르는 옛 플러그인은 `overlay`를 쓰지 않은 0.3 모델도 읽지 못한다. 첫 0.3 모델을 저장하기 전에 팀원과 CI의 플러그인을 모두 업데이트한다. `raw/`는 저장한 뒤 고칠 수 없어 0.2로 되돌릴 수 없다.

옛 플러그인은 0.3 모델을 만나면 다음을 낸다.

| 명령 | 출력 |
|---|---|
| `check`, `lint`(SS-09), `render` | `schema_version 0.3은 이 플러그인(<버전>)이 모르는 버전이다. 플러그인을 업데이트한다`. 종료 코드 1이다. `render`는 그 모델을 그리지 않고 다음 모델을 계속 그린다 |
| `draft check`, `save` | `schema_version이 "0.2"이 아니다. 초안 모델은 0.2으로 쓴다` |
| `draft bump` | `화면 모델을 정규화할 수 없다: ValueError: 변환할 수 없는 schema_version: '0.3'` |

- `lint`는 버전 오류와 함께 SS-11, SS-14, SS-15, SS-18 오류를 더 낼 수 있다. 옛 플러그인이 0.3 모델을 0.1처럼 읽기 때문이다. 화면 모델이나 문서를 고칠 일이 아니다. 플러그인을 업데이트한다.
- `draft`와 `save`의 메시지는 업데이트를 안내하지 않는다. 초안을 0.2로 낮추지 말고 플러그인을 업데이트한다.
- 0.3 모델이 아직 없어도 새 플러그인으로 `screen-spec map`을 실행하면 지도 표식이 `0.1.3`이 된다. 그 뒤 옛 플러그인의 `map`과 `map --check`는 `더 새 플러그인(0.1.3)이 만든 지도다. 플러그인을 업데이트한다`를 내고 종료 코드 1로 끝난다. 옛 플러그인의 lint는 SM-04 경고를 내고 지도를 비교하지 않는다.

### 릴리스 노트

다음은 대상 저장소의 lint 결과나 위키 파일을 바꾸므로 릴리스 노트에 적는다.

- 새 lint 규칙(ID와 수준).
- 생성 원본의 변경과 추가(`docs/wiki-conventions.md`, `templates/wiki-claude.md`, `templates/wiki/*.md`). 업데이트 뒤 sync 전까지 WK-09 경고가 나온다고 적는다.
- 위키를 처음 켜는 릴리스: 목록 파일이 없는 저장소는 첫 init이나 sync 뒤 모든 WK 규칙이 돈다. `raw/`의 기존 문서마다 WK-06 오류가 나므로 ingest가 필요하다고 적고, `screen-spec init`을 한 번 실행해 소유 파일을 받으라고 적는다.
- 은퇴 파일(`templates/retired.yaml`에 더한 경로).

## 직접 운영하던 위키에서 옮기기

플러그인 없이 위키 규칙 파일과 검사 스크립트를 직접 두고 운영하던 저장소를 screen-spec 위키로 옮기는 절차다.

1. `screen-spec init`을 실행한다. 없는 소유 파일과 생성 파일만 만든다. 손으로 쓴 `wiki/conventions.md`, `wiki/CLAUDE.md`, `wiki/templates/*.md`는 그대로 두고 `알림`을 낸다.
2. `screen-spec sync`를 실행한다. 손으로 쓴 파일은 목록에 없으므로, 내용이 생성 결과와 다르면 `오류`로 거부한다(`--force`여도 쓰지 않는다). 내용이 같으면 등록한다.
3. 거부된 파일에서 프로젝트 전용 부분을 옮긴다. 계약(동음이의 사례, 도메인 태그 표 등)은 `wiki/conventions.local.md`로, 프로젝트 전용 템플릿은 `wiki/templates.local/<같은 이름>`으로 옮긴다. 범용 규칙은 플러그인의 생성 파일이 대신한다.
4. 옮긴 원래 파일을 지우고 `screen-spec sync`를 다시 실행한다. 출력에 `오류`가 없어야 한다.
5. 위키 검사 스크립트를 두던 `wiki/script/`는 더 쓰지 않는다. 지운다. 검사는 `screen-spec lint`가 한다.
6. `screen-spec lint`로 나머지 지적을 고친다.

- 목록 파일이 생기기 전에는 lint가 WK-00 경고를 내고 WK-01만 돌린다.
- 옮기기 전 위키가 미결 항목에 붙여 둔 ID(`- **ID**:` 줄)는 그대로 둔다. 닫거나 지울지는 사람이 정한다.

## 외부 소비자 검증

위키를 읽어 쓰는 다른 도구나 저장소(외부 소비자)는 `wiki/conventions.md`와 `wiki/conventions.local.md`를 함께 계약으로 읽는다. 위키가 계약을 지키는지는 플러그인 저장소를 체크아웃해 검증한다. Claude Code가 없어도 된다(Python 3.10 이상, git).

```bash
git clone https://github.com/citytexi/he-perpowers.git <체크아웃>
python3 <체크아웃>/plugins/screen-spec/bin/screen-spec lint --root <대상 저장소>
```

- 대상 저장소가 쓰는 플러그인 버전과 같은 태그(`vX.Y.Z`)를 체크아웃한다. 버전이 다르면 생성 내용이 달라 WK-09 경고가 나올 수 있다.
- 종료 코드 0이면 오류가 없다.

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
python3 tests/screen-spec/run.py   # 모듈 이름을 주면 그것만 돌린다. 실패한 모듈의 출력만 나온다
claude plugin validate .
claude --plugin-dir plugins/screen-spec   # 설치 없이 작업 중인 플러그인을 불러온다
```

`plugins/screen-spec/scripts/_vendor/`의 PyYAML을 바꾸면 `SHA256SUMS`도 고친다(`VENDOR.md`).

생성 원본(`docs/wiki-conventions.md`, `templates/wiki*.md`, `templates/wiki/`)을 바꾸면 `screen-spec sync --root tests/screen-spec/scenarios/ingest-query/result`를 실행한다. 그리고 `plugin.json`의 `version`을 올리고 `tests/screen-spec/generated-versions.txt` 끝에 `<새 버전> <해시>` 줄을 더한다(해시는 테스트 실패 메시지에 나온다). 스킬이나 운영 규칙(`docs/wiki-rules.md`)을 바꾸면 시나리오를 다시 실행한다(`tests/screen-spec/scenarios/ingest-query/README.md` "결과 갱신").
