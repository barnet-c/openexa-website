/* OpenEXA: Company's room, the building at night. Its front is small rooms, one agent at work in each: ninety-six
   figures, all different, one job each (the plate this page had before drew the same ninety-six).
   The first screen: one action is handed from room to room, down six of them; the room that has it turns green and says
   its one job. The scroll then tells the story in the same windows: one lit room (Idea), a few (Formation), the whole
   house at work (Now: Lifecycle 01), and above it storeys that are only drawn (Next).
   One room is modelled and its light baked in Blender (tools/blender/room_company.py -> assets/room-company/); the rest is
   room-kit.js's. */
import { THREE, open, clamp, lerp, sstep, ease, rng, lin, LAMP, GREEN, HOT, PAPER, FOG, HASH } from './room-kit.js';

const NX = 12, NY = 8, MORE = 2, PX = 1.30, PY = 1.36, B0 = 0.78, REF = 0.9458;   // the front: columns, storeys, storeys only drawn; a room; the plinth; the bake's reference white
const X = (i) => (i - (NX - 1) / 2) * PX, Y = (j) => B0 + j * PY, X0 = X(0) - PX / 2, X1 = X(NX - 1) + PX / 2, TOP = Y(NY) - 0.11;
// 96 agents, four hex digits each: bits 0-14 the left three columns of five rows, mirrored
const AGENTS = '552b12e692a628d569542ca3cc5536d41ec912e478a4453ef49344ae228e2389ca91629d2555292e649c3694645446bc452a64e92255144f14d412b4246a371ac5d254961f6a65894eb61c8916e4548f251c1b8a489d2c53172e6259c5e42b4a1cabb98a4e8a4b6e4d17147b325e228f15121523471d2f31653747367454144e54e726552891c6943594126a3b3224aa44521b9528f1457424b1c7142b141e514d4a147c62a2c4da5ca6693114eacce61539728944e22d1157b1eab428ca254a';
// the six rooms one action goes through (column, storey), and each one's job (research note 09, "The setup")
const WAY = [[5, 7, 'Reads price against NAV'], [8, 6, 'Estimates the gap'], [6, 5, 'Proposes a create'], [9, 4, 'Checks policy and caps'], [7, 3, 'Routes the action'], [5, 2, 'Reconciles with the broker']];
const HOP = 3.1, GO = 0.95, LOOP = WAY.length * HOP + 2.6;      // seconds: from room to room, of them on the way, the whole round
const SEED = [7, 5];                                              // the first lit room of the story

open(document.querySelector('[data-room="company"]'), async (K) => {
  const { host, u, scene, phone } = K;
  const state = new Float32Array(NX * NY * 4), tState = new THREE.DataTexture(state, NX, NY, THREE.RGBAFormat, THREE.FloatType);   // each room: lamp, green, pose, hop
  tState.minFilter = tState.magFilter = THREE.NearestFilter;
  const U = u({ tLM: { value: null }, uHas: { value: 0 }, tState: { value: tState }, uG: { value: GREEN }, uAll: { value: 1 } });
  const floorU = K.floor(/* glsl */`uniform float uAll;
    vec3 lightAt(vec2 p, float d){
      float in1 = smoothstep(${(X1 + 2.5).toFixed(1)}, ${(X1 - 2.0).toFixed(1)}, abs(p.x)), z = max(p.y - 0.3, 0.0);
      return warm * uAll * in1 * (1.5 * exp(-z * 0.55) + 0.34 * exp(-z * 0.13)) * step(0.0, p.y) * (0.8 + 0.2 * cos(p.x * ${(2 * Math.PI / PX).toFixed(4)})); }`, { uAll: U.uAll, uWet: { value: new THREE.Vector2(0.8, 0.34) } });

  // ---------------------------------------------------------------- the rooms
  const idx = new Float32Array(NX * NY * 2), mats = [];
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) { idx.set([i, j], (j * NX + i) * 2); mats.push(new THREE.Matrix4().makeTranslation(X(i), Y(j), 0)); }
  K.tex('assets/room-company/cell-lm.webp', (t) => { U.tLM.value = t; U.uHas.value = 1; });
  K.bin('assets/room-company/cell.bin', (geo) => {
    geo.setAttribute('aIdx', new THREE.InstancedBufferAttribute(idx, 2));
    const a = K.pair(geo, (mir) => new THREE.ShaderMaterial({ uniforms: Object.assign({}, U, { uMir: { value: mir } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute float aMat; attribute vec2 aIdx; uniform sampler2D tState; varying vec3 vW, vL, vNl; varying vec2 vUv; varying float vMat; varying vec4 vS;
        void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vS = texture2D(tState, (aIdx + 0.5) / vec2(${NX}.0, ${NY}.0)); vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform sampler2D tLM; uniform float uHas, uMir, uAll; uniform vec3 uCam, uG; varying vec3 vW, vL, vNl; varying vec2 vUv; varying float vMat; varying vec4 vS; ${FOG} ${HASH}
        void main(){
          if (vW.y * uMir < 0.0) discard;
          vec3 Nl = abs(normalize(vNl)), pw = vec3(vW.x, abs(vW.y), vW.z), lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb * ${REF.toFixed(4)} : vec3(0.0);
          float into = smoothstep(0.02, -0.02, vL.z), lum = dot(lm, vec3(0.3, 0.6, 0.1));
          float up = clamp(vL.y / 1.25, 0.0, 1.0), lamp = mix(0.10 + 0.55 * uAll, vS.x * (0.16 + 1.0 * up * up), into);   // the front itself stands in the light of the whole house; a room's lamp is at its ceiling
          vec3 light = mix(pow(lm, vec3(1.12, 1.18, 1.3)) * 1.05, uG * lum * 1.35, vS.y * into) * lamp;
          if (Nl.z > 0.5 && vL.z < -0.9) { vec2 q = (vL.xy - vec2(0.0, 0.46)) / vec2(0.46, 0.5); light *= 1.0 - 0.62 * exp(-dot(q, q) * 1.6); }   // the wall behind the agent is in its shade
          float br = brushed(vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y), sheen = pow(1.0 - abs(dot(normalize(vNl), normalize(uCam - pw))), 2.5);
          vec3 col = vMat < 1.5 ? (light + lm * into * 0.012) * (0.66 + 0.6 * br + sheen * 0.8) : vMat < 2.5 ? light * vec3(0.55, 0.5, 0.44) + light * sheen * 0.5 : vMat < 3.5 ? light * vec3(0.34, 0.33, 0.3) + vec3(0.004, 0.005, 0.005) : light * 0.5;
          col += (1.0 - into) * vec3(1.0, 0.62, 0.24) * step(vMat, 1.5) * (0.5 + br) * (uAll * (0.17 * exp(-pw.y * 0.34) + 0.02) + 0.018);     // the forecourt's lamps up its fins
          gl_FragColor = vec4(mix(col * 1.5 * (uMir < 0.0 ? 0.6 * exp(-pw.y * 0.24) : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
        }` }), mats.length);
    mats.forEach((m, i) => a.setMatrixAt(i, m));
  });

  // ---------------------------------------------------------------- the agents: five by five, a second footing for when they work
  { const at = [], q = [], other = (r) => { const s = r.join(); return s === '0,4' ? [1, 3] : s === '1,3' ? [0, 4] : s === '2' ? [1, 3] : s === '0,2,4' ? [1, 2, 3] : s === '1,2,3' ? [0, 2, 4] : s === '0,1,2,3,4' ? [1, 2, 3] : r; };
    for (let n = 0; n < NX * NY; n++) {
      const v = parseInt(AGENTS.substr(n * 4, 4), 16), i = n % NX, j = NY - 1 - Math.floor(n / NX);
      for (let y = 0; y < 5; y++) {
        const row = []; for (let x = 0; x < 5; x++) if (v >> (y * 3 + (x < 3 ? x : 4 - x)) & 1) row.push(x);
        const alt = y === 4 ? other(row) : row;
        for (let x = 0; x < 5; x++) { const A = row.includes(x), B = alt.includes(x); if (A || B) { at.push([X(i) + (x - 2) * 0.152, Y(j) + 0.07 + (4 - y) * 0.152 + 0.076, -0.5]); q.push(i, j, A && B ? 0 : A ? 1 : 2); } }
      }
    }
    const geo = new THREE.BoxGeometry(0.138, 0.138, 0.138); geo.setAttribute('aQ', new THREE.InstancedBufferAttribute(new Float32Array(q), 3));
    const a = K.pair(geo, (mir) => new THREE.ShaderMaterial({ uniforms: Object.assign({}, U, { uMir: { value: mir } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute vec3 aQ; uniform sampler2D tState; varying vec3 vW, vN; varying vec4 vS;
        void main(){ vS = texture2D(tState, (aQ.xy + 0.5) / vec2(${NX}.0, ${NY}.0)); float k = aQ.z < 0.5 ? 1.0 : aQ.z < 1.5 ? 1.0 - vS.z : vS.z;
          vec4 w = instanceMatrix * vec4(position * k, 1.0); w.y += vS.w; w = modelMatrix * w; vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform float uMir; uniform vec3 uCam, uG; varying vec3 vW, vN; varying vec4 vS; ${FOG}
        void main(){ if (vW.y * uMir < 0.0) discard; vec3 N = normalize(vN); float h = fract((abs(vW.y) - ${B0.toFixed(2)}) / ${PY.toFixed(2)});
          float L = 0.16 + 1.5 * max(N.y, 0.0) + max(N.z, 0.0) * (0.5 + 0.95 * h) + 0.1 * abs(N.x);
          vec3 c = mix(vec3(1.0, 0.95, 0.86), vec3(0.42, 1.0, 0.68), vS.y) * L * (vS.x * (0.72 + 0.5 * vS.x) + 0.004 + vS.y * 0.7);
          gl_FragColor = vec4(mix(c * (uMir < 0.0 ? 0.55 * exp(-abs(vW.y) * 0.24) : 1.0), uFogC, fogF(length(uCam - vec3(vW.x, abs(vW.y), vW.z)))), 1.0); }` }), at.length);
    const m = new THREE.Matrix4(); at.forEach((p, n) => a.setMatrixAt(n, m.makeTranslation(...p))); }
  await K.slice();

  // ---------------------------------------------------------------- the plinth, the cornice, the last fin: plain brass and stone
  { const box = [[(X0 + X1) / 2, (B0 - 0.11) / 2, -0.36, X1 - X0 + 0.7, B0 - 0.11, 1.1], [(X0 + X1) / 2, 0.09, 0.42, X1 - X0 + 1.5, 0.18, 0.9], [(X0 + X1) / 2, TOP + 0.1, -0.3, X1 - X0 + 0.34, 0.2, 1.1], [X1, (B0 - 0.11 + TOP) / 2, -0.1, 0.1, TOP - B0 + 0.11, 0.2]];
    const a = K.pair(new THREE.BoxGeometry(1, 1, 1), (mir) => new THREE.ShaderMaterial({ uniforms: Object.assign({}, U, { uMir: { value: mir } }), side: THREE.DoubleSide,
      vertexShader: /* glsl */`varying vec3 vW, vN; void main(){ vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
      fragmentShader: /* glsl */`uniform float uMir, uAll; uniform vec3 uCam; varying vec3 vW, vN; ${FOG} ${HASH}
        void main(){ if (vW.y * uMir < 0.0) discard; vec3 N = abs(normalize(vN)); float y = abs(vW.y), br = brushed(vW.x * N.z + vW.z * N.x + vW.x * N.y);
          float brass = step(${(B0 - 0.2).toFixed(2)}, y), wash = (0.05 + 0.5 * uAll) * (y > 5.0 ? 0.34 : 0.55 * exp(-y * 0.25)) * (N.y > 0.5 ? 1.5 : 1.0) * (0.75 + 0.25 * cos(vW.x * ${(2 * Math.PI / PX).toFixed(4)}));
          vec3 col = mix(vec3(0.20, 0.165, 0.12), vec3(0.86, 0.58, 0.2) * (0.5 + 0.7 * br), brass) * wash;
          gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.5 : 1.0), uFogC, fogF(length(uCam - vec3(vW.x, y, vW.z)))), 1.0); }` }), box.length);
    const m = new THREE.Matrix4(); box.forEach((b, n) => a.setMatrixAt(n, m.makeScale(b[3], b[4], b[5]).setPosition(b[0], b[1], b[2]))); }
  // the storeys that are next are a drawing: dashed lines where their rooms will be
  const planU = u({ uK: { value: 0 }, uRise: { value: 0 } });
  { const w = X1 - X0, h = MORE * PY, m = new THREE.Mesh(new THREE.PlaneGeometry(w + 0.2, h + 0.2), new THREE.ShaderMaterial({ uniforms: planU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide,
      vertexShader: /* glsl */`varying vec2 vP; varying vec3 vW; void main(){ vP = position.xy + vec2(${(w / 2).toFixed(3)}, ${(h / 2).toFixed(3)}); vec4 q = modelMatrix * vec4(position, 1.0); vW = q.xyz; gl_Position = projectionMatrix * viewMatrix * q; }`,
      fragmentShader: /* glsl */`uniform float uK, uRise; uniform vec3 uCam; varying vec2 vP; varying vec3 vW; ${FOG}
        float dash(float v){ return step(fract(v * 4.6), 0.5); }
        void main(){ vec2 c = vP / vec2(${PX.toFixed(2)}, ${PY.toFixed(2)}), e = abs(fract(c + 0.5) - 0.5) * vec2(${PX.toFixed(2)}, ${PY.toFixed(2)}), f = fwidth(vP);
          vec2 l = 1.0 - smoothstep(f * 0.7, f * 1.9, e); if (vP.x < -0.02 || vP.x > ${(w + 0.02).toFixed(3)} || vP.y > ${(h + 0.02).toFixed(3)}) l = vec2(0.0);
          float a = max(l.x * dash(vP.y), l.y * dash(vP.x)) * step(vP.y, uRise * ${(h + 0.1).toFixed(3)}) * mix(1.0, 0.35, vP.y / ${h.toFixed(3)});
          gl_FragColor = vec4(vec3(0.78, 0.86, 0.78) * a * uK * (1.0 - fogF(length(uCam - vW))), 1.0); }` }));
    m.position.set((X0 + X1) / 2, TOP + 0.2 + h / 2, 0); m.renderOrder = 4; scene.add(m); }

  // ---------------------------------------------------------------- the action's way over the front: along the slabs and up the fins, a line that is drawn as it goes
  const way = K.boxes((WAY.length - 1) * 3 + 2, 0.25), legs = WAY.slice(1).map((b, n) => { const a = WAY[n], z = 0.2, xa = X(a[0]), xb = X(b[0]), ya = Y(a[1]) - 0.055, yb = Y(b[1] + 1) - 0.055, xf = X(b[0]) + (xb > xa ? -PX / 2 : PX / 2);
    return ya === yb ? [[xa, ya, z], [xb, ya, z], [xb, ya, z], [xb, yb, z]] : [[xa, ya, z], [xf, ya, z], [xf, yb, z], [xb, yb, z]]; });
  const dist = (p, q) => Math.abs(p[0] - q[0]) + Math.abs(p[1] - q[1]), LONG = legs.map((l) => dist(l[0], l[1]) + dist(l[1], l[2]) + dist(l[2], l[3]));
  K.dust(phone ? 240 : 600, [34, 12, 26], 'exp(-p.z * p.z * 0.02) * exp(-p.y * 0.12)', 0.6);

  const first = host.querySelector('.rc-first'), story = host.querySelector('.rc-story'), steps = Array.from(host.querySelectorAll('.timeline .step')), foot = host.querySelector('.rc-foot'), track = host.querySelector('.timeline');
  const [tagJob, tagNow, tagNext] = host.querySelectorAll('.rc-tag'), copy = [first, story].map((el) => el && (el.querySelector('[data-copy]') || el.querySelector('.container')));
  const P = new THREE.Vector3(), ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), op = [1, 0]; let zone = 0, job = -1, jobO = 0, wide = null, told = 0, stepAt = -2;
  const rnd = rng(77), who = Array.from({ length: NX * NY }, () => [0.42 + 0.68 * Math.pow(rnd(), 0.8), 2.4 + rnd() * 5, rnd() * 9]);
  const glow = new Float32Array(NX * NY);
  const story01 = (s) => clamp((s - 0.27) / 0.55);                  // the story's own time: 0 the first room, 1 the drawing is done

  // the picture stands where the words leave it room: read when the stage has a new size (and once the fonts are in).
  // Upright, the house hangs from the words' lower edge, its storeys as high as the space gives, never too small to tell
  // one agent from the next; its foot goes under the caption. Else it stands on the story's own line, whole
  let lay = null; const measure = () => {
    const b = K.stage.getBoundingClientRect(), R = (el) => { const r = el.getBoundingClientRect(), t = el.closest('.rc-first, .rc-story').getBoundingClientRect(); return [r.top - t.top, r.bottom - t.top]; }, [w, h] = K.size, end = foot.getBoundingClientRect().top - b.top;
    const nav = K.dev.uTop.value * h, line = R(track); lay = { w, h, end, nav, a: R(copy[0])[1] + 14, line: line[0], b: line[1] + 10 };
    if (Math.max(line[1], R(copy[0])[1]) > end + 2) setTimeout(K.guard.off, 0);   // (after this frame) letters larger than the sheet reckons with: the last step or the way to the team would lie under the caption, so the page is the ordinary one
  };
  if (document.fonts) document.fonts.ready.then(() => { lay = null; K.ask(); });
  const flat = (px, x, y, cx, cy, side, up) => { const [, h] = K.size, f = 46, D = h / px / (2 * Math.tan(f * Math.PI / 360)); return [[x + D * side, up, D], [x, y, 0], f, [cx, cy]]; };   // px a metre at the front, and which point of it stands where
  const views = () => {
    if (!lay || lay.w !== K.size[0] || lay.h !== K.size[1]) measure();
    const { w, h, end, nav, a, b, line } = lay, wide = w >= h * 0.8;
    if (wide) return [[[9.5, 3.3, 27.5 * (w < h * 1.5 ? 1 + 0.5 * (1.5 - w / h) : 1)], [0.7, 5.6, 0], 31, [0.745, 0.485]], flat(Math.min((line - nav - 14) / (TOP + 0.3 + MORE * PY - B0 + 0.1), w * 0.415 / (X1 - X0)), 0.2, B0 - 0.11, 0.715, line / h, 0.13, 3.4)];
    const p1 = clamp((end - a) / 8.9, Math.min(38, w / 9.4), w / 10.4), p2 = clamp((end - b) / (NY + MORE + 0.6), Math.min(27, w / 13), w / 13.6);
    return [flat(p1 / PY, w < 620 ? 1.25 : 0.3, TOP + 0.3, 0.5, a / h, 0.12, 2.6), flat(p2 / PY, 0.1, TOP + 0.3 + MORE * PY, 0.5, b / h, 0.09, 3.2)];
  };
  // the keyboard reaches both places wherever the scroll stands: focus on a link that is not on the screen brings its place
  host.addEventListener('focusin', (e) => {
    if (!e.target.matches(':focus-visible')) return;
    const a = first.contains(e.target), r = host.getBoundingClientRect(), span = r.height - K.size[1], s = clamp(-r.top / span); if (!a && !story.contains(e.target)) return;
    if (a ? s > 0.15 : s < 0.2 || s > 0.97) scrollTo({ top: scrollY + r.top + span * (a ? 0 : 0.86), behavior: 'instant' });
  }, K.guard.on);
  return {
    alive: true, pinned: true, sway: true, posed: '.rc-first, .rc-story, .rc-foot, .rc-tag, .timeline .step', part: (share) => (share < 0.2 ? first : story),
    t0: 3 * HOP + GO + 0.5, stillT: (k) => (k ? 40 : 3 * HOP + GO + 0.9),   // it opens on the action half-way down, its fourth room at work
    cam(s, t) {
      const [a, b] = views(), e = ease((s - 0.10) / 0.2), calm = K.reduced ? 0 : 1, far = ease((s - 0.3) / 0.6);
      K.cp.set(...a[0].map((x, k) => lerp(x, b[0][k], e))); K.ct.set(...a[1].map((x, k) => lerp(x, b[1][k], e))); K.view.f = lerp(a[2], b[2], e); K.view.c = [lerp(a[3][0], b[3][0], e), lerp(a[3][1], b[3][1], e)];
      K.cp.x += (Math.sin(t * 0.11) * 0.5 + K.ptr.x * 1.1) * calm - far * 1.2 * e; K.cp.y += (Math.sin(t * 0.09 + 1) * 0.12 + K.ptr.y * 0.4) * calm;
      K.G.uFogNF.value.set(K.cp.z, K.cp.z + 100);
    },
    update(t, s, dt) {
      const a = story01(s), told = sstep(0.12, 0.24, s), run = 1 - sstep(0.1, 0.16, s) + (a >= 0.7 ? sstep(0.72, 0.8, a) : 0);
      // how far the light has come from the first room: the whole house on the first screen; then one room, a few, the house again
      const reach = a < 0.2 ? 0.4 : a < 0.34 ? lerp(0.4, 1.7, ease((a - 0.2) / 0.14)) : a < 0.46 ? 1.7 : lerp(1.7, 11, ease((a - 0.46) / 0.24)), R = lerp(13, reach, told);
      const tt = t % LOOP, n = Math.min(WAY.length - 1, Math.floor(tt / HOP)), on = [], end = 1 - sstep(LOOP - 0.9, LOOP - 0.1, tt);
      // the agent the pointer is on lights up
      let over = -1; if (K.ptr.on && !K.reduced && run > 0.5) { ndc.set(K.ptr.rx, K.ptr.ry); ray.setFromCamera(ndc, K.camera); const o = ray.ray.origin, d = ray.ray.direction, f = -o.z / d.z, i = Math.floor((o.x + d.x * f - X0) / PX), j = Math.floor((o.y + d.y * f - B0 + 0.055) / PY); if (i >= 0 && i < NX && j >= 0 && j < NY) over = j * NX + i; }
      let sum = 0;
      for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) {
        const o = (j * NX + i) * 4, k = who[j * NX + i], d = Math.hypot(i - SEED[0], (j - SEED[1]) * 1.05), lit = sstep(R + 0.55, R - 0.35, d); sum += lit;
        const w = WAY.findIndex((q) => q[0] === i && q[1] === j); let g = 0;
        if (w >= 0 && w <= n) g = (w ? sstep(GO - 0.15, GO + 0.25, tt - w * HOP) : sstep(0.1, 0.6, tt)) * end * run * (w === n ? 1 : 0.62);
        const busy = (w === n && g > 0.5) || j * NX + i === over, per = busy ? 0.62 : k[1], ph = (t + k[2]) % (2 * per), p = sstep(0, 0.12, ph) - sstep(per, per + 0.12, ph);
        const hue = sstep(0, 0.4, g); glow[j * NX + i] += ((j * NX + i === over ? 1 : 0) - glow[j * NX + i]) * (1 - Math.exp(-dt * 9)); state[o] = lit * lerp(lerp(k[0], w === n ? 1.5 : 0.95, hue), 1.55, glow[j * NX + i]); state[o + 1] = hue; state[o + 2] = p; state[o + 3] = 0.035 * Math.max(0, 1 - Math.abs(ph - 0.08) / 0.08, 1 - Math.abs(ph - per - 0.08) / 0.08);
        if (busy) on.push(w);
      }
      tState.needsUpdate = true; U.uAll.value = sum / (NX * NY);
      legs.forEach((l, m) => { const at = (m + 1) * HOP, go = ease((tt - at) / GO) * LONG[m]; let left = go;
        for (let k = 0; k < 3; k++) { const p = l[k], q = l[k + 1], len = dist(p, q), f = len ? clamp(left / len) : 0; left -= len; const e = [lerp(p[0], q[0], f), lerp(p[1], q[1], f), p[2]]; way.seg(m * 3 + k, p, e, 0.028); way.tint(m * 3 + k, HOT, f > 0 ? (m + 1 === n ? 1.5 : 0.6) * end * run : 0); }
        if (m + 1 === n) { let g = go, k = 0; while (k < 2 && g > dist(l[k], l[k + 1])) { g -= dist(l[k], l[k + 1]); k++; } const len = dist(l[k], l[k + 1]) || 1, f = clamp(g / len); way.put(legs.length * 3, lerp(l[k][0], l[k + 1][0], f), lerp(l[k][1], l[k + 1][1], f), 0.22, 0.12, 0.12, 0.05); way.tint(legs.length * 3, HOT, 4 * run * (1 - sstep(GO, GO + 0.3, tt - n * HOP))); } });
      if (n === 0) way.tint(legs.length * 3, HOT, 0);
      way.done();
      planU.uRise.value = ease((a - 0.72) / 0.26); planU.uK.value = 0.55 * sstep(0.7, 0.78, a);
      // the labels: the job of the room that has the action; what stands, and what comes next
      const w = WAY[n], jo = (n ? sstep(GO + 0.05, GO + 0.4, tt - n * HOP) : sstep(0.4, 0.8, tt)) * (1 - sstep(HOP - 0.35, HOP - 0.05, tt - n * HOP + (n === WAY.length - 1 ? -1.2 : 0))) * run * (s < 0.5 ? 1 : 0);
      if (n !== job) { job = n; tagJob.textContent = w[2]; }
      const [cw] = K.size, hi = cw - (K.narrow ? 10 : 20); P.set(X(w[0]) + PX / 2, Y(w[1]) + 0.56, 0.1);
      const right = K.project(P)[0] + 16 + tagJob.offsetWidth <= hi; if (!right) P.x -= PX;
      K.label(tagJob, P, jo, { gap: 14, lo: right ? cw : 8, hi: right ? hi : 0 });
      const side = K.narrow ? { over: true, up: -6 } : { gap: 12, hi: cw - 8 }; P.set(X1 + 0.1, Y(6) + 0.2, 0.1); const room = K.narrow && lay && lay.end - lay.b < 84 ? 0 : 1; K.label(tagNow, P, room * sstep(0.62, 0.7, a), side); P.set(X1 + 0.1, TOP + 0.2 + PY * 0.9, 0); K.label(tagNext, P, room * sstep(0.86, 0.95, a), side);
      return false;
    },
    dom(s, dt) {
      // two texts, never together: the one that stands goes first, then the other comes
      const z = s < 0.17 ? 0 : 1, now = !(dt < 1); zone = z; let more = false;
      [0, 1].forEach((i) => { const to = i === z ? 1 : 0; if (to && op[1 - i] > 0.03 && !now) { more = true; return; } op[i] += (to - op[i]) * (now ? 1 : 1 - Math.exp(-dt / (to ? 0.16 : 0.07))); if (Math.abs(to - op[i]) < 0.004) op[i] = to; else more = true; });
      [first, story].forEach((el, i) => { el.style.opacity = op[i].toFixed(3); el.style.transform = K.reduced || op[i] === 1 ? 'none' : `translate3d(0,${((1 - op[i]) * (i ? 18 : -18)).toFixed(1)}px,0)`; el.style.pointerEvents = op[i] < 0.5 ? 'none' : 'auto'; });
      const a = story01(s), k = s < 0.2 ? -1 : a < 0.22 ? 0 : a < 0.5 ? 1 : a < 0.74 ? 2 : 3;
      if (k !== stepAt) { stepAt = k; steps.forEach((el, i) => el.classList.toggle('is-lit', i <= k)); }
      if (track) track.style.setProperty('--at', K.reduced ? '1' : clamp(k < 0 ? 0 : [0, 0.25, 0.5, 0.75][0] + a / 0.86).toFixed(3));
      const out = sstep(0.93, 1, s); if (foot) foot.style.opacity = (1 - out).toFixed(2); K.dev.uEnd.value = sstep(0.9, 1, s);
      const q = K.narrow; if (op[0] > 0.02) K.quiet(0, copy[0], op[0] * (q ? 0.9 : 0.86), q ? 60 : 210, q ? 6 : 10); else K.quiet(0, foot, q ? 0.86 : 0, 50, 0); K.quiet(1, copy[1], op[1] * (q ? 0.94 : 0.9), q ? 60 : 170, q ? 6 : 10);
      if (op[1] > 0.02) K.quiet(2, track, op[1] * 0.97, q ? 26 : 60, q ? 4 : 0); else K.quiet(2, foot, q ? 0.8 : 0, 50, 0);   // the house stands on the story's own line; what is under it is ground
      return more;
    },
  };
});
