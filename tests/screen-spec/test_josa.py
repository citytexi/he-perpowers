"""조사 고르기 테스트. 실행: python3 -m unittest discover -s tests/screen-spec -k josa"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugins" / "screen-spec" / "scripts"))

from screen_spec import josa  # noqa: E402


class JosaTest(unittest.TestCase):
    def test_screen_ids_by_last_digit(self):
        # 숫자는 읽는 소리로: 영·일·삼·육·칠·팔은 받침이 있고 이·사·오·구는 없다
        for sid, iga, eunneun in (("A-001", "이", "은"), ("A-002", "가", "는"), ("A-003", "이", "은"),
                                  ("A-004", "가", "는"), ("A-005", "가", "는"), ("A-006", "이", "은"),
                                  ("A-007", "이", "은"), ("A-008", "이", "은"), ("A-009", "가", "는"),
                                  ("A-010", "이", "은")):
            self.assertEqual((josa.iga(sid), josa.eunneun(sid)), (iga, eunneun), sid)

    def test_euro(self):
        # 받침이 없거나 ㄹ 받침이면 로, 그 밖의 받침이면 으로
        for word, want in (("A-001", "로"), ("A-002", "로"), ("A-003", "으로"), ("A-006", "으로"),
                           ("A-007", "로"), ("A-008", "로"), ("A-010", "으로"),
                           ("스플래시", "로"), ("서울", "로"), ("로그인", "으로"), ("file", "로"),
                           ("name", "으로"), ("map", "으로"), ("data", "로")):
            self.assertEqual(josa.euro(word), want, word)

    def test_hangul_and_latin(self):
        self.assertEqual([josa.iga(w) for w in ("홈", "스플래시", "title", "name", "type", "id")],
                         ["이", "가", "이", "이", "이", "가"])
        self.assertEqual(josa.ieoya("문자열"), "이어야")
        self.assertEqual(josa.ieoya("목록 하나"), "여야")

    def test_trailing_quote_and_empty(self):
        self.assertEqual(josa.iga("'홈'"), "이")
        self.assertEqual(josa.iga(""), "가")


if __name__ == "__main__":
    unittest.main()
