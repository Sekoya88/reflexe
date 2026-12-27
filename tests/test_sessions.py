"""python3 tests/test_sessions.py: one invented session per agent, in the format its version of December 2026 writes."""
import json
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "past"), str(ROOT / "tests")]
import sessions  # noqa: E402
from test_cli import machine, reflexe  # noqa: E402

FAILS = "greet: unrecognized option '--loud'"


NOW = time.time()  # One clock for a whole test: on a slow machine, seconds go by between a session and its journal.


def stamp(seconds_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(NOW - seconds_ago))


def write(path, *rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(map(json.dumps, rows)))


def claude_session(home, name, folder, calls, ago=3600):
    """What Claude Code writes for each (command, exit code, output)."""
    rows = []
    for index, (command, code, output) in enumerate(calls):
        common = {"sessionId": name, "cwd": str(folder), "timestamp": stamp(ago)}
        ask = {"type": "tool_use", "id": f"{name}-{index}", "name": "Bash", "input": {"command": command}}
        text = f"Exit code {code}\n{output}" if code else output
        answer = {"type": "tool_result", "tool_use_id": ask["id"], "is_error": bool(code), "content": text}
        rows += [{**common, "message": {"content": [part]}} for part in (ask, answer)]
    write(home / ".claude/projects/p" / f"{name}.jsonl", *rows)


def test_sessions():
    """One invented session per format. The counts were done by hand."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        home = Path(env["HOME"])
        claude_session(home, "s1", "/s", [("pytest -q | tail -3", 0, "2 failed"), ("greet --loud a", 2, FAILS)])
        ask = {"type": "function_call", "name": "exec_command", "call_id": "c1", "arguments": json.dumps({"cmd": "greet --loud b", "workdir": "/w"})}
        old = {"type": "function_call", "name": "shell", "call_id": "c2", "arguments": json.dumps({"command": ["bash", "-lc", "npm test | tail -1"]})}
        write(home / ".codex/sessions/2026/12/24/rollout-1.jsonl", {"type": "session_meta", "payload": {"id": "cx", "cwd": "/c"}},
              {"type": "response_item", "timestamp": stamp(60), "payload": ask},
              # A goal set by the person is recorded as an answer that no call asked for.
              {"type": "response_item", "payload": {"type": "function_call_output", "id": "f1", "name": "goal_objective", "output": "Repair the greeting"}},
              {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c1", "output":
                                                    f"Chunk ID: 1\nWall time: 0.1 seconds\nProcess exited with code 2\nOutput:\n{FAILS}"}},
              {"type": "event_msg", "timestamp": stamp(60), "payload": {"type": "item_completed", "item": {
                  "type": "CommandExecution", "id": "c3", "command": ["/bin/zsh", "-lc", "greet a"], "cwd": "file:///my%20work",
                  "aggregated_output": "hello a", "exit_code": 0}}},
              {"type": "response_item", "payload": old},
              {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c2", "output":
                                                    json.dumps({"output": "1 failing", "metadata": {"exit_code": 0}})}})
        write(home / ".pi/agent/sessions/w/1.jsonl", {"type": "session", "id": "pi", "cwd": "/p"},
              {"type": "message", "message": {"role": "assistant", "content": [{"type": "toolCall", "id": "p1", "name": "bash", "arguments": {"command": "eslint ."}}]}},
              {"type": "message", "message": {"role": "toolResult", "toolCallId": "p1", "isError": True, "content": [{"type": "text", "text": "bad\n\nCommand exited with code 1"}]}})
        call = {"id": "g1", "name": "run_shell_command", "args": {"command": "tsc | cat"}, "status": "success",
                "result": [{"functionResponse": {"response": {"output": "Output: fine\nExit Code: 0"}}}]}
        write(home / ".gemini/tmp/shop/chats/session-1.json", {"sessionId": "ge", "messages": [{"type": "gemini", "toolCalls": [call]}]})
        (home / ".gemini/tmp/shop/.project_root").write_text("/g\n")
        data = home / ".local/share/opencode"
        data.mkdir(parents=True)
        base = sqlite3.connect(data / "opencode.db")
        base.execute("create table session (id text, directory text)")
        base.execute("create table part (session_id text, time_created integer, data text)")
        base.execute("insert into session values ('oc', '/o')")
        for number, ago in ((1, 60), (2, 90 * 86400)):
            state = {"status": "completed", "input": {"command": "cargo build | tail -1"}, "output": "ok", "metadata": {"exit": 0}}
            base.execute("insert into part values ('oc', ?, ?)", ((time.time() - ago) * 1000, json.dumps(
                {"type": "tool", "tool": "bash", "callID": f"o{number}", "state": state})))
        base.commit(), base.close()

        text = reflexe(env, "audit", "--days", "2")[1]
        for expected in ("2 commands in 1 Claude Code session files of the last 2 days, 1 checks",
                         "3 commands in 1 Codex CLI session files of the last 2 days, 1 checks",
                         "1 commands in 1 OpenCode session files of the last 2 days, 1 checks",
                         "1 commands in 1 Pi session files of the last 2 days, 1 checks",
                         "1 commands in 1 Gemini CLI session files of the last 2 days, 1 checks"):
            assert expected in text, (expected, text)
        found = {}
        for agent, path in sessions.files(2, env):
            for call in sessions.read(agent, path):
                found[call.id] = call
                assert sessions.again(call) == call
        short = {name: (c.session, c.folder, c.command, c.exit, c.failed, c.output) for name, c in found.items()}
        assert short["s1-1"] == ("s1", "/s", "greet --loud a", 2, True, FAILS), short
        assert short["c1"] == ("cx", "/w", "greet --loud b", 2, True, FAILS), short
        assert short["c2"] == ("cx", "/c", "npm test | tail -1", 0, False, "1 failing"), short
        assert short["c3"] == ("cx", "/my work", "greet a", 0, False, "hello a"), short
        assert short["p1"][:5] == ("pi", "/p", "eslint .", 1, True), short
        assert short["g1"][:5] == ("ge", "/g", "tsc | cat", 0, False), short
        assert short["o1"] == ("oc", "/o", "cargo build | tail -1", 0, False, "ok"), short
        assert 0 < time.time() - found["c1"].time < 300 and 0 < time.time() - found["o1"].time < 300
        # The agents write while the night reads: a file can move, or lose a call.
        Path(found["c1"].path).unlink()
        assert sessions.again(found["c1"]) is None and sessions.again(found["p1"]._replace(id="gone")) is None


if __name__ == "__main__":
    test_sessions()
    print("sessions: 1 of 1 pass")
