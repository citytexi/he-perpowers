#!/usr/bin/env python3
"""brainstorm 시나리오 중계: 스킬 세션과 사용자 역할 세션을 번갈아 부르고 원문을 적는다.

종료 코드: 표식으로 멈추면 0, --max-turns 초과·인자 오류 2,
claude 실패·is_error·--timeout 초과·준비 실패(원문 위치, 대본 읽기 등) 1.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

MARKERS = ("<<END>>", "<<PAUSE>>")
KILL_DRAIN = 2  # 타임아웃으로 그룹을 죽인 뒤 남은 출력을 기다리는 초

USER_RULES = ("너는 화면 기획을 요청한 사용자다. 대본에 적힌 사실과 지시만 따른다. "
              "대본에 없는 것을 물으면 '모르겠어요. 아직 정하지 못했어요.'라고 답한다. "
              "대본이 표식을 답하라고 한 때에는 표식만 답한다. 답만 쓰고 설명을 붙이지 않는다.")


def marker(reply):
    """문자열 어디에 있든 가장 앞에 나온 표식. 없으면 None."""
    found = [(reply.find(m), m) for m in MARKERS if m in reply]
    return min(found)[1] if found else None


def allowed_tools(checkout):
    # python3는 허용하지 않는다: python3 -c로 raw/에 쓸 수 있다. screen-spec은 --plugin-dir의 bin/으로 PATH에 있다
    # mv는 초안 파일 이름을 bump 버전으로 바꿀 때만 쓴다. 규칙은 명령 글자의 앞부분을 보므로 따옴표 형태도 적는다
    return ("Bash(screen-spec *),Bash(git show *),Bash(git diff *),Bash(git status*),"
            "Bash(mv drafts/*),Bash(mv 'drafts/*),Bash(mv \"drafts/*),"
            "Bash(rm -r drafts/*),Read(/" + checkout + "/plugins/screen-spec/**)")


# raw/는 screen-spec save로만 쓴다. acceptEdits여도 Edit·Write로 raw/에 쓰지 못하게 막는다(작업 폴더 기준).
# 위에서 허용한 mv로 초안을 raw/에 옮기지도 못하게 한다
DISALLOWED_TOOLS = "Edit(raw/**),Write(raw/**),Bash(mv *raw*)"


def inside(path, folder):
    """경로를 해석한 뒤 path가 folder 안(같은 경로 포함)인가.

    folder가 있으면 path와 그 상위 중 실제로 있는 것을 folder와 samefile로 비교한다.
    APFS처럼 대소문자를 가리지 않는 파일 시스템에서도 같은 폴더를 알아본다.
    """
    target = Path(path).resolve()
    if not os.path.isdir(folder):
        return target.is_relative_to(Path(folder).resolve())
    for p in (target, *target.parents):
        if p.exists() and os.path.samefile(p, folder):
            return True
    return False


def model_args(model):
    """모델을 주면 --model로 넘긴다. 주지 않으면 claude 기본 모델을 쓴다."""
    return ["--model", model] if model else []


def skill_cmd(claude, checkout, message, session, model=None):
    cmd = [claude, "-p", message, "--output-format", "json", *model_args(model),
           "--plugin-dir", f"{checkout}/plugins/screen-spec",
           "--permission-mode", "acceptEdits", "--allowedTools", allowed_tools(checkout),
           "--disallowedTools", DISALLOWED_TOOLS]
    return cmd + (["--resume", session] if session else [])


def user_cmd(claude, prompt, session, model=None):
    cmd = [claude, "-p", prompt, "--output-format", "json", *model_args(model), "--tools", ""]
    return cmd + (["--resume", session] if session else [])


def signal_group(pgid, sig):
    """그룹에 신호를 보낸다. 이미 없거나(ESRCH) 좀비만 남은 그룹(macOS의 EPERM)은 넘긴다."""
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def descendants(root):
    """ps 스냅샷으로 본 root의 자손 pid 집합. ps를 쓸 수 없으면 빈 집합."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError) as e:
        # 자손을 못 찾으면 claude 그룹만 죽는다. 별도 세션의 Bash가 살아남을 수 있음을 알린다
        print(f"경고: ps로 자손 프로세스를 찾지 못해 claude 그룹만 죽인다: {e}", file=sys.stderr)
        return set()
    children = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and all(x.isdigit() for x in parts):
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    seen, stack = set(), [root]
    while stack:
        for c in children.get(stack.pop(), ()):
            if c not in seen:
                seen.add(c)
                stack.append(c)
    return seen


def kill_tree(pid):
    """claude 그룹과, 그 자손이 따로 만든 그룹을 모두 죽인다.

    실제 claude는 Bash 도구 프로세스를 자기 그룹 밖(별도 세션)으로 띄운다(2026-12-03 claude -p로 확인).
    그래서 claude 그룹만 죽이면 스킬 세션의 Bash가 살아남아 작업 폴더에 계속 쓸 수 있다.
    먼저 SIGSTOP으로 멈춰 새 프로세스를 못 띄우게 한 뒤 자손의 그룹을 모으고, 모은 그룹을 모두 SIGKILL한다.
    이미 init으로 넘어간(부모가 죽은) 프로세스는 찾지 못한다. ps 스냅샷과 getpgid 사이에 자손이 끝나고
    그 pid가 무관한 프로세스에 다시 쓰이면 그 그룹을 죽일 수 있다. 수 ms 사이의 일이라 막지 않는다.
    """
    own = os.getpgrp()
    groups = {pid}
    # 모으다 예외(KeyboardInterrupt 등)가 나도 SIGSTOP한 그룹을 멈춘 채 두지 않는다
    try:
        signal_group(pid, signal.SIGSTOP)
        while True:
            new = set()
            for d in descendants(pid):
                try:
                    g = os.getpgid(d)
                except OSError:
                    continue
                if g != own and g not in groups:
                    new.add(g)
            if not new:
                break
            for g in new:
                signal_group(g, signal.SIGSTOP)
            groups |= new
    finally:
        for g in groups:
            signal_group(g, signal.SIGKILL)


def call(cmd, cwd, timeout=None):
    """claude를 한 번 부르고 (result, session_id)를 돌려준다. 실패하거나 timeout초를 넘기면 RuntimeError."""
    # stdin을 닫는다. claude -p는 stdin을 기다리고, 물려받은 stdin이 있으면 백그라운드 실행에서 실패한다
    # 새 세션(프로세스 그룹)으로 띄운다. 타임아웃 때 kill_tree가 relay 자신의 그룹은 건드리지 않는다
    proc = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as e:
        kill_tree(proc.pid)
        # 그룹을 떠난 하위 프로세스가 파이프를 물려받았으면 EOF가 오지 않는다. 오래 기다리지 않는다
        try:
            proc.communicate(timeout=KILL_DRAIN)
        except subprocess.TimeoutExpired:
            proc.stdout.close()
            proc.stderr.close()
            proc.wait()
        raise RuntimeError(f"claude가 {timeout}초 안에 끝나지 않았다") from e
    if proc.returncode != 0:
        raise RuntimeError(f"claude 종료 코드 {proc.returncode}: {err.strip()[:300]} | stdout: {out.strip()[-300:]}")
    try:
        data = json.loads(out)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"claude 출력이 JSON이 아니다: {e}") from e
    if not isinstance(data, dict):
        raise RuntimeError("claude 출력이 JSON 객체가 아니다")
    if data.get("is_error"):
        raise RuntimeError(f"claude 오류 결과: {str(data.get('result'))[:300]}")
    for key in ("result", "session_id"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise RuntimeError(f"claude 출력의 {key}가 비어 있지 않은 문자열이 아니다")
    return data["result"], data["session_id"]


def append(path, role, n, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"### {role} {n}\n\n{text.strip()}\n\n")


def count(path, role):
    if not path.exists():
        return 0
    return len(re.findall(rf"^### {role} \d+$", path.read_text(encoding="utf-8"), re.M))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--workdir", required=True)
    p.add_argument("--checkout", required=True)
    p.add_argument("--script", required=True)
    p.add_argument("--transcript", required=True)
    p.add_argument("--prompt")
    p.add_argument("--resume")
    p.add_argument("--message")
    p.add_argument("--user-session")
    p.add_argument("--claude", default="claude")
    p.add_argument("--skill-model", help="스킬 세션의 claude --model 값. 없으면 기본 모델")
    p.add_argument("--user-model", help="사용자 역할 세션의 claude --model 값. 없으면 기본 모델")
    p.add_argument("--max-turns", type=int, default=80)
    p.add_argument("--timeout", type=int, default=1800, help="claude 호출 하나의 제한(초)")
    a = p.parse_args(argv)
    if bool(a.prompt) == bool(a.resume):
        p.error("--prompt와 --resume 중 하나만 준다")
    if a.resume and not a.message:
        p.error("--resume에는 --message가 필요하다")
    if a.timeout < 1:
        p.error("--timeout은 1 이상이다")

    tpath = Path(a.transcript)
    skill_session = a.resume
    user_session = a.user_session
    message = a.prompt or a.message
    # 세션은 cwd별로 저장되므로 사용자 세션 폴더는 호출 사이에 같아야 한다. 지우지 않는다.
    empty = tpath.parent / f"{tpath.stem}.user"
    # 준비 단계의 파일 오류(읽을 수 없는 상위 폴더, 없는 대본, UTF-8이 아닌 파일 등)도
    # 트레이스백 대신 오류 한 줄로 낸다. 원문에 쓰는 일(--resume의 운영자 말)은 맨 끝에 둔다
    try:
        # 원문과 옆의 .user/ 폴더가 작업 폴더 안이면 스킬 세션이 고칠 수 있고 대상 저장소를 더럽힌다
        if inside(tpath, a.workdir):
            print(f"오류: 원문이 작업 폴더 안에 있다. 스킬 세션이 고칠 수 있으므로 작업 폴더 밖에 둔다: {tpath}",
                  file=sys.stderr)
            return 1
        script = Path(a.script).read_text(encoding="utf-8")
        tpath.parent.mkdir(parents=True, exist_ok=True)
        tpath.touch()
        a_n, u_n = count(tpath, "어시스턴트"), count(tpath, "사용자")
        empty.mkdir(parents=True, exist_ok=True)
        if a.resume:
            u_n += 1
            append(tpath, "사용자", u_n, message)
    except (OSError, UnicodeDecodeError) as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1

    code = 2
    try:
        for _ in range(a.max_turns):
            reply, skill_session = call(skill_cmd(a.claude, a.checkout, message, skill_session, a.skill_model), a.workdir, a.timeout)
            a_n += 1
            append(tpath, "어시스턴트", a_n, reply)
            if user_session:
                uprompt = reply
            else:
                uprompt = f"{USER_RULES}\n\n## 대본\n{script}\n\n## 어시스턴트 메시지\n{reply}"
            message, user_session = call(user_cmd(a.claude, uprompt, user_session, a.user_model), empty, a.timeout)
            u_n += 1
            append(tpath, "사용자", u_n, message)
            if marker(message):
                code = 0
                break
    except (RuntimeError, OSError) as e:  # OSError: 작업 폴더나 claude 실행 파일이 없을 때
        print(f"오류: {e}", file=sys.stderr)
        code = 1
    print(f"스킬 세션\t{skill_session or ''}")
    print(f"사용자 세션\t{user_session or ''}")
    return code


if __name__ == "__main__":
    sys.exit(main())
