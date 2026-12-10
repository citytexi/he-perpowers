"""SS-13·SS-14·SS-15·SS-23·SS-24·SS-25: 개정 이력과 버전 올림 (storage-rules §5, §8)."""
import re

from .. import josa
from ..compat import ERROR, READABLE_SCHEMA_VERSIONS
from ..model import changes
from ..model.changes import FIRST, FLOW, NONE, SHAPE
from ..model.compare import same
from ..model.normal import normalize
from . import screens, ss_git
from .core import Issue, guarded
from .specdoc import history_items, history_table, load_doc
from .ss_model import load_model

TITLE = "개정 이력"
_CHANGED = re.compile(r"(최초|없음|[+~-][a-z][a-z0-9-]*(, [+~-][a-z][a-z0-9-]*)*)")
_TICKS = re.compile(r"`([^`]*)`")
# specdoc._BR과 같은 식. specdoc.py는 렌더러 원본 해시에 들어가 손대면 RENDERER_VERSION을 올려야 하므로 여기에 따로 둔다.
_BR = re.compile(r"<br\s*/?>", re.IGNORECASE)


def check(ctx):
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("md")
            if rel is None:
                continue
            # v 문서를 검사하다 부모·다른 버전 파일을 읽는 중에 나는 예외도 v 문서(rel)의 LINT-ERR로 보고한다.
            # 그 파일 자체의 읽기 오류는 ss_doc·ss_model이 그 파일을 검사할 때(같은 load_doc·load_model) 따로 보고한다.
            yield from guarded(ctx, __name__, rel, lambda: _doc(ctx, sf, v, rel))


def _doc(ctx, sf, v, rel):
    doc = load_doc(ctx, rel)[0]
    if doc is None:
        return
    seen = set()
    for rule, msg in _issues(ctx, sf, v, doc):
        if (rule, msg) not in seen:
            seen.add((rule, msg))
            yield Issue(rule, ERROR, rel, msg)


def _rows(ctx, doc):
    """(행 목록 | None, 오류 문장 | None). 섹션이 없거나 비었거나 둘 이상이면 (None, None): SS-12가 보고한다."""
    return history_table(doc)


def _row_labels(ctx, sf, v):
    """v 문서 개정 이력 행의 버전 문자열 목록. 읽을 수 없으면 None. 결과는 ctx.memo("ss.history")에 둔다."""
    def read():
        rel = sf.versions[v].get("md")
        doc = load_doc(ctx, rel)[0] if rel else None
        rows = _rows(ctx, doc)[0] if doc is not None else None
        return [r[0] for r in rows] if rows else None
    return ctx.memo("ss.history", (sf.rel, v), read)


def parent_of(ctx, sf, v):
    """v의 부모: v의 개정 이력 행에 있는 더 작은 버전 중 가장 큰 것. 행을 읽을 수 없거나 없으면 폴더에서 v보다 작은 가장 큰 버전."""
    labels = _row_labels(ctx, sf, v)
    if labels:
        listed = [x for x in sf.versions if x < v and screens.version_label(x) in labels]
        if listed:
            return max(listed)
    return sf.parent(v)


def diverged(ctx, sf, w):
    """w의 개정 이력에 없는, w보다 작은 다른 갈래 버전 집합.

    같은 부모에서 갈라진 버전은 부모가 w의 행에 있다(또는 그 부모가 이미 다른 갈래다).
    둘 중 어느 쪽이 위반인지는 _blame이 정한다(storage-rules §5).
    """
    labels = _row_labels(ctx, sf, w)
    out = set()
    if labels is None:
        return out
    for v in sf.sorted_versions():
        if v >= w:
            break
        if screens.version_label(v) in labels:
            continue
        p = parent_of(ctx, sf, v)
        if p is not None and (screens.version_label(p) in labels or p in out):
            out.add(v)
    return out


SMALL, LARGE, BOTH = "small", "large", "both"


def _blame(ctx, sf, v, w):
    """갈라진 두 버전 v < w 중 나중에 들어온(위반인) 쪽.

    기준 이후 커밋 범위·인덱스·작업 트리에서 기획 문서를 추가한 쪽이 나중에 들어온 쪽이다.
    한쪽만 추가했으면 그쪽(SMALL|LARGE), 둘 다 또는 둘 다 아니거나 git 정보가 없으면 BOTH.
    """
    new = ss_git.added(ctx)
    if new is None:
        return BOTH
    small = sf.versions[v].get("md") in new
    large = sf.versions[w].get("md") in new
    if small != large:
        return SMALL if small else LARGE
    return BOTH


def _skipped(ctx, sf, w):
    """w의 개정 이력이 담지 않아도 되는 버전. 큰 버전 w 쪽이 나중에 들어왔으면 w가 작은 갈래도 담아야 한다."""
    return {v for v in diverged(ctx, sf, w) if _blame(ctx, sf, v, w) != LARGE}


def _neutral(v, w):
    return (f"{screens.version_label(v)}와 {screens.version_label(w)}의 개정 이력이 어긋난다. "
            "이번에 추가한 쪽을 최신 버전을 부모로 다시 만든다")


def _issues(ctx, sf, v, doc):
    parent = parent_of(ctx, sf, v)
    label = screens.version_label(v)
    for w in sf.sorted_versions():
        if w > v and v in diverged(ctx, sf, w):
            blame = _blame(ctx, sf, v, w)
            if blame == SMALL:
                yield "SS-13", (f"{label}는 더 큰 버전 {screens.version_label(w)}의 개정 이력에 없다. "
                                "최신 버전을 부모로 다시 만든다")
            elif blame == BOTH:
                yield "SS-13", _neutral(v, w)
    for u in sorted(diverged(ctx, sf, v)):
        if _blame(ctx, sf, u, v) == BOTH:
            yield "SS-13", _neutral(u, v)
    model_rel = sf.versions[v].get("model")
    model = load_model(ctx, model_rel)[0] if model_rel else None
    pmodel = pdoc = None
    if parent is not None:
        pm = sf.versions[parent].get("model")
        pmodel = load_model(ctx, pm)[0] if pm else None
        pd = sf.versions[parent].get("md")
        pdoc = load_doc(ctx, pd)[0] if pd else None
    new = _is_new(ctx, sf, v)
    rows, problem = _rows(ctx, doc)
    if problem:
        yield "SS-13", problem
    claims = None
    if rows is not None:
        claims = yield from _history(ctx, sf, v, parent, rows, pdoc, new)
    if parent is not None:
        yield from _bump(v, parent, model, pmodel)
        if claims is not None and model is not None and pmodel is not None:
            yield from _changes(claims, model, pmodel)


def _value(cell):
    """백틱 안 바뀐 ID 값. 형식이 틀리면 None."""
    m = _TICKS.fullmatch(cell)
    value = m.group(1) if m else None
    return value if value is not None and _CHANGED.fullmatch(value) else None


def _items(row):
    """SS-23. 마지막 행 `내용` 항목의 ID 토큰이 `바뀐 ID` 칸에 있다. 칸 형식이 틀리면 SS-13이 보고하므로 건너뛴다."""
    version, _, content, cell = row
    value = _value(cell)
    if value is None:
        return
    have = set(value.split(", "))
    for n, item in enumerate(history_items(content, cell), 1):
        for token in item.ids:
            if token not in have:
                yield "SS-23", f"{TITLE} {version} 행 항목 {n}의 {token}가 바뀐 ID에 없다"


def _is_new(ctx, sf, v):
    """SS-24·SS-25 대상인가. 이번에 추가한 문서. git 저장소가 아니면 폴더에서 가장 큰 버전.

    git 저장소인데 추가한 문서를 알 수 없으면(기준 ref 없음, 얕은 clone) 대상이 아니다.
    """
    added = ss_git.added(ctx)
    if added is None:
        return not ctx.is_git and v == max(sf.versions)
    return sf.versions[v].get("md") in added


def _coverage(row):
    """SS-24·SS-25. 새 버전 마지막 행의 모든 항목에 바뀐 ID가 있고, 바뀐 ID 칸 토큰이 어느 항목에든 있다.

    `<br>`가 없는 행, `최초`·`없음` 행, 칸 형식이 틀린 행은 건너뛴다(형식은 SS-13이 보고한다).
    """
    version, _, content, cell = row
    value = _value(cell)
    if value is None or value in (FIRST, NONE) or not _BR.search(content):
        return
    items = history_items(content, cell)
    for n, item in enumerate(items, 1):
        if not item.ids:
            yield "SS-24", f"{TITLE} {version} 행 항목 {n}에 바뀐 ID가 없다"
    seen = {token for item in items for token in item.ids}
    for token in value.split(", "):
        if token not in seen:
            yield "SS-25", f"{TITLE} {version} 행의 {token}{josa.iga(token)} 어느 항목에도 없다"


def _history(ctx, sf, v, parent, rows, pdoc, new):
    """SS-13. 마지막 행의 바뀐 ID 주장(집합 목록, `최초`면 None)을 돌려준다."""
    skip = _skipped(ctx, sf, v)
    want = [screens.version_label(x) for x in sf.sorted_versions() if x <= v and x not in skip]
    got = [r[0] for r in rows]
    versions_ok = got == want
    if not versions_ok:
        yield "SS-13", f"{TITLE} 행의 버전이 {', '.join(want)}가 아니다(현재 {', '.join(got) or '없음'})"
    if versions_ok and parent is not None and pdoc is not None:
        prows, _ = _rows(ctx, pdoc)
        if prows is not None and rows[:-1] != prows:
            yield "SS-13", f"{TITLE}의 앞 행이 부모 {screens.version_label(parent)} 문서의 행과 다르다"
    if not rows:
        return None
    yield from _items(rows[-1])
    if new:
        yield from _coverage(rows[-1])
    for n, r in enumerate(rows[:-1]):
        value = _value(r[3])
        if value is None:
            yield "SS-13", f"{r[0]} 행의 바뀐 ID {r[3]!r}가 형식에 맞지 않는다(백틱 안 `최초`·`없음`·`+~-ID` 목록)"
        elif n == 0 and value != FIRST:
            yield "SS-13", f"첫 행 {r[0]}의 바뀐 ID는 `{FIRST}`여야 한다"
        elif n > 0 and value == FIRST:
            yield "SS-13", f"`{FIRST}`는 첫 행에만 쓴다"
    cell = rows[-1][3]
    value = _value(cell)
    if value is None:
        yield "SS-13", f"마지막 행의 바뀐 ID {cell!r}가 형식에 맞지 않는다(백틱 안 `최초`·`없음`·`+~-ID` 목록)"
        return None
    if parent is None:
        if value != FIRST:
            yield "SS-13", f"첫 버전의 바뀐 ID는 `{FIRST}`여야 한다"
        return None
    if value == FIRST:
        yield "SS-13", f"`{FIRST}`는 첫 행에만 쓴다"
        return None
    if value == NONE:
        if v[:2] != parent[:2]:
            yield "SS-13", f"`{NONE}`는 패치 행에만 쓴다"
        return []
    items = value.split(", ")
    if len(set(i[1:] for i in items)) != len(items):
        yield "SS-13", "바뀐 ID에 같은 ID가 두 번 이상 있다"
        return None
    return [(i[0], i[1:]) for i in items]


def _bump(v, parent, model, pmodel):
    """SS-14."""
    label, plabel = screens.version_label(v), screens.version_label(parent)
    (x, y, z), (px, py, pz) = v, parent
    if (x, y, z) == (px + 1, 0, 0):
        return
    if (x, y, z) == (px, py + 1, 0):
        keys = FLOW
        unit = "마이너"
    elif (x, y, z) == (px, py, pz + 1):
        keys = FLOW + SHAPE
        unit = "패치"
    else:
        yield "SS-14", f"{label}은 부모 {plabel}에서 한 단계만 올리고 낮은 단위를 0으로 해야 한다"
        return
    if model is None or pmodel is None:
        return
    if legacy_pair(model, pmodel) or not _readable(model, pmodel):
        for key in keys:
            if not same(model.get(key), pmodel.get(key)):
                yield "SS-14", f"{unit} 올림인데 {key}가 부모 {plabel}와 다르다"
        return
    # 0.2가 끼면 정규화 모델로 비교한다(설계 5.3, 5.9). 마이너는 entry·next의 흐름 투영만,
    # 패치는 entry·next 전체와 요소(elements·siblings)·상태를 본다. siblings 차이는 elements로 보고한다.
    n, pn = normalize(model), normalize(pmodel)
    pairs = changes.flow_pairs(n, pn) if unit == "마이너" else changes.full_pairs(n, pn)
    for key, cur, old in pairs:
        if not same(cur, old):
            yield "SS-14", f"{unit} 올림인데 {key}가 부모 {plabel}와 다르다"


def legacy_pair(model, pmodel):
    """두 모델이 모두 0.1인가. 그렇다면 SS-14·SS-15는 원본 dict를 그대로 비교한다(0.1끼리의 결과를 지킨다)."""
    return model.get("schema_version") == "0.1" and pmodel.get("schema_version") == "0.1"


def _readable(*models):
    """모두 읽을 수 있는 형식 버전인가. 아니면 정규화할 수 없어 원본 비교로 남긴다(형식 오류는 SS-09가 보고한다)."""
    return all(m.get("schema_version") in READABLE_SCHEMA_VERSIONS for m in models)


def _index(model, key):
    items = model.get(key)
    out = {}
    if isinstance(items, list):
        for i in items:
            if isinstance(i, dict) and isinstance(i.get("id"), str):
                out.setdefault(i["id"], i)
    return out


def _changes(claims, model, pmodel):
    """SS-15. claims: [(부호, ID)]. 요소·상태 ID 단위로 부모와 지금을 비교한다.

    0.2가 끼면 정규화 elements·states로 비교하고 siblings(순서)는 보지 않는다. entry·next는 전체를 비교한다.
    """
    if legacy_pair(model, pmodel) or not _readable(model, pmodel):
        cur = {k: _index(model, k) for k in SHAPE}
        old = {k: _index(pmodel, k) for k in SHAPE}
        flows = {k for k in FLOW if not same(model.get(k), pmodel.get(k))}
    else:
        n, pn = normalize(model), normalize(pmodel)
        cur = {"elements": n.elements, "states": n.states}
        old = {"elements": pn.elements, "states": pn.states}
        flows = changes.flow_keys(n, pn)
    yield from _compare(claims, cur, old, flows)


def _compare(claims, cur, old, flows):
    """cur·old: {"elements"|"states": {ID: 필드}}. flows: 바뀐 entry·next 키 집합."""
    added, removed, changed, in_cur, in_old = changes.sets(cur, old)
    changed |= flows
    said = {s: {i for sign, i in claims if sign == s} for s in "+-~"}
    flow_signs = sorted(f"{s}{i}" for s, i in claims if i in FLOW and s != "~")
    bad_plus = sorted(i for i in said["+"] if i not in added and i not in FLOW)
    bad_minus = sorted(i for i in said["-"] if i not in removed and i not in FLOW)
    bad_tilde = sorted(i for i in said["~"] if i not in FLOW and not (i in in_cur and i in in_old))
    for text, found in (("`+`는 부모에 없고 지금 있어야 한다", bad_plus),
                        ("`-`는 부모에 있고 지금 없어야 한다", bad_minus),
                        ("`~`는 부모와 지금 양쪽에 있어야 한다", bad_tilde),
                        ("entry·next에는 `~`만 쓴다", flow_signs)):
        if found:
            yield "SS-15", f"바뀐 ID가 실제와 다르다: {text}: " + ", ".join(found)
    for text, need, got in (("추가된 ID가 빠졌다", added, said["+"]),
                            ("삭제된 ID가 빠졌다", removed, said["-"]),
                            ("변경된 ID가 빠졌다", changed, said["~"])):
        lost = sorted(need - got)
        if lost:
            yield "SS-15", f"바뀐 ID가 실제와 다르다: {text}: " + ", ".join(lost)
