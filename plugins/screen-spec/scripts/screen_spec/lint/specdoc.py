"""기획 문서(.md) 해석: 프론트매터, `##` 섹션, 표 (storage-rules §8)."""
import re
from dataclasses import dataclass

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

_FENCE = re.compile(r"\s{0,3}(```|~~~)")
_PIPE = re.compile(r"(?<!\\)\|")
_SEP_CELL = re.compile(r":?-+:?")


@dataclass
class SpecDoc:
    frontmatter: "dict | None"
    fm_error: "str | None"
    sections: list   # [(## 제목, 본문)] 문서 순서. 첫 ## 앞 내용은 버린다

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


def parse(text):
    front, err, body = _split_front(text.splitlines())
    sections, title, buf, fenced = [], None, [], False
    for line in body:
        if _FENCE.match(line):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            if title is not None:
                sections.append((title, "\n".join(buf)))
            title, buf = line[3:].strip(), []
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
    return [c.replace("\\|", "|").strip() for c in _PIPE.split(s)]


def first_table(body):
    """첫 표의 (헤더, 행들). 표가 없으면 None."""
    block = []
    for line in body.splitlines():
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
    """SpecDoc. UTF-8로 읽을 수 없으면 None. 결과(와 오류)는 ctx.cache에 둔다."""
    cache = ctx.cache.setdefault("docs", {})
    if rel not in cache:
        try:
            cache[rel] = (parse(ctx.read_text(rel)), None)
        except (UnicodeDecodeError, OSError, ValueError) as exc:
            cache[rel] = (None, yamlio.error_line(exc))
    return cache[rel][0]
