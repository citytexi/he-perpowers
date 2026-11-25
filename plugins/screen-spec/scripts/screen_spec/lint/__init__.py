"""`screen-spec lint`: 저장소 규칙(SS-00..SS-21) 검사. 규칙은 RULES에 등록한다."""
from . import core
from .core import Context, Issue, build_context, format_issue, internal_error, sort_key  # noqa: F401

# 규칙 함수: Context를 받아 Issue를 낸다. 각 규칙 모듈이 여기에 더한다.
RULES = []

from . import ss_doc, ss_drafts, ss_git, ss_history, ss_layout, ss_model  # noqa: E402

RULES.append(ss_layout.check)
RULES.append(ss_model.check)
RULES.append(ss_doc.check)
RULES.append(ss_history.check)
RULES.append(ss_git.check)
RULES.append(ss_drafts.check)


def run(root, base=None):
    ctx = build_context(root, base)
    issues = []
    for rule in RULES:
        try:
            issues.extend(rule(ctx))
        except Exception as exc:  # noqa: BLE001 - 규칙 하나의 버그가 나머지 검사를 막지 않게 한다
            name = getattr(rule, "__module__", "").rsplit(".", 1)[-1] or "rule"
            issues.append(internal_error(name, ".", exc))
    return sorted(issues, key=sort_key)
