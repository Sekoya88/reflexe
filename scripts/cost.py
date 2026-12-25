"""python3 scripts/cost.py [runs]: what the layer adds to a command, bare shell and layer in turns, medians."""
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
from test_layer import Machine  # noqa: E402

CASES = {
    "no pipe": "true",
    "a pipe, no check": "echo a | cat",
    "a healthy check in a pipe": "CODE=0 pytest | cat",
    "a failing check in a pipe": "pytest | cat",
    "a healthy check, kept": "CODE=0 pytest | tail -1",
    "a failing check, kept": "pytest | tail -1",
}


def milliseconds(machine, words, layer):
    start = time.perf_counter()
    machine.run(words, layer=layer)
    return (time.perf_counter() - start) * 1000


def main(runs):
    with tempfile.TemporaryDirectory(prefix="reflexe-cost-") as folder:
        machine = Machine(folder)
        for shell in ("zsh", "bash"):
            for name, command in CASES.items():
                bare, added = [], []
                for turn in range(runs):
                    # The first of the two changes each time: a warm cache helps both the same.
                    order = (False, True) if turn % 2 else (True, False)
                    took = {layer: milliseconds(machine, [shell, "-c", command], layer) for layer in order}
                    bare.append(took[False]), added.append(took[True] - took[False])
                print(f"{shell:5} {name:26} bare {statistics.median(bare):6.1f} ms, the layer adds {statistics.median(added):5.1f} ms")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
