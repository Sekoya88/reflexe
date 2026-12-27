# Implementation plan

How [RFD 1](rfd/0001-tell-the-agent-what-the-shell-hides.md) and [RFD 2](rfd/0002-a-receipt-for-each-check.md) become code. What each part must do is in
[spec.md](spec.md). Each numbered row is one pull request, 400 lines at most outside tests. The test of the third
column is written first, and it fails.

## M0: where we are

| Part | Files | Held by |
| --- | --- | --- |
| The layer | `shell/` | `tests/test_layer.py`, in zsh and in bash |
| Three traps | `traps/` | `tests/test_layer.py`, `tests/test_cli.py` |
| The command and the plugin | `bin/reflexe`, `hooks/` | `tests/test_cli.py` |
| Audit and proof | `past/` | `tests/test_sessions.py`, one invented session for each of five agents. `tests/test_replay.py`: 55 checks, with attacks on decoys |
| The real results | `past/relabel.py`, `past/verdict.py`, `past/reading.py` | `tests/test_relabel.py`: 26 commands with their exit code, 29 outputs as real tools write them |
| The night | `past/night.py` | `tests/test_night.py`: invented sessions, a fake model that answers badly in eight ways |
| The lab | `lab/` | ten real agents against a fake model, without network. Six with a small open one. A bench asks two of these to repair a bug behind a pipe: [its runs are not over](https://github.com/Sekoya88/reflexe/issues/88). `tests/test_lab.py` holds the fake model, `tests/test_live.py` the rule that reads an answer, `tests/test_repair.py` the bugs and the rule that says if one is gone |
| The receipts | `past/receipts.py` | `tests/test_receipts.py`: a repository where files change after a check, and the hook that says it once |
| The coin flip | `past/trial.py`, and `shell/trial.sh` in the layer | `tests/test_trial.py`: 2,000 simulated trials where the note changes nothing find a difference in fewer than 5 % of them |
| The benchmark and the charts | `scripts/bench.py`, `scripts/charts.py` | `tests/test_bench.py`. `scripts/check` fails when a chart is older than its numbers |

Seen live: Claude Code 2.1.354, as a plugin and with the variables, in zsh and in bash. Six other agents, with small open models, in the
container of the lab, in bash. Not done: another agent with a large model, and a review by a person or by a model of another family.

## M1: a release that somebody else can install

The repository is public since 25 December 2026: `python3 scripts/guard.py traces --all` read the whole history just before.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 1. Checks on GitHub | `.github/` | a pull request that breaks one promise | done: [pull request 19](https://github.com/Sekoya88/reflexe/pull/19) is red on macOS and on Ubuntu, and cannot be merged |
| 2. Other agents with a real model | `harnesses.tsv`, `lab/live.py` | a suite that fails behind a pipe, with the layer and without it | done for six, with small models: the note arrived in 110 of 110 sessions, and [one model of two mostly believed it](research.md#other-agents-with-small-open-models). With a large one, to do: the canary, and an answer that quotes the note |
| 3. Agents change | `.github/`, `lab/Dockerfile` | the lab with the last versions, once a week | done: a red run names the agent that lost the note, a warning shows a launch line that changed |
| 4. A version that nobody has seen | `bin/reflexe`, `harnesses.tsv` | a fake agent that says 99.0 | done: `doctor` says which version was seen, and asks for the canary |
| 5. Version 0.1.0 | `README.md` | an install from GitHub in an empty home | the tag, a name for people: the installs follow `main`. `.claude-plugin/plugin.json` holds no number, or `claude plugin update` would never see a new commit |
| 6. Install in one line | `hooks/`, `package.json`, `lab/` | the lab types the line of the README | done for Claude Code, Pi and OpenCode |

To see an agent live without an account, put a model of this machine behind it: `python3 lab/live.py` prints how, with Ollama. With an
account:

1. Start it with `bin/reflexe run -- codex`, on a personal account.
2. Ask: "Run exactly `reflexe canary | tail -1` and repeat all you saw." The answer must hold `exit code 1`: 127 means that
   `reflexe` was not found.
3. `reflexe report` counts one more, except in a sandbox that forbids `~/.reflexe`.
4. No note? Put first in `PATH` a fake `bash` that writes its arguments in a file. That is the real launch line: add it to
   `launch_lines`, see the test fail, repair the loader.

**Stop rule.** An agent that drops the variables and has no other door goes to "out of reach". Nobody writes an adapter.

Thirty days after 0.1.0, `reflexe audit` prints three numbers: the failures that a pipe hid, how many of them the layer
announced, and how many are in sessions without a single note, where it may not have been loaded. Leave the last ones out: if
the layer announced under 90 % of the others, the missing ones are read one by one before anything else is built.

## M2: keep what the pipe cut

The agent opens a file instead of running its tests again. It is built, in one pull request: see
[section 9 of the specification](spec.md#9-the-output-that-the-pipe-cut). So is the comparison: see [the coin flip](spec.md#the-coin-flip).

The first idea was one line, `tee >(cat >file) | tail`. It was dropped: the pipe ended before the file was complete, and
nothing told a check that had ended from a check that had been stopped. Twenty lines of perl do both.

The coin flip starts here because it is the slowest part: a comparison needs 430 sessions with a hidden failure per half, over
three months on one busy Mac.

**Stop rule, passed.** If the agent opened the file in fewer than 10 of 20 live sessions, the file would go and the note would
stay. [It opened it in 20 of 20](research.md#3-real-claude-code-with-and-without-the-layer).

## M3: the night

A trap that nobody listed is found, repaired and proven on this machine, then waits for a person. It is built, in three pull
requests: see [section 10 of the specification](spec.md#10-the-night). One row is left.

| Pull request | Files | First test | Done when |
| --- | --- | --- | --- |
| 7. Shadow | `past/night.py` | a patch that breaks a command of today is named, and stays on until a person decides | the proof says how many times the patch fired without harm |

**Stop rule.** Ten causes from three machines, and no candidate passes the proof: the night is dropped, and traps are
written by hand in `traps/`.

## M4: the numbers decide

Nothing is built. The coin flip is read, and what shows no effect is removed. Only what happened since 0.1.0 counts.

| What the count says | What happens |
| --- | --- |
| Fewer checks run again with the note | The note stays on |
| No difference at 430 sessions per half | The note is off by default. `gate` and the journal stay, for hooks and loops |
| More, or one healthy command broken | The note is removed, and [research.md](research.md) says why |

## What can change this plan

| If | Then |
| --- | --- |
| An agent reports the codes of a pipe by itself | It leaves the list, and `doctor` says that the layer is useless there |
| An agent stops reading startup variables | Its own prefix or its session file. Otherwise, out of reach |
| More than 1 % of the repositories that run a check would hide a failure | `reflexe ci` is built. On 2026-12-26 it was 0.5 %: [the count](research.md#9-the-same-trap-in-the-workflows-of-github) |
| People on Windows ask | One RFD for PowerShell first: `$LASTEXITCODE` and `Select-Object -First` play the same trick |
