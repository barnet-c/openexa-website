"""The Lifecycles room's poster and stills, taken from the live room itself (real GPU).

    python -X utf8 tools/room_lifecycles_stills.py [http://127.0.0.1:8202]

Writes site/assets/room-lifecycles/poster-1440.webp and poster-780.webp (the first live frame, with the quiet the
headline stands in: the page shows the poster until the room draws, so the two must be the same picture) and
still-1.webp ... still-7.webp (one per gate and the boundary, with no room left for words: the pictures beside the
list when the room cannot run). The room's clock is set by hand (window.__lr.snap), so a run gives the same frames."""
import asyncio, base64, io, os, sys
from playwright.async_api import async_playwright
from PIL import Image

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8202"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site", "assets", "room-lifecycles")
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]
READY = "() => window.__lr && document.querySelector('[data-room]').classList.contains('is-on')"
SNAP = "(a) => window.__lr.snap(a[0], window.__lr.stillT[Math.min(8, a[0])], 0.96, a[1])"


def save(data_url, name, size=None, q=78):
    im = Image.open(io.BytesIO(base64.b64decode(data_url.split(",", 1)[1]))).convert("RGB")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    path = os.path.join(OUT, name)
    im.save(path, "WEBP", quality=q, method=6)
    print(name, im.size, os.path.getsize(path), "bytes")


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GPU)
        for phone in (False, True):
            kw = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, has_touch=True, is_mobile=True) if phone else dict(viewport={"width": 1440, "height": 900})
            ctx = await b.new_context(**kw)
            pg = await ctx.new_page()
            await pg.goto(BASE + "/lifecycles.html", wait_until="load")
            await pg.wait_for_function(READY, timeout=30000)
            await pg.wait_for_timeout(2500)                       # the atlases and the fonts of the prints are in
            if await pg.evaluate("() => window.__lr.quality") != 1:
                sys.exit("the room gave up resolution on this machine: close what is using the GPU and run again")
            await pg.evaluate("() => { window.__lr.frozen = true; }")
            if phone:
                save(await pg.evaluate(SNAP, [0, False]), "poster-780.webp", (780, 1688), 72)
            else:
                save(await pg.evaluate(SNAP, [0, False]), "poster-1440.webp", (1440, 900), 80)
                for k in range(1, 8):
                    save(await pg.evaluate(SNAP, [k + 1, True]), f"still-{k}.webp", (1440, 900), 70)   # the size of the frame: sharp beside the list on a large screen
            await ctx.close()
        await b.close()


asyncio.run(main())
