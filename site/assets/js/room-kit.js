/* OpenEXA: what the rooms of Company, Request access and the 404 share (room-company.js, room-access.js, room-notfound.js).
   One night, one floor, one lens: the renderer and its size, the wet floor that shows the room's mirror image, lights
   that are things, baked pieces, labels that ride on a thing, the film's development (world.js's), and the loop. A room
   is open(host, make): make(K) builds it and answers with
     cam(s, t)            sets K.cp, K.ct (camera, target), K.view.f (field of view), K.view.c (where the target stands)
     update(t, s, dt)     moves what moves; true while something is still on its way
     dom(s, dt)           the words around the picture; true while they are still changing
     alive                true: it moves by itself (it has a Pause motion control). false: it draws only when asked
     posed, part          for the guard (turn.js): what the room poses, and the part a reader is at
   Loaded as a module after the page's load and first paint (room-load.js). No frame is drawn while the stage is off
   screen or the tab is hidden, nor while nothing changes. Reduced motion: no camera travel and no clock. */
import * as THREE from '../vendor/three/three.module.min.js';
export { THREE };

export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, u) => a + (b - a) * u;
export const sstep = (a, b, x) => { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); };
export const ease = (u) => { u = clamp(u); return u * u * u * (u * (u * 6 - 15) + 10); };
export const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
export const lin = (hex, k = 1) => { const c = new THREE.Color(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
export const LAMP = lin('#FFDCB0'), GREEN = lin('#4FCB93'), HOT = lin('#7BE3B4'), REJ = lin('#D9675D', 2.8), PAPER = lin('#F5F2EC');
export const FOG = /* glsl */`uniform vec3 uFogC; uniform vec2 uFogNF; float fogF(float d){ float u = clamp((d - uFogNF.x) / (uFogNF.y - uFogNF.x), 0.0, 1.0); return 1.0 - (1.0 - u) * (1.0 - u); }`;
export const HASH = /* glsl */`float h11(float n){ return fract(sin(n * 127.1 + 311.7) * 43758.5453); }
  float brushed(float s){ float fs = fwidth(s); return 0.5 * mix(h11(floor(s * 90.0)), 0.5, smoothstep(0.2, 0.7, fs * 90.0)) + 0.3 * mix(h11(floor(s * 260.0)), 0.5, smoothstep(0.2, 0.7, fs * 260.0)) + 0.2 * mix(h11(floor(s * 31.0)), 0.5, smoothstep(0.2, 0.7, fs * 31.0)); }`;

export async function open(host, make) {
  const guard = window.OXA && window.OXA.room, root = document.documentElement;
  if (!host || !guard || host.classList.contains('is-off')) return;
  const fail = guard.off, BASE = new URL(host.getAttribute('data-room-root') || '.', document.baseURI), at = (p) => new URL(p, BASE).href;
  let sliceT = performance.now(), dead = false, stop = () => { dead = true; };
  const slice = async () => { if (performance.now() - sliceT > 5) { await new Promise((r) => setTimeout(r, 0)); sliceT = performance.now(); } };
  host.addEventListener('room:off', () => stop());
  const stage = host.querySelector('.rc-stage'), canvas = host.querySelector('.rc-cv');
  if (!stage || !canvas) return fail();
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance', stencil: false }); } catch (e) { return fail(); }
  renderer.debug.checkShaderErrors = !!window.__rcDebug;
  await slice();
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)'), mqNarrow = matchMedia('(max-width: 760px), (orientation: portrait) and (max-width: 1100px)');
  const phone = matchMedia('(max-width: 760px), (pointer: coarse) and (max-width: 1024px)').matches;
  let reduced = mqReduce.matches, time = 0, last = 0, s = 0, paused = false, visible = !document.hidden, onScreen = true, started = false, frames = 0, slow = 0, busy = false;
  let ptrX = 0, ptrY = 0, ptrOn = 0, swapping = false, shown = -1, raf = 0, parked = false, dirty = true, quality = 1;
  renderer.setPixelRatio(1); renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping; renderer.setClearColor(0x000000, 1);
  const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
  const rtType = hdr ? THREE.HalfFloatType : THREE.UnsignedByteType;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(28, 1.6, 0.1, 400);
  const G = { uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uFogC: { value: lin('#020403') }, uFogNF: { value: new THREE.Vector2(40, 260) } };
  const u = (o) => Object.assign({}, G, o);
  const rouse = () => { if (parked && !dead) { parked = false; raf = requestAnimationFrame(loop); } }, ask = () => { dirty = true; rouse(); };
  const waits = [], parts = [], texLoader = new THREE.TextureLoader();   // a room's light is waited for a moment; its parts for as long as the guard gives it

  const K = {
    host, stage, guard, scene, camera, renderer, G, u, ask, slice, phone, at,
    get narrow() { return mqNarrow.matches; }, get reduced() { return reduced; }, get paused() { return paused; }, get size() { return [CW, CH]; }, get time() { return time; },
    cp: new THREE.Vector3(), ct: new THREE.Vector3(), view: { f: 28, c: [0.5, 0.5] }, ptr: { x: 0, y: 0, rx: 0, ry: 0, on: 0 },   // the pointer: eased (x, y), as it is (rx, ry), over the stage or not
    tex(path, done) { waits.push(new Promise((res) => texLoader.load(at(path), (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; done(t); ask(); res(); }, undefined, res))); },
    // a baked piece (Blender): non-indexed, x y z u v material each. done(geometry)
    bin(path, done) {
      parts.push(fetch(at(path)).then((r) => r.ok ? r.arrayBuffer() : Promise.reject()).then((buf) => {
        const f = new Float32Array(buf), n = f[0], pos = new Float32Array(n * 3), uv = new Float32Array(n * 2), mt = new Float32Array(n);
        for (let i = 0; i < n; i++) { const o = 1 + i * 6; pos.set([f[o], f[o + 1], f[o + 2]], i * 3); uv.set([f[o + 3], f[o + 4]], i * 2); mt[i] = f[o + 5]; }
        const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); geo.setAttribute('aMat', new THREE.BufferAttribute(mt, 1)); geo.computeVertexNormals();
        done(geo); ask();
      }).catch(fail));
    },
    // a thing drawn n times, and its image under the floor (the same instances, y turned over; its shader discards what crosses)
    pair(geo, mat, n) {
      const a = new THREE.InstancedMesh(geo, mat(1), n), b = new THREE.InstancedMesh(geo, mat(-1), n);
      b.instanceMatrix = a.instanceMatrix; b.scale.y = -1; a.frustumCulled = b.frustumCulled = false; scene.add(a, b); return a;
    },
    // a baked piece with its light map, drawn once per matrix. o: gain, pow (a curve on the light), tile (its place in a 2 x 2 atlas), top (from what height it goes into the night), green (how strong an opening's light is, and its ceiling), warm (what green only tinges stays brass). Answers { lit: one light a copy, mesh: when it has arrived }
    piece(path, U, mats, o = {}) {
      const h = { mesh: null, lit: null }, lit = h.lit = new THREE.InstancedBufferAttribute(new Float32Array(mats.length).fill(1), 1), t = o.tile, P = 1 / 64;
      K.bin(path, (geo) => {
        if (t) { const uv = geo.attributes.uv.array; for (let i = 0; i < uv.length; i += 2) { uv[i] = (t[0] + P + uv[i] * (1 - 2 * P)) / 2; uv[i + 1] = (t[1] + P + uv[i + 1] * (1 - 2 * P)) / 2; } }
        geo.setAttribute('aLit', lit);
        const a = K.pair(geo, (mir) => new THREE.ShaderMaterial({ uniforms: Object.assign({}, U, { uMir: { value: mir }, uGain: { value: o.gain || 1 }, uPow: { value: o.pow || 1 }, uTopF: { value: new THREE.Vector2(...(o.top || [99, 100])) }, uGl: { value: new THREE.Vector2(...(o.green || [0.26, 0.7])) }, uWarm: { value: o.warm || 0 }, uG: { value: GREEN } }), side: THREE.DoubleSide,
          vertexShader: /* glsl */`attribute float aMat, aLit; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vLit;
            void main(){ vUv = uv; vL = position; vNl = normal; vMat = aMat; vLit = aLit; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = mat3(instanceMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w; }`,
          fragmentShader: /* glsl */`uniform sampler2D tLM; uniform float uHas, uGain, uMir, uPow, uWarm; uniform vec2 uTopF, uGl; uniform vec3 uCam, uG; varying vec3 vW, vN, vL, vNl; varying vec2 vUv; varying float vMat, vLit; ${FOG} ${HASH}
            void main(){
              if (vW.y * uMir < 0.0) discard;
              vec3 Nl = abs(normalize(vNl)), pw = vec3(vW.x, abs(vW.y), vW.z), lm = uHas > 0.5 ? texture2D(tLM, vUv).rgb : vec3(0.0);
              lm *= pow(max(dot(lm, vec3(0.3, 0.6, 0.1)), 1e-4), uPow - 1.0) * uGain * vLit;                         // a curve on the light, its colour kept
              float gl = clamp((lm.g - lm.r) / max(lm.g, 1e-4) * 3.0, 0.0, 1.0); lm = mix(lm, dot(lm, vec3(0.3, 0.6, 0.1)) * vec3(1.42, 0.90, 0.33), uWarm * (1.0 - gl)); lm = mix(lm, uG * min(dot(lm, vec3(0.3, 0.6, 0.1)) * uGl.x, uGl.y), gl);   // lit by an opening's green: green, never white
              float br = brushed(vL.x * Nl.z + vL.z * Nl.x + (vL.x + vL.z) * Nl.y), sheen = pow(1.0 - abs(dot(normalize(vN), normalize(uCam - pw))), 2.5);
              vec3 col = vMat < 1.5 ? lm * (0.62 + 0.62 * br + sheen * 1.1) : vMat < 2.5 ? lm * vec3(0.33, 0.27, 0.215) + lm * sheen * 0.3 : vMat < 3.5 ? lm * vec3(0.3, 0.33, 0.31) + lm * sheen * 0.8 + vec3(0.006, 0.008, 0.007) : lm * 0.6;
              col *= 1.0 - 0.94 * smoothstep(uTopF.x, uTopF.y, pw.y);
              gl_FragColor = vec4(mix(col * (uMir < 0.0 ? 0.6 : 1.0), uFogC, fogF(length(uCam - pw))), 1.0);
            }` }), mats.length);
        mats.forEach((m, i) => a.setMatrixAt(i, m)); h.mesh = a;
      });
      return h;
    },
    lightMap(path) { const U = u({ tLM: { value: null }, uHas: { value: 0 } }); K.tex(path, (t) => { U.tLM.value = t; U.uHas.value = 1; }); return U; },
    // the floor: wet black; what lies under it is the room's mirror image. light(p, d) in GLSL gives what falls on it
    floor(light, uni = {}) {
      const U = u(Object.assign({ uInk: { value: lin('#060A08') }, uG: { value: GREEN }, uGrid: { value: 0.3 }, uWet: { value: new THREE.Vector2(0.86, 0.42) } }, uni));
      const m = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false,
        vertexShader: /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
        fragmentShader: /* glsl */`uniform vec3 uCam, uInk, uG; uniform float uTime, uGrid; uniform vec2 uWet; varying vec3 vW; ${FOG} ${HASH} const vec3 warm = vec3(1.0, 0.8, 0.55);
          ${light}
          void main(){
            vec2 p = vW.xz; float d = length(uCam - vW); vec3 L = lightAt(p, d);
            vec2 q = p / 1.3, gw = fwidth(q), e = abs(fract(q - 0.5) - 0.5) / max(gw, vec2(1e-4)); float joint = (1.0 - min(min(e.x, e.y) / 1.3, 1.0)) * (1.0 - smoothstep(0.08, 0.4, max(gw.x, gw.y)));   // stone slabs: their joints show where light falls
            vec2 id = floor(q - 0.5); float slab = 0.82 + 0.36 * h11(id.x * 7.0 + id.y * 31.0);
            vec3 col = uInk * 0.5 + L * (0.12 * slab + joint * uGrid * 0.35);
            float ndv = clamp(normalize(uCam - vW).y, 0.0, 1.0), a = mix(uWet.x, uWet.y, pow(1.0 - ndv, 2.0)) + (slab - 1.0) * 0.12, f = fogF(d);
            gl_FragColor = vec4(mix(col, uFogC, f), mix(clamp(a, 0.0, 1.0), 1.0, f));
          }` }));
      m.rotation.x = -Math.PI / 2; m.renderOrder = 1; scene.add(m); return U;
    },
    // lights that are things: boxes by the hundred, one draw, and their image
    boxes(n, mirrorK = 0.6, fade = 0) {
      const geo = new THREE.BoxGeometry(1, 1, 1), col = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); geo.setAttribute('aCol', col);
      const a = K.pair(geo, (mir) => new THREE.ShaderMaterial({ uniforms: u({ uMir: { value: mir }, uMK: { value: mirrorK }, uFade: { value: fade } }), side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, forceSinglePass: true,
        vertexShader: /* glsl */`attribute vec4 aCol; varying vec3 vW; varying vec4 vCol; void main(){ vCol = aCol; vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
        fragmentShader: /* glsl */`uniform vec3 uCam; uniform float uMir, uMK, uFade; varying vec3 vW; varying vec4 vCol; ${FOG}
          void main(){ if (vW.y * uMir < 0.0) discard; gl_FragColor = vec4(vCol.rgb * vCol.a * (1.0 - fogF(length(uCam - vW))) * (uMir < 0.0 ? uMK * exp(vW.y * uFade) : 1.0), 1.0); }` }), n);
      a.renderOrder = 3; scene.children[scene.children.length - 1].renderOrder = 3;
      const M = a.instanceMatrix.array; M.fill(0);
      return {
        put(i, x, y, z, sx, sy, sz) { const o = i * 16; M[o] = sx; M[o + 5] = sy; M[o + 10] = sz; M[o + 12] = x; M[o + 13] = y; M[o + 14] = z; M[o + 15] = 1; },
        seg(i, p, q, w) { this.put(i, (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, (p[2] + q[2]) / 2, Math.abs(q[0] - p[0]) + w, Math.abs(q[1] - p[1]) + w, Math.abs(q[2] - p[2]) + w); },
        tint(i, c, k) { const o = i * 4; col.array[o] = c.x; col.array[o + 1] = c.y; col.array[o + 2] = c.z; col.array[o + 3] = k; },
        done() { a.instanceMatrix.needsUpdate = true; col.needsUpdate = true; },
      };
    },
    // dust in the lamps' air: small discs, always around the camera
    dust(n, box, warmAt, k = 1) {
      const rnd = rng(99), pos = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) pos[i] = rnd();
      const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); const U = u({ uPx: { value: 1000 } });
      const pts = new THREE.Points(geo, new THREE.ShaderMaterial({ uniforms: U, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
        vertexShader: /* glsl */`uniform float uTime, uPx; uniform vec3 uCam; varying float vA; varying vec3 vC; ${FOG}
          void main(){ vec3 box = vec3(${box.map((v) => v.toFixed(1)).join(', ')}), p = position * box; p.x += sin(uTime * 0.05 + position.z * 20.0) * 0.4; p.y += uTime * 0.02;
            p = mod(p - uCam + box * 0.5, box) - box * 0.5 + uCam; p.y = abs(p.y) + 0.05; float warm = ${warmAt};
            vec4 mv = viewMatrix * vec4(p, 1.0); float d = max(-mv.z, 0.05), sz = 0.03 * uPx / d; vA = (0.12 + warm * 0.9) * ${k.toFixed(2)} * smoothstep(1.0, 3.5, d) * (1.0 - fogF(d)) * min(1.0, sz / 1.5);
            vC = mix(vec3(0.75, 0.95, 0.86), vec3(1.0, 0.86, 0.66), warm); gl_PointSize = clamp(sz, 1.5, 0.012 * uPx); gl_Position = projectionMatrix * mv; }`,
        fragmentShader: /* glsl */`varying float vA; varying vec3 vC; void main(){ float r = length(gl_PointCoord * 2.0 - 1.0); if (r > 1.0) discard; gl_FragColor = vec4(vC * exp(-r * r * 5.0) * vA, 1.0); }` }));
      pts.frustumCulled = false; pts.renderOrder = 6; scene.add(pts); K.lens = U.uPx; return pts;
    },
    // a label that rides on a thing. place(el, point, opacity, [side order], [limits]): beside it where it fits, else over it
    project(p) { tmp.copy(p).project(camera); return [(tmp.x * 0.5 + 0.5) * CW, (-tmp.y * 0.5 + 0.5) * CH, tmp.z]; },
    label(el, p, o, opt = {}) {
      if (!el) return;
      if (o > 0.02) {
        const [px, py, z] = K.project(p), w = el.offsetWidth, h = el.offsetHeight, pad = 12, lo = opt.lo ?? pad, hi = opt.hi ?? CW - pad, gap = opt.gap ?? 18;
        if (z >= 1 || py < 70 || py > CH - 30) o = 0;
        else {
          let side = opt.over ? 'is-c' : px + gap + w <= hi ? '' : px - gap - w >= lo ? 'is-l' : 'is-c';
          const x = side === '' ? px + gap : side === 'is-l' ? px - gap - w : clamp(px - w / 2, lo, Math.max(lo, hi - w)), y = side === 'is-c' ? py - h - (opt.up ?? 12) : py - h / 2;
          if (el._side !== side) { el.classList.remove('is-l', 'is-c'); if (side) el.classList.add(side); el._side = side; }
          el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
        }
      }
      el.style.opacity = o > 0.02 ? Math.min(1, o).toFixed(2) : '0';
    },
  };
  const tmp = new THREE.Vector3();

  // ---------------------------------------------------------------- develop: bloom, the film's curve, grain; and quiet where words stand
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
        float knee = at * 0.5, s = clamp(l - at + knee, 0.0, 2.0 * knee); s = s * s / (4.0 * knee + 1e-4); gl_FragColor = vec4(c * max(s, l - at) / max(l, 1e-4), 1.0); }`);
  const downMat = fsMat({ tex: { value: null }, px: { value: new THREE.Vector2() } }, /* glsl */`uniform sampler2D tex; uniform vec2 px; varying vec2 vUv; ${DOWN} void main(){ gl_FragColor = vec4(down13(tex, vUv, px), 1.0); }`);
  const upMat = fsMat({ tex: { value: null }, base: { value: null }, px: { value: new THREE.Vector2() }, k: { value: 0.7 } }, /* glsl */`uniform sampler2D tex, base; uniform vec2 px; uniform float k; varying vec2 vUv;
      void main(){ vec3 c = texture2D(tex, vUv).rgb * 4.0;
        c += (texture2D(tex, vUv + px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv - px * vec2(1.0, 0.0)).rgb + texture2D(tex, vUv + px * vec2(0.0, 1.0)).rgb + texture2D(tex, vUv - px * vec2(0.0, 1.0)).rgb) * 2.0;
        c += texture2D(tex, vUv + px).rgb + texture2D(tex, vUv - px).rgb + texture2D(tex, vUv + px * vec2(1.0, -1.0)).rgb + texture2D(tex, vUv + px * vec2(-1.0, 1.0)).rgb;
        gl_FragColor = vec4(mix(texture2D(base, vUv).rgb, c / 16.0, k), 1.0); }`);
  // quiet: three rectangles of the picture (x0, y0, x1, y1 from the top left, 0 to 1), how dark each is, how softly it ends (px)
  const devU = { tScene: { value: null }, tBloom: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uPx: { value: 1 }, uExposure: { value: 1.2 }, uBloom: { value: 0.55 }, uGrain: { value: 0.016 }, uVig: { value: 0.45 }, uFrame: { value: 0 },
    uEnd: { value: 0 }, uInk: { value: lin('#0E1512') }, uTop: { value: 0.08 }, uQ: { value: [0, 1, 2].map(() => new THREE.Vector4(0, 0, 0, 0)) }, uQk: { value: new THREE.Vector3(0, 0, 0) }, uQs: { value: new THREE.Vector3(160, 160, 160) } };
  const developMat = fsMat(devU, /* glsl */`
      uniform sampler2D tScene, tBloom; uniform vec2 uRes; uniform vec3 uQk, uQs; uniform vec4 uQ[3]; uniform float uPx, uExposure, uBloom, uGrain, uVig, uFrame, uEnd, uTop; uniform vec3 uInk; varying vec2 vUv;
      vec3 rrt(vec3 v){ vec3 a = v * (v + 0.0245786) - 0.000090537; vec3 b = v * (0.983729 * v + 0.4329510) + 0.238081; return a / b; }
      vec3 film(vec3 c){
        const mat3 inM = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);
        const mat3 outM = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
        return clamp(outM * rrt(inM * c), 0.0, 1.0); }
      float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
      const vec3 LW = vec3(0.2126, 0.7152, 0.0722);
      float quiet(vec4 q, float k, float soft){ vec2 p = vec2(vUv.x, 1.0 - vUv.y), o = max(max(q.xy - p, p - q.zw), 0.0) * uRes / uPx; return k * (1.0 - smoothstep(0.0, soft, length(o))); }
      void main(){
        vec3 c = texture2D(tScene, vUv).rgb, b = texture2D(tBloom, vUv).rgb;
        c += b * uBloom + dot(b, LW) * vec3(1.0, 0.3, 0.1) * 0.035;
        c *= (1.0 - quiet(uQ[0], uQk.x, uQs.x)) * (1.0 - quiet(uQ[1], uQk.y, uQs.y)) * (1.0 - quiet(uQ[2], uQk.z, uQs.z));   // where words stand, the room is night
        c *= 1.0 - 0.9 * smoothstep(1.0 - uTop * 2.6, 1.0 - uTop * 0.8, vUv.y);               // and under the page's own bar
        c *= uExposure; c *= mix(vec3(0.9, 1.0, 0.965), vec3(1.0), smoothstep(0.02, 0.5, dot(c, LW)));
        c = film(c); float l = dot(c, LW); c = mix(vec3(l), c, 1.08);
        vec2 q = (vUv - 0.5) * vec2(1.0, uRes.y / uRes.x) * 2.0; c *= 1.0 - uVig * smoothstep(0.35, 1.3, length(q));
        c += vec3(0.0009, 0.0016, 0.0013) * (1.0 - smoothstep(0.0, 0.08, l));
        c = mix(c, uInk, uEnd * (1.0 - smoothstep(0.0, 0.42, vUv.y)));                        // its foot becomes the ink the page below stands on
        c = mix(c * 12.92, 1.055 * pow(max(c, 0.0), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
        float n = hash(gl_FragCoord.xy + uFrame * vec2(17.13, 31.71)) + hash(gl_FragCoord.yx + uFrame * vec2(7.77, 3.19)) - 1.0;
        gl_FragColor = vec4(c + n * uGrain * (0.45 + 0.55 * (1.0 - smoothstep(0.0, 0.7, l))), 1.0);
      }`);
  K.dev = devU;
  // the words el keep quiet around them: its box in the stage, grown by pad px
  K.quiet = (i, el, k, soft = 160, pad = 0) => {
    const q = devU.uQ.value[i]; devU.uQk.value.setComponent(i, k); devU.uQs.value.setComponent(i, soft); if (!el || !(k > 0)) return;
    const r = el.getBoundingClientRect(), b = stage.getBoundingClientRect(); q.set((r.left - b.left - pad) / CW, (r.top - b.top - pad) / CH, (r.right - b.left + pad) / CW, (r.bottom - b.top + pad) / CH);
  };
  K.night = (i, x0, y0, x1, y1, k, soft) => { devU.uQ.value[i].set(x0 / CW, y0 / CH, x1 / CW, y1 / CH); devU.uQk.value.setComponent(i, k); devU.uQs.value.setComponent(i, soft); };   // or a rectangle by hand (px of the stage)
  let W = 2, H = 2, CW = 1, CH = 1, sceneRT = null, bd = [], bu = [];
  const NB = phone ? 4 : 5, rt = (w, h, depth) => new THREE.WebGLRenderTarget(Math.max(2, Math.round(w)), Math.max(2, Math.round(h)), { type: rtType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: !!depth, samples: depth && hdr && quality === 1 ? (phone ? 2 : 4) : 0 });   // smooth edges, the first thing a slow card gives up
  function resize() {
    CW = stage.clientWidth || 1; CH = stage.clientHeight || 1;
    const dpr = Math.min(window.devicePixelRatio || 1, phone ? 2 : 1.5) * quality, w = Math.round(CW * dpr), h = Math.round(CH * dpr);
    devU.uPx.value = dpr; const nav = document.querySelector('.nav'), b = nav && nav.getBoundingClientRect(), r = stage.getBoundingClientRect(); devU.uTop.value = b && r.top + scrollY < b.height ? Math.min(0.14, b.height / CH) : 0.0001;
    if (w === W && h === H) return;
    W = w; H = h; renderer.setSize(W, H, false); [sceneRT, ...bd, ...bu].forEach((t) => t && t.dispose()); sceneRT = rt(W, H, true); bd = []; bu = [];
    for (let i = 0; i < NB; i++) { const k = 2 ** (i + 1); bd.push(rt(W / k, H / k)); bu.push(rt(W / k, H / k)); }
    devU.uRes.value.set(W, H); camera.aspect = W / H; ask();
  }
  function develop() {
    brightMat.uniforms.tex.value = sceneRT.texture; brightMat.uniforms.px.value.set(1 / W, 1 / H); pass(brightMat, bd[0]);
    for (let i = 1; i < NB; i++) { downMat.uniforms.tex.value = bd[i - 1].texture; downMat.uniforms.px.value.set(1 / bd[i - 1].width, 1 / bd[i - 1].height); pass(downMat, bd[i]); }
    for (let i = NB - 2; i >= 0; i--) { const src = i === NB - 2 ? bd[NB - 1] : bu[i + 1]; upMat.uniforms.tex.value = src.texture; upMat.uniforms.base.value = bd[i].texture; upMat.uniforms.px.value.set(1 / src.width, 1 / src.height); pass(upMat, bu[i]); }
    devU.tScene.value = sceneRT.texture; devU.tBloom.value = bu[0].texture; devU.uFrame.value = (frames++) % 4096; pass(developMat, null);
  }

  await slice();
  const room = await make(K);
  if (dead) { renderer.dispose(); return; }
  time = room.t0 || 0;                                               // the moment the clock starts at: the still's
  await slice();
  // ---------------------------------------------------------------- a frame
  function render(t, sv, dt) {
    room.cam(sv, t);
    if (api.view) { K.cp.fromArray(api.view.p); K.ct.fromArray(api.view.t); K.view.f = api.view.f; if (api.view.c) K.view.c = api.view.c; }   // a camera placed by hand (trying a view)
    camera.fov = K.view.f; camera.position.copy(K.cp); camera.up.set(0, 1, 0); camera.lookAt(K.ct);
    camera.setViewOffset(W, H, (0.5 - K.view.c[0]) * W, (0.5 - K.view.c[1]) * H, W, H); camera.updateMatrixWorld();
    G.uTime.value = t; G.uCam.value.copy(camera.position); if (K.lens) K.lens.value = H / (2 * Math.tan((camera.fov * Math.PI) / 360));
    const more = room.update(t, sv, dt);
    renderer.setRenderTarget(sceneRT); renderer.clear(); renderer.render(scene, camera); develop();
    return more;
  }
  const scrollS = () => { const r = host.getBoundingClientRect(), span = r.height - CH; return room.pinned && span > 0 ? clamp(-r.top / span) : 0; };
  const begin = () => { if (!started) { started = true; host.classList.add('is-on'); dirty = true; } };   // one frame more: the labels are laid out from here on, and a room at rest would keep the place they had without a width
  const nap = () => { cancelAnimationFrame(raf); parked = true; last = 0; };
  function loop(now) {
    if (dead) return;
    if (!visible || (!onScreen && started)) { parked = true; last = 0; return; }     // the first frame is drawn wherever the reader is
    raf = requestAnimationFrame(loop);
    if (api.frozen) { last = 0; return; }
    const dt = last ? Math.min((now - last) / 1000, 0.1) : 0.016, to = api.hold != null ? api.hold : scrollS(); last = now;
    if (reduced) {                                                                   // one still per station, crossfaded; a change of the page's state redraws it
      s = to; const words = room.dom(s, Infinity), want = room.pinned ? Math.round(s) : 0;
      if (shown < 0) shown = want;
      if (want !== shown && !swapping) { swapping = true; canvas.style.opacity = '0'; setTimeout(() => { shown = want; dirty = true; swapping = false; canvas.style.opacity = ''; }, 260); }
      if (dirty && !swapping) { dirty = false; render(room.stillT(shown), shown, 1e3); begin(); }
      if (!dirty && !swapping && !words) nap();
      return;
    }
    const before = s; s += (to - s) * (1 - Math.exp(-dt * 7)); if (Math.abs(to - s) < 0.0003) s = to;
    if (!paused) { const e = 1 - Math.exp(-dt * 3); K.ptr.x += (ptrX * ptrOn - K.ptr.x) * e; K.ptr.y += (ptrY * ptrOn - K.ptr.y) * e; }
    const swing = !paused && Math.abs(K.ptr.x - ptrX * ptrOn) + Math.abs(K.ptr.y - ptrY * ptrOn) > 0.004;
    if (!(room.alive && !paused) && !swing && !dirty && !busy && s === before) return nap();
    if (!paused || busy) time += dt;
    // hold the frame rate: give up resolution before smoothness; the new size is set before the frame is drawn (a canvas given a new size is empty until then)
    if (dt > 0.024) slow++; else slow = Math.max(0, slow - 1);
    if (slow > 45 && quality > 0.6 && api.hold == null) { quality *= 0.85; slow = 0; resize(); }
    dirty = false; const words = room.dom(s, dt); busy = !!render(time, s, dt) || words; if (paused && room.alive) busy = words; begin();
  }

  // ---------------------------------------------------------------- wiring
  const api = { hold: null, frozen: false, view: null, room, K, get frames() { return frames; }, get s() { return s; }, get quality() { return quality; }, get size() { return [W, H]; },
    at(v, t) { api.hold = v; s = v; if (t != null) time = t; ask(); },
    snap(v, t, q) { if (v != null) { s = v; api.hold = v; } if (t != null) time = t; room.dom(s, Infinity); render(time, s, 1e3); return canvas.toDataURL('image/webp', q || 0.8); },
    tick(t) { api.frozen = true; s = scrollS(); const dt = clamp(t - time, 0.001, 0.1); time = t; room.dom(s, dt); render(time, s, dt); begin(); } };   // one exact frame (for recording)
  if (!guard.hold(room.posed + ', .rc-cv', room.part)) { renderer.dispose(); return; }   // let go meanwhile: final
  const { on, onP, watch } = guard;
  window.__rc = api;
  // The room can be let go while three.js waits for its programs (warm). Losing the context ends that wait; only then may
  // the renderer forget the programs three.js asks about.
  let warm; const end = () => renderer.dispose();
  stop = () => { dead = true; if (room.end) room.end(); renderer.forceContextLoss(); Promise.resolve(warm).then(end, end); delete window.__rc; };
  host.classList.add('is-live'); resize();
  watch(new ResizeObserver(() => { resize(); ask(); }), stage);
  watch(new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; ask(); }, { rootMargin: '80px' }), stage);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; last = 0; rouse(); }, on);
  if (room.pinned) addEventListener('scroll', ask, onP);
  if (room.sway) guard.pointer((x, y, k) => { ptrX = x; ptrY = y; ptrOn = k; K.ptr.rx = x; K.ptr.ry = y; K.ptr.on = k; rouse(); });
  const btn = host.querySelector('.rc-motion');
  const calm = () => { reduced = mqReduce.matches; shown = -1; host.classList.toggle('is-calm', reduced); if (btn) btn.hidden = reduced || !room.alive; ask(); };
  mqReduce.addEventListener('change', calm, on); calm(); mqNarrow.addEventListener('change', ask, on);
  if (document.fonts) document.fonts.ready.then(ask);
  guard.motion(btn, 'Play motion', (p) => { paused = p; ask(); });
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); fail(); }, on);
  // every program is compiled before the first frame is asked for, without holding the main thread
  const pre = new THREE.Scene(); for (const m of [brightMat, downMat, upMat, developMat]) { const q = new THREE.Mesh(tri, m); q.frustumCulled = false; pre.add(q); }
  await Promise.all(parts); if (dead) return;
  await Promise.race([Promise.all(waits), new Promise((r) => setTimeout(r, 2500))]);
  try {
    for (const k of scene.children.slice()) { renderer.compile(k, camera, scene); await slice(); }
    for (const k of pre.children) { renderer.compile(k, fsCam, pre); await slice(); }
    await (warm = Promise.all([renderer.compileAsync(scene, camera), renderer.compileAsync(pre, fsCam)]));
  } catch (e) { /* the first frame compiles what is missing */ }
  if (!dead) raf = requestAnimationFrame(loop);
}
