"""html-viewer 백엔드: 화면 모델 버전 하나를 단일 HTML 파일로, 화면 목록을 index.html로 그린다.

와이어프레임·상태 탭·레이어·상태 전이도는 여기서(Python이) 그린다. JS는 패널 데이터(#ss-data)를 읽어 상호작용만 맡는다.
패널 자리는 panels.PANELS를 자리별로 돌며 만든다. 마크업이 필요한 패널은 PANEL_BODIES에 이름으로 더하고,
없는 패널은 빈 몸통(data-panel-body)만 둔다.
"""
import dataclasses
import json
import posixpath
import re
from typing import NamedTuple
from urllib.parse import quote

from ..lint.specdoc import STATE_LABELS
from ..model.schema import PLUGIN_ROOT
from . import BACKENDS, RENDERER_VERSION, Backend, data, elements, flow, layer_icons, overlays, panels, source
from .elements import esc

ASSET_DIR = PLUGIN_ROOT / "renderer" / "assets"

# 속성 패널이 보여 줄 기획 속성 키의 한국어 라벨(설계 5.4). 속성 패널 몸통의 data-labels로 JS에 넘긴다.
PROP_LABELS = {
    "text": "문구", "label": "라벨", "placeholder": "안내 문구", "max_length": "길이 제한", "i18n_key": "다국어 키",
    "disabled_in": "비활성 상태", "input_kind": "입력 종류", "validation": "검증", "asset": "에셋", "alt": "대체 텍스트",
    "dark_asset": "다크 에셋", "animation": "애니메이션", "count_hint": "항목 수 힌트", "empty_state": "빈 상태",
    "indicator": "표시 방식", "name": "아이콘 이름", "html": "HTML", "reason": "예외 사유",
}
# 뷰어가 바깥 자원을 하나도 불러오지 않게 한다(설계 2). custom 요소의 srcdoc iframe도 이 정책을 물려받는다.
CSP = "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:"
CSP_META = f'<meta http-equiv="Content-Security-Policy" content="{CSP}">'
SUFFIX = ".html"
DEVICES = (("phone", "폰"), ("small", "작은 폰"), ("tablet", "태블릿"), ("font200", "폰트 200%"), ("dark", "다크"))


class IndexEntry(NamedTuple):
    app: str
    screen_id: str
    screen_name: str
    version: str
    href: str | None     # 목록 파일 기준 상대 경로. None이면 그리지 못한 버전이다
    current: bool


def json_script(value):
    """패널 데이터를 담는 <script>. 스크립트·HTML을 깨는 문자는 \\uXXXX로 바꾼다."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    for ch, code in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"), (" ", "\\u2028"), (" ", "\\u2029")):
        text = text.replace(ch, code)
    return f'<script type="application/json" id="ss-data">{text}</script>'


def _asset(name):
    text = (ASSET_DIR / name).read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    return text if text.endswith("\n") else text + "\n"


def _version_label(version):
    return "v%d.%d.%d" % version


def render_screen(inp):
    return _page(inp, data.panel_data(inp), _version_label(inp.version), "screen-spec-renderer", "device-phone", "")


def render_diff_page(new_inp, old_inp, result):
    """비교 전용 페이지(설계 8절): 같은 CSS·JS·마크업에 처음부터 비교 모드, 모드 탭 없음.

    old_inp는 --from 버전, new_inp는 --to 버전의 입력(둘이 바로 이웃이 아니어도 된다). result는 diff_cmd가 이미 낸 비교 결과다.
    표식은 screen-spec-diff라서 render의 _stale이 이 파일을 지우지 않는다.
    """
    from_label = _version_label(old_inp.version)
    inp = dataclasses.replace(new_inp, parent=old_inp, parent_failed=False, parent_version=from_label)
    d = data.panel_data(inp)
    d["compare"] = {"available": True, "diff": result, "before": panels.compare_before(old_inp, from_label)}
    return _page(inp, d, f"{from_label} → {_version_label(inp.version)}", "screen-spec-diff",
                 "device-phone is-compare", ' data-mode="compare"', title_extra=f"비교 {from_label} → {_version_label(inp.version)}")


def _page(inp, d, label, marker, body_class, body_attrs, title_extra=None):
    title = f"{inp.screen_id} {inp.screen_name} {title_extra or label}"
    parts = [
        "<!DOCTYPE html>",
        '<html lang="ko">',
        "<head>",
        '<meta charset="utf-8">',
        CSP_META,
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta name="{marker}" content="{esc(RENDERER_VERSION)}">',
        f'<meta name="screen-spec-schema" content="{esc(inp.schema_version)}">',
        f'<meta name="screen-spec-source" content="{esc(inp.model_rel)}">',
        f"<title>{esc(title)}</title>",
        "<style>",
        _asset("viewer.css") + "</style>",
        "</head>",
        f'<body class="{body_class}"{body_attrs}>',
        _top(inp, label, d, modes=marker == "screen-spec-renderer"),
        '<div class="ss-main">',
        _left(inp, d),
        _center(inp, d),
        _right(inp, d),
        "</div>",
        json_script(d),
        "<script>",
        _asset("viewer.js") + "</script>",
        "</body>",
        "</html>",
    ]
    return "\n".join(parts) + "\n"


def _top(inp, label, d, modes=True):
    modes = [p for p in panels.PANELS if p.slot == "mode"] if modes else []
    tabs = [f'<button type="button" class="ss-mode{" is-active" if n == 0 else ""}" data-mode="{esc(p.id)}"'
            f'{_disabled(d.get(p.id))}>{esc(p.title)}</button>' for n, p in enumerate(modes)]
    devices = "".join(f'<option value="{k}">{esc(v)}</option>' for k, v in DEVICES)
    return "\n".join([
        '<header class="ss-top">',
        f'<h1 class="ss-title"><span class="ss-id">{esc(inp.screen_id)}</span> {esc(inp.screen_name)}</h1>',
        f'<span class="ss-app">{esc(inp.app)}</span>',
        f'<nav class="ss-modes" data-slot="mode">{"".join(tabs)}</nav>',
        f'<span class="ss-version">{esc(label)}</span>',
        '<label class="ss-toggle"><input type="checkbox" id="ss-pin"> ID 핀</label>',
        '<label class="ss-toggle"><input type="checkbox" id="ss-show-hidden"> 숨은 요소 보기</label>',
        f'<select id="ss-device" class="ss-select" aria-label="기기 보기">{devices}</select>',
        '<button type="button" class="ss-tool" id="ss-panels" aria-expanded="false">패널</button>',
        f'<span class="ss-versions">renderer {esc(RENDERER_VERSION)} · schema {esc(inp.schema_version)}</span>',
        "</header>",
    ])


def _disabled(value):
    """패널 값이 available False면 그 이유를 title로 단 disabled 속성."""
    if isinstance(value, dict) and value.get("available") is False:
        return f' disabled title="{esc(value.get("reason") or "")}"'
    return ""


def _slot_panels(slot, d, inp):
    return [(p, PANEL_BODIES.get(p.id, _empty_body)(p, inp, d)) for p in panels.PANELS if p.slot == slot]


def _left(inp, d):
    # 섹션마다 제목 단추로 본문을 접는다(접힘은 viewer.js가 다룬다). 왼쪽 패널을 더하면 같은 구조를 받는다
    body = "".join(f'<section class="ss-panel" data-panel="{esc(p.id)}"><h2><button type="button" class="ss-panel-toggle" '
                   f'id="ss-panel-{esc(p.id)}-title" aria-expanded="true" aria-controls="ss-panel-{esc(p.id)}">{esc(p.title)}</button></h2>'
                   f'<div class="ss-panel-body" id="ss-panel-{esc(p.id)}" role="group" aria-labelledby="ss-panel-{esc(p.id)}-title">{html}</div></section>'
                   for p, html in _slot_panels("left", d, inp))
    return f'<aside class="ss-left" data-slot="left">{body}</aside>'


def _center(inp, d):
    cmp = _compare_value(d)
    cols = _columns(inp, cmp)
    tabs = "".join(f'<button type="button" class="ss-tab{"" if now else " is-removed-state"}" data-state="{esc(sid)}"'
                   f'{"" if now else " hidden"}>{esc(sid)} <small>{esc(kind or "")}</small></button>'
                   for sid, kind, now, _ in cols)
    version = _version_label(inp.version)
    cells = [_cell(sid, kind, version,
                   _wire("ss-wire", inp, sid, d["visibility"][sid]) if now else
                   f'<section class="ss-wire is-missing" data-state="{esc(sid)}">{MISSING_STATE}</section>', not now, not now)
             for sid, kind, now, _ in cols]
    after = _row("after", version, "to-be", True, cells)
    before = compare_center(inp, d) + "\n" if cmp and inp.parent is not None else ""
    legend = LEGEND if cmp else ""
    canvasbar = (f'<div class="ss-canvasbar"><p class="ss-help" title="{HELP_TEXT}">{HELP_TEXT}</p>'
                '<div class="ss-zoom"><button type="button" class="ss-tool" data-zoom="out">−</button>'
            '<button type="button" class="ss-tool" data-zoom="in">+</button>'
            '<button type="button" class="ss-tool" data-zoom="fit">맞춤</button><button type="button" class="ss-tool" data-zoom="100">100%</button>'
            '<output>100%</output></div></div>')
    bottom = "".join(f'<div class="ss-panel" data-panel="{esc(p.id)}">{html}</div>'
                     for p, html in _slot_panels("center-bottom", d, inp))
    return "\n".join([
        '<main class="ss-center">',
        f'<div class="ss-chipbar"><div class="ss-tabs" role="tablist">{tabs}</div>{legend}</div>',
        f'<div class="ss-stage"><div class="ss-scaler"><div class="ss-frames">\n{before}{after}\n</div></div></div>',
        canvasbar,
        f'<div data-slot="center-bottom">{bottom}</div>',
        "</main>",
    ])


def _wire(cls, inp, state_id, vis):
    """와이어 영역 하나. 겹쳐 뜨는 요소는 inp의 모델대로 정한다(as-is 행은 직전 버전 모델)."""
    over = overlays.of(inp)
    return (f'<section class="{cls}{" has-overlay" if over else ""}" data-state="{esc(state_id)}">'
            f'{elements.wireframe(inp.norm, state_id, vis, over)}</section>')


HELP_TEXT = "클릭 선택 · ⌘/Ctrl+휠 확대 · ↑↓ 레이어 이동 · Esc 화면 선택"
MISSING_STATE = "이 버전에 없는 상태"


def _columns(inp, cmp):
    """캔버스 열: (상태 ID, kind, 지금 버전에 있음, 직전 버전에 있음). 지금 버전 상태 순서, 그 뒤 직전 버전에만 있는 상태.

    비교할 수 없으면 지금 버전 상태만. 두 행(as-is, to-be)이 이 목록을 그대로 쓴다.
    """
    old = inp.parent.states if cmp and inp.parent is not None else []
    old_ids = {st["id"] for st in old}
    now_ids = {st["id"] for st in inp.states}
    return ([(st["id"], st.get("kind"), True, st["id"] in old_ids) for st in inp.states]
            + [(st["id"], st.get("kind"), False, True) for st in old if st["id"] not in now_ids])


def _row(row, version_label, head, head_hidden, cells, hidden=False):
    """캔버스 행 하나: 행 머리("as-is · 버전")와 칸들. 행은 버전, 칸은 상태다."""
    return "\n".join([f'<div class="ss-row" data-row="{row}" data-version="{esc(version_label)}"{" hidden" if hidden else ""}>',
                      f'<p class="ss-row-head"{" hidden" if head_hidden else ""}>{head} · {esc(version_label)}</p>',
                      *cells, "</div>"])


def _cell(state_id, kind, version_label, inner, missing, hidden):
    """캔버스 칸 하나: 이름표(상태 ID와 kind 라벨) + 기기 프레임. missing이면 그 버전에 없는 상태의 빈칸이다."""
    label = STATE_LABELS.get(kind, kind) if kind else None
    sid = esc(state_id)
    head = f'<p class="ss-frame-label"><b>{sid}</b>{" " + esc(label) if label else ""}</p>'
    cls = "ss-cell is-missing" if missing else "ss-cell"
    return (f'<div class="{cls}" data-state="{sid}"{" hidden" if hidden else ""}>{head}'
            f'<div class="ss-frame" data-state="{sid}" data-version="{esc(version_label)}">\n{inner}\n</div></div>')
# 비교 모드 범례. 글자는 설계 7절 배지와 같다(JS가 같은 글자를 레이어 배지로 쓴다).
LEGEND = ('<p class="ss-legend" hidden><span class="ss-dk d-add">+</span> 추가 · <span class="ss-dk d-mod">~</span> 속성 · '
          '<span class="ss-dk d-mov">↕</span> 위치 · <span class="ss-dk d-del">−</span> 삭제 · '
          '<span class="ss-dk d-warn">!</span> 이유 없음</p>')


def _compare_value(d):
    """비교할 수 있으면 compare 패널 값, 아니면 None."""
    value = d.get("compare")
    return value if isinstance(value, dict) and value.get("available") is True else None


def compare_center(inp, d):
    """직전 버전 행(as-is). 열은 _columns와 같고, 직전 버전에 없는 상태는 '이 버전에 없는 상태' 빈칸이다.

    비교할 수 없으면 빈 문자열. 비교 전용 페이지(diff 명령)도 이 함수를 쓴다. 행은 처음에 숨겨 두고 비교 모드에서 보인다.
    """
    cmp = _compare_value(d)
    if cmp is None or inp.parent is None:
        return ""
    old, before = inp.parent, cmp["before"]
    # 종류 라벨은 _columns의 것(지금 버전에 있으면 지금 버전 것)을 두 행이 같이 쓴다
    cells = [_cell(sid, kind, before["version"],
                   _wire("ss-wire-before", old, sid, before["visibility"][sid]) if was else
                   f'<section class="ss-wire-before is-missing" data-state="{esc(sid)}">{MISSING_STATE}</section>', not was, False)
             for sid, kind, _, was in _columns(inp, cmp)]
    return _row("before", before["version"], "as-is", False, cells, hidden=True)


def _removed_after(d):
    """{앞 줄 요소 ID(None이면 맨 위): [그 뒤에 끼울 삭제된 직전 버전 레이어]}. 비교할 수 없으면 빈 사전.

    직전 버전 레이어를 깊이 우선 순서로 돌며, 삭제된 요소를 바로 앞에 있던 지금도 있는 레이어(또는 앞선 삭제 요소) 뒤에 둔다.
    """
    cmp = _compare_value(d)
    if cmp is None:
        return {}
    gone = {e["id"] for e in cmp["diff"]["elements"] if e["change"] == "removed"}
    now = {layer["id"] for layer in d["layers"]}
    out, anchor = {}, None
    for layer in cmp["before"]["layers"]:
        if layer["id"] in gone:
            out.setdefault(anchor, []).append(layer)
            anchor = layer["id"]
        elif layer["id"] in now:
            anchor = layer["id"]
    return out


LAYER_GUIDE = '<span class="ss-layer-guide"></span>'


def _layer_row(el_id, name, kind, parent, depth, fold, fails, removed, chain=(), overlay=None):
    """레이어 줄 하나: [안내선 × depth][접기 열][종류 아이콘][이름 · ID][겹침 꼬리표][숨김 표시][⚠ 배지]. 화면 줄은 el_id가 None이다.

    지금 버전 줄, 삭제된 요소 줄, 화면 줄이 모두 이 구조다. 숨김 표시는 CSS가 흐림(is-dim) 줄에서만 보인다.
    """
    label = name if isinstance(name, str) and name else (el_id or "화면")
    cls = "ss-layer is-removed" if removed else ("ss-layer" if el_id else "ss-layer is-screen")
    attrs = f' data-el="{esc(el_id)}"' if el_id else ""
    attrs += f' data-parent="{esc(parent)}"' if parent else ""
    # 옛 사슬(부모부터)은 JSON 배열이다. ID에 공백이 있어도 나뉘지 않는다
    attrs += f' data-chain="{esc(json.dumps(list(chain), ensure_ascii=False, separators=(",", ":")))}"' if chain else ""
    attrs += f' data-depth="{depth}"' + (" hidden" if removed else "")
    button = ('<button type="button" class="ss-fold" aria-expanded="true" aria-label="접기·펼치기">▾</button>'
              if fold else "")
    small = f"<small>{esc(el_id)}</small>" if el_id and label != el_id else ""
    vis = '<svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>' if el_id else ""
    icon = "screen" if not el_id else ("overlay" if overlay else layer_icons.icon_key(kind))
    tag = ""
    if isinstance(overlay, dict) and isinstance(overlay.get("kind"), str):
        tag = f'<span class="ss-layer-tag">{esc(overlays.KIND_LABELS.get(overlay["kind"], overlay["kind"]))}</span>'
    return (f'<li class="{cls}"{attrs}>{LAYER_GUIDE * depth}'
            f'<span class="ss-layer-fold">{button}</span>'
            f'<svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-{icon}"/></svg>'
            f'<span class="ss-layer-label"><span class="ss-layer-name" title="{esc(label)}">{esc(label)}</span>{small}</span>{tag}{vis}{_badge(fails)}</li>')


def _before_chain(before_layers, el_id):
    """직전 버전 트리에서 el_id의 부모 ID들을 가까운 순으로. 부모가 없으면 빈 목록. 순환 입력에도 멈춘다."""
    parent_of = {layer["id"]: layer.get("parent") for layer in before_layers}
    chain, seen = [], {el_id}
    p = parent_of.get(el_id)
    while p and p not in seen:
        chain.append(p)
        seen.add(p)
        p = parent_of.get(p)
    return chain


def _removed_row(layer, before_layers):
    return _layer_row(layer["id"], layer.get("name"), layer.get("type"), layer.get("parent"), layer["depth"] + 1, False, 0, True,
                      _before_chain(before_layers, layer["id"]), layer.get("overlay"))


def layer_rows(d):
    """레이어 목록의 <li> 줄 전부: 화면 줄, 지금 버전 레이어, 그리고 비교할 수 있으면 삭제된 요소 줄을 옛 위치에(설계 7절).

    삭제된 요소 줄은 hidden으로 넣고 비교 모드에서만 JS가 보인다. 비교 전용 페이지(diff 명령)도 이 함수를 쓴다.
    """
    screen_fails, el_fails = _fail_counts(d)
    after = _removed_after(d)
    cmp = _compare_value(d)
    before_layers = cmp["before"]["layers"] if cmp else []
    rows = [_layer_row(None, None, None, None, 0, False, screen_fails, False)]

    def removed(anchor):
        for layer in after.get(anchor, []):
            rows.append(_removed_row(layer, before_layers))
            removed(layer["id"])

    removed(None)
    for layer in d["layers"]:
        rows.append(_layer_row(layer["id"], layer["name"], layer["type"], layer["parent"], layer["depth"] + 1,
                               layer["has_children"], el_fails.get(layer["id"], 0), False,
                               overlay=layer.get("overlay")))
        removed(layer["id"])
    return "".join(rows)


def _right(inp, d):
    items = _slot_panels("right-tab", d, inp)
    tabs = "".join(f'<button type="button" class="ss-tab{" is-active" if n == 0 else ""}" data-tab="{esc(p.id)}">{esc(p.title)}</button>'
                   for n, (p, _) in enumerate(items))
    bodies = "".join(f'<div class="ss-tabpanel" data-panel="{esc(p.id)}"{"" if n == 0 else " hidden"}>{html}</div>'
                     for n, (p, html) in enumerate(items))
    return f'<aside class="ss-right" data-slot="right-tab"><div class="ss-tabs" role="tablist">{tabs}</div>{bodies}</aside>'


def _empty_body(panel, inp, d):
    return f'<div data-panel-body="{esc(panel.id)}"></div>'


def _props_body(panel, inp, d):
    labels = json.dumps(PROP_LABELS, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    kinds = json.dumps(overlays.KIND_LABELS, ensure_ascii=False, separators=(",", ":"))
    return f'<div data-panel-body="props" data-labels="{esc(labels)}" data-overlay-kinds="{esc(kinds)}"></div>'


def _badge(n):
    return f'<span class="ss-badge">⚠{n}</span>' if n else ""


def _fail_counts(d):
    """(화면 실패 수, {요소 ID: 실패 수})."""
    screen, per = 0, {}
    for c in d["checks"]["items"]:
        if c["passed"]:
            continue
        if c["kind"] == "screen":
            screen += 1
        elif c["kind"] == "element":
            per[c["target"]] = per.get(c["target"], 0) + 1
    return screen, per


def _checks_body(panel, inp, d):
    chk = d["checks"]
    sm, cu = chk["summary"], chk["custom"]
    fails = [c for c in chk["items"] if not c["passed"]]
    rows = "".join(
        f'<li><button type="button" class="ss-check" data-kind="{esc(c["kind"])}" data-target="{esc(c["target"])}">'
        f'⚠ {esc(c["rule"])} {esc(c["target"])}: {esc(c["message"])}</button></li>' for c in fails
    ) or '<li class="ss-check-none">경고 없음</li>'
    return (f'<div data-panel-body="checks">'
            f'<p class="ss-check-sum">경고 {sm["failed"]} · 통과 {sm["passed"]}</p>'
            f'<p class="ss-check-custom">예외 요소 {cu["count"]}/{cu["total"]} (기준 {cu["max_percent"]}%)</p>'
            f'<ul class="ss-check-list">{rows}</ul></div>')


def _layers_body(panel, inp, d):
    return layer_icons.sprite() + f'<ul class="ss-layers" data-panel-body="layers">{layer_rows(d)}</ul>'


NODE_W, NODE_H, ROW, LANES = 150, 40, 64, 6
LINE_H, PAD_X = 16, 8
LABEL_W = NODE_W - 2 * PAD_X         # 노드 글자 한 줄의 최대 폭
CHAR_W, CAP_W, WIDE_W = 7, 11, 12    # 노드 글자 폭 추정(영문 소문자·숫자 / 대문자와 m·w / 한글 등 넓은 글자)


def _text_width(text):
    return sum(WIDE_W if ord(ch) > 0x2E7F else CAP_W if ch.isupper() or ch in "mw@%" else CHAR_W for ch in text)


def _wrap_label(text):
    """LABEL_W에 맞춘 줄 목록. 이으면 원문과 같다. 띄어쓰기에서 끊고, 한 줄보다 긴 낱말만 하이픈 뒤, 그래도 길면 글자에서 끊는다.
    노드를 넓히면 전이도 전체가 패널 폭에 맞춰 줄어 글자가 작아지므로 폭은 고정한다."""
    def fits(s):
        return _text_width(s.rstrip()) <= LABEL_W

    lines = [""]
    for word in re.findall(r"\s+|\S+\s*", text):
        if fits(lines[-1] + word):
            lines[-1] += word
            continue
        for part in [word] if fits(word) else re.findall(r"[^-]*-+|[^-]+", word):
            for piece in [part] if fits(part) else part:
                if lines[-1] and not fits(lines[-1] + piece):
                    lines.append("")
                lines[-1] += piece
    return lines


def _node_text(lines, x, top, size):
    """노드 글자. 한 줄이면 <text> 하나, 여러 줄이면 줄마다 <tspan>."""
    y = top + NODE_H // 2 + 4
    if len(lines) == 1:
        return f'<text x="{x}" y="{y}" font-size="{size}">{esc(lines[0])}</text>'
    spans = "".join(f'<tspan x="{x}" y="{y + n * LINE_H}">{esc(line)}</tspan>' for n, line in enumerate(lines))
    return f'<text x="{x}" y="{y}" font-size="{size}">{spans}</text>'


def _states_body(panel, inp, d):
    """상태 전이도 SVG. 상태를 모델 순서로 위에서 아래로 한 칸씩, 전이마다 화살표 하나.
    노드 폭은 고정이고 긴 이름은 줄을 바꿔 노드가 아래로 자란다. 그래서 글자 크기가 화면마다 같다.
    `by`가 있으면 실선, 없으면 점선. 화면 밖 대상은 맨 아래 한 줄."""
    states = d["states"]
    index = {st["id"]: n for n, st in enumerate(states)}
    outside = []
    for st in states:
        for t in st["transitions"]:
            if t["to"] not in index and isinstance(t["to"], str) and t["to"] not in outside:
                outside.append(t["to"])
    labels = [_wrap_label(f'{st["id"]} · {st["kind"] or ""}') for st in states]
    if outside:
        labels.append(_wrap_label(", ".join(outside)))
    heights = [NODE_H + (len(lines) - 1) * LINE_H for lines in labels]
    tops = [16 + sum(heights[:n]) + n * (ROW - NODE_H) for n in range(len(heights) + 1)]
    x0, edge = 24, 24 + NODE_W
    width, height = edge + 24 + 10 * LANES + 16, tops[-1]

    def mid(n):
        return tops[n] + heights[n] // 2

    out = [f'<svg class="ss-flow" data-panel-body="states" viewBox="0 0 {width} {height}" preserveAspectRatio="xMinYMin meet" role="img" aria-label="상태 전이도">',
           '<defs><marker id="ss-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto">'
           '<path d="M0 0L10 5L0 10z" fill="#555"/></marker></defs>']
    lane = 0
    for n, st in enumerate(states):
        for t in st["transitions"]:
            target = index.get(t["to"], len(states)) if isinstance(t["to"], str) else len(states)
            ys, ye = mid(n), mid(target)
            cx = edge + 24 + 10 * (lane % LANES)
            lane += 1
            if target == n:
                path = f"M{edge} {ys - 8} C{cx} {ys - 24} {cx} {ys + 24} {edge} {ys + 8}"
            else:
                path = f"M{edge} {ys} C{cx} {ys} {cx} {ye} {edge} {ye}"
            dash = "" if t["by"] else ' stroke-dasharray="4 3"'
            tip = esc(t["when"] or "") + (f" ({esc(t['by'])})" if t["by"] else "")
            out.append(f'<path class="ss-tr{"" if t["by"] else " is-auto"}" data-from="{esc(st["id"])}" data-to="{esc(t["to"])}" '
                       f'd="{path}" fill="none" stroke="#555"{dash} marker-end="url(#ss-arrow)"><title>{tip}</title></path>')
    for n, st in enumerate(states):
        out.append(f'<g class="ss-node" data-state="{esc(st["id"])}"><rect x="{x0}" y="{tops[n]}" width="{NODE_W}" height="{heights[n]}" '
                   f'rx="6" fill="#f2f2f2" stroke="#555"/>{_node_text(labels[n], x0 + PAD_X, tops[n], 12)}</g>')
    if outside:
        out.append(f'<g class="ss-node is-outside"><rect x="{x0}" y="{tops[-2]}" width="{NODE_W}" height="{heights[-1]}" '
                   f'rx="6" fill="none" stroke="#555" stroke-dasharray="2 2"/>{_node_text(labels[-1], x0 + PAD_X, tops[-2], 11)}</g>')
    out.append("</svg>")
    return "".join(out)


def _flow_icon(key):
    return f'<svg class="ss-flow-icon" aria-hidden="true"><use href="#ss-i-{esc(key)}"/></svg>'


def _flow_href(inp, target_id):
    """대상 화면 뷰어의 이 페이지 기준 상대 경로. 출력 경로 규칙은 목록과 같은 source.out_rel이다."""
    target = source.target_of(inp.targets, target_id)
    here = posixpath.dirname(source.out_rel(inp.model_rel, SUFFIX))
    return esc(quote(posixpath.relpath(source.out_rel(target.model_rel, SUFFIX), here), safe="/"))


def _flow_node(inp, row):
    """흐름 노드 하나. 아이콘·링크·덧붙임은 FLOW_KINDS 줄에서 읽는다."""
    kind = flow.FLOW_KINDS[row["kind"]]
    label = (f'<b>{esc(row["id"])}</b>' if row["kind"] != flow.EXTERNAL else esc(flow.target_label(flow.EXTERNAL)))
    if kind.note:
        label += f" <small>{esc(kind.note)}</small>"
    elif row["name"] and row["kind"] != flow.EXTERNAL:
        label += f' {esc(row["name"])}'
    body = _flow_icon(kind.icon) + label
    if kind.link:
        return f'<a class="ss-flow-node" data-kind="{esc(row["kind"])}" href="{_flow_href(inp, row["id"])}">{body}</a>'
    return f'<span class="ss-flow-node is-{esc(row["kind"])}" data-kind="{esc(row["kind"])}">{body}</span>'


FLOW_ARROW = '<span class="ss-flow-arrow" aria-hidden="true">→</span>'


def _flow_when(when):
    return f'<span class="ss-flow-when" title="{esc(when)}">{esc(when)}</span>' if when else ""


def _flow_chip(transition):
    return (f'<span class="ss-flow-tr" data-transition="{esc(transition)}">{esc(flow.transition_label(transition))}</span>'
            if transition else "")


def _flow_col(side, head, rows):
    body = "".join(rows) or '<p class="ss-flow-none">없음</p>'
    count = f' <span class="ss-flow-count">{len(rows)}</span>' if rows else ""
    return f'<div class="ss-flow-col is-{side}"><p class="ss-flow-head">{head}{count}</p>{body}</div>'


def _flow_body(panel, inp, d):
    """흐름 바(#80): 진입 | 이 화면 | 다음 화면. 진입·다음이 모두 비면 그리지 않는다."""
    fl = d["flow"]
    if not fl["entry"] and not fl["next"]:
        return ""
    # 화살표·노드·전환 방식은 한 덩이(.ss-flow-hop)로 감기지 않는다. 좁으면 조건이 다음 줄로 내려간다
    ins = [f'<div class="ss-flow-row">{_flow_when(r["when"])}<span class="ss-flow-hop">{_flow_node(inp, r)}{FLOW_ARROW}</span></div>'
           for r in fl["entry"]]
    outs = [f'<div class="ss-flow-row"><span class="ss-flow-hop">{FLOW_ARROW}{_flow_node(inp, r)}{_flow_chip(r["transition"])}</span>'
            f'{_flow_when(r["when"])}</div>' for r in fl["next"]]
    me = (f'<span class="ss-flow-node is-current" aria-current="page">{_flow_icon("screen")}'
          f'<b>{esc(inp.screen_id)}</b> {esc(inp.screen_name)}</span>')
    return (f'<nav class="ss-flow-bar" data-panel-body="flow" aria-label="화면 흐름">'
            f'{_flow_col("in", "진입", ins)}<div class="ss-flow-col is-me"><p class="ss-flow-head">이 화면</p>{me}</div>'
            f'{_flow_col("out", "다음 화면", outs)}</nav>')


PANEL_BODIES = {"layers": _layers_body, "states": _states_body, "checks": _checks_body, "props": _props_body, "flow": _flow_body}


def _href(e):
    return esc(quote(e.href, safe="/"))


def _chip(e, current):
    """버전 칩. current면 현행 변형, 그리지 못한 버전은 링크 없는 흐린 칩."""
    mark = " <b>현행</b>" if current else ""
    if e.href is None:
        cls = "ss-chip is-current is-dim" if current else "ss-chip is-dim"
        return f'<span class="{cls}">{esc(e.version)}{mark} 그리지 못함</span>'
    cls = "ss-chip is-current" if current else "ss-chip"
    return f'<a class="{cls}" href="{_href(e)}">{esc(e.version)}{mark}</a>'


def _menu(items):
    """"전체 N" 메뉴. 목록은 입력의 역순(입력이 오름차순이라 최신이 맨 위)."""
    lis = []
    for e in reversed(items):
        if e.href is None and e.current:
            lis.append(f'<li class="is-current is-dim"><span>{esc(e.version)} <em>현행 · 그리지 못함</em></span></li>')
        elif e.href is None:
            lis.append(f'<li class="is-dim"><span>{esc(e.version)} <em>그리지 못함</em></span></li>')
        elif e.current:
            lis.append(f'<li class="is-current"><a href="{_href(e)}">{esc(e.version)} <em>현행</em></a></li>')
        else:
            lis.append(f'<li><a href="{_href(e)}">{esc(e.version)}</a></li>')
    return (f'<details class="ss-menu"><summary>전체 {len(items)}</summary>'
            f'<ul class="ss-menu-list">{"".join(lis)}</ul></details>')


def _version_cell(items):
    """버전 칸: 현행 칩(현행이 여럿이면 마지막) + 버전이 둘 이상이면 메뉴."""
    current = [e for e in items if e.current]
    if current:
        head = _chip(current[-1], True)
    elif len(items) == 1:
        head = _chip(items[0], False)
    else:
        head = '<span class="ss-index-none">현행 없음</span>'
    return head + (_menu(items) if len(items) > 1 else "")


def _index_row(items):
    e = items[0]
    return (f'<tr class="ss-index-row"><td class="ss-index-id">{esc(e.screen_id)}</td><td>{esc(e.screen_name)}</td>'
            f'<td><div class="ss-index-versions">{_version_cell(items)}</div></td></tr>')


INDEX_TABLE_HEAD = ['<div class="ss-index-table">', "<table>",
                    '<colgroup><col class="is-id"><col class="is-name"><col class="is-versions"></colgroup>',
                    '<thead><tr><th scope="col">ID</th><th scope="col">화면</th><th scope="col">버전</th></tr></thead>',
                    "<tbody>"]
INDEX_TABLE_TAIL = ["</tbody>", "</table>", "</div>", "</section>"]


def render_index(entries):
    """앱마다 제목과 표(ID · 화면 · 버전). 입력 순서대로 앱, 화면으로 묶는다. 화면 하나가 표의 한 줄이다."""
    apps = []      # [(app, [(화면 키, [항목])])]
    for e in entries:
        if not apps or apps[-1][0] != e.app:
            apps.append((e.app, []))
        screens = apps[-1][1]
        key = (e.screen_id, e.screen_name)
        if not screens or screens[-1][0] != key:
            screens.append((key, []))
        screens[-1][1].append(e)
    parts = ["<!DOCTYPE html>", '<html lang="ko">', "<head>", '<meta charset="utf-8">', CSP_META,
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             f'<meta name="screen-spec-renderer" content="{esc(RENDERER_VERSION)}">',
             "<title>화면 목록</title>", "<style>", _asset("viewer.css") + "</style>", "</head>", '<body class="ss-index">',
             '<h1 class="ss-index-title">화면 목록</h1>']
    if not apps:
        parts.append('<p class="ss-index-empty">그린 화면이 없다.</p>')
    for app, screens in apps:
        parts += ['<section class="ss-app-group">', f"<h2>{esc(app)}</h2>"] + INDEX_TABLE_HEAD
        parts += [_index_row(items) for _key, items in screens]
        parts += INDEX_TABLE_TAIL
    parts += ["<script>", _asset("index.js") + "</script>", "</body>", "</html>"]
    return "\n".join(parts) + "\n"


BACKENDS["html-viewer"] = Backend(name="html-viewer", suffix=SUFFIX, screen=render_screen, index=render_index)
