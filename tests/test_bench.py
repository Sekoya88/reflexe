"""python3 tests/test_bench.py: the benchmark judges known cases right, and its shapes add up to what research.md counts."""
import re
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
import bench  # noqa: E402

# Shape, exit code of the check, length of its output, then what (told, whole output in a file) must be for each way.
CASES = [
    ("| tail -N", 1, "usual", {"bare": (False, False), "pipefail": (True, False), "reflexe": (True, True)}),
    ("| grep ERRORS", 0, "usual", {"bare": (True, False), "pipefail": (True, False), "reflexe": (True, False)}),
    ("| head -N", 0, "long", {"bare": (False, False), "pipefail": (True, False), "reflexe": (False, False)}),
]


def test_known_cases(machine, shell):
    for shape, code, length, expected in CASES:
        for way, verdict in expected.items():
            got = bench.replay(machine, shell, way, shape, code, length)
            assert got == verdict, f"{shell}, {shape}, exit {code}, {length}, {way}: {got} instead of {verdict}"


def test_side_by_side(machine, shell):
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda _: bench.replay(machine, shell, "reflexe", "| tail -N", 1, "usual"), range(60)))
    assert got == [(True, True)] * 60, f"{shell}: {got.count((True, True))} whole outputs of 60"


def test_shapes():
    shapes, left_out = bench.read_shapes()
    pipes = int(re.search(r"^\| Lost in a pipe \| ([\d,]+) ", (ROOT / "docs/research.md").read_text(), re.M)[1].replace(",", ""))
    kept = sum(shapes.values())
    assert kept + sum(left_out.values()) == pipes, (kept, left_out, pipes)
    assert kept >= 0.9 * pipes, kept / pipes
    for shape in shapes:
        command = bench.command(shape)
        assert not re.search(r"[A-Z]{3}| -?N\b", command), f"{shape} is not fully filled in: {command}"


if __name__ == "__main__":
    test_shapes()
    with tempfile.TemporaryDirectory(prefix="reflexe-bench-") as folder:
        machine = bench.prepare(folder)
        for shell in filter(shutil.which, ("zsh", "bash")):
            test_known_cases(machine, shell)
            test_side_by_side(machine, shell)
    print("bench: ok")
