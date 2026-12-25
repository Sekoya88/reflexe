"""How many checks lost their exit code in the past Claude Code sessions of this machine. Counts only, nothing is sent.

It asks shell/check.awk, the judge of the layer: what it counts as "in a pipe" is what the layer would have watched.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

SHELL = Path(__file__).resolve().parent.parent / "shell"
RESULT_OF = re.compile(r'"tool_use_id": ?"([^"]+)"')
KINDS = {"test": "tests", "types": "type checks", "lint": "lints", "build": "builds"}
# On 1,291 public checks whose real result is known, it sees 86 % of the failures and is wrong on 3 % of the successes.
FAILED = re.compile(
    r"(?<![\d.])[1-9]\d* (?:failed|failing|failures?|errors?)\b|\berror TS\d+|\berror\[E\d+\]|could not compile"
    r"|^\s*FAIL(?:ED)?\b|^--- FAIL|BUILD FAIL(?:ED|URE)|\*\*\* \[|ELIFECYCLE|npm (?:ERR!|error)|[Bb]uild failed"
    r"|Failed to compile|FAILED \(|command not found|No module named|SyntaxError|ERR_PNPM|[Mm]issing script", re.M)


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


def any_check():
    rows = (row.split("\t") for row in (SHELL / "checks.tsv").read_text().splitlines())
    return re.compile("|".join(ere for kind, ere in rows if kind in KINDS))


def read(path):
    """Of one session: the ids of its commands, those that may hold a check, and what the checks returned."""
    ids, suspects, results, check = set(), {}, {}, any_check()
    with open(path, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            # Parsing every line costs a minute per gigabyte.
            asks = '"tool_use"' in line and '"Bash"' in line
            answers = suspects and '"tool_result"' in line and any(call in suspects for call in RESULT_OF.findall(line))
            if not asks and not answers:
                continue
            try:
                blocks = (json.loads(line).get("message") or {}).get("content")
            except (ValueError, AttributeError):
                continue  # A session that is being written ends with half a line.
            for block in blocks if isinstance(blocks, list) else []:
                if block.get("type") == "tool_use" and block.get("name") == "Bash":
                    ids.add(block["id"])
                    command = str(block["input"].get("command", ""))
                    if check.search(command):
                        suspects[block["id"]] = command
                elif block.get("type") == "tool_result" and block["tool_use_id"] in suspects:
                    text = text_of(block.get("content"))
                    noted = "[reflexe] hidden failure: " in text
                    results[block["tool_use_id"]] = (bool(block.get("is_error")), noted or bool(FAILED.search(text)), noted)
    return ids, suspects, results


def checks_in(command):
    words = ["awk", "-v", "codes=list", "-f", str(SHELL / "check.awk"), str(SHELL / "checks.tsv"), "-"]
    done = subprocess.run(words, input=command.encode() + b"\n", capture_output=True, check=True, env={**os.environ, "LC_ALL": "C"})
    return [line.split("\t") for line in done.stdout.decode().splitlines()]


def share(part, whole):
    return f"{100 * part / whole:.0f} %" if whole else "none"


def main():
    parser = argparse.ArgumentParser(prog="reflexe audit", description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=30, help="how far back to look (default 30)")
    days = parser.parse_args().days
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    oldest = time.time() - days * 86400
    sessions = [path for path in root.rglob("*.jsonl") if path.stat().st_mtime >= oldest]
    # A resumed session repeats its history in a new file: one entry per call id.
    ids, suspects, results = set(), {}, {}
    with ProcessPoolExecutor() as pool:
        for found in pool.map(read, sessions, chunksize=4):
            for whole, part in zip((ids, suspects, results), found):
                whole.update(part)
    with ThreadPoolExecutor() as pool:
        judged = zip(suspects, pool.map(checks_in, suspects.values()))
        checks = [(call, *check) for call, found in judged for check in found if check[0] in KINDS]

    count = Counter(place for _, _, place in checks)
    print(f"{len(ids)} commands in {len(sessions)} Claude Code session files of the last {days} days, {len(checks)} checks")
    if not checks:
        return
    for kind, name in KINDS.items():
        places = Counter(place for _, one, place in checks if one == kind)
        if places:
            print(f"  {name:12} {sum(places.values()):6}, in a pipe {share(places['pipe'] + places['early'], sum(places.values()))}")
    hidden = [results[call] for call, _, place in checks if place == "pipe" and call in results]
    passed = [(failure, noted) for error, failure, noted in hidden if not error]
    failures = [noted for failure, noted in passed if failure]
    print(f"{count['pipe']} checks ({share(count['pipe'], len(checks))}) sent their output through a pipe, which returns the exit code of its last command")
    print(f"{len(passed)} of them came back as a success, {len(failures)} with a failure in their text")
    if failures:
        print(f"the layer announced {sum(failures)} of these {len(failures)} failures")
    if count["early"]:
        print(f"{count['early']} more went to head, or to a reader that can leave before the end: the layer stays silent there")
    print("You need the layer." if count["pipe"] >= 0.05 * len(checks) else "Under 5 %: you do not need the layer.")


if __name__ == "__main__":
    sys.exit(main())
