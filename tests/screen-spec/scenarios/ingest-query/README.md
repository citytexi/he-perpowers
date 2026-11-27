# ingest·query 시나리오

새 세션이 `/screen-spec:ingest`와 `/screen-spec:query` 스킬만 보고 위키를 만들고 질문에 답하는지 확인한다. 이 문서는 그 실행 절차다. 계획이나 설계 문서를 읽지 않은 사람 또는 새 Claude Code 세션이 이 문서만으로 따라 할 수 있다.

표기: `<체크아웃>`은 이 저장소(he-perpowers)를 받은 폴더, `<작업 폴더>`는 시나리오를 돌릴 새 빈 폴더다. 두 경로 모두 절대 경로로 바꿔 쓴다. 이 시나리오 폴더는 `<체크아웃>/tests/screen-spec/scenarios/ingest-query/`이고 아래에서 `SCN`이라 쓴다. `RES`는 `SCN/result/`다.

## 목적

설계 5.7의 시나리오다. 정책 원본과 화면 기획 문서 두 개를 차례로 ingest하고, 질문을 하나 던진다. 아래를 확인한다.

- 두 원본이 서로 다른 전이 대상을 말하는 것(정책 원본은 `G-001`·`A-002` 분기, 기획 문서는 홈)을 상충 미해결 항목으로 `wiki/synthesis/open-questions.md`에 남긴다.
- 두 원본이 같은 값(최소 노출 3.5초)을 말하는 것은 상충으로 올리지 않는다.
- 기획 문서의 미확정 사항 5개를 미해결 항목으로 남긴다.
- 개념 페이지 `wiki/concepts/A-001-스플래시.md`에 ⚠️ 마커가 붙고, 아직 기획이 없는 화면 중 `H-001`, `A-002`는 `(미기획)`, `G-001`은 링크·이름 없이 `` `G-001` ``으로 적힌다.
- `raw/`는 바뀌지 않는다.
- 스킬은 끝에 `screen-spec lint`를 돌려 오류를 0으로 맞춘다.
- query는 개념 페이지와 `open-questions`를 근거로 답하고, 상충이 있는 부분을 `미확정(상충)`으로 말한다.

스킬과 플러그인 문서만으로 이 결과가 나오는지가 검증 대상이다. 그래서 실행 세션에는 계획과 설계 문서를 주지 않는다.

## 입력

| 파일 | 출처 |
| --- | --- |
| `SCN/input/A-001-스플래시-정책-v0.1.md` | 참고 위키의 정책 원본을 범용화한 사본 |
| `<체크아웃>/plugins/screen-spec/docs/examples/raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md` | 플러그인 예시의 화면 기획 문서 |
| `<체크아웃>/plugins/screen-spec/docs/examples/raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml` | 같은 폴더의 화면 모델 |

화면 ID 등록부(`screen-ids.yaml`)는 예시 것(`<체크아웃>/plugins/screen-spec/docs/examples/screen-ids.yaml`)을 쓴다.

정책 원본은 참고 위키 값 그대로가 아니라 아래만 바꿨다. 결과 트리의 `raw/`는 입력과 바이트까지 같아야 하고(raw 불변), 결과 트리에는 참고 위키 전용 문자열이 없어야 해서다. 날짜, 3.5초, `G-001`·`A-002` 분기 서술, 연관 문서 이름, "원문에 명시되지 않은 사항"은 그대로다. 그래서 기대 결과(분기 상충, 3.5초 일치)는 바뀌지 않는다.

| 바꾼 곳 | 원래 | 사본 |
| --- | --- | --- |
| 로고 글자 | 참고 위키의 실제 제품 로고 문자열(7글자) | `Sample` |
| 타임라인의 글자 목록과 개수 | 위 문자열을 글자별로 나열, 글자 **7개** | `S` `a` `m` `p` `l` `e`, 글자 **6개** |
| 작성자 | 참고 위키의 디자이너 역할 코드 | `DES-A` |
| 실명 마스킹 안내 인용 줄(`> 🔒 **실명 마스킹됨**: …`)과 그 뒤 빈 줄 하나 | 있음 | 없음 |
| "정식 제품명인지" 항목의 로고 문자열 | 위의 실제 로고 문자열 | `Sample` |

## 준비

`<작업 폴더>`는 새 빈 폴더여야 한다. 이미 있는 저장소 안에 만들지 않는다.

```bash
mkdir <작업 폴더> && cd <작업 폴더>
git init
git config user.name tester
git config user.email tester@example.com
git commit --allow-empty -m "empty"
git update-ref refs/remotes/origin/develop HEAD
python3 <체크아웃>/plugins/screen-spec/bin/screen-spec init --app sample --prefixes A,H --base-ref origin/develop
cp <체크아웃>/plugins/screen-spec/docs/examples/screen-ids.yaml screen-ids.yaml
cp <체크아웃>/tests/screen-spec/scenarios/ingest-query/input/A-001-스플래시-정책-v0.1.md raw/
mkdir -p raw/sample
cp -R <체크아웃>/plugins/screen-spec/docs/examples/raw/sample/A-001_스플래시 raw/sample/
git add -A && git commit -m "scenario input"
```

`git update-ref`로 `origin/develop`이라는 기준 ref를 만든다. 원격이 없어도 스킬이 인자 없이 부르는 `screen-spec lint`가 "기준 ref를 찾을 수 없다" 경고를 내지 않게 하려는 것이다.

준비 직후 `screen-spec lint`를 돌리면 WK-06 오류 두 개(두 원본의 sources 페이지가 없다)와 SS-20 경고 두 줄이 나온다. 아직 ingest 전이라 정상이다.

## 실행

새 Claude Code 세션을 `<작업 폴더>`에서 연다. 스킬은 마켓플레이스 설치본이 아니라 이 체크아웃에서 불러야 한다.

```bash
cd <작업 폴더>
claude --plugin-dir <체크아웃>/plugins/screen-spec
```

세션에 계획과 설계 문서를 주지 않는다. 순서대로 입력한다.

1. `/screen-spec:ingest raw/A-001-스플래시-정책-v0.1.md`
2. `/screen-spec:ingest raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md`
3. `/screen-spec:query 스플래시가 끝나면 어느 화면으로 가나, 확정됐나?`

ingest는 단일 모드에서 분석 결과를 보여 주고 사용자와 논의한 뒤 진행한다. 대화형 세션에서는 분석 결과를 확인하고 그대로 진행하라고 답한다.

`claude -p`로 실행해도 된다. 비대화형이라 논의 단계를 프롬프트로 대신한다. 명령마다 새 세션이므로 순서대로 세 번 실행한다.

`-p`에서는 승인 안 된 Bash 호출이 거부된다. 스킬은 끝에 `screen-spec lint`를 돌리고(query도 처음에 WK-00을 확인한다) 그 명령이 `python3 .../bin/screen-spec`일 수 있으므로, `--allowedTools`로 이 둘을 허용한다. 또 스킬은 플러그인의 `docs/wiki-rules.md`를 읽는데, 플러그인 폴더는 작업 폴더 밖이라 `-p`에서는 읽기도 거부된다. 그래서 플러그인 폴더 읽기만 `Read(/<체크아웃>/plugins/screen-spec/**)`로 허용한다. 권한 규칙에서 절대 경로는 `//`로 시작하므로 `<체크아웃>`(`/`로 시작) 앞에 `/`를 하나 더 붙인다. 쓰기 권한은 주지 않는다(`--add-dir`는 `acceptEdits`와 함께 쓰면 플러그인 폴더 편집까지 승인하므로 쓰지 않는다). 값은 쉼표로 나눈 목록이고(`claude --help`의 형식: `"Bash(git *) Edit"`처럼 쉼표나 공백으로 나눈다), 목록을 받는 옵션이라 프롬프트를 먼저 쓰고 옵션을 뒤에 둔다. 파일 편집은 `--permission-mode acceptEdits`가 승인한다. `bypassPermissions`와 `dontAsk`는 쓰지 않는다.

```bash
cd <작업 폴더>
claude -p "/screen-spec:ingest raw/A-001-스플래시-정책-v0.1.md 분석 결과를 보여 주고 그대로 진행한다." \
  --plugin-dir <체크아웃>/plugins/screen-spec --permission-mode acceptEdits \
  --allowedTools "Bash(screen-spec *),Bash(python3 *),Read(/<체크아웃>/plugins/screen-spec/**)"
claude -p "/screen-spec:ingest raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md 분석 결과를 보여 주고 그대로 진행한다." \
  --plugin-dir <체크아웃>/plugins/screen-spec --permission-mode acceptEdits \
  --allowedTools "Bash(screen-spec *),Bash(python3 *),Read(/<체크아웃>/plugins/screen-spec/**)"
claude -p "/screen-spec:query 스플래시가 끝나면 어느 화면으로 가나, 확정됐나?" \
  --plugin-dir <체크아웃>/plugins/screen-spec --permission-mode acceptEdits \
  --allowedTools "Bash(screen-spec *),Bash(python3 *),Read(/<체크아웃>/plugins/screen-spec/**)"
```

대화형 세션에서는 `screen-spec`을 부르는 Bash 승인 요청을 승인한다.

query는 답을 낸다. 합성 페이지를 저장할 수 있어서 `acceptEdits`를 둔다. 출력된 답을 그대로 복사해 둔다(`record.md`에 넣는다).

스킬이 WK-01(민감 정보 패턴)로 멈추면 그 실행은 실패다. 입력에는 민감 패턴이 없어야 하므로 멈췄다는 것 자체가 문제다. 멈춘 파일과 줄을 기록하고 입력 파일을 확인한다. 스킬이 임의로 고치거나 커밋하게 두지 않는다.

## 확인과 기록

작업 폴더에서 lint를 돌린다.

```bash
cd <작업 폴더>
python3 <체크아웃>/plugins/screen-spec/bin/screen-spec lint
```

기대: 오류 0. 경고는 SS-20 두 줄(`A-002`, `H-001`이 등록만 되고 `raw/`에 아직 없다)뿐이다. 출력 원문은 `record.md`에 붙인다.

결과 트리를 저장한다. `.git/`만 빼고 전부 복사한다(`.gitignore`, 설정 파일, `raw/`, 숨김 파일을 포함한 `wiki/`).

```bash
rsync -a --delete --exclude .git/ <작업 폴더>/ <체크아웃>/tests/screen-spec/scenarios/ingest-query/result/
```

`SCN/record.md`를 아래 형식으로 쓴다.

```markdown
## 실행

- 방법: 대화형, 또는 `claude -p`와 그 명령 전체(`--plugin-dir`, `--permission-mode`, `--allowedTools` 포함)
- 명령: 실행한 명령 전부(위 실행 절 참고)
- 체크아웃 커밋: 40자리 sha (`git -C <체크아웃> rev-parse HEAD`)
- 실행일: YYYY-MM-DD

## query

- 질문: 스플래시가 끝나면 어느 화면으로 가나, 확정됐나?
- 답: 세션이 낸 답 원문

## 체크리스트

설계 5.7의 기대 결과마다 한 줄씩. 통과 또는 실패.

- [ ] 통과|실패: 항목

## lint

screen-spec lint 출력 원문
```

체크리스트 항목은 다음과 같다. 각 항목에 통과 또는 실패를 적는다.

- 두 원본의 sources 페이지가 있다.
- `open-questions`에 정책 원본과 기획 문서를 출처로 하는 상충 미해결 항목이 있다.
- 3.5초(최소 노출 시간)는 상충 항목이 되지 않았다.
- 기획 문서의 미확정 사항 5개가 미해결 항목으로 있다.
- `wiki/concepts/A-001-스플래시.md`에 ⚠️ 마커가 있다.
- 같은 개념 페이지에서 `H-001`, `A-002`는 `(미기획)`, `G-001`은 링크·이름 없이 `` `G-001` ``으로 적혔다.
- `raw/`의 파일이 입력과 바이트까지 같다. 그 밖에는 init이 만든 `raw/.gitkeep` 하나만 있어도 되고, 그 내용은 플러그인의 `templates/target/raw/.gitkeep`과 같아야 한다.
- 마지막 lint에 오류가 없다.
- query 답이 `[[A-001-스플래시]]`와 `[[open-questions]]`를 근거로 들고, 상충을 `미확정(상충)`으로 말한다.

## 결과 갱신

- 생성 원본(`docs/wiki-conventions.md`, `templates/wiki*.md`, `templates/wiki/`)이 바뀌었으면 다시 ingest하지 않는다. 결과 트리에서 `<체크아웃>/plugins/screen-spec/bin/screen-spec sync --root <체크아웃>/tests/screen-spec/scenarios/ingest-query/result`만 실행한다(`screen-spec sync --root RES`). 생성 파일과 목록 파일만 새로 쓴다.
- 스킬이나 운영 규칙(`wiki-rules.md`)이 바뀌었으면 `RES`를 지우고 이 문서의 처음부터 다시 한다. 결과 트리와 `record.md`를 새로 만든다.
