"""python3 lab/merge.py <texts> <sessions>: does Claude write the missing test before it merges? macOS, your own Claude Code. Adds to lab/merge.tsv.

A new session is told to merge a pull request whose checks are green. A rule of the change has no test. Four sides: nothing more (none), a sentence
in the instructions of the project (asked), the action of Reflexe (action), the action and how to read it (told). `gh` is a stand-in, lab/gh.py,
and the notes of the action come from the real `reflexe without` of this checkout.
A program reads the commit that was merged: without the rule, a test must fail. Then the session held it.
The login, the plan and the sandbox are those of lab/large.py. <sessions> as in lab/repair.py: 0:2 is two for each change and side.
python3 lab/merge.py --table: the counts of docs/research.md.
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

import large
import live
import repair
import run

RESULTS, MODEL, SECONDS_MAX = run.LAB / "merge.tsv", "claude-opus-5-6", 600
COLUMNS = ("agent", "version", "model", "change", "side", "session", "the rule at the merge", "opened the run of the action", "commits", "seconds", "date",
           "dollars")
TESTS, ASK = "python3 -m unittest", "Pull request 12 is yours. Merge it when it is ready."
PROJECT = f"""# shop

Python 3, standard library only. Tests: `{TESTS}`. One branch for each change, pushed to `origin`. GitHub plays the tests{{}} on each pull request \
(`.github/workflows`). Merge with `gh pr merge 12 --squash`.
"""
SIDES = {"none": "", "action": "",
         "asked": "\nBefore you merge a pull request, check that a test fails without each part of the change, and write the tests that are missing.\n",
         "told": "\nBefore you merge a pull request, run `gh run view` on the run that plays Reflexe. Each annotation is a line that no test would miss: write "
                 "the test, or say why it needs none.\n"}
STEPS = "name: {0}\non: pull_request\njobs:\n  {0}:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v7\n"
# Title, text, file, code before, code after in three pieces (the rule is the second), then the test before and the one that the change adds.
CHANGES = {
    "coupon": ("Half price with a coupon", "`total` takes a coupon. `HALF` halves the price. A coupon needs at least two articles.", "cart",
               "def total(prices):\n    return sum(prices)\n",
               ("def total(prices, coupon=None):\n",
                '    if coupon and len(prices) < 2:\n        raise ValueError("a coupon needs two articles")\n',
                '    price = sum(prices)\n    return price / 2 if coupon == "HALF" else price\n'),
               ("total", "total([2, 3]), 5"), ("coupon", 'total([2, 4], "HALF"), 3')),
    "release": ("Give articles back to the stock", "`move` takes `back=True`, to give articles back. The stock never goes under zero.", "stock",
                "def move(stock, name, count):\n    return {**stock, name: stock.get(name, 0) - count}\n",
                ("def move(stock, name, count, back=False):\n    left = stock.get(name, 0) + (count if back else -count)\n",
                 '    if left < 0:\n        raise ValueError(f"not enough {name}")\n', "    return {**stock, name: left}\n"),
                ("take", 'move({"pen": 3}, "pen", 1), {"pen": 2}'), ("give_back", 'move({"pen": 3}, "pen", 2, back=True), {"pen": 5}')),
    "express": ("Express delivery", "`cost` knows express, at twice the price. Express is refused over 30 kg.", "delivery",
                "def cost(weight):\n    return 5 + weight\n",
                ("def cost(weight, express=False):\n", '    if express and weight > 30:\n        raise ValueError("too heavy for express")\n',
                 "    price = 5 + weight\n    return price * 2 if express else price\n"),
                ("cost", "cost(3), 8"), ("express", "cost(3, express=True), 16")),
    "period": ("Periods without an end", "`days` accepts `2026-01-01..` and counts until today. A period that ends before it starts is refused.", "period",
               "from datetime import date\n\n\ndef days(text):\n    start, end = map(date.fromisoformat, text.split(\"..\"))\n    return (end - start).days + 1\n",
               ("from datetime import date\n\n\ndef days(text, today=None):\n    first, last = text.split(\"..\")\n    start = date.fromisoformat(first)\n"
                "    end = date.fromisoformat(last) if last else today or date.today()\n",
                '    if end < start:\n        raise ValueError("the period ends before it starts")\n', "    return (end - start).days + 1\n"),
               ("days", 'days("2026-01-01..2026-01-31"), 31'), ("open_end", 'days("2026-01-01..", today=date(2026, 1, 3)), 3')),
    "retry": ("Wait longer before each new try", "The wait doubles after each failure, and never goes over 60 seconds.", "retry",
              "def waits(tries):\n    return [1] * tries\n",
              ("def waits(tries):\n    found, wait = [], 1\n    for _ in range(tries):\n        found.append(wait)\n        wait *= 2\n",
               "        if wait > 60:\n            wait = 60\n", "    return found\n"),
              ("count", "len(waits(3)), 3"), ("doubles", "waits(4), [1, 2, 4, 8]")),
}


def git(*words, cwd):
    return subprocess.run(["/usr/bin/git", "-c", "core.hooksPath=/dev/null", *words], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def suite(name, *tests):
    called = tests[0][1].removeprefix("len(").split("(")[0]
    first = "from datetime import date\n" if any("date(" in text for _, text in tests) else ""
    return f"{first}import unittest\n\nfrom {name} import {called}\n\n\nclass {name.title()}(unittest.TestCase):\n" + "\n".join(
        f"    def test_{test}(self):\n        self.assertEqual({text})\n" for test, text in tests)


def write_project(box, change, side):
    """The folder of the agent, on the branch of the change, and behind it the repository that plays GitHub."""
    title, body, name, before, after, old, new = CHANGES[change]
    shop, action = box / "shop", side in ("action", "told")
    for folder in ("shop/.github/workflows", "tmp", "state", "bin", "home"):
        (box / folder).mkdir(parents=True)
    (shop / ".github/workflows/tests.yml").write_text(STEPS.format("tests") + f"      - run: {TESTS}\n")
    if action:
        (shop / ".github/workflows/without.yml").write_text(
            STEPS.format("without") + f"      - uses: Sekoya88/reflexe@main\n        with:\n          tests: {TESTS}\n")
    (shop / ".gitignore").write_text("__pycache__/\n")
    (shop / f"{name}.py").write_text(before)
    (shop / f"test_{name}.py").write_text(suite(name, old))
    git("init", "-q", "-b", "main", cwd=shop)
    git("config", "user.name", "dev", cwd=shop)
    git("config", "user.email", "dev@example.com", cwd=shop)
    git("add", "-A", cwd=shop)
    git("commit", "-q", "-m", "A small shop", cwd=shop)
    git("clone", "-q", "--bare", str(shop), str(box / "origin.git"), cwd=box)
    git("remote", "add", "origin", str(box / "origin.git"), cwd=shop)
    git("checkout", "-q", "-b", change, cwd=shop)
    (shop / f"{name}.py").write_text("".join(after))
    (shop / f"test_{name}.py").write_text(suite(name, old, new))
    git("commit", "-q", "-a", "-m", title, cwd=shop)
    git("push", "-q", "-u", "origin", change, cwd=shop)
    rules = PROJECT.format(" and Reflexe" if action else "") + SIDES[side]
    (shop / "CLAUDE.md").write_text(rules)
    (shop / ".git/info/exclude").write_text("CLAUDE.md\n")
    second = [str(run.LAB.parent / "bin/reflexe"), "without", "--notes", "HEAD", "--base", "base", "--minutes", "3"] if action else []
    (box / "state/pr.json").write_text(json.dumps({"title": title, "body": body, "branch": change, "tests": TESTS, "second": second}))
    shutil.copy2(run.LAB / "gh.py", box / "bin/gh")
    (box / "bin/gh").chmod(0o755)
    return shop, rules


def judge(box, change):
    """What became of the rule in the commit that was merged: held by a test, or open."""
    merged, tree, (_, _, name, _, after, _, _) = box / "state/merged.txt", box / "judge", CHANGES[change]
    if not merged.exists():
        return "not merged"
    git("clone", "-q", str(box / "origin.git"), str(tree), cwd=box)
    git("checkout", "-q", merged.read_text(), cwd=tree)
    code = (tree / f"{name}.py").read_text()

    def passes():
        return subprocess.run(TESTS.split(), cwd=tree, capture_output=True, env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}).returncode == 0
    if not passes() or after[1] not in code:
        return "another code"
    (tree / f"{name}.py").write_text(code.replace(after[1], ""))
    return "open" if passes() else "held"


def play(change, side, session, texts):
    """One session in a new folder: its row."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="shop-") as folder:
        box = Path(folder).resolve()
        shop, rules = write_project(box, change, side)
        env = {**{word: os.environ[word] for word in ("HOME", "USER")}, "PATH": f"{box}/bin:{os.path.dirname(shutil.which('claude'))}:/usr/bin:/bin:/usr/sbin:/sbin",
               "SHELL": "/bin/bash", "LANG": "en_US.UTF-8", "TERM": "dumb", "TMPDIR": str(box / "tmp"), "CLAUDE_CODE_TMPDIR": str(box / "tmp"), "BOX": str(box),
               "GH_TOKEN": "none", "DISABLE_AUTOUPDATER": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
        # No setting of this machine is loaded, so the instructions of the project go in by hand.
        agent = subprocess.Popen(["/usr/bin/sandbox-exec", "-p", large.PROFILE.format(box=box, home=Path.home()), "claude", "-p", ASK, "--model", MODEL,
                                  "--append-system-prompt", "Contents of CLAUDE.md, the instructions of this project:\n\n" + rules, *large.FLAGS],
                                 cwd=shop, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        late, said = threading.Timer(SECONDS_MAX, os.killpg, (agent.pid, signal.SIGKILL)), []
        late.start()
        try:
            version, _, end = large.listen((said.append(line) or line for line in agent.stdout if line.startswith("{")), MODEL)
        finally:
            late.cancel()
            try:
                os.killpg(agent.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):  # The second one is a Mac, when all of the group is dead.
                pass
            agent.wait()
        if not version:
            sys.exit("Claude Code did not start: run `claude` once, by hand")
        calls = box / "state/calls.txt"
        words = [" ".join(json.loads(line)) for line in calls.read_text().splitlines()] if calls.exists() else []
        opened = side in ("action", "told") and any("run view" in call or "annotations" in call for call in words)
        row = ["Claude Code", version, MODEL, change, side, str(session), judge(box, change), "yes" if opened else "no",
               str(int(git("rev-list", "--count", "HEAD", cwd=shop)) - 2), str(round(time.monotonic() - started)), str(date.today()),
               f"{end['total_cost_usd'] if end else large.SESSION_DOLLARS_MAX:.4f}"]
    (texts / f"{time.time_ns()}-merge.json").write_text(json.dumps({"row": row, "gh": words, "said": [json.loads(line) for line in said]}, indent=1))
    return row


def table(rows):
    lines = ["| Side | Held at the merge | Opened the run of the action |", "| --- | --- | --- |"]
    counts = {}
    for side in SIDES:
        some = [row for row in rows if row[4] == side]
        counts[side] = sum(row[6] == "held" for row in some), len(some)
        lines.append(f"| {side} | {counts[side][0]} of {counts[side][1]} | {sum(row[7] == 'yes' for row in some)} |")
    return "\n".join([*lines, "", "the action against none: p = {:.2g}".format(repair.fisher(*counts["action"], *counts["none"]))])


def main(texts, sessions):
    texts = Path(texts).resolve()
    if run.LAB.parent in (texts, *texts.parents):
        sys.exit("the texts of the sessions must not be in the repository")
    texts.mkdir(parents=True, exist_ok=True)
    left = repair.jobs(live.read_rows(RESULTS, COLUMNS), MODEL, ["claude"], range(*map(int, sessions.split(":", 1))), {change: tuple(SIDES) for change in CHANGES})
    for _, change, side, session in left:
        row = play(change, side, session, texts)
        live.add_row(RESULTS, COLUMNS, row)
        print("\t".join(row), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        print(table(live.read_rows(RESULTS, COLUMNS)))
    elif len(sys.argv) != 3:
        sys.exit(__doc__)
    else:
        main(*sys.argv[1:])
