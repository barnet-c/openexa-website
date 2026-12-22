"""Research, articles, Company and the homepage's research chapter in a browser (SwiftShader, as CI).
    python tools/verify_editorial.py [http://127.0.0.1:8125] [--swiftshader | --gpu] [--cpu-throttle N] [--cores N]
CI runs it as a job of its own (.github/workflows/checks.yml). The run modes are verify_v9's (round 2): --cpu-throttle N
slows every page's main thread N times and --cores N pins the browser, so CI's conditions reproduce on a PC; the run
header prints them with the host's CPU load."""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from paths import REPO, SITE, DATA, SHOTS, DIST, ARCHIVE
import asyncio, json, os, sys, time
from playwright.async_api import async_playwright, expect, TimeoutError as PlaywrightTimeoutError
import verify_v9 as V  # the run modes (--swiftshader / --gpu, --cpu-throttle, --cores) and the throttled browser
OUT = str(SHOTS / 'v9')
shot = lambda name: os.path.join(OUT, name)  # (round 1 wrote Windows separators into the file names on Linux)
BASE = next((a.rstrip("/") for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8125")

async def figure_ready(pg, sel):
    """the figure stage's ready flag; under SwiftShader the first WebGL frame can hold the page past Playwright's 30 s, so a
    timed-out evaluate is retried once (and its time printed); the assertion on the flag is the caller's, unchanged"""
    t0 = time.monotonic()
    for attempt in (1, 2):
        try:
            ready = await pg.locator(sel).evaluate("el => el.classList.contains('figure-ready')", timeout=30000)
            if attempt > 1: print(f"{sel}: figure evaluate answered on the retry, {time.monotonic() - t0:.1f}s after the first try")
            return ready
        except PlaywrightTimeoutError:
            print(f"{sel}: figure evaluate timed out after {time.monotonic() - t0:.1f}s (attempt {attempt} of 2)")
            if attempt == 2: raise

async def main():
    V.parse_modes(sys.argv[1:])
    if V.MODE["cores"]: V.MODE["cores"] = V.pin_cores(V.MODE["cores"]) or f"(pinning to {V.MODE['cores']} failed)"
    t_run = time.monotonic()
    async with async_playwright() as p:
        raw = await p.chromium.launch(args=V.launch_args())
        print(f"verify_editorial against {BASE} · {V.mode_line()} · Chromium {raw.version}", flush=True)
        b = V.TrackedBrowser(raw)
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        # research index: figure ready, hover morphs
        await pg.goto(f"{BASE}/research.html", wait_until="load"); await pg.wait_for_timeout(2500)
        assert await figure_ready(pg, "#research-figure"), "figure not ready"
        await pg.screenshot(path=shot(f"research-hero.png"))
        await pg.locator(".posts-list .post").first.hover(); await pg.wait_for_timeout(1500)
        assert await pg.locator("#research-figure").get_attribute("data-figure-current") == "horizon"
        await pg.screenshot(path=shot(f"research-hover.png"))
        await pg.locator(".posts-list .post").nth(4).hover(); await pg.wait_for_timeout(1500)
        assert await pg.locator("#research-figure").get_attribute("data-figure-current") == "boundary"
        await pg.evaluate("document.querySelector('#series').scrollIntoView()"); await pg.wait_for_timeout(1200)
        await pg.screenshot(path=shot(f"research-list.png"))
        # each article: renders, TOC present, figure ready
        for i in range(1, 11):
            href = await pg.locator(f".posts-list .post >> nth={i-1} >> a").get_attribute("href") if False else None
        links = await pg.evaluate("[...document.querySelectorAll('.posts-list .post > a')].map(a => a.getAttribute('href'))")
        assert len(links) == 10, links
        for i, href in enumerate(links):
            await pg.goto(f"{BASE}/{href}", wait_until="load"); await pg.wait_for_timeout(1800)
            fig = await pg.locator(".article-figure").evaluate("el => ({ready: el.classList.contains('figure-ready'), name: el.dataset.figure})")
            toc = await pg.locator(".toc li").count()
            h2 = await pg.locator(".article h2").count()
            assert fig["ready"], (href, fig)
            assert toc == h2 and h2 > 0, (href, toc, h2)
            if i in (0, 2, 8):
                await pg.screenshot(path=shot(f"article-{i+1:02d}-hero.png"))
                await pg.evaluate("document.querySelector('.article').scrollIntoView()"); await pg.wait_for_timeout(600)
                await pg.screenshot(path=shot(f"article-{i+1:02d}-body.png"))
            print(f"article {i+1:02d} {fig['name']:11} toc={toc} ok")
        # award a4 (research): the margin plate (from 1440 px) lights the part of the drawing that the marked contents entry
        # names: on note 09, "The result" lights the floor's rule; "The setup" lights nothing
        await pg.goto(f"{BASE}/research/09-lifecycle-01-ten-sessions.html", wait_until="load"); await pg.wait_for_timeout(1200)
        lit = {}
        for head in ("the-result", "the-setup"):
            await pg.evaluate(f"(() => {{ const h = document.getElementById('{head}'); scrollTo(0, scrollY + h.getBoundingClientRect().top - innerHeight / 4); }})()")
            await pg.wait_for_timeout(1500)  # html scrolls smoothly: after the ten page turns above the scroll takes ~1 s to arrive (15 Dec 2026: read at 500 ms it was still 140 px short, nothing lit yet)
            lit[head] = await pg.evaluate("(() => { const s = document.querySelector('.np-stage'); return s ? { has: s.classList.contains('has-lit'), rule: !!s.querySelector('.np-rule.is-lit'), n: s.querySelectorAll('.is-lit').length, shown: !!s.getClientRects().length } : null; })()")
        assert lit["the-result"] and lit["the-result"]["shown"] and lit["the-result"]["has"] and lit["the-result"]["rule"], ("note 09 at 'The result': the plate's rule lit", lit)
        assert not lit["the-setup"]["has"] and lit["the-setup"]["n"] == 0, ("note 09 at 'The setup': nothing lit", lit)
        print(f"note 09: the margin plate lights its rule at 'The result' ({lit['the-result']['n']} parts) and nothing at 'The setup'")
        # company: the hero figure + timeline (1 Nov cut: the manifesto and #mission left the page, see .shots/v2x/TESTS.md
        # section 16). hc30r (COMP-1): the hero was one act on a 2D canvas (company-hero.js), with Replay.
        # 17 Dec 2026 (rooms run, company): the hero is a live room now (room-company.js: the building from outside, WebGL
        # on canvas.rc-cv; the scroll is the camera). The walk holds what it held, for the room: the picture is drawn (the
        # room is live and has drawn frames, its bitmap the box at the room's ratio), its caption names and hedges it
        # ("Schematic . Illustrative" on screen), nothing of the old stages is left, and its one control changes what the
        # picture does and brings it back (Pause motion holds the frame; pressed again, frames come again; it was Replay).
        # On the software renderer a room may give way to its still: then the walk holds the still and the caption, and
        # says so; with --gpu the room must be live.
        await pg.goto(f"{BASE}/company.html", wait_until="load")
        CO = r"""() => { const h = document.querySelector('[data-room="company"]'); if (!h) return null;
          const c = h.querySelector('canvas.rc-cv'), im = h.querySelector('img.rc-poster'), r = c.getBoundingClientRect(), b = h.querySelector('.rc-motion');
          const t = s => { const e = h.querySelector(s); return e ? e.textContent.replace(/\s+/g, ' ').trim() : null; };
          const off = h.classList.contains('is-off'), on = h.classList.contains('is-on') && !!window.__rc, k = on ? Math.min(devicePixelRatio, 1.5) * __rc.quality : 0;
          return { off, on, frames: on ? __rc.frames : 0, w: c.width, h: c.height, bw: r.width * k, bh: r.height * k,
                   still: !!im && im.complete && im.naturalWidth > 0 && !!im.getClientRects().length,
                   label: t('.rc-cap .fc-t'), hedge: t('.rc-cap .fc-h'), motion: !!b && !b.hidden && !!b.getClientRects().length, pressed: b ? b.getAttribute('aria-pressed') : null,
                   old: document.querySelectorAll('[data-figure], .company-modes, [data-plate-label], script[src$="figure.js"], #company-figure, [data-co-replay], script[src$="company-hero.js"]').length }; }"""
        co, t0 = None, time.monotonic()
        while time.monotonic() - t0 < 25 * max(1.0, V.MODE["throttle"]):
            co = await pg.evaluate(CO)
            if co and (co["off"] or (co["on"] and co["frames"] > 2)): break
            await pg.wait_for_timeout(300)
        assert co and co["old"] == 0 and (co["off"] or co["frames"] > 2), ("company's room neither drew a frame nor gave way to its still, or part of an old stage is left", co)
        assert co["label"] == "Narrow agents, one job each" and co["hedge"] == "Schematic · Illustrative", ("company's room caption", co["label"], co["hedge"])
        await pg.screenshot(path=shot(f"company-hero.png"))
        if co["off"]:
            assert V.MODE["gl"] == "swiftshader" and co["still"] and not co["motion"], ("company's room is off: allowed only on the software renderer, with its still shown and no motion control", co)
            print("company: the room gave way to its still (software renderer); caption and still hold")
        else:
            assert abs(co["w"] - co["bw"]) <= 1 and abs(co["h"] - co["bh"]) <= 1, ("company's room canvas is not its box at the room's ratio", co)
            assert co["motion"] and co["pressed"] == "false", ("company's room: Pause motion is offered with motion", co)
            await pg.locator('[data-room="company"] .rc-motion').click(); await pg.wait_for_timeout(700)
            await V.wait_frames(pg, "Company after Pause motion")
            held = await pg.evaluate(CO); await pg.wait_for_timeout(900); held2 = await pg.evaluate(CO)
            assert held["on"] and held2["on"] and held["pressed"] == "true" and held2["frames"] == held["frames"], ("Pause motion did not hold the room's picture", held["frames"], held2["frames"])
            await pg.screenshot(path=shot(f"company-act.png"))
            await pg.locator('[data-room="company"] .rc-motion').click(); await pg.wait_for_timeout(900)
            back = await pg.evaluate(CO)
            assert back["pressed"] == "false" and back["frames"] > held2["frames"], ("after Play motion the room draws no new frames", held2["frames"], back["frames"])
            print(f"company: the room is live ({co['w']} x {co['h']} px), Pause motion holds it at frame {held['frames']} and gives it back")
        # (hc14) the walk visits every chapter the page lists, whatever their number (§04 #lifecycles left with its heading;
        # its line is §01's): the three chapters, in order. (hc15) "How we build" comes before the team (why, how, who)
        # 22 Dec 2026: the team follows the story (how far, who, how); the story's four steps stand in the room, on the
        # screen when the walk visits it (they were revealed by a class as the section came up)
        cids = await pg.evaluate("[...document.querySelectorAll('main section[data-chapter]')].map(s => s.id)")
        assert cids == ["story", "team", "constants"], ("company chapters", cids)
        for name in cids:
            await pg.evaluate(f"document.getElementById('{name}').scrollIntoView()"); await pg.wait_for_timeout(1800)
            await pg.screenshot(path=shot(f"company-{name}.png"))
            if name == "story":
                steps = await pg.evaluate("""() => [...document.querySelectorAll('.rc-story .timeline .step')].filter(e => { const r = e.getBoundingClientRect(); let o = 1; for (let x = e; x; x = x.parentElement) o *= +getComputedStyle(x).opacity;
                  return o > 0.95 && r.height > 0 && r.top >= 0 && r.bottom <= innerHeight; }).length""")
                assert steps == 4, ("company's story: its four steps are not on the screen", steps)
        # homepage research chapter
        await pg.goto(f"{BASE}/index.html", wait_until="load"); await pg.wait_for_timeout(3000)
        await pg.evaluate("document.querySelector('#research').scrollIntoView()"); await pg.wait_for_timeout(1500)
        await pg.screenshot(path=shot(f"home-research.png"))
        # the chapters live in the nav's readout list now (the fixed right rail is gone); it lists every chapter of the page
        # (7 until hc11, 6 since Home's §02 left, 5 since hc13r when §03 #proof left, 6 since 15 Dec 2026: 01 #security)
        nch = await pg.evaluate("document.querySelectorAll('main section[data-chapter]').length")
        assert nch == 6 and await pg.locator(".nav-ch-list a").count() == nch and await pg.locator(".chapters").count() == 0, nch
        # insights redirect
        await pg.goto(f"{BASE}/insights.html", wait_until="load"); await pg.wait_for_timeout(800)
        assert pg.url.endswith("/research.html"), pg.url
        assert not errs, errs
        # 17 Dec 2026 (rooms run, company, r3): the summary named the old 2D hero's sheet (co["n"]), which the room has not
        print(f"desktop: research index morphs on hover, 10 articles render with TOC + figure, company's room {'gave way to its still (software renderer)' if co['off'] else 'is live and Pause motion holds it'}, the timeline reveals, {nch} chapters, insights redirects")
        await ctx.close()
        # mobile
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        for name in ("research.html", links[0], "company.html"):
            await pg.goto(f"{BASE}/{name}", wait_until="load"); await pg.wait_for_timeout(1800)
            sw = await pg.evaluate("document.documentElement.scrollWidth"); assert sw <= 391, (name, sw)
            await pg.screenshot(path=shot(f"m-{name.replace('/', '-').replace('.html', '')}.png"))
            await pg.evaluate("scrollTo(0, 900)"); await pg.wait_for_timeout(800)
            await pg.screenshot(path=shot(f"m-{name.replace('/', '-').replace('.html', '')}-2.png"))
        assert not errs, errs
        print("mobile: no overflow on research, article, company")
        await ctx.close()
        # hc21 (integrate, standing in for tests; research's optional pins, the director's HC21 4.1): on phones and upright
        # tablets the research pages lead with their words, as every page does: the h1 starts within 160 px of the top (the
        # page heroes' 142-172; it was 303-526), and a note's hedge stands below the meta line and inside the hero (the
        # order: title, meta, drawing, hedge). hc30r (RES-1; integrate, on research's request): the hedge hangs from the
        # lattice's box by CSS (.fg > .figcap); no script places it and no class says so, so there is nothing to wait for
        tops = []
        for vw, vh in ((390, 844), (768, 1024)):
            ctx = await b.new_context(viewport={"width": vw, "height": vh})
            pg = await ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            for name in ("research.html", links[0], links[8]):
                await pg.goto(f"{BASE}/{name}", wait_until="load"); await pg.wait_for_timeout(1800)
                top = await pg.evaluate("Math.round(document.querySelector('main h1').getBoundingClientRect().top + scrollY)")
                assert top <= 160, (name, vw, "the h1 starts too far down", top)
                tops.append(top)
                if name == "research.html": continue
                box = await pg.evaluate("(() => { const r = s => document.querySelector(s).getBoundingClientRect(); const m = r('.article-hero .article-meta'), c = r('.article-hero .article-figcap'), h = r('.article-hero'); return { meta: m.bottom, cap: c.top, foot: c.bottom, hero: h.bottom }; })()")
                assert box["meta"] <= box["cap"] and box["foot"] <= box["hero"] + 1, (name, vw, "the hedge is not under the meta line, in the hero", box)
            assert not errs, errs
            await ctx.close()
        print(f"research heroes at 390 and 768: the words first (h1 at {min(tops)}-{max(tops)} px), a note's hedge under its meta line")
        # hc21 (integrate, standing in for tests; system's HC21 4.3): the notes and the posts end on one pager, drawn one way:
        # both cells on one left edge, the same title measure, and the green top rule drawn on hover (at one speed) with the
        # label lit; every value read on a note equals the post's
        PAGER = r"""async (hover) => { const cs = (e, p) => getComputedStyle(e, p || null); const c = document.querySelector('.pager .pager-card.next');
          const k = c.querySelector('.k'), h = c.querySelector('h3'), b = cs(c, '::before');
          return { align: cs(c).textAlign, justify: cs(c).justifyItems, measure: cs(h).maxWidth, rule: b.content !== 'none' && b.content !== 'normal', origin: b.transformOrigin,
                   rest: b.transform, ruleColor: b.backgroundColor, label: cs(k).color, draw: b.transitionDuration + ' ' + b.transitionTimingFunction, fade: cs(k).transitionDuration }; }"""
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        seen = {}
        for name in (links[4], "blog/in-search-gen-ai-business-model.html"):
            await pg.goto(f"{BASE}/{name}", wait_until="load"); await pg.wait_for_timeout(800)
            await pg.evaluate("document.querySelector('.pager').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(500)
            rest = await pg.evaluate(PAGER, False)
            for _ in range(3):  # the pointer on the card once the page has stopped moving (a late layout can carry it off)
                await pg.mouse.move(5, 5); await pg.locator(".pager .pager-card.next").hover(); await pg.wait_for_timeout(1200)
                if await pg.evaluate("document.querySelector('.pager .pager-card.next').matches(':hover')"): break
            hov = await pg.evaluate(PAGER, True)
            assert rest["align"] in ("start", "left") and rest["justify"] in ("normal", "start", "stretch", "legacy"), (name, "Next is not set on the left edge", rest)
            assert rest["rule"] and rest["rest"] != "none" and hov["rest"] == "none", (name, "the green rule does not draw on hover", rest, hov)
            assert hov["label"] != rest["label"], (name, "the label does not light on hover", rest, hov)
            seen[name] = (rest, hov)
        a, c = seen.values()
        assert a == c, ("the notes' and the posts' pagers differ", seen)
        print(f"one pager on notes and posts: Next on the left edge, titles at {a[0]['measure']}, the rule draws on hover, the label lights")
        await ctx.close()
        # award a4 (research): without JavaScript note 09's hero still carries its key: floor, 10 bps, 01 and 10 shown, the
        # minor numerals not. hc3 (research): the particle plates' words are in the caption register, sentence case
        # ("Floor" / "10 bps"), so the floor label is matched without regard to case
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, java_script_enabled=False)
        pg = await ctx.new_page()
        await pg.goto(f"{BASE}/research/09-lifecycle-01-ten-sessions.html", wait_until="load"); await pg.wait_for_timeout(600)
        keys = await pg.evaluate(r"[...document.querySelectorAll('.fs-keys .fl')].map(e => ({ t: e.textContent.replace(/\s+/g, ' ').trim(), minor: e.classList.contains('fl--minor'), on: !!e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).display !== 'none' }))")
        shown = [k["t"] for k in keys if k["on"]]
        assert any(t.lower().startswith("floor") and "10 bps" in t for t in shown) and "01" in shown and "10" in shown, ("no-JS note 09 key", shown)
        assert not [k for k in keys if k["minor"] and k["on"]], ("no-JS note 09: a minor numeral shown", keys)
        print(f"no-JS note 09 at 390: the still's key shown ({', '.join(shown)}), no minor numeral")
        await raw.close()
    print(f"EDITORIAL CHECKS PASSED in {time.monotonic() - t_run:.0f} s")
asyncio.run(main())
