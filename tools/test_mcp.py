"""Tests `makoslicer mcp` from the outside: python3 tools/test_mcp.py ./makoslicer MODEL.stl"""
import base64, binascii, http.client, json, os, pathlib, re, select, shutil, struct, subprocess, sys, tempfile, zlib

mako, model = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
failed = 0
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


def check(what, ok, got=""):
    global failed
    failed += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  got: %s" % str(got)[:400]))


class Server:
    def __init__(self, cwd, env=None, args=None):
        self.p = subprocess.Popen([mako, "mcp", *(args or [])], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, env=env)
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

    def ask_with_progress(self, method, params=None, meta=None):
        self.n += 1
        m = {"jsonrpc": "2.0", "id": self.n, "method": method, "params": dict(params or {})}
        if meta:
            m["params"]["_meta"] = meta
        self.raw(json.dumps(m).encode() + b"\n")
        notes = []
        while True:
            msg = self.line()
            if msg.get("method") == "notifications/progress" and "id" not in msg:
                notes.append(msg)
                continue
            assert msg["id"] == self.n, (msg, notes)
            return msg, notes

    def tool_raw(self, name, /, **args):
        r = self.ask("tools/call", {"name": name, "arguments": args})["result"]
        if not r.get("isError"):
            assert json.loads(r["content"][0]["text"]) == r["structuredContent"]
        return r

    def tool(self, name, /, **args):
        r = self.tool_raw(name, **args)
        if r.get("isError"):
            return None, r["content"][0]["text"]
        return r["structuredContent"], ""

    def close(self):
        try:
            if self.p.stdin and not self.p.stdin.closed:
                self.p.stdin.close()
        except OSError:
            pass
        if self.p.poll() is None:
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait(5)
        err = b""
        if self.p.stderr:
            try:
                err = self.p.stderr.read()
            except OSError:
                pass
        return self.p.returncode, err


class HttpServer:
    def __init__(self, cwd, addr, args=None, env=None):
        self.p = subprocess.Popen(
            [mako, "mcp", "--http", addr, *(args or [])],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env=env,
        )
        self.port = None
        self.startup_line = ""
        try:
            ready, _, _ = select.select([self.p.stdout], [], [], 5.0)
            if not ready:
                raise RuntimeError("HTTP server did not print startup banner within 5s")
            raw_line = self.p.stdout.readline().decode("utf-8", errors="replace")
            self.startup_line = raw_line.strip()
            m = re.search(r"http://[^:\s]+:(\d+)/mcp\b", self.startup_line)
            if not m:
                err = self.p.stderr.read().decode("utf-8", errors="replace") if self.p.stderr else ""
                raise RuntimeError(f"Could not parse HTTP port from {self.startup_line!r}; stderr={err!r}")
            self.port = int(m.group(1))
        except Exception:
            self.close()
            raise

    def req(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            hdrs = dict(headers or {})
            if body is not None and not isinstance(body, (bytes, bytearray)):
                body = body.encode("utf-8")
            conn.request(method, path, body=body, headers=hdrs)
            resp = conn.getresponse()
            data = resp.read()
            resp_hdrs = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, resp_hdrs, data
        finally:
            conn.close()

    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait(5)
        for pipe in (self.p.stdout, self.p.stderr):
            if pipe:
                try:
                    pipe.close()
                except OSError:
                    pass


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


def extract_gcode_thumbnail(text):
    """Parse `; thumbnail begin WxH LEN` ... `; thumbnail end` at the top of G-code."""
    lines = text.splitlines()
    if not lines:
        return None, "empty G-code"
    m = re.match(r"^; thumbnail begin (\d+)x(\d+) (\d+)$", lines[0])
    if not m:
        return None, f"missing thumbnail header on line 0: {lines[0]!r}"
    width, height, expected_len = int(m.group(1)), int(m.group(2)), int(m.group(3))
    chunks = []
    ended = False
    for line in lines[1:]:
        if line == "; thumbnail end":
            ended = True
            break
        if not line.startswith("; "):
            return None, f"thumbnail payload line missing '; ' prefix: {line[:40]!r}"
        chunk = line[2:]
        if len(chunk) > 78:
            return None, f"thumbnail base64 chunk length {len(chunk)} exceeds 78"
        chunks.append(chunk)
    if not ended:
        return None, "missing '; thumbnail end' line"
    b64 = "".join(chunks)
    if len(b64) != expected_len:
        return None, f"base64 length {len(b64)} != header length {expected_len}"
    try:
        raw = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        return None, f"base64 decode failed: {exc}"
    return (width, height, raw), ""


def main():
    d = tempfile.mkdtemp()
    s = Server(d)
    try:
        return run_tests(d, s)
    finally:
        s.close()
        shutil.rmtree(d, ignore_errors=True)


def run_tests(d, s):
    # The older way of starting, then the newer one, on one connection.
    r = s.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}})["result"]
    check(
        "initialize agrees on the client's version",
        r["protocolVersion"] == "2025-06-18" and all(k in r["capabilities"] for k in ("tools", "prompts", "resources")),
        r,
    )
    check("an unknown old version gets the newest old one", s.ask("initialize", {"protocolVersion": "1999-01-01"})["result"]["protocolVersion"] == "2025-11-25")
    s.raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    check("a notification gets no answer, ping does", s.ask("ping")["result"] == {})
    r = s.ask("server/discover", meta=META)["result"]
    check(
        "discover names the new version",
        r["supportedVersions"] == ["2026-07-28"]
        and r["resultType"] == "complete"
        and "ttlMs" in r
        and "cacheScope" in r
        and all(k in r["capabilities"] for k in ("tools", "prompts", "resources")),
        r,
    )
    e = s.ask("tools/list", meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"})["error"]
    check("a version it can't serve is refused", e["code"] == -32022 and e["data"] == {"supported": ["2026-07-28"], "requested": "1900-01-01"}, e)
    old, new = s.ask("tools/list")["result"], s.ask("tools/list", meta=META)["result"]
    check(
        "fourteen tools in order",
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
            "inspect_profile",
            "save_profile",
            "discover_profiles",
            "prepare_print",
        ],
    )
    check("new results say that they are complete", new["resultType"] == "complete" and "resultType" not in old and new["tools"] == old["tools"])
    s.raw(b"nonsense\n")
    check("nonsense is a parse error", s.line()["error"]["code"] == -32700)
    s.raw(b"[1]\n")
    check("a list is an invalid request", s.line()["error"]["code"] == -32600)
    check("an unknown method is refused", s.ask("bogus/method")["error"]["code"] == -32601)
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

    # Milestone 3A: Prompts (prompts/list, prompts/get).
    p_old = s.ask("prompts/list")["result"]
    p_new = s.ask("prompts/list", meta=META)["result"]
    expected_prompts = [
        "prepare-for-print",
        "fix-printability",
        "optimize-for-speed",
        "optimize-for-strength",
        "calibrate-filament",
    ]
    check(
        "prompts/list returns 5 prompts in deterministic order in both envelopes",
        [p["name"] for p in p_old.get("prompts", [])] == expected_prompts
        and p_new.get("prompts") == p_old.get("prompts")
        and p_new.get("resultType") == "complete"
        and "ttlMs" in p_new
        and "cacheScope" in p_new
        and "resultType" not in p_old,
        (p_old, p_new),
    )

    prompt_cases = [
        ("prepare-for-print", {"model": "part.stl", "printer": "Generic Klipper 250", "material": "PETG"}, ["part.stl", "Generic Klipper 250", "PETG"]),
        ("fix-printability", {"model": "bracket.stl", "printer": "Generic Marlin 250"}, ["bracket.stl", "Generic Marlin 250"]),
        ("optimize-for-speed", {"model": "benchy.stl", "max_minutes": "42", "printer": "Generic Klipper 250", "material": "PLA"}, ["benchy.stl", "42", "Generic Klipper 250", "PLA"]),
        ("optimize-for-strength", {"model": "hook.stl", "printer": "Generic Klipper 250", "material": "ASA"}, ["hook.stl", "Generic Klipper 250", "ASA"]),
        ("calibrate-filament", {"material": "TPU", "printer": "Generic Marlin 250"}, ["TPU", "Generic Marlin 250"]),
    ]
    for pname, pargs, needles in prompt_cases:
        pg = s.ask("prompts/get", {"name": pname, "arguments": pargs})["result"]
        msgs = pg.get("messages", [])
        msg_text = msgs[0].get("content", {}).get("text", "") if msgs else ""
        check(
            f"prompts/get succeeds for {pname}",
            isinstance(pg.get("description"), str)
            and bool(pg["description"])
            and len(msgs) == 1
            and msgs[0].get("role") == "user"
            and msgs[0].get("content", {}).get("type") == "text"
            and all(needle in msg_text for needle in needles),
            pg,
        )
    pg_meta = s.ask("prompts/get", {"name": "prepare-for-print", "arguments": {"model": "m.stl"}}, meta=META)["result"]
    check("prompts/get honors 2026-07-28 META envelope", pg_meta.get("resultType") == "complete" and "m.stl" in pg_meta["messages"][0]["content"]["text"], pg_meta)
    check("prompts/get rejects unknown prompt with -32602", s.ask("prompts/get", {"name": "unknown-prompt"})["error"]["code"] == -32602)
    check("prompts/get rejects missing model on prepare-for-print with -32602", s.ask("prompts/get", {"name": "prepare-for-print", "arguments": {}})["error"]["code"] == -32602)
    check("prompts/get rejects missing material on calibrate-filament with -32602", s.ask("prompts/get", {"name": "calibrate-filament", "arguments": {}})["error"]["code"] == -32602)

    # Milestone 3A: Resources (resources/list, resources/read).
    res_old = s.ask("resources/list")["result"]
    res_new = s.ask("resources/list", meta=META)["result"]
    expected_uris = [
        "makoslicer://presets",
        "makoslicer://variants",
        "makoslicer://materials",
        "makoslicer://settings",
    ]
    check(
        "resources/list returns 4 resources in deterministic order in both envelopes",
        [item["uri"] for item in res_old.get("resources", [])] == expected_uris
        and res_new.get("resources") == res_old.get("resources")
        and res_new.get("resultType") == "complete"
        and "ttlMs" in res_new
        and "cacheScope" in res_new
        and "resultType" not in res_old,
        (res_old, res_new),
    )

    def read_json_resource(uri):
        rr = s.ask("resources/read", {"uri": uri})["result"]
        contents = rr.get("contents", [])
        assert len(contents) == 1 and contents[0]["uri"] == uri and contents[0]["mimeType"] == "application/json", rr
        return json.loads(contents[0]["text"])

    r_presets = read_json_resource("makoslicer://presets")
    presets_list = r_presets.get("presets", [])
    check(
        "resources/read makoslicer://presets returns 3 presets with bed/flavor/limits",
        len(presets_list) == 3
        and all(
            len(p.get("bed_size_mm", [])) == 3
            and isinstance(p.get("gcode_flavor"), str)
            and isinstance(p.get("max_speed_mm_s"), dict)
            and isinstance(p.get("max_accel_mm_s2"), dict)
            for p in presets_list
        ),
        r_presets,
    )
    r_variants = read_json_resource("makoslicer://variants")
    variants_list = r_variants.get("variants", [])
    check(
        "resources/read makoslicer://variants returns 3 variants with overrides",
        [x["name"] for x in variants_list] == ["0.12 Fine", "0.20 Standard", "0.28 Draft"]
        and all(isinstance(x.get("overrides"), dict) for x in variants_list),
        r_variants,
    )
    r_materials = read_json_resource("makoslicer://materials")
    materials_list = r_materials.get("materials", [])
    check(
        "resources/read makoslicer://materials returns 5 materials with overrides",
        [x["name"] for x in materials_list] == ["PLA", "PETG", "ABS", "ASA", "TPU"]
        and all(isinstance(x.get("overrides"), dict) for x in materials_list),
        r_materials,
    )
    r_settings = read_json_resource("makoslicer://settings")
    check(
        "resources/read makoslicer://settings returns 177 settings and categories",
        isinstance(r_settings.get("categories"), list)
        and len(r_settings["categories"]) > 3
        and r_settings.get("total") == 177
        and len(r_settings.get("settings", [])) == 177,
        (r_settings.get("total"), len(r_settings.get("settings", []))),
    )
    err_res = s.ask("resources/read", {"uri": "makoslicer://does-not-exist"})["error"]
    check(
        "resources/read returns -32002 with data.uri for unknown URI",
        err_res["code"] == -32002 and err_res.get("data", {}).get("uri") == "makoslicer://does-not-exist",
        err_res,
    )

    # Milestone 3A: Progress Notifications (notifications/progress) over stdio.
    cmp_variants = [{"name": "fine", "settings": {"layer_height": 0.12}}, {"name": "std", "settings": {"layer_height": 0.2}}, {"name": "draft", "settings": {"layer_height": 0.28}}]
    resp_cmp_p, notes_cmp = s.ask_with_progress(
        "tools/call",
        {"name": "compare_settings", "arguments": {"models": [model], "variants": cmp_variants}},
        meta={"progressToken": "cmp-1"},
    )
    check(
        "compare_settings with string progressToken emits 1 monotonic progress notification per variant",
        not resp_cmp_p["result"].get("isError")
        and len(notes_cmp) == len(cmp_variants)
        and [n["params"]["progress"] for n in notes_cmp] == [1, 2, 3]
        and all(n["params"]["total"] == 3 and n["params"]["progressToken"] == "cmp-1" and bool(n["params"].get("message")) for n in notes_cmp),
        notes_cmp,
    )
    resp_or_p, notes_or = s.ask_with_progress(
        "tools/call",
        {"name": "find_orientation", "arguments": {"models": [model], "top_n": 3}},
        meta={"progressToken": 42},
    )
    or_progress = [n["params"]["progress"] for n in notes_or]
    check(
        "find_orientation with numeric progressToken emits monotonic progress notifications",
        not resp_or_p["result"].get("isError")
        and len(notes_or) >= 2
        and or_progress == list(range(1, len(notes_or) + 1))
        and all(n["params"]["progressToken"] == 42 and n["params"]["total"] == len(notes_or) and bool(n["params"].get("message")) for n in notes_or),
        notes_or,
    )
    resp_cmp_np, notes_cmp_np = s.ask_with_progress(
        "tools/call",
        {"name": "compare_settings", "arguments": {"models": [model], "variants": cmp_variants[:2]}},
    )
    resp_or_np, notes_or_np = s.ask_with_progress(
        "tools/call",
        {"name": "find_orientation", "arguments": {"models": [model], "top_n": 2}},
    )
    check(
        "compare_settings and find_orientation without progressToken emit zero notifications",
        not resp_cmp_np["result"].get("isError")
        and not resp_or_np["result"].get("isError")
        and notes_cmp_np == []
        and notes_or_np == [],
        (notes_cmp_np, notes_or_np),
    )

    # Milestone 3A: Filesystem Sandbox (--allow-dir).
    sb_root = tempfile.mkdtemp()
    try:
        allow_dir = os.path.join(sb_root, "allow")
        allow2_dir = os.path.join(sb_root, "allow2")
        outside_dir = os.path.join(sb_root, "outside")
        os.makedirs(allow_dir)
        os.makedirs(allow2_dir)
        os.makedirs(outside_dir)

        missing_allow = os.path.join(sb_root, "does_not_exist")
        p_miss = subprocess.run([mako, "mcp", "--allow-dir", missing_allow], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        check("mcp --allow-dir fails fast on non-existent path", p_miss.returncode != 0 and bool(p_miss.stderr.strip()), (p_miss.returncode, p_miss.stderr))

        file_allow = os.path.join(sb_root, "regular.txt")
        pathlib.Path(file_allow).write_text("hi")
        p_reg = subprocess.run([mako, "mcp", "--allow-dir", file_allow], stdin=subprocess.DEVNULL, capture_output=True, text=True)
        check("mcp --allow-dir fails fast on regular file", p_reg.returncode != 0 and bool(p_reg.stderr.strip()), (p_reg.returncode, p_reg.stderr))

        allow_stl = os.path.join(allow_dir, "cube.stl")
        allow2_stl = os.path.join(allow2_dir, "cube.stl")
        outside_stl = os.path.join(outside_dir, "cube.stl")
        shutil.copyfile(model, allow_stl)
        shutil.copyfile(model, allow2_stl)
        shutil.copyfile(model, outside_stl)

        outside_prof = os.path.join(outside_dir, "prof.json")
        pathlib.Path(outside_prof).write_text('{"layer_height": "0.16"}')
        outside_gc = os.path.join(outside_dir, "a.gcode")
        pathlib.Path(outside_gc).write_text("M109 S200\nM83\nG1 X5 Y5 Z0.2 F1200 E1\n")
        allow_gc = os.path.join(allow_dir, "ok.gcode")
        shutil.copyfile(outside_gc, allow_gc)

        escape_read_stl = os.path.join(allow_dir, "escape_read.stl")
        os.symlink(outside_stl, escape_read_stl)
        escape_prof = os.path.join(allow_dir, "escape_prof.json")
        os.symlink(outside_prof, escape_prof)
        escape_gc = os.path.join(allow_dir, "escape_gc.gcode")
        os.symlink(outside_gc, escape_gc)
        linkdir = os.path.join(allow_dir, "linkdir")
        os.symlink(outside_dir, linkdir)
        outside_target = os.path.join(outside_dir, "target.gcode")
        pathlib.Path(outside_target).write_text("KEEP_ME\n")
        live_link = os.path.join(allow_dir, "linkout_live.gcode")
        os.symlink(outside_target, live_link)
        outside_dangling = os.path.join(outside_dir, "dangling.gcode")
        dang_link = os.path.join(allow_dir, "linkout_dangling.gcode")
        os.symlink(outside_dangling, dang_link)

        sb = Server(allow_dir, args=["--allow-dir", allow_dir])
        try:
            r_sb_info, why_sb_info = sb.tool("model_info", models=[allow_stl])
            check("sandboxed model_info inside allow/ succeeds", r_sb_info and r_sb_info["objects"][0]["triangles"] > 0, why_sb_info or r_sb_info)
            allow_out = os.path.join(allow_dir, "inside.gcode")
            r_sb_sl, why_sb_sl = sb.tool("slice", models=[allow_stl], output=allow_out)
            check("sandboxed slice writing inside allow/ succeeds", r_sb_sl and os.path.exists(allow_out) and r_sb_sl["layers"] > 0, why_sb_sl or r_sb_sl)

            for label, bad_path in (
                ("allow2/ prefix-boundary trap", allow2_stl),
                ("outside/", outside_stl),
                ("allow/../outside/ traversal", os.path.join(allow_dir, "..", "outside", "cube.stl")),
                ("symlink escape_read.stl", escape_read_stl),
            ):
                r_bad, why_bad = sb.tool("model_info", models=[bad_path])
                check(f"sandbox refuses reading {label}", r_bad is None and "outside the allowed" in why_bad, r_bad or why_bad)

            r_ep, why_ep = sb.tool("slice", models=[allow_stl], profiles=[escape_prof], output="ep.gcode")
            check("sandbox refuses reading profile symlink", r_ep is None and "outside the allowed" in why_ep, r_ep or why_ep)

            for label, bad_gc in (("outside/a.gcode", outside_gc), ("symlink escape_gc.gcode", escape_gc)):
                r_egc, why_egc = sb.tool("check_gcode", file=bad_gc)
                check(f"sandbox refuses check_gcode on {label}", r_egc is None and "outside the allowed" in why_egc, r_egc or why_egc)

            for label, bad_out in (
                ("allow2/out.gcode prefix-boundary trap", os.path.join(allow2_dir, "out.gcode")),
                ("outside/out.gcode", os.path.join(outside_dir, "out.gcode")),
                ("allow/../outside/out.gcode traversal", os.path.join(allow_dir, "..", "outside", "out.gcode")),
                ("symlinked subdir allow/linkdir/out.gcode", os.path.join(linkdir, "out.gcode")),
            ):
                r_wo, why_wo = sb.tool("slice", models=[allow_stl], output=bad_out, overwrite=True)
                check(f"sandbox refuses writing {label}", r_wo is None and "outside the allowed" in why_wo and not os.path.exists(bad_out), r_wo or why_wo)

            for label, sym_out in (("live symlink", live_link), ("dangling symlink", dang_link)):
                for ow in (False, True):
                    r_sym, why_sym = sb.tool("slice", models=[allow_stl], output=sym_out, overwrite=ow)
                    check(
                        f"sandbox refuses writing {label} (overwrite={ow}) and leaves outside untouched",
                        r_sym is None and "symlink" in why_sym and pathlib.Path(outside_target).read_text() == "KEEP_ME\n" and not os.path.exists(outside_dangling),
                        r_sym or why_sym,
                    )

            _, why_ext1 = sb.tool("model_info", models=["/etc/passwd"])
            _, why_ext2 = sb.tool("slice", models=[allow_stl], output="~/.zshrc", overwrite=True)
            check("sandbox still fails extension check first", "has to end in" in why_ext1 and "has to end in" in why_ext2, (why_ext1, why_ext2))

            rc_sb, err_sb = sb.close()
            check("sandboxed server exits cleanly", rc_sb == 0 and err_sb == b"", (rc_sb, err_sb))
        finally:
            sb.close()

        # Repeatable --allow-dir: read from allow/ and write to allow2/.
        sb2 = Server(sb_root, args=["--allow-dir", allow_dir, "--allow-dir", allow2_dir])
        try:
            cross_out = os.path.join(allow2_dir, "cross.gcode")
            r_cross, why_cross = sb2.tool("slice", models=[allow_stl], output=cross_out)
            r_cross_bad, why_cross_bad = sb2.tool("slice", models=[allow_stl], output=os.path.join(outside_dir, "no.gcode"))
            check(
                "repeatable --allow-dir allows reading allow/ and writing allow2/ while refusing outside/",
                r_cross and os.path.exists(cross_out) and r_cross_bad is None and "outside the allowed" in why_cross_bad,
                why_cross or why_cross_bad,
            )
            rc_sb2, err_sb2 = sb2.close()
            check("multi-allow-dir server exits cleanly", rc_sb2 == 0 and err_sb2 == b"", (rc_sb2, err_sb2))
        finally:
            sb2.close()

        # Milestone 3A: Read-Only Mode (--read-only --allow-dir <allow>).
        ro = Server(allow_dir, args=["--read-only", "--allow-dir", allow_dir])
        try:
            ro_tools = [t["name"] for t in ro.ask("tools/list")["result"]["tools"]]
            check(
                "read-only tools/list returns 10 tools omitting slice, calibrate, convert_model, save_profile",
                ro_tools == [
                    "compare_settings",
                    "list_settings",
                    "model_info",
                    "check_gcode",
                    "analyze_printability",
                    "find_orientation",
                    "render_preview",
                    "inspect_profile",
                    "discover_profiles",
                    "prepare_print",
                ],
                ro_tools,
            )
            ro_sl_out = os.path.join(allow_dir, "ro_slice.gcode")
            ro_cal_out = os.path.join(allow_dir, "ro_cal.gcode")
            ro_cv_out = os.path.join(allow_dir, "ro_conv.3mf")
            ro_pre_out = os.path.join(allow_dir, "ro_prev.png")
            ro_prof_out = os.path.join(allow_dir, "ro_prof.json")
            ro_prep_out = os.path.join(allow_dir, "ro_prep.gcode")
            for tname, targs, out_file in (
                ("slice", dict(models=[allow_stl], output=ro_sl_out), ro_sl_out),
                ("calibrate", dict(kind="flow", output=ro_cal_out), ro_cal_out),
                ("convert_model", dict(models=[allow_stl], output=ro_cv_out), ro_cv_out),
                ("render_preview", dict(models=[allow_stl], output=ro_pre_out), ro_pre_out),
                ("save_profile", dict(output=ro_prof_out, name="blocked"), ro_prof_out),
                ("prepare_print", dict(models=[allow_stl], output=ro_prep_out), ro_prep_out),
            ):
                r_ro, why_ro = ro.tool(tname, **targs)
                check(
                    f"read-only refuses {tname} writing to disk",
                    r_ro is None and "read-only" in why_ro and not os.path.exists(out_file),
                    r_ro or why_ro,
                )

            res_ro_pre = ro.tool_raw("render_preview", models=[allow_stl])
            ro_png_ok, ro_png_msg = (False, "missing image block")
            if not res_ro_pre.get("isError") and len(res_ro_pre.get("content", [])) == 2:
                ro_png_ok, ro_png_msg = validate_png(base64.b64decode(res_ro_pre["content"][1]["data"], validate=True), exp_w=640, exp_h=480)
            check("read-only render_preview without output succeeds and returns inline PNG", ro_png_ok, ro_png_msg)

            r_ro_prep_dry, why_ro_prep_dry = ro.tool("prepare_print", models=[allow_stl])
            check(
                "read-only prepare_print dry-run without output succeeds and writes nothing",
                r_ro_prep_dry
                and r_ro_prep_dry.get("dry_run") is True
                and r_ro_prep_dry.get("file") is None
                and r_ro_prep_dry.get("gcode_check", {}).get("ok") is True
                and not os.path.exists(ro_prep_out),
                why_ro_prep_dry or r_ro_prep_dry,
            )

            r_ro_disc, why_ro_disc = ro.tool("discover_profiles")
            check(
                "read-only discover_profiles succeeds under --allow-dir",
                r_ro_disc
                and isinstance(r_ro_disc.get("profiles"), list)
                and isinstance(r_ro_disc.get("total"), int)
                and isinstance(r_ro_disc.get("truncated"), bool),
                why_ro_disc or r_ro_disc,
            )

            r_ro_info, _ = ro.tool("model_info", models=[allow_stl])
            r_ro_an, _ = ro.tool("analyze_printability", models=[allow_stl])
            r_ro_or, _ = ro.tool("find_orientation", models=[allow_stl], evaluate_slice=False)
            r_ro_cmp, _ = ro.tool("compare_settings", models=[allow_stl], variants=[{"settings": {"layer_height": 0.2}}])
            r_ro_lst, _ = ro.tool("list_settings")
            r_ro_chk, _ = ro.tool("check_gcode", file=allow_gc)
            r_ro_insp, _ = ro.tool("inspect_profile", settings={"layer_height": 0.16})
            check(
                "read-only allows all read-only analysis tools",
                bool(r_ro_info and r_ro_an and r_ro_or and r_ro_cmp and r_ro_lst and r_ro_chk and r_ro_chk["ok"] and r_ro_insp and r_ro_insp["ok"]),
                (r_ro_info, r_ro_an, r_ro_or, r_ro_cmp, r_ro_lst, r_ro_chk, r_ro_insp),
            )
            rc_ro, err_ro = ro.close()
            check("read-only server exits cleanly", rc_ro == 0 and err_ro == b"", (rc_ro, err_ro))
        finally:
            ro.close()

        # Milestone 3A: Streamable HTTP Transport (--http + --token / MAKOSLICER_MCP_TOKEN).
        clean_env = {k: v for k, v in os.environ.items() if k != "MAKOSLICER_MCP_TOKEN"}
        p_nonloop = subprocess.run([mako, "mcp", "--http", "0.0.0.0:0"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=clean_env)
        check(
            "http non-loopback 0.0.0.0:0 without token exits non-zero naming --token and MAKOSLICER_MCP_TOKEN",
            p_nonloop.returncode != 0 and "--token" in p_nonloop.stderr and "MAKOSLICER_MCP_TOKEN" in p_nonloop.stderr,
            (p_nonloop.returncode, p_nonloop.stderr),
        )
        p_tok_only = subprocess.run([mako, "mcp", "--token", "secret-123"], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=clean_env)
        check(
            "--token without --http exits non-zero cleanly",
            p_tok_only.returncode != 0 and "--http" in p_tok_only.stderr,
            (p_tok_only.returncode, p_tok_only.stderr),
        )

        hs1 = HttpServer(allow_dir, "127.0.0.1:0", args=["--token", "secret-123", "--allow-dir", allow_dir], env=clean_env)
        try:
            st, hdrs, body = hs1.req("GET", "/health")
            health1 = json.loads(body) if st == 200 else None
            check(
                "HTTP GET /health returns expected JSON",
                st == 200 and health1 == {"ok": True, "server": "makoslicer", "version": "0.2.0", "read_only": False, "sandboxed": True, "tools": 14},
                (st, body),
            )

            init_payload = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
            st_noauth, hdrs_noauth, _ = hs1.req("POST", "/mcp", body=init_payload, headers={"Content-Type": "application/json"})
            check(
                "HTTP POST /mcp without Authorization returns 401 + WWW-Authenticate: Bearer",
                st_noauth == 401 and hdrs_noauth.get("www-authenticate") == "Bearer",
                (st_noauth, hdrs_noauth),
            )

            st_badauth, _, _ = hs1.req("POST", "/mcp", body=init_payload, headers={"Content-Type": "application/json", "Authorization": "Bearer wrong"})
            check("HTTP POST /mcp with wrong token returns 401", st_badauth == 401, st_badauth)

            auth_hdrs = {"Content-Type": "application/json", "Authorization": "Bearer secret-123"}
            st_init, _, b_init = hs1.req("POST", "/mcp", body=init_payload, headers=auth_hdrs)
            j_init = json.loads(b_init)["result"] if st_init == 200 else {}
            check(
                "HTTP initialize returns 200 with tools, prompts, resources capabilities",
                st_init == 200 and all(k in j_init.get("capabilities", {}) for k in ("tools", "prompts", "resources")),
                (st_init, b_init),
            )

            notif_payload = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
            st_notif, _, b_notif = hs1.req("POST", "/mcp", body=notif_payload, headers=auth_hdrs)
            check("HTTP notification returns 202 with empty body", st_notif == 202 and b_notif == b"", (st_notif, b_notif))

            list_payload = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            st_tl, _, b_tl = hs1.req("POST", "/mcp", body=list_payload, headers=auth_hdrs)
            j_tl = json.loads(b_tl)["result"] if st_tl == 200 else {}
            check("HTTP tools/list returns 200 with 14 tools", st_tl == 200 and len(j_tl.get("tools", [])) == 14, (st_tl, b_tl))

            mi_in_payload = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "model_info", "arguments": {"models": [allow_stl]}}})
            st_mi1, _, b_mi1 = hs1.req("POST", "/mcp", body=mi_in_payload, headers=auth_hdrs)
            j_mi1 = json.loads(b_mi1)["result"] if st_mi1 == 200 else {}
            check("HTTP tools/call model_info inside allow/ succeeds", st_mi1 == 200 and not j_mi1.get("isError") and j_mi1["structuredContent"]["objects"][0]["triangles"] > 0, (st_mi1, b_mi1))

            mi_out_payload = json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "model_info", "arguments": {"models": [outside_stl]}}})
            st_mi2, _, b_mi2 = hs1.req("POST", "/mcp", body=mi_out_payload, headers=auth_hdrs)
            j_mi2 = json.loads(b_mi2)["result"] if st_mi2 == 200 else {}
            check("HTTP tools/call model_info outside allow/ returns 200 JSON-RPC isError=true", st_mi2 == 200 and j_mi2.get("isError") is True, (st_mi2, b_mi2))

            st_orig, _, _ = hs1.req("POST", "/mcp", body=init_payload, headers={**auth_hdrs, "Origin": "http://evil.example"})
            check("HTTP POST /mcp with evil Origin returns 403", st_orig == 403, st_orig)

            st_host, _, _ = hs1.req("POST", "/mcp", body=init_payload, headers={**auth_hdrs, "Host": "evil.example"})
            check("HTTP POST /mcp with evil Host returns 403", st_host == 403, st_host)

            st_ct, _, _ = hs1.req("POST", "/mcp", body=init_payload, headers={"Authorization": "Bearer secret-123", "Content-Type": "text/plain"})
            check("HTTP POST /mcp with text/plain Content-Type returns 415", st_ct == 415, st_ct)

            st_get_mcp, hdrs_get_mcp, _ = hs1.req("GET", "/mcp")
            check("HTTP GET /mcp returns 405 + Allow: POST", st_get_mcp == 405 and hdrs_get_mcp.get("allow") == "POST", (st_get_mcp, hdrs_get_mcp))

            st_404, _, _ = hs1.req("GET", "/does-not-exist")
            check("HTTP GET /does-not-exist returns 404", st_404 == 404, st_404)
        finally:
            hs1.close()

        hs2 = HttpServer(allow_dir, "127.0.0.1:0", args=["--read-only"], env={**clean_env, "MAKOSLICER_MCP_TOKEN": "env-tok-99"})
        try:
            st2, _, b2 = hs2.req("GET", "/health")
            h2 = json.loads(b2) if st2 == 200 else None
            check(
                "HTTP read-only + env token GET /health reports read_only=true, sandboxed=false, tools=10",
                st2 == 200 and h2 == {"ok": True, "server": "makoslicer", "version": "0.2.0", "read_only": True, "sandboxed": False, "tools": 10},
                (st2, b2),
            )
            list_payload = json.dumps({"jsonrpc": "2.0", "id": 10, "method": "tools/list", "params": {}})
            st_wrong, _, _ = hs2.req("POST", "/mcp", body=list_payload, headers={"Content-Type": "application/json", "Authorization": "Bearer wrong"})
            st_ok, _, b_ok = hs2.req("POST", "/mcp", body=list_payload, headers={"Content-Type": "application/json", "Authorization": "Bearer env-tok-99"})
            j_ok = json.loads(b_ok)["result"] if st_ok == 200 else {}
            sl_payload = json.dumps({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "slice", "arguments": {"models": [allow_stl], "output": os.path.join(allow_dir, "env_ro.gcode")}}})
            st_sl, _, b_sl = hs2.req("POST", "/mcp", body=sl_payload, headers={"Content-Type": "application/json", "Authorization": "Bearer env-tok-99"})
            j_sl = json.loads(b_sl)["result"] if st_sl == 200 else {}
            check(
                "HTTP env token auth, 10 tools, and read-only slice refusal",
                st_wrong == 401 and st_ok == 200 and len(j_ok.get("tools", [])) == 10 and st_sl == 200 and j_sl.get("isError") is True,
                (st_wrong, st_ok, b_ok, st_sl, b_sl),
            )
        finally:
            hs2.close()

        # Milestone 3B: Sandbox enforcement for profile inherits and save_profile.
        secret_parent = os.path.join(outside_dir, "secret_parent.json")
        pathlib.Path(secret_parent).write_text(json.dumps({"name": "secret_parent", "wall_loops": "9", "sparse_infill_density": "75%"}))
        sym_parent = os.path.join(allow_dir, "secret_parent.json")
        os.symlink(secret_parent, sym_parent)
        child_sym = os.path.join(allow_dir, "child_sym.json")
        pathlib.Path(child_sym).write_text(json.dumps({"name": "child_sym", "inherits": "secret_parent", "layer_height": "0.16"}))
        child_trav = os.path.join(allow_dir, "child_trav.json")
        pathlib.Path(child_trav).write_text(json.dumps({"name": "child_trav", "inherits": "../outside/secret_parent", "layer_height": "0.12"}))
        sb_save_out = os.path.join(outside_dir, "escaped_save.json")
        sb_save_link = os.path.join(allow_dir, "save_link.json")
        os.symlink(os.path.join(outside_dir, "save_target.json"), sb_save_link)

        sb3b = Server(allow_dir, args=["--allow-dir", allow_dir])
        try:
            r_out_pdir, why_out_pdir = sb3b.tool("inspect_profile", profiles=[child_sym], profile_dirs=[outside_dir])
            check(
                "sandbox refuses outside profile_dirs",
                r_out_pdir is None and "outside the allowed" in why_out_pdir,
                r_out_pdir or why_out_pdir,
            )

            r_sym_inh, why_sym_inh = sb3b.tool("inspect_profile", profiles=[child_sym])
            check(
                "sandbox does not follow symlinked inherited parent outside allow-dir",
                r_sym_inh
                and r_sym_inh["missing_inherits"] == ["secret_parent"]
                and r_sym_inh["effective_settings"].get("layer_height") == "0.16"
                and "wall_loops" not in r_sym_inh["effective_settings"]
                and "sparse_infill_density" not in r_sym_inh["effective_settings"]
                and any("secret_parent" in n for n in r_sym_inh["notes"]),
                why_sym_inh or r_sym_inh,
            )

            r_trav_inh, why_trav_inh = sb3b.tool("inspect_profile", profiles=[child_trav])
            check(
                "sandbox does not read ../ traversal in inherits",
                r_trav_inh
                and r_trav_inh["missing_inherits"] == ["../outside/secret_parent"]
                and r_trav_inh["effective_settings"].get("layer_height") == "0.12"
                and "wall_loops" not in r_trav_inh["effective_settings"]
                and "sparse_infill_density" not in r_trav_inh["effective_settings"]
                and any("../outside/secret_parent" in n for n in r_trav_inh["notes"]),
                why_trav_inh or r_trav_inh,
            )

            r_sp_out, why_sp_out = sb3b.tool("save_profile", output=sb_save_out, name="escape")
            check(
                "sandbox refuses save_profile outside allow-dir",
                r_sp_out is None and "outside the allowed" in why_sp_out and not os.path.exists(sb_save_out),
                r_sp_out or why_sp_out,
            )
            r_sp_sym, why_sp_sym = sb3b.tool("save_profile", output=sb_save_link, overwrite=True, name="escape_sym")
            check(
                "sandbox refuses save_profile targeting symlink",
                r_sp_sym is None and "symlink" in why_sp_sym and not os.path.exists(os.path.join(outside_dir, "save_target.json")),
                r_sp_sym or why_sp_sym,
            )
            rc_sb3b, err_sb3b = sb3b.close()
            check("milestone 3B sandbox server exits cleanly", rc_sb3b == 0 and err_sb3b == b"", (rc_sb3b, err_sb3b))
        finally:
            sb3b.close()
    finally:
        shutil.rmtree(sb_root, ignore_errors=True)

    # Milestone 3B: Profile `inherits` resolution (MCP + CLI).
    pdir_gp = os.path.join(d, "prof_gp")
    pdir_par = os.path.join(d, "prof_par")
    pdir_child = os.path.join(d, "prof_child")
    os.makedirs(pdir_gp)
    os.makedirs(pdir_par)
    os.makedirs(pdir_child)
    gp_path = os.path.join(pdir_gp, "grandparent.json")
    par_path = os.path.join(pdir_par, "parent.json")
    child_path = os.path.join(pdir_child, "child.json")
    pathlib.Path(gp_path).write_text(json.dumps({
        "name": "grandparent",
        "layer_height": "0.28",
        "wall_loops": "4",
        "sparse_infill_density": "35%",
    }))
    pathlib.Path(par_path).write_text(json.dumps({
        "name": "parent",
        "inherits": "grandparent",
        "layer_height": "0.16",
        "wall_loops": "3",
    }))
    pathlib.Path(child_path).write_text(json.dumps({
        "name": "child",
        "inherits": "parent",
        "layer_height": "0.12",
    }))
    expected_chain = [os.path.realpath(gp_path), os.path.realpath(par_path), os.path.realpath(child_path)]

    r_inh_insp, why_inh_insp = s.tool("inspect_profile", profiles=[child_path], profile_dirs=[pdir_par, pdir_gp])
    eff_inh = r_inh_insp["effective_settings"] if r_inh_insp else {}
    check(
        "inspect_profile resolves 3-level inherits chain parent-before-child",
        r_inh_insp
        and r_inh_insp["ok"] is True
        and r_inh_insp["resolved_profiles"] == expected_chain
        and r_inh_insp["missing_inherits"] == []
        and eff_inh.get("layer_height") == "0.12"
        and eff_inh.get("wall_loops") == "3"
        and eff_inh.get("sparse_infill_density") == "35%",
        why_inh_insp or r_inh_insp,
    )

    inh_out = os.path.join(d, "inh_slice.gcode")
    r_inh_sl, why_inh_sl = s.tool("slice", models=[model], profiles=[child_path], profile_dirs=[pdir_par, pdir_gp], output=inh_out)
    inh_gcode = pathlib.Path(inh_out).read_text() if r_inh_sl and os.path.exists(inh_out) else ""
    check(
        "slice resolves 3-level inherits chain and applies effective settings",
        r_inh_sl
        and r_inh_sl["resolved_profiles"] == expected_chain
        and "HEIGHT:0.12" in inh_gcode,
        why_inh_sl or r_inh_sl,
    )

    # CLI --profile-dir across slice, analyze, orient, preview, calibrate.
    cli_pdir_args = ["-p", child_path, "--profile-dir", pdir_par, "--profile-dir", pdir_gp]
    p_cs = cli("slice", model, *cli_pdir_args, "-o", "cli_inh.gcode", "--json")
    j_cs = json.loads(p_cs.stdout) if p_cs.returncode == 0 else None
    cli_inh_gc = pathlib.Path(d, "cli_inh.gcode").read_text() if p_cs.returncode == 0 else ""
    check(
        "cli slice accepts --profile-dir and resolves inherits chain",
        p_cs.returncode == 0 and j_cs and j_cs.get("resolved_profiles") == expected_chain and "HEIGHT:0.12" in cli_inh_gc,
        p_cs.stderr or p_cs.stdout,
    )
    p_ca = cli("analyze", model, *cli_pdir_args, "--json")
    j_ca = json.loads(p_ca.stdout) if p_ca.returncode == 0 else None
    check(
        "cli analyze accepts --profile-dir and resolves inherits chain",
        p_ca.returncode == 0 and j_ca and j_ca.get("resolved_profiles") == expected_chain,
        p_ca.stderr or p_ca.stdout,
    )
    p_co = cli("orient", model, *cli_pdir_args, "--no-slice", "--json")
    j_co = json.loads(p_co.stdout) if p_co.returncode == 0 else None
    check(
        "cli orient accepts --profile-dir and resolves inherits chain",
        p_co.returncode == 0 and j_co and j_co.get("resolved_profiles") == expected_chain,
        p_co.stderr or p_co.stdout,
    )
    p_cp = cli("preview", model, *cli_pdir_args, "-o", "cli_inh.png", "--json")
    j_cp = json.loads(p_cp.stdout) if p_cp.returncode == 0 else None
    check(
        "cli preview accepts --profile-dir and resolves inherits chain",
        p_cp.returncode == 0 and j_cp and j_cp.get("resolved_profiles") == expected_chain,
        p_cp.stderr or p_cp.stdout,
    )
    p_cc = cli("calibrate", "flow", *cli_pdir_args, "-o", "cli_inh_cal.gcode", "--json")
    j_cc = json.loads(p_cc.stdout) if p_cc.returncode == 0 else None
    check(
        "cli calibrate accepts --profile-dir and resolves inherits chain",
        p_cc.returncode == 0 and j_cc and j_cc.get("resolved_profiles") == expected_chain,
        p_cc.stderr or p_cc.stdout,
    )

    # Cycle (A -> B -> A) and missing inherited parent.
    cyc_dir = os.path.join(d, "prof_cyc")
    os.makedirs(cyc_dir)
    cyc_a = os.path.join(cyc_dir, "A.json")
    cyc_b = os.path.join(cyc_dir, "B.json")
    pathlib.Path(cyc_a).write_text(json.dumps({"name": "A", "inherits": "B"}))
    pathlib.Path(cyc_b).write_text(json.dumps({"name": "B", "inherits": "A"}))
    r_cyc, why_cyc = s.tool("inspect_profile", profiles=[cyc_a])
    check("profile inherits cycle A->B->A fails with 'cycle'", r_cyc is None and "cycle" in why_cyc.lower(), r_cyc or why_cyc)

    miss_prof = os.path.join(d, "missing_parent_child.json")
    pathlib.Path(miss_prof).write_text(json.dumps({"name": "orphan", "inherits": "does_not_exist_parent", "wall_loops": "5"}))
    r_miss, why_miss = s.tool("inspect_profile", profiles=[miss_prof])
    check(
        "missing inherited parent populates missing_inherits and notes while applying child settings",
        r_miss
        and r_miss["missing_inherits"] == ["does_not_exist_parent"]
        and any("does_not_exist_parent" in n for n in r_miss["notes"])
        and r_miss["effective_settings"].get("wall_loops") == "5",
        why_miss or r_miss,
    )

    # Milestone 3B: inspect_profile & save_profile.
    r_ip_diff, why_ip_diff = s.tool("inspect_profile", settings={"layer_height": 0.16, "wall_loops": 4})
    r_ip_all, why_ip_all = s.tool("inspect_profile", only_changed=False)
    check(
        "inspect_profile only_changed=True returns diffs and only_changed=False returns 177 keys",
        r_ip_diff
        and r_ip_diff["ok"] is True
        and r_ip_diff["effective_settings"] == {"layer_height": "0.16", "wall_loops": "4"}
        and r_ip_all
        and r_ip_all["ok"] is True
        and len(r_ip_all["effective_settings"]) == 177,
        why_ip_diff or why_ip_all or (r_ip_diff, r_ip_all and len(r_ip_all["effective_settings"])),
    )

    r_ip_bad, why_ip_bad = s.tool("inspect_profile", settings={"layer_height": 0.38})
    check(
        "inspect_profile flags invalid layer_height=0.38 on 0.4 nozzle in problems/ok",
        r_ip_bad and r_ip_bad["ok"] is False and len(r_ip_bad["problems"]) > 0,
        why_ip_bad or r_ip_bad,
    )

    saved_prof = os.path.join(d, "saved_roundtrip.json")
    r_sp, why_sp = s.tool(
        "save_profile",
        profiles=[child_path],
        profile_dirs=[pdir_par, pdir_gp],
        settings={"wall_loops": 5},
        name="RoundTripProfile",
        output=saved_prof,
    )
    saved_json = json.loads(pathlib.Path(saved_prof).read_text()) if r_sp and os.path.exists(saved_prof) else {}
    check(
        "save_profile writes named .json profile with resolved_profiles",
        r_sp
        and os.path.samefile(r_sp["file"], saved_prof)
        and r_sp["name"] == "RoundTripProfile"
        and r_sp["bytes"] > 0
        and r_sp["ok"] is True
        and r_sp["resolved_profiles"] == expected_chain
        and saved_json.get("name") == "RoundTripProfile",
        why_sp or r_sp,
    )

    r_sp_rt, why_sp_rt = s.tool("inspect_profile", profiles=[saved_prof])
    r_sp_sl, why_sp_sl = s.tool("slice", models=[model], profiles=[saved_prof], output="saved_rt.gcode")
    sp_gc = pathlib.Path(d, "saved_rt.gcode").read_text() if r_sp_sl else ""
    check(
        "save_profile output round-trips cleanly via inspect_profile and slice",
        r_sp_rt
        and r_sp_rt["ok"] is True
        and r_sp_rt["effective_settings"].get("layer_height") == "0.12"
        and r_sp_rt["effective_settings"].get("wall_loops") == "5"
        and r_sp_rt["effective_settings"].get("sparse_infill_density") == "35%"
        and r_sp_sl
        and "HEIGHT:0.12" in sp_gc,
        why_sp_rt or why_sp_sl or r_sp_rt,
    )

    r_sp_dup, why_sp_dup = s.tool("save_profile", output=saved_prof, name="Dup")
    check("save_profile refuses overwrite unless overwrite=True", r_sp_dup is None and "exists already" in why_sp_dup, r_sp_dup or why_sp_dup)
    r_sp_ow, why_sp_ow = s.tool("save_profile", output=saved_prof, overwrite=True, name="Overwritten")
    check("save_profile overwrites when overwrite=True", r_sp_ow and r_sp_ow["name"] == "Overwritten", why_sp_ow or r_sp_ow)
    r_sp_rc, why_sp_rc = s.tool("save_profile", output="~/.zshrc", overwrite=True)
    check("save_profile refuses ~/.zshrc before ~/ expansion", r_sp_rc is None and "has to end in" in why_sp_rc, r_sp_rc or why_sp_rc)

    # Milestone 3B: Multi-object `objects` plates + 90-degree Z-rotation packing.
    plate_objs = [
        {"path": model, "filament": 1, "settings": {"sparse_infill_density": "10%"}},
        {"path": model, "filament": 2, "copies": 2, "rotate": [0, 0, 45], "scale": 0.8, "settings": {"sparse_infill_density": "50%"}},
    ]
    multi_out = os.path.join(d, "multi_obj.gcode")
    r_mo, why_mo = s.tool("slice", objects=plate_objs, output=multi_out)
    mo_text = pathlib.Path(multi_out).read_text() if r_mo and os.path.exists(multi_out) else ""
    mo_chk, why_mo_chk = s.tool("check_gcode", file=multi_out, bed=[250, 250, 250]) if r_mo else (None, "slice failed")
    check(
        "slice with multi-object objects plate uses 2 tools (T0 and T1) and passes check_gcode",
        r_mo
        and len(r_mo["filament_g_by_tool"]) >= 2
        and r_mo["filament_g_by_tool"][0] > 0
        and r_mo["filament_g_by_tool"][1] > 0
        and re.search(r"^T0\b", mo_text, re.M) is not None
        and re.search(r"^T1\b", mo_text, re.M) is not None
        and mo_chk
        and mo_chk["ok"] is True,
        why_mo or why_mo_chk or (r_mo, mo_chk),
    )

    r_mo_cmp, why_mo_cmp = s.tool("compare_settings", objects=plate_objs, variants=[{"name": "std", "settings": {"layer_height": 0.2}}])
    check("compare_settings supports objects plate", r_mo_cmp and len(r_mo_cmp["variants"]) == 1 and r_mo_cmp["variants"][0]["layers"] > 0, why_mo_cmp or r_mo_cmp)
    r_mo_an, why_mo_an = s.tool("analyze_printability", objects=plate_objs)
    check("analyze_printability supports objects plate", r_mo_an and len(r_mo_an["objects"]) == 3 and r_mo_an["fits_bed"] is True, why_mo_an or r_mo_an)
    res_mo_pre = s.tool_raw("render_preview", objects=plate_objs)
    mo_pre_ok, mo_pre_msg = (False, "missing image block")
    if not res_mo_pre.get("isError") and len(res_mo_pre.get("content", [])) == 2:
        mo_pre_ok, mo_pre_msg = validate_png(base64.b64decode(res_mo_pre["content"][1]["data"], validate=True), exp_w=640, exp_h=480)
    check("render_preview supports objects plate", mo_pre_ok, mo_pre_msg)
    r_mo_cv, why_mo_cv = s.tool("convert_model", objects=plate_objs, output="multi_obj.3mf")
    check("convert_model supports objects plate", r_mo_cv and r_mo_cv["objects"] == 3 and r_mo_cv["bytes"] > 0, why_mo_cv or r_mo_cv)

    obj_guard_bad = [
        ("both models and objects", dict(models=[model], objects=[{"path": model}], output="gb.gcode"), "not both"),
        ("neither models nor objects", dict(output="gb.gcode"), "either models or objects"),
        ("top-level scale with objects", dict(objects=[{"path": model}], scale=2, output="gb.gcode"), "each object"),
        ("top-level rotate with objects", dict(objects=[{"path": model}], rotate=[0, 0, 90], output="gb.gcode"), "each object"),
        ("top-level copies with objects", dict(objects=[{"path": model}], copies=2, output="gb.gcode"), "each object"),
        ("total copies > 200", dict(objects=[{"path": model, "copies": 150}, {"path": model, "copies": 51}], output="gb.gcode"), "200"),
        ("invalid per-object setting", dict(objects=[{"path": model, "settings": {"bogus_key": 1}}], output="gb.gcode"), "no setting called"),
    ]
    for what, args, part in obj_guard_bad:
        rg, why_g = s.tool("slice", **args)
        check("objects guard rail refuses " + what, rg is None and part in why_g, rg or why_g)

    bar_stl = os.path.join(d, "long_bar.stl")
    write_boxes_stl(bar_stl, [(0, 0, 0, 180, 30, 10)])
    bar_out = os.path.join(d, "bar_rot90.gcode")
    r_bar, why_bar = s.tool("slice", models=[bar_stl], settings={"bed_size_x": 100, "bed_size_y": 220}, output=bar_out)
    bar_chk, why_bar_chk = s.tool("check_gcode", file=bar_out, bed=[100, 220, 250]) if r_bar else (None, "bar slice failed")
    check(
        "90-degree Z-rotation packing fits 180x30x10 bar onto 100x220 bed and passes check_gcode",
        r_bar and r_bar["layers"] > 0 and bar_chk and bar_chk["ok"] is True,
        why_bar or why_bar_chk or (r_bar, bar_chk),
    )

    # Milestone 3B: Goal-directed compare_settings.
    tall_cmp_stl = os.path.join(d, "tall_cmp.stl")
    write_boxes_stl(tall_cmp_stl, [(0, 0, 0, 10, 10, 40)])
    r_gd, why_gd = s.tool("compare_settings", models=[tall_cmp_stl], variants=[
        {"name": "flat", "rotate": [90, 0, 0]},
        {"name": "upright"},
        {"name": "petg_draft", "variant": "0.28 Draft", "material": "PETG", "scale": 0.5},
    ])
    gd_rows = r_gd["variants"] if r_gd else []
    check(
        "compare_settings per-variant rotate/variant/material/scale leaves cached upright session unmutated",
        r_gd
        and len(gd_rows) == 3
        and gd_rows[0]["layers"] < gd_rows[1]["layers"] * 0.4
        and gd_rows[1]["layers"] >= 190
        and gd_rows[2]["layers"] > 0,
        why_gd or gd_rows,
    )

    sort_variants = [
        {"name": "fine", "settings": {"layer_height": 0.12}},
        {"name": "bad", "settings": {"nope_key": 1}},
        {"name": "draft", "settings": {"layer_height": 0.28}},
        {"name": "std", "settings": {"layer_height": 0.20}},
    ]
    for metric in ("print_seconds", "filament_g", "cost"):
        r_sr, why_sr = s.tool("compare_settings", models=[model], variants=sort_variants, sort_by=metric)
        sr_rows = r_sr["variants"] if r_sr else []
        ok_rows = sr_rows[:3]
        metric_vals = [x[metric] for x in ok_rows if metric in x]
        check(
            f"compare_settings sort_by={metric} sorts ascending with error last and sets best_variant",
            r_sr
            and len(sr_rows) == 4
            and "error" in sr_rows[3]
            and sr_rows[3]["name"] == "bad"
            and len(metric_vals) == 3
            and metric_vals[0] <= metric_vals[1] <= metric_vals[2]
            and r_sr.get("best_variant") == sr_rows[0]["name"],
            why_sr or r_sr,
        )

    r_bud, why_bud = s.tool(
        "compare_settings",
        models=[model],
        variants=[
            {"name": "fine", "settings": {"layer_height": 0.12}},
            {"name": "draft", "settings": {"layer_height": 0.28}},
            {"name": "bad", "settings": {"nope_key": 1}},
        ],
        sort_by="print_seconds",
        max_minutes=30,
        max_grams=50,
    )
    bud_rows = r_bud["variants"] if r_bud else []
    check(
        "compare_settings max_minutes/max_grams sets within_budget on non-error variants and picks best_variant",
        r_bud
        and len(bud_rows) == 3
        and all("within_budget" in row for row in bud_rows[:2])
        and "error" in bud_rows[2]
        and "within_budget" not in bud_rows[2]
        and r_bud.get("best_variant") == next((row["name"] for row in bud_rows[:2] if row["within_budget"]), None),
        why_bud or r_bud,
    )

    r_tiny_bud, why_tiny_bud = s.tool(
        "compare_settings",
        models=[model],
        variants=[{"name": "std", "settings": {"layer_height": 0.2}}],
        max_minutes=0.001,
    )
    check(
        "compare_settings sets best_variant to null when budget is impossibly tiny",
        r_tiny_bud
        and r_tiny_bud["variants"][0]["within_budget"] is False
        and r_tiny_bud["best_variant"] is None,
        why_tiny_bud or r_tiny_bud,
    )

    resp_sb_prog, notes_sb_prog = s.ask_with_progress(
        "tools/call",
        {
            "name": "compare_settings",
            "arguments": {
                "models": [model],
                "variants": sort_variants,
                "sort_by": "print_seconds",
                "max_minutes": 60,
            },
        },
        meta={"progressToken": "cmp-3b"},
    )
    check(
        "sorted/budgeted compare_settings still emits monotonic progress notifications",
        not resp_sb_prog["result"].get("isError")
        and len(notes_sb_prog) == 4
        and [n["params"]["progress"] for n in notes_sb_prog] == [1, 2, 3, 4]
        and all(n["params"]["total"] == 4 and n["params"]["progressToken"] == "cmp-3b" for n in notes_sb_prog),
        notes_sb_prog,
    )

    # Milestone 3B: Embedded G-code PNG thumbnails (MCP + CLI).
    thumb_sl_out = os.path.join(d, "thumb_slice.gcode")
    r_ts, why_ts = s.tool("slice", models=[model], output=thumb_sl_out, thumbnail=True, thumbnail_size=160)
    ts_text = pathlib.Path(thumb_sl_out).read_text() if r_ts and os.path.exists(thumb_sl_out) else ""
    ts_ext, ts_ext_msg = extract_gcode_thumbnail(ts_text) if r_ts else (None, why_ts)
    ts_png_ok, ts_png_msg = validate_png(ts_ext[2], exp_w=160, exp_h=160) if ts_ext else (False, ts_ext_msg)
    ts_chk, why_ts_chk = s.tool("check_gcode", file=thumb_sl_out) if r_ts else (None, "slice failed")
    check(
        "mcp slice embeds valid 160x160 PNG thumbnail matching thumbnail_bytes and passes check_gcode",
        r_ts
        and r_ts["thumbnail_bytes"] > 0
        and ts_ext is not None
        and ts_ext[0] == 160
        and ts_ext[1] == 160
        and len(ts_ext[2]) == r_ts["thumbnail_bytes"]
        and ts_png_ok
        and ts_chk
        and ts_chk["ok"] is True,
        ts_png_msg if not ts_png_ok else (why_ts or why_ts_chk or r_ts),
    )

    thumb_cal_out = os.path.join(d, "thumb_cal.gcode")
    r_tc, why_tc = s.tool("calibrate", kind="flow", output=thumb_cal_out, thumbnail=True, thumbnail_size=128)
    tc_text = pathlib.Path(thumb_cal_out).read_text() if r_tc and os.path.exists(thumb_cal_out) else ""
    tc_ext, tc_ext_msg = extract_gcode_thumbnail(tc_text) if r_tc else (None, why_tc)
    tc_png_ok, tc_png_msg = validate_png(tc_ext[2], exp_w=128, exp_h=128) if tc_ext else (False, tc_ext_msg)
    tc_chk, why_tc_chk = s.tool("check_gcode", file=thumb_cal_out) if r_tc else (None, "calibrate failed")
    check(
        "mcp calibrate embeds valid 128x128 PNG thumbnail matching thumbnail_bytes and passes check_gcode",
        r_tc
        and r_tc["thumbnail_bytes"] > 0
        and tc_ext is not None
        and tc_ext[0] == 128
        and tc_ext[1] == 128
        and len(tc_ext[2]) == r_tc["thumbnail_bytes"]
        and tc_png_ok
        and tc_chk
        and tc_chk["ok"] is True,
        tc_png_msg if not tc_png_ok else (why_tc or why_tc_chk or r_tc),
    )

    for bad_sz in (64, 600):
        rb, why_bs = s.tool("slice", models=[model], output="bad_thumb.gcode", thumbnail=True, thumbnail_size=bad_sz)
        check(f"mcp slice rejects out-of-range thumbnail_size={bad_sz}", rb is None and "96 to 512" in why_bs, rb or why_bs)

    cli_ts_out = os.path.join(d, "cli_thumb_slice.gcode")
    p_cts = cli("slice", model, "-o", cli_ts_out, "--thumbnail", "--json")
    j_cts = json.loads(p_cts.stdout) if p_cts.returncode == 0 else None
    cts_ext, cts_ext_msg = extract_gcode_thumbnail(pathlib.Path(cli_ts_out).read_text()) if j_cts else (None, p_cts.stderr or p_cts.stdout)
    cts_png_ok, cts_png_msg = validate_png(cts_ext[2], exp_w=300, exp_h=300) if cts_ext else (False, cts_ext_msg)
    p_cts_chk = cli("check", cli_ts_out) if j_cts else None
    check(
        "cli slice --thumbnail --json embeds valid 300x300 PNG and passes makoslicer check",
        p_cts.returncode == 0
        and j_cts
        and j_cts["thumbnail_bytes"] > 0
        and cts_ext is not None
        and len(cts_ext[2]) == j_cts["thumbnail_bytes"]
        and cts_png_ok
        and p_cts_chk
        and p_cts_chk.returncode == 0,
        cts_png_msg if not cts_png_ok else (p_cts.stderr or (p_cts_chk and p_cts_chk.stderr) or p_cts.stdout),
    )

    cli_tc_out = os.path.join(d, "cli_thumb_cal.gcode")
    p_ctc = cli("calibrate", "flow", "-o", cli_tc_out, "--thumbnail", "--json")
    j_ctc = json.loads(p_ctc.stdout) if p_ctc.returncode == 0 else None
    ctc_ext, ctc_ext_msg = extract_gcode_thumbnail(pathlib.Path(cli_tc_out).read_text()) if j_ctc else (None, p_ctc.stderr or p_ctc.stdout)
    ctc_png_ok, ctc_png_msg = validate_png(ctc_ext[2], exp_w=300, exp_h=300) if ctc_ext else (False, ctc_ext_msg)
    p_ctc_chk = cli("check", cli_tc_out) if j_ctc else None
    check(
        "cli calibrate flow --thumbnail --json embeds valid 300x300 PNG and passes makoslicer check",
        p_ctc.returncode == 0
        and j_ctc
        and j_ctc["thumbnail_bytes"] > 0
        and ctc_ext is not None
        and len(ctc_ext[2]) == j_ctc["thumbnail_bytes"]
        and ctc_png_ok
        and p_ctc_chk
        and p_ctc_chk.returncode == 0,
        ctc_png_msg if not ctc_png_ok else (p_ctc.stderr or (p_ctc_chk and p_ctc_chk.stderr) or p_ctc.stdout),
    )

    # Milestone 4: Smart Klipper PRINT_START / START_PRINT handling.
    def has_heater_before(text, marker):
        idx = text.find(marker)
        prefix = text[:idx] if idx >= 0 else text
        return any(re.search(rf"^{cmd}\b", prefix, re.M) for cmd in ("M104", "M109", "M140", "M190"))

    def has_all_heaters_before(text, marker):
        idx = text.find(marker)
        prefix = text[:idx] if idx >= 0 else text
        return all(re.search(rf"^{cmd}\b", prefix, re.M) for cmd in ("M140", "M104", "M190", "M109"))

    ps_out = os.path.join(d, "klipper_print_start.gcode")
    r_ps, why_ps = s.tool(
        "slice",
        models=[model],
        preset="Generic Klipper 250",
        settings={"machine_start_gcode": "PRINT_START BED={bed_temperature_initial_layer_single} EXTRUDER={nozzle_temperature_initial_layer[0]}\n"},
        output=ps_out,
    )
    ps_text = pathlib.Path(ps_out).read_text() if r_ps and os.path.exists(ps_out) else ""
    ps_chk, why_ps_chk = s.tool("check_gcode", file=ps_out) if r_ps else (None, "slice failed")
    check(
        "klipper PRINT_START fills temps without prepending M104/M109/M140/M190",
        r_ps
        and "PRINT_START BED=55 EXTRUDER=220" in ps_text
        and not has_heater_before(ps_text, "PRINT_START BED=55 EXTRUDER=220"),
        why_ps or ps_text[:600],
    )
    check(
        "klipper PRINT_START passes check_gcode with start macro note",
        ps_chk
        and ps_chk["ok"] is True
        and bool(ps_chk.get("notes"))
        and any("macro" in n.lower() or "print_start" in n.lower() for n in ps_chk["notes"]),
        why_ps_chk or ps_chk,
    )

    sp_low_out = os.path.join(d, "klipper_start_print_lower.gcode")
    r_sp_low, why_sp_low = s.tool(
        "slice",
        models=[model],
        preset="Generic Klipper 250",
        settings={"machine_start_gcode": "  start_print\n"},
        output=sp_low_out,
    )
    sp_low_text = pathlib.Path(sp_low_out).read_text() if r_sp_low and os.path.exists(sp_low_out) else ""
    check(
        "klipper lowercase indented start_print omits prepended M104/M109/M140/M190",
        r_sp_low and "start_print" in sp_low_text and not has_heater_before(sp_low_text, "start_print"),
        why_sp_low or sp_low_text[:600],
    )

    sp_cmt_out = os.path.join(d, "klipper_commented_print_start.gcode")
    r_sp_cmt, why_sp_cmt = s.tool(
        "slice",
        models=[model],
        preset="Generic Klipper 250",
        settings={"machine_start_gcode": "; PRINT_START\nG28\n"},
        output=sp_cmt_out,
    )
    sp_cmt_text = pathlib.Path(sp_cmt_out).read_text() if r_sp_cmt and os.path.exists(sp_cmt_out) else ""
    check(
        "klipper commented '; PRINT_START' still prepends M140/M104/M190/M109",
        r_sp_cmt and has_all_heaters_before(sp_cmt_text, "; PRINT_START"),
        why_sp_cmt or sp_cmt_text[:600],
    )

    marlin_ps_out = os.path.join(d, "marlin_print_start.gcode")
    r_mps, why_mps = s.tool(
        "slice",
        models=[model],
        preset="Generic Marlin 220",
        settings={"machine_start_gcode": "PRINT_START\n"},
        output=marlin_ps_out,
    )
    mps_text = pathlib.Path(marlin_ps_out).read_text() if r_mps and os.path.exists(marlin_ps_out) else ""
    check(
        "marlin PRINT_START still prepends M140/M104/M190/M109",
        r_mps and has_all_heaters_before(mps_text, "PRINT_START"),
        why_mps or mps_text[:600],
    )

    # Milestone 4: discover_profiles (MCP + sandbox + CLI).
    disc_root = tempfile.mkdtemp()
    try:
        disc_allow = os.path.join(disc_root, "allow")
        disc_nested = os.path.join(disc_allow, "nested", "filaments")
        disc_outside = os.path.join(disc_root, "outside")
        os.makedirs(disc_nested)
        os.makedirs(disc_outside)

        pathlib.Path(disc_allow, "voron.json").write_text(json.dumps({
            "name": "Voron Trident 300",
            "type": "machine",
            "inherits": "generic_klipper",
        }))
        pathlib.Path(disc_allow, "draft_028.json").write_text(json.dumps({
            "name": "0.28mm Draft Speed",
            "type": "process",
            "inherits": "0.20mm Standard",
        }))
        pathlib.Path(disc_nested, "esun_pla.json").write_text(json.dumps({
            "name": "eSUN PLA+ Fast",
            "type": "filament",
            "inherits": "Generic PLA",
        }))
        pathlib.Path(disc_nested, "polymaker_petg.json").write_text(json.dumps({
            "name": "Polymaker PETG Matte",
            "type": "filament",
            "inherits": "Generic PETG",
        }))
        pathlib.Path(disc_allow, "invalid.json").write_text("{not valid json")
        outside_prof_json = os.path.join(disc_outside, "secret.json")
        pathlib.Path(outside_prof_json).write_text(json.dumps({
            "name": "Secret Outside Printer",
            "type": "machine",
        }))
        os.symlink(outside_prof_json, os.path.join(disc_allow, "escape_prof.json"))

        r_disc_all, why_disc_all = s.tool("discover_profiles", dirs=[disc_allow])
        disc_items = r_disc_all.get("profiles", []) if r_disc_all else []
        check(
            "discover_profiles finds nested valid profiles with required fields and ignores invalid JSON",
            r_disc_all
            and r_disc_all.get("total") == 5
            and r_disc_all.get("truncated") is False
            and len(disc_items) == 5
            and all(all(k in item for k in ("name", "kind", "inherits", "path", "dir")) for item in disc_items)
            and any(item["name"] == "Secret Outside Printer" for item in disc_items),
            why_disc_all or r_disc_all,
        )

        r_disc_q, why_disc_q = s.tool("discover_profiles", dirs=[disc_allow], kind="filament", search="FAST pla")
        q_items = r_disc_q.get("profiles", []) if r_disc_q else []
        check(
            "discover_profiles filters by kind and multi-word case-insensitive search",
            r_disc_q
            and r_disc_q.get("total") == 1
            and r_disc_q.get("truncated") is False
            and len(q_items) == 1
            and q_items[0]["name"] == "eSUN PLA+ Fast"
            and q_items[0]["kind"] == "filament"
            and q_items[0]["inherits"] == "Generic PLA",
            why_disc_q or r_disc_q,
        )

        r_disc_lim, why_disc_lim = s.tool("discover_profiles", dirs=[disc_allow], limit=2)
        check(
            "discover_profiles honors limit, sets truncated=True, and preserves total",
            r_disc_lim
            and r_disc_lim.get("total") == 5
            and r_disc_lim.get("truncated") is True
            and len(r_disc_lim.get("profiles", [])) == 2,
            why_disc_lim or r_disc_lim,
        )

        sb_disc = Server(disc_allow, args=["--allow-dir", disc_allow])
        try:
            r_sbd, why_sbd = sb_disc.tool("discover_profiles")
            sbd_names = [item["name"] for item in (r_sbd.get("profiles", []) if r_sbd else [])]
            check(
                "sandboxed discover_profiles omits dirs to scan only allow_dir and skips escaping symlink",
                r_sbd
                and r_sbd.get("total") == 4
                and "Secret Outside Printer" not in sbd_names,
                why_sbd or r_sbd,
            )
            r_sbd_out, why_sbd_out = sb_disc.tool("discover_profiles", dirs=[disc_outside])
            check(
                "sandboxed discover_profiles refuses explicit outside dirs",
                r_sbd_out is None and "outside the allowed" in why_sbd_out,
                r_sbd_out or why_sbd_out,
            )
            rc_sbd, err_sbd = sb_disc.close()
            check("discover_profiles sandbox server exits cleanly", rc_sbd == 0 and err_sbd == b"", (rc_sbd, err_sbd))
        finally:
            sb_disc.close()

        p_prof_fil = cli("profiles", "--dir", disc_allow, "--kind", "filament", "--json")
        j_prof_fil = json.loads(p_prof_fil.stdout) if p_prof_fil.returncode == 0 else None
        check(
            "cli profiles --dir --kind filament --json",
            p_prof_fil.returncode == 0
            and j_prof_fil
            and j_prof_fil.get("total") == 2
            and j_prof_fil.get("truncated") is False
            and all(item["kind"] == "filament" for item in j_prof_fil.get("profiles", [])),
            p_prof_fil.stderr or p_prof_fil.stdout,
        )

        p_prof_lim = cli("profiles", "esun", "pla", "--dir", disc_allow, "--limit", "1", "--json")
        j_prof_lim = json.loads(p_prof_lim.stdout) if p_prof_lim.returncode == 0 else None
        check(
            "cli profiles search --dir --limit 1 --json",
            p_prof_lim.returncode == 0
            and j_prof_lim
            and j_prof_lim.get("total") == 1
            and len(j_prof_lim.get("profiles", [])) == 1
            and j_prof_lim["profiles"][0]["name"] == "eSUN PLA+ Fast",
            p_prof_lim.stderr or p_prof_lim.stdout,
        )
    finally:
        shutil.rmtree(disc_root, ignore_errors=True)

    # Milestone 4: prepare_print (MCP + CLI).
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    tee_stl = os.path.join(repo_root, "models", "tee.stl")
    tee_or_model = tee_stl if os.path.exists(tee_stl) else model

    if os.path.exists(tee_stl):
        tee_out = os.path.join(d, "prep_tee.gcode")
        r_tee, why_tee = s.tool("prepare_print", models=[tee_stl], output=tee_out)
        tee_text = pathlib.Path(tee_out).read_text() if r_tee and os.path.exists(tee_out) else ""
        tee_ext, tee_ext_msg = extract_gcode_thumbnail(tee_text) if r_tee else (None, why_tee)
        tee_png_ok, tee_png_msg = validate_png(tee_ext[2], exp_w=300, exp_h=300) if tee_ext else (False, tee_ext_msg)
        tee_chk, why_tee_chk = s.tool("check_gcode", file=tee_out) if r_tee else (None, "prepare_print failed")
        check(
            "prepare_print on models/tee.stl auto-orients to [90,0,0], avoids supports/brim, embeds valid thumbnail, and verifies G-code",
            r_tee
            and r_tee.get("dry_run") is False
            and os.path.samefile(r_tee["file"], tee_out)
            and r_tee["applied_overrides"]["rotate"] == [90, 0, 0]
            and r_tee["before"]["supports_recommended"] is True
            and r_tee["after"]["supports_recommended"] is False
            and r_tee["applied_overrides"]["settings"] == {}
            and r_tee["thumbnail_bytes"] > 0
            and tee_ext is not None
            and len(tee_ext[2]) == r_tee["thumbnail_bytes"]
            and tee_png_ok
            and r_tee["gcode_check"]["ok"] is True
            and tee_chk
            and tee_chk["ok"] is True,
            tee_png_msg if not tee_png_ok else (why_tee or why_tee_chk or r_tee),
        )

    prep_oh_out = os.path.join(d, "prep_overhang.gcode")
    r_poh, why_poh = s.tool("prepare_print", models=[floating_stl], auto_orient=False, output=prep_oh_out)
    check(
        "prepare_print floating_stl with auto_orient=False enables supports and records decision",
        r_poh
        and r_poh.get("dry_run") is False
        and r_poh["applied_overrides"]["settings"].get("enable_support") is True
        and any(dec.get("step") == "supports" and dec.get("action") == "enabled" for dec in r_poh.get("decisions", []))
        and r_poh["gcode_check"]["ok"] is True
        and os.path.exists(prep_oh_out),
        why_poh or r_poh,
    )

    prep_tall_stl = os.path.join(d, "prep_tall.stl")
    write_boxes_stl(prep_tall_stl, [(0, 0, 0, 6, 6, 30)])
    r_ptall, why_ptall = s.tool("prepare_print", models=[prep_tall_stl], auto_orient=False)
    check(
        "prepare_print tall skinny STL with auto_orient=False enables outer_only brim",
        r_ptall
        and r_ptall.get("dry_run") is True
        and r_ptall.get("file") is None
        and r_ptall["applied_overrides"]["settings"].get("brim_type") == "outer_only"
        and any(dec.get("step") == "brim" and dec.get("action") == "enabled" for dec in r_ptall.get("decisions", []))
        and r_ptall["gcode_check"]["ok"] is True,
        why_ptall or r_ptall,
    )

    dry_before = set(os.listdir(d))
    res_prep_prev = s.tool_raw("prepare_print", models=[model], return_preview=True)
    sc_prep_prev = res_prep_prev.get("structuredContent") if not res_prep_prev.get("isError") else None
    prep_prev_content = res_prep_prev.get("content", [])
    pp_png_ok, pp_png_msg = (False, "missing image block")
    if len(prep_prev_content) == 2 and prep_prev_content[1].get("type") == "image":
        pp_png_ok, pp_png_msg = validate_png(base64.b64decode(prep_prev_content[1]["data"], validate=True), exp_w=640, exp_h=480)
    check(
        "prepare_print dry-run with return_preview=True returns text + valid 640x480 PNG and writes nothing",
        not res_prep_prev.get("isError")
        and sc_prep_prev
        and sc_prep_prev.get("dry_run") is True
        and sc_prep_prev.get("file") is None
        and sc_prep_prev.get("gcode_check", {}).get("ok") is True
        and len(prep_prev_content) == 2
        and prep_prev_content[0].get("type") == "text"
        and json.loads(prep_prev_content[0]["text"]) == sc_prep_prev
        and prep_prev_content[1].get("type") == "image"
        and prep_prev_content[1].get("mimeType") == "image/png"
        and pp_png_ok
        and set(os.listdir(d)) == dry_before,
        pp_png_msg if not pp_png_ok else res_prep_prev,
    )

    fit_cube_stl = os.path.join(d, "fit_cube20.stl")
    write_boxes_stl(fit_cube_stl, [(0, 0, 0, 20, 20, 20)])
    fit_out = os.path.join(d, "prep_fit.gcode")
    r_fit, why_fit = s.tool("prepare_print", models=[fit_cube_stl], scale=15, fit_bed=True, auto_orient=False, output=fit_out, thumbnail=False)
    check(
        "prepare_print fit_bed=True scales oversized model to fit bed and verifies G-code",
        r_fit
        and r_fit["before"]["fits_bed"] is False
        and r_fit["after"]["fits_bed"] is True
        and r_fit["applied_overrides"]["scale"] < 15
        and any(dec.get("step") == "fit_bed" and dec.get("action") == "scaled" for dec in r_fit.get("decisions", []))
        and r_fit["gcode_check"]["ok"] is True
        and "thumbnail_bytes" not in r_fit,
        why_fit or r_fit,
    )

    r_p_obj_fit, why_p_obj_fit = s.tool("prepare_print", objects=[{"path": model}], fit_bed=True)
    check("prepare_print refuses objects + fit_bed=True", r_p_obj_fit is None and "fit_bed" in why_p_obj_fit, r_p_obj_fit or why_p_obj_fit)
    r_p_ow, why_p_ow = s.tool("prepare_print", models=[floating_stl], auto_orient=False, output=prep_oh_out)
    check("prepare_print refuses overwrite without overwrite=True", r_p_ow is None and "exists already" in why_p_ow, r_p_ow or why_p_ow)
    r_p_ext, why_p_ext = s.tool("prepare_print", models=[model], output="bad_prep.txt")
    check("prepare_print refuses bad output extension", r_p_ext is None and "has to end in" in why_p_ext, r_p_ext or why_p_ext)

    cli_prep_out = os.path.join(d, "cli_prep.gcode")
    p_cprep = cli("prepare", tee_or_model, "-o", cli_prep_out, "--json")
    j_cprep = json.loads(p_cprep.stdout) if p_cprep.returncode == 0 else None
    cprep_ext, cprep_ext_msg = extract_gcode_thumbnail(pathlib.Path(cli_prep_out).read_text()) if j_cprep and os.path.exists(cli_prep_out) else (None, p_cprep.stderr or p_cprep.stdout)
    cprep_png_ok, cprep_png_msg = validate_png(cprep_ext[2], exp_w=300, exp_h=300) if cprep_ext else (False, cprep_ext_msg)
    check(
        "cli prepare -o --json writes thumbnailed verified G-code",
        p_cprep.returncode == 0
        and j_cprep
        and j_cprep.get("dry_run") is False
        and os.path.samefile(j_cprep["file"], cli_prep_out)
        and j_cprep.get("gcode_check", {}).get("ok") is True
        and j_cprep.get("thumbnail_bytes", 0) > 0
        and cprep_png_ok,
        cprep_png_msg if not cprep_png_ok else (p_cprep.stderr or p_cprep.stdout),
    )

    p_cprep_dry = cli("prepare", model, "--json")
    j_cprep_dry = json.loads(p_cprep_dry.stdout) if p_cprep_dry.returncode == 0 else None
    check(
        "cli prepare dry-run --json returns dry_run=true, file=null, and valid JSON",
        p_cprep_dry.returncode == 0
        and j_cprep_dry
        and j_cprep_dry.get("dry_run") is True
        and j_cprep_dry.get("file") is None
        and j_cprep_dry.get("gcode_check", {}).get("ok") is True,
        p_cprep_dry.stderr or p_cprep_dry.stdout,
    )

    rc, err = s.close()
    check("it ends when the input closes, with nothing on stderr", rc == 0 and err == b"")
    print("all passed" if not failed else "%d failed" % failed)
    return failed > 0


sys.exit(main())
