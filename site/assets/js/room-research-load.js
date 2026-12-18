/* OpenEXA Research and Blog: how the reading room is asked for (room-research group).
   1. The Research index (.rr): the live room (assets/js/room-research.js, a module with three.js behind it), asked for
      only after the page's load and its first paint, so the first screen is the room's poster until the room draws.
      If it has not started in nine seconds the page stays as it is without it (.is-off): the poster, the list, the plate.
   2. A note, a post, the blog index (.rr-art): no three.js. The hero's still of the room is given a little air where
      WebGL runs: dust in the lamp's light and a slow breath of that light, drawn over the still by one small program
      (about thirty frames a second, none while the hero is off screen, the tab hidden or the motion paused; nothing
      at all under reduced motion: the still is the picture).
   Addresses are taken from the page's own (data-rr-root: '' on a root page, '../' one folder down), never from this
   script's: the deployed copy serves this file from /assets/v/<hash>/js/. */
(function () {
  'use strict';
  const w = document.querySelector('[data-rr]');
  if (!w) return;
  const after = (go) => {                                         // after the load and the first paint, when the page is idle
    let asked = false; const once = () => { if (!asked) { asked = true; go(); } };
    const idle = () => (window.requestIdleCallback ? requestIdleCallback(once, { timeout: 1500 }) : setTimeout(once, 200));
    let n = 0; const ready = () => { if (++n === 2) setTimeout(idle, 350); };
    if (document.readyState === 'complete') ready(); else addEventListener('load', ready, { once: true });
    if (window.PerformanceObserver && (PerformanceObserver.supportedEntryTypes || []).includes('paint')) {
      const po = new PerformanceObserver((l) => { if (l.getEntriesByName('first-contentful-paint').length) { po.disconnect(); ready(); } });
      po.observe({ type: 'paint', buffered: true });
    } else ready();
    setTimeout(once, 6000);
  };

  if (w.classList.contains('rr')) {
    const rootPath = w.getAttribute('data-rr-root') || '';
    const at = (p) => new URL(rootPath + p, document.baseURI).href;
    const quit = () => { if (!w.classList.contains('is-live')) w.classList.add('is-off'); };
    after(() => {
      const add = () => {
        const s = document.createElement('script'); s.type = 'module'; s.src = at('assets/js/room-research.js');
        s.addEventListener('error', quit);
        document.head.appendChild(s);
      };
      // the library is two files; evaluating the first on its own keeps each start-up task short
      import(at('assets/vendor/three/three.core.min.js')).then(() => setTimeout(add, 0), add);
      setTimeout(quit, 9000);
    });
    return;
  }

  // ---------------------------------------------------------------- 2. a still's air
  // where each still's light is and where the page's figure stands, in the still's own frame (0-1 across, 0-1 down;
  // tools/room_research_stills.py takes the stills): lamp [x, y, reach], clear [x0, y0, x1, y1] (no dust over the
  // figure), field [x0, y0, x1, y1] (the agents' floor, where small lights breathe)
  const STILLS = {
    'plate-1600': { lamp: [0.71, 0.15, 0.3], tone: [1.0, 0.82, 0.58], clear: [0.455, 0.12, 0.965, 1.0] },
    'post-1600': { lamp: [0.78, 0.22, 0.27], tone: [1.0, 0.82, 0.58], clear: [0.545, 0.19, 1.0, 1.0] },
    'plate-780': { lamp: [0.5, 0.4, 0.55], tone: [1.0, 0.82, 0.58], clear: [0.0, 0.385, 1.0, 1.0] },
    'door-1600': { lamp: [0.695, 0.555, 0.12], tone: [0.62, 1.0, 0.8], field: [0.62, 0.62, 1.0, 1.0] },
    'door-780': { lamp: [0.52, 0.54, 0.24], tone: [0.62, 1.0, 0.8], field: [0.36, 0.58, 1.0, 1.0] },
  };
  const cv = w.querySelector('.rr-air'), img = w.querySelector('img');
  const btn = w.parentNode && w.parentNode.querySelector('.rr-foot--art .rr-motion');
  const mqReduce = matchMedia('(prefers-reduced-motion: reduce)');
  if (!cv || !img || mqReduce.matches) return;

  after(() => {
    let gl = null;
    try { gl = cv.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power' }); } catch (e) { gl = null; }
    if (!gl) return;
    const prog = (vs, fs) => {
      const p = gl.createProgram();
      [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, 'precision mediump float;' + fs]].forEach(([k, src]) => { const s = gl.createShader(k); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); });
      gl.linkProgram(p); return gl.getProgramParameter(p, gl.LINK_STATUS) ? p : null;
    };
    // dust and the field's small lights: points in the still's frame
    const P = prog(`attribute vec4 a; uniform float t, dpr; uniform vec4 box, lamp, clr, fld; uniform vec2 res; varying float al; varying float warm;
      void main(){
        float s = a.z; vec2 p;
        if (a.w < 0.5) {                                             // a mote: it rises slowly and sways
          p = vec2(fract(a.x + 0.014 * sin(t * 0.09 + s * 40.0)), fract(a.y - t * 0.0045 * (0.5 + s)));
          float d = length((p - lamp.xy) * vec2(1.0, box.w / box.z)) / lamp.z; warm = exp(-d * d);
          al = (0.07 + 0.5 * warm) * (0.7 + 0.3 * sin(t * (0.5 + s) + s * 20.0));
          vec2 e = smoothstep(clr.xy - 0.02, clr.xy + 0.01, p) * (1.0 - smoothstep(clr.zw - 0.01, clr.zw + 0.02, p)); al *= 1.0 - e.x * e.y;
          al *= smoothstep(0.0, 0.06, p.y) * smoothstep(1.0, 0.94, p.y);
          gl_PointSize = (1.6 + 3.4 * s * s) * dpr;
        } else {                                                     // a small light on the agents' floor: it breathes where it stands
          p = fld.xy + a.xy * (fld.zw - fld.xy); warm = 0.0;
          float k = (a.y * a.y); p.x = mix(fld.x + (fld.z - fld.x) * 0.3, p.x, 0.35 + 0.65 * a.y);
          al = fld.z > fld.x ? 0.5 * k * max(0.0, sin(t * (0.35 + s * 0.6) + s * 30.0)) : 0.0;
          gl_PointSize = (1.5 + 5.0 * k) * dpr;
        }
        vec2 px = box.xy + p * box.zw; gl_Position = vec4(px / res * 2.0 - 1.0, 0.0, 1.0); gl_Position.y = -gl_Position.y;
      }`, `varying float al; varying float warm;
      void main(){ vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q); if (r > 1.0) discard; float a = al * exp(-r * 3.0);
        vec3 c = mix(vec3(0.82, 0.96, 0.9), vec3(1.0, 0.86, 0.66), warm); gl_FragColor = vec4(c * a, a); }`);
    // the breath of the light: one soft pool over the lamp's place
    const B = prog('attribute vec2 a; void main(){ gl_Position = vec4(a, 0.0, 1.0); }',
      `uniform vec4 box, lamp; uniform vec3 tone; uniform vec2 res; uniform float t, dpr;
      void main(){ vec2 px = vec2(gl_FragCoord.x, res.y * dpr - gl_FragCoord.y) / dpr; vec2 p = (px - box.xy) / box.zw;
        float d = length((p - lamp.xy) * vec2(1.0, box.w / box.z)) / lamp.z; float a = exp(-d * d * 1.6) * (0.05 + 0.034 * sin(t * 0.7) + 0.012 * sin(t * 1.9 + 1.0));
        gl_FragColor = vec4(tone * a, a); }`);
    if (!P || !B) return;
    const N = 150, M = 90, data = new Float32Array((N + M) * 4);
    let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    for (let i = 0; i < N + M; i++) data.set([rnd(), rnd(), rnd(), i < N ? 0 : 1], i * 4);
    const pb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, pb); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    const qb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, qb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const U = (p, n) => gl.getUniformLocation(p, n);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.disable(gl.DEPTH_TEST); gl.clearColor(0, 0, 0, 0);

    let W = 0, H = 0, dpr = 1, box = [0, 0, 1, 1], still = null, paused = false, seen = true, raf = 0, last = 0, t = 0, on = false;
    const measure = () => {
      const r = cv.getBoundingClientRect(), ri = img.getBoundingClientRect(), cs = getComputedStyle(img);
      dpr = Math.min(window.devicePixelRatio || 1, 1.5); W = Math.max(1, Math.round(r.width)); H = Math.max(1, Math.round(r.height));
      if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
      const nw = img.naturalWidth || 2, nh = img.naturalHeight || 1; let dw = ri.width, dh = ri.height, dx = ri.left - r.left, dy = ri.top - r.top;
      if (cs.objectFit === 'cover') {
        const k = Math.max(ri.width / nw, ri.height / nh), op = (cs.objectPosition || '50% 50%').split(' ').map((v) => (parseFloat(v) || 0) / 100);
        dx += (ri.width - nw * k) * op[0]; dy += (ri.height - nh * k) * (op.length > 1 ? op[1] : 0.5); dw = nw * k; dh = nh * k;
      }
      box = [dx, dy, dw, dh];
      const m = /([a-z]+-\d+)\.webp/.exec(img.currentSrc || img.src || ''); still = (m && STILLS[m[1]]) || null;
    };
    const draw = () => {
      if (!still) return;
      gl.viewport(0, 0, cv.width, cv.height); gl.clear(gl.COLOR_BUFFER_BIT);
      const clr = still.clear || [2, 2, 2, 2], fld = still.field || [0, 0, 0, 0];
      gl.useProgram(B); gl.bindBuffer(gl.ARRAY_BUFFER, qb); let a = gl.getAttribLocation(B, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
      gl.uniform4fv(U(B, 'box'), box); gl.uniform4f(U(B, 'lamp'), still.lamp[0], still.lamp[1], still.lamp[2], 0); gl.uniform3fv(U(B, 'tone'), still.tone); gl.uniform2f(U(B, 'res'), W, H); gl.uniform1f(U(B, 't'), t); gl.uniform1f(U(B, 'dpr'), dpr);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.useProgram(P); gl.bindBuffer(gl.ARRAY_BUFFER, pb); a = gl.getAttribLocation(P, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 4, gl.FLOAT, false, 0, 0);
      gl.uniform4fv(U(P, 'box'), box); gl.uniform4f(U(P, 'lamp'), still.lamp[0], still.lamp[1], still.lamp[2] * 1.6, 0); gl.uniform4fv(U(P, 'clr'), clr); gl.uniform4fv(U(P, 'fld'), fld);
      gl.uniform2f(U(P, 'res'), W, H); gl.uniform1f(U(P, 't'), t); gl.uniform1f(U(P, 'dpr'), dpr);
      gl.drawArrays(gl.POINTS, 0, N + M);
      if (!on) { on = true; w.classList.add('is-on'); }
    };
    const loop = (now) => {
      raf = 0;
      if (paused || !seen || document.hidden || mqReduce.matches) { last = 0; return; }
      raf = requestAnimationFrame(loop);
      if (last && now - last < 30) return;                           // about thirty frames a second is enough for dust
      t += last ? Math.min((now - last) / 1000, 0.1) : 0.033; last = now; draw();
    };
    const wake = () => { if (!raf && !paused && seen && !document.hidden && !mqReduce.matches) raf = requestAnimationFrame(loop); };
    const start = () => { measure(); t = 3; draw(); wake(); if (btn) btn.hidden = false; };
    new IntersectionObserver((es) => { seen = es[es.length - 1].isIntersecting; wake(); }).observe(w);
    document.addEventListener('visibilitychange', wake);
    if (window.ResizeObserver) new ResizeObserver(() => { measure(); if (paused || !seen) draw(); }).observe(w); else addEventListener('resize', measure);
    mqReduce.addEventListener('change', () => { if (mqReduce.matches) { gl.clear(gl.COLOR_BUFFER_BIT); if (btn) btn.hidden = true; } else { if (btn) btn.hidden = false; wake(); } });
    cv.addEventListener('webglcontextlost', (ev) => { ev.preventDefault(); paused = true; w.classList.remove('is-on'); if (btn) btn.hidden = true; });
    if (btn) btn.addEventListener('click', () => { paused = !paused; btn.textContent = paused ? 'Play motion' : 'Pause motion'; btn.setAttribute('aria-pressed', String(paused)); wake(); });
    if (img.complete && img.naturalWidth) start(); else img.addEventListener('load', start, { once: true });
  });
})();
