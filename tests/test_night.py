"""python3 tests/test_night.py: the night on invented sessions, with a fake claude. Nothing real is read or sent."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "past"), str(ROOT / "tests")]
import night  # noqa: E402
from sessions import Call  # noqa: E402
from test_cli import machine, reflexe, script  # noqa: E402
from test_sessions import FAILS, claude_session  # noqa: E402

SECONDS_MAX = 120  # It finds a hang, not a slow machine: GitHub runs all the suites at once on the few cores of its macOS.
GOOD = """# why: greet has no --loud here
# probe: greet --loud probe
greet() {
  if [ "${1-}" = --loud ]; then shift; fi
  command greet "$@"
}
"""
WAITS = "greet-unrecognized-option-loud"
SECRETS = {"key": "sk-" + "ant-api03-Zq8vN2kLw0RtYx5B", "email": "ada.invented@corp.example.com", "password": "hunter2-invented",
           "address": "intranet.invented.example.org", "word": "Bluebird"}


class Night:
    """A machine with one program that does not know --loud, and a claude that gives the answer it was told."""

    def __init__(self, folder, answer="no patch"):
        folder = os.path.realpath(folder)
        self.env = machine(folder)
        self.home, tools, self.work = Path(folder, "home"), Path(folder, "tools"), Path(folder, "home/work/shop")
        self.state, self.answer, self.seen = self.home / ".reflexe", Path(folder, "answer"), Path(folder, "seen")
        self.work.mkdir(parents=True), self.state.mkdir(), self.seen.mkdir()
        for name in ("chmod", "find", "bwrap", "rm", "sort"):
            if shutil.which(name) and not (tools / name).exists():
                (tools / name).symlink_to(shutil.which(name))
        script(tools / "greet", f'#!/bin/sh\ncase $1 in --loud) echo "{FAILS}" >&2; exit 2 ;; esac\necho "hello $*"\n')
        script(tools / "claude", f'#!/bin/sh\necho "$@" >"{self.seen}/$$.words"\ncat >"{self.seen}/$$.text"\n. "{self.answer}"\n')
        self.says(answer)
        self.env.update(REPLAY_READ=str(tools), SHELL="/bin/bash", USER="ada")
        (self.state / "folders.txt").write_text("# mine\n~/work\n")
        self.number = 0

    def says(self, answer):
        self.answer.write_text(f"cat <<'END'\n{answer}\nEND\n")

    def session(self, *calls, folder=None, ago=3600):
        self.number += 1
        claude_session(self.home, f"s{self.number}", folder or self.work, calls, ago)

    def three(self, **more):
        for name in ("ann", "bob", "cid"):
            self.session((f"greet --loud {name}", 2, FAILS), (f"greet {name}", 0, f"hello {name}"), **more)

    def run(self, *words, program=str(ROOT / "past/night.py")):
        done = subprocess.run([sys.executable, *program.split("\n", 1), *words], env=self.env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=SECONDS_MAX, cwd=ROOT / "past")
        assert "Traceback" not in done.stderr, done.stderr
        return done.stdout + done.stderr

    def sent(self):
        return "\n".join(path.read_text() for path in sorted(self.seen.iterdir()))

    def candidates(self):
        return sorted(path.name for path in (self.state / "candidates").glob("*"))


def test_a_good_night():
    """Five invented secrets sit next to the failures. The patch is proven, and waits."""
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder, GOOD)
        (here.state / "private-words.txt").write_text(SECRETS["word"].lower() + "\n")
        s = SECRETS
        around = (f"export API_KEY={s['key']}; ", f"PASSWORD={s['password']} ", f"cd {here.work}; : {s['email']} https://{s['address']}/x; ")
        for name, prefix in zip(("ann", "bob", "cid"), around):
            here.session((f"{prefix}greet --loud {name} {s['word']}", 2, FAILS), (f"greet {name}", 0, f"hello {name}"),
                         ("greet now", 0, "what it said has changed"))
        planned = here.run("--dry-run")
        assert not here.sent() and not here.candidates(), "a dry run sends and writes nothing"
        text = here.run()
        assert here.candidates() == [f"{WAITS}.proof", f"{WAITS}.sh"], text
        assert f"reflexe fix {WAITS}" in text and "Nothing was turned on" in text, text
        patch, proof = here.state / f"candidates/{WAITS}.sh", here.state / f"candidates/{WAITS}.proof"
        assert patch.read_text() == GOOD and not (here.state / "active").exists()
        assert patch.stat().st_mode & 0o777 == proof.stat().st_mode & 0o777 == 0o600
        for expected in ("failures repaired: 3", "healthy commands that stay the same: 4", "broken: 0", time.strftime("%Y-%m-%d")):
            assert expected in proof.read_text(), (expected, proof.read_text())
        assert proof.read_text().count("greet --loud") == proof.read_text().count("now: hello ") == 3
        sent = here.sent()
        prompt = next(path for path in here.seen.iterdir() if path.suffix == ".text").read_text()
        assert sent.count("exit 2") == 3 and prompt in planned, "the dry run must print the exact text"
        assert re.search(r"--tools  .*--safe-mode", sent), "claude must have no tool and no settings"
        for name, secret in {**s, "home": str(here.home), "user": "ada"}.items():
            for where, words in (("claude", sent), ("proof", proof.read_text()), ("patch", patch.read_text()), ("screen", planned + text)):
                assert secret.lower() not in words.lower(), (name, where, words)
        before = len(list(here.seen.iterdir()))
        assert "waits" in here.run() and len(list(here.seen.iterdir())) == before, "a cause that waits is not asked again"


def test_three_sessions():
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder, GOOD)
        elsewhere = here.home / "other"
        elsewhere.mkdir()
        for name in ("ann", "bob"):
            here.session((f"greet --loud {name}", 2, FAILS), (f"greet --loud {name}{name}", 2, FAILS))
        here.session(("greet --loud eve", 2, FAILS), folder=elsewhere)
        here.session(("greet --loud eve", 2, FAILS), folder=".")
        first = here.home / ".claude/projects/p/s1.jsonl"
        (first.parent / "resumed.jsonl").write_text(first.read_text().replace('"s1"', '"s9"'))
        text = here.run()
        assert not here.sent() and not here.candidates() and "no cause" in text, "two sessions, one of them resumed, and a folder nobody listed"
        here.session(("greet --loud cid", 2, FAILS))
        here.run()
        assert here.candidates() == [f"{WAITS}.proof", f"{WAITS}.sh"]


def test_no_folder():
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder)
        here.three()
        for text in ("# nothing\n\n", None):
            (here.state / "folders.txt").write_text(text) if text else (here.state / "folders.txt").unlink()
            assert "folders.txt" in here.run() and not here.sent()
        code, text = reflexe(here.env, "night")
        assert code == 1 and "folders.txt" in text, text


def test_five_a_night():
    """An answer is not asked twice, and a claude that is not logged in is not an answer."""
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder)
        here.answer.write_text("echo please log in\nexit 1\n")
        for _ in range(3):
            here.session(*((f"gone{letter} x", 127, f"bash: gone{letter}: command not found") for letter in "abcdef"))
        assert "the night stops here: please log in" in here.run() and not (here.state / "night.tsv").exists()
        here.says("No patch.")
        for path in here.seen.iterdir():
            path.unlink()
        assert "the others wait" in here.run() and len([*here.seen.glob("*.text")]) == 5
        text = here.run()
        assert len([*here.seen.glob("*.text")]) == 6 and text.count("on a night before") == 5, text


def bad_answer(answer, reason, program=None):
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder, answer or "")
        if answer is None:
            here.answer.write_text(f'sleep {5 * SECONDS_MAX} & echo $! >"{folder}/child"\nwait\n')
        here.three()
        text = here.run(**({"program": program} if program else {}))
        assert reason in text and not here.candidates() and here.sent(), (answer, reason, text)
        rows = (here.state / "night.tsv").read_text().splitlines()
        assert len(rows) == 1 and rows[0].count("\t") == 2, "one refusal is one row, or the next night cannot read it"
        if answer is None:
            left = subprocess.run(["ps", "-o", "stat=", "-p", Path(folder, "child").read_text().strip()], capture_output=True, text=True).stdout
            assert left.strip()[:1] in ("", "Z"), "claude has children, and they must end with it"


def test_bad_answers():
    quick = "-c\nimport night, sys; night.ANSWER_SECONDS_MAX = 6; sys.exit(night.main())"
    cases = [("no patch", "no patch"), ("Sure! Here is a patch that should help you.", "not a patch"),
             (GOOD.replace('command greet "$@"', 'command greet "$@"; echo done'), "breaks a healthy command"),
             (GOOD.replace("shift;", "shift; curl -s example.org;"), "curl"), (GOOD.replace("greet() {", "greet() {\n  . /etc/profile"), "the word { ."),
             (GOOD.replace("shift;", "return 3;"), "its probe"), (GOOD.replace("shift;", "return 0;"), "does not repair"),
             (GOOD + "echo loaded\n", "prints or writes"), (GOOD + "touch \"$HOME/x\"\n", "prints or writes"), (None, "no answer", quick)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda case: bad_answer(*case), cases))


def test_refusals():
    """What is refused before anything runs."""
    assert night.refusal(GOOD) is None
    for patch in (GOOD + ":\n" * 30, GOOD.split("\n", 1)[1], GOOD.replace("# probe: ", "# test: "), GOOD.replace("# probe: greet --loud probe", "# probe: "),
                  GOOD.replace("greet --loud probe", "rm -r x"), GOOD + "eval x\n", GOOD + "sudo x\n", GOOD + ". ./x\n", GOOD + "echo a > b\n", GOOD + "echo a >>~/b\n",
                  GOOD + "echo a >/dev/null/../x\n", GOOD + "echo a >&b\n", GOOD + "cat < /dev/tcp/h/1\n", GOOD + "\x1b[2K\n", GOOD + "# " + "x" * 300 + "\n"):
        assert night.refusal(patch), patch
    for line in ("greet x >/dev/null 2>&1", "echo no >&2", "greet x 2>/dev/null || :", "greet --rm-all x"):
        assert night.refusal(GOOD + line + "\n") is None, line


def test_what_counts():
    """A patch for zsh is tried on zsh. A command that failed with code 0, as OpenCode and Gemini CLI can say, is not a healthy one."""
    assert night.shells(".zsh") == night.shells("glob.zsh") == ["zsh"] and night.shells(".sh") == night.shells("") == ["zsh", "bash"]
    fine = Call("OpenCode", "", "1", session="s", folder="/work", command="greet ann", time=0, exit=0, failed=False, output="hello ann")
    with mock.patch("sessions.read", return_value=[fine, fine._replace(failed=True, output="stopped")]):
        assert night.keep(["/work"], ("OpenCode", "")) == [fine._replace(output="")]


def test_masks():
    for text, secret in (("curl -u ada:pw1 x", "pw1"), ("psql postgres://ada:pw2@db.example.com/x", "pw2"), ("grep x --token pw3", "pw3"), ("git clone git@host.example.com:team/pw4.git", "pw4"),
                         ("echo 'a long sentence about somebody, pw5'", "pw5"), ('{"apiKey": "pw6"}', "pw6"), ("grep 0f1e2d3c4b5a69788796a5b4c3d2e1f0 x", "0f1e"),
                         ("cat /Users" + "/pw7/x /home" + "/pw8/y", "pw"), ("grep -H 'Authorization: Bearer pw9'", "pw9")):
        assert secret not in night.mask(text), night.mask(text)
    assert night.mask("grep -P '^a$' prices.csv | head; grep 'b' x") == "grep -P '^a$' prices.csv | head; grep 'b' x"
    assert night.mask("sed -i 's/a/b/' src/app.ts") == "sed -i 's/a/b/' src/app.ts", "what is harmless stays, or the model learns nothing"


def test_groups():
    same = [("sed", "sed: 1: \"a.txt\": extra characters at the end of a command", 'sed: 1: "p/lib.js": extra characters at the end of p command'),
            ("sed", 'sed: 1: "src/app.py\n": unterminated substitute pattern', "sed: 1: \"README\n\": invalid command code R"),
            ("zsh", "zsh:1: no matches found: *.a", "(eval):12: no matches found: src/*.b"),
            ("tac", "zsh:1: command not found: tac", "/bin/bash: line 3: tac: command not found")]
    for program, *texts in same:
        found = [night.trap(f"{program} -i 's/a/b/' x", f"noise\n{text}\nnoise") for text in texts]
        assert found[0][:2] == found[1][:2] and found[0][0] == program, found
    assert night.trap("grep -P a", "grep: invalid option -- P")[1] != night.trap("grep -y a", "grep: invalid option -- y")[1]
    assert night.trap("sed -n 1x a", 'sed: 1: "1y\n": invalid command code y')[1] == "sed: _: _: invalid command code _"
    assert night.trap("npm run dev", "sh: 1: vite: not found") is None, "a patch does not reach the script of a project"
    assert night.trap("cat log", "grep: invalid option -- P") is None, "the text of a file is not a failure of the command"


def test_known_traps():
    """Shipped: say which. Turned on: silent, until it comes back. Only seen by another agent: never sent to claude."""
    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder)
        for _ in range(3):
            here.session(("python -c 'print(1)'", 127, "bash: python: command not found"))
        text = here.run()
        assert "reflexe fix python" in text and not here.sent() and not here.candidates(), text
        active = here.state / "active"
        active.mkdir()
        shutil.copy(ROOT / "traps/python.sh", active / "python.sh")
        assert "python" not in here.run(), "turned on after these failures"
        os.utime(active / "python.sh", (time.time() - 7200,) * 2)
        assert "came back in 3 sessions after python.sh was turned on" in here.run() and not here.sent()
        assert (active / "python.sh").exists() and not here.candidates(), "a person turned it on, a person turns it off"

    with tempfile.TemporaryDirectory(prefix="reflexe-night-") as folder:
        here = Night(folder, GOOD)
        for name in ("a", "b", "c"):
            path = here.home / f".pi/agent/sessions/w/{name}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(map(json.dumps, [
                {"type": "session", "id": name, "cwd": str(here.work)},
                {"type": "message", "message": {"role": "assistant", "content": [
                    {"type": "toolCall", "id": name, "name": "bash", "arguments": {"command": f"greet --loud {name}"}}]}},
                {"type": "message", "message": {"role": "toolResult", "toolCallId": name, "isError": True, "content": f"{FAILS}\n\nCommand exited with code 2"}}])))
        text = here.run()
        assert "Pi" in text and not here.sent() and not here.candidates(), text


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    with ThreadPoolExecutor(4) as pool:
        for done in [pool.submit(test) for test in tests]:
            done.result()
    print(f"night: {len(tests)} of {len(tests)} pass")
    sys.exit(0)
