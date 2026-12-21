# 화면 뷰어 배치를 실제 브라우저로 재는 테스트 (#92)

## 목적

뷰어 CSS를 고칠 때 배치 회귀(넘침, 잘림, 사라짐, 칸 밀림)를 CI가 잡게 한다. 지금 테스트는 CSS 규칙 문자열 검사(`tests/screen-spec/test_viewer_design.py`)와 jsdom 동작 테스트(`tests/screen-spec/js/`)뿐이다. jsdom에는 배치 계산이 없다. #91에서 develop 대비 배치 회귀가 여러 번 나왔다. 모두 두 테스트를 통과했고, 헤드리스 Chrome 수동 확인과 리뷰에서야 잡혔다.

## 목표

- 실제 브라우저(Chromium)로 렌더 결과 HTML을 열고 배치를 재는 테스트를 둔다.
- CI 작업으로 돌린다. 브라우저는 매 실행마다 받지 않고 캐시에서 복원한다.
- 첫 테스트 묶음은 #91에서 수동으로 확인한 경우(아래 "첫 테스트 묶음")다.

## 하지 않는 것

- 스크린샷·픽셀 비교. 글꼴과 렌더링 차이로 흔들린다.
- 테스트가 찾아내지 않은 뷰어 변경. 뷰어 CSS·JS는 새 테스트가 지금 develop에서 실패할 때만 고친다(아래 "지금 동작이 단언을 어길 때").
- jsdom 테스트를 브라우저로 옮기기. 기존 `js` 작업은 그대로 둔다.
- 여러 브라우저(Firefox, WebKit). Chromium 하나만 쓴다.

## 실패로 보는 것

- 코드를 바꾸지 않았는데 결과가 바뀌는 테스트(브라우저 버전, 글꼴, 시간에 흔들림).
- 지키려던 회귀를 되살려도 통과하는 테스트.
- CI가 매 실행마다 브라우저를 받는 것.

## 방안

- A. `playwright-core` + 러너에 깔린 Chrome: 다운로드가 없다. 러너 이미지가 갱신되면 Chrome 버전이 바뀌어 코드 변경 없이 결과가 바뀔 수 있다(안정성 낮음).
- **B. Playwright + 버전 고정 Chromium, CI 캐시 (선택)**: 브라우저 버전이 `package-lock.json`의 Playwright 버전에 묶인다. 결과가 바뀌는 때는 우리가 버전을 올릴 때뿐이고 PR로 보인다(안정성). 테스트는 파일만 더하면 된다(확장성). 대가는 캐시가 없을 때 받는 헤드리스 셸(약 100MB)이고, 캐시로 막는다.
- C. 의존성 없이 DevTools 프로토콜 직접 호출: 패키지가 없다. 기능이 필요할 때마다 손으로 짠 도우미를 늘려야 해 더하기만으로 끝나지 않는다(확장성 낮음). 러너 Chrome을 쓰면 A와 같은 안정성 문제도 있다.

#76 설계는 C안(Playwright)을 "큰 다운로드, 느림, 불안정"으로 고르지 않았다. 다운로드와 속도는 이 저장소의 판단 기준(확장성·안정성) 밖이고, 불안정은 브라우저 버전 고정으로 막는다. 사용자가 B를 골랐고, CI마다 받지 않도록 캐시를 확실히 하라고 했다.

## 설계

### 1. 위치와 의존성

- 새 폴더 `tests/screen-spec/browser/`. `package.json`(`"private": true`, `"type": "module"`, `"scripts": {"test": "node --test"}`, `engines.node >=22`), `package-lock.json`, `harness.mjs`, `*.test.mjs`.
- 의존성은 `playwright-core` 하나, devDependency, 정확한 버전 고정(`^` 없음). 테스트 실행기는 jsdom 테스트와 같은 `node:test`다. Playwright 테스트 실행기(`@playwright/test`)는 쓰지 않는다.
- 브라우저: `npx playwright-core install --only-shell chromium`(헤드리스 셸만). 브라우저 판(revision)은 `playwright-core` 버전이 정한다.
- `tests/screen-spec/js/`와 폴더·`package.json`을 나눈다. 그래야 `js` 작업의 `npm test`가 브라우저 테스트를 돌리지 않고, 브라우저 캐시 키가 브라우저 쪽 lock 파일에만 묶인다.
- Python 테스트(`unittest discover`)에는 넣지 않는다. Node·브라우저가 없어도 Python 테스트는 지금처럼 돈다.

### 2. 픽스처

- `tests/screen-spec/js/render_fixtures.py`를 그대로 불러 임시 폴더에 HTML을 쓴다. jsdom 테스트와 같은 HTML이다.
- 브라우저 테스트에 필요한 입력이 픽스처에 없으면(예: 흐름 바에 조건 없는 줄) `render_fixtures.py`에 새 이름으로 더한다. 기존 픽스처 이름과 내용은 바꾸지 않는다. 그래야 jsdom 테스트 결과가 바뀌지 않는다.
- 페이지는 `file://` URL로 연다. 뷰어는 스크립트와 CSS가 인라인이라 서버가 필요 없다.

### 3. 도우미 (`harness.mjs`)

- 브라우저는 테스트 파일마다 한 번 띄우고 끝에 닫는다. 페이지는 테스트마다 새로 연다(창 크기·상태가 섞이지 않게).
- `open(name, { width, height, hash })`: 뷰포트를 정하고 픽스처를 연다. 페이지 스크립트 예외(`pageerror`)는 모아 두었다가 실패로 올린다.
- 브라우저가 설치되지 않았으면 건너뛰지 않고 실패한다. 메시지에 설치 명령(`npx playwright-core install --only-shell chromium`)을 적는다. 건너뛰면 CI에서 조용히 통과할 수 있다.
- 시간에 기대지 않는다. 고정 `sleep` 대신 조건을 기다린다. 애니메이션·전환은 `reducedMotion: "reduce"`로 끈다.

### 4. 단언 방식

- 픽셀 값이 아니라 관계를 잰다. 예: `scrollWidth <= clientWidth`(가로 넘침 없음), 요소 상자가 스크롤 영역의 보이는 상자 안에 있음, 두 칸의 `left`가 같음, 두 상자가 겹치지 않음.
- 비교에는 1px 허용 오차를 둔다(소수점 반올림).
- 글꼴은 설치하지 않는다. 러너와 맥의 `system-ui` 글꼴이 달라도 관계는 같아야 한다. 같지 않다면 그 자체가 배치가 글꼴 폭에 기대는 회귀다.

### 5. 첫 테스트 묶음

모드(세로 쌓기·3열)가 바뀌는 폭 경계는 패널 폭, 57em 기준 글꼴 크기, 스크롤 막대 폭에 달려 있다. 그래서 "어느 폭에서 어느 모드인가"는 단언하지 않는다. 모든 폭에서 지켜야 할 불변 조건(넘침 없음, 잘림 없음, 칸 정렬)을 잰다. 특정 모드에서만 뜻이 있는 단언(sticky)은 그 모드가 확실한 폭에서 재고, 먼저 모드를 확인한다(전제가 깨지면 그 사실로 실패한다). (설계자 판단, 리뷰 반영)

#92 코멘트와 PR #91 "검증"의 수동 확인을 옮긴다.

1. 흐름 바: 창 폭 900·1100·1280·1300·1400px에서 흐름 바(`.ss-flow-bar`)에 가로 넘침이 없고, "다음 화면" 칸이 잘리지 않는다.
2. 3열이 확실한 폭(예: 1600px)에서 흐름 바를 끝까지 스크롤해도 "이 화면" 노드(`.ss-flow-node.is-current`)가 흐름 바의 보이는 영역 안에 있다(`.ss-flow-col.is-me` sticky). 흐름 바가 세로로 넘칠 만큼 노드가 있는 픽스처가 필요하다.
3. 조건 없는 줄이 섞여도 같은 열의 노드 칸 `left`가 모두 같다(칸이 밀리지 않음).
4. 창 높이 350·500·700px에서 캔버스(`.ss-stage`)가 최소 높이를 지키고, 흐름 바 끝 줄에 닿는다. 흐름 바가 넘치면 흐름 바가 스크롤하고, 캔버스와 흐름 바가 가운데 열에 다 들어가지 않으면 가운데 열(`.ss-center`) 전체가 스크롤한다(`DESIGN.md`의 #91 규칙). (구현 중 고침: 처음 문장 "흐름 바가 창 바닥 안에 들어온다"는 이 규칙을 잘못 옮긴 것이었다)
5. ID 핀을 켠(`body.show-ids`) 아이콘·로딩 요소의 핀이 요소 가운데에 있다. 와이어프레임 핀이 바로 윗 요소 윤곽과 겹치지 않는다.
6. 화면 목록(`index.html`) 240px 폭에서 버전 메뉴가 있는 마지막 줄(지금 픽스처는 sample 표의 A-002)의 메뉴를 열면 메뉴가 잘리지 않는다(페이지가 스크롤하고, 표 영역이 메뉴를 자르지 않음).

핀은 `::before` 가상 요소라 DOM 상자가 없다. 재는 방법(계산된 스타일로 위치 계산 등)은 구현자가 정한다.

### 6. 지금 동작이 단언을 어길 때

새 테스트가 지금 develop의 뷰어(러너 환경 포함)에서 실패하면 이 PR에서 뷰어 CSS를 고친다(사용자 결정). 테스트를 지금 동작에 맞추지 않는다.

- 렌더러 원본(`renderer/assets/*`)이 바뀌므로 `RENDERER_VERSION`(`scripts/screen_spec/render/__init__.py`, 지금 0.14.0)을 올리고 `tests/screen-spec/renderer-versions.txt` 끝에 한 줄을 더한다. 지난 줄은 고치지 않는다.
- 바꾼 배치 규칙은 `DESIGN.md`와 `test_viewer_design.py`(CSS 문자열 검사)에도 반영한다.
- 고친 것마다 무엇이 어떻게 깨졌는지(폭, 환경)를 PR 본문에 적는다.
- 아무것도 실패하지 않으면 뷰어는 바꾸지 않고 렌더러 버전도 그대로다.

### 7. 테스트가 회귀를 잡는지 확인

각 테스트는 지키려는 CSS 규칙을 잠시 되돌렸을 때 실패해야 한다. 구현 때 테스트마다 한 번씩 확인하고 PR 본문에 적는다. 예:
- 1: `@container (max-width: 57em)` 블록을 지우면 1100px에서 실패한다.
- 2: `.ss-flow-col.is-me`의 sticky를 지우면 실패한다.
- 3: `grid-column` 명시를 지우면 실패한다.
- 6: `.ss-index-table`에 `overflow-x: auto`를 주면 실패한다.

### 8. CI

`.github/workflows/screen-spec.yml`에 작업 `browser`를 더한다. `test`, `js` 작업은 그대로다. 트리거(경로 필터)도 그대로다.

```yaml
  browser:
    runs-on: ubuntu-24.04
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@<해시> # 기존과 같은 고정
      - uses: actions/setup-python@<해시>
        with:
          python-version: "3.13"
      - uses: actions/setup-node@<해시>
        with:
          node-version: "22"
          cache: npm
          cache-dependency-path: tests/screen-spec/browser/package-lock.json
      - run: npm ci
        working-directory: tests/screen-spec/browser
      - id: image
        run: echo "os=${ImageOS:?}" >> "$GITHUB_OUTPUT"
      - id: browsers
        uses: actions/cache/restore@<해시> # 커밋 해시 고정
        with:
          path: ~/.cache/ms-playwright
          key: playwright-${{ steps.image.outputs.os }}-${{ hashFiles('tests/screen-spec/browser/package-lock.json') }}
      - if: steps.browsers.outputs.cache-hit != 'true'
        run: npx playwright-core install --only-shell chromium
        working-directory: tests/screen-spec/browser
      - if: steps.browsers.outputs.cache-hit != 'true'
        uses: actions/cache/save@<해시>
        with:
          path: ~/.cache/ms-playwright
          key: ${{ steps.browsers.outputs.cache-primary-key }}
      - run: npm test
        working-directory: tests/screen-spec/browser
```

캐시:
- 러너 이미지는 `ubuntu-24.04`로 고정한다. `ubuntu-latest`는 GitHub가 가리키는 이미지를 바꾸면 글꼴·시스템 라이브러리가 함께 바뀌어 코드 변경 없이 결과가 바뀔 수 있다. (설계자 판단, 리뷰 반영)
- 키는 러너 이미지 이름(`steps.image.outputs.os`, 예: `ubuntu24`)과 브라우저 쪽 `package-lock.json` 해시다. `env` 컨텍스트에는 러너가 넣은 환경 변수가 없어 `env.ImageOS`는 늘 빈 값이므로, 셸 단계에서 `$ImageOS`를 읽어 출력으로 넘긴다(비어 있으면 그 단계가 실패한다). 이미지가 바뀌면 옛 브라우저를 복원하지 않고 새로 받는다.
- 복원(`actions/cache/restore`)과 저장(`actions/cache/save`)을 나눠, 설치 직후 저장한다. `actions/cache` 하나로 두면 작업이 성공할 때만 저장해, 테스트가 실패하는 동안은 매 실행 다시 받는다. (설계자 판단, 리뷰 반영)
- Playwright 버전과 러너 이미지를 바꾸지 않는 한 키가 같아 브라우저를 다시 받지 않는다. 설치·저장 단계는 캐시가 없을 때만 돈다.
- 새로 받는 때: (1) 키를 처음 쓰는 실행, (2) Playwright 버전을 올린 실행, (3) GitHub가 7일 넘게 쓰이지 않은 캐시를 지운 뒤의 실행, (4) 러너 이미지를 바꾼 실행. PR 실행이 저장한 캐시는 그 PR의 머지 ref에서만 읽힌다. 그래서 (3) 뒤에는 `develop` push 실행이 캐시를 다시 저장할 때까지 PR마다 한 번씩 받는다. 같은 PR의 재실행은 받지 않는다. 캐시를 살려 두는 예약 실행은 두지 않는다.
- PR 브랜치는 기본 브랜치(`develop`)의 캐시를 읽는다. 이 작업이 `develop`에 머지되어 push 실행이 캐시를 저장한 뒤로는 PR도 받지 않는다. 이 작업의 PR 자체는 첫 실행이라 한 번 받는다.
- 시스템 라이브러리(`--with-deps`)는 넣지 않는다. 헤드리스 셸이 `ubuntu-24.04`에서 그대로 뜨는지 첫 실행에서 확인하고, 뜨지 않을 때만 넣는다. apt 설치는 캐시되지 않아 매 실행 시간이 늘기 때문이다.

### 9. 문서

- `tests/screen-spec/browser/`의 로컬 실행 방법(설치 명령 한 줄, `npm test`)을 `harness.mjs` 머리 주석에 적는다.
- 뷰어 배치 규칙을 바꿀 때 이 테스트도 고치라는 한 줄을 뷰어 `DESIGN.md`의 배치 규칙 근처에 더한다.

## 구현자에게 맡기는 것

- 핀 위치를 재는 방법.
- 흐름 바 조건 없는 줄 등 새 픽스처가 필요한지와 그 입력.
- 테스트 파일 나누기(경우마다 파일 하나, 또는 화면별).
- `playwright-core` 정확한 버전(구현 시점의 최신 안정판).
