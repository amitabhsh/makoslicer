---
name: makoslicer
description: Slice 3D models (STL, 3MF, OBJ) into G-code, analyze printability, rank build-plate orientations, render toolpath previews, compare settings, and validate G-code using MakoSlicer CLI or MCP.
---

# MakoSlicer Agent Skill

Use MakoSlicer (`makoslicer`) as a fast, deterministic, headless 3D-printing slicer over MCP (`makoslicer mcp`) or CLI (`makoslicer <command>`).

## Autonomous 3D Printing Workflow

### Fast Single-Call Path (`prepare_print` + `discover_profiles`)

For standard end-to-end print preparation, start by discovering any local OrcaSlicer, BambuStudio, or QIDIStudio profiles and then call `prepare_print`:

1. **`discover_profiles`** — Locate local `.json` machine/process/filament profiles (`search`, `kind`, `dirs`, `limit`) without hunting for paths; pass results to `profiles` and `profile_dirs`.
2. **`prepare_print`** — Runs initial DFM printability analysis (`before`), optional uniform `fit_bed` scaling (for `models`), `auto_orient`, post-orientation re-analysis (`after`), `auto_supports`, `auto_brim`, slicing, `gcode_check`, optional embedded PNG `thumbnail`, and optional inline PNG preview (`return_preview: true`) in one call. Omit `output` for a dry-run (also works under `--read-only`).

### Step-by-Step Inspection & Tuning Workflow

When exploring variants, per-object `objects` plates, or manual adjustments step by step:

1. **`model_info`** — Inspect dimensions (`size_mm`), `volume_cm3`, `triangles`, and mesh soundness (`closed`, `open_edges`). If the mesh has open edges or needs scaling/merging/arranging, optionally run `convert_model` with `repair: true`.
2. **`analyze_printability`** — Run pre-flight DFM checks without writing G-code: `fits_bed`, `floating_islands`, `overhang_area_mm2`, `bridge_area_mm2`, `max_bridge_span_mm`, `stability_ratio`, `thin_wall_layers`, and typed `recommendations` with `suggested_settings`.
3. **`find_orientation`** — Evaluate candidate build-plate rotations (`goal`: `balanced`, `min_supports`, `max_adhesion`, `min_height`, or `fastest`) and select the top-ranked `rotate: [rx, ry, rz]`.
4. **`compare_settings`** — Slice up to 100 setting variants in memory (no files written) using the chosen `rotate` and target `preset` / `variant` / `material`. Supports per-variant `variant`, `material`, `rotate`, `scale`, and `settings`, `sort_by` (`input`, `print_seconds`, `filament_g`, `cost`), `max_minutes`/`max_grams` budgets (`within_budget` and `best_variant`), `print_time`, `filament_g`, `cost`, `by_role`, and `warnings`.
5. **`render_preview`** — Render sliced toolpaths (`isometric`, `layer`, `top`, `front`, or `side`) as an inline PNG (up to 1024x1024) or a `.png`/`.svg` file on disk (`output`) to inspect walls, infill, bridges, and supports.
6. **`slice`** — Generate the `.gcode` file with explicit `preset`, `variant`, `material`, `profiles` (plus `profile_dirs` for `inherits`), `rotate`, and `settings` (or per-object `objects` plates and optional `thumbnail: true`). Keep `overwrite: false` unless the user asks to replace an existing file. (For `klipper` profiles calling `PRINT_START` or `START_PRINT`, MakoSlicer skips prepending `M140`/`M104`/`M190`/`M109` so the macro owns heating order.)
7. **`check_gcode`** — Validate the generated G-code against the printer's `bed: [X, Y, Z]` bounds, heating waits, feed rates, retracted extrusion checks, volumetric flow spikes (> 40 mm3/s), placeholders, and temperature limits. Verify `ok: true` (Klipper macro files report `ok: true` with an informational `notes` entry).

---

## MCP Cheat Sheet

### Tools (14)

| Tool | Purpose | Writes file? |
|---|---|---|
| `prepare_print` | Single-call DFM analysis, optional `fit_bed`, `auto_orient`, `auto_supports`, `auto_brim`, slice, `gcode_check`, optional PNG `thumbnail` & `return_preview` | Optional (`output`) |
| `discover_profiles` | Scan explicit, `--allow-dir`, or standard OrcaSlicer/BambuStudio/QIDIStudio profile folders for `.json` profiles | No |
| `model_info` | Size, volume, triangles, and `closed` / `open_edges` for 1–50 models (`.stl`, `.3mf`, `.obj`) | No |
| `analyze_printability` | Bed fit, floating islands, overhangs, bridges, stability/adhesion, thin walls, recommendations (`models` or `objects`) | No |
| `find_orientation` | Rank candidate `[rx, ry, rz]` orientations by geometry + optional slicing (`evaluate_slice`) | No |
| `render_preview` | Render toolpaths to inline PNG or `.png` / `.svg` file with layer range and role `legend` (`models` or `objects`) | Optional (`output`) |
| `list_settings` | Search 177 settings by `search` / `category`, or list printers, variants, and materials | No |
| `compare_settings` | Compare 1–100 `variants` (`variant`/`material`/`rotate`/`scale`/`settings`, `sort_by`, `max_minutes`/`max_grams`, `best_variant`) | No |
| `slice` | Slice `models` or per-object `objects` plates and write self-checked G-code (`.gcode`, `.gco`, `.gc`, `.g`), with optional PNG `thumbnail` | Yes |
| `check_gcode` | Validate any `.gcode` file for bounds (`bed`), heating, feed rates, retractions, flow spikes | No |
| `calibrate` | Write a self-checked calibration print (`temperature`, `flow`, `pressure-advance`, `max-flow`, `retraction`, `tolerance`), with optional PNG `thumbnail` | Yes |
| `convert_model` | Transform, copy, arrange, optionally `repair`, and export `models` or `objects` as one `.stl` or `.3mf` | Yes |
| `inspect_profile` | Resolve `preset`, `variant`, `material`, `profiles` (with `inherits` via `profile_dirs`), and `settings` without writing files | No |
| `save_profile` | Resolve `preset`, `variant`, `material`, `profiles` (with `inherits` via `profile_dirs`), and `settings`, and write a combined `.json` profile | Yes |

Passing `--read-only` exposes **10 read-only tools** (omitting `slice`, `calibrate`, `convert_model`, and `save_profile`) and blocks `render_preview` and `prepare_print` when `output` is supplied (dry-run `prepare_print` without `output` stays enabled).

### Prompts (5)

| Prompt | Use when |
|---|---|
| `prepare-for-print` | Guiding a model from inspection through orientation, preview, slicing, and G-code verification |
| `fix-printability` | Resolving `analyze_printability` issues (floating islands, overhangs, long bridges, low bed adhesion) |
| `optimize-for-speed` | Reducing print time via orientation, `0.28 Draft` / thicker layers, infill, and speed settings |
| `optimize-for-strength` | Increasing part strength (`wall_loops`, infill pattern/density, orientation along load paths) |
| `calibrate-filament` | Generating a sequence of `calibrate` prints (`temperature`, `flow`, `pressure-advance`, `retraction`, `max-flow`, `tolerance`) |

### Resources (4)

| URI | Contents |
|---|---|
| `makoslicer://presets` | Built-in generic printer presets and dimensions |
| `makoslicer://variants` | Built-in process variants (`0.12 Fine`, `0.20 Standard`, `0.28 Draft`) |
| `makoslicer://materials` | Built-in filament presets (`PLA`, `PETG`, `ABS`, `ASA`, `TPU`) |
| `makoslicer://settings` | Full schema/metadata catalog of all 177 slicing settings |

### Settings Precedence & Built-ins

Settings are applied in order (**later wins**):

```text
preset  ->  variant  ->  material  ->  profiles  ->  settings
```

- **Built-in printers (`preset`)**: `Generic Marlin 220` (220x220x250), `Generic Klipper 250` (250x250x250), `Generic Klipper 350` (350x350x340)
- **Built-in variants (`variant`)**: `0.12 Fine`, `0.20 Standard`, `0.28 Draft`
- **Built-in materials (`material`)**: `PLA`, `PETG`, `ABS`, `ASA`, `TPU`

---

## CLI Cheat Sheet

Every command below supports `--json` for machine-readable output:

```sh
makoslicer info model.stl --json
makoslicer profiles "voron" --kind machine --json
makoslicer prepare model.stl --preset "Generic Klipper 250" --material PLA -o model.gcode --json   # omit -o for dry-run
makoslicer analyze model.stl --preset "Generic Klipper 250" --material PLA --json
makoslicer orient model.stl --goal balanced --top 5 --json        # add --no-slice for geometry-only ranking
makoslicer preview model.stl -o preview.png --view isometric --width 640 --height 480 --json
makoslicer settings [TEXT] --json
makoslicer slice model.stl -o model.gcode --preset "Generic Klipper 250" --variant "0.20 Standard" --material PLA -p profile.json --profile-dir ./profiles -s layer_height=0.2 --rotate 90,0,0 --thumbnail --json
makoslicer calibrate temperature --from 215 --to 195 --step 5 -o temp.gcode --thumbnail --json
makoslicer convert a.stl b.stl --copies 2 -o plate.3mf --json
makoslicer check model.gcode --bed 250,250,250 --json
```

### MCP Server Mode (`makoslicer mcp`)

```sh
# Standard stdio MCP server
makoslicer mcp

# Sandboxed stdio server (restrict paths + block file writes)
makoslicer mcp --allow-dir /work/models --allow-dir /work/out --read-only

# Streamable HTTP MCP server (loopback)
makoslicer mcp --http 127.0.0.1:7374 --allow-dir /work

# Streamable HTTP MCP server on non-loopback interface (requires token)
makoslicer mcp --http 0.0.0.0:7374 --token "$MAKOSLICER_MCP_TOKEN" --allow-dir /work
```

---

## Safety Rules

- **Never talks to a printer.** MakoSlicer only generates and checks files; it cannot upload, start, pause, or stop prints. Remind users to review start/end G-code and watch first prints closely.
- **Ask for printer and material first.** Before producing final G-code meant for a real print, ask the user for their printer (`preset` or OrcaSlicer JSON profiles) and filament (`material` or filament profile) rather than silently assuming defaults.
- **Surface every warning, ignored key, and missing parent.** Always relay all items in `warnings`, `ignored_settings`, and `missing_inherits` to the user. A profile key that MakoSlicer does not support is skipped without failing the slice.
- **Sandbox untrusted or shared environments.** Pass `--allow-dir DIR` (repeatable) to restrict filesystem reads/writes to approved directories (including `profile_dirs` and `inherits` parent lookups), and `--read-only` when agents should only inspect, analyze, orient, compare, inspect profiles, or check G-code without writing files.
- **Protect HTTP endpoints.** Never bind `--http` to a non-loopback address (such as `0.0.0.0`) without `--token` or `MAKOSLICER_MCP_TOKEN`.

---

## Troubleshooting

| Symptom | Cause & Fix |
|---|---|
| **Missing bed fit** (`fits_bed: false`, `reaches over the edge`, `too tall`, `do not fit beside each other`) | Verify `--preset` / `bed_size_x` / `bed_size_y` / `printable_height`, run `find_orientation`, reduce `copies`, or lower `scale`. |
| **Floating islands** (`floating_island_count > 0` or mid-air warning) | Run `find_orientation` to eliminate overhangs/islands, or set `enable_support: true` (e.g., `support_type: "tree(auto)"`). |
| **High flow spikes** (`check_gcode` flags `> 40 mm3/s` or high `max_flow_mm3s`) | Lower print speeds (`outer_wall_speed`, `sparse_infill_speed`), lower `layer_height`, or set `filament_max_volumetric_speed`. |
| **Overwrite guard** (`... exists already` or symlink/special-file refusal) | Choose a new output path, or set `overwrite: true` only when the user intends to replace an existing regular file. Symlinks and special files are never overwritten. |
| **Sandbox denials** (`--allow-dir` or `--read-only` error) | Use paths inside directories passed to `--allow-dir`, or restart without `--read-only` when file generation (`slice`, `calibrate`, `convert_model`, `save_profile`, `render_preview` with `output`) is required. |
