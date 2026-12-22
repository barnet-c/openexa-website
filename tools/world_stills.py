"""Stills of the Home's night room, taken from the running page with the real GPU: the first screen's poster (what is
shown until the world draws, and without WebGL) and one still for each of the five steps (the list without JavaScript).

    python -X utf8 tools/serve.py 8191   (in another shell)
    python -X utf8 tools/world_stills.py [port]

Writes site/assets/img/world/poster-1440.webp, poster-780.webp, beat-1.webp ... beat-5.webp. The canvas alone is saved
(no page text), at a fixed moment of the world's clock, so a rebuild gives the same pictures.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8191'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'img' / 'world'
OUT.mkdir(parents=True, exist_ok=True)
T = 31.15         # a moment when each step shows its event: a proposal stopped at the shut doors, the followed one in the court, a press that has run, a changed entry
T0 = 8.7          # the poster is the room's own first frame (world.js, T0): the doors shut on a stopped proposal, the ranks waiting; live, they part for the next one

def shots(p, vp, dsf, mobile, jobs):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load')
    pg.wait_for_function('() => !!window.__nw && document.querySelector("[data-world]").classList.contains("is-on")', timeout=20000)
    time.sleep(2.0)                                   # the hall's textures and the prints
    for name, s, q in jobs:
        pg.evaluate('(v) => { window.__nw.poster = v; }', name.startswith('poster'))
        # snap() draws and reads in one task (toDataURL after a later frame would be empty)
        url = pg.evaluate('([s, t, q]) => { window.__nw.frozen = true; window.__nw.snap(s, t); return document.querySelector(".nw-cv").toDataURL("image/webp", q); }', [s, T0 if name.startswith('poster') else T, q])
        (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1]))
        print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shots(p, {'width': 1440, 'height': 900}, 1, False, [('poster-1440.webp', 0, 0.74)] + [(f'beat-{i}.webp', i, 0.72) for i in range(1, 6)])
    shots(p, {'width': 390, 'height': 844}, 2, True, [('poster-780.webp', 0, 0.66)])
