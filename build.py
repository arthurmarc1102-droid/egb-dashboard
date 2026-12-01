"""Assemble the single-file page: src/index.html + src/style.css + src/app.js (with src/home.js, src/lab.js, src/options.js, src/inflation.js, src/stir.js, src/eurosystem.js, src/world.js and src/bonds.js) -> index.html"""
import pathlib, sys
src = pathlib.Path(__file__).parent / "src"
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "index.html")
html = (src / "index.html").read_text()
html = html.replace("/*__CSS__*/", (src / "style.css").read_text()).replace("/*__JS__*/", (src / "app.js").read_text().replace("/*__HOME__*/", (src / "home.js").read_text()).replace("/*__LAB__*/", (src / "lab.js").read_text())
                    .replace("/*__OPTIONS__*/", (src / "options.js").read_text())
                    .replace("/*__INFLATION__*/", (src / "inflation.js").read_text())
                    .replace("/*__STIR__*/", (src / "stir.js").read_text())
                    .replace("/*__EUROSYSTEM__*/", (src / "eurosystem.js").read_text())
                    .replace("/*__WORLD__*/", (src / "world.js").read_text())
                    .replace("/*__BONDS__*/", (src / "bonds.js").read_text()))
out.write_text(html)
print("built", out, len(html), "bytes")
