#!/usr/bin/env python3
"""Independent G-code checker and simulator for MakoSlicer, OrcaSlicer and PrusaSlicer output.

Usage:
  python3 tools/check_gcode.py FILE.gcode [--stl MODEL.stl] [--bed 250x250x250]
                               [--density 1.24] [--json]

The file is read once, line by line. Every motion is simulated (absolute or
relative positions and extrusion, G92, G28, retraction debt, temperatures,
feed rate), and errors and measures are collected. With --stl the extruded wall
lines of about twelve layers are rasterised at 0.1 mm and compared with the
model cut at the middle of each layer.

Exit code 0 when there is no error, 1 when there is at least one error.
Only numpy and the standard library are used.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import sys
from array import array

import numpy as np

FILAMENT_D = 1.75
FILAMENT_AREA = math.pi * (FILAMENT_D / 2.0) ** 2
COLD_C = 170.0
FLOW_LIMIT = 40.0
DEFAULT_ACCEL = 5000.0
ARC_STEP = 0.5
RASTER = 0.1
SAMPLE_STEP = 0.05
COVER_LAYERS = 12
JERK = 9.0               # mm/s that each axis may jump, for the look-ahead time model
COVER_WARN_PCT = 1.5
COVER_FAIL_PCT = 5.0     # above this the print does not have the model's shape
FIRST_FAIL_PCT = 8.0     # of the first layer left open
SMALL_MM2 = 3.0          # layers with less area than this are not judged
FOOT_PX = 2              # raster cells that the first layer may be pulled in
HOLE_SLACK_PX = 2        # raster cells that a wall may reach over the model's edge
XY_TRAVEL_UNRETRACTED = 2.0
EPS_E = 1e-9
RETRACT_TOL = 1e-4

ERROR_TEXT = {
    "outside_bed": "extrusion outside the bed (x, y or z above the bed height)",
    "below_z0": "extrusion below z = 0",
    "cold_nozzle": "extrusion with the nozzle below 170 C (last M104/M109 target)",
    "retracted_extrude": "extrusion started while the retraction was not yet recovered",
    "nonfinite": "NaN or infinite value in a parameter",
    "bad_number": "parameter that is not a number",
    "negative_value": "negative feed rate, temperature, width or height",
    "layer_order": "layer z not above the previous layer (not spiral, not by-object)",
    "feedrate_missing": "motion before any feed rate (F) was set",
    "feedrate_zero": "motion at a feed rate of 0",
    "flow_over_40": "volumetric flow above 40 mm3/s",
    "no_extrusion": "the file has no extrusion at all",
}

WARN_TEXT = {
    "travel_outside_bed": "travel move outside the bed",
    "travel_below_z0": "travel move below z = 0",
    "by_object_or_spiral": "layer order check skipped (spiral or by-object file)",
    "z_comment_mismatch": "a ;Z: comment disagrees with the z of the extrusion that follows it",
    "no_wall_lines": "no wall lines found, coverage not computed",
}


# These take free text for the display or the log.
TEXT_COMMANDS = {"M117", "M118", "M23", "M28", "M30", "M32", "M291"}

class Findings:
    """Collects errors and warnings by code, keeping the first line and a sample."""

    def __init__(self):
        self.errors = {}
        self.warnings = {}

    def add(self, code, lineno, text="", error=True):
        bucket = self.errors if error else self.warnings
        entry = bucket.get(code)
        if entry is None:
            bucket[code] = {"count": 1, "first_line": lineno, "sample": text[:120]}
        else:
            entry["count"] += 1


def _num_list(s):
    return [float(v) for v in s.split(",")]


class Analysis:
    """One pass over a G-code file, with the state of the printer simulated."""

    def __init__(self, bed, density):
        self.bed = bed
        self.density = density
        self.f = Findings()
        self.spiral = False
        self.by_object = False
        self.abs_xyz = True
        self.abs_e = True
        self.x = self.y = self.z = 0.0
        self.e_pos = 0.0
        self.feed = None
        self.debt = 0.0
        self.tool = "0"
        self.debts = {}
        self.since_retract = False
        self.nozzle_target = 0.0
        self.bed_target = 0.0
        self.print_accel = DEFAULT_ACCEL
        self.travel_accel = DEFAULT_ACCEL
        self.cur_type = "none"
        self.cur_width = None
        self.cur_height = None
        self.layers = []
        self.layer_heights = []
        self.cur_layer_z = None
        self.declared_z = None
        self.layer_thick = []
        self.layer_z = None
        self.layer_idx = -1
        self.moves = 0
        self.arcs = 0
        self.path_moves = 0
        self.extruded_all = 0.0
        self.extruded_paths = 0.0
        self.path_len = 0.0
        self.travel_len = 0.0
        self.retractions = 0
        self.unretracted_travels = 0
        self.time_s = 0.0
        self.planned_s = 0.0
        self.queue = []
        self.type_len = {}
        self.tool_changes = 0
        self.max_flow = 0.0
        self.max_nozzle = 0.0
        self.max_fan = 0.0
        self.bb_min = [math.inf] * 3
        self.bb_max = [-math.inf] * 3
        self.w_min = math.inf
        self.w_max = -math.inf
        self.h_min = math.inf
        self.h_max = -math.inf
        self.widths_from_comments = False
        self.wall = {"x0": array("d"), "y0": array("d"), "x1": array("d"),
                     "y1": array("d"), "w": array("d"), "layer": array("i")}
        # Every line of the model on the first layer, to see whether it is filled.
        self.first = {k: array(t.typecode) for k, t in self.wall.items()}

    # ------------------------------------------------------------ helpers
    def _bbox(self, x, y, z):
        for i, v in enumerate((x, y, z)):
            if v < self.bb_min[i]:
                self.bb_min[i] = v
            if v > self.bb_max[i]:
                self.bb_max[i] = v

    def _set_feed(self, val, lineno):
        if val < 0:
            self.f.add("negative_value", lineno, "F%g" % val)
        self.feed = val

    def _layer_for(self, z, lineno):
        """Open a new layer when the extrusion z changes; check that z goes up."""
        if self.cur_layer_z is not None and abs(z - self.cur_layer_z) <= 1e-4:
            return
        if self.cur_layer_z is not None and z <= self.cur_layer_z + 1e-4:
            if self.spiral or self.by_object:
                self.f.add("by_object_or_spiral", lineno, error=False)
            else:
                self.f.add("layer_order", lineno, "z %.4f after %.4f" % (z, self.cur_layer_z))
        prev = self.cur_layer_z if self.cur_layer_z is not None else 0.0
        self.layer_heights.append(z - prev)
        self.layers.append(z)
        self.layer_thick.append(self.cur_height or z - prev)
        self.cur_layer_z = z
        self.layer_idx += 1

    # ------------------------------------------------------------ comments
    def comment(self, text, lineno):
        up = text.strip().upper()
        if up.startswith("TYPE:") or up.startswith("FEATURE:"):
            self.cur_type = text.split(":", 1)[1].strip()
        elif up.startswith("WIDTH:") or up.startswith("LINE_WIDTH:"):
            self._comment_value(text, lineno, "width")
        elif up.startswith("HEIGHT:"):
            self._comment_value(text, lineno, "height")
        elif up.startswith("Z:") or up.startswith("Z_HEIGHT:"):
            try:
                self.declared_z = float(text.split(":", 1)[1].strip().split()[0])
                self.layer_z = self.declared_z
            except (ValueError, IndexError):
                pass
        if "SPIRAL" in up or "VASE" in up:
            self.spiral = True
        if "PRINTING OBJECT" in up or "BY_OBJECT" in up:
            self.by_object = True

    def _comment_value(self, text, lineno, kind):
        try:
            val = float(text.split(":", 1)[1].strip().split()[0])
        except (ValueError, IndexError):
            return
        if not math.isfinite(val):
            self.f.add("nonfinite", lineno, text)
            return
        if val < 0:
            self.f.add("negative_value", lineno, text)
            return
        if kind == "width":
            self.cur_width = val
        else:
            self.cur_height = val

    # ------------------------------------------------------------ commands
    def line(self, lineno, raw):
        """Process one line of the file."""
        s = raw.strip()
        if not s:
            return
        if s[0] == ";":
            self.comment(s[1:], lineno)
            return
        code, sep, com = s.partition(";")
        if sep and com.strip():
            self.comment(com, lineno)
        toks = code.split()
        if not toks:
            return
        cmd = toks[0].upper()
        if cmd == "SET_VELOCITY_LIMIT":  # Klipper's way to set the acceleration
            for tok in toks[1:]:
                if tok.upper().startswith("ACCEL="):
                    self.print_accel = self.travel_accel = float(tok[6:])
            return
        if cmd[0] not in "GMT" or not cmd[1:2].isdigit():
            return  # a macro of the printer's own, such as Klipper's
        if cmd in TEXT_COMMANDS:
            return
        flags = set()
        params = {}
        for tok in toks[1:]:
            letter = tok[0].upper()
            if len(tok) == 1:
                flags.add(letter)
                continue
            try:
                val = float(tok[1:])
            except ValueError:
                self.f.add("bad_number", lineno, tok)
                continue
            if not math.isfinite(val):
                self.f.add("nonfinite", lineno, tok)
                continue
            params[letter] = val
        head = cmd[0]
        num = cmd[1:]
        if head == "G":
            self._gcode(lineno, num, params, flags, s)
        elif head == "M":
            self._mcode(lineno, num, params)
        elif head == "T" and num.isdigit():
            if num != self.tool:
                self.debts[self.tool] = self.debt
                self.tool = num
                self.debt = self.debts.get(num, 0.0)
            self.tool_changes += 1

    def _gcode(self, lineno, num, params, flags, text):
        try:
            g = int(float(num))
        except ValueError:
            return
        if g in (0, 1):
            self._motion(lineno, params, text, arc=None)
        elif g in (2, 3):
            self._motion(lineno, params, text, arc=(g == 2))
        elif g == 28:
            axes = [a for a in "XYZ" if a in params or a in flags] or ["X", "Y", "Z"]
            for a in axes:
                setattr(self, a.lower(), 0.0)
        elif g == 90:
            self.abs_xyz = True
        elif g == 91:
            self.abs_xyz = False
        elif g == 92:
            if not params and not flags:
                self.x = self.y = self.z = self.e_pos = 0.0
            for a in "XYZ":
                if a in params:
                    setattr(self, a.lower(), params[a])
            if "E" in params:
                self.e_pos = params["E"]

    def _mcode(self, lineno, num, params):
        try:
            m = int(float(num))
        except ValueError:
            return
        if m == 82:
            self.abs_e = True
        elif m == 83:
            self.abs_e = False
        elif m in (104, 109):
            target = params.get("S", params.get("R"))
            if target is not None:
                if target < 0:
                    self.f.add("negative_value", lineno, "M%d S%g" % (m, target))
                self.nozzle_target = target
                self.max_nozzle = max(self.max_nozzle, target)
        elif m in (140, 190):
            if "S" in params:
                self.bed_target = params["S"]
        elif m == 106:
            spd = params.get("S", 255.0)
            if spd < 0:
                self.f.add("negative_value", lineno, "M106 S%g" % spd)
            self.max_fan = max(self.max_fan, spd)
        elif m == 107:
            pass
        elif m == 204:
            if "S" in params or "P" in params:
                self.print_accel = params.get("S", params.get("P"))
            if "T" in params:
                self.travel_accel = params["T"]

    # ------------------------------------------------------------ motion
    def _motion(self, lineno, params, text, arc):
        self.moves += 1
        if "F" in params:
            self._set_feed(params["F"], lineno)
        if self.feed is None:
            self.f.add("feedrate_missing", lineno, text)
        elif self.feed <= 0:
            self.f.add("feedrate_zero", lineno, text)
        x0, y0, z0 = self.x, self.y, self.z

        def target(axis, cur):
            if axis not in params:
                return cur
            return params[axis] if self.abs_xyz else cur + params[axis]

        x1 = target("X", x0)
        y1 = target("Y", y0)
        z1 = target("Z", z0)
        e_delta = 0.0
        if "E" in params:
            if self.abs_e:
                e_delta = params["E"] - self.e_pos
                self.e_pos = params["E"]
            else:
                e_delta = params["E"]
                self.e_pos += params["E"]
        chords = None
        if arc is None:
            dxy = math.hypot(x1 - x0, y1 - y0)
            length = math.sqrt(dxy * dxy + (z1 - z0) ** 2)
        else:
            self.arcs += 1
            length, chords, dxy = self._arc(x0, y0, x1, y1, z0, z1, params, arc, lineno, text)
        feed = self.feed if (self.feed or 0) > 0 else None

        if e_delta < -EPS_E:
            if self.debt <= EPS_E:
                self.retractions += 1
            self.debt += -e_delta
            self.since_retract = True
        extra = 0.0
        if e_delta > EPS_E:
            if length > 1e-6 and dxy > 1e-6 and self.debt > RETRACT_TOL and e_delta < self.debt - RETRACT_TOL:
                self.f.add("retracted_extrude", lineno, text)
            recovered = min(self.debt, e_delta)
            self.debt -= recovered
            extra = e_delta - recovered

        path = extra > EPS_E and length > 1e-6
        if extra > EPS_E:
            self.extruded_all += extra
            if self.nozzle_target < COLD_C:
                self.f.add("cold_nozzle", lineno, text)
        if path:
            self._path(lineno, text, x0, y0, z0, x1, y1, z1, extra, length, dxy, feed, chords)
        else:
            if z1 < -1e-6:
                self.f.add("travel_below_z0", lineno, text, error=False)
            if dxy > 1e-9:
                self.travel_len += dxy
                if not (x1 >= -1e-6 and y1 >= -1e-6 and x1 <= self.bed[0] + 1e-6 and y1 <= self.bed[1] + 1e-6):
                    self.f.add("travel_outside_bed", lineno, text, error=False)
                if dxy > XY_TRAVEL_UNRETRACTED and not self.since_retract:
                    self.unretracted_travels += 1
        self._time(length, feed, path)
        if length <= 1e-9 and e_delta and feed:
            self._flush_plan()
            self.planned_s += abs(e_delta) / (feed / 60.0)
        else:
            self._plan(x1 - x0, y1 - y0, z1 - z0, length, feed, path)
        self.x, self.y, self.z = x1, y1, z1

    def _path(self, lineno, text, x0, y0, z0, x1, y1, z1, extra, length, dxy, feed, chords):
        self.path_moves += 1
        if z1 < -1e-6:
            self.f.add("below_z0", lineno, text)
        if (x1 < -1e-6 or y1 < -1e-6 or x1 > self.bed[0] + 1e-6 or y1 > self.bed[1] + 1e-6
                or z1 > self.bed[2] + 1e-6):
            self.f.add("outside_bed", lineno, text)
        # A scarf seam rises within its layer: that is still the layer the file declared.
        low = self.layer_z - (self.cur_height or 0.0) - 2e-3 if self.layer_z is not None else math.inf
        ramp = low <= z1 < self.layer_z - 1e-4 if self.layer_z is not None else False
        self._layer_for(self.layer_z if ramp else z1, lineno)
        if ramp:
            self.declared_z = None
        if self.declared_z is not None and abs(self.declared_z - z1) > 1e-3:
            self.f.add("z_comment_mismatch", lineno, "declared Z %.3f, extruding at %.3f" % (self.declared_z, z1), error=False)
        self.declared_z = None
        self.since_retract = False
        vol = extra * FILAMENT_AREA
        self.extruded_paths += vol
        self.path_len += dxy
        if feed is not None:
            flow = vol * feed / (60.0 * length)
            self.max_flow = max(self.max_flow, flow)
            if flow > FLOW_LIMIT:
                self.f.add("flow_over_40", lineno, "%.1f mm3/s " % flow + text)
        self.type_len[self.cur_type] = self.type_len.get(self.cur_type, 0.0) + dxy
        height = self.cur_height if self.cur_height is not None else self.layer_heights[-1]
        width = self.cur_width
        if width is not None:
            self.widths_from_comments = True
        elif dxy > 0.5 and height > 0:
            width = vol / (dxy * height)
        if width is not None:
            self.w_min = min(self.w_min, width)
            self.w_max = max(self.w_max, width)
        self.h_min = min(self.h_min, height)
        self.h_max = max(self.h_max, height)
        stores = []
        if width is not None:
            if self._is_wall(self.cur_type):
                stores.append(self.wall)
            if self.layer_idx == 0 and not self._is_helper(self.cur_type):
                stores.append(self.first)
        for store in stores:
            pts = chords if chords is not None else [(x0, y0), (x1, y1)]
            for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
                store["x0"].append(ax)
                store["y0"].append(ay)
                store["x1"].append(bx)
                store["y1"].append(by)
                store["w"].append(width)
                store["layer"].append(self.layer_idx)
        if chords is None:
            self._bbox(x0, y0, z0)
            self._bbox(x1, y1, z1)
        else:
            for px, py in chords:
                self._bbox(px, py, z1)

    @staticmethod
    def _is_wall(name):
        low = name.lower()
        return ("wall" in low or "perimeter" in low) and "support" not in low

    @staticmethod
    def _is_helper(name):
        low = name.lower()
        return any(k in low for k in ("support", "skirt", "brim", "raft", "tower", "custom", "none"))

    def _plan(self, dx, dy, dz, length, feed, path):
        """Queue a move for the look-ahead time model, or let the machine stop at what isn't a plain move."""
        if feed is None or length <= 1e-9 or abs(dz) > 1e-6:
            self._flush_plan()
            if feed and length > 1e-9:
                a = self.travel_accel
                v = feed / 60.0
                self.planned_s += length / v + v / max(a, 1.0) if length >= v * v / a else 2.0 * math.sqrt(length / a)
            return
        a = self.print_accel if path else self.travel_accel
        self.queue.append((dx / length, dy / length, length, feed / 60.0, max(a, 1.0)))

    def _flush_plan(self):
        """Seconds for the queued moves: trapezoids whose corners keep the jump in speed on each axis under the jerk."""
        q, self.queue = self.queue, []
        n = len(q)
        if n == 0:
            return
        entry = [0.0] * (n + 1)
        for i in range(1, n):
            a, b = q[i - 1], q[i]
            v = min(a[3], b[3])
            turn = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
            entry[i] = JERK / turn if turn * v > JERK else v
        for i in range(n - 1, -1, -1):
            reach = math.sqrt(entry[i + 1] ** 2 + 2.0 * q[i][4] * q[i][2])
            if reach < entry[i]:
                entry[i] = reach
        total = 0.0
        for i in range(n):
            _, _, d, v, a = q[i]
            v0 = entry[i]
            v1 = min(entry[i + 1], math.sqrt(v0 * v0 + 2.0 * a * d))
            entry[i + 1] = v1
            ramps = (2.0 * v * v - v0 * v0 - v1 * v1) / (2.0 * a)
            if ramps <= d:
                total += (2.0 * v - v0 - v1) / a + (d - ramps) / v
            else:
                peak = math.sqrt((2.0 * a * d + v0 * v0 + v1 * v1) / 2.0)
                total += (2.0 * peak - v0 - v1) / a
        self.planned_s += total

    def _time(self, length, feed, path):
        if feed is None or length <= 1e-9:
            return
        v = feed / 60.0
        a = self.print_accel if path else self.travel_accel
        if a <= 0:
            return
        if length >= v * v / a:
            self.time_s += 2.0 * v / a + (length - v * v / a) / v
        else:
            self.time_s += 2.0 * math.sqrt(length / a)

    def _arc(self, x0, y0, x1, y1, z0, z1, params, cw_flag, lineno, text):
        """Return (3D length, chord points, XY arc length) for G2/G3 with I/J or R."""
        if "I" in params or "J" in params:
            cx = x0 + params.get("I", 0.0)
            cy = y0 + params.get("J", 0.0)
        elif "R" in params:
            r = params["R"]
            mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            d = math.hypot(x1 - x0, y1 - y0)
            if d < 1e-9 or abs(r) < d / 2:
                self.f.add("bad_number", lineno, "arc radius " + text, error=False)
                return d, None, d
            h = math.sqrt(r * r - (d / 2) ** 2)
            ux, uy = -(y1 - y0) / d, (x1 - x0) / d
            best = None
            for sgn in (1.0, -1.0):
                ccx, ccy = mx + sgn * h * ux, my + sgn * h * uy
                sweep = self._sweep(x0, y0, x1, y1, ccx, ccy, cw_flag)
                if (abs(sweep) <= math.pi + 1e-9) == (r > 0):
                    best = (ccx, ccy)
                    break
            if best is None:
                best = (mx + h * ux, my + h * uy)
            cx, cy = best
        else:
            self.f.add("bad_number", lineno, "arc without I/J/R " + text, error=False)
            d = math.hypot(x1 - x0, y1 - y0)
            return d, None, d
        sweep = self._sweep(x0, y0, x1, y1, cx, cy, cw_flag)
        radius = math.hypot(x0 - cx, y0 - cy)
        length = abs(sweep) * radius
        n = max(2, int(math.ceil(length / ARC_STEP)) + 1)
        ang0 = math.atan2(y0 - cy, x0 - cx)
        ts = np.linspace(0.0, 1.0, n)
        angs = ang0 + sweep * ts
        pts = [(float(cx + radius * math.cos(a)), float(cy + radius * math.sin(a))) for a in angs]
        pts[0] = (x0, y0)
        pts[-1] = (x1, y1)
        dxy = math.hypot(x1 - x0, y1 - y0)
        length3 = math.sqrt(length * length + (z1 - z0) ** 2)
        return length3, pts, length

    @staticmethod
    def _sweep(x0, y0, x1, y1, cx, cy, cw):
        a0 = math.atan2(y0 - cy, x0 - cx)
        a1 = math.atan2(y1 - cy, x1 - cx)
        if abs(x1 - x0) < 1e-12 and abs(y1 - y0) < 1e-12:
            return -2 * math.pi if cw else 2 * math.pi
        if cw:
            s = (a0 - a1) % (2 * math.pi)
            return -s
        return (a1 - a0) % (2 * math.pi)

    # ------------------------------------------------------------ result
    def finish(self, lineno_end):
        self._flush_plan()
        if self.extruded_all <= EPS_E:
            self.f.add("no_extrusion", lineno_end, "no E increase in the file")
        if self.wall["x0"] and not any(self.wall["w"]):
            self.f.add("no_wall_lines", 0, error=False)
        if self.spiral or self.by_object:
            self.f.add("by_object_or_spiral", 0, "file marked spiral or by-object", error=False)

    def measures(self):
        vol_all = self.extruded_all * FILAMENT_AREA
        vol_path = self.extruded_paths
        grams = vol_all / 1000.0 * self.density
        bb = None
        if self.path_moves:
            bb = {"min": [round(v, 3) for v in self.bb_min],
                  "max": [round(v, 3) for v in self.bb_max]}
        return {
            "layers": len(self.layers),
            "moves": self.moves,
            "arc_moves": self.arcs,
            "path_moves": self.path_moves,
            "extruded_volume_mm3": vol_all,
            "path_volume_mm3": vol_path,
            "filament_m": self.extruded_all / 1000.0,
            "filament_g": grams,
            "density_g_cm3": self.density,
            "length_per_type_mm": {k: round(v, 3) for k, v in sorted(self.type_len.items())},
            "path_length_mm": self.path_len,
            "travel_length_xy_mm": self.travel_len,
            "retractions": self.retractions,
            "travel_over_2mm_without_retraction": self.unretracted_travels,
            "extrusion_bbox": bb,
            "time_estimate_s": self.time_s,
            "planned_time_s": self.planned_s,
            "width_mm_range": None if not math.isfinite(self.w_min) else [self.w_min, self.w_max],
            "width_source": "comments" if self.widths_from_comments else "derived from E",
            "height_mm_range": None if not math.isfinite(self.h_min) else [self.h_min, self.h_max],
            "max_volumetric_flow_mm3s": self.max_flow,
            "max_nozzle_target_c": self.max_nozzle,
            "max_fan": self.max_fan,
            "tool_changes": self.tool_changes,
            "filament_diameter_mm": FILAMENT_D,
        }


# --------------------------------------------------------------- reading

def parse_gcode(path, bed, density):
    an = Analysis(bed, density)
    lineno = 0
    with open(path, "r", errors="replace", buffering=1 << 20) as fh:
        for lineno, raw in enumerate(fh, 1):
            an.line(lineno, raw)
    an.finish(lineno)
    return an


def read_stl(path):
    """Triangles (n, 3, 3) of a binary or ASCII STL file."""
    with open(path, "rb") as fh:
        blob = fh.read()
    if len(blob) >= 84:
        n = struct.unpack("<I", blob[80:84])[0]
        if len(blob) == 84 + 50 * n:
            rec = np.frombuffer(blob, dtype=np.dtype([("n", "<f4", (3,)), ("v", "<f4", (3, 3)),
                                                      ("a", "<u2")]), count=n, offset=84)
            return rec["v"].astype(np.float64)
    verts = []
    for line in blob.decode("ascii", errors="replace").splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "vertex":
            verts.append([float(v) for v in parts[1:]])
    arr = np.asarray(verts, dtype=np.float64)
    return arr.reshape(-1, 3, 3)


def model_bbox_and_volume(tris):
    flat = tris.reshape(-1, 3)
    lo = flat.min(axis=0)
    hi = flat.max(axis=0)
    vol = float(np.einsum("ij,ij->i", tris[:, 0], np.cross(tris[:, 1], tris[:, 2])).sum() / 6.0)
    return lo, hi, vol


# --------------------------------------------------------------- coverage

def model_cut(tris, z):
    """Segments (k, 2, 2) of the model cut at height z, oriented with the solid on the left."""
    zs = tris[:, :, 2]
    above = zs > z
    n_above = above.sum(axis=1)
    sel = (n_above > 0) & (n_above < 3)
    T = tris[sel]
    A = above[sel]
    if len(T) == 0:
        return np.zeros((0, 2, 2)), np.zeros(0)
    ed = np.array([[0, 1], [1, 2], [2, 0]])
    cr = A[:, ed[:, 0]] != A[:, ed[:, 1]]
    ti, ei = np.nonzero(cr)
    a = T[ti, ed[ei, 0]]
    b = T[ti, ed[ei, 1]]
    t = (z - a[:, 2]) / (b[:, 2] - a[:, 2])
    p = a + t[:, None] * (b - a)
    p = p.reshape(-1, 2, 3)[:, :, :2]
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    tdir = np.column_stack([-nrm[:, 1], nrm[:, 0]])
    d = p[:, 1] - p[:, 0]
    flip = np.einsum("ij,ij->i", d, tdir) < 0
    p[flip] = p[flip][:, ::-1]
    seg = p
    sign = np.sign(seg[:, 1, 1] - seg[:, 0, 1])
    return seg, sign


def fill_winding(seg, sign, grid):
    """Solid mask of the model cut: non-zero winding of its oriented segments."""
    xmin, ymin, px, nx, ny = grid
    mask = np.zeros((ny, nx), dtype=bool)
    if len(seg) == 0:
        return mask
    ys_c = ymin + (np.arange(ny) + 0.5) * px
    xs_c = xmin + (np.arange(nx) + 0.5) * px
    ylo = np.minimum(seg[:, 0, 1], seg[:, 1, 1])
    yhi = np.maximum(seg[:, 0, 1], seg[:, 1, 1])
    for r in range(ny):
        y = ys_c[r]
        sel = (ylo <= y) & (y < yhi)
        if not sel.any():
            continue
        s = seg[sel]
        t = (y - s[:, 0, 1]) / (s[:, 1, 1] - s[:, 0, 1])
        xi = s[:, 0, 0] + t * (s[:, 1, 0] - s[:, 0, 0])
        order = np.argsort(xi)
        xi = xi[order]
        cum = np.cumsum(sign[sel][order])
        total = cum[-1]
        k = np.searchsorted(xi, xs_c, side="right") - 1
        cumk = np.where(k >= 0, cum[np.clip(k, 0, None)], 0.0)
        mask[r] = (total - cumk) != 0
    return mask


def raster_walls(walls, grid):
    """Mark the pixels covered by wall lines, sampled every 0.05 mm with their width."""
    xmin, ymin, px, nx, ny = grid
    mask = np.zeros((ny, nx), dtype=bool)
    if len(walls["x0"]) == 0:
        return mask
    x0 = np.asarray(walls["x0"])
    y0 = np.asarray(walls["y0"])
    x1 = np.asarray(walls["x1"])
    y1 = np.asarray(walls["y1"])
    w = np.asarray(walls["w"])
    length = np.hypot(x1 - x0, y1 - y0)
    counts = np.maximum(2, np.ceil(length / SAMPLE_STEP).astype(np.int64) + 1)
    total = int(counts.sum())
    sid = np.repeat(np.arange(len(x0)), counts)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    local = np.arange(total) - np.repeat(starts, counts)
    tpar = local / np.repeat(counts - 1, counts)
    sx = x0[sid] + tpar * (x1 - x0)[sid]
    sy = y0[sid] + tpar * (y1 - y0)[sid]
    rad = 0.5 * w[sid]
    ci = np.floor((sx - xmin) / px).astype(np.int64)
    cj = np.floor((sy - ymin) / px).astype(np.int64)
    rpx = int(math.ceil(rad.max() / px)) + 1
    r2 = rad * rad
    for dj in range(-rpx, rpx + 1):
        for di in range(-rpx, rpx + 1):
            ii = ci + di
            jj = cj + dj
            cx = xmin + (ii + 0.5) * px
            cy = ymin + (jj + 0.5) * px
            ok = ((cx - sx) ** 2 + (cy - sy) ** 2 <= r2) & (ii >= 0) & (ii < nx) & (jj >= 0) & (jj < ny)
            mask[jj[ok], ii[ok]] = True
    return mask


def exterior(free):
    """Free pixels that connect to the grid border through free pixels (run-based flood fill)."""
    ny, nx = free.shape
    starts = []
    ends = []
    rows = []
    for r in range(ny):
        row = free[r].astype(np.int8)
        if not row.any():
            rows.append(None)
            continue
        d = np.diff(np.concatenate([[0], row, [0]]))
        st = np.nonzero(d == 1)[0]
        en = np.nonzero(d == -1)[0]
        base = len(starts)
        starts.extend(st.tolist())
        ends.extend(en.tolist())
        rows.append((base, base + len(st)))
    n = len(starts)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)

    for r in range(ny - 1):
        a = rows[r]
        b = rows[r + 1]
        if a is None or b is None:
            continue
        i, j = a[0], b[0]
        while i < a[1] and j < b[1]:
            if max(starts[i], starts[j]) < min(ends[i], ends[j]):
                union(i, j)
            if ends[i] < ends[j]:
                i += 1
            else:
                j += 1
    seeds = set()
    for k in range(n):
        if starts[k] == 0 or ends[k] == nx:
            seeds.add(find(k))
    if rows[0] is not None:
        seeds.update(find(k) for k in range(rows[0][0], rows[0][1]))
    if rows[-1] is not None:
        seeds.update(find(k) for k in range(rows[-1][0], rows[-1][1]))
    out = np.zeros((ny, nx), dtype=bool)
    for r in range(ny):
        if rows[r] is None:
            continue
        for k in range(rows[r][0], rows[r][1]):
            if find(k) in seeds:
                out[r, starts[k]:ends[k]] = True
    return out


def silhouette(barrier):
    """Everything inside the outline of a barrier: the barrier itself plus the enclosed holes. A slit of a cell or two,
    such as the gap at a seam, doesn't let the outside in."""
    closed = ~exterior(~grown(barrier, 1))
    return ~exterior(~barrier) | ~grown(~closed, 1)


def grown(mask, px):
    """The mask with every cell within `px` steps of it."""
    out = mask.copy()
    for _ in range(px):
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        out = g
    return out


def placed(tris, at):
    """The model where the slicer prints it: moved so that its box is centred on `at` and z is 0."""
    flat = tris.reshape(-1, 3)
    lo, hi = flat.min(axis=0), flat.max(axis=0)
    return tris + np.array([at[0] - (lo[0] + hi[0]) / 2, at[1] - (lo[1] + hi[1]) / 2, -lo[2]])


def coverage(an, tris, every=False):
    """Compare wall coverage with the model cut at the middle of about twelve layers."""
    if len(tris) == 0:
        return {"error": "model has no triangles"}, None
    walls = an.wall
    if len(walls["x0"]) == 0:
        return {"error": "no wall lines"}, None
    layers = np.asarray(an.layers)
    heights = np.asarray(an.layer_heights)
    layer_of = np.asarray(walls["layer"], dtype=np.int64)
    usable = np.unique(layer_of)
    usable = usable[(usable >= 0) & (usable < len(layers))]
    if len(usable) == 0:
        return {"error": "no usable layers"}, None
    # On a raft the model starts higher up.
    first = usable[0]
    lift = layers[first] - an.layer_thick[first] if first > 0 else 0.0
    pick = np.unique(np.linspace(0, len(usable) - 1, len(usable) if every else min(COVER_LAYERS, len(usable))).round().astype(int))
    chosen = usable[pick]
    wx0 = np.asarray(walls["x0"])
    wy0 = np.asarray(walls["y0"])
    lo = tris.reshape(-1, 3).min(axis=0)
    hi = tris.reshape(-1, 3).max(axis=0)
    xmin = min(lo[0], wx0.min()) - 1.0
    ymin = min(lo[1], wy0.min()) - 1.0
    xmax = max(hi[0], np.asarray(walls["x1"]).max(), wx0.max()) + 1.0
    ymax = max(hi[1], np.asarray(walls["y1"]).max(), wy0.max()) + 1.0
    nx = int(math.ceil((xmax - xmin) / RASTER))
    ny = int(math.ceil((ymax - ymin) / RASTER))
    grid = (xmin, ymin, RASTER, nx, ny)
    rows = []
    first_open = None
    for li in chosen:
        z_top = layers[li]
        h = heights[li] if heights[li] > 0 else 0.2
        z_mid = z_top - h / 2.0 - lift
        sel = layer_of == li
        sub = {k: np.asarray(walls[k])[sel] for k in ("x0", "y0", "x1", "y1", "w")}
        lines = raster_walls(sub, grid)
        g_mask = silhouette(lines)
        seg, sign = model_cut(tris, z_mid)
        solid = fill_winding(seg, sign, grid)
        m_mask = silhouette(solid)
        stray = int(np.count_nonzero(lines & ~grown(solid, HOLE_SLACK_PX)))
        if li == 0 and len(an.first["x0"]):
            filled = raster_walls({k: np.asarray(v) for k, v in an.first.items()}, grid)
            # Slicers pull the first layer in a little, against the elephant's foot.
            core = ~grown(~solid, FOOT_PX)
            first_open = 100.0 * np.count_nonzero(core & ~filled) / max(int(core.sum()), 1)
        n_m = int(m_mask.sum())
        miss = int(np.count_nonzero(m_mask & ~g_mask))
        exc = int(np.count_nonzero(g_mask & ~m_mask))
        rows.append({
            "z_mid": round(float(z_mid), 3),
            "model_area_mm2": n_m * RASTER * RASTER,
            "missing_pct": 100.0 * miss / n_m if n_m else float("nan"),
            "excess_pct": 100.0 * exc / n_m if n_m else float("nan"),
            "stray_pct": 100.0 * stray / n_m if n_m else float("nan"),
        })
    # The first layer is judged by `first_layer_open_pct`, which allows for elephant-foot compensation.
    # A tip smaller than a few square lines can only be printed with whole lines.
    judged = rows[1:] if len(rows) > 1 and chosen[0] == 0 else rows
    judged = [r for r in judged if r["model_area_mm2"] >= SMALL_MM2]
    miss_all = [r["missing_pct"] for r in judged if math.isfinite(r["missing_pct"])]
    exc_all = [r["excess_pct"] for r in judged if math.isfinite(r["excess_pct"])]
    summary = {
        "layers_sampled": len(rows),
        "missing_pct_max": max(miss_all) if miss_all else None,
        "excess_pct_max": max(exc_all) if exc_all else None,
        "stray_pct_max": max([r["stray_pct"] for r in rows if math.isfinite(r["stray_pct"])], default=None),
        "first_layer_open_pct": first_open,
        "rows": rows,
        "raster_mm": RASTER,
    }
    return summary, (tris, an)


# --------------------------------------------------------------- output

def build_report(an, path, bed, stl, cov, model_info, extra_warnings):
    errors = []
    for code, e in sorted(an.f.errors.items()):
        errors.append({"code": code, "text": ERROR_TEXT.get(code, code), "count": e["count"],
                       "first_line": e["first_line"], "sample": e["sample"]})
    warnings = []
    for code, e in sorted(an.f.warnings.items()):
        warnings.append({"code": code, "text": WARN_TEXT.get(code, code), "count": e["count"],
                         "first_line": e["first_line"]})
    for w in extra_warnings:
        warnings.append({"code": w[0], "text": w[1], "count": 1, "first_line": 0})
    if stl and cov is not None and "missing_pct_max" in cov:
        for key, label, fail in (("missing_pct_max", "missing", COVER_FAIL_PCT), ("excess_pct_max", "excess", COVER_FAIL_PCT),
                                 ("stray_pct_max", "stray", COVER_FAIL_PCT), ("first_layer_open_pct", "first_layer_open", FIRST_FAIL_PCT)):
            v = cov.get(key)
            if v is not None and v > fail:
                errors.append({"code": "coverage_" + label, "text": "coverage %s %.2f%% above %.1f%%" % (label, v, fail),
                               "count": 1, "first_line": 0, "sample": ""})
            elif v is not None and v > COVER_WARN_PCT:
                warnings.append({"code": "coverage_" + label, "text":
                                 "coverage %s %.2f%% above %.1f%%" % (label, v, COVER_WARN_PCT),
                                 "count": 1, "first_line": 0})
    measures = an.measures()
    report = {
        "file": os.path.basename(path),
        "bed_mm": list(bed),
        "exit_code": 1 if errors else 0,
        "errors": errors,
        "warnings": warnings,
        "measures": measures,
    }
    if model_info is not None:
        lo, hi, vol = model_info
        bb = measures["extrusion_bbox"]
        half = 0.5 * (measures["width_mm_range"][1] if measures["width_mm_range"] else 0.4)
        grown = None
        if bb:
            grown = {
                "min": [bb["min"][i] - half for i in range(3)],
                "max": [bb["max"][i] + half for i in range(3)],
            }
        diff = None
        if grown is not None:
            diff = {
                "min": [round(grown["min"][i] - float(lo[i]), 3) for i in range(3)],
                "max": [round(grown["max"][i] - float(hi[i]), 3) for i in range(3)],
            }
        report["stl"] = {
            "file": os.path.basename(stl),
            "bbox_difference_mm": diff,
            "model_bbox_min": [round(float(v), 3) for v in lo],
            "model_bbox_max": [round(float(v), 3) for v in hi],
            "model_volume_mm3": vol,
            "extrusion_volume_ratio": (measures["path_volume_mm3"] / vol) if vol > 0 else None,
            "extrusion_bbox_grown_by_half_line": grown,
            "coverage": cov,
        }
    return report


def print_table(rep):
    m = rep["measures"]
    print("G-code check: %s   bed %s mm" % (rep["file"], "x".join("%g" % v for v in rep["bed_mm"])))
    print("")
    print("ERRORS: %d kind(s)" % len(rep["errors"]))
    for e in rep["errors"]:
        print("  %-18s x%-7d first line %-9d %s" % (e["code"], e["count"], e["first_line"], e["text"]))
    if not rep["errors"]:
        print("  none")
    print("WARNINGS: %d" % len(rep["warnings"]))
    for w in rep["warnings"]:
        print("  %-22s x%-7d %s" % (w["code"], w["count"], w["text"]))
    print("")
    print("MEASURES")
    print("  layers                    %d" % m["layers"])
    print("  moves                     %d (arcs %d, extruding %d)" % (m["moves"], m["arc_moves"], m["path_moves"]))
    print("  extruded volume           %.1f mm3 (on paths %.1f mm3)" % (m["extruded_volume_mm3"], m["path_volume_mm3"]))
    print("  filament                  %.3f m, %.2f g at %.2f g/cm3" % (m["filament_m"], m["filament_g"], m["density_g_cm3"]))
    for k, v in m["length_per_type_mm"].items():
        print("  length %-19s %.1f mm" % (k[:19], v))
    print("  extrusion path length     %.1f mm" % m["path_length_mm"])
    print("  travel length (XY)        %.1f mm" % m["travel_length_xy_mm"])
    print("  retractions               %d" % m["retractions"])
    print("  travels > 2 mm w/o retr.  %d" % m["travel_over_2mm_without_retraction"])
    if m["extrusion_bbox"]:
        print("  extrusion bbox            min %s  max %s" % (m["extrusion_bbox"]["min"], m["extrusion_bbox"]["max"]))
    print("  time estimate             %.1f s (5000 mm/s2 unless M204)" % m["time_estimate_s"])
    if m["width_mm_range"]:
        print("  width range (%s)     %.3f .. %.3f mm" % (m["width_source"], m["width_mm_range"][0], m["width_mm_range"][1]))
    if m["height_mm_range"]:
        print("  height range              %.3f .. %.3f mm" % (m["height_mm_range"][0], m["height_mm_range"][1]))
    print("  max volumetric flow       %.2f mm3/s" % m["max_volumetric_flow_mm3s"])
    print("  max nozzle target         %.0f C" % m["max_nozzle_target_c"])
    if "stl" in rep:
        s = rep["stl"]
        print("")
        print("AGAINST MODEL %s" % s["file"])
        print("  model bbox min %s max %s" % (s["model_bbox_min"], s["model_bbox_max"]))
        print("  model volume              %.1f mm3" % s["model_volume_mm3"])
        if s["extrusion_volume_ratio"] is not None:
            print("  volume ratio (paths/model) %.3f" % s["extrusion_volume_ratio"])
        if s["extrusion_bbox_grown_by_half_line"]:
            g = s["extrusion_bbox_grown_by_half_line"]
            print("  extrusion bbox + half line min %s max %s" % (
                [round(v, 3) for v in g["min"]], [round(v, 3) for v in g["max"]]))
            print("  bbox difference (extrusion - model) min %s max %s" % (
                s["bbox_difference_mm"]["min"], s["bbox_difference_mm"]["max"]))
        cov = s["coverage"]
        if cov and "rows" in cov:
            print("  coverage over %d layers at %.1f mm raster:" % (cov["layers_sampled"], cov["raster_mm"]))
            print("    z_mid     model mm2   missing %   excess %    stray %")
            for r in cov["rows"]:
                print("    %7.2f  %10.1f  %9.2f  %9.2f  %9.2f" % (r["z_mid"], r["model_area_mm2"], r["missing_pct"], r["excess_pct"], r["stray_pct"]))
            print("    worst missing %s %%, worst excess %s %%" % (
                "%.2f" % cov["missing_pct_max"] if cov["missing_pct_max"] is not None else "n/a",
                "%.2f" % cov["excess_pct_max"] if cov["excess_pct_max"] is not None else "n/a"))
        elif cov:
            print("  coverage not computed: %s" % cov.get("error", "?"))
    print("")
    print("RESULT: %s" % ("FAIL (%d error kind(s))" % len(rep["errors"]) if rep["errors"] else "PASS"))


def parse_bed(text):
    parts = text.lower().split("x")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("bed must look like 250x250x250")
    return tuple(float(p) for p in parts)


def run(path, bed=(250.0, 250.0, 250.0), density=1.24, stl=None, centre=True, every=False):
    """Analyse a file and return (report dict, analysis object)."""
    an = parse_gcode(path, bed, density)
    model_info = None
    cov = None
    extra = []
    if stl:
        tris = read_stl(stl)
        if centre and len(tris):
            tris = placed(tris, (bed[0] / 2, bed[1] / 2))
        lo, hi, vol = model_bbox_and_volume(tris)
        model_info = (lo, hi, vol)
        cov, _ = coverage(an, tris, every)
        if "error" in cov:
            extra.append(("no_wall_lines", "coverage not computed: " + cov["error"]))
    rep = build_report(an, path, bed, stl, cov, model_info, extra)
    return rep, an


def main(argv=None):
    ap = argparse.ArgumentParser(description="Independent G-code checker for MakoSlicer.")
    ap.add_argument("gcode")
    ap.add_argument("--stl", help="model the G-code was sliced from")
    ap.add_argument("--bed", type=parse_bed, default=(250.0, 250.0, 250.0))
    ap.add_argument("--density", type=float, default=1.24, help="filament density in g/cm3 (PLA 1.24)")
    ap.add_argument("--as-is", action="store_true", help="the model's own coordinates are the bed's (default: centred on the bed)")
    ap.add_argument("--every-layer", action="store_true", help="compare every layer with the model, not a dozen of them (slow)")
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    args = ap.parse_args(argv)
    rep, _ = run(args.gcode, args.bed, args.density, args.stl, not args.as_is, args.every_layer)
    if args.json:
        print(json.dumps(rep, indent=2, default=float))
    else:
        print_table(rep)
    return rep["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
