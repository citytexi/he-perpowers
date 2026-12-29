"""테스트 모듈을 프로세스 여러 개로 나눠 돌린다. 통과하면 한 줄, 실패하면 실패한 모듈의 출력만 낸다.

    python3 tests/screen-spec/run.py                     # 전체
    python3 tests/screen-spec/run.py test_sync test_josa # 고른 모듈만
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run_module(name):
    """(이름, 돌린 테스트 수, 통과 여부, 출력). 테스트를 하나도 찾지 못한 모듈은 실패로 본다."""
    # -B: 동시에 도는 모듈이 __pycache__를 만들면 test_init_compat의 바이트코드 검사가 깨진다
    res = subprocess.run([sys.executable, "-B", "-m", "unittest", name], cwd=HERE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", check=False)
    ran = re.search(r"^Ran (\d+) tests? in", res.stdout, re.M)
    count = int(ran.group(1)) if ran else 0
    return name, count, res.returncode == 0 and count > 0, res.stdout


def main():
    parser = argparse.ArgumentParser(description="screen-spec 테스트를 병렬로 돌린다.")
    parser.add_argument("modules", nargs="*", help="모듈 이름(기본은 전체)")
    parser.add_argument("-j", "--jobs", type=int, default=min(8, os.cpu_count() or 1))
    args = parser.parse_args()
    # 큰 파일이 대체로 오래 걸린다. 먼저 시작해야 끝에 하나만 남아 기다리는 시간이 준다
    files = sorted(HERE.glob("test_*.py"), key=lambda f: -f.stat().st_size)
    names = [Path(m).stem for m in args.modules] or [f.stem for f in files]
    start = time.monotonic()
    with ThreadPoolExecutor(max(1, args.jobs)) as pool:
        results = list(pool.map(run_module, names))
    failed = [r for r in results if not r[2]]
    for name, _, _, output in failed:
        print(f"=== {name}\n{output.rstrip()}\n")
    total = sum(r[1] for r in results)
    print(f"{'실패: ' + ', '.join(r[0] for r in failed) if failed else '통과'}"
          f" (모듈 {len(results)}개, 테스트 {total}개, {time.monotonic() - start:.0f}초)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
