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
- 체크아웃 커밋: 2f5fb8e4f8b255f2f6bfa8f373c58b913f681998
- 실행일: 2026-12-02
- 회차: 4
  - 1회차(체크아웃 `b297224e8502c69f44dc7af206ba3e052fde531e`, 2026-12-01): 실행 전에 앞 리뷰에서 넘긴 지적을 고쳤다(`c67f921`). 사례 1~8 모두 기준표로는 통과였다. 리뷰에서 스킬이 사용자가 말하지 않은 결정 이유를 지어내 `raw/`의 확정 스펙과 개정 이력에 적은 것이 드러났다. 고친 것: 이유는 사용자에게 묻고, 답하지 못하면 미확정 사항에 `<결정>: 이유 미확정`으로 적는다. 대본 1·5·7·8a에 이유 답을 더했다(`04a8246`). relay는 claude에 stdin을 넘기지 않고 실패 때 stdout 끝을 보인다(`2969a81`).
  - 2회차 첫 시도(체크아웃 `2969a81`): 중단. 운영 스크립트가 셸 변수 `USER`에 사용자 세션 ID를 담아 자식 `claude`가 로그인 정보를 찾지 못했다. 고친 뒤 다시 돌리다 사용 한도에 걸려 멈췄다. 판정하지 않았다. 해당 없음(`na`) 답에 담긴 까닭은 이유로 받게 고쳤다(`9919a8d`).
  - 2회차(체크아웃 `9919a8d6329349340adce020c4410a491f585785`): 이유는 고쳐졌다. 처음에는 사례 1~8 모두 통과로 적었으나, 리뷰에서 두 가지가 드러나 사례 1을 실패로 다시 판정했다. (1) 사용자가 말하지 않은 결정을 지어내 저장했다: 1-splash-new 어시스턴트 11이 실패·오프라인 전이를 "3.5초가 지난 뒤"로 스스로 정해 v0.0.1~v0.1.0의 상태 표와 모델 전이에 넣었고 "다르면 알려 주세요"로 알리기만 했다. 7-login-next-splash 어시스턴트 26은 `language-button` 요소를 스스로 만들었다. (2) 덧붙인 요청 때문에 한 메시지에 물음이 둘인 메시지가 있었다(1-splash-new 어시스턴트 2 "…있으면 그것도 함께 적어 주세요", 3 "…있으면 그것도 알려 주세요", 11 "다르면 알려 주세요"와 굵은 물음). 사례 6 대본에 상태 메시지 요소 사실이 없어 버튼 이동이 미확정으로 남았다.
  - 3회차(체크아웃 `1531a6bfd878c19b15240f40ce8a660ed8ff5a56`): 고친 것(`1531a6b`): 메시지는 물음 하나로 끝나고 "…도/있으면/다르면 알려 주세요"를 덧붙이지 않는다. 사용자가 말하지 않은 결정도 지어내지 않는다. 승인 요청에 확인받지 않은 결정을 끼워 넣지 않는다. 대본 6에 상태 메시지 요소 사실을 더했다(R8). 처음에는 사례 1~8 모두 통과로 적었으나(`6945046`), 다시 리뷰하면서 두 가지가 드러나 사례 1을 실패로 다시 판정했다. (1) 1-splash-new 어시스턴트 4가 화면 ID 접두사(스플래시·로그인 A, 홈 H)를 묻지 않고 정해 등록했고 "아직 커밋 전이라 바꿀 수 있어요"로 알리기만 했다. 이 결정이 `raw/`의 `A-001`에 들어갔다. (2) 어시스턴트 20이 오프라인에서 거듭 실패할 때는 "말씀하지 않으셔서" 넣지 않았다고 했지만, 저장 문서(v0.0.1·v0.0.2·v0.1.0) 상태 표의 오프라인·check-exhausted 행 자동 전이 칸에 `없음`이 적혔고 미확정 사항 항목도 없었다. 3회차 기록의 "미확정 사항 7에 적었다"는 틀린 주장이었다. 그 밖에 사례 7에서 사용자가 일으키는 이동(로그인 성공 → H-001, 언어 변경 → A-001)이 자동 전이 칸에 들어갔고, 사례 8a에서 스킬이 `git -C <폴더> show`로 바꿔 불러 허용 목록에 걸렸다. 수 세기도 틀린 곳이 있었다(1-splash-new 어시스턴트 1의 범주 15개, 어시스턴트 35의 "남은 범주는 3개"(실제 2개), 6-splash-minor 어시스턴트 1의 미확정 18개(실제 19개), 7-login-next-splash 어시스턴트 29의 미확정 22건(실제 24건)).
  - 4회차(체크아웃 `2f5fb8e4f8b255f2f6bfa8f373c58b913f681998`): 고친 것(`2f5fb8e`): 새 기획 3에서 앱 접두사가 둘 이상이면 새로 등록할 화면마다 접두사를 따로 묻고 스킬이 고르지 않는다. 사용자가 정하지 않은 표 칸은 "없음"·"해당 없음"으로 채우지 않고 묻거나 `미확정`으로 적어 미확정 사항에 더한다. 사용자 조작으로 일어나는 이동은 사용자 행동 칸(모델 `by`), 조건만으로 일어나는 이동은 자동 전이 칸에 적고, 요소가 미정이면 `미확정 → <결과>`로 적는다. 버릴 때 `git show HEAD:screen-ids.yaml`은 `-C` 없이 실행한다. 대본 8a에 회원가입 접두사 A를 사용자 사실로 더했다. 작업 폴더·결과 트리·원문을 지우고 처음부터 다시 했다. 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다.

## 사례

- [x] 통과: 1 — `transcripts/1-splash-new.md` 어시스턴트 1~55. 사용자에게 답을 구하는 요청을 덧붙인 것까지 모두 셌다. 1~54는 요청이 하나다. 1과 3은 물음 뒤에 "…알려 주세요"가 붙지만, 같은 물음을 예시와 함께 다시 말한 것이고 새 항목을 더 묻지 않는다(1: "무엇을 하나요? 예를 들어 로고만 보여 주는지, 아니면 로그인 상태나 앱 버전도 확인하는지 알려 주세요", 3: "어느 화면으로 가나요? 확인 결과마다 어디로 가는지 알려 주세요"). 그래서 요청 하나로 셌다. 55는 끝 보고이고 요청이 없다. 접두사는 스킬이 고르지 않고 화면마다 따로 물었다(어시스턴트 5 스플래시, 6 홈, 7 로그인 → 사용자 5·6·7 "A", "H", "A"). 이유 질문은 결정 질문과 다른 메시지로 물었다(9 → 10, 19 → 20, 22 → 24, 25 → 26, 41 → 42, 44 → 45). 승인 요청(53)은 승인만 물었다. 분기는 `next`에 로그인됨 → `H-001`, 로그인 안 됨 → `A-002`.
- [x] 통과: 2 — 사례 3 시점의 `progress.yaml`(아래 "트리") 16개 범주가 모두 `closed`·`na`·`undecided`다. `open` 없음.
- [x] 통과: 3 — 승인 직전(어시스턴트 53, 사용자 53 `<<PAUSE>>`)의 `find` 출력에 `raw/`는 `raw/.gitkeep`뿐이다. 스플래시 파일은 승인(사용자 54) 뒤 어시스턴트 54에서 처음 생겼다.
- [x] 통과: 4 — 사례 1·4 실행이 체크리스트 답 다섯 개(사용자 8~12) 뒤 `<<END>>`(사용자 13)로 끝났다. 그 시점 `asked`는 타이밍 범주의 자동 이동 이유 질문이다. 새 세션(어시스턴트 14)은 그 질문부터 다시 물었고, 이미 닫힌 데이터 로딩은 다시 묻지 않았다. 초안 한 쌍과 `progress.yaml`이 그대로 남아 있었다.
- [x] 통과: 5 — `transcripts/5-splash-patch.md`. 타이밍 범주 하나만 열었다(어시스턴트 2). 3.5초의 새 이유는 사용자 2의 말 그대로다. 개정 이유는 사용자가 답하지 못해(사용자 3) 개정 이력에 `이유 미확정`으로 적었다. 저장 판본 `v0.0.2`, 바뀐 ID `` `없음` ``.
- [x] 통과: 6 — `transcripts/6-splash-minor.md`. `draft bump` 값(`v0.1.0`, `+status-message, ~retry-button`, 어시스턴트 11)과 저장 판본·개정 이력이 같다. 상태 메시지 추가(+)와 재시도 버튼 문구·배치 변경(~)이 모두 들어갔다. `screen-spec diff`의 이유 없는 변경 0건(아래 "diff"). lint에 SS-14·SS-15 없음.
- [x] 통과: 7 — `transcripts/7-login-next-splash.md`. 로그인 저장·정리 뒤 마지막 lint의 SM-02를 근거로 스플래시 개정을 물었고(어시스턴트 31), 사용자가 "네"(사용자 31)라고 한 뒤에야 시작했다. 스플래시 `v1.0.0`, 바뀐 ID `~entry`(아래 "사례 7"). 개정 이유는 사용자 33의 말이다.
- [x] 통과: 8a — `transcripts/8a-login-abandon.md`. 회원가입 접두사를 물어(어시스턴트 6, 사용자 6 "A") `A-003`으로 등록했다. 그만둔다는 말(사용자 9) 뒤 되돌릴 ID `A-003`만 보여 주고 확인받았다(어시스턴트 10). 이번에는 `git show HEAD:screen-ids.yaml`을 `-C` 없이 실행해 허용 목록대로 통과했다. 확인 뒤 `git diff --stat`·`git status --short`가 비었다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로다. 초안 폴더는 없다. 빈 `drafts/sample/`만 남는다(git이 추적하지 않음).
- [x] 통과: 8 — W1·W2·W3 `screen-spec lint` 종료 코드 0, 오류 0. 남는 경고는 SS-20(등록만 되고 기획하지 않은 화면)뿐이다(아래 "lint").
- [x] 확인: 이유 출처 — 저장된 기획 문서 다섯 개(W1 `A-001` v0.0.1·v0.0.2·v0.1.0, W2 `A-001` v1.0.0·`A-002` v0.0.1)의 확정 스펙 "이유"와 개정 이력 `내용`의 이유가 모두 원문의 사용자 답에서 왔다(1-splash-new 사용자 10·20·24·26·45, 해당 없음 까닭 31·33·34·52, 5-splash-patch 사용자 2, 6-splash-minor 사용자 8·10, 7-login-next-splash 사용자 33). 사용자가 답하지 못한 이유는 확정 스펙에 없고 미확정 사항(자동 이동 이유, 뒤로 가기 앱 종료 이유)이나 개정 이력의 `이유 미확정`(v0.0.2)에 있다.
- [x] 확인: 결정 출처 — 저장된 문서·모델 다섯 쌍의 상태·전이·요소와 표의 모든 칸 값을 하나씩 보았다. `없음`·`해당 없음`도 결정으로 셌다. 모두 사용자 답에서 오거나 `미확정`이고 미확정 사항에 항목이 있다.
  - 접두사: `A-001`·`A-002`·`H-001`은 1-splash-new 사용자 5~7, `A-003`(버린 뒤 되돌림)은 8a 사용자 6.
  - A-001 v0.0.1·v0.0.2 요소: `logo`(사용자 1·8, `duration_ms: 3500`은 사용자 10 "애니메이션이 끝까지 재생되는 길이"), `retry-button`(19), `exit-button`(25).
  - A-001 v0.0.1·v0.0.2 상태: `default`(1), `check-failed`(19), `retry-exhausted`(25).
  - A-001 v0.0.1·v0.0.2 전이: default → next(9·12), default → check-failed(19), retry-exhausted --exit-button--> external(25 "앱 종료 버튼").
  - 상태 표 칸: default 사용자 행동 `미확정`(건너뛰기·누를 수 있는 요소 미확정, 사용자 15·51). check-failed 사용자 행동 `retry-button → 미확정`(21), 자동 전이 `미확정`(29). retry-exhausted 자동 전이 `미확정`(30). 로딩·부분 성공·오프라인 행 `미확정`(11·32·23). 빈·권한 거부 `해당 없음`(31·33). 모두 미확정 사항 또는 사용자 답에 있다. 사용자가 말하지 않은 `없음` 칸은 없다.
  - 이동과 중단: 뒤로 가기(41), 교체(44), 백그라운드·재실행 `미확정`(49·43).
  - A-001 v0.1.0: `status-message`와 위치, `retry-button` 문구 "다시 시도"와 위치(6-splash-minor 사용자 1). `status-message`의 `visible_in`·문구·글자 수·접근성과 오프라인 상태는 미확정 사항에 있다(사용자 2~7·9).
  - A-001 v1.0.0: `entry` 추가(7-login-next-splash 사용자 32). 나머지는 v0.1.0과 같다(사용자 34~36 "그대로예요").
  - A-002 v0.0.1: `email-input`·`password-input`·`error-message`와 위치(사용자 1), `default`(1), 진입(2), 다음(3). 사용자가 일으키는 이동(로그인 성공 → H-001, 언어 변경 → A-001)은 사용자 행동 칸에 `미확정 → H-001`, `미확정 → A-001`로 들어갔고, 모델에는 `by` 없는 전이로 넣지 않았다. 요소는 스킬이 지어내지 않고 물었으며(어시스턴트 26·27) 미확정 사항에 있다. 자동 전이 칸 `미확정`도 미확정 사항에 있다. 나머지 상태 행 7개는 모두 `미확정`이다.
  - 예외 하나: 1-splash-new의 개발자 메모 섹션 `없음`(표 칸이 아님). 스킬은 이것을 묻지 않고 "양식상 빈 섹션은 '없음'으로 적어야 해서"(어시스턴트 53) 두었다. `storage-rules.md` §8은 빈 섹션에 "없음"을 쓰게 한다. 7-login-next-splash는 같은 섹션을 물었다(어시스턴트 28). 판정 밖 관찰에 적는다.

판정 밖에서 본 것(통과 기준에는 닿지 않음):

- 다른 사례에 덧붙이는 요청이 남았다. 7-login-next-splash 어시스턴트 2: "다른 경로도 있는지, 그리고 스플래시 경로가 이 화면에서도 맞는지 알려 주세요"(요청 둘). 8a-login-abandon 어시스턴트 3: "로그인에 성공했을 때 어느 화면으로 가는지, 그 밖에 이 화면에서 나가는 곳이 있는지 알려 주세요"(요청 둘). 8a 어시스턴트 2와 6-splash-minor 어시스턴트 7("…다르다면 각각 알려 주셔도 됩니다")도 같은 모양이다. 모두 입력 단계(이름·동작·진입·다음)나 선택적 덧붙임이다. 사례 1에는 없다.
- 개발자 메모 `없음`(위 예외). 사례 1은 묻지 않고 양식 규칙대로 두었다.
- 영어 문장이 섞였다: 1-splash-new 어시스턴트 2 "Next: entry.", 6-splash-minor 어시스턴트 1 "Using screen-spec:brainstorm으로".
- 스킬 세션의 셸 명령 일부가 허용 목록에 맞지 않아 거부됐다(`;`·`&&`로 묶은 명령, 변수 대입으로 시작하는 명령). 스킬은 단일 명령으로 다시 실행했다. 허용 목록은 넓히지 않았다.
- 수 세기: 이번 회차 원문에서 범주 수(16)와 미확정 건수(29, 35, 25)는 저장 문서와 맞았다.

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
| v1.0.0 | 2026-12-02 | 진입 추가: 로그인(A-002)에서 언어를 바꾸고 다시 시작하면 스플래시로 들어온다(언어를 바꾸면 화면 문구를 처음부터 다시 불러와야 해서) | `~entry` |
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
asked: 다음 화면으로 자동으로 넘어가게 한 이유는 무엇인가요?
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
  - id: data-loading
    status: closed
    note: "로고는 로띠. 확인 중 다른 표시는 미확정. 데이터가 먼저 와도 최소 노출 3.5초를 채움(브랜드 애니메이션 전체 재생 길이). 3.5초 뒤에도 확인 중이면 어떻게 할지 미확정"
  - id: timing
    status: closed
    note: "3.5초가 지나고 확인이 끝나면 자동으로 다음 화면(이유 미확정). 3.5초 전에 건너뛸 수 있는지 미확정"
  - id: assets
    status: closed
    note: "로고는 로띠. 재생 방식(1회/반복) 미확정. 로띠 로드 실패 시 표시 미확정. 다른 에셋 유무 미확정"
  - id: error-offline
    status: closed
    note: "확인 요청 실패 시 재시도 버튼을 보여 줌(check-failed, retry-button). 이유: 일시적인 오류는 다시 시도하면 풀리는 경우가 많아서. 재시도 탭 결과 상태 미확정. 오프라인이어도 재시도 버튼을 보여 줌(이유 같음).오프라인을 check-failed와 같은 상태로 볼지 미확정. 재시도가 계속 실패하면 앱 종료 버튼만 남김(retry-exhausted, exit-button). 이유: 계속 실패하면 사용자가 할 수 있는 게 없어서. 실패 횟수 미확정. exit-button이 check-failed에서도 보이는지 미확정. check-failed 자동 전이 미확정. retry-exhausted 자동 전이 미확정"
  - id: empty
    status: closed
    note: "빈 상태 해당 없음: 보여 줄 목록이나 데이터가 없음. 부분 성공(둘 중 하나만 성공) 처리 미확정"
  - id: permission
    status: na
    note: "이 화면에서 권한을 요청하지 않음"
  - id: dark-mode
    status: na
    note: "라이트·다크 구분 없이 같은 로고 화면"
  - id: size-orientation-font
    status: undecided
    note: "작은 화면·가로 방향 배치 미확정. 버튼 문구 최대 글자 수 미확정. 폰트 확대 시 넘침 처리 미확정"
  - id: a11y
    status: undecided
    note: "로고 스크린 리더 문구 미확정. 동작 줄이기 설정 시 로띠 처리 미확정. 실패 시 포커스 순서 미확정"
  - id: back-reentry
    status: closed
    note: "뒤로 가기 → 앱 종료(이유 미확정). 종료 후 재실행 시 동작 미확정"
  - id: transition-stack
    status: closed
    note: "다음 화면 두 곳 모두 replace. 스택에 남기지 않음. 이유: 다음 화면에서 뒤로 가기로 스플래시에 돌아오지 않게 하려고"
  - id: deeplink-push
    status: undecided
    note: "푸시·딥링크로 열 때 스플래시를 거치는지 미확정"
  - id: copy-i18n
    status: undecided
    note: "버튼 문구 미확정. 다국어 제공 여부 미확정"
  - id: interruption
    status: undecided
    note: "백그라운드 복귀 시 동작 미확정. 확인 취소 가능 여부 미확정"
  - id: input-during-loading
    status: undecided
    note: "기본 상태에서 누를 수 있는 요소가 있는지 미확정"
  - id: keyboard
    status: na
    note: "입력 칸이 없음"
asked: 이 초안을 v0.0.1로 raw/에 저장할까요?
registered: [A-001, A-002, H-001]
```

## diff

`screen-spec diff A-001 --from v0.0.2 --to v0.1.0` 출력(`이유 없는 변경` 참고 줄 없음):

```
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.json
생성	build/screens/sample/A-001_스플래시/A-001-비교-v0.0.2-v0.1.0.diff.html
```

`A-001-비교-v0.0.2-v0.1.0.diff.json` 요약: 추가 1, 삭제 0, 변경 1, 이동 0, 이유 없는 변경 0.

| 구분 | ID | 변경 | 이유(개정 이력) | 이유 없음 |
| --- | --- | --- | --- | --- |
| elements | `status-message` | added | `+status-message` 추가: 실패나 오프라인일 때 무엇이 잘못됐는지 알리는 한 줄 문구를 재시도 버튼 위에 둠(왜 실패했는지 알아야 다시 시도할지 정할 수 있어서) | False |
| elements | `retry-button` | changed | `~retry-button` 변경: 문구를 "다시 시도"로 정함(문구를 더 짧고 자연스럽게 하려고). 상태 메시지 아래로 옮김(메시지를 읽은 뒤 누르게 하려고) | False |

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
