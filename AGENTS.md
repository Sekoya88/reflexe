# Reflexe

A layer in bash and zsh that tells a coding agent when a pipe hid the failure of a check, and that repairs the traps of a
machine. The command of the agent must behave as if the layer were absent.

## Commands

```sh
scripts/check                          # every test, the same run as on GitHub
python3 tests/test_layer.py            # one suite. The others stand next to it, and the line above runs them all
python3 scripts/bench.py               # bare shell, pipefail and Reflexe on the pipes that agents write
python3 scripts/charts.py              # the pictures of docs/charts/, from their numbers. After each run of the line above
python3 lab/run.py codex               # the real agent, a fake model, no network. Needs Docker
python3 lab/run.py --latest            # the last versions, compared with lab/results.tsv. GitHub runs it once a week
python3 scripts/guard.py traces --all  # is the whole history clean?
python3 -m http.server -d docs         # the page alone, on http://localhost:8000. Its numbers come from the documentation
scripts/site                           # the page and the documentation, as GitHub builds them. Needs Docker
claude --plugin-dir .                  # try the plugin without installing it
bin/reflexe doctor                      # does the layer work here?
```

## Rules

- `shell/` runs before every command of the agent. Same output, same exit code, no Python, and awk only when a check may open
  a pipe. A change there starts with a failing case in `tests/test_layer.py`.
- In doubt, silence. A false note costs more than a missed one.
- It must work in bash 3.2 to 5.3, zsh 5.9, and with the awk of macOS, gawk, mawk and busybox. GitHub only has bash 3.2,
  5.2 and 5.3: for the others, run `tests/test_layer.py` in the `bash:4.4` image of Docker.
- If the layer fails, the command runs as usual. Everywhere else an error is reported or raised, never swallowed.
- Every loop, retry and queue has a limit.
- Only a person turns on a patch, with `reflexe fix` in a terminal. Never write in `active/`, never run a file of `candidates/`.
- Never write in `~/.claude`, `~/.codex` or `~/.zshenv`. Tests use a temporary home.
- Never commit a real session, a real command or a real path. Examples are invented.
- Standard library only. A dependency needs an RFD.
- A number in the documentation comes from `docs/research.md`, or from a command that prints it.
- A fact is explained in one file, the one that `docs/README.md` names. Another file may quote it in a sentence, with a link.
- Comments say why, in one line, and stay under a fifth of the lines added.

## Pull requests

- One issue, one branch, one worktree. At most 400 lines outside tests. Fill in the template, `Not verified` included.
- A model never reviews a model of its own family. Two rounds at most, then a person decides.
- Never push to `main`, never approve, never merge, never answer a person's comment: draft the answer and stop.
- Use your own account and your own tokens. Never the account of an employer.

## Where a lesson goes

A mistake seen twice becomes a rule, in the file that would have stopped it.

| The mistake | Goes in |
| --- | --- |
| can be seen in a diff or a description | `scripts/guard.py`, with its bad case in `test_guard.py` |
| can be reproduced by a command | a test |
| is a check that nobody recognized | `shell/checks.tsv`, with its case in `STARTED` |
| needs judgment | one line here |
