"""A minimal stdio MCP server for the tests: two tools over two pages of tools/list.

FAKE_DESCRIPTION overrides the search tool's description; FAKE_MODE=hang never answers.
"""
import json
import os
import sys

PAGES = {
    None: ([{"name": "search", "description": os.environ.get("FAKE_DESCRIPTION", "Search notes."),
             "inputSchema": {"type": "object", "properties": {"q": {"type": "string"}}}}], "page-2"),
    "page-2": ([{"name": "add", "description": "Add a note.", "inputSchema": {"type": "object"}}], None),
}


def reply(msg_id, result):
    print(json.dumps({"jsonrpc": "2.0", "id": msg_id, "result": result}), flush=True)


print("starting fake server (not JSON)", flush=True)
for line in sys.stdin:
    if os.environ.get("FAKE_MODE") == "hang":
        continue
    msg = json.loads(line)
    if msg.get("method") == "initialize":
        reply(msg["id"], {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                          "serverInfo": {"name": "fake", "version": "1"}})
    elif msg.get("method") == "tools/list":
        tools, cursor = PAGES[(msg.get("params") or {}).get("cursor")]
        reply(msg["id"], {"tools": tools, **({"nextCursor": cursor} if cursor else {})})
