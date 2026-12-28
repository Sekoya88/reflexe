"""python3 tests/test_lab.py: the fake model of the lab, with requests made by hand in the four protocols, and the comparison. No Docker."""
import io
import json
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "lab"), str(ROOT / "scripts")]
import charts  # noqa: E402
import model  # noqa: E402
import run  # noqa: E402

SECONDS_MAX = 5
SCHEMA = {"type": "object", "properties": {"command": {"type": "string"}, "why": {"type": "string"}}, "required": ["command", "why"]}
FUNCTION = {"name": "bash", "parameters": SCHEMA}
SENT_BACK = "canary: done\n[reflexe] hidden failure"

# Protocol: path, path when it streams, a request with its tools, and the turn that carries a tool result.
PROTOCOLS = {
    "anthropic": ("/v1/messages", "/v1/messages",
                  {"messages": [{"role": "user", "content": "go"}], "tools": [{"name": "Bash", "input_schema": SCHEMA}]},
                  {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "call_0", "is_error": True,
                                                "content": [{"type": "text", "text": SENT_BACK}]}]}),
    "responses": ("/v1/responses", "/v1/responses",
                  {"input": [{"type": "message", "role": "user", "content": []}], "tools": [{"type": "function", **FUNCTION}]},
                  {"type": "function_call_output", "call_id": "call_0", "output": SENT_BACK}),
    "chat": ("/v1/chat/completions", "/v1/chat/completions",
             {"messages": [{"role": "user", "content": "go"}], "tools": [{"type": "function", "function": FUNCTION}]},
             {"role": "tool", "tool_call_id": "call_0", "content": SENT_BACK}),
    "gemini": ("/v1beta/models/lab:generateContent", "/v1beta/models/lab:streamGenerateContent?alt=sse",
               {"contents": [{"role": "user", "parts": [{"text": "go"}]}], "tools": [{"functionDeclarations": [FUNCTION]}]},
               {"role": "user", "parts": [{"functionResponse": {"name": "bash", "response": {"output": SENT_BACK}}}]}),
}
CONVERSATION = {"anthropic": "messages", "responses": "input", "chat": "messages", "gemini": "contents"}


def post(server, path, body):
    request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", json.dumps(body).encode(), method="POST")
    with urllib.request.urlopen(request, timeout=SECONDS_MAX) as reply:
        return reply.headers["Content-Type"], reply.read().decode()


def said(protocol, text, streams):
    """The arguments of the tool call, or the text, read the way a client of this protocol reads them."""
    if not streams:
        whole = json.loads(text)
    else:
        blocks = [block.split("data: ", 1)[1] for block in text.strip().split("\n\n")]
        if protocol == "chat":
            assert blocks.pop() == "[DONE]", text
        events = [json.loads(block) for block in blocks]
    if protocol == "anthropic":
        if not streams:
            return whole["content"][0].get("input") or whole["content"][0]["text"]
        assert [events[0]["type"], events[-1]["type"]] == ["message_start", "message_stop"], text
        delta = events[2]["delta"]
        return json.loads(delta["partial_json"]) if "partial_json" in delta else delta["text"]
    if protocol == "responses":
        if streams:
            assert [events[0]["type"], events[-1]["type"]] == ["response.created", "response.completed"], text
            whole = {"output": [event["item"] for event in events if event["type"] == "response.output_item.done"]}
        item = whole["output"][0]
        return json.loads(item["arguments"]) if item["type"] == "function_call" else item["content"][0]["text"]
    if protocol == "chat":
        message = events[0]["choices"][0]["delta"] if streams else whole["choices"][0]["message"]
        return json.loads(message["tool_calls"][0]["function"]["arguments"]) if message.get("tool_calls") else message["content"]
    part = (events[0] if streams else whole)["candidates"][0]["content"]["parts"][0]
    return part["functionCall"]["args"] if "functionCall" in part else part["text"]


def test_protocols():
    for protocol, (path, streaming_path, first, result) in PROTOCOLS.items():
        for streams in (False, True):
            out = io.StringIO()
            server = model.Server(0, out)
            threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
            key, where = CONVERSATION[protocol], streaming_path if streams else path
            for step in range(len(model.STEPS) + 1):
                body = {**first, key: first[key] + [result] * step, "stream": streams}
                kind, text = post(server, where, body)
                assert kind == ("text/event-stream" if streams else "application/json"), kind
                wanted = {"command": model.STEPS[step], "why": "lab"} if step < len(model.STEPS) else "done"
                assert said(protocol, text, streams) == wanted, (protocol, streams, step, text)
                post(server, where, body)  # A client that sends the same request again adds no line.
            assert said(protocol, post(server, where, {**first, "tools": [], "stream": streams})[1], streams) == "done", protocol
            lines = [json.loads(line) for line in out.getvalue().splitlines()]
            flag = {"anthropic": True, "gemini": False}.get(protocol)
            assert lines == [{"protocol": protocol, "step": step, "command": command, "text": SENT_BACK, "error": flag}
                             for step, command in enumerate(model.STEPS, 1)], (protocol, lines)
            server.shutdown(), server.server_close()


def test_steps():
    """A note that names a file adds one command: the model opens it. Cline sends JSON inside the text."""
    note = SENT_BACK + ': "reflexe canary" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1001/47-1.txt'
    for text in (note, note + "\n", json.dumps(note + "\n"), note + "\nProcess Group PGID: 71"):
        assert model.steps([(text, None), ("launch line", None)]) == model.STEPS + ["cat /tmp/reflexe-1001/47-1.txt"], text
    assert model.steps([]) == model.steps([(SENT_BACK, None)]) == model.STEPS


def test_shell_tool():
    def call(name, **properties):
        return model.shell_call([("read_file", {"properties": {"path": {}}}), (name, {"properties": properties})], "ls")
    assert call("shell", command={"type": "array"}) == ("shell", {"command": ["bash", "-c", "ls"]})
    assert call("exec_command", cmd={"type": "string"}) == ("exec_command", {"cmd": "ls"})
    assert call("write_stdin", chars={"type": "string"}) is None
    assert call("search", command={"type": "string"}) is None


def test_other_requests():
    server = model.Server(0, io.StringIO())
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    assert json.loads(post(server, "/v1/messages/count_tokens", {})[1])["input_tokens"] == 1
    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/v1/models", timeout=SECONDS_MAX) as reply:
        assert json.load(reply)["data"][0]["id"] == "lab"
    server.shutdown(), server.server_close()


NOTE = json.dumps('canary: done\n[reflexe] hidden failure: "reflexe canary" failed with exit code 1, and the pipe hid it')
READ = "tr '\\0' ' ' </proc/$$/cmdline; true "
OPENED = json.dumps("canary: 1 failed\ncanary: done\n")
SOURCED = "/bin/bash -c source ~/.agent/snapshot-bash-{}.sh && eval '" + READ + "' && pwd >| /tmp/agent-{}-cwd"


def line(launch="/bin/bash -c " + READ, shell="bash", version="1.0.0", bare='"canary: done"', layered=NOTE, door=run.RUN + "codex", opened=OPENED):
    return ["Codex CLI", version, shell, door, bare, layered, json.dumps(launch), opened, "2026-01-01"]


def test_verdict():
    lost, silent = '"canary: done"', 'nothing: "agent: 1"'
    not_found = NOTE.replace("exit code 1,", "exit code 127,")
    assert run.verdict(line(), line(version="2.0.0")) == "ok"
    assert run.verdict(None, line()) == "ok"
    for bad, says in ((line(layered=lost), "the note is lost"), (line(layered=not_found), "the note is lost"),
                      (line(layered=NOTE + NOTE), "2 notes"),
                      (line(version="", bare=silent, layered=silent), "does not start"),
                      (line(bare=silent, layered=silent), "no result without the layer"), (line(layered=silent), "no result with the layer"),
                      # What an agent prints is not what the model received.
                      (line(layered="nothing: " + NOTE), "no result with the layer")):
        for reference in (line(), None, bad):
            assert run.verdict(reference, bad).startswith("BAD: " + says), (says, run.verdict(reference, bad))
    refused = line(opened='"denied by policy" (error flag)')
    assert run.verdict(line(), refused).startswith("BAD: the agent does not open the full output any more"), run.verdict(line(), refused)
    assert run.verdict(refused, refused) == run.verdict(refused, line()) == run.verdict(None, refused) == "ok"


def test_launch_line():
    def quiet(old, new):
        return run.verdict(line(old), line(new)) == "ok"
    assert quiet(SOURCED.format("udlrmccwwjoo", "87a2"), SOURCED.format("tpjnmnhkecyl", "b99d"))
    assert quiet("Chunk ID: 1251c7\nOutput:\n/bin/bash -c " + READ, "Chunk ID: 1afd9a\nTokens: 4\nOutput:\n/bin/bash -c " + READ)
    assert quiet("bash -c " + READ + "\nProcess Group PGID: 76", "bash -c " + READ + "\nProcess Group PGID: 4711\nA new advice.")
    assert quiet("Output:\nbash -c " + READ, "Result:\nbash -c " + READ)
    assert quiet("bash -c PORT=8000 " + READ, "bash -c PORT=51234 " + READ)
    plain = "/bin/bash -c " + READ
    for new in ("/bin/zsh -c " + READ, "/bin/bash --norc -c " + READ, "/bin/bash -lc " + READ, "/bin/bash -c eval '" + READ + "'",
                "/bin/bash -c exec bash -c '" + READ + "'", "/bin/bash -c cd '/work' && " + READ, "/usr/bin/bash -c " + READ, "fish -c " + READ):
        said = run.verdict(line(plain), line(new))
        assert said.startswith("warning: the launch line changed: ") and new.split("tr '")[0] in said, (new, said)
    silent = line()
    silent[6] = 'nothing: "agent: 0"'
    assert run.verdict(line(), silent).startswith("warning: "), silent


def test_table():
    old = {("Codex CLI", shell): line(shell=shell) for shell in ("bash", "zsh")}
    text, bad = run.table(old, [line(shell="bash", version="2.0.0"), line(shell="zsh", version="2.0.0")])
    assert (text.splitlines()[1:], bad) == (["Codex CLI | 1.0.0 | 2.0.0 | bash: ok | zsh: ok"], False)
    text, bad = run.table(old, [line(shell="bash"), line(shell="zsh", layered='"canary: done"')])
    assert len(text.splitlines()) == 2 and "bash: ok | zsh: BAD: the note is lost" in text and bad, text
    text, bad = run.table(old, [line("/bin/bash -l -c " + READ), line(shell="zsh")])
    assert "warning" in text and not bad, text
    text, bad = run.table({}, [line(shell="bash", version="", bare="nothing: \"\"", layered="nothing: \"\"")])
    assert "Codex CLI | none | none | bash: BAD: does not start" in text and bad, text
    reference = run.read_results()
    assert len(reference) == 2 * len(run.AGENTS) + 4 * len(run.installs()) and not run.table(reference, list(reference.values()))[1]


def test_doors():
    """An agent has one line per way to load the layer, and a picture that only counts agents."""
    assert set(run.installs()) == {"claude", "codex", "opencode", "pi"}, run.installs()
    rows = [line(), line(door="codex install x && codex"), line(door=f"codex install x && {run.RUN}codex")]
    names = ["Codex CLI", "Codex CLI, installed", "Codex CLI, installed and reflexe run"]
    assert [run.name(one) for one in rows] == names
    old = {(run.name(one), "bash"): one for one in rows}
    text, bad = run.table(old, [rows[0], [*rows[1][:5], '"canary: done"', *rows[1][6:]], rows[2]])
    assert [one.split(" | ")[0] for one in text.splitlines()[1:]] == names and text.count("BAD") == 1 and bad, text
    lost = line(layered='"canary: done"', door="codex install x && codex")
    told = charts.told(["\t".join(one) for one in [run.COLUMNS, *rows, line(shell="zsh"), lost]])
    assert "1 of 1 with it" in told and "installed" not in told, told


if __name__ == "__main__":
    test_protocols()
    test_verdict()
    test_launch_line()
    test_table()
    test_doors()
    test_steps()
    test_shell_tool()
    test_other_requests()
    print("lab: ok")
