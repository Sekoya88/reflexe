"""Every shell command of the past sessions of the coding agents of this machine, read from their own files. Nothing is sent."""
import io
import json
import os
import re
import sqlite3
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import NamedTuple, Optional
from urllib.parse import unquote

SHELL_TOOLS = {"bash", "shell", "exec_command", "shell_command", "local_shell", "run_shell_command", "Bash"}
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "edit", "write", "multiedit", "patch", "apply_patch"}
RESULT_OF = re.compile(r'"tool_use_id": ?"([^"]+)"')
CODEX_ROWS = re.compile(r'"(?:session_meta|turn_context|function_call|function_call_output|local_shell_call|CommandExecution)"')
CODE = re.compile(r"(?:Exit [Cc]ode:|exited with code) (-?\d+)")


class Call(NamedTuple):
    agent: str
    path: str  # With id, enough to find the command again.
    id: str
    session: str
    folder: str
    time: float  # Seconds since 1970, 0 when unknown.
    command: str
    exit: Optional[int] = None
    failed: bool = False
    output: Optional[str] = None  # None: the session holds no answer.
    edit: bool = False  # A tool that edits files, not a command.
    ended: float = 0  # When the answer was written, 0 when unknown.
    files: tuple = ()  # What it changed, when Claude Code says so.


def seconds(value):
    if isinstance(value, (int, float)):
        return value / 1000
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


def text_of(content):
    if isinstance(content, dict):
        return text_of(content.get("text", content.get("output", "")))
    if isinstance(content, list):
        return "\n".join(map(text_of, content))
    return "" if content is None else str(content)


def answer(text, code, failed=None, when=None):
    return {"output": text, "exit": code, "failed": bool(code) if failed is None else failed, "ended": seconds(when)}


def ask(session, folder, when, command, tool=None):
    if isinstance(command, list):
        command = command[-1] if command else ""
    return {"session": session, "folder": folder or "", "time": seconds(when), "command": str(command or ""), "edit": tool in EDIT_TOOLS}


def rows(path, wanted=lambda line: True, start=0):
    with open(path, "rb") as raw:
        raw.seek(start)
        for line in filter(wanted, io.TextIOWrapper(raw, encoding="utf-8", errors="replace")):
            try:
                row = json.loads(line)
            except ValueError:
                continue  # Half a line: the end of a session that is being written, or the place where the reading starts.
            if isinstance(row, dict):
                yield row


def claude(path, tools=SHELL_TOOLS, start=0):
    asked, named = {}, re.compile('"(?:%s)"' % "|".join(tools))
    # Parsing every line costs a minute per gigabyte.
    wanted = lambda line: ('"tool_use"' in line and named.search(line)) or (
        '"tool_result"' in line and not asked.keys().isdisjoint(RESULT_OF.findall(line)))
    for row in rows(path, wanted, start):
        blocks, told = (row.get("message") or {}).get("content"), row.get("toolUseResult")
        by_command = (told.get("bashEditDiff") if isinstance(told, dict) else None) or {}
        for block in blocks if isinstance(blocks, list) else []:
            if block.get("type") == "tool_use" and block.get("name") in tools:
                asked[block["id"]] = [block["input"][key] for key in ("file_path", "notebook_path") if key in block["input"]]
                yield block["id"], ask(row.get("sessionId") or Path(path).stem, row.get("cwd"), row.get("timestamp"), block["input"].get("command"), block["name"])
            elif block.get("type") == "tool_result":
                text, failed = text_of(block.get("content")), bool(block.get("is_error"))
                code = re.match(r"(?:Error: )?Exit code (\d+)\n?", text) if failed else None
                files = tuple(asked.get(block["tool_use_id"]) or by_command.get("changedFiles") or ())
                yield block["tool_use_id"], {"files": files, **answer(
                    text[code.end():] if code else text, int(code[1]) if code else None if failed else 0, failed, row.get("timestamp"))}


def codex(path):
    session, folder = Path(path).stem, None
    for row in rows(path, CODEX_ROWS.search):
        part = row.get("payload") if isinstance(row.get("payload"), dict) else row
        if row.get("type") in ("session_meta", "turn_context"):
            session, folder = row["type"] == "session_meta" and part.get("id") or session, part.get("cwd") or folder
        elif part.get("type") in ("function_call", "local_shell_call") and part.get("name", "local_shell") in SHELL_TOOLS:
            words = json.loads(part["arguments"]) if part.get("arguments") else part.get("action") or {}
            there = os.path.join(folder or "", words["workdir"]) if words.get("workdir") else folder
            yield part["call_id"], ask(session, there, row.get("timestamp"), words.get("cmd") or words.get("command"))
        elif part.get("type") == "function_call_output" and part.get("call_id"):
            text, code = text_of(part.get("output")), None
            if text.startswith('{"output"'):
                old = json.loads(text)
                text, code = old["output"], (old.get("metadata") or {}).get("exit_code")
            head, mark, rest = text.partition("Output:\n")
            found = CODE.search(head) if mark else None
            yield part["call_id"], answer(*((rest, int(found[1])) if found else (text, code)), when=row.get("timestamp"))
        elif part.get("type") == "item_completed" and part["item"].get("type") == "CommandExecution":
            item = part["item"]  # Since code mode, the only place that holds the command itself.
            yield item["id"], ask(session, unquote(re.sub("^file://", "", item["cwd"])), row.get("timestamp"), item["command"])
            yield item["id"], answer(item.get("aggregated_output") or "", item.get("exit_code"))


def opencode(path, tools=SHELL_TOOLS):
    with closing(sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)) as base:
        tables = {name for name, in base.execute("select name from sqlite_master")}
        if not {"session", "part"} <= tables:
            print(f"{path}: written by a version of OpenCode that is not known here, not read", file=sys.stderr)
            return
        query = "select session_id, directory, part.time_created, data from part join session on session.id = session_id where data like '%\"tool\"%'"
        for session, folder, when, data in base.execute(query):
            part = json.loads(data)
            if part.get("type") == "tool" and part.get("tool") in tools:
                state = part.get("state") or {}
                words = state.get("input") or {}
                yield part["callID"], ask(session, words.get("workdir") or folder, when, words.get("command"), part["tool"])
                if state.get("status") in ("completed", "error"):
                    code = (state.get("metadata") or {}).get("exit")
                    yield part["callID"], answer(text_of(state.get("output") or state.get("error")), code, bool(code) or state["status"] == "error")


def pi(path, tools=SHELL_TOOLS):
    session, folder = Path(path).stem, None
    for row in rows(path):
        if row.get("type") == "session":
            session, folder = row.get("id") or session, row.get("cwd")
        message = row.get("message") if isinstance(row.get("message"), dict) else {}
        if message.get("role") == "assistant" and isinstance(message.get("content"), list):
            for block in message["content"]:
                if block.get("type") == "toolCall" and block.get("name") in tools:
                    yield block["id"], ask(session, folder, row.get("timestamp"), (block.get("arguments") or {}).get("command"), block["name"])
        elif message.get("role") == "toolResult":
            text, failed = text_of(message.get("content")), bool(message.get("isError"))
            code = re.search(r"\s*Command exited with code (\d+)\s*$", text)
            yield message["toolCallId"], answer(text[:code.start()] if code else text, int(code[1]) if code else None if failed else 0, failed, row.get("timestamp"))


def gemini(path):
    # Older versions write one JSON document, newer ones a message per line.
    whole = [json.loads(Path(path).read_text())] if str(path).endswith(".json") else list(rows(path))
    session = next((row["sessionId"] for row in whole if row.get("sessionId")), Path(path).stem)
    root = Path(path).parent.parent / ".project_root"
    folder = root.read_text().strip() if root.exists() else None
    for message in [message for row in whole for message in row.get("messages") or [row]]:
        for call in message.get("toolCalls") or []:
            if call.get("name") in SHELL_TOOLS:
                yield call["id"], ask(session, folder, call.get("timestamp"), (call.get("args") or {}).get("command"))
                results = call.get("result") if isinstance(call.get("result"), list) else []
                text = "\n".join(text_of((part.get("functionResponse") or {}).get("response")) for part in results if isinstance(part, dict))
                code = CODE.search(text)
                text = re.sub(r"\A(?:Command: .*\n)?(?:Directory: .*\n)?Output: |\n(?:Exit Code|Process Group PGID): .*", "", text)
                failed = call.get("status") != "success"
                yield call["id"], answer(text, int(code[1]) if code else None if failed else 0, failed or bool(code and int(code[1])))


READERS = {"Claude Code": claude, "Codex CLI": codex, "OpenCode": opencode, "Pi": pi, "Gemini CLI": gemini}


def files(days, env=os.environ):
    home, oldest = Path(env["HOME"]), time.time() - days * 86400
    codex_home = Path(env.get("CODEX_HOME") or home / ".codex")
    places = [("Claude Code", Path(env.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "projects", "*.jsonl"),
              ("Codex CLI", codex_home / "sessions", "*.jsonl"), ("Codex CLI", codex_home / "archived_sessions", "*.jsonl"),
              ("OpenCode", Path(env.get("XDG_DATA_HOME") or home / ".local/share") / "opencode", "opencode.db"),
              ("Pi", Path(env.get("PI_CODING_AGENT_DIR") or home / ".pi/agent") / "sessions", "*.jsonl"),
              ("Gemini CLI", home / ".gemini/tmp", "session-*.json*")]
    return [(agent, str(path)) for agent, root, name in places for path in root.rglob(name) if path.stat().st_mtime >= oldest]


def read(agent, path, **tools):
    """Every shell command of one file, once, with its answer when there is one. tools=... asks for others, where the reader can."""
    asked = {}
    try:
        for name, part in READERS[agent](path, **tools):
            if "command" in part:
                asked[name] = part
            elif name in asked:
                yield Call(agent, path, name, **asked.pop(name), **part)
    except (AttributeError, KeyError, OSError, TypeError, ValueError, sqlite3.Error) as reason:
        print(f"{path}: not read to its end, {type(reason).__name__}", file=sys.stderr)
    for name, part in asked.items():
        yield Call(agent, path, name, **part)


def again(call):
    """None when the agent moved its file, or wrote it again."""
    return next((one for one in read(call.agent, call.path) if one.id == call.id), None)


def gather(work, found, days):
    """work(file) gives the calls it keeps of one file. A resumed session repeats its history: one call per id, answered if possible."""
    calls, oldest = {}, time.time() - days * 86400
    with ProcessPoolExecutor() as pool:
        for call in (call for part in pool.map(work, found, chunksize=4) for call in part):
            key = call.agent, call.id
            # One database holds all the sessions of OpenCode, so its age says nothing.
            recent = call.agent != "OpenCode" or call.time >= oldest
            if recent and (key not in calls or calls[key].output is None):
                calls[key] = call
    return list(calls.values())
