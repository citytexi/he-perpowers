"""`screen-spec save`: 승인된 초안 한 쌍을 `raw/<앱>/<화면 폴더>/`에 저장한다.

  screen-spec save <초안 폴더> [--root .] [--check]

`raw/<앱>/`에 쓰는 유일한 길이다. 쓰기 전에 사전 검사(`preflight`)를 모두 통과해야 한다.
`--check`는 사전 검사만 하고 `생성 예정` 줄을 낸다. 아무것도 쓰거나 지우지 않는다.
출력 줄은 한 줄에 하나, 탭 구분이다(검사 줄은 lint 형식). 오류 줄이 하나라도 있으면 종료 코드 1.

쓰기는 새 파일만 만든다(O_EXCL). 쓰다가 실패하면 이번 호출이 만든 파일과 폴더만 지운다.
저장에 성공하면 초안 문서·모델·progress.yaml을 지우고, 비었으면 초안 폴더도 지운다.
"""
import os
import stat
import unicodedata
from pathlib import Path

from . import draft_cmd, draft_folder, fsutil, josa, levels, outfile
from .lint import screens, specdoc


def claimed_ids(text):
    """기획 문서 개정 이력 마지막 행 `바뀐 ID` 칸의 백틱 안 값을 `, `로 나눈 집합. 읽을 수 없으면 None."""
    rows, _err = specdoc.history_table(specdoc.parse(text))
    if not rows:
        return None
    cell = rows[-1][3].strip()
    if len(cell) < 3 or not (cell.startswith("`") and cell.endswith("`")):
        return None
    value = cell[1:-1]
    if not value or "`" in value:
        return None
    return frozenset(value.split(", "))


def _fail(lines, where, message):
    return None, lines + [outfile.line(levels.ERROR, where, message)]


def _field(lines, kind):
    for ln in lines:
        head, _, rest = ln.partition("\t")
        if head == kind:
            return rest
    return None


def _read_doc(root, draft):
    path = draft_cmd.real(root, draft.md_rel)
    if path is None:
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def preflight(root, arg):
    """사전 검사 네 가지를 순서대로. 통과하면 (draft, 검사 줄), 실패하면 (None, 줄 + 오류 줄).

    처음 실패한 곳에서 멈춘다. 쓰기는 호출한 쪽이 한다.
    lint 파일 목록은 listing_once로 한 번만 계산한다.
    """
    with draft_folder.listing_once(root):
        return _preflight(root, arg)


def _preflight(root, arg):
    """`preflight`의 본체. 이 안에서 `raw/`·`wiki/`를 바꾸지 않는다.

    `listing_once`가 lint 파일 목록을 한 번만 계산하므로, 트리를 바꾸는 단계를 더하면 오래된 목록을 쓰고 오류도 나지 않는다.
    """
    try:
        draft = draft_cmd.load_draft(root, arg)
    except draft_cmd.DraftError as exc:
        return None, [outfile.line(levels.ERROR, exc.rel, exc.args[0])]

    lines, code = draft_cmd.check(root, arg)
    if code == 1:   # 오류 줄은 check 줄 안에 있다
        return None, list(lines)

    bump_lines, code = draft_cmd.bump(root, arg)
    if code == 1:
        return None, list(lines) + list(bump_lines)
    label = screens.version_label(draft.version)
    version = _field(bump_lines, "버전")
    ids = _field(bump_lines, "바뀐 ID")
    if version != label:
        return _fail(lines, draft.rel, f"초안 버전이 draft bump와 다르다(초안 {label}, draft bump {version})")
    text = _read_doc(root, draft)
    claimed = claimed_ids(text) if text is not None else None
    if claimed is None or ids is None or claimed != frozenset(ids.split(", ")):
        return _fail(lines, draft.md_rel, f"개정 이력 마지막 행의 바뀐 ID가 draft bump의 값과 다르다(draft bump: {ids})")

    # 부모 검사보다 먼저 본다: 이미 있는 같은 버전 파일이 parent_of에서 부모로 잡히기 때문이다
    for rel in (draft.raw_md, draft.raw_model):
        target = draft_cmd.real(root, rel)
        if target is not None and fsutil.exists(target):   # 끊어진 링크도 있는 것이다
            return _fail(lines, rel, "이미 있다. raw/는 덮어쓰지 않는다")

    try:
        parent, parent_rel = draft_cmd.parent_of(root, draft)
    except draft_cmd.DraftError as exc:
        return _fail(lines, exc.rel, exc.args[0])
    if parent is not None:
        stem = parent_rel.rsplit("/", 1)[-1][:-len(draft_cmd.MODEL_SUFFIX)]
        page = draft_cmd.real(root, f"{draft_cmd.SOURCES}/{stem}.md")
        if page is None or not page.is_file():
            plabel = screens.version_label(parent)
            return _fail(lines, parent_rel[:-len(draft_cmd.MODEL_SUFFIX)] + ".md",
                         f"부모 {plabel}{josa.iga(plabel)} 정리되지 않았다. ingest로 정리한 뒤 저장한다")
    return draft, list(lines)


PROGRESS = "progress.yaml"


def create(path, data):
    """path를 새로 만들고 data를 다 쓴다. 이미 있으면(끊어진 링크 포함) FileExistsError.

    쓰다가 실패하면 그 파일을 지우고 예외를 다시 올린다. 반쯤 쓴 파일을 raw/에 남기지 않기 위해서다.
    """
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, fsutil._default_mode())
    try:
        f = os.fdopen(fd, "wb")
    except BaseException:
        os.close(fd)
        _discard(path)
        raise
    try:
        with f:
            f.write(data)
    except BaseException:
        _discard(path)
        raise


def _discard(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def _names(path):
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


class _Refused(Exception):
    """쓸 위치의 한 조각이 심볼릭 링크이거나 폴더가 아니다. args = (조각 경로/, 이유)."""


class _MkdirFailed(Exception):
    """폴더를 만들지 못했다. args = (폴더 경로/, 만들지 못한 이유 줄)."""


def _ensure_dirs(root, rel_dir, made):
    """rel_dir의 각 단계를 NFC가 같은 기존 폴더로 따라가고, 없으면 NFC 이름으로 만든다. 만든 폴더는 made에 더한다.

    draft_cmd.ensure_dir과 같은 규칙에 링크·파일 거부를 더했다. bad_parent 뒤에 바뀐 경우를 막는다.
    """
    path, done = Path(root), []
    for part in rel_dir.strip("/").split("/"):
        done.append(part)
        hit = next((e for e in _names(path) if _nfc(e) == part), None)
        path = path / (hit or part)
        if hit is None:
            try:
                path.mkdir()
            except OSError as exc:
                raise _MkdirFailed("/".join(done) + "/", outfile.exc_line(exc))
            made.append(path)
            continue
        mode = os.lstat(path).st_mode
        if stat.S_ISLNK(mode):
            raise _Refused("/".join(done) + "/", "심볼릭 링크다")
        if not stat.S_ISDIR(mode):
            raise _Refused("/".join(done) + "/", "폴더가 아니다(같은 이름의 파일이 있다)")
    return path


def _rollback(root, files, dirs):
    """이번 호출이 만든 파일을 지우고, 만든 폴더를 깊은 것부터 비어 있을 때만 지운다. 지우지 못한 것의 오류 줄."""
    lines = []
    for path in reversed(files):
        try:
            os.unlink(path)
        except OSError as exc:
            lines.append(outfile.line(levels.ERROR, _rel(root, path), f"되돌리지 못했다: {outfile.exc_line(exc)}"))
    for path in reversed(dirs):
        try:
            os.rmdir(path)
        except OSError:
            pass   # 비어 있지 않으면 남긴다. 위에서 지우지 못한 파일이 있을 때다
    return lines


def _rel(root, path):
    return _nfc(Path(path).relative_to(root).as_posix())


def _read_one(root, src):
    """초안 파일 하나의 바이트. 못 읽으면 OSError(없으면 FileNotFoundError(src))."""
    path = draft_cmd.real(root, src)
    if path is None:
        raise FileNotFoundError(src)
    return path.read_bytes()


def _read_draft(root, draft):
    """초안 두 파일의 바이트 (문서, 모델). 못 읽으면 OSError."""
    return tuple(_read_one(root, rel) for rel in (draft.md_rel, draft.model_rel))


def _snapshot(root, arg):
    """preflight 전에 초안 바이트를 읽어 둔다. 초안을 못 불러오거나 못 읽으면 None(preflight가 오류를 낸다)."""
    try:
        return _read_draft(root, draft_cmd.load_draft(root, arg))
    except (draft_cmd.DraftError, OSError):
        return None


def _write(root, draft, before):
    """(오류 줄 목록). 빈 목록이면 raw/에 한 쌍을 다 썼다.

    다시 읽은 초안 바이트가 before와 다르면 검사 뒤에 바뀐 것이라 아무것도 쓰지 않는다.
    """
    bad = fsutil.bad_parent(root, draft.raw_md)
    if bad is not None:
        return [outfile.line(levels.ERROR, bad[0] + "/", bad[1])]
    now = []
    for src in (draft.md_rel, draft.model_rel):
        try:
            now.append(_read_one(root, src))
        except OSError as exc:
            return [outfile.line(levels.ERROR, src, f"읽지 못했다: {outfile.exc_line(exc)}")]
    if tuple(now) != before:   # before가 None이어도 다르다
        return [outfile.line(levels.ERROR, draft.rel, "초안이 검사 중 바뀌었다. 다시 저장한다")]
    pairs = list(zip((draft.raw_md, draft.raw_model), now))
    dirs, files = [], []
    current = draft.raw_md
    try:
        folder = _ensure_dirs(root, draft.raw_dir, dirs)
        for dst, data in pairs:
            current = dst
            target = folder / dst.rsplit("/", 1)[-1]
            create(target, data)
            files.append(target)
    except _Refused as exc:
        return _rollback(root, files, dirs) + [outfile.line(levels.ERROR, *exc.args)]
    except _MkdirFailed as exc:
        where, why = exc.args
        return _rollback(root, files, dirs) + [outfile.line(levels.ERROR, where, f"폴더를 만들지 못했다: {why}")]
    except OSError as exc:
        return _rollback(root, files, dirs) + [
            outfile.line(levels.ERROR, current, f"쓰지 못했다: {outfile.exc_line(exc)}")]
    except BaseException:   # KeyboardInterrupt 등: 한 쌍의 반쪽을 raw/에 남기지 않는다
        _rollback(root, files, dirs)
        raise
    return []


def _remove_draft(root, draft):
    """(출력 줄, 오류가 있었나). 초안 문서·모델·progress.yaml을 지우고, 비었으면 초안 폴더도 지운다."""
    lines, failed = [], False
    folder = draft_cmd.real(root, draft.rel)
    if folder is None:
        return lines, failed
    for name in (draft.md, draft.model, PROGRESS):
        rel = draft.rel + name
        path = draft_cmd.real(root, rel)
        if path is None:
            continue
        try:
            os.unlink(path)
        except OSError as exc:
            failed = True
            lines.append(outfile.line(levels.ERROR, rel,
                                      f"지우지 못했다: {outfile.exc_line(exc)}. raw/에는 저장됐다. 이 파일은 직접 지운다"))
            continue
        lines.append(outfile.line("삭제", rel))
    if not _names(folder) and not stat.S_ISLNK(os.lstat(folder).st_mode):   # 링크 폴더는 rmdir이 ENOTDIR이다
        try:
            os.rmdir(folder)
        except OSError as exc:
            failed = True
            lines.append(outfile.line(levels.ERROR, draft.rel,
                                      f"지우지 못했다: {outfile.exc_line(exc)}. raw/에는 저장됐다. 이 폴더는 직접 지운다"))
        else:
            lines.append(outfile.line("삭제", draft.rel))
    return lines, failed


def save(root, arg, check=False):
    """(출력 줄, 종료 코드)."""
    before = None if check else _snapshot(root, arg)
    draft, lines = preflight(root, arg)
    if draft is None:
        return lines, 1
    if check:
        return lines + [outfile.line("생성 예정", draft.raw_md), outfile.line("생성 예정", draft.raw_model)], 0
    errors = _write(root, draft, before)
    if errors:
        return lines + errors, 1
    lines = lines + [outfile.line("생성", draft.raw_md), outfile.line("생성", draft.raw_model)]
    removed, failed = _remove_draft(root, draft)
    return lines + removed, 1 if failed else 0
