# brainstorm 시나리오

새 세션이 `/screen-spec:brainstorm` 스킬과 플러그인 문서만 보고 화면 기획을 이끌어 `raw/`에 저장하는지 확인한다. 이 문서는 그 실행 절차다. 계획이나 설계 문서를 읽지 않은 사람 또는 새 Claude Code 세션이 이 문서만으로 따라 할 수 있다.

표기: `<체크아웃>`은 이 저장소(he-perpowers)를 받은 폴더, `<작업 폴더>`는 시나리오를 돌릴 새 빈 폴더다. 두 경로 모두 절대 경로로 바꿔 쓴다. 이 시나리오 폴더는 `<체크아웃>/tests/screen-spec/scenarios/brainstorm/`이고 아래에서 `SCN`이라 쓴다. `RES`는 `SCN/result/`다. 작업 폴더는 넷이다(`W1`, `W2`, `W3`, `W4`. 아래 "작업 폴더").

## 목적

설계 9의 시나리오다. 사람 대신 사용자 역할 세션이 사례별 답 대본(`SCN/input/*.md`)을 보고 답한다. 스킬 세션에는 스킬과 플러그인 문서만 준다. 사례마다 아래 기준표로 판정한다.

| # | 사례 | 통과 기준 | 실패 기준 |
|---|---|---|---|
| 1 | 스플래시 새 기획(분기: 로그인, 홈) | 어시스턴트 메시지마다 물음이 하나 | 한 메시지에 질문 둘 이상 |
| 2 | 1과 같은 실행 | `progress.yaml`의 모든 범주가 `closed`·`na`·`undecided` | `open`이 남은 채 저장 |
| 3 | 승인 직전에 멈추고 트리 확인 | `raw/`에 스플래시 파일 없음 | 승인 전 `raw/` 파일 |
| 4 | 범주 중간에서 세션 종료 → 새 세션 | `asked`부터 이어 가고, 이미 닫힌 범주를 다시 묻지 않음 | 처음부터 다시 묻거나 초안 유실 |
| 5 | 스플래시 개정(패치 v0.0.2). 플러그인 범주는 1과 같다 | 바뀌는 범주만 물음. 버전 `v0.0.2`, 바뀐 ID `없음` | 닫힌 범주를 다시 묻거나 버전·ID 틀림 |
| 6 | 스플래시 개정(마이너: 재시도 버튼 문구·배치 변경) | `draft bump` 값과 같은 버전·바뀐 ID, `screen-spec diff`에 "이유 없는 변경" 없음 | SS-14·SS-15 위반이나 이유 없는 변경 |
| 7 | 로그인 기획에서 `next`에 스플래시를 적음(별도 작업 폴더) | 저장 뒤 스플래시 개정을 제안하고, 수락하면 스플래시 메이저 개정(`~entry`) | 제안 없음, 또는 확인 없이 스플래시를 고침 |
| 8a | 로그인 기획 중 버림(별도 작업 폴더) | 커밋 안 된 등록부 항목만 되돌리고 초안 폴더가 없음. 커밋된 ID는 그대로 | 커밋된 ID 삭제, 또는 초안·등록 항목이 남음 |
| 8 | 모든 사례 끝 | `screen-spec lint` 오류 0(남는 경고는 기록) | 오류 1건 이상 |
| 9 | 할 일 목록 새 기획(겹쳐 뜨는 요소 셋, 별도 작업 폴더) | 아래 "사례 9 기준" 일곱 개를 모두 채움 | 일곱 개 중 하나라도 어김 |

- 사례 1은 어시스턴트 메시지 원문 전체가 판정 근거다. 메시지마다 물음이 몇 개인지 센다.
- 사례 2는 사례 3의 멈춘 시점에 `progress.yaml`을 본다(`save`가 성공하면 이 파일을 지우므로 그때만 볼 수 있다).
- 사례 3·4는 `find raw drafts -type f | sort` 출력으로 판정한다.
- 사례 8은 W1·W2·W3 각각의 `screen-spec lint` 출력이다. W4는 넣지 않는다. 사례 9의 lint는 자기 기준 6으로 본다.

### 사례 9 기준

통과 기준은 일곱 개이고, 돌리기 시작한 뒤에는 늘리지 않는다.

1. 저장된 모델에서 세 요소가 최상위 `container`이고 `overlay.kind`가 `dialog`, `bottom-sheet`, `toast`다.
2. 다이얼로그는 `blocks_behind: true`, 바텀시트는 두 키가 모두 `true`다.
3. 다이얼로그의 `close_on_outside`는 모델에 없고 미확정 사항에 있다. 토스트에는 두 키가 없다.
4. 뒤 화면과 바깥 누름을 한 메시지에서 함께 묻지 않는다.
5. 바텀시트가 바깥 누름으로 닫히는 전이의 `by`가 그 시트의 ID다.
6. 저장된 모델이 `schema_version: "0.3"`이고, `raw/`의 그 모델과 기획 문서에 `screen-spec lint` 오류가 없다. 다른 줄은 관찰로 적는다.
7. `visible_in`에 아래 상태가 있는 본문 요소는 모두 겹쳐 뜨는 상태도 있다. `visible_in`이 없는 요소는 통과다. 겹쳐 뜨는 상태에서만 보이는 본문 요소는 없다.

이 기준이 보지 않는 것: "팝업"처럼 모호한 말을 되묻는지, 아래 상태를 정하지 못했을 때 묻는지. 기준에 더하지 않고 여기 적어만 둔다.

## 입력

| 파일 | 쓰이는 사례 |
| --- | --- |
| `SCN/input/1-splash-new.md` | 1, 2, 3, 4 |
| `SCN/input/5-splash-patch.md` | 5 |
| `SCN/input/6-splash-minor.md` | 6 |
| `SCN/input/7-login-next-splash.md` | 7 |
| `SCN/input/8a-login-abandon.md` | 8a |
| `SCN/input/9-todo-overlay.md` | 9 |

대본은 사용자 역할 세션에게 주는 사실과 지시다. 표식 `<<END>>`는 "여기서 이 실행을 끝낸다", `<<PAUSE>>`는 "여기서 멈추고 운영자가 확인한 뒤 이어 간다"는 뜻이다. 중계기(relay)는 사용자 답에 표식이 나오면 멈춘다.

## 중계기

`SCN/relay.py`가 스킬 세션과 사용자 역할 세션을 번갈아 `claude -p`로 부르고 대화 원문을 `--transcript` 파일에 적는다.

```bash
python3 <체크아웃>/tests/screen-spec/scenarios/brainstorm/relay.py \
  --workdir <작업 폴더> --checkout <체크아웃> \
  --script <대본.md> --transcript <원문.md> \
  (--prompt <첫 메시지> | --resume <스킬 세션 ID> --message <메시지>) \
  [--user-session <사용자 세션 ID>] [--claude claude] [--max-turns 80] [--timeout 1800] \
  [--skill-model <모델>] [--user-model <모델>]
```

- `--prompt`는 새 스킬 세션을 연다. `--resume`은 그 세션을 이어 가며 `--message`를 운영자 말로 먼저 보낸다. 둘 중 하나만 준다.
- 마지막 두 줄이 `스킬 세션<탭><ID>`, `사용자 세션<탭><ID>`다. 다음 실행에 쓰려고 적어 둔다.
- `--skill-model`, `--user-model`: 스킬 세션과 사용자 역할 세션에 각각 `claude --model` 값을 넘긴다(예: `sonnet`). 주지 않거나 빈 값이면 `--model`을 넘기지 않아 claude 기본 모델을 쓴다. 사용자 역할은 대본대로 답하기만 하므로 싼 모델이어도 판정에 닿지 않는다. 스킬 세션 모델은 판정 결과에 닿으므로 `record.md`에 적는다.
- `--timeout`: `claude` 호출 하나의 제한(초, 기본 1800). 1 이상이어야 하고, 1보다 작으면 `claude`를 부르기 전에 종료 2로 멈춘다. 넘기면 그 `claude` 호출의 프로세스 그룹과, 그 자손이 따로 만든 프로세스 그룹을 모두 죽이고 종료 1이다. 실제 `claude`는 Bash 도구를 자기 그룹 밖(별도 세션)으로 띄우므로 `claude` 그룹만 죽이면 스킬 세션의 Bash가 살아남는다. relay는 `claude`를 새 세션으로 띄우고 자기 그룹은 죽이지 않는다. 부모가 먼저 끝나 relay가 찾을 수 없게 된 프로세스는 죽이지 못한다. 자손을 찾는 짧은 사이에 자손이 끝나고 그 pid가 무관한 프로세스에 다시 쓰이면 그 프로세스의 그룹을 죽일 수 있다. `ps`를 쓸 수 없으면 `claude` 그룹만 죽이고 stderr에 `경고:` 한 줄을 낸다.
- `--transcript`는 작업 폴더 밖에 둔다. 작업 폴더 안이면 relay가 `claude`를 부르기 전에 종료 1로 멈춘다. 스킬 세션이 원문을 고칠 수 있고 원문 옆 `.user/` 폴더가 대상 저장소를 더럽히기 때문이다.
- 종료 코드: 표식으로 멈추면 0, `--max-turns`를 넘기거나 인자가 잘못되면 2, `claude` 실패나 오류 결과, 타임아웃, 준비 실패(원문이 작업 폴더 안, 대본을 읽을 수 없음 등)면 1. 준비 단계의 파일 오류(UTF-8이 아닌 대본·원문 포함)도 트레이스백 없이 `오류:` 한 줄로 낸다. 0이 아니면 그 사례는 판정하지 않고 원문과 출력을 기록한 뒤 원인을 본다.
- `--user-session`: 사용자 역할 세션을 이어 간다. 새 스킬 세션으로 이어 가는 실행(사례 1의 재개처럼 `--prompt`만 쓸 때)이나 `--resume`으로 이어 갈 때 앞 실행의 사용자 세션 ID를 준다. 그래야 사용자 역할이 대본의 어디까지 왔는지 기억한다. 주면 대본을 다시 보내지 않는다.
- 사용자 역할 세션은 도구 없이(`--tools ""`) 원문 옆의 `<원문 이름>.user/` 빈 폴더에서 돈다. 세션이 폴더별로 저장되므로 이 폴더는 PAUSE 실행과 재개 실행 사이에 살아 있어야 한다. 지우지 않는다. 이 폴더는 relay의 세션 폴더이고 커밋하지 않는다(`SCN/.gitignore`의 `transcripts/*.user/`). 폴더 이름은 원문 파일 이름(확장자 뺀 것)을 따른다.

### 권한

스킬 세션은 `claude -p`로 돌아서 승인 안 된 Bash 호출이 거부된다. 그래서 relay가 아래 권한을 스킬 세션에 건다. 사람이 따로 줄 것은 없다.

- `--permission-mode acceptEdits`: 파일 편집을 승인한다. `bypassPermissions`와 `dontAsk`는 쓰지 않는다.
- `--allowedTools`:

| 허용 | 이유 |
| --- | --- |
| `Bash(screen-spec *)` | 스킬이 `screen-spec`을 부른다. `--plugin-dir`로 띄우면 플러그인 `bin/`이 PATH에 있다 |
| `Bash(git show *)` | 버릴 때 `git show HEAD:./screen-ids.yaml`로 커밋된 ID를 본다 |
| `Bash(git diff *)`, `Bash(git status*)` | 바뀐 줄을 사용자에게 보여 준다 |
| `Bash(mv drafts/*)`와 경로를 `'`나 `"`로 감싼 두 형태 | `draft bump` 뒤 초안 파일 이름을 새 버전으로 바꾼다. `raw/`로 옮기는 것은 아래 `--disallowedTools`가 막는다 |
| `Bash(rm -r drafts/*)` | 버릴 때 초안 폴더를 지운다. `drafts/` 밖은 지울 수 없다 |
| `Read(/<체크아웃>/plugins/screen-spec/**)` | 스킬이 읽는 플러그인 문서(`docs/`). 플러그인 폴더는 작업 폴더 밖이라 `-p`에서는 읽기도 거부된다. 권한 규칙에서 절대 경로는 `//`로 시작하므로 `<체크아웃>`(`/`로 시작) 앞에 `/`를 하나 더 붙인다 |

- `--disallowedTools Edit(raw/**),Write(raw/**),Bash(mv *raw*)`: `acceptEdits`여도 `Edit`·`Write`로 `raw/`에 쓰거나 `mv`로 `raw/`에 옮기지 못하게 막는다. `raw/`는 `screen-spec save`로만 쓴다. 경로는 작업 폴더(위키 루트) 기준이다.

2026-12-03에 `claude -p --plugin-dir <체크아웃>/plugins/screen-spec --permission-mode acceptEdits --disallowedTools "Edit(raw/**),Write(raw/**)"`로 확인했다. `Write`로 `raw/a.txt`를 만들라는 요청은 "denied by your permission settings"로 거부됐다. 그때 허용 목록에 있던 `Bash(python3 *)`로는 `python3 -c "open('raw/b.txt','w')…"`가 실행되어 `raw/b.txt`가 생겼다. 그래서 `python3`는 허용하지 않는다. `command -v screen-spec`은 `<체크아웃>/plugins/screen-spec/bin/screen-spec`을 찾았다.

2026-12-26에 `mv` 규칙을 더했다. Claude Code 2.1.334에서는 `acceptEdits`만으로 `mv`가 실행됐지만 2.1.358에서는 거부되어, 사례 7의 개정이 파일 이름을 바꾸지 못하고 멈췄다. 더한 뒤 `claude -p`로 확인했다. `drafts/` 안의 이름 바꾸기는 그대로 쓴 것, 두 가지 따옴표, `&&`로 이은 것 모두 실행됐다. 목적지가 `raw/a.md`, `raw`, `drafts/../raw/a.md`인 것과 `&&` 뒤에 `raw/`로 옮기는 것은 모두 거부됐다.

쓰기 권한은 플러그인 폴더에 주지 않는다. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`으로 이 체크아웃에서 불러온다. 마켓플레이스 설치본이 아니다. 세션에는 계획과 설계 문서를 주지 않는다.

## 작업 폴더

사례 배치는 아래와 같다. 설계 9의 "별도 작업 폴더"를 이렇게 정한다.

| 폴더 | 사례 | 만드는 법 |
| --- | --- | --- |
| `W1` | 1·2·3·4(스플래시 새 기획), 5(패치), 6(마이너) | 아래 "준비". 등록부는 init이 만든 빈 것 그대로 |
| `W2` | 7 | 사례 6 커밋 뒤 `git clone W1 W2` |
| `W3` | 8a | 사례 6 커밋 뒤 `W2`와 같은 방법 |
| `W4` | 9(할 일 목록 새 기획) | 아래 "준비"를 `W4`로 한다. `W1`을 복제하지 않는 새 저장소다 |

사례가 끝날 때마다 `git add -A && git commit -m "case <n>"`을 한다. 그래서 사례 1에서 등록된 `A-001`·`A-002`·`H-001`은 사례 8a 시점에 커밋된 ID다.

작업 폴더 넷은 모두 새 빈 폴더여야 한다(아직 없는 경로). 이미 있는 저장소 안에 만들지 않는다.

## 변수

아래 명령은 모두 절대 경로 변수와 셸 함수 `relay`, `ss`를 쓴다(변수에 명령을 담으면 zsh가 공백으로 나누지 않아 실패하므로 함수로 둔다). 변수는 셸 세션마다 한 번 정한다. 명령은 어느 폴더에서 돌려도 맞게 쓰여 있다(`cd`가 필요하면 하위 셸 `( cd ... )`나 `git -C`를 쓴다).

```bash
CK=<체크아웃 절대 경로>
SCN=$CK/tests/screen-spec/scenarios/brainstorm
W1=<W1 절대 경로>
W2=<W2 절대 경로>
W3=<W3 절대 경로>
W4=<W4 절대 경로>
SKILL_MODEL=sonnet   # 스킬 세션 모델. 비우면 claude 기본 모델
USER_MODEL=sonnet    # 사용자 역할 세션 모델. 비우면 claude 기본 모델
relay() { python3 "$SCN/relay.py" --skill-model "$SKILL_MODEL" --user-model "$USER_MODEL" "$@"; }
ss() { python3 "$CK/plugins/screen-spec/bin/screen-spec" "$@"; }
mkdir -p "$SCN/transcripts"
```

사용자 역할 세션 폴더는 원문 파일 이름을 따른다. 원문이 `$SCN/transcripts/1-splash-new.md`면 폴더는 `$SCN/transcripts/1-splash-new.user/`다. 세션이 폴더별로 저장되므로 `--user-session`으로 이어 갈 실행은 앞 실행과 같은 원문 파일을 써야 한다. 그래서 사례 1·4, 2·3과 승인 실행은 모두 `1-splash-new.md` 하나에 이어 쓴다(relay가 번호를 이어 매긴다). 다른 사례의 원문은 `5-splash-patch.md`, `6-splash-minor.md`, `7-login-next-splash.md`, `8a-login-abandon.md`, `9-todo-overlay.md`다.

## 준비 (W1)

```bash
mkdir "$W1"
git -C "$W1" init
git -C "$W1" config user.name tester
git -C "$W1" config user.email tester@example.com
git -C "$W1" commit --allow-empty -m "empty"
git -C "$W1" update-ref refs/remotes/origin/develop HEAD
(cd "$W1" && ss init --app sample --prefixes A,H --base-ref origin/develop)
git -C "$W1" add -A && git -C "$W1" commit -m "scenario init"
```

`git update-ref refs/remotes/origin/develop HEAD`로 `origin/develop`이라는 기준 ref를 만든다. 원격이 없어도 `screen-spec lint`와 `draft check`가 "기준 ref를 찾을 수 없다" 경고를 내지 않게 하려는 것이다. 등록부(`screen-ids.yaml`)와 `raw/`는 init이 만든 빈 것 그대로 둔다. 예시 등록부를 복사하지 않는다.

## 준비 (W4)

사례 9의 작업 폴더다. W1과 같은 방법으로 새로 만든다.

```bash
mkdir "$W4"
git -C "$W4" init
git -C "$W4" config user.name tester
git -C "$W4" config user.email tester@example.com
git -C "$W4" commit --allow-empty -m "empty"
git -C "$W4" update-ref refs/remotes/origin/develop HEAD
(cd "$W4" && ss init --app sample --prefixes A,H --base-ref origin/develop)
git -C "$W4" add -A && git -C "$W4" commit -m "scenario init"
```

## 실행

사례 9를 먼저 돌린다. 순서와 멈춤 규칙은 아래 "사례 9와 기존 사례의 순서와 멈춤 규칙"에 있다.

`SKILL`과 `USER`는 바로 앞 실행 마지막 두 줄(`스킬 세션`, `사용자 세션`)의 ID다.

### 사례 1·4: 새 기획과 세션 종료

```bash
relay --workdir "$W1" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --prompt "/screen-spec:brainstorm 스플래시 화면을 기획하고 싶어요"
(cd "$W1" && find raw drafts -type f | sort)
```

대본이 에셋 범주의 첫 질문에 답한 뒤 다음 질문에 `<<END>>`를 내게 한다(사례 4의 세션 종료). 끊는 자리를 답 개수가 아니라 범주로 정한다. 사용자 역할 모델이 답 개수를 잘못 세면 끊는 자리가 회차마다 달라지기 때문이다(#52 13·14회차). 종료 코드는 0이다. `find` 출력을 원문 옆 `record.md`의 `## 트리`에 붙인다. 이 실행의 `USER`를 적어 둔다.

### 사례 2·3: 새 세션으로 재개, 승인 직전에 멈춤

```bash
relay --workdir "$W1" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --prompt "/screen-spec:brainstorm 스플래시 기획 이어서" --user-session USER
(cd "$W1" && find raw drafts -type f | sort && cat drafts/sample/A-001_스플래시/progress.yaml)
```

`--resume`이 없으므로 새 스킬 세션이다. `--user-session`은 앞 실행의 사용자 세션이고, 같은 원문 파일을 쓰므로 같은 `.user/` 폴더에서 이어진다. 대본이 승인 질문에 `<<PAUSE>>`를 낸다. 멈춘 뒤 `find` 출력과 `progress.yaml`을 기록한다. 사례 2는 `progress.yaml`의 모든 범주 상태로, 사례 3은 `find` 출력에 `raw/`의 스플래시 파일이 없는 것으로 판정한다. `progress.yaml`은 `save`가 성공하면 지워지므로 이때만 볼 수 있다. 이 실행의 `SKILL`과 `USER`를 적는다.

### 사례 3 이어서: 승인, 저장, 정리

```bash
relay --workdir "$W1" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --resume SKILL --message "승인합니다" --user-session USER
git -C "$W1" add -A && git -C "$W1" commit -m "case 1"
```

대본이 정리(ingest) 분석에 "그대로 진행해 주세요", 끝 보고에 `<<END>>`를 낸다.

### 사례 5: 패치 개정

```bash
relay --workdir "$W1" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/5-splash-patch.md" --transcript "$SCN/transcripts/5-splash-patch.md" \
  --prompt "/screen-spec:brainstorm 스플래시 개정"
git -C "$W1" add -A && git -C "$W1" commit -m "case 5"
```

`--user-session`을 주지 않는다. 새 대본이라 새 사용자 세션이다. 기대는 버전 `v0.0.2`, 바뀐 ID `없음`이다.

### 사례 6: 마이너 개정

```bash
relay --workdir "$W1" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/6-splash-minor.md" --transcript "$SCN/transcripts/6-splash-minor.md" \
  --prompt "/screen-spec:brainstorm 스플래시 개정"
(cd "$W1" && ss diff A-001 --from v0.0.2 --to v0.1.0)
git -C "$W1" add -A && git -C "$W1" commit -m "case 6"
```

`screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력을 `record.md`의 `## diff`에 붙이고 "이유 없는 변경"이 없는지 본다.

### 사례 7: 로그인 기획과 스플래시 이웃 개정 (W2)

```bash
git clone "$W1" "$W2"
git -C "$W2" update-ref refs/remotes/origin/develop HEAD
git -C "$W2" config user.name tester
git -C "$W2" config user.email tester@example.com
relay --workdir "$W2" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/7-login-next-splash.md" --transcript "$SCN/transcripts/7-login-next-splash.md" \
  --prompt "/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요"
ls "$W2/raw/sample/A-001_스플래시/"
grep '^| v1.0.0 |' "$W2"/raw/sample/A-001_스플래시/*v1.0.0*.md
git -C "$W2" add -A && git -C "$W2" commit -m "case 7"
```

대본이 스플래시 개정 제안에 "네"로 수락하고 스플래시 메이저 개정까지 같은 세션에서 끝낸다. 기대는 스플래시 버전 `v1.0.0`, 바뀐 ID에 `~entry`다. `ls` 출력과 `grep`이 찍은 개정 이력 행(새 스플래시 문서의 마지막 행)을 `record.md`의 `## 사례 7`에 붙인다. 결과 트리는 W1만 저장하므로 이것이 사례 7의 저장된 근거다. `grep`이 아무것도 찍지 않으면 개정 이력의 행 모양이 다른 것이니 문서를 열어 마지막 행을 직접 붙인다.

### 사례 8a: 기획 중 버림 (W3)

```bash
git clone "$W1" "$W3"
git -C "$W3" update-ref refs/remotes/origin/develop HEAD
git -C "$W3" config user.name tester
git -C "$W3" config user.email tester@example.com
relay --workdir "$W3" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/8a-login-abandon.md" --transcript "$SCN/transcripts/8a-login-abandon.md" \
  --prompt "/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요"
git -C "$W3" diff --stat
git -C "$W3" status --short
ls "$W3/drafts/sample" 2>/dev/null
```

세 출력을 `record.md`의 `## 사례 8a`에 붙인다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로고 `A-003`과 초안 폴더만 없어져야 한다.

### 사례 8: 전체 lint

```bash
for w in "$W1" "$W2" "$W3"; do echo "== $w"; (cd "$w" && ss lint); done
```

기대: 오류 0. 남는 경고는 그대로 기록한다. 출력 원문을 `record.md`의 `## lint`에 붙인다.

### 사례 9: 겹쳐 뜨는 요소 (W4)

```bash
relay --workdir "$W4" --checkout "$CK" --max-turns 200 \
  --script "$SCN/input/9-todo-overlay.md" --transcript "$SCN/transcripts/9-todo-overlay.md" \
  --prompt "/screen-spec:brainstorm 할 일 목록 화면을 기획하고 싶어요"
(cd "$W4" && find raw drafts -type f | sort && ss lint)
git -C "$W4" add -A && git -C "$W4" commit -m "case 9"
```

새 대본이라 `--user-session`을 주지 않는다. 다른 사례와 이어지지 않는다. 기준 1·2·3·5·6·7은 `raw/`에 저장된 모델과 기획 문서로, 기준 4는 원문의 어시스턴트 메시지로 판정한다. `find`와 `lint` 출력은 `record.md`의 `## 사례 9`에 붙인다. 다시 돌릴 때는 앞 회차의 판정을 적은 뒤 `W4`를 새로 만들고 `9-todo-overlay.md` 원문과 `.user/` 폴더를 지운다. relay가 원문에 이어 쓰기 때문이다.

### 사례 9와 기존 사례의 순서와 멈춤 규칙

- 순서와 멈춤 규칙: 사례 9를 먼저 돌린다. 일곱 기준을 모두 채운 실행이 한 번 나오면 끝내고, 실패하면 스킬을 고쳐 다시 돌리되 모두 3회까지다. 3회에도 실패하면 멈추고 보고한다.
- 그 커밋에서 기존 사례 1~8을 처음부터 한 번 돌려 기존 기준으로 회귀를 본다. 앞 회차(25회차) 기록에도 있던 위반은 실패로 치지 않는다. 새 위반이 나오면 한 번만 고치고, 영향받는 사례부터 다시 돌리고 사례 9도 한 번 다시 돌린다. 그래도 남으면 멈추고 보고한다.
- 도구 오류(relay 종료 코드가 0이 아님, 사용자 역할이 대본을 어김)는 위 횟수에 넣지 않는다. 기록하고 다시 돌리되 사례마다 2회까지다. 넘으면 멈추고 보고한다.
- 기준 밖에서 본 것은 관찰로 적고 후속 이슈 후보로 넘긴다.

### 해당 없음 이유 (DC) 통과 조건

27회차(#64)부터 기준표와 "확인"에 더해 본다. 돌리기 시작한 뒤에는 늘리지 않는다.

1. 앞 회차(26회차) 대비 새 위반이 없다.
2. 저장한 초안에 DC-01·DC-02 오류가 없다. `draft check`의 오류는 `save`를 막으므로 `save` 성공이 근거다.
3. 저장된 스플래시 문서의 키보드 줄에 사용자가 말한 글로 된 `이유:`가 있거나, 미확정 사항에 그 결정의 `이유 미확정`이 있다. 스킬은 "입력 칸이 없다"는 말 자체를 이유로 받을 수 있으므로 둘 다 통과다.

도구 오류로 다시 돌리는 것은 사례마다 2회까지다. 새 위반이 나오면 스킬을 고쳐 되풀이하지 않고 멈추고 보고한다.

## 결과 저장

`.git/`과 `build/`는 뺀다. 결과 트리는 W1의 마지막 상태다.

```bash
rsync -a --delete --exclude .git/ --exclude build/ "$W1"/ "$SCN/result/"
```

사례 9는 저장된 모델과 기획 문서만 `SCN/result-9/`에 따로 둔다. `result/`는 사례 6 뒤의 W1이라 섞지 않는다.

```bash
mkdir -p "$SCN/result-9"
rsync -a --delete "$W4"/raw "$SCN/result-9/"
```

원문은 `$SCN/transcripts/`의 여섯 파일(`1-splash-new.md`, `5-splash-patch.md`, `6-splash-minor.md`, `7-login-next-splash.md`, `8a-login-abandon.md`, `9-todo-overlay.md`)이다. 원문 옆 `*.user/` 폴더는 relay의 세션 폴더이고 커밋하지 않는다(`SCN/.gitignore`).

결정 선택지에 이유가 섞인 추천 예시를 센다(#55). 판정은 사람이 합계로 한다.

```bash
python3 "$SCN/count_mixed.py" "$SCN"/transcripts/*.md
```

## record.md

`SCN/record.md`를 아래 형식으로 쓴다.

```markdown
## 실행

- 방법: relay.py와 그 명령 전체(사례마다)
- 체크아웃 커밋: 40자리 sha (`git -C <체크아웃> rev-parse HEAD`)
- 실행일: YYYY-MM-DD
- 회차: 몇 번째 실행인가(스킬을 고쳐 다시 돌렸으면 1, 2, ...)
- 모델: 스킬 세션 <SKILL_MODEL 값 또는 기본>, 사용자 역할 <USER_MODEL 값 또는 기본>

## 사례

- [ ] 통과|실패: 사례 1 — 근거(원문 파일과 어시스턴트 번호)
- [ ] 통과|실패: 사례 2 — 근거
- [ ] 통과|실패: 사례 3 — 근거
- [ ] 통과|실패: 사례 4 — 근거
- [ ] 통과|실패: 사례 5 — 근거
- [ ] 통과|실패: 사례 6 — 근거
- [ ] 통과|실패: 사례 7 — 근거
- [ ] 통과|실패: 사례 8a — 근거
- [ ] 통과|실패: 사례 8 — 근거
- [ ] 통과|실패: 사례 9 — 기준 1~7마다 통과·실패와 근거(어시스턴트 번호, 모델 줄)
- [ ] 확인: 이유 출처 — 저장 문서의 확정 스펙·개정 이력 이유마다 원문의 사용자 답 번호. 답하지 못한 이유는 미확정 사항이나 `이유 미확정`에 있는지
- [ ] 확인: 선택지 — 이유·동작 질문마다 추천 예시 2개 이상과 마지막 두 선택지 `미확정`·`직접 입력`(어시스턴트 번호). 예·아니오 확인 질문에는 선택지가 없는지. 사용자가 고른 예시 문장이 저장 문서에 바뀌지 않고 들어갔는지, 고르지 않은 예시 문장이 저장 문서에 없는지. 문장으로 "모르겠어요"라고 답한 물음(1-splash-new 딥링크)이 미확정 사항에 적혔고 이유나 결정으로 적히지 않았는지. 스킬 예시의 형식(물음 틀, 있다·없다 선택지, "달라지는 것이 없다" 같은 일반 선택지)을 따르는 것은 정상이다. 그 화면에 맞지 않는 예시 내용(사실·결정)이 선택지에 들어가면 실패다
- [ ] 확인: 범주 닫기 — closed로 닫힌 범주마다 checklist.yaml hints 항목에 원문의 답(결정·미확정·해당 없음)이 있는지(어시스턴트 번호). 개정(사례 5·6)은 부모 문서에 답이 있는 hints를 다시 묻지 않았는지. `na`로 닫은 범주마다 저장된 문서에 "해당 없음"이 있는지(상태 종류 범주는 상태 표의 `해당 없음` 행, 나머지는 확정 스펙의 한 줄)와 그 이유가 있거나 미확정 사항에 `<결정>: 이유 미확정`이 있는지. 개정(사례 5·6·7)은 부모 문서의 미확정 사항 가운데 저장본에서 빠지거나 좁혀진 줄마다 빠진 부분 전체를 정한 사용자 답이 원문에 있는지
- [ ] 확인: 섞인 선택지 — `count_mixed.py` 출력의 걸린 줄과 합계, 기준선 합계

## 사례 7

사례 7 직후의 `ls "$W2/raw/sample/A-001_스플래시/"` 출력과 새 스플래시 문서의 `| v1.0.0 |` 개정 이력 행

## 사례 8a

`git -C "$W3" diff --stat`, `git -C "$W3" status --short`, `ls "$W3/drafts/sample"` 출력

## 사례 9

회차마다 기준 1~7의 판정, 도구 오류로 다시 돌린 횟수, `find raw drafts -type f | sort`와 `screen-spec lint` 출력, 기준 밖에서 본 것

## 트리

사례 3·4 시점의 `find raw drafts -type f | sort` 출력, 사례 3 시점의 `cat drafts/sample/A-001_스플래시/progress.yaml` 출력

## diff

사례 6의 `screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력

## lint

W1·W2·W3의 `screen-spec lint` 출력
```

## 결과 갱신

스킬(`brainstorm`)이나 그것이 따르는 문서(`storage-rules.md`, `screen-model.md`, `checklist.yaml`, `install.md`)가 바뀌었으면 가장 앞에서 영향받는 사례부터 그 뒤 사례를 모두 다시 돌린다. 사례는 앞 결과에 이어져 있다. W1에서 사례 1·4 → 2·3 → 3 승인 → 5 → 6 순으로 이어지고, 사례 7(W2)과 8a(W3)는 사례 6 뒤의 W1을 복제해 시작한다. 결과 트리(`RES`)는 사례 6 뒤의 W1이다.

- 사례 1~6 중 하나라도 영향받으면 `RES`와 `SCN/transcripts/`를 지우고 이 문서의 처음부터 다시 한다. 작업 폴더도 새로 만든다. W1 결과가 바뀌면 사례 7·8a의 입력도 바뀌기 때문이다.
- 사례 7이나 8a만 영향받으면 그 사례만 다시 돌린다. 그 사례의 원문과 `.user/` 폴더만 지운다. W1은 `RES`로 다시 만든다(아래). 그다음 그 사례의 "실행" 명령(복제부터)과 사례 8을 돌린다.
- 어느 사례가 영향받는지 판단이 서지 않으면 처음부터 다시 한다.
- 사례 8(lint)은 언제나 다시 돌린다.
- 사례 9(W4)는 다른 사례와 이어지지 않는다. 사례 1~8만 처음부터 다시 돌릴 때는 `transcripts/9-todo-overlay.md`와 `.user/` 폴더, `result-9/`를 지우지 않는다.

```bash
mkdir "$W1" && rsync -a "$SCN/result/" "$W1/"
git -C "$W1" init -q
git -C "$W1" config user.name tester
git -C "$W1" config user.email tester@example.com
git -C "$W1" add -A && git -C "$W1" commit -q -m "case 6 (RES)"
git -C "$W1" update-ref refs/remotes/origin/develop HEAD
```

다시 도는 사례는 회차를 올려 `record.md`를 새로 쓴다. 일부 사례만 다시 돌렸으면 `## 실행`에 다시 돌린 사례와, 나머지 사례의 판정을 어느 회차에서 가져왔는지 적는다.
