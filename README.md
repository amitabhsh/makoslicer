# MakoSlicer

A fast 3D-printing slicer written in [Blood](https://github.com/anomalyco/blood). It turns 3D models (STL, 3MF, OBJ) into G-code, the instructions that a 3D printer follows, for Klipper, Marlin and RepRapFirmware printers.

It is one small program that you can use in three ways:

| | Use it for | Start it with |
|---|---|---|
| **[Headless](docs/HEADLESS.md)** | scripts, servers, build pipelines | `makoslicer slice model.stl -o model.gcode` |
| **[MCP server](docs/MCP.md)** | AI assistants such as Claude | `makoslicer mcp` |
| **[Browser](docs/UI.md)** | seeing the print and trying settings live | `makoslicer model.stl` |

![The browser preview with a sliced shark, its layers coloured by kind of line, and the settings beside it](docs/images/ui-overview.png)

## Install

Install with [tools/install.sh](tools/install.sh) (downloads the release tarball for macOS arm64 or Linux x86-64/arm64, verifies `SHA256SUMS.txt`, and prints MCP config snippets):

```sh
sh tools/install.sh --dry-run    # inspect URLs and config snippets first
sh tools/install.sh
```

Or download the archive manually from [Releases](../../releases) (macOS 15+ Apple silicon, Linux x86-64 or arm64):

```sh
tar xzf makoslicer-0.2.0-*.tar.gz
cd makoslicer-0.2.0-*/
xattr -d com.apple.quarantine makoslicer    # Mac only: the program isn't signed by Apple
./makoslicer --version
```

A multi-stage [Dockerfile](Dockerfile) is also included for containerized CLI and HTTP MCP deployments.

## Build it yourself

You need Blood 0.0.26 and Clang 16 or newer. On a Mac: macOS 15 or later on Apple silicon, and the Xcode Command Line Tools (`xcode-select --install`).

```sh
# Blood's own installer. It checks the download and writes to ~/.blood
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh
sh install.sh --version 0.0.26
export PATH="$HOME/.blood/bin:$PATH"

blood build makoslicer.main --release -o makoslicer
```

## Headless: no window, no browser

```sh
./makoslicer slice model.stl -o model.gcode
./makoslicer slice model.stl -o model.gcode --json          # the result as JSON, for scripts
./makoslicer prepare model.stl -o model.gcode               # auto-orient, auto-supports/brim, slice and verify (omit -o for dry-run)
./makoslicer profiles                                       # discover local OrcaSlicer/BambuStudio/QIDIStudio JSON profiles
./makoslicer analyze model.stl                              # pre-flight checks: overhangs, islands, bridges, bed fit
./makoslicer orient model.stl                               # rank build-plate orientations by geometry and slice time
./makoslicer preview model.stl -o preview.png               # render sliced toolpaths as PNG or SVG
./makoslicer slice model.stl -o model.gcode -s layer_height=0.12 -s enable_support=1
./makoslicer slice model.stl -o model.gcode -p machine.json -p process.json -p filament.json
./makoslicer check model.gcode                              # look a G-code file over for mistakes
```

Nothing is opened and nothing is asked; a failure ends with a sentence on standard error and a non-zero exit code. `--variant` and `--material` apply built-in process and filament presets, `-p` reads OrcaSlicer's JSON profiles too (resolving `inherits` chains with `--profile-dir` and reporting unsupported keys), Klipper start G-code calling `PRINT_START` or `START_PRINT` skips prepended heating commands so your macro owns heating order, `--thumbnail` embeds a 300×300 PNG preview in G-code headers, and `--json` works across `slice`, `prepare`, `analyze`, `orient`, `preview`, `profiles`, `info`, `check`, `settings`, `convert` and `calibrate`.

**[Headless guide](docs/HEADLESS.md)**: every command and option, JSON fields, profiles, recipes for scripts and pipelines.

## MCP: let an AI assistant slice

`makoslicer mcp` is a [Model Context Protocol](https://modelcontextprotocol.io) server. Nothing else has to be installed. In Claude Code:

```sh
claude mcp add makoslicer -- /full/path/to/makoslicer mcp
```

Then ask, for example, "How long would bracket.stl take at 0.2 and 0.28 mm layers, with and without supports?" The assistant gets fourteen tools (`prepare_print`, `discover_profiles`, `slice`, `compare_settings`, `list_settings`, `model_info`, `check_gcode`, `calibrate`, `convert_model`, `analyze_printability`, `find_orientation`, `render_preview`, `inspect_profile`, `save_profile`), five workflow prompts, four `makoslicer://` JSON resources (`presets`, `variants`, `materials`, `settings`), and `notifications/progress` updates over stdio. Pass `--allow-dir DIR` and `--read-only` to sandbox filesystem access (exposing 10 read-only tools), or `--http HOST:PORT` (`--token` / `MAKOSLICER_MCP_TOKEN`) to serve Streamable HTTP with `GET /health` and `POST /mcp`. It never talks to a printer, and it replaces a file only when told to.

For agent integrations, see [skills/makoslicer/SKILL.md](skills/makoslicer/SKILL.md), [server.json](server.json), and [examples/agent_workflow.py](examples/agent_workflow.py).

**[MCP guide](docs/MCP.md)**: setup for other assistants, every tool/prompt/resource, sandboxing, HTTP mode, and safety.

## Browser: see it before you print it

```sh
./makoslicer model.stl            # then open http://127.0.0.1:7373
```

There is no Slice button. Drag a slider and the whole print changes; cut through the layers to look inside; export the G-code when it looks right. The page answers only your own computer.

| | |
|---|---|
| ![The shark cut open, with wavy gyroid infill inside](docs/images/ui-inside.png) | ![A T-shaped model with tree supports under its arms](docs/images/ui-supports.png) |

**[Browser guide](docs/UI.md)**: every control and shortcut, and a five-minute walk-through for beginners.

## Speed and resources

Whole runs on nine real models: 3DBenchy, four printer parts and four 3D scans. The middle value, with the range:

| | MakoSlicer | OrcaSlicer 2.5.5 | |
|---|---|---|---|
| Time | 0.34 s (0.08 to 0.85) | 2.2 s (0.9 to 3.5) | 4 to 12 times faster |
| Peak memory | 88 MB (32 to 161) | 222 MB (159 to 340) | 2 to 5 times less |
| Processor time, all cores | 1.1 s (0.2 to 3.0) | 7.6 s (3.1 to 12.3) | 4 to 17 times less |

The program is one file of under 3 MB. It uses every processor core while it slices. Waiting for work, it uses no processor time: the MCP server holds about 4 MB, and the browser preview with a 100,000-triangle model about 16 MB before its first slice.

![MakoSlicer sliced nine real models 4.0 to 12.1 times faster than OrcaSlicer 2.5.5.](docs/images/bench-time.svg)

Both ran in a Linux virtual machine on an Apple silicon Mac. OrcaSlicer has more features, and some of its time goes into them. **[Benchmarks](docs/BENCHMARK.md)** has the method, all 67 cases, the weakest ones, and how to repeat it.

## What it does

- **Walls** of variable width, thin walls, scarf seams, overhang speeds, fuzzy skin, spiral vase
- **Infill** in 25 patterns, among them gyroid, lightning, cubic, honeycomb and two TPMS surfaces; ironing; combined layers
- **Supports** as trees or straight, with interface layers; raft, brim, brim ears, skirt
- **Several filaments** by kind of line (walls, infill, supports), with a prime tower
- **Layers** of adaptive height; arcs; cooling; pressure advance; excluded objects
- **Calibration** prints for temperature, flow, pressure advance, highest flow, retraction and tolerance

## Documentation

| | |
|---|---|
| [Headless guide](docs/HEADLESS.md) | commands, options, scripting |
| [MCP guide](docs/MCP.md) | setup, tools, safety |
| [Browser guide](docs/UI.md) | the window, controls, first steps |
| [Settings](docs/SETTINGS.md) | all 177 settings with ranges and defaults |
| [Benchmarks](docs/BENCHMARK.md) | speed and memory against OrcaSlicer |
| [Feature comparison](docs/PARITY.md) | OrcaSlicer's features, with everything that is missing here |
| [Architecture](docs/ARCHITECTURE.md) | how the parts fit together |
| [Credits](docs/CREDITS.md) | what this builds on |

## Develop

```sh
blood check && blood lint && blood test                  # everything
python3 app/embed.py                                     # after changing app/web
python3 tools/make_models.py /tmp/models                 # test models (three of them are in models/)
python3 tools/check_gcode.py out.gcode --stl model.stl --every-layer   # the independent simulator (needs numpy)
python3 tools/test_server.py ./makoslicer model.stl      # the browser preview's server
python3 tools/test_mcp.py ./makoslicer model.stl         # the MCP server
python3 tools/settings_doc.py ./makoslicer               # docs/SETTINGS.md
```

[AGENTS.md](AGENTS.md) has the rules, above all the first: this is a clean-room project, written without looking at another slicer's source code.

## License and credits

[MIT](LICENSE). MakoSlicer is not affiliated with OrcaSlicer, Voron Design or any other project named here; the names only say what is compared. It was written with AI assistance. [Credits](docs/CREDITS.md) lists what it builds on, where the benchmark models come from, and what to include if you give away compiled programs.
