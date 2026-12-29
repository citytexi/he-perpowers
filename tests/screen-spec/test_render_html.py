"""html-viewer 백엔드 테스트: 문서 뼈대, 결정성, 외부 참조 0개, 이스케이프, 목록.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py' -v
목록 스냅샷 갱신: SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_html.py'
"""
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
from screen_spec import render  # noqa: E402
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


def second_input(edits=None):
    return collect(with_v010(edits)).inputs[1]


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
    def setUp(self):
        self.inp = second_input()
        self.out = render_screen(self.inp)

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
            out = render_screen(self.inp)
        finally:
            panels.PANELS.remove(extra)
        self.assertIn('data-panel="extra"', out)
        self.assertEqual(json.loads(extract_ss_data(out))["extra"], {"n": 1})

    def test_same_bytes_twice(self):
        self.assertEqual(self.out, render_screen(second_input()))

    def test_no_external_refs(self):
        self.assertEqual(external_refs(self.out), [])

    def test_csp_blocks_custom_remote_loads(self):
        """custom html의 바깥 이미지는 CSP가 막는다. srcdoc iframe은 부모 문서의 정책을 물려받는다."""
        out = render_screen(second_input(remote_img_model()))
        self.assertTrue(out.startswith(HEAD_START))
        self.assertEqual(out.count("Content-Security-Policy"), 1)
        self.assertIn('srcdoc="&lt;img src=&quot;https://example.invalid/p.png&quot;&gt;"', out)
        self.assertLess(out.index("screen-spec-source"), 1024)

    def test_backend_registered(self):
        b = render.BACKENDS["html-viewer"]
        self.assertEqual((b.name, b.suffix, b.screen, b.index), ("html-viewer", ".html", render_screen, html_viewer.render_index))

    def test_layer_badge(self):
        out = render_screen(collect({}).inputs[0])
        line = lambda marker: next(l for l in out.split("<li ") if marker in l and "ss-layer" in l)
        self.assertIn('<span class="ss-badge">⚠4</span>', line('data-el="retry-button"'))
        self.assertIn('<span class="ss-badge">⚠2</span>', line('data-el="logo"'))
        self.assertIn('<span class="ss-badge">⚠1</span>', line("is-screen"))
        # v0.1.0 레이어에는 경고 배지가 없다(비교용 직전 프레임의 '노출 미지정' 배지는 레이어 밖이다)
        self.assertNotIn('class="ss-badge"', re.search(r'<ul class="ss-layers".*?</ul>', self.out, re.S).group(0))

    def test_checks_summary(self):
        out = render_screen(collect({}).inputs[0])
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

    def setUp(self):
        self.out = render_screen(second_input())
        self.bar = flow_bar(self.out)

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
        bar = flow_bar(render_screen(collect(with_v010()).inputs[0]))
        self.assertNotIn("ss-flow-tr", bar)
        self.assertNotIn("ss-chip", flow_bar(self.out))   # 전환 방식은 누를 수 있는 칩 모양을 쓰지 않는다(critique F3)
        self.assertEqual(bar.count('data-kind="missing"'), 2)

    def test_flow_icons_in_sprite(self):
        self.assertEqual(self.out.count('<symbol id="ss-i-external"'), 1)
        self.assertEqual(self.out.count('<symbol id="ss-i-screen"'), 1)

    def test_compare_page_shows_to_be_flow(self):
        new, old = second_input(), collect(with_v010()).inputs[0]
        from screen_spec.model import diff
        result = diff.compare(old.model, new.model, new.doc.history, from_version="v0.0.1", to_version="v0.1.0", screen_id="A-001")
        bar = flow_bar(html_viewer.render_diff_page(new, old, result))
        self.assertEqual(bar.count('<span class="ss-flow-tr" data-transition="replace">바꾸기</span>'), 2)

    def test_flow_labels(self):
        """노드는 모델 값(external)을 글자로 보이지 않는다. 표시 이름·전환 방식 글자는 test_flow_bar_nodes가 본다."""
        self.assertNotIn('>external<', self.bar)

    def test_flow_unknown_transition_rendered(self):
        """표에 없는 전환 방식은 모델 값 그대로 글자와 data-transition에 남는다."""
        inp = second_input()
        inp.norm.next = [{"to": ["A-002"], "transition": "fade"}]
        self.assertIn('<span class="ss-flow-tr" data-transition="fade">fade</span>', flow_bar(render_screen(inp)))

    def test_flow_heads_count_and_me(self):
        self.assertRegex(self.bar, r'<p class="ss-flow-head">진입 <span class="ss-flow-count">\d+</span></p>')
        self.assertRegex(self.bar, r'<p class="ss-flow-head">다음 화면 <span class="ss-flow-count">\d+</span></p>')
        self.assertIn('<div class="ss-flow-col is-me"><p class="ss-flow-head">이 화면</p><span class="ss-flow-node is-current"', self.bar)

    def test_flow_when_no_static_tabindex(self):
        """조건은 잘렸을 때만 탭으로 닿는다. 잘림은 배치 뒤에야 알 수 있어 tabindex는 viewer.js가 붙인다."""
        self.assertIn('<span class="ss-flow-when" title="앱 아이콘으로 실행">', self.bar)
        self.assertNotIn("tabindex", self.bar)

    def test_flow_scalar_when(self):
        rows = flow._rows({"when": 0, "to": "A-002"}, "to", {}, True)
        self.assertEqual(rows[0]["when"], "0")
        self.assertEqual(flow._rows({"when": False, "to": "A-002"}, "to", {}, True)[0]["when"], "false")
        self.assertIsNone(flow._rows({"when": ["x"], "to": "A-002"}, "to", {}, True)[0]["when"])

    def test_flow_text_scalars(self):
        self.assertEqual(flow._text(True), "true")
        self.assertEqual(flow._text(1.5), "1.5")
        self.assertEqual(flow._rows({"to": "A-002", "transition": True}, "to", {}, True)[0]["transition"], "true")

    def test_flow_unknown_transition_as_is(self):
        self.assertEqual(flow.transition_label("fade"), "fade")
        self.assertEqual(flow.transition_label("push"), "쌓기")

    def test_flow_unknown_target_as_is(self):
        self.assertEqual(flow.target_label("external"), "앱 밖")
        self.assertEqual(flow.target_label("elsewhere"), "elsewhere")

    def test_flow_label_tables_split(self):
        """대상 값과 전환 방식 값은 표가 따로다. 값이 겹쳐도 한 표의 모양을 바꾸지 않는다."""
        self.assertEqual(set(flow.TARGET_LABELS), {"external"})
        self.assertEqual(set(flow.TRANSITION_LABELS), {"push", "replace", "modal", "reset"})
        self.assertFalse(hasattr(flow, "LABELS"))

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
        cls.out = render_screen(second_input())

    def test_help_has_title(self):
        self.assertRegex(self.out, r'<p class="ss-help" title="([^"]+)">\1</p>')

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

    def test_panels_button(self):
        self.assertIn('<button type="button" class="ss-tool" id="ss-panels" aria-expanded="false">패널</button>', self.out)


class ViewerAssetTest(unittest.TestCase):
    def test_js_contract(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        for needle in ('getElementById("ss-data")', "hashchange", "scrollIntoView", "default_state"):
            self.assertIn(needle, js)
        for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "localStorage", "fetch("):
            self.assertNotIn(banned, js)

    def test_js_panels_toggle(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('getElementById("ss-panels")')
        block = js[start:js.index("\n  }\n", start)]
        self.assertIn('"is-panels-open"', block)
        self.assertIn('"aria-expanded"', block)
        self.assertNotIn("setZoom", block)
        self.assertNotIn("fit(", block)

    def test_space_only_over_stage(self):
        """마우스가 캔버스 밖(패널 위)이면 Space는 브라우저 기본 동작(스크롤)을 한다(#74)."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('if (e.key === " ") { e.preventDefault(); body.classList.add("is-space"); }')
        guard = js[js.rfind("function", 0, start):start]
        self.assertIn('if (!stage || !stage.matches(":hover")) { return; }', guard)
        self.assertNotIn("overStage", js)
        self.assertNotIn("pointerenter", js)

    def test_compare_center_no_unused_kind(self):
        """쓰지 않는 old_kind를 두지 않는다(#76)."""
        src = (PLUGIN_DIR / "scripts/screen_spec/render/html_viewer.py").read_text(encoding="utf-8")
        self.assertNotIn("old_kind", src)

    def test_reveal_cell_excludes_scrollbar(self):
        """칸 보임 판정은 세로 스크롤바 폭을 뺀 보이는 영역으로 한다(#74)."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function revealCell(")
        body = js[start:js.index("\n  }\n", start)]
        self.assertIn("stage.clientLeft + stage.clientWidth", body)
        self.assertNotIn("s.right", body)

    def test_label_click_keeps_selection(self):
        """다른 칸 이름표를 누르면 현재 상태만 바뀌고 선택은 그대로다(#74)."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('document.addEventListener("click"')
        handler = js[start:js.index("\n  });\n", start)]
        self.assertLess(handler.index('t.closest(".ss-frame-label")'), handler.index("select(null);\n      pickCell(t);"))

    def test_js_cells(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        for needle in ("'.ss-row[data-row=\"after\"] .ss-cell:not(.is-missing)'", "function cellOf(", "function revealCell(", '"is-current"'):
            self.assertIn(needle, js)
        self.assertNotIn('stateIds(".ss-wire', js)

    def test_js_states_from_after_row(self):
        """상태 목록은 to-be 행 칸에서만 읽는다. as-is 행 칸이 섞이면 상태 ID가 두 번 들어간다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        self.assertIn("stateIds('.ss-row[data-row=\"after\"] .ss-cell:not(.is-missing)')", js)
        self.assertIn("stateIds('.ss-row[data-row=\"after\"] .ss-cell')", js)

    def test_js_compare_shows_all_cells(self):
        """비교 모드는 두 행의 모든 칸을 보이고, 검사 모드는 as-is 행·행 머리·to-be 빈칸을 감춘다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function applyState(")
        state = js[start:js.index("\n  }\n", start)]
        self.assertIn('c.hidden = mode !== "compare" && c.classList.contains("is-missing");', state)
        self.assertNotIn("? !on", state)
        start = js.index("function applyMode(")
        mode_body = js[start:js.index("\n  }\n", start)]
        self.assertIn('r.getAttribute("data-row") === "before"', mode_body)
        self.assertIn(".ss-row-head", mode_body)

    def test_cell_of_skips_hidden_row(self):
        """검사 모드에서 as-is 행은 감춰져 있다. 그 칸으로 스크롤·맞춤을 계산하면 위치가 0이라 어긋난다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function cellOf(")
        self.assertIn('c.closest(".ss-row").hidden', js[start:js.index("\n  }\n", start)])

    def test_js_no_before_box(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        for gone in ('".ss-before"', "beforeBox", "beforeWires"):
            self.assertNotIn(gone, js)

    def test_pick_cell_in_compare(self):
        """비교 모드에서도 칸을 누르면 그 열이 현재 상태가 되고, 칩으로 열을 옮기면 그 열로 스크롤한다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function pickCell(")
        self.assertNotIn('mode === "compare"', js[start:js.index("\n  }\n", start)])
        start = js.index("function applyState(")
        state = js[start:js.index("\n  }\n", start)]
        self.assertIn("revealCell(id);", state)
        self.assertNotIn('if (mode !== "compare") { revealCell', state)

    def test_pan_room_both_sides(self):
        """프레임 줄 양옆에 캔버스 보이는 폭의 절반씩 끌 여유를 둔다. 내용이 좁아도 캔버스 두 배 폭을 끌 수 있다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function panRoom()")
        self.assertIn("stage.clientWidth / 2", js[start:js.index("\n  }\n", start)])
        start = js.index("function setZoom(")
        body = js[start:js.index("\n  }\n", start)]
        for needle in ("panRoom()", "scaler.style.paddingLeft", "scaler.style.paddingRight"):
            self.assertIn(needle, body)

    def test_pan_room_top_bottom(self):
        """세로도 위아래에 캔버스 보이는 높이의 절반씩 끌 여유를 둔다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function panRoomY()")
        self.assertIn("stage.clientHeight / 2", js[start:js.index("\n  }\n", start)])
        start = js.index("function setZoom(")
        body = js[start:js.index("\n  }\n", start)]
        for needle in ("panRoomY()", "scaler.style.paddingTop", "scaler.style.paddingBottom"):
            self.assertIn(needle, body)

    def test_room_change_keeps_content_in_place(self):
        """창 크기가 바뀌어 끌 여유가 달라지면 그만큼 스크롤도 옮겨 내용이 화면에서 움직이지 않는다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function setZoom(")
        body = js[start:js.index("\n  }\n", start)]
        self.assertIn("var dx = rx - (parseInt(scaler.style.paddingLeft, 10) || 0), dy = ry - (parseInt(scaler.style.paddingTop, 10) || 0);", body)
        # 여유를 넓힌 뒤에 옮긴다(먼저 옮기면 스크롤 범위에 걸려 잘린다)
        self.assertLess(body.index("scaler.style.paddingTop = "), body.index("stage.scrollLeft += dx;"))
        self.assertIn("stage.scrollTop += dy;", body)

    def test_fit_shows_content_top(self):
        """맞춤은 세로로 내용 맨 위를 캔버스 위에 둔다(위 여유가 먼저 보이지 않게)."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function fit()")
        self.assertIn("stage.scrollTop = panRoomY();", js[start:js.index("\n  }\n", start)])

    def test_fit_centers_content(self):
        """맞춤은 내용을 가운데에 둔다(여유 공간이 먼저 보이지 않게). 하한이면 현재 칸을 왼쪽에 둔다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function fit()")
        body = js[start:js.index("\n  }\n", start)]
        self.assertIn("stage.scrollLeft = panRoom() + (scaler.clientWidth - 2 * panRoom() - stage.clientWidth) / 2;", body)
        self.assertIn("cellOf(current)", body)

    def test_resize_updates_room_not_zoom(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('window.addEventListener("resize"')
        self.assertIn("setZoom(zoom)", js[start:js.index(";\n", start)])

    def test_js_fit_and_pan(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        for needle in ("FIT_MIN = 50", "FIT_MAX = 100", "DRAG_SLOP = 4", "pointerdown", "setPointerCapture",
                       'pointerType === "touch"', '"is-panning"', '"is-space"'):
            self.assertIn(needle, js)
        start = js.index("function fit()")
        fit_body = js[start:js.index("\n  }\n", start)]
        self.assertNotIn("clientHeight", fit_body)

    def test_space_ignored_in_inputs(self):
        """입력 칸에서는 Space를 가로채지 않는다. 버튼은 가로챈다(포커스가 남은 버튼이 눌리지 않게)."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('if (e.key === " ") { e.preventDefault(); body.classList.add("is-space"); }')
        guard = js[js.rfind("function", 0, start):start]
        self.assertIn('if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") { return; }', guard)
        self.assertNotIn("BUTTON", guard)

    def test_space_keyup_does_not_press_button(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index('addEventListener("keyup"')
        handler = js[start:js.index("});", start)]
        self.assertIn("preventDefault", handler)

    def test_pan_ends_without_button(self):
        """버튼을 뗀 이벤트를 놓쳐도(캔버스 밖, 스크롤바, 창 전환) 이동이 이어지지 않는다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        down = js[js.index('addEventListener("pointerdown"'):js.index('addEventListener("pointermove"')]
        self.assertLess(down.index("pan = null;"), down.index("return;"))
        self.assertIn("e.offsetX >= stage.clientWidth || e.offsetY >= stage.clientHeight", down)
        self.assertIn('closest(".ss-frame")', down)
        move = js[js.index('addEventListener("pointermove"'):js.index("var endPan")]
        self.assertIn("(e.buttons & 1) === 0", move)

    def test_fit_once_per_mode_after_state(self):
        """맞춤은 모드마다 처음 들어갈 때 한 번, 현재 상태가 정해진 뒤에."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function applyHash()")
        body = js[start:js.index("\n  }\n", start)]
        self.assertLess(body.index("applyState("), body.index("fit();"))
        self.assertIn("fitted[mode]", body)
        tail = js[js.rindex("applyHash();"):]
        self.assertNotIn("fit();", tail)

    def test_only_layer_row_uses_scroll_into_view(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        self.assertEqual(js.count("scrollIntoView"), 1)
        self.assertIn("row.scrollIntoView", js)

    def test_reveal_cell_scrolls_stage_only(self):
        """scrollIntoView는 overflow:hidden인 .ss-center까지 스크롤해 칩 줄을 가린다. 캔버스 가로 스크롤만 쓴다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function revealCell(")
        body = js[start:js.index("\n  }\n", start)]
        self.assertNotIn("scrollIntoView", body)
        self.assertIn("stage.scrollLeft", body)
        self.assertNotIn("scrollTop", body)

    def test_fit_floor_keeps_current_state(self):
        """맞춤 하한일 때 왼쪽에 두는 칸은 현재 상태(해시로 연 상태). 해시가 없으면 현재 상태가 기본 상태다."""
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        start = js.index("function fit()")
        body = js[start:js.index("\n  }\n", start)]
        self.assertIn("cellOf(current)", body)
        self.assertNotIn("default_state", body)

    def test_current_cell_outline_both_modes(self):
        """현재 열은 두 모드 모두 칸 테두리와 이름표 강조색으로 보인다(비교 모드에서는 두 행 칸 모두)."""
        css = (PLUGIN_DIR / "renderer/assets/viewer.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"(^|\n)\.ss-cell\.is-current \.ss-frame \{")
        self.assertNotIn("body:not(.is-compare)", css)
        self.assertNotIn("body.is-compare .ss-frame-label", css)

    def test_hash_decode_is_guarded(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        calls = [m.start() for m in re.finditer(r"decodeURIComponent\(", js)]
        self.assertTrue(calls)
        for at in calls:
            line_start = js.rfind("\n", 0, at) + 1
            self.assertIn("try {", js[line_start:at])

    def test_state_svg_scales_to_panel(self):
        svg = re.search(r'<svg class="ss-flow"[^>]*>', render_screen(second_input())).group(0)
        self.assertIn("viewBox=", svg)
        self.assertNotRegex(svg, r'\swidth=')
        self.assertNotRegex(svg, r'\sheight=')

    def test_node_width_is_fixed_and_long_label_wraps(self):
        """긴 이름은 노드 폭을 넓히지 않고 줄을 바꾼다. 넓히면 전이도 전체가 줄어 글자가 작아진다(#97)."""
        out = render_screen(second_input())
        svg = re.search(r'<svg class="ss-flow".*?</svg>', out, re.S).group(0)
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

    def test_css_has_device_classes(self):
        css = (PLUGIN_DIR / "renderer/assets/viewer.css").read_text(encoding="utf-8")
        for cls in (".device-phone", ".device-small", ".device-tablet", ".font-200", ".dark", ".show-hidden", ".show-ids", ".is-unspecified"):
            self.assertIn(cls, css)

    def test_layer_fold_markup(self):
        out = render_screen(second_input())
        row = re.search(r'<li class="ss-layer" data-el="brand-area"[^>]*>.*?</li>', out).group(0)
        self.assertIn('class="ss-fold" aria-expanded="true"', row)
        self.assertIn("data-parent", re.search(r'<li class="ss-layer" data-el="logo"[^>]*>', out).group(0))
        self.assertIn('data-parent="brand-area"', re.search(r'<li class="ss-layer" data-el="logo"[^>]*>', out).group(0))

    def test_help_line_and_zoom_readout(self):
        out = render_screen(second_input())
        self.assertIn('class="ss-help"', out)
        self.assertIn("<output>100%</output>", out)


E = IndexEntry
# 목록 테스트·JS 픽스처(js/render_fixtures.py)가 같이 쓰는 입력: 그리지 못한 버전, 현행, 버전 셋, 앱 둘
ENTRIES = [E("sample", "A-001", "스플래시", "v0.0.1", None, False),
           E("sample", "A-001", "스플래시", "v0.1.0", "sample/A-001_스플래시/A-001-스플래시-기획-v0.1.0.html", True),
           E("sample", "A-002", "로그인", "v0.1.0", "sample/a2-010.html", False),
           E("sample", "A-002", "로그인", "v0.2.0", "sample/a2-020.html", True),
           E("sample", "A-002", "로그인", "v0.2.1", "sample/a2-021.html", False),
           E("admin", "B-001", "대시보드", "v1.0.0", "admin/b1.html", False)]


def index_row(out, screen_id):
    """목록 출력에서 screen_id 화면 줄(<tr class="ss-index-row">…</tr>) 하나."""
    rows = [r for r in re.findall(r'<tr class="ss-index-row">.*?</tr>', out, re.S)
            if f'<td class="ss-index-id">{screen_id}</td>' in r]
    assert len(rows) == 1, (screen_id, rows)
    return rows[0]


def menu_versions(row):
    """화면 줄 메뉴 목록의 버전 글자 순서."""
    menu = re.search(r'<ul class="ss-menu-list">(.*?)</ul>', row, re.S).group(1)
    return re.findall(r"<li[^>]*>(?:<a [^>]*>|<span>)(v[\d.]+)", menu)


def layer_row(out, marker):
    """out에서 marker가 여는 태그에 든 레이어 줄 하나."""
    return re.search(r'<li class="ss-layer[^>]*' + marker + r'[^>]*>.*?</li>', out).group(0)


def fake_panel_data(kind="text", name=None, depth=0, el_id="login"):
    return {"layers": [{"id": el_id, "parent": None, "depth": depth, "name": name, "type": kind, "has_children": False}],
            "checks": {"items": []}}


class LayerRowTest(unittest.TestCase):
    def test_layer_row_structure(self):
        out = render_screen(second_input())
        row = layer_row(out, 'data-el="logo"')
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

    def test_badge_after_label(self):
        row = layer_row(render_screen(collect({}).inputs[0]), 'data-el="retry-button"')
        self.assertRegex(row, r'</span><svg class="ss-layer-vis"[^>]*><use href="#ss-i-hidden"/></svg><span class="ss-badge">⚠4</span></li>$')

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
        self.assertIn('<span class="ss-layer-name" title="&lt;b&gt;">&lt;b&gt;</span>', label(name="<b>"))

    def test_left_section_toggle_markup(self):
        out = render_screen(second_input())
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

    def test_screen_kind_gets_default_icon(self):
        from screen_spec.render import layer_icons
        self.assertEqual(layer_icons.icon_key("screen"), "default")

    def test_layer_name_title_escaped(self):
        row = layer_row(html_viewer.layer_rows(fake_panel_data(name='a"<b')), 'data-el="login"')
        self.assertIn('<span class="ss-layer-name" title="a&quot;&lt;b">a&quot;&lt;b</span>', row)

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

    def test_index_tables_per_app(self):
        out = html_viewer.render_index(ENTRIES)
        self.assertEqual((out.count("<section"), out.count("<table>"), out.count("<thead>")), (2, 2, 2))
        self.assertEqual(out.count('<tr><th scope="col">ID</th><th scope="col">화면</th><th scope="col">버전</th></tr>'), 2)
        self.assertEqual(out.count('<tr class="ss-index-row">'), 3)
        self.assertLess(out.index("<h2>sample</h2>"), out.index("<h2>admin</h2>"))

    def test_index_current_chip(self):
        row = index_row(html_viewer.render_index(ENTRIES), "A-002")
        self.assertIn('<a class="ss-chip is-current" href="sample/a2-020.html">v0.2.0 <b>현행</b></a>', row)

    def test_index_menu_order_and_count(self):
        row = index_row(html_viewer.render_index(ENTRIES), "A-002")
        self.assertIn("<summary>전체 3</summary>", row)
        self.assertEqual(menu_versions(row), ["v0.2.1", "v0.2.0", "v0.1.0"])
        self.assertIn('<li class="is-current"><a href="sample/a2-020.html">v0.2.0 <em>현행</em></a></li>', row)

    def test_index_failed_version(self):
        row = index_row(html_viewer.render_index(ENTRIES), "A-001")
        self.assertIn('<li class="is-dim"><span>v0.0.1 <em>그리지 못함</em></span></li>', row)
        self.assertNotIn(">v0.0.1</a>", row)

    def test_index_single_version_no_menu(self):
        row = index_row(html_viewer.render_index(ENTRIES), "B-001")
        self.assertNotIn("ss-menu", row)
        self.assertIn('<a class="ss-chip" href="admin/b1.html">v1.0.0</a>', row)

    def test_index_no_current(self):
        row = index_row(html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", "a/1.html", False),
                                                  E("a", "A-001", "x", "v0.0.2", "a/2.html", False)]), "A-001")
        self.assertIn('<span class="ss-index-none">현행 없음</span>', row)
        self.assertIn('<details class="ss-menu"><summary>전체 2</summary>', row)

    def test_index_single_failed_no_current(self):
        row = index_row(html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", None, False)]), "A-001")
        self.assertIn('<span class="ss-chip is-dim">v0.0.1 그리지 못함</span>', row)

    def test_index_failed_current(self):
        row = index_row(html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", None, True)]), "A-001")
        self.assertIn('<span class="ss-chip is-current is-dim">v0.0.1 <b>현행</b> 그리지 못함</span>', row)

    def test_index_failed_current_in_menu(self):
        """현행인데 그리지 못한 버전도 메뉴에 현행 표시를 둔다(목록이 데이터를 고쳐 읽지 않는다)."""
        row = index_row(html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", "a/1.html", False),
                                                  E("a", "A-001", "x", "v0.0.2", None, True)]), "A-001")
        self.assertIn('<li class="is-current is-dim"><span>v0.0.2 <em>현행 · 그리지 못함</em></span></li>', row)

    def test_index_two_currents(self):
        row = index_row(html_viewer.render_index([E("a", "A-001", "x", "v0.0.1", "a/1.html", True),
                                                  E("a", "A-001", "x", "v0.0.2", "a/2.html", True)]), "A-001")
        self.assertIn('<a class="ss-chip is-current" href="a/2.html">v0.0.2 <b>현행</b></a>', row)
        self.assertEqual(row.count('<li class="is-current">'), 2)

    def test_index_href_unchanged(self):
        out = html_viewer.render_index(ENTRIES)
        self.assertIn('href="sample/A-001_%EC%8A%A4%ED%94%8C%EB%9E%98%EC%8B%9C/A-001-%EC%8A%A4', out)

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

    def test_index_deterministic(self):
        self.assertEqual(html_viewer.render_index(ENTRIES), html_viewer.render_index(list(ENTRIES)))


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
