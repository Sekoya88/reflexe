"""python3 tests/test_trial.py: the comparison on simulated trials, and what it counts in invented sessions."""
import contextlib
import io
import json
import random
import sqlite3
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "past"), str(ROOT / "tests")]
import audit  # noqa: E402
import sessions  # noqa: E402
import trial  # noqa: E402
from test_cli import machine, reflexe  # noqa: E402
from test_sessions import stamp, write  # noqa: E402

PIPED, OTHER = "npm test 2>&1 | tail -5", "npx tsc --noEmit"


def half(share, size, chance):
    """Sessions as (failures, run again). Each has its own habit, so the checks of one session look alike."""
    drawn = []
    for _ in range(size):
        failures, habit = 1, chance.betavariate(4 * share, 4 * (1 - share))
        while chance.random() < 1 / 3:
            failures += 1
        drawn.append((failures, sum(chance.random() < habit for _ in range(failures))))
    return drawn


def found(job):
    """How many of these simulated trials find a difference."""
    seed, trials, size, note, silent = job
    chance = random.Random(seed)
    return sum(trial.p_value(half(note, size, chance), half(silent, size, chance), 199, chance) < 0.05 for _ in range(trials))


def test_simulated_trials():
    """The size of a trial does not change how often it is wrong, so the 2,000 without an effect are small."""
    cases = {"nothing changes": (500, 100, 0.114, 0.114), "as in the public data": (50, trial.SESSIONS_MIN, 0.029, 0.114),
             "the target": (100, trial.SESSIONS_MIN, 0.06, 0.114)}
    jobs = [(seed, *case) for case in cases.values() for seed in range(4)]
    with ProcessPoolExecutor(4) as pool:
        counts = list(pool.map(found, jobs))
    shares = {name: sum(counts[4 * at:4 * at + 4]) / (4 * case[0]) for at, (name, case) in enumerate(cases.items())}
    print("simulated trials that find a difference:", ", ".join(f"{name} {100 * share:.1f} %" for name, share in shares.items()))
    assert shares["nothing changes"] < 0.05, shares
    assert shares["as in the public data"] >= 0.8 and shares["the target"] >= 0.8, shares


def claude(home, name, calls, agent=""):
    """(seconds after the start, tool, its input, failed), as Claude Code writes them. A sub-agent has its own file."""
    lines = []
    for after, tool, words, failed in calls:
        common = {"sessionId": name, "cwd": "/s", "timestamp": stamp(3600 - after)}
        ask = {"type": "tool_use", "id": f"{name}{agent}{after}", "name": tool, "input": words}
        lines += [{**common, "message": {"content": [part]}} for part in (ask, {"type": "tool_result", "tool_use_id": ask["id"], "is_error": failed, "content": ""})]
    write(home / ".claude/projects/p" / (f"{name}/subagents/agent-{agent}.jsonl" if agent else f"{name}.jsonl"), *lines)


def shell(after, command):
    return after, "Bash", {"command": command}, False


def edit(after, failed=False, tool="Edit"):
    return after, tool, {"file_path": "/s/a.js"}, failed


# What comes after a failure at 10 seconds, what a sub-agent does, and whether the same check ran again with nothing edited.
NEXT = {
    "same": ([shell(20, PIPED)], [], 1),
    "same-without-pipe": ([shell(20, "cd . && npm test")], [], 1),
    "same-after-a-look": ([shell(15, "ls | head -3"), shell(20, PIPED)], [], 1),
    "refused-edit": ([edit(15, failed=True), shell(20, PIPED)], [], 1),
    "edited": ([edit(15), shell(20, PIPED)], [], 0),
    "written": ([edit(15, tool="Write"), shell(20, PIPED)], [], 0),
    "edited-by-sed": ([shell(20, "sed -i '' 's/a/b/' a.js && npm test | tail -1")], [], 0),
    "other-check-first": ([shell(15, OTHER), shell(20, PIPED)], [], 0),
    "other-options": ([shell(20, "npm test -- --bail | tail -5")], [], 0),
    "the-end": ([], [], 0),
    "edited-by-a-sub-agent": ([shell(20, PIPED)], [edit(15)], 0),
    "a-sub-agent-checks": ([edit(18), shell(20, PIPED)], [shell(15, PIPED)], 0),
}


def journal(home, *lines):
    path = home / ".reflexe/journal.tsv"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join("\t".join((stamp(3600 - after).replace(".000", ""), *rest)) + "\n" for after, *rest in lines))


def test_what_is_counted():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        home, lines = Path(env["HOME"]), [(1, "zsh", "test", "1 0"), (2, "zsh", "write", "1 0", "note", "edited"), (3, "zsh", "test")]
        for name, (after, helper, _) in NEXT.items():
            claude(home, name, [shell(0, "npm test"), shell(10, PIPED), *after])
            if helper:
                claude(home, name, helper, agent="a1")
            fork = (home / f".claude/projects/p/{name}.jsonl").read_text()
            write(home / f".claude/projects/p/fork-{name[::-1]}.jsonl", *map(json.loads, fork.splitlines()), {"sessionId": name, **json.loads(fork.splitlines()[0])})
            # A loop writes several lines for one command.
            lines += [(11, "zsh", "test", "1 0", "note", name)] * 2
        journal(home, *lines, (11, "zsh", "test", "1 0", "silent", "deleted"))
        with mock.patch.dict("os.environ", env):
            halves, lost = trial.halves(home / ".reflexe/journal.tsv", audit.judge)
        assert sorted(halves["note"]) == sorted((1, again) for _, _, again in NEXT.values()) and halves["silent"] == [] and lost == 1, (halves, lost)
        for name, (_, _, again) in NEXT.items():
            journal(home, (11, "zsh", "test", "1 0", "silent", name))
            with mock.patch.dict("os.environ", env):
                assert trial.halves(home / ".reflexe/journal.tsv", audit.judge) == ({"note": [], "silent": [(1, again)]}, 0), name


def test_edits_of_other_agents():
    """The names of the tools that edit, and an answer that says no."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        home, tools = Path(folder), sessions.SHELL_TOOLS | sessions.EDIT_TOOLS
        asks = [{"type": "toolCall", "id": name, "name": name, "arguments": {}} for name in ("edit", "write", "read")]
        write(home / "pi.jsonl", {"type": "session", "id": "pi", "cwd": "/p"},
              {"type": "message", "timestamp": stamp(60), "message": {"role": "assistant", "content": asks}},
              {"type": "message", "message": {"role": "toolResult", "toolCallId": "edit", "isError": True, "content": []}})
        with contextlib.closing(sqlite3.connect(home / "opencode.db")) as base:
            base.execute("create table session (id text, directory text)")
            base.execute("create table part (session_id text, time_created integer, data text)")
            base.execute("insert into session values ('oc', '/o')")
            for name, status in (("edit", "error"), ("write", "completed"), ("read", "completed")):
                base.execute("insert into part values ('oc', ?, ?)", (time.time() * 1000, json.dumps(
                    {"type": "tool", "tool": name, "callID": name, "state": {"status": status, "input": {}}})))
            base.commit()
        for agent, path in (("Pi", home / "pi.jsonl"), ("OpenCode", home / "opencode.db")):
            calls = {call.id: (call.edit, call.failed) for call in sessions.read(agent, str(path), tools=tools)}
            assert calls == {"edit": (True, True), "write": (True, False)}, (agent, calls)
            assert not list(sessions.read(agent, str(path))), "the audit and the night only read commands"


def said(note, silent, lost=0):
    with mock.patch.object(trial, "halves", return_value=({"note": note, "silent": silent}, lost)), contextlib.redirect_stdout(io.StringIO()) as text:
        trial.report(None, None)
    return text.getvalue()


def test_report():
    size, chance = trial.SESSIONS_MIN, random.Random(5)
    assert said([], []) == "", "without a trial, the audit is the one of today"
    early = said([(1, 0)] * (size + 9), [(2, 1)] * (size - 1), lost=3)
    assert f"not enough yet: {size - 1} of about {size} per half" in early and "3 sessions" in early, early
    assert not any(word in early for word in ("%", "p =", "difference", "verdict")), "nobody stops on a good day"
    better, same = half(0.029, size, chance), half(0.114, size, chance)
    text = said(better, same)
    assert "verdict: fewer checks run again with the note" in text and "p = 0.000" in text and "not enough" not in text, text
    assert "verdict: more checks run again with the note" in said(same, better)
    assert "verdict: no difference found" in said(same, same)
    assert said(better + [(1, 1)] * 200, same + [(1, 0)] * 200) == text, "what comes after the chosen size changes nothing"
    start = time.process_time()
    said(better, same)
    assert time.process_time() - start < 3, "a person waits for it. Not the clock: this machine can be busy"


def test_audit_prints_it():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        home = Path(env["HOME"])
        claude(home, "one", [shell(10, PIPED), shell(20, PIPED)])
        journal(home, (11, "zsh", "test", "1 0"))
        before = reflexe(env, "audit")
        assert before[0] == 0 and "trial" not in before[1], before
        journal(home, (11, "zsh", "test", "1 0", "silent", "one"))
        code, text = reflexe(env, "audit")
        assert code == 0 and text.startswith(before[1]) and f"not enough yet: 0 of about {trial.SESSIONS_MIN} per half" in text, text
        assert "1 sessions" in text and reflexe(env, "report")[1].startswith("1 hidden failures"), text


def test_inside_a_session():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        path = Path(env["HOME"], ".reflexe/journal.tsv")
        path.parent.mkdir()
        (path.parent / "trial").touch()
        drawn = {}
        for name in ("a", "b"):
            inside = {**env, "PI_SESSION_ID": name}
            text = reflexe(inside, "doctor")[1]
            assert text.count("works, ") == 2 and "trial on" in text, f"the layer is not broken because this session drew silent: {text}"
            assert not path.exists(), "a test of the layer does not count in the trial"
            both = "; ".join(f"{shell} -c 'reflexe canary | tail -1'" for shell in ("zsh", "bash"))
            code, text = reflexe(inside, "run", "--", "python3", "-c", f"import os; os.system({both!r})")
            rows = path.read_text().splitlines()
            path.unlink()
            drawn[name], = {tuple(line.split("\t")[4:]) for line in rows}
            assert code == 0 and len(rows) == 2, "both shells of an agent write, with the same draw"
            assert text.count("hidden failure") == (2 if drawn[name][0] == "note" else 0), (drawn, text)
        assert {half for half, _ in drawn.values()} == {"note", "silent"} and [name for _, name in drawn.values()] == ["a", "b"], drawn


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"trial: {len(tests)} of {len(tests)} pass")
