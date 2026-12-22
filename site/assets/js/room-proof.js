/* OpenEXA Proof: the evidence room, live. The hall's brass wall (the Home's, world.js) is the record: ten bays, ten
   sessions, an opening in each where the light of that session stands. Below the rail it is ten glass blocks, one per
   basis point; it passes the rail, the floor of the record, and goes on without an end, because the value above the
   floor is not published. One data set, drawn once: the page's own chart (proof.js) keeps the labels, the NAV trace, the
   days, the checks and the choosing, and its blocks step aside while the room draws (room-proof.css). Then the reader's
   scroll takes the camera along the wall: the three documents kept for every session, the chosen day's row lit across
   them; and the cost index as two towers of a hundred courses.
   The page lays the picture out: every station reads the page's boxes (the lanes, the sheets, the bars) and the room
   stands its things exactly there, on every window, phone and desktop alike (frameOf). The camera is square to the wall
   and its frustum is cut to the screen, so the plane of the things never moves under their labels; the drift and the
   pointer move only what stands before and behind it.
   The wall is modelled and its light baked in Blender (tools/blender/room_proof.py -> assets/room-proof/); three r181
   is the vendored copy the Home uses, asked for only after the page's load. Every address is resolved from the page
   (the deployed copy serves this script from /assets/v/<hash>/js/). No frame is drawn while the stage is off screen or
   the tab is hidden. Reduced motion: no camera travel and no clock, one still per station, crossfaded. Without WebGL
   the page lets go of its pinned height and reads as ordinary sections (.is-off).
   The stage is armed by the guard in turn.js (it takes .is-off off before the first frame) and let go through it, for
   good: where the guard has not armed it, this script does nothing and the page is the ordinary one. */
const host = document.querySelector('[data-room="proof"]');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const ease5 = (x) => { x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const at = (p) => new URL(p, document.baseURI).href;

// the film's colours (world.js)
const C = { green: '#4FCB93', hot: '#7BE3B4', paper: '#F5F2EC', ink: '#0E1512' };
// the wall, as tools/blender/room_proof.py builds it: a bay's width, half the opening, how deep it stands, the rail, the opening's top
const P = 1.5, SW = 0.27, DEPTH = 0.42, LINE = 3.4, STOP = 6.3;
const LAST = 2, SMAX = 2.4;             // stations: 0 the record, 1 the documents, 2 the cost; it holds to 2.4, then the stage lets go and the page below follows (evidence.html's data-scene-at are station / SMAX)

// ---------------------------------------------------------------- the page's own record, read as proof.js reads it
function readRecord() {
  try {
    const rec = JSON.parse(document.getElementById('oxa-sessions').textContent), floor = Number(rec.floor);
    const raw = Array.isArray(rec.sessions) ? rec.sessions.filter((s) => s && typeof s === 'object') : [];
    if (!raw.length || !(floor > 0)) return null;
    const str = (v) => (v == null ? '' : String(v)).trim();
    const per = floor <= 20 ? 1 : Math.ceil(floor / 10), nb = Math.ceil(floor / per);
    const sessions = raw.map((s, i) => {
      const regime = str(s.regime), r = regime.toLowerCase(), m = /^(>=|≥|>)?\s*(\d+(?:\.\d+)?)$/.exec(str(s.value));
      const bound = m ? m[1] || '' : '', amount = m ? Number(m[2]) : NaN, above = !!m && (bound === '>' ? amount >= floor : amount > floor);
      const conf = str(s.confirmation), status = str(s.status);
      return { day: str(s.day) || 'Session ' + (i + 1), regime: regime || 'Not stated', side: r.startsWith('prem') ? 1 : r.startsWith('disc') ? -1 : 0, above,
        filled: above ? nb : Number.isFinite(amount) ? clamp(Math.floor(amount / per), 0, nb) : 0, confirmation: conf || 'Not stated', status: status || 'Not stated',
        ok: /confirm/i.test(conf) && !/pending|awaiting|unconfirm|^not\b/i.test(conf) && /^settled$/i.test(status) };
    });
    return { sessions, floor, nb, unit: str(rec.unit) || 'bps', lifecycle: str(rec.lifecycle) };
  } catch (e) { return null; }
}
// the cost index: the weights of the two bars, as proof.js plans them (a run that is gone takes the components it spans)
function readCost() {
  const fig = document.querySelector('[data-cost]'); if (!fig) return null;
  const bars = Array.from(fig.querySelectorAll('.cost-bar')).map((b) => Array.from(b.children).filter((e) => e.tagName === 'I'));
  const w = (el) => parseFloat(el.style.getPropertyValue('--w'));
  if (bars.length !== 2) return null;
  const base = bars[0].map(w), keep = [];
  for (const run of bars[1]) {
    if (run.classList.contains('cost-gone')) { let left = w(run); while (left > 0.01 && keep.length < base.length) { left -= base[keep.length]; keep.push(0); } if (Math.abs(left) > 0.01) return null; }
    else keep.push(w(run));
  }
  if (!base.length || keep.length !== base.length || base.some((v) => !(v > 0)) || Math.abs(base.reduce((a, b) => a + b, 0) - 100) > 0.01 || keep.some((v, i) => v > base[i] + 0.01)) return null;
  return { base: base.map(Math.round), keep };
}

// ---------------------------------------------------------------- the page around the picture (runs at once: the words never wait for the room)
const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
let stage, parts = [], motionBtn, chart, liveS = null, CH = 1, CW = 1;
const pinned = () => !host.classList.contains('is-off') && getComputedStyle(stage).position === 'sticky';
function scrollV() { const r = host.getBoundingClientRect(), span = r.height - CH; return span > 0 ? clamp(-r.top / span) * SMAX : 0; }
// the scroll as the room reads it: each station holds for half of its stretch, and a reader who stops between two is
// carried to the nearer one (the page's own scroll is not touched)
function journey(v, still) { const i = Math.min(Math.floor(v), LAST), t = i === LAST ? 0 : clamp((v - i - 0.27) / 0.46); return i + (still ? Math.round(t) : t); }
// words leave before the camera travels and come when it has nearly arrived: two parts are never on screen together
function updateDom(sv) {
  const reduced = mqReduce.matches;
  parts.forEach((p) => {
    const d = p.at === LAST ? Math.min(sv - LAST, 0) : sv - p.at, a = Math.abs(d);
    const o = reduced ? (a < 0.5 ? 1 : 0) : 1 - sstep(0.05, 0.24, a), y = reduced || !o ? 0 : -d * 110;
    if (o !== p.o) { p.o = o; p.el.style.opacity = o === 1 ? '' : o.toFixed(3); p.el.style.clipPath = o ? 'none' : 'inset(0 0 100% 0)'; }   // a clip, never visibility: the words stay in the reading order and in the Tab order
    if (y !== p.y) { p.y = y; p.el.style.transform = y ? `translate3d(0,${y.toFixed(1)}px,0)` : 'none'; }
    const here = o > 0.5; if (p.here !== here) { p.here = here; p.el.classList.toggle('is-here', here); }
  });
  const st = clamp(Math.round(sv), 0, LAST);
  if (host.dataset.at !== String(st)) host.dataset.at = st;          // the station whose words are on screen
}
function setUp() {
  stage = host.querySelector('.rp-stage');
  const q = (s) => host.querySelector(s);
  parts = [[q('#performance .hero-copy'), 0], [q('#performance .pf-record'), 0], [q('#verification > .container'), 1], [q('#economics > .container'), 2]]
    .filter((p) => p[0]).map((p) => ({ el: p[0], at: p[1], here: null, y: 0 }));
  motionBtn = q('.rp-motion'); chart = q('[data-proof-chart]');
  const dark = (on) => { host.classList.toggle('is-dark', on); host.querySelectorAll('#verification, #economics').forEach((s) => s.classList.toggle('is-dark', on)); };
  let wasPinned = null, raf = 0;
  const frame = () => {
    raf = 0;
    const pin = pinned();
    if (pin !== wasPinned) {                                      // the pinned room is dark throughout; let go, the sections are the page's own again
      wasPinned = pin; dark(pin);
      if (!pin) parts.forEach((p) => { ['opacity', 'clipPath', 'transform'].forEach((k) => { p.el.style[k] = ''; }); p.el.classList.remove('is-here'); p.here = null; });
      host.classList.toggle('is-pinned', pin);
      // site.js measures the page's bands and chapters again, and lands a linked address again (its own event for a
      // page that has changed under it; a resize would make it hold the old reading place for a second and undo a landing)
      setTimeout(() => document.dispatchEvent(new CustomEvent('oxa:loaded')), 0);
    }
    CW = stage.clientWidth || innerWidth; CH = stage.clientHeight || innerHeight;
    if (pin && liveS == null) updateDom(Math.round(journey(scrollV(), true)));   // until the room draws: a cut between stations
  };
  const ask = () => { if (!raf) raf = requestAnimationFrame(frame); };
  addEventListener('scroll', ask, guard.onP); addEventListener('resize', ask, guard.onP);
  guard.watch(new MutationObserver(ask), host, { attributes: true, attributeFilter: ['class'] });
  // let go for good: the sections are the page's own again at once (and the guard ends every listener here)
  host.addEventListener('room:off', () => { cancelAnimationFrame(raf); frame(); if (stop) stop(); });
  frame();
  // keyboard focus on a part that is not on screen brings its station (the parts keep their order for a screen reader)
  host.addEventListener('focusin', (e) => {
    if (!pinned() || !e.target.matches(':focus-visible')) return;
    const p = parts.find((x) => x.el.contains(e.target)); if (!p || p.here) return;
    const r = host.getBoundingClientRect(), span = r.height - CH;
    scrollTo({ top: scrollY + r.top + span * p.at / SMAX, behavior: 'auto' });
  }, guard.on);
}

const PARTS = '.hero-copy, .pf-record, #verification > .container, #economics > .container';
const guard = window.OXA && window.OXA.room;
let stop = null;                                                   // ends the room's loop, its listeners and its graphics context
// the part a reader is at, by the share of the room scrolled by: the first whose stay (updateDom) is not over
const partAt = (share) => (parts.find((p) => share * SMAX < p.at + 0.5) || parts[parts.length - 1] || {}).el;
if (host && guard && guard.host === host && guard.hold(PARTS + ', .rp-cv', partAt)) {
  setUp();
  // the room: asked for only after the page's load and its first paint, then in an idle moment (as the Home does)
  const quit = guard.off;
  let asked = false;
  const load = () => {
    if (asked || host.classList.contains('is-off')) return; asked = true;
    import(at('assets/vendor/three/three.core.min.js')).then(() => new Promise((r) => setTimeout(r, 0))).then(() => import(at('assets/vendor/three/three.module.min.js')))
      .then((T) => boot(T)).catch(quit);
    guard.due(9000);                                               // nine seconds to be live, as long again to have drawn
  };
  const idle = () => (window.requestIdleCallback ? requestIdleCallback(() => load(), { timeout: 1500 }) : setTimeout(load, 200));
  let n = 0; const ready = () => { if (++n === 2) setTimeout(idle, 350); };
  if (document.readyState === 'complete') ready(); else addEventListener('load', ready, { once: true });
  if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
    const po = new PerformanceObserver((l) => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); ready(); } });
    po.observe({ type: 'paint', buffered: true });
  } else ready();
  setTimeout(load, 6000);
}

const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;

async function boot(THREE) {
  const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const canvas = host.querySelector('.rp-cv');
  const off = guard.off;
  if (host.classList.contains('is-off')) return;                  // let go before the room arrived: it stays the ordinary page
  if (!stage || !canvas) return off();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  renderer.debug.checkShaderErrors = !!window.__rpDebug;        // no synchronous link-status queries in production
  await slice();
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  let reduced = mqReduce.matches;
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the develop pass writes display values itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 1);
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const rec = readRecord(), cost = readCost();
  if (!rec) return off();                                        // no record that can be read: the page as it is written
  const N = rec.sessions.length, NB = rec.nb;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(50, 1.6, 0.5, 200);
  camera.matrixAutoUpdate = false;
  // read by every material: uSX the wall's scale across (the lanes' pitch over a bay), uSel how lit each session is, uTurn -1 for what stands in the floor
  const lit = new Float32Array(20).fill(1);
  const G = { uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uSX: { value: 1 }, uSel: { value: lit }, uN: { value: N }, uG: { value: lin(C.green) }, uOpen: { value: 1 } };
  const u = (o) => Object.assign({}, G, o);
  const GREEN = lin(C.green), HOT = lin(C.hot), PAPER = lin(C.paper);
  let dirty = true, rouse = () => {};
  const ask = () => { dirty = true; rouse(); };   // the picture has changed: a frame is owed
  // every thing is drawn twice: as it stands, and turned over in the floor
  const both = (geo, mat, order = 0) => [1, -1].map((m) => {
    const mt = mat(m), q = new THREE.Mesh(geo, mt); q.scale.y = m; q.updateMatrix(); q.matrixAutoUpdate = false; q.frustumCulled = false; q.renderOrder = order + (m < 0 ? -10 : 0); scene.add(q); return q;
  });
  const LANE = /* glsl */`uniform float uSX, uSel[20], uN; float laneOf(float x){ return floor(x / (${P.toFixed(1)} * uSX) + uN * 0.5); } float selAt(float x){ float l = laneOf(x); return l < 0.0 || l >= uN ? 1.0 : uSel[int(l)]; }`;

  // ---------------------------------------------------------------- the wall (Blender: geometry and its three lights): a bay with an opening for each session, plain bays on both sides
  const wallU = u({ tLM: { value: null }, uHas: { value: 0 }, uWash: { value: 1 }, uTrough: { value: 1 }, uShade: { value: [new THREE.Vector4(), new THREE.Vector4(), new THREE.Vector4()] }, uShadeK: { value: 0 } });
  const wallMat = (m) => new THREE.ShaderMaterial({
    uniforms: wallU, side: THREE.DoubleSide, defines: { TURN: m.toFixed(1) },
    vertexShader: /* glsl */`attribute float aMat, aBay, aSlot; uniform float uSX; varying vec3 vW, vN; varying vec2 vUv; varying float vMat, vSlot, vCheek;
      void main(){ vUv = vec2((uv.x + (aSlot > 0.5 ? 0.0 : 1.0)) * 0.5, uv.y); vMat = aMat; vSlot = aSlot; vN = normal;
        vCheek = step(position.z, 0.05) * step(0.5, abs(normal.x)) * aSlot; vec4 w = modelMatrix * vec4((position.x + aBay) * uSX, position.y, position.z < 0.0 ? position.z * 0.5 : position.z, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uWash, uTrough, uOpen, uShadeK; uniform vec3 uCam, uG; uniform vec4 uShade[3]; varying vec3 vW, vN; varying vec2 vUv; varying float vMat, vSlot, vCheek; ${HASH} ${LANE}
      void main(){
        vec3 N = normalize(vN), aN = abs(N); vec3 p = vec3(vW.x, abs(vW.y), vW.z);
        vec3 L = pow(texture2D(tLM, vUv).rgb, vec3(2.2)) * uHas;
        float s = p.x * aN.z + p.z * aN.x + p.z * aN.y;                                                      // brushed along the upright
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 240.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 alb = mix(vec3(0.82, 0.54, 0.19), vec3(0.6, 0.38, 0.13), vMat);
        vec3 warm = vec3(1.0, 0.8, 0.54) * (L.r * uWash + L.b * uTrough);
        float open = L.g * uOpen * selAt(p.x) * step(0.5, vSlot) * mix(1.0, 0.24, vCheek);
        vec3 V = normalize(uCam - vec3(p.x, vW.y, p.z)); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col = (alb * warm + mix(alb, vec3(0.62), 0.55) * uG * open * 1.5) * (0.66 + 0.6 * brush + sheen * 0.8);
        for (int i = 0; i < 3; i++) { vec4 q = uShade[i]; vec2 d = abs(p.xy - q.xy) - q.zw; float o = length(max(d, 0.0)); col *= 1.0 - uShadeK * 0.72 * (1.0 - smoothstep(0.0, 0.7, o)); }   // what hangs before the wall shades it
        gl_FragColor = vec4(col, 1.0);
      }`,
  });
  let wallGeo = [];
  const walls = fetch(at('assets/room-proof/bays.bin')).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject())).then((buf) => {
    const f = new Float32Array(buf); let o = 2;
    wallGeo = [f[0], f[1]].map((n, slot) => {
      const pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
      for (let i = 0; i < n; i++, o += 6) { pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([f[o + 3], f[o + 4]], i * 2); mt[i] = f[o + 5]; }
      const geo = new THREE.InstancedBufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1));
      geo.computeVertexNormals();
      const max = slot ? 160 : N; geo.setAttribute('aBay', new THREE.InstancedBufferAttribute(new Float32Array(max), 1)); geo.setAttribute('aSlot', new THREE.InstancedBufferAttribute(new Float32Array(max).fill(slot ? 0 : 1), 1));
      geo.instanceCount = 0; both(geo, wallMat); return geo;
    });
    ask();
  }).catch(off);                                                 // no wall, no room: the page stays the ordinary one
  const lightmap = new Promise((res) => new THREE.TextureLoader().load(at('assets/room-proof/room-bays.webp'), (t) => { t.colorSpace = THREE.NoColorSpace; t.anisotropy = 8; wallU.tLM.value = t; wallU.uHas.value = 1; ask(); res(); }, undefined, res));
  // which bays stand where: the record's in the middle, plain ones from well left of the first to the end of the last picture
  const setBays = (x0, x1) => {
    if (!wallGeo.length) return;
    const sl = wallGeo[0].attributes.aBay, pl = wallGeo[1].attributes.aBay, a = Math.floor(x0 / (P * G.uSX.value) + N / 2), b = Math.ceil(x1 / (P * G.uSX.value) + N / 2); let n = 0;
    for (let i = 0; i < N; i++) sl.array[i] = (i - (N - 1) / 2) * P;
    for (let i = a; i <= b && n < pl.array.length; i++) if (G.uOpen.value < 0.01 || i < 0 || i >= N) pl.array[n++] = (i - (N - 1) / 2) * P;
    wallGeo[0].instanceCount = G.uOpen.value < 0.01 ? 0 : N; wallGeo[1].instanceCount = n; sl.needsUpdate = pl.needsUpdate = true;
  };
  await slice();

  // ---------------------------------------------------------------- the light of a session: ten blocks of glass to the rail, and what goes on above it
  const beamU = u({ uPulse: { value: new THREE.Vector2(-9, 0) }, uBorn: { value: 99 }, uFill: { value: new Float32Array(20).fill(NB) }, uAbove: { value: new Float32Array(20).fill(1) }, uNB: { value: NB } });
  rec.sessions.forEach((s, i) => { if (i < 20) { beamU.uFill.value[i] = s.filled; beamU.uAbove.value[i] = s.above ? 1 : 0; } });
  {
    const pos = [], q = [], ln = [];
    for (let i = 0; i < Math.min(N, 20); i++) for (const [a, b] of [[-1, 0], [1, 0], [1, 1], [-1, 0], [1, 1], [-1, 1]]) { pos.push((i - (N - 1) / 2) * P + a * SW, b * STOP, (-DEPTH + 0.03) / 2); q.push(a, b * STOP / LINE); ln.push(i); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3)); geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(q), 2)); geo.setAttribute('aLane', new THREE.BufferAttribute(new Float32Array(ln), 1));
    both(geo, (m) => new THREE.ShaderMaterial({ uniforms: beamU, side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute float aLane; uniform float uSX; varying vec2 vQ; varying float vL; void main(){ vQ = uv; vL = aLane; gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position.x * uSX, position.yz, 1.0); }`,
      fragmentShader: /* glsl */`
        uniform vec3 uG; uniform vec2 uPulse; uniform float uSel[20], uFill[20], uAbove[20], uNB, uOpen, uTime, uBorn; varying vec2 vQ; varying float vL; ${HASH}
        void main(){
          int l = int(vL + 0.5); float sel = uSel[l], v = vQ.y * uNB, x = abs(vQ.x);                        // v: up the opening, in blocks; the rail is at uNB
          vec3 g0 = uG * vec3(0.62, 0.86, 0.8), g1 = mix(uG, vec3(0.36, 1.0, 0.7), 0.35);
          float b = floor(v), f = fract(v), fw = fwidth(v), jx = fwidth(vQ.x);
          float glass = (smoothstep(0.05, 0.05 + fw * 1.4, f) * smoothstep(0.05, 0.05 + fw * 1.4, 1.0 - f)) * smoothstep(0.0, jx * 1.5, 0.93 - x);
          float inside = 0.74 + 0.2 * f + 0.34 * pow(x, 5.0) + 0.1 * smoothstep(0.2, 0.0, abs(f - 0.86));      // a block of glass: brighter at its cheeks and along its upper edge
          float on = step(b, uFill[l] - 0.5);
          vec3 block = mix(g0, g1, b / max(uNB - 1.0, 1.0)) * (0.42 + 0.5 * b / uNB) * inside * mix(0.12, 1.0, glass) * mix(0.1, 1.0, on);
          float up = v - uNB, haze = exp(-max(up, 0.0) * 0.4) * (1.0 - 0.55 * x * x);                          // above the rail: light, and no end to it
          float drift = 0.9 + 0.1 * sin(v * 2.1 - uTime * 0.9 + vL * 1.7) * sin(v * 0.83 - uTime * 0.6 + vL);
          vec3 over = mix(g1, vec3(0.4, 1.0, 0.72), exp(-max(up, 0.0) * 1.1) * 0.6) * haze * 1.25 * drift * uAbove[l];
          vec3 col = up < 0.0 ? block : over;
          float pass = exp(-abs(up) * 2.6) * uAbove[l];
          col += vec3(0.6, 1.0, 0.8) * pass * 0.62;                                                          // where it passes the rail
          float hit = uPulse.x - (vL == uPulse.y ? 0.0 : 99.0), late = uBorn * 11.0 - vL * 1.6;                // a pulse goes up one session at a time; when the room comes on, up each in turn
          col *= 1.0 + 1.1 * exp(-pow((v - hit) * 0.9, 2.0)) + 1.4 * exp(-pow((v - late) * 0.6, 2.0));
          gl_FragColor = vec4(col * sel * uOpen, 1.0);
        }` }));
  }
  await slice();

  // ---------------------------------------------------------------- lines of light (one draw each way): the rail's, the thread through the documents, the frame a cost leaves
  const barVS = /* glsl */`attribute vec4 aCol; varying vec4 vCol; void main(){ vCol = aCol; gl_Position = projectionMatrix * viewMatrix * modelMatrix * instanceMatrix * vec4(position, 1.0); }`;
  const bars = (n, order) => {
    const geo = new THREE.BoxGeometry(1, 1, 1), col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); geo.setAttribute('aCol', col);
    const mk = (m) => { const q = new THREE.InstancedMesh(geo, new THREE.ShaderMaterial({ vertexShader: barVS, fragmentShader: `varying vec4 vCol; void main(){ gl_FragColor = vec4(vCol.rgb * vCol.a * ${m < 0 ? '0.5' : '1.0'}, 1.0); }`, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, forceSinglePass: true }), n); q.scale.y = m; q.updateMatrix(); q.matrixAutoUpdate = false; q.frustumCulled = false; q.renderOrder = m < 0 ? -5 : order; scene.add(q); return q; };
    const a = mk(1), b = mk(-1); b.instanceMatrix = a.instanceMatrix; const M = a.instanceMatrix.array; M.fill(0);
    return { put(i, x, y, z, sx, sy, sz, c, k) { const o = i * 16; M[o] = Math.abs(sx); M[o + 5] = Math.abs(sy); M[o + 10] = Math.abs(sz); M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; col.array.set([c.x, c.y, c.z, k], i * 4); }, done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; } };
  };
  const line = bars(48, 3), I_THREAD = 1, I_NODE = 5, I_FRAME = 8;

  // ---------------------------------------------------------------- the floor: wet black stone, what stands on it seen in it, the openings' light spilt over it
  const floorU = u({ uMirror: { value: new THREE.Vector2(0.62, 3) }, uSpill: { value: 1 } });
  {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(900, 60), new THREE.ShaderMaterial({ uniforms: floorU, transparent: true, depthWrite: false,
      vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform vec3 uCam, uG; uniform vec2 uMirror; uniform float uOpen, uSpill; varying vec3 vW; ${HASH} ${LANE}
        void main(){
          float z = max(vW.z, 0.0), pitch = ${P.toFixed(1)} * uSX, l = vW.x / pitch + uN * 0.5, c = 0.0;
          for (int i = -2; i <= 2; i++) { float k = floor(l) + float(i); if (k >= 0.0 && k < uN) { float w = 0.2 + 0.16 * z / max(uSX, 0.4); c += uSel[int(k)] * exp(-pow((l - k - 0.5) / w, 2.0)) * 0.2 / w; } }
          vec2 sl = vec2(vW.x / 1.5, vW.z / 1.0), fs = fwidth(sl), g = abs(fract(sl + 0.5) - 0.5) / fs; float joint = (1.0 - min(min(g.x, g.y), 1.0)) * (1.0 - smoothstep(0.15, 0.5, max(fs.x, fs.y)));   // laid in slabs
          vec3 col = vec3(0.0035, 0.0046, 0.004) + uG * c * uOpen * uSpill * 0.16 * exp(-z * 0.55) + vec3(1.0, 0.72, 0.4) * 0.03 * exp(-z * 0.8);
          col *= 1.0 - 0.45 * joint; col *= 0.9 + 0.2 * h11(floor(sl.x + 0.5) * 7.0 + floor(sl.y + 0.5) * 31.0);
          float a = mix(1.0 - uMirror.x, 0.97, smoothstep(0.0, uMirror.y, z));
          gl_FragColor = vec4(col, a);
        }` }));
    m.rotation.x = -Math.PI / 2; m.position.z = 30; m.updateMatrix(); m.matrixAutoUpdate = false; m.updateMatrixWorld(); m.frustumCulled = false; m.renderOrder = -4; scene.add(m);
  }
  await slice();

  // ---------------------------------------------------------------- the three documents of every session: paper under a lamp, ten rows, the chosen day's row lit across all three
  const box1 = new THREE.BoxGeometry(1, 1, 1);
  const sheets = Array.from(host.querySelectorAll('.pf-doc')).slice(0, 3).map((li, i) => {
    const cv = document.createElement('canvas'), tex = new THREE.CanvasTexture(cv); tex.anisotropy = 8; tex.generateMipmaps = true;
    const back = Array.from(li.querySelectorAll('.pf-bk')).length, U = u({ tInk: { value: tex }, uRow: { value: 0.9 }, uRH: { value: 0.037 }, uLift: { value: 0 }, uA: { value: 0 } }), UB = Object.assign({}, U, { uLift: { value: 1 } });
    const mat = (UU) => (m) => new THREE.ShaderMaterial({ uniforms: UU, side: THREE.DoubleSide,
      vertexShader: /* glsl */`varying vec2 vUv; varying vec3 vN; void main(){ vUv = uv; vN = normal; gl_Position = projectionMatrix * viewMatrix * modelMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform sampler2D tInk; uniform vec3 uG; uniform float uRow, uRH, uLift, uA; varying vec2 vUv; varying vec3 vN;
        void main(){
          float front = step(0.5, vN.z), top = step(0.5, vN.y), ink = uLift > 0.5 ? 0.0 : texture2D(tInk, vUv).r;
          vec2 q = vUv - vec2(0.5, 0.86); float lamp = 0.4 + 0.66 * exp(-(q.x * q.x * 0.9 + q.y * q.y * 1.15));      // a lamp over its head
          float d = (1.0 - vUv.y) - uRow, row = smoothstep(uRH * 1.05, uRH * 0.9, abs(d)) * (1.0 - uLift), near = exp(-d * d * 180.0);
          vec3 paper = vec3(1.0, 0.915, 0.78) * lamp;
          paper = mix(paper, uG * 0.95 * (0.6 + 0.4 * lamp), row * 0.62) + uG * near * 0.1 * (1.0 - uLift);                      // the row in hand
          vec3 col = paper * (1.0 - ink * mix(0.82, 0.95, row));
          col = mix(vec3(0.3, 0.25, 0.18) * lamp, col, front) + top * vec3(0.5, 0.42, 0.3);
          if (uLift > 0.5) col *= 0.34;
          gl_FragColor = vec4(col * uA, 1.0);
        }` });
    const leaves = []; for (let k = 0; k <= back; k++) leaves.push(both(box1, mat(k ? UB : U)));
    return { li, i, cv, tex, U, UB, leaves, w: 0, r: null };
  });
  const rowF = (i) => (21 + 9 * i) / 114;                          // the row of session i, down the sheet (proof.js: row k at 33 + 9k of a drawing whose sheet starts at 12)
  function drawSheet(sh, w, h) {                                 // the page's own sheets (the SVG in the list), set at the size they stand at, with each row's day where it can be read
    const k = Math.min(3, (window.devicePixelRatio || 1) * 1.5), W0 = Math.round(w * k), H0 = Math.round(h * k); if (sh.cv.width === W0 && sh.cv.height === H0) return;
    const c = sh.cv.getContext('2d'); sh.cv.width = W0; sh.cv.height = H0; c.fillStyle = '#000'; c.fillRect(0, 0, W0, H0);
    const S = W0 / 88, words = w > 170, Y = (i) => rowF(i) * H0, i = sh.i; c.strokeStyle = c.fillStyle = '#fff'; c.textBaseline = 'middle'; c.lineCap = 'butt';
    const bar = (x0, x1, y, t, a = 1) => { c.globalAlpha = a; c.lineWidth = t * S; c.beginPath(); c.moveTo(x0 * S, y); c.lineTo(x1 * S, y); c.stroke(); c.globalAlpha = 1; };
    const hy = 10.5 / 114 * H0;
    if (i === 1) { bar(words ? 26 : 11, words ? 44 : 30, hy, 1.7); bar(words ? 58 : 50, 77, hy, 1.7); } else { bar(11, 42, hy, 1.7); bar(62, 77, hy, 0.8, 0.6); }
    c.font = `450 ${Math.round(3.5 * S)}px "IBM Plex Sans", sans-serif`;
    if (i === 2) { c.lineWidth = 0.7 * S; c.beginPath(); c.moveTo(12 * S, Y(0)); c.lineTo(12 * S, Y(N - 1)); c.stroke(); }
    rec.sessions.forEach((s, r) => {
      if (r > 9) return; const y = Y(r), v = (n) => ((r * 37 + i * 13 + n * 17) % 10);
      if (words) c.fillText(s.day, (i === 2 ? 18 : 9) * S, y + 0.2 * S);
      const x0 = words ? (i === 2 ? 34 : 26) : i === 2 ? 20 : 11;
      if (i === 0) { if (words) bar(x0, x0 + 20 + v(1), y, 1.1, 0.5); else { bar(11, 26, y, 1.2, 0.6); bar(34, 54 + v(1), y, 1.2, 0.6); }
        if (s.ok) { c.lineWidth = 1.3 * S; c.lineJoin = 'round'; c.beginPath(); c.moveTo(72 * S, y); c.lineTo(74 * S, y + 2 * S); c.lineTo(78 * S, y - 2.2 * S); c.stroke(); } }
      else if (i === 1) { const m = words ? 50 : 44; bar(x0, x0 + 13 + v(1) * 0.6, y, 1.1, 0.5); bar(m - 2.6, m + 2.6, y - 1.1 * S, 0.9); bar(m - 2.6, m + 2.6, y + 1.1 * S, 0.9); bar(words ? 58 : 52, (words ? 70 : 66) + v(1) * 0.6, y, 1.1, 0.5); }
      else { c.fillRect(9.6 * S, y - 2.4 * S, 4.8 * S, 4.8 * S); bar(x0, 62 + v(1) + v(2) * 0.6, y, 1.1, 0.5); }
    });
    sh.tex.dispose(); sh.tex.needsUpdate = true;
  }
  await slice();

  // ---------------------------------------------------------------- the cost index: two towers of a hundred courses, one a point. The second stands whole as the station comes, then its costs go
  const TONES = ['#D2A04A', '#8F6A33', '#EADFC8', '#CDBB8E'].map((h) => lin(h));
  const NC = cost ? cost.base.length : 0, blocks = [];
  if (cost) for (let t = 0; t < 2; t++) cost.base.forEach((n, r) => {
    const U = u({ uCol: { value: TONES[r % 4] }, uCount: { value: n }, uEdge: { value: 0 }, uA: { value: 0 }, uH: { value: new THREE.Vector2(0, 1) } });
    blocks.push({ t, r, n, U, m: both(box1, (m) => new THREE.ShaderMaterial({ uniforms: U, side: THREE.DoubleSide,
      vertexShader: /* glsl */`varying vec3 vL, vN, vW; void main(){ vL = position + 0.5; vN = normal; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform vec3 uCol, uG, uCam; uniform vec2 uH; uniform float uCount, uEdge, uA; varying vec3 vL, vN, vW; ${HASH}
        void main(){
          vec3 aN = abs(vN); float c = vL.y * uCount, f = fract(c), fw = fwidth(c), side = aN.x > 0.5 ? vL.z : vL.x;
          float joint = 1.0 - (smoothstep(0.0, 0.16 + fw, f) * smoothstep(0.0, 0.1 + fw, 1.0 - f)); joint *= 1.0 - smoothstep(0.35, 0.9, fw);
          float brush = 0.86 + 0.28 * h11(floor(vW.x * 160.0 + vW.z * 90.0) + floor(c) * 3.0), y = clamp((abs(vW.y) - uH.x) / uH.y, 0.0, 1.0);
          float lamp = 0.74 + 0.38 * y * y, face = aN.z > 0.5 ? 1.0 : aN.x > 0.5 ? 0.3 : 1.7;
          float cheek = aN.z > 0.5 ? 0.78 + 0.3 * smoothstep(0.0, 0.5, 1.0 - abs(side - 0.5) * 2.0) : 1.0;
          vec3 col = uCol * lamp * face * cheek * brush * (1.0 - 0.5 * joint) * 0.86;
          col += uG * uEdge * (exp(-(1.0 - vL.y) * uCount * 0.7) * 1.6 + step(0.5, vN.y) * 1.2);               // the edge the costs leave by
          gl_FragColor = vec4(col * uA, 1.0);
        }` })) });
  });
  const costNow = { total: 100, whole: 100, open: 0, kept: cost ? cost.keep.reduce((a, k) => a + Math.floor(k), 0) : 0, gone: cost ? cost.keep.filter((k) => !(k > 0)).length : 0 };
  await slice();

  // dust in the light (one draw)
  const dustU = u({ uPx: { value: 900 } });
  { const n = phone ? 160 : 420, rnd = rng(77), pos = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const pts = new THREE.Points(geo, new THREE.ShaderMaterial({ uniforms: dustU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`uniform float uTime, uPx, uOpen, uSX, uN; uniform vec3 uCam, uG; varying vec3 vC;
        void main(){ vec3 box = vec3(26.0, 8.0, 5.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.4; p.y += uTime * 0.05 * (0.4 + position.x);
          p.x = mod(p.x - uCam.x + 13.0, box.x) - 13.0 + uCam.x; p.y = mod(p.y, box.y); p.z += 0.3;
          float in_ = step(abs(p.x), uN * 0.75 * uSX) * uOpen; vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
          vC = mix(vec3(1.0, 0.82, 0.56), uG * 1.4, in_) * (0.1 + 0.3 * position.y) * (1.0 - smoothstep(0.55, 1.0, p.y / box.y)); gl_PointSize = clamp(0.02 * uPx / d, 1.0, 4.0); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: /* glsl */`varying vec3 vC; void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q); if (r > 1.0) discard; gl_FragColor = vec4(vC * exp(-r * 3.0), 1.0); }` }));
    pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts); }
  await slice();

  // ---------------------------------------------------------------- develop: bloom, a streak on the hottest lights, the film's curve, grain (the Home's own)
  const tri = new THREE.BufferGeometry(); tri.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const fsQuad = new THREE.Mesh(tri, null); fsQuad.frustumCulled = false; const fsScene = new THREE.Scene(); fsScene.add(fsQuad); const fsCam = new THREE.Camera();
  const VS = /* glsl */`varying vec2 vUv; void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
  const fsMat = (uniforms, fragmentShader) => new THREE.ShaderMaterial({ uniforms, vertexShader: VS, fragmentShader, depthTest: false, depthWrite: false });
  const pass = (mat, target) => { fsQuad.material = mat; renderer.setRenderTarget(target); renderer.render(fsScene, fsCam); };
  const DOWN = /* glsl */`vec3 down13(sampler2D t, vec2 uv, vec2 px){
      vec3 a = texture2D(t, uv + px * vec2(-2.0, 2.0)).rgb, b = texture2D(t, uv + px * vec2(0.0, 2.0)).rgb, c = texture2D(t, uv + px * vec2(2.0, 2.0)).rgb;
      vec3 d = texture2D(t, uv + px * vec2(-2.0, 0.0)).rgb, e = texture2D(t, uv).rgb, f = texture2D(t, uv + px * vec2(2.0, 0.0)).rgb;
      vec3 g = texture2D(t, uv + px * vec2(-2.0, -2.0)).rgb, h = texture2D(t, uv + px * vec2(0.0, -2.0)).rgb, i = texture2D(t, uv + px * vec2(2.0, -2.0)).rgb;
      vec3 j = texture2D(t, uv + px * vec2(-1.0, 1.0)).rgb, k = texture2D(t, uv + px * vec2(1.0, 1.0)).rgb, l = texture2D(t, uv + px * vec2(-1.0, -1.0)).rgb, m = texture2D(t, uv + px * vec2(1.0, -1.0)).rgb;
      return e * 0.125 + (a + c + g + i) * 0.03125 + (b + d + f + h) * 0.0625 + (j + k + l + m) * 0.125; }`;
  const brightMat = fsMat({ tex: { value: null }, px: { value: new THREE.Vector2() }, at: { value: 0.9 } }, /* glsl */`uniform sampler2D tex; uniform vec2 px; uniform float at; varying vec2 vUv; ${DOWN}
      void main(){ vec3 c = min(down13(tex, vUv, px), vec3(24.0)); float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
        float knee = at * 0.5, s = clamp(l - at + knee, 0.0, 2.0 * knee); s = s * s / (4.0 * knee + 1e-4);
        gl_FragColor = vec4(c * max(s, l - at) / max(l, 1e-4), 1.0); }`);
  const downMat = fsMat({ tex: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`uniform sampler2D tex; uniform vec2 px; varying vec2 vUv; ${DOWN} void main(){ gl_FragColor = vec4(down13(tex, vUv, px), 1.0); }`);
  const upMat = fsMat({ tex: { value: null }, base: { value: null }, px: { value: new THREE.Vector2() }, k: { value: 0.72 } }, /* glsl */`uniform sampler2D tex, base; uniform vec2 px; uniform float k; varying vec2 vUv;
      void main(){ vec3 c = texture2D(tex, vUv).rgb * 4.0;
        c += (texture2D(tex, vUv + px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv - px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv + px * vec2(0.0, 1.0)).rgb + texture2D(tex, vUv - px * vec2(0.0, 1.0)).rgb) * 2.0;
        c += texture2D(tex, vUv + px).rgb + texture2D(tex, vUv - px).rgb + texture2D(tex, vUv + px * vec2(1.0, -1.0)).rgb + texture2D(tex, vUv + px * vec2(-1.0, 1.0)).rgb;
        gl_FragColor = vec4(mix(texture2D(base, vUv).rgb, c / 16.0, k), 1.0); }`);
  const blurMat = fsMat({ tex: { value: null }, dir: { value: new THREE.Vector2() }, hot: { value: 0 } }, /* glsl */`uniform sampler2D tex; uniform vec2 dir; uniform float hot; varying vec2 vUv;
      vec3 tap(vec2 uv){ vec3 c = texture2D(tex, uv).rgb; if (hot > 0.5) { float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); c *= smoothstep(1.1, 4.0, l); } return c; }
      void main(){ vec3 c = tap(vUv) * 0.2270270270;
        c += (tap(vUv + dir * 1.3846153846) + tap(vUv - dir * 1.3846153846)) * 0.3162162162;
        c += (tap(vUv + dir * 3.2307692308) + tap(vUv - dir * 3.2307692308)) * 0.0702702703;
        gl_FragColor = vec4(c, 1.0); }`);
  const devU = {
    tScene: { value: null }, tBloom: { value: null }, tStreak: { value: null }, uRes: { value: new THREE.Vector2(1, 1) },
    uExposure: { value: 1.0 }, uBloom: { value: 0.62 }, uStreak: { value: 0.14 }, uGrain: { value: 0.018 }, uVig: { value: 0.5 }, uFrame: { value: 0 },
    uTop: { value: new THREE.Vector3(0, 0, 0.08) }, uLeft: { value: new THREE.Vector3(0, 0, 0) },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame; uniform vec3 uTop, uLeft; varying vec2 vUv;
      vec3 rrt(vec3 v){ vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
      vec3 film(vec3 c){
        const mat3 inM = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);
        const mat3 outM = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
        return clamp(outM * rrt(inM * c), 0.0, 1.0); }
      float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
      const vec3 LW = vec3(0.2126, 0.7152, 0.0722);
      void main(){
        vec3 c = texture2D(tScene, vUv).rgb;
        vec3 b = texture2D(tBloom, vUv).rgb;
        c += b * uBloom;
        vec3 s = texture2D(tStreak, vUv).rgb; c += mix(s, vec3(dot(s, LW)) * vec3(0.86, 1.0, 0.95), 0.35) * uStreak;
        c += dot(b, LW) * vec3(1.0, 0.3, 0.1) * 0.035;                                   // halation
        float y = 1.0 - vUv.y;
        c *= mix(0.03, 1.0, smoothstep(uTop.x, uTop.y, y));                              // the wall goes up into the dark: the words stand there
        c *= 1.0 - uLeft.z * (1.0 - smoothstep(uLeft.x, uLeft.y, vUv.x));                // and beside them
        c *= smoothstep(uTop.z * 0.98, uTop.z * 1.5, y);                                  // and under the page's own bar
        c *= uExposure * 1.2;
        c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
        c = film(c);
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l)));
        gl_FragColor = vec4(c, 1.0);
      }`);

  // a renderer that draws on the processor gets the picture at three fifths of its size and without edge smoothing
  const dbg = renderer.extensions.get('WEBGL_debug_renderer_info'), soft = !!dbg && /swiftshader|llvmpipe|softpipe|software|basic render/i.test(String(renderer.getContext().getParameter(dbg.UNMASKED_RENDERER_WEBGL)));
  let W = 2, H = 2, quality = soft ? 0.6 : 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NBL = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w !== W || h !== H) {
      W = w; H = h; renderer.setSize(W, H, false);
      [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
      sceneRT = rt(W, H, true); sceneRT.samples = quality < 0.8 ? 0 : dpr >= 1.5 ? 2 : 4; bd = []; bu = [];
      for (let i = 0; i < NBL; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
      sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
      devU.uRes.value.set(W, H);
    }
    measure(); ask();
  }

  // ---------------------------------------------------------------- where the page puts things, and the frame that stands them there
  // a box of the page on the stage, in CSS pixels, without the part's own travel
  const boxOf = (el) => { const r = el.getBoundingClientRect(), s = stage.getBoundingClientRect(), p = parts.find((x) => x.el.contains(el)), y = p ? p.y : 0; return { l: r.left - s.left, r: r.right - s.left, t: r.top - s.top - y, b: r.bottom - s.top - y, w: r.width, h: r.height }; };
  // a frame: k pixels to a metre and base the floor's line on the screen, both in the plane zp; X the world's x at the screen's middle; eye and back the lens's height and distance
  const F = [0, 1, 2].map(() => ({ k: 60, base: 600, X: 0, zp: 0.07, eye: 1.5, back: 13 }));
  const SC = [0, 1, 2].map(() => ({ top: [0, 0], left: [0, 0, 0], foot: 0, wash: 1, trough: 1, mirror: 0.6, mz: 3 }));   // each station's light: the quiet over and beside the words, the wall, the floor
  let vert = false, seen = '', cut = 0;
  function measure() {
    const q = (s) => host.querySelector(s), lanes = q('.pf-lanes'), fl = q('.pf-floor'), bs = q('.pf-base'), sh = sheets.map((x) => x.li.querySelector('.pf-sheet')), bar = Array.from(host.querySelectorAll('.cost-bar'));
    if (!lanes || !fl || !bs || sh.length < 3 || sh.some((e) => !e) || bar.length < 2) return;
    const L = boxOf(lanes), line = boxOf(fl).b, base = boxOf(bs).t, S = sh.map(boxOf), B = bar.map(boxOf); navY = (document.querySelector('.nav') || { offsetHeight: 0 }).offsetHeight;
    const now = [CW, CH, L.l, L.r, line, base, S.map((b) => [b.l, b.t, b.w, b.h]), B.map((b) => [b.l, b.t, b.w, b.h]), navY].flat(3).map((v) => v.toFixed(1)).join();
    if (now === seen || base - line < 20 || S[0].w < 20 || B[0].h < 20) return; seen = now; ask();
    const f0 = F[0], f1 = F[1], f2 = F[2];
    f0.k = (base - line) / LINE; f0.base = base; f0.X = (CW / 2 - (L.l + L.r) / 2) / f0.k; f0.zp = 0.07;
    G.uSX.value = (L.r - L.l) / (N * P * f0.k);
    const pitch = P * G.uSX.value, snap = (x) => Math.round(x / pitch) * pitch;
    vert = S[2].t > S[0].b - 4;                                   // the documents under each other (a phone), or side by side
    f1.k = f0.k * (vert ? 2 : 1.04); f1.base = vert ? CH - 40 : S[0].b; f1.zp = 1.5; f1.X = snap((N * pitch) / 2 + CW / f0.k * 0.75);
    f2.k = f0.k * (vert ? 1.9 : 1.02); f2.base = B[0].b; f2.zp = 1.7; f2.X = snap(f1.X + CW / f1.k * 1.15);
    F.forEach((f) => { f.eye = CH / f.k * 0.1 + 0.35; f.back = CH / f.k * (CW < CH ? 0.95 : 1.12); });
    cut = f2.X + CW / f2.k * 2.2; setBays(-(CW / f0.k) * 1.6, cut);
    const wx = (f, px) => f.X + (px - CW / 2) / f.k, wy = (f, py) => (f.base - py) / f.k;
    sheets.forEach((d, i) => {
      const b = S[i], t = 0.05; d.r = { x: wx(f1, (b.l + b.r) / 2), y: wy(f1, (b.t + b.b) / 2), w: b.w / f1.k, h: b.h / f1.k, z: f1.zp };
      d.leaves.forEach((m, k) => m.forEach((q, n) => { const sg = n ? -1 : 1; q.scale.set(d.r.w, d.r.h * sg, t); q.position.set(d.r.x + k * d.r.w * 0.045, (d.r.y + k * d.r.h * 0.028) * sg, d.r.z - t / 2 - k * 0.16); q.updateMatrix(); }));
      drawSheet(d, b.w, b.h); wallU.uShade.value[i].set(d.r.x + 0.25, d.r.y - 0.1, d.r.w * 0.5, d.r.h * 0.5);
    });
    tower = B.map((b) => ({ x: wx(f2, (b.l + b.r) / 2), w: b.w / f2.k, h: b.h / f2.k, z: f2.zp }));
    // the light of each station, by where its words stand
    const vh = CH, hd = q('#economics .ch-head'), eh = hd ? boxOf(hd) : { r: 0, b: 0 }, wide = !mqNarrow.matches;
    const side = wide && eh.r < B[0].l;
    Object.assign(SC[0], { top: [(L.t - 6) / vh, (L.t + (line - L.t) * 0.9) / vh], left: [0, 0, 0], wash: 0.5, trough: 0.55, mirror: 0.5, mz: 2.6 });
    Object.assign(SC[1], { top: vert ? [0.02, 0.5] : [(S[0].t - 40) / vh, (S[0].t + 120) / vh], left: [0, 0, 0], wash: vert ? 0.14 : 0.5, trough: vert ? 0.3 : 0.26, mirror: 0.42, mz: 3 });
    Object.assign(SC[2], { top: side ? [navY / vh, navY / vh + 0.3] : [(B[0].t - 60) / vh, (B[0].t + 40) / vh], left: side ? [eh.r / CW * 0.9, B[0].l / CW + 0.05, 0.93] : [0, 0, 0], wash: 0.1, trough: 0.26, mirror: 0.4, mz: 4 });
  }
  let navY = 72, tower = [{ x: 0, w: 1, h: 1, z: 0 }, { x: 0, w: 1, h: 1, z: 0 }];
  const V = new THREE.Vector3(), cam = { k: 60, base: 600, X: 0, zp: 0, eye: 1, back: 10 };
  function frameAt(s) {
    const i = clamp(Math.floor(s), 0, LAST - 1), t = ease5(s - i), a = F[i], b = F[i + 1];
    cam.k = Math.exp(lerp(Math.log(a.k), Math.log(b.k), t)) * (1 - 0.16 * Math.sin(Math.PI * t)); ['base', 'X', 'zp', 'eye', 'back'].forEach((n) => { cam[n] = lerp(a[n], b[n], t); });
    const m = SC[i], n = SC[i + 1], l = (x, y) => lerp(x, y, t); return { top: [l(m.top[0], n.top[0]), l(m.top[1], n.top[1])], left: [l(m.left[0] || n.left[0], n.left[0] || m.left[0]), l(m.left[1] || n.left[1], n.left[1] || m.left[1]), l(m.left[2], n.left[2])], wash: l(m.wash, n.wash), trough: l(m.trough, n.trough), mirror: l(m.mirror, n.mirror), mz: l(m.mz, n.mz) };
  }
  // the lens: square to the wall, its frustum cut so that the plane zp stands on the screen as the page has it, wherever the eye is
  function lens(dx, dy) {
    const k = cam.k, d = cam.back, ex = cam.X + dx, ey = Math.max(0.3, cam.eye + dy), n = 0.4, q = n / d;
    camera.position.set(ex, ey, cam.zp + d); camera.quaternion.identity(); camera.updateMatrix(); camera.updateMatrixWorld(true);
    const l = cam.X - CW / 2 / k, r = cam.X + CW / 2 / k, t = cam.base / k, b = (cam.base - CH) / k;
    camera.projectionMatrix.makePerspective((l - ex) * q, (r - ex) * q, (t - ey) * q, (b - ey) * q, n, 240, camera.coordinateSystem); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
  }

  // ---------------------------------------------------------------- the chart's choice, in the room (the chart is the instrument: the room follows it)
  let sel = -1, rowSel = N - 1, rowY = rowF(N - 1);
  const readSel = () => {
    const lanes = chart ? Array.from(chart.querySelectorAll('.pf-lane')) : [], i = lanes.findIndex((l) => l.classList.contains('is-on')); if (i === sel) return;
    sel = i; ask(); if (i >= 0) rowSel = i;                       // the thread keeps the last session in hand, as the page's own record line does
  };
  const chartSeen = new MutationObserver(() => { readSel(); measure(); });
  const selWant = (i) => (sel < 0 ? 1 : i === sel ? 1.35 : 0.3);

  let time = 4.0, last = 0, s = 0, sTarget = 0, shown = 0, moved = 0, lastV = -1, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false, born = -1;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0;

  function drawThings(t, sv) {
    // the rail's line: from the page's own label, across every session, and on along the wall
    const x0 = -(N * P * G.uSX.value) / 2, here0 = 1 - sstep(0.55, 0.95, sv), here1 = sstep(0.1, 0.5, sv) * (1 - sstep(1.5, 1.9, sv)), here2 = sstep(1.1, 1.5, sv), fr = api.plain ? 0 : 1;
    const gut = chart && chart.querySelector('.pf-floor') ? boxOf(chart.querySelector('.pf-floor')).l : 0, xl = F[0].X + (gut - CW / 2) / F[0].k;
    { const e = camera.position, q = (e.z - 0.29) / (e.z - 0.07), px = 1 / F[0].k; line.put(0, e.x + ((xl - x0) / 2 - e.x) * q, e.y + (LINE - e.y) * q, 0.29, (-x0 - xl) * q, 2 * px, 0.01, HOT, 1.25 * here0 * fr); }
    // the thread: the chosen session's row, across the three documents
    const S = sheets.map((d) => d.r), y = (r) => r.y + r.h / 2 - (rowY + 4.5 / 114) * r.h, k1 = 1 / F[1].k, th = 2 * k1;
    if (S[0]) {
      const z = S[0].z + 0.03, node = S[2].x - S[2].w / 2 + S[2].w * 12 / 88;
      if (vert) {
        const xs = S[0].x - S[0].w / 2 - 10 * k1;
        line.put(I_THREAD, xs, (y(S[0]) + y(S[2])) / 2, z, th, y(S[0]) - y(S[2]), 0.01, GREEN, 1.5 * here1);
        S.forEach((r, i) => line.put(I_THREAD + 1 + i, (xs + r.x + r.w * 0.38) / 2, y(r), z, r.x + r.w * 0.38 - xs, th, 0.01, GREEN, 1.5 * here1));
      } else {
        const xs = S[0].x - S[0].w / 2 - CW * k1, xe = S[2].x + S[2].w * 0.39;
        line.put(I_THREAD, (xs + xe) / 2, y(S[0]), z, xe - xs, th, 0.01, GREEN, 1.6 * here1);
        for (let i = 1; i < 4; i++) line.put(I_THREAD + i, 0, -9, 0, 0, 0, 0, GREEN, 0);
      }
      line.put(I_NODE, node, S[2].y + S[2].h / 2 - rowY * S[2].h, z, 5.4 / 88 * S[2].w, 5.4 / 88 * S[2].w, 0.01, HOT, 0.9 * here1);
      sheets.forEach((d) => { d.U.uRow.value = rowY; d.U.uA.value = d.UB.uA.value = here1; d.leaves.forEach((m) => m.forEach((q) => { q.visible = here1 > 0.01; })); });
      wallU.uShadeK.value = here1;
    }
    // the cost: the second tower's costs go one after the other, the largest first; what is kept comes down onto the floor
    if (cost) {
      const p = reduced ? (sv > 1.5 ? 1 : 0) : clamp((sv - 1.62) / 0.36); let whole = 0;
      for (let q = 0; q < 2; q++) {
        const T = tower[q]; let y0 = 0;
        for (let r = NC - 1; r >= 0; r--) {
          const b = blocks.find((x) => x.t === q && x.r === r), a = r * 0.2, e = q ? ease5((p - a) / 0.4) : 0, v = q ? lerp(b.n, cost.keep[r], e) : b.n, hh = T.h * v / 100, gap = v > 0.05 ? Math.min(0.016, hh * 0.1) : 0;
          b.U.uCount.value = Math.max(v, 0.01); b.U.uEdge.value = q ? Math.sin(Math.PI * clamp((p - a) / 0.4)) : 0; b.U.uH.value.set(0, T.h);
          b.U.uA.value = here2; b.m.forEach((g, n) => { g.visible = here2 > 0.01 && v > 0.02; g.scale.set(T.w, (hh - gap) * (n ? -1 : 1), T.w * 0.62); g.position.set(T.x, (y0 + (hh - gap) / 2) * (n ? -1 : 1), T.z - T.w * 0.31); g.updateMatrix(); });
          y0 += hh; if (q) whole += Math.floor(v + 1e-6);
        }
        if (q) {                                                  // the places they leave: the traditional tower's outline, each cost's own
          let y1 = 0; const o = sstep(0.05, 0.3, p) * here2 * 0.2, w = T.w / 2, tk = 1.2 / F[2].k; let j = I_FRAME;
          for (let r = NC - 1; r >= 0; r--) { y1 += T.h * cost.base[r] / 100; line.put(j++, T.x, y1, T.z, T.w, tk, tk, PAPER, o); if (r === 0) line.put(j++, T.x, y1, T.z - T.w * 0.62, T.w, tk, tk, PAPER, o * 0.5); }
          for (const sx of [-1, 1]) { line.put(j++, T.x + sx * w, y1 / 2, T.z, tk, y1, tk, PAPER, o); line.put(j++, T.x + sx * w, y1 / 2, T.z - T.w * 0.62, tk, y1, tk, PAPER, o * 0.4); line.put(j++, T.x + sx * w, y1, T.z - T.w * 0.31, tk, tk, T.w * 0.62, PAPER, o * 0.7); }
        }
      }
      costNow.whole = whole; costNow.open = 100 - whole;
      const done = p > 0.93; if (done !== costNow.done) { costNow.done = done; host.classList.toggle('cost-done', done); }
    }
    line.done();
  }

  function render(t, sv) {
    if (frames % 30 === 0) measure();                             // the fonts arrive late, the record can be opened wider
    sv = clamp(sv, 0, LAST); const st = frameAt(sv), idle = reduced ? 0 : 1, sway = CW / cam.k;
    lens((Math.sin(t * 0.19) * 0.012 * idle + ptrSX * 0.05) * sway, (Math.sin(t * 0.15 + 1.3) * 0.006 * idle + ptrSY * 0.03) * sway);
    G.uTime.value = t; G.uCam.value.copy(camera.position); dustU.uPx.value = H * cam.back * cam.k / CH;
    G.uOpen.value = api.plain ? 0 : 1 - 0.75 * sstep(0.4, 1, sv);
    for (let i = 0; i < Math.min(N, 20); i++) { lit[i] += (selWant(i) - lit[i]) * (reduced ? 1 : 0.16); }
    rowY += (rowF(rowSel) - rowY) * (reduced ? 1 : 0.18);
    // one session after another, a pulse goes up its opening and past the rail; then the wall rests
    const cyc = N * 1.05 + 7, c = (t - Math.max(born, 0) - 5) % cyc, i = Math.floor(c / 1.05); beamU.uPulse.value.set(!reduced && born >= 0 && c > 0 && i < N && sel < 0 ? -2 + ((c / 1.05) % 1) * 24 : -9, i); beamU.uBorn.value = reduced || born < 0 ? 99 : t - born;
    wallU.uWash.value = st.wash; wallU.uTrough.value = st.trough; floorU.uMirror.value.set(st.mirror, st.mz);
    drawThings(t, sv);
    devU.uTop.value.set(st.top[0], st.top[1], navY / CH); devU.uLeft.value.set(st.left[0], st.left[1], st.left[2]);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NBL; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NBL - 2; i >= 0; i--) { const src = i === NBL - 2 ? bd[NBL - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.01 : 0.016;
    pass(developMat, null);
  }

  function begin() { if (started) return; started = true; born = time; host.classList.add('is-on'); }
  const settling = () => { for (let i = 0; i < N; i++) if (Math.abs(lit[i] - selWant(i)) > 0.03) return true; return Math.abs(rowY - rowF(rowSel)) > 0.002; };
  // off screen or hidden the loop asks for no frame at all; what can bring the room back wakes it
  let parked = false, dead = false, raf = 0;
  rouse = () => { if (parked && !dead) { parked = false; requestAnimationFrame(loop); } };
  const nap = () => { cancelAnimationFrame(raf); parked = true; last = 0; };   // paused or calm, at rest: no frame is asked for until ask()
  function loop(now) {
    if (dead) return;
    if (!visible || (!onScreen && started)) { parked = true; last = 0; return; }   // the first frame is drawn wherever the reader is
    raf = requestAnimationFrame(loop);
    if (api.frozen) { last = 0; return; }
    const real = last ? (now - last) / 1000 : 0.016, dt = Math.min(real, 0.1); last = now;
    const v = scrollV(); if (Math.abs(v - lastV) > 1e-4) { lastV = v; moved = now; }
    const still = paused || reduced || now - moved > 220;
    sTarget = api.hold != null ? api.hold : journey(v, still);
    if (!paused && !reduced) { ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3)); }   // paused or calm: the picture answers the reader's scroll and the chart, nothing else
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = clamp(Math.round(sTarget), 0, LAST); s = liveS = want; updateDom(want);
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if ((dirty || settling()) && !swapping) { render(time, shown); dirty = false; begin(); }
      if (!dirty && !swapping && !settling()) nap();
      return;
    }
    // the camera follows with a short ease; where frames are slow (software rendering) it keeps up by the real time passed
    const before = s; s += (sTarget - s) * (1 - Math.exp(-Math.max(dt, Math.min(real, 1)) * 5.5)); if (Math.abs(sTarget - s) < 0.0006) s = sTarget;
    liveS = s;
    const moving = Math.abs(s - before) > 1e-5 || now - moved < 260 || (!paused && Math.abs(ptrSX - ptrX * ptrOn) > 0.002);
    if (paused && !moving && !dirty && !settling()) return nap();
    if (!paused) time += dt;
    updateDom(s); render(time, s); dirty = false; begin();
    // hold the frame rate: give up resolution before smoothness
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
  }

  await slice();
  // ---------------------------------------------------------------- wiring
  const api = {
    hold: null, frozen: false, plain: false, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; }, get sel() { return sel; }, get row() { return rowSel; }, get cost() { return Object.assign({}, costNow); },
    // where the room draws a thing, for a check to hold against the page's own box: the lanes' ends, the rail and the floor, the sheets, the towers (CSS pixels of the stage)
    get stands() { const p = (x, y, z) => { V.set(x, y, z).project(camera); return [(V.x * 0.5 + 0.5) * CW, (-V.y * 0.5 + 0.5) * CH]; }, w = (N * P * G.uSX.value) / 2, r = (o) => [...p(o.x - o.w / 2, o.y + o.h / 2, o.z), ...p(o.x + o.w / 2, o.y - o.h / 2, o.z)]; return { rail: [...p(-w, LINE, 0.07), ...p(w, 0, 0.07)], sheets: sheets.map((d) => d.r && r(d.r)), towers: tower.map((o) => r({ x: o.x, y: o.h / 2, w: o.w, h: o.h, z: o.z })), side: p(tower[1].x - tower[1].w / 2, 0, tower[1].z - tower[1].w * 0.62)[0] }; },   // side: how far left the second tower's side is seen
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; ask(); },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; if (born < 0) born = -99; seen = ''; measure(); for (let i = 0; i < 20; i++) lit[i] = i < N ? selWant(i) : 1; rowY = rowF(rowSel); updateDom(s); render(time, s); return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; s = journey(scrollV(), true); time = t; updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
  };
  // the guard looks at the stage once more: let go while the room was being built, or no longer pinned, is final.
  // Nothing of the page is touched before this line, and nothing can come between here and the first await
  if (!guard.hold()) { renderer.dispose(); return; }
  const { on, onP, watch } = guard;                               // listeners and observers that end with the room
  window.__rp = api;
  if (chart) { watch(chartSeen, chart, { subtree: true, attributes: true, attributeFilter: ['class'], childList: true }); readSel(); }
  // The room can be let go while three.js waits for its programs. Losing the context ends that wait; only then may
  // the renderer forget the programs three.js asks about.
  let programs; const end = () => renderer.dispose();
  stop = () => { dead = true; liveS = null; if (motionBtn) motionBtn.hidden = true; renderer.forceContextLoss(); Promise.resolve(programs).then(end, end); delete window.__rp; };
  host.classList.add('is-live');
  resize();
  watch(new ResizeObserver(resize), stage);
  watch(new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; ask(); }, { rootMargin: '-12% 0px' }), host);   // a sliver of the stage at the window's edge is not drawn for
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, on);
  addEventListener('scroll', () => { ask(); }, onP);
  guard.pointer((x, y, k) => { ptrX = x; ptrY = y; ptrOn = k; });
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; ask(); if (reduced) { time = 12; shown = clamp(Math.round(journey(scrollV(), true)), 0, LAST); } };
  mqReduce.addEventListener('change', setReduced, on); setReduced();
  mqNarrow.addEventListener('change', () => { seen = ''; ask(); }, on);
  guard.motion(motionBtn, 'Play motion', (p) => { paused = p; rouse(); });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); }, on);
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await walls; if (dead) return;                                  // no first frame without the wall (the loader's deadline is the limit)
  await Promise.race([Promise.all([lightmap, document.fonts && document.fonts.load ? document.fonts.load('450 20px "IBM Plex Sans"').catch(() => {}) : 0]), new Promise((r) => setTimeout(r, 2500))]);
  if (dead) return; sheets.forEach((d) => { d.cv.width = 0; }); seen = ''; measure(); lens(0, 0); drawThings(0, 0);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await (programs = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));
  } catch (e) { /* the first frame compiles what is missing */ }
  // what the first frame would send to the graphics card in one long task goes up in short ones
  try {
    const texs = new Set(); scene.traverse((o) => { const uu = o.material && o.material.uniforms; if (uu) for (const k in uu) { const v = uu[k] && uu[k].value; if (v && v.isTexture && v.image && v.image.width && !v.isRenderTargetTexture) texs.add(v); } });
    for (const t of texs) { renderer.initTexture(t); await slice(); }
    // and every thing is drawn once into a small target like the scene's own: the documents and the towers come into the
    // picture on the way, and a program's first draw is a long task on the graphics card's side
    const small = rt(8, 8, true), kids = scene.children.slice(), was = kids.map((k) => k.visible); small.samples = sceneRT ? sceneRT.samples : 0; for (const k of kids) k.visible = false;
    try { for (const k of kids) { k.visible = true; renderer.setRenderTarget(small); renderer.render(scene, camera); k.visible = false; await slice(); } }
    finally { kids.forEach((k, i) => { k.visible = was[i]; }); renderer.setRenderTarget(null); small.dispose(); }
  } catch (e) { /* the first frame sends what is missing */ }
  requestAnimationFrame(loop);
}
