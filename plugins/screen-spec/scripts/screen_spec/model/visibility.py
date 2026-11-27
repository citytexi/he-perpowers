"""상태별 요소 노출 계산 (설계 5.3).

결과 값: "shown"(그 상태에 보인다고 적었다) | "hidden"(보이지 않는다) | "unspecified"(적지 않아 알 수 없다).
"""
SHOWN, HIDDEN, UNSPECIFIED = "shown", "hidden", "unspecified"


def compute(norm, state_ids):
    """상태 ID -> 요소 ID -> shown | hidden | unspecified.

    - 요소가 `visible_in`을 적었으면 그 집합이 답이다.
    - 적지 않은 잎은 가장 가까운 `visible_in` 조상 집합 안에서 unspecified, 밖에서 hidden이다. 그런 조상이 없으면 unspecified다.
    - 적지 않은 컨테이너(자식이 있는 요소)는 자식 결과의 합이다: 하나라도 unspecified면 unspecified, 하나라도 shown이면 shown, 아니면 hidden.
    """
    own = {eid: _own_set(el) for eid, el in norm.elements.items()}
    return {sid: _one_state(norm, own, sid) for sid in state_ids}


def _own_set(el):
    value = el.get("visible_in")
    return frozenset(v for v in value if isinstance(v, str)) if isinstance(value, list) else None


def _ancestor_set(norm, own, eid):
    """eid의 가장 가까운 `visible_in` 조상 집합. 없으면 None."""
    seen = set()
    parent = norm.elements[eid].get("parent")
    while parent is not None and parent not in seen:
        seen.add(parent)
        if own.get(parent) is not None:
            return own[parent]
        parent = norm.elements.get(parent, {}).get("parent")
    return None


def _one_state(norm, own, sid):
    result = {}

    def resolve(eid):
        if eid in result:
            return result[eid]
        mine = own[eid]
        # 실제 자식(parent가 eid인 요소)으로만 내려간다. 같은 ID가 자기 아래에 다시 나오면(x > y > x)
        # siblings에는 y -> x가 생기지만 elements는 처음 자리만 남겨 x의 부모가 y가 아니다. 그 길로 가면 끝없이 돈다
        kids = [k for k in norm.siblings.get(eid, ()) if norm.elements.get(k, {}).get("parent") == eid]
        if mine is not None:
            value = SHOWN if sid in mine else HIDDEN
        elif kids:
            values = [resolve(k) for k in kids]
            value = UNSPECIFIED if UNSPECIFIED in values else SHOWN if SHOWN in values else HIDDEN
        else:
            above = _ancestor_set(norm, own, eid)
            value = UNSPECIFIED if above is None or sid in above else HIDDEN
        result[eid] = value
        return value

    for eid in norm.elements:
        resolve(eid)
    return {eid: result[eid] for eid in norm.elements}
