"""Stills of the Home's night room, taken from the running page with the real GPU: the first screen's poster (what is
shown until the world draws, and without WebGL) and one still for each of the five steps (the list without JavaScript).

    python -X utf8 tools/serve.py 8191   (in another shell)
    python -X utf8 tools/world_stills.py [port]

Writes site/assets/img/world/poster-1440.jpg, poster-780.jpg, beat-1.jpg ... beat-5.jpg. The canvas alone is saved
(no page text), at a fixed moment of the world's clock, so a rebuild gives the same pictures.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8191'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'img' / 'world'
OUT.mkdir(parents=True, exist_ok=True)
T = 9.4

def shots(p, vp, dsf, mobile, jobs):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/', wait_until='load')
    pg.wait_for_function('() => !!window.__nw && document.querySelector("[data-world]").classList.contains("is-on")', timeout=20000)
    time.sleep(2.0)                                   # the hall's textures and the prints
    for name, s, q in jobs:
        url = pg.evaluate('([s, t, q]) => { window.__nw.frozen = true; window.__nw.snap(s, t); return document.querySelector(".nw-cv").toDataURL("image/jpeg", q); }', [s, T, q])
        # toDataURL after a later frame would be empty: snap() draws and reads in one task
        url = pg.evaluate('([s, t, q]) => window.__nw.snap(s, t, q)', [s, T, q])
        (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1]))
        print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shots(p, {'width': 1440, 'height': 900}, 1, False, [('poster-1440.jpg', 0, 0.8)] + [(f'beat-{i}.jpg', i, 0.78) for i in range(1, 6)])
    shots(p, {'width': 390, 'height': 844}, 2, True, [('poster-780.jpg', 0, 0.78)])
