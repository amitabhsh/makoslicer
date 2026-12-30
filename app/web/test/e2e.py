"""Browser tests of the live preview against mock.mjs.

Run: python3 app/web/test/e2e.py [--shots DIR] [--bench]
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

from common import GL, camera, drop, idle, mock, open_page, slide, until

SHOTS = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else "/tmp/shots"


def test_coalescing(browser, port):
    page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800})
    log = []
    open_now = []
    most = [0]

    def on_request(r):
        if r.url.endswith("/api/slice"):
            log.append(json.loads(r.post_data))
            open_now.append(r)
            most[0] = max(most[0], len(open_now))

    page.on("request", on_request)
    page.on("requestfinished", lambda r: open_now.remove(r) if r in open_now else None)
    values = list(range(16, 61))
    slide(page, "sparse_infill_density", values)
    idle(page)
    assert most[0] == 1, f"{most[0]} requests at once"
    assert 1 < len(log) < len(values) / 2, f"{len(log)} requests for {len(values)} inputs"
    assert log[-1]["settings"] == {"sparse_infill_density": "60%"}, log[-1]
    assert page.input_value("#c-sparse_infill_density") == "60"
    print(f"coalescing: {len(values)} inputs, {len(log)} requests, at most 1 at once, last one sent 60 %")

    page.click('#common .row[data-key="sparse_infill_density"] .reset')
    idle(page)
    assert log[-1]["settings"] == {}, log[-1]
    assert page.text_content("#changed-count") == "No changes"
    assert not errors, errors
    page.close()


def test_layers_colours_errors(browser, port):
    page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800}, color_scheme="light")
    total = page.evaluate("mako.app.slice.layers.length")
    drawn_all = page.evaluate("mako.viewer.info.drawn")
    assert drawn_all == page.evaluate("mako.app.slice.segments")

    page.focus("#thumb-to")
    for _ in range(3):
        page.keyboard.press("PageDown")
    idle(page)
    assert page.evaluate("mako.app.to") == total - 31
    z = page.evaluate("mako.app.slice.layers[mako.app.to].z")
    assert page.evaluate("mako.viewer.info.drawn") < drawn_all
    slide(page, "layer_height", [0.24])
    idle(page)
    now = page.evaluate("mako.app.slice.layers[mako.app.to].z")
    assert abs(now - z) <= 0.13, (z, now)
    assert page.evaluate("mako.app.slice.layers.length") < total

    page.fill("#moves", "300")
    idle(page)
    assert page.text_content("#moves-out").split()[0] != page.text_content("#moves-out").split()[-1]
    page.fill("#moves", "1000")

    for mode in "12340":
        page.select_option("#colour-by", mode)
        idle(page)
        assert page.is_visible("#ramp") == (mode in "123")
    before = page.screenshot()
    page.click("#roles label:has-text('Outer wall')")
    idle(page)
    assert page.screenshot() != before, "hiding a line type changed nothing"
    page.click("#roles label:has-text('Outer wall')")

    slide(page, "layer_height", [0.32])
    idle(page)
    page.fill("#c-layer_height", "0.5")
    until(page, "!document.querySelector('#error').hidden")
    assert "nozzle_diameter" in page.text_content("#error")
    assert page.is_disabled("#export")
    assert page.evaluate("mako.app.slice !== null"), "the last good print stays"
    page.screenshot(path=f"{SHOTS}/desktop-refused.png")
    page.click("#reset-all")
    idle(page)
    assert page.is_hidden("#error") and page.is_enabled("#export")
    with page.expect_download() as got:
        page.click("#export")
    assert got.value.suggested_filename.endswith(".gcode")

    page.click("#all > summary")
    page.fill("#search", "start gcode")
    until(page, "document.querySelector('#all-list .row')")
    found = page.locator("#all-list .row:visible").evaluate_all("e=>e.map(x=>x.dataset.key)")
    assert found == ["machine_start_gcode"], (found, page.input_value("#search"), page.evaluate("document.querySelector('#all').open"), errors)
    page.set_input_files("#file", files=[{"name": "bracket.stl", "mimeType": "model/stl", "buffer": b"solid x"}])
    until(page, "mako.app.model.name === 'bracket.stl'")
    idle(page)
    assert "bracket.stl" in page.text_content("#model-info")
    # A refused upload is a 400, which the browser logs by itself.
    unexpected = [e for e in errors if "400" not in e]
    assert not unexpected, unexpected
    print("layers, moves, colours, legend, refusal, export, search, open: ok")
    page.close()


def test_history_model_profile(browser, port):
    page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800})
    edits = lambda: page.evaluate("mako.app.edits")
    assert page.is_visible("#warnings") and "in the air" in page.text_content("#warnings")

    slide(page, "sparse_infill_density", [20, 30, 40])
    idle(page)
    slide(page, "wall_loops", [3, 4])
    idle(page)
    page.keyboard.press("Control+z")
    idle(page)
    assert edits() == {"sparse_infill_density": "40%"}, edits()
    page.keyboard.press("Control+z")
    idle(page)
    assert edits() == {}, "a whole drag is one step"
    page.keyboard.press("Control+Shift+z")
    page.keyboard.press("Control+Shift+z")
    idle(page)
    assert edits() == {"sparse_infill_density": "40%", "wall_loops": "4"}, edits()
    page.check("#common #c-enable_support")
    idle(page)
    assert edits()["enable_support"] == "1" and page.is_hidden("#warnings")

    page.click(".model > summary")
    page.click('button[aria-label="Turn 90 degrees about Z"]')
    idle(page)
    assert page.evaluate("mako.app.placed.z") == 90
    page.fill("#place-scale", "150")
    page.press("#place-scale", "Enter")
    idle(page)
    assert "150 %" in page.text_content("#model-summary")
    page.fill("#place-scale", "900")
    page.press("#place-scale", "Enter")
    until(page, "!document.querySelector('#notice').hidden")
    assert "does not fit" in page.text_content("#notice")
    assert page.input_value("#place-scale") == "150", "a refused placement is taken back"
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Control+z")
    idle(page)
    assert page.evaluate("mako.app.placed.scale") == 100
    page.click("#place-reset")
    idle(page)
    assert page.evaluate("mako.app.placed.z") == 0

    drop(page, "my.json", json.dumps({"wall_loops": "5", "unknown_a": 1, "unknown_b": 2}).encode())
    until(page, "!document.querySelector('#profile-report').hidden")
    idle(page)
    assert page.text_content("#profile-summary") == "1 settings read, 2 not supported"
    assert page.input_value("#c-wall_loops") == "5" and "wall_loops" not in edits()
    page.click("#profile-summary")
    assert page.locator("#profile-ignored li").count() == 2
    with page.expect_download() as got:
        page.click("#save-profile")
    assert got.value.suggested_filename.endswith("-profile.json")

    drop(page, "dropped.stl", b"solid x")
    until(page, "mako.app.model.name === 'dropped.stl'")
    idle(page)
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("?")
    assert page.is_visible("#help")
    page.keyboard.press("Escape")
    assert page.is_hidden("#help")
    assert not [e for e in errors if "400" not in e], errors
    print("warnings, undo and redo, placement, profile, drop, shortcuts: ok")
    page.close()


def test_pointer(browser, port):
    page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800})
    box = page.locator("#gl").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    before = camera(page)
    page.mouse.wheel(0, 120)
    page.wait_for_timeout(100)
    after = camera(page)
    assert after["distance"] > before["distance"] and after["target"] == before["target"], "a mouse wheel zooms"

    wheel = """o => document.querySelector('#gl').dispatchEvent(new WheelEvent('wheel', { bubbles: true, cancelable: true, ...o }))"""
    page.wait_for_timeout(300)
    before = camera(page)
    for _ in range(5):
        page.evaluate(wheel, {"deltaX": 6, "deltaY": 14})
    after = camera(page)
    assert after["distance"] == before["distance"] and after["target"] != before["target"], "a trackpad scroll pans"
    page.evaluate(wheel, {"deltaY": -8, "ctrlKey": True})
    assert camera(page)["distance"] < after["distance"], "a pinch on a trackpad zooms"

    before = camera(page)
    page.mouse.down()
    page.mouse.move(x, y - 400, steps=8)
    page.mouse.up()
    assert camera(page)["pitch"] < -0.5, "the camera goes below the bed"
    page.wait_for_timeout(100)
    assert page.evaluate("mako.viewer.info.under")
    page.screenshot(path=f"{SHOTS}/below.png")
    assert not errors, errors
    page.close()

    context = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    page = context.new_page()
    page.goto(f"http://127.0.0.1:{port}/")
    idle(page)
    touch = context.new_cdp_session(page)

    def gesture(*steps):
        for i, fingers in enumerate(steps):
            points = [{"x": a, "y": b, "id": n} for n, (a, b) in enumerate(fingers)]
            touch.send("Input.dispatchTouchEvent", {"type": "touchStart" if i == 0 else "touchMove", "touchPoints": points})
        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(100)

    before = camera(page)
    gesture(*[[(120 + i * 10, 330)] for i in range(10)])
    after = camera(page)
    assert after["yaw"] != before["yaw"] and after["distance"] == before["distance"], "one finger orbits"
    gesture(*[[(160 - i * 8, 330), (230 + i * 8, 330)] for i in range(10)])
    pinched = camera(page)
    assert pinched["distance"] < after["distance"] * 0.7, "spreading two fingers zooms in"
    gesture(*[[(150, 300 + i * 8), (240, 300 + i * 8)] for i in range(10)])
    moved = camera(page)
    assert moved["target"] != pinched["target"], "two fingers together pan"
    assert page.evaluate("scrollY") == 0
    print("wheel, trackpad, mouse drag below the bed, touch orbit, pinch and pan: ok")
    context.close()


def screenshots(browser, port):
    for scheme in ("light", "dark"):
        page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800}, color_scheme=scheme)
        page.screenshot(path=f"{SHOTS}/desktop-{scheme}.png")
        page.check("#common #c-enable_support")
        slide(page, "sparse_infill_density", [25])
        idle(page)
        page.focus("#thumb-to")
        for _ in range(8):
            page.keyboard.press("PageDown")
        page.evaluate("document.activeElement.blur()")
        idle(page)
        page.screenshot(path=f"{SHOTS}/desktop-{scheme}-cut.png")
        page.select_option("#colour-by", "1")
        page.check("#ghost")
        idle(page)
        page.screenshot(path=f"{SHOTS}/desktop-{scheme}-speed.png")
        assert not errors, errors
        page.close()
    for scheme in ("light", "dark"):
        page, errors = open_page(browser, port, viewport={"width": 390, "height": 844}, color_scheme=scheme,
                                 device_scale_factor=2, has_touch=True, is_mobile=True)
        page.screenshot(path=f"{SHOTS}/phone-{scheme}.png")
        assert page.evaluate("document.documentElement.scrollWidth") <= 390
        page.tap("#grip")
        idle(page)
        page.screenshot(path=f"{SHOTS}/phone-{scheme}-sheet.png")
        assert not errors, errors
        page.close()


def bench(browser, port):
    server = mock(port, "--segments", "1000000")
    try:
        page, errors = open_page(browser, port, viewport={"width": 1280, "height": 800})
        segments = page.evaluate("mako.app.slice.segments")
        frame = page.evaluate("mako.viewer.time(5)")
        page.screenshot(path=f"{SHOTS}/million.png")
        renderer = page.evaluate("""(() => { const gl = document.createElement('canvas').getContext('webgl2')
            const e = gl.getExtension('WEBGL_debug_renderer_info'); return gl.getParameter(e.UNMASKED_RENDERER_WEBGL) })()""")
        assert not errors, errors
        print(f"bench: {segments} segments, median frame {frame:.0f} ms on {renderer}")
    finally:
        server.kill()


def main():
    os.makedirs(SHOTS, exist_ok=True)
    server = mock(8765, "--delay", "60")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GL)
            test_coalescing(browser, 8765)
            test_layers_colours_errors(browser, 8765)
            test_pointer(browser, 8765)
            screenshots(browser, 8765)
            test_history_model_profile(browser, 8765)
            if "--bench" in sys.argv:
                bench(browser, 8766)
            browser.close()
    finally:
        server.kill()
    print("all tests passed, screenshots in", SHOTS)


main()
