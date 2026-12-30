"""The page against the real engine, through mock.mjs --proxy.

Start the engine first:  mako_ui serve shark.stl --port 7380
Run: python3 app/web/test/real.py [--engine http://127.0.0.1:7380] [--models DIR] [--shots DIR]
"""
import statistics
import sys

from playwright.sync_api import sync_playwright

from common import GL, drop, idle, mock, slide, until


def option(name, fallback):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else fallback


ENGINE = option("--engine", "http://127.0.0.1:7380")
MODELS = option("--models", "/tmp/models")
SHOTS = option("--shots", "/tmp/shots")
PORT = 8780


def new_page(browser, **kw):
    page = browser.new_page(**kw)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") and "GPU stall" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/")
    idle(page)
    return page, errors


def open_model(page, name):
    page.set_input_files("#file", f"{MODELS}/{name}.stl")
    until(page, f"mako.app.model.name.startsWith('{name}') && mako.app.slice", 300)
    idle(page)


def latency(page, values):
    """Median times of single changes of the infill density, in ms from the input event."""
    page.evaluate("mako.app.measure = true")
    rows = []
    for v in values:
        page.evaluate("mako.app.latencies.length = 0")
        slide(page, "sparse_infill_density", [v])
        until(page, "mako.app.latencies.length")
        rows.append(page.evaluate("""(() => { const f = mako.app.latencies[0]
            return { answer: f.answered - f.input, page: f.shown - f.answered, gpu: f.drawn - f.shown,
                     total: f.drawn - f.input, engine: f.engine, segments: f.segments } })()"""))
        idle(page)
    page.evaluate("mako.app.measure = false")
    return {k: statistics.median(r[k] for r in rows) for k in rows[0]}


def halfway(page):
    page.focus("#thumb-to")
    half = page.evaluate("mako.app.slice.layers.length >> 1")
    page.keyboard.press("End")
    while page.evaluate("mako.app.to") > half + 9:
        page.keyboard.press("PageDown")
    page.evaluate("document.activeElement.blur()")
    idle(page)


def main():
    server = mock(PORT, "--proxy", ENGINE)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GL)
            page, errors = new_page(browser, viewport={"width": 1280, "height": 800}, color_scheme="light")
            for name in ["shark", "gear", "calib", "vase", "bumpy1m"]:
                open_model(page, name)
                t = latency(page, [20, 25, 30, 22, 18])
                before = page.evaluate("mako.app.counters.sent")
                slide(page, "sparse_infill_density", list(range(16, 41)), 20)
                idle(page)
                sent = page.evaluate("mako.app.counters.sent") - before
                assert page.evaluate("mako.app.edits.sparse_infill_density") == "40%"
                print(f"{name}: {t['segments']:.0f} segments; input to drawn {t['total']:.0f} ms "
                      f"(answer {t['answer']:.0f}, engine {t['engine']:.0f}, page {t['page']:.1f}, "
                      f"software GPU {t['gpu']:.0f}); drag of 25 steps: {sent} requests; "
                      f"warnings {page.locator('#warnings li').count()}; time {page.text_content('#st-time')}")
                page.screenshot(path=f"{SHOTS}/real-{name}.png")
                if name == "gear":
                    halfway(page)
                    page.screenshot(path=f"{SHOTS}/real-gear-cut.png")
                page.click("#reset-all") if page.is_visible("#reset-all") else None
                idle(page)
                assert page.is_hidden("#error"), page.text_content("#error")

            open_model(page, "shark")
            page.screenshot(path=f"{SHOTS}/real-shark-light.png")
            page.emulate_media(color_scheme="dark")
            idle(page)
            page.screenshot(path=f"{SHOTS}/real-shark-dark.png")

            # Every curated setting that exists, each choice of each list: the engine must take them.
            refused = page.evaluate("""(async () => {
                const bad = []
                for (const key of ['sparse_infill_pattern', 'seam_position', 'ironing_type', 'fuzzy_skin', 'brim_type', 'support_type',
                                   'enable_support', 'spiral_mode', 'adaptive_layer_height']) {
                    const k = mako.app.keys.get(key)
                    for (const v of k.choices.length ? k.choices : ['1']) {
                        const r = await fetch('/api/slice', { method: 'POST', body: JSON.stringify({ settings: { [key]: v } }) })
                        if (!r.ok) bad.push(`${key}=${v}: ${(await r.json()).error}`)
                        else await r.arrayBuffer()
                    }
                }
                return bad })()""")
            print("choices refused by the engine:", refused)
            # Those requests were not the page's own, so it has to take the sequence up again.
            page.reload()
            idle(page)
            errors.clear()

            page.click(".model > summary")
            page.click('button[aria-label="Turn 90 degrees about Z"]')
            idle(page)
            size = page.text_content("#model-info")
            page.fill("#place-copies", "2")
            page.press("#place-copies", "Enter")
            until(page, "mako.app.placed.copies === 2")
            idle(page)
            print("placed:", size.strip(), "->", page.text_content("#model-info").strip())
            page.fill("#place-scale", "900")
            page.press("#place-scale", "Enter")
            until(page, "!document.querySelector('#notice').hidden")
            print("refused:", page.text_content("#notice"))
            page.click("#place-reset")
            idle(page)

            with page.expect_download() as got:
                page.click("#export")
            gcode = open(got.value.path(), "rb").read()
            assert gcode.count(b"\nG1") > 1000
            with page.expect_download() as got:
                page.click("#save-profile")
            saved = open(got.value.path(), "rb").read()
            drop(page, "saved.json", saved)
            until(page, "!document.querySelector('#profile-report').hidden")
            idle(page)
            print("saved profile loaded back:", page.text_content("#profile-summary"))
            drop(page, "orca.json", b'{"type":"process","name":"x","wall_loops":"3","sparse_infill_density":"21%","no_such_key":"1"}')
            until(page, "document.querySelector('#profile-summary').textContent.startsWith('2 ')")
            idle(page)
            print("dropped profile:", page.text_content("#profile-summary"), "| walls", page.input_value("#c-wall_loops"),
                  "| infill", page.input_value("#c-sparse_infill_density"))
            assert not [e for e in errors if "400" not in e], errors

            phone, errors = new_page(browser, viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                     has_touch=True, is_mobile=True)
            phone.screenshot(path=f"{SHOTS}/real-phone.png")
            assert phone.evaluate("document.documentElement.scrollWidth") <= 390
            assert not errors, errors
            browser.close()
    finally:
        server.kill()
    print("real engine: ok")


main()
