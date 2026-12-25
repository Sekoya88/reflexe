# Implementation plan

How [RFD 1](rfd/0001-tell-the-agent-what-the-shell-hides.md) becomes code. What each part must do is in
[spec.md](spec.md). Each numbered row is one pull request, 400 lines at most outside tests. The test of the third
column is written first, and it fails.

## M0: where we are

| Part | Files | Lines | Held by |
| --- | --- | --- | --- |
| The layer | `shell/` | 324 | `tests/test_layer.py`, 696 checks on macOS and 698 on Debian and Ubuntu |
| Three traps | `traps/` | 34 | `tests/test_layer.py`, `tests/test_cli.py` |
| The command and the plugin | `bin/reflex`, `hooks/` | 120 | `tests/test_cli.py` |
| Audit and proof | `past/` | 456 | `tests/test_cli.py`, `tests/test_replay.py`: 53 checks, with attacks on decoys |

Seen live: Claude Code 2.1.354, as a plugin and with the variables, in zsh and in bash. Not done: any other agent live, the
checks on GitHub, and a review by a person or by a model of another family.

## M1: a release that somebody else can install

Before the first pull request, @Sekoya88 answers questions 1 and 2 of the RFD: the name, then a public repository. GitHub runs
no check and locks no branch here until then. `python3 scripts/guard.py traces --all` reads the whole history just before.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 1. Checks on GitHub | `.github/` | a pull request that breaks one promise | it is red on macOS and on Ubuntu, and `main` is locked by `ruleset.json` |
| 2. Codex, live | `harnesses.tsv`, `launch_lines` in `tests/test_layer.py` | the canary, in a real session | the answer quotes the note, the row says `live` and the version |
| 3. OpenCode, Pi, Gemini CLI, live | the same two | the same | three more rows |
| 4. The audit reads Codex and OpenCode | `past/sessions.py`, `past/audit.py` | one invented session per format | the counts of these sessions, done by hand |
| 5. A version that nobody has seen | `bin/reflex`, `harnesses.tsv` | a fake agent that says 99.0 | `doctor` says which version was seen, and asks for the canary |
| 6. Version 0.1.0 | `plugin.json`, `README.md` | an install from GitHub in an empty home | the tag, and `claude plugin validate .` |

To see an agent live:

1. Start it with `bin/reflex run -- codex`, on a personal account.
2. Ask: "Run exactly `reflex canary | tail -1` and repeat all you saw." The answer must hold `exited with 1`: 127 means that
   `reflex` was not found.
3. `reflex report` counts one more, except in a sandbox that forbids `~/.reflex`.
4. No note? Put first in `PATH` a fake `bash` that writes its arguments in a file. That is the real launch line: add it to
   `launch_lines`, see the test fail, repair the loader.

**Stop rule.** An agent that drops the variables and has no other door goes to "out of reach". Nobody writes an adapter.

Thirty days after 0.1.0, `reflex audit` prints two numbers: the failures that a pipe hid, and how many of them the layer
announced. Under 90 %, the missing ones are read one by one before anything else is built.

## M2: keep what the pipe cut

The agent opens a file instead of running its tests again.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 7. The reader becomes a function | `shell/keep` | the commands of `test_same_as_native`, with `tail`, `head` and `grep` replaced | same output, same code |
| 8. The note names the file | `shell/bash`, `shell/status.zsh` | a healthy check leaves no file, the 21st file removes the first | mode 600, 5 MB at most |
| 9. The checks that `head` stopped | `shell/keep`, `shell/check.awk` | `pytest \| head -1` speaks, `yes \| head -1` still ends | the failures behind `head` are announced |
| 10. The coin flip | `hooks/session-start`, `bin/reflex`, `past/audit.py` | the comparison itself: 2,000 simulated experiments where the note changes nothing, and it finds a difference in fewer than 5 % of them | each session writes its arm in the journal, a resumed session keeps it |

The heart of 7:

```sh
tail() { tee >(command head -c 5000000 >"$__reflex_full"; command cat >/dev/null) | command tail "$@"; }
```

What will break it, so what is tested first:

- `pytest | tail -5; tail -3 notes.txt`: the second `tail` reads a file. The function acts only when its input is a pipe
  and no file is named.
- `vitest | head -50` in watch mode never ends. Once the reader has left, the check gets 30 seconds, then dies as today.
- `tail -f`, `grep -c`, binary output, a full disk: the real program answers, and the copy is given up.

The coin flip starts here because it is the slowest part. A comparison needs 430 to 1,300 checks per arm, and one busy
Mac gives about 800 in 30 days.

**Stop rule.** A reader whose function changes one of the commands of row 7 is not replaced. If the agent opens the file in
fewer than 10 of 20 live sessions, the file goes and the note stays.

## M3: the night

A trap that nobody listed is found, repaired and proven on this machine, then waits for a person.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 11. Collect | `past/collect.py` | five invented secrets in a session: none reaches the file | the failures of the listed folders, masked, with their program and agent |
| 12. Group | `past/causes.py` | the same cause in two sessions gives nothing, in three gives one cause | one cause, one message, one program |
| 13. Write | `past/write.py` | a fake model that answers badly in four ways | one call per cause, five per night at most, without tools. "No patch" is an answer |
| 14. Prove | `past/night.py` | a patch that breaks a healthy command is never shown | 3 repaired, 0 broken, then the new commands of each day |
| 15. Ask, then watch | `bin/reflex` | `doctor` never runs a candidate, `fix` shows it before it asks | the person sees the file, its proof and three examples. A trap that comes back puts its patch in `candidates/` again |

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
| Somebody has the `reflex` of the Python framework | The name `reflex-layer`, before 0.1.0 and never after |
| People on Windows ask | One RFD for PowerShell first: `$LASTEXITCODE` and `Select-Object -First` play the same trick |

Apart from rows 10 and 15, M2 lives in `shell/` and M3 in `past/`: two people, or two agents in two worktrees, can work at the
same time.
