"""The reading room (Research): one plate stand under its pendant lamp. Geometry + baked light.

The room's walls and its green door are the Home's own pieces (assets/world: wing, portal, solid; tools/blender/works.py).
This script makes what the reading room adds, ten times over: a brass stand that holds one dark plate, leaning back
14 degrees, under a pendant reading lamp. The plate is where a note's figure is shown.

    <out>/stand.bin       non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/stand.png      the stand's baked light (diffuse direct + indirect x colour), sRGB, normalised to itself
    <work>/pool.png       the light its lamp throws on the floor around it (4 m x 4 m, the stand's shadow in it)
    <work>/room_research.blend, stand.npy, pool.npy

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_research.py -- <out abs> <work abs> [res] [samples]

Then (tools/room_research_stills.py --lm): stand.png -> assets/room-research/stand-lm.webp (+ a 512 px copy), pool.png ->
pool.webp. Materials: 0 brass, 1 deep brass, 4 the plate. World units 1 = 1 m; the stand's front looks to -y here,
+z in three.js. The constants below are repeated in site/assets/js/room-research.js.
"""
import bpy, bmesh, sys, math, os, struct
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 1024
SPP = int(argv[3]) if len(argv) > 3 else 64
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)

PW, PH = 1.04, 1.36        # the plate's face: width, height
PY, TILT = 1.50, 14.0      # its centre above the floor; how far it leans back, degrees
LAMP = (0.0, -0.62, 3.05)  # the lamp's shade (its foot), in front of the plate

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

MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.36, 0.34), 0.8),
        mat('dark', (0.30, 0.32, 0.30), 0.5), mat('plate', (0.22, 0.25, 0.235), 0.5)]   # the plate is baked lighter than it is and taken down on the page
BRASS, BRASS2, STONE, DARK, PLATE = range(5)
GROUND = mat('ground', (0.05, 0.055, 0.05), 0.4)
GREY = mat('floor', (0.5, 0.5, 0.5))

def box(name, x0, x1, y0, y1, z0, z1, m, drop='', M=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0); v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0); v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.normal_update()
    gone = []
    for f in bm.faces:
        n = f.normal
        tag = ('x' if abs(n.x) > 0.5 else 'y' if abs(n.y) > 0.5 else 'z') + ('+' if (n.x + n.y + n.z) > 0 else '-')
        if tag in drop.split(): gone.append(f)
    if gone: bmesh.ops.delete(bm, geom=gone, context='FACES')
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if M is not None: me.transform(M)
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    me.materials.append(MATS[m] if isinstance(m, int) else m)
    return ob

def spot(loc, aim, watts, size_deg, blend=1.0, rgb=(1.0, 0.86, 0.67), soft=0.12):
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(size_deg); d.spot_blend = blend
    d.color = rgb; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o); o.location = loc
    v = mathutils.Vector((aim[0] - loc[0], aim[1] - loc[1], aim[2] - loc[2]))
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

# the head: a brass body, the plate let into its face, a ledge under it; leaning back
HEAD = mathutils.Matrix.Translation((0, 0, PY)) @ mathutils.Matrix.Rotation(math.radians(-TILT), 4, 'X')
hw, hh = PW / 2, PH / 2
parts = [
    box('body', -hw - 0.045, hw + 0.045, 0.0, 0.06, -hh - 0.045, hh + 0.045, BRASS, '', HEAD),
    box('plate', -hw, hw, -0.010, 0.0, -hh, hh, PLATE, 'y+', HEAD),
    box('ledge', -hw - 0.045, hw + 0.045, -0.12, 0.0, -hh - 0.085, -hh - 0.045, BRASS2, '', HEAD),
    box('rail', -hw - 0.045, hw + 0.045, -0.03, 0.0, hh + 0.045, hh + 0.07, BRASS2, '', HEAD),
]
# the stand: a foot, a column behind the plate, an arm to the plate's lower edge
parts += [
    box('foot', -0.36, 0.36, -0.30, 0.36, 0.0, 0.03, BRASS2, 'z-'),
    box('column', -0.045, 0.045, 0.10, 0.19, 0.03, PY + 0.25, BRASS2, 'z-'),
    box('arm', -0.03, 0.03, -0.10, 0.12, PY - hh + 0.02, PY - hh + 0.07, BRASS2, ''),
    box('arm2', -0.03, 0.03, 0.10, 0.12, PY + 0.20, PY + 0.25, BRASS2, ''),
]
# the lamp: a brass shade on its line (the line itself is drawn on the page)
bm = bmesh.new()
bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.26, radius2=0.05, depth=0.20)
bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.05, radius2=0.035, depth=0.10, matrix=mathutils.Matrix.Translation((0, 0, 0.15)))
me = bpy.data.meshes.new('shade'); bm.to_mesh(me); bm.free()
me.transform(mathutils.Matrix.Translation((LAMP[0], LAMP[1], LAMP[2] + 0.10)))
shade = bpy.data.objects.new('shade', me); scene.collection.objects.link(shade); me.materials.append(MATS[BRASS2])
parts.append(shade)

for o in bpy.data.objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
stand = bpy.context.view_layer.objects.active; stand.name = 'stand'

spot((LAMP[0], LAMP[1], LAMP[2] + 0.04), (0, -0.10, 1.2), 120, 104, 0.9, soft=0.09)
spot((0, -4.5, 2.2), (0, 0, 1.5), 22, 40, 1.0, rgb=(0.86, 1.0, 0.92), soft=0.5)     # the room's own air on the face, so the plate is never a hole

box('ground', -14, 14, -14, 14, -0.02, 0.0, GROUND, 'x- x+ y- y+ z-')

# the floor around the stand: 4 m x 4 m, its own picture
bm = bmesh.new()
vs = [bm.verts.new(p) for p in ((-2, -2.4, 0.002), (2, -2.4, 0.002), (2, 1.6, 0.002), (-2, 1.6, 0.002))]
bm.faces.new(vs); me = bpy.data.meshes.new('pool'); bm.to_mesh(me); bm.free()
pool = bpy.data.objects.new('pool', me); scene.collection.objects.link(pool); me.materials.append(GREY)
uvl = pool.data.uv_layers.new(name='lm')
for poly in pool.data.polygons:
    for li in poly.loop_indices:
        co = pool.data.vertices[pool.data.loops[li].vertex_index].co
        uvl.data[li].uv = ((co.x + 2) / 4, (co.y + 2.4) / 4)

for o in bpy.data.objects: o.select_set(False)
stand.select_set(True); bpy.context.view_layer.objects.active = stand
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012)
bpy.ops.object.mode_set(mode='OBJECT')

# geometry first (it does not depend on the bake)
me = stand.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
ids = [MATS.index(m) if m in MATS else 0 for m in me.materials]
buf = []
for tri in me.loop_triangles:
    mid = ids[tri.material_index]
    for li in tri.loops:
        c = me.vertices[me.loops[li].vertex_index].co; u = uv[li].uv
        buf += [c.x, c.z, -c.y, u.x, u.y, float(mid)]
with open(os.path.join(OUT, 'stand.bin'), 'wb') as f:
    f.write(struct.pack('<f', len(buf) // 6)); f.write(struct.pack('<%df' % len(buf), *buf))
print('WROTE stand.bin', len(buf) // 6, 'vertices', flush=True)

def bake(ob, name, res, passes, pct):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, margin=8, use_clear=True)
    px = np.empty(res * res * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(res, res, 4)[:, :, :3]
    np.save(os.path.join(WORK, name + '.npy'), px.astype(np.float16))
    lum = px.max(axis=2); ref = float(np.percentile(lum[lum > 1e-5], pct)) if (lum > 1e-5).any() else 1.0
    v = np.clip(px / ref, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    out = np.ones((res, res, 4), dtype=np.float32); out[:, :, :3] = v
    im = bpy.data.images.new(name + '8', res, res, alpha=False)
    im.pixels.foreach_set(out.ravel()); im.filepath_raw = os.path.join(WORK, name + '.png'); im.file_format = 'PNG'; im.save()
    print('WROTE', name, 'ref', ref, flush=True)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room_research.blend'))
bake(stand, 'stand', RES, {'DIRECT', 'INDIRECT', 'COLOR'}, 99.2)
bake(pool, 'pool', 256, {'DIRECT', 'INDIRECT'}, 99.5)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room_research.blend'))
print('DONE', flush=True)
