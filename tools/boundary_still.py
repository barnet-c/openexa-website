# -*- coding: utf-8 -*-
"""The still of Home's security drawing: site/assets/img/boundary.svg, shown where boundary.js does not run (no
JavaScript, no canvas). Same geometry as assets/js/boundary.js: the agents at the centre, 01-03 dotted, the Council's ring
of checks, the boundary, 05-08 solid with their fixed paths, the record around them all. Schematic.
Run: python -X utf8 tools/boundary_still.py"""
import math, os
from paths import SITE

R_GLOBE, R_IN, R_COUNCIL, R_BOUND, R_OUT, R_CHAIN, R_FIT = 0.235, [0.31, 0.375, 0.44], 0.515, 0.6, [0.685, 0.765, 0.845, 0.925], 1.02, 1.1
SPOKES, SLOTS, HEAD = 48, 132, math.radians(-57)
INK, GREEN, RED, PAPER, PLATE = "#0E1512", "#1E7A5A", "#B4443C", "#F5F2EC", "#E2DDD1"
W = 640; C = W / 2; S = C / R_FIT
f = lambda v: ("%.1f" % v).rstrip("0").rstrip(".")
def pt(r, a): return C + math.cos(a) * r * S, C + math.sin(a) * r * S
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {W}" fill="none">', f'<rect width="{W}" height="{W}" fill="{PLATE}"/>',
       f'<circle cx="{f(C)}" cy="{f(C)}" r="{f(R_BOUND * S)}" fill="{PAPER}" fill-opacity=".62"/>']
d = "".join("M%s %sL%s %s" % (*map(f, pt(R_BOUND, k * math.tau / SPOKES)), *map(f, pt(R_OUT[3], k * math.tau / SPOKES))) for k in range(SPOKES))
out.append(f'<path d="{d}" stroke="{INK}" stroke-opacity=".06"/>')
for r in R_OUT: out.append(f'<circle cx="{f(C)}" cy="{f(C)}" r="{f(r * S)}" stroke="{INK}" stroke-opacity=".46"/>')
for r in R_IN: out.append(f'<circle cx="{f(C)}" cy="{f(C)}" r="{f(r * S)}" stroke="{INK}" stroke-opacity=".5" stroke-width="1.15" stroke-linecap="round" stroke-dasharray="1.5 4.5"/>')
d = "".join("M%s %sL%s %s" % (*map(f, pt(R_COUNCIL - .014, k * math.tau / 210)), *map(f, pt(R_COUNCIL + .014, k * math.tau / 210))) for k in range(210))
out.append(f'<path d="{d}" stroke="{INK}" stroke-opacity=".5"/>')
out.append(f'<circle cx="{f(C)}" cy="{f(C)}" r="{f(R_BOUND * S)}" stroke="{GREEN}" stroke-width="2"/>')
# the record: 120 entries, about one in five a logged rejection
seed = 20261215
def rnd():
    global seed
    seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF; return seed / 4294967296
a0, a1 = pt(R_CHAIN, HEAD - (SLOTS - 10) * math.tau / SLOTS), pt(R_CHAIN, HEAD)
out.append(f'<path d="M{f(a0[0])} {f(a0[1])}A{f(R_CHAIN * S)} {f(R_CHAIN * S)} 0 1 1 {f(a1[0])} {f(a1[1])}" stroke="{INK}" stroke-opacity=".4"/>')
ok, rej = [], []
for j in range(120):
    x, y = pt(R_CHAIN, HEAD - j * math.tau / SLOTS)
    (rej if rnd() < .22 else ok).append(f'M{f(x - 1.9)} {f(y - 1.9)}h3.8v3.8h-3.8z')
out.append(f'<path d="{"".join(ok)}" fill="{INK}" fill-opacity=".82"/>')
out.append(f'<path d="{"".join(rej)}" fill="{PLATE}" stroke="{RED}" stroke-width="1.1"/>')
# the agents
n, bins = 420, [[], [], [], []]
for i in range(n):
    y = 1 - (i + .5) / n * 2; r = math.sqrt(1 - y * y); th = i * 2.399963229728653 + .6
    x, z = math.cos(th) * r, math.sin(th) * r
    y1, z2 = y * math.cos(.38) - z * math.sin(.38), y * math.sin(.38) + z * math.cos(.38)
    bins[min(3, int((z2 + 1) / 2 * 4))].append(f'M{f(C + x * R_GLOBE * S)} {f(C + y1 * R_GLOBE * S)}h0')
for k, b in enumerate(bins):  # four depths: far points small and faint, near points large and dark
    dp = (k + .5) / 4
    out.append(f'<path d="{"".join(b)}" stroke="{INK}" stroke-opacity="{.16 + .7 * dp:.2f}" stroke-width="{f(3.6 * (.55 + .6 * dp))}" stroke-linecap="round"/>')
# proposals on their way, one rejection at the Council, three actions on their paths
for r, deg in ((.33, 200), (.40, 95), (.47, 330), (.36, 20), (.49, 250), (.43, 150)):
    x, y = pt(r, math.radians(deg)); out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="3.2" fill="{PAPER}" stroke="{INK}" stroke-width="1.4"/>')
x, y = pt(R_COUNCIL, math.radians(-38))
out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="3.6" fill="{PAPER}" stroke="{RED}" stroke-width="1.5"/><path d="M{f(x - 1.7)} {f(y - 1.7)}l3.4 3.4M{f(x + 1.7)} {f(y - 1.7)}l-3.4 3.4" stroke="{RED}" stroke-width="1.5"/>')
for r, k in ((.74, 4), (.88, 15), (.8, 31)):
    a = k * math.tau / SPOKES; b0, p = pt(R_BOUND, a), pt(r, a)
    out.append(f'<path d="M{f(b0[0])} {f(b0[1])}L{f(p[0])} {f(p[1])}" stroke="{GREEN}" stroke-opacity=".55" stroke-width="1.25"/><rect x="{f(p[0] - 3)}" y="{f(p[1] - 3)}" width="6" height="6" fill="{GREEN}"/>')
# the layers by number, on the radius that stands straight up
# no words in the still: an <img> cannot use the site's typefaces, and the layers are named in the text under the drawing
out.append("</svg>")
p = os.path.join(str(SITE), "assets", "img", "boundary.svg")
open(p, "w", encoding="utf-8", newline="\n").write("".join(out) + "\n")
print("wrote", p, os.path.getsize(p), "bytes")
