"""Checks every OUT/NAME.gcode against MODELS/NAME.stl and prints one line each."""
import json, pathlib, sys
import check_gcode as cg

out, models = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
bad = 0
print("%-10s %6s %8s %7s %8s %8s %8s %8s %9s %7s  %s" % ("model", "layers", "filam m", "time s", "missing%", "excess%", "stray%", "open%", "travel m", "retr", "errors"))
for g in sorted(out.glob("*.gcode")):
    stl = models / (g.stem + ".stl")
    rep, _ = cg.run(str(g), stl=str(stl) if stl.exists() else None)
    m, c = rep["measures"], (rep.get("stl") or {}).get("coverage") or {}
    num = lambda k: "%.2f" % c[k] if c.get(k) is not None else "-"
    codes = ", ".join("%s x%d (line %d)" % (e["code"], e["count"], e["first_line"]) for e in rep["errors"]) or "none"
    bad += bool(rep["errors"])
    print("%-10s %6d %8.2f %7.0f %8s %8s %8s %8s %9.1f %7d  %s" % (g.stem, m["layers"], m["filament_m"], m["planned_time_s"], num("missing_pct_max"), num("excess_pct_max"), num("stray_pct_max"), num("first_layer_open_pct"), m["travel_length_xy_mm"] / 1000, m["retractions"], codes), flush=True)
sys.exit(1 if bad else 0)
