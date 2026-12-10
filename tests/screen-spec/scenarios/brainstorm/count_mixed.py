#!/usr/bin/env python3
"""brainstorm 시나리오 원문에서 결정 선택지에 이유가 섞인 추천 예시를 센다(#55).

사용: python3 count_mixed.py <원문.md>...

대상은 어시스턴트 메시지의 선택지 블록(마지막 두 번호가 `미확정`·`직접 입력`인 번호 목록)이다.
목록 바로 앞 물음 줄에 "이유"가 있으면 이유 질문이라 뺀다. 예시마다 따옴표·백틱 안 글(문구 후보)을
지운 뒤 두 문장 이상이면 `가`, 아니면 까닭 말이 있으면 `나`로 센다. 방식을 말하는 "반복해서" 같은 말은
까닭 말로 보지 않는다.
출력은 걸린 예시마다 `원문<탭>어시스턴트 N<탭>가|나<탭>예시`, 끝 줄 `합계<탭>N`.
판정은 하지 않는다. 정상 종료 0, 인자·파일 오류 2.
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

REASON_WORDS = ("해서", "라서", "니까", "때문", "므로", "위해", "려고")
# 까닭이 아니라 방식을 말하는 말. 까닭 말을 찾기 전에 지운다.
MANNER_WORDS = ("반복해서", "계속해서", "연속해서")
TAIL = ["미확정", "직접 입력"]
HEADING = re.compile(r"^### (어시스턴트|사용자) (\d+)\s*$", re.M)
OPTION = re.compile(r"^(\d+)\. (.*)$")
QUOTED = re.compile(r'"[^"]*"|`[^`]*`|“[^”]*”')


def assistant_blocks(text: str) -> list[tuple[int, str]]:
    marks = list(HEADING.finditer(text))
    out = []
    for i, m in enumerate(marks):
        if m.group(1) != "어시스턴트":
            continue
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((int(m.group(2)), text[m.end():end]))
    return out


def choice_lists(block: str) -> list[tuple[str, list[str]]]:
    """(목록 바로 앞 물음 줄, 추천 예시들). 선택지 블록만 낸다."""
    found, question, opts = [], "", []

    def flush():
        if len(opts) >= 2 and opts[-2:] == TAIL:
            found.append((question, opts[:-2]))

    for line in block.splitlines():
        m = OPTION.match(line.strip())
        if m:
            opts.append(m.group(2).strip())
            continue
        if line.strip():
            flush()
            opts = []
            question = line.strip()
    flush()
    return found


def kind(option: str) -> str | None:
    bare = QUOTED.sub("", option)
    if re.search(r"\. \S", bare):
        return "가"
    for w in MANNER_WORDS:
        bare = bare.replace(w, "")
    if any(w in bare for w in REASON_WORDS):
        return "나"
    return None


def count(path: Path) -> list[tuple[int, str, str]]:
    hits = []
    for n, block in assistant_blocks(path.read_text(encoding="utf-8")):
        for question, opts in choice_lists(block):
            if "이유" in question:
                continue
            for o in opts:
                k = kind(o)
                if k:
                    hits.append((n, k, o))
    return hits


def main(argv: list[str]) -> int:
    if not argv:
        print("오류: 원문 파일을 하나 이상 주세요", file=sys.stderr)
        return 2
    total = 0
    rows = []
    for a in argv:
        p = Path(a)
        try:
            hits = count(p)
        except (OSError, UnicodeDecodeError) as e:
            print(f"오류: {a}: {e}", file=sys.stderr)
            return 2
        rows += [f"{p.name}\t어시스턴트 {n}\t{k}\t{o}" for n, k, o in hits]
        total += len(hits)
    for r in rows:
        print(r)
    print(f"합계\t{total}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
