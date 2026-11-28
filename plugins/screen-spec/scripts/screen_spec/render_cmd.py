"""`screen-spec render`: 화면 모델을 읽기 전용 산출물로 그려 `build/screens/`에 쓴다 (설계 8.1).

쓰기 전에 대상의 상위 폴더와 대상 자체가 심볼릭 링크가 아닌지 본다. 오류 모델의 기존 출력은 지우지 않고,
`--screen`을 주면 목록(index)을 쓰지 않고 지우지도 않는다.
"""
import os
import unicodedata
from pathlib import Path

from . import compat, fsutil, levels, outfile, render
from .render import html_viewer, source
from .lint import format_issue, screens, specdoc
from .lint.core import build_context

OUT_DIR = "build/screens/"
INDEX_REL = OUT_DIR + "index.html"
MARKER = b'<meta name="screen-spec-renderer"'
MARKER_WINDOW = 1024
SOURCES_DIR = "wiki/sources/"
DIFF_SUFFIXES = (".diff.html", ".diff.json")   # diff 명령의 산출물. 표식과 상관없이 정리하지 않는다


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def _out_rel(model_rel, suffix):
    """raw/<앱>/<화면 폴더>/<모델 파일>.screen.yaml -> build/screens/<앱>/<화면 폴더>/<stem><suffix>. 조각은 모두 NFC."""
    parts = [_nfc(p) for p in model_rel.split("/")]
    stem = parts[-1][:-len(".screen.yaml")] if parts[-1].endswith(".screen.yaml") else parts[-1]
    return OUT_DIR + "/".join(parts[1:-1]) + "/" + stem + suffix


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
            if not name.endswith(suffix) or name.endswith(DIFF_SUFFIXES):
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
                lines.append(outfile.line("갱신 필요", rel, "이번 실행이 만들지 않는 파일이라 지워야 한다"))
                continue
            try:
                os.unlink(path)
            except OSError as exc:
                lines.append(outfile.line("오류", rel, f"{rel}: 지우지 못했다({type(exc).__name__})"))
                continue
            lines.append(outfile.line("삭제", rel))
    return lines


def run(root, screen_ids, check, fmt):
    """(출력 줄, 종료 코드)."""
    root = Path(root)
    ctx = build_context(root, None)
    if ctx.config is None:
        return [outfile.line("오류", compat.CONFIG_FILE, ctx.config_error)], 1
    backend = render.BACKENDS[fmt]
    head = []
    ids = None
    if screen_ids is not None:
        known = {sf.screen_id for sf in screens.scan(ctx)}
        ids = [i for i in screen_ids if i in known]
        for i in screen_ids:
            if i not in known:
                head.append(outfile.line("오류", "--screen", f"{i}는 raw/에 없는 화면 ID다"))
    col = source.collect(ctx, ids)
    head += [format_issue(i) for i in col.issues]
    head += [outfile.line("경고", p, m) for p, m in sorted(col.warnings)]
    failed_exit = any(i.level == levels.ERROR for i in col.issues)

    files = []   # (rel, 줄)
    rendered = set()
    kept = {_out_rel(rel, backend.suffix) for rel in col.failed}   # 그리지 못해 기존 출력을 남길 경로
    for inp in col.inputs:
        rel = _out_rel(inp.model_rel, backend.suffix)
        if rel in rendered:
            files.append((rel, outfile.line("오류", rel, f"{inp.model_rel}: 같은 출력 경로를 다른 화면 모델이 이미 만들었다. 쓰지 않았다")))
            continue
        try:
            page = backend.screen(inp).encode("utf-8")
        except Exception as exc:   # 모델 하나의 내부 오류로 나머지 화면과 목록을 잃지 않는다
            files.append((inp.model_rel, outfile.line(
                "오류", inp.model_rel, f"렌더링 중 내부 오류: {outfile.exc_line(exc)}. 플러그인 저장소에 이슈를 연다")))
            kept.add(rel)
            continue
        rendered.add(rel)
        files.append((rel, outfile.write(root, rel, page, check)))
    if screen_ids is None:
        try:
            page = backend.index(_index_entries(ctx, backend.suffix, rendered)).encode("utf-8")
        except Exception as exc:   # 목록의 내부 오류로 화면 출력과 기존 목록을 잃지 않는다
            files.append((INDEX_REL, outfile.line("오류", INDEX_REL, f"목록을 그리는 중 내부 오류: {outfile.exc_line(exc)}. 플러그인 저장소에 이슈를 연다")))
            kept.add(INDEX_REL)
        else:
            rendered.add(INDEX_REL)
            files.append((INDEX_REL, outfile.write(root, INDEX_REL, page, check)))
        known_paths = rendered | kept
        for line in _stale(root, known_paths, backend.suffix, check):
            files.append((line.split("\t")[1], line))
    files.sort(key=lambda t: t[0])
    lines = head + [line for _rel, line in files]
    bad = failed_exit or any(l.startswith("오류\t") for l in lines)
    need = check and any(l.startswith("갱신 필요\t") for l in lines)
    return lines, 1 if bad or need else 0
