"""python3 tests/test_page.py: the page and its film say what docs/research.md counts, and load nothing from another site."""
import csv
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REPOSITORY = "https://github.com/Sekoya88/reflexe"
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


class Page(HTMLParser):
    """What a visitor reads, what the browser asks for, and where the links go."""

    def __init__(self):
        super().__init__()
        self.tag, self.words, self.asked, self.links, self.ids = "", [], [], [], set()
        self.feed((DOCS / "index.html").read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        given = dict(attrs)
        self.tag = tag
        self.ids.add(given.get("id"))
        self.words.append(given.get("content", ""))
        self.asked += [given[name] for name in ("src", "href") if name in given and tag != "a" and not given[name].startswith("#")]
        self.links += [given["href"]] if tag == "a" else []

    def handle_endtag(self, tag):
        self.tag = ""

    def handle_data(self, data):
        if self.tag not in ("script", "style"):
            self.words.append(data)


def numbers(text):
    return set(re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*(?: %)?", " ".join(text.split())))


def anchors(path):
    """The names that GitHub gives to the headings of a file."""
    titles = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}


def source(url):
    """The file behind an address of the site: GitHub Pages makes a page of each .md, and docs/ is the map."""
    page = DOCS / ("README.md" if url == "docs/" else url or "index.html")
    return page if page.is_file() else page.with_suffix(".md")


def test_alone(page):
    style = (DOCS / "film/page.css").read_text(encoding="utf-8")
    for path in page.asked + [f"film/{name}" for name in re.findall(r"url\(([^)]+)\)", style)]:
        assert (DOCS / path).is_file(), f"{path}: not a file of docs/"
    for script in DOCS.glob("film/*.js"):
        assert "http" not in script.read_text(encoding="utf-8"), f"{script.name} names another site"


def test_links(page):
    for link in page.links:
        url, _, anchor = link.partition("#")
        if url.startswith(REPOSITORY):
            path = ROOT / (url[len(REPOSITORY):].partition("/blob/main/")[2] or "README.md")
        else:
            path = source(url)
        assert path.is_file(), f"{link}: no such file"
        assert not anchor or anchor in (anchors(path) if path.suffix == ".md" else page.ids), f"{link}: no such heading"


def test_numbers(page):
    known = numbers(" ".join((ROOT / name).read_text(encoding="utf-8") for name in ("README.md", "docs/numbers.md", "docs/research.md", "docs/spec.md")))
    unknown = numbers(" ".join(page.words)) - known
    assert not unknown, f"no source for {sorted(unknown)}"


def test_counts_of_the_film():
    """The film builds its piles from these two tables: who took the exit code, then the sessions where the bug is gone."""
    page = (DOCS / "index.html").read_text(encoding="utf-8")
    shown = [list(map(int, re.findall(r"<tr><td>(\d+)</td>", table))) for table in re.findall(r'<table class="readers">(.*?)</table>', page, re.S)]
    with (ROOT / "lab/repair.tsv").open(encoding="utf-8") as file:
        gone = [row["side"] for row in csv.DictReader(file, delimiter="\t") if row["suite"] == "bug" and row["passes at the end"] == "yes"]
    assert shown == [list(totals().values())[1:], [gone.count(side) for side in ("no-pipe", "pipe", "pipefail", "layer")]], shown
    towers = re.findall(r"<td>\d+</td><td>(.*?)</td>", page)[-4:]
    assert "nothing" in towers[0] and "pipefail" in towers[2] and "Reflexe" in towers[3], towers


def test_scenes():
    """The stack on the left is built from these: a scene without an address or a name leaves a plate that leads nowhere."""
    scenes = re.findall(r'<section class="beat[^>]*>', (DOCS / "index.html").read_text(encoding="utf-8"))
    names = [re.search(r' id="(\w+)" data-name="[^"]+"', scene) for scene in scenes]
    assert scenes and all(names), scenes
    assert len({name[1] for name in names}) == len(scenes), "two scenes have the same address"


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
    test_alone(Page())
    test_links(Page())
    test_numbers(Page())
    test_counts_of_the_film()
    test_scenes()
    test_checks()
    test_scripts()
    print("page: ok")
