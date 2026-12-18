/* OpenEXA Proof: the evidence room, live. A room of the Execution Council's building (the Home's hall, world.js): the
   same brass wall and wet floor, one long brass table under a row of pendant lamps. On the table, what the page reports
   and nothing else: a stack of blocks for each session of the record (#oxa-sessions: one block per basis point up to
   the floor, an open block above it where the value is not published), the three records kept for every session, and
   the cost index as blocks (the weights of [data-cost]). The reader's scroll is the camera: the first screen, the
   sessions with the page's own chart, the verification, the cost. Choosing a session in the chart lights its stack and
   moves the thread to its row; pointing at a stack chooses it in the chart.
   The room is modelled and its light baked in Blender (tools/blender/room_proof.py -> assets/room-proof/); three r181
   is the vendored copy the Home uses, asked for only after the page's load. Every address is resolved from the page
   (the deployed copy serves this script from /assets/v/<hash>/js/). No frame is drawn while the stage is off screen or
   the tab is hidden. Reduced motion: no camera travel and no clock, one still per station, crossfaded. Without WebGL
   the page lets go of its pinned height and reads as ordinary sections with stills (.is-off). */
const host = document.querySelector('[data-room="proof"]');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const at = (p) => new URL(p, document.baseURI).href;
const said = (el) => (el ? el.textContent : '').replace(/[\s ]+/g, ' ').trim();

// the film's colours (world.js)
const C = { lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', paper: '#F5F2EC', ink: '#0E1512' };
// the room, as tools/blender/room_proof.py builds it
// round 2: the stacks stand closer and taller, so the whole row reads at once from square in front of it
const WALL_Z = -2.6, TOP = 0.92, TD = 0.8, SSTEP = 0.4, SX0 = -SSTEP * 4.5, TZ = -0.13, DOCS = [7.0, 8.3, 9.6];
const LAMP0 = -4.35, LAMPSTEP = 1.3, NLAMP = 20, LAMPY = 3.0;
const BY0 = TOP + 0.02, BP = 0.11, BH = 0.086, BW = 0.2;            // a stack: its foot, the pitch, a block
const LEAF = { w: 0.9, h: 1.17, y0: TOP + 0.05 };
const COST = { ax: 17.45, bx: 18.85, z0: -0.44, step: 0.1, b: 0.082, y: TOP + 0.012 };   // two trays of the same hundred places: the traditional stack whole, the agentic one as it keeps
const SMAX = 3.4;                       // stations: 0 the first screen, 1 the sessions, 2 the verification, 3 the cost; it holds to 3.4, then the stage lets go and the page below follows (evidence.html's data-scene-at are station / SMAX)

// the camera (round 2): at every station it stands square in front of what it shows (no turn to the side, so ten equal
// stacks are drawn equal), as far back as that thing needs to fill the part of the screen the words leave it.
// [centre, half width, half height, the direction from the thing to the lens]
const nrm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); };
const SUBJ = {
  row: { c: [-0.42, BY0 + 0.66, TZ], hw: 2.55, hh: 0.78, dir: nrm([0, 0.1, 1]) },                    // the ten stacks and the floor's labels at their left
  docs: { c: [8.33, LEAF.y0 + LEAF.h / 2 + 0.02, -0.04], hw: 1.98, hh: 0.7, dir: nrm([0, 0.08, 1]) },   // the three records
  cost: { c: [(COST.ax + COST.bx) / 2, TOP + 0.03, COST.z0 + 0.5], hw: 1.42, hh: 0.62, dir: nrm([0, 1.05, 1]) },   // the two trays, from the front and above
};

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
const PIN_Q = '(forced-colors: none) and (min-height: 740px), (forced-colors: none) and (min-height: 600px) and (min-aspect-ratio: 1/1)';
const pinnable = () => matchMedia(PIN_Q).matches;   // room-proof.css pins by the same rule (a short window and forced colours keep the ordinary page; a narrow one needs 740 px for the headline and the chart)
let stage, parts = [], motionBtn, tagEl, chart, liveS = null, CH = 1, CW = 1, wordsF = 0.5, wordsO = 1;
// how much of the stage's height the words on screen take, from their top to the stage's foot (narrow layout: the picture
// stands in what is left above them). Read from the layout, not the screen: the part's own travel does not count
const topIn = (el) => { let y = 0, e = el; while (e && e !== stage) { y += e.offsetTop; e = e.offsetParent; } return y; };
const firstTop = (el) => { if (!el.matches('.container')) return topIn(el); const k = Array.from(el.children).find((c) => c.offsetHeight > 0); return k ? topIn(k) : topIn(el); };
function measureParts() { parts.forEach((p) => { p.f = clamp((CH - firstTop(p.el) + 10) / Math.max(CH, 1), 0.12, 0.95); }); }
const pinned = () => !host.classList.contains('is-off') && getComputedStyle(stage).position === 'sticky';
function scrollS() { const r = host.getBoundingClientRect(), span = r.height - CH; return span > 0 ? clamp(-r.top / span) * SMAX : 0; }
function updateDom(sv) {
  const reduced = mqReduce.matches, narrow = mqNarrow.matches, lift = narrow ? 40 : 72, last = parts.length - 1;
  parts.forEach((p, i) => {
    // each part keeps its words until the next takes over, at the midpoint between two stations: there is no moment
    // without words, and words are never sliced. They arrive and leave by a cut with a small travel (the chart stands
    // through the first screen and the sessions: it is the evidence beside the headline, then the instrument)
    const d = sv < p.a ? sv - p.a : sv > p.b ? sv - p.b : 0;
    const v = (i === 0 || d >= -0.5) && (i === last || d < 0.5) ? 1 : 0;
    p.el.style.clipPath = v ? 'none' : 'inset(0 0 100% 0)';                // a clip, never visibility: the words stay in the reading order and in the Tab order
    // wide: a part rises through its place as the reader goes on; narrow: it comes down into its place (it stands on the foot's labels, never over them)
    const dd = i === last ? Math.min(d, 0) : i === 0 ? Math.max(d, 0) : d;
    p.el.style.transform = reduced || !v ? 'none' : `translate3d(0,${(-(narrow ? Math.abs(dd) : dd) * lift).toFixed(1)}px,0)`;
    const here = v > 0.5; if (p.here !== here) { p.here = here; p.el.classList.toggle('is-here', here); }
    p.o = v;
  });
  { let m = 0, f = 0; parts.forEach((p) => { m = Math.max(m, p.o); if (p.o) f = Math.max(f, p.f || 0.5); }); if (m) wordsF = f; wordsO = m; }
  const st = clamp(Math.floor(sv + 0.5), 0, 3);
  if (host.dataset.at !== String(st)) host.dataset.at = st;          // the station whose words are on screen (room-proof.css)
  host.classList.toggle('in-story', sv > 0.5); host.classList.toggle('at-top', sv < 0.2);
}
function setUp() {
  stage = host.querySelector('.rp-stage');
  const hero = host.querySelector('#performance');
  parts = [[hero && hero.querySelector('.hero-copy'), 0, 0], [hero && hero.querySelector('.pf-record'), 0, 1], [host.querySelector('#verification > .container'), 2, 2], [host.querySelector('#economics > .container'), 3, 3]]
    .filter((p) => p[0]).map((p) => ({ el: p[0], a: p[1], b: p[2], at: p[1], here: null }));
  motionBtn = host.querySelector('.rp-motion'); tagEl = host.querySelector('.rp-tag'); chart = host.querySelector('[data-proof-chart]');
  const dark = (on) => { host.classList.toggle('is-dark', on); host.querySelectorAll('#verification, #economics').forEach((s) => s.classList.toggle('is-dark', on)); };
  let wasPinned = null, raf = 0;
  const frame = () => {
    raf = 0;
    const pin = pinned();
    if (pin !== wasPinned) {                                      // the pinned room is dark throughout; let go, the sections are the page's own again
      wasPinned = pin; dark(pin);
      if (!pin) parts.forEach((p) => { p.el.style.clipPath = ''; p.el.style.transform = ''; p.el.style.visibility = ''; p.el.classList.remove('is-here'); p.here = null; });
      host.classList.toggle('is-pinned', pin);
      // site.js measures the page's bands and chapters again, and lands a linked address again (its own event for a
      // page that has changed under it; a resize would make it hold the old reading place for a second and undo a landing)
      setTimeout(() => document.dispatchEvent(new CustomEvent('oxa:loaded')), 0);
    }
    const w = stage.clientWidth || innerWidth, h = stage.clientHeight || innerHeight;
    if (pin && (w !== CW || h !== CH || !parts[0].f)) { CW = w; CH = h; measureParts(); }
    CH = h; CW = w;
    if (pin && liveS == null) updateDom(scrollS());
  };
  const ask = () => { if (!raf) raf = requestAnimationFrame(frame); };
  addEventListener('scroll', ask, { passive: true }); addEventListener('resize', ask, { passive: true });
  new MutationObserver(ask).observe(host, { attributes: true, attributeFilter: ['class'] });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (pinned()) measureParts(); });
  setTimeout(() => { if (pinned()) measureParts(); }, 1200);       // the chart and the cost rows are built by proof.js
  frame();
  // keyboard focus on a part that is not on screen brings its station (the parts keep their order for a screen reader)
  host.addEventListener('focusin', (e) => {
    if (!pinned() || !e.target.matches(':focus-visible')) return;
    const p = parts.find((q) => q.el.contains(e.target)); if (!p || p.here) return;
    const r = host.getBoundingClientRect(), span = r.height - CH;
    scrollTo({ top: scrollY + r.top + span * p.at / SMAX, behavior: 'auto' });
  });
}

if (host) {
  setUp();
  // the room: asked for only after the page's load and its first paint, then in an idle moment (as the Home does)
  const quit = () => { host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); };
  let asked = false;
  const load = () => {
    if (asked) return; asked = true;
    if (!pinnable()) { quit(); return; }                           // too short to pin: the ordinary page
    import(at('assets/vendor/three/three.core.min.js')).then(() => new Promise((r) => setTimeout(r, 0))).then(() => import(at('assets/vendor/three/three.module.min.js')))
      .then((T) => boot(T)).catch(quit);
    setTimeout(() => { if (!host.classList.contains('is-live')) quit(); }, 9000);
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

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;

async function boot(THREE) {
  const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const canvas = host.querySelector('.rp-cv');
  const off = () => { host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); liveS = null; };
  if (!stage || !canvas || host.classList.contains('is-off')) return off();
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
  const NSES = rec ? rec.sessions.length : 0, SX = (i) => SX0 + i * SSTEP;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(28, 1.6, 0.1, 260);
  const selK = new Float32Array(10).fill(1), rowLit = new Float32Array(10).fill(1);   // each stack: how lit (the chosen one more, the others less), and with the row's own light
  const G = { uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(9, 64) }, uSel: { value: rowLit }, uG: { value: lin(C.green) } };
  const GREEN = lin(C.green), HOT = lin(C.hot), PAPER = lin(C.paper), LAMP = lin(C.lamp);
  const u = (o) => Object.assign({}, G, o);
  let dirty = true;

  // ---------------------------------------------------------------- the floor: wet black, a grid that shows only where light falls
  const floorU = u({ tFloor: { value: null }, uHas: { value: 0 }, uInk: { value: lin('#060A08') }, uGrid: { value: lin('#9fc9b6') }, uRow: { value: 1 } });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.ShaderMaterial({
    uniforms: floorU, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tFloor; uniform float uHas, uRow; uniform vec3 uCam, uInk, uGrid, uG; varying vec3 vW; ${FOG}
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
        vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
        grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
        grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
        vec3 L = vec3(0.0); vec3 warm = vec3(1.0, 0.8, 0.55);
        vec2 fuv = vec2((p.x + 18.0) / 50.0, (14.0 - p.y) / 20.0);
        if (uHas > 0.0 && fuv.x > 0.0 && fuv.x < 1.0 && fuv.y > 0.0 && fuv.y < 1.0) { vec2 e = min(fuv, 1.0 - fuv); L += texture2D(tFloor, fuv).rgb * uHas * smoothstep(0.0, 0.05, min(e.x, e.y)); }
        else if (uHas <= 0.0) L += warm * 0.4 * exp(-pow(p.y - 1.4, 2.0) / 6.0);
        L += uG * uRow * 0.16 * exp(-pow(max(abs(p.x) - 1.9, 0.0), 2.0) * 0.5) * exp(-pow(p.y - 1.5, 2.0) / 2.4);     // the stacks' green on the floor before them
        vec3 col = uInk * 0.55 + L * (0.07 + grid * 0.8) * mix(vec3(1.0), uGrid, 0.3);
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(0.93, 0.56, pow(1.0 - ndv, 2.6));                                                              // what is under the floor is its mirror image
        float f = fogF(d);
        gl_FragColor = vec4(mix(col, uFogC, f), mix(a, 1.0, f));
      }`,
  }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);
  await slice();

  // ---------------------------------------------------------------- the room (Blender: geometry + baked light): the wall, the table
  const roomMat = (U, mir) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, U, { uMir: { value: mir } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; varying vec3 vW, vN; varying vec2 vUv; varying float vMat;
      void main(){ vUv = uv; vMat = aMat; vN = normal; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uMir, uTop, uSel[10]; uniform vec3 uCam, uG; varying vec3 vW, vN; varying vec2 vUv; varying float vMat; ${FOG} ${HASH}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 N = normalize(vN), aN = abs(N); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm;
        if (uHas > 0.5) lm = texture2D(tLM, vUv).rgb * uGain;
        else lm = vec3(0.8, 0.5, 0.17) * (uTop > 0.5 ? 0.5 * aN.y + 0.05 : 0.1 + 0.5 * smoothstep(0.0, 4.9, pw.y));
        float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by a stack's green
        if (uTop > 0.5) lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 1.3, 1.2), gl);                  // green, never white
        else {
          lm = vec3(lm.r, min(lm.g, lm.r * 0.62), min(lm.b, lm.r * 0.2));                                    // the wall stays brass: the stacks' green does not reach it
          // night: the wall is lit only in pools, one under each bay's washer (x = 2.6 k, under the frieze), as the hall's wall is
          float bx = pw.x - 2.6 * floor(pw.x / 2.6 + 0.5), dy = max(4.84 - pw.y, 0.0), cw = 0.2 + 0.5 * dy;
          float pool = (1.0 - smoothstep(cw * 0.45, cw, abs(bx))) * smoothstep(0.0, 0.45, dy) * (0.25 + 0.75 * exp(-dy * 0.55));
          pool += 0.7 * exp(-bx * bx / 0.16) * exp(-pow((4.5 - pw.y) / 0.4, 2.0));                           // the crown under the washer
          lm *= 0.035 + 0.8 * pool * pool;                                                                    // round 2: darker between the pools, the pools tighter
        }
        float s = pw.x * aN.z + pw.z * aN.x + pw.z * aN.y;                                                   // brushed along the upright; along the table on its top
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col;
        if (vMat < 1.5) {
          float topF = uTop * step(0.5, aN.y) * step(0.9, pw.y);
          col = lm * (0.62 + 0.62 * brush + sheen * mix(1.2, 0.3, topF)) * mix(1.0, 0.66, topF);
          if (topF > 0.5) {                                                      // the table's top is polished: its lamps and its stacks stand in it
            vec3 I = -V; float rl = length(I.xz); float refl = 0.0;
            { vec3 P = pw + vec3(I.x, V.y, I.z) * ((${LAMPY.toFixed(1)} - pw.y) / max(V.y, 0.02));                   // where the mirrored ray meets the lamps' height: a bar every ${LAMPSTEP.toFixed(1)} m, drawn out across the brushing
              float bx = abs(fract((P.x - (${LAMP0.toFixed(2)})) / ${LAMPSTEP.toFixed(1)} + 0.5) - 0.5) * ${LAMPSTEP.toFixed(1)};
              float inRow = step(${(LAMP0 - 0.6).toFixed(2)}, P.x) * step(P.x, ${(LAMP0 + (NLAMP - 1) * LAMPSTEP + 0.6).toFixed(2)});
              col += vec3(1.0, 0.82, 0.56) * inRow * (1.0 - smoothstep(0.36, 0.5, bx)) * exp(-P.z * P.z / 0.5) * (0.35 + 0.65 * brush) * 0.5 * lm.r; }
            if (rl > 1e-3) { vec2 rd = I.xz / rl; float up = V.y / rl;
              for (int i = 0; i < 10; i++) {
                vec2 dd = vec2(${SX0.toFixed(2)} + float(i) * ${SSTEP.toFixed(2)}, ${TZ.toFixed(2)}) - pw.xz; float t = dot(dd, rd), miss = abs(dd.x * rd.y - dd.y * rd.x), hg = up * t;
                refl += step(0.0, t) * (1.0 - smoothstep(${(BW * 0.36).toFixed(3)}, ${(BW * 0.7).toFixed(3)}, miss)) * smoothstep(0.0, 0.03, hg) * (1.0 - smoothstep(${(BP * 10 - 0.05).toFixed(2)}, ${(BP * 10 + 0.01).toFixed(2)}, hg)) * (0.5 + 0.5 * step(0.22, fract(hg / ${BP.toFixed(2)}))) * uSel[i];
              } }
            col += uG * refl * (0.1 + 0.55 * pow(1.0 - V.y, 3.0)) * (0.5 + brush);
          }
        } else if (vMat < 2.5) col = lm * vec3(0.3, 0.33, 0.31) * (0.72 + 0.56 * h11(floor(pw.y * 320.0))) + lm * sheen * 0.8 + vec3(0.006, 0.008, 0.007) + sheen * vec3(0.03, 0.022, 0.012);   // dark machined metal
        else col = lm * 0.6;
        if (!gl_FrontFacing) col *= 0.05;                                                                    // the underside of the table, seen in the floor
        col *= 0.2 + 0.8 * smoothstep(0.4, 2.2, length(uCam - pw));                                          // what the camera brushes past stands back
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
      }`,
  });
  const wallU = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: 1.6 }, uTop: { value: 0 } });
  const tableU = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: 1.0 }, uTop: { value: 1 } });
  const piece = (name, U) => fetch(at('assets/room-proof/' + name + '.bin')).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
    for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([f[o + 3], f[o + 4]], i * 2); mt[i] = f[o + 5]; }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
    const a = new THREE.Mesh(geo, roomMat(U, 1)), b = new THREE.Mesh(geo, roomMat(U, -1)); b.scale.y = -1;
    a.frustumCulled = b.frustumCulled = false; scene.add(a, b); dirty = true;
  }).catch(() => {});
  const units = [piece('wall', wallU), piece('table', tableU)];
  const texLoader = new THREE.TextureLoader();
  const loadTex = (name, done) => texLoader.load(at('assets/room-proof/' + name), (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); dirty = true; });
  loadTex('room-wall.webp', (t) => { t.anisotropy = 4; wallU.tLM.value = t; wallU.uHas.value = 1; });
  loadTex('room-table.webp', (t) => { t.anisotropy = 8; tableU.tLM.value = t; tableU.uHas.value = 1; });
  loadTex('room-floor.webp', (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tFloor.value = t; floorU.uHas.value = 1.15; });
  await slice();

  // ---------------------------------------------------------------- boxes by the hundred (one draw each, and its image in the floor)
  const boxVS = /* glsl */`attribute vec4 aCol; attribute vec4 aAux; varying vec3 vW, vN, vL, vS; varying vec4 vCol, vAux;
    void main(){ vL = position; vN = normal; vCol = aCol; vAux = aAux; vS = vec3(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz), length(instanceMatrix[2].xyz));
      vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  // kind 0: light that is a thing (additive). kind 1: a block: lit from inside (aAux.y 0) or brass under the lamps (1);
  // aAux.x opens it to its edges (an open block: counted, not filled), aAux.z dashes the edges (eliminated)
  const boxFS = (kind) => /* glsl */`
    uniform vec3 uCam; uniform float uMir; varying vec3 vW, vN, vL, vS; varying vec4 vCol, vAux; ${FOG} ${HASH}
    void main(){
      if (vW.y * uMir < 0.0) discard;
      float d = length(uCam - vW); vec3 col;
      ${kind === 0 ? 'col = vCol.rgb * vCol.a * (0.1 + 0.9 * smoothstep(0.5, 2.4, d));' : /* glsl */`
      vec3 aN = abs(vN), dE = (0.5 - abs(vL)) * vS;
      float de = aN.y > 0.5 ? min(dE.x, dE.z) : aN.x > 0.5 ? min(dE.y, dE.z) : min(dE.x, dE.y);
      float lw = 0.0016 + 0.0007 * d, line = 1.0 - smoothstep(lw, lw + fwidth(de) + 1e-5, de);
      float top = step(0.5, vN.y), front = step(0.5, vN.z), open = vAux.x;
      if (open > 0.5) {
        if (line < 0.25) discard;
        col = vCol.rgb * vCol.a * (open * 2.0 - 1.0);
      } else if (vAux.y < 0.5) {
        float body = 0.5 + 0.3 * top + 0.14 * front + 0.18 * (vL.y + 0.5);
        col = vCol.rgb * vCol.a * (body + line * 0.45) * (1.0 - open * 2.0);
      } else {
        float brush = 0.92 + 0.08 * h11(floor(vW.x * 150.0 + vW.z * 90.0) + vAux.w * 7.0);
        float lit = 0.07 + 0.93 * top + (0.2 + 0.2 * (vL.y + 0.5)) * front + 0.04 * aN.x;
        col = (vCol.rgb * lit * brush + vec3(1.0, 0.84, 0.6) * line * (0.1 + 0.22 * top)) * vCol.a * (1.0 - open * 2.0);
      }`}
      gl_FragColor = vec4(mix(col * (uMir < 0.0 ? ${kind === 0 ? '0.14' : '0.62'} : 1.0), uFogC, fogF(d)), 1.0);
    }`;
  const boxU = u({});
  const boxes = (n, kind) => {
    const geo = new THREE.BoxGeometry(1, 1, 1), glow = kind === 0;
    const col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4), aux = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4);
    geo.setAttribute('aCol', col); geo.setAttribute('aAux', aux);
    const mk = (mir) => new THREE.ShaderMaterial(Object.assign({ uniforms: Object.assign({}, boxU, { uMir: { value: mir } }), vertexShader: boxVS, fragmentShader: boxFS(kind), side: THREE.DoubleSide }, glow ? { blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true } : {}));
    const a = new THREE.InstancedMesh(geo, mk(1), n), b = new THREE.InstancedMesh(geo, mk(-1), n);
    b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; if (glow) a.renderOrder = b.renderOrder = 3;
    scene.add(a, b);
    const M = a.instanceMatrix.array; M.fill(0);
    return {
      n, col, aux,
      put(i, x, y, z, sx, sy, sz) { const o = i * 16; M[o] = sx; M[o + 5] = sy; M[o + 10] = sz; M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; },
      tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
      aux4(i, a0, a1, a2, a3) { const o = i * 4; aux.array[o] = a0; aux.array[o + 1] = a1; aux.array[o + 2] = a2; aux.array[o + 3] = a3; },
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; aux.needsUpdate = true; },
    };
  };

  // the pendant lamps over the table, and the lines they hang on
  { const lamps = boxes(NLAMP * 2, 0);
    for (let k = 0; k < NLAMP; k++) { const x = LAMP0 + k * LAMPSTEP; lamps.put(k, x, LAMPY, 0, 0.86, 0.018, 0.045); lamps.tint(k, LAMP, 2.4); lamps.put(NLAMP + k, x, LAMPY + 2.0, 0, 0.006, 4.0, 0.006); lamps.tint(NLAMP + k, LAMP, 0.05); }
    lamps.done(); }

  // ---------------------------------------------------------------- the sessions: a stack for each, as the record says
  const NB = rec ? rec.nb : 0, PER = NB + 1;
  const stacks = rec ? boxes(NSES * PER, 1) : null;
  const G0 = lin('#2B9468'), G1 = lin('#63D9A6'), tmpV = new THREE.Vector3();
  const FLOOR_Y = BY0 + NB * BP + 0.003;
  const line = boxes(2 + NSES * 3 + 2, 0);                         // the floor's line; the regime's trace on the table: a segment, a mark and a riser a session; the thread and its node
  const I_SEG = 2, I_DOT = 2 + NSES, I_RISE = 2 + NSES * 2, I_THREAD = 2 + NSES * 3;
  const NAVZ = 0.25, SIDEZ = 0.105, TRY = TOP + 0.0145;
  if (rec) {
    line.put(0, 0.2, FLOOR_Y, TZ, NSES * SSTEP + 0.5, 0.008, 0.008); line.tint(0, GREEN, 1.5);
    line.put(1, 0, TRY, NAVZ, NSES * SSTEP, 0.002, 0.006); line.tint(1, PAPER, 0.1);                 // NAV
    rec.sessions.forEach((s, i) => {
      const z = NAVZ - s.side * SIDEZ, nx = rec.sessions[i + 1];
      line.put(I_SEG + i, SX(i), TRY, z, SSTEP, 0.002, 0.008); line.put(I_DOT + i, SX(i), TRY + 0.001, z, 0.034, 0.003, 0.034);
      if (nx && nx.side !== s.side) { line.put(I_RISE + i, SX(i) + SSTEP / 2, TRY, NAVZ - (s.side + nx.side) * SIDEZ / 2, 0.008, 0.002, Math.abs(nx.side - s.side) * SIDEZ); line.tint(I_RISE + i, PAPER, 0.28); }
    });
  }
  let born = -1;                                                   // when the room first drew: one wave of light runs along the row, then it is still
  function drawStacks(t) {
    if (!rec) return;
    const e0 = reduced || born < 0 ? 99 : t - born;
    rec.sessions.forEach((s, i) => {
      const k = rowLit[i] * (1 + 0.6 * Math.exp(-Math.pow(e0 * 5.5 - 2.5 - i, 2) / 2.2));
      for (let b = 0; b <= NB; b++) {
        const j = i * PER + b;
        if (b === NB) {                                           // above the floor: one open block (the value above it is not published)
          if (!s.above) { stacks.put(j, 0, -9, 0, 0, 0, 0); continue; }
          stacks.put(j, SX(i), BY0 + NB * BP + 0.02 + BH / 2, TZ, BW, BH, BW); stacks.tint(j, HOT, 0.85 * Math.min(k, 1.25)); stacks.aux4(j, 1, 0, 0, i);
        } else {
          stacks.put(j, SX(i), BY0 + b * BP + BH / 2, TZ, BW, BH, BW);
          if (b < s.filled) { stacks.tint(j, tmpV.copy(G0).lerp(G1, NB > 1 ? b / (NB - 1) : 1), 1.55 * k); stacks.aux4(j, 0, 0, 0, i); } else { stacks.tint(j, PAPER, 0.22); stacks.aux4(j, 1, 0, 0, i); }
        }
      }
      line.tint(I_SEG + i, PAPER, 0.3 + 0.5 * Math.max(selK[i] - 1, 0)); line.tint(I_DOT + i, PAPER, 0.75 + 0.8 * Math.max(selK[i] - 1, 0));
    });
    stacks.done();
  }

  // ---------------------------------------------------------------- words in the room: prints (the film's own), and what is written on the table
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all([document.fonts.load('500 64px "IBM Plex Mono"'), document.fonts.load('400 64px "IBM Plex Mono"')]).catch(() => {}) : Promise.resolve();
  const textTex = (text, { px = 96, weight = 500, ls = 0.16 } = {}) => {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'); const font = `${weight} ${px}px "IBM Plex Mono", ui-monospace, monospace`;
    c.font = font; const adv = c.measureText('M').width * (1 + ls); const w = Math.ceil(adv * text.length + px * 0.4), h = Math.ceil(px * 1.5);
    cv.width = w; cv.height = h; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], px * 0.2 + i * adv, h * 0.52);
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; return { t, ar: w / h };
  };
  const print = (text, { h = 0.5, at: p, flat = true, ink = false, k = 0.5, align = 0, opt } = {}) => {
    const { t, ar } = textTex(text, opt); const w = h * ar;
    const mat = ink ? new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })
      : new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(PAPER.x * k, PAPER.y * k, PAPER.z * k), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    if (flat) m.rotation.x = -Math.PI / 2;
    m.position.set(p[0] + align * w / 2, p[1], p[2]); m.renderOrder = 2; scene.add(m); return m;
  };
  const up = (s) => s.toUpperCase();
  let wallPrint = null;
  fontsReady.then(() => {
    if (!rec) return;
    const count = (sd) => rec.sessions.filter((s) => s.side === sd).length;
    if (rec.lifecycle) wallPrint = print(up(rec.lifecycle), { h: 0.2, at: [0, 2.78, WALL_Z + 0.012], flat: false, ink: true, opt: { ls: 0.34 } });   // on the wall behind the row, in its middle bay
    // the page's own qualifier, on the table's edge under the sessions it qualifies
    const hedge = said(document.querySelector('.pf-lc-hedge'));
    if (hedge) print(up(hedge), { h: 0.068, at: [0, 0.782, TD - 0.06 + 0.004], flat: false, k: 0.5, opt: { px: 72, weight: 400, ls: 0.2 } });
    // the chart's own labels, at the near end of the row
    // round 2: in the row's own gutter, at its left, as the chart sets them
    const xe = SX(NSES - 1) + 0.5, xs = SX(0) - BW / 2 - 0.09, small = { flat: false, align: -1, k: 0.66, opt: { px: 72, weight: 400, ls: 0.12 } };
    print('FLOOR  ' + rec.floor + ' ' + up(rec.unit), Object.assign({ h: 0.085, at: [xs, FLOOR_Y - 0.075, TZ] }, small));
    print('0', Object.assign({ h: 0.075, at: [xs, BY0 + 0.04, TZ] }, small, { k: 0.45 }));
    if (rec.sessions.some((s) => s.above)) { print('ABOVE THE FLOOR', Object.assign({ h: 0.078, at: [xs, FLOOR_Y + 0.15, TZ] }, small)); print('EXACT VALUE NOT PUBLISHED', Object.assign({ h: 0.064, at: [xs, FLOOR_Y + 0.07, TZ] }, small, { k: 0.48 })); }
    const lay = { h: 0.058, k: 0.5, align: 1, opt: { px: 72, weight: 400, ls: 0.14 } };
    print('PREMIUM  ' + count(1), Object.assign({ at: [xe - 0.14, TRY, NAVZ - SIDEZ] }, lay)); print('NAV', Object.assign({ at: [xe - 0.14, TRY, NAVZ] }, lay, { k: 0.3 })); print('DISCOUNT  ' + count(-1), Object.assign({ at: [xe - 0.14, TRY, NAVZ + SIDEZ] }, lay));
    // a plate a session, standing at the table's front under its stack, read from where the camera stands: the day's
    // number, as the chart's row of days writes it, and a tick where the broker confirmed it and it settled
    rec.sessions.forEach((s, i) => {
      const cv = document.createElement('canvas'), c = cv.getContext('2d'); cv.width = 256; cv.height = 128;
      c.fillStyle = '#F5F2EC'; c.textBaseline = 'middle'; c.textAlign = 'center';
      const num = (/(\d+)\s*$/.exec(s.day) || [])[1] || String(i + 1).padStart(2, '0');
      c.font = '500 64px "IBM Plex Mono", ui-monospace, monospace'; c.fillText(num, 128, 38);
      if (s.ok) { c.strokeStyle = '#7BE3B4'; c.lineWidth = 9; c.lineCap = 'round'; c.lineJoin = 'round'; c.beginPath(); c.moveTo(104, 98); c.lineTo(122, 115); c.lineTo(156, 80); c.stroke(); }
      const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.15), new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(0.62, 0.62, 0.6), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
      m.rotation.x = -0.32; m.position.set(SX(i), TOP + 0.08, 0.5); m.renderOrder = 2; scene.add(m);
    });
    // the two trays named as the page's rows name them, each with its total; the index's own line on the table's edge beneath
    if (cost) {
      const rows = Array.from(document.querySelectorAll('[data-cost] .cost-row')), name = (k) => rows[k] ? up(said(rows[k].querySelector('.cost-lab')) + '  ' + said(rows[k].querySelector('.cost-val'))) : '';
      const tl = { h: 0.11, flat: true, k: 0.8, opt: { px: 84, weight: 500, ls: 0.14 } }, zl = COST.z0 + 10 * COST.step + 0.07;
      if (name(0)) print(name(0), Object.assign({ at: [COST.ax, TOP + 0.0135, zl] }, tl));
      if (name(1)) print(name(1), Object.assign({ at: [COST.bx, TOP + 0.0135, zl] }, tl));
      const ill = said(document.querySelector('[data-cost] figcaption'));
      if (ill) print(up(ill), { h: 0.062, at: [(COST.ax + COST.bx) / 2, 0.782, TD - 0.06 + 0.004], flat: false, k: 0.6, opt: { px: 72, weight: 400, ls: 0.16 } });
    }
    // the three records are named by the page's own words under each (.rp-dl), not engraved too: two copies of a name read as a smudge
    dirty = true;
  });
  await slice();

  // ---------------------------------------------------------------- the three records of each session: brass leaves, drawn as the page draws them
  const leafMat = (tex, mir) => new THREE.ShaderMaterial({
    uniforms: u({ tInk: { value: tex }, uMir: { value: mir } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`varying vec3 vW, vN; varying vec2 vUv; void main(){ vUv = uv; vN = normal; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tInk; uniform vec3 uCam; uniform float uMir; varying vec3 vW, vN; varying vec2 vUv; ${FOG} ${HASH}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 pw = vec3(vW.x, abs(vW.y), vW.z); float front = step(0.5, vN.z), d = length(uCam - pw);
        float brush = 0.8 + 0.2 * h11(floor(vW.x * 170.0)) ;
        float lit = 0.2 + 0.34 * smoothstep(${LEAF.y0.toFixed(2)}, ${(LEAF.y0 + LEAF.h).toFixed(2)}, pw.y) + 0.2 * exp(-pow(fract((pw.x - (${LAMP0.toFixed(2)})) / ${LAMPSTEP.toFixed(1)} + 0.5) - 0.5, 2.0) * 9.0);
        vec3 brass = vec3(0.88, 0.56, 0.17) * lit * brush * mix(0.22, 1.0, front);
        float ink = texture2D(tInk, vUv).r * front;
        vec2 e2 = abs(vUv - 0.5) * 2.0; float rim = smoothstep(0.972, 1.0, max(e2.x, e2.y)) * front;
        vec3 col = brass * (1.0 - ink * 0.86) + rim * vec3(0.5, 0.36, 0.14) * lit;
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.62 : 1.0), uFogC, fogF(d)), 1.0);
      }`,
  });
  const sheets = Array.from(host.querySelectorAll('.pf-sheet svg')).slice(0, 3);
  const blank = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); blank.needsUpdate = true;
  sheets.forEach((svg, i) => {
    // the page's own drawing of the sheet (its front leaf, 88 x 114 at 0,12 of the viewBox), in ink; the thread and the chosen row are light, drawn below
    const cv = document.createElement('canvas'), c = cv.getContext('2d'), S = 6; cv.width = 88 * S; cv.height = 114 * S;
    c.fillStyle = '#000'; c.fillRect(0, 0, cv.width, cv.height); c.setTransform(S, 0, 0, S, 0, -12 * S); c.strokeStyle = c.fillStyle = '#fff'; c.lineCap = 'butt';
    for (const el of svg.children) {
      const cl = el.classList;
      if (cl.contains('pf-th') || cl.contains('pf-bk')) continue;
      if (el.tagName === 'path') { c.lineWidth = cl.contains('hp-strong') ? 1.15 : 0.72; try { c.stroke(new Path2D(el.getAttribute('d'))); } catch (e) { /* a path this browser cannot read is left out */ } }
      else if (el.tagName === 'rect' && cl.contains('pf-nd')) c.fillRect(+el.getAttribute('x'), +el.getAttribute('y'), +el.getAttribute('width'), +el.getAttribute('height'));
    }
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8;
    const geo = new THREE.BoxGeometry(LEAF.w, LEAF.h, 0.05);
    // the leaves behind it, as many as the page draws (each a step back, up and across, as on the page)
    const back = Array.from(svg.children).filter((el) => el.classList.contains('pf-bk')).length;
    for (let k = 0; k <= back; k++) {
      const tx = k ? blank : t, a = new THREE.Mesh(geo, leafMat(tx, 1)), b = new THREE.Mesh(geo, leafMat(tx, -1));
      a.position.set(DOCS[i] + k * 0.055, LEAF.y0 + LEAF.h / 2 + k * 0.055, -k * 0.075); b.position.copy(a.position); b.position.y *= -1; b.scale.y = -1; scene.add(a, b);
    }
  });
  const rowY = (i) => LEAF.y0 + LEAF.h * (1 - (33 + 9 * i + 4.5 - 12) / 114);   // the row of session i on each sheet (proof.js: row k at 33 + 9k of the drawing)
  const NODE_X = DOCS[2] - LEAF.w / 2 + LEAF.w * 13 / 88;
  let threadY = rowY(Math.max(NSES - 1, 0));
  function drawThread() {
    if (!sheets.length || !rec) return;
    const x0 = DOCS[0] - LEAF.w / 2 - 0.5;
    line.put(I_THREAD, (x0 + NODE_X) / 2, threadY, 0.031, NODE_X - x0, 0.007, 0.004); line.tint(I_THREAD, GREEN, 1.7);
    line.put(I_THREAD + 1, NODE_X, threadY + 0.045, 0.032, 0.048, 0.048, 0.004); line.tint(I_THREAD + 1, HOT, 1.9);
  }
  await slice();

  // ---------------------------------------------------------------- the cost index as blocks: what a traditional stack carries, and what the agentic one keeps
  // the hundred places of the index, ten by ten, filled component by component from the back row (the weights of [data-cost]);
  // the left tray is the traditional stack, whole; the right one the agentic stack: as the station comes its blocks go, the
  // eliminated components whole, the reduced ones down to what they keep, and each block that goes leaves its place open
  const NC = cost ? cost.base.reduce((a, b) => a + b, 0) : 0, costB = cost ? boxes(NC * 2 + cost.base.length, 1) : null;
  const BRASSES = ['#B98A3C', '#C9963F', '#E0AE52', '#F0C870'].map((h) => lin(h));
  const cells = []; if (cost) cost.base.forEach((n, r) => { for (let b = 0; b < n; b++) cells.push({ r, b }); });
  const cellAt = (tx, c) => [tx - 4.5 * COST.step + (c % 10) * COST.step, COST.z0 + Math.floor(c / 10) * COST.step];
  const costNow = { total: NC, whole: NC, open: 0, kept: cost ? cost.keep.reduce((a, k) => a + Math.floor(k), 0) : 0, gone: cost ? cost.keep.filter((k) => !(k > 0)).length : 0 };
  if (cost) cells.forEach((q, c) => { const [x, z] = cellAt(COST.ax, c); costB.put(c, x, COST.y + COST.b / 2, z, COST.b, COST.b, COST.b); costB.tint(c, BRASSES[q.r % 4], 1.25); costB.aux4(c, 0, 1, 0, q.r); });
  function drawCost(p) {
    if (!cost) return;
    let open = 0;
    cells.forEach((q, c) => {
      const keep = cost.keep[q.r], j = NC + c, col = BRASSES[q.r % 4], gone = !(keep > 0), [x, z] = cellAt(COST.bx, c);
      if (keep - q.b >= 1) { costB.put(j, x, COST.y + COST.b / 2, z, COST.b, COST.b, COST.b); costB.tint(j, col, 1.25); costB.aux4(j, 0, 1, 0, q.r); return; }
      const o = clamp((p - 0.06 - 0.66 * (c / Math.max(NC - 1, 1))) / 0.2);                                 // from the back row to the front
      if (o > 0.5) open++;
      const hh = lerp(COST.b, 0.004, o * o * (3 - 2 * o));                                                   // a block that goes leaves its place on the tray, open
      costB.put(j, x, COST.y + hh / 2, z, COST.b, hh, COST.b);
      if (o > 0.5) { costB.tint(j, gone ? PAPER : col, gone ? 0.36 : 0.66); costB.aux4(j, o, 1, 0, q.r); } else { costB.tint(j, col, 1.25); costB.aux4(j, o, 1, 0, q.r); }
    });
    // the part of a block that is kept (3.3 of 10): it stands inside its open place
    cost.base.forEach((n, r) => {
      const keep = cost.keep[r], first = Math.floor(keep), part = keep - first, jp = NC * 2 + r;
      const c = cells.findIndex((q) => q.r === r && q.b === first);
      if (part > 0.01 && first < n && c >= 0) { const o = clamp((p - 0.72) / 0.2), w = COST.b * lerp(1, part, o), [x, z] = cellAt(COST.bx, c); costB.put(jp, x - (COST.b - w) / 2, COST.y + COST.b * 0.49, z, w * 0.98, COST.b * 0.98, COST.b * 0.98); costB.tint(jp, BRASSES[r % 4], 1.25 * sstep(0.4, 0.6, o)); costB.aux4(jp, 0, 1, 0, r); }
      else costB.put(jp, 0, -9, 0, 0, 0, 0);
    });
    costNow.open = open; costNow.whole = NC - open;
    costB.done();
  }
  await slice();

  // dust in the lamps' light (one draw)
  const dustU = u({ uPx: { value: 900 } });
  { const n = phone ? 260 : 520, rnd = rng(77), pos = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const pts = new THREE.Points(geo, new THREE.ShaderMaterial({ uniforms: dustU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`uniform float uTime, uPx; uniform vec3 uCam; varying float vA; ${FOG}
        void main(){ vec3 box = vec3(16.0, 3.4, 7.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.4; p.y += uTime * 0.012;
          p.xz = mod(p.xz - uCam.xz + box.xz * 0.5, box.xz) - box.xz * 0.5 + uCam.xz; p.y = mod(p.y, box.y) + 0.2;
          float lit = exp(-p.z * p.z * 0.6) * smoothstep(0.9, 2.9, p.y);                                    // under the lamps
          vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
          vA = (0.05 + lit * 0.5) * (1.0 - fogF(d)) * smoothstep(0.4, 1.6, d); gl_PointSize = clamp(0.018 * uPx / d, 1.0, 5.0); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: /* glsl */`varying float vA; void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q); if (r > 1.0) discard; gl_FragColor = vec4(vec3(1.0, 0.86, 0.66) * vA * exp(-r * 3.0), 1.0); }` }));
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
    uFade: { value: 0 }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0, 0.6, 0, 0) }, uTop: { value: 0.08 },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uFade, uTop; uniform vec4 uScrim; uniform vec3 uInk; varying vec2 vUv;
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
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.6, uScrim.w + 1e-4, vUv.y)) * step(1e-3, uScrim.w) * 0.9;
        c *= 1.0 - clamp(sc, 0.0, 0.92);                                                // where the words stand, the room is quieter
        c *= 1.0 - 0.94 * smoothstep(1.0 - uTop * 2.3, 1.0 - uTop * 1.02, vUv.y);            // and under the page's own bar (no lamp crosses its words)
        c *= uExposure * 1.2;
        c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
        c = film(c);
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c, uInk, uFade);                                                        // the room stands back as the page below rises over it
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l))) * (1.0 - uFade * 0.6);
        gl_FragColor = vec4(c, 1.0);
      }`);

  let W = 2, H = 2, quality = 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NBL = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false);
    [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
    sceneRT = rt(W, H, true); bd = []; bu = [];
    for (let i = 0; i < NBL; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
    devU.uRes.value.set(W, H); camera.aspect = W / H; dirty = true;
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
    measureRoom();
  }

  // ---------------------------------------------------------------- the camera's line
  const dwell = (sv) => { if (sv >= 3) return sv; const i = Math.floor(sv), f = sv - i, x = clamp((f - 0.13) / 0.74); return i + x * x * x * (x * (x * 6 - 15) + 10); };
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(); let cfov = 28, ccx = 0.5, ccy = 0.5;
  // where each station's thing stands on the screen: the part the words leave free (wide: beside them; narrow: above them).
  // Station 0 puts the row behind the chart (the chart is the evidence on the first screen); at the sessions the row comes
  // out from behind it to the left, square on, and the chart stays where it was
  let L = { gx: 0.07, cl: 0.52, cr: 0.95, ct: 0.2, cb: 0.85, wr: 0.48 };
  const box = (el) => { const r = el.getBoundingClientRect(), sr = stage.getBoundingClientRect(), y = topIn(el); return { l: (r.left - sr.left) / CW, r: (r.right - sr.left) / CW, t: y / CH, b: (y + el.offsetHeight) / CH }; };
  function measureRoom() {
    const rec0 = host.querySelector('.pf-record'), cont = host.querySelector('#performance > .container'), ch = host.querySelector('#economics .ch-head') || host.querySelector('#verification .ch-head');
    if (rec0) { const b = box(rec0); L.cl = b.l; L.cr = b.r; L.ct = b.t; L.cb = b.b; }
    if (cont) { const r = cont.getBoundingClientRect(), sr = stage.getBoundingClientRect(); L.gx = (r.left - sr.left + parseFloat(getComputedStyle(cont).paddingLeft || 0)) / CW; }
    if (ch) { const r = ch.getBoundingClientRect(), sr = stage.getBoundingClientRect(); L.wr = (r.right - sr.left) / CW; }
  }
  const rectAt = (k, mode, top) => {
    if (mode === 'plain') return [0.06, 0.94, 0.1, 0.9];
    if (mode === 'portrait') { const b = 1 - wordsS - 0.012 - (k === 2 ? 0.045 : 0); return [0.035, 0.965, top + 0.012, Math.max(b, top + 0.12)]; }
    if (k === 0) return [L.cl + 0.03, L.cr - 0.03, L.ct + 0.08, L.cb - 0.06];
    if (k === 1) return [L.gx, L.cl - 0.06, Math.max(0.3, L.ct + 0.17), Math.min(0.9, L.cb + 0.02)];   // the row clear of the chart's ground
    if (k === 2) return [L.wr + 0.045, 0.965, top + 0.07, 0.78];
    return [L.wr + 0.045, 0.965, top + 0.1, 0.87];
  };
  const subjOf = (k) => (k <= 1 ? SUBJ.row : k === 2 ? SUBJ.docs : SUBJ.cost);
  const camK = (k, mode, top) => {
    const S = subjOf(k), R = rectAt(k, mode, top), fov = mode === 'portrait' ? 40 : 28, tv = Math.tan(fov * Math.PI / 360), th = tv * (CW / Math.max(CH, 1));
    const D = Math.max(S.hw / (th * Math.max(R[1] - R[0], 0.05)), S.hh / (tv * Math.max(R[3] - R[2], 0.05))) * 1.06;
    return { c: S.c, dir: S.dir, D, fov, cx: (R[0] + R[1]) / 2, cy: (R[2] + R[3]) / 2 };
  };
  function camAt(sw, mode, top) {
    const k0 = clamp(Math.floor(sw), 0, 3), k1 = clamp(k0 + 1, 0, 3), t = k0 === k1 ? 0 : clamp(sw - k0);
    const a = camK(k0, mode, top), b = camK(k1, mode, top);
    const D = lerp(a.D, b.D, t), dx = lerp(a.dir[0], b.dir[0], t), dy = lerp(a.dir[1], b.dir[1], t), dz = lerp(a.dir[2], b.dir[2], t), dl = Math.hypot(dx, dy, dz);
    ct.set(lerp(a.c[0], b.c[0], t), lerp(a.c[1], b.c[1], t), lerp(a.c[2], b.c[2], t));
    cp.set(ct.x + dx / dl * D, ct.y + dy / dl * D, ct.z + dz / dl * D);
    cfov = lerp(a.fov, b.fov, t); ccx = lerp(a.cx, b.cx, t); ccy = lerp(a.cy, b.cy, t);
  }

  // ---------------------------------------------------------------- the chart's choice, in the room (the chart is the instrument: the room follows it, and a stack pointed at chooses in the chart)
  let sel = -1, rowSel = NSES - 1, lanes = [], lanesBox = null, selLean = 0, selX = 0, tagW = 0;
  const readSel = () => {
    lanes = chart ? Array.from(chart.querySelectorAll('.pf-lane')) : []; lanesBox = chart && chart.querySelector('.pf-lanes');
    const i = lanes.findIndex((l) => l.classList.contains('is-on')); if (i === sel) return;
    sel = i; dirty = true; if (i >= 0) rowSel = i;                  // the thread keeps the last session in hand, as the page's own record line does
    if (tagEl && rec && sel >= 0 && rec.sessions[sel]) { const x = rec.sessions[sel], b = tagEl.querySelector('b'), it = tagEl.querySelector('i'); if (b) b.textContent = x.day; if (it) it.textContent = mqNarrow.matches ? x.regime : x.regime + ' · ' + x.confirmation + ' · ' + x.status; tagW = 0; }   // on a narrow screen the chart's caption reads the rest
  };
  if (chart) { new MutationObserver(readSel).observe(chart, { subtree: true, attributes: true, attributeFilter: ['class'], childList: true }); readSel(); }
  const selWant = (i) => (sel < 0 ? 1 : i === sel ? 1.5 : 0.4);

  let time = 4.0, last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, hover = -1, wordsS = wordsF, costDone = null, scrimK = 1;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), rowPlane = new THREE.Plane(new THREE.Vector3(0, 0, 1), -TZ), hit = new THREE.Vector3(), tmp = new THREE.Vector3();

  // the three records' names, under each leaf, read where the leaves are (the list at the left names them too)
  const docLabs = Array.from(host.querySelectorAll('.pf-doc h3')).slice(0, 3).map((h3) => { const e = document.createElement('span'); e.className = 'rp-dl'; e.setAttribute('aria-hidden', 'true'); e.textContent = said(h3); stage.appendChild(e); return e; });
  const scr = (x, y, z) => { tmp.set(x, y, z).project(camera); return [(tmp.x * 0.5 + 0.5) * CW, (-tmp.y * 0.5 + 0.5) * CH, tmp.z]; };
  let tagH = 0;
  function placeTag(sv) {
    if (tagEl) {
      // the chosen session's name rides on its stack at the sessions; past them, the record's own line names it
      let o = sel >= 0 && rec && sv >= 0.5 && sv < 1.5 ? 1 : 0;
      if (o) {
        const [px, py, pz] = scr(SX(sel), FLOOR_Y + 0.15, TZ);
        if (pz >= 1 || px < 0 || px > CW) o = 0;
        else {
          if (!tagW) { tagW = tagEl.offsetWidth; tagH = tagEl.offsetHeight; }
          const pad = 12;
          tagEl.style.transform = `translate3d(${clamp(px - tagW / 2, pad, Math.max(pad, CW - pad - tagW)).toFixed(1)}px,${Math.max(py - tagH - 10, CH * devU.uTop.value + 10).toFixed(1)}px,0)`;
        }
      }
      tagEl.style.visibility = o ? 'visible' : 'hidden';
    }
    // the records' names stand under their leaves while the verification's words are on screen, and only where the
    // picture is free (never over the words at the left, never cut by the frame's edge)
    const at2 = sv >= 1.5 && sv < 2.5, wide = !mqNarrow.matches, xMin = wide ? L.wr * CW + 16 : 8;
    docLabs.forEach((e, i) => {
      if (!at2) { e.style.visibility = 'hidden'; return; }
      const [px, py] = scr(DOCS[i] + 0.03, LEAF.y0 - 0.045, 0.06), [qx] = scr(DOCS[i] + 0.03 + LEAF.w / 2, LEAF.y0 - 0.045, 0.06), w = Math.max(2 * (qx - px), 60);
      const ok = px - w / 2 >= xMin && px + w / 2 <= CW - 8 && py > 0 && py < CH - 40;
      e.style.width = w.toFixed(0) + 'px'; e.style.transform = `translate3d(${(px - w / 2).toFixed(1)}px,${py.toFixed(1)}px,0)`; e.style.visibility = ok ? 'visible' : 'hidden';
    });
  }

  function render(t, sv) {
    if (frames % 40 === 0) { measureParts(); measureRoom(); }        // the chart and the cost rows are built by proof.js, the fonts arrive late
    const portrait = mqNarrow.matches, sw = dwell(clamp(sv, 0, SMAX)), plain = api.plain, top = devU.uTop.value;
    wordsS += (wordsF - wordsS) * (reduced || api.hold != null ? 1 : 0.12);
    camAt(sw, plain ? 'plain' : portrait ? 'portrait' : 'wide', top);
    const idle = reduced ? 0 : 1;
    selLean += ((sel >= 0 ? 1 : 0) - selLean) * (reduced ? 1 : 0.08);
    // a slow drift, and the pointer, move the lens and what it looks at together: the camera never turns, so the row stays square
    const ox = Math.sin(t * 0.21) * 0.05 * idle + ptrSX * 0.1, oy = Math.sin(t * 0.17 + 1.3) * 0.022 * idle + ptrSY * 0.05;
    cp.x += ox; ct.x += ox; cp.y += oy; ct.y += oy;
    camera.fov = cfov;
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    camera.setViewOffset(W, H, (0.5 - ccx) * W, (0.5 - ccy) * H, W, H);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position);
    dustU.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    // the stacks: the chosen one more lit, the others less; a slow breath along the row
    // each exhibit is lit while the reader stands at it: past the sessions their light goes down
    // on the first screen the chart is the evidence and the row behind it stands dark; it lights as it comes out beside the chart
    const rowK = (1 - 0.88 * sstep(1.4, 1.9, sv)) * (portrait ? 1 : 0.1 + 0.9 * sstep(0.3, 0.8, sv));   // (on a phone the row stands above the words, in sight: lit from the start)
    for (let i = 0; i < 10; i++) { const want = selWant(i) * (1 + 0.035 * idle * Math.sin(t * 0.9 - i * 0.55)); selK[i] += (want - selK[i]) * (reduced ? 1 : 0.16); rowLit[i] = selK[i] * rowK; }
    G.uSel.value = rowLit; floorU.uRow.value = rowK; line.tint(0, GREEN, 1.5 * rowK); if (wallPrint) wallPrint.material.opacity = rowK * sstep(0.25, 0.75, sv);   // the wall's inscription is read from the sessions' station (on the first screen it would stand cut at the picture's edge)
    drawStacks(t);
    threadY += (rowY(rowSel) - threadY) * (reduced ? 1 : 0.2); drawThread(); line.done();
    { const cp = reduced ? (sv > 2.5 ? 1 : 0) : sstep(2.58, 3.02, sv); drawCost(cp); const done = cp > 0.93; if (done !== costDone) { costDone = done; host.classList.toggle('cost-done', done); } }   // the word "Eliminated" arrives when its row has emptied, as on the page's own rows
    // the words' side is quiet; on a phone the words stand under the picture
    // wide: the left is quiet where words stand there (the first screen, the verification, the cost); at the sessions the
    // left is the row's, and the chart brings its own ground
    const leftWords = parts.some((p, i) => i !== 1 && p.o > 0.5) ? 1 : 0;
    scrimK += (leftWords - scrimK) * (reduced || api.hold != null ? 1 : 0.14);
    if (plain) devU.uScrim.value.set(0, 0, 0, 0);
    else if (portrait) devU.uScrim.value.set(0, 0, 0, Math.min(wordsS * 1.3, 0.98) * (0.55 + 0.45 * wordsO));
    else devU.uScrim.value.set(Math.max(L.wr - 0.06, 0.3), Math.max(L.wr, 0.44) + 0.1, 0.93 * scrimK, 0);   // the whole column of words stands on the quiet side (no lit brass under a line of text)
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NBL; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NBL - 2; i >= 0; i--) { const src = i === NBL - 2 ? bd[NBL - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    pass(developMat, null);
    placeTag(sv);
  }

  function begin() { if (started) return; started = true; born = time; host.classList.add('is-on'); }
  const settling = () => { for (let i = 0; i < NSES; i++) if (Math.abs(selK[i] - selWant(i)) > 0.06) return true; return Math.abs(threadY - rowY(rowSel)) > 0.002 || Math.abs((sel >= 0 ? 1 : 0) - selLean) > 0.02; };
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  let parked = false;
  const rouse = () => { if (parked) { parked = false; requestAnimationFrame(loop); } };
  function loop(now) {
    if (!visible || !onScreen) { parked = true; last = 0; return; }
    requestAnimationFrame(loop);
    if (!visible || !onScreen || api.frozen || host.classList.contains('is-off')) { last = 0; return; }
    const real = last ? (now - last) / 1000 : 0.016, dt = Math.min(real, 0.1); last = now;
    sTarget = api.hold != null ? api.hold : scrollS();
    ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3));
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = Math.min(Math.round(sTarget), 3); s = liveS = sTarget; updateDom(sTarget);
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if ((dirty || settling()) && !swapping) { render(time, shown); dirty = false; begin(); }
      return;
    }
    // the camera follows the scroll with a short ease; where frames are slow (software rendering) it keeps up by the real time passed
    const before = s; s += (sTarget - s) * (1 - Math.exp(-Math.max(dt, Math.min(real, 1)) * 6.5)); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    liveS = s;
    const moving = Math.abs(s - before) > 1e-5 || Math.abs(ptrSX - ptrX * ptrOn) > 0.002;
    if (paused && !moving && !dirty && !settling()) return;
    if (!paused) time += dt;
    updateDom(s); render(time, s); dirty = false; begin();
    // hold the frame rate: give up resolution before smoothness
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
  }

  await slice();
  // ---------------------------------------------------------------- wiring
  const api = window.__rp = {
    hold: null, frozen: false, plain: false, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; }, get sel() { return sel; }, get row() { return rowSel; }, get cost() { return Object.assign({}, costNow); },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; dirty = true; },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; if (born < 0) born = -99; for (let k = 0; k < 60; k++) { for (let i = 0; i < 10; i++) selK[i] += (selWant(i) - selK[i]) * 0.16; selLean += ((sel >= 0 ? 1 : 0) - selLean) * 0.08; } updateDom(s); wordsS = wordsF; render(time, s); return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; s = scrollS(); time = t; updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
    fps(n = 120) { return new Promise((res) => { const t0 = performance.now(); let k = 0; const f = () => { if (++k >= n) res(Math.round(n * 1000 / (performance.now() - t0))); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
  };
  host.classList.add('is-live'); host.classList.remove('is-off');
  resize();
  if (window.ResizeObserver) new ResizeObserver(() => { resize(); dirty = true; }).observe(stage); else addEventListener('resize', () => { resize(); dirty = true; });
  new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; dirty = true; rouse(); }, { rootMargin: '-12% 0px' }).observe(host);   // a sliver of the stage at the window's edge is not drawn for
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); });
  addEventListener('scroll', () => { dirty = true; }, { passive: true });
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    // pointing at a stack is pointing at its lane in the chart (the chart stays the instrument: keyboard and touch go through it)
    const over = (ev) => {
      const r = stage.getBoundingClientRect(); ptrX = ((ev.clientX - r.left) / r.width) * 2 - 1; ptrY = -(((ev.clientY - r.top) / r.height) * 2 - 1); ptrOn = 1;
      if (!rec || lanes.length !== NSES || Math.abs(s - 1) > 0.3 || (ev.target.closest && ev.target.closest('a, button, .pf'))) return -1;
      ndc.set(ptrX, ptrY); ray.setFromCamera(ndc, camera);
      if (!ray.ray.intersectPlane(rowPlane, hit) || hit.y < TOP || hit.y > FLOOR_Y + 0.22) return -1;
      const i = Math.round((hit.x - SX0) / SSTEP); return i >= 0 && i < NSES && Math.abs(hit.x - SX(i)) < SSTEP / 2 ? i : -1;
    };
    const leave = () => { if (lanesBox) lanesBox.dispatchEvent(new PointerEvent('pointerleave', { pointerType: 'mouse' })); };
    stage.addEventListener('pointermove', (ev) => {
      const h = over(ev); if (h === hover) return;
      if (h >= 0) lanes[h].dispatchEvent(new PointerEvent('pointerenter', { pointerType: 'mouse' })); else if (!(ev.target.closest && ev.target.closest('.pf-lanes'))) leave();
      hover = h; stage.classList.toggle('is-point', h >= 0);
    }, { passive: true });
    stage.addEventListener('pointerleave', () => { ptrOn = 0; if (hover >= 0) leave(); hover = -1; stage.classList.remove('is-point'); });
    stage.addEventListener('click', (ev) => { const h = over(ev); if (h >= 0 && lanes[h]) lanes[h].click(); });
  }
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; dirty = true; if (reduced) { time = 12; shown = Math.min(Math.round(scrollS()), 3); } };
  mqReduce.addEventListener('change', setReduced); setReduced();
  mqNarrow.addEventListener('change', () => { dirty = true; });
  matchMedia(PIN_Q).addEventListener('change', (e) => { if (!e.matches) off(); });
  if (motionBtn) motionBtn.addEventListener('click', () => { paused = !paused; motionBtn.textContent = paused ? 'Play motion' : 'Pause motion'; motionBtn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); });
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await Promise.race([Promise.all(units.concat([fontsReady])), new Promise((r) => setTimeout(r, 1500))]);
  drawStacks(0); drawThread(); line.done(); drawCost(0);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]);
  } catch (e) { /* the first frame compiles what is missing */ }
  // what the first frame would send to the graphics card in one long task goes up in short ones
  try {
    const texs = new Set(); scene.traverse((o) => { const uu = o.material && o.material.uniforms; if (uu) for (const k in uu) { const v = uu[k] && uu[k].value; if (v && v.isTexture && v.image && !v.isRenderTargetTexture) texs.add(v); } if (o.material && o.material.map) texs.add(o.material.map); });
    for (const t of texs) { renderer.initTexture(t); await slice(); }
    const warm = new THREE.WebGLRenderTarget(4, 4), kids = scene.children.filter((k) => k.visible);
    camAt(0, mqNarrow.matches ? 'portrait' : 'wide', devU.uTop.value); camera.position.copy(cp); camera.lookAt(ct); camera.updateMatrixWorld(); for (const k of kids) k.visible = false;
    try { for (const k of kids) { k.visible = true; renderer.setRenderTarget(warm); renderer.render(scene, camera); k.visible = false; await slice(); } }
    finally { for (const k of kids) k.visible = true; renderer.setRenderTarget(null); warm.dispose(); }
  } catch (e) { /* the first frame sends what is missing */ }
  requestAnimationFrame(loop);
}
