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
  Works with <b>Claude Code, Codex, OpenCode, Pi, Gemini CLI,<br>Qwen Code, Kimi Code, Goose, Cline and Copilot CLI</b>.
</p>

<p align="center">
  <a href="#install-it">Install it</a> ·
  <a href="#do-i-need-it">Do I need it?</a> ·
  <a href="docs/guide.md">Guide</a> ·
  <a href="https://sekoya88.github.io/reflexe/">Watch it work</a>
</p>

<p align="center"><img src="assets/hero.webp" width="860" alt="The tests fail with code 1, the pipe returns 0 and the agent believes it. With Reflexe under the shell, the 1 is caught, one line tells the agent, the full output is kept in a file, and the agent opens it and repairs."></p>

<p align="center"><a href="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml"><img src="https://github.com/Sekoya88/reflexe/actions/workflows/tests.yml/badge.svg?branch=main" alt="tests"></a></p>

## What is it?

Your agent rarely runs `npm test` alone. It prefers a short output, so it runs this:

```sh
npm test | tail -20
```

There is a trap in this line. The shell gives the result of the **last** command, `tail`, and `tail` went fine. So your tests can fail,
and the shell still answers "success".

Reflexe watches for that. When a pipe hides a failed test, type check, lint or build, your agent reads one more line:

```
[reflexe] hidden failure: "npm test" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1000/4711-1.txt
```

Now it knows that the tests failed, and which file to open to see why. The rest does not change: same command, same output.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/before-after-dark.svg">
  <img src="docs/charts/before-after-light.svg" width="720" alt="The same command in two terminals. Without Reflexe, the agent runs the whole suite again to find the failure. With Reflexe, one line names the file to open.">
</picture></p>

## Install it

It needs bash or zsh, on macOS or Linux. On Windows, [Claude Code only](docs/guide.md#on-windows). No account, no other package. Find your
agent, and type what follows it. The lines with `npm` and `npx` have a twin for a machine [without npm](docs/guide.md#without-npm).

### Claude Code

Once. Then start it as usual.

```sh
claude plugin marketplace add Sekoya88/reflexe && claude plugin install reflexe@sekoya88
```

### Codex

Once. Then start it as usual.

```sh
npm install -g github:Sekoya88/reflexe && reflexe codex >>~/.codex/config.toml
```

This adds a few lines to the settings of Codex. Take them out [before you remove Reflexe](docs/guide.md#your-agent).

### OpenCode

Once. Its next start takes about two minutes, then it is as fast as before.

```sh
opencode plugin reflexe@Sekoya88/reflexe --global
```

### Pi

Once.

```sh
pi install git:github.com/Sekoya88/reflexe
```

### Gemini CLI, Qwen Code, Kimi Code, Goose, Cline, Copilot CLI

Reflexe has no plugin for them yet, so it starts them for you.

```sh
npm install -g github:Sekoya88/reflexe
reflexe run -- gemini
```

The last word is the name of your agent: `gemini`, `qwen`, `kimi`, `goose`, `cline` or `copilot --bash-env`.
To keep typing `gemini`, add `alias gemini='reflexe run -- gemini'` to your `~/.zshrc` or `~/.bashrc`.
[The guide has the line of each](docs/guide.md#your-agent), and of Cursor CLI, which we have not seen at work yet.

### Is it on?

Ask your agent to run `reflexe canary | tail -1`, a check that always fails. If it sees a line that starts with `[reflexe]`, it works.

To turn it off: `mkdir -p ~/.reflexe && touch ~/.reflexe/off`. Remove this file, and it is back.

## Does it help?

We put a bug in a small project, behind a pipe that hides it. Two agents had to repair it, in 40 sessions each way:

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/repaired-dark.svg">
  <img src="docs/charts/repaired-light.svg" width="600" alt="Is the bug gone at the end? With one line wrong, it is right at the end in 38 sessions of 40 without a pipe, 8 behind the bare pipe, 13 with pipefail, 32 with Reflexe. With nothing wrong, the agent says so and touches nothing in 31 sessions of 40 behind the bare pipe, 28 with pipefail, 33 with Reflexe.">
</picture></p>

Without Reflexe, the bug is gone 8 times in 40. With it, 32 times.

These were small models. **With a large one, we saw no difference:** Claude Code on Opus 5.6 and Sonnet 5.6 repaired the bug 40 times in 40
without Reflexe, and 40 times in 40 with it. They see that the pipe cut something, and look behind it. In the public sessions that we read,
agents noticed 93 % of these failures by themselves. [All the numbers, and what they do not show](docs/numbers.md).

## Do I need it?

It depends on your agent. In [public sessions](docs/research.md#1-checks-lose-their-exit-code), Claude Code loses the result of 63.6 % of
its checks, Pi 37.7 %, OpenCode 22.0 %, Gemini CLI 2.4 %, and Codex 0.3 %. With Codex, you may never see the line.

It also depends on what reads the result:

- **A script, `&&`, a hook or a loop:** yes. They believe the exit code, and the pipe says 0.
- **A small model:** yes, see above.
- **A large model that you watch:** not for the line, it often finds the failure alone. [Two other things](docs/guide.md#with-a-large-model)
  can help it, and `reflexe setup` turns them on.

Do not guess, count yours:

```sh
npx github:Sekoya88/reflexe audit
```

It reads your past sessions, on your machine, and sends nothing. If you do not need Reflexe, it says so.

## Three ways a green can lie

| Your agent says "all green", but | What tells |
| --- | --- |
| a pipe hid the failure | The line, by itself |
| the tests ran before the last edit | [`reflexe receipts`](docs/guide.md#before-a-pull-request), or one sentence before Claude Code stops |
| they would be green without the change too | [`reflexe without -- npm test`](docs/guide.md#would-a-test-see-it): it takes each part of the change away, in a copy, and names those whose loss no test notices |

The first one hardly matters to a large model that you watch. The third one does: in 26 of the 44 public commits signed by Claude Opus 5.5
that we could play, a part of the code can go and the tests stay green. [How we counted](docs/numbers.md#green-with-the-change-green-without-it).

When it names something, ask your agent for tests of the whole change, not of these lines. In a new session, with the diff of the commit, this
request did as well as our list:

> Write the tests that are missing, so that a mistake made later in the code of this commit is caught.

With Claude Opus 5.6, the tests that it gave caught 185 seeded faults of 215 in Python, and less in TypeScript or
JavaScript: 153 of 219. [Both counts](docs/numbers.md#green-with-the-change-green-without-it).

`without` was played on real commits in Python, TypeScript, JavaScript, Go, Rust, Swift, C, C++, Java, C# and PHP. [What it does not see](docs/spec.md#14-without).

## On your pull requests

The parts that no test would miss can show under the lines of the diff, where a person reviews. No token, no comment. In GitHub Actions,
after the steps that install your project:

```yaml
- uses: Sekoya88/reflexe@main
  with:
    tests: npm test
```

<img src="docs/note.webp" width="702" alt="A diff on GitHub. Under the two lines that refuse an old coupon, a note says: No test would miss this. The tests stay green without this.">

An agent reads it too. Told to merge a small pull request with a rule that no test holds, new sessions of Claude Opus 5.6 wrote the test first in
10 of 10 with the action, and in 0 of 10 without: they saw the hole, merged, and said so afterwards. One sentence in their instructions did as
well as the action. [Which one, and the limits](docs/guide.md#when-your-agent-merges-alone).

On 29 of our own pull requests, those that change code and a test, it named a part in 10. 4 of these 10 got the missing test before the merge.
[How we counted](docs/research.md#what-did-it-change-on-our-own-pull-requests). [What it needs, and what it does not do](docs/guide.md#on-each-pull-request).

## See it first

No agent needed, nothing to install:

```sh
npx github:Sekoya88/reflexe demo
```

No npm here? [A clone does the same](docs/guide.md#without-npm).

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

To set it up, run npx github:Sekoya88/reflexe doctor: it prints the line to type for each of your agents.
```

</details>

## Questions people ask

**Does it change my commands?**<br>
No. Same output, same exit code, apart from [a few cases that we list](docs/spec.md#11-known-limits). And your own terminal never loads it.

**Is it slow?**<br>
You will not feel it: about 1 ms for a command, and up to 25 ms when a pipe hides a failure and its output is kept.

**Does it send my code somewhere?**<br>
No. One command can send something, and only you can start it: `reflexe night` asks your Claude Code to write a patch, from a few masked
examples. `--dry-run` shows them first.

**What does it keep?**<br>
A journal, without your commands, and the output that the pipe cut: in your temporary folder, for a day, and only you can read it.

**Does it stop `&& git commit`?**<br>
Not by default: it tells, and does not decide. [One empty file](docs/guide.md#make-the-pipe-fail) changes that.

**Why not `set -o pipefail`?**<br>
Use it when you write the command yourself. When an agent writes it, `pipefail` also blames tests that passed.
[The two, side by side](docs/numbers.md#pipefail-tells-as-much-but-it-blames-healthy-tests).

**Can I trust it?**<br>
It is young. Most of it was written with Claude, and nobody from outside has reviewed the whole of it. An install takes the last commit of
`main`, not a [version](https://github.com/Sekoya88/reflexe/releases). GitHub tests each change on macOS and on Ubuntu, its layer on Windows too, and we write down
[what we got wrong](docs/research.md#5-what-we-got-wrong).

## Go further

- [Guide](docs/guide.md): update it, remove it, read what it caught, repair it.
- [Numbers](docs/numbers.md): what it changes, and what nobody knows yet.
- [Find your way](docs/README.md): everything else, and which file answers what. Also [on the site](https://sekoya88.github.io/reflexe/docs/).

Want to help? Start with a [good first issue](https://github.com/Sekoya88/reflexe/contribute) and [CONTRIBUTING.md](CONTRIBUTING.md).
Something did not work? [Tell us](https://github.com/Sekoya88/reflexe/issues/new/choose), one sentence is enough.

## Licence

[MIT + NO CLAUDE 1.0](LICENSE). You may use, change, share and sell Reflexe, if you keep this licence with it and do not knowingly give it
to Anthropic, its affiliates or those who act for them. You may run it inside Claude Code: section 2(c) says so. The source is public, but
this is not [open source](https://opensource.org/osd), because the licence excludes somebody. The commits before it stay under MIT.
