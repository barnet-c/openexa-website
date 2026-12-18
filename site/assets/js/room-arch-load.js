/* OpenEXA Security Architecture: the room's start-up. The building in section (assets/js/room-arch.js, a module with
   three.js behind it) is asked for only after the page's load and its first paint, so the first screen is its poster
   and its words until the room draws. Without WebGL (or with a software renderer standing in for it), on a window too
   short to pin, or if the room has not started in
   nine seconds, the stage lets go of its pinned height and the page reads as an ordinary one (.is-off): the poster,
   then the explorer as arch.js draws it. .ra-over on the root: the room is behind the nav (no bar; the bar returns
   when the room has left). */
(function () {
  'use strict';
  const w = document.querySelector('[data-room-arch]'), root = document.documentElement;
  if (!w) return;
  const over = () => root.classList.toggle('ra-over', !w.classList.contains('is-off') && w.getBoundingClientRect().bottom - innerHeight * 0.35 > 120);   // the next section overlaps the room's last 35svh
  const quit = () => { w.classList.add('is-off'); over(); };
  addEventListener('scroll', over, { passive: true }); addEventListener('resize', over, { passive: true }); over();
  // can this window have the room? Asked once, straight after the first frame: a page that will not have it lets go of
  // its pinned height at once, before anybody has scrolled. A software renderer draws this room at about a frame a
  // second, so there too the page keeps its still.
  let can = null;
  const probe = () => {
    if (can !== null) return can;
    can = false;
    try {
      const gl = document.createElement('canvas').getContext('webgl2'); can = !!gl;
      const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info'), name = dbg ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : '';
      if (/swiftshader|llvmpipe|softpipe|software|basic render/i.test(name) && !window.__raForce) can = false;
      const lose = gl && gl.getExtension('WEBGL_lose_context'); if (lose) lose.loseContext();
    } catch (e) { can = false; }
    if (!matchMedia('(min-height: 500px)').matches) can = false;                    // too short to pin: the ordinary page
    if (!can) quit();
    return can;
  };
  requestAnimationFrame(() => setTimeout(probe, 0));
  let asked = false;
  const load = () => {
    if (asked) return; asked = true;
    if (!probe()) return;
    const add = () => {
      const s = document.createElement('script'); s.type = 'module'; s.src = 'assets/js/room-arch.js';
      s.addEventListener('error', quit);
      document.head.appendChild(s);
    };
    // the library is two files; evaluating the first on its own keeps each start-up task short. By the page's address:
    // the deployed copy serves this script from /assets/v/<hash>/js/
    import(new URL('assets/vendor/three/three.core.min.js', document.baseURI).href).then(() => setTimeout(add, 0), add);
    setTimeout(() => { if (!w.classList.contains('is-live')) quit(); }, 9000);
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
})();
