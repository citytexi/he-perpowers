"""초안 check: 격리 사본(overlay)을 만들어 lint를 돌리고 초안 줄만 추린다."""
import contextlib
import dataclasses
import datetime
import os
import re
import shutil
import tempfile
from pathlib import Path

from . import draft_na, fsutil, levels, lint, outfile, yamlio
from .model import flowmap
from .draft_folder import (DRAFTS, RAW, DraftError, _entries, _error, _saved,
                           _schema_error, ensure_dir, listed_files, load_draft, parent_of, real)

# 격리 사본에 옮기는 대상 저장소 항목. 없으면 건너뛴다
OVERLAY_ITEMS = ("screen-spec.config.yaml", lint.core.REGISTRY_FILE, RAW, "wiki")
SOURCES = "wiki/sources"
TEMP_PREFIX = "screen-spec-draft-"
GIT_ONLY_RULES = ("SS-16",)   # 격리 사본은 git 저장소가 아니다
MODEL_SUFFIX = ".screen.yaml"


def _skip_links(directory, names):
    return [n for n in names if os.path.islink(os.path.join(directory, n))]


def _target(base, rel):
    """rel 파일의 실제 Path. 있으면 NFC가 같은 기존 항목, 없으면 부모 폴더를 만들고 NFC 이름."""
    folder, _, name = rel.rpartition("/")
    parent = ensure_dir(base, folder)
    hit = next((e for e in _entries(parent) if fsutil.nfc(e) == name), None)
    return parent / (hit or name)


def _source_page(draft, parent_stem=None):
    """ingest가 만들 sources 페이지의 최소 모양. 부모 페이지를 바꿨으면 짝이 맞게 supersedes를 적는다."""
    back = f"supersedes: [{parent_stem}]\n" if parent_stem else ""
    return (f"---\ntags: [source]\nsources: [{draft.md}, {draft.model}]\n"
            f"updated: {datetime.date.today().isoformat()}\nstatus: current\n{back}---\n\n# draft check\n")


_FRONT = re.compile(r"\A---\r?\n(.*?)^---[ \t\r]*$", re.S | re.M)


def _drop_key(lines, key):
    """key로 시작하는 줄을 지운다. 바로 뒤에 이어지는 블록 목록 항목(들여쓴 줄이나 같은 칸의 `-` 줄)도 함께 지운다."""
    out, skipping = [], False
    for ln in lines:
        if ln.startswith(key):
            skipping = True
        elif skipping and (ln[:1] in (" ", "\t") or ln.lstrip(" \t").startswith("-")):
            continue
        else:
            skipping = False
            out.append(ln)
    return out


def _supersede(text, stem):
    """프론트매터의 status를 superseded로, 바로 뒤에 superseded_by: [<stem>]. 프론트매터가 없으면 그대로."""
    m = _FRONT.match(text)
    if m is None:
        return text
    lines = m.group(1).splitlines(keepends=True)
    eol = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    lines = _drop_key(lines, "superseded_by:")
    at = next((n for n, ln in enumerate(lines) if ln.startswith("status:")), None)
    if at is None:
        lines.append("status: superseded" + eol)
        at = len(lines) - 1
    else:
        lines[at] = "status: superseded" + eol
    lines.insert(at + 1, f"superseded_by: [{stem}]" + eol)   # wiki-conventions의 stem 목록 형식
    return text[:m.start(1)] + "".join(lines) + text[m.end(1):]


def _skip_unlisted(root, files):
    """copytree ignore 콜백: 심볼릭 링크와, raw/·wiki/의 숨김이 아닌 파일 중 lint 파일 목록(files)에 없는 것을 건너뛴다."""
    def ignore(directory, names):
        skip = set(_skip_links(directory, names))
        base = os.path.relpath(directory, root).replace(os.sep, "/")
        for n in names:
            rel = fsutil.nfc(f"{base}/{n}")
            if n not in skip and not any(p.startswith(".") for p in rel.split("/")) \
                    and not os.path.isdir(os.path.join(directory, n)) and rel not in files:
                skip.add(n)
        return skip
    return ignore


def overlay(root, draft, dest, files=None):
    """dest에 "초안을 저장하고 정리까지 끝난 상태"의 사본을 만든다. 심볼릭 링크는 따라가지도 옮기지도 않는다.

    raw/·wiki/는 lint 파일 목록(files, 없으면 계산)에 든 파일만 옮긴다. 숨김 파일은 lint가 직접 읽는 것이 있어 그대로 옮긴다.
    """
    root, dest = Path(root), Path(dest)
    if files is None:
        files = listed_files(root)
    for name in OVERLAY_ITEMS:
        src = root / name
        if src.is_symlink() or not src.exists():
            continue
        if src.is_dir():
            ignore = _skip_unlisted(root, files) if name in (RAW, "wiki") else _skip_links
            shutil.copytree(src, dest / name, symlinks=True, ignore=ignore)
        else:
            shutil.copy2(src, dest / name)
    raw_dir = ensure_dir(dest, draft.raw_dir)
    for name in (draft.md, draft.model):
        target = next((raw_dir / e for e in _entries(raw_dir) if fsutil.nfc(e) == name), raw_dir / name)
        shutil.copyfile(real(root, draft.rel + name), target)
    stem = draft.md[:-len(".md")]
    parent_stem = _supersede_parent(root, draft, dest, stem, files)
    _target(dest, f"{SOURCES}/{stem}.md").write_text(_source_page(draft, parent_stem), encoding="utf-8")


def _supersede_parent(root, draft, dest, stem, files=None):
    """dest의 부모 sources 페이지를 superseded로 바꾸고 부모 stem을 낸다. 부모나 그 페이지가 없거나 읽을 수 없으면 None."""
    _parent, parent_rel = parent_of(root, draft, files)
    if parent_rel is None:
        return None
    parent_stem = parent_rel.rsplit("/", 1)[-1][:-len(MODEL_SUFFIX)]
    page = real(dest, f"{SOURCES}/{parent_stem}.md")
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


def _root_relative(root, filename):
    """filename이 root 아래면 루트 기준 NFC 상대 경로(posix), 아니면 None. 사본(임시 폴더) 쪽 경로는 None이다."""
    if not filename:
        return None
    path = Path(os.path.abspath(os.fsdecode(filename)))
    for base in (Path(os.path.abspath(root)), Path(root).resolve()):
        try:
            return fsutil.nfc(path.relative_to(base).as_posix())
        except ValueError:
            continue
    return None


def check(root, arg):
    """(출력 줄, 종료 코드). 초안 한 쌍과 등록부의 lint 줄, 초안 화면이 관련된 SM-02 줄, na 범주의 DC 줄."""
    try:
        draft = load_draft(root, arg)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    try:
        # 모델을 읽을 수 없는 초안은 lint가 보고하므로 여기서는 읽은 모델의 schema_version만 본다
        try:
            model = yamlio.load_text_strict(real(root, draft.model_rel).read_text(encoding="utf-8"))
        except Exception:   # noqa: BLE001 - 읽기 오류는 lint가 낸다
            model = None
        if model is not None:
            message = _schema_error(model)
            if message:
                return _error(draft.model_rel, message)
        files = listed_files(root)
        _saved(root, draft, files)
        _parent, parent_rel = parent_of(root, draft, files)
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
        try:
            overlay(root, draft, dest, files)
        except OSError as exc:
            return _error(_root_relative(root, exc.filename) or draft.rel,
                          f"사본을 만들지 못했다: {outfile.exc_line(exc)}")
        with _git_ceiling(dest.parent):
            issues = lint.run(dest)
            fm = flowmap.build(lint.build_context(dest, None))
    out = []
    for issue in issues:
        path = fsutil.nfc(issue.path)
        if issue.rule == lint.core.INTERNAL:
            out.append(dataclasses.replace(issue, path=remap.get(path, issue.path)))
        elif path in remap and issue.rule not in GIT_ONLY_RULES:
            out.append(dataclasses.replace(issue, path=remap[path]))
    for alert in (fm.alerts if fm is not None else ()):
        if _involves(alert, draft.screen_id):
            issue = flowmap.to_issue(alert)
            out.append(dataclasses.replace(issue, path=remap.get(fsutil.nfc(issue.path), issue.path)))
    # progress.yaml은 사본에 없고 lint도 보지 않으므로 실제 트리에서 따로 본다
    parent_md = parent_rel[:-len(MODEL_SUFFIX)] + ".md" if parent_rel else None
    out.extend(draft_na.check(root, draft, parent_md))
    out = sorted(dict.fromkeys(out), key=lint.sort_key)
    return [lint.format_issue(i) for i in out], 1 if any(i.level == levels.ERROR for i in out) else 0
