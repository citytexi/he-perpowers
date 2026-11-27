"""`screen-spec sync`: 위키 생성 파일을 현재 플러그인과 설정에 맞춘다.

다루는 것은 생성 파일, 목록 파일(wiki/.screen-spec-generated.yaml), `.gitignore`의 `wiki/personal-private/` 줄뿐이다.
생성 파일마다 설계 5.2 동작 표의 행 0~6을 위에서부터 적용한다. 목록에 없는 파일, 사람이 고친 파일,
더 새 플러그인이 쓴 파일은 덮어쓰거나 지우지 않는다. 쓰는 순서는 생성 파일, 목록 파일, `.gitignore`다.
중간에 실패해도 다시 실행하면 행 3(내용이 이미 맞으면 목록만 등록)이 어긋남을 맞춘다.
"""
import os
import subprocess
import unicodedata
from pathlib import Path

from . import compat, fsutil, manifest, wikigen
from .gitenv import git_env

CREATE = "생성"
UPDATE = "갱신"
REGISTER = "등록"
DELETE = "삭제"
NOTICE = "알림"
ADD = "추가"
ERROR = compat.ERROR

NEED_UPDATE = "플러그인 업데이트 필요: 더 새 플러그인이 쓴 파일이다. 플러그인을 업데이트한 뒤 다시 실행한다"
# 출력 모양과 판정을 바꾸는 사용자 설정을 끈다. fsmonitor가 낡으면 status가 변경을 놓친다
_GIT_CONFIG = ("-c", "color.ui=never", "-c", "diff.noprefix=false", "-c", "diff.relative=false",
               "-c", "core.fsmonitor=false")


def _git(root, *args, text=True):
    cmd = ["git", "-C", str(root), *_GIT_CONFIG, *args]
    kw = {"text": True, "encoding": "utf-8", "errors": "replace"} if text else {}
    try:
        return subprocess.run(cmd, capture_output=True, env=git_env(), check=False, timeout=15, **kw)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(cmd, 127, "" if text else b"", type(exc).__name__)


def _uncommitted(root, rel, current):
    """(덮어쓰면 안 되는가, stderr에 쓸 줄). current는 작업 트리 파일의 지금 바이트다.

    덮어써도 되는 것은 추적되는 파일이고 지금 내용(LF 기준)이 HEAD에 커밋된 내용과 같을 때뿐이다. 그때만 git에서 되살릴 수 있다.
    git status는 assume-unchanged·skip-worktree·core.ignoreStat·낡은 fsmonitor에서 변경을 놓치므로 판정에 쓰지 않고
    이유를 고르는 데만 쓴다.
    """
    probe = _git(root, "rev-parse", "--is-inside-work-tree")
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        return True, [f"{rel}: git 저장소가 아니거나 git을 실행할 수 없어 커밋 여부를 알 수 없다"]
    if _git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").returncode != 0:
        return True, [f"{rel}: 커밋이 아직 없어 이 파일은 git에서 되살릴 수 없다"]
    tracked = _git(root, "ls-files", "-z", "--", rel)
    head = _git(root, "cat-file", "blob", f"HEAD:./{rel}", text=False)
    if tracked.returncode == 0 and tracked.stdout.strip("\0") and head.returncode == 0 and \
            head.stdout.replace(b"\r\n", b"\n") == current.replace(b"\r\n", b"\n"):
        return False, []
    # 이유 고르기. -unormal은 사용자 설정 status.showUntrackedFiles=no와 --ignored가 부딪혀 git이 멈추는 것을 막는다
    status = _git(root, "status", "--porcelain", "-unormal", "--ignored=matching", "--", rel)
    state = status.stdout.strip() if status.returncode == 0 else ""
    if state.startswith("!!"):
        return True, [f"{rel}: .gitignore로 무시되어 git에 커밋되지 않은 파일이다: {state}"]
    if state.startswith("??") or tracked.returncode == 0 and not tracked.stdout.strip("\0"):
        return True, [f"{rel}: git이 추적하지 않아 커밋되지 않은 파일이다" + (f": {state}" if state else "")]
    if head.returncode != 0:
        return True, [f"{rel}: HEAD에 커밋되지 않은 파일이다" + (f": {state}" if state else "")]
    diff = _git(root, "diff", "--no-color", "--no-ext-diff", "--no-textconv", "HEAD", "--", rel)
    lines = diff.stdout.splitlines() if diff.returncode == 0 else []
    return True, lines or [f"{rel}: 작업 트리 내용이 HEAD에 커밋된 내용과 다르다(git status에 보이지 않는 변경일 수 있다"
                           f": assume-unchanged·skip-worktree 등)" + (f": {state}" if state else "")]


def _unsafe(root, path):
    """쓰거나 지우면 안 되는 경로면 이유, 아니면 None."""
    bad = fsutil.bad_parent(root, path.relative_to(root).as_posix())
    if bad is not None:
        return f"상위 폴더 {bad[0]}가 {bad[1]}. 일반 폴더로 바꾼 뒤 다시 실행한다"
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
            if man is not None and man.newer:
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
        if manifest.written_by_newer(entry, version):
            line(ERROR, rel, manifest.UNREADABLE_VERSION if manifest.version_unreadable(entry) else NEED_UPDATE)
            continue
        want = manifest.written_entry(entry, data, version, wikigen.config_sha256_for(rel, fp))
        entry = manifest.live(entry)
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
                line(ERROR, rel, f"사람이 고친 생성 파일이라 쓰지 않는다. {manifest.hand_edited_fix(rel)}")
                continue
            else:
                dirty, diff = _uncommitted(root, rel, current)
                if dirty:
                    line(ERROR, rel, "커밋하지 않은 변경이 있거나 커밋되지 않은 파일(추적하지 않음·무시됨)이라 --force여도 "
                                     "쓰지 않는다(자세한 내용은 stderr). 커밋하거나 되돌린 뒤 다시 실행한다")
                    err.extend(diff)
                    continue
                kind, msg = UPDATE, "--force: 사람이 고친 내용(커밋됨)을 덮어쓴다"
        if not dry_run:
            try:
                fsutil.replace_write(path, data)
            except OSError as exc:
                line(ERROR, rel, f"쓸 수 없다: {type(exc).__name__}. 문제를 고친 뒤 다시 실행한다")
                continue
        files[rel] = want
        changed = True
        line(kind, rel, msg)

    for raw in wikigen.retired():
        rel = unicodedata.normalize("NFC", raw)
        entry = files.get(rel)
        if entry is None or rel in generated or manifest.is_tombstone(entry):
            continue
        path = root / rel
        if manifest.written_by_newer(entry, version):
            line(NOTICE, rel, f"은퇴한 생성 파일이지만 지우지 않는다. {manifest.UNREADABLE_VERSION}"
                 if manifest.version_unreadable(entry) else "은퇴한 생성 파일이지만 더 새 플러그인이 쓴 것이라 지우지 않는다")
            continue
        if not fsutil.exists(path):
            files[rel] = manifest.tombstone(version)
            changed = True
            line(DELETE, rel, "은퇴한 생성 파일이 이미 없어 목록 항목만 묘비로 바꾼다")
            continue
        reason = _unsafe(root, path)
        try:
            same = reason is None and manifest.lf_sha256(path.read_bytes()) == entry.get("sha256")
        except OSError:
            same = False
        if not same:
            line(NOTICE, rel, reason or "은퇴한 생성 파일이지만 사람이 고쳐서 남긴다. 필요 없으면 지운다. "
                                        "다음 sync가 목록 항목을 묘비로 바꾼다")
            continue
        if not dry_run:
            try:
                path.unlink()
            except OSError as exc:
                line(ERROR, rel, f"지울 수 없다: {type(exc).__name__}")
                continue
        # 항목을 지우지 않고 묘비로 남긴다. 지우면 그 파일을 아직 만드는 옛 플러그인의 sync가 파일을 되살린다
        files[rel] = manifest.tombstone(version)
        changed = True
        line(DELETE, rel, "은퇴한 생성 파일을 지운다(목록에는 묘비 항목을 남긴다)")

    if changed:
        new = manifest.Manifest(manifest.MANIFEST_VERSION, files, dict(man.extra) if man else {})
        try:
            if not dry_run:
                fsutil.replace_write(root / manifest.MANIFEST, manifest.dumps(new).encode("utf-8"))
            if man is None:
                line(CREATE, manifest.MANIFEST, "목록 파일을 만든다")
        except OSError as exc:
            line(ERROR, manifest.MANIFEST, f"쓸 수 없다: {type(exc).__name__}. 다시 실행하면 내용이 맞는 파일을 등록한다")

    if settings.needs_private_dir:
        if not fsutil.ignored(root, wikigen.PRIVATE_DIR):
            try:
                if (root / fsutil.GITIGNORE).is_symlink():
                    raise OSError(f"{fsutil.GITIGNORE}가 심볼릭 링크다")
                if not dry_run:
                    fsutil.append_gitignore(root, [wikigen.PRIVATE_DIR])
                line(ADD, fsutil.GITIGNORE, wikigen.PRIVATE_DIR)
            except OSError as exc:
                line(ERROR, fsutil.GITIGNORE, f"{wikigen.PRIVATE_DIR} 줄을 더할 수 없다: {exc}. 직접 더한다")
    return out, err
