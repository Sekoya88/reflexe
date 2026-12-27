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
  <a href="docs/guide.md">Guide</a> ·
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

What reads only this `0` gets it wrong: your hooks, `&& git commit`, a script that runs your agent in a loop, and later, whoever reads
the saved session. The agent itself often sees the failure in the text. But when `tail` cut the error, it may run the whole suite again,
just to read it.

## What Reflexe does

It loads in each bash or zsh that your agent starts, and watches one thing: a check that goes into a pipe. A check is a test, a type
check, a lint or a build. Your command does not change, and neither does its output. When the pipe hides a failure, your agent
reads one more line. It says that the check failed, and which file holds everything it printed.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/before-after-dark.svg">
  <img src="docs/charts/before-after-light.svg" width="720" alt="The same command in two terminals. Without Reflexe, the agent runs the whole suite again to find the failure. With Reflexe, one line names the file to open.">
</picture></p>

## What it changes

We gave two agents, on two small open models, one bug to repair behind a pipe that hid the failure. Then a program ran the tests on what
they left:

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/repaired-dark.svg">
  <img src="docs/charts/repaired-light.svg" width="600" alt="Is the bug gone at the end? With one line wrong, it is right at the end in 38 sessions of 40 without a pipe, 8 behind the bare pipe, 13 with pipefail, 32 with Reflexe. With nothing wrong, the agent says so and touches nothing in 31 sessions of 40 behind the bare pipe, 28 with pipefail, 33 with Reflexe.">
</picture></p>

Behind the pipe, the bug is gone in 8 sessions of 40. With Reflexe, in 32. When nothing is hidden, in 38.

This pipe cut every trace of the failure, and nobody measured a large model. In public sessions, the text often says enough: agents
[notice 93 % of these failures](docs/research.md#2-what-the-agent-believes-next) by themselves. Reflexe then helps with the rest: what reads
only the exit code, the output that `tail` cut, and the saved sessions. [All the numbers, and what they do not show](docs/numbers.md).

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
[168 people](docs/research.md#1-checks-lose-their-exit-code) who ran one. All agents together, it is one check in three.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/lost-dark.svg">
  <img src="docs/charts/lost-light.svg" width="600" alt="Checks that lose their exit code: Claude Code 63.6 %, Pi 37.7 %, OpenCode 22.0 %, Gemini CLI 2.4 %, Codex 0.3 %.">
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

**OpenCode**, whose next start then takes about two minutes, once

```sh
opencode plugin reflexe@Sekoya88/reflexe --global
```

**Codex, Cursor CLI, Gemini CLI, Qwen Code, Kimi Code, Goose, Cline or Copilot CLI**: keep the clone, and start your agent through it, for
example with `bin/reflexe run -- goose` instead of `goose`. [The line for each of them](docs/guide.md#your-agent).

**Is it on?** Ask your agent to run `reflexe canary | tail -1`. The canary is a check that always fails. If your agent sees a line that
starts with `[reflexe]`, it works.

**You want it off?** `mkdir -p ~/.reflexe && touch ~/.reflexe/off` stops everything. Remove this file, and it is back.

To update it, take it out, or find what is wrong: [the guide](docs/guide.md).

## Questions people ask

**Does it change my commands?**<br>
No. A healthy command keeps its output, its exit code and its variables, apart from [a few cases](docs/spec.md#11-known-limits) that
we list one by one. Your own terminal never loads Reflexe: only the shells that your agent starts do.

**What does it need?**<br>
bash or zsh, and `awk`. `perl` keeps what the pipe cut: macOS, Debian and Ubuntu have it. `python3` reads your past sessions.

**Does it slow them down?**<br>
You will not feel it: about 1 ms for a command, 2 to 10 ms when it holds a pipe, and 4 to 25 ms when the pipe hides a failure.

**Does it send anything?**<br>
Reflexe itself sends nothing, with one exception that only you can start: `reflexe night` asks your Claude Code to write patches. That is 5
questions at most, each with up to 5 masked examples of a command that keeps failing. `--dry-run` prints them first.

**What does it keep?**<br>
A journal in `~/.reflexe`: the time, the shell, the kind of check and the exit codes, never the command. And the whole output of a
check that a pipe cut, in your temporary folder: only you can read it, for a day, 20 files at most.

**Does it stop `&& git commit`?**<br>
Not by default: it tells, it does not decide. [One empty file](docs/guide.md#make-the-pipe-fail) changes that.

**Why not `set -o pipefail`?**<br>
When you write the command yourself, use it: it is free. But it tells only through the exit code, which OpenCode does not show to its model,
and agents write `| grep error | head`, where it blames tests that passed.
[The two, side by side](docs/numbers.md#pipefail-tells-as-much-but-it-blames-healthy-tests).

**I use RTK. Do they get along?**<br>
Yes. RTK turns `npx tsc` into `rtk tsc` and keeps its exit code, and Reflexe reads the new name: [what we tried](docs/research.md#with-rtk).

**Can I trust it?**<br>
It is young, and an install takes the last commit of `main`, not a [version](https://github.com/Sekoya88/reflexe/releases). Most of it was
written with Claude, and neither a person from outside nor another model has reviewed the whole of it. We saw it at work in Claude Code with
a large model, and in six other agents with small ones. `reflexe night` has only read invented sessions. GitHub tests each change on macOS and on Ubuntu, we try the other
versions of bash by hand, and we write down [what we got wrong](docs/research.md#5-what-we-got-wrong).

## What else it can do

| You want to | Type |
| --- | --- |
| See what it caught | [`reflexe report`](docs/guide.md#what-it-caught) |
| Know if your tests saw the last version of your code | [`reflexe receipts`](docs/guide.md#before-a-pull-request) |
| Repair what your machine lacks: `python`, `timeout`, zsh globs | [`reflexe fix python`](docs/guide.md#traps) |
| Find what else trips your agent, and have it write the patch | [`reflexe night`](docs/guide.md#traps) |
| Get the real result of each check of your past sessions | [`reflexe relabel`](docs/guide.md#your-past-sessions) |

## Read more

The same pages are [on the site](https://sekoya88.github.io/reflexe/docs/), with a menu.

- [Guide](docs/guide.md): all that you can do with it, agent by agent, and what to type when something is wrong.
- [Numbers](docs/numbers.md): what it changes, and what nobody knows yet.
- [Specification](docs/spec.md): what it does to a command, its promises and its limits.
- [Research notes](docs/research.md): how each number was counted, and what we got wrong.
- [Plan](docs/plan.md): what is left to do.
- [Find your way](docs/README.md): which file answers what, what the words mean, what each folder holds.

## Take part

New here? The [good first issues](https://github.com/Sekoya88/reflexe/contribute) are kept for you, and
[CONTRIBUTING.md](CONTRIBUTING.md) walks you through the first hour. Something did not work?
[Say it](https://github.com/Sekoya88/reflexe/issues/new/choose), one sentence is enough to start.

## Licence

[MIT + NO CLAUDE](LICENSE), version 1.0. You may use, change, share and sell Reflexe, if you keep this licence with it and do not
knowingly give it to an Excluded Party: Anthropic, its affiliates and those who act for them. You may run it inside Claude Code:
section 2(c) says so. This licence gives an Excluded Party no right, neither to copy Reflexe nor to train or evaluate a model with
it. The commits before it stay under MIT. The source is public, but this is not [open source](https://opensource.org/osd): the
licence excludes somebody.
