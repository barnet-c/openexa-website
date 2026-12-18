/* OpenEXA Trust: the Council chamber, live. The room behind the green-lit door of the Home's hall: a great brass ring
   (the Council of this page's own plate) over a bench that carries the record, nine brass slabs: the nine records of
   the ledger instrument below. The slabs read the instrument's own state from the page (which record is there, which
   was changed, which fails verification), so the picture and the instrument cannot disagree. On the first screen
   proposals reach the ring: one is rejected and logged, one passes and settles. Further down the camera stands square
   to the record and each slab stands over its column of the instrument.
   Loaded after first paint by trust.js as a module; three r181 is vendored (assets/vendor/three). The chamber is
   modelled and its light baked in Blender (tools/blender/room_trust.py -> assets/room-trust/). No frame is drawn while
   neither the first screen nor the record's band is on screen, or the tab is hidden. Reduced motion: no camera travel
   and no clock, one still for each of the two views, crossfaded. The look (floor, brass, lens, develop pass) is the
   Home's (assets/js/world.js), so this is the same building. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-room-trust]');
const root = document.documentElement;
const asset = (p) => new URL('assets/room-trust/' + p, document.baseURI).href;      // from the site's root, wherever this script is served from
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };

// the film's colours (as the Home)
const C = { lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512', khaki: '#ACA68E' };
// the chamber, as tools/blender/room_trust.py builds it
const RING = { y: 3.25, r0: 2.35, r1: 3.15, d: 0.36 };
const WALL = { z: -7, h: 7.4, gw: 1.15, gh: 3.7, fz: 5.5 };
const BENCH = { y: 0.18, z1: 2.95 };
const REC = { n: 9, step: 1.3, z: 2.4, w: 0.95, h: 1.56, d: 0.07 };
const recX = (i) => (i - 4) * REC.step;

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;

const off = () => { if (host) { host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); } root.classList.remove('rt-live', 'rt-over', 'rt-foot-on'); root.classList.add('rt-off'); };   // rt-off: the layout gives back the room's two stretches (room-trust.css)
// the library's evaluation is one task; the room is then built in short slices, so the page stays responsive throughout
if (host) setTimeout(() => { boot().catch((e) => { if (window.__rtDebug) console.error(e); off(); }); }, 0);

async function boot() {
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.rt-stage'), canvas = host.querySelector('.rt-cv');
  if (!stage || !canvas || matchMedia('(forced-colors: active)').matches || !stage.clientWidth) return off();   // forced colours: the room is decoration, the stage is not shown
  // the room's stylesheet must be there: without it the canvas stands in the page's flow, and a canvas that is sized from
  // its own container would grow the page without end (seen once, when the sheet's request failed on a starved server)
  if (getComputedStyle(canvas).position !== 'absolute' || getComputedStyle(stage).overflowX === 'visible') return off();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  renderer.debug.checkShaderErrors = !!window.__rtDebug;        // no synchronous link-status queries in production
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  let reduced = mqReduce.matches;
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the develop pass writes display values itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 1);
  // a software renderer (no GPU: SwiftShader, llvmpipe) draws this room at a few frames a second and takes the main thread to
  // do it: there the room is a picture that is drawn only when something changes (the scroll, the ledger's state), at a
  // lower resolution, with no clock. The same when a GPU turns out not to hold twelve frames a second.
  let lowPower = false;
  try { const gl = renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info'); lowPower = /swiftshader|llvmpipe|software|basic render/i.test(String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER))); } catch (e) { /* unknown: it is measured below */ }
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(24, 1.6, 0.12, 300);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(30, 150) },
    uPx: { value: 1600 }, uFocus: { value: 20 }, uAp: { value: 0.02 }, uQX: { value: new THREE.Vector2(-1, -0.9) }, uQR: { value: new THREE.Vector2(-1, -1) }, uVW: { value: 1 }, uQY: { value: new THREE.Vector4(2, 2, 2, 2) }, uVH: { value: 1 },
  };
  const GREEN = lin(C.green), PAPER = lin(C.paper), LAMP = lin(C.lamp), REJ = lin(C.reject, 2.8), RECRED = lin('#D4574B', 1.3), KHAKI = lin(C.khaki, 1.5);
  const PAPERHOT = lin('#FFF1D8', 1.25), APPROVED = lin(C.hot, 1.6);
  const u = (o) => Object.assign({}, G, o);
  let dirty = true;

  // ---------------------------------------------------------------- the floor: wet black, a grid that shows only where light falls
  const floorU = u({ tRoom: { value: null }, uRoom: { value: 0 }, uInk: { value: lin('#060A08') }, uGrid: { value: lin('#9fc9b6') }, uPulse: { value: new THREE.Vector4(0, 0, -1, 0) }, uPulseC: { value: new THREE.Vector3(1, 0.25, 0.2) } });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.ShaderMaterial({
    uniforms: floorU, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tRoom; uniform float uRoom, uTime; uniform vec3 uCam, uInk, uGrid, uPulseC; uniform vec4 uPulse; varying vec3 vW; ${FOG}
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
        vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
        grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
        grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
        vec3 L = vec3(0.0);
        vec2 huv = vec2((p.x + 18.0) / 36.0, (p.y + 8.0) / 24.0);
        if (uRoom > 0.0) {
          if (huv.x > 0.0 && huv.x < 1.0 && huv.y > 0.0 && huv.y < 1.0) { vec2 e = min(huv, 1.0 - huv); L += texture2D(tRoom, huv).rgb * uRoom * smoothstep(0.0, 0.06, min(e.x, e.y)); }
        } else { L += vec3(1.0, 0.8, 0.55) * 0.5 * exp(-dot(p, p) / 60.0); }
        float pr = length(p - uPulse.xy); L += uPulseC * uPulse.w * exp(-pow((pr - uPulse.z) / 0.22, 2.0));
        vec3 col = uInk * 0.55 + L * (0.13 + grid * 0.5) * mix(vec3(1.0), uGrid, 0.2);
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(0.9, 0.7, pow(1.0 - ndv, 1.9));                                    // what is under the floor is its mirror image
        float f = fogF(d);
        gl_FragColor = vec4(mix(col, uFogC, f), mix(a, 1.0, f));
      }`,
  }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);
  await slice();

  // ---------------------------------------------------------------- dust in the lamps' air, always around the camera
  {
    const n = phone ? 420 : 900, rnd = rng(99), pos = new Float32Array(n * 3);
    for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const mat = new THREE.ShaderMaterial({ uniforms: u({}), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`uniform float uTime, uPx, uFocus, uAp; uniform vec3 uCam; ${FOG} varying float vA, vB; varying vec3 vC;
        void main(){
          vec3 box = vec3(34.0, 8.0, 34.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
          p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05;
          float warm = exp(-(p.x * p.x * 0.012 + p.z * p.z * 0.02));                      // dust shows where the lamps are
          vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
          float base = 0.03 * uPx / d; float coc = 2.0 * uAp * uPx * abs(d - uFocus) / (d * uFocus);
          float size = min(base + coc, 0.05 * uPx); float px = max(size, 1.5);
          vB = clamp(coc / max(base, 0.5) * 0.7, 0.0, 1.0);
          vA = (0.2 + warm * 1.3) * mix((base * base) / (size * size), 1.0, 0.22) * min(1.0, size / 1.5) * (1.0 - fogF(d));
          vC = mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm); gl_PointSize = px; gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */`varying float vA, vB; varying vec3 vC;
        void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; float r = length(q); if (r > 1.0 || vA < 0.002) discard;
          float core = exp(-r * r * 7.0) + pow(1.0 - r, 3.0) * 0.1; float disc = smoothstep(1.0, 0.82, r) * (0.34 + 0.3 * r * r);
          gl_FragColor = vec4(vC * mix(core, disc, vB) * vA, 1.0); }` });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts);
  }
  await slice();

  // ---------------------------------------------------------------- signals: light from the agents outside, down into the ring's mouth (the plate's Signals -> Proposal)
  const sigU = u({ uK: { value: 1 } });
  {
    const NPS = phone ? 34 : 64, TAIL = 9, rnd = rng(4242), from = new Float32Array(NPS * TAIL * 3), sd = new Float32Array(NPS * TAIL * 4);
    for (let i = 0; i < NPS; i++) {
      const x = -1 + rnd() * 19, y = 8 + rnd() * 9, z = 5 + rnd() * 30, ph = rnd(), sp = 0.05 + rnd() * 0.04, lift = rnd();
      for (let k = 0; k < TAIL; k++) { const o = i * TAIL + k; from.set([x, y, z], o * 3); sd.set([ph, sp, lift, k], o * 4); }
    }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(from, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(sd, 4));
    const mat = new THREE.ShaderMaterial({ uniforms: sigU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`attribute vec4 aSeed; uniform float uTime, uPx, uK; uniform vec3 uCam; uniform vec2 uQX; ${FOG} varying float vA;
        void main(){
          float ph = fract(uTime * aSeed.y + aSeed.x) - aSeed.w * 0.0028;
          float uu = clamp(ph, 0.0, 1.0); float e = uu * uu * (3.0 - 2.0 * uu);
          vec3 P0 = position, P2 = vec3((aSeed.z - 0.5) * 0.5, ${RING.y.toFixed(2)}, 0.6);
          vec3 P1 = vec3(P0.x * 0.3, P0.y * 0.45 + 3.6 + aSeed.z * 2.2, P0.z * 0.4 + 1.6);
          vec3 p = mix(mix(P0, P1, e), mix(P1, P2, e), e);
          float a = smoothstep(0.0, 0.08, ph) * (1.0 - smoothstep(0.84, 0.995, ph)) * (1.0 - aSeed.w * 0.1);
          vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
          float size = (0.06 - aSeed.w * 0.004) * uPx / d; gl_PointSize = max(size, 1.5); gl_Position = projectionMatrix * mv;
          a *= smoothstep(3.0, 9.0, d) * min(1.0, size / 1.5) * (1.0 - fogF(d)) * smoothstep(uQX.x, uQX.y, gl_Position.x / gl_Position.w * 0.5 + 0.5);
          vA = a * uK;
        }`,
      fragmentShader: /* glsl */`varying float vA; void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; float r = length(q); if (r > 1.0 || vA < 0.003) discard; gl_FragColor = vec4(vec3(1.0, 0.94, 0.84) * (exp(-r * r * 7.0) + pow(1.0 - r, 3.0) * 0.1) * vA, 1.0); }` });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 5; scene.add(pts);
  }
  await slice();

  // ---------------------------------------------------------------- the chamber (Blender: geometry + baked light)
  const roomU = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: 1.5 }, uG: { value: GREEN }, uRing: { value: new THREE.Vector4(0, 0, 1, 0) }, uRej: { value: lin(C.reject) } });
  const roomMat = (mirror) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, roomU, { uDim: { value: mirror ? 0.5 : 1 } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; varying vec3 vW, vN; varying vec2 vUv; varying float vMat; void main(){ vUv = uv; vMat = aMat; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uDim; uniform vec3 uCam, uG, uRej; uniform vec4 uRing; varying vec3 vW, vN; varying vec2 vUv; varying float vMat; ${FOG} ${HASH}
      void main(){
        vec3 N = normalize(vN), Na = abs(N); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm;
        if (uHas > 0.5) lm = texture2D(tLM, vUv).rgb * uGain * vec3(1.1, 0.96, 0.8);                           // the lamps are warm: the brass reads amber, as in the hall
        else { float f = 0.12 + 0.88 * exp(-pow(pw.x / 7.5, 2.0)); lm = vec3(0.8, 0.5, 0.17) * f * (0.1 + 0.5 * smoothstep(0.0, 5.0, pw.y)); }
        float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by the ring's or the opening's green
        lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.32, 1.5), gl);                                 // green, never white
        vec2 rp = vec2(pw.x, pw.y - ${RING.y.toFixed(2)}); float rr = length(rp);
        float onRing = step(abs(pw.z), 0.6) * smoothstep(2.1, 2.24, rr) * (1.0 - smoothstep(3.24, 3.36, rr));
        float s = mix(pw.x * Na.z + pw.z * Na.x + (pw.x + pw.z) * Na.y, rr, onRing);                          // brushed along the upright; on the ring, round it
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col = vMat < 2.5 ? lm * (0.6 + 0.64 * brush + sheen * 1.1) : lm * vec3(0.3, 0.33, 0.31) * (0.7 + 0.5 * brush) + vec3(0.004, 0.006, 0.005);
        // the ring's own light: a scan that runs round it while a proposal is checked, then the verdict
        float ang = atan(rp.y, rp.x), da = abs(mod(ang - uRing.x + 3.14159265, 6.2831853) - 3.14159265);
        col += onRing * uG * uRing.y * exp(-da * da * 5.0) * (0.3 + 0.7 * brush) * 0.9;
        col += onRing * mix(uRej, uG, step(0.0, uRing.z)) * uRing.w * (0.16 + 0.36 * brush) * (1.0 - 0.6 * smoothstep(2.35, 3.2, rr));
        float dC = length(uCam - pw);
        col *= 0.14 + 0.86 * smoothstep(0.5, 3.0, dC);
        gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(dC)), 1.0);
      }`,
  });
  const roomGroup = new THREE.Group(); scene.add(roomGroup);
  const units = [];
  units.push(fetch(asset('chamber.bin')).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
    const head = new Uint32Array(buf, 0, 2), nv = head[0], ni = head[1], v = new Int16Array(buf, 8, nv * 6), ix = new Uint16Array(buf, 8 + nv * 12, ni);
    const pos = new Float32Array(nv * 3), uv = new Float32Array(nv * 2), mt = new Float32Array(nv);
    for (let i = 0; i < nv; i++) { const o = i * 6; pos[i * 3] = v[o] / 1000; pos[i * 3 + 1] = v[o + 1] / 1000; pos[i * 3 + 2] = v[o + 2] / 1000; uv[i * 2] = v[o + 3] / 32767; uv[i * 2 + 1] = v[o + 4] / 32767; mt[i] = v[o + 5]; }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1));
    geo.setIndex(new THREE.BufferAttribute(new Uint16Array(ix), 1)); geo.computeVertexNormals();
    const a = new THREE.Mesh(geo, roomMat(false)), b = new THREE.Mesh(geo, roomMat(true)); b.scale.y = -1;
    a.frustumCulled = b.frustumCulled = false; roomGroup.add(a, b); dirty = true;
  }).catch(() => {}));
  const texLoader = new THREE.TextureLoader();
  const loadTex = (name, done) => new Promise((res) => texLoader.load(asset(name), (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); dirty = true; res(); }, undefined, () => res()));
  units.push(loadTex(phone ? 'chamber-lm-1k.webp' : 'chamber-lm.webp', (t) => { t.anisotropy = 4; roomU.tLM.value = t; roomU.uHas.value = 1; }));
  units.push(loadTex('chamber-floor.webp', (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tRoom.value = t; floorU.uRoom.value = 1.3; }));

  // light that is a thing: strips, hoops. All additive; each has its image in the floor.
  const glowMat = (color, k) => new THREE.MeshBasicMaterial({ color: new THREE.Color(color.x * k, color.y * k, color.z * k), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, forceSinglePass: true });
  const strip = (a, b, w, h, color, k) => {
    const g = new THREE.BoxGeometry(Math.abs(b[0] - a[0]) || w, Math.abs(b[1] - a[1]) || h, Math.abs(b[2] - a[2]) || w);
    const m = new THREE.Mesh(g, glowMat(color, k)); m.position.set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2); m.renderOrder = 3; scene.add(m);
    const mm = new THREE.Mesh(g, glowMat(color, k * 0.07)); mm.position.copy(m.position); mm.position.y *= -1; mm.renderOrder = 3; scene.add(mm);
    return m;
  };
  // the opening the approved leave by: green on its inner edges (the Home's gate, from inside)
  for (const sd of [-1, 1]) strip([sd * (WALL.gw - 0.02), 0.05, WALL.z - 0.06], [sd * (WALL.gw - 0.02), WALL.gh - 0.03, WALL.z - 0.06], 0.03, 0.03, GREEN, 2.2);
  strip([-WALL.gw, WALL.gh - 0.02, WALL.z - 0.06], [WALL.gw, WALL.gh - 0.02, WALL.z - 0.06], 0.03, 0.03, GREEN, 2.2);
  { const veil = new THREE.Mesh(new THREE.PlaneGeometry(WALL.gw * 2, WALL.gh), glowMat(GREEN, 0.07)); veil.position.set(0, WALL.gh / 2, WALL.z - 0.7); veil.renderOrder = 3; scene.add(veil); }
  // the ring's inner edges, front and back
  const hoops = [];
  for (const z of [RING.d + 0.05, -RING.d - 0.05]) {
    const g = new THREE.TorusGeometry(RING.r0 - 0.085, 0.011, 5, phone ? 96 : 144);
    const m = new THREE.Mesh(g, glowMat(GREEN, 1.0)); m.position.set(0, RING.y, z); m.renderOrder = 3; scene.add(m); hoops.push(m);
    const mm = new THREE.Mesh(g, glowMat(GREEN, 0.07)); mm.position.set(0, -RING.y, z); mm.renderOrder = 3; scene.add(mm);
  }
  await slice();

  // ---------------------------------------------------------------- words in the world (the film's own prints)
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all([document.fonts.load('500 64px "IBM Plex Mono"'), document.fonts.load('400 64px "IBM Plex Mono"')]).catch(() => {}) : Promise.resolve();
  const textTex = (text, { px = 96, weight = 500, ls = 0.16 } = {}) => {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'); const font = `${weight} ${px}px "IBM Plex Mono", ui-monospace, monospace`;
    c.font = font; const adv = c.measureText('M').width * (1 + ls); const w = Math.ceil(adv * text.length + px * 0.4), h = Math.ceil(px * 1.5);
    cv.width = w; cv.height = h; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], px * 0.2 + i * adv, h * 0.52);
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; return { t, ar: w / h };
  };
  const print = (text, { h = 0.5, at, flat = true, ink = false, k = 0.5, align = 0, opt } = {}) => {
    const { t, ar } = textTex(text, opt); const w = h * ar;
    const mat = ink ? new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })
      : new THREE.MeshBasicMaterial({ map: t, color: new THREE.Color(PAPER.x * k, PAPER.y * k, PAPER.z * k), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    if (flat) m.rotation.x = -Math.PI / 2;
    m.position.set(at[0] + align * w / 2, at[1], at[2]); m.renderOrder = 2; scene.add(m); return m;
  };
  fontsReady.then(() => {
    print('EXECUTION', { h: 0.38, at: [0, 4.66, WALL.z + 0.012], flat: false, ink: true, opt: { ls: 0.16 } });
    print('COUNCIL', { h: 0.38, at: [0, 4.28, WALL.z + 0.012], flat: false, ink: true, opt: { ls: 0.16 } });
    print('RECORDS  HASH-CHAINED', { h: 0.36, at: [-6.5, 0.006, BENCH.z1 + 0.62], k: 0.34, align: 1, opt: { px: 80, weight: 400, ls: 0.2 } });   // the plate's own label, on the floor before the bench
    dirty = true;
  });
  await slice();

  // ---------------------------------------------------------------- boxes: slabs, their lights, lamps, sheets (one draw each, and its image)
  const boxVS = /* glsl */`attribute vec4 aCol; attribute vec4 aAux; varying vec3 vW, vN, vL; varying vec4 vCol, vAux;
    void main(){ vL = position; vN = normal; vCol = aCol; vAux = aAux; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  const boxFS = (kind) => /* glsl */`
    uniform vec3 uCam; uniform float uMir, uTime, uVW, uVH; uniform vec2 uQX, uQR; uniform vec4 uQY; varying vec3 vW, vN, vL; varying vec4 vCol, vAux; ${FOG} ${HASH}
    float qb(float lo, float hi, float y){ return smoothstep(lo - 0.02, lo, y) * (1.0 - smoothstep(hi, hi + 0.03, y)); }
    void main(){
      if (vW.y * uMir < 0.0) discard;
      vec3 col = vec3(0.0);
      ${kind === 0 ? 'float fy = gl_FragCoord.y / uVH, fx = gl_FragCoord.x / uVW, yq = max(qb(uQY.x, uQY.y, fy), qb(uQY.z, uQY.w, fy)); col = vCol.rgb * vCol.a * smoothstep(uQX.x, uQX.y, fx) * (1.0 - yq * (uQR.x < -0.5 ? 1.0 : 1.0 - smoothstep(uQR.x, uQR.y, fx)));' : ''}   // lights that are things stand down beside the words (wide) and behind them (narrow)
      ${kind === 2 ? /* glsl */`
        float front = step(0.5, abs(vN.z)); vec2 q = vL.xy + 0.5;
        float lit = (0.16 + 0.84 * smoothstep(-0.6, 0.5, vL.y)) * (0.5 + 0.5 * vAux.y);                          // under its own lamp; the chosen one stands in more light
        float brush = 0.6 + 0.4 * h11(floor(abs(vW.y) * 140.0) + vAux.x * 7.0);
        vec3 brass = vec3(0.9, 0.53, 0.15) * lit * brush * mix(0.3, 1.0, front);
        float row = floor(q.y * 16.0), fr = fract(q.y * 16.0); float len = 0.3 + 0.55 * h11(row * 3.7 + vAux.x * 91.0);
        float ink = front * step(2.0, row) * step(row, 11.0) * step(0.36, fr) * step(fr, 0.6) * step(0.12, q.x) * step(q.x, 0.12 + len * 0.76);
        ink = max(ink, front * step(13.0, row) * step(row, 13.5) * step(0.2, fr) * step(fr, 0.75) * step(0.12, q.x) * step(q.x, 0.88));   // the hash line
        brass *= 1.0 - ink * 0.8;
        vec3 e2 = abs(vL) * 2.0; float rim = smoothstep(0.93, 1.0, max(e2.x, e2.y)) * front;
        col = mix(brass, vCol.rgb * (0.5 + 0.5 * brush) * (0.42 + 0.58 * lit) * mix(0.3, 1.0, front) * (1.0 - ink * 0.72), vCol.a) + rim * mix(vec3(0.5, 0.36, 0.14) * lit, vCol.rgb * 1.5, vCol.a);` : ''}
      float d = length(uCam - vW);
      gl_FragColor = vec4(mix(col, uFogC, fogF(d)) * (uMir < 0.0 ? ${kind === 0 ? '0.3' : '0.8'} : 1.0), 1.0);
    }`;
  const boxU = u({});
  const boxes = (n, kind, glow, mirror = true) => {
    const geo = new THREE.BoxGeometry(1, 1, 1);
    const col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4), aux = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4);
    geo.setAttribute('aCol', col); geo.setAttribute('aAux', aux);
    const mk = (mir) => new THREE.ShaderMaterial(Object.assign({ uniforms: Object.assign({}, boxU, { uMir: { value: mir } }), vertexShader: boxVS, fragmentShader: boxFS(kind), side: THREE.DoubleSide }, glow ? { blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true } : {}));
    const a = new THREE.InstancedMesh(geo, mk(1), n), b = new THREE.InstancedMesh(geo, mk(-1), n);
    b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; if (glow) a.renderOrder = b.renderOrder = 3;
    scene.add(a); if (mirror) scene.add(b);
    const M = a.instanceMatrix.array; M.fill(0);
    return {
      n, col, aux,
      put(i, x, y, z, sx, sy, sz) { const o = i * 16; M[o] = sx; M[o + 5] = sy; M[o + 10] = sz; M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; },
      tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
      done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; aux.needsUpdate = true; },
    };
  };
  const slabs = boxes(REC.n, 2, false), nodes = boxes(REC.n, 0, true), links = boxes(REC.n - 1, 0, true), lamps = boxes(REC.n * 2, 0, true, false);   // the lamps have no image in the floor: at the picture's foot it reads as stray dashes
  const NODE_Y = BENCH.y + REC.h + 0.2;
  const setLamps = (y) => {                                                             // a lamp over each place on the bench, and the line it hangs on
    for (let i = 0; i < REC.n; i++) {
      lamps.put(i, recX(i), y, REC.z + 0.35, 0.62, 0.02, 0.05); lamps.tint(i, LAMP, 2.4);
      lamps.put(REC.n + i, recX(i), y + 2.0, REC.z + 0.35, 0.006, 4.0, 0.006); lamps.tint(REC.n + i, LAMP, 0.05);
    }
    lamps.done();
  };
  setLamps(3.4);
  // proposals: two sheets to a round. One the Council rejects (it is laid down beside the bench: logged), one passes and settles on the record.
  const sheets = boxes(2, 0, true, false), trails = boxes(2, 0, true, false);   // no image in the floor: a lone bright square at the picture's foot reads as a fault

  // ---------------------------------------------------------------- the record's state, read from the instrument on the page
  const lt = document.querySelector('[data-ledger="replay"]'), track = lt && lt.querySelector('.lt-track'), stateEl = lt && lt.querySelector('[data-lt-state]');
  const S = Array.from({ length: REC.n }, (_, i) => ({ on: 1, red: 0, kh: 0, sel: 0, ver: 0, tone: 0, seed: hash(i * 3.3 + 1), t: { on: 1, red: 0, kh: 0, sel: 0, ver: 0 } }));
  let stateDirty = true, stateTxt = '', firstBad = -1, settling = 0;
  function readState() {
    stateDirty = false;
    if (!track) return;
    const lis = Array.from(track.children), T = lt.oxaTrace, base = T && T.recs && T.recs.length ? T.recs[0].seq : null;
    for (const s of S) s.t.on = s.t.red = s.t.kh = s.t.sel = s.t.ver = 0;
    firstBad = -1;
    lis.forEach((li, k) => {
      const i = base != null && li.dataset.seq ? +li.dataset.seq - base : k, s = S[i]; if (!s) return;
      const c = li.classList;
      s.t.on = 1; s.t.red = c.contains('is-broken') ? 1 : 0; s.t.kh = c.contains('is-edited') ? 1 : 0; s.t.sel = c.contains('is-sel') ? 1 : 0; s.t.ver = c.contains('is-verified') ? 1 : 0;
      s.tone = c.contains('is-rejected') ? 2 : c.contains('is-settled') ? 1 : 0;
      if (s.t.red && firstBad < 0) firstBad = i;
      const r = T && T.bySeq && li.dataset.seq ? T.bySeq(+li.dataset.seq) : null;
      s.seed = hash(i * 3.3 + 1) + (s.t.kh && r ? ((String(r.ev).length * 13 + String(r.d).length * 7) % 97) / 97 : 0);   // a changed record's lines are other lines
    });
    stateTxt = stateEl ? stateEl.textContent.trim() : '';
  }
  if (lt && window.MutationObserver) new MutationObserver(() => { stateDirty = true; dirty = true; }).observe(lt, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'], characterData: true });

  const tagProp = new THREE.Vector3(), tagRej = new THREE.Vector3(), tagBad = new THREE.Vector3();
  let propOn = 0, propTxt = 'Proposal', propOk = 0, rejOn = 0, moving = false;
  const CYC = 11, C0 = new THREE.Vector3(0, RING.y, 0.55);                              // where a proposal is checked: in the ring's mouth
  const bez = (out, a, b, c, e) => { const k = 1 - e; out.set(k * k * a[0] + 2 * k * e * b[0] + e * e * c[0], k * k * a[1] + 2 * k * e * b[1] + e * e * c[1], k * k * a[2] + 2 * k * e * b[2] + e * e * c[2]); return out; };
  const P0 = [3.4, 10.4, 7.0], P1 = [1.4, 6.6, 3.2], PC = [C0.x, C0.y, C0.z], RJ = [6.02, BENCH.y + 0.27, REC.z], tmpV = new THREE.Vector3();
  function updateWorld(t, dt, k0, e1) {
    setLamps(lerp(3.4, 2.36, e1));                                                      // at the record's band the lamps hang low, inside it
    // ---- the two proposals (k0: how much of the first screen's story shows)
    const a = ((t % CYC) + CYC) % CYC; let scanA = 0, scanK = 0, verdict = 1, verdictK = 0, pulse = null; settling = 0; propOn = rejOn = 0;
    for (let i = 0; i < 2; i++) {
      const rej = i === 0, b = a - (rej ? 0.2 : 5.4);                                    // this sheet's age
      let x = 0, y = -9, z = 0, sx = 0.34, sy = 0.44, sz = 0.02, c = PAPERHOT, kk = 0, tl = 0;
      const FLY = 2.5, CHK = 1.25;
      if (b > 0 && b < FLY) { const e0 = b / FLY, e = e0 * e0 * (3 - 2 * e0); bez(tmpV, P0, P1, PC, e); x = tmpV.x; y = tmpV.y; z = tmpV.z; kk = sstep(0, 0.2, e0) * 1.2; tl = 1.6 * (1 - e0 * e0); propOn = sstep(0.25, 0.5, e0); propTxt = 'Proposal'; propOk = 0; tagProp.set(x, y + 0.26, z); }
      else if (b >= FLY && b < FLY + CHK) { x = C0.x; y = C0.y; z = C0.z; kk = 1.2; const e = (b - FLY) / CHK; scanA = -Math.PI / 2 - e * Math.PI * 2; scanK = Math.sin(e * Math.PI); propOn = 1; propTxt = 'Proposal'; propOk = 0; tagProp.set(x, y + 0.26, z); }
      else if (b >= FLY + CHK && b < FLY + CHK + 4.4) {
        const d = b - FLY - CHK; verdict = rej ? -1 : 1; verdictK = Math.max(verdictK, (1 - sstep(0.5, 2.2, d)) * (0.75 + 0.25 * Math.sin(d * 14) * (1 - sstep(0, 0.8, d))));
        if (rej) {                                                                       // stopped: it leaves the ring low on the right and is laid down, logged
          const e = sstep(0.35, 1.8, d); bez(tmpV, PC, [5.6, 4.4, 1.6], RJ, e); x = tmpV.x; y = tmpV.y; z = tmpV.z; c = REJ;
          sx = lerp(0.34, 0.3, e); sy = lerp(0.44, 0.4, e);
          kk = (0.9 + 0.2 * Math.sin(d * 16) * (1 - sstep(0, 0.9, d))) * (1 - 0.55 * sstep(2.6, 3.6, d)) * (1 - sstep(3.8, 4.4, d));
          rejOn = sstep(0.1, 0.4, d) * (1 - sstep(3.4, 3.9, d)); tagRej.set(x, y + 0.24, z);
          if (d > 1.8 && d < 3.0) pulse = [RJ[0], RJ[2] + 0.9, (d - 1.8) * 1.5, (1 - (d - 1.8) / 1.2) * 0.6];
        } else {                                                                         // passed: down to the record, where it settles as the newest entry
          const e = sstep(0.4, 1.9, d); bez(tmpV, PC, [0.4, 1.5, 2.6], [recX(8), NODE_Y, REC.z], e); x = tmpV.x; y = tmpV.y; z = tmpV.z; c = APPROVED;
          sx = lerp(0.34, 0.1, e); sy = lerp(0.44, 0.1, e); sz = lerp(0.02, 0.1, e); kk = 1.2 * (1 - sstep(1.9, 2.3, d)); tl = 0;
          propOn = 1 - sstep(3.2, 3.8, d); propTxt = e > 0.98 ? 'Settled' : 'Approved'; propOk = 1; tagProp.set(x, y + 0.26, z);
          settling = sstep(1.7, 2.0, d) * (1 - sstep(2.6, 4.2, d));
        }
      }
      kk *= k0;
      sheets.put(i, x, y, z, sx, sy, sz); sheets.tint(i, c, kk);
      trails.put(i, x, y + 0.22 + tl / 2, z, 0.012, Math.max(tl, 0.001), 0.012); trails.tint(i, c, tl > 0.01 ? kk * 0.3 : 0);
    }
    sheets.done(); trails.done();
    propOn *= k0; rejOn *= k0;
    if (pulse && k0 > 0.05) { floorU.uPulse.value.set(pulse[0], pulse[1], pulse[2], pulse[3] * k0); } else floorU.uPulse.value.w = 0;
    // ---- the record: each slab is what its record is on the page
    if (stateDirty) readState();
    moving = false; let anyVer = 0, bad = 0;
    const rate = (k) => (reduced || dt <= 0 ? 1 : 1 - Math.exp(-dt * k));
    for (let i = 0; i < REC.n; i++) {
      const s = S[i];
      for (const [key, k] of [['on', 5], ['red', 9], ['kh', 8], ['sel', 8], ['ver', 12]]) { const d = s.t[key] - s[key]; if (Math.abs(d) > 0.002) { s[key] += d * rate(key === 'ver' && d < 0 ? 3 : k); moving = true; } else s[key] = s.t[key]; }
      const x = recX(i), rise = s.on, e = rise * rise * (3 - 2 * rise);
      slabs.put(i, x, BENCH.y + REC.h / 2 * e - (1 - e) * 0.02 + s.sel * 0.05, REC.z, REC.w, Math.max(REC.h * e, 0.001), REC.d);
      slabs.aux.array[i * 4] = s.seed; slabs.aux.array[i * 4 + 1] = s.sel + s.ver * 0.6;
      if (s.red > 0.01) slabs.tint(i, RECRED, s.red * 0.9); else if (s.kh > 0.01) slabs.tint(i, KHAKI, s.kh * 0.62); else slabs.tint(i, GREEN, s.ver * 0.5);
      // its light on the line: paper; green when settled, orange-red when it logs a rejection or fails
      const fl = 0.75 + 0.25 * Math.sin(t * 19 + i * 1.7), last = i === REC.n - 1 ? settling : 0;
      let nc = PAPERHOT, nk = 1.1;
      if (s.red > 0.5) { nc = REJ; nk = 0.9 * (reduced ? 1 : fl); } else if (s.kh > 0.5) { nc = KHAKI; nk = 1.5; } else if (s.tone === 2) { nc = REJ; nk = 0.75; } else if (s.tone === 1) { nc = APPROVED; nk = 1.3 + last * 2.2; }
      nk += s.ver * 2.4; if (s.ver > 0.3 && s.red < 0.5) nc = APPROVED;
      nodes.put(i, x, NODE_Y, REC.z, 0.1 + last * 0.05, 0.1 + last * 0.05, 0.1); nodes.tint(i, nc, nk * e);
      if (i < REC.n - 1) {
        const n1 = S[i + 1].on, both = e * (n1 * n1 * (3 - 2 * n1)), badL = s.red > 0.5;
        links.put(i, x + REC.step / 2, NODE_Y, REC.z, Math.max((REC.step - 0.2) * both, 0.001), 0.018, 0.018);
        links.tint(i, badL ? REJ : s.ver > 0.3 ? APPROVED : GREEN, (badL ? 0.35 + 0.5 * (reduced ? 0.6 : 0.5 + 0.5 * Math.sin(t * 20 + i)) : 0.85 + s.ver * 1.6) * both);
      }
      anyVer = Math.max(anyVer, s.ver); bad = Math.max(bad, s.red);
    }
    slabs.done(); nodes.done(); links.done();
    if (firstBad >= 0) tagBad.set(recX(firstBad), NODE_Y + 0.16, REC.z);
    { let f = firstBad; if (f < 0) f = S.findIndex((x) => x.t.kh > 0); if (f < 0) f = S.findIndex((x) => x.t.sel > 0); if (f < 0) { const up = S.filter((x) => x.t.on > 0).length; f = up < REC.n ? up - 1 : 0; } focusI = f; }   // the record the narrow band follows: the first that fails, the changed one, the chosen one, the newest while replaying
    // the ring: checking, then its verdict; while the chain is verified below it reads along with it, and a broken chain stands in its light
    roomU.uRing.value.set(anyVer > 0.05 ? -t * 5.0 : scanA, Math.max(scanK * k0, anyVer * 0.8), bad > 0.5 ? -1 : verdict, Math.max(verdictK * k0, bad * 0.4));
    const hk = 1.0 + 1.6 * Math.max(scanK * k0, anyVer) + 2.0 * verdictK * k0, redK = bad > 0.5 ? Math.max(verdictK * k0, 0.5) : verdict < 0 ? verdictK * k0 : 0;
    for (const m of hoops) m.material.color.setRGB(lerp(GREEN.x, REJ.x * 0.5, redK) * hk, lerp(GREEN.y, REJ.y * 0.5, redK) * hk, lerp(GREEN.z, REJ.z * 0.5, redK) * hk);
    if (anyVer > 0.01 || (bad > 0.5 && !reduced)) moving = true;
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
    uWin: { value: new THREE.Vector4(0, 0, 1, 1) }, uWinK: { value: 0 }, uOut: { value: 0.07 }, uScrim: { value: new THREE.Vector4(0, 0, 0, 0) }, uBands: { value: new THREE.Vector4(2, 2, 2, 2) }, uTop: { value: 0.08 },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uWinK, uOut, uTop; uniform vec4 uWin, uScrim, uBands; varying vec2 vUv;
      float bandK(float lo, float hi){ return smoothstep(lo - 0.06, lo, vUv.y) * (1.0 - smoothstep(hi, hi + 0.09, vUv.y)); }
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
        // the record's band: a window; what is outside it is the same room, held back behind the page's words
        float inside = smoothstep(0.0, 0.004, vUv.y - uWin.y) * smoothstep(0.0, 0.035, uWin.w - vUv.y);   // a cut at the band's foot, a feathered shade at its head (round 2: a hard line crossed the doorway)
        c *= mix(1.0, mix(uOut * (1.0 - smoothstep(0.0, 0.22, uWin.y - vUv.y)), 1.0, inside), uWinK);   // above it the room stands back behind the heading; below it, around the instrument, it is dark
        float sc = uScrim.w > 0.5 ? max(bandK(uBands.x, uBands.y), bandK(uBands.z, uBands.w)) * 0.985 : (1.0 - smoothstep(uScrim.x, uScrim.y, vUv.x)) * uScrim.z;   // on a narrow window the quiet goes with the words (the first screen's, the ledger's heading); on a wide one it is the column left of the picture
        float wide = 1.0 - step(0.5, uScrim.w);
        c *= 1.0 - clamp(sc, 0.0, 0.92) * (1.0 - inside * uWinK) * wide;                // wide: where the words stand, the room is quieter (never inside the record's band)
        c *= 1.0 - 0.78 * smoothstep(1.0 - uTop * 2.4, 1.0 - uTop * 0.7, vUv.y) * (1.0 - uWinK);   // and under the page's own bar
        c *= uExposure * 1.2;
        c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
        c = film(c);
        c *= 1.0 - clamp(sc * mix(1.0, 0.72, wide), 0.0, mix(0.975, 0.94, wide)) * (1.0 - inside * uWinK);   // and after the tone curve, so no lamp, strip light or bloom shows through the words (all of it on a narrow window)
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * (1.0 - uWinK) * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l)));
        gl_FragColor = vec4(c, 1.0);
      }`);

  let W = 0, H = 0, CW = 1, CH = 1, quality = lowPower ? 0.5 : 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NB = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false);
    [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
    sceneRT = rt(W, H, true); bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
    devU.uRes.value.set(W, H); camera.aspect = W / H; dirty = true;
    const nav = document.querySelector('.nav'); devU.uTop.value = nav && innerHeight ? Math.min(0.14, nav.getBoundingClientRect().height / innerHeight) : 0.08;
  }
  await slice();

  // ---------------------------------------------------------------- the camera: the first screen, then square to the record
  const band = document.querySelector('.rt-band'), tags = Array.from(host.querySelectorAll('.rt-tag')), motionBtns = Array.from(document.querySelectorAll('.rt-motion'));
  const VIEW = {
    wide: { p: [-5.6, 1.6, 32.0], t: [0.0, 3.25, 0.0], f: 22, cx: 0.72, cy: 0.46 },       // a long lens, low, a little from the left: the ring whole over the record, right of the words
    tall: { p: [-3.0, 1.7, 30.0], t: [0.0, 3.25, 0.0], f: 30, cx: 0.5, cy: 0.3 },         // portrait: the picture stands over the words
    mid: { p: [10.4, 1.2, 7.6], t: [0.2, 2.35, 0.9], f: 33, cx: 0.7, cy: 0.5 },            // half way down: along the record from its newest end, the ring behind it
    midTall: { p: [8.2, 1.3, 10.5], t: [0.4, 2.3, 0.8], f: 52, cx: 0.5, cy: 0.46 },
  };
  // the first screen's picture is fitted to its words: right of them on a wide window (the record's row starts where the
  // lede ends, the ring clears the headline), over them on a narrow one (the ring under the bar, whole above the headline
  // where the window is tall enough for that). Measured from the page, so it holds at every size and font state.
  const copy = { top: 0, bottom: 0, right: 0, lede: 0, head: 0, nav: 64 }, head = document.querySelector('.tr-ledger .ch-head');
  function fit() {
    const h1 = host.querySelector('h1'), lede = host.querySelector('.lede'), nav = document.querySelector('.nav');
    if (!h1 || !CW) return;
    const rc = (el) => { const r = document.createRange(); r.selectNodeContents(el); let right = 0, top = 1e9; for (const q of r.getClientRects()) { if (q.width > 1) { right = Math.max(right, q.right); top = Math.min(top, q.top); } } return { right, top: top + scrollY }; };
    const a = rc(h1), b = lede ? rc(lede) : a, go = host.querySelector('.tr-go'); copy.top = a.top; copy.right = a.right; copy.lede = b.right; copy.nav = nav ? nav.getBoundingClientRect().height : 64;
    copy.bottom = (go || lede || h1).getBoundingClientRect().bottom + scrollY;
    copy.head = 0; if (head) for (const el of head.children) copy.head = Math.max(copy.head, rc(el).right);
    // the first screen's foot meets the ledger's heading only where the two share the window's width (narrow: both span it);
    // on a wide window the foot stands at the right, clear of the heading's column, and keeps to the window's foot
    if (foot0) { let fl = 1e9; for (const el of foot0.children) { const r = el.getBoundingClientRect(); if (r.width > 0) fl = Math.min(fl, r.left); } footClash = !(fl > copy.head + 24); }
    const RH = RING.y + RING.r1;                                                        // the picture's height: floor to the ring's top
    if (mqNarrow.matches) {
      const top = copy.nav + 14, room = Math.max(60, copy.top - 20 - top), scale = Math.max(room / (RH + 0.15), CW * 0.66 / (RING.r1 * 2)), v = VIEW.tall;
      const dist = Math.hypot(v.p[0], v.p[2]); v.f = (2 * Math.atan(CH / (2 * scale * dist)) * 180) / Math.PI; v.cx = 0.5; v.cy = (top + RING.r1 * scale) / CH;
    } else {
      const v = VIEW.wide, top = copy.nav + 54, xl = copy.lede + 56, scale = Math.max(30, Math.min((CH * 0.78 - top) / (RH + 0.1), (CW - xl) / 12.7));   // every wide window shows the whole record, newest end included (at 1024 x 768 it ran off: round 2)
      const dist = Math.hypot(v.p[0], v.p[2]); v.f = (2 * Math.atan(CH / (2 * scale * dist)) * 180) / Math.PI;
      v.cx = Math.max(xl + 5.5 * scale, copy.right + 24 + (RING.r1 + 0.1) * scale) / CW; v.cy = (top + RING.r1 * scale) / CH;
    }
    dirty = true;
  }
  const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3();
  let time = 7.9, last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false, frames = 0, slow = 0, wasOn = true;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0;
  const col = { x0: 0, pitch: 0, row: false };                    // where the instrument's first column stands, and the columns' pitch
  let bandT = 0, bandB = 0, heroB = 0, heroH = 1, panI = 0, focusI = 0, moving2 = false, inkAt = -1, footY = 1, footClash = true, free = 1;
  const ledgerEl = document.querySelector('.tr-ledger') || document.body, foot0 = host.querySelector(':scope > .rt-foot');
  function measure() {
    { const hr = host.getBoundingClientRect(); heroB = hr.bottom; heroH = Math.max(hr.height, 1); }
    if (band) { const b = band.getBoundingClientRect(); bandT = b.top; bandB = b.bottom; }
    if (track && track.children.length > 1) {
      const a = track.children[0].getBoundingClientRect(), b = track.children[1].getBoundingClientRect();
      if (a.width > 0) { col.row = Math.abs(b.top - a.top) < 4 && b.left - a.left > 30; if (col.row) { col.pitch = b.left - a.left; col.x0 = a.left + Math.min(a.width, col.pitch) / 2; } }
    }
    onScreen = heroB > 0 || (!!band && bandB > 0 && bandT < CH);
    if (band) { const bb = Math.round(bandB - heroB); if (bb !== inkAt) { inkAt = bb; ledgerEl.style.setProperty('--rt-ink', bb + 'px'); } }   // the ledger's own ink starts under the band (room-trust.css)
  }
  function scrollS() { return clamp(1 - heroB / heroH); }                                // 0: the first screen; 1: the first section (the screen and the walk after it) has left

  const tagW = [0, 0, 0], tagTxt = ['', '', ''];
  function placeTags(sv) {
    const narrow = mqNarrow.matches, k1 = sstep(0.8, 1, sv), bandOn = !!band && bandB > 60 && bandT < CH - 40;
    const kt = narrow ? 1 - sstep(0.02, 0.1, sv) : 1 - sstep(0.15, 0.3, sv);                    // on a narrow window the words scroll up over the ring: its labels leave first
    const on = [propOn * kt, rejOn * kt, firstBad >= 0 && bandOn ? k1 : 0], at = [tagProp, tagRej, tagBad];
    const txt = [propTxt, 'Rejected · logged', stateTxt];
    tags.forEach((el, i) => {
      let o = on[i];
      if (o > 0.02) {
        if (txt[i] !== tagTxt[i]) { tagTxt[i] = txt[i]; el.lastElementChild.textContent = txt[i]; tagW[i] = 0; if (i === 0) el.classList.toggle('is-ok', !!propOk); }
        tmp.copy(at[i]).project(camera);
        if (tmp.z >= 1 || Math.abs(tmp.x) > 0.99 || Math.abs(tmp.y) > 0.96) o = 0;
        else {
          if (!tagW[i]) tagW[i] = el.offsetWidth;
          const w = tagW[i], px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, pad = narrow ? 10 : 24;
          let x = px + 16, y = py - 14;
          if (i === 2) { x = clamp(px - 14, pad, Math.max(pad, CW - pad - w)); y = Math.max(py - 30, bandT + 6); }      // over the first record that fails, inside the band
          else if (x + w > CW - pad) x = px - 16 - w;
          el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    });
  }

  function render(t, sv, dt) {
    const narrow = mqNarrow.matches, idle = reduced ? 0 : 1;
    const h0 = narrow ? VIEW.tall : VIEW.wide, m = narrow ? VIEW.midTall : VIEW.mid, e = sstep(0.06, 0.94, sv);
    // the station: square to the record, each slab over its column of the instrument; where the instrument is a column, down the row
    const f1 = 17, focal = CH / (2 * Math.tan((f1 * Math.PI) / 360)), cy0 = 1.3; let scx = 0.5, scy = 0.5, kbN = 1;
    {
      // where the instrument is a row, the slabs take its columns' places; where it is a column (phones), all nine across the band
      let pitch = col.pitch, x0 = col.x0;
      if (!col.row) {
        pitch = (CW - 24) / REC.n * 0.86; x0 = (CW - REC.n * pitch) / 2 + pitch / 2;   /* a little under the full width: the Council's frieze stands clear below the band's foot */                                   // all nine, so a break shows how far it runs (round 2: four and a part stood for nine)
      }
      let scale = pitch / REC.step;
      scx = (x0 + 4 * pitch) / CW; scy = (bandB - cy0 * scale) / CH;
      if (!col.row) {
        // a phone: square to the record the whole room is a low strip across the window. While the band is still low the bench
        // waits at 0.6 of the window (round 2) and the camera stands nearer, so the room reaches up under the page's bar (at
        // the band's own distance the dark above the room was a black top third on the walk: round 3); as the band rises to
        // its place under the bar, the camera draws back to the band's distance, all nine slabs across it.
        if (!reduced) {                                                                            // reduced motion: no camera travel, the band's own view
          const capY = 0.6 * CH, dd = 6.32 * focal / Math.max(capY - copy.nav - 0.1 * CH, 1) - 9.4;   // 6.32 m: the wall's top over the bench line; 9.4 m: the wall behind the record
          const near = Math.min(scale * 4, Math.max(scale, dd > 0 ? focal / dd : scale * 4));            // the wall's top a tenth of the window under the bar
          const restT = copy.nav + 12, capT = capY + cy0 * near - (bandB - bandT);                      // the band's top at its place; where it stands when its bench meets the wait
          // while the visitor has the record in hand (a replay, a change, a break, a check) all nine stand in the band wherever it is
          const fw = S.some((x) => !x.t.on || x.t.kh || x.t.red || x.t.sel || x.t.ver) ? 0 : 1;
          free = dt > 0 ? free + (fw - free) * (1 - Math.exp(-dt * 4)) : fw; if (Math.abs(fw - free) > 0.002) moving2 = true; else free = fw;
          scale = lerp(scale, near, free * sstep(restT, Math.max(restT + 1, capT), bandT));
          kbN = 1 - free * sstep(restT, restT + 0.45 * CH, bandT);                                // the band's window comes on as it nears its place (the words have their own quiet on a narrow window): until then the room stands whole above the heading
        }
        scy = Math.min((bandB - cy0 * scale) / CH, 0.6);
      }
      const D = focal / scale;
      cp.set(0, cy0, REC.z + D); ct.set(0, cy0, REC.z);
    }
    // one move through three views: the first screen, then along the record from its newest end (half way), then square to it.
    // A curve through the middle view, so the camera never stops on the way
    const q = (a, mid, b) => { const c = 2 * mid - (a + b) / 2, k = 1 - e; return k * k * a + 2 * k * e * c + e * e * b; };
    cp.set(q(h0.p[0], m.p[0], cp.x), q(h0.p[1], m.p[1], cp.y), q(h0.p[2], m.p[2], cp.z));
    ct.set(q(h0.t[0], m.t[0], ct.x), q(h0.t[1], m.t[1], ct.y), q(h0.t[2], m.t[2], ct.z));
    camera.fov = q(h0.f, m.f, f1);
    // a breath of drift on the first screen, and the pointer leans the camera
    const wide = 1 - sstep(0.0, 0.6, e);
    cp.x += (Math.sin(t * 0.21) * 0.5 * idle + ptrSX * 1.4) * wide; cp.y += (Math.sin(t * 0.17 + 1.3) * 0.1 * idle + ptrSY * 0.3) * wide; cp.z -= wide * idle * 0.8 * Math.sin(t * 0.07);
    cp.y = Math.max(cp.y, 0.4);
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    const ea = sstep(0.06, 0.5, sv), eb = sstep(0.5, 0.93, sv), cx = lerp(lerp(h0.cx, m.cx, ea), scx, eb), cy = lerp(lerp(h0.cy, m.cy, ea), scy, eb);
    camera.setViewOffset(W, H, (0.5 - cx) * W, (0.5 - cy) * H, W, H);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uVW.value = W; G.uVH.value = H;
    if (narrow) { G.uQX.value.set(-1, -0.9); G.uQR.value.set(-1, -1); } else { const qx = lerp((copy.right + 40) / CW, -1, sstep(0.05, 0.4, sv)); G.uQX.value.set(qx, qx + 0.05); const qr = (Math.max(copy.right, copy.head) + 36) / CW; G.uQR.value.set(qr, qr + 0.04); }
    G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    G.uFocus.value = camera.position.distanceTo(ct); G.uAp.value = lerp(0.009, 0.004, e);
    G.uFogNF.value.set(lerp(30, 60, e), lerp(150, 260, e));
    // the words' quiet: left of the picture on the first screen (under it on a phone); at the record, everything but its band stands back
    const kb = sstep(0.62, 0.97, sv) * kbN;
    devU.uWin.value.set(0, band ? 1 - bandB / CH : 0, 1, band ? 1 - bandT / CH : 1); devU.uWinK.value = band ? kb : 0;
    {
      const y0 = copy.top - 4 - scrollY, y1 = copy.bottom + 16 - scrollY;                // the first screen's words, where they are now
      let h0y = 9e9, h1y = 9e9; if (head) { const r = head.getBoundingClientRect(); h0y = r.top - 8; h1y = Math.min(r.bottom + 14, band ? bandT - 2 : 9e9); }
      devU.uBands.value.set(1 - y1 / CH, 1 - y0 / CH, 1 - h1y / CH, 1 - h0y / CH); G.uQY.value.copy(devU.uBands.value);
    }
    if (narrow) devU.uScrim.value.set(0, 0, 1, 1);
    else { const xr = Math.max(copy.right, copy.head) / CW; devU.uScrim.value.set(Math.max(0.05, xr - 0.16), xr + 0.03, 0.9, 0); }                 // wide: the words' column stays quiet all the way down (first screen, then the ledger's heading)
    devU.uBloom.value = lerp(0.66, 0.5, e);
    sigU.uK.value = 0.9 * (1 - sstep(0.18, 0.4, sv));
    updateWorld(t, dt, 1 - sstep(0.2, 0.42, sv), sstep(0.55, 0.92, sv));
    develop(sv);
  }
  function develop(sv) {
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    pass(developMat, null);
    placeTags(sv);
    root.classList.toggle('rt-over', heroB > CH * 0.12);                                 // the room is behind the page's bar
    root.classList.toggle('rt-foot-on', heroB > 40 && !(band && bandT < CH - 12));       // the first screen's foot (Schematic, Pause motion) stays in the window until the band's own comes in (never two at once)
    { const y = footClash ? Math.min(0, Math.round(heroB - CH)) : 0; if (foot0 && y !== footY) { footY = y; foot0.style.transform = y ? `translateY(${y}px)` : ''; } }   // where it would meet the ledger's heading (narrow) it rides up with the room's lower edge; on a wide window it stays at the window's foot (round 2: it rode up and stood mid-frame over the slabs)
  }

  function begin() { if (started) return; started = true; host.classList.add('is-on'); }
  function setLow() { lowPower = true; time = 7.9; dirty = true; host.classList.add('is-low'); motionBtns.forEach((b) => { b.hidden = true; }); }   // nothing moves by itself any more, so there is nothing to pause
  // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
  let parked = false;
  const rouse = () => { if (parked) { parked = false; requestAnimationFrame(loop); } };
  function loop(now) {
    if (!visible) { parked = true; last = 0; return; }
    if (api.frozen || !sceneRT || host.classList.contains('is-off')) { requestAnimationFrame(loop); last = 0; return; }
    measure();
    if (!onScreen) { if (wasOn) { wasOn = false; root.classList.remove('rt-over', 'rt-foot-on'); s = sTarget = 1; render(time, 1, 0); } parked = true; last = 0; return; }   // neither the first screen nor the band: nothing is drawn, and no frame is asked for until a scroll or a resize
    requestAnimationFrame(loop);
    if (!wasOn) { wasOn = true; dirty = true; }
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    sTarget = api.hold != null ? api.hold : scrollS();
    ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3));
    if (reduced) {
      // one still for each view, crossfaded; no travel, no clock. The record still shows the instrument's state, at once.
      const want = sTarget < 0.5 ? 0 : 1; s = sTarget;
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if ((dirty || stateDirty) && !swapping) { render(time, shown, 0); dirty = false; begin(); }
      return;
    }
    const before = s; s += (sTarget - s) * (1 - Math.exp(-dt * 7)); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    const travelling = Math.abs(s - before) > 1e-5 || Math.abs(ptrSX - ptrX * ptrOn) > 0.002;
    if ((paused || lowPower) && !travelling && !dirty && !moving && !moving2 && !stateDirty) return;
    moving2 = false;
    if (!paused && !lowPower) time += dt;
    render(time, s, dt); dirty = false; begin();
    // hold the frame rate: give up resolution before smoothness
    if (dt > 0.024) slow += dt > 0.06 ? 4 : 1; else slow = Math.max(0, slow - 1);
    if (slow > 45 && api.hold == null) {
      if (quality > 0.6) { quality = Math.max(0.6, quality * 0.85); slow = 0; resize(); }
      else if (dt > 0.08 && !lowPower) setLow();                                         // at the lowest resolution and still under twelve frames a second: the room becomes a picture
    }
  }
  await slice();

  // ---------------------------------------------------------------- wiring
  const api = window.__rt = {
    hold: null, frozen: false, VIEW, get low() { return lowPower; }, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; }, get state() { return S.map((x) => [x.t.on, x.t.red, x.t.kh, x.t.sel]); },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; dirty = true; },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; measure(); stateDirty = true; render(time, s, 0); return canvas.toDataURL('image/webp', q || 0.8); },
    tick(t) { api.frozen = true; measure(); s = scrollS(); const dt = Math.max(0, Math.min(0.1, t - time)); time = t; render(time, s, dt || 0.016); begin(); },     // one exact frame (for recording)
    fps(n = 120) { return new Promise((res) => { const t0 = performance.now(); let k = 0; const f = () => { if (++k >= n) res(Math.round(n * 1000 / (performance.now() - t0))); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
  };
  resize(); measure(); fit();
  if (window.ResizeObserver) new ResizeObserver(() => { resize(); fit(); dirty = true; }).observe(stage); else addEventListener('resize', () => { resize(); fit(); dirty = true; });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); });
  addEventListener('scroll', () => { dirty = true; rouse(); }, { passive: true });
  addEventListener('resize', rouse);
  if (window.IntersectionObserver) { const seen = new IntersectionObserver(() => rouse()); seen.observe(host); if (band) seen.observe(band); }   // and a layout change that brings the first screen or the band into view
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    addEventListener('pointermove', (ev) => { ptrX = (ev.clientX / Math.max(CW, 1)) * 2 - 1; ptrY = -((ev.clientY / Math.max(CH, 1)) * 2 - 1); ptrOn = 1; }, { passive: true });
    document.documentElement.addEventListener('pointerleave', () => { ptrOn = 0; });
  }
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); root.classList.toggle('rt-calm', reduced); motionBtns.forEach((b) => { b.hidden = reduced || lowPower; }); dirty = true; if (reduced) { time = 7.9; shown = scrollS() < 0.5 ? 0 : 1; } };
  mqReduce.addEventListener('change', setReduced); setReduced(); if (lowPower) setLow();
  mqNarrow.addEventListener('change', () => { fit(); dirty = true; });
  motionBtns.forEach((b) => b.addEventListener('click', () => { paused = !paused; motionBtns.forEach((x) => { x.textContent = paused ? 'Play motion' : 'Pause motion'; x.setAttribute('aria-pressed', String(paused)); }); host.classList.toggle('is-paused', paused); dirty = true; }));
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); });
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await Promise.race([Promise.all(units), new Promise((r) => setTimeout(r, 2500))]);
  await Promise.race([fontsReady, new Promise((r) => setTimeout(r, 1200))]);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    if (renderer.extensions.has('KHR_parallel_shader_compile')) await Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]);   // without the extension three.js warns on the console and compiles in step anyway
  } catch (e) { /* the first frame compiles what is missing */ }
  try {
    const texs = new Set(); scene.traverse((o) => { const uu = o.material && o.material.uniforms; if (uu) for (const k in uu) { const v = uu[k] && uu[k].value; if (v && v.isTexture && v.image && !v.isRenderTargetTexture) texs.add(v); } if (o.material && o.material.map) texs.add(o.material.map); });
    for (const t of texs) { renderer.initTexture(t); await slice(); }
  } catch (e) { /* the first frame sends what is missing */ }
  host.classList.add('is-live'); host.classList.remove('is-off'); root.classList.remove('rt-off'); root.classList.add('rt-live');
  resize(); measure(); fit();
  requestAnimationFrame(loop);
}
