# #37 코드 지적 정리 설계 (짧은 설계)

## 의도

#36(#8 PR 1)과 #38(#8 PR 2)에서 넘긴 파이썬 코드 지적을 #3 끝에서 끝 점검 전에 정리한다. 스킬 문구·시나리오 지적은 #40에서 따로 다룬다(판정 방법이 다르다).

## 목표와 범위 밖

- 목표: 지적 9개를 아래 판단대로 고치거나 닫는다.
- 범위 밖: `SKILL.md`, `storage-rules.md`, 시나리오 테스트(#40).
- 실패로 보는 것: 기존 테스트를 고쳐야 통과하는 변경, SS-14·SS-15 결과 변화, `renderer-versions.txt`·`map-versions.txt`가 고정한 원본(`model/diff.py` 등)의 변경.

## 항목별 판단

### 구조 정리 (동작 불변)

1. **상수 중복 — 고친다.** `FLOW`·`SHAPE`·`FIRST`·`NONE`은 `model/changes.py`에만 둔다. `lint/ss_history.py`는 가져다 쓴다.
2. **집합 계산 중복 — 고친다.**
   - `changes.sets`가 `in_cur`·`in_old`도 돌려준다. `ss_history._compare`는 다시 계산하지 않는다.
   - 흐름 키 계산을 `changes.flow_keys(n, pn)`로 꺼낸다. `_changes`의 `shape_sets(n, pn)[3]` 튜플 인덱스를 없앤다.
   - `changes.compute`는 정규화를 한 번 하고 결과를 `unit`·`changed_ids`에 넘긴다. 공개 함수 `unit(model, pmodel)`·`changed_ids(model, pmodel)`의 호출 모양은 유지한다(내부에서 정규화된 값을 받는 함수를 따로 둔다).
3. **`draft_cmd.py` 두 책임 — 고친다.** 사본·check(`overlay`, `_supersede`, `_supersede_parent`, `_source_page`, `_target`, `_git_ceiling`, `_involves`, `check` 등)를 새 모듈 `draft_check.py`로 옮긴다. `draft_cmd.py`에는 폴더 해석(`load_draft`, `parent_of`, `real`, `ensure_dir` 등)과 bump를 둔다. `cli.py`·`save_cmd.py`의 호출은 새 위치로 바꾼다. "LINT-ERR만 중계" 건은 `check` 안 주석이 이미 설명하므로 닫는다.

### 동작이 바뀌는 것

4. **`_supersede` 블록 목록 — 고친다.** `superseded_by:` 줄을 지울 때 바로 뒤의 들여쓴 줄(블록 목록 항목)도 지운다. 블록 목록 부모 페이지 테스트를 더한다.
5. **`overlay` 중 OSError — 고친다.** `check`가 사본을 만들다 `OSError`가 나면 `오류` 한 줄(경로와 이유)과 종료 1을 낸다. traceback을 내지 않는다. 테스트를 더한다.
6. **`save` 사전 검사 뒤 다시 읽기 — 고친다.** `save`가 초안 문서·모델 바이트를 사전 검사 전과 후에 읽어 비교한다. 같으면 그 바이트를 `raw/`에 쓴다. 다르면 `초안이 검사 중 바뀌었다` 오류로 쓰지 않고 멈춘다. `raw/`는 고칠 수 없으므로 검사하지 않은 내용이 들어갈 길을 막는다.
7. **폴더 만들기 오류 경로 — 고친다.** `_write`가 `raw/` 아래 폴더를 만들다 실패하면 오류 줄 경로를 실패한 폴더(`/`로 끝남)로 적는다. 파일 쓰기 실패는 지금처럼 파일 경로다.
8. **파일 목록 기준 — A안: lint와 같은 목록을 쓴다.** `parent_of`, `_saved`, `overlay`가 옮기는 `raw/`·`wiki/` 파일을 lint의 파일 목록(`lint.core`의 수집 규칙: git이면 `ls-files --cached --others --exclude-standard`이고 작업 트리에 있는 것, 아니면 폴더 전체에서 숨김 제외)으로 정한다. 목록 수집은 `lint.core`에서 꺼낸 함수 하나를 함께 쓴다.
   - 이유(안정성): 어디서 불러도 부모 버전이 하나로 정해져 bump·save·lint가 어긋나지 않는다.
   - 이유(확장성): 검사 대상 규칙이 바뀌어도 한 곳만 고친다.
   - 기각한 B안(문서에만 적기): 동작은 그대로지만 어긋남이 남는다.
   - git 저장소의 무시된 `raw/` 파일을 부모로 잡지 않는 테스트를 더한다.
9. **#38 참고(`real`·`ensure_dir` 이름 변경)** — 3에 반영한다. 따로 할 일은 없다.

## 접근 방식

- 고른 방식: 한 PR(#37)에서 구조 정리를 먼저, 동작 변경을 뒤에 커밋한다. 구조 정리 커밋은 기존 테스트만으로 판정하고, 동작 변경 커밋은 새 테스트를 함께 넣는다.
- 기각: 스킬·시나리오 지적과 한 PR(#40과 섞으면 시나리오 결과가 흔들릴 때 원인을 가리기 어렵다).

## 구현하는 사람에게 남긴 것

- 함수 이름(`flow_keys`, `draft_check.py` 등)과 정확한 나눔 경계.
- 6의 오류 문구 세부, 7의 경로 계산 방식.
- 8에서 git 명령이 실패할 때는 lint와 같이 폴더 전체로 대신한다.
