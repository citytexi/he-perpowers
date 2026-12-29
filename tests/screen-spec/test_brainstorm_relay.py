"""brainstorm 시나리오 중계 relay.py: 두 claude 세션 중계, 원문 기록, 종료 코드, 스킬 세션 권한."""
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

sys.dont_write_bytecode = True
RELAY = Path(__file__).resolve().parent / "scenarios" / "brainstorm" / "relay.py"
spec = importlib.util.spec_from_file_location("brainstorm_relay", RELAY)
relay = importlib.util.module_from_spec(spec)
sys.modules["brainstorm_relay"] = relay
spec.loader.exec_module(relay)

# 가짜 claude: 인자를 calls.jsonl에 적고, --tools가 있으면 큐에서 사용자 답을 꺼낸다.
# shebang은 setUp이 실행 중인 파이썬(sys.executable)으로 붙인다. PATH의 python3는 다른 버전일 수 있다.
# FAKE_HANG=N이면 N번째 스킬 호출이 손자 둘을 띄우고 5초 잔다. 손자는 뜨자마자 <이름>.started를, 2초 뒤 <이름>을 쓴다.
# same은 claude와 같은 그룹, own은 별도 세션이다. 실제 claude는 Bash 도구를 별도 세션으로 띄운다
# (2026-12-03 실제 claude -p로 확인).
FAKE_BODY = '''import json, os, subprocess, sys, time
d = os.environ["FAKE_DIR"]
args = sys.argv[1:]
calls = os.path.join(d, "calls.jsonl")
with open(calls, "a", encoding="utf-8") as f:
    f.write(json.dumps(args + ["CWD=" + os.getcwd()], ensure_ascii=False) + "\\n")
if "--tools" in args:
    q = os.path.join(d, "queue.json")
    items = json.load(open(q, encoding="utf-8"))
    reply = items.pop(0)
    json.dump(items, open(q, "w", encoding="utf-8"), ensure_ascii=False)
    print(json.dumps({"result": reply, "session_id": "u1", "is_error": False}, ensure_ascii=False))
else:
    n = sum(1 for l in open(calls, encoding="utf-8") if "--tools" not in json.loads(l))
    if os.environ.get("FAKE_HANG") == str(n):
        code = ("import sys, time; open(sys.argv[1] + '.started', 'w').close(); "
                "time.sleep(2); open(sys.argv[1], 'w').close()")
        for name in ("same", "own"):
            subprocess.Popen([sys.executable, "-c", code, os.path.join(d, name)], start_new_session=name == "own",
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(5)
    print(json.dumps({"result": "질문 %d?" % n, "session_id": "s1", "is_error": False}, ensure_ascii=False))
'''


# 어떤 프로세스도 가질 수 없는 pid. 0이면 타임아웃 경로의 os.killpg(0, ...)가 테스트 러너의 그룹을 죽인다
NO_PID = 2**31 - 1


def fake_popen(stdout, returncode=0):
    """relay.call이 쓰는 Popen 자리의 가짜: communicate()가 (stdout, "")를 돌려준다."""
    proc = mock.Mock(returncode=returncode, pid=NO_PID)
    proc.communicate.return_value = (stdout, "")
    return mock.patch.object(relay.subprocess, "Popen", return_value=proc)


def option(call, name):
    return call[call.index(name) + 1]


class RelayTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.claude = self.dir / "claude"
        self.claude.write_text(f"#!{sys.executable}\n" + FAKE_BODY, encoding="utf-8")
        self.claude.chmod(0o755)
        self.work = self.dir / "work"
        self.work.mkdir()
        self.script = self.dir / "script.md"
        self.script.write_text("스플래시를 기획한다.", encoding="utf-8")
        self.transcript_path = self.dir / "transcript.md"

    def run_relay(self, replies, *args, env=None):
        """relay.main을 부른다. (종료 코드, stdout 줄). stderr은 self.stderr에 둔다."""
        (self.dir / "queue.json").write_text(json.dumps(replies, ensure_ascii=False), encoding="utf-8")
        argv = ["--workdir", str(self.work), "--checkout", "/c", "--script", str(self.script),
                "--transcript", str(self.transcript_path), "--claude", str(self.claude), *(args or ("--prompt", "p"))]
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"FAKE_DIR": str(self.dir), **(env or {})}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = relay.main(argv)
            except SystemExit as exc:   # argparse의 인자 오류
                code = exc.code
        self.stderr = err.getvalue()
        return code, out.getvalue().splitlines()

    def heads(self):
        return re.findall(r"^### (\S+) (\d+)$", self.transcript_path.read_text(encoding="utf-8"), re.M)

    def calls(self):
        """(스킬 세션 호출, 사용자 역할 세션 호출)."""
        path = self.dir / "calls.jsonl"
        calls = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        return [c for c in calls if "--tools" not in c], [c for c in calls if "--tools" in c]

    def test_two_turns(self):
        code, out = self.run_relay(["답 1", "<<END>>"], "--prompt", "p", "--skill-model", "sonnet",
                                   "--user-model", "haiku")
        self.assertEqual(code, 0)
        self.assertEqual(out, ["스킬 세션\ts1", "사용자 세션\tu1"])
        self.assertEqual(self.heads(), [("어시스턴트", "1"), ("사용자", "1"), ("어시스턴트", "2"), ("사용자", "2")])
        self.assertTrue(self.transcript_path.read_text(encoding="utf-8").rstrip().endswith("<<END>>"))
        for calls, session, model in zip(self.calls(), ("s1", "u1"), ("sonnet", "haiku")):
            self.assertNotIn("--resume", calls[0])
            self.assertEqual(option(calls[1], "--resume"), session)
            self.assertEqual([option(c, "--model") for c in calls], [model, model])   # #51
        self.assertIn("## 대본", option(self.calls()[1][0], "-p"))

    def test_pause_and_resume(self):
        self.run_relay(["<<PAUSE>>"])
        code, _ = self.run_relay(["<<END>>"], "--resume", "s1", "--message", "승인합니다", "--user-session", "u1")
        self.assertEqual(code, 0)
        self.assertEqual(self.heads(), [("어시스턴트", "1"), ("사용자", "1"), ("사용자", "2"),
                                        ("어시스턴트", "2"), ("사용자", "3")])
        skill, user = self.calls()
        # 세션은 폴더별로 저장된다. 사용자 역할 폴더는 실행 사이에 같고 작업 폴더가 아니다
        self.assertEqual(user[0][-1], user[1][-1])
        self.assertNotEqual(user[0][-1], skill[0][-1])
        for c in skill:   # 재개한 호출에도 권한이 붙고, 모델을 주지 않으면 기본 모델이다
            self.assertEqual(option(c, "--disallowedTools"), relay.DISALLOWED_TOOLS)
            self.assertNotIn("--model", c)

    def test_marker_inside_text(self):
        self.assertEqual(relay.marker("네. <<PAUSE>> 잠시만요"), "<<PAUSE>>")
        self.assertIsNone(relay.marker("<<끝>>"))

    def test_max_turns(self):
        code, _ = self.run_relay(["답"] * 3, "--prompt", "p", "--max-turns", "2")
        self.assertEqual(code, 2)

    def test_timeout_below_1_rejected(self):
        self.assertEqual(self.run_relay([], "--prompt", "p", "--timeout", "0")[0], 2)
        self.assertEqual(self.calls(), ([], []))

    def test_bad_claude_output(self):
        # 오류 결과나 빈 답을 턴으로 적지 않고 멈춘다
        for stdout in ("[1]", "x", '{"result": null, "session_id": "s"}', '{"result": "", "session_id": "s"}',
                       '{"result": "r"}', '{"result": "r", "session_id": 7}',
                       '{"result": "r", "session_id": "s", "is_error": true}'):
            with self.subTest(stdout=stdout), fake_popen(stdout), self.assertRaises(RuntimeError):
                relay.call(["x"], ".")
        with fake_popen('{"result": "r", "session_id": "s"}', 1), self.assertRaises(RuntimeError):
            relay.call(["x"], ".")
        before = "### 어시스턴트 1\n\n이전 실행\n\n"
        self.transcript_path.write_text(before, encoding="utf-8")
        with fake_popen("x"):
            code, _ = self.run_relay([])
        self.assertEqual(code, 1)
        self.assertEqual(self.transcript_path.read_text(encoding="utf-8"), before)

    def test_claude_gets_no_stdin(self):
        # claude -p는 stdin을 기다린다. 부모의 stdin을 물려주면 백그라운드 실행에서 종료 1로 끝난다
        with fake_popen('{"result": "r", "session_id": "s"}') as popen:
            relay.call(["x"], ".")
        self.assertIs(popen.call_args.kwargs.get("stdin"), subprocess.DEVNULL)

    def test_timeout_kills_descendants_and_keeps_turns(self):
        # 시간이 넘으면 claude가 띄운 프로세스가 별도 세션이어도 함께 죽어 작업 폴더에 더 쓰지 못한다
        code, _ = self.run_relay(["답"], "--prompt", "p", "--timeout", "1", env={"FAKE_HANG": "2"})
        self.assertEqual(code, 1)
        self.assertIn("1초", self.stderr)
        self.assertEqual(self.heads(), [("어시스턴트", "1"), ("사용자", "1")])
        time.sleep(2)
        for name in ("same", "own"):
            self.assertTrue((self.dir / f"{name}.started").exists(), name)   # 떴는데도 쓰지 못했음을 본다
            self.assertFalse((self.dir / name).exists(), name)

    def test_kill_tree_kills_descendant_groups_not_own(self):
        own = os.getpgrp()
        groups = {111: 222, 112: own, 113: 222}
        with mock.patch.object(relay, "descendants", return_value=set(groups)), \
                mock.patch.object(relay.os, "getpgid", side_effect=groups.get), \
                mock.patch.object(relay.os, "killpg") as killpg:
            relay.kill_tree(NO_PID)
        killed = {c.args[0] for c in killpg.call_args_list if c.args[1] == relay.signal.SIGKILL}
        self.assertEqual(killed, {NO_PID, 222})
        self.assertNotIn(own, {c.args[0] for c in killpg.call_args_list})

    def test_setup_errors_exit_1(self):
        # 준비 단계의 파일 오류는 트레이스백 없이 오류 한 줄이고 claude를 부르지 않는다
        bad = b"\xff\xfe\x00bad"
        for name, breakage in (("대본 없음", lambda: self.script.unlink()),
                               ("UTF-8이 아닌 대본", lambda: self.script.write_bytes(bad)),
                               ("UTF-8이 아닌 원문", lambda: self.transcript_path.write_bytes(bad)),
                               ("사용자 폴더가 파일", lambda: (self.dir / "transcript.user").write_text("")),
                               ("원문이 작업 폴더 안", lambda: setattr(self, "transcript_path", self.work / "t.md")),
                               ("claude 없음", lambda: self.claude.unlink())):
            with self.subTest(name):
                self.setUp()   # 새 폴더에서 다시 시작한다
                breakage()
                self.assertEqual(self.run_relay(["<<END>>"])[0], 1)
                self.assertTrue(self.stderr.startswith("오류:"), self.stderr)
                self.assertEqual(self.calls(), ([], []))

    def test_inside(self):
        # 스킬 세션이 원문을 고칠 수 없게, 돌아가는 경로로 적어도 작업 폴더 안임을 알아본다
        (self.dir / "link").symlink_to(self.work)
        inner = [self.work / "t.md", self.dir / "other" / ".." / "work" / "t.md", self.dir / "link" / "sub" / "t.md"]
        upper = self.dir / "WORK"
        if upper.exists():   # APFS 기본값처럼 대소문자를 가리지 않는 파일 시스템
            inner.append(upper / "t.md")
        for path in inner:
            with self.subTest(path=path):
                self.assertTrue(relay.inside(path, self.work))
        self.assertFalse(relay.inside(self.transcript_path, self.work))
        self.assertTrue(relay.inside(self.dir / "nope" / "t.md", self.dir / "nope"))   # 아직 없는 작업 폴더
        self.assertFalse(relay.inside(self.dir / "a" / "t.md", self.dir / "nope"))

    def test_skill_session_permissions(self):
        # raw/는 screen-spec save로만 쓴다. python3 -c로도 raw/에 쓸 수 있어 허용하지 않는다(2026-12-03 실제 실행)
        cmd = relay.skill_cmd("claude", "/c", "m", None)
        self.assertEqual(option(cmd, "--permission-mode"), "acceptEdits")
        allowed = option(cmd, "--allowedTools").split(",")
        for rule in ("Bash(screen-spec *)", "Read(//c/plugins/screen-spec/**)", "Bash(mv drafts/*)"):
            self.assertIn(rule, allowed)
        self.assertNotIn("Bash(mv *)", allowed)
        self.assertNotIn("python3", option(cmd, "--allowedTools"))
        self.assertEqual(set(option(cmd, "--disallowedTools").split(",")),
                         {"Edit(raw/**)", "Write(raw/**)", "Bash(mv *raw*)"})


if __name__ == "__main__":
    unittest.main()
