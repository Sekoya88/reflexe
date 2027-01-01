# Guide

What you do with Reflexe once you know what it is: the [README](../README.md) says it in one minute. A word is not clear? They are all
[in one table](README.md#the-words).

| You want to | Go to |
| --- | --- |
| Load it, update it, take it out | [Your agent](#your-agent) |
| Know if it works | [Is it on?](#is-it-on) |
| Understand what your agent reads | [The line](#the-line) |
| See what it caught | [What it caught](#what-it-caught) |
| Prove that your tests saw the last version of your code | [Before a pull request](#before-a-pull-request) |
| Find the part of a change that no test would miss | [Would a test see it?](#would-a-test-see-it) |
| Stop `&& git commit` after a hidden failure | [Make the pipe fail](#make-the-pipe-fail) |
| Add a check that it does not know | [Teach it a check](#teach-it-a-check) |
| Use it with a large model | [With a large model](#with-a-large-model) |
| Repair what your machine lacks | [Traps](#traps) |
| Know if it helps you, or correct old sessions | [Your past sessions](#your-past-sessions) |
| Stop it, for an hour or for good | [Turn it off](#turn-it-off) |
| Repair Reflexe itself | [Something is wrong](#something-is-wrong) |

**Where do I type `reflexe`?** In the shells of your agent, it is there once Reflexe is loaded. To have it in your own terminal too, type
this once, whatever your agent:

```sh
npm install -g github:Sekoya88/reflexe
```

To try one command and keep nothing, write `npx github:Sekoya88/reflexe` in its place. `reflexe help` lists every command, and `reflexe demo` shows the line on an invented suite, before any install.

## Your agent

Four agents load it once and for all. Type the line, then start them as usual.

| Agent | Load it | Update it | Take it out |
| --- | --- | --- | --- |
| Claude Code | `claude plugin marketplace add Sekoya88/reflexe && claude plugin install reflexe@sekoya88` | `claude plugin update reflexe@sekoya88` | `claude plugin uninstall reflexe@sekoya88 && claude plugin marketplace remove sekoya88` |
| Pi | `pi install git:github.com/Sekoya88/reflexe` | `pi update --extensions` | `pi remove git:github.com/Sekoya88/reflexe` |
| OpenCode | `opencode plugin reflexe@Sekoya88/reflexe --global` | `rm -r ~/.cache/opencode/packages/reflexe@Sekoya88`, then start it again | take `reflexe@Sekoya88/reflexe` out of `plugin` in `~/.config/opencode/opencode.jsonc` (or `.json`), then type the same `rm -r` |
| Codex CLI | `npm install -g github:Sekoya88/reflexe && reflexe codex >>~/.codex/config.toml` | `npm install -g github:Sekoya88/reflexe` | take the lines under `# Reflexe` out of `~/.codex/config.toml`, **then** type `npm uninstall -g reflexe` |

The next start of OpenCode takes about two minutes, once: with a first plugin, whichever it is, OpenCode installs a package of its own.

`reflexe codex` prints the settings and changes nothing itself. If your file already has a `shell_environment_policy`, it says what to add to
it. If you set `CODEX_HOME`, the file is in that folder, not in `~/.codex`. With `nvm`, another version of Node has another folder: put the
two paths that `reflexe codex` prints there in place of the old ones. To try it without touching your settings, start `reflexe run -- codex`.

The others start through [the command](#guide), each time. The line that installed it updates it, and to take it out, start your agent
without it.

| Agent | Start it with |
| --- | --- |
| Cursor CLI | `reflexe run -- cursor-agent` |
| Gemini CLI | `reflexe run -- gemini` |
| Qwen Code | `reflexe run -- qwen` |
| Kimi Code | `reflexe run -- kimi` |
| Goose | `reflexe run -- goose` |
| Cline | `reflexe run -- cline` |
| Copilot CLI | `reflexe run -- copilot --bash-env` |

We never saw Cursor CLI at work: only the way it starts its shell was replayed. With this one, do not skip [the test](#is-it-on).

An alias in your `~/.zshrc` or `~/.bashrc` saves the typing:

```sh
alias goose='reflexe run -- goose'
```

**Another agent** that uses bash or zsh: try the same, then the test below. Factory Droid can load the plugin of Claude Code, but nobody has
tried. Out of reach today: the shells fish and PowerShell, and two agents that do not start one shell per command, Crush and OpenHands.

### Without npm

Clone it, and write `~/reflexe/bin/reflexe` where this guide writes `reflexe`. `git pull` updates it.

```sh
git clone https://github.com/Sekoya88/reflexe ~/reflexe
```

### On Windows

Claude Code only, with the bash of [Git for Windows](https://git-scm.com/downloads/win). The line of [the table](#your-agent) installs it. To
type `reflexe` yourself, in Git Bash: `npm install -g github:Sekoya88/reflexe`. `npx` does not start it there.

- It follows what Claude Code runs with its Bash tool. It does not see its PowerShell tool, which is
  [on by default for some accounts](https://code.claude.com/docs/en/tools-reference) and
  [hides fewer failures](research.md#in-claude-code-on-windows). With `CLAUDE_CODE_USE_POWERSHELL_TOOL=0`, everything goes through bash.
- **It takes something away from PowerShell.** When another hook keeps a variable in `CLAUDE_ENV_FILE`, its commands no longer get it. Claude
  Code passes these variables to PowerShell only if the file holds nothing else, and we add one line to it. Commands in bash still get them.
- Nobody has tried the rest there: `setup`, `without`, `receipts`, `prove`, the night, and the other agents.

## Is it on?

Ask your agent: "Run `reflexe canary | tail -1` and repeat all you saw." The canary is a check that always fails, and its last line looks
healthy. When Reflexe is on, a second line comes with it:

```
canary: done
[reflexe] hidden failure: "reflexe canary" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1000/4711-1.txt
```

Do it again when your agent has a new version, because it may start its shell in another way. `reflexe doctor` says which version of each
agent was seen. No second line? Go to [Something is wrong](#something-is-wrong).

## The line

```
[reflexe] hidden failure: "npm test" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1000/4711-1.txt
```

| Part | What it says |
| --- | --- |
| `"npm test"` | The check that failed, in front of the pipe |
| `failed with exit code 1` | Its own result, which the shell did not return |
| `the pipe hid it` | Nothing else says so: the command came back as a success |
| the file | What the check printed, before `tail` cut it |

Your agent reads it with the output of the command, and decides what to do: often, it opens the file instead of running the tests again.
Nothing else changes: same command, same output, same exit code. A check that passes adds no line.

The file is in your temporary folder. Only you can read it, 5 MB at most, for a day, 20 files at most. No file in the line? The pipe had
shown everything, `perl` is missing, or the check went to something else than `tail`, `head` or `grep`:
[the exact rule](spec.md#9-the-output-that-the-pipe-cut).

## What it caught

`reflexe report` counts the hidden failures, for all your agents together:

```
6 hidden failures from 2026-12-20 to 2026-12-27
  lint   1
  types  1
  test   4
```

It reads the journal, `~/.reflexe/journal.tsv`: the time, the shell, the kind of check and the exit codes, never the command.

`reflexe audit` answers another question: how often do your checks lose their result? It reads the past sessions of Claude Code, Codex CLI,
OpenCode, Pi and Gemini CLI, on your machine, and sends nothing. For each agent:

| It says | It means |
| --- | --- |
| `in a pipe 91 %` | 91 checks in 100 went through a pipe |
| `came back as a success, 4 with a failure in their text` | 4 failures were recorded as successes |
| `the layer announced 1 of these 4 failures` | Reflexe said so for one of them |
| `in sessions without a single note` | Often, a session from before the install |
| `You need the layer.` or `Under 5 %: you do not need the layer.` | Its answer, for this agent |

## Before a pull request

Your agent says "all green". When did it run the tests, and what did it edit since? `reflexe receipts`, in the repository:

```
Check             Result                        When                    Changed since
npx tsc --noEmit  unknown: a pipe hid the code  2026-12-27 19:17 +0100  a.py
npm test          passed                        2026-12-27 19:22 +0100  a.py
npm run lint      passed                        2026-12-27 18:57 +0100  a.py

Not proven: 1 unknown, 2 passed before the last change.
```

It runs nothing: it reads your sessions of the last 7 days and the dates of your files. `--markdown` prints a table to paste in the pull
request. The exit code is 0 only when a test ran, every check passed and nothing changed since. [The rules](spec.md#13-receipts).

**Claude Code can hear it before it stops.** With the plugin, [one command](#with-a-large-model) turns this on. When it is about to end a
turn, and it changed code without running any check after, it reads one sentence, once:

> "npm test" passed at 2026-12-28 11:36 +0100, and shop.py changed since it started: run it again, or say that these changes were not
> checked.

It says nothing if the last message already admits it, if a task still runs, or if only a document changed.
[The rules](spec.md#the-end-of-a-turn).

## Would a test see it?

Green tests prove little if they would be green without your change. `reflexe without` takes each part of the change away, one at a time, in
a copy of your checkout, and runs the tests again. Give it the test command that speaks of the change, the shorter the better:

```
$ reflexe without -- pytest -q
`pytest -q` stays green without:
  src/cart.py:3-4  if coupon and coupon["expired"]:
  src/cart.py:7  return round(sum(prices), 2)
The tests are too weak for this change, and these lines only show where it was seen. Write the tests that would catch a mistake anywhere
in the change.
```

Here the agent wrote that an expired coupon is refused, and no test tries one. A report of coverage can call line 7 covered: it ran, and
nobody looked at its result.

**Sometimes the tests never open the file**, or never need what is in it. Then no better assertion can help, and the answer is another one:

```
`pytest -q tests/test_cart.py` passes with these files broken too. It does not need them, or a build comes first:
  src/invoice.py
```

Three things to look at: the test file that speaks of it is not in the command, no test does, or the tests run a build, and the command has to
make it again: `-- sh -c "npm run build && npm test"`.

If the tests pass with all the code broken, their own files too, `without` gives no answer: the command tests another folder, a build made
before, or no test at all.

The change is the code that differs from the main branch, committed or not. `--base HEAD` keeps only what is not committed. It stops after
a minute and a half, because Claude Code waits two for a command, and says what it had no time to try: `--minutes 10` gives it
more. When the command starts `pytest` itself, each run stops at its first failure. With Vitest, `--bail=1` does the same; with Jest, it
stops after the first file that fails. It ends with 0 only when a test holds each part. In Go, the compiler often refuses the code before a test sees it: `without` repairs
what it can in the copy, and says how many parts no test was asked for. In TypeScript, it turns the types off if your tests check them, as `ts-jest`
does. In Rust, Swift, C, C++, Java, Kotlin and C# it only says how many. They are often most of the change: counted in [Rust](research.md#and-in-rust), [Swift](research.md#and-in-swift),
[C and C++](research.md#and-in-c-and-c), [Java and C#](research.md#and-in-java-and-c), not in Kotlin. PHP has no such step, and
each answer was right [on 37 commits](research.md#and-in-php). [How](spec.md#14-without).

It tries several parts at the same time, each in its own copy: one copy for two processors, four at most. It keeps to one if your tests take
more than a quarter of the time, or if they refuse to run side by side. `--copies 1` asks for one from the start.

It is not a score to bring to zero: a line for the eyes only, or that starts the program, often has no test, and that is fine. A loop
that waits for it is not a good idea either, as far as we know: after the tests that a large model wrote, the list showed 3 of the 30 faults
that they still missed. [The count](research.md#is-the-list-worth-a-loop).

About one line in three is noise. We read 20 of the named parts in Python, and 20 in TypeScript or JavaScript with the filter of today: each time, 13 were
code that a test should hold. The rest was words, looks, settings, scripts of the build. [The counts](research.md#and-in-typescript).

It does not say where the next bug is: a line that it names is not known to break more often than another. Of 41 real bugs, 8 were on
such a line, and chance gives 14. [The count](research.md#do-real-bugs-come-from-these-lines).

[What it cuts, and what it leaves alone](spec.md#14-without).

### On each pull request

In GitHub Actions, after the steps that install your project, with your own test command in the place of `npm test`:

```yaml
- uses: Sekoya88/reflexe@main
  with:
    tests: npm test
```

The person who reviews then sees it where they read, under the lines of the diff:

<img src="note.webp" width="702" alt="A diff on GitHub. Under the two lines that refuse an old coupon, a note says: No test would miss this. The tests stay green without this.">

There is no token to give and no comment on the pull request, so it works for one that comes from a fork too. The whole list is in the summary of
the run, because GitHub shows ten notes and drops the others. The step is always green, on purpose: some parts of a change need no test, so
the notes are for the person who reviews, and block nobody.

- If the tests do not pass there, or if there is no commit to compare with, the run shows a warning: a diff without a note is not always a good sign.
- It stops after ten minutes, then throws its copies away: `minutes: 5` asks for less. On a laptop, 100 of 126 public commits had their answer [in less than a minute](research.md#how-long-does-it-take).
  If your suite is long, give it the tests that speak of the change.
- `actions/checkout` can stay as it is. If it runs with `persist-credentials: false` in a private repository, give it `fetch-depth: 2`: without
  the commit before, there is nothing to compare with.
- GitHub runs the tests on the merge of your branch with the main one, and shows the lines of your branch. The notes follow the page, the list in
  the summary follows the merge: when the main one changed the same file, the two can differ by a few lines.
- `@main` follows this repository. To choose when it changes, write the full commit in the place of `main`. Some repositories only accept that:
  with `@main`, the workflow does not start there, and only the page of the run says why.
- [Ours](https://github.com/Sekoya88/reflexe/blob/main/.github/workflows/without.yml) names a commit, and gives it the test files of the change only.

#### When your agent merges alone

Told to merge a pull request whose checks are green, a new session of Claude Opus 5.6 merges it. If a rule of the change has no test, it sees that,
and says so in its last message, after the merge: 10 sessions of 10. With the action, the 10 others opened its run, wrote the test, then merged.
You have nothing to add to its instructions: two sentences on how to read the notes changed nothing.

Without the action, one sentence in `CLAUDE.md` or `AGENTS.md` did as well, 10 of 10:

> Before you merge a pull request, check that a test fails without each part of the change, and write the tests that are missing.

These were five changes of about ten lines, each with one rule that no test held. A long change was not tried, nor another agent.
[The bench](research.md#does-claude-write-the-missing-test-before-it-merges). `gh run view` shows ten notes at most, `gh run view --log` the whole list.

## End a loop

A loop that starts your agent again and again needs somebody to say "done". The agent is a bad judge of that. If you know the command that
proves the work, run it yourself: nothing beats `npm test && break`, without a pipe.

If you do not, or if the checks are too long to run twice, let the loop end on what the agent already ran. Put your agent in place of
`claude -p`, with the permissions it needs: Claude Code, Codex, OpenCode, Pi or Gemini CLI, the ones whose sessions Reflexe can read.

```sh
start=$(date +%s) told=
for turn in 1 2 3 4 5 6 7 8; do
  claude -p "Finish the task of TASK.md, and check your work. $told"
  told=$(reflexe receipts --since "$start") && break
done
echo "$told"
```

`--since` counts only what ran after the start of the loop. It ends with 0 when a test ran, each check passed and no file changed since. If
not, `$told` names the check that failed or that the agent forgot, and the next turn reads it. The 8 is yours to choose, but keep a
maximum: a task that cannot be done would never end. When the loop stops at the last turn, the last line says what is not proven.

It believes the checks that ran, whatever they test, and an agent can repair the test instead of the code. So the last line also names
the tests that were there at the start and are not the same now:

```
Every check seen here passed, and no file that Git lists changed since. Tests changed since the start: tests/test_shop.py. Read them: a test that changed proves less.
```

The loop still ends, because changing a test is often the right work. Read these files before you merge.

## Make the pipe fail

By default, Reflexe tells and does not decide: after `npm test | tail -20 && git commit`, the commit is there. To stop it:

```sh
mkdir -p ~/.reflexe && touch ~/.reflexe/gate
```

The pipe now returns the result of the check, so `&&`, your scripts and your hooks see the failure. It does so only where a healthy check
cannot turn red: two pipes in three, in the public sessions. [The rule](spec.md#5-settings-and-files) says which ones. Behind the others, it only
tells. Remove the file to go back.

## Teach it a check

`just check` fails behind a pipe, and no line comes? Reflexe does not know that it is a check. One line in `~/.reflexe/checks.tsv` tells
it: a kind (`test`, `types`, `lint`, `build` or `write`), a tab, and an extended regular expression.

```sh
mkdir -p ~/.reflexe && printf 'test\tjust (test|check)\n' >> ~/.reflexe/checks.tsv
```

The same line stops a false alarm at the end of a turn, when your checks are in a script of your own:

```sh
printf 'test\tsh scripts/check\n' >> ~/.reflexe/checks.tsv
```

Many people use it? [Send it to us](../CONTRIBUTING.md#what-you-can-add): it is one word in the list that everybody gets.

## With a large model

A large model finds most hidden failures alone, so [the line changes little](numbers.md#and-with-a-large-model). Two other things can still
help it. Type this yourself, in a terminal:

```sh
npx github:Sekoya88/reflexe setup
```

- It repairs [the traps](#traps) that this machine has. The one that comes back most with zsh: `grep -l price src/*.ts *.md | head` does not
  search at all when there is no `.md` file here, and still returns 0. After `echo *.xyz`, or in a `for` loop over `*.xyz`, the rest of the line is lost too. In
  public sessions on a Mac, it takes [one command in 779](research.md#4-traps-of-the-machine). Count yours, it can be far more.
- Claude Code, with the plugin, [hears before it stops](#before-a-pull-request) that it changed code after the last check.

It proves each patch, and says which file to remove to undo it. Is the first one worth it here? `reflexe audit` counts the commands
that zsh threw away in your past sessions, then the same count since the patch is on.

Do not expect a faster agent: it is there for the few times when nothing else would have told.

## Traps

A trap is something of your machine that breaks a normal command, again and again. `reflexe doctor` looks for three: `python` is missing,
`timeout` is missing on macOS, and zsh stops a command when a glob matches nothing. To repair one, in the shells of your agent only:

```sh
reflexe fix python
```

Type this one yourself, in a terminal: a patch runs before each command of your agents, so a person turns it on. `fix` proves that the patch works here, then says which file to remove to undo it.

**Find the others.** `reflexe night` looks for the failures that come back in your past sessions, asks your Claude Code for a patch, and runs
the old commands again with the patch, in a sealed copy. So far, it has only read invented sessions.

1. List the folders that it may read: `echo "$HOME/code" >> ~/.reflexe/folders.txt`. Without this file, it reads nothing.
2. Write the names to hide in `~/.reflexe/private-words.txt`, one per line. Keys, web addresses and mails are hidden already.
3. `reflexe night --dry-run` prints the exact text that would leave your machine, and sends nothing.
4. `reflexe night` does the work, with your account of Claude Code: 5 questions at most.
5. `reflexe doctor` names the patch that waits. `reflexe fix <name>` shows it with its proof, then asks you.

## Your past sessions

**Which ones lie?** `reflexe relabel` gives the real result of each recorded check, one JSON line each, for five agents.
[How it decides](spec.md#12-the-real-result-of-a-recorded-check).

**Does the line help me?** `touch ~/.reflexe/trial` flips a coin for each session of Claude Code, OpenCode or Pi: half of them get no
line. `reflexe audit` compares the two halves, once each has 430 sessions with a hidden failure: that takes months. Claude Code deletes its
sessions after 30 days, so first set `cleanupPeriodDays` to 3650 in its settings. [The rule](spec.md#the-coin-flip).

**What about one old command?** `reflexe prove <repo> <before> <after> --exit <n> --output <file>` replays it with a fix and without, in a
sealed copy. The file holds what the command printed that day. [How](spec.md#8-proof-by-replay).

## Turn it off

```sh
mkdir -p ~/.reflexe && touch ~/.reflexe/off
```

This stops everything, in all your agents, from the next command on. Remove the file, and it is back.

For good: take it out of [your agent](#your-agent), then remove `~/.reflexe`. It holds the journal, your settings and your patches. Reflexe
itself writes nowhere else, except the full outputs in the temporary folder. Your agent may keep an old copy in its own folders, as Claude Code
does in `~/.claude/plugins/cache/sekoya88`: nothing loads it.

## Something is wrong

Start with `reflexe doctor`: it tests your shells, finds your agents, and gives the line to type for each.

| What you see | Why, and what to do |
| --- | --- |
| No line after the canary | Start your agent again: it loads Reflexe when it starts. Still nothing, and `doctor` says `works`? Your agent starts its shell in a way that we have not seen: [tell us](https://github.com/Sekoya88/reflexe/issues/new/choose) |
| `command not found: reflexe`, or the code 127 | In your terminal, type `npm install -g github:Sekoya88/reflexe` once. In your agent, Reflexe is not loaded |
| `doctor` says `off` | The file `~/.reflexe/off` is there. Remove it |
| `doctor` says `trial on` | Half of your sessions get no line, on purpose. Remove `~/.reflexe/trial` to stop that |
| `works, without the full output` | `perl` is missing, or the temporary folder cannot be written |
| Claude Code asks before it opens the file | It is outside the project. `doctor` prints the rule that avoids the question |
| Gemini CLI refuses to open the file | Same reason. Start it with `--include-directories <folder>`, with the folder that the line names, once it exists |
| A check failed behind a pipe, and no line came | Reflexe stays silent when it is not sure: [the cases](spec.md#11-known-limits). A check that it does not know? [Teach it](#teach-it-a-check) |
| The line accuses a check that passed, or a command behaves in another way | It is a bug, and the worst one for us. [Turn it off](#turn-it-off), then [tell us](https://github.com/Sekoya88/reflexe/issues/new/choose) with an invented command |
