"""동봉한 PyYAML로 YAML을 읽는다.

대상 저장소 환경에 설치된 PyYAML과 섞이지 않도록 scripts/_vendor 를 경로 맨 앞에 넣고 가져온다.
YAML 입출력은 모두 이 모듈을 거친다. 쓰기(dump)가 필요한 이슈는 여기에 함수를 더한다.
"""
import json
import sys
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


def load_file(path):
    return load_text(Path(path).read_text(encoding="utf-8"))


def quote(value):
    """문자열을 큰따옴표 YAML 스칼라로 쓴다.

    따옴표가 없으면 YAML 1.1은 `ON`을 참으로, `2024`를 정수로 읽고, `:`나 `#`이 있으면 구조가 바뀐다.
    JSON 문자열은 YAML 큰따옴표 스칼라와 같은 문법이다.
    """
    return json.dumps(str(value), ensure_ascii=False)


def error_line(exc):
    """예외를 한 줄 메시지로 줄인다. 출력이 한 줄에 위반 하나인 형식을 깨지 않게 한다."""
    text = str(exc).strip().splitlines()
    first = text[0] if text else type(exc).__name__
    return f"{type(exc).__name__}: {first}"
