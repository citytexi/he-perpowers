"""화면 모델 형식 버전과 동봉 스키마 문서.

형식 버전의 정본은 이 모듈이다. compat은 여기서 가져다 쓴다.
옛 버전을 READABLE_SCHEMA_VERSIONS에서 빼려면, 그 버전을 메모리에서 새 형식으로 바꾸는 변환기를 먼저 둔다.
"""
import json
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[3]
SCHEMA_DIR = PLUGIN_ROOT / "schema"

# 새로 저장할 때 쓰는 형식 버전과, 읽을 수 있는 형식 버전.
SCHEMA_VERSION = "0.3"
READABLE_SCHEMA_VERSIONS = ("0.1", "0.2", "0.3")
# 동봉 스키마 문서로 구조를 검사하는 형식 버전. 0.1은 lint가 직접 검사한다.
# 새 형식 버전을 더할 때는 스키마 문서를 동봉하고 여기에 더한다.
SCHEMA_CHECKED = ("0.2", "0.3")

# 겹쳐 뜨는 요소 종류(0.3 overlay.kind). 스키마의 $defs/overlay.properties.kind.enum과 같은 순서로 둔다(테스트가 맞춰 본다).
# 종류를 더할 때는 끝에 더한다.
OVERLAY_KINDS = ("dialog", "bottom-sheet", "toast", "snackbar")

# 0.2 요소 종류. 스키마의 $defs/element.properties.type.enum과 같은 순서로 둔다(테스트가 맞춰 본다).
# 종류를 더할 때는 끝에 더한다. 기존 종류의 뜻은 바꾸지 않는다.
ELEMENT_TYPES = ("container", "text", "button", "link", "input", "image", "list", "loading", "icon", "custom")

_CACHE = {}


def schema_path(version=SCHEMA_VERSION):
    return SCHEMA_DIR / f"screen-model-{version}.schema.json"


def load_schema(version=SCHEMA_VERSION):
    """동봉 스키마 문서를 읽는다. 프로세스 안에서 캐시하므로 돌려받은 dict를 고치지 않는다.

    `$schema` 값은 식별자일 뿐이고 네트워크로 읽지 않는다.
    """
    if version not in _CACHE:
        _CACHE[version] = json.loads(schema_path(version).read_text(encoding="utf-8"))
    return _CACHE[version]
