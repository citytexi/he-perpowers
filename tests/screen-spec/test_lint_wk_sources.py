"""WK-06, 08 테스트."""
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import BASE_OUT, EXAMPLE, MODEL_DIR, bump, only, replace, tally  # noqa: E402

SRC = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
IDX = "wiki/index.md"
ERR, WARN = "오류", "경고"
# git 없이 lint하면 raw/ 변경 검사를 건너뛴다는 경고가 하나 붙는다. WK-06·08은 git과 상관없고 git 없는 쪽이 몇 배 빠르다
BASE = BASE_OUT + Counter({("SS-16", WARN, "raw/"): 1})
STEM1 = "A-001-스플래시-기획-v0.0.1"
IDX_LINE = f"- [[{STEM1}]] **현행 정본** — 스플래시 기획 첫 승인본"

V1, V2, ANNEX = "정책-v1", "정책-v2", "정책-부록"
P1, P2, PA = (f"wiki/sources/{s}.md" for s in (V1, V2, ANNEX))
DEFAULT_FM = {
    V1: {"status": "superseded", "superseded_by": [V2]},
    V2: {"status": "current", "supersedes": [V1]},
}
DEFAULT_IDX = {V1: f"🔁 [[{V2}]]으로 대체됨", V2: "**현행 정본** — 정책 둘째 판"}


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def _value(v):
    return "[" + ", ".join(v) + "]" if isinstance(v, list) else str(v)


def source_page(stem, fields, links=(), sources=None):
    """sources 페이지 본문. fields는 status·superseded_by 등 판본 필드(값 None이면 넣지 않는다)."""
    fm = {"tags": ["source"], "sources": [f"{stem}.md"] if sources is None else sources, "updated": "2026-11-25"}
    fm.update(fields)
    head = "".join(f"{k}: {_value(v)}\n" for k, v in fm.items() if v is not None)
    body = "".join(f"- [[{t}]]\n" for t in links)
    return f"---\n{head}---\n\n# {stem}\n\n## 연관\n{body}"


def with_index(edits, lines):
    """IDX의 A-001 줄 뒤에 lines를 더한다. edits에 IDX가 있으면 그것을 고친다."""
    text = edits.get(IDX) or read(IDX)
    assert text.count(IDX_LINE + "\n") == 1
    edits[IDX] = text.replace(IDX_LINE + "\n", IDX_LINE + "\n" + "".join(line + "\n" for line in lines))
    return edits


def series(v1=None, v2=None, idx=None):
    """일반 계열 정책-v1(superseded) → 정책-v2(current)의 edits.

    v1, v2는 프론트매터 덮어쓰기(값 None이면 그 키를 지운다). idx는 {stem: 줄 꼬리 또는 None(줄 없음)}.
    """
    fms = {V1: dict(DEFAULT_FM[V1], **(v1 or {})), V2: dict(DEFAULT_FM[V2], **(v2 or {}))}
    tails = dict(DEFAULT_IDX, **(idx or {}))
    edits = {f"raw/{V1}.md": "# 정책 v1\n", f"raw/{V2}.md": "# 정책 v2\n",
             P1: source_page(V1, fms[V1], links=[V2]), P2: source_page(V2, fms[V2], links=[V1])}
    return with_index(edits, [f"- [[{s}]] {tails[s]}" for s in (V1, V2) if tails[s] is not None])


def hit(rule, level, path, n=1):
    return Counter({(rule, level, path): n})


def stem_of(version):
    return f"A-001-스플래시-기획-{version}"


def md_of(version):
    return MODEL_DIR + stem_of(version) + ".md"


def model_of(version):
    return MODEL_DIR + stem_of(version) + ".screen.yaml"


def patch_row(version):
    return f"| {version} | 2026-11-26 | 문구 다듬기 | `없음` |"


def screen_src(src_fields):
    """SRC 프론트매터에 판본 필드를 바꾼 본문. 값 None이면 키를 지운다."""
    text = read(SRC)
    head, rest = text.split("---\n", 2)[1], text.split("---\n", 2)[2]
    lines = [ln for ln in head.splitlines() if ln.split(":", 1)[0] not in src_fields]
    lines += [f"{k}: {_value(v)}" for k, v in src_fields.items() if v is not None]
    return "---\n" + "\n".join(lines) + "\n---\n" + rest


class Base(unittest.TestCase):
    def setUp(self):
        lintcase.isolate_git(self)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.n = 0

    def lines(self, edits):
        self.n += 1
        d = self.dir / str(self.n)
        d.mkdir()
        root, _ = lintcase.make_repo(d, edits, git=False)
        return lintcase.lint_lines(root, None)

    def lint(self, edits):
        code, lines = self.lines(edits)
        return code, tally(lines, None)

    def wk(self, edits):
        """(WK-06·08 개수, WK-08 메시지)."""
        lines = self.lines(edits)[1]
        return only(tally(lines, None), "WK-06", "WK-08"), [m for rule, _, _, m in lines if rule == "WK-08"]


class RawSourcesTest(Base):
    def test_series_clean(self):
        # 설계 5.8 "위반 없음": 정책-v2와 A-001 v0.0.1이 각각 current여도 계열이 달라 위반이 아니다.
        # 화면 모델 .screen.yaml과 raw/assets/는 sources 페이지를 요구하지 않는다
        self.assertEqual(self.lint(dict(series(), **{"raw/assets/a.md": "# a\n"})), (0, BASE))

    def test_pairs(self):
        # 원본과 페이지의 짝, 페이지 sources 원소를 한 저장소에서 본다. 줄마다 경로나 메시지가 다르다
        page = "wiki/sources/없음.md"
        edits = dict([replace(SRC, "sources: [A-001-스플래시-기획-v0.0.1.md, ", "sources: [없는-파일.md, raw/정책.md, ")])
        edits.update({"raw/메모.md": "# 메모\n", "raw/정책.md": "# 정책\n",
                      page: source_page("없음", {"status": "current"}),
                      "wiki/sources/정책.md": source_page("정책", {"status": "current"}, links=[STEM1])})
        with_index(edits, ["- [[없음]] **현행 정본**", "- [[정책]] **현행 정본**"])
        code, lines = self.lines(edits)
        self.assertEqual((code, tally(lines, None)), (1, BASE + hit("WK-06", ERR, "raw/메모.md") + hit("WK-06", ERR, page)
                                                     + hit("WK-06", ERR, SRC, 3)))
        msgs = sorted(m for _, _, rel, m in lines if rel == SRC)
        for msg, want in zip(msgs, ("sources 원소에 경로가 있다: raw/정책.md", "sources 원소의 파일이 raw/ 안에 없다: 없는-파일.md",
                                    f"프론트매터 sources에 자기 원본 파일명이 없다: {STEM1}.md")):
            self.assertTrue(msg.startswith(want), msgs)

    def test_nested_sources_page(self):
        # sources 페이지는 wiki/sources/ 바로 아래에만 둔다. 하위 폴더 페이지는 짝짓지 않는다
        nested = "wiki/sources/sub/중첩.md"
        edits = {"raw/중첩.md": "# 중첩\n", nested: source_page("중첩", {"status": "current"})}
        with_index(edits, ["- [[중첩]] **현행 정본**"])
        self.assertEqual(self.wk(edits)[0], hit("WK-06", ERR, nested) + hit("WK-06", ERR, "raw/중첩.md"))


class StatusTest(Base):
    def test_fields(self):
        """(이름, series 인자, 기대). 한 계열 안의 결함은 다른 페이지 줄에도 번지므로 사례마다 저장소를 따로 만든다."""
        e1, e2, ei = hit("WK-08", ERR, P1), hit("WK-08", ERR, P2), hit("WK-08", ERR, IDX)
        cases = [
            # 설계 5.3: v1의 체인이 current에서 끝나지 않으므로 v1에도 한 줄
            ("status 없음", dict(v2={"status": None}), e2 + e1),
            ("status 값", dict(v2={"status": "draft"}), e2 + e1),
            # v2의 supersedes에 대한 역방향(v1.superseded_by에 v2 없음) 오류가 v2에 붙는다
            ("superseded_by 없음", dict(v1={"superseded_by": None}), e1 + e2),
            ("superseded_by 대상 없음", dict(v1={"superseded_by": ["정책-v9"]}), e1 + e2),
            # 형식 오류 한 줄(superseded_by 없음 줄은 겹쳐 내지 않는다)
            ("목록이 아님", dict(v1={"superseded_by": V2}), e1 + e2),
            ("supersedes 대상 없음", dict(v2={"supersedes": [V1, "정책-v0"]}), e2),
            ("scope 없는 partial", dict(v1={"status": "partial"}), e1 + ei),
            ("맞는 partial", dict(v1={"status": "partial", "scope": "문구만 대체"},
                                idx={V1: f"**현행 정본**(흐름) · 🔁 [[{V2}]]으로 문구 대체"}), Counter()),
            # 값 오류와 v1.supersedes에 v2가 없다는 역방향 경고. 체인은 current에서 시작하지 않아 사이클이 아니다
            ("current에 superseded_by", dict(v2={"superseded_by": [V1]}), e2 + hit("WK-08", WARN, P2)),
            ("역방향 경고", dict(v2={"supersedes": None}), hit("WK-08", WARN, P1)),
            ("index 줄 없음", dict(idx={V1: None, V2: None}), ei + ei),
            ("superseded에 현행 표기", dict(idx={V1: f"**현행 정본** 🔁 [[{V2}]]으로 대체됨"}), ei),
            ("current에 대체 표기", dict(idx={V2: "**현행 정본** 🔁"}), ei),
        ]
        for name, kw, want in cases:
            with self.subTest(name):
                self.assertEqual(self.wk(series(**kw))[0], want)

    def test_cycle(self):
        # v1 → v2 → v1. 체인을 시작한 두 페이지에 한 줄씩
        got, msgs = self.wk(series(v2={"status": "superseded", "superseded_by": [V1]},
                                   v1={"supersedes": [V2]}, idx={V2: f"🔁 [[{V1}]]으로 대체됨"}))
        self.assertEqual(got, hit("WK-08", ERR, P1) + hit("WK-08", ERR, P2))
        self.assertEqual(len([m for m in msgs if "사이클" in m]), 2)

    def test_reverse_error(self):
        edits = series()
        edits[f"raw/{ANNEX}.md"] = "# 정책 부록\n"
        edits[PA] = source_page(ANNEX, {"status": "current", "supersedes": [V1]})
        edits[P2] = source_page(V2, DEFAULT_FM[V2], links=[V1, ANNEX])
        with_index(edits, [f"- [[{ANNEX}]] **현행 정본** — 정책 부록"])
        self.assertEqual(self.wk(edits)[0], hit("WK-08", ERR, PA))

    def test_index_unreadable_one_line(self):
        edits = series()
        edits[IDX] = b"\xff\xfe broken\n"
        got, msgs = self.wk(edits)
        self.assertEqual(got, hit("WK-08", ERR, IDX))
        self.assertIn("읽을 수 없", msgs[0])

    def test_index_line_in_code_fence_not_counted(self):
        edits = series(idx={V2: None})
        edits[IDX] = edits[IDX] + f"```\n- [[{V2}]] **현행 정본**\n```\n<!-- - [[{V2}]] **현행 정본** -->\n"
        self.assertEqual(self.wk(edits)[0], hit("WK-08", ERR, IDX))


class ScreenVersionTest(Base):
    def two_versions(self, src_fields, new_fields, idx_src=None, idx_new="**현행 정본**"):
        edits = bump("v0.0.2", patch_row("v0.0.2"))
        stem2 = stem_of("v0.0.2")
        page2 = f"wiki/sources/{stem2}.md"
        edits[page2] = source_page(stem2, new_fields, links=[STEM1])
        edits[SRC] = screen_src(src_fields)
        head = IDX_LINE if idx_src is None else f"- [[{STEM1}]] {idx_src}"
        edits[IDX] = read(IDX).replace(IDX_LINE + "\n", f"{head}\n- [[{stem2}]] {idx_new}\n")
        return edits, page2

    def test_partial(self):
        edits = {SRC: screen_src({"status": "partial", "scope": "x"})}
        got, _ = self.wk(edits)
        self.assertEqual(got, hit("WK-08", ERR, SRC, 3) + hit("WK-08", ERR, IDX))

    def test_two_current(self):
        edits, _ = self.two_versions({}, {"status": "current"}, idx_new="**현행 정본**")
        new_model = hit("SS-20", WARN, model_of("v0.0.2"), 2)
        self.assertEqual(self.lint(edits), (1, BASE + new_model + hit("WK-08", ERR, SRC)))

    def test_no_current(self):
        stem2 = stem_of("v0.0.2")
        edits, page2 = self.two_versions({"status": "superseded", "superseded_by": [stem2]},
                                         {"status": "superseded", "supersedes": [STEM1], "superseded_by": None},
                                         idx_src=f"🔁 [[{stem2}]]으로 대체됨", idx_new="🔁")
        got, _ = self.wk(edits)
        # v0.0.2: superseded인데 superseded_by 없음, 화면에 current 없음(가장 큰 버전)
        self.assertEqual(got, hit("WK-08", ERR, page2, 2))

    def test_two_versions_ok(self):
        stem2 = stem_of("v0.0.2")
        edits, _ = self.two_versions({"status": "superseded", "superseded_by": [stem2]},
                                     {"status": "current", "supersedes": [STEM1]},
                                     idx_src=f"🔁 [[{stem2}]]으로 대체됨", idx_new="**현행 정본**")
        self.assertEqual(self.lint(edits), (0, BASE + hit("SS-20", WARN, model_of("v0.0.2"), 2)))

    def test_skip_version(self):
        s2, s3 = stem_of("v0.0.2"), stem_of("v0.0.3")
        edits = bump("v0.0.3", patch_row("v0.0.3"), base=bump("v0.0.2", patch_row("v0.0.2")))
        p2, p3 = f"wiki/sources/{s2}.md", f"wiki/sources/{s3}.md"
        edits[SRC] = screen_src({"status": "superseded", "superseded_by": [s3]})
        edits[p2] = source_page(s2, {"status": "superseded", "superseded_by": [s3]}, links=[STEM1])
        edits[p3] = source_page(s3, {"status": "current", "supersedes": [s2, STEM1]}, links=[s2])
        edits[IDX] = read(IDX).replace(IDX_LINE + "\n", f"- [[{STEM1}]] 🔁 [[{s3}]]으로 대체됨\n"
                                       f"- [[{s2}]] 🔁 [[{s3}]]으로 대체됨\n- [[{s3}]] **현행 정본**\n")
        self.assertEqual(self.wk(edits)[0], hit("WK-08", ERR, SRC))

    def test_version_without_source(self):
        edits = bump("v0.0.2", patch_row("v0.0.2"))
        got = self.lint(edits)
        self.assertEqual(got, (1, BASE + hit("SS-20", WARN, model_of("v0.0.2"), 2) + hit("WK-06", ERR, md_of("v0.0.2"))))


if __name__ == "__main__":
    unittest.main()
