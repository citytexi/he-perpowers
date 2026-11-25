"""대상 저장소 초기화.

없는 파일만 만든다. 이미 있는 파일은 내용을 읽지도 고치지도 않는다.
예외는 `.gitignore` 하나로, 빠진 줄만 끝에 더한다.
그래서 init을 다시 실행하거나 플러그인을 업데이트한 뒤 실행해도 대상 저장소의 설정과 데이터는 바뀌지 않는다.
"""
import re
import shutil
import subprocess
from pathlib import Path

from . import compat

TEMPLATES = compat.PLUGIN_ROOT / "templates" / "target"
REGISTRY_FILE = "screen-ids.yaml"

APP_RE = re.compile(r"^[a-z][a-z0-9-]*$")
PREFIX_RE = re.compile(r"^[A-Z]{1,3}$")


class InitError(Exception):
    pass


def detect_base_ref(root):
    """원격 기본 브랜치(origin/HEAD)를 찾는다. 못 찾으면 origin/main."""
    try:
        out = subprocess.run(
            ["git", "-C", str(root), "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return "origin/main"
    ref = out.stdout.strip()
    return ref or "origin/main"


def config_text(app, prefixes, base_ref, commit_build, privacy_policy):
    plist = ", ".join(prefixes)
    return (
        "# screen-spec 설정. 키의 뜻: docs/screen-spec/install.md, docs/screen-spec/storage-rules.md §1\n"
        f"config_version: {compat.CONFIG_VERSION}\n"
        "apps:\n"
        f"  {app}:\n"
        f"    id_prefixes: [{plist}]\n"
        "build:\n"
        f"  commit: {'true' if commit_build else 'false'}\n"
        "lint:\n"
        f"  base_ref: {base_ref}\n"
        "wiki:\n"
        f"  privacy_policy: {'true' if privacy_policy else 'false'}\n"
    )


REGISTRY_TEXT = (
    "# 화면 ID 등록부. 형식: docs/screen-spec/storage-rules.md §2\n"
    "# 예: A-001: {name: 스플래시, app: sample}\n"
    "{}\n"
)


def validate(app, prefixes):
    if not APP_RE.match(app):
        raise InitError(f"앱 이름 {app!r}은 소문자 영문으로 시작하고 소문자 영문, 숫자, 하이픈만 쓴다")
    if not prefixes:
        raise InitError("화면 ID 접두사를 하나 이상 준다")
    for p in prefixes:
        if not PREFIX_RE.match(p):
            raise InitError(f"접두사 {p!r}는 대문자 영문 1~3자다")
    if len(set(prefixes)) != len(prefixes):
        raise InitError("같은 접두사를 두 번 줬다")


def plan(root, app, prefixes, base_ref=None, commit_build=False, privacy_policy=False):
    """만들 파일 목록을 계산한다. (상대경로, 내용 또는 복사할 원본 Path) 목록과 .gitignore에 더할 줄을 돌려준다."""
    root = Path(root)
    validate(app, prefixes)
    creates = []
    if not (root / compat.CONFIG_FILE).exists():
        creates.append((compat.CONFIG_FILE, config_text(
            app, prefixes, base_ref or detect_base_ref(root), commit_build, privacy_policy)))
    if not (root / REGISTRY_FILE).exists():
        creates.append((REGISTRY_FILE, REGISTRY_TEXT))
    for src in sorted(TEMPLATES.rglob("*")):
        if src.is_file():
            rel = src.relative_to(TEMPLATES).as_posix()
            if not (root / rel).exists():
                creates.append((rel, src))
    ignore_lines = [] if commit_build else ["build/screens/"]
    gitignore = root / ".gitignore"
    existing = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.exists() else []
    ignore_add = [line for line in ignore_lines if line not in existing]
    return creates, ignore_add


def apply(root, creates, ignore_add):
    root = Path(root)
    for rel, content in creates:
        dest = root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copyfile(content, dest)
        else:
            dest.write_text(content, encoding="utf-8")
    if ignore_add:
        gitignore = root / ".gitignore"
        old = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
        prefix = "" if not old or old.endswith("\n") else "\n"
        block = "# screen-spec\n" + "".join(line + "\n" for line in ignore_add)
        gitignore.write_text(old + prefix + block, encoding="utf-8")


def run(root, app, prefixes, base_ref=None, commit_build=False, privacy_policy=False, dry_run=False):
    """초기화를 실행하고 보고할 줄 목록을 돌려준다."""
    root = Path(root)
    creates, ignore_add = plan(root, app, prefixes, base_ref, commit_build, privacy_policy)
    lines = []
    created = {rel for rel, _ in creates}
    for rel in [compat.CONFIG_FILE, REGISTRY_FILE]:
        if rel not in created:
            lines.append(f"유지\t{rel}\t이미 있어서 그대로 둔다")
    for rel, _ in creates:
        lines.append(f"생성\t{rel}")
    for line in ignore_add:
        lines.append(f"추가\t.gitignore\t{line}")
    if compat.CONFIG_FILE not in created:
        lines.append(f"알림\t{compat.CONFIG_FILE}\t설정을 바꾸려면 파일을 직접 고친다. init은 기존 설정을 덮어쓰지 않는다")
    if not dry_run:
        apply(root, creates, ignore_add)
    return lines
