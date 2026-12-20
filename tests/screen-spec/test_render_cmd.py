"""screen-spec render 명령: 쓰기·유지·삭제·--check·--screen·링크 거부·결정성."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lintcase  # noqa: E402
sys.path.insert(0, str(lintcase.PLUGIN / "scripts"))
from lintcase import CLI, DOC2, M2, MODEL_DIR, fixture02, make_repo, with_v010  # noqa: E402
from screen_spec import diff_cmd, render, render_cmd  # noqa: E402
from screen_spec.render import source  # noqa: E402

OUT = "build/screens/"
APP = OUT + "sample/A-001_스플래시/"
V1 = APP + "A-001-스플래시-기획-v0.0.1.html"
V2 = APP + "A-001-스플래시-기획-v0.1.0.html"
M1 = MODEL_DIR + "A-001-스플래시-기획-v0.0.1.screen.yaml"
INDEX = OUT + "index.html"
ENV = dict(os.environ, **lintcase.GIT_ISOLATION)


def cli(root, *args, cwd=None, env=None):
    res = subprocess.run(CLI + ["render", "--root", str(root), *args], capture_output=True, text=True,
                         encoding="utf-8", env=env or ENV, cwd=cwd, check=False)
    return res.returncode, res.stdout.splitlines(), res.stderr


def tree_bytes(base):
    return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(Path(base).rglob("*")) if p.is_file()}


class SingleSourceCase(unittest.TestCase):
    def test_no_out_dir_or_nfc_copies(self):
        for mod in (diff_cmd, render_cmd):
            self.assertFalse(hasattr(mod, "_nfc"), mod.__name__)
            self.assertFalse(hasattr(mod, "OUT_DIR"), mod.__name__)
            self.assertFalse(hasattr(mod, "unicodedata"), mod.__name__)

    def test_draft_and_save_have_no_nfc_copies(self):
        from screen_spec import draft_check, draft_folder, fsutil, save_cmd
        for mod in (draft_folder, draft_check, save_cmd):
            self.assertFalse(hasattr(mod, "_nfc"), mod.__name__)
            self.assertFalse(hasattr(mod, "unicodedata"), mod.__name__)
        self.assertIs(source.nfc, fsutil.nfc)

    # 배포된 버전 해시(지도 map-versions.txt 0.1.2, 생성 generated-versions.txt 0.1.1)가 덮는 원본이라 지금은 손대지 않는다.
    # 고치면 그 버전을 올려야 해 대상 저장소의 지도·생성 결과가 바뀐다. 다음에 그 버전을 올릴 때 fsutil.nfc로 옮기고 여기서 뺀다.
    # 값은 파일마다 unicodedata 가져오기와 unicodedata 정규화 호출 수다(사본이 늘면 수가 바뀌어 실패한다)
    NFC_FROZEN = {"lint/core.py": 4, "lint/wiki.py": 2, "model/flowmap.py": 2, "wikigen.py": 2, "yamlio.py": 2}

    @staticmethod
    def unicodedata_uses(text):
        """unicodedata를 가져오는 문장과 unicodedata.normalize 호출(별칭·`from unicodedata import normalize` 포함) 수."""
        import ast
        tree = ast.parse(text)
        modules, funcs, n = set(), set(), 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name == "unicodedata":
                        modules.add(a.asname or a.name)
                        n += 1
            elif isinstance(node, ast.ImportFrom) and node.module == "unicodedata":
                n += 1
                funcs.update(a.asname or a.name for a in node.names if a.name == "normalize")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                f = node.func
                if isinstance(f, ast.Attribute) and f.attr == "normalize" and isinstance(f.value, ast.Name) and f.value.id in modules:
                    n += 1
                elif isinstance(f, ast.Name) and f.id in funcs:
                    n += 1
        return n

    def test_unicodedata_uses_counter(self):
        count = self.unicodedata_uses
        self.assertEqual(count("import unicodedata\nunicodedata.normalize(form, s)\n"), 2)
        self.assertEqual(count("import unicodedata as u\nu.normalize('NFC', s)\n"), 2)
        self.assertEqual(count("from unicodedata import normalize\nnormalize(form, s)\n"), 2)
        self.assertEqual(count("from unicodedata import normalize as n\nn('NFC', s)\n"), 2)
        self.assertEqual(count("from .model.normal import normalize\nnormalize(model)\n"), 0)

    def test_one_nfc_function_in_package(self):
        # NFC 정규화는 fsutil.nfc 한 곳에서만 한다. 다른 모듈에 unicodedata 가져오기나 정규화 사본이 생기면 실패한다
        pkg = lintcase.PLUGIN / "scripts" / "screen_spec"
        found = {}
        for p in sorted(pkg.rglob("*.py")):
            if p.name == "fsutil.py":
                continue
            n = self.unicodedata_uses(p.read_text(encoding="utf-8"))
            if n:
                found[p.relative_to(pkg).as_posix()] = n
        self.assertEqual(found, self.NFC_FROZEN)

    def test_target_of_is_nfc_lookup(self):
        t = source.FlowTarget("이름", "raw/a/b.screen.yaml")
        nfd = unicodedata.normalize("NFD", "홈-01")
        self.assertIs(source.target_of({"홈-01": t}, nfd), t)
        self.assertIsNone(source.target_of({}, "x"))


class RenderCmdCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp(prefix="ss-render-")
        self.addCleanup(shutil.rmtree, tmp, True)
        self.tmp = tmp
        self.root, _ = make_repo(Path(tmp) / "r", with_v010())

    def run_render(self, *args, root=None, **kw):
        code, out, err = cli(root or self.root, *args, **kw)
        self.assertEqual(err, "")
        return code, out

    def test_create_then_keep(self):
        code1, out1 = self.run_render()
        self.assertEqual(code1, 0)
        self.assertEqual(sorted(l.split("\t")[:2] for l in out1 if l.startswith("생성")),
                         sorted([["생성", INDEX], ["생성", V1], ["생성", V2]]))
        code2, out2 = self.run_render()
        self.assertEqual(code2, 0)
        self.assertTrue(out2 and all(l.startswith("유지\t") for l in out2))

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

    def test_check_mode(self):
        code, out = self.run_render("--check")
        self.assertEqual(code, 1)
        self.assertEqual(sorted(l.split("\t")[0] for l in out), ["갱신 필요"] * 3)
        self.assertFalse((self.root / "build/screens").exists())
        self.run_render()
        code, out = self.run_render("--check")
        self.assertEqual(code, 0)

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
        b_dir = "raw/sample/H-001_홈/"
        a_model = (lintcase.EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.screen.yaml").read_text(encoding="utf-8")
        a_doc = (lintcase.EXAMPLE / MODEL_DIR / "A-001-스플래시-기획-v0.0.1.md").read_text(encoding="utf-8")
        old = "A-001-스플래시-기획-v0.0.1"
        new = "H-001-홈-기획-v0.0.1"
        edits = with_v010({
            b_dir + new + ".screen.yaml": a_model.replace("A-001", "H-001").replace("스플래시", "홈"),
            b_dir + new + ".md": a_doc.replace(old, new).replace("A-001", "H-001").replace("스플래시", "홈"),
        })
        root, _ = make_repo(Path(self.tmp) / "two", edits)
        code, out = self.run_render(root=root)
        b_html = root / (OUT + "sample/H-001_홈/" + new + ".html")
        self.assertTrue(b_html.exists(), out)
        snap = (b_html.read_bytes(), (root / INDEX).read_bytes())
        code, out = self.run_render("--screen", "A-001", root=root)
        self.assertEqual(code, 0, out)
        self.assertEqual((b_html.read_bytes(), (root / INDEX).read_bytes()), snap)
        self.assertFalse(any(l.startswith("삭제\t") for l in out))
        self.assertFalse(any(INDEX in l for l in out))

    def test_screen_filter_same_bytes_with_flow_link(self):
        """흐름 바 링크는 이번 실행이 그리는지가 아니라 그릴 수 있는지로 정한다. --screen 한 화면 렌더도 전체 렌더와 같은 바이트(#80)."""
        root, _ = make_repo(Path(self.tmp) / "flow", lintcase.with_home(with_v010()))
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        full = (root / V2).read_bytes()
        self.assertIn(b'<a class="ss-flow-node" data-kind="screen" href="../H-001_', full)
        (root / V2).unlink()
        code, out = self.run_render("--screen", "A-001", root=root)
        self.assertEqual(code, 0, out)
        self.assertEqual((root / V2).read_bytes(), full)

    def test_unknown_screen(self):
        code, out = self.run_render("--screen", "Z-999")
        self.assertEqual(code, 1)
        self.assertIn("오류\t--screen\tZ-999는 raw/에 없는 화면 ID다", out)

    def test_missing_config(self):
        root, _ = make_repo(Path(self.tmp) / "nocfg", with_v010({"screen-spec.config.yaml": None}))
        code, out = self.run_render(root=root)
        self.assertEqual(code, 1)
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].startswith("오류\tscreen-spec.config.yaml\t"), out)
        self.assertFalse((root / "build").exists())

    def test_missing_doc_warns(self):
        root, _ = make_repo(Path(self.tmp) / "nodoc", with_v010())
        # with_v010가 DOC2를 항상 넣으므로 만든 뒤에 지운다
        (root / DOC2).unlink()
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(l.startswith("경고\t") for l in out), out)
        self.assertTrue((root / V2).exists())

    def test_invalid_config_render_ok(self):
        rel, text = lintcase.replace(lintcase.CFG, "  base_ref: origin/develop\n",
                                     "  base_ref: origin/develop\n  custom_element_max_percent: 0\n")
        root, _ = make_repo(Path(self.tmp) / "badpct", {rel: text})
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
        a = cli(r1, cwd=c1, env=dict(ENV, PYTHONHASHSEED="0"))
        b = cli(r2, cwd=c2, env=dict(ENV, PYTHONHASHSEED="4242"))
        self.assertEqual(a[0], 0)
        self.assertEqual(b[0], 0)
        self.assertEqual(tree_bytes(r1 / "build/screens"), tree_bytes(r2 / "build/screens"))

    def test_examples_render(self):
        root, _ = make_repo(Path(self.tmp) / "ex")
        code, out = self.run_render(root=root)
        self.assertEqual(code, 0, out)
        self.assertIn("생성\t" + V1, out)

    def test_format_option(self):
        code, _ = self.run_render("--format", "html-viewer")
        self.assertEqual(code, 0)
        res = subprocess.run(CLI + ["render", "--root", str(self.root), "--format", "nope"],
                             capture_output=True, text=True, env=ENV, check=False)
        self.assertEqual(res.returncode, 2)


if __name__ == "__main__":
    unittest.main()
