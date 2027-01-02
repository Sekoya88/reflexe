"""python3 tests/test_layer.py: the layer in every shell of this machine, launched the way each harness launches it.

Each command runs twice, in a bare shell and with the layer. Output and exit code must be equal, the note comes on top.
REFLEXE_TEST_AWK=/usr/bin/mawk runs the same checks with another awk. Words choose the tests: test_layer.py kept gate
"""
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from shlex import quote

ROOT = Path(__file__).resolve().parent.parent
NOTE = re.compile(rb"\[reflexe\] hidden failure: (.*?)(?:\. What it printed is in the full output: (.*))?\n")
SIGNATURE = re.compile(rb"(?m)^(\S*/bash|environment): ((eval: )?)line \d+: ")
SECONDS_MAX = 60  # A laptop with a load of 50 needs more than 20.
WINDOWS = sys.platform in ("msys", "cygwin")  # Its bash has no zsh next to it, and shows the rights of a file as 0644 whatever they are.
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
        for name in ("pytest", "vitest", "npm", "mise", "cargo", "blood", "deno", "git", "mytool", "cat-nothing"):
            # On Windows, a write to a reader that left is silent or ends in a message, depending on who is first.
            self.tool(name, '{ echo "$0: 1 failed" | sed "s#.*/##"\necho end; } 2>/dev/null\nexit "${CODE-1}"')
        # As Node does when its reader leaves: a healthy check that fails because of `| head`.
        self.tool("jest", "trap '' PIPE\nseq 50000 2>/dev/null || exit 120")
        self.tool("npx", 'exec "$@"')
        self.tool("uv", 'shift\nexec "$@"')
        self.tool("rtk", '[ "$1" = lint ] && exit 1\nshift\nexec "$@"')
        awk = os.environ.get("REFLEXE_TEST_AWK")
        if awk:
            self.tool("awk", f'exec {awk} "$@"')
        self.kept = self.folder / f"tmp/reflexe-{os.getuid()}"
        self.kept.parent.mkdir()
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
        env = {"PATH": self.path, "HOME": str(self.home), "TERM": "dumb", "SHLVL": "1", "LC_ALL": "C",
               "TMPDIR": f"{self.kept.parent}/", **extra}
        if layer:
            env["REFLEXE_PID"] = "1"
            for name, value in (("ZDOTDIR", "shell/zdot"), ("BASH_ENV", "shell/env.bash")):
                if name in env:
                    env["REFLEXE_USER_" + name] = env[name]
                env[name] = str(self.root / value)
        done = subprocess.run(words, input=stdin, capture_output=True, env=env, cwd=self.work, timeout=SECONDS_MAX)
        return done.returncode, done.stdout, done.stderr

    def notes(self, words, **extra):
        return [note.decode() for note, _ in NOTE.findall(self.run(words, **extra)[2])]


def named(errors):
    """The files that the notes name, as this Python writes them."""
    files = [file.decode() for _, file in NOTE.findall(errors) if file]
    return [Path(subprocess.check_output(["cygpath", "-u", file], text=True).strip() if WINDOWS else file) for file in files]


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
    "rtk proxy pytest -q | tail -1": "rtk proxy pytest -q",
    "rtk lint 2>&1 | tail -1": "rtk lint",  # What the hook of RTK makes of `npm run lint`, then of `npx eslint .`
    "rtk lint . 2>&1 | tail -1": "rtk lint .",
    # A test file that is started by its path: its name says what it is.
    "python3 tests/test_a.py 2>&1 | tail -1": "python3 tests/test_a.py",
    "python3 -I a_test.py | tail -1": "python3 -I a_test.py",
    "node --test src/a.test.mjs | tail -1": "node --test src/a.test.mjs",
    "node --test test/ | tail -1": "node --test test/",
    "node --import tsx --test --test-reporter=dot src/ | tail -1": "node --import tsx --test --test-reporter=dot src/",
    "node -r tsx --test src/ | tail -1": "node -r tsx --test src/",
    "node --require tsx --test src/ | tail -1": "node --require tsx --test src/",
    "node --loader tsx --test src/ | tail -1": "node --loader tsx --test src/",
    "node --experimental-loader tsx --test src/ | tail -1": "node --experimental-loader tsx --test src/",
    "node -C dev --test src/ | tail -1": "node -C dev --test src/",
    "node --conditions dev --test src/ | tail -1": "node --conditions dev --test src/",
    "node -- --test | tail -1": None,  # A file with this name.
    "node --test-reporter=dot serve.mjs | tail -1": None,
    "node --trace-warnings serve.mjs --test | tail -1": None,  # The option of a program.
    "bats checks/ | tail -1": "bats checks/",
    "npx tsx test.ts | tail -1": "npx tsx test.ts",
    "bash run-tests.sh | tail -1": "bash run-tests.sh",
    "./build_and_test | tail -1": "./build_and_test",
    "python3 latest.py | tail -1": None,
    "python3 -m json.tool test.json | tail -1": None,
    "node build.mjs a.test.mjs | tail -1": None,
    "sh -c 'test -f nope' | tail -1": None,
    "cat tests/test_a.py | tail -1": None,
    "cd . && npm run build 2>&1 | tail -20": "npm run build",
    "npm --workspace web test | tail -1": "npm --workspace web test",
    "mise run lint 2>&1 | tail -1": "mise run lint",
    "npm run -s test | tail -1": "npm run -s test",
    "uv run --frozen pytest | tail -1": "uv run --frozen pytest",
    "nice -n 10 pytest | tail -1": "nice -n 10 pytest",
    "npm run --workspace web verify | tail -1": "npm run --workspace web verify",
    "npm run compile | tail -1": "npm run compile",
    "npm run format:check | tail -1": "npm run format:check",
    "cargo fmt --all -- --check | tail -1": "cargo fmt --all -- --check",
    "deno lint missing.ts | tail -1": "deno lint missing.ts",
    "deno check missing.ts | tail -1": "deno check missing.ts",
    "deno --quiet lint missing.ts | tail -1": "deno --quiet lint missing.ts",
    "deno --quiet check missing.ts | tail -1": "deno --quiet check missing.ts",
    "deno -q lint missing.ts | tail -1": "deno -q lint missing.ts",
    "deno -q check missing.ts | tail -1": "deno -q check missing.ts",
    "deno -q --log-level info check main.ts | tail -1": "deno -q --log-level info check main.ts",
    "deno -qLinfo lint main.ts | tail -1": "deno -qLinfo lint main.ts",
    "deno --quiet run main.ts | tail -1": None,
    "deno --log-level check main.ts | tail -1": None,
    "deno --env-file=\"has lint word\" run main.ts | tail -1": None,
    "blood test -k sum | tail -1": "blood test -k sum",
    "blood check | tail -1": "blood check",
    "blood lint | tail -1": "blood lint",
    "blood build | tail -1": "blood build",
    "npm run -s dev | tail -1": None,
    "mise run fmt | tail -1": None,
    "cargo fmt | tail -1": None,
    "blood run main | tail -1": None,
    "if pytest | tail -1; then echo green; fi": "pytest",
    "echo 'a | b' | cat; pytest | tail -1": None,  # Two pipes of the same size: it could be either.
    "echo a | cat | cat; pytest | tail -1": "pytest",
    "pytest # why | not\ntrue": None,
    "echo 'pytest | tail'": None,
    "cat <<'E' | tail -1\npytest | tail\nE": None,
    "cat >a.py <<'E'\nx = 1\nE\npytest | tail -1": "pytest",
    'cat >a.py <<"E"\nit\'s\nE\npytest | tail -1': "pytest",
    "cat >a.py <<\\E\n\"\nE\npytest | tail -1": "pytest",
    "cat >a.py <<-'E' && pytest | tail -1\n\tpytest | head\n\tE": "pytest",
    "cat-nothing | tail -1": None,
    "pytest | head -1": "pytest",
    "pytest 2>&1 | grep -q end": "pytest",
    "pytest | grep end | head -1": "pytest",
    "pytest | command head -1": None,  # Not the plain word: nobody keeps its input, and it can stop the check.
    "pytest | sed 1q": None,
    "git push | head -1": None,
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
# Each name, and each way to start one. `check.awk` alone answers for all of them at once.
STARTED = """
npx -y vitest run
npx --no-install tsc --noEmit
npx -p typescript tsc
npm exec --no -- vitest
bunx --bun vitest run
bun x vitest
yarn exec jest
pnpm vitest run
pnpm --filter web vitest run
pnpm --filter web exec vitest run
pnpm --filter web dlx vitest run
uv run --frozen pytest -q
uv run --with x pytest
uvx ruff check
uvx --from pytest pytest
python -u -m pytest
.venv/bin/python -X dev -m pytest
nice -n 10 pytest
env -u HOME pytest
sudo -E pytest
time -p pytest
nohup pytest
timeout 60 npx -y vitest run
docker compose run --rm -e A=1 app pytest -q
docker compose run app npm test
composer test
composer run-script test:unit
bazel test //...
R CMD check pkg.tar.gz
nix flake check
npx svelte-check
pnpm astro check
vendor/bin/phpstan analyse
tools/deno check main.ts
tools/deno lint main.ts
command deno --quiet check main.ts
tools/deno -q lint main.ts
deno --quiet=true --log-level=info check main.ts
deno --quiet=false lint main.ts
deno -qq check main.ts
deno --log-level info lint main.ts
deno -L info check main.ts
deno -L=info lint main.ts
deno -Linfo check main.ts
deno -qLinfo lint main.ts
deno -qqL=trace check main.ts
bundle exec rubocop
npx stylelint a.css
actionlint
yamllint .
npx markdownlint-cli2 a.md
npx knip
detekt
ktlint
staticcheck ./...
""".split("\n")[1:-1]
NOT_STARTED = """
command -v pytest
python3 a.py -m pytest
python3 -m json.tool
php a.php
php -l phpunit.php
npx create-app jest
pnpm why vitest
pnpm list eslint
yarn why jest
yarn dev
bun run dev
uvx cowsay hi
uv pip list
docker compose up app
docker compose logs pytest
docker compose run --rm app bash
composer install
bazel build //...
R CMD INSTALL .
nix flake show
npx astro build
cat phpstan.neon
deno run main.ts
deno --quiet run main.ts
deno -q --log-level=info run main.ts
deno --log-level check main.ts
deno --log-level error lint main.ts
deno -qL info check main.ts
deno -q=true check main.ts
deno --unknown lint main.ts
deno --env-file=check run main.ts
deno --env-file="has lint word" run main.ts
git log --grep knip
""".split("\n")[1:-1]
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
        notes = [note.decode() for note, _ in NOTE.findall(layered[2])]
        check(f"{shell}, {harness}: one note", notes == ['"pytest -q" failed with exit code 1, and the pipe hid it'], layered)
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
    nowhere = machine.run(["sh", str(ROOT / "hooks/session-start")], layer=False, **{**hook, "CLAUDE_ENV_FILE": ""})
    check(f"{shell}: the hook does nothing without a session file", nowhere == (0, b"", b""), nowhere)
    load = session.read_text()
    check(f"{shell}: the hook writes one line", load.count("\n") == 1, load)
    failing = "pytest -q 2>&1 | tail -1"
    for route, text in (("plugin", f"{load} true && eval {quote(failing)} < /dev/null"), ("prefix", load + failing)):
        done = machine.run([shell, "-c", text], layer=False, REFLEXE_HOME=str(home))
        notes = [note.decode() for note, _ in NOTE.findall(done[2])]
        check(f"{shell}, {route}: one note", notes == ['"pytest -q" failed with exit code 1, and the pipe hid it'], done)
        check(f"{shell}, {route}: same output and code", done[:2] == (0, b"end\n"), done)
        healthy = machine.run([shell, "-c", text], layer=False, REFLEXE_HOME=str(home), CODE="0")
        check(f"{shell}, {route}: silent when healthy", healthy == (0, b"end\n", b""), healthy)
    check(f"{shell}: the journal works from the plugin", len((home / "journal.tsv").read_text().splitlines()) == 2)
    # An agent can bring its own grep, and the layer keeps it aside. Kept twice, it would call itself without end: look before running it.
    own = machine.folder / "own"
    own.write_text('grep() { command grep "$@"; }\nlook() { typeset -f __reflexe_grep; }\n')
    three = f". {own}; {load.replace(chr(10), '; ') * 3}\n"
    kept = machine.run([shell, "-c", three + "if false; then pytest | grep end; fi; look"], layer=False, REFLEXE_HOME=str(home))
    once = b"command grep" in kept[1] and b"__reflexe_reads" not in kept[1]
    check(f"{shell}: loaded three times, the grep of the agent is kept once", once, kept)
    for reader in ("tail -1", "grep end") if once else ():
        for text in (f"pytest -q 2>&1 | {reader}", f"eval {quote(f'pytest -q 2>&1 | {reader}')}"):
            done = machine.run([shell, "-c", three + text], layer=False, REFLEXE_HOME=str(home))
            check(f"{shell}: loaded three times, {text}", done[:2] == (0, b"end\n") and len(NOTE.findall(done[2])) == 1 and not NOTE.sub(b"", done[2]), done)
    # A session that goes on after an update: the lines of the older versions leave, those of the person stay.
    old, theirs = [load.replace(str(machine.root), f"/old/reflexe/{version}") for version in (1, 2)], load.replace(str(machine.root), "/their/plugin")
    session.write_text("export A=1\n" + "".join(old) + theirs + "export B=2")
    for _ in range(2):
        code = machine.run(["sh", str(ROOT / "hooks/session-start")], layer=False, **hook)
        check(f"{shell}: one line after an update", (code, session.read_text()) == ((0, b"", b""), "export A=1\n" + theirs + "export B=2\n" + load), session.read_text())
    shutil.rmtree(machine.root)
    done = machine.run([shell, "-c", load + "echo ok"], layer=False)
    check(f"{shell}: a session survives the removal of the plugin", done == (0, b"ok\n", b""), done)


def test_starts(shell, machine):
    text = "".join(f"{command} | tail -1\n" for command in [*NOT_STARTED, *STARTED])
    words = ["awk", "-v", "codes=list", "-f", str(machine.root / "shell/check.awk"), str(machine.root / "shell/checks.tsv"), "-"]
    seen = [line.split("\t")[2] for line in machine.run(words, layer=False, stdin=text.encode())[1].decode().splitlines()]
    check("each name, and each way to start it", seen == STARTED, sorted(set(seen) ^ set(STARTED)))


def test_speaks(shell, machine):
    lines = launch_lines(shell, machine)
    for harness in ("Claude Code", "Goose, Cline, OpenCode"):
        for command, named in SPEAKS.items():
            if "|&" in command and shell == "bash" and b"." not in machine.run([shell, "-c", "echo . |& cat"], layer=False)[1]:
                continue  # bash 3.2 does not know |&
            notes = machine.notes(lines[harness](command))
            wanted = [] if named is None else [f'"{named}"']
            check(f"{shell}, {harness}: {command!r}", [note.split(" failed with")[0] for note in notes] == wanted, notes)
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
    # The trap of zsh only fires at the end of a list, where the codes are gone: there, the last reader of the pipe tells.
    lists = {"pytest | tail -1 && echo next": 1, "pytest | tail -1 || echo no": 1, "pytest | grep end && x=1; echo": 1,
             "pytest | tail -1 && npm test | tail -1": 2, "npm test | tail -1 && pytest | tail -1 && echo next": 2,
             "pytest | tail -1 && echo next; x=1": 1, "for d in a b; do pytest $d | tail -1; done": 2,
             "set -e; pytest | tail -1 && echo next": 1, "set -o pipefail; pytest | tail -1 && echo next": 0,
             "pytest | grep nothing && echo next": 0, "pytest | tail -1 && echo next; echo a | cat": 0,
             # Limits of zsh: a last reader that is no function, and a function in the text.
             "pytest | wc -l && echo next": shell == "bash", "pytest | tee log | tail -1 && echo next": shell == "bash",
             "nvm() { false | true; }; nvm && pytest | tail -1": shell == "bash"}
    for harness in ("Claude Code", "Goose, Cline, OpenCode"):
        for command, wanted in lists.items():
            native, layered = (machine.run(lines[harness](command), layer=layer) for layer in (False, True))
            notes = NOTE.findall(layered[2])
            check(f"{shell}, {harness}: {int(wanted)} in {command!r}", len(notes) == wanted, layered)
            check(f"{shell}, {harness}: {command!r}, same output and code",
                  (native[:2], native[2]) == (layered[:2], NOTE.sub(b"", layered[2])), (native, layered))
    # A function of the person leaves the same codes just before the check.
    seen = machine.notes(lines["Claude Code"]("helper && pytest | tail -1"))
    check(f"{shell}: after a function of the person", len(seen) == 1, seen)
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


KEPT = {  # What the agent wrote, and what the copy holds. None: the note names no file.
    "pytest | tail -1": "pytest: 1 failed\nend\n",
    "pytest | head -1": "pytest: 1 failed\nend\n",
    "pytest | head -n 1": "pytest: 1 failed\nend\n",
    "pytest | grep -v failed": "pytest: 1 failed\nend\n",
    "pytest | grep -A 1 -e fail | tail -1": "pytest: 1 failed\nend\n",
    "pytest | tail -1 && echo next": "pytest: 1 failed\nend\n",
    "pytest | tail -1; tail -1 notes.txt": None,
    "CODE=0 pytest | tail -1; pytest -x | cat; : | : | pytest": None,  # That copy is the one of another run.
    "pytest | tail -20": None,  # The reader shows it all.
    "pytest | tail -n 2": None,
    "pytest | tail": None,
    "pytest | sort": None,
    "pytest | command tail -1": None,
    "pytest | grep -r end notes.txt": None,
    "t() { tail -1; }; pytest | tail -1": None,
}


def test_kept(shell, machine):
    """The note names a file that holds what the reader threw away, and nothing else is left behind."""
    (machine.work / "notes.txt").write_text("a\nend\n")
    for harness, line in launch_lines(shell, machine).items():
        for command, wanted in KEPT.items():
            native, layered = machine.run(line(command), layer=False), machine.run(line(command))
            files = named(layered[2])
            name = f"{shell}, {harness}: {command!r}"
            check(f"{name}, same output and code", native[:2] == layered[:2] and native[2] == NOTE.sub(b"", layered[2]), (native, layered))
            check(f"{name}, the copy", [file.is_file() and file.read_text() for file in files] == ([] if wanted is None else [wanted]), layered)
            check(f"{name}, nothing else is left", set(machine.kept.glob("*")) == set(files), list(machine.kept.glob("*")))
            check(f"{name}, for this person only", WINDOWS or all(file.is_file() and file.stat().st_mode & 0o777 == 0o600 for file in files))
            for file in files:
                file.unlink(missing_ok=True)
            machine.run(line(command), CODE="0")
            check(f"{name}, a healthy check leaves no file", not list(machine.kept.glob("*")), list(machine.kept.glob("*")))
    check(f"{shell}: the folder is closed to others", WINDOWS or machine.kept.is_dir() and machine.kept.stat().st_mode & 0o777 == 0o700)


def test_kept_for_opencode(shell, machine):
    """OpenCode opens one folder outside the project, and makes it when it starts. On a shared machine, another person can make it first."""
    folder, elsewhere = machine.kept.parent / "opencode", machine.kept.parent / "elsewhere"
    elsewhere.mkdir()
    for state, wanted in (("missing", machine.kept), ("a link", machine.kept), ("ready", folder / machine.kept.name)):
        if state == "a link":
            folder.symlink_to(elsewhere)
        elif state == "ready":
            folder.unlink()
            folder.mkdir()
        errors = machine.run([shell, "-c", "pytest | tail -1"], OPENCODE="1")[2]
        files = named(errors)
        check(f"{shell}: the copy for OpenCode, its folder is {state}",
              [(file.parent, file.read_text()) for file in files] == [(wanted, "pytest: 1 failed\nend\n")], errors)


def test_kept_on_windows(shell, machine):
    """/tmp is a place of the bash of Git. The other tools of an agent, its Read tool first, only open C:/..."""
    for system in ("msys", "cygwin"):
        for tool, before in ('[ "$1" = -ml ] && echo "C:$2"', "C:"), ("echo broken; exit 1", ""):
            machine.tool("cygpath", tool)
            errors = machine.run([shell, "-c", f"OSTYPE={system}; pytest | tail -1"])[2].decode()
            check(f"{shell}, {system}: the note names a file that Windows knows", f"full output: {before}{machine.kept}/" in errors, errors)


def test_kept_too_early(shell, machine):
    """A busy machine: the check and its copy are over before the shell starts the last member of the pipe."""
    machine.state("active/slow.bash", "__reflexe_watch+='\n[[ $BASH_COMMAND != tail* || -n $LATE ]] || { LATE=1; until [[ -e $__reflexe_kept || $SECONDS -gt 9 ]]; do :; done; }'")
    for harness, line in launch_lines(shell, machine).items():
        for command in ("pytest | grep 'fail\\|end' | tail -1", "pytest \\\n  | grep fail \\\n  | tail -1", "pytest | \\\n  grep fail | \\\n  tail -1"):
            done = machine.run(line(command))
            notes = [bool(file) and Path(file.decode()).read_text() for _, file in NOTE.findall(done[2])]
            check(f"{shell}, {harness}: {command!r}, a copy that is there too early", notes == ["pytest: 1 failed\nend\n"], done)


def test_kept_limits(shell, machine):
    machine.tool("ruff", 'printf "bytes \\001\\377\\r\\n"; seq 200000; exit "${CODE-1}"')
    machine.tool("tsc", 'seq 1200000; exit "${CODE-1}"')
    copy = lambda command, **extra: [Path(file.decode()) for _, file in NOTE.findall(machine.run([shell, "-c", command], **extra)[2]) if file]
    numbers = "".join(f"{number}\n" for number in range(1, 200001)).encode()
    files = copy("ruff check | tail -1")
    check(f"{shell}: every byte is there", files and files[0].read_bytes() == b"bytes \x01\xff\r\n" + numbers, files)
    files = copy("tsc | tail -1")
    size = files[0].stat().st_size if files else 0
    check(f"{shell}: 5 MB at most, and the copy says so", 5_000_000 < size < 5_000_200 and b"[reflexe]" in files[0].read_bytes()[-200:], size)
    machine.kept.mkdir(exist_ok=True)
    for turn in range(25):
        (machine.kept / f"1-{turn}.txt").write_text("old")
        os.utime(machine.kept / f"1-{turn}.txt", (turn, turn) if turn < 3 else (time.time() - 60 + turn,) * 2)
    files = copy("pytest | tail -1; npm test | tail -1")
    left = list(machine.kept.glob("*"))
    check(f"{shell}: two notes, two copies", len(files) == 2 and all(file.exists() for file in files), files)
    check(f"{shell}: 20 files at most, one day at most", len(left) == 20 and machine.kept / "1-0.txt" not in left, left)
    files = copy("pytest | tail -1 && npm test | tail -1")
    texts = [file.read_text().split(":")[0] for file in files]
    check(f"{shell}: in a list, each note has its own copy", texts == ["pytest", "npm"], texts)
    machine.tool("mypy", "echo 1; echo 2; exec >&-; sleep 0.2; exit 5")
    notes = machine.notes([shell, "-c", "mypy | tail -1 && echo next"])
    check(f"{shell}: a check that ends after its output", notes == ['"mypy" failed with exit code 5, and the pipe hid it'], notes)
    # A reader that has left gives the check 30 seconds, not one more.
    machine.tool("vitest", "trap 'echo stopped >&2; exit 1' PIPE\nwhile :; do echo x; sleep 0.05; done")
    started = time.monotonic()
    done = machine.run([shell, "-c", "vitest | head -1"], REFLEXE_TEST_SECONDS="1")
    check(f"{shell}: a check without an end is stopped", done[1] == b"x\n" and time.monotonic() - started < 25, done)
    check(f"{shell}: and it leaves no copy", not NOTE.search(done[2]) and not list(machine.kept.glob("*.txt.*")), done)
    # The longest text that is watched: bash 3.2 would take 30 seconds to rewrite it.
    started = time.monotonic()
    machine.run([shell, "-c", "pytest | tail -1; : " + "a b " * 4900], CODE="0")
    check(f"{shell}: a long command is not slower", time.monotonic() - started < 10, time.monotonic() - started)
    # Where the copy cannot be written, the reader works as if nobody was there.
    for blocked in ("/dev/null", str(machine.folder / "a link")):
        if blocked != "/dev/null":
            Path(blocked).mkdir()
            Path(blocked, machine.kept.name).symlink_to(machine.kept)
        done = machine.run([shell, "-c", "pytest | tail -1; pytest | head -1"], TMPDIR=blocked)
        check(f"{shell}: no copy in {blocked}", done[:2] == (0, b"end\npytest: 1 failed\n") and b"full output" not in done[2], done)
    machine.tool("perl", "exit 9")
    done = machine.run([shell, "-c", "pytest | tail -1"], TMPDIR=str(machine.home))
    check(f"{shell}: no copy with a broken perl", done[:2] == (0, b"end\n") and b"full output" not in done[2], done)


def test_gate(shell, machine):
    machine.state("gate", "")
    code, output, errors = machine.run([shell, "-c", "pytest | tail -1"])
    check(f"{shell}, gate: the pipe returns the code of the check", code == 1 and output == b"end\n", (code, output))
    check(f"{shell}, gate: the note says so", b"now returns it" in errors, errors)
    code, output, errors = machine.run([shell, "-c", "pytest | tail -1 && echo next"])
    check(f"{shell}, gate: && stops, and one note says it", (code, output, errors.count(b"now returns it")) == (1, b"end\n", 1), (output, errors))
    check(f"{shell}, gate: healthy", machine.run([shell, "-c", "pytest | tail -1 && echo next"], CODE="0") == (0, b"end\nnext\n", b""))
    for command in ("pytest | grep absent | tail -1", "pytest | tail -5 | grep absent | wc -l && echo next", "pytest | grep -v e | sort"):
        bare, layered = (machine.run([shell, "-c", command], layer=layer, CODE="0") for layer in (False, True))
        check(f"{shell}, gate: {command!r} is healthy and stays so", bare == layered, (bare, layered))
        (native, *_), (code, _, errors) = (machine.run([shell, "-c", command], layer=layer) for layer in (False, True))
        told = int(shell != "zsh" or "&&" not in command)  # zsh loses the codes of `| wc -l && next`: section 11 of the specification.
        check(f"{shell}, gate: {command!r} keeps its code when red, notes {told}", (code, errors.count(b"hidden failure")) == (native, told), (native, code, errors))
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


def test_trial(shell, machine):
    """The coin flip: the silent half does all its work and says nothing, and a session keeps its half."""
    command, journal = "pytest | tail -1", machine.home / ".reflexe/journal.tsv"

    def caught(words=(shell, "-c", command), **extra):
        journal.unlink(missing_ok=True)
        done = machine.run(words, **extra)
        return done, journal.read_text() if journal.exists() else ""

    native = machine.run([shell, "-c", command], layer=False)
    machine.state("trial", "")
    done, line = caught()
    check(f"{shell}, trial: an agent without a session id keeps its note", NOTE.search(done[2]) and re.fullmatch(rf"\S+\t{shell}\ttest\t1 0\n", line), (done, line))
    halves = {}
    for variable in ("CLAUDE_CODE_SESSION_ID", "OPENCODE_SESSION_ID", "PI_SESSION_ID"):
        for number in range(6):
            name = f"0f8e-{number}"
            (code, output, errors), line = caught(**{variable: name})
            half = line.rstrip("\n").split("\t")[4:5]
            check(f"{shell}, trial: {variable}, the journal", re.fullmatch(rf"\S+Z\t{shell}\ttest\t1 0\t(note|silent)\t{name}\n", line), line)
            check(f"{shell}, trial: same output and code", (code, output) == native[:2], (code, output))
            check(f"{shell}, trial: {half} speaks or not", bool(NOTE.search(errors)) == (half == ["note"]) and (half == ["note"] or errors == native[2]), errors)
            check(f"{shell}, trial: a session keeps its half", halves.setdefault(name, half) == half, (halves, half))
    note, silent = (next(name for name, half in halves.items() if half == [wanted]) for wanted in ("note", "silent"))
    for file in machine.kept.glob("*"):
        file.unlink()
    for harness, line in launch_lines(shell, machine).items():
        words = line("pytest | tail -1; npm test | tail -1; env | grep -v '^_=' | sort")
        bare, (layered, written) = (machine.run(words, layer=False, CLAUDE_CODE_SESSION_ID=silent), caught(words, CLAUDE_CODE_SESSION_ID=silent))
        check(f"{shell}, {harness}: the silent half sees the bare shell, variables included", bare == layered, (bare, layered))
        check(f"{shell}, {harness}: the silent half writes the journal", written.count(f"\tsilent\t{silent}\n") == 2, written)
        check(f"{shell}, {harness}: the silent half names no file", not list(machine.kept.glob("*")), list(machine.kept.glob("*")))
    line = caught(CLAUDE_CODE_SESSION_ID="a\tb\nc d")[1]
    check(f"{shell}, trial: a strange id stays on one line", line.count("\n") == 1 and line.count("\t") == 5, line)
    machine.state("gate", "")
    codes = [machine.run([shell, "-c", command], CLAUDE_CODE_SESSION_ID=name)[0] for name in (note, silent)]
    check(f"{shell}, trial: gate changes the code of one half only", codes == [1, 0], codes)
    machine.state("gate")
    draw = 'while read -r CLAUDE_CODE_SESSION_ID; do . "$0"; echo "${__reflexe_draw%?${CLAUDE_CODE_SESSION_ID}}"; done'
    for kind, names in {"random": [str(uuid.UUID(int=random.Random(number).getrandbits(128), version=4)) for number in range(2_000)],
                        "in a row": [f"ses_{number}" for number in range(2_000)]}.items():
        drawn = machine.run([shell, "-c", draw, str(machine.root / "shell/trial.sh")], layer=False, stdin="\n".join([*names, ""]).encode())[1].split()
        # Three standard deviations of a fair coin.
        check(f"{shell}, trial: a fair coin, ids {kind}", len(drawn) == 2_000 and abs(drawn.count(b"silent") - 1_000) < 67, drawn.count(b"silent"))
    (machine.root / "shell/trial.sh").unlink(missing_ok=True)
    done, line = caught(CLAUDE_CODE_SESSION_ID=silent)
    check(f"{shell}, trial.sh missing: a note, as without a trial", NOTE.sub(b"", done[2]) == b"" and NOTE.search(done[2]) and line.count("\t") == 3, (done, line))
    machine.state("trial")
    done, line = caught(CLAUDE_CODE_SESSION_ID=silent)
    check(f"{shell}, no trial: no draw", NOTE.search(done[2]) and line.count("\t") == 3, (done, line))


def run_test(job):
    shell, test = job
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        test(shell, Machine(folder))


if __name__ == "__main__":
    shells = [shell for shell in ("zsh", "bash") if shutil.which(shell)]
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")
             and (not sys.argv[1:] or any(word in name for word in sys.argv[1:]))]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(run_test, [(shell, test) for test in tests for shell in shells]))
    print(f"layer: {sum(results)} of {len(results)} pass in {' and '.join(shells)}")
    sys.exit(not all(results) or len(shells) < 2 - WINDOWS)
