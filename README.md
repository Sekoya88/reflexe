<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="Reflexe" width="420">
  </picture>
</h1>

<p align="center">
  <b>Your coding agent ran the tests. They failed. The pipe said 0.</b><br>
  Reflexe sits under the shell and tells the agent, in one line.<br>
  <a href="https://sekoya88.github.io/reflexe/">See the layer at work</a>
</p>

<p align="center">
  <a href="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml"><img src="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml/badge.svg?branch=main" alt="tests"></a><br>
  bash and zsh, macOS and Linux · no package to install · no service · nothing written in your settings
</p>

<p align="center"><img src="assets/hero.webp" width="860" alt="The tests fail with code 1, the pipe returns 0 and the agent believes it. With Reflexe under the shell, the 1 is caught, one line tells the agent, the full output is kept in a file, and the agent opens it and repairs."></p>

## The bug

```sh
npm test 2>&1 | tail -20     # npm returns 1, tail returns 0, the pipe says 0
```

Agents cut what they read, and a pipe returns the code of its last command. The agent's program records a success. The agent
often reads the failure in the text that is left. A hook, a loop that runs alone and `&& git commit` do not.

With Reflexe, the output of the command and its exit code stay the same. The agent reads one more line:

```
[reflexe] hidden failure: "npm test" exited with 1, the pipe returned 0 (exit codes: 1 0). Full output: /tmp/reflexe-1000/4711-1.txt
```

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/before-after-dark.svg">
  <img src="assets/before-after-light.svg" width="720" alt="The same command in two terminals. Without Reflexe, the agent runs the whole suite again to find the failure. With Reflexe, one line names the file to open.">
</picture></p>

See it now, without an agent:

```sh
git clone https://github.com/Sekoya88/reflexe && cd reflexe
bin/reflexe run -- bash -c 'bin/reflexe canary | tail -1'
```

## How often?

Public sessions of 304 people with seven agents, 56,257 shell commands: [one check in three](docs/research.md#1-checks-lose-their-exit-code)
throws its exit code away. A check is a test, a type check, a lint or a build.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/lost-dark.svg">
  <img src="assets/lost-light.svg" width="600" alt="Checks that lose their exit code: Claude Code 63.6 %, Pi 37.7 %, OpenCode 22.0 %, Gemini CLI 2.4 %, Codex 0.3 %.">
</picture></p>

So the records are wrong too. **Of the checks that these sessions call a success, 19 % are failures** (16 to 21 %). Whoever trains,
grades or compares agents on recorded sessions learns from these labels. `reflexe relabel` writes the real result of each check, or
says that nobody can tell: [how it was scored](docs/research.md#the-labels-of-recorded-sessions).

And you? `bin/reflexe audit` counts yours, on your machine, for each of your agents. Under 5 % of checks in a pipe, it tells you
that you do not need Reflexe.

## What the line changes

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/told-dark.svg">
  <img src="assets/told-light.svg" width="600" alt="Ten real agents, a check piped into tail. The model is told that the check failed: 0 of 10 agents without Reflexe, 10 of 10 with it, with a bash account and with a zsh account. 7 of the 10 run bash in both.">
</picture></p>

Ten real agents in a container without network, in front of a fake model: [the lab](lab/run.py) reads what this model receives.
Once a week, GitHub runs it with [the last version of each agent](.github/workflows/lab.yml).

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/rerun-dark.svg">
  <img src="assets/rerun-light.svg" width="600" alt="Claude Code, live. It runs the suite again just to read the error: 20 of 20 sessions when no file is named, 0 of 20 when the file is named. It says rightly that the suite fails: 0 of 18 without Reflexe, 18 of 18 with it.">
</picture></p>

Claude Code with a real model, on a pipe that we imposed: [the runs](docs/research.md#3-real-claude-code-with-and-without-the-layer).

## Why not `set -o pipefail`?

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/bench-dark.svg">
  <img src="assets/bench-light.svg" width="600" alt="Bare shell, pipefail and Reflexe on the pipes that agents write. The agent is told of a failure: 0 %, 96.1 %, 96.4 %. The whole output is in a file: 0 %, 0 %, 95.9 %. A healthy check is blamed: 1.6 %, 6.8 %, 1.6 %, and over 64 KB of output 1.6 %, 23.9 %, 1.6 %.">
</picture></p>

Use it when you write the command. An agent writes `| grep error | head`: a `grep` that finds nothing returns 1, a `head` that
leaves early kills the tests, and a green suite turns red. Reflexe tells of as many failures, blames no more healthy checks than
the bare shell, and keeps what `tail` cut. `pipefail` is still better at two things: it costs nothing, and `&&` stops by itself.

`python3 scripts/bench.py` prints this table: the 50 shapes of pipe that agents write most, weighed by how often they write them.
The bare shell and Reflexe get the same numbers on macOS and on Ubuntu 26.04. On Ubuntu, `pipefail` moves from one run to the next:
the check and `head` race. The table is the one of macOS.

## Load it

| You use | Do this |
| --- | --- |
| Claude Code | `claude plugin marketplace add Sekoya88/reflexe`, then `claude plugin install reflexe@sekoya88` |
| Codex, Cursor CLI, OpenCode, Pi, Gemini CLI, Qwen Code, Kimi Code, Goose, Cline | `bin/reflexe run -- codex`, and the same with the others |
| Copilot CLI | `bin/reflexe run -- copilot --bash-env` |
| Another agent on bash or zsh | `bin/reflexe run -- <agent>`, then the test below |
| Crush, OpenHands, PowerShell, fish | Out of reach today |

The test, for any of them: ask the agent to run `reflexe canary | tail -1`. It must see the `[reflexe]` line.

## What it does

| Command | What you get |
| --- | --- |
| Nothing: it is loaded with the agent | One line when a pipe hid a failure. What `tail`, `head` or `grep` cut stays in `$TMPDIR` for a day, 20 files at most, for you only |
| `touch ~/.reflexe/gate` | The pipe returns the code of the check, for hooks, loops and `&&`. Only where no healthy check can turn red: two public pipes in three |
| `reflexe audit` | How many checks lost their result in your past sessions, per agent, and how many the layer announced |
| `reflexe receipts` | Which checks still speak for the code as it is now: the last run of each one, its real result, and the files changed since. `--markdown` prints the table for a pull request |
| `reflexe relabel` | The real result of each recorded check, one JSON line each, for five agents |
| `reflexe doctor` | Tests the layer in your shells, looks for known traps, and says when an agent has a version that nobody has seen |
| `reflexe fix python` | Repairs a trap of this machine for your agents, not for your terminal: no `python`, no `timeout`, a zsh glob without a match |
| `reflexe night` | Finds the traps that nobody listed, in the folders you list in `~/.reflexe/folders.txt`. Your Claude Code writes a patch, your old commands run again in a sealed copy, and the patch waits until you read it |
| `touch ~/.reflexe/trial` | Does the line help you? Half of your sessions with Claude Code, OpenCode and Pi stay silent, and `reflexe audit` compares the two halves once each holds 430 sessions with a hidden failure. First set `cleanupPeriodDays` to 3650 in Claude Code |
| `touch ~/.reflexe/off` | Stops everything |

- **A healthy command does not change**: same output, same exit code, same variables, apart from
  [a few cases](docs/spec.md#11-known-limits). It pays about 1 ms, 2 to 10 ms when it holds a pipe, and up to 25 ms when an output
  is kept: `python3 scripts/cost.py`.
- **Nothing is sent**, except by the night, which only you start: 5 masked examples per trap, to Claude. `--dry-run` prints them
  first. The journal, `~/.reflexe/journal.tsv`, holds a time, a shell, a kind and exit codes, never the command.
- Outside its sandbox, Claude Code asks before it opens a kept output. `doctor` prints the rule that avoids the question.

## What it does not do

- It does not make agents better at their task: [nothing we measured shows that](docs/research.md#5-what-we-got-wrong). They notice
  93 % of these failures by themselves, in the text. It repairs what reads the code: hooks, loops, `&&`, and the records.
- It is not released. The night has only read invented sessions, and no other agent than Claude Code was seen with a real model.
  Versions: [harnesses.tsv](harnesses.tsv).
- No person and no model of another family has reviewed it yet. [What we got wrong so far](docs/research.md#5-what-we-got-wrong).

Tested on macOS, Debian and Ubuntu, with zsh 5.9 and bash 3.2 to 5.3.

## Licence

[MIT + NO CLAUDE](LICENSE), version 1.0. You may use, change, share and sell Reflexe, if you keep this licence with it and do not
knowingly give it to an Excluded Party: Anthropic, its affiliates and those who act for them. You may run it inside Claude Code:
section 2(c) says so. This licence gives an Excluded Party no right, neither to copy Reflexe nor to train or evaluate a model with
it. The commits before it stay under MIT. The source is public, but this is not [open source](https://opensource.org/osd): the
licence excludes somebody.

[RFD 1](docs/rfd/0001-tell-the-agent-what-the-shell-hides.md) · [RFD 2](docs/rfd/0002-a-receipt-for-each-check.md) · [Specification](docs/spec.md) ·
[Implementation plan](docs/plan.md) · [Research notes](docs/research.md) · [Contributing](CONTRIBUTING.md)
