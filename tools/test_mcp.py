"""Tests `makoslicer mcp` from the outside: python3 tools/test_mcp.py ./makoslicer MODEL.stl"""
import json, os, pathlib, shutil, subprocess, sys, tempfile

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

    def tool(self, name, **args):
        r = self.ask("tools/call", {"name": name, "arguments": args})["result"]
        if r.get("isError"):
            return None, r["content"][0]["text"]
        assert json.loads(r["content"][0]["text"]) == r["structuredContent"]
        return r["structuredContent"], ""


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
    check("seven tools in order", [t["name"] for t in old["tools"]] == ["slice", "compare_settings", "list_settings", "model_info", "check_gcode", "calibrate", "convert_model"])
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

    s.p.stdin.close()
    check("it ends when the input closes, with nothing on stderr", s.p.wait(5) == 0 and s.p.stderr.read() == b"")
    print("all passed" if not failed else "%d failed" % failed)
    return failed > 0


sys.exit(main())
