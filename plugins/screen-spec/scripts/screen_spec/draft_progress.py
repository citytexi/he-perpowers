"""`screen-spec draft progress`: 진행 기록 progress.yaml이 YAML로 읽히고 형식에 맞는지 검사한다.

형식은 storage-rules.md "진행 기록"이다. progress.yaml은 세션이 끊겼을 때 답을 잇는 유일한 기록이라,
스킬이 고칠 때마다 이 명령으로 읽히는지 확인한다. 파일을 쓰거나 고치지 않는다.

출력 줄은 `<수준>	<경로>	<메시지>`이다. 문제가 없으면 `통과` 한 줄이다.
`checklist[N]`, `registered[N]`의 N은 1부터 센다.
"""
from . import fsutil, levels, outfile, yamlio
from .draft_folder import DraftError, _error, real, resolve_folder
from .lint import screens

FILE = "progress.yaml"
PROGRESS_VERSION = 1
KEYS = ("progress_version", "mode", "screen", "parent", "input", "checklist", "asked", "registered")
MODES = ("new", "revise")
INPUT_KEYS = ("name", "action", "entry", "next")
ITEM_KEYS = ("id", "status", "note")
STATUSES = ("open", "closed", "na", "undecided")
MAX_BYTES = 1024 * 1024
PASS = "통과"


def _yaml_message(exc):
    """YAML 오류 한 줄: `YAML로 읽지 못했다(N행): <문제>`. 행을 모르면 행을 빼고 쓴다.

    PyYAML은 문제를 알아챈 행(problem_mark)이 원인 행(context_mark)보다 뒤일 때가 많다.
    예: `note:"…"`는 다음 행에서 알아챈다. 두 행이 다르면 `N~M행`으로 둘 다 적는다.
    """
    lines = sorted({m.line + 1 for m in (getattr(exc, "context_mark", None), getattr(exc, "problem_mark", None))
                    if m is not None})
    problem = getattr(exc, "problem", None) or outfile.exc_line(exc)
    where = f"({'~'.join(map(str, lines))}행)" if lines else ""
    return f"YAML로 읽지 못했다{where}: {problem}"


def _is_str(value):
    return isinstance(value, str)


def _is_text(value):
    """비어 있어도 되는 문자열 칸(note, asked). 값을 적지 않으면 YAML이 None으로 읽는다."""
    return value is None or isinstance(value, str)


class _Report:
    def __init__(self):
        self.lines = []   # (수준, 메시지)

    def error(self, message):
        self.lines.append((levels.ERROR, message))

    def warn(self, message):
        self.lines.append((levels.WARNING, message))


def _check_input(value, report):
    if not isinstance(value, dict):
        report.error("input: 매핑이 아니다")
        return
    for key in INPUT_KEYS:
        if key not in value:
            report.error(f"input.{key}: 없다")
        elif key in ("name", "action") and not _is_str(value[key]):
            report.error(f"input.{key}: 문자열이 아니다")
        elif key in ("entry", "next") and not isinstance(value[key], list):
            report.error(f"input.{key}: 목록이 아니다")


def _check_checklist(value, report):
    if not isinstance(value, list):
        report.error("checklist: 목록이 아니다")
        return
    seen = {}   # id -> 처음 나온 번호
    for n, item in enumerate(value, 1):
        where = f"checklist[{n}]"
        if not isinstance(item, dict):
            report.error(f"{where}: 매핑이 아니다")
            continue
        for key in ITEM_KEYS:
            if key not in item:
                report.error(f"{where}.{key}: 없다")
        if "id" in item:
            cid = item["id"]
            if not _is_str(cid) or not cid:
                report.error(f"{where}.id: 문자열이 아니다")
            elif cid in seen:
                report.error(f"{where}.id: {cid!r} 중복. checklist[{seen[cid]}]에 먼저 있다")
            else:
                seen[cid] = n
        if "status" in item and item["status"] not in STATUSES:
            report.error(f"{where}.status: 모르는 값 {item['status']!r}({', '.join(STATUSES)} 중 하나)")
        if "note" in item and not _is_text(item["note"]):
            report.error(f"{where}.note: 문자열이 아니다")


def _check_registered(value, report):
    if not isinstance(value, list):
        report.error("registered: 목록이 아니다")
        return
    for n, sid in enumerate(value, 1):
        if not _is_str(sid):
            report.error(f"registered[{n}]: 문자열이 아니다")


def _check_parent(data, report):
    mode, parent = data.get("mode"), data["parent"]
    if mode == "new" and parent != "none":
        report.error("parent: mode new는 none이어야 한다")
    elif mode == "revise" and not (_is_str(parent) and screens.VERSION_RE.fullmatch(parent)):
        report.error("parent: mode revise는 부모 버전(vX.Y.Z)이어야 한다")


def check_value(data, screen_id):
    """읽은 progress.yaml 값을 검사해 [(수준, 메시지)]. 모르는 progress_version이면 그 오류 하나만 낸다."""
    report = _Report()
    if not isinstance(data, dict):
        report.error("최상위가 매핑이 아니다")
        return report.lines
    if "progress_version" not in data:
        report.error("progress_version: 없다")
    else:
        version = data["progress_version"]
        if type(version) is not int or version != PROGRESS_VERSION:
            # 모르는 형식은 다른 키를 이 형식으로 판정하지 않는다. 스킬은 덮어쓰지 않고 멈춘다
            report.error(f"progress_version: 모르는 값 {version!r}. 이 플러그인은 {PROGRESS_VERSION}을 읽는다. "
                         "덮어쓰지 않는다")
            return report.lines
    for key in KEYS[1:]:
        if key not in data:
            report.error(f"{key}: 없다")
    if "mode" in data and data["mode"] not in MODES:
        report.error(f"mode: 모르는 값 {data['mode']!r}({', '.join(MODES)} 중 하나)")
    if "screen" in data and data["screen"] != screen_id:
        report.error(f"screen: 초안 폴더의 화면 ID와 다르다(screen {data['screen']!r}, 폴더 {screen_id})")
    if "parent" in data:
        _check_parent(data, report)
    if "input" in data:
        _check_input(data["input"], report)
    if "checklist" in data:
        _check_checklist(data["checklist"], report)
    if "asked" in data and not _is_text(data["asked"]):
        report.error("asked: 문자열이 아니다")
    if "registered" in data:
        _check_registered(data["registered"], report)
    for key in data:
        if key not in KEYS:
            # 키는 더하기만 한다(storage-rules.md). 막지는 않고 오타일 수 있으니 알린다
            report.warn(f"{key}: 모르는 키다")
    return report.lines


def run(root, arg):
    """(출력 줄, 종료 코드). `오류` 줄이 있으면 1."""
    try:
        rel, _, _, folder = resolve_folder(root, arg)
    except DraftError as exc:
        return _error(exc.rel, exc.args[0])
    screen_id, _ = screens.parse_folder(folder)
    prel = rel + FILE
    path = real(root, prel)
    if path is None:
        return _error(prel, "없다")
    try:
        text = fsutil.read_regular(path, MAX_BYTES).decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return _error(prel, f"읽지 못했다: {outfile.exc_line(exc)}")
    try:
        data = yamlio.load_text_no_alias(text)
    except yamlio.READ_ERRORS as exc:
        return _error(prel, _yaml_message(exc))
    found = check_value(data, screen_id)
    if not found:
        return [PASS], 0
    lines = [outfile.line(level, prel, message) for level, message in found]
    return lines, 1 if any(level == levels.ERROR for level, _ in found) else 0
