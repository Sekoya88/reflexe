"""python3 tests/test_page.py: the film draws the checks that docs/research.md counts, person by person."""
import re
import shutil
import subprocess
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
NOTES = (DOCS / "research.md").read_text(encoding="utf-8")
FATES = ("kept", "tail", "grep", "head", "another reader", "another command", "||")


def noted(pattern):
    found = re.search(pattern, NOTES)
    assert found, f"docs/research.md: no line looks like {pattern}"
    return float(found[1].replace(",", ""))


def people():
    """For each person, how many checks met each fate. The film leaves out the zeros at the end."""
    rows = re.search(r"CHECKS=`([^`]+)`", (DOCS / "film/checks.js").read_text(encoding="utf-8"))[1]
    return [dict(zip(FATES, map(int, row.strip()[1:].split()))) for row in rows.split(",")]


def totals():
    return {fate: sum(person.get(fate, 0) for person in people()) for fate in FATES}


def test_checks():
    everyone, total = people(), totals()
    checks = sum(total.values())
    lost = checks - total["kept"]
    shares = [1 - person["kept"] / sum(person.values()) for person in everyone]
    for pattern, counted in (
        (r"- ([\d,]+) of these [\d,]+ checks", lost),
        (r"of these ([\d,]+) checks", checks),
        (r"([\d.]+) %, throw it away", round(100 * lost / checks, 1)),
        (r"(\d+) of the \d+ people who ran a check are hit", sum(map(bool, shares))),
        (r"of the (\d+) people who ran a check", len(everyone)),
        (r"shares per person is (\d+) %", round(100 * sum(shares) / len(shares))),
        (r"\| Kept \| ([\d,]+)", total["kept"] - noted(r"\| Printed by the agent itself \| (\d+)")),
        (r"\| Lost in a pipe \| ([\d,]+)", sum(total[fate] for fate in FATES[1:5])),
        (r"`tail` comes first \((\d+)\)", total["tail"]),
        (r"`grep` \((\d+)\)", total["grep"]),
        (r"`head` \((\d+)\)", total["head"]),
        (r"and others \((\d+)\)", total["another reader"]),
        (r"\| Lost because another command follows \| (\d+)", total["another command"]),
        (r"\| Lost by `\\\|\\\|` \| (\d+)", total["||"]),
    ):
        assert noted(pattern) == counted, f"{pattern}: {noted(pattern):g} in the notes, {counted:g} in the film"


def test_scripts():
    """A script that does not parse leaves the page without its film, and nobody is told."""
    node = shutil.which("node")
    if not node:
        print("note: node is missing, nobody parses the scripts of the page")
        return
    for script in sorted(DOCS.glob("film/*.js")):
        subprocess.run([node, "--check", str(script)], check=True)


if __name__ == "__main__":
    test_checks()
    test_scripts()
    print("page: ok")
