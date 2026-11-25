"""SS-16: raw/의 기존 파일은 수정·삭제·이름 변경·타입 변경하지 않는다(git 기록으로 검사)."""
from .. import compat
from .core import Issue

RULE = "SS-16"
RAW = "raw/"
DEFAULT_BASE = "origin/HEAD"
_NO_QUOTE = ("-c", "core.quotePath=false")
_KINDS = {"M": "수정", "D": "삭제", "R": "이름 변경", "T": "타입 변경"}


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


def _spec(ctx):
    """raw/ 경로 지정자. --root가 git 최상위 아래 폴더면 그 접두사를 붙인다."""
    prefix = ctx.git("rev-parse", "--show-prefix").stdout.strip()
    return f":(top){prefix}{RAW}", prefix


def _reason(res):
    first = (res.stderr.strip().splitlines() or [""])[0]
    return f"종료 코드 {res.returncode}" + (f", {first}" if first else "")


def _commit_of(ctx, ref):
    res = ctx.git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    out = res.stdout.strip()
    return out if res.returncode == 0 and out else None


def _parse(stdout):
    """name-status 출력에서 (변경 종류, 첫 경로) 목록."""
    found = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0]:
            found.append((_KINDS.get(parts[0][0], "변경"), parts[1]))
    return found


def _commit_changes(ctx, sha, spec, issues):
    res = ctx.git("rev-list", "--parents", "-n", "1", sha)
    if res.returncode != 0:
        issues.append(_warn(f"커밋 {sha[:7]}의 부모를 구하지 못해({_reason(res)}) 그 커밋 검사를 생략한다"))
        return []
    parents = res.stdout.split()
    if len(parents) > 1:
        args = [f"{sha}^", sha]
        extra = []
    else:
        args, extra = [sha], ["--root"]
    res = ctx.git(*_NO_QUOTE, "diff-tree", "-r", "--no-commit-id", "--name-status",
                  "--diff-filter=a", "-M", *extra, *args, "--", spec)
    if res.returncode != 0:
        issues.append(_warn(f"커밋 {sha[:7]}의 변경을 읽지 못해({_reason(res)}) 그 커밋 검사를 생략한다"))
        return []
    return _parse(res.stdout)


def _range_start(ctx, base_sha, ref, issues):
    """커밋 범위의 시작 커밋. 정할 수 없으면 None(이유는 issues에 넣는다)."""
    head = _commit_of(ctx, "HEAD")
    if head is None:
        return None
    if head == base_sha:
        up = ctx.git("rev-parse", "--verify", "--quiet", "@{upstream}^{commit}")
        if up.returncode == 0 and up.stdout.strip():
            return "@{upstream}"
        issues.append(_warn(f"HEAD가 기준 ref {ref}와 같고 upstream이 없어 커밋 범위 검사를 생략한다"))
        return None
    mb = ctx.git("merge-base", base_sha, "HEAD")
    if mb.returncode != 0 or not mb.stdout.strip():
        issues.append(_error(f"{ref}와 HEAD의 merge-base를 구할 수 없다(얕은 clone이면 전체 기록을 받는다)"))
        return None
    return mb.stdout.strip()


def check(ctx):
    if not ctx.is_git:
        return [_warn("git 저장소가 아니어서 raw/ 변경 검사를 생략한다")]
    issues = []
    hits = {}  # 경로 -> 메시지. 처음 찾은 곳만 남긴다
    spec, prefix = _spec(ctx)

    def add(changes, where):
        for kind, path in changes:
            if prefix and path.startswith(prefix):
                path = path[len(prefix):]
            hits.setdefault(path, f"raw/의 기존 파일이 {where}에서 {kind}되었다")

    ref = base_ref(ctx)
    base_sha = _commit_of(ctx, ref)
    if base_sha is None:
        issues.append(_warn(f"기준 ref {ref}를 찾을 수 없어 커밋 범위 검사를 생략한다"))
    else:
        start = _range_start(ctx, base_sha, ref, issues)
        if start is not None:
            res = ctx.git("rev-list", "--reverse", f"{start}..HEAD")
            if res.returncode != 0:
                issues.append(_warn(f"커밋 범위 {start}..HEAD를 읽지 못해({_reason(res)}) 커밋 범위 검사를 생략한다"))
            for sha in res.stdout.split() if res.returncode == 0 else []:
                add(_commit_changes(ctx, sha, spec, issues), f"커밋 {sha[:7]}")
    for args, where in ((("diff", "--cached"), "인덱스"), (("diff",), "작업 트리")):
        res = ctx.git(*_NO_QUOTE, *args, "--name-status", "--diff-filter=a", "--", spec)
        if res.returncode == 0:
            add(_parse(res.stdout), where)
        else:
            issues.append(_warn(f"{where} 변경을 읽지 못해({_reason(res)}) {where} 검사를 생략한다"))
    issues.extend(Issue(RULE, compat.ERROR, path, msg) for path, msg in hits.items())
    return issues
