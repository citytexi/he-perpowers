"""뷰어 디자인 테스트: DESIGN.md 토큰·컴포넌트와 viewer.css 일치, 원값 금지, 대비, 누르는 크기.

DESIGN.md는 렌더러 입력이 아니다. 두 파일을 각각 손으로 쓰고 이 테스트가 둘이 맞는지 본다.
배치와 동작은 CSS 글자로 보지 않고 browser/(실제 Chromium)와 js/(jsdom)가 본다.
"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_DIR = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
sys.path.insert(0, str(PLUGIN_DIR / "scripts"))

from screen_spec import yamlio  # noqa: E402

DESIGN = (PLUGIN_DIR / "renderer/DESIGN.md").read_text(encoding="utf-8")
CSS = re.sub(r"/\*.*?\*/", "", (PLUGIN_DIR / "renderer/assets/viewer.css").read_text(encoding="utf-8"), flags=re.S)
FRONT = yamlio.load_text(re.match(r"---\n(.*?)\n---\n", DESIGN, re.S).group(1))


def css_rules(text):
    """(선택자, {속성: 값}) 목록. @media 안쪽은 그대로 펼치고, @container 안쪽은 선택자 앞에 조건을 붙인다."""
    out, scope = [], ""
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}|([^{}]+)\{|\}", text):
        if m.group(1):
            pairs = (d.partition(":") for d in m.group(2).split(";") if d.strip())
            out.append((scope + " ".join(m.group(1).split()), {k.strip(): v.strip() for k, _, v in pairs}))
        else:
            head = " ".join((m.group(3) or "").split())
            scope = head + " " if head.startswith("@container") else ""
    return out


RULES = css_rules(CSS)
ROOT = dict(RULES)[":root"]


def rule(sel):
    """쉼표로 나눈 선택자에 sel이 든 규칙을 차례로 합친 선언."""
    out = {}
    for s, decl in RULES:
        if sel in s.split(", "):
            out.update(decl)
    assert out, "규칙 없음: " + sel
    return out


def expected_vars():
    """DESIGN.md 앞머리를 이름 규칙으로 옮긴 CSS 변수 {이름: 값}."""
    out = {"--ss-" + k: v for k, v in FRONT["colors"].items()}
    out.update({("--ss-" if k.startswith("device-") else "--ss-space-") + k: v for k, v in FRONT["spacing"].items()})
    out.update({"--ss-radius-" + k: v for k, v in FRONT["rounded"].items()})
    for k, style in FRONT["typography"].items():
        out.update({"--ss-text-" + k: style["fontSize"], "--ss-weight-" + k: style["fontWeight"], "--ss-leading-" + k: style["lineHeight"]})
    return {k: str(v).lower() for k, v in out.items()}


def _luminance(hex6):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    h = hex6.lstrip("#")
    r, g, b = (int(h[n:n + 2], 16) for n in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def blend(rgba8, under6):
    """8자리 hex(#rrggbbaa)를 6자리 hex 바탕 위에 섞은 6자리 hex."""
    f, u = rgba8.lstrip("#"), under6.lstrip("#")
    alpha = int(f[6:8], 16) / 255
    return "#" + "".join(f"{round(int(f[n:n + 2], 16) * alpha + int(u[n:n + 2], 16) * (1 - alpha)):02x}" for n in (0, 2, 4))


def invert(hex6):
    """다크 보기 filter를 거친 회색. 회색은 hue-rotate로 바뀌지 않아 반전만 한다."""
    h = hex6.lstrip("#")
    return "#" + "".join(f"{255 - int(h[n:n + 2], 16):02x}" for n in (0, 2, 4))


def contrast(a, b):
    """WCAG 2.x 대비(6자리 hex)."""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class DesignTokenTest(unittest.TestCase):
    def test_tokens_match_root(self):
        self.assertEqual({k: v.lower() for k, v in ROOT.items() if k.startswith("--ss-")}, expected_vars())

    def test_vars_are_defined(self):
        self.assertEqual(set(re.findall(r"var\((--ss-[\w-]+)", CSS)) - set(ROOT), set())

    def test_components_match_css(self):
        """컴포넌트 키 `.ss-<키>`의 기본 규칙(`.ss-<키>`나 `.ss-<부모> .ss-<키>`인 첫 규칙)이 앞머리 참조와 같다."""
        props = {"backgroundColor": ("background", "--ss-"), "textColor": ("color", "--ss-"), "typography": ("font-size", "--ss-text-"),
                 "rounded": ("border-radius", "--ss-radius-"), "padding": ("padding", "--ss-space-")}
        for name, want in FRONT["components"].items():
            pat = re.compile(r"(\.ss-[\w-]+ )?\.ss-" + re.escape(name))
            decl = next((d for s, d in RULES if any(pat.fullmatch(p) for p in s.split(", "))), None)
            self.assertIsNotNone(decl, "기본 규칙 없음: .ss-" + name)
            for prop, val in want.items():
                css_name, prefix = props[prop]
                self.assertEqual(decl.get(css_name), re.sub(r"\{\w+\.([\w-]+)\}", rf"var({prefix}\1)", str(val)), f"{name}.{prop}")

    def test_contrast(self):
        """글자는 AA(4.5), 입력 칸 테두리는 비텍스트 3. 반투명 바탕(tint)은 아래 색에 섞어서 본다."""
        c = FRONT["colors"]
        for tint, fg, bg, least in (
                [(None, fg, bg, 4.5) for fg in ("text", "text-dim") for bg in ("bg", "panel", "raise")]
                + [(None, "primary", bg, 4.5) for bg in ("bg", "panel")]
                + [(None, fg, "wire-bg", 4.5) for fg in ("wire-text", "wire-text-dim", "wire-accent", "wire-error", "wire-pin")]
                + [(None, "wire-line", "wire-bg", 3.0)]
                + [("primary-bg", fg, "panel", 4.5) for fg in ("text", "text-dim")]        # 선택한 줄
                + [("primary-bg", fg, "bg", 4.5) for fg in ("text", "primary")]            # 목록 현행 칩
                + [("primary-faint", fg, "panel", 4.5) for fg in ("text", "text-dim")]):   # 레이어 조상 줄(#77)
            under = blend(c[tint], c[bg]) if tint else c[bg]
            self.assertGreaterEqual(contrast(c[fg], under), least, f"{fg} on {tint or ''} {bg}")

    def test_scrim_contrast(self):
        """어두운 면 아래의 바탕과 본문 글자는 라이트·다크 보기 모두 AA다."""
        c = FRONT["colors"]
        for scrim, seen in (("wire-scrim", str), ("wire-scrim-dark", invert)):
            text, bg = (seen(blend(c[scrim], c[k])) for k in ("wire-text", "wire-bg"))
            self.assertGreaterEqual(contrast(text, bg), 4.5, scrim)


WIRE_MARKERS = (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text", ".ss-wire", ".ss-item")
SIZED = ("font-size", "border-radius", "padding", "margin", "gap")   # 1px·2px는 선 두께(border, outline)에만 쓴다


def is_wire_rule(sel):
    """쉼표로 나눈 선택자 하나하나가 와이어프레임 표시를 담으면 와이어프레임 규칙이다."""
    return all(any(m in part for m in WIRE_MARKERS) for part in sel.split(","))


NAMED_COLORS = frozenset("""
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown burlywood
cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray
darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray
lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue
mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred
midnightblue mintcream mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid
palegoldenrod palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple
rebeccapurple red rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue
slateblue slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white
whitesmoke yellow yellowgreen
""".split())
COLOR_PROPS = ("color", "background", "border", "outline", "fill", "stroke", "accent-color", "caret-color", "text-decoration", "box-shadow",
               "column-rule")   # 이 이름이거나 이 이름 뒤에 -가 붙는 속성


class ViewerCssTest(unittest.TestCase):
    def test_no_raw_colors(self):
        """:root 밖에서는 와이어프레임 규칙까지 색을 토큰으로만 쓴다. 이름 색은 색 속성에서만 찾는다(따옴표 안 글은 뺀다)."""
        for sel, decl in RULES:
            if sel == ":root":
                continue
            for name, val in decl.items():
                rest = re.sub(r"\"[^\"]*\"|'[^']*'|var\(--ss-[\w-]+\)", "", val).lower()
                self.assertNotRegex(rest, r"#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(", sel)
                if name.startswith(COLOR_PROPS):
                    self.assertEqual(set(re.findall(r"[a-z]+", rest)) & NAMED_COLORS, set(), sel)

    def test_no_raw_sizes_outside_wireframe(self):
        for sel, decl in RULES:
            if sel == ":root" or is_wire_rule(sel):
                continue
            for name, val in decl.items():
                if name.startswith(SIZED):
                    rest = re.sub(r"var\(--ss-[\w-]+\)", "", val)
                    raw = set(re.findall(r"(?<![\w.-])(\d*\.?\d+)(?:px|rem)\b", rest))
                    self.assertLessEqual(raw, {"0"}, f"{sel} {{ {name}: {val} }}")

    def test_no_gradient_shadow_keyframes(self):
        for word in ("gradient(", "box-shadow", "@keyframes"):
            self.assertNotIn(word, CSS)

    def test_index_table_min_width(self):
        """표 최소 폭은 CSS 기본 열 폭(ID 고정 em, 화면 %)에서 버전 열이 MIN_EM.versions를 받는 폭이다.
        (ID + 버전 최소) / (1 - 화면 비율). 이 값 이상이고 1em 미만으로 넘는다."""
        index_js = (PLUGIN_DIR / "renderer/assets/index.js").read_text(encoding="utf-8")
        versions = float(re.search(r"MIN_EM\s*=\s*\{[^}]*versions:\s*(\d+(?:\.\d+)?)", index_js).group(1))
        id_em = float(rule(".ss-index-table col.is-id")["width"].removesuffix("em"))
        name_pct = float(rule(".ss-index-table col.is-name")["width"].removesuffix("%")) / 100
        need = (id_em + versions) / (1 - name_pct)
        self.assertEqual(rule(".ss-index-table table")["table-layout"], "fixed")   # 글자 길이와 상관없이 열 폭을 지킨다
        got = float(rule(".ss-index-table table")["min-width"].removesuffix("em"))
        self.assertGreaterEqual(got, need)
        self.assertLess(got, need + 1)

    def test_targets_min_24px(self):
        """누르는 것은 WCAG 2.5.8 최소 크기(24px = xl)를 지킨다: 흐름 바 노드, 목록 칩·메뉴 단추, 레이어 줄·접기 열·섹션 단추(#77),
        속성 패널 상태 칩·칩(#78)."""
        for sel in (".ss-flow-node", ".ss-index-versions .ss-chip", ".ss-index-versions .ss-menu > summary", ".ss-layer", ".ss-panel-toggle",
                    ".ss-vis", '[data-panel-body="props"] .ss-chip'):
            self.assertEqual(rule(sel)["min-height"], "var(--ss-space-xl)", sel)
        fold = rule(".ss-layer-fold")
        self.assertEqual((fold["width"], fold["height"]), ("var(--ss-space-xl)",) * 2)

    def test_focus_visible(self):
        for sel in ("button:focus-visible", "select:focus-visible", "input:focus-visible", "a.ss-flow-node:focus-visible",
                    ".ss-flow-when:focus-visible", ".ss-menu > summary:focus-visible", ".ss-menu-list a:focus-visible"):
            self.assertEqual(rule(sel)["outline"], "2px solid var(--ss-primary)", sel)

    def test_wire_small_text_em(self):
        """작은 글자와 아이콘은 em이라 "글자 200%" 보기에서 함께 커진다."""
        for sel, prop in ((".ss-el .ss-label", "font-size"), (".ss-el .ss-kind", "font-size"), (".ss-el .ss-caption", "font-size"),
                          (".ss-el .ss-icon-mark", "width")):
            self.assertRegex(rule(sel)[prop], r"^[\d.]+em$", sel)

    def test_box_layout_rules(self):
        """모델의 layout.align과 custom 요소의 폭은 이 규칙으로만 화면에 나타난다."""
        for name, side in (("start", "flex-start"), ("center", "center"), ("end", "flex-end")):
            self.assertEqual(rule(".ss-box.align-" + name)["align-items"], side)
            self.assertEqual(rule(".ss-box.direction-horizontal.align-" + name)["justify-content"], side)
        self.assertEqual([rule(".ss-box.direction-stack" + a)["justify-items"] for a in ("", ".align-center", ".align-end")], ["start", "center", "end"])
        self.assertEqual(rule(".ss-box.direction-horizontal > .ss-el.ss-custom")["flex"], "1 1 0")

    def test_overlay_rules(self):
        """겹침 요소 규칙 가운데 browser/overlay.test.mjs가 재지 않는 것."""
        self.assertEqual(rule(".has-overlay")["grid-template-columns"], "minmax(0, 1fr)")   # 긴 문구가 폭을 늘리지 않는다
        for layer in (".ss-wire-body", ".ss-over"):   # 아래 층의 핀(z-index)이 위 층 위로 올라오지 않는다
            self.assertEqual(rule(layer)["isolation"], "isolate", layer)
        self.assertEqual(rule("body.dark .ss-frame")["--ss-wire-scrim"], "var(--ss-wire-scrim-dark)")
        # 면 테두리가 스크롤 컨테이너의 오른쪽 굵은 선을 지우지 않는다
        self.assertEqual(rule(".is-overlay > .ss-box.is-scroll")["border-right"], rule(".ss-box.is-scroll")["border-right"])
        for state in ("is-hover", "is-selected", "d-add", "d-mod", "d-mov", "d-del", "d-warn"):   # 바텀시트 윤곽은 두께만큼 안쪽이다(프레임이 자른다)
            width = rule(".ss-el." + state)["outline"].split()[0]
            self.assertEqual(rule(".is-bottom-sheet > .is-overlay." + state)["outline-offset"], "-" + width, state)

    def test_layer_dim_and_removed_without_opacity(self):
        """흐림·삭제 레이어 줄은 opacity로 흐리지 않는다. 글자 대비가 AA 아래로 떨어지기 때문이다(#77, #84)."""
        for sel, decl in RULES:
            if ".ss-layer.is-dim" in sel or ".ss-layer.is-removed" in sel:
                self.assertNotIn("opacity", decl, sel)
        for part in (".ss-layer-name", ".ss-layer-icon"):
            self.assertEqual(rule(".ss-layer.is-dim " + part)["color"], "var(--ss-text-dim)")
        self.assertEqual((rule(".ss-layer-vis")["display"], rule(".ss-layer.is-dim .ss-layer-vis")["display"]), ("none", "block"))
        self.assertEqual(rule(".ss-layer.is-removed .ss-layer-name")["text-decoration"], "line-through")

    def test_layer_depth_and_row_order(self):
        """깊이는 안내선 폭으로 보인다. 조상 바탕, 올림, 선택 순서라 조상 줄에 올리면 raise가, 선택 줄은 선택 바탕이 보인다(#77)."""
        self.assertNotIn(".ss-layer[data-depth=", CSS)
        self.assertEqual(rule(".ss-layer-guide")["width"], "var(--ss-space-md)")
        self.assertEqual(rule(".ss-layer.is-ancestor")["background"], "var(--ss-primary-faint)")
        parts = [p for sel, _ in RULES for p in sel.split(", ")]
        at = [parts.index(s) for s in (".ss-layer.is-ancestor", ".ss-layer:hover", ".ss-layer.is-selected")]
        self.assertEqual(at, sorted(at))

    def test_prop_row_grid(self):
        """속성 줄은 2열 격자다. 키 열 폭이 고정이라 값이 줄마다 같은 자리에서 시작한다(#78)."""
        row = rule(".ss-prop-row")
        self.assertEqual((row["display"], row["grid-template-columns"], row["align-items"]), ("grid", "6em 1fr", "baseline"))
        self.assertEqual(rule(".ss-prop-key")["overflow-wrap"], "anywhere")

    def test_section_heads_match(self):
        """왼쪽 열 섹션 제목과 속성 섹션 제목은 같은 글자·높이다(#77, #78)."""
        for sel in (".ss-prop-section h3", ".ss-left .ss-panel h2"):
            head = rule(sel)
            self.assertEqual((head["min-height"], head["font-size"], head["color"]),
                             ("var(--ss-space-xl)", "var(--ss-text-caption)", "var(--ss-text-dim)"), sel)
        # 접힘 표시 글자는 접근 가능한 이름에 넣지 않는다(상태는 aria-expanded가 전한다)
        for sel, glyph in ((".ss-panel-toggle::before", "\\25BE"), ('.ss-panel-toggle[aria-expanded="false"]::before', "\\25B8")):
            self.assertEqual(rule(sel)["content"], f'"{glyph}" / ""')

    def test_vis_variants(self):
        """상태 칩: 테두리는 노출, 지금 상태는 primary-bg 바탕과 primary 꼬리표. 노출 변형은 칩(.ss-chip)에 두지 않는다(#78)."""
        self.assertEqual(rule(".ss-vis.is-shown")["border-color"], "var(--ss-ok)")
        self.assertEqual(rule(".ss-vis.is-hidden")["color"], "var(--ss-text-dim)")
        self.assertEqual(rule(".ss-vis.is-unspecified")["border-style"], "dashed")
        self.assertEqual(rule(".ss-vis.is-current")["background"], "var(--ss-primary-bg)")
        self.assertEqual(rule(".ss-vis.is-current small")["color"], "var(--ss-primary)")
        for old in (".ss-chip.is-shown", ".ss-chip.is-hidden", ".ss-chip.is-unspecified"):
            self.assertNotIn(old, CSS)


if __name__ == "__main__":
    unittest.main()
