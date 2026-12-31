# Changes

## Unreleased

- Added `--allow-dir DIR` (repeatable) and `--read-only` sandbox flags to `makoslicer mcp`: startup canonicalization, symlink/traversal containment on reads and writes, and read-only enforcement (exposing 7 tools and blocking file writes while keeping inline `render_preview`).
- Added MCP `prompts/list` & `prompts/get` (5 workflow prompts: `prepare-for-print`, `fix-printability`, `optimize-for-speed`, `optimize-for-strength`, `calibrate-filament`), `resources/list` & `resources/read` (4 `makoslicer://` JSON resources: `presets`, `variants`, `materials`, `settings`), and monotonic stdio `notifications/progress` for `compare_settings` and `find_orientation` when `progressToken` is supplied.
- Added Streamable HTTP transport (`makoslicer mcp --http HOST:PORT`, `--token SECRET` / `MAKOSLICER_MCP_TOKEN`) with `GET /health`, `POST /mcp`, DNS-rebinding `Origin`/`Host` validation, request limits, and mandatory Bearer auth on non-loopback binds.
- Added packaging and agent ecosystem files: `tools/install.sh`, `Dockerfile` + `.dockerignore`, `server.json`, `skills/makoslicer/SKILL.md`, and `examples/agent_workflow.py`.
- Added `analyze` CLI command and `analyze_printability` MCP tool for pre-flight printability checks without writing G-code: bed fit, floating islands, overhangs, bridges, bed adhesion, thin walls and typed setting recommendations.
- Added `orient` CLI command and `find_orientation` MCP tool to evaluate and rank build-plate orientations (`balanced`, `min_supports`, `max_adhesion`, `min_height`, `fastest`), slicing top fitting candidates by default or ranking by geometry alone with `--no-slice` / `evaluate_slice: false`.
- Added `preview` CLI command and `render_preview` MCP tool to render sliced toolpaths as PNG or SVG across `isometric`, `layer`, `top`, `front` and `side` views with per-role legend metadata; in MCP, returns an inline `image/png` content block by default (capped at `1024x1024` pixels when returned inline).
- Shared the 3-entry MCP session cache across `analyze_printability`, `render_preview`, `slice` and `compare_settings` (reporting `reused` slicing stages), and added `lstat`-based symlink and special-file overwrite guards on tool file outputs.
- Added MCP tools `calibrate` (self-checked before writing) and `convert_model` (with optional `repair` to drop degenerate/duplicate triangles and unify winding on unsound meshes).
- Added built-in process variants (`0.12 Fine`, `0.20 Standard`, `0.28 Draft`) and material presets (`PLA`, `PETG`, `ABS`, `ASA`, `TPU`) via `--variant` / `--material` and MCP arguments, applied in order: `preset`, `variant`, `material`, `profiles`, `settings`.
- Added `cost`, `filament_g_by_tool`, `filament_mm_by_tool`, `by_role` (seconds per extrusion role), `warnings` and `ignored_settings` to slice/calibrate JSON output (and `compare_settings` in MCP), and `variants`/`materials` to `list_settings` and `settings --json`.
- Added `--json` output to `info`, `check`, `settings`, `convert` and `calibrate` (with no kind, listing kinds and default ranges).
- Extended `check` / `check_gcode` to flag missing or zero/negative feed rates (`F`), extruding while retracted, and volumetric flow spikes above 40 mm³/s, and report `max_flow_mm3s`.
- Added `~/` path expansion using `HOME` in MCP (checked after file extension validation) and a 3-entry cross-request LRU session cache keyed by model path, file metadata, transform, copies and bed size.

## 0.1.0

The first release.

- Slices STL, 3MF and OBJ models into G-code for Klipper, Marlin and RepRapFirmware printers.
- Works headless from the command line, as an MCP server for AI assistants, and in the browser with a live preview.
- Reads OrcaSlicer's JSON profiles, and names what it doesn't support.
- 25 infill patterns, walls of variable width, tree and straight supports, adaptive layers, several filaments with a prime tower, and six calibration prints.
- Its G-code was tested in simulation, not on a printer.
