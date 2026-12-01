"""SS-09·SS-10·SS-19·SS-20: 화면 모델 (storage-rules §2, §5, §7)."""
import re
from collections import Counter

from .. import compat, josa
from ..compat import ERROR, WARNING
from ..model.normal import shared_path, walk_elements
from ..model.schema import load_schema
from ..model.validate import validate
from . import screens
from .core import Issue, guarded, non_nfc

RESERVED = {"entry", "next", "screen", "external", "back", "y", "n", "yes", "no", "on", "off",
            "true", "false", "null"}
KINDS = ("default", "loading", "empty", "partial", "error-recoverable", "error-unrecoverable",
         "offline", "permission-denied", "custom")
TARGET_VALUES = {"external", "back"}
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
LISTS = ("entry", "next", "elements", "states")
# 동봉 스키마 문서로 구조를 검사하는 형식 버전. 0.1은 _structure가 직접 검사한다.
# 새 형식 버전을 더할 때는 스키마 문서를 동봉하고 여기에 더한다.
SCHEMA_CHECKED = ("0.2",)
SHARED = "앵커·별칭으로 같은 노드를 여러 번 쓰지 않는다"
# 이 규칙에 `오류`가 있는 모델은 구조나 참조가 깨진 것으로 본다. render는 그리지 않고 DS는 검사하지 않는다(같은 목록을 쓴다).
MODEL_RULES = ("SS-09", "SS-10", "SS-22")


def load_model(ctx, rel):
    """(모델 dict | None, 오류 한 줄 | None). 읽을 수 없거나 최상위가 매핑이 아니면 (None, 오류). 결과는 ctx.memo("ss.models")에 둔다."""
    def read():
        value, err = ctx.load_yaml(rel)
        if err is None and not isinstance(value, dict):
            err = "최상위가 매핑이 아니다"
        return (None, err) if err is not None else (value, None)
    return ctx.memo("ss.models", rel, read)


def schema_checked(model):
    """모델이 동봉 스키마로 구조를 검사하는 형식 버전(SCHEMA_CHECKED)인가."""
    return model.get("schema_version") in SCHEMA_CHECKED


def shared_node(ctx, rel, model):
    """앵커·별칭으로 같은 매핑·목록이 두 번째로 나온 자리의 경로 | None. ctx.memo("ss.shared")에 둔다.

    schema_checked(model)인 모델에만 부른다. 0.1은 이 검사를 하지 않는다(0.1 결과를 바꾸지 않는다).
    """
    return ctx.memo("ss.shared", rel, lambda: shared_path(model))


def structure_ok(ctx, rel, model):
    """스키마로 구조를 검사하는 모델이고, 겹친 노드도 스키마 오류도 없는가. SS-22는 이때만 참조를 따진다."""
    return schema_checked(model) and shared_node(ctx, rel, model) is None and not schema_errors(ctx, rel, model)


def schema_errors(ctx, rel, model):
    """스키마 검증 결과 [(경로, 이유)]. SS-09와 SS-22가 ctx.memo("ss.schema")로 나눠 쓴다.

    schema_checked(model)이고 shared_node가 None인 모델에만 부른다. 겹친 노드가 있으면 검증이 트리를 지수적으로 펼친다.
    """
    return ctx.memo("ss.schema", rel, lambda: validate(model, load_schema(model["schema_version"])))


def _issue(rule, level, path, msg):
    return Issue(rule, level, path, msg)


def _items(model, key):
    v = model.get(key)
    return [i for i in v if isinstance(i, dict)] if isinstance(v, list) else []


def check(ctx):
    """이 모듈의 위반 목록. 한 번만 계산해 ctx.memo("ss.model.issues")에 둔다(lint, DS 건너뛰기 판정, render가 같이 쓴다)."""
    return ctx.memo("ss.model.issues", "all", lambda: list(_check(ctx)))


def _check(ctx):
    registry = registry_ids(ctx)
    planned = planned_ids(ctx)
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            yield from guarded(ctx, __name__, rel, lambda: _model(ctx, sf, v, rel, registry, planned))


def _model(ctx, sf, v, rel, registry, planned):
    model, err = load_model(ctx, rel)
    if model is None:
        yield _issue("SS-09", ERROR, rel, f"화면 모델을 읽을 수 없다: {err}")
        return
    bad = non_nfc(model)
    if bad is not None:
        yield _issue("SS-09", ERROR, rel, f"NFC가 아닌 값이 있다: {bad}")
    shared = shared_node(ctx, rel, model) if schema_checked(model) else None
    yield from _fields(ctx, sf, v, rel, model, shared)
    yield from _ids(rel, model, nested=shared is None)
    yield from _targets(ctx, rel, model, registry, planned)


def _fields(ctx, sf, v, rel, model, shared):
    """SS-09. 0.1은 _structure가 구조를, 0.2 이후(SCHEMA_CHECKED)는 동봉 스키마가 구조를 본다.

    경로·파일명 일치와 schema_version 값 검사(_identity)는 두 경우 모두 돈다.
    shared(앵커·별칭으로 겹친 노드의 경로)가 있으면 그 한 줄만 내고 스키마 검증은 하지 않는다.
    """
    if schema_checked(model):
        yield from _identity(ctx, sf, v, rel, model)
        if shared is not None:
            yield _issue("SS-09", ERROR, rel, f"{shared}: {SHARED}")
            return
        for path, reason in schema_errors(ctx, rel, model):
            yield _issue("SS-09", ERROR, rel, f"{path}: {reason}")
    else:
        yield from _identity(ctx, sf, v, rel, model, legacy=True)
        yield from _structure(rel, model)


def _identity(ctx, sf, v, rel, model, legacy=False):
    """schema_version 값, screen.id·name·app과 version이 경로·파일명과 같은지.

    legacy(0.1)면 screen·version의 형식 검사를 원래 자리에 끼워 낸다. 0.1 메시지 순서를 바꾸지 않기 위해서다.
    0.2에서는 그 형식 검사를 스키마가 맡는다.
    """
    def bad(msg):
        return _issue("SS-09", ERROR, rel, msg)

    if "schema_version" not in model:
        yield bad("필수 필드 schema_version이 없다")
    else:
        for level, path, msg in compat.check_schema_value(model["schema_version"], rel):
            yield _issue("SS-09", level, path, msg)
    screen = model.get("screen")
    if not isinstance(screen, dict):
        if legacy:
            yield bad("필수 필드 screen이 매핑이 아니다")
    else:
        if legacy:
            for key in ("id", "name", "title", "app"):
                if not isinstance(screen.get(key), str):
                    yield bad(f"필수 필드 screen.{key}가 없거나 문자열이 아니다")
        for key, want in (("id", sf.screen_id), ("name", sf.screen_name), ("app", sf.app)):
            got = screen.get(key)
            if isinstance(got, str) and ctx.nfc(got) != want:
                yield bad(f"screen.{key} {got}이 경로·파일명의 {want}와 다르다")
    label = screens.version_label(v)
    ver = model.get("version")
    if not isinstance(ver, str):
        if legacy:
            yield bad("필수 필드 version이 없거나 문자열이 아니다")
    elif ctx.nfc(ver) != label:
        yield bad(f"version {ver}이 파일명의 {label}와 다르다")


def _structure(rel, model):
    """0.1 전용 구조 검사: 필수 목록과 항목의 필수 필드."""
    def bad(msg):
        return _issue("SS-09", ERROR, rel, msg)

    for key in LISTS:
        if not isinstance(model.get(key), list):
            yield bad(f"필수 필드 {key}가 없거나 목록이 아니다(비면 `[]`)")
    for key, fields in (("entry", ("when", "from")), ("next", ("when", "to")),
                        ("elements", ("id", "type")), ("states", ("id", "kind"))):
        for n, item in enumerate(model.get(key) if isinstance(model.get(key), list) else [], 1):
            if not isinstance(item, dict):
                yield bad(f"{key}[{n}]이 매핑이 아니다")
                continue
            for f in fields:
                if f not in item or item[f] is None:
                    yield bad(f"{key}[{n}]에 필수 필드 {f}가 없다")
            if "from" in fields and "from" in item and not isinstance(item["from"], list):
                yield bad(f"{key}[{n}].from이 목록이 아니다")
            if "to" in fields and "to" in item and not isinstance(item["to"], list):
                yield bad(f"{key}[{n}].to가 목록이 아니다")


def _element_items(model, nested=True):
    """요소 항목(dict)을 깊이 우선, 모델 순서로 낸다. normal.walk_elements를 쓰므로 all_element_ids와 같은 순서다.

    0.2 이후는 children과 list.item 안까지 내려간다. 0.1에는 중첩이 없으므로 최상위만 본다(0.1 결과를 바꾸지 않는다).
    nested가 거짓이면(앵커·별칭으로 겹친 노드가 있는 0.2 모델) 최상위만 본다. 겹친 요소의 ID 중복은 SS-09 한 줄로 갈음한다.
    all_element_ids와 달리 ID가 문자열이 아닌 항목도 낸다(SS-10이 형식 오류로 알린다). 그런 항목 아래로는 내려가지 않는다.
    """
    if schema_checked(model) and nested:
        return [el for el, _ in walk_elements(model.get("elements"), untyped=True)]
    return _items(model, "elements")


def _ids(rel, model, nested=True):
    def bad(msg):
        return _issue("SS-10", ERROR, rel, msg)

    # 0.2 이후는 문자열이 아닌 ID·kind를 스키마(SS-09)가 알리므로 여기서는 건너뛴다(같은 문제를 두 번 알리지 않는다)
    typed = schema_checked(model)
    seen = Counter()
    for key, items in (("elements", _element_items(model, nested)), ("states", _items(model, "states"))):
        for item in items:
            if "id" not in item:
                continue
            i = item["id"]
            if typed and not isinstance(i, str):
                continue
            if not isinstance(i, str) or not ID_PATTERN.fullmatch(i):
                yield bad(f"{key}의 ID {i!r}이 `^[a-z][a-z0-9-]*$`에 맞지 않는다")
                continue
            if i in RESERVED:
                yield bad(f"{key}의 ID {i}는 예약어다")
            seen[i] += 1
    for i, n in sorted(seen.items()):
        if n > 1:
            yield bad(f"ID {i}가 요소·상태 합쳐 {n}번 쓰였다")
    defaults = 0
    for item in _items(model, "states"):
        kind = item.get("kind")
        if kind == "default":
            defaults += 1
        if "kind" in item and kind not in KINDS and not (typed and not isinstance(kind, str)):
            yield bad(f"상태 kind {kind!r}이 허용 값이 아니다")
    if isinstance(model.get("states"), list) and defaults != 1:
        yield bad(f"kind: default 상태가 {defaults}개다. 정확히 하나여야 한다")


def registry_ids(ctx):
    """등록부를 NFC 화면 ID 키로. 등록부를 읽지 못했으면 None."""
    if ctx.registry is None:
        return None
    return {ctx.nfc(k): v for k, v in ctx.registry.items() if isinstance(k, str)}


def planned_ids(ctx):
    """`raw/`에 폴더가 있는 화면 ID."""
    return {sf.screen_id for sf in screens.scan(ctx)}


def targets(ctx, model):
    """entry.from·next.to의 값마다 (키, 필드, 원래 값, 화면 ID | None). 예약값(external, back)은 뺀다.

    같은 값(repr)은 모델 안에서 처음 것만 낸다. 화면 ID 모양이 아닌 값은 화면 ID 자리가 None이다.
    lint SS-19·SS-20과 화면 지도의 SS-20 알림이 같은 순서·중복 제거를 쓴다.
    """
    seen = set()
    for key, field in (("entry", "from"), ("next", "to")):
        for item in _items(model, key):
            values = item.get(field)
            for t in values if isinstance(values, list) else []:
                tag = repr(t)
                if tag in seen:
                    continue
                seen.add(tag)
                if isinstance(t, str) and t in TARGET_VALUES:
                    continue
                sid = ctx.nfc(t) if isinstance(t, str) else None
                yield key, field, t, sid if sid is not None and screens.ID_RE.fullmatch(sid) else None


SS20_RETIRED = "retired"
SS20_UNPLANNED = "unplanned"


def ss20(sid, registry, planned):
    """등록부에 있는 대상 화면 sid의 SS-20 판정: (종류, 메시지) | None. 종류는 SS20_RETIRED·SS20_UNPLANNED."""
    entry = registry[sid]
    if isinstance(entry, dict) and entry.get("retired") is True:
        return SS20_RETIRED, f"{sid}{josa.eunneun(sid)} 등록부에서 retired: true인 화면이다"
    if sid not in planned:
        return SS20_UNPLANNED, f"{sid}{josa.eunneun(sid)} 등록만 되고 raw/에 아직 없다"
    return None


def _targets(ctx, rel, model, registry, planned):
    for key, field, t, sid in targets(ctx, model):
        if sid is None:
            yield _issue("SS-19", ERROR, rel, f"{key}.{field}의 {t!r}이 예약값(external, back)도 화면 ID도 아니다")
            continue
        if registry is None:
            continue
        if sid not in registry:
            yield _issue("SS-19", ERROR, rel, f"{key}.{field}의 화면 ID {sid}가 등록부에 없다")
            continue
        found = ss20(sid, registry, planned)
        if found is not None:
            yield _issue("SS-20", WARNING, rel, found[1])
