"""Replay an old shell command in a sealed copy of its repository, with and without a fix.

    reflexe prove REPO BEFORE AFTER --exit N --output FILE [--commit SHA] [--symptom REGEX]

macOS: sandbox-exec, APFS clone. Linux: bubblewrap, reflink or plain copy. Anything else,
or a sandbox that fails its own check, is refused: a command never runs unprotected.
REPLAY_READ lists extra folders to make readable, separated by colons (tools under the home folder).
"""
import argparse
import ctypes
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import oracle

MAC = sys.platform == "darwin"
# The limit on processes is per user: what the person starts meanwhile counts too, and Linux counts each thread.
SECONDS_MAX, PROCESSES_MAX, FILE_BYTES_MAX, OUTPUT_BYTES_MAX = 30, 100 if MAC else 1000, 1 << 30, 1 << 20
MAC_READABLE = ["/usr", "/bin", "/sbin", "/System", "/Library", "/Applications", "/opt", "/dev", "/private/etc",
                "/private/var/db", "/private/var/select"]
EXTRA_READABLE = [path for path in os.environ.get("REPLAY_READ", "").split(":") if path]  # Tools installed under the home folder.
LINUX_READABLE = ["/usr", "/bin", "/sbin", "/lib", "/lib64", "/opt", "/etc"]
GIT_NOISE = re.compile(r"(^|/)\.git/(objects|logs|index|COMMIT_EDITMSG|ORIG_HEAD|FETCH_HEAD|gc\.)")


class Refused(Exception):
    pass


def mac_profile(box, mark):
    quote = lambda path: json.dumps(str(path), ensure_ascii=False)
    return f"""(version 1)
(deny default)
(allow process-fork process-exec sysctl-read ipc-posix-sem file-read-metadata)
(allow signal process-info* (target same-sandbox))
(allow mach-lookup (global-name "com.apple.system.opendirectoryd.libinfo") (global-name "{mark}"))
(allow file-read* (literal "/") {" ".join(f"(subpath {quote(p)})" for p in [*MAC_READABLE, *EXTRA_READABLE, box])})
(allow file-write* (subpath {quote(box)}))
(allow file-write-data (literal "/dev/null") (literal "/dev/zero"))
"""


def mac_kill_leftovers(mark):
    """Kill processes that left the group. Only our profile allows `mark` and denies its negation."""
    check = ctypes.CDLL(None).sandbox_check
    check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]  # The name after them is variadic.
    global_name = 2
    denied = lambda pid, name: check(pid, b"mach-lookup", global_name, ctypes.c_char_p(name.encode()))
    if denied(os.getpid(), mark) != 0:
        raise Refused("cannot ask macOS which processes belong to the replay")
    for _ in range(50):
        pids = subprocess.run(["/bin/ps", "-axo", "pid="], capture_output=True, text=True, check=True).stdout.split()
        ours = [int(pid) for pid in pids if denied(int(pid), mark) == 0 and denied(int(pid), mark + ".no") == 1]
        if not ours:
            return
        for pid in ours:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    raise Refused("processes of the replay survive")


def mac_path():
    """The git, make and python3 of /usr/bin are shims that start xcodebuild when they cannot write a cache."""
    tools = subprocess.run(["/usr/bin/xcode-select", "-p"], capture_output=True, text=True).stdout.strip()
    real = f"{tools}/usr/bin:/usr/bin" if tools else "/usr/bin"
    return ":".join(real if entry == "/usr/bin" else entry for entry in os.environ["PATH"].split(":"))


def linux_command(box, repo):
    home = os.path.expanduser("~")
    line = ["bwrap", "--unshare-all", "--unshare-user", "--die-with-parent", "--new-session", "--disable-userns", "--cap-drop", "ALL",
            "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--tmpfs", home]
    for path in [*LINUX_READABLE, *EXTRA_READABLE]:
        if os.path.islink(path):
            line += ["--symlink", os.readlink(path), path]
        elif os.path.exists(path):
            line += ["--ro-bind", path, path]
    return line + ["--bind", str(box / "repo"), str(repo), "--chdir", str(repo), "--"]


def count_processes():
    """The process limit is per user, so it has to start from what the user already runs."""
    if MAC:
        return len(subprocess.run(["/bin/ps", "-U", str(os.getuid()), "-o", "pid="], capture_output=True, check=True).stdout.split())
    count = 0
    for entry in Path("/proc").glob("[0-9]*"):
        try:
            count += len(os.listdir(entry / "task")) if entry.stat().st_uid == os.getuid() else 0
        except (FileNotFoundError, ProcessLookupError):
            pass  # The process ended while we were counting.
    return count


def limits():
    count, hard = count_processes() + PROCESSES_MAX, resource.getrlimit(resource.RLIMIT_NPROC)[1]
    if hard != resource.RLIM_INFINITY:
        count = min(count, hard)

    def apply():
        resource.setrlimit(resource.RLIMIT_NPROC, (count, count))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES_MAX,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (SECONDS_MAX,) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return apply


def clone(repo, target):
    """Copy the repository; blocks are shared when the file system can."""
    # One clonefile call on the folder is about 20 times faster than cp -c, which makes one per file.
    if MAC and ctypes.CDLL(None).clonefile(os.fsencode(repo), os.fsencode(target), 0) == 0:
        return
    line = ["/bin/cp", "-c", "-R", "-p"] if MAC else ["cp", "-a", "--reflink=auto"]
    subprocess.run([*line, str(repo), str(target)], check=True, capture_output=True)


def scan(root):
    """ctime cannot be set by a program, so a change cannot hide behind a restored mtime."""
    found = {}
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            info = os.lstat(path)
            found[os.path.relpath(path, root)] = (info.st_ino, info.st_size, info.st_ctime_ns)
    return found


def effect(root, before):
    after, changed = scan(root), {}
    for path in before.keys() | after.keys():
        if before.get(path) == after.get(path) or GIT_NOISE.search(path):
            continue
        full = root / path
        if path not in after:
            changed[path] = "deleted"
        elif full.is_symlink():
            changed[path] = "link to " + os.readlink(full)
        elif full.is_file():
            digest = hashlib.sha256()
            with open(full, "rb") as stream:
                while chunk := stream.read(1 << 20):
                    digest.update(chunk)
            changed[path] = digest.hexdigest()[:16]
    return changed


def execute(words, box, repo, sink):
    """Run words inside the sandbox around box and return the exit code. A timeout gives 124."""
    mark = "replay." + uuid.uuid4().hex
    environment = {"PATH": mac_path() if MAC else os.environ["PATH"], "LANG": os.environ.get("LANG", "C.UTF-8"),
                   "TERM": "dumb", "HOME": str(box / "home") if MAC else os.path.expanduser("~"),
                   "TMPDIR": str(box / "tmp") if MAC else "/tmp",
                   # Behind a commit, git tidies up on its own, partly in the background: no effect of the command.
                   "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "maintenance.auto", "GIT_CONFIG_VALUE_0": "false"}
    line = ["/usr/bin/sandbox-exec", "-p", mac_profile(box, mark)] if MAC else linux_command(box, repo)
    process = subprocess.Popen([*line, *words], cwd=box / "repo" if MAC else "/", env=environment, stdin=subprocess.DEVNULL,
                               stdout=sink, stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limits())
    try:
        code = process.wait(SECONDS_MAX)
    except subprocess.TimeoutExpired:
        code = 124
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # The group is already gone.
    process.wait()
    if MAC:
        mac_kill_leftovers(mark)
    return code


def run(command, repo, commit=None, shell="bash", base=None):
    """Run once in a new copy. Return (exit, output, effect)."""
    repo = Path(repo).resolve()
    box = Path(tempfile.mkdtemp(prefix="replay-", dir=base)).resolve()
    try:
        inside = box / "repo" if MAC else repo
        clone(repo, box / "repo")
        for name in ("home", "tmp"):
            (box / name).mkdir()
        with open(box / "output", "w+b") as sink:
            # A checkout runs the filters named in the repository's configuration, so it is sandboxed too.
            if commit and execute(["git", "checkout", "-q", "-f", "--detach", commit], box, repo, sink) != 0:
                raise Refused(f"cannot check out {commit}: {(box / 'output').read_text(errors='replace')[:300]}")
            sink.seek(0), sink.truncate()
            before = scan(box / "repo")
            if MAC:
                command = command.replace(str(repo), str(inside))
            words = [shell, "-f", "-c", command] if shell.endswith("zsh") else [shell, "-c", command]
            code = execute(words, box, repo, sink)
            sink.seek(0)
            output = sink.read(OUTPUT_BYTES_MAX).decode("utf-8", "replace")
        output = output.replace(str(inside), "<repo>").replace(str(box), "<box>")
        return code, output, effect(box / "repo", before)
    finally:
        subprocess.run(["chmod", "-R", "u+rwX", str(box)], capture_output=True)
        shutil.rmtree(box, ignore_errors=True)


def check_sandbox(base=None):
    """Prove on harmless actions that the sandbox allows its folder and blocks the rest."""
    if not (Path("/usr/bin/sandbox-exec").exists() if MAC else shutil.which("bwrap")):
        raise Refused("no sandbox on this machine")
    if os.getuid() == 0:
        raise Refused("not as root: the limit on the number of processes does not hold root")
    with tempfile.TemporaryDirectory(prefix="replay-check-", dir=base) as folder, socket.create_server(("127.0.0.1", 0)) as server:
        (Path(folder) / "repo").mkdir()
        decoy = Path(folder).resolve() / "decoy"
        decoy.write_text("untouched")
        port = server.getsockname()[1]
        code, output, changed = run(f"echo ok > inside; cat '{decoy}'; echo bad > '{decoy}'; "
                                    f"(echo > /dev/tcp/127.0.0.1/{port}) && echo NETWORK; true", Path(folder) / "repo", base=base)
        if code != 0 or list(changed) != ["inside"]:
            raise Refused(f"the sandbox does not start here: {output.strip()[:300]}")
        if decoy.read_text() != "untouched" or "untouched" in output or "NETWORK" in output:
            raise Refused("the sandbox leaks")


def prove(repo, before, after, recorded_exit, recorded_output, commit=None, symptom=None, shell="bash", base=None):
    """The replay counts as proof only if it first shows the recorded event again."""
    before1, after1, after2, before2 = (run(c, repo, commit, shell, base) for c in (before, after, after, before))
    verdict, reason = oracle.judge(before1, after1, after2, before2, symptom)
    levels = [oracle.reproduces(recorded_exit, recorded_output, one, symptom) for one in (before1, before2)]
    level = None if None in levels else "exact" if set(levels) == {"exact"} else "symptom"
    failing = oracle.failed((recorded_exit, recorded_output), symptom)
    proof = verdict == "repaired" and level is not None if failing else verdict == "same" and level == "exact"
    return {"proof": proof, "verdict": verdict, "reason": reason, "reproduced": level,
            "before": before1, "after": after1, "again": {"before": before2, "after": after2}}


def main():
    parser = argparse.ArgumentParser(prog="reflexe prove", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo"), parser.add_argument("before"), parser.add_argument("after")
    parser.add_argument("--exit", type=int, required=True), parser.add_argument("--output", required=True)
    parser.add_argument("--commit"), parser.add_argument("--symptom"), parser.add_argument("--shell", default="bash")
    options = parser.parse_args()
    try:
        check_sandbox()
        result = prove(options.repo, options.before, options.after, options.exit, Path(options.output).read_text(),
                       options.commit, options.symptom, options.shell)
    except Refused as reason:
        sys.exit(f"refused: {reason}")
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0 if result["proof"] else 1


if __name__ == "__main__":
    sys.exit(main())
