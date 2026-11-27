"""화면 모델 형식 패키지. 형식 버전, 스키마 문서, 검증기를 소유한다.

lint와 렌더러는 이 패키지를 거쳐 화면 모델을 읽는다. 형식 정본은 플러그인의
schema/screen-model-<버전>.schema.json 이다.
"""
from .schema import ELEMENT_TYPES, READABLE_SCHEMA_VERSIONS, SCHEMA_VERSION, load_schema
from .validate import UnsupportedKeyword, check_schema, validate

__all__ = [
    "ELEMENT_TYPES", "READABLE_SCHEMA_VERSIONS", "SCHEMA_VERSION", "load_schema",
    "UnsupportedKeyword", "check_schema", "validate",
]
