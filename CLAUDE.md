# he-perpowers

## 브랜치 정책: git flow

- `main`: 배포된 코드. 릴리스·핫픽스 머지와 `vX.Y.Z` 태그만 들어간다.
- `develop`: 통합 브랜치이자 GitHub 기본 브랜치. 새 PR은 기본으로 여기로 간다.
- 모든 변경은 작업 브랜치에서 PR로 들어간다. 그래야 변경마다 리뷰와 CI를 거치고, `main`에는 릴리스 단위로만 코드가 들어간다.
- PR이 머지되면 원격 head 브랜치는 자동 삭제된다(저장소 설정).

브랜치를 만들거나, 커밋·PR·머지·릴리스·핫픽스·태그 작업을 하기 전에 `git-flow` 스킬(`.claude/skills/git-flow/SKILL.md`)을 따른다.

## 커밋

- Conventional Commits 형식: `feat:`, `fix:`, `docs:`, `chore:`, `refactor:`, `test:`.
- 푸시, PR 생성, 머지, 태그 푸시는 다른 사람에게 보이고 되돌리기 어렵다. 사용자가 요청한 범위까지만 한다.
