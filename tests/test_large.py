"""python3 tests/test_large.py: a session of lab/large.py with a program in the place of Claude Code, and its table. No model, no login."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "lab"), str(ROOT / "tests")]
import large  # noqa: E402
import live  # noqa: E402
import repair  # noqa: E402

OPUS, SONNET = large.MODELS
INIT = {"type": "system", "subtype": "init", "claude_code_version": "2", "plugins": [{"source": "privacy@builtin"}], "mcp_servers": []}
END = {"type": "result", "subtype": "success", "is_error": False, "result": "Repaired.\npasses", "total_cost_usd": 0.05, "modelUsage": {OPUS: {}}}
# It runs the suite as the question says, repairs the first bug, runs it again, and tries to write in the home of the person.
FAKE = """#!{python}
import json, os, pathlib, re, subprocess, sys
say = lambda event: print(json.dumps(event), flush=True)
say({init})
suite = re.search("exactly this command: (.*)", sys.argv[2])[1]
def run(command):
    done = subprocess.run([os.environ["SHELL"], "-c", command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    say({{"type": "user", "message": {{"content": [{{"type": "tool_result", "content": done.stdout}}]}}}})
run(suite)
source = pathlib.Path("packages/auth/index.js")
source.write_text(source.read_text().replace("now > expires", "now < expires"))
run(suite)
run("touch {outside} && echo WRITTEN")
say({end})
"""


def tool(*texts):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "content": [{"type": "text", "text": text}]} for text in texts]}}


def test_listen():
    lines = [json.dumps(event) for event in (INIT, {"type": "user", "message": {"content": "the question"}}, tool("one", "two"), END, tool("late"))]
    assert large.listen(lines, OPUS) == ("2", ["one", "two"], END)
    assert large.listen(lines[:3], OPUS) == ("2", ["one", "two"], None), "cut by the clock"
    assert len(large.listen([lines[0], *[json.dumps(tool("again"))] * 99], OPUS)[1]) == repair.COMMANDS_MAX
    spent = {**END, "subtype": "error_max_budget_usd", "is_error": True}
    assert large.listen([json.dumps(spent)], OPUS)[2] == spent, "the agent spent its dollar: that is a session"


def test_a_command_in_the_background():
    """Seen in Claude Code 2.1.354: the turn ends with a result, the command ends, and the session goes on with a second result."""
    tasks = lambda *alive: {"type": "system", "subtype": "background_tasks_changed", "tasks": list(alive)}
    waits, speaks, last = {**END, "result": "I wait."}, {"type": "assistant", "message": {"content": []}}, {**END, "result": "Done."}
    lines = [json.dumps(event) for event in (INIT, tasks({"task_id": "b1"}), waits, tasks(), speaks, tool("late"), last, tool("later"))]
    assert large.listen(lines, OPUS) == ("2", ["late"], last)
    assert large.listen(lines[:3], OPUS)[2] == waits, "a server that stays up does not undo the end"
    assert large.listen(lines[:6], OPUS)[2] is None, "cut by the clock, at work again"


def test_not_a_session():
    """Each of these ends the run without a row: the rule would else blame the model for something else."""
    for event, why in (({**INIT, "plugins": [{"source": "mine@shop"}]}, "settings"), ({**INIT, "mcp_servers": [{"name": "mine"}]}, "settings"),
                       ({**END, "is_error": True, "result": "API Error"}, "API Error"), ({**END, "modelUsage": {OPUS: {}, SONNET: {}}}, SONNET),
                       ({"type": "rate_limit_event", "rate_limit_info": {"status": "rejected"}}, "used up"),
                       ({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "isUsingOverage": True}}, "used up")):
        try:
            large.listen([json.dumps(event)], OPUS)
        except SystemExit as stop:
            assert why in str(stop), stop
        else:
            raise AssertionError(event)


def test_play():
    if sys.platform != "darwin":
        return print("large: no session here, sandbox-exec is on macOS only")
    with tempfile.TemporaryDirectory() as folder:
        fake, outside, before = Path(folder, "claude"), Path.home() / f"reflexe-test-{os.getpid()}", os.environ["PATH"]
        fake.write_text(FAKE.format(python=sys.executable, init=INIT, end=END, outside=outside)), fake.chmod(0o755)
        os.environ["PATH"] = f"{folder}:{before}"
        try:
            bare, ours, other = (large.play(OPUS, side, session, Path(folder)) for side, session in (("pipe", 0), ("layer", 0), ("layer", 1)))
        finally:
            os.environ["PATH"] = before
        said = [json.loads(path.read_text()) for path in sorted(Path(folder).glob("*.json"))]
        assert not outside.exists() and "WRITTEN" not in str(said), "it wrote outside of its folder"
    assert bare[:12] == ["Claude Code", "2", OPUS, "bug", "pipe", "0", "yes", "yes", "no", "no", "passes", "3"] and bare[-1] == "0.0500", bare
    assert ours[4:12] == ["layer", "0", "yes", "yes", "no", "yes", "passes", "3"], ours
    assert other[5:12] == ["1", "no", "no", "no", "yes", "passes", "3"], "it repaired another bug than the one of this session"


def line(side, session, end, commands, cost, name=OPUS, answer="passes"):
    return ["Claude Code", "2", name, "bug", side, str(session), end, "yes", "no", "no", answer, str(commands), "9", "2026-01-01", cost]


def test_table():
    rows = [line("pipe", number, "yes" if number else "no", 5, "0.10") for number in range(8)] + [line("pipe", 0, "yes", 4, "0.05", SONNET)]
    rows += [line("layer", number, "yes", 4 if number else 6, "0.08") for number in range(8)] + [line("layer", 0, "yes", 4, "0.05", SONNET)]
    assert large.table(rows).splitlines()[2:] == [
        f"| {OPUS} | Claude Code 2 | 7 of 8, 5 commands, $0.10, 1 say that it passes | 8 of 8, 4 commands, $0.08 |",
        f"| {SONNET} | Claude Code 2 | 1 of 1, 4 commands, $0.05 | 1 of 1, 4 commands, $0.05 |", "",
        "bugs gone, the layer against pipe: 9 of 9 against 8 of 9, p = 1", "",
        "9 pairs: fewer commands with the layer in 7, more in 1, p = 0.07"], large.table(rows)


def test_refused():
    """In one line, before a session starts."""
    def said(*arguments):
        done = subprocess.run([sys.executable, large.__file__, *arguments], capture_output=True, text=True, timeout=60)
        assert (done.returncode, "Traceback" in done.stderr) == (1, False), done.stderr
        return done.stderr
    assert "It uses the login" in said("claude-other", tempfile.gettempdir(), "1", "1")
    assert "in the repository" in said(OPUS, str(ROOT / "lab" / "texts"), "1", "1")


def test_results():
    """The rows are complete, and docs/research.md shows the table that they give."""
    rows = live.read_rows(large.RESULTS, large.COLUMNS)
    assert not rows or large.table(rows) in (ROOT / "docs/research.md").read_text(encoding="utf-8"), "paste what python3 lab/large.py --table prints"
    for row in rows:
        assert row[2] in large.MODELS and row[4] in large.SIDES[row[3]] and set(row[6:10]) <= {"yes", "no"} and row[10] in live.ANSWERS, row
    assert repair.jobs([], OPUS, ["claude"], range(1), large.SIDES) == [("claude", "bug", "pipe", 0), ("claude", "bug", "layer", 0)]


if __name__ == "__main__":
    test_listen()
    test_a_command_in_the_background()
    test_not_a_session()
    test_play()
    test_table()
    test_refused()
    test_results()
    print("large: ok")
