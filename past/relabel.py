"""The real result of each recorded check: a pipe or a second command often hid it. One JSON line per command. It only reads, and sends nothing."""
import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import audit
import reading
import sessions
import verdict

NAMES = {"failed": "failure", "passed": "success", "unknown": "unknown"}
# The five formats share no word: the reader that finds commands is the right one.
READERS = {".jsonl": ("Claude Code", "Codex CLI", "Pi", "Gemini CLI"), ".json": ("Gemini CLI",), ".db": ("OpenCode",)}


def calls_in(path):
    return next(filter(None, (list(sessions.read(agent, str(path))) for agent in READERS.get(path.suffix, ()))), [])


def label(call, found=None):
    """One result for one command, as a data set holds one exit code for one command."""
    found = verdict.of(call)[1] if found is None else found
    for state in ("failed", "passed"):
        why = [one.why for one in found if one.state == state]
        if why and (state == "failed" or len(why) == len(found)):
            return state, why[0]
    state = "unknown" if call.output is None else reading.of(call.command, call.output, {one.kind for one in found})
    return state, f"its text shows a {NAMES[state]}" if state != "unknown" else next(one.why for one in found if one.state == state)


def recorded(call):
    return "unknown" if call.output is None else "failure" if call.failed or call.exit else "success"


def main():
    parser = argparse.ArgumentParser(prog="reflexe relabel", description=__doc__)
    parser.add_argument("path", nargs="*", type=Path, help="session files, or folders that hold some (default: the sessions of this machine)")
    parser.add_argument("--days", type=int, default=30, help="without a path, how far back to look (default 30)")
    asked = parser.parse_args()
    missing = [str(path) for path in asked.path if not path.exists()]
    if missing:
        print(f"reflexe relabel: no such file: {', '.join(missing)}", file=sys.stderr)
        return 2
    if asked.path:
        files = sorted({file for path in asked.path for file in ([path] if path.is_file() else path.rglob("*")) if file.suffix in READERS})
        calls = [call for file in files for call in calls_in(file)]
    else:
        calls = sessions.gather(audit.keep, sessions.files(asked.days), asked.days)
    check, count, seen = audit.any_check(), Counter(), set()
    with ThreadPoolExecutor() as pool:
        suspects = [call for call in calls if check.search(call.command)]
        for call, (_, found) in zip(suspects, pool.map(verdict.of, suspects)):
            if not found:
                continue
            (state, why), old = label(call, found), recorded(call)
            kept = why.startswith("exit code")
            seen.add(call.path)
            count.update([("kept", kept), ("lost", state) if not kept else (), (old, state)])
            print(json.dumps({"file": call.path, "agent": call.agent, "session": call.session, "id": call.id, "checks": [one.kind for one in found],
                              "recorded": old, "result": NAMES[state], "why": why}, ensure_ascii=False))
    lost = [count["lost", state] for state in ("failed", "passed", "unknown")]
    print(f"{sum(lost) + count['kept', True]} calls ran a check, in {len(seen)} files. {count['kept', True]} kept its exit code, "
          f"{sum(lost)} lost it: {lost[0]} failed, {lost[1]} passed, {lost[2]} cannot be told\n"
          f"recorded as a success, and failed: {count['success', 'failed']}\nrecorded as a failure, and passed: {count['failure', 'passed']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
