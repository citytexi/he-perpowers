"""생성 목록 파일(wiki/.screen-spec-generated.yaml) 입출력.

목록 파일은 sync가 쓴 생성 파일의 경로·해시·플러그인 버전을 적는다. 사람이 고치지 않는다.
모르는 최상위 키와 항목 키는 읽고 다시 쓸 때 그대로 남긴다(더 새 플러그인이 쓴 파일을 깨지 않는다).
"""
import hashlib
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from . import compat, fsutil, yamlio

MANIFEST = "wiki/.screen-spec-generated.yaml"
MANIFEST_VERSION = 1
HEADER = "# screen-spec sync가 관리한다. 고치지 않는다"
# 목록 파일 크기 상한. 생성 파일 수십 개의 항목은 수 KiB다
MAX_BYTES = 1024 * 1024

# 따옴표 없이 쓸 수 있는 경로 키. 슬래시가 있어야 `null`·`true` 같은 예약어와 겹치지 않는다
_PLAIN_KEY = re.compile(r"[^\W\d_][\w./-]*")


class ManifestError(Exception):
    """목록 파일을 읽을 수 없다. 메시지는 한 줄이다."""


@dataclass
class Manifest:
    version: int
    files: dict = field(default_factory=dict)   # 경로(NFC) → 항목 매핑
    extra: dict = field(default_factory=dict)   # 모르는 최상위 키

    @property
    def newer(self):
        """이 플러그인이 모르는 더 새 형식인가. 그러면 files는 읽을 수 있는 경로 키만 담고 값은 보지 않는다."""
        return self.version > MANIFEST_VERSION


def empty():
    return Manifest(version=MANIFEST_VERSION, files={}, extra={})


def lf_sha256(data):
    """CRLF를 LF로 바꾼 뒤 sha256 hex. Windows autocrlf 체크아웃에서도 해시가 같다."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def written_by_newer(entry, version):
    """항목이 이 플러그인(version)보다 새 플러그인이 쓴 것인가(설계 5.2 행 1). 항목이 없으면 False."""
    return entry is not None and compat.is_newer(entry.get("plugin_version"), version)


# plugin_version을 읽을 수 없는 항목의 안내. 더 새 플러그인의 것으로 보는 판정(written_by_newer)은 같다
UNREADABLE_VERSION = ("목록 항목의 plugin_version을 읽을 수 없다. 더 새 플러그인이 쓴 것으로 보고 건드리지 않는다. "
                      "플러그인을 업데이트하거나 목록 파일을 git에서 되살린다")


def hand_edited_fix(rel):
    """사람이 고친 생성 파일을 맞추는 방법. lint WK-09와 sync 행 5가 같은 문장을 쓴다.

    sync --force는 HEAD에 커밋된 내용과 같은 파일만 덮어쓰므로, 커밋 전이면 git에서 되돌린 뒤 sync를 실행한다.
    """
    return (f"고친 내용을 conventions.local.md·templates.local/로 옮긴다. 그다음 커밋 전이면 `git checkout -- {rel}`로 "
            "되돌리고 `screen-spec sync`를, 커밋했으면 `screen-spec sync --force`를 실행한다")


def version_unreadable(entry):
    """항목의 plugin_version이 `X.Y.Z` 형식이 아닌가. 항목이 없으면 False."""
    return entry is not None and compat.version_key(entry.get("plugin_version")) is None


# 묘비 항목의 표시 키. 은퇴한 생성 파일을 지운 뒤에도 항목을 {plugin_version, retired: true}로 남긴다.
# 그 파일을 아직 만드는 옛 플러그인은 항목이 더 새 버전이라 행 1에 걸려 파일을 되살리지 않는다(설계 5.2)
RETIRED = "retired"


def tombstone(version):
    """version이 은퇴시킨 생성 파일의 묘비 항목."""
    return {"plugin_version": version, RETIRED: True}


def is_tombstone(entry):
    return isinstance(entry, dict) and entry.get(RETIRED) is True


def live(entry):
    """묘비 항목이면 None, 아니면 entry. 묘비는 파일을 쓴 기록이 아니므로 행 2~6에서는 항목이 없는 것으로 본다."""
    return None if is_tombstone(entry) else entry


def written_entry(entry, data, version, config_sha256=None):
    """data를 version으로 쓰거나 등록한 뒤의 항목. 모르는 항목 키는 남긴다. config_sha256은 설정 의존 파일만 준다.

    묘비 항목이던 경로(은퇴했다가 다시 생성 파일이 된 경로)는 묘비 표시를 뗀다.
    """
    want = dict(entry or {})
    want.pop(RETIRED, None)
    want.update(plugin_version=version, sha256=lf_sha256(data))
    if config_sha256 is not None:
        want["config_sha256"] = config_sha256
    return want


def load(root):
    """목록 파일을 읽는다. 없으면 None. 심볼릭 링크·일반 파일이 아닌 것·너무 큰 파일·앵커와 별칭은 ManifestError."""
    path = Path(root) / MANIFEST
    try:
        raw = fsutil.read_regular(path, MAX_BYTES)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except fsutil.NotRegularFile as exc:
        raise ManifestError(str(exc)) from None
    except OSError as exc:
        raise ManifestError(yamlio.error_line(exc)) from None
    try:
        data = yamlio.load_text_no_alias(raw.decode("utf-8"))
    except yamlio.READ_ERRORS as exc:
        raise ManifestError(yamlio.error_line(exc)) from None
    if not isinstance(data, dict):
        raise ManifestError("목록 파일의 최상위가 매핑이 아니다")
    # 버전을 모양보다 먼저 본다. 더 새 형식은 files 모양이 달라도 읽기 오류가 아니라 "플러그인 업데이트 필요"다
    version = data.get("manifest_version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise ManifestError("manifest_version이 정수가 아니다")
    if version > MANIFEST_VERSION:
        return Manifest(version=version, files=_readable_paths(data.get("files")), extra={})
    if not _string_keys(data):
        # 다시 쓸 때 키 정렬이 str과 다른 형을 비교하지 못한다. 손으로 고친 파일로 보고 읽지 않는다
        raise ManifestError("매핑 키가 문자열이 아닌 곳이 있다")
    if not _json_values(data):
        # 모르는 값도 다시 쓸 때 그대로 남겨야 한다. JSON 흐름 문법으로 같은 값이 되지 않는 값은 읽지 않는다
        raise ManifestError("다시 쓰면 값이 바뀌는 값(날짜, 이진, NaN·무한대 등)이 있다")
    files = data.get("files")
    if files is None:
        files = {}
    if not isinstance(files, dict):
        raise ManifestError("files가 매핑이 아니다")
    out = {}
    for key, entry in files.items():
        if not isinstance(key, str) or not isinstance(entry, dict):
            raise ManifestError("files 항목이 `경로: 매핑` 형식이 아니다")
        nfc = unicodedata.normalize("NFC", key)
        if nfc in out:
            raise ManifestError(f"files에 같은 경로가 두 번 있다(NFC 기준): {nfc!r}")
        out[nfc] = entry
    extra = {k: v for k, v in data.items() if k not in ("manifest_version", "files")}
    return Manifest(version=version, files=out, extra=extra)


def _readable_paths(files):
    """더 새 형식의 files에서 경로로 읽히는 키만 NFC로 모은다(값은 빈 매핑). lint가 생성 파일 분류에 쓴다."""
    if not isinstance(files, dict):
        return {}
    return {unicodedata.normalize("NFC", k): {} for k in files if isinstance(k, str)}


def _json_values(value):
    if isinstance(value, dict):
        return all(_json_values(v) for v in value.values())
    if isinstance(value, list):
        return all(_json_values(v) for v in value)
    if isinstance(value, float):
        return math.isfinite(value)
    return value is None or isinstance(value, (str, bool, int))


# JSON 문자열 안에 그대로 두면 YAML이 다시 읽지 못하거나(C1 제어 문자, 서로게이트, 비문자) 줄을 나누는 글자
_ESCAPE = re.compile("[\x7f-\x9f\u2028\u2029\ud800-\udfff\ufffe\uffff]")


def _json(value):
    """한 줄 JSON(키 정렬). 한글은 그대로 두고 위 글자만 \\uXXXX로 쓴다. 다시 읽으면 같은 값이다."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
    return _ESCAPE.sub(lambda m: "\\u%04x" % ord(m.group()), text)


def _string_keys(value):
    if isinstance(value, dict):
        return all(isinstance(k, str) and _string_keys(v) for k, v in value.items())
    if isinstance(value, list):
        return all(_string_keys(v) for v in value)
    return True


def _key(key):
    return key if _PLAIN_KEY.fullmatch(key) and "/" in key else _json(str(key))


def dumps(m):
    """결정적으로 직렬화한다. 항목은 NFC 경로 순, 모르는 최상위 키는 files 뒤에 키 순."""
    lines = [HEADER, f"manifest_version: {m.version}", "files:"]
    files = {unicodedata.normalize("NFC", k): v for k, v in m.files.items()}
    for key in sorted(files):
        lines.append(f"  {_key(key)}: {_json(files[key])}")
    if not files:
        lines[-1] = "files: {}"
    for key in sorted(m.extra):
        lines.append(f"{_key(key) if '/' in key else _json(str(key))}: {_json(m.extra[key])}")
    return "\n".join(lines) + "\n"
