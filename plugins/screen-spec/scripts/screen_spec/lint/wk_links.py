"""WK-03(깨진 링크), WK-04(의존 방향), WK-05(고아), WK-07(출처 추적) (설계 5.3).

링크 추출과 해석은 lint/wiki.py의 links·resolve·md_target만 쓴다. 위키 상태가 READY가 아니면 아무것도 내지 않는다.
WK-04는 wiki 설정이 필요하다. 설정 파일을 읽지 못했거나(SS-00) wiki 값 형식이 틀리면(WK-14) 돌지 않는다.
위반은 링크마다 한 줄이고, 메시지에 줄 번호와 대상을 적는다.
"""
from .. import compat
from . import core, wiki
from .core import Issue

_ORPHAN_DIRS = ("wiki/sources/", "wiki/concepts/", "wiki/entities/")
_TRACE_DIRS = ("wiki/concepts/", "wiki/entities/")
_OQ = "wiki/synthesis/open-questions.md"


def check(ctx):
    if wiki.state(ctx) != wiki.STATE_READY:
        return []
    out = []
    s = wiki.settings(ctx)
    for rel in wiki.pages(ctx):
        out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _broken(ctx, rel)))
        if s is not None and s.impl_paths:
            out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _direction(ctx, rel, s.impl_paths)))
        out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _trace(ctx, rel)))
    out.extend(core.guarded(ctx, __name__, "wiki/", lambda: _orphans(ctx)))
    return out


def _wiki_links(ctx, rel):
    """(Link, 해석한 경로 또는 None) 목록. 페이지를 읽지 못하면 None."""
    def compute():
        p = wiki.page(ctx, rel)
        if p.text is None:
            return None
        return [(link, wiki.resolve(ctx, link.target)) for link in wiki.links(p.text) if link.kind == "wiki"]
    return ctx.memo("wk.resolved", rel, compute)


def _broken_level(ctx, rel):
    """WK-03 수준. log.md·보고서·생성 페이지·템플릿은 검사하지 않는다(None)."""
    k = wiki.kind(rel, ctx)
    if k == "content" or wiki.nfc(rel) == wiki.INDEX:
        return compat.ERROR
    if k == "other" and wiki.nfc(rel) != wiki.LOG:
        return compat.WARNING
    return None


def _broken(ctx, rel):
    level = _broken_level(ctx, rel)
    if level is None:
        return
    resolved = _wiki_links(ctx, rel)
    if resolved is None:
        yield Issue("WK-03", level, rel, f"링크를 검사하지 못했다: {wiki.page(ctx, rel).error}")
        return
    for link, found in resolved:
        if found is None:
            yield Issue("WK-03", level, rel,
                        f"{link.line}행 링크 [[{link.target}]]의 대상을 찾지 못했다. 이름을 고치거나 페이지를 만든다")


def _direction_level(ctx, rel):
    """WK-04 수준. 콘텐츠 페이지는 오류, index.md는 허용(None), 그 밖의 위키 페이지는 참고. 생성 페이지·템플릿은 None."""
    k = wiki.kind(rel, ctx)
    if k in ("generated", "template") or wiki.nfc(rel) == wiki.INDEX:
        return None
    return compat.ERROR if k == "content" else compat.NOTE


def _direction(ctx, rel, impl_paths):
    level = _direction_level(ctx, rel)
    if level is None:
        return
    p = wiki.page(ctx, rel)
    if p.text is None:
        if level == compat.ERROR:
            yield Issue("WK-04", level, rel, f"링크를 검사하지 못했다: {p.error}")
        return
    prefixes = tuple(impl_paths)
    for link in wiki.links(p.text):
        path = wiki.root_path(link.target) if link.kind == "wiki" else wiki.md_target(rel, link.target)
        if path is None or not path.startswith(prefixes):
            continue
        shown = f"[[{link.target}]]" if link.kind == "wiki" else f"({link.target})"
        if level == compat.ERROR:
            msg = (f"{link.line}행 링크 {shown}가 구현 문서 경로(impl_paths) 아래를 가리킨다. "
                   "위키 콘텐츠는 구현 문서에 기대지 않는다. 링크는 index.md에 둔다")
        else:
            msg = f"{link.line}행 링크 {shown}가 구현 문서 경로(impl_paths) 아래를 가리킨다"
        yield Issue("WK-04", level, rel, msg)


def _trace(ctx, rel):
    if not wiki.nfc(rel).startswith(_TRACE_DIRS):
        return
    p = wiki.page(ctx, rel)
    if p.text is None or p.frontmatter is None or not isinstance(p.frontmatter.get("sources"), list):
        return  # WK-02가 읽기 오류와 프론트매터 오류를 낸다
    listed = {wiki.nfc(x) for x in p.frontmatter["sources"] if isinstance(x, str)}
    for link, found in _wiki_links(ctx, rel) or []:
        if link.line < p.body_start or found is None or wiki.kind(found, ctx) != "content":
            continue
        nfound = wiki.nfc(found)
        if not nfound.startswith(wiki.SOURCES_DIR):
            continue
        name = nfound.rsplit("/", 1)[-1]
        if name not in listed:
            yield Issue("WK-07", compat.ERROR, rel,
                        f"{link.line}행 링크 [[{link.target}]]의 원본 파일명 {name}이 프론트매터 sources에 없다")


def _orphan_target(ctx, rel):
    nrel = wiki.nfc(rel)
    if wiki.kind(rel, ctx) == "generated":
        return False
    if nrel.startswith(_ORPHAN_DIRS):
        return True
    return nrel.startswith("wiki/synthesis/") and wiki.kind(rel, ctx) == "other" and nrel != _OQ


def _counts_inbound(ctx, rel):
    """인바운드를 세는 출발 페이지: log.md, 보고서, 생성 페이지, 템플릿을 뺀 위키 페이지."""
    return wiki.kind(rel, ctx) in ("content", "other") and wiki.nfc(rel) != wiki.LOG


def _orphans(ctx):
    inbound = {}
    for src in wiki.pages(ctx):
        if not _counts_inbound(ctx, src):
            continue
        for _, found in _wiki_links(ctx, src) or []:
            if found is not None and found != src:
                inbound.setdefault(found, set()).add(src)
    for rel in wiki.pages(ctx):
        if not _orphan_target(ctx, rel):
            continue
        n = len(inbound.get(rel, ()))
        if n == 0:
            yield Issue("WK-05", compat.ERROR, rel,
                        "이 페이지를 링크하는 위키 페이지가 없다(log.md·보고서 제외). index.md나 관련 페이지에서 링크한다")
        elif n == 1:
            only = next(iter(inbound[rel]))
            yield Issue("WK-05", compat.NOTE, rel, f"이 페이지를 링크하는 위키 페이지가 하나뿐이다({only}). 약연결")
