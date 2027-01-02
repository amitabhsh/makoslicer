# MakoSlicer for AI assistants (MCP)

`makoslicer mcp` lets an AI assistant slice for you. It is a [Model Context Protocol](https://modelcontextprotocol.io) server that talks over standard input and output by default, or over Streamable HTTP with `--http`. It also supports `--allow-dir` directory sandboxing and `--read-only` mode. Your assistant's app starts it, or you can run it as a local/containerized HTTP service.

Other ways to use MakoSlicer: [HEADLESS.md](HEADLESS.md) (command line) and [UI.md](UI.md) (preview in the browser). All settings are listed in [SETTINGS.md](SETTINGS.md).

## Contents

- [What it does and doesn't do](#what-it-does-and-doesnt-do)
- [Setup](#setup)
- [Check it by hand](#check-it-by-hand)
- [The fourteen tools](#the-fourteen-tools)
- [Prompts](#prompts)
- [Resources](#resources)
- [Progress notifications](#progress-notifications)
- [Sandbox and read-only flags](#sandbox-and-read-only-flags)
- [Streamable HTTP transport](#streamable-http-transport)
- [Agent ecosystem and distribution](#agent-ecosystem-and-distribution)
- [How errors come back](#how-errors-come-back)
- [What to ask your assistant](#what-to-ask-your-assistant)
- [Protocol versions](#protocol-versions)
- [Safety](#safety)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)
- [Python client example](#python-client-example)

## What it does and doesn't do

It gives the assistant fourteen tools:

| Tool | What it does | Writes a file? |
|---|---|---|
| `prepare_print` | single-call print prep: initial DFM analysis, optional `fit_bed`, auto-orientation, re-analysis, auto-supports, auto-brim, slice, self-check, optional thumbnail and inline preview | optional (`output`) |
| `discover_profiles` | scan explicit, sandboxed, or standard OrcaSlicer/BambuStudio/QIDIStudio profile folders for JSON profiles | no |
| `model_info` | size, volume and triangles of a model; is the surface closed? | no |
| `analyze_printability` | bed fit, floating islands, overhangs, bridges, bed adhesion, thin walls and setting recommendations | no |
| `find_orientation` | evaluate and rank build-plate orientations by geometry and optional slicing | no |
| `render_preview` | render sliced toolpaths as an inline PNG image or a `.png` / `.svg` file with role legend | optional (`output`) |
| `list_settings` | find settings, printer presets, process variants and materials | no |
| `compare_settings` | time, filament, cost and role breakdown for up to 100 variants with sorting and budgets | no |
| `slice` | make a G-code file (with optional embedded PNG thumbnail) | yes |
| `check_gcode` | look for mistakes in a G-code file from any slicer | no |
| `calibrate` | make a G-code test print (temperature, flow, pressure advance, max flow, retraction, tolerance) with optional PNG thumbnail | yes |
| `convert_model` | combine, transform, optionally repair and save models as one STL or 3MF file | yes |
| `inspect_profile` | resolve `preset`, `variant`, `material`, `profiles` (`inherits` + `profile_dirs`), and `settings` without writing files | no |
| `save_profile` | resolve settings/profiles and atomically write a combined `.json` profile | yes |

It does not:

- **Talk to a printer.** It cannot upload, start or stop a print. You move the file to the printer yourself.
- **Use the network.** We traced a `slice` and a `compare_settings` call with `strace` on Linux: no network system calls. Your assistant's app is a separate program and normally does use the network. It sees everything the tools reply.
- **Judge print quality.** `check_gcode` looks for a short list of mistakes only.

MakoSlicer has not driven a real printer yet (see the [README](../README.md)). Watch first prints closely.

The printer settings start from a generic Marlin printer with a 250 mm bed. Name your printer preset, or give your profiles, before you print a file.

## Setup

First [download or build](../README.md#install) `makoslicer`. Then find its full path:

```sh
cd /folder/with/makoslicer && echo "$PWD/makoslicer"
```

**The path in a config must be absolute**, such as `/home/you/makoslicer/makoslicer`. The examples use that one; put yours.

> **What was tested.** We tested the server with the official MCP Python SDK (1.30.0 and 2.4.1) and by piping messages into it. We did **not** test it inside Claude Code, Claude Desktop, Cursor, VS Code or Codex. Their config formats below come from their documentation, read on 29 December 2026.

### Claude Code

```sh
claude mcp add --transport stdio --scope user makoslicer -- /home/you/makoslicer/makoslicer mcp
claude mcp list
```

`--scope user` makes it available in all your projects. Inside a session, `/mcp` shows whether it is connected. To share it with a project, put this in `.mcp.json` at the project root (or use `--scope project`):

```json
{
  "mcpServers": {
    "makoslicer": { "command": "/home/you/makoslicer/makoslicer", "args": ["mcp"] }
  }
}
```

Source: [Claude Code MCP docs](https://code.claude.com/docs/en/mcp).

### Claude Desktop

In the Claude menu in the system menu bar, choose Settings, then Developer, then Edit Config. On macOS the file is `~/Library/Application Support/Claude/claude_desktop_config.json`. Add:

```json
{
  "mcpServers": {
    "makoslicer": { "command": "/home/you/makoslicer/makoslicer", "args": ["mcp"] }
  }
}
```

On a Mac the path looks like `/Users/you/makoslicer/makoslicer`. Quit Claude Desktop completely and open it again. Logs are in `~/Library/Logs/Claude`.

Source: [Connect to local MCP servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

### Any other MCP client

Most clients take some form of this. The key names differ, so check your client's documentation.

```json
{
  "mcpServers": {
    "makoslicer": {
      "type": "stdio",
      "command": "/home/you/makoslicer/makoslicer",
      "args": ["mcp"]
    }
  }
}
```

### Cursor

Put the JSON above in `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project). Source: [cursor.com/docs/mcp](https://cursor.com/docs/mcp), which redirected to docs.grok.com when we read it.

### VS Code (Copilot)

Put the JSON above in `~/.copilot/mcp-config.json`, and add `"tools": ["*"]` to the `makoslicer` entry. A workspace `.mcp.json` also works if the experimental setting `chat.mcp.workspaceRootConfig.enabled` is on. Older setups used `.vscode/mcp.json` with a `servers` key. Source: [MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration).

### Codex

```sh
codex mcp add makoslicer -- /home/you/makoslicer/makoslicer mcp
```

Or in `~/.codex/config.toml`:

```toml
[mcp_servers.makoslicer]
command = "/home/you/makoslicer/makoslicer"
args = ["mcp"]
tool_timeout_sec = 600
```

Codex stops a tool call after 60 seconds unless you raise `tool_timeout_sec`. A large comparison can take longer (see [Limits](#limits)). Source: [Codex MCP docs](https://learn.chatgpt.com/docs/extend/mcp).

## Check it by hand

The server reads one JSON message per line and writes one reply per line. In a folder with a model (here `cube20.stl`, a 20 mm cube):

```sh
printf '%s\n' \
 '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"hand","version":"1"}}}' \
 '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
 '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"model_info","arguments":{"models":["cube20.stl"]}}}' \
 | /home/you/makoslicer/makoslicer mcp
```

Two replies come back. The notification gets none. Then the input ends and the server exits.

```text
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{},"prompts":{},"resources":{}},"serverInfo":{"name":"makoslicer","title":"MakoSlicer","version":"0.2.0"},"instructions":"MakoSlicer turns 3D models (STL, 3MF, OBJ) into G-code. …"}}
{"jsonrpc":"2.0","id":2,"result":{"content":[{"type":"text","text":"{\"objects\":[{\"file\":\"cube20.stl\",\"name\":\"cube20\",\"size_mm\":[20.00,20.00,20.00],\"volume_cm3\":8.00,\"triangles\":12,\"closed\":true,\"open_edges\":0}]}"}],"structuredContent":{"objects":[{"file":"cube20.stl","name":"cube20","size_mm":[20.00,20.00,20.00],"volume_cm3":8.00,"triangles\":12,\"closed\":true,\"open_edges\":0}]},"isError":false}}
```

## The fourteen tools

A call is a `tools/call` request:

```json
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"model_info","arguments":{"models":["/tmp/doc-mcp/prints/benchy.stl"]}}}
```

A successful reply holds the same object twice: as text in `content`, and as JSON in `structuredContent`:

```json
{"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"{\"objects\":[…]}"}],"structuredContent":{"objects":[…]},"isError":false}}
```

Below, each example shows the call's `params` and the reply's `structuredContent`. They are from real runs, with `…` where shortened. Times such as `slicing_ms` will differ on your machine.

Relative paths are resolved from the folder the server was started in. Your client chooses that folder, so use absolute paths. A leading `~/` is expanded using `HOME` (if `HOME` is unset or empty, the call fails). File name extensions are checked **before** `~/` expansion, so a path such as `~/.zshrc` is refused before it is looked up.

### discover_profiles

Scans explicit `dirs`, sandboxed `--allow-dir` roots (when `dirs` is omitted under `--allow-dir`), or standard OS local slicer profile folders (`OrcaSlicer`, `BambuStudio`, `QIDIStudio` when unsandboxed) for JSON slicer profiles, returning metadata ready to pass to `profiles` and `profile_dirs`.

| Argument | Type | Meaning |
|---|---|---|
| `dirs` | list of paths, optional (`minItems: 1`) | directories to scan; defaults to `--allow-dir` roots if sandboxed, else standard local slicer folders |
| `search` | text, optional | multi-word case-insensitive filter; every whitespace-separated token must match across `name`, `inherits`, `kind`, raw `type`, or `path` |
| `kind` | text, optional | `"machine"`, `"process"`, or `"filament"` |
| `limit` | whole number, optional | maximum profiles to return (`1` to `200`, default `40`) |

**Bounded scan and sandbox behavior:**
- Scans deterministically in sorted entry order up to a maximum depth of `4` subdirectories (skipping depth `5`), at most `512` `.json` files (and `1024` directories), and `256 KB` (`262,144` bytes) per `.json` file.
- When `--allow-dir` is active, every explicit directory, subdirectory, and `.json` file is canonicalized and checked against allowed roots; symlinks escaping allowed directories are rejected/skipped, and directory cycles are prevented.

```json
{"name":"discover_profiles","arguments":{"dirs":["/tmp/doc_m4_profiles"],"search":"voron"}}
```

```json
{"profiles":[{"name":"0.20mm Standard @Voron","kind":"process","inherits":"0.20mm Base","path":"/private/tmp/doc_m4_profiles/sub/standard.json","dir":"/private/tmp/doc_m4_profiles/sub"},{"name":"Voron 2.4 350","kind":"machine","inherits":"","path":"/private/tmp/doc_m4_profiles/voron.json","dir":"/private/tmp/doc_m4_profiles"}],"total":2,"searched_dirs":["/private/tmp/doc_m4_profiles"],"truncated":false}
```

### prepare_print

Runs a single-call end-to-end print-preparation pipeline: initial DFM printability analysis (`before`), optional uniform `fit_bed` scaling, automatic orientation (`auto_orient`), post-orientation re-analysis (`after`), automatic supports (`auto_supports`), automatic `outer_only` brim (`auto_brim`), slicing, G-code self-check (`gcode_check`), optional PNG thumbnail embedding, and optional inline preview PNG.

Takes the shared arguments (`models` or `objects`, `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `scale`, `rotate`, `copies`, `settings`), plus:

| Argument | Type | Meaning |
|---|---|---|
| `goal` | text | orientation optimization goal: `balanced` (default), `min_supports`, `max_adhesion`, `min_height`, or `fastest` |
| `auto_orient` | true or false | search and apply a better orientation when `models` are given without explicit `rotate`. Default `true` |
| `auto_supports` | true or false | enable `enable_support` automatically when post-orientation analysis recommends it and `enable_support` was not set. Default `true` |
| `auto_brim` | true or false | enable `brim_type: "outer_only"` automatically when post-orientation analysis recommends a brim and `brim_type` was not set (or `raft_layers > 0`). Default `true` |
| `fit_bed` | true or false | uniformly scale `models` down when they exceed the build volume. Default `false` (refused with `objects` plates) |
| `output` | path | optional `.gcode` / `.gco` / `.gc` / `.g` file to write. Omit for a dry-run (`dry_run: true`, `file: null`) compatible with `--read-only` |
| `overwrite` | true or false | replace an existing regular output file. Default `false` |
| `thumbnail` | true or false | embed a PNG thumbnail in the G-code header. Defaults to `true` when `output` is given, `false` for dry-run |
| `thumbnail_size` | whole number | thumbnail width and height in pixels (`96` to `512`). Default `300` |
| `return_preview` | true or false | render a 640×480 isometric PNG preview and return it as an inline MCP image content block. Default `false` |

In `--read-only` mode, `prepare_print` remains available for dry-runs (without `output`, including `return_preview: true`); passing `output` is refused (`isError: true`). Combining `fit_bed: true` with an `objects` plate is also refused. Before writing `output`, `prepare_print` runs `check_gcode` against the configured bed; if any problem is found, no file is written.

```json
{"name":"prepare_print","arguments":{
  "models":["models/tee.stl"],
  "preset":"Generic Klipper 250",
  "material":"PLA",
  "output":"/tmp/tee_mcp_prep.gcode",
  "overwrite":true}}
```

```json
{"dry_run":false,"file":"/tmp/tee_mcp_prep.gcode","decisions":[{"step":"orient","action":"rotated","reason":"Rotated to [90,0,0] (rotate X +90) for goal balanced (score 91.87, overhang 0.00 mm2, bed contact 1664.04 mm2)."},{"step":"supports","action":"kept","reason":"No supports needed (0 floating islands, overhang area 0.00 mm2)."},{"step":"brim","action":"kept","reason":"Bed contact (1664.04 mm2) and stability (0.33) are sufficient without a brim."}],"applied_overrides":{"rotate":[90,0,0],"scale":1,"settings":{}},"before":{"fits_bed":true,"floating_island_count":0,"overhang_area_mm2":2200.0,"bed_contact_area_mm2":194.04,"stability_ratio":6.12,"supports_recommended":true,"brim_recommended":true},"after":{"fits_bed":true,"floating_island_count":0,"overhang_area_mm2":0.0,"bed_contact_area_mm2":1664.04,"stability_ratio":0.33,"supports_recommended":false,"brim_recommended":false},"print_seconds":1619,"print_time":"27 min","filament_g":15.39,"filament_m":5.16,"layers":100,"cost":0.31,"filament_g_by_tool":[15.39],"filament_mm_by_tool":[5158.88],"by_role":{"Outer wall":338.95,"Inner wall":221.91,"Sparse infill":544.39,"Solid infill":178.09,"Top surface":49.66,"Bottom surface":80.0,"Internal bridge":80.15},"warnings":[],"ignored_settings":[],"resolved_profiles":[],"thumbnail_bytes":7146,"gcode_check":{"ok":true,"problems":[],"notes":[],"max_flow_mm3s":15.05},"slicing_ms":52}
```

When `return_preview` is `true`, `result.content` also includes `{"type":"image","data":"<base64>","mimeType":"image/png"}` alongside the `structuredContent` summary.

### model_info

| Argument | Type | Meaning |
|---|---|---|
| `models` | list of paths, required, 1 to 50 | `.stl`, `.3mf` or `.obj` files |

```json
{"name":"model_info","arguments":{"models":["/tmp/doc-mcp/prints/benchy.stl"]}}
```

```json
{"objects":[{"file":"/tmp/doc-mcp/prints/benchy.stl","name":"benchy","size_mm":[60.00,31.00,48.00],"volume_cm3":15.55,"triangles":225154,"closed":true,"open_edges":0}]}
```

### list_settings

| Argument | Type | Meaning |
|---|---|---|
| `search` | text, optional | words that must all occur in a setting's name, label, category or help; case doesn't matter |
| `category` | text, optional | `Printer`, `Quality`, `Strength`, `Speed`, `Support`, `Other` or `Filament` |

At most 40 settings come back. `total` says how many matched.

With no arguments you get the categories, printer presets, process variants and materials:

```json
{"name":"list_settings","arguments":{}}
```

```json
{"categories":["Printer","Quality","Strength","Speed","Support","Other","Filament"],"printers":["Generic Marlin 220","Generic Klipper 250","Generic Klipper 350"],"variants":["0.12 Fine","0.20 Standard","0.28 Draft"],"materials":["PLA","PETG","ABS","ASA","TPU"],"total":177}
```

```json
{"name":"list_settings","arguments":{"search":"support angle"}}
```

```json
{"settings":[{"key":"support_threshold_angle","type":"number","unit":"°","category":"Support","label":"Support angle","help":"Surfaces flatter than this angle from level get support, in degrees.","default":"30","min":0.0000,"max":90.0000,"step":1.0000,"choices":[]},{"key":"tree_support_branch_angle",…}],"total":2}
```

### Arguments shared by compare_settings, slice, analyze_printability and render_preview

| Argument | Type | Meaning and limits |
|---|---|---|
| `models` | list of paths | `.stl`, `.3mf`, `.obj`. Several are arranged on one bed (mutually exclusive with `objects`) |
| `objects` | list of 1 to 200 objects | per-object plate specification (`[{path, copies?, rotate?, scale?, filament?, settings?}]`); mutually exclusive with `models` |
| `preset` | text | a printer name from `list_settings` |
| `variant` | text | a process variant from `list_settings` (`0.12 Fine`, `0.20 Standard`, `0.28 Draft`) |
| `material` | text | a material preset from `list_settings` (`PLA`, `PETG`, `ABS`, `ASA`, `TPU`) |
| `profiles` | list of paths | `.json` profiles, MakoSlicer's or OrcaSlicer's. Unsupported setting names are returned in `ignored_settings`; resolved chains are returned in `resolved_profiles` |
| `profile_dirs` | list of paths | directories searched for `inherits` parent profiles (also accepted by `calibrate`, `find_orientation`, `inspect_profile`, `save_profile`) |
| `scale` | number | above 0, up to 1000. Default 1 (`models` mode only) |
| `rotate` | list of 3 numbers | degrees about X, Y, Z (`models` mode only) |
| `copies` | whole number | 1 to 200 of each model. Default 1 (`models` mode only) |
| `settings` | object | names and values (text, number, true or false), such as `{"layer_height": 0.12, "sparse_infill_density": "30%"}` |

Settings apply in this order: `preset`, `variant`, `material`, `profiles`, `settings`. Later ones win.

**Per-object `objects` plates:** Each item in `objects` requires `path` (`.stl`, `.3mf`, `.obj`) and accepts optional `copies` (`1..200`, capped at `200` total copies across the plate), `rotate` (`[rx, ry, rz]` degrees), `scale` (`> 0` up to `1000`), `filament` (1-based extruder `1..16`, mapped to 0-based tool index), and `settings` (validated per-object setting overrides). You cannot combine `objects` with `models` or top-level `scale`/`rotate`/`copies`. Plate packing arranges objects in shelves on the bed and automatically tries deterministic 90° Z-rotation strategies if unrotated shelves do not fit; all plate details are keyed into the session cache.

**Profile `inherits` resolution:** When a profile has an `inherits` field, MakoSlicer searches deterministically: first the profile's own directory, then each directory in `profile_dirs` in the order given. In each directory it checks for an exact `<inherits>.json` leaf filename match (case-insensitive) and then scans `.json` files in sorted filename order for a matching `"name"` field. Parents are applied before children, shared ancestors are applied once, cycles fail cleanly, inheritance depth is capped at 16 levels, and `--allow-dir` sandboxing is enforced on every search directory and candidate file. When profiles resolve, `resolved_profiles` lists the canonical paths applied; missing parents are reported in `notes` (and `missing_inherits` on `inspect_profile` / `save_profile`).

### compare_settings

Takes the shared arguments, plus:

| Argument | Type | Meaning |
|---|---|---|
| `variants` | list, required, 1 to 100 | each is `{"name": text?, "variant": text?, "material": text?, "rotate": [rx,ry,rz]?, "scale": number?, "settings": object?}` (`settings` defaults to `{}`) |
| `sort_by` | text | `"input"` (default, preserves request order), `"print_seconds"`, `"filament_g"`, or `"cost"` (ascending; failed variants sort last) |
| `max_minutes` | number > 0 | optional maximum print time budget in minutes |
| `max_grams` | number > 0 | optional maximum filament mass budget in grams |

Each variant overrides the base setup in memory without writing files. Variants that keep the same `rotate`, `scale`, and bed size reuse the cached `Session` (`reused` stages); variants that change `rotate`, `scale`, or bed size slice an isolated transformed scene without mutating the cache. When `max_minutes` or `max_grams` is given, each non-error variant gets `"within_budget": true|false`; when `sort_by` is not `"input"` or a budget is set, the top-level reply includes `"best_variant"` (the name of the first qualifying variant, or `null` if none qualify).

```json
{"name":"compare_settings","arguments":{
  "models":["models/tee.stl"],
  "preset":"Generic Klipper 250",
  "material":"PLA",
  "sort_by":"print_seconds",
  "max_minutes":35,
  "max_grams":16,
  "variants":[
    {"name":"upright 0.20","variant":"0.20 Standard"},
    {"name":"flat X90 0.20","variant":"0.20 Standard","rotate":[90,0,0]},
    {"name":"flat X90 0.28","variant":"0.28 Draft","rotate":[90,0,0]},
    {"name":"scaled 1.2x","variant":"0.20 Standard","rotate":[90,0,0],"scale":1.2}]}}
```

```json
{"variants":[{"name":"flat X90 0.28","print_seconds":1201,"print_time":"20 min","filament_g":13.79,"filament_m":4.62,"layers":71,"cost":0.28,"filament_g_by_tool":[13.79],"filament_mm_by_tool":[4622.58],"by_role":{"Outer wall":207.88,"Inner wall":198.96,"Sparse infill":305.0,"Solid infill":160.42,"Top surface":49.22,"Bottom surface":83.87,"Internal bridge":84.28},"warnings":[],"within_budget":true},{"name":"flat X90 0.20","print_seconds":1619,"print_time":"27 min","filament_g":15.39,"filament_m":5.16,"layers":100,"cost":0.31,"filament_g_by_tool":[15.39],"filament_mm_by_tool":[5158.88],"by_role":{"Outer wall":338.95,"Inner wall":221.91,"Sparse infill":544.39,"Solid infill":178.09,"Top surface":49.66,"Bottom surface":80.0,"Internal bridge":80.15},"warnings":[],"within_budget":true},{"name":"scaled 1.2x","print_seconds":2364,"print_time":"39 min","filament_g":23.91,"filament_m":8.02,"layers":120,"cost":0.48,"filament_g_by_tool":[23.91],"filament_mm_by_tool":[8018.16],"by_role":{"Outer wall":478.74,"Inner wall":312.21,"Sparse infill":914.09,"Solid infill":241.22,"Top surface":70.46,"Bottom surface":107.96,"Internal bridge":117.82},"warnings":[],"within_budget":false},{"name":"upright 0.20","print_seconds":3159,"print_time":"53 min","filament_g":15.51,"filament_m":5.2,"layers":300,"cost":0.31,"filament_g_by_tool":[15.51],"filament_mm_by_tool":[5198.95],"by_role":{"Outer wall":335.77,"Inner wall":764.14,"Overhang wall":17.19,"Sparse infill":1241.45,"Solid infill":218.57,"Top surface":67.18,"Bottom surface":9.55,"Bridge":178.26,"Internal bridge":119.53},"warnings":[],"within_budget":false}],"best_variant":"flat X90 0.28","notes":[],"ignored_settings":[],"slicing_ms":11}
```

A bad setting spoils only its own variant. It has `error` instead of numbers, so check for it.

### slice

The shared arguments, plus:

| Argument | Type | Meaning |
|---|---|---|
| `output` | path, required | must end in `.gcode`, `.gco`, `.gc` or `.g`. The folder must exist |
| `overwrite` | true or false | replace an existing file. Default false |
| `thumbnail` | true or false | embed a Klipper/Mainsail/Fluidd/PrusaSlicer `; thumbnail begin WxH LEN` ... `; thumbnail end` PNG comment header. Default false |
| `thumbnail_size` | whole number | thumbnail width and height in pixels (`96` to `512`). Default `300` |

When `thumbnail` is `true`, the reply also includes `thumbnail_bytes` (the raw PNG size in bytes). Example with an `objects` plate and a 128×128 thumbnail:

```json
{"name":"slice","arguments":{
  "objects":[
    {"path":"models/cube20.stl","copies":2,"filament":1,"settings":{"wall_loops":3}},
    {"path":"models/tee.stl","rotate":[90,0,0],"scale":0.5,"filament":2}],
  "preset":"Generic Klipper 250",
  "material":"PLA",
  "output":"/tmp/doc_m3b/plate_thumb.gcode",
  "overwrite":true,
  "thumbnail":true,
  "thumbnail_size":128}}
```

```json
{"file":"/private/tmp/doc_m3b/plate_thumb.gcode","print_seconds":1351,"print_time":"23 min","filament_g":11.18,"filament_m":3.75,"layers":100,"cost":0.22,"filament_g_by_tool":[8.12,3.06],"filament_mm_by_tool":[2722.85,1025.91],"by_role":{"Outer wall":261.94,"Inner wall":287.79,"Sparse infill":345.65,"Solid infill":130.56,"Top surface":34.39,"Bottom surface":55.26,"Internal bridge":52.31},"warnings":[],"ignored_settings":[],"thumbnail_bytes":3242,"slicing_ms":17}
```

And with `profiles` (for example `proc.json` holding `layer_height`, an unknown key `made_up_setting`, and an invalid value for `brim_type`):

```json
{"file":"/private/tmp/tmp/cube.gcode","print_seconds":842,"print_time":"14 min","filament_g":3.50,"filament_m":1.17,"layers":100,"cost":0.07,"filament_g_by_tool":[3.50],"filament_mm_by_tool":[1172.40],"by_role":{"Outer wall":83.60,"Inner wall":203.32,"Sparse infill":401.63,"Solid infill":39.28,"Top surface":11.41,"Bottom surface":17.07,"Internal bridge":19.01},"warnings":["/tmp/m1doc-test/proc.json: 1 settings read, 2 not supported"],"ignored_settings":["made_up_setting","brim_type"],"resolved_profiles":["/private/tmp/m1doc-test/proc.json"],"slicing_ms":11}
```

**Read the warnings, `ignored_settings` and `resolved_profiles`.** A file is written even when there are warnings or ignored settings.

### check_gcode

| Argument | Type | Meaning |
|---|---|---|
| `file` | path, required | `.gcode`, `.gco`, `.gc` or `.g` |
| `bed` | list of 3 numbers above 0 | width, depth, height in mm. Without it, the room is not checked |

It reports: nothing printed; printing without waiting for the nozzle; extruding with no feed rate (`F`) set or with a zero or negative feed rate; extruding while the filament is still retracted; moves above 40 mm³/s volumetric flow (assuming 1.75 mm filament); unfilled placeholders; printed lines below the bed; printing off the bed or too high (with `bed`); nozzle above 320 °C; bed above 130 °C. It also reports `max_flow_mm3s`. If the file calls a firmware macro such as `PRINT_START`, a missing heat wait or missing initial feed rate is a note, not a problem.

```json
{"name":"check_gcode","arguments":{"file":"/tmp/m1doc-test/cube.gcode","bed":[100,100,250]}}
```

```json
{"ok":false,"problems":["It prints from X 115.21 to 134.79 and Y 115.21 to 134.79, which is off a bed of 100.00 x 100.00 mm."],"notes":[],"lines":6576,"layers":100,"filament_m":1.17,"max_flow_mm3s":15.00,"printed_mm":{"from":[115.21,115.21,0.20],"to":[134.79,134.79,20.00]},"nozzle_degrees":[220.00],"bed_degrees":[55.00],"bed_checked":true}
```

```json
{"name":"check_gcode","arguments":{"file":"/tmp/m1doc-test/bad.gcode","bed":[250,250,250]}}
```

```json
{"ok":false,"problems":["1 extruding moves have no feed rate (F) set.","1 extruding moves started while the filament was still retracted.","1 moves exceed 40 mm3/s volumetric flow (peak 693.29 mm3/s)."],"notes":[],"lines":8,"layers":1,"filament_m":0.05,"max_flow_mm3s":693.29,"printed_mm":{"from":[0.00,0.00,0.20],"to":[200.00,10.00,0.20]},"nozzle_degrees":[210.00],"bed_degrees":[60.00],"bed_checked":true}
```

`"ok": true` means none of the checks above failed. It does not mean the print will succeed.

### calibrate

Writes a calibration test print as G-code. Before writing, it runs the `check_gcode` review against the configured bed; if any check fails, no file is written.

| Argument | Type | Meaning |
|---|---|---|
| `kind` | text, required | `temperature`, `flow`, `pressure-advance`, `max-flow`, `retraction` or `tolerance` |
| `from` | number | first value to try (defaults to the kind's usual range) |
| `to` | number | last value to try |
| `step` | number above 0 | difference between values |
| `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `settings` | | same meaning and order as `slice`: `preset`, `variant`, `material`, `profiles`, `settings` |
| `output` | path, required | must end in `.gcode`, `.gco`, `.gc` or `.g`. The folder must exist |
| `overwrite` | true or false | replace an existing file. Default false |
| `thumbnail` | true or false | embed a PNG preview thumbnail in the G-code header. Default false |
| `thumbnail_size` | whole number | thumbnail width and height in pixels (`96` to `512`). Default `300` |

```json
{"name":"calibrate","arguments":{
  "kind":"flow",
  "from":0.95,
  "to":1.05,
  "step":0.05,
  "preset":"Generic Klipper 250",
  "material":"PLA",
  "output":"/tmp/doc_m3b/flow_thumb.gcode",
  "overwrite":true,
  "thumbnail":true,
  "thumbnail_size":96}}
```

```json
{"file":"/private/tmp/doc_m3b/flow_thumb.gcode","kind":"flow","from":0.95,"to":1.05,"step":0.05,"print_seconds":439,"print_time":"7 min","filament_g":3.92,"filament_m":1.32,"layers":6,"cost":0.08,"filament_g_by_tool":[3.92],"filament_mm_by_tool":[1315.2],"by_role":{"Outer wall":27.87,"Inner wall":18.93,"Solid infill":192.87,"Top surface":75.63,"Bottom surface":104.3},"warnings":[],"ignored_settings":[],"thumbnail_bytes":1423,"slicing_ms":4}
```

### convert_model

Writes one or more models—transformed, copied and optionally arranged and repaired—as a single `.stl` or `.3mf` file.

| Argument | Type | Meaning |
|---|---|---|
| `models` | list of paths, 1 to 50 | `.stl`, `.3mf` or `.obj` files (mutually exclusive with `objects`) |
| `objects` | list of 1 to 200 objects | per-object plate specification (`[{path, copies?, rotate?, scale?, filament?, settings?}]`); mutually exclusive with `models` |
| `output` | path, required | must end in `.stl` or `.3mf`. The folder must exist |
| `overwrite` | true or false | replace an existing file. Default false |
| `repair` | true or false | drop degenerate or duplicate triangles and unify winding on unsound meshes. Default false |
| `scale` | number | above 0, up to 1000. Default 1 (`models` mode only) |
| `rotate` | list of 3 numbers | degrees about X, Y, Z (`models` mode only) |
| `copies` | whole number | 1 to 200 of each model. Default 1 (`models` mode only) |
| `arrange` | true or false | stand the models on the plate beside each other. Default true |

```json
{"name":"convert_model","arguments":{
  "objects":[
    {"path":"models/cube20.stl","copies":2,"filament":1},
    {"path":"models/tee.stl","rotate":[90,0,0],"scale":0.5,"filament":2}],
  "output":"/tmp/doc_m3b/plate_obj.3mf",
  "overwrite":true}}
```

```json
{"file":"/private/tmp/doc_m3b/plate_obj.3mf","objects":3,"triangles":52,"bytes":4360,"repaired":[],"open_edges_before":0,"open_edges_after":0,"notes":[]}
```

Note that `convert_model` notes when per-object `settings` are omitted from `.stl`/`.3mf` output or per-object `filament` indices are omitted from `.stl` output. With `repair: true`, `repaired` names each unsound object that was repaired.

### inspect_profile

Resolves `preset`, `variant`, `material`, `profiles` (including `inherits` chains searched via `profile_dirs`), and `settings`, returning effective settings and diagnostics without writing files.

| Argument | Type | Meaning |
|---|---|---|
| `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `settings` | | same meaning and order as `slice` |
| `only_changed` | true or false | omit settings matching built-in defaults. Default `true` (`false` returns all 177 settings) |

```json
{"name":"inspect_profile","arguments":{
  "preset":"Generic Klipper 250",
  "profiles":["/tmp/doc_m3b/profiles/fast_part.json"],
  "profile_dirs":["/tmp/doc_m3b/extra_profiles"],
  "settings":{"brim_type":"outer_only"}}}
```

```json
{"ok":true,"effective_settings":{"printer_model":"Generic Klipper 250","gcode_flavor":"klipper","machine_max_acceleration_x":"5000","machine_max_acceleration_y":"5000","wall_loops":"3","sparse_infill_density":"25%","outer_wall_speed":"140","brim_type":"outer_only","nozzle_temperature":"215"},"resolved_profiles":["/private/tmp/doc_m3b/extra_profiles/base_pla.json","/private/tmp/doc_m3b/profiles/fast_part.json"],"ignored_settings":[],"missing_inherits":[],"notes":[],"problems":[]}
```

When an `inherits` parent cannot be found, it is listed in `missing_inherits` and `notes`:

```json
{"ok":true,"effective_settings":{"layer_height":"0.16",…},"resolved_profiles":["/private/tmp/doc_m3b/profiles/orphan.json"],"ignored_settings":[],"missing_inherits":["Missing Parent"],"notes":["/tmp/doc_m3b/profiles/orphan.json inherits \"Missing Parent\", which was not found in its directory or profile_dirs."],"problems":[]}
```

### save_profile

Resolves `preset`, `variant`, `material`, `profiles` (including `inherits` chains via `profile_dirs`), and `settings`, and writes the combined profile JSON atomically to disk. Disabled and hidden in `--read-only` mode.

| Argument | Type | Meaning |
|---|---|---|
| `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `settings` | | same meaning and order as `slice` |
| `output` | path, required | must end in `.json` (checked before `~/` expansion; enforced by `--allow-dir`). The folder must exist |
| `overwrite` | true or false | replace an existing regular file. Default `false` |
| `name` | text | optional profile name written as the top-level `"name"` field |

```json
{"name":"save_profile","arguments":{
  "preset":"Generic Klipper 250",
  "profiles":["/tmp/doc_m3b/profiles/fast_part.json"],
  "profile_dirs":["/tmp/doc_m3b/extra_profiles"],
  "name":"My Fast PLA",
  "output":"/tmp/doc_m3b/saved_profile.json",
  "overwrite":true}}
```

```json
{"file":"/private/tmp/doc_m3b/saved_profile.json","name":"My Fast PLA","bytes":5637,"resolved_profiles":["/private/tmp/doc_m3b/extra_profiles/base_pla.json","/private/tmp/doc_m3b/profiles/fast_part.json"],"ignored_settings":[],"missing_inherits":[],"notes":[],"problems":[],"ok":true}
```

### analyze_printability

Runs pre-flight design-for-manufacturing checks without writing G-code: bed fit, floating islands, overhangs, bridges, bed adhesion, thin walls and actionable setting recommendations. Shares the session cache with `slice`, `compare_settings` and `render_preview`, and reports any reused slicing stages in `reused`.

Takes the shared arguments (`models` or `objects`, `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `scale`, `rotate`, `copies`, `settings`).

```json
{"name":"analyze_printability","arguments":{"models":["/path/to/models/cube20.stl"]}}
```

```json
{"objects":[{"name":"cube20","open_edges":0,"repaired":false,"size_mm":[20.00,20.00,20.00],"volume_cm3":8.00,"triangles":12,"fits_bed":true,"fit_reason":""}],"fits_bed":true,"fit_reason":"","layers":100,"bed_contact_area_mm2":392.04,"height_mm":20.00,"min_footprint_span_mm":19.80,"stability_ratio":1.01,"brim_recommended":false,"floating_island_count":0,"floating_islands":[],"overhang_area_mm2":0.00,"overhang_layers":0,"worst_overhang_z_mm":0.00,"steepest_overhang_deg":0.00,"supports_recommended":false,"bridge_area_mm2":0.00,"bridge_layers":0,"max_bridge_span_mm":0.00,"thin_wall_layers":0,"dropped_area_mm2":0.00,"recommendations":[],"reused":[],"notes":[],"ignored_settings":[],"analysis_ms":1}
```

On a model with overhangs, low bed contact and floating islands:

```json
{"name":"analyze_printability","arguments":{"models":["/path/to/models/shark.stl"]}}
```

```json
{"objects":[{"name":"shark","open_edges":0,"repaired":false,"size_mm":[159.00,60.00,46.00],"volume_cm3":76.02,"triangles":100060,"fits_bed":true,"fit_reason":""}],"fits_bed":true,"fit_reason":"","layers":230,"bed_contact_area_mm2":1586.66,"height_mm":46.00,"min_footprint_span_mm":14.43,"stability_ratio":3.19,"brim_recommended":true,"floating_island_count":2,"floating_islands":[{"layer":10,"z_mm":2.00,"area_mm2":48.00},{"layer":10,"z_mm":2.00,"area_mm2":48.00}],"overhang_area_mm2":666.68,"overhang_layers":5,"worst_overhang_z_mm":8.00,"steepest_overhang_deg":90.00,"supports_recommended":true,"bridge_area_mm2":296.79,"bridge_layers":2,"max_bridge_span_mm":23.33,"thin_wall_layers":0,"dropped_area_mm2":0.00,"recommendations":[{"issue":"floating_islands","severity":"error","message":"Found 2 floating island(s) starting in mid-air without support.","suggested_settings":{"enable_support":true}},{"issue":"overhangs","severity":"warning","message":"Detected 666.7 mm² of overhang (steepest 90.0°) without supports enabled.","suggested_settings":{"enable_support":true,"support_type":"tree(auto)"}},{"issue":"low_bed_adhesion","severity":"warning","message":"Low bed contact (1586.7 mm²) for a 46.0 mm tall print. Add a brim to improve adhesion.","suggested_settings":{"brim_type":"outer_only","brim_width":5}},{"issue":"long_bridges","severity":"warning","message":"Longest bridge spans 23.3 mm, which may sag without support or slower bridge speed.","suggested_settings":{"enable_support":true}}],"reused":[],"notes":[],"ignored_settings":[],"analysis_ms":38}
```

### find_orientation

Evaluates and ranks candidate build-plate orientations for overhangs, bed contact area, height and stability. By default (`evaluate_slice: true`), it slices the top fitting candidates to report exact `print_seconds`, `print_time`, `filament_g`, `support_g`, `layers` and `warnings`.

Takes `models`, `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `scale`, `copies` and `settings` (no `rotate`, since it searches orientations), plus:

| Argument | Type | Meaning |
|---|---|---|
| `goal` | text | `balanced` (default), `min_supports`, `max_adhesion`, `min_height` or `fastest` |
| `top_n` | whole number | 1 to 12 ranked orientations to return. Default 5 |
| `candidates` | list of `[rx, ry, rz]` | 1 to 24 custom degree triples instead of auto-generated candidates |
| `evaluate_slice` | true or false | slice top fitting candidates for exact print time, filament and support mass. Default true |

```json
{"name":"find_orientation","arguments":{"models":["/path/to/models/tee.stl"]}}
```

```json
{"goal":"balanced","orientations":[{"rank":1,"rotate":[90,0,0],"label":"rotate X +90","fits_bed":true,"bed_contact_area_mm2":1664.04,"overhang_area_mm2":0.00,"height_mm":20.00,"stability_ratio":0.33,"score":91.87,"sliced":true,"print_seconds":1610,"print_time":"27 min","filament_g":15.39,"support_g":0.00,"layers":100,"warnings":[]},{"rank":2,"rotate":[-90,0,0],"label":"rotate X -90","fits_bed":true,"bed_contact_area_mm2":1664.04,"overhang_area_mm2":0.00,"height_mm":20.00,"stability_ratio":0.33,"score":91.87,"sliced":true,"print_seconds":1592,"print_time":"27 min","filament_g":15.26,"support_g":0.00,"layers":100,"warnings":[]},{"rank":3,"rotate":[180,0,0],"label":"upside down (-Z up)","fits_bed":true,"bed_contact_area_mm2":2372.04,"overhang_area_mm2":0.00,"height_mm":60.00,"stability_ratio":3.03,"score":90.60,"sliced":true,"print_seconds":3052,"print_time":"51 min","filament_g":15.49,"support_g":0.00,"layers":300,"warnings":[]},{"rank":4,"rotate":[0,90,0],"label":"rotate Y +90","fits_bed":true,"bed_contact_area_mm2":194.04,"overhang_area_mm2":1000.00,"height_mm":120.00,"stability_ratio":12.24,"score":24.55,"sliced":true,"print_seconds":5592,"print_time":"1 h 33 min","filament_g":18.46,"support_g":3.85,"layers":600,"warnings":[]},{"rank":5,"rotate":[0,-90,0],"label":"rotate Y -90","fits_bed":true,"bed_contact_area_mm2":194.04,"overhang_area_mm2":1000.00,"height_mm":120.00,"stability_ratio":12.24,"score":24.54,"sliced":false}],"notes":[],"ignored_settings":[],"orient_ms":28}
```

### render_preview

Renders sliced toolpaths to a PNG image (returned inline by default) or writes a `.png` or `.svg` file to disk, with layer range and per-role color legend metadata. Shares the session cache with `slice`, `compare_settings` and `analyze_printability`.

Takes the shared arguments (`models` or `objects`, `preset`, `variant`, `material`, `profiles`, `profile_dirs`, `scale`, `rotate`, `copies`, `settings`), plus:

| Argument | Type | Meaning |
|---|---|---|
| `view` | text | `isometric` (default), `layer`, `top`, `front` or `side` |
| `width` | whole number | 128 to 1600 pixels. Default 640 |
| `height` | whole number | 128 to 1600 pixels. Default 480 |
| `layer` | whole number | 0 or greater; single layer index for `layer` view |
| `z_mm` | number | 0 or greater; height in mm for `layer` view |
| `layer_from` | whole number | 0 or greater; first layer index to render |
| `layer_to` | whole number | 0 or greater; last layer index to render |
| `layer_max` | whole number | alias for `layer_to`; cannot be combined with `layer_to` |
| `output` | path | optional `.png` or `.svg` file to write. The folder must exist |
| `overwrite` | true or false | replace an existing file. Default false |
| `return_image` | true or false | return the PNG as an MCP image content block. Defaults to `true` when `output` is omitted, `false` when `output` is given |

When `return_image` is `true`:
- `width` and `height` are each capped at `1024` pixels (larger sizes require passing `output` with `return_image: false`).
- `result.content` holds two items: the JSON metadata as a `text` block, followed by `{"type":"image","data":"<base64>","mimeType":"image/png"}`, alongside `structuredContent`.
- When `output` is given, its extension (`.png` or `.svg`) is checked before `~/` expansion, existing files require `overwrite: true`, and non-ordinary files (such as symlinks or directories) are never overwritten.

```json
{"name":"render_preview","arguments":{"models":["/path/to/models/tee.stl"],"view":"isometric"}}
```

```json
{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"{\"view\":\"isometric\",\"width\":640,\"height\":480,\"layer_from\":0,\"layer_to\":299,\"total_layers\":300,\"segments_drawn\":12651,\"bytes\":17918,\"legend\":{\"Outer wall\":{\"color\":\"#f08a24\",\"segments\":1198},…},\"reused\":[\"cut\",\"walls\",\"surfaces\"],\"notes\":[],\"ignored_settings\":[],\"render_ms\":26}"},{"type":"image","data":"<base64 23892 chars>","mimeType":"image/png"}],"structuredContent":{"view":"isometric","width":640,"height":480,"layer_from":0,"layer_to":299,"total_layers":300,"segments_drawn":12651,"bytes":17918,"legend":{"Outer wall":{"color":"#f08a24","segments":1198},"Inner wall":{"color":"#e8c547","segments":1198},"Overhang wall":{"color":"#3f6fe0","segments":12},"Sparse infill":{"color":"#b5473a","segments":6398},"Solid infill":{"color":"#9a62c7","segments":2814},"Top surface":{"color":"#e2527a","segments":255},"Bottom surface":{"color":"#5b8c5a","segments":76},"Bridge":{"color":"#54b4e4","segments":190},"Internal bridge":{"color":"#8fa8c9","segments":510}},"reused":["cut","walls","surfaces"],"notes":[],"ignored_settings":[],"render_ms":26},"isError":false}}
```

Saving a file to disk omits the inline image block and adds `file` to `structuredContent`:

```json
{"name":"render_preview","arguments":{"models":["/path/to/models/shark.stl"],"output":"/private/tmp/m2doc/mcp_shark.png","overwrite":true}}
```

```json
{"file":"/private/tmp/m2doc/mcp_shark.png","view":"isometric","width":640,"height":480,"layer_from":0,"layer_to":229,"total_layers":230,"segments_drawn":85713,"bytes":31541,"legend":{"Outer wall":{"color":"#f08a24","segments":18646},"Inner wall":{"color":"#e8c547","segments":19306},"Overhang wall":{"color":"#3f6fe0","segments":808},"Sparse infill":{"color":"#b5473a","segments":16659},"Solid infill":{"color":"#9a62c7","segments":27448},"Top surface":{"color":"#e2527a","segments":285},"Bottom surface":{"color":"#5b8c5a","segments":495},"Bridge":{"color":"#54b4e4","segments":246},"Internal bridge":{"color":"#8fa8c9","segments":1820}},"reused":[],"notes":[],"ignored_settings":[],"render_ms":124}
```

## Prompts

`prompts/list` returns five built-in workflow prompts, and `prompts/get` expands one into a user message with concrete tool steps. All prompt arguments are strings.

| Prompt | Required arguments | Optional arguments |
|---|---|---|
| `prepare-for-print` | `model` | `printer`, `material` |
| `fix-printability` | `model` | `printer` |
| `optimize-for-speed` | `model` | `max_minutes`, `printer`, `material` |
| `optimize-for-strength` | `model` | `printer`, `material` |
| `calibrate-filament` | `material` | `printer` |

Passing an unknown prompt name, a non-string argument value, or a missing or blank required argument returns JSON-RPC error `-32602`.

## Resources

`resources/list` exposes four read-only `makoslicer://` resources, and `resources/read` returns them with `mimeType: "application/json"`.

| URI | Contents |
|---|---|
| `makoslicer://presets` | All 3 built-in printer presets (`bed_size_mm`, `gcode_flavor`, `nozzle_diameter_mm`, speed, acceleration and jerk limits) |
| `makoslicer://variants` | All 3 process variants (`0.12 Fine`, `0.20 Standard`, `0.28 Draft`) and their setting overrides |
| `makoslicer://materials` | All 5 material presets (`PLA`, `PETG`, `ABS`, `ASA`, `TPU`) and their setting overrides |
| `makoslicer://settings` | Full schema catalog of all 177 settings (`categories`, `total`, `settings`) |

Requesting any other URI returns JSON-RPC error `-32002` (`"Resource not found"`) with `data.uri` naming the requested URI.

## Progress notifications

When a `tools/call` request includes `params._meta.progressToken` (a string or number) over stdio, MakoSlicer emits monotonic `notifications/progress` messages to stdout before the final reply:

- `compare_settings`: once after each variant finishes (`1..N` of `N`).
- `find_orientation`: once after geometry ranking (`1` of `1 + S`), then once after each sliced candidate (`2..1 + S`).
- `prepare_print`: across its 5 pipeline stages (`1..5` of `5`).

If `progressToken` is omitted, no progress notifications are emitted. In Streamable HTTP mode (`--http`), progress notifications are suppressed because each `POST /mcp` returns a single JSON response.

## Sandbox and read-only flags

```sh
makoslicer mcp --allow-dir /work/models --allow-dir /work/out --read-only
```

- **`--allow-dir DIR`** (repeatable): canonicalizes each directory at startup (`~` and `~/` expand from `HOME`) and fails immediately if any path is empty, missing, unresolvable or not a directory.
  - File extension checks still run **before** `~/` expansion and directory checks, so disallowed extensions (such as `~/.zshrc`) fail on extension first.
  - Reads resolve symlinks and reject `..` traversal, sibling prefix matches (for example `/work/allow2` when only `/work/allow` is allowed), and symlinks whose targets lie outside the allowed directories. This applies to `profile_dirs`, every candidate profile scanned during `inherits` resolution, and `discover_profiles` scans (`dirs` and subdirectories) as well.
  - Writes canonicalize the parent directory, reject writes through symlinked directories outside allowed roots, refuse live or dangling symlinks, and never overwrite non-ordinary files.
- **`--read-only`**: `tools/list` exposes 10 tools (omitting `slice`, `calibrate`, `convert_model` and `save_profile`). `tools/call` refuses those four tools, refuses `render_preview` when `output` is given, and refuses `prepare_print` when `output` is given (`isError: true`). Dry-run `prepare_print` (without `output`, including `return_preview: true`), `discover_profiles`, inline `render_preview` (PNG base64 with no file written), and `inspect_profile` remain enabled.

## Streamable HTTP transport

```sh
makoslicer mcp --http 127.0.0.1:7374 --allow-dir /work
makoslicer mcp --http 0.0.0.0:7374 --token "$MAKOSLICER_MCP_TOKEN" --allow-dir /work --read-only
```

- **Bind address (`--http HOST:PORT`)**: supports `127.0.0.1:7374`, `localhost:7374`, `:7374`, `[::1]:7374`, `0.0.0.0:7374`, `[::]:7374`, and other valid IPv4/IPv6 `HOST:PORT` pairs.
- **Authentication (`--token SECRET` or `MAKOSLICER_MCP_TOKEN`)**: required when binding to a non-loopback address (startup refuses non-loopback binds without a non-empty token). Passing `--token` without `--http` is also refused at startup.
- **Endpoints**:
  - `GET /health`: returns `200 OK` with `{"ok":true,"server":"makoslicer","version":"0.2.0","read_only":false,"sandboxed":false,"tools":14}` (`tools` is `10` with `--read-only`). Other methods return `405` with `Allow: GET`.
  - `POST /mcp`: accepts one JSON-RPC message (`Content-Type: application/json`) and returns `200 OK` with a JSON-RPC reply, or `202 Accepted` with an empty body for notifications.
- **HTTP status checks**:
  - `401` (`WWW-Authenticate: Bearer`) when a token is configured and `Authorization: Bearer ...` is missing or mismatches (constant-time comparison).
  - `403` when `Origin` is not empty or a matching loopback HTTP origin (`http://127.0.0.1:PORT`, `http://localhost:PORT`, `http://[::1]:PORT`), or when a loopback listener receives a non-loopback `Host` header.
  - `400` on malformed request lines, invalid UTF-8, `Transfer-Encoding` (send `Content-Length`), invalid/duplicate `Content-Length`, or missing `Host` on non-loopback binds; `404` on unknown paths; `405` with `Allow` on wrong methods; `413` above 16,000,000-byte bodies; `415` on non-JSON `Content-Type`; `431` above 65,536-byte headers.
- Combines cleanly with `--allow-dir` and `--read-only`.

## Agent ecosystem and distribution

- [tools/install.sh](../tools/install.sh): POSIX release installer with `--version`, `--dir`, `--repo` and `--dry-run`, SHA-256 verification, and MCP registration snippets for Claude Code, Codex, Claude Desktop and Cursor.
- [Dockerfile](../Dockerfile): multi-stage container image pinning Blood `0.0.26` with SHA-256 verification and a non-root runtime user for CLI and `--http` MCP deployments.
- [skills/makoslicer/SKILL.md](../skills/makoslicer/SKILL.md): agent skill documenting the print-prep workflows (`prepare_print`, `discover_profiles`, and step-by-step tools), all 14 tools, 5 prompts, 4 resources and safety rules.
- [server.json](../server.json): MCP server registry metadata (`io.github.amitabhsh/makoslicer`).
- [examples/agent_workflow.py](../examples/agent_workflow.py): Python 3 standard-library workflow client supporting both stdio (`--makoslicer`) and Streamable HTTP (`--http`, `--token`).

## How errors come back

There are two kinds.

**The tool could not do it.** You get a normal result with `isError: true` and a sentence the assistant can act on. There is no `structuredContent`.

```json
{"jsonrpc":"2.0","id":1,"result":{"content":[{"type":"text","text":"/tmp/doc-mcp/prints/benchy.gcode exists already. Choose another name, or set overwrite to true if the user wants it replaced."}],"isError":true}}
```

An unknown argument is refused, not ignored:

```text
There is no argument called colour. This tool takes models, preset, variant, material, profiles, scale, rotate, copies, settings, output, overwrite.
```

**The message itself is wrong.** You get a JSON-RPC `error`:

| Code | Message | Cause |
|---|---|---|
| -32700 | `That is not JSON.` | broken JSON, invalid UTF-8, very deep nesting, or a number too large such as `1e999` |
| -32600 | `A message has to be one JSON object.` | an array (batches are not supported) |
| -32600 | `The message has no method.` | |
| -32600 | `An id has to be text or a number.` | |
| -32600 | `The message is too long.` | over 16,000,000 bytes; the server then exits |
| -32601 | `There is no method called sampling/createMessage.` | unknown method (tools, prompts and resources are offered) |
| -32602 | `There is no tool called print.` | unknown tool, or invalid prompt/resource params |
| -32002 | `Resource not found` | unknown `makoslicer://` URI (includes `data.uri`) |
| -32022 | `Unsupported protocol version` | see [Protocol versions](#protocol-versions) |

## What to ask your assistant

These show the tools we expect an assistant to use. We did not test this with a real assistant, and it may choose differently.

| You say | Likely tools |
|---|---|
| "How big is `/home/you/models/benchy.stl`? Is it watertight?" | `model_info` |
| "Will `shark.stl` need supports or a brim before I slice it?" | `analyze_printability` |
| "Which way should I orient `tee.stl` to avoid supports and print faster?" | `find_orientation` |
| "Show me layer 114 and an isometric preview of `shark.stl`." | `render_preview` |
| "What setting controls the support angle?" | `list_settings` |
| "Is 0.12 mm much slower than 0.2 mm for this part? Don't write anything." | `compare_settings` |
| "Which infill density keeps this under 20 g?" | `compare_settings` |
| "Slice it for a Generic Marlin 220 with supports, and save it next to the model." | `list_settings`, `slice` |
| "Make four copies, turned 90 degrees, using my profiles `printer.json` and `pla.json`." | `slice` |
| "Check this G-code from my old slicer. My printer is 220 × 220 × 250." | `check_gcode` |
| "Write a PLA temperature tower from 210 to 195 °C." | `calibrate` |
| "Repair this broken STL and pack two copies onto a 3MF plate." | `convert_model` |

Give full paths. Say which printer and filament you have.

## Protocol versions

The server speaks both styles of MCP. Between requests, it keeps only an in-memory LRU session cache of the 3 most recently used scenes (keyed by resolved model path, file size/mtime/ctime/inode/device, scale, rotation, copies, per-object filament and per-object settings, and bed size). Repeated `slice`, `prepare_print`, `compare_settings`, `analyze_printability`, and `render_preview` calls for the same models and placing skip re-reading, placing, and cutting (and reuse unchanged slicing stages), and any change to a model file on disk invalidates its entry automatically.

- **2026-07-28.** There is no handshake. Each request names the version in `params._meta["io.modelcontextprotocol/protocolVersion"]`. `server/discover` lists what is supported. Results carry `resultType` and the server's name.
- **2025-11-25, 2025-06-18, 2025-03-26, 2024-11-05.** The client starts with `initialize`. If it asks for a version not in this list, the server answers `2025-11-25`.

Naming any other version in `_meta`, including an older one, is refused:

```json
{"jsonrpc":"2.0","id":1,"error":{"code":-32022,"message":"Unsupported protocol version","data":{"supported":["2026-07-28"],"requested":"2030-01-01"}}}
```

With the Python SDK 2.4.1, the default mode connected with `2026-07-28` and `mode='legacy'` with `2025-11-25`. SDK 1.30.0 connected with `2025-11-25`.

## Safety

### What the tools read and write

| Tool | Reads | Writes |
|---|---|---|
| `prepare_print` | models, `.json` profiles | nothing (dry-run), or one `.gcode` `.gco` `.gc` `.g` file when `output` is given |
| `discover_profiles` | `.json` profiles in `dirs`, `--allow-dir`, or local slicer folders | nothing |
| `model_info` | `.stl` `.3mf` `.obj` | nothing |
| `analyze_printability` | models, `.json` profiles | nothing |
| `find_orientation` | models, `.json` profiles | nothing |
| `render_preview` | models, `.json` profiles | nothing, or one `.png` or `.svg` file when `output` is given |
| `compare_settings` | models, `.json` profiles | nothing |
| `slice` | models, `.json` profiles | one `.gcode` `.gco` `.gc` `.g` file |
| `check_gcode` | `.gcode` `.gco` `.gc` `.g` | nothing |
| `calibrate` | `.json` profiles | one `.gcode` `.gco` `.gc` `.g` file |
| `convert_model` | `.stl` `.3mf` `.obj` | one `.stl` or `.3mf` file |
| `inspect_profile` | `.json` profiles | nothing |
| `save_profile` | `.json` profiles | one `.json` file |
| `list_settings` | nothing | nothing |

- Only the paths given in the call (or scanned by `discover_profiles`) are used.
- A file is refused by its **name ending** before it is opened and before `~/` is expanded.
- An existing file is not replaced unless the call has `"overwrite": true`, and outputs checked with `lstat` refuse to overwrite non-ordinary files (such as symlinks, directories, devices or pipes).
- Before writing, `slice`, `prepare_print` and `calibrate` run the `check_gcode` checks against the configured bed. If one fails, there is no file:

  ```text
  The G-code did not pass its own check, so no file was written: It heats the nozzle to 400.00 degrees, too hot for most printers.
  ```

A new G-code file gets the usual permissions of your system. A replaced file keeps its old ones.

### What this does not protect against

- **No folder sandbox by default.** Without `--allow-dir`, the server runs with your rights and can use any path you can whose extension matches. Pass `--allow-dir` (and `--read-only` if writes are not needed) to restrict access to approved directories. Use your client's approval prompts too.
- **The ending says nothing about the content.** Symbolic links are followed when reading, so `x.gcode` can point to any file. `check_gcode` quotes a line with an unfilled placeholder back to the assistant.
- **`overwrite` is the assistant's choice.** It can replace any regular file you can write whose extension matches the tool (`slice`, `prepare_print`, `calibrate`, `convert_model`, `render_preview`, `save_profile`). Existing symbolic links and special files are refused even when `overwrite` is `true`.
- **Custom G-code is not vetted.** `settings` and profiles can set start and end G-code. It goes into the file. In our tests `M500` (save to the printer's memory), a move to `Z-5`, a 310 °C nozzle and `RUN_SHELL_COMMAND` were all accepted.
- **The bed check trusts the settings.** If the preset, profile or `settings` give the wrong bed size, a file can pass and still not fit your printer.
- **Large files.** Devices and pipes are refused, and so are files over 2 GB, but a large model can still use a lot of memory.
- **Text from files is not trusted input.** Replies can contain file names, object names and lines of G-code. Treat files from strangers with care.

## Limits

- **One request at a time.** Later requests wait.
- **Cancel does not stop work.** `notifications/cancelled` is ignored. The request finishes and its reply is still sent. A cancelled `slice` still writes its file.
- **Message size:** 16,000,000 bytes per line. A longer one ends the server.
- **Notifications** (messages without an `id`) get no JSON-RPC reply and run no tool (over `--http`, `POST /mcp` returns `202 Accepted` with an empty body).
- **Variants:** 100. **Copies / plate objects:** 200 total across the plate. **`model_info` files:** 50. **`list_settings` results:** 40.
- **Time.** Thin layers and many variants take long. Measured on a shared 2-core Linux machine with other work running, with a 225,000-triangle Benchy:

  | Call | Time |
  |---|---|
  | one slice, 0.2 mm layers | about 0.5 s |
  | one slice, 0.05 mm layers | 2.3 s |
  | 50 variants (five layer heights from 0.12 mm, ten infill densities) | 4 s |
  | 100 variants (layer heights 0.05 to 0.25 mm) | 80 s |

  Your times will differ. See [BENCHMARK.md](BENCHMARK.md). Ask for a few variants first.

## Troubleshooting

| What you see | What to do |
|---|---|
| Client says the server failed to start | Use an absolute path. Run `/your/path/makoslicer --version`; it should print `makoslicer 0.2.0`. Arguments must be `["mcp"]` |
| Typing `makoslicer mcp` shows nothing | Normal. It is waiting for a message. End with Ctrl-D |
| `can't read benchy.stl` | Wrong path or no permission. Use the full path |
| `plain is not a model file; the name has to end in .stl, .3mf, .obj.` | Name a model file, not a folder |
| `can't write no/dir/a.gcode; does its folder exist?` | Create the folder first |
| `… exists already. Choose another name, or set overwrite to true …` | As it says |
| `there is no setting called nope` | Ask the assistant to use `list_settings` |
| `there is no printer called nope; the printers are Generic Marlin 220, …` | Use one of those names exactly |
| `layer_height = 99 is outside the limits 0.01 mm to 1.5 mm.` | Use a value in range |
| `The model is 288 mm tall, but the printer reaches only 250 mm.` | Scale or turn it, or set the right printer |
| `The model reaches over the edge of the bed: …` | It does not fit. Turn it, scale it, or set the right printer |
| `the models do not fit beside each other on the bed. …` | Fewer copies, or smaller |
| `… is not a file` | It is a folder, a device or a pipe |
| `The printer's own G-code uses {mystery}, which MakoSlicer can't fill in. …` | Fix the start, end, layer or filament-change G-code in your profile |
| `bad.json is not a profile: The profile is not valid JSON.` | Export the profile again |
| `scale takes a number above 0 and up to 1000` | As it says |
| The call times out | Ask for fewer variants or thicker layers, or raise the client's timeout |

## Python client example

This uses the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), version 2.x. We ran it with 2.4.1.

```sh
python3 -m venv venv && venv/bin/pip install "mcp==2.4.1"
venv/bin/python client.py /home/you/makoslicer/makoslicer /home/you/benchy.stl /home/you/benchy.gcode
```

`client.py`:

```python
import asyncio
import sys

from mcp import Client, StdioServerParameters

MAKOSLICER = sys.argv[1]  # absolute path of makoslicer
MODEL = sys.argv[2]       # absolute path of a model
OUTPUT = sys.argv[3]      # absolute path of the .gcode file to write


async def main():
    server = StdioServerParameters(command=MAKOSLICER, args=["mcp"])
    async with Client(server) as client:
        print("protocol", client.protocol_version)
        print("tools", [t.name for t in (await client.list_tools()).tools])

        r = await client.call_tool("compare_settings", {
            "models": [MODEL],
            "variants": [{"name": f"{h} mm", "settings": {"layer_height": h}} for h in (0.16, 0.2, 0.28)],
        })
        if r.is_error:
            sys.exit(r.content[0].text)
        for v in r.structured_content["variants"]:
            print(v["name"], v.get("print_time"), v.get("filament_g"), "g", v.get("error", ""))

        r = await client.call_tool("slice", {"models": [MODEL], "output": OUTPUT})
        if r.is_error:
            print("error:", r.content[0].text)
            return
        print(r.structured_content["file"], r.structured_content["print_time"])
        for warning in r.structured_content["warnings"]:
            print("warning:", warning)


asyncio.run(main())
```

Our output:

```text
protocol 2026-07-28
tools ['slice', 'compare_settings', 'list_settings', 'model_info', 'check_gcode', 'calibrate', 'convert_model']
0.16 mm 47 min 10.99 g 
0.2 mm 39 min 10.72 g 
0.28 mm 32 min 11.17 g 
/tmp/doc-mcp/prints/client.gcode 39 min
warning: Something starts in the air 6.2 mm above the bed. Turn on supports or turn the model.
```

Run it a second time and the last step prints `error: … exists already. …`.

For licenses and credits, see [CREDITS.md](CREDITS.md).
