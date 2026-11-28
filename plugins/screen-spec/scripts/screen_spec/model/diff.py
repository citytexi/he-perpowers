"""두 화면 모델의 구조 차이를 JSON 값으로 낸다. 파일을 읽지 않는 순수 함수다.

같은 입력은 같은 바이트를 낸다. 출력 순서에 set·dict 순회 순서를 쓰지 않고 모델 순서나 정렬을 쓴다.
"""
import json

from .compare import same
from .normal import normalize

FORMAT = "screen-spec-diff"
FORMAT_VERSION = "1"


class DiffRefused(Exception):
    """비교할 수 없는 모델(알 수 없는 schema_version 등)."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _schema_version(model):
    return model.get("schema_version") if isinstance(model, dict) else None


def _side(version, model):
    sv = _schema_version(model)
    return {"version": version, "schema_version": sv, "migrated": sv != "0.2"}


def _moved(a, b):
    """a→b에서 최장 공통 부분열 밖에 있는 b의 원소. 같은 길이면 b 쪽을 먼저 줄인다."""
    L = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(b)):
            L[i + 1][j + 1] = L[i][j] + 1 if a[i] == b[j] else max(L[i][j + 1], L[i + 1][j])
    keep, i, j = set(), len(a), len(b)
    while i and j:
        if a[i - 1] == b[j - 1]:
            keep.add(b[j - 1])
            i -= 1
            j -= 1
        elif L[i][j - 1] >= L[i - 1][j]:
            j -= 1
        else:
            i -= 1
    return [x for x in b if x not in keep]


def _changed_keys(a, b, skip=()):
    keys = sorted((set(a) | set(b)) - set(skip))
    return [k for k in keys if not (k in a and k in b and same(a[k], b[k]))]


def _entry(eid, change, props=None, parent=None, order=None):
    return {"id": eid, "change": change, "props": props or [], "parent": parent, "order": order,
            "custom_content": False, "reasons": [], "unexplained": None}


def _orders(o, n):
    """공통 부모마다 부모가 같은 형제의 순서 변경. 요소 id -> order 항목."""
    same_parent = {i for i in o.elements if i in n.elements and o.elements[i]["parent"] == n.elements[i]["parent"]}
    out = {}
    for p in n.siblings:
        if p not in o.siblings:
            continue
        a = [i for i in o.siblings[p] if i in same_parent]
        b = [i for i in n.siblings[p] if i in same_parent]
        for eid in _moved(a, b):
            out[eid] = {"parent": p, "from_index": o.siblings[p].index(eid), "to_index": n.siblings[p].index(eid)}
    return out


def _elements(o, n):
    orders = _orders(o, n)
    out = []
    for eid, new_el in n.elements.items():
        if eid not in o.elements:
            out.append(_entry(eid, "added"))
            continue
        old_el = o.elements[eid]
        props = _changed_keys(old_el, new_el, skip=("parent",))
        parent = None
        if old_el["parent"] != new_el["parent"]:
            parent = {"from": old_el["parent"], "to": new_el["parent"]}
        order = orders.get(eid)
        if props or parent or order:
            out.append(_entry(eid, "changed", props, parent, order))
    out.extend(_entry(eid, "removed") for eid in o.elements if eid not in n.elements)
    return out


def _states(o, n):
    out = []

    def item(sid, change, fields):
        return {"id": sid, "change": change, "fields": fields, "reasons": [], "unexplained": None}

    for sid, st in n.states.items():
        if sid not in o.states:
            out.append(item(sid, "added", []))
        else:
            fields = _changed_keys(o.states[sid], st)
            if fields:
                out.append(item(sid, "changed", fields))
    out.extend(item(sid, "removed", []) for sid in o.states if sid not in n.states)
    return out


def _flow(o, n):
    return [{"id": k, "change": "changed", "reasons": [], "unexplained": None}
            for k in ("entry", "next") if not same(getattr(o, k), getattr(n, k))]


def compare(old_model, new_model, history_rows, *, from_version, to_version, screen_id):
    try:
        o, n = normalize(old_model), normalize(new_model)
    except ValueError as exc:
        raise DiffRefused(str(exc)) from exc
    elements, states, flow = _elements(o, n), _states(o, n), _flow(o, n)
    entries = elements + states + flow
    summary = {
        "added": sum(e["change"] == "added" for e in elements + states),
        "removed": sum(e["change"] == "removed" for e in elements + states),
        "changed": sum(e["change"] == "changed" for e in entries),
        "moved": sum(bool(e["parent"] or e["order"]) for e in elements),
        "unexplained": sum(e["unexplained"] is True for e in entries),
    }
    return {
        "format": FORMAT,
        "format_version": FORMAT_VERSION,
        "screen_id": screen_id,
        "from": _side(from_version, old_model),
        "to": _side(to_version, new_model),
        "history": {"available": False, "error": None},
        "elements": elements,
        "states": states,
        "flow": flow,
        "summary": summary,
    }


def to_json(result):
    return json.dumps(result, ensure_ascii=False, indent=2) + "\n"
