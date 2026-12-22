/* OpenEXA Trust: at the Council's doors. The first screen answers one question: what happens to an order that breaks the
   policy? Two proposals come to the doors of the Home's hall. The first breaks a cap: the doors stay shut, it turns red
   and goes down a red path to the record. The second passes: the doors part and a green path runs to the record too. Both
   paths are always drawn and both entries always lit, so any still tells it. The tablets are the page's own ledger, read
   from the markup below the first screen. trust.js loads this module after first paint; the hall, its baked light and the
   mark on the doors are the Home's files (assets/world/, tools/blender/hall.py), so a visitor from the Home has them.
   Nothing is drawn while the room is off screen or the tab is hidden. Reduced motion: one still. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-room-trust]');
const root = document.documentElement;
const asset = (p) => new URL('assets/' + p, document.baseURI).href;                 // from the site's root, wherever this script is served from
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };

const HALL = { gw: 1.15, gh: 3.7 };                                                  // the hall as tools/blender/hall.py builds it
const REC = { n: 9, z: 4.6, w: 1.08, h: 1.42, d: 0.09, step: 1.26, x0: -3.17 };        // the record: nine tablets in one row before the doors
const recX = (i) => REC.x0 + i * REC.step;
const NO = 1, YES = 4;                                                               // the entries the two paths end in: the rejection and the approval
const CHECK = [0, 1.95, 1.0];                                                        // where a proposal is held while it is checked
const STILL = 12.75, CYC = 16;                                                         // the moment of the poster; one round of the two proposals

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
const SPOT = /* glsl */`float bay(float x){ return 0.1 + 0.9 * exp(-pow(x / 8.5, 2.0)); }`;

// the one way out, and it is final: the page is the ordinary one again and the room's loop, listeners and graphics context end (stop)
let gone = false, stop = null;
const off = () => { if (gone) return; gone = true; if (host) { host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); } root.classList.remove('rt-live', 'rt-over'); root.classList.add('rt-off'); if (stop) stop(); stop = null; };
// the library's evaluation is one task; the room is then built in short slices, so the page stays responsive throughout
if (host) setTimeout(() => { boot().catch((e) => { if (window.__rtDebug) console.error(e); off(); }); }, 0);

async function boot() {
  if (host.classList.contains('is-off')) return;   // the loader already gave the page back
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.rt-stage'), canvas = host.querySelector('.rt-cv');
  if (!stage || !canvas || matchMedia('(forced-colors: active)').matches || !stage.clientWidth) return off();   // forced colours: the room is decoration, the stage is not shown
  // the room's stylesheet must be there: a canvas sized from its own container would grow the page without end
  if (getComputedStyle(canvas).position !== 'absolute' || getComputedStyle(stage).overflowX === 'visible') return off();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return off(); }
  // The deadline can fall in a build slice, with the models on the wire, or while three.js waits for its programs (warm).
  // Losing the context ends that wait; only then may the renderer forget the programs three.js asks about.
  const ac = new AbortController();
  let warm;
  const dispose = () => { const end = () => renderer.dispose(); ac.abort(); renderer.forceContextLoss(); Promise.resolve(warm).then(end, end); };
  stop = dispose;
  host.addEventListener('room:off', off, { signal: ac.signal });
  renderer.debug.checkShaderErrors = !!window.__rtDebug;        // no synchronous link-status queries in production
  await slice(); if (gone) return;
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  let reduced = mqReduce.matches;
  renderer.setPixelRatio(1);
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;      // the develop pass writes display values itself
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setClearColor(0x000000, 1);
  // a software renderer (no GPU) would draw this at a few frames a second and take the main thread to do it: there the
  // room is a picture, drawn when something changes. The same when a GPU turns out not to hold twelve frames a second.
  let lowPower = false;
  try { const gl = renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info'); lowPower = /swiftshader|llvmpipe|software|basic render/i.test(String(ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER))); } catch (e) { /* unknown: it is measured below */ }
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(30, 1.6, 0.12, 300);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(26, 120) },
    uPx: { value: 1600 }, uFocus: { value: 16 }, uAp: { value: 0.01 }, uDoor: { value: 0 }, uDeny: { value: 0 }, uHitR: { value: 0 }, uHitG: { value: 0 },
  };
  const GREEN = lin('#4FCB93'), HOT = lin('#7BE3B4'), RED = lin('#D9675D'), SHEET = lin('#FFF1D8', 1.25), PASSED = lin('#7BE3B4', 1.6), STOPPED = lin('#D9675D', 2.6);
  const u = (o) => Object.assign({}, G, o);
  let dirty = true, rouse = () => {};
  const ask = () => { dirty = true; rouse(); };   // the picture has changed: a frame is owed
  const add = (geo, mat, order = 0) => { const m = new THREE.Mesh(geo, mat); m.frustumCulled = false; m.renderOrder = order; scene.add(m); return m; };
  const VSW = /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  const glow = { blending: THREE.AdditiveBlending, depthWrite: false, transparent: true };

  // ---------------------------------------------------------------- the floor: the hall's dark stone. The light of the open doors, and of the two entries, lies on it
  const floorU = u({ tHall: { value: null }, uHall: { value: 0 }, uInk: { value: lin('#060A08') } });
  { const f = add(new THREE.PlaneGeometry(260, 260), new THREE.ShaderMaterial({ uniforms: floorU, transparent: true, depthWrite: false, vertexShader: VSW,
      fragmentShader: /* glsl */`
      uniform sampler2D tHall; uniform float uHall, uDoor, uDeny, uHitR, uHitG; uniform vec3 uCam, uInk; varying vec3 vW; ${FOG} ${HASH}
      float pool(vec2 p, float x){ return exp(-(pow((p.x - x) / 0.75, 2.0) + pow((p.y - ${(REC.z + 0.55).toFixed(2)}) / 0.8, 2.0))); }
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 sl = p / vec2(1.5, 2.0); sl.x += 0.5; vec2 id = floor(sl), jw = fwidth(sl), jd = abs(fract(sl) - 0.5);
        float jf = 1.0 - smoothstep(0.06, 0.3, max(jw.x, jw.y));
        float joint = max(smoothstep(0.494 - jw.x * 1.1, 0.5, jd.x), smoothstep(0.495 - jw.y * 1.1, 0.5, jd.y)) * jf;
        float tone = mix(1.0, 0.72 + 0.56 * h11(id.x * 7.0 + id.y * 113.0), jf);
        vec3 L = vec3(0.0); vec2 huv = vec2((p.x + 32.0) / 64.0, (30.0 - p.y) / 40.0);
        if (uHall > 0.0) L += texture2D(tHall, clamp(huv, 0.0, 1.0)).rgb * uHall; else L += vec3(1.0, 0.8, 0.55) * 0.5 * exp(-dot(p, p) / 90.0) * step(0.0, p.y);
        float dz = p.y + 5.5, dx = abs(p.x * 5.0 / max(dz, 0.1)), dw = 1.15 * uDoor;                          // what the open doors let out falls as a fan
        L += vec3(0.42, 1.0, 0.72) * step(-0.6, p.y) * smoothstep(dw + 0.03 + 0.012 * max(p.y, 0.0), dw - 0.02 - 0.012 * max(p.y, 0.0), dx) * (1.3 * exp(-max(p.y, 0.0) / 9.0) + 0.3) * smoothstep(0.0, 0.2, uDoor);
        L += vec3(1.0, 0.2, 0.15) * uDeny * 0.7 * exp(-(p.x * p.x * 0.5 + (p.y - 0.4) * (p.y - 0.4) * 0.7)) * step(-0.3, p.y);
        L += vec3(1.0, 0.26, 0.2) * pool(p, ${recX(NO).toFixed(2)}) * (0.5 + 1.6 * uHitR) + vec3(0.3, 1.0, 0.62) * pool(p, ${recX(YES).toFixed(2)}) * (0.32 + 1.3 * uHitG);
        vec3 col = uInk * 0.55 * tone + L * (0.085 * tone + joint * 0.08);
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(0.94, 0.56, pow(1.0 - ndv, 2.6)) + (tone - 1.0) * 0.16 + joint * 0.2, f = fogF(d);     // what is under the floor is its mirror image
        gl_FragColor = vec4(mix(col, uFogC, f), mix(clamp(a, 0.0, 1.0), 1.0, f));
      }` }), 1); f.rotation.x = -Math.PI / 2; }
  await slice();

  // ---------------------------------------------------------------- dust in the lamps' air
  { const n = phone ? 260 : 620, rnd = rng(99), pos = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const pts = new THREE.Points(geo, new THREE.ShaderMaterial({ uniforms: u({}), ...glow,
      vertexShader: /* glsl */`uniform float uTime, uPx, uFocus, uAp; uniform vec3 uCam; ${FOG} varying float vA, vB; varying vec3 vC;
        void main(){ vec3 box = vec3(26.0, 8.0, 22.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
          p = mod(p - vec3(13.0, 0.0, 3.0), box) + vec3(-13.0, 0.05, -1.0);
          float warm = exp(-(p.x * p.x * 0.01 + p.z * p.z * 0.02)); vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05);
          float base = 0.026 * uPx / d, coc = 2.0 * uAp * uPx * abs(d - uFocus) / (d * uFocus), size = min(base + coc, 0.03 * uPx);
          vB = clamp(coc / max(base, 0.5) * 0.7, 0.0, 1.0); vA = (0.2 + warm * 1.2) * mix((base * base) / (size * size), 1.0, 0.2) * min(1.0, size / 1.5) * (1.0 - fogF(d)) * smoothstep(2.0, 6.0, d);
          vC = mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm); gl_PointSize = max(size, 1.5); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: /* glsl */`varying float vA, vB; varying vec3 vC; void main(){ float r = length(gl_PointCoord * 2.0 - 1.0); if (r > 1.0 || vA < 0.002) discard;
          gl_FragColor = vec4(vC * mix(exp(-r * r * 7.0), smoothstep(1.0, 0.82, r) * 0.4, vB) * vA, 1.0); }` })); pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts); }
  await slice();

  // ---------------------------------------------------------------- the hall of the Execution Council (Blender: geometry + baked light; the Home's own files)
  const hallU = u({ tLM: { value: null }, uHas: { value: 0 } });
  const hallMat = (mir) => new THREE.ShaderMaterial({ uniforms: Object.assign({}, hallU, { uDim: { value: mir ? 0.42 : 1 } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`varying vec3 vW, vN; varying vec2 vUv; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uDim, uDoor, uDeny; uniform vec3 uCam; varying vec3 vW, vN; varying vec2 vUv; ${FOG} ${HASH} ${SPOT}
      void main(){
        vec3 N = normalize(vN), pw = vec3(vW.x, abs(vW.y), vW.z), lm; float dC = length(uCam - pw);
        if (uHas > 0.5) lm = texture2D(tLM, vUv).rgb; else lm = vec3(0.8, 0.5, 0.17) * bay(pw.x) * (0.12 + 0.6 * smoothstep(0.0, 4.9, pw.y)) * max(N.z, 0.15);
        if (pw.z > 0.02 && pw.y < 4.9 && dC < 16.0) lm = mix(vec3(0.80, 0.50, 0.17) * bay(pw.x) * (0.05 + mix(0.62, 0.4, step(0.5, abs(N.x))) * smoothstep(0.3, 4.7, pw.y)), lm, smoothstep(7.0, 16.0, dC));   // close to, a fin is lit by rule
        float s = pw.x * abs(N.z) + pw.z * abs(N.x) + (pw.x + pw.z) * abs(N.y);
        float brush = mix(0.5 * h11(floor(s * 70.0)) + 0.3 * h11(floor(s * 190.0)) + 0.2 * h11(floor(s * 23.0)), 0.5, clamp(fwidth(s) * 60.0 - 0.25, 0.0, 1.0));
        float sheen = pow(1.0 - abs(dot(N, normalize(uCam - pw))), 2.5);
        vec3 col = lm * 1.45 * (0.74 + 0.46 * brush) + lm * sheen * 1.6;
        float fx = abs(abs(pw.x) - 1.35 - 2.6 * floor((abs(pw.x) - 0.05) / 2.6)), arr = step(0.4, pw.z) * step(pw.y, 4.9) * step(0.5, N.z);      // a fin's arris takes the light
        col += vec3(1.0, 0.72, 0.32) * arr * smoothstep(0.03 + fwidth(pw.x), 0.0, abs(fx - 0.168)) * (0.08 + 0.42 * smoothstep(0.4, 4.7, pw.y)) * (0.2 + 0.8 * exp(-pow(pw.x / 11.0, 2.0)));
        col += vec3(0.9, 0.6, 0.24) * smoothstep(0.03 + fwidth(pw.y), 0.0, abs(pw.y - 4.92)) * step(0.4, pw.z) * (0.1 + 0.5 * exp(-pow(pw.x / 11.0, 2.0)));
        float jamb = step(abs(pw.x), 1.152) * step(pw.y, 3.71) * step(-1.41, pw.z) * step(pw.z, 0.01) * step(abs(N.z), 0.5), behind = smoothstep(-0.45, -0.62, pw.z);
        col = mix(col, lm * 0.5 + vec3(0.03, 0.022, 0.01) * (0.5 + brush) + vec3(0.05, 0.4, 0.22) * mix(uDoor, 1.0, behind) * (0.12 + 0.5 * exp(-abs(pw.z + 0.6) * 1.6)) * (0.6 + 0.6 * brush) * (0.6 + 0.4 * smoothstep(3.9, 0.0, pw.y)), jamb);
        col += (vec3(0.08, 0.5, 0.28) * uDoor + vec3(0.6, 0.09, 0.05) * uDeny) * exp(-(pow(max(abs(pw.x) - 1.15, 0.0), 2.0) * 2.2 + pow(max(pw.y - 2.2, 0.0), 2.0) * 0.5)) * step(0.0, pw.z) * 0.14 * (0.5 + brush);
        gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(dC)), 1.0);
      }` });
  const units = [];
  units.push(fetch(asset('world/hall.bin'), { signal: ac.signal }).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
    if (gone) return;
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { pos.set([f[1 + i * 5], f[2 + i * 5], f[3 + i * 5]], i * 3); uv.set([f[4 + i * 5], f[5 + i * 5]], i * 2); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.computeVertexNormals();
    add(geo, hallMat(false)); add(geo, hallMat(true)).scale.y = -1; ask();
  }).catch(off));                                                  // the hall does not arrive: no room, the page keeps its still
  const texLoader = new THREE.TextureLoader();
  const loadTex = (name, done) => new Promise((res) => texLoader.load(asset(name), (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); ask(); res(); }, undefined, () => res()));
  units.push(loadTex(phone ? 'world/hall-lm-1k.webp' : 'world/hall-lm.webp', (t) => { t.anisotropy = 4; hallU.tLM.value = t; hallU.uHas.value = 1; }));
  units.push(loadTex('world/hall-floor.webp', (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tHall.value = t; floorU.uHall.value = 1.35; }));

  // ---------------------------------------------------------------- the doors: two bronze leaves with the house's mark across them; behind them, the rooms where code executes
  const DOOR = { z: -0.55, w: HALL.gw + 0.01, slide: HALL.gw + 0.12 }, doorU = u({ tSeal: { value: null } }), leaves = [];
  units.push(new Promise((res) => { const img = new Image(); img.onload = () => { const c = document.createElement('canvas'); c.width = c.height = 512; c.getContext('2d').drawImage(img, 0, 0, 512, 512); const t = new THREE.CanvasTexture(c); t.anisotropy = 4; doorU.tSeal.value = t; ask(); res(); }; img.onerror = () => res(); img.src = asset('img/globe-mark.svg'); }));
  for (const mir of [1, -1]) for (const sd of [-1, 1]) {
    const m = add(new THREE.BoxGeometry(DOOR.w, HALL.gh, 0.1), new THREE.ShaderMaterial({ uniforms: Object.assign({}, doorU, { uSd: { value: sd }, uDim: { value: mir < 0 ? 0.42 : 1 } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`uniform float uSd; varying vec3 vW, vN, vL; void main(){ vN = normal; vL = vec3(position.x + uSd * ${(DOOR.w / 2).toFixed(3)}, position.y + ${(HALL.gh / 2).toFixed(2)}, position.z); vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform sampler2D tSeal; uniform float uDim, uDoor, uDeny; uniform vec3 uCam; varying vec3 vW, vN, vL; ${FOG} ${HASH}
        void main(){
          vec3 pw = vec3(vW.x, abs(vW.y), vW.z), V = normalize(uCam - pw); float ax = abs(vL.x), y = vL.y;
          float b = mix(0.5 * h11(floor(ax * 80.0)) + 0.5 * h11(floor(ax * 210.0)), 0.5, clamp(fwidth(ax) * 70.0 - 0.25, 0.0, 1.0));
          vec2 e = vec2(min(ax, 1.16 - ax), min(y, ${HALL.gh.toFixed(1)} - y)); float frame = 1.0 - smoothstep(0.10, 0.115, min(e.x, e.y));
          float fl = abs(fract(ax / 0.115) - 0.5) * 2.0, fw = clamp(fwidth(ax) / 0.115 * 2.0, 0.0, 1.0);
          vec2 sp = vec2(vL.x, y - 1.98) / 0.78; float sr = length(sp), disc = smoothstep(1.02, 1.0, sr), ring = smoothstep(0.035, 0.02, abs(sr - 1.0)), seal = texture2D(tSeal, sp * 0.46 + 0.5).a * disc;
          float light = 0.24 + 0.86 * exp(-pow(y - 2.3, 2.0) / 3.2);
          float rel = mix(mix(mix(0.42 + 0.75 * fl * fl, 0.72, fw), 1.0, frame), 0.5, disc);
          vec3 col = vec3(0.34, 0.21, 0.08) * light * rel * (0.7 + 0.6 * b);
          col += vec3(0.95, 0.66, 0.27) * (seal * 0.85 + ring * 0.6 + frame * 0.16 * step(ax, 1.06)) * light * (0.55 + 0.45 * pow(1.0 - abs(V.x + sp.x * 0.3), 2.0));
          float seam = exp(-ax * 34.0) + step(0.5, abs(vN.x)) * 0.9;                                          // the edges where the leaves meet: green when they part, red while they refuse
          col += seam * mix(vec3(0.10, 0.62, 0.36) * (0.5 + 1.6 * uDoor), vec3(2.6, 0.42, 0.26), uDeny);
          if (vN.z < -0.5) col = vec3(0.02, 0.12, 0.07) * rel;
          gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(length(uCam - pw))), 1.0);
        }` })); m.scale.y = mir; m.position.y = mir * HALL.gh / 2; m.position.z = DOOR.z; m.userData.sd = sd; leaves.push(m);
  }
  for (const mir of [1, -1]) { const m = add(new THREE.PlaneGeometry(9, 5), new THREE.ShaderMaterial({ uniforms: u({ uDim: { value: mir < 0 ? 0.4 : 1 } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`varying vec2 vP; void main(){ vP = position.xy + vec2(0.0, 2.5); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform float uDoor, uDim; varying vec2 vP; ${HASH}
        void main(){ float row = floor(vP.y / 0.7), xo = (vP.x + 0.6 * mod(row, 2.0)) / 1.2;                    // the boundary beyond: one wall of stone, an opening in it lit from the other side
          float joint = max(smoothstep(0.03, 0.0, abs(fract(vP.y / 0.7) - 0.5) - 0.47), 0.0), st = 0.8 + 0.4 * h11(floor(xo) * 13.0 + row * 7.0);
          vec3 c = vec3(0.022, 0.05, 0.036) * st * (1.0 - 0.3 * joint) * (0.5 + exp(-pow(vP.y - 0.6, 2.0) * 0.6) * 1.6);
          float cx = abs(abs(vP.x + 0.15) - 1.5 * step(0.75, abs(vP.x + 0.15))), in1 = smoothstep(0.37, 0.355, cx) * smoothstep(2.32, 2.3, vP.y), fr = smoothstep(0.5, 0.485, cx) * smoothstep(2.46, 2.445, vP.y) - in1;
          c = mix(c, vec3(0.36, 0.23, 0.08), fr); c = mix(c, vec3(0.16, 0.7, 0.42) * (0.5 + 0.9 * smoothstep(2.3, 0.0, vP.y)), in1);
          gl_FragColor = vec4(c * uDim * (0.25 + 0.75 * uDoor), 1.0); }` })); m.scale.y = mir; m.position.set(0, mir * 2.5, -7.5); }
  // the light that comes out between the leaves: a few veils, each the doorway seen a little further on, a little softer
  { const g = new THREE.PlaneGeometry(1, 1), N = phone ? 5 : 8; for (let i = 0; i < N; i++) { const j = i * 9 / N, z = 0.15 + j * j * 0.1, k = 1 + z * 0.075;
      const m = add(g, new THREE.ShaderMaterial({ uniforms: u({ uI: { value: Math.exp(-z / 6) }, uS: { value: 0.05 + z * 0.045 } }), ...glow,
        vertexShader: /* glsl */`varying vec2 vP; void main(){ vP = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: /* glsl */`uniform float uDoor, uI, uS; varying vec2 vP; void main(){ float x = abs(vP.x - 0.5) * 2.0, w = uDoor * 0.86; float a = smoothstep(w + uS, w - uS, x) * smoothstep(1.0, 1.0 - uS * 2.0 - 0.05, vP.y) * (0.35 + 0.65 * (1.0 - vP.y)); gl_FragColor = vec4(vec3(0.34, 1.0, 0.66) * a * uI * uDoor * ${(0.8 / N).toFixed(3)}, 1.0); }` }), 6);
      m.scale.set(HALL.gw * 2 * k * 1.16, HALL.gh * (1 + z * 0.02), 1); m.position.set(0, HALL.gh * (1 + z * 0.02) / 2, z); } }
  await slice();

  // ---------------------------------------------------------------- the inscription, and the record's entries: read from the ledger in the page
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all(['600 64px "Newsreader"', '600 64px "IBM Plex Sans"', '400 64px "IBM Plex Sans"', '500 64px "IBM Plex Mono"'].map((f) => document.fonts.load(f))).catch(() => {}) : Promise.resolve();
  const recU = u({ tRec: { value: null } });
  fontsReady.then(() => {
    if (gone) return;
    const text = 'EXECUTION COUNCIL', px = 120, ls = 0.2, cv = document.createElement('canvas'), c = cv.getContext('2d'), font = `600 ${px}px "Newsreader", Georgia, serif`;
    c.font = font; const adv = Array.from(text, (ch) => c.measureText(ch).width + px * ls), w = Math.ceil(adv.reduce((a, b) => a + b, 0) + px * 0.2), h = Math.ceil(px * 1.2); cv.width = w; cv.height = h;
    c.font = font; c.textBaseline = 'alphabetic';
    for (const [dy, col] of [[2.5, 'rgba(255,214,140,.55)'], [0, 'rgb(12,8,3)']]) { c.fillStyle = col; let x = px * 0.2; Array.from(text).forEach((ch, i) => { c.fillText(ch, x, h * 0.86 + dy); x += adv[i]; }); }
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
    add(new THREE.PlaneGeometry(0.68 * w / h, 0.68), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false }), 2).position.set(0, 5.56, 0.512); ask();
  });
  fontsReady.then(() => {
    if (gone) return;
    const w = 384, h = Math.round(w * REC.h / REC.w), cv = document.createElement('canvas'), c = cv.getContext('2d'); cv.width = w * 3; cv.height = h * 3; c.fillStyle = '#000';
    Array.from(document.querySelectorAll('[data-ledger="replay"] .lt-rec')).slice(0, REC.n).forEach((li, i) => {
      const t = (q) => { const e = li.querySelector(q); return e ? e.textContent.trim() : ''; }, x = (i % 3) * w + 32, y = Math.floor(i / 3) * h, ev = t('.lt-ev');
      c.font = '500 37px "IBM Plex Mono", monospace'; c.fillText(t('.lt-id'), x, y + 66); c.fillRect(x, y + 90, w - 64, 3);
      c.font = `600 ${ev.length > 9 ? 57 : 62}px "IBM Plex Sans", sans-serif`; c.fillText(ev.charAt(0) + ev.slice(1).toLowerCase(), x - 2, y + 168);
      c.font = '400 40px "IBM Plex Sans", sans-serif';
      let line = '', yy = y + 236; for (const word of t('.lt-sub').replace(/^council · (?!auto)/, '').replace(/ ✓/g, '\u00a0✓').replace(/ ·/g, '\u00a0·').replace(/create /, 'create\u00a0').split(/ |(?<=\w{3}-)/)) { const j = !line || line.endsWith('-') ? '' : ' '; if (line && c.measureText(line + j + word).width > w - 60) { c.fillText(line, x, yy); yy += 50; line = word; } else line += j + word; } c.fillText(line, x, yy);
      c.font = '500 33px "IBM Plex Mono", monospace'; c.fillText(t('.lt-t'), x, y + h - 36);
    });
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; recU.tRec.value = t; ask();
  });
  { const geo = new THREE.InstancedBufferGeometry(), bx = new THREE.BoxGeometry(REC.w, REC.h, REC.d); geo.index = bx.index; geo.setAttribute('position', bx.attributes.position); geo.setAttribute('normal', bx.attributes.normal);
    const at = new Float32Array(REC.n); for (let i = 0; i < REC.n; i++) at[i] = i; geo.setAttribute('aI', new THREE.InstancedBufferAttribute(at, 1)); geo.instanceCount = REC.n;
    for (const mir of [1, -1]) add(geo, new THREE.ShaderMaterial({ uniforms: Object.assign({}, recU, { uMir: { value: mir } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute float aI; uniform float uMir; varying vec3 vW, vN, vL; varying float vI; void main(){ vI = aI; vL = position; vN = normal; vW = vec3(position.x + ${REC.x0.toFixed(2)} + aI * ${REC.step.toFixed(2)}, uMir * (position.y + ${(REC.h / 2 + 0.05).toFixed(3)}), position.z + ${REC.z.toFixed(2)}); gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.0); }`,
      fragmentShader: /* glsl */`
        uniform sampler2D tRec; uniform vec3 uCam; uniform float uMir, uDoor, uHitR, uHitG; varying vec3 vW, vN, vL; varying float vI; ${FOG} ${HASH}
        void main(){
          float front = step(0.5, vN.z), i = floor(vI + 0.5); vec2 q = vec2(vL.x / ${REC.w.toFixed(2)}, vL.y / ${REC.h.toFixed(2)}) + 0.5;
          float isR = step(abs(i - ${NO.toFixed(1)}), 0.1), isG = step(abs(i - ${YES.toFixed(1)}), 0.1), hit = isR * uHitR + isG * uHitG;
          float lit = 0.62 + 0.38 * smoothstep(-0.1, 1.0, q.y), far = exp(-pow((vW.x - 0.4) / 5.2, 2.0));                                   // lamps above; the row falls away into the dark
          float brush = mix(0.66 + 0.34 * (0.6 * h11(floor(vL.x * 150.0) + i * 7.0) + 0.4 * h11(floor(vL.x * 420.0))), 0.83, clamp(fwidth(vL.x) * 90.0 - 0.3, 0.0, 1.0));
          vec3 brass = mix(vec3(0.60, 0.38, 0.13), vec3(0.86, 0.60, 0.25), smoothstep(-0.2, 1.1, q.y + (q.x - 0.5) * 0.35 + (h11(i * 3.3) - 0.5) * 0.3)) * lit * (0.3 + 0.7 * far);
          vec3 red = vec3(0.92, 0.30, 0.24) * (0.8 + 0.3 * lit) * (0.86 + 0.8 * uHitR), grn = mix(vec3(0.24, 0.62, 0.40), vec3(0.30, 0.78, 0.50), lit) * (0.84 + 0.8 * uHitG);
          vec3 col = mix(mix(brass, red, isR), grn, isG) * brush * mix(0.3, 1.0, front);
          vec2 cell = vec2((mod(i, 3.0) + q.x) / 3.0, (2.0 - floor(i / 3.0) + q.y) / 3.0);
          float ink = front * texture2D(tRec, cell).a;
          vec2 e2 = abs(q - 0.5) * 2.0; float rim = max(smoothstep(0.965, 0.985, e2.x), smoothstep(0.972, 0.99, e2.y)) * front;
          col = col * (1.0 - ink * 0.92) + rim * mix(mix(vec3(0.6, 0.44, 0.19) * lit * (0.3 + 0.7 * far), vec3(1.5, 0.5, 0.4), isR), vec3(0.4, 1.2, 0.75), isG) * 0.7;
          col += (1.0 - front) * step(0.5, vN.y) * mix(vec3(0.5, 0.35, 0.13) * far, vec3(1.0, 0.4, 0.3), isR);
          gl_FragColor = vec4(mix(col, uFogC, fogF(length(uCam - vW))) * (uMir < 0.0 ? 0.55 : 1.0), 1.0);
        }` })); }
  // the rail the tablets stand on: the chain. Green while it holds
  for (const mir of [1, -1]) { const m = add(new THREE.BoxGeometry(REC.n * REC.step + 0.6, 0.05, 0.3), new THREE.MeshBasicMaterial({ color: new THREE.Color(0.085, 0.055, 0.02) })); m.position.set(recX(4), mir * 0.025, REC.z); }
  await slice();

  // ---------------------------------------------------------------- the paths: where a proposal comes from, and the two ways it can end. Always drawn; what travels on them runs brighter
  const paths = {};
  const path = (name, pts, col, r) => {
    const cur = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p)), false, 'centripetal'), un = u({ uCol: { value: col }, uHead: { value: -1 }, uK: { value: 1 } });
    for (const mir of [1, -1]) add(new THREE.TubeGeometry(cur, 72, r, 6, false), new THREE.ShaderMaterial({ uniforms: Object.assign({}, un, { uMir: { value: mir } }), ...glow, side: THREE.DoubleSide, forceSinglePass: true,
      vertexShader: /* glsl */`uniform float uMir; varying float vS; varying vec3 vW; void main(){ vS = uv.x; vec4 w = vec4(position.x, position.y * uMir, position.z, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform vec3 uCol; uniform float uHead, uK, uMir, uTime; varying float vS; varying vec3 vW;
        void main(){ float dash = ${name === 'in' ? 'smoothstep(0.42, 0.5, abs(fract(vS * 26.0 - uTime * 0.5) - 0.5) * 2.0) * smoothstep(0.55, 0.8, vS)' : '1.0'};
          float tail = step(vS, uHead) * exp(-(uHead - vS) * 7.0) * step(0.0, uHead);
          gl_FragColor = vec4(uCol * (dash * uK * (0.62 + 0.14 * sin(vS * 30.0 - uTime * 2.2)) + tail * 2.6) * (uMir < 0.0 ? 0.07 : 1.0), 1.0); }` }), 5);
    return (paths[name] = { cur, un });
  };
  const topOf = (i) => [recX(i), REC.h + 0.07, REC.z];
  path('in', [[3.2, 7.8, 12.0], [1.9, 5.7, 7.0], [0.62, 3.5, 3.0], CHECK], lin('#F5F2EC'), 0.011);
  path('no', [CHECK, [-0.62, 2.18, 1.75], [-1.6, 2.36, 3.0], [recX(NO) - 0.05, 2.12, 4.1], topOf(NO)], RED, 0.026);
  path('yes', [CHECK, [0.55, 2.2, 1.75], [1.45, 2.4, 3.0], [recX(YES) + 0.03, 2.16, 4.1], topOf(YES)], GREEN, 0.026);
  await slice();

  // ---------------------------------------------------------------- the two proposals: sheets
  const sheets = [0, 1].map(() => { const un = u({ uCol: { value: SHEET.clone() }, uK: { value: 0 } }); const m = add(new THREE.BoxGeometry(0.46, 0.62, 0.02), new THREE.ShaderMaterial({ uniforms: un, ...glow, side: THREE.DoubleSide, forceSinglePass: true,
      vertexShader: /* glsl */`varying vec3 vN, vL; void main(){ vN = normal; vL = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform vec3 uCol; uniform float uK; varying vec3 vN, vL; ${HASH}
        void main(){ vec2 q = vL.xy / vec2(0.46, 0.62) + 0.5; float r = floor(q.y * 11.0), f = fract(q.y * 11.0), n = 0.35 + 0.5 * h11(r * 5.3 + 2.0);
          float ink = step(0.5, abs(vN.z)) * step(0.14, q.x) * step(q.x, 0.14 + (r > 8.5 ? 0.42 : n * 0.78)) * step(1.0, r) * step(r, 9.0) * step(0.5, abs(r - 8.0)) * smoothstep(0.24, 0.34, f) * smoothstep(0.74, 0.64, f);
          gl_FragColor = vec4(uCol * uK * (1.0 - 0.72 * ink), 1.0); }` }), 5); return { m, un }; });
  const scan = add(new THREE.BoxGeometry(0.62, 0.012, 0.03), new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1), ...glow }), 6);

  const tagIn = new THREE.Vector3(), P = new THREE.Vector3();
  let inOn = 0, inTxt = '';
  // One round. The first proposal (create 2,600) is over the cap; the second (create 2,000) is inside the policy.
  const FLY = 2.6, HOLD = 1.5, GO = 1.7, SECOND = 7.6;
  function updateWorld(t) {
    const a = ((t % CYC) + CYC) % CYC; let door = 0, deny = 0, hitR = 0, hitG = 0, scanK = 0; inOn = 0;
    paths.no.un.uHead.value = paths.yes.un.uHead.value = -1; paths.in.un.uK.value = 0;
    for (let i = 0; i < 2; i++) {
      const s = sheets[i], b = a - (i ? SECOND : 0.3), dec = FLY + HOLD; let k = 0, col = SHEET, size = 1;
      if (b > 0 && b < FLY) { const e = sstep(0, 1, b / FLY); paths.in.cur.getPoint(e, P); k = 1.1 * sstep(0, 0.25, b / FLY); inOn = sstep(0.42, 0.62, b / FLY); paths.in.un.uK.value = 0.5 * sstep(0, 0.3, b / FLY) * (1 - sstep(0.8, 1, b / FLY)); }
      else if (b >= FLY && b < dec) { P.set(...CHECK); k = 1.1; inOn = 1; const e = (b - FLY) / HOLD; scanK = Math.sin(Math.min(1, e * 1.15) * Math.PI); scan.position.set(CHECK[0], CHECK[1] + 0.34 - 0.68 * sstep(0.05, 0.85, e), CHECK[2] + 0.02); }
      else if (b >= dec && b < dec + 4.2) {
        const d = b - dec, go = sstep(0.55, 0.55 + GO, d);
        if (!i) {                                                                    // over the cap: the doors stay shut, the seam is red; the proposal itself goes on the record
          deny = sstep(0, 0.12, d) * (1 - sstep(1.5, 2.4, d)); col = STOPPED; paths.no.cur.getPoint(go, P); size = lerp(1, 0.5, sstep(0.7, 1, go)); k = (0.85 + 0.25 * Math.sin(d * 16) * (1 - sstep(0, 0.6, d))) * (1 - sstep(0.93, 1, go));
          paths.no.un.uHead.value = go > 0 ? go : -1; hitR = sstep(0.94, 1, go) * (1 - sstep(2.5, 4.2, d));
        } else {                                                                     // inside the policy: the doors part, it goes through to be executed, and the approval goes on the record
          door = sstep(0, 0.8, d) * (1 - sstep(2.9, 4.1, d)); col = PASSED; const e = sstep(0.3, 1.9, d); P.set(0, lerp(CHECK[1], 1.45, e), lerp(CHECK[2], -6.4, e)); k = 1.1 * (1 - sstep(0.8, 1, e));
          paths.yes.un.uHead.value = go > 0 ? go : -1; hitG = sstep(0.94, 1, go) * (1 - sstep(2.5, 4.2, d));
        }
        if (d < 0.35) inOn = 1 - sstep(0.1, 0.35, d);
      }
      s.m.position.copy(P); s.m.scale.setScalar(size); s.m.visible = k > 0.004; s.un.uCol.value.copy(col); s.un.uK.value = k;
      if (inOn > 0 && b > 0 && b < dec + 0.4) { tagIn.set(P.x, P.y + 0.42, P.z); inTxt = i ? 'Proposal: create 2,000' : 'Proposal: create 2,600'; }
    }
    scan.visible = scanK > 0.01; scan.material.color.setRGB(1.6 * scanK, 1.9 * scanK, 1.7 * scanK);
    G.uDoor.value = door; G.uDeny.value = deny * (1 - door); G.uHitR.value = hitR; G.uHitG.value = hitG;
    for (const m of leaves) m.position.x = m.userData.sd * (DOOR.w / 2 + door * DOOR.slide);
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
  const brightMat = fsMat({ tex: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`uniform sampler2D tex; uniform vec2 px; varying vec2 vUv; ${DOWN}
      void main(){ vec3 c = min(down13(tex, vUv, px), vec3(24.0)); float l = dot(c, vec3(0.2126, 0.7152, 0.0722)), s = clamp(l - 0.45, 0.0, 0.9); s = s * s / 1.8001;
        gl_FragColor = vec4(c * max(s, l - 0.9) / max(l, 1e-4), 1.0); }`);
  const downMat = fsMat({ tex: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`uniform sampler2D tex; uniform vec2 px; varying vec2 vUv; ${DOWN} void main(){ gl_FragColor = vec4(down13(tex, vUv, px), 1.0); }`);
  const upMat = fsMat({ tex: { value: null }, base: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`uniform sampler2D tex, base; uniform vec2 px; varying vec2 vUv;
      void main(){ vec3 c = texture2D(tex, vUv).rgb * 4.0;
        c += (texture2D(tex, vUv + px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv - px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv + px * vec2(0.0, 1.0)).rgb + texture2D(tex, vUv - px * vec2(0.0, 1.0)).rgb) * 2.0;
        c += texture2D(tex, vUv + px).rgb + texture2D(tex, vUv - px).rgb + texture2D(tex, vUv + px * vec2(1.0, -1.0)).rgb + texture2D(tex, vUv + px * vec2(-1.0, 1.0)).rgb;
        gl_FragColor = vec4(mix(texture2D(base, vUv).rgb, c / 16.0, 0.72), 1.0); }`);
  const devU = { tScene: { value: null }, tBloom: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uFrame: { value: 0 }, uGrain: { value: 0.018 }, uSide: { value: new THREE.Vector3(0, 0, 0) }, uFoot: { value: new THREE.Vector2(0, 0) }, uTop: { value: 0.08 }, uSharp: { value: 0 } };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom; uniform vec2 uRes, uFoot; uniform vec3 uSide; uniform float uGrain, uFrame, uTop, uSharp; varying vec2 vUv;
      vec3 rrt(vec3 v){ vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
      vec3 film(vec3 c){
        const mat3 inM = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);
        const mat3 outM = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
        return clamp(outM * rrt(inM * c), 0.0, 1.0); }
      float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
      const vec3 LW = vec3(0.2126, 0.7152, 0.0722);
      void main(){
        vec2 px = 1.0 / uRes; vec3 c = texture2D(tScene, vUv).rgb;
        { vec3 nb = min(texture2D(tScene, vUv + vec2(px.x, 0.0)).rgb, vec3(4.0)) + min(texture2D(tScene, vUv - vec2(px.x, 0.0)).rgb, vec3(4.0)) + min(texture2D(tScene, vUv + vec2(0.0, px.y)).rgb, vec3(4.0)) + min(texture2D(tScene, vUv - vec2(0.0, px.y)).rgb, vec3(4.0)); c = mix(c, nb * 0.25, 0.22); }   // the edges of thin lines
        vec3 b = texture2D(tBloom, vUv).rgb; c += b * 0.62 + dot(b, LW) * vec3(1.0, 0.3, 0.1) * 0.035;
        float side = (1.0 - smoothstep(uSide.x, uSide.y, vUv.x)) * uSide.z, foot = 1.0 - smoothstep(uFoot.x, uFoot.y, vUv.y), sc = max(side, foot);   // where the words stand the room is quiet: beside the picture on a wide window, under it on a narrow one
        c *= 1.0 - clamp(sc, 0.0, 0.985);
        c *= 1.0 - 0.82 * smoothstep(1.0 - uTop * 1.9, 1.0 - uTop * 0.8, vUv.y);                               // and under the page's own bar
        c *= 1.2; c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));
        c = film(c); c *= 1.0 - clamp(sc * 0.72, 0.0, 0.97);
        float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - 0.4 * smoothstep(0.5, 1.35, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l)));
        gl_FragColor = vec4(c, 1.0);
      }`);
  let W = 0, H = 0, CW = 1, CH = 1, quality = lowPower ? 0.6 : 1, sceneRT = null, bd = [], bu = [];
  const NB = phone ? 4 : 5;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality, w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false);
    [sceneRT, ...bd, ...bu].forEach((t) => t && t.dispose());
    sceneRT = rt(W, H, true); if (!lowPower && hdr) sceneRT.samples = phone ? 2 : 4; bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    devU.uRes.value.set(W, H); camera.aspect = W / H; ask();
  }
  await slice();

  // ---------------------------------------------------------------- the camera: before the doors, a little to the left; it leans to the record as the reader scrolls on
  const tags = Array.from(host.querySelectorAll('.rt-tag')), motionBtn = host.querySelector('.rt-motion');
  const VIEW = { wide: { p: [-3.4, 3.1, 18.6], t: [0.35, 2.55, 0], f: 30, cx: 0.7, cy: 0.5 }, tall: { p: [0, 2.9, 14.6], t: [0, 2.7, 0], f: 30, cx: 0.5, cy: 0.3 } };
  const page = { right: 0, top: 0, nav: 64 };
  function fit() {                                                                    // the picture is fitted to its words, measured from the page: it holds at every size and font state
    const h1 = host.querySelector('h1'), nav = document.querySelector('.nav'); if (!h1 || !CW) return;
    const sr = stage.getBoundingClientRect(); let right = 0; page.top = h1.getBoundingClientRect().top - sr.top; page.nav = nav ? nav.getBoundingClientRect().height : 64;
    for (const el of host.querySelectorAll('h1, .lede, .tr-go')) { const r = document.createRange(); r.selectNodeContents(el); for (const q of r.getClientRects()) if (q.width > 1) right = Math.max(right, q.right - sr.left); }
    page.right = right;
    const v = mqNarrow.matches ? VIEW.tall : VIEW.wide, dist = v.p[2] - REC.z;
    let scale;                                                                          // pixels to a metre at the record
    if (mqNarrow.matches) { const room = page.top - page.nav - 12; scale = Math.min(CW / 5.25, room / 5.0); v.cy = (page.nav + 17 + 2.1 * scale) / CH; v.cx = 0.5 - 0.02 * scale / CW; }
    else { const room = CH - page.nav - 96; scale = Math.min(room / 6.05, (CW - right - 24) / 6.75); scale = Math.max(scale, 62); v.cx = (right + 20 + 3.74 * scale) / CW; v.cy = (page.nav + 34 + 2.72 * scale + (room - 6.05 * scale) * 0.5) / CH; }
    v.f = (2 * Math.atan(CH / (2 * scale * dist)) * 180) / Math.PI; ask();
  }
  const tmp = new THREE.Vector3();
  let time = STILL, last = 0, s = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, frames = 0, slow = 0;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0;
  function scrollS() { const r = host.getBoundingClientRect(); onScreen = r.bottom > 0 && r.top < innerHeight; root.classList.toggle('rt-over', r.bottom > page.nav * 0.6); return clamp(-r.top / Math.max(r.height, 1)); }

  const tagW = [], box = []; let inShown = '';
  const tagAt = [tagIn, new THREE.Vector3(recX(NO) - 0.35, 2.3, 3.6), new THREE.Vector3(recX(YES) + 0.3, 2.34, 3.6)];
  function placeTags() {
    const narrow = mqNarrow.matches, pad = narrow ? 12 : 24, lo = narrow ? pad : page.right + 24;
    if (inOn > 0.02 && inTxt !== inShown) { inShown = inTxt; tags[0].lastElementChild.textContent = inTxt; tagW[0] = 0; }
    for (const i of [1, 2, 0]) {                                                       // the two that stay, then the proposal's: it keeps clear of them
      const el = tags[i]; if (!el) continue;
      tmp.copy(tagAt[i]).project(camera); if (!tagW[i]) tagW[i] = el.offsetWidth;
      const w = tagW[i], px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, mid = CW * (narrow ? 0.5 : VIEW.wide.cx);
      let x = i === 0 ? px - w / 2 : i === 1 ? Math.min(px - w * (narrow ? 0.5 : 0.72), mid - w - 6) : Math.max(px - w * (narrow ? 0.5 : 0.28), mid + 6), y = py - (narrow || !i ? 40 : 48), o = i ? 1 : inOn;
      x = clamp(x, lo, Math.max(lo, CW - pad - w));
      if (!i) for (const r of [box[1], box[2]]) if (r && x < r[0] + r[2] + 6 && x + w > r[0] - 6 && y > r[1] - 36) y = r[1] - 36;
      box[i] = [x, y, w]; if (tmp.z >= 1) o = 0;
      el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`; el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    }
  }
  function render(t, sv) {
    const narrow = mqNarrow.matches, v = narrow ? VIEW.tall : VIEW.wide, idle = reduced ? 0 : 1, e = narrow ? 0 : sv;
    camera.position.set(v.p[0] + Math.sin(t * 0.17) * 0.16 * idle + ptrSX * 0.5, v.p[1] + Math.sin(t * 0.13 + 1.3) * 0.05 * idle + ptrSY * 0.18 - e * 0.5, v.p[2] - e * 1.6);
    camera.fov = v.f; camera.up.set(0, 1, 0); camera.lookAt(v.t[0], v.t[1] - e * 0.7, v.t[2]);
    camera.setViewOffset(W, H, (0.5 - v.cx) * W, (0.5 - v.cy) * H, W, H); camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360)); G.uFocus.value = camera.position.z - 2;
    devU.uTop.value = clamp(page.nav / CH, 0.02, 0.14);
    if (narrow) { const y = 1 - page.top / CH; devU.uSide.value.set(0, 1, 0); devU.uFoot.value.set(y, y + 0.018); }
    else { const xr = page.right / CW; devU.uSide.value.set(xr - 0.2, xr + 0.06, 0.95); devU.uFoot.value.set(-0.02, 0.09); }
    updateWorld(t);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.uFrame.value = (frames++) % 4096; devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    pass(developMat, null); placeTags();
  }

  function controls() { if (motionBtn) motionBtn.hidden = !started || reduced || lowPower; }
  function begin() { if (started) return; started = true; host.classList.add('is-on'); placeTags(); controls(); }   // the labels have a size only now: placed again
  function setLow() { lowPower = true; time = STILL; ask(); host.classList.add('is-low'); controls(); }   // nothing moves by itself any more, so there is nothing to pause
  let parked = false;
  rouse = () => { if (parked && !gone) { parked = false; requestAnimationFrame(loop); } };
  const nap = () => { parked = true; last = 0; };   // no frame is asked for until something wakes it
  function loop(now) {
    if (gone) return;
    if (!visible || !sceneRT || api.frozen) return nap();
    const at = api.hold != null ? api.hold : scrollS();
    if (!onScreen && started) return nap();                                              // off screen: nothing is drawn, no frame is asked for
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
    const still = paused || lowPower || reduced;
    if (still) { if (!dirty) return nap(); s = reduced ? 0 : at; render(reduced ? STILL : time, s); dirty = false; begin(); requestAnimationFrame(loop); return; }
    ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3));
    s += (at - s) * (1 - Math.exp(-dt * 7)); time += dt; render(time, s); dirty = false; begin(); requestAnimationFrame(loop);
    // hold the frame rate: give up edge smoothing, then resolution, before smoothness of motion
    if (dt > 0.024) slow += dt > 0.06 ? 4 : 1; else slow = Math.max(0, slow - 1);
    if (slow > 45 && api.hold == null) { slow = 0; if (sceneRT.samples) { sceneRT.samples = 0; sceneRT.dispose(); } else if (quality > 0.6) { quality = Math.max(0.6, quality * 0.85); resize(); } else if (dt > 0.08) setLow(); }
  }
  await slice();

  // ---------------------------------------------------------------- wiring
  if (gone) return;
  const api = window.__rt = {
    hold: null, frozen: false, VIEW, STILL, fit, get low() { return lowPower; }, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; }, get door() { return G.uDoor.value; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; ask(); },
    tick(t) { api.frozen = true; time = t; s = scrollS(); render(time, s); begin(); },     // one exact frame (for recording)
  };
  // every listener ends with the room (one signal); so do the observers, what it posed on the page, and the graphics context
  const on = { signal: ac.signal }, onP = { passive: true, signal: ac.signal };
  const ro = new ResizeObserver(() => { resize(); tagW.length = 0; fit(); ask(); }), seen = new IntersectionObserver(() => rouse());
  stop = () => {
    ro.disconnect(); seen.disconnect(); tags.forEach((el) => { el.style.transform = el.style.opacity = ''; }); if (motionBtn) motionBtn.hidden = true;
    dispose(); delete window.__rt;
  };
  resize(); fit(); ro.observe(stage); seen.observe(host);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (!gone) { tagW.length = 0; fit(); } });
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, on);
  addEventListener('scroll', () => { if (paused || lowPower) ask(); else rouse(); }, onP);
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    host.addEventListener('pointermove', (ev) => { ptrX = (ev.clientX / Math.max(CW, 1)) * 2 - 1; ptrY = -((ev.clientY / Math.max(CH, 1)) * 2 - 1); ptrOn = 1; }, onP);
    host.addEventListener('pointerleave', () => { ptrOn = 0; }, on);
  }
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); controls(); ask(); };
  mqReduce.addEventListener('change', setReduced, on); setReduced(); if (lowPower) setLow();
  mqNarrow.addEventListener('change', () => { fit(); ask(); }, on);
  if (motionBtn) motionBtn.addEventListener('click', () => { paused = !paused; motionBtn.textContent = paused ? 'Play motion' : 'Pause motion'; motionBtn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); ask(); }, on);
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); }, on);
  matchMedia('(min-height: 420px)').addEventListener('change', (e) => { if (!e.matches) off(); }, on);   // too short for a stage: the stylesheet has let go, so the room does
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await units[0]; if (gone) return;   // no first frame without the hall
  await Promise.race([Promise.all(units), new Promise((r) => setTimeout(r, 2500))]);
  if (gone) return;
  await Promise.race([fontsReady, new Promise((r) => setTimeout(r, 1200))]);
  if (gone) return;
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); if (gone) return; }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); if (gone) return; }
    if (renderer.extensions.has('KHR_parallel_shader_compile')) await (warm = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));   // without the extension three.js warns on the console and compiles in step anyway
  } catch (e) { /* the first frame compiles what is missing */ }
  if (gone) return;
  try {
    const texs = new Set(); scene.traverse((o) => { const uu = o.material && o.material.uniforms; if (uu) for (const k in uu) { const v = uu[k] && uu[k].value; if (v && v.isTexture && v.image && !v.isRenderTargetTexture) texs.add(v); } if (o.material && o.material.map) texs.add(o.material.map); });
    for (const t of texs) { renderer.initTexture(t); await slice(); if (gone) return; }
  } catch (e) { /* the first frame sends what is missing */ }
  if (gone || host.classList.contains('is-off')) return off();    // the loader's twelve seconds have passed: it stays the ordinary page
  host.classList.add('is-live'); root.classList.add('rt-live');
  resize(); fit();
  requestAnimationFrame(loop);
}
