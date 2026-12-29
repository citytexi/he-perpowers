"""옛 형식 화면 모델을 최신 형식으로 메모리에서 바꾼다. 파일은 고치지 않는다."""
import copy

from .schema import SCHEMA_VERSION

# 0.2 요소 종류. 0.1→0.2 변환이 0.1 type을 그대로 둘지 legacy로 바꿀지 정하는 기준이다.
# 최신 종류 목록(schema.ELEMENT_TYPES)과 따로 고정한다. 0.3에서 종류를 더해도 기존 0.1 데이터의 변환 결과가 바뀌지 않게 하기 위해서다.
# 0.2 스키마의 type enum과 같아야 한다(테스트가 맞춰 본다). 이 목록은 바꾸지 않는다.
TYPES_0_2 = ("container", "text", "button", "link", "input", "image", "list", "loading", "icon", "custom")


def _v01_to_v02(new):
    """0.1을 0.2로 바꾼다(새 dict를 제자리에서 고친다). 0.1의 모르는 키(overlay 포함)는 그대로 둔다."""
    new["schema_version"] = "0.2"
    elements = new.get("elements")
    seen = set()  # 앵커·별칭으로 같은 요소가 두 번 있어도 한 번만 바꾼다(deepcopy는 겹침을 그대로 둔다)
    for el in elements if isinstance(elements, list) else []:
        if not isinstance(el, dict) or id(el) in seen:
            continue
        seen.add(id(el))
        if "type" in el and el["type"] not in TYPES_0_2:
            el["legacy_type"] = el["type"]
            el["type"] = "legacy"


def _v02_to_v03(new):
    """0.2를 0.3으로 바꾼다. 0.3은 0.2에 overlay만 더했으므로 schema_version만 바꾼다."""
    new["schema_version"] = "0.3"


def to_latest(model):
    """최신 형식의 새 dict를 돌려준다. 입력은 바꾸지 않는다. 모르는 버전이면 ValueError."""
    version = model.get("schema_version") if isinstance(model, dict) else None
    if version == SCHEMA_VERSION:
        return copy.deepcopy(model)
    if version in ("0.1", "0.2"):
        new = copy.deepcopy(model)
        if version == "0.1":
            _v01_to_v02(new)
        _v02_to_v03(new)
        return new
    raise ValueError(f"변환할 수 없는 schema_version: {version!r}")
