"""Stills of the Trust page's Council chamber, taken from the running page with the real GPU: the first screen's
poster (what is shown until the room draws, without JavaScript and without WebGL), wide and portrait.

    python -X utf8 tools/serve.py 8204   (in another shell)
    python -X utf8 tools/room_trust_stills.py [port]

Writes site/assets/room-trust/poster-1440.webp and poster-780.webp. The canvas alone is saved (no page text), at the
moment of the room's clock at which the live room starts (room-trust.js: time = 7.9), so the poster is the first frame.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8204'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'room-trust'
T = 7.9

def shot(p, vp, dsf, mobile, name, q):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/trust.html', wait_until='load')
    pg.wait_for_function('() => !!window.__rt && document.querySelector("[data-room-trust]").classList.contains("is-on")', timeout=30000)
    time.sleep(2.0)                                   # the lightmaps and the prints
    # snap() draws and reads in one task (toDataURL after a later frame would be empty)
    url = pg.evaluate('([t, q]) => { window.__rt.frozen = true; return window.__rt.snap(0, t, q); }', [T, q])
    (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1]))
    print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shot(p, {'width': 1440, 'height': 900}, 1, False, 'poster-1440.webp', 0.74)
    shot(p, {'width': 390, 'height': 844}, 2, True, 'poster-780.webp', 0.66)
