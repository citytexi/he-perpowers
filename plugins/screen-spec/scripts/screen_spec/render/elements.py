"""요소 종류별 와이어프레임 그리기 함수(저충실도 와이어프레임).

종류를 더하려면 `@drawer("<종류>")` 함수를 하나 더한다. 모델의 모든 문자열은 esc를 거쳐 넣는다.
"""
import html
import re
from typing import Callable, NamedTuple

from ..model.normal import Normalized
from ..model.schema import OVERLAY_KINDS

DRAWERS = {}
MISSING = '<span class="ss-missing">문구 없음</span>'
LIST_ROWS = 3
_DATA_EL = re.compile(r' data-el="[^"]*"')
# 로딩 표시 방식 -> 그림 클래스와 안쪽 마크업. 모델 문자열을 클래스에 그대로 넣지 않는다. 여기 없는 값은 이름 글자로 그린다
LOADING_KINDS = {"spinner": ("is-spinner", ""), "skeleton": ("is-skeleton", "<i></i><i></i><i></i>"), "progress": ("is-progress", "<i></i>")}
_SVG = '<svg aria-hidden="true" focusable="false" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" stroke="currentColor" stroke-width="1.5">'
IMAGE_SVG = (_SVG.format(w=28, h=22) + '<rect x="1" y="1" width="26" height="20" rx="3"/><circle cx="9" cy="8" r="2.5"/>'
             '<path d="M1 18l8-7 6 5 4-3 8 6"/></svg>')
ICON_SVG = _SVG.format(w=24, h=24) + '<circle cx="12" cy="12" r="10.5"/><path d="M8 8l8 8M16 8l-8 8"/></svg>'


def esc(s):
    """HTML 텍스트·속성 값용 이스케이프. 모델 문자열은 모두 이것을 거친다."""
    out = html.escape(str(s), quote=True)
    return out.replace("\r", "&#13;").replace(" ", "&#x2028;").replace(" ", "&#x2029;")


class Draw(NamedTuple):
    state: str
    vis: dict            # 요소 ID -> shown | hidden | unspecified
    norm: Normalized
    children: Callable   # (요소 ID) -> 그 요소의 자식 마크업을 모델 순서로 이은 것


def drawer(type_name):
    def register(fn):
        DRAWERS[type_name] = fn
        return fn
    return register


def wireframe(norm, state, vis, overlays=None):
    """최상위부터 모델 순서로 그린 마크업. 숨은 요소도 넣는다(JS가 클래스로 보이고 숨긴다).

    overlays는 겹쳐 뜨는 요소({최상위 요소 ID: overlay 매핑}, overlays.of)다. 있으면 본문을 한 덩이로 묶고 그 위에 층을 얹는다.
    """
    draw = Draw(state, vis, norm, None)
    draw = draw._replace(children=lambda eid: _siblings(draw, eid))
    return _layers(draw, overlays) if overlays else _siblings(draw, None)


def _layers(draw, overlays):
    """본문 묶음과 겹쳐 뜨는 요소마다 층 하나. 뒤를 막는 요소 가운데 맨 위 것의 층 바로 앞에 어두운 면을 한 장 둔다."""
    top = [eid for eid in draw.norm.siblings.get(None, ()) if eid in draw.norm.elements]
    blockers = [eid for eid in overlays if overlays[eid].get("blocks_behind") is True and draw.vis.get(eid) != "hidden"]
    out = ['<div class="ss-wire-body">', *(_element(draw, eid) for eid in top if eid not in overlays), "</div>"]
    for eid, overlay in overlays.items():
        if blockers and eid == blockers[-1]:
            out.append('<div class="ss-scrim"></div>')
        kind = overlay.get("kind")
        cls = f"ss-over is-{kind}" if kind in OVERLAY_KINDS else "ss-over"   # 모델 문자열을 클래스에 그대로 넣지 않는다
        out.append(f'<div class="{cls}">{_element(draw, eid, " is-overlay")}</div>')
    return "".join(out)


def _siblings(draw, parent):
    return "".join(_element(draw, eid) for eid in draw.norm.siblings.get(parent, ()) if eid in draw.norm.elements)


def _element(draw, eid, extra=""):
    """요소 하나의 마크업. extra는 바깥 상자에 더할 클래스(앞에 빈칸을 둔다)."""
    el = draw.norm.elements[eid]
    kind = el.get("type") if el.get("type") in DRAWERS else "legacy"
    shown = draw.vis.get(eid, "unspecified")
    badge = '<span class="ss-badge">노출 미지정</span>' if shown == "unspecified" else ""
    return (f'<div class="ss-el ss-{kind} is-{shown}{extra}" data-el="{esc(eid)}">{badge}{DRAWERS[kind](el, draw)}</div>')


def _props(el):
    value = el.get("props")
    return value if isinstance(value, dict) else {}


def _phrase(value, state):
    """문구 값: 문자열은 그대로, 매핑은 그 상태 키의 값, 없으면 빈 칸 표시."""
    if isinstance(value, dict):
        value = value.get(state)
    return esc(value) if isinstance(value, str) else MISSING


def _disabled(el, draw):
    names = _props(el).get("disabled_in")
    return " is-disabled" if isinstance(names, list) and draw.state in names else ""


@drawer("container")
def _container(el, draw):
    layout = el.get("layout") if isinstance(el.get("layout"), dict) else {}
    classes = ["ss-box"]
    for key in ("direction", "align"):
        if isinstance(layout.get(key), str):
            classes.append(f"{key}-{esc(layout[key])}")
    if el.get("scroll") is True:
        classes.append("is-scroll")
    return f'<div class="{" ".join(classes)}">{draw.children(el["id"])}</div>'


@drawer("text")
def _text(el, draw):
    return f'<p class="ss-body">{_phrase(_props(el).get("text"), draw.state)}</p>'


@drawer("button")
def _button(el, draw):
    return f'<span class="ss-btn{_disabled(el, draw)}">{_phrase(_props(el).get("label"), draw.state)}</span>'


@drawer("link")
def _link(el, draw):
    return f'<span class="ss-link-text{_disabled(el, draw)}">{_phrase(_props(el).get("label"), draw.state)}</span>'


@drawer("input")
def _input(el, draw):
    props = _props(el)
    kind = props.get("input_kind")
    small = f'<small class="ss-kind">{esc(kind)}</small>' if isinstance(kind, str) else ""
    label = f'<span class="ss-label">{_phrase(props["label"], draw.state)}</span>' if "label" in props else ""
    head = f'<span class="ss-input-head">{label}{small}</span>' if label or small else ""
    # placeholder는 선택 항목이다. 없으면 빈 칸으로 그리고 "문구 없음"을 띄우지 않는다
    hint = _phrase(props["placeholder"], draw.state) if "placeholder" in props else ""
    multi = " is-multiline" if kind == "multiline" else ""
    return f'{head}<span class="ss-field{multi}">{hint}</span>'


@drawer("image")
def _image(el, draw):
    props = _props(el)
    anim = props.get("animation") if isinstance(props.get("animation"), dict) else {}
    kind = f' <small class="ss-kind">{esc(anim["kind"])}</small>' if isinstance(anim.get("kind"), str) else ""
    alt = f' role="img" aria-label="{esc(props["alt"])}"' if isinstance(props.get("alt"), str) else ""
    asset = esc(props["asset"]) if isinstance(props.get("asset"), str) else ""
    caption = f'<span class="ss-caption">{asset}{kind}</span>' if asset or kind else ""
    return f'<span class="ss-picture"{alt}>{IMAGE_SVG}</span>{caption}'


@drawer("list")
def _list(el, draw):
    real = draw.children(el["id"])
    copy = _DATA_EL.sub("", real)
    rows = [f'<div class="ss-item">{real}</div>']
    rows += [f'<div class="ss-item" aria-hidden="true">{copy}</div>'] * (LIST_ROWS - 1)
    return "".join(rows)


@drawer("loading")
def _loading(el, draw):
    name = _props(el).get("indicator")
    if isinstance(name, str) and name in LOADING_KINDS:
        cls, inner = LOADING_KINDS[name]
        return f'<span class="ss-indicator {cls}">{inner}</span><small class="ss-kind">{name}</small>'
    return f'<span class="ss-placeholder">{esc(name) if isinstance(name, str) else ""}</span>'


@drawer("icon")
def _icon(el, draw):
    name = _props(el).get("name")
    caption = f'<span class="ss-caption">{esc(name)}</span>' if isinstance(name, str) else ""
    return f'<span class="ss-icon-mark">{ICON_SVG}</span>{caption}'


@drawer("custom")
def _custom(el, draw):
    body = _props(el).get("html")
    return f'<iframe sandbox="" srcdoc="{esc(body) if isinstance(body, str) else ""}" title="예외 요소"></iframe>'


@drawer("legacy")
def _legacy(el, draw):
    name = el.get("legacy_type")
    return f'<span class="ss-placeholder">{esc(name) if isinstance(name, str) else "legacy"}</span>'
