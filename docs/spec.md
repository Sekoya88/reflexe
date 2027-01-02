# Specification

What Reflexe does, file by file. Sections 1 to 10, 12 and 13 describe the code of this repository: section 2 names the test behind each
promise, section 11 lists what escapes it. Only the end of section 10 is a proposal: shadow is not built.

## 1. Words

They are all in [one table](README.md#the-words), the same for every file. "Note" is the word used here for the line that the agent reads.

## 2. Promises

| Promise | Held by |
| --- | --- |
| Same output and same exit code as the bare shell | `test_same_as_native`: 32 commands, layer idle and armed |
| One note per hidden failure | `test_launch_lines`: the 10 ways in which 10 agents start a shell. `test_speaks`: 36 commands, then failures in a row |
| The note names a file with the whole output of the check. A healthy check leaves none | `test_kept`: 13 commands, in the same 10 ways. `test_kept_on_windows` |
| These files are small, few, short-lived and closed to others | `test_kept_limits` |
| No note on a healthy check | `test_speaks`: 17 more commands, with readers that leave early and pipes hidden in functions |
| A loop pays once and floods nothing | `test_loops`: one reading of the text per size of pipe, 20 notes at most |
| The startup variables are given back before the command runs | `test_launch_lines` |
| The startup files of the person run once, with their own variables | `test_user_files` |
| An agent that is itself a script passes the layer on | `test_an_agent_that_is_a_script` |
| Installed in Pi or OpenCode: one note, also with `reflexe run`, and the person keeps their own variables | `test_doors.py`, and the real agents in the lab |
| A damaged layer changes neither the output nor the exit code | `test_switches_and_breakage`: six kinds of damage |
| A journal that cannot be written changes nothing, even with `set -e` | `test_journal` |
| The journal never holds the text of a command | `test_journal` |
| In a trial, a session keeps its half, and the silent half sees the bare shell, `env` included | `test_trial` in `test_layer.py` |

## 3. How the layer is loaded

An agent starts one shell per command. Six doors lead to the same files. The first four reach the
commands of one agent, and nothing else on the machine.

| Door | Used by | How |
| --- | --- | --- |
| The session file of Claude Code | the plugin | `hooks/session-start` writes one line in `$CLAUDE_ENV_FILE`: load `shell/load`, if it is still there. Claude Code runs this file before each command. A second hook, `hooks/stop`, sleeps (section 13) |
| An extension of Pi | `pi install` | `hooks/pi.js` puts one line before each command of its `bash` tool: load `shell/load`, if it is still there |
| A plugin of OpenCode | `opencode plugin` | `hooks/opencode.js` gives the two variables below to each command, not to OpenCode nor to the terminals that a person opens in it |
| The settings of Codex | `reflexe codex` | It prints the two variables below for `[shell_environment_policy.set]` of `~/.codex/config.toml`: Codex gives them to each command. It prints nothing for a file that has this table already |
| Two variables | every other agent | `reflexe run -- <agent>` sets `ZDOTDIR` to `shell/zdot` and `BASH_ENV` to `shell/env.bash`, then becomes the agent |
| A prefix | agents with such a setting | `. <reflexe>/shell/load` |

While the layer watches a command, the next door does nothing: a second layer would wrap the first one. The hook of the plugin also takes
out the lines that older versions left in the session file, because a session can live through several updates.

`package.json` tells Pi and OpenCode which file to load. It has no dependency and nothing to build. The commands that install, update
and remove each door are in the [guide](guide.md#your-agent).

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

`reflexe run` does two more things. It raises `SHLVL` to 2 when it is lower, because a bash of level 1 ignores `BASH_ENV` when
its input is a socket, as Node makes it. It adds `bin/` at the end of `PATH` when `reflexe` is not installed, for the canary.

The way each agent starts a command, where it was read and what was tested: [harnesses.tsv](../harnesses.tsv). There, `live` is a real
model, and `lab` a fake one.

Agents change. `python3 lab/run.py --latest` installs the last version of ten of them, gives each a fake model, and reads what this
model receives. The fake model then opens the file that the note names. The run fails if the note does not reach the model, if an agent
does not open the full output any more, if it does not start, or if no result comes back. It warns if the launch line has another shape
than in [lab/results.tsv](../lab/results.tsv). `--pinned` does the same with the versions of `lab/Dockerfile`. GitHub runs the first once
a week, the second on a pull request that touches the lab, its workflow, the layer, a door or `bin/reflexe`.

For Claude Code, Pi and OpenCode, it also types the install of `harnesses.tsv` in an empty home, starts the agent by its own name,
then with `reflexe run`, and fails on two notes. There GitHub is a copy of this checkout (`lab/github.py`): the network, GitHub itself and
the first download of `@opencode-ai/plugin` by OpenCode are not tested there. By hand, on 26 and 27 December 2026: the three installs from
the real GitHub, and this download. The first session of OpenCode 1.19.6 took 107 to 146 seconds: it waits 60 for a lock that
`opencode plugin` leaves behind, then installs that package. An empty plugin, without `opencode plugin`: 45 to 49.

`lab/repair.py` gives a suite and one command to two agents, on two small open models. In four sides of seven the suite fails, and the
agent has to repair it. In the others nothing is wrong. No graphics card and no account at a model provider are needed: a push on a branch that
starts with `measure/`, or a click in the Actions tab of a fork, plays the sessions on the processors of GitHub. The last job shows the table
and leaves the rows to download. Commit them as `lab/repair.tsv`, and the next run plays only what is left.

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
   If a reader can leave before the end, nothing is said either: a healthy check can fail because of it. A copy of the output
   settles that doubt (section 9).
7. **Say.** One line on stderr, one line in the journal. 20 at most for one command.

```
[reflexe] hidden failure: "npm test" failed with exit code 1, and the pipe hid it. What it printed is in the full output: /tmp/reflexe-1000/4711-1.txt
```

The text between quotes is the first member, without its redirections, cut at 100 bytes. The file is there when the reader
hid something. The codes of the other members are in the journal: in the note, [small models took them for a detail of the
shell](research.md#the-words-of-the-note).

The row `runner` of `shell/checks.tsv` lists what can stand before a check, with its options: `npx -y`, `uv run --frozen`, `pnpm`. Two other rows decide on readers. `reader` lists the programs known to read everything (`tail`, `grep`,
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
| `check \| tail && next` | the trap runs after the list, when the codes are gone. The last reader of a pipe runs in this shell: when section 9 made it a function, it asks the job table how the others ended, and tells | the trap sees it |

## 5. Settings and files

Everything is in `~/.reflexe`, or `$REFLEXE_HOME`. Reflexe writes nothing in the settings of an agent or of a shell. With a one-line
install, the agent itself notes in its settings which plugin to load.

| File | Effect |
| --- | --- |
| `off` | The layer does nothing |
| `gate` | The pipe returns the code of the check (`pipefail`), and the note says `the pipe now returns it`. Only when every pipe of the command opens with a check and is read to the end, when no `grep` or `rg` stands in the middle (they return 1 when they find nothing), and when nothing can hide another pipe: no `$( )`, no function, no sourced file |
| `checks.tsv` | More checks, same format as `shell/checks.tsv`: a kind, a tab, an extended regular expression. The layer, `audit`, `receipts` and the end of a turn read it |
| `active/` | Patches that a person turned on. `.zsh`, `.bash`, or `.sh` for both |
| `end-check` | At the end of a turn, Claude Code hears that it changed code and ran no check after (section 13). Written by `reflexe setup` |
| `trial` | Half of the sessions get no note (section 10). Remove the file to stop |
| `journal.tsv` | Time (UTC), shell, kind, exit codes, separated by tabs. In a trial, two more when the agent gives an id: `note` or `silent`, and the id of the session |
| `folders.txt` | The folders whose sessions the night may read, one full path per line |
| `private-words.txt` | Words that the night masks everywhere, one per line |
| `candidates/` | Patches that wait for a person, each with its `.proof`. Nothing loads this folder |
| `stops/` | One short file per session: a hash of what the check at the end of a turn said last (section 13) |
| `night.tsv` | What the night refused: day, cause, reason |

## 6. Traps and patches

A patch is one file. Its first lines say why it exists and how to prove it:

```sh
# why: this machine only has python3, and agents write python
# probe: python -c ''
if ! command -v python >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
  python() { command python3 "$@"; }
fi
```

`reflexe fix <trap>` takes a file of `candidates/` or of `traps/` and runs its probe in each shell it is made for, without the
patch, then with it. It writes the patch in `active/` only if the probe fails, then passes. It takes a name, never a path, and
refuses to run without a terminal. A file of `candidates/` was written by a model: `fix` first shows it with its proof, and runs
nothing before a `y`. The text that was shown is the one that runs and stays, even if the file changed before the answer.
To undo, remove the file.

Shipped: `python` (missing), `timeout` (missing on macOS, replaced by 20 lines of Perl that follow the exit codes of
GNU), `zsh-glob` (a glob without a match).

## 7. Commands

| Command | Does | Exit code |
| --- | --- | --- |
| `reflexe demo` | Runs an invented suite that fails behind `tail`, without the layer, then with it. It has a home of its own: nothing enters the journal, and `off` does not silence it | 0, 1 if the layer says nothing |
| `reflexe run -- <agent>` | Starts the agent with the layer | that of the agent |
| `reflexe codex` | Prints the settings of Codex that load the layer (section 3), for a person to add | 0, 1 if they are there already or have to be added by hand |
| `reflexe audit [--days N]` | For each agent, counts the checks of its past sessions and those in a pipe, then the piped commands that came back as a success with a failure in their text, and how many of these the layer announced. Those of the sessions without a single note are counted apart: the layer may not have been loaded there. Reads Claude Code, Codex CLI, OpenCode, Pi and Gemini CLI. Then how many commands zsh threw away for a glob without a match, and how many since the patch of this trap is on. Then the trial, if there is one | 0 |
| `reflexe relabel [path ...] [--days N]` | One JSON line for each past command that ran a check: the result that was recorded, the real one, and why (section 12) | 0, 2 if a path is missing |
| `reflexe receipts [folder] [--days N] [--since SECONDS] [--markdown]` | The last run of each check in this checkout, and what changed since (section 13) | 0 if a test ran, every check passed and no file that Git lists changed since, 1 if not, 2 if no repository or no session |
| `reflexe without [--base COMMIT] [--minutes N] [--copies N] [--notes COMMIT] -- <tests>` | Takes each part of the change away, in a copy, and names those without which the tests stay green (section 14) | 0 if the tests fail without the change and without each part that can be tried, 1 if not, 2 if it cannot tell or had no time to try them all |
| `reflexe doctor` | Tests the layer in each shell, runs the probes, lists the agents found and says whether their version was seen. Its canaries do not enter the journal | 0 |
| `reflexe canary` | Fails, with a last line that looks healthy | 1 |
| `reflexe fix <trap>` | Proves a patch and turns it on | 1 if refused |
| `reflexe setup` | Turns on the shipped patches of the traps that this machine has, each one proven as `fix` does, then the check at the end of a turn. In a terminal only | 1 if refused |
| `reflexe night [--dry-run]` | Finds a trap in past sessions, has a patch written, proves it (section 10) | 1 if it cannot start |
| `reflexe report` | Counts the journal | 0 |
| `reflexe prove ...` | Replays an old command with and without a fix (section 8) | 0 if proven, 1 if not |

An agent that was updated may start its shell in another way, and the layer is then silent. So `doctor` asks each agent it
finds for `--version`, all at once, and compares the number, part by part, with the column `evidence` of
[harnesses.tsv](../harnesses.tsv). It says `seen`, `newer than what was seen`, `older than what was seen`, `never seen
running`, or that the version is `unknown`, and asks for the canary each time it is not `seen`. A version that is not listed and sits
between two listed ones counts as older.

Each program runs with an empty temporary home, only `PATH` and `HOME`, no input and no terminal. It has 5 seconds
to end or to print 4096 bytes, the rest is not read, and its process group is killed. If it fails, prints no dotted number or does not
answer, the version is `unknown`, and `doctor` goes on. Whether an agent reaches the network to answer is not checked.

Needs: `sh`, `awk`, and zsh or bash. The full output and the versions need `perl`, which macOS, Debian and Ubuntu have. `audit`,
`relabel`, `receipts`, `without`, `prove` and `night` need Python 3.9 and nothing else. `prove` and `night` also need `sandbox-exec` (macOS) or `bubblewrap` (Linux), and refuse
to run as root. `night` needs `claude`.

## 8. Proof by replay

`reflexe prove` answers one question: does this fix repair that old failure, on this machine? It never runs anything
outside a sandbox: no network, no file outside the copy, 30 seconds, 1 GB per file. You can have 100 processes more than when it
starts on macOS, and 1,000 threads more on Linux: the system counts per user. If the sandbox does not pass its own test, it refuses. It
refuses root too: nothing would limit its processes.

1. Copy the repository, at the commit of then when it is given.
2. Run four times, each in a new copy: before, after, after, before. The automatic maintenance of git is off: what it
   tidies up behind a commit is not what the command did.
3. Both "before" runs must show the recorded exit code, and the recorded output or the same symptom.
4. An output that the sandbox could cause itself (`permission denied`, `could not resolve host`...) proves nothing.
5. What moves between two runs of the same command (a clock, an order, a duration) is learned as noise.

| Verdict | Meaning | Counts as proof |
| --- | --- | --- |
| repaired | failed twice, works twice, and shows a result | for a recorded failure |
| same | equal once the noise is removed | for a recorded success: the fix does no harm |
| broken, changed, unstable | worked before; fails in another way; two runs disagree | never |

A replay proves the mechanics. It does not prove that the agent works better: that is section 10.

## 9. The output that the pipe cut

The note says that a check failed, not why. When the check is read by `tail`, `head` or `grep`, it also names a file: the agent
opens it instead of running the check again.

1. **Choose.** `check.awk` names the readers to replace: the plain second word of a pipe that a check opens, and written
   nowhere else in the command. None if the command defines a function, sources a file or uses the background.
2. **Copy.** `keep.sh` makes a function of each of these words. It starts the real program through perl, which gives it the same
   bytes and writes them in a file too. Same output, same exit code. Arguments that it does not know (`grep -r`, a file name)
   start the real program alone.
3. **Read to the end.** When the reader leaves (`head -5`, `grep -q`), the check keeps its pipe for 30 seconds more. The
   copy gets a name only when the check ended by itself: its code can be trusted, so the layer speaks behind `head` too.
   After 30 seconds the pipe closes, as it does without the layer, and nothing is said.
4. **Name.** The note ends with `What it printed is in the full output: <file>`, unless the reader showed every line. A copy without a
   note is removed before the next command. In Git Bash on
   Windows, `cygpath` turns it into the name that other programs know, `C:/Users/...`. If `cygpath` fails, the name stays as it is.

| | |
| --- | --- |
| Where | `$TMPDIR/reflexe-<uid>/`, because sandboxes allow it. Under OpenCode, `$TMPDIR/opencode/reflexe-<uid>/`, if that first folder is there, belongs to you and is not a link: OpenCode opens no other folder outside the project without a question. Folder 700, files 600 |
| How much | 5 MB per file, and the file says when it stops there. 20 files, one day |
| What | Whatever the check sent into the pipe. Without `2>&1` or `\|&`, what it writes on stderr goes straight to the agent and is not in the file. It never enters the journal and never leaves the machine |

An agent that brings its own `grep`, as Claude Code does, keeps it: the copy is made before it. Outside its sandbox, Claude
Code asks the person before it reads that folder, unless `Read(//**/reflexe-<uid>/**)` is allowed. Gemini CLI refuses to open the file,
also with `--yolo`, and goes on without it. `--include-directories <folder>` allows it, if the folder exists when Gemini CLI starts.

## 10. The night

`reflexe night` finds the traps that nobody listed. A person starts it, or their own scheduler. It reads files and writes files, and
turns nothing on.

| Step | Reads | Writes | Rule |
| --- | --- | --- | --- |
| Collect | the sessions of 30 days, in the folders of `folders.txt` | nothing | no list, no reading |
| Group | the failures whose message is one of a trap: missing program, unknown option, glob without a match | causes | one cause is one program and one message, seen in 3 sessions or more |
| Write | one cause, 5 masked examples at most | one patch with its probe | Claude Code, with the account of the person, no tool and no settings. 5 questions a night, 30 lines at most. "No patch" is an answer, and it is not asked again |
| Refuse | the patch | `night.tsv` | a word that reaches the network, another file or another program, a redirection, a character that a screen can hide |
| Prove | the patch, the old commands | `candidates/<name>.sh` and its `.proof` | section 8: 3 failures repaired, up to 20 healthy commands unchanged, 0 broken |
| Ask | the proof | `active/` | `doctor` names the patch and never runs it. `fix` shows the file and its proof, then asks the person |
| Watch | the sessions since then | nothing | the same trap in 3 new sessions: the night says so, and a person turns the patch off |

What leaves the machine: the examples, to the provider of Claude Code, which has them already. The text of another agent is
counted, never sent. Before that, keys, addresses, mails, long quoted texts, the home folder and the words of `private-words.txt`
are replaced. `reflexe night --dry-run` prints the exact text and sends nothing.

What must not happen: a patch born from the text of a web page or of a foreign repository. The failing commands of listed folders
are the only source, the examples say that they are data, the replay has neither network nor files, and a person decides last. The list of
words is not a barrier: shell can hide any word. The sandbox and the person are.

"Repaired" means that the command works now. Whether its answer is right is for the person who reads the proof.

**Proposal, not built.** Shadow: replay the new commands of each day with the patch, never in the live shell. 30 firings without
harm bound the harm under 10 %, 300 under 1 %.

### The coin flip

Does the note help? Compare sessions that get it with sessions that do not. `touch ~/.reflexe/trial` starts the trial. Without that
file, `shell/trial.sh` is never read.

| | |
| --- | --- |
| Unit | The session, because a note stays in the context. Its sub-agents have the same half |
| Draw | Computed each time from the id that the agent gives to its commands (`CLAUDE_CODE_SESSION_ID`, `OPENCODE_SESSION_ID`, `PI_SESSION_ID`). A resumed or compacted session keeps its id, so its half. `/clear` and a fork start a new session, with a new draw |
| Silent half | The layer works and writes the journal. No note, no file, and `gate` does not change the code |
| The one number | After a failure that a pipe hid: the next command with a check, in the same conversation, holds the same check, and nothing was edited in between. The same check means the same text up to the pipe. No next check counts as "not run again" |
| An edit | An edit tool of the agent that did not fail, `sed -i`, `perl -i`, `cat >`, `apply_patch`, or `git` with `apply`, `checkout`, `restore`, `reset`, `stash`, `merge` or `pull`. Another way to write a file is not seen |
| Size | 430 sessions per half with a hidden failure. Enough to find a fall from 11.4 % to 6 % in 80 % or more of simulated trials: `python3 tests/test_trial.py` prints the share |
| Test | The sessions are shuffled 2,000 times between the halves, with a fixed seed. `p` is the share of the shuffles with a gap as large |

Before 430 sessions per half, `reflexe audit` prints only how many there are: a reader who saw the shares could stop on a good
day. After, it prints the difference, its 95 % interval, `p` and a verdict, on the first 430 of each half. Later ones change
nothing.

An agent without a session id draws nothing and keeps its note, because nobody could read its result: Gemini CLI and those that
`audit` does not read. So does Codex CLI: its code mode can hide an edit inside a script.

Claude Code deletes its sessions after 30 days, and the trial is longer than that: set `cleanupPeriodDays` to 3650 in its
settings before starting. The audit says how many sessions it could not find.

## 11. Known limits

**The layer is silent.** The agent sees what it sees today.

| Case | Share, or why |
| --- | --- |
| A reader that is not in the list, or that can leave before the end and is not copied: `sed 5q`, `command head` | 7 % of the checks in a pipe, 23 % without perl |
| The file behind `grep`, for Claude Code started with `reflexe run` | its own `grep` arrives after the layer. The plugin has it |
| In zsh, when the last reader is not a function of section 9: `check \| sort && next`, the same pipe in a loop, or after a function that left the same codes | the codes are gone before the layer can read them. `gate` covers `&&` |
| `check; echo done`: the code is lost without a pipe | 1 % of all checks |
| A test file behind a flag that takes a value, `node --import tsx a.test.ts`, or started by another path than `./` | 1 call in 56,257. `checks.tsv` can add it |
| `(cd web && npm test) \| tail`, `{ ...; } \| tail`, `for ...; done \| tail` | 1 call in 56,257. The audit does not count them either |
| Two pipes of the same size, one without a check | better silent than wrong. [13 of 136 checks in a pipe](research.md#two-pipes-of-the-same-size) of Claude Opus 5.6 |
| A check in `$( )`, in a function, in the background, in `sh -c`, and in bash inside `( )` | out of reach, or too easy to blame the wrong check |
| `set -x`, a `DEBUG` trap, and in bash the words of step 2 | the layer would show |
| bash before 4.2 with `set -e`: the last pipe of a command | these versions exit with 0 after a fatal error when an `EXIT` trap is set, so the layer leaves first |
| bash 4.2 started the way Gemini CLI does | seen in the tests, cause unknown |
| Texts longer than 20,000 characters | not judged |
| `zsh -f`, `bash -p`, `bash --posix`, `bash -ic`, `sh`, `dash` | they read no startup file |
| fish, PowerShell, also the PowerShell tool of Claude Code | not written |
| The commands that a person types after `!` in Pi | the extension only sees those of the model |
| In a trial, a fork of a session that had notes can draw silent, and the old notes stay in its context | the two halves look a little more alike |
| In a trial, a sandbox that forbids `~/.reflexe` | nothing is written, so the session does not count |

**The layer shows.** Only in an armed command, except for Pi and PowerShell.

| Case | What changes |
| --- | --- |
| An error message of bash | it is signed `<reflexe>/shell/bash` instead of `/bin/bash`, and its line number can move or appear |
| `trap`, without arguments | it prints the traps of the layer |
| A PowerShell command of Claude Code, when another hook keeps a variable in `$CLAUDE_ENV_FILE` | it does not get the variable: our line in this file is not an assignment |
| The last command | the shell waits for it instead of becoming it. An agent that stops the shell alone, and not its group, leaves the command running |
| A long loop | 7 to 22 µs more per command |
| Any command of Pi, armed or not | bash counts the line of the extension: an error says `line 2` instead of `line 1`. An extension that reads commands can see this line |
| `check \| head -5` | the check goes on to its end, 30 seconds at most, instead of dying when `head` leaves |
| `type tail` | it says that `tail` is a function |
| A sandbox that forbids `~/.reflexe` | the note is there, the journal is not written |

## 12. The real result of a recorded check

A session keeps one exit code per command. When the check opened a pipe, or when another command came after it, that code belongs to
something else. Whoever learns from sessions, counts them or trains on them reads a wrong label.

`reflexe relabel` reads the files that the five agents write, wherever they are, and gives each command that ran a check one result:

| In this order | Result | `why` |
| --- | --- | --- |
| The note of the layer | failure | `the layer announced it` |
| The exit code, when nothing but `&&` follows the check, or with `pipefail` | failure or success | `exit code N` |
| What the tools wrote, without what the agent told `echo` to say | failure or success | `its text shows a failure`, `its text shows a success` |
| None of them | unknown | what hid the code |

```json
{"file": "s.jsonl", "agent": "Pi", "session": "a1", "id": "c7", "checks": ["test"], "recorded": "success", "result": "failure", "why": "its text shows a failure"}
```

A line holds no command and no output: join it to the session with `file` and `id`. The files are only read. The text alone can be
wrong: [research.md](research.md#the-labels-of-recorded-sessions) says how often. Several checks in one command have one result, a
failure if one of them failed.

## 13. Receipts

`reflexe receipts` reads the sessions of the last 7 days and the files on disk. It runs no check, stores nothing and sends nothing.

1. **Which checks.** Those that ran in this checkout: the folder of the session, then the `cd` of the command. A worktree, or a
   repository inside this one, answers for itself. Other worktrees are only named. Behind a `cd` with a variable, the folder is
   unknown, and no check counts as passed.
2. **Which run.** The last one of the same kind, text and folder. The text stops at the pipe or the redirection.
3. **Which result.** The first line that fits:

| Result | When |
| --- | --- |
| unknown | The session holds no answer, or the check went on in the background |
| failed | The layer announced it |
| passed, failed | The exit code of the command is the one of the check: only `&&` follows it, no `\|\|` stands before it, no `if`, no loop, no `&`, and no pipe without `pipefail`. A code other than 0 counts only when the rest of the `&&` chain hardly ever fails, as `cd` or `echo`: after `npm test && git push`, the session does not say which one failed |
| failed | The text shows a failure, as for the audit |
| passed | The check went through the only pipe of the command, to a reader that reads to the end, in a session where the layer spoke before. It is loaded there, and it said nothing |
| unknown | Everything else. The reason follows |

4. **What changed since the check started.** When the command did something else before the check, as `sed -i ... && npm test`, the count
   starts when the command ended: only that date is known to come after what it wrote. The files that Git lists, followed or new, with a
   later date, and the followed ones that are gone.
   A commit moves `HEAD` and changes no file: it is shown, and the check still counts.

`--since SECONDS` forgets what ran before this date, and the commands without a date: [the end of a loop](guide.md#end-a-loop).
The last line then names the tests that Git had at this date and whose text is not the same now. A test is known by its path: a folder
`test`, `tests`, `spec`, `specs`, `e2e`, `__tests__` or `__snapshots__`, or a name such as `test_shop.py`, `shop.test.ts`, `shop_test.go`,
`ShopTest.java`, `conftest.py`, or `tests.py` and `tests.rs`, as Django and Rust call them. It is a fact, not a verdict: the exit code stays the same, and a new test is not named.

`--markdown` prints a table to paste in a pull request. It hides keys, long quoted texts and your private words, as the night does. Read it before you paste it.

### The end of a turn

The plugin gives Claude Code a `Stop` hook, `hooks/stop`. It sleeps until a person types `reflexe setup`, which writes `end-check`. Then it
runs `reflexe receipts --stop`, which reads the session that stops and the ones of its sub-agents, from their ends: 16 MB, then more if they
hold no check, 512 MB at most for each.

It speaks when the session changed code and ran no check after. The agent reads one sentence: the last test (the last check, if no test
ran), its result, when, and which files changed. The sentence goes out as Claude Code wants it: a JSON that blocks the stop once, with the
exit code 0.

It is silent:

- when no check was seen in this session, or when any check of a kind that Reflexe knows ran after the change;
- when the last message already says that something was not run, tested or checked, in English or in French;
- when a task still runs in the background, when a hook already made the turn longer, and when it said the same before;
- for a document, a picture, a file that Git ignores or that is in another checkout, and what `git pull`, `switch` or another command that
  moves a branch brought.

It is silent too when it cannot know the order: an edit in the same command as the last check, or in the same command as a `git pull`.

The changed files are those that Claude Code names itself: the file of an edit, and `bashEditDiff` for a shell command. This second field is
in no documentation. If it goes away, the edits made in the shell are not seen, and the hook says less.

When it breaks, it ends with 1, which Claude Code shows to the person and which does not hold the agent.

What `receipts` does not see:

| Limit | What happens |
| --- | --- |
| A file touched without a change, a clock that jumps | The check looks older than it is |
| A check that writes files that Git does not ignore: snapshots, a build folder | It makes itself old |
| A date that does not move: `cp -p`, `tar`, a renamed new file. A file that Git ignores. A submodule | The change is not seen |
| A new file that was never added to Git, deleted after the check | Git no longer lists it, so the change is not seen, even when the file made the check pass |
| Edits made while the check runs | Counted as changes, even if the check read them. Behind a command that wrote first, and in the code mode of Codex CLI, only the end is known: there, they are not seen |
| A check that a person ran in a terminal | Not seen |
| An option that sends the check elsewhere: `make -C ../other test` | Counted here |
| `a && b` that fails | The checks of the chain are all "failed": nothing says which one it was |
| A person or another agent edits at the same time | Their files count too in the table, not at the end of a turn |
| The layer turned off in the middle of a session where it spoke | Its silence is still read as a success |
| Another way to make a test pass: a script of `package.json`, a setting of the test runner, a test inside a code file as in Rust | Not named by `--since` |
| A single test that failed and never ran again | The answer stays "not proven" until it is older than `--days`, or than `--since` |

## 14. Without

`reflexe without -- <tests>` asks one question of each part of a change: does a test fail when it is gone?

1. **The copy.** The whole checkout, with what Git ignores, in a temporary folder that goes away at the end. Where the disk can, the copy
   shares its blocks. On a Mac, when the temporary folder is on the same disk, one call to `clonefile` makes a whole folder, three levels
   down: `cp` needs one for each file. The folders below get a new date, the files keep theirs. A single call for the checkout would be as
   fast, and no other program could write until it ends. Everywhere else, and when the call is refused, `cp` does the work. The path of the
   checkout is replaced in the command, in the environment, and in the virtual environments that Python put inside. Several copies work at
   the same time, one for two processors and four at most: `--copies` asks for fewer, or more on a small machine. Each has a temporary folder
   of its own, the first one has yours. An agent can kill the tool with no signal to hear: a small shell beside it sees that, stops the
   tests and throws the copies away. Each run writes its own number before the tests start: none of them starts unknown.
   On a Mac it does so after a normal end too, and [the answer does not wait](research.md#the-answer-before-the-cleaning).
   On Linux a sandbox can end with its command, and take this shell with it: there, and with `--notes`, the copies go first.
   A test of Rust holds the path of the program that it runs, so each file of Rust that Git knows is new in a copy: Cargo builds the project
   again, and keeps the packages. A folder of builds outside the checkout, by a variable of Cargo or a link, gives way to one
   for each copy.
   Nothing is written in the checkout. The tests are yours, and run with your rights, as when you type them.
2. **The change.** From the commit where the branch left `origin/HEAD`, `origin/main`, `origin/master`, `main` or `master`, the first that
   exists, or from `--base`, to the files on disk. Tests, by [their path](#13-receipts), and files that are not code are left as they are.
   In Rust, so is what follows `#[cfg(test)] mod …` in a file of code, and the line that names a file of tests, as `#[cfg(test)] mod tests;`:
   without it, a file that stands beside the code is not even built. In a new file, these tests can only go with the code: a run that is
   green without the change then proves nothing against them, and each part is asked.
3. **Two runs first.** With the whole change, the tests must pass: if not, nothing can be told, and the answer is 2. Without any of it, they
   must fail: if not, they prove nothing about the change, and the answer is 1. While the second one runs in the first copy, the others
   play the whole change again, side by side. If one of them fails, or takes more than twice the time and two seconds, the tests disturb each
   other, and a single copy does the rest. There are no others when the first run took more than a quarter of the time. And one more is
   made only if all of them, made and thrown away, should take less than a quarter of it.
   Before "it proves nothing" there is a third one, with all the code of the copy broken, the tests and the scripts too. If that is green, the
   command does not test the copy: a build made before, a full path in a setting, or no test at all. Nothing can be told, and the answer is 2,
   as when no time is left for this run.
   When only the tests are read from the copy, and not the code, this run fails and nothing is seen.
4. **The parts.** Each block of lines that Git shows goes back to what it was. If the tests stay green, it is named, and nothing inside it is
   tried. If they fail, it is cut: each changed line goes back to the old line it looks like, then each statement goes away with the deeper
   lines that follow it, or with the block whose brace stands alone below it, then the statements inside. The largest first, until the time is over. The copies are in that time. Where
   the answer waits until they are thrown away, that is in it too, and only estimated, from the time that the first one took: on a machine that
   slows down, the command can end late.
   One test that fails is an answer, so a command that starts pytest itself gets `-x`, in the copies only: as `pytest`, `python -m pytest` or
   `uv run pytest`. Behind another program, as `make test`, or an option, as `uv run --frozen pytest`, every test still runs, unless you
   set `PYTEST_ADDOPTS=-x`.
   [What it saves](research.md#stopping-at-the-first-failure).
5. **The files that no test opens.** Once a part of a file can go, a line that no language takes stands in for the file, for one run. If the
   tests still pass, they do not need what is in it, or they read a build of it: the file gets one line, and no other run is started for it (those
   already going end, and count). When the whole change can go, each file with a part gets this run.

It accuses only on a run that ended with 0. A failure, a run that lasts three times the first one and ten seconds more, or a version that is
not code any more all count as "a test holds it". Nothing is run for a comment, a type, an import, a line for a log, a version, a text that
stands alone, a field of words such as `description: "..."`, the classes of an element, or a new layout: a test has nothing to say about them.
Python is read as a tree. Elsewhere the look of a line decides, and the lines above it: what stands inside an `interface` is a type.

**In Go, a build that fails is not a test.** The compiler refuses a variable or an import that nobody uses, a name that is gone, a function
that lost its `return`. When it is the only one to fail, the part is asked again in the copy, with six builds at most:

- a variable that nobody uses any more gets `_ = total`, or becomes `_`. An import stays as `_ "strings"`;
- a declaration whose names are needed below keeps them, and loses its values: `total := sum(prices)` leaves a `total` of 0. This takes Go 1.18;
- a function without its last `return` gives empty values;
- `sum := 0` or `return nil` is empty already, so there is nothing to ask.

A part that still does not build, as most constants, is counted apart: "No test was asked for 2 parts". If no other part can go, the answer is 2.

**In TypeScript, a type that does not fit is not one.** `ts-jest`, `ts-node` and Deno check the types before a test runs. At the first refusal, the
files of the change and their tests get `// @ts-nocheck` in the copy, below a first comment, which Jest reads at the top only. The whole change has to
pass that way, then the part is asked again: JavaScript without types runs, and a test answers. If the whole change fails, the types stay.
A project that checks no type while it tests sees nothing of this. What is still refused is counted apart, as in Go. [What it changed](research.md#when-the-tests-check-the-types). A list of parts
that can go says that the types were off, because a line that no test needs can still be one that the compiler asks for.

**In Rust, it is not one either**, and such a part is counted apart in the same way. Nothing is repaired there: [asking again gave too few
answers](research.md#and-in-rust). A line that a test holds against what it was before has its answer, even if it cannot go. A piece that the
compiler refuses without a number of error is no code by itself, as the head of a function without its body: it is not in this number.

**In Swift, the same.** Its errors have no number: a piece that is no code by itself is one that the parser refuses, as "expected '}'", and it is
not in this number either. The file that describes the package, `Package.swift`, is not tried and stays: a test that it does not name does not run.

**In C and C++, the same**, and for the linker too. CMake writes full paths where it builds, so a copy of that folder would build your code and not its
own: the path of the copy goes in each `CMakeCache.txt`, and `cmake` generates again, for a minute at most. Each copy then builds everything once.
If that fails, the copy has nothing to build with, and the answer is "does not pass in a copy". On a Mac, each run after a change in a file of C
or C++ starts with a new second: its `make` reads whole seconds, and does not link again what two runs build in the same one.

**In Java, Kotlin and C#, the same**, with Maven, Gradle or `dotnet test`.

**On a pull request.** `--notes COMMIT` adds a line for each place, that GitHub Actions shows as a note under the diff of this commit, with
the numbers that the lines have there: ten at most, since it drops the others without a word. A file that no test opens gets one, on the
first line of code that changed. When the whole change can go, the first file with a part to try gets one that says so. The list in the output is whole then,
and not cut at 20. When the tests do not pass in the copy or do not end in time, or when there is no commit to compare with, one warning says
so. The [action](https://github.com/Sekoya88/reflexe/blob/main/action.yml) runs it on the merge that GitHub makes of the pull request,
against its first parent, and puts the list in the summary. It ends with 0 whatever the answer. A command that a shell runs is shown without
the shell.

| It does not see | What happens |
| --- | --- |
| Two things in one line: `return round(max(sum, 0), 2)` | The line goes as a whole. A test that needs its sum holds the `max` and the `round` too |
| In Rust, code below the tests of its file, and tests in the comments | The first is not tried. The second go away with the code, so a part that only they hold is named |
| Lines that the change only took away | They count in the first two runs, and are not tried one by one |
| Another compiler: the ones of Scala and of Dart | The build fails instead of a test: the part counts as held |
| Tests that answer at random | A green run by luck names a part that is held. The other way round, a part is missed |
| Tests that call something outside: a database, a port, a file by its full path | They share it with your checkout, and the copies share it with each other. If that breaks a run only now and then, a part is missed: `--copies 1` |
| A process that a test starts in a session of its own | It ends with the copies if its command holds their path. A bare `sleep 1000` goes on |
| Two parts that do the same work | Each one can go alone, so both are named |
| A folder of builds that the settings of Cargo put outside the checkout | The copies and the checkout build in the same place: the answer can be wrong. `CARGO_TARGET_DIR=target` before the command |
| A folder of builds outside the checkout, as `cmake -B /somewhere/build`, or made by Meson | It builds your files instead of the copy: "does not test a copy of this checkout" |
| A project installed with a path outside the checkout | The tests may read your files instead of the copy: the answer is then "proves nothing", and "broken too" for each file |
| Tests that forgive a file which does not load, as an optional import | The file counts as one that they do not read |
