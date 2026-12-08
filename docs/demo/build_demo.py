#!/usr/bin/env python3
"""Builds docs/demo/index.html: the real dashboard (dashboard_src/dashboard.html) with the simulated bench on top.
    python3 docs/demo/build_demo.py [path/to/dashboard.html]"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent.parent / "dashboard_src" / "dashboard.html"
page = src.read_text()
band = (HERE / "sim_band.html").read_text()
sim = (HERE / "sim.js").read_text()

def once(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)

page = once(page, "<title>Mesh Barista Console</title>",
            '<title>Mesh Barista Simulated Demo</title>\n<meta name="claude:search" content="An interactive simulated demo of '
            'Mesh Barista, a three-node ESP32 drink-pouring system. The real web dashboard runs against a browser simulation of '
            'the nodes: order drinks, pour, unplug nodes, split the radio mesh and watch the safe-state logic react. '
            'A drawing of the reservoirs, cup and boards sits above a guided ten-step demo.">')
page = once(page, '<div class="wrap">', band + '\n<div class="wrap">')
page = once(page, "<script>\n\"use strict\";", "<script>\n" + sim + "\n</script>\n<script>\n\"use strict\";")
(HERE / "index.html").write_text(page)
print("wrote", HERE / "index.html", len(page), "bytes")
