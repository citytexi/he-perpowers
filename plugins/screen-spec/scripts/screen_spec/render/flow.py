"""흐름 바 데이터: 화면 모델의 entry·next를 노드 줄로 바꾼다. 노드 종류는 FLOW_KINDS 표 한 줄씩이다.

종류를 더하면 FLOW_KINDS에 한 줄을 더하고 flow_kind에 판정을 더한다. 기존 키의 뜻은 바꾸지 않는다.
줄 하나는 대상 값 하나다. 한 항목에 대상이 여럿이면 같은 조건으로 줄이 여럿 생긴다. 순서는 모델 순서다.
"""
import unicodedata
from typing import NamedTuple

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


def flow_kind(value, targets):
    """대상 값의 FLOW_KINDS 키. targets는 source.ScreenInput.targets({NFC 화면 ID: FlowTarget})."""
    if value == EXTERNAL:
        return "external"
    target = targets.get(unicodedata.normalize("NFC", value))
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
        target = targets.get(unicodedata.normalize("NFC", value)) if kind != "external" else None
        row = {"when": when, "kind": kind, "id": value, "name": target.name if target is not None else None}
        if with_transition:
            row["transition"] = _text(item.get("transition"))
        out.append(row)
    return out


def _text(value):
    return value if isinstance(value, str) else None
