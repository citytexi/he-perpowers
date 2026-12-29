"""노출 계산은 model/visibility.py로 옮겼다(디자인 준비 검사와 렌더러가 함께 쓴다). 이전 이름을 위해 다시 내보낸다."""
from ..model.visibility import HIDDEN, SHOWN, UNSPECIFIED, compute  # noqa: F401
