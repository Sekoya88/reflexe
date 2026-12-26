"""python3 tests/test_doors.py: what Pi and OpenCode load after their install, called by Node as they call it. The real agents are in the lab."""
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tests"))
from test_layer import NOTE, Machine  # noqa: E402

FAILING = "pytest -q 2>&1 | tail -1"
ONE_NOTE = ['"pytest -q" failed with exit code 1, and the pipe hid it']
# Prints the command and the variables that the agent would give to its shell.
CALL = {
    "pi": """
const [door, command, shellPath, tool] = process.argv.slice(1);
const handlers = {}, event = { toolName: tool, input: { command } };
(await import(door)).default({ on: (name, handler) => { handlers[name] = handler; }, getSettings: () => ({ shellPath }) });
await handlers.tool_call?.(event);
console.log(JSON.stringify([event.input.command, {}]));""",
    "opencode": """
const [door, command, , tool] = process.argv.slice(1);
const output = { env: {} }, plugin = (await import(door)).default;
await (await plugin.server({}))["shell.env"]({ cwd: "/", ...(tool === "bash" && { sessionID: "s", callID: "c" }) }, output);
console.log(JSON.stringify([command, output.env]));""",
}


def through(machine, agent, shell, command, layer=False, tool="bash", **extra):
    door = (machine.root / f"hooks/{agent}.js").as_uri()
    words = ["node", "--input-type=module", "-e", CALL[agent], door, command, shutil.which(shell) or shell, tool]
    code, out, err = machine.run(words, layer=layer, **extra)
    assert code == 0, err.decode()
    return json.loads(out)


def run(machine, agent, shell, command, layer=False, **extra):
    changed, env = through(machine, agent, shell, command, layer, **extra)
    return machine.run([shell, "-c", changed], layer=layer, **{**extra, **env})


def notes(done):
    return [note.decode() for note, _ in NOTE.findall(done[2])]


def test_doors(agent, shell, machine):
    where = f"{agent}, {shell}"
    done = run(machine, agent, shell, FAILING)
    assert notes(done) == ONE_NOTE and b"full output: " in done[2] and done[:2] == (0, b"end\n"), (where, done)
    assert run(machine, agent, shell, FAILING, CODE="0") == (0, b"end\n", b""), where
    # Nothing else of this machine, and a clone in a folder of PATH: a folder is not the command.
    (machine.folder / "clones/reflexe").mkdir(parents=True, exist_ok=True)
    path = f"{machine.folder}/clones:{Path(shutil.which('node')).parent}:/usr/bin:/bin"
    done = run(machine, agent, shell, "reflexe canary | tail -1", PATH=path)
    assert notes(done)[0].startswith('"reflexe canary" failed with exit code 1,'), (where, "the agent can run the canary", done)
    done = run(machine, agent, shell, FAILING, layer=True)
    assert notes(done) == ONE_NOTE and b"full output: " in done[2], (where, "installed, and started with reflexe run", done)

    (machine.folder / "own").mkdir(exist_ok=True)
    for name in ("own/.zshenv", "own/bash"):
        (machine.folder / name).write_text("echo own\n")
    own = {"ZDOTDIR": str(machine.folder / "own"), "BASH_ENV": str(machine.folder / "own/bash")}
    ask = 'echo "$ZDOTDIR $BASH_ENV ${REFLEXE_USER_ZDOTDIR-none} ${REFLEXE_USER_BASH_ENV-none}"'
    for layer in (False, True):
        done = run(machine, agent, shell, ask, layer=layer, **own)
        assert done == (0, f"own\n{own['ZDOTDIR']} {own['BASH_ENV']} none none\n".encode(), b""), (where, layer, done)


def test_doors_stay_out(machine):
    for command in (FAILING, "ls"):
        assert through(machine, "pi", "bash", command, tool="read") == [command, {}], "another tool"
        assert through(machine, "pi", "/opt/fish", command) == [command, {}], "a shell that cannot read the line"
        assert through(machine, "opencode", "bash", command, tool="terminal") == [command, {}], "a terminal that a person opens"
    changed, _ = through(machine, "pi", "sh", "echo ok")
    assert machine.run(["sh", "-c", changed], layer=False) == (0, b"ok\n", b""), "without bash, Pi takes sh"
    if sys.platform == "darwin":
        assert notes(run(machine, "pi", "sh", FAILING)) == ONE_NOTE, "the sh of macOS is bash"
    # PATH would read the two halves of this folder as two folders, and the second one would start where the agent works.
    odd = machine.folder / "a:b/reflexe"
    for part in ("hooks", "shell"):
        shutil.copytree(machine.root / part, odd / part)
    root, machine.root = machine.root, odd
    assert "PATH" not in through(machine, "pi", "bash", "ls")[0] and "PATH" not in through(machine, "opencode", "bash", "ls")[1]
    for agent in CALL:
        assert notes(run(machine, agent, "bash", FAILING)) == ONE_NOTE, (agent, "a folder with a colon")
    machine.root = root
    # A person who already had the line of the setting shellCommandPrefix.
    changed, _ = through(machine, "pi", "bash", FAILING)
    done = machine.run(["bash", "-c", f". \"{machine.root}/shell/load\"\n{changed}"], layer=False)
    assert notes(done) == ONE_NOTE and b"full output: " in done[2], done
    shutil.rmtree(machine.root / "shell")
    for agent in CALL:
        for shell in ("bash", "zsh"):
            assert run(machine, agent, shell, FAILING) == (0, b"end\n", b""), (agent, shell, "a broken install")


def test_manifests():
    package, plugin = (json.loads((ROOT / path).read_text()) for path in ("package.json", ".claude-plugin/plugin.json"))
    assert package["name"] == plugin["name"]
    for manifest in (package, plugin):
        assert "version" not in manifest, "with a fixed number, `claude plugin update` never sees a new commit"
    assert package["private"] and "dependencies" not in package and package["license"] == "SEE LICENSE IN LICENSE"
    for path in (*package["pi"]["extensions"], package["exports"]["./server"]):
        assert (ROOT / path).is_file(), path


def main():
    test_manifests()
    if not shutil.which("node"):
        print("doors: SKIPPED, they need node")
        return
    # A folder that a careless quote would cut.
    with tempfile.TemporaryDirectory(prefix="reflexe it's a test ") as folder:
        machine = Machine(folder)
        for path in ("bin", "hooks"):
            shutil.copytree(ROOT / path, machine.root / path)
        shutil.copy(ROOT / "package.json", machine.root)
        for agent in CALL:
            for shell in ("bash", "zsh"):
                test_doors(agent, shell, machine)
        test_doors_stay_out(machine)
    print("doors: ok")


if __name__ == "__main__":
    main()
