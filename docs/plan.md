# Plan

What is built, what is left, and what would make us stop. How each part works is in the [specification](spec.md).

## Where we are

Built, and tested on macOS and on Ubuntu at each change, the layer on Windows too:

- **The layer.** It tells the agent that a pipe hid a failure, and keeps the whole output in a file.
- **The install.** One line for Claude Code, Codex, Pi and OpenCode, `reflexe run --` in front for seven other agents.
- **What reads your past sessions.** The audit, the receipts, the real result of each check, and the night, which writes a patch.
- **The proof.** Real agents in a container, tried again [once a week](../.github/workflows/lab.yml) with their last versions, a benchmark, and
  [a count of the bugs that are gone](numbers.md#is-the-bug-gone-at-the-end).

Seen with a real model: Claude Code with a large one, six other agents [with small ones](research.md#other-agents-with-small-open-models).

The first version is called 0.1.0, and [the releases page](https://github.com/Sekoya88/reflexe/releases) says if it is out. Versions are names for
people: an install takes the last commit of `main`, whatever the version.

## What is left

| What | Why | Done when |
| --- | --- | --- |
| Another agent with a large model | Only Claude Code was seen with one | The canary arrives, and an answer quotes the line. [How to](../CONTRIBUTING.md#see-an-agent-live) |
| A review from outside | No other person has read the whole of it, nor another model than Claude | Somebody did, and each remark has its answer |
| The shadow run of the night | A patch is tried on old commands, never on those of today | A patch that breaks a command of today is named, and the proof says how many times it fired without harm |
| The audit, 30 days after 0.1.0 | How many failures does the layer miss on a real machine? | It announced 90 % of those that a pipe hid. The sessions without a single note do not count: it may not have been loaded there |
| [The coin flip](spec.md#the-coin-flip) | Does the line change what a large model does? | 430 sessions per half hold a hidden failure. That is over three months on one busy Mac |

The work was cut in five steps. M0 and M2 are built, M1 ends with version 0.1.0, M3 waits for the shadow run, and M4 is
the coin flip: what it shows to be useless is removed.

## What would make us stop, or turn

| If | Then |
| --- | --- |
| The audit finds that the layer announced less than 90 % | We read the missing ones, one by one, before we build anything else |
| The coin flip shows fewer checks run twice | The line stays on |
| It shows no difference | The line is off by default. `gate` and the journal stay, for hooks and loops |
| It shows more checks run twice, or one healthy command is broken | The line goes, and the [research notes](research.md) say why |
| Ten causes of traps from three machines, and no patch passes its proof | The night goes, and people write the traps |
| An agent reports the codes of a pipe by itself | It leaves the list, and `doctor` says that the layer is useless there |
| An agent no longer reads the startup variables, and has no other door | It is out of reach. Nobody writes an adapter |
| More than 1 % of the repositories that run a check hide a failure in their workflows | We build `reflexe ci`. On 2026-12-26 it was 0.5 %: [the count](research.md#9-the-same-trap-in-the-workflows-of-github) |
| People ask for PowerShell | A count of real sessions first. In Claude Code, PowerShell 7.6 hides a failure behind `Select-Object -First`, [not behind `-Last`](research.md#in-claude-code-on-windows) |
