<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="Reflexe" width="420">
  </picture>
</h1>

<p align="center">
  <b>Your tests failed. Your shell said they passed.</b><br>
  Reflexe tells your coding agent what really happened, in one line.
</p>

<p align="center">
  <a href="#try-it">Try it</a> ·
  <a href="#do-i-need-it">Do I need it?</a> ·
  <a href="#install-it">Install it</a> ·
  <a href="#questions-people-ask">Questions</a> ·
  <a href="https://sekoya88.github.io/reflexe/">Watch it work</a>
</p>

<p align="center"><img src="assets/hero.webp" width="860" alt="The tests fail with code 1, the pipe returns 0 and the agent believes it. With Reflexe under the shell, the 1 is caught, one line tells the agent, the full output is kept in a file, and the agent opens it and repairs."></p>

<p align="center">
  <a href="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml"><img src="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml/badge.svg?branch=main" alt="tests"></a><br>
  bash and zsh, macOS and Linux. No package, no service, nothing written in your settings.
</p>

## The problem

Coding agents like short outputs. So instead of `npm test`, they often write this:

```sh
npm test | tail -20
```

"Run the tests, and show me the last 20 lines." It looks harmless. But a shell gives one result for the whole line, and it is the
result of the **last** command. Here, that is `tail`, and `tail` went fine. Your tests can fail, and the shell still answers `0`,
which means success.

Who believes this `0`? Your hooks do. `&& git commit` does. A loop that runs alone does, and so does the log of the session. Your
agent often sees the failure in the text. But when `tail` cut the error, it runs the whole suite again just to read it.

## What Reflexe does

It sits under the shell and watches one thing: a test, a type check, a lint or a build that goes into a pipe. Your command does not
change, and neither does its output. When the pipe hides a failure, your agent reads one more line. It says that the tests failed,
and which file holds everything they printed.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/before-after-dark.svg">
  <img src="assets/before-after-light.svg" width="720" alt="The same command in two terminals. Without Reflexe, the agent runs the whole suite again to find the failure. With Reflexe, one line names the file to open.">
</picture></p>

## Try it

No agent needed, and nothing to install:

```sh
git clone https://github.com/Sekoya88/reflexe && cd reflexe
bin/reflexe demo
```

It runs the same line twice, without Reflexe, then with it.

<details>
<summary>What you will see</summary>

```
An invented suite of 42 tests. One of them fails.

Without Reflexe:

  $ npm test | tail -2
  Time: 2.1 s
  Ran all test suites.
  exit code: 0, which means success

With Reflexe:

  $ npm test | tail -2
  Time: 2.1 s
  Ran all test suites.
  [reflexe] hidden failure: "npm test" exited with 1, the pipe returned 0 (exit codes: 1 0). Full output: /tmp/reflexe-1000/4711-1.txt
  exit code: 0, which means success

Same command, same output, same exit code, and one more line:
your agent knows that the tests failed, and where to read why.

To load it in your agent: bin/reflexe doctor
```

</details>

## Do I need it?

It depends on your agent. Here is how often a check loses its result, in the public sessions of
[304 people](docs/research.md#1-checks-lose-their-exit-code). All agents together, it is one check in three.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/lost-dark.svg">
  <img src="assets/lost-light.svg" width="600" alt="Checks that lose their exit code: Claude Code 63.6 %, Pi 37.7 %, OpenCode 22.0 %, Gemini CLI 2.4 %, Codex 0.3 %.">
</picture></p>

With Claude Code, probably. With Codex, probably not. Do not guess, count yours:

```sh
bin/reflexe audit
```

It reads the past sessions of your agents, on your machine, and sends nothing. Under 5 % of checks in a pipe, it tells you that you
do not need Reflexe.

## Install it

**Claude Code**, as a plugin:

```sh
claude plugin marketplace add Sekoya88/reflexe
claude plugin install reflexe@sekoya88
```

**Codex, Cursor CLI, OpenCode, Pi, Gemini CLI, Qwen Code, Kimi Code, Goose or Cline**: start your agent through Reflexe, from the
clone. For example:

```sh
bin/reflexe run -- pi
```

**Copilot CLI** needs one more word: `bin/reflexe run -- copilot --bash-env`. **Another agent** that uses bash or zsh: try the same,
then the test below. Crush, OpenHands, PowerShell and fish are out of reach today.

**Is it on?**<br>
Ask your agent to run `reflexe canary | tail -1`. The canary is a check that always fails. If your agent sees a line that starts
with `[reflexe]`, it works.

**Something is wrong?**<br>
`bin/reflexe doctor` tests your shells, finds your agents, and gives the line to type for each. With the plugin you do not need the
clone: ask Claude Code to run `reflexe doctor`, or `reflexe audit`.

**You want it off?**<br>
`mkdir -p ~/.reflexe && touch ~/.reflexe/off` stops everything. Remove this file, and it is back. To remove the plugin:
`claude plugin uninstall reflexe@sekoya88`.

## Questions people ask

**Does it change my commands?**<br>
No. A healthy command keeps its output, its exit code and its variables, apart from [a few cases](docs/spec.md#11-known-limits) that
we list one by one.

**Does it slow them down?**<br>
You will not feel it: about 1 ms for a command, 2 to 10 ms when it holds a pipe, and up to 25 ms when an output is kept.
`python3 scripts/cost.py` measures it on your machine.

**Does it send anything?**<br>
No, with one exception that only you can start: the [night](#what-else-it-can-do) shows 5 masked examples per trap to Claude.
`--dry-run` prints them first.

**What does it keep?**<br>
A journal in `~/.reflexe`: the time, the shell, the kind of check and the exit codes, never the command. And what a pipe cut, in your
temporary folder: for you only, for a day, 20 files at most.

**Does it stop `&& git commit`?**<br>
Not by default: it tells, it does not decide. `touch ~/.reflexe/gate` changes that: the pipe then returns the result of the check. It
stays away from the pipes where a healthy check could turn red, one in three in the public sessions.

**Why not `set -o pipefail`?**<br>
When you write the command yourself, use it, it is free. But an agent writes `| grep error | head`, and there `pipefail` blames tests
that passed. [The two, side by side](#pipefail-tells-as-much-but-it-blames-healthy-tests).

**Will my agent write better code?**<br>
[Nothing we measured shows it](docs/research.md#5-what-we-got-wrong). Agents notice 93 % of these failures by themselves, in the text.
Reflexe repairs the rest: what reads the exit code, what was cut, and the records.

**Can I trust it?**<br>
It is young. There is no release yet, no other agent than Claude Code was seen with a real model, and no person from outside has
reviewed it, nor a model of another family. We test it on macOS, Debian and Ubuntu, with zsh 5.9 and bash 3.2 to 5.3, and we write
down [what we got wrong](docs/research.md#5-what-we-got-wrong).

## What else it can do

| You want to | Run |
| --- | --- |
| See what the layer caught | `reflexe report` |
| Know which checks still speak for your code as it is now, before a pull request | `reflexe receipts`. With `--markdown`, a table to paste |
| Repair what your machine lacks, for your agents only: `python`, `timeout`, a zsh glob without a match | `reflexe fix python` |
| Find the traps that nobody listed | `reflexe night`. It reads the folders you list in `~/.reflexe/folders.txt`. Your Claude Code writes a patch, your old commands run again in a sealed copy, and the patch waits until you read it |
| Get the real result of each check of your past sessions | `reflexe relabel`, one JSON line each, for five agents |
| Find out whether the line helps you | `touch ~/.reflexe/trial`. Half of your sessions get no line, and `reflexe audit` compares the two halves: [how to start](docs/spec.md#the-coin-flip) |

Outside its sandbox, Claude Code asks before it opens a kept output. `reflexe doctor` prints the rule that avoids the question.

## The numbers

[How each one was counted](docs/research.md), and what they do not show.

### The line reaches the model, in ten agents out of ten

These are the real agents, in a container without network, in front of a fake model. [The lab](lab/run.py) reads what this model
receives. Once a week, GitHub runs it with [the last version of each agent](.github/workflows/lab.yml).

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/told-dark.svg">
  <img src="assets/told-light.svg" width="600" alt="Ten real agents, a check piped into tail. The model is told that the check failed: 0 of 10 agents without Reflexe, 10 of 10 with it, with a bash account and with a zsh account. 7 of the 10 run bash in both.">
</picture></p>

### Claude Code stops running the suite twice

This one is live, with a real model, on a pipe that we imposed: [the runs](docs/research.md#3-real-claude-code-with-and-without-the-layer).

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/rerun-dark.svg">
  <img src="assets/rerun-light.svg" width="600" alt="Claude Code, live. It runs the suite again just to read the error: 20 of 20 sessions when no file is named, 0 of 20 when the file is named. It says rightly that the suite fails: 0 of 18 without Reflexe, 18 of 18 with it.">
</picture></p>

### pipefail tells as much, but it blames healthy tests

A `grep` that finds nothing returns 1, a `head` that leaves early kills the tests, and `pipefail` then turns a green suite red.
Reflexe blames no more healthy checks than the bare shell, and keeps what `tail` cut. `pipefail` is still better at two things: it
costs nothing, and `&&` stops by itself.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/bench-dark.svg">
  <img src="assets/bench-light.svg" width="600" alt="Bare shell, pipefail and Reflexe on the pipes that agents write. The agent is told of a failure: 0 %, 96.1 %, 96.4 %. The whole output is in a file: 0 %, 0 %, 95.9 %. A healthy check is blamed: 1.6 %, 6.8 %, 1.6 %, and over 64 KB of output 1.6 %, 23.9 %, 1.6 %.">
</picture></p>

`python3 scripts/bench.py` prints these numbers: the 50 shapes of pipe that agents write most, weighed by how often they write them.
The bare shell and Reflexe get the same on macOS and on Ubuntu 26.04. On Ubuntu, `pipefail` moves from one run to the next: the check
and `head` race. The picture is the one of macOS.

### One recorded success in five is a failure

Of the checks that public sessions call a success, **20 % are failures** (17 to 22 %). Whoever trains, grades or compares agents on
recorded sessions learns from these labels. `reflexe relabel` writes the real result of each check, or says that nobody can tell:
[how it was scored](docs/research.md#the-labels-of-recorded-sessions).

## Take part

New here? The [good first issues](https://github.com/Sekoya88/reflexe/contribute) are kept for you, and
[CONTRIBUTING.md](CONTRIBUTING.md) walks you through the first hour. Something did not work?
[Say it](https://github.com/Sekoya88/reflexe/issues/new/choose), one sentence is enough to start.

To go further: [how it works, animated](https://sekoya88.github.io/reflexe/), the [specification](docs/spec.md), the
[research notes](docs/research.md), the [plan](docs/plan.md), and the two decisions behind it:
[RFD 1](docs/rfd/0001-tell-the-agent-what-the-shell-hides.md) and [RFD 2](docs/rfd/0002-a-receipt-for-each-check.md).

## Licence

[MIT + NO CLAUDE](LICENSE), version 1.0. You may use, change, share and sell Reflexe, if you keep this licence with it and do not
knowingly give it to an Excluded Party: Anthropic, its affiliates and those who act for them. You may run it inside Claude Code:
section 2(c) says so. This licence gives an Excluded Party no right, neither to copy Reflexe nor to train or evaluate a model with
it. The commits before it stay under MIT. The source is public, but this is not [open source](https://opensource.org/osd): the
licence excludes somebody.
