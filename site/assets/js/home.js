/* OpenEXA: Home's start-up (home group): paint first, then data-after-paint's scripts in order. */
// the style sheets of the sections below the first screen (data-late-css): no part of the first picture, so they are
// asked for when it has painted, and take their place in the cascade before home.css. At once when the page opens
// anywhere but at its top (a link to a section, a return with the back button). Without script: <noscript> in the head.
(function () {
  'use strict';
  const me = document.currentScript, list = ((me && me.getAttribute('data-late-css')) || '').split(/\s+/).filter(Boolean);
  if (!list.length) return;
  const home = document.querySelector('link[rel="stylesheet"][href$="home.css"]');
  let done = false;
  const add = () => {
    if (done) return; done = true;
    list.forEach(href => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href; if (home) home.before(l); else document.head.appendChild(l); });
  };
  const nav = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {};
  if (scrollY > 0 || location.hash.length > 1 || /^(reload|back)/.test(nav.type || '') || document.visibilityState === 'hidden') return add();
  if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
    const po = new PerformanceObserver(l => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); setTimeout(add, 0); } });
    po.observe({ type: 'paint', buffered: true });
  }
  addEventListener('scroll', add, { once: true, passive: true });
  setTimeout(add, 1200);
})();
// the sections far below are skipped until they are near (content-visibility, home.css), with a stand-in height. A jump
// inside the page (a link to a section, the chapter list, a changed hash) needs their true heights first, or it lands short.
(function () {
  'use strict';
  const exact = () => document.documentElement.classList.add('cv-off');
  if (location.hash.length > 1) exact();
  document.addEventListener('click', e => { const a = e.target && e.target.closest && e.target.closest('a[href*="#"], [data-jump], .nav-ch a, .nav-ch button'); if (a) exact(); }, true);
  addEventListener('hashchange', exact);
})();
// the night room (assets/js/world.js, a module with three.js behind it): asked for only after the page's load, so the
// first screen is its poster until the world draws. If it has not started in nine seconds the section lets go of its
// pinned height and reads as an ordinary one (.is-off). .nw-over on the root: the room is behind the nav (no bar; the bar returns when the room has left).
(function () {
  'use strict';
  const w = document.querySelector('[data-world]'), root = document.documentElement;
  if (!w) return;
  const left = () => root.classList.toggle('nw-over', !w.classList.contains('is-off') && w.getBoundingClientRect().bottom - innerHeight * 0.6 > 120);   // the next section overlaps the room's last 60svh
  const quit = () => { w.classList.add('is-off'); left(); };
  addEventListener('scroll', left, { passive: true }); addEventListener('resize', left, { passive: true }); left();
  let asked = false;
  const load = () => {
    if (asked) return; asked = true;
    if (!matchMedia('(min-height: 500px)').matches) { quit(); return; }     // too short to pin: the ordinary section
    const add = () => {
      const s = document.createElement('script'); s.type = 'module'; s.src = 'assets/js/world.js';
      s.addEventListener('error', quit);
      document.head.appendChild(s);
    };
    // the library is two files; evaluating the first on its own keeps each start-up task short
    // by the page's address, as world.js is: the deployed copy serves this script from /assets/v/<hash>/js/
    import(new URL('assets/vendor/three/three.core.min.js', document.baseURI).href).then(() => setTimeout(add, 0), add);
    setTimeout(() => { if (!w.classList.contains('is-live')) quit(); }, 9000);
  };
  // after the page's own load and its first paint, then in an idle moment: the room never competes with the first
  // screen for the main thread, and the poster is what paints first
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(() => load(), { timeout: 1500 }) : setTimeout(load, 200));
  let n = 0; const ready = () => { if (++n === 2) setTimeout(idle, 350); };
  if (document.readyState === 'complete') ready(); else addEventListener('load', ready, { once: true });
  if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
    const po = new PerformanceObserver(l => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); ready(); } });
    po.observe({ type: 'paint', buffered: true });
  } else ready();
  setTimeout(load, 6000);
})();
(function () {
  'use strict';
  // the hero film: a still until it is asked for. A press lifts it out of the page: it grows from its place into a player
  // over the darkened page, and goes back there when it is closed (the button, Escape, a press beside it). The film is the
  // site's own file; none of it loads before the press. Without <dialog> the link opens the file.
  const link = document.querySelector('a[data-film]'), fig = link && link.closest('figure');
  if (!fig || !window.HTMLDialogElement || !HTMLDialogElement.prototype.showModal) return;
  const calm = matchMedia('(prefers-reduced-motion: reduce)'), words = fig.querySelector('.hv-cap a');
  let box = null, film = null, move = null, going = false, since = 0;
  const el = (tag, name, text) => { const e = document.createElement(tag); if (name) e.className = name; if (text) e.textContent = text; return e; };
  const tell = (on) => fig.dispatchEvent(new CustomEvent('film', { detail: on }));   // the room stops drawing while the film is on (world.js)
  // from the still's place to the player's, or back
  const fly = (back) => {
    if (calm.matches || !film.animate) return null;
    const now = film.getBoundingClientRect(); if (move) move.cancel();                // closed while it still opens: it turns round where it is
    const a = link.getBoundingClientRect(), b = film.getBoundingClientRect(); if (!a.width || !b.width) return null;
    const at = (r) => ({ transform: `translate(${r.left - b.left}px, ${r.top - b.top}px) scale(${r.width / b.width})` });
    return move = film.animate(back ? [at(now), at(a)] : [at(a), { transform: 'none' }], { duration: back ? 340 : 560, easing: 'cubic-bezier(.22, .8, .24, 1)', fill: back ? 'forwards' : 'none' });
  };
  const close = () => {
    if (going || !box.open) return;
    going = true; film.pause(); box.classList.add('is-going'); tell(false);
    const back = fly(true), end = () => { box.close(); if (back) back.cancel(); move = null; };
    if (back) back.finished.then(end, end); else end();
  };
  const build = () => {
    box = el('dialog', 'film'); box.setAttribute('aria-label', 'Security & Authority., the OpenEXA film');
    const room = el('div', 'film-room'), bar = el('div', 'film-bar'), read = el('a', '', 'Read the words'), shut = el('button', 'film-close', 'Close'), still = link.querySelector('img');
    if (words) { read.href = words.href; bar.append(read); }
    shut.type = 'button'; bar.append(shut);
    film = el('video'); film.controls = true; film.playsInline = true; film.preload = 'auto';
    film.setAttribute('aria-label', 'Security & Authority., the OpenEXA film');
    if (still) film.poster = still.currentSrc || still.src;
    film.src = link.getAttribute('href');
    room.append(bar, film); box.append(room); document.body.append(box);
    shut.addEventListener('click', close);
    // the second press of a double click belongs to the first: it neither stops the film nor closes it
    const second = () => performance.now() - since < 600;
    for (const kind of ['click', 'dblclick']) film.addEventListener(kind, e => { if (second()) e.preventDefault(); }, true);
    box.addEventListener('click', e => { if (e.target === box && !second()) close(); });
    box.addEventListener('cancel', e => { if (e.cancelable) { e.preventDefault(); close(); } });
    box.addEventListener('close', () => { going = false; film.pause(); box.classList.remove('is-going'); fig.classList.remove('is-playing'); tell(false); link.focus({ preventScroll: true }); });
  };
  link.addEventListener('click', e => {
    if (e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    if (!box) build();
    if (box.open) return;
    since = performance.now(); box.showModal(); film.focus({ preventScroll: true }); fly(false); fig.classList.add('is-playing'); tell(true);
    const p = film.play(); if (p && p.catch) p.catch(() => {});
  });
})();
(function () {
  'use strict';
  const chain = document.querySelector('[data-chain]'), more = chain && chain.querySelector('[data-chain-more]');
  if (more) {
    const set = (open) => {
      chain.classList.toggle('is-folded', !open);
      more.setAttribute('aria-expanded', String(open));
      more.textContent = open ? 'Show the first four records' : 'Show all eight records';
    };
    set(false); more.hidden = false;
    more.addEventListener('click', () => set(chain.classList.contains('is-folded')));
    chain.addEventListener('input', () => set(true));
    chain.addEventListener('click', e => { if (e.target.closest('[data-chain-try]')) set(true); });
  }
})();
(function () {
  'use strict';
  const me = document.currentScript, root = document.documentElement;
  const disc = document.querySelector('.footer .disc');
  if (disc && !disc.closest('details')) {
    const d = document.createElement('details'), s = document.createElement('summary');
    d.className = 'footer-legal'; s.textContent = 'Legal & disclosures';
    disc.before(d); d.append(s, disc);
  }
  const OXA = window.OXA = window.OXA || {};
  if (!OXA.tapThrough) {
    OXA.tapThrough = true;
    let tap = null;
    document.addEventListener('pointerdown', e => {
      const vt = document.activeViewTransition;
      tap = null;
      if (!vt || e.target !== root || e.button !== 0) return;
      tap = { x: e.clientX, y: e.clientY };
      try { vt.skipTransition(); } catch (err) { }
    }, true);
    document.addEventListener('click', e => {
      if (!tap || e.target !== root) return;
      const { x, y } = tap;
      tap = null;
      requestAnimationFrame(() => {
        const el = document.elementFromPoint(x, y), t = el && el.closest('a[href], button, summary, label, input, select, textarea, [role="button"], [tabindex]');
        if (!t || t === root) return;
        if (t.matches('input, select, textarea, [tabindex]:not(a, button, summary, label, [role="button"])')) t.focus(); else t.click();
      });
    }, true);
  }
  if (!OXA.figs) {
    const figs = OXA.figs = [], all = s => Array.from(document.querySelectorAll(s));
    const figSet = (el, v) => { el.style.setProperty('view-transition-name', v); figs.push(el); };
    const figClear = () => figs.splice(0).forEach(el => el.style.removeProperty('view-transition-name'));
    const docOf = u => { try { const x = new URL(u, location.href); return x.origin + x.pathname.replace(/(\/index)?(\.html)?\/*$/, ''); } catch (err) { return ''; } };
    const inView = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; };
    const srcOf = a => a && (a.matches('.vt-src') ? a : a.querySelector('.vt-src') || (a.dataset.vtSrc ? document.getElementById(a.dataset.vtSrc) : null));
    const pair = v => { try { if (v === undefined) return JSON.parse(sessionStorage.getItem('oxa-vt') || 'null'); sessionStorage.setItem('oxa-vt', JSON.stringify(v)); } catch (err) { } return null; };
    let lastLink = null;
    document.addEventListener('click', e => { lastLink = (e.target.closest && e.target.closest('a[href]')) || null; }, true);
    addEventListener('pageswap', e => {
      figClear();
      const a = e.activation;
      if (!e.viewTransition || !a || !a.entry) return;
      const to = docOf(a.entry.url), me = docOf(location.href), back = a.navigationType === 'traverse', p = pair();
      const home = back && p && p.to === me && p.from === to;
      all('[data-vt-dest]').forEach(d => { if (!home || !inView(d)) figSet(d, 'none'); });
      if (back) return;
      const src = lastLink && docOf(lastLink.href) === to ? srcOf(lastLink) : null;
      if (!src || !inView(src)) return;
      figSet(src, 'fig');
      pair({ from: me, to });
    });
    addEventListener('pagereveal', e => {
      figClear();
      const a = window.navigation && navigation.activation;
      if (!e.viewTransition || !a) return;
      all('[data-vt-dest]').forEach(d => { if (!inView(d)) figSet(d, 'none'); });
      e.viewTransition.ready.then(() => { if (document.getAnimations().some(x => x.effect && x.effect.pseudoElement === '::view-transition-old(fig)')) all('[data-vt-dest]').forEach(d => d.getAnimations({ subtree: true }).forEach(x => x.cancel())); }, () => { });
      if (a.navigationType !== 'traverse' || !a.from) return;
      const from = docOf(a.from.url), p = pair();
      if (!p || p.from !== docOf(location.href) || p.to !== from) return;
      const src = all('a[href]').filter(l => docOf(l.href) === from).map(srcOf).find(x => x && inView(x));
      if (!src) return;
      all('[data-vt-dest]').forEach(d => figSet(d, 'none'));
      figSet(src, 'fig');
    });
    addEventListener('pageshow', e => { if (e.persisted) figClear(); });
  }
  if (!OXA.turn) {
    OXA.turn = true;
    const docOf = u => { try { const x = new URL(u, location.href); return x.origin + x.pathname.replace(/(\/index)?(\.html)?\/*$/, ''); } catch (err) { return ''; } };
    const sent = v => { try { if (v === undefined) return JSON.parse(sessionStorage.getItem('oxa-turn') || 'null'); sessionStorage.setItem('oxa-turn', JSON.stringify(v)); } catch (err) { } return null; };
    const named = () => Array.from(document.querySelectorAll('[data-vt-dest], [style*="view-transition-name: fig"]'));
    const arrive = (vt, early) => {
      root.classList.add('vt-in'); OXA.byTurn = true;
      const f = sent(), a = window.navigation && navigation.activation;
      const moving = () => document.getAnimations().some(x => x.effect && /^::view-transition/.test(x.effect.pseudoElement || '') && x.currentTime > 0);
      if (a && a.navigationType === 'traverse' && a.from && a.entry && a.entry.index < a.from.index && (early || !moving())) { try { vt.types.add('back'); } catch (err) { } }
      if (early && !(f && f.fig && docOf(f.to) === docOf(location.href) && Date.now() - f.at < 4000)) {
        const un = named(); un.forEach(d => d.style.setProperty('view-transition-name', 'none'));
        vt.finished.catch(() => {}).then(() => un.forEach(d => d.style.removeProperty('view-transition-name')));
      }
      const first = document.querySelector('main > :first-child'), band = first && !first.classList.contains('story') && first.getAnimations ? first : null;
      const whole = () => band && band.getAnimations({ subtree: true }).forEach(x => {
        const t = x.effect && x.effect.getComputedTiming && x.effect.getComputedTiming();
        if (t && t.iterations !== Infinity && x.timeline === document.timeline && x.playState !== 'finished') { try { x.finish(); } catch (err) { } }
      });
      let on = true;
      const tick = () => { whole(); if (on) requestAnimationFrame(tick); };
      tick();
      vt.finished.catch(() => {}).then(() => { on = false; });
      vt.ready.then(() => {
        if (!document.getAnimations().some(x => x.effect && x.effect.pseudoElement === '::view-transition-old(fig)')) return;
        const g = getComputedStyle(root, '::view-transition-group(fig)'), m = /matrix\(([^)]+)\)/.exec(g.transform), t = m ? parseFloat(m[1].split(',')[5]) : 0;
        root.style.setProperty('--vt-t', t + 'px'); root.style.setProperty('--vt-b', t + (parseFloat(g.height) || 0) + 'px');
      }, () => { });
    };
    addEventListener('pageswap', e => {
      if (!e.viewTransition) return;
      const a = e.activation;
      sent({ to: a && a.entry ? a.entry.url : '', at: Date.now(), fig: named().some(d => getComputedStyle(d).viewTransitionName === 'fig') });
      root.classList.add('vt-leave');
    });
    addEventListener('pageshow', () => root.classList.remove('vt-leave'));
    addEventListener('pagereveal', e => { root.classList.remove('vt-leave'); if (e.viewTransition) arrive(e.viewTransition, true); });
    if (document.activeViewTransition && !root.dataset.jump && !root.classList.contains('vt-in')) arrive(document.activeViewTransition, false);
  }
  if (window.innerWidth > root.clientWidth) root.classList.add('sb-keep');
  const draws = { 'ledger.js': '[data-ledger]', 'lane.js': '[data-lane]', 'arch.js': '[data-arch]' };
  const list = ((me && me.getAttribute('data-after-paint')) || '').split(/\s+/).filter(src => {
    const k = src && draws[src.split('/').pop().split('?')[0]];
    return !!src && (!k || !!document.querySelector(k));
  });
  if (!list.length) return;
  const FIRST = /(?:^|\/)site\.js(?:\?.*)?$/;  // a ?v= version tag is allowed
  const queue = [];
  let pumping = false;
  const script = (src) => {
    const s = document.createElement('script');
    s.src = src;
    s.async = false;
    return s;
  };
  const pump = () => {
    const src = queue.shift();
    if (!src) { pumping = false; return; }
    pumping = true;
    const s = script(src), on = () => { if (document.hidden) setTimeout(pump, 0); else requestAnimationFrame(() => setTimeout(pump, 0)); };
    s.addEventListener('load', on); s.addEventListener('error', on);
    document.body.appendChild(s);
  };
  const add = (srcs, done) => {
    let last = null;
    srcs.forEach(src => document.body.appendChild(last = script(src)));
    if (done && last) { last.addEventListener('load', done); last.addEventListener('error', done); }
  };
  const spread = (srcs) => {
    srcs.forEach(src => { const l = document.createElement('link'); l.rel = 'preload'; l.as = 'script'; l.href = src; document.head.appendChild(l); queue.push(src); });
    if (!pumping) pump();
  };
  const nav = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {}, H = history, K = 'oxa:at';
  const back = /^(reload|back)/.test(nav.type);
  let started = false, later = back || location.hash.length > 1, at = null, moved = 0;
  const secs = () => [...document.querySelectorAll('main > section[id]')];
  const hold = (on) => { for (const c of secs()) { if (c.id === at[0]) break; c.style.overflowAnchor = on ? 'none' : ''; } };
  const land = () => { const e = document.getElementById(at[0]); if (e && !moved) scrollTo({ top: e.getBoundingClientRect().top + scrollY + at[1], behavior: 'instant' }); };
  // The chapters named in data-late-for are laid out by the late style sheets (data-late-css: the chain, the cost index)
  // and stand 166 to 210 px shorter without them. On a reload or Back those sheets come in a frame or more after the
  // first paint: the chapter was drawn short, then grew, and everything under it moved (a layout shift of 0.05 to 0.25,
  // measured 18 Dec 2026). So the place is kept together with the height of each such chapter near the reader, and on
  // the way back the chapter keeps that height, its content out of the layout (display: none: content laid out and
  // then moved counts as a shift even where it was never seen), until the sheets are in (two seconds at most): nothing
  // moves when they land. The instruments' scripts start after that. A first visit is untouched.
  const lateFor = ((me && me.getAttribute('data-late-for')) || '').split(/\s+/).filter(Boolean);
  const near = () => { const o = {}; lateFor.forEach(id => { const e = document.getElementById(id), r = e && e.getBoundingClientRect(); if (r && r.bottom > -1.5 * innerHeight && r.top < 2.5 * innerHeight) o[id] = Math.round(r.height * 100) / 100; }); return o; };
  let kept = null;                                                  // what waits for the late sheets, while chapters are kept
  const keep = (hs) => {
    const els = lateFor.map(id => document.getElementById(id)).filter(e => e && hs && hs[e.id] > 0);
    const sheets = [...document.querySelectorAll('link[rel="stylesheet"]')].filter(l => !l.sheet);
    if (!els.length || !sheets.length) return;                      // nothing to keep, or the sheets are in already
    els.forEach(e => { e.style.height = hs[e.id] + 'px'; for (const c of e.children) c.style.setProperty('display', 'none', 'important'); });
    kept = [];
    let n = sheets.length;
    const free = () => { if (!kept) return; const run = kept; kept = null; els.forEach(e => { e.style.height = ''; for (const c of e.children) c.style.removeProperty('display'); }); run.forEach(f => f()); };
    sheets.forEach(l => { const one = () => { if (!--n) free(); }; l.addEventListener('load', one); l.addEventListener('error', one); });
    setTimeout(free, 2000);
  };
  try {
    at = back && JSON.parse(sessionStorage.getItem(K));
    let place = null, pt = 0;
    addEventListener('scroll', () => { clearTimeout(pt); pt = setTimeout(() => { const e = secs().filter(c => c.getBoundingClientRect().top < innerHeight / 3).pop(); place = e ? [e.id, -Math.round(e.getBoundingClientRect().top)] : null; }, 300); }, { passive: true });
    addEventListener('pagehide', () => {
      sessionStorage.setItem(K, JSON.stringify(place && place.concat([near()])));
      if (place) H.scrollRestoration = 'manual';
    });
    addEventListener('pageshow', e => { if (e.persisted) H.scrollRestoration = 'auto'; });
  } catch (e) { }
  if (at) { ['wheel', 'touchstart', 'keydown'].forEach(t => addEventListener(t, () => { moved = 1; }, { once: true, passive: true })); hold(1); keep(at[2]); requestAnimationFrame(land); }
  const rest = () => { if (later) return; later = true; spread(list.filter(src => !FIRST.test(src))); };
  const lifted = () => {
    const l = document.querySelector('.loader'), up = () => !l.isConnected || l.classList.contains('is-done');
    if (!l || up()) return rest();
    const mo = new MutationObserver(() => { if (up()) { mo.disconnect(); rest(); } });
    mo.observe(l, { attributes: true }); mo.observe(document.body, { childList: true });
  };
  const start = () => {
    if (started) return;
    started = true;
    const go = () => add(list.filter(src => later || FIRST.test(src)), at ? () => requestAnimationFrame(() => { land(); hold(0); H.scrollRestoration = 'auto'; }) : null);
    if (kept) kept.push(go); else go();
    if (root.classList.contains('is-loaded')) lifted();
    else document.addEventListener('oxa:loaded', lifted, { once: true });
    setTimeout(rest, 2500);
  };
  if (document.visibilityState === 'hidden') { start(); return; }
  if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
    const po = new PerformanceObserver(entries => {
      if (entries.getEntriesByName('first-contentful-paint').length) { po.disconnect(); setTimeout(start, 0); }
    });
    po.observe({ type: 'paint', buffered: true });
    setTimeout(start, 5000);
  } else if (document.readyState === 'complete') start();
  else addEventListener('load', start, { once: true });
})();
