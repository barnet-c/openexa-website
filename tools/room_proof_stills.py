"""The Proof page's still, taken from the running page with the real GPU: the evidence room's wall with no opening lit.
It is what stands behind the first screen until the room draws, and behind the ordinary page's hero (no JavaScript, no
WebGL, a window too short to pin): the page's own chart stands on it, so the still shows no session.

    python -X utf8 tools/serve.py 8203   (in another shell)
    python -X utf8 tools/room_proof_stills.py [port]

Writes site/assets/room-proof/poster-1440.webp and poster-780.webp: the canvas alone (window.__rp.plain), at a fixed
moment of the room's clock, so a rebuild gives the same pictures.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8203'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'room-proof'

def shot(p, vp, dsf, mobile, name, q):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/evidence.html', wait_until='load')
    pg.wait_for_function('() => !!window.__rp && document.querySelector("[data-room]").classList.contains("is-on")', timeout=20000)
    time.sleep(1.5)
    # snap() draws and reads in one task (toDataURL after a later frame would be empty); twice: the first lays the plain bays
    url = pg.evaluate('(q) => { const r = window.__rp; r.frozen = true; r.plain = true; r.snap(0, 4); r.snap(0, 4); return document.querySelector(".rp-cv").toDataURL("image/webp", q); }', q)
    (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1])); print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shot(p, {'width': 1440, 'height': 900}, 1, False, 'poster-1440.webp', 0.72)
    shot(p, {'width': 390, 'height': 844}, 2, True, 'poster-780.webp', 0.6)
