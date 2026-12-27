"""screen-spec map 명령 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k map_cmd"""
import datetime
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

import lintcase  # noqa: E402
from screen_spec import map_cmd  # noqa: E402
from screen_spec.model import flowmap  # noqa: E402

D1, D2 = datetime.date(2026, 11, 1), datetime.date(2026, 11, 30)


def kinds(lines):
    return [l.split("\t")[0] for l in lines]


class MapCmdTest(unittest.TestCase):
    def repo(self, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root, _ = lintcase.make_repo(tmp.name, **kw)
        return Path(root)

    def test_create_then_keep(self):
        root = self.repo(edits={map_cmd.MAP_REL: None}, map=False)
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual((lines, code), ([f"생성\t{map_cmd.MAP_REL}"], 0))
        first = (root / map_cmd.MAP_REL).read_bytes()
        lines, code = map_cmd.run(root, False, D2)
        self.assertEqual((lines, code), ([f"유지\t{map_cmd.MAP_REL}"], 0))
        self.assertEqual((root / map_cmd.MAP_REL).read_bytes(), first)

    def test_update(self):
        root = self.repo()
        map_cmd.run(root, False, D1)
        path = root / map_cmd.MAP_REL
        path.write_text(path.read_text(encoding="utf-8") + "\n손 편집\n", encoding="utf-8")
        lines, code = map_cmd.run(root, False, D2)
        self.assertEqual((lines, code), ([f"갱신\t{map_cmd.MAP_REL}"], 0))
        self.assertNotIn("손 편집", path.read_text(encoding="utf-8"))

    def test_check_reports_needed(self):
        root = self.repo(edits={map_cmd.MAP_REL: None}, map=False)
        lines, code = map_cmd.run(root, True, D1)
        self.assertEqual((lines, code), ([f"갱신 필요\t{map_cmd.MAP_REL}"], 1))
        self.assertFalse((root / map_cmd.MAP_REL).exists())

    def test_refuse_unmarked(self):
        root = self.repo()
        path = root / map_cmd.MAP_REL
        path.write_text("# 내 지도\n", encoding="utf-8")
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual(code, 1)
        self.assertEqual(kinds(lines), ["오류"])
        self.assertIn("표식 없음", lines[0])
        self.assertEqual(path.read_text(encoding="utf-8"), "# 내 지도\n")

    def test_refuse_newer(self):
        root = self.repo()
        path = root / map_cmd.MAP_REL
        text = "---\ntags: [screen-map]\nupdated: 2026-11-01\n---\n<!-- screen-spec-map 9.0.0 -->\n"
        path.write_text(text, encoding="utf-8")
        for check in (False, True):
            lines, code = map_cmd.run(root, check, D1)
            self.assertEqual(code, 1)
            self.assertEqual(lines, [f"오류\t{map_cmd.MAP_REL}\t더 새 플러그인(9.0.0)이 만든 지도다. 플러그인을 업데이트한다"])
            self.assertEqual(path.read_text(encoding="utf-8"), text)

    def test_unreadable_existing_kept(self):
        root = self.repo()
        path = root / map_cmd.MAP_REL
        path.write_bytes(b"\xff\xfe")
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual((kinds(lines), code), (["오류"], 1))
        self.assertIn("UnicodeDecodeError", lines[0])
        self.assertEqual(path.read_bytes(), b"\xff\xfe")

    def test_wiki_uninit(self):
        root = self.repo(wiki=False)
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["오류\twiki/\t위키가 초기화되지 않았다. screen-spec init 또는 sync를 먼저 실행한다"])

    def test_no_config(self):
        root = self.repo(edits={"screen-spec.config.yaml": None})
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual((kinds(lines), code), (["오류"], 1))

    def test_registry_missing(self):
        root = self.repo(edits={"screen-ids.yaml": None})
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["오류\tscreen-ids.yaml\t등록부를 읽을 수 없어 지도를 만들지 않았다"])

    def test_exception_keeps_old(self):
        root = self.repo()
        map_cmd.run(root, False, D1)
        path = root / map_cmd.MAP_REL
        old = path.read_bytes()
        with mock.patch.object(flowmap, "build", side_effect=RuntimeError("boom\n둘째 줄")):
            lines, code = map_cmd.run(root, False, D2)
        self.assertEqual((lines, code), ([f"오류\t{map_cmd.MAP_REL}\tRuntimeError: boom"], 1))
        self.assertEqual(path.read_bytes(), old)

    def test_exception_before_build_is_one_line(self):
        """설정·위키 상태를 읽다 난 예외도 traceback 대신 오류 한 줄, 종료 코드 1이다. 기존 지도는 그대로다."""
        root = self.repo()
        map_cmd.run(root, False, D1)
        path = root / map_cmd.MAP_REL
        old = path.read_bytes()
        for target, name in ((map_cmd, "build_context"), (map_cmd.wiki, "state")):
            with self.subTest(name), mock.patch.object(target, name, side_effect=RuntimeError("boom\n둘째 줄")):
                lines, code = map_cmd.run(root, False, D2)
                self.assertEqual((lines, code), ([f"오류\t{map_cmd.MAP_REL}\tRuntimeError: boom"], 1))
                self.assertEqual(path.read_bytes(), old)

    def test_symlink_refused(self):
        root = self.repo(edits={map_cmd.MAP_REL: None}, map=False)
        target = root / "other.md"
        target.write_text("x", encoding="utf-8")
        os.symlink(target, root / map_cmd.MAP_REL)
        lines, code = map_cmd.run(root, False, D1)
        self.assertEqual((kinds(lines), code), (["오류"], 1))
        self.assertEqual(target.read_text(encoding="utf-8"), "x")

    def test_crlf_bom_checkout_kept(self):
        root = self.repo()
        path = root / map_cmd.MAP_REL
        lf = path.read_bytes()
        crlf = lf.replace(b"\n", b"\r\n")
        for data in (crlf, b"\xef\xbb\xbf" + lf, b"\xef\xbb\xbf" + crlf):
            path.write_bytes(data)
            self.assertEqual(map_cmd.run(root, True, D2), ([f"유지\t{map_cmd.MAP_REL}"], 0))
            self.assertEqual(map_cmd.run(root, False, D2), ([f"유지\t{map_cmd.MAP_REL}"], 0))
            self.assertEqual(path.read_bytes(), data)

    def test_crlf_stale_updated(self):
        root = self.repo()
        path = root / map_cmd.MAP_REL
        lf = path.read_bytes()
        path.write_bytes((lf + "\n손 편집\n".encode("utf-8")).replace(b"\n", b"\r\n"))
        self.assertEqual(map_cmd.run(root, True, D2), ([f"갱신 필요\t{map_cmd.MAP_REL}"], 1))
        self.assertEqual(map_cmd.run(root, False, D2), ([f"갱신\t{map_cmd.MAP_REL}"], 0))
        # 갱신하면 새 표식으로 쓴다(예시 지도의 표식은 0.1.2다)
        want = map_cmd.MARKER_RE.sub(f"<!-- screen-spec-map {map_cmd.MAP_VERSION} -->", lf.decode("utf-8"), 1)
        self.assertEqual(path.read_bytes(), want.encode("utf-8"))

    def test_marker_only_difference_kept(self):
        # 표식만 낮은 지도는 map과 map --check 모두 유지하고 파일 바이트가 그대로다
        root = self.repo()
        path = root / map_cmd.MAP_REL
        text = path.read_text(encoding="utf-8")
        for old in ("0.1.2", "0.0.9"):
            path.write_text(map_cmd.MARKER_RE.sub(f"<!-- screen-spec-map {old} -->", text, 1), encoding="utf-8")
            before = path.read_bytes()
            for check in (True, False):
                self.assertEqual(map_cmd.run(root, check, D2), ([f"유지\t{map_cmd.MAP_REL}"], 0))
            self.assertEqual(path.read_bytes(), before)

    def test_old_marker_stale_body_rewritten(self):
        # 표식이 낮고 본문이 다르면 갱신하고 새 표식을 쓴다
        root = self.repo()
        path = root / map_cmd.MAP_REL
        marker = f"<!-- screen-spec-map {map_cmd.MAP_VERSION} -->"
        text = map_cmd.MARKER_RE.sub("<!-- screen-spec-map 0.1.2 -->", path.read_text(encoding="utf-8"), 1)
        path.write_text(text + "\n손 편집\n", encoding="utf-8")
        self.assertEqual(map_cmd.run(root, True, D2), ([f"갱신 필요\t{map_cmd.MAP_REL}"], 1))
        self.assertEqual(map_cmd.run(root, False, D2), ([f"갱신\t{map_cmd.MAP_REL}"], 0))
        self.assertIn(marker, path.read_text(encoding="utf-8"))
        self.assertNotIn("손 편집", path.read_text(encoding="utf-8"))

    def test_cli_map(self):
        root = self.repo(edits={map_cmd.MAP_REL: None}, map=False)
        res = subprocess.run(lintcase.CLI + ["map", "--root", str(root)], capture_output=True, text=True,
                             encoding="utf-8", env=dict(os.environ, **lintcase.GIT_ISOLATION))
        self.assertEqual(res.stderr, "")
        self.assertEqual(res.stdout, f"생성\t{map_cmd.MAP_REL}\n")
        self.assertEqual(res.returncode, 0)

    def test_example_map_is_current(self):
        lines, code = map_cmd.run(lintcase.EXAMPLE, True, lintcase.MAP_DATE)
        self.assertEqual((kinds(lines), code), (["유지"], 0))


if __name__ == "__main__":
    unittest.main()
