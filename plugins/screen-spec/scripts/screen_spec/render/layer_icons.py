"""레이어 줄의 요소 종류 아이콘 표.

종류를 더하면 ICONS에 한 줄을 더한다. 표에 없는 종류는 `default` 아이콘으로 그린다.
`screen`은 화면 줄, `overlay`는 겹쳐 뜨는 요소의 줄(요소 종류가 아니다), `hidden`은 숨김 표시(눈 감김), `external`은 흐름 바의 앱 밖 노드다. 페이지마다 sprite()를 한 번 넣고, 줄은 `<use href="#ss-i-<키>">`로 가져다 쓴다.
모양은 16×16 viewBox에 선만 쓰고 색은 CSS(currentColor)가 준다.
"""

ICONS = {
    "screen": '<rect x="4.5" y="1.5" width="7" height="13" rx="1.5"/>',
    "container": '<rect x="2.5" y="2.5" width="11" height="11" rx="1" stroke-dasharray="2 1.5"/>',
    "text": '<path d="M3.5 4h9M8 4v9" stroke-width="1.5"/>',
    "button": '<rect x="1.5" y="4.5" width="13" height="7" rx="3.5"/>',
    "link": '<path d="M7 9a2.5 2.5 0 0 0 3.5 0l2-2A2.5 2.5 0 0 0 9 3.5l-.8.8M9 7a2.5 2.5 0 0 0-3.5 0l-2 2A2.5 2.5 0 0 0 7 12.5l.8-.8"/>',
    "input": '<rect x="1.5" y="4.5" width="13" height="7" rx="1"/><path d="M4.5 6.5v3"/>',
    "image": '<rect x="2.5" y="3.5" width="11" height="9" rx="1"/><path d="M3 12l3.5-4 2.5 3 1.5-1.5 2.5 2.5"/>',
    "list": '<path d="M3 4.5h10M3 8h10M3 11.5h10"/>',
    "loading": '<path d="M8 2.5a5.5 5.5 0 1 1-5.5 5.5" stroke-width="1.5"/>',
    "icon": '<circle cx="8" cy="8" r="5.5"/><path d="M5.5 5.5l5 5M10.5 5.5l-5 5"/>',
    "custom": '<path d="M6 4.5L2.5 8 6 11.5M10 4.5L13.5 8 10 11.5"/>',
    "legacy": '<rect x="2.5" y="2.5" width="11" height="11" rx="1"/><path d="M2.5 13.5l11-11"/>',
    "overlay": '<rect x="2.5" y="2.5" width="8" height="8" rx="1"/><rect x="5.5" y="5.5" width="8" height="8" rx="1"/>',
    "default": '<path d="M8 3l5 5-5 5-5-5z"/>',
    "hidden": '<path d="M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8z"/><path d="M2.5 13.5l11-11"/>',
    "external": '<path d="M9 2.5h4.5V7M13.5 2.5L7 9"/><path d="M11.5 9.5v4h-9v-9h4"/>',
}
_NOT_KINDS = ("screen", "overlay", "default", "hidden", "external")


def icon_key(kind):
    """요소 종류의 아이콘 키. 표에 있는 종류면 그 키, 아니면(빈 값, 모르는 종류) `default`."""
    return kind if isinstance(kind, str) and kind in ICONS and kind not in _NOT_KINDS else "default"


def sprite():
    """표의 모든 아이콘을 표 순서대로 담은 숨긴 SVG 묶음."""
    symbols = "".join(f'<symbol id="ss-i-{key}" viewBox="0 0 16 16"><g fill="none" stroke="currentColor">{body}</g></symbol>'
                      for key, body in ICONS.items())
    return f'<svg class="ss-icons" aria-hidden="true"><defs>{symbols}</defs></svg>'
