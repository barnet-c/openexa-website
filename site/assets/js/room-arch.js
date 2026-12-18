/* OpenEXA Security Architecture: the building in section, live. The same building as the Home's night room (world.js),
   cut open on its front: four floors that decide (01 signal intelligence, 02 the model layer, 03 domain-specific
   agents, 04 the Execution Council), the stone boundary with its five brass-cased openings, four floors that execute
   (05 routing, 06 execution, 07 MCP server, 08 authentication), the record's shaft running past them all. The reader's
   scroll is the camera: the whole section first, then down it floor by floor. The eight-layer explorer (arch.js) is
   the index of that descent: the floor the camera stands at is the layer it holds open, and choosing a layer takes
   the camera to its floor. Loaded after first paint by room-arch-load.js as a module; three r181 is vendored. The
   building is modelled and its light baked in Blender (tools/blender/room_arch.py -> assets/room-arch/). No frame is
   drawn while the stage is off screen or the tab is hidden. Reduced motion: no camera travel and no clock, one still
   per station, crossfaded. What the picture shows is the page's own schematic (the hero plate it replaces): a rejected
   proposal stops at the Council, above the boundary; an approved one crosses it and settles with a counterparty. */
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
const D = 13, CLEAR = 3.3, LANES = [-6, -3, 0, 3, 6], B0 = 14.4, B1 = 16, TOP = 30.5, SX0 = 12.3, SX1 = 14.6;
const Z = [26.8, 23.2, 19.6, 16.0, 10.8, 7.2, 3.6, 0];        // the floors of layers 01..08
const GY = D - 1.3;                                           // the Council's wall stands this far in
const SMAX = 11;                                              // stations: 0 the first screen, 1 the whole section, 2-5 layers 01-04, 6 the boundary, 7-10 layers 05-08, 11 the hand-over
const stationOf = (i) => (i < 4 ? i + 2 : i + 3);
const layerAt = (st) => (st >= 2 && st <= 5 ? st - 2 : st >= 7 ? Math.min(st, 10) - 3 : -1);   // 08 stays open through the hand-over: the words fade on it, not on the index

// the camera's line: [position, target, field of view], one per station
const KEYS = [
  [[-13.0, 10.5, 131.0], [1.3, 13.3, 0.0], 18.8],               // the first screen: a long lens on the whole section, the wet ground under it
  [[-27.0, 20.0, 60.0], [2.6, 14.6, -5.0], 32],               // nearer, from its left: the cut and the depth behind it (a margin at its right for the plate's labels)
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
const KEYS_P = { 6: { p: new THREE.Vector3(-2.4, 15.5, 7.6), t: new THREE.Vector3(0.7, 15.2, 0.0), f: 31 } };

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
// the wet floor: the room is drawn once more, turned over in the floor's plane (uRef: on, the plane, the room's top)
const REFV = /* glsl */`uniform vec3 uRef; varying float vY0; vec3 refl(vec3 w){ vY0 = w.y; w.y = mix(w.y, 2.0 * uRef.y - w.y, uRef.x); return w; }`;
const REFF = /* glsl */`uniform vec3 uRef; varying float vY0; void cut(){ if (uRef.x > 0.5 && (vY0 < uRef.y + 0.04 || vY0 > uRef.z)) discard; }`;

const api0 = {};
let wake = null;
const off = () => {
  if (!host || host.classList.contains('is-off')) return;
  // the stage lets go of its pinned height: a reader inside the room, or below it, keeps their place
  const r = host.getBoundingClientRect(), span = r.height - innerHeight, at = span > 0 ? -r.top / span : 0, inside = r.top < -8 && r.bottom > 8, below = r.bottom <= 8;
  host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); root.classList.remove('ra-over');
  host.querySelectorAll('.ra-first, .ra-open').forEach((el) => { el.style.opacity = ''; el.style.transform = ''; el.classList.remove('is-gone'); });
  host.querySelectorAll('.ra-foot').forEach((el) => { el.style.transform = ''; });
  host.querySelectorAll('.ra-replay').forEach((el) => { el.hidden = true; });
  if (wake) { wake(); wake = null; }
  if (inside) { const el = (at > 0.05 && host.querySelector('.ra-open')) || host; scrollTo({ top: Math.max(0, scrollY + el.getBoundingClientRect().top - (el === host ? 0 : 72)), behavior: 'instant' }); }
  else if (below) scrollBy({ top: host.getBoundingClientRect().height - r.height, behavior: 'instant' });
};
if (host) setTimeout(() => { boot().catch(off); }, 0);

async function boot() {
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.ra-stage'), canvas = host.querySelector('.ra-cv');
  const btns = Array.from(host.querySelectorAll('.arch-layer')), boundRow = host.querySelector('.arch-bound');
  if (!stage || !canvas || btns.length !== 8) return off();        // the explorer is the room's index: without it the page stays as it reads
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  renderer.debug.checkShaderErrors = !!window.__raDebug;
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
  const mqTall = matchMedia('(min-height: 500px)');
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
    uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.02 }, uView: { value: new THREE.Vector2(1, 1) }, uRef: { value: new THREE.Vector3(0, 0, TOP + 1) },
  };
  const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), PAPER = lin(C.paper), LAMP = lin(C.lamp);
  const u = (o) => Object.assign({}, G, o);
  const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1); black.needsUpdate = true;
  let dirty = true;

  // ---------------------------------------------------------------- the building (Blender: geometry + baked light)
  const roomU = u({ tLM: { value: black }, uHas: { value: 0 }, uGain: { value: 2.6 }, uG: { value: GREEN }, tRefl: { value: black }, uReflK: { value: 1 } });
  const roomMat = new THREE.ShaderMaterial({
    uniforms: roomU, side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; varying vec3 vP, vN; varying vec2 vUv; varying float vMat; ${REFV}
      void main(){ vUv = uv; vMat = aMat; vN = normal; vP = position; gl_Position = projectionMatrix * viewMatrix * vec4(refl(position), 1.0); }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM, tRefl; uniform float uHas, uGain, uReflK, uTime; uniform vec3 uCam, uG; uniform vec2 uView; varying vec3 vP, vN; varying vec2 vUv; varying float vMat; ${FOG} ${HASH} ${REFF}
      void main(){
        cut();
        if (uRef.x > 0.5 && vMat > 4.5 && vMat < 5.5) discard;                                              // a floor is not seen in a floor
        vec3 Na = abs(normalize(vN)); vec3 pw = vec3(vP.x, mix(vP.y, 2.0 * uRef.y - vP.y, uRef.x), vP.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * uGain : vec3(0.05, 0.035, 0.015) * (0.4 + 0.6 * Na.z);
        float gk = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                  // lit by an opening's green
        float inB = step(${(B0 - 0.11).toFixed(2)}, vP.y) * step(vP.y, ${(B1 + 0.11).toFixed(2)}) * step(-1.1, vP.z);        // the boundary's band, at the cut
        float ln = exp(-abs(vP.z + 0.125) / 0.06) + 0.6 * exp(-abs(vP.z + 0.775) / 0.08);                   // inside a casing the green is two lines: at its mouth, deep in
        vec3 grn = mix(uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.6, 1.5), uG * (0.035 + 0.75 * ln), inB);
        lm = mix(lm, grn, gk);                                                                              // green, never white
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
    const m = new THREE.Mesh(geo, roomMat); m.frustumCulled = false; scene.add(m); dirty = true;
  });
  const lit = new Promise((res) => {
    new THREE.TextureLoader().load(asset(phone ? 'arch-lm-1k.webp' : 'arch-lm.webp'), (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; roomU.tLM.value = t; roomU.uHas.value = 1; dirty = true; res(); }, undefined, res);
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
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all([document.fonts.load('500 64px "IBM Plex Mono"'), document.fonts.load('400 64px "IBM Plex Mono"')]).catch(() => {}) : Promise.resolve();
  const textTex = (text, { px = 80, weight = 500, ls = 0.16 } = {}) => {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'); const font = `${weight} ${px}px "IBM Plex Mono", ui-monospace, monospace`;
    c.font = font; const adv = c.measureText('M').width * (1 + ls); const w = Math.ceil(adv * text.length + px * 0.4), h = Math.ceil(px * 1.5);
    cv.width = w; cv.height = h; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], px * 0.2 + i * adv, h * 0.52);
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; return { t, ar: w / h };
  };
  const prints = []; let bPrint = null, fPrint = null;
  const print = (text, { h = 0.3, at, flat = false, ink = false, k = 0.5, align = 0, opt } = {}) => {
    const { t, ar } = textTex(text, opt); const w = h * ar;
    const mat = ink ? new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })
      : new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(PAPER.x * k, PAPER.y * k, PAPER.z * k), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    if (flat) m.rotation.x = -Math.PI / 2;
    m.position.set(at[0] + align * w / 2, at[1], at[2]); m.renderOrder = 2; scene.add(m); prints.push(m); if (!ink) m.userData.k = k; return m;
  };
  const txt = (el) => (el ? el.textContent : '').replace(/[:\s]+$/, '').trim();
  const names = btns.map((b) => (txt(b.querySelector('.n')) + '  ' + txt(b.querySelector('.nm'))).toUpperCase());
  const boundName = (txt(boundRow && boundRow.querySelector('.sr-only, .chip')) || 'The boundary').toUpperCase();
  const floorName = txt(host.querySelector('.ra-lab--fl b')).toUpperCase();
  fontsReady.then(() => {
    const edge = { h: 0.2, k: 0.34, align: 1, opt: { px: 64, weight: 400, ls: 0.16 } };
    names.forEach((t, i) => print(t, Object.assign({ at: i === 7 ? [-11.7, 0.02, 0.5] : [-11.7, Z[i] - (i === 3 ? 0.42 : 0.165), 0.012], flat: i === 7 }, edge)));   // on each floor's cut edge (08 stands on the ground: on the ground before it)
    btns.forEach((b, i) => print(txt(b.querySelector('.n')), { h: 1.0, k: 0.4, align: -1, at: [-12.75, Z[i] + 1.4, 0.02], opt: { px: 96, ls: 0.04 } }));   // the floors by number, read from across the street
    bPrint = print(boundName, { h: 0.3, k: 0.5, at: [1.5, 15.62, 0.014], opt: { px: 80, weight: 400, ls: 0.3 } });
    print('EXECUTION COUNCIL', { h: 0.3, at: [0, Z[3] + 3.0, -GY + 0.475], ink: true, opt: { ls: 0.34 } });
    if (floorName) fPrint = print(floorName, { h: 0.34, k: 0.3, at: [0, 0.02, 3.3], flat: true, opt: { px: 72, weight: 400, ls: 0.3 } });
    dirty = true;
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
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; },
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
  strip(SX0 + 0.22, TOP / 2, -0.75, 0.022, TOP, 0.022, GREEN, 1.0);                                       // the record's chain
  strip(15.1, (B1 + TOP) / 2, 0.0, 0.02, TOP - B1, 0.02, PAPER, 0.16); strip(15.1, B0 / 2, 0.0, 0.02, B0, 0.02, PAPER, 0.16);   // the plate's two brackets: above the boundary, below it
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
  const recs = boxes(78, 2), RSTEP = 0.42;
  const stepK = new Float32Array(20), laneHit = new Float32Array(5), tagHero = new THREE.Vector3(), tagRej = new THREE.Vector3();
  let heroOn = 0, heroTxt = 0, rejOn = 0;
  const tFall = 1.3, tGo = 3.6, tChk = 4.3, tBack = 6.4, tCross = 7.6, vDown = 3.8, yC = Z[3] + 1.2, yTop = B1 + 0.75;
  function updateWorld(t, sv = 0) {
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
      kk *= clearOf(x, y, z);
      slips.put(i, x, y, z, sx, sy, sz); slips.tint(i, c, kk);
      trails.put(i, x, y + sy / 2 + tl / 2, z, 0.016, Math.max(tl, 0.001), 0.016); trails.tint(i, c, tl > 0.01 ? kk * 0.3 : 0);
    }
    slips.done(); trails.done();
    for (const m of prints) if (m.userData.k) { const kk = m.userData.k * clearOf(m.position.x, m.position.y, m.position.z) * (m === bPrint ? sstep(0.3, 0.7, Math.abs(sv - 6)) : m === fPrint ? 1 - sstep(9.1, 9.6, sv) : 1); m.material.color.setRGB(PAPER.x * kk, PAPER.y * kk, PAPER.z * kk); }
    fixed.tint(scanI, HOT, 1.2 + scanK * 5);
    // at 01's own floor the model below it steps back: the receivers are the lit thing there
    const md = 0.18 + 0.82 * Math.max(1 - sstep(1.3, 1.8, sv), sstep(2.3, 2.8, sv));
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
    // ---- the record: every 2.4 s one more at the top of its shaft; the column only grows
    const n = t / 2.4, base = Math.floor(n), sl = sstep(0, 0.35, n - base);
    for (let i = 0; i < recs.n; i++) {
      const slot = i + sl - 1, y = TOP - 0.5 - Math.max(slot, 0) * RSTEP, come = clamp(slot + 1);
      recs.put(i, (SX0 + SX1) / 2 + 0.12, y, -1.0 - (1 - come) * 0.9, 1.72, 0.34, 0.6); recs.aux.array[i * 4] = hash((base - i) * 3.3); recs.tint(i, GREEN, i === 0 ? 0.85 * (1 - sstep(0.45, 1.0, n - base)) : 0);
    }
    recs.aux.needsUpdate = true; recs.done();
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
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.35, uScrim.w + 1e-4, vUv.y)) * step(1e-3, uScrim.w) * 0.9;
        c *= 1.0 - clamp(sc, 0.0, 0.92);                                                // where the words stand, the room is quieter
        c *= 1.0 - 0.78 * smoothstep(1.0 - uTop * 2.4, 1.0 - uTop * 0.7, vUv.y);         // and under the page's own bar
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
    devU.uRes.value.set(W, H); camera.aspect = W / H; dirty = true;
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
  }

  await slice();
  // ---------------------------------------------------------------- the camera's line
  const dwell = (sv) => { const i = Math.floor(sv), f = sv - i, x = clamp((f - 0.16) / 0.68); return i + x * x * x * (x * (x * 6 - 15) + 10); };
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3(); let cfov = 28;
  function camAt(sw, portrait) {                               // every station is a rest: each stretch leaves and arrives level
    const i = Math.min(Math.floor(sw), KEYS.length - 2), a = (portrait && KEYS_P[i]) || KEYS[i], b = (portrait && KEYS_P[i + 1]) || KEYS[i + 1], t = clamp(sw - i);
    cp.lerpVectors(a.p, b.p, t); ct.lerpVectors(a.t, b.t, t); cfov = lerp(a.f, b.f, t);
  }

  await slice();
  // ---------------------------------------------------------------- the page around the picture
  const first = host.querySelector('.ra-first'), open = host.querySelector('.ra-open'), motionBtn = host.querySelector('.ra-motion');
  const foot = host.querySelector('.ra-foot'), replayBtn = host.querySelector('.ra-replay');
  const labs = Array.from(host.querySelectorAll('.ra-lab')), tags = Array.from(host.querySelectorAll('.ra-tag'));
  const LABAT = [new THREE.Vector3(15.1, (B1 + TOP) / 2, 0), new THREE.Vector3(15.1, (B0 + B1) / 2, 0), new THREE.Vector3(15.1, B0 / 2, 0), new THREE.Vector3(-4, 0, 4.5)];
  let time = 6.0, last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, warm = 0, crawl = 0;
  // how far down the screen the headline starts: on a short phone the section has to stand clear above it
  let firstY = 0, h1Top = 0;
  const h1El = first && first.querySelector('h1');
  const measure = () => { h1Top = h1El && CH > 1 ? (h1El.getBoundingClientRect().top - firstY - stage.getBoundingClientRect().top) / CH : 0; };
  const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = reduced || y == null ? 'none' : `translate3d(0,${y.toFixed(1)}px,0)`; };

  const wRange = document.createRange();
  function measureWords(sv) {
    const st = stage.getBoundingClientRect(), nav = document.querySelector('.nav');
    navB = nav ? nav.getBoundingClientRect().bottom - st.top : 0;
    const els = sv < 0.5 ? (first ? [first.querySelector('h1'), first.querySelector('.lede'), first.querySelector('.hero-act a')] : []) : [open && open.querySelector('.ch-title'), open && open.querySelector('.arch-list'), open && open.querySelector('.arch-layer[aria-expanded="true"] .nm'), open && open.querySelector('.arch-bound.ra-at .ab-line'), open && open.querySelector('.arch-panel:not([hidden]) > p')];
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
    const ho = 1 - sstep(0.03, 0.24, sv), oo = sstep(0.62, 0.9, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.25, sv));
    if (first) { show(first, ho, -sv * 90); firstY = reduced ? 0 : -sv * 90; first.classList.toggle('is-gone', ho < 0.05); }
    if (open) { open.style.opacity = oo.toFixed(3); open.classList.toggle('is-gone', oo < 0.5); }
    host.classList.toggle('in-story', sv > 0.5); host.classList.toggle('at-top', sv < 0.2); host.classList.toggle('is-out', sv > SMAX - 0.55);
    const q0 = 1 - sstep(0.05, 0.3, sv), k1 = sstep(0.5, 0.8, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.25, sv));
    if (portrait) devU.uScrim.value.set(0, 0.01, 0, Math.max(0.64 * q0, 0.72 * k1));
    else devU.uScrim.value.set(lerp(0.16, 0.4, k1), lerp(0.48, 0.66, k1), Math.max(0.5 * q0, 0.93 * k1), 0);
    devU.uFade.value = 0.45 * sstep(SMAX - 0.6, SMAX, sv);
  }
  // the plate's own labels, set on the section; the words that ride on the two proposals the page's description follows
  const HEROTXT = ['Proposal', 'Approved', 'Settled'];
  let lastHero = -1;
  function placeTags(sv) {
    const narrow = mqNarrow.matches, ko = 1 - sstep(1.25, 1.5, sv);
    labs.forEach((el, i) => {
      let o = ko;
      if (o > 0.02) {
        tmp.copy(LABAT[i]).project(camera);
        if (tmp.z >= 1) o = 0; else {
          const px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH;
          if (!el._w) { el._w = el.offsetWidth; el._h = el.offsetHeight; }
          const right = i === 3 || px + 12 + el._w < CW - 8, lx = right ? px + (i === 3 ? 0 : 12) : px - 12 - el._w, ly = py - el._h / 2;
          el.style.transform = `translate3d(${lx.toFixed(1)}px,${ly.toFixed(1)}px,0)`;
          if (WR.on && lx < WR.r + 8 && lx + el._w > WR.l - 8 && ly < WR.b + 8 && ly + el._h > WR.t - 8) o = 0;     // never over the words (a short phone)
        }
      }
      el.style.opacity = o > 0.02 ? o.toFixed(2) : '0';
    });
    const kt = sstep(1.4, 1.7, sv) * (1 - sstep(SMAX - 0.6, SMAX - 0.4, sv));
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
          if (x < minL || (narrow && py > CH * 0.46) || py - 15 < navB + 6 || !Number.isFinite(x + py)) o = 0;
          else el.style.transform = `translate3d(${x.toFixed(1)}px,${(py - 15).toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    });
  }

  function render(t, sv) {
    const portrait = mqNarrow.matches, sw = dwell(clamp(sv, 0, SMAX - 1e-4));
    camAt(sw, portrait);
    const idle = reduced ? 0 : 1, far = 1 - sstep(1.1, 1.9, sv), wide = 1 - sstep(0.1, 0.9, sv);
    cp.x += Math.sin(t * 0.21) * (0.14 + 2.2 * far) * idle + ptrSX * (0.5 + 3.0 * far); cp.y += Math.sin(t * 0.17 + 1.3) * (0.03 + 0.4 * far) * idle + ptrSY * (0.12 + 0.8 * far); ct.x += Math.sin(t * 0.13 + 2.0) * 0.08 * idle;
    cp.z -= wide * idle * 2.0 * Math.sin(t * 0.05);
    cp.y = Math.max(cp.y, 0.5);
    const tall = CW < CH * 0.8;
    camera.fov = cfov * (tall ? lerp(1.5, 1.9, far) : lerp(1.22, 1, clamp((CW / CH - 1.25) / 0.35)) * lerp(1, 1.0 + 0.12 * (1 - clamp((CW / CH - 1.25) / 0.35)), far));
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    // where the lens looks is where the picture's weight sits: right of the words; on a phone, above them
    const ex = sstep(SMAX - 0.7, SMAX, sv), e1 = sstep(0.5, 1.0, sv);
    const sq = 1 - clamp((CW / CH - 1.25) / 0.35);              // a squarer window: the whole section stands further left, its labels clear at its right
    let cx = lerp(0.67, 0.68 - 0.07 * sq * (1 - sstep(1.3, 1.9, sv)), e1), cy = 0.5;
    if (portrait) {
      cx = 0.5; cy = lerp(0.34, 0.3, e1);
      if (wide > 0.01 && h1Top > 0.2) {
        const dist = cp.distanceTo(ct), ground = h1Top - 0.035, avail = Math.max(0.16, ground - devU.uTop.value - 0.025), th = Math.tan((camera.fov * Math.PI) / 360);
        let vis = 2 * dist * th;
        if (TOP / vis > avail) { camera.fov = lerp(camera.fov, (Math.atan((th * TOP) / vis / avail) * 360) / Math.PI, wide); vis = 2 * dist * Math.tan((camera.fov * Math.PI) / 360); }
        cy = lerp(cy, Math.min(cy, ground - ct.y / vis), wide);
      }
    }
    cx = lerp(cx, portrait ? 0.5 : 0.56, ex); cy = lerp(cy, portrait ? 0.3 : 0.36, ex);
    camera.setViewOffset(W, H, (0.5 - cx) * W, (0.5 - cy) * H, W, H);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uView.value.set(W, H);
    G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    G.uFocus.value = camera.position.distanceTo(ct); G.uAp.value = lerp(0.008, 0.03, far);
    G.uFogNF.value.set(lerp(18, 150, far), lerp(120, 520, far));
    agentsPts.material.uniforms.uK.value = lerp(1, 1.7, Math.max(far, ex)); propsPts.material.uniforms.uK.value = lerp(1, 0.5, far);
    boxU.uLamp.value.set(13.4, lerp(camera.position.y, 15, far), 3); boxU.uLampR.value = lerp(16, 520, far);
    updateWorld(t, sv);
    // the floor the camera stands on is wet: what stands on it is drawn once more, turned over (far away, the ground is that floor)
    let P = 0; if (far < 0.5) for (const z of Z) if (camera.position.y > z + 0.4) { P = z; break; }
    const sf = sv - Math.floor(sv), reflK = sv > 1 && sv < SMAX - 1 ? 1 - sstep(0.26, 0.42, sf) * (1 - sstep(0.5, 0.68, sf)) : 1;
    G.uRef.value.set(1, P, P < 0.01 ? TOP + 1 : P + CLEAR + 0.05); roomU.tRefl.value = groundU.tRefl.value = black;
    for (const m of prints) m.visible = false;
    renderer.setRenderTarget(reflRT); renderer.clear(); renderer.render(scene, camera);
    for (const m of prints) m.visible = true;
    G.uRef.value.x = 0; roomU.tRefl.value = groundU.tRefl.value = reflRT.texture; roomU.uReflK.value = groundU.uReflK.value = reflK * (portrait ? 1 - 0.7 * wide : 1);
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
  const isOff = () => host.classList.contains('is-off');
  const span = () => host.getBoundingClientRect().height - CH;
  const topOf = (st) => scrollY + host.getBoundingClientRect().top + span() * st / SMAX;
  function scrollS() { const r = host.getBoundingClientRect(), sp = r.height - CH; return sp > 0 ? clamp(-r.top / sp) * SMAX : 0; }
  const openNow = () => btns.findIndex((b) => b.getAttribute('aria-expanded') === 'true');
  let held = openNow(), lastSt = -1, travel = -1, travelT = 0;     // held: the open layer as the room last set or saw it
  const mark = (st) => { if (boundRow) boundRow.classList.toggle('ra-at', st === 6); host.dataset.at = String(st); };
  function sync(sv) {
    const st = Math.round(sv);
    if (travel >= 0) { if (st === travel || performance.now() > travelT) travel = -1; else return; }
    if (st === lastSt) return;
    lastSt = st; mark(st);
    const want = layerAt(st), now = openNow();
    if (want !== now) { held = want; (want >= 0 ? btns[want] : btns[now]).click(); }
  }
  const go = (st, smooth, keep) => { travel = st; travelT = performance.now() + 2600; if (keep) { lastSt = st; mark(st); } scrollTo({ top: topOf(st), behavior: smooth && !reduced ? 'smooth' : 'auto' }); };
  new MutationObserver(() => {
    if (isOff()) return;
    const i = openNow(); if (i === held) return;               // the room's own doing
    held = i;
    if (i >= 0 && Math.round(scrollS()) !== stationOf(i)) go(stationOf(i), true, true);     // the reader chose a layer: the camera goes to its floor
  }).observe(host.querySelector('.arch-list') || host, { attributes: true, attributeFilter: ['aria-expanded'], subtree: true });
  // the site's own in-page links land on a part of the room by these marks (site.js: sceneY)
  if (boundRow) { boundRow.dataset.sceneAt = (6 / SMAX).toFixed(4); boundRow.addEventListener('click', () => { if (!isOff()) go(6, true); }); }
  // the explorer's own drawing is not shown while the room is: it rests, and wakes if the room lets go
  { const am = host.querySelector('.arch-motion'), inst = host.querySelector('.arch'); if (am && inst && !inst.classList.contains('is-paused')) { am.click(); wake = () => { if (inst.classList.contains('is-paused')) am.click(); }; } }

  function begin() { if (started) return; started = true; host.classList.add('is-on'); }
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  let parked = false;
  const rouse = () => { if (parked) { parked = false; requestAnimationFrame(loop); } };
  function loop(now) {
    if (!visible || !onScreen) { parked = true; last = 0; return; }
    requestAnimationFrame(loop);
    if (!visible || !onScreen || api.frozen || isOff()) { last = 0; return; }
    const raw = last ? now - last : 16, dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    sTarget = api.hold != null ? api.hold : scrollS();
    sync(sTarget);
    ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3));
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = Math.min(Math.round(sTarget), SMAX - 1); s = sTarget; updateDom(sTarget);
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { render(time, shown); dirty = false; begin(); }
      return;
    }
    const before = s; s += (sTarget - s) * (1 - Math.exp(-dt * 6.5)); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    const moving = Math.abs(s - before) > 1e-5 || Math.abs(ptrSX - ptrX * ptrOn) > 0.002;
    if (paused && !moving && !dirty) return;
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
  const api = window.__ra = Object.assign(api0, {
    hold: null, frozen: false,
    stat() { return { frames, s, time, quality, size: [W, H], open: openNow(), paused, reduced }; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; dirty = true; },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; sync(s); updateDom(s); render(time, s); return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; s = scrollS(); time = t; sync(s); updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
    fps(n = 120) { return new Promise((res) => { const t0 = performance.now(); let k = 0; const f = () => { if (++k >= n) res(Math.round(n * 1000 / (performance.now() - t0))); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
  });
  host.classList.add('is-live'); host.classList.remove('is-off');
  resize(); measure();
  if (window.ResizeObserver) new ResizeObserver(() => { resize(); measure(); labs.concat(tags).forEach((el) => { el._w = 0; }); dirty = true; }).observe(stage); else addEventListener('resize', () => { resize(); measure(); dirty = true; });
  new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; dirty = true; rouse(); }, { rootMargin: '80px' }).observe(host);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); });
  addEventListener('scroll', () => { dirty = true; }, { passive: true });
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    stage.addEventListener('pointermove', (ev) => { const r = stage.getBoundingClientRect(); ptrX = ((ev.clientX - r.left) / r.width) * 2 - 1; ptrY = -(((ev.clientY - r.top) / r.height) * 2 - 1); ptrOn = 1; }, { passive: true });
    stage.addEventListener('pointerleave', () => { ptrOn = 0; });
  }
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; if (replayBtn) replayBtn.hidden = reduced; dirty = true; if (reduced) { time = 8.6; shown = Math.min(Math.round(scrollS()), SMAX - 1); } };
  mqReduce.addEventListener('change', setReduced); setReduced();
  mqNarrow.addEventListener('change', () => { labs.concat(tags).forEach((el) => { el._w = 0; }); dirty = true; });
  mqTall.addEventListener('change', () => { if (!mqTall.matches) off(); });
  if (motionBtn) motionBtn.addEventListener('click', () => { paused = !paused; motionBtn.textContent = paused ? 'Resume motion' : 'Pause motion'; motionBtn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); });
  if (replayBtn) replayBtn.addEventListener('click', () => { time = Math.ceil(time / SPER) * SPER + 0.02; if (paused && motionBtn) motionBtn.click(); dirty = true; });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); });
  // keyboard focus finds the part of the room it lands in: the first screen's words, the index, the room again from below
  host.addEventListener('focusin', (e) => {
    if (isOff() || !e.target.matches(':focus-visible')) return;
    const sv = scrollS();
    if (first && first.contains(e.target)) { if (sv > 0.2) go(0, false); }
    else if (open && open.contains(e.target)) { if (sv < 0.8) go(1, false); else if (sv > SMAX - 0.55) go(SMAX - 1, false); }
    else if (sv > SMAX - 0.55) go(SMAX - 1, false);
  });
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await Promise.race([Promise.all([built.catch(() => {}), lit, fontsReady]), new Promise((r) => setTimeout(r, 4000))]);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]);
  } catch (e) { /* the first frame compiles what is missing */ }
  // the pictures the first frame needs go to the GPU one at a time, each in a task of its own, before that frame is asked for
  const rest = () => new Promise((r) => setTimeout(r, 0));
  const texs = new Set();
  scene.traverse((o) => { const u = o.material && o.material.uniforms; if (u) for (const k in u) { const v = u[k].value; if (v && v.isTexture && !v.isRenderTargetTexture && v.image && (v.image.width || v.image.videoWidth)) texs.add(v); } });
  for (const t of texs) { try { renderer.initTexture(t); } catch (e) { /* the first frame uploads it */ } await rest(); }
  requestAnimationFrame(loop);
}
