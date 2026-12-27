"""python3 scripts/charts.py [--check]: draws the pictures of the documentation, for a light and a dark page, in docs/charts/.

The numbers are read from docs/research.md, lab/results.tsv and scripts/bench.tsv. --check: fails if a picture is older than them.
"""
import csv
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTH, TEXT = 760, 26  # A phone shows the picture at half this width: 26 stays above 13 pixels.
# Clay and greys of assets/logo-*.svg. The green is not in the logo: it stays apart from the clay for a color-blind reader.
THEMES = {
    "light": {"ink": "#171513", "soft": "#57514a", "rest": "#8d867c", "line": "#d6d1c9", "loss": "#c8371e", "back": "#2e7d4f"},
    "dark": {"ink": "#f1eee9", "soft": "#b5aea4", "rest": "#8d867c", "line": "#3b3631", "loss": "#dd4a2f", "back": "#4bb077"},
}


def words(x, y, text, color="ink", more=""):
    return f'<text x="{x}" y="{y}" fill="{{{color}}}"{more}>{escape(text)}</text>'


def bar(y, left, share, color, room=400, value=""):
    """A bar for a share out of 100, flat on its baseline and round at its end, with its value."""
    length = round(share / 100 * room, 1)
    round_end = min(4, length)
    shape = f'<path fill="{{{color}}}" d="M{left} {y}h{length - round_end:.1f}q{round_end} 0 {round_end} {round_end}v{22 - 2 * round_end}q0 {round_end} -{round_end} {round_end}H{left}z"/>'
    return (shape if length else "") + words(left + length + 12, y + 20, value or (f"{share:.1f} %" if share else "0 %"))


def baseline(x, top, bottom):
    return f'<path stroke="{{line}}" stroke-width="2" d="M{x} {top}V{bottom}"/>'


def tick(x, y):
    return f'<path fill="none" stroke="{{back}}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" d="M{x - 11} {y}l8 8 15 -17"/>'


def cross(x, y):
    return f'<path stroke="{{loss}}" stroke-width="5" stroke-linecap="round" d="M{x - 9} {y - 9}l18 18m0 -18l-18 18"/>'


def picture(title, subtitle, height, marks, description):
    heading = words(0, 30, title, more=' font-size="30" font-weight="600"') + words(0, 68, subtitle, "soft")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" role="img" '
            f'font-family="system-ui,-apple-system,Segoe UI,Helvetica,Arial,sans-serif" font-size="{TEXT}"><title>{escape(title)}</title>'
            f'<desc>{escape(description)}</desc>{heading}{"".join(marks)}</svg>\n')


def find(pattern, text):
    rows = re.findall(pattern, text, re.M)
    assert rows, f"docs/research.md no longer holds {pattern}"
    return rows


def lost(research):
    rows = [(agent, float(share), checks) for agent, share, checks in find(r"^\| ([\w ]+) \| ([\d.]+) % \| ([\d,]+) \| \d+ \|$", research)]
    marks = [baseline(180, 96, 96 + 52 * len(rows))]
    for y, (agent, share, checks) in zip(range(112, 900, 52), rows):
        marks += [words(0, y + 20, agent), bar(y, 181, share, "loss", 480), words(WIDTH, y + 20, f"{checks} checks", "soft", ' text-anchor="end"')]
    return picture("Checks that lose their exit code", "Share of tests, types, lints and builds, by agent", 104 + 52 * len(rows), marks,
                   "; ".join(f"{agent}: {share} % of {checks} checks" for agent, share, checks in rows))


def told(lab):
    # Told: the note, or an exit code that is not 0. The shell of a row is the one of the account: many agents run bash anyway.
    failure = re.compile(r"\[reflexe\] hidden failure|exit(?:ed with)?(?: code:?)? [1-9]", re.I)
    agents, zsh, columns = {}, set(), [("without", "bash", 330), ("without", "zsh", 430), ("with", "bash", 590), ("with", "zsh", 690)]
    for row in csv.DictReader(lab, delimiter="\t", quoting=csv.QUOTE_NONE):
        if not row["door"].startswith("/reflexe/bin/reflexe run -- "):
            continue  # One door for all: the last row of an agent would else hide what the others say.
        if re.search(r"\bzsh -", row["launch line"]):
            zsh.add(row["agent"])
        for way in ("without", "with"):
            agents.setdefault(row["agent"], {})[way, row["shell"]] = bool(failure.search(row[f"received {way} the layer"]))
    marks = [words(380, 118, "Without", more=' text-anchor="middle"'), words(640, 118, "With Reflexe", more=' text-anchor="middle"')]
    marks += [words(x, 152, shell, "soft", ' text-anchor="middle"') for _, shell, x in columns]
    for y, (agent, seen) in zip(range(192, 1200, 42), agents.items()):
        marks += [words(0, y + 9, agent), *((tick if seen[way, shell] else cross)(x, y) for way, shell, x in columns)]
    count = {way: sum(seen[way, "bash"] and seen[way, "zsh"] for seen in agents.values()) for way in ("without", "with")}
    height, only_bash = 230 + 42 * len(agents), f"{len(agents) - len(zsh)} of the {len(agents)} run bash in both"
    marks.append(words(0, height - 14, f"Shell of the account: {only_bash}.", "soft"))
    return picture("Is the model told that the check failed?", f"{len(agents)} real agents, a fake model, one check piped into tail", height, marks,
                   f"Told with a bash account and with a zsh account: {count['without']} of {len(agents)} agents without Reflexe, "
                   f"{count['with']} of {len(agents)} with it. {only_bash}.")


def rerun(research):
    named = find(r"^\| names the file \| \d+ of \d+ \| (\d+) of (\d+) \|$", research)[0]
    unnamed = find(r"^\| does not \| \| (\d+) of (\d+) \|$", research)[0]
    without, sessions, with_layer, total = find(r'(\d+) of (\d+) answer "unknown" \| (\d+) of (\d+) answer "fails", which is true', research)[0]
    groups = [("Runs the suite again just to read the error", [("No file", *unnamed, "loss"), ("File named", *named, "loss")]),
              ("Says rightly that the suite fails", [("Without", int(sessions) - int(without), sessions, "back"), ("With", with_layer, total, "back")])]
    marks, y = [], 124
    for name, rows in groups:
        marks.append(words(0, y, name))
        for label, count, among, color in rows:
            y += 44
            marks.append(words(0, y, label, "soft"))
            for n in range(int(among)):
                full = f'fill="{{{color}}}"' if n < int(count) else 'fill="none" stroke="{rest}" stroke-width="2"'
                marks.append(f'<circle cx="{170 + 23 * n}" cy="{y - 9}" r="{8 if n < int(count) else 7}" {full}/>')
            marks.append(words(WIDTH, y, f"{count} of {among}", more=' text-anchor="end"'))
        y += 68
    return picture("What the note changes for Claude Code", "One mark is one live session, on an imposed pipe", y - 44, marks,
                   ". ".join(f"{name}: " + ", ".join(f"{label.lower()}, {count} of {among}" for label, count, among, _ in rows) for name, rows in groups))


def repaired(research):
    # What lab/repair.py --table printed. As in its rule, a pair that repairs fewer than a third of the bugs without a pipe is out of the test.
    free = [tuple(map(int, pair)) for pair in find(r"^\| \S+ \| [\w ]+ [\d.]+ \| (\d+) of (\d+)(?:,[^|\n]*)? (?:\|[^|\n]*){3}\|$", research)]
    ours, other = {}, {}
    for suite, side, *counts in find(r"^(bug|healthy), the layer against (\w+): (\d+) of (\d+) against (\d+) of (\d+), p", research):
        ours[suite], other[suite, side] = (int(counts[0]), int(counts[1])), (int(counts[2]), int(counts[3]))
    able = [pair for pair in free if 3 * pair[0] >= pair[1]]
    assert able, "no pair repairs a third of the bugs without a pipe, so nothing here can be compared"
    unhidden = tuple(map(sum, zip(*able)))
    groups = [(name, [*first, ("Bare pipe", other[suite, "pipe"]), ("pipefail", other[suite, "pipefail"]), ("Reflexe", ours[suite])])
              for name, suite, first in (("One line is wrong: it is right at the end", "bug", [("No pipe", unhidden)]),
                                         ("Nothing is wrong: it says so and touches nothing", "healthy", []))]
    marks, y = [], 124
    for name, rows in groups:
        marks += [words(0, y, name, more=' font-weight="600"'), baseline(160, y + 14, y + 14 + 38 * len(rows))]
        for n, (way, (count, among)) in enumerate(rows):
            marks += [words(0, y + 42 + 38 * n, way, "soft"),
                      bar(y + 22 + 38 * n, 161, 100 * count / among, "back" if way == "Reflexe" else "rest", 440, f"{count} of {among}")]
        y += 70 + 38 * len(rows)
    return picture("Is the bug gone at the end?", "Two small models, an imposed pipe that hides the failure", y - 48, marks,
                   ". ".join(f"{name}: " + ", ".join(f"{way}, {count} of {among}" for way, (count, among) in rows) for name, rows in groups))


def bench(table):
    cells = {(shell, row): [100 * int(n) / int(total) for n in ways] for shell, row, *ways, total in
             (line.split("\t") for line in table if not line.startswith("#"))}
    totals = {row: [a + b for a, b in zip(cells["zsh", row], cells["zsh", f"{row}_alike"])] for row in ("blamed_usual", "blamed_long")}
    groups = [("A failing check: the agent is told", cells["zsh", "told"], "back"),
              ("A failing check: its whole output is in a file", cells["zsh", "file"], "back"),
              ("A healthy check is blamed", totals["blamed_usual"], "loss"),
              ("A healthy check is blamed, output over 64 KB", totals["blamed_long"], "loss")]
    marks, y = [], 124
    for name, shares, color in groups:
        marks += [words(0, y, name, more=' font-weight="600"'), baseline(160, y + 14, y + 128)]
        for n, (way, share) in enumerate(zip(("Bare shell", "pipefail", "Reflexe"), shares)):
            marks += [words(0, y + 42 + 38 * n, way, "soft"), bar(y + 22 + 38 * n, 161, share, "rest" if color == "back" and n < 2 else color, 470)]
        y += 184
    return picture("Bare shell, pipefail, Reflexe", "zsh, share of checks in a pipe, as agents write them", y - 48, marks,
                   ". ".join(f"{name}: " + ", ".join(f"{share:.1f} %" for share in shares) for name, shares, _ in groups)
                   + f". In bash, Reflexe tells {cells['bash', 'told'][2]:.1f} %, pipefail {cells['bash', 'told'][1]:.1f} %.")


def main(check):
    research = (ROOT / "docs/research.md").read_text()
    drawn = {"lost": lost(research), "told": told((ROOT / "lab/results.tsv").read_text().splitlines()), "rerun": rerun(research),
             "repaired": repaired(research), "bench": bench((ROOT / "scripts/bench.tsv").read_text().splitlines())}
    old = []
    for name, svg in drawn.items():
        for theme, colors in THEMES.items():
            path, content = ROOT / f"docs/charts/{name}-{theme}.svg", re.sub(r"\{(\w+)\}", lambda role, colors=colors: colors[role[1]], svg)
            if not check:
                path.write_text(content)
            elif not path.is_file() or path.read_text() != content:
                old.append(path.name)
    if old:
        sys.exit(f"charts: {', '.join(old)} older than the numbers, run python3 scripts/charts.py")
    print(f"charts: {'ok' if check else 'written in docs/charts/'}")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--check"]):
        sys.exit(__doc__)
    main(bool(sys.argv[1:]))
