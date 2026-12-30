"""Tests `makoslicer mcp` from the outside: python3 tools/test_mcp.py ./makoslicer MODEL.stl"""
import json, os, pathlib, subprocess, sys, tempfile

mako, model = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
failed = 0
META = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


def check(what, ok, got=""):
    global failed
    failed += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else "  got: %s" % str(got)[:400]))


class Server:
    def __init__(self, cwd):
        self.p = subprocess.Popen([mako, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd)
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
    check("five tools", [t["name"] for t in old["tools"]] == ["slice", "compare_settings", "list_settings", "model_info", "check_gcode"])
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
    r, why = s.tool("list_settings")
    check("list_settings gives categories and printers", r and len(r["categories"]) > 3 and r["printers"], why)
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
    r, why = s.tool("compare_settings", models=[model], variants=v)
    rows = r["variants"] if r else []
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
    s.p.stdin.close()
    check("it ends when the input closes, with nothing on stderr", s.p.wait(5) == 0 and s.p.stderr.read() == b"")
    print("all passed" if not failed else "%d failed" % failed)
    return failed > 0


sys.exit(main())
