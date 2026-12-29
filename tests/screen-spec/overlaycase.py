"""겹쳐 뜨는 요소(overlay) 테스트 도우미: 화면 모델 0.3 fixture(H-001 홈)를 예시 위에 얹는다."""
import tempfile
from pathlib import Path

import lintcase
from lintcase import EXAMPLE, HOME_DIR, make_repo

FIXTURE03 = Path(__file__).resolve().parent / "fixtures" / "model-0.3"
HDIR = HOME_DIR
VERSIONS = ("v0.0.1", "v0.1.0", "v0.2.0")


def stem(version):
    return f"H-001-홈-기획-{version}"


def model_text(version):
    """fixture 모델 파일의 글."""
    return (FIXTURE03 / (stem(version) + ".screen.yaml")).read_text(encoding="utf-8")


def doc_text(version):
    return (FIXTURE03 / (stem(version) + ".md")).read_text(encoding="utf-8")


def with_overlay(edits=None, *, upto="v0.2.0"):
    """예시 위에 H-001 홈 fixture를 upto 버전까지 얹는 edits.

    edits(예시 기준 경로)를 먼저 넣고 fixture를 버전 순서로 뒤에 둔다. 마지막 두 항목이 upto 버전의 문서와 모델이라
    bump(base=...)가 읽을 수 있다. edits에 fixture 경로가 있으면 fixture 대신 그 값을 쓴다.
    """
    out = dict(edits or {})
    for version in VERSIONS[:VERSIONS.index(upto) + 1]:
        for suffix, text in ((".md", doc_text), (".screen.yaml", model_text)):
            path = HDIR + stem(version) + suffix
            out[path] = out.pop(path, text(version))
    return out


def overlay_input(version="v0.1.0", edits=None):
    """fixture를 담은 임시 저장소에서 모은 H-001 version의 ScreenInput."""
    from screen_spec.lint.core import build_context
    from screen_spec.render import source
    with tempfile.TemporaryDirectory() as tmp:
        root, _ = make_repo(tmp, with_overlay(edits, upto=version), git=False, map=False)
        col = source.collect(build_context(root, None), None)
    want = HDIR + stem(version) + ".screen.yaml"
    return next(i for i in col.inputs if i.model_rel == want)
