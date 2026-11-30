<!-- screen-spec-map 0.1.0 -->

# 화면 지도

> `screen-spec map`이 만든 페이지다. 손으로 고치지 않는다. 연결의 정본은 각 화면 모델의 `entry`·`next`다.

## sample

### 화면

| 화면 ID | 이름 | 현행 버전 | 상태 |
|---|---|---|---|
| A-001 | 스플래시 | [[A-001-스플래시-기획-v0.0.1]] | 현행 · 시작 화면 |
| A-002 | 로그인 |  | 기획 없음 |
| H-001 | 홈 |  | 기획 없음 |

### 흐름

```mermaid
flowchart TD
  n_A_001["A-001 스플래시"]
  n_A_002["A-002 로그인"]
  n_H_001["H-001 홈"]
  ext((앱 밖))
  ext -->|"앱 아이콘으로 실행<br>푸시 알림이나 딥링크로 실행"| n_A_001
  n_A_001 -->|"앱 버전이 지원 범위이고 로그인 토큰이 없거나 만료됨"| n_A_002
  n_A_001 -->|"앱 버전이 지원 범위이고 로그인 토큰이 유효함"| n_H_001
  classDef unplanned stroke-dasharray: 5 5
  classDef pending stroke-dasharray: 2 2
  classDef other fill:#eee
  class n_A_002 unplanned
  class n_H_001 unplanned
```

## 알림

| 규칙 | 화면 | 내용 |
|---|---|---|
| SS-20 | A-001 | A-002: 기획 없음 |
| SS-20 | A-001 | H-001: 기획 없음 |

## 자동 이동 판정 불가

- A-001 스플래시: 화면 모델 0.1

## 빠진 화면

없음
