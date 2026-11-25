"""플러그인 버전과 대상 저장소 데이터의 호환성 검사.

`raw/`는 고칠 수 없다. 그래서 플러그인은 `raw/`에 남은 모든 옛 schema_version을
계속 읽을 수 있어야 하고, 대상 저장소 파일을 고쳐서 버전을 맞추지 않는다.
"""
import json
import re
from pathlib import Path

from . import yamlio

PLUGIN_ROOT = Path(__file__).resolve().parents[2]

# 설정 파일 형식 버전. 설정 키의 뜻이 바뀌면 올린다.
CONFIG_VERSION = 1
READABLE_CONFIG_VERSIONS = (1,)

# 화면 모델 형식 버전(문자열). 새로 저장할 때 쓰는 값과, 읽을 수 있는 값.
# 옛 버전을 이 목록에서 빼려면, 그 버전을 메모리에서 새 형식으로 바꾸는 변환기를 먼저 둔다.
SCHEMA_VERSION = "0.1"
READABLE_SCHEMA_VERSIONS = ("0.1",)

CONFIG_FILE = "screen-spec.config.yaml"

ERROR = "오류"
WARNING = "경고"

_SCHEMA_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")


def plugin_version():
    manifest = PLUGIN_ROOT / ".claude-plugin" / "plugin.json"
    return json.loads(manifest.read_text(encoding="utf-8"))["version"]


def _schema_key(value):
    m = _SCHEMA_RE.match(value)
    return (int(m.group(1)), int(m.group(2))) if m else None


def check_config(root):
    """설정 파일의 config_version을 검사한다. (수준, 경로, 메시지) 목록을 돌려준다."""
    path = Path(root) / CONFIG_FILE
    if not path.exists():
        return [(ERROR, CONFIG_FILE, "설정 파일이 없다. 먼저 `screen-spec init`을 실행한다")]
    try:
        cfg = yamlio.load_file(path)
    except yamlio.YAMLError as exc:
        return [(ERROR, CONFIG_FILE, f"YAML을 읽을 수 없다: {exc}")]
    if not isinstance(cfg, dict):
        return [(ERROR, CONFIG_FILE, "최상위가 매핑이 아니다")]
    version = cfg.get("config_version")
    if not isinstance(version, int) or isinstance(version, bool):
        return [(ERROR, CONFIG_FILE, "config_version이 정수가 아니다")]
    if version > CONFIG_VERSION:
        return [(ERROR, CONFIG_FILE,
                 f"config_version {version}은 이 플러그인({plugin_version()})이 모르는 버전이다. "
                 "플러그인을 업데이트한다")]
    if version not in READABLE_CONFIG_VERSIONS:
        return [(ERROR, CONFIG_FILE,
                 f"config_version {version}은 이 플러그인이 더 이상 읽지 않는다. "
                 "설정 파일을 docs/screen-spec/install.md의 형식으로 옮긴다")]
    return []


def check_schema_value(value, rel):
    """화면 모델 하나의 schema_version 값을 검사한다."""
    if not isinstance(value, str):
        return [(ERROR, rel, "schema_version이 문자열이 아니다. 따옴표로 감싼다(예: \"0.1\")")]
    key = _schema_key(value)
    if key is None:
        return [(ERROR, rel, f"schema_version {value!r} 형식이 `<숫자>.<숫자>`가 아니다")]
    if value in READABLE_SCHEMA_VERSIONS:
        return []
    newest = max(_schema_key(v) for v in READABLE_SCHEMA_VERSIONS)
    if key > newest:
        return [(ERROR, rel,
                 f"schema_version {value}은 이 플러그인({plugin_version()})이 모르는 버전이다. "
                 "플러그인을 업데이트한다")]
    return [(ERROR, rel,
             f"schema_version {value}을 읽을 수 없다. 이 플러그인은 {', '.join(READABLE_SCHEMA_VERSIONS)}만 읽는다. "
             "raw/ 파일은 고칠 수 없으므로 플러그인에 변환기가 필요하다. 이슈로 알린다")]


def check_models(root):
    root = Path(root)
    issues = []
    for path in sorted((root / "raw").glob("*/*/*.screen.yaml")):
        rel = path.relative_to(root).as_posix()
        try:
            model = yamlio.load_file(path)
        except yamlio.YAMLError as exc:
            issues.append((ERROR, rel, f"YAML을 읽을 수 없다: {exc}"))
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
    return issues + check_models(root)
