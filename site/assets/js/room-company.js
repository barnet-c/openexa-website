/* OpenEXA: three more rooms of the building the Home opens in (the Execution Council's hall, at night).
   company   (company.html)  the building from outside: the forecourt, its lamp avenue, the lit hall; the reader's
                             scroll walks up to the green-lit door
   access    (access.html)   that door, close, beside the request form; the slip in front of it answers the form's own
                             states (a draft, a refused press, a draft that is ready, sending, submitted, not sent)
   corridor  (404.html)      an empty corridor of the hall with the lamps on, a rejected slip on its floor, and the
                             green door at its far end
   One script, a classic one: it asks for three r181 (assets/vendor/three) only after the page's load and first paint,
   by the site's root (the deployed copy serves this file from /assets/v/<hash>/js/). The hall is the Home's own
   (assets/world/hall.bin, hall-lm.webp); the new pieces are modelled and their light baked in Blender
   (tools/blender/room_company.py -> assets/room-company/). The techniques are world.js's: one pass, a wet floor that
   shows the room's mirror image, bloom and the film's curve. No frame is drawn while the stage is off screen or the
   tab is hidden. Reduced motion: no camera travel and no clock. */
(function () {
  'use strict';
  const host = document.querySelector('[data-room]');
  if (!host) return;
  const KIND = host.getAttribute('data-room'), root = document.documentElement;
  const BASE = new URL(host.getAttribute('data-room-root') || '.', document.baseURI);
  const at = (p) => new URL(p, BASE).href;
  const PIN = KIND === 'company';                                   // the stage is pinned and the scroll is the camera
  const UNTIL = host.getAttribute('data-room-until') ? document.querySelector(host.getAttribute('data-room-until')) : null;   // the section that covers a pinned room
  const covered = () => !!UNTIL && UNTIL.getBoundingClientRect().top <= 72;
  const over = () => root.classList.toggle('rc-over', !host.classList.contains('is-off') && !covered() && host.getBoundingClientRect().bottom - (PIN ? innerHeight - 118 : 0) > 120);   // r2: a pinned room hands the bar back the moment it starts to leave
  const quit = () => { host.classList.add('is-off'); host.classList.remove('is-live', 'is-on'); root.classList.remove('rc-over'); };
  addEventListener('scroll', over, { passive: true }); addEventListener('resize', over, { passive: true }); over();

  let asked = false;
  const load = () => {
    if (asked) return; asked = true;
    if (!matchMedia('(min-height: 500px)').matches) return quit();     // too short to stand in: the ordinary page
    try { if (!document.createElement('canvas').getContext('webgl2')) return quit(); } catch (e) { return quit(); }   // nothing to draw with: the still, and no library is fetched
    const lib = at('assets/vendor/three/three.module.min.js');
    // the library is two files; evaluating the first on its own keeps each start-up task short
    const go = () => import(lib).then((THREE) => boot(THREE)).catch(quit);
    import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(go, 0), go);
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

  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, u) => a + (b - a) * u;
  const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
  const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  // each piece's bake is normalised to itself; tools/blender/room_company_tone.py prints these reference whites
  const REFS = { door: 1.376, corr: 0.4524, upper: 1.4775, tower: 0.1572, post: 0.4189 };

  async function boot(THREE) {
    let sliceT = performance.now();
    const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
    const stage = host.querySelector('.rc-stage'), canvas = host.querySelector('.rc-cv');
    if (!stage || !canvas) return quit();
    let renderer;
    try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return quit(); }
    renderer.debug.checkShaderErrors = !!window.__rcDebug;
    await slice();
    const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
    const C = { agent: '#DDF3E6', lamp: '#FFDCB0', green: '#4FCB93', hot: '#7BE3B4', reject: '#D9675D', paper: '#F5F2EC', ink: '#0E1512' };
    const HALL = { h: 6.2, t: 1.4, gw: 1.15, gh: 3.7 };            // tools/blender/hall.py
    const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
    const mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
    const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
    let reduced = mqReduce.matches;
    let time = 6.0, last = 0, s = 0, sTarget = 0, shown = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, swapping = false;
    let ptrX = 0, ptrY = 0, ptrSX = 0, ptrSY = 0, ptrOn = 0, frames = 0, slow = 0, busyLast = false;
    renderer.setPixelRatio(1);
    renderer.outputColorSpace = THREE.LinearSRGBColorSpace;        // the develop pass writes display values itself
    renderer.toneMapping = THREE.NoToneMapping;
    renderer.setClearColor(0x000000, 1);
    const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
    const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(28, 1.6, 0.12, 420);
    const G = {                                                     // read by every material
      uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(40, 260) },
      uPx: { value: 1600 }, uFocus: { value: 30 }, uAp: { value: 0.02 }, uPtr: { value: new THREE.Vector4(0, 0, 0, 0) },
    };
    const GREEN = lin(C.green), HOT = lin(C.hot), AGENT = lin(C.agent), LAMP = lin(C.lamp), REJ = lin(C.reject, 2.8);
    const u = (o) => Object.assign({}, G, o);
    const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
    const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }`;
    let dirty = true;
    const waits = [];                                               // what the first frame waits for (a moment at most)
    const texLoader = new THREE.TextureLoader();
    const loadTex = (path, done) => { waits.push(new Promise((res) => texLoader.load(at(path), (t) => { t.colorSpace = THREE.SRGBColorSpace; done(t); dirty = true; res(); }, undefined, res))); };
    const getBin = (path) => fetch(at(path)).then((r) => r.ok ? r.arrayBuffer() : Promise.reject());

    // ---------------------------------------------------------------- the floor: wet black, a grid that shows only where light falls
    const floorU = u({ tHall: { value: null }, uHall: { value: 0 }, uG: { value: GREEN }, uInk: { value: lin('#060A08') }, uGrid: { value: lin('#9fc9b6') }, uPulse: { value: new THREE.Vector4(0, 0, -1, 0) }, uMark: { value: new THREE.Vector4(0, 0, 0, 0) }, uDoor: { value: 1 } });
    const makeFloor = (light) => {
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.ShaderMaterial({
        uniforms: floorU, transparent: true, depthWrite: false,
        vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
        fragmentShader: /* glsl */`
          uniform sampler2D tHall; uniform float uHall, uTime, uDoor; uniform vec3 uCam, uG, uInk, uGrid; uniform vec4 uPtr, uPulse, uMark; varying vec3 vW; ${FOG}
          const vec3 warm = vec3(1.0, 0.8, 0.55);
          vec3 hallLight(vec2 p){ vec2 huv = vec2((p.x + 32.0) / 64.0, (30.0 - p.y) / 40.0); if (uHall <= 0.0 || huv.x <= 0.0 || huv.x >= 1.0 || huv.y <= 0.0 || huv.y >= 1.0) return vec3(0.0);
            vec2 e = min(huv, 1.0 - huv); return texture2D(tHall, huv).rgb * uHall * smoothstep(0.0, 0.06, min(e.x, e.y)); }
          ${light}
          void main(){
            vec2 p = vW.xz; float d = length(uCam - vW);
            vec2 gw = fwidth(p); vec2 gg = abs(fract(p - 0.5) - 0.5) / gw; float grid = 1.0 - min(min(gg.x, gg.y) / 1.25, 1.0);
            vec2 p4 = p * 0.25; vec2 g4 = abs(fract(p4 - 0.5) - 0.5) / fwidth(p4);
            grid = grid * 0.5 + (1.0 - min(min(g4.x, g4.y) / 1.25, 1.0)) * 0.5;
            grid *= 1.0 - smoothstep(0.1, 0.45, max(gw.x, gw.y));
            float inside = 0.0; vec3 L = roomLight(p, d, inside);
            L += vec3(0.9, 1.0, 0.95) * uPtr.w * exp(-dot(p - uPtr.xz, p - uPtr.xz) / 14.0);                   // the pointer's
            float pr = length(p - uPulse.xy); L += vec3(1.0, 0.25, 0.2) * uPulse.w * exp(-pow((pr - uPulse.z) / 0.22, 2.0));
            vec3 col = uInk * 0.55 + L * (mix(0.05, 0.13, inside) + grid * mix(0.85, 0.3, inside)) * mix(vec3(1.0), uGrid, 0.35 * (1.0 - inside));
            float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0);
            float a = mix(mix(0.95, 0.8, inside), mix(0.64, 0.46, inside), pow(1.0 - ndv, mix(3.0, 1.8, inside)));   // what is under the floor is its mirror image
            float f = fogF(d);
            gl_FragColor = vec4(mix(col, uFogC, f), mix(a, 1.0, f));
          }`,
      }));
      floor.rotation.x = -Math.PI / 2; floor.renderOrder = 1; scene.add(floor);
    };

    // ---------------------------------------------------------------- points of light: agents, proposals, dust (one draw each, and one for the floor's image)
    const pointsVS = (body) => /* glsl */`
      uniform float uTime, uPx, uFocus, uAp, uMirror, uK; uniform vec3 uCam; uniform vec4 uPtr; ${FOG} ${HASH}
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
    const dust = (n, box, warmAt) => {
      const rnd = rng(99), pos = new Float32Array(n * 3);
      for (let i = 0; i < n * 3; i++) pos[i] = rnd();
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      pointsPair(geo, /* glsl */`
        void main(){
          vec3 box = vec3(${box.map((v) => v.toFixed(1)).join(', ')}); vec3 p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.4; p.y += uTime * 0.02;
          p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05;
          float warm = ${warmAt};
          finish(p, 0.03, (0.22 + warm * 1.4) * smoothstep(1.0, 3.5, length(p - uCam)), mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm));
        }`, {}, 6, false);
    };

    // ---------------------------------------------------------------- the pieces of the building (Blender: geometry + baked light)
    // materials: 0 brass, 1 deep brass, 2 stone, 3 dark metal, 4 ink. Each piece carries its own light map.
    const pieceMat = (U, mir) => new THREE.ShaderMaterial({
      uniforms: Object.assign({}, U, { uMir: { value: mir } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute float aMat; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat;
        void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`
        uniform sampler2D tLM; uniform float uHas, uGain, uMir, uStone, uPow; uniform vec2 uNear, uTopF; uniform vec3 uCam, uG; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat; ${FOG} ${HASH}
        void main(){
          if (vW.y * uMir < 0.0) discard;
          vec3 N = normalize(vN), Nl = abs(normalize(vNl)); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
          vec3 lm = vec3(0.0); if (uHas > 0.5) { lm = texture2D(tLM, vUv).rgb; lm *= pow(max(dot(lm, vec3(0.3, 0.6, 0.1)), 1e-4), uPow - 1.0) * uGain; }   // a curve on the light, its colour kept
          float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0);                                   // lit by the door's green
          lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * 0.22, 0.5), gl);                                  // green, never white
          float s = vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y;
          float fs = fwidth(s);
          float brush = 0.5 * mix(h11(floor(s * 90.0)), 0.5, smoothstep(0.2, 0.7, fs * 90.0)) + 0.3 * mix(h11(floor(s * 260.0)), 0.5, smoothstep(0.2, 0.7, fs * 260.0)) + 0.2 * mix(h11(floor(s * 31.0)), 0.5, smoothstep(0.2, 0.7, fs * 31.0));
          vec3 V = normalize(uCam - pw); float sheen = pow(1.0 - abs(dot(N, V)), 2.5);
          vec3 col;
          if (vMat < 1.5) col = lm * (0.62 + 0.62 * brush + sheen * 1.1);                                       // brass, brushed along the upright
          else if (vMat < 2.5) {                                                                              // stone, in courses
            float row = floor(vL.y / 0.875), jy = (0.5 - abs(fract(vL.y / 0.875) - 0.5)) * 0.875;
            float xo = (vL.x + vL.z + 0.75 * mod(row, 2.0)) / 1.5, jx = (0.5 - abs(fract(xo) - 0.5)) * 1.5;
            float joint = max(1.0 - smoothstep(0.004, 0.008 + fwidth(vL.y) * 1.5, jy), (1.0 - smoothstep(0.004, 0.008 + fwidth(xo) * 2.2, jx)) * (1.0 - Nl.y));
            float grain = 0.86 + 0.28 * h11(floor(vL.y * 210.0) + floor(xo) * 37.0 + row * 11.0);
            col = lm * vec3(0.33, 0.27, 0.215) * uStone * grain * (1.0 - 0.45 * joint) + lm * sheen * 0.3;
          } else if (vMat < 3.5) col = lm * vec3(0.3, 0.33, 0.31) * (0.72 + 0.56 * h11(floor(vL.y * 320.0))) + lm * sheen * 0.8 + vec3(0.006, 0.008, 0.007);
          else col = lm * 0.6 + sheen * vec3(0.012, 0.01, 0.006);
          float dC = length(uCam - pw);
          col *= uNear.x + (1.0 - uNear.x) * smoothstep(uNear.y * 0.2, uNear.y, dC);                             // what the camera brushes past stands back
          col *= 1.0 - 0.94 * smoothstep(uTopF.x, uTopF.y, pw.y);                                                 // r2: a wall's top goes into the night (no lit edge against the sky)
          gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(dC)), 1.0);
        }`,
    });
    const T4 = (x, z, ry = 0, sx = 1) => new THREE.Matrix4().makeRotationY(ry).multiply(new THREE.Matrix4().makeScale(sx, 1, 1)).setPosition(x, 0, z);
    const piece = (name, mats, gain, opt = {}) => {
      const U = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: gain }, uG: { value: GREEN }, uStone: { value: opt.stone || 1 }, uPow: { value: opt.pow || 1 }, uNear: { value: new THREE.Vector2(opt.near == null ? 0.04 : opt.near, opt.nearD || 7) }, uTopF: { value: new THREE.Vector2(...(opt.top || [99, 100])) } });
      loadTex('assets/room-company/' + name + '-lm.webp', (t) => { t.anisotropy = 4; U.tLM.value = t; U.uHas.value = 1; });
      waits.push(getBin('assets/room-company/' + name + '.bin').then((buf) => {
        const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
        for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([f[o + 3], f[o + 4]], i * 2); mt[i] = f[o + 5]; }
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
        const a = new THREE.InstancedMesh(geo, pieceMat(U, 1), mats.length), b = new THREE.InstancedMesh(geo, pieceMat(U, -1), mats.length);
        mats.forEach((m, i) => a.setMatrixAt(i, m)); b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; scene.add(a, b); dirty = true;
      }).catch(() => {}));
      return U;
    };
    // the Home's hall, as world.js draws it
    const hall = () => {
      const hallU = u({ tLM: { value: null }, uHas: { value: 0 }, uGain: { value: 1.45 } });
      const hallMat = (mirror) => new THREE.ShaderMaterial({
        uniforms: Object.assign({}, hallU, { uDim: { value: mirror ? 0.42 : 1 } }), side: THREE.DoubleSide,
        vertexShader: /* glsl */`varying vec3 vW, vN; varying vec2 vUv; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
        fragmentShader: /* glsl */`
          uniform sampler2D tLM; uniform float uHas, uGain, uDim; uniform vec3 uCam; varying vec3 vW, vN; varying vec2 vUv; ${FOG} ${HASH}
          void main(){
            vec3 N = normalize(vN); vec3 pw = vec3(vW.x, abs(vW.y), vW.z);
            vec3 lm = vec3(0.0);
            if (uHas > 0.5) { lm = texture2D(tLM, vUv).rgb; lm *= mix(1.0, 0.3, clamp((lm.g - lm.r) * 4.0, 0.0, 1.0)); }
            float dC = length(uCam - pw);
            if (pw.z > 0.02 && pw.y < 4.9 && dC < 16.0) { float f = 0.1 + 0.9 * exp(-pow(pw.x / 8.5, 2.0)); lm = mix(vec3(0.80, 0.50, 0.17) * f * (0.05 + mix(0.62, 0.4, step(0.5, abs(N.x))) * smoothstep(0.3, 4.7, pw.y)), lm, smoothstep(7.0, 16.0, dC)); }
            float s = pw.x * abs(N.z) + pw.z * abs(N.x) + (pw.x + pw.z) * abs(N.y);
            float fs = fwidth(s);
            float brush = 0.5 * mix(h11(floor(s * 90.0)), 0.5, smoothstep(0.2, 0.7, fs * 90.0)) + 0.3 * mix(h11(floor(s * 260.0)), 0.5, smoothstep(0.2, 0.7, fs * 260.0)) + 0.2 * mix(h11(floor(s * 31.0)), 0.5, smoothstep(0.2, 0.7, fs * 31.0));
            vec3 V = normalize(uCam - pw); float ndv = abs(dot(N, V));
            float sheen = pow(1.0 - ndv, 2.5);
            vec3 col = lm * uGain * (0.62 + 0.62 * brush) + lm * sheen * 1.6;
            float jamb = step(abs(pw.x), 1.35) * step(pw.y, 3.9) * step(-1.5, pw.z) * step(pw.z, 0.5) * step(abs(N.z), 0.5);
            float eg = exp(-abs(pw.z - 0.42) * 2.4) + exp(-abs(pw.z + 1.3) * 2.4);
            col = mix(col, vec3(0.06, 0.46, 0.25) * (0.035 + 0.3 * eg) * (0.5 + 0.7 * brush) * (0.55 + 0.45 * smoothstep(3.9, 0.0, pw.y)) * (0.1 + 0.9 * smoothstep(1.2, 7.5, dC)), jamb);
            col *= 0.14 + 0.86 * smoothstep(0.5, 3.0, dC);
            gl_FragColor = vec4(mix(col * uDim, uFogC, fogF(dC)), 1.0);
          }`,
      });
      waits.push(getBin('assets/world/hall.bin').then((buf) => {
        const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2);
        for (let i = 0; i < n; i++) { pos.set([f[1 + i * 5], f[2 + i * 5], f[3 + i * 5]], i * 3); uv.set([f[4 + i * 5], f[5 + i * 5]], i * 2); }
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.computeVertexNormals();
        const a = new THREE.Mesh(geo, hallMat(false)), b = new THREE.Mesh(geo, hallMat(true)); b.scale.y = -1;
        a.frustumCulled = b.frustumCulled = false; scene.add(a, b); dirty = true;
      }).catch(() => {}));
      loadTex(phone ? 'assets/world/hall-lm-1k.webp' : 'assets/world/hall-lm.webp', (t) => { t.anisotropy = 4; hallU.tLM.value = t; hallU.uHas.value = 1; });
    };
    const hallFloor = (k) => loadTex('assets/world/hall-floor.webp', (t) => { t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; floorU.tHall.value = t; floorU.uHall.value = k; });

    // light that is a thing: strips, veils. All additive; `mirror` adds its image in the floor.
    const glowMat = (color, k, extra = {}) => new THREE.MeshBasicMaterial(Object.assign({ color: new THREE.Color(color.x * k, color.y * k, color.z * k), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, forceSinglePass: true }, extra));
    const strip = (a, b, w, h, color, k, mirror = true) => {
      const g = new THREE.BoxGeometry(Math.abs(b[0] - a[0]) || w, Math.abs(b[1] - a[1]) || h, Math.abs(b[2] - a[2]) || w);
      const m = new THREE.Mesh(g, glowMat(color, k)); m.position.set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2); m.renderOrder = 3; scene.add(m);
      if (mirror) { const mm = new THREE.Mesh(g, glowMat(color, k * 0.07)); mm.position.copy(m.position); mm.position.y *= -1; mm.renderOrder = 3; scene.add(mm); }
      return m;
    };
    // the gate at (0, 0, z0): green on its inner edges, a scan line on the threshold, a veil in its depth
    const gate = (z0, k = 1) => {
      const g = [];
      for (const z of [0.42, -HALL.t + 0.1]) for (const sd of [-1, 1]) g.push(strip([sd * (HALL.gw - 0.02), 0.05, z0 + z], [sd * (HALL.gw - 0.02), HALL.gh - 0.03, z0 + z], 0.03, 0.03, GREEN, 2.4 * k));
      g.push(strip([-HALL.gw, HALL.gh - 0.02, z0 + 0.42], [HALL.gw, HALL.gh - 0.02, z0 + 0.42], 0.03, 0.03, GREEN, 2.4 * k));
      const scan = strip([-HALL.gw + 0.05, 0.03, z0 + 0.2], [HALL.gw - 0.05, 0.03, z0 + 0.2], 0.04, 0.02, HOT, 2.5 * k, false);
      const veil = new THREE.Mesh(new THREE.PlaneGeometry(HALL.gw * 2, HALL.gh), glowMat(GREEN, 0.05 * k)); veil.position.set(0, HALL.gh / 2, z0 - 0.2); veil.renderOrder = 3; scene.add(veil); g.push(veil);
      return { glow: g, base: g.map((m) => m.material.color.clone()), scan };
    };
    // boxes by the hundred, each a light (one draw, and its image)
    const boxes = (n, mirrorK = 0.8) => {
      const geo = new THREE.BoxGeometry(1, 1, 1);
      const col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); geo.setAttribute('aCol', col);
      const mk = (mir) => new THREE.ShaderMaterial({ uniforms: u({ uMir: { value: mir }, uMK: { value: mirrorK } }), side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true,
        vertexShader: /* glsl */`attribute vec4 aCol; varying vec3 vW; varying vec4 vCol; void main(){ vCol = aCol; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
        fragmentShader: /* glsl */`uniform vec3 uCam; uniform float uMir, uMK; varying vec3 vW; varying vec4 vCol; ${FOG}
          void main(){ if (vW.y * uMir < 0.0) discard; vec3 col = vCol.rgb * vCol.a * (0.04 + 0.96 * smoothstep(1.2, 5.0, length(uCam - vW)));
            gl_FragColor = vec4(col * (1.0 - fogF(length(uCam - vW))) * (uMir < 0.0 ? uMK : 1.0), 1.0); }` });
      const a = new THREE.InstancedMesh(geo, mk(1), n), b = new THREE.InstancedMesh(geo, mk(-1), n);
      b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; a.renderOrder = b.renderOrder = 3; scene.add(a, b);
      const M = a.instanceMatrix.array; M.fill(0);
      return {
        put(i, x, y, z, sx, sy, sz) { const o = i * 16; M[o] = sx; M[o + 5] = sy; M[o + 10] = sz; M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; },
        tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
        done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; },
      };
    };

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
      uExposure: { value: 1.0 }, uBloom: { value: 0.62 }, uStreak: { value: 0.16 }, uGrain: { value: 0.018 }, uVig: { value: 0.5 }, uFrame: { value: 0 },
      uFade: { value: 0 }, uEnd: { value: 0 }, uInk: { value: lin(C.ink) }, uScrim: { value: new THREE.Vector4(0, 0, 0, 0) }, uSide: { value: 1 }, uTop: { value: 0.08 },
    };
    const developMat = fsMat(devU, /* glsl */`
        uniform sampler2D tScene, tBloom, tStreak; uniform vec2 uRes; uniform float uExposure, uBloom, uStreak, uGrain, uVig, uFrame, uFade, uEnd; uniform vec4 uScrim; uniform vec3 uInk; uniform float uSide, uTop; varying vec2 vUv;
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
          float sc = (1.0 - smoothstep(uScrim.x, uScrim.y, uSide > 0.0 ? vUv.x : 1.0 - vUv.x)) * uScrim.z + (1.0 - smoothstep(uScrim.w * 0.35, uScrim.w + 1e-4, vUv.y)) * step(1e-3, uScrim.w) * 0.88;
          c *= 1.0 - clamp(sc, 0.0, 0.9);                                                 // where the words stand, the room is quieter
          c *= 1.0 - 0.9 * smoothstep(1.0 - uTop * 3.2, 1.0 - uTop * 0.8, vUv.y);             // and under the page's own bar (r2: its links never on lit brass)
          c *= uExposure * 1.2;
          c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));   // the darks lean to the brand's ink green
          c = film(c);
          float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
          vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
          c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
          c = mix(c, uInk, uFade);                                                        // the room stands back as the page below rises over it
          c = mix(c, uInk, uEnd * (1.0 - smoothstep(0.02, 0.5, vUv.y)));                   // and its foot becomes the ink the page below stands on
          c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
          float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
          c += n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l))) * (1.0 - uFade * 0.6);
          gl_FragColor = vec4(c, 1.0);
        }`);
    let W = 2, H = 2, CW = 1, CH = 1, quality = 1, sceneRT = null, bd = [], bu = [], sk = [];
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
      const nav = document.querySelector('.nav'); devU.uTop.value = nav && CH ? Math.min(0.14, nav.getBoundingClientRect().height / CH) : 0.08;
    }
    function develop() {
      brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
      for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
      for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
      const sw4 = 1 / sk[0].width; const hb = (src, dst, k, hot) => { blurMat.uniforms.tex.value = src.texture; blurMat.uniforms.dir.value.set(sw4 * k, 0); blurMat.uniforms.hot.value = hot; pass(blurMat, dst); };
      hb(bd[1], sk[0], 1.5, 1); hb(sk[0], sk[1], 4, 0); hb(sk[1], sk[0], 9, 0); hb(sk[0], sk[1], 20, 0);
      devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.tStreak.value = sk[1].texture; devU.uFrame.value = (frames++) % 4096;
      devU.uGrain.value = reduced || paused ? 0.012 : 0.018;
      pass(developMat, null);
    }

    // ---------------------------------------------------------------- the camera's line: [station, position, target, field of view]
    const cr = (out, a, b, c, d, t) => { const t2 = t * t, t3 = t2 * t; for (const k of ['x', 'y', 'z']) out[k] = 0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t3); return out; };
    const cp = new THREE.Vector3(), ct = new THREE.Vector3(), tmp = new THREE.Vector3(); let cfov = 28, KEYS = [];
    const keys = (list) => { KEYS = list.map((k) => ({ s: k[0], p: new THREE.Vector3(...k[1]), t: new THREE.Vector3(...k[2]), f: k[3] })); };
    function camAt(sw) {
      let i = 0; while (i < KEYS.length - 2 && sw >= KEYS[i + 1].s) i++;
      const a = KEYS[i], b = KEYS[Math.min(i + 1, KEYS.length - 1)], t = b === a ? 0 : clamp((sw - a.s) / (b.s - a.s));
      const p0 = KEYS[Math.max(i - 1, 0)], p3 = KEYS[Math.min(i + 2, KEYS.length - 1)];
      cr(cp, p0.p, a.p, b.p, p3.p, t); cr(ct, p0.t, a.t, b.t, p3.t, t); cfov = lerp(a.f, b.f, t * t * (3 - 2 * t));
    }

    const motionBtn = host.querySelector('.rc-motion');
    const tags = Array.from(host.querySelectorAll('.rc-tag'));
    const tagW = tags.map(() => 0);
    // a label that rides on a thing: beside it, on the side where it fits
    const placeTag = (i, p, o) => {
      const el = tags[i]; if (!el) return;
      if (o > 0.02) {
        tmp.copy(p).project(camera);
        if (tmp.z >= 1 || Math.abs(tmp.x) > 0.98 || Math.abs(tmp.y) > 0.94) o = 0;
        else {
          if (!tagW[i]) tagW[i] = el.offsetWidth;
          const w = tagW[i], px = (tmp.x * 0.5 + 0.5) * CW, py = (-tmp.y * 0.5 + 0.5) * CH, pad = 12;
          const fitR = px + 20 + w <= CW - pad, fitL = px - 20 - w >= pad;
          let x = px + 20, y = py - 15, side = '';
          if (!fitR && fitL) { x = px - 20 - w; side = 'is-l'; } else if (!fitR) { x = clamp(px - w / 2, pad, Math.max(pad, CW - pad - w)); y = py + 22; side = 'is-c'; }
          if (el._side !== side) { el.classList.remove('is-l', 'is-c'); if (side) el.classList.add(side); el._side = side; }
          el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    };
    const tagText = (i, a, b, cls) => { const el = tags[i]; if (!el || el._t === a + '|' + b + '|' + cls) return; el._t = a + '|' + b + '|' + cls; el.firstElementChild.textContent = a; el.lastElementChild.textContent = b; el.lastElementChild.hidden = !b; el.classList.toggle('is-ok', cls === 'ok'); el.classList.toggle('is-r', cls === 'r'); tagW[i] = 0; };

    // ================================================================ the rooms: { smax, lens, cam(sv, t), update(t, sv, dt), dom(sv) }
    // ---------------------------------------------------------------- Company: the building from outside
    async function company() {
      const AVX = 6.0, P0 = 12, PSTEP = 10, NPOST = 7;              // the avenue's lamp standards: x, first z, spacing, pairs
      const MARKS = [[58, 'IDEA'], [46, 'FORMATION'], [34, 'NOW'], [22, 'NEXT']];   // the story's four steps: a brass line across the avenue at each (17 Dec r2: the floor lettering left; the frame's edge cut it)
      makeFloor(/* glsl */`
        vec3 roomLight(vec2 p, float d, out float inside){
          inside = 0.0; vec3 L = hallLight(p);
          float pz = mod(p.y - ${(P0 - PSTEP / 2).toFixed(1)}, ${PSTEP.toFixed(1)}) - ${(PSTEP / 2).toFixed(1)}, px = abs(p.x) - ${(AVX - 1.09).toFixed(2)};
          L += warm * step(${(P0 - PSTEP / 2).toFixed(1)}, p.y) * step(p.y, ${(P0 + (NPOST - 0.5) * PSTEP).toFixed(1)}) * 1.5 * exp(-(px * px + pz * pz) / 4.6);   // a pool under each lamp of the avenue
          L += warm * 0.55 * exp(-(pow(abs(p.x) - 27.2, 2.0) * 0.07 + pow(p.y - 2.2, 2.0) * 0.3));                                     // the end blocks' uplights
          L += vec3(0.86, 1.0, 0.92) * 0.05 * step(8.0, abs(p.x)) * exp(-max(d - 6.0, 0.0) / 26.0);                                   // the agents'
          float mz = abs(p.y - uMark.x); L += mix(warm, uG * 2.0, uMark.y) * uMark.z * step(abs(p.x), 4.4) * exp(-mz * mz * 0.5) * 0.7;      // the step the story stands on
          return L;
        }`);
      hall(); hallFloor(1.25);
      const E = 3.2;
      { const up = []; for (let k = -8; k <= 8; k++) up.push(T4(k * 2.6, 0)); piece('upper', up, REFS.upper * E * 0.62, { stone: 1.5, pow: 1.35 }); }   // r2: night first, the fins in pools, not a lit wall
      piece('tower', [T4(-27.2, 0), T4(27.2, 0)], REFS.tower * E, { stone: 1.4 });
      { const ps = []; for (let i = 0; i < NPOST; i++) { ps.push(T4(-AVX, P0 + i * PSTEP), T4(AVX, P0 + i * PSTEP, 0, -1)); } piece('post', ps, REFS.post * E * 0.8, { stone: 1.6, near: 0.3, nearD: 3 }); }
      const gt = gate(0);
      await slice();
      // lights that are things: the lamps of the avenue, the windows of the upper storey, the uplights
      const lamps = boxes(NPOST * 2 + 17 + 6);
      for (let i = 0; i < NPOST; i++) for (const sd of [-1, 1]) { const j = i * 2 + (sd > 0 ? 1 : 0); lamps.put(j, sd * (AVX - 1.09), 4.07, P0 + i * PSTEP, 0.56, 0.02, 0.18); lamps.tint(j, LAMP, 2.8); }
      for (let k = -8; k <= 8; k++) { const j = NPOST * 2 + k + 8; lamps.put(j, k * 2.6, 10.8, -2.96, 1.6, 6.1, 0.01); lamps.tint(j, lin('#FFC98A'), 0.05 + 0.05 * Math.abs(Math.sin(k * 12.9898))); }
      { let j = NPOST * 2 + 17; for (const sd of [-1, 1]) for (const dx of [-1.5, 0, 1.5]) { lamps.put(j, sd * 27.2 + dx, 0.03, 1.75, 0.3, 0.02, 0.12); lamps.tint(j, LAMP, 2.2); j++; } }
      lamps.done();
      const lines = boxes(MARKS.length);                           // a brass line across the avenue at each step
      const haze = u({ uK: { value: 0.05 } });
      { const hz = new THREE.Mesh(new THREE.PlaneGeometry(150, 44), new THREE.ShaderMaterial({ uniforms: haze, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
          vertexShader: /* glsl */`varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
          fragmentShader: /* glsl */`uniform float uK, uTime; varying vec3 vP;
            void main(){ float x = vP.x, y = vP.y + 22.0; float a = exp(-x * x / 620.0) * exp(-pow(max(y - 3.0, 0.0), 2.0) / 150.0) * smoothstep(0.0, 2.2, y);
              a += 0.5 * exp(-x * x / 60.0) * exp(-pow(y - 3.0, 2.0) / 9.0);
              a *= 0.9 + 0.1 * sin(uTime * 0.23 + x * 0.21);
              gl_FragColor = vec4(vec3(1.0, 0.72, 0.38) * a * uK, 1.0); }` }));
        hz.position.set(0, 22, 1.2); hz.renderOrder = 7; scene.add(hz); }
      await slice();
      // agents: narrow, one job each, in ranks on both sides of the avenue
      const A = [];
      { const rnd = rng(808), step = 0.6, NX = 260, NZ = 190, keep = phone ? 0.5 : 1;
        for (let j = 0; j < NZ; j++) {
          if (j % 24 >= 22) continue;
          const z = 8.5 + j * step, thin = 0.94 - 0.5 * sstep(50, 120, z);
          for (let i = 0; i < NX; i++) {
            const x = (i - NX / 2 + 0.5) * step, ax = Math.abs(x), cc = Math.floor(ax / step);
            if (ax < 8.2 || (cc - 13) % 24 >= 22) continue;
            if (rnd() > thin * keep) continue;
            A.push(x + (rnd() - 0.5) * 0.05, z + (rnd() - 0.5) * 0.05, 0.75 + 1.6 * Math.pow(rnd(), 2.2), rnd() * 6.283, 0.5 + rnd() * 1.4, rnd());
          }
        } }
      await slice();
      const NA = A.length / 6; let props = [];
      { const pos = new Float32Array(NA * 3), seed = new Float32Array(NA * 4);
        for (let i = 0; i < NA; i++) { pos[i * 3] = A[i * 6]; pos[i * 3 + 2] = A[i * 6 + 1]; seed.set([A[i * 6 + 2], A[i * 6 + 3], A[i * 6 + 4], A[i * 6 + 5]], i * 4); }
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(seed, 4));
        pointsPair(geo, /* glsl */`
          attribute vec4 aSeed; uniform vec3 uCol;
          void main(){
            vec3 p = position; p.y = 0.34 + 0.035 * sin(uTime * aSeed.z + aSeed.y);
            float tw = 0.8 + 0.2 * sin(uTime * aSeed.z * 1.7 + aSeed.y * 3.1);
            vec2 dp = p.xz - uPtr.xz; float near = uPtr.w * exp(-dot(dp, dp) / 9.0);
            float wave = exp(-pow((length(p.xz) - mod(uTime * 9.0, 190.0)) / 5.0, 2.0));                    // a breath that leaves the door and crosses the ranks
            vec3 c = mix(uCol, vec3(1.0, 0.93, 0.8), step(0.93, aSeed.w) * 0.6);
            c = mix(c, vec3(0.31, 0.89, 0.6), step(aSeed.w, 0.125) * 0.85);                                 // twelve in ninety-six are green, as on the page's old plate
            finish(p, 0.19, aSeed.x * tw * 0.62 * (1.0 + near * 4.0 + wave * 0.8), c);
          }`, { uCol: { value: AGENT } }, 4); }
      await slice();
      { const NP = phone ? 220 : 520, TAIL = 8, rnd = rng(4242), from = new Float32Array(NP * TAIL * 3), sd = new Float32Array(NP * TAIL * 4);
        for (let i = 0; i < NP; i++) {
          let a; do { a = Math.floor(rnd() * NA); } while (A[a * 6 + 1] > 70 || Math.abs(A[a * 6]) > 48);
          const ph = rnd(), sp = 0.04 + rnd() * 0.035, lift = rnd();
          for (let k = 0; k < TAIL; k++) { const o = (i * TAIL + k); from.set([A[a * 6], 0.36, A[a * 6 + 1]], o * 3); sd.set([ph, sp, lift, k], o * 4); }
        }
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(from, 3)); geo.setAttribute('aSeed', new THREE.BufferAttribute(sd, 4));
        props = pointsPair(geo, /* glsl */`
          attribute vec4 aSeed; uniform vec3 uCol;
          void main(){
            float ph = fract(uTime * aSeed.y + aSeed.x) - aSeed.w * 0.0042;
            float uu = clamp(ph, 0.0, 1.0); float e = uu * uu * (3.0 - 2.0 * uu);
            vec3 P0 = position, P2 = vec3((aSeed.z - 0.5) * 0.5, 1.25, 5.0);
            vec3 P1 = vec3(P0.x * 0.42, 5.0 + aSeed.z * 5.5 + P0.z * 0.07, max(P0.z * 0.6, 9.0));
            vec3 p = mix(mix(P0, P1, e), mix(P1, P2, e), e);
            float a = smoothstep(0.0, 0.06, ph) * (1.0 - smoothstep(0.8, 0.99, ph)) * (1.0 - aSeed.w * 0.12);
            a *= smoothstep(2.5, 10.0, length(uCam - p)); finish(p, 0.085 - aSeed.w * 0.006, 1.25 * a, uCol);
          }`, { uCol: { value: lin('#FFF1D8') } }, 5); }
      dust(phone ? 500 : 1100, [44, 9, 44], 'exp(-(p.x * p.x * 0.004 + p.z * p.z * 0.02))');

      const WIDE = [
        [0.00, [-19.0, 2.6, 104.0], [-5.5, 7.6, 0.0], 25],         // the first screen: the building across the forecourt, right of the heading, low among the ranks
        [0.55, [-7.0, 4.4, 86.0], [0.6, 5.0, 0.0], 27],            // over to the avenue
        [1.00, [-1.5, 1.75, 66.0], [-6.5, 3.3, 0.0], 30],          // on the avenue: the story's four steps lie ahead, the door right of the words
        [1.55, [1.2, 1.7, 40.0], [-4.2, 3.0, 0.0], 32],            // walking them
        [2.00, [-2.6, 1.6, 17.0], [0.2, 2.5, 0.0], 34],            // at the door
      ], TALL = [                                                  // an upright screen stands on the avenue from the start: the front rises over it
        [0.00, [-7.4, 2.3, 62.0], [0.5, 3.6, 0.0], 27],            // r3: the lit storey, the door and the ranks in the upper half (lensNarrow), the words below
        [0.55, [-4.0, 3.0, 54.0], [0.3, 3.4, 0.0], 27],
        [1.00, [-1.2, 1.75, 45.0], [0.2, 2.8, 0.0], 28],
        [1.55, [0.8, 1.7, 30.0], [0.0, 2.3, 0.0], 29],
        [2.00, [-1.5, 1.6, 15.5], [0.1, 1.7, 0.0], 31],
      ];
      let tall = null; const rekey = () => { const t = CW < CH * 0.8; if (t !== tall) { tall = t; keys(t ? TALL : WIDE); } };
      rekey();
      const first = host.querySelector('.rc-first'), story = host.querySelector('.rc-story'), foot = host.querySelector('.rc-foot'), nav = document.querySelector('.nav');
      const show = (el, o, y) => { el.style.opacity = o.toFixed(3); el.style.transform = reduced || y == null ? 'none' : `translate3d(0,${y.toFixed(1)}px,0)`; };
      return {
        smax: 2, lens: [0.7, 0.47], lensNarrow: [0.5, 0.26],          // r3: on an upright screen the picture's centre stands high, above the words
        cam(sv, t) {
          rekey(); camAt(sv);
          const idle = reduced ? 0 : 1, wide = (1 - sstep(0.1, 0.8, sv)) * (tall ? 0.35 : 1);
          cp.x += Math.sin(t * 0.21) * (0.2 + 1.4 * wide) * idle + ptrSX * (0.7 + 1.5 * wide); cp.y += Math.sin(t * 0.17 + 1.3) * (0.05 + 0.14 * wide) * idle + ptrSY * 0.3; ct.x += Math.sin(t * 0.13 + 2.0) * 0.12 * idle;
          cp.z -= wide * idle * 1.4 * Math.sin(t * 0.05); cp.y = Math.max(cp.y, 0.5);
          const far = 1 - sstep(0.9, 1.8, sv); G.uFogNF.value.set(lerp(30, 110, far), lerp(170, 560, far));
          G.uAp.value = lerp(0.024, 0.012, sstep(0.15, 0.9, sv));
          haze.uK.value = 0.06 * sstep(8, 40, cp.z);
          for (const m of props) m.material.uniforms.uK.value = lerp(0.5, 1, sstep(0.3, 0.9, sv)) * (1 - 0.8 * sstep(1.5, 1.9, sv));
          { const gk = 0.1 + 0.9 * sstep(2.2, 8.0, Math.hypot(cp.x, cp.z + 0.4)); gt.glow.forEach((m, i) => m.material.color.copy(gt.base[i]).multiplyScalar(gk)); }
        },
        update(t, sv) {
          // the step the story stands on: Idea and Formation are behind, Now is lit green, Next is ahead
          MARKS.forEach(([z], i) => { const now = i === 2, next = i === 3; lines.put(i, 0, 0.012, z, 8.2, 0.012, 0.03); lines.tint(i, now ? HOT : LAMP, (now ? 1.5 + 0.3 * Math.sin(t * 1.7) : next ? 0.14 : 0.5) * sstep(0.35, 0.8, sv)); });
          lines.done();
          floorU.uMark.value.set(MARKS[2][0], 1, 0.9 * sstep(0.5, 0.9, sv), 0);
          gt.scan.material.color.setRGB(HOT.x, HOT.y, HOT.z).multiplyScalar(1.2 + 0.5 * Math.sin(t * 0.9));
          return true;
        },
        dom(sv) {
          const narrow = mqNarrow.matches;
          const ho = narrow ? 1 - sstep(0.64, 0.8, sv) : 1 - sstep(0.34, 0.48, sv);   // r3: the heading has left before the story stands in the frame (no half-faded heading over the story); an upright screen sets the story low in its panel: it shows later there
          const so = narrow ? sstep(0.68, 0.78, sv) : sstep(0.46, 0.56, sv);          // whole before it clears the line above the foot   // r2: the story rises into its place with the page's own scroll, is read on the way, stands beside the door and leaves with the room (no screen of the walk without words)
          if (first) {
            const up = sv * (narrow ? 200 : 320), nh = nav ? nav.offsetHeight : 64;
            show(first, ho, -up); first.style.pointerEvents = ho < 0.05 ? 'none' : '';
            const clip = !reduced && sv > 0.01 ? `inset(${(nh + up).toFixed(0)}px 0 0 0)` : '';   // as it drifts up it goes under the bar, never across it
            if (first._clip !== clip) { first.style.clipPath = clip; first._clip = clip; }
          }
          if (story) {
            // while it rises, the story comes up out of the line above the room's foot, never across the caption; as the room
            // leaves, it goes under the page's bar and fades (it never runs through the bar's words)
            const r = story.getBoundingClientRect(), lim = CH - (foot ? foot.offsetHeight + 24 : 64), cut = r.bottom - lim, nh = nav ? nav.offsetHeight : 64;
            const o = so * (1 - sstep(0, 0.22, -r.top / CH));
            show(story, o); story.classList.toggle('is-in', o > 0.05);   // still in the keyboard's order while unseen: focus brings it (below)
            // r3: while it rises it comes up out of the dark above the caption (a soft edge, never letters cut by a line)
            const clip = r.top < 0 ? `inset(${(nh - r.top).toFixed(0)}px 0 0 0)` : '';
            const mask = cut > 1 && r.top > 0 ? `linear-gradient(0deg, transparent ${cut.toFixed(0)}px, #000 ${(cut + 120).toFixed(0)}px)` : '';
            if (story._clip !== clip) { story.style.clipPath = clip; story._clip = clip; }
            if (story._mask !== mask) { story.style.maskImage = mask; story.style.webkitMaskImage = mask; story._mask = mask; }
          }
          devU.uSide.value = 1;
          if (narrow) devU.uScrim.value.set(0, 0, 0, 0.74 * Math.max(so, 0.7 * ho));
          else devU.uScrim.value.set(0.1 + 0.3 * so, 0.66 + 0.1 * so, Math.max(0.95 * so, 0.7 * ho), 0);   // r2: the story's whole column, its right-hand steps too, on a ground
          devU.uFade.value = 0; devU.uEnd.value = sstep(1.72, 2.0, sv);   // r2: at the door the floor sinks into the ink of the page below (no edge where the room ends)
          host.classList.toggle('at-top', sv < 0.2); host.classList.toggle('is-out', sv > 1.8);
        },
      };
    }

    // ---------------------------------------------------------------- Request access: the door, close
    async function access() {
      makeFloor(/* glsl */`
        vec3 roomLight(vec2 p, float d, out float inside){
          inside = step(p.y, 0.0); vec3 L = hallLight(p) * step(0.0, p.y);
          L += uG * uDoor * 0.9 * exp(-(p.x * p.x * 0.9 + pow(p.y - 0.4, 2.0) * 0.1)) * step(-1.4, p.y);          // green from the door, across its sill
          L += uG * 0.35 * step(p.y, -1.4) * exp(-pow(abs(mod(p.x + 1.5, 3.0) - 1.5), 2.0) * 5.0) * exp(-abs(p.y + 15.0) / 2.6) * step(abs(p.x), 7.6);   // and, far inside, from the boundary's openings
          return L;
        }`);
      hallFloor(1.3);
      piece('door', [T4(0, 0)], REFS.door * 1.9, { near: 0.5, nearD: 3, pow: 1.25, top: [4.9, 6.4] });
      const gt = gate(0, 0.6);
      // far inside, the boundary: five openings lit green from their jambs (the Home's third station, seen from the door)
      const far = boxes(10 + 8, 0.5), jg = lin('#2FA873');
      [-6, -3, 0, 3, 6].forEach((x, l) => [-1, 1].forEach((sd, k) => { far.put(l * 2 + k, x + sd * 0.372, 1.23, -15.4, 0.012, 2.26, 0.84); far.tint(l * 2 + k, jg, 0.55); }));
      for (let k = 0; k < 8; k++) { const x = -10.5 + k * 3; far.put(10 + k, x, 0.012, -14.4, 0.2, 0.012, 0.1); far.tint(10 + k, LAMP, 1.5); }
      far.done();
      const slip = boxes(2, 0.22);                                   // the request, and its short tail
      dust(phone ? 260 : 600, [20, 7, 20], 'exp(-(p.x * p.x * 0.02 + pow(p.z - 1.5, 2.0) * 0.05))');
      const CAMX = -2.3, CAMZ = 12.8, Z0 = 4.4, Z1 = 1.05;            // the slip waits on the line from the eye to the door
      keys([[0, [CAMX, 1.55, CAMZ], [0.0, 2.75, 0.0], 33], [1, [CAMX, 1.55, CAMZ], [0.0, 2.75, 0.0], 33]]);

      // the form's own states, read from the page (access.js is not changed): nothing here says more than the form does
      const box = document.querySelector('.access-form'), form = box && box.querySelector('form[data-access]'), ok = box && box.querySelector('.form-ok');
      const FIELDS = ['name', 'email', 'organization', 'role', 'assets', 'message'];
      let state = 'draft', since = 0, filled = 0, nowT = 0;
      const read = () => {
        if (!form) return 'draft';
        const err = form.querySelector('[data-form-error]');
        if (ok && ok.classList.contains('show')) { const mail = ok.querySelector('[data-mailto]'); return mail && !mail.hidden ? 'ready' : 'sent'; }
        if (form.getAttribute('aria-busy') === 'true') return 'sending';
        if (err && !err.hidden) return 'failed';
        if (form.querySelector('[aria-invalid="true"]')) return 'refused';
        return 'draft';
      };
      const count = () => { if (!form) return; let k = 0; for (const f of FIELDS) { const el = form.elements.namedItem(f); if (el && String(el.value || '').trim()) k++; } const a = form.elements.namedItem('accredited'); if (a && a.checked) k++; filled = k / (FIELDS.length + 1); dirty = true; };
      const sync = () => { const st = read(); if (st !== state) { state = st; since = nowT; host.setAttribute('data-door', st); dirty = true; } count(); };
      if (box && form) { new MutationObserver(sync).observe(box, { subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'aria-busy', 'aria-invalid'] }); form.addEventListener('input', count); form.addEventListener('change', count); }
      sync();
      const TAG = { draft: ['Draft', 'Not sent', ''], refused: ['Draft', 'Not sent', 'r'], ready: ['Draft ready', 'Not sent', ''], sending: ['Sending', '', ''], sent: ['Submitted', '', 'ok'], failed: ['Not sent', '', 'r'] };
      const sp = new THREE.Vector3(0, 1.25, Z0), tagP = new THREE.Vector3(); let sk0 = 0.4, red = 0, gone = 0, scanK = 1.2;
      const PAPERHOT = lin('#FFF1D8', 1.25);
      return {
        smax: 1, lens: [0.26, 0.52], lensNarrow: [0.5, 0.56], state: () => state,
        cam(sv, t) {
          camAt(sv);
          const idle = reduced ? 0 : 1;
          cp.x += Math.sin(t * 0.19) * 0.22 * idle + ptrSX * 0.6; cp.y += Math.sin(t * 0.15 + 1.3) * 0.05 * idle + ptrSY * 0.2; ct.x += Math.sin(t * 0.11 + 2.0) * 0.06 * idle;
          G.uFogNF.value.set(18, 120); G.uAp.value = 0.008;
        },
        update(t, sv, dt) {
          nowT = t; const age = t - since, e = 1 - Math.exp(-dt * 2.6);
          // where the slip stands: a draft waits before the door; a draft that is ready, or being sent, stands on the threshold; one that was submitted goes in
          const wantZ = state === 'ready' || state === 'sending' ? Z1 : state === 'sent' ? -7.5 : state === 'failed' ? 3.0 : Z0;
          if (reduced) sp.z = wantZ; else sp.z += (wantZ - sp.z) * (state === 'sent' ? 1 - Math.exp(-dt * 0.9) : e);
          const wantK = state === 'draft' || state === 'refused' ? 0.3 + 0.75 * filled : 1.15;
          sk0 += (wantK - sk0) * e; sp.x = CAMX * (1 - (CAMZ - sp.z) / CAMZ) * clamp((sp.z - Z1) / (Z0 - Z1));
          red += (((state === 'refused' && age < 2.4) || state === 'failed' ? 1 : 0) - red) * (1 - Math.exp(-dt * 6));
          gone = state === 'sent' ? sstep(-3, -7, sp.z) : 0;
          const bob = reduced ? 0 : 0.03 * Math.sin(t * 1.3), y = 1.25 + bob, c = red > 0.5 ? REJ : PAPERHOT;
          slip.put(0, sp.x, y, sp.z, 0.3, 0.4, 0.02); slip.tint(0, c, sk0 * (red > 0.5 ? 0.5 : 1) * (1 - gone));
          const tl = clamp(Math.abs(wantZ - sp.z) * 1.4, 0, 2.4) * (wantZ < sp.z ? 1 : 0);
          slip.put(1, sp.x, y, sp.z + 0.02 + tl / 2, 0.022, 0.006, Math.max(tl, 0.001)); slip.tint(1, c, tl > 0.01 ? sk0 * 0.4 * (1 - gone) : 0);
          slip.done();
          const wantS = state === 'ready' ? 2.6 + 1.4 * Math.sin(t * 2.4) : state === 'sending' ? 3.5 + 2.5 * Math.sin(t * 9) : state === 'sent' ? 1.2 + 5 * Math.exp(-age * 1.2) : 1.2;
          scanK += (wantS - scanK) * (1 - Math.exp(-dt * 5));
          const sc = red > 0.3 ? REJ : HOT; gt.scan.material.color.setRGB(sc.x, sc.y, sc.z).multiplyScalar(red > 0.3 ? 0.9 * red : scanK);
          if (state === 'refused' && age < 1.2 && !reduced) floorU.uPulse.value.set(sp.x, sp.z, age * 1.6, (1 - age / 1.2) * 0.8); else floorU.uPulse.value.w = 0;
          floorU.uDoor.value = 1 + (state === 'sent' ? 1.2 * Math.exp(-age * 0.8) : 0);
          const tg = TAG[state] || TAG.draft; tagText(0, tg[0], tg[1], tg[2]);
          tagP.set(sp.x + 0.16, y + 0.02, sp.z); placeTag(0, tagP, 1 - gone);
          return state === 'sending' || (state === 'sent' && age < 8) || Math.abs(wantZ - sp.z) > 0.01 || Math.abs(wantK - sk0) > 0.01 || red > 0.01;   // something is still moving
        },
        dom() {
          const narrow = mqNarrow.matches;
          devU.uSide.value = -1; devU.uScrim.value.set(narrow ? 0 : 0.3, narrow ? 0 : 0.56, narrow ? 0 : 0.5, 0); devU.uFade.value = 0;
        },
      };
    }

    // ---------------------------------------------------------------- 404: a corridor of the hall, the lamps on
    async function corridor() {
      const CB = 2.6, N0 = -4, N1 = 19, ZE = -(N1 + 0.5) * CB;       // bays from behind the camera to the end wall, where the door is
      makeFloor(/* glsl */`
        vec3 roomLight(vec2 p, float d, out float inside){
          inside = 1.0; float mz = mod(p.y + ${(CB / 2).toFixed(2)}, ${CB.toFixed(1)}) - ${(CB / 2).toFixed(2)};
          vec3 L = warm * 1.5 * exp(-(p.x * p.x * 0.55 + mz * mz * 0.8)) * step(abs(p.x), 2.2) * step(${ZE.toFixed(1)}, p.y);     // a pool under each pendant
          L += uG * 1.1 * exp(-(p.x * p.x * 0.5 + pow(p.y - (${(ZE + 0.6).toFixed(1)}), 2.0) * 0.03)) * step(abs(p.x), 2.2);       // green from the door at the end
          return L;
        }`);
      const bays = [];
      for (let k = N0; k <= N1; k++) bays.push(T4(0, -k * CB, Math.PI / 2));
      piece('corr', bays, REFS.corr * 0.95, { near: 0.16, nearD: 9.5, pow: 2.4 });   // r2: night first, the walls lit in pools under the pendants (r3: a step darker, the near bays most)
      piece('door', [T4(0, ZE)], REFS.door * 1.9, { near: 1, pow: 1.25 });
      const gt = gate(ZE, 1.5);
      const NL = N1 - N0 + 1, lamps = boxes(NL * 2, 0.035);
      for (let k = N0; k <= N1; k++) { const j = k - N0, z = -k * CB;
        lamps.put(j, 0, 3.445, z, 0.1, 0.02, 1.06); lamps.tint(j, LAMP, 2.8);
        lamps.put(NL + j, 0, 4.28, z, 0.008, 1.44, 0.008); lamps.tint(NL + j, LAMP, 0.06); }
      lamps.done();
      const SLIP = [0.82, -7.4];                                     // the request that was stopped: laid down on the floor, as the Council lays one beside its door
      const slip = boxes(1);
      dust(phone ? 240 : 520, [4.2, 4.6, 26], 'exp(-(p.x * p.x * 0.5))');
      keys([[0, [-0.62, 1.52, 5.2], [0.3, 1.62, -40.0], 44], [1, [-0.62, 1.52, 5.2], [0.3, 1.62, -40.0], 44]]);
      const tagP = new THREE.Vector3(SLIP[0], 0.1, SLIP[1]);
      return {
        smax: 1, lens: [0.66, 0.5], lensNarrow: [0.5, 0.42],
        cam(sv, t) {
          camAt(0);
          const idle = reduced ? 0 : 1;
          cp.x += Math.sin(t * 0.17) * 0.16 * idle + ptrSX * 0.4; cp.y += Math.sin(t * 0.13 + 1.3) * 0.04 * idle + ptrSY * 0.16; cp.z += Math.sin(t * 0.07) * 0.5 * idle; ct.x += Math.sin(t * 0.11 + 2.0) * 0.5 * idle;
          G.uFogNF.value.set(10, 150); G.uAp.value = 0.006;
        },
        update(t) {
          slip.put(0, SLIP[0], 0.03, SLIP[1], 0.3, 0.02, 0.4); slip.tint(0, REJ, reduced ? 0.6 : 0.5 + 0.14 * Math.sin(t * 1.4)); slip.done();
          const b = reduced ? 9 : t % 7; if (b < 1.2) floorU.uPulse.value.set(SLIP[0], SLIP[1], b * 1.4, (1 - b / 1.2) * 0.7); else floorU.uPulse.value.w = 0;
          gt.scan.material.color.setRGB(HOT.x, HOT.y, HOT.z).multiplyScalar(2.2 + 0.6 * Math.sin(t * 0.9));
          placeTag(0, tagP, 1);
          return true;
        },
        dom() {
          const narrow = mqNarrow.matches;
          devU.uSide.value = 1; devU.uScrim.value.set(narrow ? 0 : 0.06, narrow ? 0 : 0.56, narrow ? 0 : 0.8, narrow ? 0.6 : 0); devU.uFade.value = 0;
        },
      };
    }

    const room = KIND === 'company' ? await company() : KIND === 'access' ? await access() : await corridor();
    await slice();
    // ---------------------------------------------------------------- a frame
    const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), -0.34), hit = new THREE.Vector3();
    function render(t, sv, dt) {
      room.cam(sv, t);
      const narrow = mqNarrow.matches;
      camera.fov = cfov * (CW < CH * 0.8 ? 1.72 : CW < CH * 1.25 ? 1.25 : 1);
      camera.position.copy(cp); camera.up.set(0, 1, 0); camera.lookAt(ct);
      // where the lens looks is where the picture's weight sits: beside the words
      const L = narrow ? (room.lensNarrow || [0.5, 0.56]) : room.lens;
      camera.setViewOffset(W, H, (0.5 - L[0]) * W, (0.5 - L[1]) * H, W, H);   // r2: the door, too, stands beside the words
      camera.updateMatrixWorld();
      G.uTime.value = t; G.uCam.value.copy(camera.position);
      G.uPx.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
      G.uFocus.value = camera.position.distanceTo(ct);
      G.uPtr.value.w = 0;
      if (ptrOn > 0.01 && PIN) { ndc.set(ptrX, ptrY); ray.setFromCamera(ndc, camera); if (ray.ray.intersectPlane(ground, hit) && hit.distanceTo(camera.position) < 90) G.uPtr.value.set(hit.x, 0, hit.z, 0.5); }
      const busy = room.update(t, sv, dt || 0.016);
      renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera);
      develop();
      return busy;
    }
    function scrollS() {
      const r = host.getBoundingClientRect(), span = r.height - CH;
      return span > 0 ? clamp(-r.top / span) * (PIN ? room.smax : 1) : 0;
    }
    function begin() { if (started) return; started = true; host.classList.add('is-on'); }
    // integrate 18 Dec: off screen or hidden the loop asks for no frame at all (verify_budget offscreen_work: 0 rAF at the footer); what can bring the room back wakes it
    let parked = false;
    const rouse = () => { if (parked) { parked = false; requestAnimationFrame(loop); } };
    function loop(now) {
      if (!visible || !onScreen || (UNTIL && UNTIL.getBoundingClientRect().top <= 0)) { parked = true; last = 0; return; }
      requestAnimationFrame(loop);
      if (!visible || !onScreen || api.frozen || host.classList.contains('is-off') || (UNTIL && UNTIL.getBoundingClientRect().top <= 0)) { last = 0; return; }
      const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016; last = now;
      sTarget = api.hold != null ? api.hold : scrollS();
      if (!paused) { ptrSX += (ptrX * ptrOn - ptrSX) * (1 - Math.exp(-dt * 3)); ptrSY += (ptrY * ptrOn - ptrSY) * (1 - Math.exp(-dt * 3)); }   // r3: Pause motion holds the pointer's drift too
      if (reduced) {
        // one still per station, crossfaded; no travel, no clock (a change of the form's state still redraws the door)
        const want = PIN ? Math.min(Math.round(sTarget), room.smax) : 0; s = sTarget; room.dom(sTarget);
        if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
        if (dirty && !swapping) { render(time, shown, 1); dirty = false; begin(); }
        return;
      }
      const before = s; s += (sTarget - s) * (1 - Math.exp(-dt * 6.5)); if (Math.abs(sTarget - s) < 0.0004) s = sTarget;
      const moving = Math.abs(s - before) > 1e-5 || (!paused && Math.abs(ptrSX - ptrX * ptrOn) > 0.002);
      if (paused && !moving && !dirty && !busyLast) return;
      if (!paused) time += dt;
      room.dom(s); busyLast = !!render(time, s, dt) && KIND === 'access'; dirty = false; begin();
      // hold the frame rate: give up resolution before smoothness
      if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
      if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
    }

    // ---------------------------------------------------------------- wiring
    const api = window.__rc = {
      hold: null, frozen: false, kind: KIND, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; }, get state() { return room.state ? room.state() : ''; },
      at(v, t) { api.hold = v; s = v; if (t != null) time = t; dirty = true; },
      snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; room.dom(s); render(time, s, 1); return canvas.toDataURL('image/webp', q || 0.8); },
      tick(t) { api.frozen = true; s = scrollS(); const dt = Math.max(0.001, Math.min(0.1, t - time)); time = t; room.dom(s); render(time, s, dt); begin(); },     // one exact frame (for recording)
      fps(n = 120) { return new Promise((res) => { const t0 = performance.now(); let k = 0; const f = () => { if (++k >= n) res(Math.round(n * 1000 / (performance.now() - t0))); else requestAnimationFrame(f); }; requestAnimationFrame(f); }); },
    };
    host.classList.add('is-live'); host.classList.remove('is-off');
    resize();
    if (window.ResizeObserver) new ResizeObserver(() => { resize(); dirty = true; }).observe(stage); else addEventListener('resize', () => { resize(); dirty = true; });
    new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; if (!onScreen) root.classList.remove('rc-over'); else over(); dirty = true; rouse(); }, { rootMargin: '80px' }).observe(PIN ? host : stage);
    document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); });
    addEventListener('scroll', () => { dirty = true; rouse(); }, { passive: true });
    addEventListener('resize', rouse);
    if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
      addEventListener('pointermove', (ev) => { const r = stage.getBoundingClientRect(); if (ev.clientY < r.top || ev.clientY > r.bottom) { ptrOn = 0; return; } ptrX = ((ev.clientX - r.left) / r.width) * 2 - 1; ptrY = -(((ev.clientY - r.top) / r.height) * 2 - 1); ptrOn = 1; }, { passive: true });
      root.addEventListener('pointerleave', () => { ptrOn = 0; });
    }
    const setReduced = () => { reduced = mqReduce.matches; host.classList.toggle('is-calm', reduced); if (motionBtn) motionBtn.hidden = reduced; dirty = true; if (reduced) { time = 32.1; shown = PIN ? Math.min(Math.round(scrollS()), room.smax) : 0; } };
    mqReduce.addEventListener('change', setReduced); setReduced();
    mqNarrow.addEventListener('change', () => { dirty = true; });
    if (motionBtn) motionBtn.addEventListener('click', () => { paused = !paused; motionBtn.textContent = paused ? 'Play motion' : 'Pause motion'; motionBtn.setAttribute('aria-pressed', String(paused)); host.classList.toggle('is-paused', paused); dirty = true; });
    canvas.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); quit(); });
    // keyboard focus that comes back into the pinned room from below: the room returns to the station that holds it
    // the keyboard reaches both panels wherever the walk stands: focus in one that is not on screen brings the walk to its place
    if (PIN) host.addEventListener('focusin', (e) => {
      if (host.classList.contains('is-off') || !e.target.matches(':focus-visible')) return;
      const a = e.target.closest('.rc-first'), b = e.target.closest('.rc-story'); if (!a && !b) return;
      const now = scrollS(); if (a ? now < 0.04 : now > 0.98) return;
      const r = host.getBoundingClientRect(), span = r.height - CH;
      scrollTo({ top: scrollY + r.top + span * (a ? 0 : 1.03) / room.smax, behavior: 'auto' });
    });
    // every program is compiled before the first frame is asked for, without holding the main thread
    const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, blurMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
    await Promise.race([Promise.all(waits), new Promise((r) => setTimeout(r, 2500))]);
    try {
      for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
      for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
      await Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]);
    } catch (e) { /* the first frame compiles what is missing */ }
    requestAnimationFrame(loop);
  }
})();
