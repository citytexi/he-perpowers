# 위키 안내

> 이 파일은 `screen-spec sync`가 만든다. 직접 고치지 않는다. 프로젝트 규칙은 `conventions.local.md`에 적는다.

이 폴더는 screen-spec 플러그인이 관리하는 위키다. `raw/`의 원본을 정리해 둔다.

- 위키 작업은 `/screen-spec:<스킬>`로 한다. 원본 정리는 `/screen-spec:ingest`, 위키에 묻기는 `/screen-spec:query`, 점검은 `/screen-spec:lint`다. 스킬이 플러그인의 운영 규칙(`docs/wiki-rules.md`)을 읽고 따른다.
- 데이터 계약은 `conventions.md`와 `conventions.local.md` 두 파일이다. 페이지의 상태, 미결, 마커가 무엇을 뜻하는지는 여기서 본다.
- 이 파일과 `conventions.md`, `templates/`는 `screen-spec sync`가 만든다. 플러그인을 업데이트한 뒤 `screen-spec sync`로 갱신한다. 바꾸고 싶은 내용은 `conventions.local.md`나 `templates.local/`에 적는다.
- `raw/`는 읽기만 한다.
