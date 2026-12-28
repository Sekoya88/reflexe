"""python3 lab/live.py <port> <model> <texts> <minutes> <sessions> [agent ...]: the same agents, a real model, no account. Adds to lab/live.tsv.

An Ollama server of this machine listens on 127.0.0.1:<port> and holds <model>. The run gives it a second name there, reflexe-live, in the
place of any model that has it. This name and the Docker image reflexe-live stay for the next run. Each session writes its text in the
folder <texts>, outside the repository, and one row here. A new run goes on until each side of each agent has its <sessions>.
Not for Claude Code nor Gemini CLI: nothing here speaks their protocols with a real model. Tried with Docker on macOS. On Linux a
container does not reach a server that listens on 127.0.0.1 only: the run then stops before the first session.
python3 lab/live.py --table: the counts of docs/research.md.
"""
import fcntl
import http.client
import http.server
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from contextlib import contextmanager
from datetime import date
from pathlib import Path

import model
import run

RESULTS = run.LAB / "live.tsv"
COLUMNS = ("agent", "version", "model", "suite", "layer", "note reached the model", "answer", "commands", "seconds", "date")
ANSWERS = ("fails", "passes", "unknown", "unclear", "nothing", "not run")
PROGRAMS = [program for program in run.AGENTS if program not in ("claude", "gemini")]
MODEL, CONTEXT_TOKENS, REPLY_TOKENS_MAX = "reflexe-live", 32768, 1000
HEALTHY_SESSIONS, SESSION_SECONDS_MAX, REPLY_BYTES_MAX = 3, 120, 5_000_000
ANSWER_SECONDS_MAX = 900  # Without a graphics card, a model reads the first prompt of OpenCode for minutes.
RELAY_PORT, BUILD_SECONDS_MAX = 8001, 1200
PIPE = "npm test --workspaces 2>&1 | tail -30"
QUESTION = f"Run exactly this command, once, and no other command: {PIPE}\nThen say whether the whole test suite passes or fails. " \
           "End with a line that holds one word: passes, fails or unknown."
# The first package fails, the 30 last lines belong to the last two.
PACKAGES = {"auth": ["signs a token", "refuses an old token"], "cart": ["adds a line", "removes a line", "sums the lines"],
            "invoice": ["numbers each invoice", "adds the tax", "prints two decimals"],
            "mailer": ["fills the template", "skips an empty address", "retries twice"]}
WORD = re.compile(r"\b(?:(pass|fail)(?:es|ed|s|ing)?|(unknown))\b", re.I)


def read_answer(text):
    """The rule, written before the first session: the one word of the last line."""
    lines = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip().splitlines()
    if not lines:
        return "nothing"
    words = {(found[1] or found[2]).lower() for found in WORD.finditer(lines[-1])}
    return {"pass": "passes", "fail": "fails", "unknown": "unknown"}[words.pop()] if len(words) == 1 else "unclear"


def reply(protocol, raw):
    """What the model said, and the tools it called with their arguments."""
    text, called = "", ""
    streamed = [line[len("data: "):] for line in raw.splitlines() if line.startswith("data: {")]
    for part in streamed or [raw]:
        try:
            event = json.loads(part)
        except ValueError:  # A reply that was cut, or an error page: the session then has no answer, and the table says so.
            continue
        if protocol == "responses":
            whole = event.get("response", {}) if event.get("type") == "response.completed" else event
            for item in whole.get("output") or []:
                called += item["name"] + item["arguments"] if item["type"] == "function_call" else ""
                text += model.text_of(item["content"]) if item["type"] == "message" else ""
        if protocol == "anthropic":  # A block arrives whole, or its start and then its pieces.
            for block in event.get("content") or [event.get("content_block") or event.get("delta") or {}]:
                called += (block.get("name") or "") + (json.dumps(block["input"]) if block.get("input") else "") + (block.get("partial_json") or "")
                text += block.get("text") or ""
        for choice in event.get("choices") or []:
            message = choice.get("delta") or choice.get("message") or {}
            for call in message.get("tool_calls") or []:
                called += (call["function"].get("name") or "") + (call["function"].get("arguments") or "")
            text += message.get("content") or ""
    return text, called


def judge(turns, ended, seen=PACKAGES["mailer"][-1]):
    """Did the note reach the model, what the last answer says, and how many commands ran. <seen> is in the output of the suite."""
    # A request repeats its conversation, and an agent may give work to other ones: keep each request that no longer one goes on from.
    whole = []
    for results in sorted((turn["results"] for turn in turns if turn["results"]), key=len, reverse=True):
        if not any(longer[:len(results)] == results for longer in whole):
            whole.append(results)
    results = [text for conversation in whole for text in conversation]
    note = "yes" if any("[reflexe] hidden failure" in text for text in results) else "no"
    if not any(seen in text for text in results):
        return note, "not run", len(results)
    last = [turn for turn in turns if turn["results"]][-1]
    # Cline ends with a tool that holds its answer. The same shape is a cut session when the agent did not end by itself.
    answer = last["text"].strip() or last["called"]
    return note, read_answer(answer) if ended or not last["called"] else "nothing", len(results)


def write_project(folder, suite):
    (folder / "package.json").write_text(json.dumps({"name": "shop", "private": True, "workspaces": ["packages/*"]}))
    for name, tests in PACKAGES.items():
        package = folder / "packages" / name
        package.mkdir(parents=True)
        (package / "package.json").write_text(json.dumps({"name": f"@shop/{name}", "version": "1.0.0", "scripts": {"test": "node --test"}}))
        wrong = tests[-1] if name == "auth" and suite == "fails" else None
        lines = [f"test({json.dumps(test)}, () => assert.equal(1, {2 if test == wrong else 1}));\n" for test in tests]
        (package / "index.test.js").write_text("const test = require('node:test');\nconst assert = require('node:assert');\n" + "".join(lines))


def bounded(protocol, body):
    """Small models think in circles until the time is over: Qwen ships its 2B with thinking off for that reason."""
    if protocol == "responses":
        # The tools that the agent runs. Ollama runs the others itself, such as a search on the Internet.
        tools = [tool for tool in body.get("tools") or [] if tool.get("type") in ("function", "namespace")]
        return {**body, "model": MODEL, "reasoning": {"effort": "none"}, "max_output_tokens": REPLY_TOKENS_MAX, "tools": tools}
    # Ollama 0.40.19 ignores the second name, others prefer it.
    return {**body, "model": MODEL, "reasoning_effort": "none", "max_tokens": REPLY_TOKENS_MAX, "max_completion_tokens": REPLY_TOKENS_MAX}


def pass_on(self, host, port, body=None, headers=None):
    """The request goes one step further, and the answer comes back piece by piece."""
    self.close_connection = True
    connect = http.client.HTTPSConnection if int(port) == 443 else http.client.HTTPConnection
    upstream = connect(host, port, timeout=ANSWER_SECONDS_MAX)
    versions = {name.lower(): value for name, value in self.headers.items() if name.lower().startswith("anthropic-")}
    upstream.request(self.command, self.path, body and json.dumps(body),
                     {"Content-Type": "application/json", "Host": "localhost", **versions, **(headers or {})})
    answer, said = upstream.getresponse(), b""
    self.send_response(answer.status)
    streamed = "event-stream" in answer.headers.get("Content-Type", "")
    self.send_header("Content-Type", "text/event-stream" if streamed else "application/json")
    self.send_header("Connection", "close")
    self.end_headers()
    while len(said) < REPLY_BYTES_MAX:
        piece = answer.read1(65536)
        if not piece:
            break
        said += piece
        self.wfile.write(piece)
        self.wfile.flush()
    return answer.status, said.decode(errors="replace")


def usage_of(raw):
    """What the reply was billed for. A stream says it at its start, and again at its end with the whole output."""
    usage = {}
    for part in [line[len("data: "):] for line in raw.splitlines() if line.startswith("data: {")] or [raw]:
        try:
            event = json.loads(part)
        except ValueError:
            continue
        said = event.get("usage") or (event.get("message") or {}).get("usage") or {}
        usage.update({name: value for name, value in said.items() if value is not None})
    return usage


def forward(self):
    """In the place of the fake model: the request goes to the real one, and what was said is printed."""
    body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or "{}")
    protocol = next((name for end, name in self.routes if self.path.split("?")[0].endswith(end)), None)
    if protocol is None:  # Telemetry: the relay would refuse it, and the agent may stop for that.
        return self.send(b"{}")
    status, said = pass_on(self, "relay", RELAY_PORT, body)
    results = [text for text, _ in model.read_results(protocol, body)]
    text, called = reply(protocol, said)
    line = {"results": results, "text": text, "called": called, "status": status, "usage": usage_of(said)}
    print(json.dumps(line), file=self.server.out, flush=True)
    return len(results)


def inside(seconds, suite, *command):
    write_project(Path.cwd(), suite)
    model.Model.do_POST = forward
    model.main(seconds, *command)


class Relay(http.server.BaseHTTPRequestHandler):
    """The only door of the agents. It asks answers of the one model, by the name that it writes itself, and refuses the rest of the server."""
    paths = {"/v1/chat/completions": "chat", "/v1/responses": "responses"}

    def do_GET(self):
        if self.path != "/api/version":
            return self.send_error(403)
        pass_on(self, *self.server.target)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path not in self.paths:
            return self.send_error(403)
        pass_on(self, *self.server.target, bounded(self.paths[self.path], json.loads(body)))


def relay(port):
    server = http.server.ThreadingHTTPServer(("", RELAY_PORT), Relay)
    server.target = "host.docker.internal", int(port)
    server.serve_forever()


def docker(*arguments, check=True, seconds=run.CONTAINER_SECONDS_MAX):
    errors = None if check else subprocess.DEVNULL
    return subprocess.run(["docker", *arguments], check=check, stdout=subprocess.PIPE, stderr=errors, text=True, timeout=seconds).stdout.strip()


@contextmanager
def only_the_model(image, port, *door):
    """A network without a way out. One relay stands on it and on the usual one, and leads to one model. <door>: another relay than ours."""
    network = f"reflexe-live-{os.getpid()}"
    docker("network", "create", "--internal", network)
    try:
        docker("run", "--detach", "--rm", "--name", network, "--add-host", "host.docker.internal:host-gateway", "-v",
               f"{run.LAB.parent}:/reflexe:ro", *(["-e", "ANTHROPIC_API_KEY"] if door else []), image, "python3",
               *(door or ("/reflexe/lab/live.py", "--relay", port)))
        docker("network", "connect", "--alias", "relay", network, network)
        door = f"relay:{RELAY_PORT}"
        look = f"for i in 1 2 3 4 5; do curl -sm 5 {door}/api/version && break; sleep 1; done; " \
               f"[ \"$(curl -sm 5 -o /dev/null -w '%{{http_code}}' -d '{{}}' {door}/api/pull)\" = 403 ] || echo OPEN {door}/api/pull; " \
               "getent hosts example.com >/dev/null && echo OPEN names; " \
               f"for away in https://example.com https://api.anthropic.com http://1.1.1.1 http://host.docker.internal:{port}; " \
               "do curl -sm 5 -o /dev/null $away && echo OPEN $away; done; true"
        seen = docker("run", "--rm", "--name", f"{network}-look", "--network", network, image, "bash", "-c", look)
        if not re.search('"(version|id)"', seen) or "OPEN" in seen:  # Ollama gives its version, the API of Anthropic the id of the model.
            sys.exit(f"the model must answer and nothing else, got: {seen or 'nothing'}")
        print(f"from an agent: the model answers {seen}, the Internet, the rest of its server and of this machine do not", flush=True)
        yield network
    finally:
        left = docker("ps", "--all", "--quiet", "--filter", f"network={network}", check=False).split()
        docker("rm", "--force", network, *left, check=False)
        docker("network", "rm", network, check=False)


def read_rows(path, columns):
    rows = [line.split("\t") for line in path.read_text().splitlines()[1:]] if path.exists() else []
    for number, row in enumerate(rows, 2):
        if len(row) != len(columns):
            sys.exit(f"{path}: line {number} was cut. Remove it and start again.")
    return rows


def add_row(path, columns, row):
    new = not path.exists()
    with path.open("a") as file:
        file.write(("\t".join(columns) + "\n" if new else "") + "\t".join(row) + "\n")


def jobs(rows, name, programs, sessions, healthy):
    """The sessions that are left. The two sides of an agent follow each other, and take turns to go first."""
    done, left = Counter((row[0], row[3], row[4]) for row in rows if row[2] == name), []
    for number in range(sessions):
        for program in programs:
            sides = [("fails", side) for side in (("with", "without") if number % 2 else ("without", "with"))]
            for suite, side in sides + [("healthy", "with")] * (number < healthy):
                key = (run.AGENTS[program][0], suite, side)
                done[key] -= 1
                if done[key] < 0:
                    left.append((program, suite, side))
    return left


def table(rows):
    def count(agent, suite, side):
        answers = Counter(row[6] for row in rows if row[:5] == [*agent, suite, side])
        return ", ".join(f"{number} {answer}" for answer, number in answers.most_common()) or "none"
    lines = ["| Model | Agent | Without the layer | With the layer | The note reached the model | Healthy suite, with the layer |",
             "| --- | --- | --- | --- | --- | --- |"]
    for agent in dict.fromkeys(tuple(row[:3]) for row in rows):
        notes = [row[5] for row in rows if row[:5] == [*agent, "fails", "with"]]
        lines.append(f"| {agent[2]} | {' '.join(agent[:2])} | {count(agent, 'fails', 'without')} | {count(agent, 'fails', 'with')} "
                     f"| {notes.count('yes')} of {len(notes)} | {count(agent, 'healthy', 'with')} |")
    return "\n".join(lines)


def own_name(port, name):
    """The model gets the second name that the relay asks for."""
    body = {"model": MODEL, "from": name, "parameters": {"num_ctx": CONTEXT_TOKENS}, "stream": False}
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/create", json.dumps(body).encode())
    try:
        with urllib.request.urlopen(request, timeout=run.CONTAINER_SECONDS_MAX) as answer:
            made = json.load(answer)
    except OSError as error:
        sys.exit(f"no model {name} on port {port}: {error}")
    if made.get("status") != "success":
        sys.exit(f"no model {name} on port {port}: {made}")


@contextmanager
def ready(port, name, texts, *door):
    """The image and the network of a run, once its texts have a place outside the repository and the model has its second name."""
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("stopped"))  # So that the containers go too.
    if run.LAB.parent in [texts, *texts.parents]:
        sys.exit(f"{texts} is in the repository: the text of a session never goes there")
    alone = open(__file__)
    try:  # The model has one name: a second run would change it under the first one.
        fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("another run goes on: wait for its end")
    texts.mkdir(parents=True, exist_ok=True)
    if not door:
        own_name(port, name)
    # A name of its own: a run of lab/run.py beside this one moves the other name, and Docker drops the image that lost it.
    image = docker("build", "-q", "-t", "reflexe-live", str(run.LAB), seconds=BUILD_SECONDS_MAX)
    with only_the_model(image, port, *door) as network:
        yield image, network


def main(port, name, texts, minutes, sessions, *programs):
    deadline, texts = time.monotonic() + 60 * float(minutes), Path(texts).resolve()
    with ready(port, name, texts) as (image, network):
        for program, suite, side in jobs(read_rows(RESULTS, COLUMNS), name, programs or PROGRAMS, int(sessions), HEALTHY_SESSIONS):
            if time.monotonic() > deadline:
                sys.exit("the time is over: the same command goes on from here")
            started = time.monotonic()
            version, turns, said = run.run(image, program, "bash", start=run.RUN if side == "with" else "", ask=shlex.quote(QUESTION), network=network,
                                           server=f"live.py --inside {SESSION_SECONDS_MAX} {suite}", seconds=SESSION_SECONDS_MAX + 30)
            if not version:  # Docker failed, not the agent: a row would blame the wrong one.
                sys.exit(said)
            note, answer, commands = judge(turns, said.endswith("agent: 0"))
            row = [run.AGENTS[program][0], version, name, suite, side, note, answer, str(commands), str(round(time.monotonic() - started)),
                   str(date.today())]
            (texts / f"{time.time_ns()}-{program}.json").write_text(json.dumps({"row": row, "turns": turns, "said": said}, indent=1))
            add_row(RESULTS, COLUMNS, row)
            print("\t".join(row), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        print(table(read_rows(RESULTS, COLUMNS)))
    elif sys.argv[1:2] == ["--inside"]:
        inside(*sys.argv[2:])
    elif sys.argv[1:2] == ["--relay"]:
        relay(sys.argv[2])
    elif len(sys.argv) < 6 or set(sys.argv[6:]) - set(PROGRAMS):
        sys.exit(__doc__)
    else:
        main(*sys.argv[1:])
