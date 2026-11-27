"""디자인 준비 검사 DS-01~DS-09 계산 (설계 5.7).

화면 모델 하나가 디자인에 넘길 만큼 채워졌는지 항목별로 계산한다. lint 규칙(lint/ds_ready.py)과 뷰어 패널이 같은 결과를 쓴다.
규칙은 더하기만 한다. 한번 정한 ID의 뜻은 바꾸지 않는다. 규칙을 더할 때는 함수 하나와 RULES 한 줄만 더한다.
"""
from typing import NamedTuple

from .. import compat
from . import visibility

DEFAULT_MAX_PERCENT = 20
CONFIG_KEY = "custom_element_max_percent"

# 규칙 ID -> (수준, 제목). 순서가 곧 한 요소 안의 규칙 순서다.
RULES = {
    "DS-01": (compat.NOTE, "노출 상태"),
    "DS-02": (compat.NOTE, "문구"),
    "DS-03": (compat.NOTE, "최대 길이"),
    "DS-04": (compat.NOTE, "대체 텍스트"),
    "DS-05": (compat.NOTE, "동작"),
    "DS-06": (compat.NOTE, "이동 방식"),
    "DS-07": (compat.NOTE, "상태 내용"),
    "DS-08": (compat.WARNING, "예외 요소 비율"),
    "DS-09": (compat.NOTE, "애니메이션 길이"),
}

TEXT_KEY = {"text": "text", "button": "label", "link": "label", "input": "label"}
HAS_MAX_LENGTH = ("text", "button", "link", "input")


class Check(NamedTuple):
    rule: str
    level: str
    kind: str      # "screen" | "element" | "state"
    target: str
    passed: bool
    message: "str | None"   # 실패일 때만


def _check(rule, kind, target, message):
    """message가 None이면 통과, 아니면 실패 항목."""
    return Check(rule, RULES[rule][0], kind, target, message is None, message)


def _map(value):
    return value if isinstance(value, dict) else {}


def max_percent(config):
    """설정의 lint.custom_element_max_percent. (쓸 값, 틀렸을 때 SS-00 메시지). 없으면 기본값이다."""
    lint = config.get("lint") if isinstance(config, dict) else None
    if not isinstance(lint, dict) or CONFIG_KEY not in lint:
        return DEFAULT_MAX_PERCENT, None
    value = lint[CONFIG_KEY]
    if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= 100:
        return value, None
    return DEFAULT_MAX_PERCENT, f"lint.{CONFIG_KEY}는 1~100 사이의 정수여야 한다(지금 {value!r})"


def custom_ratio(norm):
    """(custom 수, 컨테이너 뺀 요소 수). legacy 요소는 custom으로 세지 않는다."""
    types = [el.get("type") for el in norm.elements.values()]
    total = [t for t in types if t != "container"]
    return sum(1 for t in total if t == "custom"), len(total)


def _ds01(el, vis, states):
    if any(vis[s][el["id"]] == visibility.UNSPECIFIED for s in states):
        return "노출 상태(visible_in)가 정해지지 않았다"
    return None


def _ds02(el, vis, states):
    key = TEXT_KEY[el["type"]]
    value = _map(el.get("props")).get(key)
    if value is None:
        return f"문구({key})가 없다"
    if isinstance(value, dict):
        missing = [s for s in states if vis[s][el["id"]] != visibility.HIDDEN and s not in value]
        if missing:
            return f"문구({key})에 보이는 상태 {', '.join(missing)}의 값이 없다"
    return None


def _ds03(el, vis, states):
    return None if "max_length" in _map(el.get("props")) else "최대 길이(max_length)가 없다"


def _ds04(el, vis, states):
    return None if "alt" in _map(el.get("props")) else '대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다'


def _ds05(el, norm_states, states):
    for st in norm_states.values():
        transitions = st.get("transitions")
        for t in transitions if isinstance(transitions, list) else []:
            if isinstance(t, dict) and t.get("by") == el["id"]:
                return None
    return "이 요소를 조작하는 상태 전이(transitions[].by)가 없다"


def _animation(el):
    """image의 props.animation이 매핑이면 그 매핑, 아니면 None(DS-09 대상 아님)."""
    animation = _map(el.get("props")).get("animation")
    return animation if isinstance(animation, dict) else None


def _ds09(animation):
    kind = animation.get("kind")
    if kind is not None and kind != "none" and "duration_ms" not in animation:
        return "애니메이션 길이(animation.duration_ms)가 없다"
    return None


def _screen_checks(norm, screen_id, pct, legacy):
    out = []
    bad = [f"next[{i}]" for i, it in enumerate(norm.next) if isinstance(it, dict) and "transition" not in it]
    out.append(_check("DS-06", "screen", screen_id, f"{', '.join(bad)}에 이동 방식(transition)이 없다" if bad else None))
    count, total = custom_ratio(norm)
    if total > 0 and not legacy:
        over = count * 100 > pct * total
        out.append(_check("DS-08", "screen", screen_id,
                          f"예외 요소(custom)가 {count}/{total}개로 기준 {pct}%를 넘는다" if over else None))
    return out


def _element_checks(norm, vis, states):
    out = []
    for eid, el in norm.elements.items():
        typ = el.get("type")
        if typ != "container":
            out.append(_check("DS-01", "element", eid, _ds01(el, vis, states)))
        if typ in TEXT_KEY:
            out.append(_check("DS-02", "element", eid, _ds02(el, vis, states)))
        if typ in HAS_MAX_LENGTH:
            out.append(_check("DS-03", "element", eid, _ds03(el, vis, states)))
        if typ == "image":
            out.append(_check("DS-04", "element", eid, _ds04(el, vis, states)))
        if typ in ("button", "link"):
            out.append(_check("DS-05", "element", eid, _ds05(el, norm.states, states)))
        if typ == "image" and _animation(el) is not None:
            out.append(_check("DS-09", "element", eid, _ds09(_animation(el))))
    return out


def _state_checks(norm, vis, states):
    return [_check("DS-07", "state", s,
                   None if any(v != visibility.HIDDEN for v in vis[s].values()) else "이 상태에서 보이는 요소가 없다")
            for s in states]


def evaluate(norm, screen_id, max_percent, *, legacy=False):
    """적용되는 (규칙, 대상)마다 통과·실패 항목 하나. 순서: 화면 -> 요소(모델 순서, 규칙 ID 순) -> 상태(모델 순서).

    legacy는 스키마로 구조를 검사하지 않는 옛 형식(0.1) 모델이다. 0.1의 type은 자유 문자열이라 custom이
    예외 요소라는 뜻이 아니므로 DS-08 항목을 만들지 않는다.
    """
    states = list(norm.states)
    vis = visibility.compute(norm, states)
    return _screen_checks(norm, screen_id, max_percent, legacy) + _element_checks(norm, vis, states) + _state_checks(norm, vis, states)
