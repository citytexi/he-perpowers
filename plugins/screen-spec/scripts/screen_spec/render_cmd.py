"""`screen-spec render`: 화면 모델을 읽기 전용 산출물로 그려 `build/screens/`에 쓴다 (설계 8.1).

쓰기 전에 대상의 상위 폴더와 대상 자체가 심볼릭 링크가 아닌지 본다. 오류 모델의 기존 출력은 지우지 않고,
`--screen`을 주면 목록(index)을 쓰지 않고 지우지도 않는다.
"""
import os
import stat
import unicodedata
from pathlib import Path

from . import compat, fsutil, levels, render
from .render import html_viewer, source
from .lint import format_issue, screens, specdoc
from .lint.core import _escape, build_context

OUT_DIR = "build/screens/"
INDEX_REL = OUT_DIR + "index.html"
MARKER = b'<meta name="screen-spec-renderer"'
MARKER_WINDOW = 1024
SOURCES_DIR = "wiki/sources/"


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def _out_rel(model_rel, suffix):
    """raw/<앱>/<화면 폴더>/<모델 파일>.screen.yaml -> build/screens/<앱>/<화면 폴더>/<stem><suffix>. 조각은 모두 NFC."""
    parts = [_nfc(p) for p in model_rel.split("/")]
    stem = parts[-1][:-len(".screen.yaml")] if parts[-1].endswith(".screen.yaml") else parts[-1]
    return OUT_DIR + "/".join(parts[1:-1]) + "/" + stem + suffix


def _line(kind, rel, message=None):
    cells = [kind, _escape(rel)] + ([_escape(message)] if message else [])
    return "\t".join(cells)


def _exc_line(exc):
    """예외 한 줄: `<종류>: <메시지 첫 줄>`."""
    return f"{type(exc).__name__}: {(str(exc).splitlines() or [''])[0]}"


def _write(root, rel, data, check):
    """(출력 줄, 쓴 대상 여부). 줄의 첫 칸은 생성·갱신·유지·갱신 필요·오류 중 하나."""
    bad = fsutil.bad_parent(root, rel)
    if bad is not None:
        return _line("오류", rel, f"{bad[0]}: {bad[1]}. 쓰지 않았다")
    path = Path(root) / rel
    if os.path.islink(path):
        return _line("오류", rel, f"{rel}: 심볼릭 링크다. 쓰지 않았다")
    old = None
    if fsutil.exists(path):
        try:
            st = os.lstat(path)
            if stat.S_ISREG(st.st_mode) and st.st_size != len(data):
                old = b""   # 크기가 달라 내용도 다르다. 읽지 않고 갱신으로 처리한다
            else:
                old = fsutil.read_regular(path, len(data) + 1)
        except fsutil.NotRegularFile as exc:
            return _line("오류", rel, f"{rel}: {exc}. 쓰지 않았다")
        except OSError as exc:
            return _line("오류", rel, f"{rel}: 읽을 수 없다({type(exc).__name__}). 쓰지 않았다")
    if old == data:
        return _line("유지", rel)
    if check:
        return _line("갱신 필요", rel)
    try:
        fsutil.replace_write(path, data)
    except OSError as exc:
        return _line("오류", rel, f"{rel}: 쓰지 못했다({type(exc).__name__}). 쓰지 않았다")
    return _line("생성" if old is None else "갱신", rel)


def _is_current(ctx, doc_rel):
    """위키 sources 페이지 프론트매터가 `status: current`인가. 읽을 수 없으면 아니다."""
    if doc_rel is None:
        return False
    stem = _nfc(doc_rel.rsplit("/", 1)[-1])[:-len(".md")]
    try:
        front = specdoc.parse(ctx.read_wiki_text(SOURCES_DIR + stem + ".md")).frontmatter
    except (OSError, ValueError):
        return False
    return isinstance(front, dict) and front.get("status") == "current"


def _index_entries(ctx, suffix, rendered):
    """목록 항목. 같은 출력 경로로 가는 모델(NFC·NFD 두 표기)은 처음 것 하나만 둔다."""
    out = []
    listed = set()
    for sf in sorted(screens.scan(ctx), key=lambda s: (s.app, s.screen_id)):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            target = _out_rel(rel, suffix)
            if target in listed:
                continue
            listed.add(target)
            href = target[len(OUT_DIR):] if target in rendered else None
            out.append(html_viewer.IndexEntry(
                app=_nfc(sf.app), screen_id=sf.screen_id, screen_name=sf.screen_name,
                version=screens.version_label(v), href=href, current=_is_current(ctx, sf.versions[v].get("md"))))
    return out


def _stale(root, known, suffix, check):
    """build/screens/ 아래에서 이 렌더러가 만들었고 이번 실행이 모르는 파일을 지운다(--check면 갱신 필요로 알린다)."""
    base = Path(root) / OUT_DIR.rstrip("/")
    if fsutil.bad_parent(root, OUT_DIR + "x") is not None or not base.is_dir() or base.is_symlink():
        return []
    lines = []
    for dirpath, _dirs, files in os.walk(base, followlinks=False):
        for name in files:
            if not name.endswith(suffix):
                continue
            path = Path(dirpath) / name
            rel = _nfc(path.relative_to(root).as_posix())
            if rel in known or path.is_symlink() or not path.is_file():
                continue
            try:
                with open(path, "rb") as f:
                    head = f.read(MARKER_WINDOW)
            except OSError:
                continue
            if MARKER not in head:
                continue
            if check:
                lines.append(_line("갱신 필요", rel, "이번 실행이 만들지 않는 파일이라 지워야 한다"))
                continue
            try:
                os.unlink(path)
            except OSError as exc:
                lines.append(_line("오류", rel, f"{rel}: 지우지 못했다({type(exc).__name__})"))
                continue
            lines.append(_line("삭제", rel))
    return lines


def run(root, screen_ids, check, fmt):
    """(출력 줄, 종료 코드)."""
    root = Path(root)
    ctx = build_context(root, None)
    if ctx.config is None:
        return [_line("오류", compat.CONFIG_FILE, ctx.config_error)], 1
    backend = render.BACKENDS[fmt]
    head = []
    ids = None
    if screen_ids is not None:
        known = {sf.screen_id for sf in screens.scan(ctx)}
        ids = [i for i in screen_ids if i in known]
        for i in screen_ids:
            if i not in known:
                head.append(_line("오류", "--screen", f"{i}는 raw/에 없는 화면 ID다"))
    col = source.collect(ctx, ids)
    head += [format_issue(i) for i in col.issues]
    head += [_line("경고", p, m) for p, m in sorted(col.warnings)]
    failed_exit = any(i.level == levels.ERROR for i in col.issues)

    files = []   # (rel, 줄)
    rendered = set()
    kept = {_out_rel(rel, backend.suffix) for rel in col.failed}   # 그리지 못해 기존 출력을 남길 경로
    for inp in col.inputs:
        rel = _out_rel(inp.model_rel, backend.suffix)
        if rel in rendered:
            files.append((rel, _line("오류", rel, f"{inp.model_rel}: 같은 출력 경로를 다른 화면 모델이 이미 만들었다. 쓰지 않았다")))
            continue
        try:
            page = backend.screen(inp).encode("utf-8")
        except Exception as exc:   # 모델 하나의 내부 오류로 나머지 화면과 목록을 잃지 않는다
            files.append((inp.model_rel, _line(
                "오류", inp.model_rel, f"렌더링 중 내부 오류: {_exc_line(exc)}. 플러그인 저장소에 이슈를 연다")))
            kept.add(rel)
            continue
        rendered.add(rel)
        files.append((rel, _write(root, rel, page, check)))
    if screen_ids is None:
        try:
            page = backend.index(_index_entries(ctx, backend.suffix, rendered)).encode("utf-8")
        except Exception as exc:   # 목록의 내부 오류로 화면 출력과 기존 목록을 잃지 않는다
            files.append((INDEX_REL, _line("오류", INDEX_REL, f"목록을 그리는 중 내부 오류: {_exc_line(exc)}. 플러그인 저장소에 이슈를 연다")))
            kept.add(INDEX_REL)
        else:
            rendered.add(INDEX_REL)
            files.append((INDEX_REL, _write(root, INDEX_REL, page, check)))
        known_paths = rendered | kept
        for line in _stale(root, known_paths, backend.suffix, check):
            files.append((line.split("\t")[1], line))
    files.sort(key=lambda t: t[0])
    lines = head + [line for _rel, line in files]
    bad = failed_exit or any(l.startswith("오류\t") for l in lines)
    need = check and any(l.startswith("갱신 필요\t") for l in lines)
    return lines, 1 if bad or need else 0
