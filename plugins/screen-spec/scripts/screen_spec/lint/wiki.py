"""위키 lint 공통부: 위키 상태(WK-00 판정), 페이지 분류, 프론트매터, 링크 추출·해석, 민감 패턴.

설계 5.3 "페이지 분류"와 "링크 해석"이 정본이다. WK 규칙 모듈은 이 모듈의 함수로만 페이지를 읽고 링크를 푼다.
규칙 사이에 나눌 값은 ctx.memo("wk.*", ...)에 둔다.
"""
import os
import posixpath
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass

from .. import compat, fsutil, manifest, wikigen
from . import specdoc

STATE_ABSENT, STATE_UNINIT, STATE_READY = "absent", "uninit", "ready"
KINDS = ("generated", "template", "content", "report", "other")

# 이 플러그인이 만드는 생성 페이지(템플릿 폴더 밖). 생성 목록이 정본이라 손으로 적지 않는다
GENERATED = tuple(sorted(k for k in wikigen.generate(wikigen.WikiSettings()) if not k.startswith("wiki/templates/")))
LOG = "wiki/log.md"
INDEX = "wiki/index.md"
SOURCES_DIR = "wiki/sources/"
_TEMPLATE_DIRS = ("wiki/templates/", "wiki/templates.local/")
_CONTENT_DIRS = ("wiki/sources/", "wiki/concepts/", "wiki/entities/")
_CONTENT_PAGES = ("wiki/overview.md", "wiki/synthesis/open-questions.md")
_REPORT = re.compile(r"wiki/synthesis/lint-[^/]*\.md")


def nfc(s):
    return unicodedata.normalize("NFC", s)


_nfc = nfc


def manifest_paths(ctx):
    """더 새 플러그인이 쓴 목록 항목의 경로(NFC). 읽지 못하면 빈 집합.

    목록 형식이 더 새것이면 읽을 수 있는 경로 키 전부, 아니면 written_by_newer인 항목만 넣는다.
    현재 버전으로 적힌 모르는 항목은 손으로 더한 것일 수 있어 생성 페이지로 보지 않는다(WK-09가 경고한다).
    """
    def compute():
        try:
            man = manifest.load(ctx.root)
        except manifest.ManifestError:
            return frozenset()
        if man is None:
            return frozenset()
        if man.newer:
            return frozenset(man.files)
        version = compat.plugin_version()
        # 묘비 항목은 더 새 플러그인이 그 파일을 은퇴시킨 기록이다. 그 경로의 파일은 일반 페이지로 검사한다
        return frozenset(k for k, e in man.files.items()
                         if manifest.written_by_newer(e, version) and not manifest.is_tombstone(e))
    return ctx.memo("wk.manifest", "paths", compute)


def kind(rel, ctx=None):
    """설계 5.3 "페이지 분류". wiki/ 아래 .md가 아니면 None. 비교는 NFC로 한다.

    ctx를 주면 더 새 플러그인이 목록 파일에 적은 경로도 생성 페이지로 본다. 그 생성 파일을 일반 페이지로 검사하지 않기 위해서다.
    """
    rel = _nfc(rel)
    if not rel.startswith("wiki/") or not rel.endswith(".md"):
        return None
    if rel in GENERATED or (ctx is not None and not rel.startswith(_TEMPLATE_DIRS) and rel in manifest_paths(ctx)):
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


# wiki 설정 값이 있어야 도는 규칙. settings(ctx)가 None이면 건너뛴다. WK-14 메시지가 이 목록을 쓴다
SETTINGS_RULES = ("WK-04", "WK-09", "WK-10")


def config_usable(ctx):
    """설정 파일을 읽었고 config_version을 이 플러그인이 읽을 수 있는가. 아니면 SS-00이 내고, 설정이 필요한 WK 규칙은 건너뛴다."""
    def compute():
        if ctx.config is None:
            return False
        return not any(f.code == compat.CODE_VERSION for f in compat.config_findings(ctx.root))
    return ctx.memo("wk.settings", "usable", compute)


def _settings(ctx):
    """(설정 또는 None, WikiSettingsError 메시지 또는 None). 설정을 쓸 수 없으면(SS-00) (None, None)."""
    def compute():
        if not config_usable(ctx):
            return None, None
        try:
            return wikigen.settings_from_config(ctx.config), None
        except wikigen.WikiSettingsError as exc:
            return None, str(exc)
    return ctx.memo("wk.settings", "settings", compute)


def settings(ctx):
    """정규화한 wiki 설정. 설정을 읽지 못했거나 wiki 값 형식이 틀리면(WK-14) None."""
    return _settings(ctx)[0]


def settings_error(ctx):
    """wiki 설정 값 형식 오류 메시지(WK-14). 없거나 설정 파일을 읽지 못했으면 None."""
    return _settings(ctx)[1]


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
            text = ctx.read_wiki_text(rel)
        except fsutil.NotRegularFile as exc:
            return Page(rel, None, str(exc), None, None, 1)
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


_INLINE_OPEN = re.compile(r"(?<!\\)`+|<!--")   # 역슬래시로 이스케이프한 백틱은 인라인 코드를 열지 않는다
_WIKI_LINK = re.compile(r"!?\[\[([^\[\]\n]+?)\]\]")
# 경로는 `<…>` 안(공백 허용) 또는 공백·괄호 없는 글자열. 그룹 1이나 2에 잡힌다
_MD_LINK = re.compile(r"!?\[[^\[\]\n]*\]\(\s*(?:<([^<>\n]+)>|([^()\s<>]+))(?:\s+\"[^\"\n]*\")?\s*\)")
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


def _strip_line(line, in_comment):
    """한 줄에서 인라인 코드와 HTML 주석을 공백으로 바꾼다. (줄, 줄 끝에서 주석 안인지).

    왼쪽부터 먼저 시작한 것이 이긴다(CommonMark). 인라인 코드 안의 `<!--`는 주석이 아니고, 주석 안의 백틱은 코드가 아니다.
    닫히지 않은 백틱 열은 글자 그대로 둔다. 길이는 원문과 같다.
    """
    chars, i = list(line), 0
    while i < len(line):
        if in_comment:
            end = line.find("-->", i)
            stop = len(line) if end < 0 else end + 3
            chars[i:stop] = " " * (stop - i)
            i = stop
            in_comment = end < 0
            continue
        m = _INLINE_OPEN.search(line, i)
        if not m:
            break
        if m.group() == "<!--":
            i, in_comment = m.start(), True
            continue
        run = m.group()
        close = re.compile(r"(?<!`)" + run + r"(?!`)")
        c = close.search(line, m.end())
        if c is None:
            i = m.end()
            continue
        chars[m.start():c.end()] = " " * (c.end() - m.start())
        i = c.end()
    return "".join(chars), in_comment


_QUOTE = re.compile(r" {0,3}>[ \t]?")
_LIST_ITEM = re.compile(r" {0,3}(?:[-+*]|\d{1,9}[.)])(?:[ \t]|$)")
_HEADING_LINE = re.compile(r" {0,3}#{1,6}(?:[ \t]|$)")


def _indent(line):
    """앞 공백 칸 수. 탭은 다음 4의 배수 칸까지로 센다."""
    n = 0
    for ch in line:
        if ch == " ":
            n += 1
        elif ch == "\t":
            n += 4 - n % 4
        else:
            break
    return n


def _unquote(line):
    """인용 표시(`>`)를 모두 뗀 나머지. 인용 줄이 아니면 None."""
    m = _QUOTE.match(line)
    if not m:
        return None
    while m:
        line = line[m.end():]
        m = _QUOTE.match(line)
    return line


class _IndentedCode:
    """들여쓴 코드 블록 상태(CommonMark). 빈 줄 뒤에 4칸 이상 들여쓴 줄부터 시작한다.

    목록 안에서는 4칸 들여쓰기가 하위 항목이나 이어지는 내용이라 코드로 보지 않는다. 목록인지 모르면 코드가 아닌 쪽으로
    본다. 코드로 잘못 보면 실제 링크를 놓치고, 코드가 아닌 쪽으로 잘못 보면 이전 동작(링크로 셈)과 같기 때문이다.
    """

    def __init__(self):
        self.prev_blank = True   # 문서 시작은 빈 줄 뒤와 같다
        self.in_code = False
        self.in_list = False

    def step(self, line):
        """이 줄이 들여쓴 코드 블록 안이면 True."""
        if not line.strip():
            self.prev_blank = True
            return False
        indented = _indent(line) >= 4
        if indented and not self.in_list and (self.in_code or self.prev_blank):
            self.in_code, self.prev_blank = True, False
            return True
        self.in_code = False
        if not indented:
            if _LIST_ITEM.match(line):
                self.in_list = True
            elif self.prev_blank or _HEADING_LINE.match(line):
                self.in_list = False
        self.prev_blank = False
        return False

    def other_block(self):
        """펜스·주석처럼 이 상태가 보지 않는 줄. 그 뒤 줄은 빈 줄 뒤가 아니다."""
        self.in_code, self.prev_blank = False, False


def _front_end(lines):
    """프론트매터가 있으면 닫는 `---` 줄의 위치, 없으면 -1. 프론트매터 안에는 들여쓴 코드와 인용 펜스가 없다."""
    if not lines or lines[0].rstrip("\r") != "---":
        return -1
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r") in ("---", "..."):
            return i
    return -1


def visible_lines(text):
    """HTML 주석, 코드 펜스, 들여쓴 코드 블록, 인라인 코드를 지운 줄들. 줄 수와 순서는 원문과 같다.

    한 줄씩 본다. 주석 밖에서는 코드 펜스를 먼저 본다(펜스 안의 `<!--`는 주석이 아니다). 주석 안에서는 펜스를 보지 않는다.
    인용(`> `) 안의 펜스는 인용 표시를 뗀 나머지로 따로 본다. 인용이 끝나면 그 펜스도 닫힌다.
    """
    out, fence, quote_fence, indented, in_comment = [], specdoc._Fence(), specdoc._Fence(), _IndentedCode(), False
    lines = text.split("\n")
    front_end = _front_end(lines)
    for i, line in enumerate(lines):
        if line.endswith("\r"):
            line = line[:-1]
        if i <= front_end:
            line, in_comment = _strip_line(line, in_comment)
            out.append(line)
            continue
        if not in_comment:
            if fence.step(line):
                indented.other_block()
                out.append("")
                continue
            inner = _unquote(line)
            if inner is None:
                quote_fence = specdoc._Fence()
            elif quote_fence.step(inner):
                indented.other_block()
                out.append("")
                continue
            if indented.step(line):
                out.append("")
                continue
        else:
            indented.other_block()
        line, in_comment = _strip_line(line, in_comment)
        out.append(line)
    return out


def _target(raw):
    r"""`대상|별칭`, `대상#절`에서 대상만. 표 안에서 쓰는 이스케이프 `대상\|별칭`의 `\`도 뗀다."""
    return _nfc(raw.split("|", 1)[0].rstrip("\\").split("#", 1)[0].rstrip("\\").strip())


def links(text):
    """위키 링크와 마크다운 링크. 주석·코드 펜스(``` ~~~)·인라인 코드 안은 링크가 아니다.

    마크다운 링크 중 스킴이 있거나(`https:` 등) `#`으로 시작하는 것은 뺀다. 대상이 빈 위키 링크(`[[#절]]`)도 뺀다.
    """
    out = []
    for n, line in enumerate(visible_lines(text), 1):
        found = []
        for m in _WIKI_LINK.finditer(line):
            target = _target(m.group(1))
            if target:
                found.append((m.start(), Link(target, n, "wiki")))
        for m in _MD_LINK.finditer(line):
            target = m.group(1) or m.group(2)
            if not target.startswith("#") and not _SCHEME.match(target):
                found.append((m.start(), Link(target, n, "md")))
        out.extend(link for _, link in sorted(found, key=lambda x: x[0]))
    return out


def root_path(target):
    """위키 링크 대상의 앞 `./`·`/`를 뗀다. `[[/docs/a]]`, `[[./docs/a]]`도 저장소 루트 기준 `docs/a`로 본다."""
    while True:
        if target.startswith("./"):
            target = target[2:]
        elif target.startswith("/"):
            target = target[1:]
        else:
            return target


def md_target(rel, target):
    """마크다운 링크 경로를 저장소 루트 기준 posix 경로(NFC)로 푼다(설계 5.3 "마크다운 링크").

    상대 경로는 페이지(rel)의 폴더 기준이고, `/`로 시작하면 루트 기준이다. `#절`·`?질의`는 떼고 `%XX`는 푼다.
    루트 밖으로 나가거나 비면 None. 존재 여부는 보지 않는다.
    """
    path = urllib.parse.unquote(re.split(r"[#?]", target, 1)[0])
    if not path:
        return None
    if path.startswith("/"):
        joined = path.lstrip("/")
    else:
        joined = posixpath.join(posixpath.dirname(_nfc(rel)), path)
    norm = posixpath.normpath(joined)
    if norm in (".", "") or norm == ".." or norm.startswith("../"):
        return None
    return _nfc(norm)


def _stem_tables(ctx):
    """(위키 페이지 stem 표, raw/ 안 .md stem 표). 값은 그 stem을 가진 경로 목록(검사 대상 파일 순).

    위키 표는 생성 페이지와 템플릿을 뺀다. 링크 해석(resolve)과 WK-11이 같은 표를 쓴다.
    """
    wiki_stems, raw_stems = {}, {}
    for rel in ctx.files:
        nrel = _nfc(rel)
        name = nrel.rsplit("/", 1)[-1]
        if kind(rel, ctx) not in (None, "generated", "template"):
            wiki_stems.setdefault(name[:-len(".md")], []).append(rel)
        if nrel.startswith("raw/") and name.endswith(".md"):
            raw_stems.setdefault(name[:-len(".md")], []).append(rel)
    return wiki_stems, raw_stems


def wiki_stems(ctx):
    """위키 페이지 stem(NFC) → 경로 목록. 생성 페이지·템플릿 제외."""
    return ctx.memo("wk.stems", "tables", lambda: _stem_tables(ctx))[0]


def raw_md_stems(ctx):
    """raw/ 안(모든 하위 폴더) .md stem(NFC) → 경로 목록."""
    return ctx.memo("wk.stems", "tables", lambda: _stem_tables(ctx))[1]


def _files_index(ctx):
    """(NFC 경로 → 경로, raw/ 안 파일명 → 첫 경로)."""
    files, raw_names = {}, {}
    for rel in ctx.files:
        nrel = _nfc(rel)
        files.setdefault(nrel, rel)
        if nrel.startswith("raw/"):
            raw_names.setdefault(nrel.rsplit("/", 1)[-1], rel)
    return files, raw_names


def raw_names(ctx):
    """raw/ 안(모든 하위 폴더) 파일명(NFC, 확장자 포함) → 첫 경로."""
    return ctx.memo("wk.links", "files", lambda: _files_index(ctx))[1]


def resolve(ctx, target):
    """설계 5.3 "링크 해석". 찾으면 루트 기준 경로, 못 찾으면 None.

    impl_paths 접두사로 시작하면 저장소 루트 기준 `대상`이나 `대상.md`만 본다. 그 밖에는 마지막 `/` 뒤 조각에서
    끝의 `.md`를 뗀 이름으로 ① 위키 페이지 stem(생성 페이지·템플릿 제외) ② raw/ 안 파일명(확장자 포함)
    ③ raw/ 안 .md stem 순으로 찾는다. ④ raw/assets/ 안 파일명은 ②에 들어 있다.
    """
    files, raw_names = ctx.memo("wk.links", "files", lambda: _files_index(ctx))
    target = _nfc(target)
    s = settings(ctx)
    path = root_path(target)
    if s is not None and path.startswith(tuple(s.impl_paths)):
        for cand in (path, path + ".md"):
            if cand in files:
                return files[cand]
        return None
    name = target.rsplit("/", 1)[-1]
    if name.endswith(".md"):
        name = name[:-len(".md")]
    for found in (wiki_stems(ctx).get(name), raw_names.get(name), raw_md_stems(ctx).get(name)):
        if found:
            return found if isinstance(found, str) else found[0]
    return None


# 민감 패턴(종류 이름 → 정규식). 설계 5.3 WK-01의 범주를 덮고, 오탐 예시는 위반 없음 사례로 고정한다.
# 이메일: 도메인 마지막 조각이 이미지·문서 확장자면 파일명(`logo@2x.png`)으로 본다(계획 결정 11).
# 키·비밀번호·토큰: 값이 snake·kebab 식별자나 대문자 상수면 변수 이름으로 본다(`token: access_token_value`).
# 홈 디렉터리: `{`·`:`로 시작하는 조각은 라우트 자리표시자다. `/home/<이름>`은 그 아래 경로가 더 있어야 한다(`/home/feed` 라우트).
_PATH_PART = r"[^/\s<>`'\"()\[\]]"
# 식별자 조각은 낱말 같아야 한다: 글자 뒤 숫자 세 자리까지, 또는 숫자 세 자리까지. 글자·숫자가 섞인 긴 조각이나
# 16진 묶음(`3ax6…`, `4bad`, `123456789012`, `abcdefghijklmnop1234`)은 비밀 값으로 본다
_IDENTIFIER = (r"(?:[A-Za-z][a-z]*(?:[_-](?:[a-z]+[0-9]{0,3}|[0-9]{1,3}))+"
               r"|[A-Z]+(?:_(?:[A-Z]+[0-9]{0,3}|[0-9]{1,3}))+)(?![A-Za-z0-9_\-])")
SENSITIVE = {
    "이메일": re.compile(
        r"(?<![\w.+-])[\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
        r"\.(?!(?i:png|jpe?g|gif|svg|webp|pdf|md|ya?ml)(?![A-Za-z0-9-]))[A-Za-z]{2,}"
        r"(?![A-Za-z0-9-]|\.[A-Za-z0-9-])"),
    "휴대전화 번호": re.compile(
        r"(?<!\d)(?:01[016-9](?:[-\s.]\d{3,4}[-\s.]?|\d{3,4}[-\s.])\d{4}|010\d{8})(?!\d)"
        r"|(?<![\w+])\+82[-\s]?10[-\s.]?\d{4}[-\s.]?\d{4}(?!\d)"),
    "키·비밀번호·토큰": re.compile(
        r"(?:(?i:api[_-]?key|secret|password|passwd|(?<![A-Za-z])pwd?|token)|비밀번호|암호|토큰"
        r")\s*[:=]\s*[\"']?(?!" + _IDENTIFIER + r")[A-Za-z0-9_\-]{16,}"),
    "JWT": re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "주민등록번호": re.compile(r"(?<!\d)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])-[1-8]\d{6}(?!\d)"),
    "홈 디렉터리 경로": re.compile(
        r"(?:(?<=file://)|(?<![\w.~/-]))/(?:Users/(?![{:])" + _PATH_PART + r"+|home/(?![{:])" + _PATH_PART +
        r"+/" + _PATH_PART + r")"),
}


def sensitive_hits(text):
    """(종류, 줄 번호) 목록. 한 줄에 같은 종류는 한 번만 센다. 줄 순, 같은 줄은 SENSITIVE 순."""
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        out.extend((name, n) for name, pat in SENSITIVE.items() if pat.search(line))
    return out
