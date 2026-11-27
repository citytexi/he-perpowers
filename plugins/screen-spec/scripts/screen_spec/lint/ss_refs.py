"""SS-22: 화면 모델 0.2 참조 규칙 (storage-rules §7, 설계 5.3·5.5).

스키마 검증(SS-09)을 통과한 0.2 이후 모델만 본다. 구조가 깨진 모델에서 참조를 따지면 같은 원인이 여러 줄로 번지기 때문이다.
메시지 앞의 `<ID>:`는 그 요소나 상태의 ID다. 상태 전이 인덱스 `[n]`은 스키마 오류 경로처럼 0부터 센다.
"""
from ..compat import ERROR
from ..model.normal import MAX_DEPTH
from . import screens
from .core import Issue, guarded
from .ss_model import load_model, schema_checked, schema_errors

COPY_KEYS = ("text", "label", "placeholder")
FLOW_TARGETS = ("next", "back", "external")


def check(ctx):
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            yield from guarded(ctx, __name__, rel, lambda: _model(ctx, rel))


def _model(ctx, rel):
    model, _ = load_model(ctx, rel)
    if model is None or not schema_checked(model) or schema_errors(ctx, rel, model):
        return
    states = [st["id"] for st in model["states"]]
    state_ids = set(states)
    elements = list(_walk(model["elements"], None, 0))
    element_ids = {el["id"] for el, _ in elements}
    for el, parent in elements:
        for msg in _element(el, parent, state_ids):
            yield Issue("SS-22", ERROR, rel, f"{el['id']}: {msg}")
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


def _walk(items, parent, depth):
    """(요소, 부모 요소 | None)을 깊이 우선, 모델 순서로 낸다. normal.all_element_ids와 같은 순서다."""
    for el in items:
        yield el, parent
        if depth < MAX_DEPTH:
            kids = list(el.get("children", []))
            if "item" in el:
                kids.append(el["item"])
            yield from _walk(kids, el, depth + 1)


def _element(el, parent, state_ids):
    """요소 하나의 SS-22 메시지(앞의 `<ID>: ` 없이)."""
    visible = el.get("visible_in")
    for x in _unique(visible or []):
        if x not in state_ids:
            yield f"visible_in의 {x}는 이 모델의 상태 ID가 아니다"
    if visible is not None and parent is not None and parent.get("visible_in") is not None:
        outside = [x for x in _unique(visible) if x in state_ids and x not in parent["visible_in"]]
        if outside:
            yield f"visible_in이 부모 {parent['id']}의 visible_in 밖이다: {', '.join(outside)}"
    props = el.get("props") or {}
    for x in _unique(props.get("disabled_in") or []):
        if x not in state_ids:
            yield f"props.disabled_in의 {x}는 이 모델의 상태 ID가 아니다"
    empty = props.get("empty_state")
    if empty is not None and empty not in state_ids:
        yield f"props.empty_state의 {empty}는 이 모델의 상태 ID가 아니다"
    shown = set(visible) if visible is not None else state_ids
    for key in COPY_KEYS:
        value = props.get(key)
        if isinstance(value, dict):
            for k in value:
                if k not in shown:
                    yield f"props.{key}의 키 {k}는 이 요소가 보이는 상태가 아니다"


def _unique(values):
    return list(dict.fromkeys(values))
