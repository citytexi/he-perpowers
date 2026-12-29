"""SS-00~SS-08(설정, 폴더·파일 배치, 등록부) 사례 테스트."""
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import lintcase  # noqa: E402
from lintcase import CFG, EXAMPLE, only, replace  # noqa: E402

RULES = tuple(f"SS-{n:02d}" for n in range(9))
D = lintcase.MODEL_DIR
MD = D + "A-001-스플래시-기획-v0.0.1.md"
MODEL = lintcase.V001
REG = "screen-ids.yaml"
ERR, WARN = "오류", "경고"


def read(rel):
    return (EXAMPLE / rel).read_text(encoding="utf-8")


def rename(new_of):
    """예시 화면의 두 파일을 new_of(옛 경로)로 옮긴다."""
    edits = {}
    for old in (MD, MODEL):
        edits[old] = None
        edits[new_of(old)] = read(old)
    return edits


def in_folder(folder_name, file_stem):
    return lambda old: f"raw/sample/{folder_name}/{file_stem}-기획-{old.rsplit('-기획-', 1)[1]}"


class LayoutTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def check(self, edits, expected, *, rules=RULES, git=False):
        root, sha = lintcase.make_repo(self.dir, edits, git=git, wiki=False)
        code, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *rules), Counter(expected))
        if any(k[1] == ERR for k in expected):
            self.assertEqual(code, 1)

    # --- SS-00
    def test_config_broken_yaml(self):
        self.check({CFG: "apps: [\n"}, [("SS-00", ERR, CFG)])

    def test_app_name_format(self):
        self.check(dict([replace(CFG, "  sample:", "  Sample:")]), [
            ("SS-00", ERR, CFG), ("SS-00", ERR, "raw/sample/"), ("SS-00", ERR, REG)])

    def test_prefix_in_two_apps(self):
        self.check(dict([replace(CFG, "build:\n", "  other:\n    id_prefixes: [A]\nbuild:\n")]),
                   [("SS-00", ERR, CFG)])

    def test_build_not_ignored(self):
        # build.commit 키가 없으면 false로 본다
        for config in (read(CFG), replace(CFG, "build:\n  commit: false\n", "build: {}\n")[1]):
            with self.subTest(config=config):
                root, sha = lintcase.make_repo(tempfile.mkdtemp(dir=self.dir), {CFG: config, ".gitignore": None},
                                               wiki=False)
                self.assertEqual(only(lintcase.lint(root, sha)[1], *RULES), Counter([("SS-00", WARN, CFG)]))

    # --- SS-01, SS-03
    def test_misplaced_and_misnamed_files(self):
        # 폴더에 형식은 맞지만 ID·이름·확장자가 폴더와 다른 파일도 하나씩 더한다
        names = ("A-002-스플래시-기획-v0.0.1.md", "A-001-시작-기획-v0.0.1.md", "A-001-스플래시-기획-v0.0.1.txt")
        self.check({"raw/sample/readme.md": "x", "raw/sample/notes/x.md": "x", D + "sub/y.md": "x",
                    **{D + n: "x" for n in names}},
                   [("SS-01", ERR, "raw/sample/readme.md"), ("SS-01", ERR, "raw/sample/notes/"),
                    ("SS-01", ERR, D + "sub/y.md"), *(("SS-03", ERR, D + n) for n in names)])

    def test_filename_mismatch(self):
        new = D + "A-001-스플래시-정책-v0.0.1.md"
        self.check({MD: None, new: read(MD)}, [("SS-03", ERR, new), ("SS-06", ERR, MODEL)])

    # --- SS-02, SS-04
    def test_prefix_not_in_app(self):
        self.check({**rename(in_folder("Z-001_스플래시", "Z-001-스플래시")), **dict([replace(REG, "A-001:", "Z-001:")])},
                   [("SS-02", ERR, "raw/sample/Z-001_스플래시/")])

    def test_name_format(self):
        self.check({**rename(in_folder("A-001_스플래시--화면", "A-001-스플래시--화면")),
                    **dict([replace(REG, "스플래시", "스플래시--화면")])},
                   [("SS-04", ERR, "raw/sample/A-001_스플래시--화면/")])

    def test_nfd_path_reaches_output_unchanged(self):
        nfd = unicodedata.normalize("NFD", "스플래시")
        self.assertNotEqual(nfd, "스플래시")
        # APFS는 NFC·NFD 폴더를 같은 이름으로 본다. 옛 폴더를 지운 뒤에 NFD 폴더를 만든다.
        root, sha = lintcase.make_repo(self.dir, {MD: None, MODEL: None}, wiki=False)
        (root / D).rmdir()
        folder = f"raw/sample/A-001_{nfd}/"
        (root / folder).mkdir()
        for old in (MD, MODEL):
            (root / in_folder(f"A-001_{nfd}", f"A-001-{nfd}")(old)).write_text(read(old), encoding="utf-8")
        lintcase._git(root, "add", "-A")
        lintcase._git(root, "commit", "-q", "-m", "nfd")
        _, got = lintcase.lint(root, sha)
        self.assertEqual(only(got, *RULES), Counter([("SS-04", ERR, folder)]))

    # --- SS-05, SS-06
    def test_version_format(self):
        edits = rename(lambda old: old.replace("v0.0.1", "v0.0.01"))
        self.check(edits, [("SS-05", ERR, p) for p in edits if edits[p] is not None])

    def test_minimum_version(self):
        self.check(rename(lambda old: old.replace("v0.0.1", "v0.0.2")), [("SS-05", ERR, D)])

    def test_pair_missing(self):
        # 모델과 비교하는 기획 문서 규칙은 건너뛰고 SS-06만 난다
        self.check({MODEL: None}, [("SS-06", ERR, MD)], rules=RULES + ("SS-11", "SS-12", "SS-17", "SS-18"))

    # --- SS-07, SS-08
    def test_duplicates(self):
        # 앱 폴더 밖의 같은 파일명, 같은 화면 ID의 폴더 둘
        dup, two = "raw/misc/A-001-스플래시-기획-v0.0.1.md", "raw/sample/A-001_스플래시2/"
        second = in_folder("A-001_스플래시2", "A-001-스플래시2")
        self.check({dup: "x", second(MD): read(MD), second(MODEL): read(MODEL)},
                   [("SS-07", ERR, MD), ("SS-07", ERR, dup), ("SS-07", ERR, D), ("SS-07", ERR, two),
                    ("SS-08", ERR, two)])

    def test_registry_broken(self):
        self.check({REG: "A-001: [\n"}, [("SS-08", ERR, REG)])

    def test_registry_key_format_and_missing_screen(self):
        text = "".join(l for l in read(REG).splitlines(True) if not l.startswith("A-001"))
        self.check({REG: text + "A-0001: {name: x, app: sample}\n"}, [("SS-08", ERR, REG), ("SS-08", ERR, D)])

    def test_registered_name_differs(self):
        self.check(dict([replace(REG, "스플래시", "시작")]), [("SS-08", ERR, D)])


if __name__ == "__main__":
    unittest.main()
