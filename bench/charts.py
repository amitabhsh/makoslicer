"""Draws the benchmark charts from bench/results.jsonl: python3 bench/charts.py

Writes docs/images/bench-*.svg. Standard library only, and the same input gives the same files.
"""
import json, math, pathlib, statistics
from xml.sax.saxutils import escape

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"
REAL = [("benchy", "3DBenchy"), ("voron-drive", "Voron drive frame"), ("voron-joint", "Voron XY joint"),
        ("voron-filter", "Voron filter housing"), ("voron-thread", "Voron thread test"), ("armadillo", "Armadillo scan"),
        ("dragon", "Dragon scan"), ("nefertiti", "Nefertiti scan"), ("lucy", "Lucy scan")]
SETTINGS = {
    "layer 0.08": "0.08 mm layers", "layer 0.12": "0.12 mm layers", "layer 0.28": "0.28 mm layers",
    "infill 0%": "0% infill", "infill 40%": "40% infill", "infill 100%": "100% infill",
    "gyroid": "Gyroid infill", "cubic": "Cubic infill", "honeycomb": "Honeycomb infill", "lightning": "Lightning infill",
    "classic walls": "Classic walls", "variable walls": "Variable-width walls", "6 walls": "6 walls",
    "tree supports": "Tree supports", "straight supports": "Straight supports", "ironing": "Ironing",
    "fuzzy skin": "Fuzzy skin",
}

# A light card of its own, so one set of inks reads on a light page and on a dark one.
SURFACE, BORDER, INK, INK2, GRID, AXIS = "#ffffff", "#d0d0d0", "#191919", "#555555", "#e7e7e7", "#999999"
MAKO, ORCA = "#257de0", "#f47230"
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
W = 820
MACHINE = "Linux VM (arm64, 4 cores, 4 GB) on an Apple silicon Mac. OrcaSlicer 2.5.5. 29 December 2026."


def load():
    lines = (ROOT / "bench" / "results.jsonl").read_text().splitlines()
    return {tuple(r["case"]): r for r in map(json.loads, lines)}


def median(row, who):
    return statistics.median(row[who]["wall_s"])


def seconds(s):
    return "%.3f s" % s if s < 1 else "%.2f s" % s if s < 10 else "%.1f s" % s


def text(x, y, s, size=13, fill=INK, anchor="start", weight=400):
    return ('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="%s" font-weight="%d">%s</text>'
            % (round(x, 2), round(y, 2), size, fill, anchor, weight, escape(s)))


def line(x1, y1, x2, y2, stroke, extra=""):
    return '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s"%s/>' % (
        round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2), stroke, extra)


def bar(x, y, w, h, fill):
    """A bar from its baseline at x, with a rounded data end."""
    r = min(4, w, h / 2)
    return '<path d="M%.2f %.2fh%.2fa%g %g 0 0 1 %g %gv%ga%g %g 0 0 1 %g %gh%.2fz" fill="%s"/>' % (
        x, y, w - r, r, r, r, r, h - 2 * r, r, r, -r, r, -(w - r), fill)


def legend(y):
    out = []
    for x, colour, name in ((24, MAKO, "MakoSlicer"), (140, ORCA, "OrcaSlicer 2.5.5")):
        out.append('<rect x="%d" y="%d" width="12" height="12" rx="3" fill="%s"/>' % (x, y - 11, colour))
        out.append(text(x + 18, y, name))
    return out


def save(name, height, title, desc, subtitle, body, caption):
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
           'aria-labelledby="title desc" font-family="%s">' % (W, height, W, height, FONT),
           '<title id="title">%s</title>' % escape(title),
           '<desc id="desc">%s</desc>' % escape(desc),
           '<rect x="0.5" y="0.5" width="%d" height="%d" rx="10" fill="%s" stroke="%s"/>' % (W - 1, height - 1, SURFACE, BORDER),
           text(24, 34, title, 18, weight=600),
           text(24, 56, subtitle, 13, INK2)]
    out += body
    out += [text(24, height - 14 - 18 * (len(caption) - 1 - i), c, 12, INK2) for i, c in enumerate(caption)]
    (OUT / name).write_text("\n".join(out + ["</svg>"]) + "\n", encoding="utf-8")


def paired(name, title, subtitle, header, values, label, ratio_word, caption):
    """Two bars from zero for each real model, and OrcaSlicer's value over MakoSlicer's at the right."""
    x0, span, top, step, h = 184, 440, 112, 42, 15
    largest = max(max(m, o) for _, m, o in values)
    body = legend(86) + [text(W - 24, 86, header, 12, INK2, "end")]
    said = []
    for i, (model, mako, orca) in enumerate(values):
        y = top + i * step
        body.append(text(x0 - 12, y + h + 6, model, 13, anchor="end"))
        for k, (value, colour) in enumerate(((mako, MAKO), (orca, ORCA))):
            yk = y + k * (h + 2)
            w = span * value / largest
            body.append(bar(x0, yk, w, h, colour))
            body.append(text(x0 + w + 6, yk + 12, label(value), 12, INK2))
        body.append(text(W - 24, y + h + 6, "%.1f×" % (orca / mako), 14, anchor="end", weight=600))
        said.append("%s %s against %s (%.1f times %s)" % (model, label(mako), label(orca), orca / mako, ratio_word))
    end = top + len(values) * step
    body.append(line(x0, top - 6, x0, end - 4, AXIS))
    desc = "MakoSlicer against OrcaSlicer 2.5.5. " + "; ".join(said) + "."
    save(name, end + 20 + 18 * len(caption), title, desc, subtitle, body, caption)


def size_chart(data):
    rows = sorted((r for k, r in data.items() if k[0] == "size"), key=lambda r: r["triangles"])
    x0, x1, y0, y1 = 88, 768, 112, 432
    lx, hx, ly, hy = math.log10(8000), math.log10(4000000), math.log10(0.06), math.log10(40)

    def px(n):
        return x0 + (x1 - x0) * (math.log10(n) - lx) / (hx - lx)

    def py(s):
        return y1 - (y1 - y0) * (math.log10(s) - ly) / (hy - ly)

    body = legend(86)
    for s in (0.1, 0.3, 1, 3, 10, 30):
        body.append(line(x0, py(s), x1, py(s), GRID))
        body.append(text(x0 - 10, py(s) + 4, "%g s" % s, 12, INK2, "end"))
    for n, name in ((10000, "10k"), (30000, "30k"), (100000, "100k"), (300000, "300k"), (1000000, "1M"), (3000000, "3M")):
        body.append(line(px(n), y1, px(n), y1 + 5, AXIS))
        body.append(text(px(n), y1 + 20, name, 12, INK2, "middle"))
    body.append(line(x0, y1, x1, y1, AXIS))
    body.append(text((x0 + x1) / 2, y1 + 40, "Triangles in the model (log scale)", 12, INK2, "middle"))
    body.append('<text transform="translate(26 %d) rotate(-90)" font-size="12" fill="%s" text-anchor="middle">'
                'Seconds to G-code (log scale)</text>' % ((y0 + y1) // 2, INK2))
    for who, colour, dy in (("orca", ORCA, -11), ("mako", MAKO, 21)):
        points = [(px(r["triangles"]), py(median(r, who))) for r in rows]
        body.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round"/>'
                    % (" ".join("%.2f,%.2f" % p for p in points), colour))
        for (x, y), r in zip(points, rows):
            body.append('<circle cx="%.2f" cy="%.2f" r="4.5" fill="%s" stroke="%s" stroke-width="2"/>' % (x, y, colour, SURFACE))
            body.append(text(x, y + dy, seconds(median(r, who)), 12, INK, "middle"))
    said = "; ".join("%d triangles %s against %s" % (r["triangles"], seconds(median(r, "mako")), seconds(median(r, "orca"))) for r in rows)
    runs = min(len(rows[-1][w]["wall_s"]) for w in ("mako", "orca"))
    save("bench-size.svg", 530, "Time as the model grows",
         "MakoSlicer against OrcaSlicer 2.5.5 on the same bumpy ball, both axes logarithmic. " + said + ".",
         "The same bumpy ball with more and more triangles. Lower is better.", body,
         ["Median of 5 runs; the largest ball has %d. Whole run, from program start to finished G-code." % runs, MACHINE])


def settings_chart(data):
    ratio = lambda r: median(r, "orca") / median(r, "mako")
    rows = sorted(((ratio(r), SETTINGS[k[2]]) for k, r in data.items() if k[:2] == ("settings", "benchy")),
                  key=lambda v: (-v[0], v[1]))
    usual = ratio(data[("models", "benchy", "default")])
    x0, span, top, step = 184, 560, 112, 24
    largest = max(v for v, _ in rows)
    end = top + len(rows) * step
    body = []
    ticks = range(0, int(largest) + 1, 2)
    for t in ticks:
        x = x0 + span * t / largest
        body.append(line(x, top - 6, x, end, AXIS if t == 0 else GRID))
        body.append(text(x, end + 17, "%d×" % t, 12, INK2, "middle"))
    for i, (v, name) in enumerate(rows):
        y = top + i * step
        w = span * v / largest
        body.append(text(x0 - 12, y + 13, name, 13, anchor="end"))
        body.append(bar(x0, y + 1, w, 16, MAKO))
    xd = x0 + span * usual / largest
    body.append(line(xd, top - 10, xd, end, INK2, ' stroke-width="1.5" stroke-dasharray="6 4"'))
    body.append(text(xd, top - 18, "Default settings %.1f×" % usual, 12, INK2, "middle"))
    for i, (v, name) in enumerate(rows):
        x = x0 + span * v / largest + 6
        # A white ground keeps a value readable where the dashed line passes behind it.
        body.append('<rect x="%.2f" y="%d" width="32" height="16" fill="%s"/>' % (x - 2, top + i * step + 1, SURFACE))
        body.append(text(x, top + i * step + 13, "%.1f×" % v, 12))
    said = "; ".join("%s %.1f times" % (name, v) for v, name in rows)
    save("bench-settings.svg", end + 80, "How many times faster MakoSlicer is, by setting",
         "3DBenchy, default settings with one changed at a time. MakoSlicer's speed relative to OrcaSlicer 2.5.5: %s. "
         "Default settings %.1f times." % (said, usual),
         "3DBenchy, one setting changed at a time. Longer is better for MakoSlicer.", body,
         ["OrcaSlicer 2.5.5 median seconds divided by MakoSlicer median seconds, 5 runs each.", MACHINE])


def main():
    data = load()
    OUT.mkdir(parents=True, exist_ok=True)
    real = [(name, data[("models", key, "default")]) for key, name in REAL]
    paired("bench-time.svg", "Time to slice real models", "Median seconds, from program start to finished G-code. Shorter is better.",
           "MakoSlicer faster by", [(n, median(r, "mako"), median(r, "orca")) for n, r in real], seconds, "faster",
           ["Median of 5 runs. Same Voron 2.4 profiles, 0.20 mm layers, PLA, no brim.", MACHINE])
    paired("bench-memory.svg", "Peak memory on real models", "Highest memory use while slicing. Shorter is better.",
           "MakoSlicer uses less by", [(n, r["mako"]["peak_mb"], r["orca"]["peak_mb"]) for n, r in real],
           lambda v: "%.0f MB" % v, "less",
           ["Peak resident memory over all runs. Same Voron 2.4 profiles, 0.20 mm layers, PLA, no brim.", MACHINE])
    size_chart(data)
    settings_chart(data)


if __name__ == "__main__":
    main()
