"""Writes assets.blood from the files in web/, so that the program is one file."""
import pathlib, sys

here = pathlib.Path(__file__).parent
kinds = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8", "svg": "image/svg+xml"}
rows = []
for name in ["index.html", "app.js", "style.css"]:
    text = (here / "web" / name).read_text()
    lit = text.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "")
    rows.append(f'    ("/{name}", "{kinds[name.split(".")[-1]]}", "{lit}"),')
body = "/// Made by embed.py from web/. Do not edit.\nnamespace makoslicer\n\n/// Address, kind and content of each file of the preview.\npub const makoslicer.ASSETS: [(str, str, str); 3] = [\n" + "\n".join(rows) + "\n]\n"
target = here / "assets.blood"
if "--check" in sys.argv:
    sys.exit(0 if target.read_text() == body else "assets.blood is out of date: run python3 app/embed.py")
target.write_text(body)
