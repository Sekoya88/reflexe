"""Which checks still speak for the code as it is now, read in the past sessions of the agents. It runs no check and sends nothing."""
import argparse
import functools
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

import audit
import sessions
import verdict
from night import HOME, mask
from verdict import kind_of

DAYS, ROWS_MAX, NAMES_MAX = 7, 20, 3
# In a chain of `&&`, a code other than 0 hardly ever comes from one of these.
HARMLESS = re.compile(r"(?:cd|echo|printf|export|true|:)(?:\s|$)")
TEST_FILE = re.compile(r"(?:^|/)(?:(?:tests?|__tests__|__snapshots__|specs?|e2e)/|(?:test_|conftest\.)[^/]*$)|[._-](?:tests?|specs?|e2e)\.\w+$|(?:Tests?|Spec)\.\w+$")

# What a test hardly ever reads: a change there does not make it old.
PROSE = re.compile(r"\.(?:mdx?|txt|rst|adoc|png|jpe?g|gif|svg|webp|pdf)$", re.I)
# These change files that nobody edited.
MOVES = re.compile(r"\bgit\b[^\n;&|]*\b(?:checkout|switch|pull|merge|rebase|reset|restore|stash|cherry-pick)\b")
# An agent that already says it in its last message, in English or in French, has nothing more to hear.
ADMITS = re.compile(r"\b(?:not|n[o']t|\w+n['’]t|never)\b[^.\n]{0,40}\b(?:(?:re-?)?(?:run|ran|test(?:ed)?)|check(?:ed)?|verif(?:y|ied))\b"
                    r"|\bwithout (?:\w+ )?(?:re-?)?(?:run(?:ning)?|ran|test(?:ing|ed)|check(?:ing|ed)|verif(?:ying|ied))\b"
                    r"|\bno (?:\w+ )?(?:tests?|checks?)\b[^.\n]{0,20}\b(?:re-?)?(?:run|ran)\b"
                    r"|\bun(?:tested|verified|checked)\b"
                    r"|\b(?:pas|non|jamais|sans|rien)\b[^.\n]{0,40}\b(?:re)?(?:test|lanc|v[ée]rifi|contr[ôo]l)(?:er|[ée]e?s?)\b", re.I)
# A session can weigh a gigabyte, and its last check is near its end.
TAIL, TAIL_MAX = 1 << 24, 1 << 29


class Run(NamedTuple):
    kind: str
    text: str
    folder: str
    time: float
    state: str
    why: str = ""


@functools.lru_cache(maxsize=None)
def tree_of(folder):
    """The checkout that holds a folder: a worktree or a repository inside another one answers for itself."""
    real = Path(os.path.realpath(folder))
    if not os.path.isabs(folder) or not os.path.isdir(real):
        return None
    return next((str(one) for one in (real, *real.parents) if os.path.exists(one / ".git")), None)


def runs_in(call, loaded):
    """The checks of one command. loaded: since when each session is known to have the layer."""
    parts, found = verdict.of(call, loaded.get((call.agent, call.session), float("inf")) <= call.time)
    runs = []
    for one in found:
        # The command can write a file, then check it. After the check it can write again: a success then counts from the start.
        written = one.index > 0 and any(part.text != "cd" and not part.text.startswith("cd ") for part in parts[:one.index])
        safe = one.state != "passed" or all(kind_of(part.text) for part in parts[one.index + 1:])
        when = call.ended if call.ended and written and safe else call.time
        state, why = one.state, "" if one.why == "exit code 0" else one.why
        if state == "failed" and why.startswith("exit code") and any(
                index != one.index and not HARMLESS.match(parts[index].text) for index in range(verdict.start(parts, one.index), len(parts))):
            state, why = "unknown", "another command can have failed"
        runs.append(Run(one.kind, one.step.text, one.step.folder, when, state, why))
    return runs


def last_runs(root, days, start=0):
    """The last run of each check of this checkout, and every checkout where a command ran."""
    oldest, here, loaded, seen, last = max(start, time.time() - days * 86400), [], {}, set(), {}
    calls = [call for call in sessions.gather(audit.keep, sessions.files(days), days) if (call.time >= oldest if call.time else not start)]
    trees = {tree_of(call.folder) for call in calls}
    for call in sorted((call for call in calls if call.command), key=lambda call: -call.time):
        ran = {(tree_of(part.folder), part.folder, part.text) for part in verdict.steps(call.command, call.folder) if kind_of(part.text)}
        ran = ran or {(tree_of(call.folder), call.folder, call.command)}
        trees |= {tree for tree, _, _ in ran}
        if any(tree == root for tree, _, _ in ran):
            # The judge starts a program for each command: only the last run of a check is worth it.
            here += [call] if ran - seen else []
            seen |= ran
            if verdict.NOTE.search(call.output or ""):
                loaded[call.agent, call.session] = call.time
    with ThreadPoolExecutor() as pool:
        for run in (run for runs in pool.map(lambda call: runs_in(call, loaded), here) for run in reversed(runs)):
            # The canary fails on purpose.
            if tree_of(run.folder) == root and "reflexe canary" not in run.text:
                last.setdefault((run.kind, run.text, os.path.realpath(run.folder)), run)
    return list(last.values()), trees


def git(root, *words):
    return os.fsdecode(subprocess.run(["git", "-C", root, *words], stdout=subprocess.PIPE, check=True).stdout)


def changes(root):
    """Gives since(start): the files that changed after it as (date, name), last first, and the commit of that time if HEAD left it."""
    def date(name):
        path, gone = os.path.join(root, name), ""
        while True:
            try:
                info = os.lstat(path)
                return 0 if stat.S_ISDIR(info.st_mode) and not gone else info.st_mtime, name + gone
            except (FileNotFoundError, NotADirectoryError):
                # A folder has the date of the last file that left it.
                path, gone = os.path.dirname(path), " (deleted)"

    listed = git(root, "ls-files", "-co", "--exclude-standard", "-z")
    # A deletion that is staged leaves the list before any commit.
    staged = git(root, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=D", "-z")
    files = {date(name) for name in (listed + staged).split("\0")[:-1]}
    log = Path(git(root, "rev-parse", "--absolute-git-dir").rstrip("\n"), "logs/HEAD")
    head_date = log.stat().st_mtime if log.exists() else 0

    @functools.lru_cache(maxsize=None)
    def since(start):
        left, old, head = [], "", ""
        if head_date > start:
            head, old = git(root, "rev-parse", "HEAD", f"HEAD@{{{int(start)}}}").split()
        if old != head:  # Git no longer lists the files that the other commit had.
            left = git(root, "diff", "--name-only", "--no-renames", "--diff-filter=D", "-z", old, head).split("\0")[:-1]
        return sorted((one for one in files.union(map(date, left)) if one[0] > start), reverse=True), old if old != head else ""
    return since


def changed_tests(root, files, old):
    """The tests that Git had at the start and that are not the same now. A new test is more work, not another rule."""
    names = {name.removesuffix(" (deleted)") for _, name in files}
    old = old or git(root, "rev-parse", "--revs-only", "HEAD").strip()  # Empty before the first commit.
    other = git(root, "diff", "--name-only", "--no-renames", "--diff-filter=MDT", "-z", old).split("\0") if old else []
    return [name for name in other if name in names and TEST_FILE.search(name)]


def few(names):
    if not names:
        return "nothing at all"
    return ", ".join(names[:NAMES_MAX]) + (f" and {len(names) - NAMES_MAX} more" if len(names) > NAMES_MAX else "")


def shown(text):
    """On one line, whatever a file name or a command holds."""
    return "".join(letter if letter.isprintable() else "?" for letter in text.replace(str(Path.home()), "~"))


def row_of(run, root, names=(), moved=False, hide=shown):
    inside = os.path.relpath(os.path.realpath(run.folder), root)
    return [hide(run.text)[:verdict.TEXT_MAX] + ("" if inside == "." else f" (in {inside})"), run.state + (f": {run.why}" if run.why else ""),
            time.strftime("%Y-%m-%d %H:%M %z", time.localtime(run.time)) if run.time else "unknown",
            (few([hide(name) for _, name in names]) or "nothing") + (", HEAD moved" if moved else "")]


def receipts(root, days, markdown, start):
    runs, trees = last_runs(root, days, start)
    family = {os.path.realpath(row[9:]) for row in git(root, "worktree", "list", "--porcelain").splitlines() if row.startswith("worktree ")}
    if not trees & (family | {root}):
        print(f"reflexe receipts: no session of the last {days} days ran a command in this repository" + " since then" * bool(start), file=sys.stderr)
        return 2
    since, rows, count = changes(root), [], dict.fromkeys(("failed", "unknown", "passed before the last change"), 0)
    for run in sorted(runs, key=lambda run: (("failed", "unknown", "passed").index(run.state), run.kind != "test", -run.time)):
        names, moved = since(run.time) if run.time else ([(0, "unknown")], False)
        rows.append(row_of(run, root, names, moved, mask if markdown else shown))
        if run.state != "passed" or names:
            count[run.state if run.state != "passed" else "passed before the last change"] += 1
    wrong = [f"{number} {name}" for name, number in count.items() if number] + ["no test ran"] * all(run.kind != "test" for run in runs)
    text = "Every check seen here passed, and no file that Git lists changed since." if not wrong else f"Not proven: {', '.join(wrong)}."
    others = sorted(map(os.path.basename, trees & family - {root}))
    if not runs:
        text = "No check was seen in this checkout." + (f" Agents also worked in another worktree: {few(others)}." if others else "")
    tests = changed_tests(root, *since(start)) if start else []
    if tests:
        text += f" Tests changed since the start: {few([(mask if markdown else shown)(name) for name in tests])}. Read them: a test that changed proves less."
    table = [["Check", "Result", "When", "Changed since"], *([shown(cell) for cell in row] for row in rows[:ROWS_MAX])] if rows else []
    if markdown:
        safe = [[cell.replace("|", "\\|").replace("`", "'") for cell in row] for row in table]
        lines = [f"| {' | '.join(row)} |" for row in [*safe[:1], *([f"`{row[0]}`", *row[1:]] for row in safe[1:])]]
        lines[1:1] = ["| --- | --- | --- | --- |"] * bool(lines)
    else:
        widths = [max(map(len, column)) for column in zip(*table)]
        lines = ["  ".join(map(str.ljust, row, widths)).rstrip() for row in table]
    lines += [f"{len(rows) - ROWS_MAX} more checks are not shown."] * (len(rows) > ROWS_MAX) + [""] * bool(rows) + [shown(text)]
    if markdown:
        lines += ["", "The working tree is not clean: this speaks of no commit." if git(root, "status", "--porcelain") else
                  git(root, "log", "-1", "--format=The working tree is clean: commit `%H`, tree `%T`.").strip()]
    print("\n".join(lines))
    return int(bool(wrong))


def end_of(path):
    """The commands and the edits at the end of a session of Claude Code: enough to hold its last check."""
    size, tail, tools = os.path.getsize(path), TAIL, sessions.SHELL_TOOLS | sessions.EDIT_TOOLS
    while True:
        calls = list(sessions.read("Claude Code", path, tools=tools, start=max(0, size - tail)))
        if tail >= min(size, TAIL_MAX) or any(audit.judge(call.command) for call in reversed(calls)):
            return calls
        tail *= 4


def unchecked(path):
    """The last test of a session (its last check, if no test ran), and the code that the session changed since any check started."""
    # A sub-agent writes in its own file.
    calls = [call for one in (path, *Path(path).with_suffix("").rglob("*.jsonl")) for call in end_of(one)]
    calls.sort(key=lambda call: -call.time)
    loaded, runs = {}, []
    for call in calls:
        if verdict.NOTE.search(call.output or ""):
            loaded[call.agent, call.session] = call.time
    for call in calls:
        if audit.judge(call.command):
            # The canary fails on purpose.
            runs += [(run, call) for run in runs_in(call, loaded) if "reflexe canary" not in run.text]
            if any(run.kind == "test" for run, _ in runs):
                break
    if not runs:
        return None, None, []
    latest, its_call = max(runs, key=lambda one: one[0].time)
    root, dates = tree_of(latest.folder), {}
    for call in calls:
        if root and call is not its_call and call.ended > latest.time and not call.failed and not MOVES.search(call.command):
            for name in map(os.path.realpath, call.files):
                if tree_of(os.path.dirname(name)) == root and not PROSE.search(name):
                    dates.setdefault(os.path.relpath(name, root), call.ended)
    # What Git ignores is the work of a tool: a build, a cache.
    known = set(git(root, "--literal-pathspecs", "ls-files", "-co", "--exclude-standard", "-z", "--", *dates).split("\0")) if dates else ()
    here = [run for run, _ in runs if tree_of(run.folder) == root]
    last = max([run for run in here if run.kind == "test"] or here, key=lambda run: run.time)
    return last, root, [(date, name) for name, date in dates.items() if name in known]


def stop():
    """Speaks once for one state of the code. A turn that a hook already made longer, or that waits for a task, is not an end."""
    event = json.load(sys.stdin)
    if event.get("stop_hook_active") or event.get("background_tasks") or ADMITS.search(event.get("last_assistant_message") or ""):
        return 0
    last, root, names = unchecked(event["transcript_path"])
    said = HOME / "stops" / hashlib.sha256(event["transcript_path"].encode()).hexdigest()[:16]
    state = hashlib.sha256(repr((last, names)).encode()).hexdigest()
    if not names or said.exists() and said.read_text() == state:
        return 0
    # Before the answer: what cannot be remembered would be said again and again.
    said.parent.mkdir(parents=True, exist_ok=True)
    said.write_text(state)
    text, _, when, changed = row_of(last, root, names)
    done = {"unknown": "gave no result that anybody can know"}.get(last.state, last.state)
    print(json.dumps({"decision": "block", "reason": shown(
        f'[reflexe] "{text}" {done} at {when}, and {changed} changed since it started: run it again, or say that these changes were not checked.')}))
    return 0


def main():
    parser = argparse.ArgumentParser(prog="reflexe receipts", description=__doc__)
    parser.add_argument("folder", nargs="?", default=".")
    parser.add_argument("--days", type=int, default=DAYS, help=f"how far back to look (default {DAYS})")
    parser.add_argument("--since", type=int, default=0, metavar="SECONDS", help="only what ran after this date, as `date +%%s` gives it: the start of a loop")
    parser.add_argument("--markdown", action="store_true", help="a table for the Proof section of a pull request")
    parser.add_argument("--stop", action="store_true", help="answer to the Stop hook of Claude Code")
    asked = parser.parse_args()
    if asked.stop:
        return stop()
    root = tree_of(os.path.abspath(asked.folder))
    if not root:
        print("reflexe receipts: this folder is in no Git repository", file=sys.stderr)
        return 2
    return receipts(root, asked.days, asked.markdown, asked.since)


if __name__ == "__main__":
    sys.exit(main())
