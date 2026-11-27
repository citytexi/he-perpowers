"""DS-01~DS-09: 디자인 준비 검사 (설계 6.2). 계산은 model/readiness.py가 하고, 여기서는 화면 폴더마다 그 결과를 Issue로 낸다.

화면 폴더의 가장 큰 버전의 모델만 본다. 옛 버전은 raw/라 고칠 수 없어서, 거기에 낸 지적은 아무도 풀 수 없다.
가장 큰 버전에 모델이 없으면(기획 문서만 있으면) 그 폴더는 건너뛴다.
다음 모델은 건너뛴다(구조가 깨진 모델에서 검사하면 같은 원인이 여러 줄로 번진다. 그 문제는 SS-09가 알린다).
- 읽을 수 없는 모델, schema_version이 READABLE_SCHEMA_VERSIONS에 없는 모델
- 스키마로 구조를 검사하는 형식(0.2 이후)인데 스키마 오류가 있거나 앵커·별칭으로 노드가 겹친 모델
- 0.1인데 필수 목록과 항목 필드가 맞지 않는 모델
"""
from ..model.normal import normalize
from ..model.readiness import evaluate, max_percent
from ..model.schema import READABLE_SCHEMA_VERSIONS
from . import screens
from .core import Issue, guarded
from .ss_model import legacy_structure_ok, load_model, schema_checked, structure_ok


def check(ctx):
    limit = max_percent(ctx.config)[0]
    for sf in screens.scan(ctx):
        if not sf.versions:
            continue
        rel = sf.versions[max(sf.versions)].get("model")
        if rel is None:
            continue
        yield from guarded(ctx, __name__, rel, lambda: _model(ctx, sf, rel, limit))


def _model(ctx, sf, rel, limit):
    model, _ = load_model(ctx, rel)
    if model is None or model.get("schema_version") not in READABLE_SCHEMA_VERSIONS:
        return
    ok = structure_ok(ctx, rel, model) if schema_checked(model) else legacy_structure_ok(rel, model)
    if not ok:
        return
    for c in evaluate(normalize(model), sf.screen_id, limit, legacy=not schema_checked(model)):
        if not c.passed:
            yield Issue(c.rule, c.level, rel, f"{c.target}: {c.message}")
