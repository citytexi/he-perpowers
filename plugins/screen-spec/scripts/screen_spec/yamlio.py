"""동봉한 PyYAML로 YAML을 읽는다.

대상 저장소 환경에 설치된 PyYAML과 섞이지 않도록 scripts/_vendor 를 경로 맨 앞에 넣고 가져온다.
"""
import sys
from pathlib import Path

_VENDOR = Path(__file__).resolve().parent.parent / "_vendor"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

import yaml  # noqa: E402  (동봉본)

YAMLError = yaml.YAMLError


def load_text(text):
    """YAML 문자열을 읽는다. 안전한 로더만 쓴다."""
    return yaml.safe_load(text)


def load_file(path):
    return load_text(Path(path).read_text(encoding="utf-8"))
