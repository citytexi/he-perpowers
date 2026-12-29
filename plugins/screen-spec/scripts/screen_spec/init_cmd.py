"""대상 저장소 초기화.

없는 파일만 만든다. 이미 있는 파일은 고치지 않는다. 예외는 둘이다. `.gitignore`에는 빠진 줄만 끝에 더하고,
위키 생성 목록 파일(wiki/.screen-spec-generated.yaml)에는 이번에 새로 만든 생성 파일의 항목만 더한다.
그래서 init을 다시 실행하거나 플러그인을 업데이트한 뒤 실행해도 대상 저장소의 설정과 데이터는 바뀌지 않는다.

쓰는 순서는 소유 파일, 생성 파일, 목록 파일, `.gitignore`, 설정 파일이다.
설정 파일은 가장 마지막에 쓴다. 설정 파일이 있으면 초기화가 끝난 것으로 본다.
"""
import os
import re
import subprocess
from datetime import date
from pathlib import Path

from . import compat, fsutil, manifest, wikigen, yamlio
from .gitenv import git_env

TEMPLATES = compat.PLUGIN_ROOT / "templates" / "target"
REGISTRY_FILE = "screen-ids.yaml"
BUILD_IGNORE = "build/screens/"
TODAY_MARK = b"__TODAY__"

APP_RE = re.compile(r"[a-z][a-z0-9-]*")
PREFIX_RE = re.compile(r"[A-Z]{1,3}")
BASE_REF_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
# YAML 1.1이 참·거짓·빈 값으로 읽는 단어. 따옴표 없이 쓰는 사람이나 도구가 있어도 깨지지 않게 이름으로 쓰지 않는다.
YAML_WORDS = {"y", "n", "yes", "no", "on", "off", "true", "false", "null"}


class InitError(Exception):
    pass


def _git(root, *args, timeout=15):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=False, timeout=timeout, env=git_env())


_SSH_BATCH = "ssh -o BatchMode=yes"


def _ssh_args(root):
    """ls-remote에 붙일 `-c core.sshCommand=…`. 사용자가 ssh를 정했으면(GIT_SSH, GIT_SSH_COMMAND, core.sshCommand) 빈 목록.

    ssh가 암호·호스트 키 확인을 묻다 멈추지 않게 한다. 사용자 설정은 덮지 않는다.
    """
    if os.environ.get("GIT_SSH") or os.environ.get("GIT_SSH_COMMAND"):
        return []
    try:
        out = _git(root, "config", "--get", "core.sshCommand")
    except (OSError, subprocess.TimeoutExpired):
        return []
    if out.returncode == 0 and out.stdout.strip():
        return []
    return ["-c", f"core.sshCommand={_SSH_BATCH}"]


def detect_base_ref(root):
    """원격 기본 브랜치를 찾는다. (ref, 출처)를 돌려준다."""
    try:
        out = _git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip(), "origin/HEAD"
        out = _git(root, *_ssh_args(root), "ls-remote", "--symref", "origin", "HEAD")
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
    try:
        return wikigen.normalize_impl_paths(paths)
    except wikigen.WikiSettingsError as exc:
        raise InitError(str(exc)) from None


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


_exists = fsutil.exists
_inside = fsutil.inside


def _show(value):
    return str(value).lower() if isinstance(value, bool) else repr(value)


def _today():
    return date.today().isoformat()


def _owned_content(src):
    """소유 파일 내용. `.md`는 `__TODAY__`를 init 실행일로 바꾸고, 다른 파일은 원본을 그대로 복사한다."""
    if src.suffix != ".md":
        return src
    return src.read_bytes().replace(TODAY_MARK, _today().encode("ascii"))


class Plan:
    def __init__(self):
        self.creates = []      # 소유 파일: (상대경로, 내용 str·bytes 또는 복사할 원본 Path)
        self.generated = []    # 생성 파일: (상대경로, 내용 bytes)
        self.manifest = None   # (목록 파일 Manifest, 새로 만드는가). 바뀐 항목이 있을 때만
        self.config = None     # (상대경로, 내용) — 가장 마지막에 쓴다
        self.ignore_add = []
        self.lines = []


def _wiki_settings(p, cfg, new_config):
    """생성 입력. 새 설정을 쓰면 그 값, 기존 설정이 있으면 그 wiki 값. 읽을 수 없으면 알림을 내고 None."""
    if new_config is not None:
        return new_config
    if not isinstance(cfg, dict):
        p.lines.append("알림\twiki/\t설정 파일을 읽을 수 없어 위키 생성 파일을 만들지 않는다. "
                       "설정을 고친 뒤 실행한다: screen-spec sync")
        return None
    try:
        return wikigen.settings_from_config(cfg)
    except wikigen.WikiSettingsError as exc:
        p.lines.append(f"알림\twiki/\twiki 설정 값의 형식이 틀려 위키 생성 파일을 만들지 않는다({exc}). "
                       "설정을 고친 뒤 실행한다: screen-spec sync")
        return None


def _plan_generated(root, p, settings):
    """없는 생성 파일만 만들고(설계 5.2 행 2), 목록 파일에는 그 항목만 더한다."""
    rel_man = manifest.MANIFEST
    path = root / rel_man
    if fsutil.bad_parent(root, rel_man) is not None or os.path.islink(path) or (_exists(path) and not path.is_file()):
        p.lines.append(f"알림\t{rel_man}\t목록 파일이 심볼릭 링크이거나 파일이 아니어서 위키 생성 파일을 만들지 않는다. "
                       "치운 뒤 실행한다: screen-spec sync")
        return
    try:
        man = manifest.load(root)
    except manifest.ManifestError as exc:
        p.lines.append(f"알림\t{rel_man}\t목록 파일을 읽을 수 없어 위키 생성 파일을 만들지 않는다: {exc}. "
                       "git에서 되살리거나 지운 뒤 실행한다: screen-spec sync")
        return
    if man is not None and man.newer:
        p.lines.append(f"알림\t{rel_man}\tmanifest_version {man.version}은 이 플러그인이 모르는 형식이라 "
                       "위키 생성 파일과 목록 파일을 건드리지 않는다. 플러그인 업데이트 필요")
        return
    version = compat.plugin_version()
    fp = wikigen.fingerprint(settings)
    files = {k: dict(v) for k, v in man.files.items()} if man else {}
    changed = False
    for rel, data in wikigen.generate(settings).items():
        entry = files.get(rel)
        bad = fsutil.bad_parent(root, rel)
        if bad is not None:
            p.lines.append(f"알림\t{rel}\t상위 폴더 {bad[0]}가 {bad[1]}. init과 sync가 쓰지 않는다. 일반 폴더로 바꾼 뒤 "
                           "실행한다: screen-spec sync")
            continue
        if _exists(root / rel):
            # 이미 있는 생성 파일은 init이 고치지 않는다. 맞추는 것은 sync다.
            # 목록에 없으면(중단된 init, 손으로 쓴 파일) lint WK-00이 WK 규칙을 끄므로 sync를 안내한다
            if os.path.islink(root / rel):
                # sync도 링크를 따라가 쓰지 않으므로 sync만 안내하면 다시 거부된다
                p.lines.append(f"알림\t{rel}\t심볼릭 링크라 init과 sync가 쓰지 않는다. 링크를 지우거나 일반 파일로 바꾼 뒤 "
                               "실행한다: screen-spec sync")
            elif manifest.live(entry) is None:
                p.lines.append(f"알림\t{rel}\t이미 있지만 목록 파일에 없다. screen-spec sync를 실행한다"
                               "(내용이 생성 결과와 같으면 등록하고, 다르면 옮길 방법을 알린다)")
            continue
        if manifest.written_by_newer(entry, version):
            why = manifest.UNREADABLE_VERSION if manifest.version_unreadable(entry) else \
                "더 새 플러그인이 등록한 생성 파일이라 만들지 않는다. 플러그인 업데이트 필요"
            p.lines.append(f"알림\t{rel}\t{why}")
            continue
        want = manifest.written_entry(entry, data, version, wikigen.config_sha256_for(rel, fp))
        p.generated.append((rel, data))
        if want != entry:
            files[rel] = want
            changed = True
    if changed:
        p.manifest = (manifest.Manifest(manifest.MANIFEST_VERSION, files, dict(man.extra) if man else {}),
                      man is None)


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

    for rel, src in sorted((s.relative_to(TEMPLATES).as_posix(), s) for s in TEMPLATES.rglob("*") if s.is_file()):
        if _exists(root / rel):
            continue
        p.creates.append((rel, _owned_content(src)))
    if _exists(root / REGISTRY_FILE):
        p.lines.append(f"유지\t{REGISTRY_FILE}\t이미 있어서 그대로 둔다")
    else:
        p.creates.append((REGISTRY_FILE, REGISTRY_TEXT))

    cfg = None
    new_settings = None
    if _exists(root / compat.CONFIG_FILE):
        p.lines.append(f"유지\t{compat.CONFIG_FILE}\t이미 있어서 그대로 둔다. 값을 바꾸려면 파일을 직접 고친다")
        cfg, _ = compat.load_config(root)
        commit = cfg.get("build", {}).get("commit") if isinstance(cfg, dict) and isinstance(cfg.get("build"), dict) else None
        if not isinstance(commit, bool):
            p.lines.append("알림\t.gitignore\t기존 설정의 build.commit을 읽을 수 없어 .gitignore에 build/screens/ 줄을 더하지 않는다")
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
        try:
            readback = yamlio.load_text(text)
        except yamlio.READ_ERRORS as exc:
            raise InitError(f"만든 설정을 다시 읽을 수 없다: {yamlio.error_line(exc)}. 옵션 값의 글자를 확인한다") from None
        if readback != expected_config(app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths):
            raise InitError("만든 설정이 입력과 다르게 읽힌다. 플러그인 저장소에 이슈를 연다")
        p.config = (compat.CONFIG_FILE, text)
        new_settings = wikigen.WikiSettings(tuple(impl_paths), private_pages, mask_names)

    settings = _wiki_settings(p, cfg, new_settings)
    if settings is not None:
        _plan_generated(root, p, settings)

    if not commit_build and not fsutil.ignored(root, BUILD_IGNORE):
        p.ignore_add.append(BUILD_IGNORE)
    if settings is not None and settings.needs_private_dir and not fsutil.ignored(root, wikigen.PRIVATE_DIR):
        p.ignore_add.append(wikigen.PRIVATE_DIR)

    for rel in [r for r, _ in p.creates] + [r for r, _ in p.generated] + \
               ([manifest.MANIFEST] if p.manifest else []) + ([p.config[0]] if p.config else []) + \
               ([".gitignore"] if p.ignore_add else []):
        if not _inside(root, (root / rel).parent):
            raise InitError(f"{rel}의 폴더가 대상 저장소 밖을 가리킨다(심볼릭 링크). 링크를 정리한 뒤 다시 실행한다")
    if p.ignore_add and (root / ".gitignore").is_symlink():
        raise InitError(".gitignore가 심볼릭 링크다. 링크를 정리한 뒤 다시 실행한다")
    return p


def _create(dest, content):
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
    except FileExistsError:
        raise InitError(f"{dest.parent}가 폴더가 아니다(같은 이름의 파일이 있다). 치운 뒤 다시 실행한다") from None
    if isinstance(content, Path):
        data = content.read_bytes()
    elif isinstance(content, bytes):
        data = content
    else:
        data = content.encode("utf-8")
    with open(dest, "xb") as f:  # 그 사이에 생긴 파일은 덮어쓰지 않는다
        f.write(data)


def apply(root, p):
    root = Path(root)
    try:
        for rel, content in p.creates:
            _create(root / rel, content)
        for rel, data in p.generated:
            _create(root / rel, data)
        if p.manifest:
            fsutil.replace_write(root / manifest.MANIFEST, manifest.dumps(p.manifest[0]).encode("utf-8"))
        if p.ignore_add:
            fsutil.append_gitignore(root, p.ignore_add)
        if p.config:
            _create(root / p.config[0], p.config[1])
    except FileExistsError as exc:
        raise InitError(f"{exc.filename}가 실행 중에 생겼다. 다른 init이 동시에 돌았는지 확인하고 다시 실행한다. "
                        "위키 생성 파일이 목록 파일에 빠졌으면 screen-spec sync가 등록한다")
    except OSError as exc:
        raise InitError(f"파일을 쓸 수 없다: {yamlio.error_line(exc)}. 문제를 고친 뒤 다시 실행한다. "
                        "설정 파일은 마지막에 쓰므로 다시 실행하면 빠진 것만 만든다. "
                        "위키 생성 파일이 목록 파일에 빠졌으면 screen-spec sync가 등록한다")


def run(root, app, prefixes, base_ref=None, commit_build=False, private_pages=False, mask_names=False,
        impl_paths=(), dry_run=False):
    """초기화를 실행하고 보고할 줄 목록을 돌려준다."""
    root = Path(root)
    p = plan(root, app, prefixes, base_ref, commit_build, private_pages, mask_names, impl_paths)
    lines = list(p.lines)
    for rel, _ in p.creates + p.generated:
        lines.append(f"생성\t{rel}")
    if p.manifest:
        lines.append(f"{'생성' if p.manifest[1] else '갱신'}\t{manifest.MANIFEST}")
    for line in p.ignore_add:
        lines.append(f"추가\t.gitignore\t{line}")
    if p.config:
        lines.append(f"생성\t{p.config[0]}")
    if not dry_run:
        apply(root, p)
    return lines
