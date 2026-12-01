"""조사 고르기. 앞말의 받침에 따라 이/가, 은/는, (으)로 등을 고른다.

받침 판정: 한글은 음절의 종성으로, 숫자는 읽는 소리로, 로마자는 흔한 영어 끝소리로 어림한다.
화면 ID(`A-001`)는 끝 숫자를 읽는 소리로 본다(001: 일).
"""

_FINAL_DIGITS = "013678"   # 영 일 삼 육 칠 팔
_RIEUL_DIGITS = "178"   # 일 칠 팔
_FINAL_LATIN_ENDINGS = ("le", "me", "ne", "pe")  # title, name, type: 끝 e가 소리 나지 않는다
_FINAL_LATIN = "lmnp"
_RIEUL = 8   # 종성 ㄹ의 번호
_STRIP = " '\")]"


def _last(text):
    word = text.rstrip(_STRIP)
    return word, (word[-1] if word else "")


def has_final(text):
    word, ch = _last(text)
    if not ch:
        return False
    if "가" <= ch <= "힣":
        return (ord(ch) - ord("가")) % 28 != 0
    if ch.isdigit():
        return ch in _FINAL_DIGITS
    low = word.lower()
    return low.endswith(_FINAL_LATIN_ENDINGS) or low[-1] in _FINAL_LATIN


def _final_rieul(text):
    word, ch = _last(text)
    if not ch:
        return False
    if "가" <= ch <= "힣":
        return (ord(ch) - ord("가")) % 28 == _RIEUL
    if ch.isdigit():
        return ch in _RIEUL_DIGITS
    low = word.lower()
    return low.endswith("le") or low[-1] == "l"


def iga(word):
    return "이" if has_final(word) else "가"


def eunneun(word):
    return "은" if has_final(word) else "는"


def ieoya(word):
    return "이어야" if has_final(word) else "여야"


def euro(word):
    """받침이 없거나 ㄹ 받침이면 `로`, 그 밖의 받침이면 `으로`."""
    return "으로" if has_final(word) and not _final_rieul(word) else "로"
