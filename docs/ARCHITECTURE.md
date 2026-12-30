# Architecture

```
model.load ─► cut.slabs/cut.slice ─► walls.build ─► surf.classify ─► infill.fill ─┐
 (STL 3MF OBJ)   (layers of Polys)      │                 │                         ├─► order ─► gcode.write
                                        └─► support.plan, adhesion ────────────────┘
engine runs the stages in parallel over layers and caches each stage for live re-slicing.
```

Units: whole micrometres (`i64`) in the plane and for heights inside the engine; millimetres (`f64`)
in `conf`; `conf.um(mm)` converts. An area is a `geom.Polys`: outer outlines counterclockwise, holes
clockwise, never crossing.

| Package | Owns | Depends on |
|---|---|---|
| `geom` | polygons: booleans, offset, clipping, simplify, islands | – |
| `model` | meshes, reading and writing files, repair, placing on the plate | – |
| `conf` | settings, profiles | – |
| `path` | what the nozzle does | `geom` |
| `cut` | layer heights, mesh → outlines | `geom model conf path` |
| `walls` | perimeters, thin walls, gap fill, fuzzy skin, overhang marking | `geom conf path` |
| `surf` | which parts of a layer are top, bottom, bridge, solid, sparse | `geom conf` |
| `infill` | patterns | `geom conf` |
| `support` | normal and tree supports, raft, brim, skirt | `geom conf path` |
| `gcode` | order, seams, travel, retraction, cooling, writing, time estimate | `geom conf path` |
| `tower` | the prime tower | `geom conf path` |
| `calib` | calibration prints | `geom model conf path` |
| `engine` | the pipeline | all |
| `app` | command line and live preview | all |

## Interfaces

```blood
// model
pub fn model.load(name: str, bytes: [u8]) -> model.Scene fails { model.BadFile }
pub fn model.write_stl(m: model.Mesh) -> Vec<u8>
pub fn model.weld(corners: [model.V3]) -> model.Mesh        // three corners per triangle
pub fn model.Mesh.repaired(m: model.Mesh) -> model.Mesh     // drops degenerate and doubled triangles, unifies winding
pub fn model.Mesh.open_edges(m: model.Mesh) -> u64          // 0 for a closed mesh
pub fn model.Mesh.transformed(m: model.Mesh, t: model.Transform) -> model.Mesh
pub fn model.Mesh.volume(m: model.Mesh) -> f64              // mm³
pub fn model.arrange(mut s: model.Scene, bed_x: f64, bed_y: f64, gap: f64) -> bool

// conf
pub fn conf.Settings.set(mut s: conf.Settings, key: str, value: str) fails { conf.Unknown, conf.BadValue }
pub fn conf.load_profile(mut s: conf.Settings, json: [u8]) -> conf.Report fails { conf.BadProfile }
pub fn conf.Settings.problems(s: conf.Settings) -> Vec<str>
pub fn conf.keys() -> Vec<conf.KeyInfo>                     // key, type, unit, category, default, help

// cut
pub fn cut.slabs(m: model.Mesh, s: conf.Settings) -> Vec<path.Slab>
pub fn cut.slice(m: model.Mesh, slabs: [path.Slab], s: conf.Settings) -> Vec<geom.Polys> needs { std.tasks.Tasks }

// walls: one layer of one object
pub struct walls.Out { paths: Vec<path.Path>, inner: geom.Polys }
pub fn walls.build(area: geom.Polys, below: geom.Polys, layer: u64, height: i64, s: conf.Settings) -> walls.Out
// `inner` is the area inside the innermost wall's centre-side edge: where infill goes, before overlap.

// surf: all layers of one object
pub struct surf.Areas { top: geom.Polys, bottom: geom.Polys, bridge: geom.Polys, bridge_angle: f64,
                        internal_bridge: geom.Polys, solid: geom.Polys, sparse: geom.Polys }
pub fn surf.classify(outlines: [geom.Polys], inner: [geom.Polys], heights: [i64], s: conf.Settings) -> Vec<surf.Areas> needs { std.tasks.Tasks }

// infill
pub fn infill.lightning(areas: [geom.Polys], tops: [geom.Polys], spacing: i64, s: conf.Settings) -> Vec<Vec<geom.Line>>
pub struct infill.Spec { pattern: conf.Pattern, spacing: i64, density: f64, angle: f64, layer: u64, z: i64, height: i64, connect: bool }
pub fn infill.fill(area: geom.Polys, s: infill.Spec) -> Vec<geom.Line>

// support: all layers of the plate
pub struct support.Areas { body: geom.Polys, interface: geom.Polys }
pub fn support.plan(outlines: [geom.Polys], slabs: [path.Slab], s: conf.Settings) -> Vec<support.Areas> needs { std.tasks.Tasks }
pub fn support.paths(a: support.Areas, layer: u64, slab: path.Slab, s: conf.Settings) -> Vec<path.Path>
pub fn support.skirt(first: geom.Polys, s: conf.Settings) -> Vec<path.Path>
pub fn support.brim(first: geom.Polys, s: conf.Settings) -> Vec<path.Path>
pub fn support.raft(first: geom.Polys, s: conf.Settings) -> Vec<path.Layer>   // layers to put below; the engine lifts the rest

// tower: after gcode.order, before gcode.write
pub fn tower.build(mut plan: path.Plan, s: conf.Settings) needs { std.tasks.Tasks }
pub fn tower.footprint(plan: path.Plan, s: conf.Settings) -> geom.Polys

// calib
pub fn calib.make(kind: calib.Kind, mut s: conf.Settings, from: f64, to: f64, step: f64) -> calib.Test fails { calib.Bad }
pub fn calib.apply(mut plan: path.Plan, steps: [calib.Step])

// gcode
pub struct gcode.Stats { seconds: f64, filament_mm: Vec<f64>, filament_g: Vec<f64>, cost: f64, layers: u64, by_role: Vec<(path.Role, f64)> }
pub struct gcode.Out { text: Vec<u8>, stats: gcode.Stats }
pub fn gcode.order(mut plan: path.Plan, s: conf.Settings) needs { std.tasks.Tasks }   // order, direction, seams
pub fn gcode.write(plan: path.Plan, s: conf.Settings) -> gcode.Out needs { std.tasks.Tasks }
```

## The live preview

`app/server.blood` serves `app/web` and a small API on 127.0.0.1. An `engine.Session` keeps what every stage made. When
settings change, `engine/stages.blood` says which stage each key first matters to, and only that stage and the later ones
run again. A key that isn't listed there repeats everything, so forgetting one costs time but is never wrong.

The answer to `POST /api/slice` is binary: `MAKO0001`, the length of a JSON head, the head (statistics, times, layers),
and 32 bytes for each line: x0, y0, x1, y1, z, width, height as `f32`, role and tool as `u8`, speed as `u16`.

## Why it is fast

- Every stage runs over the layers in parallel, and integers make geometry exact without extra precision.
- Mesh triangles are sorted into layers once, and outlines are chained by mesh edge, not by searching for near points.
- Work that can't change anything is skipped by cheap, exact tests: layers with the same outline share their walls, and
  surfaces are worked out only where one layer doesn't cover another.
- G-code is written layer by layer in parallel, with its own number formatting.
