"""Writes docs/PARITY.md from docs/orca-features.tsv and the verdicts below."""
import collections, csv, pathlib, sys

root = pathlib.Path(__file__).resolve().parent.parent
D, P, M = "done", "partial", "missing"
V = {
    "3MF project export": (P, "models only; settings are saved as a separate profile"), "STL export": (D, "`makoslicer convert`"),
    "Reload from disk": (M, ""), "Cut tool": (M, ""), "Emboss (3D text)": (M, ""), "Design tab": (M, ""),
    "Auto arrange": (D, "does not turn parts"), "Toolhead collision volumes": (M, "all objects are printed layer by layer"), "Mesh boolean": (M, "overlapping shells merge when sliced"),
    "Assemble tool": (M, ""), "Precise seam modifiers": (M, ""),
    "Adaptive variable layer height": (D, ""), "Smooth variable layer height": (P, "neighbouring heights change gradually; no control for it"), "Manual variable layer height": (M, ""),
    "Seam position Aligned": (D, ""), "Seam position Nearest": (D, ""), "Seam painting": (M, ""), "Scarf joint seam": (D, ""), "Conditional scarf joint": (M, ""),
    "Classic wall generator": (D, ""), "Arachne wall generator": (D, "own variable-width method; line-count changes step instead of tapering"), "Wall transition angle": (M, ""),
    "Wall transition length": (D, ""), "Minimum wall width": (D, ""), "Minimum feature size": (D, ""),
    "Monotonic": (D, ""), "Monotonic line": (D, ""), "Rectilinear": (D, ""), "Aligned Rectilinear": (D, ""), "Zig Zag": (D, ""), "Cross Zag": (M, ""), "Locked Zag": (M, ""),
    "Line": (D, ""), "Grid": (D, ""), "Triangles": (D, ""), "Tri-hexagon": (D, ""), "Cubic": (D, ""), "Adaptive Cubic": (P, "prints plain cubic"), "Quarter Cubic": (D, ""),
    "Support Cubic": (P, "prints plain cubic"), "Lightning": (D, ""), "Honeycomb": (D, ""), "3D Honeycomb": (D, ""), "Lateral Honeycomb": (D, ""), "Lateral Lattice": (D, ""),
    "Cross Hatch": (D, ""), "TPMS-D": (D, ""), "TPMS-FK": (D, ""), "Gyroid": (D, ""), "Gyroid Optimized": (M, ""), "Concentric": (D, ""), "Spiral Inset": (M, ""), "Hilbert Curve": (D, ""),
    "Adaptive density for gyroid and TPMS": (M, ""), "Sparse infill smooth corners": (M, ""), "Sparse infill flow ratio modifier": (M, ""),
    "Top and bottom shells": (D, "slopes are backed too"), "Ironing": (D, ""), "Extra bridge layers (beta)": (M, ""), "Texture displacement": (M, ""), "Paint-on fuzzy skin": (M, "fuzzy skin for the whole object works"),
    "Standard support": (D, ""), "Organic tree style": (D, "one tree style"), "Tree Slim style": (M, ""), "Tree Strong style": (M, ""), "Tree tip diameter": (M, "fixed"),
    "Tree branch density": (P, "through the branch distance"), "Support painting": (M, ""), "Support filament": (D, "also for the interface"),
    "Brim": (D, ""), "Brim ears painting": (M, "automatic ears work"), "Skirt": (D, ""), "Raft": (D, ""), "Auto brim for tree supports": (D, "trunks get a wider foot"),
    "Initial layer speed": (D, ""), "Other layers speed": (D, ""), "Overhang speed": (D, ""), "Travel speed": (D, ""), "Acceleration": (D, ""),
    "Smarter travel planning": (P, "`reduce_crossing_wall` goes around walls"), "Role-based wipe speed": (M, ""),
    "Prime tower": (D, ""), "Prime volume": (D, ""), "Prime volume per filament": (M, ""), "Internal ribs": (M, ""), "Wipe tower wall type": (M, ""), "Flush into infill": (M, ""),
    "Flush into objects": (M, ""), "Flush into support": (M, ""), "Color mixing": (M, ""), "Multicolor printing": (P, "one filament for each object or kind of line; no painting"), "Filament for features": (D, ""),
    "Machine G-code": (D, ""), "Printable space": (D, "rectangular beds"), "Retraction": (D, ""), "Z hop": (D, ""), "Belt printer support": (M, ""), "IDEX/IQEX parallel printing": (M, ""),
    "Arc fitting": (D, ""), "Printer agents": (M, ""), "Upload and Upload and Print": (M, ""), "Bambu Lab H2C and A2L support": (M, ""), "Mixed nozzle sizes": (M, ""),
    "Temperature tower": (D, ""), "Max volumetric speed test": (D, ""), "Pressure advance calibration": (D, "tower method"), "Flow ratio calibration": (D, "one pass"), "Retraction test": (D, ""),
    "Cornering calibration": (M, ""), "Input shaping calibration": (M, ""), "VFA test": (M, ""), "Tolerance test": (D, ""),
    "Speed Dial": (M, ""), "Expert, Advanced and Simple modes": (P, "a short list and a searchable full one"), "Keyboard shortcuts": (D, ""), "Transfer or discard changes": (M, ""),
    "User profiles": (P, "load and save files; no library"), "Import and export": (D, "reads OrcaSlicer's JSON profiles"),
    "CLI mode": (D, ""), "CLI slice action": (D, ""), "CLI model info": (D, ""), "CLI slicing data cache": (M, ""), "CLI validity checks": (P, "settings that cannot print are refused"),
    "CLI default filament": (D, "always there"), "CLI project upgrade": (M, ""), "Python plugins": (M, ""), "Plugin permissions": (M, ""), "Plugin full access switch": (M, ""), "Local plugins": (M, ""), "Cloud plugins": (M, ""),
}
rows = list(csv.DictReader(open(root / "docs/orca-features.tsv"), delimiter="\t"))
keys = list(rows[0])
count, by = collections.Counter(), collections.defaultdict(collections.Counter)
body, last, unknown = [], None, []
for r in rows:
    cat, name, what, imp, url = (r[k] for k in keys[:5])
    base = name.replace(" (new in 2.5)", "")
    if base not in V:
        unknown.append(base)
        continue
    verdict, note = V[base]
    count[verdict] += 1
    by[imp][verdict] += 1
    if cat != last:
        body += ["", "## " + cat, "", "| Feature | Status | Notes |", "|---|---|---|"]
        last = cat
    body.append("| [%s](%s) | %s | %s |" % (name, url, verdict, note))
if unknown:
    sys.exit("no verdict for: " + ", ".join(unknown))
n = sum(count.values())
head = ["# Feature parity with OrcaSlicer 2.5", "",
        "Every feature we found in OrcaSlicer's user documentation (December 2026), and where MakoSlicer stands. The inventory was made from the wiki and the release notes; a few pages could not be read, so it is not complete.", "",
        "| Importance | Features | Done | Partial | Missing |", "|---|---|---|---|---|"]
for imp in ("core", "common", "niche"):
    c = by[imp]
    head.append("| %s | %d | %d | %d | %d |" % (imp, sum(c.values()), c[D], c[P], c[M]))
head.append("| **all** | **%d** | **%d** | **%d** | **%d** |" % (n, count[D], count[P], count[M]))
head += ["", "“Core” is what most prints need, “common” is widely used, “niche” is for special cases."]
(root / "docs/PARITY.md").write_text("\n".join(head + body) + "\n")
print("\n".join(head[4:9]))
