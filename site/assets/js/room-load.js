/* OpenEXA: the start of the rooms of Company, Request access and the 404. The room (data-room names it) is asked for only
   after the page's load and first paint, so the first screen is its still until the room draws. The guard in turn.js has
   armed the stage before the first frame and is the one way to let go of it: where it has not, or lets go meanwhile
   (a window too short, no WebGL, a script that never comes), the page is the ordinary one and this script does nothing.
   .rc-over on the root: the room is behind the page's bar. */
(function () {
  'use strict';
  const host = document.querySelector('[data-room]'), root = document.documentElement, guard = window.OXA && window.OXA.room;
  if (!host || !guard || guard.host !== host || !guard.hold()) return;
  const over = () => root.classList.toggle('rc-over', !host.classList.contains('is-off') && host.getBoundingClientRect().bottom > 120);
  host.addEventListener('room:off', over); addEventListener('scroll', over, guard.onP); addEventListener('resize', over, guard.onP); over();
  // by the site's root: the deployed copy serves this script from /assets/v/<hash>/js/, the modules stay at /assets/
  const at = (p) => new URL(p, new URL(host.getAttribute('data-room-root') || '.', document.baseURI)).href;
  let asked = false;
  const load = () => {
    if (asked || host.classList.contains('is-off')) return; asked = true;
    try { if (!document.createElement('canvas').getContext('webgl2')) return guard.off(); } catch (e) { return guard.off(); }   // nothing to draw with: the still, and no library is fetched
    const add = () => { if (!host.classList.contains('is-off')) import(at('assets/js/room-' + host.getAttribute('data-room') + '.js')).catch(guard.off); };
    import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(add, 0), add);   // the library is two files: evaluating the first on its own keeps each start-up task short
    guard.due(9000);
  };
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(load, { timeout: 1500 }) : setTimeout(load, 200));
  if (document.readyState === 'complete') setTimeout(idle, 350); else addEventListener('load', () => setTimeout(idle, 350), { once: true });
  setTimeout(load, 6000);
})();
