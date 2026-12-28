"""JS 테스트가 jsdom에서 여는 뷰어 HTML을 만든다. 사용: python3 render_fixtures.py <출력 폴더>

inspect.html  비교 가능한 두 번째 버전(test_render_html.second_input)
first.html    첫 버전(직전 버전이 없어 비교 불가)
missing.html  직전 버전에만 empty 상태가 있는 버전(test_missing_cell_starts_hidden과 같은 입력)
diff.html     비교 전용 페이지(screen-spec diff CLI가 쓴 .diff.html)
list.html     inspect.html 모델에 목록 요소 하나를 더한 버전(비교 가능)
index.html    화면 목록(test_render_html.ENTRIES: 앱 둘, 현행, 그리지 못함, 버전 셋)
removed.html  v0.1.0에서 status-message를 지운 버전(비교 모드에 삭제된 요소가 있다)
moved.html    직전 버전 outer > feedback-area > status-message, 지금 버전은 status-message를 지우고 outer(> feedback-area)를 brand-area 아래로 옮긴 버전
layout.html   흐름 바 줄이 많고(진입 6·진출 6, 조건 없는 줄·긴 조건 포함) icon·loading 요소가 있는 버전(브라우저 배치 테스트용)
states.html   상태 16개(검사 경고도 많다). 왼쪽 패널 섹션 스크롤 브라우저 테스트용
longname.html 상태가 하나뿐이고(전이 없음) 이름이 80자인 버전. 전이도 글자 크기·줄바꿈 브라우저 테스트용
longlabel.html 본문의 가로·세로·겹침 컨테이너마다 끊을 수 없는 60자 문구를 든 요소 여섯(LONG_LABEL_ELS)이 있는 버전(브라우저 배치 테스트용)
overlay.html  겹쳐 뜨는 요소 넷이 있는 H-001 v0.1.0(비교 가능. 직전 버전에는 overlay가 없다)
overlay-removed.html  overlay.html에서 delete-dialog를 지운 H-001 v0.2.0(비교 모드에 삭제된 겹침 요소가 있다)
overlay-plain.html  overlay.html의 v0.1.0에서 overlay만 뺀 버전(본문 배치 비교용)
overlay-long.html   overlay.html의 v0.1.0에 본문 요소 30개(sort 상태 제외)와 시트 버튼 20개를 더하고, 본문·다이얼로그·토스트·스낵바(버튼, 링크)에 끊을 수 없는 200자 문구를 넣고
                    스낵바를 가로 배치로 바꾼 버전(브라우저 배치 테스트용)
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS))
import lintcase  # noqa: E402
from overlaycase import HDIR, model_text, overlay_input, stem  # noqa: E402
sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from lintcase import CLI, FIXTURE02, M2, STEM02, bump, make_repo, with_v010  # noqa: E402
from screen_spec.render.html_viewer import render_index, render_screen  # noqa: E402
from test_render_data import collect  # noqa: E402
from test_render_html import ENTRIES, second_input  # noqa: E402

DIFF_HTML = "build/screens/sample/A-001_스플래시/A-001-비교-v0.0.1-v0.1.0.diff.html"


def missing_input():
    added = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 빈 상태 추가 | `+empty` |",
                 model_sub=[("states:\n", "states:\n  - id: empty\n    kind: empty\n")], base=with_v010())
    removed = bump("v0.1.2", "| v0.1.2 | 2026-11-29 | 빈 상태 삭제 | `-empty` |",
                   model_sub=[("  - id: empty\n    kind: empty\n", "")], base=added)
    return collect(removed).inputs[3]


# feedback-area 자식 끝(retry-button 앞)에 넣는 목록 요소
LIST_EL = """      - id: todo-list
        type: list
        visible_in: [check-failed, offline]
        item:
          id: todo-row
          type: text
          visible_in: [check-failed, offline]
          props:
            text: 항목
"""


def list_input():
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    anchor = "      - id: retry-button\n"
    assert model.count(anchor) == 1
    return collect(with_v010({M2: model.replace(anchor, LIST_EL + anchor)})).inputs[1]


def layout_input():
    """흐름 바 진입 6줄·진출 6줄(각 셋째는 조건 없음, 진출 하나는 조건 글이 길다)과 brand-area 끝의 icon·loading."""
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    flow_start, flow_end = model.index("entry:\n"), model.index("elements:\n")
    long_when = "앱 버전이 지원 범위이고 로그인 토큰이 유효하며 약관 동의와 권한 안내가 모두 끝난 상태에서 서버 점검 공지도 없고 네트워크도 안정적이어서 바로 홈으로 이동함"
    # 조건 없는 줄은 when: ''로 만든다(빈 문자열은 모델 검사를 통과하고, 뷰어는 .ss-flow-when 없이 그린다. #91 정렬 회귀가 이 경로였다)
    entry = ["entry:\n"]
    for when in ["앱 아이콘으로 실행", "푸시 알림으로 실행", "", "딥링크로 실행", "위젯으로 실행", "다른 앱에서 실행"]:
        entry.append(f"  - when: {when!r}\n    from: [external]\n" if when == "" else f"  - when: {when}\n    from: [external]\n")
    out = ["next:\n"]
    for to, when in [("H-001", long_when), ("A-002", "로그인 토큰이 없거나 만료됨"), ("A-003", ""),
                     ("B-001", "앱 버전이 지원 범위 밖임"), ("B-002", "서버 점검 중임"), ("C-001", "첫 실행임")]:
        out.append(f"  - when: {when!r}\n    " if when == "" else f"  - when: {when}\n    ")
        out.append(f"to: [{to}]\n    transition: replace\n")
    anchor = "          animation: {kind: lottie, duration_ms: 3500, loop: false}\n"
    assert model.count(anchor) == 1
    extra = """      - id: next-icon
        type: icon
        visible_in: [default, loading, check-failed, offline]
        props:
          name: chevron-right
      - id: wait-indicator
        type: loading
        visible_in: [default, loading, check-failed, offline]
        props:
          indicator: spinner
"""
    model = model[:flow_start] + "".join(entry) + "".join(out) + model[flow_end:]
    model = model.replace(anchor, anchor + extra)
    return collect(with_v010({M2: model})).inputs[1]


def states_input():
    """fixture 상태 4개 뒤에 step-05~step-16을 더해 16개. 안내를 채우지 않아 검사 경고도 함께 늘어난다."""
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    anchor = "states:\n"
    start = model.index(anchor) + len(anchor)
    end = start
    for line in model[start:].splitlines(True):
        if line.strip() and not line.startswith(" "):
            break
        end += len(line)
    extra = "".join(f"  - id: step-{n:02d}\n    kind: empty\n    description: 단계 {n}\n"
                    f"    transitions:\n      - when: 다음 화면으로 이동\n        to: next\n" for n in range(5, 17))
    out = collect(with_v010({M2: model[:end] + extra + model[end:]})).inputs[1]
    assert len(out.states) == 16
    return out


LONG_STATE = ("s" + "-long-state-name" * 5)[:80]


def longname_input():
    """상태가 LONG_STATE 하나뿐이고 전이가 없는 버전."""
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    model = model[:model.index("states:\n")]
    model = re.sub(r"visible_in: \[.*\]", f"visible_in: [{LONG_STATE}]", model)
    model, n = re.subn(r"          text:\n(?:            .*\n)+", "          text: 안내\n", model)
    assert n == 1
    out = collect(with_v010({M2: model + f"states:\n  - id: {LONG_STATE}\n    kind: default\n    description: 하나\n"})).inputs[1]
    assert len(out.states) == 1
    return out


# (이름, 종류, 문구가 드는 속성)
LONG_LABEL_ELS = [("text", "text", "text"), ("button", "button", "label"), ("link", "link", "label"),
                  ("input", "input", "label"), ("icon", "icon", "name"), ("image", "image", "asset")]


def longlabel_input():
    """요소마다 한 줄에 하나씩 넘칠 수 있게 문구를 60자로 둔다. 컨테이너와 요소는 모든 상태에서 보인다."""
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    visible = "visible_in: [default, loading, check-failed, offline]\n"
    extra = ""
    for direction in ("horizontal", "vertical", "stack"):
        extra += f"  - id: long-{direction}\n    type: container\n    {visible}    layout:\n      direction: {direction}\n    children:\n"
        for name, kind, key in LONG_LABEL_ELS:
            extra += f"      - id: long-{direction}-{name}\n        type: {kind}\n        {visible}        props:\n          {key}: {'w' * 60}\n"
    assert model.count("states:\n") == 1
    return collect(with_v010({M2: model.replace("states:\n", extra + "states:\n")})).inputs[1]


def removed_input():
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    start, end = model.index("      - id: status-message\n"), model.index("      - id: retry-button\n")
    removed = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 상태 문구 삭제 | `-status-message` |",
                   model_sub=[(model[start:end], "")], base=with_v010())
    return collect(removed).inputs[-1]


def moved_input():
    """삭제 요소 status-message의 옛 사슬은 (feedback-area, outer)다. outer는 지금 버전에도 있지만 brand-area 아래로
    옮겨 가서 지금 부모 사슬은 (feedback-area, outer, brand-area)다. 옛 사슬만 칠해야 brand-area가 칠해지지 않는다."""
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    start, end = model.index("  - id: feedback-area\n"), model.index("states:\n")
    feedback = model[start:end]
    indent = lambda text, n: "".join(" " * n + line if line.strip() else line for line in text.splitlines(True))
    outer = "  - id: outer\n    type: container\n    children:\n" + indent(feedback, 4)
    s_start, s_end = outer.index("          - id: status-message\n"), outer.index("          - id: retry-button\n")
    moved = indent(outer[:s_start] + outer[s_end:], 4)
    logo_end = "          animation: {kind: lottie, duration_ms: 3500, loop: false}\n"
    nested = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 피드백 영역을 감쌈 | `+outer` |",
                  model_sub=[(feedback, outer)], base=with_v010())
    moved_in = bump("v0.1.2", "| v0.1.2 | 2026-11-29 | 감싼 영역을 브랜드 영역 아래로 옮김 | `-status-message` `~outer` |",
                    model_sub=[(outer, ""), (logo_end, logo_end + moved)], base=nested)
    return collect(moved_in).inputs[-1]


def overlay_plain_input():
    model, n = re.subn(r"^    overlay:\n(?:      .*\n)+", "", model_text("v0.1.0"), flags=re.M)
    assert n == 4
    return overlay_input("v0.1.0", {HDIR + stem("v0.1.0") + ".screen.yaml": model})


def overlay_long_input():
    """본문 줄은 sort에 넣지 않는다. 그 상태에서는 본문이 짧아서 프레임을 늘리는 것이 시트뿐이다."""
    unbreakable = "a" * 200
    body = "".join(f"  - id: body-line-{n:02d}\n    type: text\n    visible_in: [default, confirm-delete, saved, deleted]\n"
                   f"    props:\n      text: {unbreakable if n == 1 else f'할 일 {n}'}\n" for n in range(1, 31))
    buttons = "".join(f"      - id: sort-option-{n:02d}\n        type: button\n        props:\n          label: 정렬 기준 {n}\n"
                      for n in range(3, 21))
    model = model_text("v0.1.0")
    for old, new in [("  - id: delete-dialog\n", body + "  - id: delete-dialog\n"),
                     ("  - id: saved-toast\n", buttons + "  - id: saved-toast\n"),
                     ("text: 이 할 일을 삭제할까요?", "text: " + unbreakable),
                     ("text: 저장했어요", "text: " + unbreakable),
                     ("label: 되돌리기\n", f"label: {unbreakable}\n      - id: undo-link\n        type: link\n        props:\n          label: {unbreakable}\n"),
                     ("      kind: snackbar\n      blocks_behind: false\n",
                      "      kind: snackbar\n      blocks_behind: false\n    layout:\n      direction: horizontal\n")]:
        assert model.count(old) == 1, old
        model = model.replace(old, new)
    return overlay_input("v0.1.0", {HDIR + stem("v0.1.0") + ".screen.yaml": model})


def diff_html():
    with tempfile.TemporaryDirectory(prefix="ss-js-diff-") as tmp:
        root, _ = make_repo(Path(tmp) / "r", with_v010())
        env = dict(os.environ, **lintcase.GIT_ISOLATION)
        subprocess.run(CLI + ["diff", "--root", str(root), "A-001", "--from", "v0.0.1", "--to", "v0.1.0"],
                       check=True, capture_output=True, env=env)
        return (root / DIFF_HTML).read_text("utf-8")


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pages = {
        "inspect.html": render_screen(second_input()),
        "first.html": render_screen(collect(with_v010()).inputs[0]),
        "missing.html": render_screen(missing_input()),
        "diff.html": diff_html(),
        "list.html": render_screen(list_input()),
        "index.html": render_index(ENTRIES),
        "removed.html": render_screen(removed_input()),
        "moved.html": render_screen(moved_input()),
        "layout.html": render_screen(layout_input()),
        "states.html": render_screen(states_input()),
        "longname.html": render_screen(longname_input()),
        "longlabel.html": render_screen(longlabel_input()),
        "overlay.html": render_screen(overlay_input("v0.1.0")),
        "overlay-removed.html": render_screen(overlay_input("v0.2.0")),
        "overlay-plain.html": render_screen(overlay_plain_input()),
        "overlay-long.html": render_screen(overlay_long_input()),
    }
    for name, text in pages.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용: python3 render_fixtures.py <출력 폴더>")
    main(sys.argv[1])
