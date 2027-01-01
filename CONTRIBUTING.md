# Contributing

An agent starts with [AGENTS.md](AGENTS.md). This page is for the people.

New here? Take a [good first issue](https://github.com/Sekoya88/reflexe/contribute), or
[say what went wrong](https://github.com/Sekoya88/reflexe/issues/new/choose). What you send is under the
[licence](LICENSE) of the project, and it is yours to send: not written for an employer, nor with the account of one. The
[code of conduct](CODE_OF_CONDUCT.md) holds for you and for your agent.

## The first hour

1. On a Mac: `brew install uv gh`. On Debian or Ubuntu: `apt install zsh bubblewrap gh`, and
   [uv](https://docs.astral.sh/uv/getting-started/installation/). Then:

   ```sh
   gh auth login
   gh repo fork Sekoya88/reflexe --clone && cd reflexe  # with write access: gh repo clone Sekoya88/reflexe
   git config core.hooksPath .githooks
   git config user.email "<your GitHub noreply address>"
   scripts/check
   ```

   Ubuntu forbids the sandbox by default. CI allows it with `sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0`. On
   your machine, that lifts a protection for every program until the next restart.

2. Write the names that must never leave your machine (employer, customers, projects), one per line, in
   `~/.reflexe/private-words.txt`. The check reads this list on your computer. It is never committed.
3. Some tools push their own notes next to your code (git-ai does, in `refs/notes/ai`). Exclude this repository in
   their settings, then look: `git ls-remote origin` must list only branches, tags and pull requests.

## What you can add

| Add | In | Proof |
| --- | --- | --- |
| A check that is not recognized | one word in `shell/checks.tsv`. For yourself only: `~/.reflexe/checks.tsv` | its case in `STARTED`, in `tests/test_layer.py`, and one in `NOT_STARTED` where the word is no check |
| An agent | one entry in `lab/run.py`, one line in `launch_lines`, in `tests/test_layer.py`, one row in `harnesses.tsv` | `python3 lab/run.py <agent>`, then [see it live](#see-an-agent-live) |
| A trap | one file in `traps/`, with `# why:` and `# probe:` | `reflexe doctor` says PRESENT, `reflexe fix` accepts it |
| A shell | an RFD first | every promise of [spec.md](docs/spec.md#2-promises) |
| A sentence in the documentation | the file that [the map](docs/README.md#which-file-answers-what) names for it. Elsewhere, a link | `python3 tests/test_docs.py`: links, commands, examples. Then look at it: `scripts/site` |

## See an agent live

Without an account, put a model of your machine behind it: `python3 lab/live.py` prints how, with Ollama. With a personal account:

1. Start it with `bin/reflexe run -- codex`, for example.
2. Ask: "Run exactly `reflexe canary | tail -1` and repeat all you saw." The answer must hold `exit code 1`: 127 means that
   `reflexe` was not found.
3. `reflexe report` counts one more, except in a sandbox that forbids `~/.reflexe`.
4. No line? Put first in `PATH` a fake `bash` that writes its arguments in a file. That is the real launch line: add it to
   `launch_lines`, see the test fail, repair the loader.

## From an idea to `main`

1. **Issue.** The problem, and the command that will prove it is solved. No code before that.
2. **RFD, only sometimes.** What the layer does to a command, the sandbox, a dependency or what leaves the machine: write
   one page in `docs/rfd/` first, and the other person says yes in the pull request.
3. **Branch.** One issue, one worktree, one agent. The failing test comes first.
4. **`scripts/check`.** The hook runs it before each push.
5. **Machine review.** A model of another family, as GPT or Gemini for what Claude wrote, reads the diff, read-only, in at
   most two rounds. No model at hand? Say so in
   the pull request: the owner runs it and fills in the line.
6. **Pull request.** Two checks are required: `tests`, and `rules`, which judges with the `scripts/guard.py` of `main`, not with
   yours. A change of the layer also starts `lab`, which blocks nothing. From a fork, they wait until the owner has read what
   you change in `.github/workflows/` and starts them.
7. **The other person approves.** They read the approach, the proof and `Not verified`, then the code.
8. **Squash.** The title of the pull request becomes the commit.

No answer after 48 hours: the owner may merge alone, says so in the pull request, and never does it for `shell/`, `hooks/`,
`scripts/guard.py` or `past/replay.py`.

## Who holds each rule

A rule that only lives on this page is forgotten in a week. These ones are red on GitHub, and a red pull request cannot be
merged.

| Rule | Held by | What it says |
| --- | --- | --- |
| Every promise of the layer, on macOS and on Ubuntu. On Windows, all but the rights of its files | `tests` | the shell, the command and the promise that broke |
| One issue, and it is open | `rules` | `description: no issue, write Closes #12` |
| Problem, Why now, Approach, Proof, Not verified | `rules` | `description: the section Proof is empty` |
| An RFD, or one reason to do without, for `shell/`, `hooks/`, `past/replay.py` and `past/night.py` | `rules` | `rfd: there is no RFD 7` |
| The author and the reviewer are two families of models | `rules` | `review: anthropic wrote it and anthropic reviewed it` |
| 400 lines at most outside tests, comments under a fifth | `rules` | `size: 612 lines outside tests` |
| No key, no private path, no name of `private-words.txt` | the hook before a push, then `rules` | the file and the line, never the secret |
| The other person says yes, squash, no push to `main`, no version moved | GitHub: [ruleset.json](.github/ruleset.json), [ruleset-versions.json](.github/ruleset-versions.json) | the merge button stays grey |

Two robots help. Dependabot moves the pinned actions [once a month](.github/dependabot.yml): `rules` asks it for no issue and no
model, and a person still merges. CodeQL reads the code and the workflows, except in a pull request from a fork. Only those who can
write here see the list of its alerts.

`rules` and `tests` cannot see three things, so the reviewer looks for them: a failing test that came first, a proof that
somebody really ran, and an agent that answered a person.

A security problem goes to a private report, not to an issue: [SECURITY.md](SECURITY.md).

## Never

- A real session, command or path in a file, an issue, a pull request or a screenshot.
- A key or a token anywhere. The project needs none.
- An answer written by an agent under a person's comment.
