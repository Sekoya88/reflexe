"""python3 tests/test_relabel.py: the real result of a recorded check. Every session here is invented."""
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "past"), str(ROOT / "tests")]
import relabel  # noqa: E402
import sessions  # noqa: E402
import verdict  # noqa: E402
from test_cli import machine, reflexe  # noqa: E402
from test_sessions import claude_session, write  # noqa: E402

NOTE = '[reflexe] hidden failure: "%s" failed with exit code 1, and the pipe hid it'
OLDER_NOTE = '[reflexe] hidden failure: "%s" exited with 1, the pipe returned 0 (exit codes: 1 0)'
PASSED, FAILED, UNKNOWN = "passed", "failed", "unknown"


def ask(command, exit=0, output="", failed=None):
    return sessions.Call("Claude Code", "f", "1", "s", str(ROOT), 9.0, command, exit, bool(exit) if failed is None else failed, output)


def answers(*words, loaded=False, **more):
    return [(one.step.text, one.state) for one in verdict.of(ask(*words, **more), loaded)[1]]


def test_the_exit_code():
    """Without the text: 0 counts only where it must be the code of the check."""
    for command, state in (
            ("npm test", PASSED), ("cd web && npm test", PASSED), ("(cd web && npm test)", PASSED), ("ls; npm test 2>&1", PASSED),
            ("npm test && echo ok", PASSED), ("npm test >out.log 2>&1", PASSED), ("npm test\n", PASSED), ("npm test # | tail", PASSED),
            ("set -euo pipefail\nnpm test | tail -3", PASSED), ("FOO=bar set -o pipefail; npm test | tail -3", PASSED), ("FOO=bar echo set -o pipefail; npm test | tail -3", UNKNOWN), ("1=bar set -o pipefail; npm test | tail -3", UNKNOWN), ("echo 'set -o pipefail'; npm test | tail -3", UNKNOWN), ("cat >f <<'E'\nnpm test\nE\nnpm test", PASSED),
            ("npm test | tail", UNKNOWN), ("npm test; echo done", UNKNOWN), ("npm test || true", UNKNOWN), ("true || npm test", UNKNOWN),
            ("npm test &", UNKNOWN), ("(npm test) | tail", UNKNOWN), ("(npm test) || true", UNKNOWN), ("{ npm test; } | tail", UNKNOWN),
            ("(npm test;) &", UNKNOWN), ("! npm test", UNKNOWN), ("if npm test; then echo; fi", UNKNOWN), ("npm test && a || b", UNKNOWN),
            ("for d in a b; do npm test; done", UNKNOWN), ("npm test\necho done", UNKNOWN), ('cd "$DIR" && npm test', UNKNOWN)):
        assert answers(command) == [("npm test", state)], (command, answers(command))
    assert answers("npm test", exit=1) == [("npm test", FAILED)]
    assert answers("npm test | grep x", exit=1) == [("npm test", UNKNOWN)], "grep that finds nothing says nothing of the tests"
    assert answers("npm test | tail", output="2 failed, 1 passed") == [("npm test", FAILED)]
    assert answers("npm test", output="2 failed, retried") == [("npm test", PASSED)], "a code that was kept wins over the text"
    assert answers("npm test", exit=None, output=None, failed=False) == [("npm test", UNKNOWN)], "still running"
    assert answers("npm test", output="Command running in background with ID: b1.") == [("npm test", UNKNOWN)]
    assert answers("npm test", exit=None, output="Refused by the person", failed=True) == [("npm test", UNKNOWN)]
    for note in (NOTE, OLDER_NOTE):
        assert answers("npm run lint | tail; npm test | tail", output=note % "npm test") == [("npm run lint", UNKNOWN), ("npm test", FAILED)], note
    assert answers("echo 'npm test'; ls | wc -l") == []
    # The silence of the layer is a success only when it was loaded, and when nothing else could explain it.
    for command, state in (("npm test 2>&1 | tail -3", PASSED), ("cd web && npm test | tail", PASSED), ("npm test | less", UNKNOWN),
                           ("npm test | tail && ls", UNKNOWN), ("npm test | tail; ls | wc", UNKNOWN), ("x=$(ls); npm test | tail", UNKNOWN),
                           ("true || npm test | tail", UNKNOWN), ("npm test | tail &", UNKNOWN), ("npm test; ls", UNKNOWN)):
        assert answers(command, loaded=True) == [("npm test", state)], (command, answers(command, loaded=True))


def test_the_text():
    """What the pipe let through, as real tools write it."""
    for command, output, state in (
            ("npm test | tail -3", "Tests  2 failed | 40 passed (42)", FAILED), ("npm test | tail -3", "Tests  42 passed (42)", PASSED),
            ("bun test | tail -4", " 12 pass\n 5 fail\nRan 17 tests across 3 files.", FAILED), ("bun test | tail", " 12 pass\n 0 fail", PASSED),
            ("npm test | tail -4", "ℹ pass 81\nℹ fail 0\nℹ todo 0", PASSED), ("npm test | tail -4", "ℹ pass 81\nℹ fail 2", FAILED),
            ("pytest -q | tail -2", "..................  [100%]", PASSED), ("pytest -q | tail -2", "......F...........  [100%]", FAILED),
            ("pytest | tail -1", "=== no tests ran in 0.05s ===", FAILED), ("pytest -v | tail -1", "tests/test_a.py::test_b FAILED", FAILED),
            ("eslint . | tail -2", "✖ 3 problems (0 errors, 3 warnings)", PASSED), ("eslint . | tail -2", "✖ 3 problems (1 error, 2 warnings)", FAILED),
            ("ruff check --fix . | tail", "Found 1 error (1 fixed, 0 remaining).\n2 files left unchanged", PASSED),
            ("go build ./... | tail", "main.go:21:2: undefined: run", FAILED), ("cargo build | tail -1", "error: could not find `x`", FAILED),
            ("tsc --noEmit | head", "", PASSED), ("npm run lint | tail", "\n> shop@1.0.0 lint\n> eslint .\n", PASSED), ("npm test | tail", "", UNKNOWN),
            ("tsc | grep -c 'error TS'", "52", FAILED), ("tsc | grep 'error TS' | wc -l", "0", PASSED), ("npm test | tail -1", "0", UNKNOWN),
            ("npm test | grep -v error | wc -l", "12", UNKNOWN), ("npm test | grep -vc error", "12", UNKNOWN), ("npm run build | tail -1", "ERROR in ./src/a.js", FAILED),
            ("npm test | grep -c -i -v error", "12", UNKNOWN), ("npm test | grep -c --invert-match error", "12", UNKNOWN),
            ("npm test | grep -i -c error", "12", FAILED), ("npm test | grep -ci error", "0", PASSED), ("npm test | grep -C 2 error", "at line 12", UNKNOWN),
            ("npm test | tail -1 || echo FAIL", "FAILED", FAILED), ("npm test | tail -1; echo done", "done.", UNKNOWN),
            # What the agent told echo to say proves nothing.
            ("npm run build | tail -1 && echo 'Build successful'", "> shop\nBuild successful", UNKNOWN),
            ("npm test | tail -1", "\x1b[32m42 passed\x1b[0m", PASSED), ("make test | tail -1", "make: *** [test] Error 1", FAILED),
            # The check never started, or died before its summary.
            ("npm run build | tail -3", "sh: 1: tsc: not found", FAILED), ("cd web && npm test | tail", "bash: line 1: cd: web: No such file or directory", FAILED),
            ("cd web && npm test | tail", "(eval):cd:1: no such file or directory: web", FAILED), ("npm test | tail", "(eval):source:8: no such file or directory: env.sh", UNKNOWN),
            ("cd web && npm test | tail", "zsh:cd:1: no such file or directory: web", FAILED), ("npm test | tail", "zsh:source:8: no such file or directory: env.sh", UNKNOWN),
            ("cd web && npm test | tail", "sh: 1: cd: can't cd to web", FAILED),
            ("cd web; npm test | tail", "bash: line 1: cd: web: No such file or directory\n42 passed", PASSED), ("npm test | tail", "a.sh: b not found", UNKNOWN),
            ("npx tsc | head", "   This is not the tsc command you are looking for", FAILED), ("eslint . | head", "\nOops! Something went wrong! :(\n", FAILED),
            ("pytest | tail -1", "pytest: error: unrecognized arguments: --cov", FAILED), ("pytest a.py | tail -1", "ERROR: file or directory not found: a.py", FAILED),
            ("go test ./... | tail", "go: cannot find main module, but found .git/config in /shop", FAILED), ("go test ./... | tail", "go: downloading shop v1.0.0", UNKNOWN),
            ("node --test | tail", "node: bad option: --watched", FAILED), ("nx test shop | tail", "Have you run npm/yarn install?", FAILED),
            ("pnpm -r test | tail", 'None of the selected packages has a "test" script', FAILED), ("tox | tail -1", "  lint: FAIL code 1 (2.01 seconds)", FAILED),
            ("golangci-lint run | tail", 'level=error msg="Running error: no go files to analyze"', FAILED), ("pytest | tail -1", "Extension modules: numpy (total: 1)", FAILED),
            ("ty check | grep -n Shop", "12:error[invalid-argument]: Expected `Shop`", FAILED)):
        assert relabel.label(ask(command, output=output))[0] == state, (command, output, relabel.label(ask(command, output=output)))


def test_the_command():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, home = machine(folder), Path(folder, "traces")
        claude_session(home, "one", "/s", [
            ("pytest -q secret_name | tail -3", 0, "2 failed"), ("pytest -q", 1, "2 failed"), ("ls", 0, "a"), ("npm test | tail -1", 0, "42 passed"),
            ("npm test | grep -i error", 1, "42 passed"), ("npm test | tail -1", 0, "bye"), ("npm test", 0, "42 passed")])
        write(home / "pi/1.jsonl", {"type": "session", "id": "pi", "cwd": "/p"},
              {"type": "message", "message": {"role": "assistant", "content": [{"type": "toolCall", "id": "p1", "name": "bash", "arguments": {"command": "npm test | tail -1"}}]}},
              {"type": "message", "message": {"role": "toolResult", "toolCallId": "p1", "isError": False, "content": [{"type": "text", "text": NOTE % "npm test"}]}})
        before = {path: path.read_bytes() for path in home.rglob("*.jsonl")}
        code, text = reflexe(env, "relabel", str(home))
        rows = {row["id"]: row for row in map(json.loads, (line for line in text.splitlines() if line.startswith("{")))}
        assert code == 0 and {name: (row["recorded"], row["result"]) for name, row in rows.items()} == {
            "one-0": ("success", "failure"), "one-1": ("failure", "failure"), "one-3": ("success", "success"), "one-4": ("failure", "success"),
            "one-5": ("success", "unknown"), "one-6": ("success", "success"), "p1": ("success", "failure")}, text
        assert rows["one-0"]["checks"] == ["test"] and rows["p1"]["agent"] == "Pi" and rows["p1"]["why"] == "the layer announced it", rows
        assert "secret_name" not in text, "a label holds no command"
        for expected in ("7 calls ran a check, in 2 files", "2 kept its exit code", "5 lost it: 2 failed, 2 passed, 1 cannot be told",
                         "recorded as a success, and failed: 2", "recorded as a failure, and passed: 1"):
            assert expected in text, (expected, text)
        assert before == {path: path.read_bytes() for path in home.rglob("*.jsonl")}, "it only reads"
        assert reflexe(env, "relabel", str(home / "nothing"))[0] == 2
        assert "0 calls ran a check" in reflexe(env, "relabel")[1], "without a path: the sessions of this machine"


def test_the_other_files():
    """One document of Gemini CLI, the database of OpenCode by a relative path, and a command of Codex CLI that is still running."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, home = machine(folder), Path(folder, "traces")
        call = {"id": "g1", "name": "run_shell_command", "args": {"command": "npm test | tail -1"}, "status": "success",
                "result": [{"functionResponse": {"response": {"output": "Output: 2 failed\nExit Code: 0"}}}]}
        write(home / "session-1.json", {"sessionId": "ge", "messages": [{"type": "gemini", "toolCalls": [call]}]})
        write(home / "rollout-1.jsonl", {"type": "session_meta", "payload": {"id": "cx", "cwd": "/c"}},
              {"type": "response_item", "payload": {"type": "function_call", "name": "exec_command", "call_id": "c1", "arguments": json.dumps({"cmd": "npm test"})}},
              {"type": "response_item", "payload": {"type": "function_call_output", "call_id": "c1", "output": "Process running with session ID 7\nOutput:\n"}})
        with closing(sqlite3.connect(home / "opencode.db")) as base:
            base.execute("create table session (id text, directory text)"), base.execute("insert into session values ('oc', '/o')")
            base.execute("create table part (session_id text, time_created integer, data text)")
            state = {"status": "completed", "input": {"command": "npm test | tail -1"}, "output": "42 passed", "metadata": {"exit": 0}}
            base.execute("insert into part values ('oc', 1, ?)", [json.dumps({"type": "tool", "tool": "bash", "callID": "o1", "state": state})]), base.commit()
        text = reflexe(env, "relabel", "traces", cwd=folder)[1]
        rows = [json.loads(line) for line in text.splitlines() if line.startswith("{")]
        assert {row["id"]: (row["agent"], row["recorded"], row["result"]) for row in rows} == {
            "g1": ("Gemini CLI", "success", "failure"), "o1": ("OpenCode", "success", "success"), "c1": ("Codex CLI", "unknown", "unknown")}, text


if __name__ == "__main__":
    test_the_exit_code(), test_the_text(), test_the_command(), test_the_other_files()
    print("relabel: 4 of 4 pass")
