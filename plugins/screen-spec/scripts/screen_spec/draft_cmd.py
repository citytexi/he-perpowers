"""`screen-spec draft`: 승인 전 초안(`drafts/<앱>/<화면ID>_<화면이름>/`)을 다룬다.

  screen-spec draft bump <초안 폴더> [--root .]

초안 파일명은 `raw/`와 같다. 출력 줄은 한 줄에 하나, 탭 구분, 첫 칸이 종류다.
이 명령은 파일을 쓰거나 지우지 않는다.
"""
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import levels, outfile, yamlio
from .lint import screens
from .model import changes
from .model.normal import normalize

DRAFTS = "drafts"
RAW = "raw"


def _nfc(s):
    return unicodedata.normalize("NFC", s)


class DraftError(Exception):
    """초안 폴더를 해석할 수 없다. args[0]은 메시지 한 줄, rel은 문제 경로."""

    def __init__(self, rel, message):
        super().__init__(message)
        self.rel = rel


@dataclass(frozen=True)
class Draft:
    rel: str                       # "drafts/<앱>/<폴더>/" (NFC)
    app: str
    folder: str
    screen_id: str
    name: str
    version: tuple
    md: str                        # 초안 문서 파일명
    model: str                     # 초안 모델 파일명

    @property
    def raw_dir(self):
        return f"{RAW}/{self.app}/{self.folder}/"

    @property
    def md_rel(self):
        return self.rel + self.md

    @property
    def model_rel(self):
        return self.rel + self.model

    @property
    def raw_md(self):
        return self.raw_dir + self.md

    @property
    def raw_model(self):
        return self.raw_dir + self.model


def _real(root, rel):
    """NFC 상대 경로를 실제 디렉터리 항목 이름으로 풀어 Path를 낸다. 없으면 None. 파일시스템의 정규화 방식과 무관하게 찾는다."""
    path = Path(root)
    for part in rel.split("/"):
        if not part:
            continue
        hit = next((e for e in _entries(path) if _nfc(e) == part), None)
        if hit is None:
            return None
        path = path / hit
    return path


def _entries(path):
    try:
        return sorted(p.name for p in path.iterdir())
    except OSError:
        return []


def _relative(root, arg):
    """인자를 루트 기준 NFC 상대 경로로. 절대 경로는 루트 아래여야 한다."""
    p = Path(arg)
    if p.is_absolute():
        try:
            p = p.resolve().relative_to(Path(root).resolve())
        except ValueError:
            return _nfc(arg)
    return _nfc(p.as_posix())


def load_draft(root, arg):
    rel = _relative(root, arg).rstrip("/") + "/"
    parts = rel.rstrip("/").split("/")
    if len(parts) != 3 or parts[0] != DRAFTS or not screens.APP_RE.fullmatch(parts[1]) \
            or not screens.is_screen_folder(parts[2]):
        raise DraftError(rel, f"{DRAFTS}/<앱>/<화면ID>_<화면이름>/ 모양이 아니다")
    folder_path = _real(root, rel)
    if folder_path is None or not folder_path.is_dir():
        raise DraftError(rel, "초안 폴더가 없다")
    app, folder = parts[1], parts[2]
    screen_id, name = screens.parse_folder(folder)
    found = {}   # 버전 -> {kind: 파일명}
    for entry in _entries(folder_path):
        parsed = screens.parse_file(_nfc(entry))
        if parsed and parsed[0] == screen_id and parsed[1] == name:
            found.setdefault(parsed[2], {})[parsed[3]] = _nfc(entry)
    if len(found) != 1:
        raise DraftError(rel, "화면 파일이 정확히 한 버전이어야 한다" +
                         (f" (찾은 버전 {len(found)}개)" if found else " (없다)"))
    (version, kinds), = found.items()
    if set(kinds) != {"md", "model"}:
        raise DraftError(rel, f"{screens.version_label(version)}의 문서(.md)와 화면 모델(.screen.yaml)이 한 쌍이어야 한다")
    return Draft(rel, app, folder, screen_id, name, version, kinds["md"], kinds["model"])


def parent_of(root, draft):
    """raw/의 같은 화면 폴더에서 화면 모델이 있는 가장 큰 버전과 그 모델 경로. 없으면 (None, None)."""
    raw_path = _real(root, draft.raw_dir)
    if raw_path is None or not raw_path.is_dir():
        return None, None
    best = None
    for entry in _entries(raw_path):
        parsed = screens.parse_file(_nfc(entry))
        if parsed and parsed[0] == draft.screen_id and parsed[1] == draft.name and parsed[3] == "model":
            if best is None or parsed[2] > best[0]:
                best = (parsed[2], draft.raw_dir + _nfc(entry))
    return best if best else (None, None)


def _load_model(root, rel):
    """정규화까지 해 본 화면 모델 dict. 읽거나 정규화할 수 없으면 ValueError(메시지 한 줄)."""
    path = _real(root, rel)
    try:
        value = yamlio.load_text_strict(path.read_text(encoding="utf-8"))
    except Exception as exc:   # 파일 없음, 인코딩, YAML 문법, 중복 키
        raise ValueError(outfile.exc_line(exc)) from exc
    if not isinstance(value, dict):
        raise ValueError("최상위가 매핑이 아니다")
    try:
        normalize(value)
    except ValueError as exc:
        raise ValueError(f"화면 모델을 정규화할 수 없다: {outfile.exc_line(exc)}") from exc
    return value


def _error(where, message):
    return [outfile.line(levels.ERROR, where, message)], 1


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
    parent, parent_rel = parent_of(root, draft)
    pmodel = None
    if parent is not None:
        try:
            pmodel = _load_model(root, parent_rel)
        except ValueError as exc:
            return _error(parent_rel, str(exc))
    version, ids = changes.compute(model, pmodel, parent)
    return [outfile.line("버전", screens.version_label(version)), outfile.line("바뀐 ID", ids)], 0
