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

## 순서

1. 저장소 루트에서 `screen-spec check`를 실행한다.
   - "통과"나 설정 파일 외의 오류만 나오면 이미 초기화된 저장소다. 3번으로 간다.
   - "설정 파일이 없다"가 나오면 2번으로 간다.
2. 사용자에게 묻고 초기화한다. 한 번에 하나씩 묻는다.
   - 앱 이름: 소문자 영문으로 시작, 소문자 영문·숫자·하이픈. 예: `parfait`
   - 화면 ID 접두사: 대문자 영문 1~3자, 쉼표로 여러 개. 예: `A,G,C`
   - 와이어프레임 결과(`build/screens/`)를 커밋할지. 기본은 커밋하지 않는다.
   - 위키 개인정보 정책을 켤지. 기본은 끈다.

   먼저 `--dry-run`으로 만들 파일을 보여 주고, 사용자가 확인하면 실제로 실행한다.

   ```bash
   screen-spec init --app <앱> --prefixes <접두사> [--commit-build] [--privacy-policy] --dry-run
   screen-spec init --app <앱> --prefixes <접두사> [--commit-build] [--privacy-policy]
   ```
3. `screen-spec check`로 다시 확인하고, 출력의 "생성", "유지", "추가" 줄을 사용자에게 그대로 알린다.

## 지키는 것

- 설정 파일(`screen-spec.config.yaml`)이나 등록부(`screen-ids.yaml`)가 이미 있으면 init은 건드리지 않는다. 값을 바꾸려면 사용자가 파일을 직접 고치게 안내한다.
- `check`가 "플러그인을 업데이트한다"고 하면 `claude plugin update screen-spec@he-perpowers`를 안내한다. 대상 저장소 파일을 고쳐서 버전을 맞추지 않는다. `raw/`는 고칠 수 없다.
- 규칙 전체: 플러그인 저장소의 `docs/screen-spec/storage-rules.md`, 설치: `docs/screen-spec/install.md`.
