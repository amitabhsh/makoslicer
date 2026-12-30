"""Downloads well-known public models and writes them as STL files: python3 bench/fetch_models.py DIR

3DBenchy and the Voron parts are used as they are. The scans are turned upright and scaled to 100 mm. Nothing here
is part of MakoSlicer; each model keeps its own licence.
"""
import pathlib, sys, urllib.request

import numpy as np

BENCHY = "https://raw.githubusercontent.com/CreativeTools/3DBenchy/master/Single-part/3DBenchy.stl"
VORON = "https://raw.githubusercontent.com/VoronDesign/Voron-2/Voron2.4/STLs/"
SCANS = "https://raw.githubusercontent.com/alecjacobson/common-3d-test-models/master/data/"
PARTS = {"benchy": BENCHY,
         "voron-drive": VORON + "Gantry/AB_Drive_Units/a_drive_frame_lower.stl",
         "voron-joint": VORON + "Gantry/X_Axis/XY_Joints/xy_joint_right_lower_MGN12.stl",
         "voron-filter": VORON + "Exhaust_Filter/exhaust_filter_housing.stl",
         "voron-thread": VORON + "Test_Prints/Thread_Test_1_x1_Rev1.STL"}
SCANNED = {"armadillo": "armadillo", "dragon": "xyzrgb_dragon", "nefertiti": "nefertiti", "lucy": "lucy"}
# These have z up already.
UPRIGHT = {"nefertiti", "lucy"}


def fetch(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read()


def write_stl(path, tris):
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    out = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    out["n"] = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    out["v"] = tris
    path.write_bytes(b"\0" * 80 + np.uint32(len(tris)).tobytes() + out.tobytes())


def scan(name, text):
    verts, faces = [], []
    for line in text.decode().splitlines():
        w = line.split()
        if w[:1] == ["v"]:
            verts.append([float(x) for x in w[1:4]])
        elif w[:1] == ["f"]:
            f = [int(x.split("/")[0]) - 1 for x in w[1:]]
            faces += [(f[0], f[k], f[k + 1]) for k in range(1, len(f) - 1)]
    v = np.array(verts)
    if name not in UPRIGHT:
        v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1)
    v = (v - v.min(axis=0)) * (100.0 / np.ptp(v, axis=0).max())
    return v[np.array(faces)]


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, url in PARTS.items():
        (out / (name + ".stl")).write_bytes(fetch(url))
    for name, file in SCANNED.items():
        write_stl(out / (name + ".stl"), scan(name, fetch(SCANS + file + ".obj")))
    for p in sorted(out.glob("*.stl")):
        d = p.read_bytes()
        v = np.frombuffer(d, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)["v"].reshape(-1, 3)
        print("%-14s %8d triangles  %s mm" % (p.stem, len(v) // 3, " x ".join("%.1f" % x for x in np.ptp(v, axis=0))))


main()
