"""출력 파일 쓰기와 출력 줄 모양. render와 diff가 함께 쓴다.

쓰기 전에 대상의 상위 폴더와 대상 자체가 심볼릭 링크가 아닌지 본다. 바이트가 같으면 쓰지 않는다.
"""
import os
import stat
from pathlib import Path

from . import fsutil
from .lint.core import _escape


def line(kind, rel, message=None):
    cells = [kind, _escape(rel)] + ([_escape(message)] if message else [])
    return "\t".join(cells)


def exc_line(exc):
    """예외 한 줄: `<종류>: <메시지 첫 줄>`."""
    return f"{type(exc).__name__}: {(str(exc).splitlines() or [''])[0]}"


def write(root, rel, data, check):
    """출력 줄. 줄의 첫 칸은 생성·갱신·유지·갱신 필요·오류 중 하나."""
    bad = fsutil.bad_parent(root, rel)
    if bad is not None:
        return line("오류", rel, f"{bad[0]}: {bad[1]}. 쓰지 않았다")
    path = Path(root) / rel
    if os.path.islink(path):
        return line("오류", rel, f"{rel}: 심볼릭 링크다. 쓰지 않았다")
    old = None
    if fsutil.exists(path):
        try:
            st = os.lstat(path)
            if stat.S_ISREG(st.st_mode) and st.st_size != len(data):
                old = b""   # 크기가 달라 내용도 다르다. 읽지 않고 갱신으로 처리한다
            else:
                old = fsutil.read_regular(path, len(data) + 1)
        except fsutil.NotRegularFile as exc:
            return line("오류", rel, f"{rel}: {exc}. 쓰지 않았다")
        except OSError as exc:
            return line("오류", rel, f"{rel}: 읽을 수 없다({type(exc).__name__}). 쓰지 않았다")
    if old == data:
        return line("유지", rel)
    if check:
        return line("갱신 필요", rel)
    try:
        fsutil.replace_write(path, data)
    except OSError as exc:
        return line("오류", rel, f"{rel}: 쓰지 못했다({type(exc).__name__}). 쓰지 않았다")
    return line("생성" if old is None else "갱신", rel)
