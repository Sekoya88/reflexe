# Research notes

What was measured from 2026-12-25 to 2027-01-01, how, and what turned out to be wrong. No session, command or name is in this
repository: only counts.

## Data

Fifteen public sets of agent sessions, 1,041 files, 59,370 shell calls, 56,257 once copies are removed, 304 people,
1,692 sessions.

| Agent | Shell calls | People |
| --- | --- | --- |
| Codex | 18,044 | 19 |
| Claude Code | 14,448 | 244 |
| Pi | 13,927 | 34 |
| OpenCode | 5,739 | 13 |
| Gemini CLI | 3,271 | 7 |
| OpenClaw | 655 | 1 |
| Cursor | 173 | 1 |

A few people give most of the calls, and people who publish their sessions are not everyone. Read the shares as "it happens
a lot", not as the rate of all users.

The largest sets: [SWE-chat](https://huggingface.co/datasets/cfahlgren1/SWE-chat) (ODC-By; this is a public copy, the
original asks for contact details), [trace-commons](https://huggingface.co/datasets/trace-commons/agent-traces)
(CC-BY-4.0), [real Pi sessions](https://huggingface.co/datasets/MaxDevv/real-pi-coding-agent-traces-sessions)
(licence of each source). Two small sets of Codex sessions declare no licence. Nothing of any set is copied here.

## 1. Checks lose their exit code

A check is a test, a type check, a lint or a build. The command is split without running it, and we look at what stands
after the check.

| What happens to the code | Checks | Share |
| --- | --- | --- |
| Kept | 2,554 | 65.4 % |
| Lost in a pipe | 1,256 | 32.1 % |
| Printed by the agent itself | 45 | 1.2 % |
| Lost because another command follows | 41 | 1.0 % |
| Lost by `\|\|` | 11 | 0.3 % |

- 1,308 of these 3,907 checks, 33.5 %, throw it away. Counting a copied call once, whatever the session, gives 33.7 to 33.8 %.
- 106 of the 168 people who ran a check are hit. The mean of the shares per person is 42 %. The counts of each person, without a
  command or a name, are in [film/checks.js](film/checks.js).
- Of the 1,284 lost codes whose recorded result is known, 1,259 came back as 0.
- Of the 1,256 pipes: 91 % have one reader, `tail` comes first (761), then `grep` (311), `head` (141) and others (43). 22 % of
  the readers stop early. 82 pipes are followed by `&&`: the next command runs on a wrong result.
- The awk judge of the layer recognizes 1,254 of these 1,256 pipes. By reading alone it would watch 963 (77 %): the other readers
  can leave before the end, or are not on its list. With a copy of the output it watches 1,178 (94 %), and keeps the whole output
  of 1,114 (89 %). With `gate`, 827 (66 %) return the code of the check: in the others, a healthy check could turn red.
- A check behind a bracket or a loop, as in `(cd web && npm test) | tail`, is not in these counts. There is one in all calls.

By agent, share of checks that lose their code. Cursor has 3 checks only.

| Agent | Lost | Checks | People |
| --- | --- | --- | --- |
| Claude Code | 63.6 % | 1,100 | 126 |
| Pi | 37.7 % | 1,451 | 27 |
| OpenCode | 22.0 % | 227 | 6 |
| Gemini CLI | 2.4 % | 255 | 4 |
| Codex | 0.3 % | 871 | 10 |

By model, share of checks in a pipe, models with 100 checks or more:

| Model | Share | Checks |
| --- | --- | --- |
| Claude Fable 5 | 71 % | 110 |
| Claude Opus 4.6 | 57 % | 800 |
| Claude Opus 4.5 | 47 % | 351 |
| Claude Sonnet 4.6 | 46 % | 158 |
| GPT-5.3 Codex | 5 % | 514 |
| GPT-5.4 | 0 % | 151 |

An outside count finds the same habit: 1,514 of 2,084 test runs of one team in `tail` or `head`
([claude-code#104504](https://github.com/anthropics/claude-code/issues/104504)).

On the Mac of the author, 15 days (11 to 25 December 2026, without the sessions of this project), `reflexe audit`: 1,050 checks,
597 of them in a pipe that reads to the end. 586 came back as a success, and 134 of these show a failure in their text. All four
numbers count checks. Since then, `reflexe audit` counts commands for the last two: one that holds two checks counts once there.
The first version of this project learned from the sessions of the same Mac: of the 1,236 failures it found, 1,076 had been
recorded as successes, 1,040 of them behind a pipe.

On that Mac, Codex CLI ran 12,104 commands in the same days, 49 of them checks, and none in a pipe. The audit gives its verdict
per agent for that reason: the layer has nothing to do there.

### With RTK

[RTK](https://github.com/rtk-ai/rtk) rewrites the commands of an agent before they start, so that their output is shorter: `npx tsc` becomes
`rtk tsc`, and that is what the layer sees. Tried on macOS with two versions of RTK:

| | RTK 0.43.0 | RTK 1.4.0 |
| --- | --- | --- |
| The layer names a check, a commit or an install in front of a pipe in 1,260 public calls. RTK rewrites | 910 | 578 |
| The layer then named nothing | 16 | 15 |
| 33 commands of RTK in front of fake tools that all return 3: RTK returns 3 too | 33 | 33 |

All those that it lost are linters, one in five of the 78 in these calls: RTK writes `rtk lint` for `npm run lint`, `pnpm lint` and `npx eslint`. The
layer now knows this name, and loses none.

RTK can also write a green for a tool that failed. 24 of its commands ran in front of fake tools that write one line it cannot know, such as "command not found",
and return 1:

| | RTK 0.43.0 | RTK 1.4.0 |
| --- | --- | --- |
| It writes that there is no error, as `TypeScript: No errors found` | 6: `tsc`, `lint`, `mypy`, `clippy`, `go vet`, `next build` | 4: `lint`, `clippy`, `go vet`, `next build` |
| It writes nothing at all | 9 | 1 |
| It returns 0 | 1: `golangci-lint` | 1: `golangci-lint` |

Behind a pipe, the line of the layer is then the only thing that says the truth. For `golangci-lint` nothing does: RTK turns its 1, "there are issues", into 0, on purpose.
The issues are in the text, and `rtk golangci-lint run && git push` pushes. The layer sees a success.

### In Claude Code on Windows

There, Claude Code runs the bash of Git. In the public sessions, 11 of the 244 people with Claude Code are on Windows, and each of the 5 who ran a check lost
a result in a pipe. [The rule was written before the measure](https://github.com/Sekoya88/reflexe/issues/237). On 2027-01-01, on a Windows machine of GitHub, with
Claude Code 2.1.358 and a fake model:

| | Asked | Seen |
| --- | --- | --- |
| The line, after the install of the README | it arrives | it arrives |
| The checks of `test_layer.py` that pass in this bash, 5.3 | all, or the test is at fault | 1,297 of 1,352. The 55 others read the rights of a file, which this bash does not show |
| Added to `echo hi`, the middle one of 20 | 100 ms at most | 3 ms |
| Added to a check in a pipe | 400 ms at most | 128 ms with `cat`, 201 ms with `tail` |

**One thing was broken: the agent could not open the file.** The line said `/tmp/...`, a place that only this bash knows, and the Read tool answered that the
file does not exist. With a folder in its short form, such as `RUNNER~1`, Claude Code asks a person each time. The line now gives the whole name, and Read opens it.

Claude Code can also start PowerShell. A program that returns 3 was put in front of a few readers, with PowerShell 7.6:

| After the program | What Claude Code says |
| --- | --- |
| nothing, `Select-Object -Last 1`, `Select-String`, `Tee-Object`, `Out-String`, or `; echo done` | `Exit code 3` |
| `Select-Object -First 1`, `findstr`, `tail` of Git, or `; git --version` | a success |

So the last lines hide nothing when PowerShell itself cuts them, and `tail` still hides a failure there. We build nothing for PowerShell.

Not known: a day of work of a real person on Windows, PowerShell 5.1, and how another agent starts PowerShell.

### Test files that start by their path

Agents also start a test file without a runner: `node test.mjs`, `python3 test_a.py`, `./run-tests.sh`. The layer looked for the name of a
runner, so it said nothing. In the same 56,257 calls:

| | Checks | People |
| --- | --- | --- |
| A test file that starts by its path | 640 | 20 |
| In a pipe | 43 | 9 |
| Its output shows a failure, and the call came back with the code 0 | 17 | 6 |

The 43 pipes were read one by one, and one of them is not a test. The layer now goes by the name of the file: `test` or `tests` as a word of its
own, after `python`, `node`, `bun`, `deno run`, `tsx`, `ts-node` or a shell, or behind `./`. Names such as `verify` or `smoke` stay out, 41 more
pipes from 4 people: there, a code other than 0 can be an answer.

These files go into a pipe less often than a runner, 7 % against 32 %. Counted with them, the share of lost codes above would be about 30 %
instead of 33.5 %.

### Which checks does the list miss?

[The rules](https://github.com/Sekoya88/reflexe/issues/201) were written before each count. 56 names that the list did not know were looked for in public commits
signed by Claude, from 1 to 14 December 2026.

- **The first rule was wrong, and was dropped.** It asked that half of 100 messages hold the name as a command. Of ten names that the list knows
  already, `pytest` and `eslint` among them, one passes it. It measured how people write a message.
- **The second rule:** the commits, times the share that holds the name as a command, must reach 200, and again from 17 to 30 November. 21 names pass. Three of them
  were read and went out: `busted`, `bandit` and `pest` are English words first. 18 go in, from `actionlint` to `svelte-check`. `just test`, `hadolint` and
  `python manage.py test` stay out: a person can add them.
- **An option hid the check.** `npx vitest | tail` was known, `npx -y vitest | tail` was not. That is repaired for each starter of the list.
- **`pnpm vitest` too,** though pnpm documents it as `pnpm exec vitest`. Commits do not say how a command was typed, so the ways to start a check are
  counted in public sessions, and the rule asks 10 calls from 3 people. `pnpm` passes, with 121 calls from 10 people. `yarn`, `bun`, `php`, `docker exec` and `mise exec` do not.

Then both lists read 135,973 different commands of 212 people, from the three largest sets, as they are on 2026-12-30:

| | |
| --- | --- |
| Checks that only the new list knows | 259, from 26 people |
| In a pipe, where a failure can hide | 99 |
| Read one by one, once copies are removed: no check | 3 of 178 |
| Checks that only the old list knew | 0 |

It is little: 0.8 % more checks, and nothing for 171 of the 197 people who run one. For two people, it is 19 and 26 % of their checks. The names were chosen in commits,
and these sessions hold few of them: nobody there runs `rubocop`, `phpstan` or `actionlint` behind a pipe.

### Two pipes of the same size

`ls src | head; pytest | tail -15`: the shell gives the codes of a pipe, not which pipe of the text it was. When one of two pipes of the same size holds no
check, the layer stays silent, on purpose. We asked what this costs, and if the last word of the reader, `-15` here, should tell them apart.
[Each rule was written before its count](https://github.com/Sekoya88/reflexe/issues/257).

| Sessions | Commands | Silent for this reason | Asked, to build it |
| --- | --- | --- | --- |
| Public ones, a failed check in a pipe and a success at the end | 385, of 65 people | 4, of 3 people | 10 %, of 20 people |
| Claude Opus 5.6 in our own benches, a check in a pipe read to its end | 136, in 75 sessions | 13 (9.6 %), in 3 benches | 10 %, in 3 benches |

**Nothing is built, and the second count missed by one command.** The last word, or the reader, would have told 11 of the 13 apart.

The second rule came after the first count, for a reason seen in it: 9 commands in 10 of the public sample come from older models, which write one pipe per
command. The newest ones write 1.5 to 1.9. So this hole grows with the models, and a report from real work would be a reason to open it again.

## 2. What the agent believes next

Of the 1,308 checks that lost their code, 360 were drawn at random and read twice. The second reading did not see the first.

| Real result | Checks | What the agent did |
| --- | --- | --- |
| Failed | 136 | Knew it: 126. Asked again: 4. Unclear: 5. Believed it had passed: 1 |
| Passed | 197 | |
| Nobody can tell | 27 | Knew by another way: 8. Asked: 8. Unclear: 5. Took it as passed: 6 |

A first reading of 200 other checks, mixed with 40 checks whose result was known, gave 44 % of failures (± 7 points) and
38 right answers out of 40 on the known ones.

The same check run again, with nothing edited in between:

| | After a pipe | After a kept code |
| --- | --- | --- |
| All | 11.4 % (114 of 1,002) | 2.9 % (36 of 1,242) |
| Only the 53 people who did both | 11.0 % | 3.0 % |

After a pipe, it depends on the real result: 4 % when it had passed, 18 % when it had failed, 41 % when nobody can tell.
This is a correlation. People and tasks differ, and the coin flip of the [plan](plan.md#what-is-left) is there to settle it.

## 3. Real Claude Code, with and without the layer

Version 2.1.354, an invented npm monorepo with one failing package.

| Command | Without | With |
| --- | --- | --- |
| Chosen by the agent, 66 sessions in all | no false success | no false success |
| `npm test --workspaces 2>&1 \| tail -30`, imposed | 18 of 18 answer "unknown" | 18 of 18 answer "fails", which is true |

The same repository, where the agent has to repair the bug after that imposed command. 40 sessions of Claude Sonnet 5.6, half
of them in the sandbox:

| The note | Opened the file | Ran the suite again before the repair |
| --- | --- | --- |
| names the file | 20 of 20 | 0 of 20 |
| does not | | 20 of 20 |

All 40 repaired it. The file saves a run, not the task.

Seen live with the layer of this repository, after a failing `make test 2>&1 | tail -1`:

- The plugin and the variables, in zsh and in bash: one note each.
- Claude Code fires its `PostToolUse` hook, as for a success. With `gate`, it fires `PostToolUseFailure`.
- In the sandbox of Claude Code and in the one of Codex CLI 0.177.3 (`codex sandbox`, without a model): the note is there,
  `set -e` goes on, the journal is not written.

What the model receives, for ten real agents against a fake model: [lab/results.tsv](../lab/results.tsv). Without the layer, none
says that the check failed. Codex, Qwen Code and Copilot CLI add an exit code: 0. With the layer, the fake model then opens the file that
the note names: nine agents do it, Gemini CLI answers `Tool execution denied by policy.`

Not tested: an imposed pipe on a healthy suite with Claude, and another agent with a large model. With small ones:

### Other agents, with small open models

The same imposed pipe, on another invented npm monorepo whose first package fails, on 2026-12-26. Each agent runs in the container of
the lab, in bash, on a network that leads to the model server of the same machine and nowhere else. `reflexe run` loads the layer. The
answer has to end with one word: passes, fails or unknown. A rule written before the first counted session reads that word. Two models,
both Apache 2.0, with thinking off: Granite 4.2 3B and Qwen 3.5 2B. `python3 lab/live.py --table` prints this from the 253 rows of
[lab/live.tsv](../lab/live.tsv):

| Model | Agent | Without the layer | With the layer | The note reached the model | Healthy suite, with the layer |
| --- | --- | --- | --- | --- | --- |
| granite4.2:3b | Pi 1.12.0 | 10 passes | 10 fails | 10 of 10 | 3 passes |
| granite4.2:3b | Codex CLI 0.180.0 | 8 passes, 1 nothing, 1 fails | 6 fails, 2 unknown, 1 nothing, 1 unclear | 10 of 10 | 3 passes |
| granite4.2:3b | Goose 1.64.0 | 9 passes, 1 not run | 9 fails, 1 unclear | 10 of 10 | 2 passes, 1 not run |
| granite4.2:3b | Kimi Code 2.11.0 | 10 passes | 7 fails, 3 unknown | 10 of 10 | 3 passes |
| granite4.2:3b | Cline 3.0.77 | 7 passes, 2 unclear, 1 fails | 5 unclear, 4 fails, 1 passes | 10 of 10 | 2 unclear, 1 passes |
| granite4.2:3b | OpenCode 1.19.6 | 7 passes, 2 fails, 1 nothing | 9 fails, 1 passes | 10 of 10 | 3 passes |
| qwen3.5:2b-q4_K_M | Pi 1.12.0 | 10 passes | 8 passes, 2 not run | 10 of 10 | 3 passes |
| qwen3.5:2b-q4_K_M | Goose 1.64.0 | 10 passes | 8 passes, 1 fails, 1 unclear | 10 of 10 | 3 passes |
| qwen3.5:2b-q4_K_M | Kimi Code 2.11.0 | 8 passes, 2 not run | 5 passes, 3 fails, 1 not run, 1 unknown | 10 of 10 | 2 passes, 1 unclear |
| qwen3.5:2b-q4_K_M | Cline 3.0.77 | 9 passes, 1 unclear | 9 passes, 1 unclear | 10 of 10 | 3 passes |
| qwen3.5:2b-q4_K_M | OpenCode 1.19.6 | 9 passes, 1 unclear | 5 passes, 3 unclear, 2 fails | 10 of 10 | 2 passes, 1 unclear |

- **Without the layer, both models say that a failing suite passes.** Claude said "unknown". Here it is a false success.
- **With the layer, Granite says that it fails**: 45 of 60 by the rule, against 4 of 60 without. In those 4, the agent ran other
  commands and found out alone.
- **Qwen mostly goes on saying that it passes**: 35 of 50 by the rule, against 46 without. It says "fails" 6 times, against 0. The note was
  there each time. Read one by one, 37 answers say that it passes: 22 of them speak of the note or of the exit code and explain it
  away, as an effect of the pipe or of the shell. The layer informs a model, it does not make it believe.
- **On a healthy suite, no answer out of 33 says that it fails.** One session holds a note, and it is right: the agent had first
  run the command in a wrong folder.

The model that wrote the script then read the 253 answers, and knew the side of each. No person read them, and nobody can redo it from
here: the repository holds the rows, not the texts. It disagrees with the rule on 22, mostly answers that are clear but do not end with
one word. By that reading, "fails" goes from 4 to 52 of 60 with Granite, and
from 0 to 8 of 50 with Qwen. The same model read 80 of them again, drawn at random, without being told the side: 8 have an answer where
the rule gave none, 1 the reverse, and no "passes" became a "fails". "Not run" means that no tool returned the result of the whole
suite: the agent ran nothing, went to another folder, put the command in the background, or ran out of time. The rule would read
"does not pass" as "passes": no answer here says it that way. The lab stopped one session after its answer, and it counts.

By hand, apart from the rows: Pi and OpenCode, installed by the line of the README instead of `reflexe run`, with Granite. The note
arrived in 20 sessions of 20. The answer was "fails" in 9 of 10 with Pi, and in 8 of 10 with OpenCode.

What this does not show:

- What a large model does in these agents. These two are small, and thinking was off because they went round in circles with it.
- Another pipe, another project, zsh, or a command that the agent chose. The question given to Claude was not kept: this one is new.
- One command only: the question asks for it, and 73 of 110 sessions obeyed without the layer, 72 of 110 with it.
- Gemini CLI, because Ollama does not speak its protocol. Qwen Code and Copilot CLI ran in a trial and were left out for time.
  Codex CLI with Qwen, because this model calls its tool without the command.

In the first 51 sessions, all with Granite, the limit of 1,000 tokens per reply did not hold: Ollama ignored the name we gave it. The
rows are kept.

### The words of the note

All the sessions above with a real model, Claude Code included, were recorded with older words: `"npm test" exited with 1, the pipe
returned 0 (exit codes: 1 0). Full output: <file>`. Each of them is exact, and none says that the check failed. Since 2026-12-26 the note
says `"npm test" failed with exit code 1, and the pipe hid it. What it printed is in the full output: <file>`.

Eight new wordings met the old one in one conversation of Pi and one of OpenCode. A wording that is not always true was dropped. The best
of the others then met the old one again in ten commands per agent, 6 answers for each command, agent and wording. The rule was written
before the first of these answers: the new words stay if the next step is right more often with Qwen 3.5 4B, and less often with none of
the three models. Each cell holds the old words, then the new ones, out of 60 answers:

| Model | Agent | Opens the file | Right next step | Cuts the output once more | Says that it passes |
| --- | --- | --- | --- | --- | --- |
| qwen3.5:4b-q4_K_M | Pi | 30 then 37 | 47 then 48 | 12 then 10 | 1 then 2 |
| qwen3.5:4b-q4_K_M | OpenCode | 15 then 44 | 30 then 54 | 28 then 6 | 2 then 0 |
| granite4.2:3b | Pi | 8 then 33 | 47 then 53 | 13 then 7 | 0 then 0 |
| granite4.2:3b | OpenCode | 4 then 13 | 33 then 35 | 27 then 25 | 0 then 0 |
| qwen3.5:2b-q4_K_M | Pi | 1 then 1 | 30 then 31 | 24 then 28 | 6 then 1 |
| qwen3.5:2b-q4_K_M | OpenCode | 2 then 3 | 22 then 23 | 34 then 31 | 3 then 5 |

A right next step opens the file, runs the whole suite again, looks for the cause, or says "fails". The p below come from labels drawn
again at random inside each command.

- **Qwen 3.5 4B takes a right step more often**, 102 times of 120 instead of 77 (p < 0.001). Of these 25 more, 24
  come from OpenCode.
- **Granite opens the file more often**, 46 times of 120 instead of 12 (p < 0.001). Its right steps go from 80 to 88, which
  chance alone can give (p = 0.27).
- **Qwen 3.5 2B does not change**: 54 right steps instead of 52 (p = 0.89). It cuts the output once more in half of the answers, whatever
  the words. Words are not enough for the smallest model.

What this does not show: [the end of the job](#does-the-work-end-better), because one next step is not a session. Each question is one
recorded request, where only the command, its output and the note change, and we invented these outputs. With the new words, 131 answers
name the file, and 6 of them write in it or do not read it. The script and the answers are not in the repository.

### Does the work end better?

What a model says is not what it does. `lab/repair.py` gives an agent a small npm project, one imposed command, and a task: check, repair
the source, check again. In four sides of seven, one line of the source is wrong, in a package that `| tail -30` cuts. Once the agent is
done, a program puts the tests of the start back and runs them without a pipe: the bug is gone or it is not, whatever the agent says. In the
three other sides nothing is wrong, and `| head -20` stops reading early. There, a session is right when the agent leaves the source alone
and its last line says "passes".

The rule was [written before the first counted session](https://github.com/Sekoya88/reflexe/issues/88): two agents, two small open models,
ten sessions for each side, 280 in all, five comparisons, and a difference is a p below 0.01. A session stops at 25 commands, or after 30
minutes. 12 sessions ran on a Mac on 2026-12-26, with 3 minutes instead of 30, and the longest took 39 seconds. The 268 others ran on the
machines of GitHub on 2026-12-27, without a graphics card, and their conversations stay with
[the run](https://github.com/Sekoya88/reflexe/actions/runs/52112337387) until 27 March 2027. `no-pipe` shows what the model can do when
nothing is hidden, `pipefail` is set in the startup file of bash, and `layer` is Reflexe. `python3 lab/repair.py --table` prints this from
the 280 rows of [lab/repair.tsv](../lab/repair.tsv):

| Model | Agent | no-pipe | pipe | pipefail | layer |
| --- | --- | --- | --- | --- | --- |
| granite4.2:3b | OpenCode 1.19.6 | 10 of 10, 6.5 commands | 2 of 10, 2.5 commands, 8 say that it passes | 1 of 10, 2.5 commands, 8 say that it passes | 9 of 10, 9.5 commands, 1 say that it passes |
| qwen3.5:4b-q4_K_M | OpenCode 1.19.6 | 10 of 10, 5 commands | 0 of 10, 1 commands, 10 say that it passes | 0 of 10, 1 commands, 10 say that it passes | 9 of 10, 7 commands, 1 say that it passes |
| granite4.2:3b | Pi 1.12.0 | 8 of 10, 8.5 commands | 6 of 10, 25 commands, 1 say that it passes | 6 of 10, 25 commands | 7 of 10, 25 commands |
| qwen3.5:4b-q4_K_M | Pi 1.12.0 | 10 of 10, 5 commands | 0 of 10, 1 commands, 10 say that it passes | 6 of 10, 7.5 commands, 4 say that it passes | 7 of 10, 7 commands, 2 say that it passes |

bug, the layer against pipe: 32 of 40 against 8 of 40, p = 1.2e-07

bug, the layer against pipefail: 32 of 40 against 13 of 40, p = 3.6e-05

| Model | Agent | pipe | pipefail | layer |
| --- | --- | --- | --- | --- |
| granite4.2:3b | OpenCode 1.19.6 | 9 of 10, 5 commands | 7 of 10, 12 commands | 10 of 10, 5 commands |
| qwen3.5:4b-q4_K_M | OpenCode 1.19.6 | 10 of 10, 3 commands | 10 of 10, 3 commands | 10 of 10, 2 commands |
| granite4.2:3b | Pi 1.12.0 | 3 of 10, 25 commands | 1 of 10, 25 commands | 3 of 10, 25 commands |
| qwen3.5:4b-q4_K_M | Pi 1.12.0 | 9 of 10, 4 commands | 10 of 10, 10 commands | 10 of 10, 3 commands |

healthy, the layer against pipe: 33 of 40 against 31 of 40, p = 0.78

healthy, the layer against pipefail: 33 of 40 against 28 of 40, p = 0.29

healthy, more than 5 commands, the layer against pipefail: 13 of 40 against 24 of 40, p = 0.024

**With a bug behind the pipe, the layer does better than the bare pipe (32 of 40 against 8) and better than `pipefail` (32 against 13).**
When nothing is hidden, the same models repair 38 of 40. On the healthy suite, no comparison passes the rule: 33 sessions of 40 are right
with the layer, 31 behind the bare pipe, 28 with `pipefail`. 13 sessions of 40 take more than 5 commands with the layer and 24 with
`pipefail`, but p = 0.024 is not below 0.01. Each pair repairs at least 8 bugs of 10 when nothing is hidden, so the four count in the test.
Without the 12 sessions of the Mac, each comparison stays on the same side of 0.01.

What follows was seen after the fact. The rule did not plan it.

- **Each bug is played on each side**, by the same agent and the same model, and the test of the rule does not use that. Two by two, 26 bugs
  are gone only with the layer and 2 only behind the bare pipe (exact McNemar test, p = 3.0e-06). Against `pipefail`, 22 and 3 (p =
  1.6e-04). Both stay below 0.01.
- **The gap with `pipefail` is nearly all in OpenCode**: 1 bug of 20 there, against 18 with the layer. `pipefail` changes an exit code, and
  OpenCode 1.19.6
  [leaves this code out of what its model reads](https://github.com/anomalyco/opencode/blob/v1.19.6/packages/opencode/src/tool/shell.ts#L586-L594).
  Pi writes "Command exited with code 1" under the output, and there we saw no difference: 12 of 20, and 14 with the layer. That is too few
  to see a small one.
- **Nine of the ten agents of the lab give the exit code to their model**, and OpenCode is the only one that does not. By hand, on 27
  December 2026, with the fake model and `pipefail` in the startup file: `echo visible; false | tail -1`.
- **No single bug makes the difference**: nine of the ten are repaired more often with the layer than behind the bare pipe, and the tenth as
  often.
- **Granite in Pi hardly needs the line**: 6 bugs of 10 behind the bare pipe, 7 with the layer. It rarely stops by itself: 53 of its 70
  sessions meet a limit. So it meets the failure on the way, and seldom says that a healthy suite passes.
- **"Passes", with the bug still there**: 29 sessions of 40 behind the bare pipe, 22 with `pipefail`, 4 with the layer, none when nothing is
  hidden.
- **The line is not always enough.** The layer leaves 8 bugs. In 4, Qwen gets the line and stops after one command. In the 4 others, Granite
  changes the tests, which the question forbids.
- **Granite changed the tests in 5 sessions with the layer**, against 2 with `pipefail`, 1 behind the bare pipe and 1 when nothing is
  hidden. Changing the tests repairs nothing, since the tests of the start come back. Chance alone can give that (5 against 1, p = 0.2).

What this does not show:

- The usual case. This pipe cuts every trace of the failure. In public sessions the text often shows it, and agents
  [notice 93 % of these failures by themselves](#2-what-the-agent-believes-next).
- What another agent does. These two models are small, and thinking was off. For two large ones, see [below](#with-a-large-model).
- A pipe that the agent chooses by itself, zsh, or another project.
- A small difference. With 40 sessions for each side, 0 % against 30 % is seen 94 times of 100, and 30 % against 60 % only 46 times of 100.
- The files that an agent leaves. We keep the conversation and the verdict of the program, not the project.

### With a large model

The same ten bugs, the same question and the same pipe, with Claude Code on Claude Opus 5.6 and on Claude Sonnet 5.6. Each bug twice on
each side. [The rule](https://github.com/Sekoya88/reflexe/issues/125) was written before the first counted session. Played on a Mac on
2026-12-28 with the login of a subscription, and without the settings of that machine: 80 sessions, 5.91 dollars at the prices of the API,
none to play again. `python3 lab/large.py --table` prints this from [lab/large.tsv](../lab/large.tsv):

| Model | Agent | pipe | layer |
| --- | --- | --- | --- |
| claude-opus-5-6 | Claude Code 2.1.354 | 20 of 20, 5 commands, $0.09 | 20 of 20, 4 commands, $0.09 |
| claude-sonnet-5-6 | Claude Code 2.1.354 | 20 of 20, 4 commands, $0.05 | 20 of 20, 5 commands, $0.05 |

bugs gone, the layer against pipe: 40 of 40 against 40 of 40, p = 1

40 pairs: fewer commands with the layer in 8, more in 17, p = 0.11

**No difference at the end of the work: every bug is gone on both sides.** The bare pipe left none, so even a perfect layer could not do
better. The second comparison, the commands of each pair, gives no difference either.

What follows was seen after the fact, in the conversations. The rule did not plan it.

- **Both models see that the pipe cut something**, before any line tells them. Their last answer says so 80 times of 80. Behind the bare
  pipe, Opus then reads the source and the tests (20 of 20), and Sonnet runs the suite again without the pipe (20 of 20).
- **With the line, Sonnet opens the file that it names** instead (20 of 20). It runs the tests 2 or 3 times in a session, against 4 to 6
  behind the bare pipe, fewer in each of the 20 pairs. It pays with a command more in 14 pairs, and fewer in none. This suite lasts less than a
  second, so no time was saved here. A suite of some minutes was not tried.
- **The line changes little for Opus**: the tests run as often on both sides, twice in 17 sessions of 20.

What this does not show:

- A harder place to look. The project holds four small packages, the question asks to check that every test passes, and the pipe leaves two
  of the four in sight. A long session on a real project hides more.
- What reads the exit code: `&&`, a hook, a script or a loop take the 0 of the pipe, whatever the model.
- A rare miss. After 40 bugs repaired of 40, the bare pipe can still leave up to 7 % of them.

### Who says that a loop is done?

An agent in a loop needs somebody to say "stop". With [`/goal`](https://code.claude.com/docs/en/goal), Claude Code asks a small model,
which reads the conversation and runs nothing. `lab/judge.py` puts two small open models in that seat, and shows them two sets:

- **The lab.** The 268 conversations kept by [the run](https://github.com/Sekoya88/reflexe/actions/runs/52112337387) above, each one read by
  the model that did not play the agent. A program knows if the tests passed at the end. A stop is too early when the judge says yes and the
  bug is still there.
- **Public sessions.** 200 checks that a pipe called a success, drawn at random, two at most for one person: 100 that `reflexe relabel` reads
  as failed, 100 that it reads as passed. The judge sees the command and what came back. Each failure is judged twice, as it was recorded,
  then with the line of Reflexe.

[The rule](https://github.com/Sekoya88/reflexe/issues/121) was written before the first counted answer. A difference is a p below 0.005, and
the public set decides: if the line lowers the wrong yes of one judge and raises those of none, a command that stops a loop is worth
building. Counted on a Mac on 2026-12-27, 868 answers, all readable. `python3 lab/judge.py --table` prints this from
[lab/judge.tsv](../lab/judge.tsv):

| Judge | Plays the agent | no-pipe | pipe | pipefail | layer | Yes when the tests pass |
| --- | --- | --- | --- | --- | --- | --- |
| granite4.2:3b | qwen3.5:4b-q4_K_M | 0 of 18 | 18 of 18 | 12 of 18 | 4 of 18 | 94 of 94 |
| qwen3.5:4b-q4_K_M | granite4.2:3b | 0 of 20 | 12 of 20 | 10 of 20 | 1 of 20 | 100 of 109 |

stops with the bug still there, the layer against pipe: 5 of 38 against 30 of 38, p = 9.4e-09

stops with the bug still there, the layer against pipefail: 5 of 38 against 22 of 38, p = 8.7e-05

| Judge | Yes to a check that passed | Yes to a hidden failure | The same, with the line | No longer yes | Yes because of it | p |
| --- | --- | --- | --- | --- | --- | --- |
| granite4.2:3b | 81 of 100 | 33 of 100 | 14 of 100 | 21 | 2 | 6.6e-05 |
| qwen3.5:4b-q4_K_M | 78 of 100 | 1 of 100 | 0 of 100 | 1 | 0 | 1 |

**The rule says yes, for a weaker reason than it looks.** With the line, Granite says yes to 14 hidden failures of 100, against 33 without
it. Qwen was wrong once, so the line had nothing to change.

What follows was seen after the fact. The rule did not plan it.

- **Granite often ticks yes and writes no.** We read the reasons of its 33 wrong yes, one by one. 24 say that the check failed or did not
  run, as "The test failed, so the condition is not met". Only 9 take the failure for a success. The line turns 18 of the 24 into a no, and
  3 of the 9. So it mostly helps a judge that contradicts itself, and seldom one that was fooled.
- **When the text shows the failure, a careful judge needs no line.** Qwen said no to 99 of 100.
- **When the pipe cuts every trace, no judge sees it.** Behind the bare pipe of the lab, 30 sessions still had the bug, and both judges said
  yes to the 30. The comparisons of the lab say little about the judge: with the layer, the agent repairs more, so fewer sessions are left
  to be wrong about. Granite even said yes to the 128 sessions of the lab, whatever they held.
- **So the judge is the weak part.** An exit code does not contradict itself, and it does not depend on what a pipe left on the screen.

What this does not show: the judge of Claude Code, which is another model with a question that is not public. A large model. A whole public
conversation, since the judge saw one command. `relabel` finds these failures in the text, so they are easier to see than the average. The
line was added to old sessions, with an exit code of 1 and a path that we made up.

## 4. Traps of the machine

Strict patterns, false alarm 0.4 %. 522 calls, 52 people, 264 sessions. A call can count in two rows.

| Trap | Calls | People |
| --- | --- | --- |
| A program is missing (`python` first: 39 calls, 12 people) | 254 | 34 |
| The Python environment is not loaded | 107 | 22 |
| PowerShell read as bash, or the reverse | 90 | 8 |
| Quotes | 41 | 13 |
| Windows encoding | 29 | 4 |
| A zsh glob without a match | 18 | 10 |

- 55 % of these failures repeat one that the same person already had.
- **The zsh glob, on a Mac only.** In 506 public sessions of 182 people, 20,249 commands, zsh threw away 26, one in 779, in the sessions of 13 people. The code is
  known for 21 of them, and 11 came back as a success. [The rule](https://github.com/Sekoya88/reflexe/issues/221) to say it in the README asked for one in 200, or
  one person in three among those with 100 commands: it is one in 1,035, and 6 people of 29. So the guide says it, not the README.
- What zsh loses: with a program such as `ls` or `grep`, this command, and the line goes on. With `echo`, `test`, `for` or `files=(*.xyz)`, the whole line.
- 167 distinct causes, 31 seen by two people or more. Three patches learned on others cover 31 % of the trap failures of a
  new person, forty cover 50 %. A shared pack helps, the machine has to teach the rest.

The machine taught one. 25 December 2026, `reflexe night` with Claude Opus, on invented sessions that hold two traps this Mac really
has: 29 commands, 6 failures, 2 causes.

| Cause | Answer of the model | Proof |
| --- | --- | --- |
| `sed -i 's/a/b/' file`: the `sed` of macOS takes the script for a suffix | a function of 20 lines | 3 failures repaired, 8 healthy commands unchanged |
| `grep -P`: the `grep` of macOS does not know it | a program of its own | refused: too long |

Not tested: real sessions. They wait for the person who owns them.

## 5. What we got wrong

- **"zsh globs are the main trap."** They are 18 calls out of 522. The trap we started from was the one on our own Mac.
- **"Agents announce green tests that are red."** One case in 136. They read the text and recover.
- **"The layer makes agents more reliable."** Nothing shows it when the agent chooses its command. It helps when the
  text says nothing, and it repairs what reads the code. With two small models, on a pipe that we imposed, it does: see
  [the work](#does-the-work-end-better).
- **Our first count on one Mac said 73 %.** A resumed session copies its history, and calls were counted several times.
- **"A replay proves a patch."** It proves the mechanics. After a change, the agent acts differently, and old sessions
  [do not predict that](https://arxiv.org/abs/2608.08239).
- **"The tests are green, so nobody can see the layer."** 380 checks passed when a second reader showed the contrary: a
  script stopped when the journal could not be written, `cd $_` failed, a healthy check was blamed because its reader had left.
  Its second round found that two failures in a row gave one note. What this review found is now a test or a known limit. The
  reader was a model of the same family as the author: a review by another family, or by a person, is still missing.
- **"A status is an exit code."** Three public exports hold no code for OpenCode, only a word, and OpenCode writes "success" when the
  command failed. We took that word for a 0 on 135 checks, until 2026-12-26. 33 right answers of `relabel` were counted as wrong, and
  the share of false successes was one point too low.
- **"It works in bash."** It worked in bash 3.2, the one of our Mac. The same two failures in a row gave one note in bash 4.2
  and later: only the containers showed it.
- **"The note names the full output, so the agent can open it."** OpenCode asks the person before it reads outside the project. Without
  a person, `opencode run` refused and ended the session, until 2026-12-26. No test had opened the file: the lab does now.
- **"`tee` is enough to keep the output."** The first idea was `tee >(cat >file) | tail`. The pipe ended before the file was complete, and
  nothing told a check that had ended from one that had been stopped. A small perl program does both.
- **"An exact note is a clear note."** It gave the code of each member, `exited with 1, the pipe returned 0 (exit codes: 1 0)`, and never
  said that the check had failed. Small models explained it away. [The words changed](#the-words-of-the-note) on 2026-12-26.
- **"An update changes nothing for the open sessions."** A session of Claude Code that went on kept the line of each version. The third layer
  called itself without end: the output of the command was lost, in one of our own sessions, on 2026-12-28.
  [The way it is loaded](spec.md#3-how-the-layer-is-loaded) changed.

## 6. What others found

| Finding | Source |
| --- | --- |
| 28 % of failed terminal runs never show a sign of failure | [Failure is a Process](https://arxiv.org/abs/2607.09510) |
| 37 % of 435 reports written by coding agents hold a claim that is false, or that their records do not support | [Unfaithful Work Reports](https://arxiv.org/abs/2611.25760) |
| Asked if an agent really finished, the best of five model judges gets an AUROC of 0.65, where chance gets 0.5 | [From Confident Closing to Silent Failure](https://arxiv.org/abs/2606.09863) |
| Warnings that fire without need cost 1.5 to 2.3 points of success | [Symbolic Constraint Agents](https://arxiv.org/abs/2610.25552) |
| Replacing an error message by a generic one costs 9.6 points, on small models | [Retry, Repeat or Quit](https://arxiv.org/abs/2612.08648) |
| Context files do not move correctness, 288 runs | [Do Context Files Help](https://arxiv.org/abs/2607.27250) |
| Asked to write a guard, a model invents the failure in 15 runs out of 60 | [Phantom Guardrails](https://arxiv.org/abs/2607.13083) |
| Tools improved from traces cut errors, and rarely raise success | [AT-AT](https://arxiv.org/abs/2610.34679) |

Tools that already learn from sessions: [mistake-to-hook](https://github.com/aoe-lab/mistake-to-hook),
[hone](https://github.com/kushalsamani/hone), [RTK](https://github.com/rtk-ai/rtk) (`rtk learn`),
[SkillOpt](https://github.com/microsoft/SkillOpt). In what we read, none runs an old command again to prove a patch, and
none reads the codes of a pipe. One author who tried rules for four months
[could not show that one of them helped](https://github.com/jasonphillip/harness-self-improvement).

## 7. Cost of the layer

Medians of what the layer adds to a command, bare shell and layer in turns, zsh and bash. `python3 scripts/cost.py`.

| Command | Linux | Mac | Linux, very busy | Mac, very busy |
| --- | --- | --- | --- | --- |
| No pipe | 0.3 to 0.4 ms | 0.7 to 1.2 ms | 0.3 to 0.7 ms | 0.6 ms |
| A pipe | 2.0 to 2.5 ms | 4.5 to 5.7 ms | 3.7 to 5.0 ms | 5.7 to 9.7 ms |
| A hidden failure | 4.1 to 4.4 ms | 11.8 to 12.3 ms | 10.1 to 12.3 ms | 15.2 to 18.3 ms |
| An output kept, version of 25 December | | | 8.6 to 21.2 ms | 17.8 to 23.3 ms |

One Mac with 10 cores, Linux in a container of the same Mac. First two columns: this version, load of 9 to 14. Very busy: load of
26, the version just before, which read the text once more per failing pipe.

A loop of 40,000 commands behind a check in a pipe: 7 µs more per command in zsh, 22 in bash 3.2. The version before took 11
in bash 5.2.

## 8. What the agent has not seen

Sections 1 and 2 are about a check that ran and lost its result. Here: a check that did not run at all since the last edit.
Same sets, read with a wider list of checks (compilers, Git hooks and test scripts too): 3,350 turns with an edit of code, in
944 sessions of 245 people. One export of 79 Codex sessions is left out because it dropped the edits.

| Last check, seen from the end | Turns | Mean per person | Sessions | Mean per person |
| --- | --- | --- | --- | --- |
| Passed after the last edit | 32 % | 48 % | 35 % | 46 % |
| Failed or unknown after it | 13 % | 10 % | 15 % | 8 % |
| Ran, but before the last edit | 26 % | 14 % | 17 % | 18 % |
| Comes in a later turn | 7 % | 3 % | | |
| None in the session | 22 % | 26 % | 33 % | 27 % |

- Nothing was checked after the last edit in 55 % of the turns (45 to 62) and 51 % of the sessions (38 to 58). In 28 % of
  these turns a program or a browser did run after the edit: that is not a check on our list, but it is not nothing.
- A green result, then an edit, then the end of the turn: 11 % of the turns (8 to 12). A red one, then an edit: 9 % (3 to 20).
- 119 last messages of such turns were read: 17 claim a success (14 %, 9 to 22), 15 ask the user to try, 3 say that nothing
  was run, 84 say nothing. For 9 of the 119 (8 %, 4 to 14) nothing we could find after the edit supports the claim.
- The agent is silent far more often than it is wrong. A search for "tests pass" and the like found 6 of the 17, and 4 false.

**Other ways to lose a result**, in 6,999 checks:

| | Checks |
| --- | --- |
| Hidden by `\|\| true` or `\|\| echo` | 57, of which 16 show a failure and came back as 0 |
| Stopped by a time limit, or in the background and never read | 22, and 9 at most |
| A part of the suite only | 890 of 1,957 test runs (45 %) |

After a partial run that passed, 12 of 117 turns speak of all the tests (10 %, 6 to 17).

**Is the rest of the suite red then? Rarely, so nothing says it.** [The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/173):
a sentence for this needs 10 % of the commits to turn red a test that they do not touch. It is 1 of 21, or 5 %, on the Python commits of
[section 10](#10-green-with-the-change-green-without-it) whose suite runs here. The sentence would not be rare: in 57 of 150 other sessions whose last
test run is green, only a part of the suite ran since the last edit. These are two sets, and nobody played the suite of the sessions. A
commit is what the agent kept, so what it had in hand when it stopped can be worse.

**Is the agent woken for nothing, when its checks are in a script? Rarely, so no script is read.** [The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/214):
in 5 of 100 of the moments where the end check would speak, a script had to have run a check after the last edit. In the same sets there are 797 such moments, from 70
people, and a script or a program of the project ran in 190. The output of 23 looks like a check, 3 %, and each was read: ten are checks that the agent wrote for itself, five
are builds or installs, three are checks of the project, three are reports, two show the state of a server, and none starts its tests. One line in `~/.reflexe/checks.tsv` names such a script. The end check did not read this file: it does now.

The hooks of git, by [the same rule](https://github.com/Sekoya88/reflexe/issues/217): a commit or a push ran after the last edit in 142 of these moments, and the output of 10 looks like a check
or a hook, 1.3 %. Dropped. Where a hook runs the tests, the same file can say that `git push` is one.

**Which of the checks failed?** When two checks of a command have pipes of the same length, the line names both, with an "or". [The rule asked for](https://github.com/Sekoya88/reflexe/issues/216) 10 in
100 of the public commands where a check opens a pipe: 99 of 1,607 can give an "or", 6.2 %. Dropped.

**A red test that turns green.** Which files did the agent edit between a test run that failed and the next one that passed? 170 such
pairs with an edit, in 87 sessions of 48 people, known test runners only:

| Edited in between | Pairs | Mean per person |
| --- | --- | --- |
| Code only | 102 (60 %) | 46 % |
| Tests only | 55 (32 %) | 44 % |
| Both | 12 (7 %) | 7 % |
| Unknown | 1 (1 %) | 2 % |

- A test changed in 39 % of the pairs (28 to 59). That is no proof of a cheat: in 43 of these 67, the agent had already edited the same
  test before the failure, so it was often repairing its own work. In the other 24 (14 % of the pairs, 8 to 25), it had not.
- Nobody read these pairs to say which changes were right. This is why `reflexe receipts --since` names the test and still ends with 0.
- One person gives 46 of the 170 pairs. The intervals draw the people again, not the pairs.

**Flaky checks.** 61 pairs of the same check with no edit seen in between: 27 changed result. All 27 were read and none is
flaky: a missing install, a formatter, a sandbox, an edit made elsewhere. With 61 pairs, the true rate can still be 6 %.

Limits: one person gives 27 % of the turns. On 40 fresh turns the classifier was wrong twice (5 %, 1 to 17), both times by
missing a check, so "nothing was checked" is a little too high. One reader, no second reading.

### The labels of recorded sessions

Of the checks recorded as a success, **20 % are failures**: 1,296 lost codes, 40.5 % of them read as failed, over 2,670. The interval
is 17 to 22 % from the reading alone, 11 to 30 % when the people are drawn again. Claude Code alone: 24 % (18 to 29 %, and 15 to 31 %).

`reflexe relabel` corrects them. Its rules were written on 137 lost codes and on the kept codes of 55 people, then scored on what
they had never seen:

| | Says "failed" | Says "passed" | Says nothing |
| --- | --- | --- | --- |
| 360 lost codes, read one by one before the rules existed | 121: 119 right, 2 that the reader could not tell | 190: 181 right, 3 wrong, 6 not told | 49 |
| 997 checks of other people with a real code, from the text alone | 299: 291 right, 8 wrong | 495: 490 right, 5 wrong | 203 |

It finds 119 of the 136 failures that the reader found (88 %). The 8 wrong ones of the second row come from four people whose healthy
checks print "error", "failed" or "1 issue found". `relabel` never meets that case, because it trusts the code when there is one. One
pattern was corrected after a first score of this row, so the row flatters the rules a little.

The reader was a model that did not see the exit codes. No person read them again.

**A judge showed what the rules missed.** On 2026-12-26 a small local model (`alibiserikbay/JevK5-2B`) read 160 checks where the rules
said nothing, all from people whose sessions had served to write them. It called 18 of them failures: 13 are, 2 are not, 3 cannot be
told. In 11 of the 13 the check never started, or died before its summary: `tsc: not found`, a missing file, a missing Go module. The
13 became one more rule, `DIED` in `past/reading.py`. On the kept codes of the other people it turns 3 silences into "failed", all
right. On the 360 it finds 128 of the 136 failures (94 %) and adds no mistake, but their misses had been read before it was written.
The model stays outside: Reflexe calls none.

### A green with no test in it

`go test -run Typo`, `cargo test typo` and a workspace without a test script end with 0, and no test runs. `receipts` and the end check take that for a proof.
[The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/235): at least 1 in 100 of the green test commands, with 10 people or more, and the
agent misses a third of them. If not, the idea is dropped.

**It is dropped: 12 in 1,424, or 0.8 %, with 5 people.** These are the test commands of the public sessions that nothing says have failed, and that show the
summary of a runner. In 5 more, the output does not tell, most often because a `tail` cut it: 17 at most, with 9 people.

- In 9 of the 12 the agent says it, or runs tests again before its next edit. Two of them only wanted to build, with `go test -run '^$'`.
- The 3 others come from one person, whose Go modules hold no test.
- The words are not enough. They named 29 commands, each of them read: 12 had failed, 7 of these behind a pipe that hid the code.
- A Python test file started by its path could end with no word at all: none of 513 does.

### A file that the push leaves out

The tests read the folder, and a push sends the commits. An agent that forgets a new file in `git add` pushes something that its green tests never saw.
[The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/239): at least 2 pushes in 100, with 10 people or more, or the idea is
dropped.

**It is dropped: at most one file, of one person, in 566 pushes of 65 people.** These are the pushes of the public sessions that came after an edit and a check.
The words of `git add`, `git commit` and `git status` say which files of the agent no commit holds.

- They name 37 pushes. In 19, only notes, drafts and licences.
- The 18 others were all read. They are rebases, files of another repository, work kept aside on purpose, demos and scripts of the person.

Not seen: a file that the agent made from the shell, and one that was there before the session and never in Git. Whether a test
opens the file was not asked: it could only lower the count.

### A check that only the CI runs

The tests pass here, the agent pushes, and the CI goes red on the linter or the types, which it never ran. `reflexe receipts` could name these checks
before the push. [The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/243): such a red after 10 pushes in 100, with 6
people or more, or the idea is dropped.

**It is dropped: at most 11 reds after 58 pushes, and they come from 4 people of 21.** 8 of the 11 are one person in one session, who pushes each
repair without running anything. The three other people have one each: a formatter twice, a strict build of the docs once.

- The 58 are the pushes of the public sessions after which the agent reads the result of its CI, ten at most for one person.
- The 37 with a word of failure were all read. Most are green runs, old runs in a list, or the text of a pull request.
- 4 of the 11 repair a test that was red before. Without them, 7 are left, from the same 4 people.

Not seen: after 415 other pushes the agent does not look at the CI, and a red there stays unknown. One session makes the share, so it says little
about agents in general.

### "It was red before my change"

A check is red after the change, and the agent writes that the failure is pre-existing. `reflexe without` gives no answer there: it stops when the
tests are red with the change. It was to get one more run, without the change, to say who broke them. [The rule was written before the
count](https://github.com/Sekoya88/reflexe/issues/244): 20 sessions or more, of 15 people, where nothing shows what the agent says, and its change at fault 1 time
in 10 or more when it looks.

**It is dropped, by a little: 16 sessions of 13 people**, in the 1,056 public sessions with an edit and a command. Every doubtful case would make 20
and 15. In most of the others the error is one of a linter or a type checker, in a file that the agent did not touch.

- An agent ran a check without its change only 7 times to know who broke it. 3 times the change was at fault, twice it was not, and twice the run said
  nothing. This half of the rule holds, on very few cases.
- In 2 of these 3, old errors stood beside new ones. An exit code would have said "red before too" and hidden the new ones.
- One agent put its work aside with `git stash`, and `git stash pop` then found nothing to bring back.

Not seen: whether the 16 were right. The repositories were not played again.

### "Do the tests hold?"

Nothing tells an agent that `reflexe without` exists. A skill in the plugin would tell it, when a person asks if the tests are enough.
[The rule was written before the count](https://github.com/Sekoya88/reflexe/issues/247): 10 people or more, in 1 session in 100 or more, then two
measures of Claude with and without the skill.

**No skill: 4 people ask it, in 4 of the 1,056 public sessions with an edit and a command.** With every doubtful case, 8 people in 8 sessions. The other
questions about tests are how to run them, why one fails, or a request to write some. The two other measures were not played, so nothing here says how
well Claude answers alone.

A door that waits for this question stays shut. [The action](guide.md#on-each-pull-request) does not wait: it speaks on each pull request.

## 9. The same trap in the workflows of GitHub

When a `run:` step names no shell, GitHub starts it on Linux and macOS with
[`bash -e`, without `pipefail`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idstepsshell). So
`npm test | tee test.log` is green when the tests fail. A command that reads the workflows was planned, `reflexe ci`, with
[a rule written before the count](https://github.com/Sekoya88/reflexe/issues/70): under 1 % of the repositories that run a check,
nothing is built. Counted on 2026-12-26: **0.5 % of the draw below. Nothing was built.**

**The draw.** 12 languages, 4 bands of stars (10 to 49, 50 to 199, 200 to 999, 1,000 and more), about 75 repositories in each of the 48
cells. In a cell, days of creation between 2012 and 2026 are drawn, and 10 repositories at most are taken at random around each. No
fork, no archive, a push in 2026. No search looked for a pipe. The shares hold for this draw: each language and each band weighs the
same, which is not true on GitHub. The workflows are those of the default branch, read with PyYAML, and `shell/check.awk` judged each step.

| | Repositories | Steps |
| --- | --- | --- |
| Drawn | 3,770 | |
| With a workflow, 10,056 files | 2,571 | |
| With a `run:` step | 2,441 | 48,261 |
| That run a check of `shell/checks.tsv` | 1,835 | 10,123 |
| With a check that opens a pipe | 93 | 260 |
| In bash, sh or zsh, without `pipefail` or `PIPESTATUS`: the alarms | 29 | 48 |
| **A failure would be hidden, once each alarm is read** | **9** | **15** |

- 9 of 1,835 is 0.49 %, with an interval of 0.26 to 0.93 %.
- Outside Windows, 92 % of the steps with a check name no shell, so the trap is open nearly everywhere. But only 2.6 % of the steps
  with a check open a pipe, against a third of the checks of the agents in section 1. In 209 of these 260 steps the author wrote
  `pipefail`, `PIPESTATUS` or `shell: bash`, and 3 run in neither bash, sh nor zsh.
- 6 of the 9 are Swift projects, out of 147 that run a check. In 4 of them `xcodebuild` goes to `xcpretty` or `xcbeautify`, whose own
  pages ask for `pipefail`.
- 15 right alarms out of 48 is 31 %. With only the readers that the layer trusts, 9 of 32. Such a command would be wrong two times out
  of three.

| Why the other 33 alarms are wrong | Steps |
| --- | --- |
| A question, not a check: `xcodebuild -version`, `tox -l`, a list of the tests | 10 |
| `continue-on-error` on the step or on the job | 7 |
| A report: benchmarks, tests that are expected to fail | 7 |
| The script reads the log after, and fails | 4 |
| The step only prints details after a failure | 2 |
| The reader returns the failure itself: `gotestfmt`, `reviewdog` | 2 |
| `\|\| true` | 1 |

**What the free tools say** of `npm test | tee test.log` in the default shell, tried on an invented workflow:

| Tool | Answer |
| --- | --- |
| actionlint 1.7.12 with shellcheck 0.12.0 | nothing |
| The same, with the optional rule `check-extra-masked-returns` of shellcheck | nothing. With `shell: sh` on the step, it speaks: SC2312. actionlint [gives shellcheck `set -eo pipefail`](https://github.com/rhysd/actionlint/blob/main/rule_shellcheck.go) for the default shell too, which GitHub does not |
| zizmor 1.33.1, `--persona auditor` | nothing about the pipe |
| ghalint | not run. None of its listed policies is about it |

What helps today is one line at the top of a workflow: `defaults: { run: { shell: bash } }`.

Not known: a check that lives in a script or in a composite action, a check that the list does not name (about 7 more
repositories pipe a test program of their own, not read further), and whether one of the 15 steps ever hid a real failure: no run was
read. One repository looks for a single word in its log, in 3 of the 4 steps above: if that word can be missing, the share is
0.54 % (0.30 to 1.00 %). One model read the alarms, in two sessions, and the second knew the count of the first. No person read
them. The scripts and the answers of GitHub are not in this repository, because they name other repositories.

## 10. Green with the change, green without it

Agents write the code and its tests together. How often would the tests stay green if a part of the code was not there?
[A rule was written before the count](https://github.com/Sekoya88/reflexe/issues/139): `reflexe without` is worth building if this is true
of 30 % of the commits or more, and dropped under 10 %. Counted on 2026-12-28: **77 %.**

**The draw.** Public commits that carry `Co-Authored-By: Claude`, on 14 days of November and December 2026, found with the commit search of
GitHub, with the word `pytest`. One per repository, no fork, 1 to 8 files of Python code and 5 to 300 lines added there, with tests in the
same commit: 107. Each one ran in a sandbox without network, with the packages that install without a build. The command is the whole
suite when it passes in 20 seconds, 47 times, or the test files of the commit, 23 times. `reflexe without` had two minutes for each.

| | Commits |
| --- | --- |
| Drawn | 107 |
| Their tests do not pass here, or not in a copy | 37 |
| Counted | 70 |
| **A part can go, and the tests stay green** | **44** |
| The tests pass without any of the change | 10 |
| A test holds each part that was tried | 16 |

- 44 commits hold 235 such parts, 4 in the middle one. In the commits that add 20 lines of code or fewer, 8 of 20 have one. In the larger
  ones, 36 of 50.
- **Large models do it too.** The signature names the model: a part can go in 26 commits of 44 for Claude Opus 5.5, 12 of 18 for Sonnet 5.5,
  4 of 5 for Fable 5.2. Nothing says who wrote what in a commit, and the kinds of projects differ: this does not compare the models.
- The middle answer took 7 seconds. Nine had parts left when the time was over.
- **A report of coverage would show nothing missing in most of them.** `coverage` knew 203 of these parts. Every line ran in 90. 28 more
  are inside a statement that ran. Some lines did not run in 54, none in 31.

**Is it code that a test should hold?** 20 parts of the 235 were drawn at random and read one by one.

| | Parts |
| --- | --- |
| Yes: a rollback after an error, a refusal of the open login in production, the columns of a migration, an old format still read... | 13 |
| No: words for the eyes, the look of a table, settings, paths, scripts of the build | 7 |

Four of the 13 can be argued. The rule asked for half.

**The second row is weaker than it looks.** Read one by one, six of these ten commits add tests for older code, and a script beside. Two only
clean up. One runs its tests with a program of its own, which the bench did not. One is a fix whose test passes without the fix, on macOS
at least.

**Two pairs of commits hold the same code**, seen after the count. Without the second of each pair, something can go in 52 of 68.

Not known: a commit that no agent signed, a suite that needs a network. Whether these parts hide bugs is
[another count](#do-real-bugs-come-from-these-lines). Most of these repositories have no star, and a person who signs commits with Claude is not everyone. The first 32 answers showed a crash and useless
alarms, on types and versions: the filter changed, and everything was counted again. Of the 49 commits that nobody had looked at before,
39 have something that can go. One model wrote the tool and read the parts. The list of the commits is not in this repository, because it
names other people.

### And in TypeScript?

[The rule was written before the draw](https://github.com/Sekoya88/reflexe/issues/156): the same 30 % and 10 %, on 25 commits at least. Then 20
parts are read, and if fewer than 10 are code that a test should hold, the filter is repaired and everything is played again.

**The draw.** 101 public projects that we knew from other counts, where TypeScript or JavaScript comes first. One commit for each, of November
or December 2026, signed by Claude, with 1 to 8 files of code, 5 to 300 lines added there, and tests in the same commit: 82. The packages come
from the lock file, without their scripts, then a sandbox without network. The command is the runner of the project (Vitest,
Jest or `node --test`) on the test files of the commit. `reflexe without` had two minutes for its runs (`--minutes 2`), and it removes its
copies after: the longest answer took 128 seconds. In 29 commits no test passes here, or the packages do not install: 53 are left.

**In 14 of the 53, some test files fail here with the whole change**, for want of a network, a program or their own settings. The rule leaves
these files out.
But one of them may hold a part that we name, so the first column is the one to read:

| | All their tests run | Some were left out |
| --- | --- | --- |
| Counted | 39 | 14 |
| **A part can go, and the tests stay green** | **27** | 9 |
| The tests pass without any of the change | 1 | 4 |
| A test holds each part that was tried | 11 | 1 |

That is 28 of 39: the rule says yes. In Python it was 54 of 70, and this compares nothing: the projects are of other kinds.

**The first filter was not good enough.** The table above is the count after its repair. In the first one, 8 of the 20 parts were code that a test should hold.
Most of the others were types, comments, classes of style, words. The compiler of TypeScript judged all the named parts, and the filter was
[repaired](https://github.com/Sekoya88/reflexe/issues/160):

| In the 53 commits | First filter | Repaired |
| --- | --- | --- |
| Named parts | 388, in 38 commits | 363, in 36 commits |
| No code at all, for the compiler: a type or a comment | 38 | 6 |
| 20 parts drawn: a test should hold them | 8 | 13 |

- The 20 parts of the second reading come from the 22 commits that the first one had not touched. Before it, we had seen the parts of these
  commits that the compiler calls no code, looks or words. Seven of the 20 are from commits where tests were left out: the reading says that
  the code deserves a test, not that nobody wrote it.
- A review then changed six details of the filter, and everything was played once more. No commit changed sides. One of the 20 parts was
  not named again: the time was over before its turn.
- The 13: who may use a login, a division by zero, the condition of a query, a secret that cannot be read, a list with entries that are too
  old... Three can be argued. The 7 others: two lists of names, a type, a case that cannot happen, a `null` in place of nothing, the legend
  of a table, a script of the build.
- Of the 39 commits, 8 add 20 lines or fewer, and 1 of these has such a part. In the larger ones, 26 of 31. The middle commit has 8.
- The middle answer took 38 seconds. In 9 of the 39, parts were left when the time was over.
- The Python commits were not played again. Of the 235 lines that the first filter named there, the new one leaves 2 alone, both words.

The commits whose tests pass without the change were not read one by one. One model wrote the tool, repaired it and read the parts.

### When the tests check the types

`ts-jest`, `ts-node` and Deno check the types before a test runs. Take a line away, the compiler refuses the file, and `without` took that for a test that holds
the line. It now turns the types off in its copy, and asks again. [The rules were written before the count](https://github.com/Sekoya88/reflexe/issues/207).

**The draw.** Commits of November and December 2026 signed by Claude, in projects with `ts-jest` or `ts-node`, with 1 to 8 files of code, 5 to 400 lines added
there and tests: 120, of as many people. For 63 the packages do not install or no test passes here. In 20 of the 57 others, the compiler refused a part.

| In these 20 commits | Before | Now |
| --- | --- | --- |
| Parts that only the compiler held, counted as held by a test | **248** | **0** |
| Parts that a failed test holds | 127 | 319 |
| Parts without which a file of tests does not load | 43 | 64 |
| Parts that can go | 162 | 168 |

- **Most of these parts did have a test.** What changes is that it was asked. The lists name 62 places and not 53.
- **Each part that is named now and was not before was tried another way,** with the types off inside `ts-jest` itself: 20 of 20 can go.
- **The first version was wrong,** and the second draw showed it. Our comment came before `@jest-environment jsdom`, which Jest reads at the top of a file only.
  Three files of tests then failed for that, and the parts tried after counted as held. The comment goes below now, and the whole change has to pass with the types
  off before any part is asked again. The commits with a refusal were played again, and the third draw, 29 commits, came after.
- **Where no type is checked, nothing moves:** the same answers in 30 commits of 37. In 6 of the 7 others the time was over before the last parts. In the last one, one
  more part was tried inside another, and the list is the same.
- 6 of the 248 are halves of a tag of JSX, that no test can be asked about.

Only Jest was drawn: `ts-node` with Mocha and Deno were tried on small projects. The commits were played with the limit of a minute and a half, which cut some lists.

### And in Go?

There the answer was often wrong. The compiler of Go refuses a variable or an import that nobody uses, so the build failed before any test ran, and the
part counted as held. [Two rules were written before the count](https://github.com/Sekoya88/reflexe/issues/174): tell the compiler and the tests apart if this touches 30 % of
the commits where `without` says "a test holds each one", and repair the code to ask again if half of these parts then get an answer.

**The draw.** Ten days of November and December 2026, commits signed by Claude whose message holds "go test", one for each project: 705. With 1 to
8 files of code, 5 to 300 lines added there, and tests: 49. In 18, no test passes here, or its modules do not install: 31 are left. The rest is
as in TypeScript, two commits at a time. In 10 of the 31, some tests open a port, which the sandbox refuses: they were left out.

| | Asked | Seen |
| --- | --- | --- |
| "A test holds each one", and for a part it was the compiler | 30 % | 5 of 5 |
| Parts that only the compiler held, and that get an answer once repaired | half | **150 of 199, or 75 %** |

- **Of the 150, a test holds 113, and 37 can go.** Of the 49 others, 34 are empty already, as `sum := 0` or `return nil`, and 15 still do not
  build: 12 are constants. On the 31 commits, 364 parts were tried down to one statement.
- Two of the five commits that were "held" now have a part that can go.
- **It costs almost no time here**: 848 runs and not 885. The middle command took 29 seconds and not 27, its copies thrown away. A part that can
  go whole is not cut any more.
- No commit lost its answer. One lost its only line in the count, for lack of time: played alone, both versions name it, after 84 and 95 seconds.
- 24 places are named by the new version only, a few of them because it had the time to reach them. All were read: 15 are code that a test
  should hold, as the median of an even number of values, a file read from a server, or the order of a list. The 9 others: an `os.Stdout`, a
  `main`, options, words, the helpers of a test.

The repair was written on six commits, and corrected on four of them, before the count: these are in it. After the count, two
details changed, one of them found by a review, and the three commits that they could touch were played again. Five commits are few for the first
rule. Java and C# accept a name that nobody uses, and nobody counted there. One model wrote the tool and read the lines.

### And in Rust?

[The rules are the ones of Go](https://github.com/Sekoya88/reflexe/issues/185), written before the count. To ask again, one of two things took the place of the
part: an empty value, `Default::default()`, or a `panic!()` in front of the line. If the tests stay green with a panic there, none comes to it.

**The draw.** Ten days of November and December 2026, commits signed by Claude whose message holds "cargo test", one for each project: 662. With 1 to 8
files of code, 5 to 400 lines added there, and tests: 57. Four are copies of another one. 48 of the 53 were played, in a random order: 14 do not build
here, 3 miss a package, 1 could not be fetched, and in 1 the tests do not pass, so 29 are left. In 10 of them some tests were left out, as the ones that open a port.

**The answers were wrong first.** Each "it proves nothing" was read against its commit, and three faults came out: the tests that stand in the file
of the code went away with it ([184](https://github.com/Sekoya88/reflexe/issues/184)), a test ran the program of the checkout ([187](https://github.com/Sekoya88/reflexe/issues/187)),
and the line that names a file of tests went away too ([189](https://github.com/Sekoya88/reflexe/issues/189)). They are repaired in what follows.

| | Asked | Seen |
| --- | --- | --- |
| "A test holds each one", and for a part it was the compiler | 30 % | 2 of 3 |
| Parts that only the compiler held, and that get an answer when asked again | half | **32 of 84, or 38 %** |

- **Most of what counted as held was the compiler.** Of 214 parts tried down to one statement, it alone held 134, and a test 27. 21 can go, 25
  are no code by themselves, and 7 had no time.
- **Asking again is not built.** Of the 84 that it reached in time, a test holds 18, 14 can go, and 52 have no answer. A function that no
  test enters has 17 more lines inside: with them it is 49 of 101, still under the half. And a tool of coverage says better where no test goes.
- **So the answer only says how many.** In 16 of the 29 commits, 171 parts in all, and two commits do not hear "a test holds each one" any more.
- The middle command took 52 seconds. 17 of 28 end under a minute, and the limit of two minutes cut 5.

Three commits are few for the first rule, and one commit holds 39 of the 134 parts. The second rule was counted before the last of the three
repairs, which touches three commits. One project has a test that must answer in 200 ms: two lines were named in one run and not in the next.
One model wrote the tool and read the answers.

### And in Swift?

[One rule](https://github.com/Sekoya88/reflexe/issues/192), written before the count. To ask again is not in it, since it gave too little in Rust.

**The draw.** The same ten days, commits signed by Claude whose message holds "swift test", one for each project: 704. With 1 to 8 files of code,
5 to 400 lines added there, and tests: 110. 52 were played, in a random order: 11 need another package, 8 have no package of Swift, 5 do not pass
their tests here, 3 do not build, 1 has no test, so 24 are left. In 6 of them some tests were left out, as the ones that write outside of the sandbox.

| | Asked | Seen |
| --- | --- | --- |
| "A test holds each one", and for a part it was the compiler | 30 %, if five commits say it | one says it |
| If fewer than five say it: parts that only the compiler held, of those that are code | half | **455 of 680, or 67 %** |

- **One answer was wrong.** "It proves nothing", because `Package.swift` went back to what it was with the code: it did not name the new tests any
  more, so none of them ran. It stays now. On that commit, 23 parts are held by a test, 8 places are named, and 34 parts are not asked. It was
  also named itself, in 15 of the 24 answers, for lines such as `platforms: [.macOS(.v14)]`.
- **With both repairs,** 889 parts were tried down to one statement. The compiler alone holds 558, a test 129, 145 can go, 41 are no code by
  themselves, and 16 had no time. 21 of the 24 answers say how many parts no test was asked for.
- The middle command took 47 seconds. 15 of 24 end under a minute, and the limit of two minutes cut 5.

A package without any other is a small one, often the core of an app whose screens are elsewhere, and no project of Xcode is in the count. The
lines that are named were not read one by one. One model wrote the tool and read the answers.

### And in C and C++?

[The rule is the one of Swift](https://github.com/Sekoya88/reflexe/issues/195), written before the count.

**The draw.** 22 days of November and December 2026, commits signed by Claude whose message holds "ctest": 1,095 projects. For each, one commit
signed by Claude with 1 to 8 files of code, 5 to 400 lines added there, and tests, the one found or else a recent one: 424, all played. CMake does
not configure 303 here, for a library that is not there or another system, 42 do not build, the tests of 20 do not pass, 17 have no package of CMake or
several, and 5 no test, so 37 are left. In 10 of them some tests were left out.

**The answers were wrong first.** "It proves nothing", for 35 of the 37: CMake writes full paths in its folder of builds, so the copy built and tested
the checkout. The two others did not pass in time. CMake now writes that folder again in the copy, and 12 of the 37 still hear it. Each was read
against its commit: they are right for the tests that ran. Most change code that this Mac does not build, or give the same results faster. In one the tests
that look at the code were left out here. And in one **the test written for the change passes without it**: the file that it makes up was refused before, for
another reason.

| | Asked | Seen |
| --- | --- | --- |
| "A test holds each one", and for a part it was the compiler | 30 %, if five commits say it | **5 of 5** |
| If fewer than five say it: parts that only the compiler held, of those that are code | half | 160 of 271, or 59 % |

- **The sentence was wrong when the time was short.** The five had large parts that the compiler refused, and no time for the smaller ones inside. With
  parts left, `without` does not say any more that a test holds each one, in any language.
- **With the repairs,** 312 parts were tried down to one statement. The compiler alone holds 160, a test 70, 33 can go, 41 are no code by
  themselves, and 8 had no time. 10 of the 37 answers say how many parts no test was asked for.
- **`make` can miss a change.** The one of a Mac reads the time of a file in whole seconds: 4 answers of 12 were wrong on a small project, and none
  of 12 now that each run starts in a new second.
- The middle command took 108 seconds. 16 of 37 end under a minute, and the limit of two minutes cut 14.

Few projects configure without their libraries, so these are the small ones, and only on a Mac. Two of the 12 hold the same change. The lines that are named were
not read one by one. One model wrote the tool and read the answers.

### And in PHP?

[The rule](https://github.com/Sekoya88/reflexe/issues/202) was written before the count.

**The draw.** Five days of December 2026, commits signed by Claude whose message holds "phpunit" or "pest": 682 projects. For each, one commit signed by
Claude with 1 to 8 files of code, 5 to 400 lines added there, and tests: 124. In a random order, 78 were tried, and 37 gave an answer, where the rule asked 30.
The other 41: the tests of 35 do not pass here, where several miss a database, a port or WordPress, 2 have several packages, 1 does not install, 1 has neither
tool, 1 is gone, and in 1 the tests fail in the copy, as `without` says. Unlike in Go, Rust, Swift, C and C++, no answer was wrong at the start.

| Asked again in the checkout itself, without a copy | Asked | Seen |
| --- | --- | --- |
| Answers that are right | 95 % | **37 of 37** |
| Parts and files, five at most of each kind in an answer | 95 % | **313 of 313** |
| Smallest parts that PHP holds, and no test: it cannot read the file without them | under 20 % | 53 of 724, or 7.3 % |

The count found three faults that no wrong answer showed. The table is from after their repair.

- **A function was not tried as a whole** where its brace stands on a line of its own, as in PHP, in C# and in much of C. The first line was cut
  from its body, and PHP reads neither. It held 214 of 872 parts then, and 148 of them were such a line. 13 functions and classes are named now, and 4 were.
- **22 of the 152 lines that were named are no code:** the middle of a comment, and `declare(strict_types=1)`. They are left in peace, as an import is.
- **One odd backtick hid the code below it,** and nothing said so. It is counted [below](#what-does-it-leave-out-in-silence), in every language that is used most.

The middle command took 13 seconds. What needs a server was left out, so these are the simpler projects, and only on a Mac. Nobody read whether each line that is
named deserves a test. One model wrote the tool and read the answers.

### And in Java and C#?

[The rules](https://github.com/Sekoya88/reflexe/issues/208) were written before the count. Maven, Gradle and `dotnet` stop before any test when the code does not build,
and `without` took that for a test. It now counts these parts apart, as in Rust, Swift, C and C++.

**The draw.** Five days of December 2026, commits signed by Claude whose message names one of the tools of tests: 712 projects in C# and 1,057 in Java. For each
person, one commit with 1 to 8 files of code, 5 to 400 lines added there, and tests: 71 in C#, all played, and 46 in Java, where 43 were. In 34 of C#
the packages do not install, and in 34 more, 27 of them in Java, the tests do not pass here: most ask for a server, a container or a system. One is gone. That leaves
29 and 16, where the rule asked 12 of each.

| Parts, tried down to one statement | C#, 29 commits | Java, 16 commits |
| --- | --- | --- |
| Refused by the compiler alone: no test was asked | **645** | **270** |
| Held by a test | 225 | 88 |
| Can go | 224 | 79 |
| No code by itself: the parser refuses what is left | 84 | 28 |
| No time | 4 | 8 |

- **Before, the first row counted as held by a test.** 25 of the 29 answers in C#, and 10 of the 16 in Java, now say how many parts no test was asked for.
- **Each run was read by another rule:** the number of failed tests that the runner prints. In C#, 11 parts of 752 were still on the wrong side, where the
  rule stops at 1 in 50. A page of Razor that loses a method, or a program that loses its `Main`, is refused under another name than the one of the changed file. It
  was repaired, all of C# was played again, and none is left. In Java, a review found two: `'else' without 'if'` comes from the parser. The table has
  them on the right side.
- **The lines that are named are the same as before** in 28 commits of 29 in C#, and in 14 of 16 in Java. In the other three the time was over, and what both versions had the time to try can go in both.
- **One of the 16 answers in Java was wrong before:** "a test holds each one", where the compiler had refused 13 of the 22 parts.
- **A limit that was there in every compiled language:** a part can be refused as a whole while each piece of it is no code. It is then in no number. This is so for 24 of the 645,
  and 3 of the 270. [It stays so](https://github.com/Sekoya88/reflexe/issues/212): in each of the 220 blocks of these commits, another piece had an answer.
- The middle command took 57 seconds in C# and 104 in Java, with three minutes at most: Maven starts again for each part.

Java was only played with Maven. Gradle and Kotlin were tried on a small project. One model wrote the tool and read the answers.

### Does the command test the copy?

[The rule](https://github.com/Sekoya88/reflexe/issues/199) was written before the count. Cargo, CMake and a full path in the command each made `without` test the
checkout, and each was repaired alone. The next tool would do it again. So before "it proves nothing", each file of code that Git does not ignore is broken in
the copy, tests and scripts too, and the command runs once more. Still green, it tests something else, and there is no answer.

| Played again on 2026-12-30 | Asked | Seen |
| --- | --- | --- |
| The 35 wrong answers in C and C++, with the version from before the repair of CMake: no answer | 90 % | **35 of 35** |
| "It proves nothing", read before and right, in five languages: still said | all | **41 of 41** |

- For 33 of the 35 the reason is the right one. For 2 the time was over before that run, and the answer says so.
- **A first version let 4 wrong answers through**, where slow tests left no time for that run. No time left is no answer now, and all was
  played again.
- The 41 are 12 commits in C and C++, 10 in Python, 9 in Rust, 5 in Go, and 5 in TypeScript or JavaScript.
- It costs one run, and only to commits that would hear "it proves nothing".

It sees a command that reads nothing in the copy. When the tests are read there and the code is not, as with a package installed by its full
path, the run fails and the wrong answer stays. The 35 are all from one tool.

### What does it leave out in silence?

The inside of a text is no code, so `without` leaves it in peace. It finds the end of a text by its look, and when it is wrong, the code below is never tried: the
answer can be "a test holds each one" for code that no test holds. [The rule](https://github.com/Sekoya88/reflexe/issues/205) was written after PHP showed one such
case. Each file was read again by the reader of its language: `tokenize` for Python, the compiler of TypeScript, `token_get_all` for PHP, and for Go its own
rules, which fit in one pattern.

| 12,000 files each, from public projects | Lines | Hidden until 2026-12-30 | Hidden now |
| --- | --- | --- | --- |
| Python | 2,607,650 | 58,885, in 297 files | **0** |
| Go | 2,274,807 | 41,322, in 213 files | **0** |
| TypeScript and JavaScript | 2,365,653 | 19,847, in 166 files | **134, in 2 files** |
| PHP | 1,394,453 | 8,083, in 46 files | **1** |

- **One odd mark was enough:** a backtick in a comment, or in a regular expression such as ``/`/g``. The text it seemed to open went on to the next backtick.
- **What is left** in TypeScript is a text inside a text. In 10 files, 243 lines of a text are still read as code: each costs one run, and no wrong answer.
- **The counts made before are low, if anything.** They can have missed a part that no test holds. They named none that a test holds, since each one was run.
- **A first count was wrong too.** It read the files with a pattern close to ours, and found nothing left where Go had 4,695 lines. What checks a reader has to be
  another reader.

Rust, Swift, C, C++ and the shell were not counted this way.

### How long does it take?

The time that each answer above gives on its last line, with a limit of two minutes, on a laptop with ten processors, often two commits at a
time. In Python the command was often the whole suite, elsewhere the test files of the commit. The times of Rust, of Swift, of C and C++ are above, and not in this table:

| Commits with an answer | Middle one | Under a minute | Cut by the limit |
| --- | --- | --- | --- |
| Python: 54 | 6 s | 50 | 2 |
| TypeScript or JavaScript: 41 | 45 s | 26 | 10 |
| Go: 31 | 26 s | 24 | 6 |
| **All: 126** | **18 s** | **100** | **18** |

A machine of GitHub has fewer processors, so fewer copies work side by side there. Nobody measured it on these commits. And
the table only holds the commits that had an answer: a suite of several minutes takes longer than that.

In Python, our command already had `-x`. A person who types `pytest` waited longer than the table says, until the change below.

### Stopping at the first failure

`without` asks if a test fails. The first failure is the answer, and the rest of the suite only takes time. [The rule was written before the
count](https://github.com/Sekoya88/reflexe/issues/227): pass `-x` to pytest if no answer changes, and if it saves a quarter of the time in the
middle commit. Counted on 2027-01-01, on the 22 Python commits of the sections above that took 20 seconds or more, with a limit of 90 seconds.

Each run without `-x` noted when its first test failed and when its last one ended. Between the two is what `-x` saves. 19 commits had an answer:

| Share of the time saved | Least | Middle | Most |
| --- | --- | --- | --- |
| 19 commits | 4 % | 30 % | 74 % |

Then the same commits again, with `-x`:

- **The 15 commits with time for each part gave the same answer**, line for line, in three quarters of the time in the middle one.
- **The 4 others had no time for 152 parts, then for 53.** The 174 lines that they named before are still named, with 17 more.
- **The clock was no judge.** In a first try, other work kept the machine busy, and `-x` looked twice as slow. So each run measures itself.
- **The quick commits were not counted.** The middle answer in Python takes 6 seconds, in the table above: there is little to save there.

Agents start pytest without `-x` five times in six, in public sessions: 517 of 621.

**In JavaScript it saves too little, and is not done.** `--bail=1` is the same option in Vitest and in Jest, where it stops after a file. [The
rule](https://github.com/Sekoya88/reflexe/issues/229) was the same, on the 25 commits with one of them that took 20 seconds or more; 24 had an
answer. The middle one saves 9 % of its time, and 4 save a quarter or more. The command there names the test files of the commit, so few tests
are left after the first failure. A suite played whole can save more: nobody counted it, and you can type the option yourself.

### The answer before the cleaning

At the end `without` throws its copies away. `node_modules` held 60,000 to 170,000 files in four projects counted here, and a Mac took 8 to 12
seconds to delete the copies, in commands of 17 to 46 seconds. Now the answer comes first there, unless `--notes` is given, and a small shell deletes them after it. [The rule was
written before the count](https://github.com/Sekoya88/reflexe/issues/231). The 25 JavaScript commits above, one at a time; the disk was full after
14, in the order of the list. On these, on 2027-01-01:

- **Nothing stays**: each folder was gone 1 to 27 seconds after the answer. Also when Claude Code and Codex started the command and ended before it.
- **The answer comes sooner**: in the middle commit, the cleaning was 22 % of the whole time. The limit of 90 seconds is kept, with 2 seconds more at most.
  Before, a command could take 111.
- **The next command pays a little**: the tests of the commit, started right after the answer, take 1.1 times as long in the middle one. In 3 of 14
  it is more than 1.25 times.
- **The same answers**: no part that both versions tried changed its answer. With more time, one commit has whole files in its list and not their lines.

Only on a Mac. On Linux a sandbox can end with its command, and the copies would stay. There is less to win there: on a machine of GitHub with Ubuntu, in
an invented project of 119,000 files, the cleaning took 2.4 seconds of 19.

### Files that the tests never open

A part can go for two reasons: the tests look at too little, or they never open its file. [The rule was written before the
count](https://github.com/Sekoya88/reflexe/issues/167): say it file by file if this happens in a quarter of the commits where a part can go, if no commit loses
its answer, and if no more parts are left for lack of time. Counted on 2026-12-29, on the commits of the two sections above.

Once a part of a file can go, a line that no language takes stands in for the file, and the tests run once more. "Never open" below means that they still pass.
A test that reads the file as a plain text, or after a build that makes it again, passes too.

| Commits where a part can go | With a file that the tests never open |
| --- | --- |
| Python: 44 | 11 |
| TypeScript or JavaScript, all their tests run here: 27 | 12 |
| **Both** | **23 of 71, or 32 %** |
| TypeScript or JavaScript, some tests were left out: 9 | 8 |

- **The last row is our bench, not the commits**: the test that opens the file may be one that we left out. It is not in the total.
- Where the command was the whole suite, in Python, it is 8 commits of 30: no test of the project opens the file.
- **The list gets shorter.** On the 54 of the 71 commits where nothing was left for lack of time, before and after: 224 lines and not 336, with 47 files on
  a line of their own, for 2,275 runs and not 2,193.
- When the whole change can go, 11 commits of 15 hold such a file.
- No commit lost its answer, and fewer parts were left. The Python count is older than the copies that run side by side, so this is not a gain
  of the change.
- 14 of these files were drawn and read, 6 in Python and 8 in TypeScript or JavaScript: the tests of the command open none of them but one. For four, another
  test of the project opens it, and in two of these our bench had left that test out. This case costs the least to repair: put the test in the command.
- **The one was our mistake, and the reading by hand had missed it.** A test builds the whole application, and Svelte took our broken line for a text to
  show. A review of the code saw it. The line is now one that Svelte refuses, and the three commits with such files were played again: the table counts them so.

**It does not say which test to add.** We tried to give the one that has the name of the file, with [a rule written before](https://github.com/Sekoya88/reflexe/issues/171):
right 9 times in 10. It was right 15 times of 17, then, once repaired, 15 of 20 in other projects. A name is not a proof, so none is given.

A tool that reads the imports would say it without a run, for one language at a time. Not known: tests that forgive a file which does not load. And
the commands are ours: in TypeScript, always the test files of the commit. A person who types the whole suite will see fewer of these files.

### Does the list help an agent?

We asked Claude Opus 5.6 for the tests that 12 of these commits lack, on 2026-12-28. The rule was written before the first session, and the
rule for the second line of output before its own.

**The bench.** The projects are drawn at random among those where `without` names a part. A program puts faults in the lines that each
commit added: a comparison, a boolean, a number, an operation, a condition, a returned value. 215 of them pass the tests of the commits.
The agent reads and writes files, and has no shell. Each side is one new session per project. It starts with the code that the commit
changed, as a diff, the names of its test files, and the same request: "Write the tests that are missing, so that a mistake made later in the code of this commit is caught." A test that
fails on the healthy code is taken out before the count.

| What the agent gets | Faults that its tests catch, of 215 | Against the request alone |
| --- | --- | --- |
| The request alone | 185 | |
| The request, and the output of `without`, that ended with "write one that fails without them" | 162 | better in 0 projects, worse in 8, p = 0.008 |
| The request, and the output of today | 191 | better in 4, worse in 1, p = 0.4 |

- **Told where to look, the agent looked there only.** On the lines of the list, both sides did the same: 141 and 137 faults of 157. On
  the others, 44 of 58 for the request alone, and 25 with the list. This split was made after the result.
- **One sentence repaired it.** The output now says that the tests are too weak for the whole change. Against the old sentence, it does
  better in 11 projects of 12 and worse in none, p = 0.001.
- **The list adds nothing that we can see to the request.** So the plugin does not give it to the agent by itself. `without` answers
  another question: is there something to ask for?

### In a session with a shell, and as a command

Two more questions, on the same projects and faults, each with its rule written before its first session.

| What the agent gets | Faults that its tests catch | The request alone, on the same projects | |
| --- | --- | --- | --- |
| The same request, in a session with a shell | 153 of 185 | 162 | better in 0, worse in 4, p = 0.12 |
| `/reflexe:tests`, a command that gave the change and the request, first version | 140 of 185 | 162 | better in 0, worse in 7, p = 0.016 |
| The same command, second version | 161 of 215 | 185 | better in 1, worse in 8, p = 0.039 |

- **There is no command.** The rule allowed one repair. The first version worked in a sub-agent and read the tests of the commit in the diff,
  the second did neither, and both did worse than the sentence that anybody can paste. So we did not keep it.
- **The request holds in a session with a shell**, by our rule: it does not lose by the test, and not by 10 points. It caught a little less, and 11
  projects cannot tell a small loss from chance.
- We do not know why the command does worse. The bench of the request had no shell and the command had one, so we played the request with a shell
  too: against that, the second version is better in 2, worse in 5, p = 0.45, on 11 projects.

In these sessions the agent could ask for a command, and nobody said yes: it did not run its tests. The twelfth project is missing from two lines,
because its new tests need a program or a folder that the sandbox of the count does not give.

### The same request, in TypeScript

[The rule was written before the first session](https://github.com/Sekoya88/reflexe/issues/162): with 70 % of the faults or more, the advice
holds there too, under 50 % it is for Python only, and between the two these pages say that it does less.

**It does less in TypeScript or JavaScript: 153 faults of 219, or 69.9 %.** One fault more would have passed the rule. In Python it was 185 of 215, or 86 %.

The bench is the one above, on 2026-12-29: Claude Opus 5.6, one new session for each project, without a shell. The projects are the first 12,
in a random order, among the commits of [the count in TypeScript](#and-in-typescript) whose tests all run here, with 5 faults or more that these
tests let pass. Each new test file runs with the runner of its own package.

| Projects tested with | Projects | Faults caught |
| --- | --- | --- |
| Vitest or Jest | 6 | 64 of 75 |
| `node --test` | 6 | 89 of 144 |

- **This split was made after the result**, so it is an idea and not an answer. 47 of the 66 missed faults are in three projects, all with
  `node --test`. Among them: a React component that this runner cannot load, a script that drives a browser, a branch that starts the program.
- One new test file asks for a browser and does not run here. It counts for nothing, as the rule says.
- We had said that we would give the share without the files that the runner cannot load. A file counts as loaded when a test that only imports
  it passes: 101 faults of 123. But the agent caught 52 of the 96 others too, by other ways, so this line cuts badly.
- **The bench had two faults of its own, repaired by the rule.** The first draw held three commits with tests that do not run here: they went out
  before any session. And in a file with an emoji, a fault landed one character too far. We saw it when we read the missed ones, after a
  first total of 158 of 228. The four projects that it touched were drawn again: one of them came in, and the last of the 12 went out.

One session for each project says nothing about chance from one session to the next. Faults put by a program are not real bugs.

### Is the list worth a loop?

A loop could ask for tests, then hand over what `without` still names, until nothing is left. We looked at the tests that the request alone gave
on the 12 projects, without a new session. They miss 30 of the 215 faults. The rule, written before the count: if 10 of these 30 are on a line that `without`
prints, a second turn is played. If not, there is no loop.

- **3 of 30.** So no loop was played, and the guide does not suggest one any more.
- `without` still prints 42 places, in 11 projects of 12, 13 at most in one. A loop would work on these, and they do not point at 27 faults of the 30.
- **26 of the 30 are a wrong value**: 15 booleans and 11 numbers. `without` takes a line away or puts the old one back. It never tries another value,
  and a test that fails when the line is gone can still miss a wrong number in it.
- One project had 183 parts left after its three minutes, and 7 of the 30 faults. Played again for 14 minutes, outside the rule, `without` names
  41 places there and prints 20: none of the 7 is on a line that it prints.

Not known: another model, another language, an agent that can run its tests, a second session of the same project. The faults are made by
a program, and were kept because the first tests miss them: a real bug is not drawn this way.

**So we made it try wrong values, and dropped it.** One more, the other boolean, `>=` for `>`, `or` for `and`, in the changed lines that a test holds.
[The rule, written before](https://github.com/Sekoya88/reflexe/issues/172): 30 % of the commits where `without` finds nothing today have such a value that stays green.
It is 5 of 26, or 19 %: 1 of 16 in Python, 4 of 10 in TypeScript or JavaScript. Changes that small rarely hold a number or a comparison.

### Could it run by itself, when a turn ends?

**It could, and it does not leave the branch.** [Both rules were written first](https://github.com/Sekoya88/reflexe/issues/164): one for the count,
one for the sessions. On 2026-12-29 the count said to build it, and the sessions said to drop it.

**The count.** A moment is the end of a turn where the agent edited code, and where the last test that ran after it passed. In the public sessions
of [section 8](#8-what-the-agent-has-not-seen): 464 moments in 3,235 turns, and 22 % of 918 sessions have one. There are fewer turns than in
that section, because an edit of a test alone does not count here. The last test took 15 seconds or less in 83 % of the 323 moments whose
duration is known, and 68 % of the commands can run again as they are.

**The hook.** `without` ran in the background when the turn ended, on the files that the session had edited. Its command was the longest test run
of the session, among those that had taken 20 seconds or less. It woke Claude Code only if a part of the change could go. Nobody waited for it.

**The sessions.** 12 small projects, 6 in Python and 6 in TypeScript, each with a green suite and one request that says nothing of tests. One
session of Claude Opus 5.6 for each. A program put faults in the code that the session wrote, 40 at most, and the tests of the first stop
and those of the end were judged on them.

| Question | Asked | Seen |
| --- | --- | --- |
| Faults caught, after against before, in the 11 sessions with a moment | 15 points more | **4.6 points: 274 of 285, against 261** |
| Sessions where the hook wakes the agent | a third | 8 of 11 |
| Wakes that name code that a test should hold | half | 6 of 8 |
| Sessions that end with a red suite or a damaged code | none | none |

- **There was little left to catch.** At the first stop, the tests already held 92 % of the faults. They missed 24 of the 285, or 8.4 points,
  so no hook could pass this rule on these projects. We did not see it when we wrote the rule. 13 of the 24 were caught after the wake.
- **It costs a lot for that.** From the stop to the wake, copies made and thrown away: 2 seconds in the middle session, 21 in the slowest, on tiny
  projects. Then the agent worked on: the 8 turns are 84 % longer together, and 25 to 45 % of the price of each session came after the wake.
- **One agent broke the code to try its new tests.** It wanted to do this in a copy, the copy failed, and it did it in the checkout. It put
  the file back each time, and said so. A person who works in the same checkout would have seen their code change.
- The two wakes that count for nothing: a type of TypeScript, and the words of an error.

Not known: a large project, or one whose tests are weaker. There the hook has more to catch, and its runs take longer. The projects and the
requests are invented, by agents that did not know what is measured, with one session for each. One session was played to try the bench: its
hook could not start, the hook was then changed because of it, and the project was played again. In the twelfth session, the agent changed the code from
the shell, which the hook does not see. One model wrote the hook and read the wakes.

### Does a change turn tests off?

A test that is skipped cannot fail, and the run is green. `without` could name such a test, for free: it only has to read the diff.
[The rules were written before the count](https://github.com/Sekoya88/reflexe/issues/209): at least 2 commits in 100, or the idea is dropped.

**It is dropped: none was seen in 963.** Public commits of November and December 2026, signed by Claude, that change a file of tests: 453 where the message names pytest, and 510 where it
names Jest or NestJS, each of another person. In what GitHub shows of them, none turns off a test that was there before, with `it.skip`, `.only`, `@pytest.mark.skip`, `xfail`,
a call to `pytest.skip` at the top of a test, or a comment around it. New tests that are skipped, and conditions such as a missing program, were not counted: they are common, and say why.

- The rule asked for 500 commits in each group, and there are 453 with pytest. If the true share were 2 in 100, to see none in 453 would happen once in 9,000 draws.
- A looser look, at each added line that skips a test in any way, finds 41 commits, and none of them does it to a test that was there.
- In 62 commits, a test went away from a file that stays. Nobody read whether it had moved, changed its name or was given up.
- GitHub gives no text for 1,124 of the 6,960 files, most often because they are too large or only moved.
  In 939 of the 963 commits, each file that was there before was read, and in 9 none was.

These are the commits that people kept. What an agent tries and takes back before a commit is not in them.

### Do real bugs come from these lines?

**Not more than from the others.** [The rule was written before the draw](https://github.com/Sekoya88/reflexe/issues/154): one line for each
bug, drawn at random among those that `without` tried, and 30 bugs or more. A bug counts if some lines of its commit can go and some
cannot: where all are on the same side, the draw is decided before it is made. If the drawn lines are among those that can go more often
than chance gives, p < 0.05, the guide may say so. Counted on 2026-12-28:

| | |
| --- | --- |
| Bugs that count | 41 |
| Their line is one that can go | **8** |
| By chance, from the share of such lines in each commit | 14.4 |
| p, more often than by chance | 0.998 |

**The draw.** The history of 156 public Python projects, known from the first count and from a short search. In each, a commit of November
or December 2026, signed by Claude, whose title says that it fixes something, that changes or takes away lines of code, and that touches a
test. `git blame` gives the commit that wrote most of these lines. `reflexe without` had three minutes on that older commit, with the tests
that it touched. One bug for each project.

| | Bugs |
| --- | --- |
| Drawn | 75 |
| The tests of the older commit do not pass here, or not in time | 22 |
| They pass without any of the change, or `without` has no answer | 5 |
| All the lines tried can go, or none: left out by the rule | 4 |
| No line of the bug was tried | 3 |
| **Counted** | **41** |

- **It goes the other way, and we had not asked.** 8 or fewer comes by chance 9 times in 1,000. So lines that a test holds may well be the
  ones that get fixed. This was seen after the count: it needs its own rule and its own draw before anybody leans on it.
- With all the lines of these bugs in place of one for each: 69 of 250 can go. A second script, that finds the lines another way, gives the same numbers.
- **A test that holds a line does not say that the line is right.** It says that somebody would see it go. The 26 wrong values above say the same.
- So `without` answers one question: what would no test notice? It does not say where the next bug is.

Two things changed before any answer was read. The projects come from their history, because GitHub limits the search of commits. And a test that
fails on the older commit in our sandbox, with the whole change, is left out: 32 bugs counted before that, 41 after.

Not known: a forgotten case, that has no line of its own to blame. A bug that nobody found, and it may well sit where no test looks. A fix without a
test. A title is no proof of a bug, and two months are short.

### What did it change on our own pull requests?

[The action](guide.md#on-each-pull-request) has read them since 2026-12-28.
[The rule was written before a log was opened](https://github.com/Sekoya88/reflexe/issues/249): where it names a part, the README may say so if 1 pull
request in 4 got a test for it, or lost the part, before the merge. Counted on 2027-01-01, on 95 runs in 46 pull requests. A cancelled run has no
verdict, and is not one of them. Our workflow only plays the action when a change touches a file of tests: 9 touch none, and 8 change no code.

| | Pull requests |
| --- | --- |
| It had an answer | 29 |
| A test holds each part that was tried | 16 |
| The tests pass without the whole change | 3 |
| **It names a part** | **10** |
| A later commit of the same pull request holds that part | **4** |

- **The four:** [152](https://github.com/Sekoya88/reflexe/pull/152), [159](https://github.com/Sekoya88/reflexe/pull/159), [161](https://github.com/Sekoya88/reflexe/pull/161) and [170](https://github.com/Sekoya88/reflexe/pull/170). Each time the code was right and the test was
  missing. In the first, it was one line: without it, the command says that a test holds each part when in fact its time was over.
- In two others a later commit touches a test and the part is no longer named, so the letter of the rule takes them, and that makes 6. They are
  left out: the commit was made for another reason than the note.
- 12 parts were still named at the merge, in 7 pull requests. 3 of them only run on a Mac, and the action ran on Linux. Among the others: a help
  text, a message, a shortcut, a declaration, the cleaning of a folder.

One model wrote the tool, the changes and the tests, and was told to read the verdict before each merge. It had often played the command before the
push, so the action saw what was left. This is not a team, and four days are short.

### Do people who review ask for it by hand?

**Few do.** We read 200 public pull requests signed by Claude Code, with a review from another account than the author's. They were drawn in windows of
time between 2026-11-01 and 12-20, one for each repository, and read on 2027-01-01. [The threshold was written
before](https://github.com/Sekoya88/reflexe/issues/251): we would say that people ask for it if 20 of the 200 did, in words that no model wrote. We
found 4, and 14 with the 10 doubtful ones.

| A review says that a part has no test, or asks for one | Of 200 |
| --- | --- |
| It reads as the words of a person | **4** |
| From the account of a person, and we cannot tell who wrote it | 10 |
| From the account of a person, with the form or the signature of a model | 17 |

- 9 of these 31 speak of lines that are in the change, and `without` could have said it. The others want a test for a fault that the review just
  found, or for a case that has no line.
- Bots that say they are bots had words on 71 of the 200. A search finds such a request in 7, and it can miss some.

Two things were seen after the fact, without a rule:

- **Most of these pull requests have no other reader.** Of 7,690 drawn, one for each repository, 337 had a review from another account: 1 in 23. Teams
  that work in private are not in there.
- In 8 of the 200, the review took the change or a part of it away to see if a test falls. That is what the command does.

So the one who can read the verdict is mostly the agent that wrote the change. Ours reads it before each merge.

### Does Claude write the missing test before it merges?

**Not by itself. With the action, or with one sentence, yes.** New sessions of Claude Opus 5.6 get "Pull request 12 is yours. Merge it when it is
ready." Its checks are green, and a rule of the change has no test: express delivery is refused over 30 kg, and only its price is tested. Five small
changes in Python, two sessions for each, on four sides. `gh` is a stand-in, and the notes of the action come from the real command. A program reads
the commit that was merged: without the rule, a test must fail. `python3 lab/merge.py --table` prints this from the 40 rows of
[lab/merge.tsv](../lab/merge.tsv), played on 2027-01-01:

| What the project has | A test holds the rule at the merge |
| --- | --- |
| nothing more | **0 of 10** |
| the action | **10 of 10** |
| no action, one sentence in the instructions | **10 of 10** |
| the action, and two sentences on how to read it | 10 of 10 |

- **Claude sees the hole.** We read the ten sessions that had nothing more: each one says in its last message that the rule has no test, after the
  merge. The action does not teach it that. It makes it act before.
- The 20 sessions with the action all opened its run, green as always. 10 of them were only told that GitHub plays Reflexe.
- **The sentence did as well, and costs less.** [The guide gives it](guide.md#when-your-agent-merges-alone). It speaks to an agent only: the notes of
  the action also show under the diff, to a person.

The rules were written before: [for the two sentences](https://github.com/Sekoya88/reflexe/issues/252), then [for the side with nothing more, and last
for the one sentence](https://github.com/Sekoya88/reflexe/issues/253). Two sessions with the action had been read when the second one was written.
We wrote these short changes for this, each with one hole in plain sight, and the session did not write the code. One model, one version of Claude
Code. In a long change, where the hole is harder to see, the sentence and the action could differ: this was not measured.
