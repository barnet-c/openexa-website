/* OpenEXA: the research pages (research.html and the ten notes): the index plate follows the note, a note marks the part being read, the margin plate */
(function () {
  'use strict';
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  const plate = $('.rs-plate'), stage = $('#research-figure');
  const rows = $$('.posts-list .post[data-figure-target]');
  if (plate && stage && rows.length) {
    const cap = $('.rs-cap', plate);
    const part = k => $('.figcap-' + k, cap), open = $('.rs-open', plate);
    let current = null, swap = 0, since = 0;
    const write = li => {
      ['t', 'h'].forEach(k => { const el = part(k); if (el) el.textContent = li.dataset['cap' + k.toUpperCase()] || ''; });
      const b = open && $('b', open); if (b) b.textContent = $('.post-n', li).textContent;
    };
    const docOf = u => { try { const x = new URL(u, location.href); return x.origin + x.pathname.replace(/(\/index)?(\.html)?\/*$/, ''); } catch (err) { return ''; } };
    const act = window.navigation && navigation.activation;
    let hold = (act && act.navigationType === 'traverse' && act.from && rows.find(li => docOf(li.querySelector('a').href) === docOf(act.from.url))) || null;
    function choose(li) {
      hold = null;
      if (!li || li === current || plate.closest('.no-plate')) return;
      if (current) current.classList.remove('is-current');
      current = li; li.classList.add('is-current');
      const fig = li.dataset.figureTarget;
      if (stage.__figure) stage.__figure.show(fig); else stage.dataset.figure = fig;
      since = performance.now();
      clearTimeout(swap);
      if (reduced.matches || !cap) { write(li); return; }
      cap.classList.add('is-swapping');
      swap = setTimeout(() => { write(li); cap.classList.remove('is-swapping'); }, 140);
    }
    current = hold || rows[0]; current.classList.add('is-current'); write(current);
    if (hold) {
      if (stage.__figure) stage.__figure.show(hold.dataset.figureTarget); else stage.dataset.figure = hold.dataset.figureTarget;
      since = performance.now();
      ['wheel', 'touchmove', 'keydown'].forEach(t => window.addEventListener(t, () => { hold = null; }, { passive: true, once: true }));
    }
    rows.forEach(li => {
      li.addEventListener('pointerenter', e => { if (e.pointerType !== 'touch') choose(li); });
      li.addEventListener('focusin', () => choose(li));
      li.addEventListener('click', () => {
        const a = li.querySelector('a[data-vt-src]');
        if (a && (li !== current || performance.now() - since < 450)) { a.removeAttribute('data-vt-src'); setTimeout(() => a.setAttribute('data-vt-src', stage.id), 500); }
        choose(li);
      });
    });
    if (open) open.addEventListener('click', () => { const a = current && current.querySelector('a'); if (a) a.click(); });   // the board opens the note it shows
    const touch = window.matchMedia('(hover: none)');
    let onList = false;
    $$('.rs-col .posts-list').forEach(l => {
      l.addEventListener('pointerenter', e => { if (e.pointerType !== 'touch') onList = true; });
      l.addEventListener('pointerleave', () => { onList = false; });
    });
    const atLine = () => {
      if (hold || (onList && !touch.matches)) return;
      const f = document.activeElement; if (f && f.closest && f.closest('.posts-list .post')) return;
      const line = window.innerHeight * 0.4; let li = rows[0];
      for (const r of rows) { if (r.getBoundingClientRect().top <= line) li = r; else break; }
      choose(li);
    };
    let queued = false;
    const reading = () => { queued = false; atLine(); };
    const queue = () => { if (!queued) { queued = true; requestAnimationFrame(reading); } };
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue, { passive: true });
    requestAnimationFrame(reading);
  }

  const noFigure = st => {
    if (st.id === 'research-figure') {
      const shelf = st.closest('.rs-shelf'); if (shelf) shelf.classList.add('no-plate');
      $$('.posts-list .post.is-current').forEach(li => li.classList.remove('is-current'));
    }
  };
  document.addEventListener('figure:none', e => noFigure(e.target));
  $$('.figure-stage.no-figure').forEach(noFigure);

  const bar = $('[data-note-bar]'), at = bar && $('[data-note-at]', bar), parts = bar ? $$('li', bar) : [], all = at ? at.textContent : '';
  if (bar) {
    bar.addEventListener('click', e => { if (e.target.closest('a')) bar.open = false; });
    bar.addEventListener('keydown', e => { if (e.key === 'Escape' && bar.open) { bar.open = false; $('summary', bar).focus(); } });
    bar.addEventListener('focusout', e => { if (bar.open && e.relatedTarget && !bar.contains(e.relatedTarget)) bar.open = false; });
    document.addEventListener('pointerdown', e => { if (bar.open && !bar.contains(e.target)) bar.open = false; }, { passive: true });
    // it stays on screen (research.css) only now that a choice closes it: open and unable to close, it would cover the part
    // chosen. A list opened before this script came stays in the page until it is closed: the reader may have gone on from it
    const live = () => bar.classList.add('is-live');
    if (bar.open) bar.addEventListener('toggle', live, { once: true }); else live();
  }
  const toc = $$('.toc a[href^="#"]');
  if (toc.length) {
    const heads = toc.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
    const npStage = $('.np-stage'), lits = npStage ? $$('[data-parts]', npStage.closest('.np-plate')) : [];
    const light = id => {
      let any = false;
      lits.forEach(el => { const on = !!id && el.dataset.parts.split(' ').indexOf(id) > -1; el.classList.toggle('is-lit', on); any = any || on; });
      npStage.classList.toggle('has-lit', any); npStage.closest('.np-rail').classList.toggle('is-named', any);
    };
    let on = -2, queued = false, land = 0, edge = 0;
    // a part is being read from the place a jump to it lands on (land: the root's scroll-padding and the head's own margin),
    // however short the window; edge: what stands over the text ends there
    const measure = () => {
      const px = (e, k) => parseFloat(getComputedStyle(e)[k]) || 0, h = heads.find(Boolean);
      edge = px(document.documentElement, 'scrollPaddingTop'); land = edge + (h ? px(h, 'scrollMarginTop') : 0) + 2;
      if (bar) edge += $('summary', bar).offsetHeight;
    };
    // the part the address names, while its head is on screen: in a tall window the next head may stand over the line as well
    const named = line => {
      const k = heads.findIndex(h => h && '#' + h.id === location.hash); if (k < 0) return k;
      const t = heads[k].getBoundingClientRect().top, H = window.innerHeight;
      return t >= edge && (t < line || (t < H && window.scrollY + H > document.documentElement.scrollHeight - 2)) ? k : -1;
    };
    function mark() {
      queued = false;
      const line = Math.max(window.innerHeight * 0.34, land);
      let k = -1;
      heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < line) k = i; });
      const chosen = named(line); if (chosen > -1) k = chosen;
      if (k === on) return;
      on = k;
      toc.forEach((a, i) => {
        a.parentElement.classList.toggle('is-on', i === k);
        if (i === k) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current');
      });
      if (at) { at.textContent = k < 0 ? all : `${k + 1} of ${toc.length}: ${toc[k].textContent.trim()}`; parts.forEach((li, i) => li.classList.toggle('is-on', i === k)); }
      if (lits.length) light(k > -1 && heads[k] ? heads[k].id : '');
    }
    const queue = () => { if (!queued) { queued = true; requestAnimationFrame(mark); } };
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('hashchange', queue);
    window.addEventListener('resize', () => { measure(); queue(); }, { passive: true });
    measure();
    requestAnimationFrame(mark);
  }

  const npRail = $('.np-rail'), art = $('.article-body-section .article');
  if (npRail && art) {
    const first = $('h2', art), end = $('.article-end', art), wide = window.matchMedia('(min-width: 1440px)');
    let placing = false;
    const place = () => {
      placing = false;
      if (!wide.matches || !npRail.getClientRects().length) return;
      const a = art.getBoundingClientRect();
      npRail.style.setProperty('--np-t', `${Math.max(0, Math.round(first ? first.getBoundingClientRect().top - a.top : 0))}px`);
      npRail.style.setProperty('--np-b', `${Math.max(0, Math.round(end ? a.bottom - end.getBoundingClientRect().top : 0))}px`);
      npRail.classList.add('is-set');
    };
    const queuePlace = () => { if (!placing) { placing = true; requestAnimationFrame(place); } };
    if ('ResizeObserver' in window) new ResizeObserver(queuePlace).observe(art); else window.addEventListener('resize', queuePlace, { passive: true });
    wide.addEventListener('change', queuePlace);
    queuePlace();
    const hero = $('.article-hero');
    if (hero && 'IntersectionObserver' in window) {
      new IntersectionObserver(([e]) => npRail.classList.toggle('is-in', e.intersectionRatio < 0.5), { threshold: [0, 0.5, 1] }).observe(hero);
    } else npRail.classList.add('is-in');
  }
})();
