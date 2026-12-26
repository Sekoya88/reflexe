# Security

Reflexe runs before every command of your agent, with your rights. A way to abuse that is told in private:
[open a report](https://github.com/Sekoya88/reflexe/security/advisories/new). Never in an issue, everybody reads them.

## What counts

- A file, a name, a command or an output that makes the layer run something it should not.
- A patch turned on without a person who typed `reflexe fix` in a terminal.
- A replay, by `reflexe prove` or `reflexe night`, that reaches the network or a file outside its copy.
- A command, a path or a key that leaves the machine, or that another account of the machine can read. `reflexe night` sends
  masked examples: a mask that misses something counts too.

A false note, a missing one, an output or an exit code that changed: that is a bug, and it has
[its form](https://github.com/Sekoya88/reflexe/issues/new/choose).

## What to write

Your shell and its version, the commit (`git rev-parse HEAD`), and an invented command that shows the problem. No real session,
path or key, even in private.

## What gets fixed

The last commit of `main`: there is no release yet. One person keeps this project and promises no delay. The fix and its notice
come out together, with your name if you want it.
