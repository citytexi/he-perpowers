"""렌더 입력 수집: 화면 폴더마다 검증을 통과한 모델과 기획 문서의 이력·미확정 사항을 모은다."""
import os
from dataclasses import dataclass, field
from typing import NamedTuple

from .. import compat, levels
from ..lint import screens, specdoc, ss_model, ss_refs
from ..lint.core import sort_key
from ..model import readiness
from ..model.normal import Normalized, normalize

MODEL_RULES = ss_model.MODEL_RULES   # 이 규칙의 오류가 있는 모델은 그리지 않는다(DS도 같은 목록으로 건너뛴다)
MODEL_SUFFIX = ".screen.yaml"
DOC_WARNING = "기획 문서를 읽을 수 없어 이력과 미확정 사항을 비우고 그렸다: "
MISSING_DOC = "파일이 없다"


class HistoryRow(NamedTuple):
    version: str
    date: str
    items: list          # list[specdoc.HistoryItem]
    changed: tuple       # `바뀐 ID` 칸의 부호 붙은 토큰


@dataclass
class DocInfo:
    history: list | None = None       # list[HistoryRow]. 문서를 못 읽었거나 섹션이 없으면 None
    open_items: list | None = None    # list[str]. 문서를 못 읽었거나 섹션이 없으면 None
    error: str | None = None          # 읽지 못한 부분 모두의 이유(경고 문장에 쓴다)
    history_error: str | None = None  # 개정 이력을 읽지 못한 이유. 미확정 사항만 못 읽었으면 None


@dataclass
class ScreenInput:
    app: str
    screen_id: str
    screen_name: str
    title: str                        # 모델 screen.title
    version: tuple
    model_rel: str
    doc_rel: str | None
    schema_version: str
    norm: Normalized
    states: list                      # 모델 순서의 상태 dict
    doc: DocInfo = field(default_factory=DocInfo)
    model: dict | None = None         # 읽은 그대로의 모델(비교가 원본 schema_version을 본다)
    parent: "ScreenInput | None" = None   # 같은 폴더 바로 아래 버전의 입력. 없거나 그릴 수 없으면 None
    parent_failed: bool = False       # 바로 아래 버전이 검증 오류로 그려지지 않았다
    parent_version: str | None = None   # 같은 폴더에서 바로 아래 버전의 라벨("v0.0.1")
    custom_max_percent: int = readiness.DEFAULT_MAX_PERCENT   # 설정 lint.custom_element_max_percent


@dataclass
class Collected:
    inputs: list = field(default_factory=list)
    issues: list = field(default_factory=list)     # 모델 규칙(SS-09·SS-10·SS-22)의 Issue
    failed: list = field(default_factory=list)     # 검증 오류로 그리지 않은 모델 rel
    warnings: list = field(default_factory=list)   # (경로, 메시지)


def collect(ctx, screen_ids):
    """화면 폴더의 모델을 (앱, 화면ID, 버전) 순으로 모은다. screen_ids가 None이 아니면 그 화면만."""
    by_path = {}
    for issue in [*ss_model.check(ctx), *ss_refs.check(ctx)]:
        if issue.rule in MODEL_RULES:
            by_path.setdefault(issue.path, []).append(issue)
    out = Collected()
    percent, bad = readiness.max_percent(ctx.config)
    if bad is not None:
        out.warnings.append((compat.CONFIG_FILE, f"{bad}. 기본값 {readiness.DEFAULT_MAX_PERCENT}으로 검사했다"))
    seen = set()   # 이미 모은 모델 파일의 (장치, inode, NFC 경로)
    folders = sorted(screens.scan(ctx), key=lambda sf: (sf.app, sf.screen_id))
    for sf in folders:
        if screen_ids is not None and sf.screen_id not in screen_ids:
            continue
        built, failed = {}, set()   # 이 폴더의 버전별 입력과 그릴 수 없었던 버전
        for v in sf.sorted_versions():
            rel = sf.versions[v].get("model")
            if rel is None:
                continue
            ident = _file_id(ctx, rel)
            if ident is not None and ident in seen:
                # 정규화를 무시하는 파일 시스템에서는 NFC·NFD 두 표기가 같은 파일로 함께 나온다. 한 번만 그린다.
                # NFC 경로까지 같을 때만 건너뛴다. 다른 경로에 하드링크로 둔 파일은 그 경로의 모델로 따로 검사한다
                continue
            seen.add(ident)
            inp = _one(ctx, sf, v, rel, by_path.get(rel, []), out, percent)
            if inp is None:
                failed.add(v)
            else:
                built[v] = inp
        for v, inp in built.items():
            below = sf.parent(v)
            inp.parent = built.get(below)
            inp.parent_failed = below in failed
    out.issues.sort(key=sort_key)
    return out


def _file_id(ctx, rel):
    """(장치, inode, NFC 경로). 같은 파일의 NFC·NFD 두 표기는 같은 값이고, 하드링크로 둔 다른 경로는 다른 값이다."""
    try:
        st = os.stat(ctx.root / rel)
    except OSError:
        return None
    return st.st_dev, st.st_ino, ctx.nfc(rel)


def _one(ctx, sf, v, rel, issues, out, percent):
    out.issues.extend(issues)
    model, err = ss_model.load_model(ctx, rel)
    if model is None or err is not None or any(i.level == levels.ERROR for i in issues):
        out.failed.append(rel)
        return None
    norm = normalize(model)
    doc_rel = sf.versions[v].get("md")
    doc = DocInfo()
    if doc_rel is None:
        reason = MISSING_DOC
        doc.history_error = MISSING_DOC
        doc_path = rel[:-len(MODEL_SUFFIX)] + ".md" if rel.endswith(MODEL_SUFFIX) else rel
    else:
        doc_path = doc_rel
        doc, reason = _doc_info(ctx, doc_rel)
    if reason is not None:
        out.warnings.append((doc_path, DOC_WARNING + reason))
        doc.error = reason
    inp = ScreenInput(
        app=sf.app, screen_id=sf.screen_id, screen_name=sf.screen_name, title=model["screen"]["title"], version=v, model_rel=ctx.nfc(rel),
        doc_rel=doc_rel, schema_version=model["schema_version"], norm=norm,
        states=list(norm.states.values()), doc=doc, parent_version=_label(sf.parent(v)), custom_max_percent=percent, model=model)
    out.inputs.append(inp)
    return inp


def _label(v):
    return None if v is None else screens.version_label(v)


def _doc_info(ctx, rel):
    """(DocInfo, 이유 | None). 이유가 있으면 읽을 수 없는 부분이 있다.

    개정 이력과 미확정 사항은 따로 읽는다. 한쪽을 못 읽어도 다른 쪽은 DocInfo에 남긴다(설계 6.1).
    """
    doc, err = specdoc.load_doc(ctx, rel)
    if doc is None:
        return DocInfo(history_error=err), err
    rows, history_err = specdoc.history_table(doc)
    history = None if rows is None else [
        HistoryRow(version, date, specdoc.history_items(content, changed), specdoc._tokens(changed))
        for version, date, content, changed in rows]
    if history is None and history_err is None:
        history_err = "개정 이력 섹션을 읽을 수 없다"
    items = specdoc.open_items(doc)
    unreadable = [history_err] if history_err is not None else []
    if items is None:
        unreadable.append("미확정 사항 섹션을 읽을 수 없다")
    return DocInfo(history=history, open_items=items, history_error=history_err), ", ".join(unreadable) or None
