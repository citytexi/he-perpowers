"""html-viewer 백엔드 테스트: 문서 뼈대, 결정성, 외부 참조 0개, 이스케이프, 목록.

목록 스냅샷 갱신: SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py'
"""
import copy
import functools
import json
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import M2, bump, with_v010  # noqa: E402
from screen_spec.render import RENDERER_VERSION, flow, html_viewer, panels  # noqa: E402
from screen_spec.render.html_viewer import IndexEntry, render_screen  # noqa: E402
from test_render_data import M2_MODEL, collect  # noqa: E402
from test_render_elements import SnapshotCase  # noqa: E402

PLUGIN_DIR = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
EVIL_TEXT = "</script><script>alert(1)</script> x y"
CSP_META = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; '
            'script-src \'unsafe-inline\'; img-src data:">')
HEAD_START = '<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n' + CSP_META + "\n"
REMOTE_IMG = '<img src="https://example.invalid/p.png">'
SS_DATA = re.compile(r'<script type="application/json" id="ss-data">(.*?)</script>', re.S)


EXTERNAL_PATTERNS = (r'(?i)\b(src|href)\s*=\s*["\']?\s*(https?:|//)', r'(?i)url\(\s*["\']?\s*(https?:|//)',
                     r'(?i)@import', r'(?i)<link\b', r'fetch\(', r'XMLHttpRequest', r'localStorage')


def external_refs(out):
    """out에서 바깥 자원을 부르는 패턴 목록. 비어 있어야 한다."""
    return [pat for pat in EXTERNAL_PATTERNS if re.search(pat, out)]


@functools.cache
def _with_v010_inputs():
    return collect(with_v010()).inputs


def second_input(edits=None):
    """예시에 v0.1.0을 더한 저장소의 두 번째 버전 입력. edits가 없으면 저장소를 한 번만 만들고, 부른 쪽이 고칠 수 있게 사본을 준다."""
    return collect(with_v010(edits)).inputs[1] if edits else copy.deepcopy(_with_v010_inputs()[1])


def first_input():
    return copy.deepcopy(_with_v010_inputs()[0])


@functools.cache
def second_page():
    return render_screen(second_input())


@functools.cache
def example_page():
    """예시 저장소 그대로의 v0.0.1 화면(검사 경고 10개)."""
    return render_screen(collect({}).inputs[0])


def extract_ss_data(out):
    return SS_DATA.search(out).group(1)


def evil_model():
    text = M2_MODEL
    for old, new in (
        ("name: 브랜드 영역", "name: '\"><img src=x onerror=1>'"),
        ("alt: 앱 이름 로고", "alt: \"a'b<c\""),
        ("""          text:
            check-failed: 연결을 확인하지 못했어요. 다시 시도해 주세요.
            offline: 인터넷에 연결되어 있지 않아요.
""", "          text: %s\n" % json.dumps(EVIL_TEXT)),
        ("states:\n", """  - id: widget
    type: custom
    visible_in: [default]
    props:
      html: "<script>alert(2)</script>"
      reason: 차트
states:
"""),
    ):
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return {M2: text}


def remote_img_model():
    """바깥 이미지를 불러오는 custom 요소가 있는 모델."""
    old = "states:\n"
    assert M2_MODEL.count(old) == 1
    return {M2: M2_MODEL.replace(old, """  - id: widget
    type: custom
    visible_in: [default]
    props:
      html: %s
      reason: 차트
states:
""" % json.dumps(REMOTE_IMG), 1)}


class RenderScreenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = second_page()

    def test_meta_and_shape(self):
        out = self.out
        self.assertTrue(out.startswith(HEAD_START))
        self.assertTrue(out.endswith("</html>\n"))
        self.assertFalse(out.endswith("\n\n"))
        self.assertIn(f'<meta name="screen-spec-renderer" content="{RENDERER_VERSION}">', out)
        self.assertIn('<meta name="screen-spec-schema" content="0.2">', out)
        self.assertIn(f'<meta name="screen-spec-source" content="{M2}">', out)
        self.assertLess(out.index("screen-spec-renderer"), out.index("screen-spec-schema"))
        self.assertLess(out.index("screen-spec-schema"), out.index("screen-spec-source"))
        self.assertIn("<title>A-001 스플래시 v0.1.0</title>", out)
        self.assertIn('<body class="device-phone">', out)
        self.assertEqual(out.count('class="ss-wire"'), 4)
        self.assertNotIn("\r", out)

    def test_one_cell_per_state(self):
        out = self.out
        cells = re.findall(r'<div class="ss-cell" data-state="([^"]+)">', out[out.index('<div class="ss-row" data-row="after"'):])
        self.assertEqual(cells, ["default", "loading", "check-failed", "offline"])
        self.assertEqual(len(re.findall(r'<div class="ss-frame" data-state="[^"]+" data-version="v0\.1\.0">', out)), 4)
        self.assertNotRegex(out, r'<section class="ss-wire" data-state="[^"]+" hidden>')
        self.assertIn('<div class="ss-row" data-row="after" data-version="v0.1.0">\n<p class="ss-row-head" hidden>to-be · v0.1.0</p>\n'
                      '<div class="ss-cell" data-state="default">', out)

    def test_cell_nesting(self):
        for sid in ("default", "loading", "check-failed", "offline"):
            self.assertRegex(self.out, r'<div class="ss-cell" data-state="%s"><p class="ss-frame-label">.*?</p>'
                                       r'<div class="ss-frame" data-state="%s" data-version="v0\.1\.0">\n'
                                       r'<section class="ss-wire" data-state="%s">' % (sid, sid, sid))

    def test_label_without_kind(self):
        self.assertEqual(html_viewer._cell("x", None, "v1", "", False, False).split("<div class=\"ss-frame\"")[0],
                         '<div class="ss-cell" data-state="x"><p class="ss-frame-label"><b>x</b></p>')

    def test_frame_label(self):
        self.assertIn('<p class="ss-frame-label"><b>default</b> 기본</p>', self.out)
        self.assertIn('<p class="ss-frame-label"><b>check-failed</b> 에러(사용자가 해결 가능)</p>', self.out)

    def test_missing_cell_starts_hidden(self):
        """직전 버전에만 있는 상태(empty)는 숨은 칸으로 그린다."""
        added = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 빈 상태 추가 | `+empty` |",
                     model_sub=[("states:\n", "states:\n  - id: empty\n    kind: empty\n")], base=with_v010())
        removed = bump("v0.1.2", "| v0.1.2 | 2026-11-29 | 빈 상태 삭제 | `-empty` |",
                       model_sub=[("  - id: empty\n    kind: empty\n", "")], base=added)
        out = render_screen(collect(removed).inputs[3])
        cell = re.search(r'<div class="ss-cell is-missing" data-state="empty" hidden>.*?</div></div>', out, re.S).group(0)
        self.assertIn('<section class="ss-wire is-missing" data-state="empty">이 버전에 없는 상태</section>', cell)
        self.assertIn('<p class="ss-frame-label"><b>empty</b> 빈</p>', cell)
        self.assertGreater(out.index('<div class="ss-cell is-missing" data-state="empty"'),
                           out.index('<div class="ss-cell" data-state="offline"'))

    def test_slots_and_panels(self):
        out = self.out
        for slot in panels.SLOTS:
            self.assertIn(f'data-slot="{slot}"', out)
        for p in (p for p in panels.PANELS if p.slot != "mode"):
            self.assertIn(f'data-panel="{p.id}"', out)
        self.assertIn('data-mode="compare">비교', out)   # 직전 버전이 있어 켜져 있다
        self.assertEqual(out.count("<svg class=\"ss-flow\""), 1)   # 상태 전이도는 하나. 와이어프레임 그림 SVG는 따로 있다
        self.assertIn('data-from="check-failed" data-to="loading"', out)

    def test_transition_svg(self):
        svg = re.search(r"<svg class=\"ss-flow\".*?</svg>", self.out, re.S).group(0)
        self.assertEqual(svg.count("<path class=\"ss-tr"), 10)
        self.assertEqual(svg.count("stroke-dasharray=\"4 3\""), 8)      # by 없는 전이는 점선
        self.assertIn("is-outside", svg)                                 # next가 화면 밖 한 줄
        self.assertEqual(svg.count("is-outside"), 1)

    def test_extra_panel_is_placed_without_template_edit(self):
        extra = panels.Panel("extra", "center-bottom", "더함", lambda inp, vis: {"n": 1})
        panels.PANELS.append(extra)
        try:
            out = render_screen(second_input())
        finally:
            panels.PANELS.remove(extra)
        self.assertIn('data-panel="extra"', out)
        self.assertEqual(json.loads(extract_ss_data(out))["extra"], {"n": 1})

    def test_same_bytes_twice(self):
        self.assertEqual(self.out, render_screen(collect(with_v010()).inputs[1]))   # 캐시를 거치지 않고 저장소부터 다시 만든다

    def test_no_external_refs(self):
        self.assertEqual(external_refs(self.out), [])

    def test_csp_blocks_custom_remote_loads(self):
        """custom html의 바깥 이미지는 CSP가 막는다. srcdoc iframe은 부모 문서의 정책을 물려받는다."""
        out = render_screen(second_input(remote_img_model()))
        self.assertTrue(out.startswith(HEAD_START))
        self.assertEqual(out.count("Content-Security-Policy"), 1)
        self.assertIn('srcdoc="&lt;img src=&quot;https://example.invalid/p.png&quot;&gt;"', out)
        self.assertLess(out.index("screen-spec-source"), 1024)

    def test_layer_badge(self):
        out = example_page()
        line = lambda marker: next(l for l in out.split("<li ") if marker in l and "ss-layer" in l)
        self.assertIn('<span class="ss-badge">⚠4</span>', line('data-el="retry-button"'))
        self.assertIn('<span class="ss-badge">⚠2</span>', line('data-el="logo"'))
        self.assertIn('<span class="ss-badge">⚠1</span>', line("is-screen"))
        self.assertRegex(layer_row(out, 'data-el="retry-button"'),
                         r'</span><svg class="ss-layer-vis"[^>]*><use href="#ss-i-hidden"/></svg><span class="ss-badge">⚠4</span></li>$')
        # v0.1.0 레이어에는 경고 배지가 없다(비교용 직전 프레임의 '노출 미지정' 배지는 레이어 밖이다)
        self.assertNotIn('class="ss-badge"', re.search(r'<ul class="ss-layers".*?</ul>', self.out, re.S).group(0))

    def test_checks_summary(self):
        out = example_page()
        self.assertIn("경고 10 · 통과", out)
        self.assertIn('data-kind="element" data-target="retry-button"', out)
        self.assertIn("예외 요소 ", out)
        self.assertIn("경고 없음", self.out)
        self.assertNotIn('class="ss-check-none"', out)

    def test_checks_panel_left(self):
        out = self.out
        left = out[out.index('data-slot="left"'):out.index('<main class="ss-center">')]
        self.assertIn('data-panel="checks"', left)
        self.assertLess(left.index('data-panel="states"'), left.index('data-panel="checks"'))

    def test_checks_escape(self):
        evil = '<script>alert(1)</script>"&'
        d = {"checks": {
            "items": [{"rule": evil, "level": "참고", "kind": evil, "target": evil, "passed": False, "title": evil, "message": evil}],
            "summary": {"failed": 1, "passed": 0}, "custom": {"count": 0, "total": 1, "max_percent": 20}}}
        out = html_viewer._checks_body(None, None, d)
        self.assertNotIn("<script", out)
        esc = "&lt;script&gt;alert(1)&lt;/script&gt;&quot;&amp;"
        self.assertEqual(out.count(esc), 5)   # data-kind, data-target, 버튼 글의 rule·target·message
        self.assertIn(f'data-kind="{esc}" data-target="{esc}"', out)
        self.assertIn(f": {esc}</button>", out)

    def test_escape(self):
        out = render_screen(second_input(evil_model()))
        self.assertEqual(out.count("<script"), 2)                  # ss-data JSON + viewer.js
        self.assertNotIn("<img src=x", out)
        self.assertNotIn(" ", out)
        self.assertIn('<iframe sandbox="" srcdoc="&lt;script&gt;alert(2)&lt;/script&gt;"', out)
        got = json.loads(extract_ss_data(out))["props"]["status-message"]["props"]["text"]
        self.assertEqual(got, EVIL_TEXT)
        self.assertIn("&lt;/script&gt;&lt;script&gt;alert(1)", out)


FLOW_BAR = re.compile(r'<nav class="ss-flow-bar".*?</nav>', re.S)


def flow_bar(out):
    m = FLOW_BAR.search(out)
    return m.group(0) if m else None


class FlowBarTest(unittest.TestCase):
    """캔버스 아래 흐름 바(#80): 진입 | 이 화면 | 다음 화면."""

    @classmethod
    def setUpClass(cls):
        cls.out = second_page()
        cls.bar = flow_bar(cls.out)

    def test_flow_bar_in_center_bottom_not_stage(self):
        out = self.out
        at = out.index('<nav class="ss-flow-bar"')
        self.assertLess(out.index('<div class="ss-stage">'), out.index('<div class="ss-canvasbar">'))
        self.assertLess(out.index('<div class="ss-canvasbar">'), out.index('<div data-slot="center-bottom">'))
        self.assertLess(out.index('<div data-slot="center-bottom">'), at)
        self.assertLess(at, out.index("</main>"))
        self.assertIn('<div class="ss-panel" data-panel="flow"><nav class="ss-flow-bar" data-panel-body="flow" aria-label="화면 흐름">', out)

    def test_flow_bar_nodes(self):
        bar = self.bar
        self.assertEqual(bar.count('data-kind="external"'), 2)
        self.assertEqual(bar.count('data-kind="missing"'), 2)
        self.assertEqual(bar.count('aria-current="page"'), 1)
        self.assertEqual(bar.count('<span class="ss-flow-tr" data-transition="replace">바꾸기</span>'), 2)
        self.assertNotIn("<a ", bar)
        self.assertIn('<span class="ss-flow-node is-current" aria-current="page"><svg class="ss-flow-icon" aria-hidden="true">'
                      '<use href="#ss-i-screen"/></svg><b>A-001</b> 스플래시</span>', bar)
        self.assertIn('<span class="ss-flow-node is-missing" data-kind="missing"><svg class="ss-flow-icon" aria-hidden="true">'
                      '<use href="#ss-i-screen"/></svg><b>A-002</b> <small>기획 없음</small></span>', bar)
        self.assertIn('<span class="ss-flow-node is-external" data-kind="external"><svg class="ss-flow-icon" aria-hidden="true">'
                      '<use href="#ss-i-external"/></svg>앱 밖</span>', bar)
        self.assertIn('<div class="ss-flow-row"><span class="ss-flow-when" title="앱 아이콘으로 실행">앱 아이콘으로 실행</span>'
                      '<span class="ss-flow-hop"><span class="ss-flow-node is-external"', bar)
        # 화살표·노드·전환 방식은 한 덩이(.ss-flow-hop), 조건은 덩이 밖(좁으면 다음 줄로 내려간다)
        self.assertIn('<div class="ss-flow-row"><span class="ss-flow-hop"><span class="ss-flow-arrow" aria-hidden="true">→</span>'
                      '<span class="ss-flow-node is-missing"', bar)
        self.assertIn('<span class="ss-flow-tr" data-transition="replace">바꾸기</span></span><span class="ss-flow-when"', bar)
        self.assertLess(bar.index('class="ss-flow-col is-in"'), bar.index('aria-current="page"'))
        self.assertLess(bar.index('aria-current="page"'), bar.index('class="ss-flow-col is-out"'))

    def test_flow_link_href(self):
        bar = flow_bar(render_screen(second_input(lintcase.with_home())))
        self.assertIn('<a class="ss-flow-node" data-kind="screen" '
                      'href="../H-001_%ED%99%88/H-001-%ED%99%88-%EA%B8%B0%ED%9A%8D-v0.0.1.html"><svg class="ss-flow-icon" '
                      'aria-hidden="true"><use href="#ss-i-screen"/></svg><b>H-001</b> 홈</a>', bar)
        self.assertEqual(bar.count("<a "), 1)

    def test_flow_escapes(self):
        inp = second_input()
        inp.norm.next = [{"when": '<b>"&', "to": ['H<"&>'], "transition": "<x>"}]
        bar = flow_bar(render_screen(inp))
        self.assertNotIn('<b>"', bar)
        self.assertNotIn("<x>", bar)
        self.assertIn("&lt;b&gt;&quot;&amp;", bar)
        self.assertIn("<b>H&lt;&quot;&amp;&gt;</b>", bar)

    def test_flow_empty(self):
        inp = second_input()
        inp.norm.entry, inp.norm.next = [], []
        out = render_screen(inp)
        self.assertNotIn('<nav class="ss-flow-bar"', out)   # CSS에는 .ss-flow-bar가 있다
        self.assertIn('<div class="ss-panel" data-panel="flow"></div>', out)

    def test_flow_one_side_empty(self):
        inp = second_input()
        inp.norm.entry = []
        bar = flow_bar(render_screen(inp))
        self.assertIn('<div class="ss-flow-col is-in"><p class="ss-flow-head">진입</p><p class="ss-flow-none">없음</p></div>', bar)

    def test_flow_no_transition_no_chip(self):
        bar = flow_bar(render_screen(first_input()))
        self.assertNotIn("ss-flow-tr", bar)
        self.assertNotIn("ss-chip", flow_bar(self.out))   # 전환 방식은 누를 수 있는 칩 모양을 쓰지 않는다(critique F3)
        self.assertEqual(bar.count('data-kind="missing"'), 2)

    def test_compare_page_shows_to_be_flow(self):
        new, old = second_input(), first_input()
        from screen_spec.model import diff
        result = diff.compare(old.model, new.model, new.doc.history, from_version="v0.0.1", to_version="v0.1.0", screen_id="A-001")
        bar = flow_bar(html_viewer.render_diff_page(new, old, result))
        self.assertEqual(bar.count('<span class="ss-flow-tr" data-transition="replace">바꾸기</span>'), 2)

    def test_flow_unknown_transition_rendered(self):
        """표에 없는 전환 방식은 모델 값 그대로 글자와 data-transition에 남는다."""
        inp = second_input()
        inp.norm.next = [{"to": ["A-002"], "transition": "fade"}]
        self.assertIn('<span class="ss-flow-tr" data-transition="fade">fade</span>', flow_bar(render_screen(inp)))

    def test_flow_heads_count_and_me(self):
        self.assertRegex(self.bar, r'<p class="ss-flow-head">진입 <span class="ss-flow-count">\d+</span></p>')
        self.assertRegex(self.bar, r'<p class="ss-flow-head">다음 화면 <span class="ss-flow-count">\d+</span></p>')
        self.assertIn('<div class="ss-flow-col is-me"><p class="ss-flow-head">이 화면</p><span class="ss-flow-node is-current"', self.bar)

    def test_flow_scalar_when(self):
        rows = flow._rows({"when": 0, "to": "A-002"}, "to", {}, True)
        self.assertEqual(rows[0]["when"], "0")
        self.assertEqual(flow._rows({"when": False, "to": "A-002"}, "to", {}, True)[0]["when"], "false")
        self.assertIsNone(flow._rows({"when": ["x"], "to": "A-002"}, "to", {}, True)[0]["when"])
        self.assertEqual(flow._text(1.5), "1.5")
        self.assertEqual(flow._rows({"to": "A-002", "transition": True}, "to", {}, True)[0]["transition"], "true")

    def test_flow_unknown_target_as_is(self):
        self.assertEqual(flow.target_label("elsewhere"), "elsewhere")

    def test_flow_row_without_when_has_no_when_cell(self):
        """조건 없는 줄은 조건 칸을 만들지 않는다. 칸 위치는 CSS(grid-column)가 정한다."""
        inp = second_input()
        inp.norm.entry = [{"from": "external"}]
        inp.norm.next = [{"to": ["H-001"], "transition": "push"}]
        bar = flow_bar(render_screen(inp))
        rows = re.findall(r'<div class="ss-flow-row">.*?</div>', bar)
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertNotIn("ss-flow-when", row)
            self.assertEqual(row.count("ss-flow-hop"), 1)


class ViewerControlsTest(unittest.TestCase):
    """뷰어 컨트롤은 컴포넌트 클래스를 갖는다(브라우저 기본 버튼 모양을 쓰지 않는다)."""

    @classmethod
    def setUpClass(cls):
        cls.out = second_page()

    def test_no_bare_buttons(self):
        head = self.out[:self.out.index('<div class="ss-stage">')]
        tail = self.out[self.out.index('<div class="ss-canvasbar">'):]
        for chunk in (head, tail):
            for tag in re.findall(r"<button[^>]*>", chunk):
                self.assertRegex(tag, r'class="ss-', tag)

    def test_canvasbar_markup(self):
        self.assertIn('<div class="ss-canvasbar"><p class="ss-help" title="클릭 선택 · ⌘/Ctrl+휠 확대 · ↑↓ 레이어 이동 · Esc 화면 선택">클릭 선택 · ⌘/Ctrl+휠 확대 · ↑↓ 레이어 이동 · Esc 화면 선택</p><div class="ss-zoom">', self.out)
        o = self.out
        self.assertLess(o.index('class="ss-stage"'), o.index('class="ss-canvasbar"'))
        self.assertLess(o.index('class="ss-canvasbar"'), o.index('<div data-slot="center-bottom"'))   # CSS의 [data-slot="center-bottom"]이 아니라 마크업

    def test_top_controls_have_component_classes(self):
        self.assertIn('<label class="ss-toggle"><input type="checkbox" id="ss-pin"> ID 핀</label>', self.out)
        self.assertIn('<select id="ss-device" class="ss-select" aria-label="기기 보기">', self.out)
        self.assertIn('<button type="button" class="ss-tool" data-zoom="fit">맞춤</button>', self.out)
        self.assertIn('<button type="button" class="ss-tool" id="ss-panels" aria-expanded="false">패널</button>', self.out)


class ViewerAssetTest(unittest.TestCase):
    def test_js_has_no_unsafe_calls(self):
        """모델 글이 마크업이나 코드로 들어갈 길과 저장·통신을 막는다."""
        for name in ("viewer.js", "index.js"):
            js = (PLUGIN_DIR / "renderer/assets" / name).read_text(encoding="utf-8")
            for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "localStorage", "fetch("):
                self.assertNotIn(banned, js, name)

    def test_node_width_is_fixed_and_long_label_wraps(self):
        """긴 이름은 노드 폭을 넓히지 않고 줄을 바꾼다. 넓히면 전이도 전체가 줄어 글자가 작아진다(#97)."""
        svg = re.search(r'<svg class="ss-flow".*?</svg>', second_page(), re.S).group(0)
        self.assertEqual(set(re.findall(r'<rect [^>]*width="(\d+)"', svg)), {"150"})
        self.assertIn('<text x="32" y="40" font-size="12">default · default</text>', svg)   # 한 줄이면 전과 같은 마크업
        long = re.search(r'<g class="ss-node" data-state="check-failed">.*?</g>', svg).group(0)
        self.assertEqual(long.count("<tspan"), 2)
        self.assertEqual(re.sub(r"<[^>]+>", "", long), "check-failed · error-recoverable")   # 글은 빠지거나 바뀌지 않는다

    def test_wrap_label(self):
        wrap = html_viewer._wrap_label
        self.assertEqual(wrap("default · default"), ["default · default"])
        self.assertEqual(wrap("check-failed · error-recoverable"), ["check-failed · ", "error-recoverable"])
        for text in ("a" * 80, "s" + "-long-state-name" * 5 + " · default", "가" * 40, "a  b", "", " · ", "next, other-state-id, third"):
            lines = wrap(text)
            self.assertEqual("".join(lines), text)
            for line in lines:
                self.assertLessEqual(html_viewer._text_width(line.rstrip()), html_viewer.LABEL_W, text)


E = IndexEntry
# 목록 테스트·JS 픽스처(js/render_fixtures.py)가 같이 쓰는 입력: 그리지 못한 버전, 현행, 버전 셋, 앱 둘
ENTRIES = [E("sample", "A-001", "스플래시", "v0.0.1", None, False),
           E("sample", "A-001", "스플래시", "v0.1.0", "sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html", True),
           E("sample", "A-002", "로그인", "v0.1.0", "sample/a2-010.html", False),
           E("sample", "A-002", "로그인", "v0.2.0", "sample/a2-020.html", True),
           E("sample", "A-002", "로그인", "v0.2.1", "sample/a2-021.html", False),
           E("admin", "B-001", "대시보드", "v1.0.0", "admin/b1.html", False)]


def layer_row(out, marker):
    """out에서 marker가 여는 태그에 든 레이어 줄 하나."""
    return re.search(r'<li class="ss-layer[^>]*' + marker + r'[^>]*>.*?</li>', out).group(0)


def fake_panel_data(kind="text", name=None, depth=0, el_id="login"):
    return {"layers": [{"id": el_id, "parent": None, "depth": depth, "name": name, "type": kind, "has_children": False}],
            "checks": {"items": []}}


class LayerRowTest(unittest.TestCase):
    def test_layer_row_structure(self):
        out = second_page()
        row = layer_row(out, 'data-el="logo"')
        self.assertIn('data-parent="brand-area"', row)
        self.assertIn('data-depth="2"', row)
        self.assertEqual(row.count('<span class="ss-layer-guide"></span>'), 2)
        self.assertIn('<span class="ss-layer-guide"></span><span class="ss-layer-guide"></span><span class="ss-layer-fold"></span>'
                      '<svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-image"/></svg>', row)
        self.assertIn('<svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>', row)
        self.assertNotIn("<small>image</small>", row)
        self.assertIn('<span class="ss-layer-fold"><button type="button" class="ss-fold" aria-expanded="true"',
                      layer_row(out, 'data-el="brand-area"'))
        screen = layer_row(out, "is-screen")
        self.assertIn('<span class="ss-layer-fold"></span><svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-screen"/></svg>', screen)
        self.assertNotIn("ss-layer-guide", screen)
        self.assertNotIn("ss-layer-vis", screen)
        self.assertEqual(out.count('<svg class="ss-icons"'), 1)
        self.assertLess(out.index('<svg class="ss-icons"'), out.index('<ul class="ss-layers"'))

    def test_guides_match_depth(self):
        rows = html_viewer.layer_rows(fake_panel_data(depth=6))
        row = layer_row(rows, 'data-el="login"')
        self.assertIn('data-depth="7"', row)
        self.assertEqual(row.count('<span class="ss-layer-guide"></span>'), 7)

    def test_unknown_kind_uses_default(self):
        for kind in (None, "", "future_x", '"><x>', "hidden", "default"):
            row = layer_row(html_viewer.layer_rows(fake_panel_data(kind=kind)), 'data-el="login"')
            self.assertIn('<use href="#ss-i-default"/>', row, kind)
            self.assertEqual(row.count("<use "), 2, kind)   # 종류 아이콘 + 숨김 표시
            self.assertNotIn("future_x", row)
            self.assertNotIn("<x>", row)

    def test_name_and_id_rules(self):
        label = lambda **kw: re.search(r'<span class="ss-layer-label">.*?</span>(?=<svg class="ss-layer-vis")',
                                       layer_row(html_viewer.layer_rows(fake_panel_data(**kw)), 'data-el="login"')).group(0)
        self.assertEqual(label(name="로그인"), '<span class="ss-layer-label"><span class="ss-layer-name" title="로그인">로그인</span><small>login</small></span>')
        self.assertEqual(label(name=None), '<span class="ss-layer-label"><span class="ss-layer-name" title="login">login</span></span>')
        self.assertEqual(label(name=""), '<span class="ss-layer-label"><span class="ss-layer-name" title="login">login</span></span>')
        self.assertEqual(label(name="login"), '<span class="ss-layer-label"><span class="ss-layer-name" title="login">login</span></span>')
        self.assertIn('<span class="ss-layer-name" title="a&quot;&lt;b">a&quot;&lt;b</span>', label(name='a"<b'))

    def test_left_section_toggle_markup(self):
        out = second_page()
        for pid, title in (("layers", "레이어"), ("states", "상태 전이"), ("checks", "검사")):
            self.assertIn(f'<section class="ss-panel" data-panel="{pid}"><h2><button type="button" class="ss-panel-toggle" '
                          f'id="ss-panel-{pid}-title" aria-expanded="true" aria-controls="ss-panel-{pid}">{title}</button></h2>'
                          f'<div class="ss-panel-body" id="ss-panel-{pid}" role="group" aria-labelledby="ss-panel-{pid}-title">', out)
        self.assertEqual(len(re.findall(r'id="ss-panel-\w+"', out)), 3)
        self.assertLess(out.index('id="ss-panel-layers"'), out.index('id="ss-panel-states"'))
        self.assertLess(out.index('id="ss-panel-states"'), out.index('id="ss-panel-checks"'))

    def test_icon_key(self):
        from screen_spec.render import layer_icons
        for key in layer_icons.ICONS:
            expect = "default" if key in ("screen", "overlay", "hidden", "default", "external") else key
            self.assertEqual(layer_icons.icon_key(key), expect)
        for kind in (None, "", "future_x", 3, ["text"]):
            self.assertEqual(layer_icons.icon_key(kind), "default")

    def test_before_chain(self):
        layers = [{"id": "outer", "parent": None}, {"id": "mid", "parent": "outer"}, {"id": "gone", "parent": "mid"}]
        self.assertEqual(html_viewer._before_chain(layers, "gone"), ["mid", "outer"])
        self.assertEqual(html_viewer._before_chain(layers, "outer"), [])

    def test_sprite_has_all_keys_in_order(self):
        from screen_spec.render import layer_icons
        self.assertEqual(list(layer_icons.ICONS)[:3], ["screen", "container", "text"])
        self.assertEqual(list(layer_icons.ICONS)[-3:], ["default", "hidden", "external"])
        self.assertEqual(set(layer_icons.ICONS) - {"screen", "overlay", "default", "hidden", "external"},
                         {"container", "text", "button", "link", "input", "image", "list", "loading", "icon", "custom", "legacy"})
        from screen_spec.render import elements
        self.assertLessEqual(set(elements.DRAWERS), set(layer_icons.ICONS), "와이어프레임 종류마다 레이어 아이콘이 있어야 한다")
        sprite = layer_icons.sprite()
        self.assertTrue(sprite.startswith('<svg class="ss-icons" aria-hidden="true"><defs>'))
        self.assertEqual(re.findall(r'<symbol id="ss-i-([\w-]+)" viewBox="0 0 16 16">', sprite), list(layer_icons.ICONS))


class RenderIndexTest(unittest.TestCase):
    def test_index_head_and_script(self):
        out = html_viewer.render_index(ENTRIES)
        self.assertTrue(out.startswith(HEAD_START))
        self.assertEqual(out.count("Content-Security-Policy"), 1)
        self.assertIn(f'<meta name="screen-spec-renderer" content="{RENDERER_VERSION}">', out)
        self.assertNotIn("screen-spec-schema", out)
        self.assertTrue(out.endswith("</html>\n"))
        self.assertEqual(out.count("<script"), 1)
        self.assertNotIn("ss-data", out)
        self.assertEqual(external_refs(out), [])

    def test_index_single_failed_no_current(self):
        out = html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", None, False)])
        self.assertIn('<span class="ss-chip is-dim">v0.0.1 그리지 못함</span>', out)

    def test_index_escapes(self):
        out = html_viewer.render_index([E("a<b", "A-001", 'x&"y', "v<1>", "a/1.html", True),
                                        E("a<b", "A-001", 'x&"y', "v<2>", None, False)])
        for raw in ("<b", 'x&"', "v<1>", "v<2>"):
            self.assertNotIn(raw, out.replace("<b>", "").replace("<body", ""))
        self.assertIn("a&lt;b", out)
        self.assertIn("x&amp;", out)

    def test_index_empty(self):
        out = html_viewer.render_index([])
        self.assertEqual(out.count("<h1"), 1)
        self.assertIn('<p class="ss-index-empty">그린 화면이 없다.</p>', out)
        self.assertNotIn("<table", out)


# 스냅샷 입력: ENTRIES에 현행이 둘인 화면, 현행인데 그리지 못한 화면, 현행 없는 화면을 더한다
SNAPSHOT_ENTRIES = ENTRIES + [E("admin", "B-002", "설정", "v0.0.1", "admin/b2-1.html", True),
                              E("admin", "B-002", "설정", "v0.0.2", "admin/b2-2.html", True),
                              E("admin", "B-003", "알림", "v0.0.1", "admin/b3-1.html", False),
                              E("admin", "B-003", "알림", "v0.0.2", None, True),
                              E("admin", "B-004", "도움말", "v0.0.1", "admin/b4-1.html", False),
                              E("admin", "B-004", "도움말", "v0.0.2", "admin/b4-2.html", False)]


class IndexSnapshotTest(SnapshotCase):
    def test_index_snapshot(self):
        self.assertSnapshot("index/index.html", html_viewer.render_index(SNAPSHOT_ENTRIES))


if __name__ == "__main__":
    unittest.main()
