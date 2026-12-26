"""Rules a machine can hold: no private trace in Git, and a pull request that can be reviewed.

guard.py traces              the files of this checkout
guard.py traces A..B         every version of every file between two commits, and what the commits say
guard.py traces --all        the whole history and what the remote holds, before the repository becomes public
guard.py pr BASE HEAD        title, size, comments, RFD and description, read from TITLE, BODY and OPENER
"""
import os
import re
import subprocess
import sys
from pathlib import Path

LINES_MAX = 400
BLOB_BYTES_MAX = 2_000_000
WORDS = Path(os.environ.get("REFLEXE_PRIVATE_WORDS", Path.home() / ".reflexe/private-words.txt"))
SESSION_FILE = re.compile(r"\.(jsonl|db|db-wal|db-shm|sqlite)$|(^|/)folders\.txt$")
UNCOUNTED = re.compile(r"(^|/)(tests/|test_[^/]*\.py$)|\.lock$")
PRIVATE = {
    "home folder": r"/(?:Users|home)/(?!(?:me|runner)\b)[A-Za-z][\w.-]*",
    # The two exceptions are written by programs, and belong to nobody.
    "email": r"\b(?!noreply@|support@github\.com\b)[\w.+-]+@(?!(?:[\w-]+\.)*(?:example\.com|noreply\.github\.com)\b)(?:[A-Za-z][\w-]*\.)+[A-Za-z]{2,}\b",
    "key": r"\b(?:sk-(?:ant-|proj-)?|gh[pousr]_|github_pat_|xox[abp]-|AKIA)[\w-]{16,}|BEGIN [A-Z ]*PRIVATE KEY",
}
# What GitHub gives to a person who hides their address, and what its own merge button writes.
NOREPLY = re.compile(r"[^\s@]+@users\.noreply\.github\.com|noreply@github\.com")
FAMILIES = {"anthropic": "claude|opus|sonnet|fable", "openai": "gpt|codex", "google": "gemini", "xai": "grok", "human": "human"}
TITLE = re.compile(r"(feat|fix|docs|refactor|perf|test|build|ci|chore|revert)(\([a-z0-9-]+\))?!?: \S.*")
SECTIONS = ("Problem", "Why now", "Approach", "Proof", "Not verified")
# They run before each command of an agent, hold the sandbox, or send something out.
RISKY = re.compile(r"(shell|hooks)/|past/(replay|night)\.py$")
COMMENTS_FREE = 10
# It names no issue and no model: it only moves the actions that the workflows pin.
ROBOT = "dependabot[bot]"


def git(*args, stdin=None):
    return subprocess.run(["git", *args], input=stdin, capture_output=True, check=True).stdout


def private_words():
    if not WORDS.exists():
        print(f"note: {WORDS} is missing, private words are not checked")
        return []
    return [w.strip() for w in WORDS.read_text().splitlines() if w.strip()]


def private():
    patterns, words = {k: re.compile(v) for k, v in PRIVATE.items()}, private_words()
    if words:
        patterns["private word"] = re.compile("|".join(map(re.escape, words)), re.I)
    return patterns


def hits(place, text, patterns):
    """The value stays out of the log: CI logs are public."""
    return [f"{place}:{text.count(chr(10), 0, hit.start()) + 1}: {name}" for name, pattern in patterns.items() for hit in pattern.finditer(text)]


def versions(scope):
    """Path and content of each file to judge, one at a time."""
    if scope is None:
        for path in git("ls-files", "-z").decode().split("\0")[:-1]:
            if Path(path).is_file():
                yield path, Path(path).read_bytes()
        return
    for line in git("rev-list", "--objects", scope).decode().splitlines():
        sha, _, path = line.partition(" ")
        if path and git("cat-file", "-t", sha).strip() == b"blob":
            yield path, git("cat-file", "blob", sha)


def hidden_refs():
    """Refs of the remote that GitHub shows on no page: some tools push their own notes there."""
    if b"origin" not in git("remote").split():
        return []
    refs = [row.split("\t")[1] for row in git("ls-remote", "origin").decode().splitlines()]
    return [f"remote {ref}: neither a branch nor a tag, delete it" for ref in refs if not re.match(r"HEAD$|refs/(heads|tags|pull)/", ref)]


def traces(scope):
    patterns, found = private(), []
    for path, content in versions(scope):
        head = content[:200].replace(b" ", b"")
        if SESSION_FILE.search(path) and not (path.startswith("tests/") and b'"synthetic":true' in head):
            found.append(f"{path}: a session file, or a fixture that does not say it is synthetic")
        if len(content) > BLOB_BYTES_MAX:
            found.append(f"{path}: {len(content)} bytes, too big to be checked")
            continue
        found += hits(path, content.decode("utf-8", "replace"), patterns)
    if scope:
        log = git("log", "-z", "--format=%h%n%ae%n%ce%n%an%n%cn%n%B", scope).decode("utf-8", "replace")
        for sha, *mails, author, committer, message in (row.split("\n", 5) for row in log.split("\0")[:-1]):
            if not all(map(NOREPLY.fullmatch, mails)):
                found.append(f"commit {sha}: written with a real email, use your GitHub noreply address")
            found += hits(f"commit {sha}, message", message, patterns) + hits(f"commit {sha}, names", f"{author}\n{committer}", patterns)
    if scope == "--all":
        found += hidden_refs()
    return sorted(set(found))


def family(name):
    return next((f for f, words in FAMILIES.items() if re.search(words, name, re.I)), None)


def comments_added(base, head):
    skipped = [f":(exclude){path}" for path in ("tests", "scripts/test_*", "*.md", "*.tsv", "*.svg", "*.json")]
    diff = git("diff", "--unified=0", "--no-renames", f"{base}...{head}", "--", ".", *skipped).decode("utf-8", "replace")
    lines = [line[1:].strip() for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++ ")]
    return sum(line.startswith("#") and not line.startswith("#!") for line in lines), sum(map(bool, lines))


def missing_rfd(head, paths, body):
    risky = next(filter(RISKY.match, paths), None)
    answer = re.search(r"^RFD:[ \t]*(?:(\d+)|not needed, \S.*)$", body, re.M)
    if risky and not answer:
        return [f"rfd: {risky} runs before a command, holds the sandbox or sends something: write RFD: 1, or RFD: not needed, and why"]
    if answer and answer[1] and f"docs/rfd/{int(answer[1]):04}-".encode() not in git("ls-tree", "--name-only", head, "docs/rfd/"):
        return [f"rfd: there is no RFD {answer[1]}"]
    return []


def pull_request(base, head, title, body, opener):
    found = []
    if not TITLE.fullmatch(title):
        found.append('title: write it like "fix(hook): keep the command when the file is broken"')
    rows = [r.split("\t") for r in git("diff", "--numstat", "--no-renames", f"{base}...{head}").decode().splitlines()]
    size = sum(int(a) + int(b) for a, b, path in rows if a != "-" and not UNCOUNTED.search(path))
    if size > LINES_MAX:
        found.append(f"size: {size} lines outside tests, {LINES_MAX} at most, split it")
    comments, lines = comments_added(base, head)
    if comments > COMMENTS_FREE and comments * 5 > lines:
        found.append(f"comments: {comments} lines of {lines} added, a fifth at most")
    if opener == ROBOT and rows and all(path.startswith(".github/workflows/") for *_, path in rows):
        return found
    patterns = private()
    found += hits("title", title, patterns) + hits("description", body, patterns)
    body = re.sub(r"<!--.*?-->", "", body.replace("\r", ""), flags=re.S)
    found += missing_rfd(head, [path for *_, path in rows], body)
    parts = dict(re.findall(r"^## (.+?)\n(.*?)(?=^## |\Z)", body, re.S | re.M))
    found += [f"description: the section {s} is empty" for s in SECTIONS if not parts.get(s, "").strip()]
    if not re.search(r"\bCloses #\d+", body):
        found.append("description: no issue, write Closes #12")
    names = {k: (re.search(rf"^{k}:[ \t]*(.+)$", body, re.M) or [None, ""])[1] for k in ("Written by", "Reviewed by model")}
    author, reviewer = (family(n) for n in names.values())
    if author is None or reviewer in (None, "human"):
        found.append(f"review: name both models, one of {', '.join(FAMILIES)}")
    elif author == reviewer:
        found.append(f"review: {author} wrote it and {reviewer} reviewed it, use another family")
    return found


def main(args):
    if args[:1] == ["traces"] and len(args) <= 2:
        problems = traces(*args[1:] or [None])
    elif args[:1] == ["pr"] and len(args) == 3:
        problems = pull_request(args[1], args[2], os.environ["TITLE"], os.environ.get("BODY", ""), os.environ.get("OPENER"))
    else:
        sys.exit(__doc__)
    for p in problems:
        print("refused:", p)
    print(f"{args[0]}: {len(problems)} problem(s)" if problems else f"{args[0]}: ok")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
