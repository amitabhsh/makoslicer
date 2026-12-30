"""The full comparison with OrcaSlicer. It goes on where it stopped when it is started again.

  python3 bench/suite.py --mako ./makoslicer --orca-run ./run_orca.sh --profiles machine.json process.json filament.json \
      --models DIR --real DIR --out DIR [--runs 7]

`--models` has the files of tools/make_models.py, `--real` those of bench/fetch_models.py. Each case is one JSON line in
OUT/results.jsonl: every single time, the peak memory, and what tools/check_gcode.py says about both files.
"""
import argparse, json, os, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "tools")]
import check_gcode

COMMON = ["brim_type=no_brim"]
REAL = ["benchy", "voron-drive", "voron-joint", "voron-filter", "voron-thread", "armadillo", "dragon", "nefertiti", "lucy"]
MADE = ["cube20", "tee", "gear", "calib", "plate25", "shark", "vase", "lattice", "bumpy1m"]
SETTINGS = {
    "layer 0.08": ["layer_height=0.08"], "layer 0.12": ["layer_height=0.12"], "layer 0.28": ["layer_height=0.28"],
    "infill 0%": ["sparse_infill_density=0%"], "infill 40%": ["sparse_infill_density=40%"], "infill 100%": ["sparse_infill_density=100%"],
    "gyroid": ["sparse_infill_pattern=gyroid"], "cubic": ["sparse_infill_pattern=cubic"], "honeycomb": ["sparse_infill_pattern=honeycomb"],
    "lightning": ["sparse_infill_pattern=lightning"],
    "classic walls": ["wall_generator=classic"], "variable walls": ["wall_generator=arachne"], "6 walls": ["wall_loops=6"],
    "tree supports": ["enable_support=1", "support_type=tree(auto)"], "straight supports": ["enable_support=1", "support_type=normal(auto)"],
    "ironing": ["ironing_type=top"], "fuzzy skin": ["fuzzy_skin=external"],
}


def cases():
    for m in REAL + MADE:
        yield "models", m, "default", [], None
    for m in ("benchy", "voron-drive"):
        for name, kv in SETTINGS.items():
            yield "settings", m, name, kv, None
    for m in ("bumpy10k", "bumpy30k", "bumpy100k", "bumpy300k", "bumpy1m", "bumpy3m"):
        yield "size", m, "default", [], None
    for m in ("benchy", "plate25", "bumpy1m"):
        for n in (1, 2, 4):
            yield "cores", m, "%d cores" % n, [], n


def measured(cmd):
    """compare.measured in a small process of its own: a program's peak memory counts what its parent held when it started."""
    code = "import json,sys; sys.path.insert(0, %r); from compare import measured; print(json.dumps(measured(sys.argv[1:])))" % str(HERE)
    p = subprocess.run([sys.executable, "-c", code] + cmd, capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def judge(gcode, stl):
    rep, _ = check_gcode.run(gcode, stl=stl)
    c = (rep.get("stl") or {}).get("coverage") or {}
    return {"errors": [e["code"] for e in rep["errors"]], "print_s": rep["measures"]["planned_time_s"], "filament_m": rep["measures"]["filament_m"],
            "missing_pct": c.get("missing_pct_max"), "excess_pct": c.get("excess_pct_max")}


def main():
    ap = argparse.ArgumentParser()
    for k in ("mako", "orca-run", "models", "real", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--profiles", nargs="*", default=[])
    ap.add_argument("--runs", type=int, default=7)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = out / "results.jsonl"
    done = {tuple(json.loads(l)["case"]) for l in log.read_text().splitlines()} if log.exists() else set()
    for group, model, name, kv, cores in cases():
        if (group, model, name) in done:
            continue
        stl = next((str(p) for d in (a.real, a.models) for p in [pathlib.Path(d) / (model + ".stl")] if p.exists()), None)
        if stl is None:
            print("no file for", model, flush=True)
            continue
        row = {"case": [group, model, name], "triangles": (os.path.getsize(stl) - 84) // 50}
        g = str(out / "mako.gcode")
        cmd = (["taskset", "-c", "0-%d" % (cores - 1)] if cores else []) + [a.mako, "slice", stl, "-o", g, "--json"]
        for p in a.profiles:
            cmd += ["-p", p]
        for x in COMMON + kv:
            cmd += ["-s", x]
        env = dict(os.environ, **({"ORCA_CPUS": "0-%d" % (cores - 1)} if cores else {}))
        got = {"mako": [], "orca": []}
        bad = {}
        # The first round warms the disk cache. The two take turns, so that a busy moment hits both.
        for i in range(a.runs + 1):
            m = measured(cmd)
            if m["ok"]:
                m.update(gcode=g, ms=json.loads(m["out"].strip().splitlines()[-1])["ms"])
                got["mako"].append(m)
            else:
                bad["mako"] = m["err"][-300:]
            p = subprocess.run([a.orca_run, stl, str(out / "orca")] + COMMON + kv, capture_output=True, text=True, env=env)
            o = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {"ok": False, "error": p.stderr[-300:]}
            if o.get("ok"):
                got["orca"].append(o)
            else:
                bad["orca"] = str(o.get("error")) + str(o.get("log", ""))[-300:]
        for who, runs in got.items():
            if who in bad or len(runs) < 2:
                row[who] = {"error": bad.get(who, "too few runs")}
                continue
            row[who] = {"wall_s": [round(r["wall_s"], 5) for r in runs[1:]], "cpu_s": [r["cpu_s"] for r in runs[1:]], "peak_mb": max(r["peak_rss_mb"] for r in runs)}
            if who == "mako":
                row[who]["ms"] = runs[-1]["ms"]
            row[who].update(judge(runs[-1]["gcode"], stl))
        with log.open("a") as f:
            f.write(json.dumps(row) + "\n")
        mid = lambda w: sorted(row[w]["wall_s"])[len(row[w]["wall_s"]) // 2] if "wall_s" in row[w] else float("nan")
        print("%-9s %-13s %-18s %8.4f %8.3f  %5.1fx  %s" % (group, model, name, mid("mako"), mid("orca"), mid("orca") / mid("mako"), bad or ""), flush=True)
    print("all done", flush=True)


if __name__ == "__main__":
    main()
