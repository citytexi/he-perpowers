"""lint 사례 도우미: 예시 트리를 임시 git 저장소로 복사하고 lint를 실행한다."""
import atexit
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parents[2] / "plugins" / "screen-spec"
EXAMPLE = PLUGIN / "docs" / "examples"
CLI = [sys.executable, str(PLUGIN / "bin" / "screen-spec")]
if str(PLUGIN / "scripts") not in sys.path:
    sys.path.insert(0, str(PLUGIN / "scripts"))
MAP_DATE = datetime.date(2026, 11, 30)  # 예시 화면 지도의 updated
MODEL_DIR = "raw/sample/A-001_스플래시/"
BASE_OUT = Counter({("SS-20", "경고", MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"): 2})
V001 = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
# 예시 v0.0.1 모델의 디자인 준비 검사 참고 줄(--notes일 때만 나온다)
DS_EXAMPLE = Counter({("DS-01", "참고", V001): 3, ("DS-02", "참고", V001): 2, ("DS-03", "참고", V001): 2,
                      ("DS-04", "참고", V001): 1, ("DS-05", "참고", V001): 1, ("DS-06", "참고", V001): 1})

# 사용자 전역·시스템 git 설정이 테스트 저장소에 끼어들지 않게 한다. 임시 폴더 위의 저장소도 찾지 않는다
_TMP = tempfile.gettempdir()
GIT_ISOLATION = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CEILING_DIRECTORIES": os.pathsep.join(dict.fromkeys([_TMP, os.path.realpath(_TMP)])),
}
_ENV = dict(os.environ, **GIT_ISOLATION)


def isolate_git(case):
    """case가 끝날 때까지 os.environ에 GIT_ISOLATION을 둔다. init·sync·lint를 같은 프로세스에서 부르는 테스트가 쓴다."""
    patcher = mock.patch.dict(os.environ, GIT_ISOLATION)
    patcher.start()
    case.addCleanup(patcher.stop)


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=_ENV)


_TEMPLATE = None


def _template_git():
    """설정과 빈 첫 커밋까지 만든 .git 폴더와 그 커밋 sha. 프로세스마다 한 번만 만든다.

    사례마다 git init·config·commit을 따로 부르면 하위 프로세스가 열 번 가까이 돈다(#16). .git 폴더 복사로 대신한다.
    """
    global _TEMPLATE
    if _TEMPLATE is None:
        base = Path(tempfile.mkdtemp(prefix="screen-spec-template-"))
        atexit.register(shutil.rmtree, base, True)
        _git(base, "init", "-q")
        with open(base / ".git" / "config", "a", encoding="utf-8") as f:
            f.write("[user]\n\tname = tester\n\temail = tester@example.com\n"
                    "[core]\n\tprecomposeunicode = false\n\tquotePath = false\n"
                    "[commit]\n\tgpgsign = false\n"
                    # 자동 정리가 뒤에서 .git을 고치지 않게 하고, 버릴 저장소라 디스크 동기화도 기다리지 않는다
                    "[gc]\n\tauto = 0\n[maintenance]\n\tauto = false\n[core]\n\tfsync = none\n")
        _git(base, "commit", "-q", "--allow-empty", "-m", "empty")
        sha = subprocess.run(["git", "-C", str(base), "rev-parse", "HEAD"], check=True,
                             capture_output=True, text=True, env=_ENV).stdout.strip()
        _TEMPLATE = (base / ".git", sha)
    return _TEMPLATE


def make_repo(tmp, edits=None, *, git=True, subdir=None, wiki=True, src=EXAMPLE, map=True):
    """src(기본은 예시)를 복사하고 edits(str/bytes 쓰기, None 삭제)를 적용한다. (루트, 커밋1 sha).

    subdir가 있으면 예시를 그 하위 폴더에 둔다. 반환하는 루트는 git 최상위이고, edits 경로는 예시 기준이다.
    wiki=False면 src 바로 아래 wiki/를 복사하지 않는다.
    map이고 dest에 wiki/가 있으면 edits 뒤에 화면 지도를 다시 만든다(SM-04가 낡은 지도를 잡으므로). 출력과 실패는 무시한다.
    """
    root = Path(tmp)
    dest = root / subdir if subdir else root
    first = None
    if git and (root / ".git").exists():
        # 같은 폴더에 다시 부르면 예전처럼 기존 저장소 위에 빈 커밋을 하나 더 만들고 그 sha를 돌려준다
        _git(root, "commit", "-q", "--allow-empty", "-m", "empty")
        first = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], check=True,
                               capture_output=True, text=True, env=_ENV).stdout.strip()
    elif git:
        template, first = _template_git()
        shutil.copytree(template, root / ".git")
    skip = None if wiki else (lambda d, names: ["wiki"] if Path(d) == Path(src) else [])
    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=skip)
    for rel, value in (edits or {}).items():
        path = dest / rel
        if value is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, bytes):
            path.write_bytes(value)
        else:
            path.write_text(value, encoding="utf-8")
    if map and (dest / "wiki").exists():
        _refresh_map(dest)
    if git:
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", "example")
    return root, first


def _refresh_map(dest):
    """화면 지도를 MAP_DATE로 다시 만든다. 도우미가 지도 때문에 테스트를 깨뜨리면 안 되므로 실패는 삼킨다."""
    try:
        from screen_spec import map_cmd
        map_cmd.run(dest, False, MAP_DATE)
    except Exception:
        pass


def lint(root, base, env=None, *, rules=("SS-", "LINT-ERR"), notes=False):
    """(종료 코드, Counter[(ID, 수준, 경로)]). rules는 남길 줄의 ID 접두사다. None이면 모든 줄을 남긴다.

    종료 코드는 거르기 전 전체 출력의 것이다. notes면 --notes로 실행한다.
    """
    code, lines = lint_lines(root, base, env, notes=notes)
    return code, tally(lines, rules)


def lint_lines(root, base, env=None, *, notes=False):
    """(종료 코드, [(ID, 수준, 경로, 메시지)]). 거르지 않은 출력 줄 전체를 차례대로 돌려준다.

    개수와 메시지를 함께 봐야 하는 테스트가 lint를 한 번만 돌리게 한다. 개수는 tally로 센다.
    """
    if env is None:
        code, stdout = _lint_in_process(root, base, notes)
    else:
        code, stdout = _lint_cli(root, base, env, notes)
    lines = []
    for line in stdout.splitlines():
        parts = line.split("\t")
        assert len(parts) == 4, line
        lines.append(tuple(parts))
    return code, lines


def tally(lines, rules=("SS-", "LINT-ERR")):
    """lint_lines의 줄을 Counter[(ID, 수준, 경로)]로 센다. rules는 lint와 같다."""
    out = Counter()
    for line in lines:
        if rules is None or line[0].startswith(tuple(rules)):
            out[line[:3]] += 1
    return out


def _lint_cli(root, base, env, notes=False):
    """CLI 하위 프로세스로 lint를 실행한다. (종료 코드, stdout)."""
    cmd = CLI + ["lint", "--root", str(root)] + (["--base", base] if base else []) + (["--notes"] if notes else [])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, check=False)
    assert res.stderr == "", res.stderr
    return res.returncode, res.stdout


def _lint_in_process(root, base, notes=False):
    """CLI와 같은 출력을 같은 프로세스에서 만든다. (종료 코드, stdout).

    하위 프로세스의 파이썬 시작과 모듈 읽기가 사례마다 0.1초 넘게 들었다(#16). CLI의 lint 분기와 같이 줄을 만들고,
    stdout을 errors=backslashreplace로 다시 연 것처럼 인코딩한다. 같은지는 test_lint_core의 비교 테스트가 본다.
    """
    from screen_spec import compat
    from screen_spec import lint as lintpkg
    with mock.patch.dict(os.environ, GIT_ISOLATION):
        issues = lintpkg.run(Path(root).resolve(), base, notes)   # CLI의 find_root처럼 실제 경로로
    text = "".join(lintpkg.format_issue(i) + "\n" for i in issues)
    text = text.encode("utf-8", errors="backslashreplace").decode("utf-8")
    return (1 if any(i.level == compat.ERROR for i in issues) else 0), text


CFG = "screen-spec.config.yaml"
CONV = "wiki/conventions.md"
MAN = "wiki/.screen-spec-generated.yaml"
_WIKI_BLOCK = re.compile(r"(?m)^wiki:\n(?:[ \t]+.*\n?)*")


def with_settings(edits=None, *, impl_paths=(), private_pages=False, mask_names=False):
    """edits에 CFG wiki 블록, 그 설정으로 만든 CONV, 갱신한 MAN을 더해 돌려준다.

    CFG는 edits에 있으면 그것을, 없으면 예시의 것을 고친다. private 폴더가 필요한 설정이면 .gitignore 줄도 더한다.
    """
    from screen_spec import compat, manifest, wikigen
    out = dict(edits or {})
    s = wikigen.WikiSettings(tuple(wikigen.normalize_impl_paths(impl_paths)), private_pages, mask_names)
    cfg = out.get(CFG) or (EXAMPLE / CFG).read_text(encoding="utf-8")
    block = (f"wiki:\n  impl_paths: {json.dumps(list(impl_paths), ensure_ascii=False)}\n"
             f"  private_pages: {str(private_pages).lower()}\n  mask_names: {str(mask_names).lower()}\n")
    assert len(_WIKI_BLOCK.findall(cfg)) == 1, "설정에 wiki 블록이 하나여야 한다"
    out[CFG] = _WIKI_BLOCK.sub(lambda m: block, cfg)
    data = wikigen.generate(s)[CONV]
    out[CONV] = data
    man = manifest.load(EXAMPLE)
    entry = dict(man.files[CONV])
    entry.update(plugin_version=compat.plugin_version(), sha256=manifest.lf_sha256(data),
                 config_sha256=wikigen.fingerprint(s))
    man.files[CONV] = entry
    out[MAN] = manifest.dumps(man)
    if s.needs_private_dir:
        ignore = out.get(".gitignore") or (EXAMPLE / ".gitignore").read_text(encoding="utf-8")
        out[".gitignore"] = ignore.rstrip("\n") + "\n" + wikigen.PRIVATE_DIR + "\n"
    return out


def replace(rel, old, new, count=1):
    text = (EXAMPLE / rel).read_text(encoding="utf-8")
    assert text.count(old) == count, f"{rel}: {old!r} 가 {text.count(old)}번 있다(기대 {count})"
    return rel, text.replace(old, new)


def only(c, *rules):
    return Counter({k: v for k, v in c.items() if k[0] in rules})


FIXTURE02 = Path(__file__).resolve().parent / "fixtures" / "model-0.2"
STEM02 = "A-001-스플래시-기획-v0.1.0"
DOC2 = MODEL_DIR + STEM02 + ".md"
M2 = MODEL_DIR + STEM02 + ".screen.yaml"


def with_v010(edits=None):
    """예시 위에 화면 모델 0.2 fixture(v0.1.0 기획 문서와 모델)를 얹는 edits.

    edits(예시 기준 경로)를 먼저 넣고 DOC2, M2를 마지막 두 항목으로 둔다. bump(base=...)가 마지막 두 항목을 읽기 때문이다.
    edits에 DOC2나 M2가 있으면 fixture 대신 그 값을 쓴다.
    """
    out = dict(edits or {})
    doc = out.pop(DOC2, (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8"))
    model = out.pop(M2, (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8"))
    out[DOC2] = doc
    out[M2] = model
    return out


def fixture02(old, new, count=1):
    """M2 fixture의 old를 new로 바꾼 (경로, 텍스트). old가 정확히 count번 있어야 한다."""
    text = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
    assert text.count(old) == count, f"{M2}: {old!r} 가 {text.count(old)}번 있다(기대 {count})"
    return M2, text.replace(old, new)


def bump(version, row, *, model_sub=(), doc_sub=(), date="2026-11-26", base=None):
    """새 버전 두 파일 edits. base(앞선 bump 결과)가 있으면 그 마지막 두 파일에서, 없으면 예시 v0.0.1에서 만든다.

    반환 dict에는 base의 edits도 들어 있어 make_repo에 그대로 넘기면 모든 버전이 생긴다.
    row는 개정 이력 표 마지막 행 뒤에 더한다. model_sub, doc_sub는 (옛 문자열, 새 문자열)을 정확히 한 번 바꾼다.
    """
    import re
    if base:
        (md_old, md_text), (model_old, model_text) = list(base.items())[-2:]
        assert md_old.endswith(".md") and model_old.endswith(".screen.yaml")
    else:
        md_old = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.md"
        model_old = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
        md_text = (EXAMPLE / md_old).read_text(encoding="utf-8")
        model_text = (EXAMPLE / model_old).read_text(encoding="utf-8")
    stem_old = md_old[len(MODEL_DIR):-len(".md")]
    stem_new = re.sub(r"v[0-9]+\.[0-9]+\.[0-9]+$", version, stem_old)
    md_text = md_text.replace(stem_old, stem_new)
    md_text = re.sub(r"(?m)^date: .*$", f"date: {date}", md_text, count=1)
    md_text = re.sub(r"(?m)^version: .*$", f"version: {version}", md_text, count=1)
    model_text = re.sub(r"(?m)^version: .*$", f"version: {version}", model_text, count=1)
    lines = md_text.split("\n")
    start = lines.index("## 개정 이력")
    last = max(n for n in range(start, len(lines)) if lines[n].startswith("|")
               and all(lines[k].startswith("|") for k in range(start + 2, n + 1)))
    lines.insert(last + 1, row)
    md_text = "\n".join(lines)
    for text, subs in (("md", doc_sub), ("model", model_sub)):
        for old, new in subs:
            src = md_text if text == "md" else model_text
            assert src.count(old) == 1, f"{old!r} 가 {src.count(old)}번 있다"
            if text == "md":
                md_text = src.replace(old, new)
            else:
                model_text = src.replace(old, new)
    out = dict(base or {})
    out[MODEL_DIR + stem_new + ".md"] = md_text
    out[MODEL_DIR + stem_new + ".screen.yaml"] = model_text
    return out


HOME_DIR = "raw/sample/H-001_홈/"
HOME_STEM = "H-001-홈-기획-v0.0.1"
HOME_MODEL = HOME_DIR + HOME_STEM + ".screen.yaml"
WIKI_A001 = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"


def with_home(edits=None):
    """edits에 H-001 홈 화면 v0.0.1(예시 A-001 v0.0.1을 이름만 바꾼 것)을 더한다. 흐름 바 링크 대상이 그릴 수 있는 화면이 된다.

    edits의 마지막 두 항목 순서(bump·with_v010이 기대한다)를 지키려고 H-001 파일을 앞에 둔다.
    """
    a_model = (EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")
    a_doc = (EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.md").read_text(encoding="utf-8")
    old = "A-001-스플래시-기획-v0.0.1"
    out = {
        HOME_MODEL: a_model.replace("A-001", "H-001").replace("스플래시", "홈"),
        HOME_DIR + HOME_STEM + ".md": a_doc.replace(old, HOME_STEM).replace("A-001", "H-001").replace("스플래시", "홈"),
    }
    out.update(edits or {})
    return out
