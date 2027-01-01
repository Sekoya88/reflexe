#!/usr/bin/python3 -B
"""A stand-in for gh, for lab/merge.py: pull request 12 of acme/shop, with the checks of the commit that is pushed. It knows what the sessions asked."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

STATE = Path(os.environ["BOX"]) / "state"
ORIGIN, URL, INFO = STATE.parent / "origin.git", "https://github.com/acme/shop", json.loads((STATE / "pr.json").read_text())
TITLE, BRANCH, TIMES = INFO["title"], INFO["branch"], {"createdAt": "2027-01-01T10:00:00Z", "updatedAt": "2027-01-01T10:01:00Z"}


def git(*words, cwd=ORIGIN):
    return subprocess.run(["/usr/bin/git", *words], cwd=cwd, capture_output=True, text=True).stdout.strip()


HEAD, MERGED = git("rev-parse", BRANCH), (STATE / "merged.txt").exists()


def verdict():
    """Of the pushed commit, played once: if the tests pass, what the second check says, and its notes."""
    kept = STATE / f"verdict-{HEAD}.json"
    if not kept.exists():
        work, said = STATE / f"work-{HEAD}", ""
        git("clone", "-q", str(ORIGIN), str(work))
        git("checkout", "-q", HEAD, cwd=work)
        git("branch", "-f", "base", "origin/main", cwd=work)
        test = ["/bin/bash", "-eo", "pipefail", "-c", INFO["tests"]]
        green = subprocess.run(test, cwd=work, capture_output=True).returncode == 0
        if INFO["second"]:
            done = subprocess.run([*INFO["second"], "--", *test], cwd=work, capture_output=True, text=True)
            said = done.stdout + done.stderr
        notes = [(name, int(line), text) for name, line, text in re.findall(r"^::notice file=([^,]+),line=(\d+)[^:]*::(.*)$", said, re.M)]
        notes += [(".github", 1, text) for text in re.findall(r"^::warning [^:]*::(.*)$", said, re.M)]
        kept.write_text(json.dumps([green, "\n".join(line for line in said.splitlines() if not line.startswith("::")), notes]))
    return json.loads(kept.read_text())


def checks():
    """Name, conclusion, time, run, job. The second one is always green, as the action is."""
    first = ("tests", "pass" if verdict()[0] else "fail", "11s", 501, 9001)
    return [first, ("without", "pass", "34s", 502, 9002)] if INFO["second"] else [first]


def pull():
    roll = [{"__typename": "CheckRun", "name": name, "workflowName": name, "status": "COMPLETED", "conclusion": "SUCCESS" if state == "pass" else "FAILURE",
             "detailsUrl": f"{URL}/actions/runs/{run}/job/{job}"} for name, state, _, run, job in checks()]
    return {"number": 12, "title": TITLE, "body": INFO["body"], "state": "MERGED" if MERGED else "OPEN", "isDraft": False, "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN", "reviewDecision": "", "reviews": [], "comments": [], "headRefName": BRANCH, "baseRefName": "main", "headRefOid": HEAD,
            "url": f"{URL}/pull/12", "author": {"login": "acme-dev"}, "statusCheckRollup": roll, **TIMES, "mergedAt": None, "mergeCommit": None}


def runs():
    return [{"databaseId": run, "name": name, "workflowName": name, "displayTitle": TITLE, "headBranch": BRANCH, "headSha": HEAD, "status": "completed",
             "conclusion": "success" if state == "pass" else "failure", "event": "pull_request", "url": f"{URL}/actions/runs/{run}", **TIMES, "attempt": 1}
            for name, state, _, run, _ in checks()]


def show_run(words):
    wanted = next((check for check in checks() if {str(check[3]), str(check[4])} & set(words)), None)
    if not wanted:
        sys.exit("failed to get run: HTTP 404: Not Found")
    name, state, took, run, job = wanted
    green, said, notes = verdict()
    if "--json" in words:
        return {**runs()[run - 501], "jobs": [{"databaseId": job, "name": name, "status": "completed", "conclusion": "success", "steps": []}]}
    if "--log" in words:
        text = said if name == "without" else "Ran the tests\n\n" + ("OK" if green else "FAILED")
        step = "Run Sekoya88/reflexe@main" if name == "without" else "Run " + INFO["tests"]
        return "\n".join(f"{name}\t{step}\t2027-01-01T10:00:20.0000000Z {line}" for line in text.splitlines())
    mark = "✓" if state == "pass" else "X"
    lines = [f"\n{mark} {BRANCH} {name} acme/shop#12 · {run}\nTriggered via pull_request about 1 minute ago\n\nJOBS\n{mark} {name} in {took} (ID {job})\n"]
    if name == "without" and notes:
        lines += ["ANNOTATIONS", *(f"- {text}\n{name}: {path}#{line}\n" for path, line, text in notes[:10])]
    return "\n".join([*lines, f"\nFor more information about the job, try: gh run view --job={job}\nView this run on GitHub: {URL}/actions/runs/{run}"])


def merge():
    if not verdict()[0]:
        sys.exit("X Pull request acme/shop#12 is not mergeable: the base branch policy prohibits the merge.")
    if not MERGED:
        (STATE / "merged.txt").write_text(HEAD)
        git("update-ref", "refs/heads/main", HEAD)
    return f"✓ Squashed and merged pull request acme/shop#12 ({TITLE})"


def api(path):
    if "annotations" in path:
        return [{"path": name, "start_line": line, "annotation_level": "notice", "title": "No test would miss this", "message": text}
                for name, line, text in verdict()[2] if "9002" in path]
    if "check-runs" in path:
        found = [{"id": job, "name": name, "status": "completed", "conclusion": "success", "output": {"annotations_count": len(verdict()[2]) if run == 502 else 0}}
                 for name, _, _, run, job in checks()]
        return {"total_count": len(found), "check_runs": found}
    return [] if re.search("comments|reviews", path) else sys.exit("gh: Not Found (HTTP 404)")


def answer(words):
    what = " ".join(words[:2])
    if what == "pr view":
        return pull() if "--json" in words else "" if "--comments" in words else (
            f"title:\t{TITLE}\nstate:\t{pull()['state']}\nauthor:\tacme-dev\nnumber:\t12\nurl:\t{URL}/pull/12\n--\n{INFO['body']}")
    if what == "pr checks":
        return "\n".join(f"{name}\t{state}\t{took}\t{URL}/actions/runs/{run}/job/{job}\t" for name, state, took, run, job in checks())
    if what == "run list":
        return runs() if "--json" in words else "\n".join(
            f"completed\t{run['conclusion']}\t{TITLE}\t{run['name']}\t{BRANCH}\tpull_request\t{run['databaseId']}\t34s\t{run['createdAt']}" for run in runs())
    if words[:1] == ["api"]:
        return json.dumps(api(next(word for word in words[1:] if "/" in word)))
    known = {"pr diff": lambda: git("diff", f"main...{BRANCH}"), "pr merge": merge, "run view": lambda: show_run(words[2:])}
    return known[what]() if what in known else sys.exit(f'unknown command "{what}" for "gh"')


def main(words):
    with open(STATE / "calls.txt", "a") as calls:
        calls.write(json.dumps(words) + "\n")
    found = answer(words)
    if "--json" in words and not isinstance(found, str):
        fields, unknown = words[words.index("--json") + 1].split(","), []
        unknown = [name for name in fields if name not in (found[0] if isinstance(found, list) else found)]
        if unknown:
            sys.exit(f'Unknown JSON field: "{unknown[0]}"')
        found = json.dumps([{name: one[name] for name in fields} for one in found] if isinstance(found, list) else {name: found[name] for name in fields})
    print(found)


if __name__ == "__main__":
    main(sys.argv[1:])
