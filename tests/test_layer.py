"""python3 tests/test_layer.py: the layer in every shell of this machine, launched the way each harness launches it.

Each command runs twice, in a bare shell and with the layer. Output and exit code must be equal, the note comes on top.
REFLEXE_TEST_AWK=/usr/bin/mawk runs the same checks with another awk.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shlex import quote

ROOT = Path(__file__).resolve().parent.parent
NOTE = re.compile(rb"\[reflexe\] hidden failure: (.*)\n")
SIGNATURE = re.compile(rb"(?m)^(\S*/bash|environment): ((eval: )?)line \d+: ")
SECONDS_MAX = 20
results = []


def check(name, condition, detail=""):
    results.append(bool(condition))
    if not condition:
        print(f"FAIL {name}\n     {str(detail)[:900]}")


class Machine:
    """A temporary home, fake test tools on PATH, and a fresh ~/.reflexe."""

    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.home, self.tools, self.work = (self.folder / name for name in ("home", "tools", "work"))
        for path in (self.home / ".reflexe", self.tools, self.work):
            path.mkdir(parents=True)
        self.root = self.folder / "reflexe"
        shutil.copytree(ROOT / "shell", self.root / "shell")
        for name in ("pytest", "vitest", "npm", "mytool", "cat-nothing"):
            self.tool(name, 'echo "$0: 1 failed" | sed "s#.*/##"\necho end\nexit "${CODE-1}"')
        # As Node does when its reader leaves: a healthy check that fails because of `| head`.
        self.tool("jest", "trap '' PIPE\nseq 50000 2>/dev/null || exit 120")
        self.tool("npx", 'exec "$@"')
        self.tool("uv", 'shift\nexec "$@"')
        awk = os.environ.get("REFLEXE_TEST_AWK")
        if awk:
            self.tool("awk", f'exec {awk} "$@"')
        self.path = f"{self.tools}:{os.environ['PATH']}"
        for name in (".bash_profile", ".zprofile"):  # /etc/profile resets PATH in the login shells of Debian.
            (self.home / name).write_text(f"PATH={quote(self.path)}\n")

    def tool(self, name, body):
        path = self.tools / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def state(self, name, content=None):
        path = self.home / ".reflexe" / name
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(content)

    def run(self, words, layer=True, stdin=b"in1\nin2\n", **extra):
        env = {"PATH": self.path, "HOME": str(self.home), "TERM": "dumb", "SHLVL": "1", "LC_ALL": "C", **extra}
        if layer:
            env["REFLEXE_PID"] = "1"
            for name, value in (("ZDOTDIR", "shell/zdot"), ("BASH_ENV", "shell/env.bash")):
                if name in env:
                    env["REFLEXE_USER_" + name] = env[name]
                env[name] = str(self.root / value)
        done = subprocess.run(words, input=stdin, capture_output=True, env=env, cwd=self.work, timeout=SECONDS_MAX)
        return done.returncode, done.stdout, done.stderr

    def notes(self, words, **extra):
        return [note.decode() for note in NOTE.findall(self.run(words, **extra)[2])]


def launch_lines(shell, machine):
    """How each harness starts a command, read in its source: see harnesses.tsv."""
    snapshot = machine.folder / "snapshot.sh"
    snapshot.write_text("export FROM_SNAPSHOT=1\nhelper() { false | true; echo helper; }\n")
    claude = (f"source {snapshot} 2>/dev/null || true && {{ \\builtin unalias -- 'which'; \\builtin unset -f -- 'which'; }} "
              ">/dev/null 2>&1 || true && eval {command} < /dev/null && pwd -P >| " + str(machine.folder / "cwd"))
    codex = "if . '{snapshot}' >/dev/null 2>&1; then :; fi\n\nexec '{shell}' -c {command}"
    cursor = 'export FROM_SNAPSHOT=1; eval "$1"; code=$?; export -p >/dev/null; exit $code'
    gemini = ("shopt -u promptvars nullglob extglob nocaseglob dotglob; _bgpids_file=/dev/null\n(\n"
              "  trap 'jobs -p > \"$_bgpids_file\"' EXIT\n{command}\n)\n__code=$?\nexit $__code")
    path = shutil.which(shell)
    lines = {
        "Claude Code": lambda c: [path, "-c", claude.replace("{command}", quote(c))],
        "Codex CLI": lambda c: [path, "-lc", c],
        "Codex CLI, snapshot": lambda c: [path, "-c", codex.format(snapshot=snapshot, shell=path, command=quote(c))],
        "Cursor CLI": lambda c: [path, "-c", cursor, "--", c],
        "Kimi Code": lambda c: [path, "-c", f"cd {quote(str(machine.work))} && {c}"],
        "Goose, Cline, OpenCode": lambda c: [path, "-c", c],
    }
    if shell == "zsh":
        lines["OpenCode, zsh"] = lambda c: [path, "+o", "nomatch", "-c", c]
    else:
        lines["Pi, with a prefix"] = lambda c: [path, "-c", f"export PREFIX=1\n{c}"]
        lines["Gemini CLI"] = lambda c: [path, "-c", gemini.replace("{command}", c)]
        lines["Qwen Code"] = lambda c: [path, "-c", c]
    return lines


# What the agent wrote, and the check the note must name. None: the layer must stay silent.
SPEAKS = {
    "pytest | tail -1": "pytest",
    "pytest -q 2>&1 | tail -1": "pytest -q",
    "pytest|tail -1": "pytest",
    "pytest |& tail -1": "pytest",
    "pytest | tail -1; echo done": "pytest",
    "pytest | tail -1\necho done": "pytest",
    "pytest | tee log.txt | tail -1": "pytest",
    "pytest |\n  tail -1": "pytest",
    "pytest | command tail -1": "pytest",
    "pytest | /usr/bin/tail -1": "pytest",
    "emulate sh 2>/dev/null; pytest | tail -1": "pytest",
    "DEBUG=1 npm test -- --debug --env local | tail -1": "DEBUG=1 npm test -- --debug --env local",
    "CI=1 uv run pytest -x 2>&1 | tail -1": "CI=1 uv run pytest -x",
    "npx vitest run 2>&1 | grep -E 'end|failed'": "npx vitest run",
    "cd . && npm run build 2>&1 | tail -20": "npm run build",
    "npm --workspace web test | tail -1": "npm --workspace web test",
    "if pytest | tail -1; then echo green; fi": "pytest",
    "echo 'a | b' | cat; pytest | tail -1": None,  # Two pipes of the same size: it could be either.
    "echo a | cat | cat; pytest | tail -1": "pytest",
    "pytest # why | not\ntrue": None,
    "echo 'pytest | tail'": None,
    "cat <<'E' | tail -1\npytest | tail\nE": None,
    "cat-nothing | tail -1": None,
    "pytest | head -1": None,
    "pytest | grep -q end": None,
    "pytest | my-own-filter": None,
    "(cd . && pytest) | tail -1": None,
    "pytest; ls | tail -1": None,
    "set -o pipefail; pytest | tail -1": None,
    "helper() { pytest | tail -1; }; helper": None,
    "x=$(pytest | tail -1); echo $x": None,
    "mytool | tail -1": None,
}
# The check is healthy: a note here would be a false one.
HEALTHY = [
    "jest | head -1", "jest | command head -1", "jest | /usr/bin/head -1", "jest |\nhead -1", "jest | tail -n 5 | head -1",
    "jest | grep -m1 1", "jest | grep -E --max-count=1 1", "jest | sed '/3/q'", "jest | sed 1q", "jest | awk 'NR == 3 { exit }'",
    "jest | { read first; echo $first; }", "jest | (read first; echo $first)", "jest | python3 -c 'print(input())'",
    "pytest | tail -1; f() { false | sort; }; f", "pytest | tail -1; f() { false | sort; }; if f; then x=1; fi; y=2",
    "pytest | tail -1; echo 'false | sort' >pipe.sh; . ./pipe.sh; x=1; y=2",
    "pytest | tail -1; f() { emulate -L zsh 2>/dev/null; false | sort; }; if f; then x=1; fi; y=2",
]
CASES = {
    "quotes": """printf '%s\\n' "it's" 'say "hi"' "\\$HOME" $'t\\tab' "a  b" 'back\\\\slash' | cat""",
    "newlines": "printf 'one\\n' | cat\n\n\necho 'two\nthree'\n",
    "heredoc": "cat <<'E' | tr a b\n$HOME `x` \"a\" 'b'\nE\nprintf 'z\\n'\ncat <<E\n$((1+1)) $0\nE",
    "exit code": "false | cat; exit 42",
    "last code": "true | false",
    "set -e": "set -e; echo x | cat; false; echo never",
    "background": "(sleep 0.1; echo bg | cat) & wait $!; echo rc=$?",
    "nested shells": "bash -c 'echo \"n:$0\" $BASH_ENV; exit 5' me | cat; zsh -c 'echo ${ZDOTDIR-none}; false | true; echo $pipestatus'",
    "syntax error": "echo x | cat; if then",
    "killed": "echo x | cat; kill -9 $$",
    "bytes": "printf '\x01\x02\x7f é 漢 \\r\\n' | cat",
    "environment": "env | grep -v '^_=' | sort; umask; pwd; ulimit -n",
    "pipe codes": "false | true; echo ${PIPESTATUS[*]-} ${pipestatus-}; false | true; echo $?",
    "lists": "echo x | cat && echo ok || echo no; false && echo a; echo $?",
    "the user's traps": "trap 'echo bye $?' EXIT; f(){ nope_f; return 3; }; f; echo x | cat; false",
    "unknown command": "nope | cat; echo $?",
    "a function and its codes": "f() { false | true; echo ${PIPESTATUS[*]-} ${pipestatus-}; }; f | cat",
    "long": ": '" + "y" * 90_000 + "' | cat\necho end",
    "the last argument": "mkdir -p out && cd $_ && pwd; echo a b | cat; echo $_; echo x y; echo $_",
    "scope": "declare v=1; w=2; trap 'echo $v $w' EXIT; exit 4",
    "eval in eval": "eval 'declare -x N=1'; eval set -- x y z; echo $N $1 $#; eval 'echo a | cat; f() { echo f; }'; f",
    "outside a function": "local a=1; echo $?; return 3; echo $?",
    "traces": "set -x; echo $((1 + 1)); set +x; echo a | cat",
    "another mode": "emulate sh 2>/dev/null; x='a b'; printf '[%s]' $x; echo a | cat; setopt ksh_arrays 2>/dev/null; echo a | cat",
    "strict mode": "set -euo pipefail; IFS=:; x=a:b; echo $x $_ | cat; echo $nope; echo never",
    "strict mode from a file": "echo 'set -eu' >strict.sh; . ./strict.sh; echo a | cat; echo ${nope?missing}; echo never",
    "strict mode and a trap": "trap 'echo bye' EXIT; set -e; echo a | cat; eval 'if then'; echo never",
    "line numbers": "echo $LINENO\n\necho $LINENO | cat\nnope_here",
    "looks like Codex": "echo exec 'api-0' -c 'app'; env | grep -c REFLEXE",
    "a heredoc without an end": "echo x | cat; cat <<E\nhello",
    "a backslash at the end": "echo x | cat; echo y \\\n",
    "a DEBUG trap": "trap 'echo +' DEBUG; echo a | cat; x=1; echo b",
}


def test_launch_lines(shell, machine):
    failing = "pytest -q 2>&1 | tail -1"
    for harness, line in launch_lines(shell, machine).items():
        native, layered = machine.run(line(failing), layer=False), machine.run(line(failing))
        notes = [note.decode() for note in NOTE.findall(layered[2])]
        check(f"{shell}, {harness}: one note", notes == ['"pytest -q" exited with 1, the pipe returned 0 (exit codes: 1 0)'], layered)
        check(f"{shell}, {harness}: same output and code", native[:2] == layered[:2] and native[2] == NOTE.sub(b"", layered[2]), (native, layered))
        check(f"{shell}, {harness}: silent when healthy", machine.notes(line(failing), CODE="0") == [])
        ask = "echo ${ZDOTDIR-none} ${BASH_ENV-none} ${REFLEXE_USER_ZDOTDIR-none}"
        check(f"{shell}, {harness}: the variables are given back", machine.run(line(ask))[1] == b"none none none\n", machine.run(line(ask)))


def test_load(shell, machine):
    """The routes without variables: the session file that the hook of the plugin writes, and the prefix of Pi."""
    session, home = machine.folder / "session-env", machine.folder / "new-home"
    hook = {"CLAUDE_PLUGIN_ROOT": str(machine.root), "CLAUDE_ENV_FILE": str(session), "REFLEXE_HOME": str(home)}
    for _ in range(2):
        code = machine.run(["sh", str(ROOT / "hooks/session-start")], layer=False, **hook)
        check(f"{shell}: the hook is silent", code == (0, b"", b""), code)
    load = session.read_text()
    check(f"{shell}: the hook writes one line", load.count("\n") == 1, load)
    failing = "pytest -q 2>&1 | tail -1"
    for route, text in (("plugin", f"{load} true && eval {quote(failing)} < /dev/null"), ("prefix", load + failing)):
        done = machine.run([shell, "-c", text], layer=False, REFLEXE_HOME=str(home))
        notes = [note.decode() for note in NOTE.findall(done[2])]
        check(f"{shell}, {route}: one note", notes == ['"pytest -q" exited with 1, the pipe returned 0 (exit codes: 1 0)'], done)
        check(f"{shell}, {route}: same output and code", done[:2] == (0, b"end\n"), done)
        healthy = machine.run([shell, "-c", text], layer=False, REFLEXE_HOME=str(home), CODE="0")
        check(f"{shell}, {route}: silent when healthy", healthy == (0, b"end\n", b""), healthy)
    check(f"{shell}: the journal works from the plugin", len((home / "journal.tsv").read_text().splitlines()) == 2)
    shutil.rmtree(machine.root)
    done = machine.run([shell, "-c", load + "echo ok"], layer=False)
    check(f"{shell}: a session survives the removal of the plugin", done == (0, b"ok\n", b""), done)


def test_speaks(shell, machine):
    lines = launch_lines(shell, machine)
    for harness in ("Claude Code", "Goose, Cline, OpenCode"):
        for command, named in SPEAKS.items():
            if "|&" in command and shell == "bash" and b"." not in machine.run([shell, "-c", "echo . |& cat"], layer=False)[1]:
                continue  # bash 3.2 does not know |&
            notes = machine.notes(lines[harness](command))
            wanted = [] if named is None else [f'"{named}"']
            check(f"{shell}, {harness}: {command!r}", [note.split(" exited")[0] for note in notes] == wanted, notes)
        for command in HEALTHY:
            notes = machine.notes(lines[harness](command), CODE="0")
            check(f"{shell}, {harness}: healthy, {command!r}", notes == [], notes)
    # Two failures in a row leave the same codes, and so do a function, a condition or an assignment after one failure.
    two, one = "npm run lint | tail -5; npm test | tail -20", ("x=1", "[[ -f nope ]]", "g() { :; }; g", "f() { false | true; }; f")
    after = {two: 2, "for i in 1 2; do pytest | tail -$i; done": 2, "nvm() { false | true; }; nvm; pytest | tail -1": 1,
             **{f"{other}; pytest | tail -1; {other}": 1 for other in one}}
    for harness in ("Claude Code", "Goose, Cline, OpenCode"):
        for command, wanted in after.items():
            notes = machine.notes(lines[harness](command))
            check(f"{shell}, {harness}: {wanted} in {command!r}", len(notes) == wanted, notes)
    # `&&` after the pipe: bash sees it, zsh only fires at the end of the list, where the codes are gone.
    for command in ("pytest | tail -1 && echo next", "nvm() { false | true; }; nvm && pytest | tail -1"):
        seen = machine.notes([shell, "-c", command])
        check(f"{shell}: {command!r}", len(seen) == (shell == "bash"), seen)
    machine.state("checks.tsv", "test\tmytool\n")
    check(f"{shell}: a check added by the user", len(machine.notes([shell, "-c", "mytool | tail -1"])) == 1)
    machine.state("checks.tsv")


def test_loops(shell, machine):
    """Whatever the number of turns: one reading of the text per size of pipe, and 20 notes at most."""
    calls, awk = machine.folder / "calls", os.environ.get("REFLEXE_TEST_AWK") or shutil.which("awk")
    machine.tool("awk", f'echo x >>{calls}\nexec {awk} "$@"')
    loops = {"for i in $(seq 30); do pytest | tail -$i; done": (20, 2),
             "for i in $(seq 30); do false | tail -$i; done; pytest | tee log | tail -1": (1, 3)}
    for command, wanted in loops.items():
        calls.write_text("")
        notes = machine.notes([shell, "-c", command])
        readings = calls.read_text().count("x")
        check(f"{shell}: {command!r}", (len(notes), readings) == wanted, (len(notes), readings))


def test_same_as_native(shell, machine):
    lines = launch_lines(shell, machine)
    for harness in ("Claude Code", "Goose, Cline, OpenCode"):
        for name, command in CASES.items():
            # The second form opens with a healthy check: the layer is armed for the whole command.
            for armed, text in (("idle", command), ("armed", "pytest | tail -1\n" + command)):
                native, layered = (machine.run(lines[harness](text), layer=layer, CODE="0") for layer in (False, True))
                if shell == "bash" and armed == "armed":
                    # Known limit: bash signs its messages with the file of the layer, and bash 5 counts lines from there.
                    native, layered = ((*done[:2], SIGNATURE.sub(rb"bash: \2", done[2])) for done in (native, layered))
                check(f"{shell}, {harness}, {armed}: {name}", native == layered, (native, layered))


def test_gate(shell, machine):
    machine.state("gate", "")
    code, output, errors = machine.run([shell, "-c", "pytest | tail -1"])
    check(f"{shell}, gate: the pipe returns the code of the check", code == 1 and output == b"end\n", (code, output))
    check(f"{shell}, gate: the note says so", b"now returns it" in errors, errors)
    check(f"{shell}, gate: && stops", b"next" not in machine.run([shell, "-c", "pytest | tail -1 && echo next"])[1])
    check(f"{shell}, gate: healthy", machine.run([shell, "-c", "pytest | tail -1 && echo next"], CODE="0") == (0, b"end\nnext\n", b""))
    hidden = ("if x=$(false | cat); then echo yes; fi", "f() { false | cat; }; f && echo yes", "cat <(false | cat; echo $?)",
              "echo 'false | cat && echo yes' >pipe.sh; . ./pipe.sh")
    for command in ("cat-nothing | cat", "cat-nothing | cat; pytest | tail -1", "yes | head -1", "pytest | head -1",
                    *(f"pytest | tail -1; {other}" for other in hidden)):
        native, layered = (machine.run([shell, "-c", command], layer=layer) for layer in (False, True))
        check(f"{shell}, gate: {command!r} stays as it is", native[:2] == layered[:2], (native, layered))
    machine.state("gate")


def test_switches_and_breakage(shell, machine):
    command = [shell, "-c", "echo a | cat; pytest | tail -1; exit 3"]
    native = machine.run(command, layer=False)
    machine.state("off", "")
    check(f"{shell}: the off file", machine.run([shell, "-c", "pytest | tail -1"])[2] == b"")
    machine.state("off")

    layer = machine.root / "shell"
    file = layer / ("status.zsh" if shell == "zsh" else "bash")
    breakages = {
        "check.awk missing": lambda: (layer / "check.awk").unlink(),
        "checks.tsv is junk": lambda: (layer / "checks.tsv").write_bytes(os.urandom(5000)),
        "layer missing": file.unlink,
        "layer empty": lambda: file.write_text(""),
        "layer cut in half": lambda: file.write_text(file.read_text()[:1500]),
        "folder missing": lambda: shutil.rmtree(layer),
    }
    for name, damage in breakages.items():
        damage()
        broken = machine.run(command)
        check(f"{shell}, {name}: same output and code", broken[:2] == native[:2], (native, broken))
        shutil.rmtree(layer, ignore_errors=True)
        shutil.copytree(ROOT / "shell", layer)


def test_user_files(shell, machine):
    own = machine.folder / "own"
    own.mkdir(exist_ok=True)
    for name in (".zshenv", "env"):
        (own / name).write_text("echo startup-$X; export MINE=1; own() { echo fn; }\n")
    user = {"ZDOTDIR": str(own), "BASH_ENV": "$HOME/../own/env", "X": "1"}
    for harness, line in launch_lines(shell, machine).items():
        words = line("own | cat; echo $MINE $ZDOTDIR $BASH_ENV; bash -c :; zsh -c :")
        native, layered = machine.run(words, layer=False, **user), machine.run(words, **user)
        check(f"{shell}, {harness}: the user's startup file, once, and their variables", native == layered, (native, layered))


def test_patches(shell, machine):
    machine.state("active/zsh-glob.zsh", (ROOT / "traps/zsh-glob.zsh").read_text())
    machine.state("active/broken.sh", "return 7\n")
    done = machine.run([shell, "-c", "echo reflexe-none-*"])
    check(f"{shell}: an active patch is loaded, a failing one costs nothing", done == (0, b"reflexe-none-*\n", b""), done)
    shutil.rmtree(machine.home / ".reflexe/active")


def test_journal(shell, machine):
    machine.state("journal.tsv", "")
    machine.run([shell, "-c", "SECRET=hunter2 pytest --token abc | tail -1"])
    line = (machine.home / ".reflexe/journal.tsv").read_text()
    check(f"{shell}: the journal holds no text of the command", re.fullmatch(rf"\S+Z\t{shell}\ttest\t1 0\n", line), line)
    for harness, line in launch_lines(shell, machine).items():
        for home, written in ((machine.folder / "nothing-yet", True), ("/dev/null/no-folder", False)):
            words = line("set -e; pytest | tail -1; echo still here")
            native, layered = (machine.run(words, layer=layer, REFLEXE_HOME=str(home)) for layer in (False, True))
            same = native[:2] == layered[:2] and native[2] == NOTE.sub(b"", layered[2])
            check(f"{shell}, {harness}: set -e, journal in {home}", same and NOTE.search(layered[2]), (native, layered))
            check(f"{shell}, {harness}: the journal, {written}", Path(home, "journal.tsv").is_file() == written)


def run_test(job):
    shell, test = job
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        test(shell, Machine(folder))


if __name__ == "__main__":
    shells = [shell for shell in ("zsh", "bash") if shutil.which(shell)]
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(run_test, [(shell, test) for test in tests for shell in shells]))
    print(f"layer: {sum(results)} of {len(results)} pass in {' and '.join(shells)}")
    sys.exit(not all(results) or len(shells) < 2)
