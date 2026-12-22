/* OpenEXA Security Architecture: the room's start-up. The building in section (assets/js/room-arch.js, a module with
   three.js behind it) is asked for only after the page's load and its first paint, so the first screen is its poster
   and its words until the room draws. Without WebGL (or with a software renderer standing in for it), where the stage is
   not pinned (a window too short), or if the room has not started in nine seconds, the stage lets go of its pinned
   height and the page reads as an ordinary one (.is-off): the poster,
   then the explorer as arch.js draws it. .ra-over on the root: the room is behind the nav (no bar; the bar returns
   when the room has left).
   The stage is armed by the guard in turn.js (it takes .is-off off before the first frame) and let go through it, for
   good: where the guard has not armed it, this script does nothing and the page is the ordinary one. */
(function () {
  'use strict';
  const w = document.querySelector('[data-room-arch]'), root = document.documentElement;
  const guard = window.OXA && window.OXA.room;
  if (!w || !guard || guard.host !== w || !guard.hold()) return;
  const over = () => root.classList.toggle('ra-over', !w.classList.contains('is-off') && w.getBoundingClientRect().bottom - innerHeight * 0.35 > 120);   // the next section overlaps the room's last 35svh
  const quit = guard.off;
  w.addEventListener('room:off', over);
  addEventListener('scroll', over, guard.onP); addEventListener('resize', over, guard.onP); over();
  // can this window have the room? Asked once, straight after the first frame: a page that will not have it lets go of
  // its pinned height at once, before anybody has scrolled. A software renderer draws this room at about a frame a
  // second, so there too the page keeps its still.
  // The question is asked in a worker (room-probe.js): making a WebGL context is one long synchronous job, and on the
  // main thread it was this page's largest task after its first frame. Where a worker cannot make one (no
  // OffscreenCanvas, or the worker's script does not arrive) it is asked here, as before.
  let can = null;                                                                  // a promise of the answer, once asked
  const probe = () => can || (can = new Promise((answer) => {
    const say = (ok, name) => {
      if (ok && /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name) && !window.__raForce) ok = false;
      w.setAttribute('data-room-can', ok ? '' : 'no'); if (!ok) quit();              // the answer, for anything that waits for it
      answer(ok);
    };
    const here = () => requestAnimationFrame(() => setTimeout(() => {              // on the main thread it is a long job: after the first frame
      try {
        const gl = document.createElement('canvas').getContext('webgl2');
        const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info'), name = dbg ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : '';
        const lose = gl && gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();
        say(!!gl, name);
      } catch (e) { say(false, ''); }
    }, 0));
    if (!window.Worker || !window.OffscreenCanvas) return here();
    try {
      const wk = new Worker(new URL('assets/js/room-probe.js', document.baseURI));   // by the page's address, as the room's own files
      const late = setTimeout(() => { wk.terminate(); here(); }, 4000);
      // a "no" from the worker may only mean that this browser makes no WebGL context off the main thread: asked again here
      wk.onmessage = (e) => { clearTimeout(late); wk.terminate(); if (e.data.can) say(true, e.data.name); else here(); };
      wk.onerror = (e) => { e.preventDefault(); clearTimeout(late); wk.terminate(); here(); };
      wk.postMessage(0);
    } catch (e) { here(); }
  }));
  probe();                                                                         // at once: in a worker the question holds nothing up, and the sooner a page that will not have the room lets go the better
  let asked = false;
  const load = () => {
    if (asked || w.classList.contains('is-off')) return; asked = true;
    probe().then((ok) => { if (ok && !w.classList.contains('is-off')) start(); });
  };
  const start = () => {
    const add = () => {
      if (w.classList.contains('is-off')) return;                                   // let go while the library was on its way: the room is not asked for
      const s = document.createElement('script'); s.type = 'module'; s.src = 'assets/js/room-arch.js';
      s.addEventListener('error', quit);
      document.head.appendChild(s);
    };
    // the library is two files; evaluating the first on its own keeps each start-up task short. By the page's address:
    // the deployed copy serves this script from /assets/v/<hash>/js/
    import(new URL('assets/vendor/three/three.core.min.js', document.baseURI).href).then(() => setTimeout(add, 0), add);
    guard.due(9000);                                                                // nine seconds to be live, as long again to have drawn
  };
  // after the page's own load and its first paint, then in an idle moment: the room never competes with the first
  // screen for the main thread, and the poster is what paints first
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(() => load(), { timeout: 1500 }) : setTimeout(load, 200));
  let n = 0; const ready = () => { if (++n === 2) setTimeout(idle, 350); };
  if (document.readyState === 'complete') ready(); else addEventListener('load', ready, { once: true });
  let painted = false; const paint = () => { if (!painted) { painted = true; ready(); } };
  if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
    const po = new PerformanceObserver((l) => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); paint(); } });
    po.observe({ type: 'paint', buffered: true });
    setTimeout(paint, 3000);
  } else paint();
  setTimeout(load, 6000);                                                           // a page whose 'load' never comes (a request that hangs) still gets its room, or its nine seconds
})();
