"""화면 지도 페이지 `wiki/화면-지도.md`의 문자열을 만든다(설계 6).

순수 문자열 계산이다. 같은 입력이면 같은 바이트이고 set·dict 순회에 기대지 않는다.
"""
import datetime
import re
from pathlib import Path

from . import compat, fsutil, outfile, yamlio
from .lint import wiki
from .lint.core import build_context
from .model import flowmap
from .model.flowmap import CURRENT, EXTERNAL, PENDING, UNPLANNED

MAP_VERSION = "0.1.3"
# 생성 본문 모양이 마지막으로 바뀐 지도 버전. 생성 본문 모양이 바뀔 때만 올린다.
# 지도 원본(스키마 등)만 바뀌어 MAP_VERSION이 오른 때는 그대로 둔다.
MAP_BODY_SINCE = "0.1.2"
MAP_REL = "wiki/화면-지도.md"
MAX_READ = 4 * 1024 * 1024
MARKER_RE = re.compile(r"<!-- screen-spec-map ([0-9]+\.[0-9]+\.[0-9]+) -->")

NONE = "없음"
NO_APP = "(앱 없음)"
EXT = "ext((앱 밖))"
NOTE = "> `screen-spec map`이 만든 페이지다. 손으로 고치지 않는다. 연결의 정본은 각 화면 모델의 `entry`·`next`다."
CLASS_DEFS = ("classDef unplanned stroke-dasharray: 5 5",
              "classDef pending stroke-dasharray: 2 2",
              "classDef other fill:#eee")


def run(root, check, today=None):
    """(출력 줄, 종료 코드). 오류나 갱신 필요 줄이 있으면 1."""
    lines = _run(Path(root), check, today or datetime.date.today())
    bad = any(l.split("\t", 1)[0] in ("오류", "갱신 필요") for l in lines)
    return lines, 1 if bad else 0


def _run(root, check, today):
    try:
        ctx = build_context(root, None)
        state = wiki.state(ctx) if ctx.config is not None else None
    except Exception as exc:   # 설정·위키 상태를 읽다 난 예외도 traceback 대신 오류 한 줄로 낸다
        return [outfile.line("오류", MAP_REL, outfile.exc_line(exc))]
    if ctx.config is None:
        return [outfile.line("오류", compat.CONFIG_FILE, ctx.config_error)]
    if state != wiki.STATE_READY:
        return [outfile.line("오류", "wiki/", "위키가 초기화되지 않았다. screen-spec init 또는 sync를 먼저 실행한다")]
    old = None
    path = root / MAP_REL
    if fsutil.exists(path) and not path.is_symlink():
        try:
            old = _normal(fsutil.read_regular(path, MAX_READ).decode("utf-8-sig"))
        except (OSError, UnicodeDecodeError) as exc:
            return [outfile.line("오류", MAP_REL, outfile.exc_line(exc))]
        _front, version, _body = split(old)
        if version is None:
            return [outfile.line("오류", MAP_REL, "screen-spec map이 만든 페이지가 아니다(표식 없음). 옮긴 뒤 다시 실행한다")]
        if compat.version_key(version) > compat.version_key(MAP_VERSION):
            return [outfile.line("오류", MAP_REL, f"더 새 플러그인({version})이 만든 지도다. 플러그인을 업데이트한다")]
    try:
        fm = flowmap.build(ctx)
        if fm is None:
            return [outfile.line("오류", "screen-ids.yaml", "등록부를 읽을 수 없어 지도를 만들지 않았다")]
        data = page(body(fm, config_apps(ctx)), today, old).encode("utf-8")
    except Exception as exc:   # 계산 오류로 기존 지도를 잃지 않는다
        return [outfile.line("오류", MAP_REL, outfile.exc_line(exc))]
    if old is not None and _same_page(old, data.decode("utf-8")):
        return [outfile.line("유지", MAP_REL)]   # CRLF·BOM 체크아웃은 고친 것으로 보지 않는다
    return [outfile.write(root, MAP_REL, data, check)]


def same_body(a, b):
    """표식 줄을 빼고 본문이 같은가. a·b는 표식 줄부터 시작하는 본문이다."""
    return _no_marker(a) == _no_marker(b)


def _no_marker(text):
    first, _, rest = text.partition("\n")
    return rest if MARKER_RE.fullmatch(first.rstrip("\r")) else text


def _same_page(old, new):
    """기존 페이지와 새 페이지가 표식 줄 말고는 같은가(프론트매터 포함)."""
    old_body, new_body = split(old)[2], split(new)[2]
    return old[:len(old) - len(old_body)] == new[:len(new) - len(new_body)] and same_body(old_body, new_body)


def config_apps(ctx):
    """설정 `apps`의 앱 이름 순서. 설정이 없거나 형식이 다르면 빈 목록."""
    config = ctx.config if isinstance(ctx.config, dict) else {}
    return list(config["apps"]) if isinstance(config.get("apps"), dict) else []


def body(fm, apps):
    """표식 줄부터 끝까지. 끝은 `\\n` 하나."""
    names = {n.screen_id: n for n in fm.nodes}
    retired = {sid: (name, app) for sid, name, app in fm.retired}
    out = [f"<!-- screen-spec-map {MAP_VERSION} -->", "", "# 화면 지도", "", NOTE]
    for app in _app_order(fm, apps):
        nodes = [n for n in fm.nodes if n.app == app]
        out += ["", f"## {_md(app) if app else NO_APP}", "", "### 화면", ""]
        out += _table(nodes) if nodes else [NONE]
        out += ["", "### 흐름", ""]
        out += _mermaid(fm, app, nodes, names, retired) if nodes else [NONE]
    out += ["", "## 알림", ""]
    out += _alerts(fm) if fm.alerts else [NONE]
    out += ["", "## 자동 이동 판정 불가", ""]
    out += [f"- {' '.join(p for p in (sid, _md(names[sid].name) if sid in names else '') if p)}: {reason}"
            for sid, reason in fm.unknown] or [NONE]
    out += ["", "## 빠진 화면", ""]
    out += [f"- {sid} {_md(name)} ({_md(app)})" for sid, name, app in fm.retired] or [NONE]
    return "\n".join(out) + "\n"


def page(body_text, today, old):
    """프론트매터를 붙인 페이지. 기존 본문이 같고 기존 updated가 날짜면 그 날짜를 쓴다."""
    updated = today
    if old is not None:
        front, _, old_body = split(old)
        kept = front.get("updated") if front else None
        if same_body(old_body, body_text) and isinstance(kept, datetime.date) and not isinstance(kept, datetime.datetime):
            updated = kept
    return f"---\ntags: [screen-map]\nupdated: {updated.isoformat()}\n---\n{body_text}"


def split(text):
    """(프론트매터 dict | None, 표식 버전 | None, 본문). 본문은 프론트매터 닫는 `---\\n` 다음부터.

    CRLF는 LF로 바꿔 읽는다(Windows autocrlf 체크아웃). 본문도 LF로 돌려준다.
    프론트매터가 없거나 읽을 수 없으면 dict 자리는 None이다. 예외를 내지 않는다.
    """
    text = _normal(text)
    rest, front = text, None
    if text.startswith("---\n"):
        end = _front_end(text)
        if end is not None:
            raw, rest = text[4:end], text[end + 4:]
            try:
                loaded = yamlio.load_text(raw)
            except yamlio.READ_ERRORS:
                loaded = None
            front = loaded if isinstance(loaded, dict) else None
    first = rest.split("\n", 1)[0]
    m = MARKER_RE.fullmatch(first.rstrip("\r"))
    return front, m.group(1) if m else None, rest


def _normal(text):
    """CRLF를 LF로. 생성 페이지를 비교하는 wk_gen·sync와 같은 기준이다."""
    return text.replace("\r\n", "\n")


def _front_end(text):
    """닫는 `---` 줄의 시작 위치. 없으면 None. 여는 줄 뒤에서 찾는다."""
    if text.startswith("---\n---\n"):
        return 4
    i = text.find("\n---\n", 3)
    return None if i < 0 else i + 1


def _app_order(fm, apps):
    out = []
    for a in apps:
        if a not in out:
            out.append(a)
    extra = sorted({n.app for n in fm.nodes} - set(out))
    return out + extra


# 이름·앱·문장을 Markdown 본문에 넣을 때 백슬래시로 막는 문자. 위키 링크([[ ]]), 코드(`), 강조(* _ ~ =),
# HTML(< >), 표(|), 태그(#), 수식($), 주석(%)을 만들지 않게 한다.
MD_SPECIAL = "\\`*_[]<>|~=#$%"
# 위키 링크 안에 두면 링크가 깨지는 문자. 이 문자가 있는 문서 이름은 링크 대신 글자로 적는다. |는 \|로 쓴다.
LINK_UNSAFE = "[]#^\r\n"


def _flat(s):
    return s.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def _md(s):
    """한 줄 Markdown 본문용 글자. 줄바꿈은 공백으로, MD_SPECIAL은 백슬래시로 막는다."""
    return "".join("\\" + c if c in MD_SPECIAL else c for c in _flat(s))


def _cell(s):
    return _md(s)


def _link(stem):
    """표 칸의 문서 링크. 링크가 깨지는 이름이면 링크 대신 글자로 적는다."""
    if any(c in LINK_UNSAFE for c in stem):
        return _md(stem)
    return "[[" + stem.replace("|", "\\|") + "]]"


def _table(nodes):
    rows = ["| 화면 ID | 이름 | 현행 버전 | 상태 |", "|---|---|---|---|"]
    for n in nodes:
        rows.append(f"| {_cell(n.screen_id)} | {_cell(n.name)} | {_link(n.doc_stem) if n.doc_stem else ''} "
                    f"| {_cell(_status(n))} |")
    return rows


def _status(n):
    if n.status == CURRENT:
        return "현행 · 시작 화면" if n.start else "현행"
    if n.status == PENDING:
        return f"정리 전: {n.reason}"
    return "기획 없음"


def _alerts(fm):
    rows = ["| 규칙 | 화면 | 내용 |", "|---|---|---|"]
    return rows + [f"| {_cell(a.rule)} | {_cell(a.screen_id)} | {_cell(a.text)} |" for a in fm.alerts]


def _esc(s):
    """mermaid 따옴표 라벨용. #을 먼저 막아 라벨의 `#lt;` 같은 글자가 엔티티로 읽히지 않게 하고,
    백틱은 코드 블록을 닫거나 mermaid 마크다운 문자열이 되지 않게 엔티티로 쓴다."""
    return (_flat(s).replace("#", "#35;").replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;")
            .replace("`", "#96;"))


def _nid(sid):
    return "n_" + sid.replace("-", "_")


def _mermaid(fm, app, nodes, names, retired):
    own = {n.screen_id for n in nodes}
    edges = [e for e in fm.edges if e.src in own or (e.src == EXTERNAL and e.dst in own)]
    ext = any(e.src == EXTERNAL or e.dst == EXTERNAL for e in edges)
    others = sorted({e.dst for e in edges if e.dst != EXTERNAL and e.dst not in own})
    lines = ["```mermaid", "flowchart TD"]
    classes = []
    for n in nodes:
        lines.append(f'  {_nid(n.screen_id)}["{_esc(n.screen_id)} {_esc(n.name)}"]')
        if n.status in (UNPLANNED, PENDING):
            classes.append((n.screen_id, n.status))
    if ext:
        lines.append(f"  {EXT}")
    for sid in others:
        lines.append(f'  {_nid(sid)}["{_esc(_other_label(sid, names, retired))}"]')
        classes.append((sid, "other"))
    for e in edges:
        label = "<br>".join(_esc(x) for x in e.labels if x)
        arrow = f'-->|"{label}"|' if label else "-->"
        src = "ext" if e.src == EXTERNAL else _nid(e.src)
        dst = "ext" if e.dst == EXTERNAL else _nid(e.dst)
        lines.append(f"  {src} {arrow} {dst}")
    lines += [f"  {d}" for d in CLASS_DEFS]
    lines += [f"  class {_nid(sid)} {cls}" for sid, cls in sorted(classes)]
    lines.append("```")
    return lines


def _other_label(sid, names, retired):
    if sid in names:
        return f"{sid} {names[sid].name} · {names[sid].app}"
    if sid in retired:
        return f"{sid} {retired[sid][0]} · {retired[sid][1]}"
    return sid
