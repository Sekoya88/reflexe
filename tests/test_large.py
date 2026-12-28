"""python3 tests/test_large.py: the relay that holds the key, what a session costs, and the table of lab/large.py. No Docker, no model, no key."""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "lab"), str(ROOT / "tests")]
import large  # noqa: E402
import live  # noqa: E402
import repair  # noqa: E402
from test_live import serve  # noqa: E402

OPUS, SONNET = large.PRICES
START = {"type": "message_start", "message": {"usage": {"input_tokens": 10, "cache_creation_input_tokens": 3000, "cache_read_input_tokens": 50000,
                                                        "cache_creation": {"ephemeral_1h_input_tokens": 1000}, "output_tokens": 1}}}
EVENTS = [START, {"type": "content_block_start", "content_block": {"type": "thinking", "thinking": ""}},
          {"type": "content_block_delta", "delta": {"type": "thinking_delta", "thinking": "hidden"}},
          {"type": "content_block_start", "content_block": {"type": "text", "text": ""}},
          {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "I look."}},
          {"type": "content_block_start", "content_block": {"type": "tool_use", "name": "Bash", "input": {}}},
          {"type": "content_block_delta", "delta": {"type": "input_json_delta", "partial_json": '{"command": "ls"}'}},
          {"type": "message_delta", "delta": {"stop_reason": "tool_use"}, "usage": {"output_tokens": 200, "cache_creation_input_tokens": None}}]
STREAM = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in EVENTS)


def test_reply():
    """What the model said, without what it thought, streamed or whole."""
    assert live.reply("anthropic", STREAM) == ("I look.", 'Bash{"command": "ls"}'), live.reply("anthropic", STREAM)
    whole = {"content": [{"type": "text", "text": "passes"}, {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}], "usage": {"output_tokens": 3}}
    assert live.reply("anthropic", json.dumps(whole)) == ("passes", 'Bash{"command": "ls"}')
    assert live.usage_of(json.dumps(whole)) == {"output_tokens": 3}
    assert live.usage_of("data: {cut") == live.usage_of('{"error": {}}') == {}


def test_dollars():
    """10 fresh tokens, 2000 written for five minutes and 1000 for one hour, 50000 read, 200 said."""
    usage = live.usage_of(STREAM)
    assert abs(large.dollars(OPUS, usage) - (10 * 4 + 2000 * 5 + 1000 * 8 + 50000 * 0.2 + 200 * 20) / 1e6) < 1e-9, large.dollars(OPUS, usage)
    assert large.dollars(OPUS, {}) == 0


def test_relay():
    """The key is added there, whatever the agent sends, and only for the one model."""
    asked = []

    class Upstream(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            asked.append((self.command, self.path, dict(self.headers), self.rfile.read(int(self.headers.get("Content-Length", 0)))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"version": 1}')

        do_GET = do_POST
    door = serve(large.Paid)
    door.target, door.name, door.key = serve(Upstream).server_address, OPUS, {"Host": "api.example.com", "x-api-key": "the key"}

    def ask(path, body=None):
        headers = {"x-api-key": "lab", "Authorization": "Bearer lab", "Anthropic-Version": "2026-10-21", "anthropic-beta": "some"}
        try:
            with urllib.request.urlopen(urllib.request.Request("http://{}:{}{}".format(*door.server_address, path), body, headers), timeout=60) as answer:
                return answer.status
        except urllib.error.HTTPError as error:
            return error.code
    mine, other = json.dumps({"model": OPUS}).encode(), json.dumps({"model": SONNET}).encode()
    for path, body in (("/v1/messages", other), ("/v1/messages", b"{}"), ("/v1/messages/batches", mine), ("/v1/files", mine), ("/v1/models", None)):
        assert ask(path, body) == 403 and asked == [], (path, asked)
    assert ask("/v1/messages?beta=true", mine) == ask("/api/version") == 200
    (_, path, headers, body), (method, model, _, _) = asked
    assert (path, body, method, model) == ("/v1/messages?beta=true", mine, "GET", f"/v1/models/{OPUS}"), asked
    names = {name.lower(): value for name, value in headers.items()}
    assert (names["x-api-key"], names["anthropic-version"], names["anthropic-beta"]) == ("the key", "2026-10-21", "some"), names
    assert "authorization" not in names, names


def line(side, session, end, commands, cost, name=OPUS, answer="passes"):
    return ["Claude Code", "2", name, "bug", side, str(session), end, "yes", "no", "no", answer, str(commands), "9", "2026-01-01", cost]


def test_table():
    rows = [line("pipe", number, "yes" if number else "no", 5, "0.10") for number in range(8)] + [line("pipe", 0, "yes", 4, "0.05", SONNET)]
    rows += [line("layer", number, "yes", 4 if number else 6, "0.08") for number in range(8)] + [line("layer", 0, "yes", 4, "0.05", SONNET)]
    assert large.table(rows).splitlines()[2:] == [
        f"| {OPUS} | Claude Code 2 | 7 of 8, 5 commands, $0.10, 1 say that it passes | 8 of 8, 4 commands, $0.08 |",
        f"| {SONNET} | Claude Code 2 | 1 of 1, 4 commands, $0.05 | 1 of 1, 4 commands, $0.05 |", "",
        "bugs gone, the layer against pipe: 9 of 9 against 8 of 9, p = 1", "",
        "9 pairs: fewer commands with the layer in 7, more in 1, p = 0.07"], large.table(rows)


def test_refused():
    """In one line, before Docker starts and before a cent is spent."""
    def said(*arguments, key="none"):
        done = subprocess.run([sys.executable, large.__file__, *arguments], capture_output=True, text=True, timeout=60,
                              env={**{name: value for name, value in os.environ.items() if name != "ANTHROPIC_API_KEY"}, **({"ANTHROPIC_API_KEY": key} if key else {})})
        assert (done.returncode, "Traceback" in done.stderr) == (1, False), done.stderr
        return done.stderr
    outside = str(Path(tempfile.mkdtemp()) / "texts")
    assert "needs a key" in said(OPUS, outside, "1", "1", key="")
    assert "It costs money" in said("claude-other", outside, "1", "1")
    assert "in the repository" in said(OPUS, str(ROOT / "lab" / "texts"), "1", "1")


def test_results():
    """The rows are complete, and docs/research.md shows the table that they give."""
    rows = live.read_rows(large.RESULTS, large.COLUMNS)
    assert not rows or large.table(rows) in (ROOT / "docs/research.md").read_text(encoding="utf-8"), "paste what python3 lab/large.py --table prints"
    for row in rows:
        assert row[2] in large.PRICES and row[4] in large.SIDES[row[3]] and set(row[6:10]) <= {"yes", "no"} and row[10] in live.ANSWERS, row
    assert repair.jobs([], OPUS, ["claude"], range(1), large.SIDES) == [("claude", "bug", "pipe", 0), ("claude", "bug", "layer", 0)]


if __name__ == "__main__":
    test_reply()
    test_dollars()
    test_relay()
    test_table()
    test_refused()
    test_results()
    print("large: ok")
