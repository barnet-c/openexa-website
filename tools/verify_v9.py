"""Visual + functional pass over v9: every page at 1440/390, live objects, form, no forbidden strings.
The homepage systems are checked as one page: the first screen, the night room and its five steps, the sessions
record, the nav's chapter readout, the swarm lab, the chain; then Proof, Trust and Platform, a phone, reduced motion,
a starved requestAnimationFrame, no JavaScript and no canvas.
17 Dec 2026: the brass hall has one pinned WebGL room. The room_* checks follow its scroll, controls,
stills and loading failures. The headline and poster paint before the room starts.

Round 1 (v2) adds one named check per guard from the director's list; each asserts an invariant that must hold in every
sample (no tight wall-clock timings: those live in tools/verify_budget.py). Every check runs in its own context (a few
share one homepage at 1440, each setting its own preconditions), and a failure names the check, the page, the viewport
and the offending values; the run goes on to the next check and exits non-zero if any failed.
    python tools/verify_v9.py [http://127.0.0.1:8125] [--only name1,name2] [--list] [--swiftshader | --gpu]
                              [--cpu-throttle N] [--cores N] [--check-timeout S] [--notes]
                              [--shards .github/workflows/checks.yml]
The site's CSP has no 'unsafe-eval': conditions are polled with page.evaluate (until()), never wait_for_function(<string>).

Round 2: CI (.github/workflows/checks.yml) runs this file in shards, one job per `--only` group, each with its own
tools/serve.py; `--shards <workflow>` checks that every check sits in exactly one shard (the static job runs it).
Reproducing CI on this machine. GitHub's ubuntu-latest runner renders WebGL with SwiftShader (no GPU) on 4 vCPUs that
are several times slower than a laptop; reproduce that with
    python tools/serve.py 8125                                     (another terminal)
    python tools/verify_v9.py --swiftshader --cpu-throttle 4 [--only <a shard's list>]
--swiftshader (the default; CI's renderer) launches Chromium with WebGL on ANGLE's SwiftShader and 2D canvases on the CPU
(as on a device without a GPU); --gpu uses the real GPU instead (local only, to compare). Calibrated against CI run
40862747954 (2173b49): with the browser pinned to 4 CPUs (--cores 4) this PC reproduced its swarm failures (2 frames a
second with SwiftShader also drawing 2D canvases; Halt's drain and the record button's trip ran out of time). --cpu-throttle N slows every page's main thread N times (CDP Emulation.setCPUThrottlingRate, applied
before the first navigation). --cores N pins the browser to N logical CPUs (inherited CPU affinity), as a small runner.
Both modes are printed in the run header with the host's CPU load. Calibrated against CI run 40731155926 (1a6b9fb): with
--cpu-throttle 4 this PC reproduced its 'home' failure (Locator.screenshot, 'waiting for element to be stable'), its
load-dependent loader (5-7.7 s; the loader has since left the site); a shard's CI time is about
1.2x its local --swiftshader --cpu-throttle 4 time plus a minute of set-up. Each check has a hard limit (--check-timeout, 600 s by
default; LIMITS names the ones that run longer by design): a hung step becomes a named FAIL with the line it hung on, the check's contexts are closed (a leaked page running
WebGL slows every later check), and the run goes on. Screenshots of moving instruments are clipped page screenshots taken
after that instrument's Pause control (or two equal boxes), with animations disabled, never Locator.screenshot.
"""
import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from paths import REPO, SITE, DATA, SHOTS, DIST, ARCHIVE
import asyncio, json, linecache, os, platform, re, subprocess, sys, time, traceback, urllib.parse
from pathlib import Path
from playwright.async_api import async_playwright, expect, TimeoutError as PlaywrightTimeout
# CI's runner is several times slower than a laptop: an expect() without its own timeout waits up to 20 s (Playwright's
# default is 5 s; under 6x throttling on two cores the chain's SHA-256 recheck of 'REJECTED' took longer). The same
# condition is asserted; only the patience changes. An expect() that names its own timeout (a deliberate 'at once') keeps it.
expect.set_options(timeout=20000)

BASE = "http://127.0.0.1:8125"  # the URL argument replaces it
# CI's renderer: WebGL on ANGLE's SwiftShader, 2D canvases rasterized on the CPU, as Chrome does on a device without a GPU.
# Round 2: with SwiftShader also drawing the 2D canvases (an arrangement no visitor's browser uses), the homepage's swarm
# lab took 0.5 s or more a frame on CI's 4 vCPUs, and Halt's drain and the record button's trip ran out of time there.
SWIFTSHADER_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-accelerated-2d-canvas"]
GPU_ARGS = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"]  # the real GPU (Windows; local comparison only)
MODE = {"gl": "swiftshader", "throttle": 1.0, "cores": None, "check_timeout": 600.0, "notes": False}
LIMITS = {"page_type_sizes": 1200}  # checks that run long on CI by design (s); the rest use the default
OUT = Path(str(SHOTS / 'v9'))
OUT.mkdir(exist_ok=True)
PAGES = ["index", "platform", "lifecycles", "evidence", "trust", "company", "research",
         "research/01-compounding-error", "research/10-master-and-copy", "blog/index",
         "blog/examining-the-drawdown-risk-of-sector-etfs-2022", "blog/empowering-the-future-ai-copilots-and-autonomous-intelligent-agents-leading-the-way",
         "access", "404"]
FIGURE_PAGES = ["company", "research", "research/01-compounding-error"]
fname = lambda name: name.replace("/", "_")[:60]
# the site's CSP has no 'unsafe-eval', so Playwright's wait_for_function(<string>) cannot compile there: poll instead
async def until(pg, expr, timeout=10000, every=100):
    waited = 0
    while True:
        v = await pg.evaluate(expr)
        if v or waited >= timeout: return v
        await pg.wait_for_timeout(every); waited += every
def patience(ms):
    """the limit (ms) of a wait that fails its check when it runs out: ms on a laptop, longer under --cpu-throttle, and at
    least four times ms on the software renderer. CI asks for no throttle and is itself several times slower than a
    laptop. A wait ends when its signal comes, so a sound page pays nothing for it."""
    return int(ms * max(1.0 if MODE["gl"] == "gpu" else 4.0, MODE["throttle"]))


# 18 Dec 2026. Security Architecture asks whether this machine can draw its room in a worker, off the
# main thread, so the answer (the room; or the still and the ordinary page, on a software renderer such as CI's) now comes
# a moment after 'load' where it came just before it (measured here on SwiftShader: 30 to 600 ms after). A check that acts
# at 'load' had that answer, and six of them (interior, readout_end, pill_focus, platform_spec, platform_lab,
# lab_gate_labels) scrolled or measured a page that then let go of its pinned height under them. So every goto that waits
# for 'load' waits for the answer as well: the room is marked data-room-can, or the page is .is-off (or was never armed).
ROOM_ANSWERED = "(() => { const r = document.querySelector('[data-room-arch]'); return !r || r.classList.contains('is-off') || r.hasAttribute('data-room-can') || !(window.OXA && window.OXA.room); })()"
from playwright.async_api import Page as _Page, Error as _PlaywrightError
_page_goto = _Page.goto
async def _goto_answered(self, url, **kw):
    res = await _page_goto(self, url, **kw)
    if kw.get("wait_until", "load") == "load":
        answered, end = False, time.monotonic() + patience(15000) / 1000
        while not answered:
            try: answered = await until(self, ROOM_ANSWERED, patience(15000), 75)
            except _PlaywrightError as e:
                if self.is_closed(): raise AssertionError(f"{url}: page closed while waiting for the renderer") from e
                # insights.html sends its visitor on as soon as it has loaded: the page that takes its place is asked instead
                if "Execution context was destroyed" not in str(e) or time.monotonic() > end: raise
                await self.wait_for_load_state("load")
                continue
            if not answered: raise AssertionError(f"{url}: no answer from the Security Architecture renderer probe")
    return res
_Page.goto = _goto_answered
# every 'oxa:settled' / 'oxa:rejected' (swarm lab) and 'oxa:recorded' (ledger trace) on the page, with the time it was heard
EVENTS = """(() => { const ev = window.__oxaEv = {settled: [], rejected: [], recorded: []};
  document.addEventListener('oxa:settled', e => ev.settled.push(Object.assign({at: performance.now()}, e.detail)));
  document.addEventListener('oxa:rejected', e => ev.rejected.push(Object.assign({at: performance.now()}, e.detail)));
  document.addEventListener('oxa:recorded', e => ev.recorded.push(Object.assign({at: performance.now()}, e.detail))); })();"""
from rules import FORBIDDEN, PEOPLE, TEAM_NAMES, GONE, featured_bylines, names_outside  # the site's content rules (tools/rules.py)
LAYOUT = """() => {
  const vis = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && !el.closest('details:not([open]) > :not(summary)') && !el.closest('.table-scroll') && !el.closest('.blog-chips'); };
  const over = [...document.querySelectorAll('main h1, main h2, main h3, main p, main a, main button, main canvas, main table')].filter(vis).filter(el => { const r = el.getBoundingClientRect(); return r.left < -2 || r.right > innerWidth + 2; }).map(el => el.tagName + '.' + el.className);
  return { scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth, innerWidth, overflow: over.slice(0, 6), text: document.body.innerText };
}"""

# ---------------------------------------------------------------- shared helpers for the checks
# site.js has run (it sets html.is-loaded when it starts; every page loads it, some after the first paint). Until 15 Dec 2026
# Home had a loading curtain and this read "no .loader, or is-loaded", which was true at once on every other page.
LOADED = "document.documentElement.classList.contains('is-loaded')"
# v2x r2 (home, two-phase start): home.js adds site.js at the first paint and the instruments (swarm,
# chain, proof) once site.js has sent 'oxa:loaded', so 'is-loaded' comes before they have run. A check that acts on an
# instrument right after load waits for them: every script home.js lists has run (its load event, or failed). The live
# ledger mounts only when it comes within 1.5 screens (ledger.js), so a check that uses it waits for its .lt-ready there.
SCRIPTS_RAN = """(() => { const R = window.__oxaRan = window.__oxaRan || [];
  const on = e => { const t = e.target; if (t && t.tagName === 'SCRIPT' && t.getAttribute('src')) R.push(t.getAttribute('src')); };
  document.addEventListener('load', on, true); document.addEventListener('error', on, true); })();"""
HOME_ENGINES = """(() => { const tag = document.querySelector('script[data-after-paint]'); if (!tag) return true;
  const want = tag.getAttribute('data-after-paint').split(/\\s+/).filter(Boolean), ran = window.__oxaRan || [];
  return want.every(s => ran.includes(s)); })()"""
NUMW ="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
words = lambda n: NUMW[n] if 0 <= n < len(NUMW) else str(n)
capw = lambda t: t[:1].upper() + t[1:]
# the record's counts by the rule check_static and proof.js apply ('>N' with N >= floor is above it; a bare N must exceed it)
RECORD = """(() => { const el = document.getElementById('oxa-sessions'); if (!el) return null; const rec = JSON.parse(el.textContent);
  const S = rec.sessions || [], floor = +rec.floor, f = (x, k) => String(x[k] == null ? '' : x[k]).trim();
  const above = S.filter(x => { const m = f(x, 'value').match(/^(>=|≥|>)?\\s*(\\d+(?:\\.\\d+)?)$/); return !!m && (m[1] === '>' ? +m[2] >= floor : +m[2] > floor); }).length;
  return { total: S.length, above, floor, unit: rec.unit || 'bps', premium: S.filter(x => /^prem/i.test(f(x, 'regime'))).length,
    discount: S.filter(x => /^disc/i.test(f(x, 'regime'))).length,
    confirmed: S.filter(x => /confirm/i.test(f(x, 'confirmation')) && !/pending|awaiting|unconfirm|^not\\b/i.test(f(x, 'confirmation'))).length }; })()"""
# a statement pasted at the top of a function body: frames(n) = a promise for n animation frames
FRAMES = "const frames = n => new Promise(r => { const f = k => k ? requestAnimationFrame(() => f(k - 1)) : r(); f(n); });"
# Three signals for a check that counts frames or callbacks and wants none. A fixed wait before such a count says "by
# now the loop has heard"; on the software renderer the frame that carries the news can come later than any fixed
# wait (lc_hero_once: a count that started 0.8 s after a scroll caught a frame drawn at 1.1 s, 2 CI runs of 3).
# DRAWN waits for the next n animation frames. TOLD waits first for the observers' notice of an instant scroll or
# load. One task tells every observer of a document, including a new observer's first reading. The following frames
# give a loop that just left the screen a chance to take its last callback and park.
DRAWN = "([n, ms]) => { " + FRAMES + " return new Promise(res => { const t = setTimeout(() => res(false), ms); frames(n).then(() => { clearTimeout(t); res(true); }); }); }"
TOLD = "([n, ms]) => { " + FRAMES + """
  return new Promise(res => {
    const io = new IntersectionObserver(() => { io.disconnect(); frames(n).then(() => { clearTimeout(t); res(true); }); });
    const t = setTimeout(() => { io.disconnect(); res(false); }, ms);
    io.observe(document.documentElement);
  }); }"""


async def wait_frames(pg, tag, *, notice=False):
    """A quiet count needs a working frame clock. A stalled clock cannot prove that a loop stopped."""
    n, ms = 2 if notice else 3, patience(10000)
    if not await pg.evaluate(TOLD if notice else DRAWN, [n, ms]):
        signal = "TOLD (observer notice and two frames)" if notice else "DRAWN (three animation frames)"
        raise AssertionError(f"{tag}: timed out waiting for {signal} after {ms / 1000:g} s")


# ROOM_LEFT([room, hook, ms, to]): scrolls `to` (a selector) to the middle of the screen, or to the footer without one,
#   and answers with the room's frame counter (window[hook].frames) at the moment the room is told that it has left the
#   screen: every room of the hall hears it from an IntersectionObserver on its host with an 80 px margin, and this one
#   watches the same element with the same margin (-1 if nobody is told within ms). From there the room may draw nothing.
ROOM_LEFT = """([room, hook, ms, to]) => new Promise((res) => { const io = new IntersectionObserver((es) => { if (es[es.length - 1].isIntersecting) return; io.disconnect(); res(window[hook].frames); }, { rootMargin: '80px' });
  io.observe(document.querySelector(room)); setTimeout(() => { io.disconnect(); res(-1); }, ms);
  if (to) document.querySelector(to).scrollIntoView({ block: 'center', behavior: 'instant' }); else scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }); })"""


def room_ran(tag, runs, part):
    """May this check leave out `part`, which needs the page's room? Only where the renderer cannot draw the room, and then
    the log says what was not tried; on a real GPU a room that stood down is a failure. (22 Dec 2026:
    with every room's script refused on a GPU, six checks left that part out in silence and still reported it.)"""
    assert runs or MODE["gl"] == "swiftshader", (tag, "on a real GPU the room must run; not tested without it", part)
    if not runs: print(f"{tag}: the room is not drawn by this renderer; not tried: {part}", flush=True)
    return runs


# ---------------------------------------------------------------- run modes: every page throttled, every context tracked
OPEN = []      # the real contexts the running check opened; the runner closes whatever it leaves open
CDP_KEEP = []  # the CDP sessions that hold each page's CPU throttling (a detached session would drop it)


async def throttle_page(ctx, pg):
    """--cpu-throttle N: slow this page's main thread N times, before its first navigation"""
    if MODE["throttle"] > 1:
        cdp = await ctx.new_cdp_session(pg)
        await cdp.send("Emulation.setCPUThrottlingRate", {"rate": MODE["throttle"]})
        CDP_KEEP.append(cdp)


class ThrottledContext:
    """a BrowserContext whose new pages run at the --cpu-throttle rate; everything else passes through"""
    def __init__(self, ctx): self._ctx = ctx
    def __getattr__(self, k): return getattr(self._ctx, k)
    async def new_page(self):
        pg = await self._ctx.new_page()
        # a navigation or an action (a screenshot, a click, a locator read) may take long on a slow runner (CI) or a
        # loaded PC: 90 s each (Playwright's 30 s defaults failed home's first goto at 100% host load, and on the
        # round-2 merge at 4x a full-page screenshot in `pages` and a locator read in `no_js`); patience only, every
        # condition is the same, and a check's own limit still bounds it
        pg.set_default_navigation_timeout(90000)
        pg.set_default_timeout(90000)
        await throttle_page(self._ctx, pg)
        return pg


class TrackedBrowser:
    """the Browser the checks get: its contexts are throttled and tracked, so the runner closes any a check leaves open"""
    def __init__(self, b): self._b = b
    def __getattr__(self, k): return getattr(self._b, k)
    async def new_context(self, **kw):
        c = await self._b.new_context(**kw)
        OPEN.append(c)
        return ThrottledContext(c)


def host_load():
    """the host's CPU load now (Windows: busy share over 0.5 s from GetSystemTimes; elsewhere the 1-minute load average)"""
    n = os.cpu_count() or 1
    try:
        if platform.system() == "Windows":
            import ctypes
            from ctypes import wintypes
            def times():
                i, k, u = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
                ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
                v = lambda f: (f.dwHighDateTime << 32) | f.dwLowDateTime
                return v(i), v(k), v(u)
            i0, k0, u0 = times(); time.sleep(0.5); i1, k1, u1 = times()
            total = (k1 - k0) + (u1 - u0)  # kernel time includes idle time
            return f"{n} logical CPUs, load {100 * (1 - (i1 - i0) / total) if total else 0:.0f}%"
        la = os.getloadavg()[0]
        return f"{n} logical CPUs, 1-min load average {la:.2f} ({la / n * 100:.0f}% of them)"
    except Exception as e:
        return f"{n} logical CPUs, load unknown ({type(e).__name__})"


def pin_cores(n):
    """--cores N: this process (and so the Playwright driver and Chromium it starts) runs on the last N logical CPUs"""
    total = os.cpu_count() or 1
    cpus = list(range(max(0, total - n), total))
    if hasattr(os, "sched_setaffinity"): os.sched_setaffinity(0, set(cpus)); return cpus
    if platform.system() == "Windows":
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        if k32.SetProcessAffinityMask(ctypes.c_void_p(k32.GetCurrentProcess()), ctypes.c_size_t(sum(1 << c for c in cpus))): return cpus
    return None


def launch_args():
    return GPU_ARGS if MODE["gl"] == "gpu" else SWIFTSHADER_ARGS


def mode_line():
    gl = "real GPU (" + " ".join(GPU_ARGS) + ")" if MODE["gl"] == "gpu" else "SwiftShader (ANGLE; CI's software GL; 2D canvas on the CPU)"
    th = f"{MODE['throttle']:g}x (CDP Emulation.setCPUThrottlingRate on every page)" if MODE["throttle"] > 1 else "off"
    cores = f" · browser pinned to logical CPUs {MODE['cores']}" if MODE["cores"] else ""
    return f"renderer {gl} · CPU throttle {th}{cores} · check limit {MODE['check_timeout']:.0f} s · host: {host_load()}"


class CheckTimeout(Exception):
    pass


# What a long check has finished so far, with the seconds each part took. A check that walks many pages calls note()
# after each one; if the check then runs into its limit, the timeout names its last parts beside the line it stopped
# on. (18 Dec 2026: CI stopped draw_rest at 600 s "at r = await pg.evaluate(DRAW_REST)", which is every one of its 24
# walks: the log could not say which pages had been slow.) --notes prints each part as it is finished.
NOTES = []


def note(text):
    NOTES.append(text)
    if MODE["notes"]: print(f"  · {text}", flush=True)


async def bounded(aw, what, limit=20):
    """an input dispatch (CDP touch, a tap) that must answer within `limit` s: CI's run hung 25 minutes in overture_tap,
    the first check that dispatches touches; a stuck dispatch now fails at once with its name instead of eating the job"""
    try:
        return await asyncio.wait_for(aw, limit)
    except asyncio.TimeoutError:
        raise AssertionError(f"{what} did not return in {limit} s (the renderer did not acknowledge the input)")


async def run_one(c, b):
    """run one check under the hard limit; on a hang, name the line it hung on and cancel it"""
    NOTES.clear()
    task = asyncio.ensure_future(c(b))
    limit = max(MODE["check_timeout"], LIMITS.get(c.__name__, 0))
    done, _ = await asyncio.wait({task}, timeout=limit)
    if task in done: return task.result()
    where = ""
    for f in task.get_stack(limit=1):
        where = f" at {Path(f.f_code.co_filename).name}:{f.f_lineno} `{linecache.getline(f.f_code.co_filename, f.f_lineno).strip()[:140]}`"
    task.cancel()
    await asyncio.wait({task}, timeout=20)
    so_far = f"; finished before that ({len(NOTES)} part(s), the last ones): {'; '.join(NOTES[-8:])}" if NOTES else ""
    raise CheckTimeout(f"timed out after {limit:.0f} s{where}{so_far}")


async def close_leftovers():
    """close every context the last check left open; False if one hung"""
    ok = True
    for c in OPEN:
        try: await asyncio.wait_for(c.close(), 25)
        except asyncio.TimeoutError: ok = False
        except Exception: pass
    OPEN.clear(); CDP_KEEP.clear()
    return ok


async def open_page(b, path, w, h, *, dpr=1, touch=False, reduced=False, js=True, init=None, errs=None, loaded=True):
    """a fresh context at w x h, the page loaded: until site.js has run and, on any page whose HTML starts its
    scripts after the first paint (`script[data-after-paint]`: Home's drawing and instruments, Lifecycles' gap.js and site.js),
    until every script that tag lists has run (HOME_ENGINES; true at once on a page without the tag). v2x r3: was Home
    only; Lifecycles moved its scripts after the paint (system r3, r3-perf), so a check acting on the desk right after
    'load' must not run before gap.js."""
    ctx = await b.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr, has_touch=touch, is_mobile=touch,
                              reduced_motion="reduce" if reduced else "no-preference", java_script_enabled=js)
    if js: await ctx.add_init_script(SCRIPTS_RAN)  # cheap; records every <script src> that loads or fails, on any page
    if init: await ctx.add_init_script(init)
    pg = await ctx.new_page()
    if errs is not None: pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    await pg.goto(f"{BASE}/{path}", wait_until="load")
    if js and loaded: await until(pg, LOADED, 15000)
    if js and loaded: await until(pg, HOME_ENGINES, int(15000 * max(1.0, MODE["throttle"])))  # a check that needs them asserts them
    return ctx, pg


BOX = """(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
  const x0 = Math.max(0, r.left), y0 = Math.max(0, r.top), x1 = Math.min(innerWidth, r.right), y1 = Math.min(innerHeight, r.bottom);
  return [x0, y0, x1 - x0, y1 - y0].map(v => Math.round(v * 2) / 2); }"""


async def still_shot(pg, sel, path, pause=None):
    """a screenshot of an instrument that may be moving (round 2, CI): press its Pause control if it has one showing,
    wait for two equal boxes 150 ms apart, then a clipped page.screenshot with animations disabled; motion resumes
    afterwards. Never Locator.screenshot, whose 'element is stable' wait never ends on a running instrument under
    software GL (CI: 'waiting for element to be stable', 30 s). Returns whether it paused."""
    await pg.evaluate("(s) => document.querySelector(s).scrollIntoView({block: 'center', behavior: 'instant'})", sel)
    btn = pg.locator(pause).first if pause else None
    paused = bool(btn and await btn.count() and await btn.is_visible())
    if paused: await btn.click()
    box, last = None, None
    for _ in range(40):
        box = await pg.evaluate(BOX, sel)
        if box == last: break
        last = box; await pg.wait_for_timeout(150)
    if box and box[2] >= 1 and box[3] >= 1:
        await pg.screenshot(path=str(path), clip={"x": box[0], "y": box[1], "width": box[2], "height": box[3]}, animations="disabled", timeout=60000)
    if paused: await btn.click()
    return paused


# round 2 (CI): what a swarm lab is doing when a check of it fails (its counters, visibility, quality, the page's frames)
LAB_STATE = """(async () => { const r = document.querySelector('[data-swarm-live]'); if (!r) return null; const c = r.querySelector('canvas'), b = (c || r).getBoundingClientRect(), q = s => (r.querySelector(s) || {}).textContent || '';
  const n = await new Promise(res => { let k = 0; const t0 = performance.now(); const f = () => { k++; if (performance.now() - t0 < 1000) requestAnimationFrame(f); else res(k); }; requestAnimationFrame(f); });
  return { inflight: q('[data-sw-inflight]').trim(), state: q('[data-sw-state]').trim(), cls: r.className, quality: r.dataset.swQuality, cap: r.dataset.swCap || null,
    hidden: document.hidden, canvas: [Math.round(b.top), Math.round(b.bottom)], vh: innerHeight, y: Math.round(scrollY), raf_per_s: n }; })()"""


def lab_why(st, errs, fr=None):
    """round 2 (CI): a swarm lab failure, explained from the page: the frames after the action, the lab's state, page errors"""
    s = []
    if fr: s.append(f"{len(fr)} page frames over {fr[-1][0] - fr[0][0]} ms, in flight {fr[0][1]} -> {fr[-1][1]} ({len({x[1] for x in fr})} distinct values)")
    s.append(f"lab {st}")
    s.append(f"page errors {errs[:3] if errs else 'none'}")
    return "; ".join(s)


# ---------------------------------------------------------------- the checks
CHECKS = []
def check(fn): CHECKS.append(fn); return fn


# the 404: what it says of the address, and what lies over it (the caption, the row of links, the edge)
NF_SAYS = r"""() => { const q = s => document.querySelector(s), box = r => [r.left, r.top, r.right, r.bottom].map(Math.round), hit = (a, b) => a[2] > b[0] && b[2] > a[0] && a[3] > b[1] && b[3] > a[1];
  const shown = e => { let o = 1; for (let n = e; n; n = n.parentElement) o *= +getComputedStyle(n).opacity; return o > .95 && e.getBoundingClientRect().width > 8; };
  const lines = e => { const n = document.createRange(); n.selectNodeContents(e); return [...n.getClientRects()].map(box); };
  const live = !q('.rc').matches('.is-off'), says = live ? [...q('.nf-tag').children] : [q('.notfound-log')], cap = box(q('.rc-cap').getBoundingClientRect()), row = box(q('.nf-more').getBoundingClientRect()), all = says.flatMap(lines);
  return { live, shown: says.every(shown), text: says.map(e => e.textContent).join(' ').replace(/\s+/g, ' '), cap, lines: all, under: all.filter(l => hit(l, cap) || hit(l, row) || l[0] < 0 || l[2] > innerWidth || l[3] > q('.rc').getBoundingClientRect().bottom) }; }"""


async def notfound_reason(b, bad):
    """22 Dec 2026: the 404 says why the address stopped, clear of the caption, the links and the edge, on every
    phone. At 320 x 568 the caption lay over 'Reason: unknown route.'"""
    said = []
    for w, h in ((320, 520), (320, 568), (360, 560), (375, 553), (390, 664), (390, 844), (760, 568), (1024, 600)):
        ctx, pg = await open_page(b, "unknown-path/very-long-address-missing-abcdefghijk", w, h, touch=w < 500, reduced=True)
        ok = await until(pg, f"document.querySelector('.rc').matches('.is-off, .is-on') && ({NF_SAYS})().shown", patience(20000))
        await pg.wait_for_timeout(300); g = await pg.evaluate(NF_SAYS); await ctx.close()
        if not ok or "unknown route" not in g["text"] or g["under"]: bad.append(f"404@{w}x{h}: the reason the address stopped is not in the clear {g}")
        said.append(f"{w}x{h} {'in the ring' if g['live'] else 'under the words'}")
    print("notfound_reason: clear of the caption at", ", ".join(said))


@check
async def pages(b):
    """every page at 1440 and 390: 0 console errors, no horizontal overflow and no empty gutter, no forbidden strings, the team only on Company"""
    bad404 = []
    await notfound_reason(b, bad404)
    assert not bad404, "\n  ".join(bad404)
    report = {}
    for w, h in ((1440, 1000), (390, 844)):
        ctx = await b.new_context(viewport={"width": w, "height": h})
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("response", lambda r: errs.append(f"HTTP {r.status} {r.url}") if r.status >= 400 and r.url.startswith(BASE) and "/404.html" not in r.url else None)
        for name in PAGES:
            await pg.goto(f"{BASE}/{name}.html", wait_until="load")
            await pg.evaluate("document.fonts.ready")
            await pg.wait_for_timeout(2600 if name == "index" else 1200)
            m = await pg.evaluate(LAYOUT)
            bad = sorted(set(FORBIDDEN.findall(m["text"])))
            people = names_outside(m["text"], featured_bylines(f"{name}.html", SITE))  # 18 Dec 2026: Research repeats the byline of the paper's post it features (rules.FEATURED)
            assert not GONE.search(m["text"]), (name, w, "Barnet Sherman must not appear", GONE.findall(m["text"]))
            if name == "company":
                missing = [n for n in TEAM_NAMES if n not in m["text"]]
                assert not missing, ("company page must carry the whole team", missing)
            elif not name.startswith("blog/"):
                assert not people, (name, w, "team names outside company.html and the blog", people)
            await pg.evaluate("if (document.activeElement instanceof HTMLElement) document.activeElement.blur()")
            await pg.screenshot(path=str(OUT / f"{fname(name)}-{w}.png"))
            if w == 1440 and name != "index":
                await pg.screenshot(path=str(OUT / f"{fname(name)}-full.png"), full_page=True)
            report[f"{name}@{w}"] = {"scrollWidth": m["scrollWidth"], "overflow": m["overflow"], "forbidden": bad, "errors": errs[:]}
            assert m["scrollWidth"] <= w + 1, (name, w, m["scrollWidth"])
            # (integrate hc15) and the page fills the window: where no scrollbar takes width (this browser hides them, as
            # phones and overlay scrollbars do) nothing may reserve an empty gutter (Home's gutter kept for every browser
            # stood as a 15 px strip of paper beside every band: scrollWidth 1425 at 1440, 375 at 390)
            if m["clientWidth"] >= m["innerWidth"]:
                assert m["scrollWidth"] >= m["innerWidth"] - 1, (name, w, "an empty gutter: the layout is narrower than the window", m["scrollWidth"], m["innerWidth"])
            assert not m["overflow"], (name, w, m["overflow"])
            assert not bad, (name, w, bad)
            assert not errs, (name, w, errs)
            errs.clear()
        await ctx.close()
    (OUT / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("pages: 0 console errors, no horizontal overflow, no empty gutter, no forbidden strings at 1440 and 390")


@check
async def home(b):
    """the homepage systems as one page at 1440: the first screen, the night room's five steps, the sessions
    record, the nav, the swarm lab, the chain (the running ledger left Home on 1 Nov; hc11: the stack chapter left Home,
    whose hero's second button goes to Platform: the explorer's keys, boundary and readout are checked on Platform §01,
    its one page: platform_spec; hc13r: Home draws no proof chart, the chart's keyboard is checked on Proof: interior;
    Home's lab follows one proposal by itself, quietly, once it is well in view, and rests in its follow view: HOME-2,
    also lab_act). 15 Dec 2026: the overture left Home. What the first part of this check held of it is read on the new
    page: the first screen's parts whole and where they belong (it was: five beats, the stats clear of the globe), the
    drawing's five steps walked in order by the scroll and its pause control (it was: the scene index and the story's
    pause), the record's figures, hedge, split and way to Proof where they stand now, in #lifecycles (it was: scene 4),
    and six chapters in order (it was five)."""
    errs = []
    ctx, pg = await open_page(b, "index.html", 1440, 900, init=EVENTS, errs=errs)
    gone = await pg.evaluate("[...document.querySelectorAll('.loader, .story, canvas.story-gl')].length + (document.body.classList.contains('is-loading') ? 1 : 0)")
    assert not gone, "a loading curtain or the overture is back on Home (.loader, .story or body.is-loading)"
    hero = await hero_ready(pg)
    hi = hero_issues("index.html@1440x900", hero)
    assert not hi, "home: the first screen:\n  " + "\n  ".join(hi)
    await pg.screenshot(path=str(OUT / "home-first-screen.png"), animations="disabled")
    live = await room_ready(pg, "home@1440")
    if live:
        for i in range(1, 6):
            await room_step(pg, i)
            await pg.screenshot(path=str(OUT / f"security-s{i}.png"), animations="disabled")
        control = pg.locator(".nw-motion")
        await control.click()
        await expect(control).to_have_text("Play motion")
        await control.click()
        await expect(control).to_have_text("Pause motion")
    # the sessions record (#oxa-sessions, in #lifecycles): every figure the page derives from it equals it, the hedge
    # stands in the claim's own line ("proof-of-concept", "not a forecast"), the regime split is the record's, the way to
    # Proof is there, and Home draws no second chart (hc13r, HOME-1; the record stood in the overture's scene 4 until 15 Dec 2026)
    rc = await pg.evaluate(RECORD)
    num = lambda v: str(int(v)) if float(v).is_integer() else str(v)
    figs = await pg.evaluate("[...document.querySelectorAll('#lifecycles .lc-figs [data-proof]')].map(e => [e.dataset.proof, e.textContent.trim()])")
    assert figs == [["total", num(rc["total"])], ["floor", num(rc["floor"])], ["confirmed", num(rc["confirmed"])], ["total", num(rc["total"])]], ("#lifecycles: the three figures read from the record", figs, "record", rc)
    p4 = await pg.evaluate("""(() => { const c = document.querySelector('#lifecycles'), q = c.querySelector('.lc-proof-q'), sp = c.querySelector('[data-proof="regimes"]');
      return { rec: !!c.querySelector('#oxa-sessions'), charts: document.querySelectorAll('[data-proof-chart]').length,
        hedge: !!q && /proof-of-concept/.test(q.textContent) && /not a forecast/.test(q.textContent), split: sp ? sp.textContent.trim() : null,
        proof: !!q && !!q.querySelector('a[href="evidence.html"]') }; })()""")
    split = capw(words(rc["premium"])) + " premium, " + words(rc["discount"]) + " discount."
    assert p4 == {"rec": True, "charts": 0, "hedge": True, "split": split, "proof": True}, ("#lifecycles carries the record, its hedge, the split and the way to Proof; no chart on Home", p4, "the record's split", split)
    # the nav: the chapter readout replaced the fixed rail; its list names every chapter of the page: six since 15 Dec 2026
    # (security 01, the lab 02, lifecycles 03, governance 04, economics 05, research 06), numbered in order; the readout
    # names the chapter under the bar, and the bar takes a dark band's tone
    chs = await pg.evaluate("[...document.querySelectorAll('main section[data-chapter]')].map(c => [c.id, c.dataset.n])")
    # The chapter marker starts one screen below the hero. #security labels the text inside the sticky stage.
    marker = await pg.locator("#world .nw-mark[data-chapter=Security]").get_attribute("id")
    assert marker and await pg.locator(f'.nav-ch-list a[href="#{marker}"]').count() == 1
    assert chs == [[marker, "01"], ["lc01", "02"], ["lifecycles", "03"], ["governance", "04"], ["economics", "05"], ["research", "06"]], ("Home's chapters, in order and numbered", chs)
    nch = len(chs)
    assert await pg.locator(".nav-ch-list a").count() == nch and await pg.locator(".chapters").count() == 0, ("the readout lists every chapter", nch)
    await pg.evaluate("document.querySelector('#economics').scrollIntoView({behavior: 'instant'})")
    lab = await until(pg, "(() => { const l = document.querySelector('.nav-ch-btn').getAttribute('aria-label') || ''; return l.includes('Why agents') ? l : ''; })()", 4000)
    assert lab, ("chapter readout over #economics", await pg.locator(".nav-ch-btn").get_attribute("aria-label"))
    await pg.evaluate("document.querySelector('.cta-band').scrollIntoView({behavior: 'instant'})")
    assert await until(pg, "document.querySelector('.nav').classList.contains('nav--dark')", 4000), "the bar over the dark close (.cta-band) is not dark"
    # hc5 (home, HC5 item 1): Home §02 drew Platform's engraved stack plate, still, with no explorer on Home. hc11 (home,
    # HC11 item 1): that chapter left Home; the principle stays: Home draws no explorer and does not fetch its engine
    # (arch.js), and the stack is one click away: the hero's "See the stack" goes to Platform, whose hero is the plate and
    # whose §01 is the explorer (its keys and readout: platform_spec)
    plate = await pg.evaluate("""(() => ({ stack: !!document.querySelector('#stack'),
        see: (document.querySelector('.hero .hero-cta a.btn--ghost') || { getAttribute: () => null }).getAttribute('href'),
        arch: document.querySelectorAll('[data-arch], .arch').length,
        fetched: performance.getEntriesByType('resource').map(e => e.name).filter(n => /\\/arch\\.js(\\?|$)/.test(n)) }))()""")
    assert not plate["stack"] and plate["see"] == "platform.html" and plate["arch"] == 0 and not plate["fetched"], ("home: no stack chapter, 'See the stack' goes to Platform, no explorer on Home, arch.js not fetched", plate)
    # swarm lab: runs, announces settlements (at most 4 a second, in the agreed shape), follows by keyboard, halts and drains
    await pg.locator("[data-swarm-live]").scroll_into_view_if_needed()
    # hc13r (home, HOME-2): the lab follows one proposal by itself, quietly (its live region stays empty), then rests;
    # hc22 (home, HC22 4.4): the act leaves the Follow control alone, so it is read from the lab root's data-sw-act
    assert await until(pg, "document.querySelector('[data-swarm-live]').dataset.swAct === 'on'", 4000), "the lab did not follow a proposal by itself"
    assert await pg.evaluate("document.querySelector('[data-sw-say]').textContent === ''"), "the lab's own act announced itself"
    n0 = await pg.evaluate("window.__oxaEv.settled.length")
    await pg.wait_for_timeout(4500)
    s1 = await pg.evaluate("({inflight: document.querySelector('[data-sw-inflight]').textContent, recorded: document.querySelector('[data-sw-recorded]').textContent})")
    assert int(s1["recorded"].replace(",", "")) > 0, s1
    # a stream of announcements (how many a second depends on the frame rate: software GL in CI is slow), never two within 250 ms
    assert await until(pg, f"window.__oxaEv.settled.length - {n0} >= 8", 15000, 200), ("oxa:settled events in view", await pg.evaluate(f"window.__oxaEv.settled.length - {n0}"))
    ev = await pg.evaluate(f"window.__oxaEv.settled.slice({n0})")
    gaps = [e2["at"] - e1["at"] for e1, e2 in zip(ev, ev[1:])]
    assert min(gaps) >= 245, ("oxa:settled closer than 250 ms", min(gaps))
    assert all(re.fullmatch(r"P-\d{5}", e["id"]) and 1 <= e["lane"] <= 5 and isinstance(e["ts"], (int, float)) for e in ev), ev[:3]
    await still_shot(pg, "[data-swarm-live]", OUT / "swarm.png", pause="[data-sw-motion]")  # round 2 (CI): never Locator.screenshot on the running lab
    # hc13r (HOME-2): the act rests in its follow view: the six gates hit, the trace shown (1440); hc22 (HC22 4.4): the
    # control was never pressed and still reads "Follow a proposal" (it answers a reader's own follow only)
    rest = await until(pg, "(() => { const f = document.querySelector('[data-sw-follow]'); return document.querySelector('[data-swarm-live]').dataset.swAct === 'rest' && f.getAttribute('aria-pressed') === 'false' && f.textContent === 'Follow a proposal' && document.querySelectorAll('[data-sw-gates] li.is-hit').length === 6 && !document.querySelector('[data-sw-callout]').hidden; })()", 15000, 200)
    assert rest, ("the lab's act did not rest in its follow view", await pg.evaluate("[document.querySelector('[data-sw-follow]').textContent, document.querySelectorAll('[data-sw-gates] li.is-hit').length]"))
    await pg.locator("[data-sw-follow]").focus(); await pg.keyboard.press("Enter")
    await expect(pg.locator("[data-sw-follow]")).to_have_attribute("aria-pressed", "true")
    await expect(pg.locator("[data-sw-callout]")).to_be_visible()
    await pg.keyboard.press("Escape")
    await expect(pg.locator("[data-sw-callout]")).to_be_hidden()
    assert await pg.evaluate("document.activeElement === document.querySelector('[data-sw-follow]')")
    await pg.locator("[data-sw-halt]").click()
    await expect(pg.locator("[data-sw-state]")).to_have_text("Halted")
    drained = await until(pg, "document.querySelector('[data-sw-inflight]').textContent.trim() === '0' && document.querySelector('[data-sw-banner]').textContent.includes('drained')", 30000, 250)
    assert drained, ("halt did not drain", await pg.evaluate("[document.querySelector('[data-sw-inflight]').textContent, document.querySelector('[data-sw-banner]').textContent]"), lab_why(await pg.evaluate(LAB_STATE), errs))
    # v2x cut, owner's-eye fix (1 Nov): Home's running agent log ("[data-ledger=live]", once home 06) left the page with
    # its stream keyboard; the swarm's announcements are no longer sealed on Home (the lab's trace links to Trust's ledger:
    # swarm_trace_to_ledger), so the ledger answers, the five-announcement test and the stream's keys are not read here.
    assert await pg.locator("[data-ledger=live]").count() == 0, "Home draws a running ledger again: restore its block in `home` (git show e5720dc:tools/verify_v9.py)"
    # chain
    await pg.locator("[data-chain]").scroll_into_view_if_needed()
    await pg.wait_for_timeout(800)
    await expect(pg.locator(".chain-list li")).to_have_count(8)
    await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
    broken3 = await chain_broken_3(pg, "home")
    await pg.locator(".chain-list li:nth-child(3) .ev").fill("REJECTED")
    await expect(pg.locator(".chain-list .is-broken")).to_have_count(6)
    await expect(pg.locator("[data-chain-status]")).to_contain_text(broken3)
    await still_shot(pg, "[data-chain]", OUT / "chain-broken.png")
    await pg.locator("[data-chain-restore]").click()
    await expect(pg.locator(".chain-list .is-broken")).to_have_count(0)
    await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
    await pg.locator("[data-chain-try]").click()
    await expect(pg.locator(".chain-list .is-broken")).to_have_count(6)
    await pg.locator("[data-chain-restore]").click()
    await expect(pg.locator(".chain-list .is-broken")).to_have_count(0)
    await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
    # hc13r (home, HOME-1): Home draws no proof chart (asserted above); its listbox, keyboard and caption readout are
    # checked on Proof, the chart's one page (interior)
    # the film (home.js; the owner, 23 Dec 2026: larger, and out of the page while it plays): the still is the largest
    # thing beside the words; a press lifts it into a player over the page, the site's own file, with its controls.
    # Nothing of the film is asked for before that (playback itself is not asserted: a browser may lack the codec)
    # Returning from the chain moves the camera back through all five stations. Clicking while
    # the still is inert makes Playwright scroll its moving box away from the top again.
    if live: await room_scroll(pg, 0)
    else: await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
    assert await until(pg, """(() => {
      const a = document.querySelector('.hero a.hv-media[data-film]'), r = a.getBoundingClientRect();
      return scrollY === 0 && !a.closest('[inert]') &&
        a.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2));
    })()""", 5000), "the film is unreachable after returning to the first screen"
    asked = await pg.evaluate("performance.getEntriesByType('resource').map(e => e.name).filter(n => /\\.mp4(\\?|$)/.test(n))")
    href = await pg.locator(".hero a.hv-media[data-film]").get_attribute("href")
    await pg.locator(".hero a.hv-media[data-film]").click()
    film = await film_player(pg)
    assert not asked and film["src"] == href and film["w"] >= 1.9 * film["still"] and film["w"] >= .8 * film["vw"], ("the hero's film: nothing asked for before the press, then a player far larger than the still", {"asked before": asked, "href": href, "player": film})
    await film_closes(pg, "the button", lambda: pg.locator("dialog.film .film-close").click())
    await pg.keyboard.press("Enter"); await film_player(pg)                       # from the keyboard, and again: one player, not two
    await film_closes(pg, "Escape", lambda: pg.keyboard.press("Escape"))
    await pg.locator(".hero a.hv-media[data-film]").click(); await film_player(pg)
    await film_closes(pg, "a press beside the player", lambda: pg.mouse.click(4, 4))
    # a double click opens it once and leaves it open and playing (it stopped: the second press fell on the player)
    await pg.evaluate("(() => { window.__stops = 0; document.querySelector('dialog.film video').addEventListener('pause', () => window.__stops++); })()")
    await pg.locator(".hero a.hv-media[data-film]").dblclick(delay=20); await film_player(pg)
    assert await pg.evaluate("window.__stops") == 0, "a double click on the film's still opens it paused"
    await film_closes(pg, "Escape", lambda: pg.keyboard.press("Escape"))
    # closed while it is still opening it turns round where it is: never wider than it had grown
    await pg.locator(".hero a.hv-media[data-film]").click(); await pg.wait_for_timeout(100)
    w = await pg.evaluate("(() => { const v = document.querySelector('dialog.film video'), q = () => v.getBoundingClientRect().width, a = q(); document.querySelector('.film-close').click(); return [a, q()]; })()")
    assert w[1] <= w[0] + 4, ("closed while opening, the film jumps", w)
    assert await until(pg, "!document.querySelector('dialog.film').open", 4000), "closed while opening, the film stays"
    assert not errs, errs
    print(f"home: no curtain, the first screen whole (headline on three lines, paragraph, two buttons, the film's still, three figures, all above the fold), the room's five steps and motion control or verified stills, "
          f"the record read in #lifecycles ({rc['total']} sessions, {rc['premium']} premium; figures, hedge, split, link; no chart on Home), "
          f"{nch} chapters in the nav list, the second button to Platform (no explorer, arch.js not fetched), swarm {len(ev)} events in view (gaps >= {min(gaps):.0f} ms), follow by keyboard, halt drains, "
          f"chain breaks (typed and one-tap) + restores; the lab acted once, quietly, and rested in its follow view; the film's player stands over the page on a press and goes back to its still by its button, Escape and a press beside it")
    await ctx.close()


# 17 Dec 2026 (proof, the evidence room): Proof's first screen is a room of the hall (assets/js/room-proof.js). Where
# the room is pinned, the chart is its first station, drawn on the room's wall (22 Dec); where it is not (no WebGL, a
# window too short to pin, no JavaScript) the chart stands in the hero as before. A check that asks something of the chart first brings
# it on screen the way a reader does, by scrolling; every state is then asked of it as before.
PROOF_ROOM = "document.querySelector('[data-room=proof]')"
async def proof_room_state(pg):
    """Wait until Proof's room has settled (it draws, or it has let go), then say which: 'live' (pinned, the room
    draws), 'pinned' (pinned, the picture is its poster) or '' (the ordinary page)."""
    assert await until(pg, f"(() => {{ const h = {PROOF_ROOM}; return !h || h.classList.contains('is-live') || h.classList.contains('is-off'); }})()", 20000 * max(1.0, MODE["throttle"])), "proof: the room neither went live nor let go"
    await pg.wait_for_timeout(400)
    return await pg.evaluate(f"(() => {{ const h = {PROOF_ROOM}, s = h && h.querySelector('.rp-stage'); return !h || !s || getComputedStyle(s).position !== 'sticky' ? '' : h.classList.contains('is-on') ? 'live' : 'pinned'; }})()")
# to a station of the pinned room (0 the record, 1 the documents, 2 the cost): the page's own
# data-scene-at names where the cost stands (station 2), so a station is half of that for each step
PROOF_STATION = "(k) => { const h = " + PROOF_ROOM + ", r = h.getBoundingClientRect(), f = parseFloat(document.querySelector('#economics').dataset.sceneAt) / 2; scrollTo({ top: scrollY + r.top + (r.height - innerHeight) * f * k, behavior: 'instant' }); }"
# to a station, and wait until the room has drawn it there (under software GL the CPU draws the room a few times a second)
PROOF_AT = "async (k) => { (" + PROOF_STATION + ")(k); const r = window.__rp, t0 = performance.now(); if (!r) return false; let f0 = -1; while (performance.now() - t0 < 30000) { await new Promise(q => setTimeout(q, 60)); if (Math.abs(r.s - k) < 0.004) { if (f0 < 0) f0 = r.frames; else if (r.frames > f0 + 1) return true; } } return false; }"
# the room held between two stations (a reader who stops there is carried to the nearer one), once it has drawn it
PROOF_HELD = "async (v) => { const r = window.__rp, f = r.frames, t0 = performance.now(); r.at(v); while (r.frames < f + 2 && performance.now() - t0 < 30000) await new Promise(q => setTimeout(q, 40)); }"
async def proof_chart_on_screen(pg):
    """Settle the room, then bring the chart on screen if the room is pinned (its first station). Returns the room's state."""
    st = await proof_room_state(pg)
    if st:
        await pg.evaluate(PROOF_STATION, 0)
        assert await until(pg, "(() => { const f = document.querySelector('#performance .pf-record'); return !!f && f.classList.contains('is-here') && getComputedStyle(f).clipPath === 'none'; })()", 6000), "proof: at the top of the page the chart is not whole on the room's stage"
    return st
async def proof_room_cost(pg, tag, reduced, st):
    """Proof 02 where the room is pinned: the index is the room's two towers of a hundred courses and the room plays the scene the
    page's rows played (scroll_scenes): with motion every block is whole as the cost station comes, the count of whole
    blocks never rises on the way, and it ends on the still picture (what the agentic stack keeps); under reduced motion
    the still picture at once. The words say the same either way: 'Eliminated' on the rows that are gone."""
    bad = []
    if st == "live": await pg.evaluate(PROOF_AT, 2)
    else: await pg.evaluate(PROOF_STATION, 2)
    await pg.wait_for_timeout(700)
    em = await pg.evaluate("[...document.querySelectorAll('#economics .pf-ck > div')].map(d => { const e = d.querySelector('.cost-db em'); return e && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' ? e.textContent.trim() : null; })")
    if st != "live": return bad, f"{tag}: the room pinned on its poster; words only ({sum(1 for x in em if x)} rows read Eliminated)"
    z = await pg.evaluate("window.__rp.cost")
    if not z or not z["total"]: return [f"{tag}: the room has no cost blocks"], ""
    if sum(1 for x in em if x) != z["gone"]: bad.append(f"{tag}: {z['gone']} components are gone on the table; the words say Eliminated on {sum(1 for x in em if x)} rows")
    if z["whole"] != z["kept"] or z["open"] != z["total"] - z["kept"]: bad.append(f"{tag}: at the cost station the table is not the still picture ({z['whole']} whole of {z['total']}; the agentic stack keeps {z['kept']})")
    if reduced:
        await pg.evaluate(PROOF_STATION, 1.7); await pg.wait_for_timeout(900)
        m = await pg.evaluate("window.__rp.cost")
        if m["whole"] not in (z["kept"], z["total"]): bad.append(f"{tag}: under reduced motion the table shows {m['whole']} whole blocks on the way (the whole index or the still picture, nothing between)")
        return bad, f"{tag}: the room's table is the still picture at once ({z['whole']} of {z['total']} whole)"
    seq = []
    for k in range(9):
        await pg.evaluate(PROOF_HELD, 1.6 + 0.4 * k / 8)
        seq.append((await pg.evaluate("window.__rp.cost"))["whole"])
    await pg.evaluate("window.__rp.hold = null")
    if seq[0] != z["total"]: bad.append(f"{tag}: as the cost station comes the table does not hold the whole index ({seq[0]} of {z['total']} whole)")
    if any(y > x for x, y in zip(seq, seq[1:])): bad.append(f"{tag}: the count of whole blocks rises on the way down ({seq})")
    if seq[-1] != z["kept"]: bad.append(f"{tag}: the scene does not end on the still picture ({seq[-1]} whole; {z['kept']} kept)")
    if len(set(seq)) < 4: bad.append(f"{tag}: nothing drained between the station coming and reached ({seq})")
    return bad, f"{tag}: the room's table drains {seq[0]} -> {seq[-1]} whole blocks over {len(set(seq))} steps"
async def proof_room_trail(pg, tag, st):
    """Proof 01 where the room is pinned: the three records are the room's sheets and its thread stands on a session's
    row (plate_scenes): the record's last until one is chosen in the chart, then the chosen one; the page's record line
    names the same session."""
    bad = []
    n = await pg.evaluate("JSON.parse(document.getElementById('oxa-sessions').textContent).sessions.length")
    line = "(() => { const s = document.querySelector('[data-proof-rec] > span'); return s ? s.textContent.trim() : null; })()"
    await pg.evaluate(PROOF_STATION, 1); await pg.wait_for_timeout(900)
    day0 = await pg.evaluate(line)
    if not await pg.evaluate("(() => { const c = document.querySelector('#verification > .container'); return c.classList.contains('is-here') && getComputedStyle(c).clipPath === 'none'; })()"): bad.append(f"{tag}: at the verification station its words are not whole on the stage")
    if st == "live" and await pg.evaluate("window.__rp.row") != n - 1: bad.append(f"{tag}: before a session is chosen the thread is on row {await pg.evaluate('window.__rp.row')} (the record's last, {n - 1})")
    await pg.evaluate(PROOF_STATION, 0); await pg.wait_for_timeout(700)
    await pg.evaluate("document.querySelectorAll('#performance .pf-lane')[3].click()"); await pg.wait_for_timeout(300)
    await pg.evaluate(PROOF_STATION, 1); await pg.wait_for_timeout(900)
    day = await pg.evaluate(line)
    if day != "Day 04": bad.append(f"{tag}: Day 04 chosen in the chart; the record line reads {day!r}")
    if st == "live" and await pg.evaluate("window.__rp.row") != 3: bad.append(f"{tag}: Day 04 chosen in the chart; the thread is on row {await pg.evaluate('window.__rp.row')} (3)")
    return bad, f"{tag}: the room's thread stands on {day0}'s row, then on the chosen {day}'s"


@check
async def interior(b):
    """Proof: pointing at a session lights it (and only it) and the lane names its record; Trust: the replay verifies;
    Platform: the explorer is ready. (v2x cut, 1 Nov: Table 1.1 left Proof for readers with JavaScript, it is the <noscript>
    record now; the chart's lanes carry each session, so the hover is on the lane, not on a table row. hc4: the chart is
    the hero and its inspector is gone, so the lane's own text is read.)"""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/evidence.html", wait_until="load")
    await expect(pg.locator("#performance [role=option]")).to_have_count(10)
    room = await proof_chart_on_screen(pg)
    await pg.locator("#performance .pf-lane").nth(2).scroll_into_view_if_needed()
    await expect(pg.locator("#performance .figure-cap--stack.pf-cap")).to_have_count(1)
    cap0 = await pg.evaluate("document.querySelector('#performance .figure-cap--stack.pf-cap').getBoundingClientRect().height")
    await pg.locator("#performance .pf-lane").nth(2).hover()
    await expect(pg.locator("#performance .pf-lane").nth(2)).to_have_class(re.compile(r"\bis-on\b"))
    # hc4 (proof, HC4 item 1): the chart is Proof's hero and has no inspector; the lane in hand names its record (its
    # accessible text) and is the one lit, the others dimmed
    await expect(pg.locator("#performance .pf-lane").nth(2).locator(".sr-only")).to_contain_text("Day 03")
    assert await pg.locator("#performance .pf-lane.is-on").count() == 1 and await pg.locator("#performance [data-proof-chart].has-on").count() == 1
    # hc11 (proof, HC11 item 2): the caption reads the session in hand for sighted visitors (aria-hidden: the lane speaks),
    # its own words step aside, "See the disclosures." stays, and the caption keeps its height (a hidden copy of the
    # longest record holds it)
    await expect(pg.locator("#performance .pf-cap-r")).to_contain_text("Day 03")
    await expect(pg.locator("#performance .pf-cap-r")).to_be_visible()
    await expect(pg.locator("#performance .pf-cap a")).to_be_visible()
    # the evidence room follows the chart: the session in hand is the one whose light stands out on the wall
    if room == "live":
        assert await until(pg, "window.__rp && window.__rp.sel === 2", 3000), "proof: Day 03 is in hand in the chart; the room lights session " + str(await pg.evaluate("window.__rp && window.__rp.sel"))
    assert await pg.locator("#performance .pf-cap-r").get_attribute("aria-hidden") == "true"
    assert abs(await pg.evaluate("document.querySelector('#performance .figure-cap--stack.pf-cap').getBoundingClientRect().height") - cap0) < 0.5, "proof: the caption's readout changed its height"
    # hc13r (integrate; home's HOME-1 took the chart off Home §03, where its keyboard was checked until hc12): the chart is a
    # listbox of the ten sessions with one tab stop; arrows select (the selected option carries its record; no inspector
    # row), the caption reads it with its height held, Escape clears and the caption returns to its height
    await pg.mouse.move(5, 450)
    opts = pg.locator("#performance [role=listbox] [role=option]")
    await expect(opts).to_have_count(10)
    assert await pg.locator('#performance [role=option][tabindex="0"]').count() == 1, "proof: the listbox has more or fewer than one tab stop"
    await opts.nth(0).focus(); await pg.keyboard.press("ArrowRight")
    await expect(opts.nth(1)).to_have_attribute("aria-selected", "true")
    await expect(opts.nth(1)).to_contain_text("Day 02")
    await expect(pg.locator("#performance .pf-cap-r")).to_be_visible()
    await expect(pg.locator("#performance .pf-cap-r")).to_contain_text("Day 02")
    assert abs(await pg.evaluate("document.querySelector('#performance .figure-cap--stack.pf-cap').getBoundingClientRect().height") - cap0) < 0.5, "proof: the caption's readout (keyboard) changed its height"
    assert await pg.locator(".pf-read").count() == 0
    await pg.keyboard.press("Escape")
    await expect(pg.locator('#performance [role=option][aria-selected="true"]')).to_have_count(0)
    await expect(pg.locator("#performance .pf-cap-r")).to_be_hidden()
    if room == "live": assert await until(pg, "window.__rp.sel === -1", 3000), "proof: no session is in hand in the chart; the room still lights one"
    assert abs(await pg.evaluate("document.querySelector('#performance .figure-cap--stack.pf-cap').getBoundingClientRect().height") - cap0) < 0.5, "proof: the caption did not return to its height"
    await pg.goto(f"{BASE}/trust.html", wait_until="load")
    await expect(pg.locator("[data-ledger=replay] .lt-rec")).to_have_count(9)
    await expect(pg.locator("[data-ledger=replay] [data-lt-state]")).to_contain_text("Chain intact")  # hc2: Home's words (was "Chain ✓ · 9 records verify")
    await pg.locator("[data-lt-verify]").click()
    await expect(pg.locator("[data-ledger=replay] [data-lt-state]")).to_contain_text("Verified here · 8 of 8 links hold", timeout=10000)
    await pg.goto(f"{BASE}/platform.html", wait_until="load")
    await pg.evaluate("document.querySelector('#architecture .arch').scrollIntoView({block: 'center', behavior: 'instant'})")
    assert await until(pg, "!!document.querySelector('#architecture .arch.is-wide.is-ready')", 10000), "platform explorer not ready"
    assert await pg.locator("#architecture .arch-layer").count() == 8
    assert not errs, errs
    print(f"proof ({'the room ' + room if room else 'the ordinary page'}): a session lights on hover (one lane lit), its lane names Day 03 and the caption reads it (height held); the listbox: one tab stop, ArrowRight selects Day 02 (the caption reads it, height held), Escape clears; trust: 9-record trace verifies 8 of 8 links; platform: explorer ready with 8 layers")
    await ctx.close()


# the replay's selected record and its first broken one (ids), and whether that one lies inside the strip's view
TT_FIRST = """(() => { const l = document.querySelector('[data-ledger=replay]'), v = l.querySelector('.lt-view'), f = l.querySelector('.lt-rec.is-broken'), s = l.querySelector('.lt-rec.is-sel');
  const id = el => el ? ((el.querySelector('.lt-id') || {}).textContent || '').trim() : null, vr = v.getBoundingClientRect(), fr = f ? f.getBoundingClientRect() : null;
  return { first: id(f), sel: id(s), inView: !!fr && fr.left >= vr.left - 1 && fr.right <= vr.right + 1 }; })()"""


@check
async def trust_tamper(b):
    """Trust's record can be broken and Verify shows it (v2x tests pass, 30 Oct; EVOLVE Trust: 'Try to change the past'):
    typing over a record voids the verdict ('Edited · not verified'); Verify then fails from the edited record on (the
    state names the first broken record; every record from it on, the last ones in order, is marked broken) and selects
    that first broken record; Restore puts the excerpt back and Verify holds again ('8 of 8 links hold'). v2x r2: at
    1024x768, from the hero's way in, Enter in the edited field verifies,
    the cause is selected inside the strip's view, and Tab from the edited field reaches Verify.
    The hashes are real SHA-256 computed in the page, so this is the chain's own tamper evidence, not a canned state.
    v2x r5 (system r5, r5-perf issue 4): Trust starts ledger.js and trust.js after its first paint (afterpaint.js), so
    'load' no longer means they have run, and the hero's "Try to change the past" is the plain #ledger link (no edit)
    until trust.js arrives, by design. Each leg waits, as open_page does, until every script the after-paint tag lists
    has run before it acts (integrate r5: the 1024 leg clicked the link ~40 ms before trust.js, 3 of 8 runs).
    v2x hc2 (proof; HC2 director item 5, one chain vocabulary): the resting state reads "Chain intact" and a break reads
    "Chain broken at #<id> · every later link fails" (Home's words; no count), so the check reads the id from the state and
    asserts from the marks that the chain breaks at the edited record and every record after it is marked."""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script(SCRIPTS_RAN)
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/trust.html#ledger", wait_until="load")
    assert await until(pg, HOME_ENGINES, int(15000 * max(1.0, MODE["throttle"]))), "trust.html: the after-paint scripts (ledger.js, site.js, trust.js) did not all run"
    lt, state = pg.locator("[data-ledger=replay]"), pg.locator("[data-ledger=replay] [data-lt-state]")
    await expect(lt.locator(".lt-rec")).to_have_count(9)
    await expect(state).to_contain_text("Chain intact")  # hc2 (proof): one chain vocabulary with Home
    await pg.locator("[data-lt-edit]").click()
    await pg.wait_for_timeout(300)
    await pg.keyboard.type("council · approved", delay=15)
    await expect(state).to_contain_text(re.compile(r"edited · not verified", re.I))
    await expect(pg.locator("[data-lt-restore]")).to_be_visible()
    await pg.locator("[data-lt-verify]").click()
    await expect(state).to_contain_text(re.compile(r"Chain broken at #[0-9a-f]{4} · every later link fails", re.I), timeout=15000)
    said = await state.text_content()
    m = re.search(r"#([0-9a-f]{4})", said, re.I)
    marks = await pg.evaluate("[...document.querySelectorAll('[data-ledger=replay] .lt-rec')].map(li => ({ id: (li.querySelector('.lt-id') || {}).textContent, broken: li.classList.contains('is-broken'), edited: li.classList.contains('is-edited') }))")
    broken = [k for k, x in enumerate(marks) if x["broken"]]
    first = next((k for k, x in enumerate(marks) if x["edited"]), None)
    assert m and broken and broken == list(range(broken[0], 9)), ("the broken marks do not match the verdict: every record from the first broken one on must be marked", said, marks)
    assert first is not None and broken[0] == first and marks[first]["id"].lower().lstrip("#") == m[1].lower(), ("the chain must break at the edited record", said, marks)
    # v2x r2 (proof; r2-mobile): Verify selects the cause, the first broken record (the inspector opens on it)
    fb = await pg.evaluate(TT_FIRST)
    assert fb["sel"] and fb["sel"] == fb["first"], ("after a failing Verify the selected record must be the first broken one", fb)
    # v2x r1 (proof; jury A11, Trust's screenshot moment): every broken record shows the hash it produces now beside its
    # seal, and the inspector, on a broken record, shows that same hash
    nw = await pg.evaluate("""(() => { const l = document.querySelector('[data-ledger=replay]'), s = l.querySelector('.lt-rec.is-sel.is-broken'), t = s && s.querySelector('.lt-now');
      return { now: l.querySelectorAll('.lt-now').length, broken: l.querySelectorAll('.lt-rec.is-broken').length, sel: t ? t.textContent.trim() : null,
               insp: (l.querySelector('[data-f="hash"] b') || {}).textContent || null }; })()""")
    assert nw["now"] == nw["broken"] and nw["sel"] and nw["insp"] == nw["sel"], ("sealed vs now: one '.lt-now' per broken record, and the inspector's hash on a broken record is its '.lt-now'", nw)
    await pg.locator("[data-lt-restore]").click()
    await expect(lt.locator(".lt-rec.is-edited")).to_have_count(0)
    await expect(lt.locator(".lt-now")).to_have_count(0)
    await pg.locator("[data-lt-verify]").click()
    await expect(state).to_contain_text("Verified here · 8 of 8 links hold", timeout=15000)
    await expect(lt.locator(".lt-rec.is-broken")).to_have_count(0)
    assert not errs, errs
    await ctx.close()
    # v2x r2 (proof; r2-mobile, r2-a11y): at 1024x768, from the hero's way in: Enter in the edited field verifies; the cause
    # (the first broken record) is selected and lies inside the strip's view (it had scrolled off the left edge); Restore
    # holds; then Tab from the edited field reaches Verify
    ctx = await b.new_context(viewport={"width": 1024, "height": 768}, has_touch=True)
    await ctx.add_init_script(SCRIPTS_RAN)
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/trust.html", wait_until="load")
    assert await until(pg, HOME_ENGINES, int(15000 * max(1.0, MODE["throttle"]))), "trust.html@1024x768: the after-paint scripts did not all run"
    lt, state = pg.locator("[data-ledger=replay]"), pg.locator("[data-ledger=replay] [data-lt-state]")
    await expect(lt.locator(".lt-rec")).to_have_count(9)
    await pg.locator("a[data-lt-go]").click(); await pg.wait_for_timeout(1500)
    await pg.keyboard.type("council · approved", delay=15)
    await expect(state).to_contain_text(re.compile(r"edited · not verified", re.I))
    await pg.keyboard.press("Enter")
    await expect(state).to_contain_text(re.compile(r"Chain broken at #[0-9a-f]{4}", re.I), timeout=15000)
    await pg.wait_for_timeout(900)  # the strip scrolls the cause into view
    fb2 = await pg.evaluate(TT_FIRST)
    assert fb2["sel"] and fb2["sel"] == fb2["first"] and fb2["inView"], ("1024x768: Enter verifies, and the first broken record is selected inside the strip's view", fb2)
    await pg.locator("[data-lt-restore]").click()
    await expect(lt.locator(".lt-rec.is-edited")).to_have_count(0)
    await pg.locator("[data-lt-edit]").focus(); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(400)
    await pg.keyboard.type("x", delay=10); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(200)
    tab = await pg.evaluate("(() => { const a = document.activeElement; return !!a && a.hasAttribute('data-lt-verify'); })()")
    assert tab, "1024x768: Tab from the edited field does not reach Verify"
    # v2x r3 (proof; r3-a11y S1, r3-motion): no trap inside the record. From Verify, four more Tabs (a record, Event,
    # Detail, then out) leave [data-ledger]; r2's fields were Tab stops that cycled inside it
    left = []
    for _ in range(4):
        await pg.keyboard.press("Tab"); await pg.wait_for_timeout(80)
        left.append(await pg.evaluate(TAB_STEP))
    assert not left[-1]["inLedger"], ("1024x768: four Tabs after Verify must leave the record ([data-ledger])", [x["d"] for x in left])
    assert not errs, errs
    await ctx.close()
    print(f"trust_tamper: an edit voids the verdict; Verify fails from the edited record ({said.strip()}) and selects it; {nw['now']} records show the hash they produce now, the inspector the same {nw['sel']}; "
          f"Restore clears them, then Verify: 8 of 8 links hold; 1024x768: Enter verifies, the cause {fb2['sel']} selected inside the strip, Tab reaches Verify, four more leave the record ({left[-1]['d']})")


# ---- the keyboard can always leave: a Tab walk reaches the footer, and no stop repeats within one cycle (v2x r3)
TAB_STEP = r"""(() => { const a = document.activeElement; if (!a || a === document.body) return { id: 0, d: 'BODY', skip: false, legal: false, inLedger: false };
  window.__twN = window.__twN || 0; if (!a.__tw) a.__tw = ++window.__twN;
  const t = (a.getAttribute('aria-label') || a.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40);
  return { id: a.__tw, d: a.tagName.toLowerCase() + (a.id ? '#' + a.id : '') + ' ' + JSON.stringify(t),
    skip: /^Skip to content/i.test(t), legal: a.matches('.footer-legal > summary'), inLedger: !!a.closest('[data-ledger]') }; })()"""
TAB_PAGES = [("trust.html", 80, 60), ("index.html", 120, 90)]  # (page, presses, 'Legal & disclosures' reached by)
# v2x r4 (platform; r4-a11y moderate, WCAG 2.4.11): the desk's sticky head never hides the control Shift+Tab lands on
DESK_SIZES = ((1440, 900), (1024, 900), (1024, 768))
DESK_LIST = r"""() => { const d = document.querySelector('.desk');
  const f = [...d.querySelectorAll('a[href], button, input, [tabindex]')].filter(e => e.tabIndex >= 0 && !e.disabled && e.checkVisibility());
  f.forEach((e, i) => e.setAttribute('data-tw', i)); return f.map(e => (e.getAttribute('aria-label') || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 30)); }"""
DESK_PLACE = r"""([i, where]) => { const e = document.querySelector(`[data-tw="${i}"]`), r = e.getBoundingClientRect();
  const nav = document.querySelector('header.nav').getBoundingClientRect();
  scrollTo({ top: scrollY + (where === 'head' ? r.top - nav.bottom - 8 : r.bottom - nav.bottom - 6), behavior: 'instant' }); }"""
DESK_COVER = r"""() => { const e = document.activeElement, r = e.getBoundingClientRect(), hr = document.querySelector('.desk-head').getBoundingClientRect();
  let covered = 0;
  for (const fx of [0.1, 0.5, 0.9]) for (const fy of [0.1, 0.5, 0.9]) { const x = r.left + r.width * fx, y = r.top + r.height * fy;
    if (y < 0 || y > innerHeight) { covered++; continue; } const h = document.elementFromPoint(x, y); if (!(h === e || e.contains(h))) covered++; }
  return { focus: (e.getAttribute('aria-label') || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 30), i: e.getAttribute('data-tw'), covered,
           stuck: Math.abs(hr.top - document.querySelector('header.nav').getBoundingClientRect().bottom) < 2 }; }"""


@check
async def tab_walk(b):
    """v2x r3 (proof; r3-a11y S1 and r3-motion, WCAG 2.1.1/2.1.2): from a fresh page, Tab up to N times. 'Legal &
    disclosures' (the footer's last summary) is reached within the budget, and between two visits of 'Skip to content'
    (one cycle) no element takes focus twice. Trust: 80 presses, the footer by 60 (31-stop cycle at 1440, 25 at 390;
    r2's record trapped focus and never reached the footer in 140). Home: v2x r4 (proof; r4-a11y minor) the chain is one
    roving Tab stop (the record numbers) and its sixteen fields are out of the Tab order until used, so the footer by 90
    in 120 presses (press 70 at 1440 and 66 at 390 when tightened; r3's chain fields made it 85 / 73, budget 160 in 200).
    Not 'no element focused more than twice in 80 presses': the skip link correctly comes round three or four times in
    80 on a short page.
    v2x r4 (platform; r4-a11y moderate, WCAG 2.4.11): Lifecycles at 1440x900, 1024x900 and 1024x768: with each desk
    control just under the sticky head (its top 8 px under the bar) or its bottom 6 px under the bar, focus the next
    control without scrolling and press Shift+Tab: the control that takes focus is never covered at all nine sample
    points (by the head, the bar or the screen's edge). Based on platform's .shots/v2x/work/platform/r4/desk_probe.py
    (0 of 9 points covered at every size)."""
    bad, said = [], []
    for path, n, by in TAB_PAGES:
        for w, h in ((1440, 900), (390, 844)):
            ctx, pg = await open_page(b, path, w, h)
            await pg.wait_for_timeout(1000)
            seq = []
            for _ in range(n):
                await pg.keyboard.press("Tab"); await pg.wait_for_timeout(40)
                seq.append(await pg.evaluate(TAB_STEP))
            await ctx.close()
            legal = next((k + 1 for k, x in enumerate(seq) if x["legal"]), None)
            skips = [k + 1 for k, x in enumerate(seq) if x["skip"]]
            rep, seen = [], {}
            for k, x in enumerate(seq):
                if x["skip"]: seen = {}
                if x["id"] and x["id"] in seen: rep.append(f"{x['d']} at presses {seen[x['id']]} and {k + 1}")
                if x["id"]: seen[x["id"]] = k + 1
            if legal is None or legal > by: bad.append(f"{path}@{w}x{h}: 'Legal & disclosures' reached at press {legal} (by {by} expected); skip link at {skips[:4]}; last stops {[x['d'] for x in seq[-4:]]}")
            if rep: bad.append(f"{path}@{w}x{h}: {len(rep)} element(s) took focus twice within one cycle, e.g. {rep[:3]}")
            said.append(f"{path}@{w}: footer at {legal}, cycle {skips[1] - 1 if len(skips) > 1 else '?'}")
    for w, h in DESK_SIZES:
        ctx, pg = await open_page(b, "lifecycles.html", w, h)
        await pg.evaluate("document.querySelector('.desk').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(1000)
        names = await pg.evaluate(DESK_LIST)
        legs, worst, other = 0, 0, 0
        for i in range(len(names) - 1):
            for where in ("head", "edge"):
                await pg.evaluate(DESK_PLACE, [i, where]); await pg.wait_for_timeout(250)
                await pg.evaluate(f"document.querySelector('[data-tw=\"{i + 1}\"]').focus({{preventScroll: true}})")
                await pg.keyboard.press("Shift+Tab"); await pg.wait_for_timeout(900)
                s = await pg.evaluate(DESK_COVER); legs += 1; worst = max(worst, s["covered"]); other += s["i"] != str(i)
                if s["covered"] >= 9: bad.append(f"lifecycles.html@{w}x{h} ({where}): Shift+Tab from {names[i + 1]!r} focused {s['focus']!r} hidden at all 9 points (head stuck: {s['stuck']})")
        await ctx.close()
        if len(names) < 2: bad.append(f"lifecycles.html@{w}x{h}: {len(names)} desk controls found")
        said.append(f"lifecycles@{w}x{h}: {legs} Shift+Tab legs over {len(names)} desk controls, worst {worst} of 9 points covered"
                    + (f" ({other} landed outside the listed controls)" if other else ""))
    assert not bad, "tab_walk:\n  " + "\n  ".join(bad)
    print("tab_walk: " + "; ".join(said) + "; no stop twice in a cycle")


# hc3 (proof, home): Home §06's records carry Trust's ids (#4f23 ... #4f2a) and the break speaks Trust's words: it names
# the record where the chain broke by its id and says every later link fails (was "Chain broken at record 03"). The
# checks below break the third record, so they read its id from the page and expect the sentence that names it.
CHAIN_ID3 = "(() => { const e = document.querySelector('.chain-list li:nth-child(3) .i'); return e ? e.textContent.trim() : ''; })()"


async def chain_broken_3(pg, tag):
    """the sentence the status must read once the third record is changed: 'Chain broken at #4f25 · every later link
    fails' (the id read from the page; Home's ids start with '#', as Trust's)"""
    i3 = await pg.evaluate(CHAIN_ID3)
    assert i3.startswith("#") and len(i3) > 1, f"{tag}: the third record's id reads {i3!r} (Trust's ids, '#4f25', expected)"
    return f"Chain broken at {i3} · every later link fails"


CHAIN_AT = """(sel) => { const e = document.querySelector(sel); return !!e && document.activeElement === e; }"""
CHAIN_STOPS = """() => ({ fields: [...document.querySelectorAll('.chain-list .ev, .chain-list .what')].filter(f => f.tabIndex >= 0).length,
  stops: [...document.querySelectorAll('.chain-list .i[role="button"]')].filter(i => i.tabIndex === 0).length,
  numbers: document.querySelectorAll('.chain-list .i[role="button"]').length })"""


@check
async def chain_keys(b):
    """v2x r4 (proof; r4-a11y minor, Home §06): the chain is one roving Tab stop. On a fresh Home no record's Event or
    Detail is a Tab stop and exactly one record number ('Edit #4f23') is; ArrowDown twice reaches the third record's
    number (#4f25), Enter puts the caret in its Detail, typing breaks the chain there (the status names #4f25; hc3: Trust's
    ids), Escape returns to the number; after Restore and 'Change a record' (the third), Tab from Restore lands on the
    third record's number. At 1440 and 390 (where 05-08 are folded and the
    arrows skip them). Based on proof's .shots/v2x/work/proof/r4/chain_probe.py. verify_v9 `home` keeps the pointer path
    (fill 'REJECTED' into record 03's Event, the one-tap Alter, Restore)."""
    said = []
    for w, h, touch in ((1440, 900, False), (390, 844, True)):
        ctx, pg = await open_page(b, "index.html", w, h, dpr=2 if touch else 1, touch=touch)
        await pg.locator("[data-chain]").scroll_into_view_if_needed()
        await expect(pg.locator("[data-chain].chain-ready")).to_have_count(1)
        await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
        st = await pg.evaluate(CHAIN_STOPS)
        assert st["fields"] == 0 and st["stops"] == 1 and st["numbers"] == 8, f"chain_keys@{w}: {st} (want no field in the Tab order, one roving stop of 8 record numbers)"
        r1, r3 = ".chain-list li:nth-child(1) .i", ".chain-list li:nth-child(3) .i"
        broken3 = await chain_broken_3(pg, f"chain_keys@{w}")
        await pg.focus(r1)
        await pg.keyboard.press("ArrowDown"); await pg.keyboard.press("ArrowDown"); await pg.wait_for_timeout(80)
        assert await pg.evaluate(CHAIN_AT, r3), f"chain_keys@{w}: ArrowDown x2 from record 01 did not reach record 03's number"
        await pg.keyboard.press("Enter"); await pg.wait_for_timeout(120)
        assert await pg.evaluate(CHAIN_AT, ".chain-list li:nth-child(3) .what"), f"chain_keys@{w}: Enter on record 03's number did not put the caret in its Detail"
        await pg.keyboard.type("altered", delay=15)
        await expect(pg.locator("[data-chain-status]")).to_contain_text(broken3)
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(80)
        assert await pg.evaluate(CHAIN_AT, r3), f"chain_keys@{w}: Escape in record 03's Detail did not return to its number"
        await pg.locator("[data-chain-restore]").click()
        await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
        await pg.locator("[data-chain-try]").click()
        await expect(pg.locator("[data-chain-status]")).to_contain_text(broken3)
        await pg.focus("[data-chain-restore]"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(80)
        assert await pg.evaluate(CHAIN_AT, r3), f"chain_keys@{w}: Tab from Restore after 'Alter record 03' did not land on record 03's number"
        st2 = await pg.evaluate(CHAIN_STOPS)
        await pg.locator("[data-chain-restore]").click()
        await expect(pg.locator("[data-chain-status]")).to_contain_text("Chain intact")
        await ctx.close()
        assert st2["stops"] == 1, f"chain_keys@{w}: {st2['stops']} record numbers are Tab stops after the walk (want 1)"
        said.append(f"{w}: 0 fields and 1 of 8 numbers in the Tab order; Down x2, Enter, type, Escape, Alter, Tab from Restore all land on the third record ({broken3.split()[3]}, named by the break)")
    print("chain_keys: " + "; ".join(said))


# the contrast of every visible text run in the chain's broken records against the colour actually under it: the
# element's own and its ancestors' backgrounds composited from the first opaque one up (a translucent tint counts), the
# text colour composited over that; 4.5:1, or 3:1 for large text (24 px, or 18.66 px at 600+)
CHAIN_BROKEN_CONTRAST = """() => { const P = c => { const m = (c || '').match(/[\\d.]+/g); if (!m || m.length < 3) return null; const v = m.map(Number); return [v[0], v[1], v[2], v.length > 3 ? v[3] : 1]; };
  const over = (t, u) => [0, 1, 2].map(i => t[i] * t[3] + u[i] * (1 - t[3])).concat(1);
  const lin = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); };
  const L = c => .2126 * lin(c[0]) + .7152 * lin(c[1]) + .0722 * lin(c[2]);
  const under = el => { const ls = []; for (let e = el; e; e = e.parentElement) { const c = P(getComputedStyle(e).backgroundColor); if (c && c[3] > 0) { ls.push(c); if (c[3] >= .999) break; } }
    let base = [255, 255, 255, 1]; for (let i = ls.length - 1; i >= 0; i--) base = ls[i][3] >= .999 ? ls[i] : over(ls[i], base); return base; };
  const rows = [...document.querySelectorAll('.chain-list > li.is-broken')].filter(li => li.getClientRects().length);
  const out = [], seen = new Set();
  for (const li of rows) { const tw = document.createTreeWalker(li, NodeFilter.SHOW_TEXT);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) { const el = n.parentElement; if (!n.data.trim() || seen.has(el)) continue; seen.add(el);
      if (!el.checkVisibility({opacityProperty: true, visibilityProperty: true})) continue;
      const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
      const s = getComputedStyle(el); if (s.clipPath && s.clipPath !== 'none') continue;
      const bg = under(el), fg0 = P(s.color); if (!fg0) continue; const fg = fg0[3] < .999 ? over(fg0, bg) : fg0;
      const a = L(fg), b = L(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
      const px = parseFloat(s.fontSize), large = px >= 24 || (px >= 18.66 && +s.fontWeight >= 600);
      out.push({row: li.querySelector('.i') ? li.querySelector('.i').textContent.trim() : '?', el: el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : ''),
                text: n.data.trim().slice(0, 24), color: s.color, under: 'rgb(' + bg.slice(0, 3).map(Math.round).join(', ') + ')', ratio: Math.round(ratio * 100) / 100, need: large ? 3 : 4.5}); } }
  return {rows: rows.length, runs: out}; }"""


@check
async def chain_contrast(b):
    """v2x r5 (system; r5-a11y moderate, Home §06): after 'Alter record 03' every visible text run in a broken record
    (number, agent, event, detail, flag, new hash) reads at 4.5:1 or better (3:1 if large) against the colour actually
    under it, translucent fills composited (v2's rgba(217,103,93,.055) tint put the red text at 4.39:1); and a broken
    record is still marked as broken by something other than its text colour (a fill, an edge or an outline). At 1440 and
    390. Based on system's .shots/v2x/work/system-r5/probe1.py chain()."""
    said = []
    for w, h, touch in ((1440, 900, False), (390, 844, True)):
        ctx, pg = await open_page(b, "index.html", w, h, dpr=2 if touch else 1, touch=touch)
        await pg.locator("[data-chain]").scroll_into_view_if_needed()
        await expect(pg.locator("[data-chain].chain-ready")).to_have_count(1)
        await pg.locator("[data-chain-try]").click()
        await expect(pg.locator("[data-chain-status]")).to_contain_text(await chain_broken_3(pg, f"chain_contrast@{w}"))
        await pg.wait_for_timeout(600)  # the row's own transitions (colour, edge) settle
        r = await pg.evaluate(CHAIN_BROKEN_CONTRAST)
        mark = await pg.evaluate("""() => { const li = document.querySelector('.chain-list > li.is-broken'); if (!li) return null; const s = getComputedStyle(li);
          const clear = c => !c || /^rgba\\(\\d+, \\d+, \\d+, 0\\)$/.test(c) || c === 'transparent';
          return {fill: !clear(s.backgroundColor), edge: s.boxShadow !== 'none' || ['Top', 'Right', 'Bottom', 'Left'].some(k => parseFloat(s['border' + k + 'Width']) > 0 && !clear(s['border' + k + 'Color'])),
                  outline: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0}; }""")
        await pg.locator("[data-chain-restore]").click()
        await ctx.close()
        low = [x for x in r["runs"] if x["ratio"] < x["need"]]
        assert r["rows"] >= 1 and r["runs"], f"chain_contrast@{w}: no broken record to read after 'Alter record 03' ({r['rows']} rows)"
        assert not low, f"chain_contrast@{w}: {len(low)} text runs in broken records under their minimum: " + "; ".join(
            f"record {x['row']} {x['el']} '{x['text']}' {x['color']} on {x['under']} = {x['ratio']}:1 (need {x['need']})" for x in low[:6])
        assert mark and (mark["fill"] or mark["edge"] or mark["outline"]), f"chain_contrast@{w}: a broken record has no fill, edge or outline of its own ({mark}): only its text colour says it is broken"
        said.append(f"{w}: {r['rows']} broken records, {len(r['runs'])} text runs, lowest {min(x['ratio'] for x in r['runs'])}:1, marked by {'/'.join(k for k, v in mark.items() if v)}")
    print("chain_contrast: " + "; ".join(said))


@check
async def desk(b):
    """the desk on Lifecycles runs after a deep link (its clock has left 09:30)
    17 Dec 2026 (rooms/lifecycles): #lc01 is the head of the track in the page's room now, six screens above the desk (it
    was the section just above it). site.js holds a deep link's landing until the reader's first input, so a scripted
    scroll made before the page's scripts have started is taken back to the anchor, and from there the desk is out of
    view. The same is asked, in the order a reader meets it: the page's scripts have started and the room is live or has
    stood down; the deep link has landed on its anchor and stayed (the head of the track at the top of the window, under
    the bar's scroll padding at most); the reader goes down to the desk (one wheel tick is their input, then the desk is
    brought into view); 5 s later its clock has left 09:30."""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/lifecycles.html#lc01", wait_until="load")
    await until(pg, LOADED, 15000); await until(pg, LR_SETTLED, int(20000 * max(1.0, MODE["throttle"])), 100)
    await pg.wait_for_timeout(2700)   # site.js watches a deep link's landing for 2.5 s
    land = await pg.evaluate("(() => { const m = document.querySelector('#lc01'); return { top: Math.round(m.getBoundingClientRect().top), sp: parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0 }; })()")
    assert -2 <= land["top"] <= land["sp"] + 2, ("lifecycles.html#lc01 did not land on the head of the track and stay", land)
    await pg.mouse.move(700, 450); await pg.mouse.wheel(0, 120); await pg.wait_for_timeout(200)
    await pg.locator("[data-gap]").scroll_into_view_if_needed()
    await pg.wait_for_timeout(5000)
    info = await pg.evaluate("({time: document.querySelector('[data-gap-time]').textContent, log: document.querySelectorAll('.desk-log li').length, state: document.querySelector('[data-gap-state]').textContent})")
    assert info["time"] != "09:30 ET", info
    # v2x r3 (platform; r3-motion minor): with Follow centred in the viewport, Pause is on screen under the bar and answers
    # at its centre (it had sat under the bar or off screen while the walk ran)
    await pg.evaluate("document.querySelector('[data-gap-follow]').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(600)
    mo = await pg.evaluate(GAP_MOTION)
    assert mo["inside"] and mo["hit"], ("1440x900: with Follow centred, Pause must lie under the bar inside the viewport and answer at its centre", mo)
    await still_shot(pg, "[data-gap]", OUT / "desk.png", pause="[data-gap-motion]")
    assert not errs, errs
    print("desk:", info, "; Pause in view under the bar with Follow centred")
    await ctx.close()


GAP_MOTION = r"""(() => { const m = document.querySelector('[data-gap-motion]'), n = document.querySelector('header.nav') || document.querySelector('.nav');
  const r = m.getBoundingClientRect(), bar = n.getBoundingClientRect().bottom, e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return { box: [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)], bar: Math.round(bar), vh: innerHeight,
    inside: r.top >= bar - 1 && r.bottom <= innerHeight + 1 && r.left >= 0 && r.right <= innerWidth, hit: !!e && (e === m || m.contains(e)) }; })()"""
DESK_HEAD = "(() => Math.round(document.querySelector('.desk-head').getBoundingClientRect().height))()"


# Request access as it stands: the path that is chosen, the letter on the page, the email behind the button
ACCESS_STATE = """() => { const q = s => document.querySelector(s), t = e => e ? e.textContent.replace(/[\\s\\u2060]+/g, ' ').trim() : '', m = q('[data-mailto]'), b = q('[data-letter-body]');
  const shown = e => !!e && e.getClientRects().length > 0, c = q('input[name=interest]:checked');
  return { path: c ? c.value : '', subject: t(q('[data-letter-subject]')), letter: b.textContent, open: !q('form[data-access]').hidden, ready: q('.form-ok').classList.contains('show'), final: q('[data-letter]').classList.contains('is-final'),
    link: m.getAttribute('href') || '', title: t(q('[data-result-title]')), note: t(q('[data-form-note]')), noteTop: Math.round(q('[data-form-note]').getBoundingClientRect().top), buttonTop: Math.round(q('button[type=submit]').getBoundingClientRect().top),
    take: [...document.querySelectorAll('[data-take]')].filter(shown).map(e => e.dataset.take), focus: document.activeElement.value || document.activeElement.className, on: (() => { const e = c && c.closest('.opt').getBoundingClientRect(); return !!e && e.height > 0 && e.top >= 0 && e.bottom <= innerHeight; })() }; }"""


async def access_whole(b, inbox, attest):
    """22 Dec 2026: a letter that does not fit a mail link is never cut. It used to be: a long organization and
    role in Japanese (nine encoded characters a letter), no message at all, and the prepared email lost half the attestation,
    the reply address and the signature. Now the note before the button says so before the press; the result shows the whole
    letter, copies it whole, and its email has the address and the subject and no half of a body. Just within the limit the
    link carries the whole letter; one character more and it is the other way. Without a clipboard the text is selected. The
    whole message is compared, to its last character, on the page, in what was copied and in what is selected."""
    ctx, pg = await open_page(b, "access.html#investors", 390, 844, touch=True)
    try: await ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE); granted = True
    except Exception: granted = False
    norm = lambda t: t.replace("\r\n", "\n").replace("\ufffd", "\ud83d")      # (a lone half of an emoji is sent on as the replacement character)
    flat = lambda t: " ".join(norm(t).split())
    async def fill(name, org, role, msg, tick=True):
        for sel, v in (("#name", name), ("#email", "anna@example.org"), ("#org", org), ("#role", role), ("#msg", msg)): await pg.fill(sel, v)
        await pg.select_option("#assets", index=3)
        await pg.locator('input[name="accredited"]').set_checked(tick)
        return await pg.evaluate(ACCESS_STATE)
    async def press():
        await pg.locator('button[type="submit"]').click(); await expect(pg.locator("form[data-access]")).to_be_hidden()
        return await pg.evaluate(ACCESS_STATE)
    org, role = "国際金融市場における資産運用業務および投資調査に関する共同研究開発推進委員会東京事務局" * 2, "国際金融市場における資産運用業務および投資調査に関する共同研究開発推進委員会東京事務局長兼代表取締役執行役員研究開発担当責任者"
    cases = (("a long organization and role in Japanese, no message", "山田杏奈", org, role, ""),
             ("a message of 1,200 characters", "Test Person", "Example Partners", "Managing Director", ("Custody — timeline — mandate. " * 40)[:1180] + " Its very last word."),
             ("half an emoji at the end of the message", "Test Person", "Example Partners", "", "🖋" * 200 + "\ud83d"))
    for what, name, o, r, msg in cases:
        before = await fill(name, o, r, msg)
        assert "too long for a link to your mail app" in before["note"] and "Nothing is sent until you send it." in before["note"] and before["noteTop"] < before["buttonTop"], (what, "the page does not say before the press that the letter is too long for a mail link", before["note"])
        g = await press()
        assert g["link"].startswith(f"mailto:{inbox}?subject=") and "&body=" not in g["link"] and len(g["link"]) <= 1900, (what, "the email of a long letter is not the address and the subject alone", g["link"][:200], len(g["link"]))
        whole = [name, o, r, norm(msg), attest, "Please reply to anna@example.org."]
        assert all(x in norm(g["letter"]) for x in whole) and g["letter"].endswith("\n\n" + name), (what, "the letter on the page is not whole", g["letter"][-260:])
        assert g["take"] == ["letter", "address"] and "copy" in g["title"].lower(), (what, "the text cannot be copied", g["take"], g["title"])
        await pg.locator('[data-take="letter"]').click()
        assert await until(pg, "/^Copied|is selected/.test(document.querySelector('[data-result-body]').textContent)", patience(3000)), (what, "nothing says that the text was copied")
        copied = "Copied" in await pg.locator("[data-result-body]").inner_text(); assert copied or not granted, (what, "the browser allows a copy and the page did not make one")
        if copied:
            got = norm(await pg.evaluate("navigator.clipboard.readText()"))
            assert got == norm(g["letter"]), (what, "what was copied is not the letter", got[-200:])
        await pg.evaluate("Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })")
        await pg.locator('[data-take="letter"]').click(); await pg.wait_for_timeout(100)
        sel = await pg.evaluate("[getSelection().toString(), document.querySelector('[data-result-body]').textContent]")
        assert flat(sel[0]) == flat(g["letter"]) and "selected" in sel[1], (what, "without a clipboard the whole text is not selected", sel[0][-200:], sel[1])
        await pg.evaluate("delete navigator.clipboard")
        assert inbox not in await pg.evaluate("document.body.innerText"), "the inbox address is visible"
        await pg.locator("[data-form-edit]").click()
        assert not (await pg.evaluate(ACCESS_STATE))["take"], (what, "the form is open again and the buttons that copy the old letter still show")
    # the limit itself: the longest message whose link still holds the whole letter, then one letter more
    lo, hi = 0, 1200
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if "too long" in (await fill("Test Person", "E" * 110, "", "a" * mid))["note"]: hi = mid - 1
        else: lo = mid
    st = await fill("Test Person", "E" * 110, "", "a" * lo); assert "Nothing is sent until you send it." in st["note"] and "too long" not in st["note"], st["note"]
    g = await press(); body = urllib.parse.unquote(g["link"].split("&body=", 1)[1])
    assert len(g["link"]) == 1900 and body.replace("\r\n", "\n") == g["letter"] and attest in body and body.endswith("\r\n\r\nTest Person") and "Please reply to anna@example.org." in body and g["title"] == "Your draft is ready.", ("the longest letter a link holds is not whole in it", len(g["link"]), body[-200:], g["take"])
    await pg.locator("[data-form-edit]").click()
    assert "too long" in (await fill("Test Person", "E" * 110, "", "a" * (lo + 1)))["note"], "one letter over the limit is not said"
    await ctx.close()
    return f"over 1,900 encoded characters ({len(cases)} letters) the page says so first, shows the letter whole and copies it; at 1,900 the link holds all of it"


@check
async def access_one_path(b):
    """22 Dec 2026: the path that is chosen, the letter and the prepared email never disagree, and nothing entered is lost. A
    link to another path while a draft is ready opens the form on that path, with its choice focused and on screen, and takes
    the old email back; so does a link to the path the address already names, when another was chosen by hand. Back straight
    after such a link leaves the choice it has focused on screen (it was up to 1,700 px away). A link opened in another tab
    changes nothing here. After Back from another page the letter is written from the entries. A reload, of the form or of a
    prepared letter, gives back every entry, the tick and the choice made by hand (it emptied the form), and the letter reads
    as before it. What comes back, by a reload or by the history, is the request as it was last left: never words since
    deleted, a tick since taken back, or an older entry's request; and a visit through a link starts empty. The pages are
    opened without WebGL: it is the form that is looked at, and on CI's software renderer the room behind it is most of the
    work (with it this ran into the ten minutes a check has)."""
    def agree(what, g, path):
        ok = g["path"] == path and g["subject"].endswith("· " + path)
        if g["ready"]: ok = ok and urllib.parse.quote(path) in g["link"]
        else: ok = ok and g["open"] and not g["final"] and not g["link"].startswith("mailto:")
        assert ok, (what, f"the path, the letter and the email do not agree on {path!r}", {k: g[k] for k in ("path", "subject", "link", "open", "ready", "final")})
    # from the page's foot, where the link is: Back returns there
    follow = "(id) => { document.querySelectorAll('footer details').forEach(d => { d.open = true; }); scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }); document.querySelector(`footer a[href$='#${id}']`).click(); }"
    ENTRIES = "() => { const f = document.querySelector('form[data-access]'), v = k => f.elements.namedItem(k).value; return [...['interest', 'name', 'email', 'organization', 'role', 'assets', 'message'].map(v), f.elements.namedItem('accredited').checked]; }"
    async def visit(w, h):
        errs = []; ctx, pg = await open_page(b, "access.html#lifecycles", w, h, touch=w < 500, errs=errs, init=NO_GL)
        state = lambda: pg.evaluate(ACCESS_STATE)
        async def pick(v): await pg.evaluate("v => document.querySelector(`input[value='${v}']`).click()", v)
        async def shown(what, path):
            g = await state(); agree(f"{w}: {what}", g, path)
            assert g["focus"] == path and g["on"], (w, what, "the choice is not focused and on screen", g["focus"], g["on"], await pg.evaluate("[scrollY, document.activeElement.getBoundingClientRect().top]"))
            return g
        await pick("Qualified investor")
        for sel, v in (("#name", "Robin Example"), ("#email", "robin@example.org"), ("#org", "Example Partners"), ("#role", "Head of Research"), ("#msg", "This matters:\nline two, to its last word")): await pg.fill(sel, v)
        await pg.select_option("#assets", index=3); await pg.locator('input[name="accredited"]').set_checked(True)
        entered = await pg.evaluate(ENTRIES); assert all(entered), entered
        await pg.locator('button[type="submit"]').click(); g = await state(); agree(f"{w}: prepared", g, "Qualified investor"); assert g["ready"], g
        # the link to the path the address names, opened in another tab
        await pg.evaluate("document.querySelectorAll('footer details').forEach(d => { d.open = true; })")
        for tries in range(3):   # 25 Dec 2026: once in five runs on GitHub the browser opened no tab for the click; what the click may change here is asserted below either way
            try:
                async with ctx.expect_page(timeout=patience(5000)) as other: await pg.locator("footer a[href$='#lifecycles']").first.click(modifiers=["Control"])
                break
            except PlaywrightTimeout:
                assert tries < 2, (w, "a link held with Control opens no other tab, three times")
                print(f"access_one_path: {w}: no tab after click {tries + 1}, once more", flush=True)
        await (await other.value).close(); await pg.bring_to_front(); await pg.wait_for_timeout(patience(200)); now = await state()
        assert all(now[k] == g[k] for k in ("path", "letter", "link", "ready", "final", "subject")), (w, "a link opened in another tab changed the request in this one", {k: now[k] for k in ("path", "ready", "link")})
        await pg.evaluate(follow, "managers"); await pg.wait_for_timeout(patience(400)); g = await shown("a link to another path while the draft is ready", "Manager platform")
        assert "This matters" in g["letter"] and "Robin Example" in g["letter"], (w, "what was typed is lost", g["letter"])
        await pg.evaluate("history.back()"); await pg.wait_for_timeout(patience(700)); await shown("Back straight after the link", "Bring a lifecycle")
        assert (await pg.evaluate(ENTRIES))[1:] == entered[1:], (w, "Back lost an entry", await pg.evaluate(ENTRIES))
        await pick("Qualified investor"); await pg.locator('button[type="submit"]').click()
        await pg.evaluate(follow, "lifecycles"); await pg.wait_for_timeout(patience(400)); await shown("a link to the path the address already names", "Bring a lifecycle")
        await pick("Platform partnership"); await pg.goto(f"{BASE}/company.html", wait_until="load"); await pg.go_back(wait_until="load"); await pg.wait_for_timeout(patience(500))
        g = await state(); agree(f"{w}: after Back", g, "Platform partnership")
        assert (await pg.evaluate(ENTRIES))[1:] == entered[1:] and "Robin Example" in g["letter"], (w, "after Back from another page an entry is gone", await pg.evaluate(ENTRIES))
        await pick("Qualified investor"); before = (await state())["letter"]
        for what, ready in (("a reload of the form", False), ("a reload of a prepared letter", True)):
            if ready: await pg.locator('button[type="submit"]').click(); assert (await state())["ready"], (w, "not prepared")
            await pg.reload(wait_until="load"); await pg.wait_for_timeout(patience(400)); g = await state(); agree(f"{w}: after {what}", g, "Qualified investor")
            got = await pg.evaluate(ENTRIES); assert got == entered, (w, f"{what} lost what was entered", got, entered)
            assert g["letter"] == before and g["open"], (w, f"after {what} the letter is another one", g["letter"][:200])
        # as it was last left, however soon: words deleted, the tick taken back, and a reload at once (nothing awaited in between)
        await pg.fill("#msg", "Shorter"); await pg.locator('input[name="accredited"]').set_checked(False); await pg.reload(wait_until="load"); await pg.wait_for_timeout(patience(400))
        got = await pg.evaluate(ENTRIES); assert got[6:] == ["Shorter", False], (w, "a reload at once brought back words since deleted, or a tick since taken back", got)
        # two entries of the history, an older note and tick on the first: from another page back past the newer one, then forward
        tick = pg.locator('input[name="accredited"]')
        await pg.fill("#msg", "An older note"); await tick.set_checked(True); await pg.evaluate(follow, "managers"); await pg.wait_for_timeout(patience(400))
        await pg.fill("#msg", "The newer note"); await tick.set_checked(False); await pg.goto(f"{BASE}/company.html", wait_until="load")
        await pg.evaluate("history.go(-2)"); await pg.wait_for_url("**/access.html#lifecycles", wait_until="load"); await pg.wait_for_timeout(patience(500))
        got = await pg.evaluate(ENTRIES); assert got[6:] == ["The newer note", False], (w, "Back past the newer entry brought back the older request", got)
        agree(f"{w}: Back past the newer entry", await state(), "Qualified investor")      # the kind chosen by hand at this address, when it was left
        await pg.evaluate("history.forward()"); await pg.wait_for_timeout(patience(600)); await pg.locator('button[type="submit"]').click(); g = await state(); agree(f"{w}: Forward, prepared", g, "Manager platform")
        mailed = urllib.parse.unquote(g["link"])
        assert g["ready"] and all("The newer note" in t and "older" not in t and "accredited" not in t for t in (g["letter"], mailed)), (w, "Forward prepared the older request", g["letter"][-300:], mailed[-300:])
        # a visit through a link starts empty, and the two do not touch each other: Back to the first finds it whole when nothing was
        # entered in the second (it was emptied, where the browser itself had put it back), and when something was; Forward finds the second
        first = await pg.evaluate(ENTRIES); await pg.goto(f"{BASE}/company.html", wait_until="load")
        await pg.evaluate('document.querySelector(`.nav a[href$="access.html"]`).click()'); await pg.wait_for_url("**/access.html", wait_until="load"); await pg.wait_for_timeout(patience(400))
        got = await pg.evaluate(ENTRIES); assert not any(got), (w, "a new visit found the entries of an earlier one", got)
        for said in ("", "A second request"):
            if said: await pg.fill("#msg", said)
            await pg.evaluate("history.go(-2)"); await pg.wait_for_url("**/access.html#managers", wait_until="load"); await pg.wait_for_timeout(patience(500))
            got = await pg.evaluate(ENTRIES); assert got == first, (w, f"Back over a second visit ({said or 'left empty'}) does not find the first request", got, first)
            await pg.evaluate("history.go(2)"); await pg.wait_for_url("**/access.html", wait_until="load"); await pg.wait_for_timeout(patience(500))
            got = await pg.evaluate(ENTRIES); assert got[6] == said and not any(got[1:6]), (w, "Forward does not find the second visit as it was left", got)
        assert not errs, errs
        await ctx.close()
    # the page is there before its script: what is typed by then stands, and the rest of the request comes back around it
    async def late():
        ctx, pg = await open_page(b, "access.html#investors", 390, 844, touch=True, init=NO_GL); gate = asyncio.Event()
        await pg.fill("#name", "Robin Example"); await pg.fill("#msg", "The first draft")
        async def hold(route, _request=None): await gate.wait(); await route.continue_()
        await pg.route("**/js/access.js*", hold); await pg.reload(wait_until="commit"); await pg.wait_for_selector("#msg", state="visible"); await pg.wait_for_timeout(patience(400))
        await pg.locator("#msg").click(); await pg.keyboard.type("Typed before the script"); gate.set(); await pg.wait_for_load_state("load"); await pg.wait_for_timeout(patience(500))
        got = await pg.evaluate(ENTRIES); assert got[6] == "Typed before the script" and got[1] == "Robin Example" and got[0] == "Qualified investor", ("390", "the script wrote over what was typed before it came, or did not bring back the rest", got)
        assert "Typed before the script" in (await pg.evaluate(ACCESS_STATE))["letter"], "the letter is not written from the fields"
        await ctx.close()
        # and on a first visit, where only the box had been ticked by then, the kind the address names is chosen and stays so
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True); await ctx.add_init_script(NO_GL); pg = await ctx.new_page(); gate = asyncio.Event()
        await pg.route("**/js/access.js*", hold); await pg.goto(f"{BASE}/access.html#managers", wait_until="commit"); await pg.wait_for_selector("#msg", state="visible"); await pg.wait_for_timeout(patience(400))
        await pg.locator('input[name="accredited"]').click(); gate.set(); await pg.wait_for_load_state("load"); await pg.wait_for_timeout(patience(500))
        for what in ("on a first visit", "after a reload of it"):
            g, got = await pg.evaluate(ACCESS_STATE), await pg.evaluate(ENTRIES); agree(f"390: {what}, ticked before the script", g, "Manager platform"); assert got[7] is True and "accredited" in g["letter"], (what, "the tick set before the script is gone", got)
            if what == "on a first visit": await pg.reload(wait_until="load"); await pg.wait_for_timeout(patience(500))
        await ctx.close()
    # from the plain page, whose foot led to a path, Back returns to the foot, and the focus to the link there: on screen also when the
    # link had been followed from a prepared letter, and the form, open again, has made the page longer
    async def plain(reduced, ready):
        ctx, pg = await open_page(b, "access.html", 390, 844, touch=True, reduced=reduced, init=NO_GL); await pg.fill("#msg", "A note")
        if ready:
            await pg.evaluate("document.querySelector(`input[value='Qualified investor']`).click()"); await pg.fill("#name", "Robin Example"); await pg.fill("#email", "robin@example.org"); await pg.locator('button[type="submit"]').click()
        await pg.evaluate(follow, "lifecycles"); await pg.wait_for_timeout(patience(500)); foot = await pg.evaluate("[scrollY, document.documentElement.scrollHeight]")
        await pg.evaluate("history.back()"); await pg.wait_for_timeout(patience(1600))
        at = await pg.evaluate("(() => { const a = document.activeElement, r = a.getBoundingClientRect(); return [location.hash, a.getAttribute('href') || a.tagName, r.top >= 0 && r.bottom <= innerHeight, scrollY, document.querySelector('#msg').value]; })()")
        assert at[0] == "" and at[1].endswith("#lifecycles") and at[2] and at[4] == "A note", ("390" + (", reduced motion" if reduced else "") + (", from a prepared letter" if ready else ""), "Back to the plain page does not return to the link that was followed", at, foot)
        await ctx.close()
    await side_by_side([lambda w=w, h=h: visit(w, h) for w, h in ((390, 844), (1440, 900), (320, 520))] + [late] + [lambda r=r, y=y: plain(r, y) for r in (False, True) for y in (False, True)])
    print("access_one_path: a followed path, Back and a link in another tab leave the choice, the letter and the email agreed, the choice on screen; a reload and a way back give the request as it was last left; a new visit starts empty")


@check
async def access(b):
    """the access form: every linked path preselects its choice (on load and on hashchange); the draft goes to the
    data-contact inbox with the path in its subject and a letter for a body (greeting, who and what, the reply address,
    the name last; the attestation only when the box is ticked; no 'key: value' lines); the mailto URL holds the whole
    letter or, over 1,900 encoded characters, none of it (access_whole); the result panel takes focus and shows the letter
    addressed to 'OpenEXA' (the inbox is never visible text); edit restores the input; on a phone the six choices are
    shown by name (the path list above is not drawn), a link to a path lands on its choice and the letter's ask line says
    what that path asks for (v2x cut, 1 Nov: the four descriptions left the page at every width); on a phone held
    sideways (844x390) the letter beside the form fits the screen and the line being typed stays in view (v2x r2)"""
    # 22 Dec 2026 (quality round): opened without a path, no kind of request is chosen for the reader; the letter keeps its
    # blank for it, a press says what is missing (the choices as one field, the first of them focused) and the note on
    # what the button does stands before the button, over it or beside it. On a phone the first field to type in is on the
    # first screen, and the letter stands under the form (access_phone)
    for w, h in ((1440, 900), (390, 844)):
        ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
        pg = await ctx.new_page(); errs0 = []
        pg.on("pageerror", lambda e: errs0.append(str(e)))
        await pg.goto(f"{BASE}/access.html", wait_until="load"); await pg.wait_for_timeout(500)
        a0 = await pg.evaluate("""(() => { const q = s => document.querySelector(s), R = s => q(s).getBoundingClientRect(), n = R('#name'), m = R('#msg'), l = R('[data-letter]'), nt = R('[data-form-note]'), b = R('button[type=submit]');
          return { picked: document.querySelectorAll('input[name=interest]:checked').length, ask: q('[data-letter-body] [data-slot=ask]').textContent.replace(/\\s+/g, ' '), name: Math.round(n.bottom), vh: innerHeight,
            before: nt.bottom <= b.top + 1 || (nt.right <= b.left + 1 && nt.top < b.bottom && nt.bottom > b.top), under: b.bottom <= l.top + 1 && m.bottom <= nt.top + 1, note: q('[data-form-note]').textContent.replace(/\\s+/g, ' ').trim(), noteSize: parseFloat(getComputedStyle(q('[data-form-note]')).fontSize) }; })()""")
        assert a0["picked"] == 0 and a0["ask"] == "… (choose a request)", (w, "a kind of request is chosen for the reader", a0)
        assert a0["name"] <= a0["vh"], (w, "the first field to type in is below the first screen", a0)
        assert a0["before"] and "your own mail" in a0["note"] and "Nothing is sent" in a0["note"] and a0["noteSize"] >= 16, (w, "what the button does is not said, readably, before it", a0)
        if w < 500: assert a0["under"], (w, "the letter does not stand under the form", a0)
        await pg.locator('button[type="submit"]').click(); await pg.wait_for_timeout(200)
        no = await pg.evaluate("[document.querySelector('#interest').getAttribute('aria-invalid'), (document.querySelector('#interest-err') || {}).textContent, document.activeElement.name, document.querySelector('form[data-access]').hidden]")
        assert no == ["true", "Choose what you are requesting.", "interest", False], (w, "a press without a kind of request", no)
        assert not errs0, errs0
        await ctx.close()
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/access.html#managers", wait_until="load")
    await expect(pg.locator('input[value="Manager platform"]')).to_be_checked()
    # v2x tests pass (30 Oct): the other paths, by hashchange (the footer, /for-investors and the pages link to them)
    for hid, val in (("partners", "Platform partnership"), ("investors", "Qualified investor"), ("documents", "Confirmations and ledger"), ("compliance", "Compliance review"), ("lifecycles", "Bring a lifecycle"), ("managers", "Manager platform")):
        await pg.evaluate(f"location.hash = '{hid}'")
        await expect(pg.locator(f'input[name="interest"][value="{val}"]')).to_be_checked()
    inbox = await pg.evaluate("document.body.dataset.contact")
    attest = await pg.evaluate("document.querySelector('input[name=\"accredited\"]').closest('label').textContent.replace(/\\s+/g, ' ').trim()")
    blank = await pg.evaluate("(() => { const l = document.querySelector('[data-letter]'); return l && l.getClientRects().length ? l.querySelector('[data-letter-body]').textContent : null; })()")
    assert blank and "I am your name" in blank and "Please reply to your work email." in blank, ("the letter is not on the page before typing", blank)
    await pg.locator("#name").fill("Test Person"); await pg.locator("#email").fill("t@example.com")
    lv = await pg.evaluate("(() => { const b = document.querySelector('[data-letter-body]'); return { text: b.textContent, here: [...b.querySelectorAll('.slot.is-here')].map(s => s.dataset.slot) }; })()")
    assert "I am Test Person" in lv["text"] and "Please reply to t@example.com." in lv["text"] and lv["here"] == ["email"], ("the letter does not follow the typing", lv)
    await pg.locator('button[type="submit"]').click()
    await expect(pg.locator("form[data-access]")).to_be_hidden()
    href = await pg.locator("[data-mailto]").get_attribute("href")
    assert inbox == "ajit@openexa.com" and href.startswith(f"mailto:{inbox}?subject=") and "Manager%20platform" in href, href
    body = urllib.parse.unquote(href.split("&body=", 1)[1])
    parts = body.split("\r\n\r\n")
    assert parts[0] == "Hello OpenEXA," and parts[-1] == "Test Person" and "Please reply to t@example.com." in parts, ("the draft is not a letter", body)
    assert parts[1].startswith("I am Test Person.") and "I would like to" in parts[1], body
    assert attest not in body and not re.search(r"(?m)^(interest|name|email|organization|role|assets|message|accredited): ", body), ("attestation unticked / key: value lines", body)
    panel = await pg.evaluate("""(() => { const r = document.querySelector('.form-ok'), l = document.querySelector('[data-letter]');
      return { focused: document.activeElement === r, shown: !!l && !l.hidden && l.getClientRects().length > 0,
        to: (document.querySelector('[data-letter-to]') || {}).textContent, body: (document.querySelector('[data-letter-body]') || {}).textContent,
        text: document.body.innerText }; })()""")
    assert panel["focused"] and panel["shown"] and panel["to"] == "OpenEXA", ("result panel", {k: v for k, v in panel.items() if k != "text"})
    assert panel["body"] == body.replace("\r\n", "\n"), ("the panel's letter is not the draft", panel["body"][:120])
    assert inbox not in panel["text"] and "ajit@" not in panel["text"].lower(), "the inbox address is visible"
    await pg.locator("[data-form-edit]").click()
    await expect(pg.locator("#name")).to_have_value("Test Person")
    await expect(pg.locator("#name")).to_be_focused()
    assert not errs, errs
    await ctx.close()
    long_said = await access_whole(b, inbox, attest)
    assert attest == ATTEST, ("the attestation is not worded as it was", attest)
    docs_said = await access_documents(b, inbox)
    await access_door(b)
    phone_said = await access_phone(b)
    # a phone: the six choices by name; a link to a path (/for-investors) lands on its choice; the letter says what it asks
    ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/access.html#investors", wait_until="load")
    await expect(pg.locator('input[name="interest"][value="Qualified investor"]')).to_be_checked()
    await pg.wait_for_timeout(600)
    ph = await pg.evaluate("""(() => { const opt = document.querySelector('input[value="Qualified investor"]').closest('.opt').getBoundingClientRect();
      return { paths: (document.querySelector('.access-paths') || { getClientRects: () => [] }).getClientRects().length,
        names: [...document.querySelectorAll('.seg .opt label')].filter(l => l.getClientRects().length > 0 && getComputedStyle(l).visibility !== 'hidden').map(l => l.textContent.trim()),
        ask: ((document.querySelector('[data-letter-body] [data-slot=ask]') || {}).textContent || '').trim(),
        top: Math.round(opt.top), bottom: Math.round(opt.bottom), vh: innerHeight, sw: document.documentElement.scrollWidth }; })()""")
    assert ph["paths"] == 0 and ph["names"] == ["Bring a lifecycle", "Manager platform", "Platform partnership", "Qualified investor", "Confirmations and ledger", "Compliance review"], ("phone: the six choices by name", ph)
    assert "qualified-investor path" in ph["ask"], ("phone: the letter does not say what the chosen path asks for", ph)
    assert ph["bottom"] > 0 and ph["top"] < ph["vh"] and ph["sw"] <= 391, ("phone: #investors did not land on its choice", ph)
    assert not errs, errs
    await ctx.close()
    # v2x r2 (company; r2-mobile): a phone on its side (844x390): the letter beside the form never outgrows the screen, and
    # the line being typed stays inside the letter's body and on screen (the letter was 527-547 px tall in a 390 px screen)
    ctx = await b.new_context(viewport={"width": 844, "height": 390}, has_touch=True, is_mobile=True, device_scale_factor=2)
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/access.html", wait_until="load"); await pg.wait_for_timeout(600)
    side = []
    for sel, txt in (("#name", "Jordan Avery"), ("#email", "jordan@fund.example")):
        await pg.locator(sel).click(); await pg.keyboard.type(txt, delay=5); await pg.wait_for_timeout(250)
        side.append(await pg.evaluate("""(() => { const s = document.querySelector('.access-letter .sticky'), b = document.querySelector('[data-letter-body]'), h = b && b.querySelector('.slot.is-here');
          const sr = s ? s.getBoundingClientRect() : null, br = b.getBoundingClientRect(), hr = h ? h.getBoundingClientRect() : null;
          return { vh: innerHeight, sticky: sr && sr.height ? [Math.round(sr.top), Math.round(sr.bottom)] : null, here: h ? h.dataset.slot : null,
            inView: !!hr && hr.top >= br.top - 1 && hr.bottom <= br.bottom + 1 && hr.top >= -1 && hr.bottom <= innerHeight + 1 }; })()"""))
    s1, s2 = side
    assert s1["sticky"] and s2["sticky"] and all(x["sticky"][1] <= x["vh"] + 1 for x in side), ("844x390: the letter beside the form is taller than the screen", side)
    assert s2["here"] == "email" and s2["inView"], ("844x390: after typing the email, the line being filled is not inside the letter's body and the screen", side)
    assert not errs, errs
    await ctx.close()
    print(f"access: six paths preselect (load + hashchange); the draft to the data-contact inbox is a letter (attestation only when ticked), "
          f"the panel shows it to 'OpenEXA', focus moves, no inbox on screen; {long_said}; {docs_said}; {phone_said}; "
          f"edit restores; 390: the six choices by name, #investors lands on its choice and the letter says what it asks; 844x390: the letter fits the screen and keeps the typed line in view")


ATTEST = "I am, or represent, an accredited investor or a regulated financial institution, and I understand that nothing on this site is an offer of securities."


async def access_documents(b, inbox):
    """22 Dec 2026: a reader whom Proof or Trust has invited to ask for documents finds that request chosen. Proof's
    'Request the confirmations and the ledger' and Trust's 'Review this with your compliance team' each lead to a kind of
    their own: chosen and on screen on arrival, with its own subject and its own sentence in the letter. The three documents
    are the three Proof shows, by its own headings; the page says who they are for in the site's words and names no other.
    What a kind does not need is not asked and not in the letter, also when a range had been picked before; and every
    prepared letter can be copied, word for word, with the address; where the browser refuses, the address can be selected."""
    for w, h in ((390, 844), (1440, 900)):
        for page, invite, hid, kind, says in (("evidence.html", "Request the confirmations and the ledger.", "documents", "Confirmations and ledger", ["the broker’s confirmations", "the reconciliation reports", "the agents’ own record", "the ten sessions"]),
                                              ("trust.html", "Review this with your compliance team.", "compliance", "Compliance review", ["review OpenEXA with our compliance team"])):
            tag, errs = f"{page}@{w}", []; ctx, pg = await open_page(b, page, w, h, touch=w < 500, errs=errs)
            try: await ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=BASE); granted = True
            except Exception: granted = False
            band = await pg.evaluate("""() => { const c = document.querySelector('.cta-band'), t = e => e.textContent.replace(/\\s+/g, ' ').trim(); return { h: t(c.querySelector('h2')), href: c.querySelector('a.btn').getAttribute('href'), docs: [...document.querySelectorAll('.pf-doc h3')].map(t) }; }""")
            assert band["h"] == invite and band["href"] == f"access.html#{hid}", (tag, "the invitation does not lead to its own request", band)
            if page == "evidence.html": assert len(band["docs"]) == 3 and all(any(d.lower().replace("broker ", "") in s.lower() for s in says) for d in band["docs"]), (tag, "the letter does not ask for the documents Proof shows", band["docs"], says)
            await pg.evaluate("document.querySelector('.cta-band a.btn').click()"); await pg.wait_for_url(f"**/access.html#{hid}", wait_until="load"); await pg.wait_for_timeout(patience(500))
            g = await pg.evaluate(ACCESS_STATE)
            assert g["path"] == kind and g["on"] and g["subject"] == f"OpenEXA documents · {kind}" and all(s in g["letter"].replace("\u00a0", " ") for s in says), (tag, "the request made there is not chosen here, on screen, with its own subject and sentence", g)
            READ = "() => { const v = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; }; const a = document.querySelector('[data-only=documents]'); return { assets: v('#assets'), who: v('[data-only=documents]') ? a.innerText.replace(/\\s+/g, ' ').trim() : '', letter: document.querySelector('[data-letter-body]').textContent }; }"
            pick = lambda v: pg.evaluate("v => document.querySelector(`input[value='${v}']`).click()", v)
            r = await pg.evaluate(READ); assert r == {**r, "assets": False, "who": "Available to Qualified institutions and partners, on request"} and "Assets" not in r["letter"], (tag, "a request for documents is asked for its assets, or does not say whom the documents are for", r)
            await pick("Qualified investor"); await pg.select_option("#assets", index=3); r = await pg.evaluate(READ); assert r["assets"] and not r["who"] and "Assets we are considering" in r["letter"], (tag, "an investor is not asked for the assets", r)
            await pick("Platform partnership"); r = await pg.evaluate(READ); assert not r["assets"] and not r["who"] and "Assets" not in r["letter"], (tag, "a partner is asked for assets", r)
            await pick(kind); await pg.fill("#name", "Robin Example"); await pg.fill("#email", "robin@example.org"); await pg.locator('button[type="submit"]').click()
            g = await pg.evaluate(ACCESS_STATE); body = urllib.parse.unquote(g["link"].split("&body=", 1)[-1])
            assert g["link"].startswith(f"mailto:{inbox}?subject=" + urllib.parse.quote(f"OpenEXA documents · {kind}")) and all(s in body for s in says) and "Assets" not in body and body.replace("\r\n", "\n") == g["letter"], (tag, "the prepared email is not the request", g["link"][:300])
            assert g["take"] == ["letter", "address"], (tag, "the prepared letter cannot be copied", g["take"])
            for take, want in (("letter", g["letter"]), ("address", inbox)):
                await pg.locator(f'[data-take="{take}"]').click()
                assert await until(pg, "/copied|did not copy|selected/i.test(document.querySelector('[data-result-body]').textContent)", patience(3000)), (tag, f"nothing says what became of the {take}")
                copied = "opied" in await pg.locator("[data-result-body]").inner_text(); assert copied or not granted, (tag, f"the browser allows a copy and the {take} was not copied")
                if copied: got = (await pg.evaluate("navigator.clipboard.readText()")).replace("\r\n", "\n"); assert got == want, (tag, f"what was copied is not the {take}", got[-160:])
                await pg.wait_for_timeout(60)
            if granted: assert inbox not in await pg.evaluate("document.body.innerText"), (tag, "the inbox address is visible")
            # a browser that refuses: the address is written out beside "To" and selected, for the reader's own copy command (it was
            # nowhere, and a reader without a mail app had no way to it). The form again, and it is gone from the page
            await pg.evaluate("Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => Promise.reject(new DOMException('refused', 'NotAllowedError')) }, configurable: true })")
            await pg.locator('[data-take="address"]').click(); assert await until(pg, "/selected/.test(document.querySelector('[data-result-body]').textContent)", patience(3000)), (tag, "a refused copy of the address says nothing of use", await pg.locator("[data-result-body]").inner_text())
            by_hand = await pg.evaluate("(() => { const e = document.querySelector('[data-letter-to]'), r = e.getBoundingClientRect(); return [getSelection().toString().trim(), e.textContent, r.width > 0 && r.left >= 0 && r.right <= innerWidth, document.documentElement.scrollWidth - innerWidth]; })()")
            assert by_hand[:3] == [inbox, inbox, True] and by_hand[3] <= 1, (tag, "a refused copy leaves no way to the address", by_hand)
            await pg.locator("[data-form-edit]").click(); assert await pg.locator("[data-letter-to]").text_content() == "OpenEXA" and inbox not in await pg.evaluate("document.body.innerText"), (tag, "the form is open again and the address stays on the page")
            # an answer that comes when the form is open again is not heard
            await pg.locator('button[type="submit"]').click(); await pg.evaluate("Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => new Promise((_, no) => { window.__no = no; }) }, configurable: true })")
            await pg.locator('[data-take="address"]').click(); await pg.locator("[data-form-edit]").click(); await pg.evaluate("window.__no(new Error('late'))"); await pg.wait_for_timeout(patience(200))
            late = await pg.evaluate("[document.querySelector('[data-letter-to]').textContent, document.activeElement.id]"); assert late == ["OpenEXA", "name"], (tag, "a late refusal put the address on the page after the form was open again", late)
            assert not errs, (tag, errs); await ctx.close()
    return "Proof's and Trust's invitations arrive chosen, with a subject and a sentence of their own, no question about assets, and the letter and the address to copy"


async def access_door(b):
    """The letter stands in the door the room draws round it (or the still shows), so the two scroll as one: held in the
    window, the letter left the door and the drawn sheet came out over its heading. And before a request is chosen the
    letter's sentence says what is missing."""
    for w, h in ((1440, 900), (1280, 720), (1024, 768)):
        ctx, pg = await open_page(b, "access.html", w, h)
        top = "() => { const r = document.querySelector('.access-letter .sticky').getBoundingClientRect(), c = document.querySelector('.access-letter').getBoundingClientRect(); return [r.top + scrollY, r.top - c.top]; }"
        at = []
        for y in (0, 60, 130, 220):
            await pg.evaluate("y => scrollTo({ top: y, behavior: 'instant' })", y); await wait_frames(pg, f"access {w} at {y}"); at.append(await pg.evaluate(top))
        assert all(abs(a[0] - at[0][0]) <= 1 for a in at), (w, "the letter leaves its door while the page scrolls", at)
        said = " ".join((await pg.locator("[data-letter-body]").inner_text()).split())
        assert "I would like to … (choose a request)." in said.replace("\u00a0", " "), (w, "the letter before a choice", said[:160])
        await ctx.close()


async def access_phone(b):
    """22 Dec 2026: on a phone the form is one piece. In the order they are read, the kinds, the fields, the attestation, the
    note and the button follow each other with never more than 72 px between two of them (a letter stood there, almost a
    screen), and the letter comes after the button. Each kind is a row of its own, as wide as the form and 44 px high or
    more, that takes the tap from edge to edge; the button is a row too. The attestation says whom it is for."""
    for w, h in ((390, 844), (320, 568), (430, 932)):
        ctx, pg = await open_page(b, "access.html", w, h, touch=True)
        r = await pg.evaluate("""() => { const q = s => document.querySelector(s), B = e => e.getBoundingClientRect(), f = B(q('form[data-access]')), opts = [...document.querySelectorAll('.seg .opt')], tap = [];
          for (const o of opts) { o.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = B(o); for (const x of [r.left + 6, r.left + r.width / 2, r.right - 6]) for (const y of [r.top + 5, r.bottom - 5]) { const t = document.elementFromPoint(x, y); if (!t || !o.querySelector('label').contains(t)) tap.push([o.id, Math.round(x), Math.round(y), t && t.className]); } }
          scrollTo({ top: 0, behavior: 'instant' });
          const parts = [['kinds', q('.seg')], ...['#name', '#email', '#org', '#role', '#assets', '#msg'].map(s => [s, q(s).closest('.f')]), ['attestation', q('.f-attest')], ['note', q('[data-form-note]')], ['button', q('button[type=submit]')], ['letter', q('.letter-h')]].map(([n, e]) => [n, Math.round(B(e).top), Math.round(B(e).bottom)]);
          const at = q('#attest-for'), c = q('.f-check span');
          return { tap, rows: opts.map(o => { const r = B(o); return [o.id, Math.round(f.width - r.width), Math.round(r.height), Math.round(r.left - f.left)]; }), parts, button: [Math.round(f.width - B(q('button[type=submit]')).width), Math.round(B(q('button[type=submit]')).height)],
            who: at && at.getClientRects().length ? at.textContent.replace(/\\s+/g, ' ') : '', over: at ? B(at).bottom <= B(c).top : false, size: parseFloat(getComputedStyle(c).fontSize) }; }""")
        assert not r["tap"] and all(d <= 4 and hh >= 44 and l <= 2 for _, d, hh, l in r["rows"]), (w, "a kind is not a full row that takes the tap", r["tap"][:4], r["rows"])
        gaps = [(p[0], n[0], n[1] - p[2]) for p, n in zip(r["parts"], r["parts"][1:])]
        assert all(-1 <= g <= 72 for _, _, g in gaps), (w, "the form is not one piece in reading order", gaps)
        assert r["button"][0] <= 2 and r["button"][1] >= 44, (w, "the button is not a row", r["button"])
        assert r["who"] == "For investors and regulated institutions" and r["over"] and r["size"] >= 16, (w, "the attestation does not say whom it is for, or is hard to read", r["who"], r["size"])
        await ctx.close()
    return "at 390, 320 and 430 the form is one piece from the kinds (six full rows) to the button, the letter under it"


# where a link takes the press: three points along every line of it, at its top and its foot; what is missed, and what lies there
TAKES = """(sel) => { const e = document.querySelector(sel), nav = document.querySelector('.nav').getBoundingClientRect().bottom, miss = [];
  for (const r of [...e.getClientRects()].filter(r => r.width > 8 && r.height > 8)) for (const y of [r.top + 4, r.bottom - 4]) for (const k of [.1, .5, .9]) {
    const x = r.left + r.width * k, t = y >= nav && y < innerHeight ? document.elementFromPoint(x, y) : null;
    if (!t || (t !== e && !e.contains(t))) miss.push([Math.round(x), Math.round(y), t ? t.className || t.nodeName : 'off the screen or under the bar']); }
  return miss; }"""


async def company_reach(b):
    """22 Dec 2026: the first screen's way to the team and the story's last step take the press along every line,
    on short phones and short laptops too, and the keyboard brings the last step whole. At 320 x 568 it lay under the
    caption and off the clipped stage, at 1280 x 600 the caption lay over 'Meet the team'; the check above only asked
    whether the story was shown. Larger letters (a reader's own setting) let go of the pinned stage instead."""
    async def one(w, h, zoom):
        tag, errs = f"company.html@{w}x{h}" + (f" letters {zoom}" if zoom else ""), []
        ctx, pg = await open_page(b, "company.html", w, h, touch=w < 500, errs=errs)
        if zoom: await pg.evaluate("z => { document.documentElement.style.fontSize = z; dispatchEvent(new Event('resize')); }", zoom)
        await until(pg, "document.querySelector('[data-room]').matches('.is-off, .is-on')", patience(20000)); await pg.wait_for_timeout(patience(500))
        miss = await pg.evaluate(TAKES, ".co-team")
        assert not miss, (tag, "'Meet the team' is not whole on the first screen", miss)
        await pg.evaluate("document.querySelector('.co-team').focus()"); await pg.keyboard.press("Tab")
        ok = await until(pg, f"document.activeElement.matches('.story-link') && +getComputedStyle(document.querySelector('.rc-story')).opacity > .98 && !({TAKES})('.story-link').length", patience(8000))
        g = await pg.evaluate("({ on: document.activeElement.className, room: document.querySelector('[data-room]').className })")
        assert ok, (tag, "the keyboard reached the story's last step and a line of it cannot be pressed", await pg.evaluate(TAKES, ".story-link"), g)
        assert not errs, (tag, errs)
        await ctx.close()
        return f"{w}x{h}{' ' + zoom if zoom else ''} {'ordinary' if 'is-off' in g['room'] else 'pinned'}"
    bad, said = [], []
    for w, h, zoom in ((320, 568, ""), (320, 520, ""), (375, 553, ""), (390, 664, ""), (1280, 600, ""), (1366, 580, ""), (1440, 900, ""), (390, 664, "130%")):
        async def run(): said.append(await one(w, h, zoom))
        await gathered(bad, f"company.html@{w}x{h}", run)
    assert not bad, "\n  ".join(bad)
    print("company_reach: every line of 'Meet the team' and of the story's last step takes the press:", ", ".join(said))


@check
async def company(b):
    """company team: thirteen portraits load (the v2x masters), one treatment at rest and on hover (baked into the image by
    build_team.py; the hover shows the green ring); the exact roster; no patent count"""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/company.html#team", wait_until="load")
    await pg.locator(".crew--team").scroll_into_view_if_needed()
    # the advisors' portraits are loading="lazy": walk the page so every one is fetched before counting them
    for y in range(0, await pg.evaluate("document.body.scrollHeight"), 400):
        await pg.evaluate(f"scrollTo(0, {y})"); await pg.wait_for_timeout(120)
    await pg.locator(".crew--team").scroll_into_view_if_needed()
    assert await until(pg, "[...document.querySelectorAll('.crew img')].every(i => i.complete && i.naturalWidth > 0 && i.naturalWidth >= i.clientWidth)", 15000), "team portraits did not load"
    team = await pg.evaluate("[...document.querySelectorAll('.crew img')].map(i => ({ok: i.complete && i.naturalWidth >= i.clientWidth && /-v2x\\.webp$/.test(i.getAttribute('src')) && /-v2x(-160|-320)?\\.webp$/.test(i.currentSrc) && /160w.*320w.*560w/.test(i.getAttribute('srcset')), filter: getComputedStyle(i).filter}))")
    assert len(team) == 14 and all(t["ok"] for t in team), team  # 23 Dec 2026: Navin Kumar joined the page
    # v2x: one portrait treatment, the same at rest and on hover (colour on hover showed how mismatched the photos are)
    third = pg.locator(".crew > li").nth(2)
    rest = await third.evaluate("li => ({ f: getComputedStyle(li.querySelector('img')).filter, r: getComputedStyle(li.querySelector('.ph')).boxShadow })")
    await third.hover()
    await pg.wait_for_timeout(900)
    hovered = await third.evaluate("li => ({ f: getComputedStyle(li.querySelector('img')).filter, r: getComputedStyle(li.querySelector('.ph')).boxShadow })")
    assert hovered["f"] == rest["f"] == team[2]["filter"], (rest, hovered)
    assert hovered["r"] not in ("none", rest["r"]), ("no ring on hover", rest, hovered)
    # v2x cut (1 Nov): the chapters name themselves with data-chapter / data-n (the .sec-head rows left the pages; §01
    # Mission left Company). hc14 (company, the director's 4.3): the heading-only §04 "Where the work is" left; its line
    # stands whole in §01 as the chapter's one line, right after the story's heading, so three chapters now and the
    # page still says where the work goes next. hc15 (company, the director's 4.3): "How we build" (dark) moved between the
    # story and the team, so the page alternates dark, paper-2, dark, paper and its close arrives from paper: why, how, who
    ch = await pg.evaluate("[...document.querySelectorAll('main section[data-chapter]')].map(s => s.dataset.n + ' ' + s.dataset.chapter)")
    # 22 Dec 2026: the team moved up, straight after the story: an investor asks who is behind this before how it is built
    assert ch == ["01 The story so far", "02 The team", "03 How we build"], ("company chapters", ch)
    # hc15 (the same item): the grounds alternate, so no two dark bands touch and the close ("Put us to work.") arrives
    # from paper, as on the other pages (read from the computed grounds, a transparent band showing the body's)
    tones = await pg.evaluate("""(() => { const lum = (c) => { const m = c.match(/[0-9.]+/g); if (!m || (m.length > 3 && +m[3] === 0)) return null;
      return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255; };
      const body = lum(getComputedStyle(document.body).backgroundColor);
      return [...document.querySelectorAll('main > *')].map(s => { const l = lum(getComputedStyle(s).backgroundColor); return (l == null ? body : l) < 0.5 ? 'dark' : 'paper'; }); })()""")
    # 17 Dec 2026 (rooms run, company): the hero and the story (01) stand inside one live room now (a div, dark), so the
    # bands are read from main's children: the room, How we build, the team, the close. The rule holds for the flat
    # bands: after the room no two dark bands touch, and the close still arrives from paper (the team's band). The room
    # itself is followed by a dark band, as Home's hall is (it was: five sections, strictly alternating).
    # 22 Dec 2026: the room, the team, How we build (on the second paper now), the close: the room is followed by paper.
    assert len(tones) == 4 and tones[0] == "dark" and tones[-1] == "dark" and tones[-2] == "paper" and not any(a == b == "dark" for a, b in zip(tones[1:], tones[2:])), ("company grounds", tones)
    # 23 Dec 2026: the owner's heading and paragraph
    told = await pg.evaluate("['.story-h', '.story-why'].map(s => document.querySelector(s).textContent.replace(/\\s+/g, ' ').trim())")
    assert told[0] == "We chose the lowest-risk lifecycle that is Fully Verifiable." and told[1].startswith("Verifiability is why LLMs work so well in math and code") and told[1].endswith("We’re starting in finance, with more industries on the roadmap."), ("company §01: the story's heading and paragraph", told)
    assert await pg.locator(".crew--team > li").count() == 4 and await pg.locator(".crew--advisors > li").count() == 10  # 30 Nov 2026 (owner): Dr. Tim Leung moved to the advisors, last
    names_team = await pg.locator(".crew--team > li h3").all_inner_texts()
    names_adv = await pg.locator(".crew--advisors > li h3").all_inner_texts()
    # Victor and Subuddh swapped places on 2026-10-02; 2026-10-30: Subuddh Parekh moved from the team to the advisors (owner's request), last (A-09)
    assert names_team == ["Ajit K Dubey", "Mike Lockhart", "Navin Kumar", "Shalabh Choudhri"], names_team
    assert names_adv == ["Kumar Mehta", "Sreeram Kannan", "Dr. Philip Bond", "John Schuster", "Victor Gamolsky", "Abhishek Sinha", "Dr. Julius E. Ekeroma", "Dipit Nanawati", "Subuddh Parekh", "Dr. Tim Leung"], names_adv
    roles = await pg.locator(".crew--advisors > li .role").all_inner_texts()
    assert all(r.upper().startswith("ADVISOR") for r in roles), roles
    assert not any("CHIEF PRODUCT" in r.upper() for r in roles), roles
    # v2x cut (1 Nov): the register codes (T-04, A-05) are gone with the label noise; the order stays pinned by the names
    # above, and no code may come back half-way (a row with a code and a row without)
    assert await pg.locator(".crew .n").count() == 0, await pg.locator(".crew .n").all_inner_texts()
    ajit = await pg.locator(".crew--team > li").first.inner_text()
    assert "Ajit K Dubey" in ajit and not re.search(r"patent|fourteen", ajit, re.I), ajit
    more = pg.locator(".crew--team > li:nth-child(2) details.crew-more")
    assert await more.evaluate("d => !d.open")
    await more.locator("summary").click(); await pg.wait_for_timeout(300)
    assert await more.evaluate("d => d.open && d.querySelector('.crew-bio').innerText.length > 400")
    # the expander's name says whose bio it opens (the visible word is "Bio"; v2x cut)
    bio_name = await more.locator("summary").evaluate(r"s => s.textContent.replace(/\s+/g, ' ').trim()")
    assert bio_name == "Bio of Mike Lockhart", ("the bio expander's name", bio_name)
    stats = await pg.locator(".crew-stats").inner_text()
    assert "PATENT" not in stats.upper() and "100+" in stats, stats
    print("company: 4 team + 10 advisors, 14 portraits (v2x, srcset 160/320/560), one treatment at rest and on hover with the green ring, full descriptions expand ('Bio of <name>'), no patent count, chapters 01-03 with §01's line, no register codes")
    assert await pg.locator('.crew a[href*="scholar.google.com/citations?user=P40aOHIAAAAJ"]').count() == 1
    # v2x tests pass (30 Oct): the CEO's hero, 'Intelligence, put to work.', with 'put to work.' in white italic (the
    # heading's own colour, never the signal green; CLAUDE.md)
    hero = await pg.evaluate("""(() => { const h = document.querySelector('main h1'), em = h && h.querySelector('em'); if (!em) return null;
      const a = getComputedStyle(h), e = getComputedStyle(em); return { text: h.textContent.replace(/\\s+/g, ' ').trim(), h: a.color, em: e.color, style: e.fontStyle }; })()""")
    assert hero and hero["text"] == "Making agentic lifecycles secure from start to settlement." and hero["em"] == hero["h"] and hero["style"] == "normal", ("company hero", hero)  # owner, 16 Nov: no display italics
    # 22 Dec 2026 (quality round): what an investor must find on the first screen, before any scroll: what the company
    # does and in which field, and the people (their portraits on the link to
    # the team). And the four steps of the story: the one that is live names the activity
    fs = await pg.evaluate("""(() => { const q = s => document.querySelector(s), t = e => e ? e.textContent.replace(/\\s+/g, ' ').trim() : '', f = q('.rc-first');
      return { lead: t(q('.co-lead')), team: [q('.co-team').getAttribute('href'), f.querySelectorAll('.co-faces img').length, [...f.querySelectorAll('.co-faces img')].every(i => i.getAttribute('alt') === '')],
        steps: [...document.querySelectorAll('.rc-story .timeline .step')].map(t) }; })()""")
    assert "financial" in fs["lead"] and "agents" in fs["lead"], ("company first screen: what it does", fs)
    assert fs["team"] == ["#team", 4, True], ("company first screen: the way to the team, with its four portraits", fs["team"])
    assert len(fs["steps"]) == 4 and "ETF" in fs["steps"][2] and "live on real" in fs["steps"][2].replace("\u00a0", " "), ("company story: the step that is live names its activity", fs["steps"])
    # and what can be pressed there takes the press, on the first screen and at the story (two texts share the stage: the one
    # that is not shown must not lie over the one that is); the keyboard brings the place of the link it reaches
    assert await until(pg, f"({ROOM_UP})('[data-room=\"company\"]')", int(40000 * max(1.0, MODE["throttle"]))), "company: the room neither started nor let go"
    if room_ran("company.html@1440x900", await pg.evaluate("document.querySelector('[data-room=\"company\"]').matches('.is-live.is-on')"), "that the links of its two texts take the press, and Tab brings the story"):
        hit = "(sel) => [...document.querySelectorAll(sel)].map(e => { const r = e.getClientRects()[0], t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!t && (t === e || e.contains(t)); })"
        for sel, at in ((".rc-first a", 0), (".rc-story a", 0.86)):
            await pg.evaluate("(v) => { const h = document.querySelector('[data-room]'); scrollTo({ top: h.offsetTop + (h.offsetHeight - innerHeight) * v, behavior: 'instant' }); }", at)
            shown = "+getComputedStyle(document.querySelector('%s')).opacity > 0.98" % sel.split(" ")[0]
            assert await until(pg, shown, patience(8000)), ("company: its words do not come", sel)
            got = await pg.evaluate(hit, sel)
            assert got and all(got), ("company: a link that is shown does not take the press", sel, got)
        await pg.evaluate("scrollTo({ top: 0, behavior: 'instant' })"); await pg.focus(".co-team"); await pg.keyboard.press("Tab")
        assert await until(pg, "document.activeElement.matches('.story-link') && +getComputedStyle(document.querySelector('.rc-story')).opacity > 0.98", patience(8000)), "company: the keyboard reached the story's link and the story did not come"
    await company_reach(b)
    # lab (31 Oct): §03 draws its idea, one loop of gates and the four constants; it runs on screen (a record is written
    # within a pass), has Pause motion, and pointing at a constant marks it. v2x cut, owner's-eye fix (1 Nov): the
    # register codes C-01...C-04 left the list and the plate (label noise); the four constants are their lines, in order,
    # and the plate's own words carry them: pointing at the third lights its label ('Custody'), not the boundary words.
    await pg.evaluate("document.documentElement.style.scrollBehavior = 'auto'; document.querySelector('[data-kplate]').scrollIntoView({ block: 'center', behavior: 'instant' })")
    kp = await pg.evaluate("(() => { const f = document.querySelector('[data-kplate]'); return { codes: (document.querySelector('#constants').textContent.match(/C-0[0-9]/g) || []).length, recs: f.querySelectorAll('.k-recs rect').length, pause: !!f.querySelector('button.figure-motion:not([hidden])'), list: [...document.querySelectorAll('#constants [data-k]')].map(d => d.dataset.k + ':' + d.textContent.replace(/\\s+/g, ' ').trim()) }; })()")
    assert kp["codes"] == 0 and [x.split(":")[0] for x in kp["list"]] == ["c1", "c2", "c3", "c4"] and kp["list"][0] == "c1:Agents decide. Code executes." and kp["recs"] >= 10 and kp["pause"], ("the constants plate", kp)
    first = await pg.evaluate("[...document.querySelectorAll('.k-recs rect')].map(r => r.getAttribute('class')).join()")
    assert await until(pg, f"[...document.querySelectorAll('.k-recs rect')].map(r => r.getAttribute('class')).join() !== {first!r} || document.querySelectorAll('.k-recs rect').length > {kp['recs']}", 12000), "the plate wrote no record"
    await pg.locator('#constants [data-k="c3"]').hover(); await pg.wait_for_timeout(500)
    assert await pg.evaluate("document.querySelector('[data-kplate]').dataset.on") == "c3", "pointing at the third constant did not mark it on the plate"
    # a4 (company): the plate's labels are HTML now (.kl-labs), so their ink is `color`, not the SVG's `fill`
    lit = await pg.evaluate("(() => { const t = document.querySelector('[data-kplate] .k-c3 .kl--box'), r = document.querySelector('[data-kplate] .k-c1 .kl--word'); return t && r ? [getComputedStyle(t).color, getComputedStyle(r).color] : null; })()")
    assert lit and lit[0] != lit[1], ("pointing at the third constant should light 'Custody' on the plate, not the boundary words", lit)
    assert not errs, errs
    await ctx.close()


DISC = """() => { const t = document.getElementById('disclosures'), d = t && t.closest('details'), a = document.activeElement;
  return { open: d ? d.open : null, top: t ? Math.round(t.getBoundingClientRect().top) : null, focus_in: !!t && (a === t || t.contains(a)), vh: innerHeight }; }"""


# (hc14, integrate) at the first paint: does the footer's legal fold exist, and how tall is the footer; and every layout
# shift (no recent input) with its sources, for a reload at a page's foot
FOLD_AT_PAINT = """(() => { window.__fold = null; window.__shifts = [];
  new PerformanceObserver(l => { if (!window.__fold && l.getEntriesByName('first-contentful-paint').length) { const f = document.querySelector('.footer');
    window.__fold = { fold: !!document.querySelector('.footer details.footer-legal'), h: f ? Math.round(f.getBoundingClientRect().height) : null }; } }).observe({ type: 'paint', buffered: true });
  new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__shifts.push({ t: Math.round(e.startTime), v: e.value,
    src: (e.sources || []).map(x => x.node ? (x.node.className || x.node.nodeName) + '' : null) }); }).observe({ type: 'layout-shift', buffered: true }); })();"""


@check
async def disclosures(b):
    """the legal text is on every page and reachable (v2x tests pass, 30 Oct; CLAUDE.md: the disclosures in every
    footer): with JavaScript each page folds #disclosures into a closed 'Legal & disclosures' <details> in its footer;
    Proof's 'See the disclosures.' (a link to #disclosures), clicked at 1440 and tapped on a 390 phone, and a direct load
    of evidence.html#disclosures open the fold, bring the text into view and move focus into it (site.js; G-11).
    (hc14, integrate) the fold is there at the first paint on every page, also where site.js starts after the paint
    (afterpaint.js / home.js make it), so the footer never changes height after it (it took ~190 px out of the footer and
    moved the foot of a page reloaded there); and Trust (an after-paint page) reloaded at its foot at 1440 does not move"""
    errs = []
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script(FOLD_AT_PAINT)
    pg = await ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    folds, early = {}, {}
    for name in PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load")
        await until(pg, "!!document.querySelector('.footer details.footer-legal #disclosures')", 15000)
        folds[name] = await pg.evaluate("""(() => { const d = document.querySelector('.footer details.footer-legal'), s = d && d.querySelector(':scope > summary');
          return d ? { closed: !d.open, summary: s ? s.textContent.trim() : null, text: (d.querySelector('#disclosures') || {}).textContent || '' } : null; })()""")
        await until(pg, "!!window.__fold", 5000); await pg.wait_for_timeout(1500)
        early[name] = await pg.evaluate("(() => { const f = document.querySelector('.footer'); return Object.assign({}, window.__fold, { rest: f ? Math.round(f.getBoundingClientRect().height) : null }); })()")
    bad = {k: v and {kk: vv for kk, vv in v.items() if kk != "text"} for k, v in folds.items()
           if not v or not v["closed"] or v["summary"] != "Legal & disclosures" or "Rule 506(c) of Regulation D" not in v["text"]}
    assert not bad, ("footer fold", bad)
    late = {k: v for k, v in early.items() if not v.get("fold") or v.get("h") != v.get("rest")}
    assert not late, ("the footer's fold must exist at the first paint and the footer keep its height after it (1440)", late)
    # Trust reloaded at its foot (the browser restores the place; site.js comes after the paint there): nothing shifts
    await pg.goto(f"{BASE}/trust.html", wait_until="load"); await pg.wait_for_timeout(2500)
    await pg.evaluate("scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' })"); await pg.wait_for_timeout(1400)
    await pg.mouse.move(3, 300)
    await pg.reload(wait_until="load"); await pg.wait_for_timeout(3000)
    foot = await pg.evaluate("({ y: scrollY, max: document.documentElement.scrollHeight - innerHeight, shifts: window.__shifts })")
    assert foot["y"] >= foot["max"] - 2 and sum(x["v"] for x in foot["shifts"]) <= 0.001, ("trust.html@1440x900 reloaded at its foot: layout shifts", foot)
    await ctx.close()
    seen = {}
    for w, mode in ((1440, "click"), (390, "tap"), (1440, "direct"), (390, "direct")):
        phone = w == 390
        ctx = await b.new_context(viewport={"width": w, "height": 900 if not phone else 844}, has_touch=phone, is_mobile=phone, device_scale_factor=2 if phone else 1)
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(f"{BASE}/evidence.html" + ("#disclosures" if mode == "direct" else ""), wait_until="load")
        await until(pg, "!!document.querySelector('.footer details.footer-legal')", 15000)
        if mode != "direct":
            link = pg.locator('main a[href="#disclosures"]').first
            await expect(link).to_have_text(re.compile(r"disclosures", re.I))
            await link.scroll_into_view_if_needed(); await pg.wait_for_timeout(500)  # a click in the same moment as the scroll is not followed
            await (link.tap() if mode == "tap" else link.click())
        # the page may still be scrolling (smooth scroll) when the fold opens and focus moves: wait for all three
        await until(pg, f"(r => r.open && r.focus_in && r.top >= 0 && r.top < r.vh)(({DISC})())", 8000)
        r, t_w = await pg.evaluate(DISC), time.monotonic()
        while time.monotonic() - t_w < 8:  # then where it comes to rest: two equal reads 250 ms apart
            await pg.wait_for_timeout(250)
            r2 = await pg.evaluate(DISC)
            if r2["top"] == r["top"]: break
            r = r2
        seen[f"{mode}@{w}"] = r
        assert r["open"] and r["focus_in"] and 0 <= r["top"] <= r["vh"] - 48, (f"{mode} at {w}: the fold must open, the text come to rest in view (its first lines) and focus move into it", r)
        await ctx.close()
    assert not errs, errs
    print(f"disclosures: {len(folds)} pages fold the legal text into a closed 'Legal & disclosures', there at the first paint (the footer's height held); Trust reloaded at its foot moves nothing; Proof's link (click 1440, tap 390) and a direct "
          f"load open it, the text in view (top {', '.join(str(v['top']) for v in seen.values())}) and focus inside")


@check
async def blog(b):
    """blog: the hash deep link lands on its collection, the featured series, 29 cards, the scholar link; a series post
    names its part and links back to the series. (v2x cut, 1 Nov: the filter chips and the post's side list of the
    series left the pages by design, so /blog/#markets is a jump to Markets with all three collections shown, and a
    series post says 'The Gen-AI series · Part N' in its crumb instead of marking a side list.)"""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/blog/index.html#markets", wait_until="load")
    await pg.wait_for_timeout(900)
    shown = await pg.evaluate("[...document.querySelectorAll('[data-blog-collection]')].filter(s => !s.hidden && s.getClientRects().length > 0).map(s => s.id)")
    assert sorted(shown) == ["ai", "economics", "markets"], shown
    land = await pg.evaluate("(() => { const r = document.getElementById('markets').getBoundingClientRect(); return { top: Math.round(r.top), vh: innerHeight }; })()")
    assert -2 <= land["top"] < land["vh"] / 2, ("/blog/#markets did not land on Markets", land)
    assert await pg.locator("#munis").count() == 0
    assert await pg.locator(".blog-chips").count() == 0  # no filter row came back half-way (its script is not loaded)
    cards = await pg.locator(".blog-card").count()
    assert cards == 31, cards  # 2 Dec 2026: the two hand-written 2026 posts (The Operational Boundary Series)
    assert await pg.locator('#markets a[href*="scholar.google.com"]').count() == 1
    assert await pg.locator("#series .series-card").count() == 4
    await pg.goto(f"{BASE}/blog/rel-val-a-new-approach-to-relative-value-analysis-of-securities-and-cryptocurrencies.html", wait_until="load")
    crumb = await pg.evaluate("(() => { const c = document.querySelector('.post-crumb'); return c ? { text: c.textContent.replace(/\\s+/g, ' ').trim(), series: !!c.querySelector('a[href=\"index.html#series\"]') } : null; })()")
    assert crumb and crumb["series"] and crumb["text"].endswith("Part 1"), ("the series post's crumb", crumb)
    print(f"blog: {cards} cards in 3 collections, #markets lands on Markets, the Gen-AI series (4 parts), scholar link present; a series post names its part and links to the series")
    assert not errs, errs
    await ctx.close()


@check
async def resolution(b):
    """canvases render at device resolution (2x here), within the UHD budget.
    hc30r (COMP-1, RES-1; integrate, standing in for tests, on company's and research's requests; TESTS.md section 53):
    Company's hero dropped its figure.js stage (`[data-figure] canvas` found nothing there) and figure.js draws lattices
    on a 2D canvas, so the figure clause reads the two figure canvases the site has now: Company's hero
    (#company-figure canvas, company-hero.js) and the research index's plate (#research-figure canvas, figure.js). The
    principle is the same and held tighter: each canvas's bitmap is its box in device pixels, in width and in height
    (within 1; it was the width within 2).
    17 Dec 2026 (rooms run, company): Company's hero figure left the page for a live room (room-company.js, WebGL on
    canvas.rc-cv). A room draws at min(device ratio, 1.5) times the quality it reports (it gives up resolution before
    smoothness, never below 0.6, as Home's room does), so its clause holds the bitmap to the box at that ratio, in width
    and in height, within 1. On the software renderer a room may give way to its still (nine seconds without a first
    frame): then the clause holds that the still is shown instead; with --gpu the room must be live."""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
    pg = await ctx.new_page()
    await pg.goto(f"{BASE}/index.html", wait_until="load")
    story = room_size(await pg.evaluate(ROOM)) if await room_ready(pg, "resolution@1440 DPR2") else "five stills"
    figs = []
    await pg.goto(f"{BASE}/company.html", wait_until="load")
    CO_ROOM = "(() => { const h = document.querySelector('[data-room=\"company\"]'); return !!h && (h.classList.contains('is-off') || (h.classList.contains('is-on') && !!window.__rc && __rc.frames > 2)); })()"
    assert await until(pg, CO_ROOM, int(25000 * max(1.0, MODE["throttle"]))), "company.html@1440x900 DPR 2: the room neither drew a frame nor gave way to its still"
    room = await pg.evaluate("""(() => { const h = document.querySelector('[data-room="company"]'), c = h.querySelector('canvas.rc-cv'), im = h.querySelector('img.rc-poster'), r = c.getBoundingClientRect();
      const off = h.classList.contains('is-off'), q = off ? 0 : __rc.quality, k = Math.min(devicePixelRatio, 1.5) * q;
      return { off, q, w: c.width, h: c.height, bw: +(r.width * k).toFixed(2), bh: +(r.height * k).toFixed(2), cw: Math.round(r.width), still: !!im && im.complete && im.naturalWidth > 0 && !!im.getClientRects().length }; })()""")
    if room["off"]: assert MODE["gl"] == "swiftshader" and room["still"], ("company.html", "the room is off: allowed only on the software renderer, and then its still must show", room)
    else: assert room["q"] >= 0.6 and room["w"] > 0 and abs(room["w"] - room["bw"]) <= 1 and abs(room["h"] - room["bh"]) <= 1, ("company.html", "canvas.rc-cv", "the room's bitmap is not its box at min(device ratio, 1.5) x its quality", room)
    print(f"resolution: Company's room {'gave way to its still (software renderer)' if room['off'] else str(room['w']) + ' x ' + str(room['h']) + ' px for ' + str(room['cw']) + ' css px at quality ' + str(round(room['q'], 2))}")
    for path, sel in (("research.html", "#research-figure canvas"),):
        await pg.goto(f"{BASE}/{path}", wait_until="load")
        await pg.wait_for_timeout(2500)
        f = await pg.evaluate("(sel) => [...document.querySelectorAll(sel)].map(c => { const r = c.getBoundingClientRect(); return {w: c.width, h: c.height, bw: +(r.width * devicePixelRatio).toFixed(2), bh: +(r.height * devicePixelRatio).toFixed(2), cw: Math.round(r.width)}; })", sel)
        assert len(f) == 1 and f[0]["w"] > 0 and abs(f[0]["w"] - f[0]["bw"]) <= 1 and abs(f[0]["h"] - f[0]["bh"]) <= 1, (path, sel, "the canvas's bitmap is not its box in device pixels", f)
        figs += f
    print(f"resolution: Home's room {story}; figures {[(f['cw'], f['w'], f['h']) for f in figs]}")
    await ctx.close()


# a2 (system's request): the draw-ins rest whole at any scale. Every [pathLength] element shown at rest, after the page
# has been scrolled through (each reveal drawn) and the 404's walk waited out: its stroke-dasharray, its vector-effect and
# its on-screen scale (getScreenCTM). From award/a2-design/dashprobe.py and work/system-a2/dashprobe_a2.py.
# 18 Dec 2026 (rooms, integrate): each step waits for two frames drawn at its place, and the page's height is read
# again at every step (a room that starts during the walk may change it). A reveal is an IntersectionObserver's, which
# reads the page only in a frame; on the software renderer at 3840, in the first page a browser opens, Platform's room
# drew no frame for seconds at a time while the timed walk went on, so it passed the draw-ins unseen and they stayed
# hidden ("Platform@3840: no [pathLength] element read").
# 18 Dec 2026 (CI): on the runner the check ran past its 600 s. Three things, measured (software GL, 4x CPU throttle):
#  1. The walk's time went to the rooms, which this check does not read. With a room on screen every frame the walk
#     waited for was a frame of three.js on the CPU, and the room's start-up (its programs compiled in software) held
#     the main thread, so the walk's own timers came late: 440 s for the 24 walks, of which 93 s opening pages (Home at
#     3840: 25 s, its room trying to start and standing down at its nine-second limit), 70 s waiting for frames and
#     about 115 s of late timers. Each room is held still for this check (ROOMS_STILL): it starts, keeps its pinned
#     height and its poster, and draws no frame, so a frame here is a frame of the page.
#  2. The walk scrolled with scrollTo(0, y). The pages set `scroll-behavior: smooth`, so that was a smooth scroll and
#     the "two frames at its place" were drawn while the page was still travelling; what carried the reveals was the
#     250 ms that followed each step (with the pause taken out, Home's eight drawings stayed hidden at 2048, 2560 and
#     3840, and nothing said so: Home may read none). Each step now jumps (behavior: 'instant'), its two frames are
#     drawn at its place, and the pause is gone.
#  3. A drawing whose band the walk passed unseen was skipped without a word (only a page with no drawing read at all
#     failed). Now the walk goes back to every band that still waits and gives it up to 8 s of frames on screen; a
#     drawing still waiting after that is a named failure.
# The same 248 drawings are read. On one laptop the check took 440 s before and takes 210 s (software GL, 4x throttle),
# 139 s unthrottled and 106 s on its GPU; 84 s of each are the 24 waits of 3.5 s.
DRAW_REST = r"""async () => {
  const hold = window.__holdRooms || (() => []);
  const drawn = () => new Promise(r => { const t = setTimeout(r, 8000); requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); r(); })); });
  const go = async y => { hold(); scrollTo({ top: y, behavior: 'instant' }); await drawn(); };
  let steps = 0;
  for (let y = 0; y < document.documentElement.scrollHeight; y += innerHeight * .6) { await go(y); steps++; }
  await go(document.documentElement.scrollHeight);
  // a drawing still waiting for its reveal: laid out, inside a band that the page has not shown yet
  const band = e => e.getClientRects().length ? e.closest('.will-reveal:not(.is-in), .will-draw:not(.is-in)') : null;
  const waiting = () => [...new Set([...document.querySelectorAll('[pathLength]')].map(band).filter(Boolean))];
  let again = 0;
  for (const b of waiting()) { again++; b.scrollIntoView({ block: 'center', behavior: 'instant' });
    for (const t0 = performance.now(); !b.classList.contains('is-in') && performance.now() - t0 < 8000;) await drawn(); }
  await go(document.documentElement.scrollHeight); await new Promise(r => setTimeout(r, 3500));
  const out = { n: 0, ns: 0, bad: [], steps, again, held: hold().slice(), lost: [] };
  document.querySelectorAll('[pathLength]').forEach(e => {
    const w = band(e); if (w) { out.lost.push((e.getAttribute('class') || e.tagName) + ' in .' + String(w.getAttribute('class')).trim().split(/\s+/).slice(0, 2).join('.')); return; }
    const cs = getComputedStyle(e);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const m = e.getScreenCTM(); if (!m) return;
    // at rest = after its draw: a band that left the screen pauses its draw-in mid-line (site.css .is-offscreen), so
    // finish the element's own animations and read the style it keeps
    e.getAnimations().forEach(a => { try { a.finish(); } catch (_) {} });
    out.n++;
    if (cs.vectorEffect !== 'non-scaling-stroke') return;
    out.ns++;
    const sc = Math.hypot(m.a, m.b);
    if (cs.strokeDasharray !== 'none' && sc > 1.01) out.bad.push([e.getAttribute('class') || e.tagName, +sc.toFixed(2), cs.strokeDasharray, cs.animationName]);
  });
  return out;
}"""
# Every room of the hall publishes its hooks on one window property (world.js __nw, room-arch.js __ra, room-lifecycles.js
# __lr, room-proof.js __rp, room-research.js __rr, room-company.js __rc, room-trust.js __rt) with a `frozen` flag: while
# it is set the room's loop draws nothing (the flag its own tick() sets, for recording a film frame by frame). An init
# script for a check that does not read the room: the flag is set the moment the hooks are published, before the first
# frame, so the room starts (.is-live: its pinned height, its poster, its words) and never draws. window.__holdRooms()
# sets it again on anything that looks like such hooks (a room added later under another name) and answers with the
# names held. Not for a check of a room: there the room must run.
ROOMS_STILL = r"""(() => { const W = window, held = W.__held = [];
  const hold = (k, x) => { if (x && typeof x === 'object' && typeof x.frozen === 'boolean') { x.frozen = true; if (!held.includes(k)) held.push(k); } };
  for (const k of ['__nw', '__ra', '__lr', '__rp', '__rr', '__rc', '__rt']) { let v; Object.defineProperty(W, k, { configurable: true, enumerable: true, get() { return v; }, set(x) { v = x; hold(k, x); } }); }
  W.__holdRooms = () => { for (const k of Object.getOwnPropertyNames(W)) { if (!/^__[a-z]{2,3}$/.test(k)) continue; let x = null; try { x = W[k]; } catch (_) {} hold(k, x); } return held; }; })();"""
# hc13r (integrate; home's HOME-1): Home's drawn trace was Proof's chart in its §03, which left Home; Proof is read where
# that chart draws now, and Home is still read (a [pathLength] it draws again is held to the rule) without requiring one
# 17 Dec 2026 (rooms/lifecycles): Lifecycles' drawn strokes were its hero plate's rings and its lane's six drawings; the
# page's room took their place (three.js, no SVG draw-in). As with Home: the page is still read, and a [pathLength] it
# draws again is held to the rule, without requiring one
# 17 Dec 2026 (rooms run, company): the 404's drawn walk left the page for a live corridor of the hall (room-company.js,
# WebGL), so the 404 is read as Home is: a [pathLength] it draws again is held to the same rule, none is required
DRAW_MAY_BE_EMPTY = {"Home", "Lifecycles", "the 404"}
DRAW_PAGES = [("index.html", "Home"), ("evidence.html", "Proof"), ("platform.html", "Platform"), ("lifecycles.html", "Lifecycles"), ("blog/index.html", "the blog"),
              ("this-page-does-not-exist", "the 404")]


@check
async def draw_rest(b):
    """a2 (system's request; the 4K bar: a line is whole at any width): at 1440, 2048, 2560 and 3840 (16:9), on Home,
    Platform, Lifecycles, the blog index and the 404, once the page has been scrolled through and every draw-in has had
    3.5 s to finish (an element's own animations are then finished: a band that leaves the screen pauses its draw-in
    mid-line), no [pathLength] element whose stroke is non-scaling and which is drawn above 1:1 rests with a
    stroke-dasharray (a dash sized for the 1920 drawing stopped the line at 1/scale of its length above 1920). Never
    vacuous: [pathLength] elements are read on every page, and non-scaling ones above 1:1 at 2560 and 3840. hc13r: Proof
    is read too (the chart Home drew in §03 draws only there now); Home is still read but may draw none. 17 Dec 2026:
    so may Lifecycles (its plate and lane drawings are the page's room now).
    18 Dec 2026 (CI): the page's room is held still while the page is walked (ROOMS_STILL: it keeps its place and its
    poster and draws no frame; the drawings read here are not the room's). The walk jumps from place to place (the
    pages scroll smoothly by style: scrollTo(0, y) was still travelling when its two frames were drawn) and waits for
    two frames at each. And no drawing is passed over: the walk returns to every band that still waits for its reveal,
    and a drawing whose band is never revealed is a failure with its name (it used to be skipped unsaid)."""
    bad, seen, wide, took, held, again = [], 0, 0, [], set(), 0
    for w in (1440, 2048, 2560, 3840):
        h = round(w * 9 / 16)
        for path, label in DRAW_PAGES:
            t0 = time.monotonic()
            ctx, pg = await open_page(b, path, w, h, loaded=path != "this-page-does-not-exist", init=ROOMS_STILL)
            t1 = time.monotonic()
            r = await pg.evaluate(DRAW_REST)
            await ctx.close()
            took.append((time.monotonic() - t0, f"{label}@{w}"))
            note(f"{label}@{w} {time.monotonic() - t0:.0f} s (opened in {t1 - t0:.0f}, {r['steps']} steps)")
            seen += r["n"]; again += r["again"]; held |= {f"{label} {k}" for k in r["held"]}
            if w >= 2560: wide += r["ns"]
            if not r["n"] and label not in DRAW_MAY_BE_EMPTY: bad.append(f"{label}@{w}: no [pathLength] element read")
            if r["lost"]: bad.append(f"{label}@{w}: {len(r['lost'])} drawing(s) still wait for their reveal after the walk and 8 s on screen ({', '.join(sorted(set(r['lost']))[:4])})")
            bad += [f"{label}@{w}: .{c} at scale {sc} rests with stroke-dasharray {da} (animation {an})" for c, sc, da, an in r["bad"][:6]]
    assert seen and wide, f"draw_rest: vacuous ({seen} [pathLength] elements read, {wide} non-scaling at 2560/3840)"
    assert not bad, f"draw_rest: {len(bad)} problems:\n  " + "\n  ".join(bad[:20])
    slow = max(took)
    print(f"draw_rest: {seen} [pathLength] elements read over {len(DRAW_PAGES)} pages at 1440/2048/2560/3840 ({wide} non-scaling at 2560+), every one at rest whole "
          f"({len(took)} walks in {sum(t for t, _ in took):.0f} s, the longest {slow[1]} {slow[0]:.0f} s; rooms held still: {', '.join(sorted(held)) or 'none'}; {again} band(s) needed a second visit)")


NAV_H = """(() => { const v = getComputedStyle(document.documentElement).getPropertyValue('--nav-h'), n = document.querySelector('header.nav, .nav');
  return { raw: v.trim(), px: parseFloat(v), bar: n ? Math.round(n.getBoundingClientRect().height * 100) / 100 : null }; })()"""


@check
async def nav_h_px(b):
    """a2 (home's request): every script reads the bar's height as parseFloat(getComputedStyle(root).getPropertyValue(
    '--nav-h')). Above 1920 the wide step sets it in rem, and an unregistered custom property's computed value is its
    token ("4.5rem" read as 4.5 px against a 144 px bar at 3840). site.css registers it as a <length>, so the value read
    is resolved: at 3840x2160, 2560x1440, 1440x900 and 390x844, on Home, Lifecycles and Trust, the number read equals the
    bar's height within 0.5 px."""
    bad, n = [], 0
    for w, h in ((3840, 2160), (2560, 1440), (1440, 900), (390, 844)):
        for path in ("index.html", "lifecycles.html", "trust.html"):
            ctx, pg = await open_page(b, path, w, h, loaded=False)
            r = await pg.evaluate(NAV_H)
            await ctx.close()
            n += 1
            if r["bar"] is None or not (abs(r["px"] - r["bar"]) <= 0.5): bad.append(f"{path}@{w}x{h}: --nav-h reads {r['raw']!r} ({r['px']}), the bar is {r['bar']} px")
    assert n == 12 and not bad, "nav_h_px:\n  " + "\n  ".join(bad)
    print(f"nav_h_px: --nav-h reads the bar's height in px on {n} page/width pairs (3840, 2560, 1440, 390)")


# a3 (system's request, the 4K inspector's dom.py): hairlines at device pixels. Every CSS border drawn in the bar, <main>
# and the footer, on every page, in device px; and the arrows' and carets' non-scaling strokes (--icon-stroke).
CRISP_BORDERS = r"""() => {
  const dpr = devicePixelRatio, wide = dpr * innerWidth >= 2880, out = {n: 0, frac: [], one: []};
  for (const el of document.querySelectorAll('header.nav, header.nav *, main, main *, footer, footer *')) {
    const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
    for (const s of ['Top', 'Bottom', 'Left', 'Right']) {
      const w = parseFloat(cs['border' + s + 'Width']);
      if (!(w > 0) || cs['border' + s + 'Style'] === 'none' || /rgba\(0, 0, 0, 0\)|transparent/.test(cs['border' + s + 'Color'])) continue;
      out.n++;
      const d = w * dpr, k = (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).join('.') : el.tagName.toLowerCase()).slice(0, 48) + ' ' + s.toLowerCase();
      if (Math.abs(d - Math.round(d)) > 0.02) out.frac.push(k + ' ' + d.toFixed(2) + ' dpx');
      else if (wide && Math.round(d) < 2) out.one.push(k + ' ' + d.toFixed(2) + ' dpx');
    }
  }
  out.arrows = [...document.querySelectorAll('.arr path, .nav-ch-caret path, .nav-ch-top svg path')].filter(p => p.getClientRects().length).map(p => getComputedStyle(p).strokeWidth);
  // a4: the shift that puts an even-sized arrow's shaft (y 8 of 16) on whole device rows (.arr down, Back to top's across)
  const off = (e, i) => { const t = getComputedStyle(e).translate; if (!t || t === 'none') return 0; const v = t.split(' ').map(parseFloat); return v[i] || 0; };
  out.shifts = [...[...document.querySelectorAll('.arr')].filter(e => e.getClientRects().length).map(e => off(e, 1)),
                ...[...document.querySelectorAll('.nav-ch-top svg')].filter(e => e.getClientRects().length).map(e => off(e, 0))].map(v => +v.toFixed(3));
  return out;
}"""
CRISP_PAGES = ["index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "research.html",
               "research/09-lifecycle-01-ten-sessions.html", "company.html", "access.html", "blog/index.html",
               "blog/in-search-gen-ai-business-model.html", "this-page-does-not-exist"]


@check
async def crisp_4k(b):
    """a3 (system's request; the 4K bar: hairlines at device pixels). On all twelve page kinds at 1440x900@1, 3840x2160@1
    and 1920x1080@2: every CSS border drawn in the bar, <main> and the footer is a whole number of device pixels, and at
    3840 and 1920@2 none is a single device pixel (the 1920 page doubled: a 1 px hairline is 2); the arrows', the
    readout caret's and Back to top's non-scaling strokes compute --icon-stroke on whole device pixels: 1 px at 1440@1,
    2 px at 3840@1 (1440's doubled), 1 px (2 device px) at 1920@2 (a4: was a3's 3 / 1.5 px); and each arrow sits on whole
    device rows: an odd device-px stroke (1440@1) is shifted half a pixel (--icon-shift .5 px: the shaft of an even-sized
    arrow on one row), an even one (3840@1, 1920@2) is not shifted. Never vacuous: borders and arrows are read on every
    page at every size."""
    want = {(1440, 1): "1px", (3840, 1): "2px", (1920, 2): "1px"}
    shift = {(1440, 1): 0.5, (3840, 1): 0.0, (1920, 2): 0.0}
    bad, nb, na, ns = [], 0, 0, 0
    for (w, dpr), stroke in want.items():
        h = round(w * 9 / 16) if w != 1440 else 900
        for path in CRISP_PAGES:
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, loaded=path != "this-page-does-not-exist")
            r = await pg.evaluate(CRISP_BORDERS)
            await ctx.close()
            nb += r["n"]; na += len(r["arrows"])
            if not r["n"]: bad.append(f"{path}@{w}x{dpr}: no border read")
            bad += [f"{path}@{w}x{dpr}: fractional border {x}" for x in r["frac"][:4]]
            bad += [f"{path}@{w}x{dpr}: a one-device-pixel border at 4K {x}" for x in r["one"][:4]]
            odd = sorted(set(r["arrows"]) - {stroke})
            if odd: bad.append(f"{path}@{w}x{dpr}: arrow strokes {odd}, want {stroke}")
            ns += len(r["shifts"])
            off = sorted(set(x for x in r["shifts"] if abs(x - shift[(w, dpr)]) > 0.01))
            if off: bad.append(f"{path}@{w}x{dpr}: arrow shifts {off} px, want {shift[(w, dpr)]} (the shaft on whole device rows)")
    assert nb and na and ns, f"crisp_4k: vacuous ({nb} borders, {na} arrow strokes, {ns} arrow shifts read)"
    assert not bad, f"crisp_4k: {len(bad)} problems:\n  " + "\n  ".join(bad[:24])
    print(f"crisp_4k: {nb} CSS borders on 12 pages at 1440@1, 3840@1 and 1920@2 at whole device pixels (none single at 4K); {na} arrow strokes on --icon-stroke; {ns} arrows on whole device rows")


# a4 (system's optional request; a4-dev item 1): browser zoom on wide screens. A monitor of M screen points at zoom z is a
# CSS window of M/z at devicePixelRatio z (scale 1); Chromium reports outerWidth in screen points (emulated here).
ZOOM_READ = r"""() => { const p = [...document.querySelectorAll('main p')].find(e => e.getClientRects().length && getComputedStyle(e).fontFamily.includes('IBM Plex Sans'));
  return { uz: document.documentElement.classList.contains('uz'), body: p ? parseFloat(getComputedStyle(p).fontSize) * devicePixelRatio : 0,
           sw: document.documentElement.scrollWidth - innerWidth }; }"""


@check
async def zoom_wide(b):
    """a4 (system; WCAG 1.4.4 above 1920): a browser zoom step enlarges the page on a wide screen. At 200 % on a 2560 and a
    3840 monitor, body text is at least 1.9x its size at 100 % in device pixels and html.uz is set; at 100 % html.uz is
    absent; a side panel (2560 window, 2200 page at 1x) and docked developer tools (2560 / 1800 at 2x) never read as a
    zoom. No sideways scroll in any case. Platform and a blog post (the plate pages' and the prose template's root)."""
    cases = [("2560@100%", 2560, 2560, 1, False), ("2560@200%", 2560, 1280, 2, True), ("3840@100%", 3840, 3840, 1, False),
             ("3840@200%", 3840, 1920, 2, True), ("side panel", 2560, 2200, 1, False), ("devtools 2x", 2560, 1800, 2, False)]
    bad, n, ratios = [], 0, []
    for path in ["platform.html", "blog/in-search-gen-ai-business-model.html"]:
        got = {}
        for name, mon, w, dpr, zoomed in cases:
            ctx, pg = await open_page(b, path, w, round(w * 9 / 16), dpr=dpr, reduced=True,
                                      init=f"Object.defineProperty(window, 'outerWidth', {{ get: () => {mon} }});")
            r = got[name] = await pg.evaluate(ZOOM_READ)
            await ctx.close(); n += 1
            if not r["body"]: bad.append(f"{path} {name}: no body paragraph read")
            if r["uz"] != zoomed: bad.append(f"{path} {name}: html.uz {r['uz']}, want {zoomed}")
            if r["sw"] > 1: bad.append(f"{path} {name}: scrolls sideways by {r['sw']} px")
        for mon in (2560, 3840):
            a, z = got[f"{mon}@100%"]["body"], got[f"{mon}@200%"]["body"]
            if a: ratios.append(f"{path.split('/')[-1].split('.')[0][:12]} {mon} {z / a:.2f}x")
            if not (a and round(z / a, 2) >= 1.9): bad.append(f"{path} {mon}: body text {a:.1f} -> {z:.1f} device px at 200 % (want >= 1.9x)")  # (the ratio to 2 places: 45.6 / 24 is 1.9)
    assert not bad, "zoom_wide:\n  " + "\n  ".join(bad)
    print(f"zoom_wide: {n} windows; 200 % on 2560 and 3840 enlarges body text >= 1.9x (html.uz; {', '.join(ratios)}); 100 %, a side panel and docked devtools read no zoom; no sideways scroll")

READOUT_END = r"""async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const nav = document.querySelector('header.nav'), navH = nav.getBoundingClientRect().height, line = navH + (innerHeight - navH) * 0.3;
  const band = document.querySelector('main .cta-band');
  let last = band && band.previousElementSibling; while (last && last.tagName !== 'SECTION' && !last.matches('[data-scene="pin"]')) last = last.previousElementSibling;
  // 17 Dec 2026 (proof, the evidence room): the last chapter may stand inside a pinned room (Proof's cost). Its place is
  // then the room's travel at its data-scene-at; where the room is not pinned it is an ordinary section, read as before
  let room = null;
  if (last && last.tagName !== 'SECTION') { room = last; const secs = room.querySelectorAll('section[data-scene-at]'); last = secs[secs.length - 1] || null; }
  if (!document.querySelector('.nav-ch-btn') || !last || !band) return null;
  const at = async y => { scrollTo({top: y, behavior: 'instant'}); await wait(450); dispatchEvent(new Event('scroll')); await wait(350);
    const b = document.querySelector('.nav-ch-btn'); return {intro: b.classList.contains('is-intro'), txt: (b.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 40)}; };
  const lr = last.getBoundingClientRect();
  const pinned = room && room.firstElementChild && getComputedStyle(room.firstElementChild).position === 'sticky';
  const inLast = await at(pinned ? scrollY + room.getBoundingClientRect().top + (room.offsetHeight - innerHeight) * parseFloat(last.dataset.sceneAt) + 24 : scrollY + lr.top + Math.min(lr.height * .5, 300) - line);
  const inBand = await at(scrollY + band.getBoundingClientRect().top + 40 - line);
  return {inLast, inBand, last: last.id};
}"""


@check
async def readout_end(b):
    """a3 (system's request): past the last chapter the bar's readout shows the wordmark only (it named the wrong place
    over the closing band). On Home, Platform, Lifecycles, Proof, Trust, Company and Research at 1440x900 and 3840x2160:
    with the reading line inside the last chapter the readout names it (.nav-ch-btn without .is-intro, text shown), and
    with the closing band at the reading line it is .is-intro and empty."""
    bad, n = [], 0
    for w, h in ((1440, 900), (3840, 2160)):
        for path in ("index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "company.html", "research.html"):
            ctx, pg = await open_page(b, path, w, h, reduced=True)
            r = await pg.evaluate(READOUT_END)
            await ctx.close()
            if not r: bad.append(f"{path}@{w}: no readout, last chapter or closing band"); continue
            n += 1
            if r["inLast"]["intro"] or not r["inLast"]["txt"]: bad.append(f"{path}@{w}: in its last chapter (#{r['last']}) the readout shows {r['inLast']}")
            if not r["inBand"]["intro"] or r["inBand"]["txt"]: bad.append(f"{path}@{w}: over the closing band the readout shows {r['inBand']}")
    assert n == 14 and not bad, "readout_end:\n  " + "\n  ".join(bad)
    print(f"readout_end: on 7 pages at 1440 and 3840 the readout names the last chapter and shows the wordmark only over the closing band")


DEEP_OFF = """(id => { const el = document.getElementById(id), sp = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
  return el ? Math.round(el.getBoundingClientRect().top - sp) : null; })"""
# award budgets (integrate): every scroll position the page passes through, and where it stood at its first paint
DEEP_GLIDE = """(() => { window.__sc = []; window.__fcp = null;
  addEventListener('scroll', () => window.__sc.push(Math.round(scrollY)), { passive: true });
  new PerformanceObserver(l => l.getEntries().forEach(e => { if (e.name === 'first-contentful-paint') window.__fcp = Math.round(scrollY); }))
    .observe({ type: 'paint', buffered: true }); })();"""
# pages whose scripts start after the first paint (afterpaint.js), one deep link each
DEEP_AFTER_PAINT = (("lifecycles.html", "desk"), ("trust.html", "ledger"), ("research.html", "series"), ("blog/index.html", "series"))


@check
async def deep_links(b):
    """v2x r1 (qa-hostile S2, qa-firefox D3): a link lands where it points and no address can break the page's script.
    /#lc01 and /#governance at 390x844 (touch) and 1440x900, no input: once the page has had 6 s to land, the target's top
    comes to within 2 px of scroll-padding-top and stays there for four samples 0.75 s apart (v2's site.js read the
    overture's own scrolling as the reader's and stopped 3,355 px past or 535 px short). /platform#%E0%A4%A and /#% (a
    malformed escape threw URIError and stopped site.js) load with no page error, and the footer's clocks and legal fold,
    which site.js builds, exist.
    award budgets (integrate): on the pages that start their scripts after the first paint (Lifecycles, Trust, Research,
    the blog index) a deep link lands at once, not in a glide from the top: at 1440x900 every scroll position the page
    passes through, and its position at the first paint, are within 40 px of where it settles; the target's top within
    2 px of scroll-padding-top; and once site.js has run, html scrolls smoothly again (an in-page link still glides).
    (site.css: scroll-behavior auto until html.is-loaded; before it, the browser's own fragment scroll ran under smooth
    and the page painted at 172 px of Lifecycles' 2,527 and slid there.)"""
    bad, got = [], []
    for path, hid in DEEP_AFTER_PAINT:
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(DEEP_GLIDE)
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(f"{BASE}/{path}#{hid}", wait_until="load")
        loaded = await until(pg, "document.documentElement.classList.contains('is-loaded')", 8000)
        await pg.wait_for_timeout(1500)
        r = await pg.evaluate(f"""(() => ({{ y: Math.round(scrollY), sc: window.__sc, fcp: window.__fcp, off: {DEEP_OFF}({hid!r}),
          sb: getComputedStyle(document.documentElement).scrollBehavior }}))()""")
        # A glide from the top passes through positions hundreds of pixels away (the bug this guards: painted at 172 of
        # 2,527). A late web font re-wrapping text above the target moves the landing by tens: on CI's Linux fallback
        # fonts Lifecycles' §01 register (IBM Plex Mono, not preloaded) moved #desk 61 px after the first landing (run
        # 43119441740: [2387, 2448]); Windows' fallbacks move it 0. So the positions passed through may be up to 120 px
        # off; the first paint still has to be within 40 px. (Change request filed: preload the mono face.)
        far = [y for y in r["sc"] if abs(y - r["y"]) > 120]
        if far or r["fcp"] is None or abs(r["fcp"] - r["y"]) > 40:
            bad.append(f"{path}#{hid}@1440: a glide: scroll positions {r['sc'][:8]} (settled {r['y']}), first paint at {r['fcp']} (the first paint within 40 px of the settled position and every position within 120 px wanted)")
        if r["off"] is None or abs(r["off"]) > 2: bad.append(f"{path}#{hid}@1440: the target's top against scroll-padding-top {r['off']} px (within 2 wanted)")
        if not loaded or r["sb"] != "smooth": bad.append(f"{path}#{hid}@1440: after site.js (is-loaded {bool(loaded)}) html's scroll-behavior is {r['sb']!r}, want 'smooth'")
        if errs: bad.append(f"{path}#{hid}@1440: page errors {errs[:2]}")
        got.append(f"{path.split('.')[0]}#{hid} {r['off']}")
        await ctx.close()
    for w, h, touch in ((390, 844, True), (1440, 900, False)):
        for hid in ("lc01", "governance"):
            ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch)
            pg = await ctx.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(f"{BASE}/index.html#{hid}", wait_until="commit")
            await pg.wait_for_timeout(6000)
            off = None
            for _ in range(40):  # it may still be landing on a slow machine: wait for it (up to 10 s more), then it must stay
                off = await pg.evaluate(f"{DEEP_OFF}({hid!r})")
                if off is not None and abs(off) <= 2: break
                await pg.wait_for_timeout(250)
            seq = [off]
            for _ in range(4):
                await pg.wait_for_timeout(750); seq.append(await pg.evaluate(f"{DEEP_OFF}({hid!r})"))
            if any(v is None or abs(v) > 2 for v in seq): bad.append(f"index.html#{hid}@{w}x{h}: the target's top against scroll-padding-top {seq} (px; within 2 wanted, and staying)")
            if errs: bad.append(f"index.html#{hid}@{w}x{h}: page errors {errs[:2]}")
            got.append(f"#{hid}@{w} {seq[-1]}")
            await ctx.close()
    for path in ("platform.html#%E0%A4%A", "index.html#%"):
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        pg = await ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto(f"{BASE}/{path}", wait_until="load")
        ok = await until(pg, "!!document.querySelector('.footer .clocks') && !!document.querySelector('.footer-legal')", 8000)
        if errs or not ok: bad.append(f"{path}@390: page errors {errs[:2]}; footer clocks and legal fold built: {bool(ok)}")
        await ctx.close()
    assert not bad, "deep_links:\n  " + "\n  ".join(bad)
    print(f"deep_links: the after-paint pages' deep links paint at their target, no glide, and Home's land under the bar and stay ({'; '.join(got)} px); two malformed addresses load with site.js running (clocks, legal fold) and no page error")


async def film_player(pg):
    """The film's player, open over the page: a modal dialog with one player, its controls, a way to the film's words and one
    to close it, whole in the window; the still it came from is hidden and the page behind does not scroll."""
    p = await until(pg, """(() => { const d = document.querySelector('dialog.film[open]'), v = d && d.querySelector('video'); if (!v || v.getAnimations().length) return null;
      const r = v.getBoundingClientRect(), k = [...d.querySelectorAll('.film-bar a, .film-bar button')].map(e => { const q = e.getBoundingClientRect(); return [e.textContent.trim(), Math.round(q.width), Math.round(q.height), q.left >= 0 && q.top >= 0 && q.right <= innerWidth && q.bottom <= innerHeight]; });
      const s = document.querySelector('.hero a.hv-media[data-film]');
      return { n: document.querySelectorAll('dialog.film').length, videos: document.querySelectorAll('video').length, modal: d.matches(':modal'), name: d.getAttribute('aria-label') || '', src: v.getAttribute('src'), controls: v.controls, bar: k, words: d.querySelector('.film-bar a').getAttribute('href'),
        w: r.width, whole: r.left >= 0 && r.top >= 0 && r.right <= innerWidth + .5 && r.bottom <= innerHeight + .5, vw: document.documentElement.clientWidth, still: s.getBoundingClientRect().width, hidden: getComputedStyle(s).visibility, inside: d.contains(document.activeElement) }; })()""", 6000)
    assert p and p["n"] == 1 and p["videos"] == 1 and p["modal"] and "OpenEXA film" in p["name"] and p["controls"] and p["whole"] and p["hidden"] == "hidden" and p["inside"], ("the film's player over the page", p)
    assert [k[0] for k in p["bar"]] == ["Read the words", "Close"] and all(k[3] and k[1] >= 24 and k[2] >= 44 for k in p["bar"]) and p["words"].endswith(".txt"), ("the player's bar", p)
    y = await pg.evaluate("scrollY"); await pg.mouse.wheel(0, 600); await pg.wait_for_timeout(250)
    assert await pg.evaluate("scrollY") == y and await pg.evaluate("getComputedStyle(document.documentElement).overflowY") == "hidden", "the page scrolls behind the film"
    return p


async def film_closes(pg, how, act):
    await act()
    assert await until(pg, "!document.querySelector('dialog.film').open && document.querySelector('dialog.film video').paused && document.activeElement === document.querySelector('.hero a.hv-media[data-film]') && getComputedStyle(document.activeElement).visibility === 'visible'", 4000), f"the film does not close by {how}: stopped, its still back in the page and in focus"


@check
async def phone(b):
    """phone: the explorer is an accordion (hc5: on Platform §01, its one page), Home's lab (§02 since hc11, when the still
    stack plate left Home) is drawn inside the 390 px page, a chapter lands under the 64 px bar, the menu sheet is a popover
    over an inert page"""
    # v2x r3: open_page waits until every script home.js lists has run (the instruments start after the first paint)
    errs = []
    ctx, pg = await open_page(b, "index.html", 390, 844, errs=errs)
    # 23 Dec 2026: on a phone the film stands under the buttons, as wide as the window leaves room for; pressed, its player
    # and its written words stand over the page
    if await room_ready(pg, "index.html@390"):
        assert await pg.evaluate("document.querySelector('.hero a.hv-media[data-film]').getBoundingClientRect().width") >= 340, "390: the film's still is not the width of the page"
        await pg.locator(".hero a.hv-media[data-film]").click(); await film_player(pg)
        await film_closes(pg, "the button", lambda: pg.locator("dialog.film .film-close").click())
    # the swarm lab is Home's chapter 02 (#lc01), below the pinned security section
    await pg.evaluate("document.querySelector('#lc01').scrollIntoView({block: 'center', behavior: 'instant'})")
    await expect(pg.locator("#lc01 [data-swarm-live]")).to_be_visible()
    assert await pg.evaluate("document.documentElement.scrollWidth") == 390
    await pg.locator(".nav-toggle").click()  # v2x cut (1 Nov): on phones the toggle opens the sheet; its first items are the chapters
    # a4 (system): the sheet names this page's chapters ("On this page", the list labelled by it) and numbers them, so
    # they never read as the site's pages below them
    await pg.locator("#site-menu .nav-ch-head").wait_for(state="visible", timeout=3000)
    sheet = await pg.evaluate("""(() => { const h = document.querySelector('#site-menu .nav-ch-head'), l = document.querySelector('#site-menu .nav-ch-list');
      const ns = [...l.querySelectorAll('a .n')].filter(n => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden' && n.textContent.trim());
      return { head: h.textContent.trim(), by: l.getAttribute('aria-labelledby') === h.id, links: l.querySelectorAll('a').length, nums: ns.map(n => n.textContent.trim()) }; })()""")
    assert sheet["head"] == "On this page" and sheet["by"] and sheet["links"] >= 3 and len(sheet["nums"]) == sheet["links"], ("390: the sheet's chapter head and numbers", sheet)
    # hc11: by its target; hc13r: #proof left Home, so the chapter after the lab, §03 #economics (Why agents)
    await pg.locator("#site-menu .nav-ch-list a[href='#economics']").click()
    land = await until(pg, "(() => { const t = document.querySelector('#economics').getBoundingClientRect().top, b = document.querySelector('.nav').getBoundingClientRect().bottom; return Math.abs(t - b) <= 2 ? [t, b] : null; })()", 6000)
    assert land, ("the Why agents chapter (#economics) did not land under the bar at 390", await pg.evaluate("[document.querySelector('#economics').getBoundingClientRect().top, document.querySelector('.nav').getBoundingClientRect().bottom]"))
    await pg.locator(".nav-toggle").click()
    assert await until(pg, "document.querySelector('#site-menu').matches(':popover-open') && document.querySelector('main').inert", 3000), "menu sheet did not open"
    await pg.keyboard.press("Escape")
    assert await until(pg, "!document.querySelector('#site-menu').matches(':popover-open') && !document.querySelector('main').inert", 3000), "menu sheet did not close"
    # v2x r1 (system; motion critic r1): Escape pressed on a link inside the sheet (Tab once after opening it) closes the
    # sheet, the page is no longer inert and focus is back on the toggle that opened it
    await pg.locator(".nav-toggle").click()
    assert await until(pg, "document.querySelector('#site-menu').matches(':popover-open')", 3000), "menu sheet did not open a second time"
    await pg.keyboard.press("Tab"); await pg.wait_for_timeout(200)
    inside = await pg.evaluate("(() => { const a = document.activeElement; return a && a.closest('#site-menu') ? a.textContent.trim().slice(0, 30) : null; })()")
    await pg.keyboard.press("Escape")
    back = await until(pg, "!document.querySelector('#site-menu').matches(':popover-open') && !document.querySelector('main').inert && document.activeElement === document.querySelector('.nav-toggle')", 3000)
    assert inside and back, ("Escape from a link inside the sheet", inside, await pg.evaluate("({ open: document.querySelector('#site-menu').matches(':popover-open'), inert: document.querySelector('main').inert, focus: document.activeElement.className })"))
    # v2x r3 (system; r3-mobile minor): every footer list link answers a tap over at least 32 px of height (site.css
    # widens the hit area 5 px above and below without changing the look); read with elementFromPoint at 390
    foot = await pg.evaluate(FOOT_HIT)
    short = [x for x in foot if x["span"] < 32]
    assert foot and not short, ("390: footer links that answer over less than 32 px (text, box height, span)", short, len(foot))
    await ctx.close()
    # hc5 (integrate): the explorer's accordion at 390, on Platform §01 (it ran on Home §02 until HC5 item 1): layer 04's
    # panel opens inline, right after its heading, and nothing overflows the phone
    ctx, pg = await open_page(b, "platform.html", 390, 844, errs=errs)
    assert await until(pg, "!!document.querySelector('#architecture .arch')", 10000), "390: Platform's explorer (#architecture .arch) was not built"
    await pg.evaluate("document.querySelector('#architecture .arch').scrollIntoView({block: 'center', behavior: 'instant'})")
    assert await until(pg, "!!document.querySelector('#architecture .arch.is-narrow')", 10000), "Platform's explorer not narrow at 390"
    await pg.locator("#arch0-b4").click()
    await expect(pg.locator("#arch0-p4")).to_be_visible()
    assert await pg.evaluate("document.querySelector('#arch0-p4').previousElementSibling === document.querySelectorAll('#architecture h3.arch-h')[3]")
    assert await pg.evaluate("document.documentElement.scrollWidth") == 390
    assert not errs, errs
    await ctx.close()
    print(f"phone: Home's lab drawn inside 390, Platform's explorer accordion opens inline, the sheet's chapters headed \"On this page\" and numbered ({', '.join(sheet['nums'])}), the Why agents chapter lands under the bar, menu sheet opens (page inert) and Escape closes it, also from a link inside it ({inside!r}: focus back on the toggle); "
          f"{len(foot)} footer links answer over >= 32 px (least {min(x['span'] for x in foot)})")


FOOT_HIT = r"""(async () => { const out = [];
  const links = [...document.querySelectorAll('footer ul li a')].filter(a => { const r = a.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(a).visibility !== 'hidden'; });
  for (const a of links) { a.scrollIntoView({ block: 'center', behavior: 'instant' }); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const r = a.getBoundingClientRect(), cx = r.left + Math.min(r.width / 2, 12), cy = r.top + r.height / 2;
    const at = y => { const e = document.elementFromPoint(cx, y); return !!e && (e === a || a.contains(e)); };
    let up = 0, dn = 0; while (up < 40 && at(cy - up - 1)) up++; while (dn < 40 && at(cy + dn + 1)) dn++;
    out.push({ t: a.textContent.replace(/\s+/g, ' ').trim().slice(0, 30), h: Math.round(r.height), span: up + dn + 1 }); }
  return out; })()"""


@check
async def reduced_motion(b):
    """reduced motion: the explorer is open and still (hc5: on Platform §01, its one page); Home's swarm lab is a still study with no motion control (until
    the 1 Nov cut: Home's ledger stream started paused; the stream left the site); Trust verifies at once"""
    errs = []
    ctx, pg = await open_page(b, "index.html", 1440, 900, reduced=True, errs=errs)  # until every script home.js lists has run
    # v2x cut (1 Nov): Home's running instrument is the swarm lab (the agent log left the page); under reduced motion it is
    # drawn as a still study and offers no Pause motion
    await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
    await expect(pg.locator("[data-swarm-live] [data-sw-state]")).to_have_text("Static study")
    await expect(pg.locator("[data-swarm-live] [data-sw-motion]")).to_be_hidden()
    # hc5 (integrate): the explorer runs on Platform §01 only (Home §02 draws its plate, still): open at once, no Pause
    await pg.goto(f"{BASE}/platform.html", wait_until="load")
    await pg.evaluate("document.querySelector('#architecture .arch').scrollIntoView({block: 'center', behavior: 'instant'})")
    assert await until(pg, "!!document.querySelector('#architecture .arch.is-ready')", 1500), "Platform's explorer not open at once under reduced motion"
    await expect(pg.locator("#architecture .arch-motion")).to_be_hidden()
    await pg.goto(f"{BASE}/trust.html", wait_until="load")
    await pg.locator("[data-lt-verify]").click()
    await expect(pg.locator("[data-ledger=replay] [data-lt-state]")).to_contain_text("Verified here · 8 of 8 links hold", timeout=1500)
    assert not errs, errs
    await ctx.close()
    print("reduced motion: explorer open and still (no motion control), the swarm lab a still study (no motion control), Trust verifies at once")


def cubic(e):
    """a CSS easing keyword or cubic-bezier() as a function of progress"""
    pts = {"linear": None, "ease": (.25, .1, .25, 1), "ease-in": (.42, 0, 1, 1), "ease-out": (0, 0, .58, 1), "ease-in-out": (.42, 0, .58, 1)}
    m = re.match(r"cubic-bezier\(([^)]+)\)", e or "")
    p = tuple(float(v) for v in m[1].split(",")) if m else pts.get((e or "linear").strip(), None)
    if not p: return lambda t: t
    x1, y1, x2, y2 = p
    def f(t):
        lo, hi, s = 0.0, 1.0, t
        for _ in range(30):
            s = (lo + hi) / 2
            x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3
            lo, hi = (s, hi) if x < t else (lo, s)
        return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3
    return f


LINK_PAGES = ["index", "platform", "lifecycles", "evidence", "trust", "company", "access", "research"]
# 22 Dec 2026: a room's own way out of its pinned tour (Lifecycles' "Skip to the simulation") is a second link to a place the
# page links in plain sight, and there is no tour without the room: it is not counted as a link the reader would lose
LINKS = "(() => [...document.querySelectorAll('main a[href]')].filter(a => { const r = a.getBoundingClientRect(), cs = getComputedStyle(a); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && !a.closest('[hidden]') && !a.matches('.lr-skip'); }).length)()"
POSTS = "(() => [...document.querySelectorAll('li.post a')].filter(a => { const r = a.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(a).visibility !== 'hidden'; }).length)()"


@check
async def no_js(b):
    """no JavaScript: every page readable at 390 (h1 shown, no overflow); the homepage's static objects; the menu popover.
    Home at 390 and 1440 has a dark poster, all five steps with their own stills and no dead controls."""
    ctx = await b.new_context(java_script_enabled=False, viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    for name in PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load")
        op = await pg.locator("main h1").first.evaluate("el => getComputedStyle(el).opacity")
        assert op != "0", (name, "h1 hidden without JS")
        sw = await pg.evaluate("document.documentElement.scrollWidth")
        assert sw <= 391, (name, sw)
    await pg.goto(f"{BASE}/index.html", wait_until="load")
    await pg.screenshot(path=str(OUT / "index-nojs-390.png"), full_page=False)
    nj = await pg.evaluate("""(() => { const q = s => document.querySelectorAll(s).length;
      return { loader: q('.loader'), proof: q('.proof-list li'), stream: q('[data-ledger-stream] .lt-rec'),
        chain: q('.chain-list li'), gates: q('[data-sw-gates] li'), bar: getComputedStyle(document.querySelector('.swarm-bar')).display,
        stack: q('#stack'), see: (document.querySelector('.hero .hero-cta a.btn--ghost') || { getAttribute: () => null }).getAttribute('href') }; })()""")
    # v2x cut (1 Nov): each layer of the stack shows its name (the In / Out pairs left the page; the job line is the
    # explorer's, with JavaScript); integrate hc1 (4 Nov): the name alone, no verb column (HC1 item 2: the name says it, as
    # on Platform), so a stray <small> verb fails; the session list is the <noscript> record now, drawn as scripts are off.
    # Owner's-eye fix (1 Nov): Home's agent log left the page (stream 0; it started from four records); the chain stays.
    # hc5 (integrate): Home §02 drew Platform's plate as static markup; hc11: that chapter left Home, and its hero's "See the
    # stack" reaches Platform without JS. The eight layers with the boundary after 04, each name readable, are checked on
    # Platform §01 below (the list is the explorer's, Platform's)
    assert nj["loader"] == 0 and nj["proof"] == 10 and nj["stream"] == 0 and nj["chain"] == 8 and nj["gates"] == 6 and nj["bar"] == "none", nj
    assert nj["stack"] == 0 and nj["see"] == "platform.html", nj
    async def home_plain(page, tag):
        out = hero_issues(tag, await hero_ready(page))
        bar = await page.evaluate(BAR_NOW)
        if bar["solid"] or (bar["cr"] or 0) < 4.5: out.append(f"{tag}: expected readable text over dark poster, got {bar}")
        await room_stills(page, tag, js=False)
        await page.evaluate("window.scrollTo(0, 0)")
        return out
    hj = await home_plain(pg, "index.html@390x844 without JavaScript")
    c1440 = await b.new_context(java_script_enabled=False, viewport={"width": 1440, "height": 900})
    p1440 = await c1440.new_page(); await p1440.goto(f"{BASE}/index.html", wait_until="load")
    hj += await home_plain(p1440, "index.html@1440x900 without JavaScript")
    await p1440.evaluate("document.querySelector('#security').scrollIntoView({behavior: 'instant'})")
    await p1440.screenshot(path=str(OUT / "index-nojs-1440-security.png")); await c1440.close()
    assert not hj, "no_js: Home without JavaScript:\n  " + "\n  ".join(hj)
    await pg.locator(".nav-toggle").click()
    assert await pg.evaluate("document.querySelector('#site-menu').matches(':popover-open')"), "menu sheet does not open without JavaScript"
    await pg.goto(f"{BASE}/evidence.html", wait_until="load")
    assert await pg.locator("[data-proof-fig]").is_hidden() and await pg.locator("table[data-proof-table] tbody tr").count() == 10
    await pg.goto(f"{BASE}/trust.html", wait_until="load")
    assert await pg.locator(".lt-rec").count() == 9
    await pg.goto(f"{BASE}/platform.html", wait_until="load")
    pl = await pg.evaluate("""(() => { const kids = [...document.querySelectorAll('#architecture .layers > *')], bi = kids.findIndex(e => e.classList.contains('layer-boundary'));
      return { layers: document.querySelectorAll('#architecture .layers .layer').length, before: bi < 0 ? -1 : kids.slice(0, bi).filter(e => e.classList.contains('layer')).length,
        io: [...document.querySelectorAll('#architecture .layers .layer')].every(l => { const h = l.querySelector('h3');
          return !!h && h.textContent.trim().length > 0 && !h.querySelector('small') && h.getClientRects().length > 0; }) }; })()""")
    assert pl["layers"] == 8 and pl["before"] == 4 and pl["io"], ("platform.html@390 without JavaScript: the eight layers, the boundary after 04, each name shown", pl)
    # v2x r1 (qa-hostile S3): no dead controls without JavaScript: on Lifecycles the desk and its caption are not drawn
    # and its no-JS note is, at 390 here and at 768 below
    DESK_NOJS = "(() => { const d = s => { const e = document.querySelector(s); return e ? getComputedStyle(e).display : null; }; return { desk: d('.desk'), cap: d('.desk-cap'), note: d('.desk-nojs') }; })()"
    await pg.goto(f"{BASE}/lifecycles.html", wait_until="load")
    dn = await pg.evaluate(DESK_NOJS)
    assert dn["desk"] == "none" and dn["cap"] in ("none", None) and dn["note"] not in ("none", None), ("lifecycles.html@390 without JavaScript: the desk", dn)
    c768 = await b.new_context(java_script_enabled=False, viewport={"width": 768, "height": 1024})
    p768 = await c768.new_page(); await p768.goto(f"{BASE}/lifecycles.html", wait_until="load")
    dn768 = await p768.evaluate(DESK_NOJS); await c768.close()
    assert dn768["desk"] == "none" and dn768["cap"] in ("none", None) and dn768["note"] not in ("none", None), ("lifecycles.html@768 without JavaScript: the desk", dn768)
    # v2x tests pass (30 Oct): Access without JavaScript says the form needs it and that nothing was sent (contracts §1.14)
    await pg.goto(f"{BASE}/access.html", wait_until="load")
    await expect(pg.locator("form[data-access] p.form-error", has_text="The request form needs JavaScript to prepare the email. Enable it and reload. Nothing has been submitted.")).to_be_visible()
    # Round 2 (PG-R2-1, director's test list): without JavaScript the reader keeps the links. On each hand-written page
    # and research.html the visible a[href] in main are at least 90% of those with JavaScript; research.html shows its
    # ten notes ('li.post a'), which a no-JS rule hid at 1a6b9fb
    nojs = {}
    for name in LINK_PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load")
        nojs[name] = await pg.evaluate(LINKS)
    await pg.goto(f"{BASE}/research.html", wait_until="load")
    posts = await pg.evaluate(POSTS)
    await ctx.close()
    ctx = await b.new_context(viewport={"width": 390, "height": 844})
    pg = await ctx.new_page()
    low = []
    for name in LINK_PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load"); await pg.wait_for_timeout(900)
        withjs = await pg.evaluate(LINKS)
        if nojs[name] < 0.9 * withjs: low.append(f"{name}.html@390: {nojs[name]} visible links in main without JavaScript, {withjs} with it")
    await ctx.close()
    assert not low and posts == 10, f"no_js: {low}; research.html shows {posts} visible 'li.post a' without JavaScript (10 expected)"
    print(f"fallbacks: readable without JS on every page (Home's first screen and its five security steps with stills at 390 and 1440, sessions list, chain records, Trust's ledger excerpt, six gates, Home's See the stack to Platform, Platform's eight layers with the boundary after 04, menu sheet as a popover, no loader, the desk's note instead of a dead desk at 390 and 768); "
          f"links kept without JS on {len(LINK_PAGES)} pages, research.html lists its {posts} notes")


@check
async def no_webgl(b):
    """Without WebGL or without any canvas context the room opens into five illustrated steps.
    hc30r (RES-1, COMP-1; integrate, standing in for tests, on research's and company's requests; TESTS.md section 53):
    the figures use no WebGL now (figure.js draws lattices on a 2D canvas, a note's hero is its generated still, Company's
    hero is a 2D canvas of its own), so "every figure stage falls back (.no-figure)" would now assert a fault. The
    principle, "a page that cannot draw shows a complete picture", is held in both of its cases. Without WebGL the
    figures are drawn as ever: the index's stage is figure-ready and not no-figure, a note's hero shows its still
    (svg.fs-still, laid out) and is figure-ready, Company's hero is live. Without any canvas context (getContext
    returning null for every kind) the pages fall back whole: the index's stage is no-figure, its shelf is no-plate and
    the list is wider than beside the plate; a note is unchanged (it has no canvas); Company's hero shows its still
    (company.css brings it in 4 s after the page shows where the script has not gone live) and never says it is live.
    17 Dec 2026 (rooms run, company): Company's hero is a WebGL room now (room-company.js). In both cases it must give
    way to its still: the room is marked .is-off (the page's ordinary layout), its poster is loaded and laid out, its
    canvas is not shown, and it never says it is live. (It was: live on a 2D canvas without WebGL; its SVG still without
    any canvas.)"""
    FIGS = r"""(() => { const q = s => document.querySelector(s), on = e => !!e && !!e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
      const idx = q('#research-figure'), art = q('.article-figure'), co = q('[data-room="company"]'), cim = co && co.querySelector('img.rc-poster'), shelf = q('.rs-shelf'), list = q('.posts-list');
      return { idx: idx && { ready: idx.classList.contains('figure-ready'), none: idx.classList.contains('no-figure'), canvas: on(idx.querySelector('canvas')),
                             noPlate: !!shelf && shelf.classList.contains('no-plate'), listW: list ? Math.round(list.getBoundingClientRect().width) : 0 },
               art: art && { ready: art.classList.contains('figure-ready'), none: art.classList.contains('no-figure'), still: on(art.querySelector('svg.fs-still')), canvas: !!art.querySelector('canvas') },
               co: co && { live: co.classList.contains('is-live') || co.classList.contains('is-on'), off: co.classList.contains('is-off'), still: on(cim) && cim.complete && cim.naturalWidth > 0, canvas: on(co.querySelector('canvas.rc-cv')) } }; })()"""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("(() => { const o = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function(k, ...a) { return /webgl/.test(k) ? null : o.call(this, k, ...a); }; })();")
    pg = await ctx.new_page()
    herrs = []
    pg.on("pageerror", lambda e: herrs.append(str(e)))
    await pg.goto(f"{BASE}/index.html", wait_until="load")
    await until(pg, LOADED, 15000); await pg.wait_for_timeout(1500)
    await until(pg, "!!document.querySelector('#world.is-off')", 16000)
    hb = hero_issues("index.html@1440x900 without WebGL", await hero_ready(pg))
    await room_stills(pg, "Home without WebGL")
    if herrs: hb.append(f"index.html@1440x900 without WebGL: page errors {herrs[:3]}")
    assert not hb, "no_webgl: Home without WebGL:\n  " + "\n  ".join(hb)
    await pg.screenshot(path=str(OUT / "index-nowebgl.png"), animations="disabled")
    seen = {}
    for name in FIGURE_PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load")
        await pg.wait_for_timeout(1500)
        st = seen[name] = await pg.evaluate(FIGS)
        if name == "company":
            for _ in range(40):  # the room gives way as soon as its script starts (after the page's load and first paint)
                if st["co"] and st["co"]["off"]: break
                await pg.wait_for_timeout(250); st = seen[name] = await pg.evaluate(FIGS)
            assert st["co"] and st["co"]["off"] and st["co"]["still"] and not st["co"]["canvas"] and not st["co"]["live"], (name, "without WebGL Company's room does not give way to its still", st)
        elif name == "research": assert st["idx"] and st["idx"]["ready"] and not st["idx"]["none"] and st["idx"]["canvas"] and not st["idx"]["noPlate"], (name, "without WebGL the index's plate is not drawn", st)
        else: assert st["art"] and st["art"]["ready"] and not st["art"]["none"] and st["art"]["still"], (name, "without WebGL the note's hero does not show its still", st)
    await pg.screenshot(path=str(OUT / "article-nowebgl.png"))
    await ctx.close()
    # no canvas context of any kind
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("HTMLCanvasElement.prototype.getContext = function () { return null; };")
    pg = await ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/index.html", wait_until="load")
    await until(pg, LOADED, 15000); await pg.wait_for_timeout(1500)
    await until(pg, "!!document.querySelector('#world.is-off')", 16000)
    hb = hero_issues("index.html@1440x900 without a canvas context", await hero_ready(pg))
    await room_stills(pg, "Home without a canvas context")
    await pg.screenshot(path=str(OUT / "index-nocanvas.png"), animations="disabled")
    assert not hb, "no_webgl: Home without any canvas context:\n  " + "\n  ".join(hb)
    for name in FIGURE_PAGES:
        await pg.goto(f"{BASE}/{name}.html", wait_until="load")
        await pg.wait_for_timeout(1500)
        st = await pg.evaluate(FIGS)
        if name == "company":
            for _ in range(40):  # the room gives way as soon as its script starts
                if st["co"] and st["co"]["off"]: break
                await pg.wait_for_timeout(250); st = await pg.evaluate(FIGS)
            assert st["co"] and st["co"]["off"] and st["co"]["still"] and not st["co"]["canvas"] and not st["co"]["live"], (name, "without a canvas context Company's room does not give way to its still", st)
        elif name == "research":
            assert st["idx"] and st["idx"]["none"] and st["idx"]["noPlate"] and not st["idx"]["canvas"], (name, "without a canvas context the index's stage did not fall back (no-figure, the shelf no-plate)", st)
            assert st["idx"]["listW"] > seen[name]["idx"]["listW"], (name, "without its plate the list is no wider than beside it", st["idx"]["listW"], seen[name]["idx"]["listW"])
        else:
            assert st["art"] and st["art"]["still"] and not st["art"]["canvas"] and st["art"] == seen[name]["art"], (name, "a note's hero changed without a canvas context (it has no canvas)", st, seen[name])
    await pg.screenshot(path=str(OUT / "company-nocanvas.png"))
    assert not errs, ("a page threw without a canvas context", errs)
    await ctx.close()
    print("fallbacks: Home without WebGL or any canvas context shows five open steps with stills; without WebGL the figures are drawn (the index's plate, a note's still, Company's hero); without any canvas context the index's stage and shelf fall back, a note keeps its still and Company shows its still")


# ================================================================ round 1 (v2) guards, one per item of the director's list
# ---- counters: never a value other than the final one (NV1, PF1, SW3, PG10; D13)
COUNT_ROWS = [  # page, viewport, the row's value cells, the record-derived cells ("record") or the director's literals
    # v2x cut (1 Nov): every stats row the site still has. Home's row lost ">10 bps" and "10/10" (the chart and the heading
    # say them; check_static compares those with #oxa-sessions) and keeps the CEO's 3 and 5; Proof's hero row and
    # Platform's swarm row left the pages. The principle is unchanged: no figure ever shows a value it does not end on.
    # hc5 (integrate): Home §04's 3 and 5 left the site (HC5 item 2); Home's figures are the first screen's four (owner,
    # 2 Nov: exactly as v2 set them), read here in their place
    ("index.html", (1440, 900), ".hero-stats b", ["5–50K", "90%", "6"]),
    ("company.html", (1440, 900), ".crew-stats b", ["4", "10", "100+"]),
]
STATIC_TEXTS = """async (sel) => { const norm = s => s.replace(/\\s+/g, ' ').trim();
  const html = await (await fetch(location.pathname, {cache: 'no-store'})).text();
  const doc = new DOMParser().parseFromString(html, 'text/html');
  return { now: [...document.querySelectorAll(sel)].map(e => norm(e.textContent)), markup: [...doc.querySelectorAll(sel)].map(e => norm(e.textContent)) }; }"""
SAMPLE_TEXTS = """async (sel) => { const norm = s => s.replace(/\\s+/g, ' ').trim(), out = [];
  for (let k = 0; k <= 16; k++) { out.push([...document.querySelectorAll(sel)].map(e => norm(e.textContent))); await new Promise(r => setTimeout(r, 100)); }
  return out; }"""


@check
async def counters(b):
    """every stats figure shows its final value at load (before any scroll), and at every 100 ms sample over 1.6 s after
    its row scrolls into view: the markup's value, which for the proof rows is derived from #oxa-sessions"""
    bad = []
    for path, (w, h), sel, want in COUNT_ROWS:
        ctx, pg = await open_page(b, path, w, h)
        await pg.wait_for_timeout(300)
        t = await pg.evaluate(STATIC_TEXTS, sel)
        ref = t["markup"]
        if want == "record":
            rc = await pg.evaluate(RECORD)
            derived = [f">{rc['floor']:g}{rc['unit']}", f"{rc['above']}/{rc['total']}"]
            if ref[:2] != derived: bad.append(f"{path}@{w}x{h}: the markup's stats {ref[:2]} are not the record's {derived}")
        elif ref[:len(want)] != want: bad.append(f"{path}@{w}x{h}: the markup's stats {ref} do not start {want}")
        if not ref: bad.append(f"{path}@{w}x{h}: no stats cells for {sel}"); await ctx.close(); continue
        if t["now"] != ref: bad.append(f"{path}@{w}x{h}: at load (row not yet in view) {sel} reads {t['now']}; final {ref}")
        await pg.evaluate("(sel) => document.querySelector(sel).scrollIntoView({block: 'center', behavior: 'instant'})", sel)
        rows = await pg.evaluate(SAMPLE_TEXTS, sel)
        off = [(k * 100, r) for k, r in enumerate(rows) if r != ref]
        if off: bad.append(f"{path}@{w}x{h}: {len(off)} of {len(rows)} samples after scrolling the row in differ from {ref}, e.g. {off[:3]}")
        await ctx.close()
    assert not bad, "counters:\n  " + "\n  ".join(bad)
    print(f"counters: {len(COUNT_ROWS)} stats rows read their final values at load and in 17 samples after their reveal")


# ---- the bar's tone is the band's under it (NV3; until 15 Dec 2026: the bar at the overture's paper hand-off)
@check
async def nav_handoff(b):
    """The bar starts clear with paper lettering over the dark room. Check 4.5:1 there and on steps 1, 3 and 5,
    and both tones after jumps and 20px walks each way. Sample the same line as site.js with 8px either side,
    allow six frames for a walking handoff and read jumps after 30 frames."""
    bad, n = [], 0
    def tone(s):
        """the tone the bar should have from the band under it, None at a boundary between two bands"""
        u = s["under"]
        if not all(u) or len({(x["id"], x["dark"]) for x in u}) != 1: return None
        return u[0]["dark"]
    def wrong(s): t = tone(s); return t is not None and t != s["dark"]
    say = lambda s: f"the bar is {'ink' if s['dark'] else 'paper'} (class={s['cls']!r}) over {s['under'][1]['id']!r}, {'an ink' if s['under'][1]['dark'] else 'a paper'} band"
    dim = lambda s: tone(s) is not None and (s["cr"] is None or s["cr"] < 4.5)
    TOP = "(id) => Math.round(document.getElementById(id).getBoundingClientRect().top + scrollY)"
    async def at_top(pg, tag):
        nonlocal n
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        s = await pg.evaluate(BAR, 2); n += 1
        if not s["dark"] or s["solid"] or tone(s) is not True: bad.append(f"{tag} at the top: expected clear dark-start bar, got {s}")
        if s["cr"] is None or s["cr"] < 4.5: bad.append(f"{tag} at the top: the bar's words stand at {s['cr']}:1 on {s['ground']} (4.5:1)")
    for w, h in ((1440, 900), (3840, 2160)):
        ctx, pg = await open_page(b, "index.html", w, h)
        tag = f"index.html@{w}x{h}"
        await at_top(pg, tag)
        tones = set()
        if await room_ready(pg, tag):
            await pg.locator(".nw-motion").click()
        marker = await pg.locator(".nw-mark").get_attribute("id")
        for src, dst in (("", "lc01"), ("lc01", marker), ("", "governance"), ("lc01", "lifecycles"), ("lc01", "economics"),
                         ("lifecycles", marker), ("economics", "governance")):
            y0 = (await pg.evaluate(TOP, src)) + 40 if src else 0
            await pg.evaluate(f"window.scrollTo({{top: {y0}, behavior: 'instant'}})"); await pg.wait_for_timeout(400)
            y = (await pg.evaluate(TOP, dst)) + round(h / 5)
            await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})")
            s = await pg.evaluate(BAR, 30); n += 1
            if tone(s) is not None: tones.add(tone(s))
            if wrong(s): bad.append(f"{tag} jump from {src or 'the top'} to #{dst} (y={s['y']}): 30 frames after the jump {say(s)}")
            elif dim(s): bad.append(f"{tag} jump from {src or 'the top'} to #{dst} (y={s['y']}): the bar's words stand at {s['cr']}:1 on {s['ground']} (4.5:1)")
        if tones != {True, False}: bad.append(f"{tag}: the jumps landed on plainly {'ink' if True in tones else 'paper' if False in tones else 'no'} bands only (both tones must be tested)")
        await ctx.close()
    for w, h in ((1440, 900), (768, 1024), (390, 844)):
        ctx, pg = await open_page(b, "index.html", w, h, touch=w < 800)
        tag = f"index.html@{w}x{h}"
        await at_top(pg, tag)
        if await room_ready(pg, tag):
            await pg.locator(".nw-motion").click()
            for k in (1, 3, 5):
                await room_step(pg, k)
                s = await pg.evaluate(BAR, 2); n += 1
                if not s["dark"] or tone(s) is not True or dim(s): bad.append(f"{tag} on step {k}: expected readable dark bar, got {s}")
        tones = set()
        for edge in ("lc01", "lifecycles", "governance"):
            await pg.evaluate(f"window.scrollTo({{top: {(await pg.evaluate(TOP, edge)) - 300}, behavior: 'instant'}})"); await pg.wait_for_timeout(500)   # the chapters round the edge are laid out
            end = await pg.evaluate(TOP, edge)
            ys = list(range(end - 240, end + 121, 20))
            for way, seq in (("down", ys), ("up", ys[::-1])):
                for y in seq:
                    await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})")
                    s = await pg.evaluate(BAR, 2); n += 1
                    if tone(s) is not None: tones.add(tone(s))
                    if wrong(s):
                        s2 = await pg.evaluate(BAR, 6)
                        if wrong(s2): bad.append(f"{tag} walking {way} across #{edge}'s top, y={y}: {say(s2)}")
                await pg.wait_for_timeout(400)
                s = await pg.evaluate(BAR, 2); n += 1
                if wrong(s): bad.append(f"{tag} at rest after walking {way} across #{edge}'s top (y={s['y']}): {say(s)}")
                elif dim(s): bad.append(f"{tag} at rest after walking {way} across #{edge}'s top (y={s['y']}): the bar's words stand at {s['cr']}:1 on {s['ground']} (4.5:1)")
        if tones != {True, False}: bad.append(f"{tag}: the walks met plainly {'ink' if True in tones else 'paper' if False in tones else 'no'} bands only (both tones must be tested)")
        await ctx.close()
    assert not bad, f"nav_handoff: {len(bad)} samples with the bar in the wrong tone or unreadable:\n  " + "\n  ".join(bad[:12])
    print(f"nav_handoff: {n} samples (the top, the pinned section, walks across three hand-offs at 1440, 768, 390; one-shot jumps at 1440 and 3840); the bar is clear and readable on the first screen and takes the tone of the band under it everywhere")


# ---- the ledger panel never moves the page (LG2)
FOLD = r"""(() => { const l = document.querySelector('[data-ledger=replay]'), m = l.querySelector('[data-lt-more]'), t = l.querySelector('.lt-track'), d = l.querySelector('[data-f="d"]').getBoundingClientRect(), bar = document.querySelector('.nav').getBoundingClientRect().bottom;
  return { more: !!m && m.getClientRects().length > 0, shown: [...t.children].filter(x => x.getClientRects().length).length, high: t.getBoundingClientRect().bottom - l.getBoundingClientRect().top, bar, edit: d.top > bar && d.bottom < innerHeight }; })()"""


@check
async def ledger_height(b):
    """a ledger being written never moves the page: on Trust, with the excerpt [data-ledger=replay] centred and Replay
    pressed, document.body.scrollHeight stays within 1 px until the nine records are written again, and the layout
    shifts in that time (no input after the press) sum to < 0.01, at 1440 (a horizontal strip) and at 390 (a column).
    v2x cut, owner's-eye fix (1 Nov): until then this read Home's running stream ([data-ledger=live]), which left the site
    with Home's agent log; Trust's replay is the one ledger still written while the reader watches.
    22 Dec 2026 (quality round): a phone shows all nine records from the first paint, in one window under the page's bar
    (until then its first four, so a reader never saw whether anything settled). The fold ([data-lt-more]) is drawn only
    while a record is being changed, so the record and its editor share the window; it is asserted there, and that a
    failing verification opens the list again."""
    bad = []
    for w, h, orient in ((1440, 900, "horizontal"), (390, 844, "vertical")):
        ctx, pg = await open_page(b, "trust.html", w, h)
        await pg.evaluate("document.querySelector('[data-ledger=replay]').scrollIntoView({block: 'center', behavior: 'instant'})")
        if not await until(pg, "(() => { const l = document.querySelector('[data-ledger=replay]'), r = l.querySelector('[data-lt-replay]'); return l.classList.contains('lt-ready') && r && !r.hidden; })()", 8000 if MODE["throttle"] <= 1 else 30000):
            bad.append(f"trust.html@{w}x{h}: the excerpt did not mount with its Replay control"); await ctx.close(); continue
        fold = await pg.evaluate(FOLD)
        if fold["more"] or fold["shown"] != 9: bad.append(f"trust.html@{w}x{h}: {fold['shown']} of the nine records shown at load{', the rest behind a control' if fold['more'] else ''} (all nine expected)")
        if fold["high"] > h - fold["bar"]: bad.append(f"trust.html@{w}x{h}: the nine records and their controls are {fold['high']:.0f} px high, more than the window under the bar ({h - fold['bar']:.0f})")
        await pg.wait_for_timeout(1200)
        o = await pg.evaluate("(() => { const t = document.querySelector('[data-ledger=replay] .lt-track'); return t && t.getAttribute('aria-orientation'); })()")
        if o != orient: bad.append(f"trust.html@{w}x{h}: the excerpt's track is {o!r}, expected {orient!r}")
        await pg.evaluate("""(() => { const S = window.__lsh = []; new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput)
          S.push([Math.round(e.startTime), +e.value.toFixed(4), (e.sources || []).slice(0, 2).map(s => s.node && s.node.nodeType === 1 ? s.node.tagName + '.' + String(s.node.className || '').split(' ')[0] : '?')]); })).observe({ type: 'layout-shift', buffered: false }); })()""")
        h0 = await pg.evaluate("document.body.scrollHeight")
        await pg.locator("[data-ledger=replay] [data-lt-replay]").click()
        # sampled every 100 ms until a second after the state says 'Replayed' (a replay of nine records takes about 6 s)
        hs = await pg.evaluate("""async () => { const out = [], st = document.querySelector('[data-ledger=replay] [data-lt-state]'); let done = 0;
          for (let k = 0; k < 200 && done < 10; k++) { out.push([document.body.scrollHeight, st.textContent]); if (/^Replayed/.test(st.textContent)) done++; await new Promise(r => setTimeout(r, 100)); } return out; }""")
        states = [t for _, t in hs]
        if not any(t.startswith("Replaying") for t in states) or not states[-1].startswith("Replayed"):
            bad.append(f"trust.html@{w}x{h}: the replay did not run to its end: {sorted(set(states))[:4]} ... {states[-1]!r}")
        moved = [(k * 100, v) for k, (v, _) in enumerate(hs) if abs(v - h0) > 1]
        if moved: bad.append(f"trust.html@{w}x{h}: body.scrollHeight {h0} moved {len(moved)} times during the replay (range {min(v for v, _ in hs)}-{max(v for v, _ in hs)}), e.g. {moved[:4]}")
        lsh = await pg.evaluate("window.__lsh")
        cls = sum(x[1] for x in lsh)
        if cls >= 0.01: bad.append(f"trust.html@{w}x{h}: layout shifts during the replay sum to {cls:.4f} (budget < 0.01): {sorted(lsh, key=lambda x: -x[1])[:4]}")
        if orient == "vertical":
            await pg.locator("[data-ledger=replay] [data-lt-edit]").click(); await pg.wait_for_timeout(1200)
            f2 = await pg.evaluate(FOLD)
            if not f2["more"] or f2["shown"] != 4 or not f2["edit"]: bad.append(f"trust.html@{w}x{h}: while a record is changed, the list folds to four with its editor in the window: {f2}")
            await pg.keyboard.type("x"); await pg.keyboard.press("Enter"); await pg.wait_for_timeout(400)
            f3 = await pg.evaluate(FOLD)
            if f3["more"] or f3["shown"] != 9: bad.append(f"trust.html@{w}x{h}: Verify does not open the nine again: {f3}")
        await ctx.close()
    assert not bad, "ledger_height:\n  " + "\n  ".join(bad)
    print("ledger_height: Trust's replay writes its nine records again with body.scrollHeight constant (±1 px) and layout shifts < 0.01, at 1440 (row) and 390 (column), all nine in one window from the start; a phone folds only while a record is changed")


# ---- 22 Dec 2026: the record the keys reach stays in the window
LEDGER_HELD = """(() => { const t = document.querySelector('[data-ledger=replay] .lt-track'), a = document.activeElement, bar = document.querySelector('header.nav').getBoundingClientRect().bottom, out = { rec: 0, who: a.tagName + ' ' + a.textContent.trim().slice(0, 24), y: scrollY, bar, H: innerHeight };
  if (a.parentElement !== t) return out;
  const r = a.getBoundingClientRect(), x = r.left + r.width / 2, hit = y => { const e = document.elementFromPoint(x, y); return !!e && a.contains(e); };
  return Object.assign(out, { rec: [...t.children].indexOf(a) + 1, top: r.top, foot: r.bottom, sel: a.getAttribute('aria-selected') === 'true', hit: [r.top + 3, r.top + r.height / 2, r.bottom - 3].every(hit) }); })()"""


@check
async def ledger_keys(b):
    """Trust's nine records by keyboard: wherever Home, End and the arrows take the focus, that record is whole in the
    window, clear of the page's bar, and selected; and the page moves by no more than that takes (the focus used to move
    without the page: at 320 x 568 Home left it 189 px above the window). At 320 x 568, 390 x 844 and 844 x 390, where the
    records stand in a column, and at 1440 x 900, where they are a strip: Tab in from Verify, Home, End, Home, down the nine
    and up again; then, with the page scrolled on by the reader so that the record is half under the bar or gone, one more
    key. With motion on at 320 x 568: Home pressed while the page still glides after the Tab. And while a record is being
    changed the column is folded: 'Show all' puts the focus on a record, by the same rule."""
    bad, said = [], []
    async def held(pg, tag, key, y0=None, want=None):
        r = await pg.evaluate(LEDGER_HELD)
        if not r["rec"]: bad.append(f"{tag} {key}: the focus is on {r['who']!r}, not on a record"); return r
        if want and r["rec"] != want: bad.append(f"{tag} {key}: the focus is on record {r['rec']} ({want} expected)")
        if r["top"] < r["bar"] or r["foot"] > r["H"] or not r["hit"]: bad.append(f"{tag} {key}: record {r['rec']} has the focus at {r['top']:.0f} to {r['foot']:.0f} px, the window is free from {r['bar']:.0f} to {r['H']}")
        if not r["sel"]: bad.append(f"{tag} {key}: record {r['rec']} has the focus and is not the selected one")
        if y0 is not None:                                              # the scroll positions at which the record is whole; the page goes to the nearest, and at most 1rem (its focus ring's room) further
            lo, hi = r["foot"] + r["y"] - r["H"], r["top"] + r["y"] - r["bar"]
            near = min(max(y0, lo), hi)
            if abs(r["y"] - near) > 17: bad.append(f"{tag} {key}: the page moved from {y0:.0f} to {r['y']:.0f}; {near:.0f} shows record {r['rec']} whole")
        return r
    async def walk(w, h, reduced=True):
        tag = f"trust.html@{w}x{h}{'' if reduced else ' with motion'}"
        ctx, pg = await open_page(b, "trust.html#ledger", w, h, touch=w < 1000, reduced=reduced)
        assert await until(pg, "!!document.querySelector('[data-ledger=replay].lt-ready [data-lt-verify]:not([hidden])')", patience(15000)), (tag, "the records did not mount")
        await pg.wait_for_timeout(600)
        vert = await pg.evaluate("document.querySelector('[data-ledger=replay] .lt-track').getAttribute('aria-orientation')") == "vertical"
        if vert != (w <= 900): bad.append(f"{tag}: the records stand {'in a column' if vert else 'in a strip'}")
        on, back = ("ArrowDown", "ArrowUp") if vert else ("ArrowRight", "ArrowLeft")
        await pg.focus("[data-lt-verify]"); await pg.keyboard.press("Tab")
        if not reduced:                                                 # the browser's own glide to the record is under way
            await pg.keyboard.press("Home"); await pg.wait_for_timeout(1500); await held(pg, tag, "Tab, and Home at once", want=1)
            await ctx.close(); return
        r, n = await held(pg, tag, "Tab"), 1
        for key, want in [("Home", 1), ("End", 9), ("Home", 1), *((on, k) for k in range(2, 10)), *((back, k) for k in range(8, 0, -1))]:
            await pg.keyboard.press(key); await pg.wait_for_timeout(60); r = await held(pg, tag, key, r["y"], want); n += 1
        for how, px in (("half under the bar", r["top"] - r["bar"] + (r["foot"] - r["top"]) / 2), ("a window further down", h)):
            await pg.evaluate("(d) => scrollBy({ top: d, behavior: 'instant' })", px); await pg.wait_for_timeout(120)
            y0 = await pg.evaluate("scrollY")
            await pg.keyboard.press(on); await pg.wait_for_timeout(60); r = await held(pg, tag, f"{on}, the record {how}", y0); n += 1
        if vert:
            await pg.locator("[data-ledger=replay] [data-lt-edit]").click(); await pg.wait_for_timeout(500)
            more = pg.locator("[data-ledger=replay] [data-lt-more]")
            if not await more.is_visible(): bad.append(f"{tag}: the column is not folded while a record is changed: 'Show all' was not tried")
            else:
                await more.focus(); await pg.evaluate("(() => { const r = document.activeElement.getBoundingClientRect(), bar = document.querySelector('header.nav').getBoundingClientRect().bottom; scrollBy({ top: r.top - bar - 12, behavior: 'instant' }); })()"); await pg.wait_for_timeout(120)
                await pg.keyboard.press("Enter"); await pg.wait_for_timeout(120); await held(pg, tag, "'Show all'"); n += 1
        said.append(f"{w}x{h} {'column' if vert else 'strip'}: {n} stops")
        await ctx.close()
    for a in ((320, 568), (390, 844), (844, 390), (1440, 900), (320, 568, False)): await gathered(bad, f"trust.html@{a[0]}x{a[1]}", lambda: walk(*a))
    assert not bad, f"ledger_keys: {len(bad)} faults:\n  " + "\n  ".join(bad[:24])
    print(f"ledger_keys: Home, End, the arrows and 'Show all' leave the record they reach whole and clear of the bar, the page moved no further than that ({'; '.join(said)}; with motion, Home during the glide of the Tab before it)")


# ---- the swarm lab and the ledger (SW1, SW2, LG4, LG3)
@check
async def swarm_rate(b):
    """after Halt, once in flight reads 0, 'Settled / s' ([data-sw-rate]) reads 0 within 0.5 s and stays 0 (it is the
    model's own rate, not a trailing window)"""
    errs = []
    ctx, pg = await open_page(b, "index.html", 1440, 900, errs=errs)
    await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
    num = "(s => +((document.querySelector(s) || {}).textContent || 'NaN').replace(/[^\\d.]/g, ''))"
    assert await until(pg, f"{num}('[data-sw-inflight]') > 0 && {num}('[data-sw-recorded]') > 0", 25000, 200), "swarm_rate index.html@1440x900: the lab never ran"
    await pg.evaluate("""(() => { const q = s => (document.querySelector(s) || {}).textContent || ''; const R = window.__rate = { f: [], on: true }; const t0 = performance.now();
      const f = () => { R.f.push([Math.round(performance.now() - t0), q('[data-sw-inflight]').trim(), q('[data-sw-rate]').trim()]); if (R.on) requestAnimationFrame(f); }; requestAnimationFrame(f); })()""")
    await pg.locator("[data-sw-halt]").click()
    drained = await until(pg, "document.querySelector('[data-sw-inflight]').textContent.trim() === '0'", 45000, 200)
    await pg.wait_for_timeout(1200)
    await pg.evaluate("window.__rate.on = false"); fr = (await pg.evaluate("window.__rate"))["f"]
    st = None if drained else await pg.evaluate(LAB_STATE)
    await ctx.close()
    assert drained, f"swarm_rate index.html@1440x900: Halt never drained (in flight {fr[-1][1] if fr else '?'}); " + lab_why(st, errs, fr)
    zero = lambda t: re.sub(r"[^\d.]", "", t or "x") in ("0", "0.0", "0.00")
    i0 = next((i for i, x in enumerate(fr) if x[1] == "0"), None)
    assert i0 is not None, f"swarm_rate index.html@1440x900: no frame recorded in flight 0 ({len(fr)} frames)"
    i1 = next((i for i in range(i0, len(fr)) if zero(fr[i][2])), None)
    late = None if i1 is None else fr[i1][0] - fr[i0][0]
    after = [x for x in fr[i1 or len(fr):] if not zero(x[2])]
    assert i1 is not None and late <= 500 and not after, f"swarm_rate index.html@1440x900: in flight reached 0 at {fr[i0][0]} ms; the rate read {[x[2] for x in fr[i0:i0 + 8]]}... (zero after {late} ms; non-zero afterwards: {after[:3]})"
    print(f"swarm_rate: Settled / s read 0 {late} ms after in flight reached 0, and stayed 0")


BLOCK_WATCH = """(() => { const hit = window.__blk = []; const sel = ['#sw-trace', '[data-sw-callout]', '[data-sw-agent]', '[data-sw-say]'];
  const look = () => sel.forEach(s => document.querySelectorAll(s).forEach(el => { const t = (el.textContent || '').replace(/\\s+/g, ' '), m = /\\bblock\\b/i.exec(t);
    if (m && hit.length < 10) hit.push(s + ': ...' + t.slice(Math.max(0, m.index - 40), m.index + 30)); }));
  new MutationObserver(look).observe(document.querySelector('[data-swarm-live]'), { subtree: true, childList: true, characterData: true }); look(); })()"""


# hc22 (home, HC22 4.4): the act's rest is the lab root's data-sw-act="rest"; the control stays unpressed, "Follow a proposal"
LAB_ACT_REST = "(() => { const f = document.querySelector('[data-sw-follow]'); return !!f && document.querySelector('[data-swarm-live]').dataset.swAct === 'rest' && f.getAttribute('aria-pressed') === 'false' && f.textContent.trim() === 'Follow a proposal'; })()"
SW_LINK = "(() => { const a = document.querySelector('[data-sw-log] a.sw-led-a'); return a ? { href: a.getAttribute('href'), name: a.getAttribute('aria-label'), text: a.textContent.replace(/\\s+/g, ' ').trim() } : null; })()"


@check
async def swarm_trace_to_ledger(b):
    """follow one proposal to Settled on Home (council strictness 0): the trace ends at a ledger the reader can inspect.
    v2x cut, owner's-eye fix (1 Nov): Home has no ledger of its own any more (its agent log left the page), so the
    trace's ledger row becomes a link to Trust's (a.sw-led-a, href trust.html#ledger, named 'The ledger on the Safety
    page'), never a record button; following it lands on Trust with the ledger in view and its nine records. On the
    homepage the trace, its stage tag and its live region never print 'block' or 'no ledger'. (Until then the row became
    a button naming the record, which Home's own ledger selected when it was clicked.) hc13r (home, HOME-2): Home's lab
    follows one proposal the Council passes by itself, once it is well in view, and rests in its follow view: that trace
    ends on the same link without a click. hc22 (home, HC22 4.4): the act leaves the Follow control at rest ("Follow a
    proposal", not pressed); the reader's own follow starts from it at the act's rest; that trace too must end at the
    link, which is followed to Trust."""
    errs = []
    ctx, pg = await open_page(b, "index.html", 1440, 900, init=EVENTS, errs=errs)
    await pg.evaluate(BLOCK_WATCH)
    await pg.evaluate(TEXT_WATCH, r"no ledger")
    await pg.mouse.move(5, 450)
    await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
    assert await until(pg, "+document.querySelector('[data-sw-inflight]').textContent.replace(/\\D/g, '') > 0", 25000, 200), "swarm_trace_to_ledger index.html@1440x900: the lab never ran"
    bad, t0 = [], time.monotonic()
    want = lambda a: bool(a) and a["href"] == "trust.html#ledger" and a["name"] == "The ledger on the Safety page" and a["text"].startswith("Ledger")
    if not await until(pg, LAB_ACT_REST + " && !!document.querySelector('[data-sw-log] a.sw-led-a')", 40000, 250):
        bad.append(f"the lab's own act did not rest on the trace's ledger link within 40 s: link {await pg.evaluate(SW_LINK)}, at rest {await pg.evaluate(LAB_ACT_REST)}")
    else:
        a = await pg.evaluate(SW_LINK)
        if not want(a): bad.append(f"the act's trace ends on a ledger link that reads {a}")
    t_act = time.monotonic() - t0
    # the reader's own follow, from the act's rest
    await pg.evaluate(SET_RANGE, ["[data-sw-strict]", 0])
    await pg.evaluate("document.querySelectorAll('[data-sw-log] a.sw-led-a').forEach(a => a.setAttribute('data-oxa-old', ''))")
    await pg.locator("[data-sw-follow]").click()
    t0 = time.monotonic()
    got = await until(pg, """(() => { if (document.querySelector('[data-sw-log] a.sw-led-a:not([data-oxa-old])')) return 'link';
        return document.querySelector('[data-sw-log] [data-sw-rec]') ? 'button' : ''; })()""", 60000, 250)
    blk, tw = await pg.evaluate("window.__blk || []"), await pg.evaluate("window.__tw || []")
    if blk: bad.append(f"the trace printed 'block': {blk[:3]}")
    if tw: bad.append(f"the trace printed 'no ledger': {tw[:3]}")
    if got != "link":
        log = await pg.evaluate("(document.querySelector('[data-sw-log]') || {}).textContent || ''")
        bad.append(f"the reader's follow: the trace's ledger row is no link to Trust's ledger after {time.monotonic() - t0:.0f} s ({got or 'nothing'}): {log[-120:]!r}")
    else:
        a = await pg.evaluate(SW_LINK)
        if not want(a):
            bad.append(f"the trace's ledger link reads {a}")
        elif not bad:
            await pg.locator("[data-sw-log] a.sw-led-a").click()
            await pg.wait_for_url(re.compile(r"/trust(\.html)?#ledger$"), timeout=15000)
            await pg.wait_for_load_state("load")
            land = await until(pg, """(() => { const s = document.getElementById('ledger'); if (!s) return null; const r = s.getBoundingClientRect();
                return r.top < innerHeight * 0.5 && r.bottom > innerHeight * 0.5 && document.querySelectorAll('[data-ledger=replay] .lt-rec').length === 9 ? [Math.round(r.top), Math.round(r.bottom)] : null; })()""", 8000, 100)
            if not land:
                where = await pg.evaluate("(() => { const s = document.getElementById('ledger'); return [location.href, s ? Math.round(s.getBoundingClientRect().top) : null, document.querySelectorAll('[data-ledger=replay] .lt-rec').length]; })()")
                bad.append(f"after the link Trust's ledger is not in view with its nine records: {where}")
            else: print(f"swarm_trace_to_ledger: the lab's own act rested on the ledger link after {t_act:.1f} s; the reader's follow ('Follow a proposal') links to Trust's ledger after {time.monotonic() - t0:.1f} s; it lands in view (top {land[0]} px) with nine records")
    if bad and not got == "link": bad.append(lab_why(await pg.evaluate(LAB_STATE), errs))
    await ctx.close()
    assert not bad, "swarm_trace_to_ledger index.html@1440x900:\n  " + "\n  ".join(bad)


@check
async def ledger_wheel(b):
    """a vertical wheel over a ledger strip belongs to the page: on Trust at 1440, while Replay writes the excerpt again,
    6 vertical wheel steps of 120 px with the pointer over the strip (3 down, 3 up) scroll the page and never take the
    strip off the record being written: the replay runs to 'Replayed · 9 records' with the strip at its newest record.
    v2x cut, owner's-eye fix (1 Nov): until then this read Home's running stream ([data-ledger=live]: the wheel never
    turned it to 'browsing'), which left the site with Home's agent log."""
    ctx, pg = await open_page(b, "trust.html", 1440, 900)
    await pg.evaluate("document.querySelector('[data-ledger=replay] .lt-view').scrollIntoView({block: 'center', behavior: 'instant'})")
    await until(pg, "(() => { const r = document.querySelector('[data-ledger=replay] [data-lt-replay]'); return !!r && !r.hidden; })()", 8000 if MODE["throttle"] <= 1 else 30000)
    await pg.wait_for_timeout(900)
    await pg.locator("[data-ledger=replay] [data-lt-replay]").click()
    await pg.evaluate("document.querySelector('[data-ledger=replay] .lt-view').scrollIntoView({block: 'center', behavior: 'instant'})")
    await pg.wait_for_timeout(300)
    x, y = await pg.evaluate("(() => { const r = document.querySelector('[data-ledger=replay] .lt-view').getBoundingClientRect(); return [r.left + r.width * 0.5, r.top + r.height / 2]; })()")
    await pg.mouse.move(x, y)
    ys = [await pg.evaluate("scrollY")]
    for k in range(6):
        await pg.mouse.wheel(0, 120 if k < 3 else -120); await pg.wait_for_timeout(180)
        ys.append(await pg.evaluate("scrollY"))
    end = await until(pg, "/^Replayed/.test(document.querySelector('[data-ledger=replay] [data-lt-state]').textContent) ? document.querySelector('[data-ledger=replay] [data-lt-state]').textContent : ''", 20000, 100)
    await pg.wait_for_timeout(1500)  # the strip's last glide
    v = await pg.evaluate("(() => { const v = document.querySelector('[data-ledger=replay] .lt-view'); return { sl: Math.round(v.scrollLeft), max: v.scrollWidth - v.clientWidth, recs: document.querySelectorAll('[data-ledger=replay] .lt-rec').length }; })()")
    await pg.mouse.move(5, 450)
    await ctx.close()
    bad = []
    if max(ys) - ys[0] < 120: bad.append(f"the page did not scroll under a vertical wheel over the strip: scrollY {ys}")
    if not end or "9" not in end or v["recs"] != 9: bad.append(f"the replay did not run to its end: state {end!r}, {v['recs']} records")
    if v["max"] > 2 and v["sl"] < v["max"] - 2: bad.append(f"the strip left the record being written: scrollLeft {v['sl']} of {v['max']}")
    assert not bad, "ledger_wheel trust.html@1440x900:\n  " + "\n  ".join(bad)
    print(f"ledger_wheel: 6 vertical wheel steps over Trust's strip during a replay scrolled the page (scrollY {ys[0]} -> {max(ys)} -> {ys[-1]}); the replay ended '{end}', the strip at {v['sl']} of {v['max']} px")


# ---- the proof chart's entrance: all sessions rise together (PF2); hc13r: Proof's hero chart (#performance), at load
# samples every 50 ms and on every animation frame, from before the arrival until 1.5 s after the chart turns .is-in
PROOF_SAMPLER = """(dur) => { const host = document.querySelector('#performance [data-proof-chart]'); const lanes = [...host.querySelectorAll('.pf-lane')];
  const S = window.__pe = { s: [], done: false }; const t0 = performance.now(); let inAt = null;
  const sample = () => { const now = performance.now(), isIn = host.classList.contains('is-in'); if (isIn && inAt === null) inAt = now;
    S.s.push({ t: Math.round(now - t0), in: isIn, c: lanes.map(l => [...l.querySelectorAll('.pf-c i:not(.is-void), .pf-g i')].filter(i => +getComputedStyle(i).opacity >= 0.5).length) });
    if (inAt === null ? now - t0 > 6000 : now - inAt > dur) S.done = true; };
  const tick = () => { if (S.done) return; sample(); setTimeout(tick, 50); };
  const raf = () => { if (S.done) return; sample(); requestAnimationFrame(raf); };
  tick(); requestAnimationFrame(raf); return lanes.length; }"""


# each counted block tagged with its lane (data-pe), and the moments the chart turns .is-in and drops .is-armed (which
# ends any transition still running: proof.js's ENTRANCE_MS), on the page's clock
PROOF_MARK = """(() => { const host = document.querySelector('#performance [data-proof-chart]'); const R = window.__pem = { inAt: null, cutAt: null }; let k = 0;
  [...host.querySelectorAll('.pf-lane')].forEach((l, i) => l.querySelectorAll('.pf-c i:not(.is-void), .pf-g i').forEach(b => b.setAttribute('data-pe', i + ':' + (k++))));
  new MutationObserver(() => { const c = host.classList, t = performance.now(); if (R.inAt === null && c.contains('is-in')) R.inAt = t; if (R.inAt !== null && R.cutAt === null && !c.contains('is-armed')) R.cutAt = t; })
    .observe(host, { attributes: true, attributeFilter: ['class'] }); })()"""
PROOF_FINAL = "(() => Object.fromEntries([...document.querySelectorAll('[data-pe]')].map(b => [b.dataset.pe, +getComputedStyle(b).opacity])))()"


def lane_nodes(tree):
    """backendNodeId -> its data-pe ('lane:block') for every element of a CDP DOM tree carrying one"""
    out, stack = {}, [tree]
    while stack:
        n = stack.pop()
        a = n.get("attributes") or []
        d = dict(zip(a[::2], a[1::2]))
        if "data-pe" in d: out[n.get("backendNodeId")] = d["data-pe"]
        stack.extend(n.get("children") or [])
    return out


def entrance_timeline(started, lanes, finals, in_at, cut_at):
    """the lit moment (opacity >= .5, the sampler's rule) of every counted block, from its opacity transition's own timing
    (start, delay, duration, easing; a transition still running when .is-armed drops ends then); a block with no
    transition is lit from .is-in, one whose final opacity is under .5 never. Returns (blocks with a transition,
    [(t, counts per lane)] after every step)"""
    tr = {}
    for a in started:
        src = a.get("source") or {}
        if a.get("type") == "CSSTransition" and a.get("name") == "opacity" and src.get("backendNodeId") in lanes and a.get("startTime") is not None:
            tr[src["backendNodeId"]] = a
    lit, nlane = [], max([int(pe.split(":")[0]) for pe in lanes.values()], default=-1) + 1
    for node, pe in lanes.items():
        lane, target = int(pe.split(":")[0]), finals.get(pe, 1.0)
        if target < 0.5: continue
        a = tr.get(node)
        if a is None: at = in_at
        else:
            src = a["source"]; ease = cubic(src.get("easing") or "linear")
            p = next((k / 200 for k in range(201) if target * ease(k / 200) >= 0.5), 1.0)
            at = a["startTime"] + float(src.get("delay") or 0) + float(src.get("duration") or 0) * p
        if cut_at is not None and at is not None and at > cut_at: at = cut_at
        if at is not None: lit.append((at, lane))
    lit.sort()
    counts, steps = [0] * nlane, []
    for k, (t, lane) in enumerate(lit):
        counts[lane] += 1
        if k + 1 == len(lit) or lit[k + 1][0] > t + 0.5: steps.append((t, counts[:]))  # simultaneous lights are one step
    return len(tr), steps


# hc13r: Proof's chart is the hero, in the first screen at load, where its entrance is the page's opening (proof.js). The
# hook runs from the document's start: once proof.js has built the ten lanes (a mutation callback, before the
# IntersectionObserver's first report can set .is-in), it notes whether the chart was already in, tags the blocks
# (PROOF_MARK) and starts the sampler (PROOF_SAMPLER), so the whole entrance is seen from its first frame
PROOF_LOAD_HOOK = """(() => { const W = window; W.__peHook = { built: null, wasIn: null, n: 0 };
  const arm = () => { const host = document.querySelector('#performance [data-proof-chart]'); if (!host || host.querySelectorAll('.pf-lane').length < 10) return false;
    W.__peHook.built = performance.now(); W.__peHook.wasIn = host.classList.contains('is-in');
    """ + PROOF_MARK + """;
    W.__peHook.n = (""" + PROOF_SAMPLER + """)(1500); return true; };
  const mo = new MutationObserver(() => { if (arm()) mo.disconnect(); });
  mo.observe(document, { subtree: true, childList: true }); })();"""


@check
async def proof_entrance(b):
    """the proof chart's entrance at 1440, sampled every 50 ms and on every frame until 1.5 s after the chart turns .is-in:
    the ten lanes' lit block counts never differ by more than one (no staircase, no session below another); the entrance
    played and the chart was not revealed before it. Round 2 (CI): the same invariant is also checked at every instant of
    the entrance rebuilt from each block's opacity transition (CDP Animation domain), so a main thread too busy to sample
    during the 1.1 s entrance (CI's software GL at 4x) neither hides a staircase nor fails a correct chart for want of a
    sample. hc13r (home, HOME-1): the chart left Home §03 (where it was arrived at from above, about 38% in view); it
    draws only on Proof, as the hero, whose entrance plays at load in the first screen: read there from the document's
    start (PROOF_LOAD_HOOK); that Home draws no [data-proof-chart] is asserted in `home`."""
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    pg = await ctx.new_page()
    cdp = await ctx.new_cdp_session(pg)
    started = []
    cdp.on("Animation.animationStarted", lambda e: started.append(e.get("animation") or {}))
    await cdp.send("Animation.enable")
    await ctx.add_init_script(PROOF_LOAD_HOOK)
    await pg.goto(f"{BASE}/evidence.html", wait_until="load")
    hooked = await until(pg, "!!(window.__pe && window.__pe.done)", 12000 if MODE["throttle"] <= 1 else 40000)
    hk = await pg.evaluate("window.__peHook")
    await pg.wait_for_timeout(1600)  # past ENTRANCE_MS: every block final
    lanes = lane_nodes((await cdp.send("DOM.getDocument", {"depth": -1}))["root"])
    s = await pg.evaluate("window.__pe ? window.__pe.s : []")
    mk, finals = await pg.evaluate("window.__pem || { inAt: null, cutAt: null }"), await pg.evaluate(PROOF_FINAL)
    await ctx.close()
    n, pre = hk["n"], hk["wasIn"]
    total = max((sum(x["c"]) for x in s), default=0)
    spread = [(x["t"], max(x["c"]) - min(x["c"]), x["c"]) for x in s if x["c"]]
    worst = max(spread, key=lambda v: v[1]) if spread else None
    ntr, steps = entrance_timeline(started, lanes, finals, mk["inAt"], mk["cutAt"])
    rworst = max(((t, max(c) - min(c), c) for t, c in steps), key=lambda v: v[1], default=None)
    played = any(0 < sum(x["c"]) < total for x in s) or ntr > 0  # seen mid-way, or its transitions ran after .is-in
    ok = hooked and n == 10 and pre is False and played and worst and worst[1] <= 1 and (rworst is None or rworst[1] <= 1)
    rel = lambda t: f"{t - mk['inAt']:.0f} ms after .is-in" if mk["inAt"] is not None else f"{t:.0f} ms"
    assert ok, (f"proof_entrance evidence.html@1440x900 (at load): hook {hk}, sampler done: {hooked}; {n} lanes; revealed before the entrance: {pre}; entrance observed: {played} ({ntr} block transitions); "
                f"worst lane spread {worst[1] if worst else '?'} at {worst[0] if worst else '?'} ms in the samples: {worst[2] if worst else ''}; "
                f"rebuilt from the transitions: worst spread {rworst[1] if rworst else '-'}" + (f" at {rel(rworst[0])}: {rworst[2]}" if rworst else ""))
    print(f"proof_entrance: Proof's hero at load, {len(s)} samples and {len(steps)} steps rebuilt from {ntr} block transitions; lanes never differ by more than {max(worst[1], rworst[1] if rworst else 0)} block")


# ---- the lifecycle lane (LC1, LC2, D2) and the desk (LC2b)
GATES = ["Signal", "Predict", "Decide", "Approve", "Execute", "Settle"]  # the canonical gate vocabulary (_cross)
STEPS = [  # Lifecycles §02 (§03 before the cut): the six gates, by name. v2x cut (1 Nov): the seven step sentences and the
    # eyebrow left the page (one heading and one sentence per section; the stations name the gates). hc3 (platform, HC3
    # item 1): the station "07 Reconcile" went; its marks (the check and the two record blocks) are drawn under 06 Settle,
    # as Platform §03 draws "06 Settle" over "Reconcile and report" (C-072; C-074 on the owner's sign-off list)
    "Signal", "Predict", "Decide", "Approve", "Execute", "Settle",
]
LANE_HOME = """(() => { const q = s => document.querySelectorAll(s); const items = [...q('#lc01 [data-sw-gates] > li')];
  return { flow: q('.flow').length, lane: q('#lc01 [data-lane]').length, gates: items.map(li => li.textContent.replace(/\\s+/g, ' ').trim()) }; })()"""
# 17 Dec 2026 (rooms/lifecycles): the lane is the list in the page's room now (section[data-room] .lr-beats, chapter #lc01)
LANE_STEPS = """(() => { const mark = document.querySelector('#lc01'), room = document.querySelector('[data-room]'), ol = room && room.querySelector('.lr-beats');
  const items = ol ? [...ol.querySelectorAll(':scope > li')] : [], gates = items.filter(li => !li.classList.contains('lr-bound')), bound = items.findIndex(li => li.classList.contains('lr-bound'));
  const txt = el => (el ? el.textContent : '').replace(/\\s+/g, ' ').trim();
  const shown = el => { const s = getComputedStyle(el); return s.display !== 'none' && s.visibility !== 'hidden'; };
  const foot = room && room.querySelector('.lr-foot'), cap = room && room.querySelector('.lr-sc');   // 18 Dec 2026: each still has its own label (.lr-sc); the one line after the seventh (.lr-cap) is gone
  return { wall: document.querySelectorAll('.wall').length, lane: !!ol && !!mark && room.contains(mark),
    steps: gates.map(li => [txt(li.querySelector('.lr-n b')).replace(/^0/, ''), txt(li.querySelector('h3'))]),
    lines: gates.map(li => txt(li.querySelector('.lr-p'))), bound: bound, boundText: bound >= 0 ? [...items[bound].querySelectorAll('.lr-h span')].map(txt) : [],
    stills: items.map(li => { const im = li.querySelector('img.lr-still'); return im ? [im.getAttribute('src'), im.getAttribute('alt'), +im.getAttribute('width') > 0 && +im.getAttribute('height') > 0] : null; }),
    hidden: items.filter(li => !shown(li)).length,
    cap: [foot && shown(foot) ? txt(foot.querySelector('.lr-sch')) : '', cap && shown(cap) ? txt(cap) : ''].join(' ') }; })()"""


@check
async def lifecycle_lane_home(b):
    """home: no .flow; Lifecycle 01 (#lc01) names the six gates 01 Signal ... 06 Settle in order, with and without
    JavaScript. v2x cut, owner's-eye fix (1 Nov): the lane figure (ex Fig. 3.1, [data-lane]) left Home, where the six
    gates were told twice; they are named once, by the swarm lab's gate list ([data-sw-gates]). Lifecycles keeps the lane
    (lifecycle_lane_steps)."""
    bad = []
    for js in (True, False):
        ctx, pg = await open_page(b, "index.html", 1440, 900, js=js, reduced=True)
        m = await pg.evaluate(LANE_HOME)
        ok = len(m["gates"]) == 6 and all(re.match(rf"0{k + 1}\b", t) and GATES[k] in t for k, t in enumerate(m["gates"]))
        if m["flow"] or m["lane"] or not ok: bad.append(f"index.html@1440x900 js={'on' if js else 'off'}: .flow {m['flow']}, lane figures {m['lane']} (none expected), gates {[t[:28] for t in m['gates']]}")
        await ctx.close()
    assert not bad, "lifecycle_lane_home:\n  " + "\n  ".join(bad)
    print("lifecycle_lane_home: no .flow, no second lane; Lifecycle 01's lab names 01 Signal ... 06 Settle, with and without JavaScript")


@check
async def lifecycle_lane_steps(b):
    """Lifecycles #lc01: the lane lists the six gates, 01 Signal ... 06 Settle in order, and the last station still
    shows the reconciliation; no .wall on the page; with and without JavaScript. (v2x cut, 1 Nov: the seven step
    sentences and the eyebrow 'Seven steps · one swarm · vertical execution' left the page by design; the stations
    stay. hc3, platform: '07 Reconcile' went as a station, so the lane agrees with lifecycle_lane_home and C-072.)
    17 Dec 2026 (rooms/lifecycles): the lane is the list in the page's room (.lr-beats), one item per gate, the room's
    camera stopping at each. The same is asked of it: six gates by name and number in order; the boundary's two lines
    between the fourth and the fifth; each gate with its one sentence, and 06 Settle's naming the reconciliation and
    the record (it was: a glyph with a check and two record blocks; the room draws the record itself); each item with
    its still of the room (a real file, decorative: alt=""); no item taken out of the reading order, wherever the
    camera stands; and the picture named a schematic on screen. Round 2: 04 Approve's sentence is the Home's; the
    six-stage map stands at the lifecycle's head, the boundary between its fourth gate and its fifth."""
    bad = []
    for js in (True, False):
        ctx, pg = await open_page(b, "lifecycles.html", 1440, 900, js=js, reduced=True)
        m = await pg.evaluate(LANE_STEPS)
        names = [t for g, t in m["steps"]]
        gs = [g for g, t in m["steps"]]
        tag = f"lifecycles.html@1440x900 js={'on' if js else 'off'}"
        if m["wall"]: bad.append(f"{tag}: {m['wall']} .wall element(s)")
        if not m["lane"] or names != STEPS or gs != [str(k) for k in range(1, 7)]: bad.append(f"{tag}: the lane's stations read {m['steps']} (lane: {m['lane']})")
        if m["bound"] != 4 or m["boundText"] != ["Intelligence decides", "Execution is deterministic"]: bad.append(f"{tag}: the boundary's two lines stand at item {m['bound']} as {m['boundText']} (between the fourth gate and the fifth)")
        if len(m["lines"]) != 6 or any(len(x) < 20 for x in m["lines"]): bad.append(f"{tag}: a gate has no sentence: {m['lines']}")
        elif "broker truth" not in m["lines"][5] or "ledger" not in m["lines"][5]: bad.append(f"{tag}: 06 Settle does not name the reconciliation and the record: {m['lines'][5]!r}")
        if len(m["stills"]) != 7 or any(s is None or s[1] != "" or not s[2] for s in m["stills"]): bad.append(f"{tag}: every item carries one still (alt=\"\", width and height): {m['stills']}")
        else:
            for src, _, _ in m["stills"]:
                for go in range(3):
                    try: r = await pg.request.get(f"{BASE}/{src}"); break
                    except Exception:
                        if go == 2: raise
                        await pg.wait_for_timeout(500)
                if r.status != 200 or "image/" not in r.headers.get("content-type", ""): bad.append(f"{tag}: the still {src} answers {r.status} {r.headers.get('content-type')}")
        # round 2: the Approve gate's sentence is the site's own published one (the Home's), never a line that can be read
        # as approving in breach of policy; and the lifecycle's map stands at its head: six gates and the record on one
        # track, the fifth gate past the boundary's own column, its description naming the boundary
        if len(m["lines"]) == 6 and ("checks each one against your policy" not in m["lines"][3].replace("\u00a0", " ") or "approves it, against" in m["lines"][3].replace("\u00a0", " ")): bad.append(f"{tag}: 04 Approve reads {m['lines'][3]!r} (want the Home's sentence: 'The Execution Council checks each one against your policy.')")
        mp = await pg.evaluate("(() => { const m = document.querySelector('[data-room] .lr-map'); return m ? { items: [...m.querySelectorAll('li')].map(li => li.textContent.replace(/\\s+/g, ' ').trim()), label: m.getAttribute('aria-label') || '', col: getComputedStyle(m.querySelector('li:nth-child(5)')).gridColumnStart, heads: [...m.querySelectorAll('p span')].map(x => x.textContent.trim()), shown: m.getBoundingClientRect().width > 100 } : null; })()")
        want_map = [f"{k + 1:02d}{n}" for k, n in enumerate(STEPS)] + ["Record"]
        if not mp or mp["items"] != want_map or mp["col"] != "6" or "boundary" not in mp["label"] or mp["heads"] != ["Intelligence decides", "Execution is deterministic"] or not mp["shown"]: bad.append(f"{tag}: the lifecycle's map at its head reads {mp} (want {want_map}, the fifth gate past the boundary's column)")
        if m["hidden"]: bad.append(f"{tag}: {m['hidden']} item(s) of the lane are out of the reading order (display none or visibility hidden)")
        if "Schematic" not in m["cap"]: bad.append(f"{tag}: the room's picture is not named a schematic on screen ({m['cap']!r})")
        await ctx.close()
    assert not bad, "lifecycle_lane_steps:\n  " + "\n  ".join(bad)
    print("lifecycle_lane_steps: the six gates by name, 01 Signal ... 06 Settle in order, the boundary between 04 and 05, the reconciliation named under 06, a still per item, no .wall, with and without JavaScript")


@check
async def desk_warm_start(b):
    """the desk opens with history: once [data-gap] is scrolled into view its clock reads 11:00 ET or later and its
    ledger strip (.desk-log) holds a record (polled up to 4 s here; the 1.2 s budget is verify_budget's desk_warm_time)"""
    ctx, pg = await open_page(b, "lifecycles.html", 1440, 900)
    await pg.evaluate("document.querySelector('[data-gap]').scrollIntoView({block: 'center', behavior: 'instant'})")
    t0 = time.monotonic()
    # LC-R2-6a adds a leading '+N earlier records' row (li.dk-more): it is not a record, so it is not counted
    ok = await until(pg, "(() => { const m = (document.querySelector('[data-gap-time]').textContent || '').match(/(\\d\\d):(\\d\\d)/); return !!m && (+m[1] * 60 + +m[2]) >= 660 && document.querySelectorAll('.desk-log li:not(.dk-more)').length >= 1; })()", 4000)
    info = await pg.evaluate("({time: document.querySelector('[data-gap-time]').textContent, log: document.querySelectorAll('.desk-log li:not(.dk-more)').length})")
    await ctx.close()
    assert ok, f"desk_warm_start lifecycles.html@1440x900: {time.monotonic() - t0:.1f} s after the reveal the desk reads {info} (>= 11:00 ET and >= 1 record expected)"
    print(f"desk_warm_start: {info} within {time.monotonic() - t0:.1f} s of the reveal")


# ---- the phone chapter readout is never cut (NV5)
SHEET_TITLES = """() => [...document.querySelectorAll('#site-menu .nav-ch-list a')].filter(a => !a.closest('li').hidden && a.getClientRects().length).map(a => { const t = a.querySelector('.t') || a; return [t.textContent.trim(), t.scrollWidth, t.clientWidth]; })"""
READOUT_PAGES = ["index", "platform", "lifecycles", "evidence", "trust", "company", "research", "research/01-compounding-error", "blog/index", "access"]
READOUT = "async () => { " + FRAMES + """ await frames(3); const lines = [...document.querySelectorAll('.nav-ch-btn .nav-ch-line')];
  const l = lines[0]; if (!l) return null;
  return { txt: l.textContent.replace(/\\s+/g, ' ').trim(), sw: l.scrollWidth, cw: l.clientWidth, cur: (document.querySelector('.nav-ch-list a[aria-current]') || {}).textContent || '' }; }"""


@check
async def nav_readout(b):
    """no chapter name is cut. v2x cut (1 Nov): under 961 px the bar has no readout (the menu toggle opens the sheet, whose
    first items are this page's chapters), so at 390 and 360, on every page with chapters, the open sheet's chapter
    titles each have scrollWidth <= clientWidth (+1 px rounding); and at 1024 (the narrowest desktop bar), for every
    chapter, the readout's line in .nav-ch-btn fits as before (it shows the chapter's number since the cut).
    Never vacuous. Until the owner's-eye fix (1 Nov) a fixed floor said so (>= 60 sheet names, >= 30 readouts); the cut
    and that fix took the pages to 27 chapters, under it. Now each page is held to its own markup: where the page names
    its chapters (main section[data-chapter], two or more), the sheet lays out and measures every one of them at both
    phone widths and the desktop bar reads every one at 1024; and at least six of the pages read have chapters."""
    bad, n, m, have = [], 0, 0, set()
    for w, h in ((390, 844), (360, 780)):
        for name in READOUT_PAGES:
            ctx, pg = await open_page(b, f"{name}.html", w, h, reduced=True)
            await pg.locator(".nav-toggle").click()
            await until(pg, "document.querySelector('#site-menu').matches(':popover-open')", 3000)
            r = await pg.evaluate(SHEET_TITLES); n += len(r)
            marked = await pg.evaluate("document.querySelectorAll('main section[data-chapter]').length")
            if marked >= 2:
                have.add(name)
                if len(r) != marked: bad.append(f"{name}.html@{w}x{h} sheet: {len(r)} chapter names laid out, the page has {marked} chapters")
            bad += [f"{name}.html@{w}x{h} sheet: '{t}' needs {sw} px, has {cw}" for t, sw, cw in r if sw > cw + 1]
            await ctx.close()
    for w, h in ((1024, 768),):
        for name in READOUT_PAGES:
            ctx, pg = await open_page(b, f"{name}.html", w, h, reduced=True)
            hrefs = await pg.evaluate("[...document.querySelectorAll('.nav-ch-list a')].filter(a => !a.closest('li').hidden).map(a => a.getAttribute('href'))")
            marked = await pg.evaluate("document.querySelectorAll('main section[data-chapter]').length")
            read = 0
            for href in hrefs:
                await pg.evaluate("(h) => { const el = document.getElementById(decodeURIComponent(h.slice(1))); if (el) window.scrollTo({top: el.getBoundingClientRect().top + scrollY - 40, behavior: 'instant'}); }", href)
                r = await pg.evaluate(READOUT)
                if r: m += 1; read += 1
                if r and r["sw"] > r["cw"] + 1: bad.append(f"{name}.html@{w}x{h} {href}: '{r['txt']}' needs {r['sw']} px, has {r['cw']}")
            if marked >= 2 and read != marked: bad.append(f"{name}.html@{w}x{h}: the readout was read for {read} of the page's {marked} chapters")
            await ctx.close()
    # never vacuous: every page that names chapters had each one read, and enough pages name them to mean something
    assert len(have) >= 6 and n and m, f"nav_readout: only {sorted(have)} have chapters ({n} sheet names, {m} desktop readouts read)"
    assert not bad, f"nav_readout: {len(bad)} problems:\n  " + "\n  ".join(bad[:20])
    print(f"nav_readout: {n} chapter names in the phones' sheet at 390 and 360 and {m} desktop readouts at 1024 over {len(have)} pages with chapters (every chapter of each), none cut")


PILL_ACTIVE = """() => { const a = document.activeElement, sh = document.querySelector('.nav-sheet');
  return a ? {tag: a.tagName, pill: a.matches('.nav-ch-btn'), inSheet: !!(sh && sh.contains(a)), current: a.getAttribute('aria-current'),
              ring: a.matches(':focus-visible'), text: (a.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 32)} : null; }"""


@check
async def pill_focus(b):
    """v2x r5 (system; r5-a11y moderate), re-expressed for the 1 Nov cut: under 961 px there is one menu control. The
    readout's pill is not drawn (it read as a second menu beside the toggle; the owner's cut took the bar's running head
    away); Enter on the menu toggle opens the sheet with the reader's chapter marked (a[aria-current] is the chapter the
    bar names for where the reader is); Tab enters the sheet on a link with its visible ring (:focus-visible); Escape
    closes the sheet and returns focus to the toggle. Home 390 (touch), Platform 900, Trust 390 (touch), each read with
    the reader 45% down the page.
    hc30r (system; RETHINK-hc30 SYS-6, the director's HC30 item 11: "a visitor who opens the menu wants the site first"):
    the sheet leads with the site. In its own order (the order Tab walks): the six pages, then Request access, then "On
    this page" and the chapters (was: the chapters first, pinned here since the 1 Nov cut); the chapter rows carry no
    hairline at their right but the reader's own (its progress)."""
    said = []
    for path, w, h, touch in (("index.html", 390, 844, True), ("platform.html", 900, 900, False), ("trust.html", 390, 844, True)):
        ctx, pg = await open_page(b, path, w, h, dpr=2 if touch else 1, touch=touch)
        await pg.evaluate("window.scrollTo({top: document.body.scrollHeight * .45, behavior: 'instant'})")
        await expect(pg.locator(".nav-toggle")).to_be_visible()
        await pg.wait_for_timeout(600)
        pill = await pg.evaluate("(() => { const p = document.querySelector('.nav-ch-btn'); return !!p && p.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && p.getBoundingClientRect().width > 0; })()")
        await pg.focus(".nav-toggle"); await pg.keyboard.press("Enter")
        st = await until(pg, """(() => { const sh = document.querySelector('#site-menu'); if (!sh || !sh.matches(':popover-open')) return null;
          const cur = sh.querySelector('.nav-ch-list a[aria-current]'), lab = (document.querySelector('.nav-ch-btn') || { getAttribute: () => '' }).getAttribute('aria-label') || '';
          const t = cur && (cur.querySelector('.t') || cur);
          const order = [...sh.querySelectorAll('a[href], button')].filter(e => e.getClientRects().length).map(e => e.closest('.nav-sheet-links') ? 'page' : e.matches('.btn') ? 'access' : e.closest('.nav-ch-list') ? 'chapter' : e.matches('.nav-ch-top') ? 'top' : 'other');
          const lines = [...sh.querySelectorAll('.nav-ch-list a')].filter(a => getComputedStyle(a.querySelector('.p')).visibility !== 'hidden').map(a => a.getAttribute('aria-current'));
          return { current: t ? t.textContent.trim() : null, label: lab.split(' · ')[0], order, lines }; })()""", 3000)
        await pg.keyboard.press("Tab"); await pg.wait_for_timeout(250)
        a1 = await pg.evaluate(PILL_ACTIVE)
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(500)
        a2 = await pg.evaluate("(() => ({ toggle: document.activeElement === document.querySelector('.nav-toggle'), open: document.querySelector('#site-menu').matches(':popover-open') }))()")
        await ctx.close()
        where = f"{path}@{w}"
        assert not pill, f"pill_focus {where}: the readout's pill is drawn beside the menu toggle under 961 px (two menus)"
        assert st and st["current"] and st["current"] in st["label"], f"pill_focus {where}: Enter on the toggle: the sheet {st} (want it open, the reader's chapter marked as the bar names it)"
        ch = len([k for k in st["order"] if k == "chapter"])
        assert st["order"] == ["page"] * 6 + ["access"] + ["chapter"] * ch + ["top"] and ch >= 2, f"pill_focus {where}: the sheet's order is {st['order']} (the six pages, Request access, then this page's chapters and Back to top)"
        assert st["lines"] == ["true"], f"pill_focus {where}: {len(st['lines'])} chapter rows draw their hairline ({st['lines']}); only the reader's chapter keeps its own"
        assert a1 and a1["inSheet"] and a1["tag"] == "A" and a1["ring"], f"pill_focus {where}: Tab after opening the sheet left focus on {a1} (want a link inside the sheet, with its visible ring)"
        assert a2["toggle"] and not a2["open"], f"pill_focus {where}: Escape in the sheet left {a2} (want the sheet closed and focus on the toggle)"
        said.append(f"{where}: no pill; Enter on the toggle -> sheet (six pages, Request access, {ch} chapters), '{st['current']}' marked current; Tab -> '{a1['text']}' (ring); Escape -> the toggle")
    print("pill_focus: " + "; ".join(said))


@check
async def tables_phone(b):
    """at 390, 360 and 320, every .table-scroll on /platform.html and /evidence.html has scrollWidth <= clientWidth + 1.
    v2x cut (1 Nov): Proof's only table is the session record for readers without JavaScript (<noscript>; with it the
    chart carries each session), so Proof is read with JavaScript off, where that table is drawn."""
    bad = []
    for w, h in ((390, 844), (360, 780), (320, 640)):
        for name in ("platform", "evidence"):
            ctx, pg = await open_page(b, f"{name}.html", w, h, reduced=True, js=name != "evidence")
            m = await pg.evaluate("[...document.querySelectorAll('.table-scroll')].map(t => [t.scrollWidth, t.clientWidth])")
            over = [x for x in m if x[0] > x[1] + 1]
            if not m or over: bad.append(f"{name}.html@{w}x{h}: .table-scroll [scrollWidth, clientWidth] {m}")
            await ctx.close()
    assert not bad, "tables_phone:\n  " + "\n  ".join(bad)
    print("tables_phone: every Platform table (with JavaScript) and Proof's no-JS record fit at 390, 360 and 320")


# ---- type craft: no synthesized bold (PG2)
FAUX = """(() => { const bad = []; for (const el of document.querySelectorAll('body *')) {
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const cs = getComputedStyle(el); if (!/^\\s*["']?(Newsreader|Instrument Serif)/i.test(cs.fontFamily) || +cs.fontWeight <= 400) continue;
    if (bad.length < 6) bad.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' ' + cs.fontWeight + ' ' + JSON.stringify(el.textContent.trim().slice(0, 30)));
    else bad.push(1); }
  return { serif: bad, footer: [...document.querySelectorAll('.footer h2')].map(h => +getComputedStyle(h).fontWeight) }; })()"""


@check
async def faux_bold(b):
    """at 1440 on the eight pages (home, Platform, Lifecycles, Proof, Trust, Research, Company, Access): no element whose
    computed font-family starts with Newsreader or Instrument Serif (the serif faces, both 400 only) has a computed font-weight above 400, and the footer h2 is <= 500"""
    bad = []
    for name in ("index", "platform", "lifecycles", "evidence", "trust", "research", "company", "access"):
        ctx, pg = await open_page(b, f"{name}.html", 1440, 900, reduced=True)
        m = await pg.evaluate(FAUX)
        if m["serif"]: bad.append(f"{name}.html@1440: {len(m['serif'])} serif element(s) above 400, e.g. {[x for x in m['serif'] if x != 1][:3]}")
        if any(x > 500 for x in m["footer"]): bad.append(f"{name}.html@1440: footer h2 weights {m['footer']}")
        await ctx.close()
    assert not bad, "faux_bold:\n  " + "\n  ".join(bad)
    print("faux_bold: no synthesized serif bold on the eight pages; footer h2 <= 500")


# ---- Platform: the full spec without interaction (AR1); the swarm lab in §03 (SW3)
SPEC = """async () => { const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
  const doc = new DOMParser().parseFromString(await (await fetch(location.pathname, {cache: 'no-store'})).text(), 'text/html');
  // each layer of the markup: its name (the h3 without its verb) and its job line (v2x cut: data-job, the readout's text)
  return { layers: [...doc.querySelectorAll('#architecture .layers .layer')].map(l => { const h = l.querySelector('h3').cloneNode(true), v = h.querySelector('small'); if (v) v.remove();
    return [norm(h.textContent), norm(l.getAttribute('data-job'))]; }) }; }"""
SPEC_TAGS = """() => { const ir = document.querySelector('#architecture .arch').getBoundingClientRect();
  // the layer buttons a reader can hit (v2x cut: no spec mode, so the list's own buttons; the r4 tags were spec-only)
  const r = [...document.querySelectorAll('#architecture .arch-layer')].filter(x => x.checkVisibility()).map(x => x.getBoundingClientRect());
  let overlap = 0; for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) { const a = r[i], c = r[j];
    if (a.left < c.right - .5 && c.left < a.right - .5 && a.top < c.bottom - .5 && c.top < a.bottom - .5) overlap++; }
  return { n: r.length, minH: r.length ? Math.min(...r.map(q => q.height)) : 0, overlap, outside: r.filter(q => q.left < ir.left - .5 || q.right > ir.right + .5).length,
           sizes: r.map(q => [Math.round(q.width), Math.round(q.height)]) }; }"""


@check
async def platform_spec(b):
    """Platform's explorer. v2x cut (1 Nov): the spec sheet under it (eight paragraphs, chip lists, In/Out pairs) left the
    page; each layer keeps its name, verb and one job line (data-job), which the readout shows, as on Home. At 1440 the
    markup lists the eight layers, each with its job, and pointing at each layer shows its name and that job in the
    readout; at 900 Tab from Pause reaches layer 01, ArrowDown 02, Enter opens its panel (aria-expanded, the panel shown)
    and Escape closes it with focus kept; on short windows (844x390, 320x256) the eight layer buttons stay targets: each
    at least 24 px tall, none overlapping another, none outside the instrument (WCAG 2.5.8, r4). hc5 (integrate): the
    keys Home's check held until Home §02 drew Platform's plate (HC5 item 1), here at 1440: the boundary after 04;
    ArrowDown x3 lands on 04 (lit), Enter opens its panel in the readout card, Escape closes it with focus kept, End /
    Home; pointing at a layer sets the instrument's has-hot. hc6 (integrate, platform's request; HC6 item 5): the readout
    is gone and a layer's job opens under its own row at every width, as on phones: at 1440 opening each layer shows its
    panel (#arch0-pN, the next sibling of the Nth h3.arch-h in the list, aria-expanded true) whose text is the markup's
    job line, under a row naming the markup's layer; pressing the open layer again closes it; the boundary (its line and
    hairline) stands after 04 with its hairline level with the drawing's plane (within 2 px); pointing at each layer sets
    has-hot and never changes the instrument's height; Enter opens 04's panel in the list.
    17 Dec 2026 (rooms/arch): where the room runs (a real renderer), the explorer's own drawing and its Pause are not
    shown (the room is the drawing and has its own Pause motion). Two readings follow the page there: the boundary's
    hairline is held level with the drawing's plane only where that drawing is shown, and at 900 the Tab that reaches
    layer 01 starts from the first screen's link instead of the explorer's Pause. Everything else is as before, on both.
    hc26r (integrate, standing in for tests; platform's request, PLAT-1): at 1440 x 900 the explorer is the end of a pinned
    scene, so the check reaches it as a visitor does, by the address (#architecture lands on the travel's end, the
    explorer whole), and points and clicks with the mouse at each layer's centre (Playwright's own scroll-into-view would
    move the page back into the scene, where the rows are still arriving); everything after that is as before"""
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    m = await pg.evaluate(SPEC)
    await pg.evaluate("location.hash = '#architecture'"); await pg.wait_for_timeout(1500)
    assert await until(pg, "!!document.querySelector('#architecture .arch.is-wide.is-ready')", 10000), "platform explorer not ready at 1440"
    await pg.wait_for_timeout(600)
    arch_h = "Math.round(document.querySelector('#architecture .arch').getBoundingClientRect().height)"
    mid = lambda sel: pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }", sel)
    h0 = await pg.evaluate(arch_h)
    hov = []
    for k in range(1, 9):
        x, y = await mid(f"#arch0-b{k}"); await pg.mouse.move(x, y); await pg.wait_for_timeout(150)
        hov.append(await pg.evaluate(f"[document.querySelector('#architecture .arch').classList.contains('has-hot'), {arch_h}]"))
    await pg.mouse.move(5, 450)
    assert all(hh and abs(hgt - h0) <= 1 for hh, hgt in hov), f"platform_spec platform.html@1440x900: pointing at each layer gives [has-hot, height] {hov} (want has-hot, height {h0} throughout)"
    shown = []
    for k, (name, job) in enumerate(m["layers"]):
        # (beside the room the floor the camera stands at is open already: layer 01 at the index's own address, 22 Dec)
        if await pg.get_attribute(f"#arch0-b{k + 1}", "aria-expanded") != "true":
            x, y = await mid(f"#arch0-b{k + 1}"); await pg.mouse.click(x, y)
        got = await until(pg, f"""(() => {{ const norm = s => (s || '').replace(/\\s+/g, ' ').trim(), p = document.querySelector('#arch0-p{k + 1}'), h = document.querySelectorAll('#architecture h3.arch-h')[{k}];
          return p && h && !p.hidden && p.getClientRects().length > 0 && p.previousElementSibling === h && !!p.closest('.arch-list')
            && document.querySelector('#arch0-b{k + 1}').getAttribute('aria-expanded') === 'true' && norm(p.textContent) === {json.dumps(job)} ? norm(h.querySelector('.nm').textContent) : ''; }})()""", 3000)
        shown.append(got)
    x, y = await mid("#arch0-b8"); await pg.mouse.click(x, y)
    await expect(pg.locator("#arch0-b8")).to_have_attribute("aria-expanded", "false")
    await expect(pg.locator("#arch0-p8")).to_be_hidden()
    await pg.mouse.move(5, 450); await pg.wait_for_timeout(700)
    bd = await pg.evaluate("""(() => { const list = document.querySelector('#architecture .arch-list'), r = document.querySelector('#architecture .arch-bound .ab-rule'), ps = [...document.querySelectorAll('#architecture .arch-svg .ab polygon')];
      const rr = r && r.getBoundingClientRect(), pr = ps.length ? ps[ps.length - 1].getBoundingClientRect() : null, l = document.querySelector('#architecture .arch-bound .ab-line');
      return { bound: [...list.children].filter(e => !e.classList.contains('arch-panel')).findIndex(e => e.classList.contains('arch-bound')), line: l ? l.textContent.replace(/\\s+/g, ' ').trim() : '',
               fig: !!ps.length && ps[ps.length - 1].getClientRects().length > 0,
               off: rr && pr ? Math.round((rr.top + rr.height / 2 - (pr.top + pr.height / 2)) * 10) / 10 : null }; })()""")
    # 17 Dec 2026 (rooms/arch): where the room runs, the explorer's own drawing is not shown (the room is the drawing), so
    # there is no plane for the hairline to be level with; the boundary still stands after 04 with its line
    assert bd["bound"] == 4 and bd["line"].startswith("The boundary") and (not bd["fig"] or (bd["off"] is not None and abs(bd["off"]) <= 2)), f"platform_spec platform.html@1440x900: the boundary {bd} (want after 4 layers, its line, its hairline within 2 px of the plane where the explorer's drawing is shown)"
    await pg.locator("#arch0-b1").focus()
    for _ in range(3): await pg.keyboard.press("ArrowDown")
    assert await pg.evaluate("document.activeElement.id") == "arch0-b4"
    await expect(pg.locator("#arch0-b4")).to_have_class(re.compile(r"\bis-hot\b"))
    await pg.keyboard.press("Enter")
    await expect(pg.locator("#arch0-b4")).to_have_attribute("aria-expanded", "true")
    await expect(pg.locator("#architecture .arch-list #arch0-p4")).to_be_visible()
    await pg.keyboard.press("Escape")
    await expect(pg.locator("#arch0-b4")).to_have_attribute("aria-expanded", "false")
    assert await pg.evaluate("document.activeElement.id") == "arch0-b4"
    await pg.keyboard.press("End"); assert await pg.evaluate("document.activeElement.id") == "arch0-b8"
    await pg.keyboard.press("Home"); assert await pg.evaluate("document.activeElement.id") == "arch0-b1"
    x, y = await mid("#arch0-b5"); await pg.mouse.move(x, y)
    await expect(pg.locator("#architecture .arch")).to_have_class(re.compile(r"\bhas-hot\b"))
    await pg.mouse.move(5, 450)
    await ctx.close()
    assert len(m["layers"]) == 8 and all(j for _, j in m["layers"]) and shown == [n for n, _ in m["layers"]], f"platform_spec platform.html@1440x900: layers {[(n, j[:24]) for n, j in m['layers']]}; opening each layer showed its job under the row named {shown} (want each layer's name with its job line)"
    ctx, pg = await open_page(b, "platform.html", 900, 900)
    await until(pg, ROOM_SETTLED, 15000)
    if await pg.evaluate("(() => { const m = document.querySelector('#architecture .arch-motion'); return !!m && m.getClientRects().length > 0; })()"):
        await pg.evaluate("document.querySelector('#architecture .arch-motion').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(1500)
        await pg.focus("#architecture .arch-motion")
    else:
        # 17 Dec 2026 (rooms/arch): where the room runs the explorer's own Pause is not shown (the room has its own, in the
        # stage's foot); the control before layer 01 in the Tab order is then the first screen's link
        await pg.wait_for_timeout(900); await pg.focus("[data-room-arch] .ra-first a[href='#architecture']")
    # (beside the room, 22 Dec: Tab into the index takes the camera to layer 01's floor, so its row is open)
    first = "true" if await pg.evaluate("document.querySelector('[data-room-arch]').matches('.is-live.is-on')") else "false"
    keys = []
    for k in ("Tab", "ArrowDown", "Enter", "Escape"):
        await pg.keyboard.press(k); await pg.wait_for_timeout(1500 if k == "Tab" and first == "true" else 500 if k == "Enter" else 250)
        keys.append(await pg.evaluate("[document.activeElement.id, document.activeElement.getAttribute('aria-expanded'), !!document.querySelector('#arch0-p2') && !document.querySelector('#arch0-p2').hidden]"))
    seen = await pg.evaluate("(() => { const r = document.activeElement.getBoundingClientRect(); let o = 1; for (let e = document.activeElement; e; e = e.parentElement) o *= +getComputedStyle(e).opacity; return o > .9 && r.top >= 0 && r.bottom <= innerHeight; })()")
    await ctx.close()
    assert seen, "platform_spec platform.html@900x900: after Escape the focus is on a row that is not on screen"
    assert keys == [["arch0-b1", first, False], ["arch0-b2", "false", False], ["arch0-b2", "true", True], ["arch0-b2", "false", False]], f"platform_spec platform.html@900x900: Tab, ArrowDown, Enter, Escape from Pause give [focus, aria-expanded, panel 02 shown] {keys}"
    sizes = []
    for w, h, touch in ((844, 390, True), (320, 256, False)):
        ctx, pg = await open_page(b, "platform.html", w, h, dpr=2 if touch else 1, touch=touch)
        await pg.evaluate("document.querySelector('#architecture .arch').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(1500)
        t = await pg.evaluate(SPEC_TAGS)
        await ctx.close()
        sizes.append(f"{w}x{h}: {t['n']} layer buttons, least {t['minH']:.1f} px tall, {t['overlap']} overlaps, {t['outside']} outside")
        assert t["n"] == 8 and t["minH"] >= 23.5 and not t["overlap"] and not t["outside"], f"platform_spec platform.html@{w}x{h}: {sizes[-1]} (want 8, >= 24 px, 0, 0); sizes {t['sizes']}"
    print(f"platform_spec: 8 layers in the markup with their jobs; opening each shows its job under its own named row, pressing it again closes it; at 1440 pointing sets has-hot at a steady height, the boundary after 04 ({f"hairline {bd['off']} px from the plane" if bd['fig'] else "the room is the drawing: no plane of the explorer's own"}), ArrowDown/Enter/Escape/End/Home; at 900 Tab/ArrowDown/Enter/Escape open and close layer 02's panel; "
          + "; ".join(sizes))


@check
async def platform_lab(b):
    """Platform §03 holds a running swarm lab (.sw-on, agents in flight and settling once in view) and an 'Illustrative'
    marking that is visible, >= 10 px and inside the viewport"""
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    has = await pg.evaluate("!!document.querySelector('#swarm [data-swarm-live].sw-on')")
    bad = []
    if not has: bad.append("no #swarm [data-swarm-live].sw-on")
    else:
        await pg.evaluate("document.querySelector('#swarm [data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
        num = "(s => +((document.querySelector('#swarm ' + s) || {}).textContent || 'NaN').replace(/[^\\d.]/g, ''))"
        if not await until(pg, f"{num}('[data-sw-inflight]') > 0 && {num}('[data-sw-recorded]') > 0", 25000, 200): bad.append("the lab has nothing in flight and nothing settled 25 s after it came into view")
        a = await pg.evaluate(f"{num}('[data-sw-recorded]')")
        if not await until(pg, f"{num}('[data-sw-recorded]') > {a or 0}", 12000, 200): bad.append(f"the lab's Settled counter did not move in 12 s ({a})")
    il = await pg.evaluate("""(() => { const out = []; document.querySelectorAll('#swarm *').forEach(e => {
        if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.includes('Illustrative'))) return;
        e.scrollIntoView({block: 'center', behavior: 'instant'}); const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
        out.push({ t: e.textContent.trim().slice(0, 40), ok: r.width > 0 && cs.visibility !== 'hidden' && parseFloat(cs.fontSize) >= 10 && r.left >= 0 && r.right <= innerWidth, fs: cs.fontSize }); });
      return out; })()""")
    if not any(x["ok"] for x in il): bad.append(f"no readable 'Illustrative' in §03: {il[:3]}")
    await ctx.close()
    assert not bad, "platform_lab platform.html@1440x900:\n  " + "\n  ".join(bad)
    print(f"platform_lab: a running lab in Platform §03, marked {il[0]['t']!r}")


LAB_BOXES = """(() => { const l = document.querySelector('[data-swarm-live]'), h = e => e ? +e.getBoundingClientRect().height.toFixed(1) : null;
  return { on: l.classList.contains('sw-on'), lab: h(l), head: h(l.querySelector('.sw-head')), stage: h(l.querySelector('.sw-stage')),
    bar: h(l.querySelector('.swarm-bar')), btns: h(l.querySelector('.sw-btns')) }; })()"""


@check
async def lab_hold(b):
    """integrate hc1: the swarm lab's start moves nothing. With swarm.js blocked, the lab (Home §03, Platform §02) holds
    the boxes the running lab draws: the lab, its head, stage, bar and controls within 1 px at 1440 and on a 390 phone.
    hc1 moved Pause motion into the head; its place before the start moved with it (swarm.css), so a hold left in the
    controls, or none in the head where the phone's glyph shares the name's line, fails here."""
    bad, seen = [], []
    limit = int(15000 * max(1.0, MODE["throttle"]))
    for path, frag in (("index.html", "lc01"), ("platform.html", "swarm")):
        for w, h, touch in ((1440, 900, False), (390, 844, True)):
            got = []
            for block in (True, False):
                ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch, device_scale_factor=2 if touch else 1)
                pg = await ctx.new_page()
                if block: await pg.route("**/js/swarm.js*", lambda r: r.abort())  # path-agnostic: the deploy copy is versioned
                await pg.goto(f"{BASE}/{path}#{frag}", wait_until="load")
                await pg.evaluate("document.fonts.ready.then(() => 1)")
                if block: await pg.wait_for_timeout(int(2500 * max(1.0, MODE["throttle"])))
                elif not await until(pg, "!!document.querySelector('[data-swarm-live].sw-on')", limit, 200):
                    bad.append(f"{path}@{w}: the lab did not start within {limit} ms")
                else: await pg.wait_for_timeout(1000)
                got.append(await pg.evaluate(LAB_BOXES)); await ctx.close()
            st, lv = got
            if st["on"]: bad.append(f"{path}@{w}: the lab ran with swarm.js blocked")
            diff = {k: (st[k], lv[k]) for k in ("lab", "head", "stage", "bar", "btns") if st[k] is None or lv[k] is None or abs(st[k] - lv[k]) > 1}
            if diff: bad.append(f"{path}@{w}: static -> live boxes differ {diff}")
            seen.append(f"{path[:-5]}@{w} {lv['lab']}")
    assert not bad, "lab_hold:\n  " + "\n  ".join(bad)
    print(f"lab_hold: the lab's static boxes equal its live ones ({', '.join(seen)} px)")


# hc13r (home, HOME-2): every start of the lab's own act, from the document's start. hc22 (home, HC22 4.4): the act is the
# lab root's data-sw-act turning "on" (it was the follow button's pressed state); `ctl` counts every change of the Follow
# control (its pressed state, its text) while data-sw-act is set: the act must leave the control alone
ACT_WATCH = r"""(() => { const W = window, R = W.__act = { pressed: 0, t: [], ctl: 0 }; const go = () => { const r = document.querySelector('[data-swarm-live]'), f = document.querySelector('[data-sw-follow]'); if (!r || !f) return false;
    new MutationObserver(() => { if (r.dataset.swAct === 'on') { R.pressed++; R.t.push(Math.round(performance.now())); } }).observe(r, { attributes: true, attributeFilter: ['data-sw-act'] });
    new MutationObserver(() => { if (r.dataset.swAct) R.ctl++; }).observe(f, { attributes: true, attributeFilter: ['aria-pressed'], childList: true, characterData: true, subtree: true }); return true; };
  if (!go()) document.addEventListener('DOMContentLoaded', go, { once: true }); })();"""
LAB_SEEN = r"""(() => { const r = document.querySelector('[data-swarm-live]').getBoundingClientRect(); const v = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
  return Math.round(v / Math.max(1, Math.min(r.height, innerHeight)) * 1000) / 1000; })()"""
LAB_SIZE = "(() => [Math.round(document.querySelector('[data-swarm-live]').getBoundingClientRect().height * 10) / 10, document.documentElement.scrollHeight])()"


@check
async def lab_act(b):
    """hc13r (home, HOME-2, on system's SYS-3 OXA.actOnce; home's optional request 9): Home's lab acts by itself only as the
    rule allows. At 1440: once it is well in view it follows one proposal, quietly (its live region stays empty), across
    the six gates, and rests in its follow view; hc22 (HC22 4.4): through the act and at its rest the Follow control never
    changes (not pressed, "Follow a proposal"); it never acts again (no second follow at rest, nor
    after the lab leaves the screen and comes back). Under reduced motion it never acts (6 s in view). After a mouse press
    on one of its controls before it is 60% in view, it never acts. On a stacked lab (390 phone, 1024) the act leaves the
    lab's height and the page's unchanged (no layout shift without input)."""
    bad, notes = [], []
    lim = lambda ms: int(ms * max(1.0, MODE["throttle"]))
    center = "document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})"
    # 1. the act, once, quiet, to its rest
    ctx, pg = await open_page(b, "index.html", 1440, 900, init=ACT_WATCH)
    await pg.mouse.move(5, 450)
    await pg.evaluate(center)
    if not await until(pg, "document.querySelector('[data-swarm-live]').dataset.swAct === 'on'", lim(6000), 100):
        bad.append("1440: the lab did not follow a proposal by itself within 6 s in view")
    else:
        if await pg.evaluate("document.querySelector('[data-sw-say]').textContent !== ''"): bad.append("1440: the act announced itself")
        if not await until(pg, LAB_ACT_REST + " && document.querySelectorAll('[data-sw-gates] li.is-hit').length === 6", lim(20000), 200):
            bad.append(f"1440: the act did not rest in its follow view across six gates: {await pg.evaluate(TRACE_STATE)!r}")
        say = await pg.evaluate("document.querySelector('[data-sw-say]').textContent")
        if say: bad.append(f"1440: the act announced {say!r}")
        if await pg.evaluate("window.__act.ctl"): bad.append("1440: the Follow control changed without input during the act")
        await pg.wait_for_timeout(4000)
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(1200)
        await pg.evaluate(center); await pg.wait_for_timeout(lim(4000))
        n = await pg.evaluate("window.__act.pressed")
        if n != 1: bad.append(f"1440: the follow was pressed {n} times without input (one act expected, also after leaving and coming back)")
        notes.append(f"1440 acted once ({n})")
    await ctx.close()
    # 2. never under reduced motion
    ctx, pg = await open_page(b, "index.html", 1440, 900, init=ACT_WATCH, reduced=True)
    await pg.mouse.move(5, 450)
    await pg.evaluate(center); await pg.wait_for_timeout(lim(6000))
    n = await pg.evaluate("window.__act.pressed")
    if n: bad.append(f"reduced motion: the lab followed by itself ({n})")
    await ctx.close()
    # 3. never after a press on one of its controls before it is well in view (open_page has waited for site.js and
    # the lab's script; the loading curtain that once took the press left the site on 15 Dec 2026)
    ctx, pg = await open_page(b, "index.html", 1440, 900, init=ACT_WATCH)
    await pg.evaluate("(() => { const r = document.querySelector('[data-swarm-live]'); window.__pd = []; r.addEventListener('pointerdown', e => window.__pd.push(e.pointerType + ' ' + e.target.tagName), true); })()")
    await pg.evaluate("(() => { const r = document.querySelector('[data-swarm-live]').getBoundingClientRect(); window.scrollTo({top: r.bottom + scrollY - innerHeight * 0.32, behavior: 'instant'}); })()")
    await pg.wait_for_timeout(300)
    seen = await pg.evaluate(LAB_SEEN)
    box = await pg.locator("[data-sw-strict]").bounding_box()
    if seen >= 0.6 or not box or box["y"] < 0 or box["y"] + box["height"] > 900:
        bad.append(f"press: could not reach the Council slider with the lab under 60% in view (seen {seen}, slider {box})")
    else:
        await pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        await pg.mouse.down(); await pg.mouse.up()
        await pg.mouse.move(5, 450)
        pd = await pg.evaluate("window.__pd")
        if not any(x.startswith("mouse") for x in pd): bad.append(f"press: the mouse press did not reach the lab ({pd})")
        await pg.evaluate(center); await pg.wait_for_timeout(lim(5000))
        n = await pg.evaluate("window.__act.pressed")
        if n: bad.append(f"press: after a mouse press on the Council slider (lab {seen:.0%} in view) the lab followed by itself ({n})")
        notes.append(f"pressed at {seen:.0%} in view")
    await ctx.close()
    # 4. stacked labs: the act moves nothing
    for w, h, touch in ((390, 844, True), (1024, 768, False)):
        ctx, pg = await open_page(b, "index.html", w, h, touch=touch, init=ACT_WATCH)
        await pg.evaluate(center); await pg.wait_for_timeout(200)
        # The engine names the lab stacked in its first resize(), once it has started. Under CI's software GL that can be
        # later than 200 ms (run 42785737245 read 1024 too early), so wait for it, then measure.
        stacked = await until(pg, "document.querySelector('[data-swarm-live]').classList.contains('is-stacked')", lim(6000), 100)
        before = await pg.evaluate(LAB_SIZE)
        if not await until(pg, "document.querySelector('[data-swarm-live]').dataset.swAct === 'on'", lim(6000), 100):
            bad.append(f"{w}: the lab did not follow a proposal by itself within 6 s in view")
        else:
            during = await pg.evaluate(LAB_SIZE)
            await until(pg, LAB_ACT_REST, lim(20000), 200)
            after = await pg.evaluate(LAB_SIZE)
            trace = await pg.evaluate("(() => { const t = document.querySelector('#sw-trace, [data-sw-callout]'); return t ? t.hidden : null; })()")
            if not stacked: bad.append(f"{w}: the lab is not stacked")
            if any(abs(x[0] - before[0]) > 0.5 or x[1] != before[1] for x in (during, after)):
                bad.append(f"{w}: the act moved the page: lab height / page height {before} -> {during} (acting) -> {after} (rest)")
            if trace is False: bad.append(f"{w}: the act opened the trace on a stacked lab")
            notes.append(f"{w} held {before[0]} px")
        await ctx.close()
    assert not bad, "lab_act:\n  " + "\n  ".join(bad)
    print(f"lab_act: Home's lab acts once, quietly, to its rest at 1440; never under reduced motion; never after a press on a control before it is in view; the act moves nothing on a stacked lab ({'; '.join(notes)})")

# ================================================================ round 2 (v2) guards: the director's test list of 28 Oct
# ---- the swarm lab: the trace says where its record went (SW-R2-1); gate labels never collide (SW-R2-2)
TEXT_WATCH = r"""(pat) => { const hit = window.__tw = window.__tw || []; const re = new RegExp(pat, 'i');
  const sel = ['#sw-trace', '[data-sw-callout]', '[data-sw-agent]', '[data-sw-say]'];
  const look = () => sel.forEach(s => document.querySelectorAll(s).forEach(el => { const t = (el.textContent || '').replace(/\s+/g, ' '), m = re.exec(t);
    if (m && hit.length < 12) hit.push(s + ': ...' + t.slice(Math.max(0, m.index - 40), m.index + 40)); }));
  new MutationObserver(look).observe(document.querySelector('[data-swarm-live]'), { subtree: true, childList: true, characterData: true }); look(); }"""
SET_RANGE = "([s, v]) => { const i = document.querySelector(s); i.value = String(v); i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); }"
TRACE_STATE = "(() => ((document.querySelector('[data-sw-trace-state]') || {}).textContent || '').trim())()"


async def follow_once(pg, want=None, tries=1, limit=45000):
    """press Follow and wait for the followed proposal's outcome ('Settled' / 'Rejected ...'), then 5 s for its record
    step; with want='rejected' / 'settled', follow again (up to tries) until that outcome. Returns the outcomes seen."""
    seen = []
    for _ in range(tries):
        await pg.locator("[data-swarm-live] [data-sw-follow]").click()
        out = await until(pg, f"(() => {{ const s = {TRACE_STATE}; return /^(settled|rejected)/i.test(s) ? s : ''; }})()", limit, 250)
        seen.append(out or "no outcome")
        await pg.wait_for_timeout(5000)  # the outcome's announcement and the trace's ledger step
        if not want or (out and out.lower().startswith(want)): break
        if await pg.evaluate("(document.querySelector('[data-sw-follow]') || {}).getAttribute && document.querySelector('[data-sw-follow]').getAttribute('aria-pressed') === 'true'"):
            await pg.locator("[data-swarm-live] [data-sw-follow]").click()  # stop before following the next one
    return seen


@check
async def platform_trace(b):
    """a followed proposal never says the page has no ledger while the lab draws one: on Platform (no inspectable
    ledger) the trace, its stage tag and its live region never print 'no ledger', for a settled proposal at 1440 and 390
    and a rejected one at 1440 (SW-R2-1); on home at 390 the trace still never prints 'block' (SW2)"""
    bad = []
    for path, (w, h), touch, wants in (("platform.html", (1440, 900), False, ("settled", "rejected")), ("platform.html", (390, 844), True, ("settled",)),
                                         ("index.html", (390, 844), True, ("settled",))):
        tag = f"{path}@{w}x{h}"
        ctx, pg = await open_page(b, path, w, h, touch=touch)
        await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
        if not await until(pg, "+((document.querySelector('[data-sw-inflight]') || {}).textContent || '0').replace(/\\D/g, '') > 0", 25000, 200):
            bad.append(f"{tag}: the lab never ran"); await ctx.close(); continue
        await pg.evaluate(TEXT_WATCH, r"no ledger|\bblock\b" if path == "index.html" else r"no ledger")
        await pg.mouse.move(2, 2)
        # hc13r (home, HOME-2): Home's lab follows one proposal by itself once it is well in view; the reader's follow waits
        # for the act's rest (hc22, HC22 4.4: data-sw-act="rest", the control unpressed, "Follow a proposal"; a press during
        # the act would start the reader's follow, no longer stop the act)
        if path == "index.html" and not await until(pg, LAB_ACT_REST, 40000, 250):
            bad.append(f"{tag}: the lab's own act never came to rest ({await pg.evaluate(TRACE_STATE)!r})"); await ctx.close(); continue
        for want in wants:
            await pg.evaluate(SET_RANGE, ["[data-sw-strict]", 0 if want == "settled" else 60])
            # integrate hc20: up to 10 follows for a rejection (was 6): at the range's top (60%) about 6 in 10 are rejected
            # (trace_probe.py: 10 of 16), so six settled in a row, ~0.4% by chance, failed one full run; ten, ~0.01%
            seen = await follow_once(pg, want, tries=1 if want == "settled" else 10)
            log = re.sub(r"\s+", " ", await pg.evaluate("(document.querySelector('[data-sw-log]') || {}).textContent || ''"))
            if not seen[-1].lower().startswith(want): bad.append(f"{tag}: no {want} proposal to follow (outcomes {seen})")
            elif not re.search(r"seal|record|rejection|ledger", log, re.I): bad.append(f"{tag}: the {want} trace never reached its record step: {log[-140:]!r}")
            if await pg.evaluate("document.querySelector('[data-sw-follow]').getAttribute('aria-pressed') === 'true'"):
                await pg.locator("[data-swarm-live] [data-sw-follow]").click()
        hits = await pg.evaluate("window.__tw")
        if hits: bad.append(f"{tag}: {hits[:3]}")
        await ctx.close()
    assert not bad, "platform_trace:\n  " + "\n  ".join(bad)
    print("platform_trace: Platform's trace never says 'no ledger' (settled at 1440 and 390, rejected at 1440); home's never says 'block'")


GATE_BOXES = r"""(() => { const labs = [...document.querySelectorAll('[data-sw-gates] > li')].map(li => { const r = li.getBoundingClientRect(), cs = getComputedStyle(li);
    return { t: li.textContent.replace(/\s+/g, ' ').trim().slice(0, 24), b: [r.left, r.top, r.right, r.bottom], v: r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' }; }).filter(l => l.v);
  const ov = []; for (let i = 0; i < labs.length; i++) for (let j = i + 1; j < labs.length; j++) { const a = labs[i].b, c = labs[j].b;
    const w = Math.min(a[2], c[2]) - Math.max(a[0], c[0]), h = Math.min(a[3], c[3]) - Math.max(a[1], c[1]);
    if (w > 0.5 && h > 0.5) ov.push(`'${labs[i].t}' x '${labs[j].t}' (${w.toFixed(1)} x ${h.toFixed(1)} px)`); }
  return { n: labs.length, ov }; })()"""


@check
async def lab_gate_labels(b):
    """at 667x375, 844x390, 390x844 and 320x640 (touch), on home and Platform: no two [data-sw-gates] > li boxes of the
    swarm lab intersect (no 'SIGN02ALPREDICT'; SW-R2-2: the label mode follows the measured fit)"""
    bad, n = [], 0
    for w, h in ((667, 375), (844, 390), (390, 844), (320, 640)):
        for path in ("index.html", "platform.html"):
            ctx, pg = await open_page(b, path, w, h, touch=True)
            await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
            await pg.evaluate("document.fonts.ready.then(() => 1)")
            await until(pg, "document.querySelectorAll('[data-sw-gates] > li').length >= 6", 10000)
            await pg.wait_for_timeout(1500)
            m = await pg.evaluate(GATE_BOXES); n += 1
            if m["n"] < 6: bad.append(f"{path}@{w}x{h}: only {m['n']} visible gate labels")
            if m["ov"]: bad.append(f"{path}@{w}x{h}: {'; '.join(m['ov'][:4])}")
            await ctx.close()
    assert not bad, "lab_gate_labels:\n  " + "\n  ".join(bad)
    print(f"lab_gate_labels: {n} layouts, no two gate labels intersect")


# ---- the ledger: time only moves forward (LG-R2-2; the digests of LG-R2-3 left with Home's stream, 1 Nov)
def stamp_ms(t):
    m = re.fullmatch(r"(\d\d):(\d\d):(\d\d)(?:\.(\d{1,3}))?", t)
    return None if not m else ((int(m[1]) * 60 + int(m[2])) * 60 + int(m[3])) * 1000 + int((m[4] or "0").ljust(3, "0"))


@check
async def ledger_time(b):
    """time moves forward in the ledger (LG-R2-2): on Trust at 1440 the excerpt's nine records read their ids in sequence
    and timestamps that strictly increase, and a replay writes the same nine records again in the same order with the
    same stamps. v2x cut, owner's-eye fix (1 Nov): until then this read Home's live ledger fed by the swarm lab (40
    consecutive new records moving forward in time, and the foot's swarm totals equal to the digests seen, LG-R2-3); that
    stream left the site with Home's agent log, and no page carries swarm digests any more."""
    READ = r"""(() => [...document.querySelectorAll('[data-ledger=replay] .lt-rec')].map(li => { const t = s => ((li.querySelector(s) || {}).textContent || '').replace(/\s+/g, ' ').trim();
      return { id: t('.lt-id'), t: t('.lt-t'), ev: t('.lt-ev') }; }))()"""
    ctx, pg = await open_page(b, "trust.html", 1440, 900)
    await pg.evaluate("document.querySelector('[data-ledger=replay]').scrollIntoView({block: 'center', behavior: 'instant'})")
    await until(pg, "(() => { const r = document.querySelector('[data-ledger=replay] [data-lt-replay]'); return !!r && !r.hidden; })()", 8000 if MODE["throttle"] <= 1 else 30000)
    before = await pg.evaluate(READ)
    await pg.locator("[data-ledger=replay] [data-lt-replay]").click()
    end = await until(pg, "/^Replayed/.test(document.querySelector('[data-ledger=replay] [data-lt-state]').textContent)", 20000, 100)
    after = await pg.evaluate(READ)
    await ctx.close()
    bad = []
    for tag, recs in (("before", before), ("after the replay", after)):
        if len(recs) != 9: bad.append(f"{tag}: {len(recs)} records (9 expected)")
        if any(stamp_ms(r["t"]) is None for r in recs): bad.append(f"{tag}: unreadable timestamps {[r['t'] for r in recs if stamp_ms(r['t']) is None][:3]}")
        back = [(a["id"], a["t"], c["id"], c["t"]) for a, c in zip(recs, recs[1:]) if (stamp_ms(c["t"]) or 0) <= (stamp_ms(a["t"]) or 0)]
        if back: bad.append(f"{tag}: {len(back)} of {len(recs) - 1} steps do not move forward in time, e.g. {back[:3]}")
        ids = [int(r["id"].lstrip("#"), 16) if re.fullmatch(r"#[0-9a-f]{4}", r["id"]) else None for r in recs]
        if None in ids or any(j != i + 1 for i, j in zip(ids, ids[1:])): bad.append(f"{tag}: the ids are not in sequence: {[r['id'] for r in recs]}")
    if not end: bad.append("the replay did not end within 20 s")
    elif after != before: bad.append(f"the replay changed the excerpt: {[(a['id'], a['t']) for a, c in zip(before, after) if a != c][:3]}")
    assert not bad, "ledger_time trust.html@1440x900:\n  " + "\n  ".join(bad)
    print(f"ledger_time: Trust's excerpt {before[0]['id']}...{before[-1]['id']} moves forward in time ({before[0]['t']} -> {before[-1]['t']}), and a replay writes the same nine records in the same order")


# ---- the home page prints as text on white (OV-R2-6)
PRINT_TEXT = r"""(() => { const out = [];
  const lum = c => { const m = (c.match(/[\d.]+/g) || []).map(Number); if (m.length < 3) return null; const f = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
    return { L: .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]), a: m.length > 3 ? m[3] : 1 }; };
  [['hero', '.hero h1, .hero .hero-sub'], ['security', '#security .nw-intro'], ['title', '.nw-beats h3'], ['sentence', '.nw-beats .nw-p'], ['layers', '.nw-layers']].forEach(([part, sel]) => document.querySelectorAll(sel).forEach(el => {
    let o = 1, hidden = false, clip = false, bg = null, img = false;
    for (let e = el; e && e.nodeType === 1; e = e.parentElement) { const cs = getComputedStyle(e); o *= +cs.opacity; if (cs.visibility === 'hidden' || cs.display === 'none') hidden = true; if (cs.clipPath !== 'none') clip = true;
      if (!bg) { const l = lum(cs.backgroundColor); if (l && l.a > 0.05) bg = l; } if (cs.backgroundImage !== 'none' && e !== document.documentElement && e !== document.body) img = true; }
    const fg = lum(getComputedStyle(el).color), back = bg ? bg.L : 1, cr = fg ? (Math.max(fg.L, back) + .05) / (Math.min(fg.L, back) + .05) : 0;
    const r = el.getBoundingClientRect();
    out.push({ part, el: el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0], t: el.textContent.trim().slice(0, 28), o: +o.toFixed(2), hidden, clip, w: r.width, h: r.height,
      cut: getComputedStyle(el).overflowY !== 'visible' && el.scrollHeight - el.clientHeight > 1, fg: fg ? +fg.L.toFixed(3) : null, bg: +back.toFixed(3), img, cr: +cr.toFixed(1) }); }));
  const pin = document.querySelector('#world'), st = pin.querySelector('.nw-stage');
  const pictures = [...pin.querySelectorAll('img.nw-still')].map(i => i.complete && i.naturalWidth > 0 && i.getBoundingClientRect().width >= 120);
  return { els: out, kick: document.querySelectorAll('.hero .eyebrow, .hero .hero-kicker').length,
    pin: { h: pin.offsetHeight, stage: st.offsetHeight, pos: getComputedStyle(st).position,
           canvas: !!pin.querySelector('canvas').getClientRects().length, pictures } }; })()"""


@check
async def print_home(b):
    """Even from the middle of the story print the headline, intro, all five steps and the layers, dark on white."""
    ctx, pg = await open_page(b, "index.html", 1280, 900)
    if await room_ready(pg, "print_home"):
        await room_step(pg, 3)
    await pg.emulate_media(media="print")
    for i in range(5):
        await pg.evaluate("""i => document.querySelectorAll('.nw-still')[i].scrollIntoView({behavior:'instant'})""", i)
        await until(pg, f"document.querySelectorAll('.nw-still')[{i}].naturalWidth > 0", 5000)
    r = await pg.evaluate(PRINT_TEXT)
    await pg.screenshot(path=str(OUT / "print-home-security.png"), animations="disabled")
    await ctx.close()
    els, pin = r["els"], r["pin"]
    off = [e for e in els if e["o"] < 0.99 or e["hidden"] or e["clip"] or e["w"] < 8 or e["h"] < 8 or e["cut"] or e["bg"] < 0.8 or e["img"] or e["cr"] < 4.5]
    count = {k: sum(1 for e in els if e["part"] == k) for k in ("hero", "security", "title", "sentence", "layers")}
    bad = []
    if count != {"hero": 2, "security": 1, "title": 5, "sentence": 5, "layers": 1}: bad.append(f"the page's first words in print are {count} (the headline and its paragraph, the section's heading, five titles, five sentences)")
    if r["kick"]: bad.append(f"{r['kick']} kicker(s) on the first screen (Home has none)")
    if off: bad.append(f"{len(off)} of {len(els)} text elements do not print as dark text on white (opacity 1, shown, unclipped, uncut, contrast >= 4.5, no dark background or image behind), e.g. {off[:4]}")
    if pin["pos"] == "sticky" or pin["h"] > pin["stage"] + 2: bad.append(f"room still pinned in print: {pin}")
    if pin["canvas"] or pin["pictures"] != [True]*5: bad.append(f"expected the five loaded stills alone: {pin}")
    assert not bad, "print_home index.html@1280 (print):\n  " + "\n  ".join(bad)
    print(f"print_home: {len(els)} text elements print at opacity 1, dark on white, with five stills and no pin")


# ---- 400% zoom: 320x256 reflows (PG-R2-5b, OV-R2-5c)
SHEET_FIT = """(() => { const s = document.querySelector('#site-menu');
  const over = [...s.querySelectorAll('a, button')].filter(a => a.getClientRects().length).map(a => [a.textContent.trim().slice(0, 18), Math.round(a.getBoundingClientRect().left), Math.round(a.getBoundingClientRect().right)])
    .filter(l => l[2] > innerWidth + 0.5 || l[1] < -0.5);
  return { sw: s.scrollWidth, cw: s.clientWidth, over }; })()"""
# v2x r2 (research's probe, work/research/r2/probe_r2.py "zoom"): the first screen's own text boxes in main (elements
# with a text node of their own, drawn, opacity > .05); figure labels (.fl) count only while their layer is on and they are
# not leaving. over: boxes past the right edge; hits: two boxes that cross (neither contains the other); lede: the first
# .lede's width; grid: the number of columns of the blog hero's grid (null elsewhere)
REFLOW_TEXT = """(() => {
  const vw = innerWidth, over = [], boxes = [];
  const vis = el => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && +cs.opacity > 0.05 ? r : null; };
  document.querySelectorAll('main *').forEach(el => {
    if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    if (el.closest('.fl') && (el.closest('.fl.is-out') || !el.closest('.fig-labels.is-on'))) return;
    const r = vis(el); if (!r || r.bottom < 0 || r.top > innerHeight) return;
    if (r.right > vw + 0.5) over.push([String(el.className || el.tagName).slice(0, 30), Math.round(r.right), el.textContent.trim().slice(0, 40)]);
    // hc21: an inline element is measured line by line at its em box (its font-size, centred on each fragment), not by its
    // content area: a display serif's ascent + descent (1.3 em) reaches into the next line of the same heading although no
    // glyph does; a tighter leading than the em, a box moved over another, still cross
    const cs = getComputedStyle(el), fs = parseFloat(cs.fontSize);
    if (cs.display === 'inline') [...el.getClientRects()].forEach(f => { const h = Math.min(f.height, fs), c = (f.top + f.bottom) / 2;
      if (f.width > 0 && c + h / 2 >= 0 && c - h / 2 <= innerHeight) boxes.push([el, { left: f.left, right: f.right, top: c - h / 2, bottom: c + h / 2 }]); });
    else boxes.push([el, r]);
  });
  const hits = [];
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const [a, ra] = boxes[i], [c, rc] = boxes[j]; if (a.contains(c) || c.contains(a)) continue;
    if (ra.left < rc.right - 1 && rc.left < ra.right - 1 && ra.top < rc.bottom - 1 && rc.top < ra.bottom - 1) hits.push([a.textContent.trim().slice(0, 30), c.textContent.trim().slice(0, 30)]);
  }
  const lede = document.querySelector('main .lede'), g = document.querySelector('.blog-hero-grid');
  return { over, hits: hits.slice(0, 8), lede: lede ? Math.round(lede.getBoundingClientRect().width) : null,
           grid: g ? getComputedStyle(g).gridTemplateColumns.split(' ').filter(Boolean).length : null };
})()"""


@check
async def reflow_400(b):
    """at 320x256 (a 1280x1024 screen at 400%): no horizontal scroll on the seven hand-written pages
    (scrollWidth <= 320), and Home's first screen is whole and its night room either lies flat (five open steps,
    nothing past the stage) or holds each step whole inside its pinned stage (until 15 Dec 2026: the overture showed its
    static sequence or kept its callouts off the copy); v2x r2: on Research, notes 06 and 09, the blog index and a post, no sideways
    scroll, no first-screen text past the edge or crossing other text, the lede >= 260 px, the blog hero one column"""
    bad = []
    for name in ("index", "platform", "lifecycles", "evidence", "trust", "company", "access"):
        ctx, pg = await open_page(b, f"{name}.html", 320, 256)
        await pg.wait_for_timeout(800)
        sw = await pg.evaluate("document.documentElement.scrollWidth")
        if sw > 320: bad.append(f"{name}.html@320x256: scrollWidth {sw}")
        if name in ("index", "platform", "access"):  # v2x r1: the menu sheet reflows too (no sideways scroll, every link inside the width)
            await pg.locator(".nav-toggle").click()
            if not await until(pg, "document.querySelector('#site-menu').matches(':popover-open')", 3000): bad.append(f"{name}.html@320x256: the menu sheet did not open")
            else:
                await pg.wait_for_timeout(500)
                sh = await pg.evaluate(SHEET_FIT)
                if sh["sw"] > sh["cw"] or sh["over"]: bad.append(f"{name}.html@320x256: the menu sheet scrolls sideways (scrollWidth {sh['sw']} > clientWidth {sh['cw']}) or a link leaves the width: {sh['over'][:3]}")
                await pg.keyboard.press("Escape"); await until(pg, "!document.querySelector('#site-menu').matches(':popover-open')", 3000)
        if name == "index":   # 15 Dec 2026: the first screen and the night room at 400 % (the menu sheet is closed again, the page at its top)
            # the window is 256 px tall, so most of the first screen starts below the fold and is revealed as it comes into
            # view (site.js): walk down through it once, then read it from the top
            hh = await pg.evaluate("Math.round(document.querySelector('.hero').getBoundingClientRect().bottom + scrollY)")
            for y in range(0, hh, 160):
                await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(120)
            await pg.wait_for_timeout(1100); await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(200)
            bad += hero_issues("index.html@320x256", await pg.evaluate(HERO), fold=False)
            await room_stills(pg, "index.html@320x256 400%")
        await ctx.close()
    # v2x r2 (research, blog; r2-a11y serious): the generated pages too. A sideways-phone two-up hero also fired at 400 %
    # zoom (labels over titles, a hedge cut at the edge, ledes in a 151 px column) because this check opened only the
    # seven hand-written pages. At 320x256 (DPR 4): no horizontal scroll; no visible first-screen text in main past the
    # right edge; no two first-screen text boxes cross (a figure label counts only while its layer is on and it is not
    # leaving); the lede is at least 260 px wide; the blog's hero is one column.
    # hc21 (integrate): the research heroes lead with their titles on phones, so note 06's h1 is on this first screen: an
    # inline span in it (`.nw`, "Post-Training") is now measured at its em box per line (REFLOW_TEXT), not its 1.3 em content
    # area, which reached 4 px into the next line's box with no glyph crossing (TESTS.md section 43)
    for name in ("research", "research/06-post-training-on-a-rulebook", "research/09-lifecycle-01-ten-sessions", "blog/index", "blog/in-search-gen-ai-business-model"):
        ctx, pg = await open_page(b, f"{name}.html", 320, 256, dpr=4)
        await pg.wait_for_timeout(2600)  # the figure's labels come and go on their own clock
        sw = await pg.evaluate("document.documentElement.scrollWidth")
        if sw > 320: bad.append(f"{name}.html@320x256: scrollWidth {sw}")
        r = await pg.evaluate(REFLOW_TEXT)
        if r["over"]: bad.append(f"{name}.html@320x256: first-screen text past the right edge: {r['over'][:3]}")
        if r["hits"]: bad.append(f"{name}.html@320x256: first-screen text boxes cross: {r['hits'][:3]}")
        if r["lede"] is not None and r["lede"] < 260: bad.append(f"{name}.html@320x256: the lede is {r['lede']} px wide (at least 260)")
        if r["grid"] is not None and r["grid"] != 1: bad.append(f"{name}.html@320x256: the blog hero has {r['grid']} columns (one at 400 % zoom)")
        await ctx.close()
    assert not bad, "reflow_400:\n  " + "\n  ".join(bad)
    print("reflow_400: the seven pages reflow at 320x256 (the menu sheet too, on Home, Platform and Access); Home's first screen is whole and its room has five unpinned illustrated steps; "
          "Research, notes 06 and 09, the blog index and a post: no sideways scroll, no text past the edge or over other text, ledes >= 260 px, the blog hero one column")


# ---- accessible names contain the visible label (WCAG 2.5.3; SW-R2-3, LC-R2-3, NV-R2-5)
LIN_MARK = r"""(() => { const out = []; let k = 0;
  const shown = el => { if (el.closest('[hidden], [inert], [aria-hidden="true"]')) return false; const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden'; };
  // the text a sighted reader sees in an element: rendered text nodes (not display:none / visibility:hidden, not
  // visually hidden, not inside an <output>, a live value); with stop, the text before the first <output> only
  const seen = (root, stop) => { let s = ''; const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { const p = n.parentElement; if (!p) continue;
      if (p.closest('output')) { if (stop) break; continue; }
      if (p.closest('input, select, textarea, svg, .sr-only, .visually-hidden')) continue;
      if (p.checkVisibility && !p.checkVisibility({ visibilityProperty: true })) continue;
      s += ' ' + n.textContent; }
    return s; };
  document.querySelectorAll('button, a[href], input:not([type=hidden]), select, textarea, summary, [role=button], [role=slider], [role=switch], [role=tab]').forEach(el => {
    if (!shown(el)) return;
    let vis = '';
    if (/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) {
      if (/^(button|submit|reset)$/i.test(el.type)) vis = el.value;
      else { const lab = el.labels && el.labels[0]; if (!lab) return;
        vis = seen(lab, true); } } // a label with a live value reads up to it: 'Act past <output>6</output> bps' -> 'Act past'
    else vis = seen(el, false);
    el.setAttribute('data-lin', String(k)); out.push({ k: k++, tag: el.tagName.toLowerCase(), vis: vis.replace(/\s+/g, ' ').trim().slice(0, 120),
      sel: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : '') +
        [...el.attributes].filter(a => a.name.startsWith('data-') && a.name !== 'data-lin').slice(0, 1).map(a => `[${a.name}]`).join('') });
  });
  return out; })()"""
# both sides lower-cased, with digits, punctuation and spaces removed ('01Signal IntelligencePerceive' in the rendered text
# is '01 Signal Intelligence PERCEIVE' in the name)
LIN_NORM = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())


async def names_by_mark(pg, cdp):
    """the accessible name of every element marked data-lin, from Chromium's accessibility tree (CDP), by mark"""
    await cdp.send("Accessibility.enable")
    doc = await cdp.send("DOM.getDocument", {"depth": 0})
    ids = (await cdp.send("DOM.querySelectorAll", {"nodeId": doc["root"]["nodeId"], "selector": "[data-lin]"}))["nodeIds"]
    out = {}
    for nid in ids:
        attrs = (await cdp.send("DOM.getAttributes", {"nodeId": nid}))["attributes"]
        k = dict(zip(attrs[::2], attrs[1::2])).get("data-lin")
        ax = (await cdp.send("Accessibility.getPartialAXTree", {"nodeId": nid, "fetchRelatives": False}))["nodes"]
        node = next((x for x in ax if not x.get("ignored")), None)
        out[k] = None if node is None else (node.get("name") or {}).get("value", "")
    return out


@check
async def label_in_name(b):
    """on the seven hand-written pages at 1440, plus the lab's record button after a followed proposal settles: every
    visible control's visible text (a label with an <output> read up to its value; digits and punctuation stripped on
    both sides) is a case-insensitive substring of its accessible name (WCAG 2.5.3): the nav readout, the lab's sliders
    and the trace's ledger link, the desk's threshold slider among them (NV-R2-5, SW-R2-3, LC-R2-3). v2x cut, owner's-eye
    fix (1 Nov): Home has no ledger, so a settled trace ends in a link 'Ledger' named 'The ledger on the Safety page'
    (it was a record button 'record #id · hash' answered by Home's ledger)"""
    bad, n = [], 0
    for name in ("index", "platform", "lifecycles", "evidence", "trust", "company", "access"):
        ctx, pg = await open_page(b, f"{name}.html", 1440, 900)
        cdp = await ctx.new_cdp_session(pg)
        if name == "index":  # the trace's ledger link exists once a followed proposal has settled; hc13r (HOME-2): the lab's
            # own act follows one the Council passes, once the lab is well in view, and rests on it without a click; hc22
            # (HC22 4.4): the act leaves the control at "Follow a proposal", read here like every control
            await pg.mouse.move(2, 2)
            await pg.evaluate("document.querySelector('[data-swarm-live]').scrollIntoView({block: 'center', behavior: 'instant'})")
            await until(pg, "+((document.querySelector('[data-sw-inflight]') || {}).textContent || '0').replace(/\\D/g, '') > 0", 25000, 200)
            if not await until(pg, LAB_ACT_REST + " && !!document.querySelector('[data-sw-log] a.sw-led-a')", 60000, 250): bad.append("index.html: no ledger link in the trace of the lab's own act after 60 s (nothing to check)")
        ctrls = await pg.evaluate(LIN_MARK)
        names = await names_by_mark(pg, cdp)
        for c in ctrls:
            vis, name_ = LIN_NORM(c["vis"]), names.get(str(c["k"]))
            if not vis or name_ is None: continue
            n += 1
            if vis not in LIN_NORM(name_): bad.append(f"{name}.html@1440 {c['sel']}: visible {c['vis']!r}, accessible name {name_!r}")
        await ctx.close()
    assert not bad, f"label_in_name: {len(bad)} of {n} controls:\n  " + "\n  ".join(bad[:24])
    print(f"label_in_name: {n} visible controls on 7 pages carry their visible text in their accessible names")


# ---- focus survives forced colours (SW-R2-3, NV-R2-4b, LC-R2-3)
FOCUS_PREP = r"""(sel) => { const el = document.querySelector(sel); if (!el) return null; el.scrollIntoView({block: 'center', behavior: 'instant'});
  const f = [...document.querySelectorAll('a[href], button:not([disabled]), input:not([type=hidden]), select, textarea, summary, [tabindex]:not([tabindex="-1"])')]
    .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest('[inert], [hidden]'));
  const i = f.indexOf(el); if (i > 0) f[i - 1].focus({preventScroll: true}); else document.activeElement && document.activeElement.blur && document.activeElement.blur();
  return i; }"""


def contrast(c1, c2):
    def L(c):
        f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])
    a, b2 = L(c1), L(c2)
    return (max(a, b2) + 0.05) / (min(a, b2) + 0.05)


@check
async def forced_focus(b):
    """in forced colours (Windows High Contrast), a Tab onto the lab's strictness slider (home), Access's #name, the
    desk's threshold slider (Lifecycles) and, at 390, the menu toggle (v2x r1) changes at least 100 pixels by 3:1 or more
    around the control (the focus ring in the system colours; method of r2/a11y/focus_pix.py)"""
    from PIL import Image
    import io
    bad, got = [], []
    for path, sel, W, Hh in (("index.html", "[data-sw-strict]", 1440, 900), ("access.html", "#name", 1440, 900), ("lifecycles.html", "[data-gap-thr]", 1440, 900),
                             ("index.html", ".nav-toggle", 390, 844)):  # v2x r1: the phone's menu toggle
        ctx = await b.new_context(viewport={"width": W, "height": Hh}, forced_colors="active", reduced_motion="reduce")
        pg = await ctx.new_page()
        await pg.goto(f"{BASE}/{path}", wait_until="load"); await until(pg, LOADED, 15000); await pg.wait_for_timeout(1200)
        await pg.mouse.move(2, Hh - 2)
        if await pg.evaluate(FOCUS_PREP, sel) is None: bad.append(f"{path}: no {sel}"); await ctx.close(); continue
        await pg.wait_for_timeout(500); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(600)
        on = await pg.evaluate("(s) => document.activeElement === document.querySelector(s)", sel)
        r = await pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }", sel)
        x0, y0 = max(0, r[0] - 10), max(0, r[1] - 10)
        clip = {"x": x0, "y": y0, "width": min(W, r[0] + r[2] + 10) - x0, "height": min(Hh, r[1] + r[3] + 10) - y0}
        fimg = Image.open(io.BytesIO(await pg.screenshot(clip=clip, animations="disabled"))).convert("RGB")
        await pg.evaluate("document.activeElement && document.activeElement.blur()"); await pg.wait_for_timeout(600)
        uimg = Image.open(io.BytesIO(await pg.screenshot(clip=clip, animations="disabled"))).convert("RGB")
        await ctx.close()
        fb, ub = fimg.tobytes(), uimg.tobytes()
        fp, up = [tuple(fb[i:i + 3]) for i in range(0, len(fb), 3)], [tuple(ub[i:i + 3]) for i in range(0, len(ub), 3)]
        changed = [(a, c) for a, c in zip(fp, up) if max(abs(a[0] - c[0]), abs(a[1] - c[1]), abs(a[2] - c[2])) > 10]
        good = sum(1 for a, c in changed if contrast(a, c) >= 3)
        got.append(f"{path} {sel}: {good}")
        if not on: bad.append(f"{path}@{W} (forced colours): Tab did not land on {sel}")
        elif good < 100: bad.append(f"{path}@{W} (forced colours): focusing {sel} changes {len(changed)} px, {good} of them by 3:1 or more (100 needed)")
    assert not bad, "forced_focus:\n  " + "\n  ".join(bad)
    print(f"forced_focus: focus shows in forced colours ({'; '.join(got)} px at 3:1)")


# ---- no grey slab where a card grid has no card (PG-R2-2)
SLAB = (14, 21, 18, 0.14)


def slab_areas(img, bg, holes=()):
    """the pixels of a 14%-ink fill over `bg` that sit in a 3x3 block (an area, not a 1 px rule), outside the boxes in
    holes (images): (count, first (x, y), the fill's colour)"""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    a = SLAB[3]; want = tuple(round(c * (1 - a) + s * a) for c, s in zip(bg, SLAB[:3]))
    r_, g_, b_ = ImageChops.difference(img.convert("RGB"), Image.new("RGB", img.size, want)).split()
    mask = ImageChops.lighter(ImageChops.lighter(r_, g_), b_).point(lambda v: 255 if v <= 3 else 0)
    if holes:
        d = ImageDraw.Draw(mask)
        for x0, y0, x1, y1 in holes: d.rectangle([x0 - 1, y0 - 1, x1 + 1, y1 + 1], fill=0)
    core = mask.filter(ImageFilter.MinFilter(3))
    bbox = core.getbbox()
    return (core.histogram()[255], bbox[:2] if bbox else None, want)


GRID_CHUNK = r"""([sel, k, y0]) => { const g = document.querySelectorAll(sel)[k]; if (!g) return null; const r = g.getBoundingClientRect();
  const top = 80, h = Math.min(r.height - y0, innerHeight - top); if (h < 4) return null;
  window.scrollTo({top: r.top + scrollY + y0 - top, behavior: 'instant'}); const q = g.getBoundingClientRect();
  const clip = { x: Math.max(0, q.left), y: top, width: Math.min(q.width, innerWidth - Math.max(0, q.left)), height: h };
  const holes = [...g.querySelectorAll('img, picture, video, canvas, svg')].map(e => e.getBoundingClientRect()).filter(b => b.width && b.height)
    .map(b => [b.left - clip.x, b.top - clip.y, b.right - clip.x, b.bottom - clip.y]);
  return { clip, holes, more: y0 + h < r.height - 1 }; }"""


async def grid_slabs(pg, sel, where, hold=False):
    """the slab areas in every grid matching sel, chunk by chunk under the bar; with hold, animations are frozen at
    their start (CDP Animation.setPlaybackRate 0) before the grid scrolls in, so the shot is t=0 of its reveal"""
    from PIL import Image
    import io
    out, n = [], await pg.evaluate("(s) => document.querySelectorAll(s).length", sel)
    for k in range(n):
        y0 = 0
        while True:
            c = await pg.evaluate(GRID_CHUNK, [sel, k, y0])
            if not c: break
            await pg.wait_for_timeout(700 if hold else 300)
            img = Image.open(io.BytesIO(await pg.screenshot(clip=c["clip"], animations="allow"))).convert("RGB")
            for bg in ((245, 242, 236), (236, 232, 223)):
                cnt, at, want = slab_areas(img, bg, c["holes"])
                if cnt: out.append(f"{where} grid {k + 1} ({sel}): {cnt} px of {want} (14% ink over {bg}) in areas wider than a rule, first at ({c['clip']['x'] + at[0]:.0f}, {c['clip']['y'] + at[1]:.0f}) in the viewport")
            if not c["more"]: break
            y0 += c["clip"]["height"]
    return out, n


@check
async def grid_slab(b):
    """no grey slab: on /blog/ at 1440 (incomplete last rows) and on Trust's control plane (#control; §02 until v2x) at t=0 of its reveal (animations held at
    their start; since hc26r the plate has no reveal, its scene is its entrance, so this is the plate as it stands), no area of rgba(14,21,18,.14) over the paper wider than a rule (a 3x3 block; images excluded) shows in
    a card grid (PG-R2-2: the rules are drawn on the cells, not as the container's background between them). hc13r
    (proof, PROOF-1): Trust's six boxed K-plates became one control-plane plate, an <ol> of six stations
    (#control .tr-st), read the same way in their place"""
    bad = []
    ctx, pg = await open_page(b, "blog/index.html", 1440, 900, reduced=True)
    out, n = await grid_slabs(pg, ".blog-grid", "blog/index.html@1440")
    bad += out
    if not n: bad.append("blog/index.html: no .blog-grid")
    await ctx.close()
    ctx, pg = await open_page(b, "trust.html", 1440, 900)
    cdp = await ctx.new_cdp_session(pg)
    await cdp.send("Animation.enable"); await cdp.send("Animation.setPlaybackRate", {"playbackRate": 0})
    await pg.evaluate("(() => { const g = document.querySelector('#control .tr-st'); if (g) g.setAttribute('data-oxa-grid', ''); })()")
    out, n = await grid_slabs(pg, "[data-oxa-grid]", "trust.html@1440 #control at t=0 of its reveal", hold=True)
    await cdp.send("Animation.setPlaybackRate", {"playbackRate": 1})
    bad += out
    if not n: bad.append("trust.html: no control plane (.tr-st) in #control")
    await ctx.close()
    assert not bad, "grid_slab:\n  " + "\n  ".join(bad[:10])
    print("grid_slab: no grey slab in the blog's grids or in Trust's control plane (its six stations) before they arrive")


# ---- hc18 (integrate; the director's HC18 4.2-4.4, done by platform, proof and home): under text-wrap: balance (site.css,
# hc17) no lede, chapter line, beat sentence or hedge ends a line on an article, determiner or short preposition
LINE_ENDS_WEAK = ["a", "an", "the", "of", "to", "for", "and", "on", "in", "at", "any", "by", "or", "its", "your", "with", "from", "as", "every", "each"]
LINE_ENDS = r"""(weak) => { const W = new Set(weak), out = [];
  document.querySelectorAll('main :is(.lede, .ch-line, .body-lg, .pf-lc-hedge)').forEach(p => {
    const r0 = p.getBoundingClientRect(); if (r0.width < 2 || r0.height < 2) return;
    const tw = document.createTreeWalker(p, NodeFilter.SHOW_TEXT); let n; const words = [];
    while ((n = tw.nextNode())) { const re = /\S+/g; let m; while ((m = re.exec(n.textContent))) {
      const rg = document.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length);
      const rr = rg.getClientRects()[0]; if (rr && rr.width > 0) words.push([m[0], rr.top]); } }
    const lines = []; let cur = [], top = null;
    for (const [t, y] of words) { if (top !== null && Math.abs(y - top) > 4) { lines.push(cur); cur = []; } top = y; cur.push(t); }
    if (cur.length) lines.push(cur);
    const bad = lines.slice(0, -1).map(l => l[l.length - 1]).filter(x => !/[.,;:!?’”)]$/.test(x) && W.has(x.toLowerCase()));
    if (bad.length) out.push({ sec: (p.closest('section') || {}).id || '', bad, lines: lines.map(l => l.join(' ')) });
  }); return out; }"""
LINE_ENDS_PAGES = ["index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "research.html", "company.html", "access.html", "blog/index.html", "404.html"]


@check
async def lede_line_ends(b):
    """hc18 (integrate, new coverage for the director's HC18 4.2-4.4): the balanced ledes (site.css's hc17 text-wrap:
    balance on .lede, .ch-line, .body-lg) let Chromium end a line on "a", "the", "its" or "for" (six ledes on HEAD 1435ec9,
    Home's scene 4 at 390 among them); the groups glued each weak word to its phrase (.nowrap spans, no-break spaces;
    same words). On Home, Platform, Lifecycles, Proof, Trust, Research, Access and the Blog index, reduced motion, at
    1920 x 1080, 1440 x 900, 768 x 1024, 390 x 844 and 320 x 568 (touch): no line but the last of a .lede, .ch-line,
    .body-lg or .pf-lc-hedge in <main> ends on an article, determiner or short preposition (LINE_ENDS_WEAK, the
    director's rag18 set + every / each; a word carrying punctuation closes its phrase and never counts: "in each,"). hc19
    (integrate): Company joins the list, its §03 line (build_team.py) now "led work at&nbsp;Google, ..." (company hc19, the
    director's HC19 4.6); it ended "led work at / Google, ..." at 1920, 1440 and 768 on hc18's tree; and the 404, whose lede
    (launch_meta_v9.py, system hc19) now glues "or&nbsp;never&nbsp;existed" (it ended "has moved, or / never existed" at 390)"""
    bad, n = [], 0
    for w, h, touch in ((1920, 1080, False), (1440, 900, False), (768, 1024, False), (390, 844, True), (320, 568, True)):
        for path in LINE_ENDS_PAGES:
            ctx, pg = await open_page(b, path, w, h, touch=touch, reduced=True)
            await pg.wait_for_timeout(600)
            for x in await pg.evaluate(LINE_ENDS, LINE_ENDS_WEAK):
                bad.append(f"{path}@{w}x{h} #{x['sec']}: ends a line on {x['bad']}: " + " / ".join(x["lines"]))
            n += 1
            await ctx.close()
    assert not bad, f"lede_line_ends: {len(bad)} lines ({n} page loads):\n  " + "\n  ".join(bad[:20])
    print(f"lede_line_ends: no lede, chapter line, beat sentence or hedge ends a line on a weak word ({len(LINE_ENDS_PAGES)} pages x 5 sizes, {n} loads)")

# ---- hc19 (integrate; real breakage found by verify_budget home_landing): Home's chapters after the overture are laid out
# near the screen only (content-visibility: auto); each stand-in is the chapter's drawn content height, so the page is as
# long at load as drawn, in short windows too
STANDINS = r"""async () => { const out = [];
  for (const s of document.querySelectorAll('main > *')) { const c = getComputedStyle(s); if (c.contentVisibility !== 'auto') continue;
    const est = parseFloat(c.containIntrinsicHeight.split(' ').pop()); s.scrollIntoView({ behavior: 'instant' });
    await new Promise(r => setTimeout(r, 400)); const d = getComputedStyle(s), h = s.getBoundingClientRect().height - parseFloat(d.paddingTop) - parseFloat(d.paddingBottom) - parseFloat(d.borderTopWidth) - parseFloat(d.borderBottomWidth);
    out.push([s.id || s.classList[0], Math.round((est - h) * 10) / 10]); } return out; }"""


@check
async def home_standins(b):
    """hc19 (integrate): system's hc19 let the lab's stage give way in a short window (swarm.css --sw-h: 100vh - 31rem),
    and Home §02's stand-in (home.css #lc01 --cis, one value per width band) kept the tall stage: 127 px too tall at
    1440 x 900, 150 at 1280 x 800, 68 at 1024 x 768, so a place read before §02 was drawn moved by that much once it was
    (verify_budget home_landing: §03 at -47 for 80). The stand-in now gives way with the stage. At 1024 x 768,
    1280 x 800, 1440 x 900, 1920 x 1080 and 3840 x 2160 (the band widths the stand-ins were measured at; laptop heights),
    reduced motion: every content-visibility: auto chapter of Home is within 5 px of its drawn content height (padding and
    border off) once drawn."""
    bad, n, worst = [], 0, 0.0
    for w, h in ((1024, 768), (1280, 800), (1440, 900), (1920, 1080), (3840, 2160)):
        ctx, pg = await open_page(b, "index.html", w, h, reduced=True)
        await pg.wait_for_timeout(600)
        rows = await pg.evaluate(STANDINS)
        n += len(rows)
        for sid, d in rows:
            worst = max(worst, abs(d))
            if abs(d) > 5: bad.append(f"index.html@{w}x{h} #{sid}: stand-in {d:+.1f} px against the drawn chapter")
        if not rows: bad.append(f"index.html@{w}x{h}: no content-visibility chapter found")
        await ctx.close()
    assert not bad, "home_standins:\n  " + "\n  ".join(bad)
    print(f"home_standins: Home's {n} chapter stand-ins at 5 laptop windows within {worst:.1f} px of the drawn chapters (budget 5)")

# ---- hc19 (integrate, standing in for tests; platform's optional request): Platform §03's pipeline acts once by the
# site's rule (plate.js: OXA.actOnce -> .is-run; platform.css), then rests as the still it is without the pass
PIPE = "#pipeline .pipe-fig"
PIPE_STATE = r"""(() => { const f = document.querySelector('#pipeline .pipe-fig'); if (!f) return null; const r = f.getBoundingClientRect();
  const an = f.getAnimations({ subtree: true }).filter(a => a.playState === 'running');
  return { run: f.classList.contains('is-run'), running: an.length, names: [...new Set(an.map(a => a.animationName || a.transitionProperty || '?'))].sort(),
    box: [Math.round(r.top), Math.round(r.height)], vh: innerHeight }; })()"""
PIPE_NAMES = {"pp-ride", "pp-lit", "pp-on", "pl-pop"}  # the ring's ride, a gate lit, its lines on, a record written


@check
async def pipeline_once(b):
    """hc19 (integrate, standing in for tests; platform's optional request; the director's HC19 4.2, done by platform):
    Platform §03's pipeline drawing (`#pipeline .pipe-fig`) acts by the site's one rule (OXA.actOnce, site.js), as Trust
    §02 and Proof §01 did until hc26r (they are scroll scenes now: plate_scenes). At 1440 x 900, scrolled to the middle of the screen, it gains .is-run within 4 s and plays its one
    pass (the ring's ride, the gates lit, the records written: pp-ride, pp-lit, pp-on, pl-pop among its running
    animations); within 4 s more nothing in it is running, and the drawing then equals, pixel for pixel (no more than 0.05%
    of its pixels off by more than 8 levels), the same page with the pass cancelled (a keydown inside the figure before it
    is in view, which must also keep .is-run away). It never plays twice: after leaving the screen and coming back, nothing
    in it runs. Under reduced motion (1440 x 900, 5 s in view) and on a 390 x 844 phone (the drawing is the list there,
    display: none) it never gains .is-run."""
    import io
    from PIL import Image, ImageChops
    bad, notes = [], []
    lim = lambda ms: int(ms * max(1.0, MODE["throttle"]))
    center = "(s) => document.querySelector(s).scrollIntoView({block: 'center', behavior: 'instant'})"

    async def still(pg):
        box = await pg.evaluate(BOX, PIPE)
        img = await pg.screenshot(clip={"x": box[0], "y": box[1], "width": box[2], "height": box[3]}, animations="disabled", timeout=60000)
        return Image.open(io.BytesIO(img)).convert("RGB")

    async def once_more():
        """both pictures again, after the pass and without it; how many pixels differ. On CI's software renderer the drawing stood a
        fraction of a pixel lower in one of the two loads now and then (18 and 22 Dec 2026, about 2,600 of 421,592 pixels, the
        same version clean on its other runs); a drawing that does not come to rest as its still differs every time"""
        pics = []
        for cancel in (False, True):
            ctx, pg = await open_page(b, "platform.html", 1440, 900); await pg.mouse.move(5, 450)
            if cancel: await pg.evaluate("(s) => document.querySelector(s).dispatchEvent(new KeyboardEvent('keydown', {bubbles: true}))", PIPE)
            await pg.evaluate(center, PIPE); await pg.wait_for_timeout(lim(4500))
            rests = await until(pg, "(() => document.querySelector('#pipeline .pipe-fig').getAnimations({ subtree: true }).every(a => a.playState !== 'running'))()", lim(8000), 100)
            st = await pg.evaluate(PIPE_STATE); assert rests and st["run"] != cancel, ("pipeline_once, the second pictures: the pass did not play and end, or played where it was cancelled", cancel, st)
            await pg.wait_for_timeout(300); pics.append(await still(pg)); await ctx.close()
        if pics[0].size != pics[1].size: return pics[0].size[0] * pics[0].size[1]
        return ImageChops.difference(*pics).convert("L").point(lambda v: 255 if v > 8 else 0).histogram()[255]

    # 1. the pass, once, to its rest
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    await pg.mouse.move(5, 450)
    await pg.evaluate(center, PIPE)
    ran = None
    if not await until(pg, f"document.querySelector('{PIPE}').classList.contains('is-run')", lim(4000), 50):
        bad.append(f"1440: the pipeline did not act within 4 s in view: {await pg.evaluate(PIPE_STATE)!r}")
    else:
        st = await pg.evaluate(PIPE_STATE)
        seen = set(st["names"])
        for _ in range(12):  # the gates light and the records pop on their own delays: gather what runs over the first ~1.2 s
            await pg.wait_for_timeout(100)
            seen |= set((await pg.evaluate(PIPE_STATE))["names"])
        if not PIPE_NAMES <= seen: bad.append(f"1440: the pass did not play: running {sorted(seen)}, expected {sorted(PIPE_NAMES)} among them")
        if not await until(pg, "(() => document.querySelector('#pipeline .pipe-fig').getAnimations({ subtree: true }).every(a => a.playState !== 'running'))()", lim(4000), 100):
            bad.append(f"1440: still running 4 s after the pass began: {await pg.evaluate(PIPE_STATE)!r}")
        else:
            await pg.wait_for_timeout(300)
            ran = await still(pg)
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(1200)
        await pg.evaluate(center, PIPE); await pg.wait_for_timeout(lim(3000))
        again = await pg.evaluate(PIPE_STATE)
        if again["running"]: bad.append(f"1440: the pass played again after leaving the screen and coming back: {again!r}")
        notes.append(f"1440 acted once ({', '.join(sorted(seen & PIPE_NAMES))})")
    await ctx.close()
    # 2. the pass cancelled (a keydown inside the figure before it is in view): never runs; the still it rests as
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    await pg.mouse.move(5, 450)
    await pg.evaluate("(s) => document.querySelector(s).dispatchEvent(new KeyboardEvent('keydown', {bubbles: true}))", PIPE)
    await pg.evaluate(center, PIPE); await pg.wait_for_timeout(lim(4500))
    st = await pg.evaluate(PIPE_STATE)
    if st["run"]: bad.append(f"1440: a keydown inside the figure before it was in view did not cancel the pass: {st!r}")
    elif ran is not None:
        await pg.wait_for_timeout(300)
        rest = await still(pg)
        if rest.size != ran.size: bad.append(f"1440: the drawing after the pass is {ran.size}, without it {rest.size}")
        else:
            d = ImageChops.difference(ran, rest).convert("L").point(lambda v: 255 if v > 8 else 0)
            off, total = d.histogram()[255], rest.size[0] * rest.size[1]
            if off > total * 0.0005:                                   # the two pictures come from two loads: taken again, from fresh ones, before it is called a fault
                first, off = off, await once_more()
                if off > total * 0.0005: bad.append(f"1440: after its pass the drawing is not the still: {off} of {total} pixels off by more than 8 levels (and {first} the first time)")
                else: notes.append(f"the first two pictures differed by {first} px, two fresh ones do not")
            notes.append(f"rest = still ({off} of {total} px off)")
    await ctx.close()
    # 3. never under reduced motion; never on a phone (the drawing is not shown there)
    for w, h, touch, reduced, tag in ((1440, 900, False, True, "reduced motion"), (390, 844, True, False, "390")):
        ctx, pg = await open_page(b, "platform.html", w, h, touch=touch, reduced=reduced)
        await pg.evaluate(center, "#pipeline"); await pg.evaluate(center, PIPE)
        await pg.wait_for_timeout(lim(5000))
        st = await pg.evaluate(PIPE_STATE)
        if st["run"] or st["running"]: bad.append(f"{tag}: the pipeline acted: {st!r}")
        notes.append(f"{tag} still (drawing {st['box'][1]} px tall)")
        await ctx.close()
    assert not bad, "pipeline_once:\n  " + "\n  ".join(bad)
    print(f"pipeline_once: Platform §03 plays one pass when in view at 1440 and rests as its still; never twice, never after a keydown inside it, never under reduced motion or on a phone ({'; '.join(notes)})")

# ---- hc20 (integrate, standing in for tests; platform's optional pin): Platform §06's plate draws itself once on the
# site's reveal (platform.css, `#marketplace .will-reveal.is-in:not(.is-cut)`), then rests as its still; a roadmap never loops
MARKET = "#marketplace .sec-plate--market"
MARKET_STATE = r"""(() => { const f = document.querySelector('#marketplace .sec-plate--market'); if (!f) return null;
  const an = f.getAnimations({ subtree: true }).filter(a => a.animationName && a.playState === 'running');
  const by = {}; an.forEach(a => { by[a.animationName] = (by[a.animationName] || 0) + 1; });
  return { cls: f.className, running: an.length, by, recs: f.querySelectorAll('.hp-rec').length }; })()"""
# the moment the reveal lands: what the figure runs then (installed before the plate is reached)
MARKET_WATCH = r"""(() => { const f = document.querySelector('#marketplace .sec-plate--market'); window.__mk = null;
  const take = () => { const an = f.getAnimations({ subtree: true }).filter(a => a.animationName); const by = {};
    an.forEach(a => { by[a.animationName] = (by[a.animationName] || 0) + 1; });
    window.__mk = { cls: f.className, n: an.length, by, pops: new Set(an.filter(a => a.animationName === 'pl-pop').map(a => a.effect.target)).size,
      end: Math.round(Math.max(0, ...an.map(a => a.effect.getComputedTiming().endTime))) }; };
  if (f.classList.contains('is-in')) { take(); return; }
  const mo = new MutationObserver(() => { if (f.classList.contains('is-in')) { mo.disconnect(); take(); } });
  mo.observe(f, { attributes: true, attributeFilter: ['class'] }); })()"""
MARKET_NAMES = {"mk-wipe", "pl-in", "pl-fade", "pl-pop"}  # the streams wiped in, the layers closing, the fades, the records
MARKET_WHOLE_MS = 1400  # hc21 (HC21 4.2): the plate is whole within ~1.4 s of its reveal (a still that only arrives comes sooner than the plates that act)
MARKET_HALVES = r"""(() => [...document.querySelectorAll('#marketplace .sp-half svg')].map(s => s.getBoundingClientRect().height))()"""


def near_off(a, b, lv=8):
    """pixels of a that are more than lv levels (any channel) from every pixel of b within one pixel (a 3 x 3
    neighbourhood): the same drawing at another sub-pixel offset passes, a changed drawing does not"""
    from PIL import ImageChops, ImageFilter
    lo, hi = b.filter(ImageFilter.MinFilter(3)), b.filter(ImageFilter.MaxFilter(3))
    under = ImageChops.subtract(lo, a)   # how far a is under b's darkest neighbour (0 when not under)
    over = ImageChops.subtract(a, hi)    # how far a is over b's lightest neighbour
    d = ImageChops.lighter(under, over).convert("L").point(lambda v: 255 if v > lv else 0)
    return d.histogram()[255]


@check
async def market_draw_once(b):
    """hc20 (integrate, standing in for tests; platform's optional pin; the director's HC20 4.4, done by platform):
    Platform §06's plate (`#marketplace .sec-plate--market`, "Schematic · roadmap") draws itself once as it arrives, by the
    site's reveal, and never runs again. At 1440 x 900, scrolled to in half-screen steps as a visitor does, the moment the
    reveal lands it runs mk-wipe, pl-in, pl-fade and pl-pop (every one of its records pops; 40 animations in all at the
    time of writing); within 4 s nothing in it runs, and the plate then equals, pixel for pixel (no more than 0.05% of its
    pixels off by more than 8 levels), the same plate under reduced motion; after leaving the screen and coming back
    nothing runs. It never animates under reduced motion, on a deep link to #marketplace (the first screen) or after a
    jump to it (an in-page link: the reveal is .is-cut, nothing runs at the landing or 1.6 s after).
    hc21 (integrate, standing in for tests; the director's HC21 4.2 and platform's optional pin): the draw-in is whole within
    MARKET_WHOLE_MS of the reveal, read from its animations' own timing (the latest delay + duration, so a slow CPU cannot
    move it; .85 s at the time of writing, 2.15 s at hc20); and the plate's two halves are drawn in boxes of one height at
    1440 x 900 and 3840 x 2160 (the record line runs on across the join with no step: 0.57 px at 3840 at hc20).
    hc26r (integrate, standing in for tests; platform's request, PLAT-1): reduced motion now unpins Platform's hero scene,
    so §06 sits at another sub-pixel offset there (0.9% of the plate's pixels differ by anti-aliasing alone). The draw-in's
    rest is compared, pixel for pixel as before, with the still on the same layout: the motion page reached by a jump (the
    reveal cut, nothing runs); and that still with the reduced-motion plate, a pixel matching when it is within 8 levels
    of any pixel of the other within one device pixel (the same drawing, shifted by less than a pixel)."""
    import io
    from PIL import Image, ImageChops
    bad, notes = [], []
    lim = lambda ms: int(ms * max(1.0, MODE["throttle"]))
    center = "(s) => document.querySelector(s).scrollIntoView({block: 'center', behavior: 'instant'})"

    async def still(pg):
        await pg.evaluate(center, MARKET); await pg.wait_for_timeout(400)
        box = await pg.evaluate(BOX, MARKET)
        img = await pg.screenshot(clip={"x": box[0], "y": box[1], "width": box[2], "height": box[3]}, animations="disabled", timeout=60000)
        return Image.open(io.BytesIO(img)).convert("RGB")

    async def visit(pg):  # half-screen steps down to the plate, as platform hc20's film.py: the reveal fires, not a jump
        y = await pg.evaluate(f"document.querySelector('{MARKET}').getBoundingClientRect().top + scrollY - innerHeight * .25")
        cur = 0
        while cur < y:
            cur = min(y, cur + 450)
            await pg.evaluate(f"window.scrollTo({{top: {cur}, behavior: 'instant'}})"); await pg.wait_for_timeout(40)

    # 1. the still: the plate under reduced motion (nothing runs there)
    ctx, pg = await open_page(b, "platform.html", 1440, 900, reduced=True)
    ref = await still(pg)
    st = await pg.evaluate(MARKET_STATE)
    if st["running"]: bad.append(f"reduced motion: the plate runs {st['by']!r}")
    await ctx.close()
    # 2. the draw-in, once, to its rest
    rest = None
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    await pg.mouse.move(5, 450)
    await pg.evaluate(MARKET_WATCH)
    await visit(pg)
    if not await until(pg, "!!window.__mk", lim(4000), 50):
        bad.append(f"1440: the plate was not revealed within 4 s of reaching it: {await pg.evaluate(MARKET_STATE)!r}")
    else:
        mk = await pg.evaluate("window.__mk")
        if "is-cut" in mk["cls"]: bad.append(f"1440: scrolling to the plate cut its entrance: {mk!r}")
        if not MARKET_NAMES <= set(mk["by"]): bad.append(f"1440: the draw-in did not play: {mk['by']!r}, expected {sorted(MARKET_NAMES)} among them")
        recs = (await pg.evaluate(MARKET_STATE))["recs"]
        if not recs or mk["pops"] != recs: bad.append(f"1440: {mk['pops']} of the plate's {recs} records popped")
        if not 0 < mk["end"] <= MARKET_WHOLE_MS: bad.append(f"1440: the draw-in is whole {mk['end']} ms after the reveal (at most {MARKET_WHOLE_MS})")
        notes.append(f"whole {mk['end']} ms after the reveal")
        if not await until(pg, f"(() => document.querySelector('{MARKET}').getAnimations({{ subtree: true }}).every(a => a.playState !== 'running'))()", lim(4000), 100):
            bad.append(f"1440: still running 4 s after the reveal: {await pg.evaluate(MARKET_STATE)!r}")
        else:
            rest = await still(pg)
            notes.append(f"1440 drew once ({mk['n']} animations: {', '.join(f'{k} {v}' for k, v in sorted(mk['by'].items()))})")
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(1200)
        await pg.evaluate(center, MARKET); await pg.wait_for_timeout(lim(2500))
        again = await pg.evaluate(MARKET_STATE)
        if again["running"]: bad.append(f"1440: the plate ran again after leaving the screen and coming back: {again!r}")
    await ctx.close()
    # 3. a deep link (the plate in the first screen) and a jump (an in-page link, as the chapter menu's): the still at once
    ctx, pg = await open_page(b, "platform.html#marketplace", 1440, 900)
    await pg.wait_for_timeout(300)
    st = await pg.evaluate(MARKET_STATE)
    if st["running"]: bad.append(f"deep link: the plate runs {st['by']!r}")
    await ctx.close()
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    await pg.mouse.move(5, 450)
    await pg.evaluate(MARKET_WATCH)
    await pg.evaluate("(() => { const a = document.createElement('a'); a.href = '#marketplace'; a.textContent = 'x'; document.body.appendChild(a); a.click(); a.remove(); })()")
    if not await until(pg, "!!window.__mk", lim(3000), 50): bad.append(f"jump: the plate was not revealed by the jump: {await pg.evaluate(MARKET_STATE)!r}")
    else:
        mk = await pg.evaluate("window.__mk")
        if "is-cut" not in mk["cls"]: bad.append(f"jump: the reveal was not cut: {mk!r}")
        if mk["n"]: bad.append(f"jump: the plate ran {mk['by']!r} at the landing")
        await pg.wait_for_timeout(1600)
        st = await pg.evaluate(MARKET_STATE)
        if st["running"]: bad.append(f"jump: the plate runs {st['by']!r} 1.6 s after the landing")
        cut = await still(pg)
        if rest is not None:
            if rest.size != cut.size: bad.append(f"1440: the plate after its draw-in is {rest.size}, after a jump {cut.size}")
            else:
                d = ImageChops.difference(cut, rest).convert("L").point(lambda v: 255 if v > 8 else 0)
                off, total = d.histogram()[255], cut.size[0] * cut.size[1]
                if off > total * 0.0005: bad.append(f"1440: after its draw-in the plate is not the still: {off} of {total} pixels off by more than 8 levels")
                notes.append(f"rest = still, {off} of {total} px off")
        if cut.size != ref.size: bad.append(f"1440: the still after a jump is {cut.size}, under reduced motion {ref.size}")
        else:
            # Two layouts, so the plate sits at two sub-pixel offsets and text is rasterized twice. Chromium on Windows
            # leaves 88 of 399,848 pixels off (10 Nov); CI's Linux font rasterizer leaves 417 (run 42782516694). 0.2% still
            # means the same drawing: a missing mark or label is thousands of pixels.
            off, total = near_off(cut, ref), cut.size[0] * cut.size[1]
            if off > total * 0.002: bad.append(f"1440: the still after a jump is not the reduced-motion plate: {off} of {total} pixels off by more than 8 levels within a pixel")
            notes.append(f"still = reduced-motion still within a pixel, {off} px off")
    await ctx.close()
    notes.append("reduced motion, deep link and jump: the still")
    # 4. one record line across the join: the two halves' boxes have one height (the same viewBox height, the same snap)
    for w, h in ((1440, 900), (3840, 2160)):
        ctx, pg = await open_page(b, "platform.html", w, h, reduced=True)
        await pg.evaluate(center, MARKET); await pg.wait_for_timeout(200)
        hs = await pg.evaluate(MARKET_HALVES)
        if len(hs) != 2 or abs(hs[0] - hs[1]) > 0.25: bad.append(f"{w}: the plate's halves are {hs} px tall (one height expected)")
        else: notes.append(f"{w}: halves {hs[0]:.1f} / {hs[1]:.1f} px")
        await ctx.close()
    assert not bad, "market_draw_once:\n  " + "\n  ".join(bad)
    print(f"market_draw_once: Platform §06 draws itself once as a visitor reaches it and rests as its still; never again, never under reduced motion, on a deep link or after a jump ({'; '.join(notes)})")

# ---- the desk on a phone: the walk happens in view; a restart keeps its morning; the strip counts every fill (LC-R2-2, LC-R2-6)
DESK = r"""(() => { const q = s => document.querySelector(s), t = s => ((q(s) || {}).textContent || '').replace(/\s+/g, ' ').trim(), num = s => +(t(s).replace(/[^\d]/g, '') || 0);
  const more = q('[data-gap-log] .dk-more'), N = more ? +(((more.textContent.match(/([\d,]+)/) || [0, '0'])[1]).replace(/,/g, '')) : 0;
  const lane = q('[data-gap-lane]'), r = lane ? lane.getBoundingClientRect() : null;
  return { time: t('[data-gap-time]'), state: t('[data-gap-state]'), recs: [...document.querySelectorAll('[data-gap-log] > li')].filter(li => !li.classList.contains('dk-more')).length, more: N,
    creates: num('[data-gap-creates]'), redeems: num('[data-gap-redeems]'), on: lane ? lane.dataset.on || '' : null, lane: r ? [Math.round(r.top), Math.round(r.bottom)] : null, vh: innerHeight }; })()"""
mins = lambda t: (lambda m: int(m[1]) * 60 + int(m[2]) if m else None)(re.search(r"(\d\d):(\d\d)", t or ""))


@check
async def desk_phone_follow(b):
    """the desk at 390x844 with touch, agents at the maximum and the threshold at its minimum: while 'Follow the next
    action' walks its gates, [data-gap-lane] stays inside the viewport once its scroll-in (during gate 01) has landed
    (LC-R2-2); the strip's records plus its '+N
    earlier records' equal Creates + Redeems (read while paused, and at 'Session complete'; LC-R2-6a); Follow pressed
    during 'Session complete' restarts the session at 11:00 ET or later with at least 3 records (LC-R2-6b)"""
    bad = []
    ctx, pg = await open_page(b, "lifecycles.html", 390, 844, touch=True)
    await pg.evaluate("document.querySelector('[data-gap]').scrollIntoView({block: 'start', behavior: 'instant'})")
    await pg.wait_for_timeout(800)
    await pg.evaluate("(() => { const n = document.querySelector('[data-gap-n]'), t = document.querySelector('[data-gap-thr]'); for (const [i, v] of [[n, n.max], [t, t.min]]) { i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); } })()")
    await pg.wait_for_timeout(1500)
    # (a) the walk, in view
    await pg.evaluate("document.querySelector('[data-gap-follow]').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(400)
    # v2x r3 (platform; r3-motion minor): with Follow centred, Pause lies under the bar and answers at its centre; the
    # desk's head keeps its height during a followed walk (the state no longer wraps Pause onto a third row)
    mo, head0 = await pg.evaluate(GAP_MOTION), await pg.evaluate(DESK_HEAD)
    if not (mo["inside"] and mo["hit"]): bad.append(f"lifecycles.html@390x844: with Follow centred, Pause is not under the bar inside the viewport or does not answer at its centre {mo}")
    await bounded(pg.locator("[data-gap-follow]").tap(), "a tap on Follow the next action", 60)
    walk, heads, t0 = [], set(), time.monotonic()
    while time.monotonic() - t0 < 40:
        d = await pg.evaluate(DESK)
        if d["on"]: walk.append(d); heads.add(await pg.evaluate(DESK_HEAD))
        if walk and d["state"] != "Following an action": break
        await pg.wait_for_timeout(150)
    if heads - {head0}: bad.append(f"lifecycles.html@390x844: the desk's head is {head0} px before the walk and {sorted(heads)} px during it (must not change)")
    if len(walk) < 3: bad.append(f"lifecycles.html@390x844: the follow walk was not seen ({len(walk)} samples with a lit gate in 40 s; state {d['state']!r})")
    # LC-R2-2 brings the lane in with a smooth scrollIntoView as the follow starts, during the walk's first gate (one
    # second): from gate 02 on, and at the last sample of gate 01, the lane is inside the viewport
    outside = lambda x: not x["lane"] or x["lane"][0] < 0 or x["lane"][1] > x["vh"]
    last1 = max((k for k, x in enumerate(walk) if x["on"] == "1"), default=None)
    out = [(x["on"], x["lane"]) for k, x in enumerate(walk) if outside(x) and (x["on"] != "1" or k == last1)]
    if out: bad.append(f"lifecycles.html@390x844: the lane is outside the viewport during the walk in {len(out)} of {len(walk)} samples (after its scroll-in), e.g. (gate, [top, bottom]) {out[:3]} (viewport 0-844)")
    # (c) the strip accounts for every fill: read while paused (the counters and the strip from the same instant)
    async def strip_vs_counts(when):
        await pg.evaluate("document.querySelector('[data-gap-motion]').click()"); await pg.wait_for_timeout(400)
        d = await pg.evaluate(DESK)
        await pg.evaluate("document.querySelector('[data-gap-motion]').click()")
        if d["recs"] + d["more"] != d["creates"] + d["redeems"]:
            bad.append(f"lifecycles.html@390x844 {when}: the strip holds {d['recs']} records + '+{d['more']}' while Creates + Redeems read {d['creates']} + {d['redeems']} ({d['time']})")
        return d
    await strip_vs_counts("after the walk")
    # to the end of the session
    done = await until(pg, "(document.querySelector('[data-gap-state]') || {}).textContent === 'Session complete'", 240000 if MODE["throttle"] > 1 else 150000, 150)
    if not done: bad.append(f"lifecycles.html@390x844: no 'Session complete' ({(await pg.evaluate(DESK))['time']})")
    else:
        d = await pg.evaluate(DESK)
        if d["recs"] + d["more"] != d["creates"] + d["redeems"]:
            bad.append(f"lifecycles.html@390x844 at 'Session complete': the strip holds {d['recs']} records + '+{d['more']}' while Creates + Redeems read {d['creates']} + {d['redeems']}")
        # (b) Follow during 'Session complete': the restarted session opens warm
        await pg.evaluate("document.querySelector('[data-gap-follow]').click()")
        first, t0 = None, time.monotonic()
        while time.monotonic() - t0 < 20:
            d = await pg.evaluate(DESK)
            if d["time"] and mins(d["time"]) is not None and mins(d["time"]) < 16 * 60: first = d; break
            await pg.wait_for_timeout(100)
        if not first: bad.append("lifecycles.html@390x844: Follow during 'Session complete' did not restart the session in 20 s")
        elif mins(first["time"]) < 11 * 60 or first["recs"] < 3:
            bad.append(f"lifecycles.html@390x844: Follow during 'Session complete' restarted the session at {first['time']} with {first['recs']} record(s) (>= 11:00 ET and >= 3 expected)")
    await ctx.close()
    assert not bad, "desk_phone_follow:\n  " + "\n  ".join(bad)
    print("desk_phone_follow: the walk stays in view at 390, the strip accounts for every fill, a restart opens warm")


# ---- long jumps on a phone: never a blank frame, an ink band or two readouts (NV-R2-2)
VT_REC = r"""(() => { const R = window.__vt = { f: [], on: true }; const root = document.documentElement;
  const pe = (n) => { try { const cs = getComputedStyle(root, n); return cs.display === 'none' ? 0 : +cs.opacity; } catch (e) { return -1; } };
  const f = () => { const anims = document.getAnimations().filter(a => a.effect && a.effect.pseudoElement && a.effect.pseudoElement.startsWith('::view-transition'));
    const names = [...new Set(anims.map(a => a.effect.pseudoElement))];
    const vt = anims.length > 0, nav = names.some(n => /site-nav/.test(n));
    R.f.push({ t: performance.timeOrigin + performance.now(), vt, old: vt && names.includes('::view-transition-old(site-nav)') ? pe('::view-transition-old(site-nav)') : (vt && nav ? pe('::view-transition-old(site-nav)') : 0),
      neu: vt && nav ? pe('::view-transition-new(site-nav)') : 1, jump: root.dataset.jump || '' });
    if (R.on && R.f.length < 900) requestAnimationFrame(f); }; requestAnimationFrame(f); })()"""


def frame_issues(png, bar_h):
    """for one screencast frame: (the lit share below the bar, the band: [first row, rows] of a run of at least 4
    full-width rows of the ink root #0B110F (+-2) below the bar in a frame that also shows a paper view, else None).
    The band sits between the bar and the paper on a jump up, and between the paper and the incoming sheet on a jump
    down (1a6b9fb: rows 724-844 at 390 for 280 ms on 01 -> 06), so both places count."""
    from PIL import Image, ImageChops
    import io
    im = Image.open(io.BytesIO(png)).convert("RGB")
    W, H = im.size
    below = im.crop((0, bar_h, W, H))
    luma = below.convert("L")
    lit = luma.point(lambda v: 255 if v > 64 else 0).histogram()[255] / max(1, below.size[0] * below.size[1])
    r_, g_, b_ = ImageChops.difference(below, Image.new("RGB", below.size, (11, 17, 15))).split()
    ink = ImageChops.lighter(ImageChops.lighter(r_, g_), b_).point(lambda v: 255 if v <= 2 else 0)
    ink_rows = [v >= 0.98 * 255 for v in ink.resize((1, below.size[1]), Image.BOX).tobytes()]
    paper = any(v >= 0.9 * 255 for v in luma.point(lambda v: 255 if v > 200 else 0).resize((1, below.size[1]), Image.BOX).tobytes())
    band, run = None, 0
    for y, full in enumerate(ink_rows + [False]):
        if full: run += 1; continue
        if run >= 4 and paper and band is None: band = [bar_h + y - run, run]
        run = 0
    return lit, band


@check
async def jump_touch(b):
    """at 390x844 with touch, every screencast frame of Back to top (from the footer) and of a chapter jump from 01 to 06
    on home: at least 2% lit pixels below the bar (no blank frame), no band (4+ full-width rows) of the ink root #0B110F
    beside a paper view (between the bar and the paper, or between the paper and the incoming sheet), and one chapter
    readout (never the old and the new bar both drawn) (NV-R2-2). v2x cut (1 Nov): phones have no readout pill; the menu
    toggle opens the sheet that holds Back to top and the chapters, so the tap that opens it is on the toggle"""
    bad, summary = [], []
    for case in ("top", "06"):
        ctx, pg = await open_page(b, "index.html", 390, 844, touch=True)
        cdp = await ctx.new_cdp_session(pg)
        if case == "top": await pg.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})")
        else: await pg.evaluate("(() => { const a = document.querySelectorAll('.nav-ch-list a')[0]; const el = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1))); window.scrollTo({top: el.getBoundingClientRect().top + scrollY, behavior: 'instant'}); })()")
        await pg.wait_for_timeout(1800)
        await bounded(pg.locator(".nav-toggle").tap(), "a tap on the menu toggle", 60); await pg.wait_for_timeout(700)
        bar_h = int(await pg.evaluate("Math.ceil((document.querySelector('header.nav') || document.querySelector('.nav')).getBoundingClientRect().bottom)"))
        frames = []
        def on(ev):
            frames.append((ev["metadata"].get("timestamp", 0) * 1000.0, ev["data"]))
            asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))
        cdp.on("Page.screencastFrame", on)
        await cdp.send("Page.startScreencast", {"format": "png", "maxWidth": 390, "maxHeight": 844, "everyNthFrame": 1})
        await pg.evaluate(VT_REC); await pg.wait_for_timeout(300)
        t_click = await pg.evaluate("performance.timeOrigin + performance.now()")
        target = ".nav-ch-top" if case == "top" else ".nav-ch-list a[href='#research']"
        if not await pg.locator(target).count(): bad.append(f"index.html@390x844 {case}: no {target}"); await ctx.close(); continue
        await bounded(pg.locator(target).first.tap(), f"a tap on {target}", 60)
        await pg.wait_for_timeout(2500 if MODE["throttle"] <= 1 else 6000)
        # Let a busy software compositor deliver its outstanding frames. Keep every sample and the three-frame minimum.
        for _ in range(40):
            if sum(t >= t_click for t, _ in frames) >= 3: break
            await pg.wait_for_timeout(100)
        await cdp.send("Page.stopScreencast")
        await pg.evaluate("window.__vt.on = false"); vt = (await pg.evaluate("window.__vt"))["f"]
        landed = await pg.evaluate("scrollY")
        if case == "top" and landed > 1: bad.append(f"Back to top landed at {landed}")
        if case == "06" and not await pg.evaluate("""(() => { const r = document.querySelector('#research[data-n="06"]').getBoundingClientRect();
            const h = document.querySelector('.nav').offsetHeight; return r.top <= h + 2 && r.bottom > h; })()"""):
            bad.append(f"chapter 06 missed Research at {landed}")
        await ctx.close()
        import base64
        shots = [(t, base64.b64decode(d)) for t, d in frames if t >= t_click - 50]
        name = "Back to top" if case == "top" else "chapter 01 -> 06"
        if len(shots) < 3: bad.append(f"index.html@390x844 {name}: only {len(shots)} screencast frames after the tap")
        dark, bands = [], []
        for t, png in shots:
            lit, band = frame_issues(png, bar_h)
            if lit < 0.02: dark.append((int(t - t_click), f"{lit * 100:.1f}%"))
            if band: bands.append((int(t - t_click), band))
        two = [(int(x["t"] - t_click), x["old"], x["neu"]) for x in vt if x["vt"] and x["old"] > 0.05 and x["neu"] > 0.05]
        if dark: bad.append(f"index.html@390x844 {name}: {len(dark)} of {len(shots)} frames have under 2% lit pixels below the bar, e.g. (ms, lit) {dark[:4]}")
        if bands: bad.append(f"index.html@390x844 {name}: {len(bands)} frames show a band of the ink root #0B110F beside a paper view, e.g. (ms, [first row, rows]) {bands[:4]}")
        if two: bad.append(f"index.html@390x844 {name}: the old and the new bar are both drawn in {len(two)} frames (two readouts), e.g. (ms, old opacity, new opacity) {two[:4]}")
        summary.append(f"{name}: {len(shots)} frames, landed at {landed}")
    assert not bad, "jump_touch:\n  " + "\n  ".join(bad)
    print(f"jump_touch: {'; '.join(summary)}; every frame lit, no ink band, one readout")


# ---- hc22 (integrate, standing in for tests): the type sizes on a first screen (EVOLVE "<= 4 type sizes on any screen",
# the director's HC22 4.1) and the footer that ends the page (HC22 4.2)
FIRST_SIZES = r"""(() => { const vh = innerHeight, vw = innerWidth, out = {};
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { const t = n.textContent.trim(); if (!t) continue; const el = n.parentElement; if (!el) continue;
    const r = el.getBoundingClientRect(); if (r.width <= 1 || r.height <= 1) continue;
    if (r.bottom - r.height / 2 < 0 || r.top + r.height / 2 > vh || r.right - r.width / 2 < 0 || r.left + r.width / 2 > vw) continue;
    if (el.closest('.sr-only, .visually-hidden, .skip, .skip-link, .nav-logo, .brand, script, style, noscript, template')) continue;
    let a = el, hid = false; while (a && a !== document.documentElement) { const c = getComputedStyle(a); if (+c.opacity < 0.05 || c.visibility === 'hidden' || c.display === 'none') { hid = true; break; } a = a.parentElement; }
    if (hid) continue;
    const k = (Math.round(parseFloat(getComputedStyle(el).fontSize) * 2) / 2).toFixed(1);
    (out[k] = out[k] || []).push(t.slice(0, 28)); }
  return out; })()"""
FIRST_SIZES_AT = (("index.html", 1440, 900, 1, False), ("index.html", 3840, 2160, 1, False), ("index.html", 1920, 1080, 2, False),
                  ("index.html", 1024, 768, 1, False), ("index.html", 768, 1024, 2, True), ("index.html", 390, 844, 3, True),
                  ("index.html", 320, 568, 2, True))


# The brass hall set these Home rules on 16 Dec 2026. Its schematic foot adds a size,
# and at 320 the smaller buttons can separate from the film caption.
def home_size_limit(w):
    return 6 if w == 320 else 5


@check
async def first_screen_sizes(b):
    """Count every visible size to the half pixel, including the bar and the room's foot."""
    bad, notes = [], []
    for path, w, h, dpr, touch in FIRST_SIZES_AT:
        ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch)
        if not touch: await pg.mouse.move(2, 2)
        await pg.wait_for_timeout(4500)
        sizes = await pg.evaluate(FIRST_SIZES)
        keys = sorted(sizes, key=lambda k: -float(k))
        if len(keys) > home_size_limit(w): bad.append(f"{path}@{w}x{h}: {len(keys)} type sizes on the first screen: " + "; ".join(f"{k} px {sizes[k][:3]}" for k in keys))
        notes.append(f"{w}x{h} {' / '.join(k.rstrip('0').rstrip('.') for k in keys)}")
        await ctx.close()
    assert not bad, "first_screen_sizes:\n  " + "\n  ".join(bad)
    print(f"first_screen_sizes: Home's first screen shows at most five sizes, six at 320 ({'; '.join(notes)} px)")


# ---- hc28 (integrate, standing in for tests; platform's request, the director's HC28 4.1 "extend first_screen_sizes to every
# main page"): the council's own probe (hc/hc28-director/type_sizes2.js): text in <main> under the bar that a reader sees
# (not hidden, faded out, clipped away by an inset clip-path, visually hidden or in an SVG), its size times any scaled ancestor
SCREEN_SIZES = r"""(() => { const out = {}, vw = innerWidth, vh = innerHeight, nav = document.querySelector('.nav'), bar = nav ? nav.getBoundingClientRect().bottom : 0;
  const vis = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) return false;
      // a box clipped away whole is not on the screen, whichever edge the clip comes from (17 Dec 2026, rooms: Proof's room
      // keeps its later stations in the pinned stage under inset(0 0 100%), a clip from the foot; before, only a clip from
      // the top or the right counted, and the first screen read as 11 sizes)
      const cp = cs.clipPath; if (cp && cp.startsWith('inset(')) { const r = e.getBoundingClientRect(), v = cp.slice(6, -1).split(/\s+round\s+/)[0].trim().split(/\s+/);
        const px = (s, d) => /%/.test(s) ? parseFloat(s) / 100 * d : (parseFloat(s) || 0), v1 = v[1] === undefined ? v[0] : v[1];
        const T = px(v[0], r.height), R = px(v1, r.width), B = px(v[2] === undefined ? v[0] : v[2], r.height), L = px(v[3] === undefined ? v1 : v[3], r.width);
        if (T + B >= Math.min(r.height - 1, r.height * .995) || L + R >= Math.min(r.width - 1, r.width * .995)) return false; } } return true; };
  const srOnly = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const c = getComputedStyle(e); if ((c.clip && c.clip !== 'auto') || (c.position === 'absolute' && parseFloat(c.width) <= 1.5 && c.overflow === 'hidden')) return true; } return false; };
  const w = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { if (!n.textContent.trim()) continue; const el = n.parentElement, r = el.getBoundingClientRect();
    if (el.closest('svg, .sr-only, .visually-hidden, noscript') || r.bottom < bar || r.top > vh || r.right < 0 || r.left > vw || r.width < 1 || !vis(el) || srOnly(el)) continue;
    let k = parseFloat(getComputedStyle(el).fontSize); for (let e = el; e; e = e.parentElement) { const sc = getComputedStyle(e).scale; if (sc && sc !== 'none') k *= parseFloat(sc); }
    k = (Math.round(k * 2) / 2).toFixed(1); (out[k] = out[k] || []).push(n.textContent.trim().slice(0, 18)); }
  return out; })()"""
MAIN_PAGES = ("index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "research.html", "company.html",
              "access.html", "blog/index.html")
# 17 Dec 2026 (rooms/lifecycles): the hero is the first screen of the page's room (section[data-room] .lr-first)
LC_STAGE = r"""(() => { const room = document.querySelector('[data-room]'); if (!room) return null;
  const q = s => room.querySelector(s), R = e => e.getBoundingClientRect(), fs = e => +parseFloat(getComputedStyle(e).fontSize).toFixed(2);
  const seen = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === 'none' || c.visibility === 'hidden' || +c.opacity === 0) return false; } return true; };
  const first = q('.lr-first'), foot = q('.lr-foot'), h2 = q('.lr-intro h2'), words = first ? [...first.querySelectorAll('h1, p')] : [], reg = sel => [...new Set([...room.querySelectorAll(sel)].map(fs))];
  return { vh: innerHeight, off: room.classList.contains('is-off'), top: first ? R(first).top + scrollY : null, h: first ? R(first).height : null,
    wordsB: words.length ? Math.max(...words.map(e => R(e).bottom)) : null, footT: foot && seen(foot) ? R(foot).top : null,
    s1: h2 ? R(h2).top + scrollY : null, s1seen: !!h2 && seen(h2),
    labs: { rail: reg('.lr-rail button'), nums: reg('.lr-beats .lr-n'), heads: reg('.lr-beats > li:not(.lr-bound) h3') } }; })()"""
EDGE_LINE = r"""(() => { const a = document.querySelector('.stack-scene #architecture'); if (!a) return null;
  const c = a.querySelector('.container'), cs = getComputedStyle(c), cr = c.getBoundingClientRect(), ar = a.getBoundingClientRect(), b = getComputedStyle(a, '::before');
  const t = document.createElement('i'); t.style.cssText = 'position:absolute;width:var(--hair);height:0'; a.appendChild(t); const hair = t.getBoundingClientRect().width; t.remove();
  return { content: b.content, l: parseFloat(b.left), r: parseFloat(b.right), h: parseFloat(b.height),
    cl: cr.left + parseFloat(cs.paddingLeft) - ar.left, cr: ar.right - (cr.right - parseFloat(cs.paddingRight)), hair }; })()"""


@check
async def page_type_sizes(b):
    """hc28 (integrate, standing in for tests; platform's request under the director's HC28 4.1; EVOLVE.md "at most 4 type
    sizes on any screen"): every main page, not Home alone. (1) The first screen of Home, Platform, Lifecycles, Proof, Trust,
    Research, Company, Access and the Blog index, at rest (the loader gone, the scripts run, 3 s; Home 4.5 s), shows text in
    <main> in at most four sizes (five for Home) at 1440 x 900 and, with touch, at 390 x 844 (the council's probe: SCREEN_SIZES). (2) Every
    half screen of Platform (its pinned scene included) and Lifecycles, top to foot, at 1440 x 900 and 390 x 844: at most four.
    (3) Facts the platform group pinned: the Lifecycles hero is a whole stage again (its foot 2.5rem above the first screen's
    foot, +-2 px, at 1440 x 900 and 390 x 844; at 390 x 844 §01's head starts below the fold), and its ring carries one label
    register (every gate numeral and label at one size: "01"-"06" at the label step, not 11 px mono under 14 px labels);
    17 Dec 2026 (rooms/lifecycles): the hero is the first screen of the page's room. The same facts, in its terms: the hero
    is a whole stage (its box is the first screen, top 0 and one screen high, +-2 px, at 1440 x 900 and 390 x 844, its words
    ending above its foot line; at 390 x 844 §01's head is not shown inside the first screen), and the room carries one
    label register (every gate numeral, on the rail and in the list, at one size; every gate name at one size).
    Platform's ink edge line (`#architecture::before`, pinned at 1440 x 900) ran the content's width (the container's
    content box, +-1 px each side) at two hairlines; 17 Dec 2026 (rooms/arch): that pinned scene left the page, and the
    check holds what stands in its place: §01 meets the room without a seam (no edge line, no top border; its ground is
    the room where the room runs, and the ink the room's still ends on where it does not). At hc28's review Lifecycles' first screen showed six sizes at 1440 and
    390 and three half screens five; the bar's own readout (the chapter numerals) is chrome, outside <main>, as in the
    council's probe."""
    bad, notes = [], []
    srt = lambda s: sorted(s, key=lambda k: -float(k))
    for w, h, touch in ((1440, 900, False), (390, 844, True)):
        firsts = []
        for path in MAIN_PAGES:
            ctx, pg = await open_page(b, path, w, h, touch=touch)
            if not touch: await pg.mouse.move(2, 2)
            await pg.wait_for_timeout(4500 if path == "index.html" else 3000)
            sz = await pg.evaluate(SCREEN_SIZES)
            if len(sz) > (home_size_limit(w) if path == "index.html" else 4): bad.append(f"{path}@{w}x{h}: {len(sz)} type sizes on the first screen: " + "; ".join(f"{k} px {sz[k][:3]}" for k in srt(sz)))
            firsts.append(f"{path.split('.')[0].split('/')[0]} {len(sz)}")
            if path == "lifecycles.html":
                st = await pg.evaluate(LC_STAGE)
                if not st or st["top"] is None or abs(st["top"]) > 2 or abs(st["h"] - st["vh"]) > 2: bad.append(f"{path}@{w}x{h}: the hero stands at {st and st['top']} and is {st and st['h']} high, not the whole first screen (0 and {st and st['vh']})")
                elif st["wordsB"] is None or st["wordsB"] > (st["footT"] if st["footT"] is not None else st["vh"]) + 0.5: bad.append(f"{path}@{w}x{h}: the hero's words end at {st['wordsB']}, under its foot line ({st['footT']}) or the first screen ({st['vh']})")
                if st and touch and (st["s1"] is None or (st["s1seen"] and st["s1"] < st["vh"])): bad.append(f"{path}@{w}x{h}: §01's head is shown at {st['s1']} (inside the first screen of {st['vh']})")
                labs = st["labs"] if st else {"rail": [], "nums": [], "heads": []}
                sizes = set(labs["rail"]) | set(labs["nums"])
                if len(sizes) != 1 or len(labs["heads"]) != 1: bad.append(f"{path}@{w}x{h}: the room's gate numerals (rail and list) in {len(sizes)} sizes and its gate names in {len(labs['heads'])}, not one register each: {labs}")
                else: notes.append(f"Lifecycles {w}: the hero is the first screen whole, gate numerals {sizes.pop()} px, gate names {labs['heads'][0]} px")
            if path == "platform.html" and not touch:
                # 17 Dec 2026 (rooms/arch): the pinned scene's ink edge line (#architecture::before, the content's width at two
                # hairlines) left with that scene. What stands where it stood is held instead: §01 meets the room without a
                # seam. No edge line and no top border; where the room runs §01 has no ground of its own (the room is its
                # ground), and where it does not (.is-off) §01's ground is the ink the room's still ends on
                await until(pg, ROOM_SETTLED, 15000)
                e = await pg.evaluate(ROOM_SEAM)
                if not e: bad.append(f"{path}@{w}x{h}: no room and §01 to read ([data-room-arch], #architecture)")
                else:
                    if e["before"] not in ("none", "normal") or e["bt"] > 0: bad.append(f"{path}@{w}x{h}: §01 draws an edge against the room (::before {e['before']}, top border {e['bt']} px)")
                    if e["off"] and (e["bg"] != "rgb(7,11,9)" or "rgb(7,11,9)" not in e["foot"]): bad.append(f"{path}@{w}x{h}: the room off: §01's ground {e['bg']} is not the ink the still ends on ({e['foot'][:80]})")
                    if not e["off"] and e["bg"] not in ("rgba(0,0,0,0)", "transparent"): bad.append(f"{path}@{w}x{h}: the room on: §01 has a ground of its own ({e['bg']}) over the room")
                    notes.append(f"Platform's §01 meets the room without a seam (room {'off' if e['off'] else 'on'})")
            await ctx.close()
        notes.append(f"first screens {w}: " + ", ".join(firsts))
        for path in ("platform.html", "lifecycles.html"):
            ctx, pg = await open_page(b, path, w, h, touch=touch)
            if not touch: await pg.mouse.move(2, 2)
            await pg.wait_for_timeout(2000)
            H = await pg.evaluate("document.documentElement.scrollHeight")
            y, n, worst = 0, 0, 0
            while y < H - h // 4:
                await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(700)
                sz = await pg.evaluate(SCREEN_SIZES); n += 1; worst = max(worst, len(sz))
                if len(sz) > 4: bad.append(f"{path}@{w}x{h} at {y / h:.1f} screens: {len(sz)} type sizes: " + "; ".join(f"{k} px {sz[k][:3]}" for k in srt(sz)))
                y += h // 2
            notes.append(f"{path.split('.')[0]} {w}: {n} half screens, at most {worst}")
            await ctx.close()
    assert not bad, "page_type_sizes:\n  " + "\n  ".join(bad[:24])
    print(f"page_type_sizes: every main page's first screen and every half screen of Platform and Lifecycles show at most four type sizes, five on Home ({'; '.join(notes)})")


FOOT_END = r"""(() => { const f = document.querySelector('footer.footer'), bt = f && f.querySelector('.bottom'); if (!f || !bt) return null;
  const R = e => e.getBoundingClientRect(), fb = R(f), bb = R(bt), cs = getComputedStyle(bt), fs = getComputedStyle(f), sy = scrollY;
  const under = [...f.querySelectorAll('*')].filter(e => !bt.contains(e) && !e.contains(bt)).map(e => [e, R(e)])
    .filter(([e, r]) => r.width > 0 && r.height > 0 && r.top >= bb.top - 0.5 && e.checkVisibility({ visibilityProperty: true }))  // a closed fold's content (the phones' Legal & disclosures) is not drawn
    .map(([e, r]) => (e.className || e.tagName).toString().slice(0, 40) + ' @' + Math.round(r.top + sy));
  const pseudo = ['::before', '::after'].filter(p => { const c = getComputedStyle(f, p); return c.content !== 'none' && c.content !== 'normal' && c.display !== 'none'; });
  return { doc: document.documentElement.scrollHeight, footBottom: Math.round((fb.bottom + sy) * 10) / 10, botBottom: Math.round((bb.bottom + sy) * 10) / 10,
    padBottom: parseFloat(cs.paddingBottom), padTop: parseFloat(fs.paddingTop), under, pseudo, wordmark: document.querySelectorAll('footer .wordmark, footer [data-word]').length }; })()"""


@check
async def footer_end(b):
    """hc22 (integrate, standing in for tests; the director's HC22 4.2, done by system: "the footer ends the page"): on Home,
    Proof, a research note and a blog post, at 1440 x 900, 3840 x 2160 and with touch at 390 x 844, scrolled to the foot:
    the page ends on the footer's bottom row (the copyright and the clocks): nothing in the footer is drawn at or below
    that row's top but the row itself (no ghost masthead or other decorative field, and no `[data-word]` wordmark element),
    the footer's own box ends with that row and the document with the footer (within 1 px), and the paper under the row
    is no more than the footer's top padding (within 1 px). Its links and disclosures are check_static's `footer` and
    verify_v9's `disclosures`."""
    bad, notes = [], []
    for path in ("index.html", "evidence.html", "research/09-lifecycle-01-ten-sessions.html", "blog/in-search-gen-ai-business-model.html"):
        for w, h, touch in ((1440, 900, False), (3840, 2160, False), (390, 844, True)):
            tag = f"{path}@{w}"
            ctx, pg = await open_page(b, path, w, h, touch=touch)
            await pg.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})"); await pg.wait_for_timeout(900)
            r = await pg.evaluate(FOOT_END)
            await ctx.close()
            if not r: bad.append(f"{tag}: no footer with a bottom row"); continue
            if r["wordmark"]: bad.append(f"{tag}: a wordmark element in the footer ({r['wordmark']})")
            if r["under"]: bad.append(f"{tag}: drawn at or under the footer's bottom row: {r['under'][:4]}")
            if r["pseudo"]: bad.append(f"{tag}: the footer draws {r['pseudo']}")
            if abs(r["footBottom"] - r["botBottom"]) > 1: bad.append(f"{tag}: the footer ends {r['footBottom'] - r['botBottom']:.1f} px under its bottom row")
            if abs(r["doc"] - r["footBottom"]) > 1: bad.append(f"{tag}: the page runs {r['doc'] - r['footBottom']:.1f} px past the footer")
            if r["padBottom"] > r["padTop"] + 1: bad.append(f"{tag}: {r['padBottom']:.0f} px of paper under the bottom row, more than the footer's top padding {r['padTop']:.0f}")
            if path == "index.html": notes.append(f"{w}: {r['padBottom']:.0f} px under the row (top {r['padTop']:.0f})")
    assert not bad, "footer_end:\n  " + "\n  ".join(bad)
    print(f"footer_end: on Home, Proof, a note and a post the page ends on the footer's bottom row, nothing drawn under it ({'; '.join(notes)})")


# ---- hc23 (integrate, standing in for tests): Inter's UI weight follows its ground (HC23 4.4), Lifecycles' line under the
# gates never empties once it has spoken (HC23 4.6), the Research index's phone strip (HC23 4.8)
UI_WEIGHT = r"""(() => { const out = [], sel = '.nav-links a, .btn, .link-arrow, .chain-more, .lt-more, .lt-btn, .instr-primary, .sw-follow, .desk-follow, .chain-try, .chain-restore, .chip b';
  const lum = c => { const m = (c.match(/[\d.]+/g) || []).slice(0, 3).map(v => { v = +v / 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return m.length < 3 ? null : .2126 * m[0] + .7152 * m[1] + .0722 * m[2]; };
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect(); if (r.width < 1 || r.height < 1 || r.bottom < 0 || r.top > innerHeight) continue;
    if (!el.checkVisibility({ visibilityProperty: true })) continue;
    const cs = getComputedStyle(el); if (!/IBM Plex Sans/.test(cs.fontFamily.split(',')[0])) continue;  // 16 Nov: the text face (was Inter)
    if (!(el.textContent || '').trim()) continue;
    const L = lum(cs.color); if (L === null || (L > .2 && L < .4)) continue;  // light text (paper) or dark text (ink); the accent between is neither
    out.push({ k: (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : el.tagName.toLowerCase()) + ' "' + el.textContent.trim().slice(0, 22) + '"',
      light: L >= .4, w: +cs.fontWeight }); }
  return out; })()"""
UI_WEIGHT_AT = (("index.html", 1440, 900, False), ("lifecycles.html", 1440, 900, False), ("trust.html", 1440, 900, False),
                ("access.html", 1440, 900, False), ("index.html", 390, 844, True), ("trust.html", 390, 844, True))


@check
async def ui_weight(b):
    """hc23 (integrate, standing in for tests; the director's HC23 4.4, done by system: light on dark blooms, so Inter UI
    text is set lighter where it is light): on Home, Lifecycles, Trust and Access at 1440 x 900 and on Home and Trust with
    touch at 390 x 844, walked a screen at a time from the top to the foot, every visible Inter control in the viewport (the
    bar's links, buttons, arrow links, the instruments' primaries and Follow, the ledgers' buttons and the chains' paper
    buttons, Home's and Trust's "Show all ... records", the chips' values) is 450 where its text is light (paper on ink, or
    on a fill of ink) and 500 where it is dark (ink on paper, or on a fill of paper); text in the accent is neither and not
    read. Before hc23 every one was 500 (the bar read semibold over the overture and regular on paper); its first run
    caught Trust's "Change a record" (a paper fill on the replay's ink) at 450 beside Home's at 500 (ledger.css's
    `.lt-btn` overrode the primary's weight). Print sets both to 500 (print_home)."""
    bad, seen = [], {"light": set(), "dark": set()}
    for path, w, h, touch in UI_WEIGHT_AT:
        ctx, pg = await open_page(b, path, w, h, touch=touch)
        if not touch: await pg.mouse.move(w - 2, h - 2)
        total = await pg.evaluate("document.documentElement.scrollHeight")
        y, steps = 0, 0
        while y < total and steps < 40:
            await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(450)
            # the bar's colour turns over .6 s (--dur-draw) and its weight turns at once, so a read while a colour is
            # still turning pairs the new weight with the old colour (CI run 43123160454: the bar's links "500 in light
            # text" one screen down Home, on a tree that passed twice). Read once no colour transition is running.
            await until(pg, "!document.getAnimations().some(a => a instanceof CSSTransition && /color/.test(a.transitionProperty))", 3000, 50)
            for e in await pg.evaluate(UI_WEIGHT):
                want = 450 if e["light"] else 500
                seen["light" if e["light"] else "dark"].add(e["k"].split(' "')[0])
                if e["w"] != want: bad.append(f"{path}@{w}: {e['k']} is {e['w']:g} in {'light text' if e['light'] else 'dark text'}, {want} expected")
            y += int(h * 0.9); steps += 1
            total = await pg.evaluate("document.documentElement.scrollHeight")
        await ctx.close()
    if not seen["light"] or not seen["dark"]: bad.append(f"too little seen to judge: light {sorted(seen['light'])}, dark {sorted(seen['dark'])}")
    bad = list(dict.fromkeys(bad))
    assert not bad, "ui_weight:\n  " + "\n  ".join(bad[:24])
    print(f"ui_weight: Inter controls are 450 in light text ({', '.join(sorted(seen['light']))}) and 500 in dark ({', '.join(sorted(seen['dark']))})")


SAY = r"""(() => { const d = document.querySelector('[data-gap]'), s = d && d.querySelector('[data-gap-say]'), l = d && d.querySelector('.desk-ledger'); if (!s || !l) return null;
  const live = [...s.children].filter(k => !k.classList.contains('is-out'));
  return { fol: d.classList.contains('is-following'), txt: live.map(k => k.textContent).join(' | ').trim(), n: s.children.length,
    led: Math.round((l.getBoundingClientRect().top + scrollY) * 2) / 2, h: Math.round(s.getBoundingClientRect().height * 2) / 2 }; })()"""


@check
async def desk_say(b):
    """hc23 (integrate, standing in for tests; the director's HC23 4.6, done by platform in gap.js): Lifecycles §03, the line
    under the gates ([data-gap-say]) through the desk's own act, with touch at 390 x 844 and at 1440 x 900: the desk scrolled
    in with its ledger in view and left alone, sampled every 80 ms for 30 s: the act is seen following (`.is-following`)
    and the line speaks; once it has spoken it is never empty again (a new line crossfades over the last; when the followed
    record leaves the strip the receipt stays, spent); and the slot keeps one height, so the ledger under it never moves.
    Before hc23 the slot emptied between steps (an 80 px hole between the stepper and the ledger at 390)."""
    bad, notes = [], []
    for w, h, dpr, touch in ((390, 844, 3, True), (1440, 900, 1, False)):
        ctx, pg = await open_page(b, "lifecycles.html", w, h, dpr=dpr, touch=touch)
        await pg.evaluate("document.querySelector('#desk').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(600)
        await pg.evaluate("(() => { const l = document.querySelector('.desk-ledger').getBoundingClientRect(); if (l.bottom > innerHeight) scrollBy(0, l.bottom - innerHeight + 40); })()")
        rows, t0 = [], time.monotonic()
        while time.monotonic() - t0 < 30:
            r = await pg.evaluate(SAY)
            if r: rows.append(r)
            await pg.wait_for_timeout(80)
        await ctx.close()
        tag = f"lifecycles.html@{w}x{h}"
        if not rows: bad.append(f"{tag}: no [data-gap-say] in the desk"); continue
        spoke = next((i for i, x in enumerate(rows) if x["txt"]), None)
        if not any(x["fol"] for x in rows): bad.append(f"{tag}: the desk's own act was not seen following in 30 s")
        if spoke is None: bad.append(f"{tag}: the line under the gates never spoke in 30 s"); continue
        empty = [i for i, x in enumerate(rows) if i > spoke and not x["txt"]]
        if empty: bad.append(f"{tag}: the line is empty in {len(empty)} of {len(rows) - spoke} samples after it first spoke (first at sample {empty[0]})")
        leds, hs = sorted({x["led"] for x in rows[spoke:]}), sorted({x["h"] for x in rows[spoke:]})
        if leds[-1] - leds[0] > 1: bad.append(f"{tag}: the ledger under the line moves as the line changes (its top at {leds[:6]} px)")
        lines = len({x["txt"] for x in rows if x["txt"]})
        notes.append(f"{w}: {lines} lines, slot {'/'.join(f'{v:g}' for v in hs)} px")
    assert not bad, "desk_say:\n  " + "\n  ".join(bad)
    print(f"desk_say: the line under the gates never empties once it has spoken, the ledger never moves ({'; '.join(notes)})")


ROWS = r"""(() => { const seen = e => !!e && e.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && e.getBoundingClientRect().height > 1;
  const rail = document.querySelector('.rs-rail'), over = [...document.querySelectorAll('.rr *')].filter(e => ['fixed', 'sticky'].includes(getComputedStyle(e).position) && seen(e) && !e.closest('.rr-stage') && e.getBoundingClientRect().height < innerHeight * .9).map(e => e.className);
  return { rail: seen(rail) && getComputedStyle(rail).display !== 'none', over, rows: [...document.querySelectorAll('.posts-list .post')].map(li => { const f = li.querySelector('.post-fig'), u = f && f.querySelector('use'), r = f ? f.getBoundingClientRect() : null, g = u ? u.getBoundingClientRect() : null, d = li.querySelector('.post-d'), h = li.querySelector('h3'), hr = h.getBoundingClientRect();
      return { n: li.querySelector('.post-n').textContent.trim(), fig: seen(f), drawn: !!g && getComputedStyle(f).strokeLinecap === 'square' && g.width > 12 && g.height > 4 && g.left >= r.left - 1 && g.right <= r.right + 1 && g.top >= r.top - 1 && g.bottom <= r.bottom + 1,
        clash: !!r && r.width > 0 && r.left < hr.right - .5 && r.right > hr.left + .5 && r.top < hr.bottom - .5 && r.bottom > hr.top + .5, d: d ? d.textContent.replace(/\s+/g, ' ').trim() : '', dseen: seen(d), href: li.querySelector('a').getAttribute('href'), live: (li.querySelector('.post-live') || {}).textContent || '' }; }) }; })()"""


@check
async def research_rows(b):
    """22 Dec 2026 (quality round; in place of research_strip, whose 56 px strip pinned to a phone's foot left the page):
    choosing a note. At 1440 x 900 and, with touch, at 600, 412, 390, 360 and 320 px every row of the Research index says
    what its note covers, in the note's own one-line description (its <meta name="description">'s words), and the one note
    that reports live sessions (09) is marked. Under 760 px each row carries its own drawing, whole inside its box and clear
    of the title, and nothing is pinned over the list. At 1024 x 768, with the third row pointed at: the figure's caption
    and its opener name that row's note, and where the room runs a press on the board's opener leads to that note's address.
    The opener is waited for until a reader could press it (drawn, in the window, the press lands on it); until 22 Dec 2026
    the check read the words 2.5 s after the scroll and pressed only if the board was there by then, and reported the press
    either way. Where the renderer cannot draw the room there is no board: a skip, said in the log."""
    bad, notes = [], []
    from html import unescape
    norm = lambda t: re.sub(r"\s+", " ", t.replace("\u00a0", " ").replace("\u2060", "")).strip()
    for w, h, dpr in ((1440, 900, 1), (600, 900, 2), (412, 915, 2.625), (390, 844, 3), (360, 780, 3), (320, 640, 2)):
        ctx, pg = await open_page(b, "research.html", w, h, dpr=dpr, touch=w < 700)
        for k in (0, 1, 0):                                                                          # both lists have come in (they fade in as they are reached)
            await pg.evaluate("(k) => document.querySelectorAll('.posts-list')[k].scrollIntoView({ block: 'start', behavior: 'instant' })", k); await pg.wait_for_timeout(1000)
        r = await pg.evaluate(ROWS); tag = f"research.html@{w}x{h}"
        if len(r["rows"]) != 10: bad.append(f"{tag}: {len(r['rows'])} rows (10 expected)")
        for x in r["rows"]:
            if not x["d"] or not x["dseen"]: bad.append(f"{tag} row {x['n']}: does not say what the note covers")
            if w < 760 and not (x["fig"] and x["drawn"]): bad.append(f"{tag} row {x['n']}: its drawing is {'cut or empty' if x['fig'] else 'not shown'}")
            if w < 760 and x["clash"]: bad.append(f"{tag} row {x['n']}: the drawing stands on the title")
            if w >= 760 and x["fig"]: bad.append(f"{tag} row {x['n']}: a row's own drawing beside the board (drawn twice)")
        if [x["n"] for x in r["rows"] if x["live"]] != ["09"]: bad.append(f"{tag}: the live-sessions mark is on {[x['n'] for x in r['rows'] if x['live']]} (09 only)")
        if w < 760 and (r["rail"] or r["over"]): bad.append(f"{tag}: something is pinned over the list: {r['over'] or ['.rs-rail']}")
        if w == 1440:
            for x in r["rows"]:
                m = re.search(r'<meta name="description" content="([^"]*)"', (SITE / x["href"]).read_text(encoding="utf-8"))
                if not m or norm(unescape(m[1])) != norm(x["d"]): bad.append(f"{tag} row {x['n']}: {x['d']!r} is not the note's own description")
        notes.append(str(w))
        await ctx.close()
    ctx, pg = await open_page(b, "research.html", 1024, 768)
    tag, slow, opened = "research.html@1024x768", max(1.0, MODE["throttle"]), "no board on this renderer, its opener not tried"
    assert await until(pg, f"({ROOM_UP})('.rr')", int(40000 * slow)), (tag, "the room neither started nor let go")
    board = room_ran(tag, await pg.evaluate("document.querySelector('.rr').matches('.is-live.is-on')"), "that the board's opener leads to the note it shows")
    row = pg.locator(".posts-list .post").nth(2)
    await row.evaluate("e => e.scrollIntoView({ block: 'center', behavior: 'instant' })")
    box = await row.locator("h3").bounding_box()
    await pg.mouse.move(box["x"] + 8, box["y"] + box["height"] / 2)
    want = await row.evaluate("e => ({ n: e.querySelector('.post-n').textContent, href: e.querySelector('a').getAttribute('href'), cap: e.dataset.capT })")
    says = """(() => { const c = document.querySelector('.posts-list .post.is-current'), t = document.querySelector('.rs-cap .figcap-t'), o = document.querySelector('.rs-open b'); return { row: c && c.querySelector('.post-n').textContent, cap: t && t.textContent, opener: o && o.textContent }; })()"""
    same = f"(() => {{ const q = {says}; return q.row === {json.dumps(want['n'])} && q.opener === q.row && q.cap === {json.dumps(want['cap'])}; }})()"
    if not await until(pg, same, patience(5000)): bad.append(f"{tag}: note {want['n']} is pointed at, and the board and its row disagree: {await pg.evaluate(says)}")
    elif board:
        # the point a reader would press, or null: the board sways with the camera, so it is pressed where it is, not waited for
        at = """(() => { const o = document.querySelector('.rs-open'), r = o.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2;
          return r.width > 40 && r.height > 16 && r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight && o.checkVisibility({ visibilityProperty: true, opacityProperty: true }) && o.contains(document.elementFromPoint(x, y)) ? [x, y] : null; })()"""
        o, end = await until(pg, at, patience(12000)), re.compile(r"/" + re.escape(want["href"].removesuffix(".html")) + r"(\.html)?$")
        if not o: bad.append(f"{tag}: the board's opener for note {want['n']} never came where a reader could press it: {await pg.evaluate('(() => { const o = document.querySelector(`.rs-open`), r = o.getBoundingClientRect(); return [document.querySelector(`.rr`).className, r.x, r.y, r.width, r.height].join(` `); })()')}")
        else:
            await pg.mouse.click(*o)
            try: await pg.wait_for_url(end, timeout=patience(15000), wait_until="commit")
            except Exception: bad.append(f"{tag}: the board shows note {want['n']} ({want['href']}); a press on its opener led to {pg.url}")
            opened = f"a press on its opener leads to {want['href']}"
    await ctx.close()
    assert not bad, "research_rows:\n  " + "\n  ".join(bad)
    print(f"research_rows: at {', '.join(notes)} px every note says what it covers, 09 is marked, phones carry each note's own drawing and pin nothing; at 1024 px the figure names the row pointed at (note {want['n']}): {opened}")


# ---- 22 Dec 2026: a note's list of parts takes the reader to the part, and says which one it is
# the list the window shows: the bar's menu, or the margin's from 961 px
NOTE_LIST = """(() => { const bar = document.querySelector('.note-bar').getClientRects().length > 0, a = [...document.querySelectorAll(bar ? '.note-bar li a' : '.toc a')]; return { bar, ids: a.map(x => x.hash.slice(1)), names: a.map(x => x.textContent.trim()) }; })()"""
# the part `id` after it was chosen: every line of its head answers at its own place (nothing lies over it), its top under
# whatever stands over the page, and what the list says is being read
PART_AT = r"""(id) => { const h = document.getElementById(id), b = document.querySelector('.note-bar'), g = document.createRange(), over = [document.querySelector('header.nav'), b].filter(e => e.getClientRects().length && /fixed|sticky/.test(getComputedStyle(e).position)); g.selectNodeContents(h);
  const lines = [...g.getClientRects()].filter(r => r.width > 1), hit = r => { const e = document.elementFromPoint(Math.min(innerWidth - 2, r.left + 6), r.top + r.height / 2); return !!e && (e === h || h.contains(e)); };
  const cur = [...document.querySelectorAll('.toc a')].findIndex(a => a.getAttribute('aria-current') === 'location'), at = document.querySelector('[data-note-at]').textContent;
  return { clear: lines.length > 0 && lines.every(hit), top: Math.round(h.getBoundingClientRect().top), under: Math.round(Math.max(0, ...over.map(e => e.getBoundingClientRect().bottom))), H: innerHeight, at, cur, open: b.open, here: location.hash === '#' + id }; }"""


@check
async def note_parts(b):
    """A research note's list of parts (22 Dec 2026: at 320 x 568 every part chosen in the new menu
    was named as the one before it; without JavaScript the open menu stayed over the part it had led to, at every size).
    With touch at 320 x 568 and 390 x 844, with and without JavaScript, all ten notes: a part is chosen in the menu, every
    part of the two longest notes and the first and last of the others. The whole head of the part must be on screen under
    everything that stands over the page; with JavaScript the menu is closed and the bar reads "6 of 8: <the part>". The
    same for a phone held sideways (844 x 390), and where a short part ends high in a tall window (960 x 1400 with the menu,
    1440 x 2000 with the list in the margin, whose marked row is the part chosen). By keyboard, Tab out of the open menu
    closes it, so the link it reaches is not under it. And with research.js still on its way: a part chosen then stays
    uncovered when the script comes."""
    bad, done = [], [0]
    files = sorted(f.stem for f in (SITE / "research").glob("*.html"))
    async def choose(pg, tag, i, js):
        lst = await pg.evaluate(NOTE_LIST); ids, names = lst["ids"], lst["names"]
        if lst["bar"] and not await pg.evaluate("document.querySelector('.note-bar').open"): await pg.locator(".note-bar > summary").click()
        await pg.locator(".note-bar li a" if lst["bar"] else ".toc a").nth(i).click()
        said = f"{i + 1} of {len(ids)}: {names[i]}"
        fine = lambda r: r["clear"] and r["top"] >= r["under"] and r["here"] and (not js or (not r["open"] and r["cur"] == i and r["at"] == said))
        end = time.monotonic() + patience(3000) / 1000
        while not fine(r := await pg.evaluate(PART_AT, ids[i])) and time.monotonic() < end: await pg.wait_for_timeout(60)
        done[0] += 1
        why = [w for w, no in ((f"it is covered (its top at {r['top']}, {r['under']} px of the {r['H']} px window are taken)", not r["clear"] or r["top"] < r["under"]), ("the address is not the part's", not r["here"]),
                               ("the menu is still open", js and r["open"]), (f"the page says {r['at']!r}, row {r['cur'] + 1} of the margin's list", js and (r["cur"] != i or r["at"] != said))) if no]
        if why: bad.append(f"{tag}: part {i + 1} of {len(ids)} chosen: {'; '.join(why)}")
    async def one(note, w, h, js, every=False):
        tag = f"research/{note[:2]}@{w}x{h}{'' if js else ' no JavaScript'}"
        ctx, pg = await open_page(b, f"research/{note}.html", w, h, touch=w < 1000, reduced=True, js=js)
        if js and not await until(pg, HOME_ENGINES, patience(15000)): bad.append(f"{tag}: the page's scripts did not all run")
        n = len((await pg.evaluate(NOTE_LIST))["ids"])
        if n < 2: bad.append(f"{tag}: its list has {n} parts")
        for i in range(n) if every or n >= 6 else (0, n - 1): await choose(pg, tag, i, js)
        await ctx.close()
        return n
    sizes = {}
    async def phone(note, w, h, js): sizes[note] = await one(note, w, h, js)
    jobs = [lambda a=(f, w, h, js): phone(*a) for w, h in ((320, 568), (390, 844)) for js in (True, False) for f in files]
    long = files[1]
    jobs += [lambda a=a: one(*a, True) for a in ((long, 844, 390, True), (files[6], 960, 1400, True), (files[9], 960, 1400, True), (files[6], 1440, 2000, True), (files[9], 1440, 2000, True))]
    async def keys():
        ctx, pg = await open_page(b, f"research/{long}.html", 320, 568, touch=True, reduced=True)
        assert await until(pg, HOME_ENGINES, patience(15000)), f"research/{long[:2]}@320x568: the page's scripts did not all run"
        await pg.focus(".note-bar > summary"); await pg.keyboard.press("Enter")
        opened, r = await pg.evaluate("document.querySelector('.note-bar').open"), None
        for _ in range(14):
            await pg.keyboard.press("Tab"); await pg.wait_for_timeout(80)
            r = await pg.evaluate("""(() => { const a = document.activeElement, r = a.getClientRects()[0], b = document.querySelector('.note-bar'), e = r && document.elementFromPoint(r.left + 6, r.top + r.height / 2); return { inMenu: b.contains(a), open: b.open, name: a.textContent.trim().slice(0, 40), top: r && Math.round(r.top), clear: !!e && (e === a || a.contains(e)) }; })()""")
            if not r["inMenu"]: break
        if not opened or r["inMenu"]: bad.append(f"research/{long[:2]}@320x568: the menu was not left by 14 Tabs (opened by Enter: {opened}; {r})")
        elif r["open"] or not r["clear"]: bad.append(f"research/{long[:2]}@320x568: Tab out of the open menu reaches {r['name']!r} under it ({r})")
        await ctx.close()
    async def late():
        tag, gate = f"research/{long[:2]}@320x568, research.js late", asyncio.Event()
        ctx = await b.new_context(viewport={"width": 320, "height": 568}, has_touch=True, is_mobile=True, reduced_motion="reduce"); pg = await ctx.new_page(); held = []
        async def hold(route, _request=None): held.append(1); await gate.wait(); await route.continue_()
        await pg.route("**/js/research.js*", hold)
        await pg.goto(f"{BASE}/research/{long}.html", wait_until="commit"); await pg.locator(".note-bar li a").first.wait_for(state="attached")
        for _ in range(100):
            if held: break
            await pg.wait_for_timeout(100)
        if not held: bad.append(f"{tag}: the script was never asked for, nothing was tested"); await ctx.close(); return
        await pg.locator(".note-bar > summary").click(); id = (await pg.evaluate(NOTE_LIST))["ids"][1]
        await pg.locator(".note-bar li a").nth(1).click(); await pg.wait_for_timeout(400)
        r0 = await pg.evaluate(PART_AT, id); gate.set()
        came = await until(pg, "document.querySelector('.toc a[aria-current]') !== null", patience(10000)); await pg.wait_for_timeout(200)
        r1 = await pg.evaluate(PART_AT, id)
        if not came or not r0["clear"] or not r1["clear"]: bad.append(f"{tag}: part 2 is {'clear' if r0['clear'] else 'covered'} before the script and {'clear' if r1['clear'] else 'covered'} after it came ({came}): {r1}")
        await pg.evaluate("document.querySelector('.note-bar').scrollIntoView({ block: 'center', behavior: 'instant' })")
        await pg.locator(".note-bar > summary").click()
        if not await until(pg, "getComputedStyle(document.querySelector('.note-bar')).position === 'sticky' && !document.querySelector('.note-bar').open", patience(3000)): bad.append(f"{tag}: the list, closed by hand, does not become the bar that stays")
        await ctx.close()
    await side_by_side([lambda j=j: gathered(bad, "note_parts", j) for j in [*jobs, keys, late]])
    assert not bad, f"note_parts: {len(bad)} faults:\n  " + "\n  ".join(sorted(bad)[:24])
    print(f"note_parts: {done[0]} parts chosen in {len(files)} notes ({', '.join(f'{k[:2]}: {v}' for k, v in sorted(sizes.items()))} parts) at 320x568 and 390x844 with and without JavaScript, 844x390, 960x1400 and 1440x2000: each is on screen, uncovered, and named; Tab closes the menu it leaves; a part chosen before research.js came stays uncovered")


# ---- hc24 (integrate, standing in for tests): the close on the H1 step, its globe on Home only (HC24 4.1, 4.2: system);
# the overture's record row lands whole on paper (HC24 8: home); Lifecycles' desk in source order (HC24 4.7: platform)
CLOSE_PAGES = ["index.html", "platform.html", "lifecycles.html", "evidence.html", "trust.html", "research.html", "company.html", "blog/index.html"]
CLOSE = r"""(() => { const band = document.querySelector('main .cta-band'), h = band && band.querySelector('h2'); if (!h) return null;
  let p = document.getElementById('__vhero');
  if (!p) { p = document.createElement('i'); p.id = '__vhero'; p.setAttribute('aria-hidden', 'true'); const ps = p.style;
    ps.position = 'absolute'; ps.left = ps.top = '0'; ps.fontSize = 'var(--fs-hero)'; ps.visibility = 'hidden'; ps.pointerEvents = 'none'; document.body.appendChild(p); }
  const c = h.closest('.container') || band, cs = getComputedStyle(c), cr = c.getBoundingClientRect();
  const l = cr.left + parseFloat(cs.paddingLeft), r = cr.right - parseFloat(cs.paddingRight);
  const rg = document.createRange(); rg.selectNodeContents(h);
  const over = [...rg.getClientRects()].filter(x => x.width > 1).reduce((m, x) => Math.max(m, l - x.left, x.right - r), -1e9);
  const heads = [...document.querySelectorAll('main h2')].filter(x => !band.contains(x) && !x.closest('.story') && x.getBoundingClientRect().width > 0 && x.checkVisibility({ visibilityProperty: true }))
    .map(x => parseFloat(getComputedStyle(x).fontSize));
  const bar = document.querySelector('.nav'), gb = getComputedStyle(band, '::before'), bs = getComputedStyle(band), br = band.getBoundingClientRect();
  const els = [...band.querySelectorAll('.globe')].filter(g => getComputedStyle(g).display !== 'none' && g.getBoundingClientRect().width > 0).length;
  const bx = { l: parseFloat(gb.left), t: parseFloat(gb.top), w: parseFloat(gb.width), h: parseFloat(gb.height) };
  return { rem: parseFloat(getComputedStyle(document.documentElement).fontSize), fs: parseFloat(getComputedStyle(h).fontSize), hero: parseFloat(getComputedStyle(p).fontSize), over, head: Math.max(0, ...heads),
    els, img: (gb.backgroundImage.match(/url\([^)]*\)/g) || []).map(u => u.replace(/^url\(["']?|["']?\)$/g, '').split('/').pop()), op: +gb.opacity,
    content: gb.content, z: gb.zIndex, bx, bw: br.width, bh: br.height, ov: bs.overflowX + ' ' + bs.overflowY, iso: bs.isolation,
    inn: !!band.querySelector('[data-reveal].is-in'),
    top: h.getBoundingClientRect().top, bar: bar ? bar.getBoundingClientRect().bottom : 0 }; })()"""
CLOSE_GLOBE_OK = "(() => { const b = document.querySelector('main .cta-band'); return !!b && !!b.querySelector('[data-reveal].is-in') && +getComputedStyle(b, '::before').opacity > .99; })()"


def close_globe_issues(tag, r, w):
    """hc29 (integrate, standing in for tests; system's request, the HC29 director's item 5): the globe behind every close,
    drawn by the band's own ::before (site.css), not by an element in the page"""
    bad, bx = [], r["bx"]
    if r["els"]: bad.append(f"{tag}: {r['els']} .globe element(s) shown in the close (the band's ::before draws the globe)")
    if r["img"] != ["globe-fine.svg"] or r["content"] in ("none", "normal"): bad.append(f"{tag}: the close's ::before draws {r['img']} (content {r['content']}), not the fine globe alone")
    if r["op"] < 0.99: bad.append(f"{tag}: the revealed close's globe at opacity {r['op']:.2f} (1)")
    if r["z"] != "-1" or r["iso"] != "isolate": bad.append(f"{tag}: the globe is not behind the copy (z-index {r['z']}, band isolation {r['iso']})")
    if "visible" in r["ov"]: bad.append(f"{tag}: the band does not clip its globe (overflow {r['ov']})")
    if not all(v == v for v in bx.values()): bad.append(f"{tag}: the globe's box is not resolved ({bx})"); return bad
    vis_w = max(0.0, min(r["bw"], bx["l"] + bx["w"]) - max(0.0, bx["l"])); vis_h = max(0.0, min(r["bh"], bx["t"] + bx["h"]) - max(0.0, bx["t"]))
    if bx["l"] < r["bw"] / 2 - 1: bad.append(f"{tag}: the globe starts at {bx['l']:.0f} px, left of the band's middle ({r['bw'] / 2:.0f}): it composes the right half")
    if vis_w < 0.75 * bx["w"] or vis_h < 0.5 * bx["h"]: bad.append(f"{tag}: {vis_w:.0f} x {vis_h:.0f} px of the {bx['w']:.0f} px globe inside the band (3/4 of its width, half its height)")
    if w >= 1440 and bx["w"] < r["bw"] / 3 - 0.5: bad.append(f"{tag}: the globe is {bx['w']:.0f} px wide, under a third of the band ({r['bw']:.0f})")
    return bad


@check
async def close_step(b):
    """hc24 (integrate, standing in for tests; the director's HC24 4.1 and 4.2, done by system): every page ends on its
    close set at the H1 step, the page's last word, and only Home's close keeps the cropped globe. On the eight pages with
    a close, at 3840 x 2160, 1440 x 900, 1024 x 768, 768 x 1024 and with touch at 390 x 844 and 320 x 640: the close's
    head (`.cta-band h2`) is the system's H1 step (`--fs-hero`, 0.5 px) from 396 px up except wide Home, and under it no larger than that
    and no smaller than 36 px (10.5vw keeps its phrases in the column); it is never smaller than any chapter head on its
    page; no line of it passes its column (1 px); Home's band draws its globe and no other band has one (check_static
    close_globe pins the markup); and at 1440 x 900 and 3840 x 2160 with the page at its end the head stands clear of the
    bar. Before hc24 the close was the chapter heads' 60 px step (at 1440) beside the same globe on all eight pages.
    hc29 (integrate, standing in for tests; system's request, the HC29 director's item 5: "give all seven closes one
    composition", the globe behind every close, reversing HC24 4.2): the globe clause now reads, on all eight pages at the
    six sizes: no `.globe` element in the band is shown; the band's own ::before draws `globe-fine.svg` and nothing else,
    behind the copy (z-index -1 in an isolated band that clips it), at opacity 1 once the close has revealed (its
    `[data-reveal]` .is-in), standing in the band's right half (its left edge at or right of the middle), at least 3/4 of
    its width and half its height inside the band, and from 1440 up at least a third of the band's width (it composes the
    right half at 4K: 1,440 px of 3,840); before the close reveals, with JavaScript, it asks for no image (the globe waits
    for the close: no request in the first paint's graph); without JavaScript it is drawn at once (1440, Home and
    Research). Everything else is unchanged."""
    bad, notes = [], []
    for w, h, dpr, touch in ((3840, 2160, 1, False), (1440, 900, 1, False), (1024, 768, 1, False), (768, 1024, 2, False), (390, 844, 3, True), (320, 640, 2, True)):
        for path in CLOSE_PAGES:
            tag = f"{path}@{w}x{h}"
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch)
            r0 = await pg.evaluate(CLOSE)
            if r0 and not r0["inn"] and r0["img"]: bad.append(f"{tag}: before the close reveals its ::before already asks for {r0['img']} (the globe waits for the close)")
            await pg.evaluate("(() => { const c = document.querySelector('main .cta-band'); if (c) c.scrollIntoView({block: 'center', behavior: 'instant'}); })()")
            await pg.wait_for_timeout(400)
            await until(pg, CLOSE_GLOBE_OK, 3000)
            r = await pg.evaluate(CLOSE)
            if not r: bad.append(f"{tag}: no close (.cta-band h2)"); await ctx.close(); continue
            # The brass hall set a larger Home close at 960px and up on 16 Dec 2026.
            if path == "index.html" and w >= 960:
                want = min(6.5 * r["rem"], max(3.5 * r["rem"], .066 * w))
                if abs(r["fs"] - want) > .5: bad.append(f"{tag}: Home close {r['fs']:.1f}px, expected {want:.1f}px")
            elif w >= 396 and abs(r["fs"] - r["hero"]) > 0.5: bad.append(f"{tag}: the close's head is {r['fs']:.1f} px, the H1 step (--fs-hero) {r['hero']:.1f}")
            if w < 396 and not (36 - 0.5 <= r["fs"] <= r["hero"] + 0.5): bad.append(f"{tag}: the close's head is {r['fs']:.1f} px, not between 36 and the H1 step {r['hero']:.1f}")
            if r["fs"] < r["head"] - 0.5: bad.append(f"{tag}: the close's head ({r['fs']:.1f} px) is smaller than a chapter head ({r['head']:.1f})")
            if r["over"] > 1: bad.append(f"{tag}: a line of the close's head passes its column by {r['over']:.1f} px")
            bad += close_globe_issues(tag, r, w)
            if (w, h) in ((1440, 900), (3840, 2160)):
                await pg.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})"); await pg.wait_for_timeout(700)
                e = await pg.evaluate(CLOSE)
                if e and e["top"] < e["bar"] - 0.5: bad.append(f"{tag}: at the page's end the close's head is {e['bar'] - e['top']:.1f} px under the bar")
            if path == "evidence.html": notes.append(f"{w}: {r['fs']:.1f} px (chapters {r['head']:.1f}), globe {r['bx']['w']:.0f} px from {r['bx']['l']:.0f}")
            await ctx.close()
    for path in ("index.html", "research.html"):
        ctx, pg = await open_page(b, path, 1440, 900, js=False)
        await pg.evaluate("(() => { const c = document.querySelector('main .cta-band'); if (c) c.scrollIntoView({block: 'center', behavior: 'instant'}); })()")
        await pg.wait_for_timeout(300)
        r = await pg.evaluate(CLOSE)
        await ctx.close()
        if not r: bad.append(f"{path}@1440x900 no JS: no close"); continue
        if r["img"] != ["globe-fine.svg"] or r["op"] < 0.99: bad.append(f"{path}@1440x900 no JS: the close's globe is {r['img']} at opacity {r['op']:.2f} (drawn at once)")
        if r["els"]: bad.append(f"{path}@1440x900 no JS: {r['els']} .globe element(s) shown in the close")
    assert not bad, "close_step:\n  " + "\n  ".join(bad[:24])
    print(f"close_step: eight closes on their specified steps, inside their columns, each with the fine globe behind it from the band's ::before, none before it reveals, at once without JS (Proof {'; '.join(notes)})")


# ---- hc30r (system; RETHINK-hc30 SYS-4, the director's HC30 item 9; EVOLVE "Owner, 8 Nov" motion conditions): the close
# closes the loop
CLOSE_LOOP = r"""(() => { const c = document.querySelector('main > .cta-band'); if (!c) return null; const r = c.getBoundingClientRect();
  const a = getComputedStyle(c, '::after'), b = getComputedStyle(c, '::before');
  const an = c.getAnimations({ subtree: true }).map(x => ({ n: x.animationName || '', pe: (x.effect && x.effect.pseudoElement) || '', st: x.playState, d: x.effect ? x.effect.getComputedTiming().duration : 0,
    it: x.effect ? String(x.effect.getComputedTiming().iterations) : '', tl: x.timeline === document.timeline ? 'time' : 'view' }));
  const m = /matrix\(([^)]+)\)/.exec(a.transform), gw = parseFloat(b.width), gy = parseFloat(b.bottom), br = { l: parseFloat(b.left), t: parseFloat(b.top) };
  return { top: r.top, h: r.height, H: innerHeight, p: +getComputedStyle(c).getPropertyValue('--scene-p'), whole: c.classList.contains('is-whole'), off: c.classList.contains('is-offscreen'),
    inn: !!c.querySelector('[data-reveal].is-in'), mask: b.maskImage || b.webkitMaskImage || 'none', comp: b.maskComposite || '', bead: a.content === 'none' || a.content === 'normal' ? null : { op: +a.opacity, w: parseFloat(a.width), bg: a.backgroundColor,
      at: m ? [+m[1].split(',')[4], +m[1].split(',')[5]] : [0, 0], c: [parseFloat(a.left) + parseFloat(a.marginLeft) + parseFloat(a.width) / 2 - br.l, parseFloat(a.top) + parseFloat(a.marginTop) + parseFloat(a.height) / 2 - br.t] }, gw, gy, an,
    end: Math.round(document.documentElement.scrollHeight - innerHeight - scrollY) }; })()"""


@check
async def close_loop(b):
    """hc30r (system; RETHINK-hc30 SYS-4, the director's HC30 item 9): every page ended on a still. On Proof and the blog
    index at 1440 x 900 and with touch at 390 x 844, with motion: before the close is on screen its ring is not drawn
    (--scene-p 0); as the band rises the ring is drawn round once with the scroll (--scene-p never falls while scrolling
    down), by a mask on the band's ::before (a conic gradient: the
    globe's own picture is untouched) with one green bead at its tip (the band's ::after: on the ring's ellipse, 104/240
    of the globe's width from its centre, within 3 px); when the ring is whole the band takes .is-whole, the scroll
    animation is gone, and the bead runs the ellipse on the clock (close-lap, 20 s, endless, a transform: nothing on the
    main thread); scrolling back up never un-draws it (drawn once); with the close off screen the lap is paused. Under
    reduced motion and without JavaScript: the whole ring, no mask, no bead, nothing animated.
    hc30r, third sitting (system): the ring is drawn while it stands on screen, not while it enters (on a phone the whole
    drawing happened in the last 55 px above the fold). The clause "whole by the time the whole band is in view" now
    reads: nothing is drawn before the ring's centre has crossed the foot of the screen (--scene-p under .02 there), and
    the ring is whole when its centre stands .45 of the globe's width above it (the band's foot `-bottom - .05 width` of
    the globe above the fold), which every page reaches before its end (at least 40 px of scroll left). The walk runs
    from the band's top at the fold to that point.
    18 Dec 2026 (rooms, fix/proof-close): every reading after a scroll is taken after the frames that draw it (two animation
    frames, as `drawn` says). --scene-p is a scroll-driven animation, and it moves only when the browser makes a frame.
    The check used to read it a fixed 120 ms after each scroll. Under software GL, Proof's room is still on screen above
    the band (its last 346 px at 390 x 844) and the CPU draws it a few times a second. The reading was then up to four
    steps old: on 18 Dec at 390 x 844, 0.378 for three steps and 0.716 for four. CI's run on 17 Dec failed with 0.83
    at 390, and on 18 Dec this branch failed with 0.90 at 1440. 1.5 s later at the same place the ring read 1.0 and
    .is-whole, and the screenshot showed it whole. With --gpu every step moved and the ring was whole at step 40, so the
    check misread a frame that had not been drawn yet; the ring was never cut. The positions, thresholds and every clause
    are unchanged."""
    bad, notes = [], []
    drawn = lambda pg: pg.evaluate("new Promise(r => { let n = 0; const f = () => ++n >= 2 ? r(true) : requestAnimationFrame(f); requestAnimationFrame(f); setTimeout(() => r(false), 15000); })")
    for path in ("evidence.html", "blog/index.html"):
        for w, h, dpr, touch in ((1440, 900, 1, False), (390, 844, 3, True)):
            tag = f"{path}@{w}x{h}"
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch)
            top = await pg.evaluate("(() => { const c = document.querySelector('main > .cta-band'); return c ? c.getBoundingClientRect().top + scrollY : null; })()")
            if top is None: bad.append(f"{tag}: no close"); await ctx.close(); continue
            bh = await pg.evaluate("document.querySelector('main > .cta-band').offsetHeight")
            await pg.evaluate(f"window.scrollTo({{top: {max(0, top - h - 40)}, behavior: 'instant'}})"); await pg.wait_for_timeout(500); await drawn(pg)
            r0 = await pg.evaluate(CLOSE_LOOP)
            if r0["p"] > 0.001 or r0["whole"]: bad.append(f"{tag}: before the close is on screen its ring reads --scene-p {r0['p']} (whole: {r0['whole']})")
            if "conic-gradient" not in r0["mask"]: bad.append(f"{tag}: the ring is not drawn by a mask on the band's ::before ({r0['mask'][:60]!r})")
            if not r0["bead"]: bad.append(f"{tag}: no bead (the band's ::after)")
            ps, seen_mid = [], None
            done = bh + (-r0["gy"] - r0["gw"] * .05)   # the band's foot this far above the fold: the ring's centre .45 of the globe's width up
            for k in range(0, 41):
                y = top - h + (done + 6) * k / 40
                await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(120); await drawn(pg)
                r = await pg.evaluate(CLOSE_LOOP); ps.append(r["p"])
                centre = r["H"] - (r["top"] + r["h"]) + r["gw"] / 2 + r["gy"]   # the ring's centre above the fold
                if centre < -2 and r["p"] > 0.02: bad.append(f"{tag}: the ring is part drawn (--scene-p {r['p']:.2f}) with its centre still {-centre:.0f} px under the fold")
                if k == 40 and r["end"] < 40: bad.append(f"{tag}: the ring is whole only {r['end']} px before the page's end")
                if r["bead"] and 0.15 < r["p"] < 0.85 and r["inn"] and not r["whole"]: seen_mid = r
            if any(q < p - 0.002 for p, q in zip(ps, ps[1:])): bad.append(f"{tag}: --scene-p falls while the band rises ({[round(p, 2) for p in ps]})")
            if ps[-1] < 0.999: bad.append(f"{tag}: with its centre .45 of the globe's width above the fold the ring is not whole (--scene-p {ps[-1]:.2f})")
            if not [p for p in ps if 0.02 < p < 0.98]: bad.append(f"{tag}: the ring is never part drawn on the way in ({[round(p, 2) for p in ps]}): it is not tied to the scroll")
            if seen_mid:
                bd, gw = seen_mid["bead"], seen_mid["gw"]
                dx, dy = bd["c"][0] + bd["at"][0] - gw / 2, bd["c"][1] + bd["at"][1] - gw / 2   # the bead from the globe's centre
                import math
                t = math.radians(4); u, v = dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t)   # into the ellipse's own axes (it is tilted -4 deg)
                off = abs(math.hypot(u / (gw * 104 / 240), v / (gw * 24 / 240)) - 1) * gw * 24 / 240
                if off > 3: bad.append(f"{tag}: at --scene-p {seen_mid['p']:.2f} the bead is {off:.1f} px off the ring's ellipse (at {dx:.0f}, {dy:.0f} from the globe's centre, globe {gw:.0f} px)")
                if bd["op"] < 0.99 or bd["bg"] != "rgb(79, 203, 147)": bad.append(f"{tag}: the bead at opacity {bd['op']:.2f}, {bd['bg']} (1, signal bright)")
            else: bad.append(f"{tag}: no step showed the bead on a part-drawn ring")
            await pg.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})"); await pg.wait_for_timeout(700); await drawn(pg)
            e = await pg.evaluate(CLOSE_LOOP)
            lap = [a for a in e["an"] if a["n"] == "close-lap"]
            if not e["whole"] or e["p"] < 0.999: bad.append(f"{tag}: at the page's end the ring is not whole (.is-whole {e['whole']}, --scene-p {e['p']})")
            if [a for a in e["an"] if a["n"] == "scene-p"]: bad.append(f"{tag}: once whole the band still runs its scroll animation")
            if not lap or lap[0]["pe"] != "::after" or lap[0]["st"] != "running" or abs(lap[0]["d"] - 20000) > 1 or lap[0]["it"] != "Infinity" or lap[0]["tl"] != "time":
                bad.append(f"{tag}: once whole the bead does not run its lap (close-lap on ::after, running, 20 s, endless): {lap or e['an']}")
            await pg.evaluate(f"window.scrollTo({{top: {top - h + bh * 0.5}, behavior: 'instant'}})"); await pg.wait_for_timeout(400); await drawn(pg)
            u = await pg.evaluate(CLOSE_LOOP)
            if not u["whole"] or u["p"] < 0.999: bad.append(f"{tag}: scrolling back up un-draws the ring (--scene-p {u['p']}): it is drawn once")
            await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(600); await drawn(pg)
            o = await pg.evaluate(CLOSE_LOOP)
            run = [a for a in o["an"] if a["n"] == "close-lap" and a["st"] == "running"]
            if run and o["off"]: bad.append(f"{tag}: with the close off screen its bead still runs")
            if path == "evidence.html": notes.append(f"{w}: drawn over {len([p for p in ps if 0 < p < 1])} of 41 steps")
            await ctx.close()
    for mode, kw in (("reduced motion", dict(reduced=True)), ("no JavaScript", dict(js=False))):
        ctx, pg = await open_page(b, "evidence.html", 1440, 900, **kw)
        await pg.evaluate("(() => { const c = document.querySelector('main > .cta-band'); c.scrollIntoView({block: 'center', behavior: 'instant'}); })()"); await pg.wait_for_timeout(900)
        r = await pg.evaluate(CLOSE_LOOP)
        await ctx.close()
        if r["bead"]: bad.append(f"evidence.html@1440x900, {mode}: a bead is drawn ({r['bead']})")
        if "conic-gradient" in r["mask"]: bad.append(f"evidence.html@1440x900, {mode}: the ring is masked")
        if r["an"]: bad.append(f"evidence.html@1440x900, {mode}: the close animates ({r['an'][:2]})")
        if abs(r["p"] - 1) > 0.001: bad.append(f"evidence.html@1440x900, {mode}: --scene-p {r['p']} (1: the whole ring)")
    assert not bad, "close_loop:\n  " + "\n  ".join(bad[:24])
    print(f"close_loop: the close's ring is drawn round once with the scroll, a bead at its tip, then the bead laps on the clock; drawn once, paused off screen, whole and still under reduced motion and without JavaScript (Proof {'; '.join(notes)})")


DESK_ORDER = r"""(() => { const d = document.querySelector('#desk .desk') || document.querySelector('.desk'); if (!d) return null;
  const R = s => { const e = d.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return { t: r.top, b: r.bottom, l: r.left, r: r.right }; };
  return { chart: R('.desk-chart'), side: R('.desk-side'), lane: R('.desk-lane'), ledger: R('.desk-ledger') }; })()"""


@check
async def desk_order(b):
    """hc24 (integrate, standing in for tests; the director's HC24 4.7, done by platform): Lifecycles' desk reads in source
    order where it stacks, so the controls follow the picture they move and the focus order is the screen's: with touch at
    390 x 844 and 320 x 640, and at 768 x 1024 and 960 x 1000, the chart, then the counters and sliders (`.desk-side`),
    then the lane, then the ledger, each wholly under the one before (1 px); at 1440 x 900 and with a phone held sideways
    (844 x 390, touch) the side column stands beside the chart. Before hc24 the sliders came before the chart on phones
    and after the ledger on tablets."""
    bad = []
    for w, h, dpr, touch, stacked in ((390, 844, 3, True, True), (320, 640, 2, True, True), (768, 1024, 2, False, True), (960, 1000, 1, False, True),
                                      (1440, 900, 1, False, False), (844, 390, 3, True, False)):
        tag = f"lifecycles.html@{w}x{h}"
        ctx, pg = await open_page(b, "lifecycles.html", w, h, dpr=dpr, touch=touch)
        await pg.evaluate("document.querySelector('#desk').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(500)
        r = await pg.evaluate(DESK_ORDER)
        await ctx.close()
        if not r or not all(r.values()): bad.append(f"{tag}: the desk's chart, side, lane or ledger is missing ({r})"); continue
        if stacked:
            seq = ["chart", "side", "lane", "ledger"]
            for a, z in zip(seq, seq[1:]):
                if r[z]["t"] < r[a]["b"] - 1: bad.append(f"{tag}: the {z} ({r[z]['t']:.0f}) is not under the {a} (ends {r[a]['b']:.0f})")
        else:
            c, s = r["chart"], r["side"]
            if not (s["l"] >= c["r"] - 1 and s["t"] < c["b"] and c["t"] < s["b"]): bad.append(f"{tag}: the side column is not beside the chart (chart {c}, side {s})")
    assert not bad, "desk_order:\n  " + "\n  ".join(bad)
    print("desk_order: the desk stacks chart, counters and sliders, lane, ledger on phones and tablets; the side beside the chart at 1440 and on a phone held sideways")


# ---- hc25 (integrate, standing in for tests): the lab's emergency halt at one width (HC25 5), the two scroll scenes
# (HC25 1, 2), the phone footer's Access row (HC25 8), the chapters' links under their heads and §04's one baseline (HC25 6, 7)
HALT_BAR = r"""(() => { const bar = document.querySelector('.swarm-bar'), b = document.querySelector('[data-sw-halt]'); if (!bar || !b) return null;
  const B = bar.getBoundingClientRect(), R = e => { const r = e.getBoundingClientRect(); return [r.left - B.left, r.top - B.top, r.width, r.height]; };
  const labs = [...bar.querySelectorAll('.swarm-controls label')].map(l => { const s = l.querySelector('span'), o = s && s.querySelector('output'), t = s && s.firstChild;
    if (!o || !t || t.nodeType !== 3) return null;
    const rg = document.createRange(); rg.selectNodeContents(t); const rs = [...rg.getClientRects()].filter(r => r.width > .5), last = rs[rs.length - 1], orr = o.getBoundingClientRect();
    const tops = [...o.getClientRects()].filter(r => r.width > .5).map(r => r.top).sort((x, y) => x - y);  // one rect per fragment ('· ' is its own): count lines
    return { name: t.textContent.trim(), boxes: tops.filter((v, i) => !i || v - tops[i - 1] > 2).length, under: !!last && orr.top >= last.bottom - 1,
             sep: getComputedStyle(o, '::before').content, input: R(l.querySelector('input')) }; });
  return { label: b.textContent.trim(), btn: R(b), labs }; })()"""


@check
async def halt_toggle(b):
    """hc25 (integrate, standing in for tests; the director's HC25 5, done by home and platform, the width in swarm.css):
    the lab's stop button names the product's emergency halt, as Platform §05's table and Trust's rail do, and toggling it
    moves nothing. On Home and Platform at 1440 x 900, 1280 x 800, 1101 x 800, 1024 x 768 and with touch at 390 x 844 and
    320 x 640: the button reads "Emergency halt"; pressed, it reads "Resume" and, pressed again, "Emergency halt"; its box
    and both sliders' boxes are the same in all three states (0.5 px). Each slider's value is one box (never split from its
    separator over two lines), and where it sits under its name it carries no "·" (no separator at a line's end). Before
    hc25 the button read "Halt", "Emergency halt" was 34 px wider than "Resume" (every toggle moved the sliders 17 px), and
    from 1101 to 1359 px "Agents in this model · 1.8k" broke after its "·"."""
    bad, notes = [], []
    for path in ("index.html", "platform.html"):
        for w, h, dpr, touch in ((1440, 900, 1, False), (1280, 800, 1, False), (1101, 800, 1, False), (1024, 768, 1, False), (390, 844, 3, True), (320, 640, 2, True)):
            tag = f"{path}@{w}x{h}"
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch, reduced=True)
            await pg.evaluate("document.querySelector('.swarm-bar').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(500)
            states = [await pg.evaluate(HALT_BAR)]
            for _ in range(2):
                if not states[-1]: break
                await pg.evaluate("document.querySelector('[data-sw-halt]').click()"); await pg.wait_for_timeout(350)
                states.append(await pg.evaluate(HALT_BAR))
            await ctx.close()
            if not all(states): bad.append(f"{tag}: no lab bar or halt button"); continue
            got = [s["label"] for s in states]
            if got != ["Emergency halt", "Resume", "Emergency halt"]: bad.append(f"{tag}: the button reads {got}, not Emergency halt / Resume / Emergency halt")
            a = states[0]
            for i, s in enumerate(states[1:], 1):
                d = max(abs(x - y) for x, y in zip(a["btn"], s["btn"]))
                if d > 0.5: bad.append(f"{tag}: toggle {i} moves or resizes the button by {d:.1f} px ({a['btn']} -> {s['btn']})")
                for la, ls in zip(a["labs"], s["labs"]):
                    if la and ls:
                        d = max(abs(x - y) for x, y in zip(la["input"], ls["input"]))
                        if d > 0.5: bad.append(f"{tag}: toggle {i} moves the slider '{la['name']}' by {d:.1f} px")
            for l in a["labs"]:
                if not l: bad.append(f"{tag}: a slider without its name and value"); continue
                if l["boxes"] != 1: bad.append(f"{tag}: '{l['name']}''s value (with its separator) is split over {l['boxes']} lines")
                if l["under"] and l["sep"] not in ("none", "normal"): bad.append(f"{tag}: '{l['name']}''s value sits under its name and still draws {l['sep']}")
            if w in (1440, 1101) and path == "index.html": notes.append(f"{w}: {a['btn'][2]:.0f} px, values {'under' if a['labs'][0]['under'] else 'beside'} their names")
    assert not bad, "halt_toggle:\n  " + "\n  ".join(bad[:24])
    print(f"halt_toggle: Emergency halt / Resume at one width on Home and Platform, nothing moves on a toggle, no '·' at a line's end ({'; '.join(notes)})")


# 17 Dec 2026 (rooms/arch): Platform's first screen and §01 are one pinned three.js room (the building in section;
# assets/js/room-arch.js). What a check reads of it: the stage, the room's station (window.__ra.stat().s: 0 the first
# screen, 1-4 layers 01-04, 5 the boundary, 6-9 layers 05-08, 10 the hand-over), the explorer's open layer
# and the still that stands in when the room does not run (.is-off: no WebGL, a software renderer, a short window).
# 17 Dec 2026 (integrate): named for its page. Security Architecture's room and the Home's (ROOM, below) each read
# their own room's state; under one name the later one answered for both once the branches met.
ARCH_ROOM = r"""(() => { const h = document.querySelector('[data-room-arch]'); if (!h) return null; const st = h.firstElementChild, r = h.getBoundingClientRect(), a = window.__ra && window.__ra.stat ? window.__ra.stat() : null;
  const q = s => h.querySelector(s), btns = [...h.querySelectorAll('#architecture .arch-layer')], img = q('.ra-view img'), h1 = q('h1').getBoundingClientRect(), arch = q('#architecture .arch'), cs = arch ? getComputedStyle(arch) : null;
  const hit = e => { if (!e) return false; const b = e.getBoundingClientRect(), t = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2); return !!t && (t === e || e.contains(t)); };
  const part = [...h.querySelectorAll('.ra-first *, #architecture *')].filter(el => !el.closest('svg') && [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden')
    .filter(el => { let o = 1; for (let e = el; e && e !== h; e = e.parentElement) o *= +getComputedStyle(e).opacity; return o > .02 && o < .98; }).map(el => el.textContent.trim().slice(0, 30));
  const open = btns.map((b, i) => b.getAttribute('aria-expanded') === 'true' ? i : -1).filter(i => i >= 0);
  return { off: h.classList.contains('is-off'), live: h.classList.contains('is-on'), a: r.top + scrollY, z: Math.ceil(r.top + scrollY + h.offsetHeight - document.documentElement.clientHeight), y: scrollY,
    pos: getComputedStyle(st).position, stTop: st.getBoundingClientRect().top, s: a ? a.s : null, frames: a ? a.frames : null, calm: a ? a.reduced : null, open, at: !!q('#architecture .arch-bound.ra-at'),
    panel: open.length === 1 ? (p => !!p && !p.hidden && p.getClientRects().length > 0 && p.textContent.trim().length > 0)(document.getElementById(btns[open[0]].getAttribute('aria-controls'))) : null,
    poster: !!img && img.complete && img.naturalWidth > 0, h1: [h1.top, h1.bottom], heroB: q('.ra-first').getBoundingClientRect().bottom, archT: q('#architecture').getBoundingClientRect().top,
    rows: btns.length, hitRows: btns.filter(hit).length, hitLink: hit(q('.ra-first a[href="#architecture"]')), part,
    frame: cs ? [cs.borderTopWidth, cs.borderTopColor, cs.borderTopLeftRadius] : ['?', '?', '?'],
    firstAnims: [q('.ra-view'), q('.ra-first')].reduce((n, e) => n + (e ? e.getAnimations({subtree: true}).filter(x => x.playState === 'running').length : 0), 0),
    act: document.activeElement ? [document.activeElement.className || document.activeElement.tagName, !!document.activeElement.closest('.ra-first'), !!document.activeElement.closest('#architecture')] : null,
    W: innerWidth, H: innerHeight }; })()"""
ROOM_SETTLED = "(() => { const h = document.querySelector('[data-room-arch]'); return !h || h.classList.contains('is-on') || h.classList.contains('is-off'); })()"
ROOM_SEAM = r"""(() => { const h = document.querySelector('[data-room-arch]'), a = document.querySelector('#architecture'); if (!h || !a) return null;
  const cs = getComputedStyle(a), b = getComputedStyle(a, '::before');
  return { off: h.classList.contains('is-off'), bt: parseFloat(cs.borderTopWidth), bg: cs.backgroundColor.replace(/\s+/g, ''), before: b.content,
    foot: getComputedStyle(h.querySelector('.ra-view'), '::after').backgroundImage.replace(/\s+/g, '') }; })()"""


async def room_to(pg, r, st, wait=1500):
    """the page scrolled to the room's station st (0-10), as a visitor's own scroll would; the room's reading once it has settled.
    The camera eases a step in every drawn frame, so on a busy machine it can still be on its way after `wait`: it gets
    a few seconds more, and the reading is then judged as it stands."""
    await pg.evaluate(f"window.scrollTo({{top: {round(r['a'] + (r['z'] - r['a']) * st / 10)}, behavior: 'instant'}})"); await pg.wait_for_timeout(wait)
    await until(pg, "(() => { const s = window.__ra && window.__ra.stat ? window.__ra.stat().s : null; return s === null || Math.abs(s - " + str(st) + ") < 0.02; })()", patience(5000))
    return await pg.evaluate(ARCH_ROOM)


STACK_SCENE = r"""(() => { const f = document.querySelector('[data-plate="stack"]'); if (!f) return null; const g = f.querySelector('.hp-s1');
  const C = e => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; };
  const pl = [...f.querySelectorAll('.pl')].map(x => x.querySelector('.hp-h')), n = [...f.querySelectorAll('.hp-lab--n')];
  return { p: g ? +getComputedStyle(g).getPropertyValue('--st-p') : null, dy: n.map((e, i) => pl[i] ? Math.abs(C(e) - C(pl[i])) : 99),
           anims: f.getAnimations({subtree: true}).length, scroll: f.getAnimations({subtree: true}).filter(a => a.timeline && a.timeline !== document.timeline).length,
           lay: pl.length, y: scrollY, H: innerHeight }; })()"""
COST_SCENE = r"""(() => { const fig = document.querySelector('#economics figure.cost'); if (!fig) return null;
  const rows = [...fig.querySelectorAll('.pf-ck > div')];
  const shown = e => { const cs = getComputedStyle(e), m = (cs.clipPath || '').match(/^inset\(([^)]*)\)/); let cut = 0;
    if (m) { const p = m[1].trim().split(/\s+/), rgt = p.length > 1 ? p[1] : p[0]; cut = /%$/.test(rgt) ? parseFloat(rgt) / 100 : parseFloat(rgt) / (e.getBoundingClientRect().width || 1); }
    return +cs.opacity * Math.max(0, 1 - cut); };
  return { top: fig.getBoundingClientRect().top + scrollY, H: innerHeight, dec: fig.classList.contains('is-dec') && !!fig.querySelector('.pf-ck'),
    rows: rows.map(d => { const r = d.getBoundingClientRect(), g = [...d.querySelectorAll('.cost-blk .is-gone, .cost-blk .is-rest')];
      const cover = i => { const s = getComputedStyle(i, '::before'); return s.content === 'none' ? 0 : +s.opacity; };
      const op = g.map(cover), all = [...d.querySelectorAll('.cost-blk .is-gone, .cost-blk .is-rest, .cost-blk .is-part')].map(cover), em = d.querySelector('.cost-db em');
      return { t: r.top, h: r.height, prog: (innerHeight - r.top) / (innerHeight + r.height), cp: +getComputedStyle(d).getPropertyValue('--scene-p'), out: g.length, max: op.length ? Math.max(...op) : 0, min: op.length ? Math.min(...op) : 0,
               // hc30r (PROOF-1): the drain steps. mid: units whose cover is neither there nor gone; on: units still covered; em: "Eliminated"
               // (how much of the word shows: its opacity times the part its clip leaves, 0 while it is clipped away)
               mid: all.filter(v => v > .02 && v < .98).length, on: op.filter(v => v >= .98).length, em: em ? shown(em) : null,
               anims: d.getAnimations().length }; }) }; })()"""


@check
async def scroll_scenes(b):
    """hc25 (integrate, standing in for tests; the director's HC25 1 and 2, done by platform and proof, under EVOLVE's
    "Owner, 8 Nov" motion conditions): the two scroll-linked scenes follow the page's own scroll and reduced motion turns
    them off completely. Platform's hero (1440 x 900, and with touch at 390 x 844): with motion its stack is exactly still
    at the top (--st-p 0), parted at 30% of a screen down (--st-p 1) with every layer numeral still on its layer (1.5 px),
    and still again back at the top; under reduced motion the plate runs no animation and stays at 0. Proof §02 (1440 x 900,
    and with touch at 390 x 844): with motion each row of the decomposed index arrives filled (--cp 0, every block the
    agentic stack drops drawn at full) while it enters the screen, and ends on the still picture (--cp 1, those blocks
    empty to outlines) once it has risen past the middle; under reduced motion each row is the still picture at once (--cp 1,
    nothing filled, no animation). Native scrolling drives both (window.scrollTo); check_static offscreen_pause pins their
    off-screen pause.
    hc26r (integrate, standing in for tests; platform's and proof's requests): Platform's hero is the first act of a
    pinned scene on windows of 1000 x 700 and up (stack_scene checks it there), so its hc25 parting is checked where it
    still runs on the page's own scroll: 960 x 900 and 390 x 844 (touch), with reduced motion also at 1440 x 900. Proof
    §02's rows are bare data-scene on the scene primitive (SYS-1): their progress is --scene-p (it was --cp), same range
    (cover 10% cover 40%), same pictures.
    hc29 (integrate, standing in for tests; home's request, the HC29 director's item 3: "one dataset, one picture"): Home
    §03 is now the same rows component (`figure.cost[data-cost-view="rows"]`, proof.js rows(), the same data-scene rows
    and range), so the Proof half runs on Home's #economics too, with the same pictures and the same reduced-motion still;
    on both pages the figure must be in its rows view (.is-dec with its key rows).
    hc30r (PROOF-1; integrate, standing in for tests, on proof's request; TESTS.md section 53): the rows are drawn on one
    grid of units and the drain steps: a unit is ink or hollow at every scroll offset, never a blend, and "Eliminated"
    arrives when its row has emptied. The rows' ranges are their own now (cover 12%-52%, 12%-46%, 9%-30%), so "risen" is
    read past the longest (53%; it was 41%). New, on both pages with motion: at 16 offsets from the first row entering to
    the last row risen, no unit's cover is between 0 and 1, the count of covered units never rises as the page goes down,
    and "Eliminated" is shown only on a row whose every unit is hollow; at the end every row that has the word shows it.
    17 Dec 2026 (rooms/arch): Platform's hero plate (the stack that parted on scroll, --st-p) left the page; its first
    screen and §01 are one pinned three.js room whose camera the page's scroll moves. Platform's half holds the same two
    things of the new scene, at 960 x 900, 1440 x 900 and 390 x 844 (touch), each with motion and reduced: the scene
    follows the page's own scroll (window.scrollTo to station 3 takes the room to station 3 with layer 03 open and its
    words shown, back to the top returns it to 0, the stage stuck at the top) and reduced motion turns the travel off
    (the stage and the words still follow, the room draws one still a station and nothing at rest). Where the room does
    not run (a software renderer such as CI's SwiftShader: .is-off) the first screen is its still: the poster loaded,
    nothing pinned, no animation in it, the first screen and §01 two blocks in order."""
    bad, notes = [], []
    for w, h, dpr, touch, rms in ((960, 900, 1, False, (False, True)), (1440, 900, 1, False, (False, True)), (390, 844, 3, True, (False, True))):
        for reduced in rms:
            tag = f"platform.html@{w}x{h}{' reduced' if reduced else ''}"
            ctx, pg = await open_page(b, "platform.html", w, h, dpr=dpr, touch=touch, reduced=reduced)
            assert await until(pg, ROOM_SETTLED, patience(20000)), (tag, "room neither drew nor stood down")
            await pg.wait_for_timeout(900)
            r0 = await pg.evaluate(ARCH_ROOM)
            if not r0: bad.append(f"{tag}: no room on the first screen ([data-room-arch])"); await ctx.close(); continue
            if not r0["poster"]: bad.append(f"{tag}: the first screen's still (the room's poster) did not load")
            if not room_ran(tag, not r0["off"], "that the room follows the page's scroll"):
                # no room on this renderer: the still and the words, nothing pinned, nothing following the scroll
                await pg.evaluate("window.scrollTo({top: Math.ceil(innerHeight * .3) + 2, behavior: 'instant'})"); await pg.wait_for_timeout(500)
                r1 = await pg.evaluate(ARCH_ROOM); await ctx.close()
                if r1["pos"] == "sticky": bad.append(f"{tag}: the room is off but its stage still pins")
                if r1["firstAnims"]: bad.append(f"{tag}: the room is off and the first screen runs {r1['firstAnims']} animation(s) (a still)")
                if r1["heroB"] > r1["archT"] + 1: bad.append(f"{tag}: the room is off: the first screen ends at {r1['heroB']:.0f}, under §01's top {r1['archT']:.0f} (two blocks in order)")
                notes.append(f"room {w}{' reduced' if reduced else ''}: off on this renderer, the still")
                continue
            r1 = await room_to(pg, r0, 3)
            if reduced:
                await wait_frames(pg, f"{tag} at station 3")
                r1 = await pg.evaluate(ARCH_ROOM)
            f1 = r1["frames"]; await pg.wait_for_timeout(600); r1b = await pg.evaluate(ARCH_ROOM)
            r2 = await room_to(pg, r0, 0)
            await ctx.close()
            if r1["pos"] != "sticky" or abs(r1["stTop"]) > 1: bad.append(f"{tag}: at station 3 the stage is {r1['pos']} at {r1['stTop']:.0f} px (stuck at the top)")
            if r1["open"] != [2] or not r1["panel"]: bad.append(f"{tag}: at station 3 (layer 03's floor) the explorer has {r1['open']} open, panel shown {r1['panel']} (layer 03, its words shown)")
            if reduced:
                if not r1["calm"]: bad.append(f"{tag}: the room does not know reduced motion")
                if r1["frames"] - r0["frames"] > 3: bad.append(f"{tag}: {r1['frames'] - r0['frames']} frames drawn from the first screen to station 3 under reduced motion (one still a station: no travel)")
                if r1b["frames"] != f1: bad.append(f"{tag}: the room draws at rest under reduced motion ({r1b['frames'] - f1} frames in .6 s)")
                notes.append(f"room {w} reduced: {r1['frames'] - r0['frames']} still(s) to station 3, none at rest")
                continue
            if abs(r0["s"]) > 0.03: bad.append(f"{tag}: at the top the room is at station {r0['s']:.3f} (0: the first screen)")
            if abs(r1["s"] - 3) > 0.05: bad.append(f"{tag}: scrolled to station 3 the room is at {r1['s']:.3f}")
            if abs(r2["s"]) > 0.05: bad.append(f"{tag}: back at the top the room is at station {r2['s']:.3f} (0)")
            if r1b["frames"] <= f1: bad.append(f"{tag}: with motion the room is not drawing at station 3 ({r1b['frames'] - f1} frames in .6 s)")
            notes.append(f"room {w}: {r0['s']:.2f} -> {r1['s']:.2f} -> {r2['s']:.2f}")
    for path, w, h, dpr, touch in (("evidence.html", 1440, 900, 1, False), ("evidence.html", 390, 844, 3, True), ("index.html", 1440, 900, 1, False), ("index.html", 390, 844, 3, True)):
        for reduced in (False, True):
            tag = f"{path}@{w}x{h}{' reduced' if reduced else ''}"
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch, reduced=reduced)
            if path == "evidence.html":   # 17 Dec 2026 (proof, the evidence room): where the room is pinned, its table plays this scene
                st = await proof_room_state(pg)
                if st:
                    more, note = await proof_room_cost(pg, tag, reduced, st)
                    bad += more; notes.append(note); await ctx.close(); continue
            await pg.evaluate("document.querySelector('#economics').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(1200)
            g = await pg.evaluate(COST_SCENE)
            if not g or not g["rows"]: bad.append(f"{tag}: no decomposed cost index (#economics .pf-ck > div)"); await ctx.close(); continue
            if not g["dec"]: bad.append(f"{tag}: the cost figure is not in its rows view (figure.cost.is-dec with .pf-ck)")
            # entering: the first row's top 2 px above the screen's foot; past the middle: the last row's top at 30% of the screen
            first = g["rows"][0]["t"] + (await pg.evaluate("scrollY"))
            last = g["rows"][-1]["t"] + (await pg.evaluate("scrollY"))
            y_in, y_out = first - h + 2, last - h * .3
            await pg.evaluate(f"window.scrollTo({{top: {y_in}, behavior: 'instant'}})"); await pg.wait_for_timeout(600)
            a = await pg.evaluate(COST_SCENE)
            steps = []
            if not reduced:
                # hc30r: the drain, offset by offset (the two ends are read below as before)
                for k in range(1, 16):
                    await pg.evaluate(f"window.scrollTo({{top: {y_in + (y_out - y_in) * k / 16}, behavior: 'instant'}})"); await pg.wait_for_timeout(250)
                    steps.append(await pg.evaluate(COST_SCENE))
            await pg.evaluate(f"window.scrollTo({{top: {y_out}, behavior: 'instant'}})"); await pg.wait_for_timeout(600)
            z = await pg.evaluate(COST_SCENE)
            await ctx.close()
            if not any(r["out"] for r in z["rows"]): bad.append(f"{tag}: no emptied blocks in the index"); continue
            if reduced:
                for k, s in (("entering", a), ("past the middle", z)):
                    if any(abs(r["cp"] - 1) > 0.001 or r["max"] > 0.001 or r["anims"] for r in s["rows"]): bad.append(f"{tag} {k}: under reduced motion a row is not the still picture ({[(round(r['cp'], 2), round(r['max'], 2), r['anims']) for r in s['rows']]})")
                    if any(r["em"] is not None and r["em"] < 0.98 for r in s["rows"]): bad.append(f"{tag} {k}: under reduced motion a row's 'Eliminated' is not shown ({[r['em'] for r in s['rows']]})")
                continue
            # a row's own view timeline starts at cover 9% or later and ends by cover 52%: entering (<= 9%) it is filled,
            # risen (>= 53%) it is still
            for i, r in enumerate(a["rows"]):
                if r["prog"] > 0.09: continue
                if r["cp"] > 0.02 or (r["out"] and r["min"] < 0.98): bad.append(f"{tag}: row {i + 1} entering is not filled (--scene-p {r['cp']:.2f}, blocks {r['min']:.2f}-{r['max']:.2f})")
            if a["rows"][0]["prog"] > 0.09: bad.append(f"{tag}: the first row did not stand at the screen's foot (cover {a['rows'][0]['prog']:.2f})")
            for i, r in enumerate(z["rows"]):
                if r["prog"] < 0.53: bad.append(f"{tag}: row {i + 1} did not rise past its range (cover {r['prog']:.2f})"); continue
                if r["cp"] < 0.98 or r["max"] > 0.02: bad.append(f"{tag}: row {i + 1} past the middle is not the still picture (--scene-p {r['cp']:.2f}, a block at {r['max']:.2f})")
                if r["em"] is not None and r["em"] < 0.98: bad.append(f"{tag}: row {i + 1} past the middle does not show 'Eliminated' (opacity {r['em']:.2f})")
            # hc30r: the steps
            walk = [a] + steps + [z]
            covered = [sum(r["on"] for r in s["rows"]) for s in walk]
            for k, s in enumerate(walk):
                for i, r in enumerate(s["rows"]):
                    if r["mid"]: bad.append(f"{tag} at offset {k} of 16: row {i + 1} has {r['mid']} unit(s) between ink and hollow (the drain steps, never a blend)")
                    if r["em"] is not None and r["em"] > 0.02 and r["on"]: bad.append(f"{tag} at offset {k} of 16: row {i + 1} shows 'Eliminated' (opacity {r['em']:.2f}) with {r['on']} unit(s) still covered")
            up = [k for k in range(1, len(covered)) if covered[k] > covered[k - 1]]
            if up: bad.append(f"{tag}: covered units rise as the page goes down ({covered})")
            if covered[0] <= covered[-1]: bad.append(f"{tag}: nothing drained between the first row entering and the last row risen ({covered})")
            notes.append(f"cost {path.split('.')[0]} {w}: {a['rows'][0]['cp']:.2f} -> {min(r['cp'] for r in z['rows']):.2f}, covered units {covered[0]} -> {covered[-1]} in {len(set(covered))} steps")
    assert not bad, "scroll_scenes:\n  " + "\n  ".join(bad[:24])
    did = "Platform's room follows the page's scroll" if any(x.startswith("room") and "off on" not in x for x in notes) else "Platform's still stands where its room does not run"
    print(f"scroll_scenes: {did} and the cost index (Proof §02, Home §03) empties as it rises, unit by unit, never blended; reduced motion keeps them still ({'; '.join(notes)})")


# ---- hc26r (system): SYS-1, one scroll-scene primitive (site.css v2:scenes, site.js); SYS-2, the drawing travels
# (site.css's page turn, site.js / afterpaint.js at pageswap and pagereveal). SYSTEM.md 13.
# A pinned test scene, put into Proof's <main> after its hero before site.js runs (readystatechange 'interactive' comes
# before the deferred scripts): a stage, an end with an id and a control, a dark tone sentinel at half the travel
SCENE_FIX = r"""(() => { document.addEventListener('readystatechange', () => {
  if (document.readyState !== 'interactive' || document.getElementById('scn-fix')) return;
  const main = document.querySelector('main'); if (!main || !main.firstElementChild) return;
  const lead = document.createElement('p'); lead.className = 'container';
  lead.innerHTML = '<a id="scn-link" href="#scn-end">To the scene end</a> <button type="button" id="scn-before">Before</button>';
  const w = document.createElement('div'); w.id = 'scn-fix'; w.setAttribute('data-scene', 'pin');
  w.innerHTML = '<div class="scene-stage"><div class="container"><p>Scene start</p><section id="scn-end" data-scene-end><h2>Scene end</h2><button type="button" id="scn-btn">A control</button></section></div></div><span data-scene-tone="dark"></span>';
  main.firstElementChild.after(lead, w); }); })()"""
SCENE_STATE = r"""(() => { const s = document.getElementById('scn-fix'); if (!s) return null; const st = s.firstElementChild, a = s.getBoundingClientRect().top + scrollY;
  return { y: scrollY, a, z: Math.ceil(a + s.offsetHeight - document.documentElement.clientHeight), pos: getComputedStyle(st).position,
    p: +getComputedStyle(s).getPropertyValue('--scene-p'), anims: s.getAnimations().length, dark: document.querySelector('.nav').classList.contains('nav--dark'),
    active: document.activeElement && document.activeElement.id, endTop: document.getElementById('scn-end').getBoundingClientRect().top,
    sp: parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0 }; })()"""
# every scene on a page ([data-scene] bare or "view", and "pin"; story.js's numbered data-scene on Home's overture is not one): its --scene-p, animations, box, and whether any HTML text inside is faded (opacity < 1
# from the text's element up to the scene: text arrives by translate or clip, only drawings change opacity)
REAL_SCENES = r"""(() => [...document.querySelectorAll('[data-scene=""], [data-scene="view"], [data-scene="pin"]')].map((s, i) => { const r = s.getBoundingClientRect();
  let faded = [...s.querySelectorAll('*')].filter(el => !el.closest('svg') && [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden')
    .map(el => { let o = 1; for (let e = el; e && e !== s.parentElement; e = e.parentElement) o *= +getComputedStyle(e).opacity; return [o, el.textContent.trim().slice(0, 30)]; });
  const half = faded.filter(f => f[0] > .02 && f[0] < .98).map(f => f[1]);
  faded = faded.filter(f => f[0] < .999).map(f => f[1]);
  const st = s.dataset.scene === 'pin' && s.firstElementChild;
  return { i, pin: s.dataset.scene === 'pin', room: s.hasAttribute('data-room'), hall: s.hasAttribute('data-room-arch'), half, top: r.top + scrollY, h: r.height, p: +getComputedStyle(s).getPropertyValue('--scene-p'), anims: s.getAnimations().length,
    pinned: !!st && getComputedStyle(st).position === 'sticky', faded }; }))()"""
# 17 Dec 2026 (proof, the evidence room): a room of the hall ([data-room]) stays pinned under reduced motion, as the
# Home's hall does: one still for each station, crossfaded. The standard is the same (nothing follows the scroll): no
# part travels, and the picture is not redrawn for a scroll inside one station.
ROOM_CALM = r"""async () => { const h = document.querySelector('[data-scene="pin"][data-room]'), wait = ms => new Promise(r => setTimeout(r, ms)), out = [];
  const r = h.getBoundingClientRect(), a = scrollY + r.top, span = r.height - innerHeight;
  scrollTo({ top: a + span * .40, behavior: 'instant' }); await wait(900);
  const moved = [...h.querySelectorAll('.hero-copy, .pf-record, #verification > .container, #economics > .container')].filter(e => getComputedStyle(e).transform !== 'none').length;
  if (moved) out.push(moved + ' part(s) travel with the scroll');
  if (h.classList.contains('is-on')) {
    if (!h.classList.contains('is-calm')) out.push('the room draws and is not calm');
    const f0 = window.__rp.frames; scrollTo({ top: a + span * .41, behavior: 'instant' }); await wait(700);
    if (window.__rp.frames - f0 > 3) out.push('the picture was drawn ' + (window.__rp.frames - f0) + ' times for a scroll inside one station');
  }
  scrollTo({ top: 0, behavior: 'instant' }); return out; }"""
FRAMES_ON = "(() => { window.__fr = []; let t0 = performance.now(); const f = t => { window.__fr.push(t - t0); t0 = t; if (window.__fr.length < 3000) requestAnimationFrame(f); }; requestAnimationFrame(f); })()"


def long_frames(fr, lim):
    """frames that break the 33 ms rule: any frame longer than three vsyncs (50 ms x the throttle), or more than one in a
    hundred at two (one stray missed vsync in a run passes: measured once in 121 frames after 77 checks, never alone)"""
    return any(x > lim * 1.5 for x in fr) or sum(1 for x in fr if x > lim) > max(1, len(fr) // 100)


async def scene_frames(pg, y0, y1):
    """wheel from y0 to y1 (60 px a notch, a notch a frame); the frame intervals after the first two"""
    await pg.evaluate(f"window.scrollTo({{top: {y0}, behavior: 'instant'}})"); await pg.wait_for_timeout(300)
    await pg.mouse.move(720, 450)
    await pg.evaluate(FRAMES_ON)
    for _ in range(max(1, int((y1 - y0) / 60))): await pg.mouse.wheel(0, 60); await pg.wait_for_timeout(16)
    await pg.wait_for_timeout(300)
    return (await pg.evaluate("window.__fr"))[2:]


@check
async def scenes(b):
    """hc26r (system; SYS-1, under EVOLVE's "Owner, 8 Nov" motion conditions): one scroll-scene primitive. A pinned test
    scene put into Proof (1440 x 900): its stage sticks for the whole travel, --scene-p is 0 at the travel's start, .5 half
    way and 1 at its end; the bar turns ink at the dark tone sentinel (half the travel) and not before; no frame over 33 ms
    (x the CPU throttle) while the wheel scrolls through; a link to the end's id, the address with that id and Tab into
    the end's control all land at the end (--scene-p 1). Under reduced motion and at 900 px wide nothing pins, --scene-p
    is 1 with no animation and the id lands as any anchor (under the bar). Then every real [data-scene] on the site's
    pages (1440 x 900): before its range --scene-p is 0, after it 1 (a pinned one: at its travel's start and end); no HTML
    text inside it is faded at any step; under reduced motion 1 with no animation; and no frame over the limit through a
    pinned one."""
    bad, notes = [], []
    lim = 33.4 * max(1.0, MODE["throttle"])
    ctx, pg = await open_page(b, "evidence.html", 1440, 900, init=SCENE_FIX)
    await proof_room_state(pg)   # 17 Dec 2026: Proof starts a room after its load; the primitive is measured once the page has settled
    s = await pg.evaluate(SCENE_STATE)
    if not s: bad.append("evidence.html@1440: the test scene was not put in")
    else:
        a, z = s["a"], s["z"]
        rows = []
        for f, want, dark in ((0, 0, False), (.25, .25, False), (.5, .5, None), (.75, .75, True), (1, 1, True)):
            await pg.evaluate(f"window.scrollTo({{top: {a + f * (z - a)}, behavior: 'instant'}})"); await pg.wait_for_timeout(300)
            r = await pg.evaluate(SCENE_STATE); rows.append(round(r["p"], 3))
            if r["pos"] != "sticky": bad.append(f"evidence.html@1440 test scene at {f}: the stage is {r['pos']} (sticky)")
            if abs(r["p"] - want) > 0.02: bad.append(f"evidence.html@1440 test scene at {f} of the travel: --scene-p {r['p']:.3f} ({want})")
            if dark is not None and r["dark"] != dark: bad.append(f"evidence.html@1440 test scene at {f}: the bar is {'ink' if r['dark'] else 'paper'} ({'ink' if dark else 'paper'}: the sentinel is at .5)")
        # 17 Dec 2026 (proof, the evidence room): Proof's room stands right above the test scene. Under software GL the CPU
        # draws the room's WebGL while it is on screen (as it does Platform's explorer: judged with --gpu only, below), so
        # there the wheel starts where the room has left the screen; with --gpu it starts 450 px above, as before
        y0 = max(0, a - 450) if MODE["gl"] == "gpu" else a + 120
        fr = await scene_frames(pg, y0, z + 450)
        again = ""
        if MODE["gl"] != "gpu" and long_frames(fr, lim):
            # a shared CI runner can stall the browser for a few vsyncs (CI run 43121251612: one frame of 66.7 ms among
            # 120, the same tree having passed in run 43119441740). Under software GL a pass that breaks the rule is
            # measured once more: a scene that janks breaks it both times, a stray stall does not. --gpu judges the first.
            again = f"; measured twice (the first pass had {[round(x, 1) for x in fr if x > lim][:6]})"
            fr = await scene_frames(pg, y0, z + 450)
        over = [round(x, 1) for x in fr if x > lim]
        if long_frames(fr, lim): bad.append(f"evidence.html@1440 test scene: {len(over)} of {len(fr)} frames over {lim:.0f} ms while scrolling through ({over[:6]}){again}")
        notes.append(f"test scene --scene-p {rows}, frames <= {max(fr) if fr else 0:.1f} ms{again}")
        # 17 Dec 2026 (integrate, the rooms): the link and Tab steps start at the page's top, where Proof's room is on screen.
        # Under software GL the CPU draws that room a few times a second and the page's frames wait for it: a jump made then
        # is read before its frame lands (--scene-p still 0) and carries on by what was left of the browser's own smooth
        # scroll (Tab landed 22, 215 and 977 px past the end on three runs; with --gpu it lands on the end). These steps
        # measure the primitive, and a room's frame rate is judged with --gpu only (above): so under software GL the room is
        # held still for them (its own api.frozen, the hold its recording uses) and a late frame is given time to land
        soft = MODE["gl"] != "gpu"
        if soft: await pg.evaluate("window.__rp && (window.__rp.frozen = true)")
        async def landed(ok):
            r = await pg.evaluate(SCENE_STATE); waited = 0
            while soft and not ok(r) and waited < 4000 * max(1.0, MODE["throttle"]):
                await pg.wait_for_timeout(150); waited += 150; r = await pg.evaluate(SCENE_STATE)
            return r
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(400)
        await pg.click("#scn-link"); await pg.wait_for_timeout(1500)
        r = await landed(lambda r: abs(r["y"] - z) <= 2 and r["p"] >= 0.99)
        if abs(r["y"] - z) > 2 or r["p"] < 0.99: bad.append(f"evidence.html@1440: the link to #scn-end landed at {r['y']:.0f} (--scene-p {r['p']:.2f}); the end is {z}")
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(400)
        await pg.focus("#scn-before"); await pg.keyboard.press("Tab"); await pg.wait_for_timeout(1200)
        r = await landed(lambda r: r["active"] == "scn-btn" and z - 2 <= r["y"] <= z + 225 and r["p"] >= 0.99)
        if r["active"] != "scn-btn" or not (z - 2 <= r["y"] <= z + 225) or r["p"] < 0.99: bad.append(f"evidence.html@1440: Tab into the scene's end: focus on {r['active']!r}, at {r['y']:.0f} (--scene-p {r['p']:.2f}); the end is {z}")
        if soft: await pg.evaluate("window.__rp && (window.__rp.frozen = false)")
    await ctx.close()
    ctx, pg = await open_page(b, "evidence.html#scn-end", 1440, 900, init=SCENE_FIX); await pg.wait_for_timeout(1800)
    r = await pg.evaluate(SCENE_STATE)
    if r and (abs(r["y"] - r["z"]) > 2 or r["p"] < 0.99): bad.append(f"evidence.html#scn-end@1440: the address landed at {r['y']:.0f} (--scene-p {r['p']:.2f}); the end is {r['z']}")
    await ctx.close()
    for tag, w, h, reduced in (("reduced motion", 1440, 900, True), ("900 px wide", 900, 900, False)):
        ctx, pg = await open_page(b, "evidence.html", w, h, reduced=reduced, init=SCENE_FIX)
        r = await pg.evaluate(SCENE_STATE)
        if r["pos"] == "sticky" or abs(r["p"] - 1) > 0.001 or r["anims"]: bad.append(f"evidence.html@{w} {tag}: the test scene pins ({r['pos']}) or is not at its end (--scene-p {r['p']:.2f}, {r['anims']} animation(s))")
        await pg.click("#scn-link"); await pg.wait_for_timeout(1500)
        r = await pg.evaluate(SCENE_STATE)
        if abs(r["endTop"] - r["sp"]) > 2: bad.append(f"evidence.html@{w} {tag}: #scn-end landed {r['endTop']:.0f} px from the top (under the bar: {r['sp']:.0f})")
        await ctx.close()
    # every real scene
    seen = 0
    for name in PAGES:
        for reduced in (False, True):
            ctx, pg = await open_page(b, f"{name}.html", 1440, 900, reduced=reduced)
            sc = await pg.evaluate(REAL_SCENES)
            if not sc: await ctx.close(); break
            for k, s0 in enumerate(sc):
                tag = f"{name}.html@1440 scene {k + 1}{' (pinned)' if s0['pin'] else ''}{' reduced' if reduced else ''}"
                if reduced:
                    if s0.get("room"):
                        await proof_room_state(pg)
                        calm = await pg.evaluate(ROOM_CALM)
                        if abs(s0["p"] - 1) > 0.001 or s0["anims"] or calm: bad.append(f"{tag}: a room under reduced motion: --scene-p {s0['p']:.2f}, {s0['anims']} animation(s) (1, none); {calm}")
                        else: notes.append(f"{name}'s room under reduced motion: pinned on stills, no part travels, no redraw inside a station")
                    elif s0.get("hall"):
                        # 17 Dec 2026 (integrate, the rooms): Platform's room stays pinned under reduced motion on one still for
                        # each station, as the Home's hall and Proof's room do. scroll_scenes holds what it shows there
                        # ("reduced: 1 still(s) to station 3, none at rest"); here: at its end, with no animation
                        if abs(s0["p"] - 1) > 0.001 or s0["anims"]: bad.append(f"{tag}: a room under reduced motion: --scene-p {s0['p']:.2f}, {s0['anims']} animation(s) (1, none)")
                        else: notes.append(f"{name}'s room under reduced motion: pinned on stills (scroll_scenes holds the stills)")
                    elif abs(s0["p"] - 1) > 0.001 or s0["anims"] or s0["pinned"]: bad.append(f"{tag}: --scene-p {s0['p']:.2f}, {s0['anims']} animation(s), pinned {s0['pinned']} (1, none, no)")
                    continue
                if s0.get("room"): await proof_room_state(pg)
                seen += 1
                vh = 900
                if s0["pin"]:
                    steps = [(s0["top"], 0), (s0["top"] + (s0["h"] - vh) * .5, None), (s0["top"] + s0["h"] - vh, 1)]
                else:
                    steps = [(max(0, s0["top"] - 2 * vh), 0), (s0["top"] - vh * .5, None), (s0["top"] + s0["h"] + vh, 1)]
                for y, want in steps:
                    await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(350)
                    r = (await pg.evaluate(REAL_SCENES))[k]
                    # A scroll timeline's time is sampled once a frame. Where the page draws a few frames a second (CI's
                    # software GL on Home) the value can still be the last position's after 350 ms (CI run 42782516694:
                    # Home's scene 3 read 1.000 from the step before), so give it frames to land before judging it.
                    waited = 350
                    while want is not None and y > 0 and abs(r["p"] - want) > 0.01 and waited < 4000 * max(1.0, MODE["throttle"]):
                        await pg.wait_for_timeout(150); waited += 150
                        r = (await pg.evaluate(REAL_SCENES))[k]
                    if s0.get("hall") or (s0.get("room") and name == "evidence"):   # Proof's room too, since 22 Dec: two parts are never on screen together
                        # 17 Dec 2026 (integrate, the rooms): Platform's room hands its words over as the Home's hall does
                        # (world.js's own `show`: they dim and rise with the room's travel; on its own branch this check had
                        # not been run with --gpu, and under software GL the room stands down to its still). The hall's rule
                        # holds here: where the travel rests, at its start and its end, every word is whole or gone, none half
                        # way (the room eases to its place, so it is given time to arrive); stack_scene holds each station whole
                        waited = 0
                        while want is not None and r["half"] and waited < 3000 * max(1.0, MODE["throttle"]):
                            await pg.wait_for_timeout(150); waited += 150
                            r = (await pg.evaluate(REAL_SCENES))[k]
                        if want is not None and r["half"]: bad.append(f"{tag} at {y:.0f}: words half way where the room's travel rests ({r['half'][:3]}): whole or gone")
                        elif want is not None: notes.append(f"{name}'s room at --scene-p {want}: every word whole or gone")
                    elif r["faded"]: bad.append(f"{tag} at {y:.0f}: text faded on scroll ({r['faded'][:3]}): text arrives by translate or clip")
                    if want is not None and y > 0 and abs(r["p"] - want) > 0.01: bad.append(f"{tag} at {y:.0f}: --scene-p {r['p']:.3f} ({want})")
                if s0["pin"]:
                    fr = await scene_frames(pg, s0["top"] - 300, s0["top"] + s0["h"])
                    over = [round(x, 1) for x in fr if x > lim]
                    if MODE["gl"] == "gpu":
                        if long_frames(fr, lim): bad.append(f"{tag}: {len(over)} of {len(fr)} frames over {lim:.0f} ms through the scene ({over[:6]})")
                    else:
                        # The 33 ms rule is a real-GPU rule (run it with --gpu, as the integrator does). Under SwiftShader the
                        # CPU draws a scene's WebGL: Platform's explorer starts with one frame of about 1.3 s at the scene's end
                        # (measured 10 Nov: 1350 and 1283 ms; with a GPU 67 and 33 ms). Here the frames are reported, and only
                        # a hang fails.
                        hang = [round(x) for x in fr if x > 5000 * max(1.0, MODE["throttle"])]
                        if hang: bad.append(f"{tag}: a frame of {hang[0]} ms through the scene under software GL (a hang; 5 s at most)")
                        notes.append(f"{name} scene {k + 1} under software GL: {len(over)} of {len(fr)} frames over {lim:.0f} ms, longest {max(fr) if fr else 0:.0f} ms (judged with --gpu only)")
            await ctx.close()
    assert not bad, "scenes:\n  " + "\n  ".join(bad[:24])
    print(f"scenes: the primitive pins, runs 0 -> 1 over its travel, turns the bar at its sentinel, lands links, the address and Tab at its end; static under reduced motion and narrow; {seen} real scene(s) checked ({'; '.join(notes)})")


VT_FIG = r"""(() => { addEventListener('pagereveal', e => {
  const R = window.__vtfig = { vt: !!e.viewTransition, names: [], dest: null, end: 0 };
  const d = document.querySelector('[data-vt-dest]');
  const f = () => { const an = document.getAnimations().filter(a => a.effect && /::view-transition/.test(a.effect.pseudoElement || ''));
    an.forEach(a => { if (!R.names.includes(a.effect.pseudoElement)) R.names.push(a.effect.pseudoElement); R.end = Math.max(R.end, a.effect.getComputedTiming().endTime || 0); });
    if (d && R.dest === null && an.length) R.dest = getComputedStyle(d).viewTransitionName;
    if (an.length || (R.k = (R.k || 0) + 1) < 3) requestAnimationFrame(f); };
  requestAnimationFrame(f); }); })()"""


@check
async def vt_fig(b):
    """hc26r (system; SYS-2): the drawing travels with the page turn. At 1440 x 900 a click on Home §06's first note card
    (its mark carries .vt-src, home's marker) turns to note 01, whose hero (data-vt-dest, research's marker) carries the
    view-transition name `fig`: the turn has both halves of `fig` (a morph, not the plain rise), every part of it ends by
    550 ms, and one name per side (a duplicate would skip the turn: no animation at all). A click on the bar's Proof link
    during the turn is not lost (the turn ends at once and the click lands: site.js / afterpaint.js). Under reduced
    motion there is no turn."""
    bad, notes = [], []
    for reduced in (False, True):
        ctx, pg = await open_page(b, "index.html", 1440, 900, reduced=reduced, init=VT_FIG)
        # Reach Research from the painted room. Jumping away during boot can leave the
        # first camera frame undrawn, which never exercises the offscreen handoff.
        bad += hero_issues("Home before Research", await hero_ready(pg))
        live = await room_ready(pg, "vt_fig")
        src = await pg.evaluate("(() => { const a = document.querySelector('a.research-card[href*=\"01-compounding\"]'); return a ? { src: !!a.querySelector('.vt-src') || a.matches('.vt-src') } : null; })()")
        if not src: bad.append("index.html: no §06 card for note 01"); await ctx.close(); continue
        if not src["src"] and not reduced: bad.append("index.html §06 card 01: no .vt-src on its mark (home's marker, SYS-2)")
        # 18 Dec 2026: the room's frame count was first read a fixed 1.2 s after the scroll, on the word that the room had
        # heard by then that it is off screen (the wait that failed lc_hero_once on CI at 0.8 s). It is read at the notice
        # itself now (ROOM_LEFT), and from there through the 1.2 s, the screenshot and 0.3 s more not one frame may be drawn.
        CARD = "a.research-card[href*=\"01-compounding\"]"
        if live: frames = await pg.evaluate(ROOM_LEFT, ["#world", "__nw", 8000, CARD])
        else: await pg.evaluate(f"document.querySelector('{CARD}').scrollIntoView({{block: 'center', behavior: 'instant'}})")
        await pg.wait_for_timeout(1200)
        card = pg.locator("#research[data-n='06'] a.research-card[href*='01-compounding']")
        await expect(card).to_be_in_viewport(ratio=1)
        if live:
            assert await pg.evaluate("document.querySelector('#world').getBoundingClientRect().bottom <= 0")
            assert frames >= 0, "8 s after the scroll to Research no IntersectionObserver has been told that Home's room is off screen"
            assert await pg.evaluate("__nw.frames") == frames, ("Home kept drawing behind Research after it was told that it is off screen", frames, await pg.evaluate("__nw.frames"))
            await pg.screenshot(path=str(OUT / f"home-research-{'calm' if reduced else 'live'}.png"))
            await pg.wait_for_timeout(300)
            assert await pg.evaluate("__nw.frames") == frames, "Home kept drawing behind Research"
        await pg.click("a.research-card[href*='01-compounding']"); await pg.wait_for_url("**/01-compounding-error*")
        await until(pg, "!!window.__vtfig", 5000, 10)
        await pg.wait_for_timeout(900)
        r = await pg.evaluate("window.__vtfig")
        has_dest = await pg.evaluate("!!document.querySelector('[data-vt-dest]')")
        if reduced:
            if r and (r["vt"] or r["names"]): bad.append(f"research/01 reduced motion: a page turn ran ({r['names'][:4]})")
            await ctx.close(); continue
        if not has_dest: bad.append("research/01-compounding-error.html: no [data-vt-dest] on its hero (research's marker, SYS-2)")
        if not r or not r["vt"] or not r["names"]: bad.append(f"research/01 at 1440: no page turn ran ({r}): a duplicate view-transition name skips it")
        else:
            if r["dest"] != "fig": bad.append(f"research/01 at 1440: the hero's view-transition name during the turn is {r['dest']!r} ('fig')")
            if not {"::view-transition-old(fig)", "::view-transition-new(fig)"} <= set(r["names"]): bad.append(f"research/01 at 1440: the turn has no morph of 'fig' ({[n for n in r['names'] if 'fig' in n]})")
            if r["end"] > 551: bad.append(f"research/01 at 1440: the turn runs to {r['end']:.0f} ms (550)")
            notes.append(f"morph {sorted(n.split('(')[0].split('-')[-1] for n in r['names'] if 'fig' in n)}, ends {r['end']:.0f} ms")
        # a click during a turn: back to Home, the card again, the bar's Proof link at once
        await pg.go_back(); await pg.wait_for_timeout(1500)
        await pg.evaluate("document.querySelector('a.research-card[href*=\"01-compounding\"]').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(800)
        await pg.evaluate("window.__vtfig = null")
        await pg.click("a.research-card[href*='01-compounding']"); await pg.wait_for_url("**/01-compounding-error*")
        await until(pg, "!!window.__vtfig", 5000, 5)
        await pg.wait_for_timeout(60)
        box = await pg.evaluate("(() => { const a = [...document.querySelectorAll('.nav-links a')].find(x => /evidence/.test(x.href)); if (!a) return null; const r = a.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, !!document.activeViewTransition]; })()")
        if box:
            await pg.mouse.click(box[0], box[1])
            try: await pg.wait_for_url("**/evidence*", timeout=4000); notes.append(f"a click {'during' if box[2] else 'after'} the turn landed")
            except Exception: bad.append(f"research/01 at 1440: a click on the bar's Proof link {'during' if box[2] else 'after'} the turn was lost")
        await ctx.close()
    assert not bad, "vt_fig:\n  " + "\n  ".join(bad[:24])
    print(f"vt_fig: Home §06's first card turns into note 01's hero ({'; '.join(notes)}); no turn under reduced motion")


# ---- hc30r (system; RETHINK-hc30 SYS-2, under EVOLVE's "Owner, 8 Nov" motion conditions): the page turn is the boundary.
# The recorder runs in the page you reach (pagereveal) and reads, frame by frame, the transition's pseudo-elements and the
# first band's own animations, and at the turn's ready (before any task after its first frame) the window's animation
# (`first`); JUMP_REC does the same for an in-page jump (a same-document transition)
TURN_REC = r"""(() => { const ids = new WeakMap(); let nid = 0; const idOf = a => { if (!ids.has(a)) ids.set(a, ++nid); return ids.get(a); };
  const rec = (R, vt) => { const root = document.documentElement, cs = n => getComputedStyle(root, n);
  const f = () => { const an = document.getAnimations().filter(a => a.effect && /^::view-transition/.test(a.effect.pseudoElement || ''));
    if (an.length) { an.forEach(a => { const n = a.effect.pseudoElement.replace('::view-transition-', ''); if (!R.names.includes(n)) R.names.push(n); });
      const g = an.find(a => a.effect.pseudoElement === '::view-transition-image-pair(root)'), first = document.querySelector('main > :first-child');
      const bar = ['old', 'new'].map(k => R.names.includes(k + '(site-nav)') ? +cs('::view-transition-' + k + '(site-nav)').opacity : null);
      const live = first && !first.classList.contains('story') ? first.getAnimations({ subtree: true }).filter(a => a.timeline === document.timeline && a.effect.getComputedTiming().iterations !== Infinity && a.playState !== 'finished').map(a => (a.animationName || a.transitionProperty || '?') + '#' + idOf(a)) : [];
      try { if (vt) R.types = [...vt.types]; } catch (err) { }
      const m = /matrix\(([^)]+)\)/.exec(cs('::view-transition-image-pair(root)').transform);
      R.f.push({ t: Math.round(performance.now()), p: g ? +(g.effect.getComputedTiming().progress || 0).toFixed(3) : null, g: g ? g.animationName : null,
        end: Math.max(...an.map(a => a.effect.getComputedTiming().endTime || 0)),
        fade: an.filter(a => /-(old|new)\((root|leave)\)$/.test(a.effect.pseudoElement) && a.effect.getKeyframes().some(k => k.opacity !== undefined || k.scale !== undefined)).map(a => a.effect.pseudoElement),
        old: an.filter(a => /-old\((root|leave)\)$/.test(a.effect.pseudoElement)).map(a => a.animationName), oldOp: +cs('::view-transition-old(leave)').opacity,
        leave: cs('::view-transition-group(leave)').width, clip: cs('::view-transition-group(root)').overflow + ' ' + cs('::view-transition-image-pair(root)').overflow, z: [cs('::view-transition-group(leave)').zIndex, cs('::view-transition-group(root)').zIndex],
        top: parseFloat(cs('::view-transition-group(root)').top), navh: parseFloat(getComputedStyle(root).getPropertyValue('--nav-h')), bar,
        rule: cs('::view-transition-image-pair(root)').boxShadow, ty: m ? +(+m[1].split(',')[5]).toFixed(1) : 0, live, vtin: root.classList.contains('vt-in'), jump: root.dataset.jump || '' }); }
    if (an.length || (R.k = (R.k || 0) + 1) < 4) requestAnimationFrame(f); else R.done = true; };
  requestAnimationFrame(f); };
  window.__turnRec = () => { const R = window.__turn = { vt: true, f: [], types: [], names: [], H: innerHeight }; rec(R, null); };
  const first = (R, vt) => { R.first = null; vt.ready.then(() => { const g = document.getAnimations().find(a => a.effect && a.effect.pseudoElement === '::view-transition-image-pair(root)'); R.first = g ? g.animationName : ''; }, () => { }); };
  addEventListener('pagereveal', e => { const R = window.__turn = { vt: !!e.viewTransition, f: [], types: [], names: [], H: innerHeight }; if (e.viewTransition) { first(R, e.viewTransition); rec(R, e.viewTransition); } else R.done = true; }); })()"""
GREENS = ("rgb(79, 203, 147)", "rgb(30, 122, 90)")


def turn_issues(tag, r, *, back=False, jump=""):
    """one recorded turn against the principle: the page you leave is whole and still above the rule (its own name, no
    animation, opacity 1), the page you reach is revealed under it (a clipping window that only translates: no fade, no
    scale) on a stage that starts at the bar's foot (the rule stops there), the bar is held with the page you leave and
    switched at the turn's end (its two views are never both drawn and never part-faded), the rule is the two signal
    greens, the turn is over by 550 ms, and it runs the other way on Back / a jump up"""
    bad = []
    if not r or not r.get("vt") or not r.get("f"): return [f"{tag}: no page turn ran ({str(r)[:160]})"]
    f, H = r["f"], r["H"]
    if "image-pair(root)" not in r["names"] or "new(root)" not in r["names"]: bad.append(f"{tag}: the turn has no window on the page you reach ({r['names'][:8]})")
    if "old(root)" in r["names"] or any(x["leave"] == "auto" for x in f[:-1]): bad.append(f"{tag}: the page you leave did not take its own name ('leave'): old(root) {'old(root)' in r['names']}, group(leave) width {f[0]['leave']}")
    fade = sorted({n for x in f for n in x["fade"]}); moved = sorted({n for x in f for n in x["old"] if n and n != "none"})
    if fade: bad.append(f"{tag}: a page view fades or scales during the turn ({fade}): never a fade")
    if moved or any(x["oldOp"] < 0.999 for x in f): bad.append(f"{tag}: the page you leave is not still and opaque for the whole turn (animations {moved}, opacity {min(x['oldOp'] for x in f)})")
    if any(x["clip"] != "clip clip" for x in f): bad.append(f"{tag}: the stage and the window on the page you reach do not both clip it (overflow {f[0]['clip']})")
    if any(abs(x["top"] - x["navh"]) > 1.5 for x in f): bad.append(f"{tag}: the stage starts at {f[0]['top']} px, the bar's foot is at {f[0]['navh']} px (the rule stops at the bar's foot)")
    mixed = [x["bar"] for x in f if x["bar"][0] is not None and x["bar"][1] is not None and (0.02 < x["bar"][0] < 0.98 or 0.02 < x["bar"][1] < 0.98 or (x["bar"][0] > 0.5) == (x["bar"][1] > 0.5))]
    if mixed: bad.append(f"{tag}: the bar is cross-faded in {len(mixed)} frames (old, new opacity e.g. {mixed[:3]}): it is held with the page you leave and switched at the end")
    z = f[0]["z"]
    if not (z[0].lstrip("-").isdigit() and z[1].lstrip("-").isdigit() and int(z[0]) < int(z[1]) < 0): bad.append(f"{tag}: z-index leave {z[0]} / root {z[1]}: the page you leave lies under the window, both under the bar and the travelling drawing")
    if not all(g in f[0]["rule"] for g in GREENS): bad.append(f"{tag}: the rule is {f[0]['rule'][:80]!r}, not the two signal greens")
    end = max(x["end"] for x in f)
    if end > 551: bad.append(f"{tag}: the turn runs to {end:.0f} ms (550)")
    down = back or jump == "up"
    want = "vt-hold" if down else "vt-edge"
    if any(x["g"] != want for x in f if x["g"]): bad.append(f"{tag}: the window's animation is {sorted({x['g'] for x in f if x['g']})} ({want}: the rule runs {'down from the bar' if down else 'up from the foot'})")
    if "first" in r and r["first"] != want: bad.append(f"{tag}: the turn's first frame runs {r['first']!r} ({want}): it must start the right way, not be put right a frame later")
    ty = [x["ty"] for x in f if x["p"] is not None and 0.02 < x["p"] < 0.98]
    if ty and not all((v < 0) if down else (v > 0) for v in ty): bad.append(f"{tag}: the window sits at {ty[:4]} px mid-turn ({'above' if down else 'below'} its place expected)")
    if ty and any(abs(v) > H + 2 for v in ty): bad.append(f"{tag}: the window is further than one screen from its place ({ty[:4]})")
    if jump and any(x["jump"] != jump for x in f): bad.append(f"{tag}: html[data-jump] reads {sorted({x['jump'] for x in f})} ({jump})")
    return bad


@check
async def page_turn(b):
    """hc30r (system; RETHINK-hc30 SYS-2): the page turn is the boundary. At 1440 x 900, from Proof (scrolled 500 px) the
    bar's link to Platform, Trust, Lifecycles, Company and Research turns the page under the rule: the page you leave takes
    the name `leave` and is whole, still and opaque for the whole turn; the page you reach is revealed in a clipping window
    that only translates (no fade, no scale) from the foot of the screen to the bar's foot (the stage it moves on starts
    at --nav-h); the bar is held with the page you leave and switched at the end, never cross-faded; the rule on the
    window's edge is the two signal greens; every part ends by 550 ms; and from the turn's midpoint on, no entrance in the first band is still running
    (html.vt-in: arriving by a turn the first screen is whole; an act that should still play goes through OXA.actOnce,
    which waits for the turn; third sitting: an entrance a script starts during the turn, as figure.js's swap of
    Company's still for its canvas, is finished in the frame it is first seen, so "still running" reads: the same
    animation live in two successive frames. The recorder's frame callback runs before the page's and saw such a swap
    once, in the run where the script booted after the midpoint). Back turns the other way (type `back`, the rule down from the bar) from its first frame, read at the turn's
    ready, also when site.js is held until that frame has been read (as a slow phone does at random). A hero drawing that
    nothing travels to keeps no name of its own (Platform -> Lifecycles: no `fig` in the turn). A click on the bar during
    a turn lands. An in-page jump (Platform, the chapter list's last row, then Back to top) takes the same rule, up for
    down and down for up. Leaving Home at the top, the first screen is whole in the snapshot: the root has
    the name `leave`, all three headline lines and the film are visible over the live room or its poster. Test the bar
    at 1440 and the hero action at 390. Only the software desktop uses a verified still. At 390 x 844
    with touch the menu's link turns the page the same way. Under reduced motion there is no turn and a jump lands at once."""
    bad, notes = [], []
    ctx, pg = await open_page(b, "evidence.html", 1440, 900, init=TURN_REC)
    for dest in ("platform", "trust", "lifecycles", "company", "research"):
        if "/evidence" not in pg.url: await pg.goto(f"{BASE}/evidence.html", wait_until="load"); await until(pg, LOADED, 15000)
        await pg.evaluate("window.scrollTo({top: 500, behavior: 'instant'})"); await pg.wait_for_timeout(500)
        await pg.click(f".nav-links a[href*='{dest}']"); await pg.wait_for_url(f"**/{dest}*")
        await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20)
        r = await pg.evaluate("window.__turn"); tag = f"evidence -> {dest} at 1440"
        bad += turn_issues(tag, r)
        if r and r.get("f"):
            late = [x for x in r["f"] if x["p"] is not None and x["p"] >= 0.5]
            live = sorted({n.split("#")[0] for x, y in zip(late, late[1:]) for n in x["live"] if n in y["live"]})
            if live: bad.append(f"{tag}: from the turn's midpoint the first band still runs {live[:6]} (arriving by a turn the first screen is whole)")
            if not all(x["vtin"] for x in late): bad.append(f"{tag}: html.vt-in is not set by the turn's midpoint")
            if dest == "platform": notes.append(f"{len(r['f'])} frames, ends {max(x['end'] for x in r['f']):.0f} ms")
    # Back turns the other way
    await pg.goto(f"{BASE}/evidence.html", wait_until="load"); await until(pg, LOADED, 15000)
    await pg.click(".nav-links a[href*='platform']"); await pg.wait_for_url("**/platform*"); await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20); await pg.wait_for_timeout(400)
    await pg.go_back(wait_until="commit"); await pg.wait_for_url("**/evidence*"); await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20)
    r = await pg.evaluate("window.__turn")
    bad += turn_issues("platform -> Back to evidence at 1440", r, back=True)
    if r and "back" not in (r.get("types") or []): bad.append(f"platform -> Back to evidence at 1440: the turn's types are {r.get('types')} ('back' expected)")
    # Back again with site.js held until the turn's first frame has been read: what a slow main thread or a slow network
    # does at random (the first frame comes before the page's own scripts have run), made certain. turn.js alone, the
    # one render-blocking script, must turn the page the right way from the first frame.
    await pg.click(".nav-links a[href*='platform']"); await pg.wait_for_url("**/platform*"); await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20); await pg.wait_for_timeout(400)
    held = []
    async def hold(route):
        t0, first = time.monotonic(), None
        try:
            while time.monotonic() - t0 < patience(10000) / 1000:
                try:
                    first = await pg.evaluate("/evidence/.test(location.pathname) && window.__turn && window.__turn.first")
                    if first: break
                except _PlaywrightError:  # the old document may still be giving way to the new one
                    if pg.is_closed(): break
                await asyncio.sleep(0.02)
        finally:
            held.append((first, round(time.monotonic() - t0, 2)))
            await route.continue_()
    await pg.route("**/assets/js/site.js", hold)
    await pg.go_back(wait_until="commit"); await pg.wait_for_url("**/evidence*"); await until(pg, "!!(window.__turn && window.__turn.done)", patience(12000), 20)
    r = await pg.evaluate("window.__turn"); await pg.unroute("**/assets/js/site.js", hold)
    bad += turn_issues("platform -> Back to evidence at 1440, site.js late", r, back=True)
    if not held: bad.append("platform -> Back to evidence at 1440, site.js late: site.js was not requested (served from a cache?), so it was not held")
    for first, seconds in held:
        if not first: bad.append(f"platform -> Back to evidence at 1440: no first animation observed before releasing site.js after {seconds} s")
        else: notes.append(f"Back with site.js held {seconds} s: first frame {first}")
    # a hero drawing nothing travels to keeps no name; a click during the turn lands
    await pg.goto(f"{BASE}/platform.html", wait_until="load"); await until(pg, LOADED, 15000); await pg.wait_for_timeout(600)
    await pg.click(".nav-links a[href*='lifecycles']"); await pg.wait_for_url("**/lifecycles*"); await until(pg, "!!(window.__turn && window.__turn.f.length)", 6000, 5)
    box = await pg.evaluate("(() => { const a = [...document.querySelectorAll('.nav-links a')].find(x => /trust/.test(x.href)); const r = a.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, !!document.activeViewTransition]; })()")
    names = (await pg.evaluate("window.__turn"))["names"]
    await pg.mouse.click(box[0], box[1])
    try: await pg.wait_for_url("**/trust*", timeout=4000); notes.append(f"a click {'during' if box[2] else 'after'} the turn landed")
    except Exception: bad.append(f"platform -> lifecycles at 1440: a click on the bar's Trust link {'during' if box[2] else 'after'} the turn was lost")
    if any("fig" in n for n in names): bad.append(f"platform -> lifecycles at 1440: the hero drawing took the name fig though nothing travelled to it ({[n for n in names if 'fig' in n]})")
    # the in-page jump takes the same rule
    await pg.goto(f"{BASE}/platform.html", wait_until="load"); await until(pg, LOADED, 15000); await pg.wait_for_timeout(1200)
    for way, js in (("down", "document.querySelector('.nav-ch-list li:last-child a').click()"), ("up", "document.querySelector('.nav-ch-top').click()")):
        y0 = await pg.evaluate("scrollY")
        await pg.evaluate("window.__turnRec()"); await pg.evaluate(js)
        await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20)
        r = await pg.evaluate("window.__turn"); y1 = await pg.evaluate("scrollY")
        bad += turn_issues(f"platform, a jump {way} at 1440", r, jump=way)
        if abs(y1 - y0) < 900: bad.append(f"platform, a jump {way} at 1440: the page moved {y1 - y0} px")
        await pg.wait_for_timeout(300)
    await ctx.close()
    # On desktop take the bar's link and on touch take the hero's own action.
    # Both snapshots must include all three lines, the film and the canvas or poster.
    for w, h, phone in ((1440, 900, False), (390, 844, True)):
        ctx, pg = await open_page(b, "index.html", w, h, touch=phone, init=TURN_REC + ";" + RAF_BY)
        live = await room_ready(pg, "page_turn")
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})")
        bad += hero_issues("Home before page turn", await hero_ready(pg))
        still = live and not phone and MODE["gl"] == "swiftshader"
        if live:
            frames = await pg.evaluate("__nw.frames")
            assert await until(pg, f"__nw.frames > {frames}"), "Home stopped drawing before the turn"
            if still:
                # Get a stationary reference for the full-size software render. The
                # touch case and both hardware cases leave the room in motion.
                await pg.locator(".nw-motion").click()
                await expect(pg.locator(".nw-motion")).to_have_attribute("aria-pressed", "true")
                await room_still_frame(pg, "Home before page turn", 500)
            frames = await pg.evaluate("__nw.frames")
        # Capture the complete screen with all overlays restored after isolating the canvas.
        await pg.screenshot(path=str(OUT / f"home-before-turn-{w}.png"))
        if live:
            if still:
                await pg.wait_for_timeout(300)
                assert await pg.evaluate("__nw.frames") == frames, "Home drew over the stationary reference"
            else:
                assert await until(pg, f"__nw.frames > {frames}"), "Home stopped before the live departure"
        await pg.evaluate("""addEventListener('pageswap', () => {
          const hero = """ + HERO + """;
          const visible = (selector, least = 120) => {
            const el = document.querySelector(selector);
            if (!el || el.getBoundingClientRect().width < least) return false;
            let o = 1;
            for (let e = el; e; e = e.parentElement) {
              const c = getComputedStyle(e);
              if (c.visibility === 'hidden' || c.display === 'none') return false;
              o *= +c.opacity;
            }
            return o >= .99;
          };
          sessionStorage.setItem('__mark', JSON.stringify({hero, film: visible('.hero .hv-media img', 80),
            canvas: visible('.is-live.is-on .nw-cv'), poster: visible('.is-off .nw-poster'),
            name: getComputedStyle(document.documentElement).viewTransitionName }));
        })""")
        if phone: await pg.locator(".hero-cta a[href='platform.html']").tap()
        else: await pg.click(".nav-links a[href*='platform']")
        await pg.wait_for_url("**/platform*")
        await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20)
        r = await pg.evaluate("window.__turn"); mk = await pg.evaluate("JSON.parse(sessionStorage.getItem('__mark') || 'null')")
        bad += turn_issues(f"home -> platform at {w}", r)
        if not mk: bad.append(f"home -> platform at {w}: no pageswap on Home")
        else:
            if mk["name"] != "leave": bad.append(f"home -> platform at {w}: the root's name at the snapshot is {mk['name']!r} (leave)")
            issues = hero_issues("Home at pageswap", mk["hero"])
            if not mk["film"] or not mk["canvas" if live else "poster"]:
                issues.append(f"Home at pageswap: film or backdrop missing (film {mk['film']}, canvas {mk['canvas']}, poster {mk['poster']})")
            if issues: bad += issues
            else:
                scene = "poster" if not live else "verified still" if still else "in motion"
                notes.append(f"Home at {w} leaves with its first screen whole ({scene})")
        await ctx.close()
    # a phone: the menu's link
    ctx, pg = await open_page(b, "evidence.html", 390, 844, touch=True, init=TURN_REC)
    await bounded(pg.locator(".nav-toggle").tap(), "a tap on the menu toggle", 60); await pg.wait_for_timeout(700)
    await bounded(pg.locator(".nav-sheet-links a[href*='trust']").tap(), "a tap on the menu's Trust link", 60); await pg.wait_for_url("**/trust*")
    await until(pg, "!!(window.__turn && window.__turn.done)", 6000, 20)
    bad += turn_issues("evidence -> trust at 390 (the menu)", await pg.evaluate("window.__turn"))
    await ctx.close()
    # reduced motion: no turn, a jump lands at once
    ctx, pg = await open_page(b, "evidence.html", 1440, 900, reduced=True, init=TURN_REC)
    await pg.click(".nav-links a[href*='platform']"); await pg.wait_for_url("**/platform*"); await pg.wait_for_timeout(700)
    r = await pg.evaluate("window.__turn")
    if r and (r.get("vt") or r.get("f")): bad.append(f"evidence -> platform, reduced motion: a page turn ran ({(r.get('names') or [])[:4]})")
    if await pg.evaluate("document.documentElement.classList.contains('vt-in')"): bad.append("evidence -> platform, reduced motion: html.vt-in is set without a turn")
    await pg.evaluate("window.__turnRec()"); await pg.evaluate("document.querySelector('.nav-ch-list li:last-child a').click()"); await pg.wait_for_timeout(500)
    r = await pg.evaluate("window.__turn")
    if r["f"] or await pg.evaluate("scrollY") < 900: bad.append(f"platform, a jump under reduced motion: {len(r['f'])} transition frames, scrollY {await pg.evaluate('scrollY')}")
    await ctx.close()
    assert not bad, "page_turn:\n  " + "\n  ".join(bad[:28])
    print(f"page_turn: the page you leave stays whole above the rule and the page you reach is revealed under it, no fade, on five turns from Proof, on Back (the other way), on a jump down and up, from Home and on a phone ({'; '.join(notes)}); no turn under reduced motion")


# ---- hc26r (integrate, standing in for tests): the rethink's scenes, checked to their principles (RETHINK-hc26 PLAT-1,
# PLAT-2, PROOF-1, PROOF-2, HOME-3, HOME-4; the groups' requests in CHANGE_REQUESTS.md, 9 Nov)
CLIP_SIDE = r"""const side = (e, k) => { if (!e) return null; const c = getComputedStyle(e).clipPath; const m = c && c.match(/inset\((.*?)(?:\s+round\b.*)?\)$/); if (!m) return c === 'none' ? '0px' : c;
    const v = m[1].trim().split(/\s+(?![^(]*\))/); const q = v.length === 1 ? [v[0], v[0], v[0], v[0]] : v.length === 2 ? [v[0], v[1], v[0], v[1]] : v.length === 3 ? [v[0], v[1], v[2], v[1]] : v; return q[k]; };"""
STACK_PIN = "(() => { " + CLIP_SIDE + r""" const s = document.querySelector('.stack-scene'); if (!s) return null; const st = s.firstElementChild;
  const a = s.getBoundingClientRect().top + scrollY, z = Math.ceil(a + s.offsetHeight - document.documentElement.clientHeight);
  const C = e => { const r = e.getBoundingClientRect(); return (r.top + r.bottom) / 2; }, q = x => document.querySelector(x);
  const svg = q('.hero-plate--stack .hp-art > svg').getBoundingClientRect(), h1 = q('.stack-scene h1').getBoundingClientRect(), cs = q('#architecture .arch') ? getComputedStyle(q('#architecture .arch')) : null;
  return { a, z, y: scrollY, p: +getComputedStyle(s).getPropertyValue('--scene-p'), pos: getComputedStyle(st).position, stTop: st.getBoundingClientRect().top,
    lay: [...document.querySelectorAll('.hero-plate--stack .pl')].map(C), rows: [...document.querySelectorAll('#architecture .arch-layer')].map(C),
    svg: [svg.left, svg.top, svg.right, svg.bottom], copyB: q('.stack-scene .hero-copy').getBoundingClientRect().bottom, navB: q('.nav').getBoundingClientRect().bottom,
    h1: [h1.top, h1.bottom], archTop: side(q('#architecture'), 0), dark: q('.nav').classList.contains('nav--dark'),
    rowR: [...document.querySelectorAll('#architecture .arch-h')].map(e => side(e, 1)), boundR: side(q('#architecture .arch-bound'), 1), headL: side(q('#architecture .arch-head'), 3),
    frame: cs ? [cs.borderTopWidth, cs.borderTopColor, cs.borderTopLeftRadius] : ['?', '?', '?'], heroB: q('.stack-scene .page-hero').getBoundingClientRect().bottom, archT: q('#architecture').getBoundingClientRect().top,
    bw: parseFloat(getComputedStyle(s).getPropertyValue('--st-bw')), tone: parseFloat(getComputedStyle(s).getPropertyValue('--scene-tone-at')),
    edge: (() => { const e = q('#architecture'), r = e.getBoundingClientRect(), v = side(e, 0); return typeof v !== 'string' ? null : v.endsWith('%') ? r.top + parseFloat(v) / 100 * r.height : v.endsWith('px') ? r.top + parseFloat(v) : null; })(),
    rule: q('#architecture .ab-rule') ? C(q('#architecture .ab-rule')) : null, hair: +getComputedStyle(q('#architecture'), '::before').opacity,
    h2t: q('#architecture .ch-title') ? getComputedStyle(q('#architecture .ch-title')).translate : null,
    act: document.activeElement ? [document.activeElement.className || document.activeElement.tagName, !!document.activeElement.closest('.page-hero'), !!document.activeElement.closest('#architecture')] : null,
    W: innerWidth, H: innerHeight }; })()"""
STAGE_FADED = r"""((sel) => { const s = document.querySelector(sel); if (!s) return null;
  return [...s.querySelectorAll('*')].filter(el => !el.closest('svg') && [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden')
    .filter(el => { let o = 1; for (let e = el; e && e !== s.parentElement; e = e.parentElement) o *= +getComputedStyle(e).opacity; return o < .999; }).map(el => el.textContent.trim().slice(0, 30)); })"""
# the type sizes a reader sees on the screen: text in <main>, on screen under the bar, not hidden, faded out or clipped away;
# a scaled ancestor scales its size (platform hc26r sizes.py)
TYPE_SIZES = r"""(() => { const out = {}, vw = innerWidth, vh = innerHeight, bar = document.querySelector('.nav').getBoundingClientRect().bottom;
  const vis = el => { for (let e = el; e && e !== document.body; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) return false;
      // a box clipped away whole is not on the screen, whichever edge the clip comes from (17 Dec 2026, rooms: Proof's room
      // keeps its later stations in the pinned stage under inset(0 0 100%), a clip from the foot; before, only a clip from
      // the top or the right counted, and the first screen read as 11 sizes)
      const cp = cs.clipPath; if (cp && cp.startsWith('inset(')) { const r = e.getBoundingClientRect(), v = cp.slice(6, -1).split(/\s+round\s+/)[0].trim().split(/\s+/);
        const px = (s, d) => /%/.test(s) ? parseFloat(s) / 100 * d : (parseFloat(s) || 0), v1 = v[1] === undefined ? v[0] : v[1];
        const T = px(v[0], r.height), R = px(v1, r.width), B = px(v[2] === undefined ? v[0] : v[2], r.height), L = px(v[3] === undefined ? v1 : v[3], r.width);
        if (T + B >= Math.min(r.height - 1, r.height * .995) || L + R >= Math.min(r.width - 1, r.width * .995)) return false; } } return true; };
  const w = document.createTreeWalker(document.querySelector('main'), NodeFilter.SHOW_TEXT); let n;
  while ((n = w.nextNode())) { if (!n.textContent.trim()) continue; const el = n.parentElement, r = el.getBoundingClientRect();
    if (el.closest('svg') || r.bottom < bar || r.top > vh || r.right < 0 || r.left > vw || r.width < 1 || !vis(el)) continue;
    let k = parseFloat(getComputedStyle(el).fontSize); for (let e = el; e; e = e.parentElement) { const sc = getComputedStyle(e).scale; if (sc && sc !== 'none') k *= parseFloat(sc); }
    k = Math.round(k * 2) / 2; (out[k] = out[k] || []).push(n.textContent.trim().slice(0, 18)); }
  return out; })()"""
pct = lambda v: (float(v[:-1]) if isinstance(v, str) and v.endswith("%") else None)
num = lambda v: (float(v.rstrip("%px")) if isinstance(v, str) and v.rstrip("%px").lstrip("-").replace(".", "", 1).isdigit() else None)


@check
async def stack_scene(b):
    """17 Dec 2026 (rooms/arch). Until now this check held hc26r/hc27's pinned scene, "the hero plate becomes the
    explorer" (.stack-scene, --scene-p, the ink's edge at the boundary plane). That scene left the page: Platform's first
    screen and §01 are one pinned three.js room, the building in section, and the explorer is how a reader travels it.
    The check holds the new scene to the same standard, point for point.
    With a renderer that runs the room (--gpu), 1440 x 900, motion on: the stage is stuck at the top at every station and
    the room's station follows the scroll (within .05 once settled; was --scene-p within .02 of the travel); at station 0
    the H1 is on screen, its link can be hit and no explorer row can; at station 1 the eight rows can be hit and none is
    open; at stations 2-5 and 7-10 exactly that floor's layer is open with its words shown; at station 6 the boundary row
    is marked and no layer is open (was: the eight plate layers on the eight rows, the ink's edge level with the boundary);
    at no station is a text of the first screen or the explorer half shown (opacity between 0 and 1; was: no HTML text
    fades at .2, .5, the hold, .9); stations 1, 3, 6 and 9 show at most four type sizes (was: at .3, the hold, .9); the
    explorer has no card frame (was: at 1). The ways in: "Take the stack apart" and the address #architecture land on the
    first layer (station 1); pressing a layer in the index takes the page to that layer's floor with it
    open, and pressing the boundary row to station 5; Tab from the hero's link reaches the explorer with the room at the
    index or beyond; Shift+Tab back into the hero returns to station 0. Under reduced motion the stage pins and the words
    follow (was: nothing pins; the room's calm version is one still a station, which scroll_scenes holds).
    Where the room does not run (a software renderer such as CI's SwiftShader, no WebGL: .is-off), at 1440 x 900 and at
    999 x 900: nothing pins, the first screen (the poster loaded, the H1 on screen) and §01 are two blocks in order, and
    the explorer is arch.js's own with its eight layers (platform_spec holds it there). No longer held: "at 999 px wide
    nothing pins" (the room has a phone and tablet layout and pins at every width from 500 px of height)."""
    bad, notes = [], []
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    await until(pg, ROOM_SETTLED, 15000); await pg.wait_for_timeout(900)
    r0 = await pg.evaluate(ARCH_ROOM)
    if not r0: await ctx.close(); assert False, "stack_scene: no room on platform.html ([data-room-arch])"
    if not r0["poster"]: bad.append("platform.html@1440: the first screen's still (the room's poster) did not load")
    if r0["rows"] != 8: bad.append(f"platform.html@1440: the explorer has {r0['rows']} layer rows (8)")
    if not room_ran("platform.html@1440x900", not r0["off"], "the pinned travel through the ten stations"):
        await ctx.close()
        for w, h in ((1440, 900), (999, 900)):
            ctx, pg = await open_page(b, "platform.html", w, h)
            await until(pg, ROOM_SETTLED, 15000); await pg.wait_for_timeout(600)
            r = await pg.evaluate(ARCH_ROOM)
            await pg.evaluate("location.hash = '#architecture'"); await pg.wait_for_timeout(1200)
            ra = await pg.evaluate(ARCH_ROOM)
            await ctx.close()
            tag = f"platform.html@{w}x{h} (the room off)"
            if not r["off"]: bad.append(f"{tag}: the room runs here but not at 1440 x 900 on the same renderer"); continue
            if r["pos"] == "sticky": bad.append(f"{tag}: the stage still pins")
            if not r["poster"] or not (r["h1"][1] > 0 and r["h1"][0] < r["H"]): bad.append(f"{tag}: the first screen is not whole (poster {r['poster']}, H1 {[round(x) for x in r['h1']]})")
            if r["heroB"] > r["archT"] + 1: bad.append(f"{tag}: the first screen ends at {r['heroB']:.0f}, under §01's top {r['archT']:.0f} (two blocks in order)")
            if r["rows"] != 8: bad.append(f"{tag}: {r['rows']} layer rows (8)")
            if abs(ra["archT"]) > ra["H"] * .5: bad.append(f"{tag}: the address #architecture lands with §01's top at {ra['archT']:.0f} px")
        assert not bad, "stack_scene:\n  " + "\n  ".join(bad[:24])
        print("stack_scene: on this renderer Platform's room stands down (.is-off): nothing pins, the first screen is its still, §01 follows in order with its eight layers, #architecture lands on it (the room itself is judged with --gpu)")
        return
    LAYER = {1: 0, 2: 1, 3: 2, 4: 3, 6: 4, 7: 5, 8: 6, 9: 7}
    seen = []
    for st in range(0, 10):
        r = await room_to(pg, r0, st); tag = f"platform.html@1440 at station {st}"
        seen.append(round(r["s"], 2))
        if r["pos"] != "sticky" or abs(r["stTop"]) > 1: bad.append(f"{tag}: the stage is {r['pos']} at {r['stTop']:.0f} px (stuck at the top)")
        if abs(r["s"] - st) > 0.05: bad.append(f"{tag}: the room is at station {r['s']:.3f}")
        if r["part"]: bad.append(f"{tag}: text half shown at rest ({r['part'][:3]})")
        if st == 0:
            if not (r["h1"][1] > 0 and r["h1"][0] < r["H"]) or not r["hitLink"]: bad.append(f"{tag}: the H1 {[round(x) for x in r['h1']]} or its link (hit {r['hitLink']}) is not on the first screen")
            if r["hitRows"] or r["open"]: bad.append(f"{tag}: {r['hitRows']} explorer row(s) can be hit, open {r['open']} (none on the first screen)")
        elif st == 5:
            if not r["at"] or r["open"]: bad.append(f"{tag}: the boundary row marked {r['at']}, open {r['open']} (marked, no layer open)")
        else:
            if r["open"] != [LAYER[st]] or not r["panel"]: bad.append(f"{tag}: open {r['open']}, its words shown {r['panel']} (layer {LAYER[st] + 1:02d} alone, with its words)")
        if st and r["hitRows"] != 8: bad.append(f"{tag}: the index shows {r['hitRows']} of its 8 rows (whole at every stop)")
        if st in (1, 3, 5, 8):
            sz = await pg.evaluate(TYPE_SIZES)
            if len(sz) > 4: bad.append(f"{tag}: {len(sz)} type sizes on the screen ({ {k: v[:2] for k, v in sz.items()} })")
            notes.append(f"{st}: sizes {sorted(float(k) for k in sz)}")
        if st == 3:
            bw, bc, br = r["frame"]
            if bw == "?": bad.append(f"{tag}: no explorer (#architecture .arch)")
            elif not (float(bw.rstrip("px") or 0) == 0 or bc.replace(" ", "") in ("transparent", "rgba(0,0,0,0)")) or float(br.rstrip("px") or 0) > 0: bad.append(f"{tag}: the explorer is framed (border {bw} {bc}, radius {br})")
    notes.insert(0, f"stations {seen}")
    # the ways in: the hero's link, the index, Tab into the explorer, Shift+Tab back
    await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(1200)
    await pg.click("[data-room-arch] .ra-first a[href='#architecture']", timeout=15000); await pg.wait_for_timeout(2600)
    r = await pg.evaluate(ARCH_ROOM)
    if abs(r["s"] - 1) > 0.06 or r["hitRows"] != 8: bad.append(f"platform.html@1440: 'Take the stack apart' landed at station {r['s']:.2f} with {r['hitRows']} rows to hit (1: layer 01, the index's eight rows)")
    for k, st in ((6, 8), (1, 2)):
        await pg.click(f"#arch0-b{k + 1}", timeout=15000); await pg.wait_for_timeout(3200)
        r = await pg.evaluate(ARCH_ROOM)
        if abs(r["s"] - st) > 0.06 or r["open"] != [k]: bad.append(f"platform.html@1440: pressing layer {k + 1:02d} in the index: the room at station {r['s']:.2f}, open {r['open']} (station {st}, that layer open)")
    await pg.click("#architecture .arch-bound", timeout=15000); await pg.wait_for_timeout(3200)
    r = await pg.evaluate(ARCH_ROOM)
    if abs(r["s"] - 5) > 0.06 or not r["at"]: bad.append(f"platform.html@1440: pressing the boundary row: the room at station {r['s']:.2f}, marked {r['at']} (station 5)")
    await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(1200)
    await pg.focus("[data-room-arch] .ra-first a[href='#architecture']")
    for _ in range(14):
        await pg.keyboard.press("Tab"); await pg.wait_for_timeout(150)
        if await pg.evaluate("!!document.activeElement && !!document.activeElement.closest('#architecture .arch')"): break
    await pg.wait_for_timeout(1400)
    r = await pg.evaluate(ARCH_ROOM)
    if not (r["act"] and r["act"][2]) or r["s"] < 0.94: bad.append(f"platform.html@1440: Tab into the explorer: focus on {r['act']}, the room at station {r['s']:.2f} (the index or beyond)")
    for _ in range(14):
        await pg.keyboard.press("Shift+Tab"); await pg.wait_for_timeout(150)
        if await pg.evaluate("!!document.activeElement && !!document.activeElement.closest('.ra-first')"): break
    await pg.wait_for_timeout(1600)
    r = await pg.evaluate(ARCH_ROOM)
    if not (r["act"] and r["act"][1]) or r["s"] > 0.06: bad.append(f"platform.html@1440: Shift+Tab back into the hero: focus on {r['act']}, the room at station {r['s']:.2f} (0)")
    await ctx.close()
    ctx, pg = await open_page(b, "platform.html#architecture", 1440, 900)
    await until(pg, "(() => { const h = document.querySelector('[data-room-arch]'); return !!h && h.classList.contains('is-on'); })()", 15000); await pg.wait_for_timeout(2400)
    r = await pg.evaluate(ARCH_ROOM)
    if abs(r["s"] - 1) > 0.06 or r["hitRows"] != 8: bad.append(f"platform.html#architecture@1440: the address landed at station {r['s']:.2f} with {r['hitRows']} rows to hit (1: the index)")
    await ctx.close()
    ctx, pg = await open_page(b, "platform.html", 1440, 900, reduced=True)
    await until(pg, ROOM_SETTLED, 15000); await pg.wait_for_timeout(900)
    r0 = await pg.evaluate(ARCH_ROOM); r = await room_to(pg, r0, 7)
    await ctx.close()
    if r["pos"] != "sticky" or r["open"] != [5] or not r["panel"] or r["part"]: bad.append(f"platform.html@1440 reduced motion at station 7: the stage {r['pos']}, open {r['open']}, words shown {r['panel']}, half shown {r['part'][:2]} (pinned, layer 06 open with its words, nothing half shown)")
    assert not bad, "stack_scene:\n  " + "\n  ".join(bad[:24])
    print(f"stack_scene: Platform's room is one pinned travel the explorer follows: every station at rest whole, at most four type sizes, links, the address, the index and Tab land where they point, Shift+Tab at the start ({'; '.join(notes)})")


TRUST_SCENE = r"""(() => { const s = document.querySelector('#control .tr-cpl'); if (!s) return null; const r = s.getBoundingClientRect();
  const pl = s.querySelector('.tr-pl'), rj = s.querySelector('.tr-h .tr-rj'), M = e => { const t = e && getComputedStyle(e).transform; return !t || t === 'none' ? [1, 0, 0, 1, 0, 0] : (m => [m.a, m.b, m.c, m.d, m.e, m.f])(new DOMMatrixReadOnly(t)); };
  return { top: r.top + scrollY, h: r.height, p: +getComputedStyle(s).getPropertyValue('--scene-p'), anims: s.getAnimations({ subtree: true }).length,
    pl: pl ? { x: M(pl)[4], a: parseFloat(getComputedStyle(pl).getPropertyValue('--a')), shown: getComputedStyle(pl).display !== 'none' && !!pl.getClientRects().length } : null,
    rj: rj && rj.getClientRects().length ? M(rj) : null, dots: [...s.querySelectorAll('.tr-sd')].filter(e => e.getClientRects().length).map(e => +getComputedStyle(e, '::after').opacity) }; })()"""
TRAIL_SCENE = "(() => { " + CLIP_SIDE + r""" const s = document.querySelector('#verification .pf-trail'); if (!s) return null; const r = s.getBoundingClientRect();
  return { top: r.top + scrollY, h: r.height, p: +getComputedStyle(s).getPropertyValue('--scene-p'), anims: s.getAnimations({ subtree: true }).length,
    oks: [...s.querySelectorAll('.pf-ok')].map(e => side(e, 1)), first: side(s.querySelector('.pf-ok[style*="--k:0"]'), 1) }; })()"""


@check
async def plate_scenes(b):
    """hc26r (integrate, standing in for tests; proof's request, RETHINK-hc26 PROOF-1 and PROOF-2, under EVOLVE's "Owner, 8
    Nov" motion conditions): Trust §02's control plane (#control .tr-cpl) and Proof §01's paper trail (#verification
    .pf-trail) play as the reader scrolls them in (bare data-scene on the primitive; they were played once by
    OXA.actOnce). At 1440 x 900 and 390 x 844 (touch, DPR 2): before its range (--scene-p 0) Trust's proposal stands at the
    layer's start (.tr-pl translated to its --a) and the off-list block sits on the layer (a transform), or on a phone the
    first station's mark is lit and the others not; Proof's first confirmation is clipped away (right inset 100%). Past
    its range (--scene-p 1), the scene top at 15% of the screen, each drawing equals, pixel for pixel, the same scroll
    under reduced motion (no more than 0.05% of its pixels off by more than 8 levels), and all ten confirmations are
    whole. Under reduced motion neither drawing runs an animation and both read --scene-p 1."""
    import io
    from PIL import Image, ImageChops
    bad, notes = [], []
    for w, h, dpr, touch in ((1440, 900, 1, False), (390, 844, 2, True)):
        shots = {}
        for reduced in (False, True):
            for path, probe, sel in (("trust.html", TRUST_SCENE, "#control .tr-cpl"), ("evidence.html", TRAIL_SCENE, "#verification .pf-trail")):
                tag = f"{path}@{w}x{h}{' reduced' if reduced else ''}"
                ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch, reduced=reduced)
                if path == "evidence.html":   # 17 Dec 2026 (proof, the evidence room): where the room is pinned, its leaves and its thread are this scene
                    st = await proof_room_state(pg)
                    if st:
                        more, note = await proof_room_trail(pg, tag, st)
                        bad += more; notes.append(note); await ctx.close(); continue
                g = await pg.evaluate(probe)
                if not g: bad.append(f"{tag}: no {sel}"); await ctx.close(); continue
                if not reduced:
                    await pg.evaluate(f"window.scrollTo({{top: {max(0, round(g['top'] - h - 40))}, behavior: 'instant'}})"); await pg.wait_for_timeout(400)
                    r = await pg.evaluate(probe)
                    if g["top"] - h - 40 <= 0: notes.append(f"{tag}: on the first screen, no 'before'")
                    elif r["p"] > 0.001: bad.append(f"{tag}: before its range --scene-p is {r['p']:.3f} (0)")
                    if g["top"] - h - 40 <= 0: pass
                    elif path == "trust.html":
                        if w >= 1000:
                            if not r["pl"] or abs(r["pl"]["x"] - r["pl"]["a"]) > 0.5: bad.append(f"{tag}: before its range the proposal is not at the layer's start ({r['pl']})")
                            if not r["rj"] or r["rj"] == [1, 0, 0, 1, 0, 0]: bad.append(f"{tag}: before its range the off-list block is not on the layer ({r['rj']})")
                        elif not r["dots"] or r["dots"][0] < 0.99 or any(x > 0.01 for x in r["dots"][1:]): bad.append(f"{tag}: before its range the stations' marks read {r['dots']} (the first lit, the others not)")
                    elif (pct(r["first"]) or 0) < 99.5: bad.append(f"{tag}: before its range the first confirmation is not clipped away ({r['first']})")
                await pg.evaluate(f"window.scrollTo({{top: {round(g['top'] - h * .15)}, behavior: 'instant'}})"); await pg.wait_for_timeout(1200)
                r = await pg.evaluate(probe)
                if abs(r["p"] - 1) > 0.001: bad.append(f"{tag}: past its range --scene-p is {r['p']:.3f} (1)")
                if reduced and r["anims"]: bad.append(f"{tag}: {r['anims']} animation(s) run under reduced motion")
                if path == "evidence.html" and (len(r["oks"]) != 10 or any(num(x) is None or num(x) > 0.5 for x in r["oks"])): bad.append(f"{tag}: past its range not all ten confirmations are whole ({r['oks']})")
                box = await pg.evaluate("(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [Math.max(0, r.left), Math.max(0, r.top), Math.min(r.right, innerWidth) - Math.max(0, r.left), Math.min(r.bottom, innerHeight) - Math.max(0, r.top)]; }", sel)
                img = await pg.screenshot(clip={"x": box[0], "y": box[1], "width": box[2], "height": box[3]}, animations="disabled", timeout=60000)
                shots[(path, reduced)] = Image.open(io.BytesIO(img)).convert("RGB")
                await ctx.close()
        for path in ("trust.html", "evidence.html"):
            a, z = shots.get((path, False)), shots.get((path, True))
            if not a or not z: continue
            if a.size != z.size: bad.append(f"{path}@{w}x{h}: the scene's end is {a.size}, under reduced motion {z.size}"); continue
            d = ImageChops.difference(a, z).convert("L").point(lambda v: 255 if v > 8 else 0)
            off, total = d.histogram()[255], a.size[0] * a.size[1]
            if off > total * 0.0005: bad.append(f"{path}@{w}x{h}: the scene's end is not the still: {off} of {total} pixels off by more than 8 levels")
            notes.append(f"{path.split('.')[0]} {w}: {off} of {total} px off")
    assert not bad, "plate_scenes:\n  " + "\n  ".join(bad[:24])
    print(f"plate_scenes: Trust's control plane and Proof's paper trail start at their first frame and end on their stills ({'; '.join(notes)})")


# 17 Dec 2026 (rooms/lifecycles): the hero's ring drawing is the page's room now (section[data-room]; room-lifecycles.js)
LR_STATE = r"""(() => { const r = document.querySelector('[data-room]'), l = window.__lr; if (!r) return null;
  const m = r.querySelector('.lr-motion'), cv = r.querySelector('.lr-cv'), po = r.querySelector('.lr-poster');
  const shown = el => !!el && !el.hidden && getComputedStyle(el).display !== 'none';
  return { cls: r.className, live: r.classList.contains('is-live') && r.classList.contains('is-on'), off: r.classList.contains('is-off'), calm: r.classList.contains('is-calm'),
    frames: l ? l.frames : -1, motion: shown(m) ? m.textContent.trim() : null, canvas: shown(cv), poster: !!po && po.complete && po.naturalWidth > 0 && shown(po),
    rail: [...r.querySelectorAll('.lr-rail > li')].findIndex(li => li.classList.contains('is-on')),
    beats: [...r.querySelectorAll('.lr-beats > li')].filter(li => +getComputedStyle(li).opacity > 0.9 && getComputedStyle(li).display !== 'none').map(li => (li.querySelector('h3, .lr-h') || li).textContent.replace(/\s+/g, ' ').trim()),
    h1: (r.querySelector('h1') || r).textContent.replace(/\s+/g, ' ').trim() }; })()"""
LR_READY = "(() => !!(window.__lr && window.__lr.ready))()"   # every texture, mesh and font the room asked for has arrived
LR_SETTLED = "(() => { const r = document.querySelector('[data-room]'); return !!r && ((r.classList.contains('is-live') && r.classList.contains('is-on')) || r.classList.contains('is-off')); })()"
# scrolls to the footer and answers with the room's frame counter at the moment the room is told that it has left the
# screen (-1 if nobody is told within `ms`). The room hears it from its IntersectionObserver (room-lifecycles.js,
# rootMargin '80px'); this one watches the same element with the same margin, and one task tells every observer of a document.
LR_LEFT = """(ms) => new Promise((res) => { const io = new IntersectionObserver((es) => { if (es[es.length - 1].isIntersecting) return; io.disconnect(); res(window.__lr.frames); }, { rootMargin: '80px' });
  io.observe(document.querySelector('[data-room]')); setTimeout(() => { io.disconnect(); res(-1); }, ms);
  scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }); })"""


# Lifecycles at its introduction: the bar, the foot, and every block of the introduction that is not whole between them
LC_INTRO = """() => { const q = s => document.querySelector(s), nav = q('.nav').getBoundingClientRect().bottom, foot = q('.lr-foot').getBoundingClientRect().top, i = q('.lr-intro');
  const box = e => { const n = document.createRange(); n.selectNodeContents(e); const r = n.getBoundingClientRect(); return [Math.round(r.top), Math.round(r.bottom), Math.round(r.right)]; };
  return { off: q('.lr').classList.contains('is-off'), shown: +getComputedStyle(i).opacity, nav: Math.round(nav), foot: Math.round(foot),
    out: [['heading', 'h2'], ['line', '.ch-line'], ['basket drawing', '.lc-mech'], ['six gates', '.lr-map']].map(([n, s]) => [n, ...box(i.querySelector(s))]).filter(([, t, b, r]) => t < nav || b > foot || r > innerWidth) }; }"""


async def lc_intro(b, bad):
    """22 Dec 2026: the introduction of Lifecycle 01 stands whole between the bar and the foot wherever the stage
    is pinned. It was centred in the whole stage: its heading ran under the bar at 1024 x 600, on every laptop window under
    about 730 px high, and on phones under about 600."""
    said = []
    async def one(w, h):
        ctx, pg = await open_page(b, "lifecycles.html", w, h, touch=w < 500, reduced=True)
        await until(pg, "document.querySelector('.lr').matches('.is-off, .is-on')", patience(20000))
        await pg.evaluate("(() => { const r = document.querySelector('[data-room]'); if (!r.matches('.is-off')) scrollTo({ top: r.offsetTop + (r.offsetHeight - innerHeight) / 9, behavior: 'instant' }); })()")
        await until(pg, f"(() => {{ const g = ({LC_INTRO})(); return g.off || g.shown > .98; }})()", patience(5000))
        g = await pg.evaluate(LC_INTRO); await ctx.close()
        if not g["off"] and (g["out"] or g["shown"] < .98): bad.append(f"lifecycles.html@{w}x{h}: at the introduction these are not whole between the bar ({g['nav']}) and the foot ({g['foot']}), as [name, top, bottom, right]: {g['out']} (shown {g['shown']})")
        said.append(f"{w}x{h}{' ordinary' if g['off'] else ''}")
    for w, h in ((1024, 600), (1024, 680), (1280, 580), (1280, 680), (1440, 720), (1536, 730), (1920, 700), (320, 568), (375, 553), (390, 600), (430, 640)):
        await gathered(bad, f"lifecycles.html@{w}x{h}", lambda: one(w, h))
    print("lc_intro: whole between the bar and the foot at", ", ".join(said))


async def lc_label(b, bad):
    """Governance's first screen on phones: the order's own label (its number, what it is) stands over the gate and never on the
    headline, which takes four lines since 23 Dec 2026 (at 375 x 553 the label lay on the first of them)."""
    for w, h in ((320, 568), (360, 560), (375, 553), (390, 664), (390, 844)):
        ctx, pg = await open_page(b, "lifecycles.html", w, h, touch=True)
        if await until(pg, "(() => { const r = document.querySelector('.lr'); return r.matches('.is-off') ? 'off' : r.matches('.is-on') && +getComputedStyle(document.querySelector('.lr-tag')).opacity > .5 ? 'on' : ''; })()", patience(20000)) == "on":
            r = await pg.evaluate("(() => { const t = document.querySelector('.lr-tag'), a = t.getBoundingClientRect(), h = document.querySelector('.lr h1').getBoundingClientRect(); return [+getComputedStyle(t).opacity, a.bottom, h.top, a.width]; })()")
            if r[0] > .05 and r[1] > r[2] - 2: bad.append(f"lifecycles.html@{w}x{h}: the order's label (foot {r[1]:.0f}) lies on the headline (top {r[2]:.0f})")
        await ctx.close()


@check
async def lc_hero_once(b):
    """hc26r (integrate, standing in for tests; platform's optional request, RETHINK-hc26 PLAT-2): Lifecycles' hero ring
    ran its one proposal once, quietly: its six gates lit 01 -> 06 in order and it ended on its green block; under
    reduced motion and without JavaScript the block was there at once and nothing ran; the visitor's own hand kept it
    from running.
    17 Dec 2026 (rooms/lifecycles): the hero is the page's room, a live three.js scene in which an action is followed
    through the same six gates to the record. The same is asked of it, in its own terms. At 1440 x 900 with motion,
    within 20 s of load the room is live and drawing (.is-live.is-on, its frame counter rising) or has stood down
    cleanly (.is-off: the ordinary section over its poster; a renderer too slow to start in nine seconds, as CI's may
    be), never neither and never both. Live: the rail's six buttons take the reader to the gates 01 -> 06 in order,
    each lighting its own number and showing its own gate's words and no other's, and (round 2, one story per frame)
    in the picture that gate alone is lit and the label on the action, when shown, names it; no frame is drawn once
    the room has been told that it is off screen (its IntersectionObserver's notice, which follows the frame that
    carries the scroll). Live on a GPU (--gpu; the room must not be calm there): 'Pause motion' is shown and is the visitor's
    hand: it reads 'Play motion' and no frame is drawn in 1.5 s at rest, and 'Play motion' starts the clock again.
    Live in software (CI's SwiftShader): the room may judge its renderer too slow for travel and stand calm (.is-calm:
    one still per station, as under reduced motion); then it shows no motion control and draws no frame in 1.5 s at
    rest. Reduced motion: no motion control and no frame drawn in 3 s at rest (one still per station). Without WebGL:
    the room stands down whole (.is-off over its poster, the seven items of its list shown, no canvas, no control, no
    page error). Without
    JavaScript: the poster is loaded and shown, the headline is the owner's line, all six gates' words are on the page."""
    bad, notes = [], []
    lim = lambda ms: int(ms * max(1.0, MODE["throttle"]))
    H1 = "Governed lifecycles: Every lifecycle, secured from signal to record."
    await lc_intro(b, bad)
    await lc_label(b, bad)
    ctx, pg = await open_page(b, "lifecycles.html", 1440, 900)
    if not await until(pg, LR_SETTLED, lim(20000), 100): bad.append(f"1440: 20 s after load the room is neither live nor stood down ({await pg.evaluate(LR_STATE)})")
    s = await pg.evaluate(LR_STATE)
    if s["h1"] != H1: bad.append(f"1440: the headline reads {s['h1']!r}")
    if s["live"] and s["off"]: bad.append(f"1440: the room is live and off at once ({s['cls']})")
    if s["off"]:
        room_ran("lifecycles.html@1440x900", False, "the six gates in order, the pause control, no frame off screen")
        if not s["poster"]: bad.append("1440: the room stood down and its poster is not shown")
        if len(s["beats"]) != 7: bad.append(f"1440: the room stood down and its list shows {s['beats']}")
        notes.append("the room stood down on this renderer (the ordinary section, poster shown)")
    elif s["live"]:
        soft = s["calm"]   # the room has judged its renderer too slow for travel: one still per station
        if soft and MODE["gl"] == "gpu": bad.append(f"1440: on a GPU the room stands calm without reduced motion ({s['cls']})")
        if soft:
            assert await until(pg, LR_READY, patience(20000)), "Lifecycles at 1440: calm room assets did not settle"
            await pg.wait_for_timeout(lim(1200))
            await wait_frames(pg, "Lifecycles at 1440, calm room")
        f0 = (await pg.evaluate(LR_STATE))["frames"]; await pg.wait_for_timeout(lim(1500)); f1 = (await pg.evaluate(LR_STATE))["frames"]
        if soft:
            if f1 != f0 or s["motion"] is not None: bad.append(f"1440: the calm room drew {f1 - f0} frame(s) in 1.5 s at rest and its motion control reads {s['motion']!r} (want none of either)")
        else:
            if f1 <= f0: bad.append(f"1440: the room is live and no frame was drawn in 1.5 s ({f0} -> {f1})")
            if s["motion"] != "Pause motion": bad.append(f"1440: the motion control reads {s['motion']!r} (want 'Pause motion')")
        await pg.evaluate("(() => { const r = document.querySelector('[data-room]'); scrollTo({ top: r.offsetTop + (r.offsetHeight - innerHeight) * 2 / 9, behavior: 'instant' }); })()")
        await until(pg, "document.querySelector('[data-room]').classList.contains('in-story')", lim(4000), 50)
        seen, orders = [], []
        for k in range(6):
            await pg.click(f".lr-rail > li:nth-child({k + 1}) button", timeout=lim(8000))
            want = f"(() => {{ const s = {LR_STATE}; return s.rail === {k} && s.beats.length === 1 && s.beats[0] === '{GATES[k]}'; }})()"
            ok = await until(pg, want, lim(8000), 50)
            st = await pg.evaluate(LR_STATE); seen.append(st["beats"])
            if not ok: bad.append(f"1440: gate {k + 1:02d} on the rail: the rail lights item {st['rail']} and the words shown are {st['beats']} (want {GATES[k]!r} alone)")
            # round 2 (one story per frame): the lit gate in the picture and the label on the action name the same gate as the
            # rail and the words; every other gate's lamp and sign stand dark until the reader is handed over to it
            await until(pg, f"(() => window.__lr.lit[{k}] > 0.9 && window.__lr.lit.every((v, i) => i === {k} || v < 0.2))()", lim(3000), 50)   # the lamps follow within a breath
            await until(pg, "+document.querySelector('.lr-tag').style.opacity > 0.5", lim(3000), 50)   # the label comes with the picture (in the calm room after its crossfade)
            one = await pg.evaluate("(() => { const t = document.querySelector('.lr-tag'); return { lit: window.__lr.lit, tag: t && +t.style.opacity > 0.5 ? t.dataset.gate : '', order: t && +t.style.opacity > 0.5 ? [...t.children].slice(0, 2).map(e => e.textContent.trim()).join(' ') : '' }; })()")
            orders.append(one["order"])
            if not (one["lit"][k] > 0.9 and all(v < 0.2 for i, v in enumerate(one["lit"]) if i != k)): bad.append(f"1440: gate {k + 1:02d} on the rail: the gates' lamps stand at {[round(v, 2) for v in one['lit']]} (want this gate lit and the others dark)")
            if one["tag"] and one["tag"].lower() != f"{k + 1:02d} {GATES[k]}".lower(): bad.append(f"1440: gate {k + 1:02d} on the rail: the label on the action reads {one['tag']!r}")
        # 22 Dec 2026 (quality round): the label had read CREATE at Signal and REDEEM from Predict on. One order is followed:
        # one number and one direction, on the label at every gate; and the way to the simulation is on the screen all along
        if orders != ["P-47524 Create"] * 6: bad.append(f"1440: the order followed is not one and the same at the six gates: {orders}")
        skip = await pg.evaluate("(() => { const a = document.querySelector('.lr-skip'), r = a.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [a.getAttribute('href'), !!e && a.contains(e)]; })()")
        if skip != ["#desk", True]: bad.append(f"1440: at the last gate the way to the simulation is not in reach ({skip})")
        paused = "-"
        if not soft:
            await until(pg, "(() => Math.abs(window.__lr.s - 8) < 0.002)()", lim(8000), 50)   # at rest: the camera has arrived at the last gate (the reader's own scroll moves the picture, paused or not)
            await pg.click(".lr-motion", timeout=lim(8000)); await pg.wait_for_timeout(lim(700))
            p0 = await pg.evaluate(LR_STATE); await pg.wait_for_timeout(1500); p1 = await pg.evaluate(LR_STATE)
            if p0["motion"] != "Play motion" or p1["frames"] - p0["frames"] > 1: bad.append(f"1440: after 'Pause motion' the control reads {p0['motion']!r} and {p1['frames'] - p0['frames']} frame(s) were drawn in 1.5 s at rest")
            await pg.click(".lr-motion", timeout=lim(8000)); await pg.wait_for_timeout(lim(1200)); p2 = await pg.evaluate(LR_STATE)
            if p2["motion"] != "Pause motion" or p2["frames"] <= p1["frames"]: bad.append(f"1440: after 'Play motion' the control reads {p2['motion']!r} and {p2['frames'] - p1['frames']} frame(s) were drawn")
            paused = p1["frames"] - p0["frames"]
        # Off screen: the room is told by its IntersectionObserver, and the browser delivers that notice after the animation
        # frame that carries the scroll (on a busy main thread, one frame later still). Until then the loop cannot know, and
        # a frame asked for while the room was on screen may still be drawn. This count used to start a fixed 0.8 s after
        # the scroll; under software GL that frame can come later than that (measured at 1.1 s), and CI counted it in 2 runs
        # of 3. The count starts at the notice itself now (LR_LEFT), and from there not one frame may be drawn.
        o0 = await pg.evaluate(LR_LEFT, lim(8000))
        if o0 < 0: bad.append("1440: 8 s after the scroll to the footer no IntersectionObserver has been told that the room is off screen"); o0 = (await pg.evaluate(LR_STATE))["frames"]
        await pg.wait_for_timeout(1500); o1 = (await pg.evaluate(LR_STATE))["frames"]
        if o1 != o0: bad.append(f"1440: {o1 - o0} frame(s) were drawn in 1.5 s after the room was told that it is off screen")
        notes.append(f"{'live and calm (software rendering)' if soft else 'live'}: {f1 - f0} frames in 1.5 s, gates {' '.join(x[0] if x else '-' for x in seen)}, paused {paused}, off screen {o1 - o0}")
    await ctx.close()
    ctx, pg = await open_page(b, "lifecycles.html", 1440, 900, reduced=True)
    await until(pg, LR_SETTLED, lim(20000), 100)
    s = await pg.evaluate(LR_STATE)
    if s["live"]:
        assert await until(pg, LR_READY, patience(20000)), "Lifecycles at 1440: reduced-motion room assets did not settle"
        await pg.wait_for_timeout(lim(2500))
        await wait_frames(pg, "Lifecycles at 1440, reduced motion")
        r0 = await pg.evaluate(LR_STATE); await pg.wait_for_timeout(3000); r1 = await pg.evaluate(LR_STATE)
        if not r0["calm"] or r0["motion"] is not None: bad.append(f"1440 reduced motion: the room is {r0['cls']!r} with the motion control {r0['motion']!r} (want .is-calm and no control)")
        if r1["frames"] != r0["frames"]: bad.append(f"1440 reduced motion: {r1['frames'] - r0['frames']} frame(s) were drawn in 3 s at rest")
        notes.append("reduced motion: still")
    elif not s["off"] or not s["poster"]: bad.append(f"1440 reduced motion: the room is neither live nor stood down over its poster ({s})")
    else: room_ran("lifecycles.html@1440x900 reduced", False, "that the room draws nothing at rest")
    await ctx.close()
    # without WebGL the room stands down whole: the ordinary section over its poster, every item of its list shown, no
    # empty canvas, no motion control, no page error (the principle of no_webgl: a page that cannot draw shows a complete picture)
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("(() => { const o = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function(k, ...a) { return /webgl/.test(k) ? null : o.call(this, k, ...a); }; })();")
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/lifecycles.html", wait_until="load")
    await until(pg, LR_SETTLED, lim(20000), 100)
    s = await pg.evaluate(LR_STATE)
    if not s["off"] or s["live"] or not s["poster"] or s["canvas"] or len(s["beats"]) != 7 or s["motion"] is not None or errs:
        bad.append(f"1440 without WebGL: the room is {s['cls']!r}, poster {s['poster']}, canvas shown {s['canvas']}, list {s['beats']}, motion control {s['motion']!r}, page errors {errs[:2]} (want .is-off over its poster, seven items, no canvas, no control, no error)")
    else: notes.append("without WebGL: the ordinary section over its poster")
    await ctx.close()
    ctx, pg = await open_page(b, "lifecycles.html", 1440, 900, js=False)
    await pg.wait_for_timeout(300)
    s = await pg.evaluate(LR_STATE)
    if not s["poster"] or s["h1"] != H1 or [x for x in s["beats"] if x in GATES] != GATES: bad.append(f"1440 no JavaScript: poster {s['poster']}, headline {s['h1']!r}, gates shown {s['beats']}")
    await ctx.close()
    assert not bad, "lc_hero_once:\n  " + "\n  ".join(bad)
    did = "Lifecycles' room runs by itself and shows the gates 01 -> 06 in order; the visitor can stop it; still under reduced motion" if any(x.startswith("live") for x in notes) else "Lifecycles' ordinary section stands over its poster where the room does not run"
    print(f"lc_hero_once: {did}; its poster and words without JS ({'; '.join(notes)})")


LAB_COPY = r"""(() => { const l = document.querySelector('[data-swarm-live]'), st = l && l.querySelector('[data-sw-stage]'), cv = l && l.querySelector('[data-sw-stage] canvas, canvas'); if (!st) return null;
  const r = st.getBoundingClientRect(); let lit = null;
  if (cv && cv.width) { try { const g = cv.getContext('2d'), W = cv.width, H = cv.height, x1 = Math.floor(W * .5), d = g.getImageData(0, 0, x1, H).data; lit = 0;
      for (let i = 0; i < d.length; i += 4) if (d[i] * .2126 + d[i + 1] * .7152 + d[i + 2] * .0722 > 70) lit++; } catch (e) { lit = -1; } }
  // hc30r (SYS-3, PLAT-1): the lab's one hedge is its foot caption: inside the root (Home) or the caption the root names
  // (aria-describedby; Platform's #sw-cap). None in the lab's head.
  const named = (l.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean).map(id => document.getElementById(id)).filter(Boolean);
  const il = [l, ...named].flatMap(root => [...root.querySelectorAll('*')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.includes('Illustrative'))));
  const onScreen = e => { const b = e.getBoundingClientRect(); return !!b.width && b.bottom > 0 && b.top < innerHeight; };
  const whole = e => { for (let x = e; x; x = x.parentElement) { const cs = getComputedStyle(x); if (+cs.opacity < .99 || cs.visibility === 'hidden') return false; } return true; };
  const shown = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0)) / Math.max(1, Math.min(r.height, innerHeight));
  return { c: (r.top + r.bottom) / 2, top: r.top + scrollY, h: r.height, H: innerHeight, copy: l.dataset.swCopy === undefined ? null : l.dataset.swCopy, lit, shown, q: l.dataset.swQuality === undefined ? null : l.dataset.swQuality,
           il: il.length, ilOn: il.some(onScreen), ilOk: il.some(e => onScreen(e) && whole(e)), ilHead: il.filter(e => e.closest('.sw-head')).length,
           ilText: il.length ? il[0].textContent.replace(/\s+/g, ' ').trim() : '' }; })()"""


LAB_QUALITY = "(() => { const l = document.querySelector('[data-swarm-live]'); return l ? l.dataset.swQuality || '' : ''; })()"


async def scroll_frames(pg, y0, y1, steps=40):
    """scrollTo from y0 to y1 in steps (a touch window ignores a wheel at the mouse's spot); the frame intervals after the first two"""
    await pg.evaluate(f"window.scrollTo({{top: {y0}, behavior: 'instant'}})"); await pg.wait_for_timeout(300)
    await pg.evaluate(FRAMES_ON)
    for k in range(1, steps + 1):
        await pg.evaluate(f"window.scrollTo({{top: {round(y0 + (y1 - y0) * k / steps)}, behavior: 'instant'}})"); await pg.wait_for_timeout(50)
    await pg.wait_for_timeout(600)
    return (await pg.evaluate("window.__fr"))[2:]


@check
async def lab_copy(b):
    """hc26r (integrate, standing in for tests; home's request, RETHINK-hc26 HOME-4, under EVOLVE's "Owner, 8 Nov" motion
    conditions): Platform §02 plays its own act of the swarm lab, the master agent copied out across the field. With
    reduced motion, and after Pause motion or Emergency halt, data-sw-copy reads "1.00" at once. Home's lab never carries
    data-sw-copy. hc27 (integrate, standing in for home and tests; the director's HC27 2: Platform's lab rests in its own
    pose): at 1440 x 900 with the act done Platform's lab names no gate and no boundary (the gate list and the "Boundary"
    tag at opacity 0) until "Follow a proposal" is pressed (both back at 1); Home's lab names them at rest. The resting
    drawing itself (the master's track, its origin, the fan) is judged on renders, not here.
    hc30r (HOME-2, PLAT-1, SYS-3; integrate, standing in for tests, on platform's and home's requests; TESTS.md section
    53). Three things the check read are staged another way, and each keeps its principle:
    - The act is on a clock, once, not tied to the scroll (RETHINK-hc30 rule 1: every frame of it is a whole picture; it
      was data-sw-copy = p at four scroll positions). On platform.html at 1440 x 900 and 390 x 844 (touch): with the lab
      started and a fifth of its stage on screen the act has not begun (data-sw-copy "0.00", and it stays there); brought
      to the middle of the screen it runs 0 -> 1 without ever falling, reads "1.00" within 1.5 s of arriving (x the
      throttle) and still reads "1.00" after the page has left and come back.
    - The field is never empty (it was: next to nothing lit at .1, four times as much at 1; the wide lab only, as before):
      waiting, before its act, the field's half of the canvas already holds at least 60% of the lit pixels it holds at
      rest, and at rest it holds no fewer than nine tenths of that.
    - The hedge is the lab's foot caption, not a word in its head (it was: "Illustrative" inside the lab's root, visible
      at every scroll position): the lab names its caption (aria-describedby), the caption opens "Illustrative", no hedge
      stands in the lab's head, and whenever the caption is on screen it is whole (never faded or hidden); it is read
      on screen at rest at both widths. check_static `hedges` holds the words.
    Through the act, no frame over 33 ms (x the throttle; judged with --gpu only, as before)."""
    bad, notes = [], []
    lim = 33.4 * max(1.0, MODE["throttle"])
    copy = "(() => { const l = document.querySelector('[data-swarm-live]'); return l.dataset.swCopy === undefined ? null : l.dataset.swCopy; })()"
    WATCH = "(() => { const l = document.querySelector('[data-swarm-live]'), R = window.__cp = []; const f = () => { R.push(l.dataset.swCopy === undefined ? -1 : +l.dataset.swCopy); if (R.length < 2400) requestAnimationFrame(f); }; requestAnimationFrame(f); })()"
    async def wait_at(pg, h):
        """come down to the lab from above and stop where a fifth of its stage shows: it starts, its act does not"""
        g = await pg.evaluate(LAB_COPY)
        if not g: return None, None
        y = 0
        for f in (1.6, 1.2):
            await pg.evaluate(f"window.scrollTo({{top: {round(g['top'] + g['h'] / 2 - f * h)}, behavior: 'instant'}})"); await pg.wait_for_timeout(500)
        for _ in range(3):  # three times: the page above the lab may still settle by a few pixels
            g = await pg.evaluate(LAB_COPY); y = round(g["top"] - h + 0.2 * min(g["h"], h))
            await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(450)
        assert await until(pg, "!!document.querySelector('[data-swarm-live].sw-on')", patience(10000)), (tag, "lab did not start before the quality reading")
        await pg.wait_for_timeout(400)
        # 19 Dec 2026. The lab's governor steps its drawing quality down where frames are slow (data-sw-quality; on a
        # software renderer from 2 to 1 about three seconds after the lab starts, then to 0), and at quality 2 it draws
        # two parts an agent: the field's half held 111 to 127 thousand lit pixels at 2 and 99 thousand at 1 and at 0.
        # The reading taken here, 0.4 s after the start, fell before that step on some runs and after it on others, and
        # "at rest no fewer than nine tenths of what it opened on" failed whenever it fell before (one run in three on
        # the tree of 18 Dec, five in five under load). So the field is read once the governor has held its quality
        # for 2.5 s (its steps are 1.5 s apart at the least; twenty seconds at most). The act does not begin meanwhile:
        # the caller holds that next
        q, since, end = await pg.evaluate(LAB_QUALITY), time.monotonic(), time.monotonic() + patience(20000) / 1000
        while time.monotonic() < end:
            await pg.wait_for_timeout(250)
            q2 = await pg.evaluate(LAB_QUALITY)
            if q2 != q: q, since = q2, time.monotonic()
            if q and time.monotonic() - since >= 2.5:
                sample = await pg.evaluate(LAB_COPY)
                if sample["q"] == q: return sample, y
                q, since = sample["q"], time.monotonic()
        raise AssertionError(f"{tag}: drawing quality did not settle for 2.5 s (last reading {q!r})")

    # The act runs only once. If the governor steps between the two readings, the wide visit is made again on a fresh page
    # with every frame held over 25 ms: the governor then goes to its lowest quality before the first reading and stays
    # there, so the second visit compares like with like. Its frame times are its own doing and are not judged.
    HELD = "(() => { const f = () => { const t = performance.now(); while (performance.now() - t < 25); requestAnimationFrame(f); }; requestAnimationFrame(f); })()"
    visits = [(1440, 900, False, 1), (390, 844, True, 1)]
    while visits:
        w, h, touch, attempt = visits.pop(0)
        tag = f"platform.html@{w}x{h}"
        ctx, pg = await open_page(b, "platform.html", w, h, dpr=2 if touch else 1, touch=touch, init=HELD if attempt > 1 else None)
        r0, y_wait = await wait_at(pg, h)
        if not r0: bad.append(f"{tag}: no swarm lab"); await ctx.close(); continue
        if not await pg.evaluate("!!document.querySelector('[data-swarm-live].sw-on')"): bad.append(f"{tag}: the lab did not start with a fifth of its stage on screen")
        # waiting: the act has not begun, and does not begin on its own
        held = [await pg.evaluate(copy)]
        for _ in range(6): await pg.wait_for_timeout(100); held.append(await pg.evaluate(copy))
        if any(v != "0.00" for v in held): bad.append(f"{tag} waiting ({r0['shown']:.2f} of the stage on screen): data-sw-copy reads {sorted(set(map(str, held)))} (0.00 until the stage stands on screen)")
        lit0 = r0["lit"]
        # the act: the stage's centre brought to the middle of the screen
        await pg.evaluate(WATCH)
        y_mid = round(r0["top"] + r0["h"] / 2 - h / 2)
        fr = await scroll_frames(pg, y_wait, y_mid, steps=16)
        # the act is on a clock, and the page can only say "1.00" in a frame. Under software GL a frame of the lab's field
        # takes up to a second and more (the note below): there the limit is the clock's 1.5 s and the longest frame seen
        # through the act (five seconds of it at most; a hang fails below). On a GPU it is 1.5 s, as before
        late = 0 if MODE["gl"] == "gpu" else min(5000, max(fr) if fr else 0)
        done = await until(pg, copy + " === '1.00'", int(900 * max(1.0, MODE["throttle"]) + late), 50)
        seq = [v for v in await pg.evaluate("window.__cp") if v >= 0]
        if not done: bad.append(f"{tag}: data-sw-copy reads {await pg.evaluate(copy)!r} {(1500 + late) / 1000:.1f} s after the stage reached the middle of the screen (1.00)")
        falls = [(round(seq[i - 1], 2), round(seq[i], 2)) for i in range(1, len(seq)) if seq[i] < seq[i - 1] - 0.001]
        if falls: bad.append(f"{tag}: data-sw-copy falls back during the act ({falls[:4]})")
        if not seq or seq[0] > 0.001 or len(set(seq)) < 4: bad.append(f"{tag}: the act was not seen running from 0 ({len(set(seq))} values, first {seq[:1]})")
        over = [round(x, 1) for x in fr if x > lim]
        if MODE["gl"] == "gpu":
            if attempt == 1 and long_frames(fr, lim): bad.append(f"{tag}: {len(over)} of {len(fr)} frames over {lim:.0f} ms through the act ({over[:6]})")
        else:
            # as in scenes: the 33 ms rule is a real-GPU rule (--gpu). Under SwiftShader the CPU draws the lab's WebGL field
            # (CI run 42782516694: frames of 183 to 483 ms through the act; 283 ms here on 10 Nov), so only a hang fails.
            hang = [round(x) for x in fr if x > 5000 * max(1.0, MODE["throttle"])]
            if hang: bad.append(f"{tag}: a frame of {hang[0]} ms through the act under software GL (a hang; 5 s at most)")
        notes.append(f"{w}: 0 -> 1 in {len(set(seq))} steps, frames <= {max(fr) if fr else 0:.1f} ms" + ("" if MODE["gl"] == "gpu" else f" under software GL, {len(over)} of {len(fr)} over {lim:.0f} ms (judged with --gpu only)"))
        # at rest: the field, the hedge
        await pg.wait_for_timeout(600)
        r1 = await pg.evaluate(LAB_COPY)
        if not touch:  # on a phone the Council's ring fills the field's half: the census is the wide lab's
            if lit0 is None or r1["lit"] is None or lit0 < 0 or r1["lit"] < 0: bad.append(f"{tag}: the canvas could not be read ({lit0}, {r1['lit']})")
            else:
                if lit0 < max(200, 0.6 * r1["lit"]): bad.append(f"{tag}: waiting, the field's half of the canvas holds {lit0} lit pixels against {r1['lit']} at rest (never an empty field: 60% at least)")
                if r1["lit"] < 200: bad.append(f"{tag}: at rest the field holds only {r1['lit']} lit pixels (at least 200 at any quality)")
                notes.append(f"lit {lit0} waiting, {r1['lit']} at rest, quality {r0['q']} -> {r1['q']}")
                if not r1["q"]: bad.append(f"{tag}: no drawing quality at rest")
                elif r0["q"] == r1["q"]:
                    if r1["lit"] < 0.9 * lit0: bad.append(f"{tag}: at rest the field holds {r1['lit']} lit pixels, fewer than nine tenths of {lit0} at quality {r1['q']}")
                elif attempt == 1:
                    visits.insert(0, (w, h, touch, attempt + 1))
                else:
                    bad.append(f"{tag}: drawing quality changed again ({r0['q']} -> {r1['q']}) with the frames held slow, so the nine tenths were not checked at one quality")
        # 18 Dec 2026: the hedge is the whole stamp, "Schematic · Illustrative", then the lab's own caveat
        if not r1["il"] or not r1["ilText"].startswith("Schematic · Illustrative"): bad.append(f"{tag}: the lab names no caption that opens 'Schematic · Illustrative' ({r1['il']} found: {r1['ilText'][:40]!r})")
        if r1["ilHead"]: bad.append(f"{tag}: a hedge stands in the lab's head ({r1['ilHead']}; one hedge, in the foot)")
        seen_cap = 0
        for where in ("the stage in the middle", "the caption at the screen's foot"):
            if where.startswith("the caption"):
                await pg.evaluate("(() => { const l = document.querySelector('[data-swarm-live]'), c = document.getElementById((l.getAttribute('aria-describedby') || '').split(/\\s+/)[0]) || l.querySelector('.figure-cap'); if (c) c.scrollIntoView({block: 'end', behavior: 'instant'}); })()")
                await pg.wait_for_timeout(900)
            q = await pg.evaluate(LAB_COPY)
            # a caption that has just come on screen is arriving (its reveal's fade): it is judged once that has had
            # time to end (four seconds at most, more on a throttled machine), not at the instant it is first seen
            waited = 0
            while q["ilOn"] and not q["ilOk"] and waited < 4000 * max(1.0, MODE["throttle"]):
                await pg.wait_for_timeout(200); waited += 200
                q = await pg.evaluate(LAB_COPY)
            if q["ilOn"]:
                seen_cap += 1
                if not q["ilOk"]: bad.append(f"{tag} with {where}: the lab's 'Illustrative' is on screen but not whole (faded or hidden)")
        if not seen_cap: bad.append(f"{tag}: the lab's caption was never on screen (nothing was tested)")
        # it never falls back: away and back
        await pg.evaluate("window.scrollTo({top: 0, behavior: 'instant'})"); await pg.wait_for_timeout(500)
        await pg.evaluate(f"window.scrollTo({{top: {y_mid}, behavior: 'instant'}})"); await pg.wait_for_timeout(700)
        v = await pg.evaluate(copy)
        if v != "1.00": bad.append(f"{tag}: back at the lab after leaving, data-sw-copy reads {v!r} (1.00: the act runs once)")
        if not touch and attempt == 1:
            for ctl in ("[data-sw-motion]", "[data-sw-halt]"):
                await pg.close(); pg = await ctx.new_page(); await pg.goto(f"{BASE}/platform.html", wait_until="load"); await until(pg, HOME_ENGINES, 15000)
                rw, _ = await wait_at(pg, h)
                before = await pg.evaluate(copy)
                if before != "0.00": bad.append(f"{tag}: before {ctl}, waiting, data-sw-copy reads {before!r} (0.00)")
                if await pg.evaluate(f"!!document.querySelector('{ctl}') && !document.querySelector('{ctl}').hidden"):
                    # "at once" is by the lab's next frame: Pause motion ends the act in its click handler, Emergency halt
                    # on the next frame the lab draws (swarm.js actStep). On a GPU that is inside 150 ms, as before; under
                    # SwiftShader one frame of the lab takes 183 to 483 ms (CI run 42782516694) and 150 ms can end before
                    # it (CI run 43121251612: "0.00" after [data-sw-halt]), so software GL waits up to 2 s for it.
                    await pg.evaluate(f"document.querySelector('{ctl}').click()")
                    await until(pg, copy + " === '1.00'", 150 if MODE["gl"] == "gpu" else 2000, 50)
                    after = await pg.evaluate(copy)
                    if after != "1.00": bad.append(f"{tag}: after {ctl} data-sw-copy reads {after!r} (was {before!r}; 1.00 at once)")
                else: bad.append(f"{tag}: no {ctl} to press")
        await ctx.close()
    ctx, pg = await open_page(b, "platform.html", 1440, 900, reduced=True)
    await pg.evaluate("document.querySelector('[data-sw-stage]').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(1200)
    v = await pg.evaluate("document.querySelector('[data-swarm-live]').dataset.swCopy")
    if v != "1.00": bad.append(f"platform.html@1440 reduced motion: data-sw-copy {v!r} (1.00)")
    await ctx.close()
    ctx, pg = await open_page(b, "index.html", 1440, 900)
    await pg.evaluate("document.querySelector('[data-sw-stage]').scrollIntoView({block: 'center', behavior: 'instant'})"); await pg.wait_for_timeout(1500)
    v = await pg.evaluate("document.querySelector('[data-swarm-live]').dataset.swCopy")
    if v is not None: bad.append(f"index.html@1440: Home's lab carries data-sw-copy {v!r} (Platform's act alone)")
    tags = "(() => { const r = document.querySelector('[data-swarm-live]'), o = s => { const e = r && r.querySelector(s); return e ? +getComputedStyle(e).opacity : null; }; return [o('[data-sw-gates]'), o('[data-sw-bound]')]; })()"
    t_home = await pg.evaluate(tags)
    if t_home != [1, 1]: bad.append(f"index.html@1440: Home's lab hides its gate list or Boundary tag at rest (opacity {t_home})")
    await ctx.close()
    ctx, pg = await open_page(b, "platform.html", 1440, 900)
    g = await pg.evaluate(LAB_COPY); ctr = g["top"] + g["h"] / 2
    for f in (1.6, 1.2, 1.0):
        await pg.evaluate(f"window.scrollTo({{top: {round(ctr - f * 900)}, behavior: 'instant'}})"); await pg.wait_for_timeout(500)
    await until(pg, "!!document.querySelector('[data-swarm-live].sw-on')", 10000)
    for _ in range(2):
        await pg.evaluate(f"window.scrollTo({{top: {round(ctr - 0.4 * 900)}, behavior: 'instant'}})"); await pg.wait_for_timeout(700)
        q = await pg.evaluate(LAB_COPY); ctr = q["top"] + q["h"] / 2
    await until(pg, copy + " === '1.00'", int(3000 * max(1.0, MODE["throttle"])), 100)
    await pg.wait_for_timeout(800)
    rest = await pg.evaluate(tags); cp = await pg.evaluate("document.querySelector('[data-swarm-live]').dataset.swCopy")
    if cp != "1.00" or rest != [0, 0]: bad.append(f"platform.html@1440 at rest (data-sw-copy {cp!r}): the gate list / Boundary tag at opacity {rest} (0 until a proposal is followed)")
    await pg.evaluate("document.querySelector('[data-sw-follow]').click()"); await pg.wait_for_timeout(900)
    fol = await pg.evaluate(tags)
    # The tags fade in over the follow's first frames. Where frames are slow (CI's software GL, run 42785737245) 900 ms
    # is mid-fade (0.81), so give the fade time to end before judging where it ended.
    waited = 900
    while fol != [1, 1] and waited < 6000 * max(1.0, MODE["throttle"]):
        await pg.wait_for_timeout(150); waited += 150
        fol = await pg.evaluate(tags)
    if fol != [1, 1]: bad.append(f"platform.html@1440 following a proposal: the gate list / Boundary tag at opacity {fol} (1)")
    notes.append(f"Platform at rest names {rest}, following {fol}; Home {t_home}")
    await ctx.close()
    assert not bad, "lab_copy:\n  " + "\n  ".join(bad[:24])
    print(f"lab_copy: Platform §02's act runs once on its clock, 0 -> 1, from a field that is never empty, under one hedge in the lab's foot; at once 1 under reduced motion, Pause and halt; never on Home ({'; '.join(notes)})")


FOOT_LINKS = r"""(() => { const top = document.querySelector('.footer .top'); if (!top) return null; const groups = [...top.children].slice(1);
  return groups.map(g => ({ head: (g.querySelector('h2') || {}).textContent, links: [...g.querySelectorAll('li a')].map(a => { const r = a.getBoundingClientRect(); return { t: a.textContent.trim(), x: r.left, y: r.top, b: r.bottom }; }) })); })()"""


@check
async def footer_phone(b):
    """hc25 (integrate, standing in for tests; the director's HC25 8, adapted by system): on phones the footer's links fill
    both columns, no empty column. With touch at 390 x 844, 360 x 780 and 320 x 640, on Home and the blog index: Product and
    Company stand side by side; Access spans both columns under them, "Request access" and "For managers" down the first
    column (Product's left edge) and "Bring a lifecycle" at the top of the second (Company's left edge, level with "Request
    access"). At 768 x 1024 the three groups stand in their own columns, each group's links stacked (unchanged). Links,
    order, row height and disclosures: check_static footer, verify_v9 phone, footer_end and disclosures."""
    bad, notes = [], []
    for path in ("index.html", "blog/index.html"):
        for w, h, dpr, touch in ((390, 844, 3, True), (360, 780, 3, True), (320, 640, 2, True), (768, 1024, 2, False)):
            tag = f"{path}@{w}x{h}"
            ctx, pg = await open_page(b, path, w, h, dpr=dpr, touch=touch)
            await pg.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'instant'})"); await pg.wait_for_timeout(600)
            g = await pg.evaluate(FOOT_LINKS)
            await ctx.close()
            if not g or len(g) != 3 or [x["head"] for x in g] != ["Product", "Company", "Access"]: bad.append(f"{tag}: the footer's groups are not Product, Company, Access ({g and [x['head'] for x in g]})"); continue
            prod, comp, acc = (x["links"] for x in g)
            if len(acc) != 3: bad.append(f"{tag}: Access has {len(acc)} links"); continue
            if w <= 600:
                if not abs(prod[0]["y"] - comp[0]["y"]) <= 1 or comp[0]["x"] <= prod[0]["x"] + 1: bad.append(f"{tag}: Product and Company are not side by side")
                if abs(acc[0]["x"] - prod[0]["x"]) > 1 or abs(acc[1]["x"] - prod[0]["x"]) > 1: bad.append(f"{tag}: Request access / For managers are not in the first column ({acc[0]['x']:.0f}, {acc[1]['x']:.0f} vs {prod[0]['x']:.0f})")
                if acc[1]["y"] < acc[0]["b"] - 1: bad.append(f"{tag}: For managers is not under Request access")
                if abs(acc[2]["x"] - comp[0]["x"]) > 1 or abs(acc[2]["y"] - acc[0]["y"]) > 1: bad.append(f"{tag}: Bring a lifecycle is not at the top of the second column ({acc[2]['x']:.0f},{acc[2]['y']:.0f} vs {comp[0]['x']:.0f},{acc[0]['y']:.0f})")
                if acc[0]["y"] < max(l["b"] for l in prod + comp) - 1: bad.append(f"{tag}: Access does not stand under Product and Company")
                if path == "index.html" and w == 390: notes.append(f"390: Access at x {acc[0]['x']:.0f} / {acc[2]['x']:.0f}")
            else:
                if len({round(l["x"]) for l in acc}) != 1 or any(z["y"] < a["b"] - 1 for a, z in zip(acc, acc[1:])): bad.append(f"{tag}: Access's links are not one stacked column")
                if acc[0]["x"] <= comp[0]["x"] + 1 and abs(acc[0]["y"] - comp[0]["y"]) > 1: bad.append(f"{tag}: Access is not its own column")
    assert not bad, "footer_phone:\n  " + "\n  ".join(bad[:24])
    print(f"footer_phone: on phones Access spans both columns under Product and Company, no empty column; tablets unchanged ({'; '.join(notes)})")


CH_LINKS = r"""(() => { const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  // a line of text's baseline: the foot of its first glyph's box less the face's descent at that size
  const base = (e) => { const w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); let t; while ((t = w.nextNode())) if (t.textContent.trim()) break; if (!t) return null;
    const rg = document.createRange(), i = t.textContent.search(/\S/); rg.setStart(t, i); rg.setEnd(t, i + 1); const r = rg.getBoundingClientRect(), cs = getComputedStyle(t.parentElement);
    const g = document.createElement('canvas').getContext('2d'); g.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`; const m = g.measureText(t.textContent[i]);
    return r.bottom - (m.fontBoundingBoxDescent || 0); };
  return [...document.querySelectorAll('#lc01 .ch-head, #governance .ch-head, #research .ch-head')].map(h => { const t = h.querySelector('.ch-title'), a = h.querySelector('.ch-link'); if (!t || !a) return null;
    const u = a.previousElementSibling && a.previousElementSibling.matches('.ch-title, .ch-line') ? a.previousElementSibling : t;
    const tr = t.getBoundingClientRect(), ur = u.getBoundingClientRect(), ar = a.getBoundingClientRect();
    // hc30r: the head laid over the stage (Home §02's one-screen form): the link stands on its line's row
    const over = getComputedStyle(h).position === 'absolute';
    return { right: h.getBoundingClientRect().right - ar.right, bottom: tr.bottom - ar.bottom, beside: ar.left - tr.right,
             id: h.closest('section').id, under: u.classList.contains('ch-line') ? 'line' : 'head', gap: ar.top - ur.bottom, dx: ar.left - tr.left, rem,
             over, row: over ? { db: base(a) - base(u), dt: base(a) - base(t), dx: ar.left - ur.right } : null }; }); })()"""
DPL_ART = r"""(() => { const cols = [...document.querySelectorAll('#mcp .dpl-col')]; return cols.map(c => { const s = c.querySelector('.dpl-plate svg'), g = s && s.querySelector(':scope > g'), h = c.querySelector('h3');
  if (!g) return null; const sb = s.getBoundingClientRect(), k = sb.height / 112, gb = g.getBBox(), m = g.transform.baseVal.consolidate(), ty = m ? m.matrix.f : 0;
  return { base: (gb.y + gb.height + ty), h3: h ? h.getBoundingClientRect().top : null, k }; }); })()"""


@check
async def section_links(b):
    """hc25 (integrate, standing in for tests; the director's HC25 6 and 7, done by home and platform): a chapter's action
    sits under its head and a row of drawings stands on one line. Home §02, §04 and §05 at 3840 x 2160, 1440 x 900, 1024 x
    768, 768 x 1024 and with touch at 390 x 844 and 320 x 640: the link ("Lifecycle 01 in depth", "The governance model",
    "All ten notes") starts at its head's left edge (1 px) and 1.5rem (2 px) under what it follows (the title, or §02's
    line "Tighten the Council and it rejects more.": hc27, home's request, the director's HC27 7 moved §02's link from
    under the lab to under its lede), never on the head's baseline. Platform §04 at 3840 x 2160, 1440 x 900
    and 1024 x 768 (three columns): the three drawings' art ends on one baseline (0.5 of the drawing's 112 units) and the
    three titles start on one line (1 px). Before hc25 §05's link sat on its head's baseline at the row's right (x 953 at
    1440) and §04's three drawings ended at three different heights.
    hc30r (HOME-2; integrate, standing in for tests, on home's request; TESTS.md section 53): where Home's lab is one
    screen (home.css: from 1200 px wide in a window at least 800 px and 50rem tall, with scripting; here 3840 x 2160 and
    1440 x 900) the head lies over the stage and must stay short, so §02's link stands on its line's row: on the line's
    baseline (2 px), 1.75rem (2 px) right of the line's end, and still never on the title's baseline (it is a line's
    height or more under it). The form is read from the page (the head laid over the stage: position absolute), and must
    be the one-screen form at those two windows and the stacked form at the other four; in the stacked form, and for §04
    and §05 everywhere, the check holds as written."""
    bad, notes = [], []
    for w, h, dpr, touch in ((3840, 2160, 1, False), (1440, 900, 1, False), (1024, 768, 1, False), (768, 1024, 2, False), (390, 844, 3, True), (320, 640, 2, True)):
        tag = f"index.html@{w}x{h}"
        ctx, pg = await open_page(b, "index.html", w, h, dpr=dpr, touch=touch, reduced=True)
        await pg.evaluate("document.querySelector('#research').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(500)
        r = await pg.evaluate(CH_LINKS)
        await ctx.close()
        if not r or len(r) != 3 or not all(r): bad.append(f"{tag}: §02 / §04 / §05 without a head and its link ({r})"); continue
        if r[0]["under"] != "line": bad.append(f"{tag} #lc01: the link follows the {r[0]['under']}, not the line under the title")
        if r[0]["over"] != (w >= 1200 and h >= 800): bad.append(f"{tag} #lc01: the head {'lies over the stage' if r[0]['over'] else 'stands above the stage'} (the one-screen form is for 1200 px by 800 px and up)")
        if r[1]["over"] or r[2]["over"]: bad.append(f"{tag}: §04's or §05's head is laid over its content")
        for x in r:
            if x["over"]:
                row = x["row"]
                if abs(row["db"]) > 2: bad.append(f"{tag} #{x['id']}: the link's baseline is {row['db']:.1f} px off its line's (one row)")
                if abs(row["dx"] - 1.75 * x["rem"]) > 2: bad.append(f"{tag} #{x['id']}: the link starts {row['dx']:.1f} px right of its line's end (1.75rem = {1.75 * x['rem']:.0f})")
                if row["dt"] < x["rem"]: bad.append(f"{tag} #{x['id']}: the link's baseline is {row['dt']:.1f} px under the title's (never on the head's baseline)")
                continue
            # The brass hall set Research's link flush right on the heading row from 960px, 16 Dec 2026.
            if x["id"] == "research" and w >= 960:
                if x["beside"] < 2.5 * x["rem"] - 1 or abs(x["right"]) > 1 or abs(x["bottom"] - .625 * x["rem"]) > 2:
                    bad.append(f"{tag} #research: link should be flush right and .625rem above the heading foot: {x}")
                continue
            if abs(x["dx"]) > 1: bad.append(f"{tag} #{x['id']}: the link starts {x['dx']:.1f} px from its head's left edge")
            if abs(x["gap"] - 1.5 * x["rem"]) > 2: bad.append(f"{tag} #{x['id']}: the link is {x['gap']:.1f} px under its {x['under']} (1.5rem = {1.5 * x['rem']:.0f})")
        if w in (1024, 1440): notes.append(f"Home {w}: #research {r[2]['right']:.1f}px from right edge")
        if w == 1440: notes.append("Home 1440: " + ", ".join(("#%s on its line's row, %.0f px right of it" % (x["id"], x["row"]["dx"])) if x["over"] else ("#%s %.0f px under its %s" % (x["id"], x["gap"], x["under"])) for x in r[:2]))
        if w == 1024: notes.append("Home 1024: " + ", ".join("#%s %.0f px under its %s" % (x["id"], x["gap"], x["under"]) for x in r[:2] if not x["over"]))
    for w, h in ((3840, 2160), (1440, 900), (1024, 768)):
        tag = f"platform.html@{w}x{h}"
        ctx, pg = await open_page(b, "platform.html", w, h, reduced=True)
        await pg.evaluate("document.querySelector('#mcp').scrollIntoView({block: 'start', behavior: 'instant'})"); await pg.wait_for_timeout(500)
        r = await pg.evaluate(DPL_ART)
        await ctx.close()
        if not r or len(r) != 3 or not all(r): bad.append(f"{tag}: §04 without three drawings ({r})"); continue
        bases = [x["base"] for x in r]
        if max(bases) - min(bases) > 0.5: bad.append(f"{tag}: the three drawings end at {[round(v, 1) for v in bases]} of 112 (one baseline)")
        tops = [x["h3"] for x in r]
        if None in tops or max(tops) - min(tops) > 1: bad.append(f"{tag}: the three titles start at {tops}")
        if w == 1440: notes.append(f"Platform §04 baseline {[round(v, 1) for v in bases]}")
    assert not bad, "section_links:\n  " + "\n  ".join(bad[:24])
    print(f"section_links: Home's chapter links under their heads (§02's under its line, or on its line's row where the lab is one screen); Platform §04's drawings on one baseline ({'; '.join(notes)})")


# ================================================================ Home's first screen and night room

HERO_H1 = "Security by design. Agents decide. Code executes."   # the CEO's headline (check_static `decisions` pins the markup)
HERO = r"""(() => { const q = s => document.querySelector(s);
  const eff = e => { let o = 1; for (; e && e.nodeType === 1; e = e.parentElement) { const c = getComputedStyle(e); if (c.display === 'none' || c.visibility === 'hidden') return 0; o *= +c.opacity; } return +o.toFixed(2); };
  const part = s => { const e = q(s); if (!e) return null; const r = e.getBoundingClientRect(); return { l: r.left, t: r.top + scrollY, r: r.right, b: r.bottom + scrollY, w: r.width, h: r.height, o: eff(e) }; };
  const h1 = q('.hero h1'), film = q('.hero a.hv-media[data-film]'), img = film && film.querySelector('img'), words = q('.hero .hv-cap a');
  return { vw: document.documentElement.clientWidth, vh: innerHeight, sw: document.documentElement.scrollWidth, nb: q('header.nav').getBoundingClientRect().bottom,
    h1: part('.hero h1'), text: h1 ? [...h1.querySelectorAll('.nb')].map(e => e.textContent.trim()).join(' ') : null,
    lines: h1 ? [...h1.querySelectorAll('.nb')].map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.top + scrollY), Math.round(r.left), Math.round(r.right), e.getClientRects().length]; }) : [],
    copy: [...document.querySelectorAll('.hero h1 .nb, .hero .hero-sub, .hero .hero-cta a.btn')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top + scrollY, r.right, r.bottom + scrollY]; }),
    says: q('.hero .hero-sub').textContent.replace(/\s+/g, ' ').trim(),
    off: !!q('#world.is-off'), narrow: matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)').matches,
    sub: part('.hero .hero-sub'), cta: part('.hero .hero-cta'), ctas: [...document.querySelectorAll('.hero .hero-cta a.btn')].map(a => [a.getAttribute('href'), a.classList.contains('btn--ghost'), a.textContent.trim().length > 0]),
    film: part('.hero figure.hero-video'), media: part('.hero a.hv-media[data-film]'), href: film && film.getAttribute('href'), label: (film && film.getAttribute('aria-label')) || '', img: img ? [img.complete, img.naturalWidth] : null,
    cap: part('.hero .hv-cap'), words: words && words.getAttribute('href'),
    stats: part('.hero .hero-stats'), figs: [...document.querySelectorAll('.hero .hero-stats > div')].map(d => [(d.querySelector('b') || {}).textContent || '', (d.querySelector('span') || {}).textContent || '']),
    kicker: document.querySelectorAll('.hero .eyebrow, .hero .hero-kicker').length, canvas: document.querySelectorAll('.hero canvas').length,
    room: !!q('#world[data-world] .nw-view[aria-hidden=true] canvas.nw-cv'), foot: part('.nw-foot'),
    poster: q('.nw-poster')?.complete && q('.nw-poster').naturalWidth > 0,
    headline: [...h1.querySelectorAll('.nb')].map(eff), buttons: [...document.querySelectorAll('.hero-cta a.btn')].map(e => e.getBoundingClientRect().right) }; })()"""


def hero_issues(tag, r, fold=True):
    """Home's first screen, whole and where it belongs: the headline in its three lines (each unbroken), its paragraph,
    two buttons (Request access, then the ghost one to Security Architecture), the film's still (a link to the film's
    own file, named, its picture loaded) with its caption and the film's words, and three figures; each part drawn at
    opacity 1, inside the window's width and never under the bar; the film never lies over a line of the headline, the
    paragraph or a button. The paragraph is the owner's (23 Dec 2026), the 90% carries "illustrative" in its own label. The
    film is large: on a wide window at least 38 % of its width (less only where the window is short), on a phone as
    wide as the room between the buttons and the figures allows; there its written words come with the player (`phone`
    presses it). Figures sit below the copy and beside or below the film. Only the room has a canvas. With `fold`, all of it stands on the first screen
    (the figures end above the fold): the page says what it is before any scroll."""
    bad = []
    for k in ("h1", "sub", "cta", "film", "media", "cap", "stats"):
        p = r[k]
        if k == "cap" and r["narrow"] and not r["off"] and p and p["w"] == 0: continue
        if not p or p["w"] < 8 or p["h"] < 8: bad.append(f"{tag}: the first screen's {k} is not drawn ({p})"); continue
        if p["o"] < 0.99: bad.append(f"{tag}: the first screen's {k} is at opacity {p['o']}")
        if p["l"] < -0.5 or p["r"] > r["vw"] + 0.5: bad.append(f"{tag}: the first screen's {k} leaves the window ({p['l']:.0f} to {p['r']:.0f} of {r['vw']})")
        if p["t"] < r["nb"] - 1: bad.append(f"{tag}: the first screen's {k} starts under the bar (top {p['t']:.0f}, bar foot {r['nb']:.0f})")
    if bad: return bad
    if r["text"] != HERO_H1: bad.append(f"{tag}: the headline reads {r['text']!r}")
    tops = [l[0] for l in r["lines"]]
    if len(tops) != 3 or tops != sorted(set(tops)) or any(l[3] != 1 for l in r["lines"]): bad.append(f"{tag}: the headline is not three unbroken lines (top, left, right, fragments of each: {r['lines']})")
    if any(l[1] < -0.5 or l[2] > r["vw"] + 0.5 for l in r["lines"]): bad.append(f"{tag}: a line of the headline leaves the window ({r['lines']}, width {r['vw']})")
    if [c[:2] for c in r["ctas"]] != [["access.html", False], ["platform.html", True]] or not all(c[2] for c in r["ctas"]): bad.append(f"{tag}: the two buttons are not Request access, then the ghost one to Security Architecture ({r['ctas']})")
    if not (r["href"] or "").endswith(".mp4") or not r["label"].startswith("Play the film") or not (r["words"] or "").endswith(".txt"): bad.append(f"{tag}: the film's still is not a named link to the film's file with its words beside it (href {r['href']!r}, label {r['label'][:40]!r}, words {r['words']!r})")
    if not r["img"] or not r["img"][0] or not r["img"][1]: bad.append(f"{tag}: the film's still has no picture (complete, natural width: {r['img']})")
    if len(r["figs"]) != 3 or not all(v.strip() and l.strip() for v, l in r["figs"]): bad.append(f"{tag}: the first screen shows {len(r['figs'])} figures with a label ({r['figs']}); three")
    if r["kicker"] or r["canvas"] != 1 or not r["room"] or not r["poster"]: bad.append(f"{tag}: expected one decorative canvas and a loaded poster, no kicker")
    if min(r["headline"]) < .99 or r["sub"]["t"] < r["h1"]["b"] - 1 or r["cta"]["t"] < r["sub"]["b"] - 1:
        bad.append(f"{tag}: headline, lede and actions must be fully visible and in order")
    if max(r["buttons"]) > r["vw"] + .5: bad.append(f"{tag}: buttons past the edge {r['buttons']}")
    f = r["film"]; over = [c for c in r["copy"] if c[2] > f["l"] - 8 and f["r"] > c[0] and c[3] > f["t"] + 1 and f["b"] > c[1] + 1]
    if over: bad.append(f"{tag}: the film lies over the copy ({[[round(v) for v in c] for c in over]}, {f})")
    if r["says"].replace("\u00a0", " ") != "AI agents propose transactions. Each one is checked against your policy before fixed code executes it, and every step goes on the record.": bad.append(f"{tag}: the first screen's paragraph reads {r['says']!r}")
    if r["media"]["w"] < (min(.55 * r["vw"], .4 * r["vh"]) if r["narrow"] else min(.38 * r["vw"], .7 * r["vh"])): bad.append(f"{tag}: the film's still is small ({r['media']['w']:.0f} px of {r['vw']} x {r['vh']})")
    if not any(v.strip() == "90%" and "illustrative" in l for v, l in r["figs"]): bad.append(f"{tag}: the 90% does not carry its qualification ({r['figs']})")
    if r["stats"]["t"] < r["cta"]["b"] - 1 or (r["stats"]["r"] > r["film"]["l"] and r["stats"]["t"] < r["film"]["b"] - 1):
        bad.append(f"{tag}: figures overlap copy or film ({r['stats']}, {r['film']})")
    limit = r["foot"]["t"] if r["foot"]["h"] else r["vh"]
    if fold and max(r["stats"]["b"], r["film"]["b"]) > limit + 1: bad.append(f"{tag}: first screen runs under the foot at {limit}px ({r['stats']}, {r['film']})")
    return bad


# Read the room through its rendered output, scroll and public telemetry. Never drive __nw.at/tick/snap here.
ROOM = r"""() => {
  const room = document.querySelector('#world[data-world]'), q = s => room.querySelector(s);
  const all = s => [...room.querySelectorAll(s)], stage = q('.nw-stage'), cv = q('canvas.nw-cv'), api = window.__nw;
  const r = stage.getBoundingClientRect(), host = room.getBoundingClientRect(), c = cv.getBoundingClientRect();
  const opacity = e => {
    if (!e || !e.getClientRects().length) return 0;
    let a = 1;
    for (; e; e = e.parentElement) {
      const css = getComputedStyle(e);
      if (css.visibility !== 'visible' || css.display === 'none') return 0;
      a *= +css.opacity;
    }
    return a;
  };
  const foot = q('.nw-foot'), btn = q('button.nw-motion'), rail = q('.nw-rail');
  const vw = document.documentElement.clientWidth, nav = document.querySelector('header.nav').getBoundingClientRect().bottom;
  const steps = all('.nw-beats > li').map((li, i) => {
    const title = li.querySelector('h3'), p = li.querySelector('.nw-p'), img = li.querySelector('img.nw-still');
    const button = rail.children[i].querySelector('button'), box = li.getBoundingClientRect();
    const issues = [];
    for (const el of li.querySelectorAll('.nw-n, h3, .nw-p, .nw-lay li, .nw-more a, .nw-still')) {
      if (!el.getClientRects().length) continue;
      const b = el.getBoundingClientRect(), cs = getComputedStyle(el);
      if (b.left < -1 || b.right > vw + 1 || b.top < r.top - 1 || b.bottom > r.bottom + 1 ||
          el.scrollWidth > el.clientWidth + 1 && el.clientWidth || cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 1)
        issues.push([el.className || el.textContent.slice(0,20), Math.round(b.left), Math.round(b.right), el.scrollWidth, el.clientWidth]);
    }
    return { title: title.textContent.trim(), text: p.textContent.trim(), t: opacity(title), p: opacity(p),
      top: box.top, bottom: box.bottom, issues, on: button.parentNode.classList.contains('is-on'),
      current: button.getAttribute('aria-current'), label: button.getAttribute('aria-label'), focused: document.activeElement === button,
      still: opacity(img) === 1 && img.complete && img.naturalWidth > 0 && img.getBoundingClientRect().width >= 120 &&
             img.currentSrc.endsWith('/beat-' + (i+1) + '.webp') };
  });
  const layers = q('.nw-layers'), lr = layers.getBoundingClientRect();
  return { live: room.matches('.is-live.is-on'), off: room.matches('.is-off'), calm: room.matches('.is-calm'),
    paused: room.matches('.is-paused'), s: api?.s, smax: api?.smax, frames: api?.frames, quality: api?.quality,
    top: r.top, y: scrollY, height: r.height, span: host.height - r.height, start: host.top + scrollY,
    sticky: getComputedStyle(stage).position === 'sticky', sw: document.documentElement.scrollWidth, vw, vh: innerHeight,
    nav, foot: foot.getBoundingClientRect().top, caption: opacity(q('.nw-sch')) > .99 && q('.nw-sch').textContent.trim() === 'Schematic · Illustrative',
    motion: [opacity(btn), btn.textContent.trim(), btn.getAttribute('aria-pressed')], rail: opacity(rail),
    cv: { w: cv.width, h: cv.height, cw: c.width, ch: c.height, opacity: opacity(cv), visible: !!cv.getClientRects().length },
    dpr: devicePixelRatio, steps, buttons: all('.nw-rail button').length,
    intro: opacity(q('.nw-intro')), layers: layers.textContent.trim(),
    flat: opacity(layers) === 1 && lr.width >= 120 && lr.left >= 0 && lr.right <= vw + 1 &&
          lr.top >= steps.at(-1).bottom - 1 && lr.bottom <= r.bottom + 1 && layers.scrollHeight <= layers.clientHeight + 1 &&
          !q('.nw-beats button') && !q('.nw-first[inert], .nw-more[inert]') && !rail.getClientRects().length && !btn.getClientRects().length };
}"""


async def hero_ready(pg):
    # CSS animations also finish when script rAF callbacks are starved. Read their real end, without finishing them.
    await pg.evaluate("document.fonts.ready.then(() => 1)")
    await until(pg, """[...document.querySelectorAll('.hero h1 .nb,.hero-sub,.hero-cta,.hero-stats')]
        .every(e => +getComputedStyle(e).opacity >= .99 && e.getAnimations().every(a => a.playState === 'finished'))""", 5000)
    return await pg.evaluate(HERO)


async def room_words(pg, g):
    """The accessible list retains all its words even at camera positions where CSS hides four steps visually."""
    assert len(g["steps"]) == g["buttons"] == 5, g
    tree = await pg.locator('#security').aria_snapshot()
    text = " ".join(tree.split())
    pos = 0
    for i, st in enumerate(g["steps"], 1):
        assert st["label"] == f"Step {i}: {st['title'].rstrip('.')}", (i, st)
        for phrase in (st["title"], st["text"]):
            start = text.find(phrase, pos)
            assert start >= pos and len(phrase) >= 8, ("missing or out of order in the accessibility tree", phrase, tree)
            pos = start + len(phrase)
    assert g["layers"] in text[pos:], ("missing layer description after the five steps", tree)
    layer_names = ["signal intelligence", "model layer", "domain-specific agents", "execution council", "boundary",
                   "routing layer", "execution layer", "mcp server", "authentication layer", "record"]
    assert re.search(".*".join(layer_names), g["layers"].lower()), g["layers"]
    assert await pg.locator(".nw-view[aria-hidden=true] canvas.nw-cv").count() == 1


async def room_stills(pg, tag, *, js=True):
    """Check every lazy image in view, then check that the whole story is open at the same time."""
    if js:
        assert await until(pg, "!!document.querySelector('#world.is-off:not(.is-live,.is-on)')", 16000), (tag, "no is-off fallback")
    for i in range(5):
        await pg.evaluate("""i => document.querySelectorAll('.nw-still')[i].scrollIntoView({block:'center', behavior:'instant'})""", i)
        assert await until(pg, f"document.querySelectorAll('.nw-still')[{i}].naturalWidth > 0", 6000), (tag, "still", i+1)
    g = await pg.evaluate(ROOM)
    await room_words(pg, g)
    assert g["flat"] and not g["live"] and not g["sticky"] and g["intro"] == 1 and not g["cv"]["visible"], (tag, g)
    assert g["sw"] <= g["vw"] and abs(g["span"]) <= 2, (tag, "run left over", g)
    end = -float("inf")
    for i, st in enumerate(g["steps"], 1):
        assert st["top"] >= end and st["t"] == st["p"] == 1 and st["still"] and not st["issues"], (tag, i, st)
        end = st["bottom"]


async def room_ready(pg, tag):
    state = await until(pg, """document.querySelector('#world.is-off') ? 'off' :
        document.querySelector('#world.is-live.is-on') && window.__nw?.frames > 0 &&
        +getComputedStyle(document.querySelector('.nw-cv')).opacity >= .99 ? 'live' : ''""", 20000)
    if state == "off":
        # A broken import or a failed start on a capable renderer must never masquerade as no WebGL.
        assert MODE["gl"] == "swiftshader" and not await pg.evaluate("!!document.createElement('canvas').getContext('webgl2')"), (tag, "unexpected fallback")
        await room_stills(pg, tag)
        print(f"{tag}: SwiftShader WebGL2 unavailable, verified five stills and text alternative")
        return False
    assert state == "live", (tag, "no drawn room", await pg.evaluate(ROOM))
    return True


async def room_scroll(pg, k):
    await pg.evaluate("""k => {
      const r = document.querySelector('#world').getBoundingClientRect(), h = document.querySelector('.nw-stage').offsetHeight;
      scrollTo({top: scrollY + r.top + k * (r.height - h) / __nw.smax, behavior: 'instant'});
    }""", k)
    assert await until(pg, f"Math.abs(__nw.s - {k}) < .002", patience(12000)), ("camera did not reach", k, await pg.evaluate(ROOM))


async def room_step(pg, k, *, scroll=True):
    if scroll: await room_scroll(pg, k)
    assert await until(pg, """document.querySelector('.nw-cv').style.opacity !== '0' &&
        ['.nw-rail','.nw-cv','.nw-foot'].every(s => {
            const e = document.querySelector(s);
            return +getComputedStyle(e).opacity >= .99 && !e.getAnimations().some(a => a.transitionProperty === 'opacity');
        })""", 5000), (k, "room did not settle")
    g = await pg.evaluate(ROOM)
    assert g["live"] and not g["off"] and g["sticky"] and abs(g["top"]) <= 1 and abs(g["height"]-g["vh"]) <= 1, (k, g)
    assert g["sw"] <= g["vw"] and g["caption"] and g["rail"] >= .99 and g["cv"]["opacity"] >= .99, (k, g)
    assert len(g["steps"]) == g["buttons"] == 5, g
    for i, st in enumerate(g["steps"], 1):
        assert st["on"] == (i == k) and st["current"] == ("step" if i == k else None), (k, i, st)
        if i == k:
            assert st["t"] == st["p"] == 1 and not st["issues"], (k, st)
            assert st["top"] >= g["nav"] - 1 and st["bottom"] <= g["foot"] + 1, (k, g["nav"], g["foot"], st)
        else:
            assert max(st["t"], st["p"]) < .05, (k, i, st)
    return g


def room_size(g, phone=False):
    c, q = g["cv"], g["quality"]
    scale = min(g["dpr"], 2 if phone else 1.5) * q
    assert any(abs(q - .85**n) < .0001 for n in range(5)), ("invalid adaptive resolution", q)
    assert c["visible"] and c["opacity"] >= .99 and abs(c["cw"] - g["vw"]) <= 1 and abs(c["ch"] - g["vh"]) <= 1, c
    assert abs(c["w"] - c["cw"] * scale) <= 1 and abs(c["h"] - c["ch"] * scale) <= 1, (c, scale)
    return f"{c['w']}x{c['h']} at {scale:.2f}x"


async def room_pixels(pg):
    """Read the composited WebGL frame. Its drawing buffer is discarded after presentation.
    Hide overlays and poster for the exposure so a blank canvas cannot pass on the strength of either."""
    import io
    from PIL import Image
    # The CSP allows style attributes, not an injected style sheet. Keep every layout box intact.
    # 18 Dec 2026: a part that has a transition on its own visibility stays on screen for that transition after its
    # ancestor is hidden (the bar's chapter caret, site.css .nav-ch-caret: 22 px of it, five levels above the room, were
    # in 4 exposures of 250 under software GL with a 4x throttle and in none of the others, and room_reduced read that
    # as "pixels changed at rest" with no frame drawn). The mask is on when no such transition is still running under
    # the masked parts (2 s at most) and a frame has been drawn.
    mask = """async hide => {
      const parts = [...document.querySelectorAll('header.nav,.nw-stage > :not(.nw-view),.nw-view > :not(canvas)')];
      for (const el of parts)
        if (hide) el.style.setProperty('visibility','hidden','important');
        else el.style.removeProperty('visibility');
      if (!hide) return;
      const turning = () => document.getAnimations().some(a => a.transitionProperty === 'visibility' && a.playState === 'running' &&
        a.effect && a.effect.target && parts.some(el => el.contains(a.effect.target)));
      const end = performance.now() + 2000;
      do { await new Promise(resolve => requestAnimationFrame(resolve)); } while (turning() && performance.now() < end);
    }"""
    await pg.evaluate(mask, True)
    try:
        png = await pg.screenshot(scale="css")
    finally:
        await pg.evaluate(mask, False)
    frame = Image.open(io.BytesIO(png)).convert("RGB").resize((128, 96))
    values = frame.convert("L").histogram()
    assert sum(values[20:]) >= .05 * 128 * 96 and len(frame.getcolors(128 * 96)) >= 4, ("blank room", await pg.evaluate(ROOM))
    return frame.tobytes()


RAF_BY = r"""(() => { const W = window, o = W.requestAnimationFrame.bind(W); W.__raf = {};
  W.requestAnimationFrame = cb => { const m = /\/([\w.-]+\.js)/.exec((new Error().stack || '').split('\n').slice(2).join('\n')), k = m ? m[1] : '?'; W.__raf[k] = (W.__raf[k] || 0) + 1; return o(cb); }; })();"""
# the bar as a reader sees it: its classes, the band under it (the child of <main>, or the footer, at site.js's own probe
# line, 1.1 bar heights, and 8 px above and below it), and the least contrast of its words (the brand, the links) on
# the ground they stand on: every background from the root down to what lies under the bar's middle, then the bar's own
BAR_NOW = r"""(() => {
  const P = c => (String(c).match(/[\d.]+/g) || []).map(Number), L = c => { const f = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); };
  const over = (t, u) => { const a = t.length > 3 ? t[3] : 1; return [0, 1, 2].map(i => t[i] * a + u[i] * (1 - a)); };
  const nav = document.querySelector('header.nav'), nb = nav.getBoundingClientRect().bottom;
  const band = (y) => { let e = document.elementFromPoint(innerWidth / 2, y); while (e && e.parentElement && e.parentElement.id !== 'main' && e.parentElement !== document.body) e = e.parentElement;
    return e ? { id: e.id || (e.className && String(e.className).split(' ')[0]) || e.tagName, dark: e.classList.contains('is-dark') } : null; };
  nav.style.visibility = 'hidden'; const under = [nb * 1.1 - 8, nb * 1.1, nb * 1.1 + 8].map(band);
  const chain = []; for (let e = document.elementFromPoint(innerWidth / 2, nb / 2); e; e = e.parentElement) chain.unshift(e);
  nav.style.visibility = '';
  let ground = [255, 255, 255]; for (const e of chain) { const b = P(getComputedStyle(e).backgroundColor); if (b.length >= 3) ground = over(b, ground); }
  const own = P(getComputedStyle(nav).backgroundColor); if (own.length >= 3) ground = over(own, ground);
  const words = [...nav.querySelectorAll('.brand, .nav-links a')].filter(a => a.getClientRects().length && getComputedStyle(a).visibility !== 'hidden');
  const cr = words.map(a => { const c = P(getComputedStyle(a).color); c[3] = (c[3] ?? 1) * +getComputedStyle(a).opacity; const f = over(c, ground), l1 = L(f), l2 = L(ground); return +((Math.max(l1, l2) + .05) / (Math.min(l1, l2) + .05)).toFixed(2); });
  return { y: Math.round(scrollY), cls: nav.className, dark: nav.classList.contains('nav--dark'), solid: nav.classList.contains('nav--solid'), nb: +nb.toFixed(1), under,
    cr: cr.length ? Math.min(...cr) : null, words: words.length, ground: ground.map(Math.round) }; })()"""
BAR = "async (n) => { " + FRAMES + " await frames(n); return " + BAR_NOW + "; }"
# the page's width against the window's, what reaches past the right edge without being clipped by an ancestor, and
# (`cut`) what a clipping ancestor hides instead: the site clips its numbered chapters (.section[data-n] { overflow: clip }),
# so a block that is too wide there makes no sideways scroll, it is cut off. `cut` lists the words and controls on
# screen (an element with text of its own, a link, a button, an input) whose box leaves the window's width, unless they
# sit in a sideways scroller of their own (overflow-x auto or scroll), are clipped from sight on purpose (a 1-2 px
# clip-path box, read by a screen reader), are not shown (opacity under .05) or belong to a fixed layer (the menu sheet)
WIDE = r"""(() => { const de = document.documentElement, vw = de.clientWidth;
  const clipped = e => { for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) { const c = getComputedStyle(p); if (/(hidden|clip|auto|scroll)/.test(c.overflowX) && p.getBoundingClientRect().right <= vw + 1) return true; } return false; };
  const over = de.scrollWidth > vw || document.body.scrollWidth > vw ? [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.right > vw + 1 && getComputedStyle(e).position !== 'fixed' && !clipped(e); })
    .slice(0, 5).map(e => e.tagName.toLowerCase() + '.' + String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className).split(' ')[0] + ' to ' + Math.round(e.getBoundingClientRect().right)) : [];
  const skip = e => { for (let q = e; q && q !== document.body; q = q.parentElement) { const c = getComputedStyle(q); if (c.position === 'fixed' || /(auto|scroll)/.test(c.overflowX) || +c.opacity < .05 || c.visibility === 'hidden' || (c.clipPath !== 'none' && q.getBoundingClientRect().width <= 2)) return true; } return false; };
  const cut = [...document.querySelectorAll('main *, footer *')].filter(e => e.matches('a, button, input, select, textarea') || [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
    .map(e => [e, e.getBoundingClientRect()]).filter(([e, r]) => r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < innerHeight && (r.right > vw + 1 || r.left < -1) && !skip(e))
    .slice(0, 5).map(([e, r]) => e.tagName.toLowerCase() + '.' + String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className).split(' ')[0] + ' ' + Math.round(r.left) + ' to ' + Math.round(r.right) + ' "' + e.textContent.trim().slice(0, 24) + '"');
  window.scrollBy(60, 0); const x = scrollX; window.scrollTo(0, scrollY);
  return { sw: de.scrollWidth, bw: document.body.scrollWidth, vw, x, over, cut, y: Math.round(scrollY), max: de.scrollHeight - innerHeight }; })()"""


@check
async def home_first_paint(b):
    """Headline, dark bar and no curtain at FCP. Whole screen after the CSS entrance, even with script frames starved."""
    AT_PAINT = r"""(() => { const W = window; W.__fp = null;
      new PerformanceObserver(l => { if (W.__fp || !l.getEntriesByName('first-contentful-paint').length) return;
        const h = document.querySelector('.hero h1'), nav = document.querySelector('header.nav'); if (!h || !nav) { W.__fp = { h1: null }; return; }
        const lines = [...h.querySelectorAll('.nb')], covered = [];
        const op = lines.map(line => {
          const r = line.getBoundingClientRect(), top = document.elementFromPoint(r.left + r.width/2, r.top + r.height/2);
          if (!top || !line.contains(top) || !r.width || !r.height) covered.push(line.textContent);
          let o = 1; for (let e = line; e; e = e.parentElement) {
            const c = getComputedStyle(e); o *= c.visibility === 'hidden' || c.display === 'none' ? 0 : +c.opacity;
          }
          return o;
        });
        W.__fp = { at: Math.round(performance.now()), h1: lines.length === 3 ? Math.min(...op) : 0, over: covered.join(', '),
          nav: nav.className, color: getComputedStyle(nav).color, room: !!document.querySelector('#world.is-dark'),
          early: performance.getEntriesByType('resource').some(r => /\/(world\.js|three\.[^/]+\.js)/.test(r.name)),
          curtain: document.querySelectorAll('.loader').length + (document.body.classList.contains('is-loading') ? 1 : 0) }; }).observe({ type: 'paint', buffered: true }); })();"""
    bad, notes = [], []
    for w, h, touch in ((1440, 900, False), (390, 844, True)):
        ctx, pg = await open_page(b, "index.html", w, h, touch=touch, init=AT_PAINT)
        fp = await until(pg, "window.__fp", 5000)
        tag = f"index.html@{w}x{h}"
        if not fp or fp.get("h1") is None: bad.append(f"{tag}: nothing was read at the first contentful paint ({fp})")
        else:
            if fp["h1"] < .3 or fp["over"]: bad.append(f"{tag}: at the first paint ({fp['at']} ms) the headline is at opacity {fp['h1']}" + (f" and {fp['over']} lies over it" if fp["over"] else ""))
            if fp["curtain"]: bad.append(f"{tag}: at the first paint a loading curtain exists (.loader or body.is-loading)")
            cls = fp["nav"].split()
            if not fp["room"] or fp["color"] != "rgb(245, 242, 236)" or ("nav--solid" in cls and "nav--dark" not in cls):
                bad.append(f"{tag}: expected paper text over the dark room at FCP, got {fp}")
            if fp["early"]: bad.append(f"{tag}: room code loaded before FCP")
            notes.append(f"{w}: first paint at {fp['at']} ms")
        bad += hero_issues(tag, await hero_ready(pg))
        await ctx.close()
    ctx = await b.new_context(viewport={"width": 1440, "height": 900})
    await ctx.add_init_script("window.requestAnimationFrame = () => 0;")
    pg = await ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/index.html", wait_until="load")
    await pg.wait_for_timeout(int(1500 * max(1.0, MODE["throttle"])))
    bad += hero_issues("index.html@1440x900, requestAnimationFrame starved", await hero_ready(pg))
    bar = await pg.evaluate(BAR_NOW)
    if (bar["solid"] and not bar["dark"]) or bar["cr"] is None or bar["cr"] < 4.5: bad.append(f"index.html@1440x900, requestAnimationFrame starved: the bar is class={bar['cls']!r}, its words at {bar['cr']}:1 on {bar['ground']} (dark room, 4.5:1)")
    if errs: bad.append(f"index.html@1440x900, requestAnimationFrame starved: page errors {errs[:3]}")
    await ctx.close()
    assert not bad, "home_first_paint:\n  " + "\n  ".join(bad)
    print(f"home_first_paint: at the first contentful paint the headline is whole, nothing over it, no curtain, the bar over the dark room ({'; '.join(notes)}); the first screen whole at 1440 and 390; "
          f"with requestAnimationFrame starved the first screen is whole and the bar reads at {bar['cr']}:1")


ROOM_WINDOWS = ((1440, 900), (390, 844))


def why(e):
    """One line for a failure that a check gathers so that its next case still runs: an assertion's own words; anything
    else (a click that timed out, a page that closed) with its type, its first line and the line of this file it left."""
    here = [f for f in traceback.extract_tb(e.__traceback__) if Path(f.filename).name == Path(__file__).name]
    at = f"verify_v9.py:{here[-1].lineno}" if here else "verify_v9.py"
    text = str(e).strip()
    if isinstance(e, AssertionError): return text[:1500] if text else f"an assertion failed at {at} `{here[-1].line[:120] if here else ''}`"
    return f"{type(e).__name__} at {at}: {(text.splitlines() or [''])[0][:300]}"


async def gathered(bad, tag, run):
    """await run(); a failure in it is one line in `bad` under its tag, and the caller goes on to its next case"""
    try: await run()
    except Exception as e:
        msg = why(e)
        bad.append(msg if tag in msg else f"{tag}: {msg}")


async def room_each(b, body, windows=ROOM_WINDOWS, *, reduced=False, watch=False, wide=()):
    """Home at each window with its room ready: body(tag, pg) runs on every window, and whatever failed is raised
    together when all of them have run. Until 18 Dec 2026 the first assertion ended the whole check, which hid every
    later window: on CI room_fit stopped at 390 px wide, and a second fault at 320 px showed only on the next run. Where
    the room cannot run, room_ready has checked the five stills instead and body is not run. A page error fails its window.
    `wide`: windows to run once more with every letter LETTER_PX wider, as wide as CI's renderer sets small text
    (letters()); left out where the renderer sets letters on whole pixels itself (WHOLE_PX: there the first run was that run)."""
    bad, cases = [], [(w, h, False) for w, h in windows] + [(w, h, True) for w, h in wide]
    for w, h, wider in cases:
        tag, errs, ctx = f"index.html@{w}x{h}" + (" with wide letters" if wider else ""), [], None
        async def one():
            nonlocal ctx
            ctx, pg = await open_page(b, "index.html", w, h, touch=w < 500, reduced=reduced, init=RAF_BY if watch else None, errs=errs)
            if wider:
                if (await pg.evaluate(WHOLE_PX))["whole"]: print(f"{tag}: this renderer sets letters on whole pixels; the run without them was this run"); return
                await letters(pg, LETTER_PX)
            if await room_ready(pg, tag): await body(tag, pg)
            assert not errs, ("page errors", errs)
        await gathered(bad, tag, one)
        if ctx:
            try: await asyncio.wait_for(ctx.close(), 25)
            except Exception: pass   # the runner closes what a check leaves open
    assert not bad, f"{len(bad)} of {len(cases)} windows:\n  " + "\n  ".join(bad)


@check
async def room_steps(b):
    """At desktop and touch sizes, move both ways through the pin, checking the rail and the accessible story.
    Both windows are run; what fails in either is reported together (room_each)."""
    async def case(tag, pg):
        g = await pg.evaluate(ROOM)
        assert g["span"] >= 5 * g["vh"], (tag, g)
        await room_words(pg, g)
        assert await until(pg, f"__nw.frames > {g['frames']} + 2"), (tag, "no animation")
        await room_rests(pg, tag)
        await room_scroll(pg, 1)
        # The first screen and the closing view bookend the five stations. Sample inside the stretches where a
        # station's words stand; between two of them the camera travels and no words are shown (room_rests).
        positions = [1 + (j - 2) / 15 + i for i in range(5) for j in range(7)]
        # Pause the clock, not scrolling. The full-speed run is exercised by home and room_controls.
        await pg.locator(".nw-motion").click()
        for seq in (positions, positions[::-1]):
            for pos in seq:
                await room_scroll(pg, pos)
                g = await pg.evaluate(ROOM)
                k = round(pos)
                on = [i for i, st in enumerate(g["steps"], 1) if st["on"]]
                current = [i for i, st in enumerate(g["steps"], 1) if st["current"] == "step"]
                visible = [i for i, st in enumerate(g["steps"], 1) if st["p"] > .5]
                assert on == current == visible == [k], (tag, pos, on, current, visible)
                assert abs(g["top"]) <= 1 and g["sticky"] and g["live"], (tag, pos, g)
        for k in range(1, 6):
            await room_step(pg, k)
        await room_words(pg, await pg.evaluate(ROOM))
        print(f"room_steps: {tag} live, {len(positions)} stops each way, all five steps in the accessibility tree")
    await room_each(b, case)


# what stands on the stage: every line of the story and of the first screen with its opacity and box, and the lab under it
STANDS = r"""() => { const q = s => document.querySelector(s), lab = q('#lc01').getBoundingClientRect().top;
  const op = e => { let o = 1; for (; e; e = e.parentElement) o *= +getComputedStyle(e).opacity; return +o.toFixed(3); };
  const parts = [['first', '.nw-first h1'], ...[1, 2, 3, 4, 5].map(k => ['step ' + k, `.nw-beats > li:nth-child(${k}) h3`]), ['closing', '.nw-intro'], ['closing words', '.nw-last']];
  const h = q('#lc01 h2'), hr = h.getBoundingClientRect();
  return { s: __nw.s, lab, vh: innerHeight, up: parts.map(([n, s]) => { const e = q(s), r = e.getBoundingClientRect(); return { n, o: op(e), t: r.top, b: r.bottom }; }).filter(p => p.o > .02),
    head: { o: op(h), b: hr.bottom } }; }"""


async def room_rests(pg, tag):
    """21 Dec 2026: wherever a reader stops, the words on the stage are whole. Between two stations no words are shown
    while the camera travels, and a reader who stops there is carried to the nearer station (world.js, rest()): from
    eleven places between stations, six on the way down and five on the way up, exactly one station's words end up on the stage, at
    full strength. Over the hand-over the page below rises over the room: the closing words have left before its edge can
    cut them, and the lab's heading comes in only when all of it is on screen."""
    async def stop(pos):
        await pg.evaluate("""k => { const r = document.querySelector('#world').getBoundingClientRect(), h = document.querySelector('.nw-stage').offsetHeight;
          scrollTo({top: scrollY + r.top + k * (r.height - h) / __nw.smax, behavior: 'instant'}); }""", pos)
        # The room is read when the camera has arrived where the room is taking it (__nw.to), which for a place between two
        # stations is a place beside it, and the room has drawn since the scroll. (Until 22 Dec 2026: its place unchanged for
        # half a second. On a machine that needs longer than that for one frame, a camera on its way looked like one at rest.)
        arrived = await pg.evaluate("""async ([k, least, limit]) => { const t0 = performance.now(), f0 = __nw.frames;
          while (performance.now() - t0 < limit) { await new Promise(r => requestAnimationFrame(r));
            const to = __nw.to, off = Math.abs(to - k);
            if (off > .01 && off < 1 && Math.abs(__nw.s - to) < .004 && __nw.frames - f0 >= 3 && performance.now() - t0 > least) return true; }
          return false; }""", [pos, 900 * max(1.0, MODE["throttle"] / 2), patience(14000)])
        assert arrived, (tag, "a reader who stops here is not carried to a station", pos, await pg.evaluate(STANDS))
        up = [x for x in (await pg.evaluate(STANDS))["up"] if x["n"] != "closing words"]
        return up[0]["n"] if len(up) == 1 and up[0]["o"] >= .99 else ""
    ends = {}
    for seq in ((.4, 1.5, 2.45, 3.55, 4.5, 5.5), (4.55, 3.4, 2.5, 1.55, .35)):
        for pos in seq:
            ends[pos] = await stop(pos)
            assert ends[pos], (tag, "a reader who stops here sees no whole line, or two", pos, await pg.evaluate(STANDS))
    for i in range(13):
        pos = 6 + i / 12
        await room_scroll(pg, pos)
        await pg.wait_for_timeout(120)
        g = await pg.evaluate(STANDS)
        cut = [p for p in g["up"] if p["b"] > g["lab"] + 1]
        assert not cut, (tag, "the page below cuts the room's words", pos, g)
        assert g["head"]["o"] <= .02 or g["head"]["b"] <= g["vh"] + 1, (tag, "the lab's heading shows before it is whole", pos, g)
    assert len(set(ends.values())) >= 6, (tag, "stops all along the story ended on too few stations", ends)
    print(f"room_rests: {tag} eleven stops between stations end on whole words ({', '.join(f'{p:g} on {n}' for p, n in ends.items())}); nothing is cut over the hand-over")


# the hall drawn step by step on a clock of its own (__nw.snap: this place, this moment), so that every run reads the same
# frames whatever the machine: [place, moment] in, for each the followed proposal's label (what it says, how strongly it
# is asked to stand), the lines of the story that stand, how many steps the track names, and the rejected proposal's label
ORDER_READ = r"""async (at) => { const q = s => document.querySelector(s), tag = q('.nw-tag--id'), rej = q('.nw-tag--r'), rail = document.querySelectorAll('.nw-rail li'), out = []; __nw.frozen = true;
  const words = ['.nw-first', ...[1, 2, 3, 4, 5].map(k => `.nw-beats > li:nth-child(${k})`), '.nw-intro'].map(q);
  for (const [v, t] of at) { __nw.snap(v, t, .1); out.push([v, t, +tag.style.opacity, tag.lastElementChild.textContent, words.map(e => +e.style.opacity), [...rail].filter(l => l.classList.contains('is-on')).length, +rej.style.opacity]);
    if (out.length % 8 === 0) await new Promise(r => setTimeout(r, 0)); }
  return out; }"""
ORDER_OF = ["Proposal", "Approved", "Executed once", "Appended"]


@check
async def room_order(b):
    """22 Dec 2026: P-47524 read Executed once, then Approved, then Appended. On a page about records a
    status moves forward only. The hall is drawn frame by frame on its own clock: down the story and back up it, slowly,
    at a reader's pace and in a hurry, and ten seconds (more than two of the scene's rounds) at each station. On the way
    down, and for as long as a reader stays, the followed proposal's state never goes back; on the way up it never runs ahead.
    A reader who comes down to the Council sees it proposed and then approved, at the presses approved and then executed.
    On the same way down, at both layouts: two stations' words never stand together, no more than a quarter of the way
    between two stations is without words (it was two fifths), and the track names one step from the first to the last."""
    async def case(tag, pg):
        async def read(at):
            r = await pg.evaluate(ORDER_READ, at)
            return [(v, t, next(i for i, w in enumerate(ORDER_OF) if say.startswith(w)) if o > .5 and v < 5.5 else None, say) for v, t, o, say, *_ in r], r
        def ordered(what, seen, sign):
            last = None
            for v, t, k, say in seen:
                if k is None: continue
                assert last is None or (k - last[2]) * sign >= 0, (tag, what, f"'{last[3]}' at {last[0]:.2f} ({last[1]:.1f} s), then '{say}' at {v:.2f} ({t:.1f} s)")
                last = (v, t, k, say)
            return sorted({k for *_, k, _ in seen if k is not None})
        small, t, lines = pg.viewport_size["width"] < 500, 40.0, []
        # the words, and the slow way down
        way = [(i * .05, t + i * .1) for i in range(125)]
        seen, raw = await read(way); t = way[-1][1]
        ordered("on the way down, slowly", seen, 1)
        both = [(v, w) for v, _, _, _, w, *_ in raw if sum(o > .02 for o in w) > 1]
        assert not both, (tag, "two stations' words stand together", both[:3])
        for a in range(6):
            bare = [v for v, _, _, _, w, *_ in raw if a <= v < a + 1 and max(w) <= .02]
            assert len(bare) * .05 <= .25, (tag, f"no words for {len(bare) * .05:.2f} of the way from station {a} to {a + 1}", bare)
        unnamed = [v for v, *_, n, _ in raw if .5 <= v < 5.5 and n != 1]
        assert not unnamed, (tag, "the track does not name one step at", unnamed[:6])
        if small:                                                       # what the label says does not depend on the window: once is enough
            for what, step, dt in (("slowly", .08, .16), ("at a reader's pace", .15, .15), ("in a hurry", .3, .1)):
                n = int(6.2 / step)
                for sign, where in ((1, "down"), (-1, "up")):
                    way = [((i if sign > 0 else n - i) * step, t + (i + 1) * dt) for i in range(n + 1)]
                    if (what, sign) != ("slowly", 1): ordered(f"on the way {where}, {what}", (await read(way))[0], sign); t = way[-1][1]
            await read([(.2, t + .1)]); t += .1
            for k in (1, 2, 3, 4, 5, 4, 2):                        # and stays: down to each station, then back up to each
                down = not lines or k > lines[-1][0]
                way = [((k - .4 + .1 * i if down else k + .4 - .1 * i), t + .1 * (i + 1)) for i in range(4)] + [(k, t + .5 + .4 * i) for i in range(26)]
                seen, raw = await read(way); t = way[-1][1]
                states = ordered(f"staying at station {k}, reached on the way {'down' if down else 'up'}", [s for s in seen if abs(s[0] - k) < .01], 1)
                want = {1: [0], 2: [0, 1] if down else [1], 3: [1], 4: [1, 2] if down else [2], 5: [3]}[k]
                assert states == want, (tag, f"station {k} on the way {'down' if down else 'up'} shows", [ORDER_OF[i] for i in states], "and should show", [ORDER_OF[i] for i in want])
                stood = ''.join('x' if x[6] > .5 else '.' for x in raw if abs(x[0] - k) < .01)          # P-47523 is rejected once and stays so
                assert re.fullmatch(r'\.*x{12,}' if k == 2 else r'\.*', stood), (tag, f"station {k}: the rejected proposal's label comes and goes", stood)
                lines.append((k, states))
        print(f"room_order: {tag} the words of two stations never stand together, a quarter of the way without any at most, the track always names a step" + ("; P-47524 only moves forward: down and up at three speeds, and ten seconds at each of seven stays" if small else ""))
    await room_each(b, case)


async def room_still_frame(pg, tag, ms):
    """A static state must not draw identical frames repeatedly or keep requesting animation frames."""
    sample = "() => [__nw.frames, window.__raf['world.js'] || 0]"
    # Opacity can reach 1 before software GL presents the new still. Wait for the
    # submitted draw, then a composite, without polling for identical screenshots.
    await pg.evaluate("""async () => {
      const gl = document.querySelector('.nw-cv').getContext('webgl2');
      const fence = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0);
      if (!fence) throw Error('No WebGL fence for the still');
      gl.flush();
      const end = performance.now() + 10000;
      try {
        while (true) {
          const state = gl.clientWaitSync(fence, 0, 0);
          if (state === gl.ALREADY_SIGNALED || state === gl.CONDITION_SATISFIED) break;
          if (state === gl.WAIT_FAILED || performance.now() > end) throw Error('Still did not finish drawing');
          await new Promise(resolve => setTimeout(resolve, 20));
        }
      } finally { gl.deleteSync(fence); }
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    }""")
    counters = await pg.evaluate(sample)
    a = await room_pixels(pg)
    await pg.wait_for_timeout(ms)
    assert await room_pixels(pg) == a, (tag, "pixels changed at rest")
    assert await pg.evaluate(sample) == counters, (tag, "frame or callback while still", counters, await pg.evaluate(sample))
    return a


@check
async def room_controls(b):
    """Keyboard pause, still scroll, resume and named step navigation with focus kept after each jump.
    Both windows are run; what fails in either is reported together (room_each)."""
    async def case(tag, pg):
        button = pg.locator(".nw-motion")
        g = await room_step(pg, 1)
        assert g["motion"] == [1, "Pause motion", "false"] and not g["paused"], (tag, g["motion"])
        a = await room_pixels(pg)
        assert await until(pg, f"__nw.frames > {g['frames']} + 2") and await room_pixels(pg) != a, (tag, "room not moving")
        await button.focus()
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(350)
        g = await pg.evaluate(ROOM)
        assert g["motion"] == [1, "Play motion", "true"] and g["paused"], (tag, g["motion"])
        a = await room_still_frame(pg, tag, 900)
        g = await room_step(pg, 4)
        assert g["paused"] and await room_still_frame(pg, tag, 700) != a, (tag, "scroll must change the paused view")
        await button.click()
        g = await pg.evaluate(ROOM)
        assert g["motion"] == [1, "Pause motion", "false"] and not g["paused"], (tag, g["motion"])
        a = await room_pixels(pg)
        assert await until(pg, f"__nw.frames > {g['frames']} + 2") and await room_pixels(pg) != a, (tag, "room did not resume")
        rail = pg.locator(".nw-rail button")
        await rail.first.focus()
        for i in range(5):
            await expect(rail.nth(i)).to_be_focused()
            await expect(rail.nth(i)).to_have_accessible_name(g["steps"][i]["label"])
            if i < 4: await pg.keyboard.press("Tab")
        for k in (4, 2, 5, 1, 3):
            target = rail.nth(k-1)
            if k == 3:
                await target.focus()
                await pg.keyboard.press("Space")
            else:
                await target.click()
            assert await until(pg, f"Math.abs(__nw.s - {k}) < .002", 15000), (tag, "button", k)
            g = await room_step(pg, k, scroll=False)
            assert abs(g["y"] - g["start"] - g["span"] * k / g["smax"]) <= 1 and g["steps"][k-1]["focused"], (tag, k, g)
        print(f"room_controls: {tag} keyboard pause, pixels and frame count still, resume, five labelled rail jumps")
    await room_each(b, case, watch=True)


@check
async def room_reduced(b):
    """Calm mode has no continuous loop or camera travel. Each stop crossfades to its own still.
    Both windows are run; what fails in either is reported together (room_each)."""
    async def case(tag, pg):
        pictures = set()
        for k in range(1, 6):
            before = await pg.evaluate("__nw.frames")
            g = await room_step(pg, k)
            assert await until(pg, f"__nw.frames > {before}"), (tag, k, "no new still drawn")
            assert g["calm"] and g["motion"][0] == 0, (tag, g["motion"])
            assert await pg.evaluate("""() => [...document.querySelectorAll('.nw-beats > li')].every(li =>
                getComputedStyle(li).transform === 'none' && !li.getAnimations().length)"""), (tag, "travelling words")
            pictures.add(await room_still_frame(pg, (tag, k), 700))
        assert len(pictures) == 5, (tag, "repeated still")
        await pg.locator(".nw-rail button").nth(3).click()
        await pg.wait_for_timeout(250)
        assert await pg.evaluate("Math.abs(__nw.s - 4) < .002"), (tag, "reduced motion jump was not immediate")
        print(f"room_reduced: {tag} five different stills, no loop, no travel, no pause button")
    await room_each(b, case, reduced=True, watch=True)


@check
async def room_canvas(b):
    """Check both bitmap axes, visible pixels and the adaptive DPR cap. Resize a live room and read it again.
    All four sizes are run; what fails at any of them is reported together."""
    bad, sizes = [], ((1440, 900, 1, False), (1440, 900, 2, False), (1024, 768, 1.5, False), (390, 844, 3, True))
    for w, h, dpr, touch in sizes:
        tag, errs = f"index.html@{w}x{h} DPR {dpr}", []
        async def one():
            ctx, pg = await open_page(b, "index.html", w, h, dpr=dpr, touch=touch, errs=errs)
            try:
                if await room_ready(pg, tag):
                    await pg.locator(".nw-motion").click()
                    g = await room_step(pg, 3)
                    print(f"room_canvas: {tag} {room_size(g, touch)}")
                    frames = {await room_pixels(pg)}
                    if (w, dpr) == (1440, 1):
                        for k in (1, 2, 4, 5):
                            room_size(await room_step(pg, k))
                            frames.add(await room_pixels(pg))
                        assert len(frames) == 5, (tag, "repeated picture")
                        await pg.set_viewport_size({"width": 1180, "height": 760})
                        await pg.wait_for_timeout(900)
                        print("room_canvas: resized", room_size(await room_step(pg, 3)))
                        await room_pixels(pg)
                assert not errs, (tag, errs)
            finally: await ctx.close()
        await gathered(bad, tag, one)
    assert not bad, f"{len(bad)} of {len(sizes)} sizes:\n  " + "\n  ".join(bad)


@check
async def room_network(b):
    """Abort world.js at both sizes and separately stall it past the nine-second deadline.
    All three cases are run; what fails in any of them is reported together."""
    bad, cases = [], ((1440, 900, False), (390, 844, False), (390, 844, True))
    for w, h, stall in cases:
        tag = f"index.html@{w} world.js {'stalled' if stall else 'aborted'}"
        async def one():
            ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
            try:
                await ctx.add_init_script(SCRIPTS_RAN)
                pg = await ctx.new_page()
                errors, requests = [], []
                pg.on("pageerror", lambda e: errors.append(str(e)))
                async def block(route):
                    requests.append(route)
                    if not stall: await route.abort()
                await pg.route("**/js/world.js*", block)
                await pg.goto(f"{BASE}/index.html", wait_until="load")
                assert await until(pg, LOADED, 15000) and await until(pg, HOME_ENGINES, 15000), (tag, "other engines did not start")
                assert await until(pg, "!!document.querySelector('#world.is-off')", 16000), (tag, "fallback never opened")
                assert len(requests) == 1 and not await pg.evaluate("!!window.__nw"), (tag, "module was not blocked")
                if stall:
                    elapsed = await pg.evaluate("""performance.now() - performance.getEntriesByType('resource')
                        .find(e => e.name.includes('/three.core.min.js')).startTime""")
                    assert 8800 <= elapsed <= 11000, (tag, "fallback deadline", elapsed)
                    await requests[0].continue_()
                assert not (issues := hero_issues(tag, await hero_ready(pg))), issues
                await room_stills(pg, tag)
                await pg.screenshot(path=str(OUT / f"room-unavailable-{w}-{stall}.png"), animations="disabled")
                assert not errors, (tag, errors)
                print(f"room_network: {tag}, five illustrated steps and layer text")
            finally: await ctx.close()
        await gathered(bad, tag, one)
    assert not bad, f"{len(bad)} of {len(cases)} cases:\n  " + "\n  ".join(bad)


# ---------------------------------------------------------------- the pinned rooms: a script fails, the room lets go
# 18 Dec 2026. Security Architecture, Lifecycles and Proof pin a stage for several screens and
# stage the page's own words in it. The guard in turn.js arms that stage (it takes .is-off off before the first frame)
# and is the one way to let go of it; the checks below hold the pages to that.
GUARDED = {  # page: (the room, its first script, the script that first script asks for)
    "platform.html": ("[data-room-arch]", "**/js/room-arch-load.js*", "**/js/room-arch.js*"),
    "lifecycles.html": ("[data-room]", "**/js/room-lifecycles-load.js*", "**/js/room-lifecycles.js*"),
    "evidence.html": ('[data-room="proof"]', "**/js/room-proof.js*", "**/vendor/three/three.module.min.js*"),
    # 22 Dec 2026: Company is armed by the guard too. Its sheet alone had pinned the stage, so where its script never came
    # the headline and the story stood on each other (also on the live site)
    "company.html": ('[data-room="company"]', "**/js/room-load.js*", "**/js/room-company.js*"),
}
# a room's own controls (the explorer and the instruments inside a room keep theirs when the room lets go)
ROOM_CONTROLS = ".ra-motion, .ra-replay, .lr-motion, .lr-rail button, .rp-motion, .rc-motion, .rt-motion, .rr-motion"
# every run of text in the room that a reader should be able to see, noted as the page is scrolled through: a run counts
# as read once it has been on screen with nothing hiding it (opacity, visibility, a clip to nothing). Not counted: text
# that is not in this layout at all (display: none), accessible names clipped to a pixel, and the proof chart's caption
# sizer (.pf-cap-sz: a hidden copy that holds the caption's height)
ROOM_READ_STEP = r"""(sel) => {
  const root = document.querySelector(sel); if (!root) return 0;
  const S = window.__read || (window.__read = { all: new Map(), seen: new Set() });
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let t;
  while ((t = w.nextNode())) {
    if (!t.textContent.trim()) continue;
    const el = t.parentElement; if (!el || el.closest('script, style, noscript, template, svg, [hidden], .sr-only, .visually-hidden, .pf-cap-sz')) continue;
    let e = el, why = '', op = 1, none = false;
    while (e && e !== document.documentElement) {
      const s = getComputedStyle(e);
      if (s.display === 'none') { none = true; break; }
      if (s.visibility === 'hidden') why = why || 'visibility: hidden on .' + (e.className || e.tagName);
      op *= parseFloat(s.opacity);
      if (/inset\([^)]*100%/.test(s.clipPath)) why = why || 'clipped away on .' + (e.className || e.tagName);
      e = e.parentElement;
    }
    if (none || /inset\(50%/.test(getComputedStyle(el).clipPath)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (!why && op < 0.5) why = 'opacity ' + op.toFixed(2);
    const on = r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth;
    if (on && !why) S.seen.add(el);
    if (!S.seen.has(el)) S.all.set(el, why || 'never on screen'); else S.all.set(el, '');
  }
  return S.all.size;
}"""
ROOM_READ_END = r"""() => { const S = window.__read, unread = []; S.all.forEach((why, el) => { if (!S.seen.has(el)) unread.push(`"${el.textContent.trim().replace(/\s+/g, ' ').slice(0, 40)}" (${why})`); });
  const n = S.all.size; window.__read = null; return { runs: n, unread }; }"""
ROOM_STATE = """([sel, ctl]) => { const h = document.querySelector(sel), st = h.querySelector('[class$="-stage"]'), r = h.getBoundingClientRect();
  const shown = (e) => { const b = e.getBoundingClientRect(), s = getComputedStyle(e); return b.width > 4 && b.height > 4 && s.display !== 'none' && s.visibility !== 'hidden' && +s.opacity > 0.1; };
  return { cls: h.className, off: h.classList.contains('is-off'), live: h.matches('.is-live.is-on'), h: Math.round(r.height), vh: innerHeight, stage: st ? getComputedStyle(st).position : '',
           controls: Array.from(h.querySelectorAll(ctl)).filter(shown).map(e => e.textContent.trim() || e.getAttribute('aria-label')),
           inert: Array.from(h.querySelectorAll('*')).filter(e => e.inert).map(e => e.className) }; }"""


# 21 Dec 2026. Three pages are written .is-off, so one look at the mark cannot tell a room that
# let go from one that has not been armed yet, and a look every quarter second can miss a frame that showed and went.
# room_log(sel), put in before the navigation, keeps every state the room was ever in, with its time: a class change that
# was undone in the same task too (each record carries the state before it). ROOM_EXITED: it was armed, and has let go.
def room_log(sel):
    return """((S) => { const L = window.__roomLog = [], K = ['is-live', 'is-on', 'is-off']; let host = null, was = null;
  const put = (cls) => { const has = ' ' + (cls || '') + ' ', now = K.filter(k => has.includes(' ' + k + ' ')).join(' '); if (now !== was) { L.push([Date.now(), now]); was = now; } };
  const each = new MutationObserver((rs) => { rs.forEach(r => put(r.oldValue)); put(host.className); });
  const find = new MutationObserver(() => { host = document.querySelector(S); if (!host) return; find.disconnect(); put(host.className); each.observe(host, { attributes: true, attributeFilter: ['class'], attributeOldValue: true }); });
  find.observe(document, { childList: true, subtree: true }); })(%s);""" % json.dumps(sel)
ROOM_EXITED = "(() => { const L = window.__roomLog || []; return L.some(x => !x[1].includes('is-off')) && L[L.length - 1][1] === 'is-off'; })()"
# the renderer's name where it cannot draw a room (none at all, or a software one), '' where it can: the only reason for
# which a check of the rooms may leave a case out
ROOM_NO_GPU = """(() => { const gl = document.createElement('canvas').getContext('webgl2'); if (!gl) return 'no WebGL 2'; const x = gl.getExtension('WEBGL_debug_renderer_info'), n = String(gl.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  const l = gl.getExtension('WEBGL_lose_context'); if (l) l.loseContext(); return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(n) ? n : ''; })()"""
# what a room leaves on `window` while it stands (its tools' hook): none is left by a room that let go
ROOM_HOOKS = "['__ra', '__lr', '__rp', '__rc'].filter(k => window[k])"


async def room_unread(pg, sel, wait=320):
    """scroll through the room `sel` from its top to its foot, under half a screen at a time with time for a reveal or a
    scroll scene to settle at each stop; the runs of its text that were never shown. If any are left the walk is made
    once more: on a slow machine the page can still grow under the first one (a figure built late), and a stop then
    skips a line; what is hidden is hidden on both.
    A stop is read once the page has drawn it, three frames after the scroll at the least (22 Dec 2026: Proof's chart enters
    and its word "Eliminated" opens with the frame that shows them, by an observer and by the scroll's own timeline. On a loaded
    software renderer a frame took longer than the fixed pause, no frame fell on those stops, and the check reported 22 and 2
    runs as never shown. A reader's screen still shows the place before the scroll then; it cannot show the empty one)"""
    box = "(s) => { const r = document.querySelector(s).getBoundingClientRect(); return [r.top + scrollY, r.height, innerHeight]; }"
    await pg.evaluate("window.__read = null")
    for _walk in range(2):
        top, h, vh = await pg.evaluate(box, sel)
        y = max(0, top)
        for _ in range(400):
            await pg.evaluate("(y) => scrollTo({ top: y, behavior: 'instant' })", y)
            await wait_frames(pg, f"{pg.url} at {y:.0f} px, before reading what is shown")
            await pg.wait_for_timeout(wait)
            await pg.evaluate(ROOM_READ_STEP, sel)
            top, h, vh = await pg.evaluate(box, sel)                # the room's height as it is now (a room that lets go changes it)
            end = max(0, top + h - vh)
            if y >= end: break
            y = min(end, y + vh * 0.45)
        if not await pg.evaluate("Array.from(window.__read.all.keys()).some(el => !window.__read.seen.has(el))"): break
    return await pg.evaluate(ROOM_READ_END)


async def side_by_side(jobs):
    """run the cases `jobs` start (functions that return a coroutine), several at once: for pages that draw no room while
    they are looked at. Four on a real GPU; two on the software renderer, where every page's picture is the CPU's work"""
    gate = asyncio.Semaphore(4 if MODE["gl"] == "gpu" else 2)
    async def one(job):
        async with gate: await job()
    await asyncio.gather(*[one(j) for j in jobs])


@check
async def room_scripts(b):
    """Security Architecture, Lifecycles and Proof stay readable when a script of their room fails (18 Dec 2026:
    with the room's first script blocked, the stage stayed pinned for 4,140 to 7,020 px with the explorer, the seven
    gates and two chapters hidden). For each page, one fault at a time. turn.js, which holds the guard, is blocked: the
    room is never armed. The room's first script is blocked, throws, cannot be parsed, or never answers; the script
    behind it is blocked, or throws. And cases where every script is sound and the pin is not: the room's stylesheet
    never came (the shared sheet's scene rule still pinned the stage on a wide screen: 41 of 47 and 87 of 87 runs of text
    never shown on Security Architecture and Proof); it came and pins nothing (the pin stands in a media query,
    scripting: enabled, which a browser that does not know that feature never matches: 24 of 36, 62 of 67 and 16 of 78
    runs); the window is too short to pin from the start. The guard asks the room's stylesheet and lets go. Each time
    the room must have been armed and then be marked .is-off, its stage must not be pinned, a scroll through the room
    must show every run of its text, and a reader who had not scrolled must still be at the top.
    A blocked or throwing script lets go at once (the limit here is only for a slow machine); a request that never
    ends lets go ten seconds after the first frame. At 1440 x 900, and the two blocked cases at 390 x 844 as well.
    And none of the room's scripts may hold up the first frame (the guard had a request of its
    own with blocking="render"; while it was never answered three pages had their HTML and no paint at all, eleven
    seconds on). At both sizes every script of the room, and the library, never answers: the page must paint, say its
    H1, and a link of its menu must lead to the next page."""
    cases = (("guard", "abort"), ("first", "abort"), ("first", "throw"), ("first", "syntax"), ("first", "stall"), ("second", "abort"), ("second", "throw"),
             ("sheet", "abort"), ("sheet", "unpinned"), ("window", "short"))
    says = dict(guard="turn.js", first="its first script", second="its second script", sheet="its stylesheet", window="its window")
    fault = dict(abort="blocked", throw="throws", syntax="cannot be parsed", stall="never answers", unpinned="does not pin the stage", short="is too short to pin")
    slow, n, skipped = max(1.0, MODE["throttle"]), 0, []
    async def let_go(held):                                             # the requests a case never answered, before its page is closed
        for route in held:
            try: await route.abort()
            except Exception: pass
    async def unanswered(path, room, w, h):                              # nothing of the room ever answers: the page paints and leads on
        nonlocal n
        ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
        pg = await ctx.new_page()
        tag, held = f"{path}@{w}: no script of its room ever answers", []
        async def never(route, _request=None, held=held): held.append(route)
        for u in ("**/js/room-*.js*", "**/vendor/three/*.js*"): await pg.route(u, never)
        await pg.goto(f"{BASE}/{path}", wait_until="commit")
        painted = await until(pg, "performance.getEntriesByName('first-contentful-paint').length > 0 && !!document.querySelector('h1') && document.querySelector('h1').getBoundingClientRect().height > 0", int(8000 * slow))
        assert painted, (tag, "the page has not painted", await pg.evaluate("[document.readyState, Math.round(performance.now()) + ' ms']"), "never answered: " + ", ".join(r.request.url.split("/")[-1] for r in held))
        assert await until(pg, LOADED, int(15000 * slow)), (tag, "site.js did not run: a script of the room must not hold the page's own scripts back")
        for _ in range(int(80 * slow)):
            if held: break
            await pg.wait_for_timeout(100)
        assert held, (tag, "no script of the room was asked for, nothing was tested")
        if w < 500: await pg.locator(".nav-toggle").click()
        await pg.locator(f"{'.nav-sheet' if w < 500 else '.nav-links'} a[href*='trust']").first.click()
        try: await pg.wait_for_url("**/trust*", timeout=int(15000 * slow), wait_until="commit")
        except Exception: raise AssertionError((tag, "the menu's link to Trust did not lead there", pg.url))
        n += 1
        await let_go(held); await ctx.close()
    async def fault_in(path, room, first, second, which, how, w, h):
        nonlocal n
        ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
        await ctx.add_init_script(room_log(room))
        pg = await ctx.new_page()
        tag = f"{path}@{w}: {says[which]} {fault[how]}"
        hit, held = [], []
        async def fail(route, _request=None, how=how, hit=hit, held=held):
            hit.append(time.monotonic())
            if how == "stall": held.append(route)
            if how == "abort": await route.abort()
            elif how == "throw": await route.fulfill(status=200, content_type="text/javascript", body='throw new Error("room_scripts: this script throws");')
            elif how == "syntax": await route.fulfill(status=200, content_type="text/javascript", body="((( room_scripts: this is not a script")
            elif how == "unpinned":                                 # the sheet as a browser without the `scripting` media feature reads it
                resp = await route.fetch()
                await route.fulfill(response=resp, body=(await resp.text()).replace("(scripting: enabled)", "(scripting: a-value-this-browser-does-not-know)"))
        if which != "window": await pg.route({"guard": "**/js/turn.js*", "first": first, "second": second, "sheet": "**/css/room-*.css*"}[which], fail)
        t0 = time.monotonic()
        await pg.goto(f"{BASE}/{path}", wait_until="commit")           # a request that never ends holds 'load' back
        # the room is .is-off as written. With turn.js blocked it is never armed; in every other case the guard
        # arms it, and it must then let go
        if which != "guard": assert await until(pg, "!!(window.OXA && window.OXA.room)", int(20000 * slow)), (tag, "the guard did not run")
        limit = 14000 if how == "stall" else 9000
        gone = f"{'true' if which == 'guard' else ROOM_EXITED} && document.querySelector('{room}').classList.contains('is-off') && !!document.querySelector('.footer')"
        assert await until(pg, f"!!document.querySelector('{room}') && {gone}", int(limit * slow) + 6000), (tag, "the room never let go", await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS]), await pg.evaluate("window.__roomLog"))
        why_not = await pg.evaluate(ROOM_NO_GPU) if which == "second" and not hit else ""
        for _ in range(int(50 * slow)):                                # turn.js blocked: the page is as written from the start, the request is heard of a moment later
            if hit or why_not or which == "window": break
            await pg.wait_for_timeout(100)
        took, gap = time.monotonic() - t0, (time.monotonic() - hit[0]) if hit else 0.0
        if not hit and which != "window":                              # only a renderer that cannot draw the room lets go before it asks for the room itself
            assert why_not, (tag, "the script was not asked for, nothing was tested", await pg.evaluate("window.__roomLog"))
            skipped.append(f"{path.split('.')[0]}: {says[which]} {fault[how]}")
        # a script that fails outright is an event the guard hears: the room lets go then, not when the guard's
        # ten-second wait for a missing script runs out
        if how != "stall": assert gap < 5.0 * slow, (tag, f"the room let go {gap:.1f} s after the script failed: it should let go at once")
        assert await until(pg, LOADED, int(15000 * slow)), (tag, "site.js did not run: a failing room script must not hold the page's own scripts back")
        await pg.wait_for_timeout(400)
        st = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS])
        assert st["off"] and not st["live"] and st["stage"] != "sticky", (tag, "the stage is still pinned", st)
        if (which, how) == ("sheet", "abort"): st["controls"] = []       # what hides them is in the sheet that never came
        assert not st["controls"] and not st["inert"], (tag, "a control of the room is still shown, or a part is inert", st)
        assert await pg.evaluate("scrollY") == 0, (tag, "nobody scrolled, and the page is no longer at its top", await pg.evaluate("scrollY"))
        read = await room_unread(pg, room)
        assert read["runs"] >= 20 and not read["unread"], (tag, f"{len(read['unread'])} of {read['runs']} runs of the room's text are never shown", read["unread"][:6])
        if how == "stall": assert took >= 9.0, (tag, "let go before the ten seconds a slow connection is given", round(took, 1))
        n += 1
        await let_go(held); await ctx.close()
    bad = []
    async def page(path, room, first, second):
        for w, h in ((1440, 900), (390, 844)):
            await gathered(bad, f"{path}@{w}: no script of its room ever answers", lambda: unanswered(path, room, w, h))
        for which, how in cases:
            sizes = ((1440, 900), (390, 844)) if (which, how) in (("guard", "abort"), ("first", "abort")) else ((1440, 420),) if which == "window" else ((1440, 900),)
            for w, h in sizes: await gathered(bad, f"{path}@{w}: {says[which]} {fault[how]}", lambda: fault_in(path, room, first, second, which, how, w, h))
    await side_by_side([lambda path=path, v=v: page(path, *v) for path, v in GUARDED.items()])   # a room that lets go draws nothing
    total = len(GUARDED) * (len(cases) + 4)                              # two more sizes, and the two unanswered loads
    assert not bad, f"{len(bad)} of {total} cases:\n  " + "\n  ".join(bad)
    assert n == total, n
    print(f"room_scripts: {n} cases on {len(GUARDED)} pages. With every script of the room unanswered the page paints and its menu leads on, at two sizes; {len(cases)} faults (turn.js blocked; first script blocked, throwing, unparsable, never answering; second script blocked, throwing; a stylesheet that never came, or does not pin; a window too short): each time .is-off, nothing pinned, every run of the room's text shown, the reader at the top")
    if skipped: print("room_scripts: not reached on this software renderer: " + ", ".join(skipped))


@check
async def fonts_late(b):
    """The first screen stands still when the fonts come after the first frame: Company and the blog's index at eight sizes,
    from 344 x 568 to 1440 x 900, layout shift under 0.02 (22 Dec 2026: a sentence or a headline that took a line more or less in
    the stand-in face moved everything under it, 0.027 to 0.157, at sizes no check looked at). Only the words are looked at: the
    room's script is replaced by one that holds the stage. Where the renderer sets letters on whole pixels (WHOLE_PX: CI) its
    lines end elsewhere than on a visitor's screen, in both faces and by different amounts: there the numbers are printed and
    not judged (room_first_frame asks the same of three sizes there)."""
    bad, n, whole = [], 0, None
    init = "(() => { window.__moved = 0; new PerformanceObserver(l => l.getEntries().forEach(e => { window.__moved += e.value; })).observe({ type: 'layout-shift', buffered: true }); })()"
    real = "[...document.fonts].some(f => f.status === 'loaded' && !/fallback/.test(f.family))"
    async def one(path, w, h):
        nonlocal n, whole
        ctx, painted = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500), asyncio.Event()
        async def hold(route, _request=None):
            try: await asyncio.wait_for(painted.wait(), 25)
            except asyncio.TimeoutError: pass
            await route.continue_()
        try:
            await ctx.add_init_script(init); pg = await ctx.new_page(); tag = f"{path}@{w}x{h}"
            await pg.route("**/*.woff2", hold); await pg.route("**/js/room-load.js*", lambda r: r.fulfill(status=200, content_type="text/javascript", body="window.OXA && OXA.room && OXA.room.hold();"))
            await pg.goto(f"{BASE}/{path}", wait_until="commit")
            assert await until(pg, "performance.getEntriesByName('first-contentful-paint').length > 0", patience(20000)), (tag, "no first frame")
            await pg.wait_for_timeout(patience(250)); assert not await pg.evaluate(real), (tag, "the fonts were not held back: nothing is measured here")
            painted.set(); assert await until(pg, f"document.fonts.status === 'loaded' && {real}", patience(20000)), (tag, "the fonts did not come")
            await pg.wait_for_timeout(patience(350)); moved = await pg.evaluate("window.__moved"); n += 1
            if whole is None: whole = (await pg.evaluate(WHOLE_PX))["whole"]
            if moved >= 0.02: bad.append(f"{tag}: the first screen moves by {moved:.3f} when the fonts come")
        finally: painted.set(); await ctx.close()
    await side_by_side([lambda path=path, w=w, h=h: one(path, w, h) for path in ("company.html", "blog/") for w, h in ((1440, 900), (1100, 700), (1024, 768), (800, 1000), (620, 680), (390, 844), (360, 640), (344, 568))])
    if whole: print(f"fonts_late: {n} first screens measured, not judged: this renderer sets letters on whole pixels ({'; '.join(bad) or 'none moves by 0.02 or more'})"); return
    assert not bad, "fonts_late:\n  " + "\n  ".join(bad)
    print(f"fonts_late: Company and the blog, {n} first screens: none moves by 0.02 or more when the fonts come after the first frame")


@check
async def room_first_frame(b):
    """The pinned rooms are pinned from the first frame (the guard that arms them must not
    block the first frame with a request of its own, and must not come after it either). Security Architecture,
    Lifecycles, Proof and Company at 1440 x 900 and 390 x 844, as served and with turn.js 0.7 s late: in the first animation
    frame the room is armed and its stage is sticky, no frame shows the ordinary layout before it, and until the room answers
    nothing on the first screen shifts (layout shift under 0.01). 22 Dec 2026: and once more with the fonts held back until
    that first frame stands, up to the room's own first picture: the lines keep their places when the letters come (Company's
    headline took a line more in the stand-in face at 390, 0.046, but only when the fonts lost the race to the first frame),
    at 1024 x 768 as well (there one sentence of Company's took three lines for two: 0.157). The limit for that is 0.02: a line
    more or less was 0.034 at the least, and on CI, where letters stand on whole pixels, a word or two may land elsewhere in its
    own line (Proof at 1024: 0.014; 0.0005 where they do not).
    Security Architecture asks in a worker whether this machine can draw its room. Where it cannot, the answer may come
    before the first frame (on CI it did, 49 ms after the room was armed): then the page is the ordinary one from its first
    frame on, which is the best such a reader can get, and it has to stay so. On a renderer that can draw the room there is
    no such answer, and the first frame is the pinned room."""
    slow, done, early, bad = max(1.0, MODE["throttle"]), [], [], []
    name = lambda path, w, late: f"{path}@{w}{f', {late} late' if late else ''}"
    init = """((S) => { const F = window.__first = { frames: [], shift: 0 };
      new PerformanceObserver(l => l.getEntries().forEach(e => { F.shift += e.value; })).observe({ type: 'layout-shift', buffered: true });
      const f = () => { const h = document.querySelector(S); if (h && F.frames.length < 3) F.frames.push([h.classList.contains('is-off') ? 'ordinary' : 'armed', getComputedStyle(h.firstElementChild).position, h.getAttribute('data-room-can')]); if (F.frames.length < 3) requestAnimationFrame(f); }; requestAnimationFrame(f); })(%s);"""
    async def load(path, room, w, h, late):
        ctx, painted = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500), asyncio.Event()
        try: await one(ctx, painted, path, room, w, late)
        finally: painted.set(); await ctx.close()                       # a load that failed goes too: its room would slow the next ones
    async def one(ctx, painted, path, room, w, late):
        await ctx.add_init_script(room_log(room) + init % json.dumps(room))
        pg = await ctx.new_page()
        tag = name(path, w, late)
        async def wait(route, _request=None): await asyncio.sleep(0.7); await route.continue_()
        async def hold(route, _request=None):
            try: await asyncio.wait_for(painted.wait(), 25 * slow)
            except asyncio.TimeoutError: pass
            await route.continue_()
        if late: await pg.route("**/js/turn.js*" if late == "turn.js" else "**/*.woff2", wait if late == "turn.js" else hold)
        await pg.goto(f"{BASE}/{path}", wait_until="commit")
        assert await until(pg, "!!window.__first && window.__first.frames.length > 0 && performance.getEntriesByName('first-contentful-paint').length > 0", int(20000 * slow)), (tag, "no first frame")
        r = await pg.evaluate("window.__first")
        if room == "[data-room-arch]" and r["frames"][0] == ["ordinary", "relative", "no"] and await pg.evaluate(ROOM_EXITED) and await pg.evaluate(ROOM_NO_GPU):   # "no": its own question was answered by then
            assert await until(pg, "window.__first.frames.length > 2", int(8000 * slow)), (tag, "no third frame")
            r = await pg.evaluate("window.__first"); early.append(tag)
            assert all(f[:2] == ["ordinary", "relative"] for f in r["frames"]), (tag, "the room was refused before the first frame, and the page does not stay the ordinary one", r["frames"])
        else: assert r["frames"][0][:2] == ["armed", "sticky"], (tag, "the first frame is not the pinned room", r["frames"], await pg.evaluate("window.__roomLog"))
        assert r["shift"] < 0.01, (tag, "the first screen shifted", r["shift"])
        if late == "the fonts":
            assert not await pg.evaluate("[...document.fonts].some(f => f.status === 'loaded' && !/fallback/.test(f.family))"), (tag, "the fonts were not held back: nothing is measured here")
            painted.set()
            assert await until(pg, "document.fonts.status === 'loaded' && [...document.fonts].some(f => f.status === 'loaded' && !/fallback/.test(f.family))", int(20000 * slow)), (tag, "the fonts did not come")
            assert await until(pg, f"({ROOM_UP})({json.dumps(room)})", int(30000 * slow)), (tag, "the room neither drew nor stood down")
            await pg.wait_for_timeout(200); r = await pg.evaluate("window.__first"); assert r["shift"] < 0.02, (tag, "the first screen moved when its letters and its room came", r["shift"])
        done.append(tag)
    for path, (room, _, _) in GUARDED.items():
        await side_by_side([lambda w=w, h=h, late=late: gathered(bad, name(path, w, late), lambda: load(path, room, w, h, late)) for w, h, lates in ((1440, 900, ("", "turn.js", "the fonts")), (390, 844, ("", "turn.js", "the fonts")), (1024, 768, ("the fonts",))) for late in lates])
    assert not bad, f"{len(bad)} of {7 * len(GUARDED)} loads:\n  " + "\n  ".join(bad)
    assert len(done) == 7 * len(GUARDED), done
    print(f"room_first_frame: {len(done)} loads of {len(GUARDED)} pages (two sizes; as served, turn.js 0.7 s late, the fonts after the first frame): the first frame is the pinned room, no shift" + (f"; this renderer refused the room before the first frame, the ordinary page from then on: {', '.join(early)}" if early else ""))


# what asks for animation frames, by script (the stack of the caller names its file): a room that has let go asks for none.
# Its own name: the Home's checks above have RAF_BY (it counts into window.__raf), and a second RAF_BY here replaced it
# for them too (room_controls and room_reduced then read a counter that was never made)
ROOM_RAF_BY = """(() => { const r = window.requestAnimationFrame.bind(window); window.__rafBy = {};
  window.requestAnimationFrame = function (f) { const m = /\\/(room-[a-z-]+|world)\\.js/.exec(new Error().stack || ''); if (m) window.__rafBy[m[1]] = (window.__rafBy[m[1]] || 0) + 1; return r(f); }; })();"""
ROOMS = {  # page: (the room, its canvas, where a reader midway through it has scrolled to, the part read there, does a short window make it let go)
    "platform.html": ("[data-room-arch]", ".ra-cv", 2600, "#architecture", True),
    "lifecycles.html": ("[data-room]", ".lr-cv", 1800, ".lr-beats > li", True),
    "evidence.html": ('[data-room="proof"]', ".rp-cv", 830, "#verification > .container", True),
    "company.html": ('[data-room="company"]', ".rc-cv", 1200, ".rc-story", True),   # at 1,200 px the heading has left and the story stands (company().dom)
    "trust.html": ("[data-room-trust]", ".rt-cv", 300, None, True),
    "research.html": (".rr", ".rr-cv", 200, None, False),
}
ROOM_UP = "(s) => { const h = document.querySelector(s); return !!h && (h.matches('.is-live.is-on') || h.classList.contains('is-off')); }"
PART_IN_VIEW = """(s) => Array.from(document.querySelectorAll(s)).some(e => { const r = e.getBoundingClientRect(); return r.height > 0 && r.top > -12 && r.top < innerHeight * 0.6; })"""


@check
async def room_exit(b):
    """A running room that lets go midway gives the page back whole. After 1,800 px of
    scroll and a resize, Lifecycles was left with a zero-opacity, inert title and introduction and six of its seven
    list items at opacity 0; Company kept clips and masks on both panels after a lost context; Security Architecture
    kept an active-looking Pause button; and every room went on asking for a frame sixty times a second.
    On Security Architecture, Lifecycles, Proof, Company, Trust and Research (the Research room only by a lost
    context: it restages itself for a short window and stays), with a reader midway through the room, three ways out,
    each from a fresh page: the graphics context is lost; a 1440 x 900 window becomes 844 x 390; a 390 x 844 phone is
    turned to 844 x 390. After each the room must be .is-off with no pinned stage, none of its controls shown, no part
    inert, every run of its text shown on a scroll through it, no animation frame asked for by its script in a second,
    and the part the reader was at in view. Then the window is turned back: the room stays off, and its text stays
    whole. Where a renderer does not start a room at all (a software renderer on Security Architecture), there is
    nothing to leave and the page is skipped for that renderer; at least one room must have been left."""
    slow, left, skipped = max(1.0, MODE["throttle"]), 0, []
    ways = (("lost", 1440, 900), ("short", 1440, 900), ("turned", 390, 844))
    for path, (room, cv, y, part, shortens) in ROOMS.items():
        for way, w, h in ways:
            if way != "lost" and not shortens: continue
            ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
            await ctx.add_init_script(ROOM_RAF_BY)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            await pg.goto(f"{BASE}/{path}", wait_until="load")
            tag = f"{path}@{w}x{h}, {way}"
            assert await until(pg, f"({ROOM_UP})({json.dumps(room)})", int(40000 * slow)), (tag, "the room neither started nor let go")
            await pg.wait_for_timeout(500)
            st = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS])
            if st["off"]:
                skipped.append(tag); await ctx.close(); continue
            await pg.evaluate("(y) => scrollTo({ top: y, behavior: 'instant' })", y)
            await pg.wait_for_timeout(int(1400 * slow))
            if way == "lost":
                lost = await pg.evaluate("(s) => { const c = document.querySelector(s), gl = c && (c.getContext('webgl2') || c.getContext('webgl')), x = gl && gl.getExtension('WEBGL_lose_context'); if (x) x.loseContext(); return !!x; }", cv)
                assert lost, (tag, "the room's context could not be lost: nothing was tested")
            else:
                await pg.set_viewport_size({"width": 844, "height": 390})
            assert await until(pg, f"document.querySelector({json.dumps(room)}).classList.contains('is-off')", int(8000 * slow)), (tag, "the room did not let go", await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS]))
            await pg.wait_for_timeout(1100)                              # past site.js's own settle after a resize
            st = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS])
            pins = path != "research.html"                               # the Research index keeps its picture as a sticky backdrop, room or still
            assert not st["live"] and not (pins and st["stage"] == "sticky"), (tag, "the stage is still pinned", st)
            assert not st["controls"] and not st["inert"], (tag, "a control of the room is still shown, or a part is inert", st)
            if part: assert await pg.evaluate(PART_IN_VIEW, part), (tag, f"the reader is not at the part they were reading ({part})", await pg.evaluate("scrollY"))
            await pg.evaluate("window.__rafBy = {}")
            await pg.wait_for_timeout(1000)
            asked = await pg.evaluate("window.__rafBy")
            assert not asked, (tag, "the room's script still asks for animation frames after it let go", asked)
            if path != "research.html":                                  # the Research index shows one note's figure at a time: its other labels are not shown by design
                read = await room_unread(pg, room)
                assert not read["unread"], (tag, f"{len(read['unread'])} of {read['runs']} runs of the room's text are never shown", read["unread"][:6])
            if way != "lost":
                if part: await pg.evaluate("(s) => document.querySelector(s).scrollIntoView({ block: 'start', behavior: 'instant' })", part)
                await pg.wait_for_timeout(400)
                await pg.set_viewport_size({"width": w, "height": h})
                await pg.wait_for_timeout(1300)
                st = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS])
                assert st["off"] and not st["live"] and not (pins and st["stage"] == "sticky") and not st["controls"] and not st["inert"], (tag, "turned back, the room is not the ordinary page", st)
                if path != "research.html":
                    read = await room_unread(pg, room)
                    assert not read["unread"], (tag, f"turned back: {len(read['unread'])} of {read['runs']} runs of the room's text are never shown", read["unread"][:6])
            assert not errs, (tag, errs[:3])
            left += 1
            await ctx.close()
    assert left >= 1, ("room_exit: no room started on this renderer, nothing was tested", skipped)
    assert MODE["gl"] == "swiftshader" or not skipped, ("room_exit: on a real GPU every room must start", skipped)
    print(f"room_exit: {left} exits (a lost context, a window made short, a phone turned) across {len(ROOMS)} rooms: each time .is-off, nothing pinned, no control and no inert part left, the reader at the part they were reading, no frame asked for, all of the room's text shown"
          + (f"; not started on this renderer, so nothing to leave: {len(skipped)} ({', '.join(sorted(set(t.split('@')[0] for t in skipped)))})" if skipped else ""))


PINNED = ("lifecycles.html", "platform.html", "evidence.html", "company.html")   # the rooms that pin their stage for several screens
FORCE_ROOM = "window.__raForce = true;"   # Security Architecture's room starts on a software renderer too (its loader's own switch): the faults below come before anything is drawn


@check
async def room_turned_early(b):
    """A phone turned while its room is still on the way (with the three.js library held at
    390 x 844 and the phone turned to 844 x 390, the stylesheet had let go of the stage and nobody heard; the library
    then arrived, and the room posed an ordinary page: on Lifecycles two entries on screen at opacity 0, on Security
    Architecture the explorer, on Proof the verification clipped away, on Company the story; the live site did the
    same). On the four pages that pin a stage, under reduced motion as in the review, three moments: the room's first
    script has not come (Company too since 22 Dec 2026: the guard arms it), the library has
    not come, the room's models have not come. The phone is turned: the room lets go there and then. What was held is
    released: the room must not start (no .is-live, no .is-on, no hook of its own on the page), every run of its text is
    shown, and turned back upright it is still the ordinary page."""
    slow, done = max(1.0, MODE["throttle"]), []
    moments = {"its first script": None, "the library": "**/vendor/three/three.core.min.js*", "its models": "**/*.bin"}
    async def one(path, moment):
        room = ROOMS[path][0]
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True, reduced_motion="reduce")
        await ctx.add_init_script(FORCE_ROOM + room_log(room))
        pg = await ctx.new_page()
        tag, errs, hit, gate = f"{path}: turned before {moment} came", [], asyncio.Event(), asyncio.Event()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        async def hold(route, _request=None):
            hit.set(); await gate.wait()
            try: await route.continue_()
            except Exception: pass                                      # the page was closed meanwhile
        await pg.route(moments[moment] or GUARDED[path][1], hold)
        await pg.goto(f"{BASE}/{path}", wait_until="commit")
        try: await asyncio.wait_for(hit.wait(), 25 * slow)
        except asyncio.TimeoutError: raise AssertionError((tag, "it was never asked for, nothing was tested", await pg.evaluate("window.__roomLog")))
        await pg.wait_for_timeout(300)
        assert not await pg.evaluate(ROOM_EXITED), (tag, "the room had let go before the phone was turned, nothing was tested", await pg.evaluate("window.__roomLog"))
        await pg.set_viewport_size({"width": 844, "height": 390})
        assert await until(pg, ROOM_EXITED, int(2000 * slow)), (tag, "the stylesheet let go of the stage and the room did not", await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS]))
        gate.set()
        await pg.wait_for_timeout(int(2500 * slow))
        for turned in (True, False):
            if not turned: await pg.set_viewport_size({"width": 390, "height": 844}); await pg.wait_for_timeout(1300)
            st, log, hooks = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS]), await pg.evaluate("window.__roomLog"), await pg.evaluate(ROOM_HOOKS)
            where = tag if turned else tag + ", then turned back"
            assert log[-1][1] == "is-off" and st["stage"] != "sticky" and not st["controls"] and not st["inert"], (where, "the room is not the ordinary page", st, log)
            assert moment == "its models" or not any("is-live" in x[1] for x in log), (where, "the room started on a page that is no longer pinned", log)
            assert not hooks, (where, "the room that let go still has its hook on the page", hooks)
            read = await room_unread(pg, room, 200)
            assert not read["unread"], (where, f"{len(read['unread'])} of {read['runs']} runs of the room's text are never shown", read["unread"][:6])
        assert not errs, (tag, errs[:3])
        done.append(tag); await ctx.close()
    bad = []
    for moment in moments:                                              # nothing is drawn while a room is on its way
        await side_by_side([lambda path=path: gathered(bad, f"{path}: turned before {moment} came", lambda: one(path, moment)) for path in PINNED])
    assert not bad, f"{len(bad)} of {3 * len(PINNED)} cases:\n  " + "\n  ".join(bad)
    assert len(done) == 3 * len(PINNED), done
    print(f"room_turned_early: {len(done)} turns on {len(PINNED)} pages (before the room's first script, the library, or its models came): the room lets go at once, does not start when they come, and all of its text is shown, turned and turned back")


@check
async def room_below(b):
    """A reader who has left a room is not taken back into it when it lets go (at the foot of
    Lifecycles, 2,355 px below its room, a lost graphics context moved the page from 8,192 to 2,438, to the gate the
    camera had stopped at; Security Architecture, Proof and Company did the same). On the four pages that pin a stage,
    with the room running: the reader stops midway, then goes straight on, once to the page's foot and once to where the
    next section has risen to a third of the screen from its top. The context is lost at 1366 x 768: what the reader saw
    (the footer; the next section) stays where it was on the screen, to 3 px. A 390 x 844 phone is turned to 844 x 390:
    it is still on the screen. Where a renderer does not start a room there is nothing to leave."""
    slow, done, skipped, bad = max(1.0, MODE["throttle"]), [], [], []
    where = """([s, foot]) => { const h = document.querySelector(s), n = foot ? document.querySelector('.footer') : h.nextElementSibling; return [Math.round(n.getBoundingClientRect().top * 10) / 10, innerHeight, Math.round(scrollY)]; }"""
    async def one(path, way, foot):
        room, cv, y, _, _ = ROOMS[path]
        w, h = (1366, 768) if way == "lost" else (390, 844)
        ctx, pg = await open_page(b, path, w, h, touch=w < 500)
        tag = f"{path}@{w}, {way} {'at the foot' if foot else 'as the next section rises'}"
        assert await until(pg, f"({ROOM_UP})({json.dumps(room)})", int(40000 * slow)), (tag, "the room neither started nor let go")
        if not await pg.evaluate(f"document.querySelector({json.dumps(room)}).matches('.is-live.is-on')"):
            why_not = await pg.evaluate(ROOM_NO_GPU)
            assert why_not and path == "platform.html", (tag, "the room did not start")
            skipped.append(tag); await ctx.close(); return
        await pg.evaluate("(y) => scrollTo({ top: y, behavior: 'instant' })", y)
        await pg.wait_for_timeout(int(700 * slow))
        await pg.evaluate("([s, foot]) => scrollTo({ top: foot ? 1e6 : scrollY + document.querySelector(s).nextElementSibling.getBoundingClientRect().top - innerHeight * 0.32, behavior: 'instant' })", [room, foot])
        await pg.wait_for_timeout(int(700 * slow))
        a = await pg.evaluate(where, [room, foot])
        if way == "lost": await pg.evaluate("(s) => { const c = document.querySelector(s); (c.getContext('webgl2') || c.getContext('webgl')).getExtension('WEBGL_lose_context').loseContext(); }", cv)
        else: await pg.set_viewport_size({"width": 844, "height": 390})
        assert await until(pg, f"document.querySelector({json.dumps(room)}).classList.contains('is-off')", int(8000 * slow)), (tag, "the room did not let go")
        await pg.wait_for_timeout(1200)                                  # past site.js's own settle after a resize
        z = await pg.evaluate(where, [room, foot])
        what = "the footer" if foot else "the next section"
        if way == "lost": assert abs(z[0] - a[0]) <= 3, (tag, f"{what} stood at {a[0]:.0f} px on the screen and is at {z[0]:.0f}; scrollY {a[2]} -> {z[2]}")
        else: assert z[0] < z[1] * 0.9, (tag, f"{what} was on the screen ({a[0]:.0f} of {a[1]} px) and is not ({z[0]:.0f} of {z[1]}); scrollY {a[2]} -> {z[2]}")
        done.append(tag); await ctx.close()
    for path in PINNED:
        for way in ("lost", "turned"):
            for foot in (True, False): await gathered(bad, f"{path}, {way}", lambda: one(path, way, foot))
    assert not bad, f"{len(bad)} of {4 * len(PINNED)} cases:\n  " + "\n  ".join(bad)
    assert done, ("no room started on this renderer, nothing was tested", skipped)
    print(f"room_below: {len(done)} exits (a lost context, a turned phone) with the reader past the room, at the page's foot or as the next section rises: what they saw is still there" + (f"; not started on this renderer: {len(skipped)} (Security Architecture)" if skipped else ""))


@check
async def room_refusal(b):
    """A room whose model is refused while it is still being built leaves the page as if it had never come (second
    on Security Architecture the refusal came during a pause of the start-up, before the room had
    anything to clean up; the start-up went on, paused the explorer's own drawing, added the boundary's button and
    listened to the layers, and opening layer 07 scrolled the ordinary page from 1,563 to 1,842). At 390 x 844 and four
    times slower than this machine, on the four pages that pin a stage: every model file is refused, the room's start-up
    has run to its end (it gives its renderer back), and then: .is-off, no control and no hook of the room, nothing
    added to the stage, no part inert. On Security Architecture the explorer's drawing is not paused, and opening layer
    07 opens it and moves the page by nothing."""
    slow, done = max(1.0, MODE["throttle"]), []
    # the renderer takes its listener for a lost context off the canvas when it is given back: the start-up's last act
    ended = """(() => { window.__ended = 0; const off = EventTarget.prototype.removeEventListener; EventTarget.prototype.removeEventListener = function (t) { if (t === 'webglcontextlost') window.__ended++; return off.apply(this, arguments); }; })();"""
    async def one(path):
        room = ROOMS[path][0]
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        await ctx.add_init_script(FORCE_ROOM + ended + room_log(room))
        pg = await ctx.new_page()
        if MODE["throttle"] < 4:
            cdp = await pg.context.new_cdp_session(pg); await cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4}); CDP_KEEP.append(cdp)
        tag, asked, errs = f"{path}: its models refused while it is built", [], []
        pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
        async def refuse(route, _request=None, asked=asked): asked.append(1); await route.abort()
        await pg.route("**/*.bin", refuse)
        await pg.goto(f"{BASE}/{path}", wait_until="load")
        assert await until(pg, ROOM_EXITED, int(30000 * slow)), (tag, "the room never let go", await pg.evaluate("window.__roomLog"))
        assert asked, (tag, "no model was asked for, nothing was tested")
        assert await until(pg, "window.__ended > 0", int(30000 * slow)), (tag, "the start-up never gave its renderer back")
        await pg.wait_for_timeout(500)
        st, hooks = await pg.evaluate(ROOM_STATE, [room, ROOM_CONTROLS + ", .ra-bound"]), await pg.evaluate(ROOM_HOOKS)
        left = await pg.evaluate("(s) => document.querySelectorAll(s + ' :is(.ra-bound, .rp-dl)').length", room)
        assert st["off"] and not st["live"] and not st["controls"] and not st["inert"], (tag, "the room let go and left something behind", st)
        paused = await pg.evaluate("(() => { const a = document.querySelector('.arch'); return a ? [a.classList.contains('is-paused'), document.querySelector('.arch-motion').textContent.trim()] : [false]; })()")
        assert not hooks and not left and not paused[0], (tag, "the room let go and left something behind: its hook, parts it added to the page, the explorer's own drawing paused", hooks, left, paused)
        if path == "platform.html":
            layer = pg.locator(".arch-layer").nth(6)
            await layer.scroll_into_view_if_needed(); await pg.wait_for_timeout(600)
            y0 = await pg.evaluate("scrollY")
            await layer.click(); await pg.wait_for_timeout(1500)
            y1 = await pg.evaluate("scrollY")
            assert await layer.get_attribute("aria-expanded") == "true" and abs(y1 - y0) <= 2, (tag, f"opening layer 07 should open it and leave the page where it is: scrollY {y0} -> {y1}, expanded {await layer.get_attribute('aria-expanded')}")
        assert not errs, (tag, errs[:3])
        done.append(path.split(".")[0]); await ctx.close()
    bad = []
    for path in PINNED: await gathered(bad, f"{path}: its models refused while it is built", lambda: one(path))
    assert not bad, f"{len(bad)} of {len(PINNED)} pages:\n  " + "\n  ".join(bad)
    print(f"room_refusal: {', '.join(done)}: models refused while the room was being built: no control, no hook, no part of the room left; Security Architecture's explorer draws, and opening layer 07 does not move the page")


ROOM_HEADINGS = """(s) => Array.from(document.querySelectorAll(s + ' h1, ' + s + ' h2, ' + s + ' h3')).filter(e => { for (let x = e; x; x = x.parentElement) { if (x.hidden || getComputedStyle(x).display === 'none') return false; } return true; })
  .map(e => e.textContent.replace(/[\\s\\u00a0]+/g, '')).filter(Boolean)"""   # compared without spaces: an accessible name joins inline parts with one, the text does not
ROOM_BARRED = """(s) => Array.from(document.querySelectorAll(s + ' *')).filter(e => (e.inert || e.getAttribute('aria-hidden') === 'true') && e.querySelector('h1, h2, h3, a[href], button')).map(e => e.className || e.tagName)"""


@check
async def room_reading(b):
    """A room keeps one reading order for a screen reader wherever the camera stands (on Lifecycles
    the introduction was inert at load, so the Lifecycle 01 heading, the ETF explanation and the six-gate description
    were out of the accessibility tree; scrolled into the gates, the H1 and 'Run one simulated session' were too).
    On the six room pages at 1440 x 900, at the room's top, a third of the way in and near its end: every heading
    written in the room (h1 to h3, not display: none) is a heading in the browser's accessibility tree, and no element
    that holds a heading, a link or a button is inert or aria-hidden. On Lifecycles, where the room runs: from the
    gates, Shift+Tab from the first gate's button reaches 'Run one simulated session' and the room brings the first
    screen back with it (the route back to the page's first action)."""
    slow, n, back = max(1.0, MODE["throttle"]), 0, False
    for path, (room, cv, y, part, shortens) in ROOMS.items():
        ctx, pg = await open_page(b, path, 1440, 900)
        assert await until(pg, f"({ROOM_UP})({json.dumps(room)})", int(40000 * slow)), (path, "the room neither started nor let go")
        live = room_ran(path, await pg.evaluate(f"document.querySelector({json.dumps(room)}).matches('.is-live.is-on')"), "the reading order with the room running" + (", and Shift+Tab from its gates" if path == "lifecycles.html" else ""))
        cdp = await pg.context.new_cdp_session(pg)
        for frac in (0, 0.35, 0.85):
            await pg.evaluate("([s, f]) => { const r = document.querySelector(s).getBoundingClientRect(); scrollTo({ top: Math.max(0, r.top + scrollY + f * Math.max(0, r.height - innerHeight)), behavior: 'instant' }); }", [room, frac])
            await pg.wait_for_timeout(int(1000 * slow))
            want = await pg.evaluate(ROOM_HEADINGS, room)
            tree = (await cdp.send("Accessibility.getFullAXTree"))["nodes"]
            have = {re.sub(r"[\s\u00a0]+", "", (nd.get("name") or {}).get("value") or "") for nd in tree if (nd.get("role") or {}).get("value") == "heading" and not nd.get("ignored")}
            missing = [t for t in want if t not in have]
            assert want and not missing, (path, f"{int(frac * 100)} % into the room", "headings written in the room but not in the accessibility tree", missing)
            barred = await pg.evaluate(ROOM_BARRED, room)
            assert not barred, (path, f"{int(frac * 100)} % into the room", "inert or aria-hidden around a heading, a link or a button", barred)
            n += 1
        if path == "lifecycles.html" and live:
            await pg.evaluate("scrollTo({ top: 1800, behavior: 'instant' })")
            await pg.wait_for_timeout(int(1400 * slow))
            assert await pg.evaluate("+getComputedStyle(document.querySelector('.lr-first')).opacity < 0.1"), (path, "at the gates the first screen's words should have left the picture")
            await pg.locator(".lr-rail button").first.focus()
            await pg.keyboard.press("Shift+Tab")
            assert await until(pg, "document.activeElement && document.activeElement.matches('.lr-first a') && +getComputedStyle(document.querySelector('.lr-first')).opacity > 0.9", int(6000 * slow)), (
                path, "Shift+Tab from the first gate did not reach 'Run one simulated session' with the first screen shown",
                await pg.evaluate("[document.activeElement && (document.activeElement.className || document.activeElement.tagName), getComputedStyle(document.querySelector('.lr-first')).opacity, scrollY]"))
            back = True
        await ctx.close()
    print(f"room_reading: {n} readings on {len(ROOMS)} room pages (the room's top, a third in, near its end): every heading written in the room is in the accessibility tree, nothing inert or aria-hidden around a heading, link or button" + ("; Lifecycles: Shift+Tab from the gates reaches the first screen's link and brings the first screen back" if back else ""))


# every run of text on screen that a reader can see (its box, its words), within the given parts of a room
SAID = r"""(sel) => { const W = innerWidth, H = innerHeight, out = []; for (const root of document.querySelectorAll(sel)) { const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode, e = n.parentElement; if (!n.data.trim() || e.closest('script, noscript, svg, .sr-only')) continue;
    let o = 1; for (let c = e; c && c !== document.body; c = c.parentElement) { const s = getComputedStyle(c); if (s.visibility === 'hidden' || s.display === 'none' || /^inset/.test(s.clipPath)) o = 0; o *= +s.opacity; } if (o < .6) continue;
    const r = document.createRange(); r.selectNodeContents(n); for (const b of r.getClientRects()) if (b.width > 1 && b.height > 1) out.push([b.left, b.top, b.right, b.bottom, n.data.replace(/\s+/g, ' ').trim(), b.left >= -1 && b.top >= 0 && b.right <= W + 1 && b.bottom <= H + 1]); } }
  return out; }"""


# what the two pages say of the record and of the cost index (22 Dec 2026: the pairs were looked for anywhere
# on the screen, so two of them could have traded places; and one step on, the record stood without its limit)
SESSION_LIMIT = "Limited proof-of-concept period on live capital · not a forecast"
COST_PAIRS = {"Cost of carry": (45, 0), "Counterparty risk": (37, 0), "Technology": (10, 3.3), "Management": (8, 4)}
COST_SUM = "In this illustrative model 100 falls to 7.3; our 90% is that fall, rounded down."
# a cost's row as the page shows it: its name, its pair, and the blocks drawn in it (how many, and how much of them is filled)
COST_READ = r"""(root) => [...document.querySelectorAll(root + ' .pf-ck > div')].map(d => { const t = e => e ? e.textContent.replace(/\s+/g, ' ').trim() : '', g = [...d.querySelectorAll('.cost-blk i')];
  return { name: t(d.querySelector('dt')), pair: t(d.querySelector('dd > b')), seen: [d.querySelector('dt'), d.querySelector('dd > b')].every(e => e && e.getClientRects().length && getComputedStyle(e).visibility === 'visible'),
    n: g.length, kept: g.reduce((a, i) => a + (i.matches('.is-gone, .is-rest') ? 0 : i.matches('.is-part') ? parseFloat(i.style.getPropertyValue('--f')) / 100 : 1), 0) }; })"""
async def cost_rows_read(pg, tag, root):
    """each named cost shows its own two weights, and the blocks in its row are those two weights"""
    rows = await pg.evaluate(COST_READ, root)
    bad = [] if [r["name"] for r in rows] == list(COST_PAIRS) else [f"{tag}: the costs named are {[r['name'] for r in rows]}"]
    for r in rows:
        a, k = COST_PAIRS.get(r["name"], (None, None))
        if a is not None and (r["pair"] != f"{a:g} → {k:g}" or not r["seen"]): bad.append(f"{tag}: {r['name']} reads {r['pair']!r}{'' if r['seen'] else ' (not shown)'}; its weights are {a:g} and {k:g}")
        if a is not None and r["n"] and (r["n"] != a or abs(r["kept"] - k) > 0.05): bad.append(f"{tag}: {r['name']} is drawn as {r['n']} blocks, {r['kept']:.1f} of them kept; its weights are {a:g} and {k:g}")
    return bad
def words_meet(runs):
    """the runs of words (SAID) that lie over one another: by more than a third of the lower one's height, as lines set close do not"""
    out = []
    for i, x in enumerate(runs):
        for y in runs[i + 1:]:
            tall = min(x[3] - x[1], y[3] - y[1])
            if min(x[2], y[2]) - max(x[0], y[0]) > 1 and min(x[3], y[3]) - max(x[1], y[1]) > max(3, tall * .34): out.append(f"{x[4]!r} lies over {y[4]!r}")
    return out


NO_GL = "(() => { const o = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function(k, ...a) { return /webgl/.test(k) ? null : o.call(this, k, ...a); }; })();"
LIMIT_AT = r"""(sel) => { const [rec, lim] = sel.map(s => document.querySelector(s)); if (!rec || !lim) return null;
  const box = e => { const r = document.createRange(); r.selectNodeContents(e); const b = (e.matches('.proof') ? e : r).getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
  const seen = e => { let o = 1; for (let c = e; c && c !== document.documentElement; c = c.parentElement) { const s = getComputedStyle(c); if (s.visibility !== 'visible' || s.display === 'none' || /^inset/.test(s.clipPath) || c.getAttribute('aria-hidden') === 'true' || c.inert) return 0; o *= +s.opacity; } return o; };
  return { rec: box(rec), lim: box(lim), seen: [seen(rec), seen(lim)], says: lim.textContent.replace(/\s+/g, ' ').trim(), day: rec.textContent.replace(/\s+/g, ' ').trim().slice(0, 6), size: parseFloat(getComputedStyle(lim).fontSize), nav: document.querySelector('.nav').getBoundingClientRect().bottom, W: innerWidth, H: innerHeight }; }"""


@check
async def layers_by_name(b):
    """22 Dec 2026: in Security Architecture's descent a phone showed eight numbers and no names, so
    a reader could not jump to a layer they knew by name. At 390 x 844, 375 x 667 and 320 x 568 (touch) and on an upright
    tablet: with the room running, all eight names and "The boundary" stand in the index at every stop tried, whole, in the
    window, none over another, each a target of 24 px or more; the index keeps its place from stop to stop; and a tap on
    MCP server, on The boundary and on Model layer takes the reader there, with that layer's sentence under the index.
    And "See the stack run on live capital" leads first to the page that shows it, Proof."""
    names = ["Signal intelligence", "Model layer", "Domain-specific agents", "Execution Council", "Routing layer", "Execution layer", "MCP server", "Authentication layer"]
    read = r"""() => { const list = document.querySelector('#architecture .arch-list'), W = innerWidth, H = innerHeight, box = r => [r.left, r.top, r.right, r.bottom];
      const text = e => { const g = document.createRange(); g.selectNodeContents(e); return box(g.getBoundingClientRect()); }, shown = e => { let o = 1; for (let x = e; x; x = x.parentElement) o *= +getComputedStyle(x).opacity; return o > .9 && getComputedStyle(e).visibility !== 'hidden' && getComputedStyle(e).clipPath === 'none'; };
      const rows = [...list.querySelectorAll('.arch-layer')].map(b => { const n = b.querySelector('.nm'); return { name: n.textContent.replace(/\s+/g, ' ').trim(), ok: shown(n), text: text(n), hit: box(b.getBoundingClientRect()), on: b.getAttribute('aria-expanded') }; });
      const bd = list.querySelector('.ra-bound'); rows.splice(4, 0, { name: 'The boundary', ok: shown(bd), text: box(bd.getBoundingClientRect()), hit: box(bd.getBoundingClientRect()), on: bd.getAttribute('aria-current') });
      const p = list.querySelector('.arch-panel:not([hidden]) > p'), l = list.querySelector('.arch-bound.ra-at .ab-line'), say = p || l;
      return { at: document.querySelector('[data-room-arch]').dataset.at, top: list.getBoundingClientRect().top, rows, say: say ? say.textContent.replace(/\s+/g, ' ').trim() : '', sayBox: say ? text(say) : null, W, H }; }"""
    done = []
    for w, h in ((390, 844), (375, 667), (320, 568), (768, 1024)):
        tag, errs = f"platform.html@{w}x{h}", []
        ctx, pg = await open_page(b, "platform.html", w, h, touch=True, errs=errs)
        assert await until(pg, ROOM_SETTLED, patience(30000)), (tag, "the room neither ran nor stood down")
        first = await pg.evaluate("(() => { const a = document.querySelector('.cta-band .row a'); return a ? a.getAttribute('href') : ''; })()")
        assert first == "evidence.html", (tag, "'See the stack run on live capital' leads first to", first)
        if not room_ran(tag, await pg.evaluate("document.querySelector('[data-room-arch]').matches('.is-live.is-on')"), "the index of names in the descent"): await ctx.close(); break
        await pg.locator(".ra-first a[href='#architecture']").tap()
        tops = []
        async def stands(at, say):
            ok = await until(pg, f"(() => {{ const h = document.querySelector('[data-room-arch]'); return h.dataset.at === '{at}' && +getComputedStyle(h.querySelector('.ra-open')).opacity > .95; }})()", patience(12000))
            await pg.wait_for_timeout(900)
            g = await pg.evaluate(read)
            assert ok and g["at"] == str(at), (tag, "the camera is not at stop", at, g["at"])
            assert say in g["say"] and g["sayBox"][3] <= g["H"] and g["sayBox"][1] >= g["rows"][4]["hit"][3], (tag, at, "the open layer's sentence", g["say"], g["sayBox"])
            assert [r["name"] for r in g["rows"]] == names[:4] + ["The boundary"] + names[4:], (tag, at, [r["name"] for r in g["rows"]])
            for r in g["rows"]:
                l, t, rr, bb = r["text"]
                assert r["ok"] and l >= 0 and rr <= g["W"] and t >= 64 and bb <= g["H"], (tag, at, "a name a reader cannot see whole", r)
                assert r["hit"][3] - r["hit"][1] >= 24 and r["hit"][2] - r["hit"][0] >= 24, (tag, at, "a target under 24 px", r)
            for i, a in enumerate(g["rows"]):
                for c in g["rows"][i + 1:]:
                    x, y = min(a["text"][2], c["text"][2]) - max(a["text"][0], c["text"][0]), min(a["text"][3], c["text"][3]) - max(a["text"][1], c["text"][1])
                    assert x <= 1 or y <= 1, (tag, at, "two names over each other", a, c)
            tops.append(g["top"])
        await stands(1, "live data")
        for name, at, say in (("MCP server", 8, "secure, customer-scoped MCP servers"), ("The boundary", 5, "nothing crosses it without a decision"), ("Model layer", 2, "execute nothing on its own")):
            await (pg.locator(".ra-bound") if at == 5 else pg.locator(f".arch-layer:has-text('{name}')")).tap()
            await stands(at, say)
        assert max(tops) - min(tops) <= 1, (tag, "the index moves from stop to stop", tops)
        assert not errs, (tag, errs)
        done.append(f"{w} x {h}"); await ctx.close()
    print(f"layers_by_name: Proof is the first way on from 'See the stack run on live capital'; the eight names and the boundary stand in the index, whole, and a tap on a name leads to its floor ({', '.join(done) or 'no room on this renderer'})")


@check
async def lc_settles(b):
    """22 Dec 2026: P-47524, followed from Signal on, was gone at Settle on a phone, and on a desktop its
    label stayed at Matching for a reader who stopped a little past the last station. At 1440 x 900, 390 x 844 and
    320 x 568, coming to rest at four places from the last station on, as far as the next section's rise leaves the record
    in the picture: within a few seconds the label stands, whole and in the window, and says that the order is in the
    ledger; it lies over none of the gate's own words. With every letter LETTER_PX wider (CI's renderer) the six names of
    the step strip and the foot stay between the window's edges on both phones, at a gate and at the last one."""
    read = r"""() => { const q = s => document.querySelector(s), b = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, t = q('.lr-tag'), li = q('.lr-beats > li:last-child'), g = document.createRange();
      const words = [...li.querySelectorAll('h3, .lr-p')].map(e => { g.selectNodeContents(e); return b(g); });
      const strip = [...document.querySelectorAll('.lr-rail button, .lr-foot > *, .lr-acts > *')].filter(e => e.getClientRects().length).map(e => [e.textContent.trim().replace(/\s+/g, ' ') || e.className, ...b(e)]);
      return { s: __lr.s, o: +t.style.opacity, says: t.innerText.replace(/\s+/g, ' ').trim(), tag: b(t), wordsO: +li.style.opacity, words, strip, W: innerWidth, H: innerHeight }; }"""
    go = "(v) => { const h = document.querySelector('.lr'), r = h.getBoundingClientRect(); scrollTo({ top: scrollY + r.top + v * (r.height - document.querySelector('.lr-stage').clientHeight) / 9, behavior: 'instant' }); }"
    done = []
    for w, h in ((1440, 900), (390, 844), (320, 568)):
        tag, errs = f"lifecycles.html@{w}x{h}", []
        ctx, pg = await open_page(b, "lifecycles.html", w, h, touch=w < 500, errs=errs)
        assert await until(pg, ROOM_ANY, patience(30000)), (tag, "the room neither ran nor stood down")
        if not room_ran(tag, await pg.evaluate("document.querySelector('.lr').matches('.is-on') && !!window.__lr"), "the order at the last gate"): await ctx.close(); break
        await pg.evaluate("document.fonts.ready.then(() => 1)")
        for at in (8.0, 8.2, 8.4, 8.6):
            await pg.evaluate(go, 7.0); await pg.wait_for_timeout(300)
            await pg.evaluate(go, at)
            ok = await until(pg, "(() => { const t = document.querySelector('.lr-tag'); return __lr.s > 7.9 && +t.style.opacity > .9 && t.lastElementChild.textContent === 'In the ledger'; })()", patience(9000))
            g = await pg.evaluate(read)
            assert ok and g["says"].startswith("P-47524"), (tag, f"stopped at {at}, the order's label", g["says"], "opacity", g["o"])
            l, t, r, bb = g["tag"]
            assert l >= 0 and r <= g["W"] and t >= 64 and bb <= g["H"], (tag, at, "the label is not whole in the window", g["tag"])
            over = [x for x in g["words"] if g["wordsO"] > .02 and min(r, x[2]) - max(l, x[0]) > 1 and min(bb, x[3]) - max(t, x[1]) > 1]
            assert not over, (tag, at, "the label lies over the gate's words", g["tag"], over)
        if w < 500 and not (await pg.evaluate(WHOLE_PX))["whole"]:
            await letters(pg, LETTER_PX)
            for at in (3.0, 8.0):
                await pg.evaluate(go, at); await pg.wait_for_timeout(700)
                out = [x for x in (await pg.evaluate(read))["strip"] if x[1] < -.5 or x[3] > w + .5]
                assert not out, (tag, at, "with wide letters these leave the window", out)
        assert not errs, (tag, errs)
        done.append(f"{w} x {h}"); await ctx.close()
    print(f"lc_settles: P-47524 is followed to 'In the ledger' wherever the reader stops at the last gate, clear of its words; the step strip and the foot hold their words with wide letters ({', '.join(done) or 'no room on this renderer'})")


@check
async def session_limit(b):
    """Wherever the record of a session is on screen, what limits it stands beside it (22 Dec 2026: opened at
    evidence.html#verification the page showed "Day 10, Discount, Broker confirmation, Settled" under "Schematic ·
    Illustrative" alone, which speaks of the drawing). Proof opened directly at #verification, at eight sizes from 320 x 568 to
    1440 x 900, with the room and on the ordinary page (a window too short for the room; no WebGL): the record and, within
    three lines of it, SESSION_LIMIT, both whole on one screen between the bar and the window's edge, at full strength, not
    hidden from a screen reader (it is read out in the accessibility tree right after the record), at 13 px or more, over no
    other words. The same at the top of the page, where the record is the chart: the limit and the whole chart fit on one
    screen. And with another session chosen in the chart it stays beside that one's record. Without JavaScript the same
    sentence stands under the record."""
    slow, bad, done = max(1.0, MODE["throttle"]), [], []
    async def beside(pg, tag, what, sel, gap):
        r = await pg.evaluate(LIMIT_AT, sel)
        if not r: bad.append(f"{tag}: {what}: no record, or nothing that limits it"); return None
        if r["says"] != SESSION_LIMIT: bad.append(f"{tag}: {what}: beside the record: {r['says']!r}")
        if min(r["seen"]) < 0.99: bad.append(f"{tag}: {what}: the record is shown at {r['seen'][0]:.2f}, its limit at {r['seen'][1]:.2f} (0: hidden, also from a screen reader)"); return r
        for name, q in (("the record", r["rec"]), ("its limit", r["lim"])):
            if q[0] < -0.5 or q[2] > r["W"] + 0.5 or q[1] < r["nav"] - 1 or q[3] > r["H"] + 1: bad.append(f"{tag}: {what}: {name} is not whole on the screen ({[round(v) for v in q]}, bar to {r['nav']:.0f}, window {r['W']} x {r['H']})")
        away = max(r["lim"][1] - r["rec"][3], r["rec"][1] - r["lim"][3], 0)
        if away > gap: bad.append(f"{tag}: {what}: the limit stands {away:.0f} px from the record ({gap} at most)")
        if r["size"] < 13: bad.append(f"{tag}: {what}: the limit is set at {r['size']} px")
        return r
    async def one(w, h, gl=True):
        ctx, pg = await open_page(b, "evidence.html#verification", w, h, touch=w < 600, init=None if gl else NO_GL)
        tag = f"evidence.html#verification@{w}x{h}{'' if gl else ' without WebGL'}"; st = await proof_room_state(pg)
        if st: assert await until(pg, "(() => { const c = document.querySelector('#verification > .container'); return c.classList.contains('is-here') && getComputedStyle(c).clipPath === 'none' && +getComputedStyle(c).opacity > .99; })()", int(15000 * slow)), (tag, "the address did not land on the documents")
        else: await pg.evaluate("document.querySelector('.pf-rec').scrollIntoView({ block: 'center', behavior: 'instant' })")
        await pg.wait_for_timeout(int(500 * slow))
        await beside(pg, tag, "the documents", [".pf-rec", ".pf-rec-h"], 60)
        bad.extend(f"{tag}: {m}" for m in words_meet(await pg.evaluate(SAID, "#verification, .rp-foot")) if "Limited" in m or "live capital" in m or "forecast" in m)
        cdp = await pg.context.new_cdp_session(pg)
        nodes = {nd["nodeId"]: nd for nd in (await cdp.send("Accessibility.getFullAXTree"))["nodes"]}; words, walk = [], [next(k for k, nd in nodes.items() if not nd.get("parentId"))]
        while walk:                                                        # in reading order: the tree from its root, not the order the browser lists it in
            nd = nodes.get(walk.pop())
            if not nd: continue
            if (nd.get("role") or {}).get("value") == "StaticText" and not nd.get("ignored"): words.append((nd.get("name") or {}).get("value") or ""); continue
            walk += reversed(nd.get("childIds") or [])
        read = re.sub(r"\s+", " ", " ".join(words))
        if not re.search(r"Settled ?Limited ?proof-of-concept ?period ?on live capital ?· ?not a forecast", read): bad.append(f"{tag}: a screen reader does not hear the limit after the record ({read[read.find('Day 10') : read.find('Day 10') + 140]!r})")
        if st: await pg.evaluate(PROOF_STATION, 0)
        else: await pg.evaluate("scrollTo({ top: document.querySelector('.hero-copy .pf-lc-hedge').getBoundingClientRect().top + scrollY - document.querySelector('.nav').offsetHeight - 8, behavior: 'instant' })")
        await until(pg, "(() => { const f = document.querySelector('#performance .pf-record'); return getComputedStyle(f).clipPath === 'none' && +getComputedStyle(f).opacity > .99; })()", int(8000 * slow)); await pg.wait_for_timeout(300)
        await beside(pg, tag, "the chart", [".pf-record .proof", ".hero-copy .pf-lc-hedge"], 160)
        if w in (1440, 390) and gl:
            await pg.evaluate("document.querySelectorAll('#performance .pf-lane')[0].click()"); await pg.evaluate(PROOF_STATION, 1)
            if st: await until(pg, "document.querySelector('#verification > .container').classList.contains('is-here')", int(8000 * slow))
            else: await pg.evaluate("document.querySelector('.pf-rec').scrollIntoView({ block: 'center', behavior: 'instant' })")
            await pg.wait_for_timeout(int(900 * slow))
            r = await beside(pg, tag, "the first session chosen", [".pf-rec", ".pf-rec-h"], 60)
            if r and r["day"] != "Day 01": bad.append(f"{tag}: the first session chosen, the record reads {r['day']!r}")
        done.append(f"{w}x{h} {'the room' if st else 'the page'}"); await ctx.close()
    for w, h in ((320, 568), (320, 740), (390, 664), (390, 844), (768, 1024), (1024, 768), (1366, 650), (1440, 900)): await one(w, h)
    await one(390, 844, gl=False)
    ctx, pg = await open_page(b, "evidence.html#verification", 390, 844, touch=True, js=False)
    under = pg.locator(".pf-rec + .pf-rec-h")
    if not await under.count() or not await under.is_visible() or re.sub(r"\s+", " ", await under.inner_text()).strip() != SESSION_LIMIT: bad.append("evidence.html without JavaScript: the limit does not stand under the record")
    await ctx.close()
    assert not bad, "session_limit:\n  " + "\n  ".join(bad[:24])
    print(f"session_limit: opened at #verification and at the chart, the record of a session stands with '{SESSION_LIMIT}' beside it, seen and read out ({'; '.join(done)}; without JavaScript too)")


@check
async def cost_sum(b):
    """The cost index on Home and on Proof reads the same and adds up (22 Dec 2026: the printed weights come to
    7.3 where the headline says 90%, and nothing did the sum). On both pages at 320 x 568, 390 x 844, 1024 x 768 and 1440 x 900, on the
    ordinary page: each named cost shows its own two weights and is drawn with that many blocks, so many of them kept
    (COST_PAIRS; room_says asks the same of the room); COST_SUM stands once, whole, at full strength, beside the two totals 100
    and <10 and above the first cost, over no other words; the weights add up to what it says. Home's headline figure keeps
    "90%" (hero_issues holds its qualification)."""
    bad, n = [], 0
    was, now = sum(a for a, _ in COST_PAIRS.values()), sum(k for _, k in COST_PAIRS.values())
    assert f"{was:g} falls to {now:.1f};" in COST_SUM and f"our {int((was - now) // 10) * 10}% is" in COST_SUM, ("the sentence does not say what the weights add up to", was, now)
    for path in ("index.html", "evidence.html"):
        for w, h in ((320, 568), (390, 844), (1024, 768), (1440, 900)):
            ctx, pg = await open_page(b, path, w, h, touch=w < 600, reduced=True, init=NO_GL); tag = f"{path}@{w}x{h}"
            assert await until(pg, "!!document.querySelector('#economics .cost.is-dec')", patience(8000)), (tag, "the cost rows were not built")
            await pg.evaluate("document.querySelector('#economics .cost-rows').scrollIntoView({ block: 'center', behavior: 'instant' })"); await pg.wait_for_timeout(500)
            bad += await cost_rows_read(pg, tag, "#economics"); n += 1
            if not await pg.locator("#economics .cost-sum").count(): bad.append(f"{tag}: nothing beside the totals adds the four costs up"); await ctx.close(); continue
            r = await pg.evaluate(r"""() => { const f = document.querySelector('#economics .cost'), s = f.querySelectorAll('.cost-sum'), b = e => { const r = document.createRange(); r.selectNodeContents(e); const q = r.getBoundingClientRect(); return [q.left, q.top, q.right, q.bottom]; };
              let o = 1; for (let c = s[0]; c && c !== document.body; c = c.parentElement) o *= +getComputedStyle(c).opacity;
              return { n: s.length, says: s[0].textContent.replace(/\s+/g, ' ').trim(), o, sum: b(s[0]), vals: [...f.querySelectorAll('.cost-val')].map(e => [e.textContent.trim(), ...b(e)]), first: f.querySelector('.pf-ck dt').getBoundingClientRect().top, size: parseFloat(getComputedStyle(s[0]).fontSize), W: innerWidth }; }""")
            if r["n"] != 1 or r["says"] != COST_SUM: bad.append(f"{tag}: the sum reads {r['says']!r} ({r['n']} times)")
            if r["o"] < 0.99 or r["size"] < 13 or r["sum"][0] < 0 or r["sum"][2] > r["W"]: bad.append(f"{tag}: the sum is not whole and plain ({r['o']:.2f}, {r['size']} px, {[round(v) for v in r['sum']]})")
            if [v[0] for v in r["vals"]] != ["100", "<10"] or r["sum"][1] - max(v[4] for v in r["vals"]) > 40 or r["sum"][3] > r["first"]: bad.append(f"{tag}: the sum does not stand with the two totals ({r['vals']}, {r['sum']}, first cost from {r['first']:.0f})")
            bad += [f"{tag}: {m}" for m in words_meet(await pg.evaluate(SAID, "#economics .cost"))]
            await ctx.close()
    assert not bad, "cost_sum:\n  " + "\n  ".join(bad[:24])
    print(f"cost_sum: Home and Proof, {n} views: each named cost with its own two weights, printed and drawn; {was:g} to {now:.1f} is said beside the totals")


# the words of Proof's cost figure where its stage is pinned: each named cost's lines, its amount, the column they stand in, the towers, the foot
COST_WORDS = r"""() => { const q = s => document.querySelector(s), b = e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }, tx = n => { const r = document.createRange(); r.selectNodeContents(n); return [...r.getClientRects()]; };
  if (q('.rp').classList.contains('is-off')) return null;
  const ck = q('#economics .pf-ck'), box = b(ck)[2] - parseFloat(getComputedStyle(ck).paddingRight), front = b(document.querySelectorAll('#economics .cost-bar')[1])[0];
  return { box, front, foot: b(q('.rp-foot'))[1], bar: q('.nav').getBoundingClientRect().bottom, top: b(q('#economics .cost-lab'))[1], rows: [...ck.children].map(d => { const dd = d.querySelector('dd'), t = tx(dd.firstChild), n = tx(d.querySelector('dt')), v = b(dd.querySelector('b'));
    return { says: d.querySelector('dt').textContent.trim(), right: Math.max(...t.map(x => x.right)), last: Math.max(...t.map(x => x.bottom)), rule: b(d)[1], name: Math.max(...n.map(x => x.right)), amount: v, under: Math.max(...t.map(x => x.right)) > v[0] && Math.min(...t.map(x => x.top)) < v[3] - 3 }; }) }; }"""


@check
async def cost_words(b):
    """The cost figure of Proof while its stage is pinned, in some sixty windows from 600 to 1440 px wide and 600 to 900 px high (22 Dec
    2026: in a landscape window under 900 px wide "Infrastructure, routing, reconciliation" was held on one line and ran on into
    the second tower, and in a square one the last cost stood in the foot; the checks looked at the usual sizes only). No cost's
    words leave their column (the towers stand outside it), meet their amount or the next cost's rule; the totals clear the bar,
    the last cost the foot. A window under 760 px wide and 740 high is the ordinary page. Only the words are looked at: the
    room's own script is replaced by one that holds the stage, so one page is resized through all of them."""
    ctx, pg = await open_page(b, "company.html", 1280, 900); bad, plain, n = [], [], 0
    await pg.route("**/js/room-proof.js*", lambda r: r.fulfill(status=200, content_type="text/javascript", body="OXA.room.hold();"))
    async def fresh(): await pg.set_viewport_size({"width": 1280, "height": 900}); await pg.goto(f"{BASE}/evidence.html", wait_until="load"); await pg.wait_for_timeout(patience(300))
    sizes = [(w, h) for h in (600, 640, 681, 740, 768, 800, 900) for w in (600, 700, 761, 768, 800, 834, 880, 900, 1024, 1366, 1440) if w >= h]
    await fresh()
    for w, h in sizes:
        await pg.set_viewport_size({"width": w, "height": h}); await wait_frames(pg, f"cost_words {w}x{h}"); r = await pg.evaluate(COST_WORDS); n += 1; tag = f"{w}x{h}"
        if r is None: plain.append(tag); await fresh(); continue                 # let go for good: the next window gets a page of its own
        for x in r["rows"]:
            if x["right"] > r["box"] + 1: bad.append(f"{tag}: the words of {x['says']} run {x['right'] - r['box']:.0f} px out of their column ({x['right'] - r['front']:+.0f} px to the second tower)")
            if x["name"] > x["amount"][0] - 4 or x["under"]: bad.append(f"{tag}: the words of {x['says']} meet their amount")
        bad += [f"{tag}: the next cost's rule runs through the words of {x['says']}" for x, y in zip(r["rows"], r["rows"][1:]) if x["last"] > y["rule"] + 2]
        if r["rows"][-1]["last"] > r["foot"] - 6: bad.append(f"{tag}: the last cost stands {r['rows'][-1]['last'] - r['foot']:.0f} px into the foot")
        if r["top"] < r["bar"] + 4: bad.append(f"{tag}: the totals run under the bar")
    small = [f"{w}x{h}" for w, h in sizes if w <= 760 and h < 740]
    if plain != small: bad.append(f"the ordinary page at {plain}; it is meant for {small}")
    await ctx.close(); assert not bad, f"cost_words, {len(bad)} faults:\n  " + "\n  ".join(bad[:24])
    print(f"cost_words: {n} windows, {len(plain)} of them the ordinary page: every cost's words in their column, clear of amount, rule, bar and foot")


@check
async def room_says(b):
    """What the first screens of Proof and Security Architecture are for (22 Dec 2026): the room carries the fact its page
    exists to tell, where a reader lands. At 1440 x 900, 1280 x 720 and 390 x 844, and where the room is tightest (22 Dec,
    the check ran at the three easy sizes only): Proof at 1366 x 650, 768 x 740, 375 x 844 and 320 x 740, Security
    Architecture at 375 x 553, 320 x 568 and 320 x 500:
    Proof: at the top of the page the claim, what Lifecycle 01 is, the ten basis points and "not a forecast" are on screen
    with all ten sessions, each with its day; the chart is drawn once (while the room draws, the page's own blocks are
    not shown) and the light of the sessions stands on the page's own floor, base and lanes; one stop on, the three
    documents stand whole on screen on their own boxes, each with its name, and the session's record with what limits it;
    two stops on, the towers stand on the two bars with the unit and "illustrative" beside them, each named cost with its
    own two weights (COST_PAIRS). At both stops no run of words lies over another or, at the second, over the second tower
    or its side; a cost's words end above the next one's rule.
    Security Architecture, where its room runs: the eight layers' names stand beside their floors in order, Estimate over
    01-04, the boundary between 04 and 05, Deterministic over 05-08, none over another or over the words or across the
    line the names hang on, all on screen;
    the rejected proposal ends above the boundary, the settled one below layer 08. Where it does not run (a software
    renderer) the words and the still are on the first screen."""
    slow, bad, notes = max(1.0, MODE["throttle"]), [], []
    near = lambda a, q: max(abs(x - y) for x, y in zip(a, q))
    for w, h in ((1440, 900), (1280, 720), (1366, 650), (768, 740), (390, 844), (375, 844), (320, 740)):
        ctx, pg = await open_page(b, "evidence.html", w, h, touch=w < 500); tag = f"evidence.html@{w}x{h}"
        st = await proof_room_state(pg); live = st == "live"
        if st == "pinned": live = await until(pg, "document.querySelector('[data-room]').classList.contains('is-on')", int(20000 * slow))
        if room_ran(tag, live, "the room's sessions, documents and towers on the page's own boxes"): await pg.evaluate(PROOF_AT, 0)
        said = await pg.evaluate(SAID, "#performance"); text = " ".join(t[4] for t in said if t[5])
        for need in ("The broker", "Lifecycle 01", "ETF creation", "basis points", "not a forecast", "10 bps", "Confirmed" if w > 340 else "Conf."):
            if need not in text.replace("\u00a0", " "): bad.append(f"{tag}: the first screen does not show {need!r}")
        days = [t for t in said if re.fullmatch(r"\d\d", t[4])]
        if len(days) != 10 or not all(t[5] for t in days): bad.append(f"{tag}: {sum(1 for t in days if t[5])} of ten sessions are on the first screen")
        q = await pg.evaluate("(() => { const b = s => document.querySelector('#performance ' + s).getBoundingClientRect(), l = b('.pf-lanes'); return { lanes: [l.left, b('.pf-floor').bottom, l.right, b('.pf-base').top], drawn: [...document.querySelectorAll('#performance :is(.pf-c, .pf-g) i')].filter(i => getComputedStyle(i).visibility !== 'hidden').length }; })()")
        if live:
            if q["drawn"]: bad.append(f"{tag}: the chart is drawn twice ({q['drawn']} of the page's blocks shown beside the room's)")
            if near((await pg.evaluate("window.__rp.stands"))["rail"], q["lanes"]) > 2.5: bad.append(f"{tag}: the room's sessions stand at {[round(x) for x in (await pg.evaluate('window.__rp.stands'))['rail']]}, the page's lanes at {[round(x) for x in q['lanes']]}")
            for k, key, sel, words in ((1, "sheets", "#verification .pf-sheet", ("Broker confirmations", "Reconciliation reports", "own record", "Day 10", SESSION_LIMIT)), (2, "towers", "#economics .cost-bar", ("index", "100", "illustrative", "<10", COST_SUM))):
                await pg.evaluate(PROOF_AT, k); await pg.wait_for_timeout(300)
                box, stand = await pg.evaluate("(s) => [...document.querySelectorAll(s)].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })", sel), (await pg.evaluate("window.__rp.stands"))[key]
                if len(box) != len(stand) or any(near(x, y) > 2.5 for x, y in zip(box, stand)): bad.append(f"{tag}: the room's {key} stand at {[[round(v) for v in x] for x in stand]}, their boxes at {[[round(v) for v in x] for x in box]}")
                if any(x[0] < 0 or x[2] > w or x[1] < 0 or x[3] > h for x in box): bad.append(f"{tag}: the {key} are cut by the screen ({[[round(v) for v in x] for x in box]})")
                said = await pg.evaluate(SAID, "#verification, #economics"); text = " ".join(t[4] for t in said if t[5]).replace("\u00a0", " ")
                for need in words:
                    if need not in text: bad.append(f"{tag}, stop {k}: {need!r} is not on screen")
                runs = said + await pg.evaluate(SAID, ".rp-foot")
                bad += [f"{tag}, stop {k}: {m}" for m in words_meet(runs)]
                if k == 2:
                    side = min((await pg.evaluate("window.__rp.stands")).get("side") or box[1][0], box[1][0])
                    over = [(t[4], round(t[2])) for t in await pg.evaluate(SAID, "#economics .pf-ck") if t[2] > side - 1 and t[3] > box[1][1] + 3]
                    if over: bad.append(f"{tag}: a cost's words run on across the second tower, whose side is seen from {side:.0f} ({over})")
                    bad += await cost_rows_read(pg, tag, "#economics")
                    low = await pg.evaluate("() => { const d = [...document.querySelectorAll('#economics .pf-ck > div')]; return d.slice(0, -1).map((e, i) => { const r = document.createRange(); r.selectNodeContents(e.querySelector('dd').firstChild); return [e.querySelector('dt').textContent.trim(), r.getBoundingClientRect().bottom - d[i + 1].getBoundingClientRect().top]; }).filter(x => x[1] > 3); }")
                    if low: bad.append(f"{tag}: the next cost's rule runs through a cost's words ({[(n, round(v, 1)) for n, v in low]} px)")
        notes.append(f"Proof@{w}: {'the room' if live else 'the page'}")
        await ctx.close()
    for w, h in ((1440, 900), (1280, 720), (390, 844), (375, 553), (320, 568), (320, 500)):
        ctx, pg = await open_page(b, "platform.html", w, h, touch=w < 500); tag = f"platform.html@{w}x{h}"
        await until(pg, ROOM_SETTLED, int(20000 * slow)); await pg.wait_for_timeout(1200); r = await pg.evaluate(ARCH_ROOM)
        first = await pg.evaluate(SAID, ".ra-first"); text = " ".join(t[4] for t in first if t[5]).replace("\u00a0", " ")
        for need in ("the boundary,", "eight layers.", "estimate", "deterministic", "approved"):
            if need not in text: bad.append(f"{tag}: the first screen does not show {need!r}")
        if not r["live"]:
            room_ran(tag, False, "the eight layers named beside their floors, and where the two proposals end")
            if not r["poster"]: bad.append(f"{tag}: the room is off and its still is not there")
            notes.append(f"Security Architecture@{w}: the still"); await ctx.close(); continue
        labs = await pg.evaluate(SAID, ".ra-labs"); names = [t for t in labs if not re.fullmatch(r"\d\d", t[4])]
        order = ["Estimate", "Signal intelligence", "Model layer", "Domain-specific agents", "Execution Council", "The boundary", "Deterministic", "Routing layer", "Execution layer", "MCP server", "Authentication layer"]
        got = [t[4] for t in sorted((t for t in names if t[4] in order), key=lambda t: t[1])]
        if got != order: bad.append(f"{tag}: beside the building, from the top: {got}")
        if any(not t[5] for t in labs): bad.append(f"{tag}: cut by the screen: {[t[4] for t in labs if not t[5]]}")
        for i, x in enumerate(labs):
            for y in labs[i + 1:] + first:
                if min(x[2], y[2]) - max(x[0], y[0]) > 1 and min(x[3], y[3]) - max(x[1], y[1]) > 3 and x[4] != y[4]: bad.append(f"{tag}: {x[4]!r} lies over {y[4]!r}")
        cut = await pg.evaluate("(() => { const q = s => [...document.querySelectorAll('.ra-labs ' + s)].map(e => e.getBoundingClientRect()), m = q('.ra-mark')[0]; return q('.ra-rule').filter(r => r.left < m.right && r.right > m.left && r.top < m.bottom && r.bottom > m.top).length; })()")
        if cut: bad.append(f"{tag}: 'Rejected' stands across the line the names hang on")
        at = {t[4]: (t[1] + t[3]) / 2 for t in names}
        if not at.get("Rejected", 1e9) < at.get("The boundary", 0): bad.append(f"{tag}: the rejected proposal does not end above the boundary")
        if not at.get("Settled", 0) > at.get("Authentication layer", 1e9): bad.append(f"{tag}: the settled proposal does not end below layer 08")
        notes.append(f"Security Architecture@{w}: the room")
        await ctx.close()
    assert not bad, "room_says:\n  " + "\n  ".join(bad[:24])
    ran = lambda page: any(x.startswith(page) and x.endswith("the room") for x in notes)
    print("room_says: " + ("the ten sessions, the documents and the two towers stand on the page's own boxes, drawn once, with their words on screen" if ran("Proof") else "Proof's first screen says its claim over the ten sessions") + "; "
          + ("the eight layers are named beside their floors around the boundary" if ran("Security") else "Security Architecture's words and still are on its first screen") + " (" + "; ".join(notes) + ")")



ACTIVE_EL = """() => { const a = document.activeElement, s = getComputedStyle(a), r = a.getBoundingClientRect(); return { cls: String(a.className), name: a.getAttribute('aria-label') || a.textContent.replace(/\\s+/g, ' ').trim(), tag: a.tagName,
  ring: s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 1, on: r.width > 8 && r.height > 8 && r.bottom > 0 && r.top < innerHeight, at: document.querySelector('[data-room-arch]').dataset.at, current: a.getAttribute('aria-current') }; }"""


@check
async def room_boundary(b):
    """Security Architecture's boundary can be reached and used from the keyboard (the row between
    layers 04 and 05 was a plain div with a click handler and a pointer cursor; Tab went from 04 straight to 05).
    Where the room runs, at 1440 x 900 and at 390 x 844, with the index on screen: Tab from layer 04's button lands on
    a button named 'The boundary' with a visible focus ring; Enter takes the camera to the boundary (the room's station
    5) and marks the button as the current place; Tab goes on to layer 05, Shift+Tab comes back to the boundary and
    again to layer 04. Where the room does not run (a software renderer) the ordinary explorer has no boundary action,
    and no dead button for it may be shown or focusable."""
    slow, done = max(1.0, MODE["throttle"]), []
    for w, h in ((1440, 900), (390, 844)):
        ctx, pg = await open_page(b, "platform.html", w, h, touch=w < 500)
        assert await until(pg, f"({ROOM_UP})('[data-room-arch]')", int(40000 * slow)), (w, "the room neither started nor let go")
        tag = f"platform.html@{w}x{h}"
        if not await pg.evaluate("document.querySelector('[data-room-arch]').matches('.is-live.is-on')"):
            assert MODE["gl"] == "swiftshader", (tag, "on a real GPU the room must start")
            dead = await pg.evaluate("Array.from(document.querySelectorAll('.ra-bound')).filter(e => getComputedStyle(e).display !== 'none').length")
            assert not dead, (tag, "the room is off and the boundary's button is still shown")
            done.append(f"{w}: the room is off on this renderer, no boundary button shown")
            await ctx.close(); continue
        await pg.evaluate("scrollTo({ top: 2600, behavior: 'instant' })")
        await pg.wait_for_timeout(int(1500 * slow))
        await pg.locator(".arch-layer").nth(3).focus()
        await pg.keyboard.press("Tab")
        a = await pg.evaluate(ACTIVE_EL)
        assert a["tag"] == "BUTTON" and "ra-bound" in a["cls"] and a["name"] == "The boundary", (tag, "Tab from layer 04 did not land on the boundary's button", a)
        assert a["ring"] and a["on"], (tag, "the boundary's button has no visible focus ring, or is not on screen", a)
        await pg.keyboard.press("Enter")
        assert await until(pg, "document.querySelector('[data-room-arch]').dataset.at === '5' && document.querySelector('.arch-bound').classList.contains('ra-at')", int(8000 * slow)), (tag, "Enter on the boundary did not take the camera there", await pg.evaluate(ACTIVE_EL))
        a = await pg.evaluate(ACTIVE_EL)
        assert "ra-bound" in a["cls"] and a["current"] == "true", (tag, "at the boundary its button is not marked as the current place, or lost focus", a)
        walk = []
        for key, want in (("Tab", "05"), ("Shift+Tab", "The boundary"), ("Shift+Tab", "04")):
            await pg.keyboard.press(key)
            await pg.wait_for_timeout(200)
            a = await pg.evaluate(ACTIVE_EL)
            walk.append(a["name"][:14])
            assert a["name"].startswith(want) and a["ring"], (tag, f"{key} should reach {want!r} with a focus ring", a)
        done.append(f"{w}: 04 -> The boundary (Enter: station 5) -> {' -> '.join(walk)}")
        await ctx.close()
    print("room_boundary: " + "; ".join(done))


ROOM_FRAMES = {  # page: (the room, how many frames it has drawn, its Pause control)
    "platform.html": ("[data-room-arch]", "window.__ra && __ra.stat().frames", ".ra-motion"),
    "lifecycles.html": ("[data-room]", "window.__lr && __lr.frames", ".lr-motion"),
    "evidence.html": ('[data-room="proof"]', "window.__rp && __rp.frames", ".rp-motion"),
    "trust.html": ("[data-room-trust]", "window.__rt && __rt.frames", ".rt-motion"),
    "research.html": (".rr", "window.__rr && __rr.frames", ".rr-motion"),
    "company.html": ('[data-room="company"]', "window.__rc && __rc.frames", ".rc-motion"),
}


@check
async def room_pause(b):
    """Pause motion stops the picture: the pointer does not move the camera (with the control
    paused and the frames stopped, moving the mouse without scrolling drew about 53 more frames in 0.8 s on Security
    Architecture, Proof, Trust and Research; the camera followed the pointer with the clock stopped). On the six room
    pages at 1440 x 900 with a mouse, where the room runs: after Pause motion the frame count holds for 0.6 s; the
    mouse then crosses the stage and the count still holds; a scroll of 300 px draws again (the reader's own scroll is
    not motion the control stops), and at rest the count holds once more. With reduced motion asked for, the mouse
    crossing the stage draws nothing either.
    And a room with nothing to draw sleeps (paused, or calm under reduced motion, every room's loop
    still asked for an animation frame sixty times a second; the review counted 180 callbacks in three seconds from
    Lifecycles' room in a reduced-motion test): at rest, paused or calm, the room's script asks for no animation frame.
    It does not look now and then either (until 18 Dec 2026 it looked four times a second, 16 requests in the two
    seconds counted here): whatever changes the picture wakes it. The count allows 3, one stray wake (a late texture
    on a slow machine costs the request that wakes the loop, the frame that draws, and the one that finds nothing
    more to do); the scroll step above holds that a scroll still wakes it at once."""
    slow, done, skipped, most = max(1.0, MODE["throttle"]), [], [], 0
    async def rested(pg, frames, tag):
        # The camera eases toward the new station a frame at a time. On a slow renderer even one of those
        # frames can take the whole quiet interval. Require three frame callbacks as well as 600 ms at rest.
        quiet = """ms => new Promise(resolve => {
          const read = () => (""" + frames + """);
          let last = read(), since = performance.now(), ticks = 0, raf;
          const timer = setTimeout(() => { cancelAnimationFrame(raf); resolve(false); }, ms);
          const sample = () => {
            const count = read(), now = performance.now();
            if (count !== last) { last = count; since = now; ticks = 0; }
            else if (Number.isFinite(count) && ++ticks >= 3 && now - since >= 600) {
              clearTimeout(timer); resolve(true); return;
            }
            raf = requestAnimationFrame(sample);
          };
          raf = requestAnimationFrame(sample);
        })"""
        assert await pg.evaluate(quiet, patience(15000)), (tag, "after the scroll the picture did not come to rest for 600 ms and three animation frames")

    async def cross(pg, path):
        # on Proof the chart is an instrument across the stage: pointing at a session chooses it, and the room shows the
        # choice (that is the reader's doing, not motion): the mouse keeps to the wall left of the sessions and above them
        pts = ((157, 374), (240, 640), (200, 560), (150, 240), (520, 200), (900, 160)) if path == "evidence.html" else ((157, 374), (520, 300), (900, 520), (1210, 410), (640, 610))
        for x, y in pts:
            await pg.mouse.move(x, y, steps=4)
            await pg.wait_for_timeout(120)
    for path, (room, frames, ctl) in ROOM_FRAMES.items():
        for reduced in (False, True):
            ctx, pg = await open_page(b, path, 1440, 900, reduced=reduced, init=ROOM_RAF_BY)
            tag = f"{path}{' (reduced motion)' if reduced else ''}"
            assert await until(pg, f"({ROOM_UP})({json.dumps(room)})", int(40000 * slow)), (tag, "the room neither started nor let go")
            if not await pg.evaluate(f"document.querySelector({json.dumps(room)}).matches('.is-live.is-on')"):
                skipped.append(tag); await ctx.close(); continue
            await pg.wait_for_timeout(int(1500 * slow))
            # a room that has made itself a still (a renderer too slow to animate it: Trust's low-power picture, Lifecycles'
            # calm room) hides the control, as reduced motion does: there is nothing to pause, and the pointer must not draw
            can_pause = not reduced and await pg.locator(ctl).first.is_visible()
            if can_pause:
                await pg.locator(ctl).first.click()
                assert await pg.locator(ctl).first.get_attribute("aria-pressed") == "true", (tag, "Pause motion did not take")
            elif not reduced:
                assert MODE["gl"] == "swiftshader", (tag, "on a real GPU the room must offer Pause motion")
                tag += " (a still on this renderer: no Pause control)"
            await pg.mouse.move(240, 880)                           # off the control, still over the stage
            await pg.wait_for_timeout(int(2200 * slow))                 # a camera that was easing has arrived
            await wait_frames(pg, f"{tag} before counting frames at rest")
            f0 = await pg.evaluate(frames)
            assert isinstance(f0, int), (tag, "the room lost its frame counter before the pause check")
            await pg.wait_for_timeout(600)
            f1 = await pg.evaluate(frames)
            assert f1 == f0, (tag, "frames are still drawn at rest", f0, f1)
            await pg.evaluate("window.__rafBy = {}")
            await pg.wait_for_timeout(2000)
            asked = sum((await pg.evaluate("window.__rafBy")).values())
            most = max(most, asked)
            assert asked <= 3, (tag, f"with nothing to draw the room's script asked for {asked} animation frames in two seconds (it should sleep until something changes; 3 allows one stray wake)")
            await cross(pg, path)
            await pg.wait_for_timeout(800)
            f2 = await pg.evaluate(frames)
            assert f2 == f1, (tag, f"the pointer moved the picture: {f2 - f1} frames drawn while the mouse crossed the stage", f1, f2)
            if can_pause:
                await pg.mouse.wheel(0, 300)
                assert await until(pg, f"({frames}) > {f2}", int(6000 * slow)), (tag, "a scroll while paused did not draw: the reader's scroll must still move the camera")
                await rested(pg, frames, tag)
            done.append(tag)
            await ctx.close()
    assert done, ("room_pause: no room started on this renderer, nothing was tested", skipped)
    assert MODE["gl"] == "swiftshader" or not skipped, ("room_pause: on a real GPU every room must start", skipped)
    print(f"room_pause: {len(done)} rooms and modes: paused (or under reduced motion) the frame count holds while the mouse crosses the stage; a scroll draws and comes to rest; at rest the room's script asked for {most} animation frames in two seconds at most"
          + (f"; not started on this renderer: {', '.join(skipped)}" if skipped else ""))


ROOM_MARKS = "(s) => { const h = document.querySelector(s); return h ? ['is-live', 'is-on', 'is-off'].filter(k => h.classList.contains(k)).join(' ') : null; }"
MODEL_ROOMS = dict(list((p, v[0]) for p, v in ROOMS.items()) + [("access.html", '[data-room="access"]'), ("404.html", '[data-room="notfound"]')])


@check
async def room_models(b):
    """A room does not go live around a hole (with the rooms' model files withheld, Security
    Architecture, Lifecycles and Proof still ended .is-live.is-on, Security Architecture with its poster hidden; and a
    room's deadline could be undone by a late start). On the eight pages with a room, at 1440 x 900:
    - every model file (*.bin) is refused: the room must end .is-off, and must never have shown a frame (.is-on);
    - every model file never answers: the room must show no frame while it waits, and must let go (.is-off) when its
      deadline runs out (nine seconds to be live and as long again to have drawn; twelve and twelve on Trust), not
      within eight seconds of its start (when it asked for its library). Then they are let through: the room stays .is-off.
    Every state of the room is recorded from before the navigation (room_log), so a frame that showed for a moment is
    seen, and a page that is .is-off as written is not taken for a room that let go (with the
    guard 0.75 s late this check ended after 0.3 s, before a model was asked for, and passed). A case may be left
    out only where the renderer cannot draw the room (a software renderer on Security Architecture), asked of the renderer."""
    slow, done = max(1.0, MODE["throttle"]), []
    async def one(path, room, stall):
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        await ctx.add_init_script(room_log(room))
        pg = await ctx.new_page()
        started, asked, held = [], [], []
        async def begin(route, _request=None): started.append(time.time() * 1000); await route.continue_()
        async def hold(route, _request=None):
            asked.append(1)
            if stall: held.append(route)
            else: await route.abort()
        await pg.route("**/vendor/three/*.js*", begin)                  # the room starts when it asks for its library: its deadline counts from there
        await pg.route("**/*.bin", hold)
        tag = f"{path}: its model files {'never answer' if stall else 'are refused'}"
        await pg.goto(f"{BASE}/{path if path != '404.html' else 'no-such-page-for-the-check'}", wait_until="commit")
        # the room was armed, or was never written .is-off, and has let go: its mark as written says nothing (M4)
        assert await until(pg, ROOM_EXITED, int((40000 if stall else 22000) * slow), 200), (tag, "the room never let go", await pg.evaluate("window.__roomLog"))
        log = await pg.evaluate("window.__roomLog")
        if not asked:
            why_not = await pg.evaluate(ROOM_NO_GPU)
            assert why_not and path == "platform.html", (tag, "the room let go before it asked for a model, nothing was tested", log)
            done.append(f"{path.split('.')[0]} (not drawn by this renderer: {why_not.split('(')[0].strip()[:24]})"); await ctx.close(); return
        took = (log[-1][0] - started[0]) / 1000
        if stall: assert took >= 8.0, (tag, f"let go {took:.1f} s after it started: before its deadline", log)
        for route in held:                                              # they come after all: too late to bring the room back
            try: await route.continue_()
            except Exception: pass
        await pg.wait_for_timeout(int(3000 * slow))
        z = await pg.evaluate("window.__roomLog")
        assert not any("is-on" in x[1] for x in z), (tag, "the room showed a frame (.is-on) without its models", z)
        assert len(z) == len(log) and z[-1][1] == "is-off", (tag, "after letting go the room's marks changed again", z)
        done.append(f"{path.split('.')[0]} {'unanswered: let go after ' + format(took, '.0f') + ' s' if stall else 'refused'}"); await ctx.close()
    bad = []
    for stall in (False, True):
        # nothing is drawn without the models
        await side_by_side([lambda path=path, room=room: gathered(bad, f"{path}: its model files {'never answer' if stall else 'are refused'}", lambda: one(path, room, stall)) for path, room in MODEL_ROOMS.items()])
    assert not bad, f"{len(bad)} of {2 * len(MODEL_ROOMS)} cases:\n  " + "\n  ".join(bad)
    print(f"room_models: {len(done)} cases, no frame without the models, and .is-off for good, also when they come after all: " + "; ".join(done))


WEBGL_MADE = """(() => { window.__glMade = 0; const g = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind) { const c = g.apply(this, arguments); if (c && /^webgl/.test(String(kind)) && !this.__counted) { this.__counted = true; window.__glMade++; } return c; }; })();"""


@check
async def room_probe(b):
    """Security Architecture asks whether this machine can draw its room without holding the page's main thread
    (the question was a WebGL context made on the main thread straight after the first frame, the
    page's largest task there, 273 to 628 ms at a phone's speed; phone Lighthouse fell from 100 to 84-94). It is asked
    in a worker now. At 1440 x 900 and 412 x 823: where the room runs, exactly one WebGL context is made on the main
    thread (the room's own; there were two); where a software renderer keeps the still, none is (there was one), and
    the room is .is-off. If the worker's script cannot be had the question is asked on the main thread as before, and
    the page ends in the same state."""
    slow, done = max(1.0, MODE["throttle"]), []
    for w, h in ((1440, 900), (412, 823)):
        for worker in (True, False):
            ctx = await b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
            await ctx.add_init_script(WEBGL_MADE)
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            if not worker: await pg.route("**/js/room-probe.js*", lambda route, _r=None: route.abort())
            await pg.goto(f"{BASE}/platform.html", wait_until="load")
            tag = f"platform.html@{w}x{h}{'' if worker else ', the worker script refused'}"
            assert await until(pg, f"({ROOM_UP})('[data-room-arch]')", int(40000 * slow)), (tag, "the room neither started nor let go")
            await pg.wait_for_timeout(600)
            live = await pg.evaluate("document.querySelector('[data-room-arch]').matches('.is-live.is-on')")
            made = await pg.evaluate("window.__glMade")
            if MODE["gl"] == "gpu": assert live, (tag, "on a real GPU the room must start")
            want = (1 if live else 0) + (0 if worker else 1)
            assert made == want, (tag, f"{made} WebGL context(s) made on the main thread, {want} expected (the room {'runs' if live else 'is off'})")
            assert not errs, (tag, errs[:3])
            done.append(f"{w}{'' if worker else ' no worker'}: {'live' if live else 'off'}, {made} on the main thread")
            await ctx.close()
    print("room_probe: " + "; ".join(done))


@check
async def room_fit(b):
    """Fit the first screen, the whole story and all controls between the bar and the foot at each station.
    18 Dec 2026: every window is run, and in each window the first screen and every one of the five stations; what
    does not fit anywhere is reported together (the check used to end at its first failure: on CI it stopped at
    390 px wide and a second fault, at 320 px, showed only on the next run). A window whose room does not answer is
    left after two stations that failed, so a dead room cannot use up the check's time. The two phone windows are run
    a second time with every letter 0.4 px wider, as wide as CI's renderer sets small text (wide_letters has the
    reason): both of that day's faults were text that the runner set wider than any laptop had."""
    windows = ((1440, 900), (1366, 768), (1280, 720), (1366, 650), (1024, 768), (390, 664), (320, 568))
    async def case(tag, pg):
        bad = hero_issues(tag, await hero_ready(pg))
        await pg.locator(".nw-motion").click()
        for k in range(1, 6):
            if sum(1 for x in bad if " station " in x) >= 2: bad.append(f"{tag}: stations {k} to 5 were not tried"); break
            await gathered(bad, f"{tag} station {k}", lambda: station(tag, pg, k))
        else: await gathered(bad, f"{tag} closing view", lambda: closing(tag, pg))
        assert not bad, "\n    ".join(bad)
        print(f"room_fit: {tag} hero, five steps, the closing view and controls clear")
    async def station(tag, pg, k):
        await room_step(pg, k)
        await pg.evaluate("""() => Promise.all(document.querySelector('.nw-rail').getAnimations({subtree:true})
            .map(a => a.finished)).then(() => true)""")
        overlap = await pg.evaluate("""k => {
          const q = s => document.querySelector(s), li = q('.nw-beats').children[k-1];
          const controls = [...document.querySelectorAll('.nw-rail button,.nw-motion,.nw-sch')];
          const rect = e => e.getBoundingClientRect();
          const hit = (a,b) => a.right > b.left+1 && b.right > a.left+1 && a.bottom > b.top+1 && b.bottom > a.top+1;
          const words = [...li.querySelectorAll('h3,.nw-p')].map(rect);
          const bad = controls.filter(e => { const r = rect(e);
            return !r.width || !r.height || r.left < 0 || r.right > innerWidth || r.top < rect(q('.nav')).bottom ||
              r.bottom > innerHeight || words.some(b => hit(r,b));
          }).map(e => e.textContent);
          return bad;
        }""", k)
        assert not overlap, ("a control is off the stage, under the bar or over the words", overlap)
    async def closing(tag, pg):
        # 21 Dec 2026: the whole building from above. Its words, the way to Security Architecture and the eight layers in
        # their two groups (on a phone under 640 px high, the two groups' names) stand clear of one another, of the controls and of the bar
        await room_scroll(pg, 6)
        assert await until(pg, "+getComputedStyle(document.querySelector('.nw-last')).opacity >= .99 && [...document.querySelectorAll('.nw-lay ol')].every(e => +getComputedStyle(e).opacity >= .99)", 4000), "the closing view's words did not come"
        r = await pg.evaluate("""() => { const q = s => [...document.querySelectorAll(s)], rect = e => { const n = document.createRange(); n.selectNodeContents(e); const r = n.getBoundingClientRect(); return { t: e.textContent.trim().slice(0, 24), l: r.left, r: r.right, top: r.top, b: r.bottom }; };
          const lay = q('.nw-lay li').filter(e => e.getClientRects().length).map(rect), say = q('.nw-intro, .nw-last .nw-p, .nw-last .nw-more a').map(rect), ctl = q('.nw-rail button span, .nw-motion, .nw-sch').map(rect), nav = document.querySelector('.nav').getBoundingClientRect().bottom;
          const hit = (a, b) => a.r > b.l + 1 && b.r > a.l + 1 && a.b > b.top + 1 && b.b > a.top + 1, bad = [], all = [...lay, ...say, ...ctl];
          all.forEach((a, i) => { if (a.l < 0 || a.r > innerWidth || a.top < nav || a.b > innerHeight) bad.push(a.t + ' leaves the stage'); all.slice(i + 1).forEach(b => { if (hit(a, b)) bad.push(a.t + ' meets ' + b.t); }); });
          return { n: lay.length, link: document.querySelector('.nw-last a').getAttribute('href'), bad }; }""")
        assert r["n"] == (2 if await pg.evaluate("innerWidth <= 760 && innerHeight <= 640") else 10) and r["link"] == "platform.html" and not r["bad"], r
    await room_each(b, case, windows, wide=((390, 664), (320, 568)))


@check
async def home_no_hscroll(b):
    """Home never scrolls sideways (15 Dec 2026): at 320 x 568, 390 x 844, 768 x 1024, 1024 x 768 and 1440 x 900, with
    the page's scripts run, at the top, at rest on each of the night room's five steps (or, where it is flat, in
    its middle), and then every 0.8 of a screen down to the page's end (the chapters under the drawing are laid out
    only near the screen): the document's and the body's scrollWidth are no wider than the window, and a sideways
    scroll of 60 px moves nothing. And nothing is cut off instead: the numbered chapters clip their overflow, so a block
    too wide for the window would make no scroll and lose its end; no word or control on screen has a box that leaves
    the window's width (WIDE's `cut`). A failure names what reaches past the edge."""
    bad, n = [], 0
    for w, h, touch in ((320, 568, True), (390, 844, True), (768, 1024, True), (1024, 768, False), (1440, 900, False)):
        ctx, pg = await open_page(b, "index.html", w, h, touch=touch)
        tag = f"index.html@{w}x{h}"
        async def read(where):
            nonlocal n
            r = await pg.evaluate(WIDE); n += 1
            if r["sw"] > r["vw"] or r["bw"] > r["vw"] or r["x"]: bad.append(f"{tag} {where} (y={r['y']}): scrollWidth {r['sw']} (body {r['bw']}) of {r['vw']}, a sideways scroll moved {r['x']} px; past the edge: {r['over']}")
            elif r["cut"]: bad.append(f"{tag} {where} (y={r['y']}): cut off at the window's edge (left to right px, of {r['vw']}): {r['cut']}")
            return r
        await read("at the top")
        async def steps():   # 18 Dec 2026: a room that fails here is a line of this window; the page below it and the next windows are still read
            if await room_ready(pg, tag):
                await pg.locator(".nw-motion").click()
                for k in range(1, 6):
                    await room_step(pg, k)
                    await read(f"on step {k} of the room")
                await room_scroll(pg, 6); await read("in the room's closing view")
            else:
                await read("in the unpinned security section")
        await gathered(bad, f"{tag} in the room", steps)
        y = (await pg.evaluate("scrollY")) + round(h * .8)
        for _ in range(120):
            await pg.evaluate(f"window.scrollTo({{top: {y}, behavior: 'instant'}})"); await pg.wait_for_timeout(250)
            r = await read("down the page")
            if r["y"] >= r["max"] - 1: break
            y = r["y"] + round(h * .8)
        await ctx.close()
    assert not bad, f"home_no_hscroll: {len(bad)} of {n} places:\n  " + "\n  ".join(bad[:12])
    print(f"home_no_hscroll: Home never scrolls sideways and cuts no word or control off at 320, 390, 768, 1024 and 1440 ({n} places: the top, the room's steps, every 0.8 screen to the end)")


# ---------------------------------------------------------------- letters on whole pixels (CI's renderer)
# GitHub's Linux runner sets every letter on a whole pixel: a glyph's advance is rounded, so small text can be up to
# 6 % wider than where letters are placed at fractions of a pixel (Windows, macOS, every phone). On 18 Dec 2026 that
# found two faults on Home that no run on a laptop had shown (at 390 px a layer name wider than its column; at 320 px
# a fifth line of the lede pushing the film under the foot). Three helpers let any machine read a page with the
# runner's widths.
# WHOLE_PX: does this renderer set letters on whole pixels? The advance of "n" in the page's mono face at 11, 13 and
# 14 px: 6.6, 7.8 and 8.4 px where letters are placed at fractions of a pixel, 7, 8 and 8 where they are not. The mono
# face decides (every letter of it has the one advance, so there is nothing to average); the text face's advances are
# answered beside them for the log.
WHOLE_PX = r"""() => { const s = document.createElement('span'), st = s.style, N = 40; s.textContent = 'n'.repeat(N);
  for (const [k, v] of [['position', 'absolute'], ['left', '0'], ['top', '0'], ['visibility', 'hidden'], ['white-space', 'nowrap'], ['font-kerning', 'none'], ['font-weight', '400'], ['font-style', 'normal'], ['text-transform', 'none']]) st.setProperty(k, v);
  st.setProperty('letter-spacing', '0px', 'important'); document.body.appendChild(s);
  const read = fam => [11, 13, 14].map(px => { st.setProperty('font-family', fam); st.setProperty('font-size', px + 'px'); return +(s.getBoundingClientRect().width / N).toFixed(2); });
  const mono = read(getComputedStyle(document.documentElement).getPropertyValue('--mono') || 'monospace'), text = read(getComputedStyle(document.body).fontFamily);
  s.remove(); return { mono, text, whole: mono.every(v => Math.abs(v - Math.round(v)) < 0.02) }; }"""
# LETTERS(px): every letter of the page px wider (or closer, px < 0) than the page sets it; 0 puts the page back.
# Through each element's own style object (the site's policy refuses an added <style>; an element's style set through
# CSSOM is not markup): every element that has text of its own gets its computed letter-spacing plus px. Then a resize
# event, for scripts that measure text, and two frames. Answers with the number of texts it set.
# Why LETTER_PX = 0.4: it is what the runner added to the day's first fault (11 px Plex Mono, 6.6 px a letter here and
# 7 there: a 25-letter layer name 6 to 8 px wider than its column), and it is enough to give Home's lede its fifth
# line at 320 px wide, the second. Each letter's own advance rounded to the nearest pixel, which is the arithmetic of
# whole pixels, was tried instead: it gives the first fault to the pixel (175 px in a 168 px column, CI read 174) and
# misses the second (the runner sets that 14 px sans wider than rounding does), so it would have let it through.
# 0.4 px is 6 % of an 11 px mono letter, 5 % of a 16 px sans one and 2 % of a headline's: at each size about what
# whole pixels can cost, and never more than half a pixel a letter.
LETTER_PX = 0.4
LETTERS = r"""async (px) => { const O = window.__ls0 = window.__ls0 || new Map(); let n = 0;
  for (const [e, [v, pr]] of O) { if (v) e.style.setProperty('letter-spacing', v, pr); else e.style.removeProperty('letter-spacing'); }
  O.clear();
  if (px) { const todo = [];
    for (const e of document.querySelectorAll('body *')) { if (e.closest('svg, script, style, noscript, canvas')) continue;
      if (![...e.childNodes].some(k => k.nodeType === 3 && k.textContent.trim())) continue;
      const c = getComputedStyle(e); if (c.display !== 'none') todo.push([e, parseFloat(c.letterSpacing) || 0]); }
    for (const [e, ls] of todo) { O.set(e, [e.style.getPropertyValue('letter-spacing'), e.style.getPropertyPriority('letter-spacing')]); e.style.setProperty('letter-spacing', (ls + px).toFixed(3) + 'px', 'important'); n++; } }
  dispatchEvent(new Event('resize'));
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return { n }; }"""
# FIRST_SCREEN(mark): what on the first screen does not fit. Read: every element of which a part can be seen there
# (laid out, not transparent, and not clipped away by a box or a wipe above it: the part inside every clipping
# ancestor counts) and that is not in a sideways scroller. 'before' remembers the reading; 'after' answers with what
# has become worse: `page` a document wider than the window, `out` words or a control whose box leaves the window,
# `wide` a box whose content has become wider than it (words that spill into what stands beside them, or are cut by a
# clip), `cut` a clipping box whose content has become taller than it, `hit` a control whose box now lies over words
# that are not its own (over their lines of text, not over the padding of their box). Only what the wider letters
# brought: a box that is overfull as the page is (a picture that bleeds, a headline set wider than its
# column) reads the same in both states and is left to the checks of the page as it is.
FIRST_SCREEN = r"""(mark) => { const de = document.documentElement, vw = de.clientWidth, vh = innerHeight;
  const cls = e => String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className || '').trim().split(/\s+/)[0];
  const name = e => e.tagName.toLowerCase() + (cls(e) ? '.' + cls(e) : '') + ' "' + (e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 28) + '"';
  const css = new Map(), cs = e => { let c = css.get(e); if (!c) css.set(e, c = getComputedStyle(e)); return c; };
  const box = new Map(), bx = e => { let r = box.get(e); if (!r) box.set(e, r = e.getBoundingClientRect()); return r; };
  // the part of e's box that can be seen: inside the window's first screen and inside every ancestor that clips (null: none of it)
  const part = e => { let r = bx(e), v = { l: r.left, t: Math.max(r.top, 0), r: r.right, b: Math.min(r.bottom, vh) };
    for (let q = e; q && q.nodeType === 1; q = q.parentElement) { const c = cs(q);
      if (c.display === 'none' || c.visibility === 'hidden' || +c.opacity < .05) return null;
      if (q === e) continue;
      const k = bx(q), m = /^inset\(([^)]*)\)/.exec(c.clipPath);
      if (m) { const p = m[1].split(/\s+round\s+/)[0].trim().split(/\s+/).map((x, i) => x.endsWith('%') ? parseFloat(x) / 100 * (i % 2 ? k.width : k.height) : parseFloat(x) || 0);
        const [t, rr = t, bb = t, ll = rr] = p; v = { l: Math.max(v.l, k.left + ll), t: Math.max(v.t, k.top + t), r: Math.min(v.r, k.right - rr), b: Math.min(v.b, k.bottom - bb) }; }
      if (/(hidden|clip|auto|scroll)/.test(c.overflowX)) { v.l = Math.max(v.l, k.left); v.r = Math.min(v.r, k.right); }
      if (/(hidden|clip|auto|scroll)/.test(c.overflowY)) { v.t = Math.max(v.t, k.top); v.b = Math.min(v.b, k.bottom); }
      if (v.r - v.l <= 1 || v.b - v.t <= 1) return null; }
    return v.r - v.l > 1 && v.b - v.t > 1 ? v : null; };
  const loose = e => { for (let q = e; q && q !== document.body; q = q.parentElement) if (/(auto|scroll)/.test(cs(q).overflowX)) return true; return false; };
  const own = e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const now = { out: new Set(), wide: new Map(), cut: new Map(), hit: new Map(), n: 0 }, ctl = [], txt = [];
  for (const e of document.querySelectorAll('body *')) {
    if (e.closest('svg, canvas, script, style, noscript')) continue;
    const r = bx(e); if (r.width <= 1 || r.height <= 1 || r.bottom <= 0 || r.top >= vh) continue;
    const v = part(e); if (!v) continue;
    const c = cs(e), words = own(e), control = e.matches('a, button, input, select, textarea, summary');
    if (words) { now.n++;
      // the words themselves: the lines of e's own text, inside the part of e that can be seen
      const g = document.createRange(), lines = [];
      for (const n of e.childNodes) if (n.nodeType === 3 && n.textContent.trim()) { g.selectNodeContents(n); for (const q of g.getClientRects()) { const k = { l: Math.max(q.left, v.l), t: Math.max(q.top, v.t), r: Math.min(q.right, v.r), b: Math.min(q.bottom, v.b) }; if (k.r - k.l > 1 && k.b - k.t > 1) lines.push(k); } }
      if (lines.length) txt.push([e, lines]); }
    if (control) ctl.push([e, v]);
    if (loose(e)) continue;
    if ((words || control) && (r.right > vw + 1 || r.left < -1)) now.out.add(e);
    if (!(e.textContent || '').trim()) continue;
    if (e.clientWidth > 2 && e.scrollWidth > e.clientWidth + 1 && c.textOverflow !== 'ellipsis') now.wide.set(e, e.scrollWidth - e.clientWidth);
    if (e.clientHeight > 2 && e.scrollHeight > e.clientHeight + 1 && /(hidden|clip)/.test(c.overflowY) && c.webkitLineClamp === 'none') now.cut.set(e, e.scrollHeight - e.clientHeight);
  }
  for (const [a, ra] of ctl) for (const [t, lines] of txt) { if (a === t || a.contains(t) || t.contains(a)) continue;
    let over = 0; for (const rt of lines) { const x = Math.min(ra.r, rt.r) - Math.max(ra.l, rt.l), y = Math.min(ra.b, rt.b) - Math.max(ra.t, rt.t); if (x > 1 && y > 1) over = Math.max(over, Math.min(x, y)); }
    if (over) { if (!now.hit.has(a)) now.hit.set(a, new Map()); now.hit.get(a).set(t, Math.round(over)); } }
  const page = Math.max(de.scrollWidth, document.body.scrollWidth) - vw;
  if (mark === 'before') { window.__fs0 = Object.assign(now, { page }); return { n: now.n }; }
  const was = window.__fs0, bad = [];
  if (page > Math.max(0, was.page)) bad.push('page: the document is ' + page + ' px wider than the window');
  for (const e of now.out) if (!was.out.has(e)) { const r = bx(e); bad.push('out: ' + name(e) + ' reaches from ' + Math.round(r.left) + ' to ' + Math.round(r.right) + ' of ' + vw); }
  for (const [e, v] of now.wide) if (!was.wide.has(e)) bad.push('wide: ' + name(e) + ' holds content ' + v + ' px wider than its ' + e.clientWidth + ' px');
  for (const [e, v] of now.cut) if (!was.cut.has(e)) bad.push('cut: ' + name(e) + ' clips content ' + v + ' px taller than its ' + e.clientHeight + ' px');
  for (const [a, m] of now.hit) for (const [t, v] of m) if (v > ((was.hit.get(a) || new Map()).get(t) || 0) + 1) bad.push('hit: ' + name(a) + ' lies ' + v + ' px over ' + name(t));
  return { n: now.n, bad }; }"""
# Only a full room reports both outcomes. The blog's optional dust over a still has no fallback signal.
ROOM_ANY = "(() => { const h = document.querySelector('[data-world], [data-room], [data-room-arch], [data-room-trust], .rr[data-rr]'); return !h || h.classList.contains('is-on') || h.classList.contains('is-off'); })()"


async def letters(pg, px):
    """every letter of the page px wider than the page sets it (LETTERS; 0 puts it back), and three frames for the page
    to lay itself out again; answers with the number of texts set"""
    r = await pg.evaluate(LETTERS, px)
    await wait_frames(pg, f"{pg.url} after changing letter spacing by {px} px")
    return r["n"]


@check
async def wide_letters(b):
    """18 Dec 2026 (CI): a phone's first screen with its letters as wide as CI's renderer sets them. The runner sets
    every letter on a whole pixel, which makes small text up to 6 % wider than on Windows, macOS or a phone, and what
    that breaks showed only there. On every main page at 390 x 844 and 320 x 568 (touch, device ratio 1, as the phone
    checks of this file run) the first screen is read twice, with narrow letters and with wide ones, 0.4 px a letter
    apart (LETTER_PX, and why that much). Where the renderer places letters at fractions of a pixel, narrow is the page
    as it is and wide is every letter 0.4 px wider; where it sets them on whole pixels itself (WHOLE_PX: CI), wide is
    the page as it is and narrow is every letter 0.4 px closer. With the wide letters nothing may be worse than with
    the narrow ones (FIRST_SCREEN): the document no wider than the window; no word or control leaving the window; no
    box whose content has become wider than it (a word spilling out of its column, or cut by a clip); no clipping box
    whose content has become taller than it (a line more than it was made for); no control lying over words that are
    not its own. On Home the wide first screen is also whole by hero_issues (the film and the figures above the
    foot). Never vacuous: each first screen shows texts, each page's texts were set, and the counts are printed.
    room_fit reads Home's five stations the same way. On the site as it was before that day's two fixes this check and
    room_fit, on a laptop, report both: the layer names 6 and 8 px wider than their columns at 390, and the first
    screen under its foot at 320."""
    bad, read, set_, mode, adv = [], 0, 0, None, None
    lim = lambda ms: int(ms * max(1.0, MODE["throttle"]))
    for w, h in ((390, 844), (320, 568)):
        for path in MAIN_PAGES:
            tag, t0 = f"{path}@{w}x{h}", time.monotonic()
            async def one():
                nonlocal mode, read, set_, adv
                ctx, pg = await open_page(b, path, w, h, touch=True)
                try:
                    await pg.evaluate("document.fonts.ready.then(() => 1)")
                    assert await until(pg, ROOM_ANY, patience(30000)), (tag, "room neither drew nor stood down before measuring letters")
                    assert await until(pg, "document.getAnimations().every(a => a.playState !== 'running' || !(a.effect && a.effect.getComputedTiming().endTime < 1e7) || (a.effect.target && a.effect.target.getBoundingClientRect().top >= innerHeight))", patience(10000)), (tag, "first-screen animations did not settle before measuring letters")
                    px = await pg.evaluate(WHOLE_PX); whole = px["whole"]
                    if adv is None: adv = f"an 'n' at 11, 13 and 14 px is {' / '.join(f'{v:g}' for v in px['mono'])} px wide in the mono face and {' / '.join(f'{v:g}' for v in px['text'])} in the text face"
                    if mode is None: mode = f"whole pixels (the page as it is, read against letters {LETTER_PX} px closer)" if whole else f"fractions of a pixel (letters {LETTER_PX} px wider, read against the page as it is)"
                    k = await letters(pg, -LETTER_PX) if whole else 0
                    n0 = await pg.evaluate(FIRST_SCREEN, "before")
                    k = max(k, await letters(pg, 0 if whole else LETTER_PX))
                    r = await pg.evaluate(FIRST_SCREEN, "after")
                    read += r["n"]; set_ += k
                    assert n0["n"] >= 5 and k >= n0["n"], ("too few texts on the first screen, or the page's letters were not set", n0, k)
                    found = [f"{tag} with wide letters: {x}" for x in r["bad"][:8]]
                    if path == "index.html": found += hero_issues(f"{tag} with wide letters", await hero_ready(pg))
                    if found: await pg.screenshot(path=str(OUT / f"wide-letters-{fname(path[:-5])}-{w}.png"), animations="disabled")
                    assert not found, "\n  ".join(found)
                finally: await ctx.close()
            await gathered(bad, tag, one)
            note(f"{tag} {time.monotonic() - t0:.0f} s")
    assert not bad, f"wide_letters: {len(bad)} of {2 * len(MAIN_PAGES)} first screens (this renderer sets letters on {mode}; {adv}):\n  " + "\n  ".join(bad)
    print(f"wide_letters: on {len(MAIN_PAGES)} main pages at 390 and 320 wide nothing on the first screen leaves the window, outgrows or is cut by its box, or meets a control when every letter is {LETTER_PX} px wider "
          f"({read} texts read on the first screens, {set_} texts set on the pages; this renderer sets letters on {mode}; {adv})")


@check
async def room_deadline(b):
    """Trust and Research keep their still when their room is not drawn by the loader's deadline, and nothing of the room
    is left behind: no Pause control at any time before a first frame, no hook, observer or graphics context at the
    deadline, no page error, and no restart afterwards. Two causes, each made certain:
    - models: the last model answers only after the deadline (Research's other three arrive in time, so a part of the
      hall is there); the late answer reaches the module although the room has cancelled its request;
    - programs: the driver never reports a shader program as finished, so the deadline falls while three.js is asking
      (KHR_parallel_shader_compile; a lost context answers at once, as browsers do). A room that dropped its renderer
      under that question would throw on the page. A renderer without the extension (SwiftShader) is never asked."""
    bad, done = [], []
    watch = r"""(() => {
      const active = new Map(), log = window.__deadline = { pause: false, drew: false, returned: false, off: 0, received: 0 };
      for (const kind of ['MutationObserver', 'ResizeObserver', 'IntersectionObserver']) {
        const proto = window[kind].prototype, observe = proto.observe, disconnect = proto.disconnect;
        proto.observe = function(...args) {
          if (/\/room-(trust|research)\.js/.test(new Error().stack)) active.set(this, kind);
          return observe.apply(this, args);
        };
        proto.disconnect = function() { active.delete(this); return disconnect.call(this); };
      }
      // Let the responses reach the module even if the room tried to cancel the requests.
      const get = window.fetch;
      window.fetch = (url, options) => {
        if (!String(url).endsWith('.bin')) return get(url, options);
        return get(url, { ...options, signal: null }).then(r => {
          const read = r.arrayBuffer.bind(r);
          r.arrayBuffer = async () => { const data = await read(); if (r.ok) log.received++; return data; };
          return r;
        });
      };
      addEventListener('DOMContentLoaded', () => {
        const host = document.querySelector('[data-room-trust], .rr'), buttons = [...document.querySelectorAll('.rt-motion, .rr-motion')];
        const hook = host.matches('.rr') ? '__rr' : '__rt';
        let gl;
        const changed = new MutationObserver(records => {
          for (const m of records) {
            if (m.target === host) {
              const marks = (m.oldValue || '').split(' ');
              if (marks.includes('is-on') || host.classList.contains('is-on')) log.drew = true;
              if (log.off && (!host.classList.contains('is-off') || marks.includes('is-live') || host.classList.contains('is-live'))) log.returned = true;
            } else if (!m.target.hidden || m.oldValue === null) log.pause = true;
          }
          if (!log.off && host.classList.contains('is-off')) log.off = performance.now();
        });
        changed.observe(host, { attributes: true, attributeFilter: ['class'], attributeOldValue: true });
        for (const btn of buttons) changed.observe(btn, { attributes: true, attributeFilter: ['hidden'], attributeOldValue: true });
        log.ready = () => {
          if (!window[hook] || new Set(active.values()).size !== (hook === '__rr' ? 3 : 2) || !buttons.length) return false;   // Research's room follows the list's marks too; Trust's (22 Dec 2026) watches only its size and whether it is on screen
          gl = host.querySelector('canvas').getContext('webgl2');
          return gl && !gl.isContextLost();
        };
        log.read = () => ({
          off: host.matches('.is-off:not(.is-on):not(.is-live)') && !log.returned, drew: log.drew,
          pause: log.pause || buttons.some(b => !b.hidden || b.getClientRects().length),
          hook: !!window[hook], observers: [...active.values()], context: !gl.isContextLost()
        });
      });
    })()"""
    never_ready = """(() => { const P = WebGL2RenderingContext.prototype, get = P.getProgramParameter;
      P.getProgramParameter = function (p, k) { if (k !== 0x91B1 || this.isContextLost()) return get.call(this, p, k); window.__deadline.asked = true; return false; }; })()"""

    async def past_deadline(path, deadline, cause):
        ctx = await b.new_context(viewport={"width": 390, "height": 844})
        held, errors = [], []
        async def hold(route): held.append(route)
        try:
            await ctx.add_init_script(watch)
            if cause == "programs": await ctx.add_init_script(never_ready)
            pg = await ctx.new_page(); pg.on("pageerror", lambda e: errors.append(str(e)))
            if cause == "models": await pg.route("**/*.bin", hold)
            await pg.goto(f"{BASE}/{path}", wait_until="load")
            waiting = "__deadline.ready()" + (" && __deadline.asked" if cause == "programs" else "")
            assert await until(pg, f"({waiting}) || __deadline.off || __deadline.drew", patience(25000)), "room setup did not finish"
            if cause == "programs" and not await pg.evaluate("!!document.createElement('canvas').getContext('webgl2').getExtension('KHR_parallel_shader_compile')"):
                assert MODE["gl"] == "swiftshader", "a real GPU must report on its programs"
                done.append(f"{path}, programs: not asked about on this renderer"); return
            assert await pg.evaluate(waiting), "the room was not waiting, built, with a live renderer and all its observers"
            early = held[:-1]
            for route in early: await route.continue_()
            assert not early or await until(pg, f"__deadline.received === {len(early)}", patience(8000)), "the models let through in time did not arrive"
            off = await until(pg, "__deadline.off", patience(30000))
            assert off, "room never gave way to the still"
            start = await pg.evaluate("performance.getEntriesByType('resource').find(r => r.name.endsWith('/three.core.min.js')).startTime")
            assert off - start >= (deadline - 1) * 1000, ("room exited before its deadline", off - start)
            for phase in ("at the deadline", "afterwards"):
                if phase == "afterwards":
                    assert cause == "programs" or len(held) > len(early), "no model was held past the deadline"
                    for route in held[len(early):]: await route.continue_()
                    assert not held or await until(pg, f"__deadline.received === {len(held)}", patience(15000)), "late responses did not arrive"
                    await pg.wait_for_timeout(3000)
                    await wait_frames(pg, f"{path} after the deadline")
                state = await pg.evaluate("__deadline.read()")
                if not state["off"] or any(v for k, v in state.items() if k != "off"):
                    bad.append(f"{path}, {cause} late, {phase}: {state}, exit at {off:.0f} ms")
            assert not errors, f"page errors {errors[:3]}"
            done.append(f"{path}, {cause}{f' ({len(early)} of {len(held)} in time)' if held else ''}: exit after {(off - start) / 1000:.1f} s")
        finally:
            await ctx.close()

    # the four cases mostly wait, so they run side by side
    await asyncio.gather(*(gathered(bad, f"{path}, {cause} late", lambda a=(path, deadline, cause): past_deadline(*a))
                           for path, deadline in (("trust.html", 12), ("research.html", 18)) for cause in ("models", "programs")))
    assert not bad, "room_deadline:\n  " + "\n  ".join(bad)
    print("room_deadline: the still stays, no control shown, observers disconnected, context lost and no page error, at the deadline and after it: " + "; ".join(sorted(done)))


@check
async def room_compiling(b):
    """The other rooms, let go while three.js waits for its shader programs (room_deadline holds Trust and Research): the
    driver never reports a program as finished, so the room's own deadline falls under that question. The page keeps its
    still, the room leaves no hook, and nothing throws: a renderer dropped under the question used to throw on the page.
    A renderer without KHR_parallel_shader_compile (SwiftShader) is never asked, so this runs on a GPU only."""
    never_ready = """(() => { const P = WebGL2RenderingContext.prototype, get = P.getProgramParameter; window.__asked = 0;
      P.getProgramParameter = function (p, k) { if (k !== 0x91B1 || this.isContextLost()) return get.call(this, p, k); window.__asked++; return false; }; })()"""
    pages = (("company.html", "[data-room]", "__rc"), ("access.html", "[data-room]", "__rc"), ("no/such/page", "[data-room]", "__rc"),
             ("lifecycles.html", "[data-room]", "__lr"), ("platform.html", "[data-room-arch]", "__ra"), ("evidence.html", "[data-room]", "__rp"))
    bad, done = [], []

    async def one(path, room, hook):
        ctx = await b.new_context(viewport={"width": 390, "height": 844}); errors = []
        try:
            await ctx.add_init_script(never_ready)
            pg = await ctx.new_page(); pg.on("pageerror", lambda e: errors.append(str(e)))
            await pg.goto(f"{BASE}/{path}", wait_until="load")
            if not await pg.evaluate("(() => { const g = document.createElement('canvas').getContext('webgl2'); return !!(g && g.getExtension('KHR_parallel_shader_compile')); })()"):
                assert MODE["gl"] == "swiftshader", "a real GPU must report on its programs"
                done.append(f"{path}: not asked about on this renderer"); return
            assert await until(pg, "window.__asked > 0", patience(20000)), "three.js never asked about a program: nothing was tested"
            assert not await pg.evaluate(f"document.querySelector({json.dumps(room)}).classList.contains('is-on')"), "the room drew with unfinished programs"
            t0 = time.monotonic()
            assert await until(pg, f"document.querySelector({json.dumps(room)}).classList.contains('is-off')", patience(40000)), "the room never gave way to the still"
            await pg.wait_for_timeout(1500); await wait_frames(pg, f"{path} after the room let go")
            state = await pg.evaluate("([room, hook]) => ({ off: document.querySelector(room).matches('.is-off:not(.is-on):not(.is-live)'), hook: !!window[hook] })", [room, hook])
            assert state["off"] and not state["hook"], ("something of the room is left", state)
            assert not errors, f"page errors {errors[:3]}"
            done.append(f"{path} after {time.monotonic() - t0:.0f} s")
        finally: await ctx.close()

    # the cases mostly wait, so they run side by side
    await asyncio.gather(*(gathered(bad, path, lambda a=(path, room, hook): one(*a)) for path, room, hook in pages))
    assert not bad, "room_compiling:\n  " + "\n  ".join(bad)
    print("room_compiling: the still stays, no hook and no page error when the room is let go under three.js' question: " + "; ".join(sorted(done)))


# ---------------------------------------------------------------- runner
def parse_args(argv):
    base, only, listing, i = None, None, False, 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--only="): only = a.split("=", 1)[1]
        elif a == "--only" and i + 1 < len(argv): only = argv[i + 1]; i += 1
        elif a == "--list": listing = True
        elif re.match(r"https?://", a): base = a.rstrip("/")
        i += 1
    return base, ([n.strip() for n in only.split(",") if n.strip()] if only else None), listing


def parse_modes(argv):
    """the run modes (into MODE): --swiftshader | --gpu, --cpu-throttle N, --cores N, --check-timeout S, --notes;
    returns the --shards workflow path, if any"""
    shards = None
    for i, a in enumerate(argv):
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        val = lambda name: a.split("=", 1)[1] if a.startswith(name + "=") else nxt if a == name else None
        if a == "--gpu": MODE["gl"] = "gpu"
        elif a == "--swiftshader": MODE["gl"] = "swiftshader"
        elif a == "--notes": MODE["notes"] = True
        elif val("--cpu-throttle") is not None: MODE["throttle"] = max(1.0, float(val("--cpu-throttle")))
        elif val("--cores") is not None: MODE["cores"] = int(val("--cores"))
        elif val("--check-timeout") is not None: MODE["check_timeout"] = float(val("--check-timeout"))
        elif val("--shards") is not None: shards = val("--shards")
    return shards


def twice_named():
    """the names this file defines twice at its top level. The later definition replaces the earlier one for every check,
    also the checks written above it: a wait on the replaced script then runs to its time limit and the check goes on
    without it (RAF_BY and ROOM_SETTLED, December 2026)."""
    import ast
    seen, twice = set(), []
    for n in ast.parse(Path(__file__).read_text(encoding="utf-8")).body:
        names = [n.name] if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else \
                [t.id for t in n.targets if isinstance(t, ast.Name)] if isinstance(n, ast.Assign) else []
        for name in names:
            if name in seen: twice.append(name)
            seen.add(name)
    return twice


def check_shards(path):
    """every check sits in exactly one shard of the workflow's browser matrix ('- shard: NAME' followed by 'only: a,b,c'),
    and no top-level name of this file is defined twice (twice_named);
    prints the shards; exit status 1 if a check is in no shard or in two, a shard names an unknown check, or a name is
    defined twice"""
    shards, cur = {}, None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*-\s*shard:\s*([\w-]+)\s*$", line)
        if m: cur = m[1]; continue
        m = re.match(r"\s*only:\s*([\w,\s]+?)\s*$", line)
        if m and cur: shards[cur] = [n.strip() for n in m[1].split(",") if n.strip()]; cur = None
    names = [c.__name__ for c in CHECKS]
    seen = [(n, s) for s, lst in shards.items() for n in lst]
    problems = [f"'{n}' is in no shard" for n in names if not any(x == n for x, _ in seen)]
    problems += [f"'{n}' is listed {k} times: {[s for x, s in seen if x == n]}" for n in names for k in [sum(1 for x, _ in seen if x == n)] if k > 1]
    problems += [f"shard '{s}' names an unknown check '{n}'" for n, s in seen if n not in names]
    for s, lst in shards.items(): print(f"shard {s:14} {len(lst):2} checks: {', '.join(lst)}")
    if not shards: problems.append(f"no '- shard:' / 'only:' matrix entries found in {path}")
    problems += [f"'{n}' is defined twice in verify_v9.py: the later definition replaces the earlier one" for n in twice_named()]
    for p in problems: print("SHARDS:", p)
    print(f"shards: {len(names)} checks in {len(shards)} shards - {'OK' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


async def main():
    global BASE
    base, only, listing = parse_args(sys.argv[1:])
    shards = parse_modes(sys.argv[1:])
    if base: BASE = base
    names = [c.__name__ for c in CHECKS]
    if shards: return check_shards(shards)
    if listing:
        for c in CHECKS: print(f"{c.__name__:24} {(c.__doc__ or '').strip().splitlines()[0]}")
        return 0
    unknown = [n for n in (only or []) if n not in names]
    if unknown: print("unknown check(s):", unknown, "- known:", ", ".join(names)); return 2
    todo = [c for c in CHECKS if only is None or c.__name__ in only]
    if MODE["cores"]: MODE["cores"] = pin_cores(MODE["cores"]) or f"(pinning to {MODE['cores']} failed)"
    failed, t_run = [], time.monotonic()
    async with async_playwright() as p:
        raw = await p.chromium.launch(args=launch_args())
        print(f"verify_v9 against {BASE}: {len(todo)} check(s) · {mode_line()} · Chromium {raw.version}", flush=True)
        b = TrackedBrowser(raw)
        for c in todo:
            t0 = time.monotonic()
            try:
                await run_one(c, b)
                print(f"PASS {c.__name__} ({time.monotonic() - t0:.0f}s)", flush=True)
            except Exception as e:
                msg = str(e) if isinstance(e, (AssertionError, CheckTimeout)) and str(e) else "".join(traceback.format_exception_only(type(e), e)).strip()
                failed.append(c.__name__)
                print(f"FAIL {c.__name__} ({time.monotonic() - t0:.0f}s): {msg}", flush=True)
                if not isinstance(e, (AssertionError, CheckTimeout)): traceback.print_exc(limit=3)
            if not await close_leftovers():
                print(f"(a context of {c.__name__} would not close: restarting the browser)", flush=True)
                try: await asyncio.wait_for(raw.close(), 30)
                except Exception: pass
                OPEN.clear(); CDP_KEEP.clear()
                raw = await p.chromium.launch(args=launch_args()); b = TrackedBrowser(raw)
        try: await asyncio.wait_for(raw.close(), 30)
        except Exception: pass
    took = f"{time.monotonic() - t_run:.0f} s"
    if failed:
        print(f"V9 CHECKS FAILED: {len(failed)} of {len(todo)} in {took}: {', '.join(failed)}")
        return 1
    print(f"V9 CHECKS PASSED: {len(todo)} in {took}")
    return 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
