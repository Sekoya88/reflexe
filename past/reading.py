"""What the text of a check says of its result, when a pipe or a second command hid the exit code."""
import re

FAILED = re.compile(
    r"(?<![\d.])[1-9]\d* (?:failed|failing|(?:\w+ )?(?:fail|failures?|errors?|violations?|issues?)(?:\(s\))?(?=[\s,.:;)]|$))|^[#ℹ] fail [1-9]"
    r"|\berror TS\d+|could not compile|^\s*FAIL(?:ED)?\b|^--- FAIL|(?:BUILD|TEST) FAIL(?:ED|URE)|\*\*\* \[|ELIFECYCLE|npm (?:ERR!|error)|[Bb]uild failed"
    r"|Failed to compile|FAILED \(|command not found|No module named|SyntaxError|ERR_PNPM|[Mm]issing script"
    r"|^\s*✖ (?!\d+ problem)|✖ \d+ problems? \([1-9]|^\s*[×✗✘] |^\S*::\S+ (?:FAILED|ERROR)\b|^[.sxX]*[FE][.sxXFE]* *\[ *\d+%\]|^_{3,} .+ _{3,}$"
    r"|^(?:\S+:\d+(?::\d+)?:? )?(?:fatal )?error(?:\[[\w-]+\])?: |\berror\[E\d+\]|^\S+\.go:\d+:\d+: |^\[ERROR\]|^ERROR in |<<< (?:FAILURE|ERROR)!"
    r"|^E  +\w|^Traceback \(most recent|^\w*(?:Error|Exception): |Assertion failed|Segmentation fault|^Fatal Python error|^\s*\+ CategoryInfo"
    r"|^make(?:\[\d+\])?: \*\*\*|[Nn]o tests ran|[Nn]o test\w* (?:files )?found, exiting with code [1-9]|(?i:would reformat|code style issues)"
    r"|^\[warn\] \S+\.\w+$", re.M)
PASSED = re.compile(
    r"\b\d+ (?:tests? )?(?:passed|passing|pass)\b|^[#ℹ] pass [1-9]|\b(?:checks|tests?|files|smoke) (?:passed|pass)\b|\bPASSED\b|\[100%\]$|test result: ok"
    r"|^ok\s+\S+\s+[\d.(]|\bOK \(\d|^OK$|\b(?:0|no) (?:errors?|failures?|failed|issues?|problems?|violations?|warnings?)\b|No fixes applied"
    r"|already formatted|left unchanged|built in \d|^Done in \d|compiled (?:successfully|with warnings)|build (?:succeeded|successful|completed?|success)\b"
    r"|BUILD SUCC|Finished [`'\w].* target|successfully (?:built|compiled|ran)|✓ (?:built|compiled)|Tasks: +(\d+) successful, \1 total", re.M | re.I)
# The check never started, or died before its summary. Read last: `cd web; npm test` goes on without the folder.
DIED = re.compile(
    r"^(?:/\S*/)?(?:ba|z|da)?sh: .*(?:not found|[Nn]o such file)|^\(eval\):(?!source).*(?:not found|no such file)|^\w[\w.-]*: (?:error|bad option): "
    r"|^\d+:error\[|^ERROR: (?:not found|usage|file or dir)|^go: (?:cannot|go\.mod|updates to) |This is not the tsc command|^Oops! Something went wrong"
    r"|[Hh]ave you run .{1,40}install\W{0,2}\?|^None of the selected packages has a |^level=error msg=\"Running error|: FAIL code \d|^Extension modules: ", re.M)
# Colours, the header of npm, an empty answer, and errors that are already repaired.
NOISE = re.compile(r"\x1b\[[\d;?]*[A-Za-z]|^> .*$|^\$ .*$|^\((?:no output|Bash completed with no output)\)$|^Found \d+ errors? \(\d+ fixed, 0 remaining\)\.?$", re.M)
ECHO = re.compile(r"""\becho +(?:-\w+ +)?(["']?)([^"'|;&\n]{2,})\1""")
# `| grep error | wc -l` prints one number. With -v, it counts the lines that are fine.
COUNTED = re.compile(r"\bgrep\b(?![^|]* (?:-\w*v|--invert))[^|]*(?:error|fail|✖)[^|]*\| *wc -l|\bgrep +-(?!\w*v)\w*c\w* (?!-\w*v)[^|]*(?:error|fail|✖)", re.I)


def of(command, output, kinds=()):
    """failed, passed or unknown. Its score on public sessions is in docs/research.md."""
    text = NOISE.sub("", output)
    for _, said in ECHO.findall(command):
        # What the agent told echo to say proves nothing.
        text = re.sub("^" + re.escape(said.strip()) + r"[^\w\n]{0,4}$", "", text, flags=re.M)
    if FAILED.search(text):
        return "failed"
    words = text.split()
    if COUNTED.search(command) and words and words[-1].isdigit():
        return "failed" if int(words[-1]) else "passed"
    # A type check and a lint say nothing when all is well. A test that says nothing may never have run.
    silent = not words and kinds and set(kinds) <= {"types", "lint"}
    if silent or PASSED.search(text):
        return "passed"
    return "failed" if DIED.search(text) else "unknown"
