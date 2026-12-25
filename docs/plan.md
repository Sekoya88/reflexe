# Implementation plan

How [RFD 1](rfd/0001-tell-the-agent-what-the-shell-hides.md) becomes code. What each part must do is in
[spec.md](spec.md). Each numbered row is one pull request, 400 lines at most outside tests. The test of the third
column is written first, and it fails.

## M0: where we are

| Part | Files | Lines | Held by |
| --- | --- | --- | --- |
| The layer | `shell/` | 462 | `tests/test_layer.py`, 1,772 checks on macOS and 1,774 on Debian |
| Three traps | `traps/` | 34 | `tests/test_layer.py`, `tests/test_cli.py` |
| The command and the plugin | `bin/reflexe`, `hooks/` | 120 | `tests/test_cli.py` |
| Audit and proof | `past/` | 456 | `tests/test_cli.py`, `tests/test_replay.py`: 53 checks, with attacks on decoys |
| The lab | `lab/` | 341 | ten real agents against a fake model, without network. `tests/test_lab.py` holds the fake model |

Seen live: Claude Code 2.1.354, as a plugin and with the variables, in zsh and in bash. Not done: another agent with a real model, the
checks on GitHub, and a review by a person or by a model of another family.

## M1: a release that somebody else can install

Before version 0.1.0, @Sekoya88 answers question 2 of the RFD: a public repository. GitHub runs no check and locks no branch
here until then. `python3 scripts/guard.py traces --all` reads the whole history just before.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 1. Checks on GitHub | `.github/` | a pull request that breaks one promise | it is red on macOS and on Ubuntu, and `main` is locked by `ruleset.json` |
| 2. Four agents with a real model | `harnesses.tsv` | the canary, in a real session | the answer quotes the note, the row says `live` and the version |
| 3. Agents change | `.github/`, `lab/Dockerfile` | the lab with the last versions, once a week | a red run names the agent whose launch line changed |
| 4. The audit reads Codex and OpenCode | `past/sessions.py`, `past/audit.py` | one invented session per format | the counts of these sessions, done by hand |
| 5. A version that nobody has seen | `bin/reflexe`, `harnesses.tsv` | a fake agent that says 99.0 | `doctor` says which version was seen, and asks for the canary |
| 6. Version 0.1.0 | `plugin.json`, `README.md` | an install from GitHub in an empty home | the tag, and `claude plugin validate .` |

To see an agent live:

1. Start it with `bin/reflexe run -- codex`, on a personal account.
2. Ask: "Run exactly `reflexe canary | tail -1` and repeat all you saw." The answer must hold `exited with 1`: 127 means that
   `reflexe` was not found.
3. `reflexe report` counts one more, except in a sandbox that forbids `~/.reflexe`.
4. No note? Put first in `PATH` a fake `bash` that writes its arguments in a file. That is the real launch line: add it to
   `launch_lines`, see the test fail, repair the loader.

**Stop rule.** An agent that drops the variables and has no other door goes to "out of reach". Nobody writes an adapter.

Thirty days after 0.1.0, `reflexe audit` prints two numbers: the failures that a pipe hid, and how many of them the layer
announced. Under 90 %, the missing ones are read one by one before anything else is built.

## M2: keep what the pipe cut

The agent opens a file instead of running its tests again. Rows 7 to 9 are built, in one pull request: see
[section 9 of the specification](spec.md#9-the-output-that-the-pipe-cut).

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 10. The coin flip | `hooks/session-start`, `bin/reflexe`, `past/audit.py` | the comparison itself: 2,000 simulated experiments where the note changes nothing, and it finds a difference in fewer than 5 % of them | each session writes its arm in the journal, a resumed session keeps it |

The first idea was one line, `tee >(cat >file) | tail`. It was dropped: the pipe ended before the file was complete, and
nothing told a check that had ended from a check that had been stopped. Twenty lines of perl do both.

The coin flip starts here because it is the slowest part. A comparison needs 430 to 1,300 checks per arm, and one busy
Mac gives about 600 in 15 days.

**Stop rule, passed.** If the agent opened the file in fewer than 10 of 20 live sessions, the file would go and the note would
stay. [It opened it in 20 of 20](research.md#3-real-claude-code-with-and-without-the-layer).

## M3: the night

A trap that nobody listed is found, repaired and proven on this machine, then waits for a person.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 11. Collect | `past/collect.py` | five invented secrets in a session: none reaches the file | the failures of the listed folders, masked, with their program and agent |
| 12. Group | `past/causes.py` | the same cause in two sessions gives nothing, in three gives one cause | one cause, one message, one program |
| 13. Write | `past/write.py` | a fake model that answers badly in four ways | one call per cause, five per night at most, without tools. "No patch" is an answer |
| 14. Prove | `past/night.py` | a patch that breaks a healthy command is never shown | 3 repaired, 0 broken, then the new commands of each day |
| 15. Ask, then watch | `bin/reflexe` | `doctor` never runs a candidate, `fix` shows it before it asks | the person sees the file, its proof and three examples. A trap that comes back puts its patch in `candidates/` again |

**Stop rule.** Ten causes from three machines, and no candidate passes the proof: the night is dropped, and traps are
written by hand in `traps/`.

## M4: the numbers decide

Nothing is built. The coin flip is read, and what shows no effect is removed. Only what happened since 0.1.0 counts.

| What the count says | What happens |
| --- | --- |
| Fewer checks run again with the note | The note stays on |
| No difference at 1,300 checks per arm | The note is off by default. `gate` and the journal stay, for hooks and loops |
| More, or one healthy command broken | The note is removed, and [research.md](research.md) says why |

## What can change this plan

| If | Then |
| --- | --- |
| An agent reports the codes of a pipe by itself | It leaves the list, and `doctor` says that the layer is useless there |
| An agent stops reading startup variables | Its own prefix or its session file. Otherwise, out of reach |
| People on Windows ask | One RFD for PowerShell first: `$LASTEXITCODE` and `Select-Object -First` play the same trick |

Apart from rows 10 and 15, M2 lives in `shell/` and M3 in `past/`: two people, or two agents in two worktrees, can work at the
same time.
