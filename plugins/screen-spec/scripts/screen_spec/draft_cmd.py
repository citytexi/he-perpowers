"""`screen-spec draft`: 승인 전 초안(`drafts/<앱>/<화면ID>_<화면이름>/`)을 다룬다.

  screen-spec draft check <초안 폴더> [--root .]
  screen-spec draft bump <초안 폴더> [--root .]

초안 파일명은 `raw/`와 같다. 출력 줄은 한 줄에 하나, 탭 구분, 첫 칸이 종류다(검사 줄은 lint 형식).
두 명령 모두 실제 저장소에 파일을 쓰거나 지우지 않는다. check는 임시 폴더의 격리 사본에만 쓴다.
초안 모델의 schema_version은 "0.2"여야 한다(새 모델은 0.2). 부모는 0.1이어도 된다.
"""
import contextlib
import dataclasses
import datetime
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import levels, lint, outfile, yamlio
from .model.schema import SCHEMA_VERSION
from .lint import screens
from .model import changes, flowmap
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
    """raw/의 같은 화면 폴더에서 가장 큰 버전과 그 모델 경로. 없으면 (None, None).

    lint의 부모 규칙과 같다: 모델 없이 문서(.md)만 있어도 가장 큰 버전이 기준이다.
    그 버전에 모델 파일이 없으면 DraftError(그 버전 문서 경로)를 올린다.
    """
    raw_path = _real(root, draft.raw_dir)
    if raw_path is None or not raw_path.is_dir():
        return None, None
    found = {}   # 버전 -> {kind: 경로}
    for entry in _entries(raw_path):
        parsed = screens.parse_file(_nfc(entry))
        if parsed and parsed[0] == draft.screen_id and parsed[1] == draft.name:
            found.setdefault(parsed[2], {})[parsed[3]] = draft.raw_dir + _nfc(entry)
    if not found:
        return None, None
    version = max(found)
    kinds = found[version]
    if "model" not in kinds:
        raise DraftError(kinds["md"], f"부모 {screens.version_label(version)}의 화면 모델(.screen.yaml)이 없다")
    return version, kinds["model"]


def _saved(root, draft):
    """초안 파일명이 이미 raw/에 있으면 DraftError(초안 폴더). 이미 저장한 초안은 검사하지 않는다."""
    raw_path = _real(root, draft.raw_dir)
    if raw_path is None or not raw_path.is_dir():
        return
    names = {_nfc(e) for e in _entries(raw_path)}
    if {draft.md, draft.model} & names:
        raise DraftError(draft.rel, f"{screens.version_label(draft.version)}은 이미 {draft.raw_dir}에 저장돼 있다")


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


def _schema_error(value):
    """초안 모델의 schema_version이 "0.2"가 아니면 메시지, 맞으면 None."""
    if isinstance(value, dict) and value.get("schema_version") == SCHEMA_VERSION:
        return None
    return f'schema_version이 "{SCHEMA_VERSION}"이 아니다. 초안 모델은 {SCHEMA_VERSION}으로 쓴다'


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
    message = _schema_error(model)
    if message:
        return _error(draft.model_rel, message)
    try:
        _saved(root, draft)
        parent, parent_rel = parent_of(root, draft)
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


# 격리 사본에 옮기는 대상 저장소 항목. 없으면 건너뛴다
OVERLAY_ITEMS = ("screen-spec.config.yaml", lint.core.REGISTRY_FILE, RAW, "wiki")
SOURCES = "wiki/sources"
TEMP_PREFIX = "screen-spec-draft-"
GIT_ONLY_RULES = ("SS-16",)   # 격리 사본은 git 저장소가 아니다
MODEL_SUFFIX = ".screen.yaml"


def _skip_links(directory, names):
    return [n for n in names if os.path.islink(os.path.join(directory, n))]


def _ensure_dir(base, rel):
    """rel의 각 단계를 NFC가 같은 기존 항목으로 따라가고, 없으면 NFC 이름으로 만든다."""
    path = Path(base)
    for part in rel.split("/"):
        if not part:
            continue
        hit = next((e for e in _entries(path) if _nfc(e) == part), None)
        path = path / (hit or part)
        if hit is None:
            path.mkdir()
    return path


def _target(base, rel):
    """rel 파일의 실제 Path. 있으면 NFC가 같은 기존 항목, 없으면 부모 폴더를 만들고 NFC 이름."""
    folder, _, name = rel.rpartition("/")
    parent = _ensure_dir(base, folder)
    hit = next((e for e in _entries(parent) if _nfc(e) == name), None)
    return parent / (hit or name)


def _source_page(draft, parent_stem=None):
    """ingest가 만들 sources 페이지의 최소 모양. 부모 페이지를 바꿨으면 짝이 맞게 supersedes를 적는다."""
    back = f"supersedes: [{parent_stem}]\n" if parent_stem else ""
    return (f"---\ntags: [source]\nsources: [{draft.md}, {draft.model}]\n"
            f"updated: {datetime.date.today().isoformat()}\nstatus: current\n{back}---\n\n# draft check\n")


_FRONT = re.compile(r"\A---\r?\n(.*?)^---[ \t]*$", re.S | re.M)


def _supersede(text, stem):
    """프론트매터의 status를 superseded로, 바로 뒤에 superseded_by: [<stem>]. 프론트매터가 없으면 그대로."""
    m = _FRONT.match(text)
    if m is None:
        return text
    lines = m.group(1).splitlines(keepends=True)
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    lines = [ln for ln in lines if not ln.startswith("superseded_by:")]
    at = next((n for n, ln in enumerate(lines) if ln.startswith("status:")), None)
    if at is None:
        lines.append("status: superseded" + eol)
        at = len(lines) - 1
    else:
        lines[at] = "status: superseded" + eol
    lines.insert(at + 1, f"superseded_by: [{stem}]" + eol)   # wiki-conventions의 stem 목록 형식
    return text[:m.start(1)] + "".join(lines) + text[m.end(1):]


def overlay(root, draft, dest):
    """dest에 "초안을 저장하고 정리까지 끝난 상태"의 사본을 만든다. 심볼릭 링크는 따라가지도 옮기지도 않는다."""
    root, dest = Path(root), Path(dest)
    for name in OVERLAY_ITEMS:
        src = root / name
        if src.is_symlink() or not src.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, dest / name, symlinks=True, ignore=_skip_links)
        else:
            shutil.copy2(src, dest / name)
    raw_dir = _ensure_dir(dest, draft.raw_dir)
    for name in (draft.md, draft.model):
        target = next((raw_dir / e for e in _entries(raw_dir) if _nfc(e) == name), raw_dir / name)
        shutil.copyfile(_real(root, draft.rel + name), target)
    stem = draft.md[:-len(".md")]
    parent_stem = _supersede_parent(root, draft, dest, stem)
    _target(dest, f"{SOURCES}/{stem}.md").write_text(_source_page(draft, parent_stem), encoding="utf-8")


def _supersede_parent(root, draft, dest, stem):
    """dest의 부모 sources 페이지를 superseded로 바꾸고 부모 stem을 낸다. 부모나 그 페이지가 없거나 읽을 수 없으면 None."""
    _parent, parent_rel = parent_of(root, draft)
    if parent_rel is None:
        return None
    parent_stem = parent_rel.rsplit("/", 1)[-1][:-len(MODEL_SUFFIX)]
    page = _real(dest, f"{SOURCES}/{parent_stem}.md")
    if page is None or not page.is_file():
        return None   # 정리 안 된 부모는 save가 막는다
    try:
        text = page.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    page.write_bytes(_supersede(text, stem).encode("utf-8"))
    return parent_stem


@contextlib.contextmanager
def _git_ceiling(parent):
    """격리 사본이 임시 폴더가 든 다른 git 저장소의 일부로 보이지 않게 GIT_CEILING_DIRECTORIES를 잠시 parent로 둔다.

    git이 parent 위로 올라가 저장소를 찾지 못하므로 사본은 git 저장소가 아닌 것으로 검사된다.
    """
    name = "GIT_CEILING_DIRECTORIES"
    old = os.environ.get(name)
    os.environ[name] = str(parent)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = old


def _involves(alert, sid):
    return alert.rule == "SM-02" and (alert.text.startswith(f"{sid} → ") or f" → {sid}:" in alert.text)


def check(root, arg):
    """(출력 줄, 종료 코드). 초안 한 쌍과 등록부의 lint 줄, 초안 화면이 관련된 SM-02 줄."""
    try:
        draft = load_draft(root, arg)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    try:
        # 모델을 읽을 수 없는 초안은 lint가 보고하므로 여기서는 읽은 모델의 schema_version만 본다
        try:
            model = yamlio.load_text_strict(_real(root, draft.model_rel).read_text(encoding="utf-8"))
        except Exception:   # noqa: BLE001 - 읽기 오류는 lint가 낸다
            model = None
        if model is not None:
            message = _schema_error(model)
            if message:
                return _error(draft.model_rel, message)
        _saved(root, draft)
        parent_of(root, draft)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    # 초안 한 쌍과 그 상위 폴더(raw/, raw/<앱>/, 화면 폴더) 경로의 줄은 초안 탓일 수 있으므로 drafts 경로로 낸다.
    # 예: 설정에 없는 앱은 lint가 raw/<앱>/에 SS-00을 낸다. 다른 화면·다른 앱 경로의 줄은 내지 않는다.
    # 이 remap은 lint가 낸 줄을 초안 경로로 옮기는 것이다. 플러그인 내부 오류(LINT-ERR)는 경로와 상관없이 그대로 전한다
    remap = {draft.raw_md: draft.md_rel, draft.raw_model: draft.model_rel, draft.raw_dir: draft.rel,
             f"{RAW}/{draft.app}/": f"{DRAFTS}/{draft.app}/", f"{RAW}/": f"{DRAFTS}/",
             lint.core.REGISTRY_FILE: lint.core.REGISTRY_FILE}
    with tempfile.TemporaryDirectory(prefix=TEMP_PREFIX) as tmp:
        dest = Path(tmp).resolve()
        overlay(root, draft, dest)
        with _git_ceiling(dest.parent):
            issues = lint.run(dest)
            fm = flowmap.build(lint.build_context(dest, None))
    out = []
    for issue in issues:
        path = _nfc(issue.path)
        if issue.rule == lint.core.INTERNAL:
            out.append(dataclasses.replace(issue, path=remap.get(path, issue.path)))
        elif path in remap and issue.rule not in GIT_ONLY_RULES:
            out.append(dataclasses.replace(issue, path=remap[path]))
    for alert in (fm.alerts if fm is not None else ()):
        if _involves(alert, draft.screen_id):
            issue = flowmap.to_issue(alert)
            out.append(dataclasses.replace(issue, path=remap.get(_nfc(issue.path), issue.path)))
    out = sorted(dict.fromkeys(out), key=lint.sort_key)
    return [lint.format_issue(i) for i in out], 1 if any(i.level == levels.ERROR for i in out) else 0
