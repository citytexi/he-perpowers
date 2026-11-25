"""위키 lint 공통부: 위키 상태(WK-00 판정), 페이지 분류, 프론트매터, 링크 추출·해석, 민감 패턴.

설계 5.3 "페이지 분류"와 "링크 해석"이 정본이다. WK 규칙 모듈은 이 모듈의 함수로만 페이지를 읽고 링크를 푼다.
규칙 사이에 나눌 값은 ctx.memo("wk.*", ...)에 둔다.
"""
import os
import re
import unicodedata
from dataclasses import dataclass

from .. import manifest, wikigen
from . import specdoc

STATE_ABSENT, STATE_UNINIT, STATE_READY = "absent", "uninit", "ready"
KINDS = ("generated", "template", "content", "report", "other")

GENERATED = ("wiki/CLAUDE.md", "wiki/conventions.md")
LOG = "wiki/log.md"
_TEMPLATE_DIRS = ("wiki/templates/", "wiki/templates.local/")
_CONTENT_DIRS = ("wiki/sources/", "wiki/concepts/", "wiki/entities/")
_CONTENT_PAGES = ("wiki/overview.md", "wiki/synthesis/open-questions.md")
_REPORT = re.compile(r"wiki/synthesis/lint-[^/]*\.md")


def _nfc(s):
    return unicodedata.normalize("NFC", s)


def kind(rel):
    """설계 5.3 "페이지 분류". wiki/ 아래 .md가 아니면 None. 비교는 NFC로 한다."""
    rel = _nfc(rel)
    if not rel.startswith("wiki/") or not rel.endswith(".md"):
        return None
    if rel in GENERATED:
        return "generated"
    if rel.startswith(_TEMPLATE_DIRS):
        return "template"
    if rel.startswith(_CONTENT_DIRS) or rel in _CONTENT_PAGES:
        return "content"
    if _REPORT.fullmatch(rel):
        return "report"
    return "other"


def pages(ctx):
    """검사 대상 파일 중 wiki/ 아래 .md. 루트 기준 경로는 저장소 그대로(NFC가 아닐 수 있다)."""
    return ctx.memo("wk.pages", "all", lambda: [rel for rel in ctx.files if kind(rel) is not None])


def state(ctx):
    """목록 파일이 있으면 READY. 없고 위키 페이지가 있으면 UNINIT. 둘 다 없으면 ABSENT."""
    def compute():
        if os.path.lexists(ctx.root / manifest.MANIFEST):
            return STATE_READY
        return STATE_UNINIT if pages(ctx) else STATE_ABSENT
    return ctx.memo("wk.state", "state", compute)


def settings(ctx):
    """정규화한 wiki 설정. 설정을 읽지 못했거나 wiki 값 형식이 틀리면(WK-14) None."""
    def compute():
        if ctx.config is None:
            return None
        try:
            return wikigen.settings_from_config(ctx.config)
        except wikigen.WikiSettingsError:
            return None
    return ctx.memo("wk.settings", "settings", compute)


@dataclass
class Page:
    rel: str
    text: "str | None"          # UTF-8로 읽지 못하면 None
    error: "str | None"         # 읽기 오류 한 줄
    frontmatter: "dict | None"
    fm_error: "str | None"      # 프론트매터가 없거나 읽지 못한 이유
    body_start: int             # 본문 첫 줄 번호(1부터). 프론트매터가 없으면 1


def page(ctx, rel):
    def read():
        try:
            text = ctx.read_text(rel)
        except (UnicodeDecodeError, OSError) as exc:
            return Page(rel, None, f"UTF-8로 읽을 수 없다: {type(exc).__name__}", None, None, 1)
        lines = specdoc.lines_of(text)
        front, err, body = specdoc._split_front(lines)
        start = len(lines) - len(body) + 1 if front is not None else 1
        return Page(rel, text, None, front, err, start)
    return ctx.memo("wk.page", rel, read)


@dataclass(frozen=True)
class Link:
    target: str     # 위키 링크는 별칭·절을 뗀 NFC 대상, 마크다운 링크는 괄호 안 경로 그대로
    line: int       # 원문 기준 줄 번호(1부터)
    kind: str       # "wiki" | "md"


_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
_INLINE_CODE = re.compile(r"(`+)(?!`).+?(?<!`)\1(?!`)")
_WIKI_LINK = re.compile(r"!?\[\[([^\[\]\n]+?)\]\]")
_MD_LINK = re.compile(r"!?\[[^\[\]\n]*\]\(\s*<?([^()\s<>]+)>?(?:\s+\"[^\"\n]*\")?\s*\)")
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


def _blank(m):
    """줄 번호를 지키도록 줄바꿈만 남기고 지운다."""
    return re.sub(r"[^\n]", " ", m.group())


def _visible_lines(text):
    """HTML 주석, 코드 펜스, 인라인 코드를 지운 줄들. 줄 수와 순서는 원문과 같다."""
    text = _COMMENT.sub(_blank, text)
    out, fence = [], specdoc._Fence()
    for line in text.split("\n"):
        if line.endswith("\r"):
            line = line[:-1]
        out.append("" if fence.step(line) else _INLINE_CODE.sub(_blank, line))
    return out


def links(text):
    """위키 링크와 마크다운 링크. 주석·코드 펜스(``` ~~~)·인라인 코드 안은 링크가 아니다.

    마크다운 링크 중 스킴이 있거나(`https:` 등) `#`으로 시작하는 것은 뺀다. 대상이 빈 위키 링크(`[[#절]]`)도 뺀다.
    """
    out = []
    for n, line in enumerate(_visible_lines(text), 1):
        found = []
        for m in _WIKI_LINK.finditer(line):
            target = _nfc(m.group(1).split("|", 1)[0].split("#", 1)[0].strip())
            if target:
                found.append((m.start(), Link(target, n, "wiki")))
        for m in _MD_LINK.finditer(line):
            target = m.group(1)
            if not target.startswith("#") and not _SCHEME.match(target):
                found.append((m.start(), Link(target, n, "md")))
        out.extend(link for _, link in sorted(found, key=lambda x: x[0]))
    return out


def _index(ctx):
    """링크 해석 표: (위키 페이지 stem, raw 파일명, raw .md stem) → 루트 기준 경로. 같은 키는 경로 순 첫 파일."""
    stems, raw_names, raw_stems, files = {}, {}, {}, {}
    for rel in ctx.files:
        nrel = _nfc(rel)
        files.setdefault(nrel, rel)
        name = nrel.rsplit("/", 1)[-1]
        k = kind(rel)
        if k is not None and k not in ("generated", "template"):
            stems.setdefault(name[:-len(".md")], rel)
        if nrel.startswith("raw/"):
            raw_names.setdefault(name, rel)
            if name.endswith(".md"):
                raw_stems.setdefault(name[:-len(".md")], rel)
    return {"stems": stems, "raw_names": raw_names, "raw_stems": raw_stems, "files": files}


def resolve(ctx, target):
    """설계 5.3 "링크 해석". 찾으면 루트 기준 경로, 못 찾으면 None.

    impl_paths 접두사로 시작하면 저장소 루트 기준 `대상`이나 `대상.md`만 본다. 그 밖에는 마지막 `/` 뒤 조각에서
    끝의 `.md`를 뗀 이름으로 ① 위키 페이지 stem(생성 페이지·템플릿 제외) ② raw/ 안 파일명(확장자 포함)
    ③ raw/ 안 .md stem 순으로 찾는다. ④ raw/assets/ 안 파일명은 ②에 들어 있다.
    """
    idx = ctx.memo("wk.links", "index", lambda: _index(ctx))
    target = _nfc(target)
    s = settings(ctx)
    if s is not None and target.startswith(tuple(s.impl_paths)):
        for cand in (target, target + ".md"):
            if cand in idx["files"]:
                return idx["files"][cand]
        return None
    name = target.rsplit("/", 1)[-1]
    if name.endswith(".md"):
        name = name[:-len(".md")]
    return idx["stems"].get(name) or idx["raw_names"].get(name) or idx["raw_stems"].get(name)


# 민감 패턴(종류 이름 → 정규식). 참고 위키 lint.py의 SENSITIVE에서 출발해 오탐을 줄였다.
# 이메일: 도메인 마지막 조각이 이미지·문서 확장자면 파일명(`logo@2x.png`)으로 본다(계획 결정 11).
SENSITIVE = {
    "이메일": re.compile(
        r"[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
        r"\.(?!(?:png|jpe?g|gif|svg|webp|pdf|md|ya?ml)(?![A-Za-z0-9-]))[A-Za-z]{2,}"
        r"(?![A-Za-z0-9-]|\.[A-Za-z0-9-])"),
    "휴대전화 번호": re.compile(r"(?<!\d)01[016-9][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)"),
    "키·비밀번호·토큰": re.compile(
        r"(?i)(?:api[_-]?key|secret|password|passwd|token)\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{16,}"),
    "JWT": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "주민등록번호": re.compile(r"(?<!\d)\d{6}-\d{7}(?!\d)"),
    "홈 디렉터리 경로": re.compile(r"(?<![\w.~/-])/(?:Users|home)/[A-Za-z0-9._-]+"),
}


def sensitive_hits(text):
    """(종류, 줄 번호) 목록. 한 줄에 같은 종류는 한 번만 센다. 줄 순, 같은 줄은 SENSITIVE 순."""
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        out.extend((name, n) for name, pat in SENSITIVE.items() if pat.search(line))
    return out
