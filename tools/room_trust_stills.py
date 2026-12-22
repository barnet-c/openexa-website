"""Stills of Trust's first screen, taken from the running page with the real GPU: what is shown until the room draws,
without JavaScript and without WebGL, wide and portrait.

    python -X utf8 tools/serve.py 8204   (in another shell)
    python -X utf8 tools/room_trust_stills.py [port]

Writes site/assets/room-trust/poster-1440.webp and poster-780.webp: the picture with the labels that ride on it, without
the page's words, at the moment the live room starts from (room-trust.js: STILL), so the still is its first frame.
"""
import io, sys, time
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else '8204'
OUT = Path(__file__).resolve().parent.parent / 'site' / 'assets' / 'room-trust'


def shot(p, vp, dsf, mobile, name, q):
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'])
    pg = b.new_context(viewport=vp, device_scale_factor=dsf, is_mobile=mobile, has_touch=mobile).new_page()
    pg.goto(f'http://127.0.0.1:{PORT}/trust.html', wait_until='load')
    pg.wait_for_function('() => !!window.__rt && document.querySelector("[data-room-trust]").classList.contains("is-on")', timeout=30000)
    time.sleep(2.0)                                   # the lightmaps, the prints and the canvas's own fade
    pg.evaluate("""() => { for (const s of ['.nav', '.rt-first', '.rt-foot']) document.querySelectorAll(s).forEach((e) => { e.style.visibility = 'hidden'; }); __rt.tick(__rt.STILL); }""")
    time.sleep(.6)
    im = Image.open(io.BytesIO(pg.screenshot(type='png'))).convert('RGB')
    im.save(OUT / name, 'WEBP', quality=q, method=6)
    print(name, im.size, (OUT / name).stat().st_size)
    b.close()


with sync_playwright() as p:
    shot(p, {'width': 1440, 'height': 900}, 1, False, 'poster-1440.webp', 72)
    shot(p, {'width': 390, 'height': 844}, 2, True, 'poster-780.webp', 62)
