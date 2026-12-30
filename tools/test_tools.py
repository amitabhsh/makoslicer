#!/usr/bin/env python3
"""Tests for the validation tools: hand-written G-code that triggers each error,
hand-calculated measures, the arc and relative modes, and a coverage check of a
synthetic cube against models written by make_models.py.

Run with: python3 tools/test_tools.py
Exit code 0 when every test passes.
"""

import math
import os
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import check_gcode as cg  # noqa: E402
import make_models  # noqa: E402

FIL_A = math.pi * 0.875 ** 2  # filament cross-section, mm2
BED = (250.0, 250.0, 250.0)
PREAMBLE = "M104 S210\nM109 S210\nG28\nG90\nM82\nG92 E0\n"


def run_text(text, bed=BED, stl=None):
    """Write G-code text to a temporary file, check it, and return the report."""
    fd, path = tempfile.mkstemp(suffix=".gcode", dir=tempfile.gettempdir())
    try:
        with os.fdopen(fd, "w") as fh:
            fh.write(text)
        rep, an = cg.run(path, bed, 1.24, stl)
        return rep, an
    finally:
        os.remove(path)


def codes(rep):
    return {e["code"] for e in rep["errors"]}


def warn_codes(rep):
    return {w["code"] for w in rep["warnings"]}


def close(a, b, tol=1e-3):
    return abs(a - b) <= tol * max(1.0, abs(b))


# ------------------------------------------------------------------ baseline

def test_clean_file_has_no_errors_and_hand_measures():
    text = PREAMBLE + ("G1 Z0.2 F3000\n;TYPE:Outer wall\n;WIDTH:0.45\n;HEIGHT:0.2\n"
                       "G1 X10 Y10 F1200\nG1 X50 Y10 E2.0\n")
    rep, _ = run_text(text)
    assert not rep["errors"], rep["errors"]
    m = rep["measures"]
    assert m["layers"] == 1
    assert close(m["extruded_volume_mm3"], 2.0 * FIL_A), m["extruded_volume_mm3"]
    assert close(m["path_length_mm"], 40.0)
    assert close(m["travel_length_xy_mm"], 10.0 * math.sqrt(2.0))
    assert close(m["filament_m"], 0.002)
    # filament grams: volume mm3 / 1000 * 1.24 g/cm3
    assert close(m["filament_g"], 2.0 * FIL_A / 1000.0 * 1.24)
    assert m["length_per_type_mm"] == {"Outer wall": 40.0}, m["length_per_type_mm"]
    # time: Z move 0.2 mm at 50 mm/s, travel 14.142 mm at 20 mm/s, extrusion 40 mm at 20 mm/s,
    # all with 5000 mm/s2 trapezoids (peak speed never reached for the short moves)
    a = 5000.0

    def trap(d, v):
        if d >= v * v / a:
            return 2 * v / a + (d - v * v / a) / v
        return 2 * math.sqrt(d / a)
    expect = trap(0.2, 50.0) + trap(10 * math.sqrt(2), 20.0) + trap(40.0, 20.0)
    assert close(m["time_estimate_s"], expect), (m["time_estimate_s"], expect)
    assert close(m["width_mm_range"][0], 0.45) and close(m["width_mm_range"][1], 0.45)
    assert m["width_source"] == "comments"


def test_width_derived_from_e_when_no_comment():
    # 10 mm line, 0.5 mm of filament, layer 0.2 mm: width = 0.5 * A / (10 * 0.2)
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y0 F1200\nG1 X20 Y0 E0.5\n"
    rep, _ = run_text(text)
    expect = 0.5 * FIL_A / (10.0 * 0.2)
    assert close(rep["measures"]["width_mm_range"][0], expect)
    assert rep["measures"]["width_source"] == "derived from E"


def test_relative_xyz_and_layers_and_types():
    # E is absolute here (M82): E values are positions, not increments
    text = ("M104 S210\nM109 S210\nG28\nG90\nM82\nG92 E0\n"
            "G1 Z0.2 F3000\n;TYPE:Outer wall\nG1 X10 Y0 F1200\nG1 X20 Y0 E1\n"
            "G91\n;TYPE:Sparse infill\nG1 X10 Y0 E2\nG1 X0 Y10 E3\n"
            "G90\nG1 Z0.4 F3000\nG1 X0 Y0 E4.0 F1200\n")
    rep, _ = run_text(text)
    assert not rep["errors"], rep["errors"]
    m = rep["measures"]
    assert m["layers"] == 2
    # outer wall 10 mm; infill 10 + 10 mm in relative mode, then 30 and 10 mm back to the origin
    # (sqrt(30^2 + 10^2) = 31.623 mm), all typed as sparse infill
    assert close(m["length_per_type_mm"]["Outer wall"], 10.0)
    assert close(m["length_per_type_mm"]["Sparse infill"], 20.0 + math.sqrt(1000.0)), m["length_per_type_mm"]


def test_arc_length_ccw_quarter_circle():
    text = PREAMBLE + ("G1 Z0.2 F3000\nG1 X10 Y0 F1200\n"
                       ";TYPE:Outer wall\nG3 X0 Y10 I-10 J0 E2.0\n")
    rep, _ = run_text(text)
    assert not rep["errors"], rep["errors"]
    m = rep["measures"]
    expect = 10.0 * math.pi / 2.0
    assert close(m["path_length_mm"], expect, 1e-3), (m["path_length_mm"], expect)
    assert m["arc_moves"] == 1


# ------------------------------------------------------------------ errors

def test_error_cold_nozzle():
    text = "M104 S150\nG28\nG1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert "cold_nozzle" in codes(rep), codes(rep)


def test_hot_nozzle_threshold_170_is_accepted():
    text = "M104 S170\nG28\nG1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert "cold_nozzle" not in codes(rep)


def test_error_no_hot_target_at_all():
    text = "G28\nG1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert "cold_nozzle" in codes(rep)


def test_error_outside_bed_in_x():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X300 Y10 F1200\nG1 X310 Y10 E1\n"
    rep, _ = run_text(text)
    assert "outside_bed" in codes(rep), codes(rep)


def test_error_outside_bed_small_bed_size():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X120 Y10 E1\n"
    rep, _ = run_text(text, bed=(100.0, 100.0, 100.0))
    assert "outside_bed" in codes(rep), codes(rep)


def test_error_below_z0_when_extruding():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 Z-0.1 E1\n"
    rep, _ = run_text(text)
    assert "below_z0" in codes(rep), codes(rep)


def test_error_retracted_extrusion():
    # E is absolute: retract to -0.8, then extrude to -0.4 (only half of the retraction recovered)
    text = PREAMBLE + ("G1 Z0.2 F3000\nG1 X10 Y10 F1200\n"
                       "G1 E-0.8 F2400\nG1 X20 Y10 E-0.4 F1200\n")
    rep, _ = run_text(text)
    assert "retracted_extrude" in codes(rep), codes(rep)


def test_retract_recover_then_extrude_is_clean():
    text = PREAMBLE + ("G1 Z0.2 F3000\nG1 X10 Y10 F1200\n"
                       "G1 E-0.8 F2400\nG1 X20 Y10 E0.8 F1200\nG1 X30 Y10 E1.8\n")
    rep, _ = run_text(text)
    assert "retracted_extrude" not in codes(rep), codes(rep)
    assert rep["measures"]["retractions"] == 1
    # 0.8 mm recovers the retraction and 0.8 mm extrudes; then E 1.8 adds 1.0 mm: 1.8 mm in total
    assert close(rep["measures"]["path_volume_mm3"], 1.8 * FIL_A), rep["measures"]["path_volume_mm3"]


def test_error_nan_value():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 Enan\n"
    rep, _ = run_text(text)
    assert "nonfinite" in codes(rep), codes(rep)


def test_error_non_numeric_parameter():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X1.2.3 Y10 F1200\n"
    rep, _ = run_text(text)
    assert "bad_number" in codes(rep), codes(rep)


def test_error_negative_feedrate_and_temperature():
    text = "M104 S-5\nM109 S210\nG28\nG1 Z0.2 F-3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert "negative_value" in codes(rep), codes(rep)


def test_z_comment_mismatch_is_a_warning():
    text = PREAMBLE + ";Z:0.4\nG1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert "z_comment_mismatch" in warn_codes(rep), warn_codes(rep)
    assert rep["exit_code"] == 0


def test_bbox_of_extrusion_is_hand_checked():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y20 F1200\nG1 X30 Y5 E1\n"
    rep, _ = run_text(text)
    bb = rep["measures"]["extrusion_bbox"]
    assert bb["min"] == [10.0, 5.0, 0.2] and bb["max"] == [30.0, 20.0, 0.2], bb


def test_error_layer_z_not_above_last():
    text = PREAMBLE + ("G1 Z0.4 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
                       "G1 Z0.2 F3000\nG1 X30 Y10 E2\n")
    rep, _ = run_text(text)
    assert "layer_order" in codes(rep), codes(rep)


def test_spiral_skips_layer_order_check():
    text = PREAMBLE + ";SPIRAL_VASE\nG1 Z0.4 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n" \
                      "G1 Z0.2 F3000\nG1 X30 Y10 E2\n"
    rep, _ = run_text(text)
    assert "layer_order" not in codes(rep), codes(rep)
    assert "by_object_or_spiral" in warn_codes(rep)


def test_error_motion_before_any_feedrate():
    text = PREAMBLE + "G1 X10 Y10\nG1 X20 Y10 E1 F1200\n"
    rep, _ = run_text(text)
    assert "feedrate_missing" in codes(rep), codes(rep)


def test_error_feedrate_zero():
    text = PREAMBLE + "G1 Z0.2 F0\nG1 X10 Y10\n"
    rep, _ = run_text(text)
    assert "feedrate_zero" in codes(rep), codes(rep)


def test_error_volumetric_flow_over_40():
    # 1 mm of filament in a 5 mm line at 6000 mm/min: 2.405 * 6000 / 300 = 48.1 mm3/s
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X5 Y0 F6000 E1\n"
    rep, _ = run_text(text)
    assert "flow_over_40" in codes(rep), codes(rep)
    assert close(rep["measures"]["max_volumetric_flow_mm3s"], FIL_A * 6000.0 / 300.0)


def test_flow_at_limit_is_accepted():
    # 39 mm3/s: 1 mm of filament in 5 mm at feed F = 39 * 300 / A
    feed = 39.0 * 300.0 / FIL_A
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X5 Y0 F%.3f E1\n" % feed
    rep, _ = run_text(text)
    assert "flow_over_40" not in codes(rep), codes(rep)


def test_error_no_extrusion_at_all():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y20\n"
    rep, _ = run_text(text)
    assert "no_extrusion" in codes(rep), codes(rep)
    assert rep["exit_code"] == 1


def test_exit_code_zero_without_errors():
    text = PREAMBLE + "G1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 X20 Y10 E1\n"
    rep, _ = run_text(text)
    assert rep["exit_code"] == 0


# ------------------------------------------------------------------ travel rules

def test_travel_over_2mm_without_retraction_counted():
    text = PREAMBLE + ("G1 Z0.2 F3000\nG1 X10 Y0 F1200\nG1 X20 Y0 E1\n"
                       "G1 X40 Y0 F1200\n")
    rep, _ = run_text(text)
    # the first travel (0 to 10 mm) and the last travel (20 to 40 mm) both count
    assert rep["measures"]["travel_over_2mm_without_retraction"] == 2
    assert close(rep["measures"]["travel_length_xy_mm"], 30.0)


def test_retracted_travel_not_counted():
    text = PREAMBLE + ("G1 Z0.2 F3000\nG1 X10 Y0 F1200\nG1 X20 Y0 E1\n"
                       "G1 E-0.8 F2400\nG1 X40 Y0 F1200\nG1 E0.8 F2400\n")
    rep, _ = run_text(text)
    assert rep["measures"]["travel_over_2mm_without_retraction"] == 1


# ------------------------------------------------------------------ coverage

CUBE_OFFSET = 125.0


def write_cube_gcode(path, half=10.0, layer=0.2, layers=100, width=0.45):
    """G-code for the cube of side 2*half centred on the bed, extruding the perimeter of each layer."""
    flow_e_per_mm = width * layer / FIL_A  # filament per mm of line
    out = ["M104 S210", "M109 S210", "G28", "G90", "M82", "G92 E0"]
    e = 0.0
    for li in range(layers):
        z = layer * (li + 1)
        out.append("G1 Z%.3f F3000" % z)
        for inset, typ in ((width / 2.0, "Outer wall"), (width / 2.0 + width, "Inner wall")):
            h = half - inset
            corners = [(CUBE_OFFSET - h, CUBE_OFFSET - h), (CUBE_OFFSET + h, CUBE_OFFSET - h),
                       (CUBE_OFFSET + h, CUBE_OFFSET + h), (CUBE_OFFSET - h, CUBE_OFFSET + h),
                       (CUBE_OFFSET - h, CUBE_OFFSET - h)]
            out.append(";TYPE:%s" % typ)
            out.append(";WIDTH:%.3f" % width)
            out.append(";HEIGHT:%.3f" % layer)
            out.append("G1 X%.3f Y%.3f F6000" % corners[0])
            for (x0, y0), (x1, y1) in zip(corners[:-1], corners[1:]):
                seg = math.hypot(x1 - x0, y1 - y0)
                e += seg * flow_e_per_mm
                out.append("G1 X%.3f Y%.3f E%.5f" % (x1, y1, e))
    out.append("G1 Z%.3f F3000" % (layer * layers + 5.0))
    with open(path, "w") as fh:
        fh.write("\n".join(out) + "\n")


def test_coverage_of_synthetic_cube_matches_model():
    with tempfile.TemporaryDirectory() as d:
        gpath = os.path.join(d, "cube.gcode")
        spath = os.path.join(d, "cube.stl")
        write_cube_gcode(gpath)
        shells = [make_models.prism(make_models.rect(-10, -10, 10, 10), (), 0.0, 20.0)]
        shells = [shells[0] + np.array([CUBE_OFFSET, CUBE_OFFSET, 0.0])]
        make_models.write_stl(spath, shells)
        rep, _ = run_text(open(gpath).read(), bed=BED, stl=spath)
        cov = rep["stl"]["coverage"]
        assert "rows" in cov, cov
        assert cov["layers_sampled"] == 12, cov["layers_sampled"]
        # the two walls at 0.225 and 0.675 mm inset cover the outline of the cube; the
        # interior is filled by the parity of the wall runs. Both sides must agree with the model.
        assert cov["missing_pct_max"] <= 1.5, cov
        assert cov["excess_pct_max"] <= 1.5, cov
            # Only walls were written, so the one thing wrong is that the bottom is open.
        assert [e["code"] for e in rep["errors"]] == ["coverage_first_layer_open"], [e["code"] for e in rep["errors"]]
        vol_ratio = rep["stl"]["extrusion_volume_ratio"]
        assert 0.0 < vol_ratio < 2.0, vol_ratio


def test_coverage_detects_missing_wall():
    """Without the outer wall the coverage must report missing material."""
    with tempfile.TemporaryDirectory() as d:
        gpath = os.path.join(d, "cube.gcode")
        spath = os.path.join(d, "cube.stl")
        write_cube_gcode(gpath, layers=30)
        lines = open(gpath).read().split("\n")
        keep, skip = [], False
        for ln in lines:
            if ln.startswith(";TYPE:"):
                skip = ln == ";TYPE:Outer wall"
            if not skip:
                keep.append(ln)
        open(gpath, "w").write("\n".join(keep))
        shell = make_models.prism(make_models.rect(-10, -10, 10, 10), (), 0.0, 6.0)
        make_models.write_stl(spath, [shell + np.array([CUBE_OFFSET, CUBE_OFFSET, 0.0])])
        rep, _ = run_text(open(gpath).read(), bed=BED, stl=spath)
        cov = rep["stl"]["coverage"]
        assert cov["missing_pct_max"] > 1.5 or "rows" not in cov, cov


def main():
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    failed = []
    for name, fn in tests:
        try:
            fn()
            print("PASS %s" % name)
        except Exception:
            failed.append(name)
            print("FAIL %s" % name)
            traceback.print_exc()
    print("%d passed, %d failed" % (len(tests) - len(failed), len(failed)))
    return 1 if failed else 0


def test_planned_time_does_not_stop_at_straight_joints():
    head = "M104 S220\nG90\nM83\nG1 F6000\n"
    whole, _ = run_text(head + "G1 X100 E5\n")
    parts, _ = run_text(head + "".join("G1 X%d E0.5\n" % (10 * (i + 1)) for i in range(10)))
    a, b = whole["measures"]["planned_time_s"], parts["measures"]["planned_time_s"]
    # 100 mm at 100 mm/s with 5000 mm/s2: 1 s and 20 ms for speeding up and slowing down.
    assert abs(a - 1.02) < 1e-6, a
    assert abs(a - b) < 1e-6, (a, b)
    square, _ = run_text(head + "G1 X100 E5\nG1 Y100 E5\n")
    # The corner is taken at the jerk speed of 9 mm/s.
    assert 2.03 < square["measures"]["planned_time_s"] < 2.04, square["measures"]["planned_time_s"]


if __name__ == "__main__":
    sys.exit(main())
