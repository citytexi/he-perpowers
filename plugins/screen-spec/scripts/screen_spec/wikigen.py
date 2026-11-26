"""위키 생성 파일 내용을 만든다.

내용은 (플러그인 원본, 정규화한 `wiki.*` 설정)만으로 정한다. 버전·날짜·경로를 넣지 않고 줄 끝은 LF다.
그래서 같은 입력이면 바이트까지 같고, sync는 해시 비교만으로 갱신 여부를 안다.
"""
import dataclasses
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass

from . import compat, yamlio

PRIVATE_DIR = "wiki/personal-private/"
CONFIG_DEPENDENT = frozenset({"wiki/conventions.md"})
_BOOL_KEYS = ("private_pages", "mask_names")
_MARK = re.compile(r"<!-- screen-spec:(.*?) -->")
_NO_IMPL = "이 저장소는 구현 문서 경로를 지정하지 않았다."


class WikiSettingsError(ValueError):
    pass


@dataclass(frozen=True)
class WikiSettings:
    impl_paths: tuple = ()
    private_pages: bool = False
    mask_names: bool = False

    @property
    def needs_private_dir(self):
        return self.private_pages or self.mask_names


# 경로에 쓸 수 없는 글자의 유니코드 범주: 제어(C0·DEL·C1), 서로게이트, 줄·문단 구분. 비문자 U+FFFE·U+FFFF도 뺀다.
# 이 글자들은 설정 파일을 다시 읽거나(YAML) UTF-8로 쓸 때 깨지거나, 줄 하나에 한 항목인 출력을 깬다
_BAD_CATEGORIES = frozenset({"Cc", "Cs", "Zl", "Zp"})


def _bad_char(c):
    return unicodedata.category(c) in _BAD_CATEGORIES or c in "\ufffe\uffff"


def normalize_impl_paths(paths):
    """impl_paths 값을 NFC, 앞 `./`·`/` 없음, 끝 `/` 하나로 맞추고 중복을 없애 정렬한다."""
    out = set()
    for raw in paths:
        s = unicodedata.normalize("NFC", raw)
        if any(_bad_char(c) for c in s):
            raise WikiSettingsError(f"impl_path {raw!r}에 제어 문자·줄 구분 문자·서로게이트 같은 쓸 수 없는 글자가 있다")
        if not s.strip() or s != s.strip():
            raise WikiSettingsError(f"impl_path {raw!r}는 비었거나 앞뒤에 공백이 있다")
        while s.startswith("./"):
            s = s[2:]
        parts = [x for x in s.split("/") if x]
        if not parts or any(x in (".", "..") for x in parts):
            raise WikiSettingsError(
                f"impl_path {raw!r}는 저장소 안의 폴더 경로가 아니다(빈 값, `.`, `..` 조각은 쓰지 않는다)")
        out.add("/".join(parts) + "/")
    return sorted(out)


def settings_from_config(cfg):
    wiki = cfg.get("wiki") if isinstance(cfg, dict) else None
    if wiki is None:
        return WikiSettings()
    if not isinstance(wiki, dict):
        raise WikiSettingsError("wiki가 매핑이 아니다")
    paths = wiki.get("impl_paths", [])
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        raise WikiSettingsError("wiki.impl_paths가 문자열 목록이 아니다")
    flags = {}
    for key in _BOOL_KEYS:
        v = wiki.get(key, False)
        if not isinstance(v, bool):
            raise WikiSettingsError(f"wiki.{key}가 불리언이 아니다")
        flags[key] = v
    return WikiSettings(impl_paths=tuple(normalize_impl_paths(paths)), **flags)


# 지문에 들어가는 설정 키와 기본값(정규화한 모양, 튜플은 목록). WikiSettings에 키를 더하면 여기에 기본값만 더한다
_FINGERPRINT_DEFAULTS = {"impl_paths": [], "mask_names": False, "private_pages": False}


def fingerprint(s):
    """정규화한 설정의 지문. 값이 기본값과 다른 키만 넣는다(모두 기본값이면 `{}`).

    그래서 새 키가 기본값으로 더해져도 기존 지문은 그대로이고, 플러그인 업데이트가 WK-09 오류를 만들지 않는다.
    """
    body = {}
    for f in dataclasses.fields(s):
        v = getattr(s, f.name)
        v = list(v) if isinstance(v, tuple) else v
        if v != _FINGERPRINT_DEFAULTS[f.name]:   # 표에 없는 필드는 KeyError: 기본값을 먼저 적는다
            body[f.name] = v
    payload = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def config_sha256_for(rel, fp):
    """목록 항목에 적을 설정 지문. 설정 의존 파일이 아니면 None."""
    return fp if rel in CONFIG_DEPENDENT else None


def render(text, s):
    """줄 단위 표지를 푼다. 표지 줄은 지운다. 모르는 표지나 짝이 없는 표지는 ValueError."""
    out = []
    keep = None   # None이면 if 밖. bool이면 if 안에서 줄을 남길지
    for line in text.split("\n"):
        m = _MARK.fullmatch(line.strip())
        if not m:
            if _MARK.search(line):
                raise ValueError(f"표지는 한 줄을 다 써야 한다: {line!r}")
            if keep is None or keep:
                out.append(line)
            continue
        body = m.group(1)
        if body == "impl_paths":
            if keep is False:
                continue
            out.extend([f"- `{p}`" for p in s.impl_paths] or [_NO_IMPL])
        elif body == "end":
            if keep is None:
                raise ValueError("짝이 없는 end 표지")
            keep = None
        elif body.startswith("if "):
            if keep is not None:
                raise ValueError("if 표지는 중첩하지 않는다")
            neg = body.startswith("if not ")
            key = body[len("if not "):] if neg else body[len("if "):]
            if key not in _BOOL_KEYS:
                raise ValueError(f"모르는 설정 키 {key!r}")
            keep = getattr(s, key) != neg
        else:
            raise ValueError(f"모르는 표지 {body!r}")
    if keep is not None:
        raise ValueError("짝이 없는 if 표지")
    return "\n".join(out)


def _read(path):
    return path.read_bytes().replace(b"\r\n", b"\n").decode("utf-8")


def generate(s):
    root = compat.PLUGIN_ROOT
    files = {
        "wiki/CLAUDE.md": _read(root / "templates" / "wiki-claude.md"),
        "wiki/conventions.md": render(_read(root / "docs" / "wiki-conventions.md"), s),
    }
    for path in sorted((root / "templates" / "wiki").glob("*.md")):
        files[f"wiki/templates/{path.name}"] = _read(path)
    return {k: files[k].encode("utf-8") for k in sorted(files)}


def retired():
    data = yamlio.load_text_strict(_read(compat.PLUGIN_ROOT / "templates" / "retired.yaml"))
    return list(data["retired"])
