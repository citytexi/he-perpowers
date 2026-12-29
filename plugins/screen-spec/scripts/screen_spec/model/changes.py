"""버전 단위와 바뀐 ID 계산. SS-14·SS-15와 `draft bump`가 같이 쓴다(storage-rules §5, §8).

순수 계산만 한다. 파일을 읽거나 쓰지 않는다. 정규화할 수 없는 모델은 ValueError를 그대로 올린다.
"""
from .compare import same
# _orders는 diff.py의 비공개 함수다. diff.py는 렌더러 원본(renderer-versions.txt)이라 고치지 않고 가져다 쓴다.
from .diff import _orders
from .normal import flow, normalize

MAJOR, MINOR, PATCH = "major", "minor", "patch"
FLOW = ("entry", "next")
SHAPE = ("elements", "states")
FIRST, NONE = "최초", "없음"


def flow_pairs(n, pn):
    """마이너 올림이 보는 쌍: entry·next의 흐름 투영(when과 from/to)."""
    return (("entry", flow(n.entry, "from"), flow(pn.entry, "from")),
            ("next", flow(n.next, "to"), flow(pn.next, "to")))


def full_pairs(n, pn):
    """패치 올림이 보는 쌍: entry·next 전체와 요소(elements·siblings)·상태. siblings 차이는 elements로 보고한다."""
    return (("entry", n.entry, pn.entry), ("next", n.next, pn.next),
            ("elements", n.elements, pn.elements), ("elements", n.siblings, pn.siblings),
            ("states", n.states, pn.states))


def sets(cur, old):
    """(추가, 삭제, 내용 변경, 지금 있는 ID, 부모에 있던 ID). cur·old: {"elements"|"states": {ID: 필드}}. 흐름 키는 다루지 않는다."""
    ids = set().union(*cur.values(), *old.values())
    in_cur = {i for i in ids if any(i in cur[k] for k in SHAPE)}
    in_old = {i for i in ids if any(i in old[k] for k in SHAPE)}
    added = in_cur - in_old
    removed = in_old - in_cur
    changed = {i for i in in_cur & in_old if any(not same(cur[k].get(i), old[k].get(i)) for k in SHAPE)}
    return added, removed, changed, in_cur, in_old


def flow_keys(n, pn):
    """정규화 값이 달라진 흐름 키(entry·next). n·pn은 normalize 결과."""
    return {k for k in FLOW if not same(getattr(n, k), getattr(pn, k))}


def shape_sets(n, pn):
    """(추가, 삭제, 내용 변경). 요소·상태만 본다. n·pn은 normalize 결과."""
    added, removed, changed, _, _ = sets({"elements": n.elements, "states": n.states},
                                         {"elements": pn.elements, "states": pn.states})
    return added, removed, changed


def _unit(n, pn):
    """unit의 본체. n·pn은 normalize 결과."""
    if any(not same(cur, old) for _, cur, old in flow_pairs(n, pn)):
        return MAJOR
    if any(not same(cur, old) for _, cur, old in full_pairs(n, pn)):
        return MINOR
    return PATCH


def unit(model, pmodel):
    """부모에서 지금으로 가는 버전 단위. 흐름이 다르면 MAJOR, 아니고 모양이 다르면 MINOR, 아니면 PATCH."""
    return _unit(normalize(model), normalize(pmodel))


def _changed_ids(n, pn):
    """changed_ids의 본체. n·pn은 normalize 결과."""
    added, removed, changed = shape_sets(n, pn)
    changed = changed | flow_keys(n, pn) | set(_orders(pn, n))
    return ([f"+{i}" for i in sorted(added)] + [f"~{i}" for i in sorted(changed)]
            + [f"-{i}" for i in sorted(removed)])


def changed_ids(model, pmodel):
    """부호 붙은 바뀐 ID 목록. `+` 묶음, `~` 묶음, `-` 묶음 순이고 묶음 안은 ID 사전순.

    내용이 같아도 순서가 바뀐 요소와 바뀐 흐름 키(entry·next)는 `~`로 넣는다.
    """
    return _changed_ids(normalize(model), normalize(pmodel))


def next_version(parent, unit):
    """부모 버전에서 단위만큼 올린 새 버전. 부모가 없으면 (0, 0, 1)."""
    if parent is None:
        return (0, 0, 1)
    x, y, z = parent
    if unit == MAJOR:
        return (x + 1, 0, 0)
    if unit == MINOR:
        return (x, y + 1, 0)
    return (x, y, z + 1)


def compute(model, pmodel, parent):
    """(새 버전, `바뀐 ID` 칸 값). 부모가 없으면 ((0, 0, 1), "최초"), 바뀐 게 없으면 "없음"."""
    if parent is None:
        return (0, 0, 1), FIRST
    n, pn = normalize(model), normalize(pmodel)
    u = _unit(n, pn)
    version = next_version(parent, u)
    if u == PATCH:
        return version, NONE
    return version, ", ".join(_changed_ids(n, pn))
