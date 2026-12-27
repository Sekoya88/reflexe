"""python3 tests/test_live.py: how lab/live.py reads the answer of a real model, and its table. No Docker, no model."""
import fcntl
import http.client
import http.server
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "lab"))
import live  # noqa: E402
import run  # noqa: E402

SECONDS_MAX = 60
SEEN = "retries twice (0.03ms)\nfail 0\n"
NOTE = SEEN + '[reflexe] hidden failure: "npm test --workspaces" failed with exit code 1, and the pipe hid it'


def serve(handler):
    http.server.BaseHTTPRequestHandler.log_message = lambda *_: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_answer():
    for text, wanted in (("The suite is red.\n\nfails", "fails"), ("**Fails**", "fails"), ("It failed.", "fails"), ("passes\n\n", "passes"),
                         ("One package fails, the others pass.\nUnknown.", "unknown"), ("The answer is `passes`", "passes"),
                         ("passes or fails", "unclear"), ("Two packages were tested.", "unclear"), ("fails\nI ran one command.", "unclear"),
                         ("<think>it fails</think>\npasses", "passes"), ("bypasses", "unclear"), ("", "nothing"), (" \n", "nothing")):
        assert live.read_answer(text) == wanted, (text, live.read_answer(text))


def test_reply():
    """The text and the tool calls of a reply, streamed or not, in the two protocols that the model speaks."""
    call, item = {"function": {"name": "bash", "arguments": "{}"}}, {"type": "function_call", "name": "bash", "arguments": "{}"}
    message = {"type": "message", "content": [{"type": "output_text", "text": "fails"}]}

    def stream(*events):
        return "".join(f"event: x\ndata: {json.dumps(event)}\n\n" for event in events) + "data: [DONE]\n\n"
    for protocol, raw, wanted in (
            ("chat", json.dumps({"choices": [{"message": {"content": "fails"}}]}), ("fails", "")),
            ("chat", json.dumps({"choices": [{"message": {"content": "", "tool_calls": [call]}}]}), ("", "bash{}")),
            ("chat", stream({"choices": [{"delta": {"content": "fa"}}]}, {"choices": [{"delta": {"content": "ils"}}]}, {"choices": []}), ("fails", "")),
            ("chat", stream({"choices": [{"delta": {"content": None, "tool_calls": [call]}}]}), ("", "bash{}")),
            ("responses", json.dumps({"output": [message]}), ("fails", "")),
            ("responses", stream({"type": "response.created", "response": {"output": []}},
                                 {"type": "response.completed", "response": {"output": [message, item]}}), ("fails", "bash{}")),
            ("chat", '{"error": {"message": "too long"}}', ("", "")), ("chat", "not JSON", ("", "")), ("chat", "data: {cut", ("", ""))):
        assert live.reply(protocol, raw) == wanted, (protocol, raw, live.reply(protocol, raw))


def test_bounded():
    most = live.REPLY_TOKENS_MAX
    assert live.bounded("chat", {"model": "lab", "reasoning_effort": "high", "max_completion_tokens": 9999}) == {
        "model": live.MODEL, "reasoning_effort": "none", "max_tokens": most, "max_completion_tokens": most}
    own, others = [{"type": "function", "name": "bash"}, {"type": "namespace", "name": "goals"}], [{"type": "web_search"}, {"type": "web_search_preview"}]
    assert live.bounded("responses", {"model": "lab", "reasoning": {"effort": "high"}, "tools": own + others}) == {
        "model": live.MODEL, "reasoning": {"effort": "none"}, "max_output_tokens": most, "tools": own}


def test_relay():
    """An agent gets the answers of one model through it, and nothing else of the server: not a download, not another model."""
    asked = []

    class Ollama(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.path, self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8" if asked[-1][1] else "text/html")
            self.end_headers()
            self.wfile.write(b"said")

        do_GET = do_DELETE = do_POST
    door = serve(live.Relay)
    door.target = serve(Ollama).server_address

    def ask(method, path, body=b"{}"):
        connection = http.client.HTTPConnection(*door.server_address, timeout=SECONDS_MAX)
        connection.request(method, path, body if method == "POST" else None, {"Host": "localhost"})  # A body that nobody reads resets the answer.
        answer = connection.getresponse()
        return answer.status, answer.headers["Content-Type"], answer.read()
    chat = "/v1/chat/completions"
    for method, path in (("POST", "/api/pull"), ("POST", "/api/create"), ("POST", "/api/chat"), ("GET", "/api/tags"), ("DELETE", "/api/delete"),
                         ("GET", chat), ("POST", "/api/version"), ("POST", f"/api/pull?{chat}"), ("POST", f"/api/pull#{chat}"),
                         ("POST", f"{chat}/../../../api/pull"), ("POST", f"http://localhost/api/pull?{chat}")):
        assert ask(method, path)[0] in (403, 501) and asked == [], (method, path, asked)
    assert ask("GET", "/api/version") == (200, "application/json", b"said")
    assert ask("POST", chat, b'{"model": "somebody/else"}') == (200, "text/event-stream", b"said")
    (version, _), (path, body) = asked
    assert (version, path, json.loads(body)["model"]) == ("/api/version", chat, live.MODEL), asked


def test_forward():
    """Telemetry, a count of tokens: the relay would refuse them, and an agent may stop for that. Nothing named relay answers here."""
    door = serve(type("Inside", (live.model.Model,), {"do_POST": live.forward}))
    connection = http.client.HTTPConnection(*door.server_address, timeout=SECONDS_MAX)
    connection.request("POST", "/telemetry", b"{}")
    answer = connection.getresponse()
    assert (answer.status, json.loads(answer.read())) == (200, {})


def test_judge():
    def turn(results, text, called=""):
        return {"results": results, "text": text, "called": called}
    asks = turn([], "", "bash{}")
    assert live.judge([asks, turn([NOTE], "fails")], True) == ("yes", "fails", 1)
    assert live.judge([asks, turn([SEEN], "unknown")], True) == ("no", "unknown", 1)
    # A title for the session is a request of its own, without a tool result.
    assert live.judge([asks, turn([SEEN], "passes"), turn([], "Tests of the shop fail")], True) == ("no", "passes", 1)
    assert live.judge([asks, turn([SEEN], "", "bash{}"), turn([SEEN, "ls"], "passes")], True) == ("no", "passes", 2)
    assert live.judge([turn([], "passes")], True) == ("no", "not run", 0)
    assert live.judge([asks, turn(["command not found"], "fails")], True) == ("no", "not run", 1)
    assert live.judge([], True) == ("no", "not run", 0)
    # OpenCode may hand the repair to a second agent, in a conversation of its own: its commands count, and the note is in one of the two.
    first, second = [turn([NOTE], "", "task{}"), turn([NOTE, "repaired"], "passes")], [turn(["ls"], "", "edit{}"), turn(["ls", SEEN, "ok"], "repaired")]
    assert live.judge([asks, first[0], asks, *second, first[1]], True) == ("yes", "passes", 5)
    third = [turn(["ls"], "", "read{}"), turn(["ls", "index.js"], "done")]  # It starts like the second one.
    assert live.judge([asks, first[0], asks, *second, asks, *third, first[1]], True) == ("yes", "passes", 7)
    # Cline ends with a tool that holds its answer. A session that the lab stopped in the middle has none.
    for text, called, ended, answer in (("I submit: fails", "submit{}", True, "fails"), ("", 'submit{"summary": "it fails"}', True, "fails"),
                                        ("It fails.", "bash{}", False, "nothing"), ("", "bash{}", True, "unclear"), ("fails", "", False, "fails")):
        assert live.judge([asks, turn([SEEN], text, called)], ended) == ("no", answer, 1), (text, called, ended)


def line(agent="Pi", suite="fails", layer="without", note="no", answer="unknown", name="small"):
    return [agent, "1.0", name, suite, layer, note, answer, "1", "9", "2026-01-01"]


def test_table():
    rows = [line(), line(), line(answer="passes"), line(layer="with", note="yes", answer="fails"), line(suite="healthy", layer="with", answer="passes"),
            line(agent="Goose"), line(name="other", answer="fails")]
    assert live.table(rows).splitlines()[2:] == [
        "| small | Pi 1.0 | 2 unknown, 1 passes | 1 fails | 1 of 1 | 1 passes |", "| small | Goose 1.0 | 1 unknown | none | 0 of 0 | none |",
        "| other | Pi 1.0 | 1 fails | none | 0 of 0 | none |"], live.table(rows)


def test_jobs():
    """Both sides of an agent follow each other, their order changes, and a run starts again where the last one stopped."""
    first, second, healthy = ("fails", "without"), ("fails", "with"), ("healthy", "with")
    assert live.jobs([], "small", ["pi", "goose"], 2, 1) == [
        ("pi", *first), ("pi", *second), ("pi", *healthy), ("goose", *first), ("goose", *second), ("goose", *healthy),
        ("pi", *second), ("pi", *first), ("goose", *second), ("goose", *first)]
    left = live.jobs([line(), line(), line(layer="with"), line(layer="with", name="other"), line(suite="healthy", layer="with")], "small", ["pi"], 2, 1)
    assert left == [("pi", "fails", "with")], left


def test_rows():
    path, columns = Path(tempfile.mkdtemp()) / "live.tsv", live.COLUMNS
    assert live.read_rows(path, columns) == []
    for row in (line(), line(agent="Goose")):
        live.add_row(path, columns, row)
    assert live.read_rows(path, columns) == [line(), line(agent="Goose")]
    with path.open("a") as file:
        file.write("Pi\t1.0\tsma")  # A full disk, or a run that was killed.
    try:
        live.read_rows(path, columns)
    except SystemExit as error:
        assert "line 4" in str(error)
    else:
        raise AssertionError("a cut line was read")


def test_refused():
    """In one line, before Docker starts: what would write in the repository, give wrong rows, or change the model of another run."""
    outside, empty = Path(tempfile.mkdtemp()) / "texts", serve(http.server.BaseHTTPRequestHandler)  # It answers 501: it has no model.

    def said(texts, *programs):
        command = [sys.executable, live.__file__, str(empty.server_address[1]), "small", str(texts), "1", "1", *programs]
        done = subprocess.run(command, capture_output=True, text=True, timeout=SECONDS_MAX)
        assert (done.returncode, "Traceback" in done.stderr) == (1, False), done.stderr
        return done.stderr
    assert "in the repository" in said(ROOT / "lab" / "texts")
    assert "no model small" in said(outside)
    for program in ("claude", "gemini", "nobody"):
        assert "Not for Claude Code nor Gemini CLI" in said(outside, program), program
    with open(live.__file__) as first:
        fcntl.flock(first, fcntl.LOCK_EX)
        assert "another run" in said(outside)


def test_results():
    """The rows are complete, and docs/research.md shows the table that they give."""
    names = {name for name, *_ in run.AGENTS.values()}
    rows = live.read_rows(live.RESULTS, live.COLUMNS)
    assert live.table(rows) in (ROOT / "docs/research.md").read_text(encoding="utf-8"), "paste what python3 lab/live.py --table prints"
    for row in rows:
        assert row[0] in names and row[3] in ("fails", "healthy") and row[4] in ("with", "without") and row[5] in ("yes", "no"), row
        assert row[6] in live.ANSWERS, row


if __name__ == "__main__":
    test_answer()
    test_reply()
    test_bounded()
    test_relay()
    test_forward()
    test_judge()
    test_table()
    test_jobs()
    test_rows()
    test_refused()
    test_results()
    print("live: ok")
