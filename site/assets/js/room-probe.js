/* OpenEXA: can this machine draw a room? Asked in a worker, off the page's main thread (Security Architecture).
   Making a WebGL context is one long synchronous job, longest where there is no GPU and the browser sets up a software
   renderer: on the main thread it was the page's largest task straight after its first frame (273 to 628 ms at a
   phone's speed in traces), for an answer that is "no" on exactly those machines. Here it holds
   nothing up. The answer: is there a WebGL 2 context, and what the renderer calls itself (room-arch-load.js reads
   the name: a software renderer keeps the page's still). The context is given back at once. */
self.onmessage = () => {
  let can = false, name = '';
  try {
    const gl = new OffscreenCanvas(1, 1).getContext('webgl2');
    can = !!gl;
    const dbg = gl && gl.getExtension('WEBGL_debug_renderer_info');
    name = dbg ? String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : '';
    const lose = gl && gl.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
  } catch (e) { can = false; }
  self.postMessage({ can, name });
};
