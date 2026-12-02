# brainstorm 시나리오 기록

## 실행

- 방법: README "준비"를 그대로 실행한 뒤 README "실행"의 relay 명령을 사례 순서대로 실행했다. 운영자는 README 명령을 그대로 옮긴 셸 스크립트로 순서를 돌렸다(세션 ID는 앞 실행의 마지막 두 줄에서 읽었다. 셸 변수 `USER`는 건드리지 않았다). 작업 폴더 W1·W2·W3는 저장소 밖 새 임시 폴더(`mktemp -d` 아래)다. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`로 이 체크아웃에서 불렀다. 실행 세션에는 계획·설계 문서를 주지 않았다.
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
- 체크아웃 커밋: 1531a6bfd878c19b15240f40ce8a660ed8ff5a56
- 실행일: 2026-12-02
- 회차: 3
  - 1회차(체크아웃 `b297224e8502c69f44dc7af206ba3e052fde531e`, 2026-12-01): 실행 전에 앞 리뷰에서 넘긴 지적을 고쳤다(`c67f921`). 사례 1~8 모두 기준표로는 통과였다. 리뷰에서 스킬이 사용자가 말하지 않은 결정 이유를 지어내 `raw/`의 확정 스펙과 개정 이력에 적은 것이 드러났다. 고친 것: 이유는 사용자에게 묻고, 답하지 못하면 미확정 사항에 `<결정>: 이유 미확정`으로 적는다. 대본 1·5·7·8a에 이유 답을 더했다(`04a8246`). relay는 claude에 stdin을 넘기지 않고 실패 때 stdout 끝을 보인다(`2969a81`).
  - 2회차 첫 시도(체크아웃 `2969a81`): 중단. 운영 스크립트가 셸 변수 `USER`에 사용자 세션 ID를 담아 자식 `claude`가 로그인 정보를 찾지 못했다. 고친 뒤 다시 돌리다 사용 한도에 걸려 멈췄다. 판정하지 않았다. 해당 없음(`na`) 답에 담긴 까닭은 이유로 받게 고쳤다(`9919a8d`).
  - 2회차(체크아웃 `9919a8d6329349340adce020c4410a491f585785`): 이유는 고쳐졌다. 처음에는 사례 1~8 모두 통과로 적었으나, 리뷰에서 두 가지가 드러나 사례 1을 실패로 다시 판정했다. (1) 사용자가 말하지 않은 결정을 지어내 저장했다: 1-splash-new 어시스턴트 11이 실패·오프라인 전이를 "3.5초가 지난 뒤"로 스스로 정해 v0.0.1~v0.1.0의 상태 표와 모델 전이에 넣었고 "다르면 알려 주세요"로 알리기만 했다. 7-login-next-splash 어시스턴트 26은 `language-button` 요소를 스스로 만들었다. (2) 덧붙인 요청 때문에 한 메시지에 물음이 둘인 메시지가 있었다(1-splash-new 어시스턴트 2 "…있으면 그것도 함께 적어 주세요", 3 "…있으면 그것도 알려 주세요", 11 "다르면 알려 주세요"와 굵은 물음). 사례 6 대본에 상태 메시지 요소 사실이 없어 버튼 이동이 미확정으로 남았다.
  - 3회차(체크아웃 `1531a6bfd878c19b15240f40ce8a660ed8ff5a56`): 고친 것(`1531a6b`): 스킬 "질문하는 법"에 메시지는 물음 하나로 끝나고 "…도/있으면/다르면 알려 주세요"를 덧붙이지 않으며 더 물을 것은 다음 메시지에서 묻는다는 규칙, 사용자가 말하지 않은 결정도 지어내지 않고 따로 묻거나 미확정 사항에 적는다는 규칙을 더했다. 새 기획 5에 "초안과 모델에는 사용자가 말한 결정만 적는다", 7에 "승인 요청에 확인받지 않은 결정을 끼워 넣지 않는다"를 더했다. 대본 6에 "재시도 버튼 위에 상태 메시지 요소를 새로 둔다"와 그 이유를 더했다(R8). 작업 폴더·결과 트리·원문을 지우고 처음부터 다시 했다. 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다.

## 사례

- [x] 통과: 1 — `transcripts/1-splash-new.md` 어시스턴트 1~40. 사용자에게 답을 구하는 요청을 덧붙인 것까지 모두 셌다. 1~39는 요청이 정확히 하나다(굵은 물음 또는 재개 메시지의 물음 한 줄, 덧붙인 "…알려 주세요" 없음). 40은 끝 보고이고 요청은 "커밋을 원하시면 말씀해 주세요" 하나다. 이유 질문은 결정 질문과 다른 메시지로 물었다(예: 6 결정 → 7 이유, 13 → 14, 15 → 16, 18 → 19, 28 → 29, 31 → 32). 승인 요청(38)은 승인만 물었다. 분기는 `next`에 로그인됨 → `H-001`, 로그인 안 됨 → `A-002`.
- [x] 통과: 2 — 사례 3 시점의 `progress.yaml`(아래 "트리") 16개 범주가 모두 `closed`·`na`·`undecided`다. `open` 없음.
- [x] 통과: 3 — 승인 직전(어시스턴트 38, 사용자 38 `<<PAUSE>>`)의 `find` 출력에 `raw/`는 `raw/.gitkeep`뿐이다. 스플래시 파일은 승인(사용자 39) 뒤 어시스턴트 39에서 처음 생겼다.
- [x] 통과: 4 — 사례 1·4 실행이 체크리스트 답 다섯 개(사용자 4~8) 뒤 `<<END>>`(사용자 9)로 끝났다. 그 시점 `asked`는 에셋(로띠 형식) 질문이다. 새 세션(어시스턴트 10)은 그 질문부터 다시 물었고, 이미 닫힌 데이터 로딩·타이밍은 다시 묻지 않았다. 초안 한 쌍과 `progress.yaml`이 그대로 남아 있었다.
- [x] 통과: 5 — `transcripts/5-splash-patch.md`. 타이밍 범주 하나만 열었다(어시스턴트 2). 3.5초의 새 이유는 사용자 2의 말 그대로다. 저장 판본 `v0.0.2`, 바뀐 ID `` `없음` ``.
- [x] 통과: 6 — `transcripts/6-splash-minor.md`. `draft bump` 값(`v0.1.0`, `+status-message, ~check-failed, ~offline, ~retry-button`, 어시스턴트 10)과 저장 판본·개정 이력이 같다. 상태 메시지 추가(+)와 재시도 버튼 문구·배치 변경(~)이 모두 들어갔다. `screen-spec diff`의 이유 없는 변경 0건(아래 "diff"). lint에 SS-14·SS-15 없음.
- [x] 통과: 7 — `transcripts/7-login-next-splash.md`. 로그인 저장·정리 뒤 마지막 lint의 SM-02를 근거로 스플래시 개정을 물었고(어시스턴트 30), 사용자가 "네"라고 한 뒤에야 시작했다. 스플래시 `v1.0.0`, 바뀐 ID `~entry`(아래 "사례 7"). 개정 이유는 사용자 32의 말이다.
- [x] 통과: 8a — `transcripts/8a-login-abandon.md`. 그만둔다는 말(사용자 8) 뒤 되돌릴 ID `A-003`만 보여 주고 확인받았다(어시스턴트 9). 확인 뒤 `git diff --stat`·`git status --short`가 비었다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로다. 초안 폴더는 없다. 스킬이 빈 `drafts/sample/`과 `drafts/`도 지워 `drafts/sample`이 없다.
- [x] 통과: 8 — W1·W2·W3 `screen-spec lint` 종료 코드 0, 오류 0. 남는 경고는 SS-20(등록만 되고 기획하지 않은 `A-002`·`H-001`)뿐이다(아래 "lint").
- [x] 확인: 이유 출처 — 저장된 기획 문서 다섯 개(W1 `A-001` v0.0.1·v0.0.2·v0.1.0, W2 `A-001` v1.0.0·`A-002` v0.0.1)의 확정 스펙 "이유"와 개정 이력 `내용`의 이유가 모두 원문의 사용자 답에서 왔다(1-splash-new 사용자 7·14·16·32, 해당 없음 까닭 20·21·22·37, 5-splash-patch 사용자 1·2, 6-splash-minor 사용자 2·7, 7-login-next-splash 사용자 8·32). 사용자가 답하지 못한 이유는 확정 스펙에 없고 미확정 사항에 있다(오프라인을 실패와 똑같이 보여 주는 이유, 뒤로 가기 앱 종료 이유).
- [x] 확인: 결정 출처 — 저장된 문서·모델 다섯 쌍의 상태·전이·요소가 모두 사용자 답에서 오거나 미확정 사항에 있다.
  - A-001 v0.0.1·v0.0.2: 요소 `logo`(사용자 1·10), `retry-button`(13), `exit-button`(15). 상태 `default`(1·6), `check-failed`(13), `check-exhausted`(15), `offline`(18). 전이 default → next "확인이 끝나고 3.5초가 지남"(6), default → check-failed(13), default → offline(18), check-failed → check-exhausted "횟수 미확정"(15, 횟수는 미확정 사항 6). 사용자 행동 `retry-button` 탭 → 다시 확인(15). 재확인 중 상태, 오프라인에서 거듭 실패할 때는 말하지 않아 모델에 넣지 않았고 미확정 사항 7에 적었다(어시스턴트 16·18·20). `next`의 `transition: replace`(31).
  - A-001 v0.1.0: `status-message`와 그 위치, `retry-button` 문구 "다시 시도"와 위치(6-splash-minor 사용자 1). `check-failed`·`offline` 설명 변경은 같은 답을 반영한 것이다. 상태 메시지 문구·글자 수·접근성은 미확정 사항에 있다(사용자 3~6·8·9).
  - A-001 v1.0.0: `entry` 추가(7-login-next-splash 사용자 31). 나머지는 v0.1.0과 같다.
  - A-002 v0.0.1: `email-input`·`password-input`(사용자 1), `error-message`와 위치(7), `default`(1), 진입(2), 다음(3). 로그인을 시작하는 요소와 언어를 바꾸는 요소는 스킬이 지어내지 않고 물었고(어시스턴트 22·27), 사용자가 정하지 못해 미확정 사항에 있다.

판정 밖에서 본 것(통과 기준에는 닿지 않음):

- 등록 접두사: 1-splash-new 어시스턴트 4는 스플래시·로그인을 A, 홈을 H로 묻지 않고 정해 등록했다("규칙 문서 예시와 같기 때문", "아직 커밋 전이라 바꿀 수 있어요"). 대본의 사실과 같고 저장 문서의 상태·전이·요소는 아니지만, 묻지 않은 결정이다.
- 권한: 스킬 세션이 쓴 셸 명령 중 일부가 허용 목록에 맞지 않아 거부됐다(`git -C <W3> show HEAD:screen-ids.yaml`, `git -C … ls-files`, `;`·`&&`로 묶은 명령). 스킬은 단일 명령으로 다시 하거나 다른 근거로 이어 갔다. 사례 8a 어시스턴트 9는 `git show`가 거부되어 세션 시작 때 깨끗한 작업 트리를 근거로 `A-003`이 커밋되지 않았다고 판단했다. 결과는 기준대로다. 허용 목록은 넓히지 않았다.
- 몇 메시지의 수 세기가 틀렸다: 1-splash-new 어시스턴트 1의 범주 15개(4에서 16개로 고침), 6-splash-minor 어시스턴트 1의 미확정 18개(실제 19개), 7-login-next-splash 어시스턴트 29의 미확정 22건(30에서 24건으로 고침).
- 8a 대본의 예시 답("아이디와 비밀번호로 로그인한다", "실패하면 오류 문구를 보여 준다")이 데이터 로딩 질문에 맞지 않아 스킬이 다시 물었다(어시스턴트 7·8).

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
| v1.0.0 | 2026-12-02 | 진입에 "로그인(A-002)에서 언어를 바꾸고 다시 시작"을 더함. 언어를 바꾸면 화면 문구를 처음부터 다시 불러와야 해서 | `~entry` |
```

## 사례 8a

`git -C "$W3" diff --stat` (출력 없음):

```
```

`git -C "$W3" status --short` (출력 없음):

```
```

`ls "$W3/drafts/sample"` (스킬이 빈 폴더까지 지워 없음):

```
ls: /var/folders/77/l9xjsrz53xn1lb0n8jn37sq40000gn/T/tmp.MVlYISXF5S/W3/drafts/sample: No such file or directory
rc=1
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
asked: 로고 애니메이션은 로띠 파일인가요, 아니면 GIF나 영상 같은 다른 형식인가요?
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
  action: 로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인한다.
  entry: [{when: 앱 아이콘으로 실행, from: [external]}]
  next: [{when: 로그인됨, to: [H-001]}, {when: 로그인 안 됨, to: [A-002]}]
checklist:
  - {id: data-loading, status: closed, note: "확인 대상은 버전과 로그인 상태. 지원하지 않는 버전일 때 동작은 미확정. 애니메이션이 끝났는데 확인 중일 때 보여 줄 것도 미확정. 확인이 먼저 끝나도 최소 노출 3.5초 유지(브랜드 애니메이션이 끝까지 재생되는 길이)"}
  - {id: timing, status: closed, note: "최소 노출 3.5초(data-loading에서 받음). 탭으로 건너뛰기는 미확정"}
  - {id: assets, status: closed, note: "로고는 로띠 애니메이션. 한 번 재생인지 반복인지 미확정. 로띠를 못 불러올 때 대체 표시 미확정"}
  - {id: error-offline, status: closed, note: "버전·로그인 확인 요청이 실패하면 재시도 버튼을 보여 준다(check-failed, error-recoverable). 이유: 일시적인 오류는 다시 시도하면 풀리는 경우가 많다. 재시도 버튼을 누르면 확인을 다시 시도(다시 확인하는 동안의 상태는 미정). 재시도가 거듭 실패하면 앱 종료 버튼만 남긴다(check-exhausted, error-unrecoverable). 이유: 계속 실패하면 사용자가 할 수 있는 게 없다. 몇 번 실패하면인지 미확정. 오프라인일 때도 요청 실패와 똑같이 재시도 버튼을 보여 준다(offline 상태). 이유 미확정"}
  - {id: empty, status: na, note: "보여 줄 목록이나 데이터가 없다(빈·부분 성공 모두 해당 없음)"}
  - {id: permission, status: na, note: "이 화면에서는 권한을 요청하지 않는다"}
  - {id: dark-mode, status: na, note: "스플래시는 라이트·다크 구분 없이 같은 로고 화면이다"}
  - {id: size-orientation-font, status: undecided, note: "작은 화면·가로 방향 배치 미확정. 폰트 확대 시 버튼 문구 처리 미확정. 버튼 문구 최대 글자 수 미확정"}
  - {id: a11y, status: undecided, note: "스크린 리더가 로고를 읽는지 미확정. 동작 줄이기 설정 시 로띠 처리 미확정"}
  - {id: back-reentry, status: closed, note: "시스템 뒤로 가기를 누르면 앱이 종료된다. 이유 미확정. 종료 뒤 재실행 시 동작 미확정"}
  - {id: transition-stack, status: closed, note: "홈·로그인으로 갈 때 교체(replace), 스택에 남기지 않는다. 이유: 다음 화면에서 뒤로 가기로 스플래시에 돌아오지 않게 하려고"}
  - {id: deeplink-push, status: undecided, note: "딥링크·푸시로 실행될 때 스플래시를 거치는지 미확정"}
  - {id: copy-i18n, status: undecided, note: "재시도·앱 종료 버튼 문구 미확정"}
  - {id: interruption, status: undecided, note: "백그라운드에 갔다가 돌아올 때 동작 미확정"}
  - {id: input-during-loading, status: undecided, note: "확인 중 누를 수 있는 요소가 있는지 미확정"}
  - {id: keyboard, status: na, note: "입력 칸이 없다"}
asked: (모든 범주 닫힘. 검사 단계)
registered: [A-001, A-002, H-001]
```

## diff

`screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력(`이유 없는 변경` 참고 줄 없음):

```
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.json
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.html
```

`A-001-비교-v0.0.2-v0.1.0.diff.json` 요약: 추가 1, 삭제 0, 변경 3, 이동 0, 이유 없는 변경 0.

| 구분 | ID | 변경 | 이유(개정 이력) | 이유 없음 |
| --- | --- | --- | --- | --- |
| elements | `status-message` | added | 실패·오프라인일 때 무엇이 잘못됐는지 알려 주는 한 줄 문구를 재시도 버튼 위에 추가. 왜 실패했는지 알아야 다시 시도할지 정할 수 있어서 | False |
| elements | `retry-button` | changed | 문구를 더 짧고 자연스럽게 하려고 "다시 시도"로 정하고, 메시지를 읽은 뒤 누르게 하려고 상태 메시지 아래로 옮김 | False |
| states | `check-failed` | changed | 상태 설명에 상태 메시지와 그 아래 재시도 버튼을 보여 준다고 반영 | False |
| states | `offline` | changed | 상태 설명에 상태 메시지와 그 아래 재시도 버튼을 보여 준다고 반영 | False |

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
