"""Tests `makoslicer mcp` from the outside: python3 tools/test_mcp.py ./makoslicer MODEL.stl"""
import base64, binascii, json, os, pathlib, shutil, struct, subprocess, sys, tempfile, zlib

mako, model = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
failed = 0
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


def check(what, ok, got=""):
    global failed
    failed += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  got: %s" % str(got)[:400]))


class Server:
    def __init__(self, cwd, env=None):
        self.p = subprocess.Popen([mako, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env)
        self.n = 0

    def raw(self, data):
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def line(self):
        return json.loads(self.p.stdout.readline())

    def ask(self, method, params=None, meta=None):
        self.n += 1
        m = {"jsonrpc": "2.0", "id": self.n, "method": method, "params": dict(params or {})}
        if meta:
            m["params"]["_meta"] = meta
        self.raw(json.dumps(m).encode() + b"\n")
        r = self.line()
        assert r["id"] == self.n, r
        return r

    def tool_raw(self, name, **args):
        r = self.ask("tools/call", {"name": name, "arguments": args})["result"]
        if not r.get("isError"):
            assert json.loads(r["content"][0]["text"]) == r["structuredContent"]
        return r

    def tool(self, name, **args):
        r = self.tool_raw(name, **args)
        if r.get("isError"):
            return None, r["content"][0]["text"]
        return r["structuredContent"], ""


def write_boxes_stl(path, boxes):
    """Write an axis-aligned multi-box binary STL with outward triangle winding."""
    tris = []
    for x0, y0, z0, x1, y1, z1 in boxes:
        v = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        faces = [
            ((0, 0, -1), (0, 2, 1)), ((0, 0, -1), (0, 3, 2)),
            ((0, 0, 1), (4, 5, 6)), ((0, 0, 1), (4, 6, 7)),
            ((0, -1, 0), (0, 1, 5)), ((0, -1, 0), (0, 5, 4)),
            ((0, 1, 0), (3, 7, 6)), ((0, 1, 0), (3, 6, 2)),
            ((-1, 0, 0), (0, 4, 7)), ((-1, 0, 0), (0, 7, 3)),
            ((1, 0, 0), (1, 2, 6)), ((1, 0, 0), (1, 6, 5)),
        ]
        for n, (a, b, c) in faces:
            tris.append((n, v[a], v[b], v[c]))
    with open(path, "wb") as fh:
        fh.write(b"MakoSlicer test STL".ljust(80, b"\x00"))
        fh.write(struct.pack("<I", len(tris)))
        for n, va, vb, vc in tris:
            fh.write(struct.pack("<12fH", *n, *va, *vb, *vc, 0))


def validate_png(raw, exp_w=None, exp_h=None):
    """Pure-Python PNG validator verifying signature, chunk CRC32s, IHDR, IDAT zlib, and pixel variance."""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return False, "bad PNG signature"
    pos = 8
    chunks = []
    idat = bytearray()
    ihdr = None
    while pos < len(raw):
        if pos + 8 > len(raw):
            return False, "truncated chunk header"
        length, ctype = struct.unpack(">I4s", raw[pos:pos + 8])
        pos += 8
        if pos + length + 4 > len(raw):
            return False, "truncated chunk body"
        cdata = raw[pos:pos + length]
        pos += length
        crc_got, = struct.unpack(">I", raw[pos:pos + 4])
        pos += 4
        crc_exp = binascii.crc32(ctype + cdata) & 0xFFFFFFFF
        if crc_got != crc_exp:
            return False, f"CRC mismatch on {ctype!r}: {crc_got:#x} != {crc_exp:#x}"
        chunks.append(ctype)
        if ctype == b"IHDR":
            if len(cdata) != 13:
                return False, f"bad IHDR length {len(cdata)}"
            ihdr = struct.unpack(">IIBBBBB", cdata)
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            if len(cdata) != 0:
                return False, "non-empty IEND"
    if not chunks or chunks[0] != b"IHDR" or chunks[-1] != b"IEND" or not idat:
        return False, f"bad chunk sequence {chunks}"
    width, height, bit_depth, color_type, comp, flt, interlace = ihdr
    if bit_depth != 8 or color_type != 2 or comp != 0 or flt != 0 or interlace != 0:
        return False, f"unexpected IHDR {ihdr}"
    if exp_w is not None and width != exp_w:
        return False, f"width {width} != {exp_w}"
    if exp_h is not None and height != exp_h:
        return False, f"height {height} != {exp_h}"
    try:
        decompressed = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        return False, f"zlib decompress failed: {exc}"
    stride = width * 3
    expected_len = height * (1 + stride)
    if len(decompressed) != expected_len:
        return False, f"decompressed len {len(decompressed)} != {expected_len}"
    colors = set()
    non_bg = 0
    bg = (20, 24, 32)
    for y in range(height):
        row_start = y * (1 + stride)
        ftype = decompressed[row_start]
        if ftype not in (0, 1):
            return False, f"unsupported PNG filter {ftype} on row {y}"
        row = bytearray(decompressed[row_start + 1:row_start + 1 + stride])
        if ftype == 1:
            for x in range(3, stride):
                row[x] = (row[x] + row[x - 3]) & 0xFF
        for x in range(0, stride, 3):
            px = (row[x], row[x + 1], row[x + 2])
            colors.add(px)
            if px != bg:
                non_bg += 1
    if len(colors) < 3:
        return False, f"too few distinct colors ({len(colors)}): {sorted(colors)[:5]}"
    if non_bg < max(1, (width * height) // 100):
        return False, f"too few non-background pixels ({non_bg}/{width * height})"
    return True, f"{width}x{height} colors={len(colors)} non_bg={non_bg}"


def main():
    d = tempfile.mkdtemp()
    s = Server(d)
    # The older way of starting, then the newer one, on one connection.
    r = s.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})["result"]
    check("initialize agrees on the client's version", r["protocolVersion"] == "2025-06-18" and "tools" in r["capabilities"], r)
    check("an unknown old version gets the newest old one", s.ask("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == "2025-11-25")
    s.raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    check("a notification gets no answer, ping does", s.ask("ping")["result"] == {})
    r = s.ask("server/discover", meta=META)["result"]
    check("discover names the new version", r["supportedVersions"] == ["2026-07-28"] and r["resultType"] == "complete" and "ttlMs" in r and "cacheScope" in r, r)
    e = s.ask("tools/list", meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"})["error"]
    check("a version it can't serve is refused", e["code"] == -32022 and e["data"] == {"supported": ["2026-07-28"], "requested": "1900-01-01"}, e)
    old, new = s.ask("tools/list")["result"], s.ask("tools/list", meta=META)["result"]
    check(
        "ten tools in order",
        [t["name"] for t in old["tools"]] == [
            "slice",
            "compare_settings",
            "list_settings",
            "model_info",
            "check_gcode",
            "calibrate",
            "convert_model",
            "analyze_printability",
            "find_orientation",
            "render_preview",
        ],
    )
    check("new results say that they are complete", new["resultType"] == "complete" and "resultType" not in old and new["tools"] == old["tools"])
    s.raw(b"nonsense\n")
    check("nonsense is a parse error", s.line()["error"]["code"] == -32700)
    s.raw(b"[1]\n")
    check("a list is an invalid request", s.line()["error"]["code"] == -32600)
    check("an unknown method is refused", s.ask("resources/list")["error"]["code"] == -32601)
    check("an unknown tool is refused", s.ask("tools/call", {"name": "rm"})["error"]["code"] == -32602)
    s.raw(b'{"jsonrpc":"2.0","id":"a\\"b","method":"pi')
    s.raw(b'ng"}\n{"jsonrpc":"2.0","id":7,"method":"ping"}\r\n')
    check("a split line, a text id and two at once", s.line()["id"] == 'a"b' and s.line()["id"] == 7)

    r, why = s.tool("model_info", models=[model])
    check("model_info", r and r["objects"][0]["triangles"] > 0 and len(r["objects"][0]["size_mm"]) == 3, why)
    model_tris = r["objects"][0]["triangles"] if r else 0
    r, why = s.tool("list_settings")
    check("list_settings gives categories and printers", r and len(r["categories"]) > 3 and r["printers"], why)
    check("list_settings gives variants and materials", r and r["variants"] == ["0.12 Fine", "0.20 Standard", "0.28 Draft"] and r["materials"] == ["PLA", "PETG", "ABS", "ASA", "TPU"], r)
    r, why = s.tool("list_settings", search="Layer HEIGHT")
    check("list_settings finds the layer height", r and "layer_height" in [k["key"] for k in r["settings"]], why)
    check("a search without a match says so", "No setting matches" in s.tool("list_settings", search="zzzz")[1])

    out = os.path.join(d, "a.gcode")
    r, why = s.tool("slice", models=[model], output="a.gcode", settings={"layer_height": 0.28, "enable_support": True, "sparse_infill_density": "20%"})
    check("slice writes the file it names", r and os.path.samefile(r["file"], out) and r["layers"] > 0 and r["filament_g"] > 0, why or r)
    text = open(out).read()
    check("the settings arrived", "HEIGHT:0.28" in text, text[:300])
    size = os.path.getsize(out)
    check("an existing file is kept", "exists already" in s.tool("slice", models=[model], output=out)[1] and os.path.getsize(out) == size)
    r, why = s.tool("slice", models=[model], output=out, overwrite=True)
    check("unless overwrite is true", r and os.path.getsize(out) != size, why)
    link = os.path.join(d, "link.gcode")
    os.symlink("/nowhere/x", link)
    check("a dangling link counts as existing", "exists already" in s.tool("slice", models=[model], output=link)[1])
    for name in ("~/.zshrc", "/etc/hosts", "run.sh"):
        check("no writing to " + name, "has to end in" in s.tool("slice", models=[model], output=name, overwrite=True)[1])
    for a in ({"models": ["/etc/passwd"]}, {"models": ["/dev/zero"]}):
        check("no reading of " + a["models"][0], "has to end in" in s.tool("model_info", **a)[1])
    check("nor as a profile", "has to end in" in s.tool("slice", models=[model], output="b.gcode", profiles=["/etc/passwd"])[1])
    check("nor as G-code", "has to end in" in s.tool("check_gcode", file="/etc/passwd")[1])
    bad = [("a missing model", dict(models=["none.stl"], output="b.gcode"), "can't read"),
           ("no output", dict(models=[model]), "output is missing"),
           ("an unknown setting", dict(models=[model], output="b.gcode", settings={"layer_hight": 1}), "no setting called"),
           ("a value out of range", dict(models=[model], output="b.gcode", settings={"layer_height": 99}), ""),
           ("an unknown argument", dict(models=[model], output="b.gcode", colour="red"), "no argument called colour"),
           ("half a copy", dict(models=[model], output="b.gcode", copies=1.5), "whole number"),
           ("a scale of zero", dict(models=[model], output="b.gcode", scale=0), "scale"),
           ("a model too large", dict(models=[model], output="b.gcode", scale=100), ""),
           ("a folder that isn't there", dict(models=[model], output="no/b.gcode"), "folder"),
           ("a placeholder that can't be filled", dict(models=[model], output="b.gcode", settings={"machine_start_gcode": "M109 S{mystery}"}), "mystery")]
    for what, args, part in bad:
        r, why = s.tool("slice", **args)
        check("refuses " + what, r is None and why and part in why, r or why)
    check("and wrote nothing", not os.path.exists(os.path.join(d, "b.gcode")))

    os.symlink("/dev/zero", os.path.join(d, "zero.gcode"))
    os.mkfifo(os.path.join(d, "pipe.stl"))
    check("a device behind a link is refused", "not a file" in s.tool("check_gcode", file="zero.gcode")[1])
    check("a pipe is refused", "not a file" in s.tool("model_info", models=["pipe.stl"])[1])
    check("a preset that is no text is refused", "preset" in s.tool("slice", models=[model], output="d.gcode", preset=5)[1])
    check("a bed without size is refused", "above 0" in s.tool("check_gcode", file="a.gcode", bed=[250, 0, 250])[1])
    check("copies that don't fit are refused", "do not fit" in s.tool("slice", models=[model], output="d.gcode", copies=200)[1])
    v = [{"settings": {"layer_height": h}} for h in (0.12, 0.2, 0.28)] + [{"name": "wrong", "settings": {"nope": 1}}, {"name": "same", "settings": {}}]
    r_cmp, why = s.tool("compare_settings", models=[model], variants=v)
    rows = r_cmp["variants"] if r_cmp else []
    check("compare_settings: thinner layers take longer", rows and rows[0]["print_seconds"] > rows[1]["print_seconds"] > rows[2]["print_seconds"], why or rows)
    check("a wrong variant spoils only itself", rows and "error" in rows[3] and rows[4]["print_seconds"] == rows[1]["print_seconds"], rows)
    r2, _ = s.tool("slice", models=[model], output="c.gcode", settings={"layer_height": 0.12})
    check("comparing and slicing agree", rows and r2["print_seconds"] == rows[0]["print_seconds"] and r2["filament_g"] == rows[0]["filament_g"], (r2, rows[:1]))
    check("too many variants are refused", "1 to 100" in s.tool("compare_settings", models=[model], variants=v * 30)[1])

    r, why = s.tool("check_gcode", file="c.gcode", bed=[250, 250, 250])
    check("check_gcode passes a good file", r and r["ok"] and r["layers"] == r2["layers"] and abs(r["filament_m"] - r2["filament_m"]) < 0.05, why or (r, r2))
    r, _ = s.tool("check_gcode", file="c.gcode", bed=[60, 60, 250])
    check("and sees lines off a small bed", r and not r["ok"] and "off a bed" in r["problems"][0], r)
    for what, g, part in (("cold", "G28\nG1 X5 Y5 Z0.2 E1\n", "heat up"), ("empty", "G28\n", "Nothing is printed"),
                          ("unfilled", "M109 S[temp]\nM109 S200\nG1 X5 Y5 Z.2 E1\n", "placeholder"), ("hot", "M109 S400\nG1 X5 Y5 Z.2 E1\n", "too hot")):
        pathlib.Path(d, what + ".gcode").write_text(g)
        r, why = s.tool("check_gcode", file=what + ".gcode")
        check("check_gcode sees: " + what, r and not r["ok"] and any(part in p for p in r["problems"]), why or r)
    pathlib.Path(d, "macro.gcode").write_text("PRINT_START EXTRUDER=220\nM83\nG1 X5 Y5 Z.2 E1\n")
    r, _ = s.tool("check_gcode", file="macro.gcode")
    check("a macro that may heat is a note, no mistake", r and r["ok"] and r["notes"], r)

    # Richer structured outputs on slice and compare_settings, plus ignored_settings.
    def check_rich_stats(label, obj, parent=None):
        holder = obj if parent is None else parent
        ok_cost = isinstance(obj.get("cost"), (int, float)) and obj["cost"] > 0
        g_tools = obj.get("filament_g_by_tool")
        mm_tools = obj.get("filament_mm_by_tool")
        by_role = obj.get("by_role")
        ok_g = isinstance(g_tools, list) and len(g_tools) > 0 and all(isinstance(x, (int, float)) for x in g_tools) and abs(sum(g_tools) - obj["filament_g"]) < 0.05
        ok_mm = isinstance(mm_tools, list) and len(mm_tools) > 0 and all(isinstance(x, (int, float)) for x in mm_tools) and abs(sum(mm_tools) - obj["filament_m"] * 1000.0) < 20.0
        ok_role = isinstance(by_role, dict) and len(by_role) > 0 and "Outer wall" in by_role and all(isinstance(val, (int, float)) and val >= 0 for val in by_role.values()) and by_role["Outer wall"] > 0
        ok_ign = isinstance(holder.get("ignored_settings"), list)
        check(label + " has cost, filament by tool, by_role and ignored_settings", ok_cost and ok_g and ok_mm and ok_role and ok_ign, (obj, holder))

    check_rich_stats("slice", r2)
    check_rich_stats("compare_settings row", rows[0], parent=r_cmp)

    prof_path = os.path.join(d, "prof.json")
    pathlib.Path(prof_path).write_text(json.dumps({
        "layer_height": "0.16",
        "custom_unknown_a": "1",
        "custom_unknown_b": "2",
    }))
    r_prof, why = s.tool("slice", models=[model], profiles=[prof_path], output="prof.gcode")
    check("slice reports ignored_settings from profile", r_prof and r_prof["ignored_settings"] == ["custom_unknown_a", "custom_unknown_b"], why or r_prof)
    check("profile supported key took effect", r_prof and "HEIGHT:0.16" in pathlib.Path(d, "prof.gcode").read_text(), r_prof)
    r_cmp_prof, why = s.tool("compare_settings", models=[model], profiles=[prof_path], variants=[{"name": "base", "settings": {}}])
    check("compare_settings reports ignored_settings from profile", r_cmp_prof and r_cmp_prof["ignored_settings"] == ["custom_unknown_a", "custom_unknown_b"], why or r_cmp_prof)

    # Variants, materials, presets, and precedence: preset -> variant -> material -> profiles -> settings.
    for var_name in ("0.12 Fine", "0.28 Draft"):
        rv, why = s.tool("slice", models=[model], preset="Generic Klipper 250", variant=var_name, output=f"var_{var_name[:4]}.gcode")
        check(f"slice accepts variant {var_name}", rv and rv["layers"] > 0, why or rv)
        rc, why = s.tool("compare_settings", models=[model], preset="Generic Klipper 250", variant=var_name, variants=[{"settings": {}}])
        check(f"compare_settings accepts variant {var_name}", rc and rc["variants"][0]["layers"] == rv["layers"], why or rc)
    for mat_name, want_temp in (("PETG", "M109 S245"), ("TPU", "M109 S230")):
        out_name = f"mat_{mat_name.lower()}.gcode"
        rm, why = s.tool("slice", models=[model], preset="Generic Klipper 250", material=mat_name, output=out_name)
        check(f"slice accepts material {mat_name}", rm and want_temp in pathlib.Path(d, out_name).read_text(), why or rm)
        rc, why = s.tool("compare_settings", models=[model], preset="Generic Klipper 250", material=mat_name, variants=[{"settings": {}}])
        check(f"compare_settings accepts material {mat_name}", rc and rc["variants"][0]["print_seconds"] == rm["print_seconds"], why or rc)

    r_prec, why = s.tool(
        "slice",
        models=[model],
        preset="Generic Klipper 250",
        variant="0.28 Draft",
        material="PETG",
        profiles=[prof_path],
        settings={"layer_height": 0.2},
        output="prec.gcode",
    )
    prec_text = pathlib.Path(d, "prec.gcode").read_text() if r_prec else ""
    check("precedence: settings overrides profile overrides variant while material persists", r_prec and "HEIGHT:0.2" in prec_text and "M109 S245" in prec_text and r_prec["ignored_settings"] == ["custom_unknown_a", "custom_unknown_b"], why or (r_prec, prec_text[:400]))
    _, why_var = s.tool("slice", models=[model], variant="Bogus Variant", output="bad_var.gcode")
    check("unknown variant fails listing valid names", all(n in why_var for n in ("0.12 Fine", "0.20 Standard", "0.28 Draft")), why_var)
    _, why_mat = s.tool("slice", models=[model], material="Unobtanium", output="bad_mat.gcode")
    check("unknown material fails listing valid names", all(n in why_mat for n in ("PLA", "PETG", "ABS", "ASA", "TPU")), why_mat)

    # ~/ path expansion + security guard with a fake HOME.
    fake_home = tempfile.mkdtemp()
    shutil.copyfile(model, os.path.join(fake_home, "cube.stl"))
    shutil.copyfile(prof_path, os.path.join(fake_home, "prof.json"))
    sh = Server(d, env={**os.environ, "HOME": fake_home})
    try:
        rh, why = sh.tool("model_info", models=["~/cube.stl"])
        check("~/ expands in model_info", rh and rh["objects"][0]["triangles"] > 0, why or rh)
        rh, why = sh.tool("slice", models=["~/cube.stl"], profiles=["~/prof.json"], output="~/out.gcode")
        check("~/ expands in slice", rh and os.path.samefile(rh["file"], os.path.join(fake_home, "out.gcode")) and rh["ignored_settings"] == ["custom_unknown_a", "custom_unknown_b"], why or rh)
        rh, why = sh.tool("check_gcode", file="~/out.gcode")
        check("~/ expands in check_gcode", rh and rh["ok"], why or rh)
        rh, why = sh.tool("calibrate", kind="flow", output="~/cal.gcode")
        check("~/ expands in calibrate", rh and os.path.samefile(rh["file"], os.path.join(fake_home, "cal.gcode")), why or rh)
        rh, why = sh.tool("convert_model", models=["~/cube.stl"], output="~/conv.3mf")
        check("~/ expands in convert_model", rh and os.path.samefile(rh["file"], os.path.join(fake_home, "conv.3mf")), why or rh)
        _, why = sh.tool("slice", models=[model], output="~/.zshrc", overwrite=True)
        check("~/.zshrc still rejected before ~/ expansion", "has to end in" in why, why)
        sh.p.stdin.close()
        check("fake-HOME mcp server exits cleanly", sh.p.wait(5) == 0 and sh.p.stderr.read() == b"")
    finally:
        if sh.p.poll() is None:
            sh.p.kill()
        shutil.rmtree(fake_home, ignore_errors=True)

    # MCP calibrate tool.
    r_cal, why = s.tool("calibrate", kind="temperature", **{"from": 220, "to": 200, "step": 10}, material="PLA", output="temp.gcode")
    cal_path = os.path.join(d, "temp.gcode")
    cal_text = pathlib.Path(cal_path).read_text() if r_cal and os.path.exists(cal_path) else ""
    check("calibrate temperature writes file and structured fields", r_cal and os.path.samefile(r_cal["file"], cal_path) and r_cal["kind"] == "temperature" and r_cal["from"] == 220 and r_cal["to"] == 200 and r_cal["step"] == 10 and r_cal["cost"] > 0 and isinstance(r_cal["by_role"], dict) and r_cal["by_role"] and r_cal["layers"] > 0 and isinstance(r_cal["warnings"], list) and isinstance(r_cal["ignored_settings"], list), why or r_cal)
    check("calibrate temperature sets expected M104 temperatures", "M104 S220" in cal_text and "M104 S200" in cal_text, cal_text[:400])
    r_cal_chk, why = s.tool("check_gcode", file="temp.gcode")
    check("calibrate temperature passes check_gcode", r_cal_chk and r_cal_chk["ok"], why or r_cal_chk)
    _, why = s.tool("calibrate", kind="flow", output="temp.gcode")
    check("calibrate refuses overwrite unless asked", "exists already" in why, why)
    r_cal_ow, why = s.tool("calibrate", kind="flow", output="temp.gcode", overwrite=True)
    check("calibrate allows overwrite when requested", r_cal_ow and r_cal_ow["kind"] == "flow", why or r_cal_ow)
    _, why = s.tool("calibrate", kind="nonexistent", output="bad_cal.gcode")
    check("calibrate refuses unknown kind", "no test print called" in why, why)
    _, why = s.tool("calibrate", kind="flow", output="bad_cal.txt")
    check("calibrate refuses bad extension", "has to end in" in why, why)

    # MCP convert_model tool.
    r_cv, why = s.tool("convert_model", models=[model], scale=0.5, rotate=[0, 0, 45], copies=2, output="plate.3mf")
    check("convert_model writes scaled rotated 2-copy 3mf", r_cv and r_cv["objects"] == 2 and r_cv["triangles"] == model_tris * 2 and r_cv["bytes"] > 0 and r_cv["open_edges_before"] == 0 and r_cv["open_edges_after"] == 0, why or r_cv)
    r_cv_info, why = s.tool("model_info", models=["plate.3mf"])
    check("model_info reads 2 objects from converted 3mf", r_cv_info and len(r_cv_info["objects"]) == 2, why or r_cv_info)
    r_cv_stl, why = s.tool("convert_model", models=[model], copies=2, output="plate.stl")
    r_stl_info, why2 = s.tool("model_info", models=["plate.stl"])
    check("convert_model writes 1 joined mesh to stl", r_cv_stl and r_cv_stl["triangles"] == model_tris * 2 and r_stl_info and len(r_stl_info["objects"]) == 1 and r_stl_info["objects"][0]["triangles"] == model_tris * 2, why or why2 or (r_cv_stl, r_stl_info))

    # Inverted-winding tetrahedron (negative volume, closed edges) repaired by convert_model.
    inv_tet = """solid invtet
  facet normal 0 0 -1
    outer loop
      vertex 0 0 0
      vertex 10 0 0
      vertex 0 10 0
    endloop
  endfacet
  facet normal 0 -1 0
    outer loop
      vertex 0 0 0
      vertex 0 0 10
      vertex 10 0 0
    endloop
  endfacet
  facet normal 1 1 1
    outer loop
      vertex 10 0 0
      vertex 0 0 10
      vertex 0 10 0
    endloop
  endfacet
  facet normal -1 0 0
    outer loop
      vertex 0 0 0
      vertex 0 10 0
      vertex 0 0 10
    endloop
  endfacet
endsolid invtet
"""
    inv_path = os.path.join(d, "inv_tet.stl")
    pathlib.Path(inv_path).write_text(inv_tet)
    r_rep, why = s.tool("convert_model", models=[inv_path], repair=True, output="repaired.stl")
    r_rep_info, why2 = s.tool("model_info", models=["repaired.stl"])
    check("convert_model repairs inverted-winding mesh", r_rep and len(r_rep["repaired"]) > 0 and r_rep["open_edges_after"] == 0 and r_rep_info and r_rep_info["objects"][0]["closed"] and r_rep_info["objects"][0]["volume_cm3"] > 0, why or why2 or (r_rep, r_rep_info))
    _, why = s.tool("convert_model", models=[model], output="plate.3mf")
    check("convert_model refuses overwrite unless asked", "exists already" in why, why)
    for bad_out in ("plate.obj", "plate.txt"):
        _, why = s.tool("convert_model", models=[model], output=bad_out)
        check(f"convert_model refuses bad extension {bad_out}", "has to end in" in why, why)
    r_no_arr, why = s.tool("convert_model", models=[model], arrange=False, output="noarr.3mf")
    check("convert_model accepts arrange=False", r_no_arr and r_no_arr["objects"] == 1 and r_no_arr["bytes"] > 0, why or r_no_arr)

    # Upgraded check_gcode safety checks.
    safety_cases = [
        ("missing_feed", "M109 S200\nM83\nG1 X10 Y10 Z0.2 E1\n", "feed rate", False),
        ("zero_feed", "M109 S200\nM83\nG1 X10 Y10 Z0.2 F0 E1\n", "feed rate", False),
        ("retracted_extrude", "M109 S200\nM82\nG92 E0\nG1 Z0.2 F3000\nG1 X10 Y10 F1200\nG1 E-0.8 F2400\nG1 X20 Y10 E-0.4 F1200\n", "retracted", False),
        ("high_flow", "M109 S200\nM82\nG92 E0\nG1 Z0.2 F3000\nG1 X5 Y0 F6000 E1\n", "volumetric flow", True),
    ]
    for name, g, part, check_flow in safety_cases:
        pathlib.Path(d, name + ".gcode").write_text(g)
        rg, why = s.tool("check_gcode", file=name + ".gcode")
        ok = bool(rg and not rg["ok"] and any(part in p for p in rg["problems"]))
        if check_flow:
            ok = ok and rg["max_flow_mm3s"] > 40.0
        check("check_gcode safety: " + name, ok, why or rg)

    # Cross-request MCP session cache + stale-file invalidation.
    cached_stl = os.path.join(d, "cached.stl")
    shutil.copyfile(model, cached_stl)
    rc1, why1 = s.tool("slice", models=[cached_stl], output="cache1.gcode", settings={"sparse_infill_density": "10%", "outer_wall_speed": 60})
    rc2, why2 = s.tool("slice", models=[cached_stl], output="cache2.gcode", settings={"sparse_infill_density": "40%", "outer_wall_speed": 150})
    check("cached slice reuses model with different settings", rc1 and rc2 and rc1["layers"] == rc2["layers"] and rc1["print_seconds"] != rc2["print_seconds"], (why1, why2, rc1, rc2))
    r_shrink, why_shrink = s.tool("convert_model", models=[cached_stl], scale=0.5, overwrite=True, output=cached_stl)
    rc3, why3 = s.tool("slice", models=[cached_stl], output="cache3.gcode", settings={"sparse_infill_density": "10%", "outer_wall_speed": 60})
    check("overwriting cached model invalidates cache", r_shrink and rc3 and rc3["layers"] <= rc1["layers"] * 0.6 and rc3["layers"] < rc1["layers"], (why_shrink, why3, rc1, rc3))

    # CLI --json, --variant, --material end-to-end checks.
    def cli(*args):
        return subprocess.run([mako, *args], cwd=d, capture_output=True, text=True)

    p = cli("slice", model, "-o", "cli_out.gcode", "--preset", "Generic Klipper 250", "--variant", "0.28 Draft", "--material", "PETG", "-p", prof_path, "--json")
    cs = json.loads(p.stdout) if p.returncode == 0 else None
    need_slice = ("file", "bytes", "layers", "seconds", "filament_mm", "filament_g", "ms", "cost", "filament_g_by_tool", "filament_mm_by_tool", "by_role", "warnings", "ignored_settings")
    check("cli slice --json with preset/variant/material/profile", p.returncode == 0 and all(k in cs for k in need_slice) and cs["ignored_settings"] == ["custom_unknown_a", "custom_unknown_b"], p.stderr or p.stdout)

    p = cli("calibrate", "--json")
    ck = json.loads(p.stdout) if p.returncode == 0 else None
    check("cli calibrate --json lists kinds", p.returncode == 0 and isinstance(ck, dict) and ck.get("kinds") and "name" in ck["kinds"][0], p.stderr or p.stdout)

    p = cli("calibrate", "flow", "-o", "cli_cal.gcode", "--material", "PETG", "--json")
    cc = json.loads(p.stdout) if p.returncode == 0 else None
    check("cli calibrate flow --json", p.returncode == 0 and all(k in cc for k in ("cost", "by_role", "warnings", "ignored_settings")), p.stderr or p.stdout)

    p = cli("info", "--json", model)
    ci = json.loads(p.stdout) if p.returncode == 0 else None
    obj0 = ci["objects"][0] if ci and ci.get("objects") else {}
    check("cli info --json", p.returncode == 0 and all(k in obj0 for k in ("size_mm", "volume_cm3", "triangles", "closed")), p.stderr or p.stdout)

    p = cli("check", "--json", "--bed", "250,250,250", "cli_out.gcode")
    cg = json.loads(p.stdout) if p.stdout.strip() else None
    check("cli check --json passes good gcode", p.returncode == 0 and cg and cg["ok"] is True and isinstance(cg["files"], list) and len(cg["files"]) == 1, p.stderr or p.stdout)

    p = cli("check", "--json", "cold.gcode")
    cb = json.loads(p.stdout) if p.stdout.strip() else None
    check("cli check --json exits 1 on bad gcode", p.returncode == 1 and cb and cb["ok"] is False, p.stderr or p.stdout)

    p = cli("settings", "--json")
    cst = json.loads(p.stdout) if p.returncode == 0 else None
    check("cli settings --json lists metadata and settings", p.returncode == 0 and all(k in cst for k in ("categories", "printers", "variants", "materials", "settings", "total")), p.stderr or p.stdout)

    p = cli("settings", "--json", "layer_height")
    csl = json.loads(p.stdout) if p.returncode == 0 else None
    check("cli settings --json filters by query", p.returncode == 0 and csl and any(x["key"] == "layer_height" for x in csl["settings"]), p.stderr or p.stdout)

    p = cli("convert", model, "--copies", "2", "-o", "cli_out.3mf", "--json")
    ccv = json.loads(p.stdout) if p.returncode == 0 else None
    check("cli convert --json", p.returncode == 0 and ccv and ccv["objects"] == 2 and all(k in ccv for k in ("file", "objects", "triangles", "bytes")), p.stderr or p.stdout)

    # Milestone 2: analyze_printability MCP tool.
    r_sl_for_an, why_sl = s.tool("slice", models=[model], output="for_analyze.gcode")
    r_an, why_an = s.tool("analyze_printability", models=[model])
    an_obj0 = r_an["objects"][0] if r_an and r_an.get("objects") else {}
    check(
        "analyze_printability reports printability metrics on model",
        r_sl_for_an
        and r_an
        and r_an["fits_bed"] is True
        and r_an["layers"] > 0
        and r_an["bed_contact_area_mm2"] > 0
        and r_an["height_mm"] > 0
        and r_an["min_footprint_span_mm"] > 0
        and r_an["stability_ratio"] > 0
        and len(r_an["objects"]) >= 1
        and an_obj0.get("triangles", 0) > 0
        and an_obj0.get("volume_cm3", 0) > 0
        and len(an_obj0.get("size_mm", [])) == 3
        and isinstance(r_an.get("recommendations"), list),
        why_sl or why_an or r_an,
    )
    check(
        "analyze_printability reuses cut, walls, and surfaces from prior slice",
        r_an and all(stage in r_an.get("reused", []) for stage in ("cut", "walls", "surfaces")),
        r_an,
    )

    floating_stl = os.path.join(d, "floating_t.stl")
    write_boxes_stl(floating_stl, [(0, 0, 0, 10, 10, 5), (0, 0, 10, 10, 10, 15)])
    r_fl, why_fl = s.tool("analyze_printability", models=[floating_stl])
    check(
        "analyze_printability detects floating islands, overhangs, and suggests supports",
        r_fl
        and r_fl["floating_island_count"] > 0
        and r_fl["overhang_area_mm2"] > 0
        and r_fl["steepest_overhang_deg"] >= 89.0
        and r_fl["supports_recommended"] is True
        and any(rec.get("suggested_settings", {}).get("enable_support") is True for rec in r_fl.get("recommendations", [])),
        why_fl or r_fl,
    )

    r_big, why_big = s.tool("analyze_printability", models=[model], scale=100)
    check(
        "analyze_printability does not error on oversized model and reports bed_fit error",
        r_big
        and r_big["fits_bed"] is False
        and bool(r_big.get("fit_reason"))
        and any(rec.get("issue") == "bed_fit" and rec.get("severity") == "error" for rec in r_big.get("recommendations", [])),
        why_big or r_big,
    )

    # Milestone 2: find_orientation MCP tool.
    r_or, why_or = s.tool("find_orientation", models=[model], top_n=3)
    or_rows = r_or.get("orientations", []) if r_or else []
    check(
        "find_orientation evaluates and ranks top 3 orientations with slicing",
        r_or
        and r_or.get("goal") == "balanced"
        and len(or_rows) == 3
        and [o["rank"] for o in or_rows] == [1, 2, 3]
        and all(
            len(o["rotate"]) == 3
            and "fits_bed" in o
            and isinstance(o["score"], (int, float))
            and (not o["fits_bed"] or (o["sliced"] is True and o["print_seconds"] > 0 and bool(o.get("print_time")) and o["filament_g"] > 0 and o["layers"] > 0))
            for o in or_rows
        ),
        why_or or r_or,
    )

    r_or_ns, why_ns = s.tool("find_orientation", models=[model], evaluate_slice=False, goal="min_height")
    ns_rows = r_or_ns.get("orientations", []) if r_or_ns else []
    check(
        "find_orientation with evaluate_slice=False omits slice fields",
        r_or_ns
        and r_or_ns.get("goal") == "min_height"
        and len(ns_rows) > 0
        and all(o["sliced"] is False and "print_seconds" not in o for o in ns_rows),
        why_ns or r_or_ns,
    )

    r_or_cust, why_cust = s.tool("find_orientation", models=[model], candidates=[[0, 0, 0], [90, 0, 0]], evaluate_slice=False)
    cust_rows = r_or_cust.get("orientations", []) if r_or_cust else []
    check(
        "find_orientation evaluates exact custom candidates",
        r_or_cust
        and len(cust_rows) == 2
        and sorted(o["rotate"] for o in cust_rows) == [[0, 0, 0], [90, 0, 0]],
        why_cust or r_or_cust,
    )

    tall_stl = os.path.join(d, "tall_skinny.stl")
    write_boxes_stl(tall_stl, [(0, 0, 0, 10, 10, 50)])
    r_tall, why_tall = s.tool("find_orientation", models=[tall_stl], goal="min_height", evaluate_slice=False)
    tall_rows = r_tall.get("orientations", []) if r_tall else []
    check(
        "find_orientation min_height lays tall skinny model flat",
        r_tall and len(tall_rows) >= 1 and tall_rows[0]["rank"] == 1 and tall_rows[0]["height_mm"] <= 10.5,
        why_tall or r_tall,
    )

    orient_bad = [
        ("unknown goal", dict(models=[model], goal="impossible"), "goal"),
        ("top_n=0", dict(models=[model], top_n=0), "top_n"),
        ("top_n=13", dict(models=[model], top_n=13), "top_n"),
        ("non-3-tuple candidate", dict(models=[model], candidates=[[0, 0]]), "three numbers"),
        ("unknown arg rotate", dict(models=[model], rotate=[0, 0, 0]), "no argument called rotate"),
    ]
    for what, args, part in orient_bad:
        ro, why_o = s.tool("find_orientation", **args)
        check("find_orientation refuses " + what, ro is None and part in why_o, ro or why_o)

    # Milestone 2: render_preview MCP tool (inline PNG + disk PNG/SVG + validation).
    r_pre_sl, why_pre_sl = s.tool("slice", models=[model], output="for_preview.gcode")
    res_iso = s.tool_raw("render_preview", models=[model])
    sc_iso = res_iso.get("structuredContent") if not res_iso.get("isError") else None
    content_iso = res_iso.get("content", [])
    b64_ok, png_msg = (False, "missing image block")
    if len(content_iso) == 2 and content_iso[1].get("type") == "image":
        raw_png = base64.b64decode(content_iso[1]["data"], validate=True)
        b64_ok, png_msg = validate_png(raw_png, exp_w=640, exp_h=480)
    check(
        "render_preview returns valid inline PNG image block and text block",
        r_pre_sl
        and not res_iso.get("isError")
        and len(content_iso) == 2
        and content_iso[0].get("type") == "text"
        and json.loads(content_iso[0]["text"]) == sc_iso
        and content_iso[1].get("type") == "image"
        and content_iso[1].get("mimeType") == "image/png"
        and b64_ok,
        png_msg if not b64_ok else (why_pre_sl or res_iso),
    )
    legend = sc_iso.get("legend") if sc_iso else None
    check(
        "render_preview structuredContent has view, size, segments, legend, and reused stages",
        sc_iso
        and sc_iso.get("view") == "isometric"
        and sc_iso.get("width") == 640
        and sc_iso.get("height") == 480
        and sc_iso.get("segments_drawn", 0) > 0
        and sc_iso.get("total_layers", 0) > 0
        and isinstance(legend, dict)
        and len(legend) > 0
        and all(
            isinstance(role, str)
            and isinstance(info.get("color"), str)
            and info["color"].startswith("#")
            and len(info["color"]) == 7
            and isinstance(info.get("segments"), int)
            and info["segments"] > 0
            for role, info in legend.items()
        )
        and all(stage in sc_iso.get("reused", []) for stage in ("cut", "walls", "surfaces", "infill")),
        sc_iso,
    )

    for view_name in ("layer", "top", "front", "side"):
        res_v = s.tool_raw("render_preview", models=[model], view=view_name)
        sc_v = res_v.get("structuredContent") if not res_v.get("isError") else None
        v_png_ok, v_png_msg = (False, "missing image")
        if not res_v.get("isError") and len(res_v.get("content", [])) == 2:
            v_png_ok, v_png_msg = validate_png(base64.b64decode(res_v["content"][1]["data"], validate=True), exp_w=640, exp_h=480)
        check(
            f"render_preview view={view_name} renders valid PNG",
            sc_v and sc_v.get("view") == view_name and sc_v.get("segments_drawn", 0) > 0 and v_png_ok,
            v_png_msg if not v_png_ok else res_v,
        )

    r_cut, why_cut = s.tool("render_preview", models=[model], layer_from=0, layer_to=0)
    check(
        "render_preview layer_from/layer_to cutaway draws fewer segments than full isometric",
        r_cut
        and sc_iso
        and r_cut["layer_from"] == 0
        and r_cut["layer_to"] == 0
        and 0 < r_cut["segments_drawn"] < sc_iso["segments_drawn"],
        why_cut or (r_cut, sc_iso),
    )

    res_disk_png = s.tool_raw("render_preview", models=[model], output="out.png")
    out_png_path = os.path.join(d, "out.png")
    disk_png_ok, disk_png_msg = (False, "missing out.png")
    if os.path.exists(out_png_path):
        disk_png_ok, disk_png_msg = validate_png(pathlib.Path(out_png_path).read_bytes(), exp_w=640, exp_h=480)
    check(
        "render_preview output=out.png writes valid PNG and omits inline image by default",
        not res_disk_png.get("isError")
        and len(res_disk_png.get("content", [])) == 1
        and res_disk_png["content"][0].get("type") == "text"
        and os.path.samefile(res_disk_png["structuredContent"]["file"], out_png_path)
        and disk_png_ok,
        disk_png_msg if not disk_png_ok else res_disk_png,
    )

    res_disk_svg = s.tool_raw("render_preview", models=[model], output="out.svg")
    out_svg_path = os.path.join(d, "out.svg")
    svg_text = pathlib.Path(out_svg_path).read_text() if os.path.exists(out_svg_path) else ""
    check(
        "render_preview output=out.svg writes valid SVG",
        not res_disk_svg.get("isError")
        and len(res_disk_svg.get("content", [])) == 1
        and "<svg" in svg_text
        and "</svg>" in svg_text,
        res_disk_svg,
    )

    _, why_pre_ow = s.tool("render_preview", models=[model], output="out.png")
    check("render_preview refuses overwrite unless asked", "exists already" in why_pre_ow, why_pre_ow)
    r_pre_ow, why_pre_ow2 = s.tool("render_preview", models=[model], output="out.png", overwrite=True)
    check("render_preview allows overwrite=True", r_pre_ow and os.path.samefile(r_pre_ow["file"], out_png_path), why_pre_ow2 or r_pre_ow)

    preview_bad = [
        ("~/.zshrc", dict(models=[model], output="~/.zshrc", overwrite=True), "has to end in"),
        ("width=1200 with return_image=True", dict(models=[model], width=1200, return_image=True), "1024"),
        ("width=64", dict(models=[model], width=64), "128 to 1600"),
        ("view=invalid", dict(models=[model], view="invalid"), "preview view"),
        ("both layer_to and layer_max", dict(models=[model], layer_to=1, layer_max=1), "not both"),
    ]
    for what, args, part in preview_bad:
        rp, why_p = s.tool("render_preview", **args)
        check("render_preview refuses " + what, rp is None and part in why_p, rp or why_p)

    # Milestone 2: CLI --json smoke tests for analyze, orient, preview.
    p = cli("analyze", model, "--json")
    ca_lines = p.stdout.strip().splitlines() if p.returncode == 0 else []
    ca = json.loads(ca_lines[0]) if len(ca_lines) == 1 else None
    check(
        "cli analyze --json",
        p.returncode == 0 and len(ca_lines) == 1 and ca and ca["fits_bed"] is True and ca["layers"] > 0 and isinstance(ca["recommendations"], list),
        p.stderr or p.stdout,
    )

    p = cli("orient", model, "--no-slice", "--json")
    co_lines = p.stdout.strip().splitlines() if p.returncode == 0 else []
    co = json.loads(co_lines[0]) if len(co_lines) == 1 else None
    check(
        "cli orient --no-slice --json",
        p.returncode == 0 and len(co_lines) == 1 and co and co["goal"] == "balanced" and len(co["orientations"]) > 0 and co["orientations"][0]["sliced"] is False,
        p.stderr or p.stdout,
    )

    p = cli("preview", model, "-o", "cli_preview.png", "--view", "layer", "--json")
    cp_lines = p.stdout.strip().splitlines() if p.returncode == 0 else []
    cp = json.loads(cp_lines[0]) if len(cp_lines) == 1 else None
    cli_png_path = os.path.join(d, "cli_preview.png")
    cli_png_ok, cli_png_msg = (False, "missing cli_preview.png")
    if os.path.exists(cli_png_path):
        cli_png_ok, cli_png_msg = validate_png(pathlib.Path(cli_png_path).read_bytes(), exp_w=640, exp_h=480)
    check(
        "cli preview --view layer --json",
        p.returncode == 0 and len(cp_lines) == 1 and cp and cp["view"] == "layer" and cp["segments_drawn"] > 0 and cli_png_ok,
        cli_png_msg if not cli_png_ok else (p.stderr or p.stdout),
    )

    s.p.stdin.close()
    check("it ends when the input closes, with nothing on stderr", s.p.wait(5) == 0 and s.p.stderr.read() == b"")
    print("all passed" if not failed else "%d failed" % failed)
    return failed > 0


sys.exit(main())
