"""screen-spec render 명령: 쓰기·유지·삭제·--check·--screen·링크 거부·결정성."""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from lintcase import CLI, M2, MODEL_DIR, fixture02, make_repo, with_v010  # noqa: E402
from screen_spec import render, render_cmd  # noqa: E402
from screen_spec.cli import main  # noqa: E402
from screen_spec.render import source  # noqa: E402

OUT = "build/screens/"
APP = OUT + "sample/A-001_스플래시/"
V1 = APP + "A-001-스플래시-기획-v0.0.1.html"
V2 = APP + "A-001-스플래시-기획-v0.1.0.html"
M1 = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
INDEX = OUT + "index.html"
ENV = dict(os.environ, **lintcase.GIT_ISOLATION)


def cli(command, root, *args, cwd=None, env=None):
    """CLI 하위 프로세스. (종료 코드, stdout 줄, stderr). 느리므로 진입점과 프로세스 환경을 보는 테스트만 쓴다."""
    res = subprocess.run(CLI + [command, "--root", str(root), *args], capture_output=True, text=True,
                         encoding="utf-8", env=env or ENV, cwd=cwd, check=False)
    return res.returncode, res.stdout.splitlines(), res.stderr


def run_main(command, root, *args):
    """cli와 같은 명령을 같은 프로세스에서 돌린다. (종료 코드, stdout 줄, stderr)."""
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", write_through=True) for _ in range(2))
    with mock.patch.dict(os.environ, lintcase.GIT_ISOLATION), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([command, "--root", str(root), *args])
    return code, out.buffer.getvalue().decode("utf-8").splitlines(), err.buffer.getvalue().decode("utf-8")


def tree_bytes(base):
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(Path(base).rglob("*")) if p.is_file()}


class SingleSourceCase(unittest.TestCase):
    # 배포된 버전 해시(지도 map-versions.txt 0.1.2, 생성 generated-versions.txt 0.1.1)가 덮는 원본이라 지금은 손대지 않는다.
    # 고치면 그 버전을 올려야 해 대상 저장소의 지도·생성 결과가 바뀐다. 다음에 그 버전을 올릴 때 fsutil.nfc로 옮기고 여기서 뺀다.
    # 값은 파일마다 unicodedata 가져오기와 unicodedata 정규화 호출 수다(사본이 늘면 수가 바뀌어 실패한다)
    NFC_FROZEN = {"lint/core.py": 4, "lint/wiki.py": 2, "model/flowmap.py": 2, "wikigen.py": 2, "yamlio.py": 2}

    def test_one_nfc_function_in_package(self):
        # NFC 정규화는 fsutil.nfc 한 곳에서만 한다. 다른 모듈에 unicodedata 가져오기나 정규화 사본이 생기면 실패한다
        pkg = lintcase.PLUGIN / "scripts" / "screen_spec"
        uses = re.compile(r"^\s*(?:import|from) unicodedata\b|\bunicodedata\.normalize\(", re.M)
        found = {p.relative_to(pkg).as_posix(): len(uses.findall(p.read_text(encoding="utf-8")))
                 for p in pkg.rglob("*.py") if p.name != "fsutil.py"}
        self.assertEqual({rel: n for rel, n in found.items() if n}, self.NFC_FROZEN)


class RenderCmdCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-render-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp
        self.root = self.repo("r", with_v010())

    def repo(self, name, edits=None):
        """git과 새 화면 지도가 없는 저장소. git이 파일 목록에 주는 영향은 test_nfd_folder와 결정성 테스트가 본다."""
        return make_repo(Path(self.tmp) / name, edits, git=False, map=False)[0]

    def run_render(self, *args, root=None):
        code, out, err = run_main("render", root or self.root, *args)
        self.assertEqual(err, "")
        return code, out

    def test_check_create_keep(self):
        code, out = self.run_render("--check")
        self.assertEqual(code, 1)
        self.assertEqual(sorted(l.split("\t")[0] for l in out), ["갱신 필요"] * 3)
        self.assertFalse((self.root / "build/screens").exists())
        code, out = self.run_render()
        self.assertEqual(code, 0)
        self.assertEqual(sorted(l.split("\t")[:2] for l in out if l.startswith("생성")),
                         sorted([["생성", INDEX], ["생성", V1], ["생성", V2]]))
        for args in ((), ("--check",)):
            code, out = self.run_render(*args)
            self.assertEqual(code, 0)
            self.assertTrue(out and all(l.startswith("유지\t") for l in out))

    def test_delete_only_own_files(self):
        self.run_render()
        mine = self.root / OUT / "sample/old.html"
        mine.write_text('<!DOCTYPE html><meta name="screen-spec-renderer" content="0.0.0">\n', encoding="utf-8")
        human = self.root / OUT / "sample/human.html"
        human.write_text("<html>사람이 둔 파일</html>\n", encoding="utf-8")
        code, out = self.run_render()
        self.assertEqual(code, 0)
        self.assertIn("삭제\t" + OUT + "sample/old.html", out)
        self.assertFalse(mine.exists())
        self.assertTrue(human.exists())

    def test_invalid_model_keeps_old_output(self):
        self.run_render()
        before = (self.root / V2).read_bytes()
        bad = fixture02("kind: offline", "kind: ofline")
        (self.root / bad[0]).write_text(bad[1], encoding="utf-8")
        code, out = self.run_render()
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith(("SS-09\t", "SS-10\t")) for l in out), out)
        self.assertEqual((self.root / V2).read_bytes(), before)
        self.assertFalse(any(l.startswith("삭제\t") for l in out))

    def test_symlinked_build_refused(self):
        outside = Path(self.tmp) / "outside"
        outside.mkdir()
        (self.root / "build").mkdir()
        os.symlink(outside, self.root / "build/screens")
        code, out = self.run_render()
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith("오류\t") for l in out), out)
        self.assertEqual(list(outside.iterdir()), [])

    def test_symlinked_target_refused(self):
        self.run_render()
        target = self.root / V1
        target.unlink()
        victim = Path(self.tmp) / "victim.txt"
        victim.write_text("keep", encoding="utf-8")
        os.symlink(victim, target)
        code, out = self.run_render()
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith("오류\t" + V1) for l in out), out)
        self.assertEqual(victim.read_text(encoding="utf-8"), "keep")

    def test_screen_filter(self):
        """--screen은 그 화면만 쓰고, 그 결과는 전체 렌더와 같은 바이트다.

        흐름 바 링크는 이번 실행이 그리는지가 아니라 그릴 수 있는지로 정한다(#80).
        """
        root = self.repo("flow", lintcase.with_home(with_v010()))
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        full = tree_bytes(root / OUT)
        self.assertIn(b'<a class="ss-flow-node" data-kind="screen" href="../H-001_', (root / V2).read_bytes())
        (root / V2).unlink()
        code, out = self.run_render("--screen", "A-001", root=root)
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(l.split("\t")[:2] for l in out), sorted([["유지", V1], ["생성", V2]]))
        self.assertEqual(tree_bytes(root / OUT), full)

    def test_cli_exit_codes(self):
        """진입점이 인자를 넘기고 종료 코드와 출력을 그대로 내보낸다."""
        code, out, err = cli("render", self.root, "--screen", "Z-999")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("오류\t--screen\tZ-999는 raw/에 없는 화면 ID다", out)
        self.assertEqual(cli("render", self.root, "--format", "nope")[0], 2)

    def test_missing_config(self):
        root = self.repo("nocfg", with_v010({"screen-spec.config.yaml": None}))
        code, out = self.run_render(root=root)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].startswith("오류\tscreen-spec.config.yaml\t"), out)
        self.assertFalse((root / "build").exists())

    def test_invalid_config_render_ok(self):
        rel, text = lintcase.replace(lintcase.CFG, "  base_ref: origin/develop\n",
                                     "  base_ref: origin/develop\n  custom_element_max_percent: 0\n")
        root = self.repo("badpct", {rel: text})
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        warn = [l for l in out if l.startswith("경고\t")]
        self.assertEqual(len(warn), 1, out)
        self.assertTrue(warn[0].startswith("경고\tscreen-spec.config.yaml\t"))
        self.assertTrue(warn[0].endswith("기본값 20으로 검사했다"))
        self.assertEqual(len([l for l in out if l.startswith("생성\t")]), 2)

    def test_nfd_folder(self):
        root, _ = make_repo(Path(self.tmp) / "nfd", with_v010())
        nfc = root / "raw/sample/A-001_스플래시"
        nfd = root / ("raw/sample/" + unicodedata.normalize("NFD", "A-001_스플래시"))
        os.rename(nfc, nfd)
        if not nfd.exists() or nfd.name == nfc.name and not any(
                unicodedata.normalize("NFD", p.name) == p.name for p in (root / "raw/sample").iterdir()):
            self.skipTest("파일 시스템이 NFD 이름을 정규화한다")
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        for l in out:
            self.assertEqual(l, unicodedata.normalize("NFC", l))
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0)
        self.assertTrue(out and all(l.startswith("유지\t") for l in out), out)
        self.assertIn(M1, (root / V1).read_text(encoding="utf-8"))
        index = (root / INDEX).read_text(encoding="utf-8")
        # NFC·NFD 두 표기가 한 화면 줄로 모이고, 메뉴에 두 버전이 한 번씩 있다
        self.assertEqual(index.count('<tr class="ss-index-row">'), 1)
        menu = re.search(r'<ul class="ss-menu-list">(.*?)</ul>', index, re.S).group(1)
        self.assertEqual(re.findall(r"<li[^>]*><a [^>]*>(v[\d.]+)", menu), ["v0.1.0", "v0.0.1"])

    def in_process(self, owner, name, value):
        """owner(모듈 또는 사전)의 name을 value로 잠시 바꾸고 render_cmd.run을 프로세스 안에서 부른다."""
        is_dict = isinstance(owner, dict)
        saved = owner[name] if is_dict else getattr(owner, name)
        owner.__setitem__(name, value) if is_dict else setattr(owner, name, value)
        try:
            return render_cmd.run(self.root, None, False, render.DEFAULT_FORMAT)
        finally:
            owner.__setitem__(name, saved) if is_dict else setattr(owner, name, saved)

    def test_duplicate_output_target(self):
        """NFD·NFC 두 표기의 폴더처럼 두 모델이 같은 출력 경로로 가면 둘째는 쓰지 않고 오류로 알린다."""
        real = source.collect

        def twice(ctx, ids):
            col = real(ctx, ids)
            col.inputs.append(col.inputs[0])
            return col
        lines, code = self.in_process(source, "collect", twice)
        self.assertEqual(code, 1)
        self.assertIn("오류\t" + V1 + "\t" + M1 + ": 같은 출력 경로를 다른 화면 모델이 이미 만들었다. 쓰지 않았다", lines)
        self.assertEqual([l.split("\t")[0] for l in lines if l.split("\t")[1] == V1], ["생성", "오류"])

    def test_backend_exception_isolated(self):
        backend = render.BACKENDS[render.DEFAULT_FORMAT]

        def screen(inp):
            if inp.model_rel == M2:
                raise RuntimeError("터졌다\n둘째 줄")
            return backend.screen(inp)
        self.run_render()
        before = (self.root / V2).read_bytes()
        lines, code = self.in_process(render.BACKENDS, render.DEFAULT_FORMAT, backend._replace(screen=screen))
        self.assertEqual(code, 1)
        self.assertIn("오류\t" + M2 + "\t렌더링 중 내부 오류: RuntimeError: 터졌다. 플러그인 저장소에 이슈를 연다", lines)
        self.assertIn("유지\t" + V1, lines)
        self.assertIn("갱신\t" + INDEX, lines)
        self.assertFalse(any(l.startswith("삭제\t") for l in lines), lines)
        self.assertEqual((self.root / V2).read_bytes(), before)
        self.assertIn("그리지 못함", (self.root / INDEX).read_text(encoding="utf-8"))

    def test_index_exception_isolated(self):
        """목록을 그리다 예외가 나면 목록 오류 한 줄을 내고, 기존 목록과 화면 출력은 그대로 둔다(#25)."""
        backend = render.BACKENDS[render.DEFAULT_FORMAT]

        def index(entries):
            raise RuntimeError("목록이 터졌다\n둘째 줄")
        self.run_render()
        before = (self.root / INDEX).read_bytes()
        lines, code = self.in_process(render.BACKENDS, render.DEFAULT_FORMAT, backend._replace(index=index))
        self.assertEqual(code, 1)
        self.assertIn("오류\t" + INDEX + "\t목록을 그리는 중 내부 오류: RuntimeError: 목록이 터졌다. 플러그인 저장소에 이슈를 연다",
                      lines)
        self.assertIn("유지\t" + V1, lines)
        self.assertFalse(any(l.startswith("삭제\t") for l in lines), lines)
        self.assertEqual((self.root / INDEX).read_bytes(), before)

    def test_hardlinked_model_reported(self):
        """다른 경로에 하드링크로 둔 같은 모델 파일도 건너뛰지 않고 검사해 오류를 알린다(#25)."""
        m3 = MODEL_DIR + "A-001-스플래시-기획-v0.0.2.screen.yaml"
        os.link(self.root / M1, self.root / m3)
        code, out = self.run_render()
        self.assertEqual(code, 1, out)
        self.assertIn("SS-09\t오류\t" + m3 + "\tversion v0.0.1이 파일명의 v0.0.2와 다르다", out)
        self.assertIn("생성\t" + V1, out)
        self.assertFalse(any(l.split("\t")[1].endswith("v0.0.2.html") for l in out), out)

    def test_unquoted_date_in_01_model(self):
        """SafeLoader가 날짜로 읽는 description도 lint를 통과하면 그린다."""
        rel = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
        text = (self.root / rel).read_text(encoding="utf-8")
        old = "description: 앱 로고 애니메이션. 화면 중앙"
        self.assertIn(old, text)
        (self.root / rel).write_text(text.replace(old, "description: 2024-01-01", 1), encoding="utf-8")
        code, out = self.run_render()
        self.assertEqual(code, 0, out)
        self.assertIn("생성\t" + V1, out)
        self.assertIn('"description":"2024-01-01"', (self.root / V1).read_text(encoding="utf-8"))

    def test_old_output_larger_than_new(self):
        self.run_render()
        target = self.root / V1
        target.write_bytes(target.read_bytes() + b"x" * 4096)
        code, out = self.run_render()
        self.assertEqual(code, 0, out)
        self.assertIn("갱신\t" + V1, out)
        code, out = self.run_render()
        self.assertIn("유지\t" + V1, out)

    def test_deterministic_across_cwd_and_seed(self):
        r1, _ = make_repo(Path(self.tmp) / "d1", with_v010())
        r2, _ = make_repo(Path(self.tmp) / "d2", with_v010())
        c1, c2 = Path(self.tmp) / "cwd1", Path(self.tmp) / "cwd2"
        c1.mkdir()
        c2.mkdir()
        a = cli("render", r1, cwd=c1, env=dict(ENV, PYTHONHASHSEED="0"))
        b = cli("render", r2, cwd=c2, env=dict(ENV, PYTHONHASHSEED="4242"))
        self.assertEqual(a[0], 0)
        self.assertEqual(b[0], 0)
        self.assertEqual(tree_bytes(r1 / "build/screens"), tree_bytes(r2 / "build/screens"))


if __name__ == "__main__":
    unittest.main()
