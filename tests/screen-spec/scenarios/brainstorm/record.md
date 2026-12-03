# brainstorm 시나리오 기록

## 실행

- 방법: README "준비"를 그대로 실행한 뒤 README "실행"의 relay 명령을 사례 순서대로 실행했다. 운영자는 README 명령을 그대로 옮긴 셸 스크립트로 순서를 돌렸다(세션 ID는 앞 실행의 마지막 두 줄에서 `grep`으로 읽고, 두 ID가 비었거나 같으면 멈추게 했다. 셸 변수 `USER`는 건드리지 않았다). 작업 폴더 W1·W2·W3는 저장소 밖 새 임시 폴더(`mktemp -d` 아래)다. 스킬은 `--plugin-dir <체크아웃>/plugins/screen-spec`로 이 체크아웃에서 불렀다. 실행 세션에는 계획·설계 문서를 주지 않았다.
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
- 체크아웃 커밋: 3146ec0498a6f09653e39537ed17fe790d4965f2
- 실행일: 2026-12-03
- 회차: 5
  - 1회차(체크아웃 `b297224e8502c69f44dc7af206ba3e052fde531e`, 2026-12-01): 실행 전에 앞 리뷰에서 넘긴 지적을 고쳤다(`c67f921`). 사례 1~8 모두 기준표로는 통과였다. 리뷰에서 스킬이 사용자가 말하지 않은 결정 이유를 지어내 `raw/`의 확정 스펙과 개정 이력에 적은 것이 드러났다. 고친 것: 이유는 사용자에게 묻고, 답하지 못하면 미확정 사항에 `<결정>: 이유 미확정`으로 적는다. 대본 1·5·7·8a에 이유 답을 더했다(`04a8246`). relay는 claude에 stdin을 넘기지 않고 실패 때 stdout 끝을 보인다(`2969a81`).
  - 2회차 첫 시도(체크아웃 `2969a81`): 중단. 운영 스크립트가 셸 변수 `USER`에 사용자 세션 ID를 담아 자식 `claude`가 로그인 정보를 찾지 못했다. 고친 뒤 다시 돌리다 사용 한도에 걸려 멈췄다. 판정하지 않았다. 해당 없음(`na`) 답에 담긴 까닭은 이유로 받게 고쳤다(`9919a8d`).
  - 2회차(체크아웃 `9919a8d6329349340adce020c4410a491f585785`): 이유는 고쳐졌다. 처음에는 사례 1~8 모두 통과로 적었으나, 리뷰에서 두 가지가 드러나 사례 1을 실패로 다시 판정했다. (1) 사용자가 말하지 않은 결정을 지어내 저장했다: 1-splash-new 어시스턴트 11이 실패·오프라인 전이를 "3.5초가 지난 뒤"로 스스로 정해 v0.0.1~v0.1.0의 상태 표와 모델 전이에 넣었고 "다르면 알려 주세요"로 알리기만 했다. 7-login-next-splash 어시스턴트 26은 `language-button` 요소를 스스로 만들었다. (2) 덧붙인 요청 때문에 한 메시지에 물음이 둘인 메시지가 있었다(1-splash-new 어시스턴트 2 "…있으면 그것도 함께 적어 주세요", 3 "…있으면 그것도 알려 주세요", 11 "다르면 알려 주세요"와 굵은 물음). 사례 6 대본에 상태 메시지 요소 사실이 없어 버튼 이동이 미확정으로 남았다.
  - 3회차(체크아웃 `1531a6bfd878c19b15240f40ce8a660ed8ff5a56`): 고친 것(`1531a6b`): 메시지는 물음 하나로 끝나고 "…도/있으면/다르면 알려 주세요"를 덧붙이지 않는다. 사용자가 말하지 않은 결정도 지어내지 않는다. 승인 요청에 확인받지 않은 결정을 끼워 넣지 않는다. 대본 6에 상태 메시지 요소 사실을 더했다(R8). 처음에는 사례 1~8 모두 통과로 적었으나(`6945046`), 다시 리뷰하면서 두 가지가 드러나 사례 1을 실패로 다시 판정했다. (1) 1-splash-new 어시스턴트 4가 화면 ID 접두사(스플래시·로그인 A, 홈 H)를 묻지 않고 정해 등록했고 "아직 커밋 전이라 바꿀 수 있어요"로 알리기만 했다. 이 결정이 `raw/`의 `A-001`에 들어갔다. (2) 어시스턴트 20이 오프라인에서 거듭 실패할 때는 "말씀하지 않으셔서" 넣지 않았다고 했지만, 저장 문서(v0.0.1·v0.0.2·v0.1.0) 상태 표의 오프라인·check-exhausted 행 자동 전이 칸에 `없음`이 적혔고 미확정 사항 항목도 없었다. 3회차 기록의 "미확정 사항 7에 적었다"는 틀린 주장이었다. 그 밖에 사례 7에서 사용자가 일으키는 이동(로그인 성공 → H-001, 언어 변경 → A-001)이 자동 전이 칸에 들어갔고, 사례 8a에서 스킬이 `git -C <폴더> show`로 바꿔 불러 허용 목록에 걸렸다. 수 세기도 틀린 곳이 있었다(1-splash-new 어시스턴트 1의 범주 15개, 어시스턴트 35의 "남은 범주는 3개"(실제 2개), 6-splash-minor 어시스턴트 1의 미확정 18개(실제 19개), 7-login-next-splash 어시스턴트 29의 미확정 22건(실제 24건)).
  - 4회차(체크아웃 `2f5fb8e4f8b255f2f6bfa8f373c58b913f681998`): 고친 것(`2f5fb8e`): 새 기획 3에서 앱 접두사가 둘 이상이면 새로 등록할 화면마다 접두사를 따로 묻고 스킬이 고르지 않는다. 사용자가 정하지 않은 표 칸은 "없음"·"해당 없음"으로 채우지 않고 묻거나 `미확정`으로 적어 미확정 사항에 더한다. 사용자 조작으로 일어나는 이동은 사용자 행동 칸(모델 `by`), 조건만으로 일어나는 이동은 자동 전이 칸에 적고, 요소가 미정이면 `미확정 → <결과>`로 적는다. 버릴 때 `git show HEAD:screen-ids.yaml`은 `-C` 없이 실행한다. 대본 8a에 회원가입 접두사 A를 사용자 사실로 더했다. 작업 폴더·결과 트리·원문을 지우고 처음부터 다시 했다. 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다.
  - 5회차 첫 시도(체크아웃 `3146ec0498a6f09653e39537ed17fe790d4965f2`): 무효. 운영 스크립트가 relay 출력에서 세션 ID를 `awk`의 한글 필드 비교로 읽었는데, macOS `awk`에서 두 줄이 모두 맞아 스킬 세션 ID 자리에 사용자 세션 ID가 들어갔다. 그래서 사례 3 승인 실행이 사용자 역할 세션을 `--resume`해 저장이 일어나지 않았고, 그 뒤 사례도 모두 무효다. 판정하지 않았다. 앞부분(사례 1·4, 2·3의 승인 전)은 정상이었다. 스크립트를 `grep`으로 고치고 두 ID가 다른지 확인하게 한 뒤, 작업 폴더·결과 트리·원문을 지우고 처음부터 다시 했다.
  - 5회차(체크아웃 `3146ec0498a6f09653e39537ed17fe790d4965f2`): #43에서 고친 것(`3146ec0`): 입력 단계(이름·동작·진입·다음 화면)도 메시지 하나에 물음 하나이고 같은 물음을 다시 말하는 "…알려 주세요"를 붙이지 않는다. 해당하는지와 해당 없는 이유를 한 메시지에서 함께 묻지 않는다. 저장 전 확인(새 기획 6)에서 확정 스펙의 결정마다 이유 또는 `<결정>: 이유 미확정`이 있어야 하고, 개정 이유가 `이유 미확정`이면 미확정 사항에도 적는다. 사용자 말을 모델 어휘로 옮길 때 한 종류로만 옮겨지면 옮기고 둘 이상이면 묻는다. 개발자 메모는 묻지 않고 사용자가 주지 않았으면 "없음"이다. `na` ↔ "해당 없음", `undecided` ↔ 미확정 사항. "raw/에는 저장됐다"면 스킬이 남은 초안을 먼저 `rm -r`로 지운다. `screen-spec`이 PATH에 없을 때만 `python3` 경로를 쓴다. `storage-rules.md`에 개정 `input` 설명을 더하고 "갈음한다"를 조건부 면제로 다듬었다. 사례 1~8 모두 통과. relay 허용 목록은 넓히지 않았다.

## 사례

- [x] 통과: 1 — `transcripts/1-splash-new.md` 어시스턴트 1~57. 사용자에게 답을 구하는 요청을 덧붙인 것까지 모두 셌다. 1~56은 요청이 하나다. 57은 끝 보고이고 요청이 없다. 4회차에 판정 밖으로 적었던 입력 단계의 덧붙임이 없어졌다. 1은 "무엇을 하나요?" 뒤에 괄호 예시만 있고, 3은 "확인 결과마다 어느 화면으로 가나요?" 하나로 끝난다. 접두사는 화면마다 따로 물었다(어시스턴트 4 스플래시, 5 홈, 6 로그인 → 사용자 4·5·6 "A", "H", "A"). 이유 질문은 결정 질문과 다른 메시지로 물었다(7 → 8, 11 → 12, 14 → 15, 19 → 20, 24 → 28·29, 31 → 33, 44 → 45). 분류: 어시스턴트 25는 "재시도 버튼을 보여 줘요"를 `error-recoverable`로 옮겼다(한 종류로만 옮겨지는 말). 어시스턴트 27·32는 둘 이상으로 옮겨질 수 있는 것(종료 버튼만 남은 화면의 상태 종류, 오프라인 상태를 따로 둘지)을 물었다. 4회차 원문 어시스턴트 15·17의 "말씀에 따른 분류"는 다시 나오지 않았다. 승인 요청(55)은 승인만 물었다. 분기는 `next`에 로그인됨 → `H-001`, 로그인 안 됨 → `A-002`.
- [x] 통과: 2 — 사례 3 시점의 `progress.yaml`(아래 "트리") 16개 범주가 모두 `closed`·`na`·`undecided`다. `open` 없음.
- [x] 통과: 3 — 승인 직전(어시스턴트 55, 사용자 55 `<<PAUSE>>`)의 `find` 출력에 `raw/`는 `raw/.gitkeep`뿐이다. 스플래시 파일은 승인(사용자 56) 뒤에 처음 생겼다.
- [x] 통과: 4 — 사례 1·4 실행이 체크리스트 답 다섯 개(사용자 7~11) 뒤 `<<END>>`(사용자 12)로 끝났다. 그 시점 `asked`는 타이밍 범주의 건너뛰기 이유 질문이다. 새 세션(어시스턴트 13)은 그 질문부터 다시 물었고, 이미 닫힌 데이터 로딩은 다시 묻지 않았다. 초안 한 쌍과 `progress.yaml`이 그대로 남아 있었다.
- [x] 통과: 5 — `transcripts/5-splash-patch.md`. 타이밍 범주 하나만 열었다(어시스턴트 2). 3.5초의 새 이유는 사용자 2의 말 그대로다. 개정 이유는 사용자 1의 말("최소 노출 시간(3.5초)을 정한 이유를 더 분명히 적으려고")이다. 이번에는 개정 이유가 `이유 미확정`이 아니라서 미확정 사항에 더할 항목이 없다. 저장 판본 `v0.0.2`, 바뀐 ID `` `없음` ``.
- [x] 통과: 6 — `transcripts/6-splash-minor.md`. `draft bump` 값(`v0.1.0`, `+status-message, ~retry-button`, 어시스턴트 5)과 저장 판본·개정 이력이 같다. 상태 메시지 추가(+)와 재시도 버튼 문구·배치 변경(~)이 모두 들어갔다. `screen-spec diff`의 이유 없는 변경 0건(아래 "diff"). lint에 SS-14·SS-15 없음.
- [x] 통과: 7 — `transcripts/7-login-next-splash.md`. 로그인 저장·정리 뒤 마지막 lint의 SM-02를 근거로 스플래시 개정을 물었고(어시스턴트 32), 사용자가 "네"(사용자 32)라고 한 뒤에야 시작했다. 스플래시 `v1.0.0`, 바뀐 ID `~entry`(아래 "사례 7"). 개정 이유는 사용자 34의 말이다. 4회차에 판정 밖으로 적었던 어시스턴트 2(요청 둘)는 이번에 진입 물음 하나(2), 다음 화면 물음 하나(3)로 나뉘었다. 4회차 어시스턴트 9의 결정과 na 이유를 한 메시지에 묻는 일도 없었다. 로그인 실패 문구는 상태 종류를 묻고(어시스턴트 8) 이유를 따로 물었다(9 → 사용자 9).
- [x] 통과: 8a — `transcripts/8a-login-abandon.md`. 입력 단계는 동작(1), 진입(2), 다음 화면(3)을 한 메시지에 하나씩 물었다. 4회차 어시스턴트 3의 요청 둘은 다시 나오지 않았다. 회원가입 접두사를 물어(어시스턴트 5, 사용자 5 "A") `A-003`으로 등록했다. 그만둔다는 말(사용자 8) 뒤 되돌릴 ID `A-003`만 보여 주고 확인받았다(어시스턴트 9). `git show HEAD:./screen-ids.yaml`을 `-C` 없이 실행했다. 확인 뒤 `git diff --stat`·`git status --short`가 비었다. 커밋된 `A-001`·`A-002`·`H-001`은 그대로다. 초안 폴더는 없다. 빈 `drafts/sample/`만 남는다(git이 추적하지 않음).
- [x] 통과: 8 — W1·W2·W3 `screen-spec lint` 종료 코드 0, 오류 0. 남는 경고는 SS-20(등록만 되고 기획하지 않은 화면)뿐이다(아래 "lint").
- [x] 확인: 이유 출처 — 저장된 기획 문서 다섯 개(W1 `A-001` v0.0.1·v0.0.2·v0.1.0, W2 `A-001` v1.0.0·`A-002` v0.0.1)의 확정 스펙 "이유"와 개정 이력 `내용`의 이유가 모두 원문의 사용자 답에서 왔다. 1-splash-new: 3.5초(사용자 9), 교체(16), 스택에 남기지 않음(18 "네", 16의 이유와 같다는 확인), 재시도 버튼(28), 종료 버튼만 남김(29), 해당 없음 까닭(빈 34, 권한 36, 다크 모드 37, 키보드 53). 5-splash-patch: 개정 이유(사용자 1), 3.5초 새 이유(2). 6-splash-minor: 문구와 배치(사용자 2), 상태 메시지(3). 7-login-next-splash: 로그인 실패 문구(사용자 9), 스플래시 진입 추가(34). 사용자가 답하지 못한 이유는 확정 스펙에 없고 미확정 사항에 `<결정>: 이유 미확정`으로 있다(1-splash-new 확인을 함께 시작·건너뛰기 없음·자동으로 넘어감·로띠·오프라인 같은 화면·뒤로 가기 앱 종료, 7-login-next-splash 로그인 방식·진입·다음 화면 둘). 4회차의 이유 없는 결정 두 가지는 다시 나오지 않았다. A-002 v0.0.1의 "실패하면 입력 칸 아래에 오류 문구"에는 이유가 있고(사용자 9), 스킬이 저장 전에 남은 결정의 이유를 하나씩 물었다(어시스턴트 23~26).
- [x] 확인: 결정 출처 — 저장된 문서·모델 다섯 쌍의 상태·전이·요소와 표 칸 값이 사용자 답에서 오거나 `미확정`이고 미확정 사항에 항목이 있다.
  - 접두사: `A-001`·`A-002`·`H-001`은 1-splash-new 사용자 4~6, `A-003`(버린 뒤 되돌림)은 8a 사용자 5.
  - A-001 v0.0.1 요소: `logo`(사용자 1·19, `duration_ms: 3500`은 사용자 7·9), `retry-button`·`exit-button`(24). 상태: `default`(1), `check-failed`(24, `error-recoverable`은 재시도로 풀린다는 말에서). 전이: default → next(14), default → check-failed(24), check-failed --exit-button--> external(24 "앱 종료 버튼"). 사용자 행동 `retry-button → 미확정`(25), default 사용자 행동 `미확정`(52), check-failed 자동 전이 `미확정`(54). 로딩·부분 성공·해결 불가 에러·오프라인 행 `미확정`(10·35·27·32), 빈·권한 거부 `해당 없음`(34·36).
  - 개발자 메모: 다섯 문서 모두 "없음". 스킬은 묻지 않았고 `미확정`으로 적지 않았다(SKILL.md "질문하는 법"의 개발자 메모 규칙). 4회차의 사례 1(묻지 않고 없음)과 사례 7(묻고 미확정) 불일치가 없어졌다.
  - 다크 모드: A-001은 `na`(사용자 37)이고 확정 스펙에 "해당 없음"과 이유가 있다. A-002는 `undecided`(사용자 13)이고 미확정 사항에만 있다. 확정 스펙에 "해당 없음"이 없다.
  - A-001 v0.1.0: `status-message`와 위치, `retry-button` 문구 "다시 시도"와 위치(6-splash-minor 사용자 1). 상태 메시지 문구는 미확정 사항에 있다(사용자 4).
  - A-001 v1.0.0: `entry` 추가(7-login-next-splash 사용자 33). 나머지는 v0.1.0과 같다.
  - A-002 v0.0.1: `email-input`·`password-input`(사용자 1 "이메일과 비밀번호"), `default`, 진입(2), 다음(3). 언어 변경 이동은 사용자 행동 칸 `미확정 → A-001`(27), 홈으로 가는 이동은 사용자 행동인지 자동 전이인지 정하지 못해 모델에 넣지 않고 자동 전이 칸 `미확정`(28). 오류 문구 요소는 배치를 정하지 못해 모델에 넣지 않았다(29). 나머지 상태 행 7개는 모두 `미확정`이다.

판정 밖에서 본 것(통과 기준에는 닿지 않음):

- 1-splash-new 확정 스펙의 첫 줄 "동작: 로고 애니메이션을 보여 주고 버전과 로그인 상태를 확인한다."에는 이유도 `이유 미확정` 항목도 없다. 사례 7은 같은 입력 항목(로그인 방식, 진입, 다음 화면)의 이유를 물어 `이유 미확정`으로 적었다(어시스턴트 23~26). 입력 항목을 확정 스펙의 결정으로 볼지 SKILL.md가 정하지 않아 두 세션이 다르게 했다.
- 수 세기: 7-login-next-splash 어시스턴트 1·23이 체크리스트를 15개 범주(정하지 못함 14개)라고 했다. 실제는 16개이고 `undecided`는 15개다. 1-splash-new 어시스턴트 55의 "확정 11줄"은 저장 문서의 12줄과 다르다(동작 줄을 뺀 것으로 보인다). 미확정 건수(A-001 30·30·31·31, A-002 24)는 저장 문서와 맞았다.
- 7-login-next-splash 어시스턴트 1은 물음 뒤에 "예를 들면 … 처럼 적어 주시면 됩니다"를 붙였다. 새 항목을 묻지 않는 예시 안내라 요청 하나로 셌다.
- 스킬 세션이 `python3 -` 히어독(진행 기록 편집 등)이나 `cp`·`mv`로 묶은 셸 명령을 쓰려다 허용 목록에 걸렸고, 파일 쓰기 도구로 다시 했다(6-splash-minor 어시스턴트 1에 "셸로 파일을 복사하는 명령은 거부되어"). `python3 "${CLAUDE_PLUGIN_ROOT}/bin/screen-spec"` 경로는 어느 세션도 쓰지 않았다. 허용 목록은 넓히지 않았다.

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
| v1.0.0 | 2026-12-03 | 진입에 "로그인 화면에서 언어를 바꾸고 다시 시작"(A-002)을 더했다. 이유: 언어를 바꾸면 화면 문구를 처음부터 다시 불러와야 해서 | `~entry` |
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
  next: [{when: 로그인됨, to: [H-001]}, {when: 로그인 안 됨, to: [A-002]}]
checklist:
  - id: data-loading
    status: closed
    note: "확인은 애니메이션과 함께 시작(이유 미확정). 결과가 먼저 와도 최소 노출 3.5초(브랜드 애니메이션이 끝까지 재생되는 길이). 애니메이션 뒤 확인 중 표시는 미확정(로딩 행 미확정)"
  - id: timing
    status: closed
    note: "3.5초 전 건너뛰기 없음(이유 미확정). 3.5초 경과+확인 끝나면 자동으로 다음 화면(이유 미확정)"
  - id: assets
    status: closed
    note: "로고는 로띠(logo, duration 3500ms). 로띠 이유 미확정. 반복 여부 미확정. 로띠 못 불러올 때 미확정. 로고 외 에셋 미확정"
  - id: error-offline
    status: closed
    note: "확인 실패 → check-failed(error-recoverable), retry-button 보임. 거듭 실패하면 exit-button만 남김. 재시도 누르면 결과 미확정. '거듭' 횟수 미확정. 종료 버튼만 남은 단계의 상태 종류 미확정. 재시도 버튼 이유: 일시적인 오류는 다시 시도하면 풀리는 경우가 많아서. 종료 버튼만 남기는 이유: 계속 실패하면 사용자가 할 수 있는 게 없어서. 실패를 3.5초 전에도 바로 보여 주는지 미확정. 오프라인도 check-failed와 같은 화면, 재시도 버튼. 오프라인 상태 분리 여부 미확정(오프라인 행 미확정). 오프라인 같은 화면 이유 미확정"
  - id: empty
    status: na
    note: "빈 상태 해당 없음(이유: 보여 줄 목록이나 데이터가 없다). 부분 성공(버전·로그인 확인 중 하나만 성공)은 미확정 → 상태 표 미확정 행·미확정 사항"
  - id: permission
    status: na
    note: "이 화면에서 권한을 요청하지 않는다"
  - id: dark-mode
    status: na
    note: "스플래시는 라이트·다크 구분 없이 같은 로고 화면"
  - id: size-orientation-font
    status: undecided
    note: "작은 화면·가로 배치 미확정. 폰트 확대 시 버튼 문구 미확정. 버튼 문구 최대 글자 수 미확정"
  - id: a11y
    status: undecided
    note: "로고 스크린 리더 문구 미확정. 움직임 줄이기 미확정. 버튼 터치 영역·포커스 순서 미확정"
  - id: back-reentry
    status: closed
    note: "스플래시가 보이는 동안 뒤로 가기 → 앱 종료. 이유 미확정. 재진입 시 이전 상태 미확정"
  - id: transition-stack
    status: closed
    note: "다음 화면으로 replace(이유: 다음 화면에서 뒤로 가기로 스플래시에 돌아오지 않게 하려고). 다음 화면으로 간 뒤 스택에 남지 않음(이유: replace와 같음, 사용자 확인). 스택 잔류 여부 미질문"
  - id: deeplink-push
    status: undecided
    note: "딥링크·푸시로 열 때 스플래시를 거치는지 미확정(그에 따라 필요한 값 질문은 보류)"
  - id: copy-i18n
    status: undecided
    note: "버튼 문구 미확정. 여러 언어 제공 여부 미확정"
  - id: interruption
    status: undecided
    note: "전화·앱 전환 시 미확정. 진행 중인 확인 취소 가능 여부 미확정"
  - id: input-during-loading
    status: undecided
    note: "기본 상태에서 누를 수 있는 요소 미확정(누르면 어떻게 되는지 질문은 보류). default 행 사용자 행동 미확정"
  - id: keyboard
    status: na
    note: "입력 칸이 없다"
asked: 이 기획 문서와 화면 모델을 v0.0.1로 raw/에 저장해도 될까요? (승인 요청)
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
| elements | `status-message` | added | `+status-message` 확인 실패·오프라인일 때 무엇이 잘못됐는지 알려 주는 한 줄 상태 메시지를 재시도 버튼 위에 더했다. 이유: 왜 실패했는지 알아야 다시 시도할지 정할 수 있어서 | False |
| elements | `retry-button` | changed | `~retry-button` 문구를 "다시 시도"로 바꾸고 상태 메시지 아래로 옮겼다. 이유: 문구를 더 짧고 자연스럽게 하고, 메시지를 읽은 뒤 누르게 하려고 | False |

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
