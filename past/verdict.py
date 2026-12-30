"""What a recorded command really says of the checks it ran: the note of the layer, the exit code when it is theirs, then the text."""
import functools
import os
import re
import shlex
from typing import NamedTuple

import audit
import reading

TEXT_MAX = 100
HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)??[ \t]*\2[ \t]*(?=\n|\Z)", re.S)
TOKEN = re.compile(r"\\.|'[^']*'|\"(?:\\.|[^\"\\])*\"|`[^`]*`|[<>]&|&>|\|\||&&|\|&|(?<![^\s;&|()])#[^\n]*|.", re.S)
KEYWORD = re.compile(r"(?:(?:then|do|else|elif|if|while|until|!)[ \t]+)+")
BRANCH = re.compile(r"(?:then|do|else|elif|if|while|until|for|case|select|function|fi|done|esac|!)(?:\s|$)")
# With one of these words, the silence of the layer can have another cause than a success.
HIDES = re.compile(r"\$\(|`|[<>]\(|\(\)|\bset -|\b(?:trap|source|function|PIPESTATUS|LINENO)\b")
BACKGROUND = re.compile(r"\A(?:Command|Not started)\b[^\n]*\bbackground")
PIPEFAIL = re.compile(r"(?:[A-Za-z_]\w*=\S* )*(?:set -\w*o|setopt) pipefail\b")
# The second wording is an older one: a recorded session keeps it.
NOTE = re.compile(r"^\[reflexe\] hidden failure: (\".*\") (?:failed with exit code \d+, and|exited with \d+,) the pipe", re.M)


class Step(NamedTuple):
    """One pipe of a command."""
    folder: str
    sure: bool  # False behind a `cd` that only the shell can follow.
    text: str  # Its first member, without redirections.
    branch: bool
    piped: bool
    then: str  # What stands after it.


class Verdict(NamedTuple):
    kind: str
    step: Step
    index: int  # Where the step stands in the command, -1 when it cannot be split.
    state: str
    why: str


def after(folder, sure, text):
    """Where the shell stands after a command that may be a cd."""
    if not re.match(r"cd(\s|$)", text):
        return folder, sure
    try:
        words = [word for word in shlex.split(text)[1:] if word != "--"]
    except ValueError:
        words = []
    if len(words) != 1 or re.search(r"^-$|[$`*?]", words[0]):
        return folder, False
    target = os.path.expanduser(words[0])
    return os.path.normpath(os.path.join(folder, target)), sure or os.path.isabs(target)


def steps(command, folder):
    found, members, member, depth, here, outside = [], [], "", 0, (folder, True), []
    for token in [*TOKEN.findall(HEREDOC.sub(r"\3", command)), "\n"]:
        blank = not member.strip()
        if token[0] == "#" and len(token) > 1 or token == "\n" and members and blank:
            continue  # After a `|`, the pipe goes on in the next line.
        if token in ("(", "{") and (depth or not blank):
            depth += 1
        elif token in (")", "}") and depth:
            depth -= 1
        elif not depth and token in ("|", "|&"):
            members, member = [*members, member], ""
            continue
        elif not depth and token in ("||", "&&", ";", "&", "\n", "(", ")", "{", "}"):
            first, piped = (members or [member])[0].strip(), bool(members)
            if first:
                text = " ".join(re.sub(r"\s*(?:\s\d|&)?>.*", "", KEYWORD.sub("", first, count=1), flags=re.S).split())
                found.append(Step(*here, text, bool(BRANCH.match(first)), piped, token))
                here = here if piped or token == "&" else after(*here, text)
            elif found and (found[-1].then in ")};\n" and (piped or token != "\n") or token == "&"):  # What follows a group follows its last command.
                found[-1] = found[-1]._replace(then="|" if piped else token)
            if token == "(":
                outside.append(here)
            elif token == ")" and outside:
                here = outside.pop()
            members, member = [], ""
            continue
        member += " " if token == "\\\n" else token
    return found


@functools.lru_cache(maxsize=None)
def table():
    rows = [row.split("\t") for row in (audit.SHELL / "checks.tsv").read_text().splitlines()]
    known = {kind: "|".join(ere for one, ere in rows if one == kind) for kind, _ in rows}
    # An option can take the next starter for its value: two readings each time, and 20 of them held `re` for 10 s. `awk` has no such trouble.
    return [(kind, re.compile(f"(?:[A-Za-z_][A-Za-z0-9_]*=[^ ]* +)*(?:{known['runner']}){{0,6}}(?:[^ ]*/)?(?:{known[kind]})(?: |$)")) for kind in ("test", "types", "lint", "build", "write")]


def kind_of(text):
    kind = next((kind for kind, check in table() if check.match(re.sub("['\"]", "", text))), None)
    return kind if kind in audit.KINDS else None


def start(parts, index):
    """Where its chain of `&&` and `||` starts."""
    while index and parts[index - 1].then in ("&&", "||"):
        index -= 1
    return index


def certain(parts, index):
    """Does the exit code 0 of the command say that this check ran and passed?"""
    chain, follows = start(parts, index), [part.then for part in parts]
    return (not any(part.branch for part in parts) and "||" not in follows[chain:index] and set(follows[index:-1]) <= {"&&"}
            and follows[-1] not in ("&", "|"))


def result(call, parts, index, place, loaded):
    part, output = parts[index], call.output
    if output is None or BACKGROUND.match(output):
        return "unknown", "no answer in the session" if output is None else "it went on in the background"
    names, texts = "\n".join(NOTE.findall(output)), [f'"{one.text[:TEXT_MAX]}"' for one in parts if one.piped]
    # A note that names no check of this command is about one of them all the same.
    if part.piped and names and (f'"{part.text[:TEXT_MAX]}"' in names or not any(text in names for text in texts)):
        return "failed", "the layer announced it"
    passed, sound = call.exit == 0 and not call.failed, certain(parts, index)
    kept = sound and (not part.piped or passed and any(PIPEFAIL.match(one.text) for one in parts[:index]))
    if kept and call.exit:
        return "failed", f"exit code {call.exit}"
    if not (kept and passed) and reading.of(call.command, output) == "failed":
        return "failed", "its text shows a failure"
    silent = loaded and passed and sound and place == "pipe" and index == len(parts) - 1 and len(texts) == 1 and not HIDES.search(call.command)
    if passed and (kept or silent):
        return ("passed", "exit code 0" if kept else "the layer was loaded and said nothing") if part.sure else ("unknown", "its folder cannot be told")
    return "unknown", "a pipe hid the code" if part.piped else "no exit code" if call.exit is None else "another command hid the code"


def of(call, loaded=False):
    """The steps of a command, and a verdict for each check. A success is never read in the text alone."""
    parts, judged = steps(call.command, call.folder), audit.judge(call.command)
    mine = [(index, kind_of(part.text)) for index, part in enumerate(parts) if kind_of(part.text)]
    # The judge of the layer decides what is a check. Where the two readings differ, nothing is certain.
    if [kind for _, kind in mine] != [kind for kind, *_ in judged]:
        whole = Step(call.folder, False, " ".join(call.command.split()), False, False, "\n")
        return parts, [Verdict(kind, whole, -1, "unknown", "the command cannot be split") for kind, *_ in judged]
    return parts, [Verdict(kind, parts[index], index, *result(call, parts, index, place, loaded)) for (index, kind), (_, place, _) in zip(mine, judged)]
