# Specification

What Reflexe does, file by file. Sections 1 to 8 describe the code of this repository: section 2 names the test behind each
promise, section 11 lists what escapes it. Sections 9 and 10 are proposals: nothing of them is built.
Why it is made this way: [RFD 1](rfd/0001-tell-the-agent-what-the-shell-hides.md).

## 1. Words

| Word | Meaning |
| --- | --- |
| Agent | The program that starts shell commands for a model: Claude Code, Codex CLI, OpenCode... |
| Check | A command whose exit code is its result: tests, types, lint, build. Writes such as `git push` are watched too |
| Reader | A command that takes the output of a check through a pipe: `tail`, `grep`, `head`... |
| Hidden failure | A check opens a pipe and fails, and the pipe returns 0 |
| Layer | The files of `shell/`, loaded in the shell before the command of the agent |
| Armed | The command holds a check that opens a pipe, so the layer stays. Otherwise it has removed itself |
| Trap | Something of this machine that breaks a normal command, with a probe that shows it |
| Patch | A few lines of shell that repair a trap |

## 2. Promises

| Promise | Held by |
| --- | --- |
| Same output and same exit code as the bare shell | `test_same_as_native`: 32 commands, layer idle and armed |
| One note per hidden failure | `test_launch_lines`: the 10 ways in which 10 agents start a shell. `test_speaks`: 32 commands, then failures in a row |
| No note on a healthy check | `test_speaks`: 17 more commands, with readers that leave early and pipes hidden in functions |
| A loop pays once and floods nothing | `test_loops`: one reading of the text per size of pipe, 20 notes at most |
| The startup variables are given back before the command runs | `test_launch_lines` |
| The startup files of the person run once, with their own variables | `test_user_files` |
| An agent that is itself a script passes the layer on | `test_an_agent_that_is_a_script` |
| A damaged layer changes neither the output nor the exit code | `test_switches_and_breakage`: six kinds of damage |
| A journal that cannot be written changes nothing, even with `set -e` | `test_journal` |
| The journal never holds the text of a command | `test_journal` |

## 3. How the layer is loaded

An agent starts one shell per command. Three doors lead to the same files.

| Door | Used by | How |
| --- | --- | --- |
| The session file of Claude Code | the plugin | `hooks/session-start` writes one line in `$CLAUDE_ENV_FILE`: load `shell/load`, if it is still there. Claude Code runs this file before each command |
| Two variables | every other agent | `reflexe run -- <agent>` sets `ZDOTDIR` to `shell/zdot` and `BASH_ENV` to `shell/env.bash`, then becomes the agent |
| A prefix | agents with such a setting, as Pi | `. <reflexe>/shell/load` |

With the variables, a loader runs first and does this, in order:

1. It gives `ZDOTDIR` and `BASH_ENV` back: the values of the person, saved in `REFLEXE_USER_ZDOTDIR` and
   `REFLEXE_USER_BASH_ENV`, or nothing. What the command starts never sees the layer.
2. It loads the layer for this shell.
3. It runs the startup file of the person, if there is one.

**Two shells only prepare the next one.** The loader does not load the layer there. It sets the two variables again, for the
shell that will run the command.

- Codex runs `. '<snapshot>'`, then, on a new line, `exec '<shell>' -c '<command>'`. The loader knows this shape.
- An agent can be a bash or zsh script, as `cursor-agent` is. `reflexe run` writes its process number in `REFLEXE_PID`, then
  becomes the agent: the script that has this number is the agent, any later script is not.

`reflexe run` does two more things. It sets `SHLVL` when it is missing, because bash ignores `BASH_ENV` when its input is a
socket, as Node makes it. It adds `bin/` at the end of `PATH` when `reflexe` is not installed, for the canary.

The way each agent starts a command, where it was read and what was tested: [harnesses.tsv](../harnesses.tsv).

## 4. From a command to a note

1. **Pattern.** The layer looks for `|` in the text of the command, apart from `||` and `>|`. None: it removes itself.
   This is what most commands cost.
2. **Stay out.** Some words would show the layer to the command: `set -x`, a `DEBUG` trap and, in bash, `PIPESTATUS`,
   `LINENO`, or a command that starts with `declare`, `local` or `return`. The layer removes itself.
3. **Judge.** `check.awk` splits the text into lists, pipes and members, without running anything. It knows quotes,
   `$( )`, heredocs, comments, and the `eval '<command>'` that some agents add. If no check opens a pipe, the layer removes
   itself.
4. **Read.** A trap of the shell reads the exit code of each pipe, and of each of its members.
5. **Decide.** It goes on only if the first member failed, the last one returned 0, and the pipe returned 0. A first
   member ended by `SIGPIPE` (141) is not a failure: its reader left.
6. **Name.** The shell gives the codes of a pipe, not its text. `check.awk` reads the command again and keeps the pipes with
   that number of members. If one of them does not open with a check, nothing is said: it could be the one that failed.
   If a reader can leave before the end, nothing is said either: a healthy check can fail because of it.
7. **Say.** One line on stderr, one line in the journal. 20 at most for one command.

```
[reflexe] hidden failure: "npm test" exited with 1, the pipe returned 0 (exit codes: 1 0)
```

The text between quotes is the first member, without its redirections, cut at 100 bytes.

Two rows of `shell/checks.tsv` decide on readers. `reader` lists the programs known to read everything (`tail`, `grep`,
`sort`, `wc`, `tee`...): any other name keeps the layer silent. `early` lists the options that make these leave (`grep -q`,
`sed 5q`).

### What differs between the two shells

| | zsh | bash 3.2 and later |
| --- | --- | --- |
| When | `TRAPDEBUG` with `debug_before_cmd` off: after each list | `DEBUG` trap: before each command, plus the end of the shell |
| Codes | `$pipestatus`, read in one statement | `PIPESTATUS` |
| The same codes again: the old pipe, or a new one? | new if the last word of its reader (`$_`) changed | new if the last command that started ends a pipe of the text |
| Inside the `eval '...'` of an agent | the codes are still there | they are lost when it ends. This one `eval` becomes a function for one call, and the trap reads the codes inside |
| A pipe in a function or in a sourced file | seen, recognized by `ZSH_EVAL_CONTEXT`, never announced | the trap does not enter |
| `check \| tail && next` | not seen: the trap runs after the list, when the codes are gone | seen |

## 5. Settings and files

Everything is in `~/.reflexe`, or `$REFLEXE_HOME`. Nothing is written in the settings of an agent or of a shell.

| File | Effect |
| --- | --- |
| `off` | The layer does nothing |
| `gate` | The pipe returns the code of the check (`pipefail`), and the note says `the pipe now returns it`. Only when every pipe of the command opens with a check and is read to the end, and when nothing can hide another pipe: no `$( )`, no function, no sourced file |
| `checks.tsv` | More checks, same format as `shell/checks.tsv`: a kind, a tab, an extended regular expression |
| `active/` | Patches that a person turned on. `.zsh`, `.bash`, or `.sh` for both |
| `journal.tsv` | Time (UTC), shell, kind, exit codes, separated by tabs |

## 6. Traps and patches

A patch is one file. Its first lines say why it exists and how to prove it:

```sh
# why: this machine only has python3, and agents write python
# probe: python -c ''
if ! command -v python >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
  python() { command python3 "$@"; }
fi
```

`reflexe fix <trap>` takes a file of `traps/` and runs its probe in each shell it is made for, without the patch, then with it. It
copies the file to `active/` only if the probe fails, then passes. It refuses to run without a terminal.
To undo, remove the file.

Shipped: `python` (missing), `timeout` (missing on macOS, replaced by 20 lines of Perl that follow the exit codes of
GNU), `zsh-glob` (a glob without a match).

## 7. Commands

| Command | Does | Exit code |
| --- | --- | --- |
| `reflexe run -- <agent>` | Starts the agent with the layer | that of the agent |
| `reflexe audit [--days N]` | Counts the checks of past Claude Code sessions, those in a pipe, their failures, and how many the layer announced | 0 |
| `reflexe doctor` | Tests the layer in each shell, runs the probes, lists the agents found | 0 |
| `reflexe canary` | Fails, with a last line that looks healthy | 1 |
| `reflexe fix <trap>` | Proves a patch and turns it on | 1 if refused |
| `reflexe report` | Counts the journal | 0 |
| `reflexe prove ...` | Replays an old command with and without a fix (section 8) | 0 if proven, 1 if not |

Needs: `sh`, `awk`, and zsh or bash. `audit` and `prove` need Python 3.9 and nothing else. `prove` needs `sandbox-exec` (macOS) or
`bubblewrap` (Linux).

## 8. Proof by replay

`reflexe prove` answers one question: does this fix repair that old failure, on this machine? It never runs anything
outside a sandbox: no network, no file outside the copy, 30 seconds, 100 processes, 1 GB per file. If the sandbox does
not pass its own test, it refuses.

1. Copy the repository, at the commit of then when it is given.
2. Run four times, each in a new copy: before, after, after, before.
3. Both "before" runs must show the recorded exit code, and the recorded output or the same symptom.
4. An output that the sandbox could cause itself (`permission denied`, `could not resolve host`...) proves nothing.
5. What moves between two runs of the same command (a clock, an order, a duration) is learned as noise.

| Verdict | Meaning | Counts as proof |
| --- | --- | --- |
| repaired | failed twice, works twice, and shows a result | for a recorded failure |
| same | equal once the noise is removed | for a recorded success: the fix does no harm |
| broken, changed, unstable | worked before; fails in another way; two runs disagree | never |

A replay proves the mechanics. It does not prove that the agent works better: that is section 10.

## 9. Proposal: keep what the pipe cut

The note says that a check failed, not why. The agent then runs the check again, 11.4 % of the time.

- When a check opens the only pipe of a command, the layer defines a function with the name of the reader (`tail`,
  `head`, `grep`). It copies its input to a file, then hands it to the real program. The command is not rewritten.
- The note ends with `full output: <file>`. A healthy check leaves no file.
- `head` then reads to the end: the check is no longer stopped, and its code can be trusted. This gives a voice to most of the
  23 % of piped checks where the layer is silent today.
- Limits: 5 MB per file, 20 files, in `$TMPDIR` because sandboxes allow it, readable by the person only.
- To settle first: the output holds whatever the check printed. It must never leave the machine nor enter the journal.

## 10. Proposal: the night

A small loop that runs when nobody works. Each step reads files and writes files.

| Step | Reads | Writes | Rule |
| --- | --- | --- | --- |
| Collect | the sessions of the folders that a person listed | failures: program, kind of message, machine | the text is masked before it is stored |
| Group | failures | causes seen in 3 sessions or more | one cause, one message, one program |
| Write | one cause, 5 masked examples | one candidate with its probe, in `candidates/` | a model, with the account of the person. "No patch" is a valid answer |
| Prove | the candidate, the old commands | a verdict per command | `reflexe prove`: 3 repaired, 0 broken |
| Shadow | the new commands of each day | the same replay, never the live shell | the number of firings without harm is shown: 30 bound the harm under 10 %, 300 under 1 % |
| Ask | the proof | nothing | `doctor` names the candidate and never runs it. `fix` shows the file and its proof, then asks the person |
| Watch | the journal | the patch goes back to `candidates/` | the trap came back, or a healthy command broke |

Effect: a coin flip per session decides whether the note and the patches are on, because a note stays in the context. Equal
arms, one metric chosen before, a cap on the number of sessions.

What must not happen: a patch born from the text of a web page or of a foreign repository. Only failures of commands typed by
the agent in listed folders count, from several sessions, and the person sees the examples next to the patch.

## 11. Known limits

**The layer is silent.** The agent sees what it sees today.

| Case | Share, or why |
| --- | --- |
| A reader that can leave before the end (`head`, `grep -q`), or that is not in the list | 23 % of the checks in a pipe |
| `check \| tail && next` in zsh. `gate` covers it | 6.5 % |
| In zsh, the same codes twice in a row with the same last word: `for d in a b; do pytest $d \| tail -5; done` | one note for the whole loop |
| In zsh, `f && check \| tail`, when the last pipe of the function `f` left the same codes | taken for the old pipe |
| `check; echo done`: the code is lost without a pipe | 1 % of all checks |
| `(cd web && npm test) \| tail`, `{ ...; } \| tail`, `for ...; done \| tail` | 1 call in 56,257. The audit does not count them either |
| Two pipes of the same size, one without a check | better silent than wrong |
| A check in `$( )`, in a function, in the background, in `sh -c`, and in bash inside `( )` | out of reach, or too easy to blame the wrong check |
| `set -x`, a `DEBUG` trap, and in bash the words of step 2 | the layer would show |
| bash before 4.2 with `set -e`: the last pipe of a command | these versions exit with 0 after a fatal error when an `EXIT` trap is set, so the layer leaves first |
| bash 4.2 started the way Gemini CLI does | seen in the tests, cause unknown |
| Texts longer than 20,000 characters | not judged |
| `zsh -f`, `bash -p`, `bash --posix`, `bash -ic`, `sh`, `dash` | they read no startup file |
| fish, PowerShell | not written |

**The layer shows.** Only in an armed command.

| Case | What changes |
| --- | --- |
| An error message of bash | it is signed `<reflexe>/shell/bash` instead of `/bin/bash`, and its line number can move or appear |
| `trap`, without arguments | it prints the traps of the layer |
| The last command | the shell waits for it instead of becoming it. An agent that stops the shell alone, and not its group, leaves the command running |
| A long loop | 7 to 22 µs more per command |
| A sandbox that forbids `~/.reflexe` | the note is there, the journal is not written |
