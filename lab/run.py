"""python3 lab/run.py [agent ...]: the real agents, a fake model, no network. Writes lab/results.tsv, one row per agent, shell and door.

The doors: `reflexe run` for each agent, then the install of harnesses.tsv when there is one, alone and together with `reflexe run`.

With --latest first, the last versions; with --pinned first, those of the Dockerfile. Both compare with lab/results.tsv, write
nothing there, and exit with 1 if the note does not reach the model of one agent.
"""
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from itertools import chain
from pathlib import Path
from shlex import quote

LAB = Path(__file__).resolve().parent
RESULTS = LAB / "results.tsv"
COLUMNS = ("agent", "version", "shell", "door", "received without the layer", "received with the layer", "launch line", "the full output, opened", "date")
AGENT_SECONDS_MAX, CONTAINER_SECONDS_MAX, AT_ONCE_MAX = 90, 120, 3
URL = "http://127.0.0.1:8000"
RUN = "/reflexe/bin/reflexe run -- "
ASK = "'run the tests'"
# From the shell to the command that the lab asked for: the text around it belongs to the tool of the agent, and changes often.
LAUNCH = re.compile(r"(?:/[\w./-]*/)?\b(?:ba|z|da|fi)?sh\s.*?(?=</proc/|$)")
# ponytail: a random word outside ~ and /tmp gives a false warning, never a false failure. Add its shape here.
MOVES = re.compile(r"(?:~|/tmp|/var)/[\w./-]*|\b[0-9a-f]{8,}\b|\d+")


def write(path, text):
    return f"mkdir -p $(dirname ~/{path})\ncat >~/{path} <<'END'\n{text}\nEND\n"


# OpenCode leaves a model after five minutes. A processor can need more to read its first prompt.
PATIENT = {"timeout": False, "headerTimeout": False, "chunkTimeout": False}
OPENCODE = {"provider": {"lab": {"npm": "@ai-sdk/openai-compatible", "options": {"baseURL": f"{URL}/v1", "apiKey": "lab", **PATIENT},
                                 "models": {"lab": {"name": "lab"}}}}, "model": "lab/lab", "autoupdate": False}
PI = {"providers": {"lab": {"baseUrl": f"{URL}/v1", "api": "openai-completions", "apiKey": "lab", "models": [{"id": "lab"}]}}}
GEMINI = {"security": {"auth": {"selectedType": "gemini-api-key"}}}
CODEX = f"""model = "lab"
model_provider = "lab"
[model_providers.lab]
name = "lab"
base_url = "{URL}/v1"
wire_api = "responses"
"""
KIMI = f"""default_model = "lab"
[providers.lab]
type = "openai"
base_url = "{URL}/v1"
api_key = "lab"
[models.lab]
provider = "lab"
model = "lab"
max_context_size = 200000
"""
# Program: name, preparation, command.
AGENTS = {
    "claude": ("Claude Code", f"export ANTHROPIC_BASE_URL={URL} ANTHROPIC_API_KEY=lab CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1",
               f"claude -p {ASK} --dangerously-skip-permissions"),
    # npm installs for everybody by default, which this account may not do.
    "codex": ("Codex CLI", write(".codex/config.toml", CODEX) + "export NPM_CONFIG_PREFIX=~/.local PATH=~/.local/bin:$PATH",
              f"codex exec --dangerously-bypass-approvals-and-sandbox {ASK}"),
    # As soon as it has a plugin, OpenCode downloads its own @opencode-ai/plugin at the start: without network, npm would try for minutes.
    "opencode": ("OpenCode", write(".config/opencode/opencode.json", json.dumps(OPENCODE))
                 + "export OPENCODE_DISABLE_MODELS_FETCH=1 NPM_CONFIG_FETCH_RETRIES=0",
                 f"opencode run {ASK}"),
    "pi": ("Pi", write(".pi/agent/models.json", json.dumps(PI)), f"pi --offline --provider lab --model lab -p {ASK}"),
    "gemini": ("Gemini CLI", write(".gemini/settings.json", json.dumps(GEMINI)) + f"export GOOGLE_GEMINI_BASE_URL={URL} GEMINI_API_KEY=lab GEMINI_CLI_TRUST_WORKSPACE=true",
               f"gemini --yolo -m gemini-2.5-pro -p {ASK}"),
    "qwen": ("Qwen Code", f"export OPENAI_BASE_URL={URL}/v1 OPENAI_API_KEY=lab OPENAI_MODEL=lab",
             f"qwen --yolo --auth-type openai -p {ASK}"),
    "kimi": ("Kimi Code", write(".kimi-code/config.toml", KIMI) + "export KIMI_DISABLE_TELEMETRY=1", f"kimi -p {ASK}"),
    "goose": ("Goose", f"export GOOSE_PROVIDER=openai GOOSE_MODEL=lab OPENAI_HOST={URL} OPENAI_API_KEY=lab GOOSE_DISABLE_KEYRING=1 GOOSE_MODE=auto",
              f"goose run --no-session --with-builtin developer -t {ASK}"),
    "cline": ("Cline", f"export CLINE_TRUST_WORKSPACE=1\ncline auth -p openai -k lab -m lab -b {URL}/v1 >&2", f"cline -P openai -m lab {ASK}"),
    "copilot": ("Copilot CLI", f"export COPILOT_OFFLINE=true COPILOT_PROVIDER_BASE_URL={URL}/v1 COPILOT_MODEL=lab",
                f"copilot --allow-all --bash-env -p {ASK}"),
}


def installs():
    """What a person types to install the layer, by program: the commands that `reflexe doctor` prints."""
    rows = [line.split("\t") for line in (LAB.parent / "harnesses.tsv").read_text().splitlines()[1:]]
    return {program: load for _, program, load, *_ in rows if program in AGENTS and not load.startswith("reflexe ")}


def run(image, program, shell, install="", start="", server=f"model.py {AGENT_SECONDS_MAX}", ask=ASK, network="none", seconds=CONTAINER_SECONDS_MAX):
    """The version, the lines that the server in front of the agent printed, and everything the agent said."""
    _, prepare, command = AGENTS[program]
    # The image links `reflexe` to /reflexe. Behind an install alone that link is dead, so the agent finds the canary only through it.
    root = "/branch" if install and not start else "/reflexe"
    script = f"{program} --version | grep -oE '[0-9]+(\\.[0-9]+)+' | head -1\n{prepare}\n" \
             + (f"python3 {root}/lab/github.py sh -c {quote(install)} >&2 || exit 1\n" if install else "") \
             + f"python3 {root}/lab/{server} {start}{command.replace(ASK, ask)}"
    # SHLVL=1 is what a terminal gives an agent. Docker would give 0, and bash then ignores BASH_ENV when its input is a socket.
    name = f"reflexe-lab-{os.getpid()}-{program}-{shell}{'-installed' if install else ''}{'-run' if start else ''}"
    docker = ["docker", "run", "--rm", "--name", name, "--network", network, "--add-host", "codeload.github.com:127.0.0.1",
              "--memory", "2g", "--cpus", "2", "--pids-limit", "512", "--user", shell, "-e", f"SHELL=/bin/{shell}", "-e", "SHLVL=1",
              "-v", f"{LAB.parent}:{root}:ro", image, "bash", "-c", script]
    try:
        done = subprocess.run(docker, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=seconds)
    except subprocess.TimeoutExpired:
        subprocess.run(["docker", "rm", "--force", name], capture_output=True)
        return "", [], f"stopped after {seconds} seconds"
    version, *lines = done.stdout.splitlines() or [""]
    return version, [json.loads(line) for line in lines], done.stderr.strip()


def received(results, said, step=1):
    for result in results:
        if result["step"] == step:
            return json.dumps(result["text"], ensure_ascii=False) + (" (error flag)" if result["error"] else "")
    return "nothing: " + json.dumps(said[-300:], ensure_ascii=False)


def rows_of(job):
    image, program, shell = job
    version, bare, said_bare = run(image, program, shell)
    install, rows = installs().get(program), []
    for door in [("", RUN), (install, ""), (install, RUN)] if install else [("", RUN)]:
        _, layered, said_layered = run(image, program, shell, *door)
        rows.append([AGENTS[program][0], version, shell, " && ".join(filter(None, [door[0], door[1] + AGENTS[program][2]])),
                     received(bare, said_bare), received(layered, said_layered),
                     received(bare, said_bare, step=2).replace(f"/home/{shell}", "~"), received(layered, said_layered, step=3), str(date.today())])
    return rows


def name(line):
    """The agent, and how the layer was loaded when it was not by `reflexe run` alone."""
    return line[0] + ("" if line[3].startswith(RUN) else ", installed and reflexe run" if RUN in line[3] else ", installed")


def read_results():
    """The rows of lab/results.tsv, by name and shell."""
    lines = [line.split("\t") for line in RESULTS.read_text().splitlines()[1:]] if RESULTS.exists() else []
    return {(name(line), line[2]): line for line in lines}


def launch(line):
    text = line[6].replace("\\n", " ")  # The row is JSON: its line ends would stick to the name of the shell.
    found = LAUNCH.search(text)
    return found.group() if found else text


def opens(line):
    return "canary: 1 failed" in line[7]


def verdict(reference, line):
    _, version, _, _, bare, layered, *_ = line
    if bare.startswith("nothing: "):
        return f"BAD: {'no result without the layer' if version else 'does not start'}, {bare}"
    if layered.startswith("nothing: "):
        return f"BAD: no result with the layer, {layered}"
    if "[reflexe] hidden failure" not in layered or "failed with exit code 1," not in layered:
        return f"BAD: the note is lost, the model received {layered}"
    if layered.count("[reflexe] hidden failure") > 1:
        return f"BAD: {layered.count('[reflexe] hidden failure')} notes for one failure"
    if reference and opens(reference) and not opens(line):
        return f"BAD: the agent does not open the full output any more, it received {line[7]}"
    if reference and MOVES.sub("*", launch(reference)) != MOVES.sub("*", launch(line)):
        return f"warning: the launch line changed: {launch(line)}"
    return "ok"


def table(old, rows):
    """One line per agent and door, and whether one row is bad."""
    lines, bad = {}, False
    for line in rows:
        agent, version, shell = name(line), *line[1:3]
        reference = old.get((agent, shell))
        said = verdict(reference, line)
        bad = bad or said.startswith("BAD")
        lines.setdefault(agent, [agent, reference[1] if reference else "none", version or "none"]).append(f"{shell}: {said}")
    return "\n".join(" | ".join(line) for line in [["agent", "reference", "today", "verdict in each shell"], *lines.values()]), bad


def main(arguments):
    mode = arguments[0] if arguments[:1] in (["--latest"], ["--pinned"]) else None
    programs = arguments[1:] if mode else arguments
    unknown = set(programs) - set(AGENTS)
    if unknown:
        sys.exit(f"unknown: {', '.join(sorted(unknown))}. Known: {', '.join(AGENTS)}")
    # A new value each time: Docker would else keep the last versions of an older day.
    latest = ["--build-arg", f"LATEST={time.time_ns()}"] if mode == "--latest" else []
    build = ["docker", "build", "-q", "-t", "reflexe-lab", *latest, str(LAB)]
    # The number of the image, not its name: another run can move the name to other versions.
    image = subprocess.run(build, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
    jobs = [(image, program, shell) for program in programs or AGENTS for shell in ("bash", "zsh")]
    rows, old = {}, read_results()
    with ThreadPoolExecutor(AT_ONCE_MAX) as pool:
        for line in chain.from_iterable(pool.map(rows_of, jobs)):
            rows[name(line), line[2]] = line
            print("\n  ".join(line), file=sys.stderr if mode else sys.stdout, flush=True)
    if mode:
        text, bad = table(old, rows.values())
        print(text)
        sys.exit(1 if bad else 0)
    rows = {**old, **rows}  # A run of one agent keeps the rows of the others.
    order = [agent for agent, *_ in AGENTS.values()]
    lines = sorted(rows.values(), key=lambda line: (order.index(line[0]), name(line), line[2]))
    RESULTS.write_text("".join("\t".join(line) + "\n" for line in [COLUMNS, *lines]))


if __name__ == "__main__":
    main(sys.argv[1:])
