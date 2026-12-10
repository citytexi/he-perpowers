"""screen-spec draft check: 초안 한 쌍을 raw/에 저장했다고 가정한 격리 사본의 lint 줄."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
from lintcase import CLI, EXAMPLE, FIXTURE02, MODEL_DIR, STEM02, make_repo  # noqa: E402

ENV = dict(os.environ, **lintcase.GIT_ISOLATION)
D = "drafts/sample/A-001_스플래시/"
V001_MODEL = (EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")
MODEL_TEXT = (FIXTURE02 / (STEM02 + ".screen.yaml")).read_text(encoding="utf-8")
DOC_TEXT = (FIXTURE02 / (STEM02 + ".md")).read_text(encoding="utf-8")
DRAFT_MODEL = D + STEM02 + ".screen.yaml"
MAP_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "screen-map"
PREFIX = "screen-spec-draft-"

# 화면 지도 fixture 위의 새 화면 초안. 등록돼 있지만 기획이 없던 H-001을 기획한다.
# 진입은 A-002(A-002의 next에 H-001이 있다), 다음 화면은 P-001(P-001의 진입은 비어 있다)
H_DIR = "drafts/shop/H-001_홈/"
H_STEM = "H-001-홈-기획-v0.0.1"
H_MODEL = """schema_version: "0.2"
screen:
  id: H-001
  name: 홈
  title: 홈
  app: shop
version: v0.0.1
entry:
  - when: 로그인에서 이동
    from: [A-002]
next:
  - when: 프로필을 엶
    to: [P-001]
elements:
  - id: profile-button
    type: button
    description: 프로필 열기
    visible_in: [default]
states:
  - id: default
    kind: default
    description: 홈 내용을 보여 줌
    transitions:
      - when: 프로필을 탭
        by: profile-button
        to: P-001
"""
H_DOC = """---
type: screen-spec
date: 2026-12-01
version: v0.0.1
screen_id: H-001
screen_name: 홈
app: shop
screen_model: "[[H-001-홈-기획-v0.0.1.screen.yaml]]"
entry:
  - when: 로그인에서 이동
    from: [A-002]
next:
  - when: 프로필을 엶
    to: [P-001]
---

# 홈 기획

## 개정 이력

| 버전 | 날짜 | 내용 | 바뀐 ID |
| --- | --- | --- | --- |
| v0.0.1 | 2026-12-01 | 첫 승인본 | `최초` |

## 확정 스펙

- 홈 화면은 지도 예제를 위한 최소 화면이다.
  - 이유: 이웃 연결 검사에 필요한 연결만 갖춘다.

## 상태

| 상태 | 상태 ID | 내용 | 사용자 행동 | 자동 전이 |
| --- | --- | --- | --- | --- |
| 기본 | default | 홈 내용을 보여 줌 | `profile-button` → P-001 | 없음 |
| 로딩 | 해당 없음 | 불러오는 데이터가 없다 | | |
| 빈 | 해당 없음 | 보여 줄 목록이 없다 | | |
| 부분 성공 | 해당 없음 | 부분 성공이 생기는 작업이 없다 | | |
| 에러(사용자가 해결 가능) | 해당 없음 | 실패할 수 있는 작업이 없다 | | |
| 에러(사용자가 해결 불가) | 해당 없음 | 실패할 수 있는 작업이 없다 | | |
| 오프라인 | 해당 없음 | 네트워크를 쓰지 않는다 | | |
| 권한 거부 | 해당 없음 | 기기 권한을 요청하지 않는다 | | |

## 화면 구성 요소

| 요소 ID | 설명 |
| --- | --- |
| profile-button | 프로필 열기 |

## 이동과 중단

- 뒤로 가기: 이전 화면으로 돌아간다.
- 다음 화면 이동: 스택에 쌓는다(push).
- 백그라운드 복귀: 그대로 유지한다.
- 종료 뒤 재실행: 처음부터 시작한다.

## 개발자 메모

없음

## 미확정 사항

없음
"""


def pair(model=MODEL_TEXT, doc=DOC_TEXT):
    return {D + STEM02 + ".md": doc, DRAFT_MODEL: model}


def one(text, old, new):
    assert text.count(old) == 1, f"{old!r} 가 {text.count(old)}번 있다"
    return text.replace(old, new)


def snapshot(root):
    """실제 트리의 파일 목록과 파일 바이트."""
    paths = sorted(p.relative_to(root) for p in root.rglob("*"))
    return paths, {p: (root / p).read_bytes() for p in paths if (root / p).is_file()}


class DraftCheckCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-check-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp

    def repo(self, edits, src=EXAMPLE):
        self.root, _ = make_repo(Path(self.tmp) / "r", edits, git=True, src=src)
        return self.root

    def run_check(self, arg, root=None, env=ENV):
        res = subprocess.run(CLI + ["draft", "check", arg, "--root", str(root or self.root)],
                             capture_output=True, text=True, encoding="utf-8", env=env, check=False)
        self.assertEqual(res.stderr, "")
        return res.returncode, res.stdout.splitlines()

    def test_clean_revision_passes(self):
        # 초안 = fixture v0.1.0 쌍(부모 예시 v0.0.1, sources 있음) → 오류 줄 없음, 종료 0
        self.repo(pair())
        code, out = self.run_check(D)
        self.assertEqual(code, 0, out)
        self.assertFalse([line for line in out if line.split("\t")[1] == "오류"], out)
        self.assertFalse([line for line in out if line.startswith("WK-06")], out)
        self.assertFalse([line for line in out if line.startswith("SS-16")], out)
        for line in out:
            self.assertEqual(len(line.split("\t")), 4, line)

    def test_overlay_parent_page_well_formed(self):
        # 격리 사본에서 부모 sources 페이지가 ingest 모양(superseded_by 목록)이라 WK-08이 나지 않는다
        from screen_spec import draft_cmd, lint
        lintcase.isolate_git(self)
        root = self.repo(pair())
        parent = "wiki/sources/A-001-스플래시-기획-v0.0.1.md"
        dest = Path(self.tmp) / "overlay"
        dest.mkdir()
        draft_cmd.overlay(root, draft_cmd.load_draft(root, D), dest)
        text = (dest / parent).read_text(encoding="utf-8")
        self.assertIn("status: superseded\nsuperseded_by: [A-001-스플래시-기획-v0.1.0]\n", text)
        page = (dest / "wiki/sources/A-001-스플래시-기획-v0.1.0.md").read_text(encoding="utf-8")
        self.assertIn("status: current\nsupersedes: [A-001-스플래시-기획-v0.0.1]\n", page)
        wk08 = [i for i in lint.run(dest.resolve()) if i.rule == "WK-08" and i.path.startswith("wiki/sources/")]
        self.assertFalse(wk08)

    def test_path_remapped(self):
        # 초안 모델의 retry-button visible_in에 없는 상태 ID → SS-22 오류, 경로는 drafts/... 모델
        model = one(MODEL_TEXT, "description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n        visible_in: [check-failed, offline]",
                    "description: 토큰·버전 확인 다시 시도. 안내 문구 아래\n        visible_in: [check-failed, nowhere]")
        self.repo(pair(model=model))
        code, out = self.run_check(D)
        self.assertEqual(code, 1, out)
        self.assertIn(f"SS-22\t오류\t{DRAFT_MODEL}\t", "\n".join(out))
        self.assertFalse([line for line in out if "\traw/" in line], out)

    def test_history_item_without_id(self):
        # 새 버전 행 항목에 바뀐 ID가 없다 → SS-24 오류, 경로는 drafts/... 문서
        doc = one(DOC_TEXT, "요소를 브랜드·안내 영역으로 묶고 노출·전이·기획 속성과 이동 방식을 모델에 적음",
                  "`+brand-area, +feedback-area` 묶음<br>문구 다듬음")
        self.repo(pair(doc=doc))
        code, out = self.run_check(D)
        self.assertEqual(code, 1, out)
        self.assertIn(f"SS-24\t오류\t{D + STEM02}.md\t개정 이력 v0.1.0 행 항목 2에 바뀐 ID가 없다", out)

    def test_other_screen_issue_hidden(self):
        # 실제 raw에 다른 화면(H-001) 폴더를 SS-12 위반으로 둠 → 그 줄이 나오지 않음
        src = MODEL_DIR + "A-001-스플래시-기획-v0.0.1"
        doc = (EXAMPLE / (src + ".md")).read_text(encoding="utf-8")
        model = (EXAMPLE / (src + ".screen.yaml")).read_text(encoding="utf-8")
        h_dir = "raw/sample/H-001_홈/"
        h_stem = h_dir + "H-001-홈-기획-v0.0.1"
        h_doc = one(doc, "## 개발자 메모", "## 메모").replace("A-001", "H-001").replace("스플래시", "홈")
        h_model = model.replace("A-001", "H-001").replace("스플래시", "홈")
        root = self.repo({**pair(), h_stem + ".md": h_doc, h_stem + ".screen.yaml": h_model})
        _code, real = lintcase.lint(root, None, rules=("SS-12",))
        self.assertTrue([k for k in real if k[2].startswith(h_dir)], real)   # 실제 lint에는 나온다
        code, out = self.run_check(D)
        self.assertEqual(code, 0, out)
        self.assertFalse([line for line in out if "H-001" in line.split("\t")[2]], out)

    def test_unknown_app_shown(self):
        # 설정 apps에 없는 앱의 초안 → lint가 raw/<앱>/에 내는 SS-00을 drafts/<앱>/ 경로로 낸다
        z = "drafts/zzz/A-001_스플래시/"
        self.repo({z + STEM02 + ".md": DOC_TEXT, z + STEM02 + ".screen.yaml": MODEL_TEXT})
        code, out = self.run_check(z)
        self.assertEqual(code, 1, out)
        self.assertIn("SS-00\t오류\tdrafts/zzz/\traw/에 쓰인 앱 zzz이 설정 apps에 없다", out)

    def test_other_unknown_app_hidden(self):
        # 실제 raw/에 설정에 없는 다른 앱 폴더가 이미 있어도, 설정된 앱의 초안 검사에는 그 줄이 나오지 않는다
        src = MODEL_DIR + "A-001-스플래시-기획-v0.0.1"
        y = "raw/yyy/H-001_홈/H-001-홈-기획-v0.0.1"
        doc = (EXAMPLE / (src + ".md")).read_text(encoding="utf-8").replace("A-001", "H-001")
        model = (EXAMPLE / (src + ".screen.yaml")).read_text(encoding="utf-8").replace("A-001", "H-001")
        root = self.repo({**pair(), y + ".md": doc, y + ".screen.yaml": model})
        _code, real = lintcase.lint(root, None, rules=("SS-00",))
        self.assertIn(("SS-00", "오류", "raw/yyy/"), real)   # 실제 lint에는 나온다
        code, out = self.run_check(D)
        self.assertEqual(code, 0, out)
        self.assertFalse([line for line in out if line.startswith("SS-00")], out)

    def test_registry_issue_shown(self):
        # 등록부에 형식이 틀린 ID 항목 → screen-ids.yaml 경로 줄이 나옴
        registry = (EXAMPLE / "screen-ids.yaml").read_text(encoding="utf-8") + "bad_id: {name: 잘못, app: sample}\n"
        self.repo({**pair(), "screen-ids.yaml": registry})
        code, out = self.run_check(D)
        self.assertTrue([line for line in out if line.split("\t")[2] == "screen-ids.yaml"], out)

    def test_wrong_history_ids(self):
        # 초안 개정 이력 마지막 행에서 ~offline을 뺌 → SS-15 오류, 종료 1
        self.repo(pair(doc=one(DOC_TEXT, "~check-failed, ~offline, ~next", "~check-failed, ~next")))
        code, out = self.run_check(D)
        self.assertEqual(code, 1, out)
        self.assertTrue([line for line in out if line.startswith(f"SS-15\t오류\t{D}{STEM02}.md\t")], out)

    def test_neighbor_mismatch_sm02(self):
        # 화면 지도 fixture 위: 초안이 next에 기획된 P-001을 적었는데 P-001의 entry.from에 초안 ID 없음
        root = self.repo({H_DIR + H_STEM + ".md": H_DOC, H_DIR + H_STEM + ".screen.yaml": H_MODEL},
                         src=MAP_FIXTURE)
        code, out = self.run_check(H_DIR, root)
        self.assertEqual(code, 0, out)
        p_model = "raw/shop/P-001_프로필/P-001-프로필-기획-v0.0.1.screen.yaml"
        sm = [line for line in out if line.startswith("SM-02\t")]
        self.assertEqual(len(sm), 1, out)
        self.assertTrue(sm[0].startswith(f"SM-02\t경고\t{p_model}\tH-001의 다음 화면에 P-001"), sm)

    def test_real_tree_untouched(self):
        # check 전후 실제 트리의 파일 목록과 바이트가 같다. 임시 폴더 접두사 screen-spec-draft- 가 남지 않는다
        root = self.repo(pair())
        tmpdir = Path(self.tmp) / "tmpdir"
        tmpdir.mkdir()
        before = snapshot(root)
        code, out = self.run_check(D, env=dict(ENV, TMPDIR=str(tmpdir)))
        self.assertEqual(code, 0, out)
        self.assertEqual(snapshot(root), before)
        self.assertEqual(list(tmpdir.iterdir()), [])

    def test_draft_schema_01_error(self):
        self.repo(pair(model=V001_MODEL))
        code, out = self.run_check(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + re.escape(DRAFT_MODEL) + r"\tschema_version")

    def test_parent_md_only_error(self):
        raw = "raw/sample/A-001_스플래시/"
        self.repo({**pair(), raw + "A-001-스플래시-기획-v0.0.2.md": DOC_TEXT})
        code, out = self.run_check(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + raw + "A-001-스플래시-기획-v0.0.2.md\t")

    def test_draft_already_saved_error(self):
        raw = "raw/sample/A-001_스플래시/"
        self.repo({**pair(), raw + STEM02 + ".md": DOC_TEXT})
        code, out = self.run_check(D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\t" + D + "\t")

    def test_tmpdir_inside_git_repo(self):
        # TMPDIR이 다른 git 저장소 안이어도 격리 사본은 그 저장소로 보이지 않는다(SS-08 가짜 오류가 없다)
        self.repo(pair())
        outer = Path(self.tmp) / "outer"
        (outer / "t").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(outer)], check=True, env=ENV, capture_output=True)
        (outer / ".gitignore").write_text("t/\n", encoding="utf-8")   # 무시된 폴더라 ls-files가 빈 목록을 낸다
        env = {k: v for k, v in ENV.items() if k != "GIT_CEILING_DIRECTORIES"}
        env["TMPDIR"] = str(outer / "t")
        code, out = self.run_check(D, env=env)
        self.assertEqual(code, 0, out)
        self.assertFalse([line for line in out if line.startswith("SS-08")], out)

    def test_ceiling_restored(self):
        from screen_spec import draft_cmd
        lintcase.isolate_git(self)
        os.environ.pop("GIT_CEILING_DIRECTORIES", None)
        root = self.repo(pair())
        draft_cmd.check(root, D)
        self.assertNotIn("GIT_CEILING_DIRECTORIES", os.environ)
        os.environ["GIT_CEILING_DIRECTORIES"] = "/x"
        draft_cmd.check(root, D)
        self.assertEqual(os.environ["GIT_CEILING_DIRECTORIES"], "/x")

    def test_internal_error_always_shown(self):
        # 규칙이 예외를 내면 lint가 경로 "."의 LINT-ERR를 낸다. 플러그인 버그라 그대로 낸다
        from screen_spec import draft_cmd, lint
        lintcase.isolate_git(self)
        root = self.repo(pair())

        def boom(ctx):
            raise RuntimeError("터짐")
        with mock.patch.object(lint, "RULES", lint.RULES + [boom]):
            lines, code = draft_cmd.check(root, D)
        self.assertEqual(code, 1)
        self.assertTrue([ln for ln in lines if ln.startswith("LINT-ERR\t오류\t.\t") and "터짐" in ln], lines)

    def test_draft_error(self):
        # 초안 폴더 없음 → "오류\tdrafts/sample/A-009_없음/\t..." 종료 1
        self.repo({})
        code, out = self.run_check("drafts/sample/A-009_없음/")
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\tdrafts/sample/A-009_없음/\t")

    def test_supersede_block_list(self):
        from screen_spec import draft_cmd
        text = "---\ntags: [source]\nstatus: partial\nsuperseded_by:\n  - A-old\n  - A-old2\nupdated: 2026-12-01\n---\n\n본문\n"
        out = draft_cmd._supersede(text, "A-new")
        self.assertEqual(out, "---\ntags: [source]\nstatus: superseded\nsuperseded_by: [A-new]\nupdated: 2026-12-01\n---\n\n본문\n")

    def test_supersede_block_list_crlf(self):
        from screen_spec import draft_cmd
        text = "---\r\nstatus: partial\r\nsuperseded_by:\r\n  - A-old\r\n---\r\n"
        self.assertEqual(draft_cmd._supersede(text, "A-new"),
                         "---\r\nstatus: superseded\r\nsuperseded_by: [A-new]\r\n---\r\n")

    def test_supersede_block_list_zero_indent(self):
        from screen_spec import draft_cmd
        text = "---\nstatus: partial\nsuperseded_by:\n- A-old\nupdated: 2026-12-01\n---\n"
        self.assertEqual(draft_cmd._supersede(text, "A-new"),
                         "---\nstatus: superseded\nsuperseded_by: [A-new]\nupdated: 2026-12-01\n---\n")

    def test_overlay_oserror_one_line(self):
        from screen_spec import draft_cmd
        root = self.repo(pair())
        with mock.patch("shutil.copyfile", side_effect=PermissionError(13, "Permission denied", str(root / D / "x"))):
            out, code = draft_cmd.check(root, D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\tdrafts/sample/A-001_스플래시/x\t사본을 만들지 못했다: PermissionError")

    def test_overlay_oserror_outside_root_uses_draft_rel(self):
        from screen_spec import draft_cmd
        root = self.repo(pair())
        other = Path(self.tmp) / "elsewhere" / "x"
        with mock.patch("shutil.copyfile", side_effect=PermissionError(13, "Permission denied", str(other))):
            out, code = draft_cmd.check(root, D)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1, out)
        self.assertRegex(out[0], r"^오류\tdrafts/sample/A-001_스플래시/\t사본을 만들지 못했다: PermissionError")

    def test_overlay_keeps_hidden_and_drops_ignored(self):
        # .gitignore에 걸린 raw 파일은 사본에 없고, lint가 읽는 숨김 파일은 사본에 있다
        from screen_spec import draft_cmd
        lintcase.isolate_git(self)
        hidden = "wiki/.screen-spec-generated.yaml"
        ignored = "raw/sample/A-001_스플래시/ignored-v0.1.0.txt"
        root = self.repo({**pair(), ".gitignore": "raw/**/*v0.1.0*\n", ignored: "x\n", hidden: "a: 1\n"})
        dest = Path(self.tmp) / "overlay"
        dest.mkdir()
        draft_cmd.overlay(root, draft_cmd.load_draft(root, D), dest)
        self.assertTrue((root / ignored).exists())
        self.assertFalse((dest / ignored).exists())
        self.assertTrue((dest / hidden).is_file())
        self.assertTrue((dest / "raw/sample/A-001_스플래시/A-001-스플래시-기획-v0.0.1.md").is_file())


if __name__ == "__main__":
    unittest.main()
