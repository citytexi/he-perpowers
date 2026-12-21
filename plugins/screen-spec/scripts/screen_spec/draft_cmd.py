"""`screen-spec draft`: 승인 전 초안(`drafts/<앱>/<화면ID>_<화면이름>/`)을 다룬다.

  screen-spec draft check <초안 폴더> [--root .]
  screen-spec draft bump <초안 폴더> [--root .]
  screen-spec draft progress <초안 폴더> [--root .]   (draft_progress.py)

초안 파일명은 `raw/`와 같다. 출력 줄은 한 줄에 하나, 탭 구분, 첫 칸이 종류다(검사 줄은 lint 형식).
두 명령 모두 실제 저장소에 파일을 쓰거나 지우지 않는다. check는 임시 폴더의 격리 사본에만 쓴다.
초안 모델의 schema_version은 "0.2"나 "0.3"이어야 한다(새 모델은 0.3). 부모는 0.1이어도 된다.
"""
from . import outfile
from .lint import screens
from .model import changes
# 다른 모듈과 테스트가 draft_cmd로 부르는 이름을 그대로 내보낸다
from .draft_folder import (Draft, DraftError, _error, _load_model, _saved, _schema_error,
                           ensure_dir, listed_files, load_draft, parent_of, real)
from .draft_check import MODEL_SUFFIX, SOURCES, _source_page, _supersede, check, overlay


def bump(root, arg):
    """(출력 줄, 종료 코드). 성공이면 `버전`·`바뀐 ID` 두 줄."""
    try:
        draft = load_draft(root, arg)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    try:
        model = _load_model(root, draft.model_rel)
    except ValueError as exc:
        return _error(draft.model_rel, str(exc))
    message = _schema_error(model)
    if message:
        return _error(draft.model_rel, message)
    try:
        files = listed_files(root)
        _saved(root, draft, files)
        parent, parent_rel = parent_of(root, draft, files)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    pmodel = None
    if parent is not None:
        try:
            pmodel = _load_model(root, parent_rel)
        except ValueError as exc:
            return _error(parent_rel, str(exc))
    version, ids = changes.compute(model, pmodel, parent)
    return [outfile.line("버전", screens.version_label(version)), outfile.line("바뀐 ID", ids)], 0
