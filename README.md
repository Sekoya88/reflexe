<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <img src="assets/logo-light.svg" alt="Reflex" width="420">
  </picture>
</h1>

Your coding agent runs `npm test 2>&1 | tail -20`. The tests fail, the pipe returns 0, and the agent's program records a
success. Reflex sits in the shell and says so, in one line:

```
[reflex] hidden failure: "npm test" exited with 1, the pipe returned 0 (exit codes: 1 0)
```

In public sessions of 304 people with seven agents, [one check in three](docs/research.md) throws its exit code away. The
agent often reads the failure in the text that is left. A hook, a loop that runs alone and `&& git commit` do not.

## Do you need it?

```sh
gh repo clone Sekoya88/reflex && cd reflex
bin/reflex audit     # counts the checks of your past Claude Code sessions, here, without sending anything
bin/reflex doctor    # tests the layer in your shells, looks for known traps, lists your agents
```

Under 5 % of checks in a pipe, the audit tells you that you do not.

## Load it

| You use | Do this |
| --- | --- |
| Claude Code | `claude plugin marketplace add Sekoya88/reflex`, then `claude plugin install reflex@sekoya88` |
| Codex, Cursor CLI, OpenCode, Pi, Gemini CLI, Qwen Code, Kimi Code, Goose, Cline | `bin/reflex run -- codex`, and the same with the others |
| Another agent on bash or zsh | `bin/reflex run -- <agent>`, then the test below |
| Crush, OpenHands, PowerShell, fish | Out of reach today |

The test, for any of them: ask the agent to run `reflex canary | tail -1`. It must see the `[reflex]` line.

## What it changes

- Nothing in a healthy command: same output, same exit code, same variables, apart from
  [a few cases](docs/spec.md#11-known-limits). It costs about 1 ms, and 2 to 10 ms when the command holds a pipe.
- `touch ~/.reflex/gate`: the pipe returns the code of the check. For hooks, loops and `&&`.
- `bin/reflex fix python`: repairs a trap of this machine for your agents, not for your terminal. Three are known: no
  `python`, no `timeout`, and zsh that stops when a glob matches nothing.
- Nothing is sent. The journal, `~/.reflex/journal.tsv`, holds a time, a shell, a kind and exit codes, never the command.
- `touch ~/.reflex/off` stops everything. Nothing is written in the settings of your agents or of your shell.

## State

Not released. Seen live in Claude Code 2.1.354 only. For the nine others of the table, the tests replay the way their source
code starts a shell: see [harnesses.tsv](harnesses.tsv). Tested on macOS, Debian and Ubuntu, with zsh 5.9 and bash 3.2 to 5.3.

It does not make agents better at their task: [nothing we measured shows that](docs/research.md#5-what-we-got-wrong).

[RFD 1](docs/rfd/0001-tell-the-agent-what-the-shell-hides.md) · [Specification](docs/spec.md) ·
[Implementation plan](docs/plan.md) · [Research notes](docs/research.md) · [Contributing](CONTRIBUTING.md) · MIT.
Not related to the Python web framework of the same name.
