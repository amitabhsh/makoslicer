# The MakoSlicer preview: a user guide

MakoSlicer turns a 3D model into G-code, the file of instructions that a 3D printer follows. This guide covers the preview, which is the part you use in a web browser. It is written for someone who may be new to 3D printing.

> **MakoSlicer has not driven a real printer yet.** Its G-code is checked by a simulator, not by printing. Watch your first prints closely. Check the printer settings before you print.

## Contents

- [Five-minute walkthrough](#five-minute-walkthrough)
- [Words used here](#words-used-here)
- [Starting it](#starting-it)
- [Opening a model](#opening-a-model)
- [The parts of the window](#the-parts-of-the-window)
- [Moving around the 3D view](#moving-around-the-3d-view)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Placing the model](#placing-the-model)
- [Settings](#settings)
- [Presets and profiles](#presets-and-profiles)
- [Looking through the layers](#looking-through-the-layers)
- [Colours](#colours)
- [What happens when you change something](#what-happens-when-you-change-something)
- [Warnings and errors](#warnings-and-errors)
- [Exporting the G-code](#exporting-the-g-code)
- [Narrow windows and dark mode](#narrow-windows-and-dark-mode)
- [Troubleshooting](#troubleshooting)
- [Limits](#limits)
- [More documents](#more-documents)

## Five-minute walkthrough

1. **Start it** with a model of your own:

   ```sh
   ./makoslicer serve mypart.stl --preset "Generic Marlin 220"
   ```

   Pick the preset closest to your printer (see [Presets and profiles](#presets-and-profiles)).
2. **Open the address** it prints, usually `http://127.0.0.1:7373`, in your browser. The program does not open the browser for you.
3. **Look at the model.** Drag to turn the view. Scroll to zoom.
4. **Read the estimate** at the top: print time, filament, cost and layers.
5. **Read any warning** under the estimate. If something starts in the air, tick **Supports** in the settings.
6. **Check for overhangs yourself.** A part that sticks out sideways may need supports even when there is no warning.
7. **Look inside.** Drag the top handle of the layer slider on the right down.
8. **Change one thing**, for example **Infill density**. Watch the print time change.
9. **Press Export G-code.** Your browser saves a `.gcode` file.
10. **Before printing**, check that the temperatures, bed size and start G-code suit your printer and filament.

## Words used here

| Word | Meaning |
|---|---|
| Layer | One flat slice of the print. The printer builds them from the bottom up. |
| Wall | A line that follows the outline of a layer. More walls make a stronger part. |
| Infill | The pattern that partly fills the inside. |
| Support | Extra material under parts that would otherwise hang in the air. You break it off afterwards. |
| Brim | A flat ring around the first layer that helps the part stick to the bed. |
| Bed | The surface the printer prints on. |
| Nozzle | The tip that melted plastic comes out of. |
| Filament | The plastic wire the printer uses. |
| G-code | The text file of moves and temperatures that the printer reads. |
| Slicing | Turning a model into layers and G-code. |

## Starting it

To build the program, see the [README](../README.md). Then:

```sh
./makoslicer model.stl                  # open a model in the preview
./makoslicer serve model.stl            # the same
./makoslicer serve                      # an empty bed; open a model in the page
./makoslicer serve model.stl --port 8000
```

It prints:

```
MakoSlicer is at http://127.0.0.1:7373  (Ctrl+C stops it)
```

Open that address yourself. The default port is 7373. Press Ctrl+C in the terminal to stop.

`serve` also takes `--preset`, `-p profile.json`, `-s key=value`, `--scale`, `--rotate X,Y,Z` and `--copies`.

**The preview answers only the computer it runs on.** It listens on `127.0.0.1` only, so another computer or phone on your network cannot connect. It also refuses requests that use another host name, or that come from another web page. There is no password, so this stops other machines and web pages from using your slicer. Use `127.0.0.1` or `localhost` in the address.

## Opening a model

- Press **Open model** and choose a file, or
- drag a file onto the page and drop it.

Model files can be **STL**, **OBJ** or **3MF**. STEP files are not supported: export STL, OBJ or 3MF from your design program. Dropping a `.json` file loads it as a profile.

If you drop several files, only the first is opened. A new model replaces the old one. Your changed settings stay. The placement and the undo history start again.

## The parts of the window

![The MakoSlicer window with a shark model: settings on the left, the sliced print on a grid bed in the middle, the estimate and a warning above it, the colour key and layer slider on the right](images/ui-overview.png)

**Top bar**

| Control | What it does |
|---|---|
| Model line | File name, size in mm and number of triangles. Also the number of open edges (holes in the surface), if any. |
| **?** | Shows the keyboard shortcuts. |
| **Open model** | Chooses a model file. |
| **Export G-code** | Saves the G-code. |

**Left panel**: profiles, model placement, and settings.

**Middle**: the 3D view, showing the printed lines on the bed. The bed size is written at its front edge when there is room.

**Over the view**

| Control | What it shows or does |
|---|---|
| Print time, Filament, Cost, Layers | The estimate. Filament is in grams and metres. Cost has no currency sign: it uses the setting *filament cost*, a price per kilogram (20 by default). |
| Warnings and errors | Under the estimate. |
| **Colours** box | **Colour by**, the list of line types, **Model outline** and **Fit to model**. Click the title to fold it. |
| Layer slider | Far right. Chooses which layers are shown. |
| Readout | Bottom left. How long the last slice took, step by step. "kept" means a step was reused from the last slice. |
| **Moves in top layer** | Bottom. Shows the top layer only part of the way, in printing order. |

**In the Colours box**

- Click a line type to hide or show it. This changes the picture only, not the print.
- **Model outline** draws your model as a see-through shape over the print.
- **Fit to model** brings the model back into view.

## Moving around the 3D view

| Mouse or trackpad | Result |
|---|---|
| Drag with the left button | Turn (orbit) the view |
| Shift + drag, or drag with the right or middle button | Slide (pan) the view |
| Mouse wheel | Zoom |
| Two-finger trackpad scroll | Pan |
| Pinch on a trackpad, or Ctrl/⌘ + wheel | Zoom |

The page tells a trackpad from a wheel by the size and direction of the scroll. Small steps count as a trackpad, so a mouse with very fine scrolling may pan instead of zoom. Then use Ctrl + wheel. This guide's tests used simulated input, not a physical trackpad or mouse.

On a touch screen: one finger turns, and two fingers pinch to zoom or drag to pan. This was tested with simulated touches only.

## Keyboard shortcuts

**Anywhere** (not while typing in a text or search box)

| Key | Result |
|---|---|
| `?` | Show or hide the shortcut list. Esc also closes it. |
| Ctrl/⌘ + Z | Undo a setting or placement change |
| Ctrl/⌘ + Shift + Z, or Ctrl/⌘ + Y | Redo |

**With nothing selected**

| Key | Result |
|---|---|
| ↑ / ↓ | Show one layer more or less at the top |

**With a layer slider handle selected** (click it, or Tab to it)

| Key | Result |
|---|---|
| ↑ or → / ↓ or ← | Move that handle one layer up or down |
| Page Up / Page Down | Ten layers |
| Home / End | First or last layer |

**With the 3D view selected** (click it first)

| Key | Result |
|---|---|
| Arrow keys | Turn the view |
| Shift + arrow keys | Pan |
| `+` or `=` / `-` | Zoom in / out |
| `f` | Fit to the model |

## Placing the model

Open **Model** in the left panel.

| Control | What it does |
|---|---|
| **Rotate X, Y, Z** | Turn by −90° or +90°, or type any angle. |
| **Scale** | Size in percent. 100 is the size in the file. |
| **Copies** | How many copies to print, 1 to 100. Larger numbers become 100. |
| **Reset placement** | Back to the model as opened. |

After each change the model is set on the bed and arranged again. You cannot drag it to a position of your choice. If the result does not fit, you see "Cannot place" and the old placement stays.

Scale and rotation apply to every copy. If you gave `--scale`, `--rotate` or `--copies` on the command line, the page treats that result as the starting point.

To lay a part flat, try the ±90° buttons until a large flat face is at the bottom.

## Settings

### Quick settings

The panel starts with the settings you are most likely to change. A changed setting is shown in bold with a bar beside it and a **reset** link. **Reset all** appears above the list.

| Setting | Default | Meaning |
|---|---|---|
| Layer height | 0.2 mm | Thickness of each layer. Thinner looks smoother and takes longer. |
| Adaptive layers | off | Layer height changes with the shape. |
| Seam position | Aligned | Where each wall loop starts and ends. It can leave a visible mark. |
| Ironing | No ironing | A last smoothing pass over chosen surfaces. |
| Fuzzy skin | None | A rough, textured surface on walls. |
| Infill density | 15 % | How much of the inside is filled. |
| Infill pattern | Grid | The shape of the infill. |
| Walls | 2 | Number of wall lines. |
| Top layers | 5 | Solid layers under the top. |
| Bottom layers | 3 | Solid layers at the bottom. |
| Outer wall | 120 mm/s | Speed of the outside wall. |
| Inner wall | 200 mm/s | Speed of inner walls. |
| Infill | 200 mm/s | Speed of the infill. |
| Supports | off | Print supports under overhangs. |
| Support type | Tree(auto) | Branching trees, or `Normal(auto)` straight pillars. |
| Support angle | 30° | Surfaces flatter than this, measured from level, get support. |
| Brim | No brim | Where to print a brim. |
| Spiral vase | off | One continuous wall with no top, infill or support. |

These are the defaults without a preset or profile. Many of them have a slider under the box.

![A T-shaped part with Supports ticked: green branching tree supports hold up both arms](images/ui-supports.png)

### All settings and search

Open **All settings** at the bottom of the panel. There are 177. Type in **Search settings** to filter them. Every word you type must appear in the setting's name, key, description or group. Hold the mouse over a setting to read its description. See [SETTINGS.md](SETTINGS.md) for the list.

![The settings panel with All settings open and "support speed" typed in the search box, showing two matching settings](images/ui-settings.png)

## Presets and profiles

### Printer presets

A preset is a starting set of printer settings. You choose it **on the command line when you start**. The page has no preset menu.

```sh
./makoslicer serve model.stl --preset "Generic Marlin 220"
./makoslicer serve model.stl --preset "Generic Klipper 250"
./makoslicer serve model.stl --preset "Generic Klipper 350"
```

These are generic values, not tuned for a particular machine. Without a preset you get Marlin G-code for a 250 mm bed and PLA at 220 °C. Check this against your printer.

### Save and load

- **Save profile** downloads a JSON file named like `shark-profile.json`. It holds all the settings of the last successful slice. While the settings on screen can't be sliced, nothing is saved.
- **Load profile** reads such a file. It also reads OrcaSlicer's JSON profiles. A line then says how many settings were read and how many are not supported. Click it to see their names.

A loaded profile becomes the new starting point, so its values are not marked as changes. The undo history starts again. It stays in the running program until you restart it, even if you reload the page.

**Changes you make in the panel are lost when you reload or close the page.** Save a profile first if you want to keep them.

## Looking through the layers

The slider on the right has two handles. The top one sets the highest layer shown. The bottom one sets the lowest. The numbers beside them are the layer number and its height in mm. You can drag a handle, click the track (the nearer handle jumps there), or use the keys above.

Lower the top handle to see inside:

![The shark model cut open at layer 100, showing wavy gyroid infill inside two walls](images/ui-inside.png)

**Moves in top layer** draws only the first part of the top layer, so you can see the order of printing.

The layer slider changes the picture only. The exported file always holds the whole print.

## Colours

Choose in **Colour by**:

| Choice | Colours show |
|---|---|
| Line type | Walls, infill, top surface, support and so on. This is the default. |
| Speed | The speed set for each line, in mm/s. Blue is slow, red is fast. |
| Line width | Width of each line, in mm. |
| Layer height | Height of each layer, in mm. |
| Tool | Which nozzle or filament prints the line. A print with one filament shows one colour. |

![The shark coloured by speed, with a blue to red scale from 30 to 200 mm/s](images/ui-colours.png)

## What happens when you change something

There is no Slice button. Each change to a setting or to the placement slices the print again, and the picture and estimate update. Steps that the change cannot affect are reused. If you keep changing while a slice is running, the latest values are sliced next.

Times measured for this guide, on one Linux virtual machine (2 cores of an Intel Xeon at 2.30 GHz, 16 GB), with headless Chromium drawing in software. They are from a few changes each, and your computer will differ.

| Model | Triangles | Opening | After changing the wall count |
|---|---|---|---|
| 20 mm cube | 12 | 0.8 s | 11 to 16 ms |
| Shark | 100,060 | 2.4 s | 0.30 to 0.44 s |
| Large test model | 4,004,000 | 17 s | 0.55 to 0.77 s |

For comparisons with OrcaSlicer, see [BENCHMARK.md](BENCHMARK.md).

## Warnings and errors

A **warning** (orange bar) does not stop the slice. An **error** (red) means the last request failed.

| Message | What it means, and what to do |
|---|---|
| Something starts in the air … mm above the bed | Part of a layer has nothing under it. Tick **Supports**, or turn the model. |
| … was not a closed shape and has been repaired | The model had holes. Look through the layers before printing. |
| Only … mm² touch the bed under … mm of height | A tall part on a small base may fall over. Choose a **Brim**. |
| The skirt was left out | A skirt (a loop around the print) does not fit on the bed. |
| The prime tower was in the way … | Only with several filaments. The tower was moved. |
| Cannot open … | The file is not a readable STL, OBJ or 3MF. The message says why. |
| Cannot place: That does not fit on the bed. | Use a smaller scale or fewer copies, or turn the model. |
| Cannot slice: … | For example, the model is taller than the printer reaches. Export is greyed out until a slice succeeds. |
| The printer's own G-code uses {…} | Your start, end or other custom G-code has a placeholder that MakoSlicer cannot fill in. Change or remove it. |
| The slicer is not answering | The program has stopped. Start it again, then change a setting or reload. |

**No warning does not mean the print will work.** For example, the T-shaped part above shows no warning with supports off, although its arms stick out into the air.

## Exporting the G-code

Press **Export G-code**. The browser saves a file named after the model, such as `shark.gcode`, wherever it puts downloads. It holds the print with the settings on screen. If a slice is still running, the download waits for it.

Then check the file suits your printer. To have MakoSlicer look it over:

```sh
./makoslicer check shark.gcode
```

This check does not replace watching the print.

## Narrow windows and dark mode

The page follows your system's light or dark setting. There is no switch in the page.

![The preview in dark mode with a gear model](images/ui-dark.png)

In a window 760 pixels wide or narrower, the settings move to a sheet at the bottom. The **Settings** bar switches it between half height, tall and closed. The Colours box starts folded. Some labels are hidden.

<img src="images/ui-phone.png" alt="The preview at phone width: estimate and warning at the top, shark model in the middle, settings sheet below" width="300">

A real phone cannot connect to the preview, because it [answers only its own computer](#starting-it).

## Troubleshooting

**"port 7373 is in use; choose another with --port"**
Another program, perhaps another MakoSlicer, has the port. Run `./makoslicer serve model.stl --port 7374` and open that address.

**The page will not load**
Check that the program is still running, and that the port in the address matches. From another computer it will not work.

**"Open the preview at http://127.0.0.1:…"**
You used a different host name. Use `127.0.0.1` or `localhost`.

**The 3D view is blank**
The view needs WebGL2. Check that your browser has it and that hardware acceleration is not blocked. Without WebGL2 the page says so, and the numbers and export still work.

**A big model is slow**
Opening takes longest (see the table above). Wait for the estimate to appear. Hiding line types or lowering the top layer may make turning the view lighter; this was not measured. You can also slice without the preview: see [HEADLESS.md](HEADLESS.md). Uploads over 1 GB are refused.

**My settings are gone**
Reloading the page forgets changes made in the panel. See [Save and load](#save-and-load).

## Limits

- The preview was tested **only in Chromium, with software drawing**. Safari, Firefox, physical phones and graphics cards are untested.
- There is **no login**. It is for use on your own computer.
- It has not been tested with a real printer.
- The server handles one request at a time. Using two tabs at once was not tested; both would share one model.
- Models cannot be dragged around the bed.

## More documents

- [HEADLESS.md](HEADLESS.md): slicing from the command line
- [MCP.md](MCP.md): using MakoSlicer from an AI assistant
- [SETTINGS.md](SETTINGS.md): every setting
- [BENCHMARK.md](BENCHMARK.md): speed and output measurements
