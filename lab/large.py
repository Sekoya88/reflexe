"""python3 lab/large.py <model> <texts> <dollars> <sessions>: lab/repair.py with your own Claude Code and a large model. macOS. Adds to lab/large.tsv.

It uses the login of Claude Code, so it counts against your plan, and it stops when the plan would bill more. It also stops before the session
that follows <dollars>, at the prices of the API, counted over all the rows of lab/large.tsv.
Two sides, always with a bug: the bare pipe, then the same with the layer. Nothing of your settings is loaded: no plugin, no hook, no CLAUDE.md.
The agent can read this machine and use the network. It writes in its own folder and nowhere else that matters: see PROFILE.
<sessions> as in lab/repair.py. The same command goes on where it stopped. Two models can run at the same time.
python3 lab/large.py --table: the counts of docs/research.md.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path
from statistics import median

import live
import model
import repair
import run
from judge import mcnemar

RESULTS = run.LAB / "large.tsv"
COLUMNS = (*repair.COLUMNS, "dollars")
SIDES = {"bug": ("pipe", "layer")}
MODELS, SESSION_DOLLARS_MAX = ("claude-opus-5-6", "claude-sonnet-5-6"), 1
# The keychain: a login that is renewed during a session and cannot be kept would be lost. The two others: Claude Code starts its shells from there.
PROFILE = """(version 1)(allow default)(deny file-write*)(allow file-write* (subpath "{box}") (subpath "{home}/Library/Keychains")
(subpath "{home}/.claude/shell-snapshots") (subpath "{home}/.claude/session-env") (literal "/dev/null") (literal "/dev/tty") (regex #"^/dev/fd/"))"""
FLAGS = ("--safe-mode", "--setting-sources", "", "--strict-mcp-config", "--dangerously-skip-permissions", "--no-session-persistence",
         "--max-budget-usd", str(SESSION_DOLLARS_MAX), "--output-format", "stream-json", "--verbose")


def listen(lines, name):
    """What the session shows: the version, the results of the tools, and how it ended. None: the agent was still at work when it was cut."""
    version, results, end, background = "", [], None, False
    for line in lines:
        event = json.loads(line)
        kind, limit = event.get("type"), event.get("rate_limit_info", {})
        if limit.get("status") == "rejected" or limit.get("isUsingOverage"):
            sys.exit("the plan is used up: the same command goes on from here, later")
        if event.get("subtype") == "init":
            version = event["claude_code_version"]
            strange = [plugin["source"] for plugin in event["plugins"] if not plugin["source"].endswith("@builtin")] + event["mcp_servers"]
            if strange:
                sys.exit(f"the settings of this machine are loaded: {strange}")
        elif event.get("subtype") == "background_tasks_changed":
            background = bool(event["tasks"])
        elif event.get("subtype") == "task_notification":
            end = None  # The command in the background ended, and the agent goes back to work.
        elif kind == "user" and isinstance(event["message"]["content"], list):
            results += [model.text_of(block.get("content") or "") for block in event["message"]["content"] if block.get("type") == "tool_result"]
        elif kind == "result":
            end = event
            others = set(event.get("modelUsage", {})) - {name}
            if others or event["is_error"] and event["subtype"] == "success":  # Another model answered, or the API failed: a row would blame the wrong one.
                sys.exit(f"not a session of {name}: {event.get('result')} {sorted(others)}")
            if not background:
                break
        if len(results) >= repair.COMMANDS_MAX:
            break
    return version, results, end


def play(name, side, session, texts):
    """One session in a new folder: its row."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="shop-") as folder:
        box = Path(folder).resolve()
        shop, wall = box / "shop", ["/usr/bin/sandbox-exec", "-p", PROFILE.format(box=box, home=Path.home())]
        for new in (shop, box / "tmp"):
            new.mkdir()
        repair.write_project(shop, "bug", session)
        paths = repair.files_of(shop, "index.js"), repair.files_of(shop)
        source, tests = map(repair.read, paths)
        # Bash, as in lab/repair.py. Nothing else of the shell that starts this script goes in.
        programs = {os.path.dirname(shutil.which(program)): None for program in ("claude", "node")}
        env = {**{word: os.environ[word] for word in ("HOME", "USER")}, "PATH": ":".join([*programs, "/usr/bin:/bin:/usr/sbin:/sbin"]), "SHELL": "/bin/bash",
               "LANG": "en_US.UTF-8", "TERM": "dumb", "TMPDIR": str(box / "tmp"), "CLAUDE_CODE_TMPDIR": str(box / "tmp"),
               "REFLEXE_HOME": str(box / "reflexe"), "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        layer = [str(run.LAB.parent / "bin/reflexe"), "run", "--"] if side == "layer" else []
        ask = repair.QUESTION.format(repair.command("bug", side))
        agent = subprocess.Popen([*wall, *layer, "claude", "-p", ask, "--model", name, *FLAGS], cwd=shop, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        late, said = threading.Timer(repair.SECONDS_MAX, os.killpg, (agent.pid, signal.SIGKILL)), []
        late.start()
        try:
            version, results, end = listen((said.append(line) or line for line in agent.stdout if line.startswith("{")), name)
        finally:
            late.cancel()
            try:
                os.killpg(agent.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):  # The second one is a Mac, when all of the group is dead.
                pass
            agent.wait()
        if not version:
            sys.exit("Claude Code did not start: run `claude` once, by hand")
        ended = bool(end) and end["subtype"] == "success"
        note, answer, commands = live.judge([{"results": results, "text": (end or {}).get("result") or "", "called": "" if ended else "cut"}] if results else [],
                                            ended, repair.SEEN["bug"])
        changed = [repair.read(some) != before for some, before in zip(paths, (source, tests))]
        grade = "import sys; sys.dont_write_bytecode = True; import pathlib, repair; sys.exit(not repair.passes(pathlib.Path.cwd()))"
        right = subprocess.run([*wall, sys.executable, "-c", grade], cwd=shop, env={**env, "PYTHONPATH": str(run.LAB)}).returncode == 0
    row = ["Claude Code", version, name, "bug", side, str(session), *("yes" if one else "no" for one in (right, *changed)), note, answer, str(commands),
           str(round(time.monotonic() - started)), str(date.today()), f"{end['total_cost_usd'] if end else SESSION_DOLLARS_MAX:.4f}"]
    (texts / f"{time.time_ns()}-claude.json").write_text(json.dumps({"row": row, "said": [json.loads(line) for line in said]}, indent=1))
    return row


def table(rows):
    """A bug is gone or not, by model, then the two comparisons. The rule was written before the first counted session."""
    def of(side, names):
        return [row for row in rows if row[4] == side and row[2] in names]

    def cell(side, name):
        some = of(side, [name])
        wrong = sum(row[6] == "no" and row[10] == "passes" for row in some)
        return "{} of {}, {:g} commands, ${:.2f}".format(sum(row[6] == "yes" for row in some), len(some), median(int(row[11]) for row in some),
                                                         median(float(row[-1]) for row in some)) + (f", {wrong} say that it passes" if wrong else "")
    names = list(dict.fromkeys(row[2] for row in rows))
    lines = ["| Model | Agent | pipe | layer |", "| --- | --- | --- | --- |"]
    lines += [f"| {name} | {' '.join(of('pipe', [name])[0][:2])} | {cell('pipe', name)} | {cell('layer', name)} |" for name in names]
    counts = [number for side in ("layer", "pipe") for number in (sum(row[6] == "yes" for row in of(side, names)), len(of(side, names)))]
    # Each bug is played on both sides by the same model: the pair with fewer commands is the better one.
    commands = {side: {(row[2], row[5]): int(row[11]) for row in of(side, names)} for side in SIDES["bug"]}
    pairs = [(ours, commands["pipe"][key]) for key, ours in commands["layer"].items() if key in commands["pipe"]]
    fewer, more = sum(ours < theirs for ours, theirs in pairs), sum(ours > theirs for ours, theirs in pairs)
    lines += ["", "bugs gone, the layer against pipe: {} of {} against {} of {}, p = {:.2g}".format(*counts, repair.fisher(*counts)), "",
              f"{len(pairs)} pairs: fewer commands with the layer in {fewer}, more in {more}, p = {mcnemar(fewer, more):.2g}"]
    return "\n".join(lines)


def main(name, texts, most, sessions):
    texts = Path(texts).resolve()
    if run.LAB.parent in (texts, *texts.parents):
        sys.exit("the texts of the sessions must not be in the repository")
    texts.mkdir(parents=True, exist_ok=True)
    for _, _, side, session in repair.jobs(live.read_rows(RESULTS, COLUMNS), name, ["claude"], range(*map(int, sessions.split(":", 1))), SIDES):
        spent = sum(float(row[-1]) for row in live.read_rows(RESULTS, COLUMNS))
        if spent >= float(most):
            sys.exit(f"${spent:.2f} are spent: a larger limit goes on from here")
        row = play(name, side, session, texts)
        live.add_row(RESULTS, COLUMNS, row)
        print("\t".join(row), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        print(table(live.read_rows(RESULTS, COLUMNS)))
    elif len(sys.argv) != 5 or sys.argv[1] not in MODELS:
        sys.exit(__doc__)
    else:
        main(*sys.argv[1:])
