"""SS-11·SS-12·SS-17·SS-18: 기획 문서 (storage-rules §6, §7, §8)."""
import datetime
import re
from collections import Counter

from ..compat import ERROR
from ..model.compare import same
from ..model.normal import all_element_ids, flow
from . import screens
from .core import Issue, guarded, non_nfc
from .specdoc import FRONT_KEYS, HEADERS, SECTIONS, STATE_LABELS, first_table, load_doc
from .ss_model import KINDS, load_model, schema_checked

NA, TBD = "해당 없음", "미확정"
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
BASE_KINDS = KINDS[:-1]            # custom을 뺀 8종, 템플릿 순서
LABEL_KIND = {v: k for k, v in STATE_LABELS.items()}


def check(ctx):
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("md")
            if rel is None:
                continue
            yield from guarded(ctx, __name__, rel, lambda: _doc(ctx, sf, v, rel))


def _doc(ctx, sf, v, rel):
    doc, err = load_doc(ctx, rel)
    if doc is None:
        yield Issue("SS-11", ERROR, rel, f"기획 문서를 읽을 수 없다: {err}")
        return
    model_rel = sf.versions[v].get("model")
    model = load_model(ctx, model_rel)[0] if model_rel else None
    yield from _issues(ctx, sf, v, rel, doc, model)


def _issues(ctx, sf, v, rel, doc, model):
    msgs = []                       # (규칙, 메시지), 같은 쌍은 한 번만 낸다
    _front(ctx, sf, v, rel, doc, model, lambda m: msgs.append(("SS-11", m)))
    _sections(doc, lambda m: msgs.append(("SS-12", m)))
    if model is not None:
        _states(doc, model, lambda m: msgs.append(("SS-17", m)))
        _elements(doc, model, lambda m: msgs.append(("SS-18", m)))
    seen = set()
    for item in msgs:
        if item not in seen:
            seen.add(item)
            yield Issue(item[0], ERROR, rel, item[1])


def _front(ctx, sf, v, rel, doc, model, bad):
    if doc.fm_error is not None:
        bad(f"프론트매터를 읽을 수 없다: {doc.fm_error}")
        return
    fm = doc.frontmatter
    bad_nfc = non_nfc(fm)
    if bad_nfc is not None:
        bad(f"NFC가 아닌 값이 있다: {bad_nfc}")
    missing = [k for k in FRONT_KEYS if k not in fm]
    extra = [str(k) for k in fm if k not in FRONT_KEYS]
    if missing:
        bad("프론트매터에 키가 없다: " + ", ".join(missing))
    if extra:
        bad("프론트매터에 허용되지 않은 키가 있다: " + ", ".join(extra))
    if fm.get("type", "screen-spec") != "screen-spec":
        bad(f"type이 screen-spec이 아니다: {fm['type']!r}")
    if "date" in fm:
        d = fm["date"]
        ok = isinstance(d, str) and _DATE.fullmatch(d) is not None
        if ok:
            try:
                datetime.date.fromisoformat(d)
            except ValueError:
                ok = False
        if not ok and not (isinstance(d, datetime.date) and not isinstance(d, datetime.datetime)):
            bad(f"date가 YYYY-MM-DD가 아니다: {d!r}")
    md_name = rel.rsplit("/", 1)[1]
    want_model = "[[" + md_name[:-len(".md")] + ".screen.yaml]]"
    for key, want in (("version", screens.version_label(v)), ("screen_id", sf.screen_id),
                      ("screen_name", sf.screen_name), ("app", sf.app), ("screen_model", want_model)):
        if key not in fm:
            continue
        got = fm[key]
        if not isinstance(got, str) or ctx.nfc(got) != ctx.nfc(want):
            bad(f"{key} {got!r}이 문자열 {want}와 같지 않다")
    if model is not None:
        for key, end in (("entry", "from"), ("next", "to")):
            want = model.get(key)
            # 0.2 모델은 흐름 투영(when·from/to)과 비교한다. 프론트매터에는 transition을 적지 않는다(설계 5.3)
            if _v02(model) and isinstance(want, list):
                want = flow(want, end)
            if key in fm and not same(fm[key], want):
                bad(f"{key}가 화면 모델과 다르다(순서까지 같아야 한다)")


def _v02(model):
    """흐름 투영·중첩 요소로 비교하는 형식 버전인가. SS-09·SS-22와 같은 기준(ss_model.schema_checked)을 쓴다.

    0.2 다음 형식 버전도 SCHEMA_CHECKED에 더하면 원본 비교로 돌아가지 않는다.
    """
    return schema_checked(model)


def _sections(doc, bad):
    titles = [t for t, _ in doc.sections]
    missing = [s for s in SECTIONS if s not in titles]
    extra = []
    for t in titles:
        if t not in SECTIONS and t not in extra:
            extra.append(t)
    dup = sorted(t for t, n in Counter(titles).items() if n > 1 and t in SECTIONS)
    if missing:
        bad("없는 섹션: " + ", ".join(missing))
    if extra:
        bad("양식에 없는 `##` 섹션: " + ", ".join(extra))
    if dup:
        bad("중복된 섹션: " + ", ".join(dup))
    seen = []
    for t in titles:
        if t in SECTIONS and t not in seen:
            seen.append(t)
    if seen != [s for s in SECTIONS if s in seen]:
        bad("섹션 순서가 양식과 다르다")
    for title in SECTIONS:
        body = doc.section(title)
        if body is not None and not body.strip():
            bad(f"{title} 섹션이 비어 있다")
    move = doc.section("이동과 중단")
    if move is not None and move.strip() == "없음":
        bad("이동과 중단 섹션에 `없음`을 쓸 수 없다")


def _table(doc, title, bad):
    """검사할 행 목록. 섹션이 없거나 비었거나 둘 이상이면 None(SS-12가 보고).
    표가 없거나 헤더가 다르면 한 줄 보고 후 None."""
    body = doc.table_body(title)
    if body is None:
        return None
    table = first_table(body)
    if table is None:
        bad(f"{title} 섹션에 표가 없다")
        return None
    header, rows = table
    if header != HEADERS[title]:
        bad(f"{title} 표의 헤더가 양식과 다르다")
        return None
    width = len(header)
    return [(r + [""] * width)[:width] for r in rows]


def _states(doc, model, bad):
    rows = _table(doc, "상태", bad)
    if rows is None:
        return
    states = [s for s in model.get("states", []) if isinstance(s, dict)] \
        if isinstance(model.get("states"), list) else []
    kind_of = {s["id"]: s.get("kind") for s in states if isinstance(s.get("id"), str)}
    kinds = {k for k in kind_of.values() if isinstance(k, str)}
    labels = [r[0] for r in rows]
    # 같은 종류의 상태가 여럿이면 같은 라벨로 행을 반복한다(§7, §8). 이어진 같은 라벨은 하나로 보고 순서를 본다
    labels = [l for n, l in enumerate(labels) if n == 0 or l != labels[n - 1]]
    want = [STATE_LABELS[k] for k in BASE_KINDS]
    if labels[:len(want)] != want or any(l != STATE_LABELS["custom"] for l in labels[len(want):]):
        bad("상태 표에 기본 세트 8행이 순서대로 없다(그 아래는 `기타` 행만 올 수 있다)")
    used = Counter()
    for n, (label, sid, content, action, auto) in enumerate((tuple(r[:5]) for r in rows), 1):
        kind = LABEL_KIND.get(label)
        if sid in (NA, TBD) and (action or auto):
            bad(f"상태 표 {n}번째 행({label})이 {sid}인데 사용자 행동·자동 전이 칸이 비어 있지 않다")
        if sid == TBD:
            continue
        if sid == NA:
            if kind in kinds:
                bad(f"{kind} 종류가 모델에 있는데 {NA}를 썼다")
            if not content:
                bad(f"{label} 행이 {NA}인데 내용 칸이 비어 있다")
            continue
        used[sid] += 1
        if sid not in kind_of:
            bad(f"상태 ID {sid!r}가 모델에 없다")
        elif kind is not None and kind_of[sid] != kind:
            bad(f"상태 ID {sid}의 kind가 {kind_of[sid]}라 {label} 행과 맞지 않다")
    if any(r[1] == TBD for r in rows):
        body = doc.section("미확정 사항")
        if body is None or body.strip() in ("", "없음"):
            bad(f"상태 ID에 {TBD}가 있는데 미확정 사항 섹션이 비었다")
    for sid in kind_of:
        if used[sid] == 0:
            bad(f"모델 상태 {sid}이 표에 없다")
        elif used[sid] > 1:
            bad(f"모델 상태 {sid}이 표에 {used[sid]}번 나온다")


def _elements(doc, model, bad):
    rows = _table(doc, "화면 구성 요소", bad)
    if rows is None:
        return
    if _v02(model):
        want = all_element_ids(model)          # 중첩 요소와 컨테이너까지 모두(설계 5.6)
    else:
        items = model.get("elements") if isinstance(model.get("elements"), list) else []
        want = [e["id"] for e in items if isinstance(e, dict) and isinstance(e.get("id"), str)]
    got = Counter(r[0] for r in rows)
    for i in want:
        if got[i] == 0:
            bad(f"모델 요소 {i}이 표에 없다")
    for i, n in got.items():
        if i not in want:
            bad(f"표의 요소 {i!r}가 모델에 없다")
        elif n > 1:
            bad(f"요소 {i}이 표에 {n}번 나온다")
