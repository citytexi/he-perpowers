"""DC-00·DC-01·DC-02: progress.yaml에서 na로 닫은 범주가 문서에 "해당 없음"과 이유로 적혔는지 (storage-rules §8).

`draft check`와 이를 부르는 `save`만 쓴다. lint 규칙이 아니라서 저장된 `raw/` 판본에는 내지 않는다.
문장만 보고는 이유가 있는지 가릴 수 없어(`입력 칸이 없다`는 결정일 수도 이유일 수도 있다) `이유:` 표시를 본다.
이유가 사용자의 말인지는 보지 않는다.
"""
import re
from typing import NamedTuple

from . import compat, fsutil, levels, yamlio
from .draft_folder import real
from .draft_progress import FILE, MAX_BYTES, PROGRESS_VERSION
from .lint import specdoc
from .lint.core import Issue

CHECKLIST = "docs/checklist.yaml"                    # 플러그인 루트 기준
LOCAL_CHECKLIST = "screen-spec.checklist.local.yaml"  # 대상 저장소 루트 기준
NA = "해당 없음"
SPEC, STATES, OPEN = "확정 스펙", "상태", "미확정 사항"
# `이유:` 뒤의 첫 말이 미확정이면 이유가 아니다(`이유: 미확정(나중에)`). `미확정 화면이라 …`처럼 말이 이어지면 이유다
_REASON = re.compile(r"""이유 ?:(?!(?:<br ?/?>|[\s\-+("'“‘「\[])*(?:이유 ?)?미확정(?:이다|입니다)?\s*(?:$|\n|[.,;:!?)\]"'”’」(<\-–—]))"""
                     r"\s*\S")
_TBD_REASON = re.compile(r"이유 ?미확정")
_SPACES = re.compile(r"[ \t]+")
_BULLET = re.compile(r"[ \t]*(?:[-*+]|[0-9]+[.)])[ \t]+(.*)")


class Category(NamedTuple):
    name: str
    na_states: tuple   # 상태 종류에 대응하는 범주의 kind. 비어 있으면 확정 스펙에서 찾는다


class _Mark(NamedTuple):
    """문서에 있는 "해당 없음" 표기 하나."""
    text: str          # 정규화한 확정 스펙 항목이나 상태 표 내용 칸
    label: str         # 상태 표 행 라벨. 확정 스펙이면 빈 문자열


def _plain(text):
    """비교용 글: NFC, 강조 기호와 백틱을 떼고 줄마다 공백을 하나로 줄인다. 줄바꿈은 남긴다."""
    text = re.sub(r"[*`]", "", fsutil.nfc(text))
    return "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))


def bullets(body):
    """코드 펜스 밖의 모든 깊이의 목록 항목. 항목마다 그보다 더 들여쓴 아래 줄(하위 항목 포함)을 앞 공백을 떼고 붙인다."""
    # specdoc.py는 렌더러 원본 해시에 들어 있다. 뷰어 출력과 상관없는 이 함수는 여기 둔다
    out, stack, fence = [], [], specdoc._Fence()   # stack: 아직 이어지는 항목의 (들여쓰기, 줄 목록)
    for line in specdoc.lines_of(body):
        if fence.step(line) or not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        for _, lines in stack:
            lines.append(line.strip())
        m = _BULLET.fullmatch(line)
        if m:
            lines = [m.group(1).strip()]
            out.append(lines)
            stack.append((indent, lines))
    return ["\n".join(lines) for lines in out]


def _read_yaml(path):
    """(값, 오류 한 줄). 앵커·별칭과 중복 키도 오류다."""
    try:
        return yamlio.load_text_no_alias(fsutil.read_regular(path, MAX_BYTES).decode("utf-8-sig")), None
    except yamlio.READ_ERRORS as exc:
        return None, yamlio.error_line(exc)


def load_categories(root):
    """범주 ID → Category. 로컬 파일이 없거나 읽을 수 없으면 플러그인 범주만 낸다(형식 검사는 스킬이 한다)."""
    out = {}
    for path, local in ((compat.PLUGIN_ROOT / CHECKLIST, False), (real(root, LOCAL_CHECKLIST), True)):
        data = _read_yaml(path)[0] if path is not None else None
        items = data.get("categories") if isinstance(data, dict) else None
        for item in items if isinstance(items, list) else ():
            if not isinstance(item, dict):
                continue
            cid, name = item.get("id"), item.get("name")
            if not isinstance(cid, str) or not isinstance(name, str) or not name.strip():
                continue
            if local and not cid.startswith("local-"):
                continue
            out[cid] = Category(_plain(name), () if local else tuple(item.get("na_states", ())))
    return out


def _na_ids(root, prel):
    """(na로 닫은 범주 ID 목록, 검사하지 못한 까닭 | None). 파일이 없으면 ([], None)."""
    path = real(root, prel)
    if path is None:
        return [], None
    data, error = _read_yaml(path)
    if error is not None:
        return [], error
    if not isinstance(data, dict):
        return [], "최상위가 매핑이 아니다"
    if "progress_version" not in data:
        return [], "progress_version이 없다"
    version = data["progress_version"]
    if type(version) is not int or version != PROGRESS_VERSION:
        return [], f"모르는 progress_version {version!r}"
    items = data.get("checklist")
    if not isinstance(items, list):
        return [], "checklist가 목록이 아니다"
    ids = [i["id"] for i in items
           if isinstance(i, dict) and i.get("status") == "na" and isinstance(i.get("id"), str)]
    return list(dict.fromkeys(ids)), None


def _load_doc(root, rel):
    """SpecDoc. 없거나 읽을 수 없으면 None(초안이면 lint가 SS-11로 보고한다)."""
    path = real(root, rel) if rel else None
    if path is None:
        return None
    try:
        return specdoc.parse(path.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError):
        return None


def _after_label(line, name):
    """line이 `<이름>:`, `<이름> (해당 없음)`, `해당 없음(<이름>)`으로 시작하면 그 뒤의 글, 아니면 None."""
    n = re.escape(name)
    m = re.match(rf"(?:{n} ?\({NA}\)|{NA} ?\({n}\)|{n}(?= ?:)) ?:? ?", line)
    return line[m.end():] if m else None


def _marks(doc, cat):
    """문서에서 이 범주의 "해당 없음" 표기. 볼 섹션이나 표가 없으면 None(SS-12·SS-17이 보고한다)."""
    if not cat.na_states:
        body = doc.section(SPEC)
        if body is None:
            return None
        items = [_plain(i) for i in bullets(body)]
        return [_Mark(i, "") for i in items if NA in i and _after_label(i.split("\n")[0], cat.name) is not None]
    body = doc.table_body(STATES)
    table = specdoc.first_table(body) if body is not None else None
    if table is None or table[0] != specdoc.HEADERS[STATES]:
        return None
    labels = {specdoc.STATE_LABELS[k] for k in cat.na_states}
    rows = [(r + [""] * 3)[:3] for r in table[1]]
    return [_Mark(_plain(content), label) for label, sid, content in rows if label in labels and sid == NA]


def _tbd_heads(doc):
    """미확정 사항의 `<결정>: 이유 미확정` 항목마다 `<결정>` 글."""
    heads = []
    for item in bullets(doc.section(OPEN) or ""):
        line = _plain(item).split("\n")[0]
        m = _TBD_REASON.search(line)
        if m:
            heads.append(line[:m.start()].rstrip(" :(,"))
    return heads


def _decisions(mark, cat):
    """이 표기가 적은 결정 문장으로 볼 수 있는 글들. 미확정 사항 줄과 견준다."""
    line = mark.text.split("\n")[0]
    body = line if mark.label else _after_label(line, cat.name)
    bare = re.sub(rf"^{NA}[ .:]*|\(?{NA}\)?[ .]*$", "", body)
    return {t for t in (s.strip(" .:") for s in (line, body, bare)) if t and t != NA}


def _has_reason(mark, cat, heads):
    if _REASON.search(mark.text):
        return True
    decisions = _decisions(mark, cat)
    for head in heads:
        if head.strip(" .:") in decisions:
            return True
        if any(head in (n, f"{n} {NA}") or _after_label(head, n) is not None for n in (cat.name, mark.label) if n):
            return True
    return False


def _unreasoned(doc, cat):
    """(표기 목록 | None, 그중 이유가 없는 것)."""
    marks = _marks(doc, cat)
    heads = _tbd_heads(doc) if marks else []
    return marks, [m for m in marks or () if not _has_reason(m, cat, heads)]


def check(root, draft, parent_md):
    """초안의 DC 줄(Issue 목록). parent_md는 부모 기획 문서의 경로(없으면 None)."""
    prel = draft.rel + FILE
    ids, why = _na_ids(root, prel)
    if why is not None:
        return [Issue("DC-00", levels.WARNING, prel, f"na 범주의 이유를 검사하지 못했다: {why}")]
    if not ids:
        return []
    out, categories = [], load_categories(root)
    doc, parent = _load_doc(root, draft.md_rel), _load_doc(root, parent_md)
    for cid in ids:
        cat = categories.get(cid)
        if cat is None:
            out.append(Issue("DC-00", levels.WARNING, prel,
                             f"na 범주 {cid}의 이름을 체크리스트에서 찾을 수 없어 이유를 검사하지 못했다"))
        elif doc is not None:
            out.extend(_category(draft.md_rel, cid, cat, doc, parent))
    return out


def _category(rel, cid, cat, doc, parent):
    title = f"{cat.name}({cid})"
    marks, bad = _unreasoned(doc, cat)
    if marks is None:
        return
    if not marks:
        where = (f"상태 표({', '.join(specdoc.STATE_LABELS[k] for k in cat.na_states)} 행)에 없다" if cat.na_states
                 else f"{SPEC}에 없다. `- {cat.name}: {NA}. 이유: <이유>` 항목으로 적는다")
        yield Issue("DC-01", levels.ERROR, rel, f'na로 닫은 범주 {title}의 "{NA}" 표기가 {where}')
        return
    # 부모에서도 이유가 없던 같은 줄은 막지 않는다. 플러그인을 업데이트했다고 옛 화면의 개정이 막히면 안 된다
    old = set(_unreasoned(parent, cat)[1]) if parent is not None else set()
    for mark in bad:
        line = mark.text.split("\n")[0]
        shown = f"{mark.label} 행 {line}" if mark.label else line
        tbd = f"- {mark.label or f'{cat.name}: {NA}'}: 이유 미확정"
        yield Issue("DC-02", levels.WARNING if mark in old else levels.ERROR, rel,
                    f'na로 닫은 범주 {title}의 "{NA}"에 이유가 없다: {shown}. '
                    "사용자가 말한 이유가 있으면 `이유:` 뒤에 적고, 없으면 사용자에게 묻는다. "
                    f"정하지 못했으면 {OPEN}에 `{tbd}` 줄을 적는다"
                    + (" (부모 문서에서 온 줄)" if mark in old else ""))
