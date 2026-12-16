"""The Execution Council hall for the Home's real-time world: geometry and baked light.

Builds the hall (a long brass wall with fins, a frieze, one gate), lights it the way the film lights it (a row of warm
wall-washers under the frieze, three lamps on the inscription, green in the gate), bakes the light into two textures
with Cycles and writes what the page loads:

    <out>/hall.bin        positions + lightmap uvs, non-indexed triangles, y-up (Float32: count, then x y z u v each)
    <out>/hall-lm.png     the hall's baked light (diffuse direct + indirect x colour), sRGB, normalised
    <out>/hall-floor.png  the light the hall throws on the floor around it (same)
    <work>/hall.blend, hall-lm.npy, hall-floor.npy   the scene and the float bakes, kept outside site/

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/hall.py -- <out abs> <work abs> [res] [samples]

Then: ffmpeg -i hall-lm.png -quality 84 hall-lm.webp (and the floor). World units: 1 = 1 m, floor at 0, the wall's
front face on z = 0 (three.js), the agents on +z. The constants below are repeated in site/assets/js/world.js.
"""
import bpy, bmesh, sys, math, os, struct
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 2048
SPP = int(argv[3]) if len(argv) > 3 else 96
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)

HALF, H, T = 24.0, 6.2, 1.4          # half length, height, thickness
GW, GH = 1.15, 3.7                   # gate: half width, height
FZ0 = 4.9                            # the frieze starts here
FIN0, FSTEP, NFIN = 1.35, 2.6, 9     # first fin's x, spacing, fins each side

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SPP
try: scene.cycles.use_denoising = True
except Exception: pass
scene.cycles.max_bounces = 4
world = bpy.data.worlds.new('w'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

def mat(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    return m

def emit(name, rgb, k):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (*rgb, 1); e.inputs[1].default_value = k
    nt.links.new(e.outputs[0], o.inputs[0]); return m

BRASS = mat('brass', (0.80, 0.55, 0.20))
BRASS2 = mat('brass-deep', (0.62, 0.41, 0.14))
INK = mat('ink', (0.02, 0.03, 0.026))
GREY = mat('floor', (0.5, 0.5, 0.5))
GREEN = emit('green', (0.31, 0.80, 0.58), 9.0)

def box(name, x0, x1, y0, y1, z0, z1, m, keep_bottom=False):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0); v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0); v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.normal_update()
    if not keep_bottom: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.5], context='FACES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob); me.materials.append(m); return ob

parts = []
for s in (-1, 1):
    a, b = (GW, HALF) if s > 0 else (-HALF, -GW)
    parts.append(box('wall', a, b, 0, T, 0, H, BRASS))
    pa, pb = (GW, HALF + 0.4) if s > 0 else (-HALF - 0.4, -GW)
    parts.append(box('plinth', pa, pb, -0.9, T + 0.1, 0, 0.1, BRASS2))
    for k in range(NFIN):
        x = s * (FIN0 + k * FSTEP)
        parts.append(box('fin', x - 0.18, x + 0.18, -0.42, 0, 0.1, FZ0, BRASS2 if k else BRASS))
parts.append(box('lintel', -GW, GW, 0, T, GH, H, BRASS, keep_bottom=True))
parts.append(box('frieze', -HALF, HALF, -0.5, 0, FZ0, H, BRASS, keep_bottom=True))
parts.append(box('coping', -HALF - 0.12, HALF + 0.12, -0.62, T + 0.12, H, H + 0.22, INK, keep_bottom=True))

# light: wall-washers under the frieze (strongest at the gate, fading to the ends), lamps on the inscription, green in the gate
def spot(loc, aim, watts, size_deg, blend=1.0, rgb=(1.0, 0.86, 0.67), soft=0.12):
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(size_deg); d.spot_blend = blend
    d.color = rgb; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o); o.location = loc
    v = mathutils.Vector((aim[0] - loc[0], aim[1] - loc[1], aim[2] - loc[2]))
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

fall = lambda x: 0.10 + 0.90 * math.exp(-(x / 8.5) ** 2)
for s in (-1, 1):
    for k in range(NFIN - 1):
        x = s * (FIN0 + FSTEP * 0.5 + k * FSTEP)
        spot((x, -0.30, FZ0 - 0.06), (x, 0.12, 0), 170 * fall(x), 96, 0.9)
spot((0, -0.30, FZ0 - 0.06), (0, 0.5, 0), 260, 80, 0.9)                       # over the gate
for x in (-7.5, 0, 7.5):
    spot((x, -11.5, 9.0), (x * 0.55, 0, 5.2), 2600 if x == 0 else 1500, 30, 1.0, soft=0.4)   # the inscription
box('glow', -GW + 0.05, GW - 0.05, 0.08, T - 0.08, 0.015, 0.03, GREEN, keep_bottom=True)       # the threshold
for s in (-1, 1):
    box('glowj', min(s * (GW - 0.03), s * (GW - 0.012)), max(s * (GW - 0.03), s * (GW - 0.012)), 0.1, T - 0.1, 0.1, GH - 0.1, GREEN, keep_bottom=True)

floor = box('floor', -32, 32, -30, 10, -0.01, 0.0, GREY, keep_bottom=True)
bm = bmesh.new(); bm.from_mesh(floor.data); bm.normal_update()
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.5], context='FACES'); bm.to_mesh(floor.data); bm.free()
uvl = floor.data.uv_layers.new(name='lm')
for poly in floor.data.polygons:
    for li in poly.loop_indices:
        co = floor.data.vertices[floor.data.loops[li].vertex_index].co
        uvl.data[li].uv = ((co.x + 32) / 64, (co.y + 30) / 40)

for o in bpy.data.objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
hall = bpy.context.view_layer.objects.active; hall.name = 'hall'
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
bpy.ops.object.mode_set(mode='OBJECT')

def bake(ob, name, res, passes):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, margin=6, use_clear=True)
    px = np.empty(res * res * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(res, res, 4)[:, :, :3]
    np.save(os.path.join(WORK, name + '.npy'), px.astype(np.float16))
    return px

def write(px, name, pct, gain=1.0):
    res = px.shape[0]
    lum = px.max(axis=2); ref = float(np.percentile(lum[lum > 1e-5], pct)) if (lum > 1e-5).any() else 1.0
    v = np.clip(px / ref * gain, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    out = np.ones((res, res, 4), dtype=np.float32); out[:, :, :3] = v
    im = bpy.data.images.new(name + '8', res, res, alpha=False)
    im.pixels.foreach_set(out.ravel()); im.filepath_raw = os.path.join(OUT, name + '.png'); im.file_format = 'PNG'; im.save()
    print('WROTE', name, 'ref', ref, flush=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'hall.blend'))

# geometry first (it does not depend on the bake)
me = hall.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
buf = []
for tri in me.loop_triangles:
    for li in tri.loops:
        c = me.vertices[me.loops[li].vertex_index].co; u = uv[li].uv
        buf += [c.x, c.z, -c.y, u.x, u.y]
with open(os.path.join(OUT, 'hall.bin'), 'wb') as f:
    f.write(struct.pack('<f', len(buf) // 5)); f.write(struct.pack('<%df' % len(buf), *buf))
print('WROTE hall.bin', len(buf) // 5, 'vertices', flush=True)

write(bake(hall, 'hall-lm', RES, {'DIRECT', 'INDIRECT', 'COLOR'}), 'hall-lm', 99.0)
write(bake(floor, 'hall-floor', RES // 2, {'DIRECT', 'INDIRECT'}), 'hall-floor', 99.5)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'hall.blend'))
print('DONE', flush=True)
