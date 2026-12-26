"""python3 scripts/test_guard.py: every rule refuses its bad case and lets the good one through."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = Path(__file__).with_name("guard.py")
ME = "1+me@users.noreply.github.com"
BODY = """## Problem
The hook blocks.
## Why now
Follows #3.
## Approach
Keep the original command.
## Proof
python3 test_reflexe.py: ok
## Not verified
Codex.
## Who did what
Closes #12
Written by: Claude Opus
Reviewed by model: gpt-6
"""


def git(folder, *args, mail=ME, committer=None, name="me", by="me"):
    # The person's own settings stay out, and so does the background cleanup that races with the deletion of the folder.
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    env |= {"GIT_AUTHOR_NAME": name, "GIT_COMMITTER_NAME": by, "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_EMAIL": committer or mail}
    return subprocess.run(["git", "-c", "maintenance.auto=false", "-C", folder, *args], env=env, capture_output=True, text=True, check=True).stdout.strip()


def commit(folder, files, **mails):
    for path, text in files.items():
        Path(folder, path).parent.mkdir(parents=True, exist_ok=True)
        Path(folder, path).write_text(text)
    git(folder, "add", "-Af")
    git(folder, "commit", "-qm", "x", **mails)
    return git(folder, "rev-parse", "HEAD")


def guard(folder, *args, words="", **env):
    listed = Path(folder, ".git/words")
    listed.write_text(words)
    r = subprocess.run([sys.executable, GUARD, *args], cwd=folder, capture_output=True, text=True, env={**os.environ, "REFLEXE_PRIVATE_WORDS": str(listed), **env})
    assert r.returncode in (0, 1) and not r.stderr, r.stderr
    return r.returncode, r.stdout


def repository(folder):
    git(folder, "init", "-qb", "main")
    return commit(folder, {"README.md": "hello /Users/me/x someone@example.com\n"})


def test_traces():
    bad = {
        "notes.md": "see /Users/" + "camille/projet",
        "mail.md": "write to camille" + "@entreprise.fr",
        "key.py": "K = 'sk-ant-" + "a" * 30 + "'",
        "session.jsonl": "{}",
        "tests/fixtures/real.jsonl": '{"type":"user"}',
        "big.txt": "a" * 2_000_001,
        "client.md": "The ACME rollout",
    }
    for path, text in bad.items():
        with tempfile.TemporaryDirectory() as d:
            repository(d)
            assert guard(d, "traces", words="acme")[0] == 0
            commit(d, {path: text})
            code, out = guard(d, "traces", words="acme")
            assert code == 1 and path in out, (path, out)
            assert "camille" not in out and "aaaa" not in out, "a public log must not repeat the secret"
    with tempfile.TemporaryDirectory() as d:
        repository(d)
        commit(d, {"tests/fixtures/ok.jsonl": '{"synthetic": true}\n{"type":"user"}'})
        assert guard(d, "traces")[0] == 0


def test_history():
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        commit(d, {"notes.md": "/Users/" + "camille/x"})
        head = commit(d, {"notes.md": "clean"})
        assert guard(d, "traces")[0] == 0
        assert guard(d, "traces", f"{base}..{head}")[0] == 1
        assert guard(d, "traces", "--all")[0] == 1
    work, github = "me" + "@entreprise.fr", "noreply" + "@github.com"
    for mails, code in (
        (dict(mail=work), 1),
        (dict(mail="me@not" + "noreply.github.com"), 1),
        (dict(committer=work), 1),
        (dict(committer="x" + github), 1),
        (dict(mail=f"{work} {ME}"), 1),
        (dict(mail=f"{ME}\u2028{work}"), 1),
        (dict(committer=github), 0),
    ):
        with tempfile.TemporaryDirectory() as d:
            repository(d)
            commit(d, {"a.md": "a"}, **mails)
            result = guard(d, "traces", "--all")
            assert result[0] == code and ("real email" in result[1]) == bool(code), (mails, result)


def test_messages():
    """The description of a pull request becomes the message of a commit: what it holds stays public for good."""
    private = ("see /Users/" + "camille/projet", "write to camille" + "@entreprise.fr", "sk-ant-" + "a" * 30, "The ACME rollout")
    robots = "Co-Authored-By: Claude <noreply@anthropic.com>\nSigned-off-by: dependabot[bot] <support@github.com>\n"
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        judge = lambda message, **more: (git(d, "commit", "--allow-empty", "-qm", message, **more), guard(d, "traces", "HEAD~1..HEAD", words="acme"))[1]
        ask = lambda **said: guard(d, "pr", base, "HEAD", words="acme", **{"TITLE": "fix(hook): keep it", "BODY": BODY, **said})
        assert judge("fix: keep it\n\n" + robots) == (0, "traces: ok\n") and ask(BODY=BODY + robots) == (0, "pr: ok\n")
        for text in private:
            somebody = "acme" if "@" in text else text
            for code, out in (judge("fix: keep it\n\n" + text), judge("fix: keep it", name=somebody), judge("fix: keep it", by=somebody),
                              ask(TITLE="fix: " + text), ask(BODY=BODY + text), ask(BODY=BODY + f"<!-- {text} -->")):
                assert code == 1 and "1 problem" in out, (text, out)
                assert "camille" not in out and "aaaa" not in out, "a public log must not repeat the secret"


def test_remote():
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as remote:
        repository(d)
        git(remote, "init", "-q", "--bare")
        git(d, "remote", "add", "origin", remote)
        git(d, "push", "-q", "origin", "main")
        assert guard(d, "traces", "--all")[0] == 0
        git(d, "push", "-q", "origin", "main:refs/notes/tool")
        code, out = guard(d, "traces", "--all")
        assert code == 1 and "refs/notes/tool" in out, out


def test_push():
    """The hook reads what the commits say while they are still on this machine."""
    with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as remote:
        repository(d)
        for name in ("scripts/guard.py", ".githooks/pre-push"):
            Path(d, name).parent.mkdir()
            shutil.copy(GUARD.parent.parent / name, Path(d, name))
        Path(d, "scripts/check").write_text("#!/bin/sh\n")
        Path(d, "scripts/check").chmod(0o755)
        git(remote, "init", "-q", "--bare")
        git(d, "remote", "add", "origin", remote)
        git(d, "config", "core.hooksPath", ".githooks")
        say = lambda message: git(d, "commit", "--allow-empty", "--no-verify", "-qm", message)
        private = "/Users/" + "camille/x"

        def push(*refs):
            try:
                git(d, "push", "-q", "origin", *refs)
            except subprocess.CalledProcessError as refused:
                assert "home folder" in refused.stdout + refused.stderr and "camille" not in refused.stdout + refused.stderr, refused.stderr
                return False
            return True

        say(private)
        assert not push("main"), "the remote is still empty: the whole history goes out"
        git(d, "reset", "-q", "--hard", "HEAD~1")
        assert push("main")
        git(d, "switch", "-qc", "other")
        say(private)
        git(d, "switch", "-q", "main")
        say("fix: keep it")
        assert not push("other"), "the branch that goes out is not the one of the checkout"
        assert not push("main", "other") and push("main") and push(":main")
        git(d, "switch", "-qc", "removed")
        commit(d, {"notes.md": private})
        commit(d, {"notes.md": "clean"})
        assert not push("removed"), "the next commit removes it, the one before stays public"


def test_pull_request():
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        head = commit(d, {"a.py": "x\n" * 400, "tests/test_a.py": "x\n" * 900})
        ask = lambda title="fix(hook): keep it", body=BODY, at=head: guard(d, "pr", base, at, TITLE=title, BODY=body)
        assert ask() == (0, "pr: ok\n")
        assert ask(body=BODY.replace("\n", "\r\n"))[0] == 0
        assert ask(body=BODY.replace("Claude Opus", "human"))[0] == 0
        for wrong, expected in (
            (dict(title="Fixed stuff"), "title"),
            (dict(body=""), "Problem is empty"),
            (dict(body=BODY.replace("Codex.", "<!-- later -->")), "Not verified is empty"),
            (dict(body=BODY.replace("Closes #12", "Closes #")), "no issue"),
            (dict(body=BODY.replace("gpt-6", "Claude Sonnet")), "use another family"),
            (dict(body=BODY.replace("gpt-6", "")), "name both models"),
            (dict(at=commit(d, {"b.py": "x\n"})), "401 lines"),
        ):
            code, out = ask(**wrong)
            assert code == 1 and expected in out, (wrong, out)


def test_robot():
    """Dependabot names no issue and no model. That is accepted for the pinned actions, and for nothing else."""
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        ask = lambda head, opener, title="ci: bump actions/checkout from 6.0.2 to 6.0.3": guard(
            d, "pr", base, head, TITLE=title, BODY="Bumps it.", OPENER=opener)
        pins = commit(d, {".github/workflows/tests.yml": "uses: x\n"})
        assert ask(pins, "dependabot[bot]") == (0, "pr: ok\n")
        assert "no issue" in ask(pins, "somebody")[1]
        assert "title" in ask(pins, "dependabot[bot]", title="Bump it")[1]
        assert "no issue" in ask(base, "dependabot[bot]")[1], "a pull request that changes nothing moves no pinned action"
        more = commit(d, {"shell/bash": "x\n"})
        assert "rfd: shell/bash" in ask(more, "dependabot[bot]")[1]


def test_comments():
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        said = lambda files: guard(d, "pr", base, commit(d, files), TITLE="fix(hook): keep it", BODY=BODY)[1]
        # A heading of a document is no comment, a small file may start with its reason, and tests explain their cases.
        assert said({"a.py": "x\n" * 40 + "    # why\n" * 9, "b.md": "# title\n" * 90, "tests/c.py": "# case\n" * 90}) == "pr: ok\n"
        assert "comments: 11 lines of 51" in said({"a.py": "x\n" * 40 + "    # why\n" * 11})


def test_risky_files():
    """What runs before every command of an agent, or holds the sandbox, does not change without a page that says why."""
    with tempfile.TemporaryDirectory() as d:
        base = repository(d)
        head = commit(d, {"shell/bash": "x\n", "docs/rfd/0002-receipts.md": "x\n"})
        ask = lambda line: guard(d, "pr", base, head, TITLE="fix(shell): keep it", BODY=BODY + line)[1]
        assert "rfd: shell/bash" in ask("")
        assert "rfd: there is no RFD 7" in ask("RFD: 7\n")
        assert ask("RFD: 2\n") == ask("RFD: not needed, the exit code stays the same\n") == "pr: ok\n"
        assert "rfd: shell/bash" in ask("RFD: not needed\n")


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
            print("ok", name)
