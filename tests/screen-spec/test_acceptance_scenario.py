"""#3 점검(scenarios/acceptance) 절차 문서, 기록, 결과 트리 검사."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import lintcase  # noqa: E402  (scripts 경로를 sys.path에 둔다)
from screen_spec import save_cmd, yamlio  # noqa: E402
from screen_spec.model import changes  # noqa: E402

SCN = HERE / "scenarios" / "acceptance"
RES = SCN / "result"
APP = RES / "raw" / "sample-todo-list"
SPLASH = APP / "C-001_스플래시"
LOGIN = APP / "C-002_로그인"
S_STEM = "C-001-스플래시-기획-{}"
L_STEM = "C-002-로그인-기획-v0.0.1"


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    return yamlio.load_text_strict(text[4:text.index("\n---\n", 4)])


def model(path):
    return yamlio.load_text_strict(path.read_text(encoding="utf-8"))


def cli(root, *args):
    """플러그인 명령을 하위 프로세스로 실행한다. (종료 코드, stdout 줄 목록)."""
    res = subprocess.run(lintcase.CLI + list(args) + ["--root", str(root)], capture_output=True, text=True,
                         encoding="utf-8", env=lintcase._ENV, check=False)
    return res.returncode, res.stdout.splitlines()


class ProcedureTest(unittest.TestCase):
    def test_readme(self):
        readme = (SCN / "README.md").read_text(encoding="utf-8")
        for needle in ("claude plugin marketplace add", "claude plugin install screen-spec@he-perpowers",
                       "update-ref refs/remotes/origin/develop HEAD", "/screen-spec:init",
                       "/screen-spec:brainstorm", "diff C-001 --from v0.0.1 --to v0.1.0",
                       "map --check", "render --check",
                       "--exclude .git/", "--exclude build/", "--exclude .claude/", "## 결과 갱신"):
            self.assertIn(needle, readme)
        for case in ("1", "2", "3", "4", "5"):
            self.assertRegex(readme, rf"(?m)^\| {case} \|")  # 기준표 행

    def test_record(self):
        rec = (SCN / "record.md").read_text(encoding="utf-8")
        for title in ("실행", "판정", "판정 명령 출력", "찾은 것"):
            self.assertRegex(rec, rf"(?m)^## {title}$")
        for case in ("1", "2", "3", "4", "5"):
            self.assertRegex(rec, rf"(?m)^- \[x\] 통과: {case} ")
        self.assertRegex(rec, r"체크아웃 커밋: [0-9a-f]{40}")
        self.assertRegex(rec, r"회차: \d+")


class ResultTest(unittest.TestCase):
    def test_raw(self):
        self.assertEqual(sorted(p.name for p in APP.iterdir()), ["C-001_스플래시", "C-002_로그인"])
        self.assertEqual(sorted(p.name for p in SPLASH.iterdir()),
                         sorted(f"{S_STEM.format(v)}{e}" for v in ("v0.0.1", "v0.1.0") for e in (".md", ".screen.yaml")))
        self.assertEqual(sorted(p.name for p in LOGIN.iterdir()), [f"{L_STEM}.md", f"{L_STEM}.screen.yaml"])

    def test_no_drafts_or_machine_files(self):
        d = RES / "drafts"
        self.assertFalse(d.exists() and any(p.is_file() for p in d.rglob("*")))
        for name in (".claude", ".git", "build"):
            self.assertFalse((RES / name).exists(), name)

    def test_flow(self):
        # 완료 조건 2: 스플래시가 로그인·홈으로 갈라지고, 로그인이 스플래시에서 들어온다
        splash = model(SPLASH / f"{S_STEM.format('v0.1.0')}.screen.yaml")
        login = model(LOGIN / f"{L_STEM}.screen.yaml")
        self.assertEqual({t for n in splash["next"] for t in n["to"]}, {"C-002", "C-003"})
        self.assertEqual({f for e in login["entry"] for f in e["from"]}, {"C-001"})

    def test_revision_claims_match_changes(self):
        # 완료 조건 3: 개정 이력의 버전·바뀐 ID가 draft bump(changes.compute)와 같다
        old = model(SPLASH / f"{S_STEM.format('v0.0.1')}.screen.yaml")
        new = model(SPLASH / f"{S_STEM.format('v0.1.0')}.screen.yaml")
        ver, ids = changes.compute(new, old, (0, 0, 1))
        self.assertEqual(ver, (0, 1, 0))
        claimed = save_cmd.claimed_ids((SPLASH / f"{S_STEM.format('v0.1.0')}.md").read_text(encoding="utf-8"))
        self.assertEqual(claimed, frozenset(ids.split(", ")))

    def test_sources_status(self):
        src = RES / "wiki" / "sources"
        self.assertEqual(frontmatter(src / f"{S_STEM.format('v0.0.1')}.md")["status"], "superseded")
        self.assertEqual(frontmatter(src / f"{S_STEM.format('v0.0.1')}.md")["superseded_by"], [S_STEM.format("v0.1.0")])
        self.assertEqual(frontmatter(src / f"{S_STEM.format('v0.1.0')}.md")["status"], "current")
        self.assertEqual(frontmatter(src / f"{L_STEM}.md")["status"], "current")
        for name in ("C-001-스플래시", "C-002-로그인"):
            self.assertTrue((RES / "wiki" / "concepts" / f"{name}.md").is_file(), name)

    def test_tools_on_result(self):
        # 완료 조건 4: 커밋된 지도가 최신이고, lint 오류가 없고, 뷰어와 비교 페이지가 만들어진다
        with tempfile.TemporaryDirectory() as tmp:
            root, first = lintcase.make_repo(tmp, src=RES, map=False)   # 지도를 다시 만들지 않고 커밋된 것을 본다
            code, out = lintcase.lint(root, first, rules=None)
            self.assertEqual(code, 0, out)
            self.assertFalse([k for k in out if k[1] == "오류"])
            self.assertEqual(cli(root, "map", "--check"), (0, ["유지\twiki/화면-지도.md"]))
            code, lines = cli(root, "render")
            self.assertEqual(code, 0, lines)
            made = sorted(line.split("\t")[1] for line in lines if line.startswith("생성\t"))
            self.assertEqual(made, sorted(
                ["build/screens/index.html"]
                + [f"build/screens/sample-todo-list/C-001_스플래시/{S_STEM.format(v)}.html" for v in ("v0.0.1", "v0.1.0")]
                + [f"build/screens/sample-todo-list/C-002_로그인/{L_STEM}.html"]))
            code, lines = cli(root, "diff", "C-001", "--from", "v0.0.1", "--to", "v0.1.0")
            self.assertEqual(code, 0, lines)
            self.assertFalse([line for line in lines if "이유 없는 변경" in line], lines)
            data = json.loads((root / "build/screens/sample-todo-list/C-001_스플래시"
                               / "C-001-비교-v0.0.1-v0.1.0.diff.json").read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["unexplained"], 0)
            self.assertTrue(data["history"]["available"])
            self.assertEqual({e["id"] for e in data["elements"] + data["states"]}, {"logo", "default"})


class ResultTextTest(unittest.TestCase):
    def test_recommendation_source_written(self):
        # 로그인 결정은 추천안을 채택했다. 이유의 출처를 문서가 밝힌다(record "찾은 것" 4)
        body = (LOGIN / f"{L_STEM}.md").read_text(encoding="utf-8")
        self.assertRegex(body, r"추천안과 그 이유를 그대로 채택")


if __name__ == "__main__":
    unittest.main()
