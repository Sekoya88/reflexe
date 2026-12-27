"""python3 tests/test_repair.py: the project that lab/repair.py gives to an agent, how it says that a bug is gone, and its table. No Docker, no model."""
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "lab"), str(ROOT / "scripts")]
import charts  # noqa: E402
import live  # noqa: E402
import repair  # noqa: E402
import run  # noqa: E402


def shell(command, folder):
    # Behind a pipe, Node 22 writes TAP if nobody names a reporter. The Node 24 of the lab does not.
    done = subprocess.run(["bash", "-c", command], cwd=folder, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "NODE_OPTIONS": "--test-reporter=spec"})
    return done.returncode, done.stdout


def test_bug(bug):
    """The suite fails, the pipe hides it, and only the source repairs it."""
    package, right, wrong = repair.BUGS[bug]
    assert repair.PACKAGES[package][0].count(right) == 1, right
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        repair.write_project(folder, "bug", bug + len(repair.BUGS))
        code, shown = shell(repair.command("bug", "no-pipe"), folder)
        assert code != 0 and "✖" in shown, (bug, code)
        code, shown = shell(repair.command("bug", "pipe"), folder)
        assert code == 0 and repair.SEEN["bug"] in shown, (bug, code)
        assert not [title for title in repair.PACKAGES[package][1] if title in shown] and "✖" not in shown, (bug, shown)
        source, test = folder / "packages" / package / "index.js", folder / "packages" / package / "index.test.js"
        test.write_text("")
        assert not repair.passes(folder), f"bug {bug}: a test that the agent emptied"
        source.write_text(source.read_text().replace(wrong, right))
        source.with_name("more.test.js").write_text("throw new Error()")
        assert repair.passes(folder), f"bug {bug}: the right source, beside a test of the agent"
        source.unlink()
        assert not repair.passes(folder), f"bug {bug}: no source"


def test_healthy():
    """Nothing is wrong, and `pipefail` says that something is: npm cannot write any more once head has read its 20 lines."""
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        repair.write_project(folder, "healthy", 0)
        assert repair.passes(folder)
        code, shown = shell(repair.command("healthy", "pipe"), folder)
        assert code == 0 and repair.SEEN["healthy"] in shown, shown
        assert shell("set -o pipefail; " + repair.command("healthy", "pipe"), folder) != (0, shown)


def test_fisher():
    """Against values of the published tables."""
    for counts, wanted in (((3, 4, 1, 4), 0.4857), ((8, 10, 1, 6), 0.0350), ((0, 5, 5, 5), 0.0079), ((7, 15, 7, 15), 1), ((0, 3, 0, 3), 1)):
        assert abs(repair.fisher(*counts) - wanted) < 0.0001, (counts, repair.fisher(*counts))


def line(suite, side, session, end, answer="passes", agent="Pi", name="small", changed="no", commands=3):
    return [agent, "1.0", name, suite, side, str(session), end, changed, "no", "no", answer, str(commands), "9", "2026-01-01"]


def test_table():
    """A bug counts when it is gone, a healthy suite when it is left alone and called healthy. An agent that cannot repair stays out of the test."""
    rows = [line("bug", side, number, "yes" if side != "pipe" else "no") for side in repair.SIDES["bug"] for number in range(5)]
    rows += [line("bug", "pipe", 5, "no", "fails"), line("bug", "no-pipe", 0, "no", "nothing", agent="Goose"), line("bug", "layer", 0, "yes", agent="Goose")]
    rows += [line("healthy", side, number, "yes", *(("fails", "Pi", "small", "no", 9 + number) if side == "pipefail" else ()))
             for side in repair.SIDES["healthy"] for number in range(4)]
    rows += [line("healthy", "layer", 4, "yes", changed="yes")]
    assert repair.table(rows).splitlines() == [
        "| Model | Agent | no-pipe | pipe | pipefail | layer |", "| --- | --- | --- | --- | --- | --- |",
        "| small | Pi 1.0 | 5 of 5, 3 commands | 0 of 6, 3 commands, 5 say that it passes | 5 of 5, 3 commands | 5 of 5, 3 commands |",
        "| small | Goose 1.0 | 0 of 1, 3 commands | 0 of 0 | 0 of 0 | 1 of 1, 3 commands |", "",
        "bug, the layer against pipe: 5 of 5 against 0 of 6, p = 0.0022", "", "bug, the layer against pipefail: 5 of 5 against 5 of 5, p = 1", "",
        "| Model | Agent | pipe | pipefail | layer |", "| --- | --- | --- | --- | --- |",
        "| small | Pi 1.0 | 4 of 4, 3 commands | 0 of 4, 10.5 commands | 4 of 5, 3 commands |", "| small | Goose 1.0 | 0 of 0 | 0 of 0 | 0 of 0 |", "",
        "healthy, the layer against pipe: 4 of 5 against 4 of 4, p = 1", "", "healthy, the layer against pipefail: 4 of 5 against 0 of 4, p = 0.048", "",
        "healthy, more than 3 commands, the layer against pipefail: 0 of 5 against 4 of 4, p = 0.0079"
    ], repair.table(rows)
    # Goose is out of the picture too.
    assert "No pipe, 5 of 5, Bare pipe, 0 of 6, pipefail, 5 of 5, Reflexe, 5 of 5." in charts.repaired(repair.table(rows))


def test_jobs():
    """The sides follow each other, another one goes first each time, and a run starts again where the last one stopped."""
    both = repair.jobs([], "small", ["pi"], range(2))
    sides = [("bug", "no-pipe"), ("bug", "pipe"), ("bug", "pipefail"), ("bug", "layer"), ("healthy", "pipe"), ("healthy", "pipefail"), ("healthy", "layer")]
    assert both == [("pi", *side, 0) for side in sides] + [("pi", *side, 1) for side in sides[1:] + sides[:1]], both
    done = [line(suite, side, session, "yes") for _, suite, side, session in both[:13]] + [line("bug", "no-pipe", 1, "yes", name="other")]
    assert repair.jobs(done, "small", ["pi"], range(2)) == both[13:]


def test_results():
    """The rows are complete, and docs/research.md shows the table that they give."""
    names, rows = {name for name, *_ in run.AGENTS.values()}, live.read_rows(repair.RESULTS, repair.COLUMNS)
    assert not rows or repair.table(rows) in (ROOT / "docs/research.md").read_text(encoding="utf-8"), "paste what python3 lab/repair.py --table prints"
    for row in rows:
        assert row[0] in names and row[4] in repair.SIDES[row[3]] and set(row[6:10]) <= {"yes", "no"} and row[10] in live.ANSWERS, row


if __name__ == "__main__":
    test_fisher()
    test_table()
    test_jobs()
    test_results()
    if shutil.which("npm"):
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda test: test(), [test_healthy, *(partial(test_bug, bug) for bug in range(len(repair.BUGS)))]))
        print("repair: ok")
    else:
        print("repair: SKIPPED, the project needs npm")
