/* OpenEXA Lifecycles: the works' start-up. The room (assets/js/room-lifecycles.js, a module with three.js behind it)
   is asked for only after the page's load and first paint, so the first screen is its poster until the room draws.
   If it has not started in nine seconds, or the window is too short to pin, the section lets go of its pinned height
   and reads as an ordinary one (.is-off): the same words, with stills. .lr-over on the root: the room is behind the nav. */
(function () {
  'use strict';
  const w = document.querySelector('[data-room]'), root = document.documentElement;
  if (!w) return;
  const left = () => root.classList.toggle('lr-over', !w.classList.contains('is-off') && w.getBoundingClientRect().bottom - innerHeight * 0.6 > 120);   // the next section overlaps the room's last 60svh
  const quit = () => { w.classList.add('is-off'); left(); };
  addEventListener('scroll', left, { passive: true }); addEventListener('resize', left, { passive: true }); left();
  let asked = false;
  const load = () => {
    if (asked) return; asked = true;
    if (!matchMedia('(min-height: 500px)').matches || matchMedia('(forced-colors: active)').matches) { quit(); return; }   // too short to pin, or forced colours (no picture): the ordinary section
    // by the page's address: the deployed copy serves this script from /assets/v/<hash>/js/, the module and its models stay at /assets/
    const at = (p) => new URL(p, document.baseURI).href;
    const add = () => import(at('assets/js/room-lifecycles.js')).catch(quit);
    // the library is two files; evaluating the first on its own keeps each start-up task short
    import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(add, 0), add);
    setTimeout(() => { if (!w.classList.contains('is-live')) quit(); }, 9000);
  };
  // after the page's own load and its first paint, then in an idle moment: the room never competes with the first screen
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(() => load(), { timeout: 1500 }) : setTimeout(load, 200));
  if (document.readyState === 'complete') setTimeout(idle, 350); else addEventListener('load', () => setTimeout(idle, 350), { once: true });
  setTimeout(load, 6000);
})();
