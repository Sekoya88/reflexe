# RFD 1: tell the agent what the shell hides

| | |
| --- | --- |
| Status | Built, except the shadow run of the night and the reading of the coin flip: see the [plan](../plan.md) |
| How to read it | The decision, as it was taken that day. What the code does now is in the [specification](../spec.md) |
| Changed since | The line has [simpler words](../research.md#the-words-of-the-note). Pi and OpenCode also install in one line, as Claude Code does: the settings of these three then say which plugin to load. The coin flip counts [430 sessions per half](../spec.md#the-coin-flip), not checks. With two small models, [more bugs are gone](../research.md#does-the-work-end-better) at the end: the second non-goal was written before |
| Author | @Sekoya88, written with Claude Opus |
| Date | 2026-12-25 |
| Reviewers | Open. Two rounds of machine review so far, by a model of the author's family: they do not count as a review |
| Decision asked | Questions 3 to 5, at the end |

**TLDR.** Coding agents check their work with tests, type checks, lints and builds. One check in three loses its exit
code before the agent's program sees it, and a failure is then recorded as a success.

## Summary

An agent likes short output, so it writes `npm test 2>&1 | tail -20`. A pipe returns the exit code of its last
command, and `tail` always succeeds: the shell answers 0 whatever the tests did.

The agent often reads the failure in the text that is left. Everything that reads the code does not: a hook, a loop
that runs without a person, the `&&` in front of `git commit`, and any tool that learns from past sessions.

The same shells hold a second, smaller cost: the machine is not the one the model expects. A Mac has no `python` and no
`timeout`, and zsh stops a whole command when a glob matches nothing. The same person meets the same trap again and again.

Both come from the shell, not from one agent. How often they strike depends on what the agent likes to write.

## Problem

### Evidence

Public sessions of 304 people with seven agents: 56,257 shell calls, 3,907 checks run by 168 of them. Method and
limits: [research.md](../research.md).

| Question | Answer |
| --- | --- |
| How many checks throw their exit code away? | 33.5 %, of which 32.1 points in a pipe |
| What does the agent's program record then? | A success, 1,259 times out of 1,284 |
| How many of these checks had failed? | 41 % of those that can still be judged (two blind readings of 360) |
| Does the agent notice? | Yes, 126 times out of 136 failures. It believed a false success once |
| What comes with it? | The same check run again with nothing edited: 11.4 % after a pipe, 2.9 % after a kept code. A correlation, not a proof |
| When can nobody tell? | 7.5 % of the time. The agent then assumed success in 6 cases out of 27 |

One team counted the same habit on its own side: 1,514 test runs out of 2,084 went through `tail` or `head`
([claude-code#104504](https://github.com/anthropics/claude-code/issues/104504)).

The share depends on the agent and its model: Claude Code 64 %, Pi 38 %, OpenCode 22 %, Gemini CLI 2 %, Codex 0.3 %.

For the traps, 522 calls of 52 people failed on one, and 55 % of these failures were repeats by the same person.

### Who feels it

- A person who lets an agent run alone: the loop stops, commits or continues on a wrong number.
- The agent: it runs the check again, or works from the 20 lines it kept.
- Every tool that learns from sessions. The first version of this project did. On one Mac, 1,076 of the 1,236 failures it
  found had been recorded as successes, 1,040 of them behind a pipe.

### What this RFD does not claim

We expected agents to announce false successes. The data says no: 1 case in 136. In 66 free runs of the real Claude
Code, none was fooled, with or without the layer. The difference shows when the text says nothing: with an imposed
`npm test --workspaces 2>&1 | tail -30`, 18 runs out of 18 answered "unknown" without the layer, and 18 out of 18
gave the right answer with it.

### Why now

Agents run for longer without a person, and what drives them then is the code, not the text. Seen live in Claude Code
2.1.354: after a failing `make test 2>&1 | tail -1`, the hook that fires is `PostToolUse`, the one for successes.

The vendors have started. Claude Code 2.1.334 and 2.1.341 repair how such a run is
[shown to the person](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md), as a failure. What the model
and its hooks receive is still a success.

## Goals and non-goals

**Goals**

1. When a check opens a pipe, fails, and the pipe returns 0, the agent reads one line that says so.
2. The same files work for every agent that starts bash or zsh. No version per agent.
3. The command behaves as if the layer were absent. Where that is impossible, the layer stays out, or the case is on
   [the list of limits](../spec.md#11-known-limits).
4. A trap of the machine is found by a probe and repaired by a patch that a person turns on.
5. One command tells a person whether they need any of this.

**Non-goals**

- Rewriting what the agent wrote.
- Better task success. Nothing we measured supports that claim.
- PowerShell, fish, and agents that interpret commands themselves.
- A security barrier. The layer informs, it does not forbid.
- Sending anything anywhere. There is no server and no telemetry.

## Use cases

1. **A long test run is cut.** `npm test 2>&1 | tail -20` fails in the first package of a monorepo. The 20 lines show
   the last one, green. The agent reads: `[reflexe] hidden failure: "npm test" exited with 1, the pipe returned 0`.
2. **A loop commits on green.** `pytest | tail -3 && git commit -am wip`. With the file `~/.reflexe/gate`, the pipe
   returns the code of `pytest`: the commit does not happen, and Claude Code fires `PostToolUseFailure`.
3. **A new laptop, or a new agent.** `reflexe doctor` tests the layer in each shell, runs three probes, and prints how to
   load the layer in the agents it finds.
4. **Two agents on one machine.** Claude Code loads the layer with a plugin, Codex with `reflexe run -- codex`. Same
   files, same line, one journal.
5. **The same mistake every week.** `sed -i 's/a/b/' file` fails on macOS, in one session after another. `reflexe night` finds
   it, has a patch written, proves it on the old commands in a sealed copy, and leaves it for a person.

## Solutions available

- **A. Write it in `AGENTS.md`.** "Never pipe a test." Free. It costs context in every session, and a study of 288 runs
  found that such files [do not move correctness](https://arxiv.org/abs/2607.27250).
- **B. `set -o pipefail` everywhere.** One line, and the real code comes back. It also breaks healthy commands:
  `yes | head -1` returns 141, and 22 % of piped checks use a reader that stops early.
- **C. A hook of the agent.** It sees the text of the command, not the codes: the shell is gone when it runs. A hook that
  rewrites the command first makes the automatic mode of Claude Code
  [refuse the call](https://github.com/anthropics/claude-code/issues/109300), and each agent has its own hooks.
- **D. Wait for the vendors.** The right place for the fix is the agent itself. Codex barely has the problem, and Claude
  Code already marks some of these runs as failed on screen.
- **E. An existing tool.** [mistake-to-hook](https://github.com/aoe-lab/mistake-to-hook) turns repeated mistakes into
  reviewed hooks, [claude-zsh-compat](https://github.com/JasonGDG/claude-zsh-compat) repairs zsh globs. Neither reads the
  codes of a pipe.
- **F. A layer in the shell.** bash and zsh read a startup file before each command, and keep the code of every member of
  a pipe. This proposal.

| | A | B | C | D | E | F |
| --- | --- | --- | --- | --- | --- | --- |
| Knows the code of each member | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ |
| Healthy commands keep their result | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ |
| Same files for every agent on bash or zsh | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ |
| Costs no context when all is well | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Reaches PowerShell and built-in interpreters | ✅ | ❌ | ✅ | ✅ | ❌ | ❌ |
| Nothing to maintain | ✅ | ✅ | ❌ | ✅ | ✅ | ❌ |
| Available today | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ |

**What would kill F:** the day an agent reports the codes of a pipe itself, the layer is useless there.
`reflexe canary | tail -1` without the layer shows it, and that agent leaves the list.

## Proposal

### Components

| Component | Where | State |
| --- | --- | --- |
| The layer: loaded before each command, speaks after a hidden failure | `shell/` | Built |
| The table of checks: what counts as a test, a type check, a lint, a build or a write | `shell/checks.tsv` | Built |
| The doors: a plugin for Claude Code, `reflexe run` for the others | `hooks/`, `bin/reflexe` | Built |
| The traps: a probe and a patch in one file | `traps/` | Built, three traps |
| The audit: do I need this? | `past/audit.py`, `past/sessions.py` | Built, reads five agents |
| The proof: replay an old command in a sealed copy, with and without a fix | `past/replay.py`, `past/oracle.py` | Built, used by hand and by the night |
| The output that the pipe cut, kept for the agent | `shell/keep.sh` | Built |
| The night: from the past sessions to a proven patch that waits | `past/night.py` | Built. Its shadow run is not |

### Architecture diagram

```mermaid
flowchart LR
  A["Any agent<br/>Claude Code, Codex, OpenCode, Pi..."]
  subgraph SH["bash or zsh, one per command"]
    L["loader (new)<br/>gives the variables back"]
    C["the command of the agent<br/>unchanged"]
    S["layer (new)<br/>reads the code of each member"]
  end
  subgraph H["~/.reflexe (new)"]
    P[("active/<br/>patches")]
    J[("journal.tsv<br/>time, shell, kind, codes")]
    K[("candidates/<br/>patch and proof")]
  end
  D["reflexe doctor, reflexe fix (new)"]
  N["reflexe night (new)<br/>cause, patch, replay"]
  E[("past sessions<br/>of the agents")]
  U(("a person"))
  A -->|starts| L
  L -->|sources| P
  L -->|"arms it only if a check opens a pipe"| S
  L --> C
  C -->|exit codes| S
  S -->|"one line on stderr, only after a hidden failure"| A
  S -->|appends| J
  U -->|in a terminal| D
  D -->|"copies a patch: the probe fails without it, passes with it"| P
  E -->|only the folders that a person listed| N
  N -->|"3 failures repaired, 0 broken"| K
  K -->|"shown, then a question"| D
```

How each part works, file formats and limits: [spec.md](../spec.md).

### Operational concerns

| Concern | Answer |
| --- | --- |
| Speed | About 1 ms per command, 2 to 10 ms when it holds a pipe, up to 25 ms when it keeps an output |
| Failure of the layer | Six kinds of damage are tested: same output, same exit code. The shell can print an error about the damaged file |
| Silence | Nothing is said when another pipe could be the one that failed, or when an unknown reader can leave before the end: 7 % of piped checks |
| Security | A patch is shell code that runs before every command. It has the same power as a line in `~/.zshrc`, and the same protection. Only `reflexe fix` copies one, and it refuses to run without a terminal: that stops a mistake, not an attacker |
| Privacy | The journal holds a time, a shell, a kind and codes, never the command. The audit prints counts. The night sends masked examples of Claude Code to Claude, from listed folders only |
| Sandboxes | Tried in those of Codex and Claude Code: the note works, the journal is not written |
| Way back | `touch ~/.reflexe/off`, or remove the plugin. Nothing is written in the settings of an agent or of a shell |
| Portability | bash 3.2 to 5.3, zsh 5.9, four awks. macOS, Debian, Ubuntu |
| New versions of an agent | The way it starts a command can change. `reflexe doctor` and the canary show it, `harnesses.tsv` says what was seen, where and when |
| Cost | No model is called, except by the night: 5 questions at most, with the account of the person |

### Decisions

| Choice | Rejected | Why |
| --- | --- | --- |
| Sit in the shell | One adapter per agent | Ten real agents hand the note to their model, from the same files. Of four others, two are out of reach, one is replayed, one was only read about |
| Speak on stderr | Change the exit code | An agent wrote the pipe on purpose. Changing the result is opt-in (`gate`) |
| Speak only after a failure | Confirm every check | A false or useless note [costs success](https://arxiv.org/abs/2610.25552) |
| Startup variables, given back at once | Edit `~/.zshenv` | Nothing to undo, and the terminal of the person never sees the layer |
| awk for the judge | Python | It starts in 2 ms and is on every machine |
| One table of checks for the layer and the audit | A parser each | What is counted is what would have been watched |
| Trust a short list of readers | Trust all but a few | A healthy check that dies because its reader left would be called a failure |
| A patch carries its probe | A list of patches per system | The machine answers, not a table |
| A person turns a patch on | Automatic after a proof | A replay proves the mechanics, [not the benefit](https://arxiv.org/abs/2608.08239) |

### Delivery shape

| Milestone | Holds | Leaves out |
| --- | --- | --- |
| M0, this commit | Layer, three traps, audit, proof engine, three test suites on macOS and Debian | Any agent but Claude Code seen live |
| **M1, the first useful release** | A public repository, CI, four more agents seen live, version 0.1.0 | Learning, the cut output |
| M2 | The output that a pipe cut, kept and named in the note (built). A coin flip per session starts to count | Learning |
| M3 | The night: cause, patch, proof, a person (built). Then the shadow run | Sharing patches between people |
| M4 | The coin flip is read: what shows no effect is removed | |

Steps, tests and stop rules: [plan.md](../plan.md). It replaces the earlier plan in eleven pull requests, which started
with the night.

### Success requirements

| When | Metric | Today | Target | Read in |
| --- | --- | --- | --- | --- |
| 30 days after 0.1.0 | Failures announced, among the checks read to the end by their pipe and whose text shows a failure | 0 % | 90 % | `reflexe audit` |
| | False notes | Not known | 0 in 300 | The notes of these sessions, read by hand |
| | Agents where the canary was seen with a real model | 1, and 10 in the lab | 5 | `harnesses.tsv` |
| End of the project | Same check again, nothing edited, after a pipe | 11.4 % | 6 % | Coin flip per session, 430 checks per arm or more |
| | Trap failures that repeat an earlier one | 55 % | 25 % | The sessions that `reflexe night` reads |

## Open questions

1. **Settled: the name.** `reflexe`, for the repository, the plugin and the command. The first commit said `reflex`, which
   is the command of a [Python web framework](https://reflex.dev/open-source). Decided by @Sekoya88 on 2026-12-25.
2. **Settled: it is public.** GitHub runs the checks and protects `main` only on a public repository of a free account.
   `scripts/guard.py traces --all` read the whole history first. Decided by @Sekoya88 on 2026-12-25.
3. **Is the note useful when the text already shows the failure?** The agent knows in 93 % of the cases. In the meantime
   the note is always sent, M4 measures it. Owner: @Sekoya88.
4. **Should `gate` be the default for agents that run alone?** In the meantime it is off. Owner: open.
5. **Do learned patches travel between people?** A pack learned on others covers 31 % of the traps of a new person with
   3 patches, 50 % with 40. In the meantime: three traps for everyone, the rest stays on the machine. Owner: open.

## Links and references

- Specification: [spec.md](../spec.md). Plan: [plan.md](../plan.md). Data, method, negative results:
  [research.md](../research.md). What was seen of each agent: [harnesses.tsv](../../harnesses.tsv).
- Related issues: [51 zsh failures per 1,000 calls](https://github.com/anthropics/claude-code/issues/103027),
  [no choice of shell in Codex](https://github.com/openai/codex/issues/48678),
  [false exit code 0 in the background](https://github.com/anthropics/claude-code/issues/90659).
- Papers on learning from traces: [AT-AT](https://arxiv.org/abs/2610.34679),
  [Symbolic Constraint Agents](https://arxiv.org/abs/2610.25552),
  [Phantom Guardrails](https://arxiv.org/abs/2607.13083).
