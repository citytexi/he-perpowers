"""WK-09(생성 파일), WK-10(비공개 폴더) (설계 5.3).

위키 상태가 READY일 때만 돈다. 설정이 필요하므로 설정 파일을 읽지 못하거나(SS-00) wiki 값 형식이 틀리면(WK-14) 건너뛴다.
목록 파일은 이름이 `.`으로 시작해 ctx.files에 없으므로 경로로 직접 읽는다.

WK-09는 현재 플러그인의 생성 파일마다 설계 5.3 "WK-09 상세" 표에서 처음 맞는 한 줄만 낸다. 순서는 그 표의 행 순서다:
버전 새것, 없음·목록에 없음, 해시(손으로 고침), 설정 지문(내용도 다르면 오류, 내용이 맞으면 경고), 내용. 손으로 고친 파일은 sync가 거부하므로
설정이 바뀌었어도 "sync 실행"이 아니라 "*.local로 옮기기"를 먼저 안내한다. 목록에만 있는 모르는 항목은 더 새 플러그인의 것이면 보지 않고, 아니면 경고만 더한다.
"""
import os
import unicodedata

from .. import compat, fsutil, manifest, wikigen
from . import core, wiki
from .core import Issue

NEED_UPDATE = "플러그인 업데이트 필요: 더 새 플러그인이 쓴 생성 파일이다. 플러그인을 업데이트한다"
NEED_SYNC = "`screen-spec sync`를 실행한다"


def check(ctx):
    if wiki.state(ctx) != wiki.STATE_READY:
        return []
    s = wiki.settings(ctx)
    if s is None:
        return []
    out = list(core.guarded(ctx, __name__, manifest.MANIFEST, lambda: _generated(ctx, s)))
    if s.needs_private_dir:
        out.extend(core.guarded(ctx, __name__, wikigen.PRIVATE_DIR, lambda: _private(ctx)))
    return out


# --- WK-09 ---

def _generated(ctx, s):
    try:
        man = manifest.load(ctx.root)
    except manifest.ManifestError as exc:
        yield Issue("WK-09", compat.ERROR, manifest.MANIFEST,
                    f"목록 파일을 읽을 수 없다: {exc}. git에서 되살리거나, 지운 뒤 `screen-spec sync`를 실행한다")
        return
    if man is None:
        yield Issue("WK-09", compat.ERROR, manifest.MANIFEST, "목록 파일이 일반 파일이 아니다. 치운 뒤 `screen-spec sync`를 실행한다")
        return
    if man.newer:
        yield Issue("WK-09", compat.WARNING, manifest.MANIFEST,
                    f"manifest_version {man.version}은 이 플러그인이 모르는 형식이다. {NEED_UPDATE}")
        return
    version = compat.plugin_version()
    fp = wikigen.fingerprint(s)
    generated = wikigen.generate(s)
    for rel, data in generated.items():
        msg = _judge(ctx, rel, data, man.files.get(rel), version, fp)
        if msg is not None:
            yield Issue("WK-09", msg[0], rel, msg[1])
    retired = {unicodedata.normalize("NFC", r) for r in wikigen.retired()}
    for rel in sorted(man.files):
        entry = man.files[rel]
        if rel in generated or rel in retired or manifest.is_tombstone(entry) or manifest.written_by_newer(entry, version):
            continue
        # 더 새 플러그인의 것이 아닌데 현재 플러그인이 모르는 항목이다. 판정은 바꾸지 않고 알리기만 한다
        yield Issue("WK-09", compat.WARNING, rel,
                    "현재 플러그인이 모르는 목록 항목이다. 손으로 더했으면 목록 파일을 git에서 되살리거나 "
                    "지운 뒤 `screen-spec sync`를 실행한다")


def _judge(ctx, rel, data, entry, version, fp):
    """(수준, 메시지) 또는 None. 설계 5.3 "WK-09 상세" 표의 첫 행."""
    if manifest.written_by_newer(entry, version):
        return compat.WARNING, manifest.UNREADABLE_VERSION if manifest.version_unreadable(entry) else NEED_UPDATE
    entry = manifest.live(entry)
    path = ctx.root / rel
    if not os.path.lexists(path):
        return compat.WARNING, f"생성 파일이 없다. {NEED_SYNC}"
    if entry is None:
        return compat.WARNING, (f"목록에 없는 생성 파일이다. {NEED_SYNC}. 손으로 쓴 파일이면 프로젝트 규칙을 "
                                "conventions.local.md·templates.local/로 옮기고 이 파일을 지운 뒤 실행한다")
    try:
        current = fsutil.read_regular(path, core.MAX_TEXT_BYTES)
    except fsutil.NotRegularFile as exc:
        return compat.WARNING, f"생성 파일이 {exc}. 일반 파일로 바꾼 뒤 {NEED_SYNC}"
    except OSError as exc:
        return compat.WARNING, f"생성 파일을 읽을 수 없다: {type(exc).__name__}. 치운 뒤 {NEED_SYNC}"
    if entry.get("sha256") != manifest.lf_sha256(current):
        return compat.WARNING, f"사람이 고친 생성 파일이다. {manifest.hand_edited_fix(rel)}"
    same = current.replace(b"\r\n", b"\n") == data
    if rel in wikigen.CONFIG_DEPENDENT and entry.get("config_sha256") != fp:
        if same:
            return compat.WARNING, "내용은 현재 설정과 맞고 목록만 옛 지문이다. `screen-spec sync`로 목록을 갱신한다"
        if "config_sha256" in entry:
            return compat.ERROR, f"설정 wiki.*가 바뀌었는데 이 계약 파일은 옛 설정을 말한다. {NEED_SYNC}"
        # 지문 키가 없는 항목은 옛 플러그인이 쓴 것이다. 플러그인 업데이트 차이로 보고 아래 내용 행으로 판정한다
    if not same:
        return compat.WARNING, f"현재 플러그인이 만드는 내용과 다르다. {NEED_SYNC}"
    return None


# --- WK-10 ---

def _private(ctx):
    rel = wikigen.PRIVATE_DIR
    if not ctx.is_git:
        yield Issue("WK-10", compat.WARNING, rel,
                    "git 저장소가 아니라 비공개 폴더가 무시되는지 검사하지 않았다")
        return
    ignored, probe = fsutil.dir_ignored(ctx.root, rel)
    if ignored is None:
        # 무시 여부만 모른다. 추적되는 파일은 ls-files로 따로 알 수 있으므로 아래 검사는 계속한다
        yield Issue("WK-10", compat.WARNING, rel, "git check-ignore를 실행하지 못해 비공개 폴더가 무시되는지 검사하지 않았다")
    elif not ignored:
        yield Issue("WK-10", compat.ERROR, rel,
                    f"wiki.private_pages나 wiki.mask_names가 켜져 있는데 git이 이 폴더의 파일(예: {probe})을 무시하지 않는다. "
                    f".gitignore에 `{rel}` 줄을 더한다(`screen-spec sync`)")
    # --exclude-standard는 전역 excludesFile과 .git/info/exclude도 읽는다. 저장소 .gitignore만 본다(is_ignored와 같은 기준)
    others = ctx.git("-c", "core.quotePath=false", "ls-files", "-z", "--others",
                     "--exclude-per-directory=.gitignore", "--", rel)
    if others.returncode == 0:
        for name in sorted(n for n in others.stdout.split("\0") if n):
            yield Issue("WK-10", compat.ERROR, name,
                        f"비공개 폴더의 파일이 git에 무시되지 않아 커밋될 수 있다. .gitignore에 `{rel}` 줄을 더한다")
    res = ctx.git("-c", "core.quotePath=false", "ls-files", "-z", "--", rel)
    if res.returncode != 0:
        yield Issue("WK-10", compat.WARNING, rel, f"추적되는 비공개 파일을 확인하지 못했다: {core.git_reason(res)}")
        return
    for name in sorted(n for n in res.stdout.split("\0") if n):
        yield Issue("WK-10", compat.ERROR, name,
                    "비공개 폴더의 파일이 git에 추적되고 있다. `git rm --cached`로 추적을 끊는다(기록에 남은 내용은 따로 지운다)")
