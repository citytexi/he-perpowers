"""겹쳐 뜨는 요소(overlay) 판정과 종류 이름의 정본. 와이어프레임, 패널, 비교가 모두 여기를 쓴다."""
from ..model.schema import SCHEMA_CHECKED

# 종류 -> 표시 이름. model/schema.py의 OVERLAY_KINDS와 같은 순서로 둔다(테스트가 맞춰 본다). 종류를 더할 때는 끝에 더한다.
KIND_LABELS = {"dialog": "다이얼로그", "bottom-sheet": "바텀시트", "toast": "토스트", "snackbar": "스낵바"}


def of(inp):
    """{최상위 요소 ID: overlay 매핑}. 모델 순서이고, 뒤에 있는 것이 위에 뜬다.

    동봉 스키마로 검사하지 않는 버전(0.1)의 overlay는 뜻이 정해지지 않은 키라 겹침으로 읽지 않는다.
    """
    if inp.schema_version not in SCHEMA_CHECKED:
        return {}
    els = inp.norm.elements
    return {eid: els[eid]["overlay"] for eid in inp.norm.siblings.get(None, ()) if "overlay" in els[eid]}
