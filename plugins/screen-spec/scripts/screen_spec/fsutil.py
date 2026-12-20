"""init과 sync가 함께 쓰는 파일 판정과 `.gitignore` 줄 추가.

두 명령 모두 대상 저장소 밖에 쓰지 않고, 이미 있는 파일을 링크를 따라가 덮지 않는다.
"""
import os
import stat
import subprocess
import tempfile
import unicodedata
from pathlib import Path, PurePosixPath

from .gitenv import git_env

GITIGNORE = ".gitignore"
BLOCK_HEADER = "# screen-spec"


def nfc(s):
    """문자열을 NFC로 바꾼다. 패키지의 NFC 정규화는 모두 이 함수를 거친다(경로·ID 비교가 한 기준을 쓰도록)."""
    return unicodedata.normalize("NFC", s)


def exists(path):
    """끊어진 심볼릭 링크도 있는 것으로 본다. 링크를 따라가 다른 곳에 쓰지 않기 위해서다."""
    return os.path.lexists(path)


def bad_parent(root, rel):
    """rel의 상위 폴더 중 root 아래에서 심볼릭 링크이거나 폴더가 아닌 첫 조각: (그 상대 경로, 이유). 없으면 None.

    저장소 안을 가리키는 폴더 링크(wiki/templates → raw/)도 따라가 쓰면 다른 곳의 파일을 만들거나 덮으므로 거부한다.
    """
    parts = rel.split("/")[:-1]
    for i in range(1, len(parts) + 1):
        sub = "/".join(parts[:i])
        try:
            st = os.lstat(Path(root) / sub)
        except FileNotFoundError:
            return None
        except OSError as exc:
            return sub, f"확인할 수 없다: {type(exc).__name__}"
        if stat.S_ISLNK(st.st_mode):
            return sub, "심볼릭 링크다"
        if not stat.S_ISDIR(st.st_mode):
            return sub, "폴더가 아니다(같은 이름의 파일이 있다)"
    return None


def inside(root, path):
    """링크를 모두 푼 path가 root 안에 있는가."""
    try:
        Path(os.path.realpath(path)).relative_to(os.path.realpath(root))
        return True
    except ValueError:
        return False


class NotRegularFile(OSError):
    """심볼릭 링크, 폴더, FIFO 같은 일반 파일이 아닌 것이거나 너무 커서 읽지 않는다. 메시지는 한 줄이다."""


def read_regular(path, limit):
    """링크를 따라가지 않고 일반 파일만 limit 바이트까지 읽는다. 아니면 NotRegularFile, 없으면 FileNotFoundError.

    FIFO를 열면 멈추므로 열기 전에 lstat으로 본다. 연 뒤에도 fstat으로 다시 본다(그 사이에 바뀐 경우).
    """
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        raise NotRegularFile("심볼릭 링크라 읽지 않는다")
    if not stat.S_ISREG(st.st_mode):
        raise NotRegularFile("일반 파일이 아니라 읽지 않는다")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise NotRegularFile("일반 파일이 아니라 읽지 않는다")
        data = f.read(limit + 1)
    if len(data) > limit:
        raise NotRegularFile(f"{limit // (1024 * 1024)} MiB보다 커서 읽지 않는다")
    return data


def repo_gitignore(source):
    """check-ignore -v가 알려 준 규칙 출처가 저장소에 커밋되는 .gitignore인가.

    저장소 안 .gitignore는 저장소 기준 상대경로로 나온다. 사용자 전역 core.excludesFile은 절대경로,
    .git/info/exclude는 `.git/` 아래 경로로 나온다. 이 둘은 사람마다 달라 팀원 컴퓨터에서는 무시되지 않을 수 있다.
    """
    path = PurePosixPath(source)
    return (bool(source) and not path.is_absolute() and path.name == GITIGNORE
            and path.parts[0] != ".git")


def is_ignored(root, rel_probe):
    """rel_probe가 저장소 .gitignore 규칙으로 무시되는가. git이 없거나 판정에 실패하면 None.

    전역 excludesFile이나 .git/info/exclude로만 무시되는 경로는 무시되지 않는 것으로 본다.
    그래야 같은 저장소의 판정이 모든 팀원 컴퓨터에서 같다.
    """
    try:
        out = subprocess.run(["git", "-C", str(root), "check-ignore", "-v", "-z", "--stdin", "--no-index"],
                             input=rel_probe + "\0", capture_output=True, text=True, check=False,
                             timeout=15, env=git_env())
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode == 1:
        return False
    if out.returncode != 0:
        return None
    fields = out.stdout.split("\0")
    if len(fields) < 4:
        return None
    source, _, pattern = fields[0], fields[1], fields[2]
    # -v는 마지막에 맞은 규칙을 보여 준다. 부정 규칙(!)이 이겼으면 무시되지 않는다
    return repo_gitignore(source) and not pattern.startswith("!")


def _read(root):
    path = Path(root) / GITIGNORE
    return path.read_bytes().decode("utf-8", errors="surrogateescape") if path.is_file() else ""


def listed(root, rel_dir):
    """git 없이 판정한다: rel_dir나 그 상위 폴더가 .gitignore에 한 줄로 적혀 있는가."""
    parts = rel_dir.strip("/").split("/")
    wanted = {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}
    try:
        text = _read(root)
    except OSError:
        return False   # 읽을 수 없으면 적혀 있지 않은 것으로 본다(줄을 더하려다 쓰기에서 오류를 낸다)
    normalized = {line.strip().lstrip("/").rstrip("/") for line in text.splitlines()}
    return bool(wanted & normalized)


# 폴더가 무시되는지 볼 때 물어볼 대표 이름. 확장자 없는 이름만 보면 `!*.*` 같은 화이트리스트에서 notes.md가 새어 나간다.
# 이름을 더하기만 하면 판정이 더 엄격해질 뿐 뜻은 바뀌지 않는다
DIR_PROBES = ("x", "x.md", "x.yaml", "d/x.md")


def dir_ignored(root, rel_dir):
    """(rel_dir 폴더가 무시되는가 또는 None, 무시되지 않는 첫 대표 경로 또는 None).

    DIR_PROBES가 모두 무시될 때만 무시되는 것으로 본다. git이 없거나 판정에 실패하면 (None, None).
    """
    for name in DIR_PROBES:
        result = is_ignored(root, rel_dir + name)
        if result is None:
            return None, None
        if not result:
            return False, rel_dir + name
    return True, None


def ignored(root, rel_dir):
    """rel_dir 폴더가 이미 무시되는가. git으로 판정하고, git이 없거나 실패하면 .gitignore 줄 비교로 판정한다."""
    result, _ = dir_ignored(root, rel_dir)
    return listed(root, rel_dir) if result is None else result


def gitignore_newline(root):
    """기존 .gitignore가 CRLF면 "\\r\\n", 아니면 "\\n"."""
    return "\r\n" if "\r\n" in _read(root) else "\n"


def append_gitignore(root, lines):
    """`# screen-spec` 블록으로 .gitignore 끝에 줄을 더한다. .gitignore가 심볼릭 링크면 OSError."""
    path = Path(root) / GITIGNORE
    if path.is_symlink():
        raise OSError(f"{GITIGNORE}가 심볼릭 링크다")
    old = _read(root)
    nl = gitignore_newline(root)
    prefix = "" if not old or old.endswith("\n") else nl
    block = BLOCK_HEADER + nl + "".join(line + nl for line in lines)
    replace_write(path, (old + prefix + block).encode("utf-8", errors="surrogateescape"))


def _default_mode():
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def replace_write(path, data):
    """같은 폴더의 임시 파일에 쓴 뒤 os.replace로 바꾼다. 중간에 멈춰도 반쯤 쓴 파일이 남지 않는다."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = (path.stat().st_mode & 0o777) if path.is_file() else _default_mode()
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
