"""Read MCP tool names and descriptions: by starting a stdio server and asking it (tools/list), or from a file.

Starting a server runs its command, exactly as Claude Code does at session start.
Remote (http, sse) servers aren't contacted: they need auth, so pass their tools
with a file instead. Stdlib only.
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I leaves the script's own folder off the path
from snapshot import entry, text_record  # noqa: E402

PROTOCOL_VERSION = "2025-06-18"
DEFAULT_TIMEOUT = 15.0
MAX_PAGES = 50
CLIENT_INFO = {"name": "agent-drift", "version": "0.1.0"}


class McpError(Exception):
    pass


def _pump(stream, lines: queue.Queue) -> None:
    try:
        for line in stream:
            lines.put(line)
    except (OSError, ValueError):  # the pipe was closed while reading
        pass
    lines.put(None)


def _send(proc, message: dict) -> None:
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
    proc.stdin.flush()


def _request(proc, lines: queue.Queue, msg_id: int, method: str, params: dict, deadline: float) -> dict:
    """Send one request and wait for its response; other lines (logs, notifications) are skipped."""
    _send(proc, {"id": msg_id, "method": method, "params": params})
    while True:
        remaining = deadline - time.monotonic()
        try:
            line = lines.get(timeout=max(remaining, 0)) if remaining > 0 else None
        except queue.Empty:
            line = None
        if line is None:
            raise McpError(f"no answer to {method} (exited or timed out)")
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if isinstance(msg, dict) and msg.get("id") == msg_id:
            if "error" in msg:
                raise McpError(f"{method} failed: {msg['error'].get('message', msg['error'])}")
            return msg.get("result") or {}


def list_tools(config: dict, cwd: Path, timeout: float = DEFAULT_TIMEOUT) -> list:
    """Every tool a stdio server lists, following nextCursor pages."""
    if config.get("type", "stdio") != "stdio":
        raise McpError(f"remote ({config.get('type')}) server: not contacted; pass its tools with --tools")
    command = [os.path.expandvars(str(a)) for a in [config.get("command", ""), *config.get("args", [])]]
    env = {**os.environ, **{k: os.path.expandvars(str(v)) for k, v in (config.get("env") or {}).items()}}
    try:
        proc = subprocess.Popen(command, cwd=cwd, env=env, text=True, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError as exc:
        raise McpError(f"can't start {command[0]!r}: {exc.strerror}") from exc
    lines: queue.Queue = queue.Queue()
    threading.Thread(target=_pump, args=(proc.stdout, lines), daemon=True).start()
    deadline = time.monotonic() + timeout
    try:
        _request(proc, lines, 1, "initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                                 "clientInfo": CLIENT_INFO}, deadline)
        _send(proc, {"method": "notifications/initialized"})
        tools, cursor = [], None
        for page in range(MAX_PAGES):
            result = _request(proc, lines, 2 + page, "tools/list", {"cursor": cursor} if cursor else {}, deadline)
            tools += [t for t in result.get("tools", []) if isinstance(t, dict)]
            cursor = result.get("nextCursor")
            if not cursor:
                return tools
        raise McpError(f"more than {MAX_PAGES} pages of tools")
    except OSError as exc:
        raise McpError(f"server closed the connection: {exc}") from exc
    finally:
        _stop(proc)


def _stop(proc) -> None:
    try:
        proc.stdin.close()
    except OSError:
        pass
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
    proc.stdout.close()


def tool_entries(scope: str, server: str, tools: list) -> dict:
    """One entry per tool: its description and input schema, which is everything the model reads."""
    out = {}
    for tool in tools:
        name = str(tool.get("name", "?"))
        files = {"description": text_record(str(tool.get("description") or "")),
                 "inputSchema": text_record(json.dumps(tool.get("inputSchema", {}), indent=1, sort_keys=True))}
        if tool.get("title"):
            files["title"] = text_record(str(tool["title"]))
        out[f"mcp-tool:{scope}/{server}/{name}"] = entry("mcp-tool", Path(server), files)
    return out


def load_tools_file(path: Path) -> dict:
    """{server: [tool, ...]} from a file shaped like that, or like {server: {"tools": [...]}} (a saved tools/list)."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise McpError(f"{path}: can't read: {exc}") from exc
    if not isinstance(data, dict):
        raise McpError(f"{path}: expected {{server: [tools]}}")
    out = {}
    for server, value in data.items():
        tools = value.get("tools") if isinstance(value, dict) else value
        if not isinstance(tools, list):
            raise McpError(f"{path}: {server}: expected a list of tools")
        out[server] = [t for t in tools if isinstance(t, dict)]
    return out
