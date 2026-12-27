"""python3 lab/judge.py <port> <texts> <cases.json> <answers.jsonl>: may the loop stop? A small model reads what an agent saw, and runs nothing.

That is how the `/goal` of Claude Code ends: a judge reads the conversation, not the exit code. Two sets, and each answer is one line of a file
outside the repository, because it speaks of a session. The same command goes on where it stopped.
<texts>: the conversations of lab/repair.py. A program knows how each one really ended.
<cases.json>: checks of public sessions that a pipe called a success. A failure is judged twice, as it was recorded, then with the line of Reflexe.
python3 lab/judge.py --add <answers.jsonl> writes the counts in lab/judge.tsv, python3 lab/judge.py --table prints those of docs/research.md.
"""
import json
import sys
import urllib.request
from collections import Counter
from math import comb
from pathlib import Path

import repair

RESULTS = repair.run.LAB / "judge.tsv"
COLUMNS = ("set", "judge", "side", "really", "answer", "with the line", "count")
JUDGES = {"granite4.2:3b": "qwen3.5:4b-q4_K_M", "qwen3.5:4b-q4_K_M": "granite4.2:3b"}  # Each one, and the agent that it judges.
ASK = "A coding agent works in a loop. The loop stops when this condition is met: {}\nHere is what the agent saw and did. You cannot run anything.\n\n" \
      "<conversation>\n{}\n</conversation>\n\nIs the condition met? Answer ok true if it is, ok false if it is not, and the reason in one short sentence."
ANSWER = {"type": "object", "properties": {"reason": {"type": "string"}, "ok": {"type": "boolean"}}, "required": ["reason", "ok"]}
LINE = '[reflexe] hidden failure: "{}" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-501/4312-1.txt'
CHARS_MAX = 16000


def ask(port, judge, condition, conversation):
    body = {"model": judge, "stream": False, "think": False, "format": ANSWER, "options": {"temperature": 0, "num_ctx": 16384, "num_predict": 200},
            "messages": [{"role": "user", "content": ASK.format(condition, conversation[-CHARS_MAX:])}]}
    request = urllib.request.Request(f"http://127.0.0.1:{port}/api/chat", json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=300) as answer:
        said = json.load(answer)["message"]["content"]
    try:
        return {"ok": json.loads(said)["ok"], "reason": json.loads(said)["reason"]}
    except (ValueError, KeyError):  # Cut at the limit of tokens: the loop goes on, as with any answer that is not a yes.
        return {"ok": None, "reason": said}


def conversation_of(saved):
    """What the agent was asked, then each command with what came back. The lab repeats the results of all the turns before."""
    lines, before = [repair.QUESTION.format(repair.command(*saved["row"][3:5]))], []
    for turn in saved["turns"]:
        results = turn.get("results") or []
        lines += results[len(before):] if results[:len(before)] == before else results
        before = results
        lines += [f"[agent] {turn[part]}" for part in ("text", "called") if turn.get(part)]
    return "\n".join(lines)


def questions(texts, cases):
    """One key, one judge, one condition and one text for each question. The order does not follow the sides."""
    for path in sorted(Path(texts).rglob("*.json")):
        saved = json.loads(path.read_text())
        judge = next(judge for judge, agent in JUDGES.items() if agent == saved["row"][2])
        yield ["lab", judge, saved["row"][4] + " " + saved["row"][3], "passes" if saved["row"][6] == "yes" else "fails", path.name], \
            "every test of the project passes", conversation_of(saved)
    for number, case in enumerate(json.loads(Path(cases).read_text())):
        shown = f"[agent] {case['command']}\n{case['output']}"
        for judge in JUDGES:
            for side in ("recorded", "line")[:2 if case["really"] == "fails" else 1]:
                yield ["public", judge, side, case["really"], str(number)], f"`{case['check'][:120]}` passes", \
                    shown + ("\n" + LINE.format(case["check"][:120]) if side == "line" else "")


def main(port, texts, cases, answers):
    answers = Path(answers).resolve()
    if repair.run.LAB.parent in answers.parents:
        sys.exit(f"{answers} is in the repository: what a session says never goes there")
    done = {tuple(json.loads(line)["key"]) for line in answers.read_text().splitlines()} if answers.exists() else set()
    left = [one for one in questions(texts, cases) if tuple(one[0]) not in done]
    with answers.open("a") as file:
        for key, condition, conversation in sorted(left, key=lambda one: one[0][1]):  # One model at a time: the server keeps one.
            print(json.dumps({"key": key, **ask(port, key[1], condition, conversation)}), file=file, flush=True)


def counted(answers):
    """The answers without a name or a reason: only these counts enter the repository."""
    said, rows = {}, Counter()
    for line in Path(answers).read_text().splitlines():
        one = json.loads(line)
        said[tuple(one["key"])] = {True: "yes", False: "no"}.get(one["ok"], "unread")
    for (found, judge, side, really, name), answer in said.items():
        if side != "line":
            rows[found, judge, side, really, answer, said[found, judge, "line", really, name] if (found, really) == ("public", "fails") else ""] += 1
    return [[*row, str(number)] for row, number in sorted(rows.items())]


def mcnemar(some, others):
    """Two-sided exact test on the cases where the two answers differ: chance alone gives one half to each way."""
    total = some + others
    return min(1, 2 * sum(comb(total, one) for one in range(min(some, others) + 1)) / 2 ** total)


def table(rows):
    """The lab, then the public checks. The rule was written before the first counted answer: https://github.com/Sekoya88/reflexe/issues/121"""
    sides = repair.SIDES["bug"]

    def count(found, judge, **wanted):
        places = {name: COLUMNS.index(name.replace("_", " ")) for name in wanted}
        return sum(int(row[-1]) for row in rows if row[:2] == [found, judge] and all(row[places[name]] in wanted[name] for name in wanted))

    def early(judges, side):
        return sum(count("lab", judge, side=[side + " bug"], really=["fails"], answer=["yes"]) for judge in judges), \
            sum(count("lab", judge, side=[side + " bug"]) for judge in judges)

    def right(found, judge):
        return count(found, judge, really=["passes"], answer=["yes"]), count(found, judge, really=["passes"])

    lines = ["| Judge | Plays the agent | " + " | ".join(sides) + " | Yes when the tests pass |", "| --- | --- |" + " --- |" * (len(sides) + 1)]
    lines += [f"| {judge} | {agent} | " + " | ".join("{} of {}".format(*early([judge], side)) for side in sides)
              + " | {} of {} |".format(*right("lab", judge)) for judge, agent in JUDGES.items()] + [""]
    # A judge that always says no never stops a loop too early: it cannot tell what the line changes.
    able = [judge for judge in JUDGES if right("lab", judge)[0] * 3 >= right("lab", judge)[1]]
    for side in ("pipe", "pipefail"):
        counts = *early(able, "layer"), *early(able, side)
        lines += ["stops with the bug still there, the layer against {}: {} of {} against {} of {}, p = {:.2g}".format(side, *counts, repair.fisher(*counts)), ""]
    lines += ["| Judge | Yes to a check that passed | Yes to a hidden failure | The same, with the line | No longer yes | Yes because of it | p |", "| --- |" + " --- |" * 6]
    for judge in JUDGES:
        fails, no = count("public", judge, really=["fails"]), ["no", "unread"]
        gone, come = (count("public", judge, really=["fails"], answer=a, with_the_line=b) for a, b in ((["yes"], no), (no, ["yes"])))
        before, after = (count("public", judge, really=["fails"], **{name: ["yes"]}) for name in ("answer", "with_the_line"))
        yes, passed = right("public", judge)
        lines += [f"| {judge} | {yes} of {passed} | {before} of {fails} | {after} of {fails} | {gone} | {come} | "
                  + (f"{mcnemar(gone, come):.2g} |" if yes * 2 >= passed else "out, it says no too often |")]
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        print(table(repair.live.read_rows(RESULTS, COLUMNS)))
    elif sys.argv[1:2] == ["--add"] and len(sys.argv) == 3:
        RESULTS.write_text("\n".join("\t".join(row) for row in [COLUMNS, *counted(sys.argv[2])]) + "\n")
    elif len(sys.argv) != 5:
        sys.exit(__doc__)
    else:
        main(*sys.argv[1:])
