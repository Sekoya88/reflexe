# Contributing

An agent starts with [AGENTS.md](AGENTS.md). This page is for the people.

## The first hour

1. On a Mac: `brew install uv gh`. On Debian or Ubuntu: `apt install zsh bubblewrap gh`, and
   [uv](https://docs.astral.sh/uv/getting-started/installation/). Then:

   ```sh
   gh auth login
   gh repo clone Sekoya88/reflexe && cd reflexe
   git config core.hooksPath .githooks
   git config user.email "<your GitHub noreply address>"
   scripts/check
   ```

2. Write the names that must never leave your machine (employer, customers, projects), one per line, in
   `~/.reflexe/private-words.txt`. The check reads this list on your computer. It is never committed.
3. Some tools push their own notes next to your code (git-ai does, in `refs/notes/ai`). Exclude this repository in
   their settings, then look: `git ls-remote origin` must list only branches, tags and pull requests.

## What you can add

| Add | In | Proof |
| --- | --- | --- |
| A check that is not recognized | one word in `shell/checks.tsv`. For yourself only: `~/.reflexe/checks.tsv` | its case in `SPEAKS`, in `tests/test_layer.py` |
| An agent | one entry in `lab/run.py`, one line in `launch_lines`, one row in `harnesses.tsv` | `python3 lab/run.py <agent>`, then the canary with a real model. [How to](docs/plan.md#m1-a-release-that-somebody-else-can-install) |
| A trap | one file in `traps/`, with `# why:` and `# probe:` | `reflexe doctor` says PRESENT, `reflexe fix` accepts it |
| A shell | an RFD first | every promise of [spec.md](docs/spec.md#2-promises) |

## From an idea to `main`

1. **Issue.** The problem, and the command that will prove it is solved. No code before that.
2. **RFD, only sometimes.** What the layer does to a command, the sandbox, a dependency or what leaves the machine: write
   one page in `docs/rfd/` first, and the other person says yes in the pull request.
3. **Branch.** One issue, one worktree, one agent. The failing test comes first.
4. **`scripts/check`.** The hook runs it before each push.
5. **Machine review.** A model of another family reads the diff, read-only, in at most two rounds.
6. **Pull request.** Two checks run: `tests` and `rules`. `rules` uses the version of `main`, not yours.
7. **The other person approves.** They read the approach, the proof and `Not verified`, then the code.
8. **Squash.** The title of the pull request becomes the commit.

No answer after 48 hours: the owner may merge alone, says so in the pull request, and never does it for `shell/`, `hooks/`,
`scripts/guard.py` or `past/replay.py`.

## Never

- A real session, command or path in a file, an issue, a pull request or a screenshot.
- A key or a token anywhere. The project needs none.
- An answer written by an agent under a person's comment.
