#!/usr/bin/env python3
"""Generate docs/SETTINGS.md from the MakoSlicer MCP server.

    python3 tools/settings_doc.py PROGRAM          write docs/SETTINGS.md
    python3 tools/settings_doc.py PROGRAM --check  exit 1 if docs/SETTINGS.md is stale

PROGRAM is the makoslicer executable, for example ./makoslicer. The script starts
`PROGRAM mcp`, speaks JSON-RPC over stdin/stdout (one message per line), calls
list_settings for the categories and the total, then list_settings with
{"category": NAME} for each category. Standard library only.

Exit codes: 0 ok, 1 stale file under --check, 2 the program's counts do not match.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "SETTINGS.md")
PROTOCOL = "2025-06-18"
COMMAND = "python3 tools/settings_doc.py <path-to-makoslicer>"


class McpError(Exception):
    pass


class McpClient:
    """Minimal MCP client: one request at a time over a line-delimited stdio pipe."""

    def __init__(self, program):
        self.stderr = tempfile.TemporaryFile()
        # A scratch working directory keeps the server from writing into the repository.
        self.cwd = tempfile.mkdtemp(prefix="settings-doc-")
        self.proc = subprocess.Popen(
            [program, "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.stderr,
            cwd=self.cwd,
        )
        self.next_id = 0

    def _send(self, message):
        self.proc.stdin.write(json.dumps(message).encode() + b"\n")
        self.proc.stdin.flush()

    def _read_response(self, request_id):
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise McpError("the program closed its output: " + self._stderr_text())
            message = json.loads(line)
            if message.get("id") == request_id:  # skip notifications and other replies
                return message

    def _stderr_text(self):
        self.stderr.seek(0)
        return self.stderr.read().decode(errors="replace")[-800:].strip()

    def request(self, method, params=None):
        self.next_id += 1
        request_id = self.next_id
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}})
        response = self._read_response(request_id)
        if "error" in response:
            raise McpError("%s failed: %s" % (method, response["error"]))
        return response["result"]

    def call_tool(self, name, arguments):
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        if result.get("isError"):
            raise McpError("%s(%s): %s" % (name, arguments, result["content"][0]["text"]))
        if "structuredContent" in result:
            return result["structuredContent"]
        return json.loads(result["content"][0]["text"])

    def start(self):
        self.request("initialize", {
            "protocolVersion": PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "settings_doc", "version": "1"},
        })
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()
            self.proc.wait()


def fetch_settings(program):
    """Return (overview, categories) where categories maps name -> list of settings."""
    client = McpClient(program)
    try:
        client.start()
        overview = client.call_tool("list_settings", {})
        categories = {}
        for name in overview["categories"]:
            part = client.call_tool("list_settings", {"category": name})
            if part.get("total") != len(part["settings"]):
                raise McpError(
                    "category %r has %s settings but the program returned %d in one call; "
                    "this script does not page, so read the rest from `serve` instead"
                    % (name, part.get("total"), len(part["settings"]))
                )
            categories[name] = part["settings"]
    finally:
        client.close()
    return overview, categories


def esc(text):
    """Escape a value for a plain table cell."""
    text = str(text).replace("\r", "").replace("\n", "<br>")
    return text.replace("|", "\\|")


def code(text):
    """Show a value as an inline code span; newlines are shown as a literal \\n."""
    text = str(text).replace("\r", "").replace("\n", "\\n").replace("|", "\\|")
    if "`" in text:
        return "`` " + text + " ``"
    return "`" + text + "`"


def number_text(value):
    return "%.6g" % float(value)


def default_text(setting):
    value = setting.get("default") or ""
    unit = setting.get("unit") or ""
    if not value.strip():
        return "(empty)"
    if unit and not value.endswith(unit):
        value = value + " " + unit
    return code(value)


def allowed_text(setting):
    kind = setting.get("type")
    unit = setting.get("unit") or ""
    choices = setting.get("choices") or []
    if choices:
        return ", ".join(code(c) for c in choices)
    if kind in ("number", "whole", "percent"):
        low, high = setting["min"], setting["max"]
        if kind == "percent":  # the program stores shares as fractions: 1.0 is 100%
            low, high, unit = low * 100, high * 100, "%"
        if low == high:
            return "any number" + (" in " + unit if unit else "")
        text = "%s to %s" % (number_text(low), number_text(high))
        if kind == "percent":
            text = "%s%% to %s%%" % (number_text(low), number_text(high))
        elif unit:
            text += " " + unit
        if kind == "number" and setting.get("step"):
            text += ", step " + number_text(setting["step"])
        return esc(text)
    if kind == "toggle":
        return "0 or 1"
    if kind == "text":
        return "any text"
    return "any value"


def slug(name):
    return name.lower().replace(" ", "-")


def render(overview, categories):
    total = overview["total"]
    lines = [
        "# MakoSlicer settings",
        "",
        "<!-- Generated file. Do not edit by hand. Regenerate with: "
        "`%s`; check with `--check`. -->" % COMMAND,
        "",
        "Set a value with `-s KEY=VALUE` in headless mode (for example "
        "`makoslicer slice MODEL.stl -o OUT.gcode -s layer_height=0.28`), with the `settings` "
        "argument of the `slice` and `compare_settings` tools over MCP, or in the settings panel "
        "of the browser preview. Per-filament settings take an index in brackets, numbered from 0, "
        "as in `nozzle_temperature[1]=240` for the second filament.",
        "",
        "%d settings in %d categories. Printers: %s." % (
            total, len(categories), ", ".join(overview["printers"])),
        "",
        "## Contents",
        "",
    ]
    for name, settings in categories.items():
        lines.append("- [%s](#%s) (%d settings)" % (name, slug(name), len(settings)))
    lines.append("")
    for name, settings in categories.items():
        lines += [
            "## " + name,
            "",
            "| Setting (code) | What it does | Default | Allowed |",
            "| --- | --- | --- | --- |",
        ]
        for s in settings:
            what = "%s: %s" % (s.get("label", ""), s.get("help", ""))
            lines.append("| %s | %s | %s | %s |" % (
                code(s["key"]), esc(what), default_text(s), allowed_text(s)))
        lines.append("")
    return "\n".join(lines)


def count_rows(markdown):
    """Count setting rows: table rows whose first cell is a code span."""
    return sum(1 for line in markdown.splitlines() if line.startswith("| `"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("program", help="path to the makoslicer executable")
    parser.add_argument("--check", action="store_true",
                        help="compare with docs/SETTINGS.md on disk; exit 1 when stale")
    args = parser.parse_args()

    try:
        overview, categories = fetch_settings(os.path.abspath(args.program))
    except (McpError, OSError, json.JSONDecodeError, KeyError) as err:
        print("settings_doc: %s" % err, file=sys.stderr)
        return 2

    seen = [s["key"] for settings in categories.values() for s in settings]
    if len(seen) != overview["total"] or len(set(seen)) != len(seen):
        print("settings_doc: program total is %d but %d settings came back (%d distinct)"
              % (overview["total"], len(seen), len(set(seen))), file=sys.stderr)
        return 2

    markdown = render(overview, categories)
    rows = count_rows(markdown)
    if rows != overview["total"]:
        print("settings_doc: wrote %d setting rows, program total is %d"
              % (rows, overview["total"]), file=sys.stderr)
        return 2

    if args.check:
        try:
            with open(OUT, encoding="utf-8") as f:
                on_disk = f.read()
        except FileNotFoundError:
            on_disk = None
        if on_disk != markdown:
            print("settings_doc: %s is stale; rerun without --check" % OUT, file=sys.stderr)
            return 1
        print("settings_doc: %s is up to date (%d settings)" % (OUT, rows))
        return 0

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(markdown)
    print("settings_doc: wrote %s (%d settings in %d categories)"
          % (OUT, rows, len(categories)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
