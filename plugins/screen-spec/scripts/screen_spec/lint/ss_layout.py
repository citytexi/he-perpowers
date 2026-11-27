"""SS-00~SS-08: 설정, 폴더·파일 배치, 화면 ID 등록부 (storage-rules §1~§3, §5)."""
from collections import defaultdict

from .. import compat, fsutil
from ..compat import ERROR, WARNING
from ..model import readiness
from . import screens
from .core import REGISTRY_FILE, Issue, guarded, non_nfc

CFG = compat.CONFIG_FILE
REG = REGISTRY_FILE
NAME_MAX = 30


def _issue(rule, level, path, message):
    return Issue(rule, level, path, message)


def check(ctx):
    if ctx.file_scan_error:
        yield _issue("SS-01", WARNING, ".", f"git ls-files 실패로 파일 시스템 전체를 검사했다: {ctx.file_scan_error}")
    yield from guarded(ctx, __name__, CFG, lambda: _config(ctx))
    yield from _layout(ctx)
    yield from _folders(ctx)
    yield from guarded(ctx, __name__, REG, lambda: _registry(ctx))


def _config(ctx):
    if ctx.config is None:
        yield _issue("SS-00", ERROR, CFG, ctx.config_error or "설정 파일을 읽을 수 없다")
        return
    bad = non_nfc(ctx.config)
    if bad is not None:
        yield _issue("SS-00", ERROR, CFG, f"NFC가 아닌 값이 있다: {bad}")
    for f in compat.config_findings(ctx.root):
        if f.code == compat.CODE_VERSION:
            yield _issue("SS-00", f.level, CFG, f.message)
    apps = ctx.config.get("apps")
    if not isinstance(apps, dict) or not apps:
        yield _issue("SS-00", ERROR, CFG, "apps가 앱 이름을 키로 하는 매핑이 아니다")
        apps = {}
    owners = defaultdict(set)
    for name, spec in apps.items():
        label = name if isinstance(name, str) else repr(name)
        if not isinstance(name, str) or not screens.APP_RE.fullmatch(ctx.nfc(name)):
            yield _issue("SS-00", ERROR, CFG, f"앱 이름 {label}이 `^[a-z][a-z0-9-]*$`에 맞지 않는다")
            continue
        prefixes = spec.get("id_prefixes") if isinstance(spec, dict) else None
        if not isinstance(prefixes, list):
            yield _issue("SS-00", ERROR, CFG, f"앱 {label}의 id_prefixes가 목록이 아니다")
            continue
        for p in prefixes:
            if not isinstance(p, str) or not screens.PREFIX_RE.fullmatch(p):
                yield _issue("SS-00", ERROR, CFG, f"앱 {label}의 접두사 {p!r}이 `^[A-Z]{{1,3}}$`에 맞지 않는다")
            else:
                owners[p].add(ctx.nfc(name))
    for p in sorted(owners):
        if len(owners[p]) > 1:
            yield _issue("SS-00", ERROR, CFG, f"접두사 {p}가 두 앱({', '.join(sorted(owners[p]))})에 있다")
    for app_dir in screens.layout(ctx)["other_apps"]:
        yield _issue("SS-00", ERROR, f"raw/{app_dir}/", f"raw/에 쓰인 앱 {app_dir}이 설정 apps에 없다")
    if apps and ctx.registry is not None:
        configured = set(screens.config_apps(ctx))
        used = sorted({ctx.nfc(str(v["app"])) for v in ctx.registry.values()
                       if isinstance(v, dict) and isinstance(v.get("app"), str)} - configured)
        for app in used:
            yield _issue("SS-00", ERROR, REG, f"등록부의 앱 {app}이 설정 apps에 없다")
    build = ctx.config.get("build")
    commit = build.get("commit") if isinstance(build, dict) else None
    if commit is not True and ctx.is_git:
        # 저장소 .gitignore만 본다. 전역 설정으로만 무시되면 팀원 컴퓨터에서는 커밋된다
        if fsutil.is_ignored(ctx.root, "build/screens/x") is False:
            yield _issue("SS-00", WARNING, CFG, "build.commit이 true가 아닌데(없으면 false) build/screens/가 .gitignore에 없다")
    _, err = readiness.max_percent(ctx.config)
    if err:
        yield _issue("SS-00", ERROR, CFG, err)


def _layout(ctx):
    for path, kind in screens.layout(ctx)["stray"]:
        if kind == "app-file":
            msg = "앱 폴더 바로 아래에는 화면 폴더만 둔다"
        elif kind == "bad-folder":
            msg = "앱 폴더 아래 폴더 이름이 `<화면ID>_<화면이름>`이 아니다"
        else:
            msg = "화면 폴더 안에는 하위 폴더를 두지 않는다"
        yield _issue("SS-01", ERROR, path, msg)


def _prefixes(ctx):
    out = {}
    apps = ctx.config.get("apps") if isinstance(ctx.config, dict) else None
    for name, spec in (apps.items() if isinstance(apps, dict) else []):
        if isinstance(name, str) and isinstance(spec, dict) and isinstance(spec.get("id_prefixes"), list):
            out[ctx.nfc(name)] = {p for p in spec["id_prefixes"] if isinstance(p, str)}
    return out


def _folders(ctx):
    prefixes = _prefixes(ctx)
    folders = screens.scan(ctx)
    by_id = defaultdict(list)
    names = defaultdict(list)
    for sf in folders:
        by_id[sf.screen_id].append(sf)
        yield from guarded(ctx, __name__, sf.rel, lambda: _folder(ctx, sf, prefixes))
    for rel in ctx.files:
        if rel.startswith("raw/"):
            names[ctx.nfc(rel.rsplit("/", 1)[-1])].append(rel)
    for name, rels in sorted(names.items()):
        if len(rels) > 1:
            for rel in rels:
                yield _issue("SS-07", ERROR, rel, f"raw/ 안에 같은 파일명이 {len(rels)}개 있다: {name}")
    for sid, group in sorted(by_id.items()):
        if len(group) > 1:
            for sf in group:
                yield _issue("SS-07", ERROR, sf.rel, f"화면 ID {sid}가 폴더 {len(group)}곳에 있다")


def _folder(ctx, sf, prefixes):
    sid, sname = sf.screen_id, sf.screen_name
    if not screens.ID_RE.fullmatch(sid):
        yield _issue("SS-02", ERROR, sf.rel, f"화면 ID {sid}가 `<접두사>-<001..999>` 형식이 아니다")
    elif sid.split("-")[0] not in prefixes.get(sf.app, set()):
        yield _issue("SS-02", ERROR, sf.rel, f"접두사 {sid.split('-')[0]}가 앱 {sf.app}의 id_prefixes에 없다")
    non_nfc = [p for p in [sf.rel, *sf.files] if ctx.nfc(p) != p]
    if not screens.NAME_RE.fullmatch(sname) or len(sname) > NAME_MAX:
        yield _issue("SS-04", ERROR, sf.rel, f"화면 이름 {sname}이 이름 규칙(30자 이하)에 맞지 않는다")
    if non_nfc:
        yield _issue("SS-04", ERROR, sf.rel, "경로가 NFC가 아니다")
    for rel in sf.files:
        base = rel.rsplit("/", 1)[1]
        parsed = screens.parse_file(ctx.nfc(base))
        if parsed is None or (parsed[0], parsed[1]) != (sid, sname):
            yield _issue("SS-03", ERROR, rel,
                         f"파일명이 `{sid}-{sname}-기획-vX.Y.Z.md|.screen.yaml` 형식이 아니다")
            continue
        raw = screens.raw_version(ctx.nfc(base))
        if raw is None or not screens.VERSION_RE.fullmatch(raw):
            yield _issue("SS-05", ERROR, rel, f"버전 {raw}이 vX.Y.Z 형식(앞자리 0 없음)이 아니다")
    versions = sf.sorted_versions()
    if versions and versions[0] != (0, 0, 1):
        yield _issue("SS-05", ERROR, sf.rel,
                     f"가장 작은 버전이 {screens.version_label(versions[0])}이다. v0.0.1이어야 한다")
    for v in versions:
        have = sf.versions[v]
        for kind, label in (("md", "기획 문서(.md)"), ("model", "화면 모델(.screen.yaml)")):
            if kind not in have:
                other = have["model" if kind == "md" else "md"]
                yield _issue("SS-06", ERROR, other, f"{screens.version_label(v)}의 {label}가 없다")


def _registry(ctx):
    if ctx.registry is None:
        yield _issue("SS-08", ERROR, REG, ctx.registry_error or "등록부를 읽을 수 없다")
        return
    bad = non_nfc(ctx.registry)
    if bad is not None:
        yield _issue("SS-08", ERROR, REG, f"NFC가 아닌 값이 있다: {bad}")
    entries = {}
    for key, value in ctx.registry.items():
        k = ctx.nfc(str(key))
        if not isinstance(key, str) or not screens.ID_RE.fullmatch(k):
            yield _issue("SS-08", ERROR, REG, f"등록부 키 {key!r}이 화면 ID 형식이 아니다")
            continue
        if not (isinstance(value, dict) and isinstance(value.get("name"), str)
                and isinstance(value.get("app"), str)):
            yield _issue("SS-08", ERROR, REG, f"등록부 {k}의 값이 name·app 문자열을 가진 매핑이 아니다")
            continue
        entries[k] = (ctx.nfc(value["name"]), ctx.nfc(value["app"]))
    for sf in screens.scan(ctx):
        got = entries.get(sf.screen_id)
        if got is None:
            yield _issue("SS-08", ERROR, sf.rel, f"화면 ID {sf.screen_id}가 등록부에 없다")
        elif got != (sf.screen_name, sf.app):
            yield _issue("SS-08", ERROR, sf.rel,
                         f"등록부는 {sf.screen_id}를 이름 {got[0]}, 앱 {got[1]}로 등록했다. "
                         f"폴더는 이름 {sf.screen_name}, 앱 {sf.app}이다")
