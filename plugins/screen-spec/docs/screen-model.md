# 화면 모델 형식

화면 모델(`.screen.yaml`)의 형식을 정한다. 지금 형식은 `schema_version: "0.3"`다.

- 저장 위치, 파일명, 버전, 필수 필드는 [storage-rules.md](storage-rules.md)가 정한다. 이 문서는 그 필드를 지우거나 뜻을 바꾸지 않고 확장한다.
- 형식의 정본은 동봉 스키마 [`schema/screen-model-0.3.schema.json`](../schema/screen-model-0.3.schema.json)이다. 0.2 모델의 정본은 [`schema/screen-model-0.2.schema.json`](../schema/screen-model-0.2.schema.json)이다. lint SS-09가 모델의 `schema_version`에 맞는 스키마로 0.2 이후 모델을 검증한다.
- 플러그인은 0.1, 0.2, 0.3을 모두 읽는다. 새로 저장하는 모델은 0.3으로 쓴다.

---

## 예시

스플래시 v0.1.0 모델이다. v0.0.1(0.1) 모델에서 요소를 브랜드·안내 영역으로 묶고, 노출·전이·기획 속성과 이동 방식을 더했다. 이 예시는 테스트 fixture `tests/screen-spec/fixtures/model-0.2/`와 같은 내용이고, 짝이 되는 기획 문서도 거기에 있다.

이 예시는 0.2 모델이다. 겹쳐 뜨는 요소가 없어 `schema_version`만 `"0.3"`으로 바꾸면 0.3 모델이 된다.

```yaml
schema_version: "0.2"
screen:
  id: A-001
  name: 스플래시
  title: 스플래시
  app: sample
version: v0.1.0
entry:
  - when: 앱 아이콘으로 실행
    from: [external]
  - when: 푸시 알림이나 딥링크로 실행
    from: [external]
next:
  - when: 앱 버전이 지원 범위이고 로그인 토큰이 유효함
    to: [H-001]
    transition: replace
  - when: 앱 버전이 지원 범위이고 로그인 토큰이 없거나 만료됨
    to: [A-002]
    transition: replace
elements:
  - id: brand-area
    type: container
    name: 브랜드 영역
    layout: {direction: vertical, align: center}
    children:
      - id: logo
        type: image
        description: 앱 로고 애니메이션. 화면 중앙
        visible_in: [default, loading, check-failed, offline]
        props:
          asset: splash_logo.json
          alt: 앱 이름 로고
          dark_asset: splash_logo_dark.json
          animation: {kind: lottie, duration_ms: 3500, loop: false}
  - id: feedback-area
    type: container
    visible_in: [check-failed, offline]
    children:
      - id: status-message
        type: text
        description: 확인 실패 이유 안내. 로고 아래
        visible_in: [check-failed, offline]
        a11y: {role: status, live: polite}
        props:
          text:
            check-failed: 연결을 확인하지 못했어요. 다시 시도해 주세요.
            offline: 인터넷에 연결되어 있지 않아요.
          max_length: {chars: 40, lines: 2}
          i18n_key: splash.status
      - id: retry-button
        type: button
        description: 토큰·버전 확인 다시 시도. 안내 문구 아래
        visible_in: [check-failed, offline]
        a11y: {label: 다시 시도}
        props:
          label: 다시 시도
          max_length: {chars: 10, lines: 1}
states:
  - id: default
    kind: default
    description: 로고 애니메이션 1회 재생(3.5초) 중에 토큰·버전 확인
    transitions:
      - when: 애니메이션과 확인이 모두 끝남
        to: next
      - when: 애니메이션이 끝났는데 확인 중
        to: loading
      - when: 확인 실패. 애니메이션이 끝난 뒤
        to: check-failed
      - when: 네트워크 없음. 애니메이션이 끝난 뒤
        to: offline
  - id: loading
    kind: loading
    description: 확인 중. 로고 마지막 프레임 유지
    transitions:
      - when: 확인 끝남
        to: next
      - when: 확인 실패
        to: check-failed
      - when: 네트워크 끊김
        to: offline
      - when: 시간 제한(미확정)
        to: check-failed
  - id: check-failed
    kind: error-recoverable
    description: 서버 오류, 둘 중 하나만 확인됨, 시간 초과로 확인 실패. 안내 문구와 재시도 버튼
    transitions:
      - when: 탭
        by: retry-button
        to: loading
  - id: offline
    kind: offline
    description: 네트워크 없음. 안내 문구와 재시도 버튼
    transitions:
      - when: 탭
        by: retry-button
        to: loading
```

## 0.1에서 그대로인 것

`schema_version`, `screen`(`id`, `name`, `title`, `app`), `version`, `entry`(`when`, `from`), `next`(`when`, `to`), `elements`(`id`, `type`, `description`), `states`(`id`, `kind`, `description`)의 형식과 뜻은 0.1과 같다. 예약어, ID 규칙, 상태 종류 표도 같다([storage-rules.md](storage-rules.md) §7). `description`만 선택이고 나머지는 필수라는 점도 같다.

0.1과 다른 점은 `type`이다. 0.1의 `type`은 아무 문자열이나 받았다. 0.2 이후의 `type`은 아래 "요소 종류" 표의 값만 받는다.

## 0.2에서 더하는 필드

모두 선택이다. 스키마에 없는 키는 SS-09 오류다. 모르는 키를 받아 주면 오타가 조용히 사라지기 때문이다.

### 모든 요소 공통

| 필드 | 형식 | 뜻 |
|---|---|---|
| `name` | 문자열 | 레이어 이름. 없으면 ID를 보여 준다 |
| `visible_in` | 상태 ID 목록(1개 이상) | 이 요소가 보이는 상태. 없으면 노출 미지정이다(아래 "노출 미지정") |
| `a11y` | 매핑: `role`(문자열), `label`(문자열), `live`(`polite`·`assertive`) | 접근성 |
| `props` | 매핑. 종류별 키("요소 종류" 표) | 기획 속성 |

- 최상위 `elements`는 화면 직속 자식이다. 목록 순서가 배치 순서다.
- 컨테이너에 `visible_in`이 있으면 자식은 그 상태들 안에서만 보인다. 손자 이하도 같다. `visible_in`이 없는 중간 컨테이너는 이 제한을 풀지 않는다.
- 요소의 `visible_in`은 `visible_in`이 있는 가장 가까운 조상의 것 안이어야 한다. 벗어나면 SS-22 오류다. 메시지는 그 조상이 바로 위 요소면 `부모`, 더 위 요소면 `조상`으로 적는다.
- 컨테이너에 `visible_in`이 없으면 컨테이너 노출은 자식 노출의 합집합으로 본다. 그릴 때만 쓰는 규칙이다. 노출 미지정인 자식이 있으면 컨테이너도 미지정이다.

### `next[]`

| 필드 | 형식 | 뜻 |
|---|---|---|
| `transition` | `push` · `replace` · `modal` · `reset` | 다음 화면으로 가는 방식. `reset`은 스택을 비우고 이동한다. 없으면 이동 방식 미지정이다 |

- 이동 방식만 더하거나 바꾸면 마이너 올림이다. 메이저 기준인 화면 흐름은 어디로 가는지(조건과 도착 화면)이고, 이동 방식은 같은 곳으로 가는 방법이기 때문이다.
- 기획 문서 프론트매터의 `entry`·`next`에는 `transition`을 적지 않는다. `when`·`from`·`to`만 적는다(흐름 투영). SS-11이 모델의 흐름 투영과 비교한다.
- 이동 방식이 바뀌면 개정 이력의 바뀐 ID에 `~next`를 적는다(SS-15).

### `states[]`

| 필드 | 형식 | 뜻 |
|---|---|---|
| `transitions` | 목록. 항목은 `when`(문자열, 필수), `to`(필수), `by`(요소 ID, 선택) | 이 상태에서 나가는 전이 |

- `by`가 있으면 사용자 행동(그 요소를 조작)이다. 없으면 자동 전이다.
- 사용자가 겹쳐 뜨는 요소를 닫는데 누른 요소가 따로 없으면(바깥 누름, 스와이프, 뒤로 가기) `by`에 그 겹쳐 뜨는 요소의 ID를 적고 `when`에 손짓을 적는다. `by`를 비우면 SM-03이 자동 이동으로 센다. 기획 문서 상태 표에는 `logout-dialog(바깥 누름) → default`처럼 적는다([storage-rules.md](storage-rules.md) "상태").
- `to` 값은 아래 "상태 전이의 `to`"를 따른다.
- 요소에는 "탭 동작" 같은 필드를 따로 두지 않는다. 동작의 정본은 상태 전이 하나다. 요소별 동작은 `by`로 모아서 본다.

### 컨테이너 전용

| 필드 | 형식 | 뜻 |
|---|---|---|
| `layout` | 매핑: `direction`(`vertical`·`horizontal`·`stack`), `align`(`start`·`center`·`end`) | 자식 배치 |
| `scroll` | 불리언 | 스크롤 여부 |
| `children` | 요소 목록(1개 이상, 필수) | 자식 요소. 목록 순서가 배치 순서다 |

`children`은 `container`에만 있다. `list`는 `children` 대신 `item`을 둔다.

## 0.3에서 더하는 필드

0.3은 0.2에 `overlay` 하나만 더한다.

### `overlay`

컨테이너가 본문 위에 겹쳐 뜬다는 표시다. 모달, 다이얼로그, 바텀시트, 토스트, 스낵바에 쓴다. 선택 필드다.

| 키 | 형식 | 뜻 |
|---|---|---|
| `kind` | 필수. `dialog`·`bottom-sheet`·`toast`·`snackbar` | 어떤 모양으로 뜨는가 |
| `blocks_behind` | 선택, 불리언 | 떠 있는 동안 뒤 화면 조작을 막는가 |
| `close_on_outside` | 선택, 불리언 | 바깥을 누르면 닫히는가 |

- `dialog`는 다이얼로그와 모달, `toast`는 문구만 잠깐 보이는 알림, `snackbar`는 행동 버튼이 있는 알림이다.
- `blocks_behind`, `close_on_outside`가 없으면 미지정이다. 종류를 보고 값을 짐작하지 않는다.
- `overlay`는 `container`에만 쓴다. 다른 종류에 쓰면 SS-09 오류다.
- 최상위 `elements`에만 쓴다. 중첩 요소에 쓰면 SS-22 오류다: `<ID>: overlay는 최상위 요소에만 쓴다`.
- 여러 요소가 함께 뜨면 `elements` 목록에서 뒤에 있는 것이 위다.
- 뷰어는 겹쳐 뜨는 요소를 본문 위에 띄워 그린다. 레이어 패널은 종류를 함께 보이고, 속성 패널의 "겹침" 섹션은 미지정 값을 `미지정`으로 보인다.

#### 상태와 전이

- 겹쳐 뜨는 상태의 "아래 상태"는 아무것도 하지 않고 닫았을 때(취소, 바깥 누름, 시간 초과) 돌아가는 상태다. 그 상태로 들어온 상태와 다를 수 있다(예: 저장한 뒤에 뜨는 토스트). 아래 상태에도 겹쳐 뜨는 요소가 있으면 그것도 함께 보인다.
- `visible_in`에 아래 상태가 있는 본문 요소는 겹쳐 뜨는 상태도 적는다. 적지 않으면 그 상태에서 그 요소만 본문에서 빠져 보인다.
- 같은 요소가 서로 다른 아래 상태 위에 뜰 수 있으면 아래 상태마다 겹쳐 뜨는 상태를 하나씩 두고, 요소의 `visible_in`에 모두 적는다. 상태 하나에 아래 화면이 둘이면 와이어프레임을 하나로 그릴 수 없다.
- 겹쳐 뜨는 상태의 `transitions`와 기획 문서 상태 표의 행에는 그 요소가 더하는 이동만 적는다. `blocks_behind: false`면 아래 상태의 이동도 그대로 쓸 수 있다는 뜻이다. `true`면 적힌 이동이 전부다. 값이 없으면 아래 상태의 이동을 쓸 수 있는지 아직 정하지 않은 것이다.
- 닫힌 뒤 어디로 가는지는 `transitions`에만 적는다. `close_on_outside`와 전이가 맞는지는 lint가 보지 않는다.

#### 예시

프로필 화면의 로그아웃 확인이다. 화면 모델에서 `elements`와 `states`만 보인 발췌다. `default`가 아래 상태이고 `confirm-logout`이 겹쳐 뜨는 상태다.

```yaml
elements:
  - id: profile-area
    type: container
    visible_in: [default, confirm-logout]
    children:
      - id: logout-button
        type: button
        visible_in: [default, confirm-logout]
        props:
          label: 로그아웃
  - id: logout-dialog
    type: container
    visible_in: [confirm-logout]
    overlay:
      kind: dialog
      blocks_behind: true
      close_on_outside: true
    children:
      - id: logout-message
        type: text
        visible_in: [confirm-logout]
        props:
          text: 로그아웃할까요?
      - id: logout-cancel
        type: button
        visible_in: [confirm-logout]
        props:
          label: 취소
      - id: logout-accept
        type: button
        visible_in: [confirm-logout]
        props:
          label: 로그아웃
states:
  - id: default
    kind: default
    transitions:
      - when: 탭
        by: logout-button
        to: confirm-logout
  - id: confirm-logout
    kind: custom
    transitions:
      - when: 탭
        by: logout-cancel
        to: default
      - when: 바깥 누름
        by: logout-dialog
        to: default
      - when: 탭
        by: logout-accept
        to: next
```

## 요소 종류

| `type` | `props` 키 | 비고 |
|---|---|---|
| `container` | (없음) | 전용 필드 `layout`, `scroll`, `children`(필수) |
| `text` | `text`, `max_length`, `i18n_key` | |
| `button` | `label`, `max_length`, `i18n_key`, `disabled_in` | `disabled_in`: 보이지만 누를 수 없는 상태 ID 목록(로딩 중 중복 탭 막기 등) |
| `link` | `label`, `max_length`, `i18n_key`, `disabled_in` | |
| `input` | `label`, `placeholder`, `input_kind`(`text`·`number`·`email`·`password`·`phone`·`multiline`), `max_length`, `validation`(문자열), `i18n_key` | |
| `image` | `asset`, `alt`, `dark_asset`, `animation: {kind: none·gif·lottie·video, duration_ms, loop}` | 로고는 `image`다 |
| `list` | `count_hint`(문자열), `empty_state`(상태 ID) | `children` 대신 `item`(요소 하나, 항목 템플릿)을 둔다(필수) |
| `loading` | `indicator`(`spinner`·`skeleton`·`progress`) | |
| `icon` | `name`(문자열) | |
| `custom` | `html`(필수), `reason`(필수) | 예외 요소. `props`가 필수다 |

- 문구 값(`text`, `label`, `placeholder`)은 문자열이거나 `{상태 ID: 문자열}` 매핑이다. 매핑 키는 그 요소가 보이는 상태여야 한다(SS-22). 요소에 `visible_in`이 없으면 조상들의 `visible_in`(있는 것만)에 모두 든 상태다. 조상에도 없으면 모든 상태다.
- `max_length`는 `{chars: 정수 ≥1, lines: 정수 ≥1}`이다. 둘 중 하나만 써도 된다.
- 종류에 없는 `props` 키는 SS-09 오류다.

## ID 규칙 보충

- 요소 ID와 상태 ID를 합친 집합 안에서 고유하다는 규칙(storage-rules §7)은 `children`, `item` 안의 요소까지 포함한다. 항목 템플릿 안 ID도 화면 전체에서 고유하다.
- `visible_in`, `disabled_in`, `empty_state`, 문구 매핑 키, `transitions[].to`(상태), `transitions[].by`가 가리키는 ID는 그 모델에 있어야 한다(SS-22).
- `by`는 요소 ID만 가리킨다. `visible_in`, `disabled_in`, `empty_state`, 문구 매핑 키는 상태 ID만 가리킨다.
- 기획 문서 "화면 구성 요소" 표에는 컨테이너와 중첩 요소를 포함한 모델의 모든 요소를 한 번씩 적는다(SS-18).

## YAML 앵커·별칭

0.2 이후 모델에는 앵커(`&`)와 별칭(`*`)으로 같은 매핑이나 목록을 두 번 이상 쓰지 않는다. 요소를 여러 곳에 두려면 ID를 달리해 따로 적는다.

- 위반하면 SS-09가 같은 노드가 두 번째로 나온 자리에 `<경로>: 앵커·별칭으로 같은 노드를 여러 번 쓰지 않는다` 한 줄을 낸다. 자기 자신을 품은 노드도 같다.
- 이때 스키마 검증은 하지 않는다. SS-10은 최상위 요소만 보고, SS-22는 검사하지 않는다. 겹친 트리를 펼치면 검사 시간이 겹친 단계마다 두 배로 늘기 때문이다.
- 문자열 같은 단일 값을 별칭으로 다시 쓰는 것은 막지 않는다.
- 병합 키(`<<: *기준`)도 같다. 병합은 기준의 값을 그대로 옮기므로, 기준에 중첩 매핑이나 목록이 있으면 그 노드가 두 자리에 겹쳐 SS-09가 병합한 쪽 경로(예: `elements[1].props`)를 알린다. 기준이 단일 값만 가졌거나, 병합한 자리에서 그 키를 다시 적으면 겹치지 않는다.
- 요소 트리를 도는 곳(정규화, SS-14·SS-15·SS-18)은 겹친 요소를 처음 자리에서 한 번만 본다.

## 노출 미지정

`visible_in`이 없는 요소는 노출 미지정이다. 미지정은 "모든 상태에서 보인다"는 뜻이 아니다. 아직 정하지 않았다는 뜻이다.

- 뷰어는 미지정 요소를 모든 상태에 그리되, 점선 테두리와 "노출 미지정" 표시를 붙인다.
- 모든 상태에서 보이는 요소는 `visible_in`에 상태를 모두 적는다. 예시의 `logo`가 그렇다.
- 문구 매핑 키 검사(SS-22)에서는 미지정 요소를 조상의 `visible_in`이 허용하는 모든 상태에서 보이는 것으로 본다. `visible_in`이 있는 조상이 없으면 모든 상태다.

## 상태 전이의 `to`

`transitions[].to`에는 다음 중 하나를 쓴다.

| 값 | 뜻 |
|---|---|
| 같은 모델의 상태 ID | 그 상태로 바뀐다 |
| `next` | 다음 화면으로 간다. 어느 화면인지는 `next`의 조건대로다 |
| `back` | 이전 화면으로 돌아간다 |
| `external` | 앱 밖으로 나간다 |
| 그 모델 `next[].to`에 있는 화면 ID | 그 화면으로 바로 간다 |

새 예약어는 없다. `next`, `back`, `external`은 이미 예약어다(storage-rules §7). 이 밖의 값은 SS-22 오류다.

## 예외 요소 `custom`

아는 종류로 그릴 수 없는 부분을 자유 HTML로 적는다.

- `props.html`에 HTML을, `props.reason`에 왜 예외인지 쓴다. 둘 다 필수다.
- 뷰어는 이 HTML을 스크립트·폼·이동이 막힌 `<iframe sandbox>` 안에 넣는다. 부모 문서에서는 실행되지 않는다.
- 버전 비교(#9)는 이 요소의 내용을 비교하지 못한다고 표시한다.
- 예외 요소가 많으면 모델이 기획 속성을 잃는다. 되도록 아는 종류로 적는다.

## 옛 버전 변환

플러그인은 옛 버전 모델을 읽을 때 메모리에서 `0.1→0.2→0.3` 순서로 바꾼다. 파일은 고치지 않는다(`raw/`는 고칠 수 없다).

- `0.2→0.3`은 `schema_version`만 바꾼다. 0.3은 0.2에 `overlay`만 더했기 때문이다.
- 0.1 모델에는 뜻이 정해지지 않은 `overlay` 키가 이미 있을 수 있다(0.1은 모르는 키를 받는다). 변환기는 그 키를 지우지 않는다. 뷰어는 원본이 0.2 이후인 모델의 `overlay`만 겹침으로 읽는다. 버전 비교와 변경 검사는 이 구분을 하지 않는다. 0.1 모델과 다음 버전의 `overlay` 값이 같으면 새로 겹쳐 뜨게 된 요소여도 변경으로 보지 않는다.

- 0.1의 필드는 그대로 0.2의 같은 필드가 된다. 0.1에는 0.2 선택 필드가 없으므로 모두 없음이다. 노출 미지정, 이동 방식 미지정, 전이 없음이 된다.
- 0.1의 `type`이 "요소 종류" 표에 있는 값이면 그대로 쓴다.
- 표에 없는 값이면 내부 종류 `legacy`로 바꾸고, 원래 문자열을 `legacy_type`에 보존한다. 0.1 파일이 새 오류를 얻지 않게 하기 위해서다.
- `legacy`는 변환 결과에만 있다. 저장하는 모델에는 쓸 수 없다(0.2 이후 스키마의 `type`에 없다). 뷰어는 원래 이름을 적은 회색 상자로 그린다.
- 변환기는 버전마다 하나씩 잇는다(`0.1→0.2`, `0.2→0.3`). 옛 버전을 읽기 목록에서 빼려면 변환기가 있어야 한다.

## 정규화 모델

lint(SS-14·SS-15), 렌더러, 버전 비교(#9)는 같은 정규화 모델을 읽는다. 정규화는 최신 형식으로 변환한 뒤 요소 트리를 펼친다.

| 부분 | 형식 | 뜻 |
|---|---|---|
| `elements` | `요소 ID → 요소 고유 필드` | 고유 필드에 `parent`(부모 요소 ID, 최상위는 `null`)를 넣고 `children`·`item`은 뺀다. 순서 정보는 없다 |
| `siblings` | `부모 ID(최상위는 null) → 자식 ID 목록` | 자식 ID 목록은 모델 순서다. `list`의 `item`은 그 목록의 유일한 항목이다 |
| `states` | `상태 ID → 상태` | |
| `entry`, `next` | 목록 | 원본 그대로다 |

`siblings`는 순서를 요소와 따로 둔다.

- 자식이 바뀌어도 부모는 바뀌지 않은 것으로 본다. 요소를 다른 부모로 옮기면 그 요소의 `parent`가 바뀐다.
- 순서 변경은 `siblings` 목록을 비교해서 잡는다. 요소 하나를 끼워 넣어도 뒤 형제가 모두 바뀐 것으로 잡히지 않는다.
- 버전 비교(#9)는 `siblings`로 순서 변경을 판정한다. 어떤 요소가 옮겨졌는지 판정하는 방법은 #9가 정한다.
- lint SS-14는 패치 올림에서 `elements`와 `siblings`를 둘 다 비교한다. SS-15는 `elements`의 ID별 필드만 비교하고 `siblings`는 보지 않는다.

## 비교

두 버전의 정규화 모델을 비교해 JSON 값을 낸다(#9). 코드는 `scripts/screen_spec/model/diff.py`의 `compare(old_model, new_model, history_rows, *, from_version, to_version, screen_id)`다. 파일을 읽지 않는 순수 함수이고, 같은 입력은 같은 바이트를 낸다. 직렬화는 `json.dumps(..., ensure_ascii=False, indent=2)` 뒤에 줄바꿈 하나다.

- 입력 모델은 원본 dict다. 함수 안에서 정규화한다. 알 수 없는 `schema_version` 등으로 정규화가 실패하면 `DiffRefused(reason)`를 낸다.
- `history_rows`는 to 버전 기획 문서의 개정 이력 행이다. 읽지 못했으면 `None`이다.
- 렌더러의 직전 버전은 같은 화면 폴더에서 바로 아래 버전이다([storage-rules.md](storage-rules.md) §5). `screen-spec diff`는 임의의 두 버전을 비교한다.

### 데이터 모양

최상위 키와 순서는 아래와 같다.

| 키 | 값 |
|---|---|
| `format` | `"screen-spec-diff"` |
| `format_version` | `"1"` |
| `screen_id` | 화면 ID |
| `from`, `to` | `{"version", "schema_version", "migrated"}`. `migrated`는 그 쪽 모델이 `0.1`이라 내용을 바꾸는 변환을 거쳤는가. `0.2`와 `0.3`은 `false`다 |
| `history` | `{"available": true, "error": null}`. 이력을 못 읽으면 `available`이 `false`이고 `error`에 이유 |
| `elements` | 바뀐 요소 항목 목록 |
| `states` | 바뀐 상태 항목 목록 |
| `flow` | 바뀐 `entry`·`next` 항목 목록 |
| `summary` | `{"added", "removed", "changed", "moved", "unexplained"}` |

- `format_version`은 이 JSON 모양의 버전이다. 키를 더할 때는 올리지 않고, 기존 키의 뜻이나 모양을 바꿀 때만 올린다.
- `history.error`는 둘 중 하나다: `개정 이력을 읽을 수 없다`, `개정 이력에 <from> 행이 없다`. 둘 다 `available`은 `false`다.
- `summary`: `added`·`removed`는 요소와 상태 항목 중 그 `change`인 것의 수. `changed`는 요소·상태·흐름 항목 중 `change`가 `changed`인 것의 수. `moved`는 `parent`나 `order`가 있는 요소 수. `unexplained`는 `unexplained`가 `true`인 항목 수다. 이력을 못 읽으면 항목의 `unexplained`가 `null`이라 0이다.

요소 항목:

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

- 순서: to 모델의 깊이 우선 순서, 그 뒤에 삭제된 요소를 from 모델의 깊이 우선 순서로 둔다.
- `change`는 `added`, `removed`, `changed` 중 하나다. `added`·`removed`는 `props`가 빈 목록이다.
- `props`: `parent`를 뺀 자기 필드 중 값이 다른 필드 이름. 사전순이다. 한쪽에만 있는 키도 넣는다.
- `parent`: 부모 ID가 다르면 `{"from", "to"}`(최상위는 `null`), 아니면 `null`.
- `order`: 순서가 바뀐 것으로 판정된 요소의 부모와 양쪽 `siblings` 속 인덱스. 아니면 `null`.
- `custom_content`: 양쪽 원본 모델의 `schema_version`이 `"0.2"` 이후이고 양쪽 모두 `type: custom`이고 `props`에 `props`가 들어 있으면 `true`. 뷰어는 "내용 비교 불가"로 보인다. 0.1의 `type: custom`은 예외 요소가 아니므로 변환된 모델이 아니라 원본 기준으로 정한다.

상태 항목은 `{"id", "change", "fields", "reasons", "unexplained"}`다. `fields`는 값이 다른 키 이름(사전순)이다. 순서는 to 모델의 상태 순서, 그 뒤에 삭제된 상태를 from 순서로 둔다. 흐름 항목은 `{"id": "entry"|"next", "change": "changed", "reasons", "unexplained"}`이고 값이 다른 것만, `entry`가 먼저다.

### 판정 규칙

- ID가 바뀌면 옛 ID는 삭제, 새 ID는 추가로 낸다. 유사도로 짝짓지 않는다. 기준값이 바뀌면 결과가 달라지고, §7의 "뜻이 바뀌면 새 ID"와도 맞다.
- 순서 변경: 같은 부모 아래, 양쪽에 모두 있고 부모가 같은 형제 ID만 남긴 두 목록의 최장 공통 부분열(LCS) 밖에 있는 요소가 옮겨진 요소다. 요소 하나를 끼워 넣거나 지워도 남은 형제는 옮겨지지 않는다.
- LCS가 여럿이면 되짚을 때 같은 길이에서 to 목록 쪽을 먼저 줄인다. 그래서 `[a,b,c]`가 `[b,a,c]`가 되면 옮겨진 요소는 `a`다. 자리를 바꾼 요소의 `~id`는 모두 적어야 한다([storage-rules.md](storage-rules.md) §8).
- 부모가 바뀐 요소는 `parent` 변경으로만 보고 순서 비교에서 뺀다.
- `custom_content`는 원본 모델 기준이다(위).

### 이유 연결

1. `history_rows` 중 버전이 `from_version` 초과, `to_version` 이하인 행을 고른다(숫자 비교, 행 순서 그대로). `v<숫자>.<숫자>.<숫자>` 형식이 아닌 행은 건너뛴다.
2. 행의 항목이 가리키는 부호 붙은 ID를 읽는다. `<br>`가 없는 행은 `바뀐 ID` 전체가 그 항목의 ID다([storage-rules.md](storage-rules.md) §8).
3. 변경 항목의 ID와 같은 ID가 있으면 `{"version", "sign", "text"}`를 `reasons`에 더한다. 부호는 `added`↔`+`, `removed`↔`-`, `changed`↔`~`다. 범위가 한 버전일 때만 부호를 맞추고, 여러 버전이면 ID만 맞춘다. 흐름은 `~entry`, `~next`다.
4. `reasons`가 비면 `unexplained`는 `true`다. 이력을 못 읽었으면(`history.available`이 `false`) 모든 `reasons`는 빈 목록이고 `unexplained`는 `null`이다. 판정할 수 없으므로 거짓 경보를 내지 않는다.

- 순서·부모 변경의 이유는 그 요소 자신의 ID 항목이다. 부모 요소의 `~`는 자식 순서 변경의 이유가 아니다.
- SS-15는 순서를 검사하지 않으므로 lint를 통과해도 순서 변경이 `unexplained`로 나올 수 있다.

## 요소 종류 더하기

새 종류는 기존 종류의 키를 지우거나 뜻을 바꾸지 않고 더하기만 한다.

1. 새 버전 스키마의 `$defs`에 종류의 `props` 정의를 더하고, `type` enum과 종류별 분기에 이름을 더한다. 플러그인 코드의 종류 목록(`model/schema.py`의 `ELEMENT_TYPES`)과 이 문서의 "요소 종류" 표에도 더한다.
2. `schema_version`을 올리고, 직전 버전에서 오는 변환기를 더한다. 스키마는 새 버전 파일로 동봉한다. `model/schema.py`에서 `SCHEMA_VERSION`을 새 버전으로 바꾸고, `READABLE_SCHEMA_VERSIONS`와 `SCHEMA_CHECKED`에 새 버전을 더한다. 변환기는 `model/migrate.py`에 함수로 두고 `to_latest`가 직전 버전까지 바꾼 뒤 이어서 부르게 한다. 초안 검사의 메시지(`draft_folder.py`의 `_schema_error`)에 적힌 버전 목록도 고친다. 지난 스키마 파일은 고치지 않는다. 새 종류만 더한 경우 변환기는 아무것도 바꾸지 않는다.
3. 옛 변환기의 종류 목록은 고치지 않는다. `0.1→0.2` 변환은 0.2 종류 목록(`model/migrate.py`의 `TYPES_0_2`)으로 `legacy` 여부를 정한다. 최신 목록을 쓰면 종류를 더할 때마다 기존 0.1 데이터의 변환 결과가 바뀐다.

4. 렌더러에 그리기 함수를 더한다. `scripts/screen_spec/render/elements.py`에 `@drawer("<종류>")` 함수를 하나 둔다. 정규화 요소와 `Draw`(상태, 노출 계산 결과)를 받아 HTML 조각을 돌려준다. 모델의 문자열은 모두 `esc`를 거쳐 넣는다. 종류를 더하고 그리기 함수를 빠뜨리면 `test_drawers_cover_types`가 실패한다.
5. 새 `props` 키가 있으면 속성 라벨(한국어)을 `render/html_viewer.py`의 `PROP_LABELS`에 더한다. 기존 키의 라벨은 바꾸지 않는다.
6. 디자인 준비 검사(DS) 규칙이 있으면 더한다. `model/readiness.py`에 `@_rule("<새 ID>", <수준>, "<제목>", "<대상 종류>")`를 붙인 규칙 함수 하나만 더한다. 대상 종류는 `screen`·`element`·`state`다. 함수는 `(입력, 대상)`을 받아 통과면 `None`, 실패면 메시지, 그 대상에 적용되지 않으면 `SKIP`을 돌려준다(요소 종류 거르기도 함수 안에서 한다). 등록 목록 `REGISTRY`와 `RULES`는 이 등록에서 만들어지고, `evaluate`가 대상 종류마다 규칙 ID 순으로 돈다. 기존 규칙의 ID와 뜻은 바꾸지 않는다. 뷰어와 lint는 `RULES`와 `evaluate`를 읽으므로 따로 고치지 않는다. 규칙 ID는 [storage-rules.md](storage-rules.md) "디자인 준비 검사" 표에도 더한다. 표에 빠진 ID는 `test_docs_model.py`가 잡는다.
7. 스냅샷을 더한다. `tests/screen-spec/snapshots/elements/<종류>.html`이다. `test_render_elements.py`의 `PROPS`에 그 종류의 예시 `props`를 더하고, 아래 명령으로 스냅샷을 만든다. 만들어진 파일을 읽고 의도한 마크업인지 확인한 뒤 커밋한다.

   ```bash
   SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_elements.py'
   ```

8. `render/__init__.py`의 `RENDERER_VERSION`을 올리고 `tests/screen-spec/renderer-versions.txt` 끝에 `<새 버전> <원본 해시>` 줄을 더한다. 해시는 `test_renderer_version.py`가 실패 메시지에 알려 준다. 지난 줄은 고치지 않는다. 출력 바이트가 바뀌는 변경(그리기 함수, 자산, 템플릿, 패널 데이터 키)은 모두 같은 규칙이다.

## 디자인 준비 검사

디자이너가 작업하기 전에 빠진 것을 알리는 검사다. 규칙 목록과 수준은 [storage-rules.md](storage-rules.md) "디자인 준비 검사"(DS-01~DS-09)에 있다.

- 계산은 `model/readiness.py`의 `evaluate(norm, screen_id, max_percent, *, legacy=False)` 하나가 한다. 적용되는 (규칙, 대상)마다 통과나 실패 항목 하나(`Check`)를 돌려준다. 순서는 화면 대상, 요소(모델 순서, 요소마다 규칙 ID 순), 상태다.
- 규칙은 `@_rule`로 한 곳(`REGISTRY`)에 한 번씩 등록한다. `evaluate`는 등록 목록을 대상 종류마다 규칙 ID 순으로 돌 뿐 규칙별 분기가 없다.
- `legacy`는 0.1 모델이면 참이다. lint와 뷰어 모두 `ss_model.schema_checked`로 정해 넘긴다. 참이면 DS-08 항목을 만들지 않는다(0.1의 `type: custom`은 예외 요소라는 뜻이 아니다).
- lint(`lint/ds_ready.py`)와 뷰어 `checks` 패널이 같은 함수를 쓴다. lint는 실패 항목만 줄로 내고, 뷰어는 통과 항목도 `✓`로 보인다.
- lint는 화면 폴더의 가장 큰 버전에만 DS를 낸다. SS-09·SS-10·SS-22 오류가 있는 모델은 건너뛴다 (render와 같다). 뷰어는 버전마다 그 버전의 검사를 수준과 관계없이 보인다.
- 뷰어에서는 레이어 행에 실패 수 `⚠n` 배지가, 속성 패널에 그 요소의 "검사" 행(통과 `✓`, 실패 `⚠`)이, 왼쪽 `checks` 패널에 실패 목록과 통과·실패 요약이 나온다.
- DS-08 기준은 설정 키 `lint.custom_element_max_percent`(기본 20)다. 뷰어는 같은 값으로 계산해 `custom.max_percent`에 담는다. 키가 틀리면 `render`가 `경고` 한 줄(`<SS-00 메시지>. 기본값 20으로 검사했다`)을 내고 기본값으로 계속 그린다.
- 규칙은 더하기만 한다. 한번 정한 ID의 뜻은 바꾸지 않는다. 더하는 방법은 위 "요소 종류 더하기" 6단계다.

## 출력 형식 더하기

렌더러는 두 단계다. 정규화 모델과 기획 문서 정보에서 패널 데이터를 만드는 단계는 형식과 무관하다. 패널 데이터를 파일로 쓰는 단계가 백엔드다.

1. `scripts/screen_spec/render/<이름>.py`에 백엔드를 구현한다. 화면 하나를 그리는 함수 `(ScreenInput) -> str`과 목록을 그리는 함수 `(list[IndexEntry]) -> str`이 필요하다.
2. 같은 모듈 끝에서 `render.BACKENDS["<이름>"] = Backend("<이름>", "<확장자>", screen, index)`로 등록한다. 확장자는 점을 포함한다(`.html`). `Backend`는 `render/__init__.py`에 있다.
3. `render/__init__.py` 끝의 import 줄에 그 모듈을 더한다. 등록은 import 때 일어난다.
4. 사용자는 `screen-spec render --format <이름>`으로 고른다. `--format`의 선택지는 `BACKENDS`의 키에서 오고 기본값은 `html-viewer`다.
5. 출력 경로는 확장자만 다르다: `build/screens/<앱>/<화면ID>_<화면이름>/<stem><확장자>`. 삭제 대상 판정은 그 확장자 파일 중 `screen-spec-renderer` meta가 있는 것이다. 백엔드의 출력 머리에 이 meta를 둔다. render는 파일의 처음 1 KB(1024바이트)에서만 이 meta를 찾는다. 그보다 뒤에 두면 그 백엔드의 옛 출력은 끝내 지워지지 않는다.
6. 렌더러 원본이 바뀌므로 `RENDERER_VERSION`을 올린다.

## 패널 더하기

뷰어의 각 영역은 `render/panels.py`의 `PANELS` 목록에 든 `Panel`이다. `Panel(id, slot, title, build)`이고, `build(ScreenInput, 노출 계산 결과)`가 그 패널의 데이터 값을 돌려준다.

- 자리(`slot`)는 네 가지다: `mode`(모드 탭), `left`(왼쪽), `center-bottom`(가운데 아래), `right-tab`(오른쪽 탭). `center-bottom`은 지금 비어 있다.
- 패널 데이터 JSON은 패널마다 최상위 키 하나(`id`)를 쓴다: `layers`, `states`, `checks`, `props`, `history`, `inspect`, `compare`. 새 패널은 새 키를 더한다. 기존 키의 이름과 값 모양은 바꾸지 않고 필드를 더하기만 한다.
- 패널이 아닌 최상위 키도 같은 규칙이다(더하기만 하고 뜻을 바꾸지 않는다).
  - `screen`: 화면 정보(ID, 이름, 제목, 앱, 버전, 바로 아래 버전, `schema_version`, 원본 경로, `entry`, `next`, `counts`).
  - `default_state`: `kind: default` 상태 ID. 없으면 `null`.
  - `visibility`: 상태 ID → 요소 ID → 노출 계산 결과.
- `compare` 패널(`mode` 자리, 제목 "비교")은 직전 버전과의 비교다. 값은 둘 중 하나다.
  - `{"available": false, "reason": "<이유>"}`. 이유는 `첫 버전이다`, `직전 버전 v… 모델에 검증 오류가 있다`, `직전 버전 v… 모델이 없다`, 또는 `DiffRefused`의 이유다. 뷰어는 비교 탭을 비활성으로 그리고 `title`에 이유를 둔다.
  - `{"available": true, "diff": <위 "비교" 절의 결과>, "before": {"version", "default_state", "states", "layers", "visibility"}}`. `before`는 직전 버전의 상태 ID 목록, `layers` 패널 값, `visibility`다. 직전 버전의 `compare`·`props`·`checks`·`history`는 넣지 않는다.
- 비교 모드는 URL 해시 `#compare/<상태ID>`로 연다. 해시에 모드가 없으면 검사 모드다. 삭제된 요소는 레이어 목록의 옛 위치에 흐린 줄로 나온다.
- `history.error`는 개정 이력을 읽지 못했을 때만 그 이유 문장이고, 아니면 `null`이다. 미확정 사항만 못 읽었으면 `null`이고 이력 행은 그대로 나온다. 개정 이력을 못 읽으면 `rows`는 빈 목록이다. 뷰어는 `error`가 있으면 안내 문구를 보이고 행도 함께 그린다.
- `screen.counts.open`은 미확정 사항 수다. 미확정 사항 섹션을 읽지 못해 수를 모르면 `null`이고(0이 아니다), 뷰어는 "알 수 없음"으로 보인다.
- `checks` 패널은 왼쪽 자리에서 `states` 다음에 온다. 데이터는 `{"items": [...], "summary": {"failed", "passed"}, "custom": {"count", "total", "max_percent"}}`이다. `items`의 항목은 `rule`, `level`, `kind`(`screen`·`element`·`state`), `target`, `passed`, `title`, `message`다. `message`는 실패일 때만 문장이고 통과면 `null`이다. 자세한 내용은 아래 "디자인 준비 검사"다.
- 마크업이 필요하면 `render/html_viewer.py`의 `PANEL_BODIES`에 패널 `id`로 본문 함수를 더한다. 없으면 빈 몸통(`data-panel-body`)만 나온다.
- 동작이 필요하면 `renderer/assets/viewer.js`가 그 몸통을 채운다. 와이어프레임 마크업은 Python이 만들고 JS는 만들지 않는다.
- 패널을 더하면 출력 바이트가 바뀌므로 `RENDERER_VERSION`을 올린다.
