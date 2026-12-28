"""python3 tests/test_docs.py: every link of the documentation leads somewhere, and what it quotes is what Reflexe says."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from test_cli import machine, reflexe  # noqa: E402
from test_page import REPOSITORY, anchors  # noqa: E402

DOCS = ROOT / "docs"
MAP, GUIDE = DOCS / "README.md", DOCS / "guide.md"


def written():
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [path for path in map(ROOT.joinpath, names.splitlines()) if path.is_file()]


def links(path):
    """Where a file leads, without what its examples hold: the file and the heading."""
    text = re.sub(r"```.*?```|`[^`\n]*`", "", path.read_text(encoding="utf-8"), flags=re.S)
    for link in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'\b(?:src|srcset|href)="([^"]+)"', text):
        url, _, anchor = link.partition("#")
        if url.startswith(f"{REPOSITORY}/blob/main/"):
            yield link, ROOT / url.partition("/blob/main/")[2], anchor
        elif not re.match(r"\w+:", url):
            yield link, (path.parent / url).resolve() if url else path, anchor


def test_links():
    for path in written():
        for link, target, anchor in links(path):
            assert target.exists() and ROOT in (target, *target.parents), f"{path.relative_to(ROOT)}: {link}: no such file"
            assert not anchor or anchor in anchors(target), f"{path.relative_to(ROOT)}: {link}: no such heading"


def test_map():
    """A file that the map forgets is a file that nobody finds."""
    known = {target for _, target, _ in links(MAP)}
    for path in [*(path for path in DOCS.rglob("*.md") if path.parent.name != "rfd"), *(ROOT / name for name in ("README.md", "CONTRIBUTING.md", "AGENTS.md", "SECURITY.md"))]:
        assert path == MAP or path in known, f"docs/README.md does not name {path.relative_to(ROOT)}"
    assert MAP in {target for _, target, _ in links(ROOT / "README.md")}, "the README does not lead to the map"


def test_guide():
    """Each command of the help and each agent of harnesses.tsv, with the line that loads the layer."""
    text = GUIDE.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        commands = re.findall(r"^  reflexe ([a-z]+)", reflexe(env, "help")[1], re.M)
        assert len(commands) > 10, commands
        for command in commands:
            assert f"reflexe {command}" in text, f"the guide says nothing of reflexe {command}"
        # The example is a real answer.
        example = re.search(r"```\n(\d+ hidden failures from (\S+) to (\S+)\n(?:  \w+ +\d+\n)+)```", text)
        kinds = [kind for kind, count in re.findall(r"^  (\w+) +(\d+)$", example[1], re.M) for _ in range(int(count))]
        days = [example[2]] * (len(kinds) - 1) + [example[3]]
        Path(env["HOME"], ".reflexe").mkdir()
        Path(env["HOME"], ".reflexe/journal.tsv").write_text("".join(f"{day}T09:00:00Z\tzsh\t{kind}\t1 0\n" for day, kind in zip(days, kinds)))
        assert sorted(reflexe(env, "report")[1].splitlines()) == sorted(example[1].splitlines()), example[1]
    for row in (ROOT / "harnesses.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        agent, _, load = row.split("\t")[:3]
        assert agent in text, f"the guide says nothing of {agent}"
        if re.match(r"(reflexe|claude|pi|opencode|npm) ", load):
            assert load.partition(",")[0] in text, f"{agent}: the guide does not say how to load the layer: {load}"


def test_line():
    """The line that the documentation quotes is the one of the layer."""
    def shape(line):
        return re.sub(r"\S+$", "<file>", re.sub(r'"[^"]+"', '"<check>"', line))

    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = {**machine(folder), "TMPDIR": folder}
        said = {shape(line) for shell in ("bash", "zsh") for line in reflexe(env, "run", "--", shell, "-c", "reflexe canary | tail -1")[1].splitlines()[1:]}
    assert len(said) == 1, said
    for path in (ROOT / "README.md", GUIDE, DOCS / "spec.md"):
        quoted = {shape(line.strip()) for line in re.findall(r"^ *\[reflexe\].*$", path.read_text(encoding="utf-8"), re.M)}
        assert quoted == said, f"{path.relative_to(ROOT)}: {quoted}, the layer says {said}"


def test_site():
    """GitHub Pages builds the site from docs/. What stops its build, or leaves a page without a link, is seen here first."""
    config = (DOCS / "_config.yml").read_text(encoding="utf-8")
    assert "\nexclude: [rfd]\n" in config, "the site serves the decision records"
    pages = {path.relative_to(DOCS).as_posix(): path.read_text(encoding="utf-8") for path in DOCS.rglob("*.md") if path.parent.name != "rfd"}
    shelf = re.findall(r"^  - \{path: ([^,]+),", config, re.M)
    assert sorted(shelf) == sorted(pages), f"docs/_config.yml: the shelf holds {shelf}"
    for name, text in pages.items():
        assert "rfd/" not in text, f"docs/{name}: the site does not serve the decision records"
        assert not re.search(r"\{\{|\{%", text), f"docs/{name}: Jekyll reads two braces as a command of its own"
    layout = (DOCS / "_layouts/default.html").read_text(encoding="utf-8")
    assert not re.search(r"<(?:link|script|img)[^>]*https?:", layout), "the layout loads a file of another site"


if __name__ == "__main__":
    test_links()
    test_map()
    test_site()
    test_guide()
    test_line()
    print("docs: ok")
