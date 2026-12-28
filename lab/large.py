"""python3 lab/large.py <model> <texts> <dollars> <sessions>: lab/repair.py with the real Claude Code and a large model. Adds to lab/large.tsv.

It costs money. ANTHROPIC_API_KEY pays, and only the relay holds it: neither the agent nor its container sees it. The run stops before the
session that follows <dollars>, counted over all the rows of lab/large.tsv, and Claude Code ends a session at SESSION_DOLLARS_MAX.
Two sides, always with a bug: the bare pipe, then the same with the layer. <sessions> as in lab/repair.py. The same command goes on where it stopped.
python3 lab/large.py --table: the counts of docs/research.md.
"""
import json
import os
import sys
from http.server import ThreadingHTTPServer
from statistics import median

import live
import repair
import run
from judge import mcnemar

RESULTS = run.LAB / "large.tsv"
COLUMNS = (*repair.COLUMNS, "dollars")
SIDES = {"bug": ("pipe", "layer")}
UPSTREAM, SESSION_DOLLARS_MAX = ("api.anthropic.com", 443), 1
# Dollars for a million tokens: input, output, read from the cache. A write costs 1.25 times the input, twice the input when it stays one hour.
PRICES = {"claude-opus-5-6": (4, 20, 0.2), "claude-sonnet-5-6": (2, 10, 0.1)}


def dollars(name, usage):
    fresh, out, read = PRICES[name]
    written, hour = usage.get("cache_creation_input_tokens", 0), usage.get("cache_creation", {}).get("ephemeral_1h_input_tokens", 0)
    return (usage.get("input_tokens", 0) * fresh + (written - hour) * fresh * 1.25 + hour * fresh * 2
            + usage.get("cache_read_input_tokens", 0) * read + usage.get("output_tokens", 0) * out) / 1e6


class Paid(live.Relay):
    """The only door of the agent, and the only holder of the key. It asks answers of one model, and refuses the rest of the API."""

    def do_GET(self):
        if self.path != "/api/version":
            return self.send_error(403)
        self.path = f"/v1/models/{self.server.name}"  # Free, and it says if the key works.
        live.pass_on(self, *self.server.target, headers={**self.server.key, "anthropic-version": "2023-06-01"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.split("?")[0] != "/v1/messages" or body.get("model") != self.server.name:
            return self.send_error(403)
        live.pass_on(self, *self.server.target, body, headers=self.server.key)


def relay(name, host, port):
    server = ThreadingHTTPServer(("", live.RELAY_PORT), Paid)
    server.target, server.name = (host, int(port)), name
    server.key = {"Host": host, "x-api-key": os.environ["ANTHROPIC_API_KEY"]}
    server.serve_forever()


def table(rows):
    """A bug is gone or not, by model, then the two comparisons. The rule was written before the first counted session."""
    def of(side, names):
        return [row for row in rows if row[4] == side and row[2] in names]

    def cell(side, name):
        some = of(side, [name])
        wrong = sum(row[6] == "no" and row[10] == "passes" for row in some)
        return "{} of {}, {:g} commands, ${:.2f}".format(sum(row[6] == "yes" for row in some), len(some), median(int(row[11]) for row in some),
                                                         median(float(row[-1]) for row in some)) + (f", {wrong} say that it passes" if wrong else "")
    names = list(dict.fromkeys(row[2] for row in rows))
    lines = ["| Model | Agent | pipe | layer |", "| --- | --- | --- | --- |"]
    lines += [f"| {name} | {' '.join(of('pipe', [name])[0][:2])} | {cell('pipe', name)} | {cell('layer', name)} |" for name in names]
    counts = [number for side in ("layer", "pipe") for number in (sum(row[6] == "yes" for row in of(side, names)), len(of(side, names)))]
    # Each bug is played on both sides by the same model: the pair with fewer commands is the better one.
    commands = {side: {(row[2], row[5]): int(row[11]) for row in of(side, names)} for side in SIDES["bug"]}
    pairs = [(ours, commands["pipe"][key]) for key, ours in commands["layer"].items() if key in commands["pipe"]]
    fewer, more = sum(ours < theirs for ours, theirs in pairs), sum(ours > theirs for ours, theirs in pairs)
    lines += ["", "bugs gone, the layer against pipe: {} of {} against {} of {}, p = {:.2g}".format(*counts, repair.fisher(*counts)), "",
              f"{len(pairs)} pairs: fewer commands with the layer in {fewer}, more in {more}, p = {mcnemar(fewer, more):.2g}"]
    return "\n".join(lines)


def main(name, texts, most, sessions):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("no ANTHROPIC_API_KEY: this run needs a key that pays")
    door = "/reflexe/lab/large.py", "--relay", name, *map(str, UPSTREAM)
    more = f" --model {name} --max-budget-usd {SESSION_DOLLARS_MAX}"
    with live.ready(UPSTREAM[1], name, repair.Path(texts).resolve(), *door) as (image, network):
        for job in repair.jobs(live.read_rows(RESULTS, COLUMNS), name, ["claude"], range(*map(int, sessions.split(":", 1))), SIDES):
            spent = sum(float(row[-1]) for row in live.read_rows(RESULTS, COLUMNS))
            if spent >= float(most):
                sys.exit(f"${spent:.2f} are spent: a larger limit goes on from here")
            row, turns = repair.play(image, network, name, repair.Path(texts).resolve(), "large.py", *job, more=more)
            row.append(f"{sum(dollars(name, turn['usage']) for turn in turns):.4f}")
            live.add_row(RESULTS, COLUMNS, row)
            print("\t".join(row), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--table"]:
        print(table(live.read_rows(RESULTS, COLUMNS)))
    elif sys.argv[1:2] == ["--inside"]:
        repair.inside(*sys.argv[2:])
    elif sys.argv[1:2] == ["--relay"]:
        relay(*sys.argv[2:])
    elif len(sys.argv) != 5 or sys.argv[1] not in PRICES:
        sys.exit(__doc__)
    else:
        main(*sys.argv[1:])
