"""화면 모델을 lint가 쓰기 좋은 평평한 형태로 펼친다. 깨진 입력에도 예외 없이 끝난다."""
from dataclasses import dataclass, field

from .migrate import to_latest

MAX_DEPTH = 64  # validate.py의 깊이 제한과 같다. 깊이 0~64를 펼친다.


@dataclass
class Normalized:
    elements: dict = field(default_factory=dict)   # id -> 요소 고유 필드 + parent
    siblings: dict = field(default_factory=dict)   # 부모 id(최상위는 None) -> 자식 id 목록
    states: dict = field(default_factory=dict)
    entry: list = field(default_factory=list)
    next: list = field(default_factory=list)


def _children(el):
    """요소의 자식 항목 목록. list.item은 유일한 자식이다."""
    out = []
    kids = el.get("children")
    if isinstance(kids, list):
        out.extend(kids)
    if "item" in el:
        out.append(el["item"])
    return out


def _walk(items, parent, depth):
    """깊이 우선으로 (요소, 부모 id)를 낸다. dict가 아니거나 id가 문자열이 아닌 항목은 건너뛴다."""
    if not isinstance(items, list):
        return
    for el in items:
        if not isinstance(el, dict) or not isinstance(el.get("id"), str):
            continue
        yield el, parent
        if depth < MAX_DEPTH:
            yield from _walk(_children(el), el["id"], depth + 1)


def _list(value):
    return value if isinstance(value, list) else []


def normalize(model):
    latest = to_latest(model)
    n = Normalized()
    for el, parent in _walk(latest.get("elements"), None, 0):
        eid = el["id"]
        n.siblings.setdefault(parent, []).append(eid)
        if eid not in n.elements:
            own = {k: v for k, v in el.items() if k not in ("children", "item")}
            own["parent"] = parent
            n.elements[eid] = own
    for st in _list(latest.get("states")):
        if isinstance(st, dict) and isinstance(st.get("id"), str):
            n.states.setdefault(st["id"], st)
    n.entry = _list(latest.get("entry"))
    n.next = _list(latest.get("next"))
    return n


def flow(items, key):
    """entry/next 항목에서 `when`과 `key`("from" 또는 "to")만 남긴다. dict가 아닌 항목은 그대로 둔다."""
    return [{k: it[k] for k in ("when", key) if k in it} if isinstance(it, dict) else it for it in items]


def all_element_ids(model):
    """깊이 우선, 모델 순서의 모든 요소 ID(item 포함). 같은 ID도 나온 만큼 모두 낸다."""
    elements = model.get("elements") if isinstance(model, dict) else None
    return [el["id"] for el, _ in _walk(elements, None, 0)]
