"""화면 폴더 해석: storage-rules §1~§5의 이름 규칙과 `raw/<앱>/` 스캔. 여러 규칙이 공유한다."""
import re
from dataclasses import dataclass, field

ID_RE = re.compile(r"[A-Z]{1,3}-(00[1-9]|0[1-9][0-9]|[1-9][0-9]{2})")
NAME_RE = re.compile(r"[가-힣A-Za-z][가-힣A-Za-z0-9]*(-[가-힣A-Za-z0-9]+)*")
VERSION_RE = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
APP_RE = re.compile(r"[a-z][a-z0-9-]*")
PREFIX_RE = re.compile(r"[A-Z]{1,3}")

# 해석용 느슨한 모양. 형식 위반(ID 자릿수, 이름, 버전 앞자리 0)은 SS-02/04/05가 따로 보고한다.
_FOLDER = re.compile(r"([A-Z]{1,3}-[0-9]+)_(.+)", re.DOTALL)
_FILE = re.compile(r"([A-Z]{1,3}-[0-9]+)-(.+)-기획-v([0-9]+)\.([0-9]+)\.([0-9]+)\.(md|screen\.yaml)", re.DOTALL)
_RAW_VERSION = re.compile(r"-기획-(v[0-9]+\.[0-9]+\.[0-9]+)\.(?:md|screen\.yaml)$")
_KINDS = {"md": "md", "screen.yaml": "model"}


def parse_folder(name):
    """`A-001_스플래시` -> ("A-001", "스플래시"). 모양이 다르면 None."""
    m = _FOLDER.fullmatch(name)
    return (m.group(1), m.group(2)) if m else None


def is_screen_folder(name):
    """화면 ID와 화면 이름 규칙에 정확히 맞는 폴더 이름인가. 설정에 없는 앱 폴더를 알아볼 때 쓴다."""
    parsed = parse_folder(name)
    return bool(parsed and ID_RE.fullmatch(parsed[0]) and NAME_RE.fullmatch(parsed[1]))


def parse_file(name):
    """파일명 -> (화면ID, 이름, (X,Y,Z), kind "md"|"model"). 모양이 다르면 None."""
    m = _FILE.fullmatch(name)
    if not m:
        return None
    return m.group(1), m.group(2), (int(m.group(3)), int(m.group(4)), int(m.group(5))), _KINDS[m.group(6)]


def raw_version(name):
    """파일명 속 버전 문자열(앞자리 0도 그대로). 없으면 None."""
    m = _RAW_VERSION.search(name)
    return m.group(1) if m else None


def version_label(v):
    return "v%d.%d.%d" % v


@dataclass
class ScreenFolder:
    app: str
    rel: str                       # "raw/sample/A-001_스플래시/" (저장소 그대로, NFC 아닐 수 있다)
    screen_id: str                 # NFC
    screen_name: str               # NFC
    versions: dict = field(default_factory=dict)   # (X,Y,Z) -> {kind: rel}, 폴더와 ID·이름이 같은 파일만
    files: list = field(default_factory=list)      # 폴더 바로 아래 파일 경로 전부(해석 여부 무관)

    def sorted_versions(self):
        return sorted(self.versions)

    def parent(self, v):
        smaller = [x for x in self.versions if x < v]
        return max(smaller) if smaller else None


def config_apps(ctx):
    """설정에서 읽은 앱 이름 목록. 설정이 없거나 apps 모양이 틀리면 빈 목록."""
    apps = ctx.config.get("apps") if isinstance(ctx.config, dict) else None
    if not isinstance(apps, dict):
        return []
    return [ctx.nfc(a) for a in apps if isinstance(a, str)]


def layout(ctx):
    """`raw/` 파일을 앱 폴더 기준으로 나눈다. ctx.cache["screen_layout"]에 저장한다.

    folders: {(앱, 앱 디렉터리, 폴더 이름): [파일 경로]}  / stray: [(경로, 종류)] 종류는 app-file | bad-folder | nested
    other_apps: [앱 디렉터리 이름] 설정에 없지만 화면 폴더 이름 규칙에 정확히 맞는 하위 폴더를 가진 `raw/<앱>/`
    """
    if "screen_layout" in ctx.cache:
        return ctx.cache["screen_layout"]
    apps = set(config_apps(ctx))
    folders, stray, other_apps, bad = {}, [], set(), set()
    for rel in ctx.files:
        parts = rel.split("/")
        if len(parts) < 3 or parts[0] != "raw":
            continue
        app = ctx.nfc(parts[1])
        if app not in apps:
            if len(parts) >= 4 and is_screen_folder(ctx.nfc(parts[2])):
                other_apps.add(parts[1])
            continue
        if len(parts) == 3:
            stray.append((rel, "app-file"))
        elif not parse_folder(ctx.nfc(parts[2])):
            folder = "/".join(parts[:3]) + "/"
            if folder not in bad:
                bad.add(folder)
                stray.append((folder, "bad-folder"))
        elif len(parts) == 4:
            folders.setdefault((app, parts[1], parts[2]), []).append(rel)
        else:
            stray.append((rel, "nested"))
            folders.setdefault((app, parts[1], parts[2]), [])
    result = {"folders": folders, "stray": stray, "other_apps": sorted(other_apps)}
    ctx.cache["screen_layout"] = result
    return result


def scan(ctx):
    """설정 apps의 `raw/<앱>/` 화면 폴더를 해석한다. 설정을 읽을 수 없으면 []."""
    if "screens" in ctx.cache:
        return ctx.cache["screens"]
    out = []
    for (app, app_dir, name), rels in sorted(layout(ctx)["folders"].items()):
        sid, sname = parse_folder(ctx.nfc(name))
        sf = ScreenFolder(app=app, rel=f"raw/{app_dir}/{name}/", screen_id=sid,
                          screen_name=sname, files=sorted(rels))
        for rel in sf.files:
            parsed = parse_file(ctx.nfc(rel.rsplit("/", 1)[1]))
            raw = raw_version(ctx.nfc(rel.rsplit("/", 1)[1]))
            # 버전 문자열이 정규형이 아니면(v0.0.01) 넣지 않는다. 같은 숫자의 정규형 파일을 가리면 안 된다(SS-05가 보고)
            if parsed and (parsed[0], parsed[1]) == (sid, sname) and raw and VERSION_RE.fullmatch(raw):
                sf.versions.setdefault(parsed[2], {})[parsed[3]] = rel
        out.append(sf)
    ctx.cache["screens"] = out
    return out

