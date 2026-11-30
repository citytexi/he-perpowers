"""화면 지도 그래프: 등록부의 화면을 노드로, 현행 모델의 next·entry를 간선으로 모은다(설계 5.1·5.2).

순수 계산이다. 출력 순서는 화면 ID 순과 입력 항목 순이고 set·dict 순회에 기대지 않는다.
"""
import unicodedata
from dataclasses import dataclass

from .. import levels
from ..lint import screens, ss_model, ss_refs, wk_sources
from .normal import flow

CURRENT = "current"
PENDING = "pending"
UNPLANNED = "unplanned"
EXTERNAL = "external"
BACK = "back"

REASON_NO_PAGE = "정리 전(sources 페이지 없음)"
REASON_NO_CURRENT = "현행 판본 없음"
REASON_MANY_CURRENT = "현행 판본이 둘 이상"
REASON_BAD_MODEL = "현행 모델을 읽을 수 없음"


@dataclass(frozen=True)
class Node:
    screen_id: str
    name: str
    app: str
    status: str
    reason: "str | None"
    model_rel: "str | None"
    doc_stem: "str | None"
    start: bool


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    labels: tuple


@dataclass(frozen=True)
class FlowMap:
    nodes: tuple
    retired: tuple
    edges: tuple
    entries: dict
    auto: dict
    unknown: tuple
    alerts: tuple


def build(ctx):
    """지도 그래프. 등록부를 읽지 못했으면 None. 한 실행에서 한 번만 만든다."""
    return ctx.memo("sm.map", "all", lambda: _build(ctx))


def _build(ctx):
    registry = ctx.registry
    if registry is None:
        return None
    folders = {}
    for sf in screens.scan(ctx):
        folders.setdefault(sf.screen_id, sf)   # scan 순서의 첫 폴더
    pages = wk_sources.load(ctx)
    broken = _broken_models(ctx)
    nodes, retired, edges, entries = [], [], [], {}
    pairs = {}   # (src, dst) -> 라벨 목록
    ids = sorted((ctx.nfc(k), k) for k in registry if isinstance(k, str))
    for sid, key in ids:
        entry = registry[key] if isinstance(registry[key], dict) else {}
        name, app = _text(entry.get("name")), _text(entry.get("app"))
        if entry.get("retired") is True:
            retired.append((sid, name, app))
            continue
        status, reason, rel, stem, model = _status(ctx, folders.get(sid), pages, broken)
        start = False
        if status == CURRENT:
            froms, start = _entry(model, sid, pairs)
            entries[sid] = froms
            _next(model, sid, pairs)
        nodes.append(Node(sid, name, app, status, reason, rel, stem, start))
    for (src, dst), labels in pairs.items():
        edges.append(Edge(src, dst, tuple(labels)))
    edges.sort(key=lambda e: (e.src != EXTERNAL, e.src, e.dst))
    return FlowMap(tuple(nodes), tuple(retired), tuple(edges), entries, {}, (), ())


def _text(value):
    return value if isinstance(value, str) else ""


def _broken_models(ctx):
    """검증 오류로 그리지 못하는 모델 경로(render.source.collect와 같은 기준)."""
    out = set()
    for issue in [*ss_model.check(ctx), *ss_refs.check(ctx)]:
        if issue.rule in ss_model.MODEL_RULES and issue.level == levels.ERROR:
            out.add(issue.path)
    return out


def _stem(ctx, rel):
    name = rel.rsplit("/", 1)[-1]
    return ctx.nfc(name[:-len(".md")] if name.endswith(".md") else name)


def _status(ctx, sf, pages, broken):
    """(상태, 이유, 모델 경로, 문서 stem, 모델). 현행이 아니면 뒤 넷은 None."""
    if sf is None:
        return UNPLANNED, None, None, None, None
    stems = [(v, _stem(ctx, sf.versions[v]["md"])) for v in sf.sorted_versions() if sf.versions[v].get("md")]
    listed = [(v, s) for v, s in stems if s in pages]
    if not listed:
        return PENDING, REASON_NO_PAGE, None, None, None
    current = [(v, s) for v, s in listed if pages[s].get("status") == "current"]
    if not current:
        return PENDING, REASON_NO_CURRENT, None, None, None
    if len(current) > 1:
        return PENDING, REASON_MANY_CURRENT, None, None, None
    v, stem = current[0]
    rel = sf.versions[v].get("model")
    model, err = ss_model.load_model(ctx, rel) if rel is not None else (None, "없음")
    if model is None or err is not None or rel in broken:
        return PENDING, REASON_BAD_MODEL, None, None, None
    return CURRENT, None, rel, stem, model


def _items(model, key):
    items = model.get(key)
    return [it for it in items if isinstance(it, dict)] if isinstance(items, list) else []


def _label(item):
    when = _text(item.get("when"))
    tr = item.get("transition")
    return f"{when} · {tr}" if isinstance(tr, str) and tr else when


def _add(pairs, src, dst, label):
    labels = pairs.setdefault((src, dst), [])
    labels.append(label)


def _targets(item, key):
    value = item.get(key)
    return [t for t in value if isinstance(t, str)] if isinstance(value, list) else []


def _next(model, sid, pairs):
    for raw in _items(model, "next"):
        item = flow([raw], "to")[0]
        label = _label(raw)
        for to in _targets(item, "to"):
            if to != BACK:
                _add(pairs, sid, _norm(to), label)


def _entry(model, sid, pairs):
    """(진입 화면 ID frozenset, 앱 밖 진입 여부). 앱 밖 진입은 pairs에 모은다."""
    froms, start = set(), False
    for raw in _items(model, "entry"):
        item = flow([raw], "from")[0]
        for fr in _targets(item, "from"):
            if fr == EXTERNAL:
                start = True
                _add(pairs, EXTERNAL, sid, _text(raw.get("when")))
            elif fr != BACK:
                froms.add(_norm(fr))
    return frozenset(froms), start


def _norm(s):
    return unicodedata.normalize("NFC", s)
