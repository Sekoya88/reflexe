<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="Reflexe" width="420">
  </picture>
</h1>

Your coding agent runs `npm test 2>&1 | tail -20`. The tests fail, the pipe returns 0, and the agent's program records a
success. Reflexe sits in the shell and says so, in one line:

```
[reflexe] hidden failure: "npm test" exited with 1, the pipe returned 0 (exit codes: 1 0). Full output: /tmp/reflexe-1000/4711-1.txt
```

The agent opens the file instead of running the tests again: 20 sessions out of 20, against 20 new runs out of 20 without it.

In public sessions of 304 people with seven agents, [one check in three](docs/research.md) throws its exit code away. The
agent often reads the failure in the text that is left. A hook, a loop that runs alone and `&& git commit` do not.

## Do you need it?

```sh
gh repo clone Sekoya88/reflexe && cd reflexe
bin/reflexe audit     # counts the checks in the past sessions of your agents, here, without sending anything
bin/reflexe doctor    # tests the layer in your shells, looks for known traps, lists your agents
```

Under 5 % of checks in a pipe, the audit tells you that you do not.

## Load it

| You use | Do this |
| --- | --- |
| Claude Code | `claude plugin marketplace add Sekoya88/reflexe`, then `claude plugin install reflexe@sekoya88` |
| Codex, Cursor CLI, OpenCode, Pi, Gemini CLI, Qwen Code, Kimi Code, Goose, Cline | `bin/reflexe run -- codex`, and the same with the others |
| Copilot CLI | `bin/reflexe run -- copilot --bash-env` |
| Another agent on bash or zsh | `bin/reflexe run -- <agent>`, then the test below |
| Crush, OpenHands, PowerShell, fish | Out of reach today |

The test, for any of them: ask the agent to run `reflexe canary | tail -1`. It must see the `[reflexe]` line.

## What it changes

- Nothing in a healthy command: same output, same exit code, same variables, apart from
  [a few cases](docs/spec.md#11-known-limits). It costs about 1 ms, 2 to 10 ms when the command
  holds a pipe, and up to 25 ms when it keeps an output.
- What `tail`, `head` or `grep` hid from a failed check stays in `$TMPDIR` for a day, 20 files at most, for you only. Outside
  its sandbox, Claude Code asks before it opens them: `doctor` prints the rule that avoids the question.
- `touch ~/.reflexe/gate`: the pipe returns the code of the check. For hooks, loops and `&&`.
- `bin/reflexe fix python`: repairs a trap of this machine for your agents, not for your terminal. Three are known: no
  `python`, no `timeout`, and zsh that stops when a glob matches nothing.
- `bin/reflexe night`: finds the traps that nobody listed. It reads the folders you list in `~/.reflexe/folders.txt`, asks your Claude
  Code for a patch, and replays your old commands in a sealed copy. The patch waits until you read it: `reflexe fix <name>`.
- Nothing is sent, except by the night, which only you start: 5 masked examples per trap, to Claude. `--dry-run` prints them first.
  The journal, `~/.reflexe/journal.tsv`, holds a time, a shell, a kind and exit codes, never the command.
- `touch ~/.reflexe/off` stops everything. Nothing is written in the settings of your agents or of your shell.

## State

Not released. The night has only read invented sessions. [The lab](lab/run.py) runs ten real agents in a container without network, against a fake model, and reads what this
model receives: the note reaches it in all ten, in none without the layer. With a real model: Claude Code only. Cursor CLI is
replayed from its source. Versions: [harnesses.tsv](harnesses.tsv). Tested on macOS, Debian and Ubuntu, with zsh 5.9 and bash 3.2 to 5.3.

It does not make agents better at their task: [nothing we measured shows that](docs/research.md#5-what-we-got-wrong).

[RFD 1](docs/rfd/0001-tell-the-agent-what-the-shell-hides.md) · [Specification](docs/spec.md) ·
[Implementation plan](docs/plan.md) · [Research notes](docs/research.md) · [Contributing](CONTRIBUTING.md) · MIT.
