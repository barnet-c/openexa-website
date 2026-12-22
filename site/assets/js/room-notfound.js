/* OpenEXA: the 404's room. The six gates every proposal goes through (the Lifecycles page's own pieces, assets/room-lifecycles/)
   stand on one line. The address that was asked for runs along it, through Signal, Predict and Decide, and is stopped in
   the ring of the fourth, Approve; Execute and Settle stay dark behind it. It happens once, in two seconds, and rests:
   nothing here moves by itself after that, so there is no Pause control. */
import { THREE, open, clamp, lerp, sstep, ease, lin, LAMP, GREEN, HOT } from './room-kit.js';

const Z = [8.6, 5.6, 2.6, 0, -4.2, -7.6], START = 0.5, RUN = 1.5;       // the gates along the line (the ring at 0); when the address sets off, and how long it takes
const RED = lin('#E2402F');

open(document.querySelector('[data-room="notfound"]'), async (K) => {
  const { u } = K, tag = K.host.querySelector('.nf-tag'), foot = K.host.querySelector('.rc-cap'), copy = K.host.parentElement.querySelector('.nf-copy');
  const stop = { value: 0 }, lit = { value: [1, 1, 1] }, pulse = { value: new THREE.Vector2(0, 0) };
  K.floor(/* glsl */`uniform float uStop, uLit[3]; uniform vec2 uPulse;
    vec3 lightAt(vec2 p, float d){ vec3 L = vec3(0.0); float z[3]; z[0] = ${Z[0].toFixed(1)}; z[1] = ${Z[1].toFixed(1)}; z[2] = ${Z[2].toFixed(1)};
      for (int i = 0; i < 3; i++) { float dz = p.y - z[i]; L += warm * exp(-(p.x * p.x + dz * dz) / 2.6) * 1.35 * uLit[i]; }
      L += mix(warm * 0.5, vec3(1.0, 0.25, 0.17) * 1.5, uStop) * exp(-(p.x * p.x * 0.5 + p.y * p.y * 0.5));                          // what the ring throws before it
      float r = length(p); L += vec3(1.0, 0.25, 0.17) * uPulse.y * exp(-pow((r - uPulse.x) / 0.3, 2.0));
      return L; }`, { uStop: stop, uLit: lit, uPulse: pulse, uWet: { value: new THREE.Vector2(0.82, 0.46) } });
  const U = K.lightMap(K.phone ? 'assets/room-lifecycles/lm-512.webp' : 'assets/room-lifecycles/lm.webp'), at = (z) => new THREE.Matrix4().makeTranslation(0, 0, z);
  const gates = K.piece('assets/room-lifecycles/gantry.bin', U, [Z[0], Z[1], Z[2], Z[4], Z[5]].map(at), { tile: [0, 0], gain: 1.5, warm: 1 }), ring = K.piece('assets/room-lifecycles/hoop.bin', U, [at(0)], { tile: [1, 0], gain: 1.5, warm: 1 });
  gates.lit.array.set([1, 1, 1, 0.07, 0.05]);
  // the line, the address on it, and each gate's lamp
  const line = K.boxes(3, 0.4), lamps = K.boxes(4, 0.6); [Z[0], Z[1], Z[2]].forEach((z, i) => { lamps.put(i, 0, 2.775, z, 1.06, 0.02, 0.07); }); lamps.put(3, 0, 3.72, 0.25, 0.62, 0.02, 0.05);
  const rimU = u({ uC: { value: new THREE.Vector3() }, uK: { value: 0 }, uIn: { value: 0 } }), rim = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 3.4), new THREE.ShaderMaterial({ uniforms: rimU, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide,
    vertexShader: 'varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: /* glsl */`uniform vec3 uC; uniform float uK, uIn; varying vec2 vP;
      void main(){ float r = length(vP), w = fwidth(r), l = smoothstep(0.957 - w, 0.957, r) * (1.0 - smoothstep(0.976, 0.976 + w, r)), i = r < 0.97 ? 1.0 : 0.0;    // a thin tube of light inside the ring, and what it throws inward and out
        gl_FragColor = vec4(uC * (l * uK + i * uIn * (0.10 + 0.9 * exp(-(0.97 - r) * 5.5)) + (1.0 - i) * uIn * 0.35 * exp(-(r - 0.97) * 7.0)), 1.0); }` }));
  rim.position.set(0, 1.34, 0.02); rim.renderOrder = 3; K.scene.add(rim);
  K.dust(K.phone ? 60 : 160, [10, 5, 16], 'exp(-p.x * p.x * 0.4)', 0.45);
  // the gates' names, cut in their lintels as on the Lifecycles page. The third stands in front of the ring and frames it, so it
  // carries no name: the words in the ring say gate 04, and one gate is named there
  const print = (text, z) => { const cv = document.createElement('canvas'), c = cv.getContext('2d'), font = '500 96px "IBM Plex Mono", ui-monospace, monospace'; c.font = font; const adv = c.measureText('M').width * 1.3; cv.width = Math.ceil(adv * text.length + 40); cv.height = 144; c.font = font; c.fillStyle = '#fff'; c.textBaseline = 'middle';
    for (let i = 0; i < text.length; i++) c.fillText(text[i], 20 + i * adv, 75); const t = new THREE.CanvasTexture(cv); t.anisotropy = 8;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.2 * cv.width / 144, 0.2), new THREE.MeshBasicMaterial({ map: t, color: 0x0a0804, transparent: true, depthWrite: false })); m.position.set(0, 3.0, z + 0.156); m.renderOrder = 2; K.scene.add(m); };
  if (document.fonts) await document.fonts.load('500 96px "IBM Plex Mono"').catch(() => {});
  ['01  SIGNAL', '02  PREDICT'].forEach((n, i) => print(n, Z[i]));

  const P = new THREE.Vector3(0, 1.34, 0); let shownAt = '';
  return {
    alive: false, sway: !K.phone, posed: '.nf-tag, .rc-foot', stillT: () => 9,
    cam(s, t) {
      const n = K.narrow, k = K.reduced ? 0 : 1, e = K.reduced ? 1 : ease(t / 2.6);                         // it settles forward as the address runs
      K.cp.set((n ? -0.25 : -0.75) + K.ptr.x * 0.25 * k, 1.55 + K.ptr.y * 0.1 * k, 8.5 + (1 - e) * 1.5); K.ct.set(0, 1.34, 0); K.view.f = 36; K.view.c = [0.72, 0.545];
      if (n) {                                                                                              // upright: the ring fills what the words leave, and its middle stands in the middle of that, never so low that the caption lies over what the ring says
        const [, h] = K.size, y0 = K.stage.getBoundingClientRect().top, top = copy.getBoundingClientRect().bottom - y0 + 14, R = clamp((h - 14 - top) / 2, 104, 158); K.view.f = 2 * Math.atan(h * 1.17 / R / 2 / 8.5) * 180 / Math.PI;
        tag.style.width = (R * 1.5).toFixed(0) + 'px'; tag.classList.toggle('is-small', R < 132);
        const y = Math.min(Math.max(top + R, (top + h - 30) / 2), foot.getBoundingClientRect().top - y0 - 8 - tag.offsetHeight / 2); K.view.c = [0.5, y / h];
        if (y - R < top - 24 && tag.offsetHeight) setTimeout(K.guard.off, 0);                                                                // no room for the ring between the words and the caption: the ordinary page says it in a line of its own
      } else tag.style.width = '';
      K.G.uFogNF.value.set(9, 34);
    },
    update(t) {
      const run = ease((t - START) / RUN), z = lerp(8.5, 0.35, run), hit = sstep(START + RUN - 0.06, START + RUN + 0.12, t), after = t - START - RUN, calm = K.reduced;
      const flash = calm ? 0 : Math.max(0, 1 - after / 0.9) * hit; stop.value = hit;
      line.put(0, 0, 0.014, (z + 12) / 2, 0.02, 0.008, 12 - z); line.tint(0, GREEN, 0.5);                    // drawn as far as the address has come
      line.put(1, 0, 0.05, z + 0.32, 0.045, 0.045, 0.6); line.tint(1, HOT, 3.4 * (1 - hit) * sstep(0.1, 0.5, t)); line.put(2, 0, 0.014, 0.42, 0.03, 0.01, 0.36); line.tint(2, RED, 2.2 * hit); line.done();
      for (let i = 0; i < 3; i++) lamps.tint(i, LAMP, K.narrow ? 0.2 : 2.4);   // on a phone the words stand where the lamp is
      lamps.tint(3, LAMP, 1.6); lamps.done();
      rimU.uC.value.copy(GREEN).lerp(RED, hit); rimU.uK.value = lerp(0.7, 2.6, hit) + 5 * flash; rimU.uIn.value = lerp(0.03, 0.34, hit) + 0.5 * flash;
      if (hit && after < 1.5 && !calm) pulse.value.set(0.9 + after * 2.4, 0.9 * (1 - after / 1.5)); else pulse.value.set(0, 0);
      // the address, in the ring
      const [x, y] = K.project(P), w = tag.offsetWidth, h = tag.offsetHeight, tr = `translate3d(${(x - w / 2).toFixed(1)}px,${(y - h / 2).toFixed(1)}px,0)`; if (tr !== shownAt) { shownAt = tr; tag.style.transform = tr; }
      tag.style.opacity = (calm ? 1 : sstep(START + RUN + 0.1, START + RUN + 0.5, t)).toFixed(2);
      return t < START + RUN + 2;
    },
    dom() { K.quiet(0, copy, K.narrow ? 0.996 : 0.8, K.narrow ? 56 : 190, K.narrow ? 24 : 20); return false; },
  };
});
