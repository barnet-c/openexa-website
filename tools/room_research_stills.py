"""The reading room's stills (rooms, 17 Dec 2026): the Research index's poster and the still at the head of a note, a
post and the blog index, each one exact picture taken from the live room (site/assets/js/room-research.js, its
window.__rr.snap) on the real GPU, so a still and the room it stands for never drift apart.

    python -X utf8 tools/room_research_stills.py [base url = http://127.0.0.1:8205] [--out <dir>] [--only name,name]

Writes WebP files into site/assets/room-research/ (or --out, to look before keeping). Run tools/build_research.py and
tools/build_blog.py after it: they place a still only if its file exists."""
import asyncio, base64, io, os, sys
from PIL import Image
from playwright.async_api import async_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GPU = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]
T = 4.0   # the room's clock at its first frame (room-research.js: time)
# name: (viewport w, h, phone?, the view (a name of the room's own, a fixed view, or one plate square on), quality, plate bare?)
SHOTS = {
    "poster-1440": (1440, 900, False, "hero", 0.8, False),
    "poster-780": (390, 844, True, "heroP", 0.76, False),
    # the head of a note, a post and the blog: the same hall from the index's own first screen, without its row of
    # boards, so nothing stands behind the words or frames the page's own figure
    "hall-1600": (1600, 900, False, {"hall": True, "v": [[4.4, 1.9, 13.0], [-1.3, 1.5, -13.5], 25, [0.86, 0.5]]}, 0.78, False),
    "hall-780": (390, 844, True, {"hall": True, "v": [[4.4, 1.9, 13.0], [-1.3, 1.5, -13.5], 34, [0.98, 0.42]]}, 0.72, False),
}
# the share cards of Research and the blog show what their first screens show: the sheets on their ledge (tools/build_og.py
# reads them from data/og_pics; they are not part of the site). page, the element they frame, room round it
CARDS = {"card-research": ("/research.html", ".rs-cover", 1.12), "card-blog": ("/blog/index.html", ".blog-shelf", 1.1)}
FIELD = 516 / 458   # the card's picture field

async def main():
    a = sys.argv[1:]
    base = a[0] if a and not a[0].startswith("--") else "http://127.0.0.1:8205"
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(ROOT, "site", "assets", "room-research")
    only = a[a.index("--only") + 1].split(",") if "--only" in a else list(SHOTS) + list(CARDS)
    os.makedirs(out, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(args=GPU)
        async def card(name):
            path, sel, room = CARDS[name]
            ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2); pg = await ctx.new_page()
            await pg.goto(base + path, wait_until="load"); await pg.wait_for_timeout(5000)
            x, y, w, h = await pg.evaluate("(s) => { document.querySelectorAll('.nav, .rs-first, .blog-hero-copy').forEach((e) => { e.style.visibility = 'hidden'; }); const r = document.querySelector(s).getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }", sel)
            ch = max(h * room, w * room / FIELD); cw = ch * FIELD
            png = await pg.screenshot(type="png", clip={"x": x + w / 2 - cw / 2, "y": max(0, y + h / 2 - ch / 2), "width": cw, "height": ch})
            d = os.path.join(ROOT, "data", "og_pics"); os.makedirs(d, exist_ok=True)
            im = Image.open(io.BytesIO(png)).convert("RGB"); im = im.resize((1032, round(1032 / FIELD)), Image.LANCZOS); im.save(os.path.join(d, name[5:] + ".webp"), "WEBP", quality=84, method=6)
            print(name, im.size); await ctx.close()
        async def shot(name):
            w, h, phone, view, q, bare = SHOTS[name]
            kw = dict(viewport={"width": w, "height": h})
            if phone: kw.update(device_scale_factor=2, has_touch=True, is_mobile=True)
            ctx = await b.new_context(**kw); pg = await ctx.new_page()
            await pg.goto(base + "/research.html", wait_until="load")
            await pg.wait_for_function("() => window.__rr && document.querySelector('[data-rr]').classList.contains('is-on') && window.__rr.state.prints === 10", timeout=30000)
            await pg.wait_for_timeout(2500)   # the light maps and the boards' prints are in
            url = await pg.evaluate("([v, t, q, bare]) => window.__rr.snap(v, t, q, bare)", [view, T, q, bare])
            data = base64.b64decode(url.split(",", 1)[1])
            with open(os.path.join(out, name + ".webp"), "wb") as f: f.write(data)
            size = await pg.evaluate("() => window.__rr.size")
            print(f"{name}.webp  {size[0]}x{size[1]}  {len(data) / 1024:.1f} KB")
            await ctx.close()
        await asyncio.gather(*(card(n) if n in CARDS else shot(n) for n in only))
        await b.close()

asyncio.run(main())
