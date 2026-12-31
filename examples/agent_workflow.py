#!/usr/bin/env python3
"""End-to-end autonomous 3D printing agent workflow over MakoSlicer MCP.

Uses Python 3 standard library only and supports both local stdio and
Streamable HTTP MCP transports.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional


PRESET_BEDS: Dict[str, List[float]] = {
    "Generic Marlin 220": [220.0, 220.0, 250.0],
    "Generic Klipper 250": [250.0, 250.0, 250.0],
    "Generic Klipper 350": [350.0, 350.0, 340.0],
}


class McpError(RuntimeError):
    """Raised when an MCP transport or tool call fails."""


class BaseMcpClient:
    """Minimal JSON-RPC 2.0 MCP client interface."""

    def __init__(self) -> None:
        self._next_id = 1
        self.progress_events: List[Dict[str, Any]] = []

    def next_request_id(self) -> int:
        req_id = self._next_id
        self._next_id += 1
        return req_id

    def request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        raise NotImplementedError

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass

    def record_notification(self, msg: Dict[str, Any]) -> None:
        if msg.get("method") == "notifications/progress":
            params = msg.get("params") or {}
            self.progress_events.append(params)
            token = params.get("progressToken", "?")
            progress = params.get("progress", "?")
            total = params.get("total")
            detail = params.get("message", "")
            span = f"{progress}/{total}" if total is not None else str(progress)
            suffix = f" - {detail}" if detail else ""
            print(f"  [progress {token}] {span}{suffix}", flush=True)


def _parse_json_object(raw: str, context: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise McpError(f"Invalid JSON from {context}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise McpError(f"Expected JSON object from {context}")
    return parsed


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject HTTP redirects so Bearer tokens are never forwarded to another origin."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


class StdioMcpClient(BaseMcpClient):
    """MCP client over `makoslicer mcp` stdio subprocess."""

    def __init__(self, makoslicer_path: str, allow_dirs: List[str]) -> None:
        super().__init__()
        cmd = [makoslicer_path, "mcp"]
        for d in allow_dirs:
            cmd.extend(["--allow-dir", d])
        self._stderr_file = tempfile.TemporaryFile(mode="w+t", encoding="utf-8", errors="replace")
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self._stderr_file,
                text=True,
                bufsize=1,
            )
        except Exception:
            self._stderr_file.close()
            raise

    def _send(self, payload: Dict[str, Any]) -> None:
        if self._proc.stdin is None:
            raise McpError("MCP subprocess stdin is closed")
        line = json.dumps(payload, separators=(",", ":"))
        self._proc.stdin.write(line + "\n")
        self._proc.stdin.flush()

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    def request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        req_id = self.next_request_id()
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

        if self._proc.stdout is None:
            raise McpError("MCP subprocess stdout is closed")

        while True:
            raw_line = self._proc.stdout.readline()
            if raw_line == "":
                self._stderr_file.seek(0)
                stderr_text = self._stderr_file.read().strip()
                raise McpError(f"MCP server closed stdout unexpectedly ({stderr_text})")
            stripped = raw_line.strip()
            if not stripped:
                continue
            reply = _parse_json_object(stripped, "MCP stdio server")
            if "id" not in reply:
                self.record_notification(reply)
                continue
            if reply["id"] != req_id:
                raise McpError(f"Mismatched JSON-RPC id: expected {req_id}, got {reply['id']}")
            if "error" in reply:
                err = reply["error"]
                raise McpError(f"JSON-RPC error {err.get('code')}: {err.get('message')}")
            if "result" not in reply or not isinstance(reply["result"], dict):
                raise McpError(f"Invalid JSON-RPC result for {method}")
            return reply["result"]

    def close(self) -> None:
        try:
            if self._proc.stdin is not None and not self._proc.stdin.closed:
                self._proc.stdin.close()
            if self._proc.stdout is not None and not self._proc.stdout.closed:
                self._proc.stdout.close()
            try:
                self._proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._proc.terminate()
                self._proc.wait(timeout=5)
        finally:
            if not self._stderr_file.closed:
                self._stderr_file.close()


class HttpMcpClient(BaseMcpClient):
    """MCP client over Streamable HTTP (`makoslicer mcp --http ...`)."""

    def __init__(self, endpoint_url: str, token: Optional[str] = None) -> None:
        super().__init__()
        self.endpoint_url = endpoint_url
        self.token = token
        self.session_id: Optional[str] = None
        self._opener = urllib.request.build_opener(_NoRedirectHandler())
        self._check_health()

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        return headers

    def _check_health(self) -> None:
        parts = urllib.parse.urlsplit(self.endpoint_url)
        health_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, "/health", "", ""))
        req = urllib.request.Request(health_url, method="GET")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with self._opener.open(req, timeout=10) as resp:
                if resp.status < 200 or resp.status >= 300:
                    raise McpError(f"Health check returned HTTP {resp.status} from {health_url}")
        except urllib.error.HTTPError as exc:
            raise McpError(f"Health check returned HTTP {exc.code} from {health_url}") from exc
        except urllib.error.URLError as exc:
            raise McpError(f"Failed HTTP health check at {health_url}: {exc}") from exc

    def _parse_sse_messages(self, body: str) -> List[Dict[str, Any]]:
        messages: List[Dict[str, Any]] = []
        data_lines: List[str] = []
        for line in body.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[5:].lstrip())
            elif line == "" and data_lines:
                payload = "\n".join(data_lines)
                data_lines.clear()
                messages.append(_parse_json_object(payload, "MCP SSE stream"))
        if data_lines:
            messages.append(_parse_json_object("\n".join(data_lines), "MCP SSE stream"))
        return messages

    def _post(self, payload: Dict[str, Any], expect_reply: bool) -> Optional[Dict[str, Any]]:
        data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        req = urllib.request.Request(self.endpoint_url, data=data, headers=self._headers(), method="POST")
        try:
            with self._opener.open(req, timeout=120) as resp:
                sid = resp.headers.get("Mcp-Session-Id")
                if sid:
                    self.session_id = sid
                raw_body = resp.read().decode("utf-8")
                content_type = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            raise McpError(f"HTTP {exc.code} from {self.endpoint_url}: {err_body}") from exc
        except urllib.error.URLError as exc:
            raise McpError(f"HTTP request to {self.endpoint_url} failed: {exc}") from exc

        if not expect_reply or not raw_body.strip():
            return None

        if "text/event-stream" in content_type:
            events = self._parse_sse_messages(raw_body)
            result_msg: Optional[Dict[str, Any]] = None
            for msg in events:
                if "id" not in msg:
                    self.record_notification(msg)
                else:
                    result_msg = msg
            if result_msg is None:
                raise McpError("SSE stream contained no JSON-RPC response")
            return result_msg

        return _parse_json_object(raw_body, "MCP HTTP response")

    def notify(self, method: str, params: Optional[Dict[str, Any]] = None) -> None:
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._post(msg, expect_reply=False)

    def request(self, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        req_id = self.next_request_id()
        msg: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        reply = self._post(msg, expect_reply=True)
        if reply is None:
            raise McpError(f"Empty HTTP response for {method}")
        if reply.get("id") != req_id:
            raise McpError(f"Mismatched JSON-RPC id: expected {req_id}, got {reply.get('id')}")
        if "error" in reply:
            err = reply["error"]
            raise McpError(f"JSON-RPC error {err.get('code')}: {err.get('message')}")
        if "result" not in reply or not isinstance(reply["result"], dict):
            raise McpError(f"Invalid JSON-RPC result for {method}")
        return reply["result"]


def call_tool(
    client: BaseMcpClient,
    name: str,
    arguments: Dict[str, Any],
    progress_token: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {"name": name, "arguments": arguments}
    if progress_token is not None:
        params["_meta"] = {"progressToken": progress_token}
    result = client.request("tools/call", params)
    if result.get("isError"):
        texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
        raise McpError(f"Tool '{name}' failed: {' '.join(texts) or json.dumps(result)}")
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured
    for item in result.get("content", []):
        if item.get("type") == "text":
            return _parse_json_object(item["text"], f"tool '{name}'")
    raise McpError(f"Tool '{name}' returned no JSON payload")


def run_workflow(args: argparse.Namespace) -> int:
    model_path = Path(args.model).resolve()
    if not model_path.is_file():
        raise McpError(f"Model file not found: {model_path}")

    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    token = args.token or os.environ.get("MAKOSLICER_MCP_TOKEN")
    use_stdio = args.http is None

    if use_stdio:
        allow_dirs = sorted({str(model_path.parent), str(out_dir)})
        client: BaseMcpClient = StdioMcpClient(args.makoslicer, allow_dirs)
    else:
        client = HttpMcpClient(args.http, token=token)

    try:
        # 1. MCP handshake and capability discovery
        init_res = client.request(
            "initialize",
            {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "makoslicer-agent-workflow", "version": "0.2.0"},
            },
        )
        client.notify("notifications/initialized")
        prompts_res = client.request("prompts/list", {})
        resources_res = client.request("resources/list", {})

        prompt_names = [p.get("name") for p in prompts_res.get("prompts", [])]
        resource_uris = [r.get("uri") for r in resources_res.get("resources", [])]

        # 2. Inspect model geometry
        info = call_tool(client, "model_info", {"models": [str(model_path)]})
        objects = info.get("objects") or []
        if not objects:
            raise McpError("model_info returned no objects")
        obj = objects[0]

        # 3. Pre-flight printability check
        analysis = call_tool(
            client,
            "analyze_printability",
            {
                "models": [str(model_path)],
                "preset": args.preset,
                "material": args.material,
            },
        )

        # 4. Rank orientations (exercise progress notifications in stdio mode)
        orient_token = "orient-1" if use_stdio else None
        orient = call_tool(
            client,
            "find_orientation",
            {
                "models": [str(model_path)],
                "preset": args.preset,
                "material": args.material,
                "goal": "balanced",
                "top_n": 3,
            },
            progress_token=orient_token,
        )
        orientations = orient.get("orientations") or []
        if not orientations:
            raise McpError("find_orientation returned no orientations")
        best = orientations[0]
        best_rotate = best["rotate"]

        if best_rotate == [0, 0, 0]:
            need_supports = bool(analysis.get("supports_recommended"))
        else:
            need_supports = float(best.get("overhang_area_mm2", 0.0)) > 1.0
        shared_settings: Dict[str, Any] = {}
        if need_supports:
            shared_settings["enable_support"] = True

        # 5. Compare 0.12 / 0.20 / 0.28 variants
        compare_token = "compare-1" if use_stdio else None
        variants_spec = [
            {"name": "0.12 Fine", "settings": {"layer_height": 0.12, **shared_settings}},
            {"name": "0.20 Standard", "settings": {"layer_height": 0.20, **shared_settings}},
            {"name": "0.28 Draft", "settings": {"layer_height": 0.28, **shared_settings}},
        ]
        compared = call_tool(
            client,
            "compare_settings",
            {
                "models": [str(model_path)],
                "preset": args.preset,
                "material": args.material,
                "rotate": best_rotate,
                "variants": variants_spec,
            },
            progress_token=compare_token,
        )

        # 6. Render toolpath preview PNG at 0.20 Standard settings
        preview_path = out_dir / "preview.png"
        preview_settings = {"layer_height": 0.20, **shared_settings}
        preview = call_tool(
            client,
            "render_preview",
            {
                "models": [str(model_path)],
                "preset": args.preset,
                "material": args.material,
                "rotate": best_rotate,
                "settings": preview_settings,
                "view": "isometric",
                "output": str(preview_path),
                "overwrite": True,
            },
        )

        # 7. Slice final G-code at 0.20 Standard settings
        gcode_path = out_dir / f"{model_path.stem}.gcode"
        sliced = call_tool(
            client,
            "slice",
            {
                "models": [str(model_path)],
                "preset": args.preset,
                "material": args.material,
                "rotate": best_rotate,
                "settings": preview_settings,
                "output": str(gcode_path),
                "overwrite": True,
            },
        )

        # 8. Validate generated G-code against preset bed bounds
        check_args: Dict[str, Any] = {"file": str(gcode_path)}
        if args.preset in PRESET_BEDS:
            check_args["bed"] = PRESET_BEDS[args.preset]
        checked = call_tool(client, "check_gcode", check_args)

        # Structured summary report
        print("\n=== MakoSlicer Autonomous Workflow Report ===")
        print(f"Transport:     {'stdio' if use_stdio else args.http}")
        print(f"Protocol:      {init_res.get('protocolVersion')}")
        print(f"Prompts ({len(prompt_names)}):   {', '.join(str(p) for p in prompt_names)}")
        print(f"Resources ({len(resource_uris)}): {', '.join(str(r) for r in resource_uris)}")
        print(
            f"Model:         {obj['name']} | {obj['size_mm']} mm | "
            f"{obj['volume_cm3']} cm3 | {obj['triangles']} tris | closed={obj['closed']}"
        )
        print(
            f"Printability:  fits_bed={analysis['fits_bed']} | "
            f"islands={analysis['floating_island_count']} | "
            f"overhang={analysis['overhang_area_mm2']} mm2 | "
            f"bridge={analysis['bridge_area_mm2']} mm2 | "
            f"supports_recommended={analysis['supports_recommended']}"
        )
        print(
            f"Best Orient:   #{best['rank']} {best['label']} rotate={best_rotate} | "
            f"score={best['score']} | contact={best['bed_contact_area_mm2']} mm2 | "
            f"overhang={best['overhang_area_mm2']} mm2"
        )
        print(f"Supports:      {'enabled' if need_supports else 'disabled'}")
        print("\nSettings Comparison:")
        print(f"  {'Variant':<16} {'Layers':>7} {'Time':>12} {'Filament(g)':>12} {'Cost':>8}")
        for v in compared.get("variants", []):
            if "error" in v:
                print(f"  {v.get('name', '?'):<16} ERROR: {v['error']}")
            else:
                print(
                    f"  {v.get('name', '?'):<16} {v['layers']:>7} {v['print_time']:>12} "
                    f"{v['filament_g']:>12.2f} {v.get('cost', 0.0):>8.2f}"
                )
        print(
            f"\nPreview:       {preview.get('file', preview_path)} | "
            f"{preview['width']}x{preview['height']} | {preview['segments_drawn']} segments | "
            f"{preview['bytes']} bytes"
        )
        print(
            f"G-code:        {sliced['file']} | {sliced['layers']} layers | "
            f"{sliced['print_time']} | {sliced['filament_g']} g ({sliced['filament_m']} m)"
        )
        if sliced.get("warnings"):
            print(f"Slice Warnings: {'; '.join(sliced['warnings'])}")
        print(
            f"G-code Check:  ok={checked['ok']} | lines={checked['lines']} | "
            f"layers={checked['layers']} | max_flow={checked['max_flow_mm3s']} mm3/s"
        )
        print(f"Progress Evts: {len(client.progress_events)}")

        if not checked.get("ok"):
            problems = checked.get("problems") or ["unknown check_gcode failure"]
            print(f"Check failed: {'; '.join(problems)}", file=sys.stderr)
            return 1
        return 0
    finally:
        client.close()


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run an autonomous 3D-printing workflow against MakoSlicer MCP."
    )
    parser.add_argument("--model", required=True, help="Path to input model (.stl, .3mf, .obj)")
    parser.add_argument("--out-dir", required=True, help="Directory for preview.png and output G-code")
    parser.add_argument("--makoslicer", default="./makoslicer", help="Path to makoslicer binary (stdio mode)")
    parser.add_argument("--http", default=None, help="Optional Streamable HTTP MCP URL (e.g. http://127.0.0.1:7374/mcp)")
    parser.add_argument("--token", default=None, help="Optional Bearer token for --http (or MAKOSLICER_MCP_TOKEN)")
    parser.add_argument("--preset", default="Generic Klipper 250", help="Built-in printer preset name")
    parser.add_argument("--material", default="PLA", help="Built-in material preset name")
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    try:
        return run_workflow(args)
    except McpError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
