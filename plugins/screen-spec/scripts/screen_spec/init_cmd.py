"""대상 저장소 초기화.

없는 파일만 만든다. 이미 있는 파일은 고치지 않는다. 예외는 `.gitignore` 하나로, 빠진 줄만 끝에 더한다.
그래서 init을 다시 실행하거나 플러그인을 업데이트한 뒤 실행해도 대상 저장소의 설정과 데이터는 바뀌지 않는다.

설정 파일은 가장 마지막에 쓴다. 설정 파일이 있으면 초기화가 끝난 것으로 본다.
"""
import os
import re
import subprocess
import unicodedata
from pathlib import Path

from . import compat, yamlio

TEMPLATES = compat.PLUGIN_ROOT / "templates" / "target"
REGISTRY_FILE = "screen-ids.yaml"
BUILD_IGNORE = "build/screens/"

APP_RE = re.compile(r"[a-z][a-z0-9-]*")
PREFIX_RE = re.compile(r"[A-Z]{1,3}")
BASE_REF_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
# YAML 1.1이 참·거짓·빈 값으로 읽는 단어. 따옴표 없이 쓰는 사람이나 도구가 있어도 깨지지 않게 이름으로 쓰지 않는다.
YAML_WORDS = {"y", "n", "yes", "no", "on", "off", "true", "false", "null"}


class InitError(Exception):
    pass


def _git(root, *args, timeout=15):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=False, timeout=timeout, env=env)


def detect_base_ref(root):
    """원격 기본 브랜치를 찾는다. (ref, 출처)를 돌려준다."""
    try:
        out = _git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip(), "origin/HEAD"
        out = _git(root, "ls-remote", "--symref", "origin", "HEAD")
        for line in out.stdout.splitlines():
            if line.startswith("ref: refs/heads/") and line.endswith("\tHEAD"):
                return "origin/" + line[len("ref: refs/heads/"):-len("\tHEAD")], "원격 HEAD"
    except (OSError, subprocess.TimeoutExpired):
        return "origin/main", "git을 실행할 수 없어 기본값"
    return "origin/main", "원격 기본 브랜치를 찾지 못해 기본값"


def validate(app, prefixes, base_ref):
    if not APP_RE.fullmatch(app) or app in YAML_WORDS:
        raise InitError(f"앱 이름 {app!r}은 소문자 영문으로 시작하고 소문자 영문, 숫자, 하이픈만 쓴다. "
                        f"{', '.join(sorted(YAML_WORDS))}는 쓰지 않는다")
    if not prefixes:
        raise InitError("화면 ID 접두사를 하나 이상 준다")
    for p in prefixes:
        if not PREFIX_RE.fullmatch(p) or p.lower() in YAML_WORDS:
            raise InitError(f"접두사 {p!r}는 대문자 영문 1~3자다. YES, NO, ON, OFF, Y, N은 쓰지 않는다")
    if len(set(prefixes)) != len(prefixes):
        raise InitError("같은 접두사를 두 번 줬다")
    if base_ref is not None and (not BASE_REF_RE.fullmatch(base_ref) or ".." in base_ref
                                 or base_ref.endswith(("/", ".lock"))):
        raise InitError(f"base_ref {base_ref!r}는 git ref 이름이 아니다(예: origin/develop)")


def normalize_impl_paths(paths):
    """impl_paths 값을 NFC, 앞 `./`·`/` 없음, 끝 `/` 하나로 맞추고 중복을 없애 정렬한다."""
    out = set()
    for raw in paths:
        s = unicodedata.normalize("NFC", raw)
        if any(ord(c) < 32 or ord(c) == 127 for c in s):
            raise InitError(f"impl_path {raw!r}에 제어 문자가 있다")
        if not s.strip() or s != s.strip():
            raise InitError(f"impl_path {raw!r}는 비었거나 앞뒤에 공백이 있다")
        while s.startswith("./"):
            s = s[2:]
        parts = [x for x in s.split("/") if x]
        if not parts or any(x in (".", "..") for x in parts):
            raise InitError(f"impl_path {raw!r}는 저장소 안의 폴더 경로가 아니다(빈 값, `.`, `..` 조각은 쓰지 않는다)")
        out.add("/".join(parts) + "/")
    return sorted(out)


def config_text(app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths):
    q = yamlio.quote
    return (
        "# screen-spec 설정. 키의 뜻: 플러그인 문서 docs/install.md, docs/storage-rules.md §1\n"
        f"config_version: {compat.CONFIG_VERSION}\n"
        "apps:\n"
        f"  {q(app)}:\n"
        f"    id_prefixes: [{', '.join(q(p) for p in prefixes)}]\n"
        "build:\n"
        f"  commit: {'true' if commit_build else 'false'}\n"
        "lint:\n"
        f"  base_ref: {q(base_ref)}\n"
        "wiki:\n"
        f"  impl_paths: [{', '.join(q(p) for p in impl_paths)}]\n"
        f"  private_pages: {'true' if private_pages else 'false'}\n"
        f"  mask_names: {'true' if mask_names else 'false'}\n"
    )


def expected_config(app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths):
    return {
        "config_version": compat.CONFIG_VERSION,
        "apps": {app: {"id_prefixes": list(prefixes)}},
        "build": {"commit": commit_build},
        "lint": {"base_ref": base_ref},
        "wiki": {"impl_paths": list(impl_paths), "private_pages": private_pages, "mask_names": mask_names},
    }


REGISTRY_TEXT = (
    "# 화면 ID 등록부. 형식: 플러그인 문서 docs/storage-rules.md §2\n"
    "# 예: A-001: {name: 스플래시, app: sample}\n"
    "{}\n"
)


def _exists(path):
    """끊어진 심볼릭 링크도 있는 것으로 본다. 링크를 따라가 다른 곳에 쓰지 않기 위해서다."""
    return os.path.lexists(path)


def _inside(root, path):
    try:
        Path(os.path.realpath(path)).relative_to(os.path.realpath(root))
        return True
    except ValueError:
        return False


def _ignored_already(root, lines):
    """build/screens/ 가 이미 무시되는지. git이 있으면 git으로, 없으면 줄 비교로 판단한다."""
    try:
        out = _git(root, "check-ignore", "-q", "--no-index", BUILD_IGNORE + "x")
        if out.returncode in (0, 1):
            return out.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        pass
    normalized = {line.strip().lstrip("/").rstrip("/") for line in lines}
    return bool({"build/screens", "build"} & normalized)


def _show(value):
    return str(value).lower() if isinstance(value, bool) else repr(value)


class Plan:
    def __init__(self):
        self.creates = []      # (상대경로, 내용 str 또는 복사할 원본 Path)
        self.config = None     # (상대경로, 내용) — 가장 마지막에 쓴다
        self.ignore_add = []
        self.newline = "\n"
        self.lines = []


def plan(root, app, prefixes, base_ref=None, commit_build=False, private_pages=False, mask_names=False,
         impl_paths=()):
    root = Path(root)
    validate(app, prefixes, base_ref)
    impl_paths = normalize_impl_paths(impl_paths)
    if not root.is_dir():
        raise InitError(f"대상 폴더 {root}가 없거나 폴더가 아니다")
    if not TEMPLATES.is_dir():
        raise InitError(f"플러그인 템플릿 폴더 {TEMPLATES}가 없다. 플러그인을 다시 설치한다")
    p = Plan()

    for src in sorted(TEMPLATES.rglob("*")):
        if src.is_file():
            rel = src.relative_to(TEMPLATES).as_posix()
            if _exists(root / rel):
                continue
            p.creates.append((rel, src))
    if _exists(root / REGISTRY_FILE):
        p.lines.append(f"유지\t{REGISTRY_FILE}\t이미 있어서 그대로 둔다")
    else:
        p.creates.append((REGISTRY_FILE, REGISTRY_TEXT))

    if _exists(root / compat.CONFIG_FILE):
        p.lines.append(f"유지\t{compat.CONFIG_FILE}\t이미 있어서 그대로 둔다. 값을 바꾸려면 파일을 직접 고친다")
        cfg, _ = compat.load_config(root)
        commit = cfg.get("build", {}).get("commit") if isinstance(cfg, dict) and isinstance(cfg.get("build"), dict) else None
        if not isinstance(commit, bool):
            p.lines.append("알림\t.gitignore\t기존 설정의 build.commit을 읽을 수 없어 .gitignore를 건드리지 않는다")
            commit_build = True
        elif commit != commit_build:
            p.lines.append(f"알림\t{compat.CONFIG_FILE}\t옵션 대신 기존 설정의 build.commit={str(commit).lower()}을 따른다")
            commit_build = commit
        wiki = cfg.get("wiki") if isinstance(cfg, dict) else None
        if not isinstance(wiki, dict):
            wiki = {}
        raw_paths = wiki.get("impl_paths", [])
        try:
            # 목록이 아니면(문자열 등) 글자 단위로 돌지 않고 "다르다"로 본다
            have_paths = normalize_impl_paths(raw_paths) if isinstance(raw_paths, list) else None
        except (InitError, TypeError, AttributeError):
            have_paths = None
        have = (have_paths, wiki.get("private_pages", False), wiki.get("mask_names", False))
        if have != (impl_paths, private_pages, mask_names):
            shown = "[" + ", ".join(have_paths) + "]" if have_paths is not None else repr(raw_paths)
            p.lines.append(f"알림\t{compat.CONFIG_FILE}\t옵션 대신 기존 설정의 wiki 값을 따른다"
                           f"(impl_paths={shown}, private_pages={_show(have[1])}, mask_names={_show(have[2])})")
        if "privacy_policy" in wiki:
            p.lines.append(f"알림\t{compat.CONFIG_FILE}\twiki.privacy_policy는 없어진 키다. "
                           "wiki.private_pages, wiki.mask_names로 옮긴다")
    else:
        if base_ref is None:
            base_ref, source = detect_base_ref(root)
            p.lines.append(f"감지\tlint.base_ref\t{base_ref}\t{source}")
        else:
            p.lines.append(f"지정\tlint.base_ref\t{base_ref}")
        text = config_text(app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths)
        if yamlio.load_text(text) != expected_config(app, prefixes, base_ref, commit_build, private_pages, mask_names,
                                                       impl_paths):
            raise InitError("만든 설정이 입력과 다르게 읽힌다. 플러그인 저장소에 이슈를 연다")
        p.config = (compat.CONFIG_FILE, text)

    if not commit_build:
        gitignore = root / ".gitignore"
        raw = gitignore.read_bytes() if gitignore.is_file() else b""
        old = raw.decode("utf-8", errors="surrogateescape")
        if "\r\n" in old:
            p.newline = "\r\n"
        if not _ignored_already(root, old.splitlines()):
            p.ignore_add.append(BUILD_IGNORE)

    for rel in [r for r, _ in p.creates] + ([p.config[0]] if p.config else []) + \
               ([".gitignore"] if p.ignore_add else []):
        if not _inside(root, (root / rel).parent):
            raise InitError(f"{rel}의 폴더가 대상 저장소 밖을 가리킨다(심볼릭 링크). 링크를 정리한 뒤 다시 실행한다")
    if p.ignore_add and (root / ".gitignore").is_symlink():
        raise InitError(".gitignore가 심볼릭 링크다. 링크를 정리한 뒤 다시 실행한다")
    return p


def _create(dest, content):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, Path):
        data = content.read_bytes()
    else:
        data = content.encode("utf-8")
    with open(dest, "xb") as f:  # 그 사이에 생긴 파일은 덮어쓰지 않는다
        f.write(data)


def apply(root, p):
    root = Path(root)
    try:
        for rel, content in p.creates:
            _create(root / rel, content)
        if p.ignore_add:
            gitignore = root / ".gitignore"
            old = gitignore.read_bytes().decode("utf-8", errors="surrogateescape") if gitignore.is_file() else ""
            nl = p.newline
            prefix = "" if not old or old.endswith("\n") else nl
            block = "# screen-spec" + nl + "".join(line + nl for line in p.ignore_add)
            gitignore.write_bytes((old + prefix + block).encode("utf-8", errors="surrogateescape"))
        if p.config:
            _create(root / p.config[0], p.config[1])
    except FileExistsError as exc:
        raise InitError(f"{exc.filename}가 실행 중에 생겼다. 다른 init이 동시에 돌았는지 확인하고 다시 실행한다")
    except OSError as exc:
        raise InitError(f"파일을 쓸 수 없다: {yamlio.error_line(exc)}. 문제를 고친 뒤 다시 실행한다. "
                        "설정 파일은 마지막에 쓰므로 다시 실행하면 빠진 것만 만든다")


def run(root, app, prefixes, base_ref=None, commit_build=False, private_pages=False, mask_names=False,
        impl_paths=(), dry_run=False):
    """초기화를 실행하고 보고할 줄 목록을 돌려준다."""
    root = Path(root)
    p = plan(root, app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths)
    lines = list(p.lines)
    for rel, _ in p.creates:
        lines.append(f"생성\t{rel}")
    for line in p.ignore_add:
        lines.append(f"추가\t.gitignore\t{line}")
    if p.config:
        lines.append(f"생성\t{p.config[0]}")
    if not dry_run:
        apply(root, p)
    return lines
