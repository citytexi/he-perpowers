"""플러그인 버전과 대상 저장소 데이터의 호환성 검사.

`raw/`는 고칠 수 없다. 그래서 플러그인은 `raw/`에 남은 모든 옛 schema_version을
계속 읽을 수 있어야 하고, 대상 저장소 파일을 고쳐서 버전을 맞추지 않는다.
"""
import json
import re
from pathlib import Path
from typing import NamedTuple

from . import yamlio

PLUGIN_ROOT = Path(__file__).resolve().parents[2]

# 설정 파일 형식 버전. 필수 키를 더하거나 키의 뜻이 바뀌면 올린다(docs/install.md).
CONFIG_VERSION = 1
READABLE_CONFIG_VERSIONS = (1,)

# 화면 모델 형식 버전(문자열). 새로 저장할 때 쓰는 값과, 읽을 수 있는 값.
# 정본은 `model/schema.py`다. 이 모듈은 같은 이름으로 가져다 쓴다.
# 옛 버전을 읽을 수 있는 목록에서 빼려면, 그 버전을 메모리에서 새 형식으로 바꾸는 변환기를 먼저 둔다.
from .model.schema import READABLE_SCHEMA_VERSIONS, SCHEMA_VERSION  # noqa: E402,F401

CONFIG_FILE = "screen-spec.config.yaml"

# 위반 수준 문자열. 정본은 `levels.py`다(렌더러 원본 해시에 든다). 이 모듈은 같은 이름으로 가져다 쓴다.
from .levels import ERROR, NOTE, WARNING  # noqa: E402,F401

# 자릿수를 제한한다. 아주 긴 숫자는 int 변환(파이썬 자릿수 제한)에서 예외가 나지 않고 형식 오류가 된다
_SCHEMA_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def plugin_version():
    manifest = PLUGIN_ROOT / ".claude-plugin" / "plugin.json"
    return json.loads(manifest.read_text(encoding="utf-8"))["version"]


def schema_key(value):
    m = _SCHEMA_RE.fullmatch(value) if isinstance(value, str) else None
    return (int(m.group(1)), int(m.group(2))) if m else None


_VERSION_RE = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def version_key(v):
    """플러그인 버전 "X.Y.Z"를 (X, Y, Z)로 바꾼다. 형식이 아니면 None."""
    m = _VERSION_RE.fullmatch(v) if isinstance(v, str) else None
    return tuple(int(g) for g in m.groups()) if m else None


def is_newer(v, than):
    """v가 than보다 새 버전인가. v를 읽을 수 없으면 True(모르는 것은 더 새것으로 본다)."""
    a = version_key(v)
    if a is None:
        return True
    b = version_key(than)
    return b is not None and a > b


def load_config(root):
    """설정을 읽는다. (설정 dict 또는 None, 문제 목록)을 돌려준다."""
    path = Path(root) / CONFIG_FILE
    if not path.is_file():
        return None, [(ERROR, CONFIG_FILE, "설정 파일이 없다. 먼저 `screen-spec init`을 실행한다")]
    try:
        cfg = yamlio.load_file(path)
    except yamlio.READ_ERRORS as exc:
        return None, [(ERROR, CONFIG_FILE, f"설정 파일을 읽을 수 없다: {yamlio.error_line(exc)}")]
    if not isinstance(cfg, dict):
        return None, [(ERROR, CONFIG_FILE, "설정 파일의 최상위가 매핑이 아니다")]
    return cfg, []


LEGACY_KEYS = {("wiki", "privacy_policy"): "wiki.private_pages, wiki.mask_names"}


# check_config가 내는 위반의 종류. 호출하는 쪽은 메시지 글이 아니라 이 코드로 고른다
CODE_READ = "config_read"
CODE_VERSION = "config_version"
CODE_APPS = "config_apps"
CODE_LEGACY = "config_legacy_key"


class Finding(NamedTuple):
    level: str
    path: str
    message: str
    code: str


def config_findings(root):
    """설정 파일의 config_version, apps, 없어진 키를 검사한다. Finding(수준, 경로, 메시지, 코드) 목록."""
    cfg, issues = load_config(root)
    if cfg is None:
        return [Finding(*i, CODE_READ) for i in issues]
    version = cfg.get("config_version")
    if not isinstance(version, int) or isinstance(version, bool):
        return [Finding(ERROR, CONFIG_FILE, "config_version이 정수가 아니다", CODE_VERSION)]
    if version > CONFIG_VERSION:
        return [Finding(ERROR, CONFIG_FILE,
                        f"config_version {version}은 이 플러그인({plugin_version()})이 모르는 버전이다. "
                        "플러그인을 업데이트한다", CODE_VERSION)]
    if version not in READABLE_CONFIG_VERSIONS:
        return [Finding(ERROR, CONFIG_FILE,
                        f"config_version {version}은 이 플러그인이 더 이상 읽지 않는다. "
                        "설정 파일을 플러그인 문서 docs/install.md의 형식으로 직접 옮긴다", CODE_VERSION)]
    apps = cfg.get("apps")
    if not isinstance(apps, dict) or not apps or not all(isinstance(k, str) for k in apps):
        return [Finding(ERROR, CONFIG_FILE, "apps가 앱 이름(문자열)을 키로 하는 매핑이 아니다", CODE_APPS)]
    findings = []
    for (section, key), new in LEGACY_KEYS.items():
        if isinstance(cfg.get(section), dict) and key in cfg[section]:
            findings.append(Finding(WARNING, CONFIG_FILE,
                                    f"{section}.{key}는 없어진 키다. {new}로 옮긴다. 옛 값이 true였으면 두 키를 확인한다",
                                    CODE_LEGACY))
    return findings


def check_config(root):
    """(수준, 경로, 메시지) 목록. 코드가 필요하면 config_findings를 쓴다."""
    return [f[:3] for f in config_findings(root)]


def check_schema_value(value, rel):
    """화면 모델 하나의 schema_version 값을 검사한다. #6 lint도 이 함수를 쓴다."""
    if not isinstance(value, str):
        return [(ERROR, rel, "schema_version이 문자열이 아니다. 따옴표로 감싼다(예: \"0.1\")")]
    key = schema_key(value)
    if key is None:
        return [(ERROR, rel, f"schema_version {value!r}의 형식이 `<숫자>.<숫자>`가 아니다")]
    if value in READABLE_SCHEMA_VERSIONS:
        return []
    newest = max(schema_key(v) for v in READABLE_SCHEMA_VERSIONS)
    if key > newest:
        return [(ERROR, rel,
                 f"schema_version {value}은 이 플러그인({plugin_version()})이 모르는 버전이다. "
                 "플러그인을 업데이트한다")]
    return [(ERROR, rel,
             f"schema_version {value}을 읽을 수 없다. 이 플러그인은 {', '.join(READABLE_SCHEMA_VERSIONS)}만 읽는다. "
             "raw/ 파일은 고칠 수 없으므로 플러그인에 변환기가 필요하다. 플러그인 저장소에 이슈를 연다")]


def model_paths(root, apps):
    """설정의 앱 폴더 아래 화면 모델 경로. storage-rules §3 깊이(raw/<앱>/<화면 폴더>/)만 본다."""
    root = Path(root)
    paths = []
    for app in sorted(apps):
        paths.extend((root / "raw" / app).glob("*/*.screen.yaml"))
    return sorted(paths)


def check_models(root, apps):
    root = Path(root)
    issues = []
    for path in model_paths(root, apps):
        rel = path.relative_to(root).as_posix()
        try:
            model = yamlio.load_file(path)
        except yamlio.READ_ERRORS as exc:
            issues.append((ERROR, rel, f"화면 모델을 읽을 수 없다: {yamlio.error_line(exc)}"))
            continue
        if not isinstance(model, dict) or "schema_version" not in model:
            issues.append((ERROR, rel, "schema_version이 없다"))
            continue
        issues.extend(check_schema_value(model["schema_version"], rel))
    return issues


def check(root):
    issues = check_config(root)
    if any(level == ERROR for level, _, _ in issues):
        return issues
    cfg, _ = load_config(root)
    return issues + check_models(root, cfg["apps"])
