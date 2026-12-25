# RFD 2: a receipt for each check

| | |
| --- | --- |
| Status | Proposed |
| Author | @Sekoya88, written with Claude Opus |
| Date | 2026-12-25 |
| Decision asked | Is reading the sessions afterwards enough, without a change in `shell/`? |

**TLDR.** A check that passed proves something about the files it read. `reflexe receipts` says which checks an agent ran in a
repository, what each one really answered, and what changed since it started.

## Problem

An agent runs the tests, they pass, it edits two more files and says "all green". No exit code was lost, so the layer of
[RFD 1](0001-tell-the-agent-what-the-shell-hides.md) has nothing to say. The sentence still rests on code that no check has seen.

In the public sessions that we read, this is the case for NUMBER of the sessions that ran a check.

The person who reads "all green" in a pull request cannot see it either: neither the time of the run nor the time of the last edit is there.

## Decision

Nothing changes in `shell/`. The agents already write what they ran, when, and what came back. A receipt is read afterwards in these
files, for the five agents that `past/sessions.py` understands, and compared with the files on disk now.

## What it does

- It keeps the last run of each check of the last 7 days, in this checkout: its kind, its text and its folder.
- It gives the real result: passed, failed, or unknown. A success needs the exit code of the check itself, or a layer that is known to
  be loaded in that session and that said nothing.
- It names the files whose date is later than the start of the check, the files that are gone, and says if `HEAD` moved.
- It ends with one sentence, and with the exit code 0 only if a test ran, every check passed and no file changed since.
- `--markdown` prints the same for the Proof section of a pull request, with the commit and the tree.
- `--stop` is a `Stop` hook for Claude Code, off by default. It tells the agent once that files changed since its last test. The agent
  chooses: run it again, or say that it was not checked.

## What it does not

- It never runs a check. It says what it saw.
- It does not say that the code is right, nor that the check covers the files that changed.
- It does not forbid. The hook speaks once for one state, then lets the agent stop.
- It sends nothing. The hook alone keeps something: one short file per repository, to know what it already said.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Record each check in the shell layer | It runs before every command, and its journal promises to hold no command. The sessions already hold all of it |
| A hash of the tree at each check | Exact, but someone has to compute it when the check starts: again the layer, and time added to each check of a large repository |
| Run the checks again | The only real proof, and the job of CI. It can take an hour, or write in a database |
| A cache, as Turborepo or Bazel | It knows the inputs of each task because the project declares them. Most projects do not, and one that does should use it |

## What would stop it

- The measured share is under 5 % of the sessions: the command stays, the hook goes.
- In 20 live sessions, the agent ignores the sentence of the hook more often than it follows it: the hook goes.
- An agent shows the age of its checks by itself: it leaves the list.

## Open questions

1. **Does a date say enough?** `touch` moves it without a change, and `cp -p` changes a file without moving it. In the meantime: a date.
2. **When does a check stop counting?** A single test that failed on Monday and was never run again keeps the answer red, even if the
   whole suite passed since. In the meantime: `--days 1`.
3. **Should the hook be on in the plugin?** Not before the count of the 20 sessions. Owner: @Sekoya88.
