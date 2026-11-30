"""`screen-spec lint`: 저장 규칙 검사. 규칙은 RULES에 등록한다.

수준 계약: 규칙은 compat.ERROR, compat.WARNING, compat.NOTE(참고) 수준의 Issue를 낼 수 있다.
참고는 run()이 notes=True일 때만 남기고 아니면 버린다. 종료 코드는 ERROR만 센다.
캐시 계약: 규칙 사이에 나눌 값은 ctx.memo(ns, key, fn)로만 얻는다. ns는 소유자 접두사를 붙인다(ss.docs 등).
"""
from .. import compat
from . import core
from .core import Context, Issue, build_context, format_issue, internal_error, sort_key  # noqa: F401

# 규칙 함수: Context를 받아 Issue를 낸다. 각 규칙 모듈이 여기에 더한다.
RULES = []

from . import ds_ready, sm_map, ss_doc, ss_drafts, ss_git, ss_history, ss_layout, ss_model, ss_refs, wk_gen, wk_links, wk_pages, wk_sources  # noqa: E402

RULES.append(ss_layout.check)
RULES.append(ss_model.check)
RULES.append(ss_refs.check)
RULES.append(ss_doc.check)
RULES.append(ss_history.check)
RULES.append(ss_git.check)
RULES.append(ss_drafts.check)
RULES.append(wk_pages.check)
RULES.append(wk_links.check)
RULES.append(wk_sources.check)
RULES.append(wk_gen.check)
RULES.append(ds_ready.check)
RULES.append(sm_map.check)


def run(root, base=None, notes=False):
    ctx = build_context(root, base, notes)
    issues = []
    for rule in RULES:
        try:
            issues.extend(rule(ctx))
        except Exception as exc:  # noqa: BLE001 - 규칙 하나의 버그가 나머지 검사를 막지 않게 한다
            name = getattr(rule, "__module__", "").rsplit(".", 1)[-1] or "rule"
            issues.append(internal_error(name, ".", exc))
    if not notes:
        issues = [i for i in issues if i.level != compat.NOTE]
    # 똑같은 줄(같은 줄의 같은 대상 링크 등)은 한 번만 낸다
    return sorted(dict.fromkeys(issues), key=sort_key)
