"""동봉한 PyYAML로 YAML을 읽는다.

대상 저장소 환경에 설치된 PyYAML과 섞이지 않도록 scripts/_vendor 를 경로 맨 앞에 넣고 가져온다.
YAML 입출력은 모두 이 모듈을 거친다. 쓰기(dump)가 필요한 이슈는 여기에 함수를 더한다.
"""
import json
import sys
import unicodedata
from pathlib import Path

_VENDOR = Path(__file__).resolve().parent.parent / "_vendor"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

import yaml  # noqa: E402  (동봉본)

YAMLError = yaml.YAMLError

# 파일을 읽다 날 수 있는 오류. 파일 하나의 오류로 보고하고 다음 파일로 넘어가기 위해 함께 잡는다.
READ_ERRORS = (yaml.YAMLError, UnicodeDecodeError, OSError, RecursionError, ValueError)


def load_text(text):
    """YAML 문자열을 읽는다. 안전한 로더만 쓴다."""
    return yaml.safe_load(text)


class DuplicateKeyError(yaml.constructor.ConstructorError):
    """한 매핑 안에 같은 키가 두 번 있다. PyYAML은 뒤 값으로 조용히 덮어쓴다."""


_MERGE_TAG = "tag:yaml.org,2002:merge"


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader와 같되 매핑의 중복 키를 오류로 본다. 병합 키(`<<`)가 가져온 키를 덮는 것은 허용한다."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for key_node, _ in node.value:
                if key_node.tag == _MERGE_TAG:
                    continue
                key = self.construct_object(key_node, deep=True)
                if isinstance(key, str):
                    key = unicodedata.normalize("NFC", key)
                try:
                    if key in seen:
                        line = key_node.start_mark.line + 1
                        raise DuplicateKeyError(None, None, f"중복 키 {key!r}({line}행)", key_node.start_mark)
                    seen.add(key)
                except TypeError:  # 해시할 수 없는 키는 SafeLoader가 따로 보고한다
                    pass
        return super().construct_mapping(node, deep=deep)


class AliasError(yaml.composer.ComposerError):
    """앵커(`&`)나 별칭(`*`)이 있다. 기계가 쓰는 파일에는 없으므로 거부한다(별칭 폭탄도 여기서 멈춘다)."""


class _NoAliasLoader(_StrictLoader):
    """_StrictLoader와 같되 앵커와 별칭을 만나면 곧바로 AliasError를 낸다."""

    def compose_node(self, parent, index):
        event = self.peek_event()
        if isinstance(event, yaml.AliasEvent) or getattr(event, "anchor", None) is not None:
            raise AliasError(None, None, "앵커·별칭(&, *)은 쓰지 않는다", event.start_mark)
        return super().compose_node(parent, index)


def load_text_no_alias(text):
    """load_text_strict와 같되 앵커·별칭이 있으면 AliasError를 낸다. 목록 파일처럼 기계가 쓰는 파일에 쓴다."""
    return yaml.load(text, Loader=_NoAliasLoader)  # noqa: S506 - SafeLoader 하위 클래스


def load_text_strict(text):
    """load_text와 같되 중복 키가 있으면 DuplicateKeyError(키와 행 번호)를 낸다. lint가 쓴다."""
    return yaml.load(text, Loader=_StrictLoader)  # noqa: S506 - SafeLoader 하위 클래스


def load_file(path):
    return load_text(Path(path).read_text(encoding="utf-8"))


def quote(value):
    """문자열을 큰따옴표 YAML 스칼라로 쓴다.

    따옴표가 없으면 YAML 1.1은 `ON`을 참으로, `2024`를 정수로 읽고, `:`나 `#`이 있으면 구조가 바뀐다.
    JSON 문자열은 YAML 큰따옴표 스칼라와 같은 문법이다.
    """
    return json.dumps(str(value), ensure_ascii=False)


def dump_flow(value):
    """값을 한 줄 흐름 문법으로 쓴다. 키를 정렬하므로 같은 값은 항상 같은 줄이 된다.

    JSON은 YAML 흐름 문법의 부분집합이라 load_text로 그대로 읽힌다.
    """
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def error_line(exc):
    """예외를 한 줄 메시지로 줄인다. 출력이 한 줄에 위반 하나인 형식을 깨지 않게 한다."""
    text = str(exc).strip().splitlines()
    first = text[0] if text else type(exc).__name__
    return f"{type(exc).__name__}: {first}"
