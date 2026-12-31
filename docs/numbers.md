# Numbers

What was measured, in plain words, and what it does not show. How each number was counted is in the [research notes](research.md).

| Question | Answer | What it does not show |
| --- | --- | --- |
| How often does a check lose its result? | [One in three](#one-check-in-three-loses-its-result), in the public sessions of the 168 people who ran one | People who publish their sessions are not everyone. [Count yours](guide.md#what-it-caught) |
| Does the agent notice alone? | For 126 of the 136 failures that we read (93 %), in the text | What reads the exit code does not |
| Does the line reach the model? | [In ten agents of ten](#the-line-reaches-the-model-in-ten-agents-out-of-ten) | That the model believes it |
| Is the bug gone at the end? | [32 times of 40 with Reflexe, 8 without](#is-the-bug-gone-at-the-end) | Another pipe |
| And with a large model? | [No difference](#and-with-a-large-model): 40 times of 40 with Reflexe, 40 without | A long session, a real project |
| Do the tests see the change? | [In 44 commits of 70](#green-with-the-change-green-without-it), a part of the code can go and they stay green | [That a bug hides there](research.md#do-real-bugs-come-from-these-lines) |
| Does it save work? | [Claude Code stops running the suite twice](#claude-code-stops-running-the-suite-twice), just to read the error | A pipe that the agent chose |
| Why not `pipefail`? | [It tells as much, but it blames healthy tests](#pipefail-tells-as-much-but-it-blames-healthy-tests) | |
| Does it slow a command down? | About 1 ms, 2 to 10 with a pipe, 4 to 19 when the pipe hides a failure, up to 25 when its output is kept | Your machine: `python3 scripts/cost.py` |
| Are saved sessions right? | [One recorded success in five is a failure](#one-recorded-success-in-five-is-a-failure) | |

## One check in three loses its result

It depends a lot on the agent.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/lost-dark.svg">
  <img src="charts/lost-light.svg" width="600" alt="Checks that lose their exit code: Claude Code 63.6 %, Pi 37.7 %, OpenCode 22.0 %, Gemini CLI 2.4 %, Codex 0.3 %.">
</picture></p>

[How it was counted](research.md#1-checks-lose-their-exit-code).

## The line reaches the model, in ten agents out of ten

These are the real agents, in a container without network, in front of a fake model. [The lab](../lab/run.py) reads what this model
receives. Once a week, GitHub runs it with [the last version of each agent](../.github/workflows/lab.yml). Nine of the ten then open the full
output that the line names. Gemini CLI [refuses](spec.md#9-the-output-that-the-pipe-cut): the file is outside the project.
Cursor CLI also loads Reflexe, through a clone, but it is not among them: only the way it starts its shell was replayed.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/told-dark.svg">
  <img src="charts/told-light.svg" width="600" alt="Ten real agents, a check piped into tail. The model is told that the check failed: 0 of 10 agents without Reflexe, 10 of 10 with it, with bash as the login shell, then with zsh. 7 of the 10 run bash in both.">
</picture></p>

**Does the model believe it?** Not always. We put a small open model behind six of these agents, and a second one behind five of them,
with a suite that fails behind `| tail -30`. The line arrived in 110 sessions out of 110. Without it, the first model says that the suite
fails in 4 of 60 sessions; with it, in 45 of 60. The second one goes from 0 to 6 of 50: it often reads the line, then explains it away.
[The runs](research.md#other-agents-with-small-open-models). The line had more technical words then, and
[we changed them](research.md#the-words-of-the-note).

## Is the bug gone at the end?

We gave two agents, on two small open models, a project where one line may be wrong, and one command to check it. Then a program ran the
tests on what the agent left. [The rule came first](research.md#does-the-work-end-better), before the first of the 280 sessions.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/repaired-dark.svg">
  <img src="charts/repaired-light.svg" width="600" alt="Is the bug gone at the end? With one line wrong, it is right at the end in 38 sessions of 40 without a pipe, 8 behind the bare pipe, 13 with pipefail, 32 with Reflexe. With nothing wrong, the agent says so and touches nothing in 31 sessions of 40 behind the bare pipe, 28 with pipefail, 33 with Reflexe.">
</picture></p>

Behind the pipe, the bug is gone in 8 sessions of 40. With Reflexe, in 32. When nothing is hidden, in 38. On tests that pass, we saw no
difference.

`pipefail` gets 13. Seen after the fact: nearly all of that gap is in OpenCode, which never shows an exit code to its model, 1 of 20 there
against 18 with Reflexe. Pi shows the exit code, as [eight other agents](research.md#does-the-work-end-better) do, and there we saw no clear
difference: 12 and 14 of 20.

This pipe cut every trace of the failure. The measure says nothing about a pipe that leaves the error in sight.

## And with a large model?

No difference. Claude Code, on Claude Opus 5.6 and Claude Sonnet 5.6, got the same bugs behind the same pipe. The bug is gone in 40 sessions
of 40 without Reflexe, and in 40 of 40 with it. Both models see that the pipe cut something, and look behind it.

One thing changed, seen after the fact: Sonnet opens the file that the line names instead of running the tests again. It ran them 2 or 3
times in a session, against 4 to 6. For Opus, nothing changed. [How it was counted](research.md#with-a-large-model).

So the line is not there to make a large model smarter. It is there for what believes an exit code: `&&`, a hook, a script, a loop. And for
small models.

## Green with the change, green without it

We took 107 public commits signed by Claude, with code and tests in Python. The tests of 70 could run here. `reflexe without` took each part
of the change away, and ran them again:

- in 44 commits, a part of the code can go and the tests stay green;
- in 10, the whole change can go. Most of these add tests for older code;
- in 16, a test holds each part that was tried.

Large models do it too: a part can go in 26 commits of the 44 signed by Claude Opus 5.5.

We drew 20 of these parts at random and read them. For 13, a test should have failed: a refusal in production, a rollback, a migration. And
for more than half of the parts, a report of coverage shows nothing missing: the line ran, or the statement that holds it, and nobody looked
at what it did.
[How it was counted, and what it does not show](research.md#10-green-with-the-change-green-without-it).

In TypeScript or JavaScript, on 39 other commits: in 27 a part can go, in 1 the whole change can go. There too, 13 of the 20 parts that we read should have
a test. Our first filter also named types and comments, which no test can hold: only 8 of 20 were worth it. We repaired it and counted
again. [That count](research.md#and-in-typescript).

When the tests check the types too, as `ts-jest` does, the compiler refused the code before a test saw it, and `without` took this for a test: 248 parts, in 20
commits of 57. It now turns the types off in its copy and asks again: none is left. [That count](research.md#when-the-tests-check-the-types).

Sometimes the tests do not even open the file: this is so in 23 commits of the 71 where a part can go. `without` names that file on a line
of its own, because better tests in the same place would change nothing. [That count](research.md#files-that-the-tests-never-open).

In Go, the compiler often refuses the code before a test sees it, and `without` took this for a test: 199 parts of 364, on 31 commits. It now
repairs the copy and asks again: a test holds 113 of the 199, 37 can go, and 49 are empty already or still do not build.
[That count](research.md#and-in-go).

In Rust, the compiler does even more of the work: of 214 parts, on 29 commits, it alone held 134, and a test 27. To ask again gave too few answers
there, so `without` only says how many parts no test was asked for. [That count](research.md#and-in-rust). In Swift it is 558
of 889, on 24 commits, and a test 129. [That count](research.md#and-in-swift). In C and C++ it is 160 of 312, on 37 commits, and a test 70.
[That count](research.md#and-in-c-and-c). In C# it is 645 of 1,182, on 29 commits, and a test 225, and in Java
270 of 473, on 16 commits, and a test 88. [That count](research.md#and-in-java-and-c).

Before it says that tests prove nothing, `without` breaks all the code of its copy, tests and scripts too, and runs them once more. A command
that stays green tests something else, and gets no answer. No time for that run: no answer either. It stops 35 wrong answers of 35, and loses none of 41 right ones. [That count](research.md#does-the-command-test-the-copy).

**Then, how to get the missing tests?** Ask for them. On 12 of these commits, 215 faults put by a program pass the tests. Claude Opus 5.6
wrote tests that catch 185 of them, in a new session, with the diff of the commit and this request:

> Write the tests that are missing, so that a mistake made later in the code of this commit is caught.

With the output of `reflexe without` too, it catches 191: the same, as far as we can tell. With our first version of this output, it caught
162. It said "write one that fails without them", and the agent tested these lines and forgot the others. We changed the sentence.
[The bench](research.md#does-the-list-help-an-agent).

These sessions had no shell. With one, the same request caught 153 faults of 185, against 162 on the same projects: 11 projects cannot tell
this from chance. We also made a command of it, `/reflexe:tests`. It caught fewer than the sentence, twice, so we did not keep it:
[paste the sentence](research.md#in-a-session-with-a-shell-and-as-a-command).

**It does less in TypeScript or JavaScript:** 153 faults of 219, on 12 other projects. Our rule asked for 70 % to say that the advice holds there too, and this
is 69.9 %. Of the 66 faults that it missed, 47 are in three of the projects. [That bench](research.md#the-same-request-in-typescript).

## Claude Code stops running the suite twice

This one is live, with a real model, on a pipe that we imposed: [the runs](research.md#3-real-claude-code-with-and-without-the-layer).

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/rerun-dark.svg">
  <img src="charts/rerun-light.svg" width="600" alt="Claude Code, live. It runs the suite again just to read the error: 20 of 20 sessions when no file is named, 0 of 20 when the file is named. It says rightly that the suite fails: 0 of 18 without Reflexe, 18 of 18 with it.">
</picture></p>

## pipefail tells as much, but it blames healthy tests

A `grep` that finds nothing returns 1, a `head` that leaves early kills the tests, and `pipefail` then turns a green suite red.
Reflexe blames no more healthy checks than the bare shell, and keeps what `tail` cut. `pipefail` is still better at two things: it
costs nothing, and `&&` stops by itself. But it tells only through the exit code, and OpenCode does not show that code to its model.

<p align="center"><picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/bench-dark.svg">
  <img src="charts/bench-light.svg" width="600" alt="Bare shell, pipefail and Reflexe on the pipes that agents write. The agent is told of a failure: 0 %, 96.1 %, 96.4 %. The whole output is in a file: 0 %, 0 %, 95.9 %. A healthy check is blamed: 1.6 %, 6.8 %, 1.6 %, and over 64 KB of output 1.6 %, 23.9 %, 1.6 %.">
</picture></p>

`python3 scripts/bench.py` prints these numbers: the 50 shapes of pipe that agents write most, weighed by how often they write them.
The bare shell and Reflexe get the same on macOS and on Ubuntu 26.04. On Ubuntu, `pipefail` moves from one run to the next: the check
and `head` race. The chart shows the macOS run.

## One recorded success in five is a failure

Of the checks that public sessions call a success, **20 % are failures** (17 to 22 %). Whoever trains, grades or compares agents on
recorded sessions learns from these labels. `reflexe relabel` writes the real result of each check, or says that nobody can tell:
[how it was scored](research.md#the-labels-of-recorded-sessions).
