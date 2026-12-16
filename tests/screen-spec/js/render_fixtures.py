"""JS 테스트가 jsdom에서 여는 뷰어 HTML을 만든다. 사용: python3 render_fixtures.py <출력 폴더>

inspect.html  비교 가능한 두 번째 버전(test_render_html.second_input)
first.html    첫 버전(직전 버전이 없어 비교 불가)
missing.html  직전 버전에만 empty 상태가 있는 버전(test_missing_cell_starts_hidden과 같은 입력)
diff.html     비교 전용 페이지(screen-spec diff CLI가 쓴 .diff.html)
list.html     inspect.html 모델에 목록 요소 하나를 더한 버전(비교 가능)
index.html    화면 목록(test_render_html.ENTRIES: 앱 둘, 현행, 그리지 못함, 버전 셋)
removed.html  v0.1.0에서 status-message를 지운 버전(비교 모드에 삭제된 요소가 있다)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS))
import lintcase  # noqa: E402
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


def removed_input():
    model = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    start, end = model.index("      - id: status-message\n"), model.index("      - id: retry-button\n")
    removed = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 상태 문구 삭제 | `-status-message` |",
                   model_sub=[(model[start:end], "")], base=with_v010())
    return collect(removed).inputs[-1]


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
    }
    for name, text in pages.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("사용: python3 render_fixtures.py <출력 폴더>")
    main(sys.argv[1])
