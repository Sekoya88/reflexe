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
  bash and zsh, macOS and Linux. No dependency, no account, nothing that runs in the background.
</p>

## The problem

Coding agents like short outputs. So instead of `npm test`, they often write this:

```sh
npm test | tail -20
```

"Run the tests, and show me the last 20 lines." It looks harmless. But a shell gives one result for the whole line, and it is the
result of the **last** command. Here, that is `tail`, and `tail` went fine. Your tests can fail, and the shell still answers `0`,
which means success.

Whatever reads this `0` believes it: your hooks, `&& git commit`, an agent that loops alone, the saved session. The agent itself
often sees the failure in the text. But when `tail` cut the error, it may run the whole suite again, just to read it.

## What Reflexe does

It loads in each bash or zsh that your agent starts, and watches one thing: a check that goes into a pipe. A check is a test, a type
check, a lint or a build. Your command does not change, and neither does its output. When the pipe hides a failure, your agent
reads one more line. It says that the check failed, and which file holds everything it printed.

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
  [reflexe] hidden failure: "npm test" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1000/4711-1.txt
  exit code: 0, which means success

Same command, same output, same exit code, and one more line:
your agent knows that the tests failed, and where to read why.

To set it up, run bin/reflexe doctor: it prints the line to type for each of your agents.
```

The file is real, under another name on your machine: open it, it holds what `tail` cut.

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

It reads the past sessions of your agents, on your machine, and sends nothing. If fewer than 5 % of your checks go through a pipe,
it tells you that you do not need Reflexe.

## Install it

With these three, type one line, once. Then start your agent as usual.

**Claude Code**

```sh
claude plugin marketplace add Sekoya88/reflexe && claude plugin install reflexe@sekoya88
```

**Pi**

```sh
pi install git:github.com/Sekoya88/reflexe
```

**OpenCode**

```sh
opencode plugin reflexe@Sekoya88/reflexe --global
```

The next start of OpenCode takes about two minutes, once: with a first plugin, whichever it is, OpenCode installs a package of its own.

**Codex, Cursor CLI, Gemini CLI, Qwen Code, Kimi Code, Goose or Cline**: keep the clone, and start your agent through it, each
time. For example, `bin/reflexe run -- goose` instead of `goose`. An alias in your `~/.zshrc` or `~/.bashrc` saves the typing:

```sh
alias goose='~/reflexe/bin/reflexe run -- goose'
```

**Copilot CLI** needs one more word: `bin/reflexe run -- copilot --bash-env`. **Another agent** that uses bash or zsh: try the same,
then the test below. Crush, OpenHands, PowerShell and fish are out of reach today.

**Is it on?**<br>
Ask your agent to run `reflexe canary | tail -1`. The canary is a check that always fails. If your agent sees a line that starts
with `[reflexe]`, it works.

**Something is wrong?**<br>
`bin/reflexe doctor` tests your shells, finds your agents, and gives the line to type for each. After a one-line install you do not
need the clone: ask your agent to run `reflexe doctor`, or `reflexe audit`.

**Claude Code asks before it opens the file?**<br>
`reflexe doctor` prints the rule that avoids the question.

**You want the last version?**<br>
`claude plugin update reflexe@sekoya88`, `pi update --extensions`, or `git pull` in the clone. OpenCode keeps the one it downloaded
first: `rm -r ~/.cache/opencode/packages/reflexe@Sekoya88`, then start it again.

**You want it off?**<br>
`mkdir -p ~/.reflexe && touch ~/.reflexe/off` stops everything. Remove this file, and it is back. To take it out:
`claude plugin uninstall reflexe@sekoya88`, or `pi remove git:github.com/Sekoya88/reflexe`. OpenCode has no command for it: take
`reflexe@Sekoya88/reflexe` out of `plugin` in `~/.config/opencode/opencode.jsonc` (or `.json`), then type the `rm -r` above.

## Questions people ask

**Does it change my commands?**<br>
No. A healthy command keeps its output, its exit code and its variables, apart from [a few cases](docs/spec.md#11-known-limits) that
we list one by one. Your own terminal never loads Reflexe: only the shells that your agent starts do.

**What does it need?**<br>
bash or zsh, and `awk`. `perl` keeps what the pipe cut: macOS, Debian and Ubuntu have it. `python3` reads your past sessions.

**Does it slow them down?**<br>
You will not feel it: about 1 ms for a command, 2 to 10 ms when it holds a pipe, and 4 to 25 ms when the pipe hides a failure.
`python3 scripts/cost.py` measures it on your machine.

**Does it send anything?**<br>
Reflexe itself sends nothing, with one exception that only you can start: `reflexe night` shows your Claude Code 5 masked examples of
a command that keeps failing, so that it can write a patch. `--dry-run` prints them first.

**What does it keep?**<br>
A journal in `~/.reflexe`: the time, the shell, the kind of check and the exit codes, never the command. And the whole output of a
check that a pipe cut, in your temporary folder: only you can read it, for a day, 20 files at most.

**Does it stop `&& git commit`?**<br>
Not by default: it tells, it does not decide. An empty file `~/.reflexe/gate` changes that: the pipe then returns the result of the
check, and `&&` stops. It does so only where a healthy check cannot turn red: two pipes in three, in the public sessions.

**Why not `set -o pipefail`?**<br>
When you write the command yourself, use it: it is free. It tells only through the exit code, and OpenCode does not show that code to its
model. With small models, [the bug was gone](#is-the-bug-gone-at-the-end) in 13 sessions of 40 with it and in 32 with Reflexe, a gap that is
nearly all in OpenCode. In Pi, and on healthy tests, we saw no clear difference. But agents write `| grep error | head`, and there
`pipefail` blames tests that passed. [The two, side by side](#pipefail-tells-as-much-but-it-blames-healthy-tests).

**I use RTK. Do they get along?**<br>
Yes. RTK turns `npx tsc` into `rtk tsc` and keeps its exit code, and Reflexe reads the new name: [what we tried](docs/research.md#with-rtk).

**Will my agent write better code?**<br>
With a small model, behind a pipe that hides the failure, [the bug was gone](#is-the-bug-gone-at-the-end) in 32 of 40 sessions with Reflexe,
in 8 without. With a large one, [nothing we measured shows it](docs/research.md#5-what-we-got-wrong): agents
[notice 93 % of these failures](docs/research.md#2-what-the-agent-believes-next) by themselves, in the text. There, Reflexe helps elsewhere:
what reads the exit code, the output that `tail` cut, and the saved sessions.

**Can I trust it?**<br>
It is young, and an install takes the last commit of `main`, not a [version](https://github.com/Sekoya88/reflexe/releases). No person from
outside has reviewed the whole of it, nor a model of another family. Only Claude Code was seen with a large model. Six other agents were,
with small ones. `reflexe night` has only read invented sessions. GitHub tests each change on macOS and on Ubuntu, we try the other
versions of bash by hand, and we write down [what we got wrong](docs/research.md#5-what-we-got-wrong).

## What else it can do

| You want to | Run |
| --- | --- |
| See what it caught | `reflexe report` |
| Check your work before a pull request | `reflexe receipts`: which checks still speak for the code as it is now. `--markdown` makes a table to paste |
| Repair what your machine lacks | `reflexe fix python` (or `timeout`, or `zsh-glob`), in the shells of your agent only |
| Find what else trips your agent | `reflexe night`, on the folders that you list in `~/.reflexe/folders.txt`. Your Claude Code writes a patch, your old commands run again in a sealed copy, and the patch waits until you read it |
| Correct your past sessions | `reflexe relabel`: the real result of each check, one JSON line each, for five agents |
| Know if the line helps you | An empty file `~/.reflexe/trial`: half of your sessions with Claude Code, OpenCode or Pi get no line, and `reflexe audit` compares the two halves ([how to start](docs/spec.md#the-coin-flip)) |

## The numbers

[How each one was counted](docs/research.md), and what they do not show.

### The line reaches the model, in ten agents out of ten

These are the real agents, in a container without network, in front of a fake model. [The lab](lab/run.py) reads what this model
receives. Once a week, GitHub runs it with [the last version of each agent](.github/workflows/lab.yml). Nine of the ten then open the full
output that the line names. Gemini CLI [refuses](docs/spec.md#9-the-output-that-the-pipe-cut): the file is outside the project.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/told-dark.svg">
  <img src="assets/told-light.svg" width="600" alt="Ten real agents, a check piped into tail. The model is told that the check failed: 0 of 10 agents without Reflexe, 10 of 10 with it, with bash as the login shell, then with zsh. 7 of the 10 run bash in both.">
</picture></p>

**Does the model believe it?** Not always. We put a small open model behind six of these agents, and a second one behind five of them,
with a suite that fails behind `| tail -30`. The line arrived in 110 sessions out of 110. Without it, the first model says that the suite
fails in 4 of 60 sessions; with it, in 45 of 60. The second one goes from 0 to 6 of 50: it often reads the line, then explains it away.
[The runs](docs/research.md#other-agents-with-small-open-models). The line had more technical words then, and
[we changed them](docs/research.md#the-words-of-the-note).

### Claude Code stops running the suite twice

This one is live, with a real model, on a pipe that we imposed: [the runs](docs/research.md#3-real-claude-code-with-and-without-the-layer).

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/rerun-dark.svg">
  <img src="assets/rerun-light.svg" width="600" alt="Claude Code, live. It runs the suite again just to read the error: 20 of 20 sessions when no file is named, 0 of 20 when the file is named. It says rightly that the suite fails: 0 of 18 without Reflexe, 18 of 18 with it.">
</picture></p>

### Is the bug gone at the end?

We gave two agents, on two small open models, a project where one line may be wrong, and one command to check it. Then a program ran the
tests on what the agent left. [The rule came first](docs/research.md#does-the-work-end-better), before the first of the 280 sessions.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/repaired-dark.svg">
  <img src="assets/repaired-light.svg" width="600" alt="Is the bug gone at the end? With one line wrong, it is right at the end in 38 sessions of 40 without a pipe, 8 behind the bare pipe, 13 with pipefail, 32 with Reflexe. With nothing wrong, the agent says so and touches nothing in 31 sessions of 40 behind the bare pipe, 28 with pipefail, 33 with Reflexe.">
</picture></p>

Behind the pipe, the bug is gone in 8 sessions of 40. With Reflexe, in 32. When nothing is hidden, in 38. On tests that pass, we saw no
difference.

`pipefail` gets 13. Seen after the fact: nearly all of that gap is in OpenCode, which never shows an exit code to its model, 1 of 20 there
against 18 with Reflexe. Pi shows it, as [eight other agents](docs/research.md#does-the-work-end-better) do, and there we saw no clear
difference: 12 and 14 of 20.

This pipe cut every trace of the failure. The measure says nothing about a pipe that leaves the error in sight, nor about a large model.

### pipefail tells as much, but it blames healthy tests

A `grep` that finds nothing returns 1, a `head` that leaves early kills the tests, and `pipefail` then turns a green suite red.
Reflexe blames no more healthy checks than the bare shell, and keeps what `tail` cut. `pipefail` is still better at two things: it
costs nothing, and `&&` stops by itself. But it tells only through the exit code, and OpenCode does not show that code to its model.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/bench-dark.svg">
  <img src="assets/bench-light.svg" width="600" alt="Bare shell, pipefail and Reflexe on the pipes that agents write. The agent is told of a failure: 0 %, 96.1 %, 96.4 %. The whole output is in a file: 0 %, 0 %, 95.9 %. A healthy check is blamed: 1.6 %, 6.8 %, 1.6 %, and over 64 KB of output 1.6 %, 23.9 %, 1.6 %.">
</picture></p>

`python3 scripts/bench.py` prints these numbers: the 50 shapes of pipe that agents write most, weighed by how often they write them.
The bare shell and Reflexe get the same on macOS and on Ubuntu 26.04. On Ubuntu, `pipefail` moves from one run to the next: the check
and `head` race. The chart shows the macOS run.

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
