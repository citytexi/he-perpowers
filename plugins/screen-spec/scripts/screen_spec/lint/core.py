"""lint 공통부: 위반 표현, 검사 대상 파일 수집, 규칙이 공유하는 컨텍스트."""
import os
import re
import subprocess
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .. import compat, fsutil, yamlio
from ..gitenv import git_env  # noqa: F401 - 규칙 모듈과 옛 호출이 core.git_env로 부른다

REGISTRY_FILE = "screen-ids.yaml"
# 위키 페이지·생성 파일을 읽을 때 크기 상한. 이보다 크면 읽기 오류로 본다
MAX_TEXT_BYTES = 8 * 1024 * 1024
GIT_TIMEOUT = 15
# lint가 읽는 git 출력의 모양을 바꾸는 사용자 설정을 끈다. 모든 호출에 붙인다
_GIT_CONFIG = ("-c", "color.ui=never", "-c", "log.showSignature=false",
               "-c", "diff.noprefix=false", "-c", "diff.relative=false")
# 출력을 읽는 diff 계열 하위 명령에는 색과 외부 diff 도구도 끈다
_DIFF_COMMANDS = {"log", "diff", "diff-tree", "show"}
_DIFF_FLAGS = ("--no-color", "--no-ext-diff")


@dataclass(frozen=True)
class Issue:
    rule: str      # "SS-03"
    level: str     # compat.ERROR | compat.WARNING
    path: str      # 루트 기준 posix 경로, 폴더는 끝에 "/"
    message: str


def sort_key(i):
    return (i.path, i.rule, i.message)


_ESCAPES = {"\\": "\\\\", "\t": "\\t", "\n": "\\n", "\r": "\\r"}
_CONTROL = re.compile("[\\\\\x00-\x1f\x7f-\x9f\u2028\u2029]")


def _escape(text):
    """역슬래시, 제어 문자(C0·DEL·C1), 줄·문단 구분 문자(U+2028·U+2029)를 이스케이프한다. 한 줄이 언제나 탭으로 나뉜 4칸이 되게 한다."""
    def sub(m):
        c = m.group()
        return _ESCAPES.get(c) or ("\\x%02x" % ord(c) if ord(c) < 0x100 else "\\u%04x" % ord(c))
    return _CONTROL.sub(sub, str(text))


def format_issue(i):
    return f"{i.rule}\t{i.level}\t{_escape(i.path)}\t{_escape(i.message)}"


INTERNAL = "LINT-ERR"


def internal_error(module, path, exc):
    """규칙 코드의 예기치 않은 예외를 위반 한 줄로 바꾼다. 저장소 규칙 위반이 아니라 플러그인 버그다."""
    first = (str(exc).splitlines() or [""])[0]
    return Issue(INTERNAL, compat.ERROR, path,
                 f"검사 중 내부 오류({module}): {type(exc).__name__}: {first}. 플러그인 저장소에 이슈를 연다")


def guarded(ctx, module, rel, fn):
    """fn()이 내는 위반 목록. 예외가 나면 그때까지 낸 위반은 남기고 그 파일(rel)의 LINT-ERR 한 줄을 더한다.

    다른 파일 검사는 계속한다. fn()은 위반을 하나씩 내는 제너레이터여도 되고 목록이어도 된다.
    """
    out = []
    try:
        for issue in fn():
            out.append(issue)
    except Exception as exc:  # noqa: BLE001 - 파일 하나의 검사 버그가 나머지 파일을 막지 않게 한다
        out.append(internal_error(module.rsplit(".", 1)[-1], rel, exc))
    return out


def _one_line(text):
    return " ".join(str(text).split())


@dataclass
class Context:
    root: Path
    base: "str | None"
    files: list = field(default_factory=list)
    is_git: bool = False
    git_missing: bool = False       # git 실행 파일을 찾지 못했다
    file_scan_error: "str | None" = None  # git ls-files 실패 이유(파일 시스템 전체를 대신 읽었다)
    config: "dict | None" = None
    config_error: "str | None" = None
    registry: "dict | None" = None
    registry_error: "str | None" = None
    cache: dict = field(default_factory=dict)
    notes: bool = False             # 참고 수준 위반도 낼지(lint.run이 거른다)

    def memo(self, ns, key, fn):
        """fn()의 결과를 cache[ns][key]에 두고 같은 (ns, key)에는 다시 부르지 않는다.

        ns는 소유자 접두사를 붙인다(`ss.docs`, `ss.models`, ...). 다른 규칙의 캐시를 직접 읽지 말고 항상 memo로 얻는다.
        """
        bucket = self.cache.setdefault(ns, {})
        if key not in bucket:
            bucket[key] = fn()
        return bucket[key]

    def nfc(self, s):
        return unicodedata.normalize("NFC", s)

    def read_text(self, rel):
        """UTF-8 텍스트로 읽는다. SS 규칙이 쓴다. PR 1 결과를 바꾸지 않도록 링크를 따라가는 동작을 그대로 둔다."""
        return (self.root / rel).read_bytes().decode("utf-8-sig")

    def read_wiki_text(self, rel):
        """위키 페이지용. 링크를 따라가지 않고, 일반 파일이 아니거나 너무 크면 fsutil.NotRegularFile(OSError)."""
        return fsutil.read_regular(self.root / rel, MAX_TEXT_BYTES).decode("utf-8-sig")

    def load_yaml(self, rel):
        """(값, 오류 한 줄). 읽기에 실패하면(중복 키 포함) 값은 None이다."""
        try:
            return yamlio.load_text_strict(self.read_text(rel)), None
        except yamlio.READ_ERRORS as exc:
            return None, yamlio.error_line(exc)

    def git(self, *args):
        """`git -C <root> <사용자 설정 끄기> <args>`. 실패해도 예외 대신 CompletedProcess(127)를 돌려준다."""
        env = git_env()
        cmd = ["git", "-C", str(self.root), *_GIT_CONFIG, *_with_diff_flags(args)]
        try:
            return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                                  errors="surrogateescape", env=env, check=False, timeout=GIT_TIMEOUT)
        except FileNotFoundError:
            self.git_missing = True
            return subprocess.CompletedProcess(cmd, 127, "", "git 실행 파일을 찾을 수 없다")
        except (OSError, subprocess.TimeoutExpired) as exc:
            return subprocess.CompletedProcess(cmd, 127, "", type(exc).__name__)


def _with_diff_flags(args):
    """하위 명령이 diff 계열이면 바로 뒤에 --no-color --no-ext-diff를 넣는다. 앞의 `-c 키=값`은 건너뛴다."""
    args = list(args)
    i = 0
    while i < len(args) and args[i] == "-c":
        i += 2
    if i < len(args) and args[i] in _DIFF_COMMANDS:
        args[i + 1:i + 1] = _DIFF_FLAGS
    return args


def non_nfc(value):
    """YAML 값(키와 값, 재귀)에서 NFC가 아닌 첫 문자열의 키 경로(`a.b[1].c`). 없으면 None.

    목록 위치는 1부터 센다. 앵커로 자기 자신을 가리키는 값도 한 번씩만 본다.
    """
    seen = set()

    def walk(v, path):
        if isinstance(v, str):
            return path if unicodedata.normalize("NFC", v) != v else None
        if not isinstance(v, (dict, list)) or id(v) in seen:
            return None
        seen.add(id(v))
        items = v.items() if isinstance(v, dict) else ((None, x) for x in v)
        for n, (k, x) in enumerate(items, 1):
            if isinstance(v, dict):
                sub = f"{path}.{k}" if path else str(k)
                if isinstance(k, str) and unicodedata.normalize("NFC", k) != k:
                    return sub
            else:
                sub = f"{path}[{n}]"
            found = walk(x, sub)
            if found is not None:
                return found
        return None

    return walk(value, "")


def git_reason(res):
    """실패한 git 호출의 이유 한 줄: 종료 코드와 stderr 첫 줄."""
    first = (res.stderr.strip().splitlines() or [""])[0]
    return f"종료 코드 {res.returncode}" + (f", {first}" if first else "")


def _hidden(rel):
    return any(part.startswith(".") for part in rel.split("/"))


def _walk(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        base = Path(dirpath).relative_to(root)
        out.extend((base / n).as_posix() for n in filenames if not n.startswith("."))
    return out


def _collect(ctx):
    probe = ctx.git("rev-parse", "--is-inside-work-tree")
    ctx.is_git = probe.returncode == 0 and probe.stdout.strip() == "true"
    if ctx.is_git:
        res = ctx.git("-c", "core.quotePath=false", "ls-files", "-z",
                      "--cached", "--others", "--exclude-standard")
        if res.returncode == 0:
            names = [n for n in res.stdout.split("\0") if n]
            # 인덱스에만 남고 작업 트리에서 지워진 파일은 검사 대상이 아니다
            names = [n for n in names if os.path.lexists(ctx.root / n)]
        else:
            # 파일 목록만 못 읽은 것이다. git 자체는 되므로 SS-16은 그대로 돈다
            ctx.file_scan_error = git_reason(res)
            names = _walk(ctx.root)
    else:
        names = _walk(ctx.root)
    ctx.files = sorted(n for n in set(names) if not _hidden(n))


def listed_files(root):
    """lint가 검사 대상으로 보는 파일 목록: 루트 기준 NFC posix 경로의 frozenset.

    `_collect`를 그대로 불러 lint와 같은 목록을 낸다(git이면 추적 + 무시되지 않은 미추적, 아니면 폴더 전체).
    """
    ctx = Context(root=Path(root), base=None)
    _collect(ctx)
    return frozenset(unicodedata.normalize("NFC", n) for n in ctx.files)


def build_context(root, base, notes=False):
    ctx = Context(root=Path(root), base=base, notes=notes)
    _collect(ctx)
    cfg, problems = compat.load_config(ctx.root)
    error = _one_line(problems[0][2]) if problems else None
    if cfg is not None:
        # lint는 중복 키도 읽기 오류로 본다. init·check가 쓰는 compat.load_config는 그대로 둔다
        _, err = ctx.load_yaml(compat.CONFIG_FILE)
        if err is not None:
            cfg, error = None, f"설정 파일을 읽을 수 없다: {err}"
    ctx.config = cfg
    ctx.config_error = error
    if REGISTRY_FILE in ctx.files:
        value, err = ctx.load_yaml(REGISTRY_FILE)
        if err is None and not isinstance(value, dict):
            err = "최상위가 매핑이 아니다"
        ctx.registry, ctx.registry_error = (value, None) if err is None else (None, err)
    else:
        ctx.registry_error = "등록부 파일이 없다"
    return ctx
