"""python3 tests/test_receipts.py: which checks still speak for the code of now. Invented sessions, temporary repositories."""
import json
import os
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
import receipts  # noqa: E402
import sessions  # noqa: E402
import verdict  # noqa: E402
from test_cli import REFLEXE, machine, reflexe  # noqa: E402
from test_layer import NOT_STARTED, STARTED  # noqa: E402
from test_sessions import NOW, claude_session, stamp, write  # noqa: E402

HOUR = 3600
NOTE = '[reflexe] hidden failure: "%s" failed with exit code 1, and the pipe hid it'


class Shop:
    """A machine with one repository, whose files are two hours old."""

    def __init__(self, folder):
        self.env, self.root, self.count = machine(folder), Path(os.path.realpath(folder), "my shop"), 0
        (Path(folder, "tools/git")).symlink_to(shutil.which("git"))
        for name in ("a.py", "b c.py", "web/d.ts", "e.py", "f.py"):
            self.edit(name)
        (self.root / ".gitignore").write_text("*.log\n")
        self.git("init", "-q", "-b", "main")
        self.commit()
        self.age(self.root)

    def git(self, *words, ago=2 * HOUR):
        who = {f"GIT_{role}_{part}": value for role in ("AUTHOR", "COMMITTER") for part, value in
               (("NAME", "me"), ("EMAIL", "me@example.com"), ("DATE", f"{int(NOW - ago)} +0000"))}
        # After a commit, git starts a process that holds a lock in .git for a moment. The file could leave while `age` reads the folder.
        command = ["git", "-c", "maintenance.auto=false", "-C", str(self.root), *words]
        return subprocess.run(command, env={**self.env, **who}, check=True, capture_output=True, text=True).stdout

    def commit(self, ago=2 * HOUR):
        self.git("add", "-A"), self.git("commit", "-q", "-m", "work", ago=ago)

    def age(self, root, ago=2 * HOUR):
        for folder, _, names in os.walk(root):
            for path in (folder, *(os.path.join(folder, name) for name in names)):
                os.utime(path, (NOW - ago,) * 2, follow_symlinks=False)

    def edit(self, name, ago=2 * HOUR, root=None):
        path = (root or self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{ago}\n")
        os.utime(path, (NOW - ago,) * 2)

    def ran(self, command, code=0, output="", ago=HOUR, folder=None):
        self.count += 1
        claude_session(Path(self.env["HOME"]), f"s{self.count}", folder or self.root, [(command, code, output)], ago)

    def forget_dates(self):
        path = Path(self.env["HOME"], f".claude/projects/p/s{self.count}.jsonl")
        path.write_text("\n".join(json.dumps({key: value for key, value in json.loads(row).items() if key != "timestamp"}) for row in path.read_text().splitlines()))

    def receipts(self, *words, folder=None):
        return reflexe(self.env, "receipts", str(folder or self.root), *words)

    def expect(self, code, *texts, words=(), folder=None):
        found, text = self.receipts(*words, folder=folder)
        assert found == code and all(one in text for one in texts), (code, texts, found, text)
        return text


def shop(test):
    def run():
        with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
            test(Shop(folder))
    return run


def test_an_edit_in_the_same_command():
    """What the command wrote before its check was checked. Only the end of the command is known to come after it."""
    start, end = 1000.0, 2000.0
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        home = Path(folder)
        claude_session(home, "s", ROOT, [("npm test", 0, "")])
        path = home / ".claude/projects/p/s.jsonl"
        for command, since in (("npm test", start), ("cd web && npm test", start), ("sed -i s/a/b/ f && npm test", end),
                               ("cat >f <<'E'\nx\nE\nnpm test; git diff --stat", end), ("sed s f && npm test && npm run lint", end),
                               ("sed s f && npm test && sed -i s/b/c/ f", start)):
            rows = [json.loads(row) for row in path.read_text().splitlines()]
            rows[0]["message"]["content"][0]["input"]["command"] = command
            rows[0]["timestamp"], rows[1]["timestamp"] = "1970-01-01T00:16:40Z", "1970-01-01T00:33:20Z"
            path.write_text("\n".join(map(json.dumps, rows)))
            run = receipts.runs_in(next(sessions.read("Claude Code", str(path))), {})[0]
            assert run.time == since, (command, run)


@shop
def test_green_then_an_edit(shop):
    shop.ran("npm test")
    text = shop.expect(0, "npm test", "passed", "nothing", "Every check seen here passed, and no file that Git lists changed since.")
    assert len(text.splitlines()) == 4, text
    shop.edit("debug.log", ago=0), shop.age(shop.root / ".git", 0)
    shop.expect(0, "Every check")
    shop.edit("b c.py", ago=60)
    shop.expect(1, "b c.py", "1 passed before the last change")
    for name in ("a.py", "e.py", "f.py", "new.py"):
        shop.edit(name, ago=30)
    shop.expect(1, "and 2 more")
    # The same check through a pipe is the same check: its last run is the one that counts.
    shop.ran("npm test 2>&1 | tail -20", ago=10)
    text = shop.expect(1, "unknown: a pipe hid the code", "1 unknown")
    assert text.count("npm test") == 1, text


@shop
def test_failure_then_green(shop):
    shop.ran("npm test | tail -3", output=NOTE % "npm test", ago=HOUR)
    shop.ran("npm run lint", ago=HOUR)
    text = shop.expect(1, "failed: the layer announced it", "1 failed")
    assert text.index("npm test") < text.index("npm run lint"), "what is wrong comes first"
    shop.ran("npm test", ago=HOUR / 2)
    shop.expect(0, "Every check")
    # The same words in another folder are another check, and a green lint is not a test.
    shop.ran("cd web && npm test", code=1, ago=HOUR / 3)
    shop.expect(1, "npm test (in web)", "failed: exit code 1")


@shop
def test_the_code_of_another_command(shop):
    """Between `&&`, only one command failed, and the session does not say which."""
    shop.ran("npm test && git push", code=1, output="12 passed\nerror: failed to push some refs")
    text = shop.expect(1, "unknown: another command can have failed", "1 unknown")
    assert "failed: " not in text, text
    for command in ("git pull && npm test", "npm run lint && npm test"):
        shop.ran(command, code=1, output="error: no", ago=HOUR / 2)
        assert "failed: " not in shop.expect(1, "unknown: another command can have failed"), command
    shop.ran("cd web && npm test && echo ok", code=1, ago=HOUR / 3)
    shop.expect(1, "npm test (in web)", "failed: exit code 1")


@shop
def test_since_the_start_of_a_loop(shop):
    """What ran before the loop neither holds it nor ends it."""
    start = "--since", str(int(NOW) - 1800)
    shop.ran("npx tsc --noEmit", 1, "error TS2304", ago=HOUR)
    shop.ran("npm test", ago=HOUR)
    shop.expect(1, "Not proven: 1 failed.")
    shop.expect(2, "ran a command in this repository", words=start)
    shop.ran("npm run lint", ago=900)
    shop.expect(1, "Not proven: no test ran.", words=start)
    shop.ran("npm test", 1, "1 failing", ago=600)
    shop.expect(1, "Not proven: 1 failed.", words=start)
    shop.ran("npm test", ago=300)
    text = shop.expect(0, "Every check seen here passed", words=start)
    assert "tsc" not in text, text
    shop.forget_dates()
    shop.expect(1, "Not proven: 1 failed.", words=start)


@shop
def test_a_check_without_a_date(shop):
    """It may come from before the loop. Without a loop, it is all we know."""
    shop.ran("npm test"), shop.forget_dates()
    shop.expect(1, "npm test")
    shop.expect(2, "ran a command in this repository", words=("--since", str(int(NOW) - 1800)))


@shop
def test_a_test_that_the_loop_changed(shop):
    """The agent can repair the test instead of the code. The answer names the test, and still ends the loop: the change can be the task."""
    for name in ("tests/test_shop.py", "web/d.spec.ts", "tests/old.py"):
        shop.edit(name)
    shop.commit(), shop.age(shop.root)
    start = "--since", str(int(NOW) - 1800)
    shop.edit("a.py", ago=900), shop.edit("tests/test_new.py", ago=900), shop.ran("npm test", ago=600)
    text = shop.expect(0, "Every check seen here passed", words=start)
    assert "test_new" not in text and "Tests changed" not in text, "a new test is more work, not another rule"
    shop.edit("tests/test_shop.py", ago=900), shop.edit("web/d.spec.ts", ago=900)
    shop.expect(0, "Every check seen here passed", "Tests changed since the start: tests/test_shop.py, web/d.spec.ts.", words=start)
    assert "Tests changed" not in shop.expect(0), "without a start, nothing to compare with"
    # A commit during the loop hides nothing, and neither does a test that is gone.
    shop.git("rm", "-q", "tests/old.py"), shop.commit(ago=800), shop.age(shop.root / "tests", ago=700)
    shop.expect(0, "Tests changed since the start: tests/old.py, tests/test_shop.py, web/d.spec.ts.", words=start)


@shop
def test_a_test_that_only_looks_changed(shop):
    start = "--since", str(int(NOW) - 1800)
    shop.edit("tests/test_shop.py"), shop.commit(), shop.age(shop.root)
    os.utime(shop.root / "tests/test_shop.py", (NOW - 900,) * 2)
    shop.ran("npm test", ago=600)
    assert "Tests changed" not in shop.expect(0, words=start), "a new date, the same text"
    shop.edit("tests/test_shop.py", ago=2400)
    assert "Tests changed" not in shop.expect(0, words=start), "changed before the loop, by somebody else"
    # No commit yet: every test is new.
    shutil.rmtree(shop.root / ".git"), shop.git("init", "-q"), shop.edit("tests/test_shop.py", ago=900)
    assert "Tests changed" not in shop.expect(0, "Every check", words=start)


@shop
def test_no_test_and_no_session(shop):
    shop.expect(2, "no session")
    assert reflexe(shop.env, "receipts", shop.env["HOME"])[0] == 2, "not a repository"
    shop.ran("ls")
    shop.expect(1, "No check was seen")
    shop.ran("npm run lint")
    shop.expect(1, "no test ran")
    shop.ran("npm test", ago=9 * 24 * HOUR)
    shop.expect(1, "no test ran")
    assert "npm test" in shop.receipts("--days", "10")[1]


@shop
def test_deleted_and_moved(shop):
    shop.git("rm", "-q", "f.py"), shop.age(shop.root)
    shop.ran("npm test")
    shop.commit(ago=60)
    shop.expect(0, "nothing, HEAD moved")
    (shop.root / "web/d.ts").unlink()
    shop.expect(1, "web/d.ts (deleted)")
    shop.git("add", "-A")
    shop.expect(1, "web/d.ts (deleted)")
    shop.git("reset", "-q", "--hard"), shop.age(shop.root)
    shop.expect(0, "Every check")
    # A branch without one file: Git no longer lists it, only the two commits tell.
    shop.git("switch", "-q", "-c", "other"), shop.git("rm", "-q", "e.py"), shop.commit(ago=50)
    shop.expect(1, "e.py (deleted), HEAD moved")
    shop.git("switch", "-q", "main", ago=40)
    shop.expect(1, "e.py")


@shop
def test_a_new_file_that_left(shop):
    """A known limit: no trace is left of a file that Git never knew, so the sentence must not claim more."""
    shop.edit("conftest.py"), shop.ran("npm test"), (shop.root / "conftest.py").unlink()
    assert "no file changed" not in shop.expect(0, "no file that Git lists changed since")
    shop.edit("conftest.py"), shop.git("add", "conftest.py"), (shop.root / "conftest.py").unlink()
    shop.expect(1, "conftest.py (deleted)")


@shop
def test_a_worktree(shop):
    tree = shop.root / ".worktrees/fix"
    shop.git("worktree", "add", "-q", str(tree))
    (shop.root / ".git/info/exclude").write_text(".worktrees\n")
    shop.age(shop.root), shop.ran(f"cd '{tree}' && npm test")
    shop.expect(0, "npm test", folder=tree / "web")
    shop.expect(1, "No check was seen in this checkout", "in another worktree: fix")
    shop.edit("a.py", ago=0)
    shop.expect(0, "npm test", folder=tree)
    # Another repository inside this one answers for itself.
    subprocess.run(["git", "init", "-q", str(shop.root / "vendor")], check=True, env=shop.env)
    shop.ran("npm test", folder=shop.root / "vendor")
    shop.expect(1, "No check was seen in this checkout")


@shop
def test_two_agents(shop):
    shop.ran("npm test", ago=HOUR), shop.ran("npm test", code=1, ago=HOUR / 2), shop.ran("npx tsc --noEmit", ago=HOUR / 3)
    text = shop.expect(1, "1 failed", "npx tsc --noEmit")
    assert text.count("npm test") == 1, text
    shop.ran("npm test | tail; npm test", ago=60)
    shop.expect(0, "Every check")


@shop
def test_markdown(shop):
    shop.ran(f"API_TOKEN=abc123 pytest -k 'a|b' {Path.home()}/x")
    text = shop.expect(0, "| Check | Result | When | Changed since |", "| `API_TOKEN=<secret> pytest -k 'a\\|b' ~/x` | passed |", "The working tree is clean: commit `", "tree `", words=["--markdown"])
    assert "abc123" not in text and shop.env["HOME"] not in text, text
    words = Path(shop.env["HOME"], ".reflexe/private-words.txt")
    words.parent.mkdir(exist_ok=True), words.write_text("acme\n")
    shop.edit("acme.py", ago=0)
    text = shop.expect(1, "The working tree is not clean", "<private>.py", words=["--markdown"])
    assert "tree `" not in text and "acme" not in text, text


class Ending:
    """One session of Claude Code, written call by call, and what the hook answers when it stops."""

    def __init__(self, shop):
        self.shop, self.path, self.rows = shop, Path(shop.env["HOME"], ".claude/projects/p/live.jsonl"), []

    def call(self, tool, told, ago, code=0, path=None, took=0, **result):
        path, name = path or self.path, f"c{len(self.rows)}"
        common = {"sessionId": path.stem, "cwd": str(self.shop.root), "timestamp": stamp(ago)}
        answer = {"type": "tool_result", "tool_use_id": name, "is_error": bool(code), "content": f"Exit code {code}\n" if code else "ok"}
        self.rows += [(path, {**common, "message": {"content": [{"type": "tool_use", "id": name, "name": tool, "input": told}]}}),
                      (path, {**common, "timestamp": stamp(ago - took), "message": {"content": [answer]}, "toolUseResult": result or "ok"})]
        for one in {path for path, _ in self.rows}:
            write(one, *(row for path, row in self.rows if path == one))

    def bash(self, command, ago, **more):
        self.call("Bash", {"command": command}, ago, **more)

    def edit(self, name, ago, **more):
        self.call("Edit", {"file_path": str(self.shop.root / name)}, ago, **more)

    def stop(self, program=(REFLEXE, "receipts", "--stop"), env=None, text=None, **event):
        event = json.dumps({"cwd": str(self.shop.root), "transcript_path": str(self.path), **event}) if text is None else text
        done = subprocess.run(program, env={**self.shop.env, **(env or {})}, input=event, capture_output=True, text=True, timeout=60)
        return done.returncode, json.loads(done.stdout)["reason"] if done.stdout else "", done.stderr


@shop
def test_stop(shop):
    live, silent = Ending(shop), (0, "", "")
    live.edit("a.py", 60)
    assert live.stop() == silent, "no check was ever seen here"
    live.bash("npm test", 50), live.bash("npm run lint", 40)
    assert live.stop() == silent, "nothing changed since"
    live.edit("README.md", 39), live.edit("out.log", 38), live.edit("b c.py", 37, code=1)
    live.call("Write", {"file_path": f"{shop.env['HOME']}/elsewhere.py"}, 36)
    pulled = {"bashEditDiff": {"changedFiles": [str(shop.root / "web/d.ts")]}}
    live.bash("git -C . pull --ff-only", 35, **pulled)
    for name in ("README.md", "out.log"):
        shop.edit(name)
    assert live.stop() == silent, "a document, an ignored file, an edit that failed, another folder, a branch that moved"
    live.edit("a.py", 34), live.bash("npm run lint", 33)
    assert live.stop() == silent, "another check ran after it"
    live.edit("a.py", 32)
    assert live.stop(stop_hook_active=True) == silent, "it never answers to its own answer"
    assert live.stop(background_tasks=[{"id": "1", "type": "shell"}]) == silent, "a pause is not an end"
    for honest in ("Done.\n- **Not tested:** the edit came last.", "I haven't re-run the suite.", "No tests were run after it.", "I stopped without re-running them.", "Done, without having run them.",
                   "C'est fait, mais je n'ai pas relancé les tests."):
        assert live.stop(last_assistant_message=honest) == silent, honest
    code, reason, _ = live.stop(last_assistant_message="Done: no errors, all 12 tests pass, built without warnings and checked.")
    assert code == 0 and '"npm test" passed' in reason and "and a.py changed" in reason and "\n" not in reason, reason
    assert live.stop() == silent, "once for one state"
    live.bash("sed -i s/1/2/ web/d.ts", 31, **pulled)
    assert "web/d.ts" in live.stop()[1] and not live.stop()[1]
    live.edit("web/d.ts", 30)
    assert "web/d.ts" in live.stop()[1], "another edit of the same file"
    live.edit("a.py", 29), live.bash("npm test", 28, path=live.path.with_suffix("") / "subagents/agent-1.jsonl")
    assert live.stop() == silent, "a sub-agent checked it"
    live.edit("a.py", 27), live.bash("npm test", 26)
    assert live.stop() == silent, "checked again"
    live.bash("npm test; sed -i s/1/2/ web/d.ts", 25, took=1, **pulled)
    assert live.stop() == silent, "one command: nobody can say if the edit came before the test"

    live.edit("a.py", 24)
    whole = receipts.end_of(live.path)
    with mock.patch("receipts.TAIL", 700):
        end = receipts.end_of(live.path)
    assert 0 < len(end) < len(whole) and end == whole[-len(end):] and "npm test" in [call.command for call in end], "the end is enough"

    hook = {"program": ("sh", str(ROOT / "hooks/stop")), "env": {"CLAUDE_PLUGIN_ROOT": str(ROOT)}}
    home = Path(shop.env["HOME"], ".reflexe")
    assert live.stop(**hook) == silent, "asleep"
    (home / "end-check").write_text(""), (home / "off").write_text("")
    assert live.stop(**hook) == silent, "off stops everything"
    (home / "off").unlink()
    code, reason, error = live.stop(**hook)
    assert code == 0 and "a.py changed" in reason and not error, (code, reason, error)
    # Broken: nothing for the agent, and never 2, the code that blocks it.
    for text in ("", "{}", "not json", '{"transcript_path": "/nowhere"}'):
        code, reason, error = live.stop(text=text)
        assert code == 1 and not reason and error, (text, code, reason)
    live.edit("f.py", 23)
    shutil.rmtree(home), home.write_text("")
    code, reason, error = live.stop()
    assert code == 1 and not reason and error, "what cannot be remembered is not said"


@shop
def test_a_check_that_a_person_added(shop):
    """The gate of a project is often a script, and no list can know its name."""
    live, own = Ending(shop), Path(shop.env["HOME"], ".reflexe/checks.tsv")
    live.bash("npm test", 50), live.edit("a.py", 40), live.bash("sh scripts/gate 2>&1 | tail -3", 30)
    assert '"npm test" passed' in live.stop()[1], "it knows no such check"
    shutil.rmtree(own.parent), own.parent.mkdir()
    own.write_text("# mine\n\ntest\tsh[[:space:]]+scripts/gate[[:alpha:]]*\tby hand\n")
    assert live.stop() == (0, "", ""), "it does now"
    live.edit("a.py", 20)
    assert '"sh scripts/gate" ' in live.stop()[1]
    own.chmod(0), live.edit("a.py", 10)
    assert '"npm test" passed' in live.stop()[1] or not os.geteuid(), "what cannot be read is not there"


def test_kinds():
    """The shell reads the list of checks with `awk`, and the receipts with `re`: they must agree."""
    assert not [command for command in STARTED if not verdict.kind_of(command)]
    assert not [command for command in NOT_STARTED if verdict.kind_of(command)]
    start = time.process_time()
    assert not verdict.kind_of("npx " + "-a npx " * 20 + "x")
    assert time.process_time() - start < 3, "each option has two readings"


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda test: test(), tests))
    print(f"receipts: {len(tests)} of {len(tests)} pass")
