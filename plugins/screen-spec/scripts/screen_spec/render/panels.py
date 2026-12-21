"""뷰어 패널 등록 목록. 패널마다 데이터 키 하나(키 이름은 바꾸지 않는다)와 화면 자리 하나를 가진다.

#9·#10은 이 목록에 Panel을 더한다. `center-bottom` 자리에는 흐름 바(`flow`, render/flow.py)가 있다.
"""
import re
from typing import Callable, NamedTuple

from ..lint import ss_model
from ..model import diff, readiness
from .. import outfile
from . import flow, overlays, visibility

SLOTS = ("mode", "left", "center-bottom", "right-tab")
ELEMENT_FIELDS = ("name", "type", "legacy_type", "parent", "visible_in", "a11y", "props", "layout", "scroll", "description")
_VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


class Panel(NamedTuple):
    id: str
    slot: str
    title: str
    build: Callable   # (ScreenInput, 노출 계산 결과) -> 이 패널의 데이터 값


def _inspect(inp, vis):
    return {}


def _layers(inp, vis):
    out = []
    over = overlays.of(inp)

    def walk(parent, depth):
        for eid in inp.norm.siblings.get(parent, []):
            el = inp.norm.elements[eid]
            out.append({"id": eid, "parent": parent, "depth": depth, "name": el.get("name"), "type": el.get("type"),
                        "has_children": bool(inp.norm.siblings.get(eid)), "overlay": over.get(eid)})
            walk(eid, depth + 1)

    walk(None, 0)
    return out


def _states(inp, vis):
    return [{"id": st["id"], "kind": st.get("kind"), "description": st.get("description"),
             "transitions": [{"when": t.get("when"), "to": t.get("to"), "by": t.get("by")}
                             for t in st.get("transitions") or [] if isinstance(t, dict)]}
            for st in inp.states]


def _checks(inp, vis):
    items = [{"rule": c.rule, "level": c.level, "kind": c.kind, "target": c.target, "passed": c.passed,
              "title": readiness.RULES[c.rule][1], "message": c.message}
             for c in readiness.evaluate(inp.norm, inp.screen_id, inp.custom_max_percent,
                                         legacy=not ss_model.schema_checked({"schema_version": inp.schema_version}))]
    failed = sum(1 for c in items if not c["passed"])
    count, total = readiness.custom_ratio(inp.norm)
    return {"items": items, "summary": {"failed": failed, "passed": len(items) - failed},
            "custom": {"count": count, "total": total, "max_percent": inp.custom_max_percent}}


def _props(inp, vis):
    actions = {}
    for st in inp.states:
        for t in st.get("transitions") or []:
            if isinstance(t, dict) and isinstance(t.get("by"), str):
                actions.setdefault(t["by"], []).append({"state": st["id"], "when": t.get("when"), "to": t.get("to")})
    rows = _rows(inp)
    over = overlays.of(inp)
    open_items = inp.doc.open_items or []
    out = {}
    for eid, el in inp.norm.elements.items():
        entry = {f: el.get(f) for f in ELEMENT_FIELDS}
        entry["overlay"] = over.get(eid)
        entry["actions"] = actions.get(eid, [])
        entry["history"] = [r["version"] for r in rows if any(t[1:] == eid for t in r["changed"])]
        entry["open"] = [item for item in open_items if "`%s`" % eid in item]
        out[eid] = entry
    return out


def _rows(inp):
    """개정 이력 행을 최신순으로. bump은 바로 앞 행 버전과 숫자로 비교한다(첫 행 None)."""
    out, prev = [], None
    for n, row in enumerate(inp.doc.history or []):
        cur = _numbers(row.version)
        out.append({"version": row.version, "date": row.date, "kind": "생성" if n == 0 else "수정", "bump": _bump(prev, cur),
                    "items": [{"text": i.text, "ids": list(i.ids)} for i in row.items], "changed": list(row.changed)})
        prev = cur
    return out[::-1]


def _numbers(text):
    m = _VERSION.fullmatch(text)
    return tuple(int(g) for g in m.groups()) if m else None


def _bump(prev, cur):
    if prev is None or cur is None:
        return None
    for name, a, b in zip(("major", "minor", "patch"), prev, cur):
        if a != b:
            return name if b > a else None
    return None


def _history(inp, vis):
    """error는 개정 이력을 읽지 못했을 때만 채운다. 미확정 사항만 못 읽었으면 None이고 행은 그대로 그린다."""
    return {"rows": _rows(inp), "error": inp.doc.history_error}


def _compare(inp, vis):
    """직전 버전과의 비교. 비교할 수 없으면 available False와 이유(설계 7절)."""
    old = inp.parent
    if old is None:
        if inp.parent_failed:
            return {"available": False, "reason": "직전 버전 %s 모델에 검증 오류가 있다" % inp.parent_version}
        if inp.parent_version is not None:
            return {"available": False, "reason": "직전 버전 %s 모델이 없다" % inp.parent_version}
        return {"available": False, "reason": "첫 버전이다"}
    label = "v%d.%d.%d" % inp.version
    try:
        result = diff.compare(old.model, inp.model, inp.doc.history, from_version=inp.parent_version,
                              to_version=label, screen_id=inp.screen_id)
        before = compare_before(old, inp.parent_version)
    except diff.DiffRefused as exc:
        return {"available": False, "reason": exc.reason}
    except Exception as exc:   # 비교의 내부 오류가 잘 그려지던 화면 페이지 전체를 망치지 않게 탭만 끈다
        return {"available": False, "reason": "비교 중 내부 오류: " + outfile.exc_line(exc)}
    return {"available": True, "diff": result, "before": before}


def compare_before(old, version):
    """비교 패널의 `before`: 옛 버전 입력의 상태·레이어·가시성. 비교 전용 페이지(diff 명령)도 이 함수를 쓴다."""
    before_vis = visibility.compute(old.norm, [st["id"] for st in old.states])
    return {"version": version,
            "default_state": next((st["id"] for st in old.states if st.get("kind") == "default"), None),
            "states": [st["id"] for st in old.states], "layers": _layers(old, before_vis), "visibility": before_vis}


PANELS = [
    Panel("inspect", "mode", "검사", _inspect),
    Panel("compare", "mode", "비교", _compare),
    Panel("layers", "left", "레이어", _layers),
    Panel("states", "left", "상태 전이", _states),
    Panel("checks", "left", "검사", _checks),
    Panel("flow", "center-bottom", "흐름", flow.build),
    Panel("props", "right-tab", "속성", _props),
    Panel("history", "right-tab", "이력", _history),
]
