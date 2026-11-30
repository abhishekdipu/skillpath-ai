"""Render report/diagrams/*.mmd (Mermaid sources) to standalone SVGs with headless Chrome.

    make diagrams        # or: python3 scripts/render_diagrams.py
Set CHROME=/path/to/chrome if Google Chrome is not in the default macOS location.
Mermaid is loaded from cdn.jsdelivr.net (pinned 10.9.1), so this needs network access.
"""

from __future__ import annotations

import html
import os
import re
import subprocess
import sys
import tempfile
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIAGRAMS = ROOT / "report" / "diagrams"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


def main() -> int:
    sources = sorted(DIAGRAMS.glob("*.mmd"))
    blocks = "".join(f'<div class="d" id="{p.stem}"><pre class="mermaid">{html.escape(p.read_text())}</pre></div>'
                     for p in sources)
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script></head><body>{blocks}
<script>mermaid.initialize({{startOnLoad:false, theme:"default"}});
mermaid.run({{querySelector:".mermaid"}}).then(()=>document.body.setAttribute("data-done","1"));</script></body></html>"""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "render.html"
        src.write_text(page)
        dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--virtual-time-budget=15000", "--dump-dom",
                              src.as_uri()], capture_output=True, text=True, check=True).stdout
    if 'data-done="1"' not in dom:
        print("mermaid did not finish rendering (network?)", file=sys.stderr)
        return 1
    failed = 0
    for m in re.finditer(r'<div class="d" id="([^"]+)">(.*?)</div>\s*(?=<div class="d"|<script)', dom, re.S):
        name, svg = m.group(1), re.search(r"<svg.*</svg>", m.group(2), re.S).group(0)
        if "Syntax error in text" in svg:
            print(f"✗ {name}: Mermaid syntax error", file=sys.stderr)
            failed += 1
            continue
        svg = re.sub(r"<br\s*>", "<br/>", svg)                      # HTML void tags -> XML
        if 'xmlns="http://www.w3.org/2000/svg"' not in svg[:400]:
            svg = svg.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
        xml.dom.minidom.parseString(svg.encode())                     # must be well-formed standalone SVG
        (DIAGRAMS / f"{name}.svg").write_text(svg)
        print(f"✓ {name}.svg")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
