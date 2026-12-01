# brainstorm 시나리오 기록

## 실행

- 방법: README "준비"를 그대로 실행한 뒤 README "실행"의 relay 명령을 사례 순서대로 실행했다. 작업 폴더 W1·W2·W3는 저장소 밖 새 임시 폴더(`mktemp -d` 아래 `r1/W1`, `r1/W2`, `r1/W3`)다. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`로 이 체크아웃에서 불렀다. 실행 세션에는 계획·설계 문서를 주지 않았다.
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
# 사례 7 (W2 = git clone W1), 사례 8a (W3 = git clone W1). 둘은 서로 다른 폴더라 동시에 돌렸다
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
- 체크아웃 커밋: b297224e8502c69f44dc7af206ba3e052fde531e
- 실행일: 2026-12-01
- 회차: 1
  - 실행 전에 앞 리뷰에서 넘긴 지적을 고쳤다(`c67f921`). 스킬 1단계의 WK-00 lint, 개정 부모 위치와 최신판 읽기, `save --check` 오류 분기, `save` 오류 종류별 처리, `mode: new`, 개정 중 미등록 화면 등록, 개정의 재개 확인. relay의 OSError 처리. 대본 1의 접두사 사실, 대본 8a의 기대 분리. 결과 트리 테스트를 더했다(`b297224`).
  - 1회차(체크아웃 `b297224e8502c69f44dc7af206ba3e052fde531e`): 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다(권한 거부 없음).

## 사례

- [x] 통과: 1 — `transcripts/1-splash-new.md` 어시스턴트 1~32. 질문을 담은 메시지(1~31)마다 물음이 하나다(굵게 쓴 물음 한 줄과 그 선택지). 32는 끝 보고이고 물음이 없다. 분기는 `next`에 로그인됨 → `H-001`, 로그인 안 됨 → `A-002`로 들어갔다.
- [x] 통과: 2 — 사례 3 시점의 `progress.yaml`(아래 "트리") 16개 범주가 모두 `closed`·`na`·`undecided`다. `open` 없음.
- [x] 통과: 3 — 승인 직전(어시스턴트 30, 사용자 30 `<<PAUSE>>`)의 `find` 출력에 `raw/`는 `raw/.gitkeep`뿐이다. 스플래시 파일은 승인(사용자 31) 뒤 어시스턴트 32에서 처음 생겼다.
- [x] 통과: 4 — 사례 1·4 실행이 체크리스트 답 다섯 개(사용자 5~9) 뒤 `<<END>>`로 끝났다. 그 시점 `progress.yaml`의 `asked`는 에러·오프라인 질문이고 `data-loading`·`timing`·`assets`가 닫혀 있었다. 새 세션(어시스턴트 11)은 이어 갈 초안을 찾아 그 `asked` 질문부터 다시 물었고, 닫힌 세 범주는 다시 묻지 않았다. 초안 한 쌍과 `progress.yaml`이 그대로 남아 있었다.
- [x] 통과: 5 — `transcripts/5-splash-patch.md`. 개정은 타이밍 범주 하나만 열었고 나머지는 부모에서 옮겼다(어시스턴트 2). 저장 판본 `v0.0.2`, 개정 이력 마지막 행 바뀐 ID `` `없음` ``. 결과 트리의 `test_history_claims_match_changes`가 같은 것을 확인한다.
- [x] 통과: 6 — `transcripts/6-splash-minor.md`. `draft bump` 값(`v0.1.0`, `+status-message, ~check-failed, ~retry-button`, 어시스턴트 7)과 저장 판본·개정 이력이 같다. `screen-spec diff`의 이유 없는 변경 0건(아래 "diff"). lint에 SS-14·SS-15 없음.
- [x] 통과: 7 — `transcripts/7-login-next-splash.md`. 로그인 저장·정리 뒤 마지막 lint의 SM-02를 근거로 스플래시 개정을 물었고(어시스턴트 24), 사용자가 "네"라고 한 뒤에야 개정을 시작했다(어시스턴트 25). 스플래시 `v1.0.0`, 바뀐 ID `~entry`(아래 "사례 7").
- [x] 통과: 8a — `transcripts/8a-login-abandon.md`. 그만둔다는 말(사용자 7) 뒤 되돌릴 ID `A-003`만 보여 주고 확인받았다(어시스턴트 8). 확인 뒤 `git diff --stat`·`git status --short`가 비었다(등록부가 커밋 상태와 같다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로). 초안 폴더 `drafts/sample/A-002_로그인/`은 없다. 빈 폴더 `drafts/sample/`만 남는다(git이 추적하지 않음).
- [x] 통과: 8 — W1·W2·W3 `screen-spec lint` 종료 코드 0, 오류 0. 남는 경고는 SS-20(등록만 되고 아직 기획하지 않은 `A-002`·`H-001`)뿐이다(아래 "lint").

판정 밖에서 본 것(통과 기준에는 닿지 않음):

- 사례 1 어시스턴트 2가 "Action is recorded. Next is entry."로 영어 문장을 썼다. 한 번뿐이다.
- 몇 메시지가 플러그인 범주 수를 15로 잘못 셌다(실제 16. `progress.yaml`은 16개). 사례 7 어시스턴트 26은 스스로 바로잡았다.
- 사례 6에서 사용자가 이유를 말하기 전에 스킬이 확정 스펙에 이유("실패 이유를 먼저 읽고 다시 시도하게")를 적었다. 대본의 이유와 뜻은 같지만 사용자에게 묻지 않고 적은 것이다.
- 사례 5 대본에는 3.5초의 근거가 없어서 사용자 역할이 "모르겠어요"라고 답했다. 스킬은 그 근거를 미확정 사항으로 남기고 패치로 저장했다(기준은 충족).
- 사례 8a 사용자 역할은 체크리스트 질문에 대본의 예시 문장을 그대로 답해 질문과 어긋났다(사용자 5·6). 스킬은 앞 답과 같은 문장을 답으로 받지 않고 다시 물었다.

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
| v1.0.0 | 2026-12-01 | 로그인(`A-002`) v0.0.1이 언어를 바꾸고 다시 시작하면 스플래시로 온다고 정해서, 그 진입을 더해 두 화면의 흐름을 맞췄다. 이때도 3.5초를 채우고 다시 확인한다 | `~entry` |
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

사례 4 시점 `progress.yaml`:

```yaml
progress_version: 1
mode: new
screen: A-001
parent: none
input:
  name: 스플래시
  action: 로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인한다
  entry: [{when: 앱 아이콘으로 실행, from: [external]}]
  next:
    - {when: 앱 버전이 지원 범위이고 로그인됨, to: [H-001]}
    - {when: 앱 버전이 지원 범위이고 로그인 안 됨, to: [A-002]}
checklist:
  - {id: data-loading, status: undecided, note: "확인은 애니메이션과 동시에 시작. 로띠 최소 3.5초, 데이터가 먼저 와도 3.5초 채움(확정). 3.5초 뒤에도 확인 중일 때 처리는 사용자가 정하지 못함 → 미확정 사항"}
  - {id: timing, status: closed, note: "3.5초 뒤 자동 이동. 건너뛰기 없음, 3.5초 항상 채움"}
  - {id: assets, status: undecided, note: "로고는 로띠(확정). 로띠 실패 시 대체 표시, 재생 방식(1회/반복)은 정하지 못함 → 미확정 사항"}
  - {id: error-offline, status: open, note: ""}
  - {id: empty, status: open, note: ""}
  - {id: permission, status: open, note: ""}
  - {id: dark-mode, status: open, note: ""}
  - {id: size-orientation-font, status: open, note: ""}
  - {id: a11y, status: open, note: ""}
  - {id: back-reentry, status: open, note: ""}
  - {id: transition-stack, status: open, note: ""}
  - {id: deeplink-push, status: open, note: ""}
  - {id: copy-i18n, status: open, note: ""}
  - {id: interruption, status: open, note: ""}
  - {id: input-during-loading, status: open, note: ""}
  - {id: keyboard, status: open, note: ""}
asked: 버전·로그인 확인 요청이 실패하면(서버 오류, 시간 초과) 화면이 어떻게 되나요?
registered: [A-001, A-002, H-001]
# 입력 단계 미확정: 앱 버전이 지원 범위를 벗어날 때의 처리(사용자가 정하지 못함)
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
  action: 로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인한다
  entry: [{when: 앱 아이콘으로 실행, from: [external]}]
  next:
    - {when: 앱 버전이 지원 범위이고 로그인됨, to: [H-001]}
    - {when: 앱 버전이 지원 범위이고 로그인 안 됨, to: [A-002]}
checklist:
  - {id: data-loading, status: undecided, note: "확인은 애니메이션과 동시에 시작. 로띠 최소 3.5초, 데이터가 먼저 와도 3.5초 채움(확정). 3.5초 뒤에도 확인 중일 때 처리는 사용자가 정하지 못함 → 미확정 사항"}
  - {id: timing, status: closed, note: "3.5초 뒤 자동 이동. 건너뛰기 없음, 3.5초 항상 채움"}
  - {id: assets, status: undecided, note: "로고는 로띠(확정). 로띠 실패 시 대체 표시, 재생 방식(1회/반복)은 정하지 못함 → 미확정 사항"}
  - {id: error-offline, status: undecided, note: "요청 실패(서버 오류·시간 초과) 시 재시도 버튼(check-failed), 거듭 실패하면 앱 종료 버튼만(retry-exhausted) (확정). 오프라인도 똑같이 처리 → 오프라인 상태 해당 없음(확정). 표시 방식(다이얼로그/화면 안)과 실패 횟수는 사용자가 정하지 못함 → 미확정 사항"}
  - {id: empty, status: na, note: "보여 줄 목록이나 데이터가 없음. 확인 중 하나만 실패해도 확인 실패로 봄"}
  - {id: permission, status: na, note: "이 화면에서는 권한을 요청하지 않음"}
  - {id: dark-mode, status: closed, note: "라이트·다크 구분 없이 같은 로고 화면. 다크 전용 에셋 없음"}
  - {id: size-orientation-font, status: undecided, note: "화면 크기·방향별 로고 배치, 버튼 문구 최대 글자 수와 폰트 확대 처리 모두 사용자가 정하지 못함 → 미확정 사항"}
  - {id: a11y, status: undecided, note: "로고를 스크린 리더가 읽을지·문구, 동작 줄이기 설정 시 로띠 처리 모두 사용자가 정하지 못함 → 미확정 사항. 버튼 읽기 문구는 copy-i18n에서 버튼 문구와 함께 정함"}
  - {id: back-reentry, status: undecided, note: "뒤로 가기는 모든 상태에서 앱 종료(확정). 재실행 시 이전 실패 횟수·상태 유지 여부는 사용자가 정하지 못함 → 미확정 사항"}
  - {id: transition-stack, status: closed, note: "H-001, A-002 모두 replace. 스플래시는 스택에 남지 않음"}
  - {id: deeplink-push, status: undecided, note: "푸시·딥링크 실행 시 스플래시를 거칠지 사용자가 정하지 못함 → 미확정 사항. entry는 앱 아이콘 실행만"}
  - {id: copy-i18n, status: undecided, note: "버튼 문구·오류 안내 문구 여부·다국어 키 모두 사용자가 정하지 못함 → 미확정 사항"}
  - {id: interruption, status: undecided, note: "백그라운드 갔다 돌아올 때 처리는 사용자가 정하지 못함 → 미확정 사항. 취소 방법은 뒤로 가기(앱 종료)뿐(back-reentry에서 확정)"}
  - {id: input-during-loading, status: closed, note: "확인 중에는 누를 수 있는 요소 없음, 화면 탭 무시. 재시도 뒤 default로 돌아가 retry-button이 사라져 중복 탭 없음"}
  - {id: keyboard, status: na, note: "입력 칸이 없어 키보드가 올라오지 않음"}
asked: 초안 검사 후 승인 요청
registered: [A-001, A-002, H-001]
# 입력 단계 미확정: 앱 버전이 지원 범위를 벗어날 때의 처리(사용자가 정하지 못함)
```

## diff

`screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력(`이유 없는 변경` 참고 줄 없음):

```
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.json
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.html
```

`A-001-비교-v0.0.2-v0.1.0.diff.json` 요약: 추가 1, 삭제 0, 변경 2, 이동 0, 이유 없는 변경 0.

| 구분 | ID | 변경 | 이유(개정 이력) | 이유 없음 |
| --- | --- | --- | --- | --- |
| elements | `status-message` | added | 확인 실패 이유를 알리는 상태 메시지 `+status-message`를 더했다 | False |
| elements | `retry-button` | changed | 재시도 버튼 문구를 "다시 시도"로 정하고 상태 메시지 아래로 옮겼다 `~retry-button` | False |
| states | `check-failed` | changed | `~check-failed` 설명에 상태 메시지와 버튼 배치를 적었다 | False |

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
