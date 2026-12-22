/* OpenEXA Lifecycles: the works' start-up. The room (assets/js/room-lifecycles.js, a module with three.js behind it)
   is asked for only after the page's load and first paint, so the first screen is its poster until the room draws.
   If it has not started in nine seconds, or the stage is not pinned, the section lets go of its pinned height
   and reads as an ordinary one (.is-off): the same words, with stills. .lr-over on the root: the room is behind the nav.
   The stage is armed by the guard in turn.js (it takes .is-off off before the first frame) and let go through it, for
   good: where the guard has not armed it, this script does nothing and the section is the ordinary one. */
(function () {
  'use strict';
  const w = document.querySelector('[data-room]'), root = document.documentElement;
  const guard = window.OXA && window.OXA.room;
  if (!w || !guard || guard.host !== w || !guard.hold()) return;
  const left = () => root.classList.toggle('lr-over', !w.classList.contains('is-off') && w.getBoundingClientRect().bottom - innerHeight * 0.5 > 120);   // the next section overlaps the room's last 50svh
  const quit = guard.off;
  w.addEventListener('room:off', left);
  addEventListener('scroll', left, guard.onP); addEventListener('resize', left, guard.onP); left();
  let asked = false;
  const load = () => {
    if (asked || w.classList.contains('is-off')) return; asked = true;
    // by the page's address: the deployed copy serves this script from /assets/v/<hash>/js/, the module and its models stay at /assets/
    const at = (p) => new URL(p, document.baseURI).href;
    const add = () => { if (!w.classList.contains('is-off')) import(at('assets/js/room-lifecycles.js')).catch(quit); };   // let go while the library was on its way: the room is not asked for
    // the library is two files; evaluating the first on its own keeps each start-up task short
    import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(add, 0), add);
    guard.due(9000);                                                                // nine seconds to be live, as long again to have drawn
  };
  // after the page's own load and its first paint, then in an idle moment: the room never competes with the first screen
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(() => load(), { timeout: 1500 }) : setTimeout(load, 200));
  if (document.readyState === 'complete') setTimeout(idle, 350); else addEventListener('load', () => setTimeout(idle, 350), { once: true });
  setTimeout(load, 6000);
})();
