"""lint 사례 도우미: 예시 트리를 임시 git 저장소로 복사하고 lint를 실행한다."""
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
EXAMPLE = PLUGIN / "docs" / "examples"
CLI = [sys.executable, str(PLUGIN / "bin" / "screen-spec")]
MODEL_DIR = "raw/sample/A-001_스플래시/"
BASE_OUT = Counter({("SS-20", "경고", MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"): 2})

_ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0")


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=_ENV)


def make_repo(tmp, edits={}, *, git=True):
    """예시를 복사하고 edits(str/bytes 쓰기, None 삭제)를 적용한다. (루트, 커밋1 sha)."""
    root = Path(tmp)
    first = None
    if git:
        _git(root, "init", "-q")
        _git(root, "config", "user.name", "tester")
        _git(root, "config", "user.email", "tester@example.com")
        _git(root, "config", "core.precomposeunicode", "false")
        _git(root, "config", "core.quotePath", "false")
        _git(root, "config", "commit.gpgsign", "false")
        _git(root, "commit", "-q", "--allow-empty", "-m", "empty")
        first = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                               capture_output=True, text=True, env=_ENV).stdout.strip()
    shutil.copytree(EXAMPLE, root, dirs_exist_ok=True)
    for rel, value in edits.items():
        path = root / rel
        if value is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
        else:
            path.write_text(value, encoding="utf-8")
    if git:
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "example")
    return root, first


def lint(root, base):
    cmd = CLI + ["lint", "--root", str(root)] + (["--base", base] if base else [])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=_ENV, check=False)
    assert res.stderr == "", res.stderr
    out = Counter()
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        assert len(parts) == 4, line
        out[tuple(parts[:3])] += 1
    return res.returncode, out


def replace(rel, old, new, count=1):
    text = (EXAMPLE / rel).read_text(encoding="utf-8")
    assert text.count(old) == count, f"{rel}: {old!r} 가 {text.count(old)}번 있다(기대 {count})"
    return rel, text.replace(old, new)


def only(c, *rules):
    return Counter({k: v for k, v in c.items() if k[0] in rules})
