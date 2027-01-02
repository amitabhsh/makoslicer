# Changes

## Unreleased

- **End-to-end `prepare_print` MCP tool & `makoslicer prepare` CLI subcommand**:
  - Added single-call automated print preparation: initial DFM printability analysis (`before`), optional uniform `--fit-bed` / `fit_bed` scaling (refused for `objects` plates), automatic orientation search (`--goal` / `goal`, skipped with `--no-orient` / `auto_orient: false`, explicit `rotate`, or `objects` plates), post-orientation re-analysis (`after`), automatic `enable_support` and `outer_only` brim when recommended (`--no-supports`, `--no-brim`), slicing, G-code self-check (`gcode_check`), default 300×300 PNG thumbnail when writing output (`--no-thumbnail` / `thumbnail`, `thumbnail_size`), and optional inline PNG preview (`return_preview` in MCP).
  - Supports dry-run mode when `-o` / `output` is omitted (compatible with `--read-only`, while `output` is refused in `--read-only`), and emits 5-step stdio `notifications/progress` updates when `progressToken` is supplied.
- **Local profile discovery (`discover_profiles` MCP tool & `makoslicer profiles` CLI subcommand)**:
  - Scans explicit `--dir` / `dirs`, `--allow-dir` roots when sandboxed, or standard local OrcaSlicer, BambuStudio, and QIDIStudio profile directories for `.json` profiles (`machine`, `process`, `filament`), with multi-word case-insensitive search, `--kind` / `kind` filtering, `--limit` / `limit` (`1..200`, default `40`), and `--json`.
  - Enforces bounded traversal (max depth `4`, max `512` JSON files, max `1024` directories, max `256 KB` per file) and `--allow-dir` symlink escape / directory cycle protection. Updated MCP tool counts to **14** (**10** in `--read-only` mode, including `GET /health`).
- **Smart Klipper `PRINT_START` / `START_PRINT` macro handling**:
  - When `gcode_flavor` is `klipper` and `machine_start_gcode` (after placeholder expansion and `;` comment stripping) contains a line whose leading command token is `PRINT_START` or `START_PRINT` (case-insensitive), MakoSlicer skips prepending `M140`/`M104`/`M190`/`M109` and multi-extruder pre-heat commands so the Klipper macro controls heating order.
  - Non-Klipper flavors and Klipper start G-code without `PRINT_START` / `START_PRINT` (such as plain `G28` or commented `; PRINT_START`) continue to receive automatic preheating, and `makoslicer check` accepts Klipper macro files cleanly (`ok: true` with an informational note).

## 0.2.0

Agent-ready slicing release: 12 MCP tools, Streamable HTTP transport, filesystem sandboxing, pre-flight DFM analysis, orientation ranking, pure-Blood PNG/SVG toolpath previews, OrcaSlicer `inherits` resolution, multi-object plates, and embedded G-code thumbnails.

### Milestone 3B

- **Profile `inherits` resolution, `inspect_profile`, and `save_profile`**:
  - Added repeatable `--profile-dir DIR` CLI flag (`slice`, `analyze`, `orient`, `preview`, `calibrate`, `serve`) and `profile_dirs` MCP argument (`slice`, `compare_settings`, `calibrate`, `analyze_printability`, `find_orientation`, `render_preview`, `inspect_profile`, `save_profile`).
  - Resolves `inherits` chains deterministically (profile's own directory first, then `profile_dirs` in order; exact case-insensitive `<inherits>.json` leaf filename match then sorted `"name"` match; parent before child; shared ancestors applied once; cycle detection; max depth 16; `--allow-dir` sandbox enforcement on every directory and candidate). Reports `resolved_profiles`, `missing_inherits`, and `notes`.
  - Added `inspect_profile` (read-only) to inspect `effective_settings` (`only_changed` default `true`; `false` returns all 177 settings), `resolved_profiles`, `ignored_settings`, `missing_inherits`, `notes`, and `problems`.
  - Added `save_profile` (write tool, hidden and refused under `--read-only`) to atomically write resolved `.json` profiles with optional `name`, `overwrite` guard, `.json` check before `~/` expansion, and `--allow-dir` sandbox enforcement. Updated MCP tool counts to **12** (**8** in `--read-only` mode, including `GET /health`).
- **Per-object `objects` plates and 90° Z-rotation bed packing**:
  - Added `objects: [{path, copies?, rotate?, scale?, filament?, settings?}]` (mutually exclusive with `models`) on `slice`, `compare_settings`, `analyze_printability`, `render_preview`, and `convert_model`, supporting per-object `copies` (`1..200`, capped at 200 total across the plate), 1-based `filament` (`1..16`), `rotate`, `scale`, and validated per-object `settings`, keyed in `SessionCache`.
  - Added deterministic 90° Z-rotation fallback packing in `model.arrange` when unrotated shelves do not fit on the bed.
- **Goal-directed `compare_settings`**:
  - Added per-variant optional `name`, `variant`, `material`, `rotate`, `scale`, and optional `settings` (defaulting to `{}`), reusing the cached `Session` when `rotate`/`scale`/bed size are unchanged and building an isolated scene without mutating cache otherwise.
  - Added `sort_by` (`"input"`, `"print_seconds"`, `"filament_g"`, `"cost"`), `max_minutes`, `max_grams`, `within_budget` annotation on non-error variants, and `best_variant` (first qualifying variant or `null`).
- **Embedded G-code PNG thumbnails**:
  - Added `--thumbnail` CLI flag on `slice` and `calibrate` (300×300 isometric PNG) and MCP `thumbnail` (default `false`) + `thumbnail_size` (`96..512`, default `300`) arguments, emitting Klipper/Mainsail/Fluidd/PrusaSlicer `; thumbnail begin WxH LEN` ... `; thumbnail end` comment blocks and returning `thumbnail_bytes`.

### Milestone 3A and earlier

- Added `--allow-dir DIR` (repeatable) and `--read-only` sandbox flags to `makoslicer mcp`: startup canonicalization, symlink/traversal containment on reads and writes, and read-only enforcement (blocking file writes while keeping inline `render_preview`).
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
