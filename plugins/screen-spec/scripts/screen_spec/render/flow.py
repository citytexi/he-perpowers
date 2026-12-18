"""흐름 바 데이터: 화면 모델의 entry·next를 노드 줄로 바꾼다. 노드 종류는 FLOW_KINDS 표 한 줄씩이다.

종류를 더하면 FLOW_KINDS에 한 줄을 더하고 flow_kind에 판정을 더한다. 기존 키의 뜻은 바꾸지 않는다.
표시 이름은 종류별 표(TARGET_LABELS는 대상 값, TRANSITION_LABELS는 전환 방식 값) 한 줄씩이다. 값을 더하면 그 표에 한 줄을 더한다.
표에 없는 값은 모델 값 그대로 보인다.
줄 하나는 대상 값 하나다. 한 항목에 대상이 여럿이면 같은 조건으로 줄이 여럿 생긴다. 순서는 모델 순서다.
"""
from typing import NamedTuple

from . import source

EXTERNAL = "external"


class FlowKind(NamedTuple):
    icon: str             # layer_icons.ICONS 키
    link: bool            # 대상 화면 뷰어로 링크하는가
    note: "str | None"    # 노드에 덧붙이는 글자


FLOW_KINDS = {
    "screen": FlowKind("screen", True, None),          # 대상 화면에 그릴 수 있는 버전이 있다
    "missing": FlowKind("screen", False, "기획 없음"),  # 그릴 수 있는 버전이 없다(점선)
    "external": FlowKind("external", False, None),     # 앱 밖. 표시만 한다
}


# 모델 값 -> 표시 이름. 종류마다 표가 따로다(값이 겹쳐도 한 표의 모양을 바꾸지 않는다). 값 하나에 줄 하나.
TARGET_LABELS = {
    "external": "앱 밖",
}

TRANSITION_LABELS = {
    "push": "쌓기",
    "replace": "바꾸기",
    "modal": "모달",
    "reset": "처음부터",
}


def target_label(value):
    """대상 값의 표시 이름. 표에 없으면 값 그대로."""
    return TARGET_LABELS.get(value, value)


def transition_label(value):
    """전환 방식 값의 표시 이름. 표에 없으면 값 그대로."""
    return TRANSITION_LABELS.get(value, value)


def flow_kind(value, targets):
    """대상 값의 FLOW_KINDS 키. targets는 source.ScreenInput.targets({NFC 화면 ID: FlowTarget})."""
    if value == EXTERNAL:
        return "external"
    target = source.target_of(targets, value)
    return "screen" if target is not None and target.model_rel is not None else "missing"


def build(inp, vis):
    """{"entry": [줄], "next": [줄]}. 줄은 {"when", "kind", "id", "name"}이고 next 줄에는 "transition"도 있다."""
    return {"entry": [row for item in inp.norm.entry for row in _rows(item, "from", inp.targets, False)],
            "next": [row for item in inp.norm.next for row in _rows(item, "to", inp.targets, True)]}


def _rows(item, key, targets, with_transition):
    if not isinstance(item, dict):
        return []
    values = item.get(key)
    values = [values] if isinstance(values, str) else values if isinstance(values, list) else []
    when = _text(item.get("when"))
    out = []
    for value in values:
        if not isinstance(value, str):
            continue
        kind = flow_kind(value, targets)
        target = source.target_of(targets, value) if kind != "external" else None
        row = {"when": when, "kind": kind, "id": value, "name": target.name if target is not None else None}
        if with_transition:
            row["transition"] = _text(item.get("transition"))
        out.append(row)
    return out


def _text(value):
    """문자열은 그대로, bool·숫자는 글자로. 그 밖은 None. bool은 int의 하위 형이라 먼저 본다."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return None
