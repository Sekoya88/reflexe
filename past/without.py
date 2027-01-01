"""Takes each part of a change away, in a copy of the checkout, and runs the tests again: the parts that no test would miss."""
import argparse
import ast
import contextlib
import ctypes
import difflib
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import NamedTuple

from receipts import TEST_FILE, git, shown, tree_of

# Claude Code waits two minutes for a command.
MINUTES, SHOWN_MAX, TEXT_MAX, LIKE_MIN, LAST_LINES = 1.5, 20, 70, 0.6, 10
SHELL = re.compile(r"(?:\S*/)?(?:ba|z|da)?sh (?:.* )?-\w*c$")  # What a person typed is the line after it.
NOTES_MAX = 10  # GitHub shows ten for a step, and drops the others without a word.
BROKEN = ("?)({#<?php (\n",)  # No language takes it. Svelte and PHP take most lines for a text to show: the end is for them.
# The compiler of Go refuses a name that nobody uses, or that is gone: no test ran then.
UNBUILT, REPAIRS_MAX = "unbuilt", 6
REFUSED = re.compile(r"^(?:vet: )?(\S+\.go):(\d+):(\d+): (?:declared and not used: (\w+)|(\"[^\"]+\" imported.* and not used)|(missing return)|(no new variables)|undefined: (\w+)$)", re.M)
NOTHING = r"""(?:0|0\.0|false|nil|""|``|[\w.\[\]*]+\{\}|make\((?:map\[.*|chan\s[^,]*|\[\][^,]*,\s*0(?:,[^,]*)?)\))"""
NAMES = r"\w+(?:\s*,\s*\w+)*"
# `sum := 0`, `return nil`: a value that is empty already. Without it the code does not build, or does the same.
EMPTY = re.compile(rf"\s*(?:var\s+{NAMES}\s+[^=]+|(?:(?:var\s+)?{NAMES}(?:\s+[\w.*\[\]]+)?\s*:?=|return)\s*{NOTHING}(?:\s*,\s*{NOTHING})*)\s*(?://.*)?$")
# In Rust, a unit test stands at the end of the file that it tests.
# What a comment, a string or a character holds is read first, and left aside.
RUST_WORDS = r"""//.*|/\*[\s\S]*?\*/|\bb?r(#*)"[\s\S]*?"\1|"(?:\\[\s\S]|[^"\\])*"|'(?:\\.[^'\n]*|[^'\\\n])'"""
OWN_TESTS = re.compile(RUST_WORDS + r"|^#\[cfg\((?:all\((?:.*,)?\s*)?test\s*[,)].*\]\s*(?:(?:#|//).*\n\s*)*(?:pub\S*\s+)?mod\s+(?P<module>\w+)\s*(?:;|(?P<tests>\{))", re.M)
# An error with a number, or a warning that the project forbids. Without either, the piece that is left is no code by itself.
RUST_REFUSED = re.compile(r"\berror\[E\d+\]|`-[DF] [\w-]+`|the lint level is defined here")
RUST_FAILED = re.compile(r"^test result: FAILED|^error: test run failed", re.M)  # `cargo test`, then `cargo nextest`.
# The last line of a build that fails. A test failed, or the parser refuses the piece that is left: it is no code by itself.
SWIFT_REFUSED = re.compile(r"^error: fatalError$", re.M)
SWIFT_FAILED = re.compile(r"^✘ |, with [1-9]\d* failures? |\berror: (?:/.+?:\d+:\d+:? )?(?:expected|extraneous|consecutive|unterminated) ", re.M)
# In C and C++, the compiler or the linker. Then the words of a test, or of the parser, as in Swift.
C_REFUSED = re.compile(r"^.+?:\d+(?::\d+)?: (?:fatal )?error: |^Undefined symbols|undefined reference to", re.M)
C_FAILED = re.compile(r"tests failed out of|^\[  FAILED  \]|\berror: (?:expected|extraneous|unexpected|unterminated) ", re.M)
# Maven, Gradle and .NET, for Java, Kotlin and C#. The words of the parser come last.
JAVA_REFUSED = re.compile(r"^\[ERROR\] .+\.(?:java|kt):\[\d+,\d+\] |^.+\.java:\d+: error: |^e: .+\.kt:(?:\d+:\d+| \(\d+, \d+\))|(?:\(\d+,\d+\)|^CSC ): error [A-Z]+\d", re.M)
JAVA_FAILED = re.compile(r"<<< (?:FAILURE|ERROR)!|^\d+ tests? completed, [1-9]\d* failed|\bFailed!"
                         r"|(?:\d\]|error:) (?:.* expected$|'\w+' without '|orphaned|illegal start|reached end of file|not a statement|unclosed)|^e:.*(?:Syntax error|Expecting)|error CS(?:10[0-5]\d|1073|15[12]\d):", re.M)
# `ts-jest`, `ts-node` and Deno check the types before a test runs: this comment turns them off. ESLint can forbid it, and Jest reads its own first.
TS_CODE, NO_TYPES = (".ts", ".tsx", ".mts", ".cts"), "/* eslint-disable */ // @ts-nocheck\n"
TS_HEAD = re.compile(r"(?:#!.*\n)?(?:\s*/\*[\s\S]*?\*/)?")
TS_CODES = r"TS(?!1\d{3}\b|170(?:02|08|14|15)\b)\d+"  # From 1000 to 1999, and for a tag of JSX without its other half, the piece that is left is no code.
TS_REFUSED = re.compile(rf"error\S*\s+{TS_CODES}|{TS_CODES} \S*\[\S*ERROR")
TS_FAILED = re.compile(r"^\s*\S*(?:Tests\b.* failed|[1-9]\d* fail(?:ing)?\b|FAILED\S* \| )|^\S+ fail [1-9]", re.M)
# Behind these words only: in `make pytest` or `tox -e pytest`, the option would go to another program.
PYTEST = re.compile(r"(?:^|(?:^|[\0/])(?:python[\d.]*(?:\0-[^\0]+)*\0-m|(?:coverage|uv)\0run\0-m|uvx|(?:uv|poetry|pipenv|pdm|hatch|rye)\0run)\0)(?:[^\0]*/)?py\.?test(?=\0|$)")
GENERATE_SECONDS = 60
COPIES_MAX = 4  # Tests use several processors themselves: one copy for two of them.
# Codex kills a command with no signal to hear, Claude Code soon after one. This shell, in a session of its own, sees that the tool
# is gone: its input ends. It throws the copies away, if they are still there. Behind `&`, dash gives an empty input: a third name keeps the real one.
KEEPER = """exec 3<&0; (trap '' HUP INT TERM; IFS= read -r home; cat; mv "$home" "$home-" || exit
for group in "$home-"/*/group; do kill -s KILL -- "-$(cat "$group")"; done; pkill -KILL -f "${home##*/}"
rm -rf "$home-" || { chmod -R u+rwX "$home-"; rm -rf "$home-"; }) <&3 >/dev/null 2>&1 &"""
# A run writes its own number, then becomes the tests: when the tool is killed in between, they are known, or the folder has another name and they do not start.
KNOWN = ["sh", "-c", 'echo $$ >"$1" && shift && exec "$@"', "sh"]
# To throw a copy away takes longer than to make it on a Mac, where it shares its blocks.
AWAY = 2 if sys.platform == "darwin" else 1
C_CODE = re.compile(r"\.[ch](?:c|h|pp|xx)?$")
CODE = re.compile(C_CODE.pattern + r"|\.(?:py|[cm]?[jt]sx?|go|rs|rb|java|kt|swift|cs|php|scala|exs?|lua|dart|vue|svelte|sh|bash|zsh)$")
# No test speaks of these: a comment, a type, an import, a line for a log, the version, a field of words. A part that starts with one is left in peace.
QUIET = re.compile(r"""\s*(?:$|\#|//|\{?/\*|\*[\s/]|\*$|--\s|<!--|["']{3}|@\w
    |(?:export\s+)?(?:declare\s+)?(?:type|interface)\s+\w|import\b|from\s+\S+\s+import\b|use\s+[\w:]+|package\s|namespace\s+[\w.\\]+;|declare\(strict_types
    |(?:console|log|logger|logging|_logger|\w+\.log|\w+\.logger)\.\w+\(|debugger\b|print(?:ln|f)?\(|echo\s
    |["']?(?:\w*[dD]escription|desc|title|label|placeholder|tooltip|help|hint|caption)["']?\s*[:=]\s*(?P<mark>["'`])(?!.*\$\{)(?:(?!(?P=mark))[^\\\s]|\\.)+\s(?:(?!(?P=mark))[^\\]|\\.)*(?P=mark)\s*[,;]?\s*$
    |__\w+__\s*[=:]|if\s+(?:__name__|(?:\w+\.)?TYPE_CHECKING)\b|(?:const\s+)?_?(?:log(?:ger)?|LOG(?:GER)?)\s*=\s)""", re.X)
# What stands deeper than one of these is a type too, or a name.
TYPES = re.compile(r"\s*(?:export\s+)?(?:declare\s+)?(?:(?:type|interface)\s+\w|import\s*(?:type\s*)?\{)")
# `name: Type;` in the middle of a function. A field of an object ends with a comma, and a label comes before a loop.
FIELD = re.compile(r"""\s*(?!default\b)(?:readonly\s+)?(?:[\w$]+|\[[^\]]*\]|"[^"]*"|'[^']*')\??:\s(?:[^=(){}]|=>|(?<!\w)\([^()]*\)|\{[^{}]*\})*;\s*$""")
IMPORT = re.compile(r'\s*(?!return\b)(?:[\w.]+\s+)?"[^"]+"\s*$')  # In Go, a line of its own in a block.
TYPED = re.compile(r"\.(?:[cm]?tsx?|vue|svelte)$")
STYLE = re.compile(r"""(?<=\s)class(?:Name)?\s*=\s*(?:"[^"]*"|'[^']*'|\{[^{}]*\})""")
STYLED = re.compile(r"\.(?:[jt]sx|vue|svelte)$")
# What a text and a comment look like. A comment opens only at the start of a line: `rm /tmp/*` opens nothing, and `/*)` is a case of the shell.
QUOTED = r"""(\"{3}|'{3})(?:\\[\s\S]|[^\\])*?\1|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|"""
COMMENTED = r"""^[ \t]*\{?/\*(?![)|])[\s\S]*?\*/|//.*|^[ \t]*\#[ \#!].*|"""
SOUGHT = r"""(?:^|[(,=:\[!&|?{};>]|\breturn)[ \t]*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n]){0,99}\]|[^/\\\[\n])+/|"""  # A regular expression can hold one quote.
# Python has no text in backticks. In Go, `\` is a whole one.
WORDS = {end: re.compile(words, re.M) for end, words in {
    ".py": QUOTED + r"\#.*", ".go": COMMENTED + QUOTED + "`[^`]*`", "": COMMENTED + QUOTED + SOUGHT + r"(?<!\\)`(?:\\[\s\S]|[^`\\])*`"}.items()}
# These lines end or go on with the statement above them.
CLOSES = re.compile(r"\s*(?:[)\]}]|(?:else|elif|elsif|except|rescue|catch|finally|ensure)\b|(?:end|fi|done|esac)\b(?!\s*[:=]))")
# A brace on its own line belongs to the line above: a function, a class. Not after a comment, or between two values.
HEAD = re.compile(r"(?!\#).*[\w)\]>\"'?]$")


class Part(NamedTuple):
    name: str
    start: int  # The lines [start:end] of the file as it is now.
    end: int
    old: tuple  # What stood there before.


class Plain(ast.NodeTransformer):
    """Python code without its texts and its types. The fields of a class keep theirs: a data class is made of them."""

    def visit_FunctionDef(self, node):
        node.returns = None
        return self.generic_visit(node)
    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_ClassDef(self, node):
        node.body = [new for one in node.body if (new := one if isinstance(one, ast.AnnAssign) else self.visit(one))]
        return node

    def visit_arg(self, node):
        node.annotation = None
        return node

    def visit_AnnAssign(self, node):
        return ast.Assign([node.target], self.visit(node.value)) if node.value else None

    def visit_Expr(self, node):
        return None if isinstance(node.value, ast.Constant) else self.generic_visit(node)


def plain(name, lines):
    text = "".join(lines or ())
    if STYLED.search(name):
        text = STYLE.sub("", text)
    try:
        return ast.dump(Plain().visit(ast.parse(text.encode(errors="surrogateescape")))) if name.endswith(".py") else "".join(text.split())
    except (SyntaxError, ValueError):
        return None


def alike(name, lines, others):
    """Do both say the same to the machine? None if the second one is not code any more."""
    now, then = plain(name, lines), plain(name, others)
    return now is not None and (None if then is None else now == then)


def code_of(name, lines):
    """How many lines come before the tests that a file holds itself."""
    text = "".join(lines) if name.endswith(".rs") else ""
    start = next((found.start() for found in OWN_TESTS.finditer(text) if found["tests"]), None)
    return len(lines) if start is None else text.count("\n", 0, start)


def named(name, lines):
    """Where a file of Rust names a file of tests, that nothing runs without this: `#[cfg(test)] mod tests;`."""
    text, found = "".join(lines) if name.endswith(".rs") else "", []
    for one in OWN_TESTS.finditer(text):
        if one["tests"]:
            break  # What follows is no code: it stays anyway.
        paths = re.findall(r'//.*|#\[path\s*=\s*r?"(.+?)"', one[0])  # A comment gives an empty one.
        if one["module"] and TEST_FILE.search("".join(paths) or one["module"] + ".rs"):
            found.append((text.count("\n", 0, one.start()), text.count("\n", 0, one.end()) + 1))
    return found


def bare(name, lines):
    """The code of a file, without its tests and the lines that name some."""
    gone = {index for start, end in named(name, lines) for index in range(start, end)}
    return [line for index, line in enumerate(lines[:code_of(name, lines)]) if index not in gone]


def taken(part, lines):
    return [*lines[:part.start], *part.old, *lines[part.end:]]


def depth(line):
    return len(line) - len(line.lstrip())


def quiet(name, lines, index):
    if QUIET.match(lines[index]) or TYPED.search(name) and FIELD.match(lines[index]) or name.endswith(".go") and IMPORT.match(lines[index]):
        return True
    deep = depth(lines[index])
    for above in range(index - 1, -1, -1):
        if not deep:
            break
        if lines[above].strip() and depth(lines[above]) < deep:
            if TYPES.match(lines[above]):
                return True
            deep = depth(lines[above])
    return False


def in_text(name, lines):
    """The lines that start inside a string or a comment of several lines: they are words, not code."""
    text, found, line, at = "".join(lines), set(), 0, 0
    for words in WORDS.get(os.path.splitext(name)[1], WORDS[""]).finditer(text):
        line, at = line + text.count("\n", at, words.start()), words.start()
        found.update(range(line + 1, line + 1 + words[0].count("\n")))
    return found


def statements(name, lines, start, end):
    """A line, the deeper ones that follow it, and what closes them: enough to cut most languages without parsing one."""
    words = in_text(name, lines)

    def goes_on(index):
        above = next((lines[one] for one in range(index - 1, -1, -1) if lines[one].strip()), "")
        return CLOSES.match(lines[index]) or lines[index].strip() == "{" and HEAD.match(re.sub(r"(?:^|\s)//.*|/\*.*?\*/", "", above).strip())

    while start < end:
        first, start = start, start + 1
        if not lines[first].strip() or first in words or goes_on(first):
            continue
        while start < end and (not lines[start].strip() or start in words or depth(lines[start]) > depth(lines[first])
                               or depth(lines[start]) == depth(lines[first]) and goes_on(start)):
            start += 1
        last = start
        while not lines[last - 1].strip():
            last -= 1
        yield first, last


def hunks(root, base, name):
    """What changed in one file."""
    text = subprocess.run(["git", "-C", root, "diff", "-U0", "--no-color", "--no-ext-diff", "--no-renames", base, "--", name], stdout=subprocess.PIPE, check=True).stdout
    found, old = [], []
    for line in text.decode(errors="surrogateescape").split("\n"):
        head = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", line)
        if head:
            old, start, count = [], int(head[1]) - 1, int(head[2] or 1)
            found.append((start, start + count, old))
        elif line.startswith("-") and found:
            old.append(line[1:] + "\n")
    return [Part(name, start, end, tuple(old)) for start, end, old in found]


def copied(source, target, depth=3):
    """Copies a file or a folder, and gives what `cp` said. A Mac makes a whole folder in one call, six times faster than `cp`. Nobody else can
    write during that call: three folders deep, each one is short."""
    if sys.platform == "darwin" and os.lstat(source).st_dev == os.lstat(os.path.dirname(target)).st_dev:
        with contextlib.suppress(OSError):
            said, folder = [], os.path.isdir(source) and not os.path.islink(source)
            if folder and depth:
                names = os.listdir(source)
                os.mkdir(target)
                said = [line for name in names for line in copied(os.path.join(source, name), os.path.join(target, name), depth - 1)]
            elif ctypes.CDLL(None).clonefile(os.fsencode(source), os.fsencode(target), 1):  # 1: a link stays a link.
                raise OSError
            if folder:
                shutil.copystat(source, target)
            return said
        shutil.rmtree(target, ignore_errors=True)
    clone = ["-Rpc"] if sys.platform == "darwin" else ["-a", "--reflink=auto"]
    return subprocess.run(["cp", *clone, source, target], stderr=subprocess.PIPE, text=True, errors="replace").stderr.splitlines()


def until_a_failure(command):
    """One test that fails is the answer: what the others say adds nothing."""
    return PYTEST.sub(lambda found: found[0] + "\0-x", "\0".join(command), count=1).split("\0")


class Copy:
    """The checkout as it is now, with what Git ignores: the tests need the packages that are installed."""

    def __init__(self, root, command, folder, home):
        self.root, self.home, self.running, self.over, self.compiled, self.typed, self.untyped = root, Path(home), None, False, False, (), False
        self.tree, self.date = self.home / "tree" / Path(root).name, 0  # A project can be called "output" or "t", as our own files next to it.
        self.tree.parent.mkdir(parents=True)
        for line in [line for line in copied(root, str(self.tree)) if "socket" not in line][:1]:
            print(f"reflexe without: the copy is not whole: {shown(line)}", file=sys.stderr)
        self.folder = self.tree / os.path.relpath(folder, root)
        link = os.path.normpath(os.path.join(os.environ.get("PWD", folder), os.path.relpath(root, folder)))  # As the person came here.
        self.names = [root, link] if os.path.isabs(link) and link != root and os.path.realpath(link) == root else [root]
        self.command = [self.moved(word) for word in until_a_failure(command)]
        self.env = {name: self.moved(value) for name, value in os.environ.items()}
        # Python trusts the date and the size of a file for its cache. In a worktree, the copy shares the index of the person.
        self.env.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0", CARGO_TERM_COLOR="never", PWD=str(self.folder))
        # Cargo takes the build in the copy for its own, and a test holds the path of the program that it runs: new files are built again.
        for name in git(root, "ls-files", "-co", "--exclude-standard", "-z", "--", "*.rs").split("\0")[:-1]:
            with contextlib.suppress(FileNotFoundError):
                os.utime(self.tree / name, follow_symlinks=False)
        for name, usual in (("CARGO_TARGET_DIR", "target"), ("CARGO_BUILD_TARGET_DIR", ""), ("CARGO_BUILD_BUILD_DIR", "")):
            if os.path.relpath(os.path.realpath(self.folder / self.env.get(name, usual)), os.path.realpath(self.tree)).startswith(".."):
                self.env[name] = str(self.home / name)
        # CMake writes whole paths where it builds: it would build the code of the person, there. A cache inside another one is generated with it.
        described = git(root, "ls-files", "-co", "--exclude-standard", "--", "*CMakeLists.txt")
        caches = [path for path in self.tree.rglob("CMakeCache.txt") if not path.is_symlink()] if described else []
        ends = time.monotonic() + GENERATE_SECONDS
        for path in caches:
            path.write_bytes(self.moved(path.read_bytes().decode(errors="surrogateescape")).encode(errors="surrogateescape"))
        for home in [path.parent for path in caches if not any(other.parent in path.parent.parents for other in caches)]:
            made = None
            with contextlib.suppress(OSError, subprocess.TimeoutExpired):
                made = subprocess.run(["cmake", str(home)], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=max(1, ends - time.monotonic()))
            if made and not made.returncode:
                continue
            for path in [home / "Makefile", home / "build.ninja"] if (home / "CMakeLists.txt").exists() else [home]:  # No build at all is better than the one of the person.
                path.unlink(missing_ok=True) if path.is_file() else shutil.rmtree(path, ignore_errors=True)
        # The programs and the links of a virtual environment hold the path of the checkout: they would test the code of the person.
        for home in [config.parent for depth in ("", "*/", "*/*/", "*/*/*/") for config in self.tree.glob(f"{depth}pyvenv.cfg")]:
            for path in [path for name in ("bin/*", "lib/python*/site-packages/*.pth", "lib/python*/site-packages/__editable__*") for path in home.glob(name)]:
                if path.is_file() and not path.is_symlink() and any(name.encode() in path.read_bytes() for name in self.names):
                    path.write_bytes(self.moved(path.read_bytes().decode(errors="surrogateescape")).encode(errors="surrogateescape"))

    def moved(self, text):
        """Not the name of a folder beside the checkout. A shell can write a space as `\\ `."""
        for name in self.names:
            for space in [" ", "\\ "][:1 + (" " in name)]:
                text = str(self.tree).replace(" ", space).join(re.split(re.escape(name.replace(" ", space)) + r"(?![\w.-])", text))
        return text

    def write(self, name, lines):
        path, self.compiled = self.tree / name, self.compiled or bool(C_CODE.search(name))
        path.unlink(missing_ok=True)
        if lines is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        text = "".join(lines)
        if self.untyped and name.endswith(TS_CODE):
            text = TS_HEAD.sub(lambda head: head[0] + NO_TYPES, text, count=1)
        path.write_bytes(text.encode(errors="surrogateescape"))
        real = Path(self.root, name)
        path.chmod(real.stat().st_mode & 0o777 if real.is_file() else 0o755 if lines[:1] and lines[0].startswith("#!") else 0o644)
        # A build tool reads dates: each version of a file is newer than the one before, and than a build of the same second.
        self.date = max(int(time.time()), self.date) + 1
        os.utime(path, (self.date, self.date))

    def run(self, seconds):
        """Does the command pass? None if it did not end in time."""
        if self.compiled and sys.platform == "darwin":  # The `make` of a Mac reads whole seconds: what two runs build in the same one is not linked again.
            time.sleep(rest := 1 - time.time() % 1)
            seconds -= rest
        with open(self.home / "output", "wb") as output:
            if seconds <= 0:
                return None
            try:
                self.running = running = subprocess.Popen([*KNOWN, str(self.home / "group"), *self.command], cwd=self.folder, env=self.env, stdin=subprocess.DEVNULL, stdout=output, stderr=output, start_new_session=True)
            except OSError as error:
                output.write(str(error).encode())
                return False
            try:
                return None if self.over else running.wait(seconds) == 0  # The end came while it started: nobody else stops this run.
            except subprocess.TimeoutExpired:
                return None
            finally:
                self.stop()
                running.wait()
                (self.home / "group").unlink(missing_ok=True)

    def stop(self):
        running, self.running = self.running, None
        with contextlib.suppress(ProcessLookupError, PermissionError):
            if running:
                os.killpg(running.pid, signal.SIGKILL)

    def elsewhere(self, seconds):
        """Do the tests pass with all the code broken, their own too? Then they do not test this copy."""
        code = {}
        for name in git(self.root, "ls-files", "-co", "--exclude-standard", "-z").split("\0")[:-1]:
            path = self.tree / name
            if path.is_symlink() or not path.is_file():
                continue
            with open(path, "rb") as file:
                first = file.read(2)
            if CODE.search(name) or first == b"#!":
                code[name] = lines_of(path.read_bytes())
                self.write(name, BROKEN)
        green = self.run(seconds)
        for name, lines in code.items():
            self.write(name, lines)
        return green

    def green_without(self, part, lines, seconds):
        """Do the tests pass? UNBUILT when none could run."""
        ends, text = time.monotonic() + seconds, taken(part, lines)
        try:
            for turn in range(REPAIRS_MAX):
                self.write(part.name, text)
                green = self.run(ends - time.monotonic())
                said = "" if green is not False or not re.search(C_CODE.pattern + r"|\.(?:go|rs|swift|java|kt|cs|[cm]?tsx?)$", part.name) else (self.home / "output").read_text(errors="replace")
                if "error: could not compile" in said and RUST_REFUSED.search(said) and not RUST_FAILED.search(said):
                    return UNBUILT
                if SWIFT_REFUSED.search(said) and not SWIFT_FAILED.search(said):
                    return UNBUILT
                if part.name.endswith((".java", ".kt", ".cs")) and JAVA_REFUSED.search(said) and not JAVA_FAILED.search(said):
                    return UNBUILT
                if C_CODE.search(part.name) and C_REFUSED.search(said) and not C_FAILED.search(said):
                    return UNBUILT
                if TS_REFUSED.search(said) and self.typed:
                    self.write(part.name, lines)
                    typed, self.typed, self.untyped = {name: lines_of((self.tree / name).read_bytes()) for name in self.typed}, (), True
                    for name in typed:
                        self.write(name, typed[name])
                    whole = self.run(ends - time.monotonic())
                    if whole:
                        continue
                    self.untyped = False  # A test that reads the code itself: no other would be asked anything.
                    for name in typed:
                        self.write(name, typed[name])
                    if whole is None:
                        return None
                if TS_REFUSED.search(said) and not TS_FAILED.search(said):
                    return UNBUILT
                if not re.search(r"\[(?:build|setup) failed\]", said) or "--- FAIL" in said or not turn and ": syntax error: " in said:
                    return green
                if EMPTY.match("".join(lines[part.start:part.end])):
                    return False
                here, refused = os.path.realpath(self.tree / part.name), REFUSED.findall(said)
                old, text = text, emptied(part, lines) if not turn and any(one[-1] for one in refused) else built(text, [one[1:] for one in refused if os.path.realpath(self.folder / one[0]) == here])
                if text == old:
                    break
            return UNBUILT
        finally:
            self.write(part.name, lines)


def emptied(part, lines):
    """A statement of Go whose names are needed below: they stay, and lose their values."""
    names = re.match(rf"\s*(?:var\s+)?({NAMES})\s*(?::=|[^=]*=[^=])", lines[part.start])
    if part.old or not names or smaller(part, lines):
        return taken(part, lines)
    lost = "; ".join(f"reflexeLost(&{name})" for name in re.findall(r"\w+", names[1]) if name != "_")
    home = next((line for line in reversed(lines[:part.start + 1]) if line[:1].strip()), "")
    if home.startswith("const"):
        return taken(part, lines)
    if home.startswith("var"):
        lines, lost = [*lines, f"\nfunc init() {{ {lost} }}\n"], ""
    return [*lines[:part.end], lost + "\n", *lines[part.end:], "\nfunc reflexeLost[T any](value *T) { *value = *new(T) }\n"]


def built(lines, refused):
    """The same code of Go, without what its compiler refuses: a name that nobody uses goes to `_`, and a function that lost its result gives an empty one."""
    lines = list(lines)
    for line, column, name, unused, no_return, none_new, _ in sorted(set(refused), key=lambda one: (int(one[0]), int(one[1])), reverse=True):
        index = int(line) - 1
        text = lines[index].encode()
        if name and not re.search(r"[{(,]\s*$", lines[index]):
            lines.insert(index + 1, f"_ = {name}\n")
        elif name:
            text = (text[:int(column) - 1] + b"_" + text[int(column) - 1 + len(name.encode()):]).decode()
            lines[index] = re.sub(r"^(\s*(?:(?:if|for)\s+)?_(?:\s*,\s*_)*\s*):=", r"\1=", text)
        elif unused:  # What the package does when it starts stays.
            lines[index] = re.sub(r'^(\s*(?:import\s+)?)[^"]*', r"\1_ ", lines[index])
        elif none_new:
            lines[index] = lines[index].replace(":=", "=", 1)
        elif no_return:
            head = next((lines[above] for above in range(index, -1, -1) if lines[above].startswith("func ")), "")
            result = re.search(r"\)\s*(?:\(([^()]*)\)|([^(){]+?))\s*\{\s*$", head)
            kinds = [kind.strip() for kind in (result[1] or result[2]).split(",") if kind.strip()] if result else []
            named = any(re.match(r"\w+\s+[^\s]", kind) and not kind.startswith(("chan ", "map ", "func ")) for kind in kinds)
            if kinds:
                lines.insert(index, "return " + ", ".join(f"*new({kind})" for kind in kinds if not named) + "\n")
    return lines


def lines_of(text):
    return re.findall(r"[^\n]*\n|[^\n]+", text.decode(errors="surrogateescape"))


def base_of(root, asked):
    for name in [asked] if asked else ["origin/HEAD", "origin/main", "origin/master", "main", "master"]:
        found = subprocess.run(["git", "-C", root, "merge-base", "HEAD", name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        if found.returncode == 0:
            return found.stdout.strip()
    return None


def changed(root, base):
    """The files of code that changed, without the tests: as they are now, and as they were, None for a new one."""
    new = set(git(root, "ls-files", "-o", "--exclude-standard", "-z").split("\0")[:-1])
    made = tuple(name[:-len("CMakeCache.txt")] or "CMakeFiles/" for name in new if os.path.basename(name) == "CMakeCache.txt")  # A build that Git does not ignore.
    new = {name for name in new if not name.startswith(made)}
    new |= set(git(root, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", base).split("\0")[:-1])
    now, before = {}, {}
    for name in sorted({*git(root, "diff", "--name-only", "--no-renames", "-z", base).split("\0")[:-1], *new}):
        path = Path(root, name)
        if TEST_FILE.search(name) or path.is_symlink() or path.is_dir():
            continue
        done = None if name in new else subprocess.run(["git", "-C", root, "show", f"{base}:{name}"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        text, old = path.read_bytes() if path.is_file() else None, done and done.stdout
        here = (old if text is None else text) or b""
        # Git shows no text for a submodule that went away. What describes a package of Swift stays: a test that it does not name does not run.
        if done and done.returncode or re.search(rb"^import PackageDescription\b", here, re.M) or not (CODE.search(name) or here[:2] == b"#!"):
            continue
        now[name], before[name] = None if text is None else lines_of(text), None if old is None else lines_of(old)
        if None not in (text, old):  # The tests of today stay.
            before[name] = bare(name, before[name]) + [line for start, end in named(name, now[name]) for line in now[name][start:end]] + now[name][code_of(name, now[name]):]
    return now, before


def parts_of(root, base, now, before):
    """A part that only takes lines away has nothing left to take away: no statement is in it."""
    found = []
    for name, lines in now.items():
        if lines is None:
            continue
        last, tests = code_of(name, lines), named(name, lines)
        for part in hunks(root, base, name) if before[name] is not None else [Part(name, 0, len(lines), ())]:
            part = part._replace(end=min(part.end, last), old=tuple(bare(name, part.old)))
            cuts = [part.start, *(max(part.start, min(part.end, cut)) for place in tests for cut in place), part.end]
            for index, (start, end) in enumerate([cut for cut in zip(cuts[::2], cuts[1::2]) if cut[0] < cut[1]]):
                one = part._replace(start=start, end=end, old=() if index else part.old)
                if any(not quiet(name, lines, first) for first, _ in statements(name, lines, start, end)) and not alike(name, lines, taken(one, lines)):
                    found.append(one)
    return found


def smaller(part, lines):
    """The parts of a part: each line back to what it was, then each statement away."""
    inside, found = list(statements(part.name, lines, part.start, part.end)), []
    if len(inside) == 1 and "".join(part.old).strip() in ("", "pass"):
        inside = list(statements(part.name, lines, inside[0][0] + 1, inside[0][1]))
    at = part.start
    for old in part.old if part.end - part.start > 1 or len(part.old) > 1 else ():
        close = [(difflib.SequenceMatcher(None, old, lines[index]).ratio(), -index) for index in range(at, part.end)]
        ratio, index = max(close, default=(0, 0))
        if LIKE_MIN <= ratio < 1:
            found.append(Part(part.name, -index, 1 - index, (old,)))
            at = 1 - index
    for start, end in inside:
        one = Part(part.name, start, end, ())
        if part.name.endswith(".py") and alike(part.name, lines, taken(one, lines)) is None:
            one = one._replace(old=(" " * depth(lines[start]) + "pass\n",))  # Python wants something in a block.
        found.append(one)
    return [one for one in found if not quiet(one.name, lines, one.start) and not alike(one.name, lines, taken(one, lines))]


def broken(name, lines):
    return Part(name, 0, len(lines), BROKEN)


def search(pool, copies, now, queue, ends, seconds, say):
    """The parts that can go while the tests stay green, the files that the tests do not need, what nobody had the time to try, and the number of runs."""
    free, unread, asked, late, runs, idle, busy, unbuilt, told, known = [], set(), set(), [], 0, list(copies), {}, set(), set(), set()
    while queue or busy:
        while queue and idle and time.monotonic() < ends:
            queue.sort(key=lambda part: part.start - part.end)
            part = queue.pop(0)
            if part in known:  # A line back to what it was, then away: it was in the list already.
                continue
            known.add(part)
            lines = now[part.name]
            if part.old is not BROKEN and alike(part.name, lines, taken(part, lines)) is None:
                queue += smaller(part, lines)
                continue
            copy = idle.pop()
            busy[pool.submit(copy.green_without, part, lines, min(seconds, ends - time.monotonic()))] = copy, part
        if not busy:
            break
        say(f"{runs} runs, {len(queue) + len(busy)} parts to try")
        for done in wait(busy, return_when=FIRST_COMPLETED).done:
            copy, part = busy.pop(done)
            idle.append(copy)
            green, runs = done.result(), runs + 1
            told |= {part[:3]} if green in (True, False) else set()
            if green is None and time.monotonic() >= ends:
                late.append(part)
            elif part.old is BROKEN:
                unread |= {part.name} if green is True else set()
            elif green == UNBUILT and not smaller(part, now[part.name]):
                unbuilt.add(part[:3])
            elif green is True:
                free.append(part)
                if part.name not in asked:
                    asked.add(part.name)
                    queue.append(broken(part.name, now[part.name]))
            else:
                queue += smaller(part, now[part.name])
            queue = [part for part in queue if part.name not in unread]
    return [part for part in free if part.name not in unread], sorted(unread), late + queue, runs, len(unbuilt - told)


def note(root, commit, name, first, last, text):
    """What GitHub Actions shows under these lines of the diff. It tests a merge and shows the branch: a line can have two numbers."""
    more = sum(part.end - part.start - len(part.old) for part in hunks(root, commit, name) if part.end < first)
    for old, new in {"%": "%25", "\r": "%0D", "\n": "%0A", ":": "%3A", ",": "%2C"}.items():
        name = name.replace(old, new)
    print(f"::notice file={name},line={first - more},endLine={last - more},title=No test would miss this::" + text.replace("%", "%25"))


def listed(lines, most):
    return "\n".join(lines[:most] + [f"  and {len(lines) - most} more"] * (len(lines) > most))


def no_answer(notes, why, said=()):
    print("\n".join([f"reflexe without: {why}", *map(shown, said)]), file=sys.stderr)
    if notes:  # A diff without a note must not pass for one where a test holds each part.
        print("::warning title=No answer from reflexe without::" + why.replace("%", "%25"))
    return 2


def without(folder, command, asked, minutes, most, notes=None):
    root = tree_of(folder)
    base = base_of(root, asked) if root else None
    if not base:
        return no_answer(notes, "no commit to compare with: --base <commit>" if root else "this folder is in no Git repository")
    now, before = changed(root, base)
    parts = parts_of(root, base, now, before)
    if all(alike(name, lines, before[name]) for name, lines in now.items()):
        print(f"reflexe without: no code changed since {base[:7]}, tests, comments, types and styles apart", file=sys.stderr)
        return 2
    tops = {part.name: part.start + 1 for part in reversed(parts)}
    typed = shown("; ".join(command[-1].split("\n")).strip("; ") if SHELL.match(" ".join(command[:-1])) else " ".join(command))
    say = (lambda text: print(f"\r\033[K{text}", end="", file=sys.stderr, flush=True)) if sys.stderr.isatty() else lambda text: None
    # A Mac throws the copies away after the answer. On Linux, a sandbox can end with its command, and a job of GitHub kills what it left: they would stay.
    waits = sys.platform != "darwin" or bool(notes)
    home, copies, pool = tempfile.mkdtemp(prefix="reflexe-without-"), [], ThreadPoolExecutor(most)
    keeper = subprocess.Popen(["sh", "-c", KEEPER], stdin=subprocess.PIPE, start_new_session=True, text=True)
    try:
        print(home, file=keeper.stdin, flush=True)
        start = time.monotonic()
        copies.append(copy := Copy(root, command, folder, Path(home, "0")))
        # A large checkout takes long to copy, and to throw away.
        at = time.monotonic()
        cost, ends = at - start, start + minutes * 60 - waits * AWAY * (at - start)
        nothing, whole = None, pool.submit(copy.run, ends - at).result()  # A signal cuts the main thread only, never a start of the tests.
        slow = time.monotonic() - at
        if whole:
            # A slow suite leaves no time to try the copies.
            while len(copies) < most and slow < minutes * 15 and (1 + AWAY) * cost * (len(copies) + 1) < minutes * 15:
                ends -= waits * AWAY * cost
                copies.append(one := Copy(root, command, folder, Path(home, str(len(copies)))))
                (one.home / "t").mkdir()  # Pytest deletes old folders there, now and then one that another run just made. Short: a socket has 104 bytes for its path.
                one.env["TMPDIR"] = str(one.home / "t")
            for name, lines in before.items():
                if lines is not None or now[name] is not None:
                    copy.write(name, lines)
            at = time.monotonic()
            nothing, *others = pool.map(lambda one: one.run(min(3 * slow + 10 if one is copy else 2 * slow + 2, ends - time.monotonic())), copies)
            if all(others):
                slow = max(slow, time.monotonic() - at)
            else:  # Side by side, the tests disturb each other: a port, a file, the processors. One copy tells the truth.
                del copies[1:]
                nothing = pool.submit(copy.run, min(3 * slow + 10, ends - time.monotonic())).result()
            for name, lines in now.items():
                copy.write(name, lines)
            names = git(root, "diff", "--name-only", "--no-renames", "-z", base) + git(root, "ls-files", "-o", "--exclude-standard", "-z")
            for one in copies:
                one.typed = [name for name in names.split("\0") if name.endswith(TS_CODE) and (one.tree / name).is_file() and not (one.tree / name).is_symlink()]
        if not whole or nothing is None and time.monotonic() >= ends:
            said = (copy.home / "output").read_text(errors="replace").splitlines()[-LAST_LINES:]
            why = "does not pass in a copy of this checkout, with the whole change" if whole is False else f"did not end in {minutes:g} minutes" + f", {cost:.0f} s of them to copy this checkout" * (cost > 5) + ": --minutes"
            return no_answer(notes, f"`{typed}` {why}", said)
        # The tests inside a new file go with it: that they do not fail then says nothing about them.
        alone = nothing and any(before[name] is None and (code_of(name, lines) < len(lines) or named(name, lines)) for name, lines in now.items() if lines is not None)
        nothing = nothing and not alone
        if nothing:
            blind = pool.submit(copy.elsewhere, min(3 * slow + 10, ends - time.monotonic())).result()
            if blind:
                return no_answer(notes, f"`{typed}` passes with all the code broken too, tests included. It does not test a copy of this checkout: a build made before, a full path, or no test at all")
            # Time left, and it hangs: it was green before, so it does read this copy.
            if blind is None and time.monotonic() >= ends:
                return no_answer(notes, f"`{typed}` passes without any of this change too, and no time was left to see if it tests the copy: --minutes")
            parts = [broken(name, now[name]) for name in sorted({part.name for part in parts})]
        free, unread, left, runs, unbuilt = search(pool, copies, now, parts, ends, 3 * slow + 10, say)
    finally:
        say("")
        for one in copies:
            one.over = True
            one.stop()
        pool.shutdown()
        with contextlib.suppress(FileNotFoundError):  # A test can start a process in a session of its own. This name is in no other command.
            subprocess.run(["pkill", "-KILL", "-f", os.path.basename(home)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if waits:
            shutil.rmtree(home, ignore_errors=True)
        if waits and os.path.exists(home):  # A folder that nobody may write in, as Go makes.
            subprocess.run(["chmod", "-R", "u+rwX", home], stderr=subprocess.DEVNULL)
            shutil.rmtree(home, ignore_errors=True)
        keeper.communicate()
    spent = f"{runs + 2 + bool(nothing)} runs, {time.monotonic() - start:.0f} s."  # Those that only try a copy say nothing of the change.
    if nothing:
        print(f"`{typed}` passes without any of this change too. It proves nothing about it.")
    rows, shown_max = [], sys.maxsize if notes else SHOWN_MAX  # An agent pays for each line, a page does not.
    if free:
        print(f"`{typed}` stays green without:")
        for part in sorted(free):
            lines = now[part.name]
            if rows and rows[-1][0] == part.name and not any(line.strip() for line in lines[rows[-1][2]:part.start]):
                rows[-1][2] = max(rows[-1][2], part.end)
            else:
                first = next((first for first, _ in statements(part.name, lines, part.start, part.end) if not quiet(part.name, lines, first)), part.start)
                rows.append([part.name, part.start, part.end, lines[first].strip()])
        print(listed([f"  {shown(name)}:{first + 1}" + (f"-{last}" if last > first + 1 else "") + f"  {shown(text)[:TEXT_MAX]}" for name, first, last, text in rows], shown_max))
        if any(one.untyped for one in copies):
            print("Types were off, so that a test answers: the compiler may refuse some of these by itself.")
        # An agent that reads "test these lines" forgets the others: measured.
        print("The tests are too weak for this change, and these lines only show where it was seen. Write the tests that would catch a mistake anywhere in the change.")
    if unread:
        print(f"`{typed}` passes with these files broken too. It does not need them, or a build comes first:")
        print(listed([f"  {shown(name)}" for name in unread], shown_max))
    if notes:
        told = [(name, tops[name], tops[name], f"`{typed}` passes without any of this change too. Fine if it was only moved around, not for a new behaviour.") for name in sorted(tops)[:1] if nothing]
        told += [(name, first + 1, last, f"`{typed}` stays green without this.") for name, first, last, _ in rows]
        told += [(name, tops[name], tops[name], f"`{typed}` passes with this file broken too. It does not need it, or a build comes first.") for name in unread]
        for index, (*place, text) in enumerate(told[:NOTES_MAX], 1):
            note(root, notes, *place, text + f" {len(told) - index} more in the summary of the run." * (index == NOTES_MAX < len(told)))
    if not (nothing or free or unread):
        what = ["without this change"] * (not alone) + ["without any part of it that was tried" + ": a test holds each one" * (not (unbuilt or left))] * (runs > 0)
        print(f"`{typed}` fails {', and '.join(what)}." if what else "Its own tests go with this change.")
    if unbuilt:
        print(f"No test was asked for {unbuilt} part{'s' * (unbuilt > 1)}: the code does not build without.")
    print((f"Not tried, for lack of time: {len(left)}. --minutes gives more. " if left else "") + spent)
    return 1 if nothing or free or unread else 2 if left or unbuilt else 0


def ended(*_):
    """The tests and the copy go away with it. Claude Code sends the signal twice: the second one would cut that."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    sys.exit(143)


def main():
    parser = argparse.ArgumentParser(prog="reflexe without", description=__doc__, usage="%(prog)s [--base COMMIT] [--minutes N] [--copies N] [--notes COMMIT] -- <test command>")
    parser.add_argument("--base", metavar="COMMIT", help="what the change starts from (default: where this branch left the main one)")
    parser.add_argument("--minutes", type=float, default=MINUTES, help=f"when to stop (default {MINUTES})")
    parser.add_argument("--copies", type=int, metavar="N", default=min(COPIES_MAX, max(1, (os.cpu_count() or 2) // 2)), help=f"how many parts to try at the same time, {COPIES_MAX} at most (default here: %(default)s)")
    parser.add_argument("--notes", metavar="COMMIT", help="in GitHub Actions: show each place under the diff of this commit")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="the tests that speak of this change: the shorter they are, the more parts are tried")
    asked = parser.parse_args()
    command = asked.command[1:] if asked.command[:1] == ["--"] else asked.command
    if not command:
        parser.error("which tests? reflexe without -- npm test")
    signal.signal(signal.SIGTERM, ended)
    return without(os.path.realpath("."), command, asked.base, asked.minutes, max(1, min(COPIES_MAX, asked.copies)), asked.notes)


if __name__ == "__main__":
    sys.exit(main())
