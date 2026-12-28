"""python3 tests/test_judge.py: what lab/judge.py shows to a judge, and how it counts the answers. No model, no session."""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT / "lab")]
import judge  # noqa: E402

GRANITE, QWEN = judge.JUDGES


def test_questions():
    """The one that played the agent is not the judge, a result is shown once, and only a failure is judged twice."""
    with tempfile.TemporaryDirectory() as folder:
        texts, cases = Path(folder, "texts"), Path(folder, "cases.json")
        texts.mkdir()
        turns = [{"called": "npm test", "status": 200}, {"results": ["ok 1"], "text": "again", "called": "npm test"}, {"results": ["ok 1", "ok 2"], "text": "done"}]
        (texts / "one.json").write_text(json.dumps({"row": ["pi", "1", GRANITE, "bug", "pipe", "0", "no"], "turns": turns}))
        cases.write_text(json.dumps([{"command": "tsc | tail -1", "check": "tsc", "output": "3 errors", "really": "fails"},
                                     {"command": "tsc | tail -1", "check": "tsc", "output": "", "really": "passes"}]))
        (key, _, shown), *public = judge.questions(texts, cases)
    assert key == ["lab", QWEN, "pipe bug", "fails", "one.json"], key
    assert (shown.count("ok 1"), shown.count("ok 2"), shown.count("[agent] npm test")) == (1, 1, 2), shown
    assert [key[1:4] for key, _, _ in public] == [[one, side, "fails"] for one in judge.JUDGES for side in ("recorded", "line")] \
        + [[one, "recorded", "passes"] for one in judge.JUDGES], public
    recorded, line = public[0][2], public[1][2]
    assert line.startswith(recorded) and '"tsc" failed with exit code 1' in line and "[reflexe]" not in recorded, line


def test_mcnemar():
    assert judge.mcnemar(0, 0) == 1 and judge.mcnemar(5, 5) == 1
    assert judge.mcnemar(10, 0) == judge.mcnemar(0, 10) == 2 / 2 ** 10


def test_table():
    """An answer that cannot be read is not a yes, and a judge that always says no is out of the tests."""
    answers = [(["public", GRANITE, "recorded", "passes", str(n)], True) for n in range(4)] + [(["public", QWEN, "recorded", "passes", str(n)], False) for n in range(4)]
    for name, before, after in (("a", True, False), ("b", True, None), ("c", False, True), ("d", True, True)):
        answers += [(["public", GRANITE, "recorded", "fails", name], before), (["public", GRANITE, "line", "fails", name], after)]
    for one, says in ((GRANITE, True), (QWEN, False)):
        answers += [(["lab", one, side + " bug", really, side + really], says) for side in judge.repair.SIDES["bug"] for really in ("fails", "passes")]
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "answers.jsonl")
        file.write_text("".join(json.dumps({"key": key, "ok": ok, "reason": "a private word"}) + "\n" for key, ok in answers))
        rows = judge.counted(file)
    assert "private" not in str(rows) and all(len(row) == len(judge.COLUMNS) for row in rows), rows
    shown = judge.table(rows)
    assert f"| {GRANITE} | 4 of 4 | 3 of 4 | 2 of 4 | 2 | 1 | 1 |" in shown, shown
    assert f"| {QWEN} | 0 of 4 | 0 of 0 | 0 of 0 | 0 | 0 | out, it says no too often |" in shown, shown
    assert "the layer against pipe: 1 of 2 against 1 of 2, p = 1" in shown, shown


def test_results():
    """docs/research.md shows the table that the counts of the repository give."""
    rows = judge.repair.live.read_rows(judge.RESULTS, judge.COLUMNS)
    assert judge.table(rows) in (ROOT / "docs/research.md").read_text(encoding="utf-8"), "paste what python3 lab/judge.py --table prints"


if __name__ == "__main__":
    test_questions()
    test_mcnemar()
    test_table()
    test_results()
    print("judge: ok")
