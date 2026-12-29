"""SS-00~SS-08(설정, 폴더·파일 배치, 등록부) 사례 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k layout"""
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import EXAMPLE, only, replace  # noqa: E402

RULES = tuple(f"SS-{n:02d}" for n in range(9))
D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
MODEL = D + "A-001-스플래시-기획-v0.0.1.screen.yaml"
CFG = "screen-spec.config.yaml"
REG = "screen-ids.yaml"
ERR, WARN = "오류", "경고"


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def move(edits, old, new):
    edits[old] = None
    edits[new] = read(old)


def rename_folder(folder_name, file_stem):
    """예시 화면 폴더와 두 파일을 새 이름으로 옮긴다."""
    edits = {}
    for old in (MD, MODEL):
        suffix = old.rsplit("-기획-", 1)[1]
        move(edits, old, f"raw/sample/{folder_name}/{file_stem}-기획-{suffix}")
    return edits


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, edits, expected, *, rules=RULES):
        root, sha = lintcase.make_repo(self.dir, edits)
        code, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *rules), Counter(expected))
        if any(k[1] == ERR for k in expected):
            self.assertEqual(code, 1)

    def test_config_missing(self):
        self.check({CFG: None}, [("SS-00", ERR, CFG)])

    def test_config_broken_yaml_no_traceback(self):
        root, sha = lintcase.make_repo(self.dir, {CFG: "apps: [\n"})
        res = subprocess.run(lintcase.CLI + ["lint", "--root", str(root), "--base", sha],
                             capture_output=True, text=True, encoding="utf-8", check=False)
        self.assertEqual(res.stderr, "")
        self.assertEqual(res.returncode, 1)
        _, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *RULES), Counter([("SS-00", ERR, CFG)]))

    def test_app_name_format(self):
        self.check(dict([replace(CFG, "  sample:", "  Sample:")]), [
            ("SS-00", ERR, CFG), ("SS-00", ERR, "raw/sample/"), ("SS-00", ERR, REG)])

    def test_prefix_in_two_apps(self):
        self.check(dict([replace(CFG, "build:\n", "  other:\n    id_prefixes: [A]\nbuild:\n")]),
                   [("SS-00", ERR, CFG)])

    def test_build_not_ignored(self):
        self.check({".gitignore": None}, [("SS-00", WARN, CFG)])

    def test_file_in_app_folder(self):
        self.check({"raw/sample/readme.md": "x"}, [("SS-01", ERR, "raw/sample/readme.md")])

    def test_non_screen_folder_in_app(self):
        self.check({"raw/sample/notes/x.md": "x"}, [("SS-01", ERR, "raw/sample/notes/")])

    def test_subfolder_in_screen_folder(self):
        self.check({D + "sub/x.md": "x"}, [("SS-01", ERR, D + "sub/x.md")])

    def test_prefix_not_in_app(self):
        edits = rename_folder("Z-001_스플래시", "Z-001-스플래시")
        edits.update(dict([replace(REG, "A-001:", "Z-001:")]))
        self.check(edits, [("SS-02", ERR, "raw/sample/Z-001_스플래시/")])

    def test_filename_mismatch(self):
        new = D + "A-001-스플래시-정책-v0.0.1.md"
        edits = {}
        move(edits, MD, new)
        self.check(edits, [("SS-03", ERR, new), ("SS-06", ERR, MODEL)])

    def test_filename_wrong_id_name_or_extension(self):
        # 폴더 A-001_스플래시에 형식은 맞지만 ID·이름·확장자가 폴더와 다른 파일을 하나씩 더한다
        for n, name in enumerate(("A-002-스플래시-기획-v0.0.1.md", "A-001-시작-기획-v0.0.1.md",
                                  "A-001-스플래시-기획-v0.0.1.txt")):
            with self.subTest(name=name):
                sub = self.dir / f"c{n}"
                sub.mkdir()
                root, sha = lintcase.make_repo(sub, {D + name: "x"})
                code, got = lintcase.lint(root, sha)
                self.assertEqual(only(got, *RULES), Counter([("SS-03", ERR, D + name)]))
                self.assertEqual(code, 1)

    def test_name_format(self):
        edits = rename_folder("A-001_스플래시--화면", "A-001-스플래시--화면")
        edits.update(dict([replace(REG, "스플래시", "스플래시--화면")]))
        self.check(edits, [("SS-04", ERR, "raw/sample/A-001_스플래시--화면/")])

    def test_nfd_path_reaches_output_unchanged(self):
        nfd = unicodedata.normalize("NFD", "스플래시")
        self.assertNotEqual(nfd, "스플래시")
        # APFS는 NFC·NFD 폴더를 같은 이름으로 본다. 옛 폴더를 지운 뒤에 NFD 폴더를 만든다.
        root, sha = lintcase.make_repo(self.dir, {MD: None, MODEL: None})
        (root / D).rmdir()
        folder = f"raw/sample/A-001_{nfd}/"
        for old in (MD, MODEL):
            new = f"{folder}A-001-{nfd}-기획-{old.rsplit('-기획-', 1)[1]}"
            (root / new).parent.mkdir(parents=True, exist_ok=True)
            (root / new).write_text(read(old), encoding="utf-8")
        lintcase._git(root, "add", "-A")
        lintcase._git(root, "commit", "-q", "-m", "nfd")
        _, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *RULES), Counter([("SS-04", ERR, folder)]))
        self.assertNotEqual(folder, unicodedata.normalize("NFC", folder))

    def test_version_format(self):
        edits = {}
        for old in (MD, MODEL):
            move(edits, old, old.replace("v0.0.1", "v0.0.01"))
        self.check(edits, [("SS-05", ERR, p.replace("v0.0.1", "v0.0.01")) for p in (MD, MODEL)])

    def test_minimum_version(self):
        edits = {}
        for old in (MD, MODEL):
            move(edits, old, old.replace("v0.0.1", "v0.0.2"))
        self.check(edits, [("SS-05", ERR, D)])

    def test_pair_missing(self):
        self.check({MODEL: None}, [("SS-06", ERR, MD)])

    def test_duplicate_filename_outside_app(self):
        dup = "raw/misc/A-001-스플래시-기획-v0.0.1.md"
        self.check({dup: "x"}, [("SS-07", ERR, MD), ("SS-07", ERR, dup)])

    def test_same_id_two_folders(self):
        edits = {}
        for old in (MD, MODEL):
            suffix = old.rsplit("-기획-", 1)[1]
            edits[f"raw/sample/A-001_스플래시2/A-001-스플래시2-기획-{suffix}"] = read(old)
        two = "raw/sample/A-001_스플래시2/"
        self.check(edits, [("SS-07", ERR, D), ("SS-07", ERR, two), ("SS-08", ERR, two)])

    def test_registry_broken(self):
        self.check({REG: "A-001: [\n"}, [("SS-08", ERR, REG)])

    def test_registry_key_format(self):
        text = read(REG) + "A-0001: {name: x, app: sample}\n"
        self.check({REG: text}, [("SS-08", ERR, REG)])

    def test_registry_duplicate_key(self):
        text = read(REG) + "A-001: {name: 스플래시, app: sample}\n"
        self.check({REG: text}, [("SS-08", ERR, REG)])

    def test_unregistered_folder(self):
        text = "".join(l for l in read(REG).splitlines(True) if not l.startswith("A-001"))
        self.check({REG: text}, [("SS-08", ERR, D)])

    def test_registered_name_differs(self):
        self.check(dict([replace(REG, "스플래시", "시작")]), [("SS-08", ERR, D)])


if __name__ == "__main__":
    unittest.main()
