"""What the browser tests share: starting the server and waiting for the page to settle."""
import os
import subprocess
import time
import urllib.request

WEB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GL = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def answers(port, proc):
    for _ in range(200):
        try:
            LOCAL.open(f"http://127.0.0.1:{port}/api/state", timeout=2)
            return proc
        except OSError:
            time.sleep(0.05)
    proc.kill()
    raise RuntimeError(f"nothing answers on port {port}")


def mock(port, *extra):
    cmd = ["node", os.path.join(WEB, "mock.mjs"), "--port", str(port), *extra]
    return answers(port, subprocess.Popen(cmd, stdout=subprocess.DEVNULL))


def until(page, condition, timeout=120):
    """Polls with evaluate: the page's security policy forbids wait_for_function."""
    end = time.time() + timeout
    while not page.evaluate(f"!!({condition})"):
        if time.time() > end:
            raise TimeoutError(condition)
        time.sleep(0.02)


def idle(page):
    until(page, "window.mako && mako.app.slice && !mako.app.inflight && !mako.app.jobs.length "
                "&& !mako.app.placeDirty && mako.app.sentRev === mako.app.rev")
    page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")


def open_page(browser, port, **kw):
    page = browser.new_page(**kw)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type in ("error", "warning") and "GPU stall" not in m.text else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{port}/")
    idle(page)
    return page, errors


def slide(page, key, values, pause=15):
    """Sets a slider to each value in turn and lets go, as a drag does."""
    page.evaluate("""async ([key, values, pause]) => {
        const input = document.querySelector(`#common input[type=range][data-key="${key}"]`)
        for (const v of values) {
            input.value = v
            input.dispatchEvent(new Event('input', { bubbles: true }))
            await new Promise(r => setTimeout(r, pause))
        }
        input.dispatchEvent(new Event('change', { bubbles: true }))
    }""", [key, values, pause])


def drop(page, name, data):
    """A file dragged in and dropped, with a real DataTransfer."""
    page.evaluate("""([name, data]) => {
        const transfer = new DataTransfer()
        transfer.items.add(new File([new Uint8Array(data)], name))
        for (const type of ['dragenter', 'dragover', 'drop'])
            document.body.dispatchEvent(new DragEvent(type, { dataTransfer: transfer, bubbles: true, cancelable: true }))
    }""", [name, list(data)])


def camera(page):
    return page.evaluate("({ ...mako.viewer.camera, target: [...mako.viewer.camera.target] })")
