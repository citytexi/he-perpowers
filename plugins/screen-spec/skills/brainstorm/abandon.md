# 기획을 버릴 때

brainstorm 스킬에서 사용자가 기획을 그만둘 때 따르는 절차다.

사용자가 기획을 그만두면 `registered`의 ID 중 `git show HEAD:./screen-ids.yaml`에 없는 것만 등록부에서 되돌린다. 이 명령은 위키 루트에서 `-C` 없이 그대로 실행한다(`git -C <폴더> show`처럼 바꾸지 않는다). 위키 루트는 `screen-spec.config.yaml`이 있는 폴더다. `./`가 있어야 위키 루트가 git 저장소의 하위 폴더일 때도 그 폴더의 등록부를 본다. `./` 없이 실행하면 저장소 최상위의 등록부를 찾다가 실패하고, 이를 HEAD에 등록부가 없는 것으로 읽어 커밋된 ID까지 되돌리게 된다. HEAD에 등록부가 없으면(커밋이 없는 저장소 포함) `registered` 전부가 대상이다. 커밋된 ID는 지우지 않는다. 옛 버전 문서가 그 ID를 계속 가리키기 때문이다(`storage-rules.md` "화면 ID 등록부"). 되돌릴 ID를 보여 주고 확인받는다. 확인되면 작업 트리 `screen-ids.yaml`에서 그 ID를 지우고(바뀐 줄은 `git diff screen-ids.yaml`로 보여 줄 수 있다) 초안 폴더를 `rm -r drafts/<앱>/<화면ID>_<화면이름>`으로 지운다.
