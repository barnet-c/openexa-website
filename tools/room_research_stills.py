"""The reading room's stills (rooms, 17 Dec 2026): the Research index's poster and the still at the head of a note, a
post and the blog index, each one exact picture taken from the live room (site/assets/js/room-research.js, its
window.__rr.snap) on the real GPU, so a still and the room it stands for never drift apart.

    python -X utf8 tools/room_research_stills.py [base url = http://127.0.0.1:8205] [--out <dir>] [--only name,name]

Writes WebP files into site/assets/room-research/ (or --out, to look before keeping). Run tools/build_research.py and
tools/build_blog.py after it: they place a still only if its file exists."""
import asyncio, base64, os, sys
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]
T = 4.0   # the room's clock at its first frame (room-research.js: time)
# name: (viewport w, h, phone?, the view (a name of the room's own, a fixed view, or one plate square on), quality, plate bare?)
SHOTS = {
    "poster-1440": (1440, 900, False, "hero", 0.8, False),
    "poster-780": (390, 844, True, "heroP", 0.76, False),
    # the head of a note or a post: one plate under its lamp, bare, its face wide enough for the page's own figure
    # (wide screens: the plate 1.6 times as wide, the figure's column; phones: the plate as it stands, at the head's foot)
    "plate-1600": (1600, 800, False, {"on": 4, "w": 0.46, "at": [0.71, 0.56], "fov": 30, "sx": 1.6}, 0.8, True),
    "post-1600": (1600, 600, False, {"on": 4, "w": 0.42, "at": [0.78, 0.585], "fov": 30, "sx": 2.2}, 0.8, True),
    "plate-780": (390, 844, True, {"on": 4, "w": 0.94, "at": [0.5, 0.701], "fov": 30}, 0.76, True),
    # the blog index: the far end of the room, the rail in the floor leading to the one green door
    "door-1600": (1600, 800, False, [[3.3, 1.25, -17.0], [1.0, 1.75, -40.0], 30, [0.68, 0.52]], 0.8, False),
    "door-780": (390, 640, True, [[3.0, 1.3, -14.0], [1.3, 1.9, -40.0], 38, [0.5, 0.5]], 0.76, False),
}

async def main():
    a = sys.argv[1:]
    base = a[0] if a and not a[0].startswith("--") else "http://127.0.0.1:8205"
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(ROOT, "site", "assets", "room-research")
    only = a[a.index("--only") + 1].split(",") if "--only" in a else list(SHOTS)
    os.makedirs(out, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GPU)
        for name in only:
            w, h, phone, view, q, bare = SHOTS[name]
            kw = dict(viewport={"width": w, "height": h})
            if phone: kw.update(device_scale_factor=2, has_touch=True, is_mobile=True)
            ctx = await b.new_context(**kw); pg = await ctx.new_page()
            await pg.goto(base + "/research.html", wait_until="load")
            await pg.wait_for_function("() => window.__rr && document.querySelector('[data-rr]').classList.contains('is-on') && window.__rr.state.prints === 10", timeout=30000)
            await pg.wait_for_timeout(2500)   # the light maps and the plates' prints are in
            url = await pg.evaluate("([v, t, q, bare]) => window.__rr.snap(v, t, q, bare)", [view, T, q, bare])
            data = base64.b64decode(url.split(",", 1)[1])
            with open(os.path.join(out, name + ".webp"), "wb") as f: f.write(data)
            size = await pg.evaluate("() => window.__rr.size")
            print(f"{name}.webp  {size[0]}x{size[1]}  {len(data) / 1024:.1f} KB")
            await ctx.close()
        await b.close()

asyncio.run(main())
