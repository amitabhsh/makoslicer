# MakoSlicer settings

<!-- Generated file. Do not edit by hand. Regenerate with: `python3 tools/settings_doc.py <path-to-makoslicer>`; check with `--check`. -->

Set a value with `-s KEY=VALUE` in headless mode (for example `makoslicer slice MODEL.stl -o OUT.gcode -s layer_height=0.28`), with the `settings` argument of the `slice` and `compare_settings` tools over MCP, or in the settings panel of the browser preview. Per-filament settings take an index in brackets, numbered from 0, as in `nozzle_temperature[1]=240` for the second filament.

177 settings in 7 categories. Printers: Generic Marlin 220, Generic Klipper 250, Generic Klipper 350.

## Contents

- [Printer](#printer) (31 settings)
- [Quality](#quality) (33 settings)
- [Strength](#strength) (23 settings)
- [Speed](#speed) (27 settings)
- [Support](#support) (20 settings)
- [Other](#other) (24 settings)
- [Filament](#filament) (19 settings)

## Printer

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `printer_model` | Printer model: Name of the printer, written into the G-code header. | `Generic 250` | any text |
| `gcode_flavor` | Firmware: Which firmware dialect the G-code is written for. | `marlin` | `marlin`, `klipper`, `reprapfirmware`, `bambu` |
| `bed_size_x` | Bed width: Printable width of the bed along X, in millimetres. | `250 mm` | 1 to 2000 mm, step 0.1 |
| `bed_size_y` | Bed depth: Printable depth of the bed along Y, in millimetres. | `250 mm` | 1 to 2000 mm, step 0.1 |
| `printable_height` | Printable height: Highest Z the printer can reach, in millimetres. | `250 mm` | 1 to 2000 mm, step 0.1 |
| `nozzle_diameter` | Nozzle diameter: Diameter of the nozzle opening, in millimetres. | `0.4 mm` | 0.1 to 2 mm, step 0.01 |
| `machine_max_speed_x` | Max speed X: Fastest the X axis can move, in millimetres per second. | `500 mm/s` | 1 to 1000 mm/s, step 1 |
| `machine_max_speed_y` | Max speed Y: Fastest the Y axis can move, in millimetres per second. | `500 mm/s` | 1 to 1000 mm/s, step 1 |
| `machine_max_speed_z` | Max speed Z: Fastest the Z axis can move, in millimetres per second. | `20 mm/s` | 0.1 to 100 mm/s, step 0.1 |
| `machine_max_speed_e` | Max speed extruder: Fastest the extruder can push filament, in millimetres per second. | `30 mm/s` | 0.1 to 500 mm/s, step 0.1 |
| `machine_max_acceleration_x` | Max acceleration X: Strongest acceleration the X axis can take, in millimetres per second squared. | `10000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `machine_max_acceleration_y` | Max acceleration Y: Strongest acceleration the Y axis can take, in millimetres per second squared. | `10000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `machine_max_acceleration_z` | Max acceleration Z: Strongest acceleration the Z axis can take, in millimetres per second squared. | `500 mm/s²` | 1 to 10000 mm/s², step 1 |
| `machine_max_acceleration_e` | Max acceleration extruder: Strongest acceleration the extruder can take, in millimetres per second squared. | `5000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `machine_max_jerk_x` | Max jerk X: Sudden speed change the X axis can take at a corner, in millimetres per second. | `9 mm/s` | 0 to 100 mm/s, step 0.1 |
| `machine_max_jerk_y` | Max jerk Y: Sudden speed change the Y axis can take at a corner, in millimetres per second. | `9 mm/s` | 0 to 100 mm/s, step 0.1 |
| `machine_start_gcode` | Start G-code: G-code run before the first layer, to home and heat the printer. | `G28\nG1 Z5 F3000\n` | any text |
| `machine_end_gcode` | End G-code: G-code run after the last layer, to cool down and park the head. | `M104 S0\nM140 S0\nG91\nG1 Z5 F600\nG90\nG28 X\nM84\n` | any text |
| `layer_change_gcode` | Layer change G-code: G-code run at each layer change. | (empty) | any text |
| `change_filament_gcode` | Filament change G-code: G-code run when the printer swaps filament. | (empty) | any text |
| `use_relative_e_distances` | Relative extrusion: Whether the extruder counts relative distances rather than absolute ones. | `1` | 0 or 1 |
| `retraction_length` | Retraction length: How far the filament is pulled back before a travel, in millimetres. | `0.8 mm` | 0 to 20 mm, step 0.01 |
| `retraction_speed` | Retraction speed: Speed of the pull back, in millimetres per second. | `30 mm/s` | 1 to 500 mm/s, step 1 |
| `deretraction_speed` | Unretraction speed: Speed of the push forward after a retraction; zero means the retraction speed. | `30 mm/s` | 0 to 500 mm/s, step 1 |
| `retraction_minimum_travel` | Minimum travel to retract: Shortest travel that gets a retraction, in millimetres. | `1 mm` | 0 to 100 mm, step 0.1 |
| `retract_restart_extra` | Extra restart: Extra filament pushed after a retraction, in millimetres. | `0 mm` | 0 to 5 mm, step 0.01 |
| `z_hop` | Z hop: How far the head lifts over the print during a travel, in millimetres. | `0.4 mm` | 0 to 10 mm, step 0.01 |
| `z_hop_types` | Z hop style: Path the head takes when it lifts. | `normal` | `normal`, `slope`, `spiral` |
| `wipe` | Wipe: Whether the nozzle wipes along the path just before a retraction. | `1` | 0 or 1 |
| `wipe_distance` | Wipe distance: How far the nozzle wipes before it retracts, in millimetres. | `1 mm` | 0 to 100 mm, step 0.1 |
| `single_extruder_multi_material` | All filaments share one nozzle: On when one hotend prints every filament, as with a filament changer. Off when each tool has a hotend of its own: those are heated before the print starts. | `1` | 0 or 1 |

## Quality

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `layer_height` | Layer height: Thickness of each layer, in millimetres. | `0.2 mm` | 0.01 to 1.5 mm, step 0.01 |
| `initial_layer_print_height` | First layer height: Thickness of the first layer, in millimetres. | `0.2 mm` | 0.01 to 2 mm, step 0.01 |
| `adaptive_layer_height` | Adaptive layer height: Whether the layer height changes with the shape of the model. | `0` | 0 or 1 |
| `min_layer_height` | Minimum layer height: Thinnest layer the adaptive mode may use, in millimetres. | `0.08 mm` | 0.01 to 1.5 mm, step 0.01 |
| `max_layer_height` | Maximum layer height: Thickest layer the adaptive mode may use, in millimetres. | `0.28 mm` | 0.01 to 1.5 mm, step 0.01 |
| `line_width` | Line width: Width of most extrusion lines; zero means automatic (1.05 times the nozzle), and a percentage is a share of the nozzle. | `0.42 mm` | 0 to 10 mm, step 0.01 |
| `initial_layer_line_width` | First layer line width: Width of the lines on the first layer; the same rules as line width apply. | `0.5 mm` | 0 to 10 mm, step 0.01 |
| `outer_wall_line_width` | Outer wall line width: Width of the outside wall; the same rules as line width apply. | `0.42 mm` | 0 to 10 mm, step 0.01 |
| `inner_wall_line_width` | Inner wall line width: Width of the inner walls; the same rules as line width apply. | `0.45 mm` | 0 to 10 mm, step 0.01 |
| `top_surface_line_width` | Top surface line width: Width of the top surface lines; the same rules as line width apply. | `0.42 mm` | 0 to 10 mm, step 0.01 |
| `internal_solid_infill_line_width` | Solid infill line width: Width of the solid infill lines; the same rules as line width apply. | `0.42 mm` | 0 to 10 mm, step 0.01 |
| `sparse_infill_line_width` | Sparse infill line width: Width of the sparse infill lines; the same rules as line width apply. | `0.45 mm` | 0 to 10 mm, step 0.01 |
| `support_line_width` | Support line width: Width of the support lines; the same rules as line width apply. | `0.42 mm` | 0 to 10 mm, step 0.01 |
| `seam_position` | Seam position: Where each wall loop starts and ends. | `aligned` | `aligned`, `nearest`, `back`, `random` |
| `seam_gap` | Seam gap: How far the seam is pulled back to hide a gap, in millimetres. | `0.04 mm` | 0 to 5 mm, step 0.01 |
| `seam_slope_type` | Seam slope: Where the seam is sloped down into the wall: nowhere, on the outer walls, or on all walls. | `none` | `none`, `external`, `all` |
| `seam_slope_start_height` | Seam slope start height: Height above the layer bottom where the seam slope starts, in millimetres; a percentage is a share of the layer height. | `0 mm` | 0 to 10 mm, step 0.01 |
| `seam_slope_min_length` | Seam slope minimum length: Shortest wall that gets a seam slope, in millimetres. | `20 mm` | 0 to 100 mm, step 0.1 |
| `seam_slope_steps` | Seam slope steps: Number of steps that the seam slope is split into. | `10 steps` | 0 to 100 steps |
| `resolution` | Slicing resolution: Smallest detail kept when the outline is simplified, in millimetres. | `0.012 mm` | 0.001 to 0.5 mm, step 0.001 |
| `enable_arc_fitting` | Arc fitting: Whether runs of short straight moves are turned into arcs. | `0` | 0 or 1 |
| `slice_closing_radius` | Slice closing radius: Gaps smaller than twice this radius are closed when the model is sliced, in millimetres. | `0.049 mm` | 0 to 1 mm, step 0.001 |
| `xy_hole_compensation` | Hole compensation: How much holes grow (positive) or shrink (negative) in the plane, in millimetres. | `0 mm` | -1 to 1 mm, step 0.001 |
| `xy_contour_compensation` | Outside compensation: How much outer outlines grow (positive) or shrink (negative) in the plane, in millimetres. | `0 mm` | -1 to 1 mm, step 0.001 |
| `elefant_foot_compensation` | Elephant foot compensation: How far the first layer is pulled in to counter bulging at the bottom, in millimetres. | `0.1 mm` | 0 to 2 mm, step 0.01 |
| `min_feature_size` | Minimum feature size: Thinnest feature that is kept, in millimetres; a percentage is a share of the nozzle. | `0.1 mm` | 0.01 to 5 mm, step 0.01 |
| `min_bead_width` | Minimum bead width: Narrowest wall bead that is printed, in millimetres; a percentage is a share of the nozzle. | `0.34 mm` | 0.01 to 5 mm, step 0.01 |
| `precise_outer_wall` | Precise outer wall: Whether the outer wall follows the outline exactly, at a cost in speed. | `0` | 0 or 1 |
| `ironing_type` | Ironing: Which surfaces get a last pass of the nozzle to smooth them. | `no ironing` | `no ironing`, `top`, `topmost`, `solid` |
| `ironing_flow` | Ironing flow: Amount of filament used by the ironing pass, as a share of normal flow. | `10%` | 0% to 100% |
| `ironing_spacing` | Ironing spacing: Distance between ironing lines, in millimetres. | `0.15 mm` | 0.01 to 5 mm, step 0.01 |
| `ironing_speed` | Ironing speed: Speed of the ironing pass, in millimetres per second. | `30 mm/s` | 1 to 500 mm/s, step 1 |
| `only_one_wall_top` | One wall on top: Whether surfaces that are only top surface get a single wall. | `0` | 0 or 1 |

## Strength

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `wall_transition_length` | Wall transition length: Length over which the wall count changes between two widths, in millimetres; a percentage is a share of the nozzle. | `0.4 mm` | 0 to 10 mm, step 0.01 |
| `wall_loops` | Wall loops: Number of perimeters around each outline. | `2 walls` | 0 to 100 walls |
| `wall_generator` | Wall generator: How walls are made: classic walls, or arachne walls that vary in width to fill thin parts. | `arachne` | `classic`, `arachne` |
| `wall_sequence` | Wall order: Order in which inner and outer walls are printed. | `inner wall/outer wall` | `inner wall/outer wall`, `outer wall/inner wall`, `inner-outer-inner wall` |
| `detect_thin_wall` | Thin wall detection: Whether walls too thin for two lines are printed as one line. | `1` | 0 or 1 |
| `detect_overhang_wall` | Overhang wall detection: Whether walls that hang over the layer below are marked for slower printing. | `1` | 0 or 1 |
| `alternate_extra_wall` | Alternate extra wall: Whether the extra wall alternates between layers. | `0` | 0 or 1 |
| `top_shell_layers` | Top layers: Number of solid layers under the top surface. | `5 layers` | 0 to 200 layers |
| `bottom_shell_layers` | Bottom layers: Number of solid layers above the bed. | `3 layers` | 0 to 200 layers |
| `top_shell_thickness` | Top thickness: Thickness of the solid top, in millimetres; it overrides the top layer count when larger. | `1 mm` | 0 to 100 mm, step 0.01 |
| `bottom_shell_thickness` | Bottom thickness: Thickness of the solid bottom, in millimetres; it overrides the bottom layer count when larger. | `0 mm` | 0 to 100 mm, step 0.01 |
| `top_surface_pattern` | Top surface pattern: Infill pattern of the top surface. | `monotonicline` | `grid`, `line`, `triangles`, `tri-hexagon`, `cubic`, `adaptivecubic`, `gyroid`, `honeycomb`, `concentric`, `zig-zag`, `alignedrectilinear`, `monotonic`, `monotonicline`, `crosshatch`, `lightning`, `hilbertcurve`, `archimedeanchords`, `zigzag`, `quartercubic`, `supportcubic`, `3dhoneycomb`, `lateral-honeycomb`, `lateral-lattice`, `tpmsd`, `tpmsfk` |
| `bottom_surface_pattern` | Bottom surface pattern: Infill pattern of the bottom surface. | `monotonic` | `grid`, `line`, `triangles`, `tri-hexagon`, `cubic`, `adaptivecubic`, `gyroid`, `honeycomb`, `concentric`, `zig-zag`, `alignedrectilinear`, `monotonic`, `monotonicline`, `crosshatch`, `lightning`, `hilbertcurve`, `archimedeanchords`, `zigzag`, `quartercubic`, `supportcubic`, `3dhoneycomb`, `lateral-honeycomb`, `lateral-lattice`, `tpmsd`, `tpmsfk` |
| `internal_solid_infill_pattern` | Solid infill pattern: Infill pattern of solid layers inside the model. | `monotonic` | `grid`, `line`, `triangles`, `tri-hexagon`, `cubic`, `adaptivecubic`, `gyroid`, `honeycomb`, `concentric`, `zig-zag`, `alignedrectilinear`, `monotonic`, `monotonicline`, `crosshatch`, `lightning`, `hilbertcurve`, `archimedeanchords`, `zigzag`, `quartercubic`, `supportcubic`, `3dhoneycomb`, `lateral-honeycomb`, `lateral-lattice`, `tpmsd`, `tpmsfk` |
| `sparse_infill_density` | Infill density: Share of the inside filled with sparse infill. | `15%` | 0% to 100% |
| `sparse_infill_pattern` | Sparse infill pattern: Infill pattern of the sparse infill. | `grid` | `grid`, `line`, `triangles`, `tri-hexagon`, `cubic`, `adaptivecubic`, `gyroid`, `honeycomb`, `concentric`, `zig-zag`, `alignedrectilinear`, `monotonic`, `monotonicline`, `crosshatch`, `lightning`, `hilbertcurve`, `archimedeanchords`, `zigzag`, `quartercubic`, `supportcubic`, `3dhoneycomb`, `lateral-honeycomb`, `lateral-lattice`, `tpmsd`, `tpmsfk` |
| `infill_direction` | Infill angle: Angle of the infill lines, in degrees. | `45 °` | 0 to 360 °, step 1 |
| `infill_wall_overlap` | Infill wall overlap: How far infill runs into the walls, as a share of the line width. | `15%` | 0% to 100% |
| `infill_combination` | Infill combination: Whether sparse infill is printed every few layers rather than every layer. | `0` | 0 or 1 |
| `minimum_sparse_infill_area` | Minimum infill area: Smallest area that gets sparse infill; smaller areas are printed solid, in square millimetres. | `15 mm²` | 0 to 1000 mm², step 1 |
| `bridge_flow` | Bridge flow: Flow ratio used for bridges; one means normal flow. | `1 ratio` | 0.1 to 2 ratio, step 0.01 |
| `bridge_angle` | Bridge angle: Angle of the lines over a bridge, in degrees. | `0 °` | 0 to 360 °, step 1 |
| `print_flow_ratio` | Print flow ratio: Scales the flow of all extrusion; one means no change. | `1 ratio` | 0.5 to 1.5 ratio, step 0.01 |

## Speed

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `initial_layer_speed` | First layer speed: Speed of the walls on the first layer, in millimetres per second. | `50 mm/s` | 1 to 500 mm/s, step 1 |
| `initial_layer_infill_speed` | First layer infill speed: Speed of the infill on the first layer, in millimetres per second. | `80 mm/s` | 1 to 500 mm/s, step 1 |
| `outer_wall_speed` | Outer wall speed: Speed of the outside wall, in millimetres per second. | `120 mm/s` | 1 to 1000 mm/s, step 1 |
| `inner_wall_speed` | Inner wall speed: Speed of the inner walls, in millimetres per second. | `200 mm/s` | 1 to 1000 mm/s, step 1 |
| `small_perimeter_speed` | Small perimeter speed: Speed of the walls of small features, in millimetres per second; a percentage is a share of the outer wall speed. | `60 mm/s` | 1 to 1000 mm/s, step 1 |
| `small_perimeter_threshold` | Small perimeter size: Outlines shorter than this get the small perimeter speed, in millimetres. | `0 mm` | 0 to 100 mm, step 0.1 |
| `sparse_infill_speed` | Sparse infill speed: Speed of the sparse infill, in millimetres per second. | `200 mm/s` | 1 to 1000 mm/s, step 1 |
| `internal_solid_infill_speed` | Solid infill speed: Speed of the solid infill, in millimetres per second. | `200 mm/s` | 1 to 1000 mm/s, step 1 |
| `top_surface_speed` | Top surface speed: Speed of the top surface, in millimetres per second. | `100 mm/s` | 1 to 1000 mm/s, step 1 |
| `gap_infill_speed` | Gap fill speed: Speed of the thin gap fill, in millimetres per second; a percentage is a share of the sparse infill speed. | `100 mm/s` | 1 to 1000 mm/s, step 1 |
| `support_speed` | Support speed: Speed of the support, in millimetres per second. | `120 mm/s` | 1 to 1000 mm/s, step 1 |
| `support_interface_speed` | Support interface speed: Speed of the support interface, in millimetres per second; a percentage is a share of the support speed. | `80 mm/s` | 1 to 1000 mm/s, step 1 |
| `bridge_speed` | Bridge speed: Speed of bridges, in millimetres per second. | `30 mm/s` | 1 to 1000 mm/s, step 1 |
| `internal_bridge_speed` | Internal bridge speed: Speed of bridges over sparse infill, in millimetres per second; a percentage is a share of the bridge speed. | `50 mm/s` | 1 to 1000 mm/s, step 1 |
| `enable_overhang_speed` | Overhang speed: Whether overhanging walls are slowed down by how far they hang over air. | `1` | 0 or 1 |
| `overhang_1_4_speed` | Overhang speed 25%: Speed of a wall that is a quarter of its width over air; a percentage is a share of the outer wall speed. | `60 mm/s` | 1 to 1000 mm/s, step 1 |
| `overhang_2_4_speed` | Overhang speed 50%: Speed of a wall that is half its width over air; a percentage is a share of the outer wall speed. | `45 mm/s` | 1 to 1000 mm/s, step 1 |
| `overhang_3_4_speed` | Overhang speed 75%: Speed of a wall that is three quarters of its width over air; a percentage is a share of the outer wall speed. | `30 mm/s` | 1 to 1000 mm/s, step 1 |
| `overhang_4_4_speed` | Overhang speed 100%: Speed of a wall that is fully over air; a percentage is a share of the outer wall speed. | `15 mm/s` | 1 to 1000 mm/s, step 1 |
| `travel_speed` | Travel speed: Speed of moves without extrusion, in millimetres per second. | `350 mm/s` | 1 to 1000 mm/s, step 1 |
| `default_acceleration` | Default acceleration: Acceleration for moves that have no other setting, in millimetres per second squared. | `5000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `outer_wall_acceleration` | Outer wall acceleration: Acceleration of the outside wall, in millimetres per second squared. | `2500 mm/s²` | 1 to 100000 mm/s², step 1 |
| `inner_wall_acceleration` | Inner wall acceleration: Acceleration of the inner walls, in millimetres per second squared. | `5000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `top_surface_acceleration` | Top surface acceleration: Acceleration of the top surface, in millimetres per second squared. | `2000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `initial_layer_acceleration` | First layer acceleration: Acceleration on the first layer, in millimetres per second squared. | `500 mm/s²` | 1 to 100000 mm/s², step 1 |
| `travel_acceleration` | Travel acceleration: Acceleration of moves without extrusion, in millimetres per second squared. | `8000 mm/s²` | 1 to 100000 mm/s², step 1 |
| `default_jerk` | Default jerk: Jerk for moves that have no other setting, in millimetres per second; zero leaves it to the printer. | `0 mm/s` | 0 to 100 mm/s, step 0.1 |

## Support

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `enable_support` | Generate supports: Whether supports are generated under overhangs. | `0` | 0 or 1 |
| `support_type` | Support type: Whether supports are normal pillars or branching trees. | `tree(auto)` | `normal(auto)`, `tree(auto)` |
| `support_threshold_angle` | Support angle: Surfaces flatter than this angle from level get support, in degrees. | `30 °` | 0 to 90 °, step 1 |
| `support_on_build_plate_only` | Support on bed only: Whether supports may only stand on the bed, not on the model. | `0` | 0 or 1 |
| `support_base_pattern_spacing` | Support spacing: Distance between support pillars, in millimetres. | `2.5 mm` | 0.1 to 20 mm, step 0.1 |
| `support_interface_top_layers` | Interface layers on top: Number of dense interface layers under the model. | `2 layers` | 0 to 20 layers |
| `support_interface_bottom_layers` | Interface layers below: Number of dense interface layers on top of the support. | `2 layers` | 0 to 20 layers |
| `support_interface_spacing` | Interface spacing: Gap between interface lines, in millimetres; zero makes them solid. | `0.5 mm` | 0 to 10 mm, step 0.01 |
| `support_top_z_distance` | Top Z distance: Gap between the support and the model above it, in millimetres. | `0.2 mm` | 0 to 5 mm, step 0.01 |
| `support_bottom_z_distance` | Bottom Z distance: Gap between the support and the model below it, in millimetres. | `0.2 mm` | 0 to 5 mm, step 0.01 |
| `support_object_xy_distance` | Side distance: Gap between the support and the side of the model, in millimetres. | `0.35 mm` | 0 to 10 mm, step 0.01 |
| `support_expansion` | Support expansion: How much the support grows (positive) or shrinks (negative) around its outline, in millimetres. | `0 mm` | -5 to 10 mm, step 0.01 |
| `bridge_no_support` | No support on bridges: Whether bridges are printed without support underneath. | `0` | 0 or 1 |
| `tree_support_branch_angle` | Tree branch angle: Angle of tree support branches, in degrees. | `40 °` | 0 to 90 °, step 1 |
| `tree_support_branch_diameter` | Tree branch diameter: Thickness of the tree support trunk, in millimetres. | `2 mm` | 0.1 to 20 mm, step 0.1 |
| `tree_support_branch_distance` | Tree branch spacing: Distance between tree support branch tips, in millimetres. | `5 mm` | 0.1 to 50 mm, step 0.1 |
| `tree_support_wall_count` | Tree support walls: Number of walls around each tree support branch. | `1 walls` | 0 to 10 walls |
| `raft_layers` | Raft layers: Number of raft layers under the model; zero means no raft. | `0 layers` | 0 to 20 layers |
| `raft_expansion` | Raft expansion: How far the raft grows past the model, in millimetres. | `1.5 mm` | 0 to 20 mm, step 0.1 |
| `raft_contact_distance` | Raft contact gap: Gap between the raft and the model, in millimetres. | `0.1 mm` | 0 to 5 mm, step 0.01 |

## Other

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `skirt_loops` | Skirt loops: Number of lines drawn around the model before printing, to prime the nozzle. | `0 loops` | 0 to 20 loops |
| `skirt_distance` | Skirt distance: Gap between the skirt and the model, in millimetres. | `2 mm` | 0 to 50 mm, step 0.1 |
| `skirt_height` | Skirt height: Number of layers the skirt is printed beside. | `1 layers` | 1 to 1000 layers |
| `brim_type` | Brim: Where a brim is printed to hold the model to the bed. | `no_brim` | `auto_brim`, `no_brim`, `outer_only`, `inner_only`, `outer_and_inner`, `brim_ears` |
| `brim_width` | Brim width: How wide the brim is, in millimetres. | `5 mm` | 0 to 100 mm, step 0.1 |
| `brim_object_gap` | Brim gap: Gap between the brim and the model, in millimetres. | `0.1 mm` | 0 to 5 mm, step 0.01 |
| `enable_prime_tower` | Prime tower: Whether a tower is printed to prime the nozzle when filament changes. | `0` | 0 or 1 |
| `prime_tower_width` | Prime tower width: Width of the prime tower, in millimetres. | `35 mm` | 0 to 200 mm, step 0.1 |
| `prime_volume` | Prime volume: Filament used to prime after a change, in cubic millimetres. | `45 mm³` | 0 to 1000 mm³, step 1 |
| `wipe_tower_x` | Prime tower X: X position of the prime tower on the bed, in millimetres. | `15 mm` | 0 to 1000 mm, step 0.1 |
| `wipe_tower_y` | Prime tower Y: Y position of the prime tower on the bed, in millimetres. | `200 mm` | 0 to 1000 mm, step 0.1 |
| `spiral_mode` | Spiral vase: Whether the object is printed as one continuous spiral wall, with no top, infill or support. | `0` | 0 or 1 |
| `fuzzy_skin` | Fuzzy skin: Which walls get a rough, textured surface. | `none` | `none`, `external`, `allwalls` |
| `fuzzy_skin_thickness` | Fuzzy skin thickness: How far the texture moves in and out, in millimetres. | `0.3 mm` | 0 to 5 mm, step 0.01 |
| `fuzzy_skin_point_distance` | Fuzzy skin point distance: Distance between the texture points along the wall, in millimetres. | `0.8 mm` | 0 to 10 mm, step 0.01 |
| `reduce_crossing_wall` | Avoid crossing walls: Whether travels avoid crossing the walls already printed. | `0` | 0 or 1 |
| `reduce_infill_retraction` | Less infill retraction: Whether travels that stay inside the infill skip the retraction. | `1` | 0 or 1 |
| `exclude_object` | Exclude objects: Whether the G-code marks each object so that one can be skipped. | `1` | 0 or 1 |
| `gcode_comments` | G-code comments: Whether the G-code carries comments that explain each move. | `0` | 0 or 1 |
| `wall_filament` | Wall filament: Extruder that prints the walls; zero means the default extruder. | `0 extruder` | 0 to 16 extruder |
| `sparse_infill_filament` | Sparse infill filament: Extruder that prints the sparse infill; zero means the default extruder. | `0 extruder` | 0 to 16 extruder |
| `solid_infill_filament` | Solid infill filament: Extruder that prints the solid infill; zero means the default extruder. | `0 extruder` | 0 to 16 extruder |
| `support_filament` | Support filament: Extruder that prints the support; zero means the default extruder. | `0 extruder` | 0 to 16 extruder |
| `support_interface_filament` | Support interface filament: Extruder that prints the support interface; zero means the default extruder. | `0 extruder` | 0 to 16 extruder |

## Filament

| Setting (code) | What it does | Default | Allowed |
| --- | --- | --- | --- |
| `filament_type` | Filament type: Material name, such as PLA or PETG. | `PLA` | any text |
| `filament_diameter` | Filament diameter: Diameter of the filament, in millimetres. | `1.75 mm` | 1 to 3 mm, step 0.01 |
| `filament_density` | Filament density: Density of the material, in grams per cubic centimetre. | `1.24 g/cm³` | 0.5 to 10 g/cm³, step 0.01 |
| `filament_cost` | Filament cost: Price per kilogram, in the currency used for the estimate. | `20 per kg` | 0 to 1000 per kg, step 0.01 |
| `filament_colour` | Filament colour: Colour as a hex code, such as #26A69A. | `#26A69A` | any text |
| `filament_flow_ratio` | Filament flow ratio: Scales the flow of this filament; one means no change. | `0.98 ratio` | 0.5 to 1.5 ratio, step 0.01 |
| `filament_max_volumetric_speed` | Max volumetric speed: Most filament, in cubic millimetres per second, that the hot end can melt. | `15 mm³/s` | 0 to 200 mm³/s, step 0.1 |
| `nozzle_temperature` | Nozzle temperature: Temperature of the hot end after the first layer, in degrees Celsius. | `220 °C` | 0 to 400 °C |
| `nozzle_temperature_initial_layer` | First layer nozzle temperature: Temperature of the hot end on the first layer, in degrees Celsius. | `220 °C` | 0 to 400 °C |
| `hot_plate_temp` | Bed temperature: Temperature of the bed after the first layer, in degrees Celsius. | `55 °C` | 0 to 150 °C |
| `hot_plate_temp_initial_layer` | First layer bed temperature: Temperature of the bed on the first layer, in degrees Celsius. | `55 °C` | 0 to 150 °C |
| `pressure_advance` | Pressure advance: Pressure advance value for the firmware; zero leaves it to the printer. | `0` | 0 to 5, step 0.001 |
| `fan_min_speed` | Minimum fan speed: Slowest the part cooling fan runs, as a percentage. | `60 %` | 0 to 100 %, step 1 |
| `fan_max_speed` | Maximum fan speed: Fastest the part cooling fan runs, as a percentage. | `100 %` | 0 to 100 %, step 1 |
| `overhang_fan_speed` | Overhang fan speed: Fan speed for overhanging walls, as a percentage. | `100 %` | 0 to 100 %, step 1 |
| `close_fan_the_first_x_layers` | Fan off layers: Number of first layers printed with the fan off. | `1 layers` | 0 to 100 layers |
| `fan_cooling_layer_time` | Fan cooling time: Layers that take less time than this get more fan, in seconds. | `80 s` | 0 to 1000 s, step 1 |
| `slow_down_layer_time` | Slow down time: Layers that take less time than this are slowed down, in seconds. | `8 s` | 0 to 1000 s, step 1 |
| `slow_down_min_speed` | Slow down minimum speed: Slowest speed that a layer is slowed to, in millimetres per second. | `20 mm/s` | 0 to 1000 mm/s, step 1 |
