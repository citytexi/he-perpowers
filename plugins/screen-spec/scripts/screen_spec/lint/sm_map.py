"""SM-01~SM-04: 화면 지도 검사 (설계 7.2, 7.4).

SM-01~03은 화면 지도 계산(model/flowmap.py)의 알림을 그대로 Issue로 낸다. SM-04는 `wiki/화면-지도.md`가 최신인지 본다.
설정을 읽지 못했거나 위키가 준비되지 않았거나 등록부를 읽을 수 없어 지도를 계산하지 못하면 아무것도 내지 않는다.
"""
from .. import compat, fsutil, outfile
from ..model import flowmap
from . import wiki
from .core import Issue

SM04 = "SM-04"


def check(ctx):
    # map_cmd가 lint 패키지를 읽어 들이므로(map_cmd → outfile → lint.core) 순환을 피하려고 여기서 읽는다
    from .. import map_cmd
    if not isinstance(ctx.config, dict) or wiki.state(ctx) != wiki.STATE_READY:
        return
    fm = flowmap.build(ctx)
    if fm is None:
        return
    for alert in fm.alerts:
        if alert.rule.startswith("SM-"):
            yield flowmap.to_issue(alert)
    yield from _freshness(ctx, fm, map_cmd)


def _freshness(ctx, fm, map_cmd):
    rel = map_cmd.MAP_REL
    if not fsutil.exists(ctx.root / rel):
        yield Issue(SM04, compat.WARNING, rel, "화면 지도가 없다. screen-spec map으로 만든다")
        return
    try:
        text = ctx.read_wiki_text(rel)
    except (OSError, UnicodeDecodeError) as exc:
        yield Issue(SM04, compat.ERROR, rel, f"지도를 읽을 수 없다: {outfile.exc_line(exc)}")
        return
    _front, version, body = map_cmd.split(text)
    if version is None:
        yield Issue(SM04, compat.ERROR, rel,
                    "screen-spec map이 만든 페이지가 아니다(표식 없음). 옮긴 뒤 screen-spec map을 실행한다")
        return
    current = compat.version_key(map_cmd.MAP_VERSION)
    mine = compat.version_key(version)
    if mine > current:
        yield Issue(SM04, compat.WARNING, rel, f"더 새 플러그인({version})이 만든 지도다. 비교하지 않았다")
        return
    if map_cmd.same_body(body, map_cmd.body(fm, map_cmd.config_apps(ctx))):
        return   # 표식만 다르면 최신이다
    if mine < compat.version_key(map_cmd.MAP_BODY_SINCE):
        yield Issue(SM04, compat.WARNING, rel,
                    f"플러그인이 바뀌어 지도 모양이 바뀌었다(지도 {version}, 지금 {map_cmd.MAP_VERSION}). "
                    "screen-spec map을 다시 실행한다")
    else:
        yield Issue(SM04, compat.ERROR, rel, "지도가 화면 모델과 어긋난다. screen-spec map을 실행한다")
