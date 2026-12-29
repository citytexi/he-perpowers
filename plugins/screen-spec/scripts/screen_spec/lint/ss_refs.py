"""SS-22: 화면 모델 0.2 참조 규칙 (storage-rules §7, 설계 5.3·5.5).

스키마 검증(SS-09)을 통과하고 앵커·별칭으로 겹친 노드가 없는 0.2 이후 모델만 본다. 구조가 깨진 모델에서 참조를 따지면
같은 원인이 여러 줄로 번지기 때문이다.
메시지 앞의 `<ID>:`는 그 요소나 상태의 ID다. 상태 전이 인덱스 `[n]`은 스키마 오류 경로처럼 0부터 센다.
"""
from ..compat import ERROR
from ..model.normal import walk_elements
from . import screens
from .core import Issue, guarded
from .ss_model import load_model, structure_ok

COPY_KEYS = ("text", "label", "placeholder")
FLOW_TARGETS = ("next", "back", "external")


def check(ctx):
    """이 모듈의 위반 목록. 한 번만 계산해 ctx.memo("ss.refs.issues")에 둔다(lint, DS 건너뛰기 판정, render가 같이 쓴다)."""
    return ctx.memo("ss.refs.issues", "all", lambda: list(_check(ctx)))


def _check(ctx):
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            yield from guarded(ctx, __name__, rel, lambda: _model(ctx, rel))


def _model(ctx, rel):
    model, _ = load_model(ctx, rel)
    if model is None or not structure_ok(ctx, rel, model):
        return
    states = [st["id"] for st in model["states"]]
    state_ids = set(states)
    elements = list(walk_elements(model["elements"]))
    element_ids = {el["id"] for el, _ in elements}
    # 요소마다 (visible_in이 있는 가장 가까운 조상 | None, 조상 visible_in의 교집합 | None).
    # walk_elements는 부모를 자식보다 먼저 내고, 겹친 노드가 없는 모델이라 id()가 요소마다 하나다.
    scope = {}
    for el, parent in elements:
        near, eff = scope[id(parent)] if parent is not None else (None, None)
        for msg in _element(el, parent, near, eff, state_ids):
            yield Issue("SS-22", ERROR, rel, f"{el['id']}: {msg}")
        own = el.get("visible_in")
        if own is not None:
            near, eff = el, set(own) if eff is None else eff & set(own)
        scope[id(el)] = (near, eff)
    screens_next = {ctx.nfc(t) for item in model["next"] for t in item["to"]}
    allowed = state_ids | set(FLOW_TARGETS)
    for st in model["states"]:
        for n, tr in enumerate(st.get("transitions", [])):
            by = tr.get("by")
            if by is not None and by not in element_ids:
                yield Issue("SS-22", ERROR, rel, f"{st['id']}: transitions[{n}].by {by}는 이 모델의 요소 ID가 아니다")
            to = tr["to"]
            if to not in allowed and ctx.nfc(to) not in screens_next:
                yield Issue("SS-22", ERROR, rel,
                            f"{st['id']}: transitions[{n}].to {to}는 상태 ID, next, back, external, "
                            "next[].to의 화면 ID 중 하나가 아니다")


def _element(el, parent, near, eff, state_ids):
    """요소 하나의 SS-22 메시지(앞의 `<ID>: ` 없이).

    parent: 바로 위 요소(최상위면 None).
    near: visible_in이 있는 가장 가까운 조상(없으면 None). 노출 포함 검사는 이 조상과 한다.
    메시지는 near가 parent면 `부모`, 더 위 조상이면 `조상`으로 적는다.
    조상마다 자기의 near와 비교하므로 사슬 전체가 검사된다. eff: 조상 visible_in의 교집합(없으면 None).
    """
    if parent is not None and "overlay" in el:
        yield "overlay는 최상위 요소에만 쓴다"
    visible = el.get("visible_in")
    for x in _unique(visible or []):
        if x not in state_ids:
            yield f"visible_in의 {x}는 이 모델의 상태 ID가 아니다"
    if visible is not None and near is not None:
        outside = [x for x in _unique(visible) if x in state_ids and x not in near["visible_in"]]
        if outside:
            who = "부모" if near is parent else "조상"
            yield f"visible_in이 {who} {near['id']}의 visible_in 밖이다: {', '.join(outside)}"
    props = el.get("props") or {}
    for x in _unique(props.get("disabled_in") or []):
        if x not in state_ids:
            yield f"props.disabled_in의 {x}는 이 모델의 상태 ID가 아니다"
    empty = props.get("empty_state")
    if empty is not None and empty not in state_ids:
        yield f"props.empty_state의 {empty}는 이 모델의 상태 ID가 아니다"
    # 자기 visible_in이 없으면 조상들의 visible_in 안에서만 보인다. 조상에도 없으면 모든 상태다
    shown = set(visible) if visible is not None else (eff if eff is not None else state_ids)
    for key in COPY_KEYS:
        value = props.get(key)
        if isinstance(value, dict):
            for k in value:
                if k not in shown:
                    yield f"props.{key}의 키 {k}는 이 요소가 보이는 상태가 아니다"


def _unique(values):
    return list(dict.fromkeys(values))
