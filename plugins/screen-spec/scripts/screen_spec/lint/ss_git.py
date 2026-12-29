"""SS-16: raw/의 기존 파일은 수정·삭제·이름 변경·타입 변경하지 않는다(git 기록으로 검사)."""
import re
from dataclasses import dataclass

from .. import compat
from .core import Issue, git_reason

RULE = "SS-16"
RAW = "raw/"
DEFAULT_BASE = "origin/HEAD"
SHALLOW = "얕은 clone이라 raw/ 변경을 검사할 수 없다. CI는 fetch-depth: 0으로 받는다"
_KINDS = {"M": "수정", "D": "삭제", "R": "이름 변경", "T": "타입 변경"}
# 추가로 보는 상태: A(추가), C(복사. 원본은 그대로 있고 새 파일이 생긴다)
_ADDED = set("AC")
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_STATUS = re.compile(r"([A-Z]+)[0-9]*")


def _warn(msg):
    return Issue(RULE, compat.WARNING, RAW, msg)


def _error(msg):
    return Issue(RULE, compat.ERROR, RAW, msg)


def base_ref(ctx):
    """기준 ref 이름: --base, 설정의 lint.base_ref, origin/HEAD 순."""
    if ctx.base:
        return ctx.base
    lint_cfg = (ctx.config or {}).get("lint")
    ref = lint_cfg.get("base_ref") if isinstance(lint_cfg, dict) else None
    return ref if isinstance(ref, str) and ref else DEFAULT_BASE


def _commit_of(ctx, ref):
    res = ctx.git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    out = res.stdout.strip()
    return out if res.returncode == 0 and out else None


def _parse(stdout, commits=False):
    """`-z --name-status` 출력에서 위반 (커밋 sha 또는 None, 변경 종류, 첫 경로) 목록.

    레코드는 NUL로 나뉜 상태, 경로[, 둘째 경로]다. 경로는 따옴표 없이 그대로 온다.
    병합 커밋(combined diff)은 상태가 부모마다 한 글자이고 경로는 하나다. 모든 부모와 다른 경로만 나온다.
    commits면 `git log --format=%H` 출력이라 레코드 사이에 커밋 sha가 끼어 있다.
    """
    found = []
    toks = stdout.split("\0")
    sha = None
    i = 0
    while i < len(toks):
        head = toks[i].lstrip("\n")
        i += 1
        if not head:
            continue
        if commits and _SHA.fullmatch(head):
            sha = head
            continue
        m = _STATUS.fullmatch(head)
        if not m:
            continue
        letters = m.group(1)
        npaths = 2 if len(letters) == 1 and letters in "RC" else 1
        paths = toks[i:i + npaths]
        i += npaths
        changed = [c for c in letters if c not in _ADDED]
        if paths and changed:
            found.append((sha, _KINDS.get(changed[0], "변경"), paths[0]))
    return found


def _range_start(ctx, base_sha, ref, issues):
    """(커밋 범위의 시작 커밋 | None, HEAD가 기준과 같고 upstream이 없는가). 정할 수 없는 이유는 issues에 넣는다."""
    head = _commit_of(ctx, "HEAD")
    if head is None:
        return None, False
    if head == base_sha:
        up = ctx.git("rev-parse", "--verify", "--quiet", "@{upstream}^{commit}")
        if up.returncode == 0 and up.stdout.strip():
            return "@{upstream}", False
        issues.append(_warn(f"HEAD가 기준 ref {ref}와 같고 upstream이 없어 커밋 범위 검사를 생략한다"))
        return None, True
    mb = ctx.git("merge-base", base_sha, "HEAD")
    if mb.returncode != 0 or not mb.stdout.strip():
        issues.append(_error(f"{ref}와 HEAD의 merge-base를 구할 수 없다(얕은 clone이면 전체 기록을 받는다)"))
        return None, False
    return mb.stdout.strip(), False


@dataclass(frozen=True)
class Scope:
    """SS-16과 개정 이력 검사(SS-13)가 함께 쓰는 git 범위. ctx.memo("ss.git.scope")에 둔다."""
    prefix: "str | None"   # --root의 git 최상위 기준 위치. None이면 git 검사를 하지 않는다
    start: "str | None"    # 커밋 범위의 시작. None이면 커밋 범위 검사를 생략한다
    head_is_base: bool     # HEAD가 기준과 같고 upstream이 없다(커밋 범위가 비었다)
    issues: tuple          # 범위를 정하며 생긴 경고·오류


def scope(ctx):
    return ctx.memo("ss.git.scope", "scope", lambda: _scope(ctx))


def _scope(ctx):
    if not ctx.is_git:
        if ctx.git_missing:
            return Scope(None, None, False, (_warn("git 실행 파일을 찾을 수 없어 raw/ 변경 검사를 생략한다"),))
        return Scope(None, None, False, (_warn("git 저장소가 아니어서 raw/ 변경 검사를 생략한다"),))
    pre = ctx.git("rev-parse", "--show-prefix")
    if pre.returncode != 0:
        return Scope(None, None, False, (_warn(
            f"--root의 git 최상위 기준 위치를 구하지 못해({git_reason(pre)}) raw/ 변경 검사를 생략한다"),))
    prefix = pre.stdout.rstrip("\n")
    issues = []
    if ctx.git("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        issues.append(_error(SHALLOW))
        return Scope(prefix, None, False, tuple(issues))
    ref = base_ref(ctx)
    base_sha = _commit_of(ctx, ref)
    if base_sha is None:
        issues.append(_warn(f"기준 ref {ref}를 찾을 수 없어 커밋 범위 검사를 생략한다"))
        return Scope(prefix, None, False, tuple(issues))
    start, head_is_base = _range_start(ctx, base_sha, ref, issues)
    return Scope(prefix, start, head_is_base, tuple(issues))


def added(ctx):
    """커밋 범위·인덱스·작업 트리에서 새로 생긴 `raw/` 파일 경로(--root 기준) 집합. 알 수 없으면 None.

    범위 시작 커밋의 트리에 없고 지금 검사 대상 파일에 있는 경로다. HEAD가 기준과 같고 upstream이 없으면
    커밋 범위가 비었으므로 HEAD 트리와 비교한다(인덱스·작업 트리에서 추가한 것만 남는다).
    결과는 ctx.memo("ss.git.added")에 둔다. git은 한 번만 부른다.
    """
    return ctx.memo("ss.git.added", "raw", lambda: _added(ctx))


def _added(ctx):
    sc = scope(ctx)
    start = sc.start or ("HEAD" if sc.head_is_base else None)
    if sc.prefix is None or start is None:
        return None
    # ls-tree는 경로 지정자와 출력 경로가 모두 -C 위치(--root) 기준이다
    res = ctx.git("ls-tree", "-r", "-z", "--name-only", start, "--", RAW)
    if res.returncode != 0:
        return None
    before = set(res.stdout.split("\0"))
    return frozenset(f for f in ctx.files if f.startswith(RAW) and f not in before)


def _commit_range(ctx, start, spec, issues, add):
    # 커밋마다 따로 본다(--full-history: 병합의 모든 부모 쪽 커밋). 병합 커밋은 -c(combined diff)로
    # 모든 부모와 다른 경로만 본다. 기준 브랜치를 병합해 들어온 변경을 이 브랜치 탓으로 돌리지 않기 위해서다.
    res = ctx.git("log", "--full-history", "--reverse", "--root", "-c", "-M", "-z", "--name-status",
                  "--format=%H", f"{start}..HEAD", "--", spec)
    if res.returncode != 0:
        issues.append(_warn(f"커밋 범위 {start}..HEAD를 읽지 못해({git_reason(res)}) 커밋 범위 검사를 생략한다"))
        return
    for sha, kind, path in _parse(res.stdout, commits=True):
        add(kind, path, f"커밋 {(sha or '?')[:7]}에서")
    # combined diff는 병합이 한 부모 쪽으로 정한 경로(-s ours로 기준의 추가를 버리거나 기준의 수정을 되돌림)를
    # 보이지 않는다. 범위 시작과 HEAD의 트리를 직접 비교해 그런 변경도 잡는다
    res = ctx.git("diff", "-M", "-z", "--name-status", "--diff-filter=a", f"{start}..HEAD", "--", spec)
    if res.returncode != 0:
        issues.append(_warn(f"{start}..HEAD 트리 비교를 읽지 못해({git_reason(res)}) 트리 비교를 생략한다"))
        return
    for _, kind, path in _parse(res.stdout):
        add(kind, path, "기준과 비교해")


def check(ctx):
    sc = scope(ctx)
    issues = list(sc.issues)
    if sc.prefix is None:
        return issues
    # raw/ 경로 지정자. --root가 git 최상위 아래 폴더면 그 접두사를 붙인다
    prefix = sc.prefix
    spec = f":(top){prefix}{RAW}"
    hits = {}  # 경로 -> 메시지. 처음 찾은 곳만 남긴다

    def add(kind, path, where):
        if prefix and path.startswith(prefix):
            path = path[len(prefix):]
        hits.setdefault(path, f"raw/의 기존 파일이 {where} {kind}되었다")

    if sc.start is not None:
        _commit_range(ctx, sc.start, spec, issues, add)
    for args, where in ((("diff", "--cached"), "인덱스"), (("diff",), "작업 트리")):
        res = ctx.git(*args, "-z", "--name-status", "--diff-filter=a", "--", spec)
        if res.returncode == 0:
            for _, kind, path in _parse(res.stdout):
                add(kind, path, f"{where}에서")
        else:
            issues.append(_warn(f"{where} 변경을 읽지 못해({git_reason(res)}) {where} 검사를 생략한다"))
    issues.extend(Issue(RULE, compat.ERROR, path, msg) for path, msg in hits.items())
    return issues
