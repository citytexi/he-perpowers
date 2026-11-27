"""화면 하나의 패널 데이터. 뷰어 JS가 읽는 JSON 값이다(set·tuple 없이 목록·사전·문자열·숫자만)."""
from ..model.normal import flow
from . import panels, visibility


def panel_data(inp):
    state_ids = [st["id"] for st in inp.states]
    vis = visibility.compute(inp.norm, state_ids)
    out = {
        "screen": _screen(inp),
        "default_state": next((st["id"] for st in inp.states if st.get("kind") == "default"), None),
        "visibility": vis,
        "checks": {},
    }
    for panel in panels.PANELS:
        out[panel.id] = panel.build(inp, vis)
    return out


def _screen(inp):
    return {
        "id": inp.screen_id, "name": inp.screen_name, "title": inp.title, "app": inp.app,
        "version": "v%d.%d.%d" % inp.version, "parent_version": inp.parent_version,
        "schema_version": inp.schema_version, "source": inp.model_rel,
        "entry": flow(inp.norm.entry, "from"),
        "next": [_next(it) for it in inp.norm.next],
        "counts": {"elements": len(inp.norm.elements), "states": len(inp.states),
                   "open": None if inp.doc.open_items is None else len(inp.doc.open_items)},   # None: 알 수 없음
    }


def _next(item):
    if not isinstance(item, dict):
        return item
    return {"when": item.get("when"), "to": item.get("to"), "transition": item.get("transition")}
