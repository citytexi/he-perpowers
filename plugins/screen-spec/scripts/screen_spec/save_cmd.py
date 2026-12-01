"""`screen-spec save`: 승인된 초안 한 쌍을 `raw/<앱>/<화면 폴더>/`에 저장한다.

  screen-spec save <초안 폴더> [--root .] [--check]

`raw/<앱>/`에 쓰는 유일한 길이다. 쓰기 전에 사전 검사(`preflight`)를 모두 통과해야 한다.
`--check`는 사전 검사만 하고 `생성 예정` 줄을 낸다. 아무것도 쓰거나 지우지 않는다.
출력 줄은 한 줄에 하나, 탭 구분이다(검사 줄은 lint 형식). 오류 줄이 하나라도 있으면 종료 코드 1.
"""
from . import draft_cmd, fsutil, josa, levels, outfile
from .lint import screens, specdoc


def claimed_ids(text):
    """기획 문서 개정 이력 마지막 행 `바뀐 ID` 칸의 백틱 안 값을 `, `로 나눈 집합. 읽을 수 없으면 None."""
    rows, _err = specdoc.history_table(specdoc.parse(text))
    if not rows:
        return None
    cell = rows[-1][3].strip()
    if len(cell) < 3 or not (cell.startswith("`") and cell.endswith("`")):
        return None
    value = cell[1:-1]
    if not value or "`" in value:
        return None
    return frozenset(value.split(", "))


def _fail(lines, where, message):
    return None, lines + [outfile.line(levels.ERROR, where, message)]


def _field(lines, kind):
    for ln in lines:
        head, _, rest = ln.partition("\t")
        if head == kind:
            return rest
    return None


def _read_doc(root, draft):
    path = draft_cmd.real(root, draft.md_rel)
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError, AttributeError):
        return None


def preflight(root, arg):
    """사전 검사 네 가지를 순서대로. 통과하면 (draft, 검사 줄), 실패하면 (None, 줄 + 오류 줄).

    처음 실패한 곳에서 멈춘다. 쓰기는 호출한 쪽이 한다.
    """
    try:
        draft = draft_cmd.load_draft(root, arg)
    except draft_cmd.DraftError as exc:
        return None, [outfile.line(levels.ERROR, exc.rel, exc.args[0])]

    lines, code = draft_cmd.check(root, arg)
    if code == 1:   # 오류 줄은 check 줄 안에 있다
        return None, list(lines)

    bump_lines, code = draft_cmd.bump(root, arg)
    if code == 1:
        return None, list(lines) + list(bump_lines)
    label = screens.version_label(draft.version)
    version = _field(bump_lines, "버전")
    ids = _field(bump_lines, "바뀐 ID")
    if version != label:
        return _fail(lines, draft.rel, f"초안 버전이 draft bump와 다르다(초안 {label}, draft bump {version})")
    text = _read_doc(root, draft)
    claimed = claimed_ids(text) if text is not None else None
    if claimed is None or ids is None or claimed != frozenset(ids.split(", ")):
        return _fail(lines, draft.md_rel, f"개정 이력 마지막 행의 바뀐 ID가 draft bump의 값과 다르다(draft bump: {ids})")

    # 부모 검사보다 먼저 본다: 이미 있는 같은 버전 파일이 parent_of에서 부모로 잡히기 때문이다
    for rel in (draft.raw_md, draft.raw_model):
        target = draft_cmd.real(root, rel)
        if target is not None and fsutil.exists(target):   # 끊어진 링크도 있는 것이다
            return _fail(lines, rel, "이미 있다. raw/는 덮어쓰지 않는다")

    try:
        parent, parent_rel = draft_cmd.parent_of(root, draft)
    except draft_cmd.DraftError as exc:
        return _fail(lines, exc.rel, exc.args[0])
    if parent is not None:
        stem = parent_rel.rsplit("/", 1)[-1][:-len(draft_cmd.MODEL_SUFFIX)]
        page = draft_cmd.real(root, f"{draft_cmd.SOURCES}/{stem}.md")
        if page is None or not page.is_file():
            plabel = screens.version_label(parent)
            return _fail(lines, parent_rel[:-len(draft_cmd.MODEL_SUFFIX)] + ".md",
                         f"부모 {plabel}{josa.iga(plabel)} 정리되지 않았다. ingest로 정리한 뒤 저장한다")
    return draft, list(lines)


def save(root, arg, check=False):
    """(출력 줄, 종료 코드)."""
    draft, lines = preflight(root, arg)
    if draft is None:
        return lines, 1
    if check:
        return lines + [outfile.line("생성 예정", draft.raw_md), outfile.line("생성 예정", draft.raw_model)], 0
    raise NotImplementedError("raw/ 쓰기는 아직 없다")
