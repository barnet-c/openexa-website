"""The stills of the rooms of Company and the 404, taken from the live rooms themselves (real GPU).

    python -X utf8 tools/room_company_stills.py [http://127.0.0.1:8125] [--lamp: only the hall's lamp]

Writes site/assets/room-company/<name>-0.webp (1440 x 900) and <name>-0-p.webp (a phone, 780 x 1688): what each page shows
until its room draws, and for good where it cannot, so still and first frame must be the same picture. The room's clock is
set by hand (window.__rc.snap), so a run gives the same frames. Request access needs none: its room is drawn round the
letter, which is the page's own. But on a phone and a tablet that room lies under the form, so the first screen there has the
hall's wall behind its title: hall-lamp.webp, one panel of it from the middle of one pillar to the middle of the next, under its lamp.
The pillars are black, so it repeats across any width (room-company.css)."""
import asyncio, base64, io, os, sys
from playwright.async_api import async_playwright
from PIL import Image

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8125"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "assets", "room-company")
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]
PAGES = (("company.html", "company", 0, None), ("404.html", "notfound", 0, 9.0))   # page, file, the place in the room, its clock (none: the moment the room opens on)
LAMP, LAMP_CUT, LAMP_SIZE = (5.24, 3.65), (2.6, 2.0), (312, 240)   # the middle of the panel and of the picture's height, what is cut out of it (metres), the file
READY = "() => window.__rc && document.querySelector('[data-room]').classList.contains('is-on')"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GPU)
        async def one(path, name, s, t, phone):
            kw = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True) if phone else dict(viewport={"width": 1440, "height": 900})
            ctx = await b.new_context(**kw); pg = await ctx.new_page()
            await pg.goto(f"{BASE}/{path}", wait_until="load"); await pg.wait_for_function(READY, timeout=30000); await pg.wait_for_timeout(1200)
            if await pg.evaluate("() => window.__rc.quality") != 1: sys.exit("the room gave up resolution on this machine: close what is using the GPU and run again")
            await pg.evaluate("() => { window.__rc.frozen = true; }")
            url = await pg.evaluate("(a) => window.__rc.snap(a[0], a[1] == null ? window.__rc.room.t0 : a[1], 0.97)", [s, t])
            im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB").resize((780, 1688) if phone else (1440, 900), Image.LANCZOS)
            to = os.path.join(OUT, f"{name}-0{'-p' if phone else ''}.webp"); im.save(to, "WEBP", quality=74 if phone else 78, method=6)
            print(os.path.basename(to), im.size, os.path.getsize(to), "bytes"); await ctx.close()
        async def lamp():
            ctx = await b.new_context(viewport={"width": 1440, "height": 900}); pg = await ctx.new_page()
            await pg.goto(f"{BASE}/access.html", wait_until="load"); await pg.wait_for_function(READY, timeout=30000); await pg.wait_for_timeout(800)
            # the lens far off and level with the middle, so that the panel is square; 360 px a metre
            url = await pg.evaluate("""([x, y]) => { const A = window.__rc, K = A.K, r = A.room; A.frozen = true; K.lens.value = 0; r.dom = () => { K.night(0, -400, -400, -300, -300, 0, 1); return false; };
              r.cam = () => { K.cp.set(x, y, 24); K.ct.set(x, y, 0); K.view.f = 2 * Math.atan(K.size[1] / 360 / 2 / 23.7) * 180 / Math.PI; K.view.c = [0.5, 0.5]; K.G.uFogNF.value.set(60, 120); }; return A.snap(0, 3, 0.98); }""", LAMP)
            im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB"); k = im.width / 1440 * 360 / 2
            im = im.crop([round(v) for v in (im.width / 2 - LAMP_CUT[0] * k, im.height / 2 - LAMP_CUT[1] * k, im.width / 2 + LAMP_CUT[0] * k, im.height / 2 + LAMP_CUT[1] * k)]).resize(LAMP_SIZE, Image.LANCZOS)
            to = os.path.join(OUT, "hall-lamp.webp"); im.save(to, "WEBP", quality=82, method=6)
            print("hall-lamp.webp", im.size, os.path.getsize(to), "bytes"); await ctx.close()
        await asyncio.gather(*[one(*q, ph) for q in (PAGES if "--lamp" not in sys.argv else ()) for ph in (False, True)], lamp()); await b.close()


asyncio.run(main())
