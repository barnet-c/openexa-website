/* OpenEXA Home: the night room, live. The film "Security & Authority." was drawn by a three.js world (24 summed renders
   a frame); this is the same room in one pass, with the reader's scroll as the camera. One continuous move: the first
   screen, five stations (agents propose, the Council checks, the boundary, code executes, the record), then the whole
   building from above, laid out as the Security Architecture page opens: what decides on top, what executes below.
   One proposal, P-47524, is followed all the way; the Council's doors open for what it approves and stay shut on what
   it rejects. Loaded after first paint by home.js as a module; three r181 is vendored (assets/vendor/three). The hall
   and the rooms behind it are modelled and their light baked in Blender (tools/blender/hall.py, works.py ->
   assets/world/). No frame is drawn while the stage is off screen or the tab is hidden. A reader who stops between two
   stations is carried to the nearer one, so the words on screen are always whole. Reduced motion: no camera travel and
   no clock, one still per station, crossfaded. */
import * as THREE from '../vendor/three/three.module.min.js';

const host = document.querySelector('[data-world]');
const root = document.documentElement;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = (a, b, u) => a + (b - a) * u;
const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const hash = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };

// the film's colours (kit.js)
const C = { agent: '#DDF3E6', lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512' };
// the hall, as tools/blender/hall.py builds it
const HALL = { half: 24, h: 6.2, t: 1.4, gw: 1.15, gh: 3.7, fz: 4.9 };
const ZB = -14;                        // the boundary
const LANES = [-6, -3, 0, 3, 6];       // where approved actions cross it
const MODS = 7, MOD_Z0 = -21, MOD_STEP = 5.5;
const WING = 12.5;                     // the side walls of the rooms behind the hall stand at +-WING
const REC = { x: 2.6, z0: -66, step: 1.25, n: 44 };
const SMAX = 7;                        // stations: 0 the first screen, 1-5 the story, 6 the whole building, 7 the hand-over

// the camera's line: [station, position, target, field of view]
const KEYS = [
  [0.00, [-9.0, 2.1, 66.0], [0.0, 3.3, 0.0], 19],            // the first screen: a long lens on the hall, low across the ranks
  [1.00, [-17.0, 17.0, 84.0], [0.0, 0.0, 24.0], 38],         // up and back: the whole assembly, the hall, the way to its doors
  [2.00, [-5.8, 2.0, 16.5], [0.5, 2.75, 0.0], 30],            // down to the doors
  [2.35, [0.0, 1.75, 8.0], [0.0, 1.6, -8.0], 34],            // square to them
  [2.60, [0.0, 1.6, 1.8], [0.0, 1.45, -14.0], 44],           // in their mouth
  [2.78, [-0.6, 1.5, -2.0], [0.3, 1.4, -14.0], 54],          // inside: the court between the hall and the boundary, the wall already whole
  [3.00, [-1.8, 1.35, -2.4], [0.5, 1.35, -14.0], 56],        // the boundary, whole: five openings in one wall, seen level (the picture is shifted down under the words, so its uprights stay upright)
  [3.30, [0.0, 1.5, -10.5], [0.0, 1.4, -22.0], 37],          // to the middle opening
  [3.44, [0.0, 1.5, -13.0], [0.0, 1.3, -24.0], 37],
  [3.54, [0.0, 1.5, -14.8], [0.0, 1.2, -26.0], 37],          // through it, dead straight
  [3.70, [-0.5, 1.6, -15.9], [0.7, 1.1, -24.0], 37],
  [4.00, [-1.7, 1.72, -15.7], [1.2, 1.02, -21.0], 36],       // the machine hall: one press close to, the one the followed action goes to, the rest behind it
  [4.34, [-0.45, 1.6, -20.0], [0.0, 1.2, -36.0], 40],        // then down the aisle between two lanes of them
  [4.62, [-0.35, 1.5, -46.0], [1.4, 1.1, -64.0], 34],
  [5.00, [-2.3, 1.5, -61.5], [2.6, 1.0, -74.0], 28],         // the record
  [5.45, [-9.0, 24.0, -92.0], [1.0, 0.0, -42.0], 33],        // up, turning back
  [6.00, [-1.0, 76.0, -108.0], [-1.0, 0.0, -14.0], 32],      // the whole building from above
  [7.00, [-1.0, 82.0, -113.0], [-1.0, 0.0, -18.0], 32],      // still rising while the page below comes up over it
].map((k) => ({ s: k[0], p: new THREE.Vector3(...k[1]), t: new THREE.Vector3(...k[2]), f: k[3] }));

const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
// the quiet space the words stand in: light under the text column stands down (in the scene, before the lens)
const QUIET = /* glsl */`uniform vec4 uQuiet, uQT; uniform vec2 uView; uniform float uQS; float quiet(){ vec2 n = gl_FragCoord.xy / uView * 2.0 - 1.0; return max(0.0, 1.0 - max(uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, n.x * uQS)) * mix(1.0, smoothstep(-0.3, 0.05, n.y), step(uQS, 0.0)), uQT.y * (1.0 - smoothstep(uQT.x, uQT.x + 0.18, n.x)) * smoothstep(uQT.z - 0.1, uQT.z + 0.03, n.y) * (1.0 - smoothstep(uQT.w - 0.03, uQT.w + 0.1, n.y))) - uQuiet.w * (1.0 - smoothstep(-0.62, -0.05, n.y))); }`;

// the library's evaluation is one task; the room is then built in short slices, so the page stays responsive throughout
function off() {
  host.classList.add('is-off');
  host.classList.remove('is-live', 'is-on');
  document.documentElement.classList.remove('nw-over');
  // A context can be lost partway through the story. Release the camera's poses and the hidden links.
  host.querySelectorAll('.nw-first, .nw-intro, .nw-beats > li, .nw-last, .nw-more a').forEach(el => {
    el.style.opacity = el.style.transform = ''; el.inert = false;
  });
}
if (host && !host.classList.contains('is-off')) setTimeout(() => boot().catch(off), 0);

async function boot() {
  let sliceT = performance.now();
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  const stage = host.querySelector('.nw-stage'), canvas = host.querySelector('.nw-cv');
  if (!stage || !canvas) return off();
  let renderer;
  const options = { antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false };
  const context = canvas.getContext('webgl2', options);
  if (!context) return off();
  renderer = new THREE.WebGLRenderer({ canvas, context, ...options });
  renderer.debug.checkShaderErrors = !!window.__nwDebug;        // no synchronous link-status queries in production
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');   // home.css's narrow layout: the words stand under the picture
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
  const camera = new THREE.PerspectiveCamera(28, 1.6, 0.12, 420);
  const G = {                                                   // read by every material
    uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(34, 170) },
    uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.03 }, uPtr: { value: new THREE.Vector4(0, 0, 0, 0) }, uBig: { value: 0 }, uWake: { value: 99 }, uDoor: { value: 0 }, uDeny: { value: 0 }, uAmb: { value: 0 }, uQuiet: { value: new THREE.Vector4(-0.3, 0.25, 0, 0) }, uQT: { value: new THREE.Vector4(0, 0, 0, 0) }, uQS: { value: 1 }, uView: { value: new THREE.Vector2(1, 1) },
  };
  const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), PAPER = lin(C.paper);
  const u = (o) => Object.assign({}, G, o);
  // Stills sleep until a scroll, asset or layout change needs a new view.
  let dirty = true, ready = false, pending = false;
  function wake() {
    if (ready && !pending && !host.classList.contains('is-off')) { pending = true; requestAnimationFrame(loop); }
  }
  function invalidate() { dirty = true; wake(); }

  // ---------------------------------------------------------------- the floor: dark stone, polished, in slabs; their joints and their polish show where light falls
  const floorU = u({
    tHall: { value: null }, uHall: { value: 0 }, uG: { value: GREEN }, uInk: { value: lin('#060A08') },
    uPulse: { value: new THREE.Vector4(0, 0, -1, 0) }, uRec: { value: new THREE.Vector3(REC.x, REC.z0, 0) },
  });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.ShaderMaterial({
    uniforms: floorU, transparent: true, depthWrite: false,
    vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tHall; uniform float uHall, uTime, uDoor, uDeny; uniform vec3 uCam, uG, uInk, uRec; uniform vec4 uPtr, uPulse; varying vec3 vW; ${FOG} ${HASH}
      ${QUIET}
      void main(){
        vec2 p = vW.xz; float d = length(uCam - vW);
        vec2 sl = p / vec2(1.5, 2.0); sl.x += 0.5; vec2 id = floor(sl), jw = fwidth(sl), jd = abs(fract(sl) - 0.5);
        float jf = 1.0 - smoothstep(0.06, 0.3, max(jw.x, jw.y));
        float joint = max(smoothstep(0.494 - jw.x * 1.1, 0.5, jd.x), smoothstep(0.495 - jw.y * 1.1, 0.5, jd.y)) * jf;
        float tone = mix(1.0, 0.72 + 0.56 * h11(id.x * 7.0 + id.y * 113.0), jf);                             // no two slabs are cut from the same stone
        vec3 L = vec3(0.0);
        vec2 huv = vec2((p.x + 32.0) / 64.0, (30.0 - p.y) / 40.0);
        if (uHall > 0.0) {
          if (huv.x > 0.0 && huv.x < 1.0 && huv.y > 0.0 && huv.y < 1.0) { vec2 e = min(huv, 1.0 - huv); L += texture2D(tHall, huv).rgb * uHall * smoothstep(0.0, 0.06, min(e.x, e.y)); }
        } else { L += vec3(1.0, 0.8, 0.55) * 0.5 * exp(-dot(p, p) / 90.0) * step(0.0, p.y); }
        float zb = p.y - (${ZB.toFixed(1)});                                                                // > 0: the side that decides
        float be = abs(mod(p.x, 3.0) - 1.5), wallK = step(0.5, abs(zb));                                    // the uplights stand at the bays' edges
        vec3 warm = vec3(1.0, 0.8, 0.55);
        // the hall's light along the ranks, cut into rays by the figures that stand in it
        float out1 = smoothstep(1.0, 8.0, p.y);
        if (out1 > 0.0) {
          vec2 dir = normalize(p + vec2(0.0, 3.0)); float ray = 1.0, rows = (p.y - 9.0) / 0.6, fw = fwidth(p.x) / 0.6;
          for (int k = 0; k < ${phone ? 2 : 4}; k++) { float zr = 9.0 + 0.6 * (floor(rows) - float(k)), back = (p.y - zr) / dir.y, xr = p.x - dir.x * back;
            float cx = abs(fract(xr / 0.6) - 0.5) * 0.6, stand = step(9.0, zr) * step(1.8, abs(xr));
            ray *= 1.0 - stand * (0.8 - 0.14 * float(k)) * mix(smoothstep(0.17 + 0.05 * float(k), 0.06, cx), 0.45, clamp(fw * 1.6, 0.0, 1.0)); }
          L += warm * out1 * ray * (0.5 * exp(-p.y / 26.0) + 0.14 * exp(-p.y / 90.0)) * (0.3 + 0.7 * exp(-p.x * p.x / 700.0));
        }
        // the doorway: what the open doors let out falls as a fan between their edges
        float dz = p.y + 5.5, dx = abs(p.x * 5.0 / max(dz, 0.1)), dw = 1.15 * uDoor;
        L += vec3(0.42, 1.0, 0.72) * step(-0.6, p.y) * smoothstep(dw + 0.03 + 0.012 * max(p.y, 0.0), dw - 0.02 - 0.012 * max(p.y, 0.0), dx) * (1.5 * exp(-max(p.y, 0.0) / 9.0) + 0.34 * exp(-max(p.y, 0.0) / 40.0)) * smoothstep(0.0, 0.2, uDoor);
        L += vec3(1.0, 0.2, 0.15) * uDeny * 0.7 * exp(-(p.x * p.x * 0.5 + (p.y - 0.4) * (p.y - 0.4) * 0.7)) * step(-0.3, p.y);
        L += warm * wallK * exp(-abs(p.x) / 46.0) * (0.8 * exp(-(be * be * 1.3 + pow(zb - 1.0, 2.0) * 1.6)) + 0.24 * exp(-(be * be * 1.3 + pow(zb + 1.0, 2.0) * 1.6)));
        float lane = abs(mod(p.x + 1.5, 3.0) - 1.5), inl = step(abs(p.x), 7.6);
        L += uG * inl * wallK * exp(-lane * lane * 5.0) * exp(-abs(zb) / 2.4) * 0.8;                        // green through each opening
        float rails = step(abs(p.x), 7.5) * step(p.y, ${(ZB - 0.5).toFixed(1)}) * step(-60.0, p.y);
        float mx = mod(p.x - 1.2 + 1.5, 3.0) - 1.5, mz = mod(p.y - (${MOD_Z0.toFixed(1)}) + ${(MOD_STEP / 2).toFixed(2)}, ${MOD_STEP.toFixed(1)}) - ${(MOD_STEP / 2).toFixed(2)};
        float inm = step(abs(p.x - 1.2), 7.5) * step(${(MOD_Z0 - (MODS - 1) * MOD_STEP - MOD_STEP / 2).toFixed(2)}, p.y) * step(p.y, ${(MOD_Z0 + MOD_STEP / 2).toFixed(2)});
        L += warm * inm * exp(-(mx * mx * 0.8 + mz * mz * 1.3) / 1.5) * 1.9;                                // a pool under each press
        float inside = step(p.y, -1.4) * step(abs(p.x), ${WING.toFixed(1)});
        L += warm * step(-126.2, p.y) * inside * 0.5 * exp(-pow(abs(p.x) - ${(WING - 0.7).toFixed(1)}, 2.0) * 0.9) * (0.7 + 0.3 * cos((p.y + 1.4) * 2.41661));   // the wings' washers
        L += vec3(1.0, 0.82, 0.6) * uRec.z * exp(-(pow(p.x - uRec.x, 2.0) * 0.12 + pow(p.y - uRec.y, 2.0) * 0.012)); // the record's lamp
        L += vec3(0.9, 1.0, 0.95) * uPtr.w * exp(-dot(p - uPtr.xz, p - uPtr.xz) / 14.0);                   // the pointer's
        float pr = length(p - uPulse.xy); L += vec3(1.0, 0.25, 0.2) * uPulse.w * exp(-pow((pr - uPulse.z) / 0.22, 2.0));
        vec3 col = uInk * 0.55 * tone + L * (mix(0.085, 0.13, inside) * tone + joint * mix(0.07, 0.16, inside));
        float qz = quiet(); float wr = 0.03 + fwidth(p.x) * 0.9;
        col += qz * vec3(0.95, 0.66, 0.26) * rails * exp(-pow(lane / wr, 2.0)) * (0.035 + L.r * 1.5) * min(1.0, 0.03 / wr + 0.2);   // brass rails let into the floor
        float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
        float a = mix(mix(0.95, 0.8, inside), mix(0.6, 0.46, inside), pow(1.0 - ndv, mix(3.0, 1.8, inside))) + (tone - 1.0) * 0.16 + joint * 0.2;      // what is under the floor is its mirror image; each slab holds it a little differently
        float f = fogF(d);
        gl_FragColor = vec4(mix(col, uFogC, f), mix(clamp(a, 0.0, 1.0), 1.0, f));
      }`,
  }));
  floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);

  await slice();
  // ---------------------------------------------------------------- agents: thousands in ranks, one draw (and one for the floor's image)
  const pointsVS = (body) => /* glsl */`
    uniform float uTime, uPx, uFocus, uAp, uMirror, uK, uBig, uWake, uQS; uniform vec3 uCam; uniform vec4 uPtr, uQuiet, uQT; ${FOG} ${HASH}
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
      vA *= max(0.0, 1.0 - max(uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, nq.x * uQS)) * mix(1.0, smoothstep(-0.3, 0.05, nq.y), step(uQS, 0.0)), uQT.y * (1.0 - smoothstep(uQT.x, uQT.x + 0.18, nq.x)) * smoothstep(uQT.z - 0.1, uQT.z + 0.03, nq.y) * (1.0 - smoothstep(uQT.w - 0.03, uQT.w + 0.1, nq.y))) - uQuiet.w * (1.0 - smoothstep(-0.62, -0.05, nq.y)));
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
  const pointsPair = (geo, body, uni, order) => [0, 1].map((m) => {
    const mat = new THREE.ShaderMaterial({ uniforms: u(Object.assign({ uMirror: { value: m }, uK: { value: 1 } }, uni)), vertexShader: pointsVS(body), fragmentShader: pointsFS, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = order; scene.add(pts); return pts;
  });

  const outside = [];                                           // what stands before the hall: not drawn while the camera is inside it
  const A = [];                                                 // every agent: x, z, light, phase, rate, kind
  {
    const rnd = rng(808), step = 0.6, NX = 280, NZ = 232, keep = phone ? 0.5 : 1;
    for (let j = 0; j < NZ; j++) {
      if (j % 24 >= 22) continue;
      const z = 9 + j * step, thin = 0.94 - 0.5 * sstep(60, 140, z);
      for (let i = 0; i < NX; i++) {
        const x = (i - NX / 2 + 0.5) * step, cc = Math.floor(Math.abs(x) / step);
        if (cc < 3 || (cc - 3) % 24 >= 22) continue;
        if (rnd() > thin * keep) continue;
        A.push(x + (rnd() - 0.5) * 0.05, z + (rnd() - 0.5) * 0.05, 0.42 + 2.5 * Math.pow(rnd(), 5), rnd() * 6.283, 0.5 + rnd() * 1.4, rnd());
      }
    }
  }
  await slice();
  const NA = A.length / 6;
  {
    const pos = new Float32Array(NA * 3), seed = new Float32Array(NA * 4);
    for (let i = 0; i < NA; i++) { pos[i * 3] = A[i * 6]; pos[i * 3 + 2] = A[i * 6 + 1]; seed.set([A[i * 6 + 2], A[i * 6 + 3], A[i * 6 + 4], A[i * 6 + 5]], i * 4); }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 4));
    // each one a figure as tall as a hand's reach: a dark body that takes the hall's light on its edge, and a head that is
    // lit. Close to the lens it opens into a disc; far away it is only its light
    (phone ? [0] : [0, 1]).forEach((m) => {                                                 // (their image in the floor is lost at a phone's size)
      const mat = new THREE.ShaderMaterial({ uniforms: u({ uMirror: { value: m }, uCol: { value: AGENT } }), transparent: true, depthWrite: false,
        blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
        vertexShader: /* glsl */`
        attribute vec4 aSeed; uniform float uTime, uPx, uFocus, uAp, uMirror, uBig, uWake, uQS, uAmb; uniform vec3 uCam, uCol; uniform vec4 uPtr, uQuiet, uQT; uniform vec2 uView; ${FOG} ${HASH}
        varying float vA, vB, vK, vR, vPx, vS; varying vec3 vC, vZ;
        float hush(vec2 n){ return max(0.0, 1.0 - max(uQuiet.z * (1.0 - smoothstep(uQuiet.x, uQuiet.y, n.x * uQS)) * mix(1.0, smoothstep(-0.3, 0.05, n.y), step(uQS, 0.0)), uQT.y * (1.0 - smoothstep(uQT.x, uQT.x + 0.18, n.x)) * smoothstep(uQT.z - 0.1, uQT.z + 0.03, n.y) * (1.0 - smoothstep(uQT.w - 0.03, uQT.w + 0.1, n.y))) - uQuiet.w * (1.0 - smoothstep(-0.62, -0.05, n.y))); }
        void main(){
          float tall = 0.56 + 0.1 * fract(aSeed.w * 7.31); vec3 p = position; p.y = tall * 0.5 * (uMirror > 0.5 ? -1.0 : 1.0);
          float dist = length(p.xz), front = (uWake - 0.6) * 34.0, lit = mix(0.16, 1.0, smoothstep(front + 2.0, front - 9.0, dist));     // they light up as the light from the doors reaches them
          float tw = 0.8 + 0.2 * sin(uTime * aSeed.z * 1.7 + aSeed.y * 3.1);
          vec2 dp = p.xz - uPtr.xz; float near = uPtr.w * exp(-dot(dp, dp) / 9.0);
          float wave = exp(-pow((dist - mod(uTime * 9.0, 190.0)) / 5.0, 2.0)) + 1.6 * exp(-pow((dist - front) / 7.0, 2.0)) * step(uWake, 9.0);
          vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05); gl_Position = projectionMatrix * mv;
          float base = tall * 1.06 * uPx / d, coc = 2.0 * uAp * uPx * abs(d - uFocus) / (d * uFocus) * 0.8, size = min(base + coc, 0.09 * uPx);
          if ((uMirror > 0.5 && d < 40.0) || gl_Position.w < 0.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }      // a near row's image in the floor lies under its own feet
          vPx = max(size, 1.5); float soft = coc / max(base, 0.5); vZ = vec3(size / max(base, 0.5), 2.4 / max(base, 1.5) + min(soft, 1.0) * 0.42, 0.0); vB = smoothstep(0.8, 1.7, soft); vS = smoothstep(3.0, 9.0, base);
          float q = 1.0 - fogF(d);
          vA = min(aSeed.x, mix(3.0, 1.1, step(uCam.z - 14.0, p.z))) * tw * lit * (1.0 + uBig * 0.9) * (1.0 - 0.45 * uAmb) * (1.0 + near * 4.0 + wave * 0.8) * q * mix(1.0, (base * base) / (size * size), 0.8) * min(1.0, size / 1.5) * mix(1.9, 1.0, smoothstep(2.0, 9.0, base));
          vK = q * smoothstep(1.5, 5.0, base) * (1.0 - vB) * (uMirror > 0.5 ? 0.0 : 1.0);
          vR = q * exp(-p.z / 60.0) * (0.35 + 0.65 * exp(-p.x * p.x / 700.0)) * mix(0.7, 1.0, lit) * smoothstep(4.0, 10.0, base) * (1.0 - vB) * step(p.z, uCam.z);
          if (uMirror > 0.5) { float g = clamp(1.0 - abs(normalize(uCam - p).y), 0.0, 1.0); float r = 0.03 + 0.26 * g * g; vA *= r; vR *= r; }
          vC = mix(uCol, vec3(1.0, 0.9, 0.72), step(0.93, aSeed.w) * 0.6);
          gl_PointSize = vPx; float h = hush(gl_Position.xy / gl_Position.w); vA *= h; vR *= h;
        }`,
        fragmentShader: /* glsl */`
        uniform float uMirror; varying float vA, vB, vK, vR, vPx, vS; varying vec3 vC, vZ;
        void main(){
          vec2 g = gl_PointCoord * 2.0 - 1.0; if (uMirror < 0.5) g.y = -g.y; vec2 q = g * vZ.x; float aa = vZ.y; if (vB < 0.01 && (abs(q.x) > 0.46 + aa || dot(g, g) > 1.6)) discard;      // out of focus a figure keeps its size and its body: only its edges go soft
          vec2 hq = q - vec2(0.0, 0.60); float hd = length(hq) - 0.19;
          float w = mix(0.17, 0.4, smoothstep(-1.0, 0.12, q.y)) * sqrt(max(0.0, 1.0 - pow(max((q.y - 0.02) / 0.36, 0.0), 2.0))), bd = max(abs(q.x) - w, -1.0 - q.y);
          float body = smoothstep(aa, -aa, bd) * smoothstep(0.38 + aa, 0.38 - aa, q.y), head = smoothstep(aa, -aa, hd), cov = max(body, head);
          float ed = smoothstep(-0.34 - aa, 0.0, bd), edge = ed * ed * ed * body * smoothstep(-1.0, 0.36, q.y);
          float glow = exp(-dot(hq, hq) * 10.0), core = exp(-dot(hq, hq) * 70.0), r = length(g), halo = smoothstep(-0.15 - aa, 0.0, hd) * head * smoothstep(-0.12, 0.16, hq.y);
          vec3 sharp = vec3(1.0, 0.66, 0.26) * (edge * 1.25 + halo * 1.7) * vR + vC * vA * mix(0.6 * smoothstep(1.0, 0.3, r), core * 1.5 + head * 0.09 + glow * 0.18 + body * 0.02, vS);
          float disc = smoothstep(1.0, 0.84, r) * (0.5 + 0.35 * r * r);
          vec3 c = mix(sharp, vC * vA * disc, vB); float a = cov * vK;
          if (a + max(c.r, max(c.g, c.b)) < 0.003) discard;
          gl_FragColor = vec4(c, a);
        }` });
      const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 4; scene.add(pts); outside.push(pts);
    });
  }
  await slice();

  // proposals: light leaving agents for the gate, each with a short tail
  const NP = phone ? 320 : 640, TAIL = 14; let props = [];
  {
    const rnd = rng(4242), from = new Float32Array(NP * TAIL * 3), sd = new Float32Array(NP * TAIL * 4);
    for (let i = 0; i < NP; i++) {
      let a; do { a = Math.floor(rnd() * NA); } while (A[a * 6 + 1] > 74 || Math.abs(A[a * 6]) > 52);
      const ph = rnd(), sp = 0.045 + rnd() * 0.04, lift = rnd();
      for (let k = 0; k < TAIL; k++) { const o = (i * TAIL + k); from.set([A[a * 6], 0.36, A[a * 6 + 1]], o * 3); sd.set([ph, sp, lift, k], o * 4); }
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(from, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(sd, 4));
    props = pointsPair(geo, /* glsl */`
      attribute vec4 aSeed; uniform vec3 uCol;
      void main(){
        float ph = fract(uTime * aSeed.y + aSeed.x) - aSeed.w * 0.0013;
        float uu = clamp(ph, 0.0, 1.0); float e = uu * uu * (3.0 - 2.0 * uu);
        vec3 P0 = position, P2 = vec3((aSeed.z - 0.5) * 0.5, 1.25, 7.0);
        vec3 P1 = vec3(P0.x * 0.42, 2.4 + aSeed.z * 5.5 + P0.z * 0.07, max(P0.z * 0.6, 9.0));
        vec3 p = mix(mix(P0, P1, e), mix(P1, P2, e), e);
        float a = smoothstep(0.0, 0.06, ph) * (1.0 - smoothstep(0.8, 0.99, ph)) * (1.0 - aSeed.w * 0.07);
        a *= smoothstep(14.0, 34.0, length(uCam - p)); finish(p, (0.07 - aSeed.w * 0.003) * (1.0 + uBig * 1.4), 0.9 * a * (1.0 + uBig * 1.6), uCol);
      }`, { uCol: { value: lin('#FFF1D8') } }, 5);
  }
  await slice();
  // dust in the lamps' air, always around the camera
  {
    const n = phone ? 500 : 1100, rnd = rng(99), pos = new Float32Array(n * 3);
    for (let i = 0; i < n * 3; i++) pos[i] = rnd();
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const mat = new THREE.ShaderMaterial({ uniforms: u({ uMirror: { value: 0 }, uK: { value: 1 } }), vertexShader: pointsVS(/* glsl */`
      void main(){
        vec3 box = vec3(44.0, 9.0, 44.0); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.6; p.y += uTime * 0.02;
        p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05;
        float warm = exp(-(p.x * p.x * 0.004 + p.z * p.z * 0.02));                         // dust shows where the hall's lamps are
        finish(p, 0.03, 0.22 + warm * 1.4, mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm));
      }`), fragmentShader: pointsFS, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts);
  }

  await slice();
  // ---------------------------------------------------------------- the hall of the Execution Council (Blender: geometry + baked light)
  const hallU = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: 1.45 } });
  const hallMat = (mirror) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, hallU, { uDim: { value: mirror ? 0.42 : 1 } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`varying vec3 vW, vN; varying vec2 vUv; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uDim, uDoor, uDeny, uAmb; uniform vec3 uCam; varying vec3 vW, vN; varying vec2 vUv; ${FOG} ${HASH}
      void main(){
        vec3 N = normalize(vN); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm;
        if (uHas > 0.5) lm = texture2D(tLM, vUv).rgb;
        else { float f = 0.1 + 0.9 * exp(-pow(pw.x / 8.5, 2.0)); lm = vec3(0.8, 0.5, 0.17) * f * (0.12 + 0.6 * smoothstep(0.0, 4.9, pw.y)) * max(N.z, 0.15); }
        float dC = length(uCam - pw);
        if (pw.z > 0.02 && pw.y < 4.9 && dC < 16.0) { float f = 0.1 + 0.9 * exp(-pow(pw.x / 8.5, 2.0)); lm = mix(vec3(0.80, 0.50, 0.17) * f * (0.05 + mix(0.62, 0.4, step(0.5, abs(N.x))) * smoothstep(0.3, 4.7, pw.y)), lm, smoothstep(7.0, 16.0, dC)); }   // close to, a fin is lit by rule: its patch of the bake is too small for the look
        float s = pw.x * abs(N.z) + pw.z * abs(N.x) + (pw.x + pw.z) * abs(N.y);
        float brush = 0.5 * h11(floor(s * 70.0)) + 0.3 * h11(floor(s * 190.0)) + 0.2 * h11(floor(s * 23.0));       // brushed along the upright
        brush = mix(brush, 0.5, clamp(fwidth(s) * 60.0 - 0.25, 0.0, 1.0));
        vec3 V = normalize(uCam - pw); float ndv = abs(dot(N, V));
        float sheen = pow(1.0 - ndv, 2.5);
        vec3 col = lm * uGain * (0.74 + 0.46 * brush) + lm * sheen * 1.6;
        // a fin's arris takes the light: a fine bright line down each edge
        float fx = abs(abs(pw.x) - 1.35 - 2.6 * floor((abs(pw.x) - 0.05) / 2.6)), arr = step(0.4, pw.z) * step(pw.y, 4.9) * step(0.5, N.z);
        col += vec3(1.0, 0.72, 0.32) * arr * smoothstep(0.03 + fwidth(pw.x), 0.0, abs(fx - 0.168)) * (0.08 + 0.42 * smoothstep(0.4, 4.7, pw.y)) * (0.2 + 0.8 * exp(-pow(pw.x / 11.0, 2.0)));
        col += vec3(0.9, 0.6, 0.24) * smoothstep(0.03 + fwidth(pw.y), 0.0, abs(pw.y - 4.92)) * step(0.4, pw.z) * (0.1 + 0.5 * exp(-pow(pw.x / 11.0, 2.0)));   // and the frieze's lower edge
        // the doorway's own depth: dark bronze while the doors are shut, green light on it when they open
        float jamb = step(abs(pw.x), 1.152) * step(pw.y, 3.71) * step(-1.41, pw.z) * step(pw.z, 0.01) * step(abs(N.z), 0.5);
        float behind = smoothstep(-0.45, -0.62, pw.z);
        col = mix(col, lm * 0.5 + vec3(0.03, 0.022, 0.01) * (0.5 + brush) + vec3(0.05, 0.4, 0.22) * mix(uDoor, 1.0, behind) * (0.12 + 0.5 * exp(-abs(pw.z + 0.6) * 1.6)) * (0.6 + 0.6 * brush) * (0.6 + 0.4 * smoothstep(3.9, 0.0, pw.y)) * (0.12 + 0.88 * smoothstep(1.2, 7.5, dC)), jamb);
        col += (vec3(0.08, 0.5, 0.28) * uDoor + vec3(0.6, 0.09, 0.05) * uDeny) * exp(-(pow(max(abs(pw.x) - 1.15, 0.0), 2.0) * 2.2 + pow(max(pw.y - 2.2, 0.0), 2.0) * 0.5)) * step(0.0, pw.z) * 0.14 * smoothstep(2.0, 9.0, dC) * (0.5 + brush);
        col += uAmb * (vec3(0.05, 0.036, 0.016) + vec3(0.12, 0.085, 0.03) * abs(N.y));                                                          // from above, the roof is not a hole
        col *= 0.14 + 0.86 * smoothstep(0.5, 3.0, dC);
        float d = length(uCam - pw);
        gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(d)), 1.0);
      }`,
  });
  const hallGroup = new THREE.Group(); scene.add(hallGroup);
  fetch(new URL('../world/hall.bin', import.meta.url)).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) { pos.set([f[1 + i * 5], f[2 + i * 5], f[3 + i * 5]], i * 3); uv.set([f[4 + i * 5], f[5 + i * 5]], i * 2); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.computeVertexNormals();
    const a = new THREE.Mesh(geo, hallMat(false)), b = new THREE.Mesh(geo, hallMat(true)); b.scale.y = -1;
    a.frustumCulled = b.frustumCulled = false; hallGroup.add(a, b); invalidate();
  }).catch(() => {});
  const texLoader = new THREE.TextureLoader();
  const loadTex = (name, done) => texLoader.load(new URL('../world/' + name, import.meta.url).href, (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); invalidate(); });
  loadTex(phone ? 'hall-lm-1k.webp' : 'hall-lm.webp', (t) => { t.anisotropy = 4; hallU.tLM.value = t; hallU.uHas.value = 1; });
  loadTex('hall-floor.webp', (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tHall.value = t; floorU.uHall.value = 1.35; });

  const hazeU = u({ uK: { value: 0 } });
  { const hz = new THREE.Mesh(new THREE.PlaneGeometry(120, 30), new THREE.ShaderMaterial({ uniforms: hazeU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform float uK, uTime; varying vec3 vP; ${QUIET}
        void main(){ float x = vP.x, y = vP.y + 12.0; float a = exp(-x * x / 420.0) * exp(-pow(max(y - 2.5, 0.0), 2.0) / 60.0) * smoothstep(0.0, 2.2, y);
          a += 0.5 * exp(-x * x / 60.0) * exp(-pow(y - 3.0, 2.0) / 9.0);
          a *= 0.9 + 0.1 * sin(uTime * 0.23 + x * 0.21);
          gl_FragColor = vec4(vec3(1.0, 0.72, 0.38) * a * uK * (0.4 + 0.6 * quiet()), 1.0); }` }));
    hz.position.set(0, 12, 1.2); hz.renderOrder = 7; scene.add(hz); }
  // light that is a thing: strips, veils, prints. All additive; `mirror` adds its image in the floor.
  const glowMat = (color, k, extra = {}) => new THREE.MeshBasicMaterial(Object.assign({ color: new THREE.Color(color.x * k, color.y * k, color.z * k), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, forceSinglePass: true }, extra));
  const strip = (a, b, w, h, color, k, mirror = true) => {
    const g = new THREE.BoxGeometry(Math.abs(b[0] - a[0]) || w, Math.abs(b[1] - a[1]) || h, Math.abs(b[2] - a[2]) || w);
    const mat = glowMat(color, k), m = new THREE.Mesh(g, mat); m.position.set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2); m.renderOrder = 3; scene.add(m);
    if (mirror) { const mm = new THREE.Mesh(g, glowMat(color, k * 0.07)); mm.position.copy(m.position); mm.position.y *= -1; mm.renderOrder = 3; scene.add(mm); }
    return m;
  };
  // the Council's doors: two bronze leaves in the depth of the wall. What the Council approves parts them; on what it
  // rejects they stay shut, and the seam between them is lit red. The seal across both is the mark of the house
  const DOOR = { z: -0.55, w: HALL.gw + 0.01, slide: HALL.gw + 0.12 };
  const doorU = u({ tSeal: { value: null } }), leaves = [];
  { const img = new Image(); img.onload = () => { const c = document.createElement('canvas'); c.width = c.height = 512; c.getContext('2d').drawImage(img, 0, 0, 512, 512); const t = new THREE.CanvasTexture(c); t.anisotropy = 4; doorU.tSeal.value = t; invalidate(); }; img.src = new URL('../img/globe-mark.svg', import.meta.url).href; }
  for (const mir of [1, -1]) for (const sd of [-1, 1]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(DOOR.w, HALL.gh, 0.1), new THREE.ShaderMaterial({ uniforms: Object.assign({}, doorU, { uSd: { value: sd }, uDim: { value: mir < 0 ? 0.42 : 1 } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`uniform float uSd; varying vec3 vW, vN, vL; void main(){ vN = normal; vL = vec3(position.x + uSd * ${(DOOR.w / 2).toFixed(3)}, position.y + ${(HALL.gh / 2).toFixed(2)}, position.z); vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform sampler2D tSeal; uniform float uSd, uDim, uDoor, uDeny; uniform vec3 uCam; varying vec3 vW, vN, vL; ${FOG} ${HASH}
        void main(){
          vec3 pw = vec3(vW.x, abs(vW.y), vW.z); vec3 V = normalize(uCam - pw); float ax = abs(vL.x), y = vL.y;
          float b = mix(0.5 * h11(floor(ax * 80.0)) + 0.5 * h11(floor(ax * 210.0)), 0.5, clamp(fwidth(ax) * 70.0 - 0.25, 0.0, 1.0));
          // a frame, a field of upright flutes, and the seal in the middle of both leaves
          vec2 e = vec2(min(ax - 0.0, 1.16 - ax), min(y, ${HALL.gh.toFixed(1)} - y)); float frame = 1.0 - smoothstep(0.10, 0.115, min(e.x, e.y));
          float fl = abs(fract(ax / 0.115) - 0.5) * 2.0, fw = clamp(fwidth(ax) / 0.115 * 2.0, 0.0, 1.0);
          vec2 sp = vec2(vL.x, y - 1.98) / 0.78; float sr = length(sp), disc = smoothstep(1.02, 1.0, sr), ring = smoothstep(0.035, 0.02, abs(sr - 1.0));
          float seal = texture2D(tSeal, sp * 0.46 + 0.5).a * disc;
          float light = 0.2 + 0.8 * exp(-pow(y - 2.3, 2.0) / 3.2);                                          // the wall's lamps, thrown back by the floor
          vec3 bronze = vec3(0.30, 0.185, 0.07);
          float rel = mix(mix(0.42 + 0.75 * fl * fl, 0.72, fw), 1.0, frame); rel = mix(rel, 0.5, disc);
          vec3 col = bronze * light * rel * (0.7 + 0.6 * b);
          col += vec3(0.95, 0.66, 0.27) * (seal * 0.85 + ring * 0.6 + frame * 0.16 * step(ax, 1.06)) * light * (0.55 + 0.45 * pow(1.0 - abs(V.x + sp.x * 0.3), 2.0));
          col += vec3(1.0, 0.7, 0.32) * pow(max(0.0, 1.0 - abs(V.x * 1.3 - (ax - 0.6) * 0.25) * 2.4), 6.0) * 0.12 * (0.5 + b);
          float seam = exp(-ax * 34.0) + step(0.5, abs(vN.x)) * 0.9;                                          // the edges where the leaves meet
          col += seam * mix(vec3(0.10, 0.62, 0.36) * (0.5 + 1.6 * uDoor), vec3(2.6, 0.42, 0.26), uDeny);
          if (vN.z < -0.5) col = vec3(0.02, 0.12, 0.07) * rel + vec3(0.03, 0.02, 0.008);
          col *= 0.15 + 0.85 * smoothstep(0.6, 3.5, length(uCam - pw));
          gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(length(uCam - pw))), 1.0);
        }` }));
    m.scale.y = mir; m.position.y = mir * HALL.gh / 2; m.position.z = DOOR.z; m.userData.sd = sd; scene.add(m); leaves.push(m);
  }
  // the light that comes out between them: a few veils, each the doorway seen a little further on, a little softer
  const shaftU = u({ uShaft: { value: 1 } });
  { const g = new THREE.PlaneGeometry(1, 1); const N = phone ? 6 : 10; for (let i = 0; i < N; i++) { const j = i * 10 / N, z = 0.15 + j * j * 0.16, k = 1 + z * 0.075, mm = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: Object.assign({}, shaftU, { uI: { value: Math.exp(-z / 6) }, uS: { value: 0.05 + z * 0.045 } }), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
      vertexShader: /* glsl */`varying vec2 vP; void main(){ vP = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform float uDoor, uI, uS, uShaft; varying vec2 vP; void main(){ float x = abs(vP.x - 0.5) * 2.0, w = uDoor * 0.86; float a = smoothstep(w + uS, w - uS, x) * smoothstep(1.0, 1.0 - uS * 2.0 - 0.05, vP.y) * (0.35 + 0.65 * (1.0 - vP.y)); gl_FragColor = vec4(vec3(0.34, 1.0, 0.66) * a * uI * uDoor * uShaft * ${(0.85 / N).toFixed(3)}, 1.0); }` }));
      mm.scale.set(HALL.gw * 2 * k * 1.16, HALL.gh * (1 + z * 0.02), 1); mm.position.set(0, HALL.gh * (1 + z * 0.02) / 2, z); mm.renderOrder = 6; scene.add(mm); } }
  // the threshold: a line that reads each proposal as it comes
  const scan = strip([-HALL.gw + 0.05, 0.02, 0.2], [HALL.gw - 0.05, 0.02, 0.2], 0.03, 0.012, HOT, 1.6, false);
  await slice();
  // ---------------------------------------------------------------- the rooms behind the hall (Blender: tools/blender/works.py)
  // four baked pieces of one building, each drawn many times: the boundary's bays (stone, a brass-cased opening per
  // lane), the wings' bays (the hall's own wall, turned along the rooms), the machines of the execution hall
  const worksU = u({ tLM: { value: null }, uHas: { value: 0 }, uG: { value: GREEN } });
  const worksMat = (mir, gain, lampK) => new THREE.ShaderMaterial({
    uniforms: Object.assign({}, worksU, { uMir: { value: mir }, uGain: { value: gain }, uLampK: { value: lampK || 0 } }), side: THREE.DoubleSide,
    vertexShader: /* glsl */`attribute float aMat; attribute vec4 aCol; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat; varying vec4 vCol;
      void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vCol = aCol; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: /* glsl */`
      uniform sampler2D tLM; uniform float uHas, uGain, uMir, uLampK, uAmb; uniform vec3 uCam, uG; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat; varying vec4 vCol; ${FOG} ${HASH} ${QUIET}
      void main(){
        if (vW.y * uMir < 0.0) discard;
        vec3 N = normalize(vN), Nl = abs(normalize(vNl)); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
        vec3 lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * uGain : vec3(0.0);
        float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by an opening's green
        lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.3, 1.5), gl);                                  // green, never white: an opening is a colour, not a glare
        float s = vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y;
        float brush = 0.5 * h11(floor(s * 90.0)) + 0.3 * h11(floor(s * 260.0)) + 0.2 * h11(floor(s * 31.0));
        brush = mix(brush, 0.5, smoothstep(0.25, 0.9, fwidth(s) * 90.0));
        vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
        vec3 col;
        if (vMat < 1.5) { col = lm * (0.62 + 0.62 * brush + sheen * 1.1);
          if (uLampK > 0.0 && Nl.y > 0.5) { vec3 Lp = vec3(vW.x - vL.x, 1.6, vW.z - vL.z + 0.12); vec3 Hh = normalize(normalize(Lp - pw) + V); col += vec3(1.0, 0.84, 0.6) * uLampK * (0.5 + brush) * pow(max(Hh.y, 0.0), 160.0) * step(vL.y, 0.6); } }   // brass, brushed along the upright; a plate under its lamp
        else if (vMat < 2.5) {                                                                              // stone, in courses
          float row = floor(vL.y / 0.875), jy = (0.5 - abs(fract(vL.y / 0.875) - 0.5)) * 0.875;
          float xo = (vL.x + 0.75 * mod(row, 2.0)) / 1.5, jx = (0.5 - abs(fract(xo) - 0.5)) * 1.5;
          float joint = max(1.0 - smoothstep(0.004, 0.008 + fwidth(vL.y) * 1.5, jy), (1.0 - smoothstep(0.004, 0.008 + fwidth(vL.x) * 1.5, jx)) * Nl.z);
          float grain = 0.86 + 0.28 * h11(floor(vL.y * 210.0) + floor(xo) * 37.0 + row * 11.0);
          col = lm * vec3(0.33, 0.27, 0.215) * grain * (1.0 - 0.45 * joint) + lm * sheen * 0.3;
        } else if (vMat < 3.5) col = lm * vec3(0.3, 0.33, 0.31) * (0.72 + 0.56 * h11(floor(vL.y * 320.0))) + lm * sheen * 0.8 + vec3(0.010, 0.012, 0.010) + sheen * vec3(0.05, 0.036, 0.018);   // dark machined metal
        else col = lm * 0.6;
        col += vCol.rgb * vCol.a * 0.22 * step(vMat, 0.5) * (0.35 + 0.65 * smoothstep(-0.5, 0.5, vL.z)) * step(0.45, vL.y) * mix(1.0, 0.35, step(0.7, vL.y));   // a press that runs: its signal on the plate and up its columns
        col += uAmb * vec3(0.05, 0.036, 0.018) * (0.35 + 1.6 * Nl.y) * (0.6 + 0.8 * brush) * (vMat < 1.5 ? 3.2 : 1.0);
        col *= (0.04 + 0.96 * smoothstep(1.3, 7.0, length(uCam - pw))) * (0.2 + 0.8 * quiet());                                        // what the camera brushes past stands back: no glare in an opening
        gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
      }`,
  });
  const PADT = 16 / 1024;                                         // works_atlas.py: each tile keeps a border
  const unit = (name, tile, mats, gain, col, lampK) => fetch(new URL('../world/' + name + '.bin', import.meta.url)).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
    const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
    for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([(tile[0] + PADT + f[o + 3] * (1 - 2 * PADT)) / 2, (tile[1] + PADT + f[o + 4] * (1 - 2 * PADT)) / 2], i * 2); mt[i] = f[o + 5]; }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
    geo.setAttribute('aCol', col || new THREE.InstancedBufferAttribute(new Float32Array(mats.length * 4), 4));
    const a = new THREE.InstancedMesh(geo, worksMat(1, gain, lampK), mats.length), b = new THREE.InstancedMesh(geo, worksMat(-1, gain, lampK), mats.length);
    mats.forEach((m, i) => a.setMatrixAt(i, m)); b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; scene.add(a, b); invalidate();
  }).catch(() => {});
  await slice();
  const units = [];                                              // the pieces are small files: the first frame waits for them (a moment at most), so their program is compiled with the rest, off the main thread
  const T4 = (x, z, ry = 0) => new THREE.Matrix4().makeRotationY(ry).setPosition(x, 0, z);
  const modAt = (l, m) => [LANES[l] + 1.2, MOD_Z0 - m * MOD_STEP];
  const NM = LANES.length * MODS, modCol = new THREE.InstancedBufferAttribute(new Float32Array(NM * 4), 4);
  {
    const bays = []; for (let k = -19; k <= 19; k++) if (Math.abs(k) > 2) bays.push(T4(k * 3, ZB));
    const wings = []; for (const sd of [-1, 1]) for (let k = 0; k < 48; k++) wings.push(T4(sd * WING, -2.7 - k * 2.6, -sd * Math.PI / 2));
    const ms = []; for (let l = 0; l < LANES.length; l++) for (let m = 0; m < MODS; m++) { const p = modAt(l, m); ms.push(T4(p[0], p[1])); }
    const E = 3.6;                                                // one exposure for the four bakes (each is normalised to itself: works.py prints its reference)
    units.push(unit('portal', [0, 0], LANES.map((x) => T4(x, ZB)), 2.991 * E), unit('solid', [1, 0], bays, 0.3094 * E),
      unit('wing', [0, 1], wings, 0.6952 * 1.0), unit('module', [1, 1], ms, 1.2, modCol, 0.9));
  }
  loadTex(phone ? 'works-lm-1k.webp' : 'works-lm.webp', (t) => { t.anisotropy = 4; worksU.tLM.value = t; worksU.uHas.value = 1; });
  // each opening is lit green from inside its jambs

  await slice();
  // ---------------------------------------------------------------- the inscription over the doors: cut into the frieze in the house's own serif
  const fontsReady = (document.fonts && document.fonts.load) ? Promise.all(['500 64px "IBM Plex Mono"', '400 64px "IBM Plex Mono"', '600 64px "Newsreader"'].map((f) => document.fonts.load(f))).catch(() => {}) : Promise.resolve();
  fontsReady.then(() => {
    const text = 'EXECUTION COUNCIL', px = 120, ls = 0.2, cv = document.createElement('canvas'), c = cv.getContext('2d'), font = `600 ${px}px "Newsreader", Georgia, serif`;
    c.font = font; const adv = Array.from(text, (ch) => c.measureText(ch).width + px * ls), w = Math.ceil(adv.reduce((a, b) => a + b, 0) + px * 0.2), h = Math.ceil(px * 1.2); cv.width = w; cv.height = h;
    c.font = font; c.textBaseline = 'alphabetic';
    for (const [dy, col] of [[2.5, 'rgba(255,214,140,.55)'], [0, 'rgb(12,8,3)']]) { c.fillStyle = col; let x = px * 0.2; Array.from(text).forEach((ch, i) => { c.fillText(ch, x, h * 0.86 + dy); x += adv[i]; }); }
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.68 * w / h, 0.68), new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false }));
    m.position.set(0, 5.56, 0.512); m.renderOrder = 2; scene.add(m); invalidate();
  });

  await slice();
  // ---------------------------------------------------------------- boxes by the hundred: slips, modules, records (one draw each, and its image)
  const boxVS = /* glsl */`attribute vec4 aCol; attribute vec4 aAux; varying vec3 vW, vN, vL; varying vec4 vCol, vAux;
    void main(){ vL = position; vN = normal; vCol = aCol; vAux = aAux; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
  const boxFS = (kind) => /* glsl */`
    uniform vec3 uCam, uG, uLamp; uniform float uMir, uTime, uSheet, uAmb; uniform sampler2D tRec; varying vec3 vW, vN, vL; varying vec4 vCol, vAux; ${FOG} ${HASH} ${QUIET}
    void main(){
      if (vW.y * uMir < 0.0) discard;
      vec3 col = vec3(0.0); float top = step(0.5, vN.y);
      ${kind === 0 ? `col = vCol.rgb * vCol.a * (0.04 + 0.96 * smoothstep(2.4, 7.5, length(uCam - vW))) * quiet();
        if (vAux.x > 0.5) { vec2 q = vL.xy + 0.5; float r = floor(q.y * 11.0), f = fract(q.y * 11.0), n = 0.35 + 0.5 * h11(r * 5.3 + vAux.y);       // a proposal is a sheet with lines on it
          float ink = step(0.5, abs(vN.z)) * step(0.14, q.x) * step(q.x, 0.14 + (r > 8.5 ? 0.42 : n * 0.78)) * step(1.0, r) * step(r, 9.0) * step(0.5, abs(r - 8.0)) * smoothstep(0.24, 0.34, f) * smoothstep(0.74, 0.64, f);
          col *= 1.0 - 0.72 * ink; }` : ''}
      ${kind === 1 ? /* glsl */`
        float b = 0.6 + 0.4 * h11(floor(vW.x * 130.0) + vAux.x);                                              // the head of a press: dark steel with a brass collar and a hot face
        float up = smoothstep(0.5, -0.5, vL.y);
        col = vec3(0.030, 0.034, 0.032) * b * (0.35 + 0.65 * up) + top * vec3(0.01);
        col = mix(col, vec3(0.62, 0.40, 0.13) * b * 0.55, smoothstep(0.06, 0.04, abs(vL.y + 0.2)) * (1.0 - top));
        col += vCol.rgb * vCol.a * smoothstep(-0.30, -0.5, vL.y);` : ''}
      ${kind === 2 ? /* glsl */`
        float front = step(0.5, abs(vN.z)); vec2 q = vL.xy + 0.5;
        float dl = length(vW - uLamp); float lit = exp(-dl * dl / 90.0) * 0.95 + 0.035;
        float brush = mix(0.66 + 0.34 * (0.6 * h11(floor(vW.y * 150.0) + vAux.x * 7.0) + 0.4 * h11(floor(vW.y * 420.0))), 0.83, clamp(fwidth(vW.y) * 90.0 - 0.3, 0.0, 1.0));
        vec2 fq = vec2(vN.z > 0.0 ? q.x : 1.0 - q.x, q.y);
        vec3 brass = mix(vec3(0.74, 0.47, 0.16), vec3(0.92, 0.66, 0.27), smoothstep(-0.2, 1.1, q.y + (q.x - 0.5) * 0.35 + (vAux.x - 0.5) * 0.3)) * lit * brush * mix(0.34, 1.0, front);
        vec2 cell = vec2((floor(mod(vAux.y, 4.0)) + fq.x) / 4.0, (1.0 - floor(vAux.y / 4.0) + fq.y) / 2.0);     // eight kinds of entry, as the chain further down this page writes them
        float ink = front * texture2D(tRec, cell).a;
        vec3 e2 = abs(vL) * 2.0; float rim = smoothstep(0.955, 0.985, max(e2.x, e2.y * 1.012)) * front;
        col = mix(brass, vCol.rgb * (0.55 + 0.45 * brush), vCol.a) * (1.0 - ink * 0.86) + rim * mix(vec3(0.6, 0.44, 0.19) * lit, vCol.rgb * 1.5, vCol.a);
        col += (1.0 - front) * top * vec3(0.5, 0.35, 0.13) * (lit * 0.6 + uAmb * 0.5); col += uAmb * vec3(0.10, 0.068, 0.024) * front;` : ''}
      float d = length(uCam - vW);
      gl_FragColor = vec4(mix(col, uFogC, fogF(d)) * (uMir < 0.0 ? 0.8 : 1.0), 1.0);
    }`;
  const boxU = u({ uG: { value: GREEN }, uLamp: { value: new THREE.Vector3(0, 3, REC.z0) }, tRec: { value: null } });
  // the eight entries the chain further down the page is made of, engraved: what happened, who did it, and the hash that ties it to the one before
  fontsReady.then(() => {
    const w = phone ? 200 : 320, h = Math.round(w * 1.64), cv = document.createElement('canvas'), c = cv.getContext('2d'), k = w / 320; cv.width = w * 4; cv.height = h * 2; c.fillStyle = c.strokeStyle = '#000';
    const rows = Array.from(document.querySelectorAll('#home-chain > li')).slice(0, 8).map((li) => ['.ev', '.who', '.what'].map((q) => { const e = li.querySelector(q); return e ? e.textContent.trim() : ''; }));
    const hx = (n) => (Math.floor(hash(n) * 0xffffffff) >>> 0).toString(16).padStart(8, '0');
    rows.forEach((r, i) => {
      const x = (i % 4) * w + 26 * k, y = Math.floor(i / 4) * h; const put = (t, px, yy, wt = 400) => { c.font = `${wt} ${px * k}px "IBM Plex Mono", ui-monospace, monospace`; c.fillText(t, x, y + yy * k); };
      put(r[0], 40, 74, 500); c.fillRect(x, y + 100 * k, w - 52 * k, 2.5 * k);
      put(r[1], 25, 146); r[2].replace(/\s+/g, ' ').split(/ ?· ?/).forEach((t, j) => put(t.length > 17 ? t.slice(0, t.lastIndexOf(' ', 17)) : t, 25, 186 + j * 38));
      put('previous', 19, 362); put(hx(i), 32, 396, 500); put('this entry', 19, 448); put(hx(i + 1), 32, 482, 500);
    });
    const t = new THREE.CanvasTexture(cv); t.anisotropy = 8; boxU.tRec.value = t; invalidate();
  });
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

  // the presses: seven to a lane, right of its rail, each with its own lamp; a head that comes down once for each action
  const leds = boxes(NM, 0, true), bars = boxes(NM, 0, true), stubs = boxes(NM, 0, true), heads = boxes(NM * 2, 1, false), NR = 11, lamps = boxes(NM * 2 + NR * 2, 0, true);
  const mods = { tint(i, c, k) { const o = i * 4; modCol.array[o] = c.x; modCol.array[o + 1] = c.y; modCol.array[o + 2] = c.z; modCol.array[o + 3] = k; }, done() { modCol.needsUpdate = true; } };
  const ledK = new Float32Array(NM), ledS = new Float32Array(NM);                          // each press: how lit, and how long since its action arrived
  const LAMP = lin(C.lamp);
  const stroke = (a) => a < -0.16 ? 0 : a < 0 ? sstep(-0.16, 0, a) : a < 0.35 ? 1 : 1 - sstep(0.35, 1.25, a);          // down hard, a moment's weight, up slowly
  for (let l = 0; l < LANES.length; l++) for (let m = 0; m < MODS; m++) {
    const i = l * MODS + m, [x, z] = modAt(l, m);
    stubs.put(i, x - 0.98, 0.01, z, 0.46, 0.008, 0.03); stubs.tint(i, lin('#F2A94A'), 0.5);
    lamps.put(i, x, 1.612, z + 0.40, 1.1, 0.012, 0.03); lamps.tint(i, LAMP, 2.4);
    lamps.put(NM + i, x, 1.612, z - 0.40, 1.1, 0.012, 0.03); lamps.tint(NM + i, LAMP, 1.6);
  }
  for (let k = 0; k < NR; k++) {                                                                       // the same lamps hang along the record
    const z = REC.z0 - 1.5 - k * 5, j = NM * 2 + k;
    lamps.put(j, REC.x + 0.9, 3.1, z, 0.05, 0.02, 0.9); lamps.tint(j, LAMP, 2.6);
    lamps.put(j + NR, REC.x + 0.9, 5.1, z, 0.006, 4.0, 0.006); lamps.tint(j + NR, LAMP, 0.05);
  }
  lamps.done();
  // each opening is lit green from inside its jambs (the light stands back when the camera walks through)
  const jl = boxes(LANES.length * 2, 0, true), JG = lin('#2FA873'), laneK = new Float32Array(LANES.length);
  LANES.forEach((x, l) => [-1, 1].forEach((sd, k) => jl.put(l * 2 + k, x + sd * 0.372, 1.23, ZB, 0.012, 2.26, 0.84)));
  // the uplights at the foot of the boundary
  { const ups = boxes(40, 0, true); for (let k = 0; k < 20; k++) { const x = -28.5 + k * 3; ups.put(k, x, 0.012, ZB + 1.0, 0.2, 0.012, 0.1); ups.tint(k, LAMP, 2.2 * Math.exp(-Math.abs(x) / 46)); ups.put(20 + k, x, 0.012, ZB - 1.0, 0.2, 0.012, 0.1); ups.tint(20 + k, LAMP, 0.7); } ups.done(); }
  stubs.done();
  // slips: one file of proposals through the gate; a rejection stops there; the rest cross the boundary and run once
  // proposals at the gate, far enough apart to tell one from the next. They come in threes: one the Council stops at its
  // door (its path ends there), the one the page follows (it passes, turns green, crosses the middle opening and runs
  // once on one machine), and one more that goes its own way, dim
  const NS = 15, SD = 1.5, SPER = NS * SD, VS0 = 3.0, slips = boxes(NS, 0, true), trails = boxes(NS, 0, true), mark = boxes(1, 0, true);
  const HL = 2, HM = 0, PRE = 3.4, AG = [8.1, 33.6];                                       // its lane, its machine, its flight from its agent
  const PAPERHOT = lin('#FFF1D8', 1.25), APPROVED = lin(C.hot, 1.6), REJ = lin(C.reject, 2.8), DASH = lin(C.hot, 3.0), RECRED = lin(C.reject, 1.5);
  // records: a row that only grows; each links to the one before
  const recs = boxes(REC.n, 2, false), links = boxes(REC.n, 0, true);

  const tagRej = new THREE.Vector3(-0.36, 1.27, 7 - 1.95 * VS0), tagAg = new THREE.Vector3(AG[0], 0.5, AG[1]), tagId = new THREE.Vector3(), tagVic = new THREE.Vector3();
  const routeU = u({ uDraw: { value: 0 }, uCol: { value: HOT }, uFoot: { value: -0.8 } });
  {
    const [mx, mz] = modAt(HL, HM), way = new THREE.CatmullRomCurve3([[AG[0], AG[1]], [5.2, 20], [1.4, 10.5], [0.34, 6], [0.34, 0.5], [0, -6], [0, -10]].map((p) => new THREE.Vector3(p[0], 0, p[1]))).getPoints(60);
    const ln = (a, b, n) => Array.from({ length: n }, (_, i) => new THREE.Vector3(lerp(a[0], b[0], (i + 1) / n), 0, lerp(a[1], b[1], (i + 1) / n)));
    const pts = way.concat(ln([0, -10], [0, mz], 16), ln([0, mz], [mx - 0.6, mz], 3), ln([mx - 0.6, mz], [0, mz - 1.6], 3), ln([0, mz - 1.6], [0, -59], 24), ln([0, -59], [REC.x, REC.z0 - 0.4], 8), ln([REC.x, REC.z0 - 0.4], [REC.x, REC.z0 - 30], 16));
    const pos = [], uv = [], ix = []; let len = 0; const L = pts.map((p, i) => (len += i ? p.distanceTo(pts[i - 1]) : 0));
    pts.forEach((p, i) => { const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], dx = b.x - a.x, dz = b.z - a.z, m = Math.hypot(dx, dz) || 1, hx = -dz / m * 0.32, hz = dx / m * 0.32;
      const y = i > pts.length - 17 ? 1.7 : 0.08; pos.push(p.x + hx, y, p.z + hz, p.x - hx, y, p.z - hz); uv.push(L[i] / len, 0, L[i] / len, 1); if (i) { const k = i * 2; ix.push(k - 2, k - 1, k, k - 1, k + 1, k); } });
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(ix);
    const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: routeU, side: THREE.DoubleSide, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      vertexShader: /* glsl */`varying vec2 vP; void main(){ vP = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: /* glsl */`uniform float uDraw, uTime, uFoot; uniform vec2 uView; uniform vec3 uCol; varying vec2 vP; void main(){ if (vP.x > uDraw || uDraw <= 0.0) discard; float a = exp(-pow((vP.y - 0.5) * 2.0 / 0.42, 2.0)); float run = exp(-pow((fract(vP.x - uTime * 0.16) - 0.5) * 14.0, 2.0)); gl_FragColor = vec4(uCol * a * (0.75 + 1.7 * run + 3.0 * exp(-(uDraw - vP.x) * 60.0) * step(uDraw, 0.999)) * smoothstep(uFoot, uFoot + 0.14, gl_FragCoord.y / uView.y * 2.0 - 1.0), 1.0); }` }));     // it ends where the words begin
    m.frustumCulled = false; m.renderOrder = 8; scene.add(m);
  }
  // The proposal the page follows, P-47524. What its label says is read from its age, and an age only grows: at a station
  // it is proposed, then approved, or approved, then executed, once, and so it stays for as long as the reader does. Others
  // leave the same agent every 4.5 s; they carry no number, and while the reader is at the machines they go to other
  // presses. A reader who comes down to a station meets it before its event there; one who comes back up finds that done.
  // The one before it, P-47523, is stopped at the Council's door, once, and its label stays there too
  const HP = 3 * SD, HA = 2 * SD, tg = 7 / VS0, tb = (7 - ZB) / VS0, PRESS = modAt(HL, HM), TX = tb + (ZB - PRESS[1] + 0.9) / 4.6, STOP = 1.95;   // one leaves every HP seconds; its age at the Council's door, at the boundary, at the press; and the age at which a rejected one stops, just above the threshold
  const STATES = ['Proposal: create ETF shares', 'Approved', 'Executed once', 'Appended'], STEP = 3.2;                               // a new entry in the record every STEP seconds
  const goesTo = new Int32Array(NS).fill(HM), turnOf = (k) => ((k % NS) + NS) % NS;
  let stn = 0, left0 = 0, runner = -1, met = 0, lastT = 0, entry = 0, idOn = 0, idState = 0, rejOn = 0;
  const at = new THREE.Vector3();
  const heroAt = (a, v) => {                                                              // where it is at an age: with its agent, in flight to the gate, at the doors, across the court, in its lane
    if (a < 0) { const e0 = clamp((a + PRE) / PRE), e = e0 * e0 * (3 - 2 * e0), q = (p0, p1, p2) => lerp(lerp(p0, p1, e), lerp(p1, p2, e), e); return v.set(q(AG[0], AG[0] * 0.42, 0.34), q(0.36, 4.6, 1.25), q(AG[1], Math.max(AG[1] * 0.6, 9), 7)); }
    if (a <= tb) { const z = 7 - a * VS0, w = sstep(-1.6, -10.5, z); return v.set(lerp(0.34, LANES[HL], w), lerp(1.25, 0.5, w), z); }
    const run = (a - tb) * 4.6; return v.set(LANES[HL], lerp(0.5, 0.06, sstep(0, 1.5, run)), Math.max(ZB - run, PRESS[1]));
  };
  function meet(st, t, still) {                                                           // which one it is at this station
    const down = st > stn, last = (age) => HA + HP * Math.floor((t - HA - age) / HP), next = (age) => last(age) + HP, done = t - 90;      // when it left: the last one to have reached an age, the next one to reach it, one long through
    stn = st; runner = -1; met = still ? t - 9 : t; entry = Math.floor(t / STEP) - 2;
    if (still) left0 = last([0, -HP, 0.25, tg + 0.6, tb + 0.2, 0, 0][st]);                   // a still, or motion paused: the one to be seen at this moment
    else if (st === 2 && !down || st === 4 && !down) left0 = done;
    else if (st === 4) {
      left0 = last(tb);
      if (t - left0 > TX - 0.8 || goesTo[turnOf(Math.round(left0 / SD))] !== HM) { runner = turnOf(Math.round(last(TX + 3.6) / SD)); left0 = t - tb; }      // none is on its way to the press: one that waits out its round sets off at once
    } else left0 = next([0, -PRE - 0.3, tg - 0.35, tb - 0.5, 0, 0, 0][st]);
  }
  function tell(t) {                                                                      // the label: where it stands and what it says
    const a = t - left0; idOn = 1; idState = 0; rejOn = 0;
    if (stn < 2) heroAt(Math.min(a, 0), tagId).y += 0.12;                                  // it waits at the gate
    else if (stn === 2) { heroAt(Math.min(a, tg + 0.12), tagId).y += 0.02; idState = a > tg ? 1 : 0; rejOn = a + SD > STOP ? 1 : 0; }
    else if (stn === 3) { heroAt(Math.min(a, tb), tagId).y += 0.02; idState = 1; idOn = sstep(tg + 0.6, tg + 1.0, a); }
    else if (stn === 4) {
      idState = a > TX ? 2 : 1; idOn = a > TX ? (a > TX + 0.3 ? 1 : 0) : sstep(tb, tb + 0.4, a);
      if (a > TX) tagId.set(PRESS[0] + 0.72, 0.5, PRESS[1] + 0.5); else heroAt(a, tagId).y += 0.12;
    } else idState = 3;
    if (t - met < 0.3) idOn = rejOn = 0;                                                           // a new place: the label goes out at the old one first
  }
  let vicOn = 0, curS = 0;
  let doorK = 0, denyK = 0;
  function updateWorld(t) {
    // ---- slips
    doorK = denyK = 0; laneK.fill(0);
    let scanK = 0, pulse = null;
    ledK.fill(0); ledS.fill(99);
    const st = Math.min(Math.round(curS), 6), jump = t < lastT || t - lastT > 0.5; lastT = t;
    if (st !== stn || jump) meet(st, t, jump || reduced || paused);
    tell(t);
    for (let i = 0; i < NS; i++) {
      const cyc = Math.floor((t - i * SD) / SPER), k = cyc * NS + i, age = t - i * SD - cyc * SPER, runs = i === runner && t - left0 < TX, a = runs ? t - left0 : age;       // a: this slip's age
      const kind = i % 3, hero = kind === 2, rej = kind === 1, dimK = kind === 0 ? 0.3 : 1;
      const lane = hero ? HL : [0, 1, 3, 4][Math.floor(hash(k * 2.71) * 4) % 4], other = Math.floor(hash(k * 5.13) * MODS) % MODS;
      if (hero && age < tb) goesTo[i] = stn === 4 && Math.abs(age - t + left0) > 0.01 ? 1 + other % (MODS - 1) : HM;       // settled before it crosses the boundary
      const mod = runs ? HM : hero ? goesTo[i] : other;
      let x = hero ? 0.34 : rej ? -0.36 : 0, y = 1.25, z = 7 - a * VS0, sx = 0.38, sy = 0.52, sz = 0.02, c = PAPERHOT, kk = sstep(0, 0.5, a) * dimK, sheet = 1, tl = 0, tk = 0;
      if (rej) {
        if (a > STOP) {
          z = 7 - STOP * VS0; c = REJ; const b = a - STOP, dn = sstep(2.7, 3.4, b);
          y = lerp(1.25, 0.03, dn); x = lerp(x, -0.72 - hash(k * 3.3) * 0.4, dn); sy = lerp(0.52, 0.02, dn); sz = lerp(0.02, 0.52, dn);   // logged: it is laid down beside the door
          kk = (0.8 + 0.2 * Math.sin(b * 16) * (1 - sstep(0, 0.9, b))) * (1 - 0.82 * sstep(3.0, 4.2, b)) * (1 - sstep(8, 11, b));
          denyK = Math.max(denyK, sstep(0, 0.12, b) * (1 - sstep(1.3, 2.0, b)));
          if (b < 1.2) pulse = [x, z, b * 1.6, (1 - b / 1.2) * 0.9];
          tl = 2.6 * (1 - sstep(0.3, 2.6, b)); tk = 0.55;
        } else { tl = Math.min(2.6, a * VS0); tk = 0.3; }
      } else if (hero && a > SPER - PRE) {                                                               // before its next round: the flight from its agent to the gate
        ({ x, y, z } = heroAt(a - SPER, at));
        sx = 0.42; sz = 0.42; sy = 0.03; sheet = 0; kk = sstep(0, 0.08, (a - SPER + PRE) / PRE) * 1.5;
      } else {
        doorK = Math.max(doorK, sstep(tg - 0.62, tg - 0.05, a) * (1 - sstep(tg + 0.62, tg + 1.35, a)));             // approved: the doors part, and close behind it
        if (Math.abs(a - tb) < 0.7) laneK[lane] = Math.max(laneK[lane], (1 - sstep(0, 0.7, Math.abs(a - tb))) * (hero ? 1 : 0.5));
        if (a > tg - 0.25 && a < tg + 0.3) scanK = Math.max(scanK, (1 - Math.abs(a - tg) / 0.3) * dimK);
        if (a > tg) c = APPROVED;
        if (a > tg && a <= tb) { const w = sstep(-1.6, -10.5, z); x = lerp(x, LANES[lane], w); y = lerp(1.25, 0.5, w); sx = lerp(0.38, 0.28, w); sy = lerp(0.52, 0.36, w); }
        if (z > -3) { tl = Math.min(2.6, a * VS0); tk = 0.3; }
        if (a > tb) {
          const mp = modAt(lane, mod), mx = mp[0], mz = mp[1], run = (a - tb) * 4.6, len = ZB - mz, turn = 0.9, since = (run - len - turn) / 4.6;
          c = DASH; sheet = 0; y = lerp(0.5, 0.06, sstep(0, 1.5, run)); x = LANES[lane]; sx = 0.07; sy = 0.03; sz = 0.8;
          if (run < len) z = ZB - run;
          else if (run < len + turn) { z = mz; x = LANES[lane] + (run - len) * (mx - 0.75 - LANES[lane]) / turn; sx = 0.5; sz = 0.07; const li = lane * MODS + mod; if (ledS[li] > 90) ledS[li] = since; }
          else { z = mz; kk = 0; const li = lane * MODS + mod; ledK[li] = Math.max(ledK[li], (since < 0.12 ? 1.8 : 1 - sstep(hero ? 2.8 : 1.1, hero ? 3.6 : 2.1, since)) * dimK); ledS[li] = Math.min(ledS[li], since); }
        }
      }
      if (sheet) { const cp = camera.position; kk *= 0.07 + 0.93 * sstep(2.0, 8.5, Math.hypot(x - cp.x, y - cp.y, z - cp.z)); }
      slips.put(i, x, y, z, sx, sy, sz); slips.tint(i, c, kk); slips.aux.array[i * 4] = sheet; slips.aux.array[i * 4 + 1] = i * 3.7;
      trails.put(i, x, y, z + 0.02 + tl / 2, 0.022, 0.006, Math.max(tl, 0.001)); trails.tint(i, c, tl > 0.01 ? kk * tk : 0);
    }
    slips.aux.needsUpdate = true; slips.done(); trails.done();
    if (stn === 4 && t - left0 > TX) { const li = HL * MODS + HM, since = t - left0 - TX; ledS[li] = since; ledK[li] = since < 0.12 ? 1.8 : Math.max(1 - sstep(2.8, 3.6, since), 0.5) * sstep(3.5, 3.6, curS) * (1 - sstep(4.4, 4.5, curS)); }      // the press it ran on stays lit beside its label
    LANES.forEach((_, l) => { jl.tint(l * 2, JG, 0.3 + 0.55 * laneK[l]); jl.tint(l * 2 + 1, JG, 0.3 + 0.55 * laneK[l]); }); jl.done();
    // the doors stand open for the reader too, as the camera walks through
    { const o = Math.max(doorK, sstep(2.12, 2.3, curS)), e = o * o * (3 - 2 * o); G.uDoor.value = e; G.uDeny.value = denyK * (1 - e); for (const m of leaves) m.position.x = m.userData.sd * (DOOR.w / 2 + e * DOOR.slide); }
    mark.put(0, AG[0], 0.4, AG[1], 0.5, 0.03, 0.5); mark.tint(0, HOT, (1.3 + 0.5 * Math.sin(t * 2.1)) * sstep(0.3, 0.8, curS)); mark.done();
    scan.material.color.setRGB(HOT.x, HOT.y, HOT.z).multiplyScalar(0.35 + scanK * 2.4);
    if (pulse) floorU.uPulse.value.set(pulse[0], pulse[1], pulse[2], pulse[3]); else floorU.uPulse.value.w = 0;
    for (let i = 0; i < NM; i++) {
      const mp = modAt(Math.floor(i / MODS), i % MODS), k = ledK[i];
      const w = 1.2 * Math.max(0.02, sstep(0, 0.9, ledS[i]));                                              // the bar fills once, left to right
      leds.put(i, mp[0], 0.535, mp[1] + 0.46, 1.2, 0.016, 0.02); leds.tint(i, HOT, 0.08 + k * 0.25); mods.tint(i, GREEN, k);
      bars.put(i, mp[0] - 0.6 + w / 2, 0.54, mp[1] + 0.46, w, 0.022, 0.034); bars.tint(i, HOT, k * 3.4);
      const dn = stroke(ledS[i] < 90 ? ledS[i] : -9), hy = lerp(1.24, 0.79, dn);
      heads.put(i, mp[0], hy, mp[1], 0.66, 0.36, 0.38); heads.tint(i, HOT, 0.05 + k * 1.5);
      heads.put(NM + i, mp[0], (hy + 0.18 + 1.62) / 2, mp[1], 0.12, Math.max(0.01, 1.62 - hy - 0.18), 0.12); heads.tint(NM + i, HOT, 0);
    }
    leds.done(); bars.done(); mods.done(); heads.done();
    // ---- the record: every 3.2 s one more; now and then one entry is changed, and every link after it fails
    const stepT = STEP, n = t / stepT, base = Math.floor(n), sl = sstep(0, 0.3, n - base);
    const DEMO = 13, dn = Math.floor(t / DEMO), dt = t - dn * DEMO, vic0 = Math.floor((dn * DEMO) / stepT) - 6, victim = vic0 === entry ? vic0 - 1 : vic0;          // the changed entry
    const broken = dt > 2.2 && dt < 9.5, front = (dt - 2.6) * 6.5, heal = sstep(8.6, 9.5, dt);
    for (let i = 0; i < REC.n; i++) {
      const id = base - i, slot = i + sl - 1;                                                                               // slot -1: still under the floor
      const z = REC.z0 - Math.max(slot, 0) * REC.step, rise = clamp(slot + 1);
      recs.put(i, REC.x, 0.78 * rise + (rise - 1) * 0.8, z, 0.95, 1.56, 0.07); recs.aux.array[i * 4] = hash(id * 3.3); recs.aux.array[i * 4 + 1] = ((id % 8) + 8) % 8;
      let red = 0, lred = 0;
      if (broken) { if (id === victim) red = 1 - heal; if (id > victim && (id - victim) < front) lred = 1 - heal; }
      recs.tint(i, RECRED, red * 0.9);
      links.put(i, REC.x - 0.3, 1.63 * rise, z - REC.step / 2, 0.022, 0.022, slot > 0 ? REC.step : 0.001);
      links.tint(i, lred > 0 ? REJ : GREEN, (lred > 0 ? 0.3 + 0.7 * (0.5 + 0.5 * Math.sin(t * 20 + i)) : 1.1) * rise);
    }
    recs.aux.needsUpdate = true; recs.done(); links.done();
    { if (stn === 5) { idOn *= 1 - sstep(1.9, 2.2, dt) + sstep(9.5, 9.9, dt); tagId.set(REC.x - 0.48, 1.74, REC.z0 - Math.min(base - entry + sl, REC.n - 2) * REC.step); }      // the followed proposal's entry: one slab, and the label stays with it as the row grows
      const vi = base - victim; vicOn = broken && vi >= 0 && vi < REC.n ? (1 - heal) * sstep(2.2, 2.7, dt) : 0; tagVic.set(REC.x - 0.48, 1.74, REC.z0 - Math.max(vi + sl - 1, 0) * REC.step); }
  }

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
    uWin: { value: new THREE.Vector4(0, 0, 1, 1) }, uWinK: { value: 0 }, uOut: { value: 0.34 }, uFade: { value: 0 }, uWash: { value: 0 }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0, 0, 0, 0) }, uSide: { value: 1 }, uTop: { value: 0.08 }, uScrimT: { value: new THREE.Vector2(0, 0) }, uRail: { value: 0 },
  };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uWinK, uOut, uFade, uWash; uniform vec4 uWin, uScrim; uniform vec3 uInk; uniform float uSide, uTop; uniform vec2 uScrimT; uniform float uRail; varying vec2 vUv;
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
        // the film's frame: a window; what is outside it is the same room, held back
        vec2 e = min(vUv - uWin.xy, uWin.zw - vUv); float inside = smoothstep(0.0, 0.0015, min(e.x, e.y));
        c *= mix(1.0, mix(uOut, 1.0, inside), uWinK);
        float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, uSide > 0.0 ? vUv.x : 1.0 - vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.35, uScrim.w + 1e-4, vUv.y)) * step(1e-3, uScrim.w) * 0.88;
        sc = max(sc, uScrimT.y * smoothstep(1.0 - uScrimT.x, 1.0 - uScrimT.x * 0.55, vUv.y));          // or from the top, under a line set across the picture
        c *= 1.0 - clamp(sc, 0.0, 0.9);                                                 // where the words stand, the room is quieter
        c *= 1.0 - 0.78 * smoothstep(1.0 - uTop * 2.4, 1.0 - uTop * 0.7, vUv.y);            // and under the page's own bar
        c *= 1.0 - uRail * smoothstep(0.895, 0.965, vUv.x) * smoothstep(0.26, 0.4, vUv.y) * (1.0 - smoothstep(0.6, 0.74, vUv.y));   // and behind the chapter numbers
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

  let W = 2, H = 2, CW = 1, CH = 1, quality = 1, sceneRT = null, bd = [], bu = [], sk = [];
  const NB = phone ? 4 : 5;
  // smooth edges on a real desktop card; a renderer on the processor, a phone (two pixels to one already) and a card that falls behind go without
  const dbg = context.getExtension('WEBGL_debug_renderer_info'), soft = /swiftshader|llvmpipe|basic render|software/i.test(dbg ? context.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : '');
  let aa = phone || soft || !hdr ? 0 : 4;
  const rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth });
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality;
    const w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false);
    [sceneRT, ...bd, ...bu, ...sk].forEach((t) => t && t.dispose());
    sceneRT = rt(W, H, true); sceneRT.samples = aa && dpr >= 1.5 ? 2 : aa; bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    sk = [rt(W / 4, H / 4), rt(W / 4, H / 4)];
    devU.uRes.value.set(W, H); camera.aspect = W / H; invalidate();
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
    // the camera rests at every station (dwell), so each stretch may leave and reach a station from rest: no swing where a short stretch meets a long one
    const p0 = a.s % 1 === 0 ? b : KEYS[Math.max(i - 1, 0)], p3 = b.s % 1 === 0 ? a : KEYS[Math.min(i + 2, KEYS.length - 1)];
    cr(cp, p0.p, a.p, b.p, p3.p, t); cr(ct, p0.t, a.t, b.t, p3.t, t); cfov = lerp(a.f, b.f, t * t * (3 - 2 * t));
  }

  await slice();
  // ---------------------------------------------------------------- the page around the picture
  const first = host.querySelector('.nw-first'), frameEl = host.querySelector('.nw-frame'), filmFig = host.querySelector('.hero-video');
  const intro = host.querySelector('.nw-intro'), beats = Array.from(host.querySelectorAll('.nw-beats > li')), last = host.querySelector('.nw-last'), more = host.querySelector('.nw-more a');
  const lay = Array.from(host.querySelectorAll('.nw-lay > ol'));
  const rail = Array.from(host.querySelectorAll('.nw-rail > li')), motionBtn = host.querySelector('.nw-motion'), tags = Array.from(host.querySelectorAll('.nw-tag'));
  const T0 = 8.7; const STILL = (k) => k ? 31.15 : 32.6; let time = T0, tick0 = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
  let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, lastAct = -2;
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.34), hit = new THREE.Vector3();
  let winRect = [0.55, 0.3, 0.95, 0.7];                          // the film frame on the stage: left, top, right, bottom (0-1)
  let textTop = [], endTop = 500, endBottom = 0.8, clear = 0.66;                      // clear: on a phone, the middle of what the buttons and the figures leave free
  function measure() {
    // On small screens even a centred tag can sit over the words. Measure once per layout, outside the render loop.
    textTop = beats.map(li => li.offsetTop);
    if (last) { endTop = intro.offsetTop; endBottom = (last.offsetTop + last.offsetHeight) / CH; }
    const el = filmFig && filmFig.querySelector('.hv-media, video'); if (!el || !first) return;
    const st = first.style.transform; first.style.transform = 'none'; const box = (q) => first.querySelector(q).getBoundingClientRect();
    const a = stage.getBoundingClientRect(), b = el.getBoundingClientRect(); clear = clamp(((box('.hero-cta').bottom + box('.hero-stats').top) / 2 - a.top) / CH - 0.012, 0.5, 0.8); first.style.transform = st;
    if (b.width > 0 && a.width > 0) winRect = [(b.left - a.left) / a.width, (b.top - a.top) / a.height, (b.right - a.left) / a.width, (b.bottom - a.top) / a.height];
  }
  const playing = () => { const v = filmFig && filmFig.querySelector('video'); return !!v && !v.paused && !v.ended; };
  const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = reduced || y == null ? 'none' : `translate3d(0,${y.toFixed(1)}px,0)`; };   // never visibility:hidden: a screen reader reads the whole story in order wherever the camera is

  // The words go as the camera gathers speed, and the next come as soon as the picture behind them is quiet: from first to
  // last light, per change of station. A phone keeps its lower field dark all the way, so there it is quicker; on a wide
  // screen they wait until the Council's sign, the opening's edges, the presses have passed. Two texts never meet
  const GO = [[[0.14, 0.22], [1.4, 1.47], [2.36, 2.43], [3.34, 3.41], [4.38, 4.45], [5.28, 5.35]], [[0.16, 0.24], [1.4, 1.47], [2.4, 2.47], [3.4, 3.47], [4.4, 4.47], [5.4, 5.47]]];
  const COME = [[[0.4, 0.48], [1.53, 1.61], [2.54, 2.62], [3.47, 3.55], [4.56, 4.63], [5.54, 5.61]], [[0.38, 0.46], [1.51, 1.58], [2.51, 2.58], [3.51, 3.58], [4.51, 4.58], [5.52, 5.6]]];
  const said = (k, sv, p) => (k ? sstep(COME[p][k - 1][0], COME[p][k - 1][1], sv) : 1) * (k < 6 ? 1 - sstep(GO[p][k][0], GO[p][k][1], sv) : 1);
  // where a reader may stop: the words whole and the camera nearly at rest
  const LO = [0, 0.72, 1.72, 2.72, 3.72, 4.72, 5.8], HI = [0.08, 1.28, 2.28, 3.28, 4.28, 5.28, SMAX];
  let dir = 1;
  const rest = (x) => { for (let i = 0; i < HI.length; i++) if (x <= HI[i]) { if (x >= LO[i]) return x; const a = HI[i - 1]; return x - a < (LO[i] - a) * (dir > 0 ? 0.24 : 0.76) ? a : LO[i]; } return x; };
  function updateDom(sv) {
    const portrait = mqNarrow.matches, form = portrait ? 1 : 0, lift = portrait ? 20 : 60;
    const ho = said(0, sv, form);
    if (first) { show(first, ho, -sv * 90); first.inert = ho < 0.05; }
    // the film has its own plate on the first screen; while it plays, the room waits in the dark around the player
    const pl = playing() ? 1 - sstep(0.02, 0.2, sv) : 0;
    devU.uWin.value.set(winRect[0], 1 - winRect[3], winRect[2], 1 - winRect[1]); devU.uWinK.value = pl; devU.uOut.value = 0.1;
    let act = -1;
    beats.forEach((li, i) => {
      const d = sv - (i + 1), o = said(i + 1, sv, form);
      // each line arrives its own way: the assembly's rises, the Council's comes from the side the camera comes from, the
      // boundary's stands on the wall and grows as the camera walks at it, the presses' comes in from the right
      let tf = `translate3d(0,${(-d * lift).toFixed(1)}px,0)`;
      if (!portrait) { if (i === 1) tf = `translate3d(${(-d * 70).toFixed(1)}px,0,0)`; else if (i === 2) tf = `translate3d(0,${(-d * 36).toFixed(1)}px,0) scale(${(1 + d * 0.14).toFixed(4)})`; else if (i === 3) tf = `translate3d(${(d * 80).toFixed(1)}px,0,0)`; }
      li.style.opacity = o.toFixed(3); li.style.transform = reduced || !o ? 'none' : tf;   // off-stage words stay inside the viewport
    });
    if (sv >= 0.42 && sv < 5.5) act = clamp(Math.round(sv), 1, beats.length) - 1;      // the track names the nearer step all the way, also where no words stand
    // the whole building: its words leave before the page below, rising over the room, can cut them
    const span = Math.max(1, host.offsetHeight - CH), rise = SMAX * (span - 0.6 * CH) / span, hit = rise + Math.max(0, 1 - endBottom) * SMAX * CH / span;
    const oe = said(6, sv, form) * (1 - sstep(hit - 0.16, hit - 0.06, sv)), ol = sstep(5.74, 5.9, sv) * (1 - sstep(rise - 0.12, rise - 0.02, sv));
    for (const el of [intro, last]) if (el) show(el, oe, (6 - Math.min(sv, 6)) * lift * 0.6);
    if (more) more.inert = oe < 0.5;
    lay.forEach((el) => { el.style.opacity = ol.toFixed(3); });
    if (act !== lastAct) {
      lastAct = act;
      rail.forEach((li, i) => {
        li.classList.toggle('is-on', i === act);
        const b = li.querySelector('button');
        if (i === act) b.setAttribute('aria-current', 'step'); else b.removeAttribute('aria-current');
      });
    }
    const st = host.querySelector('.nw-rail'); if (st) st.style.setProperty('--at', clamp((sv - 1) / 4).toFixed(3));
    host.classList.toggle('in-story', sv >= 0.42); host.classList.toggle('at-top', sv < 0.2); host.classList.toggle('is-whole', sv > 5.5); host.classList.toggle('is-out', sv > rise - 0.06);
    const q0 = 1 - sstep(0.05, 0.3, sv), k6 = sstep(5.4, 5.7, sv);                   // the first screen: the words' column and the foot stand quiet
    const k3 = sstep(2.47, 2.66, sv) * (1 - sstep(3.36, 3.5, sv)), k5 = sstep(4.5, 4.68, sv) * (1 - sstep(5.34, 5.5, sv));
    if (portrait) {
      const sc = sstep(0.2, 0.45, sv);
      devU.uSide.value = G.uQS.value = 1; G.uQT.value.set(0, 0, 0, 0); devU.uScrimT.value.set(lerp(0.52, 0.3, k6), Math.max(0.6 * q0, 0.6 * k6)); devU.uScrim.value.set(0, 0, 0, 0.7 * sc); G.uQuiet.value.set(-0.3, 0.25, 0, Math.max(0.86 * sc, 0.8 * q0));
    } else {
      // the words stand left of the picture, across the top at the boundary, right among the presses
      const scL = sstep(0.2, 0.45, sv) * (1 - sstep(2.36, 2.5, sv)) + k5 + k6;
      const scR = sstep(3.4, 3.55, sv) * (1 - sstep(4.38, 4.5, sv)), right = sv > 3.4 && sv < 4.5;   // the quiet comes before the words
      devU.uSide.value = G.uQS.value = right ? -1 : 1;
      devU.uScrim.value.set(0.1 + 0.12 * sstep(1.5, 1.7, sv) * (1 - sstep(2.36, 2.5, sv)), 0.62 - 0.14 * k6, Math.max(0.88 * scL, 0.6 * scR, 0.6 * q0), 0.19);   // beside the Council's wall the column is wider: no lamp pool shines through the title
      devU.uScrimT.value.set(0.56, Math.max(0.86 * k3, 0.5 * scR, 0.4 * k5));
      // the wide lines (the first, third and last title) reach past that column: a band at their own height keeps the lights off them
      const k1 = sstep(0.6, 0.76, sv) * (1 - sstep(1.36, 1.5, sv));
      if (k5 > 0) G.uQT.value.set(-0.02, 0.97 * k5, 0.12, 0.6); else if (k3 > 0) G.uQT.value.set(1.6, 0.94 * k3, 0.16, 1.3); else if (k1 > 0) G.uQT.value.set(0, 0.92 * k1, -0.62, -0.04); else G.uQT.value.set(0, 0, 0, 0);
      G.uQuiet.value.set(right ? 0.28 : -0.34, right ? 0.6 : 0.16, Math.max(0.9 * scL, scR, 0.93 * q0), 0.8 * q0);   // the fourth line starts at the middle: its quiet reaches further in
    }
    devU.uRail.value = 0;
    devU.uFade.value = 0.4 * sstep(rise, SMAX, sv);
    root.classList.toggle('nw-over', onScreen && host.getBoundingClientRect().bottom - CH * 0.6 > 120);
  }
  // words that ride on things: the proposal the page follows (its state changes with the reader's place), the one the
  // Council stops, the changed entry. Each is set beside its thing, on the side where it fits
  const tagW = [0, 0, 0]; let heroTxt = '';
  function placeTags(sv) {
    const narrow = mqNarrow.matches;
    let hp = tagId, ho = idOn * sstep(0.66, 0.8, sv) * (1 - sstep(5.26, 5.36, sv)), txt = STATES[idState];
    const ok = idState > 0;
    if (sv >= 5.5) { hp = tagAg; ho = narrow ? 0 : sstep(5.8, 5.92, sv) * (1 - sstep(6.2, 6.3, sv)); txt = 'From proposal to record'; }
    const k2 = 1 - sstep(0.34, 0.42, Math.abs(sv - 2)), k5 = sstep(4.5, 4.62, sv) * (1 - sstep(5.26, 5.36, sv));
    const on = [ho, rejOn * k2, vicOn * k5], at = [hp, tagRej, tagVic];
    let top0 = -99, l0 = 0, r0 = 0;                                                   // where the followed proposal's label stands: the stopped one keeps clear of it
    tags.forEach((el, i) => {
      let o = at[i] ? on[i] : 0;
      if (o > 0.02) {
        tmp.copy(at[i]).project(camera);
        if (tmp.z >= 1 || Math.abs(tmp.x) > 0.98 || Math.abs(tmp.y) > 0.9) o = 0;
        else {
          if (!i && txt !== heroTxt) { heroTxt = txt; el.lastElementChild.textContent = txt; el.classList.toggle('is-ok', ok); tagW[0] = 0; }      // new words only with a new place: a label that is fading out keeps its own
          if (!tagW[i]) tagW[i] = el.offsetWidth;
          const w = tagW[i], px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, pad = narrow ? 10 : 24, lim = CW - pad;
          const minL = !narrow && sv > 1.5 && sv < 2.5 ? CW * 0.47 : pad;                                                  // beside the Council's door a label keeps off the words' column
          const gap = sv > 1.5 && sv < 2.5 ? (narrow ? 26 : 36) : 20, fitR = px + gap + w <= lim, fitL = px - gap - w >= minL, left = i === 1 ? fitL : !fitR && fitL;       // the stopped one reads to the left of the door, the followed one to its right
          let x = left ? px - gap - w : px + gap, y = py - 15, side = left ? 'is-l' : '';
          if (!left && (i === 1 || !fitR) && !(i === 1 && narrow && fitR)) { x = clamp(px - w / 2, minL, Math.max(minL, CW - pad - w)); y = i === 1 ? py - 54 : py + 22; side = 'is-c'; }
          if (narrow && lastAct >= 0 && y + 32 > textTop[lastAct]) o = 0;
          if (sv > 5.5) x = Math.max(x, narrow ? pad : CW * 0.42);
          if (!i) { top0 = y; l0 = x; r0 = x + w; } else if (Math.abs(y - top0) < 36 && x < r0 + 6 && x + w > l0 - 6) y = top0 - 38;
          if (el._side !== side) { el.classList.remove('is-l', 'is-c'); if (side) el.classList.add(side); el._side = side; }
          el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    });
  }

  // the eight layers beside the building: each group spans the floor it names, from its far edge to its near one
  const SPAN = [[34, 1], [-17, -56]];
  function placeLay(sv) {
    if (sv < 5.6 || !lay.length) return;
    const at = (x, z) => { tmp.set(x, 0, z).project(camera); return [(tmp.x * 0.5 + 0.5) * CW, (-tmp.y * 0.5 + 0.5) * CH]; }, narrow = mqNarrow.matches;
    const left = narrow ? Math.min(at(-WING, -22)[0] + 14, CW - 158) : at(-HALL.half, 0)[0] + 28, foot = narrow ? endTop - 18 : CH - 84, head = narrow ? devU.uTop.value * CH + 56 : 0;
    lay.forEach((el, i) => { const a = Math.max(head, at(0, SPAN[i][0])[1]), b = Math.min(at(0, SPAN[i][1])[1], foot); el.style.top = a.toFixed(1) + 'px'; el.style.height = Math.max(narrow ? 94 : 0, b - a).toFixed(1) + 'px'; el.style.left = left.toFixed(1) + 'px'; });
  }

  function render(t, sv) {
    const portrait = mqNarrow.matches, sw = dwell(clamp(sv, 0, SMAX - 1e-4));
    camAt(sw);
    // a breath of drift, and the pointer leans the camera
    const idle = reduced ? 0 : 1;
    const wide = 1 - sstep(0.1, 0.8, sv);                                             // on the first screen the long lens drifts wide and slow
    const tight = 1 - Math.exp(-Math.pow((cp.z - ZB) / 2.6, 2)) * (1 - Math.min(1, Math.abs(cp.x) / 1.5));   // nothing sways in an opening 76 cm wide
    cp.x += (Math.sin(t * 0.21) * (0.22 + 1.5 * wide) * idle + ptrSX * (0.9 + 1.6 * wide)) * tight; cp.y += (Math.sin(t * 0.17 + 1.3) * (0.06 + 0.16 * wide) * idle + ptrSY * 0.3) * tight; ct.x += Math.sin(t * 0.13 + 2.0) * 0.12 * idle * tight;
    cp.z -= wide * idle * 1.6 * Math.sin(t * 0.05);
    G.uWake.value = api.poster ? 0 : idle && sv < 0.7 && !api.frozen ? (born ? (performance.now() - born) / 1000 : 0) : 99;   // the first live frame is the poster's: the doors shut, the ranks waiting; then the doors part and the light runs out over them
    cp.y = Math.max(cp.y, 0.45);
    camera.fov = cfov * (CW < CH * 0.8 ? 1.72 : CW < CH * 1.25 ? 1.25 : 1);
    camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
    // where the lens looks is where the picture's weight sits: in the film's frame on the first screen, right of the words after
    const e = sstep(0.02, 0.5, sv), ex = sstep(5.3, 5.8, sv);
    const gate = sstep(2.12, 2.36, sv) * (1 - sstep(2.8, 3.0, sv));
    let bx = 0.655, by = 0.5;                                                         // right of the words
    if (portrait) { bx = 0.5; by = lerp(0.37, 0.45, gate); }
    else { bx = lerp(bx, 0.5, sstep(2.42, 2.62, sv)); bx = lerp(bx, 0.34, sstep(3.5, 3.85, sv)); bx = lerp(bx, 0.655, sstep(4.4, 4.8, sv)); by = lerp(0.5, 0.6, sstep(2.42, 2.68, sv) * (1 - sstep(3.3, 3.56, sv)) + 0.95 * sstep(3.6, 3.9, sv) * (1 - sstep(4.3, 4.5, sv))); }   // square through the gate, the court and the opening; left of the words among the machines
    const fx = portrait ? 0.5 : 0.63, fy = portrait ? clear : 0.47;                    // the first screen: the hall stands clear of the words
    const cx = lerp(lerp(fx, bx, e), portrait ? 0.4 : 0.62, ex), cy = lerp(lerp(fy, by, e), portrait ? 0.33 : 0.5, ex);
    camera.setViewOffset(W, H, (0.5 - cx) * W, (0.5 - cy) * H, W, H);
    camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); G.uView.value.set(W, H);
    G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    G.uFocus.value = camera.position.distanceTo(ct); G.uBig.value = sstep(0.45, 0.95, sv) * (1 - sstep(1.2, 1.75, sv));
    G.uAp.value = lerp(lerp(0.0125, 0.012, sstep(0.15, 0.9, sv)), 0.01, sstep(2.2, 3.2, sv));
    { const pk = lerp(0.6, 1, sstep(0.25, 0.8, sv)) * (1 - 0.93 * sstep(1.4, 1.8, sv)) * (1 - sstep(5, 5.3, sv)); const out = sv < 2.62 || sv > 5.08; for (const m of outside) m.visible = out; for (const m of props) { m.material.uniforms.uK.value = pk; m.visible = out; } }   // the first screen is calm; at the Council's door no arc of light crosses the sign or the words
    shaftU.uShaft.value = sstep(3, 9, cp.z);
    curS = sv;
    hazeU.uK.value = 0.085 * sstep(8, 40, camera.position.z) * (1 - 0.4 * sstep(0.4, 1.0, sv)); devU.uBloom.value = lerp(0.7, 0.62, sstep(0.3, 1.0, sv));
    { const far = Math.max(1 - sstep(1.25, 1.9, sv), sstep(5.1, 5.6, sv)); G.uAmb.value = sstep(5.2, 5.8, sv); routeU.uDraw.value = reduced ? (sv > 5.5 ? 1 : 0) : sstep(5.55, 6.02, sv); G.uFogNF.value.set(lerp(26, 110, far), lerp(150, 560, far)); }
    // the pointer's light on the floor
    G.uPtr.value.w = 0;
    if (ptrOn > 0.01) { ndc.set(ptrX, ptrY); ray.setFromCamera(ndc, camera); if (ray.ray.intersectPlane(ground, hit) && hit.distanceTo(camera.position) < 90) G.uPtr.value.set(hit.x, 0, hit.z, 0.5); }
    floorU.uRec.value.set(REC.x - 1.2, lerp(camera.position.z - 9, -92, ex), 0.5 * sstep(4.4, 5, sv));
    boxU.uLamp.value.set(REC.x - 3.5, 2.6, Math.min(camera.position.z - 5, REC.z0 + 4));
    updateWorld(t);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
    hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
    devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
    placeLay(sv); routeU.uFoot.value = portrait ? 1 - 2 * (endTop - 10) / CH : -0.84;
    pass(developMat, null);
    placeTags(sv);
  }

  function scrollS() { const r = host.getBoundingClientRect(), span = r.height - CH; return span > 0 ? clamp(-r.top / span) * SMAX : 0; }
  let born = 0, fence = null, raw = -1, moved = -1e9;
  function begin() { if (started) return; started = true; born = performance.now(); host.classList.add('is-on'); }
  function loop(now) {
    pending = false;
    if (!visible || !onScreen || api.frozen || host.classList.contains('is-off')) { tick0 = 0; return; }
    // Don't queue a chain of expensive frames ahead of the compositor. Under software GL
    // that queue can outlive the browser's capture window for a navigation transition.
    if (fence) {
      if (!paused && !reduced && context.clientWaitSync(fence, 0, 0) === context.TIMEOUT_EXPIRED) { wake(); return; }
      context.deleteSync(fence); fence = null;
    }
    const dt = tick0 ? Math.min((now - tick0) / 1000, 0.1) : 0.016; tick0 = now;
    const at = api.hold != null ? api.hold : scrollS();
    if (at !== raw) { if (raw >= 0) { dir = at > raw ? 1 : -1; moved = now; } raw = at; }
    const since = now - moved, still = paused || reduced || since > 240;               // the reader has stopped: the room goes on to the nearer station, gently at first (a slow wheel's next notch must not feel a tug)
    sTarget = api.hold != null ? at : still ? rest(at) : at;
    if (!paused && !reduced) {
      ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3));
    }
    if (reduced) {
      // one still per station, crossfaded; no travel, no clock
      const want = Math.min(Math.round(sTarget), 6); s = sTarget; updateDom(sTarget);
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; invalidate(); swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { time = STILL(shown); render(time, shown); dirty = false; begin(); }
      return;
    }
    const before = s;
    if (paused) s = sTarget;
    else s += (sTarget - s) * (1 - Math.exp(-dt * (sTarget === at ? 6.5 : 3.4 * clamp((since - 240) / 420, 0.05))));
    if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
    if (paused && s === before && !dirty) return;
    if (playing() && s < 0.02 && !dirty) return;                                       // the film is on: the room waits
    if (!paused) { time += dt; wake(); }
    // hold the frame rate: give up resolution before smoothness. The new size is set before the frame is drawn: a
    // resized canvas is empty, and the reader would see it black until the next one
    if (!paused) { if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1); if (slow > 45 && api.hold == null && (aa || quality > 0.6)) { slow = 0; if (aa) { aa = 0; W = 0; } else quality *= 0.85; resize(); } }
    updateDom(s); render(time, s); dirty = false; begin();
    if (paused) return;
    fence = context.fenceSync(context.SYNC_GPU_COMMANDS_COMPLETE, 0);
  }

  await slice();
  // ---------------------------------------------------------------- wiring
  const api = window.__nw = {
    hold: null, frozen: false, poster: false, smax: SMAX, agents: NA, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get aa() { return aa; }, get size() { return [W, H]; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; invalidate(); },
    get to() { return sTarget; },                                       // where the camera is going
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; updateDom(s); render(time, s); return canvas.toDataURL('image/jpeg', q || 0.9); },
    tick(t) { api.frozen = true; s = rest(scrollS()); time = t; updateDom(s); render(time, s); begin(); },     // one exact frame (for recording)
    fps(n = 120) { return new Promise((res) => { const t0 = performance.now(); let k = 0; const f = () => { if (++k >= n) res(Math.round(n * 1000 / (performance.now() - t0))); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
  };
  if (host.classList.contains('is-off')) return;   // the loading deadline already released the page
  resize(); measure();
  if (window.ResizeObserver) new ResizeObserver(() => { resize(); measure(); invalidate(); }).observe(stage); else addEventListener('resize', () => { resize(); measure(); invalidate(); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { measure(); invalidate(); });
  new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; if (!onScreen) root.classList.remove('nw-over'); invalidate(); }, { rootMargin: '80px' }).observe(host);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; tick0 = 0; wake(); });
  addEventListener('scroll', wake, { passive: true });
  if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
    stage.addEventListener('pointermove', (ev) => { const r = stage.getBoundingClientRect(); ptrX = ((ev.clientX - r.left) / r.width) * 2 - 1; ptrY = -(((ev.clientY - r.top) / r.height) * 2 - 1); ptrOn = 1; }, { passive: true });
    stage.addEventListener('pointerleave', () => { ptrOn = 0; });
  }
  if (filmFig) for (const ev of ['play', 'playing', 'pause', 'ended']) filmFig.addEventListener(ev, () => { invalidate(); }, true);
  const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; invalidate(); if (reduced) { shown = Math.min(Math.round(rest(scrollS())), 6); } };
  mqReduce.addEventListener('change', setReduced); setReduced();
  mqNarrow.addEventListener('change', () => { measure(); invalidate(); });
  mqTall.addEventListener('change', () => { if (!mqTall.matches) off(); });
  if (motionBtn) motionBtn.addEventListener('click', () => { paused = !paused; motionBtn.textContent = paused ? 'Play motion' : 'Pause motion'; motionBtn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); wake(); });
  canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); off(); });
  rail.forEach((li, i) => { const b = li.querySelector('button'); if (b) b.addEventListener('click', () => { const r = host.getBoundingClientRect(), span = r.height - CH; scrollTo({ top: scrollY + r.top + span * (i + 1) / SMAX, behavior: reduced ? 'auto' : 'smooth' }); }); });
  // keyboard focus that comes back into the room from below: the next section covers the room's lower part at the end, so the room returns to its closing view
  host.addEventListener('focusin', (e) => { if (!host.classList.contains('is-out') || host.classList.contains('is-off') || !e.target.matches(':focus-visible')) return; const r = host.getBoundingClientRect(), span = r.height - CH; scrollTo({ top: scrollY + r.top + span * 6 / SMAX, behavior: 'auto' }); });
  if (filmFig) new MutationObserver(() => { measure(); invalidate(); }).observe(filmFig, { childList: true, subtree: true });
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  const go = () => {
    if (host.classList.contains('is-off')) return;
    host.classList.add('is-live'); ready = true; wake();
  };
  await Promise.race([Promise.all(units), new Promise((r) => setTimeout(r, 1500))]);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]);
  } catch (e) { /* the first frame compiles what is missing */ }
  // what the first frame would send to the graphics card in one long task goes up in short ones: each picture, then each thing drawn alone into a small target
  try {
    const texs = new Set(); scene.traverse((o) => { const u = o.material && o.material.uniforms; if (u) for (const k in u) { const v = u[k] && u[k].value; if (v && v.isTexture && v.image && !v.isRenderTargetTexture) texs.add(v); } });
    for (const t of texs) { renderer.initTexture(t); await slice(); }
    const warm = new THREE.WebGLRenderTarget(4, 4), kids = scene.children.filter((k) => k.visible);
    camAt(0); for (const k of kids) k.visible = false;
    try { for (const k of kids) { k.visible = true; renderer.setRenderTarget(warm); renderer.render(scene, camera); k.visible = false; await slice(); } }
    finally { for (const k of kids) k.visible = true; renderer.setRenderTarget(null); warm.dispose(); }
  } catch (e) { /* the first frame sends what is missing */ }
  go();
}
