"""Times MakoSlicer and OrcaSlicer on the same models with the same profiles, on this machine.

  python3 bench/compare.py --mako ./mako --orca-run ./run_orca.sh --profiles machine.json process.json filament.json \
      --models DIR --out DIR [--runs 3] [--set key=value ...] [--only name,name]

`--orca-run` is a program that takes MODEL OUTDIR [key=value ...], slices with OrcaSlicer's command line and prints one
line of JSON with wall_s, cpu_s, peak_rss_mb, gcode, layers, filament_mm and est_time_s. Every program runs `--runs`
times after one run that warms the disk cache, in turns; the fastest run counts, and the largest memory.
"""
import argparse, json, os, pathlib, platform, resource, subprocess, sys, time


def measured(cmd):
    t = time.perf_counter()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    out = p.stdout.read()
    err = p.stderr.read()
    _, status, ru = os.wait4(p.pid, 0)
    wall = time.perf_counter() - t
    unit = 1 if platform.system() == "Darwin" else 1024
    return {"ok": status == 0, "wall_s": wall, "cpu_s": ru.ru_utime + ru.ru_stime, "peak_rss_mb": ru.ru_maxrss * unit / 1048576, "out": out, "err": err}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mako", required=True)
    ap.add_argument("--orca-run")
    ap.add_argument("--profiles", nargs="*", default=[])
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--only", default="")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    names = [n for n in a.only.split(",") if n] or sorted(p.stem for p in pathlib.Path(a.models).glob("*.stl"))
    rows = []
    for name in names:
        stl = str(pathlib.Path(a.models) / (name + ".stl"))
        best = {}
        for i in range(a.runs + 1):
            (out / "mako").mkdir(parents=True, exist_ok=True)
            g = str(out / "mako" / (name + ".gcode"))
            cmd = [a.mako, "slice", stl, "-o", g, "--json"]
            for p in a.profiles:
                cmd += ["-p", p]
            for kv in a.set:
                cmd += ["-s", kv]
            m = measured(cmd)
            if not m["ok"]:
                m["error"] = (m["err"] or m["out"])[-300:]
            else:
                j = json.loads(m["out"].strip().splitlines()[-1])
                m.update(gcode=g, layers=j["layers"], filament_mm=j["filament_mm"], est_time_s=j["seconds"], ms=j["ms"])
            runs = {"mako": m}
            if a.orca_run:
                d = out / "orca" / name
                d.mkdir(parents=True, exist_ok=True)
                p = subprocess.run([a.orca_run, stl, str(d)] + a.set, capture_output=True, text=True)
                try:
                    runs["orca"] = json.loads(p.stdout.strip().splitlines()[-1])
                except (IndexError, ValueError):
                    runs["orca"] = {"ok": False, "error": (p.stderr or p.stdout)[-300:]}
            for who, r in runs.items():
                r.pop("out", None), r.pop("err", None)
                if i == 0 and r.get("ok"):
                    continue
                b = best.get(who)
                if b is None or (r.get("ok") and r["wall_s"] < b.get("wall_s", 1e9)):
                    peak = max(r.get("peak_rss_mb", 0), (b or {}).get("peak_rss_mb", 0))
                    best[who] = dict(r, peak_rss_mb=peak)
                elif r.get("ok"):
                    b["peak_rss_mb"] = max(b["peak_rss_mb"], r["peak_rss_mb"])
        rows.append({"model": name, "triangles": (os.path.getsize(stl) - 84) // 50, **best})
        m, o = best.get("mako", {}), best.get("orca", {})
        f = lambda r, k, n=2: ("%.*f" % (n, r[k])) if r.get("ok") and r.get(k) is not None else "fail"
        line = "%-9s %8d tri | mako %7s s %6s MB" % (name, rows[-1]["triangles"], f(m, "wall_s", 3), f(m, "peak_rss_mb", 0))
        if o:
            ratio = "%.1fx" % (o["wall_s"] / m["wall_s"]) if o.get("ok") and m.get("ok") else "-"
            line += " | orca %7s s %6s MB | %6s | layers %s/%s | filament %s/%s m | est %s/%s min" % (
                f(o, "wall_s", 3), f(o, "peak_rss_mb", 0), ratio, m.get("layers"), o.get("layers"),
                "%.2f" % (m.get("filament_mm", 0) / 1000), "%.2f" % ((o.get("filament_mm") or 0) / 1000),
                "%.0f" % (m.get("est_time_s", 0) / 60), "%.0f" % ((o.get("est_time_s") or 0) / 60))
        for who, r in best.items():
            if not r.get("ok"):
                line += "\n   %s: %s" % (who, r.get("error"))
        print(line, flush=True)
    info = {"machine": platform.platform(), "cpus": os.cpu_count(), "runs": a.runs, "set": a.set, "rows": rows}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
