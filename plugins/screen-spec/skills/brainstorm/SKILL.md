---
name: brainstorm
description: Use when the user wants to plan a new screen or revise an existing screen spec, or to continue an unfinished plan. Keywords - 화면 기획, 브레인스토밍, 개정, 기획 이어서, 새 화면, 화면 추가.
---

# 화면 브레인스토밍

화면 하나를 체크리스트로 물어 기획 문서와 화면 모델 한 쌍을 만들고, 승인되면 `screen-spec save`로 `raw/`에 저장한다. 규칙의 본문은 아래 문서에 있다. 이 문서는 그것을 어떤 순서로 쓰는지만 적는다.

## 시작하기 전에

규칙은 이 문서에 다시 적지 않는다. 아래를 먼저 읽는다.

1. `${CLAUDE_PLUGIN_ROOT}/docs/storage-rules.md`: 저장 규칙. 화면 ID는 `storage-rules.md` "화면 ID 등록부", 초안과 진행 기록은 `storage-rules.md` "진행 기록", 버전은 `storage-rules.md` "5. 버전", 기획 문서 양식은 `storage-rules.md` "8. 기획 문서 양식"을 따른다.
2. `${CLAUDE_PLUGIN_ROOT}/docs/screen-model.md`: 화면 모델 형식.
3. `${CLAUDE_PLUGIN_ROOT}/docs/checklist.yaml`: 플러그인 체크리스트. 질문 범주의 정본이다.
4. `${CLAUDE_PLUGIN_ROOT}/docs/install.md`: 명령의 계약. `install.md` "초안 검사와 버전 계산 (draft)"와 `install.md` "저장 (save)"를 읽는다.

## 명령

플러그인의 `screen-spec` 명령을 쓴다. 플러그인이 켜져 있으면 PATH에 있다. 없으면 아래 경로로 실행한다.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/bin/screen-spec" <하위 명령>
```

명령 출력은 한 줄에 하나이고 칸은 탭으로 나뉜다. `오류` 줄은 고치려 하기 전에 사용자에게 그대로 보여 준다.

## 위키가 초기화되지 않았을 때

새 기획과 개정의 1단계에서 `screen-spec lint`를 먼저 실행한다. 출력에 WK-00이 있으면 위키가 초기화되지 않은 저장소다. 작업하지 않는다. `/screen-spec:init`을 안내하고 멈춘다.

## 체크리스트

질문 범주는 플러그인 `checklist.yaml`의 범주를 파일 순서대로, 이어서 대상 저장소의 `screen-spec.checklist.local.yaml`의 범주를 더한다. `retired: true` 범주는 새로 묻지 않는다.

로컬 파일은 쓰기 전에 검사한다. 하나라도 틀리면 로컬 범주 전체를 빼고, 로컬 범주 없이 진행한다고 틀린 곳과 함께 사용자에게 알린다.

- 최상위가 `checklist_version: 1`과 `categories` 목록이다.
- 범주 키는 `id`, `name`, `hints`, `record`가 필수이고 `retired`만 선택이다.
- `id`는 `^local-[a-z][a-z0-9-]*$`이고 플러그인 범주와 로컬 범주 안에서 겹치지 않는다.
- `hints`와 `record`는 빈 문자열이 없는 비어 있지 않은 목록이다.
- `retired`는 `true`만 쓴다.

## 질문하는 법

- 한 번에 질문 하나만 한다. 선택지를 보여 줘도 한 메시지에서 묻는 것은 하나다.
- `hints`는 실마리다. 문장은 화면에 맞게 만든다.
- 답이 대충이면 그 범주를 파고든다.
- 해당 없는 범주는 이유를 받아 `na`로 닫는다. 사용자가 정하지 못하면 `undecided`로 닫고 기획 문서 미확정 사항에 적는다.

## 새 기획

1. **이어서 할지 본다.** 먼저 `screen-spec lint`를 실행해 WK-00이 있는지 본다("위키가 초기화되지 않았을 때"). 사용자가 화면을 말했으면 그 화면 폴더 `drafts/<앱>/<화면ID>_<화면이름>/`에 `progress.yaml`이 있는지 본다. 화면을 말하지 않았으면("기획 이어서") `drafts/<앱>/*/progress.yaml`을 찾아 목록을 보여 주고 어느 것을 이을지 한 번에 묻는다. 있으면 재개한다. `asked`의 물음부터 이어 간다. `mode: new`와 `mode: revise` 모두 같다. 이을 것이 없으면 새로 시작한다. 모르는 `progress_version`이면 덮어쓰지 않고 멈춰서 사용자에게 알린다. 재개할 때 지금 체크리스트에 없는 ID 항목은 지우지 않고 남기고 사용자에게 알린다.
2. **입력을 받는다.** 이름, 동작, 진입, 다음 화면에서 빠진 것을 하나씩 묻는다.
3. **등록한다.** 이 화면과 진입·다음 화면 중 등록부에 없는 것을 작업 트리의 `screen-ids.yaml`에 등록한다. 새 번호는 접두사별 가장 큰 번호 + 1이다. 바뀐 줄을 사용자에게 보여 주고, 더한 ID를 `progress.yaml`의 `registered`에 적는다. 화면 ID와 이름이 정해졌으므로 이때 화면 폴더에 `progress.yaml`을 만든다. `mode: new`로, 질문 대상 범주를 모두 `open`으로, 받은 입력을 `input`에, 더한 ID를 `registered`에 적는다.
4. **이웃을 읽는다.** 진입·다음 화면의 현행 판본(`wiki/sources/`의 `status: current`)을 읽는다.
5. **초안을 쓴다.** 체크리스트 범주를 순서대로 묻는다. 초안은 `drafts/<앱>/<화면ID>_<화면이름>/`에 `storage-rules.md` "8. 기획 문서 양식"대로 쓴 문서와 `screen-model.md`대로 쓴 모델 한 쌍이다. 초안 파일명의 버전은 `raw/`에 없는 임시 버전으로 시작한다. 새 화면은 `v0.0.1`, 개정은 부모 버전의 다음 패치 버전이다. 부모 파일 이름을 그대로 복사하지 않는다(`save`가 이미 `raw/`에 있는 이름을 거부한다). 6의 `draft bump`가 이 버전을 바로잡는다. 모델의 `schema_version: "0.2"`를 지킨다. 답마다 초안과 `progress.yaml`을 함께 갱신한다. 범주의 결과가 들어갈 자리는 `checklist.yaml`의 `record`다.
6. **검사한다.** `open`이 하나도 없으면 `screen-spec draft bump <초안 폴더>`를 실행한다. 파일명, 문서 프론트매터의 `version`, 모델의 `version`, 개정 이력 마지막 행의 `바뀐 ID`를 bump 값으로 맞춘다. 파일명이 바뀌면 파일 이름도 바꾼다. 그다음 `screen-spec draft check <초안 폴더>`를 실행한다. `오류`면 고쳐서 다시 검사한다. 판단이 필요한 오류면 사용자에게 묻는다. `경고`는 보여 주되 경고는 저장을 막지 않는다.
7. **승인을 받는다.** `screen-spec save <초안 폴더> --check`로 `생성 예정` 두 줄을 확인한다. `오류` 줄이 나오면 사용자에게 보여 주고 초안을 고친 뒤 6으로 돌아간다. 통과하면 문서와 모델을 사용자에게 보여 주고 승인을 묻는다. 거절하면 무엇을 고칠지 묻고 5로 돌아간다. 승인 전에는 `--check` 없이 `save`를 실행하지 않는다.
8. **저장한다.** 승인되면 `screen-spec save <초안 폴더>`를 실행한다. 종료 1이고 `오류` 줄이 `raw/에는 저장됐다`를 담고 있으면 저장은 끝난 것이다. 같은 초안으로 `save`를 다시 부르지 않는다. 남은 초안 파일은 사용자가 직접 지우도록 안내하고 9로 이어 간다. 그 밖의 `오류`는 종류에 따라 나눈다.
   - `정리되지 않았다`(부모가 정리되지 않음): ingest 스킬로 부모를 정리한 뒤 7부터 다시 한다.
   - 저장 위치 상위 폴더가 심볼릭 링크이거나 폴더가 아님, `쓰지 못했다`, `되돌리지 못했다`, `읽지 못했다`(파일 시스템 문제): 초안을 고쳐서 풀리지 않는다. 오류 줄을 사용자에게 보고하고 멈춘다.
   - 나머지(초안 검사 오류, `draft bump`와 다름, `이미 있다`): 초안을 고친 뒤 6부터 다시 한다.
9. **정리한다.** ingest 스킬(`/screen-spec:ingest`)의 절차로 새 기획 문서를 정리한다. 이어서 `screen-spec render`, `screen-spec map`, `screen-spec lint`를 이 순서로 실행한다.
10. **이웃을 제안한다.** 마지막 `screen-spec lint`가 낸 SM-02 중 이 화면이 관련된 줄마다 상대 화면에 대해 개정할지 묻는다. 수락하면 그 화면의 개정을 시작한다. 자동으로 개정하지 않는다.

## 기획을 버릴 때

사용자가 기획을 그만두면 `registered`의 ID 중 `git show HEAD:screen-ids.yaml`에 없는 것만 등록부에서 되돌린다. HEAD에 등록부가 없으면(커밋이 없는 저장소 포함) `registered` 전부가 대상이다. 커밋된 ID는 지우지 않는다. 되돌릴 ID를 보여 주고 확인받는다. 확인되면 작업 트리 `screen-ids.yaml`에서 그 ID를 지우고(바뀐 줄은 `git diff screen-ids.yaml`로 보여 줄 수 있다) 초안 폴더를 `rm -r drafts/<앱>/<화면ID>_<화면이름>`으로 지운다.

## 개정

1. 먼저 `screen-spec lint`를 실행해 WK-00이 있는지 본다("위키가 초기화되지 않았을 때"). 이어서 "새 기획" 1의 재개 확인을 한다. 그 화면의 `progress.yaml`이 있으면 개정을 새로 시작하지 않고 그것을 잇는다. 부모는 화면 폴더 `raw/<앱>/<화면ID>_<화면이름>/`에서 가장 큰 버전이다. 부모의 `wiki/sources/<stem>.md`가 없으면 ingest 스킬로 정리부터 한다.
2. 부모(가장 큰 버전)의 기획 문서와 모델을 읽는다. 사용자에게 무엇을 바꾸려는지 묻는다. 바뀌는 부분이 닿는 범주만 `open`으로 연다. 초안은 부모 내용을 복사하되 파일명 버전은 부모의 다음 패치 버전으로 시작한다.
3. 나머지 범주는 부모 기획 문서에서 `checklist.yaml`의 `record` 위치에 적힌 결정을 읽어 `closed`, `na`, `undecided`로 옮겨 적는다. 부모 문서에서 결정을 찾을 수 없는 범주는 `open`으로 연다. 부모 뒤에 생긴 범주도 같다.
4. 개정으로 진입이나 다음 화면이 새로 생겼고 그 화면이 등록부에 없으면 "새 기획" 3처럼 등록하고 `registered`에 적는다.
5. 개정 이력은 부모 문서의 행을 옮기고 새 행을 더한다. `내용` 칸에 무엇을 왜 바꿨는지 적는다.
6. `progress.yaml`은 `mode: revise`, `parent: <부모 버전>`으로 적는다.
7. 이어서 "새 기획"의 5~10을 따른다. 버전과 `바뀐 ID`는 `draft bump`가 정한다.

## 지키는 것

- `raw/`는 직접 쓰지 않는다. `screen-spec save`만 쓴다.
- `drafts/`와 `progress.yaml`은 lint 대상이 아니다.
- WK-01(민감 패턴)은 ingest와 같이 고치지 않는다. 파일과 줄을 사용자에게 보고하고 처리 방법을 확인받는다. 처리 전에는 커밋하지 않는다.
