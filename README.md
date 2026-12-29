# he-perpowers

여러 스킬을 조합해 우리만의 PRD, 기획, 와이어프레임, 디자인을 잘 만들 수 있는 스킬 시스템을 구축하는 프로젝트입니다.

## 설치

대상 저장소 루트에서 실행한다. 이 저장소는 private이라 git이 비밀번호 입력 없이 GitHub에 접근할 수 있어야 한다(`gh auth setup-git` 등). 자세한 내용: [설치와 배포](plugins/screen-spec/docs/install.md)

```bash
claude plugin marketplace add citytexi/he-perpowers --scope project
claude plugin install screen-spec@he-perpowers --scope project
```

설치 뒤 Claude Code에서 `/screen-spec:init`을 실행해 설정 파일을 만든다.

## 문서

- [화면 기획 저장 규칙](plugins/screen-spec/docs/storage-rules.md)
- [화면 모델 형식](plugins/screen-spec/docs/screen-model.md)
- [screen-spec 설치와 배포, 화면 뷰어(render) 사용법](plugins/screen-spec/docs/install.md)
