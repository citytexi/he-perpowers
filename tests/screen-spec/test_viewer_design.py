"""뷰어 디자인 테스트: DESIGN.md 토큰과 viewer.css :root 일치, 원값 금지, 컴포넌트 선택자, 대비.

DESIGN.md는 렌더러 입력이 아니다. 두 파일을 각각 손으로 쓰고 이 테스트가 둘이 맞는지 본다.
실행: python3 -m unittest discover -s tests/screen-spec -p 'test_viewer_design.py' -v
"""
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from screen_spec import yamlio  # noqa: E402

PLUGIN_DIR = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
DESIGN = PLUGIN_DIR / "renderer/DESIGN.md"
CSS = PLUGIN_DIR / "renderer/assets/viewer.css"


def front_matter():
    """DESIGN.md 첫 --- 사이의 YAML."""
    text = DESIGN.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return yamlio.load_text(m.group(1))


def _norm(value):
    return str(value).strip().lower()


def expected_vars():
    """DESIGN.md 앞머리를 이름 규칙으로 옮긴 CSS 변수 {이름: 값}."""
    fm = front_matter()
    out = {}
    for k, v in fm["colors"].items():
        out["--ss-" + k] = _norm(v)
    for k, v in fm["spacing"].items():
        out[("--ss-" + k) if k.startswith("device-") else ("--ss-space-" + k)] = _norm(v)
    for k, v in fm["rounded"].items():
        out["--ss-radius-" + k] = _norm(v)
    for k, style in fm["typography"].items():
        out["--ss-text-" + k] = _norm(style["fontSize"])
        out["--ss-weight-" + k] = _norm(style["fontWeight"])
        out["--ss-leading-" + k] = _norm(style["lineHeight"])
    return out


AT_RULES = {"@media": "expand", "@keyframes": "frames", "@container": "scoped"}   # 이 밖의 @ 규칙은 파서가 모르므로 실패한다


def _block_end(text, start):
    """text[start] == "{"의 짝 "}" 위치. 따옴표 안 괄호는 세지 않는다. 짝이 없으면 ValueError."""
    depth, quote, j = 0, "", start
    while j < len(text):
        c = text[j]
        if quote:
            if c == "\\":
                j += 1
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j
        j += 1
    raise ValueError("짝이 안 맞는 중괄호")


def css_rules(text, nested=False):
    """주석을 지운 CSS의 (선택자, 선언 본문) 목록.

    @media는 안쪽 규칙을 펼치고, @keyframes는 "@keyframes <이름> <블록 머리>"를 선택자로 펼친다.
    @container는 "@container <조건> <선택자>"로 펼친다(넓은 창 규칙과 같은 선택자라도 dict에서 덮어쓰지 않게).
    그 밖의 @ 규칙, 블록 안의 @ 규칙, 짝 안 맞는 괄호는 ValueError.
    """
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out, i = [], 0
    while True:
        start = text.find("{", i)
        if start < 0:
            if text[i:].strip():
                raise ValueError("블록 밖에 남은 글: " + text[i:].strip())
            return out
        head = " ".join(text[i:start].split())
        if ";" in head or "}" in head:
            raise ValueError("블록 밖 문장: " + head)
        end = _block_end(text, start)
        inner = text[start + 1:end]
        if head.startswith("@"):
            word = head.split()[0]
            kind = AT_RULES.get(word) if not nested else None
            if kind == "expand":
                out += css_rules(inner, nested=True)
            elif kind == "frames":
                name = head[len(word):].strip()
                out += [("@keyframes %s %s" % (name, sel), body) for sel, body in css_rules(inner, nested=True)]
            elif kind == "scoped":
                out += [("%s %s" % (head, sel), body) for sel, body in css_rules(inner, nested=True)]
            else:
                raise ValueError(head)
        else:
            out.append((head, inner.strip()))
        i = end + 1


def root_vars():
    out = {}
    for sel, body in css_rules(CSS.read_text(encoding="utf-8")):
        if sel == ":root":
            for name, val in re.findall(r"(--ss-[\w-]+)\s*:\s*([^;]+);", body):
                out[name] = _norm(val)
    return out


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
    def test_sections_in_order(self):
        text = DESIGN.read_text(encoding="utf-8")
        heads = re.findall(r"^## (.+)$", text, re.M)
        self.assertEqual(heads, ["Overview", "Colors", "Typography", "Layout", "Shapes", "Components", "Do's and Don'ts"])
        self.assertEqual(front_matter()["version"], "alpha")

    def test_tokens_match_root(self):
        self.assertEqual(root_vars(), expected_vars())

    def test_spec_values(self):
        v = expected_vars()
        self.assertEqual(v["--ss-primary-bg"], "#0d99ff26")
        self.assertEqual(v["--ss-text-dim"], "#a6a6a6")
        self.assertEqual(v["--ss-space-xl"], "24px")
        self.assertEqual(v["--ss-radius-full"], "999px")
        self.assertEqual(v["--ss-text-body"], "13px")
        self.assertEqual(v["--ss-device-tablet"], "768px")

    def test_diff_colors_unchanged(self):
        v = expected_vars()
        self.assertEqual([v["--ss-" + k] for k in ("add", "mod", "mov", "del", "warn")],
                         ["#2fbf71", "#f5a623", "#b07cff", "#ff5c5c", "#ff8a3d"])

    def test_component_values_are_refs(self):
        fm = front_matter()
        pad = re.compile(r"(0|\{spacing\.[\w-]+\})( (0|\{spacing\.[\w-]+\})){0,3}")
        single = re.compile(r"\{(colors|spacing|rounded|typography)\.([\w-]+)\}")
        for name, props in fm["components"].items():
            for prop, val in props.items():
                val = str(val)
                if prop == "padding":
                    self.assertIsNotNone(pad.fullmatch(val), f"{name}.{prop}")
                    groups = [("spacing", r) for r in re.findall(r"\{spacing\.([\w-]+)\}", val)]
                else:
                    m = single.fullmatch(val)
                    self.assertIsNotNone(m, f"{name}.{prop}")
                    groups = [(m.group(1), m.group(2))]
                for group, key in groups:
                    self.assertIn(key, fm[group], f"{name}.{prop}")

    def test_contrast_on_tinted_bg(self):
        """선택 바탕(primary-bg)은 반투명이다. panel 위에 섞은 색에서 글자 대비를 본다."""
        c = front_matter()["colors"]
        tint = blend(c["primary-bg"], c["panel"])
        self.assertGreaterEqual(contrast(c["text"], tint), 4.5)

    def test_id_pin_contrast(self):
        c = front_matter()["colors"]
        self.assertGreaterEqual(contrast(c["wire-bg"], c["wire-pin"]), 4.5)

    def test_contrast_aa(self):
        c = front_matter()["colors"]
        for fg, bg in (("text", "bg"), ("text", "panel"), ("text", "raise"), ("text-dim", "bg"), ("text-dim", "panel"), ("text-dim", "raise"),
                       ("primary", "bg"), ("primary", "panel"), ("wire-text", "wire-bg")):
            self.assertGreaterEqual(contrast(c[fg], c[bg]), 4.5, f"{fg} on {bg}")

    def test_wire_tokens(self):
        v = expected_vars()
        self.assertEqual(v["--ss-wire-border"], "#c4c4c4")
        self.assertEqual(v["--ss-wire-text-dim"], "#767676")
        self.assertEqual(v["--ss-wire-accent"], "#0b7285")
        self.assertEqual(v["--ss-space-wire-tap"], "44px")
        self.assertEqual(v["--ss-space-wire-row"], "56px")
        self.assertEqual(v["--ss-radius-wire-frame"], "16px")
        self.assertEqual(v["--ss-text-wire-body"], "14px")
        self.assertEqual(v["--ss-wire-pin"], "#3366cc")   # 기존 값 그대로

    def test_wire_contrast(self):
        c = front_matter()["colors"]
        for fg in ("wire-text-dim", "wire-accent", "wire-error"):
            self.assertGreaterEqual(contrast(c[fg], c["wire-bg"]), 4.5, fg)
        self.assertGreaterEqual(contrast(c["wire-line"], c["wire-bg"]), 3.0)   # 입력 칸 테두리(비텍스트)

    def test_scrim_contrast(self):
        """어두운 면 아래의 바탕과 본문 글자는 라이트·다크 보기 모두 AA다."""
        c = front_matter()["colors"]
        self.assertEqual((c["wire-scrim"], c["wire-scrim-dark"]), ("#00000066", "#ffffff66"))
        for scrim, seen in (("wire-scrim", str), ("wire-scrim-dark", invert)):
            text, bg = (seen(blend(c[scrim], c[k])) for k in ("wire-text", "wire-bg"))
            self.assertGreaterEqual(contrast(text, bg), 4.5, scrim)

    def test_design_has_wireframe_section(self):
        text = DESIGN.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^### 와이어프레임$")

    def test_design_lists_index_components(self):
        text = DESIGN.read_text(encoding="utf-8")
        self.assertIn("| `index-row` |", text)
        self.assertIn("| `menu` |", text)
        self.assertNotIn("#71에서 더한다", text)

    def test_current_chip_mark_contrast(self):
        """목록 현행 칩: bg 위 primary-bg 바탕에서 "현행"(primary)과 버전(text)이 AA."""
        c = front_matter()["colors"]
        tint = blend(c["primary-bg"], c["bg"])
        self.assertGreaterEqual(contrast(c["primary"], tint), 4.5)
        self.assertGreaterEqual(contrast(c["text"], tint), 4.5)

    def test_dim_on_selected(self):
        c = front_matter()["colors"]
        self.assertGreaterEqual(contrast(c["text-dim"], blend(c["primary-bg"], c["panel"])), 4.5)

    def test_ancestor_contrast(self):
        """레이어 조상 줄 바탕(primary-faint를 panel에 섞은 색) 위에서 text·text-dim은 AA다(#77)."""
        c = front_matter()["colors"]
        tint = blend(c["primary-faint"], c["panel"])
        self.assertGreaterEqual(contrast(c["text"], tint), 4.5)
        self.assertGreaterEqual(contrast(c["text-dim"], tint), 4.5)


def component_rule(key):
    """컴포넌트 키 `.ss-<키>`의 기본 규칙 선언 본문. 쉼표로 나눈 선택자 하나가 `.ss-<키>`나 `.ss-<부모> .ss-<키>`인 첫 규칙. 없으면 실패.

    `>` 같은 결합자나 상태 클래스가 붙은 선택자(`.ss-el.is-x > .ss-badge`)는 기본 규칙이 아니라서 건너뛴다."""
    pat = re.compile(r"(\.ss-[\w-]+ )?\.ss-" + re.escape(key))
    for sel, body in css_rules(CSS.read_text(encoding="utf-8")):
        if any(pat.fullmatch(part.strip()) for part in sel.split(",")):
            return body
    raise AssertionError("기본 규칙 없음: .ss-" + key)


def padding_refs(css_value):
    """CSS padding 값을 앞머리 참조로: var(--ss-space-xs) -> {spacing.xs}, 0 -> 0."""
    return " ".join("0" if t == "0" else re.sub(r"var\(--ss-space-([\w-]+)\)", r"{spacing.\1}", t)
                    for t in css_value.split())


class ComponentValuesTest(unittest.TestCase):
    def test_component_rule_lookup(self):
        mode_sel = [sel for sel, body in css_rules(CSS.read_text(encoding="utf-8")) if body == component_rule("mode")]
        self.assertIn(".ss-mode, .ss-right .ss-tab", mode_sel)
        panel_sel = [sel for sel, body in css_rules(CSS.read_text(encoding="utf-8")) if body == component_rule("panel")]
        self.assertIn(".ss-left .ss-panel", panel_sel)
        with self.assertRaises(AssertionError):
            component_rule("no-such-component")

    def test_padding_refs(self):
        self.assertEqual(padding_refs("var(--ss-space-xs)"), "{spacing.xs}")
        self.assertEqual(padding_refs("0 var(--ss-space-sm)"), "0 {spacing.sm}")

    def test_components_match_css(self):
        fm = front_matter()
        for name, props in fm["components"].items():
            decl = dict(declarations(component_rule(name)))
            for prop, val in props.items():
                ref = re.fullmatch(r"\{\w+\.([\w-]+)\}", str(val))
                key = ref.group(1) if ref else None
                if prop == "backgroundColor":
                    got = decl.get("background", decl.get("background-color"))
                    want = "var(--ss-%s)" % key
                elif prop == "textColor":
                    got, want = decl.get("color"), "var(--ss-%s)" % key
                elif prop == "typography":
                    got, want = decl.get("font-size"), "var(--ss-text-%s)" % key
                elif prop == "rounded":
                    got, want = decl.get("border-radius"), "var(--ss-radius-%s)" % key
                elif prop == "padding":
                    got = padding_refs(decl["padding"]) if "padding" in decl else None
                    want = str(val)
                else:
                    self.fail("모르는 속성 %s.%s" % (name, prop))
                self.assertEqual(got, want, "%s.%s: CSS 값 %r" % (name, prop, got))


WIRE_MARKERS = (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text", ".ss-wire", ".ss-item")
SIZED = ("font-size", "border-radius", "padding", "margin", "gap")
ALLOWED_PX = {"0"}   # 1px·2px는 선 두께(border, outline)에만 쓴다. 여백·간격은 간격 단계만


def is_wire_rule(sel):
    """쉼표로 나눈 선택자 하나하나가 와이어프레임 표시를 담으면 와이어프레임 규칙이다."""
    return all(any(m in part for m in WIRE_MARKERS) for part in sel.split(","))


def specificity(sel):
    """선택자 하나의 특이도 (id, class·속성·가상 클래스, 요소). :where()는 0, :not()은 인자만 센다."""
    s = re.sub(r":where\([^)]*\)", "", sel)
    s = s.replace(":not(", "(")
    ids = len(re.findall(r"#[\w-]+", s))
    pseudo_el = len(re.findall(r"::[\w-]+", s))
    s = re.sub(r"::[\w-]+", "", s)
    classes = len(re.findall(r"\.[\w-]+|\[[^\]]*\]|:[\w-]+", s))
    s = re.sub(r"\.[\w-]+|\[[^\]]*\]|:[\w-]+|#[\w-]+", "", s)
    elems = len(re.findall(r"(?:^|[\s>+~(])([a-z][\w-]*)", s)) + pseudo_el
    return (ids, classes, elems)


def _split_top(text, sep):
    """따옴표와 괄호 깊이 0에서만 sep으로 나눈 조각 목록."""
    parts, depth, quote, last, skip = [], 0, "", 0, False
    for j, c in enumerate(text):
        if skip:
            skip = False
        elif quote:
            if c == "\\":
                skip = True
            elif c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(text[last:j])
            last = j + 1
    parts.append(text[last:])
    return parts


def declarations(body):
    """선언 본문을 (이름, 값) 목록으로. 따옴표·괄호 안의 ;와 :는 나누지 않는다."""
    out = []
    for piece in _split_top(body, ";"):
        if not piece.strip():
            continue
        pair = _split_top(piece, ":")
        out.append((pair[0].strip().lower(), piece[len(pair[0]) + 1:].strip()))
    return out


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
COLOR_PROPS = ("color", "background", "background-color", "border", "outline", "outline-color", "fill", "stroke",
               "accent-color", "caret-color", "text-decoration", "text-decoration-color", "box-shadow")
COLOR_PROP_PREFIXES = ("border-", "outline-", "column-rule")   # 이 접두어로 시작하는 속성도 색 속성이다


def named_colors_in(sel, body):
    """색 속성 선언 값에 낱말로 남은 CSS 이름 색(소문자) 목록. 따옴표 문자열과 var(--ss-…)는 뺀다."""
    found = []
    for name, val in declarations(body):
        if name not in COLOR_PROPS and not name.startswith(COLOR_PROP_PREFIXES):
            continue
        rest = re.sub(r"\"[^\"]*\"|'[^']*'|var\(--ss-[\w-]+\)", "", val).lower()
        found += [w for w in re.findall(r"[a-z]+", rest) if w in NAMED_COLORS]
    return found


class CanvasbarTest(unittest.TestCase):
    def test_canvasbar_not_floating(self):
        for key in ("zoom", "help"):
            self.assertNotIn("position: absolute", component_rule(key), key)
        bar = component_rule("canvasbar")
        self.assertIn("display: flex", bar)
        self.assertIn("border-top: 1px solid var(--ss-line)", bar)
        for d in ("text-overflow: ellipsis", "white-space: nowrap", "overflow: hidden", "min-width: 0"):
            self.assertIn(d, component_rule("help"), d)


class CssParserTest(unittest.TestCase):
    def test_media_expanded(self):
        self.assertEqual(css_rules("@media (x) { .a { color: red; } } .b { c: d; }"),
                         [(".a", "color: red;"), (".b", "c: d;")])

    def test_keyframes_expanded(self):
        self.assertEqual(css_rules("@keyframes spin { from { opacity: 0; } 50% { opacity: 1; } }"),
                         [("@keyframes spin from", "opacity: 0;"), ("@keyframes spin 50%", "opacity: 1;")])

    def test_container_scoped(self):
        self.assertEqual(css_rules("@container (max-width: 5em) { .a { b: c; } } .a { b: d; }"),
                         [("@container (max-width: 5em) .a", "b: c;"), (".a", "b: d;")])
        with self.assertRaises(ValueError):
            css_rules("@container (x) { @media (y) { .a {} } }")

    def test_unknown_at_rule_fails(self):
        for text in ("@supports (x) { .a { b: c; } }", '@import "x.css"; .a { b: c; }',
                     '@charset "utf-8"; .a {}', "@media (x) { @supports (y) { .a {} } }"):
            with self.assertRaises(ValueError, msg=text):
                css_rules(text)

    def test_unbalanced_fails(self):
        with self.assertRaises(ValueError):
            css_rules("@media (x) { .a { b: c; }")

    def test_declarations_respect_quotes_and_parens(self):
        self.assertEqual(
            declarations('content: "a:b;c"; background: url(data:x;y); color: var(--ss-text)'),
            [("content", '"a:b;c"'), ("background", "url(data:x;y)"), ("color", "var(--ss-text)")])

    def test_declarations_respect_escaped_quote(self):
        self.assertEqual(declarations('content:"a\\";b"; color:red'),
                         [("content", '"a\\";b"'), ("color", "red")])

    def test_named_color_detected(self):
        self.assertEqual(named_colors_in(".a", "color: white"), ["white"])
        self.assertEqual(named_colors_in(".a", "border: 1px solid Black"), ["black"])
        self.assertEqual(named_colors_in(".a", 'content: "white"'), [])
        self.assertEqual(named_colors_in(".a", "color: currentColor; background: transparent"), [])
        self.assertEqual(named_colors_in(".a", "color: var(--ss-text)"), [])


class ViewerCssTest(unittest.TestCase):
    def rules(self):
        return css_rules(CSS.read_text(encoding="utf-8"))

    def decl(self, sel, prop):
        """선택자가 sel인 규칙이 정한 prop 값. 규칙이 여럿이면 뒤의 값, 없으면 None."""
        found = [dict(declarations(body)).get(prop) for s, body in self.rules() if s == sel]
        return ([v for v in found if v is not None] or [None])[-1]

    def last_rule(self, sel, prop):
        """sel이 (쉼표로 나눈 조각으로) prop을 정하는 마지막 규칙의 순서."""
        at = [i for i, (s, body) in enumerate(self.rules())
              if sel in [p.strip() for p in s.split(",")] and prop in dict(declarations(body))]
        self.assertTrue(at, (sel, prop))
        return at[-1]

    def test_help_readable(self):
        self.assertNotIn("pointer-events", dict(self.rules())[".ss-help"])

    def test_hist_line_centered(self):
        self.assertIn("left: calc(var(--ss-space-xs) - 0.5px)", dict(self.rules())[".ss-hist-row::before"])

    def test_flow_when_column_aligned(self):
        r = dict(self.rules())
        self.assertIn("display: contents", r[".ss-flow-row"])
        self.assertIn("grid-template-columns: minmax(8em, 1fr) minmax(0, auto)", r[".ss-flow-col.is-in"])
        self.assertIn("grid-template-columns: minmax(0, auto) minmax(8em, 1fr)", r[".ss-flow-col.is-out"])

    def test_flow_when_expands_on_focus(self):
        r = dict(self.rules())
        self.assertIn("-webkit-line-clamp: unset", r[".ss-flow-when:focus, .ss-flow-when:hover"])

    def test_box_gap_clears_pin(self):
        r = dict(self.rules())
        self.assertIn("gap: var(--ss-space-xl)", r[".ss-box"])
        self.assertIn("gap: var(--ss-space-xl)", r[".ss-wire, .ss-wire-before"])

    def test_horizontal_wraps_and_custom_grows(self):
        r = dict(self.rules())
        self.assertIn("flex-wrap: wrap", r[".ss-box.direction-horizontal"])
        self.assertIn("flex: 1 1 0", r[".ss-box.direction-horizontal > .ss-el.ss-custom"])

    def test_pin_position_declared_once(self):
        hits = [s for s, b in self.rules() if "bottom: calc(100% + 4px)" in b]
        self.assertEqual(hits, [".ss-el.is-unspecified::before, body.show-ids .ss-el[data-el]::before"])

    def test_icon_loading_pin_centered(self):
        centered = [(sel, b) for sel, b in self.rules() if "left: 50%" in b and ".ss-icon" in sel and ".ss-loading" in sel]
        self.assertEqual(len(centered), 1)
        parts = [p.strip() for p in centered[0][0].split(",")]
        # 공유 핀 규칙은 핀 자리(bottom: calc(100% + 4px))를 정한 규칙이다(test_pin_position_declared_once)
        pin = [sel for sel, b in self.rules() if "bottom: calc(100% + 4px)" in b]
        self.assertEqual(len(pin), 1)
        shared = [p.strip() for p in pin[0].split(",")]
        for kind in (".ss-icon", ".ss-loading"):
            mine = max(specificity(p) for p in parts if kind in p)
            self.assertGreaterEqual(mine, max(specificity(p) for p in shared if "show-ids" in p), kind)
            self.assertTrue(any("show-ids" in p and kind in p for p in parts), kind)

    def test_expanded_icon_loading_pin_left(self):
        """가운데 놓인 아이콘·로딩 핀도 펼치면(선택·마우스, max-width: none) 왼쪽 맞춤으로 돌아간다. 가운데에서 양쪽으로
        자라면 프레임 왼쪽 끝(overflow: hidden)을 넘어 잘린다. 핀 끈 것·켠 것 모두, 가운데 규칙보다 특이도가 높다."""
        rules = self.rules()
        centered = [s for s, b in rules if "left: 50%" in b and ".ss-icon" in s and ".ss-loading" in s]
        self.assertEqual(len(centered), 1)
        centered_parts = [p.strip() for p in centered[0].split(",")]
        back = [s for s, b in rules if "left: 0" in b and "transform: none" in b and ".ss-icon" in s and ".ss-loading" in s]
        self.assertEqual(len(back), 1)
        parts = [p.strip() for p in back[0].split(",")]
        for kind in (".ss-icon", ".ss-loading"):
            for state in (".is-hover", ".is-selected"):
                for ids in (False, True):
                    # 핀 끈 변형은 핀 끈 가운데 규칙을, 켠 변형은 가운데 규칙 모두를 이긴다
                    beat = max(specificity(p) for p in centered_parts if kind in p and (ids or "show-ids" not in p))
                    hit = [p for p in parts if kind in p and state in p and ("show-ids" in p) == ids]
                    self.assertTrue(hit, (kind, state, ids))
                    self.assertGreater(min(specificity(p) for p in hit), beat, (kind, state, ids))

    def test_index_table_min_width(self):
        """표 최소 폭은 CSS 기본 열 폭(ID 고정 em, 화면 %)에서 버전 열이 MIN_EM.versions를 받는 폭이다.
        (ID + 버전 최소) / (1 - 화면 비율). 이 값 이상이고 1em 미만으로 넘는다."""
        r = dict(self.rules())
        index_js = (PLUGIN_DIR / "renderer/assets/index.js").read_text(encoding="utf-8")
        body = re.search(r"MIN_EM\s*=\s*\{([^}]*)\}", index_js).group(1)
        versions = float(re.search(r"versions:\s*(\d+(?:\.\d+)?)", body).group(1))
        id_em = float(re.search(r"width:\s*(\d+(?:\.\d+)?)em", r[".ss-index-table col.is-id"]).group(1))
        name_pct = float(re.search(r"width:\s*(\d+(?:\.\d+)?)%", r[".ss-index-table col.is-name"]).group(1)) / 100
        need = (id_em + versions) / (1 - name_pct)
        got = float(re.search(r"min-width:\s*(\d+(?:\.\d+)?)em", r[".ss-index-table table"]).group(1))
        self.assertGreaterEqual(got, need)
        self.assertLess(got, need + 1)

    def test_stage_min_height(self):
        r = dict(self.rules())
        self.assertIn("min-height: calc(var(--ss-space-xl) * 8)", r[".ss-stage"])
        slot = r['[data-slot="center-bottom"]']
        for decl in ("flex: 0 1 auto", "display: flex", "flex-direction: column", "min-height: 0"):
            self.assertIn(decl, slot)

    def test_low_window_center_scrolls(self):
        """캔버스 최소 높이와 흐름 바가 가운데 열에 다 들어가지 않으면 가운데 열 전체가 세로로 스크롤해 흐름 바 끝 줄까지
        닿는다. 창 높이 조건을 두지 않는다: 쌓은 흐름 바(1100px)는 약 604px까지 넘친다. 넘치지 않으면 hidden과 같은 배치다."""
        css = re.sub(r"/\*.*?\*/", "", CSS.read_text(encoding="utf-8"), flags=re.S)
        self.assertNotIn("max-height: 499px", css)
        self.assertNotIn("@media (max-height", css)
        hits = [b for s, b in css_rules(css) if s == ".ss-main > .ss-center"]
        self.assertEqual(len(hits), 1)
        self.assertIn("overflow-x: hidden", hits[0])
        self.assertIn("overflow-y: auto", hits[0])
        self.assertNotIn("overflow: hidden", hits[0])
        self.assertIn("min-height: calc(var(--ss-space-xl) * 8)", dict(self.rules())[".ss-stage"])

    def test_wire_markers_fixed(self):
        self.assertEqual(WIRE_MARKERS, (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text", ".ss-wire", ".ss-item"))

    def test_no_raw_colors(self):
        """:root 밖에서는 와이어프레임 규칙까지 색을 토큰으로만 쓴다."""
        for sel, body in self.rules():
            if sel == ":root":
                continue
            rest = re.sub(r"var\(--ss-[\w-]+\)", "", body)
            self.assertNotRegex(rest, r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", sel)

    def test_no_named_colors(self):
        for sel, body in self.rules():
            if sel == ":root":
                continue
            self.assertEqual(named_colors_in(sel, body), [], sel)

    def test_no_raw_sizes_outside_wireframe(self):
        for sel, body in self.rules():
            if sel == ":root" or is_wire_rule(sel):
                continue
            for name, val in declarations(body):
                if not name.startswith(SIZED):
                    continue
                rest = re.sub(r"var\(--ss-[\w-]+\)", "", val)
                for num, _unit in re.findall(r"(?<![\w.-])(\d*\.?\d+)(px|rem)\b", rest):
                    self.assertIn(num, ALLOWED_PX, f"{sel} {{ {name}: {val} }}")

    def test_components_have_selectors(self):
        css = CSS.read_text(encoding="utf-8")
        for name in front_matter()["components"]:
            self.assertIsNotNone(re.search(r"\.ss-" + re.escape(name) + r"(?![\w-])", css), name)

    def test_frame_uses_wire_colors(self):
        body = dict(self.rules())[".ss-frame"]
        self.assertIn("background: var(--ss-wire-bg)", body)
        self.assertIn("color: var(--ss-wire-text)", body)

    def test_panels_overlay_only_when_narrow(self):
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 1099px)", css)
        outside = css[:css.index("@media (max-width: 1099px)")]
        self.assertNotIn("is-panels-open", outside)
        self.assertIn("#ss-panels { display: none; }", outside)

    def test_rows_stack_cells_inline(self):
        """행(버전)은 세로로 쌓고 칸(상태)은 행 안에서 가로 한 줄. 행 머리는 칸 줄 위에 떠서 행 폭을 늘리지 않는다."""
        rules = dict(self.rules())
        self.assertIn("flex-direction: column", rules[".ss-frames"])
        row = rules[".ss-row"]
        self.assertIn("display: flex", row)
        self.assertIn("position: relative", row)
        self.assertNotIn("wrap", row)
        self.assertIn("position: absolute", rules[".ss-row-head"])
        self.assertIn("flex: none", rules[".ss-cell"])

    def test_compare_labels_name_row(self):
        """맞춤 하한에서 첫 열이 화면 밖으로 밀려도 행을 알 수 있게, 비교 모드 이름표 앞에 행 이름을 붙인다."""
        rules = dict(self.rules())
        self.assertIn('content: "as-is · "', rules['body.is-compare .ss-row[data-row="before"] .ss-frame-label::before'])
        self.assertIn('content: "to-be · "', rules['body.is-compare .ss-row[data-row="after"] .ss-frame-label::before'])

    def test_scaler_not_centered_by_margin(self):
        """좌우 여유는 JS가 padding으로 넣는다. margin auto로 가운데에 두면 내용이 좁을 때 끌 곳이 없다."""
        self.assertNotIn("auto", dict(self.rules())[".ss-scaler"])

    def test_no_redundant_hidden_rules(self):
        sels = [s for s, _ in self.rules() if "[hidden]" in s]
        self.assertEqual(sels, ["[hidden]"])

    def test_missing_frame_dashed(self):
        body = dict(self.rules())[".ss-cell.is-missing .ss-frame"]
        self.assertIn("border-style: dashed", body)
        self.assertIn("var(--ss-wire-line)", body)
        self.assertIn("background: none", body)   # 흰 바탕이면 빈 화면처럼 읽힌다

    def test_active_chip_text_is_text_color(self):
        body = dict(self.rules())[".ss-center .ss-tab.is-active"]
        self.assertIn("color: var(--ss-text)", body)

    def test_id_pin_uses_wire_pin(self):
        rules = dict(self.rules())
        self.assertIn("background: var(--ss-wire-pin)", rules["body.show-ids .ss-el[data-el]::before"])
        shared = rules[".ss-el.is-unspecified::before, body.show-ids .ss-el[data-el]::before"]
        self.assertIn("bottom: calc(100% + 4px)", shared)
        self.assertIn("pointer-events: none", shared)

    def test_no_depth_pin_hacks(self):
        self.assertFalse([s for s, _ in self.rules() if ".ss-el .ss-el::before" in s])

    def test_unspecified_tag_merges_with_pin(self):
        rules = dict(self.rules())
        self.assertIn('content: "노출 미지정"', rules[".ss-el.is-unspecified::before"])
        self.assertIn('content: attr(data-el) " · 노출 미지정"', rules["body.show-ids .ss-el.is-unspecified[data-el]::before"])
        self.assertFalse([s for s, _ in self.rules() if "is-unspecified::after" in s])

    def test_unspecified_container_uses_own_border(self):
        """미지정 컨테이너는 점선 윤곽을 더하지 않고 자기 점선 테두리를 진하게 한다(점선 두 겹 방지)."""
        rules = dict(self.rules())
        self.assertIn("outline: 1px dashed var(--ss-wire-line)", rules[".ss-el.is-unspecified:where(:not(.ss-container))"])
        self.assertIn("border-color: var(--ss-wire-line)", rules[".ss-el.ss-container.is-unspecified > .ss-box"])
        self.assertNotIn("outline", rules[".ss-el.is-unspecified::before"])

    def test_unspecified_outline_loses_to_selection_and_diff(self):
        """미지정 점선 윤곽은 선택·마우스·비교 윤곽보다 약하다: 특이도 (0,2,0)이고 그 규칙들보다 앞에 있다."""
        rules = self.rules()
        sels = [s for s, _ in rules]
        idx = [i for i, (s, b) in enumerate(rules) if "is-unspecified" in s and "outline:" in b]
        self.assertEqual(len(idx), 1)
        self.assertEqual(specificity(sels[idx[0]]), (0, 2, 0))
        for later in (".ss-el.is-hover", ".ss-el.is-selected", ".ss-el.d-add", ".ss-el.d-del", ".ss-el.d-warn"):
            first = min(i for i, (s, b) in enumerate(rules) if s == later and "outline:" in b)
            self.assertLess(idx[0], first, later)

    def test_pin_width_capped_and_revealed(self):
        """핀과 글자표는 요소 폭을 넘지 않고(가로 줄에서 서로 겹침 방지), 선택·마우스 때 전체를 보인다."""
        rules = dict(self.rules())
        shared = rules[".ss-el.is-unspecified::before, body.show-ids .ss-el[data-el]::before"]
        for decl in ("max-width: 100%", "overflow: hidden", "text-overflow: ellipsis"):
            self.assertIn(decl, shared)
        # 펼친 아이콘·로딩 핀을 왼쪽으로 돌리는 규칙(left: 0; transform: none, test_expanded_icon_loading_pin_left)은 폭을 다루지 않는다
        reveal = [b for s, b in self.rules() if "is-selected" in s and "::before" in s
                  and not ("left: 0" in b and "transform: none" in b)]
        self.assertTrue(reveal and all("max-width: none" in b for b in reveal))

    def test_icon_mark_scales_with_text(self):
        self.assertRegex(dict(self.rules())[".ss-el .ss-icon-mark"], r"width: [\d.]+em")

    def test_pin_room_below_status_bar(self):
        """상태 표시줄(xl) 아래에 핀 자리(lg)가 있다."""
        body = dict(self.rules())[".ss-wire, .ss-wire-before"]
        self.assertIn("padding: calc(var(--ss-space-xl) + var(--ss-space-lg))", body)

    def test_status_bar_skips_missing(self):
        sels = [s for s, _ in self.rules()]
        for part in ("::before", "::after"):
            self.assertIn(f".ss-wire:not(.is-missing){part}, .ss-wire-before:not(.is-missing){part}", sels)
        self.assertNotIn(".ss-frame::before", " ".join(sels))

    def test_frame_shape(self):
        body = dict(self.rules())[".ss-frame"]
        self.assertIn("border-radius: var(--ss-radius-wire-frame)", body)
        self.assertIn("overflow: hidden", body)

    def test_no_gradient_shadow_keyframes(self):
        css = CSS.read_text(encoding="utf-8")
        for word in ("gradient(", "box-shadow", "@keyframes"):
            self.assertNotIn(word, css)

    def test_align_rules_exist(self):
        css = CSS.read_text(encoding="utf-8")
        for cls in ("align-start", "align-center", "align-end", "direction-stack", "direction-horizontal"):
            self.assertIn(".ss-box." + cls, css)

    def test_wire_small_text_em(self):
        rules = dict(self.rules())
        for sel in (".ss-el .ss-label", ".ss-el .ss-kind", ".ss-el .ss-caption"):
            self.assertRegex(rules[sel], r"font-size: [\d.]+em", sel)

    def test_link_uses_accent(self):
        self.assertIn("color: var(--ss-wire-accent)", dict(self.rules())[".ss-link-text"])

    def test_missing_copy_style(self):
        body = dict(self.rules())[".ss-el .ss-missing"]
        self.assertIn("var(--ss-wire-error)", body)
        self.assertIn("dashed", body)
        self.assertIn("background: var(--ss-wire-bg)", body)
        self.assertNotIn("italic", body)

    def test_list_item_rule(self):
        body = dict(self.rules())[".ss-item"]
        self.assertIn("min-height: var(--ss-space-wire-row)", body)
        self.assertIn("var(--ss-wire-border)", body)

    def test_index_components_in_design(self):
        comps = front_matter()["components"]
        self.assertEqual(comps["index-row"], {"textColor": "{colors.text}", "typography": "{typography.body}"})
        self.assertEqual(comps["menu"], {"textColor": "{colors.text}", "typography": "{typography.caption}"})

    def test_index_table_fixed(self):
        rules = dict(self.rules())
        for decl in ("table-layout: fixed", "width: 100%"):
            self.assertIn(decl, rules[".ss-index-table table"])
        self.assertIn("width: 6em", rules[".ss-index-table col.is-id"])
        self.assertIn("width: 40%", rules[".ss-index-table col.is-name"])

    def test_index_table_wrap_not_clipping(self):
        """마지막 줄 메뉴 목록이 잘리지 않게 표 감싸개는 overflow를 두지 않는다."""
        body = dict(self.rules())[".ss-index-table"]
        self.assertIn("position: relative", body)
        self.assertNotIn("overflow", body)

    def test_index_long_names_wrap(self):
        body = [b for s, b in self.rules() if ".ss-index-row td" in s and "overflow-wrap" in b]
        self.assertTrue(body and "overflow-wrap: anywhere" in body[0])

    def test_index_grip_invisible_until_hover(self):
        rules = dict(self.rules())
        self.assertIn("background: transparent", rules[".ss-index-grip::after"])
        self.assertIn("var(--ss-text-dim)", rules[".ss-index-grip:hover::after"])
        self.assertIn("var(--ss-primary)", rules[".ss-index-grip.is-active::after, .ss-index-grip:focus-visible::after"])

    def test_menu_list_floats_and_scrolls(self):
        body = dict(self.rules())[".ss-menu-list"]
        for decl in ("position: absolute", "max-height: 15em", "overflow-y: auto"):
            self.assertIn(decl, body)

    def test_no_row_hover(self):
        self.assertFalse([s for s, _ in self.rules() if "ss-index-row:hover" in s])

    def test_chip_version_variants(self):
        rules = dict(self.rules())
        self.assertIn("border-color: var(--ss-primary)", rules[".ss-chip.is-current"])
        self.assertIn("background: var(--ss-primary-bg)", rules[".ss-chip.is-current"])
        self.assertIn("border-style: dashed", rules[".ss-chip.is-dim"])
        self.assertIn("var(--ss-text-dim)", rules[".ss-chip.is-dim"])

    def test_flow_targets_min_24px(self):
        """흐름 바 노드(링크)는 최소 24px(xl)다."""
        self.assertIn("min-height: var(--ss-space-xl)", dict(self.rules())[".ss-flow-node"])

    def test_flow_bar_caps_height(self):
        """흐름 바는 높이 상한 안에서 스크롤하고, 캔버스(.ss-stage) 밖 바닥 자리는 창이 낮으면 줄어든다(#84, 캔버스는 최소 높이를 지킨다)."""
        rules = dict(self.rules())
        self.assertIn("max-height: calc(var(--ss-space-xl) * 5)", rules[".ss-flow-bar"])
        self.assertIn("overflow: auto", rules[".ss-flow-bar"])
        self.assertIn("flex: 0 1 auto", rules['[data-slot="center-bottom"]'])
        self.assertIn("flex: 0 1 auto", rules[".ss-flow-bar"])
        self.assertIn("min-height: 0", rules[".ss-flow-bar"])

    def test_flow_heads_align_top(self):
        """진입·다음 화면 칸은 위에서 시작해 두 칸 머리가 같은 줄에 있고, 이 화면 노드만 세로 가운데다(헤드리스 확인에서 찾음)."""
        rules = dict(self.rules())
        self.assertIn("align-items: start", rules[".ss-flow-bar"])
        self.assertIn("align-self: center", rules[".ss-flow-node.is-current"])

    def test_flow_link_hover_not_current_border(self):
        """링크 노드 올림은 raise 바탕이다. primary 테두리는 이 화면(is-current)과 포커스만 쓴다(critique F6)."""
        rules = dict(self.rules())
        self.assertIn("background: var(--ss-raise)", rules["a.ss-flow-node:hover"])
        self.assertNotIn("primary", rules["a.ss-flow-node:hover"])
        self.assertIn("color: var(--ss-text)", rules[".ss-flow-tr"])
        self.assertNotIn("border", rules[".ss-flow-tr"])

    def test_flow_condition_never_collapses(self):
        """좁은 폭(1100px)이나 긴 화면 이름에서도 조건이 0폭으로 사라지지 않는다(최종 리뷰).

        화살표·노드·전환 방식(.ss-flow-hop)은 한 덩이로 감기지 않는다. 조건은 격자의 1fr 열(minmax(0, 1fr))에 들고,
        덩이가 칸보다 넓으면 노드가 말줄임으로 준다(#84에서 줄바꿈 대신 열 정렬로 바뀜)."""
        rules = dict(self.rules())
        self.assertIn("display: contents", rules[".ss-flow-row"])
        self.assertIn("minmax(8em, 1fr)", rules[".ss-flow-col.is-in"])
        self.assertIn("minmax(8em, 1fr)", rules[".ss-flow-col.is-out"])
        self.assertIn("min-width: 0", rules[".ss-flow-when"])
        hop = rules[".ss-flow-hop"]
        self.assertNotIn("flex-wrap", hop)
        self.assertIn("max-width: 100%", hop)
        self.assertIn("min-width: 0", hop)
        node = rules[".ss-flow-node"]
        for decl in ("min-width: 0", "overflow: hidden", "text-overflow: ellipsis", "white-space: nowrap"):
            self.assertIn(decl, node)

    def test_flow_side_columns_keep_node_room(self):
        """진입·다음 칸은 조건 8em과 덩이 12em이 들어갈 폭 밑으로 줄지 않는다. 좁은 창(1100px)에서 노드가 아이콘
        만 남던 것을 막는다(헤드리스 확인에서 찾음). 이 화면 칸도 10em 밑으로 줄지 않는다. 세 칸이 안 들어가면
        가로 스크롤 대신 세로로 쌓는다(test_flow_stacks_when_narrow)."""
        rules = dict(self.rules())
        side = "minmax(calc(20em + var(--ss-space-sm)), 1fr)"
        self.assertIn("grid-template-columns: %s minmax(10em, auto) %s" % (side, side), rules[".ss-flow-bar"])

    def test_flow_stacks_when_narrow(self):
        """흐름 바 자리(center-bottom)가 세 칸 최소 폭(714px = 약 55em)보다 좁으면 진입 · 이 화면 · 다음을 한 열로 쌓는다.
        1100px 창(패널 열림)에서 다음 화면 칸이 가로 스크롤 뒤에 숨던 것을 막는다(Task 6 리뷰)."""
        rules = dict(self.rules())
        self.assertIn("container-type: inline-size", rules['[data-slot="center-bottom"]'])
        q = "@container (max-width: 57em) "
        self.assertIn("grid-template-columns: 1fr", rules[q + ".ss-flow-bar"])
        self.assertIn("max-height: calc(var(--ss-space-xl) * 10)", rules[q + ".ss-flow-bar"])   # 쌓으면 다음 화면 칸까지 처음부터 보인다
        self.assertIn("align-self: start", rules[q + ".ss-flow-node.is-current"])
        stacked_in = rules[q + ".ss-flow-col.is-in"]
        self.assertIn("grid-template-columns: minmax(8em, max-content) minmax(0, auto)", stacked_in)
        self.assertIn("justify-content: start", stacked_in)
        self.assertIn("text-align: left", rules[q + ".ss-flow-col.is-in .ss-flow-head, .ss-flow-col.is-in .ss-flow-none, .ss-flow-col.is-in .ss-flow-when"])
        css = CSS.read_text(encoding="utf-8")
        self.assertEqual(css.count("@container"), 1)

    def test_flow_arrows_point_down_when_stacked(self):
        """쌓은 흐름 바는 진입 · 이 화면 · 다음이 위에서 아래로 이어지므로 화살표(→)를 아래로 돌린다."""
        rules = dict(self.rules())
        self.assertNotIn("transform", rules[".ss-flow-arrow"])
        body = rules["@container (max-width: 57em) .ss-flow-arrow"]
        self.assertIn("transform: rotate(90deg)", body)
        self.assertIn("display: inline-block", body)   # 인라인 상자는 transform이 듣지 않는다

    def test_flow_current_stays_in_view(self):
        """줄이 많아 흐름 바가 스크롤해도 이 화면 칸은 보이는 곳에 남는다(최종 리뷰). 노드는 칸 안에서 칸 높이만큼만
        자라므로 sticky는 바 격자 칸(.ss-flow-col.is-me)에 둔다. 쌓은 배치에서는 풀어 줄 위에 겹치지 않게 한다."""
        rules = dict(self.rules())
        body = rules[".ss-flow-col.is-me"]
        for decl in ("position: sticky", "top: 0", "bottom: 0"):
            self.assertIn(decl, body)
        self.assertNotIn("sticky", rules[".ss-flow-node.is-current"])
        self.assertIn("position: static", rules["@container (max-width: 57em) .ss-flow-col.is-me"])

    def test_flow_cells_placed_by_column(self):
        """조건 없는 줄이 뒤 칸을 밀지 않도록 조건·덩이는 격자 열을 명시한다(최종 리뷰)."""
        rules = dict(self.rules())
        first = rules[".ss-flow-col.is-in .ss-flow-when, .ss-flow-col.is-out .ss-flow-hop"]
        second = rules[".ss-flow-col.is-in .ss-flow-hop, .ss-flow-col.is-out .ss-flow-when"]
        self.assertIn("grid-column: 1", first)
        self.assertIn("grid-column: 2", second)

    def test_flow_link_focus_visible(self):
        self.assertIn("outline: 2px solid var(--ss-primary)", dict(self.rules())["a.ss-flow-node:focus-visible"])

    def test_index_targets_min_24px(self):
        """목록의 버전 칩과 메뉴 단추는 WCAG 2.5.8 최소 크기(24px = xl)를 지킨다. 칩끼리 간격이 xs라 간격 예외에 들지 않는다."""
        body = [b for s, b in self.rules() if ".ss-index-versions .ss-chip" in s and ".ss-menu > summary" in s]
        self.assertTrue(body and "min-height: var(--ss-space-xl)" in body[0])

    def test_index_chips_do_not_break(self):
        """좁은 창에서 버전 열이 좁아도 칩·메뉴 단추 글자는 한 줄로 둔다. 칸의 overflow-wrap: anywhere를 받아
        "v0 .1. 0"처럼 글자마다 끊기던 것을 막는다(헤드리스 240px 확인에서 찾음). 넘치면 페이지가 가로로 스크롤한다."""
        body = [b for s, b in self.rules() if ".ss-index-versions .ss-chip" in s and ".ss-menu > summary" in s]
        self.assertTrue(body and "white-space: nowrap" in body[0])

    def test_current_chip_hover(self):
        """현행 칩(가장 자주 누르는 링크)도 올림 모양이 있다. .ss-chip:hover 바탕은 is-current 바탕에 진다."""
        rules = dict(self.rules())
        self.assertIn("a.ss-chip.is-current:hover", rules)
        self.assertIn("var(--ss-", rules["a.ss-chip.is-current:hover"])

    def test_old_index_classes_gone(self):
        css = CSS.read_text(encoding="utf-8")
        for old in (".ss-failed", "body.ss-index a", ".ss-current"):
            self.assertNotIn(old, css)

    def test_prop_row_grid(self):
        """속성 줄은 2열 격자다. 키 열 폭이 고정이라 값이 줄마다 같은 자리에서 시작한다(#78)."""
        rules = dict(self.rules())
        self.assertIn("display: grid", rules[".ss-prop-row"])
        self.assertIn("grid-template-columns: 6em 1fr", rules[".ss-prop-row"])
        self.assertIn("align-items: baseline", rules[".ss-prop-row"])   # 24px 칩이 든 줄에서도 키와 값 글자가 같은 선에 선다
        self.assertIn("overflow-wrap: anywhere", rules[".ss-prop-key"])
        self.assertNotIn("flex", rules[".ss-prop-key"])

    def test_prop_section_head(self):
        """섹션 제목 줄은 패널 머리와 같은 글자(caption, text-dim)이고 높이 xl이다(#78)."""
        rules = dict(self.rules())
        self.assertIn("border-top: 1px solid var(--ss-line)", rules[".ss-prop-section"])
        head = rules[".ss-prop-section h3"]
        for decl in ("min-height: var(--ss-space-xl)", "font-size: var(--ss-text-caption)", "color: var(--ss-text-dim)"):
            self.assertIn(decl, head)
        self.assertIn("prop-section", front_matter()["components"])

    def test_layer_dim_and_removed_without_opacity(self):
        """흐림·삭제 레이어 줄은 opacity로 흐리지 않는다. 글자 대비가 AA 아래로 떨어지기 때문이다(#77, #84)."""
        for sel, body in self.rules():
            if ".ss-layer.is-dim" in sel or ".ss-layer.is-removed" in sel:
                self.assertNotIn("opacity", body, sel)
        rules = dict(self.rules())
        self.assertIn("color: var(--ss-text-dim)", rules[".ss-layer.is-dim .ss-layer-name, .ss-layer.is-dim .ss-layer-icon"])
        self.assertIn("display: block", rules[".ss-layer.is-dim .ss-layer-vis"])
        self.assertIn("display: none", rules[".ss-layer-vis"])
        self.assertIn("text-decoration: line-through", rules[".ss-layer.is-removed .ss-layer-name"])

    def test_no_depth_indent_rules(self):
        """깊이는 안내선 span 수로 보인다. data-depth 들여쓰기 규칙은 없다(#77)."""
        self.assertNotIn(".ss-layer[data-depth=", CSS.read_text(encoding="utf-8"))
        self.assertIn("width: var(--ss-space-md)", dict(self.rules())[".ss-layer-guide"])

    def test_layer_targets_min_24px(self):
        """레이어 줄, 접기 열, 섹션 제목 단추는 최소 24px(xl)이다(#77)."""
        rules = dict(self.rules())
        self.assertIn("min-height: var(--ss-space-xl)", rules[".ss-layer"])
        self.assertIn("height: var(--ss-space-xl)", rules[".ss-layer-fold"])
        self.assertIn("width: var(--ss-space-xl)", rules[".ss-layer-fold"])
        self.assertIn("min-height: var(--ss-space-xl)", rules[".ss-panel-toggle"])

    def test_left_sections_share_height(self):
        """왼쪽 열은 grid다. 레이어 행이 남는 높이를 채우고 나머지는 제 내용까지만 커지며, 섹션마다 본문만 스크롤한다(#77, #94)."""
        rules = dict(self.rules())
        left = rules[".ss-left"]
        self.assertIn("display: grid", left)
        self.assertIn("grid-template-rows: minmax(calc(var(--ss-space-xl) * 6), 1fr)", left)
        self.assertIn("grid-auto-rows: minmax(auto, max-content)", left)
        self.assertIn("align-content: start", left)
        self.assertIn("min-height: calc(var(--ss-space-xl) * 3)", rules[".ss-left .ss-panel"])
        self.assertIn("overflow: auto", rules[".ss-left .ss-panel > .ss-panel-body"])
        self.assertIn("flex: none", rules[".ss-left .ss-panel h2"])
        # 내용 폭이 스크롤 막대에 따라 바뀌지 않는다
        self.assertIn("container-type: inline-size", left)
        self.assertIn("grid-template-columns: minmax(0, 1fr)", left)
        body = '.ss-left .ss-panel:not([data-panel="layers"]) > .ss-panel-body'
        self.assertIn("overflow-x: hidden", rules[body])
        self.assertIn("width: calc(100cqw - var(--ss-space-md) * 2)", rules[body + " > *"])
        # 접힌 섹션은 제목 높이, 레이어를 접으면 첫 행도 제목 높이다
        self.assertIn("min-height: var(--ss-space-xl)", rules['.ss-left .ss-panel:has(> h2 > .ss-panel-toggle[aria-expanded="false"])'])
        self.assertIn("grid-template-rows: auto", rules['.ss-left:has(> .ss-panel:first-child > h2 > .ss-panel-toggle[aria-expanded="false"])'])
        self.assertIn("display: grid", rules["body.is-panels-open .ss-left"])
        # 전이도도 막대 폭만큼 줄지 않는다. 줄면 높이가 함께 줄어 빈 막대가 남는다(#97)
        self.assertIn("max-width: calc(var(--ss-space-xl) * 12)", rules[".ss-left .ss-flow"])

    def test_open_panels_stack_when_narrower_than_both(self):
        """두 패널 폭의 합(테두리 포함 582px)보다 좁은 창에서는 위아래로 쌓는다(#97)."""
        css = CSS.read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 581px)", css)
        self.assertLess(css.index("@media (max-width: 1099px)"), css.index("@media (max-width: 581px)"))
        rules = dict(self.rules())
        self.assertIn("grid-template-rows: minmax(0, 3fr) minmax(0, 2fr)", rules["body.is-panels-open .ss-main"])

    def test_outside_state_border_contrast(self):
        """화면 밖 상태(next) 노드 테두리는 패널 배경과 비텍스트 대비 3:1을 넘는다(#94)."""
        self.assertIn("stroke: var(--ss-text-dim)", dict(self.rules())[".ss-node.is-outside rect"])
        c = front_matter()["colors"]
        self.assertGreaterEqual(contrast(c["text-dim"], c["panel"]), 3.0)

    def test_left_section_head_matches_prop_section(self):
        """왼쪽 열 섹션 제목 줄은 속성 섹션 제목과 같은 글자·높이다(#77)."""
        rules = dict(self.rules())
        head = rules[".ss-left .ss-panel h2"]
        for decl in ("min-height: var(--ss-space-xl)", "font-size: var(--ss-text-caption)", "padding: 0",
                     "font-weight: var(--ss-weight-title)", "color: var(--ss-text-dim)"):
            self.assertIn(decl, head)
        self.assertIn("border-top: 1px solid var(--ss-line)", rules[".ss-left .ss-panel"])
        self.assertIn("border-top: 0", rules[".ss-left .ss-panel:first-child"])
        # 접힘 표시 글자는 접근 가능한 이름에 넣지 않는다(상태는 aria-expanded가 전한다). 대체 글 문법을 모르는 브라우저용 앞 선언을 둔다
        for sel, glyph in ((".ss-panel-toggle::before", "\\25BE"), ('.ss-panel-toggle[aria-expanded="false"]::before', "\\25B8")):
            self.assertIn(f'content: "{glyph}" / ""', rules[sel])

    def test_ancestor_before_hover_before_selected(self):
        """조상 바탕 → 올림 → 선택 순서라 조상 줄에 올리면 raise가, 선택 줄은 선택 바탕이 보인다(#77)."""
        sels = [sel for sel, _ in self.rules()]
        at = lambda name: next(n for n, sel in enumerate(sels) if name in sel.split(", "))
        self.assertLess(at(".ss-layer.is-ancestor"), at(".ss-layer:hover"))
        self.assertLess(at(".ss-layer:hover"), at(".ss-layer.is-selected"))
        self.assertIn("var(--ss-primary-faint)", dict(self.rules())[".ss-layer.is-ancestor"])

    def test_props_targets_min_24px(self):
        """속성 패널의 상태 칩과 칩(자식, 이력)은 최소 24px(xl)이다(#78)."""
        rules = dict(self.rules())
        self.assertIn("min-height: var(--ss-space-xl)", rules[".ss-vis"])
        self.assertIn("min-height: var(--ss-space-xl)", rules['[data-panel-body="props"] .ss-chip'])

    def test_vis_variants(self):
        """상태 칩: 테두리는 노출, 지금 상태는 primary-bg 바탕과 primary 꼬리표. 그림자는 쓰지 않는다(#78)."""
        rules = dict(self.rules())
        self.assertIn("var(--ss-ok)", rules[".ss-vis.is-shown"])
        self.assertIn("var(--ss-text-dim)", rules[".ss-vis.is-hidden"])
        self.assertIn("border-style: dashed", rules[".ss-vis.is-unspecified"])
        self.assertIn("background: var(--ss-primary-bg)", rules[".ss-vis.is-current"])
        self.assertIn("color: var(--ss-primary)", rules[".ss-vis.is-current small"])
        self.assertIn("vis", front_matter()["components"])

    def test_chip_has_no_visibility_variants(self):
        """노출 표시는 상태 칩(.ss-vis)이 맡는다. 칩(.ss-chip)에 노출 변형을 두지 않는다(#78)."""
        sels = [s for s, _ in self.rules()]
        for old in (".ss-chip.is-shown", ".ss-chip.is-hidden", ".ss-chip.is-unspecified"):
            self.assertFalse([s for s in sels if old in s], old)
        design = DESIGN.read_text(encoding="utf-8")
        row = [line for line in design.splitlines() if line.startswith("| `chip` |")][0]
        self.assertNotIn("is-shown", row)

    def test_overlay_rules(self):
        self.assertEqual(self.decl(".has-overlay", "grid-template-columns"), "minmax(0, 1fr)")   # 긴 문구가 폭을 늘리지 않는다
        self.assertEqual(self.decl(".ss-wire-body", "isolation"), "isolate")   # 본문 핀(z-index)이 층 위로 올라오지 않는다
        self.assertEqual(self.decl(".ss-over", "pointer-events"), "none")
        self.assertEqual(self.decl(".ss-scrim", "pointer-events"), "none")
        self.assertEqual(self.decl(".ss-over > .is-overlay", "pointer-events"), "auto")
        self.assertEqual(self.decl("body.dark .ss-frame", "--ss-wire-scrim"), "var(--ss-wire-scrim-dark)")

    def test_overlay_body_matches_wire(self):
        """본문 묶음의 배치 값은 겹침이 없는 와이어 영역과 같다. 다르면 겹쳐 뜨는 요소가 본문을 옮긴다."""
        for prop in ("display", "flex-direction", "gap", "padding"):
            self.assertEqual(self.decl(".ss-wire-body", prop), self.decl(".ss-wire, .ss-wire-before", prop), prop)

    def test_overlay_rules_win(self):
        """특이도가 같은 기존 규칙보다 뒤에 있어야 하는 겹침 규칙."""
        for new, old, prop in ((".has-overlay", ".ss-wire", "display"), (".has-overlay", ".ss-wire", "padding"),
                               (".is-overlay.d-del", ".ss-el.d-del", "opacity")):
            self.assertEqual(specificity(new), specificity(old), (new, old))
            self.assertLess(self.last_rule(old, prop), self.last_rule(new, prop), (new, old))
        # 숨은 요소 보기의 기존 규칙(순서와 상관없이 이긴다)
        self.assertGreater(specificity(".is-overlay.is-hidden .ss-el.is-hidden"), specificity("body.show-hidden .ss-el.is-hidden"))

    def test_selected_hidden_element_not_faded(self):
        """고른 숨은 요소와 그 조상은 흐림을 이긴다. :has를 모르는 브라우저에서도 규칙이 깨지지 않게 흐림 규칙과 따로 둔다(#99)."""
        fade = "body.show-hidden .ss-el.is-hidden"
        self.assertEqual(self.decl(fade, "opacity"), ".35")
        for sel in (fade + ".is-selected", fade + ":has(.is-selected)"):
            hits = [dict(declarations(b))["opacity"] for s, b in self.rules() if sel in [p.strip() for p in s.split(",")]]
            self.assertEqual(hits, ["1"], sel)

    def test_overlay_scroll_edge_kept(self):
        """면 테두리가 스크롤 컨테이너의 오른쪽 굵은 선을 지우지 않는다."""
        self.assertEqual(self.decl(".is-overlay > .ss-box.is-scroll", "border-right"), self.decl(".ss-box.is-scroll", "border-right"))

    def test_sheet_outline_inside(self):
        """바텀시트의 윤곽은 두께만큼 안쪽이다. 프레임이 넘친 부분을 자른다."""
        for state in ("is-hover", "is-selected", "d-add", "d-mod", "d-mov", "d-del", "d-warn"):
            width = self.decl(f".ss-el.{state}", "outline").split()[0]
            hits = [dict(declarations(body))["outline-offset"] for s, body in self.rules()
                    if f".is-bottom-sheet > .is-overlay.{state}" in [p.strip() for p in s.split(",")]]
            self.assertEqual(hits, ["-" + width], state)

    def test_dark_device_inverts_frames_only(self):
        dark = [s for s, _ in self.rules() if "body.dark" in s]
        self.assertEqual(dark, ["body.dark .ss-frame"])


if __name__ == "__main__":
    unittest.main()
