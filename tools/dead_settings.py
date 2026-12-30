"""Finds settings that change nothing: slices with each key changed and compares the G-code.

  python3 tools/dead_settings.py ./makoslicer MODELS_DIR
"""
import hashlib, re, subprocess, sys, tempfile, pathlib

mako, models = sys.argv[1], pathlib.Path(sys.argv[2])
listing = subprocess.run([mako, "settings"], capture_output=True, text=True).stdout
keys = re.findall(r"^([a-z0-9_]+) = (.*?) ?(\S*)$", listing, re.M)
raw = {m.group(1): m.group(2).strip() for m in re.finditer(r"^([a-z0-9_]+) = (.*)$", listing, re.M)}
# Settings that make others matter.
BASES = [
    ("calib", []),
    ("tee", ["enable_support=1", "skirt_loops=2", "brim_type=outer_only", "ironing_type=top", "fuzzy_skin=external", "raft_layers=2"]),
    ("tee", ["enable_support=1", "support_type=normal(auto)", "adaptive_layer_height=1", "enable_arc_fitting=1", "reduce_crossing_wall=1", "seam_slope_type=external", "gcode_flavor=klipper"]),
    ("shark", ["enable_support=1", "sparse_infill_filament=2", "enable_prime_tower=1", "wall_generator=classic", "small_perimeter_threshold=10", "pressure_advance=0.03", "default_jerk=8", "z_hop_types=spiral"]),
    ("calib", ["sparse_infill_pattern=lightning", "wall_loops=1", "alternate_extra_wall=1", "slow_down_layer_time=60", "support_interface_filament=2", "enable_support=1"]),
]
CHOICES = {
    "gcode_flavor": "reprapfirmware", "z_hop_types": "slope lift", "seam_position": "back", "ironing_type": "solid", "wall_generator": "classic",
    "wall_sequence": "outer wall/inner wall", "support_type": "normal(auto)", "brim_type": "brim_ears", "fuzzy_skin": "allwalls", "seam_slope_type": "all",
    "printer_model": "Other", "filament_type": "PETG", "filament_colour": "#112233",
}


def other(key, value):
    v = value.split(" ")[0]
    if key in CHOICES:
        return [CHOICES[key]]
    if "pattern" in key:
        return ["gyroid", "concentric", "rectilinear"]
    if "gcode" in key and key != "gcode_comments":
        return ["; changed"]
    if v in ("0", "1") and re.fullmatch(r"(enable|detect|use|adaptive|precise|only|extra|alternate|reduce|exclude|spiral|bridge_no|support_on|infill_comb|flush|gcode_comm|wipe$|skirt_h).*", key):
        return ["1" if v == "0" else "0"]
    if v.endswith("%"):
        x = float(v[:-1])
        return ["%g%%" % (x * 0.5 + 7)]
    try:
        x = float(v)
    except ValueError:
        return []
    return ["%g" % c for c in ((x * 1.5 or 2), (x * 0.7 or 1), x + 1, x + 0.1, max(x - 1, 0), 3, 1, 0.5)]


def digest(model, opts):
    with tempfile.NamedTemporaryFile(suffix=".gcode") as f:
        cmd = [mako, "slice", str(models / (model + ".stl")), "-o", f.name]
        for o in opts:
            cmd += ["-s", o]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if p.returncode:
            return None, p.stderr.strip()[-160:]
        # Comments alone don't count.
        text = re.sub(rb";[^\n]*", b"", pathlib.Path(f.name).read_bytes())
        return hashlib.sha1(text).hexdigest(), ""


base = [digest(m, o)[0] for m, o in BASES]
dead, refused = [], []
for key, value in raw.items():
    alive, why = False, ""
    for v in other(key, value):
        for (m, o), b in zip(BASES, base):
            d, err = digest(m, [x for x in o if not x.startswith(key + "=")] + [key + "=" + v])
            why = err or why
            if d and d != b:
                alive = True
                break
        if alive:
            break
    if not alive:
        (refused if why else dead).append((key, value, why))
print("%d settings, %d change nothing:" % (len(raw), len(dead)))
for k, v, _ in dead:
    print("  %s (default %s)" % (k, v))
print("could not be changed by this script:")
for k, v, w in refused:
    print("  %s (default %s): %s" % (k, v, w))
