"""SS-09·SS-10·SS-19·SS-20: 화면 모델 (storage-rules §2, §5, §7)."""
import re
from collections import Counter

from .. import compat
from ..compat import ERROR, WARNING
from . import screens
from .core import Issue, guarded, non_nfc

RESERVED = {"entry", "next", "screen", "external", "back", "y", "n", "yes", "no", "on", "off",
            "true", "false", "null"}
KINDS = ("default", "loading", "empty", "partial", "error-recoverable", "error-unrecoverable",
         "offline", "permission-denied", "custom")
TARGET_VALUES = {"external", "back"}
ID_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
LISTS = ("entry", "next", "elements", "states")


def load_model(ctx, rel):
    """모델 파일 값(dict). 읽을 수 없거나 최상위가 매핑이 아니면 None. 결과는 ctx.cache에 둔다."""
    cache = ctx.cache.setdefault("models", {})
    if rel not in cache:
        value, err = ctx.load_yaml(rel)
        if err is None and not isinstance(value, dict):
            err = "최상위가 매핑이 아니다"
        if err is not None:
            value = None
        cache[rel] = (value, err)
    return cache[rel][0]


def _issue(rule, level, path, msg):
    return Issue(rule, level, path, msg)


def _items(model, key):
    v = model.get(key)
    return [i for i in v if isinstance(i, dict)] if isinstance(v, list) else []


def check(ctx):
    registry = _registry(ctx)
    planned = {sf.screen_id for sf in screens.scan(ctx)}
    for sf in screens.scan(ctx):
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            yield from guarded(ctx, __name__, rel, lambda: _model(ctx, sf, v, rel, registry, planned))


def _model(ctx, sf, v, rel, registry, planned):
    model = load_model(ctx, rel)
    if model is None:
        err = ctx.cache["models"][rel][1]
        yield _issue("SS-09", ERROR, rel, f"화면 모델을 읽을 수 없다: {err}")
        return
    bad = non_nfc(model)
    if bad is not None:
        yield _issue("SS-09", ERROR, rel, f"NFC가 아닌 값이 있다: {bad}")
    yield from _fields(ctx, sf, v, rel, model)
    yield from _ids(rel, model)
    yield from _targets(ctx, rel, model, registry, planned)


def _fields(ctx, sf, v, rel, model):
    def bad(msg):
        return _issue("SS-09", ERROR, rel, msg)

    if "schema_version" not in model:
        yield bad("필수 필드 schema_version이 없다")
    else:
        for level, path, msg in compat.check_schema_value(model["schema_version"], rel):
            yield _issue("SS-09", level, path, msg)
    screen = model.get("screen")
    if not isinstance(screen, dict):
        yield bad("필수 필드 screen이 매핑이 아니다")
    else:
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
        yield bad("필수 필드 version이 없거나 문자열이 아니다")
    elif ctx.nfc(ver) != label:
        yield bad(f"version {ver}이 파일명의 {label}와 다르다")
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


def _ids(rel, model):
    def bad(msg):
        return _issue("SS-10", ERROR, rel, msg)

    seen = Counter()
    for key in ("elements", "states"):
        for item in _items(model, key):
            if "id" not in item:
                continue
            i = item["id"]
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
        if "kind" in item and kind not in KINDS:
            yield bad(f"상태 kind {kind!r}이 허용 값이 아니다")
    if isinstance(model.get("states"), list) and defaults != 1:
        yield bad(f"kind: default 상태가 {defaults}개다. 정확히 하나여야 한다")


def _registry(ctx):
    if ctx.registry is None:
        return None
    return {ctx.nfc(k): v for k, v in ctx.registry.items() if isinstance(k, str)}


def _targets(ctx, rel, model, registry, planned):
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
                if sid is None or not screens.ID_RE.fullmatch(sid):
                    yield _issue("SS-19", ERROR, rel,
                                 f"{key}.{field}의 {t!r}이 예약값(external, back)도 화면 ID도 아니다")
                    continue
                if registry is None:
                    continue
                if sid not in registry:
                    yield _issue("SS-19", ERROR, rel, f"{key}.{field}의 화면 ID {sid}가 등록부에 없다")
                    continue
                entry = registry[sid]
                if isinstance(entry, dict) and entry.get("retired") is True:
                    yield _issue("SS-20", WARNING, rel, f"{sid}는 등록부에서 retired: true인 화면이다")
                elif sid not in planned:
                    yield _issue("SS-20", WARNING, rel, f"{sid}는 등록만 되고 raw/에 아직 없다")
