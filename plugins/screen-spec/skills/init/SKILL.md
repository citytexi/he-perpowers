---
name: init
description: Use when setting up screen-spec in a project for the first time, or when the user asks to initialize screen planning, create screen-spec.config.yaml, or check that the installed screen-spec plugin can read the project's screen data. Keywords - 화면 기획 초기화, screen-spec 설정, 설정 파일 만들기, 플러그인 버전 확인.
---

# screen-spec 초기화

대상 저장소에 화면 기획용 설정 파일과 폴더를 만든다. 이미 있는 파일은 고치지 않는다.

## 명령

플러그인의 `screen-spec` 명령을 쓴다. 플러그인이 켜져 있으면 PATH에 있다. 없으면 아래 경로로 실행한다.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/bin/screen-spec" <하위 명령>
```

출력은 한 줄에 하나이고 칸은 탭으로 나뉜다. 첫 칸이 종류다(`오류`, `경고`, `생성`, `유지`, `추가`, `감지`, `지정`, `알림`).

## 순서

1. 저장소 루트에서 `screen-spec check`를 실행하고 출력으로 분기한다.
   - `통과`: 이미 초기화된 저장소다. 4번으로 간다.
   - `오류	screen-spec.config.yaml	설정 파일이 없다`로 시작하는 줄: 2번으로 간다.
   - 그 밖의 `오류` 줄: init을 실행하지 않는다. 출력을 그대로 보여 주고 멈춘다. 설정 파일이 깨졌거나 플러그인 버전이 맞지 않는 경우다.
2. 사용자에게 묻는다. 한 번에 하나씩 묻는다.
   - 앱 이름: 소문자 영문으로 시작, 소문자 영문·숫자·하이픈. 예: `sample`
   - 화면 ID 접두사: 대문자 영문 1~3자, 쉼표로 여러 개. 예: `A,H`
   - 와이어프레임 결과(`build/screens/`)를 커밋할지. 기본은 커밋하지 않는다.
   - 개인정보 페이지를 `wiki/personal-private/`에만 둘지(`--private-pages`). 기본은 아니다.
   - 원문의 실명을 역할 코드로 바꿔 적을지(`--mask-names`). 기본은 아니다.
   - 위키가 링크하면 안 되는 구현 문서 경로가 있는지(`--impl-path '<폴더>'`, 여러 개 가능). 기본은 없다.
3. `--dry-run`으로 만들 파일을 보여 준다. 값은 작은따옴표로 감싼다.

   ```bash
   screen-spec init --app '<앱>' --prefixes '<접두사>' [--commit-build] [--private-pages] [--mask-names] [--impl-path '<폴더>']... --dry-run
   ```

   - 출력의 `감지	lint.base_ref	<값>	<출처>` 줄을 보여 주고, 이 값이 저장소의 기준 브랜치(git flow면 보통 `origin/develop`)가 맞는지 사용자에게 확인받는다. 다르면 `--base-ref '<값>'`을 더한다.
   - 사용자가 확인하면 `--dry-run`을 빼고 실행한다.
4. `screen-spec check`로 다시 확인하고, `screen-spec lint`도 실행한다. init 출력의 `생성`, `유지`, `추가`, `알림` 줄과 check 결과를 사용자에게 그대로 알린다.

## 지키는 것

- 설정 파일(`screen-spec.config.yaml`)이나 등록부(`screen-ids.yaml`)가 이미 있으면 init은 건드리지 않는다. 값을 바꾸려면 사용자가 파일을 직접 고치게 안내한다.
- `check`가 "플러그인을 업데이트한다"고 하면 `claude plugin update screen-spec@he-perpowers`를 안내한다. 대상 저장소 파일을 고쳐서 버전을 맞추지 않는다. `raw/`는 고칠 수 없다.
- init이 `오류`로 끝나면 출력을 보여 주고 멈춘다. 설정 파일은 마지막에 쓰므로, 원인을 고친 뒤 다시 실행하면 빠진 것만 만든다.
- 저장 규칙: `${CLAUDE_PLUGIN_ROOT}/docs/storage-rules.md`
- 설치·버전 호환: `${CLAUDE_PLUGIN_ROOT}/docs/install.md`
