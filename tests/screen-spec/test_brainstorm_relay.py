"""brainstorm 시나리오 중계 relay.py: 두 claude 세션 중계, 원문 기록, 종료 코드."""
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
# 스킬 호출은 FAKE_SLEEP(초)만큼 자고, FAKE_RESULT_JSON이 있으면 result를 그 JSON 값으로 바꾼다.
# FAKE_SLEEP_FROM=N이면 N번째 스킬 호출부터 잔다(기본 1). FAKE_GRANDCHILD(경로)가 있으면 자기 전에
# 2초 뒤 그 경로에 쓰는 손자 프로세스를 띄운다(스킬 세션이 띄운 Bash 흉내). FAKE_DETACHED(초)가 있으면
# 자기 세션으로 떨어져 나가 stdout을 물려받은 채 그만큼 자는 손자를 띄운다(killpg가 닿지 않는 프로세스).
# FAKE_SESSION_WRITER(경로)가 있으면 자기 세션에서 곧바로 <경로>.started를, 2초 뒤 그 경로를 쓰는 손자를 띄운다. 실제 claude는
# Bash 도구를 이렇게 별도 세션으로 띄운다(2026-12-03 실제 claude -p로 확인).
FAKE_BODY = '''import json, os, subprocess, sys, time
d = os.environ["FAKE_DIR"]
args = sys.argv[1:]
with open(os.path.join(d, "calls.jsonl"), "a", encoding="utf-8") as f:
    f.write(json.dumps(args + ["CWD=" + os.getcwd()], ensure_ascii=False) + "\\n")
if "--tools" in args:
    q = os.path.join(d, "queue.json")
    items = json.load(open(q, encoding="utf-8"))
    if not items:
        print(json.dumps({"result": "큐 비음", "session_id": "u1", "is_error": True}))
        sys.exit(0)
    reply = items.pop(0)
    json.dump(items, open(q, "w", encoding="utf-8"), ensure_ascii=False)
    print(json.dumps({"result": reply, "session_id": "u1", "is_error": False}, ensure_ascii=False))
else:
    n = sum(1 for l in open(os.path.join(d, "calls.jsonl"), encoding="utf-8")
            if "--tools" not in json.loads(l))
    err = os.path.exists(os.path.join(d, "skill_error"))
    out = {"result": "질문 %d?" % n, "session_id": "s1", "is_error": err}
    if os.environ.get("FAKE_SLEEP") and n >= int(os.environ.get("FAKE_SLEEP_FROM", "1")):
        if os.environ.get("FAKE_GRANDCHILD"):
            subprocess.Popen([sys.executable, "-c",
                              "import sys, time; time.sleep(2); open(sys.argv[1], 'w').write('x')",
                              os.environ["FAKE_GRANDCHILD"]])
        if os.environ.get("FAKE_SESSION_WRITER"):
            subprocess.Popen([sys.executable, "-c",
                              "import sys, time; open(sys.argv[1] + '.started', 'w').write('x'); "
                              "time.sleep(2); open(sys.argv[1], 'w').write('x')",
                              os.environ["FAKE_SESSION_WRITER"]], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.environ.get("FAKE_DETACHED"):
            subprocess.Popen([sys.executable, "-c", "import sys, time; time.sleep(float(sys.argv[1]))",
                              os.environ["FAKE_DETACHED"]], start_new_session=True)
        time.sleep(float(os.environ["FAKE_SLEEP"]))
    if "FAKE_RESULT_JSON" in os.environ:
        out["result"] = json.loads(os.environ["FAKE_RESULT_JSON"])
    if os.path.exists(os.path.join(d, "no_session")) and n >= 2:
        del out["session_id"]
    print(json.dumps(out, ensure_ascii=False))
'''


# 어떤 프로세스도 가질 수 없는 pid. 0이면 타임아웃 경로의 os.killpg(0, ...)가 테스트 러너의 그룹을 죽인다
NO_PID = 2**31 - 1


def fake_proc(stdout, returncode=0):
    """relay.call이 쓰는 Popen 자리의 가짜: communicate()가 (stdout, "")를 돌려준다."""
    proc = mock.Mock(returncode=returncode, pid=NO_PID)
    proc.communicate.return_value = (stdout, "")
    return proc


class RelayTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.claude = self.dir / "claude"
        self.claude.write_text(f"#!{sys.executable}\n" + FAKE_BODY, encoding="utf-8")
        self.claude.chmod(0o755)
        (self.dir / "work").mkdir()
        self.script = self.dir / "script.md"
        self.script.write_text("스플래시를 기획한다.", encoding="utf-8")
        self.transcript_path = self.dir / "transcript.md"

    def run_relay(self, user_replies, prompt=None, resume=None, message=None,
                  user_session=None, max_turns=80, skill_error=False, extra_env=None, extra_args=()):
        (self.dir / "queue.json").write_text(json.dumps(user_replies, ensure_ascii=False), encoding="utf-8")
        flag = self.dir / "skill_error"
        if skill_error:
            flag.write_text("", encoding="utf-8")
        elif flag.exists():
            flag.unlink()
        cmd = [sys.executable, str(RELAY), "--workdir", str(self.dir / "work"), "--checkout", "/c",
               "--script", str(self.script), "--transcript", str(self.transcript_path),
               "--claude", str(self.claude), "--max-turns", str(max_turns)]
        if prompt is not None:
            cmd += ["--prompt", prompt]
        if resume is not None:
            cmd += ["--resume", resume, "--message", message]
        if user_session is not None:
            cmd += ["--user-session", user_session]
        cmd += list(extra_args)
        env = {"FAKE_DIR": str(self.dir), "PATH": "/usr/bin:/bin", **(extra_env or {})}
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.stderr = r.stderr
        return r.returncode, r.stdout.splitlines()

    def transcript(self):
        return self.transcript_path.read_text(encoding="utf-8")

    def calls(self):
        lines = (self.dir / "calls.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(l) for l in lines]

    def test_stops_on_end_marker(self):
        code, out = self.run_relay(user_replies=["답 1", "<<END>>"], prompt="/screen-spec:brainstorm 스플래시")
        self.assertEqual(code, 0)
        self.assertEqual(out[-2:], ["스킬 세션\ts1", "사용자 세션\tu1"])
        t = self.transcript()
        self.assertEqual(re.findall(r"^### (\S+) (\d+)$", t, re.M),
                         [("어시스턴트", "1"), ("사용자", "1"), ("어시스턴트", "2"), ("사용자", "2")])
        self.assertTrue(t.rstrip().endswith("<<END>>"))

    def test_second_turn_resumes_both_sessions(self):
        self.run_relay(user_replies=["답 1", "<<END>>"], prompt="p")
        calls = self.calls()
        skill = [c for c in calls if "--tools" not in c]
        user = [c for c in calls if "--tools" in c]
        self.assertNotIn("--resume", skill[0])
        self.assertEqual(skill[1][skill[1].index("--resume") + 1], "s1")
        self.assertNotIn("--resume", user[0])
        self.assertEqual(user[1][user[1].index("--resume") + 1], "u1")
        self.assertIn("## 대본", user[0][user[0].index("-p") + 1])

    def test_models_passed_per_session(self):
        # 스킬 세션과 사용자 역할 세션에 각각 모델을 준다(#51)
        self.run_relay(user_replies=["답 1", "<<END>>"], prompt="p",
                       extra_args=["--skill-model", "sonnet", "--user-model", "haiku"])
        calls = self.calls()
        skill = [c for c in calls if "--tools" not in c]
        user = [c for c in calls if "--tools" in c]
        for c in skill:
            self.assertEqual(c[c.index("--model") + 1], "sonnet")
        for c in user:
            self.assertEqual(c[c.index("--model") + 1], "haiku")

    def test_no_model_by_default(self):
        # 모델을 주지 않으면 지금처럼 claude 기본 모델을 쓴다
        self.run_relay(user_replies=["<<END>>"], prompt="p")
        for c in self.calls():
            self.assertNotIn("--model", c)

    def test_marker_inside_text(self):
        self.assertEqual(relay.marker("네. <<PAUSE>> 잠시만요"), "<<PAUSE>>")
        self.assertIsNone(relay.marker("<<끝>>"))

    def test_resume_appends_numbering(self):
        self.run_relay(user_replies=["<<PAUSE>>"], prompt="p")
        code, _ = self.run_relay(user_replies=["<<END>>"], resume="s1", message="승인합니다", user_session="u1")
        self.assertEqual(code, 0)
        heads = re.findall(r"^### (\S+) (\d+)$", self.transcript(), re.M)
        self.assertEqual(heads, [("어시스턴트", "1"), ("사용자", "1"), ("사용자", "2"),
                                 ("어시스턴트", "2"), ("사용자", "3")])

    def test_max_turns(self):
        code, _ = self.run_relay(user_replies=["답"] * 10, prompt="p", max_turns=3)
        self.assertEqual(code, 2)

    def test_error_result_exits_1_and_keeps_transcript(self):
        before = "### 어시스턴트 1\n\n이전 실행\n\n### 사용자 1\n\n이전 답\n\n"
        self.transcript_path.write_text(before, encoding="utf-8")
        code, _ = self.run_relay(user_replies=[], prompt="p", skill_error=True)
        self.assertEqual(code, 1)
        self.assertEqual(self.transcript(), before)   # 오류 결과는 적지 않고 이전 내용은 그대로

    def test_user_cwd_stable_across_runs(self):
        self.run_relay(user_replies=["<<PAUSE>>"], prompt="p")
        self.run_relay(user_replies=["<<END>>"], resume="s1", message="m", user_session="u1")
        cwds = [c[-1] for c in self.calls() if "--tools" in c]
        self.assertEqual(len(cwds), 2)
        self.assertEqual(cwds[0], cwds[1])
        self.assertNotEqual(Path(cwds[0].removeprefix("CWD=")).resolve(), (self.dir / "work").resolve())

    def test_missing_session_id_exits_1(self):
        (self.dir / "no_session").write_text("", encoding="utf-8")
        code, _ = self.run_relay(user_replies=["답 1", "답 2"], prompt="p")
        self.assertEqual(code, 1)
        heads = re.findall(r"^### (\S+) (\d+)$", self.transcript(), re.M)
        self.assertEqual(heads, [("어시스턴트", "1"), ("사용자", "1")])

    def test_non_object_json_is_runtime_error(self):
        with mock.patch.object(relay.subprocess, "Popen", return_value=fake_proc("[1]")):
            with self.assertRaises(RuntimeError):
                relay.call(["x"], ".")

    def test_missing_workdir_exits_1_without_traceback(self):
        (self.dir / "work").rmdir()
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", self.stderr)

    def test_missing_claude_exits_1_without_traceback(self):
        self.claude.unlink()
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", self.stderr)

    def test_claude_gets_no_stdin(self):
        # claude -p는 stdin을 기다린다. 부모의 stdin을 물려주면 백그라운드 실행에서 종료 1로 끝난다
        with mock.patch.object(relay.subprocess, "Popen",
                               return_value=fake_proc('{"result": "r", "session_id": "s"}')) as popen:
            relay.call(["x"], ".")
        self.assertIs(popen.call_args.kwargs.get("stdin"), subprocess.DEVNULL)

    def test_timeout_exits_1(self):
        code, _ = self.run_relay(user_replies=["답"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5"}, extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        self.assertIn("1초", self.stderr)
        self.assertNotIn("Traceback", self.stderr)

    def test_timeout_keeps_earlier_turns(self):
        code, _ = self.run_relay(user_replies=["답", "답2"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_SLEEP_FROM": "2"},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        t = self.transcript()
        self.assertIn("### 어시스턴트 1", t)
        self.assertIn("### 사용자 1", t)
        self.assertNotIn("### 어시스턴트 2", t)

    def test_timeout_kills_process_group(self):
        # 시간이 넘으면 claude가 띄운 하위 프로세스도 함께 죽어 작업 폴더에 더 쓰지 못한다
        late = self.dir / "late"
        code, _ = self.run_relay(user_replies=["답"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_GRANDCHILD": str(late)},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        time.sleep(3)
        self.assertFalse(late.exists())

    def test_timeout_kills_child_in_own_session(self):
        # claude 그룹 밖(별도 세션)의 자손도 죽어 작업 폴더에 더 쓰지 못한다
        late = self.dir / "late"
        code, _ = self.run_relay(user_replies=["답"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_SESSION_WRITER": str(late)},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        self.assertTrue(Path(f"{late}.started").exists())   # 손자가 떴는데도 쓰지 못했음을 본다
        time.sleep(3)
        self.assertFalse(late.exists())

    def test_timeout_does_not_wait_for_detached_child(self):
        # 그룹을 떠난 손자가 파이프를 쥐고 있어도 relay는 --timeout 뒤 곧 끝난다
        start = time.monotonic()
        code, _ = self.run_relay(user_replies=["답"], prompt="p",
                                 extra_env={"FAKE_SLEEP": "5", "FAKE_DETACHED": "10"},
                                 extra_args=("--timeout", "1"))
        self.assertEqual(code, 1)
        self.assertLess(time.monotonic() - start, 7)
        self.assertNotIn("Traceback", self.stderr)

    def test_timeout_below_1_rejected(self):
        for bad in ("0", "-5"):
            code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p", extra_args=("--timeout", bad))
            self.assertEqual(code, 2)
            self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_timeout_1_accepted(self):
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p", extra_args=("--timeout", "1"))
        self.assertEqual(code, 0)

    def test_null_result_is_error(self):
        code, _ = self.run_relay(user_replies=["답"], prompt="p", extra_env={"FAKE_RESULT_JSON": "null"})
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", self.stderr)

    def test_empty_result_is_error(self):
        code, _ = self.run_relay(user_replies=["답"], prompt="p", extra_env={"FAKE_RESULT_JSON": '""'})
        self.assertEqual(code, 1)
        self.assertNotIn("### 어시스턴트", self.transcript())   # 빈 답을 턴으로 적지 않고 첫 호출에서 멈춘다

    def test_non_string_session_is_error(self):
        with mock.patch.object(relay.subprocess, "Popen",
                               return_value=fake_proc('{"result": "r", "session_id": 7}')):
            with self.assertRaises(RuntimeError):
                relay.call(["x"], ".")

    def test_timeout_passed_to_subprocess(self):
        proc = fake_proc('{"result": "r", "session_id": "s"}')
        with mock.patch.object(relay.subprocess, "Popen", return_value=proc) as popen:
            relay.call(["x"], ".", timeout=30)
        self.assertEqual(proc.communicate.call_args.kwargs.get("timeout"), 30)
        self.assertIs(popen.call_args.kwargs.get("start_new_session"), True)

    def test_fake_proc_pid_is_not_own_group(self):
        self.assertNotIn(fake_proc("").pid, (0, os.getpid(), os.getpgrp()))

    def test_timeout_kills_group_of_popen_pid(self):
        proc = fake_proc("")
        proc.communicate.side_effect = [subprocess.TimeoutExpired("x", 1), ("", "")]
        with mock.patch.object(relay.subprocess, "Popen", return_value=proc), \
                mock.patch.object(relay, "descendants", return_value=set()), \
                mock.patch.object(relay.os, "killpg") as killpg:
            with self.assertRaises(RuntimeError):
                relay.call(["x"], ".", timeout=1)
        self.assertEqual(killpg.call_args_list[-1], mock.call(NO_PID, relay.signal.SIGKILL))
        self.assertTrue(all(c.args[0] == NO_PID for c in killpg.call_args_list))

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

    def test_kill_tree_kills_collected_groups_on_interrupt(self):
        # 그룹을 모으다 예외가 나도 SIGSTOP한 그룹을 멈춘 채 두지 않는다
        with mock.patch.object(relay, "descendants", side_effect=KeyboardInterrupt), \
                mock.patch.object(relay.os, "killpg") as killpg:
            with self.assertRaises(KeyboardInterrupt):
                relay.kill_tree(NO_PID)
        self.assertIn(mock.call(NO_PID, relay.signal.SIGKILL), killpg.call_args_list)

    def test_descendants_warns_when_ps_fails(self):
        err = io.StringIO()
        with mock.patch.object(relay.subprocess, "run", side_effect=OSError("no ps")), \
                mock.patch.object(relay.sys, "stderr", err):
            self.assertEqual(relay.descendants(os.getpid()), set())
        self.assertIn("경고:", err.getvalue())

    def test_user_folder_is_file_exits_1_without_traceback(self):
        (self.dir / "transcript.user").write_text("", encoding="utf-8")
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("오류:", self.stderr)
        self.assertNotIn("Traceback", self.stderr)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_non_utf8_script_exits_1_without_traceback(self):
        self.script.write_bytes(b"\xff\xfe\x00bad")
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("오류:", self.stderr)
        self.assertNotIn("Traceback", self.stderr)

    def test_non_utf8_transcript_exits_1_without_traceback(self):
        self.transcript_path.write_bytes(b"\xff\xfe\x00bad")
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", self.stderr)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_descendants_finds_grandchild(self):
        child = subprocess.Popen([sys.executable, "-c",
                                  "import subprocess, sys; subprocess.run(['sleep', '5'])"])
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        for _ in range(50):
            found = relay.descendants(os.getpid())
            if len(found) >= 2:
                break
            time.sleep(0.1)
        self.assertIn(child.pid, found)
        self.assertGreaterEqual(len(found), 2)   # 자식(python)과 손자(sleep)

    def run_main(self, *extra):
        argv = ["--workdir", str(self.dir / "work"), "--checkout", "/c", "--script", str(self.script),
                "--transcript", str(self.transcript_path), "--claude", str(self.claude), "--prompt", "p", *extra]
        err = io.StringIO()
        with mock.patch.object(relay.sys, "stderr", err):
            code = relay.main(argv)
        return code, err.getvalue()

    def test_inside_oserror_is_one_line_error(self):
        # 읽을 수 없는 상위 폴더가 있으면 inside()의 exists()·samefile이 PermissionError를 낸다
        with mock.patch.object(relay, "inside", side_effect=PermissionError(13, "Permission denied")):
            code, err = self.run_main()
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith("오류:"))
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_missing_script_exits_1_without_traceback(self):
        self.script.unlink()
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("오류:", self.stderr)
        self.assertNotIn("Traceback", self.stderr)

    def test_skill_command_permissions(self):
        cmd = relay.skill_cmd("claude", "/c", "m", None)
        self.assertIn("acceptEdits", cmd)
        allowed = cmd[cmd.index("--allowedTools") + 1]
        self.assertIn("Read(//c/plugins/screen-spec/**)", allowed)
        for bad in ("bypassPermissions", "dontAsk"):
            self.assertNotIn(bad, cmd)

    def test_allowed_tools_exclude_python3(self):
        # python3 -c로 raw/에 쓸 수 있다(2026-12-03 실제 실행). screen-spec은 플러그인 bin으로 PATH에 있다
        allowed = relay.allowed_tools("/c")
        self.assertNotIn("python3", allowed)
        self.assertIn("Bash(screen-spec *)", allowed.split(","))

    def test_draft_rename_allowed_but_not_into_raw(self):
        # Claude Code 2.1.358은 acceptEdits여도 mv를 거부한다. 초안 이름 바꾸기만 허용하고 raw/로 옮기는 것은 막는다
        allowed = relay.allowed_tools("/c").split(",")
        for rule in ("Bash(mv drafts/*)", "Bash(mv 'drafts/*)", 'Bash(mv "drafts/*)'):
            self.assertIn(rule, allowed)
        self.assertNotIn("Bash(mv *)", allowed)
        self.assertIn("Bash(mv *raw*)", relay.DISALLOWED_TOOLS.split(","))

    def test_transcript_inside_workdir_refused(self):
        self.transcript_path = self.dir / "work" / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("작업 폴더", self.stderr)
        self.assertFalse((self.dir / "calls.jsonl").exists())   # claude를 부르기 전에 멈춘다
        self.assertFalse(self.transcript_path.exists())

    def test_transcript_inside_workdir_via_dotdot_refused(self):
        (self.dir / "other").mkdir()
        self.transcript_path = self.dir / "other" / ".." / "work" / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_transcript_inside_workdir_case_variant_refused(self):
        # APFS 기본값처럼 대소문자를 가리지 않는 파일 시스템에서는 WORK와 work가 같은 폴더다
        upper = self.dir / "WORK"
        if not upper.exists() or not os.path.samefile(upper, self.dir / "work"):
            self.skipTest("대소문자를 구분하는 파일 시스템")
        self.transcript_path = upper / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertIn("작업 폴더", self.stderr)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_transcript_via_symlink_into_workdir_refused(self):
        (self.dir / "link").symlink_to(self.dir / "work")
        self.transcript_path = self.dir / "link" / "sub" / "t.md"
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 1)
        self.assertFalse((self.dir / "calls.jsonl").exists())

    def test_inside_missing_folder(self):
        # 작업 폴더가 아직 없어도 예외 없이 경로로 판정한다
        self.assertFalse(relay.inside(self.dir / "a" / "t.md", self.dir / "nope"))
        self.assertTrue(relay.inside(self.dir / "nope" / "t.md", self.dir / "nope"))

    def test_workdir_inside_transcript_folder_allowed(self):
        # 원문 폴더 안에 작업 폴더가 있는 것은 막지 않는다(setUp의 원문은 self.dir, 작업 폴더는 self.dir/work)
        code, _ = self.run_relay(user_replies=["<<END>>"], prompt="p")
        self.assertEqual(code, 0)

    def test_skill_session_cannot_edit_raw(self):
        # raw/는 screen-spec save로만 쓴다. 스킬 세션이 Edit·Write로 raw/에 쓰지 못하게 막는다
        self.run_relay(user_replies=["<<PAUSE>>"], prompt="p")
        self.run_relay(user_replies=["<<END>>"], resume="s1", message="m", user_session="u1")
        skill = [c for c in self.calls() if "--tools" not in c]
        self.assertEqual(len(skill), 2)
        for c in skill:
            denied = c[c.index("--disallowedTools") + 1].split(",")
            self.assertIn("Edit(raw/**)", denied)
            self.assertIn("Write(raw/**)", denied)
        user = [c for c in self.calls() if "--tools" in c]
        self.assertTrue(all("--disallowedTools" not in c for c in user))


if __name__ == "__main__":
    unittest.main()
