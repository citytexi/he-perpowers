"""화면 지도 그래프: 등록부의 화면을 노드로, 현행 모델의 next·entry를 간선으로 모은다(설계 5.1·5.2).

순수 계산이다. 출력 순서는 화면 ID 순과 입력 항목 순이고 set·dict 순회에 기대지 않는다.
"""
import unicodedata
from dataclasses import dataclass

from .. import compat, levels
from ..lint import screens, ss_model, ss_refs, wk_sources
from ..lint.core import Issue, sort_key
from .normal import flow

CURRENT = "current"
PENDING = "pending"
UNPLANNED = "unplanned"
EXTERNAL = "external"
BACK = "back"

REASON_NO_PAGE = "sources 페이지 없음"
REASON_NO_CURRENT = "현행 판본 없음"
REASON_MANY_CURRENT = "현행 판본이 둘 이상"
REASON_BAD_MODEL = "현행 모델을 읽을 수 없음"
UNKNOWN_V01 = "화면 모델 0.1"
UNKNOWN_VERSION = "화면 모델 {}"
UNKNOWN_NO_TRANSITIONS = "상태 전이가 없음"
UNKNOWN_NO_DEFAULT = "kind: default 상태가 없음"
NEXT = "next"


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
class Alert:
    rule: str
    level: str
    path: str
    screen_id: str
    text: str
    message: str


def to_issue(alert):
    return Issue(alert.rule, alert.level, alert.path, alert.message)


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
    models = {}   # 현행 화면 ID -> 모델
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
            models[sid] = model
            _next(model, sid, pairs)
        nodes.append(Node(sid, name, app, status, reason, rel, stem, start))
    for (src, dst), labels in pairs.items():
        edges.append(Edge(src, dst, tuple(labels)))
    edges.sort(key=lambda e: (e.src != EXTERNAL, e.src, e.dst))
    auto, unknown = {}, []
    for sid in sorted(models):
        found = auto_targets(models[sid])
        if isinstance(found, str):
            unknown.append((sid, found))
        else:
            auto[sid] = tuple(t for t in found if t in models)
    alerts = _alerts(ctx, nodes, edges, entries, models, auto)
    return FlowMap(tuple(nodes), tuple(retired), tuple(edges), entries, auto, tuple(unknown), alerts)


def _alerts(ctx, nodes, edges, entries, models, auto):
    """알림 목록(설계 5.3~5.7). sort_key 순, 동률은 (화면 ID, 문장) 순."""
    rels = {n.screen_id: n.model_rel for n in nodes if n.status == CURRENT}
    out = [*_ss20(ctx, nodes, models, rels), *_mismatch(edges, entries, rels), *_orphans(nodes, edges, entries, rels)]
    for cycle in cycles(auto):
        path = " → ".join(cycle)
        out.append(Alert("SM-03", compat.WARNING, rels[cycle[0]], cycle[0], path,
                         f"사용자 행동 없이 자동 이동만으로 도는 순환이다: {path}. "
                         "상태 전이에 사용자 행동(by)을 두거나 next 조건을 나눈다"))
    out.sort(key=lambda a: (sort_key(to_issue(a)), a.screen_id, a.text))
    return tuple(out)


def _ss20(ctx, nodes, models, rels):
    """현행 모델의 next.to·entry.from 중 빠진 화면(retired)이거나 기획 없는 화면. 모델·대상마다 한 번."""
    registry = {ctx.nfc(k): v for k, v in ctx.registry.items() if isinstance(k, str)}
    unplanned = {n.screen_id for n in nodes if n.status == UNPLANNED}
    out = []
    for sid, model in models.items():
        seen = set()
        for key, field in (("entry", "from"), ("next", "to")):
            for item in _items(model, key):
                for t in _targets(item, field):
                    b = _norm(t)
                    if b in seen or b not in registry:
                        continue
                    seen.add(b)
                    entry = registry[b]
                    if isinstance(entry, dict) and entry.get("retired") is True:
                        out.append(Alert("SS-20", compat.WARNING, rels[sid], sid, f"{b}: 빠진 화면을 가리킴",
                                         f"{b}는 등록부에서 retired: true인 화면이다"))
                    elif b in unplanned:
                        out.append(Alert("SS-20", compat.WARNING, rels[sid], sid, f"{b}: 기획 없음",
                                         f"{b}는 등록만 되고 raw/에 아직 없다"))
    return out


def _next_of(edges, rels):
    nxt = {}
    for e in edges:
        if e.src in rels and e.dst in rels:
            nxt.setdefault(e.src, set()).add(e.dst)
    return nxt


def _mismatch(edges, entries, rels):
    nxt = _next_of(edges, rels)
    out = []
    for a in sorted(rels):
        for b in sorted(rels):
            in_next, in_entry = b in nxt.get(a, ()), a in entries[b]
            if in_next and not in_entry:
                out.append(Alert("SM-02", compat.WARNING, rels[b], b, f"{a} → {b}: 진입에 없음",
                                 f"{a}의 다음 화면에 {b}가 있지만 {b}의 진입에 {a}가 없다"))
            elif in_entry and not in_next:
                out.append(Alert("SM-02", compat.WARNING, rels[a], a, f"{a} → {b}: 다음 화면에 없음",
                                 f"{b}의 진입에 {a}가 있지만 {a}의 다음 화면에 {b}가 없다"))
    return out


def _orphans(nodes, edges, entries, rels):
    nxt = _next_of(edges, rels)
    out = []
    for n in nodes:
        b = n.screen_id
        if n.status != CURRENT or n.start:
            continue
        if entries[b] - {b} or any(b in dsts for a, dsts in nxt.items() if a != b):
            continue
        out.append(Alert("SM-01", compat.WARNING, rels[b], b, "고아",
                         f"{b}로 들어오는 화면이 없다. 다른 화면의 next나 이 화면의 entry.from에 출발 화면을 적거나, "
                         "앱 밖 진입이면 entry.from에 external을 적는다"))
    return out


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


def _unique(targets):
    """항목 하나의 대상(NFC). 같은 대상은 처음 것만 남긴다(입력 순서)."""
    out = []
    for t in targets:
        if _norm(t) not in out:
            out.append(_norm(t))
    return out


def _next(model, sid, pairs):
    for raw in _items(model, "next"):
        item = flow([raw], "to")[0]
        label = _label(raw)
        for to in _unique(_targets(item, "to")):
            if to != BACK:
                _add(pairs, sid, to, label)


def _entry(model, sid, pairs):
    """(진입 화면 ID frozenset, 앱 밖 진입 여부). 앱 밖 진입은 pairs에 모은다."""
    froms, start = set(), False
    for raw in _items(model, "entry"):
        item = flow([raw], "from")[0]
        for fr in _unique(_targets(item, "from")):
            if fr == EXTERNAL:
                start = True
                _add(pairs, EXTERNAL, sid, _text(raw.get("when")))
            elif fr != BACK:
                froms.add(fr)
    return frozenset(froms), start


def _norm(s):
    return unicodedata.normalize("NFC", s)


def auto_targets(model):
    """사용자 조작 없이 닿는 대상 화면 ID(정렬·중복 없음). 판정 못 하면 이유 문자열(설계 5.3).

    첫 `kind: default` 상태에서 `by`가 없는 전이만 따라 상태를 넓힌다.
    """
    version = model.get("schema_version")
    if version != "0.2":
        return UNKNOWN_V01 if version == "0.1" else UNKNOWN_VERSION.format(version)
    states = _items(model, "states")
    if not any("transitions" in st for st in states):
        return UNKNOWN_NO_TRANSITIONS
    start = next((st for st in states if st.get("kind") == "default"), None)
    if start is None or not isinstance(start.get("id"), str):
        return UNKNOWN_NO_DEFAULT
    by_id = {st["id"]: st for st in states if isinstance(st.get("id"), str)}
    nexts = sorted({_norm(t) for it in _items(model, NEXT) for t in _targets(it, "to") if screens.ID_RE.fullmatch(_norm(t))})
    out, seen, todo = set(), {start["id"]}, [start["id"]]
    while todo:
        trs = by_id[todo.pop()].get("transitions")
        for tr in [t for t in trs if isinstance(t, dict)] if isinstance(trs, list) else []:
            to = tr.get("to")
            if "by" in tr or not isinstance(to, str):
                continue
            if to == NEXT:
                out.update(nexts)
            elif to in by_id:
                if to not in seen:
                    seen.add(to)
                    todo.append(to)
            elif screens.ID_RE.fullmatch(_norm(to)):
                out.add(_norm(to))
    return tuple(sorted(out))


def cycles(graph):
    """순환마다 ("A", "B", "A") 꼴 경로 하나. 요소의 가장 작은 ID 순.

    SCC(Tarjan, 반복형)에서 노드 둘 이상이거나 자기 간선이 있는 요소만 본다.
    요소의 가장 작은 노드 S에서 BFS(이웃은 정렬 순)해 처음 S로 돌아오는 노드까지의 경로를 낸다.
    """
    adj = {}
    for src, dsts in graph.items():
        adj.setdefault(src, set()).update(dsts)
        for d in dsts:
            adj.setdefault(d, set())
    adj = {k: sorted(v) for k, v in adj.items()}
    out = []
    for comp in _sccs(adj):
        members = set(comp)
        s = min(members)
        if len(members) < 2 and s not in adj[s]:
            continue
        parent, queue = {s: None}, [s]
        for u in queue:
            if s in adj[u]:
                out.append(tuple(_route(parent, u) + [s]))
                break
            for v in adj[u]:
                if v in members and v not in parent:
                    parent[v] = u
                    queue.append(v)
    return sorted(out, key=lambda p: (min(p), p))


def _route(parent, node):
    path = []
    while node is not None:
        path.append(node)
        node = parent[node]
    return path[::-1]


def _sccs(adj):
    """Tarjan, 반복형. 노드와 이웃은 정렬 순으로 본다."""
    index, low, on, stack, comps = {}, {}, set(), [], []
    for root in sorted(adj):
        if root in index:
            continue
        index[root] = low[root] = len(index)
        stack.append(root)
        on.add(root)
        work = [(root, iter(adj[root]))]
        while work:
            u, it = work[-1]
            for v in it:
                if v not in index:
                    index[v] = low[v] = len(index)
                    stack.append(v)
                    on.add(v)
                    work.append((v, iter(adj[v])))
                    break
                if v in on:
                    low[u] = min(low[u], index[v])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[u])
                if low[u] == index[u]:
                    comp = []
                    while True:
                        w = stack.pop()
                        on.discard(w)
                        comp.append(w)
                        if w == u:
                            break
                    comps.append(comp)
    return comps
