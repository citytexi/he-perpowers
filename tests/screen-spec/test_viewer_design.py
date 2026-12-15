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


def css_rules(text):
    """주석을 지운 CSS의 (선택자, 선언 본문) 목록. @media 안 규칙은 한 단계 펼친다."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    out, i = [], 0
    while True:
        start = text.find("{", i)
        if start < 0:
            return out
        sel = text[i:start].strip()
        if sel.startswith("@media"):
            depth, j = 1, start + 1
            while depth:
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                j += 1
            out += css_rules(text[start + 1:j - 1])
            i = j
        else:
            end = text.index("}", start)
            out.append((" ".join(sel.split()), text[start + 1:end].strip()))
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
        for name, props in fm["components"].items():
            for prop, val in props.items():
                m = re.fullmatch(r"\{(colors|spacing|rounded|typography)\.([\w-]+)\}", str(val))
                self.assertIsNotNone(m, f"{name}.{prop}")
                self.assertIn(m.group(2), fm[m.group(1)], f"{name}.{prop}")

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
        for fg, bg in (("text", "bg"), ("text", "panel"), ("text", "raise"), ("text-dim", "bg"), ("text-dim", "panel"),
                       ("primary", "bg"), ("primary", "panel"), ("wire-text", "wire-bg")):
            self.assertGreaterEqual(contrast(c[fg], c[bg]), 4.5, f"{fg} on {bg}")


WIRE_MARKERS = (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text")
SIZED = ("font-size", "border-radius", "padding", "margin", "gap")
ALLOWED_PX = {"0"}   # 1px·2px는 선 두께(border, outline)에만 쓴다. 여백·간격은 간격 단계만


def is_wire_rule(sel):
    """쉼표로 나눈 선택자 하나하나가 와이어프레임 표시를 담으면 와이어프레임 규칙이다."""
    return all(any(m in part for m in WIRE_MARKERS) for part in sel.split(","))


def declarations(body):
    return [(name.strip().lower(), val.strip()) for name, val in re.findall(r"([\w-]+)\s*:\s*([^;]+)", body)]


class ViewerCssTest(unittest.TestCase):
    def rules(self):
        return css_rules(CSS.read_text(encoding="utf-8"))

    def test_wire_markers_fixed(self):
        self.assertEqual(WIRE_MARKERS, (".ss-el", ".ss-box", ".ss-placeholder", ".ss-field", ".ss-btn", ".ss-link-text"))

    def test_no_raw_colors(self):
        """:root 밖에서는 와이어프레임 규칙까지 색을 토큰으로만 쓴다."""
        for sel, body in self.rules():
            if sel == ":root":
                continue
            rest = re.sub(r"var\(--ss-[\w-]+\)", "", body)
            self.assertNotRegex(rest, r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", sel)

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
        body = dict(self.rules())["body.show-ids .ss-el::before"]
        self.assertIn("background: var(--ss-wire-pin)", body)

    def test_dark_device_inverts_frames_only(self):
        dark = [s for s, _ in self.rules() if "body.dark" in s]
        self.assertEqual(dark, ["body.dark .ss-frame"])


if __name__ == "__main__":
    unittest.main()
