#!/usr/bin/env python3
"""Writes docs/tools.md from what the program itself says about its tools.

From Nekyia, tools/make-docs.py, commit 3031ece.

Use: python3 tools/make-docs.py PROGRAM [--check]

With --check, it changes nothing and fails when the file is not up to date.
"""
import json
import pathlib
import subprocess
import sys

FILE = pathlib.Path(__file__).parent.parent / "docs" / "tools.md"
OWNER = {
    "connect": "Makes an account in the k3s on this server, or uses the address, authority and token in a normal `kubectl` configuration. Shows a preview first",
    "recovery-key": "Makes the recovery key and shows it once. `--restore` brings it to a new server, and `--replace` makes another one",
    "follow": "Chooses the repository and the branch, and shows the key of the server and Rosarium's own key. Shows a preview first",
    "confirm": "Allows one exact change that waits. Shows a preview first",
    "resume": "Ends the emergency stop",
    "limit": "Sets how many changes agents can make in an hour",
    "install": "Makes Rosarium a service of the system. `install.sh` runs this",
    "upgrade": "Changes to the version in a signed release file, and back by itself when that one is not healthy. Shows a preview first",
    "rollback": "Goes back to the version before. Shows a preview first",
    "backup": "Copies what Rosarium knows and its logs into a new folder inside FOLDER, without keys",
    "restore": "Puts such a copy back. Shows a preview first",
    "uninstall": "Removes Rosarium. All apps keep running. Shows a preview first",
}


def usage(program, name):
    """The program says how a command is used when it is used wrongly."""
    done = subprocess.run([program, name, "--no-such-option"], capture_output=True, text=True)
    text = json.loads(done.stdout)["cause"]
    assert text.startswith("Use: "), text
    return text[5:].split(" [--socket")[0].split(" [--json")[0]


def tools(program):
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "docs", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    done = subprocess.run([program, "mcp"], input="".join(json.dumps(m) + "\n" for m in messages), capture_output=True, text=True, timeout=30)
    return next(m["result"]["tools"] for m in map(json.loads, done.stdout.splitlines()) if m.get("id") == 2)


def text(program):
    found = tools(program)
    lines = ["# Tools", "", "Made by `tools/make-docs.py` from the program. Do not change it by hand.", "",
             f"Agents use these {len(found)} tools over MCP, with `rosarium mcp`, or as commands. With `--json`, a command answers with the same JSON as the tool. What each error code means is in [errors.md](errors.md).", "",
             "`hold`, `continue` and `doctor` with `repair` happen in two steps: the first call shows what will happen and gives a value `confirm`. The same call with that value makes the change.", "", "## For agents", ""]
    for tool in found:
        lines += [f"### `{tool['name']}`", "", tool["description"], "", "```text", usage(program, tool["name"]), "```", ""]
        fields = tool["inputSchema"].get("properties", {})
        if fields:
            lines += ["| Argument over MCP | Meaning |", "|---|---|"]
            needed = tool["inputSchema"].get("required", [])
            lines += [f"| `{name}`{' (needed)' if name in needed else ''} | {field.get('description', '')} |" for name, field in fields.items()] + [""]
    lines += ["## For people", "", "`rosarium ui` shows the same in the terminal. `rosarium doctor --check-files FOLDER` says which files Rosarium cannot use, and works before Rosarium is installed as a service.", "",
              "## For the owner", "", "These need `sudo`, and no agent can use them. They are not in the list over MCP.", "", "| Command | What it does |", "|---|---|"]
    lines += [f"| `{usage(program, name)}` | {what} |".replace(" | --", " \\| --") for name, what in OWNER.items()]
    return "\n".join(lines) + "\n"


new = text(sys.argv[1])
if "--check" in sys.argv:
    if not FILE.exists() or FILE.read_text() != new:
        sys.exit("docs/tools.md is not up to date. Run: python3 tools/make-docs.py target/rosarium")
    print("ok: docs/tools.md is up to date")
else:
    FILE.write_text(new)
