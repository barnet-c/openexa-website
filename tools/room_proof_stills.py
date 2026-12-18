"""Stills of the Proof page's evidence room, taken from the running page with the real GPU: the first screen's poster
(what is shown until the room draws) and a still for the verification and the cost chapters (the ordinary page: no
JavaScript, no WebGL, a window too short to pin).

    python -X utf8 tools/serve.py 8203   (in another shell)
    python -X utf8 tools/room_proof_stills.py [port]

Writes site/assets/room-proof/poster-1440.webp, poster-780.webp, still-2.webp, still-3.webp. The canvas alone is saved
(no page text). The poster is the room's first frame as the page shows it (the words' side quiet); the stills are the
whole picture (window.__rp.plain), at a fixed moment of the room's clock, so a rebuild gives the same pictures.
"""
import base64, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8203'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'room-proof'
T0, T = 4.0, 12.0     # the clock at the room's first frame (room-proof.js), and the reduced-motion moment

def shots(p, vp, dsf, mobile, jobs):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/evidence.html', wait_until='load')
    pg.wait_for_function('() => !!window.__rp && document.querySelector("[data-room]").classList.contains("is-on")', timeout=20000)
    time.sleep(2.0)                                   # the light maps and the prints
    for name, s, t, plain, q in jobs:
        # snap() draws and reads in one task (toDataURL after a later frame would be empty)
        url = pg.evaluate('([s, t, plain, q]) => { const r = window.__rp; r.frozen = true; r.plain = plain; r.snap(s, t); return document.querySelector(".rp-cv").toDataURL("image/webp", q); }', [s, t, plain, q])
        (OUT / name).write_bytes(base64.b64decode(url.split(',', 1)[1]))
        print(name, (OUT / name).stat().st_size)
    b.close()

with sync_playwright() as p:
    shots(p, {'width': 1440, 'height': 900}, 1, False, [('poster-1440.webp', 0, T0, False, 0.74), ('still-2.webp', 2, T, True, 0.72), ('still-3.webp', 3, T, True, 0.72)])
    shots(p, {'width': 390, 'height': 844}, 2, True, [('poster-780.webp', 0, T0, False, 0.66)])
