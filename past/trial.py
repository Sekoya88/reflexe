"""The coin flip: does the note change how often an agent runs the same check again? `reflexe audit` prints the answer once it can be trusted."""
import random
import re
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import sessions

# They give the id of the session to each command, and their sessions show each edit.
AGENTS = ("Claude Code", "OpenCode", "Pi")
# Sessions per half with a hidden failure. tests/test_trial.py: enough to find a fall from 11.4 % to 6 % in 80 % of simulated trials.
SESSIONS_MIN = 430
SHUFFLES = 2000
# A shell that edits. The other ways to write a file are not seen.
EDITS = re.compile(r"\b(?:sed|perl)\b[^|;&]*? -\w*i|\bcat *>|\bapply_patch\b|\bgit (?:apply|checkout|restore|reset|stash|merge|pull)\b")


def drawn(journal):
    """For each session of the trial, oldest first: its half, and the time and kind of each failure. Older lines have no draw."""
    found = {}
    for line in journal.read_text(errors="replace").splitlines() if journal.exists() else []:
        row = line.split("\t")
        if len(row) == 6 and row[2] != "write" and row[4] in ("note", "silent"):
            found.setdefault(row[5], (row[4], []))[1].append((sessions.seconds(row[0]), row[2]))
    return found


def read(found):
    return list(sessions.read(*found, tools=sessions.SHELL_TOOLS | sessions.EDIT_TOOLS))


def outcome(calls, failures, judge):
    """How many checks failed behind a pipe, and how many of them came next in the session with nothing edited in between."""
    calls, again = sorted(calls, key=lambda call: call.time), {}
    for when, kind in failures:
        # The journal has no fraction of a second. The check that wrote the line is the last one of its kind that was started.
        for at in reversed([at for at, call in enumerate(calls) if call.time < when + 1]):
            text = next((text for one, place, text in judge(calls[at].command) if one == kind and place != "alone"), None)
            if text:
                # A sub-agent has its own file: its checks are not the next ones, but its edits count.
                then = next((later for later in range(at + 1, len(calls)) if calls[later].path == calls[at].path and judge(calls[later].command)), None)
                again[at, text] = then is not None and text in [check[2] for check in judge(calls[then].command)] and not any(
                    call.edit and not call.failed or EDITS.search(call.command) for call in calls[at + 1:then + 1])
                break
    return len(again), sum(again.values())


def halves(journal, judge):
    """Per half, the outcome of each session, oldest first. Then how many sessions are not on this machine any more."""
    trial = drawn(journal)
    if not trial:
        return {"note": [], "silent": []}, 0
    days = (time.time() - min(failures[0][0] for _, failures in trial.values())) / 86400 + 1
    found = [(agent, path) for agent, path in sessions.files(days)
             if agent == "OpenCode" or agent in AGENTS and any(name in path for name in trial)]
    calls = {name: [] for name in trial}
    with ProcessPoolExecutor() as pool:
        for call in (call for part in pool.map(read, found) for call in part):
            # A fork copies the history of its session into its own file.
            if call.session in calls and (call.agent == "OpenCode" or call.session in call.path):
                calls[call.session].append(call)
    with ThreadPoolExecutor() as pool:
        outcomes = list(pool.map(lambda name: (trial[name][0], outcome(calls[name], trial[name][1], judge)), trial))
    return {half: [one for its, one in outcomes if its == half and one[0]] for half in ("note", "silent")}, sum(not one[0] for _, one in outcomes)


def rate(half):
    failures, again = map(sum, zip(*half))
    return again / failures


def p_value(note, silent, shuffles, chance):
    """How often chance alone gives such a gap. The sessions are shuffled, not the checks: those of one session look alike."""
    both, seen, as_far = note + silent, abs(rate(note) - rate(silent)), 0
    failures, again = map(sum, zip(*both))
    for _ in range(shuffles):
        some_failures, some_again = map(sum, zip(*chance.sample(both, len(note))))
        gap = some_again / some_failures - (again - some_again) / (failures - some_failures)
        as_far += abs(gap) >= seen - 1e-12
    return (as_far + 1) / (shuffles + 1)


def interval(note, silent, shuffles, chance):
    """95 % of the gaps between two halves drawn again from these sessions."""
    gaps = sorted(rate(chance.choices(note, k=len(note))) - rate(chance.choices(silent, k=len(silent))) for _ in range(shuffles))
    return gaps[int(0.025 * shuffles)], gaps[int(0.975 * shuffles)]


def report(journal, judge):
    found, lost = halves(journal, judge)
    if not lost and not any(found.values()):
        return
    ready = min(map(len, found.values())) >= SESSIONS_MIN
    print("trial: the same check run again with nothing edited in between, after a failure that a pipe hid")
    for name, half in found.items():
        # What comes after the chosen size is left out: a verdict that moves can be waited for.
        half = found[name] = half[:SESSIONS_MIN] if ready else half
        print(f"  {name:7} {len(half):5} sessions, {sum(failures for failures, _ in half):5} hidden failures" + (f", {100 * rate(half):.1f} % run again" if ready else ""))
    print(f"Counted: {', '.join(AGENTS)}. The other agents draw nothing and keep the note. The failures of the silent half count above as not announced")
    if lost:
        print(f"{lost} sessions left out: their file or their check was not found. Claude Code deletes its files after cleanupPeriodDays, 30 by default")
    if not ready:
        print(f"not enough yet: {min(map(len, found.values()))} of about {SESSIONS_MIN} per half. The shares stay hidden until then: nobody should stop on a good day")
        return
    chance = random.Random(0)
    gap, (low, high) = rate(found["note"]) - rate(found["silent"]), interval(*found.values(), SHUFFLES, chance)
    chances = p_value(*found.values(), SHUFFLES, chance)
    print(f"difference: {100 * gap:+.1f} points, 95 % interval {100 * low:+.1f} to {100 * high:+.1f}, p = {chances:.4f}")
    print("verdict: " + ("no difference found" if chances >= 0.05 else f"{'fewer' if gap < 0 else 'more'} checks run again with the note"))
