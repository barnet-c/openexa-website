/* OpenEXA Lifecycles: the works, live. The machine hall of the Home's night room (the same wings, the same boundary,
   the same lamps and wet floor), with six tracks let into its floor: one per lifecycle class. One is live: Lifecycle 01.
   One order rides it, and only one: P-47524, a create, the number the Home follows too. It rides on a brass sled through
   the page's six gates, Signal, Predict, Decide, Approve, across the boundary, Execute, Settle, and stands at the end in
   the ledger. It goes where the reader goes: the scroll moves the camera and the order together, each gate does its one
   thing when the order has arrived, and the sheet is ticked gate by gate. The two classes that are next have rails and
   nothing on them; the three on the roadmap are survey marks. No lamp burns on a track that is not live.
   Stations: the first screen, the head of the tracks, the six gates and the boundary between the fourth and the fifth.
   The words of a station leave before the camera travels and come when it has nearly arrived; a reader who stops between
   two stations is carried to the nearer one (the picture goes on, the page does not move), so the words are always whole. Loaded after first paint by room-lifecycles-load.js as a module; three r181 is vendored.
   The stations' pieces are modelled and their light baked in Blender (tools/blender/room_lifecycles.py ->
   assets/room-lifecycles/); the hall's own pieces are the Home's (assets/world/). No frame is drawn while the stage is
   off screen or the tab is hidden. Reduced motion: no camera travel and no clock, one still per station, crossfaded. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-room]');
const root = document.documentElement;
const SITE = (p) => new URL(p, document.baseURI).href;        // every file by the site's root (the deployed copy serves scripts from /assets/v/<hash>/)
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };

// the film's colours (kit.js), as the Home's room
const C = { agent: '#DDF3E6', lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512' };
const GAP = 3;                                   // the tracks stand one bay of the boundary apart; the live one at x = 0
const ST = [0, -7, -14, -21, -33, -40];          // the six gates along the live track
const ZB = -27, HEAD = 7, WL = -6.6, WR = 21.4;  // the boundary, the head of the tracks, the wings
const REC = { z0: -44.4, step: 1.25, n: 26 };
const GATES = ['01 Signal', '02 Predict', '03 Decide', '04 Approve', '05 Execute', '06 Settle'];
// the classes and their states, word for word as the page's own list gives them
const TRACKS = [[['ETF NAV GAPS'], 'LIVE'], [['LETTERS OF CREDIT'], 'NEXT'], [['MBS / ABS'], 'NEXT'], [['ENERGY SETTLEMENT'], 'ROADMAP'], [['ORDER-TO-WAFER'], 'ROADMAP'], [['BATCH RELEASE', 'TRACEABILITY'], 'ROADMAP']];
const SMAX = 9;                                  // stations: 0 the first screen, 1 the head of the track, 2-5 four gates, 6 the boundary, 7-8 two gates, then the hand-over
const STILL_T = [4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3, 4.3];    // the moment each station is shown at when nothing moves
const ORDER = 'P-47524', SIDE = 'Create';                           // the one order: its number and its direction, the same from Signal to Settle
const SAYS = [['Price above NAV'], ['Scoring the gap', 'Gap scored'], ['Proposed'], ['Checking policy', 'Approved'], ['Routing', 'Executed once'], ['Matching', 'In the ledger']];   // what each gate has to say of it: on arrival, and when it has done its one thing

// the camera's line: [station, position, target, field of view]
const KEYS = [
  [0.00, [0.0, 1.45, 5.9], [0.0, 1.5, -27.0], 40],           // the first screen: on the live track's own line, its gates one inside the other, the boundary's green opening at the end
  [0.50, [-2.3, 1.5, 8.2], [1.6, 1.3, -6.0], 40],            // back and round the track's marker
  [1.00, [-2.4, 1.3, 12.5], [5.0, 1.0, 2.0], 40],            // the heads of the tracks: each one's marker, and where it stands today
  [2.00, [-2.5, 1.45, 5.2], [0.5, 1.35, -3.5], 34],          // 01 Signal
  [3.00, [-2.5, 1.5, -1.9], [0.5, 1.5, -10.5], 34],          // 02 Predict
  [4.00, [-2.4, 1.3, -9.3], [0.5, 0.95, -17.0], 34],         // 03 Decide
  [5.00, [-2.3, 1.45, -15.4], [0.3, 1.35, -23.5], 36],       // 04 Approve
  [5.62, [-0.7, 1.5, -19.2], [0.0, 1.35, -27.0], 38],
  [6.00, [0.0, 1.5, -22.4], [0.0, 1.3, -34.0], 40],          // the boundary, square to its opening (through the ring)
  [6.34, [0.0, 1.5, -25.6], [0.0, 1.2, -36.0], 40],
  [6.56, [0.0, 1.5, -27.6], [0.0, 1.1, -37.0], 40],          // through it, dead straight
  [6.76, [-1.0, 1.45, -28.1], [0.4, 1.05, -36.6], 38],
  [7.00, [-2.4, 1.4, -28.4], [0.6, 1.0, -36.5], 36],         // 05 Execute
  [8.00, [-2.6, 1.5, -39.5], [0.6, 1.0, -48.0], 34],         // 06 Settle, and the record
  [9.00, [-2.9, 1.95, -41.5], [0.6, 1.2, -51.0], 34],        // the row keeps growing while the page below rises over it
].map((k) => ({ s: k[0], p: new THREE.Vector3(...k[1]), t: new THREE.Vector3(...k[2]), f: k[3] }));

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
// the quiet space the words stand in: light under the text column stands down (in the scene, before the lens)
const QUIET = /* glsl */`uniform vec4 uQuiet; uniform vec2 uView; uniform float uQS; float quiet(){ vec2 n = gl_FragCoord.xy / uView * 2.0 - 1.0; return 1.0 - uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, n.x * uQS)) - uQuiet.w * (1.0 - smoothstep(-0.62, -0.05, n.y)); }`;

// the one way out is the guard's (turn.js); stop ends the loop and the graphics context
let stop = null;
const guard = window.OXA && window.OXA.room, fail = guard && guard.off;
if (host && guard) { host.addEventListener('room:off', () => { if (stop) stop(); }); setTimeout(() => { boot().catch(fail); }, 0); }

async function boot() {
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.lr-stage'), canvas = host.querySelector('.lr-cv');
  if (host.classList.contains('is-off')) return;                    // let go before the room arrived: it stays the ordinary page
  if (!stage || !canvas) return fail();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return fail(); }
  renderer.debug.checkShaderErrors = !!window.__lrDebug;
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');   // room-lifecycles.css's narrow layout: the words stand under the picture
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  // a machine that draws this room in software (no GPU), or cannot hold it at the lowest resolution, gets the calm room:
  // one still per station, as under reduced motion
  let weak = false;
  try { const g = renderer.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); weak = /swiftshader|llvmpipe|software|basic render/i.test(x ? String(g.getParameter(x.UNMASKED_RENDERER_WEBGL)) : ''); } catch (e) { /* unknown: the frame rate decides */ }
  let reduced = mqReduce.matches || weak;
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the develop pass writes display values itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 1);
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(28, 1.6, 0.12, 300);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(20, 120) },
    uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.02 }, uQuiet: { value: new THREE.Vector4(-0.3, 0.25, 0, 0) }, uQS: { value: 1 }, uView: { value: new THREE.Vector2(1, 1) },
  };
  const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), PAPER = lin(C.paper), LAMP = lin(C.lamp);
  const u = (o) => Object.assign({}, G, o);
  let dirty = true, rouse = () => {};
  const ask = () => { dirty = true; rouse(); };   // the picture has changed: a frame is owed

  // ---------------------------------------------------------------- the floor: wet black, a grid that shows only where light falls, six tracks let into it
  const floorU = u({ uG: { value: GREEN }, uInk: { value: lin('#060A08') }, uSt: { value: ST.slice() }, uLit: { value: [1, 1, 1, 1, 1, 1] }, uRec: { value: new THREE.Vector3(0, REC.z0, 0) } });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.ShaderMaterial({
    uniforms: floorU, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform float uTime, uSt[6], uLit[6]; uniform vec3 uCam, uG, uInk, uRec; varying vec3 vW; ${FOG}
      ${QUIET}
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
        vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
        grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
        grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
        vec3 L = vec3(0.0), warm = vec3(1.0, 0.8, 0.55);
        for (int i = 0; i < 6; i++) { float dz = p.y - uSt[i]; L += warm * exp(-(p.x * p.x + dz * dz) / 2.8) * 1.5 * uLit[i]; }        // a pool under each gate's lamp: the live track only
        L += warm * 1.1 * exp(-(p.x * p.x * 1.6 + pow(p.y - ${(HEAD + 0.75).toFixed(2)}, 2.0) * 2.2));                          // and before its marker
        float hall = step(${WL.toFixed(1)}, p.x) * step(p.x, ${WR.toFixed(1)});
        L += warm * hall * step(-92.0, p.y) * step(p.y, 30.0) * 0.5 * (exp(-pow(p.x - (${(WL + 0.7).toFixed(1)}), 2.0) * 0.9) + exp(-pow(p.x - ${(WR - 0.7).toFixed(1)}, 2.0) * 0.9)) * (0.7 + 0.3 * cos((p.y + 1.4) * 2.41661));   // the wings' washers
        float zb = p.y - (${ZB.toFixed(1)}), be = abs(mod(p.x, 3.0) - 1.5), wallK = step(0.5, abs(zb));
        L += warm * hall * wallK * (0.8 * exp(-(be * be * 1.3 + pow(zb - 1.0, 2.0) * 1.6)) + 0.5 * exp(-(be * be * 1.3 + pow(zb + 1.0, 2.0) * 1.6)));   // the uplights at the foot of the boundary
        L += uG * wallK * exp(-p.x * p.x * 5.0) * exp(-abs(zb) / 2.4) * 0.8;                                                 // green through its one opening
        L += vec3(1.0, 0.82, 0.6) * uRec.z * exp(-(pow(p.x - uRec.x, 2.0) * 0.12 + pow(p.y - uRec.y, 2.0) * 0.012));        // the record's lamp
        vec3 col = uInk * 0.55 + L * (0.13 + grid * 0.3);
        // the tracks. 0: live, two rails, ties, all the way to the record. 1-2: next, rails as far as the boundary. 3-5: roadmap, survey marks
        float qz = quiet();
        float ti = clamp(floor(p.x / ${GAP.toFixed(1)} + 0.5), 0.0, 5.0), dx = p.x - ti * ${GAP.toFixed(1)};
        float live = step(ti, 0.5), next = step(0.5, ti) * step(ti, 2.5), road = step(2.5, ti);
        float wr = 0.02 + fwidth(p.x) * 0.9, twin = min(abs(dx - 0.19), abs(dx + 0.19));
        float zin = step(p.y, ${(HEAD - 0.5).toFixed(1)}) * mix(step(${(ZB + 0.56).toFixed(2)}, p.y), step(${(ST[5] + 0.2).toFixed(1)}, p.y), live);
        float marks = step(fract(p.y / 1.75), 0.14) * exp(-pow(dx / (wr * 2.2), 2.0));
        float line = exp(-pow(twin / wr, 2.0)) * (live + next) + marks * road;
        float tie = live * step(abs(dx), 0.27) * exp(-pow((abs(fract(p.y * 1.25) - 0.5)) / (0.035 + fwidth(p.y) * 1.2), 2.0)) * (1.0 - smoothstep(0.02, 0.25, fwidth(p.y)));
        vec3 brass = vec3(0.95, 0.66, 0.26);
        col += qz * brass * zin * (line * (live + 0.5 * next + 0.42 * road) + tie * 0.3) * (0.03 + 0.05 * (1.0 - live) + L.r * 1.5 * live + L.r * 0.5 * (1.0 - live)) * min(1.0, 0.03 / wr + 0.2);
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(0.8, 0.46, pow(1.0 - ndv, 1.8));                                                                       // what is under the floor is its mirror image
        float f = fogF(d);
        gl_FragColor = vec4(mix(col, uFogC, f), mix(a, 1.0, f));
      }`,
  }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);
  await slice();

  // ---------------------------------------------------------------- points of light: the swarm at Signal, dust in the lamps' air
  const pointsVS = (body) => /* glsl */`
    uniform float uTime, uPx, uFocus, uAp, uMirror, uK, uQS; uniform vec3 uCam; uniform vec4 uQuiet; ${FOG} ${HASH}
    varying float vA, vB; varying vec3 vC;
    void finish(vec3 p, float size0, float bright, vec3 colr){
      if (uMirror > 0.5) p.y = -p.y;
      vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
      float base = size0 * uPx / d; float coc = 2.0 * uAp * uPx * abs(d - uFocus) / (d * uFocus);       // the lens: what is off the plane of focus opens into a disc
      float size = min(base + coc, 0.05 * uPx); float px = max(size, 1.5);
      vB = clamp(coc / max(base, 0.5) * 0.7, 0.0, 1.0);
      float spread = (base * base) / (size * size);
      vA = bright * mix(spread, 1.0, 0.22) * min(1.0, size / 1.5) * (1.0 - fogF(d)) * uK;
      if (uMirror > 0.5) { float g = clamp(1.0 - abs(normalize(uCam - p).y), 0.0, 1.0); vA *= 0.04 + 0.3 * g * g; }
      vC = colr; gl_PointSize = px; gl_Position = projectionMatrix * mv;
      vec2 nq = gl_Position.xy / gl_Position.w;
      vA *= 1.0 - uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, nq.x * uQS)) - uQuiet.w * (1.0 - smoothstep(-0.62, -0.05, nq.y));
    }
    ${body}`;
  const pointsFS = /* glsl */`
    varying float vA, vB; varying vec3 vC;
    void main(){
      vec2 q = gl_PointCoord * 2.0 - 1.0; float r = length(q); if (r > 1.0 || vA < 0.002) discard;
      float core = exp(-r * r * 7.0) + pow(1.0 - r, 3.0) * 0.1;
      float disc = smoothstep(1.0, 0.82, r) * (0.34 + 0.3 * r * r);
      gl_FragColor = vec4(vC * mix(core, disc, vB) * vA, 1.0);
    }`;
  const pointsPair = (geo, body, uni, order, mirror = true) => (mirror ? [0, 1] : [0]).map((m) => {
    const mat = new THREE.ShaderMaterial({ uniforms: u(Object.assign({ uMirror: { value: m }, uK: { value: 1 } }, uni)), vertexShader: pointsVS(body), fragmentShader: pointsFS, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = order; scene.add(pts); return pts;
  });
  // the swarm: the sphere of the page's own plate, standing in the first gate
  const swarmU = { uCol: { value: AGENT }, uSig: { value: 0 }, uLit: { value: 1 }, uAt: { value: new THREE.Vector3(0, 1.62, ST[0]) } };
  {
    const n = phone ? 520 : 1100, rnd = rng(808), pos = new Float32Array(n * 3), seed = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) {
      const y = 1 - 2 * (i + 0.5) / n, r = Math.sqrt(1 - y * y), a = i * 2.39996323, sh = 0.62 + 0.38 * Math.pow(rnd(), 0.5);   // most on the shell, some inside
      pos.set([Math.cos(a) * r * sh, y * sh, Math.sin(a) * r * sh], i * 3); seed.set([0.6 + 1.5 * Math.pow(rnd(), 2.2), rnd() * 6.283, 0.5 + rnd() * 1.4, rnd()], i * 4);
    }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 4));
    pointsPair(geo, /* glsl */`
      attribute vec4 aSeed; uniform vec3 uCol, uAt; uniform float uSig, uLit;
      void main(){
        float a = uTime * 0.16 + aSeed.w * 0.25, c = cos(a), s = sin(a);
        vec3 q = vec3(position.x * c - position.z * s, position.y, position.x * s + position.z * c) * (0.86 + 0.035 * sin(uTime * aSeed.z + aSeed.y));
        float tw = 0.75 + 0.25 * sin(uTime * aSeed.z * 1.7 + aSeed.y * 3.1);
        float wave = exp(-pow((q.y + 1.2 - fract(uTime * 0.21) * 3.2) / 0.22, 2.0));                 // a slow line of attention passes down through it
        vec3 col = mix(uCol, vec3(1.0, 0.93, 0.8), step(0.93, aSeed.w) * 0.6);
        finish(uAt + q, 0.03, aSeed.x * tw * 0.55 * (1.0 + wave * 1.6 + uSig * 1.8) * uLit, col);
      }`, swarmU, 4);
  }
  await slice();
  // dust in the lamps' air, always around the camera
  {
    const n = phone ? 360 : 800, rnd = rng(99), pos = new Float32Array(n * 3);
    for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    pointsPair(geo, /* glsl */`
      void main(){
        vec3 box = vec3(30.0, 7.0, 30.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
        p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05;
        float warm = exp(-p.x * p.x * 0.12);                                                              // dust shows where the live track's lamps are
        finish(p, 0.022, 0.1 + warm * 0.9, mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm));
      }`, {}, 6, false);
  }
  await slice();

  // ---------------------------------------------------------------- baked pieces (Blender): the hall's own and this room's, each drawn many times
  const texLoader = new THREE.TextureLoader();
  const texes = [];
  const loadTex = (path, done) => { texes.push(new Promise((res) => texLoader.load(SITE(path), (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; done(t); ask(); res(); }, undefined, res))); };
  const atlasU = () => u({ tLM: { value: null }, uHas: { value: 0 }, uG: { value: GREEN } });
  const hallU = atlasU(), roomU = atlasU();
  const bakedMat = (U, mir, gain, lampK) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, U, { uMir: { value: mir }, uGain: { value: gain }, uLampK: { value: lampK || 0 } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat, aLit; attribute vec4 aCol; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vLit; varying vec4 vCol;
      void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vLit = aLit; vCol = aCol; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uMir, uLampK; uniform vec3 uCam, uG; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vLit; varying vec4 vCol; ${FOG} ${HASH} ${QUIET}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 N = normalize(vN), Nl = abs(normalize(vNl)); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * uGain * vLit : vec3(0.0);
        float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by an opening's green
        lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.3, 1.5), gl);                                  // green, never white
        float s = vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y;
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col;
        if (vMat < 1.5) { col = lm * (0.62 + 0.62 * brush + sheen * 1.1);                                    // brass, brushed along the upright
          if (uLampK > 0.0 && Nl.y > 0.5) { vec3 Lp = vec3(vW.x - vL.x, 3.0, vW.z - vL.z + 0.1); vec3 Hh = normalize(normalize(Lp - pw) + V); col += vec3(1.0, 0.84, 0.6) * uLampK * vLit * (0.5 + brush) * pow(max(Hh.y, 0.0), 220.0); } }
        else if (vMat < 2.5) {                                                                              // stone, in courses
          float row = floor(vL.y / 0.875), jy = (0.5 - abs(fract(vL.y / 0.875) - 0.5)) * 0.875;
          float xo = (vL.x + 0.75 * mod(row, 2.0)) / 1.5, jx = (0.5 - abs(fract(xo) - 0.5)) * 1.5;
          float joint = max(1.0 - smoothstep(0.004, 0.008 + fwidth(vL.y) * 1.5, jy), (1.0 - smoothstep(0.004, 0.008 + fwidth(vL.x) * 1.5, jx)) * Nl.z);
          float grain = 0.86 + 0.28 * h11(floor(vL.y * 210.0) + floor(xo) * 37.0 + row * 11.0);
          grain = mix(grain, 1.0, smoothstep(0.3, 1.0, fwidth(vL.y) * 210.0));                                // finer than a pixel (far walls, a software renderer's small picture): its mean, no streaks
          col = lm * vec3(0.33, 0.27, 0.215) * grain * (1.0 - 0.45 * joint) + lm * sheen * 0.3;
        } else if (vMat < 3.5) col = lm * vec3(0.3, 0.33, 0.31) * (0.72 + 0.56 * h11(floor(vL.y * 320.0))) + lm * sheen * 0.8 + vec3(0.006, 0.008, 0.007) + sheen * vec3(0.03, 0.022, 0.012);   // dark machined metal
        else col = lm * 0.6;
        col += vCol.rgb * vCol.a * 0.22 * step(vMat, 0.5) * smoothstep(0.1, 0.5, vL.z) * step(0.5, vL.y);   // a machine that runs: its signal on the plate
        col *= (0.04 + 0.96 * smoothstep(1.1, 5.0, length(uCam - pw))) * (0.2 + 0.8 * quiet());            // what the camera brushes past stands back
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
      }`,
  });
  const PADT = 1 / 64;                                             // both atlases: 2 x 2 tiles, each with a border
  const unit = (path, U, tile, mats, gain, opt = {}) => {
    const h = { mesh: null, lit: new THREE.InstancedBufferAttribute(new Float32Array(mats.length).fill(1), 1), col: new THREE.InstancedBufferAttribute(new Float32Array(mats.length * 4), 4), mats };
    h.ready = fetch(SITE(path)).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
      const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
      for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([(tile[0] + PADT + f[o + 3] * (1 - 2 * PADT)) / 2, (tile[1] + PADT + f[o + 4] * (1 - 2 * PADT)) / 2], i * 2); mt[i] = f[o + 5]; }
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
      geo.setAttribute('aCol', h.col); geo.setAttribute('aLit', h.lit);
      const a = new THREE.InstancedMesh(geo, bakedMat(U, 1, gain, opt.lampK), mats.length), b = new THREE.InstancedMesh(geo, bakedMat(U, -1, gain, opt.lampK), mats.length);
      mats.forEach((m, i) => a.setMatrixAt(i, m)); b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; scene.add(a, b); h.mesh = a; ask();
    }).catch(fail);   // a part does not arrive: no room
    return h;
  };
  const T4 = (x, z, ry = 0) => new THREE.Matrix4().makeRotationY(ry).setPosition(x, 0, z);
  const TX = (i) => i * GAP;
  const E = 3.6, W = 'assets/world/', R = 'assets/room-lifecycles/';
  const wings = []; for (let k = 0; k < 44; k++) { const z = 30.7 - k * 2.6; wings.push(T4(WL, z, Math.PI / 2), T4(WR, z, -Math.PI / 2)); }
  const bays = []; for (let k = -2; k <= 7; k++) if (k !== 0) bays.push(T4(k * 3, ZB));
  const machine = unit(W + 'module.bin', hallU, [1, 1], [T4(0, ST[4])], 1.2, { lampK: 0.5 });
  const sleds = unit(R + 'sled.bin', roomU, [0, 1], [T4(0, 0)], 1.5, { lampK: 0.5 });
  const steles = unit(R + 'stele.bin', roomU, [1, 1], TRACKS.map((t, i) => T4(TX(i), HEAD)), 1.25);
  steles.lit.array.set([0.8, 0.3, 0.3, 0.2, 0.2, 0.2]);                                                // only the live track's marker stands under a lamp
  const GG = [0, 1, 2, 4, 5];                                                                          // the gates that are gantries (the fourth is the Council's hoop)
  const gantries = unit(R + 'gantry.bin', roomU, [0, 0], GG.map((i) => T4(0, ST[i])), 1.35), hoop = unit(R + 'hoop.bin', roomU, [1, 0], [T4(0, ST[3])], 1.3);
  const units = [
    unit(W + 'wing.bin', hallU, [0, 1], wings, 0.6952), unit(W + 'portal.bin', hallU, [0, 0], [T4(0, ZB)], 2.991 * E), unit(W + 'solid.bin', hallU, [1, 0], bays, 0.3094 * E), machine,
    gantries, hoop, sleds, steles,
  ].map((h) => h.ready);
  loadTex(W + (phone ? 'works-lm-1k.webp' : 'works-lm.webp'), (t) => { hallU.tLM.value = t; hallU.uHas.value = 1; });
  loadTex(R + (phone ? 'lm-512.webp' : 'lm.webp'), (t) => { roomU.tLM.value = t; roomU.uHas.value = 1; });
  await slice();

  // ---------------------------------------------------------------- light that is a thing: strips, rings. All additive
  const glowMat = (color, k) => new THREE.MeshBasicMaterial({ color: new THREE.Color(color.x * k, color.y * k, color.z * k), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, forceSinglePass: true });
  { const len = HEAD - 0.5 - ST[5], m = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.008, len), glowMat(GREEN, 0.5)); m.position.set(0, 0.012, ST[5] + len / 2); m.renderOrder = 3; scene.add(m); }   // the live track carries current: one green line between its rails
  const ringGlow = (r0, r1, color) => { const m = new THREE.Mesh(new THREE.RingGeometry(r0, r1, 72), glowMat(color, 1)); m.renderOrder = 3; scene.add(m); return m; };
  const apprRing = ringGlow(0.955, 0.995, GREEN); apprRing.position.set(0, 1.34, ST[3]);                       // inside the Approve ring
  const propRing = ringGlow(0.4, 0.425, PAPER); propRing.rotation.x = -Math.PI / 2; propRing.position.set(0, 0.335, ST[2]);   // Decide: the proposal's ring, as the desk's legend draws it
  const propRing2 = ringGlow(0.62, 0.632, PAPER); propRing2.rotation.x = -Math.PI / 2; propRing2.position.set(0, 0.335, ST[2]);

  // ---------------------------------------------------------------- words in the world (the film's own prints)
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all([document.fonts.load('500 64px "IBM Plex Mono"'), document.fonts.load('400 64px "IBM Plex Mono"')]).catch(() => {}) : Promise.resolve();
  const textTex = (text, { px = 96, weight = 500, ls = 0.16 } = {}) => {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'); const font = `${weight} ${px}px "IBM Plex Mono", ui-monospace, monospace`;
    c.font = font; const adv = c.measureText('M').width * (1 + ls); const w = Math.ceil(adv * text.length + px * 0.4), h = Math.ceil(px * 1.5);
    cv.width = w; cv.height = h; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], px * 0.2 + i * adv, h * 0.52);
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; return { t, ar: w / h };
  };
  const print = (text, { h = 0.5, at, flat = true, ink = false, k = 0.5, align = 0, maxW = 0, color = PAPER, opt } = {}) => {
    const { t, ar } = textTex(text, opt); if (maxW && h * ar > maxW) h = maxW / ar; const w = h * ar;
    const mat = ink ? new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })
      : new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(color.x * k, color.y * k, color.z * k), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    if (flat) m.rotation.x = -Math.PI / 2;
    m.position.set(at[0] + align * w / 2, at[1], at[2]); m.renderOrder = 2; scene.add(m); return m;
  };
  const floorNames = [];
  fontsReady.then(() => {
    GATES.forEach((g, i) => {
      const name = g.toUpperCase().replace(' ', '  ');
      if (i !== 3) print(name, { h: 0.2, at: [0, 3.0, ST[i] + 0.156], flat: false, ink: true, opt: { ls: 0.3 } });           // on each gate's lintel
      floorNames[i] = print(name, { h: 0.3, at: [0.62, 0.006, ST[i] + 1.9], k: 0.34, align: 1, opt: { px: 72, weight: 400, ls: 0.14 } });   // and on the floor before it
    });
    print('INTELLIGENCE DECIDES', { h: 0.4, at: [0.62, 0.006, ZB + 3.1], k: 0.42, align: 1, opt: { ls: 0.2 } });           // the page's own two lines, on either side of the boundary
    print('EXECUTION IS DETERMINISTIC', { h: 0.4, at: [0.62, 0.006, ZB - 2.5], k: 0.42, align: 1, opt: { ls: 0.2 } });
    TRACKS.forEach(([names, state], i) => {                                                                   // each track's marker: what it is and where it stands today
      const live = i === 0, x = TX(i), z = HEAD + 0.056, small = { px: 72, weight: 500, ls: 0.12 };
      names.forEach((nm, j) => print(nm, { h: 0.105, maxW: 0.84, at: [x, 1.2 - j * 0.15, z], flat: false, ink: live, k: 0.85, opt: small }));
      print(state, { h: 0.1, maxW: 0.84, at: [x, 0.42, z], flat: false, ink: live, k: 0.55, opt: { px: 72, weight: live ? 500 : 400, ls: 0.3 } });
    });
    ask();
  });
  await slice();

  // ---------------------------------------------------------------- boxes by the hundred: lamps, sheets, records (one draw each, and its image)
  const boxVS = /* glsl */`attribute vec4 aCol; attribute vec4 aAux; varying vec3 vW, vN, vL; varying vec4 vCol, vAux;
    void main(){ vL = position; vN = normal; vCol = aCol; vAux = aAux; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  const boxFS = (kind) => /* glsl */`
    uniform vec3 uCam, uG, uLamp; uniform float uMir, uTime; varying vec3 vW, vN, vL; varying vec4 vCol, vAux; ${FOG} ${HASH} ${QUIET}
    void main(){
      if (vW.y * uMir < 0.0) discard;
      vec3 col = vec3(0.0);
      ${kind === 0 ? 'col = vCol.rgb * vCol.a * (0.04 + 0.96 * smoothstep(1.2, 4.5, length(uCam - vW))) * quiet();' : ''}
      ${kind === 1 ? /* glsl */`
        float b = 0.6 + 0.4 * h11(floor(vW.x * 130.0) + vAux.x), up = smoothstep(0.5, -0.5, vL.y);            // the head of the press: dark steel, a brass collar, a hot face (as the Home draws it)
        col = vec3(0.030, 0.034, 0.032) * b * (0.35 + 0.65 * up) * 2.2; col = mix(col, vec3(0.62, 0.40, 0.13) * b * 0.55, smoothstep(0.06, 0.04, abs(vL.y + 0.2)) * (1.0 - step(0.5, vN.y)));
        col += vCol.rgb * vCol.a * smoothstep(-0.30, -0.5, vL.y);` : ''}
      ${kind === 2 ? /* glsl */`
        float front = step(0.5, abs(vN.z)); vec2 q = vL.xy + 0.5;
        float dl = length(vW - uLamp); float lit = exp(-dl * dl / 70.0) * 0.95 + 0.02;
        float pz = mod(vW.z - ${(REC.z0 - 1.5).toFixed(2)} + 2.5, 5.0) - 2.5; lit *= (0.34 + 0.66 * exp(-pz * pz / 2.4)) * mix(0.2, 1.0, smoothstep(0.0, 1.5, abs(vW.y)));   // a pool under each lamp of the row, and night toward the floor
        float brush = 0.6 + 0.4 * h11(floor(vW.y * 140.0) + vAux.x * 7.0);
        vec3 brass = vec3(0.86, 0.58, 0.2) * lit * brush * mix(0.3, 1.0, front);
        float row = floor(q.y * 16.0), fr = fract(q.y * 16.0); float len = 0.3 + 0.55 * h11(row * 3.7 + vAux.x * 91.0);
        float ink = front * step(2.0, row) * step(row, 11.0 - 3.0 * vAux.y) * step(0.36, fr) * step(fr, 0.6) * step(0.12, q.x) * step(q.x, 0.12 + len * 0.76);
        ink = max(ink, front * step(13.0, row) * step(row, 13.5) * step(0.2, fr) * step(fr, 0.75) * step(0.12, q.x) * step(q.x, 0.88));   // the hash line
        brass *= 1.0 - ink * 0.8;
        vec3 e2 = abs(vL) * 2.0; float rim = smoothstep(0.93, 1.0, max(e2.x, e2.y)) * front;
        col = mix(brass, vCol.rgb * (0.55 + 0.45 * brush) * (1.0 - ink * 0.7), vCol.a) + rim * mix(vec3(0.5, 0.36, 0.14) * lit, vCol.rgb * 1.6, vCol.a); col *= 0.12 + 0.88 * quiet();` : ''}
      float d = length(uCam - vW);
      gl_FragColor = vec4(mix(col, uFogC, fogF(d)) * (uMir < 0.0 ? 0.8 : 1.0), 1.0);
    }`;
  const boxU = u({ uG: { value: GREEN }, uLamp: { value: new THREE.Vector3(0, 3, REC.z0) } });
  const boxes = (n, kind, glow) => {
    const geo = new THREE.BoxGeometry(1, 1, 1);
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
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; },
    };
  };
  // lamps: one under each gate's lintel, one over the ring, a row over the record. None over a track that is not live
  const NRL = 8, lamps = boxes(9 + NRL * 2 + 16, 0, true);
  { let j = 0;
    for (const i of GG) { lamps.put(j, 0, 2.775, ST[i], 1.06, 0.02, 0.07); lamps.tint(j++, LAMP, 2.6); }
    lamps.put(j, 0, 3.72, ST[3] + 0.25, 0.62, 0.02, 0.05); lamps.tint(j++, LAMP, 2.6);
    lamps.put(j, 0, 5.72, ST[3] + 0.25, 0.006, 4.0, 0.006); lamps.tint(j++, LAMP, 0.05);                       // and the line it hangs on
    lamps.put(j, 0, 0.012, HEAD + 0.78, 0.34, 0.012, 0.07); lamps.tint(j++, LAMP, 2.0);                        // the uplight before the live track's marker
    lamps.put(j, 0, 0.54, HEAD + 0.062, 0.3, 0.014, 0.01); lamps.tint(j++, GREEN, 2.6);                         // and the one lamp that says it is live
    for (let k = 0; k < NRL; k++) { const z = REC.z0 - 1.5 - k * 5; lamps.put(j, 0.9, 3.1, z, 0.05, 0.02, 0.9); lamps.tint(j++, LAMP, 2.6); lamps.put(j, 0.9, 5.1, z, 0.006, 4.0, 0.006); lamps.tint(j++, LAMP, 0.05); }
    for (let k = 0; k < 8; k++) { const x = -4.5 + k * 3; lamps.put(j, x, 0.012, ZB + 1.0, 0.2, 0.012, 0.1); lamps.tint(j++, LAMP, 2.0); lamps.put(j, x, 0.012, ZB - 1.0, 0.2, 0.012, 0.1); lamps.tint(j++, LAMP, 0.9); }   // at the foot of the boundary
    lamps.done(); }
  // the opening is lit green from inside its jambs
  { const jl = boxes(2, 0, true), jg = lin('#2FA873'); [-1, 1].forEach((sd, k) => { jl.put(k, sd * 0.372, 1.23, ZB, 0.012, 2.26, 0.84); jl.tint(k, jg, 0.3); }); jl.done(); }
  // a lamp under the press's yoke, front and back
  { const yl = boxes(2, 0, true); [0.40, -0.40].forEach((dz, k) => { yl.put(k, 0, 1.612, ST[4] + dz, 1.1, 0.012, 0.03); yl.tint(k, LAMP, k ? 1.2 : 1.8); }); yl.done(); }
  const NSC = 9, scores = boxes(NSC + 1, 0, true), exe = boxes(2, 0, true), head = boxes(2, 1, false);
  const recs = boxes(REC.n, 2, false), links = boxes(REC.n, 0, true);
  const MINT = new THREE.Vector3(0.46, 1.0, 0.72), WHITE = new THREE.Vector3(1.0, 0.95, 0.86);
  const ZA = ST[3] + 0.75, ZM = ST[4] + 1.02, stroke = (a) => a < 0 ? 0 : a < 0.16 ? sstep(0, 0.16, a) : a < 0.55 ? 1 : 1 - sstep(0.55, 1.5, a);   // the press: down hard, a moment's weight, up slowly
  // the order's sheet: its number, what it is, and a line for each gate, ticked as it passes (drawn again only when it changes)
  const sheetCv = document.createElement('canvas'), sheetTex = new THREE.CanvasTexture(sheetCv); sheetCv.width = 288; sheetCv.height = 400; sheetTex.colorSpace = THREE.SRGBColorSpace; sheetTex.anisotropy = 8;
  let ticked = -2;
  const drawSheet = (n) => {
    if (n === ticked) return; ticked = n; const c = sheetCv.getContext('2d'), ink = '#000';
    c.fillStyle = '#FFFFFF'; c.fillRect(0, 0, 288, 400); c.fillStyle = ink; c.textBaseline = 'alphabetic';
    c.font = '600 56px "IBM Plex Mono", ui-monospace, monospace'; c.fillText(ORDER, 24, 66, 242); c.font = '600 34px "IBM Plex Sans", sans-serif'; c.fillText(SIDE, 24, 112); c.fillRect(24, 134, 240, 3);
    GATES.forEach((g, i) => { const y = 176 + i * 38, on = i < n; c.globalAlpha = on ? 1 : 0.55; c.font = '500 27px "IBM Plex Sans", sans-serif'; c.fillText(g.slice(3), 62, y); c.lineWidth = 3; c.strokeStyle = ink; c.strokeRect(27, y - 19, 18, 18); if (on) { c.fillStyle = '#147A55'; c.fillRect(25.5, y - 20.5, 21, 21); c.fillStyle = ink; } });
    c.globalAlpha = 1; sheetTex.needsUpdate = true;
  };
  const SW = 0.36, SH = 0.5, sheetMat = () => new THREE.MeshBasicMaterial({ map: sheetTex, side: THREE.DoubleSide });
  const sheet = new THREE.Mesh(new THREE.PlaneGeometry(SW, SH), sheetMat()), sheetImg = new THREE.Mesh(sheet.geometry, sheetMat()); sheetImg.scale.y = -1; scene.add(sheet, sheetImg); fontsReady.then(() => { ticked = -2; ask(); });
  // and its entry in the ledger: the same number, cut in the newest record
  const entry = []; fontsReady.then(() => { entry.push(print(ORDER, { h: 0.19, maxW: 0.72, at: [-0.375, 1.17, REC.z0 + 0.045], flat: false, ink: true, align: 1, opt: { ls: 0 } }), print(SIDE.toUpperCase(), { h: 0.1, at: [-0.375, 1.03, REC.z0 + 0.045], flat: false, ink: true, align: 1, opt: { px: 72, ls: 0.12 } })); });
  // where the order stands, by the camera's own line (sw): it leaves each gate with the reader
  const WAY = [[0, 0.1], [2, 0.1], [3, ST[1]], [4, ST[2]], [5, ZA], [6, ZB - 1.35], [7, ZM], [9, ZM]];
  const zAt = (sw) => { let i = 0; while (i < WAY.length - 2 && sw > WAY[i + 1][0]) i++; const [a, za] = WAY[i], [b, zb] = WAY[i + 1]; return lerp(za, zb, clamp((sw - a) / (b - a))); };
  const tagHero = new THREE.Vector3(), tagSide = [0, 0]; let heroOn = 0, heroGate = 0, heroDone = false, ev = 0, evZone = -1;   // ev: for how long the order has stood where it is
  // one story: the reader's place is one number (0 the first screen, 1 the head of the track, 2-5 four gates, 6 the boundary,
  // 7-8 two gates). The words, the lit gate, the number on the rail and the label on the action all follow it, so they name the same gate
  const ZGATE = [-1, -1, 0, 1, 2, 3, -1, 4, 5];
  const tmpC = new THREE.Vector3(); let zone = 0, narrowNow = false; const op = new Float32Array(9), glw = new Float32Array(6).fill(1), glT = new Float32Array(6); op[0] = 1;
  function setStage(sv, dt, portrait) {
    narrowNow = portrait; let z = sv < 0.5 ? 0 : Math.min(8, Math.floor(sv + 0.5));
    if (Math.abs(z - zone) === 1 && Math.abs(sv - (Math.min(z, zone) + 0.5)) < 0.03) z = zone;                 // no flicker on the line between two places
    zone = z;
    // only the reader's gate is lit; the next one's sign stays dark until the hand-over. The first screen shows them all, the head of the tracks none (its markers are the lit thing), the boundary shows what lies past it
    for (let g = 0; g < 6; g++) glT[g] = z === 0 ? (portrait && g ? 0.3 : 1) : z === 1 ? 0.1 : z === 6 ? [0.1, 0.1, 0.1, 0.55, 0.9, 0.55][g] : ZGATE[z] === g ? 1 : 0.1;
    const now = !(dt < 1), here = reduced || Math.abs(sv - z) < 0.3 || sv > 8; let busy = false, out = 0;   // here: near enough to its station for its words to stand
    for (let i = 0; i < 9; i++) if (i !== z) out = Math.max(out, op[i]);
    for (let i = 0; i < 9; i++) {                                                                              // the words: the old line goes, then the new one comes; never two over each other; at rest never none (rest(), below)
      const to = i === z && here ? 1 : 0; if (to && out > 0.04 && !now) { busy = true; continue; }
      op[i] += (to - op[i]) * (now ? 1 : 1 - Math.exp(-dt / (to ? 0.11 : 0.06))); if (Math.abs(to - op[i]) < 0.004) op[i] = to; else busy = true;
    }
    for (let g = 0; g < 6; g++) { glw[g] += (glT[g] - glw[g]) * (now ? 1 : 1 - Math.exp(-dt / 0.16)); if (Math.abs(glT[g] - glw[g]) < 0.004) glw[g] = glT[g]; else busy = true; }
    if (z !== evZone) { evZone = z; ev = 0; }
    if (now) ev = 9; else if (Math.abs(sv - z) < 0.16 || sv > 8) ev += dt;      // past the last station the page below rises and a reader may stop anywhere: the order still gets to the record
    return busy;
  }
  function updateWorld(t, sw) {
    const g = ZGATE[zone], past = (st, after = 0) => zone > st || (zone === st && ev > after);
    // each gate does its one thing when the order has arrived
    const pred = zone === 3 ? clamp((ev - 0.25) / 1.1) : zone > 3 ? 1 : 0, dec = zone === 4 ? sstep(0.2, 0.9, ev) : 0, appr = past(5, 1.0) ? (zone === 5 ? sstep(1.0, 1.5, ev) : 1) : 0;
    const press = zone === 7 ? ev - 0.75 : zone > 7 ? 9 : -1, kept = zone === 8 ? sstep(0.35, 1.5, ev) : 0, z = zAt(sw), gone = zone === 8 ? 1 : 0;
    // the order: on its sled, white; mint once it is approved
    const show = (1 - gone) * (1 - op[1]), k = (0.62 + 0.38 * Math.max(glw[0] * (zone < 3 ? 1 : 0), g >= 0 ? glw[g] : 1)) * show, c = tmpC.copy(WHITE).lerp(MINT, appr).multiplyScalar(1.45 * k);
    sheet.position.set(0, 0.34 + 0.02 + SH / 2, z + 0.012); sheetImg.position.set(0, -sheet.position.y, z + 0.012); sheet.visible = sheetImg.visible = show > 0.02;
    sheet.material.color.setRGB(c.x, c.y, c.z); sheetImg.material.color.setRGB(c.x * 0.5, c.y * 0.5, c.z * 0.5);
    drawSheet(zone < 2 ? 0 : Math.min(6, (g >= 0 ? g : 4) + (g < 0 ? 0 : g === 0 ? 1 : g === 1 ? (pred >= 1 ? 1 : 0) : g === 2 ? (dec > 0.5 ? 1 : 0) : g === 3 ? (appr > 0.5 ? 1 : 0) : press > 0.1 ? 1 : 0)));
    if (sleds.mesh) { const M = sleds.mesh.instanceMatrix.array; M[13] = show > 0.02 ? 0 : -4; M[14] = z; sleds.lit.array[0] = 0.35 + 0.65 * k; sleds.mesh.instanceMatrix.needsUpdate = true; sleds.lit.needsUpdate = true; }
    // the label rides with it: its number and its direction never change, what is said of it does
    heroGate = zone < 2 ? 0 : g >= 0 ? g : 3; heroDone = zone === 6 || (heroGate === 0 ? true : heroGate === 1 ? pred >= 1 : heroGate === 2 ? dec > 0.5 : heroGate === 3 ? appr > 0.5 : heroGate === 4 ? press > 0.1 : kept > 0.6);
    heroOn = zone === 1 ? 0 : 1;
    if (zone === 8) { tagHero.set(0, 1.62, REC.z0 + 0.04); tagSide[0] = -0.49; tagSide[1] = 0.49; } else { tagHero.set(0, sheet.position.y, z); tagSide[0] = -0.24; tagSide[1] = 0.24; }
    swarmU.uSig.value = zone < 3 ? 0.55 : 0; swarmU.uLit.value = 0.12 + 0.88 * glw[0];
    // each gate's lamp, its brass, its pool on the floor and its name before it: lit for the gate the reader stands at
    for (let g = 0; g < 6; g++) floorU.uLit.value[g] = glw[g];
    GG.forEach((g, j) => { lamps.tint(j, LAMP, 2.6 * glw[g]); gantries.lit.array[j] = 0.06 + 0.94 * glw[g]; }); lamps.tint(5, LAMP, 2.6 * glw[3]); lamps.done();
    gantries.lit.needsUpdate = true; hoop.lit.array[0] = 0.25 + 0.75 * glw[3]; hoop.lit.needsUpdate = true; machine.lit.array[0] = 0.3 + 0.7 * glw[4]; machine.lit.needsUpdate = true;
    floorNames.forEach((m, g) => { if (m) m.material.color.setRGB(PAPER.x, PAPER.y, PAPER.z).multiplyScalar(0.34 * (0.12 + 0.88 * glw[g]) * (narrowNow ? 1 - op[0] : 1)); });
    // Predict: models score. A short row of marks under the lintel fills, left to right
    for (let k = 0; k < NSC; k++) { const on = (zone === 3 || zone < 2 ? 1 : 0) * sstep(k / NSC, (k + 1) / NSC, zone < 2 ? 1 : pred), hgt = 0.12 + 0.5 * hash(k * 7.3 + 3.1); scores.put(k, -0.72 + k * 0.18, 2.0 + hgt / 2, ST[1], 0.05, hgt, 0.02); scores.tint(k, k === 6 ? HOT : PAPER, (0.16 + on * (k === 6 ? 2.4 : 1.3)) * (0.15 + 0.85 * glw[1])); }
    scores.put(NSC, 0, 1.985, ST[1], 1.62, 0.008, 0.02); scores.tint(NSC, PAPER, 0.5 * (0.15 + 0.85 * glw[1])); scores.done();
    // Decide: the proposal's ring
    propRing.material.color.setRGB(PAPER.x, PAPER.y, PAPER.z).multiplyScalar((0.12 + dec * 1.5) * (0.2 + 0.8 * glw[2])); propRing.scale.setScalar(0.6 + 0.4 * dec);
    propRing2.material.color.setRGB(PAPER.x, PAPER.y, PAPER.z).multiplyScalar((0.06 + dec * 0.5) * (0.2 + 0.8 * glw[2])); propRing2.scale.setScalar(0.7 + 0.3 * dec);
    // Approve: the ring is pale while the policy is checked, and green when the order has passed
    { const a = appr, m = 0.4 + a * 2.2; apprRing.material.color.setRGB(lerp(PAPER.x * 0.6, GREEN.x, a), lerp(PAPER.y * 0.6, GREEN.y, a), lerp(PAPER.z * 0.6, GREEN.z, a)).multiplyScalar(m * (0.1 + 0.9 * glw[3])); }
    // Execute: the press comes down once, and its bed answers
    { const down = stroke(press), y = 1.36 - 0.52 * down, hot = down * 2.4 + (press > 0.16 ? 0.5 * glw[4] : 0), w = 1.2 * Math.max(0.02, sstep(0.12, 0.7, press));
      head.put(0, 0, y, ST[4], 0.98, 0.42, 0.62); head.tint(0, HOT, hot); head.put(1, 0, (y + 0.21 + 1.64) / 2, ST[4], 0.13, Math.max(0.01, 1.64 - y - 0.21), 0.13); head.tint(1, HOT, 0); head.done();
      exe.put(0, 0, 0.535, ST[4] + 0.505, 1.4, 0.014, 0.012); exe.tint(0, HOT, 0.1); exe.put(1, 0, 0.537, ST[4] + 0.508, w * 1.16, 0.018, 0.014); exe.tint(1, HOT, press > 0.1 ? 2.2 * glw[4] : 0); exe.done();
      machine.col.array.set([GREEN.x, GREEN.y, GREEN.z, press > 0.1 ? 0.35 + 0.65 * down : 0]); machine.col.needsUpdate = true; }
    // Settle: the ledger, a row that only grows; this order's entry is the newest, and it links to the one before
    entry.forEach((m) => { m.material.opacity = sstep(0.75, 1, kept); });
    for (let i = 0; i < REC.n; i++) {
      const slot = i + kept - 1, z = REC.z0 - Math.max(slot, 0) * REC.step, rise = clamp(slot + 1);
      recs.put(i, 0, 0.78 * rise + (rise - 1) * 0.8, z, 0.95, 1.56, 0.07); recs.aux.array[i * 4] = hash((40 - i) * 3.3); recs.aux.array[i * 4 + 1] = i ? 0 : 1;
      recs.tint(i, GREEN, i === 0 ? 0.5 * (1 - sstep(0.6, 1, kept)) * Math.min(1, kept * 6) : 0);
      links.put(i, -0.3, 1.63 * rise, z - REC.step / 2, 0.022, 0.022, slot > 0 ? REC.step : 0.001); links.tint(i, GREEN, (i ? 1.1 : 2.4) * rise);
    }
    recs.aux.needsUpdate = true; recs.done(); links.done();
  }
  await slice();

  // ---------------------------------------------------------------- develop: bloom, a streak on the hottest lights, the film's curve, grain (the Home's)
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
    uExposure: { value: 1.0 }, uBloom: { value: 0.62 }, uStreak: { value: 0.16 }, uGrain: { value: 0.018 }, uVig: { value: 0.5 }, uFrame: { value: 0 },
    uFade: { value: 0 }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0, 0, 0, 0) }, uSide: { value: 1 }, uTop: { value: 0.08 }, uKnee: { value: 0.35 }, uLift: { value: 0 }, uStrip: { value: 0 }, uScrimT: { value: new THREE.Vector2(0, 0) },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uFade; uniform vec4 uScrim; uniform vec3 uInk; uniform float uSide, uTop, uKnee, uLift, uStrip; uniform vec2 uScrimT; varying vec2 vUv;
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
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, uSide > 0.0 ? vUv.x : 1.0 - vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * uKnee, uScrim.w + 1e-4, vUv.y - uLift)) * step(1e-3, uScrim.w) * mix(0.88, 0.985, smoothstep(0.35, 0.6, uKnee));
        sc = max(sc, uScrimT.y * smoothstep(1.0 - uScrimT.x, 1.0 - uScrimT.x * 0.55, vUv.y));          // or from the top, under a line set across the picture
        c *= 1.0 - clamp(sc, 0.0, 0.985);                                                 // where the words stand, the room is quieter
        c *= 1.0 - mix(0.78, 0.9, uStrip) * smoothstep(1.0 - uTop * mix(2.4, 2.6, uStrip), 1.0 - uTop * mix(0.7, 1.8, uStrip), vUv.y);            // and under the page's own bar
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

  let Wd = 2, Hd = 2, CW = 1, CH = 1, quality = 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NB = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth, samples: depth && hdr && quality === 1 ? (phone ? 2 : 4) : 0 });   // smooth edges, the first thing a slow card gives up
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === Wd && h === Hd) return;
    Wd = w; Hd = h; renderer.setSize(Wd, Hd, false);
    [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
    sceneRT = rt(Wd, Hd, true); bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(Wd / k, Hd / k)); bu.push(rt(Wd / k, Hd / k)); }
    sk = [rt(Wd / 4, Hd / 4), rt(Wd / 4, Hd / 4)];
    devU.uRes.value.set(Wd, Hd); camera.aspect = Wd / Hd; ask();
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
  }
  await slice();

  // ---------------------------------------------------------------- the camera's line
  const cr = (out, a, b, c, d, t) => { const t2 = t * t, t3 = t2 * t; for (const k of ['x', 'y', 'z']) out[k] = 0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t3); return out; };
  const dwell = (sv) => { const i = Math.floor(sv), f = sv - i, x = clamp((f - 0.13) / 0.74); return i + x * x * x * (x * (x * 6 - 15) + 10); };
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3(); let cfov = 28;
  function camAt(sw) {
    let i = 0; while (i < KEYS.length - 2 && sw >= KEYS[i + 1].s) i++;
    const a = KEYS[i], b = KEYS[i + 1], t = clamp((sw - a.s) / (b.s - a.s));
    const p0 = a.s % 1 === 0 ? b : KEYS[Math.max(i - 1, 0)], p3 = b.s % 1 === 0 ? a : KEYS[Math.min(i + 2, KEYS.length - 1)];   // the camera rests at every station
    cr(cp, p0.p, a.p, b.p, p3.p, t); cr(ct, p0.t, a.t, b.t, p3.t, t); cfov = lerp(a.f, b.f, t * t * (3 - 2 * t));
  }
  await slice();

  // ---------------------------------------------------------------- the page around the picture
  const first = host.querySelector('.lr-first'), intro = host.querySelector('.lr-intro'), beats = Array.from(host.querySelectorAll('.lr-beats > li'));
  const rail = Array.from(host.querySelectorAll('.lr-rail > li')), motionBtn = host.querySelector('.lr-motion'), tag = host.querySelector('.lr-tag');
  const RAIL_S = [2, 3, 4, 5, 7, 8];                             // the gates' stations (the boundary stands between the fourth and the fifth)
  let time = STILL_T[0], last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, crawl = 0, lastAct = -2, atBound = false, tickT = null;
  const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = reduced || y == null ? 'none' : `translate3d(0,${y.toFixed(1)}px,0)`; };   // never visibility:hidden: a screen reader reads the whole story in order wherever the camera is

  const foot = host.querySelector('.lr-foot'), join = host.querySelector('.lr-join'), lastBeat = beats[beats.length - 1];
  let cover = 0, lastH = 0, lastB = 0, lastTop = 1e4, navB = 72, joinN = null, firstF = 0.34, headF = 0.34;
  const measure = () => { lastH = lastBeat ? lastBeat.offsetHeight : 0; lastB = lastBeat && mqNarrow.matches ? parseFloat(getComputedStyle(lastBeat).bottom) || 0 : 0; const nav = document.querySelector('.nav'); navB = nav ? nav.getBoundingClientRect().height : 72; if (first && mqNarrow.matches && scrollY < 8) { const up = (el) => (stage.getBoundingClientRect().bottom - el.getBoundingClientRect().top) / CH; headF = up(first.querySelector('h1')); firstF = clamp(up(first), 0.3, 0.45); } };   // on a short phone the headline starts higher: its ground follows it, and the order's label keeps above it
  function updateDom(sv) {
    const portrait = mqNarrow.matches;
    // how much of the stage's foot the next section has risen over
    const nx = host.nextElementSibling, sr = stage.getBoundingClientRect(); cover = nx ? clamp(sr.bottom - nx.getBoundingClientRect().top, 0, CH) : 0;
    // unseen words stay in the reading order for a screen reader; they cannot be hit, and focus on their link brings them back
    if (first) { show(first, op[0], (1 - op[0]) * -12); first.style.pointerEvents = op[0] < 0.05 ? 'none' : ''; }
    if (intro) show(intro, op[1], (1 - op[1]) * (zone === 1 ? 14 : -10));
    beats.forEach((li, i) => {
      let o = op[i + 2], ty = (1 - o) * (zone === i + 2 ? 14 : -10); if (li === lastBeat) lastTop = 1e4;
      if (reduced) ty = 0;
      if (li === lastBeat && cover > 0) {                                           // the last gate's words ride above the seam while the next section rises: they stay readable for as long as there is room under the bar
        if (!lastH) measure();
        const bottom = portrait ? CH - lastB : CH / 2 + lastH / 2, ride = Math.max(0, bottom - (CH - cover - 56)), top = bottom - lastH - ride; lastTop = top;
        ty -= ride; o *= clamp((top - navB - (portrait ? 28 : -14)) / 36) * (1 - sstep(0.22, 0.34, cover / CH));   // and give way once the session's own heading has arrived
      }
      li.style.opacity = o.toFixed(3); li.style.transform = ty ? `translate3d(0,${ty.toFixed(1)}px,0)` : 'none';
    });
    if (join) {                                                                    // the hand-over: from the newest record's edge, over the seam, to the session's panel
      const panel = cover > 2 && nx ? nx.querySelector('.desk') : null; let jo = 0;
      if (panel) { tmp.set(-0.475, 1.56, REC.z0 + 0.04).project(camera); const px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, hr = host.getBoundingClientRect(), y0 = sr.top + (portrait ? CH - cover : py) - hr.top, y1 = panel.getBoundingClientRect().top - hr.top;   // on a phone it leaves from the seam: the last gate's words stand between the record and the seam there
        if (tmp.z < 1 && px > 8 && px < CW - 8 && py < CH - cover - 12 && y1 > y0) { jo = sstep(0, 90, cover) * (1 - sstep(0.32, 0.45, cover / CH)); if (portrait !== joinN) { joinN = portrait; join.classList.toggle('is-seam', portrait); } join.style.transform = `translate3d(${px.toFixed(1)}px,${y0.toFixed(1)}px,0)`; join.style.height = (y1 - y0).toFixed(1) + 'px'; } }
      join.style.opacity = jo.toFixed(2);
    }
    if (foot) { const fo = 1 - sstep(0.32, 0.45, cover / CH); foot.style.transform = cover > 0 ? `translate3d(0,${(-cover).toFixed(1)}px,0)` : ''; foot.style.opacity = fo < 1 ? fo.toFixed(2) : ''; foot.inert = fo < 0.02; }   // "Schematic · Illustrative" stays on the picture for as long as the picture shows
    const act = ZGATE[zone];
    if (act !== lastAct || (zone === 6) !== atBound) { lastAct = act; atBound = zone === 6; rail.forEach((li, i) => li.classList.toggle('is-on', i === act)); host.classList.toggle('at-bound', atBound); }
    host.classList.toggle('in-story', sv > 1.5); host.classList.toggle('at-top', sv < 0.2); host.classList.toggle('is-out', sv > 8.38);
    const q0 = 1 - sstep(0.05, 0.3, sv), k6 = Math.max(sstep(5.5, 5.64, sv) * (1 - sstep(6.4, 6.52, sv)), op[6]);
    if (portrait) {
      const sc = sstep(0.2, 0.45, sv), tall = 1 - sstep(0.45, 0.62, Math.abs(sv - 1));
      devU.uSide.value = G.uQS.value = 1; devU.uScrimT.value.set(0, 0); devU.uScrim.value.set(0, 0, 0, lerp(Math.max(0.6 * sc, Math.max(0.56, firstF / 0.62) * q0), 0.76, tall)); devU.uKnee.value = lerp(lerp(0.35, 0.62, q0), 0.85, tall);   // the first screen and the head of the tracks: the words' ground is night, the picture ends above them
      devU.uLift.value = cover / CH; devU.uStrip.value = sstep(1.5, 1.8, sv); G.uQuiet.value.set(-0.3, 0.25, 0, Math.max(0.86 * sc, 0.8 * q0));
    } else {
      const scL = sstep(0.2, 0.45, sv) * (1 - sstep(5.46, 5.6, sv) * (1 - sstep(6.42, 6.56, sv)));   // the quiet comes before the words
      devU.uSide.value = G.uQS.value = 1; devU.uKnee.value = 0.35; devU.uLift.value = devU.uStrip.value = 0;
      devU.uScrim.value.set(0.08, 0.52, lerp(Math.max(0.86 * scL, 0.62 * q0), 0.97, 1 - sstep(0.45, 0.62, Math.abs(sv - 1))), 0);   // at the head of the tracks the words' side is night: no rail reads through the example
      devU.uScrimT.value.set(0.5, 0.93 * k6);   // the boundary's two lines stand on night: no lamp of the next gate reads through them
      G.uQuiet.value.set(-0.34, 0.16, Math.max(0.9 * scL, 0.86 * q0), 0.5 * q0);
    }
    devU.uFade.value = Math.max(0.28 * sstep(8.5, 9.0, sv), sstep(0.32, 0.45, cover / CH));   // past half a screen of the session the room is night, and its foot line leaves with it
    root.classList.toggle('lr-over', onScreen && host.getBoundingClientRect().bottom - CH * 0.5 > 120);
  }
  // the label that rides on the order: its number, its direction, and what the gate it stands at has to say of it. At the
  // record a phone has it over the entry whatever it says: beside it the shorter word fitted and the longer one did not
  let tagTxt = '';
  const [tagNo, tagSay] = tag ? [tag.firstElementChild, tag.lastElementChild] : [];
  function placeTag(sv) {
    if (!tag) return;
    const narrow = mqNarrow.matches; let o = heroOn * op[zone];
    if (o > 0.02) {
      const says = zone === 6 ? 'Approved' : SAYS[heroGate][heroDone ? SAYS[heroGate].length - 1 : 0], ok = heroDone && heroGate > 2;
      if (says + ok !== tagTxt) { tagTxt = says + ok; tagNo.textContent = ORDER; tag.children[1].textContent = SIDE; tagSay.textContent = says; tag.classList.toggle('is-ok', ok); }
      tag.dataset.gate = zone === 6 ? 'Boundary' : GATES[heroGate];
      const at = (dx) => { tmp.copy(tagHero); tmp.x += dx; tmp.project(camera); return [(tmp.x * 0.5 + 0.5) * CW, (-tmp.y * 0.5 + 0.5) * CH, tmp.z]; };
      const R = at(tagSide[1]), L = at(tagSide[0]), w = tag.offsetWidth, h = tag.offsetHeight, pad = narrow ? 10 : 24, minL = narrow ? pad : CW * 0.42, lim = CW - pad;
      let side = narrow && zone === 8 ? 'is-c' : R[0] + 18 + w <= lim ? '' : L[0] - 18 - w >= minL ? 'is-l' : 'is-c', x = side ? L[0] - 18 - w : R[0] + 18, y = R[1] - h / 2;
      if (side === 'is-c') { x = clamp((L[0] + R[0]) / 2 - w / 2, minL, Math.max(minL, lim - w)); y = at(0)[1] - h - (zone === 8 ? 12 : Math.abs(R[0] - L[0]) * 0.72 + 14); if (narrow && zone === 0) y = Math.min(at(0)[1] + Math.abs(R[0] - L[0]) * 1.4 + 10, CH * (1 - headF) - h - 12); }
      if (narrow) y = Math.min(y, lastTop - h - 12); x = Math.min(x, lim - w);                 // the last gate's words ride up a phone's screen as the session rises: the label goes up before them and stays in the window
      if (R[2] >= 1 || y > CH - cover - 30) o = 0; else if (cover > 0) o *= 1 - sstep(0.32, 0.45, cover / CH);   // and it stands for as long as the picture does: the order is followed to its last state, in the record
      if (tag._side !== side) { tag.classList.remove('is-l', 'is-c'); if (side) tag.classList.add(side); tag._side = side; }
      tag.style.transform = `translate3d(${x.toFixed(1)}px,${Math.max(y, navB + (narrow ? 58 : 8)).toFixed(1)}px,0)`;
    }
    tag.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
  }

  function render(t, sv) {
    const portrait = mqNarrow.matches, sw = dwell(clamp(sv, 0, SMAX - 1e-4));
    camAt(sw);
    if (api.view) { cp.fromArray(api.view.p); ct.fromArray(api.view.t); cfov = api.view.f; }                  // a camera placed by hand (tools: trying a view)
    const idle = reduced ? 0 : 1, wide = 1 - sstep(0.1, 0.8, sv);                      // on the first screen the long lens drifts wide and slow
    const tight = 1 - Math.exp(-Math.pow((cp.z - ZB) / 2.6, 2)) * (1 - Math.min(1, Math.abs(cp.x) / 1.5));   // nothing sways in an opening 76 cm wide
    cp.x += (Math.sin(t * 0.21) * (portrait ? 0.06 + 0.16 * wide : 0.1 + 0.5 * wide) * idle + ptrSX * (0.5 + 0.9 * wide)) * tight; cp.y += (Math.sin(t * 0.17 + 1.3) * (0.04 + 0.08 * wide) * idle + ptrSY * 0.2) * tight; ct.x += Math.sin(t * 0.13 + 2.0) * 0.08 * idle * tight;
    cp.y = Math.max(cp.y, 0.45);
    camera.fov = cfov * (CW < CH * 0.8 ? 1.72 : CW < CH * 1.25 ? 1.25 : 1);
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    // where the lens looks is where the picture's weight sits: right of the words, square at the boundary
    const e = sstep(0.02, 0.5, sv), ex = sstep(8.3, 8.9, sv);
    let bx = 0.66, by = 0.5;
    if (portrait) { bx = 0.5 - 0.15 * (1 - sstep(0.25, 0.6, Math.abs(sv - 7))); by = lerp(lerp(0.4, 0.46, sstep(1.5, 2, sv)), 0.14, 1 - sstep(0.45, 0.62, Math.abs(sv - 1))); }      // under the step strip the gates stand lower: each lintel's sign clears it      // the head of the tracks: the picture stands higher, its words (and their drawing) need the room
    else { bx = lerp(bx, 0.5, sstep(5.46, 5.66, sv) * (1 - sstep(6.5, 6.8, sv))); by = lerp(0.5, 0.64, sstep(5.46, 5.7, sv) * (1 - sstep(6.3, 6.56, sv))); }
    const fx0 = portrait ? 0.5 : 0.73, fy0 = portrait ? 0.35 : 0.5;                       // the first screen: the track's line stands clear of the headline
    let cx = lerp(lerp(fx0, bx, e), 0.5, ex), cy = lerp(lerp(fy0, by, e), 0.5, ex);
    if (api.view && api.view.c) { cx = api.view.c[0]; cy = api.view.c[1]; }
    if (api.centre) { cx = 0.5; cy = 0.5; }                                              // a still that stands on its own (tools/room_lifecycles_stills.py)
    camera.setViewOffset(Wd, Hd, (0.5 - cx) * Wd, (0.5 - cy) * Hd, Wd, Hd);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uView.value.set(Wd, Hd);
    G.uPx.value = Hd / (2 * Math.tan((camera.fov * Math.PI) / 360));
    G.uFocus.value = lerp(24, 6, sstep(0.2, 1.6, sv)); G.uAp.value = lerp(0.02, 0.008, sstep(0.2, 1.6, sv));
    floorU.uRec.value.set(-1.0, Math.min(camera.position.z - 9, REC.z0 - 2), 0.5 * sstep(6.6, 7.6, sv));
    boxU.uLamp.value.set(2.2, 2.6, Math.min(camera.position.z - 5, REC.z0 + 4));
    updateWorld(t, sw);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / Wd, 1 / Hd); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    pass(developMat, null);
    placeTag(sv);
  }

  const span = () => host.getBoundingClientRect().height - CH;
  function scrollS() { const r = host.getBoundingClientRect(), sp = r.height - CH; return sp > 0 ? clamp(-r.top / sp) * SMAX : 0; }
  const goTo = (st, smooth) => { const r = host.getBoundingClientRect(); scrollTo({ top: scrollY + r.top + span() * st / SMAX, behavior: smooth && !reduced ? 'smooth' : 'auto' }); };
  function begin() { if (started) return; started = true; host.classList.add('is-on'); dirty = true; }   // one frame more: the labels are laid out from here on, and a room at rest would keep the place they had without a width
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  // the reader has stopped: the picture goes on to the nearer station, gently at first (a slow wheel's next notch must not feel a tug)
  let raw = -1, moved = 0; const rest = (v) => (v < 8 ? Math.round(v) : v);
  let parked = false, dead = false, raf = 0;
  rouse = () => { if (parked && !dead) { parked = false; requestAnimationFrame(loop); } };
  const nap = () => { cancelAnimationFrame(raf); parked = true; last = 0; };   // paused or calm, at rest: no frame is asked for until ask()
  function loop(now) {
    if (dead) return;
    if (!visible || (!onScreen && started)) { parked = true; last = 0; return; }   // the first frame is drawn off screen too
    raf = requestAnimationFrame(loop);
    if (api.frozen) { last = 0; return; }
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    const at = api.hold != null ? api.hold : scrollS(); if (at !== raw) { raw = at; moved = now; }
    const since = now - moved, stopped = api.hold == null && (reduced || since > 220); sTarget = stopped ? rest(at) : at;
    if (!paused && !reduced) { ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3)); }   // paused: the picture answers the reader's scroll and nothing else
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = Math.min(Math.round(sTarget), 8); s = sTarget; setStage(sTarget, Infinity, mqNarrow.matches); updateDom(sTarget);
      if (want !== shown && tag) tag.style.opacity = '0';   // the words have moved on and the picture has not yet: no label of the last gate over them
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { render(STILL_T[shown], shown); dirty = false; begin(); }
      if (!dirty && !swapping) nap();
      return;
    }
    const before = s; s += (sTarget - s) * (1 - Math.exp(-dt * (sTarget === at ? 6.5 : 3.4 * clamp((since - 220) / 420, 0.05)))); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    const moving = setStage(s, dt, mqNarrow.matches) || Math.abs(s - before) > 1e-5 || (!paused && Math.abs(ptrSX - ptrX * ptrOn) > 0.002);
    if (paused && !moving && !dirty && stopped && s === sTarget) return nap();
    if (!paused) time += dt;
    // hold the frame rate: give up resolution before smoothness; the new size is set before the frame is drawn (a canvas given a new size is empty until then)
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
    updateDom(s); render(time, s); dirty = false; begin();
    if (dt > 0.07) crawl++; else crawl = Math.max(0, crawl - 2);
    if (crawl > 40 && quality <= 0.6 && api.hold == null && !api.frozen) { weak = true; setReduced(); }   // under 15 frames a second at the lowest resolution: the calm room
  }
  await slice();

  // ---------------------------------------------------------------- wiring
  const api = {
    hold: null, frozen: false, ready: false, view: null, centre: false, stillT: STILL_T, get frames() { return frames; }, get s() { return s; }, get zone() { return zone; }, get lit() { return Array.from(glw); }, get tag() { return [heroOn, heroGate, ORDER, SIDE]; }, get quality() { return quality; }, get weak() { return weak; }, get size() { return [Wd, Hd]; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; ask(); },
    snap(v, t, q, clean) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; setStage(s, Infinity, mqNarrow.matches); updateDom(s);
      if (clean) { devU.uScrim.value.set(0, 0, 0, 0); devU.uScrimT.value.set(0, 0); G.uQuiet.value.z = G.uQuiet.value.w = 0; api.centre = true; }   // no room left for words
      render(time, s); api.centre = false; return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; const at = scrollS(), d = tickT == null ? 0 : clamp(t - tickT, 0, 0.1); if (at !== raw) { raw = at; moved = t; } const since = t - moved; s = tickT == null || since < 0.22 ? at : s + (rest(at) - s) * (1 - Math.exp(-d * 3.4 * clamp((since - 0.22) / 0.42, 0.05))); setStage(s, tickT == null ? Infinity : clamp(t - tickT, 0, 0.1), mqNarrow.matches); tickT = t; time = t; updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
  };
  // let go meanwhile: final. The part a reader is at follows the scroll, not the camera
  if (!guard.hold('.lr-first, .lr-intro, .lr-beats > li, .lr-join, .lr-foot, .lr-tag, .lr-cv', (share) => [first, intro].concat(beats)[clamp(Math.floor(share * SMAX + 0.5), 0, 8)])) { renderer.dispose(); return; }
  window.__lr = api;
  const { on, onP, watch } = guard;   // they end with the room
  // The room can be let go while three.js waits for its programs (warm). Losing the context ends that wait; only then may
  // the renderer forget the programs three.js asks about.
  let warm; const end = () => renderer.dispose();
  stop = () => { dead = true; renderer.forceContextLoss(); Promise.resolve(warm).then(end, end); delete window.__lr; };
  host.classList.add('is-live');
  resize();
  watch(new ResizeObserver(() => { resize(); measure(); ask(); }), stage);
  watch(new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; if (!onScreen) root.classList.remove('lr-over'); ask(); }, { rootMargin: '80px' }), host);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, on);
  addEventListener('scroll', () => { ask(); }, onP);
  guard.pointer((x, y, k) => { ptrX = x; ptrY = y; ptrOn = k; });
  const setReduced = () => { reduced = mqReduce.matches || weak; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; ask(); if (reduced) shown = Math.min(Math.round(scrollS()), 8); };
  mqReduce.addEventListener('change', setReduced, on); setReduced();
  mqNarrow.addEventListener('change', () => { ask(); }, on); if (document.fonts) document.fonts.ready.then(ask);
  guard.motion(motionBtn, 'Play motion', (p) => { paused = p; rouse(); });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); fail(); }, on);
  rail.forEach((li, i) => { const b = li.querySelector('button'); if (b) b.addEventListener('click', () => goTo(RAIL_S[i], true), on); });
  // a link to the lifecycle (#lc01) lands at the head of its track, not on the first screen
  // (when the room starts it settles a reader who arrived by that link and is still there; one who has scrolled on is left alone)
  const toHash = (boot) => { if (location.hash !== '#lc01' || (boot === true && Math.abs(scrollS() - 1) > 0.4)) return; goTo(1, false); };
  addEventListener('hashchange', toHash, on); toHash(true);
  // keyboard focus brings the part it lands in: the first screen from anywhere in the gates; from below (the next section covers the room's end) the last gate
  host.addEventListener('focusin', (e) => { if (!e.target.matches(':focus-visible')) return; if (first && first.contains(e.target)) { if (scrollS() > 0.2) goTo(0, false); } else if (host.classList.contains('is-out')) goTo(8, false); }, on);
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  Promise.all(units.concat(texes, [fontsReady])).catch(() => {}).then(() => { setTimeout(() => { api.ready = true; }, 300); });   // every part is in (a part that arrives late asks for one more frame)
  await Promise.all(units); if (dead) return;   // no first frame without the room's parts
  await Promise.race([Promise.all(texes), new Promise((r) => setTimeout(r, 5000))]);   // its light: five seconds at most (the poster stands meanwhile)
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    if (renderer.extensions.has('KHR_parallel_shader_compile')) await (warm = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));
  } catch (e) { /* the first frame compiles what is missing */ }
  requestAnimationFrame(loop);
}
