# 화면 기획 스킬 시스템 점검 (#3)

#3 "화면 기획 스킬 시스템"의 완료 조건을 확인하는 절차다. 빈 대상 저장소에 플러그인을 마켓플레이스로 설치하고, 사람이 질문에 직접 답하며 화면 두 개를 기획하고 한 화면을 개정한다. 그 결과로 위키 정리, 와이어프레임, 비교 페이지, 화면 지도가 만들어지고 lint 오류가 0인지 본다.

[brainstorm 시나리오](../brainstorm/README.md)와 다른 점:

| | brainstorm 시나리오 | 이 점검 |
|---|---|---|
| 답하는 쪽 | 답 대본을 읽는 사용자 역할 세션(relay) | 사람 |
| 플러그인 | `--plugin-dir <체크아웃>/plugins/screen-spec` | `claude plugin install`로 설치한 것 |
| 보는 것 | 스킬이 질문 규칙을 지키는가 | 설치부터 지도까지 사용 흐름 전체가 이어지는가 |

표기: `<체크아웃>`은 이 저장소(he-perpowers)를 받은 폴더, `<작업 폴더>`는 점검용 새 빈 폴더다. 둘 다 절대 경로로 바꿔 쓴다. 이 폴더는 `<체크아웃>/tests/screen-spec/scenarios/acceptance/`이고 아래에서 `SCN`이라 쓴다.

## 기준표

| # | 완료 조건 | 통과 기준 |
|---|---|---|
| 1 | 빈 대상 저장소에 플러그인을 설치하고 위키를 초기화한다 | `claude plugin list`에 `screen-spec@he-perpowers`가 enabled. init 뒤 `screen-spec check`가 `통과`, `screen-spec lint`에 `오류` 없음 |
| 2 | 스플래시(분기: 로그인 화면, 홈 화면)와 로그인 두 화면을 기획한다 | `raw/<앱>/`에 두 화면 폴더. 스플래시 `next`에 로그인과 홈, 로그인 `entry`에 스플래시 |
| 3 | 스플래시를 한 번 개정한다 | 스플래시 폴더에 판본 둘. 새 판본의 버전과 바뀐 ID가 `draft bump` 값과 같다 |
| 4 | 위키 정리, 와이어프레임, 비교 페이지, 화면 지도가 만들어지고 lint 위반이 0건이다 | 판본마다 sources 페이지, 화면마다 개념 페이지. `render`가 판본마다 HTML을 만든다. `diff`가 비교 페이지를 만들고 "이유 없는 변경"이 없다. `map --check`가 `유지`. `lint` 오류 0 |
| 5 | 이 점검 절차를 문서로 남긴다 | 이 문서와 `record.md` |

완료 조건 3의 원문은 "스플래시를 한 번 개정해 v0.0.2를 만든다"다. 이 점검은 "개정 한 번"으로 읽는다. 버전은 바꾸는 내용이 정한다(저장 규칙 §5). 패치(v0.0.2)는 화면 모델이 그대로인 개정이라 비교 페이지가 비어 있다. 그래서 모델이 바뀌는 마이너 개정(v0.1.0)으로 비교 페이지까지 확인한다.

## 준비

작업 폴더는 지워지지 않는 경로에 만든다. 세션 임시 폴더(scratchpad, `/tmp`)는 점검 도중 지워질 수 있다. 1회차에서 두 번 지워졌다(`record.md`).

```bash
CK=<체크아웃 절대 경로>
W=<작업 폴더 절대 경로>   # 아직 없는 경로
ss() { python3 "$CK/plugins/screen-spec/bin/screen-spec" "$@"; }

mkdir "$W"
git -C "$W" init -b develop
git -C "$W" config user.name tester
git -C "$W" config user.email tester@example.com
git -C "$W" commit --allow-empty -m "empty"
git -C "$W" update-ref refs/remotes/origin/develop HEAD
(cd "$W" && claude plugin marketplace add "$CK" --scope project)
(cd "$W" && claude plugin install screen-spec@he-perpowers --scope project)
(cd "$W" && claude plugin list)
git -C "$W" add -A && git -C "$W" commit -m "install screen-spec"
```

- 마켓플레이스를 GitHub(`citytexi/he-perpowers`)가 아니라 체크아웃 경로로 더한다. 그래야 아직 푸시하지 않은 체크아웃을 점검한다. 디렉터리 마켓플레이스는 플러그인을 체크아웃 폴더에서 바로 읽는다(`claude plugin list`의 `Read from`).
- `git update-ref`로 기준 ref `origin/develop`을 만든다. 원격이 없어도 lint가 "기준 ref를 찾을 수 없다" 경고를 내지 않는다.

## 실행

모든 단계는 `$W`에서 Claude Code를 열고 스킬로 한다. 스킬이 묻는 질문에는 사람이 답한다. 단계가 끝날 때마다 `git -C "$W" add -A && git -C "$W" commit -m "<단계>"`로 커밋한다.

### 1. 초기화

`/screen-spec:init`을 실행한다. 1회차에 준 답:

| 질문 | 답 |
|---|---|
| 앱 이름 | `sample-todo-list` |
| 화면 ID 접두사 | `C` |
| `build/screens/` 커밋 | 아니요(기본) |
| `--private-pages` | 아니요 |
| `--mask-names` | 아니요 |
| `--impl-path` | 없음 |
| 기준 브랜치 | `origin/develop`(`--base-ref 'origin/develop'`) |

판정: `ss check`가 `통과`, `ss lint`에 `오류`가 없다. 지도가 아직 없어 `SM-04` 경고 한 줄이 남는다.

### 2. 스플래시 새 기획

`/screen-spec:brainstorm 스플래시 화면을 기획하고 싶어요`. 입력(이름, 동작, 진입, 다음 화면)과 체크리스트 16범주에 답한다. 다음 화면은 "로그인됨 → 홈, 로그인 안 됨 → 로그인"이다. 스킬이 등록부에 스플래시·로그인·홈을 등록한다. 승인하면 `save`, ingest, `render`, `map`, `lint`가 이어진다.

판정: `raw/<앱>/C-001_스플래시/`에 v0.0.1 한 쌍, `wiki/sources/`와 `wiki/concepts/`에 페이지가 있고 `ss lint`에 `오류`가 없다.

### 3. 스플래시 개정

`/screen-spec:brainstorm 스플래시 개정`. 1회차는 "로고 로띠를 스펙아웃하고 정지 로고로 바꾼다"였다. 화면 모델의 `logo` 속성이 바뀌므로 `draft bump`는 v0.1.0을 낸다. ingest 뒤 비교 페이지를 만든다.

```bash
(cd "$W" && ss diff C-001 --from v0.0.1 --to v0.1.0)
```

판정: 출력에 `참고	…	이유 없는 변경` 줄이 없다. v0.0.1 sources 페이지가 `superseded`, v0.1.0이 `current`다. 뷰어 `build/screens/.../C-001-스플래시-기획-v0.1.0.html`의 "비교" 탭이 켜진다.

### 4. 로그인 새 기획

`/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요`. 진입은 스플래시의 "로그인 안 됨"과 "토큰 확인 실패"다. 1회차는 결정을 모두 스킬의 추천안으로 채택했다(문서 확정 스펙 머리에 그렇게 적었다).

판정: `draft check`에 `SM-02`가 없다(스플래시 `next`와 로그인 `entry`가 짝이 맞다). 저장·정리 뒤 지도에 스플래시 → 로그인 → 홈 흐름이 그려진다.

### 5. 판정

```bash
(cd "$W" && ss lint)
(cd "$W" && ss map --check)
(cd "$W" && ss render --check)
(cd "$W" && ss diff C-001 --from v0.0.1 --to v0.1.0 --check)
```

기대: lint `오류` 0(남는 경고는 기록), 나머지 세 명령은 모두 `유지`이고 종료 코드 0.

## 결과 저장

`.git/`, `build/`, `.claude/`는 뺀다. `.claude/settings.json`에는 체크아웃의 절대 경로가 들어 있어 기기마다 다르다.

```bash
rsync -a --delete --exclude .git/ --exclude build/ --exclude .claude/ "$W"/ "$CK/tests/screen-spec/scenarios/acceptance/result/"
```

`record.md`에 회차, 체크아웃 커밋, 기준표 판정, 판정 명령 출력, 점검에서 찾은 것을 적는다. `tests/screen-spec/test_acceptance_scenario.py`가 결과 트리로 lint 오류 0, 지도·뷰어·비교가 최신인지, 판본 상태와 개정 이력을 검사한다.

## 결과 갱신

결과 트리는 그 회차의 플러그인이 만든 것이다. 아래가 바뀌어 `test_acceptance_scenario.py`가 실패하면 이 문서의 처음부터 다시 하고 회차를 올린다.

- 생성 원본(`generated-versions.txt`)이나 위키 계약: init이 만드는 생성 파일이 달라진다.
- 지도 원본(`MAP_VERSION`): 지도 본문이 달라진다.
- 저장 규칙·화면 모델 형식·lint 규칙: 저장된 판본이 새 위반을 얻는다.

`raw/`의 판본은 고칠 수 없다는 규칙을 결과 트리에도 적용한다. 결과 트리의 파일을 손으로 고쳐 테스트를 맞추지 않는다.
