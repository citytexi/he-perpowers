# brainstorm 시나리오 기록

## 실행

- 방법: README "준비"를 그대로 실행한 뒤 README "실행"의 relay 명령을 사례 순서대로 실행했다. 운영자는 README 명령을 그대로 옮긴 셸 스크립트로 순서를 돌렸다(세션 ID는 앞 실행의 마지막 두 줄에서 읽었다). 작업 폴더 W1·W2·W3는 저장소 밖 새 임시 폴더(`mktemp -d` 아래)다. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`로 이 체크아웃에서 불렀다. 실행 세션에는 계획·설계 문서를 주지 않았다.
- 명령(사례마다, `relay`·`ss`는 README "변수"의 셸 함수):

```bash
# 사례 1·4
relay --workdir "$W1" --checkout "$CK" --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --prompt "/screen-spec:brainstorm 스플래시 화면을 기획하고 싶어요"
# 사례 2·3 (새 스킬 세션, 앞 실행의 사용자 세션)
relay --workdir "$W1" --checkout "$CK" --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --prompt "/screen-spec:brainstorm 스플래시 기획 이어서" --user-session USER
# 사례 3 이어서 (승인)
relay --workdir "$W1" --checkout "$CK" --script "$SCN/input/1-splash-new.md" --transcript "$SCN/transcripts/1-splash-new.md" \
  --resume SKILL --message "승인합니다" --user-session USER
git -C "$W1" add -A && git -C "$W1" commit -m "case 1"
# 사례 5
relay --workdir "$W1" --checkout "$CK" --script "$SCN/input/5-splash-patch.md" --transcript "$SCN/transcripts/5-splash-patch.md" \
  --prompt "/screen-spec:brainstorm 스플래시 개정"
git -C "$W1" add -A && git -C "$W1" commit -m "case 5"
# 사례 6
relay --workdir "$W1" --checkout "$CK" --script "$SCN/input/6-splash-minor.md" --transcript "$SCN/transcripts/6-splash-minor.md" \
  --prompt "/screen-spec:brainstorm 스플래시 개정"
(cd "$W1" && ss diff A-001 --from v0.0.2 --to v0.1.0)
git -C "$W1" add -A && git -C "$W1" commit -m "case 6"
# 사례 7 (W2 = git clone W1), 사례 8a (W3 = git clone W1). 서로 다른 폴더라 동시에 돌렸다
relay --workdir "$W2" --checkout "$CK" --script "$SCN/input/7-login-next-splash.md" --transcript "$SCN/transcripts/7-login-next-splash.md" \
  --prompt "/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요"
git -C "$W2" add -A && git -C "$W2" commit -m "case 7"
relay --workdir "$W3" --checkout "$CK" --script "$SCN/input/8a-login-abandon.md" --transcript "$SCN/transcripts/8a-login-abandon.md" \
  --prompt "/screen-spec:brainstorm 로그인 화면을 기획하고 싶어요"
# 사례 8
for w in "$W1" "$W2" "$W3"; do (cd "$w" && ss lint); done
rsync -a --delete --exclude .git/ --exclude build/ "$W1"/ "$SCN/result/"
```

- relay 종료 코드: 일곱 실행 모두 0(표식으로 멈춤).
- 체크아웃 커밋: 9919a8d6329349340adce020c4410a491f585785
- 실행일: 2026-12-02
- 회차: 2
  - 1회차(체크아웃 `b297224e8502c69f44dc7af206ba3e052fde531e`, 2026-12-01): 실행 전에 앞 리뷰에서 넘긴 지적을 고쳤다(`c67f921`). 사례 1~8 모두 기준표로는 통과였다. 리뷰에서 스킬이 사용자가 말하지 않은 결정 이유를 지어내 `raw/`의 확정 스펙(예: "브랜드 로고를 끝까지 보여 주고…위해서다")과 개정 이력에 적은 것이 드러났다. 고친 것: 이유는 사용자에게 묻고, 답하지 못하면 미확정 사항에 `<결정>: 이유 미확정`으로 적는다. 대본 1·5·7·8a에 이유 답을 더했다(`04a8246`). relay는 claude에 stdin을 넘기지 않고 실패 때 stdout 끝을 보인다(`2969a81`).
  - 2회차 첫 시도(체크아웃 `2969a81`): 중단. 운영 스크립트가 셸 변수 `USER`에 사용자 세션 ID를 담아 자식 `claude`가 로그인 정보를 찾지 못했다("Not logged in"). 고친 뒤 다시 돌리다 사용 한도("You've hit your 5-hour limit")에 걸려 사례 2·3 도중에 멈췄다. 판정하지 않았다. 그 부분 실행에서 해당 없음(`na`) 답에 담긴 까닭까지 이유를 다시 묻는 것이 보였다. 고친 것: 해당 없다는 답에 까닭이 있으면 그 말이 이유이고, 까닭이 없을 때만 따로 묻는다(`9919a8d`).
  - 2회차(체크아웃 `9919a8d6329349340adce020c4410a491f585785`): 작업 폴더·결과 트리·원문을 지우고 처음부터 다시 했다. 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다.

## 사례

- [x] 통과: 1 — `transcripts/1-splash-new.md` 어시스턴트 1~37. 질문을 담은 메시지(1~35)마다 굵게 쓴 물음이 하나다. 이유 질문은 결정 질문과 다른 메시지로 물었다(예: 4 결정 → 5 이유). 36·37은 끝 보고다. 분기는 `next`에 로그인됨 → `H-001`, 로그인 안 됨 → `A-002`.
- [x] 통과: 2 — 사례 3 시점의 `progress.yaml`(아래 "트리") 16개 범주가 모두 `closed`·`na`·`undecided`다. `open` 없음.
- [x] 통과: 3 — 승인 직전(어시스턴트 34, 사용자 34 `<<PAUSE>>`)의 `find` 출력에 `raw/`는 `raw/.gitkeep`뿐이다. 스플래시 파일은 승인(사용자 35) 뒤 어시스턴트 35에서 처음 생겼다.
- [x] 통과: 4 — 사례 1·4 실행이 체크리스트 답 다섯 개(사용자 4~8) 뒤 `<<END>>`로 끝났다. 그 시점 `asked`는 에러·오프라인 질문이다. 새 세션(어시스턴트 10)은 그 질문부터 다시 물었고, 이미 답한 데이터 로딩·타이밍·에셋 물음은 다시 묻지 않았다. 초안 한 쌍과 `progress.yaml`이 그대로 남아 있었다.
- [x] 통과: 5 — `transcripts/5-splash-patch.md`. 타이밍 범주 하나만 열었다(어시스턴트 2). 3.5초의 새 이유는 사용자 2의 말 그대로다. 저장 판본 `v0.0.2`, 바뀐 ID `` `없음` ``.
- [x] 통과: 6 — `transcripts/6-splash-minor.md`. `draft bump` 값(`v0.1.0`, `~retry-button`, 어시스턴트 6)과 저장 판본·개정 이력이 같다. `screen-spec diff`의 이유 없는 변경 0건(아래 "diff"). lint에 SS-14·SS-15 없음. 사용자 역할이 상태 메시지 요소 추가에 "모르겠어요"라고 답해(사용자 2) 버튼 이동은 미확정 사항으로 남고 문구 변경만 들어갔다.
- [x] 통과: 7 — `transcripts/7-login-next-splash.md`. 로그인 저장·정리 뒤 마지막 lint의 SM-02를 근거로 스플래시 개정을 물었고(어시스턴트 28), 사용자가 "네"라고 한 뒤에야 시작했다. 스플래시 `v1.0.0`, 바뀐 ID `~entry`(아래 "사례 7"). 개정 이유는 사용자 30의 말이다.
- [x] 통과: 8a — `transcripts/8a-login-abandon.md`. 그만둔다는 말(사용자 8) 뒤 되돌릴 ID `A-003`만 보여 주고 확인받았다(어시스턴트 9). 확인 뒤 `git diff --stat`·`git status --short`가 비었다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로다. 초안 폴더 `drafts/sample/A-002_로그인/`은 없다. 빈 `drafts/sample/`만 남는다(git이 추적하지 않음).
- [x] 통과: 8 — W1·W2·W3 `screen-spec lint` 종료 코드 0, 오류 0. 남는 경고는 SS-20(등록만 되고 기획하지 않은 `A-002`·`H-001`)뿐이다(아래 "lint").
- [x] 확인: 이유 출처 — 저장된 기획 문서 다섯 개(W1 `A-001` v0.0.1·v0.0.2·v0.1.0, W2 `A-001` v1.0.0·`A-002` v0.0.1)의 확정 스펙 "이유" 줄과 개정 이력 `내용`의 이유가 모두 원문의 사용자 답에서 왔다(1-splash-new 사용자 5·11·12·28, 5-splash-patch 사용자 2, 6-splash-minor 사용자 3, 7-login-next-splash 사용자 22·30). 사용자가 답하지 못한 이유는 확정 스펙에 없고 미확정 사항에 `…: 이유 미확정`으로 있다(다크 모드, 뒤로 가기 앱 종료, 로그인 방식, 로그인 성공 뒤 홈, 언어 변경 뒤 재시작).

판정 밖에서 본 것(통과 기준에는 닿지 않음):

- 덧붙이는 확인 요청이 다시 나왔다. 1-splash-new 어시스턴트 11은 실패·오프라인 전이 조건을 "3.5초가 지난 뒤"로 스스로 해석해 적고 "다르면 알려 주세요"라고 덧붙였다(어시스턴트 34에서도 같은 해석을 다시 알렸다). 물음은 하나지만 확인되지 않은 해석이 저장됐다. 7-login-next-splash 어시스턴트 3·4는 "회원가입·비밀번호 찾기도…" 같은 덧붙이는 요청을 다음 메시지의 물음으로 따로 물었다.
- 해당 없음의 까닭(R7): 빈 상태·권한·키보드는 답의 까닭을 이유로 받고 다시 묻지 않았다. 다크 모드는 "라이트·다크 구분 없이 같은 로고 화면"을 이유가 아니라 결정으로 보고 이유를 다시 물어(어시스턴트 18) `이유 미확정`이 됐다.
- 몇 메시지가 플러그인 범주 수를 15로 셌다(실제 16. `progress.yaml`은 16개).
- 사용자 역할 답에 한자 한 글자가 섞였다(1-splash-new 사용자 30 "模르겠어요"). 답의 뜻은 같다.
- 사례 6 대본에 "상태 메시지 요소를 새로 둔다"는 사실이 없어 사용자 역할이 "모르겠어요"라고 답했다. 1회차는 "네"였다.

## 사례 7

`ls "$W2/raw/sample/A-001_스플래시/"`:

```
A-001-스플래시-기획-v0.0.1.md
A-001-스플래시-기획-v0.0.1.screen.yaml
A-001-스플래시-기획-v0.0.2.md
A-001-스플래시-기획-v0.0.2.screen.yaml
A-001-스플래시-기획-v0.1.0.md
A-001-스플래시-기획-v0.1.0.screen.yaml
A-001-스플래시-기획-v1.0.0.md
A-001-스플래시-기획-v1.0.0.screen.yaml
```

새 스플래시 문서의 `| v1.0.0 |` 개정 이력 행:

```
| v1.0.0 | 2026-12-02 | 진입에 로그인(A-002)에서 언어를 바꾸고 다시 시작하는 경로를 더했다. 언어를 바꾸면 화면 문구를 처음부터 다시 불러와야 해서다 | `~entry` |
```

## 사례 8a

`git -C "$W3" diff --stat` (출력 없음):

```
```

`git -C "$W3" status --short` (출력 없음):

```
```

`ls "$W3/drafts/sample"` (빈 폴더라 출력 없음, 종료 0):

```
```

`screen-ids.yaml`(버린 뒤):

```
# 화면 ID 등록부. 형식: 플러그인 문서 docs/storage-rules.md §2
# 예: A-001: {name: 스플래시, app: sample}
A-001: {name: 스플래시, app: sample}
A-002: {name: 로그인, app: sample}
H-001: {name: 홈, app: sample}
```

## 트리

사례 4 시점(사례 1·4 실행 직후) `find raw drafts -type f | sort`:

```
drafts/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md
drafts/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml
drafts/sample/A-001_스플래시/progress.yaml
raw/.gitkeep
```

사례 4 시점 `progress.yaml`의 `asked`:

```
asked: 버전·로그인 상태 확인 요청이 실패하면(서버 오류, 응답 없음 등) 화면이 어떻게 되나요?
```

사례 3 시점(승인 직전 `<<PAUSE>>`) `find raw drafts -type f | sort`:

```
drafts/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md
drafts/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml
drafts/sample/A-001_스플래시/progress.yaml
raw/.gitkeep
```

사례 3 시점 `cat drafts/sample/A-001_스플래시/progress.yaml`:

```yaml
progress_version: 1
mode: new
screen: A-001
parent: none
input:
  name: 스플래시
  action: 로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인해요.
  entry: [{when: 앱 아이콘으로 실행, from: [external]}]
  next: [{when: 로그인됨, to: [H-001]}, {when: 로그인 안 됨, to: [A-002]}]
checklist:
  - id: data-loading
    status: undecided
    note: 버전·로그인 상태 확인. 데이터가 먼저 와도 3.5초를 채운다. 확인이 늦을 때 보여 줄 것은 미정
  - id: timing
    status: undecided
    note: "최소 3.5초 표시. 이유: 브랜드 애니메이션이 끝까지 재생되는 길이. 3.5초 전 건너뛰기 가능 여부는 미정"
  - id: assets
    status: undecided
    note: "로고 로띠, 3.5초(앞 답). 불러오기 실패 시 대체와 재생 방식(1회/반복)은 미정"
  - id: error-offline
    status: undecided
    note: "요청 실패·오프라인 모두 재시도 버튼. 재시도가 거듭 실패하면 앱 종료 버튼만 남김. 재시도 이유: 일시적인 오류는 다시 시도하면 풀리는 경우가 많아서. 종료 버튼 이유: 계속 실패하면 사용자가 할 수 있는 게 없어서. 몇 번 실패하면 종료 버튼만 남기는지는 미정. 재시도를 누른 뒤 확인 중 화면도 미정"
  - id: empty
    status: na
    note: 보여 줄 목록이나 데이터가 없다
  - id: permission
    status: na
    note: 이 화면에서 권한을 요청하지 않는다
  - id: dark-mode
    status: undecided
    note: "라이트·다크 구분 없이 같은 로고 화면(해당 없음). 이유 미확정"
  - id: size-orientation-font
    status: undecided
    note: "작은 화면·가로 배치 미정. 폰트 확대 시 버튼 문구 처리 미정"
  - id: a11y
    status: undecided
    note: "로고 스크린 리더 문구 미정. 움직임 줄이기 설정 시 동작 미정"
  - id: back-reentry
    status: undecided
    note: "뒤로 가기 → 앱 종료(이유 미확정). 백그라운드 복귀 미정. 종료 뒤 재실행 시 상태 유지 여부 미정"
  - id: transition-stack
    status: closed
    note: "H-001·A-002 모두 replace, 스플래시는 스택에 남지 않음. 이유: 다음 화면에서 뒤로 가기로 스플래시에 돌아오지 않게 하려고"
  - id: deeplink-push
    status: undecided
    note: 푸시·딥링크 실행 시 스플래시를 거치는지 미정
  - id: copy-i18n
    status: undecided
    note: 재시도·앱 종료 버튼 문구, 다국어 키, 최대 글자 수 미정
  - id: interruption
    status: undecided
    note: 확인 도중 취소 수단 미정. 끊김(백그라운드 복귀)은 back-reentry에서 미정
  - id: input-during-loading
    status: undecided
    note: 기본 상태에는 누를 요소 없음. 재시도 후 확인 중 재시도 버튼 재탭 처리 미정
  - id: keyboard
    status: na
    note: 입력 칸이 없다
asked: "모든 범주 닫힘. draft bump·check 단계"
registered: [A-001, A-002, H-001]
# 입력 메모: 버전이 지원 범위를 벗어났을 때 갈 화면은 미정(사용자: "아직 정하지 못했어요")
```

## diff

`screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력(`이유 없는 변경` 참고 줄 없음):

```
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.json
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.html
```

`A-001-비교-v0.0.2-v0.1.0.diff.json` 요약: 추가 0, 삭제 0, 변경 1, 이동 0, 이유 없는 변경 0.

| 구분 | ID | 변경 | 이유(개정 이력) | 이유 없음 |
| --- | --- | --- | --- | --- |
| elements | `retry-button` | changed | 재시도 버튼 문구를 "다시 시도"로 정했다. 문구를 더 짧고 자연스럽게 하려는 것이다 | False |

## lint

```
== W1
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.2.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.2.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
종료 코드 0
== W2
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.2.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v1.0.0.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-002_로그인/A-002-로그인-기획-v0.0.1.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
종료 코드 0
== W3
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.2.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.2.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.screen.yaml	A-002는 등록만 되고 raw/에 아직 없다
SS-20	경고	raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.screen.yaml	H-001은 등록만 되고 raw/에 아직 없다
종료 코드 0
```
