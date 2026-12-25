"""python3 tests/test_lab.py: the fake model of the lab, with requests made by hand in the four protocols. No Docker."""
import io
import json
import sys
import threading
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "lab"))
import model  # noqa: E402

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


if __name__ == "__main__":
    test_protocols()
    test_shell_tool()
    test_other_requests()
    print("lab: ok")
