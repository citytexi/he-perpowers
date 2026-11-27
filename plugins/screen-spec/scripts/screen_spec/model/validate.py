"""동봉 스키마 문서를 위한 부분 JSON Schema(draft 2020-12) 검증기.

동봉할 수 있는 검증 라이브러리가 없어 직접 쓴다. 스키마 문서가 쓰는 키워드만 처리한다.
처리하지 않는 키워드가 스키마에 있으면 UnsupportedKeyword를 낸다. 모르는 키워드를 건너뛰면
스키마(계약)와 실제 검사가 조용히 어긋나기 때문이다. 키워드를 더할 때는 SUPPORTED와
_check에 함께 더하고, 기존 키워드의 이유 문구는 바꾸지 않는다(lint 출력이 바뀐다).

결과는 `(경로, 이유)` 목록이다. 경로는 최상위가 `(최상위)`, 키는 `.`로 잇고 목록 인덱스는 `[n]`(0부터)이다.
결과는 인스턴스의 문서 순서대로 정렬한다.
"""
import json
import re

# 검사하는 키워드
SUPPORTED = frozenset({
    "type", "required", "properties", "additionalProperties", "enum", "const", "pattern",
    "items", "minItems", "minLength", "maxLength", "minimum", "maximum", "minProperties",
    "$ref", "oneOf", "allOf", "if", "then",
})
# 검사하지 않는 주석 키워드
ANNOTATIONS = frozenset({"$schema", "$id", "$defs", "$comment", "title", "description"})

REF_PREFIX = "#/$defs/"
# 같은 정의($ref)가 재귀로 겹칠 수 있는 단계. 요소 트리 깊이 0~64까지 검사하고 그 아래로는 내려가지 않는다.
MAX_DEPTH = 64
TOP = "(최상위)"

TYPE_NAMES = {
    "string": "문자열", "integer": "정수", "number": "숫자", "boolean": "불리언",
    "array": "목록", "object": "매핑", "null": "null",
}


class UnsupportedKeyword(Exception):
    """스키마에 검증기가 처리하지 않는 키워드나 참조가 있다."""


def check_schema(schema):
    """스키마 전체를 미리 훑는다. 처리하지 않는 키워드나 문서 밖 참조가 있으면 UnsupportedKeyword를 낸다."""
    defs = schema.get("$defs", {}) if isinstance(schema, dict) else {}
    _walk(schema, "#", defs)


def _walk(node, where, defs):
    if isinstance(node, bool):
        return
    if not isinstance(node, dict):
        raise UnsupportedKeyword(f"{where}: 스키마는 매핑이나 불리언이어야 한다")
    for key, value in node.items():
        if key not in SUPPORTED and key not in ANNOTATIONS:
            raise UnsupportedKeyword(f"{where}: 처리하지 않는 키워드 {key}")
        at = f"{where}/{key}"
        if key in ("properties", "$defs"):
            for name, sub in value.items():
                _walk(sub, f"{at}/{name}", defs)
        elif key in ("additionalProperties", "items", "if", "then"):
            _walk(value, at, defs)
        elif key in ("oneOf", "allOf"):
            for n, sub in enumerate(value):
                _walk(sub, f"{at}/{n}", defs)
        elif key == "$ref":
            name = value[len(REF_PREFIX):] if isinstance(value, str) and value.startswith(REF_PREFIX) else None
            if not name or "/" in name or name not in defs:
                raise UnsupportedKeyword(f"{at}: 같은 문서의 {REF_PREFIX}… 참조만 처리한다({value!r})")


def validate(instance, schema):
    """instance를 schema로 검증해 `(경로, 이유)` 목록을 문서 순서대로 돌려준다. 빈 목록이면 유효하다."""
    check_schema(schema)
    out = []
    _Validator(schema).check(instance, schema, (), None, out)
    # 경로 조각마다 인스턴스 안 위치를 담아 두었다. 같은 경로 안에서는 낸 순서를 지킨다(안정 정렬).
    out.sort(key=lambda e: tuple(seg[0] for seg in e[0]))
    return [(_format(path), reason) for path, reason in out]


def _format(path):
    text = ""
    for _, label, is_index in path:
        if is_index:
            text += f"[{label}]"
        else:
            text += ("." if text else "") + label
    return text or TOP


class _Validator:
    def __init__(self, root):
        self.defs = root.get("$defs", {}) if isinstance(root, dict) else {}
        self.active = {}  # $ref 이름 → 지금 겹쳐 있는 수

    def check(self, inst, s, path, ctx, out):
        """ctx: if/then이 `type` const로 고른 종류 이름. 불리언 스키마 false의 이유에 쓴다."""
        if s is True:
            return
        if s is False:
            out.append((path, f"{ctx} 종류에는 쓸 수 없다" if ctx else "이 위치에 쓸 수 없다"))
            return
        if "$ref" in s:
            name = s["$ref"][len(REF_PREFIX):]
            if self.active.get(name, 0) > MAX_DEPTH:
                out.append((path, f"너무 깊게 중첩됐다({MAX_DEPTH}단계 초과)"))
                return
            self.active[name] = self.active.get(name, 0) + 1
            try:
                self.check(inst, self.defs[name], path, None, out)
            finally:
                self.active[name] -= 1
        if "type" in s:
            types = s["type"] if isinstance(s["type"], list) else [s["type"]]
            if not any(_type_ok(inst, t) for t in types):
                names = " 또는 ".join(TYPE_NAMES.get(t, t) for t in types)
                out.append((path, f"{names}{_ieoya(names)} 한다"))
        if "const" in s and not _equal(inst, s["const"]):
            lit = _lit(s["const"])
            out.append((path, f"{lit}{_ieoya(lit)} 한다"))
        if "enum" in s and not any(_equal(inst, e) for e in s["enum"]):
            allowed = ", ".join(e if isinstance(e, str) else _lit(e) for e in s["enum"])
            lit = _lit(inst)
            out.append((path, f"{lit}{_eunneun(lit)} 허용 값이 아니다({allowed})"))
        if isinstance(inst, dict):
            self._object(inst, s, path, ctx, out)
        if isinstance(inst, list):
            if "items" in s:
                for n, item in enumerate(inst):
                    self.check(item, s["items"], path + ((n, str(n), True),), ctx, out)
            if "minItems" in s and len(inst) < s["minItems"]:
                out.append((path, f"항목이 {s['minItems']}개 이상 있어야 한다"))
        if isinstance(inst, str):
            if "minLength" in s and len(inst) < s["minLength"]:
                out.append((path, f"{s['minLength']}자 이상이어야 한다"))
            if "maxLength" in s and len(inst) > s["maxLength"]:
                out.append((path, f"{s['maxLength']}자 이하여야 한다"))
            if "pattern" in s and not re.search(s["pattern"], inst):
                out.append((path, f"형식이 맞지 않는다(패턴 {s['pattern']})"))
        if _type_ok(inst, "number"):
            if "minimum" in s and inst < s["minimum"]:
                out.append((path, f"{s['minimum']} 이상이어야 한다"))
            if "maximum" in s and inst > s["maximum"]:
                out.append((path, f"{s['maximum']} 이하여야 한다"))
        if "oneOf" in s:
            self._one_of(inst, s, path, out)
        for sub in s.get("allOf", ()):
            self.check(inst, sub, path, ctx, out)
        if "if" in s:
            probe = []
            self.check(inst, s["if"], path, None, probe)
            if not probe and "then" in s:
                self.check(inst, s["then"], path, _context(s["if"]) or ctx, out)

    def _object(self, inst, s, path, ctx, out):
        for key in s.get("required", ()):
            if key not in inst:
                out.append((path, f"필수 필드 {key}{_iga(key)} 없다"))
        if "minProperties" in s and len(inst) < s["minProperties"]:
            out.append((path, f"필드가 {s['minProperties']}개 이상 있어야 한다"))
        props = s.get("properties", {})
        extra = s.get("additionalProperties", True)
        if extra is False:
            for key in sorted((k for k in inst if k not in props), key=str):
                out.append((path, f"모르는 필드 {key}"))
        for pos, (key, value) in enumerate(inst.items()):
            seg = path + ((pos, str(key), False),)
            if key in props:
                self.check(value, props[key], seg, ctx, out)
            elif isinstance(extra, dict):
                self.check(value, extra, seg, ctx, out)

    def _one_of(self, inst, s, path, out):
        matched = 0
        for sub in s["oneOf"]:
            probe = []
            self.check(inst, sub, path, None, probe)
            matched += not probe
        if matched == 1:
            return
        if matched > 1:
            out.append((path, "여러 형식에 동시에 맞는다"))
            return
        subs = s["oneOf"]
        if s.get("title"):
            want = s["title"]
        elif all(isinstance(x, dict) and set(x) == {"type"} and isinstance(x["type"], str) for x in subs):
            want = " 또는 ".join(TYPE_NAMES.get(x["type"], x["type"]) for x in subs)
        else:
            out.append((path, "허용 형식에 맞지 않는다"))
            return
        out.append((path, f"{want}{_ieoya(want)} 한다"))


def _context(if_schema):
    """`if: {properties: {<키>: {const: <값>}}}`에서 값을 꺼낸다. 이 모양이 아니면 None."""
    props = if_schema.get("properties") if isinstance(if_schema, dict) else None
    if isinstance(props, dict) and len(props) == 1:
        (sub,) = props.values()
        if isinstance(sub, dict) and isinstance(sub.get("const"), str):
            return sub["const"]
    return None


def _type_ok(inst, t):
    if t == "string":
        return isinstance(inst, str)
    if t == "integer":  # 파이썬 bool은 int다. YAML `true`를 정수로 받지 않는다
        return isinstance(inst, int) and not isinstance(inst, bool)
    if t == "number":
        return isinstance(inst, (int, float)) and not isinstance(inst, bool)
    if t == "boolean":
        return isinstance(inst, bool)
    if t == "array":
        return isinstance(inst, list)
    if t == "object":
        return isinstance(inst, dict)
    if t == "null":
        return inst is None
    return False


def _equal(a, b):
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    try:
        return a == b
    except Exception:  # noqa: BLE001 - 비교할 수 없는 값은 다르다고 본다
        return False


def _lit(value):
    if isinstance(value, str):
        return f"'{value}'"
    return json.dumps(value, ensure_ascii=False, default=str)


# 받침 판정. 한글은 음절의 종성으로, 숫자는 읽는 소리로, 로마자는 흔한 영어 끝소리로 어림한다.
_FINAL_DIGITS = "013678"
_FINAL_LATIN_ENDINGS = ("le", "me", "ne", "pe")  # title, name, type: 끝 e가 소리 나지 않는다
_FINAL_LATIN = "lmnp"


def _has_final(text):
    word = text.rstrip(" '\")]")
    if not word:
        return False
    ch = word[-1]
    if "가" <= ch <= "힣":
        return (ord(ch) - ord("가")) % 28 != 0
    if ch.isdigit():
        return ch in _FINAL_DIGITS
    low = word.lower()
    return low.endswith(_FINAL_LATIN_ENDINGS) or low[-1] in _FINAL_LATIN


def _iga(word):
    return "이" if _has_final(word) else "가"


def _eunneun(word):
    return "은" if _has_final(word) else "는"


def _ieoya(word):
    return "이어야" if _has_final(word) else "여야"
