# Find your way

What is written about Reflexe, and which file answers what. New here? The [README](../README.md) is enough to know what it does and to
install it. Then come back when you have a question.

## Which file answers what

| Your question | Read |
| --- | --- |
| What is it? Do I need it? How do I install it? | [README](../README.md) |
| Can I see it work? | [The page](https://sekoya88.github.io/reflexe/), or type `bin/reflexe demo` |
| How do I use it: update it, turn it off, read what it caught, repair it? | [Guide](guide.md) |
| What does it change? What does nobody know yet? | [Numbers](numbers.md) |
| What exactly does it do to a command? What does it promise, and what escapes it? | [Specification](spec.md): its [promises](spec.md#2-promises), its [limits](spec.md#11-known-limits) |
| Where does this number come from? What did we get wrong? | [Research notes](research.md) |
| Why is it made this way? | [RFD 1](rfd/0001-tell-the-agent-what-the-shell-hides.md) for the layer, [RFD 2](rfd/0002-a-receipt-for-each-check.md) for the receipts |
| What is left to do? | [Plan](plan.md) |
| How do I change something? | [CONTRIBUTING](../CONTRIBUTING.md) for you, [AGENTS](../AGENTS.md) for your agent |
| I found a security problem | [SECURITY](../SECURITY.md), in private |

An RFD, a request for discussion, is the page that explains a decision before its code. It is not rewritten after.

Two files disagree? For what the code does, the specification is right. For a number, the research notes are. Then
[tell us](https://github.com/Sekoya88/reflexe/issues/new/choose): the other file is wrong.

## The words

| Word | Meaning |
| --- | --- |
| Agent | The program that starts shell commands for a model: Claude Code, Codex CLI, OpenCode... |
| Check | A command whose exit code is its result: tests, types, lint, build. Writes such as `git push` are watched too |
| Exit code | The number that a command leaves when it ends: 0 for a success, another one for a failure |
| Reader | A command that takes the output of a check through a pipe: `tail`, `grep`, `head`... |
| Hidden failure | A check opens a pipe and fails, and the pipe returns 0 |
| Line, or note | What Reflexe adds for the agent, after a hidden failure. It starts with `[reflexe]` |
| Full output | The file that the line names: all that the check sent into the pipe |
| Gate | The empty file `~/.reflexe/gate`. With it, the pipe returns the failure of the check where that is safe, two pipes in three. Elsewhere, Reflexe only tells |
| Layer | The files of `shell/`, loaded in the shell before the command of the agent |
| Armed | The command holds a check that opens a pipe, so the layer stays. Otherwise it has removed itself |
| Canary | A check that always fails, to see if the line arrives |
| Trap | Something of this machine that breaks a normal command, with a probe that shows it |
| Patch | A few lines of shell that repair a trap |
| Receipt | The last run of a check, its real result, and what changed since |
| Night | The command that finds a trap in past sessions, has a patch written, and proves it |

## The folders

| Folder | Holds |
| --- | --- |
| `shell/` | The layer. It is the only part that runs in the commands of your agent |
| `bin/reflexe` | The command that you type. `reflexe help` lists what it does |
| `hooks/`, `.claude-plugin/`, `package.json` | How Claude Code, Pi and OpenCode load the layer |
| `traps/` | One file for each known trap, with its patch |
| `past/` | What reads your past sessions: the audit, the receipts, the real results, the night |
| `lab/` | Real agents in a container, in front of a fake model or a small open one |
| `tests/` | One file for each part. `scripts/check` runs them all |
| `scripts/` | `check`, which runs every test before a push, the benchmark, the charts, and the guard that reads each pull request |
| `docs/` | These files, and `charts/`, their pictures. `index.html` and `film/` are the page. `scripts/site` shows all of it on your machine |
| `harnesses.tsv` | For each agent: how it starts a command, how to load the layer, and what was seen |
