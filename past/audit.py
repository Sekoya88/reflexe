"""How many checks lost their exit code in the past sessions of the coding agents of this machine. Counts only, nothing is sent.

It asks shell/check.awk, the judge of the layer: what it counts as "in a pipe" is what the layer would have watched.
"""
import argparse
import functools
import os
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reading
import sessions
import trial

HOME = Path(os.environ.get("REFLEXE_HOME") or Path.home() / ".reflexe")
SHELL = Path(__file__).resolve().parent.parent / "shell"
NOTE = "[reflexe] hidden failure: "
# What zsh writes when it throws a command away. A command can print this too, in a log, but not at the start of a line.
GLOB = re.compile(r"^(?:\(eval\)|(?:\S*/)?zsh)(?::[\w ]*\d+)?: no matches found: ", re.M)
# `awk` knows these names, `re` does not.
CLASSES = {"[:space:]": r"\s", "[:blank:]": r" \t", "[:digit:]": "0-9", "[:alpha:]": "A-Za-z", "[:alnum:]": "A-Za-z0-9", "[:upper:]": "A-Z", "[:lower:]": "a-z"}
KINDS = {"test": "tests", "types": "type checks", "lint": "lints", "build": "builds"}


def lists():
    """The checks of the project, then those that a person added, as the layer reads them."""
    return [path for path in (SHELL / "checks.tsv", HOME / "checks.tsv") if path.is_file() and os.access(path, os.R_OK)]


def rows():
    text = re.sub(r"\[:\w+:\]", lambda name: CLASSES.get(name[0], name[0]), "\n".join(path.read_text() for path in lists()))
    return [row.split("\t")[:2] for row in text.splitlines() if "\t" in row]


@functools.lru_cache(maxsize=None)
def any_check():
    return re.compile("|".join(ere for kind, ere in rows() if kind in KINDS))


def keep(found):
    """Every command of one session file, with its text only when it may hold a check, and at least what zsh said of a glob."""
    check = any_check()
    return [call if check.search(call.command) else call._replace(command="", output=call.output and (GLOB.search(call.output) or [""])[0])
            for call in sessions.read(*found)]


def checks_in(command):
    words = ["awk", "-v", "codes=list", "-f", str(SHELL / "check.awk"), *map(str, lists()), "-"]
    done = subprocess.run(words, input=command.encode() + b"\n", capture_output=True, check=True, env={**os.environ, "LC_ALL": "C"})
    return [line.split("\t") for line in done.stdout.decode().splitlines()]


@functools.lru_cache(maxsize=None)
def judge(command):
    """The tests, type checks, lints and builds of a command: kind, place, text."""
    return [check for check in checks_in(command) if check[0] in KINDS] if any_check().search(command) else []


def share(part, whole):
    return f"{100 * part / whole:.0f} %" if whole else "none"


def report(agent, calls, files, days):
    """The verdict is per agent, because the layer is loaded per agent."""
    suspects = [call for call in calls if call.command]
    with ThreadPoolExecutor() as pool:
        judged = list(zip(suspects, pool.map(judge, [call.command for call in suspects])))
    checks = [(call, *check[:2]) for call, found in judged for check in found]
    count = Counter(place for _, _, place in checks)
    print(f"{len(calls)} commands in {files} {agent} session files of the last {days} days, {len(checks)} checks")
    if not checks:
        return
    for kind, name in KINDS.items():
        places = Counter(place for _, one, place in checks if one == kind)
        if places:
            print(f"  {name:12} {sum(places.values()):6}, in a pipe {share(places['pipe'] + places['early'], sum(places.values()))}")
    # The text of a command does not say which of its checks failed, so from here a command counts once.
    piped = [call for call, found in judged if any(check[1] == "pipe" for check in found)]
    passed = [call for call in piped if call.output is not None and not call.failed]
    failures = [call for call in passed if NOTE in call.output or reading.of(call.command, call.output) == "failed"]
    print(f"{count['pipe']} checks ({share(count['pipe'], len(checks))}) sent their output through a pipe, which returns the exit code of its last command")
    print(f"{len(passed)} of the {len(piped)} commands that hold them came back as a success, {len(failures)} with a failure in their text")
    if failures:
        print(f"the layer announced {sum(NOTE in call.output for call in failures)} of these {len(failures)} failures")
        # Only a note says that the layer was loaded in a session.
        spoke = {call.session for call in suspects if NOTE in (call.output or "")}
        silent = sum(call.session not in spoke for call in failures)
        if silent:
            print(f"{silent} of them in sessions without a single note: the layer missed them, or it was not loaded there")
    if count["early"]:
        print(f"{count['early']} more went to head, or to a reader that can leave before the end: the layer speaks there only if it keeps the output")
    print("You need the layer." if count["pipe"] >= 0.05 * len(checks) else "Under 5 %: you do not need the layer.")


def globs(calls):
    """How often zsh threw a command away, then the same count since the patch is on: did it work here?"""
    thrown = [call for call in calls if GLOB.search(call.output or "")]
    patch = HOME / "active/zsh-glob.zsh"
    if thrown:
        print(f"\nzsh threw away {len(thrown)} commands of {len(calls)}: a glob matched nothing. "
              f"{sum(not call.failed for call in thrown)} of them came back as a success")
    if patch.exists():
        since = patch.stat().st_mtime
        after = [call for call in calls if call.time > since]
        print(f"since the patch is on: {sum(call.time > since for call in thrown)} of {len(after)} commands")
    elif thrown:
        print("reflexe setup repairs it")


def main():
    parser = argparse.ArgumentParser(prog="reflexe audit", description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=30, help="how far back to look (default 30)")
    days = parser.parse_args().days
    found = sessions.files(days)
    calls, files = sessions.gather(keep, found, days), Counter(agent for agent, _ in found)
    for agent in sessions.READERS:
        if files[agent] or agent == "Claude Code":
            report(agent, [call for call in calls if call.agent == agent], files[agent], days)
    globs(calls)
    trial.report(HOME / "journal.tsv", judge)


if __name__ == "__main__":
    sys.exit(main())
