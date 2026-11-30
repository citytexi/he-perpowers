"""WK-06(raw↔sources), WK-08(판본 상태) (설계 5.3).

WK-06은 stem으로 raw/ 안 `.md`(raw/assets/ 제외)와 `wiki/sources/` 페이지를 짝짓는다. 화면 모델은 sources 페이지를 요구하지 않는다.
WK-08은 설계 5.3 "WK-08 상세"의 판본 상태 검사를 모두 하고, 화면 기획 판본(설정 apps의 화면 폴더)에 검사를 더한다.
위키 상태가 READY가 아니면 아무것도 내지 않는다. 프론트매터 형식 오류는 WK-02가 낸다.
"""
from .. import compat
from . import core, screens, wiki
from .core import Issue

_ASSETS = "raw/assets/"
_SOURCE_EXTS = (".md", ".screen.yaml")
VALID = ("current", "superseded", "partial")
_REPLACED = ("superseded", "partial")
CURRENT_TOKEN = "**현행 정본**"
SUPERSEDED_TOKEN = "🔁"
# status → (현행 토큰이 있어야 하는가, 대체 토큰이 있어야 하는가). wiki-conventions §2 "index.md 투영 표기"
INDEX_TOKENS = {"current": (True, False), "superseded": (False, True), "partial": (True, True)}


def check(ctx):
    if wiki.state(ctx) != wiki.STATE_READY:
        return []
    out = list(core.guarded(ctx, __name__, wiki.SOURCES_DIR, lambda: _nested(ctx)))
    out.extend(core.guarded(ctx, __name__, "raw/", lambda: _raw_side(ctx)))
    for rel in _source_pages(ctx):
        out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _source_side(ctx, rel)))
    out.extend(core.guarded(ctx, __name__, wiki.SOURCES_DIR, lambda: _status(ctx)))
    return out


def _in_sources(rel):
    """(wiki/sources/ 아래인가, 바로 아래인가)."""
    nrel = wiki.nfc(rel)
    if not nrel.startswith(wiki.SOURCES_DIR):
        return False, False
    return True, "/" not in nrel[len(wiki.SOURCES_DIR):]


def _source_pages(ctx):
    """sources 페이지: wiki/sources/ 바로 아래 페이지. 하위 폴더 페이지는 짝짓지 않는다(_nested가 알린다)."""
    return ctx.memo("wk.sources", "pages", lambda: [rel for rel in wiki.pages(ctx) if _in_sources(rel)[1]])


def _nested(ctx):
    for rel in wiki.pages(ctx):
        inside, direct = _in_sources(rel)
        if inside and not direct:
            yield Issue("WK-06", compat.ERROR, rel,
                        f"sources 페이지는 {wiki.SOURCES_DIR} 바로 아래에 둔다. 하위 폴더 페이지는 원본과 짝짓지 않는다")


def _stem(rel):
    return wiki.nfc(rel).rsplit("/", 1)[-1][:-len(".md")]


def _raw_md(ctx, stem):
    """그 stem의 raw/ 안 `.md` 경로(raw/assets/ 제외)."""
    return [r for r in wiki.raw_md_stems(ctx).get(stem, []) if not wiki.nfc(r).startswith(_ASSETS)]


# --- WK-06 ---

def _raw_side(ctx):
    have = {_stem(rel) for rel in _source_pages(ctx)}
    for stem in wiki.raw_md_stems(ctx):
        for rel in _raw_md(ctx, stem):
            if stem not in have:
                yield Issue("WK-06", compat.ERROR, rel,
                            f"sources 페이지 {wiki.SOURCES_DIR}{stem}.md가 없다. 원본마다 sources 페이지를 만든다")


def _source_side(ctx, rel):
    stem = _stem(rel)
    own = f"{stem}.md"
    has_raw = bool(_raw_md(ctx, stem))
    if not has_raw:
        yield Issue("WK-06", compat.ERROR, rel,
                    f"같은 stem의 raw 원본({own})이 raw/ 안에 없다. 원본을 두거나 페이지 이름을 원본에 맞춘다")
    p = wiki.page(ctx, rel)
    if p.frontmatter is None or not isinstance(p.frontmatter.get("sources"), list):
        return  # WK-02가 읽기 오류와 프론트매터 오류를 낸다
    names = set()
    raw_names = wiki.raw_names(ctx)
    for entry in p.frontmatter["sources"]:
        if not isinstance(entry, str):
            yield Issue("WK-06", compat.ERROR, rel, f"sources 원소가 파일명 문자열이 아니다: {entry!r}")
            continue
        name = wiki.nfc(entry)
        names.add(name)
        if "/" in name:
            yield Issue("WK-06", compat.ERROR, rel, f"sources 원소에 경로가 있다: {name}. raw/ 안 파일명만 적는다")
        elif not name.endswith(_SOURCE_EXTS):
            yield Issue("WK-06", compat.ERROR, rel, f"sources 원소가 .md나 .screen.yaml 파일명이 아니다: {name}")
        elif name not in raw_names and not (name == own and not has_raw):
            yield Issue("WK-06", compat.ERROR, rel, f"sources 원소의 파일이 raw/ 안에 없다: {name}")
    if has_raw and own not in names:
        yield Issue("WK-06", compat.ERROR, rel, f"프론트매터 sources에 자기 원본 파일명이 없다: {own}")


# --- WK-08 ---

def _refs(fm, key):
    """(stem 목록(NFC), 형식 오류 메시지 또는 None). 키가 없거나 null이면 빈 목록."""
    value = fm.get(key)
    if value is None:
        return [], None
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        return [], f"{key}가 stem 문자열 목록이 아니다"
    return [wiki.nfc(x) for x in value], None


def _read(ctx):
    """stem → 판본 정보. stem이 겹치면(WK-11) 검사 대상 파일 순으로 첫 페이지만 본다."""
    out = {}
    for rel in _source_pages(ctx):
        stem = _stem(rel)
        if stem in out:
            continue
        fm = wiki.page(ctx, rel).frontmatter
        info = {"rel": rel, "readable": fm is not None, "errors": [], "malformed": set()}
        fm = fm or {}
        status = fm.get("status")
        info["status"] = status if isinstance(status, str) and status in VALID else None
        info["raw_status"] = status
        info["scope"] = fm.get("scope")
        for key in ("superseded_by", "supersedes"):
            info[key], err = _refs(fm, key)
            if err:
                info["errors"].append(err)
                info["malformed"].add(key)
        out[stem] = info
    return out


def load(ctx):
    """판본 상태 읽기(공개). 한 실행에서 한 번만 읽는다."""
    return ctx.memo("wk.sources", "load", lambda: _read(ctx))


def _status(ctx):
    pages = load(ctx)
    for stem in sorted(pages):
        yield from _fields(stem, pages[stem], pages)
    for stem in sorted(pages):
        yield from _chain(stem, pages)
    for stem in sorted(pages):
        yield from _reverse(stem, pages)
    yield from _index(ctx, pages)
    yield from _screens(ctx, pages)


def _fields(stem, info, pages):
    rel, raw, st = info["rel"], info["raw_status"], info["status"]
    if raw is None:
        why = "프론트매터를 읽을 수 없어 status를 알 수 없다" if not info["readable"] else "status가 없다"
        yield Issue("WK-08", compat.ERROR, rel, f"{why}. 판정할 수 없으므로 현행 근거가 아니다(인용 금지)")
    elif st is None:
        yield Issue("WK-08", compat.ERROR, rel, f"status 값이 current·superseded·partial이 아니다: {raw!r}")
    for err in info["errors"]:
        yield Issue("WK-08", compat.ERROR, rel, err)
    if st in _REPLACED and not info["superseded_by"] and "superseded_by" not in info["malformed"]:
        yield Issue("WK-08", compat.ERROR, rel, f"{st}인데 superseded_by가 없다. 바로 다음 판본 stem을 적는다")
    if st == "partial" and not info["scope"]:
        yield Issue("WK-08", compat.ERROR, rel, "partial인데 scope가 없다. 아직 유효한 범위를 적는다")
    if st == "current" and info["superseded_by"]:
        yield Issue("WK-08", compat.ERROR, rel, "current인데 superseded_by가 있다")
    for key in ("superseded_by", "supersedes"):
        for target in info[key]:
            if target not in pages:
                yield Issue("WK-08", compat.ERROR, rel, f"{key}의 대상 sources 페이지가 없다: {target}")


def _chain(start, pages):
    """superseded_by 첫 원소를 따라간다. current에서 끝나지 않거나 사이클이면 시작 페이지에 한 줄.

    연결이 끊기면(superseded_by 없음, 대상 없음) 그 페이지의 줄이 이미 있으므로 체인 줄은 내지 않는다.
    """
    if pages[start]["status"] not in _REPLACED:
        return
    seen, cur = [start], start
    while pages[cur]["status"] in _REPLACED:
        nxt = pages[cur]["superseded_by"]
        if not nxt:
            return
        cur = nxt[0]
        if cur in seen:
            yield Issue("WK-08", compat.ERROR, pages[start]["rel"],
                        f"superseded_by 사이클: {' → '.join(seen + [cur])}")
            return
        seen.append(cur)
        if cur not in pages:
            return
    if pages[cur]["status"] != "current":
        yield Issue("WK-08", compat.ERROR, pages[start]["rel"],
                    f"superseded_by 체인이 current에서 끝나지 않는다: {' → '.join(seen)}")


def _reverse(stem, pages):
    info = pages[stem]
    for target in info["supersedes"]:
        if target in pages and stem not in pages[target]["superseded_by"]:
            yield Issue("WK-08", compat.ERROR, info["rel"],
                        f"supersedes 대상 {target}의 superseded_by에 이 페이지({stem})가 없다")
    for target in info["superseded_by"]:
        if target in pages and stem not in pages[target]["supersedes"]:
            yield Issue("WK-08", compat.WARNING, info["rel"],
                        f"superseded_by 대상 {target}의 supersedes에 이 페이지({stem})가 없다")


def _index(ctx, pages):
    rel = next((r for r in wiki.pages(ctx) if wiki.nfc(r) == wiki.INDEX), None)
    if rel is not None and wiki.page(ctx, rel).text is None:
        if pages:
            yield Issue("WK-08", compat.ERROR, rel,
                        f"index 투영을 검사하지 못했다: {wiki.page(ctx, rel).error}")
        return
    text = wiki.page(ctx, rel).text if rel is not None else None
    # 링크 추출과 같이 코드 펜스·주석·인라인 코드 안의 줄은 index 줄이 아니다
    lines = [wiki.nfc(line) for line in wiki.visible_lines(text or "")]
    path = rel or wiki.INDEX
    for stem in sorted(pages):
        head = f"- [[{stem}]]"
        line = next((ln for ln in lines if ln.startswith(head)), None)
        if line is None:
            yield Issue("WK-08", compat.ERROR, path, f"{head}으로 시작하는 줄이 없다. sources 페이지마다 한 줄을 둔다")
            continue
        st = pages[stem]["status"]
        if st is None:
            continue  # status 오류는 그 페이지에 이미 있다
        got = (CURRENT_TOKEN in line, SUPERSEDED_TOKEN in line)
        if got != INDEX_TOKENS[st]:
            want = {"current": f"{CURRENT_TOKEN}만", "superseded": f"{SUPERSEDED_TOKEN}만",
                    "partial": f"{CURRENT_TOKEN}과 {SUPERSEDED_TOKEN} 모두"}[st]
            yield Issue("WK-08", compat.ERROR, path, f"[[{stem}]] 줄의 표기가 status({st})와 맞지 않는다. {want} 쓴다")


def _screens(ctx, pages):
    """화면 기획 판본: 화면 폴더마다 기획 문서 버전 순으로 본다. sources 페이지가 없는 버전은 건너뛴다(WK-06 소관)."""
    for sf in screens.scan(ctx):
        docs = [(v, _stem(sf.versions[v]["md"])) for v in sf.sorted_versions() if "md" in sf.versions[v]]
        listed = [(v, stem) for v, stem in docs if stem in pages]
        if not listed:
            continue
        for v, stem in listed:
            info = pages[stem]
            if info["status"] == "partial":
                yield Issue("WK-08", compat.ERROR, info["rel"],
                            "화면 기획 판본은 partial을 쓰지 않는다. 새 버전은 전체를 대체한다(current·superseded만)")
            if info["status"] == "superseded" and info["superseded_by"]:
                later = [s for x, s in docs if x > v]
                want = later[0] if later else None
                if info["superseded_by"] != [want]:
                    hint = f"[{want}]" if want else "같은 화면 폴더의 다음 버전(없음)"
                    yield Issue("WK-08", compat.ERROR, info["rel"],
                                f"superseded_by는 바로 다음 버전 stem 하나여야 한다: {hint}")
        largest = listed[-1][1]
        currents = [stem for _, stem in listed if pages[stem]["status"] == "current"]
        if not currents:
            yield Issue("WK-08", compat.ERROR, pages[largest]["rel"],
                        f"화면 {sf.screen_id}에 current 판본이 없다. 가장 큰 버전이 current다")
        for stem in currents:
            if stem != largest:
                yield Issue("WK-08", compat.ERROR, pages[stem]["rel"],
                            f"화면 {sf.screen_id}의 current는 가장 큰 버전({largest})이어야 한다")
