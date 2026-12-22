/* OpenEXA Research: the reading room, live. A room of the Home's building (assets/js/world.js): the same ink, brass,
   pendant lamps, wet floor and ranks of agents. Ten dark plates stand on brass stands in a row, one for each note, each
   under its own reading lamp and each carrying its note's number, published title and drawing. The first screen looks
   down the row; in the list the camera stands square in front of the plate of the note pointed at, and the page's own
   working figure (figure.js, the .rs-plate) is laid on that plate, so it is still the live figure, now in the room.
   Loaded after first paint by room-research-load.js as a module; three r181 is vendored (assets/vendor/three). The
   stand is modelled and its light baked in Blender (tools/blender/room_research.py -> assets/room-research/); the wall
   and the door are the Home's own pieces (assets/world/). No frame is drawn while the stage is off screen or the tab is
   hidden. Reduced motion: no camera travel and no clock; the picture changes by a crossfade. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-rr]');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };

// the film's colours (the Home's world.js)
const C = { agent: '#DDF3E6', lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512' };
// the stand, as tools/blender/room_research.py builds it
const PW = 1.04, PH = 1.36, PY = 1.50, TILT = 14 * Math.PI / 180;
// the room: ten stands in a row along -z, each turned to the aisle on its right; the brass wall behind them on the
// left, a walk along the plates with a brass rail in its floor, the ranks of agents right of it, and at the far end the
// boundary with its one green door, where the rail leads
const N = 10, STEP = 3.4, TH = 0.245, WL = -4.3, AX = 2.3, ZE = -(N - 1) * STEP - 9.4, XD = 1.5;
const sT = Math.sin(TILT), cT = Math.cos(TILT), sH = Math.sin(TH), cH = Math.cos(TH);
const RIGHT = new THREE.Vector3(cH, 0, -sH), UPP = new THREE.Vector3(-sT * sH, cT, -sT * cH), NRM = new THREE.Vector3(cT * sH, sT, cT * cH);
const BAND = 0.27;                       // the top of a plate carries its number and title; the figure stands under it
const VIEWS = {                          // fixed pictures: [position, target, field of view, where the lens looks (0-1)]
  hero: [[4.4, 1.9, 13.0], [-1.3, 1.5, -13.5], 25, [0.86, 0.5]],     // the paper's cover stands before the row (research.html): the boards run away behind it
  heroP: [[4.4, 1.9, 13.0], [-1.3, 1.5, -13.5], 34, [0.98, 0.62]],     // phones lead with their words: the hall's lamps stand round the paper
  walk: [[3.3, 1.9, 6.6], [0.2, 1.45, -4.0], 34, [0.5, 0.4]],
  // the way out: past the last plates to the far end, the rail in the floor leading to the one green door (the
  // picture the page's next section rises over; the lens looks high, the section takes the frame from below)
  // (from z -24.6 the ninth plate stands behind the left edge: only the tenth is in the picture, whole)
  leave: [[3.0, 1.5, -24.6], [1.1, 1.5, -40.0], 30, [0.66, 0.33]],
  leaveP: [[3.0, 1.4, -19.0], [1.3, 1.7, -40.0], 40, [0.84, 0.3]],     // the door at the right edge, clear of the list's words
};

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
// the quiet space the words stand in: light under the text column stands down (in the scene, before the lens)
const QUIET = /* glsl */`uniform vec4 uQuiet; uniform vec2 uView; float quiet(){ vec2 n = gl_FragCoord.xy / uView * 2.0 - 1.0; return 1.0 - uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, n.x)) - uQuiet.w; }`;

// the one way out, and it is final: the page is the ordinary one again (the plate back in its place) and the room's
// loop, listeners and graphics context end (stop)
let gone = false, stop = null;
const off = () => { if (!host || gone) return; gone = true; host.classList.add('is-off'); host.classList.remove('is-live', 'is-on', 'is-plate'); const p = host.querySelector('.rs-plate'); if (p) { p.style.transform = ''; p.style.opacity = ''; p.style.visibility = ''; } if (stop) stop(); stop = null; };
if (host) setTimeout(() => { boot().catch(off); }, 0);

async function boot() {
  if (host.classList.contains('is-off')) return;   // the loader already gave the page back
  const api0 = {};   // keep the hooks and the scene they close over local to the lifetime of this room
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.rr-stage'), canvas = host.querySelector('.rr-cv');
  if (!stage || !canvas) return off();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  // The deadline can fall in a build slice, with the models on the wire, or while three.js waits for its programs (warm).
  // Losing the context ends that wait; only then may the renderer forget the programs three.js asks about.
  const ac = new AbortController();
  let warm;
  const dispose = () => { const end = () => renderer.dispose(); ac.abort(); renderer.forceContextLoss(); Promise.resolve(warm).then(end, end); };
  stop = dispose;
  host.addEventListener('room:off', off, { signal: ac.signal });
  renderer.debug.checkShaderErrors = !!window.__rrDebug;
  await slice(); if (gone) return;
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqWide = matchMedia('(min-width: 1024px) and (min-height: 600px) and (min-aspect-ratio: 5/4)');   // room-research.css: the figure lies on its plate
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  let reduced = mqReduce.matches;
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the develop pass writes display values itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 1);
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(28, 1.6, 0.12, 420);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(30, 170) },
    uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.02 }, uQuiet: { value: new THREE.Vector4(-0.3, 0.2, 0, 0) }, uView: { value: new THREE.Vector2(1, 1) },
    uAct: { value: new THREE.Vector4(0, 0, 0, 0) },             // the plate being read: its index, how far the reading has begun
  };
  const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), PAPER = lin(C.paper), LAMPC = lin(C.lamp);
  const u = (o) => Object.assign({}, G, o);
  let dirty = true, rouse = () => {};
  const ask = () => { dirty = true; rouse(); };   // the picture has changed: a frame is owed
  const asset = (p) => new URL(p, import.meta.url);

  // ---------------------------------------------------------------- the floor: wet black, a grid that shows only where light falls
  const floorU = u({ tPool: { value: null }, uPool: { value: 0 }, uG: { value: GREEN }, uInk: { value: lin('#060A08') }, uGrid: { value: lin('#9fc9b6') } });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.ShaderMaterial({
    uniforms: floorU, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tPool; uniform float uPool, uTime; uniform vec3 uCam, uG, uInk, uGrid; uniform vec4 uAct; varying vec3 vW; ${FOG}
      ${QUIET}
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
        vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
        grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
        grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
        vec3 L = vec3(0.0); vec3 warm = vec3(1.0, 0.8, 0.55);
        float fi = floor(-p.y / ${STEP.toFixed(1)} + 0.5);
        for (int k = -1; k <= 1; k++) {                                                                      // the pool under each reading lamp, the stand's shadow in it (baked)
          float i = fi + float(k); if (i < 0.0 || i > ${(N - 1).toFixed(1)}) continue;
          vec2 q = p - vec2(0.0, -i * ${STEP.toFixed(1)}); vec2 l = vec2(q.x * ${cH.toFixed(5)} - q.y * ${sH.toFixed(5)}, q.x * ${sH.toFixed(5)} + q.y * ${cH.toFixed(5)});
          vec2 uvp = vec2((l.x + 2.0) / 4.0, (2.4 - l.y) / 4.0);
          if (uvp.x > 0.0 && uvp.x < 1.0 && uvp.y > 0.0 && uvp.y < 1.0) { vec2 e = min(uvp, 1.0 - uvp); float on = 0.62 + 0.75 * uAct.y * exp(-pow(i - uAct.x, 2.0) * 2.4);
            L += texture2D(tPool, uvp).rgb * warm * uPool * on * smoothstep(0.0, 0.1, min(e.x, e.y)); }
        }
        float inz = step(${ZE.toFixed(1)}, p.y) * step(p.y, 20.6);
        L += warm * inz * 0.55 * exp(-pow(p.x - (${(WL + 0.7).toFixed(2)}), 2.0) * 0.9) * (0.7 + 0.3 * cos((p.y - 20.6) * 2.41661));   // the wall's washers
        float zb = p.y - (${ZE.toFixed(1)}); float be = abs(mod(p.x - (${XD.toFixed(1)}), 3.0) - 1.5);
        L += warm * step(0.5, zb) * step(${WL.toFixed(1)}, p.x) * exp(-max(p.x, 0.0) / 46.0) * 0.8 * exp(-(be * be * 1.3 + pow(zb - 1.0, 2.0) * 1.6));   // the uplights at the boundary's foot
        float lane = p.x - (${XD.toFixed(1)});
        L += uG * step(0.5, zb) * exp(-lane * lane * 3.0) * exp(-zb / 3.4) * 1.1;                              // green through the door
        L += vec3(0.86, 1.0, 0.92) * 0.05 * smoothstep(${(AX - 1.0).toFixed(1)}, ${(AX + 3.0).toFixed(1)}, p.x) * exp(-max(d - 6.0, 0.0) / 26.0);   // the agents'
        float qz = quiet();
        vec3 col = uInk * 0.55 + L * (0.07 + grid * 0.7) * mix(vec3(1.0), uGrid, 0.3);
        float rail = abs(p.x - 1.55); float wr = 0.03 + fwidth(p.x) * 0.9;                                    // a brass rail let into the floor along the row: the reading order
        col += qz * vec3(0.95, 0.66, 0.26) * step(${(ZE + 0.6).toFixed(1)}, p.y) * step(p.y, 9.0) * exp(-pow(rail / wr, 2.0)) * (0.05 + L.r * 1.3) * min(1.0, 0.03 / wr + 0.2);
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(0.86, 0.5, pow(1.0 - ndv, 2.2));                                                       // what is under the floor is its mirror image
        float f = fogF(d);
        gl_FragColor = vec4(clamp(mix(col, uFogC, f), 0.0, 8.0), clamp(mix(a, 1.0, f), 0.0, 1.0));     // at the horizon the slopes run out of numbers: unheld, the bloom made a white flare of it in the far door
      }`,
  }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);
  await slice();

  // ---------------------------------------------------------------- agents: ranks of small lights beyond the aisle, one draw (and one for the floor's image)
  const pointsVS = (body) => /* glsl */`
    uniform float uTime, uPx, uFocus, uAp, uMirror, uK; uniform vec3 uCam; uniform vec4 uQuiet; ${FOG} ${HASH}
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
      vA *= 1.0 - uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, nq.x)) - uQuiet.w;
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
  let dust = null;
  const pointsPair = (geo, body, uni, order, mirror = true) => (mirror ? [0, 1] : [0]).map((m) => {
    const mat = new THREE.ShaderMaterial({ uniforms: u(Object.assign({ uMirror: { value: m }, uK: { value: 1 } }, uni)), vertexShader: pointsVS(body), fragmentShader: pointsFS, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = order; pts.userData.row = true; scene.add(pts); return pts;
  });
  {
    const rnd = rng(808), step = 0.6, NX = phone ? 34 : 56, NZ = 96, keep = phone ? 0.7 : 1, A = [];
    for (let j = 0; j < NZ; j++) {
      if (j % 24 >= 22) continue;
      const z = 19 - j * step; if (z < ZE + 2.4) break;
      for (let i = 0; i < NX; i++) {
        if (i % 24 >= 22) continue;
        const x = AX + i * step, thin = 0.94 - 0.5 * sstep(12, 34, x - AX);
        if (rnd() > thin * keep) continue;
        A.push(x + (rnd() - 0.5) * 0.05, z + (rnd() - 0.5) * 0.05, 0.75 + 1.6 * Math.pow(rnd(), 2.2), rnd() * 6.283, 0.5 + rnd() * 1.4, rnd());
      }
    }
    const NA = A.length / 6, pos = new Float32Array(NA * 3), seed = new Float32Array(NA * 4);
    for (let i = 0; i < NA; i++) { pos[i * 3] = A[i * 6]; pos[i * 3 + 2] = A[i * 6 + 1]; seed.set([A[i * 6 + 2], A[i * 6 + 3], A[i * 6 + 4], A[i * 6 + 5]], i * 4); }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 4));
    pointsPair(geo, /* glsl */`
      attribute vec4 aSeed; uniform vec3 uCol;
      void main(){
        vec3 p = position; p.y = 0.34 + 0.035 * sin(uTime * aSeed.z + aSeed.y);
        float tw = 0.8 + 0.2 * sin(uTime * aSeed.z * 1.7 + aSeed.y * 3.1);
        float wave = exp(-pow((length(p.xz - vec2(${XD.toFixed(1)}, ${ZE.toFixed(1)})) - mod(uTime * 7.0, 150.0)) / 5.0, 2.0));   // a breath that leaves the door and crosses the ranks
        vec3 c = mix(uCol, vec3(1.0, 0.93, 0.8), step(0.93, aSeed.w) * 0.6);
        finish(p, 0.19, aSeed.x * tw * 0.3 * (1.0 + wave * 0.8), c);
      }`, { uCol: { value: AGENT } }, 4);
    api0.agents = NA;
  }
  await slice();
  // dust in the lamps' air, always around the camera
  {
    const n = phone ? 420 : 900, rnd = rng(99), pos = new Float32Array(n * 3);
    for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    pointsPair(geo, /* glsl */`
      void main(){
        vec3 box = vec3(26.0, 7.0, 30.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
        p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05;
        float warm = exp(-(pow(p.x - 0.2, 2.0) * 0.5)) * exp(-pow(max(p.y - 3.0, 0.0), 2.0)) * step(${(-(N - 1) * STEP - 2).toFixed(1)}, p.z) * step(p.z, 3.0);   // dust shows in the cones of the reading lamps
        finish(p, 0.026, 0.16 + warm * 1.5, mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm));
      }`, {}, 6, false).forEach((d) => { dust = d; });
  }
  await slice();

  // ---------------------------------------------------------------- the Home's own pieces: the brass wall behind the row, the boundary and its door
  const worksU = u({ tLM: { value: null }, uHas: { value: 0 }, uG: { value: GREEN } });
  const worksMat = (mir, gain) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, worksU, { uMir: { value: mir }, uGain: { value: gain } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat;
      void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uMir; uniform vec3 uCam, uG; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat; ${FOG} ${HASH}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 N = normalize(vN), Nl = abs(normalize(vNl)); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * uGain : vec3(0.0);
        float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by the opening's green
        lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.3, 1.5), gl);                                  // green, never white
        float s = vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y;
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col;
        if (vMat < 1.5) col = lm * (0.62 + 0.62 * brush + sheen * 1.1);                                       // brass, brushed along the upright
        else if (vMat < 2.5) {                                                                              // stone, in courses
          float row = floor(vL.y / 0.875), jy = (0.5 - abs(fract(vL.y / 0.875) - 0.5)) * 0.875;
          float xo = (vL.x + 0.75 * mod(row, 2.0)) / 1.5, jx = (0.5 - abs(fract(xo) - 0.5)) * 1.5;
          float joint = max(1.0 - smoothstep(0.004, 0.008 + fwidth(vL.y) * 1.5, jy), (1.0 - smoothstep(0.004, 0.008 + fwidth(vL.x) * 1.5, jx)) * Nl.z);
          float grain = 0.86 + 0.28 * h11(floor(vL.y * 210.0) + floor(xo) * 37.0 + row * 11.0);
          col = lm * vec3(0.33, 0.27, 0.215) * grain * (1.0 - 0.45 * joint) + lm * sheen * 0.3;
        } else col = lm * 0.6;
        col *= 0.04 + 0.96 * smoothstep(1.3, 7.0, length(uCam - pw));
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
      }`,
  });
  const PADT = 16 / 1024;                                         // tools/blender/works_atlas.py: each tile keeps a border
  const bin = (url) => fetch(url, { signal: ac.signal }).then((r) => r.ok ? r.arrayBuffer() : Promise.reject());
  const unit = (name, tile, mats, gain) => bin(asset('../world/' + name + '.bin')).then((buf) => {
    if (gone) return;
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
    for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([(tile[0] + PADT + f[o + 3] * (1 - 2 * PADT)) / 2, (tile[1] + PADT + f[o + 4] * (1 - 2 * PADT)) / 2], i * 2); mt[i] = f[o + 5]; }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
    const a = new THREE.InstancedMesh(geo, worksMat(1, gain), mats.length), b = new THREE.InstancedMesh(geo, worksMat(-1, gain), mats.length);
    mats.forEach((m, i) => a.setMatrixAt(i, m)); b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; scene.add(a, b); ask();
  }).catch(off);                                                   // a part of the hall that does not arrive: no room, the page keeps its still
  const T4 = (x, z, ry = 0) => new THREE.Matrix4().makeRotationY(ry).setPosition(x, 0, z);
  const units = [];
  {
    const wings = []; for (let k = 0; k < (phone ? 20 : 23); k++) wings.push(T4(WL, 19.3 - k * 2.6, Math.PI / 2));
    const bays = []; for (let k = -2; k <= (phone ? 14 : 30); k++) if (k) bays.push(T4(XD + k * 3, ZE));
    const E = 3.6;                                                // the Home's exposure for these bakes (world.js)
    units.push(unit('portal', [0, 0], [T4(XD, ZE)], 2.991 * E), unit('solid', [1, 0], bays, 0.3094 * E), unit('wing', [0, 1], wings, 0.6952));
  }
  const texLoader = new THREE.TextureLoader();
  const loadTex = (url, done) => texLoader.load(url.href, (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); ask(); });
  loadTex(asset(phone ? '../world/works-lm-1k.webp' : '../world/works-lm.webp'), (t) => { t.anisotropy = 4; worksU.tLM.value = t; worksU.uHas.value = 1; });
  await slice();

  // ---------------------------------------------------------------- the ten stands (Blender: geometry + baked light)
  const standU = u({ tLM: { value: null }, uHas: { value: 0 } });
  const aOn = new THREE.InstancedBufferAttribute(new Float32Array(N), 1);
  const standMat = (mir) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, standU, { uMir: { value: mir } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat, aOn; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vOn;
      void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vOn = aOn; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uMir; uniform vec3 uCam; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vOn; ${FOG} ${HASH}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 N = normalize(vN), Nl = abs(normalize(vNl)); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb : vec3(0.3, 0.2, 0.08) * (0.2 + 0.8 * smoothstep(0.0, 2.4, pw.y));
        lm *= vMat < 1.5 ? vec3(0.92, 0.69, 0.42) * (0.46 + 0.16 * vOn) : vec3(1.25 * (0.62 + 0.75 * vOn));        // the lamp of the plate being read is turned up (night first: the brass a pool, never a sign)
        float s = vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y;
        float brush = 0.5 * h11(floor(s * 300.0)) + 0.3 * h11(floor(s * 760.0)) + 0.2 * h11(floor(s * 110.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 300.0));
        vec3 V = normalize(uCam - pw); float ndv = abs(dot(N, V)); float sheen = pow(1.0 - ndv, 2.5);
        vec3 col;
        if (vMat < 1.5) col = lm * (0.74 + 0.38 * brush + sheen * 0.9);                                       // brass, finely brushed (the brushing shows)
        else { float g = 0.9 + 0.2 * h11(floor(vL.x * 400.0) + floor(vL.y * 400.0) * 57.0);                    // the plate: dark, honed; the lamp slides on it
          col = lm * vec3(0.105, 0.135, 0.122) * g + sheen * vec3(0.03, 0.036, 0.03) + vec3(0.0016, 0.0024, 0.002); }
        float d = length(uCam - pw);
        col *= 0.3 + 0.7 * smoothstep(0.5, 2.2, d);
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.7 : 1.0), uFogC, fogF(d)), 1.0);
      }`,
  });
  const standM = (i, sx = 1) => new THREE.Matrix4().makeRotationY(TH).multiply(new THREE.Matrix4().makeScale(sx, 1, 1)).setPosition(0, 0, -i * STEP);
  let standMesh = null;
  units.push(bin(asset('../room-research/stand.bin')).then((buf) => {
    if (gone) return;
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
    for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([f[o + 3], f[o + 4]], i * 2); mt[i] = f[o + 5]; }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
    geo.setAttribute('aOn', aOn);
    const a = new THREE.InstancedMesh(geo, standMat(1), N), b = new THREE.InstancedMesh(geo, standMat(-1), N);
    for (let i = 0; i < N; i++) a.setMatrixAt(i, standM(i));
    b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; a.userData.row = b.userData.row = true; scene.add(a, b); standMesh = a; ask();
  }).catch(off));
  loadTex(asset(phone ? '../room-research/stand-lm-512.webp' : '../room-research/stand-lm.webp'), (t) => { t.anisotropy = 4; standU.tLM.value = t; standU.uHas.value = 1; });
  loadTex(asset('../room-research/pool.webp'), (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tPool.value = t; floorU.uPool.value = 1.5; });
  await slice();

  // light that is a thing: the lamps' mouths and the lines they hang on, the door's edges (additive; an image in the floor)
  const boxVS = /* glsl */`attribute vec4 aCol; varying vec3 vW; varying vec4 vCol; void main(){ vCol = aCol; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  const boxFS = /* glsl */`uniform vec3 uCam; uniform float uMir; varying vec3 vW; varying vec4 vCol; ${FOG} ${QUIET}
    void main(){ if (vW.y * uMir < 0.0) discard; float d = length(uCam - vW); vec3 col = vCol.rgb * vCol.a * (0.04 + 0.96 * smoothstep(1.2, 4.5, d)) * quiet(); gl_FragColor = vec4(mix(col, vec3(0.0), fogF(d)) * (uMir < 0.0 ? 0.26 : 1.0), 1.0); }`;
  const boxes = (n, mirror = true) => {
    const geo = new THREE.BoxGeometry(1, 1, 1), col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); geo.setAttribute('aCol', col);
    const mk = (mir) => new THREE.ShaderMaterial({ uniforms: u({ uMir: { value: mir } }), vertexShader: boxVS, fragmentShader: boxFS, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true });
    const a = new THREE.InstancedMesh(geo, mk(1), n), b = new THREE.InstancedMesh(geo, mk(-1), n);
    b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; a.renderOrder = b.renderOrder = 3; a.userData.row = b.userData.row = true; scene.add(a); if (mirror) scene.add(b);
    const tmpM = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), s = new THREE.Vector3();
    return {
      put(i, x, y, z, sx, sy, sz, ry = 0) { e.set(0, ry, 0); q.setFromEuler(e); tmpM.compose(p.set(x, y, z), q, s.set(sx, sy, sz)); a.setMatrixAt(i, tmpM); },
      tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; },
    };
  };
  const LX = 0.62 * sH, LZ = 0.62 * cH;                           // a lamp stands 62 cm in front of its plate
  const lamps = boxes(N * 2, false), marks = boxes(N, false), door = boxes(4);   // the lamps' mouths keep no image in the floor: small bright dashes among the words
  for (let i = 0; i < N; i++) { lamps.put(N + i, LX, 5.6, LZ - i * STEP, 0.008, 4.8, 0.008); lamps.tint(N + i, LAMPC, 0.06); }
  { const jg = lin('#2FA873'); [-1, 1].forEach((sd, k) => { door.put(k, XD + sd * 0.372, 1.23, ZE, 0.012, 2.26, 0.84); door.tint(k, jg, 0.34); }); door.put(2, XD, 0.03, ZE + 0.62, 0.7, 0.02, 0.04); door.tint(2, HOT, 0.7); door.put(3, XD, 2.6, ZE + 0.6, 0.76, 0.02, 0.02); door.tint(3, GREEN, 0.7); door.done(); }
  await slice();

  // ---------------------------------------------------------------- what each plate carries: its note's number, its published title, its drawing
  const rows = Array.from(document.querySelectorAll('.posts-list .post[data-figure-target]')).slice(0, N);
  const stills = {}; { const t = document.getElementById('rr-stills'); if (t) t.querySelectorAll('[data-fig]').forEach((s) => { stills[s.dataset.fig] = s; }); }
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all([document.fonts.load('500 40px "IBM Plex Mono"'), document.fonts.load('400 26px "Newsreader"'), document.fonts.load('400 17px "IBM Plex Sans"')]).catch(() => {}) : Promise.resolve();
  const TW = 512, THh = Math.round(TW * PH / PW);
  const drawStill = (c, svg, x, y, w, h) => {
    const cw = parseFloat(svg.dataset.w) || 90, ch = parseFloat(svg.dataset.h) || 54, k = Math.min(w / (cw + 1), h / (ch + 1));
    c.save(); c.translate(x + (w - cw * k) / 2, y + (h - ch * k) / 2); c.scale(k, k);
    svg.querySelectorAll('path').forEach((el) => {
      const cl = el.classList, p = new Path2D(el.getAttribute('d'));
      const tone = cl.contains('k2') ? '#7BE3B4' : cl.contains('k3') ? '#E98377' : '#F5F2EC';
      c.globalAlpha = cl.contains('k1') ? 0.6 : 1; c.strokeStyle = c.fillStyle = tone;
      if (cl.contains('l') || cl.contains('o')) { c.lineWidth = 1.2 / k; c.lineCap = 'butt'; c.setLineDash([]); c.stroke(p); return; }
      c.lineWidth = 0.56; c.lineCap = 'square'; c.lineJoin = 'miter';
      c.setLineDash(cl.contains('r2') ? [0, 2] : cl.contains('r') ? [0, 1] : []);
      if (cl.contains('b')) c.fill(p);
      c.stroke(p);
    });
    c.restore(); c.globalAlpha = 1; c.setLineDash([]);
  };
  // a title in the plate's lines: the page's own phrases (build_research PH), a head on its own line, never a word changed
  const titleLines = (li, c, maxW) => {
    const h = li.querySelector('h3'), out = []; if (!h) return out;
    const txt = (el) => el.textContent.replace(/\s+/g, ' ').trim();
    let line = '';
    const flush = () => { if (line) out.push(line); line = ''; };
    const add = (t) => { if (!t) return; const j = line ? line + ' ' + t : t; if (line && c.measureText(j).width > maxW) { flush(); line = t; } else line = j; };
    Array.from(h.children).forEach((el) => {
      if (el.classList.contains('title-sub')) return;
      if (el.classList.contains('t-head')) { flush(); line = txt(el); flush(); return; }
      const ph = el.classList.contains('ph') ? [el] : Array.from(el.querySelectorAll('.ph'));
      if (!el.classList.contains('ph')) flush();
      (ph.length ? ph : [el]).forEach((q) => add(txt(q)));
    });
    flush();
    if (!out.length) out.push(txt(h));
    return out.slice(0, 4);
  };
  const plateTex = (i) => {
    const li = rows[i], cv = document.createElement('canvas'), c = cv.getContext('2d'); cv.width = TW; cv.height = THh;
    const bandH = Math.round(THh * BAND);
    c.textBaseline = 'alphabetic';
    c.font = '500 34px "IBM Plex Mono", ui-monospace, monospace'; c.fillStyle = '#7BE3B4'; c.fillText(String(i + 1).padStart(2, '0'), 34, 56);
    if (li) {
      c.font = '400 25px "Newsreader", Georgia, serif'; c.fillStyle = '#F5F2EC';
      const lines = titleLines(li, c, TW - 64), lh = lines.length > 3 ? 26 : 30;
      lines.forEach((l, k) => { let t = l; while (c.measureText(t).width > TW - 60 && t.length > 8) t = t.slice(0, -2); c.fillText(t, 34, (lines.length > 3 ? 90 : 94) + k * lh); });
      c.fillStyle = 'rgba(245,242,236,.34)'; c.fillRect(34, bandH - 1, TW - 68, 1);
      const svg = stills[li.dataset.figureTarget];
      if (svg) { try { drawStill(c, svg, 40, bandH + 34, TW - 80, THh - bandH - 120); } catch (e) { /* the plate keeps its title */ } }
      c.font = '400 16px "IBM Plex Sans", system-ui, sans-serif'; c.fillStyle = 'rgba(245,242,236,.6)'; c.fillText(li.dataset.capH || 'Illustrative', 34, THh - 34);
    }
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
  };
  const prints = [];
  const printMat = (tex, mir) => new THREE.ShaderMaterial({
    uniforms: u({ tMap: { value: tex }, uK: { value: 0.5 }, uHide: { value: 0 }, uMir: { value: mir } }), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide,
    vertexShader: /* glsl */`varying vec2 vUv; varying vec3 vW; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`uniform sampler2D tMap; uniform float uK, uHide, uMir; uniform vec3 uCam; varying vec2 vUv; varying vec3 vW; ${FOG}
      void main(){ if (vW.y * uMir < 0.0) discard; vec4 t = texture2D(tMap, vUv); float keep = 1.0 - uHide * (1.0 - smoothstep(${(1 - BAND - 0.012).toFixed(3)}, ${(1 - BAND + 0.004).toFixed(3)}, vUv.y));
        float d = length(uCam - vW); gl_FragColor = vec4(t.rgb * t.a * uK * keep * (1.0 - fogF(d)) * (uMir < 0.0 ? 0.35 : 1.0), 1.0); }`,
  });
  const faceM = (i) => standM(i).multiply(new THREE.Matrix4().makeTranslation(0, PY, 0)).multiply(new THREE.Matrix4().makeRotationX(-TILT)).multiply(new THREE.Matrix4().makeTranslation(0, 0, 0.016));
  fontsReady.then(() => {
    const geo = new THREE.PlaneGeometry(PW, PH), flip = new THREE.Matrix4().makeScale(1, -1, 1);
    for (let i = 0; i < N; i++) {
      const tex = plateTex(i), a = new THREE.Mesh(geo, printMat(tex, 1)), b = new THREE.Mesh(geo, printMat(tex, -1));
      a.matrixAutoUpdate = b.matrixAutoUpdate = false; a.matrix.copy(faceM(i)); b.matrix.copy(flip).multiply(faceM(i)); a.matrixWorldNeedsUpdate = b.matrixWorldNeedsUpdate = true;
      a.frustumCulled = b.frustumCulled = false; a.renderOrder = b.renderOrder = 2; a.userData.row = b.userData.row = true; scene.add(a, b); prints[i] = [a, b];
    }
    ask();
  });
  await slice();

  // ---------------------------------------------------------------- develop: bloom, a streak on the hottest lights, the film's curve, grain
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
    uFade: { value: 0 }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0, 0, 0, 0) }, uTop: { value: 0.08 }, uAll: { value: 0 },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uFade, uTop, uAll; uniform vec4 uScrim; uniform vec3 uInk; varying vec2 vUv;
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
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.35, uScrim.w + 1e-4, 1.0 - vUv.y)) * step(1e-3, uScrim.w) * 0.88;
        c *= 1.0 - clamp(max(sc, uAll), 0.0, 0.985);                                      // where the words stand, the room is quieter
        c *= 1.0 - 0.78 * smoothstep(1.0 - uTop * 2.4, 1.0 - uTop * 0.7, vUv.y);            // and under the page's own bar
        c *= uExposure * 1.2;
        c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
        c = film(c);
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c, uInk, uFade);
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l))) * (1.0 - uFade * 0.6);
        gl_FragColor = vec4(c, 1.0);
      }`);

  let W = 2, H = 2, CW = 1, CH = 1, quality = 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NB = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = Math.min(stage.clientWidth || 1, (window.innerWidth || 1440) * 1.25); CH = Math.min(stage.clientHeight || 1, (window.innerHeight || 900) * 1.25);   // never larger than the window (a page whose sheet did not load)
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w !== W || h !== H) {
      W = w; H = h; renderer.setSize(W, H, false);
      [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
      sceneRT = rt(W, H, true); bd = []; bu = [];
      for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
      sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
      devU.uRes.value.set(W, H); camera.aspect = W / H;
    }
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
    layout();
  }
  await slice();

  // ---------------------------------------------------------------- the page around the picture
  const plate = host.querySelector('.rs-plate'), motionBtns = Array.from(host.querySelectorAll('.rr-motion'));
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3(), cA = new THREE.Vector3();
  let time = 4.0, last = 0, e = 0, eT = 0, act = 0, actT = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false, born = 0;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, wide = false, pw = 440, ph = 440, pshow = -1, held = null, heldWords = false, bare = -1, figK = 0, hideK = 0;
  const on = new Float32Array(N);
  // the figure's own box (the .rs-plate) keeps one size; the camera stands where a plate's face is exactly that large
  function layout() {
    wide = mqWide.matches && !!plate && !host.querySelector('.rs-shelf.no-plate');
    pw = Math.round(Math.min(clamp(0.31 * CW, 352, 480), (CH - 176) / (PH / (PW * 0.9))));
    ph = Math.round(pw * 5 / 6 + 76);
    host.style.setProperty('--rr-pw', pw + 'px');
    host.classList.toggle('is-plate', wide);
    if (!wide && plate && pshow !== -1) { plate.style.transform = ''; plate.style.opacity = ''; plate.style.visibility = ''; pshow = -1; }
    ask();
  }
  const Q = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()], S = [[0, 0], [0, 0], [0, 0], [0, 0]];
  function setCam(s) {
    // s.e: 0 the first screen, 1 at a plate; s.a: which plate (it may stand between two while the camera walks)
    const narrow = mqNarrow.matches, sq = held && held.on != null ? held : null, hv = held && !sq ? held : VIEWS[narrow ? 'heroP' : 'hero'], a = s.a, ee = sq ? 1 : held ? 0 : s.e;
    const hz = 0;
    const idle = reduced || paused || held ? 0 : sstep(0, 3, born ? (performance.now() - born) / 1000 : 0);
    let rp, rt2, rf, rx, ry;
    cA.set(0, PY, -a * STEP);
    if (sq) {
      rf = sq.fov || 30; const D = (CH / 2) / Math.tan(rf * Math.PI / 360) / (sq.w * CW / (PW * (sq.sx || 1)));
      rp = tmp.copy(cA).addScaledVector(NRM, D); rt2 = cA; rx = sq.at[0]; ry = sq.at[1];
    } else if (wide && !held) {
      const ppm = pw / (PW * 0.9); rf = 30; const D = (CH / 2) / Math.tan(rf * Math.PI / 360) / ppm;
      rp = tmp.copy(cA).addScaledVector(NRM, D); rt2 = cA; rx = (CW * 0.5 + Math.min(CW, 1440) * 0.19) / CW + (CW < 1200 ? 0.035 : 0); ry = clamp((CH * 0.5 + 34) / CH, 0.4, 0.6);
    } else {
      const wv = VIEWS.walk; rp = tmp.set(wv[0][0], wv[0][1], wv[0][2] - a * STEP); rt2 = cA.set(wv[1][0], wv[1][1], wv[1][2] - a * STEP); rf = wv[2] * (narrow ? 1.25 : 1); rx = wv[3][0]; ry = wv[3][1];
    }
    cp.set(hv[0][0], hv[0][1], hv[0][2] + hz).lerp(rp, ee); ct.set(hv[1][0], hv[1][1], hv[1][2] + hz).lerp(rt2, ee);
    let fov = lerp(hv[2], rf, ee), lensX = lerp(hv[3][0], rx, ee), lensY = lerp(hv[3][1], ry, ee);
    const lo = held || reduced ? 0 : sstep(0, 1, s.out);          // leaving: the camera turns from the plate to the far end and the door
    if (lo > 0) { const lv = VIEWS[narrow ? 'leaveP' : 'leave']; cp.lerp(tmp.set(lv[0][0], lv[0][1], lv[0][2]), lo); ct.lerp(tmp.set(lv[1][0], lv[1][1], lv[1][2]), lo); fov = lerp(fov, lv[2], lo); lensX = lerp(lensX, lv[3][0], lo); lensY = lerp(lensY, lv[3][1], lo); }
    // a breath of drift, and the pointer leans the camera (a little at a plate: the figure lies on it)
    const far = (1 - ee) * (1 - lo), k = idle * (0.035 + 0.9 * far), t = time;
    cp.x += Math.sin(t * 0.21) * 0.5 * k + ptrSX * (0.06 + 0.8 * far) * (held ? 0 : 1); cp.y += Math.sin(t * 0.17 + 1.3) * 0.14 * k + ptrSY * (0.03 + 0.22 * far) * (held ? 0 : 1); cp.z -= far * idle * 1.2 * Math.sin(t * 0.05);
    cp.y = Math.max(cp.y, 0.45);
    camera.fov = fov; camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    camera.setViewOffset(W, H, (0.5 - lensX) * W, (0.5 - lensY) * H, W, H);
    camera.updateMatrixWorld();
  }
  // the figure's box is laid on the plate: its four corners follow the plate's, through the lens
  function placePlate(s) {
    if (!wide || !plate || held) return;
    const o = figK;
    if (o < 0.01) { if (pshow !== 0) { plate.style.opacity = '0'; plate.style.visibility = 'hidden'; pshow = 0; } return; }
    const a = Math.round(actT), hw = PW * 0.45, top = PH / 2 - PH * BAND - 0.012, hm = ph / (pw / (PW * 0.9)), sr = stage.getBoundingClientRect();
    const cen = tmp.set(0, PY, -a * STEP);
    Q[0].copy(cen).addScaledVector(RIGHT, -hw).addScaledVector(UPP, top).addScaledVector(NRM, 0.02);
    Q[1].copy(cen).addScaledVector(RIGHT, hw).addScaledVector(UPP, top).addScaledVector(NRM, 0.02);
    Q[2].copy(cen).addScaledVector(RIGHT, hw).addScaledVector(UPP, top - hm).addScaledVector(NRM, 0.02);
    Q[3].copy(cen).addScaledVector(RIGHT, -hw).addScaledVector(UPP, top - hm).addScaledVector(NRM, 0.02);
    for (let i = 0; i < 4; i++) { Q[i].project(camera); if (Q[i].z >= 1) { plate.style.opacity = '0'; return; } S[i][0] = sr.left + (Q[i].x * 0.5 + 0.5) * CW; S[i][1] = sr.top + (-Q[i].y * 0.5 + 0.5) * CH; }
    const [x0, y0] = S[0], [x1, y1] = S[1], [x2, y2] = S[2], [x3, y3] = S[3];
    const dx1 = x1 - x2, dx2 = x3 - x2, sx = x0 - x1 + x2 - x3, dy1 = y1 - y2, dy2 = y3 - y2, sy = y0 - y1 + y2 - y3, den = dx1 * dy2 - dx2 * dy1;
    if (Math.abs(den) < 1e-6) return;
    const g = (sx * dy2 - dx2 * sy) / den, h = (dx1 * sy - sx * dy1) / den;
    const m = [(x1 - x0 + g * x1) / pw, (y1 - y0 + g * y1) / pw, 0, g / pw, (x3 - x0 + h * x3) / ph, (y3 - y0 + h * y3) / ph, 0, h / ph, 0, 0, 1, 0, x0, y0, 0, 1];
    plate.style.transform = 'matrix3d(' + m.map((v) => +v.toFixed(7)).join(',') + ')';
    const near = 1 - sstep(0.1, 0.42, Math.abs(act - a));                                                // while the camera walks to the next plate, the figure waits
    plate.style.opacity = (o * near).toFixed(3); if (pshow !== 1) { plate.style.visibility = 'visible'; pshow = 1; }
  }

  function render(s) {
    setCam(s);
    const sq = held && held.on != null, ee = sq ? 1 : held ? 0 : s.e, narrow = mqNarrow.matches, words = held ? !!heldWords : true;
    G.uTime.value = time; G.uCam.value.copy(camera.position); G.uView.value.set(W, H);
    G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    const fd = camera.position.distanceTo(ct); G.uFocus.value = lerp(fd * 0.62, fd, ee); G.uAp.value = lerp(0.012, 0.012, ee);
    G.uAct.value.set(s.a, ee, 0, 0);
    // how far the page's live figure lies on the plate being read; as the room is left the plate takes its own print back
    // (the figure goes first, then the print comes: the two drawings are never seen one over the other)
    const fe = wide && !held ? sstep(0.82, 0.99, ee) : 0, gone = host.classList.contains('is-out') ? 0 : 1;
    figK = fe * (reduced ? gone : 1 - sstep(0.0, 0.07, s.out)); hideK = fe * (reduced ? gone : 1 - sstep(0.07, 0.2, s.out));
    if (dust) dust.material.uniforms.uK.value = sq ? 0 : 1;      // a plate's still carries no dust: the page draws it, moving (room-research-load.js)
    // the words stand left of the picture (over it on a phone); behind the list the whole room stands back
    if (!words) { devU.uScrim.value.set(0, 0, 0, 0); devU.uAll.value = 0; G.uQuiet.value.set(-0.3, 0.2, 0, 0); }
    else if (narrow) { devU.uScrim.value.set(0, 0, 0, lerp(0.56, 0, ee)); devU.uAll.value = 0.88 * sstep(0.2, 0.9, ee); G.uQuiet.value.set(-0.3, 0.2, 0, 0.85 * sstep(0.2, 0.9, ee)); }
    else {
      const ko = sstep(0, 0.22, s.out);                                                                  // leaving, the edge opens into a slope: the last board and the door are not cut off
      devU.uScrim.value.set(lerp(0.1, wide ? lerp(0.488, 0.36, ko) : 0.5, ee), lerp(0.6, wide ? lerp(0.501, 0.74, ko) : 0.9, ee), lerp(0.8, wide ? 1 : 0.86, ee), 0);      // beside the list the room begins where the board does: a board that leaves never crosses a row
      devU.uAll.value = wide ? 0 : 0.8 * ee;
      G.uQuiet.value.set(lerp(-0.42, -0.2, ee), lerp(0.1, 0.08, ee), lerp(0.84, 0.94, ee), 0);
    }
    devU.uStreak.value = 0.05 * (1 - devU.uAll.value);           // the door's streak stands back with the room behind the list (it ran through a phone's rows)
    devU.uBloom.value = lerp(0.62, 0.3, sstep(0, 0.3, held ? 0 : s.out));                                    // the far door is a light, not a glare
    devU.uFade.value = held ? 0 : 0.3 * sstep(0.6, 1, s.out);
    // each lamp's mouth, lit; the one being read is turned up, the rest stand back a little while a plate is read
    for (let i = 0; i < N; i++) {
      const k = clamp(1 - Math.abs(s.a - i)) * ee; on[i] += (k - on[i]) * (held ? 1 : 0.5); aOn.array[i] = lerp(0.5, lerp(0.16, 1, on[i]), ee);
      lamps.put(i, LX, 3.07, LZ - i * STEP, 0.34, 0.012, 0.34, TH); lamps.tint(i, LAMPC, lerp(2.4, lerp(1.2, 3.4, on[i]), ee));
      marks.put(i, 0.62 * cH, 0.012, -i * STEP - 0.62 * sH + 0.3, 0.5, 0.01, 0.02, TH); marks.tint(i, HOT, wide ? 2.2 * on[i] : 0);
      const pr = prints[i]; if (pr) { const kk = i === bare ? 0 : lerp(0.62, lerp(0.3, 0.95, on[i]), ee); for (const m of pr) { m.material.uniforms.uK.value = kk; m.material.uniforms.uHide.value = on[i] * hideK; } }
      if (held) marks.tint(i, HOT, 0);
    }
    aOn.needsUpdate = true; lamps.done(); marks.done();
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    pass(developMat, null);
    placePlate(s);
  }

  // where the reader is: how far the list has come up (0 the first screen, 1 reading), which note is pointed at, how far the room has left
  const sv = { e: 0, a: 0, out: 0 }, narrow0 = matchMedia('(max-width: 759.98px)');
  function where() {
    const r0 = rows[0] ? rows[0].getBoundingClientRect().top : 1e9, hb = host.getBoundingClientRect().bottom;
    eT = sstep(CH * 0.98, CH * 0.5, r0);
    const cur = rows.findIndex((li) => li.classList.contains('is-current')); if (cur >= 0) actT = cur;
    sv.out = 1 - sstep(CH * 0.3, CH * 0.98, hb);
    if (narrow0.matches) onScreen = r0 > CH * 0.12;                 // a phone reads the list on plain ink (room-research.css): behind it nothing is drawn
    host.classList.toggle('is-out', hb < CH * 0.62); host.classList.toggle('at-top', eT < 0.1);
  }
  function controls() { motionBtns.forEach((b) => { b.hidden = !started || reduced; }); }
  function begin() { if (started) return; started = true; born = performance.now(); host.classList.add('is-on'); controls(); }
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  let parked = false, raf = 0;
  rouse = () => { if (parked && !gone) { parked = false; requestAnimationFrame(loop); } };
  const nap = () => { cancelAnimationFrame(raf); parked = true; last = 0; };   // paused or calm, at rest: no frame is asked for until ask()
  function loop(now) {
    if (gone) return;
    if (!visible || (!onScreen && started)) { parked = true; last = 0; return; }   // the first frame is drawn wherever the reader is
    raf = requestAnimationFrame(loop);
    if (api.frozen) { last = 0; return; }
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    where();
    if (!paused && !reduced) { ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3)); }   // paused or calm: the picture answers the reader's scroll and nothing else
    if (reduced) {
      // no travel and no clock: the picture is the first screen's or the plate's, and changes by a crossfade
      const we = eT > 0.5 ? 1 : 0, changed = we !== sv.e || actT !== sv.a;
      if (changed && !swapping) { swapping = true; canvas.style.opacity = '0'; if (plate && wide) plate.style.opacity = '0'; setTimeout(() => { sv.e = e = we; sv.a = act = actT; for (let i = 0; i < N; i++) on[i] = i === actT ? we : 0; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { render(sv); render(sv); dirty = false; begin(); }
      if (!dirty && !swapping) nap();
      return;
    }
    const be = e, ba = act;
    e += (eT - e) * (1 - Math.exp(-dt * 5.5)); if (Math.abs(eT - e) < 0.0004) e = eT;
    act += (actT - act) * (1 - Math.exp(-dt * 3.6)); if (Math.abs(actT - act) < 0.0006) act = actT;
    const moving = Math.abs(e - be) > 1e-5 || Math.abs(act - ba) > 1e-5 || (!paused && Math.abs(ptrSX - ptrX * ptrOn) > 0.002);
    if (paused && !moving && !dirty) return nap();
    if (!paused) time += dt;
    sv.e = e; sv.a = act; render(sv); dirty = false; begin();
    // hold the frame rate: give up resolution before smoothness
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6) { quality *= 0.85; slow = 0; resize(); }
  }
  await slice();

  // ---------------------------------------------------------------- wiring
  if (gone) return;
  const api = window.__rr = Object.defineProperties(api0, Object.getOwnPropertyDescriptors({
    frozen: false, get frames() { return frames; }, get quality() { return quality; }, get size() { return [W, H]; }, get state() { return { e, act, wide, pw, ph, prints: prints.length }; },
    // one exact picture of a named view (for the stills): a = the plate it is taken at, hide = that plate without its print
    // view: 'hero' | 'heroP' (the page's first screen, words' scrim and all), a view of VIEWS' form, or { on, w, at, fov }
    snap(view, t, q, hide) { const named = typeof view === 'string'; held = named ? VIEWS[view] : view.hall ? Object.assign(view.v, { hall: true }) : view; heldWords = named; const a = held.on != null ? held.on : 0;
      bare = hide ? a : -1; if (t != null) time = t; const s = { e: 0, a, out: 0 }; on.fill(0);
      const kids = held.hall ? scene.children.filter((k) => k.visible && k.userData.row) : []; for (const k of kids) k.visible = false;   // the hall alone, without its row of boards and the ranks (the head of a note, a post, the blog)
      const wideP = held.sx && standMesh;                        // a still may ask for its plate wider (the head of a note or a post: the page's figure is wide)
      if (wideP) { standMesh.setMatrixAt(a, standM(a, held.sx)); standMesh.instanceMatrix.needsUpdate = true; }
      render(s); render(s); const d = canvas.toDataURL('image/webp', q || 0.86);
      if (wideP) { standMesh.setMatrixAt(a, standM(a)); standMesh.instanceMatrix.needsUpdate = true; }
      for (const k of kids) k.visible = true;
      held = null; heldWords = false; bare = -1; on.fill(0); ask(); return d; },
    tick(t) { api.frozen = true; where(); e = eT; act += (actT - act) * 0.16; time = t; sv.e = e; sv.a = act; render(sv); begin(); },     // one exact frame (for recording)
  }));
  // every listener ends with the room (one signal), and so do the observers and the graphics context
  const end = { signal: ac.signal }, endP = { passive: true, signal: ac.signal };
  const ro = new ResizeObserver(() => { resize(); ask(); }), io = new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; ask(); }, { rootMargin: '80px' });
  const noted = new MutationObserver(ask); rows.forEach((li) => noted.observe(li, { attributes: true, attributeFilter: ['class'] }));   // the list marks its current note (research.js): the room follows it
  stop = () => { ro.disconnect(); io.disconnect(); noted.disconnect(); canvas.style.opacity = ''; host.style.removeProperty('--rr-pw'); motionBtns.forEach((b) => { b.hidden = true; }); dispose(); delete window.__rr; };
  host.classList.add('is-live');
  resize();
  ro.observe(stage); io.observe(host);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, end);
  addEventListener('scroll', () => { ask(); }, endP);
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    addEventListener('pointermove', (ev) => { const r = stage.getBoundingClientRect(); ptrX = ((ev.clientX - r.left) / r.width) * 2 - 1; ptrY = -(((ev.clientY - r.top) / r.height) * 2 - 1); ptrOn = 1; }, endP);
    document.addEventListener('pointerleave', () => { ptrOn = 0; }, end);
  }
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); controls(); ask(); };
  mqReduce.addEventListener('change', setReduced, end); setReduced();
  mqWide.addEventListener('change', layout, end); mqNarrow.addEventListener('change', () => { ask(); }, end);
  document.addEventListener('figure:none', () => setTimeout(() => { if (!gone) layout(); }, 0), end);
  motionBtns.forEach((b) => b.addEventListener('click', () => { paused = !paused; motionBtns.forEach((x) => { x.textContent = paused ? 'Play motion' : 'Pause motion'; x.setAttribute('aria-pressed', String(paused)); }); host.classList.toggle('is-paused', paused); ask(); }, end));
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); }, end);
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await Promise.all(units); if (gone || host.classList.contains('is-off')) return off();   // no first frame without the hall's parts (the loader's deadline is the limit, and it is final)
  await Promise.race([fontsReady, new Promise((r) => setTimeout(r, 600))]);
  if (gone) return;
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); if (gone) return; }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); if (gone) return; }
    await (warm = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));
  } catch (err) { /* the first frame compiles what is missing */ }
  if (!gone) requestAnimationFrame(loop);
}
