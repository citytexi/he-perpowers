"""화면 모델을 읽기 전용 산출물로 그리는 렌더러. 백엔드는 BACKENDS에 이름으로 등록한다."""

# 출력 바이트를 바꾸는 변경은 이 값을 올리고 tests/screen-spec/renderer-versions.txt에 줄을 더한다.
RENDERER_VERSION = "0.1.0"
DEFAULT_FORMAT = "html-viewer"

# 형식 이름 -> 백엔드. 백엔드를 구현한 모듈이 여기에 더한다.
BACKENDS = {}
