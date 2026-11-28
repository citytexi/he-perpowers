# 와이어프레임 as-is / to-be 비교 설계 (#9)

상위 이슈 #3, 이 이슈 #9. 선행 #4(저장 규칙, PR #11), #7(화면 모델·렌더러, PR #23·#24·#27·#28).
설계 판단 기준은 저장소 `CLAUDE.md`의 "설계 판단 기준"(확장성, 안정성)이다.
#7 설계 `docs/superpowers/specs/2026-11-27-screen-model-renderer-design.md` §7.6이 #9가 붙을 자리를 정했고, 이 문서는 그 자리를 채운다.

## 1. 의도

화면 기획은 버전마다 `raw/`에 새 파일로 쌓인다. 디자이너(사람·에이전트)는 "직전 버전에서 무엇이 왜 바뀌었나"를 알아야 작업 범위를 정할 수 있다.
기획 문서의 개정 이력은 사람이 적은 주장이고, 실제 모델 차이와 어긋날 수 있다. #9는 두 화면 모델을 **결정적으로** 비교해 실제 차이를 내고, 차이마다 개정 이력의 이유를 붙인다. 이유가 없는 차이는 "의도하지 않은 변경"으로 드러낸다.

## 2. 목표, 비목표, 반목표

목표
- 같은 화면의 두 버전 모델을 요소·상태·흐름 ID 기준으로 비교한다: 추가, 삭제, 속성 변경, 부모 변경, 순서 변경.
- 변경마다 개정 이력 항목(이유)을 붙이고, 없으면 `unexplained`로 표시한다.
- `schema_version`이 다르면 0.1을 0.2로 바꿔 비교하고, 바꿀 수 없으면 거부하고 이유를 알린다.
- `screen-spec render`가 각 버전을 직전 버전과 비교해 뷰어의 "비교" 모드로 보여 준다.
- `screen-spec diff`가 임의의 두 버전을 비교해 JSON과 HTML을 만든다.
- 이슈 완료 조건 9가지 경우(추가, 삭제, 속성 변경, 부모 변경, 순서 변경, ID 변경, 이유 없는 변경, 예외 요소, schema_version 차이)마다 기대 JSON과 일치하는 단위 테스트.

비목표
- 다른 화면끼리의 비교. 화면 간 연결은 #10(화면 지도)이 맡는다.
- 개정 이력의 정합성 검사. 이웃 버전의 `바뀐 ID`와 실제 차이의 대조는 lint SS-15가 이미 한다. #9는 lint 규칙을 더하지 않는다.
- 비교 결과를 #8 저장 흐름에 연결. #8이 `diff`나 `render`를 부른다.
- 픽셀 비교, LLM 판단.

반목표 (동작해도 실패로 본다)
- 같은 두 모델을 두 번 비교했는데 JSON이나 HTML 바이트가 다르다.
- 요소 하나를 끼워 넣었더니 뒤 형제가 모두 "순서 변경"으로 잡힌다.
- 이름이 비슷한 요소를 추측으로 짝지어 "ID 변경"이라고 판정한다(결정성과 §7 ID 규칙을 깬다).
- `render`가 `diff`로 만든 파일을 지우거나, `diff`가 `render` 산출물을 지운다.
- 기존 뷰어 패널 키의 이름·값 모양이 바뀐다. 기존 lint 결과가 바뀐다.
- `custom` 요소의 HTML이 비교 페이지에서 실행된다.

## 3. 제약

- #3 결정 사항: 화면 모델 + 결정적 렌더러 + 모델 비교. Python 3.10+, 외부 패키지 없음.
- storage-rules §7: 요소·상태 ID는 버전이 바뀌어도 같은 대상에 같은 ID다. 뜻이 바뀌면 새 ID다.
- storage-rules §8: 개정 이력의 `바뀐 ID`(`+`/`~`/`-`, `~entry`, `~next`), `내용` 칸의 `<br>` 항목과 항목 안 ID. 버전마다 한 행이고 새 버전은 이전 행을 모두 옮겨 적는다(SS-13). 그래서 to 버전 문서 하나가 from~to 사이 모든 행을 담는다.
- storage-rules §5: 직전 버전은 같은 화면 폴더에서 바로 아래 버전이다. 체인이 갈라지면 SS-13 위반이지만 저장소에 실제로 생길 수 있다(`ss_history.diverged`). #9는 갈라진 체인에서도 끝나야 한다(5.4).
- #7 넘김(이슈 #9 코멘트):
  - 비교 입력은 `model/normal.normalize`. `elements`(ID → 자기 필드 + `parent`)와 `siblings`(부모 → 자식 순서).
  - 0.1은 `model/migrate.to_latest`로 0.2로 바꾼다. 알 수 없는 0.1 type은 `legacy` + `legacy_type`.
  - 값 비교는 `==` 대신 `model/compare.same`.
  - 예외 요소는 `type: custom`(`props.html`, `props.reason`). 0.1의 `type: custom`은 예외 요소가 아니다.
  - 상태별 노출은 `model/visibility.compute`.
  - 뷰어 패널은 `render/panels.py`의 `PANELS`에 `Panel`을 더한다. 기존 키는 바꾸지 않는다.
  - 렌더러 원본(정본: `tests/screen-spec/renderer-versions.txt` 머리 주석)을 고치면 `RENDERER_VERSION`(지금 0.2.1)을 올리고 줄을 더한다. 지난 줄은 고치지 않는다.
  - `render_cmd.run`의 오류 처리: 파일 하나를 그리다 난 예외는 그 파일의 `오류` 줄 하나로 바꾸고 기존 출력은 지우지 않는다. 새 산출물도 같다.
  - 수준 문자열의 정본은 `scripts/screen_spec/levels.py`.
- install.md: 새 명령은 `cli.py` 하위 명령 + `scripts/screen_spec/<모듈>.py`. 출력은 한 줄에 하나, 탭 구분, 첫 칸이 종류. 오류가 있으면 종료 코드 1.
- 뷰어는 외부 자원을 불러오지 않는다(아티팩트 제약, #7 §3).

## 4. 접근

### 4.1 어떤 버전 쌍을 비교하나 — 선택: B

| 안 | 내용 | 판단 |
|---|---|---|
| A. 이웃 버전만 | `render`가 각 버전을 직전 버전과 비교해 뷰어에 넣는다 | 이슈의 "임의의 두 버전"을 못 한다 |
| **B. 이웃 자동 + 임의 쌍 명령** | `render`는 A. 임의 쌍은 `screen-spec diff`로 따로 만든다 | 자동 산출물이 이웃 쌍으로 고정돼 `build/`가 흔들리지 않는다(안정성). 임의 쌍은 같은 비교 코어에 진입점만 더한다(확장성) |
| C. 모든 쌍 미리 생성 | 버전 n개면 n² 파일 | 파일 수가 버전 수 제곱으로 는다. 기각 |

사용자가 B를 골랐다.

### 4.2 ID 변경 — 선택: 삭제 + 추가로 낸다

| 안 | 판단 |
|---|---|
| **삭제 + 추가** | §7 "뜻이 바뀌면 새 ID"와 맞다. 결정적이다. 이유는 이력의 `-old`, `+new`로 각각 붙는다 |
| 유사도로 짝짓기(이름·종류·위치) | 기준값이 바뀌면 같은 입력의 결과가 바뀐다. 오판을 사람이 구분할 수 없다. 기각 |

제 판단(사용자 지적 없음).

### 4.3 순서 변경 판정 — 선택: LCS 밖의 요소만 "옮겨짐"

같은 부모 아래, 양쪽에 모두 있는 형제 ID만 남긴 두 순서 목록의 최장 공통 부분열(LCS)을 구한다. LCS에 들지 않은 요소가 순서 변경이다.
- 하나를 끼워 넣거나 지워도 남은 형제의 상대 순서는 같으므로 아무것도 옮겨지지 않는다.
- 두 요소의 자리를 바꾸면 LCS가 길이 n-1이라 하나만 옮겨진 것으로 잡힌다. LCS가 여럿이면 결정적으로 하나를 고른다: 표준 DP 표를 만들고, 뒤에서부터 되짚을 때 같은 길이면 **to 목록 쪽을 먼저 줄인다**(6절 알고리즘). 테스트로 고정한다.
- 부모가 바뀐 요소는 `parent` 변경으로만 보고, 순서 비교에서 뺀다.

## 5. 비교 결과 데이터

`scripts/screen_spec/model/diff.py`. 공개 함수:

```python
def compare(old_model: dict, new_model: dict, history_rows: list | None, *, from_version: str, to_version: str) -> dict
```

- `old_model`·`new_model`: YAML에서 읽은 원본 dict. 함수 안에서 `normalize`한다. `to_latest`가 `ValueError`를 내면 `DiffRefused(reason)`를 낸다(호출자가 오류 줄로 바꾼다).
- `history_rows`: to 버전 기획 문서의 개정 이력 행(`render/source.HistoryRow` 목록). 읽지 못했으면 `None`.
- 직전 버전은 render가 이미 쓰는 값(`source.py`의 `parent_version`: 같은 폴더에서 바로 아래 버전, storage-rules §5)과 같다. lint의 `ss_history.parent_of`(이력 행 기준)는 쓰지 않는다. 뷰어에 보이는 "직전 버전"과 비교 대상이 같아야 하기 때문이다.
- 반환값은 JSON 값(dict·list·str·int·bool·None만)이다. 사전 키 순서와 목록 순서는 아래 정한 대로 고정한다. 직렬화는 `json.dumps(..., ensure_ascii=False, sort_keys=False, indent=2)` + 끝 줄바꿈이다.

### 5.1 최상위

```json
{
  "format": "screen-spec-diff",
  "format_version": "1",
  "screen_id": "A-001",
  "from": {"version": "v0.0.1", "schema_version": "0.1", "migrated": true},
  "to":   {"version": "v0.1.0", "schema_version": "0.2", "migrated": false},
  "history": {"available": true, "error": null},
  "elements": [ ... ],
  "states": [ ... ],
  "flow": [ ... ],
  "summary": {"added": 1, "removed": 0, "changed": 3, "moved": 1, "unexplained": 1}
}
```

- `format_version`은 이 JSON 모양의 버전이다. 키를 더할 때는 올리지 않고, 뜻·모양을 바꿀 때만 올린다.
- `migrated`: 그 쪽 모델을 `to_latest`로 바꿨는가.
- 이력을 읽지 못했거나, to 문서의 이력에 `from_version` 행이 없으면(갈라진 체인) `history.available`은 `false`이고 `error`에 이유를 적는다. `false`면 모든 변경의 `reasons`는 빈 목록이고 `unexplained`는 `null`이다(판정 불가. 거짓 경보를 내지 않는다). `error`는 이유 문장.
- `summary.changed`는 `props`·`parent`·`order` 중 하나라도 있는 요소 수와 바뀐 상태 수의 합이다. `moved`는 `parent`나 `order`가 있는 요소 수다. `unexplained`는 `unexplained: true`인 항목 수다.

### 5.2 요소 변경 항목

`elements`는 바뀐 요소만 담는다. 순서는 **to 모델의 깊이 우선 순서**, 그 뒤에 삭제된 요소를 **from 모델의 깊이 우선 순서**로 둔다.

```json
{
  "id": "logo",
  "change": "changed",
  "props": ["props", "a11y"],
  "parent": {"from": "header", "to": "body"},
  "order": {"parent": "body", "from_index": 2, "to_index": 0},
  "custom_content": false,
  "reasons": [{"version": "v0.1.0", "sign": "~", "text": "로고를 로띠로 교체"}],
  "unexplained": false
}
```

- `change`: `added` | `removed` | `changed`.
- `props`: `parent`를 뺀 자기 필드 중 `same()`이 거짓인 필드 이름 목록. 키 이름 사전순. 한쪽에만 있는 키도 포함. 해당 없으면 빈 목록. `added`·`removed`는 빈 목록.
- `parent`: 부모 ID가 다르면 `{"from", "to"}`(최상위는 `null`). 아니면 `null`.
- `order`: 4.3에서 옮겨진 요소면 그 부모와 양쪽 `siblings` 목록 속 인덱스. 아니면 `null`.
- `custom_content`: 양쪽 **원본** 모델의 `schema_version`이 `"0.2"`이고 양쪽 모두 `type: custom`이고 `props`에 `props`가 들어 있으면 `true`. 뷰어는 "내용 비교 불가"로 표시한다. 그 밖은 `false`. 0.1의 `type: custom`은 변환 뒤에도 `custom`으로 남지만 예외 요소가 아니므로(DS-08과 같은 기준) 원본 기준으로 판정한다.
- `reasons`, `unexplained`: 5.4.

### 5.3 상태와 흐름

- `states`: 바뀐 상태만. 항목은 `{"id", "change", "fields", "reasons", "unexplained"}`. `fields`는 다른 키 이름 목록(사전순). 순서는 to 모델 상태 순서, 그 뒤 삭제된 상태를 from 순서로.
- `flow`: `entry`와 `next` 중 `same()`이 거짓인 것만 `{"id": "entry"|"next", "change": "changed", "reasons", "unexplained"}`. `entry`가 먼저.

### 5.4 이유 연결

1. `history_rows` 중 버전이 `from_version` 초과, `to_version` 이하인 행을 고른다(숫자 비교). 행 순서 그대로.
2. 각 행의 항목(`specdoc.HistoryItem`)마다 항목이 가리키는 부호 붙은 ID를 읽는다. `<br>`가 없는 행은 행의 `바뀐 ID` 전체가 그 항목의 ID다(storage-rules §8, 렌더러 이력 탭과 같은 해석).
3. 변경 항목의 ID와 부호가 맞으면 `{"version", "sign", "text"}`를 `reasons`에 더한다.
   - `added` ↔ `+`, `removed` ↔ `-`, `changed` ↔ `~`.
   - 범위가 여러 버전이면 부호가 다른 항목도 붙인다(예: v0.0.2에서 `+x`, v0.0.3에서 `~x` → from v0.0.1 to v0.0.3에서 `x`는 `added`이고 두 항목 모두 이유다). 즉 범위가 한 버전일 때만 부호를 맞추고, 여러 버전이면 ID만 맞춘다.
   - 흐름은 `~entry`, `~next`.
4. `reasons`가 비면 `unexplained: true`.
- 순서·부모 변경도 그 요소 자신의 ID 항목이 이유다. 부모 요소의 `~`는 자식 순서 변경의 이유로 치지 않는다.
- 참고: SS-15는 이웃 버전의 순서(`siblings`)를 검사하지 않는다. 그래서 lint를 통과한 저장소에서도 순서 변경은 `unexplained`로 나올 수 있다.
- **작성 안내(사용자 결정, 안 A)**: storage-rules §8에 "순서·부모가 바뀐 요소도 `~id`로 적는다. 자리를 바꾼 요소는 모두 적는다(어느 쪽이 옮겨진 것으로 잡힐지는 비교 알고리즘이 정한다). 부모의 `~`는 자식 순서 변경의 이유가 아니다"를 더한다. 안내만 더하고 lint는 고치지 않는다. SS-15는 내용이 그대로인 요소의 `~`를 막지 않으므로 기존 `raw/`의 lint 결과가 바뀌지 않는다(안정성). 나중에 강제가 필요하면 새 규칙 하나를 더한다(확장성).
  - 기각: 안내 없음(정상 순서 변경이 늘 `!`로 떠 `!`의 뜻이 약해진다), SS-15 확장(기존 `raw/`가 새로 위반이 된다).

## 6. 알고리즘 요점

- `n_old`, `n_new = normalize(old), normalize(new)`.
- 요소 ID 집합: `added = new - old`, `removed = old - new`, 공통은 `props`·`parent`·`order`를 본다.
- 순서: 공통 부모 `p`마다(`siblings`의 키 중 양쪽에 있는 것, 최상위 `None` 포함) `a = [i for i in old_sib[p] if i in common_same_parent]`, `b`는 new에서 같게. LCS DP 표 `L[i][j]`(a의 앞 i개, b의 앞 j개). `i=len(a), j=len(b)`에서 되짚기: `a[i-1]==b[j-1]`이면 둘 다 줄이고 공통에 넣는다. 아니면 `L[i][j-1] >= L[i-1][j]`일 때 `j`를 줄이고, 아니면 `i`를 줄인다. LCS 밖의 `b` 원소가 옮겨진 요소다.
- 사전·집합을 돌 때는 늘 정한 순서(모델 순서나 정렬)로 돈다. `set` 순회 결과를 출력 순서에 쓰지 않는다.

## 7. 뷰어 "비교" 모드 (`render`)

- `render/panels.py`에 `Panel("compare", "mode", "비교", _compare)`을 더한다. `html_viewer._top`의 하드코딩된 비활성 "비교" 버튼(`data-mode="compare" disabled`)을 지우고, 등록된 모드 패널로 그린다.
- 데이터 키 `compare`:
  - 직전 버전이 없으면(첫 버전) `{"available": false, "reason": "첫 버전이다"}`. 탭은 비활성으로 그린다.
  - 직전 버전 모델이 검증 오류로 그려지지 않았거나 비교가 거부됐으면 `{"available": false, "reason": "<이유>"}`. 탭은 비활성, `title`에 이유.
  - 그 밖은 `{"available": true, "diff": <5절 결과>, "before": {...}}`.
  - `before`는 직전 버전 쪽 프레임과 레이어를 JS가 다루는 데 필요한 것만 담는다: `{"version", "default_state", "states": [상태 ID], "layers": <직전 버전의 layers 패널 값>, "visibility": <직전 버전의 visibility>}`. 직전 버전의 `compare`·`props`·`checks`·`history`는 넣지 않는다(페이지 크기가 버전 수에 따라 늘지 않게). 와이어프레임 마크업은 JSON이 아니라 Python이 페이지에 미리 넣는다.
- `ScreenInput`에 `parent: ScreenInput | None`을 더한다(직전 버전의 입력. `source.collect`가 같은 폴더의 바로 아래 버전 입력을 연결한다. `--screen`으로 좁혀도 같은 화면 폴더의 버전은 모두 모으므로 연결된다). 이력은 지금 버전 문서의 행을 쓴다.
- 화면 구성: 가운데를 as-is(직전)·to-be(지금) 나란히 두 기기 프레임으로 바꾼다. 상태 탭은 공유한다(한쪽에 없는 상태는 그쪽 프레임에 "이 버전에 없는 상태"). 와이어프레임 마크업은 Python이 두 버전 모두 미리 만든다(#7 §7.4).
  - 배지: `+` 추가, `~` 속성, `↕` 위치(부모·순서), `−` 삭제(as-is 쪽에만), `!` 이유 없음(다른 배지보다 우선). 목업 `viewer-v6.html`과 같다.
  - 레이어 트리에 같은 배지. 삭제된 요소는 레이어에 흐린 줄로 끼운다(from 위치).
  - 요소를 고르면 오른쪽 속성 탭에 "비교" 섹션: 변경 종류, 바뀐 필드, 부모·순서 변화, 이유 목록, `custom_content`면 "내용 비교 불가".
  - 이력 탭에 "이력에 없는 변경" 묶음을 더한다(`unexplained: true` 항목).
- `custom` 요소의 HTML은 #7과 같이 비어 있는 `sandbox`의 `iframe srcdoc`에만 넣는다.
- 지금 `viewer.js`에는 모드 전환 코드가 없다. 모드 탭 전환, 두 프레임 그리기 전환, 배지·비교 섹션 채우기를 새로 짠다. 모드는 URL 해시에 상태와 함께 남긴다(예: `#compare/default`. 해시에 모드가 없으면 검사 모드).
- 렌더러 원본이 바뀌므로 `RENDERER_VERSION`을 `0.3.0`으로 올리고 `renderer-versions.txt`에 줄을 더한다. 렌더러 원본 해시 목록(머리 주석과 `test_renderer_version.py`의 `renderer_sources`)에 `model/diff.py`, `model/compare.py`(지금 빠져 있지만 `diff.py`가 기대어 출력 바이트를 정한다), `diff_cmd.py`, 그리고 `_write`를 옮긴 모듈을 더한다.

## 8. `screen-spec diff` (임의 쌍)

```
screen-spec diff <화면ID> --from vX.Y.Z --to vX.Y.Z [--root <경로>] [--check]
```

- 모듈 `scripts/screen_spec/diff_cmd.py`. `cli.py`와 모듈 docstring 사용법에 더한다.
- 화면 폴더를 `lint/screens.scan`으로 찾는다. 화면 ID나 버전이 없으면 `오류` 줄, 종료 코드 1. `--from`이 `--to`보다 크거나 같아도 `오류`(같은 쪽 비교는 의미가 없다. 거꾸로는 이력 범위가 정의되지 않는다).
- 두 모델이 검증 오류(`ss_model.MODEL_RULES`)면 그리지 않고 그 이슈를 출력한다(render와 같은 방식).
- 출력:
  - `build/screens/<앱>/<화면 폴더>/<화면ID>-비교-vA-vB.diff.json`
  - `build/screens/<앱>/<화면 폴더>/<화면ID>-비교-vA-vB.diff.html`: 뷰어와 같은 자산을 쓰는 비교 전용 페이지. 7절의 비교 모드 화면만 있다(검사 모드 없음).
- 쓰기는 `render_cmd._write`와 같은 규칙(심볼릭 링크 거부, 바이트가 같으면 `유지`, `--check`면 `갱신 필요`)을 쓴다. 공용 함수로 옮기되 동작은 바꾸지 않는다.
- 표식: HTML은 `<meta name="screen-spec-diff" content="<RENDERER_VERSION>">`를 쓴다. `screen-spec-renderer` 표식을 쓰지 않는다. JSON은 `format: "screen-spec-diff"`.
- `render`의 정리(`_stale`)는 `screen-spec-renderer` 표식 파일만 지우므로 `diff` 산출물을 건드리지 않는다. 이름 끝이 `.diff.html`인 파일은 `_stale` 대상 목록에서도 명시적으로 뺀다(표식이 바뀌어도 지키기 위해).
- 출력 줄과 종료 코드(#8이 기대는 계약):
  - 파일마다 `생성`·`갱신`·`유지`·`갱신 필요`·`오류` 한 줄(render와 같다).
  - 이유 없는 변경이 있으면 `참고\t<json 경로>\t이유 없는 변경 n건`. 이력을 못 읽었으면 `경고\t<문서 경로>\t<이유>`. 둘 다 종료 코드에 세지 않는다(비교는 성공했다).
  - 종료 코드 1: `오류` 줄이 있거나, `--check`에서 `갱신 필요`가 있을 때. render와 같다.
  - 수준 문자열은 `levels.py`.
- `diff`는 다른 파일을 지우지 않는다. 비교하던 버전이 사라진 산출물은 사람이 지운다(`build/screens/`는 다시 만들 수 있다).
- `render`의 목록(`index.html`)에는 `diff` 산출물을 넣지 않는다.

## 9. 테스트

- 지금 예시 v0.0.1(`plugins/screen-spec/docs/examples/raw/...`)과 v0.1.0(`tests/screen-spec/fixtures/model-0.2/`)은 한 화면 폴더에 함께 있지 않다. 뷰어·명령 테스트는 두 파일을 임시 대상 저장소의 한 화면 폴더에 얹어 만든다(기존 `test_lint_model02.py`와 같은 방식).
- `tests/screen-spec/fixtures/diff/<경우>/`마다 `old.screen.yaml`, `new.screen.yaml`, (필요하면) `doc.md`(to 버전 개정 이력), `expected.json`. 경우: `added`, `removed`, `props`, `parent`, `order`(끼워 넣기 1개 + 자리 바꾸기 1개), `id-rename`, `unexplained`, `custom`, `schema-0.1-0.2`, `refused`(알 수 없는 schema_version → `DiffRefused`), `multi-version-range`(5.4 부호 규칙), `no-history`.
- `test_model_diff.py`: 경우마다 `compare` 결과 == `expected.json`. 두 번 실행해 바이트 같음.
- `test_diff_cmd.py`: 인자 오류, 산출물 쓰기·`유지`·`--check`, `render`가 `diff` 산출물을 지우지 않음, `diff`가 `render` 산출물을 지우지 않음.
- 뷰어: 지금 페이지 전체 스냅샷 장치는 없다(요소 종류별 `tests/screen-spec/snapshots/elements/`뿐). 비교 모드의 Python 마크업 조각(두 프레임, 배지, 레이어의 삭제 줄)을 `tests/screen-spec/snapshots/compare/`에 스냅샷으로 둔다(예시 v0.0.1 → v0.1.0 쌍), 첫 버전의 비활성 탭, 외부 자원 없음 검사에 비교 페이지 포함.
- 기존 lint·render 테스트가 그대로 통과(패널 키 모양 불변).

## 10. 문서

- `plugins/screen-spec/docs/screen-model.md`: "비교" 절(데이터 모양 5절, 판정 규칙, 이유 연결 규칙), "패널 더하기"에 `compare` 키.
- `plugins/screen-spec/docs/install.md`: `screen-spec diff` 사용법.
- storage-rules §5 "스키마와 렌더러 버전" 옆에 비교 산출물 경로 한 줄.
- storage-rules §8 "개정 이력"에 5.4 작성 안내. #8 이슈에 이 안내를 넘기는 코멘트(머지 뒤 `merge-pr` 이슈 현행화에서).

## 11. 빌더에게 남긴 것

- 비교 페이지와 비교 모드의 CSS 세부(색, 배치)는 목업 `viewer-v6.html`(커밋 안 됨)과 기존 `viewer.css` 톤을 따른다.
- `_write` 공용화 위치(`fsutil`이나 새 모듈)는 빌더가 정한다.
- PR 분할: 하나로 가도 되고, (1) 비교 코어 + `diff` JSON, (2) 뷰어 비교 모드 + 비교 HTML로 나눠도 된다. 나누면 PR 1 본문에 `Refs #9`, 마지막 PR에 `Closes #9`.
