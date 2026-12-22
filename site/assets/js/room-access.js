/* OpenEXA: Request access's room. The page's own letter (an ordinary HTML figure) stands in the opening of the Execution
   Council's door, and the door is drawn round it: wherever the page has set the sheet, at whatever size, the camera is
   placed so that the jambs stand beside it and the floor lies under it. The sheet lights the floor, more with every field
   that is filled in; when the draft is ready the threshold turns bright. Nothing moves by itself: the room answers the
   form's own states (access.js) and rests. The door is modelled and baked in Blender (tools/blender/room_access.py). */
import { THREE, open, clamp, GREEN, HOT, REJ, PAPER } from './room-kit.js';

const GW = 1.15, GH = 3.7, T = 1.4, D = 11, EYE = 1.5, LIFT = 0.16;   // the opening's half width, its height, the wall's depth; the lens's distance and height; the sheet's lower edge over the floor
const FIELDS = ['interest', 'name', 'email', 'organization', 'role', 'assets', 'message', 'accredited'];

open(document.querySelector('[data-room="access"]'), async (K) => {
  const { u } = K, letter = document.querySelector('[data-letter]'), box = document.querySelector('.access-form'), form = box.querySelector('form'), ok = box.querySelector('.form-ok');
  const glow = { value: 0.4 }, door = { value: 1 }, red = { value: 0 }, sheet = { value: new THREE.Vector2(0.9, 1.5) };
  K.floor(/* glsl */`uniform float uGlow, uDoor, uRed; uniform vec2 uSheet;
    vec3 lightAt(vec2 p, float d){
      vec3 L = uG * uDoor * 0.6 * exp(-(p.x * p.x * 0.55 + pow(p.y - 0.3, 2.0) * 0.12)) * step(-1.4, p.y);
      for (int k = -3; k <= 3; k++) { float x = float(k) * 2.6 + (k == 0 ? 0.0 : sign(float(k)) * 0.05); if (k == 0) continue; L += warm * 0.55 * exp(-(pow(p.x - x, 2.0) * 1.1 + pow(p.y - 0.4, 2.0) * 0.35)) * step(0.0, p.y); }
      float sx = max(abs(p.x) - uSheet.x, 0.0), sz = max(p.y - 0.6, 0.0); L += vec3(1.0, 0.95, 0.86) * uGlow * 2.1 * exp(-(sx * sx * 1.4 + sz * 0.62)) * step(0.2, p.y);   // the sheet's own light
      return mix(L, vec3(1.0, 0.22, 0.16) * dot(L, vec3(0.4)), uRed * 0.55); }`, { uGlow: glow, uDoor: door, uRed: red, uSheet: sheet, uWet: { value: new THREE.Vector2(0.84, 0.5) } });
  const leaf = K.piece('assets/room-company/door.bin', K.lightMap('assets/room-company/door-lm.webp'), [new THREE.Matrix4()], { gain: 1.376 * 1.7, pow: 1.4, green: [0.12, 0.2], warm: 1 });
  // the light on the opening's edges, the threshold, and the sheet itself (a pale slab behind the page's letter: its glow, and its image in the floor)
  const edge = K.boxes(6, 0.5, 0.5), slab = K.boxes(1, 0.17, 2.2); let high = 0;
  // a long letter has a taller door: the piece is drawn out upward, its lintel stays above the sheet
  const build = (k) => { if (Math.abs(k - high) < 0.01 || !leaf.mesh) return; high = k; leaf.mesh.setMatrixAt(0, new THREE.Matrix4().makeScale(1, k, 1)); leaf.mesh.instanceMatrix.needsUpdate = true;
    [0.42, -T + 0.1].forEach((z, i) => [-1, 1].forEach((sd, j) => edge.put(i * 2 + j, sd * (GW - 0.006), GH * k / 2, z, 0.011, GH * k, 0.011))); edge.put(4, 0, GH * k - 0.012, 0.42, GW * 2, 0.011, 0.011); };
  K.dust(K.phone ? 90 : 220, [14, 5, 9], 'exp(-p.x * p.x * 0.1)', 0.4);

  // ---------------------------------------------------------------- the form's own states, read from the page: the room says nothing the form does not
  let state = 'draft', since = 0, filled = 0, now = 0;
  const read = () => {
    const err = form.querySelector('[data-form-error]');
    if (ok.classList.contains('show')) return ok.querySelector('[data-mailto]').hidden ? 'sent' : 'ready';
    if (form.getAttribute('aria-busy') === 'true') return 'sending';
    return (err && !err.hidden) || form.querySelector('[aria-invalid="true"]') ? 'refused' : 'draft';
  };
  const sync = () => {
    const st = read(); if (st !== state) { state = st; since = now; K.host.setAttribute('data-door', st); }
    const asked = FIELDS.map((n) => form.elements.namedItem(n)).filter((e) => e && !e.disabled);   // a request that is not asked for its assets is whole without them
    filled = asked.filter((e) => (e.type === 'checkbox' ? e.checked : String(e.value || '').trim())).length / asked.length; K.ask();
  };
  const mo = new MutationObserver(sync); mo.observe(box, { subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'aria-busy', 'aria-invalid'] });
  form.addEventListener('input', sync, K.guard.on); form.addEventListener('change', sync, K.guard.on); K.guard.watch(new ResizeObserver(K.ask), letter);
  sync();
  let gl = 0.35, rd = 0, thr = 0.6, M = 200;
  const to = (v, w, dt, k) => v + (w - v) * (1 - Math.exp(-dt * k));
  return {
    alive: false, sway: !K.phone, posed: '.rc-foot', stillT: () => 3, end: () => mo.disconnect(),
    cam() {
      // the opening is as wide as the sheet and a hand's breadth on each side; the floor lies just under it
      const r = letter.getBoundingClientRect(), b = K.stage.getBoundingClientRect(), [w, h] = K.size, wide = w > 960;
      M = (r.width + (wide ? 76 : Math.min(30, w - r.width))) / (2 * GW);                                    // px a metre, in the plane of the door's front
      const k = K.reduced ? 0 : 0.10, sx = K.ptr.x * k, floor = r.bottom - b.top + LIFT * M;
      K.cp.set(sx, EYE, D); K.ct.set(sx, EYE, -10); K.view.f = 2 * Math.atan(h / M / 2 / (D - 0.42)) * 180 / Math.PI;
      K.view.c = [(r.left - b.left + r.width / 2 + sx * M) / w, (floor - EYE * M) / h];
      K.G.uFogNF.value.set(D + 2, D + 60);
      build(Math.max(1, (r.height / M + LIFT + 0.75) / GH)); sheet.value.set(r.width / M / 2, r.height / M); slab.put(0, 0, LIFT + r.height / M / 2, 0.42, r.width / M - 0.03, r.height / M - 0.03, 0.002);
    },
    update(t, s, dt) {
      now = t; const age = t - since, done = state === 'ready' || state === 'sent' || state === 'sending';
      const g = done ? 1.15 : 0.35 + 0.6 * filled, rr = state === 'refused' && (age < 2.2 || K.reduced) ? 1 : 0, th = done ? 4.2 : 0.8 + 0.5 * filled;
      gl = to(gl, g, dt, 4); rd = to(rd, rr, dt, rr ? 9 : 3); thr = to(thr, th, dt, 3);
      glow.value = gl; red.value = rd; door.value = 0.55 + 0.16 * thr;
      const c = rd > 0.4 ? REJ : GREEN, e = rd > 0.4 ? 0.5 * rd : 0.7 + 0.5 * thr; for (let i = 0; i < 5; i++) edge.tint(i, c, i < 2 || i === 4 ? e : e * 0.5);
      edge.put(5, 0, 0.02, 0.5, GW * 2 - 0.06, 0.012, 0.02); edge.tint(5, rd > 0.4 ? REJ : HOT, rd > 0.4 ? 0.8 * rd : thr); edge.done();
      slab.tint(0, PAPER, 0.34 + 0.42 * gl); slab.done();
      return Math.abs(gl - g) > 0.004 || Math.abs(rd - rr) > 0.01 || Math.abs(thr - th) > 0.01 || (state === 'refused' && age < 2.3 && !K.reduced);
    },
    dom() {
      const [w, h] = K.size; if (w > 960) K.night(0, -400, -400, box.getBoundingClientRect().right - K.stage.getBoundingClientRect().left - 30, h + 400, 0.975, 120);   // the form's half is night
      else K.quiet(0, null, 0);
      return false;
    },
  };
});
