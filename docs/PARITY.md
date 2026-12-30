# Feature parity with OrcaSlicer 2.5

Every feature we found in OrcaSlicer's user documentation (December 2026), and where MakoSlicer stands. The inventory was made from the wiki and the release notes; a few pages could not be read, so it is not complete.

| Importance | Features | Done | Partial | Missing |
|---|---|---|---|---|
| core | 18 | 18 | 0 | 0 |
| common | 47 | 25 | 6 | 16 |
| niche | 65 | 24 | 4 | 37 |
| **all** | **130** | **67** | **10** | **53** |

“Core” is what most prints need, “common” is widely used, “niche” is for special cases.

## Files and models

| Feature | Status | Notes |
|---|---|---|
| [3MF project export](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | partial | models only; settings are saved as a separate profile |
| [STL export](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | done | `makoslicer convert` |
| [Reload from disk (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_1) | missing |  |
| [Cut tool](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_cutting_tool) | missing |  |
| [Emboss (3D text)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_emboss) | missing |  |
| [Design tab (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |

## Plate and objects

| Feature | Status | Notes |
|---|---|---|
| [Auto arrange](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_2) | done | does not turn parts |
| [Toolhead collision volumes (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing | all objects are printed layer by layer |
| [Mesh boolean](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_mesh_boolean) | missing | overlapping shells merge when sliced |
| [Assemble tool](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_2) | missing |  |
| [Precise seam modifiers (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |

## Quality

| Feature | Status | Notes |
|---|---|---|
| [Adaptive variable layer height](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_variable_layer_height) | done |  |
| [Smooth variable layer height](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_variable_layer_height) | partial | neighbouring heights change gradually; no control for it |
| [Manual variable layer height](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_variable_layer_height) | missing |  |
| [Seam position Aligned](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_seam) | done |  |
| [Seam position Nearest](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_seam) | done |  |
| [Seam painting](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_seam_painting) | missing |  |
| [Scarf joint seam](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_seam) | done |  |
| [Conditional scarf joint](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_seam) | missing |  |

## Walls

| Feature | Status | Notes |
|---|---|---|
| [Classic wall generator](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | done |  |
| [Arachne wall generator](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | done | own variable-width method; line-count changes step instead of tapering |
| [Wall transition angle](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | missing |  |
| [Wall transition length](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | done |  |
| [Minimum wall width](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | done |  |
| [Minimum feature size](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_wall_generator) | done |  |

## Infill

| Feature | Status | Notes |
|---|---|---|
| [Monotonic](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Monotonic line](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Rectilinear](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Aligned Rectilinear](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Zig Zag](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Cross Zag](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | missing |  |
| [Locked Zag](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | missing |  |
| [Line](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Grid](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Triangles](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Tri-hexagon](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Cubic](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Adaptive Cubic](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | partial | prints plain cubic |
| [Quarter Cubic](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Support Cubic](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | partial | prints plain cubic |
| [Lightning](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Honeycomb](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [3D Honeycomb](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Lateral Honeycomb](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Lateral Lattice](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Cross Hatch](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [TPMS-D](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [TPMS-FK](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Gyroid](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Gyroid Optimized](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | missing |  |
| [Concentric](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Spiral Inset](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | missing |  |
| [Hilbert Curve](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | done |  |
| [Adaptive density for gyroid and TPMS](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_patterns) | missing |  |
| [Sparse infill smooth corners](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_2) | missing |  |
| [Sparse infill flow ratio modifier](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_4) | missing |  |

## Surfaces

| Feature | Status | Notes |
|---|---|---|
| [Top and bottom shells](https://github.com/OrcaSlicer/OrcaSlicer/wiki/strength_settings_top_bottom_shells) | done | slopes are backed too |
| [Ironing](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_ironing) | done |  |
| [Extra bridge layers (beta)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_4) | missing |  |
| [Texture displacement (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Paint-on fuzzy skin](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_paint_on_fuzzy_skin) | missing | fuzzy skin for the whole object works |

## Supports

| Feature | Status | Notes |
|---|---|---|
| [Standard support](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_support) | done |  |
| [Organic tree style](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | done | one tree style |
| [Tree Slim style](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | missing |  |
| [Tree Strong style](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | missing |  |
| [Tree tip diameter](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | missing | fixed |
| [Tree branch density](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | partial | through the branch distance |
| [Support painting](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_support_painting) | missing |  |
| [Support filament](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_filament) | done | also for the interface |

## Adhesion

| Feature | Status | Notes |
|---|---|---|
| [Brim](https://github.com/OrcaSlicer/OrcaSlicer/wiki/others_settings_brim) | done |  |
| [Brim ears painting](https://github.com/OrcaSlicer/OrcaSlicer/wiki/prepare_brim_ears_painting) | missing | automatic ears work |
| [Skirt](https://github.com/OrcaSlicer/OrcaSlicer/wiki/others_settings_skirt) | done |  |
| [Raft](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_raft) | done |  |
| [Auto brim for tree supports](https://github.com/OrcaSlicer/OrcaSlicer/wiki/support_settings_tree) | done | trunks get a wider foot |

## Speed and cooling

| Feature | Status | Notes |
|---|---|---|
| [Initial layer speed](https://github.com/OrcaSlicer/OrcaSlicer/wiki/speed_settings_initial_layer_speed) | done |  |
| [Other layers speed](https://github.com/OrcaSlicer/OrcaSlicer/wiki/speed_settings_other_layers_speed) | done |  |
| [Overhang speed](https://github.com/OrcaSlicer/OrcaSlicer/wiki/speed_settings_overhang_speed) | done |  |
| [Travel speed](https://github.com/OrcaSlicer/OrcaSlicer/wiki/speed_settings_travel) | done |  |
| [Acceleration](https://github.com/OrcaSlicer/OrcaSlicer/wiki/speed_settings_acceleration) | done |  |
| [Smarter travel planning (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | partial | `reduce_crossing_wall` goes around walls |
| [Role-based wipe speed](https://github.com/OrcaSlicer/OrcaSlicer/wiki/quality_settings_seam) | missing |  |

## Multi-material

| Feature | Status | Notes |
|---|---|---|
| [Prime tower](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_prime_tower) | done |  |
| [Prime volume](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_prime_tower) | done |  |
| [Prime volume per filament (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_2) | missing |  |
| [Internal ribs](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_prime_tower) | missing |  |
| [Wipe tower wall type](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_prime_tower) | missing |  |
| [Flush into infill](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_flush_options) | missing |  |
| [Flush into objects](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_flush_options) | missing |  |
| [Flush into support](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_flush_options) | missing |  |
| [Color mixing (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Multicolor printing](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_multicolor) | partial | one filament for each object or kind of line; no painting |
| [Filament for features](https://github.com/OrcaSlicer/OrcaSlicer/wiki/multimaterial_settings_filament_for_features) | done |  |

## G-code and printers

| Feature | Status | Notes |
|---|---|---|
| [Machine G-code](https://github.com/OrcaSlicer/OrcaSlicer/wiki/printer_machine_gcode) | done |  |
| [Printable space](https://github.com/OrcaSlicer/OrcaSlicer/wiki/printer_basic_information_printable_space) | done | rectangular beds |
| [Retraction](https://github.com/OrcaSlicer/OrcaSlicer/wiki/printer_extruder_retraction) | done |  |
| [Z hop](https://github.com/OrcaSlicer/OrcaSlicer/wiki/printer_extruder_z_hop) | done |  |
| [Belt printer support (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [IDEX/IQEX parallel printing (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Arc fitting](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | done |  |
| [Printer agents](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Upload and Upload and Print](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Bambu Lab H2C and A2L support (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Mixed nozzle sizes (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/mixed_nozzle_sizes) | missing |  |

## Calibration

| Feature | Status | Notes |
|---|---|---|
| [Temperature tower](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done |  |
| [Max volumetric speed test](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done |  |
| [Pressure advance calibration](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done | tower method |
| [Flow ratio calibration](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done | one pass |
| [Retraction test](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done |  |
| [Cornering calibration](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | missing |  |
| [Input shaping calibration](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | missing |  |
| [VFA test](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | missing |  |
| [Tolerance test](https://github.com/OrcaSlicer/OrcaSlicer/wiki/calibration_guide) | done |  |

## Preview and interface

| Feature | Status | Notes |
|---|---|---|
| [Speed Dial (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Expert, Advanced and Simple modes](https://github.com/OrcaSlicer/OrcaSlicer/wiki/option_mode) | partial | a short list and a searchable full one |
| [Keyboard shortcuts](https://github.com/OrcaSlicer/OrcaSlicer/wiki/keyboard_shortcuts) | done |  |
| [Transfer or discard changes](https://github.com/OrcaSlicer/OrcaSlicer/wiki/transfer_discard_changes) | missing |  |
| [User profiles](https://github.com/OrcaSlicer/OrcaSlicer/wiki/user_profiles) | partial | load and save files; no library |
| [Import and export](https://github.com/OrcaSlicer/OrcaSlicer/wiki/import_export) | done | reads OrcaSlicer's JSON profiles |

## Command line and automation

| Feature | Status | Notes |
|---|---|---|
| [CLI mode](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_mode) | done |  |
| [CLI slice action](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | done |  |
| [CLI model info](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | done |  |
| [CLI slicing data cache](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | missing |  |
| [CLI validity checks](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | partial | settings that cannot print are refused |
| [CLI default filament](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | done | always there |
| [CLI project upgrade](https://github.com/OrcaSlicer/OrcaSlicer/wiki/cli_actions) | missing |  |
| [Python plugins (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Plugin permissions (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Plugin full access switch (new in 2.5)](https://github.com/OrcaSlicer/OrcaSlicer/wiki/release_2_5_0) | missing |  |
| [Local plugins](https://github.com/OrcaSlicer/OrcaSlicer/wiki/plugins_local) | missing |  |
| [Cloud plugins](https://github.com/OrcaSlicer/OrcaSlicer/wiki/plugins_cloud) | missing |  |
