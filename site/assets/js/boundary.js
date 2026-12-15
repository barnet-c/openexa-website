/* OpenEXA: Home's security drawing (home group; owner, 15 Dec 2026). The agents at the centre and eight rings around
   them: four that decide (dotted: they estimate), the boundary, four that execute (solid: deterministic code), and the
   record around them all. One canvas, five steps, moved by the scroll. A proposal leaves the agents, the Council checks
   it; a rejected one stops above the boundary and is logged, an approved one crosses, runs out along a fixed path and is
   filed at the head of the record. Schematic: the counts and timings are the drawing's own, not measurements.
   Without this script the section is a list of five steps beside a still drawing (home.css). */
(function () {
  'use strict';
  const pin = document.querySelector('[data-boundary]');
  if (!pin) return;
  const stage = pin.querySelector('.sec-stage'), plate = pin.querySelector('.sec-plate'), cv = pin.querySelector('canvas');
  const ctx = cv && cv.getContext ? cv.getContext('2d') : null;
  const items = Array.from(pin.querySelectorAll('.sec-steps > li'));
  if (!ctx || !stage || !plate || items.length < 2 || !window.IntersectionObserver) return;

  const N = items.length, TAU = Math.PI * 2, DEG = Math.PI / 180;
  const reduceMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  const root = document.documentElement, rs = getComputedStyle(root);
  const tok = (n, d) => (rs.getPropertyValue(n) || '').trim() || d;
  const hex = (h) => { const m = /^#?([0-9a-f]{6})$/i.exec(h); const v = m ? parseInt(m[1], 16) : 0; return [(v >> 16) & 255, (v >> 8) & 255, v & 255]; };
  const INK = hex(tok('--ink', '#0E1512')), GREEN = hex(tok('--signal', '#1E7A5A')), RED = hex(tok('--reject', '#B4443C')), PAPER = hex(tok('--paper', '#F5F2EC')), PLATE = hex(tok('--paper-3', '#E2DDD1')), GREEN_T = hex(tok('--signal-ink', '#186B4F'));  // GREEN_T: green for words (AA on the plate)
  const col = (c, a) => 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (a < 0 ? 0 : a > 1 ? 1 : a).toFixed(3) + ')';
  const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
  const lerp = (a, b, t) => a + (b - a) * t;
  const sstep = (a, b, v) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

  // ---- the geometry, in units of the drawing (the record's ring is 1.02 from the centre; 1.1 fits the plate)
  const R_GLOBE = 0.235, R_IN = [0.31, 0.375, 0.44], R_COUNCIL = 0.515, R_BOUND = 0.6, R_OUT = [0.685, 0.765, 0.845, 0.925], R_CHAIN = 1.02, R_FIT = 1.1;
  const RINGS = R_IN.concat([R_COUNCIL], R_OUT);  // 01 .. 08
  const NAMES = ['Signal intelligence', 'Model layer', 'Domain-specific agents', 'Execution Council', 'Routing layer', 'Execution layer', 'MCP server', 'Authentication layer'];
  const SPOKES = 48, SLOTS = 132, HEAD = -57 * DEG;
  // each step's view: centre x, y, zoom, the angle the ring numbers stand on, the angle most proposals leave at (or null),
  // and how strongly each part is drawn: agents, layers 01-03, Council, boundary, layers 05-08, record
  const VIEW = [
    { x: 0, y: 0, z: 1.9, a: -90, f: null, e: [1, 1, .55, .4, .22, .14] },
    { x: .394, y: -.308, z: 2.5, a: -76, f: -38, e: [.6, .7, 1, .85, .4, .16] },
    { x: 0, y: 0, z: 1.2, a: -90, f: null, e: [.7, .7, .8, 1, .7, .3] },
    { x: .34, y: .3, z: 2.25, a: 48, f: 14, e: [.4, .3, .5, .9, 1, .6] },
    { x: 0, y: 0, z: 1, a: -90, f: null, e: [.6, .55, .65, .8, .8, 1] },
  ];
  while (VIEW.length < N) VIEW.push(VIEW[VIEW.length - 1]);

  // ---- a seeded generator: the drawing is the same on every visit, and the still frame (reduced motion) is stable
  let seed = 20261215;
  const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };

  // the agents: points on a sphere
  let W = 0, H = 0, dpr = 1, S = 1, lite = false;
  let globe = [];
  function buildGlobe() {
    const n = lite ? 260 : 420; globe = [];
    for (let i = 0; i < n; i++) { const y = 1 - (i + .5) / n * 2, r = Math.sqrt(1 - y * y), th = i * 2.399963229728653; globe.push([Math.cos(th) * r, y, Math.sin(th) * r]); }
  }

  // ---- the simulation
  const parts = [], pulses = [], chain = [];
  let simT = 0, spawnAt = 0, chainSlide = 0;
  const V_RISE = .085, V_EXEC = .1, T_CHECK = .5, T_REJ = 3.4, P_REJ = .22;
  let focus = null;
  function spawn() {
    const a = focus != null && rnd() < .62 ? focus * DEG + (rnd() - .5) * .95 : rnd() * TAU;
    parts.push({ a, r: R_GLOBE, st: 0, t: 0, w: rnd() * TAU, rej: rnd() < P_REJ, ring: 0, da: 0, a0: 0 });
  }
  function file(kind) { chain.unshift({ k: kind, t: simT }); if (chain.length > SLOTS - 10) chain.pop(); chainSlide = 1; }
  function step(dt) {
    simT += dt;
    if (simT >= spawnAt) { spawn(); spawnAt = simT + (lite ? .58 : .42) * (focus != null ? .8 : 1) * (.6 + rnd() * .8); }
    chainSlide = Math.max(0, chainSlide - dt * 4);
    for (let i = parts.length - 1; i >= 0; i--) {
      const p = parts[i]; p.t += dt;
      if (p.st === 0) {  // a proposal on its way to the Council: an estimate, so its path wanders
        p.r += V_RISE * dt; p.a += Math.sin(simT * 2.3 + p.w) * .16 * dt;
        if (p.r >= R_COUNCIL) { p.r = R_COUNCIL; p.st = 1; p.t = 0; }
      } else if (p.st === 1) {  // the check
        if (p.t >= T_CHECK) { p.st = p.rej ? 2 : 3; p.t = 0; if (p.rej) { file('rej'); p.rec = chain[0]; pulses.push({ r: R_COUNCIL, a: p.a, t: 0, k: 'rej' }); } }
      } else if (p.st === 2) {  // rejected: it stays above the boundary
        if (p.t >= T_REJ) parts.splice(i, 1);
      } else if (p.st === 3) {  // approved: to the boundary, turning onto the nearest fixed path
        p.r += V_RISE * 1.25 * dt;
        const snap = Math.round(p.a / (TAU / SPOKES)) * (TAU / SPOKES); p.a += (snap - p.a) * Math.min(1, dt * 9);
        if (p.r >= R_BOUND) { p.a = snap; p.st = 4; p.t = 0; pulses.push({ r: R_BOUND, a: p.a, t: 0, k: 'cross' }); }
      } else if (p.st === 4) {  // code: straight out, one layer after another
        p.r += V_EXEC * dt;
        while (p.ring < 4 && p.r >= R_OUT[p.ring]) { pulses.push({ r: R_OUT[p.ring], a: p.a, t: 0, k: 'ring' }); p.ring++; }
        if (p.r >= R_CHAIN) { p.r = R_CHAIN; p.st = 5; p.t = 0; const d = HEAD - p.a; p.da = ((d % TAU) + TAU + Math.PI) % TAU - Math.PI; p.a0 = p.a; }
      } else {  // filed: along the record to its head
        const T = .35 + Math.abs(p.da) * .22, k = clamp(p.t / T, 0, 1), e = k * k * (3 - 2 * k);
        p.a = p.a0 + p.da * e;
        if (k >= 1) { parts.splice(i, 1); file('ok'); }
      }
    }
    for (let i = pulses.length - 1; i >= 0; i--) { pulses[i].t += dt; if (pulses[i].t > (pulses[i].k === 'rej' ? T_REJ : .7)) pulses.splice(i, 1); }
  }

  // ---- the view
  let pos = 0, cur = -1, cam = null, intro = 0, seen = false, flat = false;
  const viewAt = (s) => {
    const i = clamp(Math.floor(s), 0, N - 1), j = Math.min(N - 1, i + 1), t = clamp(s - i, 0, 1), A = VIEW[i], B = VIEW[j];
    return { x: lerp(A.x, B.x, t), y: lerp(A.y, B.y, t), z: Math.exp(lerp(Math.log(A.z), Math.log(B.z), t)), a: lerp(A.a, B.a, t), e: A.e.map((v, k) => lerp(v, B.e[k], t)) };
  };
  function readScroll() {
    if (flat) {  // not pinned (fit, below): the whole drawing, every step open
      pos = N - 1;
      if (cur !== -2) { cur = -2; focus = VIEW[N - 1].f; delete pin.dataset.step; items.forEach(li => { const b = li.querySelector('button'); li.classList.add('is-on'); li.removeAttribute('aria-current'); if (b) b.setAttribute('aria-expanded', 'true'); }); }
      return;
    }
    const r = pin.getBoundingClientRect(), top = parseFloat(getComputedStyle(stage).top) || 0, travel = pin.offsetHeight - stage.offsetHeight;
    const p = travel > 4 ? clamp((top - r.top) / travel, 0, 1) : 0, s = p * (N - 1), i = Math.min(N - 2, Math.floor(s)), f = s - i;
    pos = i + sstep(.28, .82, f);  // each step rests, then the view travels to the next
    const n = clamp(Math.round(pos), 0, N - 1);
    if (n !== cur) {
      cur = n; focus = VIEW[n].f;
      items.forEach((li, k) => {
        const on = k === n, b = li.querySelector('button');
        li.classList.toggle('is-on', on);
        if (on) li.setAttribute('aria-current', 'step'); else li.removeAttribute('aria-current');
        if (b) b.setAttribute('aria-expanded', String(on));
      });
      pin.dataset.step = String(n + 1);
    }
  }

  const P = (x, y) => [W / 2 + (x - cam.x) * S * cam.z, H / 2 + (y - cam.y) * S * cam.z];
  const px = (v) => v * S * cam.z;
  function ring(r, a0, a1) { const c = P(0, 0); ctx.beginPath(); ctx.arc(c[0], c[1], px(r), a0 == null ? 0 : a0, a1 == null ? TAU : a1); }
  let fontsOk = false;
  const F_NUM = () => '400 ' + (lite ? 10.5 : 11) + 'px "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace';
  const F_LAB = () => '500 ' + (lite ? 12 : 13) + 'px "IBM Plex Sans", -apple-system, "Segoe UI", Arial, sans-serif';

  function draw() {
    const e = cam.e, sw = Math.max(1, Math.min(1.6, Math.sqrt(cam.z) * .9));
    const grow = (k) => sstep(0, 1, clamp(intro * 1.9 - k * .1, 0, 1));
    const TOP = -Math.PI / 2;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H); ctx.lineCap = 'butt'; ctx.setLineDash([]);
    // inside the boundary the ground is paper: the side that estimates
    ctx.fillStyle = col(PAPER, .62 * grow(4)); ring(R_BOUND); ctx.fill();
    // 05-08 and their fixed paths
    ctx.lineWidth = 1; ctx.strokeStyle = col(INK, .075 * (.4 + .6 * e[4]) * grow(8));
    ctx.beginPath();
    for (let k = 0; k < SPOKES; k++) { const a = k * TAU / SPOKES, p0 = P(Math.cos(a) * R_BOUND, Math.sin(a) * R_BOUND), p1 = P(Math.cos(a) * R_OUT[3], Math.sin(a) * R_OUT[3]); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]); }
    ctx.stroke();
    R_OUT.forEach((r, k) => { const g = grow(5 + k); if (g <= 0) return; ctx.lineWidth = sw; ctx.strokeStyle = col(INK, .2 + .34 * e[4]); ring(r, TOP, TOP + TAU * g); ctx.stroke(); });
    // 01-03, dotted
    ctx.setLineDash([1.5 * sw, 4.5 * sw]); ctx.lineCap = 'round';
    R_IN.forEach((r, k) => { const g = grow(k); if (g <= 0) return; ctx.lineWidth = sw * 1.15; ctx.strokeStyle = col(INK, .22 + .4 * e[1]); ring(r, TOP, TOP + TAU * g); ctx.stroke(); });
    ctx.setLineDash([]); ctx.lineCap = 'butt';
    // 04, the Council: a ring of checks
    { const g = grow(3), n = lite ? 150 : 210, r0 = R_COUNCIL - .014, r1 = R_COUNCIL + .014;
      ctx.lineWidth = 1; ctx.strokeStyle = col(INK, .2 + .42 * e[2]); ctx.beginPath();
      for (let k = 0; k < n * g; k++) { const a = TOP + k * TAU / n, cs = Math.cos(a), sn = Math.sin(a), p0 = P(cs * r0, sn * r0), p1 = P(cs * r1, sn * r1); ctx.moveTo(p0[0], p0[1]); ctx.lineTo(p1[0], p1[1]); }
      ctx.stroke(); }
    // the boundary
    { const g = grow(4); if (g > 0) { ctx.lineWidth = 2 * sw; ctx.strokeStyle = col(GREEN, .35 + .65 * e[3]); ring(R_BOUND, TOP, TOP + TAU * g); ctx.stroke(); } }
    // the record: a line of blocks, newest at its head; a new block pushes the others one place along
    { const g = grow(9), b = clamp(px(.0125), 2.2, 6), da = TAU / SLOTS;
      if (g > 0) { ctx.lineWidth = 1; ctx.strokeStyle = col(INK, (.16 + .3 * e[5]) * g); ring(R_CHAIN, HEAD - (SLOTS - 10) * da, HEAD); ctx.stroke(); }
      for (let j = 0; j < chain.length; j++) {
        const it = chain[j], a = HEAD - (j ? j - chainSlide : 0) * da, age = simT - it.t;
        const pop = j === 0 ? 1 + .9 * (1 - sstep(0, .3, age)) : 1, p = P(Math.cos(a) * R_CHAIN, Math.sin(a) * R_CHAIN), h = b * pop / 2;
        const fade = (.3 + .7 * e[5]) * g * (j > SLOTS - 26 ? clamp((SLOTS - 10 - j) / 16, 0, 1) : 1);
        if (it.k === 'rej') { ctx.fillStyle = col(PLATE, fade); ctx.fillRect(p[0] - h, p[1] - h, h * 2, h * 2); ctx.lineWidth = 1.1; ctx.strokeStyle = col(RED, fade); ctx.strokeRect(p[0] - h, p[1] - h, h * 2, h * 2); }
        else { ctx.fillStyle = age < 2.2 ? col(GREEN, fade) : col(INK, fade * .82); ctx.fillRect(p[0] - h, p[1] - h, h * 2, h * 2); }
      } }
    // the agents
    { const n = globe.length, rot = simT * .11, cr = Math.cos(rot), sr = Math.sin(rot), ct = Math.cos(.38), st = Math.sin(.38), g = sstep(0, .5, intro);
      const base = clamp(px(.0062), 1, 2.4);
      for (let i = 0; i < n; i++) {
        const q = globe[i], x1 = q[0] * cr + q[2] * sr, z1 = -q[0] * sr + q[2] * cr, y1 = q[1] * ct - z1 * st, z2 = q[1] * st + z1 * ct;
        const d = (z2 + 1) / 2, p = P(x1 * R_GLOBE, y1 * R_GLOBE), rr = base * (.55 + .6 * d);
        ctx.fillStyle = col(INK, (.16 + .7 * d) * (.35 + .65 * e[0]) * g);
        ctx.beginPath(); ctx.arc(p[0], p[1], rr, 0, TAU); ctx.fill();
      } }
    // what the rings just did
    for (const u of pulses) {
      if (u.k === 'rej') { const k = 1 - sstep(T_REJ - .7, T_REJ, u.t); ctx.lineWidth = 2; ctx.strokeStyle = col(RED, .85 * k * (.4 + .6 * e[2])); ring(R_COUNCIL, u.a - .05, u.a + .05); ctx.stroke(); }
      else { const k = 1 - u.t / .7, wide = u.k === 'cross' ? .085 : .05; ctx.lineWidth = (u.k === 'cross' ? 3.2 : 2) * sw; ctx.strokeStyle = col(GREEN, k * (.35 + .65 * (u.k === 'cross' ? e[3] : e[4]))); ring(u.r, u.a - wide, u.a + wide); ctx.stroke(); }
    }
    // proposals, rejections, actions
    const d0 = clamp(px(.011), 2.6, 5.2);
    for (const p of parts) {
      const q = P(Math.cos(p.a) * p.r, Math.sin(p.a) * p.r), x = q[0], y = q[1];
      if (p.st === 0 || p.st === 1) {
        const a = (.4 + .6 * Math.max(e[1], e[2])) * sstep(0, .05, p.r - R_GLOBE), grown = p.st === 1 ? 1 + .35 * Math.sin(Math.min(1, p.t / T_CHECK) * Math.PI) : 1;
        if (p.st === 0) { const t = P(Math.cos(p.a) * (p.r - .035), Math.sin(p.a) * (p.r - .035)); ctx.lineWidth = 1; ctx.strokeStyle = col(INK, .28 * a); ctx.beginPath(); ctx.moveTo(t[0], t[1]); ctx.lineTo(x, y); ctx.stroke(); }
        ctx.fillStyle = col(PAPER, a); ctx.lineWidth = 1.4; ctx.strokeStyle = col(INK, a); ctx.beginPath(); ctx.arc(x, y, d0 * grown, 0, TAU); ctx.fill(); ctx.stroke();
      } else if (p.st === 2) {
        const a = (.45 + .55 * e[2]) * (1 - sstep(T_REJ - .7, T_REJ, p.t)), s = d0 * .52;
        // logged: a dashed line from the rejection to its own entry in the record
        { const j = chain.indexOf(p.rec), k = sstep(0, .45, p.t) * (1 - sstep(1.7, 2.7, p.t)) * sstep(.65, .95, e[5]);  // only where the record is in view (the whole drawing)
          if (j >= 0 && k > .02) { const ra = HEAD - (j ? j - chainSlide : 0) * TAU / SLOTS, to = P(Math.cos(ra) * R_CHAIN, Math.sin(ra) * R_CHAIN), g = sstep(0, .45, p.t);
            ctx.setLineDash([3, 4]); ctx.lineWidth = 1; ctx.strokeStyle = col(RED, .7 * k); ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + (to[0] - x) * g, y + (to[1] - y) * g); ctx.stroke(); ctx.setLineDash([]); } }
        ctx.fillStyle = col(PAPER, a); ctx.lineWidth = 1.5; ctx.strokeStyle = col(RED, a); ctx.beginPath(); ctx.arc(x, y, d0 * 1.12, 0, TAU); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(x - s, y - s); ctx.lineTo(x + s, y + s); ctx.moveTo(x + s, y - s); ctx.lineTo(x - s, y + s); ctx.stroke();
      } else if (p.st === 3) {
        ctx.fillStyle = col(GREEN, .5 + .5 * e[3]); ctx.beginPath(); ctx.arc(x, y, d0 * .95, 0, TAU); ctx.fill();
      } else {
        const a = p.st === 4 ? .45 + .55 * e[4] : .4 + .6 * e[5], h = d0 * .92;
        if (p.st === 4) { const b0 = P(Math.cos(p.a) * R_BOUND, Math.sin(p.a) * R_BOUND); ctx.lineWidth = 1.25 * sw; ctx.strokeStyle = col(GREEN, .55 * a); ctx.beginPath(); ctx.moveTo(b0[0], b0[1]); ctx.lineTo(x, y); ctx.stroke(); }
        ctx.fillStyle = col(GREEN, a); ctx.fillRect(x - h, y - h, h * 2, h * 2);
      }
    }
    // the words on the drawing: each ring's number where the view's own radius crosses it, its name when the view is near
    if (fontsOk) {
      const A = cam.a * DEG, ca = Math.cos(A), sa = Math.sin(A), near = sstep(1.45, 1.8, cam.z), side = sstep(.06, .3, Math.abs(ca)), g = sstep(.75, 1, intro);
      ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
      const boxes = [];  // where the rings' words stand: the rejection's words keep clear of them
      const label = (r, num, name, c, a, own) => {
        if (a <= .02) return;
        const q = P(ca * r, sa * r); if (q[1] < 10 || q[1] > H - 10) return;
        ctx.font = F_NUM(); const wn = num ? ctx.measureText(num).width : 0;
        const shown = num ? near * (lite ? sstep(.5, .8, own) : 1) : 1; if (num && shown < .02 && px(.065) < 12) return;  // a small plate, the whole drawing: the rings stand too close for their numbers
        ctx.font = F_LAB(); const wl = name && shown > .02 ? ctx.measureText(name).width : 0, gap = wn && wl ? 7 : 0;
        const w = wn + (gap + wl) * shown, hgt = 17; let x0 = q[0] + lerp(-w / 2, 9, side);
        if (x0 + w > W - 6) x0 = side > .5 ? q[0] - 9 - w : W - 6 - w;  // no room on the right: the words stand left of the ring's crossing
        if (x0 + w > W - 6 || x0 < 6) return;
        ctx.fillStyle = col(r < R_BOUND ? PAPER : PLATE, .9 * a); ctx.fillRect(x0 - 5, q[1] - hgt / 2, w + 10, hgt);
        boxes.push([x0 - 5, q[1] - hgt / 2, w + 10, hgt]);
        if (num) { ctx.font = F_NUM(); ctx.fillStyle = col(INK, .78 * a); ctx.fillText(num, x0, q[1] + .5); }
        if (wl) { ctx.font = F_LAB(); ctx.fillStyle = col(c, shown * a); ctx.fillText(name, x0 + wn + gap, q[1] + .5); }
      };
      RINGS.forEach((r, k) => { const own = e[k < 3 ? 1 : k === 3 ? 2 : 4]; label(r, '0' + (k + 1), NAMES[k], INK, g * clamp(.72 + own * .3, 0, 1), own); });  // .72 at the least: the words stay readable (AA) where they are shown
      label(R_BOUND, '', 'Boundary', GREEN_T, g * sstep(.3, .6, e[3]) * Math.max(near, sstep(.8, 1, e[3])));
      // the newest rejection in view, named (the Council's step)
      { const a = g * near * sstep(.8, 1, e[2]), t = 'Rejected, logged'; let pick = null; ctx.font = F_LAB(); const w = ctx.measureText(t).width;
        const clear = (q) => !boxes.some(b => q[0] + 8 < b[0] + b[2] + 6 && q[0] + 18 + w > b[0] - 6 && q[1] - 9 < b[1] + b[3] + 4 && q[1] + 9 > b[1] - 4);
        if (a > .02) for (const p of parts) { if (p.st !== 2 || p.t > T_REJ - .9) continue; const q = P(Math.cos(p.a) * p.r, Math.sin(p.a) * p.r); if (q[0] > 30 && q[0] < W - w - 24 && q[1] > 24 && q[1] < H - 24 && clear(q) && (!pick || p.t < pick.p.t)) pick = { p, q }; }
        if (pick) { const k = a * sstep(0, .3, pick.p.t), x0 = pick.q[0] + 13;
          ctx.fillStyle = col(PAPER, .9 * k); ctx.fillRect(x0 - 5, pick.q[1] - 8.5, w + 10, 17); ctx.fillStyle = col(RED, k); ctx.fillText(t, x0, pick.q[1] + .5); } }
      // the record's head, named when the whole drawing is in view
      const far = 1 - sstep(1.02, 1.25, cam.z), hp = P(Math.cos(HEAD) * R_CHAIN, Math.sin(HEAD) * R_CHAIN);
      if (far * g > .02 && e[5] > .5) {
        const a = far * g * sstep(.5, .95, e[5]), tx = Math.min(W - 12, hp[0] + 44), ty = Math.max(20, hp[1] - 30);
        ctx.lineWidth = 1; ctx.strokeStyle = col(INK, .45 * a); ctx.beginPath(); ctx.moveTo(hp[0] + 5, hp[1] - 5); ctx.lineTo(tx - 22, ty + 10); ctx.stroke();
        ctx.font = F_LAB(); ctx.textAlign = 'right'; ctx.fillStyle = col(INK, a); ctx.fillText('Record', tx, ty); ctx.textAlign = 'left';
      }
    }
  }

  // ---- running
  let visible = false, paused = false, raf = 0, last = 0;
  const running = () => visible && !paused && !reduceMQ.matches && !document.hidden;
  function frame(now) {
    raf = 0;
    const dt = last ? Math.min(.05, (now - last) / 1000) : 0; last = now;
    const still = reduceMQ.matches || paused, target = viewAt(still ? clamp(Math.round(pos), 0, N - 1) : pos);
    if (!cam || still) cam = target;
    else { const k = 1 - Math.exp(-dt * 9); cam.x += (target.x - cam.x) * k; cam.y += (target.y - cam.y) * k; cam.z += (target.z - cam.z) * k; cam.a += (target.a - cam.a) * k; cam.e = cam.e.map((v, i) => v + (target.e[i] - v) * k); }
    const moving = Math.abs(target.x - cam.x) + Math.abs(target.y - cam.y) + Math.abs(target.z - cam.z) * .5 + Math.abs(target.a - cam.a) * .01 > .0015;
    const run = running();
    if (run) { step(dt); if (seen && intro < 1) intro = Math.min(1, intro + dt / 1.6); }
    else if (seen && intro < 1) intro = 1;
    plate.classList.toggle('is-near', cam.z > 1.35);
    draw();
    if (run || moving) raf = requestAnimationFrame(frame); else last = 0;
  }
  const kick = () => { if (!raf && visible) raf = requestAnimationFrame(frame); };
  function size() {
    const r = plate.getBoundingClientRect(); if (r.width < 8 || r.height < 8) return;
    W = Math.round(r.width); H = Math.round(r.height); dpr = Math.min(2, window.devicePixelRatio || 1);
    const was = lite; lite = W < 480; if (was !== lite || !globe.length) buildGlobe();
    cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); S = Math.min(W, H) / 2 / R_FIT;
    kick();
  }

  // ---- the page around the drawing
  const steps = N - 1;
  pin.style.setProperty('--sec-steps', String(steps));
  pin.classList.add('is-live');
  // side by side and pinned, each step's line is a button that scrolls the page to its step; stacked or unpinned the
  // lines are plain headings (one step shows at a time there, or all of them are open)
  const lines = items.map((li, k) => {
    const t = li.querySelector('.sec-t'); if (!t) return null;
    const b = document.createElement('button'); b.type = 'button'; b.className = t.className; b.textContent = t.textContent; b.setAttribute('aria-expanded', String(k === 0));
    b.addEventListener('click', () => {
      const top = parseFloat(getComputedStyle(stage).top) || 0, travel = pin.offsetHeight - stage.offsetHeight;
      const y = pin.getBoundingClientRect().top + window.scrollY - top + travel * (k / steps) + (k === steps ? 0 : 2);
      window.scrollTo({ top: y, behavior: reduceMQ.matches ? 'auto' : 'smooth' });
    });
    return { t, b };
  });
  const setLines = (buttons) => lines.forEach(l => { if (!l) return; const from = buttons ? l.t : l.b, to = buttons ? l.b : l.t; if (from.isConnected) { const had = document.activeElement === from; from.replaceWith(to); if (had && buttons) to.focus(); } });
  const title = pin.querySelector('.sec-copy .ch-title'), copy = pin.querySelector('.sec-copy');
  if (title && copy && window.matchMedia) {  // stacked layouts (home.css): the headline goes above the pinned stage and scrolls away before it pins
    const mq = window.matchMedia('(max-width: 960.98px), (max-aspect-ratio: 23/20)'), head = document.createElement('div');
    head.className = 'container sec-lead';
    const place = () => { if (mq.matches) { if (!head.isConnected) (pin.closest('.container') || pin).before(head); head.append(title); } else { copy.prepend(title); head.remove(); } fit(); };
    place(); if (mq.addEventListener) mq.addEventListener('change', place);
  }
  /* the pinned stage has to hold its tallest step. A window too short for that (a small phone, a phone on its side, a
     low laptop window at a large text size) gets the section unpinned: every step open, the drawing whole. */
  function fit() {
    const fig = pin.querySelector('.sec-fig'); if (!fig || !copy) return;
    pin.classList.remove('is-flat'); pin.classList.add('is-measuring'); copy.style.minHeight = '';
    const cs = getComputedStyle(stage), room = stage.clientHeight - (parseFloat(cs.paddingTop) || 0) - (parseFloat(cs.paddingBottom) || 0);
    const ps = items.map(li => { const p = li.querySelector('p'); return p ? p.offsetHeight + (parseFloat(getComputedStyle(p).marginTop) || 0) : 0; }), lis = items.map(li => li.offsetHeight), sum = (a) => a.reduce((x, y) => x + y, 0);
    const stacked = cs.display === 'flex', tall = copy.offsetHeight - sum(ps) + Math.max.apply(null, ps);  // the copy with its longest step open
    const need = stacked ? fig.offsetHeight + (parseFloat(getComputedStyle(copy).marginTop) || 0) + Math.max.apply(null, lis) : Math.max(fig.offsetHeight, tall);
    pin.classList.remove('is-measuring');
    const was = flat; flat = need > room + 1; pin.classList.toggle('is-flat', flat);
    setLines(!flat && !stacked);
    if (!flat && !stacked) copy.style.minHeight = Math.ceil(tall) + 'px';  // side by side: the copy keeps one height, so the headline holds its place as the steps open and close
    if (was !== flat) cur = -1;
    readScroll(); kick();
  }
  let fitting = 0;
  window.addEventListener('resize', () => { if (!fitting) fitting = requestAnimationFrame(() => { fitting = 0; fit(); }); });
  const motion = pin.querySelector('[data-boundary-motion]');
  if (motion) {
    const show = () => { motion.hidden = reduceMQ.matches; };
    show(); if (reduceMQ.addEventListener) reduceMQ.addEventListener('change', () => { show(); last = 0; kick(); });
    motion.addEventListener('click', () => { paused = !paused; motion.textContent = paused ? 'Resume motion' : 'Pause motion'; motion.setAttribute('aria-pressed', String(paused)); last = 0; kick(); });
  }
  // a warm start: the drawing opens mid-flow, with a record already written
  size(); for (let i = 0; i < 44 * 30; i++) step(1 / 30); pulses.length = 0;
  readScroll(); cam = viewAt(pos);
  new IntersectionObserver((es) => { visible = es[es.length - 1].isIntersecting; if (visible) { seen = true; last = 0; readScroll(); kick(); } }, { rootMargin: '10% 0px' }).observe(plate);
  if (window.ResizeObserver) new ResizeObserver(size).observe(plate); else window.addEventListener('resize', size);
  window.addEventListener('scroll', () => { readScroll(); kick(); }, { passive: true });
  document.addEventListener('visibilitychange', () => { last = 0; kick(); });
  const fonts = document.fonts, ready = () => { fontsOk = true; fit(); };
  if (fonts && fonts.load) Promise.all([fonts.load(F_NUM()), fonts.load(F_LAB()), fonts.ready]).then(ready, ready); else fontsOk = true;
  window.OXA = window.OXA || {};
  window.OXA.boundary = { get step() { return cur; }, get pos() { return pos; }, get running() { return running(); }, get records() { return chain.length; }, get flat() { return flat; } };
})();
