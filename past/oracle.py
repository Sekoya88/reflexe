"""Differential oracle: what did a fix change, once the noise is removed?

A run is (exit_code, output_text, effect) where effect maps a changed path to a
content hash. Runs must be made in the order before, after, after, before: the two
"before" runs then bracket the others, so a clock that moved shows up as noise.
"""
import re

SHELL_PREFIX = re.compile(r"^(?:\(eval\)|\S*\b(?:zsh|bash|sh|dash))(?::(?: line)? ?\d+)?: (?:line \d+: )?", re.M)
DURATION = re.compile(r"\b\d+(?:[.,]\d+)? ?(?:ms|us|ns|s|secs?|seconds?|m\d+(?:\.\d+)?s)\b")
TOKEN = re.compile(r"\w+|\W")
HOLE = "\0"
SANDBOX_LIKE = re.compile(r"not permitted|permission denied|resolve host|network is unreachable|read-only file system", re.I)


def clean(text):
    """Remove what says nothing about the command: shell prefix, durations, line ends."""
    text = SHELL_PREFIX.sub("sh: ", text.replace("\r\n", "\n"))
    return [line.rstrip() for line in DURATION.sub("<duration>", text).strip().split("\n")]


def learn(first, second):
    """Pattern accepted by two runs of one command, or None when they share no shape."""
    if first == second:
        return [TOKEN.findall(line) for line in first], False
    if sorted(first) == sorted(second):
        return [TOKEN.findall(line) for line in sorted(first)], True
    if len(first) != len(second):
        return None
    for shuffled in (False, True):
        pairs = zip(*(sorted(run) if shuffled else run for run in (first, second)))
        pairs = [(TOKEN.findall(one), TOKEN.findall(two)) for one, two in pairs]
        # A line whose words all moved is another line, not the same line with noise.
        if all(len(one) == len(two) and (one == two or any(a == b and a.isalnum() for a, b in zip(one, two)))
               for one, two in pairs):
            return [[a if a == b else HOLE for a, b in zip(one, two)] for one, two in pairs], shuffled
    return None


def fits(pattern, lines):
    shape, shuffled = pattern
    lines = [TOKEN.findall(line) for line in (sorted(lines) if shuffled else lines)]
    return len(shape) == len(lines) and all(
        len(want) == len(got) and all(w in (HOLE, g) for w, g in zip(want, got))
        for want, got in zip(shape, lines))


def same_effect(one, two, moving=()):
    return one.keys() == two.keys() and all(one[path] == two[path] or path in moving for path in one)


def failed(run, symptom):
    return run[0] != 0 or bool(symptom and re.search(symptom, run[1]))


def judge(before1, after1, after2, before2, symptom=None):
    """Return (verdict, reason): same, repaired, broken, changed or unstable."""
    shapes = []
    for name, one, two in (("before", before1, before2), ("after", after1, after2)):
        shape = learn(clean(one[1]), clean(two[1]))
        if one[0] != two[0] or shape is None or one[2].keys() != two[2].keys():
            return "unstable", f"two runs of the '{name}' command disagree"
        shapes.append(shape)
    moving = {path for path in before1[2] if before1[2][path] != before2[2][path]}
    was_failing, still_failing = failed(before1, symptom), failed(after1, symptom)
    if before1[0] == after1[0] and fits(shapes[0], clean(after1[1])) and same_effect(before1[2], after1[2], moving):
        noisy = moving or any(HOLE in line for line in shapes[0][0])
        return "same", "equal once learned noise is removed" if noisy else "equal"
    if was_failing and not still_failing:
        if not after1[1].strip() and not after1[2]:
            return "changed", "the failure is gone but nothing shows that the work was done"
        return "repaired", "failed twice before, succeeds twice after"
    if not was_failing:
        return "broken", "worked before, " + ("fails" if still_failing else "gives another result") + " after"
    return "changed", "still failing, in another way"


def reproduces(recorded_exit, recorded_output, replayed, symptom=None):
    """Does the replay show the recorded event? Return 'exact', 'symptom' or None."""
    if recorded_exit != replayed[0]:
        return None
    if SANDBOX_LIKE.search(replayed[1]):  # The sandbox alone could explain this output.
        return None
    was, now = clean(recorded_output), clean(replayed[1])
    if was == now:
        return "exact"
    if symptom:
        hits = [{line for line in lines if re.search(symptom, line)} for lines in (was, now)]
        if hits[0] and hits[0] == hits[1]:
            return "symptom"
    return None
