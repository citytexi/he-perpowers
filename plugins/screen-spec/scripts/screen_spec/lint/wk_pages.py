"""WK-00(위키 미초기화), WK-01(민감 패턴), WK-02(프론트매터), WK-11(stem 고유성),
WK-12(없앤 설정 키), WK-14(wiki 설정 값 형식) (설계 5.3).

위키 상태가 ABSENT면 아무것도 내지 않는다. UNINIT이면 WK-00과 WK-01만 낸다.
설정이 필요한 WK-12·WK-14는 설정 파일을 읽지 못하거나 config_version을 모르면(SS-00) 건너뛴다.
"""
import datetime
import re
import unicodedata

from .. import compat, manifest, wikigen
from . import core, wiki
from .core import Issue

_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_NEEDS_SOURCES = ("wiki/sources/", "wiki/concepts/", "wiki/entities/")


def check(ctx):
    st = wiki.state(ctx)
    if st == wiki.STATE_ABSENT:
        return []
    out = []
    if st == wiki.STATE_UNINIT:
        out.append(Issue("WK-00", compat.WARNING, "wiki/",
                         f"위키 목록 파일({manifest.MANIFEST})이 없어 WK-01 말고는 검사하지 않았다. "
                         "`screen-spec init`이나 `screen-spec sync`를 실행한다. 손으로 만든 conventions.md·CLAUDE.md·"
                         "templates/가 있으면 install.md \"직접 운영하던 위키에서 옮기기\"를 따른다"))
    for rel in wiki.pages(ctx):
        out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _sensitive(ctx, rel)))
    if st != wiki.STATE_READY:
        return out
    for rel in wiki.pages(ctx):
        out.extend(core.guarded(ctx, __name__, rel, lambda rel=rel: _frontmatter(ctx, rel)))
    out.extend(core.guarded(ctx, __name__, "wiki/", lambda: _stems(ctx)))
    if wiki.config_usable(ctx):
        out.extend(core.guarded(ctx, __name__, compat.CONFIG_FILE, lambda: _config(ctx)))
    return out


def _sensitive(ctx, rel):
    p = wiki.page(ctx, rel)
    if p.text is None:
        yield Issue("WK-01", compat.ERROR, rel, f"민감 패턴을 검사하지 못했다: {p.error}")
        return
    private = unicodedata.normalize("NFC", rel).startswith(wikigen.PRIVATE_DIR)
    for name, line in wiki.sensitive_hits(p.text):
        if private:
            # 이미 비공개 폴더 안인데 검사 대상이면 git이 추적하거나 무시하지 않는 것이다
            fix = "비공개 폴더 안이지만 git에 올라갈 수 있다. `git rm --cached`로 추적을 끊고 .gitignore를 확인한다"
        else:
            fix = "지우거나 가리거나 personal-private로 옮긴다"
        yield Issue("WK-01", compat.ERROR, rel, f"{line}행에 민감 정보로 보이는 값({name})이 있다. {fix}")


def _frontmatter(ctx, rel):
    k = wiki.kind(rel, ctx)
    nrel = unicodedata.normalize("NFC", rel)
    if k in ("generated", "template") or nrel == wiki.LOG:
        return
    p = wiki.page(ctx, rel)
    if p.text is None:
        yield Issue("WK-02", compat.ERROR, rel, f"프론트매터를 검사하지 못했다: {p.error}")
        return
    fm = p.frontmatter
    if fm is None:
        yield Issue("WK-02", compat.ERROR, rel, f"프론트매터를 읽을 수 없다: {p.fm_error}")
        return
    bad = core.non_nfc(fm)
    if bad is not None:
        # stem·파일명 비교는 NFC로 한다. NFD 값은 같은 글자여도 다른 값으로 남는다
        yield Issue("WK-02", compat.ERROR, rel, f"프론트매터에 NFC가 아닌 값이 있다: {bad}. NFC로 다시 쓴다")
    tags = fm.get("tags")
    if not isinstance(tags, list) or not tags:
        yield Issue("WK-02", compat.ERROR, rel, "tags가 없거나 비지 않은 목록이 아니다")
    if not _valid_date(fm.get("updated")):
        yield Issue("WK-02", compat.ERROR, rel, "updated가 없거나 YYYY-MM-DD 날짜가 아니다")
    if nrel.startswith(_NEEDS_SOURCES) and not isinstance(fm.get("sources"), list):
        yield Issue("WK-02", compat.ERROR, rel, "sources가 없거나 목록이 아니다")


def _valid_date(value):
    # 따옴표 없는 날짜는 YAML이 date로 읽는다. 시각이 붙은 datetime은 받지 않는다
    if isinstance(value, datetime.date):
        return not isinstance(value, datetime.datetime)
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _stems(ctx):
    for label, table in (("raw/ 안 .md", wiki.raw_md_stems(ctx)), ("위키 페이지", wiki.wiki_stems(ctx))):
        for stem, rels in sorted(table.items()):
            if len(rels) < 2:
                continue
            for rel in rels:
                others = ", ".join(r for r in rels if r != rel)
                yield Issue("WK-11", compat.ERROR, rel,
                            f"{label} stem '{stem}'이 겹친다({others}). 링크와 sources 짝짓기가 stem 기준이라 이름을 바꾼다")


def _config(ctx):
    # config_findings는 config_version·apps 오류가 있으면 일찍 끝나므로 없앤 키는 설정 값에서 직접 본다
    for (section, key), new in sorted(compat.LEGACY_KEYS.items()):
        if isinstance(ctx.config.get(section), dict) and key in ctx.config[section]:
            yield Issue("WK-12", compat.WARNING, compat.CONFIG_FILE,
                        f"{section}.{key}는 없어진 키다. {new}로 옮긴다. 옛 값이 true였으면 두 키를 확인한다")
    err = wiki.settings_error(ctx)
    if err is not None:
        yield Issue("WK-14", compat.ERROR, compat.CONFIG_FILE,
                    f"wiki 설정 값의 형식이 틀렸다: {err}. "
                    f"고칠 때까지 설정이 필요한 WK 규칙({'·'.join(r[len('WK-'):] for r in wiki.SETTINGS_RULES)})은 돌지 않는다")
