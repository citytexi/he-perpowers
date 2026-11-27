"""기획 문서(.md) 해석: 프론트매터, `##` 섹션, 표 (storage-rules §8)."""
import re
import unicodedata
from dataclasses import dataclass
from typing import NamedTuple

from .. import yamlio

SECTIONS = ("개정 이력", "확정 스펙", "상태", "화면 구성 요소", "이동과 중단", "개발자 메모", "미확정 사항")
HEADERS = {"개정 이력": ["버전", "날짜", "내용", "바뀐 ID"],
           "상태": ["상태", "상태 ID", "내용", "사용자 행동", "자동 전이"],
           "화면 구성 요소": ["요소 ID", "설명"]}
STATE_LABELS = {"default": "기본", "loading": "로딩", "empty": "빈", "partial": "부분 성공",
                "error-recoverable": "에러(사용자가 해결 가능)",
                "error-unrecoverable": "에러(사용자가 해결 불가)",
                "offline": "오프라인", "permission-denied": "권한 거부", "custom": "기타"}
FRONT_KEYS = ("type", "date", "version", "screen_id", "screen_name", "app", "screen_model", "entry", "next")

_FENCE_OPEN = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
_FENCE_CLOSE = re.compile(r" {0,3}(`{3,}|~{3,})[ \t]*")
_HEADING = re.compile(r" {0,3}##(?:[ \t]+(.*?))?")
_CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+[ \t]*$")
_PIPE = re.compile(r"(?<!\\)\|")
_SEP_CELL = re.compile(r":?-+:?")
_BR = re.compile(r"<br\s*/?>", re.IGNORECASE)
_TICKS = re.compile(r"`([^`]*)`")
_ID_LIST = re.compile(r"[+~-][a-z][a-z0-9-]*(, [+~-][a-z][a-z0-9-]*)*")
_BULLET = re.compile(r"[-*] (.*)")


@dataclass
class SpecDoc:
    frontmatter: "dict | None"
    fm_error: "str | None"
    sections: list   # [(## 제목(NFC), 본문)] 문서 순서. 첫 ## 앞 내용은 버린다

    def count(self, title):
        return sum(1 for t, _ in self.sections if t == title)

    def table_body(self, title):
        """표를 읽을 섹션 본문. 섹션이 없거나, 비었거나, 둘 이상이면 None(SS-12가 보고한다)."""
        body = self.section(title)
        if body is None or not body.strip() or self.count(title) > 1:
            return None
        return body

    def section(self, title):
        for t, body in self.sections:
            if t == title:
                return body
        return None


def _split_front(lines):
    """(frontmatter, 오류, 본문 줄들)."""
    if not lines or lines[0].rstrip() != "---":
        return None, "프론트매터가 없다(첫 줄이 `---`가 아니다)", lines
    for n in range(1, len(lines)):
        if lines[n].rstrip() == "---":
            try:
                value = yamlio.load_text_strict("\n".join(lines[1:n]) + "\n")
            except yamlio.READ_ERRORS as exc:
                return None, yamlio.error_line(exc), lines[n + 1:]
            if not isinstance(value, dict):
                return None, "프론트매터 최상위가 매핑이 아니다", lines[n + 1:]
            return value, None, lines[n + 1:]
    return None, "프론트매터를 닫는 `---`가 없다", lines[1:]


def lines_of(text):
    """`\\n`으로만 줄을 나누고 줄 끝 `\\r`을 뗀다. 셀 안의 NEL·U+2028 같은 문자는 줄바꿈이 아니다."""
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return [l[:-1] if l.endswith("\r") else l for l in parts]


class _Fence:
    """코드 펜스 상태. 닫는 펜스는 여는 펜스와 같은 문자이고 길이가 같거나 길어야 한다."""

    def __init__(self):
        self.open = None   # (문자, 길이)

    def step(self, line):
        """이 줄이 펜스 안(여닫는 줄 포함)이면 True."""
        if self.open is None:
            m = _FENCE_OPEN.fullmatch(line)
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                self.open = (m.group(1)[0], len(m.group(1)))
                return True
            return False
        m = _FENCE_CLOSE.fullmatch(line)
        if m and m.group(1)[0] == self.open[0] and len(m.group(1)) >= self.open[1]:
            self.open = None
        return True


def heading(line):
    """`##` 제목이면 NFC 제목 문자열, 아니면 None. 앞 공백 0~3칸, `##` 뒤 공백·탭, 닫는 `#`열을 허용한다."""
    m = _HEADING.fullmatch(line)
    if not m:
        return None
    title = _CLOSING_HASHES.sub("", m.group(1) or "").strip()
    return unicodedata.normalize("NFC", title)


def parse(text):
    front, err, body = _split_front(lines_of(text))
    sections, title, buf, fence = [], None, [], _Fence()
    for line in body:
        h = None if fence.step(line) else heading(line)
        if h is not None:
            if title is not None:
                sections.append((title, "\n".join(buf)))
            title, buf = h, []
        elif title is not None:
            buf.append(line)
    if title is not None:
        sections.append((title, "\n".join(buf)))
    return SpecDoc(front, err, sections)


def _cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [unicodedata.normalize("NFC", c.replace("\\|", "|").strip()) for c in _PIPE.split(s)]


def first_table(body):
    """코드 펜스 밖 첫 표의 (헤더, 행들). 셀은 NFC다. 표가 없으면 None."""
    block, fence = [], _Fence()
    for line in lines_of(body):
        if fence.step(line):
            if block:
                break
            continue
        if line.strip().startswith("|"):
            block.append(line)
        elif block:
            break
    if not block:
        return None
    header = _cells(block[0])
    rows = [_cells(l) for l in block[1:]]
    rows = [r for r in rows if not all(_SEP_CELL.fullmatch(c) for c in r)]
    return header, rows


def load_doc(ctx, rel):
    """(SpecDoc | None, 오류 한 줄 | None). UTF-8로 읽을 수 없으면 (None, 오류). 결과는 ctx.memo("ss.docs")에 둔다."""
    def read():
        try:
            return parse(ctx.read_text(rel)), None
        except (UnicodeDecodeError, OSError, ValueError) as exc:
            return None, yamlio.error_line(exc)
    return ctx.memo("ss.docs", rel, read)


class HistoryItem(NamedTuple):
    text: str
    ids: tuple   # 부호 붙은 토큰("+logo"). 항목 안 순서, 중복 없음


def history_table(doc):
    """(행 목록 | None, 오류 문장 | None). 섹션이 없거나 비었거나 둘 이상이면 (None, None): SS-12가 보고한다."""
    title = "개정 이력"
    body = doc.table_body(title)
    if body is None:
        return None, None
    table = first_table(body)
    if table is None:
        return None, f"{title} 섹션에 표가 없다"
    header, rows = table
    if header != HEADERS[title]:
        return None, f"{title} 표의 헤더가 양식과 다르다"
    width = len(header)
    return [tuple((r + [""] * width)[:width]) for r in rows], None


def _tokens(text):
    """text 안 백틱 중 내용이 부호 붙은 ID 목록 형식인 것의 토큰. 순서를 지키고 중복을 뺀다."""
    out = []
    for m in _TICKS.finditer(text):
        if _ID_LIST.fullmatch(m.group(1)):
            out.extend(t for t in m.group(1).split(", ") if t not in out)
    return tuple(out)


def history_items(content, changed):
    """`내용` 칸의 항목. `<br>`로 나눈다. `<br>`가 없으면 항목 하나이고 ids는 `바뀐 ID` 칸의 토큰 전체다."""
    if not _BR.search(content):
        m = _TICKS.fullmatch(changed.strip())
        value = m.group(1) if m else ""
        ids = tuple(dict.fromkeys(value.split(", "))) if _ID_LIST.fullmatch(value) else ()
        return [HistoryItem(content.strip(), ids)]
    parts = [p.strip() for p in _BR.split(content)]
    return [HistoryItem(p, _tokens(p)) for p in parts if p]


def open_items(doc):
    """"미확정 사항" 섹션의 맨 앞 `- `·`* ` 목록 항목(들여쓴 줄은 그 항목에 붙인다). 섹션이 없으면 None, `없음`이면 []."""
    body = doc.section("미확정 사항")
    if body is None:
        return None
    if body.strip() == "없음":
        return []
    items = []
    for line in lines_of(body):
        m = _BULLET.fullmatch(line)
        if m:
            items.append(m.group(1).strip())
        elif items and line[:1] in (" ", "\t") and line.strip():
            items[-1] += "\n" + line.strip()
    return items
