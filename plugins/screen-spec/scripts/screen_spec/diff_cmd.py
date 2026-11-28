"""`screen-spec diff`: 한 화면의 임의 두 버전을 비교해 `build/screens/`에 쓴다 (설계 8).

  screen-spec diff <화면ID> --from vX.Y.Z --to vX.Y.Z [--root .] [--check]

이 명령은 파일을 지우지 않는다. 출력 줄은 한 줄에 하나, 탭 구분, 첫 칸이 종류다.
이유 없는 변경(참고)과 이력을 읽지 못한 경고는 종료 코드에 세지 않는다.
"""
import unicodedata
from pathlib import Path

from . import compat, levels, outfile
from .lint import format_issue, screens, ss_model, ss_refs
from .lint.core import build_context
from .model import diff
from .render import html_viewer, source

OUT_DIR = "build/screens/"
JSON_SUFFIX = ".diff.json"
HTML_SUFFIX = ".diff.html"


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def out_stem(model_rel_to, screen_id, v_from, v_to):
    """raw/<앱>/<화면 폴더>/<모델 파일> -> build/screens/<앱>/<화면 폴더>/<화면ID>-비교-<vA>-<vB>. 조각은 모두 NFC."""
    parts = [_nfc(p) for p in model_rel_to.split("/")]
    return OUT_DIR + "/".join(parts[1:-1]) + "/" + f"{_nfc(screen_id)}-비교-{v_from}-{v_to}"


def _error(where, message):
    return [outfile.line(levels.ERROR, where, message)], 1


def _version(label, flag):
    m = screens.VERSION_RE.fullmatch(label)
    if not m:
        return None, f"{flag} {label}: vX.Y.Z 형식이 아니다"
    return tuple(int(g) for g in m.groups()), None


def _write_html(ctx, root, rels, keys, screen_id, v_from, v_to, result, check):
    """비교 전용 페이지 한 줄. 입력은 뷰어와 같은 source.collect로 만들고 두 버전을 모델 경로로 고른다."""
    html_rel = out_stem(rels[1], screen_id, v_from, v_to) + HTML_SUFFIX
    try:
        by_rel = {_nfc(i.model_rel): i for i in source.collect(ctx, [_nfc(screen_id)]).inputs}
        old_inp, new_inp = (by_rel.get(_nfc(r)) for r in rels)
        if old_inp is None or new_inp is None:
            return [outfile.line(levels.ERROR, html_rel, "비교 페이지에 쓸 화면 입력을 만들 수 없다")]
        page = html_viewer.render_diff_page(new_inp, old_inp, result)
    except Exception as exc:   # 페이지의 내부 오류로 .diff.json 출력을 잃지 않는다
        return [outfile.line(levels.ERROR, html_rel, f"비교 페이지 내부 오류: {outfile.exc_line(exc)}. 플러그인 저장소에 이슈를 연다")]
    return [outfile.write(root, html_rel, page.encode("utf-8"), check)]


def run(root, screen_id, v_from, v_to, check):
    """(출력 줄, 종료 코드)."""
    root = Path(root)
    ctx = build_context(root, None)
    if ctx.config is None:
        return _error(compat.CONFIG_FILE, ctx.config_error)
    keys = []
    for label, flag in ((v_from, "--from"), (v_to, "--to")):
        key, bad = _version(label, flag)
        if bad:
            return _error(flag, bad)
        keys.append(key)
    folders = sorted((sf for sf in screens.scan(ctx) if sf.screen_id == _nfc(screen_id)), key=lambda sf: (sf.app, sf.rel))
    if not folders:
        return _error("<화면ID>", f"{screen_id}는 raw/에 없는 화면 ID다")
    sf = folders[0]
    for key, label, flag in ((keys[0], v_from, "--from"), (keys[1], v_to, "--to")):
        if sf.versions.get(key, {}).get("model") is None:
            return _error(flag, f"{label}은 {screen_id}의 화면 모델이 있는 버전이 아니다")
    if keys[0] >= keys[1]:
        return _error("--from", f"--from {v_from}은 --to {v_to}보다 작아야 한다")
    rels = [sf.versions[k]["model"] for k in keys]

    issues = [i for i in [*ss_model.check(ctx), *ss_refs.check(ctx)] if i.rule in source.MODEL_RULES and i.path in rels]
    lines = [format_issue(i) for i in sorted(issues, key=lambda i: (rels.index(i.path), i.rule, i.message))]
    models = []
    failed = any(i.level == levels.ERROR for i in issues)   # 경고·참고 수준 이슈는 줄만 내고 비교는 계속한다
    for rel in rels:
        model, err = ss_model.load_model(ctx, rel)
        if model is None or err is not None:
            lines.append(outfile.line(levels.ERROR, rel, err or "화면 모델을 읽을 수 없다"))
            failed = True
        models.append(model)
    if failed:
        return lines, 1

    doc_rel = sf.versions[keys[1]].get("md")
    if doc_rel is None:
        doc_path = rels[1][:-len(source.MODEL_SUFFIX)] + ".md" if rels[1].endswith(source.MODEL_SUFFIX) else rels[1]
        info = source.DocInfo(history_error=source.MISSING_DOC)
    else:
        doc_path = doc_rel
        info, _reason = source._doc_info(ctx, doc_rel)
    warned = info.history is None
    if warned:   # 미확정 사항만 못 읽은 경우는 비교에 쓰지 않으므로 알리지 않는다
        lines.append(outfile.line(levels.WARNING, _nfc(doc_path), info.history_error or "개정 이력을 읽을 수 없다"))
    try:
        result = diff.compare(models[0], models[1], info.history, from_version=v_from, to_version=v_to,
                              screen_id=_nfc(screen_id))
    except diff.DiffRefused as exc:
        return lines + [outfile.line(levels.ERROR, rels[1], f"비교할 수 없다: {exc.reason}")], 1
    except Exception as exc:   # 비교의 내부 오류로 다른 출력을 잃지 않는다
        return lines + [outfile.line(levels.ERROR, rels[1], f"비교 중 내부 오류: {outfile.exc_line(exc)}. 플러그인 저장소에 이슈를 연다")], 1

    hist = result["history"]
    if hist["available"] is False and not warned:   # 이력은 읽었지만 from 행이 없다(갈라진 체인 등)
        lines.append(outfile.line(levels.WARNING, _nfc(doc_path), hist["error"]))

    json_rel = out_stem(rels[1], screen_id, v_from, v_to) + JSON_SUFFIX
    lines.append(outfile.write(root, json_rel, diff.to_json(result).encode("utf-8"), check))
    lines += _write_html(ctx, root, rels, keys, screen_id, v_from, v_to, result, check)
    n = result["summary"]["unexplained"]
    if n:
        lines.append(outfile.line(levels.NOTE, json_rel, f"이유 없는 변경 {n}건"))
    bad = any(l.startswith(levels.ERROR + "\t") for l in lines)
    need = check and any(l.startswith("갱신 필요\t") for l in lines)
    return lines, 1 if bad or need else 0
