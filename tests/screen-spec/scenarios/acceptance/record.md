# 화면 기획 스킬 시스템 점검 기록

## 실행

- 방법: README "준비"와 "실행"을 차례로 했다. 사람(저장소 주인)이 모든 질문에 답했다. 스킬은 운영 세션(Claude Code)이 설치된 플러그인의 `SKILL.md`와 플러그인 문서(`${CLAUDE_PLUGIN_ROOT}/docs/`, 디렉터리 마켓플레이스라 체크아웃의 `plugins/screen-spec/docs/`)를 읽고 그 순서대로 실행했다. 명령은 플러그인 `bin/screen-spec`을 `python3`로 불렀다. 대상 저장소에서 새 Claude Code 세션을 열어 `/screen-spec:<스킬>`로 부르지는 않았다(아래 "찾은 것" 6).
- 체크아웃 커밋: a123a57f0237a5af31860da35caa043b7e1319d3
- 플러그인 버전: 0.1.1(`claude plugin list`)
- 실행일: 2026-12-04
- 회차: 1
- 대상 저장소 커밋(작업 폴더, 단계마다 커밋):

```
1d9141f case: 로그인 v0.0.1
6128e81 case: 스플래시 v0.1.0
b272222 case: 스플래시 v0.0.1
35f44f1 screen-spec init
c70bc46 install screen-spec
b4f09fd empty
```

## 판정

- [x] 통과: 1 — `claude plugin install screen-spec@he-perpowers --scope project` 성공, `claude plugin list`에 enabled(0.1.1, Read from 체크아웃). init 뒤 `check` `통과`, `lint`는 `SM-04` 경고 1줄(지도 없음)뿐
- [x] 통과: 2 — `raw/sample-todo-list/C-001_스플래시/`, `C-002_로그인/`. 스플래시 `next`: 로그인됨 → C-003, 로그인 안 됨·토큰 확인 실패 → C-002. 로그인 `entry`: C-001(두 조건). 로그인 `draft check`에 SM-02 없음
- [x] 통과: 3 — 스플래시 v0.0.1 → v0.1.0(로띠 스펙아웃). `draft bump`: `v0.1.0`, `~default, ~logo`. 문서 개정 이력 마지막 행 `바뀐 ID`가 같다. 원문 조건의 "v0.0.2"는 README 기준표 아래의 해석을 따랐다
- [x] 통과: 4 — sources 페이지 3개(v0.0.1 `superseded` → v0.1.0 `current`, 로그인 v0.0.1 `current`), 개념 페이지 2개. `render`가 판본 셋의 HTML과 목록을 만들었다. `diff`가 비교 페이지를 만들었고 요약은 `changed: 2, unexplained: 0`. `map --check` `유지`. `lint` 오류 0(아래)
- [x] 통과: 5 — README.md(절차), 이 기록, `test_acceptance_scenario.py`

## 판정 명령 출력

```
$ screen-spec lint
SS-20	경고	raw/sample-todo-list/C-001_스플래시/C-001-스플래시-기획-v0.0.1.screen.yaml	C-003은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample-todo-list/C-001_스플래시/C-001-스플래시-기획-v0.1.0.screen.yaml	C-003은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample-todo-list/C-002_로그인/C-002-로그인-기획-v0.0.1.screen.yaml	C-003은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample-todo-list/C-002_로그인/C-002-로그인-기획-v0.0.1.screen.yaml	C-004는 등록만 되고 raw/에 아직 없다
$ screen-spec map --check
유지	wiki/화면-지도.md
$ screen-spec render --check
유지	build/screens/index.html
유지	build/screens/sample-todo-list/C-001_스플래시/C-001-스플래시-기획-v0.0.1.html
유지	build/screens/sample-todo-list/C-001_스플래시/C-001-스플래시-기획-v0.1.0.html
유지	build/screens/sample-todo-list/C-002_로그인/C-002-로그인-기획-v0.0.1.html
$ screen-spec diff C-001 --from v0.0.1 --to v0.1.0 --check
유지	build/screens/sample-todo-list/C-001_스플래시/C-001-비교-v0.0.1-v0.1.0.diff.json
유지	build/screens/sample-todo-list/C-001_스플래시/C-001-비교-v0.0.1-v0.1.0.diff.html
```

`diff` JSON 요약: `{"added": 0, "removed": 0, "changed": 2, "moved": 0, "unexplained": 0}`. 바뀐 항목은 `logo`(`description`, `props`)와 `default`(`description`)이고, 둘 다 v0.1.0 개정 이력 행이 이유로 연결됐다.

## 찾은 것

1. **작업 폴더 유실(운영)**: 세션 scratchpad에 만든 작업 폴더가 점검 도중 두 번 지워졌다(세션 임시 폴더 경로가 바뀌거나 비워짐). 세 번째부터 지워지지 않는 경로에 만들었다. README "준비"에 적었다. 플러그인 문제는 아니다.
2. **화면 모델로 적지 못한 결정**: 스플래시의 "로딩 중 차례로 바뀌는 문구"는 `text`(문자열 하나 또는 상태별 매핑)로 적을 수 없어 요소 `description`과 기획 문서에만 적었다. 그래서 DS-02(문구 없음) 참고가 남는다. "다음 화면으로 갈 때 페이드 아웃 0.5초"도 `next[].transition`(push·replace·modal·reset)에 효과 칸이 없어 기획 문서에만 있다. 화면 모델 형식에 더할지 검토할 후보다.
3. **완료 조건의 버전**: "v0.0.2를 만든다"는 바꾸는 내용이 모델에 닿으면 지킬 수 없다(강제 업데이트는 별도 화면 ID라 메이저, 로띠 스펙아웃은 요소 속성 변경이라 마이너). 1회차는 "개정 한 번"으로 읽고 v0.1.0으로 확인했다. 이슈 본문 문구를 고칠지는 사용자가 정한다.
4. **결정 이유를 묻는 횟수**: 스플래시 새 기획에서 이유만 묻는 질문이 20번 넘게 나왔다. 사용자는 이유 후보를 여러 번 요청했고("이유 추천해줘"), 접근성·문구는 추천안을 통째로 채택했다. 로그인은 결정 전부를 추천안으로 채택했다. 스킬 규칙상 이유는 사용자에게서 받아야 하므로, 채택한 추천안은 문서에 "추천안을 채택했다"고 출처를 적었다. 이유가 뻔한 결정까지 묻는 부분은 사용자가 불편을 드러냈다("못 불러온 상태라면서").
5. **init 직후 SM-04 경고**: init 뒤 lint에 "화면 지도가 없다" 경고가 남는다. init 스킬 기준(오류 없음)은 통과한다. 첫 화면을 저장한 뒤 `map`이 지도를 만든다.
6. **스킬 호출 경로**: 이번 회차는 설치(마켓플레이스·`claude plugin install`)와 플러그인 문서·명령은 실제 설치본으로 확인했다. 하지만 대상 저장소에서 새 세션을 열어 `/screen-spec:init`, `/screen-spec:brainstorm`으로 부르는 경로는 확인하지 않았다. 스킬이 새 세션에서 그대로 따라지는지는 brainstorm 시나리오(relay, `--plugin-dir`)가 확인한다.
7. **운영 실수**: 로그인 ingest 중 운영 세션의 편집 스크립트가 중간에 멈췄다(같은 줄 두 개를 한 번에 바꿔 두 번째 확인이 실패). lint가 `WK-08`(index 줄 없음)로 잡았고, 남은 단계를 다시 실행해 오류 0이 됐다.
