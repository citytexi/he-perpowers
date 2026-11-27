"""옛 형식 화면 모델을 최신 형식으로 메모리에서 바꾼다. 파일은 고치지 않는다."""
import copy

from .schema import ELEMENT_TYPES, SCHEMA_VERSION


def to_latest(model):
    """최신 형식의 새 dict를 돌려준다. 입력은 바꾸지 않는다. 모르는 버전이면 ValueError."""
    version = model.get("schema_version") if isinstance(model, dict) else None
    if version == SCHEMA_VERSION:
        return copy.deepcopy(model)
    if version == "0.1":
        new = copy.deepcopy(model)
        new["schema_version"] = SCHEMA_VERSION
        elements = new.get("elements")
        for el in elements if isinstance(elements, list) else []:
            if isinstance(el, dict) and "type" in el and el["type"] not in ELEMENT_TYPES:
                el["legacy_type"] = el["type"]
                el["type"] = "legacy"
        return new
    raise ValueError(f"변환할 수 없는 schema_version: {version!r}")
