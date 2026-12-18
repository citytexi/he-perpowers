"""뷰어 compare 패널 데이터와 직전 버전 연결 테스트.

실행: python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py' -v
스냅샷 갱신: SCREEN_SPEC_UPDATE_SNAPSHOTS=1 python3 -m unittest discover -s tests/screen-spec -p 'test_render_compare.py'
"""
import re
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from lintcase import EXAMPLE, V001, bump, fixture02, with_v010  # noqa: E402
from screen_spec import render  # noqa: E402
from screen_spec.lint.core import build_context  # noqa: E402
from screen_spec.model import diff  # noqa: E402
from screen_spec.render import data, html_viewer, source  # noqa: E402
from test_render_elements import SnapshotCase  # noqa: E402
from test_render_html import external_refs  # noqa: E402

PLUGIN_DIR = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
STATUS_BLOCK = """      - id: status-message
        type: text
        description: 확인 실패 이유 안내. 로고 아래
        visible_in: [check-failed, offline]
        a11y: {role: status, live: polite}
        props:
          text:
            check-failed: 연결을 확인하지 못했어요. 다시 시도해 주세요.
            offline: 인터넷에 연결되어 있지 않아요.
          max_length: {chars: 40, lines: 2}
          i18n_key: splash.status
"""
WIDGET_BLOCK = """  - id: widget
    type: custom
    visible_in: [default]
    props:
      html: "<script>alert(2)</script>"
      reason: 차트
"""


def collect(edits, screen_ids=None):
    with tempfile.TemporaryDirectory() as tmp:
        root, _ = lintcase.make_repo(tmp, edits)
        return source.collect(build_context(root, None), screen_ids)


def html_of(inp):
    return render.BACKENDS[render.DEFAULT_FORMAT].screen(inp)


def markup_of(html):
    """<style>·<script>를 뺀 마크업. CSS·JS에 같은 클래스 이름이 있어도 마크업만 본다."""
    return re.sub(r"(?s)<(style|script)\b.*?</\1>", "", html)


def before_block(html):
    """페이지에서 before 행(여는 줄부터 닫는 </div> 줄까지)."""
    start = html.index('<div class="ss-row" data-row="before"')
    end = html.index("\n</div>\n", start) + len("\n</div>")  # 행을 닫는 줄. 프레임은 </div></div>로 닫힌다
    return html[start:end]


def row_block(html, row):
    """페이지에서 data-row가 row인 행."""
    start = html.index(f'<div class="ss-row" data-row="{row}"')
    end = html.index("\n</div>\n", start) + len("\n</div>")  # 행을 닫는 줄. 프레임은 </div></div>로 닫힌다
    return html[start:end]


def removed_status():
    """v0.1.0에서 status-message를 지운 v0.1.1까지 있는 edits."""
    return bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 안내 문구 삭제 | `-status-message` |",
                model_sub=[(STATUS_BLOCK, "")], base=with_v010())


def with_widget_removed():
    """v0.1.0에 custom 요소 widget이 있고 v0.1.1에서 지운 edits."""
    path, text = fixture02("states:\n", WIDGET_BLOCK + "states:\n")
    return bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 위젯 삭제 | `-widget` |",
                model_sub=[(WIDGET_BLOCK, "")], base=with_v010({path: text}))


class CompareTest(SnapshotCase):
    def test_first_version_disabled(self):
        first = collect(with_v010()).inputs[0]
        self.assertEqual(data.panel_data(first)["compare"], {"available": False, "reason": "첫 버전이다"})

    def test_second_version_has_diff(self):
        first, second = collect(with_v010()).inputs
        self.assertIs(second.parent, first)
        got = data.panel_data(second)["compare"]
        want = diff.compare(first.model, second.model, second.doc.history,
                            from_version="v0.0.1", to_version="v0.1.0", screen_id="A-001")
        self.assertTrue(got["available"])
        self.assertEqual(got["diff"], want)
        self.assertEqual(got["before"]["version"], "v0.0.1")

    def test_before_has_only_listed_keys(self):
        got = data.panel_data(collect(with_v010()).inputs[1])["compare"]
        self.assertEqual(set(got["before"]), {"version", "default_state", "states", "layers", "visibility"})
        first = collect(with_v010()).inputs[0]
        want = [st["id"] for st in data.panel_data(first)["states"]]
        self.assertEqual(got["before"]["states"], want)
        self.assertTrue(want and all(isinstance(x, str) for x in got["before"]["states"]))

    def test_internal_error_disables_only_the_tab(self):
        second = collect(with_v010()).inputs[1]
        with mock.patch.object(diff, "compare", side_effect=RuntimeError("boom\nsecond line")):
            got = data.panel_data(second)["compare"]
            html = html_of(second)
        self.assertEqual(got, {"available": False, "reason": "비교 중 내부 오류: RuntimeError: boom"})
        self.assertIn('data-mode="compare" disabled', html)
        self.assertIn('data-mode="inspect"', html)

    def test_parent_failed_disables_compare(self):
        text = (EXAMPLE / V001).read_text(encoding="utf-8")
        self.assertEqual(text.count('schema_version: "0.1"'), 1)
        col = collect(with_v010({V001: text.replace('schema_version: "0.1"', 'schema_version: "9.9"')}))
        self.assertEqual(len(col.inputs), 1)
        second = col.inputs[0]
        self.assertTrue(second.parent_failed)
        self.assertIsNone(second.parent)
        self.assertIn('data-mode="compare" disabled title="직전 버전 v0.0.1 모델에 검증 오류가 있다"', html_of(second))

    def test_mode_tabs_from_panels(self):
        html = html_of(collect(with_v010()).inputs[1])
        markup = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)
        self.assertEqual(re.findall(r'data-mode="(\w+)"', markup), ["inspect", "compare"])
        self.assertNotIn('data-mode="compare" disabled>비교', html)

    def test_screen_filter_still_links_parent(self):
        second = collect(with_v010(), {"A-001"}).inputs[1]
        self.assertTrue(data.panel_data(second)["compare"]["available"])

    def test_before_matches_parent_values(self):
        first, second = collect(with_v010()).inputs
        before = data.panel_data(second)["compare"]["before"]
        own = data.panel_data(first)
        self.assertEqual(before["layers"], own["layers"])
        self.assertEqual(before["visibility"], own["visibility"])

    def test_before_row_snapshot(self):
        second = collect(with_v010()).inputs[1]
        html = html_of(second)
        block = before_block(html)
        self.assertEqual(block, html_viewer.compare_center(second, data.panel_data(second)))
        self.assertTrue(block.startswith('<div class="ss-row" data-row="before" data-version="v0.0.1" hidden>\n'
                                         '<p class="ss-row-head">as-is · v0.0.1</p>\n'), block[:200])
        self.assertEqual(block.count('<section class="ss-wire-before" data-state="'), 4)
        self.assertIn('<div class="ss-cell" data-state="default"><p class="ss-frame-label"><b>default</b> 기본</p>'
                      '<div class="ss-frame" data-state="default" data-version="v0.0.1">', block)
        self.assertSnapshot("compare/before-row.html", block + "\n")

    def test_row_heads(self):
        html = html_of(collect(with_v010()).inputs[1])
        self.assertIn('<p class="ss-row-head">as-is · v0.0.1</p>', html)
        self.assertIn('<p class="ss-row-head" hidden>to-be · v0.1.0</p>', html)

    def test_columns_align_both_ways(self):
        """한쪽 버전에만 있는 상태가 양쪽에 있어도 두 행의 열 순서가 같다. 없는 쪽은 빈칸."""
        added = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 빈 상태 추가 | `+empty` |",
                     model_sub=[("states:\n", "states:\n  - id: empty\n    kind: empty\n")], base=with_v010())
        swapped = bump("v0.1.2", "| v0.1.2 | 2026-11-29 | 빈 상태를 재시도로 | `-empty` `+retrying` |",
                       model_sub=[("  - id: empty\n    kind: empty\n", "  - id: retrying\n    kind: loading\n")], base=added)
        html = markup_of(html_of(collect(swapped).inputs[3]))
        cols = r'<div class="ss-cell[^"]*" data-state="([^"]+)"'
        before, after = row_block(html, "before"), row_block(html, "after")
        expected = ["retrying", "default", "loading", "check-failed", "offline", "empty"]
        self.assertEqual(re.findall(cols, before), expected)
        self.assertEqual(re.findall(cols, after), expected)
        self.assertIn('<div class="ss-cell is-missing" data-state="retrying">', before)
        self.assertIn('<div class="ss-cell is-missing" data-state="empty" hidden>', after)

    def test_legend_in_chipbar(self):
        html = markup_of(html_of(collect(with_v010()).inputs[1]))
        start = html.index('<div class="ss-chipbar"><div class="ss-tabs" role="tablist">')
        tabs_end = html.index("</div>", start)
        legend = html.index('<p class="ss-legend"', start)
        self.assertLess(tabs_end, legend)
        self.assertTrue(html[html.index("</p>", legend):].startswith("</p></div>"))

    def test_removed_layers_snapshot(self):
        """삭제된 요소 줄은 옛 위치(직전 버전에서 바로 앞이던 feedback-area 뒤)에 옛 부모·깊이로 들어간다."""
        inputs = collect(removed_status()).inputs
        self.assertEqual([("v%d.%d.%d" % i.version) for i in inputs], ["v0.0.1", "v0.1.0", "v0.1.1"])
        third = inputs[2]
        d = data.panel_data(third)
        self.assertTrue(d["compare"]["available"])
        rows = html_viewer.layer_rows(d)
        removed = '<li class="ss-layer is-removed" data-el="status-message" data-parent="feedback-area" data-chain="[&quot;feedback-area&quot;]" data-depth="2" hidden>'
        self.assertIn(removed, rows)
        row = re.search(re.escape(removed) + r'.*?</li>', rows).group(0)
        self.assertEqual(row.count('<span class="ss-layer-guide"></span>'), 2)
        self.assertIn('<span class="ss-layer-fold"></span><svg class="ss-layer-icon" aria-hidden="true"><use href="#ss-i-text"/></svg>', row)
        self.assertIn('<svg class="ss-layer-vis" aria-hidden="true"><use href="#ss-i-hidden"/></svg>', row)
        order = re.findall(r'<li class="ss-layer[^"]*" data-el="([^"]+)"', rows)
        self.assertEqual(order, ["brand-area", "logo", "feedback-area", "status-message", "retry-button"])
        self.assertIn(f'<ul class="ss-layers" data-panel-body="layers">{rows}</ul>', html_of(third))
        self.assertSnapshot("compare/layers-removed.html", rows + "\n")

    def test_removed_rows_follow_old_order(self):
        """맨 앞에서 지운 요소는 맨 위에, 부모도 지운 요소는 그 부모 뒤에 온다. 지금 레이어 순서는 그대로다."""
        def layer(eid, parent, depth):
            return {"id": eid, "parent": parent, "depth": depth, "name": None, "type": "text", "has_children": False}
        before = [layer("a", None, 0), layer("a1", "a", 1), layer("b", None, 0), layer("c", None, 0), layer("c1", "c", 1)]
        now = [layer("b", None, 0), layer("x", None, 0)]
        gone = ["a", "a1", "c", "c1"]
        d = {"layers": now, "checks": {"items": []},
             "compare": {"available": True, "before": {"layers": before},
                         "diff": {"elements": [{"id": i, "change": "removed"} for i in gone]}}}
        rows = html_viewer.layer_rows(d)
        self.assertEqual(re.findall(r'data-el="([^"]+)"', rows), ["a", "a1", "b", "c", "c1", "x"])
        self.assertIn('data-el="a1" data-parent="a" data-chain="[&quot;a&quot;]" data-depth="2" hidden', rows)
        self.assertIn('data-el="c" data-depth="1" hidden', rows)

    def test_chain_is_json_array(self):
        """data-chain은 옛 사슬(부모부터)의 JSON 배열이다. ID에 공백이 있어도 나뉘지 않는다."""
        row = html_viewer._layer_row("x", None, "text", "mid", 3, False, 0, True, chain=("mid", "outer box"))
        self.assertIn('data-chain="[&quot;mid&quot;,&quot;outer box&quot;]"', row)
        self.assertNotIn("data-chain", html_viewer._layer_row("x", None, "text", None, 1, False, 0, True))

    def test_no_removed_rows_without_removals(self):
        second = collect(with_v010()).inputs[1]
        self.assertNotIn("is-removed", html_viewer.layer_rows(data.panel_data(second)))
        self.assertNotIn("is-removed", markup_of(html_of(second)))

    def test_first_version_has_no_before(self):
        html = markup_of(html_of(collect(with_v010()).inputs[0]))
        self.assertNotIn('data-row="before"', html)
        self.assertIn('<div class="ss-row" data-row="after" data-version="v0.0.1">', html)
        self.assertNotIn("ss-wire-before", html)
        self.assertNotIn("is-removed", html)

    def test_missing_state_in_before(self):
        """지금 버전에만 있는 상태는 직전 프레임에 '이 버전에 없는 상태'."""
        edits = bump("v0.1.1", "| v0.1.1 | 2026-11-28 | 빈 상태 추가 | `+empty` |",
                     model_sub=[("states:\n", "states:\n  - id: empty\n    kind: empty\n")], base=with_v010())
        third = collect(edits).inputs[2]
        block = before_block(html_of(third))
        self.assertIn('<div class="ss-cell is-missing" data-state="empty">', block)
        self.assertIn('<section class="ss-wire-before is-missing" data-state="empty">이 버전에 없는 상태</section>', block)

    def test_no_external_resources(self):
        self.assertEqual(external_refs(html_of(collect(with_v010()).inputs[1])), [])

    def test_custom_in_before_is_sandboxed(self):
        inputs = collect(with_widget_removed()).inputs
        third = inputs[2]
        html = html_of(third)
        block = before_block(html)
        self.assertIn('<iframe sandbox="" srcdoc="&lt;script&gt;alert(2)&lt;/script&gt;"', block)
        self.assertNotIn("<script>alert(2)", html)
        self.assertEqual(block.count("<iframe"), block.count('<iframe sandbox="" srcdoc="'))

    def test_js_knows_compare_hash(self):
        js = (PLUGIN_DIR / "renderer/assets/viewer.js").read_text(encoding="utf-8")
        self.assertIn("compare/", js)
        self.assertIn("is-compare", js)

    def test_legend_only_when_available(self):
        first, second = collect(with_v010()).inputs
        legend = "+ 추가 · ~ 속성 · ↕ 위치 · − 삭제 · ! 이유 없음"
        self.assertIn(legend, re.sub(r"<[^>]+>", "", html_of(second)))
        self.assertNotIn("ss-legend", markup_of(html_of(first)))


if __name__ == "__main__":
    unittest.main()
