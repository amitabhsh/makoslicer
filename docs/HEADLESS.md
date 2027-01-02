# MakoSlicer without a window

For scripting MakoSlicer 0.2.0: batch jobs, build rules, CI. Examples call the program `./makoslicer`. Outputs come from a Linux x86-64 build. `…` marks cut text. Times will differ on your machine.

## Contents

[Quick start](#quick-start) · [Safety](#safety) · [Commands](#commands) · [Options](#options) · [Exit codes and streams](#exit-codes-and-streams) · [JSON output](#json-output) · [Settings](#settings) · [Profiles](#profiles) · [Presets](#presets) · [Start and end G-code](#start-and-end-g-code) · [Models](#models) · [Several filaments](#several-filaments) · [Supports, brim, raft](#supports-brim-raft) · [Calibration](#calibration-prints) · [Checking](#checking-the-g-code) · [Cookbook](#cookbook) · [Troubleshooting](#troubleshooting)

See also [SETTINGS.md](SETTINGS.md) (every setting), [BENCHMARK.md](BENCHMARK.md) (speed and memory), [UI.md](UI.md) (browser preview), [MCP.md](MCP.md) (AI assistants).

## Quick start

```console
$ ./makoslicer slice cube20.stl -o cube.gcode
cube.gcode: 100 layers, 14 min, 3.5 g (1.17 m), sliced in 4 ms
```

That is: file, layers, estimated print time, filament weight and length, slicing time.

Always write `slice`. Without it, MakoSlicer opens the browser preview and keeps running, so a script hangs.

## Safety

- **MakoSlicer has not driven a real printer yet.** Its G-code is checked by programs, not by plastic.
- **Use your own printer's profile.** Without one, the G-code is for a made-up "Generic 250" Marlin printer: 250 x 250 x 250 mm, PLA at 220 °C, bed at 55 °C. The start G-code is only `G28` and `G1 Z5 F3000`: no bed levelling, no purge line.
- Read the start and end of the G-code. Watch the first prints.
- A profile value that cannot be loaded is only counted, and the old value stays. See [Profiles](#profiles).

## Commands

| Command | What it does |
| --- | --- |
| `slice MODEL... -o FILE` | Write G-code |
| `prepare MODEL... [-o FILE]` | Auto-orient, support, brim, slice and verify (omit `-o` for dry-run) |
| `analyze MODEL...` | Check printability without writing G-code |
| `orient MODEL...` | Rank build-plate orientations |
| `preview MODEL... -o FILE` | Render sliced toolpaths as PNG or SVG |
| `profiles [TEXT]` | Discover local slicer JSON profiles |
| `info MODEL...` | Say what is in a model file |
| `settings [TEXT]` | List settings, or those that match TEXT |
| `calibrate [KIND] -o FILE` | Write a test print. Without KIND, list the kinds |
| `convert MODEL... -o FILE` | Write the plate as one 3MF or STL file |
| `check FILE... [--bed X,Y,Z]` | Look over G-code for mistakes |
| `serve [MODEL] [--port N]` | Browser preview, see [UI.md](UI.md) |
| `mcp` | AI assistants over stdio or `--http` (with `--allow-dir`, `--read-only`, `--token`), see [MCP.md](MCP.md) |
| `--version` | Print `makoslicer 0.2.0` |
| `help`, `--help`, `-h`, or nothing | Usage text |

`slice -h` lists the flags. A first word that is not a command is read as a model for the preview, so a typo gives `can't read frobnicate`.

**info** prints one line per object: name, triangles, X, Y and Z size, volume, and whether the mesh is closed. It also accepts `--json`.

```console
$ ./makoslicer info cube20.stl tee.stl open.stl
cube20: 12 triangles, 20.00 x 20.00 x 20.00 mm, 8.00 cm3, closed
tee: 28 triangles, 120.00 x 20.00 x 60.00 mm, 34.00 cm3, closed
open: 11 triangles, 10.00 x 10.00 x 10.00 mm, 1.00 cm3, 3 open edges
```

**settings** prints `key = default unit` and a line of help, for all 177 settings or those whose key, help or label contains TEXT. The match is case-sensitive, and only one word is used. No match prints nothing and exits 0. With `--json` it prints structured JSON (see [JSON output](#json-output)).

```console
$ ./makoslicer settings layer_height
…
layer_height = 0.2 mm
    Thickness of each layer, in millimetres.
…
```

**convert** arranges the models on a 250 x 250 mm bed. `--scale`, `--rotate`, `--copies` and `--json` work; `-s` and `--preset` are ignored. `-o` is required and must end in `.stl` or `.3mf`, in any letter case. An STL holds all objects as one mesh. It can overwrite its own input.

```console
$ ./makoslicer convert cube20.stl gear.stl --copies 2 -o plate.3mf
plate.3mf: 4 objects
```

**analyze** runs pre-flight printability checks without writing G-code: bed fit, floating islands, overhangs, bridges, bed adhesion, thin walls and setting recommendations. It accepts the same setup and placement flags as `slice` (`-p`, `-s`, `--preset`, `--variant`, `--material`, `--scale`, `--rotate`, `--copies`, `--json`).

```console
$ ./makoslicer analyze models/tee.stl
Printability: fits bed, 300 layers, height 60.0 mm
  bed contact: 194.0 mm2, stability ratio: 6.12, brim: recommended
  floating islands: 0, overhangs: 2200.0 mm2 (steepest 90.0 deg), supports: recommended
  bridges: 2039.6 mm2 (max span 55.5 mm), thin wall layers: 0 (0.0 mm2)
  [warning] Detected 2200.0 mm² of overhang (steepest 90.0°) without supports enabled.
  [warning] Low bed contact (194.0 mm²) for a 60.0 mm tall print. Add a brim to improve adhesion.
  [warning] Longest bridge spans 55.5 mm, which may sag without support or slower bridge speed.
```

**orient** evaluates candidate build-plate rotations and ranks them for overhangs, bed contact, height and stability. By default it slices top fitting candidates to report exact print time, filament weight and support weight; `--no-slice` skips slicing and ranks by geometry alone. It accepts `-p`, `-s`, `--preset`, `--variant`, `--material`, `--scale`, `--copies`, `--json`, `--goal`, `--top` and `--no-slice` (no `--rotate`).

```console
$ ./makoslicer orient models/tee.stl
Orientations (goal: balanced):
  #1 rotate X +90 [90,0,0] fits score=91.9 contact=1664.0 mm2 overhang=0.0 mm2 height=20.0 mm, 27 min, 15.4 g, support 0.0 g
  #2 rotate X -90 [-90,0,0] fits score=91.9 contact=1664.0 mm2 overhang=0.0 mm2 height=20.0 mm, 27 min, 15.3 g, support 0.0 g
  #3 upside down (-Z up) [180,0,0] fits score=90.6 contact=2372.0 mm2 overhang=0.0 mm2 height=60.0 mm, 51 min, 15.5 g, support 0.0 g
  #4 rotate Y +90 [0,90,0] fits score=24.5 contact=194.0 mm2 overhang=1000.0 mm2 height=120.0 mm, 1 h 33 min, 18.5 g, support 3.9 g
  #5 rotate Y -90 [0,-90,0] fits score=24.5 contact=194.0 mm2 overhang=1000.0 mm2 height=120.0 mm
```

```console
$ ./makoslicer orient models/tee.stl --no-slice --top 3
Orientations (goal: balanced):
  #1 rotate X +90 [90,0,0] fits score=91.9 contact=1664.0 mm2 overhang=0.0 mm2 height=20.0 mm
  #2 rotate X -90 [-90,0,0] fits score=91.9 contact=1664.0 mm2 overhang=0.0 mm2 height=20.0 mm
  #3 upside down (-Z up) [180,0,0] fits score=90.6 contact=2372.0 mm2 overhang=0.0 mm2 height=60.0 mm
```

**preview** slices and renders toolpaths to a PNG or SVG file. `-o` is required and must end in `.png` or `.svg`. It accepts the same setup and placement flags as `slice`, plus `--view`, `--layer`, `--z-mm`, `--layer-from`, `--layer-to`, `--width`, `--height` and `--json`.

```console
$ ./makoslicer preview models/shark.stl -o shark.png --view isometric
shark.png: isometric 640x480, layers 0..229 of 230, 85713 segments, 31541 bytes
```

**prepare** runs an end-to-end automated pipeline in one command: initial printability analysis, optional `--fit-bed` uniform scaling, automatic orientation (`--goal`), re-analysis, automatic supports and `outer_only` brim when recommended, slicing, G-code self-check, and (when `-o FILE.gcode` is given) embedding a 300×300 PNG thumbnail by default (`--no-thumbnail` disables it). Omitting `-o` runs a dry-run that writes no file. Disable individual stages with `--no-orient`, `--no-supports`, or `--no-brim`.

```console
$ ./makoslicer prepare models/tee.stl
dry-run: 100 layers, 27 min, 15.4 g (5.16 m), prepared in 42 ms
  [orient: rotated] Rotated to [90,0,0] (rotate X +90) for goal balanced (score 91.87, overhang 0.00 mm2, bed contact 1664.04 mm2).
  [supports: kept] No supports needed (0 floating islands, overhang area 0.00 mm2).
  [brim: kept] Bed contact (1664.04 mm2) and stability (0.33) are sufficient without a brim.
$ ./makoslicer prepare models/tee.stl -o /tmp/tee_prep.gcode
/tmp/tee_prep.gcode: 100 layers, 27 min, 15.4 g (5.16 m), prepared in 58 ms
  [orient: rotated] Rotated to [90,0,0] (rotate X +90) for goal balanced (score 91.87, overhang 0.00 mm2, bed contact 1664.04 mm2).
  [supports: kept] No supports needed (0 floating islands, overhang area 0.00 mm2).
  [brim: kept] Bed contact (1664.04 mm2) and stability (0.33) are sufficient without a brim.
```

**profiles** scans local slicer profile directories (or explicit `--dir DIR` roots, repeatable) for OrcaSlicer, BambuStudio, QIDIStudio, or MakoSlicer JSON profiles, filtering optionally by multi-word `TEXT`, `--kind machine|process|filament`, and `--limit N` (1 to 200, default 40).

```console
$ ./makoslicer profiles --dir /tmp/doc_m4_profiles
[filament] eSUN PLA+
  /private/tmp/doc_m4_profiles/sub/esun_pla.json
[process] 0.20mm Standard @Voron (inherits 0.20mm Base)
  /private/tmp/doc_m4_profiles/sub/standard.json
[machine] Voron 2.4 350
  /private/tmp/doc_m4_profiles/voron.json
```

## Options

For `slice`, `prepare`, `analyze`, `orient`, `preview` and `serve` (except `orient` does not take `--rotate` or `-o`, and `preview` requires `-o FILE.png` or `-o FILE.svg`):

| Option | Takes | Default | Notes |
| --- | --- | --- | --- |
| `-o`, `--output FILE` | path | first model's path plus `.gcode` (`slice`) | Once only; `prepare` omits `-o` for dry-run; `preview` requires `.png` or `.svg` |
| `-p`, `--profile FILE` | JSON profile | none | May repeat |
| `--profile-dir DIR` | directory path | none | May repeat; search `DIR` for inherited parent profiles (`slice`, `prepare`, `analyze`, `orient`, `preview`, `calibrate`, `serve`) |
| `-s`, `--set KEY=VALUE` | one setting | none | May repeat |
| `--preset NAME` | a [preset](#presets) | built-in defaults | Once only |
| `--variant NAME` | `0.12 Fine`, `0.20 Standard`, `0.28 Draft` | none | Process variant ([Presets](#presets)) |
| `--material NAME` | `PLA`, `PETG`, `ABS`, `ASA`, `TPU` | none | Filament preset ([Presets](#presets)) |
| `--json` | | off | Also understood by `info`, `check`, `settings`, `profiles`, `prepare`, `convert`, `calibrate`, `analyze`, `orient` and `preview` ([JSON output](#json-output)) |
| `--scale N` | number above 0, up to 1000 | 1 | All axes, all models |
| `--rotate X,Y,Z` | degrees | 0,0,0 | About X, then Y, then Z (`slice`, `prepare`, `analyze`, `preview`, `convert`, `serve`) |
| `--copies N` | 1 to 200 | 1 | Of each model |
| `--thumbnail` | | off | `slice`, `calibrate` only; embed a 300×300 isometric PNG thumbnail in the G-code header (`prepare -o` embeds one by default) |
| `--port N` | port | 7373 | `serve` only |
| `--from`, `--to`, `--step` | numbers | by test | `calibrate` only |
| `--goal NAME` | `balanced`, `min_supports`, `max_adhesion`, `min_height`, `fastest` | `balanced` | `orient` and `prepare` only |
| `--top N` | 1 to 12 | 5 | `orient` only |
| `--no-slice` | | off | `orient` only; rank using geometry without slicing top candidates |
| `--no-orient` | | off | `prepare` only; skip automatic orientation search |
| `--no-supports` | | off | `prepare` only; skip automatic support enabling |
| `--no-brim` | | off | `prepare` only; skip automatic brim enabling |
| `--fit-bed` | | off | `prepare` only; uniformly scale models down to fit the build volume |
| `--no-thumbnail` | | off | `prepare` only; omit the 300×300 PNG thumbnail when writing G-code |
| `--dir DIR` | directory path | local slicer folders | `profiles` only; repeatable directory to scan |
| `--kind KIND` | `machine`, `process`, `filament` | all | `profiles` only; filter discovered profiles by kind |
| `--limit N` | 1 to 200 | 40 | `profiles` only; maximum profiles to return |
| `--view NAME` | `isometric`, `layer`, `top`, `front`, `side` | `isometric` | `preview` only |
| `--layer N` | layer index (0 or greater) | middle layer | `preview` only, for `layer` view |
| `--z-mm Z` | height in mm (0 or greater) | | `preview` only, for `layer` view |
| `--layer-from N` | first layer index | 0 | `preview` only |
| `--layer-to N` | last layer index | last layer | `preview` only |
| `--width W` | pixels (128 to 1600) | 640 | `preview` only |
| `--height H` | pixels (128 to 1600) | 480 | `preview` only |
| `--allow-dir DIR` | directory path | unrestricted | `mcp` only; repeatable read/write sandbox root |
| `--read-only` | | off | `mcp` only; expose 10 read-only tools and block file writes |
| `--http HOST:PORT` | bind address | stdio | `mcp` only; serve Streamable HTTP (`/health`, `/mcp`) |
| `--token SECRET` | Bearer token | `$MAKOSLICER_MCP_TOKEN` | `mcp --http` only; required on non-loopback binds |

- `--set=layer_height=0.28` also works. Settings are not flags: `--layer_height=0.28` is an error.
- `-o` refuses names ending in `.stl`, `.3mf` or `.obj`. It overwrites any other file without asking, profiles included.
- `-o -` is not stdout. It writes a file named `-`.
- New files get the usual mode (`0644` with umask 022). An existing file keeps its mode.

## Exit codes and streams

| Exit code | Meaning |
| --- | --- |
| 0 | Done. There may be warnings |
| 1 | Refused or failed, or `check` found a mistake |
| 2 | Bad command line: unknown flag, missing value, `--scale x`, `-o` twice |

stdout gets results: the summary or JSON line, and the output of `check`, `info`, `settings`, `convert`, help and version. stderr gets `Note: …` print warnings, `makoslicer: …` errors and profile messages, and `error: …` command-line errors. A successful run can still warn:

```console
$ ./makoslicer slice benchy.stl -o benchy.gcode >out.txt 2>err.txt; echo $?
0
$ cat err.txt
Note: Something starts in the air 6.2 mm above the bed. Turn on supports or turn the model.
```

In the refusals I tried, an existing output file was left unchanged. Check the exit code, or a script may use the old file.

## JSON output

With `--json`, `slice` and `calibrate` print one line on stdout. Piped through `jq`:

```console
$ ./makoslicer slice models/cube20.stl --variant "0.20 Standard" --material PLA -p /tmp/m1doc-test/proc.json -o /tmp/m1doc-test/cli_cube.gcode --json | jq
{
  "file": "/tmp/m1doc-test/cli_cube.gcode",
  "bytes": 152287,
  "layers": 100,
  "seconds": 842.0,
  "filament_mm": 1172.4,
  "filament_g": 3.50,
  "ms": {
    "read": 0.1,
    "cut": 0.2,
    "walls": 0.1,
    "surfaces": 0.2,
    "infill": 0.2,
    "support": 0.0,
    "order": 0.1,
    "gcode": 0.4,
    "slice": 1.4,
    "all": 10.5
  },
  "cost": 0.07,
  "filament_g_by_tool": [3.50],
  "filament_mm_by_tool": [1172.40],
  "by_role": {
    "Outer wall": 83.60,
    "Inner wall": 203.32,
    "Sparse infill": 401.63,
    "Solid infill": 39.28,
    "Top surface": 11.41,
    "Bottom surface": 17.07,
    "Internal bridge": 19.01
  },
  "warnings": ["/tmp/m1doc-test/proc.json: 1 settings read, 2 not supported"],
  "ignored_settings": ["made_up_setting", "brim_type"]
}
```

| Field | Meaning |
| --- | --- |
| `file` | Output path |
| `bytes` | G-code size in bytes |
| `layers` | Layer count, raft included |
| `seconds` | **Estimated print time** in seconds |
| `filament_mm`, `filament_g` | Length (mm) and weight (g), all filaments added |
| `ms.read` | Milliseconds to read profiles and models and place them (0 for `calibrate`) |
| `ms.cut`, `walls`, `surfaces`, `infill`, `support` | Milliseconds per stage. `surfaces` finds top, bottom, bridge and inner areas |
| `ms.order` | Ordering moves, prime tower, calibration steps |
| `ms.gcode` | Writing the G-code text |
| `ms.slice` | The whole slicing step, a bit more than its stages |
| `ms.all` | Start of the command until the file is written |
| `cost` | Estimated filament cost (from `filament_cost`) |
| `filament_g_by_tool`, `filament_mm_by_tool` | Weight (g) and length (mm) per tool |
| `by_role` | Estimated printing seconds per extrusion role |
| `warnings` | Print and profile warnings (also written to stderr) |
| `ignored_settings` | Unsupported profile key names, each listed once |
| `thumbnail_bytes` | Present when `--thumbnail` is used; raw PNG byte length of the embedded 300×300 thumbnail |
| `resolved_profiles` | Present when `-p` profiles resolve; canonical profile paths applied (parent before child) |

When `--thumbnail` is passed to `slice` or `calibrate`, MakoSlicer prepends a Klipper/Mainsail/Fluidd/PrusaSlicer `; thumbnail begin 300x300 LEN` … `; thumbnail end` comment block containing base64-encoded PNG data to the G-code file:

```console
$ ./makoslicer slice models/cube20.stl --thumbnail -o /tmp/doc_m3b/thumb_cli.gcode --json
{"file":"/tmp/doc_m3b/thumb_cli.gcode","bytes":164055,"layers":100,"seconds":842.0,"filament_mm":1172.4,"filament_g":3.50,"ms":{"read":0.1,"cut":0.3,"walls":0.2,"surfaces":0.6,"infill":0.4,"support":0.0,"order":0.3,"gcode":1.1,"slice":2.9,"all":26.9},"cost":0.07,"filament_g_by_tool":[3.50],"filament_mm_by_tool":[1172.40],"by_role":{"Outer wall":83.60,"Inner wall":203.32,"Sparse infill":401.63,"Solid infill":39.28,"Top surface":11.41,"Bottom surface":17.07,"Internal bridge":19.01},"warnings":[],"ignored_settings":[],"thumbnail_bytes":8462}
$ head -n 3 /tmp/doc_m3b/thumb_cli.gcode
; thumbnail begin 300x300 11284
; iVBORw0KGgoAAAANSUhEUgAAASwAAAEsCAIAAAD2HxkiAAAg1UlEQVR4Aeyd6dclV1XGn9PdyeJr1u
; oF2BFEMQ4YQUQjBjEaEQ04wzIDGZiSEDKSMCV/QEBFxRE1KmrUoMsIgiaKisZZnFERjDiAieLKWv2V
```

On failure there is no JSON. Per-filament totals and cost are also written in the G-code header:

```console
$ grep "^; filament used\|cost" two.gcode
; filament used [mm] = 1535.581, 1735.273
; filament used [g] = 4.58, 5.301
; total filament cost = 0.198
```

`--json` is also supported on `info`, `check`, `settings`, `profiles`, `prepare`, `convert`, `calibrate` (with no kind, listing the kinds and their default ranges), `analyze`, `orient` and `preview`:

```console
$ ./makoslicer info models/cube20.stl --json
{"objects":[{"file":"models/cube20.stl","name":"cube20","size_mm":[20.00,20.00,20.00],"volume_cm3":8.00,"triangles":12,"closed":true,"open_edges":0}]}

$ ./makoslicer settings layer_height --json
{"settings":[{"key":"layer_height","type":"number","unit":"mm","category":"Quality","label":"Layer height","help":"Thickness of each layer, in millimetres.","default":"0.2","min":0.0100,"max":1.5000,"step":0.0100,"choices":[]},…],"total":4}

$ ./makoslicer convert models/cube20.stl models/tee.stl --copies 2 -o /tmp/m1doc-test/cli_plate.3mf --json
{"file":"/tmp/m1doc-test/cli_plate.3mf","objects":4,"triangles":80,"bytes":5992,"notes":[]}

$ ./makoslicer calibrate --json
{"kinds":[{"name":"temperature","description":"Temperature tower: one 10 mm block per nozzle temperature, from 230 to 190 C in steps of 5; look for the block where the overhang, the bridge and the posts are clean (default 230 to 190 step 5).","from":230,"to":190,"step":5},…]}

$ ./makoslicer check --bed 250,250,250 /tmp/m1doc-test/cli_cube.gcode --json
{"ok":true,"files":[{"file":"/tmp/m1doc-test/cli_cube.gcode","ok":true,"problems":[],"notes":[],"lines":6576,"layers":100,"filament_m":1.17,"max_flow_mm3s":15.00,"printed_mm":{"from":[115.21,115.21,0.20],"to":[134.79,134.79,20.00]},"nozzle_degrees":[220.00],"bed_degrees":[55.00],"bed_checked":true}]}

$ ./makoslicer analyze models/cube20.stl --json
{"objects":[{"name":"cube20","open_edges":0,"repaired":false,"size_mm":[20.00,20.00,20.00],"volume_cm3":8.00,"triangles":12,"fits_bed":true,"fit_reason":""}],"fits_bed":true,"fit_reason":"","layers":100,"bed_contact_area_mm2":392.04,"height_mm":20.00,"min_footprint_span_mm":19.80,"stability_ratio":1.01,"brim_recommended":false,"floating_island_count":0,"floating_islands":[],"overhang_area_mm2":0.00,"overhang_layers":0,"worst_overhang_z_mm":0.00,"steepest_overhang_deg":0.00,"supports_recommended":false,"bridge_area_mm2":0.00,"bridge_layers":0,"max_bridge_span_mm":0.00,"thin_wall_layers":0,"dropped_area_mm2":0.00,"recommendations":[],"reused":[],"notes":[],"ignored_settings":[],"analysis_ms":1}

$ ./makoslicer analyze models/tee.stl --json
{"objects":[{"name":"tee","open_edges":0,"repaired":false,"size_mm":[120.00,20.00,60.00],"volume_cm3":34.00,"triangles":28,"fits_bed":true,"fit_reason":""}],"fits_bed":true,"fit_reason":"","layers":300,"bed_contact_area_mm2":194.04,"height_mm":60.00,"min_footprint_span_mm":9.80,"stability_ratio":6.12,"brim_recommended":true,"floating_island_count":0,"floating_islands":[],"overhang_area_mm2":2200.00,"overhang_layers":1,"worst_overhang_z_mm":50.00,"steepest_overhang_deg":90.00,"supports_recommended":true,"bridge_area_mm2":2039.63,"bridge_layers":1,"max_bridge_span_mm":55.46,"thin_wall_layers":0,"dropped_area_mm2":0.00,"recommendations":[{"issue":"overhangs","severity":"warning","message":"Detected 2200.0 mm² of overhang (steepest 90.0°) without supports enabled.","suggested_settings":{"enable_support":true,"support_type":"tree(auto)"}},{"issue":"low_bed_adhesion","severity":"warning","message":"Low bed contact (194.0 mm²) for a 60.0 mm tall print. Add a brim to improve adhesion.","suggested_settings":{"brim_type":"outer_only","brim_width":5}},{"issue":"long_bridges","severity":"warning","message":"Longest bridge spans 55.5 mm, which may sag without support or slower bridge speed.","suggested_settings":{"enable_support":true}}],"reused":[],"notes":[],"ignored_settings":[],"analysis_ms":2}

$ ./makoslicer orient models/tee.stl --json
{"goal":"balanced","orientations":[{"rank":1,"rotate":[90,0,0],"label":"rotate X +90","fits_bed":true,"bed_contact_area_mm2":1664.04,"overhang_area_mm2":0.00,"height_mm":20.00,"stability_ratio":0.33,"score":91.87,"sliced":true,"print_seconds":1610,"print_time":"27 min","filament_g":15.39,"support_g":0.00,"layers":100,"warnings":[]},{"rank":2,"rotate":[-90,0,0],"label":"rotate X -90","fits_bed":true,"bed_contact_area_mm2":1664.04,"overhang_area_mm2":0.00,"height_mm":20.00,"stability_ratio":0.33,"score":91.87,"sliced":true,"print_seconds":1592,"print_time":"27 min","filament_g":15.26,"support_g":0.00,"layers":100,"warnings":[]},{"rank":3,"rotate":[180,0,0],"label":"upside down (-Z up)","fits_bed":true,"bed_contact_area_mm2":2372.04,"overhang_area_mm2":0.00,"height_mm":60.00,"stability_ratio":3.03,"score":90.60,"sliced":true,"print_seconds":3052,"print_time":"51 min","filament_g":15.49,"support_g":0.00,"layers":300,"warnings":[]},{"rank":4,"rotate":[0,90,0],"label":"rotate Y +90","fits_bed":true,"bed_contact_area_mm2":194.04,"overhang_area_mm2":1000.00,"height_mm":120.00,"stability_ratio":12.24,"score":24.55,"sliced":true,"print_seconds":5592,"print_time":"1 h 33 min","filament_g":18.46,"support_g":3.85,"layers":600,"warnings":[]},{"rank":5,"rotate":[0,-90,0],"label":"rotate Y -90","fits_bed":true,"bed_contact_area_mm2":194.04,"overhang_area_mm2":1000.00,"height_mm":120.00,"stability_ratio":12.24,"score":24.54,"sliced":false}],"notes":[],"ignored_settings":[],"orient_ms":28}

$ ./makoslicer preview models/shark.stl -o shark.png --view isometric --json
{"file":"shark.png","view":"isometric","width":640,"height":480,"layer_from":0,"layer_to":229,"total_layers":230,"segments_drawn":85713,"bytes":31541,"legend":{"Outer wall":{"color":"#f08a24","segments":18646},"Inner wall":{"color":"#e8c547","segments":19306},"Overhang wall":{"color":"#3f6fe0","segments":808},"Sparse infill":{"color":"#b5473a","segments":16659},"Solid infill":{"color":"#9a62c7","segments":27448},"Top surface":{"color":"#e2527a","segments":285},"Bottom surface":{"color":"#5b8c5a","segments":495},"Bridge":{"color":"#54b4e4","segments":246},"Internal bridge":{"color":"#8fa8c9","segments":1820}},"reused":[],"notes":[],"ignored_settings":[],"render_ms":93}

$ ./makoslicer preview models/shark.stl -o shark_layer.png --view layer --json
{"file":"shark_layer.png","view":"layer","width":640,"height":480,"layer_from":114,"layer_to":114,"total_layers":230,"segments_drawn":720,"bytes":17914,"legend":{"Outer wall":{"color":"#f08a24","segments":137},"Inner wall":{"color":"#e8c547","segments":137},"Sparse infill":{"color":"#b5473a","segments":96},"Solid infill":{"color":"#9a62c7","segments":350}},"reused":[],"notes":[],"ignored_settings":[],"render_ms":52}

$ ./makoslicer profiles --dir /tmp/doc_m4_profiles --kind filament --json
{"profiles":[{"name":"eSUN PLA+","kind":"filament","inherits":"","path":"/private/tmp/doc_m4_profiles/sub/esun_pla.json","dir":"/private/tmp/doc_m4_profiles/sub"}],"total":1,"searched_dirs":["/private/tmp/doc_m4_profiles"],"truncated":false}

$ ./makoslicer prepare models/tee.stl --no-orient --json
{"dry_run":true,"file":null,"decisions":[{"step":"orient","action":"skipped","reason":"auto_orient is false."},{"step":"supports","action":"enabled","reason":"Enabled supports (floating islands: 0, overhang area: 2200.00 mm2)."},{"step":"brim","action":"enabled","reason":"Enabled outer_only brim (bed contact 194.04 mm2, stability ratio 6.12)."}],"applied_overrides":{"rotate":[0,0,0],"scale":1,"settings":{"enable_support":true,"brim_type":"outer_only"}},"before":{"fits_bed":true,"floating_island_count":0,"overhang_area_mm2":2200.00,"bed_contact_area_mm2":194.04,"stability_ratio":6.12,"supports_recommended":true,"brim_recommended":true},"after":{"fits_bed":true,"floating_island_count":0,"overhang_area_mm2":2200.00,"bed_contact_area_mm2":194.04,"stability_ratio":6.12,"supports_recommended":true,"brim_recommended":true},"print_seconds":5200,"print_time":"1 h 27 min","filament_g":23.15,"filament_m":7.76,"layers":300,"cost":0.46,"filament_g_by_tool":[23.15],"filament_mm_by_tool":[7763.19],"by_role":{"Outer wall":287.00,"Inner wall":189.74,"Overhang wall":17.19,"Sparse infill":521.97,"Solid infill":215.54,"Top surface":67.18,"Bottom surface":9.55,"Bridge":178.26,"Internal bridge":119.53,"Support":1524.78,"Support interface":60.75,"Brim":17.57},"warnings":[],"ignored_settings":[],"resolved_profiles":[],"gcode_check":{"ok":true,"problems":[],"notes":[],"max_flow_mm3s":15.01},"slicing_ms":82}
```

With no search text, `settings --json` returns `categories`, `printers`, `variants`, `materials`, `settings` (all 177) and `total`.

## Settings

[SETTINGS.md](SETTINGS.md) lists every setting with its default and limits.

### What wins

1. Built-in defaults, or `--preset`.
2. `--variant` (process variant).
3. `--material` (filament preset).
4. `-p` profiles in the order given.
5. `-s` options in the order given.

Later wins. So `-s` beats a profile wherever it stands on the command line.

`nozzle_temperature` does not change the first layer. Set `nozzle_temperature_initial_layer` too. Same for `hot_plate_temp` and `hot_plate_temp_initial_layer`.

### Values

| Kind | How to write it |
| --- | --- |
| Number | `layer_height=0.28`, no unit |
| Whole number | `wall_loops=3` |
| Toggle | `1`, `0`, `true` or `false` |
| Choice | A wrong value prints the list |
| Text | Taken as written |

Quote brackets and spaces for your shell: `-s 'support_type=normal(auto)'`.

### Percentages

For shares such as densities, `40%` and `0.4` are the same, and `40` is refused. Some widths and speeds take a percentage of another setting:

| Settings | Percentage of |
| --- | --- |
| `*_line_width`, `line_width`, `min_feature_size`, `min_bead_width`, `wall_transition_length` | `nozzle_diameter` |
| `small_perimeter_speed`, `overhang_1_4_speed` to `overhang_4_4_speed` | `outer_wall_speed` |
| `gap_infill_speed` | `sparse_infill_speed` |
| `support_interface_speed` | `support_speed` |
| `internal_bridge_speed` | `bridge_speed` |
| `seam_slope_start_height` | `layer_height` |

Inside one profile, the order of keys does not matter. **Across `-s` options and across profile files it does:** the percentage is worked out from the base value at that moment. Give the base first.

```sh
# outer wall 0.9 mm
./makoslicer slice cube20.stl -s nozzle_diameter=0.6 -s outer_wall_line_width=150% -o r.gcode
# outer wall 0.6 mm: 150% of the old 0.4 nozzle
./makoslicer slice cube20.stl -s outer_wall_line_width=150% -s nozzle_diameter=0.6 -o r.gcode
```

### Per-filament settings

Filament settings take an index **from 0**, up to 15: `nozzle_temperature[1]` is the second filament. Without an index, `-s` sets all of them, so put the indexed one last:

```sh
-s nozzle_temperature=215 -s 'nozzle_temperature[1]=240'
```

`-s` takes one value, not a list. The `*_filament` settings, such as `wall_filament`, count **from 1**.

## Profiles

`-p` reads a flat JSON object with MakoSlicer's keys, which includes OrcaSlicer-style JSON profiles using the same names. Values are strings, numbers, booleans or lists of them. These three examples are my own:

`p/machine.json`

```json
{
  "name": "My printer",
  "printable_area": ["0x0", "220x0", "220x220", "0x220"],
  "printable_height": "240",
  "nozzle_diameter": ["0.4"],
  "gcode_flavor": "klipper",
  "machine_start_gcode": "M190 S[bed_temperature_initial_layer_single]\nM109 S[nozzle_temperature_initial_layer]\nG28\nG1 Z{initial_layer_print_height + 2} F600\n",
  "machine_end_gcode": "M104 S0\nM140 S0\nG1 Z{min(max_layer_z + 10, printable_height)} F600\nM84\n"
}
```

`p/process.json`

```json
{ "type": "process", "name": "0.2 mm", "inherits": "some parent", "from": "User",
  "layer_height": "0.2", "wall_loops": "3", "sparse_infill_density": "20%", "sparse_infill_pattern": "gyroid",
  "outer_wall_line_width": "105%", "made_up_setting": "1", "brim_type": "not_a_choice" }
```

`p/filament.json`

```json
{ "name": "PETG", "filament_type": ["PETG"], "nozzle_temperature": ["245"], "nozzle_temperature_initial_layer": ["250"], "hot_plate_temp": ["75"], "hot_plate_temp_initial_layer": ["80"], "filament_density": ["1.27"] }
```

```console
$ ./makoslicer slice models/cube20.stl -p /tmp/doc_m3b/profiles/fast_part.json --profile-dir /tmp/doc_m3b/extra_profiles -o /tmp/doc_m3b/fast.gcode
/tmp/doc_m3b/fast.gcode: 100 layers, 14 min, 4.7 g (1.59 m), sliced in 11 ms
```

```console
$ ./makoslicer slice models/cube20.stl -p /tmp/doc_m3b/profiles/orphan.json -o /tmp/doc_m3b/orphan.gcode
makoslicer: /tmp/doc_m3b/profiles/orphan.json inherits "Missing Parent", which was not found in its directory or profile_dirs.
/tmp/doc_m3b/orphan.gcode: 125 layers, 17 min, 3.5 g (1.16 m), sliced in 21 ms
```

- **`inherits` chains are resolved deterministically.** When a profile has an `"inherits"` field, MakoSlicer searches the profile's own directory first, then any `--profile-dir` directories in the order given. In each directory it checks for an exact `<inherits>.json` filename match (case-insensitive) and then scans `.json` files in sorted filename order for a matching `"name"` field. Parents are applied before children, shared ancestors are applied once, cycles are rejected, and depth is capped at 16 levels. If no parent is found, a warning is printed (and `--json` still proceeds).
- **"Not supported"** counts unknown keys (`made_up_setting`, `type`, `from`) and invalid values (`brim_type`). The text summary gives only the count; `--json` lists the key names in `ignored_settings` and the canonical applied paths in `resolved_profiles`. The exit code stays 0.
- `printable_area` sets the bed from the largest X and Y. It works only in profiles; with `-s` use `bed_size_x` and `bed_size_y`.
- A list on a filament setting gives one value per filament. On other settings the first item counts.

To make a script strict:

```sh
./makoslicer slice part.stl -p my.json -o part.gcode 2>err.txt || exit 1
if grep -qE "not supported|was not found in its directory" err.txt; then cat err.txt; exit 1; fi
```

## Presets

| `--preset` | Bed (mm) | Height (mm) | G-code |
| --- | --- | --- | --- |
| `"Generic Marlin 220"` | 220 x 220 | 250 | Marlin |
| `"Generic Klipper 250"` | 250 x 250 | 250 | Klipper |
| `"Generic Klipper 350"` | 350 x 350 | 340 | Klipper |

They are generic, not profiles of real printers. They also set speed and acceleration limits. `gcode_flavor` may be `marlin`, `klipper`, `reprapfirmware` or `bambu`.

| `--variant` | Layer / initial (mm) | Walls | Infill | Outer / inner / infill / top speed (mm/s) |
| --- | --- | --- | --- | --- |
| `"0.12 Fine"` | 0.12 / 0.2 | 3 | 15% | 60 / 100 / 150 / 60 |
| `"0.20 Standard"` | 0.2 / 0.2 | 2 | 15% | 120 / 200 / 200 / 100 |
| `"0.28 Draft"` | 0.28 / 0.3 | 2 | 10% | 150 / 250 / 250 / 120 |

| `--material` | Nozzle / bed (°C) | Density (g/cm³) | Cost (/kg) | Flow | Max vol. speed (mm³/s) |
| --- | --- | --- | --- | --- | --- |
| `PLA` | 220 / 55 | 1.24 | 20 | 0.98 | 15 |
| `PETG` | 245 / 80 | 1.27 | 22 | 0.95 | 12 |
| `ABS` | 260 / 100 | 1.04 | 24 | 0.95 | 14 |
| `ASA` | 260 / 100 | 1.07 | 28 | 0.95 | 14 |
| `TPU` | 230 / 45 | 1.21 | 35 | 1.0 | 3.5 |

Settings are applied in this order: `--preset`, `--variant`, `--material`, `-p` profiles, `--set`.

## Start and end G-code

The settings are `machine_start_gcode`, `machine_end_gcode`, `layer_change_gcode` and `change_filament_gcode`.

**Newlines:** write `\n` in a JSON profile. In `-s`, a typed `\n` stays as two characters. In bash use `$'…\n…'`.

**Heating:** when `gcode_flavor` is `klipper` and `machine_start_gcode` (after filling in placeholders and ignoring `;` comments) contains a line whose leading command token is `PRINT_START` or `START_PRINT` (case-insensitive), MakoSlicer does **not** prepend `M140`/`M104`/`M190`/`M109` (or multi-extruder pre-heats). This lets your Klipper start macro own heating, bed probing, and nozzle-wiping order:

```console
$ ./makoslicer slice models/cube20.stl --preset "Generic Klipper 250" -s machine_start_gcode=$'PRINT_START BED={bed_temperature_initial_layer_single} T={nozzle_temperature_initial_layer[0]}\n' -s machine_end_gcode=$'PRINT_END\n' -o /tmp/k_doc.gcode
/tmp/k_doc.gcode: 100 layers, 14 min, 3.5 g (1.17 m), sliced in 15 ms
$ sed -n '9,16p' /tmp/k_doc.gcode
EXCLUDE_OBJECT_DEFINE NAME=cube20_0 CENTER=125,125 POLYGON=[[115.21,115.21],[134.79,115.21],[134.79,134.79],[115.21,134.79],[115.21,115.21]]
PRINT_START BED=55 T=220
G21
G90
G17
M83
G92 E0
M107
$ ./makoslicer check --bed 250,250,250 /tmp/k_doc.gcode
/tmp/k_doc.gcode: 100 layers, 1.17 m of filament, no mistakes found
  note: No command here waits for the nozzle to heat up. A macro in the start G-code has to do it.
```

`makoslicer check` accepts Klipper macro G-code cleanly with `ok: true` and an informational note. For `marlin`, `reprapfirmware`, and `bambu` — or for `klipper` start G-code without a `PRINT_START`/`START_PRINT` command (such as plain `G28` or a commented `; PRINT_START`) — any missing `M140`/`M190` and `M104`/`M109` commands are still prepended automatically as before. Check that your macro sets and waits for the expected temperatures.

### Placeholders

`{name}`, `[name]`, sums such as `{layer_height*2}`, `min(...)`, and `{if}{elsif}{else}{endif}` work. These names filled in for me:

- Temperatures: `nozzle_temperature`, `nozzle_temperature_initial_layer`, `first_layer_temperature`, `bed_temperature`, `bed_temperature_initial_layer`, `bed_temperature_initial_layer_single`, `first_layer_bed_temperature`, `chamber_temperature`
- Filament: `filament_type`, `filament_diameter`, `filament_colour`, `pressure_advance`
- Tools: `initial_tool`, `initial_extruder`, `current_extruder`, `total_toolchanges`
- Printer: `printer_model`, `nozzle_diameter`, `bed_size_x`, `bed_size_y`, `printable_height`, `max_print_height`, `print_bed_max`, `curr_bed_type`, `z_offset`
- Print: `layer_height`, `first_layer_height`, `max_layer_z`, `total_layer_count`, `retraction_length`, `travel_speed`, `outer_wall_speed`
- First layer box: `first_layer_print_min`, `first_layer_print_max`, `first_layer_print_size` (use `[0]` for X, `[1]` for Y)
- Layer change only: `layer_num` (from 0), `layer_z`
- Filament change only: `next_extruder`, `previous_extruder`

```console
M117 {first_layer_print_min[0]},{first_layer_print_min[1]} [layer_height] {layer_height*2} {nozzle_temperature[initial_tool] - 10}
  becomes
M117 115.35,115.35 0.2 0.4 210
```

```console
{if filament_type[0] == "ABS"}M117 abs{elsif filament_type[0] == "PLA"}M117 pla{else}M117 other{endif}
  becomes
M117 pla
```

If a placeholder cannot be filled in, MakoSlicer refuses to slice:

```console
$ ./makoslicer slice cube20.stl -s machine_start_gcode=$'G28\nM117 {my_thing}\n' -o r.gcode
makoslicer: The printer's own G-code uses {my_thing}, which MakoSlicer can't fill in. Change or remove it in the start, end, layer or filament-change G-code.
```

Text after `;` is a comment. An unknown placeholder there is left as it is, with no error.

## Models

STL, 3MF and OBJ. STEP is not supported. Models are turned and scaled, dropped onto the bed and arranged in its middle with 5 mm gaps. When unrotated shelves do not fit on the bed, MakoSlicer tries deterministic 90° Z-rotation packing strategies and applies the fitting layout with the smallest bounding-box area (for example packing 2 copies of the 120×20 mm `tee.stl` rotated 90° onto a 100×200 mm bed).

```console
$ ./makoslicer slice cube20.stl gear.stl -o m.gcode
m.gcode: 100 layers, 1 h 51 min, 51.6 g (17.31 m), sliced in 121 ms
$ ./makoslicer slice cube20.stl --copies 4 --preset "Generic Klipper 250" -o m.gcode
m.gcode: 100 layers, 28 min, 14.0 g (4.70 m), sliced in 9 ms
$ ./makoslicer convert tee.stl --rotate 90,0,0 --scale 0.5 -o t.stl
t.stl: 1 objects
$ ./makoslicer info tee.stl t.stl
tee: 28 triangles, 120.00 x 20.00 x 60.00 mm, 34.00 cm3, closed
t: 28 triangles, 60.00 x 30.00 x 10.00 mm, 4.25 cm3, closed
```

To turn or scale one model only, `convert` it first.

Several models or copies that do not fit are refused with exit 1: `the models do not fit beside each other on the bed. Print fewer at a time, or make them smaller`. A single file without `--copies` that cannot be arranged gets a note and keeps its own positions. It is still refused if those are off the bed.

A mesh with holes is repaired, with `Note: open was not a closed shape and has been repaired. Look at its layers before you print.`

## Several filaments

You assign filaments **by kind of line**, not by model, also in a 3MF: `wall_filament`, `sparse_infill_filament`, `solid_infill_filament`, `support_filament`, `support_interface_filament`. They count from 1; 0 (default) means filament 1.

```console
$ cat p/two.json
{"filament_type":["PLA","PETG"],"nozzle_temperature":["215","240"],"nozzle_temperature_initial_layer":["220","245"],"filament_density":["1.24","1.27"]}
$ ./makoslicer slice cube20.stl -p p/two.json -s wall_filament=1 -s sparse_infill_filament=2 -s solid_infill_filament=2 -s single_extruder_multi_material=0 -s enable_prime_tower=1 -o two.gcode --json
{"file":"two.gcode","bytes":301775,"layers":100,"seconds":1015.9,"filament_mm":3270.9,"filament_g":9.88,"ms":{…}}
```

(The values only show the syntax. PLA and PETG may not stick to each other.)

- `single_extruder_multi_material=1` (default): one shared nozzle. The temperature changes, with a wait, at tool changes.
- `=0`: each tool has its own hotend. Set this for such printers. All used tools are told to heat before the print.
- `enable_prime_tower=1` adds a tower. If it is in the way it is moved, and a `Note:` says where.
- `change_filament_gcode` is empty by default, so a tool change is a plain `T0` or `T1`.

## Supports, brim, raft

All of these are off by default.

```sh
# tree supports (the default kind)
./makoslicer slice tee.stl -s enable_support=1 -o teeS.gcode
# straight supports
./makoslicer slice tee.stl -s enable_support=1 -s 'support_type=normal(auto)' -o teeN.gcode
# only from the bed, with a threshold of 45 degrees
./makoslicer slice tee.stl -s enable_support=1 -s support_threshold_angle=45 -s support_on_build_plate_only=1 -o x.gcode
# brim around the outside
./makoslicer slice cube20.stl -s brim_type=outer_only -s brim_width=5 -o b.gcode
# three raft layers under the model
./makoslicer slice cube20.stl -s raft_layers=3 -o raft.gcode
# two skirt loops
./makoslicer slice cube20.stl -s skirt_loops=2 -o sk.gcode
# vase mode
./makoslicer slice vase.stl -s spiral_mode=1 -o v.gcode
```

For the `tee.stl` above: no supports 53 min and 15.5 g; tree 1 h 26 min and 23.1 g; straight 1 h 4 min and 34.1 g. These are estimates for this one shape.

`brim_type` is `no_brim` (default), `outer_only`, `inner_only`, `outer_and_inner`, `brim_ears` or `auto_brim`. On a plain cube, `inner_only` and `auto_brim` added no brim.

`spiral_mode=1` forces one wall, no sparse infill, no top layers, no supports and no raft, whatever else you set.

## Calibration prints

`./makoslicer calibrate` lists the kinds.

| KIND | Default range | Allowed |
| --- | --- | --- |
| `temperature` | 230 to 190, step 5 | 150 to 300 °C |
| `flow` | 0.90 to 1.10, step 0.05 | 0.5 to 1.5 |
| `pressure-advance` | 0 to 0.08, step 0.005 | 0 to 1 |
| `max-flow` | 5 to 25, step 1 | 1 to 60 mm³/s |
| `retraction` | 0 to 2, step 0.25 | 0 to 10 mm |
| `tolerance` | 0.05 to 0.40, step 0.05 | 0 to 1 mm |

```sh
./makoslicer calibrate temperature --preset "Generic Klipper 250" -o temp.gcode
./makoslicer calibrate flow --from 0.95 --to 1.05 --step 0.05 -o flow.gcode
```

The step is above 0; the range holds 2 to 40 values and ends on a step; the test must fit the printer's height. Without `-o` the file is `KIND.gcode`. `-p`, `-s`, `--preset`, `--variant`, `--material` and `--json` work, so pass your profile or presets. With no KIND, `calibrate --json` lists the kinds and their default ranges. `--scale`, `--rotate` and `--copies` are ignored. Tests turn off supports, brim, skirt and raft. `pressure-advance` is refused for `bambu`. Pass `--thumbnail` to embed a 300×300 isometric PNG preview in the calibration G-code header.

## Checking the G-code

### makoslicer check

```console
$ ./makoslicer check cube.gcode; echo $?
cube.gcode: 100 layers, 1.17 m of filament, no mistakes found
0
$ ./makoslicer check --bed 250,250,250 off.gcode; echo $?
off.gcode: 1 layers, 0.01 m of filament, 1 mistake
  mistake: It prints from X 0.00 to 1000.00 and Y 0.00 to 1000.00, which is off a bed of 250.00 x 250.00 mm.
1
```

It takes one or more G-code files, from any slicer, and exits 1 if any has a mistake. Along with heating, placeholders, Z height, bed bounds (with `--bed`) and extreme temperatures, it checks for missing or zero/negative feed rates (`F`) (a missing feed rate is a note when a firmware macro precedes it), extruding while the filament is still retracted, and volumetric flow spikes above 40 mm³/s (assuming 1.75 mm filament). With `--json`, each file also reports `max_flow_mm3s`. **Without `--bed` it does not check the bed size.**

### tools/check_gcode.py

A separate simulator in the repository. It needs Python and numpy, and exits 1 on an error.

```sh
python3 tools/check_gcode.py cube.gcode --stl cube20.stl --bed 250x250x250
```

| Option | Meaning |
| --- | --- |
| `--stl FILE` | Compare the walls with the model. Use for one model, not turned or scaled by options |
| `--bed XxYxZ` | Bed size (note the `x`), default `250x250x250` |
| `--density N` | g/cm³, default 1.24 |
| `--as-is` | The model's coordinates are the bed's. Default: centred |
| `--every-layer` | Compare all layers, not a dozen (slow) |
| `--json` | Print `errors`, `warnings`, `measures`, … |

## Cookbook

I ran recipes 1 to 5 in a folder with `makoslicer`, `check_gcode.py`, `models/` and the three profiles in `profiles/`.

### 1. Slice a folder

`batch.sh`

```sh
#!/bin/sh
# Slice every STL in a folder. Usage: ./batch.sh IN_DIR OUT_DIR
in=$1; out=$2
mkdir -p "$out"
failed=0
for f in "$in"/*.stl; do
    name=$(basename "$f" .stl)
    if ./makoslicer slice "$f" -o "$out/$name.gcode" 2>"$out/$name.log"; then
        echo "ok    $name"
    else
        echo "FAIL  $name: $(tail -n 1 "$out/$name.log")"
        failed=1
    fi
done
exit $failed
```

`bad.stl` is a broken file added on purpose:

```console
$ ./batch.sh models gout; echo rc=$?
FAIL  bad: makoslicer: models/bad.stl: The STL file is cut off: it is shorter than its 84-byte header.
gout/benchy.gcode: 240 layers, 39 min, 10.7 g (3.59 m), sliced in 471 ms
ok    benchy
…
rc=1
```

Warnings are in the `.log` files.

### 2. Read the JSON

```console
$ ./makoslicer slice models/cube20.stl -o cube.gcode --json | jq -r '"\(.layers) layers, \(.seconds/60|floor) min, \(.filament_g) g"'
100 layers, 14 min, 3.50 g
```

`report.py`, run as `python3 report.py models/tee.stl`:

```python
import json, subprocess, sys

def slice_model(model, out, *extra):
    p = subprocess.run(["./makoslicer", "slice", model, "-o", out, "--json", *extra],
                       capture_output=True, text=True)
    for line in p.stderr.splitlines():
        print(line, file=sys.stderr)
    if p.returncode != 0:
        raise SystemExit(f"slicing {model} failed with exit code {p.returncode}")
    return json.loads(p.stdout)

r = slice_model(sys.argv[1], "report.gcode")
hours, minutes = divmod(round(r["seconds"] / 60), 60)
print(f'{r["layers"]} layers, {hours} h {minutes} min, {r["filament_g"]} g, sliced in {r["ms"]["all"]} ms')
```

```console
300 layers, 0 h 53 min, 15.51 g, sliced in 10.9 ms
```

### 3. Parameter sweep

`sweep.sh`

```sh
#!/bin/sh
# One model, every pair of layer height and infill density, as CSV.
model=$1
echo "layer_height,infill,layers,minutes,grams"
for h in 0.12 0.2 0.28; do
    for d in 10% 20% 40%; do
        ./makoslicer slice "$model" -s layer_height=$h -s sparse_infill_density=$d -o sweep.gcode --json |
            jq -r --arg h $h --arg d $d '[$h, $d, .layers, (.seconds / 60 | round), .filament_g] | @csv'
    done
done
```

```console
$ ./sweep.sh models/cube20.stl
layer_height,infill,layers,minutes,grams
"0.12","10%",166,23,3.09
"0.12","20%",166,23,3.85
…
"0.28","40%",72,10,5.32
```

### 4. Makefile

Recipe lines start with a tab. `make gcode` slices what changed; a changed profile rebuilds everything.

```make
# make gcode: slices models/*.stl into gcode/
SLICER = ./makoslicer
PROFILES = -p profiles/machine.json -p profiles/process.json -p profiles/filament.json
MODELS = $(filter-out models/bad.stl,$(wildcard models/*.stl))

gcode: $(MODELS:models/%.stl=gcode/%.gcode)

gcode/%.gcode: models/%.stl $(wildcard profiles/*.json)
	@mkdir -p gcode
	$(SLICER) slice $< $(PROFILES) -o $@

.PHONY: gcode
```

### 5. Slice and verify

`verify.sh`

```sh
#!/bin/sh
# Fail when either checker finds a mistake. Usage: ./verify.sh MODEL.stl
set -e
./makoslicer slice "$1" -o verify.gcode
./makoslicer check --bed 250,250,250 verify.gcode
python3 -I check_gcode.py verify.gcode --stl "$1" --bed 250x250x250 > verify.txt || { cat verify.txt; exit 1; }
tail -n 1 verify.txt
```

```console
$ ./verify.sh models/cube20.stl
verify.gcode: 100 layers, 14 min, 3.5 g (1.17 m), sliced in 4 ms
verify.gcode: 100 layers, 1.17 m of filament, no mistakes found
RESULT: PASS
```

### 6. Docker

The repository ships a multi-stage [Dockerfile](../Dockerfile) with a pinned, SHA-256-verified Blood `0.0.26` build and a non-root runtime user for CLI and `--http` MCP deployments (see also [tools/install.sh](../tools/install.sh) for host installs).

```sh
docker build -t makoslicer .
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/work" makoslicer slice part.stl -o part.gcode
docker run --rm -p 7374:7374 -v "$PWD:/work" -e MAKOSLICER_MCP_TOKEN=change-me \
  makoslicer mcp --http 0.0.0.0:7374 --allow-dir /work
```

### 7. GitHub Actions (untested sketch)

**Not run.** It assumes models in `models/` of the MakoSlicer checkout.

```yaml
name: slice
on: [push]
jobs:
  slice:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v7
      - name: Build MakoSlicer
        run: |
          curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
          sh install.sh --version 0.0.26
          "$HOME/.blood/bin/blood" build makoslicer.main --release -o makoslicer
      - name: Slice
        run: |
          mkdir -p gcode
          for f in models/*.stl; do
            ./makoslicer slice "$f" -o "gcode/$(basename "$f" .stl).gcode"
          done
          ./makoslicer check --bed 250,250,250 gcode/*.gcode
      - uses: actions/upload-artifact@v7
        with:
          name: gcode
          path: gcode/
```

## Troubleshooting

Messages start with `makoslicer: ` unless shown otherwise. Messages about a setting's value name the setting and its limits or choices.

| Message | What to do |
| --- | --- |
| `can't read …` | Check the path. Also seen for a mistyped command |
| `can't write …` | Create the folder, check permissions |
| `… has the name of a model; G-code goes into a file such as model.gcode` | Change `-o` |
| `the name of the file to write has to end in .3mf or .stl` | `convert` writes only these |
| `… MakoSlicer reads STL, OBJ and 3MF files …` | Export in one of these |
| `…: The file is empty.` or `The STL file is cut off: …` | Export again |
| `write --set KEY=VALUE, not …` / `there is no setting called …` | Search with `makoslicer settings` |
| `… is outside the limits …`, `… is not a number.` | Fix the value |
| `Layer height is 0.5 mm, over 80% of the 0.4 mm nozzle, …` | Lower it, or set `nozzle_diameter` |
| `Filament 1 prints at 350 °C, over the 320 °C limit of the hot end.` | Lower the temperature |
| `There are zero walls and zero infill, …` | Raise one |
| `there is no printer called …` / `there is no process variant called …` / `there is no material called …` | Use a name from [Presets](#presets) |
| `the models do not fit beside each other on the bed. …` | Fewer or smaller |
| `The model is 400 mm tall, but the printer reaches only 250 mm.` | Scale, turn, or pick the right printer |
| `The model reaches over the edge of the bed: …` | Smaller model, right bed size, or check the file's positions |
| `The brim reaches over the edge of the bed. …` | Narrower brim, or turn the model |
| `The model is thinner than half a layer.` / `Nothing would be printed: …` | Check scale and units |
| `The printer's own G-code uses {…}, which MakoSlicer can't fill in. …` | Fix your start, end, layer or change G-code |
| `… is not a profile: …` | It must be a valid JSON object |
| `write --bed X,Y,Z in mm, such as 250,250,250` | Use commas |
| `The range …` | Fix `--from`, `--to`, `--step` |
| `Note: Something starts in the air …` | `-s enable_support=1` or `--rotate` |
| `Note: Only 4 mm² touch the bed …` | `-s brim_type=outer_only` |
| `error: …` (exit 2) | Fix the flag. Settings go through `-s` |
| The command never returns | You left out `slice` |
| Exit 1, no message | stdout could not be written (seen with `>/dev/full`) |
