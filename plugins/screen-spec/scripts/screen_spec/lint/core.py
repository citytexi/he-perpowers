"""lint 공통부: 위반 표현, 검사 대상 파일 수집, 규칙이 공유하는 컨텍스트."""
import os
import subprocess
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from .. import compat, yamlio

REGISTRY_FILE = "screen-ids.yaml"
GIT_TIMEOUT = 15


@dataclass(frozen=True)
class Issue:
    rule: str      # "SS-03"
    level: str     # compat.ERROR | compat.WARNING
    path: str      # 루트 기준 posix 경로, 폴더는 끝에 "/"
    message: str


def sort_key(i):
    return (i.path, i.rule, i.message)


def format_issue(i):
    return f"{i.rule}\t{i.level}\t{i.path}\t{i.message}"


def _one_line(text):
    return " ".join(str(text).split())


@dataclass
class Context:
    root: Path
    base: "str | None"
    files: list = field(default_factory=list)
    is_git: bool = False
    config: "dict | None" = None
    config_error: "str | None" = None
    registry: "dict | None" = None
    registry_error: "str | None" = None
    cache: dict = field(default_factory=dict)

    def nfc(self, s):
        return unicodedata.normalize("NFC", s)

    def read_text(self, rel):
        return (self.root / rel).read_bytes().decode("utf-8-sig")

    def load_yaml(self, rel):
        """(값, 오류 한 줄). 읽기에 실패하면 값은 None이다."""
        try:
            return yamlio.load_text(self.read_text(rel)), None
        except yamlio.READ_ERRORS as exc:
            return None, yamlio.error_line(exc)

    def git(self, *args):
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        try:
            return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True,
                                  encoding="utf-8", errors="surrogateescape", env=env,
                                  check=False, timeout=GIT_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired) as exc:
            return subprocess.CompletedProcess(["git", *args], 127, "", type(exc).__name__)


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
            ctx.is_git = False
            names = _walk(ctx.root)
    else:
        names = _walk(ctx.root)
    ctx.files = sorted(n for n in set(names) if not _hidden(n))


def build_context(root, base):
    ctx = Context(root=Path(root), base=base)
    _collect(ctx)
    cfg, problems = compat.load_config(ctx.root)
    ctx.config = cfg
    ctx.config_error = _one_line(problems[0][2]) if problems else None
    if REGISTRY_FILE in ctx.files:
        value, err = ctx.load_yaml(REGISTRY_FILE)
        if err is None and not isinstance(value, dict):
            err = "최상위가 매핑이 아니다"
        ctx.registry, ctx.registry_error = (value, None) if err is None else (None, err)
    else:
        ctx.registry_error = "등록부 파일이 없다"
    return ctx
