/* OpenEXA Security Architecture: the building in section, live. The same building as the Home's night room (world.js),
   cut open on its front: four floors that estimate (01 signal intelligence, 02 the model layer, 03 domain-specific
   agents, 04 the Execution Council), the stone boundary with its five brass-cased openings, four floors that are
   deterministic (05 routing, 06 execution, 07 MCP server, 08 authentication).
   The first screen says the split at a glance: the upper four in the cool light of the crowd's floor, the lower four in
   brass, and the boundary between them drawn out to a band taller than any floor (uLift). Each layer is named beside its
   own floor, and two proposals stay drawn: one stops at the Council, one crosses and settles.
   Then the reader's scroll goes down the building floor by floor, the boundary a stop of its own. The eight-layer
   explorer (arch.js) stands beside it whole, as the index of that descent: the floor the camera is at is the layer it
   holds open, and choosing a layer takes the camera to its floor. A reader who stops between two floors is carried to the
   nearer one; the page's own scroll is not touched.
   Loaded after first paint by room-arch-load.js as a module; three r181 is vendored. The building is modelled and its
   light baked in Blender (tools/blender/room_arch.py -> assets/room-arch/). No frame is drawn while the stage is off
   screen or the tab is hidden. Reduced motion: no camera travel and no clock, one still per station, crossfaded. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-room-arch]');
const root = document.documentElement;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
const asset = (name) => new URL('assets/room-arch/' + name, document.baseURI).href;   // from the site's root: the deployed copy serves scripts from /assets/v/<hash>/

// the film's colours (world.js)
const C = { agent: '#DDF3E6', lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512' };
// the building, as tools/blender/room_arch.py builds it (three.js: x across, y up, the cut on z = 0, the rooms behind it)
const D = 13, CLEAR = 3.3, LANES = [-6, -3, 0, 3, 6], B0 = 14.4, B1 = 16, TOP = 30.5;
const Z = [26.8, 23.2, 19.6, 16.0, 10.8, 7.2, 3.6, 0];        // the floors of layers 01..08
const GY = D - 1.3;                                           // the Council's wall stands this far in
const SMAX = 10, BOUND = 5;                                   // stations: 0 the first screen, 1-4 layers 01-04, 5 the boundary, 6-9 layers 05-08, 10 the hand-over
const stationOf = (i) => (i < 4 ? i + 1 : i + 2);
const layerAt = (st) => (st >= 1 && st <= 4 ? st - 1 : st > BOUND ? Math.min(st, 9) - 2 : -1);   // 08 stays open through the hand-over
const HI = 2.6;                                               // the first screen's boundary: this much taller than it stands
const liftY = (y, k) => y + k * HI * clamp((y - B0) / (B1 - B0));   // what is above it goes up with it
// the scroll as the room reads it: each station holds for half of its stretch, and a reader who stops between two is carried to the nearer one
const journey = (v, still) => { const i = Math.min(Math.floor(v), SMAX), t = clamp((v - i - 0.27) / 0.46); return i + (still ? Math.round(t) : t); };

// the camera's line: [position, target, field of view], one per station
const KEYS = [
  [[-34.0, 36.0, 122.0], [0.0, 15.0, -5.0], 18],               // the first screen: a long lens from above and the left, so every floor shows what stands on it (its size and place come from the page's own box: fit)
  [[-3.6, Z[0] + 1.75, 11.0], [1.6, Z[0] + 1.45, -6.5], 33],
  [[3.4, Z[1] + 1.6, 10.4], [-0.6, Z[1] + 1.25, -6.5], 33],
  [[-4.2, Z[2] + 2.3, 9.4], [1.2, Z[2] + 0.55, -6.0], 36],
  [[2.8, Z[3] + 1.6, 10.6], [-0.4, Z[3] + 1.4, -11.0], 32],
  [[-16.2, 15.75, 8.4], [-3.4, 15.15, -0.45], 30],            // the boundary from the building's end: the words on the night, the stone and its green openings running into the depth
  [[3.2, Z[4] + 1.9, 10.2], [-1.0, Z[4] + 0.9, -6.0], 34],
  [[-4.2, Z[5] + 2.05, 9.6], [1.6, Z[5] + 0.7, -6.0], 34],
  [[0.7, Z[6] + 1.55, 11.6], [0.0, Z[6] + 1.25, -6.0], 36],            // the bays, looked into from the front
  [[-3.2, 1.55, 10.8], [1.0, 1.25, -6.0], 33],
  [[-2.6, Z[2] + 3.1, 15.0], [1.2, Z[2] + 0.1, -7.0], 34],     // the hand-over: back out, level with 03, its thousands of agents lit, while the page below rises over it
].map((k) => ({ p: new THREE.Vector3(...k[0]), t: new THREE.Vector3(...k[1]), f: k[2] }));
// on a phone the words stand at the foot of the picture: at the boundary the camera stays close on the stone (nothing lit under the words)
const KEYS_P = { 5: { p: new THREE.Vector3(-2.6, 16.3, 10.6), t: new THREE.Vector3(0.6, 15.3, 0.0), f: 31 } };

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
// the wet floor: the room is drawn once more, turned over in the floor's plane (uRef: on, the plane, the room's top)
const REFV = /* glsl */`uniform vec3 uRef; uniform float uLift; varying float vY0, vX0; vec3 refl(vec3 w){ vY0 = w.y; vX0 = w.x; w.y += uLift * clamp((w.y - ${B0.toFixed(1)}) / ${(B1 - B0).toFixed(1)}, 0.0, 1.0); w.y = mix(w.y, 2.0 * uRef.y - w.y, uRef.x); return w; }`;
const REFF = /* glsl */`uniform vec3 uRef; uniform float uSlice; varying float vY0, vX0; void cut(){ if (abs(vX0) > uSlice) discard; if (uRef.x > 0.5 && (vY0 < uRef.y + 0.04 || vY0 > uRef.z)) discard; }`;

const api0 = {};
let wake = null, stop = null;
// the one way out is the guard's (turn.js): final. Here, what only the room knows: its controls go, the explorer's own
// drawing wakes, the loop and the graphics context end (stop)
const guard = window.OXA && window.OXA.room, off = guard && guard.off;
if (host && guard) {
  host.addEventListener('room:off', () => {
    host.querySelectorAll('.ra-first, .ra-open').forEach((el) => { el.classList.remove('is-gone'); });
    host.querySelectorAll('.ra-motion').forEach((el) => { el.hidden = true; });
    if (wake) { wake(); wake = null; }
    if (stop) stop();
  });
  setTimeout(() => { boot().catch(off); }, 0);
}

async function boot() {
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.ra-stage'), canvas = host.querySelector('.ra-cv');
  const btns = Array.from(host.querySelectorAll('.arch-layer')), boundRow = host.querySelector('.arch-bound'), boundBtn = document.createElement('button');
  if (host.classList.contains('is-off')) return;                    // let go before the room arrived: it stays the ordinary page
  if (!stage || !canvas || btns.length !== 8) return off();        // the explorer is the room's index: without it the page stays as it reads
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  renderer.debug.checkShaderErrors = !!window.__raDebug;
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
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
  const camera = new THREE.PerspectiveCamera(28, 1.6, 0.3, 620);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(60, 400) },
    uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.02 }, uView: { value: new THREE.Vector2(1, 1) }, uRef: { value: new THREE.Vector3(0, 0, TOP + 1) }, uLift: { value: 0 }, uSlice: { value: 99 }, uSplit: { value: 0 }, uFar: { value: 0 },
  };
  const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), PAPER = lin(C.paper), LAMP = lin(C.lamp);
  const u = (o) => Object.assign({}, G, o);
  const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); black.needsUpdate = true;
  let dirty = true, rouse = () => {};
  const ask = () => { dirty = true; rouse(); };   // the picture has changed: a frame is owed

  // ---------------------------------------------------------------- the building (Blender: geometry + baked light)
  const roomU = u({ tLM: { value: black }, uHas: { value: 0 }, uGain: { value: 2.6 }, uG: { value: GREEN }, tRefl: { value: black }, uReflK: { value: 1 } });
  const roomMat = new THREE.ShaderMaterial({
    uniforms: roomU, side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; varying vec3 vP, vN; varying vec2 vUv; varying float vMat; ${REFV}
      void main(){ vUv = uv; vMat = aMat; vN = normal; vP = position; gl_Position = projectionMatrix * viewMatrix * vec4(refl(position), 1.0); }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM, tRefl; uniform float uHas, uGain, uReflK, uTime, uSplit, uFar; uniform vec3 uCam, uG; uniform vec2 uView; varying vec3 vP, vN; varying vec2 vUv; varying float vMat; ${FOG} ${HASH} ${REFF}
      void main(){
        cut();
        if (uRef.x > 0.5 && vMat > 4.5 && vMat < 5.5) discard;                                              // a floor is not seen in a floor
        vec3 Na = abs(normalize(vN)); vec3 pw = vec3(vP.x, mix(vP.y, 2.0 * uRef.y - vP.y, uRef.x), vP.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * uGain : vec3(0.05, 0.035, 0.015) * (0.4 + 0.6 * Na.z);
        float gk = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0) * smoothstep(0.03, 0.12, lm.g);                                  // lit by an opening's green
        float inB = step(${(B0 - 0.11).toFixed(2)}, vP.y) * step(vP.y, ${(B1 + 0.11).toFixed(2)}) * step(-1.1, vP.z);        // the boundary's band, at the cut
        float ln = exp(-abs(vP.z + 0.125) / 0.06) + 0.6 * exp(-abs(vP.z + 0.775) / 0.08);                   // inside a casing the green is two lines: at its mouth, deep in
        vec3 grn = mix(uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.6, 1.5), uG * (0.035 + 0.75 * ln), inB);
        float hi = step(${(B1 - 0.02).toFixed(2)}, vP.y) * (1.0 - gk);                                                        // the four floors that estimate: the crowd's own cool light; the four below stay brass
        lm = mix(lm, dot(lm, vec3(0.42, 0.46, 0.12)) * vec3(0.74, 0.92, 0.86) * 0.9, hi * uSplit);
        lm *= 1.0 + uFar * 0.75 * (1.0 - step(14.0, vP.y));
        lm = mix(lm, grn * (1.0 + uFar * 1.4 * inB), gk);                                                     // green, never white
        lm *= 1.0 + 1.3 * step(${Z[6].toFixed(1)}, vP.y) * step(vP.y, ${(Z[6] + CLEAR + 0.1).toFixed(1)});                                        // 07's bays hold more light
        // the cut is seen from outside: a low even light reaches every cut edge, and the boundary's stone is washed from under 04's nosing
        float cutF = step(0.9, Na.z) * step(-0.3, vP.z), pk = 0.5 + 0.5 * cos(2.0944 * (vP.x + 1.5));
        float wash = 0.1 + inB * step(vP.y, ${B1.toFixed(1)}) * 0.9 * (0.3 + 0.7 * pk) * exp(-(${B1.toFixed(1)} - vP.y) / 0.75);
        lm += cutF * wash * (vMat < 1.5 ? vec3(0.8, 0.55, 0.2) : vMat < 2.5 ? vec3(0.62, 0.56, 0.5) : vec3(0.3)) * vec3(1.0, 0.88, 0.7);
        float s = vP.x * Na.z + vP.z * Na.x + (vP.x + vP.z) * Na.y;
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));       // brushed along the upright
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float ndv = abs(dot(normalize(vN), V)), sheen = pow(1.0 - ndv, 2.5);
        float dC = length(uCam - pw);
        vec3 col;
        if (vMat < 1.5) col = lm * (0.62 + 0.62 * brush + sheen * 1.1);                                     // brass
        else if (vMat < 2.5) {                                                                              // stone, in courses
          float hx = vP.x * Na.z + vP.z * Na.x;
          float row = floor(vP.y / 0.4), jy = (0.5 - abs(fract(vP.y / 0.4) - 0.5)) * 0.4;
          float xo = (hx + 0.6 * mod(row, 2.0)) / 1.2, jx = (0.5 - abs(fract(xo) - 0.5)) * 1.2;
          float joint = max(1.0 - smoothstep(0.004, 0.008 + fwidth(vP.y) * 1.5, jy), 1.0 - smoothstep(0.004, 0.008 + fwidth(hx) * 1.5, jx));
          float grain = 0.86 + 0.28 * h11(floor(vP.y * 210.0) + floor(xo) * 37.0 + row * 11.0);
          col = lm * vec3(0.4, 0.33, 0.26) * grain * (1.0 - 0.45 * joint) + lm * sheen * 0.3;
        } else if (vMat < 3.5) col = lm * vec3(0.3, 0.33, 0.31) * (0.72 + 0.56 * h11(floor(vP.y * 320.0))) + lm * sheen * 0.8 + vec3(0.006, 0.008, 0.007) + sheen * vec3(0.03, 0.022, 0.012);   // dark machined metal
        else if (vMat < 4.5) col = vec3(0.0035, 0.005, 0.0042) + sheen * vec3(0.012, 0.01, 0.007);          // ink: what the cut leaves dark
        else if (vMat < 5.5) {                                                                              // the floor: wet, dark, a grid that shows only where light falls
          vec2 p = vP.xz; vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
          grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
          float up = clamp(V.y, 0.0, 1.0), fres = mix(0.16, 0.9, pow(1.0 - up, 2.4));
          col = lm * (0.085 + grid * 0.42) + lm * pow(1.0 - up, 4.0) * 0.5;
          if (abs(vP.y - uRef.y) < 0.06) { vec2 q = gl_FragCoord.xy / uView; q.x += (h11(floor(p.y * 9.0)) - 0.5) * 0.0016; col += texture2D(tRefl, q).rgb * fres * uReflK; }   // what stands on it, turned over
        } else {                                                                                            // 08's far wall: a plate for every permission
          vec2 q = vec2(vP.x / 0.6, vP.y / 0.42); vec2 id = floor(q), f = fract(q);
          float edge = max(smoothstep(0.42, 0.49, abs(f.x - 0.5)), smoothstep(0.4, 0.48, abs(f.y - 0.5)));
          float r = h11(id.x * 7.3 + id.y * 91.7), on = step(0.86, fract(r + floor(uTime * 0.22 + r * 9.0) * 0.137)) * step(vP.y, 2.6);
          col = lm * (0.6 + 0.62 * brush + sheen) * (1.0 - 0.6 * edge);
          col = mix(col, uG * (0.5 + 0.5 * brush) * 0.5, on * (1.0 - edge) * 0.8);
        }
        gl_FragColor = vec4(mix(col, uFogC, fogF(dC)), 1.0);
      }`,
  });
  const built = fetch(asset('arch.bin')).then((r) => (r.ok ? r.arrayBuffer() : Promise.reject())).then((buf) => {
    const nq = new Uint32Array(buf, 0, 1)[0], d = new Int16Array(buf, 4, nq * 24), nv = nq * 4;
    const pos = new Float32Array(nv * 3), uv = new Float32Array(nv * 2), mt = new Float32Array(nv), idx = new Uint16Array(nq * 6);
    for (let i = 0; i < nv; i++) { const o = i * 6; pos[i * 3] = d[o] / 1000; pos[i * 3 + 1] = d[o + 1] / 1000; pos[i * 3 + 2] = d[o + 2] / 1000; uv[i * 2] = d[o + 3] / 32767; uv[i * 2 + 1] = d[o + 4] / 32767; mt[i] = d[o + 5]; }
    for (let q = 0; q < nq; q++) idx.set([q * 4, q * 4 + 1, q * 4 + 2, q * 4, q * 4 + 2, q * 4 + 3], q * 6);
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1));
    geo.setIndex(new THREE.BufferAttribute(idx, 1)); geo.computeVertexNormals();
    const m = new THREE.Mesh(geo, roomMat); m.frustumCulled = false; scene.add(m); ask();
  }).catch(off);   // no building, no room
  const lit = new Promise((res) => {
    new THREE.TextureLoader().load(asset(phone ? 'arch-lm-1k.webp' : 'arch-lm.webp'), (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; roomU.tLM.value = t; roomU.uHas.value = 1; ask(); res(); }, undefined, res);
  });

  // the ground the building stands on: wet black, the section turned over in it
  const groundU = u({ tRefl: { value: black }, uReflK: { value: 1 }, uInk: { value: lin('#060A08') }, uGrid: { value: lin('#9fc9b6') } });
  {
    const g = new THREE.Mesh(new THREE.PlaneGeometry(1400, 1400), new THREE.ShaderMaterial({
      uniforms: groundU,
      vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`
        uniform sampler2D tRefl; uniform float uReflK; uniform vec3 uCam, uInk, uGrid, uRef; uniform vec2 uView; varying vec3 vW; ${FOG}
        void main(){
          if (uRef.x > 0.5) discard;
          vec2 p = vW.xz; float d = length(uCam - vW);
          vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
          vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
          grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
          grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
          float fx = 1.0 - smoothstep(11.0, 16.0, abs(p.x - 1.3));
          vec3 L = vec3(1.0, 0.8, 0.55) * 0.42 * fx * exp(-max(p.y, 0.0) / 9.0) * step(-0.2, p.y);            // what the open front throws on the ground
          L += vec3(0.86, 1.0, 0.92) * 0.03 * exp(-max(d - 6.0, 0.0) / 60.0);
          vec3 col = uInk * 0.55 + L * (0.05 + grid * 0.85) * mix(vec3(1.0), uGrid, 0.35);
          float up = clamp(normalize(uCam - vW).y, 0.0, 1.0);
          if (abs(uRef.y) < 0.01) col += texture2D(tRefl, gl_FragCoord.xy / uView).rgb * mix(0.3, 0.86, pow(1.0 - up, 2.2)) * uReflK;
          gl_FragColor = vec4(mix(col, uFogC, fogF(d)), 1.0);
        }`,
    }));
    g.rotation.x = -Math.PI / 2; g.frustumCulled = false; scene.add(g);
  }

  await slice();
  // ---------------------------------------------------------------- lights that are points: the agents of 03, the live data of 01, the model's face on 02
  const pointsVS = (body) => /* glsl */`
    uniform float uTime, uPx, uFocus, uAp, uK; uniform vec3 uCam; ${FOG} ${HASH} ${REFV}
    varying float vA, vB; varying vec3 vC;
    void finish(vec3 p, float size0, float bright, vec3 colr){
      p = refl(p);
      vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
      float base = size0 * uPx / d; float coc = 2.0 * uAp * uPx * abs(d - uFocus) / (d * uFocus);       // the lens: what is off the plane of focus opens into a disc
      float size = min(base + coc, 0.035 * uPx); float px = max(size, 1.5);
      vB = clamp(coc / max(base, 0.5) * 0.7, 0.0, 1.0);
      float spread = (base * base) / (size * size);
      vA = bright * mix(spread, 1.0, 0.22) * min(1.0, size / 1.5) * (1.0 - fogF(d)) * uK * (1.0 - 0.6 * uRef.x);
      vC = colr; gl_PointSize = px; gl_Position = projectionMatrix * mv;
    }
    ${body}`;
  const pointsFS = /* glsl */`
    varying float vA, vB; varying vec3 vC; ${REFF}
    void main(){
      cut();
      vec2 q = gl_PointCoord * 2.0 - 1.0; float r = length(q); if (r > 1.0 || vA < 0.002) discard;
      float core = exp(-r * r * 7.0) + pow(1.0 - r, 3.0) * 0.1;
      float disc = smoothstep(1.0, 0.82, r) * (0.34 + 0.3 * r * r);
      gl_FragColor = vec4(vC * mix(core, disc, vB) * vA, 1.0);
    }`;
  const points = (pos, seed, body, uni, order = 4) => {
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 4));
    const mat = new THREE.ShaderMaterial({ uniforms: u(Object.assign({ uK: { value: 1 } }, uni)), vertexShader: pointsVS(body), fragmentShader: pointsFS, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = order; scene.add(pts); return pts;
  };
  let agentsPts, propsPts, faceP = null;
  {
    // 03: thousands of narrow agents, in ranks
    const rnd = rng(808), step = phone ? 0.44 : 0.31, A = [];
    for (let z = -1.3; z > -12.3; z -= step) for (let x = -11.3; x < 11.3; x += step) {
      const cc = Math.floor((x + 11.3) / step), cr = Math.floor((-z - 1.3) / step);
      if (cc % 13 >= 12 || cr % 9 >= 8 || rnd() > 0.93) continue;
      A.push(x + (rnd() - 0.5) * 0.03, z + (rnd() - 0.5) * 0.03, 0.75 + 1.6 * Math.pow(rnd(), 2.2), rnd() * 6.283, 0.5 + rnd() * 1.4, rnd());
    }
    const n = A.length / 6, pos = new Float32Array(n * 3), seed = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) { pos[i * 3] = A[i * 6]; pos[i * 3 + 1] = Z[2]; pos[i * 3 + 2] = A[i * 6 + 1]; seed.set([A[i * 6 + 2], A[i * 6 + 3], A[i * 6 + 4], A[i * 6 + 5]], i * 4); }
    agentsPts = points(pos, seed, /* glsl */`
      attribute vec4 aSeed; uniform vec3 uCol;
      void main(){
        vec3 p = position; p.y += 0.3 + 0.03 * sin(uTime * aSeed.z + aSeed.y);
        float tw = 0.8 + 0.2 * sin(uTime * aSeed.z * 1.7 + aSeed.y * 3.1);
        float wave = exp(-pow((length(p.xz - vec2(0.0, -0.3)) - mod(uTime * 2.6, 26.0)) / 1.2, 2.0));           // a breath across the ranks
        vec3 c = mix(uCol, vec3(1.0, 0.93, 0.8), step(0.93, aSeed.w) * 0.6);
        finish(p, 0.085, aSeed.x * tw * 0.7 * (1.0 + wave * 0.9), c);
      }`, { uCol: { value: AGENT } });
    api0.agents = n;
    // their proposals: light leaving agents for the five places where a proposal goes down the cut
    const NP = phone ? 90 : 180, TAIL = 6, from = new Float32Array(NP * TAIL * 3), sd = new Float32Array(NP * TAIL * 4);
    for (let i = 0; i < NP; i++) {
      const a = Math.floor(rnd() * n), ph = rnd(), sp = 0.07 + rnd() * 0.06, lane = Math.floor(rnd() * 5);
      for (let k = 0; k < TAIL; k++) { const o = i * TAIL + k; from.set([A[a * 6], Z[2] + 0.32, A[a * 6 + 1]], o * 3); sd.set([ph, sp, lane, k], o * 4); }
    }
    propsPts = points(from, sd, /* glsl */`
      attribute vec4 aSeed; uniform vec3 uCol;
      void main(){
        float ph = fract(uTime * aSeed.y + aSeed.x) - aSeed.w * 0.006;
        float uu = clamp(ph, 0.0, 1.0); float e = uu * uu * (3.0 - 2.0 * uu);
        vec3 P0 = position, P2 = vec3((aSeed.z - 2.0) * 3.0, ${(Z[2] + 0.2).toFixed(2)}, -0.28);
        vec3 P1 = vec3(mix(P0.x, P2.x, 0.6), ${(Z[2] + 1.5).toFixed(2)} + h11(aSeed.x * 31.0) * 1.2, P0.z * 0.45);
        vec3 p = mix(mix(P0, P1, e), mix(P1, P2, e), e);
        float a = smoothstep(0.0, 0.08, ph) * (1.0 - smoothstep(0.86, 0.99, ph)) * (1.0 - aSeed.w * 0.15);
        finish(p, 0.04 - aSeed.w * 0.003, 1.1 * a, uCol);
      }`, { uCol: { value: lin('#FFF1D8') } }, 5);
  }
  await slice();
  {
    // 01: live data comes in along the far wall and is read at the receivers
    const n = phone ? 330 : 660, rnd = rng(4242), pos = new Float32Array(n * 3), seed = new Float32Array(n * 4);
    for (let i = 0; i < n; i++) { pos.set([-10 + 2 * Math.floor(rnd() * 11), rnd(), rnd()], i * 3); seed.set([rnd(), 0.05 + rnd() * 0.09, rnd(), rnd()], i * 4); }
    points(pos, seed, /* glsl */`
      attribute vec4 aSeed;
      void main(){
        float ph = fract(uTime * aSeed.y + aSeed.x); float e = ph * ph * (3.0 - 2.0 * ph);
        vec3 P0 = vec3(position.x + (aSeed.z - 0.5) * 9.0, ${(Z[0] + 2.2).toFixed(2)} + position.y * 0.9, -12.3);
        vec3 P1 = vec3(position.x + (aSeed.z - 0.5) * 2.0, ${(Z[0] + 2.9).toFixed(2)}, -8.6);
        vec3 P2 = vec3(position.x, ${(Z[0] + 0.5).toFixed(2)} + position.z * 1.95, -6.0 + (aSeed.w - 0.5) * 0.6);
        vec3 p = mix(mix(P0, P1, e), mix(P1, P2, e), e);
        float a = smoothstep(0.0, 0.1, ph) * (1.0 - smoothstep(0.9, 1.0, ph));
        finish(p, 0.048, (0.9 + 2.6 * step(0.9, ph)) * a, mix(vec3(0.87, 0.95, 0.9), vec3(1.0, 0.9, 0.72), aSeed.z));
      }`, {});
    // 02: the model's face, a field that is always re-read
    const nx = 34, ny = 13, m = nx * ny, p2 = new Float32Array(m * 3), s2 = new Float32Array(m * 4);
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const o = j * nx + i; p2.set([-1.98 + i * 0.12, Z[1] + 0.34 + j * 0.15, -4.76], o * 3); s2.set([rnd(), rnd() * 6.283, 0.4 + rnd(), rnd()], o * 4); }
    faceP = points(p2, s2, /* glsl */`
      attribute vec4 aSeed; uniform float uDim;
      void main(){
        float w = 0.5 + 0.5 * sin(uTime * 0.9 - position.x * 1.7 + position.y * 2.3);
        float on = step(0.45, fract(aSeed.x + floor(uTime * aSeed.z * 0.6 + aSeed.y) * 0.173));
        finish(position, 0.046, (0.34 + 2.8 * on * w) * uDim, mix(vec3(1.0, 0.9, 0.72), vec3(0.87, 0.95, 0.9), aSeed.w));
      }`, { uDim: { value: 1 } });
    // dust in the lamps' air, around the camera
    const nd = phone ? 300 : 700, pd = new Float32Array(nd * 3), sdd = new Float32Array(nd * 4);
    for (let i = 0; i < nd * 3; i++) pd[i] = rnd();
    points(pd, sdd, /* glsl */`
      attribute vec4 aSeed;
      void main(){
        vec3 box = vec3(30.0, 8.0, 30.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
        p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam;
        float inside = step(abs(p.x), 12.0) * step(p.z, 0.0) * step(-13.0, p.z);
        finish(p, 0.022, (0.015 + inside * 0.5) * (1.0 - uRef.x), vec3(1.0, 0.86, 0.66));
      }`, {}, 6);
  }

  await slice();
  // ---------------------------------------------------------------- words in the building (the film's own prints): what the page calls each floor
  const fontsReady = (document.fonts && document.fonts.load) ? document.fonts.load('400 64px Newsreader').catch(() => {}) : Promise.resolve();
  const textTex = (text, { px = 80, weight = 400, ls = 0.16 } = {}) => {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'), font = `${weight} ${px}px Newsreader, Georgia, serif`;
    c.font = font; const adv = Array.from(text, (q) => c.measureText(q).width + ls * px), w = Math.ceil(adv.reduce((x, y) => x + y, 0) + px * 0.4), h = Math.ceil(px * 1.5);
    cv.width = w; cv.height = h; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    let x = px * 0.2; for (let i = 0; i < text.length; i++) { c.fillText(text[i], x, h * 0.54); x += adv[i]; }
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; return { t, ar: w / h };
  };
  const prints = []; let bPrint = null, fPrint = null;
  const print = (text, { h = 0.3, at, flat = false, ink = false, k = 0.5, align = 0, opt } = {}) => {
    const { t, ar } = textTex(text, opt); const w = h * ar;
    const mat = ink ? new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })
      : new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(PAPER.x * k, PAPER.y * k, PAPER.z * k), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    if (flat) m.rotation.x = -Math.PI / 2;
    m.position.set(at[0] + align * w / 2, at[1], at[2]); m.userData.y = at[1]; m.renderOrder = 2; scene.add(m); prints.push(m); if (!ink) m.userData.k = k; return m;
  };
  const txt = (el) => (el ? el.textContent : '').replace(/[:\s]+$/, '').trim();
  const names = btns.map((b) => (txt(b.querySelector('.n')) + '  ' + txt(b.querySelector('.nm'))).toUpperCase());
  const boundName = (txt(boundRow && boundRow.querySelector('.sr-only, .chip')) || 'The boundary').toUpperCase();
  const floorName = txt(host.querySelector('.ra-lab--fl b')).toUpperCase();
  fontsReady.then(() => {
    const edge = { h: 0.2, k: 0.34, align: 1, opt: { px: 64, weight: 400, ls: 0.16 } };
    names.forEach((t, i) => print(t, Object.assign({ at: i === 7 ? [-11.7, 0.02, 0.5] : [-11.7, Z[i] - (i === 3 ? 0.42 : 0.165), 0.012], flat: i === 7 }, edge)));   // on each floor's cut edge (08 stands on the ground: on the ground before it)
    bPrint = print(boundName, { h: 0.28, k: 0.5, at: [1.5, 15.62, 0.014], opt: { px: 80, ls: 0.1 } });
    print('EXECUTION COUNCIL', { h: 0.3, at: [0, Z[3] + 3.0, -GY + 0.475], ink: true, opt: { ls: 0.34 } });
    if (floorName) fPrint = print(floorName, { h: 0.34, k: 0.3, at: [0, 0.02, 3.3], flat: true, opt: { px: 72, weight: 400, ls: 0.3 } });
    ask();
  });

  await slice();
  // ---------------------------------------------------------------- boxes by the hundred: lamps, strips, proposals, records (one draw each)
  const boxVS = /* glsl */`attribute vec4 aCol; attribute vec4 aAux; varying vec3 vW, vN, vL; varying vec4 vCol, vAux; ${REFV}
    void main(){ vL = position; vN = normal; vCol = aCol; vAux = aAux; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * vec4(refl(w.xyz), 1.0); }`;
  const boxFS = (kind) => /* glsl */`
    uniform vec3 uCam, uLamp; uniform float uLampR; varying vec3 vW, vN, vL; varying vec4 vCol, vAux; ${FOG} ${HASH} ${REFF}
    void main(){
      cut();
      vec3 pw = vec3(vW.x, mix(vW.y, 2.0 * uRef.y - vW.y, uRef.x), vW.z); float d = length(uCam - pw);
      vec3 col = vec3(0.0);
      ${kind === 0 ? 'col = vCol.rgb * vCol.a;' : /* glsl */`
        float front = step(0.5, abs(vN.z)); vec2 q = vL.xy + 0.5;
        float dy = vW.y - uLamp.y; float lit = exp(-dy * dy / uLampR) * 0.9 + 0.06;
        float brush = 0.6 + 0.4 * h11(floor(vW.x * 140.0) + vAux.x * 7.0);
        vec3 brass = vec3(0.86, 0.58, 0.2) * lit * brush * mix(0.3, 1.0, front);
        float row = floor(q.y * 5.0), fr = fract(q.y * 5.0); float len = 0.3 + 0.55 * h11(row * 3.7 + vAux.x * 91.0);
        float ink = front * step(1.0, row) * step(row, 3.0) * step(0.3, fr) * step(fr, 0.62) * step(0.07, q.x) * step(q.x, 0.07 + len * 0.8);
        brass *= 1.0 - ink * 0.8;
        vec3 e2 = abs(vL) * 2.0; float rim = smoothstep(0.9, 1.0, e2.y) * front;
        col = mix(brass, vCol.rgb * (0.55 + 0.45 * brush) * (1.0 - ink * 0.7), vCol.a) + rim * vec3(0.5, 0.36, 0.14) * lit;`}
      gl_FragColor = vec4(mix(col, uFogC, fogF(d)), 1.0);
    }`;
  const boxU = u({ uLamp: { value: new THREE.Vector3(13.4, 15, 3) }, uLampR: { value: 400 } });
  const boxes = (n, kind) => {
    const geo = new THREE.BoxGeometry(1, 1, 1), glow = kind === 0;
    const col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4), aux = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4);
    geo.setAttribute('aCol', col); geo.setAttribute('aAux', aux);
    const mat = new THREE.ShaderMaterial(Object.assign({ uniforms: boxU, vertexShader: boxVS, fragmentShader: boxFS(kind), side: THREE.DoubleSide }, glow ? { blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true } : {}));
    const a = new THREE.InstancedMesh(geo, mat, n); a.frustumCulled = false; if (glow) a.renderOrder = 3; scene.add(a);
    const M = a.instanceMatrix.array; M.fill(0);
    return {
      n, col, aux,
      put(i, x, y, z, sx, sy, sz) { const o = i * 16; M[o] = sx; M[o + 5] = sy; M[o + 10] = sz; M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; },
      tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; }, show(v) { a.visible = v; },
    };
  };
  // the lamps the bake was lit by, where room_arch.py hangs them
  const PEND = [];
  for (const x of [-8, -4, 0, 4, 8]) PEND.push([x, Z[0], 5.2, 2.95]);
  PEND.push([-1.2, Z[1], 6.4, 2.95], [1.2, Z[1], 6.4, 2.95], [-8.4, Z[1], 6.5, 2.95], [8.4, Z[1], 6.5, 2.95]);
  for (const x of [-9, -3, 3, 9]) PEND.push([x, Z[2], 6.5, 3.1]);
  PEND.push([0, Z[3], D - 3, 2.95]);
  const JUNC = [[-7.5, 4], [-1.5, 4], [4.5, 4], [-4.5, 8], [1.5, 8], [7.5, 8]];
  for (const j of JUNC) PEND.push([j[0], Z[4], j[1], 2.95]);
  const MROWS = [2.6, 6.4, 10.2];
  for (const x of LANES) for (const y of MROWS) PEND.push([x + 1.2, Z[5], y - 0.2, 2.7]);
  for (const x of LANES) PEND.push([x, Z[6], 4.1, 2.95], [x, Z[7], 2.3, 2.95]);
  {
    const lamps = boxes(PEND.length * 2, 0);
    PEND.forEach((p, i) => {
      lamps.put(i, p[0], p[1] + p[3], -p[2], 0.62, 0.02, 0.05); lamps.tint(i, LAMP, 2.4);
      lamps.put(PEND.length + i, p[0], p[1] + (p[3] + CLEAR) / 2, -p[2], 0.006, CLEAR - p[3], 0.006); lamps.tint(PEND.length + i, LAMP, 0.05);
    });
    lamps.done();
  }
  // light that stays: green inside every opening of the boundary and in the Council's gate, the lines a proposal comes down, the record's chain
  const fixed = boxes(64, 0); let nf = 0;
  const strip = (x, y, z, sx, sy, sz, c, k) => { fixed.put(nf, x, y, z, sx, sy, sz); fixed.tint(nf, c, k); return nf++; };
  const JG = lin('#2FA873');
  for (const x of LANES) {
    for (const sd of [-1, 1]) for (const z of [-0.125, -0.775]) strip(x + sd * 0.4, (B0 + B1) / 2, z, 0.014, B1 - B0 - 0.1, 0.05, JG, z > -0.5 ? 1.5 : 0.8);
    strip(x, (Z[2] + Z[3] + 1.2) / 2, -0.28, 0.012, Z[2] - Z[3] - 1.2, 0.012, PAPER, 0.07);              // 03 down to the Council's floor
    strip(x, (B0 + 0.05) / 2, -0.28, 0.012, B0 - 0.05, 0.012, GREEN, 0.1);                               // below the boundary, down to the ground
  }
  for (const sd of [-1, 1]) strip(sd * 0.98, Z[3] + 1.24, -GY + 0.02, 0.03, 2.4, 0.03, GREEN, 2.2);
  strip(0, Z[3] + 2.43, -GY + 0.02, 1.96, 0.03, 0.03, GREEN, 2.2);
  const scanI = strip(0, Z[3] + 0.03, -GY - 0.2, 1.9, 0.02, 0.04, HOT, 1.2);
  strip(0, Z[3] + 1.22, -GY - 0.5, 2.0, 2.44, 0.01, GREEN, 0.04);                                         // the veil in the gate
  // 02: the model is lit from within: a warm field behind the points of its face, a line of light along its top and its foot
  const modelI = [strip(0, Z[1] + 1.24, -4.765, 4.1, 1.95, 0.004, LAMP, 0.05)];
  for (const y of [Z[1] + 0.25, Z[1] + 2.23]) modelI.push(strip(0, y, -4.74, 4.14, 0.022, 0.026, LAMP, 1.7));
  // 01: the receivers where the live data is read, eleven lit uprights across the floor
  for (let x = -10; x <= 10; x += 2) strip(x, Z[0] + 1.5, -6.05, 0.02, 2.0, 0.02, PAPER, 0.62);
  // 07: every MCP server's bay holds a green light: its face lit, a seam of light down it to the rails below
  for (const x of LANES) { strip(x, Z[6] + 1.2, -4.86, 1.62, 2.3, 0.004, GREEN, 0.05); strip(x, Z[6] + 1.2, -4.84, 0.014, 2.3, 0.014, HOT, 0.9); }
  fixed.done();

  // what moves: proposals (slips), the marks they leave on each floor they pass, routing's rails, the machines' bars, the bays' and gates' lights
  const NS = 10, SD = 1.45, SPER = NS * SD, slips = boxes(NS, 0), trails = boxes(NS, 0);
  const stepsB = boxes(20, 0), rails = boxes(7, 0), dashes = boxes(10, 0), bars = boxes(15, 0), bays = boxes(5, 0), gates = boxes(5, 0), settle = boxes(5, 0);
  const PAPERHOT = lin('#FFF1D8', 1.25), APPROVED = lin(C.hot, 1.6), REJ = lin(C.reject, 2.8), DASH = lin(C.hot, 3.0), BRASSG = lin('#F2A94A');
  const LOW = [Z[4], Z[5], Z[6], Z[7]];
  const vp = new THREE.Vector3(), WR = { l: 0, r: 0, t: 0, b: 0, on: 0 };
  let navB = 0;
  const clearOf = (x, y, z) => {                                  // 1 in the open picture, 0 behind the words or the page's bar
    vp.set(x, y, z).project(camera); if (vp.z >= 1) return 1;
    const px = (vp.x * 0.5 + 0.5) * CW, py = (-vp.y * 0.5 + 0.5) * CH;
    let k = sstep(navB - 6, navB + 36, py);
    if (WR.on) { const d = Math.max(WR.l - px, px - WR.r, WR.t - py, py - WR.b); k *= sstep(4, 56, d); }
    return k;
  };
  { // routing's rails: one from each landing, two across
    let i = 0; const y = Z[4] + 0.012;
    LANES.forEach((x) => { rails.put(i, x, y, -5.4, 0.03, 0.008, 10.0); rails.tint(i++, BRASSG, 0.3); });
    for (const z of [4, 8]) { rails.put(i, 0, y, -z, 16.5, 0.008, 0.03); rails.tint(i++, BRASSG, 0.3); }
    rails.done();
  }
  // the first screen's two proposals, drawn whole and always there: one stops at the Council, above the boundary; one crosses
  // it and settles. A bead goes along each; the lines do not wait for it
  const way = boxes(9, 0), RJ = lin(C.reject, 1.0), YA = Z[2] + 0.1, YC = Z[3] + 1.25, XR = -3, XG = 3;
  const wayAt = [new THREE.Vector3(XR, YC, 0.3), new THREE.Vector3(XG, 0, 2.2)];
  function drawWay(t, k, px) {                                  // k: how much of it is shown; px: a pixel in metres
    const w = Math.max(0.05, 2.4 * px), c = t % 9, green = lerp(YA, 0, sstep(0.6, 5.4, c)), red = lerp(YA, YC, sstep(0.3, 1.8, c)), pass = Math.exp(-Math.pow((c - 5.6) * 1.6, 2)), stopK = Math.exp(-Math.pow((c - 2.1) * 1.8, 2));
    way.put(0, XR, (YA + YC) / 2, 0.3, w, YA - YC, w); way.tint(0, RJ, 1.5 * k);
    way.put(1, XR, YC, 0.32, 0.72, w * 1.3, w); way.tint(1, RJ, (2.2 + 3 * stopK) * k);          // the bar it stops at
    way.put(2, XG, YA / 2, 0.3, w, YA, w); way.tint(2, GREEN, 1.7 * k);
    way.put(3, XG, 0.05, 1.25, w, 0.03, 1.9); way.tint(3, GREEN, 1.7 * k);
    way.put(4, XG, 0.06, 2.3, 0.72, 0.03, 0.72); way.tint(4, HOT, (1.4 + 2.4 * pass) * k);          // settled
    way.put(5, XR, red, 0.34, w * 2.6, 0.5, w); way.tint(5, lin('#FFB9B0'), c < 2.6 ? 2.2 * k : 0);
    way.put(6, XG, green, 0.34, w * 2.6, 0.7, w); way.tint(6, HOT, c > 0.6 && c < 5.5 ? 2.6 * k : 0);
    { const x = Math.min(fit.slice, 12.1) + 0.9; for (const q of [0, 1]) { way.put(7 + q, 0, q ? B1 : B0, 0.06, x * 2, w * (q ? 1.2 : 0.8), w); way.tint(7 + q, GREEN, (q ? 1.9 : 0.9) * k); } }
    way.done();
  }
  const stepK = new Float32Array(20), laneHit = new Float32Array(5), tagHero = new THREE.Vector3(), tagRej = new THREE.Vector3();
  let heroOn = 0, heroTxt = 0, rejOn = 0;
  const tFall = 1.3, tGo = 3.6, tChk = 4.3, tBack = 6.4, tCross = 7.6, vDown = 3.8, yC = Z[3] + 1.2, yTop = B1 + 0.75;
  function updateWorld(t, sv = 0, far = 0) {
    let scanK = 0; stepK.fill(0); laneHit.fill(99); heroOn = rejOn = 0;                                  // laneHit: how long since each lane's action reached the ground
    for (let i = 0; i < NS; i++) {
      const cyc = Math.floor((t - i * SD) / SPER), k = cyc * NS + i, a = t - i * SD - cyc * SPER;         // a: this proposal's age
      const lane = (((i * 3 + cyc) % 5) + 5) % 5, x0 = LANES[lane], rej = i % 3 === 1, hero = i === 0;
      let x = x0, y = Z[2] + 0.2, z = -0.28, sx = 0.26, sy = 0.34, sz = 0.02, c = PAPERHOT, kk = sstep(0, 0.4, a), tl = 0;
      if (a < tFall) { y = lerp(Z[2] + 0.2, yC, sstep(0, tFall, a)); sx = 0.05; sy = 0.5; }               // down through the slot in 03's floor
      else if (a < tGo) { const e = sstep(tFall, tGo, a); x = lerp(x0, rej ? -0.36 : 0.3, e); z = lerp(-0.28, -GY + 0.9, e); y = yC; }   // to the Council's gate
      else if (rej) {                                                                                     // stopped at the gate: it turns, is laid down beside the door
        const b = a - tGo, dn = sstep(2.4, 3.1, b); x = lerp(-0.36, -1.5 - hash(k * 3.3) * 0.5, dn); z = -GY + 0.9; y = lerp(yC, Z[3] + 0.03, dn); sy = lerp(0.34, 0.02, dn); sz = lerp(0.02, 0.34, dn);
        c = REJ; kk = (0.8 + 0.2 * Math.sin(b * 16) * (1 - sstep(0, 0.9, b))) * (1 - 0.8 * sstep(2.8, 4.0, b)) * (1 - sstep(6.5, 8.5, b));
        if (b < 0.5) scanK = Math.max(scanK, 1 - b / 0.5);
        if (b < 3.4 && rejOn < 1) { rejOn = 1 - sstep(3.0, 3.4, b); tagRej.set(x, y + 0.2, z); }
      } else if (a < tChk) { x = 0.3; z = -GY + 0.9; y = yC; scanK = Math.max(scanK, 1 - Math.abs(a - (tGo + tChk) / 2) / 0.35); if (a > (tGo + tChk) / 2) c = APPROVED; }
      else if (a < tBack) { const e = sstep(tChk, tBack, a); x = lerp(0.3, x0, e); z = lerp(-GY + 0.9, -0.48, e); y = lerp(yC, yTop, e); c = APPROVED; }   // approved: back to its opening
      else {                                                                                              // across the boundary, and down through the four floors that execute
        c = DASH; z = lerp(-0.48, -0.28, sstep(tCross, tCross + 0.6, a)); sx = 0.07; sz = 0.03;
        const fall = a < tCross ? (yTop - B0 + 0.2) * sstep(tBack, tCross, a) : (yTop - B0 + 0.2) + (a - tCross) * vDown;
        y = yTop - fall; sy = 0.62; tl = Math.min(1.6, fall);
        for (let f = 0; f < 4; f++) { const since = (LOW[f] + 1.0 - y) / vDown; if (since >= 0) stepK[f * 5 + lane] = Math.max(stepK[f * 5 + lane], 1 - sstep(0.5, 2.6, since)); }
        if (y < 0.34) { const since = (0.34 - y) / vDown; y = 0.05; sy = 0.02; sx = 0.34; sz = 0.34; z = lerp(-0.28, 1.6, sstep(0, 0.8, since)); tl = 0; kk = 1 - sstep(1.6, 2.8, since); laneHit[lane] = Math.min(laneHit[lane], since); }   // settled: a square on the counterparties' floor
      }
      if (hero) { heroOn = kk > 0.3 ? 1 : 0; heroTxt = a < tChk - 0.35 ? 0 : y < 0.1 ? 2 : 1; tagHero.set(x, y + 0.25, z); }
      kk *= clearOf(x, y, z) * (1 - far);                          // (on the first screen the two that are drawn stand for all)
      slips.put(i, x, y, z, sx, sy, sz); slips.tint(i, c, kk);
      trails.put(i, x, y + sy / 2 + tl / 2, z, 0.016, Math.max(tl, 0.001), 0.016); trails.tint(i, c, tl > 0.01 ? kk * 0.3 : 0);
    }
    slips.done(); trails.done();
    for (const m of prints) if (m.userData.k) { const kk = m.userData.k * clearOf(m.position.x, m.position.y, m.position.z) * (m === bPrint ? sstep(0.3, 0.7, Math.abs(sv - BOUND)) : m === fPrint ? sstep(0.6, 1, sv) * (1 - sstep(8.1, 8.6, sv)) : 1); m.position.y = liftY(m.userData.y, G.uLift.value / HI); m.material.color.setRGB(PAPER.x * kk, PAPER.y * kk, PAPER.z * kk); }
    fixed.tint(scanI, HOT, 1.2 + scanK * 5);
    // at 01's own floor the model below it steps back: the receivers are the lit thing there
    const md = 0.18 + 0.82 * Math.max(1 - sstep(0.4, 0.8, sv), sstep(1.3, 1.8, sv));
    modelI.forEach((j, q) => fixed.tint(j, LAMP, (q ? 1.7 : 0.05) * md)); if (faceP) faceP.material.uniforms.uDim.value = md;
    fixed.col.needsUpdate = true;
    // each floor an action passes answers: a mark on its cut edge, and the floor's own thing
    for (let f = 0; f < 4; f++) for (let l = 0; l < 5; l++) {
      const i = f * 5 + l, k = stepK[i];
      if (f === 3) stepsB.put(i, LANES[l] + 0.56, 0.04, 0.4, 0.16, 0.01, 0.16); else stepsB.put(i, LANES[l] + 0.56, LOW[f] - 0.15, 0.016, 0.16, 0.16, 0.02);
      stepsB.tint(i, k > 0.02 ? HOT : BRASSG, 0.12 + k * 3.2);
    }
    stepsB.done();
    for (let l = 0; l < 5; l++) {
      const kr = stepK[l], ke = stepK[5 + l], km = stepK[10 + l], ka = stepK[15 + l];
      for (let d = 0; d < 2; d++) { const i = l * 2 + d, run = (1 - kr) * 9.6; dashes.put(i, LANES[l], Z[4] + 0.03, -0.6 - run * (d ? 0.55 : 1), 0.05, 0.02, 0.7); dashes.tint(i, HOT, kr > 0.02 && kr < 0.99 ? 2.4 * kr : 0); }   // routing: the action runs its rail
      for (let m = 0; m < 3; m++) { const i = l * 3 + m, w = 1.2 * Math.max(0.02, 1 - ke * (1 - 0.3 * m)); bars.put(i, LANES[l] + 0.6 + w / 2, Z[5] + 0.545, -MROWS[m] + 0.42, w, 0.026, 0.05); bars.tint(i, HOT, 0.14 + ke * 2.6 * (m === 0 ? 1 : 0.4)); }   // execution: its machine's bar
      bays.put(l, LANES[l], Z[6] + 2.36, -4.9, 1.7, 0.035, 0.035); bays.tint(l, HOT, 1.6 + km * 3.0);       // MCP server: its bay
      gates.put(l, LANES[l], Z[7] + 1.0, -2.35, 0.92, 0.03, 0.03); gates.tint(l, ka > 0.02 ? HOT : BRASSG, 0.3 + ka * 3.2);   // authentication: its gate
      const sk = laneHit[l] < 99 ? 1 - sstep(1.6, 2.8, laneHit[l]) : 0; settle.put(l, LANES[l], 0.045, 1.6, 0.5, 0.01, 0.5); settle.tint(l, GREEN, 0.1 + sk * 0.5);
    }
    dashes.done(); bars.done(); bays.done(); gates.done(); settle.done();
  }

  await slice();
  // ---------------------------------------------------------------- develop: bloom, a streak on the hottest lights, the film's curve, grain (world.js)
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
    uFade: { value: 0 }, uEdge: { value: new THREE.Vector2(2, 0) }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0.1, 0.62, 0, 0) }, uTop: { value: 0.08 },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes, uEdge; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uFade; uniform vec4 uScrim; uniform vec3 uInk; uniform float uTop; varying vec2 vUv;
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
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.82, uScrim.w + 1e-4, vUv.y)) * step(1e-3, uScrim.w) * uScrim.z;
        c *= 1.0 - clamp(sc, 0.0, 0.99);                                                // where the words stand, the room is quieter
        c *= 1.0 - 0.97 * smoothstep(1.0 - uTop * 1.6, 1.0 - uTop * 0.98, vUv.y);         // and under the page's own bar
        c *= uExposure * 1.2;
        c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
        c = film(c);
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c, uInk, uFade);                                                        // the room stands back as the page below rises over it
        float ev = 1.0 - uEdge.x; c = mix(c, uInk, uEdge.y * smoothstep(ev + 0.26, ev + 0.004, vUv.y));   // and goes down to the next section's own ink where it meets it: no seam
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l))) * (1.0 - uFade * 0.6);
        gl_FragColor = vec4(c, 1.0);
      }`);

  let W = 2, H = 2, CW = 1, CH = 1, quality = 1, sceneRT = null, reflRT = null, bd = [], bu = [], sk = [];
  const NB = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false);
    [sceneRT, reflRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
    sceneRT = rt(W, H, true); reflRT = rt(W / 2, H / 2, true); bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
    devU.uRes.value.set(W, H); camera.aspect = W / H; ask();
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
  }

  await slice();
  // ---------------------------------------------------------------- the camera's line
  const dwell = (sv) => { const i = Math.floor(sv), f = sv - i, x = clamp((f - 0.04) / 0.92); return i + x * x * x * (x * (x * 6 - 15) + 10); };
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3(); let cfov = 28;
  function camAt(sw, portrait) {                               // every station is a rest: each stretch leaves and arrives level
    const i = Math.min(Math.floor(sw), KEYS.length - 2), a = (portrait && KEYS_P[i]) || KEYS[i], b = (portrait && KEYS_P[i + 1]) || KEYS[i + 1], t = clamp(sw - i);
    if (i) { cp.lerpVectors(a.p, b.p, t); ct.lerpVectors(a.t, b.t, t); cfov = lerp(a.f, b.f, t); return; }
    // from the long lens to the first floor: the distance and the size of the view fall by equal shares, so the approach is even
    const half = (f) => Math.tan(f * Math.PI / 360), geo = (x, y) => Math.exp(lerp(Math.log(x), Math.log(y), t)), db = b.p.distanceTo(b.t), sa = FR * half(fit.f), sb = db * half(b.f), v = geo(sa, sb), d = geo(FR, db);
    ct.lerpVectors(a.t, b.t, (sa - v) / (sa - sb)); tmp.copy(b.p).sub(b.t).normalize().lerp(FD, 1 - t).normalize(); cp.copy(ct).addScaledVector(tmp, d); cfov = Math.atan(v / d) * 360 / Math.PI;
  }

  await slice();
  // ---------------------------------------------------------------- the page around the picture
  const first = host.querySelector('.ra-first'), open = host.querySelector('.ra-open'), motionBtn = host.querySelector('.ra-motion');
  const foot = host.querySelector('.ra-foot');
  const tags = Array.from(host.querySelectorAll('.ra-tag')), marks = Array.from(host.querySelectorAll('.ra-mark')), box = host.querySelector('.ra-labs'), fitEl = host.querySelector('.ra-fit');
  // the first screen's names: each layer's beside its own floor (the explorer's words), the two halves over theirs, the boundary at its band. A press takes the camera there
  const span = (cls, text, to) => { const e = document.createElement('span'); e.className = 'ra-lab ' + cls; e.textContent = text; if (to != null) e.addEventListener('click', () => go(to, true)); return e; };
  const names1 = btns.map((b, i) => { const e = span('ra-lab--n', txt(b.querySelector('.nm')), stationOf(i)), n = document.createElement('i'); n.textContent = txt(b.querySelector('.n')); e.prepend(n); return e; });
  const heads = [span('ra-lab--h', 'Estimate'), span('ra-lab--h ra-lab--ok', 'Deterministic')], rules = [span('ra-rule', ''), span('ra-rule ra-rule--ok', '')], bLab = span('ra-lab--bd', 'The boundary', BOUND);
  const labs = [...names1, ...heads, ...rules, bLab];
  let time = 6.0, last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, warm = 0, crawl = 0, firstY = 0, moved = 0, lastV = -1;
  // the first screen: the building stands in the page's own box (.ra-fit), whole, whatever the window
  const fit = { f: 18, cx: 0.7, cy: 0.5, k: 20, slice: 99, t: 0, b: 1e4 }, FT = KEYS[0].t, FD = KEYS[0].p.clone().sub(FT), FR = FD.length(), fx = new THREE.Vector3(), fy = new THREE.Vector3();
  FD.normalize(); fx.set(FD.z, 0, -FD.x).normalize(); fy.crossVectors(FD, fx);
  const measure = () => {
    if (!fitEl) return; const r = fitEl.getBoundingClientRect(), st = stage.getBoundingClientRect(); if (r.width < 40 || r.height < 40) return;
    const y0 = first ? firstY : 0, narrow = mqNarrow.matches, slim = narrow && r.width < 300, hw = slim ? 4.7 : 12.1; let x0 = 1e9, x1 = -1e9, v0 = 1e9, v1 = -1e9; fit.slice = slim ? hw : 99;
    for (const x of [-hw, hw]) for (const q of [[0, 2.4], [0, 0], [liftY(TOP, 1), 0], [liftY(TOP, 1), -D]]) { tmp.set(x, q[0], q[1]).sub(FT); const a = tmp.dot(fx), b = tmp.dot(fy); if (narrow || q[1] === 0) { x0 = Math.min(x0, a); x1 = Math.max(x1, a); } v0 = Math.min(v0, b); v1 = Math.max(v1, b); }
    const h1 = first && first.querySelector('h1'), say = first && first.querySelector('.lede'); if (h1 && say) { fit.t = h1.getBoundingClientRect().bottom - st.top - y0 + 3; fit.b = say.getBoundingClientRect().top - st.top - y0 - 3; }   // what the names may use of a phone's height
    const k = Math.min(r.width / (x1 - x0), r.height / (v1 - v0)); fit.k = k; fit.f = 2 * Math.atan(CH / (2 * FR * k)) * 180 / Math.PI;
    fit.cx = (narrow ? r.left - st.left + (x1 - x0) * k / 2 : (r.left + r.right) / 2 - st.left) / CW - (x0 + x1) / 2 * k / CW; fit.cy = ((r.top + r.bottom) / 2 - st.top - y0) / CH + (v0 + v1) / 2 * k / CH;
  };
  const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = reduced || y == null ? 'none' : `translate3d(0,${y.toFixed(1)}px,0)`; };

  const wRange = document.createRange(), list = open && open.querySelector('.arch-list'); let idxTop = 0;      // idxTop: on a phone, where the index begins; the picture has what is above it
  function measureWords(sv) {
    const st = stage.getBoundingClientRect(), nav = document.querySelector('.nav');
    navB = nav ? nav.getBoundingClientRect().bottom - st.top : 0;
    const els = sv < 0.5 ? (first ? [first.querySelector('h1'), first.querySelector('.lede'), first.querySelector('.hero-act a')] : []) : [open && open.querySelector('.ch-title'), open && open.querySelector('.arch-list'), open && open.querySelector('.arch-layer[aria-expanded="true"] .nm'), open && open.querySelector('.arch-bound.ra-at .ab-line'), open && open.querySelector('.arch-panel:not([hidden]) > p')];
    idxTop = list ? list.getBoundingClientRect().top - st.top : CH * 0.6;
    WR.l = WR.t = 1e9; WR.r = WR.b = -1e9; WR.on = 0;
    for (const el of els) { if (!el) continue; wRange.selectNodeContents(el); const r = el.matches('h1, h2, p, .nm') ? wRange.getBoundingClientRect() : el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue; WR.on = 1; WR.l = Math.min(WR.l, r.left - st.left); WR.r = Math.max(WR.r, r.right - st.left); WR.t = Math.min(WR.t, r.top - st.top); WR.b = Math.max(WR.b, r.bottom - st.top); }
  }
  let domN = 0;
  function updateDom(sv) {
    const portrait = mqNarrow.matches;
    if ((domN++ & 7) === 0) measureWords(sv);
    const nx = host.nextElementSibling;
    if (nx) {
      const e = (nx.getBoundingClientRect().top - stage.getBoundingClientRect().top) / CH; devU.uEdge.value.set(e, e < 1.35 ? 1 : 0);
      if (foot) { const up = Math.min(0, (e - 1) * CH); foot.style.transform = up < -0.5 ? `translate3d(0,${up.toFixed(1)}px,0)` : ''; }
    }
    // words leave before the camera travels and come when it has nearly arrived; from floor to floor the index stands still and only its open row changes
    const ho = 1 - sstep(0.05, 0.24, sv), oo = sstep(0.76, 0.95, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.25, sv));
    if (first) { show(first, ho, -sv * 90); firstY = reduced ? 0 : -sv * 90; first.classList.toggle('is-gone', ho < 0.05); }
    if (open) { open.style.opacity = oo.toFixed(3); open.classList.toggle('is-gone', oo < 0.5); }
    host.classList.toggle('in-story', sv > 0.5); host.classList.toggle('at-top', sv < 0.2); host.classList.toggle('is-out', sv > SMAX - 0.55);
    const k1 = sstep(0.4, 0.8, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.25, sv));
    if (portrait) devU.uScrim.value.set(-1, -0.9, k1, clamp((1 - (idxTop - 8) / CH) / 0.82, 0.3, 0.9));      // night from the index down
    else devU.uScrim.value.set(0.35, 0.58, k1, 0);
    devU.uFade.value = 0.45 * sstep(SMAX - 0.6, SMAX, sv);
  }
  // the first screen's names and marks, set on the section; the words that ride on the two proposals further down
  const HEROTXT = ['Proposal', 'Approved', 'Settled'];
  const at2 = (x, y, z) => { tmp.set(x, liftY(y, G.uLift.value / HI), z).project(camera); return [(tmp.x * 0.5 + 0.5) * CW, (-tmp.y * 0.5 + 0.5) * CH]; };
  const set = (el, x, y, o) => { el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`; el.style.opacity = o; };
  let lastHero = -1;
  // The column of names. Each keeps the height of its own floor while there is room; where a short, narrow window brings
  // the floors closer together than the words are high, each moves just as far as it must to stand clear of the next, and
  // the whole column stays between the claim above it and the sentence below it (least squares, by merging neighbours)
  function column(top, h, gap, lo, hi) {
    const off = [], run = []; let y = 0;
    h.forEach((v, i) => { off.push(y); y += v + (gap[i] || 0); run.push({ m: top[i] - off[i], n: 1 }); while (run.length > 1 && run[run.length - 2].m > run[run.length - 1].m) { const b = run.pop(), a = run[run.length - 1]; a.m = (a.m * a.n + b.m * b.n) / (a.n + b.n); a.n += b.n; } });
    const most = Math.max(lo, hi - y), out = []; run.forEach((r) => { for (let k = 0; k < r.n; k++) out.push(clamp(r.m, lo, most) + off[out.length]); }); return out;
  }
  const inColumn = [heads[0], ...names1.slice(0, 4), bLab, heads[1], ...names1.slice(4)], GAPS = [0, 1, 1, 1, 4, 3, 0, 1, 1, 1];
  // sizes as set now: on a narrow window the words step down where the column or the mark at the Council would not fit
  function sizeLabs(narrow, x) {
    const read = () => { labs.concat(marks).forEach((e) => { e._w = e.offsetWidth; e._h = e.offsetHeight; }); }, need = () => inColumn.reduce((a, e, i) => a + e._h + (GAPS[i] || 0), marks[1] ? marks[1]._h + 4 : 0);
    box.classList.remove('is-low', 'is-slim'); read(); if (!narrow) return;
    box.classList.toggle('is-low', need() > fit.b - fit.t);
    const m = wayAt[0]; box.classList.toggle('is-slim', !!marks[0] && at2(m.x, m.y, m.z)[0] + 9 + marks[0]._w > x - 4); read();
  }
  function placeTags(sv) {
    const narrow = mqNarrow.matches, ko = 1 - sstep(0.05, 0.24, sv), o1 = ko > 0.02 ? ko.toFixed(2) : '0';
    box.classList.toggle('is-first', ko > 0.5);
    if (ko > 0.02) {
      const ex = Math.min(12.2, fit.slice), P = Z.map((z) => at2(ex, z + CLEAR / 2, 0)), x = Math.max(...P.map((p) => p[0])) + (narrow ? 14 : 26), h = P[1][1] - P[0][1], up = Math.min(h * 0.56, narrow ? 24 : 38), hx = x + (narrow ? 8 : 14);
      if (!names1[0]._h) sizeLabs(narrow, x);
      const b = at2(ex, (B0 + B1) / 2, 0), headY = (i) => P[i * 4][1] - up - heads[i]._h / 2, own = (e) => { const i = names1.indexOf(e); return i >= 0 ? P[i][1] - e._h / 2 : e === bLab ? Math.min(b[1] - e._h / 2, headY(1) - e._h - 3) : headY(heads.indexOf(e)); };
      const settledAt = marks[1] ? at2(wayAt[1].x, wayAt[1].y, wayAt[1].z) : null, under = !!settledAt && settledAt[0] + 14 + marks[1]._w > x;   // the settled proposal's mark reaches under the column: it is part of it
      const ys = column(inColumn.map(own), inColumn.map((e) => e._h), GAPS, narrow ? fit.t : -1e4, narrow ? fit.b - (under ? marks[1]._h + 4 : 0) : 1e5), yOf = (e) => ys[inColumn.indexOf(e)];
      if (inColumn.some((e, i) => Math.abs(ys[i] - own(e)) > 1)) for (const g of [1, 7]) for (const k of [1, 2]) ys[g + k] = lerp(ys[g], ys[g + 3], k / 3);   // where names had to move, each four stay evenly spaced
      inColumn.forEach((e, i) => set(e, e === bLab ? x : hx, ys[i], o1));
      rules.forEach((e, i) => { const a = yOf(heads[i]), z = yOf(names1[i * 4 + 3]) + names1[0]._h; e.style.height = (z - a).toFixed(0) + 'px'; set(e, x, a, o1); });
      marks.forEach((e, i) => {
        const w = wayAt[i], m = at2(w.x, w.y, w.z), y = m[1] - e._h / 2 + (i ? 4 : 0);
        if (i) set(e, m[0] + 14, under ? Math.max(y, yOf(names1[7]) + names1[7]._h + 2) : y, o1);
        else set(e, narrow ? Math.min(m[0] + (box.classList.contains('is-slim') ? 5 : 9), x - 4 - e._w) : m[0] - 12 - e._w, y, o1);
      });
    } else labs.concat(marks).forEach((e) => { if (e.style.opacity !== '0') e.style.opacity = '0'; });
    const kt = sstep(0.8, 0.95, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.4, sv));
    const on = [heroOn * kt, rejOn * kt], at = [tagHero, tagRej];
    if (heroOn && heroTxt !== lastHero && tags[0]) { lastHero = heroTxt; tags[0].lastElementChild.textContent = HEROTXT[heroTxt]; tags[0].classList.toggle('is-ok', heroTxt > 0); tags[0]._w = 0; }
    tags.forEach((el, i) => {
      let o = on[i];
      if (o > 0.02) {
        tmp.copy(at[i]).project(camera);
        if (tmp.z >= 1 || Math.abs(tmp.x) > 0.96 || Math.abs(tmp.y) > 0.86) o = 0;
        else {
          if (!el._w) el._w = el.offsetWidth;
          const px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, minL = narrow ? 8 : CW * 0.42;
          const x = px + 16 + el._w < CW - 12 ? px + 16 : px - 16 - el._w;
          // never left of the words' column, never under the page's bar
          if (x < minL || (narrow && py > idxTop - 24) || py - 15 < navB + 6 || !Number.isFinite(x + py)) o = 0;
          else el.style.transform = `translate3d(${x.toFixed(1)}px,${(py - 15).toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    });
  }

  function render(t, sv) {
    const portrait = mqNarrow.matches, sw = dwell(clamp(sv, 0, SMAX - 1e-4));
    camAt(sw, portrait);
    const idle = reduced ? 0 : 1, wide = 1 - sstep(0, 1, sw), far = 1 - sstep(0.15, 0.85, sw), tall = CW < CH * 0.8, ex = sstep(SMAX - 0.7, SMAX, sv);
    cp.x += (Math.sin(t * 0.21) * (0.14 + 1.6 * far) * idle + ptrSX * (0.5 + 4.0 * far)); cp.y += (Math.sin(t * 0.17 + 1.3) * (0.03 + 0.5 * far) * idle + ptrSY * (0.12 + 1.6 * far)); ct.x += Math.sin(t * 0.13 + 2.0) * 0.08 * idle * (1 - far);
    cp.y = Math.max(cp.y, 0.5);
    camera.fov = cfov * lerp(tall ? 1.5 : lerp(1.22, 1, clamp((CW / CH - 1.25) / 0.35)), 1, wide);
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    // where the lens looks is where the picture's weight sits: in the page's box, then right of the words; on a phone above them
    let cx = lerp(portrait ? 0.5 : 0.7, fit.cx, wide), cy = lerp(portrait ? clamp(0.45 * (navB + idxTop) / CH, 0.2, 0.3) : 0.5, fit.cy, wide);
    cx = lerp(cx, portrait ? 0.5 : 0.56, ex); cy = lerp(cy, portrait ? 0.3 : 0.36, ex);
    G.uLift.value = HI * far; G.uSlice.value = far > 0 && fit.slice < 50 ? lerp(13, fit.slice, far) : 99; G.uSplit.value = 1; G.uFar.value = far;
    camera.setViewOffset(W, H, (0.5 - cx) * W, (0.5 - cy) * H, W, H);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uView.value.set(W, H);
    G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    G.uFocus.value = camera.position.distanceTo(ct); G.uAp.value = lerp(0.008, 0.03, far);
    G.uFogNF.value.set(lerp(18, 150, far), lerp(120, 520, far));
    agentsPts.material.uniforms.uK.value = lerp(1, 1.7, Math.max(far, ex)); propsPts.material.uniforms.uK.value = lerp(1, 0.5, far);
    updateWorld(t, sv, far); drawWay(t, 1 - sstep(0.1, 0.5, sv), 1 / fit.k);
    // the floor the camera stands on is wet: what stands on it is drawn once more, turned over (far away, the ground is that floor)
    let P = 0; if (far < 0.5) for (const z of Z) if (camera.position.y > z + 0.4) { P = z; break; }
    const sf = sv - Math.floor(sv), reflK = sv > 0 && sv < SMAX - 1 ? 1 - sstep(0.26, 0.42, sf) * (1 - sstep(0.5, 0.68, sf)) : 1;
    G.uRef.value.set(1, P, P < 0.01 ? TOP + 1 : P + CLEAR + 0.05); roomU.tRefl.value = groundU.tRefl.value = black;
    for (const m of prints) m.visible = false; way.show(false); slips.show(false); trails.show(false);
    renderer.setRenderTarget(reflRT); renderer.clear(); renderer.render(scene, camera);
    for (const m of prints) m.visible = true; way.show(true); slips.show(true); trails.show(true);
    G.uRef.value.x = 0; roomU.tRefl.value = groundU.tRefl.value = reflRT.texture; roomU.uReflK.value = groundU.uReflK.value = reflK * (1 - (portrait ? 0.8 : 0.55) * wide);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018; devU.uBloom.value = lerp(0.62, 0.74, far);
    pass(developMat, null);
    placeTags(sv);
  }

  // ---------------------------------------------------------------- the explorer is the index of the descent
  // arch.js keeps its own state (one layer open, or none). The floor the camera stands at is the layer it holds open;
  // a layer the reader opens takes the camera to its floor. Both go through the explorer's own buttons.
  const topOf = (st) => { const r = host.getBoundingClientRect(); return scrollY + r.top + (r.height - CH) * st / SMAX; };
  function scrollS() { const r = host.getBoundingClientRect(), sp = r.height - CH; return sp > 0 ? clamp(-r.top / sp) * SMAX : 0; }
  const openNow = () => btns.findIndex((b) => b.getAttribute('aria-expanded') === 'true');
  let held = openNow(), lastSt = -1, travel = -1, travelT = 0;     // held: the open layer as the room last set or saw it
  const mark = (st) => { if (boundRow) { boundRow.classList.toggle('ra-at', st === BOUND); boundBtn.setAttribute('aria-current', String(st === BOUND)); } host.dataset.at = String(st); };
  function sync(sv) {
    const st = Math.round(sv);
    if (travel >= 0) { if (st === travel || performance.now() > travelT) travel = -1; else return; }
    if (st === lastSt) return;
    lastSt = st; mark(st);
    const want = layerAt(st), now = openNow();
    if (want !== now) { held = want; (want >= 0 ? btns[want] : btns[now]).click(); }
  }
  const go = (st, smooth, keep) => { travel = st; travelT = performance.now() + 2600; if (keep) { lastSt = st; mark(st); } scrollTo({ top: topOf(st), behavior: smooth && !reduced ? 'smooth' : 'auto' }); };
  const explorer = new MutationObserver(() => {
    const i = openNow(); if (i === held) return;               // the room's own doing
    held = i;
    if (i >= 0 && Math.round(scrollS()) !== stationOf(i)) go(stationOf(i), true, true);     // the reader chose a layer: the camera goes to its floor (closed it: the index stays, with nothing open)
  });

  function begin() { if (started) return; started = true; host.classList.add('is-on'); }
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  let parked = false, dead = false, raf = 0;
  rouse = () => { if (parked && !dead) { parked = false; requestAnimationFrame(loop); } };
  const nap = () => { cancelAnimationFrame(raf); parked = true; last = 0; };   // paused or calm, at rest: no frame is asked for until ask()
  function loop(now) {
    if (dead) return;
    if (!visible || (!onScreen && started)) { parked = true; last = 0; return; }   // the first frame is drawn off screen too
    raf = requestAnimationFrame(loop);
    if (api.frozen) { last = 0; return; }
    const raw = last ? now - last : 16, dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    const v = scrollS(); if (Math.abs(v - lastV) > 1e-4) { lastV = v; moved = now; }
    sTarget = api.hold != null ? api.hold : journey(v, paused || reduced || now - moved > 220);
    sync(sTarget);
    if (!paused && !reduced) { ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3)); }   // paused or calm: the picture answers the reader's scroll and nothing else
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = Math.min(Math.round(sTarget), SMAX - 1); s = sTarget; updateDom(sTarget);
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { render(time, shown); dirty = false; begin(); }
      if (!dirty && !swapping) nap();
      return;
    }
    const before = s; s += (sTarget - s) * (1 - Math.exp(-dt * 6.5)); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    const moving = Math.abs(s - before) > 1e-5 || now - moved < 260 || (!paused && Math.abs(ptrSX - ptrX * ptrOn) > 0.002);
    if (paused && !moving && !dirty) return nap();
    if (!paused) time += dt;
    updateDom(s); render(time, s); dirty = false; begin();
    // hold the frame rate: give up resolution before smoothness
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
    // a renderer that draws this room at a few frames a second (it was not named as software) shows the still instead
    if (warm < 14) { warm++; if (warm > 4 && raw > 150) crawl++; if (warm === 14 && crawl >= 7 && !window.__raForce) off(); }
  }

  await slice();
  // ---------------------------------------------------------------- wiring
  const api = Object.assign(api0, {
    hold: null, frozen: false,
    stat() { return { frames, s, time, quality, size: [W, H], open: openNow(), paused, reduced }; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; ask(); },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; sync(s); updateDom(s); render(time, s); return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; s = journey(scrollS(), true); time = t; sync(s); updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
  });
  // let go while the room was being built, or no longer pinned (the guard looks once more): final. The explorer is not
  // touched before this line: the room has it whole, with the way back (stop, wake), or not at all
  if (!guard.hold('.ra-first, .ra-open, .ra-foot', (share) => (share * SMAX < 0.5 ? first : open))) { renderer.dispose(); return; }
  const { on, onP, watch } = guard;                               // listeners and observers that end with the room
  // The room can be let go while three.js waits for its programs. Losing the context ends that wait; only then may
  // the renderer forget the programs three.js asks about.
  let programs; const end = () => renderer.dispose();
  stop = () => { dead = true; boundBtn.remove(); labs.forEach((e) => e.remove()); renderer.forceContextLoss(); Promise.resolve(programs).then(end, end); delete window.__ra; };
  window.__ra = api;
  watch(explorer, host.querySelector('.arch-list') || host, { attributes: true, attributeFilter: ['aria-expanded'], subtree: true });
  held = openNow();
  // the boundary's own control, between layer 04 and layer 05 in the index and in the Tab order: a button, so the
  // keyboard takes the camera there as the pointer does (sceneAt: where site.js's in-page links land in the room)
  btns.forEach((b) => { const p = b.closest('.arch-h').nextElementSibling; if (p) p.dataset.name = txt(b.querySelector('.nm')); });      // on a phone the open layer's name is set large over its sentence, too
  if (boundRow) { const l = boundRow.querySelector('.ab-line'); if (l) l.dataset.name = 'The boundary'; boundRow.dataset.sceneAt = (BOUND / SMAX).toFixed(4); boundBtn.type = 'button'; boundBtn.className = 'ra-bound'; boundBtn.setAttribute('aria-label', 'The boundary'); boundRow.prepend(boundBtn); boundBtn.addEventListener('click', () => go(BOUND, true)); }
  // the explorer's own drawing is not shown while the room is: it rests, and wakes if the room lets go
  { const am = host.querySelector('.arch-motion'), inst = host.querySelector('.arch'); if (am && inst && !inst.classList.contains('is-paused')) { am.click(); wake = () => { if (inst.classList.contains('is-paused')) am.click(); }; } }
  box.append(...labs); host.classList.add('is-live');
  resize(); measure();
  const sizes = () => { labs.concat(tags, marks).forEach((el) => { el._w = el._h = 0; }); ask(); };
  if (document.fonts) document.fonts.ready.then(sizes);
  watch(new ResizeObserver(() => { resize(); measure(); sizes(); }), stage);
  watch(new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; ask(); }, { rootMargin: '80px' }), host);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, on);
  addEventListener('scroll', () => { ask(); }, onP);
  guard.pointer((x, y, k) => { ptrX = x; ptrY = y; ptrOn = k; });
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; ask(); if (reduced) { time = 8.6; shown = Math.min(Math.round(scrollS()), SMAX - 1); } };
  mqReduce.addEventListener('change', setReduced, on); setReduced();
  mqNarrow.addEventListener('change', sizes, on);
  guard.motion(motionBtn, 'Resume motion', (p) => { paused = p; rouse(); });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); }, on);
  // keyboard focus finds the part of the room it lands in: the first screen's words, the index, the room again from below
  host.addEventListener('focusin', (e) => {
    if (!e.target.matches(':focus-visible')) return;
    const sv = scrollS();
    if (first && first.contains(e.target)) { if (sv > 0.2) go(0, false); }
    else if (open && open.contains(e.target)) { if (sv < 0.6) go(1, false); else if (sv > SMAX - 0.55) go(SMAX - 1, false); }
    else if (sv > SMAX - 0.55) go(SMAX - 1, false);
  }, on);
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await built; if (dead) return;   // no first frame without the building
  await Promise.race([Promise.all([lit, fontsReady]), new Promise((r) => setTimeout(r, 4000))]);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await (programs = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));
  } catch (e) { /* the first frame compiles what is missing */ }
  // the pictures the first frame needs go to the GPU one at a time, each in a task of its own, before that frame is asked for
  const rest = () => new Promise((r) => setTimeout(r, 0));
  const texs = new Set();
  scene.traverse((o) => { const u = o.material && o.material.uniforms; if (u) for (const k in u) { const v = u[k].value; if (v && v.isTexture && !v.isRenderTargetTexture && v.image && (v.image.width || v.image.videoWidth)) texs.add(v); } });
  for (const t of texs) { try { renderer.initTexture(t); } catch (e) { /* the first frame uploads it */ } await rest(); }
  requestAnimationFrame(loop);
}
