"""The Company page's building: one room of it, modelled and its light baked.

The building is a front of small rooms, one agent at work in each. Every room is the same model drawn many times
(site/assets/js/room-company.js places them, sets each one's light and stands the agent in it), so one room is baked,
with its eight neighbours standing round it:

    cell     one room: brass back wall in three panels, brass sides, a stone floor with a low brass step, a dark ceiling
             with a lamp behind a lip, and the piece of the front it owns (the fin on its left, the slab under it)

    <out>/cell.bin        non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/cell.npy       the baked light (diffuse direct + indirect x colour), float

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_company.py -- <out abs> <work abs> [samples]

Then tools/blender/room_company_tone.py develops the .npy into <out>/cell-lm.webp. Materials: 0 brass, 1 deep brass,
2 stone, 3 dark metal, 4 ink. A room is 1.30 wide and 1.36 high from floor to floor; its front looks to -y here, +z in
three.js. The origin is the middle of its floor, in the plane of the front.
"""
import bpy, bmesh, sys, math, os, struct, time
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
SPP = int(argv[2]) if len(argv) > 2 else 256
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
T0 = time.time()

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SPP
scene.cycles.max_bounces = 6
world = bpy.data.worlds.new('w'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

def mat(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    return m

# stone and dark metal are baked lighter than they are and taken down on the page
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.33, 0.30), 0.8),
        mat('dark', (0.30, 0.30, 0.27), 0.5), mat('ink', (0.05, 0.055, 0.05))]
BRASS, BRASS2, STONE, DARK, INK = range(5)

PX, PY, D = 1.30, 1.36, 1.02          # a room from middle to middle, floor to floor, and its depth
W2, CEIL = 0.60, 1.25                 # half the room's inner width, its ceiling

def box(x0, x1, y0, y1, z0, z1, m, keep):
    """a box with only the faces somebody sees"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 + (v.co.x + 0.5) * (x1 - x0); v.co.y = y0 + (v.co.y + 0.5) * (y1 - y0); v.co.z = z0 + (v.co.z + 0.5) * (z1 - z0)
    bm.normal_update(); gone = []
    for f in bm.faces:
        n = f.normal
        tag = ('x' if abs(n.x) > 0.5 else 'y' if abs(n.y) > 0.5 else 'z') + ('+' if (n.x + n.y + n.z) > 0 else '-')
        if tag not in keep.split(): gone.append(f)
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('b', me); scene.collection.objects.link(ob); me.materials.append(MATS[m]); return ob

def cell(cx, cz):
    b = lambda x0, x1, y0, y1, z0, z1, m, keep: box(cx + x0, cx + x1, y0, y1, cz + z0, cz + z1, m, keep)
    p = [b(-W2, W2, D, D + 0.05, 0, CEIL, BRASS, 'y-'),                                       # the back wall
         b(-W2 - 0.05, -W2, 0, D, 0, CEIL, BRASS2, 'x+'), b(W2, W2 + 0.05, 0, D, 0, CEIL, BRASS2, 'x-'),
         b(-W2, W2, 0, D, -0.02, 0, STONE, 'z+'), b(-W2, W2, 0.1, D, CEIL, CEIL + 0.02, INK, 'z-'),
         b(-W2, W2, 0.02, 0.07, CEIL - 0.09, CEIL, BRASS, 'y- y+ z-'),                          # the lip the lamp stands behind
         b(-0.44, 0.44, 0.30, 0.74, 0, 0.07, BRASS, 'x- x+ y- z+'),                             # the step the agent stands on
         b(-PX / 2 - 0.05, -PX / 2 + 0.05, -0.20, 0.0, -0.11, PY - 0.11, BRASS, 'x- x+ y-'),    # the fin
         b(-PX / 2, PX / 2, -0.09, 0.0, CEIL, PY, DARK, 'y- z- z+'),                             # the edge of the slab above
         b(-PX / 2 + 0.05, -W2, -0.001, 0.0, 0, CEIL, BRASS2, 'y-'), b(W2, PX / 2 - 0.05, -0.001, 0.0, 0, CEIL, BRASS2, 'y-')]
    for x in (-0.2, 0.2): p.append(b(x - 0.006, x + 0.006, D - 0.003, D, 0.07, CEIL - 0.02, INK, 'y-'))   # the joints of its panels
    p.append(b(-W2, W2, D - 0.02, D, 0, 0.07, BRASS2, 'y- z+'))
    return p

def lamp(cx, cz):
    d = bpy.data.lights.new('l', 'AREA'); d.shape = 'RECTANGLE'; d.size = 1.0; d.size_y = 0.05; d.energy = 9.0; d.color = (1.0, 0.82, 0.60)
    try: d.spread = math.radians(150)
    except Exception: pass
    o = bpy.data.objects.new('l', d); scene.collection.objects.link(o); o.location = (cx, 0.13, cz + CEIL - 0.03)
    v = mathutils.Vector((0, D - 0.13, -0.95)); o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()

def join(parts, name):
    for o in bpy.data.objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]; bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name; return ob

mid = None
for i in (-1, 0, 1):
    for j in (-1, 0, 1):
        ob = join(cell(i * PX, j * PY), 'cell' if i == j == 0 else 'nb')
        if i == j == 0: mid = ob
        lamp(i * PX, j * PY)
# a wash up the front from the forecourt's own lamps
for x in (-0.65, 0.65):
    d = bpy.data.lights.new('u', 'SPOT'); d.energy = 60; d.spot_size = math.radians(40); d.spot_blend = 1.0; d.color = (1.0, 0.80, 0.55); d.shadow_soft_size = 0.3
    o = bpy.data.objects.new('u', d); scene.collection.objects.link(o); o.location = (x, -1.6, -5.5)
    o.rotation_euler = (mathutils.Vector((x, 0, 0.7)) - o.location).to_track_quat('-Z', 'Y').to_euler()

for o in bpy.data.objects: o.select_set(False)
mid.select_set(True); bpy.context.view_layer.objects.active = mid
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012)
bpy.ops.object.mode_set(mode='OBJECT')

me = mid.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
ids = [MATS.index(m) if m in MATS else 0 for m in me.materials]
buf = []
for tri in me.loop_triangles:
    for li in tri.loops:
        c = me.vertices[me.loops[li].vertex_index].co; q = uv[li].uv
        buf += [c.x, c.z, -c.y, q.x, q.y, float(ids[tri.material_index])]
with open(os.path.join(OUT, 'cell.bin'), 'wb') as f:
    f.write(struct.pack('<f', len(buf) // 6)); f.write(struct.pack('<%df' % len(buf), *buf))
print('WROTE cell.bin', len(buf) // 6, 'vertices', flush=True)

RES = 1024
img = bpy.data.images.new('cell', RES, RES, alpha=False, float_buffer=True)
for m in me.materials:
    n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'}, margin=8, use_clear=True)
px = np.empty(RES * RES * 4, dtype=np.float32); img.pixels.foreach_get(px)
np.save(os.path.join(WORK, 'cell.npy'), px.reshape(RES, RES, 4)[:, :, :3].astype(np.float16))
print('DONE', round(time.time() - T0), 's', flush=True)
