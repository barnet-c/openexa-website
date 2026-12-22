"""Security Architecture's still, taken from the running page with the real GPU: the building as the first screen stands
it, without the page's words. It is what paints first, and what stays where the room does not run (no JavaScript, no
WebGL, a software renderer, a window too short to pin).

    python -X utf8 tools/serve.py 8203   (in another shell)
    python -X utf8 tools/room_arch_stills.py [port]

Writes site/assets/room-arch/poster-1600.webp and poster-780.webp: the canvas alone, at a fixed moment of the room's
clock, so a rebuild gives the same pictures.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8203'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'room-arch'

def shot(p, vp, dsf, mobile, name, q):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/platform.html', wait_until='load')
    pg.wait_for_function('() => !!window.__ra && document.querySelector("[data-room-arch]").classList.contains("is-on")', timeout=20000)
    time.sleep(1.5)
    # snap() draws and reads in one task (toDataURL after a later frame would be empty)
    url = pg.evaluate('(q) => { const r = window.__ra; r.frozen = true; r.snap(0, 7); return document.querySelector(".ra-cv").toDataURL("image/webp", q); }', q)
    (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1])); print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shot(p, {'width': 1600, 'height': 900}, 1, False, 'poster-1600.webp', 0.74)
    shot(p, {'width': 390, 'height': 844}, 2, True, 'poster-780.webp', 0.66)
