"""초안 폴더 해석: 폴더 모양 검사, 초안 파일 쌍과 raw/ 부모 찾기, 모델 읽기."""
import contextlib
from dataclasses import dataclass
from pathlib import Path

from . import compat, fsutil, levels, outfile, yamlio
from .model.schema import READABLE_SCHEMA_VERSIONS, SCHEMA_CHECKED, SCHEMA_VERSION
from .lint import screens
from .lint import core as lint_core
from .model.normal import normalize

DRAFTS = "drafts"
RAW = "raw"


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


def real(root, rel):
    """NFC 상대 경로를 실제 디렉터리 항목 이름으로 풀어 Path를 낸다. 없으면 None. 파일시스템의 정규화 방식과 무관하게 찾는다."""
    path = Path(root)
    for part in rel.split("/"):
        if not part:
            continue
        hit = next((e for e in _entries(path) if fsutil.nfc(e) == part), None)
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
            return fsutil.nfc(arg)
    return fsutil.nfc(p.as_posix())


def resolve_folder(root, arg):
    """초안 폴더 인자를 (rel, 실제 Path, 앱, 폴더 이름)으로. 모양이 다르거나 폴더가 없으면 DraftError(rel).

    load_draft와 draft progress가 같은 규칙으로 폴더를 해석한다. 초안 파일 한 쌍은 보지 않는다.
    """
    rel = _relative(root, arg).rstrip("/") + "/"
    parts = rel.rstrip("/").split("/")
    if len(parts) != 3 or parts[0] != DRAFTS or not screens.APP_RE.fullmatch(parts[1]) \
            or not screens.is_screen_folder(parts[2]):
        raise DraftError(rel, f"{DRAFTS}/<앱>/<화면ID>_<화면이름>/ 모양이 아니다")
    folder_path = real(root, rel)
    if folder_path is None or not folder_path.is_dir():
        raise DraftError(rel, "초안 폴더가 없다")
    return rel, folder_path, parts[1], parts[2]


def load_draft(root, arg):
    rel, folder_path, app, folder = resolve_folder(root, arg)
    screen_id, name = screens.parse_folder(folder)
    found = {}   # 버전 -> {kind: 파일명}
    for entry in _entries(folder_path):
        parsed = screens.parse_file(fsutil.nfc(entry))
        if parsed and parsed[0] == screen_id and parsed[1] == name:
            found.setdefault(parsed[2], {})[parsed[3]] = fsutil.nfc(entry)
    if len(found) != 1:
        raise DraftError(rel, "화면 파일이 정확히 한 버전이어야 한다" +
                         (f" (찾은 버전 {len(found)}개)" if found else " (없다)"))
    (version, kinds), = found.items()
    if set(kinds) != {"md", "model"}:
        raise DraftError(rel, f"{screens.version_label(version)}의 문서(.md)와 화면 모델(.screen.yaml)이 한 쌍이어야 한다")
    return Draft(rel, app, folder, screen_id, name, version, kinds["md"], kinds["model"])


_listing = None   # listing_once 안에서만: (해석한 루트, 목록)


@contextlib.contextmanager
def listing_once(root):
    """이 블록 안에서 root의 listed_files를 한 번만 계산하고 같은 목록을 돌려준다.

    save 사전 검사는 check·bump·parent_of가 각자 목록을 부른다. 검사는 실제 트리를 바꾸지 않으므로 목록이 같다.
    check·bump의 호출 모양은 그대로 둔다.
    """
    global _listing
    outer = _listing
    _listing = (Path(root).resolve(), None)
    try:
        yield
    finally:
        _listing = outer


def listed_files(root):
    """lint가 검사 대상으로 보는 파일 목록: 루트 기준 NFC posix 경로의 frozenset. lint의 `collect_files`를 그대로 불러 같은 목록을 낸다."""
    global _listing
    key = Path(root).resolve() if _listing is not None else None
    if key is not None and _listing[0] == key and _listing[1] is not None:
        return _listing[1]
    files = frozenset(fsutil.nfc(n) for n in lint_core.collect_files(root))
    if key is not None and _listing[0] == key:
        _listing = (key, files)
    return files


def _listed_entries(root, draft, files):
    """draft.raw_dir 아래 항목 중 lint 파일 목록(files, 없으면 계산)에 든 것의 실제 이름. 폴더가 없으면 None."""
    raw_path = real(root, draft.raw_dir)
    if raw_path is None or not raw_path.is_dir():
        return None
    if files is None:
        files = listed_files(root)
    return [e for e in _entries(raw_path) if fsutil.nfc(draft.raw_dir + e) in files]


def parent_of(root, draft, files=None):
    """raw/의 같은 화면 폴더에서 가장 큰 버전과 그 모델 경로. 없으면 (None, None).

    lint의 부모 규칙과 같다: 모델 없이 문서(.md)만 있어도 가장 큰 버전이 기준이다.
    그 버전에 모델 파일이 없으면 DraftError(그 버전 문서 경로)를 올린다.
    lint와 같은 파일 목록(files, 없으면 계산)에 든 파일만 본다. git이 무시하는 파일은 부모가 아니다.
    """
    entries = _listed_entries(root, draft, files)
    if entries is None:
        return None, None
    found = {}   # 버전 -> {kind: 경로}
    for entry in entries:
        parsed = screens.parse_file(fsutil.nfc(entry))
        if parsed and parsed[0] == draft.screen_id and parsed[1] == draft.name:
            found.setdefault(parsed[2], {})[parsed[3]] = draft.raw_dir + fsutil.nfc(entry)
    if not found:
        return None, None
    version = max(found)
    kinds = found[version]
    if "model" not in kinds:
        raise DraftError(kinds["md"], f"부모 {screens.version_label(version)}의 화면 모델(.screen.yaml)이 없다")
    return version, kinds["model"]


def _saved(root, draft, files=None):
    """초안 파일명이 이미 raw/에 있으면 DraftError(초안 폴더). 이미 저장한 초안은 검사하지 않는다. 파일 목록은 parent_of와 같다."""
    entries = _listed_entries(root, draft, files)
    if entries is None:
        return
    names = {fsutil.nfc(e) for e in entries}
    if {draft.md, draft.model} & names:
        raise DraftError(draft.rel, f"{screens.version_label(draft.version)}은 이미 {draft.raw_dir}에 저장돼 있다")


def _load_model(root, rel, draft=False):
    """정규화까지 해 본 화면 모델 dict. 읽거나 정규화할 수 없으면 ValueError(메시지 한 줄).

    draft면 정규화 전에 초안의 schema_version을 검사한다. 정규화는 모르는 버전에서 업데이트 안내 없이 실패한다.
    """
    path = real(root, rel)
    try:
        value = yamlio.load_text_strict(path.read_text(encoding="utf-8"))
    except Exception as exc:   # 파일 없음, 인코딩, YAML 문법, 중복 키
        raise ValueError(outfile.exc_line(exc)) from exc
    if not isinstance(value, dict):
        raise ValueError("최상위가 매핑이 아니다")
    message = _schema_error(value) if draft else None
    if message:
        raise ValueError(message)
    try:
        normalize(value)
    except ValueError as exc:
        raise ValueError(f"화면 모델을 정규화할 수 없다: {outfile.exc_line(exc)}") from exc
    return value


def _schema_error(value):
    """초안 모델의 schema_version이 0.2나 0.3이 아니면 메시지, 맞으면 None."""
    version = value.get("schema_version") if isinstance(value, dict) else None
    if version in SCHEMA_CHECKED:
        return None
    key = compat.schema_key(version)
    if key is not None and key > max(compat.schema_key(v) for v in READABLE_SCHEMA_VERSIONS):
        return compat.check_schema_value(version, "")[0][2]
    return f'schema_version이 "0.2"나 "0.3"이 아니다. 새 초안 모델은 {SCHEMA_VERSION}으로 쓴다'


def _error(where, message):
    return [outfile.line(levels.ERROR, where, message)], 1


def ensure_dir(base, rel):
    """rel의 각 단계를 NFC가 같은 기존 항목으로 따라가고, 없으면 NFC 이름으로 만든다."""
    path = Path(base)
    for part in rel.split("/"):
        if not part:
            continue
        hit = next((e for e in _entries(path) if fsutil.nfc(e) == part), None)
        path = path / (hit or part)
        if hit is None:
            path.mkdir()
    return path
