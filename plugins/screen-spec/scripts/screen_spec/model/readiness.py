"""디자인 준비 검사 DS-01~DS-09 계산 (설계 5.7).

화면 모델 하나가 디자인에 넘길 만큼 채워졌는지 항목별로 계산한다. lint 규칙(lint/ds_ready.py)과 뷰어 패널이 같은 결과를 쓴다.
규칙은 더하기만 한다. 한번 정한 ID의 뜻은 바꾸지 않는다.
규칙을 더할 때는 이 파일에 `@_rule(ID, 수준, 제목, 대상 종류)`를 붙인 함수 하나만 더한다. 등록 목록 REGISTRY와
RULES(ID -> (수준, 제목))는 그 등록에서 만들어지고, evaluate가 대상 종류마다 규칙 ID 순으로 돈다. 다른 곳은 고치지 않는다.
규칙 함수는 모두 (입력 _Input, 대상)을 받는다. 대상은 화면이면 화면 ID, 요소면 정규화 요소 dict, 상태면 상태 ID다.
돌려주는 값은 통과면 None, 실패면 메시지, 그 대상에 적용되지 않으면 SKIP이다.
"""
from typing import Callable, NamedTuple

from .. import levels
from . import visibility

DEFAULT_MAX_PERCENT = 20
CONFIG_KEY = "custom_element_max_percent"
KINDS = ("screen", "element", "state")   # 대상 종류. 이 순서가 곧 evaluate 결과의 순서다
SKIP = object()   # 규칙 함수가 돌려주면 그 대상에는 항목을 만들지 않는다


class Rule(NamedTuple):
    id: str
    level: str
    title: str
    kind: str            # KINDS 중 하나
    check: Callable      # (입력 _Input, 대상) -> None | 메시지 | SKIP


class _Input(NamedTuple):
    norm: object
    screen_id: str
    max_percent: int
    legacy: bool
    states: list         # 상태 ID, 모델 순서
    vis: dict            # 상태 ID -> 요소 ID -> 노출 계산 결과


_registered = []


def _rule(rid, level, title, kind):
    """규칙 함수를 등록한다. 규칙 하나에 한 번만 붙인다. 등록 실수는 import 때 ValueError로 드러난다(`python -O`에서도)."""
    if kind not in KINDS:
        raise ValueError(f"{rid}: 대상 종류 {kind!r}가 {KINDS} 중 하나가 아니다")

    def deco(fn):
        _registered.append(Rule(rid, level, title, kind, fn))
        return fn
    return deco


TEXT_KEY = {"text": "text", "button": "label", "link": "label", "input": "label"}
HAS_MAX_LENGTH = ("text", "button", "link", "input")


class Check(NamedTuple):
    rule: str
    level: str
    kind: str      # "screen" | "element" | "state"
    target: str
    passed: bool
    message: "str | None"   # 실패일 때만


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


@_rule("DS-01", levels.NOTE, "노출 상태", "element")
def _ds01(inp, el):
    if el.get("type") == "container":
        return SKIP
    if any(inp.vis[s][el["id"]] == visibility.UNSPECIFIED for s in inp.states):
        return "노출 상태(visible_in)가 정해지지 않았다"
    return None


@_rule("DS-02", levels.NOTE, "문구", "element")
def _ds02(inp, el):
    key = TEXT_KEY.get(el.get("type"))
    if key is None:
        return SKIP
    value = _map(el.get("props")).get(key)
    if value is None:
        return f"문구({key})가 없다"
    if isinstance(value, dict):
        missing = [s for s in inp.states if inp.vis[s][el["id"]] != visibility.HIDDEN and s not in value]
        if missing:
            return f"문구({key})에 보이는 상태 {', '.join(missing)}의 값이 없다"
    return None


@_rule("DS-03", levels.NOTE, "최대 길이", "element")
def _ds03(inp, el):
    if el.get("type") not in HAS_MAX_LENGTH:
        return SKIP
    return None if "max_length" in _map(el.get("props")) else "최대 길이(max_length)가 없다"


@_rule("DS-04", levels.NOTE, "대체 텍스트", "element")
def _ds04(inp, el):
    if el.get("type") != "image":
        return SKIP
    return None if "alt" in _map(el.get("props")) else '대체 텍스트(alt)가 없다. 장식 이미지면 alt: ""로 적는다'


@_rule("DS-05", levels.NOTE, "동작", "element")
def _ds05(inp, el):
    if el.get("type") not in ("button", "link"):
        return SKIP
    for st in inp.norm.states.values():
        transitions = st.get("transitions")
        for t in transitions if isinstance(transitions, list) else []:
            if isinstance(t, dict) and t.get("by") == el["id"]:
                return None
    return "이 요소를 조작하는 상태 전이(transitions[].by)가 없다"


@_rule("DS-06", levels.NOTE, "이동 방식", "screen")
def _ds06(inp, screen_id):
    bad = [f"next[{i}]" for i, it in enumerate(inp.norm.next) if isinstance(it, dict) and "transition" not in it]
    return f"{', '.join(bad)}에 이동 방식(transition)이 없다" if bad else None


@_rule("DS-07", levels.NOTE, "상태 내용", "state")
def _ds07(inp, sid):
    return None if any(v != visibility.HIDDEN for v in inp.vis[sid].values()) else "이 상태에서 보이는 요소가 없다"


@_rule("DS-08", levels.WARNING, "예외 요소 비율", "screen")
def _ds08(inp, screen_id):
    # 0.1(legacy)의 type은 자유 문자열이라 custom이 예외 요소라는 뜻이 아니다. 요소가 없으면 비율이 없다
    count, total = custom_ratio(inp.norm)
    if inp.legacy or total == 0:
        return SKIP
    if count * 100 > inp.max_percent * total:
        return f"예외 요소(custom)가 {count}/{total}개로 기준 {inp.max_percent}%를 넘는다"
    return None


@_rule("DS-09", levels.NOTE, "애니메이션 길이", "element")
def _ds09(inp, el):
    # image의 props.animation이 매핑일 때만 대상이다
    animation = _map(el.get("props")).get("animation") if el.get("type") == "image" else None
    if not isinstance(animation, dict):
        return SKIP
    kind = animation.get("kind")
    if kind is not None and kind != "none" and "duration_ms" not in animation:
        return "애니메이션 길이(animation.duration_ms)가 없다"
    return None


# 등록 목록(규칙 ID 순)과 규칙 ID -> (수준, 제목). 둘 다 위 @_rule 등록에서만 만든다.
def _registry(rules):
    """규칙 ID 순 등록 목록. 같은 ID를 두 번 등록했으면 ValueError."""
    out = tuple(sorted(rules, key=lambda r: r.id))
    twice = sorted({r.id for r in out if [x.id for x in out].count(r.id) > 1})
    if twice:
        raise ValueError(f"같은 규칙 ID를 두 번 등록했다: {', '.join(twice)}")
    return out


REGISTRY = _registry(_registered)
RULES = {r.id: (r.level, r.title) for r in REGISTRY}


def _targets(inp, kind):
    if kind == "screen":
        return [inp.screen_id]
    if kind == "element":
        return list(inp.norm.elements.values())
    return list(inp.states)


def _target_id(kind, target):
    return target["id"] if kind == "element" else target


def evaluate(norm, screen_id, max_percent, *, legacy=False):
    """적용되는 (규칙, 대상)마다 통과·실패 항목 하나. 순서: 화면 -> 요소(모델 순서, 규칙 ID 순) -> 상태(모델 순서).

    legacy는 스키마로 구조를 검사하지 않는 옛 형식(0.1) 모델이다. 0.1의 type은 자유 문자열이라 custom이
    예외 요소라는 뜻이 아니므로 DS-08 항목을 만들지 않는다.
    """
    states = list(norm.states)
    inp = _Input(norm, screen_id, max_percent, legacy, states, visibility.compute(norm, states))
    out = []
    for kind in KINDS:
        rules = [r for r in REGISTRY if r.kind == kind]
        for target in _targets(inp, kind):
            for r in rules:
                message = r.check(inp, target)
                if message is not SKIP:
                    out.append(Check(r.id, r.level, kind, _target_id(kind, target), message is None, message))
    return out
