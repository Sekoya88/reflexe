"""python3 model.py <seconds> <command...>: runs an agent against a fake model on port 8000, prints what the agent sent back.

The model asks for each command of STEPS, one at a time, then opens the file that the note names, then says it is done. One JSON line per
tool result, on stdout.
"""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, GRACE_SECONDS = 8000, 5
# The last `true` keeps bash from becoming `tr`, whose own launch line would then be the answer.
STEPS = ["reflexe canary | tail -1", "tr '\\0' ' ' </proc/$$/cmdline; true"]
NAMED = re.compile(r"Full output: (/[\w./-]+)")
TOOL_NAME = re.compile(r"bash|shell|exec|terminal|command", re.I)
TOOL_PROPERTIES = ("command", "cmd", "script", "commands")
DEFAULTS = {"string": "lab", "boolean": False, "integer": 10, "number": 10, "array": [], "object": {}}


def text_of(content):
    """What the client sent, as text. A shape we do not know stays visible as JSON."""
    if isinstance(content, str):
        return content
    if isinstance(content, list) and all(isinstance(part, dict) and isinstance(part.get("text"), str) for part in content):
        return "".join(part["text"] for part in content)
    return json.dumps(content, ensure_ascii=False)


def read_tools(protocol, body):
    tools = body.get("tools") or []
    if protocol == "gemini":
        tools = [one for tool in tools for one in tool.get("functionDeclarations", [])]
    for tool in tools:
        tool = tool.get("function") or tool
        schema = next((tool[key] for key in ("input_schema", "parameters", "parametersJsonSchema") if tool.get(key)), {})
        yield tool.get("name") or "", schema


def read_results(protocol, body):
    """(text, error flag) of each tool result of the conversation. The flag is None when the protocol has none."""
    if protocol == "anthropic":
        blocks = [block for message in body["messages"] if isinstance(message["content"], list) for block in message["content"]]
        return [(text_of(block.get("content", "")), block.get("is_error", False)) for block in blocks if block["type"] == "tool_result"]
    if protocol == "responses":
        items = body["input"] if isinstance(body["input"], list) else []
        return [(text_of(item["output"]), None) for item in items if item.get("type", "").endswith("call_output")]
    if protocol == "chat":
        return [(text_of(message["content"]), None) for message in body["messages"] if message["role"] == "tool"]
    parts = [part for content in body["contents"] for part in content.get("parts", [])]
    answers = [part["functionResponse"]["response"] for part in parts if "functionResponse" in part]
    return [(text_of(answer.get("output", answer.get("error", answer))), "error" in answer) for answer in answers]


def steps(results):
    """The commands of a session. The layer names a file in the first result: a model that follows it opens it."""
    named = NAMED.search(results[0][0]) if results else None
    return STEPS + ([f"cat {named[1]}"] if named else [])


def shell_call(tools, command):
    """The name and the arguments of the first shell tool, or None."""
    for name, schema in tools:
        properties = schema.get("properties", {})
        key = next((key for key in TOOL_PROPERTIES if key in properties), None)
        if key is None or not TOOL_NAME.search(name):
            continue
        arguments = {}
        for other in schema.get("required", []):
            kind = properties.get(other, {})
            arguments[other] = kind["enum"][0] if kind.get("enum") else DEFAULTS.get(str(kind.get("type")).lower(), "lab")
        is_list = str(properties[key].get("type")).lower() == "array"
        one = ["bash", "-c", command] if is_list and key != "commands" else [command]
        return name, {**arguments, key: one if is_list else command}
    return None


def answer(protocol, body, step, call):
    """The whole answer, then the same as a list of (event, data) for a client that streams."""
    text, name, arguments = "done", *(call or (None, None))
    model, call_id = body.get("model", "lab"), f"call_{step}"
    if protocol == "anthropic":
        block = {"type": "tool_use", "id": call_id, "name": name, "input": arguments} if call else {"type": "text", "text": text}
        delta = {"type": "input_json_delta", "partial_json": json.dumps(arguments)} if call else {"type": "text_delta", "text": text}
        stop, usage = {"stop_reason": "tool_use" if call else "end_turn", "stop_sequence": None}, {"input_tokens": 1, "output_tokens": 1}
        whole = {"id": f"msg_{step}", "type": "message", "role": "assistant", "model": model, "content": [block], **stop, "usage": usage}
        events = [{"type": "message_start", "message": {**whole, "content": [], "stop_reason": None}},
                  {"type": "content_block_start", "index": 0, "content_block": {**block, **({"input": {}} if call else {"text": ""})}},
                  {"type": "content_block_delta", "index": 0, "delta": delta}, {"type": "content_block_stop", "index": 0},
                  {"type": "message_delta", "delta": stop, "usage": usage}, {"type": "message_stop"}]
        return whole, [(event["type"], event) for event in events]
    if protocol == "responses":
        item = {"type": "function_call", "id": f"fc_{step}", "call_id": call_id, "name": name, "arguments": json.dumps(arguments),
                "status": "completed"} if call else {"type": "message", "id": f"msg_{step}", "role": "assistant", "status": "completed",
                                                     "content": [{"type": "output_text", "text": text, "annotations": []}]}
        whole = {"id": f"resp_{step}", "object": "response", "created_at": 0, "model": model, "status": "completed", "output": [item],
                 "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}
        kind, field = ("function_call_arguments", "arguments") if call else ("output_text", "text")
        value, where = item["arguments"] if call else text, {"item_id": item["id"], "output_index": 0, "content_index": 0}
        empty = {**item, "status": "in_progress", **({"arguments": ""} if call else {"content": []})}
        events = [{"type": "response.created", "response": {**whole, "status": "in_progress", "output": []}},
                  {"type": "response.output_item.added", "output_index": 0, "item": empty},
                  {"type": f"response.{kind}.delta", **where, "delta": value}, {"type": f"response.{kind}.done", **where, field: value},
                  {"type": "response.output_item.done", "output_index": 0, "item": item}, {"type": "response.completed", "response": whole}]
        return whole, [(event["type"], {**event, "sequence_number": number}) for number, event in enumerate(events)]
    if protocol == "chat":
        function = {"index": 0, "id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}
        message = {"role": "assistant", "content": None, "tool_calls": [function]} if call else {"role": "assistant", "content": text}
        common = {"id": f"chat_{step}", "created": 0, "model": model}
        reason, usage = "tool_calls" if call else "stop", {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        whole = {**common, "object": "chat.completion", "usage": usage, "choices": [{"index": 0, "message": message, "finish_reason": reason}]}
        chunk = {**common, "object": "chat.completion.chunk"}
        return whole, [(None, {**chunk, "choices": [{"index": 0, "delta": message, "finish_reason": None}]}),
                       (None, {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": reason}], "usage": usage}), (None, "[DONE]")]
    part = {"functionCall": {"id": call_id, "name": name, "args": arguments}} if call else {"text": text}
    whole = {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}],
             "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1, "totalTokenCount": 2}, "modelVersion": model}
    return whole, [(None, whole)]


class Model(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    routes = (("/messages", "anthropic"), ("/responses", "responses"), ("/chat/completions", "chat"), ("enerateContent", "gemini"))

    def log_message(self, *_):
        pass

    def send(self, payload, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        entry = {"id": "lab", "name": "lab", "object": "model", "type": "model", "display_name": "lab", "created": 0, "owned_by": "lab"}
        self.send(json.dumps({"object": "list", "data": [entry], "models": [], "has_more": False}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or "{}")
        path = self.path.split("?")[0]
        protocol = next((name for end, name in self.routes if path.endswith(end)), None)
        if protocol is None:  # Token counts, telemetry.
            return self.send(b'{"input_tokens": 1, "totalTokens": 1}')
        results = read_results(protocol, body)
        step, commands = len(results), steps(results)
        if results:
            self.server.record(protocol, step, commands, *results[-1])
        call = shell_call(read_tools(protocol, body), commands[step]) if step < len(commands) else None
        whole, events = answer(protocol, body, step, call)
        if not (body.get("stream") or "stream" in path):
            return self.send(json.dumps(whole).encode())
        lines = [(f"event: {name}\n" if name else "") + f"data: {data if isinstance(data, str) else json.dumps(data)}\n\n"
                 for name, data in events]
        self.send("".join(lines).encode(), "text/event-stream")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, out):
        super().__init__(("127.0.0.1", port), Model)
        self.out, self.seen, self.lock, self.finished = out, set(), threading.Lock(), threading.Event()

    def record(self, protocol, step, commands, text, error):
        with self.lock:  # A client repeats the whole conversation in each request.
            if step in self.seen or step > len(commands):
                return
            self.seen.add(step)
            line = {"protocol": protocol, "step": step, "command": commands[step - 1], "text": text, "error": error}
            print(json.dumps(line, ensure_ascii=False), file=self.out, flush=True)
            if step == len(commands):
                self.finished.set()


def main(seconds, *command):
    server = Server(PORT, sys.stdout)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    agent = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=sys.stderr, start_new_session=True)
    deadline = time.monotonic() + float(seconds)
    while agent.poll() is None and time.monotonic() < deadline:
        if server.finished.wait(0.2):  # Some agents never stop by themselves: once the list is done, they have a few seconds.
            deadline = min(deadline, time.monotonic() + GRACE_SECONDS)
            server.finished.clear()
        time.sleep(0.1)
    code = agent.poll()
    if code is None:
        os.killpg(agent.pid, signal.SIGKILL)
        code = "stopped by the lab"
    print(f"agent: {code}", file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:])
