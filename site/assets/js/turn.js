/* OpenEXA: the page turn's opt-in is in force before the first frame (rooms run, integrate, 18 Dec 2026).
   The first deferred script of every page, in <head> after the stylesheets, with blocking="render": the browser runs it
   once the HTML is parsed and the sheets have loaded, and draws no frame before it has. Reading a computed style here
   makes the browser take the sheets in, site.css's @view-transition { navigation: auto } included. Without it, when a
   page's stylesheets arrived after its HTML had been parsed and the first frame came before the deferred scripts, Chromium
   (151) resolved the arriving page turn from the style it had before the sheets came, found no opt-in and skipped the
   turn (a turn from Proof: 3 to 8 of 50 skipped in a headless browser).
   Deferred, not a classic script: a classic one in <head> made the sheets load before <body> was parsed, so the first
   frame could come before the deferred scripts that must run before it (afterpaint.js's footer fold: Trust reloaded at
   its foot moved). The deferred scripts after this one run in the same task when they are ready. */
getComputedStyle(document.documentElement).getPropertyValue('view-transition-name');
/* Back turns the other way from its first frame: the type `back` is added here, at pagereveal, which comes after this
   script and before the first frame. site.js and afterpaint.js add it too, but they may run after the first frame (a
   slow main thread, a script still loading), and until they did the turn ran forward and then flipped. A browser
   without the Navigation API or view-transition types turns forward, as before. */
addEventListener('pagereveal', e => {
  const a = window.navigation && navigation.activation;
  if (e.viewTransition && a && a.navigationType === 'traverse' && a.from && a.entry && a.entry.index < a.from.index) { try { e.viewTransition.types.add('back'); } catch (err) { } }
});
/* A room's pinned stage is armed here, and let go here (Security Architecture, Lifecycles, Proof). On every other page
   this part finds no [data-room-guard] and does nothing.
   A page with a pinned room is written as the ordinary page: its room carries .is-off in the HTML, and the room's
   stylesheet pins the stage and hides the parts it will stage only where that mark is gone. The mark comes off here,
   before the first frame, and from then on this part stands by to put it back. It is in this file, and not in one of its
   own, because a file of its own had to block the first frame too: a request for it that never ended kept the page blank.
   It lets go when
     - the stage is not pinned, asked at once and then for as long as the room stands: when the window or the stage
       changes size, when the page scrolls, and when a script of the room reports. The room's stylesheet answers, by
       --pinned in the rule that pins the stage. So an older browser, a window too short, forced colours, a phone turned
       while the library is still loading and a stylesheet that never came are one case;
     - a script of the room, or the library behind it, fails to load, or throws while it starts or while it runs;
     - no script of the room has reported (OXA.room.hold) ten seconds after the first frame: a request that never ends
       (from the frame, not from here: on a slow phone the first layout alone can take seconds);
     - the room itself asks (OXA.room.off): its deadline, no WebGL, a lost context, a renderer too slow to draw it.
   Letting go is final and is one path. The mark goes back on; everything the room posed (opacity, transforms, clips,
   masks, inert: the selector given to hold) is released; 'room:off' on the room tells its own script to stop drawing;
   every listener and observer the room's scripts registered through here (on, onP, watch) ends; and the reader keeps
   their place, by where the page stood while the stage was still pinned (a turned phone has let go of the pinned height
   in CSS before any script hears of it). A reader whose screen the next section has taken stays in it; one inside the
   room lands on the part that stood there (the function given to hold, asked with the share of the room scrolled by). */
(function () {
  'use strict';
  const host = document.querySelector('[data-room-guard].is-off'), stage = host && host.firstElementChild;
  // a browser that does not know blocking="render" on a script may have painted the ordinary page, and its reader may be
  // some way into it: then it stays the ordinary page
  if (!stage || (scrollY > 8 && performance.getEntriesByName('first-contentful-paint').length)) return;
  const OXA = window.OXA = window.OXA || {}, next = host.nextElementSibling, topOf = (el) => el.getBoundingClientRect().top;
  const ac = new AbortController(), on = { signal: ac.signal }, onP = { passive: true, signal: ac.signal }, seen = [];
  let posed = '', part = null, gone = false, held = false, wait = 0, vh = 0, top = 0, foot = 0, below = Infinity, share = 0;
  const read = () => {                                                              // is it pinned? If so, where the page stands
    if (!getComputedStyle(stage).getPropertyValue('--pinned')) return false;
    vh = innerHeight; top = topOf(host); foot = top + host.offsetHeight; below = topOf(next); share = -top / (foot - top - vh);
    return true;
  };
  const off = () => {
    if (gone) return;
    read(); gone = true; clearTimeout(wait);
    host.classList.add('is-off'); host.classList.remove('is-live', 'is-on');
    if (posed) host.querySelectorAll(posed).forEach((el) => { ['opacity', 'transform', 'clipPath', 'maskImage', 'webkitMaskImage', 'pointerEvents', 'visibility', 'height'].forEach((k) => { el.style[k] = ''; }); el.inert = false; });
    host.dispatchEvent(new Event('room:off'));
    ac.abort(); seen.forEach((o) => o.disconnect());
    let to = (part && part(share)) || host;
    if (below <= vh / 2 || (to === host && below < vh)) { to = foot > 72 && next; scrollBy({ top: topOf(next) - Math.min(below, innerHeight / 2), behavior: 'instant' }); }
    else if (top < -8) to.scrollIntoView({ behavior: 'instant' });
    // site.js holds a reading place through a resize: this one now (its own was in the room, which the next section overlaps;
    // for a reader further down its own is the better one)
    if (to && top < -8 && OXA.readAt) OXA.readAt(to);
    // the page has a new height: what follows the scroll (the bar's readout of the chapter, the bands) is asked again once
    // site.js has measured it (a frame after the layout), without waiting for the reader's next scroll
    requestAnimationFrame(() => requestAnimationFrame(() => dispatchEvent(new Event('scroll'))));
  };
  const look = () => { if (!gone && !read()) off(); };
  OXA.room = {
    host, off, on, onP,                                                             // on, onP: listener options; the listener ends when the room lets go
    hold(what, at) { look(); held = true; clearTimeout(wait); posed = what || posed; part = at || part; return !gone; },   // a script of the room stands by (its own deadlines apply from here): what it will pose, and the part a reader is at
    watch(o, el, opt) { seen.push(o); o.observe(el, opt); return o; },              // an observer that ends when the room lets go
    // the room's deadline. ms after it is asked for the room must be live, or it lets go; live, it must have drawn its
    // first frame (.is-on) within as long again, or it lets go: a room that started and shows nothing is not a room.
    // A tab that is not shown draws no frame, so it is asked again when it is shown
    due(ms) {
      const check = (mark) => () => {
        if (gone || host.classList.contains('is-on')) return;
        if (mark === 'is-on' && document.hidden) document.addEventListener('visibilitychange', () => setTimeout(check(mark), 4000), { once: true });
        else if (!host.classList.contains(mark)) off();
        else if (mark === 'is-live') setTimeout(check('is-on'), ms);
      };
      setTimeout(check('is-live'), ms);
    },
    // two things every room has, written once. The pointer over the stage (a mouse only), -1..1 both ways: set(x, y, 1)
    // while it is over the stage, set(0, 0, 0) when it has left
    pointer(set) {
      if (!matchMedia('(hover: hover) and (pointer: fine)').matches) return;
      stage.addEventListener('pointermove', (e) => { const r = stage.getBoundingClientRect(); set(((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1), 1); }, onP);
      stage.addEventListener('pointerleave', () => set(0, 0, 0), on);
    },
    // and the Pause motion control: its words, its pressed state, .is-paused on the room; tell(paused) at every change
    motion(btn, play, tell) {
      let paused = false;
      if (btn) btn.addEventListener('click', () => { paused = !paused; btn.textContent = paused ? play : 'Pause motion'; btn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); tell(paused); }, on);
    },
  };
  // a script element that could not be fetched or read (its 'error' does not bubble: caught on the way down), or an
  // exception nobody caught in one of the room's files
  addEventListener('error', (e) => { const t = e.target, src = t && t.tagName === 'SCRIPT' ? t.src : e.filename; if (/\/(room-|vendor\/three\/)[^?#]*\.js/.test(src)) off(); }, { capture: true, signal: ac.signal });
  addEventListener('resize', look, onP); addEventListener('scroll', look, onP);
  requestAnimationFrame(() => { if (!held) wait = setTimeout(off, 10000); });
  host.classList.remove('is-off'); look();
  if (!gone) OXA.room.watch(new ResizeObserver(look), stage);
})();
