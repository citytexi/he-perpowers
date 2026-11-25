"""`screen-spec sync`: 위키 생성 파일을 현재 플러그인과 설정에 맞춘다.

다루는 것은 생성 파일, 목록 파일(wiki/.screen-spec-generated.yaml), `.gitignore`의 `wiki/personal-private/` 줄뿐이다.
생성 파일마다 설계 5.2 동작 표의 행 0~6을 위에서부터 적용한다. 목록에 없는 파일, 사람이 고친 파일,
더 새 플러그인이 쓴 파일은 덮어쓰거나 지우지 않는다. 쓰는 순서는 생성 파일, 목록 파일, `.gitignore`다.
중간에 실패해도 다시 실행하면 행 3(내용이 이미 맞으면 목록만 등록)이 어긋남을 맞춘다.
"""
import os
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from . import compat, fsutil, manifest, wikigen
from .lint.core import git_env

CREATE = "생성"
UPDATE = "갱신"
REGISTER = "등록"
DELETE = "삭제"
NOTICE = "알림"
ADD = "추가"
ERROR = compat.ERROR

NEED_UPDATE = "플러그인 업데이트 필요: 더 새 플러그인이 쓴 파일이다. 플러그인을 업데이트한 뒤 다시 실행한다"
_GIT_CONFIG = ("-c", "color.ui=never", "-c", "diff.noprefix=false", "-c", "diff.relative=false")


def _git(root, *args):
    cmd = ["git", "-C", str(root), *_GIT_CONFIG, *args]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=git_env(), check=False, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(cmd, 127, "", type(exc).__name__)


def _uncommitted(root, rel):
    """(커밋하지 않은 변경이 있거나 알 수 없음, stderr에 쓸 줄)."""
    status = _git(root, "status", "--porcelain", "--", rel)
    if status.returncode != 0:
        return True, [f"{rel}: git 저장소가 아니거나 git을 실행할 수 없어 커밋 여부를 알 수 없다"]
    if not status.stdout.strip():
        return False, []
    diff = _git(root, "diff", "--no-color", "--no-ext-diff", "--", rel)
    lines = diff.stdout.splitlines() if diff.returncode == 0 else []
    return True, lines or [f"{rel}: 커밋하지 않은 변경(추적하지 않는 파일 포함): {status.stdout.strip()}"]


def _default_mode():
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def _write(path, data):
    """같은 폴더의 임시 파일에 쓴 뒤 os.replace로 바꾼다. 중간에 멈춰도 반쯤 쓴 파일이 남지 않는다."""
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


def _unsafe(root, path):
    """쓰거나 지우면 안 되는 경로면 이유, 아니면 None."""
    if os.path.islink(path):
        return "심볼릭 링크라 쓰지 않는다. 링크를 정리한 뒤 다시 실행한다"
    if not fsutil.inside(root, path.parent):
        return "폴더가 대상 저장소 밖을 가리킨다(심볼릭 링크). 링크를 정리한 뒤 다시 실행한다"
    if fsutil.exists(path) and not path.is_file():
        return "파일이 아니다. 치운 뒤 다시 실행한다"
    return None


def _prechecks(root, line):
    """쓰기 전에 전체를 멈출 문제를 본다. 문제는 line으로 오류 줄을 낸다. (설정, 목록 또는 None)."""
    cfg, problems = compat.load_config(root)
    for _, rel, msg in problems:
        line(ERROR, rel, msg)
    settings = None
    if cfg is not None:
        try:
            settings = wikigen.settings_from_config(cfg)
        except wikigen.WikiSettingsError as exc:
            line(ERROR, compat.CONFIG_FILE, f"wiki 설정 값의 형식이 틀렸다: {exc}. 설정을 고친 뒤 다시 실행한다")
    man = None
    reason = _unsafe(root, root / manifest.MANIFEST)
    if reason:
        line(ERROR, manifest.MANIFEST, reason)
    else:
        try:
            man = manifest.load(root)
        except manifest.ManifestError as exc:
            line(ERROR, manifest.MANIFEST, f"목록 파일을 읽을 수 없다: {exc}. git에서 되살리거나, 지운 뒤 다시 실행하면 "
                                            "내용이 맞는 생성 파일을 다시 등록한다")
        else:
            if man is not None and man.version > manifest.MANIFEST_VERSION:
                line(ERROR, manifest.MANIFEST, f"manifest_version {man.version}은 이 플러그인이 모르는 형식이다. "
                                                "플러그인 업데이트 필요")
    return settings, man


def run(root, dry_run=False, force=False):
    """sync를 실행한다. (stdout 줄, stderr 줄). stdout 줄은 "<종류>\\t<경로>\\t<메시지>"."""
    root = Path(root)
    out, err = [], []

    def line(kind, rel, msg):
        out.append(f"{kind}\t{rel}\t{msg}")

    settings, man = _prechecks(root, line)
    if out:  # 설정·목록 파일 문제, 행 0: 아무것도 쓰지 않는다
        return out, err

    version = compat.plugin_version()
    fp = wikigen.fingerprint(settings)
    generated = wikigen.generate(settings)
    files = {k: dict(v) for k, v in man.files.items()} if man else {}
    changed = False

    for rel, data in generated.items():
        path = root / rel
        entry = files.get(rel)
        reason = _unsafe(root, path)
        if reason:
            line(ERROR, rel, reason)
            continue
        # 행 1
        if entry is not None and compat.is_newer(entry.get("plugin_version"), version):
            line(ERROR, rel, NEED_UPDATE)
            continue
        want = dict(entry or {})
        want.update(plugin_version=version, sha256=manifest.lf_sha256(data))
        if rel in wikigen.CONFIG_DEPENDENT:
            want["config_sha256"] = fp
        # 행 2
        if not fsutil.exists(path):
            kind, msg = CREATE, "생성 파일을 만든다"
        else:
            try:
                current = path.read_bytes()
            except OSError as exc:
                line(ERROR, rel, f"읽을 수 없다: {type(exc).__name__}")
                continue
            if current.replace(b"\r\n", b"\n") == data:
                # 행 3: 내용이 이미 맞으면 출처를 따지지 않는다. 버전만 옛것이면 항목을 바꾸지 않는다
                stale = entry is None or entry.get("sha256") != want["sha256"] or \
                    (rel in wikigen.CONFIG_DEPENDENT and entry.get("config_sha256") != fp)
                if stale:
                    files[rel] = want
                    changed = True
                    line(REGISTER, rel, "내용이 이미 맞아 목록에만 등록한다")
                continue
            if entry is None:
                # 행 6
                line(ERROR, rel, "목록에 없는 파일(사용자 파일)이라 쓰지 않는다(--force여도). 프로젝트 규칙은 "
                                 "conventions.local.md·templates.local/로 옮기고 이 파일을 지운 뒤 다시 실행한다")
                continue
            if entry.get("sha256") == manifest.lf_sha256(current):
                # 행 4
                kind, msg = UPDATE, "현재 플러그인과 설정으로 다시 만든다"
            elif not force:
                # 행 5
                line(ERROR, rel, "사람이 고친 생성 파일이라 쓰지 않는다. 고친 내용을 conventions.local.md 등으로 옮긴 뒤 "
                                 "커밋하고 --force로 다시 실행한다")
                continue
            else:
                dirty, diff = _uncommitted(root, rel)
                if dirty:
                    line(ERROR, rel, "커밋하지 않은 변경이 있어 --force여도 쓰지 않는다(diff는 stderr). 커밋하거나 되돌린 뒤 "
                                     "다시 실행한다")
                    err.extend(diff)
                    continue
                kind, msg = UPDATE, "--force: 사람이 고친 내용(커밋됨)을 덮어쓴다"
        if not dry_run:
            try:
                _write(path, data)
            except OSError as exc:
                line(ERROR, rel, f"쓸 수 없다: {type(exc).__name__}. 문제를 고친 뒤 다시 실행한다")
                continue
        files[rel] = want
        changed = True
        line(kind, rel, msg)

    for raw in wikigen.retired():
        rel = unicodedata.normalize("NFC", raw)
        entry = files.get(rel)
        if entry is None or rel in generated:
            continue
        path = root / rel
        if compat.is_newer(entry.get("plugin_version"), version):
            line(NOTICE, rel, "은퇴한 생성 파일이지만 더 새 플러그인이 쓴 것이라 지우지 않는다")
            continue
        if not fsutil.exists(path):
            del files[rel]
            changed = True
            line(DELETE, rel, "은퇴한 생성 파일이 이미 없어 목록에서만 뺀다")
            continue
        reason = _unsafe(root, path)
        try:
            same = reason is None and manifest.lf_sha256(path.read_bytes()) == entry.get("sha256")
        except OSError:
            same = False
        if not same:
            line(NOTICE, rel, reason or "은퇴한 생성 파일이지만 사람이 고쳐서 남긴다. 필요 없으면 지운다. "
                                        "다음 sync가 목록에서 뺀다")
            continue
        if not dry_run:
            try:
                path.unlink()
            except OSError as exc:
                line(ERROR, rel, f"지울 수 없다: {type(exc).__name__}")
                continue
        del files[rel]
        changed = True
        line(DELETE, rel, "은퇴한 생성 파일을 지운다")

    if changed:
        new = manifest.Manifest(manifest.MANIFEST_VERSION, files, dict(man.extra) if man else {})
        try:
            if not dry_run:
                _write(root / manifest.MANIFEST, manifest.dumps(new).encode("utf-8"))
            if man is None:
                line(CREATE, manifest.MANIFEST, "목록 파일을 만든다")
        except OSError as exc:
            line(ERROR, manifest.MANIFEST, f"쓸 수 없다: {type(exc).__name__}. 다시 실행하면 내용이 맞는 파일을 등록한다")

    if settings.needs_private_dir:
        ignored = fsutil.is_ignored(root, wikigen.PRIVATE_DIR + "x")
        if ignored is None:
            ignored = fsutil.listed(root, wikigen.PRIVATE_DIR)
        if not ignored:
            try:
                if (root / fsutil.GITIGNORE).is_symlink():
                    raise OSError(f"{fsutil.GITIGNORE}가 심볼릭 링크다")
                if not dry_run:
                    fsutil.append_gitignore(root, [wikigen.PRIVATE_DIR])
                line(ADD, fsutil.GITIGNORE, wikigen.PRIVATE_DIR)
            except OSError as exc:
                line(ERROR, fsutil.GITIGNORE, f"{wikigen.PRIVATE_DIR} 줄을 더할 수 없다: {exc}. 직접 더한다")
    return out, err
