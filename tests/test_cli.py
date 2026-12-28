"""python3 tests/test_cli.py: bin/reflexe from a machine that has the traps, and from one that has none."""
import json
import os
import pty
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REFLEXE = str(ROOT / "bin/reflexe")
SECONDS_MAX = 60


def script(path, text):
    path.write_text(text)
    path.chmod(0o755)


def machine(folder):
    """A home, and a PATH where python and timeout are missing whatever this machine has."""
    home, tools = Path(folder, "home"), Path(folder, "tools")
    home.mkdir(), tools.mkdir()
    for name in ("sh", "bash", "zsh", "env", "awk", "sed", "head", "tail", "cat", "date", "dirname", "readlink", "mkdir", "cp", "perl",
                 "python3", "sleep", "true", "echo", "grep", "id", "rm", "mktemp", "chmod", "mv", "ln"):
        path = shutil.which(name)
        if path:
            (tools / name).symlink_to(os.path.realpath(path) if name == "python3" else path)
    for agent in ("claude", "opencode", "pi", "goose"):
        script(tools / agent, "#!/bin/sh\n")
    return {"HOME": str(home), "PATH": str(tools), "TERM": "dumb", "LC_ALL": "C"}


def reflexe(env, *words, cwd=None):
    done = subprocess.run([REFLEXE, *words], env=env, cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=SECONDS_MAX)
    return done.returncode, done.stdout + done.stderr


def in_terminal(env, *words, program=REFLEXE, typed="", at_question=lambda: None):
    pid, terminal = pty.fork()
    if pid == 0:
        os.execve(program, [program, *words], env)
    output = b""
    while True:
        try:
            part = os.read(terminal, 4096)
        except OSError:  # Linux says the program is gone with an error, macOS with an empty read.
            part = b""
        if not part:
            break
        output += part
        if output.endswith(b"[y/N] "):
            at_question()
            os.write(terminal, typed.encode())
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), output.decode()


def row(text, name, shell):
    return next(line for line in text.splitlines() if line.split()[:2] == [name, shell])


def test_doctor_then_fix():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        code, text = reflexe(env, "doctor")
        assert code == 0 and text.count("works") == 2, text
        assert reflexe(env, "report") == (0, "nothing caught yet\n"), "the canary of doctor is not a catch"
        own = Path(env["HOME"], ".reflexe/checks.tsv")
        own.parent.mkdir()
        own.write_text("test\t(\n")
        text = reflexe(env, "doctor")[1]
        assert text.count("DOES NOT WORK: no note") == 2, ("a file of the person that breaks the layer shows", text)
        own.unlink()
        assert f"PRESENT, fixed by: {REFLEXE} fix python" in row(text, "python", "bash"), text
        assert f"PRESENT, fixed by: {REFLEXE} fix zsh-glob" in row(text, "zsh-glob", "zsh"), text
        assert "Codex CLI" not in text, text
        for install in ("claude plugin marketplace add Sekoya88/reflexe && claude plugin install reflexe@sekoya88\n",
                        "opencode plugin reflexe@Sekoya88/reflexe --global\n", "pi install git:github.com/Sekoya88/reflexe\n"):
            assert f" {install}" in text and install in (ROOT / "README.md").read_text(), text
        assert f"{ROOT}/bin/reflexe run -- goose" in text, "reflexe is not in this PATH: the advice must work as it is printed"
        named = json.loads((ROOT / "package.json").read_text())["bin"]["reflexe"]
        for place, typed in (("npm/bin", "reflexe"), ("_npx/1/node_modules/.bin", "npx github:Sekoya88/reflexe")):
            link = Path(folder, place, "reflexe")
            link.parent.mkdir(parents=True)
            link.symlink_to(ROOT / named)
            text = reflexe({**env, "PATH": f"{link.parent}:{env['PATH']}"}, "doctor")[1]
            assert f"fixed by: {typed} fix python" in text and f" {typed} run -- goose" in text, (place, text)

        code, text = reflexe(env, "fix", "python")
        assert code == 1 and "in a terminal" in text, "an agent has no terminal: it must not turn on a patch"
        active = Path(env["HOME"], ".reflexe/active")
        assert not active.exists()
        for trap in ("python", "timeout", "zsh-glob"):
            code, text = in_terminal(env, "fix", trap)
            assert code == 0 and "to undo: remove" in text, text
        assert in_terminal(env, "fix", "nothing")[0] == 1
        assert "which trap" in in_terminal(env, "fix", "../traps/python")[1], "a name, never a path to a file that somebody wrote"
        assert reflexe(env, "doctor")[1].count("patched") == 5
        for shell in ("zsh", "bash"):
            code, text = reflexe(env, "run", "--", shell, "-c", "python -c 'print(6 * 7)'; timeout 5 echo in time; timeout 0.2 sleep 5")
            assert (code, text) == (124, "42\nin time\n"), (shell, code, text)


def test_setup():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        home = Path(env["HOME"], ".reflexe")
        code, text = reflexe(env, "setup")
        assert code == 1 and "in a terminal" in text and not home.exists(), "an agent has no terminal"
        code, text = in_terminal(env, "setup")
        assert code == 0 and text.count("to undo: remove") == 4 and (home / "end-check").exists(), text
        assert sorted(os.listdir(home / "active")) == ["python.sh", "timeout.sh", "zsh-glob.zsh"], text
        code, text = in_terminal(env, "setup")
        assert code == 0 and text.count("to undo: remove") == 1, ("what is on stays as it is", text)
        assert "end check on" in reflexe(env, "doctor")[1]


def test_codex():
    """The settings load the layer, and give a person their own variables back."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        config, own = Path(env["HOME"], ".codex/config.toml"), Path(folder, "own")
        config.parent.mkdir(), own.mkdir()
        (own / ".zshenv").write_text("export MINE=yes\n"), (own / "bash").write_text("export MINE=yes\n")
        env.update(ZDOTDIR=str(own), BASH_ENV=str(own / "bash"))
        config.write_text('model = "x"')
        code, text = reflexe(env, "codex")
        assert code == 0 and config.read_text() == 'model = "x"', "a person adds the lines, the command does not"
        head, table = text.split("\n[shell_environment_policy.set]\n")
        assert re.fullmatch(r"\n# Reflexe\. [^\n]+", head), "the first line may land behind the last one of the file"
        given = dict(re.fullmatch(r"(\w+) = '([^']+)'", one).groups() for one in table.splitlines())
        assert set(given) == {"ZDOTDIR", "BASH_ENV", "REFLEXE_USER_ZDOTDIR", "REFLEXE_USER_BASH_ENV"}, given
        for shell in ("zsh", "bash"):
            if not shutil.which(shell):
                continue
            done = subprocess.run([shell, "-c", f"echo $MINE $ZDOTDIR $BASH_ENV; '{REFLEXE}' canary | tail -1"], env={**env, **given},
                                  capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=SECONDS_MAX)
            assert done.stdout.startswith(f"yes {own} {own}/bash\n") and "[reflexe] hidden failure" in done.stdout + done.stderr, (shell, done)
        config.write_text('model = "x"' + text)
        assert reflexe(env, "codex") == (1, f"reflexe: already in {config}\n")
        config.write_text("[shell_environment_policy]\ninherit = 'core'\n")
        code, text = reflexe(env, "codex")
        assert code == 1 and "yourself:\nZDOTDIR = " in text, "TOML refuses the same table twice"
        for name in ("_npx/1/reflexe", "it's"):
            copy = Path(folder, name)
            shutil.copytree(ROOT / "bin", copy / "bin")
            done = subprocess.run([copy / "bin/reflexe", "codex"], env=env, capture_output=True, text=True, timeout=SECONDS_MAX)
            assert done.returncode == 1 and not done.stdout and done.stderr, "nothing may reach the file"


def test_fix_refuses():
    """A patch that repairs nothing here, and one for a machine without the trap."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, copy = machine(folder), Path(folder, "copy")
        shutil.copytree(ROOT / "bin", copy / "bin"), (copy / "traps").mkdir()
        (copy / "traps/useless.sh").write_text("# why: test\n# probe: no-such-program\n:\n")
        (copy / "traps/needless.sh").write_text("# why: test\n# probe: true\n:\n")
        (copy / "traps/half.sh").write_text('# why: test\n# probe: greet\n[ -n "${BASH_VERSION-}" ] || return 0\ngreet() { :; }\n')
        program = str(copy / "bin/reflexe")
        assert "does not repair" in in_terminal(env, "fix", "useless", program=program)[1]
        assert "already works" in in_terminal(env, "fix", "needless", program=program)[1]
        assert 'does not repair "greet" in zsh' in in_terminal(env, "fix", "half", program=program)[1], "the layer sources a patch, so return ends it"
        assert not Path(env["HOME"], ".reflexe/active").exists()


def test_what_the_night_left():
    """A model wrote this patch: nothing of it runs before a person has read it and said yes."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, ran = machine(folder), Path(folder, "ran")
        waiting, active = (Path(env["HOME"], ".reflexe", name) for name in ("candidates", "active"))
        waiting.mkdir(parents=True)
        patch, proof = waiting / "greet-loud.sh", waiting / "greet-loud.proof"
        written = f"# why: greet has \x1b[2Jno --loud here\n# probe: echo x >>{ran}; greet --loud\ngreet() {{ :; }}\n"
        patch.write_text(written)
        proof.write_text("cause: greet: unrecognized option\nfailures repaired: 3\nnow: \x1b[2Kerased\n")
        text = reflexe(env, "doctor")[1]
        assert f"{ROOT}/bin/reflexe fix greet-loud" in text and "no --loud here" in text and "\x1b" not in text and not ran.exists(), text
        assert reflexe(env, "fix", "greet-loud")[0] == 1, "an agent has no terminal"
        for path in ("../candidates/greet-loud", "../../.reflexe/candidates/greet-loud"):
            assert "which trap" in in_terminal(env, "fix", path)[1] and not ran.exists(), "a path must not go around the question"
        for typed in ("n\n", "\n", "yes please\n"):
            code, text = in_terminal(env, "fix", "greet-loud", typed=typed)
            assert code == 1 and patch.exists() and not active.exists() and not ran.exists(), (typed, code, text)
            assert "failures repaired: 3" in text and "greet() { :; }" in text and "\x1b" not in text, text
        other = Path(folder, "other")
        code, text = in_terminal(env, "fix", "greet-loud", typed="y\n", at_question=lambda: patch.write_text(f"{written}touch {other}\n"))
        assert code == 0 and "to undo: remove" in text and "no --loud here" in text.split("proven in")[1] and ran.exists(), text
        assert (active / patch.name).read_text() == written and not other.exists(), "what was read is what is on"
        assert not patch.exists() and proof.exists()
        assert "greet-loud" not in reflexe(env, "doctor")[1]


def test_a_version_that_nobody_has_seen():
    """Invented agents and versions: what each prints, what was seen of it, what doctor must say."""
    seen = "live, 1.9. lab, 2.0.3"
    agents = {
        "newer": ("echo 'newer 99.0 (beta)'", seen, "version 99.0, last seen 2.0.3 (lab): newer than what was seen, ask for the canary"),
        "same": ("echo same-cli 2.0.3-abc123", seen, "version 2.0.3, last seen 2.0.3 (lab): seen"),
        "earlier": ("echo 1.9", seen, "version 1.9, last seen 2.0.3 (lab): seen"),
        "older": ("echo v1.2.0.", seen, "version 1.2.0, last seen 2.0.3 (lab): older than what was seen, ask for the canary"),
        "ten": ("echo 1.10", "lab, 1.9", "version 1.10, last seen 1.9 (lab): newer than what was seen, ask for the canary"),
        "tenth": ("echo 1.1", "lab, 1.10", "version 1.1, last seen 1.10 (lab): older than what was seen, ask for the canary"),
        "new": ("echo 3.1", "read only", "version 3.1, never seen running: ask for the canary"),
        "noisy": ("echo 'warning 7.7' >&2; echo 2.0.3", seen, "version 2.0.3, last seen 2.0.3 (lab): seen"),
        "endless": ("while echo 'usage: endless 2.0.3'; do :; done", seen, "version 2.0.3, last seen 2.0.3 (lab): seen"),
        "page": ("i=0; while [ $i -lt 200 ]; do i=$((i+1)); echo 'usage: page [options]'; done", seen, None),
        "broken": ("echo 2.0.3; exit 1", seen, None),
        "mute": ("sleep 60 & echo $! >'PID'; wait", seen, None),
        "child": ("sleep 60 & echo 2.0.3", seen, None),
        "asks": ("read -r answer </dev/tty && echo 2.0.3", seen, None),
        **{f"mute{n}": ("sleep 60", seen, None) for n in range(8)},
    }
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, copy, tools = machine(folder), Path(folder, "copy"), Path(folder, "tools")
        shutil.copytree(ROOT / "bin", copy / "bin"), shutil.copytree(ROOT / "shell", copy / "shell"), (copy / "traps").mkdir()
        table = "agent\tprogram\tload\tevidence\n"
        for name, (body, evidence, _) in agents.items():
            script(tools / name, f'#!/bin/sh\necho x >"$HOME/written"\n[ "$*" = --version ] && [ -z "${{SECRET-}}" ] || exit 1\n{body.replace("PID", f"{folder}/pid")}\n')
            table += f"{name}\t{name}\treflexe run -- {name}\t{evidence}\n"
        (copy / "harnesses.tsv").write_text(table)
        # macOS may hold a new program for 8 seconds, the first time only. doctor waits 5, and a real agent has run before.
        for first in [subprocess.Popen([tools / name], env={**env, "HOME": folder}) for name in agents]:
            assert first.wait(SECONDS_MAX) == 1
        start = time.monotonic()
        code, text = in_terminal({**env, "SECRET": "x"}, "doctor", program=str(copy / "bin/reflexe"))
        # One after the other, the ten that never end take 50 seconds. A slow machine that asks them at once took 12.
        assert code == 0 and time.monotonic() - start < 30, (time.monotonic() - start, text)
        lines = text.splitlines()
        for name, (_, _, expected) in agents.items():
            at = next(number for number, line in enumerate(lines) if line.split()[:1] == [name])
            unknown = "version unknown, last seen 2.0.3 (lab): ask for the canary"
            assert lines[at + 1].strip() == (expected or unknown), (name, lines[at + 1])
        try:
            os.kill(int(Path(folder, "pid").read_text()), 0)
            raise AssertionError("what a mute agent started is still running")
        except (ProcessLookupError, FileNotFoundError):
            pass  # Killed, or stopped by the limit of doctor before it started anything, on a machine under load.
        assert not Path(env["HOME"], "written").exists(), "an agent writes in an empty home, never in the one of the person"


def test_canary_and_report():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        assert reflexe(env, "report") == (0, "nothing caught yet\n")
        for shell in ("zsh", "bash"):
            code, text = reflexe(env, "run", "--", shell, "-c", "reflexe canary | tail -1")
            assert code == 0 and '"reflexe canary" failed with exit code 1, and the pipe hid it' in text, text
        assert reflexe(env, "report")[1].startswith("2 hidden failures from 20")


def test_help():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        code, text = reflexe(env)
        assert code == 0 and text == reflexe(env, "--help")[1] == reflexe(env, "help")[1], text
        assert reflexe(env, "nothing") == (2, "reflexe: no command named nothing. This one lists them: reflexe help\n")
        commands = re.findall(r"^  ([a-z |]+)\) ", Path(REFLEXE).read_text().split("\ncase ${1-} in\n")[1], re.M)
        for command in " | ".join(commands).split(" | "):
            assert f"\n  reflexe {command}" in text, f"the help says nothing of {command}"


def test_demo():
    """The suite is invented, the layer is the real one, and the README shows what a person will see."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = {**machine(folder), "TMPDIR": folder}
        Path(env["HOME"], ".reflexe").mkdir()
        Path(env["HOME"], ".reflexe/off").touch()
        code, text = reflexe(env, "demo")
        assert code == 0, text
        without, with_layer = text.split("With Reflexe")
        assert "[reflexe]" not in without and "exit code: 0" in without, text
        assert 'hidden failure: "npm test" failed with exit code 1, and the pipe hid it' in with_layer and "exit code: 0" in with_layer, text
        kept = Path(re.search(r"full output: (\S+)", text)[1])
        assert "1 failed" in kept.read_text() and "1 failed" not in text, "the file holds what tail cut"
        assert reflexe(env, "report") == (0, "nothing caught yet\n"), "a demo is not a catch"
        shown = text.replace(str(kept), "/tmp/reflexe-1000/4711-1.txt").replace(REFLEXE, "npx github:Sekoya88/reflexe")
        assert shown in (ROOT / "README.md").read_text(), shown
        Path(folder, "tools/bash").unlink()
        code, alone = reflexe(env, "demo")
        file = re.compile(r"(?<=full output: )\S+")
        assert code == 0 and file.sub("", alone) == file.sub("", text), f"zsh alone shows something else: {alone}"
        Path(folder, "tools/awk").unlink()
        code, text = reflexe(env, "demo")
        assert code == 1 and "the layer says nothing here" in text, text


def test_an_agent_that_is_a_script():
    """cursor-agent is one: its shell reads the variables first, and the program behind it must still get them."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env, tools = machine(folder), Path(folder, "tools")
        script(tools / "program", '#!/bin/sh\n"$@"\n')
        for shell in ("zsh", "bash"):
            script(tools / "agent", f'#!/usr/bin/env {shell}\nset -eu\necho starting | cat\nexec "{tools}/program" "$@"\n')
            for inner in ("zsh", "bash"):
                code, text = reflexe(env, "run", "--", "agent", inner, "-c", "reflexe canary | tail -1")
                assert code == 0 and text.count('"reflexe canary" failed with exit code 1, and the pipe hid it') == 1, (shell, inner, text)
            # A script that the agent starts later is not the agent: it runs as if there were no layer.
            script(tools / "later", f'#!/usr/bin/env {shell}\n{shell} -c "reflexe canary | tail -1"\necho ${{ZDOTDIR-0}} ${{BASH_ENV-0}} ${{REFLEXE_PID-0}}\n')
            code, text = reflexe(env, "run", "--", "agent", "later")
            assert (code, text) == (0, "starting\ncanary: done\n0 0 0\n"), (shell, code, text)


def test_a_socket_as_input():
    """Node gives a socket to the commands it starts. A bash of level 1 then takes itself for a remote shell and ignores BASH_ENV."""
    start = "import socket, subprocess; subprocess.run(['bash', '-c', 'reflexe canary | tail -1'], stdin=socket.socketpair()[0])"
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        for level in ({}, {"SHLVL": "0"}, {"SHLVL": "1"}, {"SHLVL": "3"}):
            code, text = reflexe({**env, **level}, "run", "--", "python3", "-c", start)
            assert code == 0 and "failed with exit code 1, and the pipe hid it" in text, (level, code, text)


def session(calls, when=None):
    """What Claude Code writes, reduced to what the audit reads. Every value is invented."""
    for number, (command, text, error) in enumerate(calls):
        ask = {"type": "tool_use", "id": f"t{number}", "name": "Bash", "input": {"command": command}}
        answer = {"type": "tool_result", "tool_use_id": f"t{number}", "is_error": error, "content": [{"type": "text", "text": text}]}
        yield json.dumps({"timestamp": when, "message": {"content": [ask]}})
        yield json.dumps({"timestamp": when, "message": {"content": [answer]}})


def test_audit():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        assert reflexe(env, "audit")[1].startswith("0 commands in 0 Claude Code session files")
        project = Path(env["HOME"], ".claude/projects/p")
        project.mkdir(parents=True)
        lines = list(session([
            ("pytest -q | tail -3", "2 failed, 1 passed", False),
            ("cd web && npm test 2>&1 | tail -3", '[reflexe] hidden failure: "npm test" failed with exit code 1, and the pipe hid it', False),
            ("npx tsc --noEmit", "error TS2322", True),
            ("pytest | head -5", "1 passed", False),
            ("ls | wc -l; echo 'pytest | tail'", "3", False),
            ("echo caf\u00e9 | cat; eslint .", "", False),
        ]))
        (project / "one.jsonl").write_text("\n".join(lines) + '\n{"message": {"content": [{"type": "tool_use", "name": "Bash"')
        (project / "resumed.jsonl").write_text("\n".join(lines))
        code, text = reflexe(env, "audit", "--days", "2")
        assert code == 0, text
        for expected in ("6 commands in 2 Claude Code session files of the last 2 days, 5 checks", "2 checks (40 %)",
                         "2 of the 2 commands that hold them came back as a success, 2 with a failure", "the layer announced 1 of these 2 failures",
                         "1 more went to head", "You need the layer"):
            assert expected in text, (expected, text)
        assert "without a single note" not in text, "both failures are in the session where the layer spoke"
        (project / "older.jsonl").write_text("\n".join(session([("mypy . | tail -3", "Found 1 error", False)])).replace('"t0"', '"older"'))
        text = reflexe(env, "audit")[1]
        assert "announced 1 of these 3 failures\n1 of them in sessions without a single note" in text, ("a session from before the install", text)
        for path in project.iterdir():
            path.write_text("\n".join(session([("mypy . | tail -3; pytest | tail -3", "2 failed", False)])))
        text = reflexe(env, "audit")[1]
        assert "2 checks (100 %)" in text and "the layer announced 0 of these 1 failures" in text, ("one command, two checks", text)
        assert "zsh" not in text, "nothing to say when no glob was lost"


def test_audit_counts_the_globs():
    """The count that says if the patch works here: the same one, before it and since it."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        env = machine(folder)
        project, patch = Path(env["HOME"], ".claude/projects/p"), Path(env["HOME"], ".reflexe/active/zsh-glob.zsh")
        project.mkdir(parents=True)
        lost = [("grep -l a src/*.ts *.md | head", "(eval):1: no matches found: *.md", False),
                ("cat *.log", "Exit code 1\nzsh:3: no matches found: *.log", True),
                ("pwd; ls *.md | wc -l", "/work\n(eval):1: no matches found: *.md\n0", False),
                ("rg found", "notes.md: zsh: no matches found: *.md", False)]
        (project / "before.jsonl").write_text("\n".join(session([*lost, ("ls", "a", False)], "2027-01-01T00:00:00Z")))
        text = reflexe(env, "audit")[1]
        assert "zsh threw away 3 commands of 5: a glob matched nothing. 2 of them came back as a success\nreflexe setup repairs it" in text, text
        patch.parent.mkdir(parents=True)
        patch.write_text("setopt no_nomatch\n")
        os.utime(patch, (1798848000, 1798848000))  # 2027-01-02
        later = "\n".join(session([("ls", "a", False), ("cat *.md", "cat: *.md: No such file or directory", True)], "2027-01-03T00:00:00Z"))
        (project / "after.jsonl").write_text(later.replace('"t0"', '"t10"').replace('"t1"', '"t11"'))
        text = reflexe(env, "audit")[1]
        assert "zsh threw away 3 commands of 7" in text and "since the patch is on: 0 of 2 commands" in text, text
        assert "repairs it" not in text, "it is on"


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"cli: {len(tests)} of {len(tests)} pass")
    sys.exit(0)
