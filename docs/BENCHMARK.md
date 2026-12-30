# Benchmark against OrcaSlicer 2.5.5

Measured on 29 December 2026 with `bench/suite.py`: 67 cases, whose raw numbers are in `bench/results.jsonl`.

**On nine real models MakoSlicer is 4 to 12 times faster than OrcaSlicer, typically 6 times.** On simple shapes made for testing it is 11 to 30 times faster. It uses about a third of the memory.

- **Machine:** a Linux virtual machine (Ubuntu 22.04, arm64, 4 cores, 4 GB) on an Apple silicon Mac. Neither program ran on macOS itself.
- **Programs:** MakoSlicer 0.1, a release build with Blood 0.0.26, and the official OrcaSlicer 2.5.5 Linux build, run from its command line without a window.
- **Settings:** OrcaSlicer's own profiles for a Voron 2.4, 0.20 mm layers and PLA, given to both. The brim was off.
- **Time:** the whole run, from starting the program to the finished G-code file. Each number is the median of five runs after one that warms the disk cache; the two programs take turns. The 3-million-triangle ball and the boat on one core have two runs.
- **Print minutes** come from one clock for both files: the motion planner in `tools/check_gcode.py`, which belongs to neither slicer.

## Real models

3DBenchy, four parts of the Voron 2.4 printer, and four 3D scans scaled to 100 mm.

![MakoSlicer sliced nine real models 4.0 to 12.1 times faster than OrcaSlicer 2.5.5.](images/bench-time.svg)

| Model | Triangles | Mako s | Orca s | Faster | Memory MB, Mako / Orca | Filament m | Print minutes |
|---|---|---|---|---|---|---|---|
| benchy | 225,706 | 0.173 | 1.34 | **7.8×** | 62 / 214 | 3.80 / 3.88 | 38 / 43 |
| voron-drive | 35,520 | 0.189 | 1.30 | **6.9×** | 51 / 198 | 5.52 / 5.71 | 46 / 49 |
| voron-joint | 29,488 | 0.246 | 1.51 | **6.2×** | 88 / 220 | 7.92 / 7.99 | 64 / 68 |
| voron-filter | 43,928 | 0.344 | 2.16 | **6.3×** | 83 / 222 | 19.76 / 20.65 | 131 / 139 |
| voron-thread | 79,822 | 0.077 | 0.930 | **12.1×** | 32 / 159 | 1.81 / 1.91 | 16 / 19 |
| armadillo | 99,976 | 0.567 | 3.48 | **6.1×** | 161 / 340 | 9.71 / 10.08 | 96 / 115 |
| dragon | 249,882 | 0.846 | 3.37 | **4.0×** | 120 / 305 | 3.85 / 4.16 | 56 / 67 |
| nefertiti | 99,938 | 0.338 | 2.51 | **7.4×** | 91 / 270 | 11.02 / 11.16 | 78 / 88 |
| lucy | 99,970 | 0.577 | 2.58 | **4.5×** | 113 / 265 | 4.31 / 4.39 | 56 / 60 |

![On nine real models, OrcaSlicer's peak memory was 2.1 to 5.1 times MakoSlicer's.](images/bench-memory.svg)

## Shapes made for testing

| Model | Triangles | Mako s | Orca s | Faster | Memory MB, Mako / Orca | Filament m | Print minutes |
|---|---|---|---|---|---|---|---|
| cube20 | 12 | 0.005 | 0.101 | **19.1×** | 10 / 103 | 1.29 / 1.31 | 8 / 10 |
| tee | 28 | 0.012 | 0.152 | **12.5×** | 10 / 112 | 5.44 / 5.45 | 39 / 42 |
| gear | 1,752 | 0.078 | 1.22 | **15.6×** | 75 / 232 | 16.66 / 16.81 | 119 / 118 |
| calib | 12,192 | 0.033 | 0.469 | **14.4×** | 19 / 134 | 6.26 / 6.52 | 44 / 44 |
| plate25 | 1,964 | 0.084 | 0.944 | **11.2×** | 58 / 223 | 18.37 / 18.52 | 134 / 132 |
| shark | 100,060 | 0.067 | 1.02 | **15.1×** | 38 / 191 | 8.95 / 9.32 | 58 / 65 |
| vase | 200,000 | 0.256 | 3.99 | **15.6×** | 157 / 436 | 33.68 / 33.87 | 171 / 212 |
| lattice | 2,880 | 0.171 | 5.10 | **29.9×** | 108 / 567 | 24.67 / 23.71 | 307 / 400 |
| bumpy1m | 1,002,000 | 0.289 | 5.13 | **17.8×** | 122 / 515 | 42.99 / 43.57 | 221 / 251 |

## Settings

![On 3DBenchy, MakoSlicer was 3.5 to 12.3 times faster across 17 changed settings, least at 0.08 mm layers.](images/bench-settings.svg)

| Setting | Boat, Mako s | Orca s | Faster | Voron part, Mako s | Orca s | Faster |
|---|---|---|---|---|---|---|
| layer 0.08 | 0.728 | 2.56 | 3.5× | 0.684 | 2.77 | 4.0× |
| layer 0.12 | 0.366 | 1.96 | 5.4× | 0.352 | 2.00 | 5.7× |
| layer 0.28 | 0.144 | 1.41 | 9.8× | 0.171 | 1.22 | 7.2× |
| infill 0% | 0.205 | 1.77 | 8.7× | 0.181 | 1.41 | 7.8× |
| infill 40% | 0.190 | 1.56 | 8.2× | 0.204 | 1.46 | 7.2× |
| infill 100% | 0.181 | 1.47 | 8.1× | 0.183 | 1.53 | 8.4× |
| gyroid | 0.191 | 1.53 | 8.0× | 0.202 | 1.46 | 7.2× |
| cubic | 0.184 | 1.53 | 8.3× | 0.192 | 1.42 | 7.4× |
| honeycomb | 0.185 | 1.52 | 8.2× | 0.196 | 1.43 | 7.3× |
| lightning | 0.203 | 1.61 | 7.9× | 0.189 | 1.48 | 7.8× |
| classic walls | 0.131 | 1.61 | 12.3× | 0.148 | 1.15 | 7.8× |
| variable walls | 0.204 | 1.67 | 8.2× | 0.198 | 1.43 | 7.2× |
| 6 walls | 0.235 | 1.55 | 6.6× | 0.293 | 1.54 | 5.3× |
| tree supports | 0.265 | 2.23 | 8.4× | 0.205 | 1.46 | 7.1× |
| straight supports | 0.264 | 1.81 | 6.8× | 0.197 | 1.44 | 7.3× |
| ironing | 0.188 | 1.53 | 8.1× | 0.198 | 1.45 | 7.3× |
| fuzzy skin | 0.227 | 1.74 | 7.7× | 0.328 | 2.19 | 6.7× |

## Size

The same bumpy ball with more and more triangles.

![From 10 thousand to 3 million triangles, MakoSlicer took 0.14 to 0.86 seconds and OrcaSlicer 2.4 to 18.9 seconds.](images/bench-size.svg)

| Model | Triangles | Mako s | Orca s | Faster | Memory MB, Mako / Orca | Filament m | Print minutes |
|---|---|---|---|---|---|---|---|
| bumpy10k | 10,200 | 0.144 | 3.41 | **23.7×** | 90 / 334 | 42.92 / 43.52 | 226 / 257 |
| bumpy30k | 30,276 | 0.144 | 2.43 | **16.9×** | 100 / 367 | 42.97 / 43.56 | 222 / 253 |
| bumpy100k | 100,488 | 0.164 | 2.81 | **17.2×** | 114 / 391 | 42.99 / 43.57 | 220 / 251 |
| bumpy300k | 301,400 | 0.185 | 3.10 | **16.8×** | 115 / 458 | 42.99 / 43.57 | 220 / 251 |
| bumpy1m | 1,002,000 | 0.332 | 5.23 | **15.8×** | 121 / 510 | 42.99 / 43.57 | 221 / 251 |
| bumpy3m | 3,003,288 | 0.856 | 18.9 | **22.1×** | 367 / 791 | 42.99 / 43.57 | 221 / 251 |

## Processor cores

Seconds for Mako / Orca.

| Model | 1 core | 2 cores | 4 cores |
|---|---|---|---|
| benchy | 0.510 / 3.75 (7.3×) | 0.292 / 2.13 (7.3×) | 0.195 / 1.36 (7.0×) |
| plate25 | 0.182 / 2.07 (11.4×) | 0.118 / 1.15 (9.8×) | 0.082 / 0.742 (9.0×) |
| bumpy1m | 0.519 / 9.92 (19.1×) | 0.360 / 6.43 (17.9×) | 0.267 / 4.60 (17.2×) |

## What to keep in mind

- **Where the lead is smallest:** thin layers (3.5 times at 0.08 mm on the boat) and detailed scans (4 times on the dragon). Most of MakoSlicer's time there goes into variable-width walls.
- **The two don't do the same work.** OrcaSlicer has more features, and some of its time goes into them.
- **OrcaSlicer needs about 0.08 s to start.** That is most of its time on the cube, and little on large models.
- **Times vary.** Within a case the runs are usually 5 to 20 percent apart, in a few cases up to 80, since the machine was in use. That is why these are medians.
- **The profiles were read from OrcaSlicer's binary caches** by a decoder of our own. MakoSlicer supports most of their settings, but not all: it read 29 of 59 for the printer, 87 of 111 for the process and 17 of 66 for the filament.
- **Fewer minutes are not proof of a better print.** Nothing here was printed. Supports differ most: MakoSlicer's use less material, and only a real print shows whether they hold.
- **The 0.08 mm rows are older than the program.** A later change made shells of many thin layers faster to work out; those rows were not measured again. At 0.2 mm that change left the G-code identical.
- **Some shapes are slow.** An outline with thousands of thin spikes a tenth of a millimetre apart takes 10 to 20 seconds.

## What it found

The first benchmark used only shapes made for testing, and gave 10 to 29 times. The real models brought that down, and showed a fault: on about 1 layer in 150, rounding left a hole of about a millimetre in a variable-width wall. It is fixed, has a test, and `tools/check_gcode.py --every-layer` now compares every layer with the model.

The test models are not part of this repository. [CREDITS.md](CREDITS.md) says where they come from.

## Repeat it

```sh
python3 tools/make_models.py --sizes /tmp/models
python3 bench/fetch_models.py /tmp/real          # downloads the real models
python3 bench/suite.py --mako ./makoslicer --orca-run ./run_orca.sh --profiles machine.json process.json filament.json \
    --models /tmp/models --real /tmp/real --out /tmp/suite --runs 5
python3 bench/charts.py                         # the charts, from bench/results.jsonl
```

`run_orca.sh` starts OrcaSlicer on your machine; `bench/compare.py` says what it has to print.
