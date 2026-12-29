"""위반 수준 문자열. lint 출력 첫 칸과 뷰어 검사 패널이 이 값을 그대로 쓴다.

뷰어 출력 바이트를 정하므로 렌더러 원본 해시 목록(tests/screen-spec/renderer-versions.txt 머리 주석)에 들어 있다.
값을 바꾸면 RENDERER_VERSION을 올린다. compat이 같은 이름으로 다시 내보낸다.
"""
ERROR = "오류"
WARNING = "경고"
NOTE = "참고"      # lint.run(notes=True)일 때만 남는다(PR 2에서 --notes로 노출). 종료 코드에 세지 않는다
