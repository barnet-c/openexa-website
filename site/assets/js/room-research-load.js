/* OpenEXA Research: how the reading room is asked for (research.html). The live room (assets/js/room-research.js, a module
   with three.js behind it) is asked for only after the page's load and its first paint, so the first screen is the room's
   poster until the room draws. If it has not started in nine seconds the page stays as it is without it (.is-off): the
   poster, the paper, the list. A note, a post and the blog carry a still of the same hall and ask for nothing.
   Addresses are taken from the page's own (data-rr-root), never from this script's: the deployed copy serves this file
   from /assets/v/<hash>/js/. */
(function () {
  'use strict';
  const w = document.querySelector('[data-rr]');
  if (!w) return;
  const after = (go) => {                                         // after the load and the first paint, when the page is idle
    let asked = false; const once = () => { if (!asked) { asked = true; go(); } };
    const idle = () => (window.requestIdleCallback ? requestIdleCallback(once, { timeout: 1500 }) : setTimeout(once, 200));
    let n = 0; const ready = () => { if (++n === 2) setTimeout(idle, 350); };
    if (document.readyState === 'complete') ready(); else addEventListener('load', ready, { once: true });
    if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
      const po = new PerformanceObserver((l) => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); ready(); } });
      po.observe({ type: 'paint', buffered: true });
    } else ready();
    setTimeout(once, 6000);
  };
  const rootPath = w.getAttribute('data-rr-root') || '';
  const at = (p) => new URL(rootPath + p, document.baseURI).href;
  const quit = () => { w.dispatchEvent(new CustomEvent('room:off')); w.classList.add('is-off'); w.classList.remove('is-live'); };
  after(() => {
    const add = () => {
      const s = document.createElement('script'); s.type = 'module'; s.src = at('assets/js/room-research.js');
      s.addEventListener('error', quit);
      document.head.appendChild(s);
    };
    // the library is two files; evaluating the first on its own keeps each start-up task short
    import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(add, 0), add);
    // nine seconds to be live, as long again to have drawn its first frame (a tab that is not shown draws none: left alone)
    setTimeout(() => { if (!w.classList.contains('is-live')) quit(); else setTimeout(() => { if (!document.hidden && !w.classList.contains('is-on')) quit(); }, 9000); }, 9000);
  });
})();
