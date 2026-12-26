"""python3 scripts/bench.py [--quick]: does the agent learn that its check failed? A bare shell, `set -o pipefail`, Reflexe.

Each shape of scripts/shapes.tsv runs behind an invented check, in a real shell, and counts as often as agents write it.
With zsh and bash, the whole run writes scripts/bench.tsv, for scripts/charts.py. --quick: ten shapes, nothing written.
"""
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cost import milliseconds  # It puts tests/ on the path.
from test_layer import NOTE, Machine

HERE = Path(__file__).resolve().parent
WAYS = {"bare": "bare shell", "pipefail": "pipefail", "reflexe": "Reflexe"}
# 420 lines are 8 KB: 88 % of the public checks that kept their code print less. How many pass the 64 KB of a pipe is not known,
# the sessions cut an output at 24 KB: that case has rows of its own.
LINES = {"usual": 420, "long": 20000}  # 380 KB: a pipe holds 64, and the head of Ubuntu 26.04 reads 64 more at once.
WORDS = {"-N": "-20", "NEXT": "echo next", "CHECK": "mypy", "ERRORS": "'error'", "WORDS": "'passed'"}
ROWS = {
    "told": "a failing check, the agent is told",
    "file": "a failing check, whole output in a file",
    "blamed_usual_alike": "a healthy check blamed, as the bare shell does",
    "blamed_usual": "a healthy check blamed, by this column alone",
    "blamed_long_alike": "  over 64 KB of output, as the bare shell does",
    "blamed_long": "  over 64 KB of output, by this column alone",
}


def read_shapes():
    rows = [line.split("\t") for line in (HERE / "shapes.tsv").read_text().splitlines() if not line.startswith("#")]
    shapes = {shape: int(count) for count, shape in rows}
    return ({s: n for s, n in shapes.items() if s[0] == "|"}, {s: n for s, n in shapes.items() if s[0] != "|"})


def command(shape):
    shape = re.sub(r"(-[ABC]) N", r"\1 2", shape)
    shape = re.sub(r"(grep -\w*v\w*) WORDS", r"\1 'debug'", shape)
    return "pytest " + re.sub("|".join(WORDS), lambda word: WORDS[word[0]], shape)


def output(code, length):
    lines = [f"{'debug: cache' if n % 5 == 0 else 'passed: case'} {n:05}" for n in range(LINES[length])]
    if code:
        lines[len(lines) // 2] = "error: case 7 is wrong"
    return "\n".join([*lines, "passed: the end", ""])


def prepare(folder):
    machine = Machine(folder)
    for code in (0, 1):
        for length in LINES:
            (machine.work / f"{length}-{code}").write_text(output(code, length))
    # A test runner stopped by SIGPIPE does not end with 0. The cat of Ubuntu 26.04 does, awk nowhere.
    machine.tool("pytest", 'awk 1 "$LENGTH-$CODE" || exit\nexit "$CODE"')
    machine.tool("mypy", "cat usual-0")
    return machine


def words(shell, way, text):
    return [shell, "-c", f"set -o pipefail\n{text}" if way == "pipefail" else text]


def replay(machine, shell, way, shape, code, length):
    """Is the agent told of a failure, by the exit code or by a note, and does the note name the whole output?"""
    # A folder holds 20 copies at most: the cases that run side by side do not share theirs.
    with tempfile.TemporaryDirectory(dir=machine.folder) as copies:
        exit_code, _, errors = machine.run(words(shell, way, command(shape)), layer=way == "reflexe", CODE=str(code), LENGTH=length, TMPDIR=copies)
        note = NOTE.search(errors)
        kept = Path(note[2].decode()) if note and note[2] else None
        whole = kept is not None and kept.read_text() == output(code, length)
    return exit_code != 0 or note is not None, whole


def measure(machine, shell, shapes):
    """{row: {way: checks}}, and the shapes where pipefail tells what Reflexe does not."""
    cases = [(shape, way, code, length) for shape in shapes for way in WAYS for code, length in ((1, "usual"), (0, "usual"), (0, "long"))]
    with ThreadPoolExecutor(4) as pool:
        results = dict(zip(cases, pool.map(lambda case: replay(machine, shell, case[1], case[0], *case[2:]), cases)))
    table = {row: dict.fromkeys(WAYS, 0) for row in ROWS}
    for shape, count in shapes.items():
        for way in WAYS:
            told, whole = results[shape, way, 1, "usual"]
            table["told"][way] += count * told
            table["file"][way] += count * whole
            for length in LINES:
                already = "_alike" if results[shape, "bare", 0, length][0] else ""
                table[f"blamed_{length}{already}"][way] += count * results[shape, way, 0, length][0]
    only_pipefail = [s for s in shapes if results[s, "pipefail", 1, "usual"][0] and not results[s, "reflexe", 1, "usual"][0]]
    return table, sum(shapes[shape] for shape in only_pipefail)


def added(machine, shell, runs):
    """Median milliseconds that each way adds to the most common pipe, all three in turns."""
    machine.tool("pytest", "exec cat usual-0")
    took = {way: [] for way in WAYS}
    for turn in range(runs):
        for way in (*WAYS, *WAYS)[turn % 3:turn % 3 + 3]:
            took[way].append(milliseconds(machine, words(shell, way, command("| tail -N")), way == "reflexe"))
    return {way: statistics.median(a - b for a, b in zip(took[way], took["bare"])) for way in WAYS}


def main(quick):
    shapes, left_out = read_shapes()
    pipes = sum(shapes.values()) + sum(left_out.values())
    shapes = dict(list(shapes.items())[:10 if quick else None])
    total = sum(shapes.values())
    print(f"{len(shapes)} shapes, {total:,} of the {pipes:,} checks in a pipe ({100 * total / pipes:.0f} %). Each share is out of these {total:,}.")
    saved = [f"# Written by scripts/bench.py: shell, row, then {', '.join(WAYS)}, in checks out of the total"]
    shells = [shell for shell in ("zsh", "bash") if shutil.which(shell)]
    for shell in shells:
        with tempfile.TemporaryDirectory(prefix="reflexe-bench-") as folder:
            machine = prepare(folder)
            table, only_pipefail = measure(machine, shell, shapes)
            cost = added(machine, shell, 10 if quick else 40)
        version = subprocess.run([shell, "--version"], capture_output=True, text=True, check=True).stdout
        print(f"\n{shell + ' ' + re.search(r'[0-9.]+[0-9]', version)[0]:48}" + "".join(f"{name:>12}" for name in WAYS.values()))
        for row, name in ROWS.items():
            print(f"{name:48}" + "".join(f"{100 * checks / total:10.1f} %" for checks in table[row].values()))
            saved.append("\t".join(map(str, (shell, row, *table[row].values(), total))))
        print(f"{'median time added to a healthy check in a pipe':48}" + "".join(f"{round(value, 1) + 0:9.1f} ms" for value in cost.values()))
        print(f"pipefail tells {100 * only_pipefail / total:.1f} % that Reflexe does not.")
    print("\npipefail does better: nothing to install, no time to pay, and its exit code stops `&&` and hooks. Reflexe needs `gate` for that.")
    if not quick and len(shells) == 2:
        (HERE / "bench.tsv").write_text("\n".join(saved) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--quick"]):
        sys.exit(__doc__)
    main(bool(sys.argv[1:]))
