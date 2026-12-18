"""The Council chamber for the Trust page's real-time room: geometry and baked light.

The room behind the green-lit door of the Home's hall. A great upright brass ring (the Council of the page's own
plate: a ring of radial fins) stands on a plinth; in front of it a long brass bench carries the record (the nine slabs
are drawn by the page, they change with the ledger instrument); behind it the hall's own wall (fins, frieze, washers)
with the green-lit opening the approved proposals leave by; two side walls of fins. Lit the way the film lights the
hall: warm washers under the frieze, lamps over the bench, green inside the ring and in the opening. Cycles bakes the
light into one texture for the room and one for the floor around it.

    <out>/chamber.bin        indexed triangles, y-up. Uint32 nVerts, nIdx; then Int16 x y z (mm), u v (0-32767), mat
                             for each vertex; then Uint16 indices. mat: 1 brass, 2 deep brass, 3 dark metal
    <work>/chamber-lm.npy    the room's baked light, float (developed by tools/blender/room_trust_tone.py)
    <work>/chamber-floor.npy the light the room throws on the floor
    <work>/chamber.blend     the scene, kept outside site/

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_trust.py -- <out abs> <work abs> [res] [samples] [geo]

World units: 1 = 1 m, floor at 0. Coordinates below are three.js's (x right, y up, z toward the camera); the helpers
turn them into Blender's. The constants are repeated in site/assets/js/room-trust.js.
"""
import bpy, bmesh, sys, math, os, struct, time
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 2048
SPP = int(argv[3]) if len(argv) > 3 else 40
GEO_ONLY = len(argv) > 4 and argv[4] == 'geo'
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
T0 = time.time()

# the room (three.js coordinates)
RING_Y, RING_R0, RING_R1, RING_D = 3.25, 2.35, 3.15, 0.36   # the ring: centre height, fins from r0 to r1, half depth
NFIN = 64
WALL_Z, WALL_H, WALL_HALF = -7.0, 7.4, 16.5                 # the back wall's face, its height, its half length
GW, GH = 1.15, 3.7                                          # the opening: half width, height (the Home's gate)
FZ0 = 5.5                                                   # the frieze starts here
SIDE_X, SIDE_Z1 = 13.0, 15.0                                # the side walls' faces; they run from the back wall to here
BENCH = (-6.5, 6.5, 0.0, 0.18, 1.85, 2.95)                  # x0 x1 y0 y1 z0 z1: the record stands on it
FLOOR = (-18.0, 18.0, -8.0, 16.0)                           # x0 x1 z0 z1 of the floor's bake

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SPP
try: scene.cycles.use_denoising = True
except Exception: pass
scene.cycles.max_bounces = 3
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

BRASS = mat('brass', (0.80, 0.55, 0.20))        # slot 0 -> mat 1
BRASS2 = mat('brass-deep', (0.62, 0.41, 0.14))  # slot 1 -> mat 2
INK = mat('ink', (0.05, 0.06, 0.055))           # slot 2 -> mat 3
GREY = mat('floor', (0.5, 0.5, 0.5))
GREEN = emit('green', (0.31, 0.80, 0.58), 9.0)        # the opening's edges, as the hall's gate
GREEN_RING = emit('green-ring', (0.31, 0.80, 0.58), 0.55)  # the ring's inner light: a large surface, so a low one, or the whole room turns green
MATS = [BRASS, BRASS2, INK]

def obj(name, bm, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    if m in MATS:
        for k in MATS: me.materials.append(k)
        for p in me.polygons: p.material_index = MATS.index(m)
    else: me.materials.append(m)
    return ob

def box(name, x0, x1, y0, y1, z0, z1, m, keep_bottom=False, rot=None):
    """A box given in three.js coordinates (y up). rot = (angle, cx, cy) turns it in the ring's plane about (cx, cy)."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x = x0 + (v.co.x + 0.5) * (x1 - x0); y = y0 + (v.co.z + 0.5) * (y1 - y0); z = z0 + (0.5 - v.co.y) * (z1 - z0)
        if rot:
            a, cx, cy = rot; dx, dy = x - cx, y - cy
            x = cx + dx * math.cos(a) - dy * math.sin(a); y = cy + dx * math.sin(a) + dy * math.cos(a)
        v.co.x, v.co.y, v.co.z = x, -z, y
    bm.normal_update()
    if not keep_bottom and not rot: bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.5], context='FACES')
    return obj(name, bm, m)

def hoop(name, r0, r1, zh, m, seg=72):
    """A band around the ring's axis: inner face at r0, outer at r1, from z = -zh to zh (three.js coordinates)."""
    bm = bmesh.new(); rings = []
    for k in range(seg):
        a = 2 * math.pi * k / seg; c, s = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * c, -z, RING_Y + r * s)) for r, z in ((r0, zh), (r1, zh), (r1, -zh), (r0, -zh))])
    for k in range(seg):
        a, b = rings[k], rings[(k + 1) % seg]
        for i in range(4): bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update()
    return obj(name, bm, m)

parts = []
# the ring: radial fins between two hoops, on a stepped plinth
for k in range(NFIN):
    a = 2 * math.pi * (k + 0.5) / NFIN
    parts.append(box('rfin', RING_R0, RING_R1, RING_Y - 0.032, RING_Y + 0.032, -RING_D, RING_D, BRASS if k % 4 == 0 else BRASS2, rot=(a, 0.0, RING_Y)))
parts.append(hoop('hoop-in', RING_R0 - 0.07, RING_R0 + 0.02, RING_D + 0.06, BRASS))
parts.append(hoop('hoop-out', RING_R1 - 0.02, RING_R1 + 0.06, 0.14, BRASS))
parts.append(box('plinth', -2.3, 2.3, 0.0, 0.12, -1.0, 1.0, BRASS2))
parts.append(box('plinth2', -1.55, 1.55, 0.12, 0.3, -0.62, 0.62, BRASS))
# the bench the record stands on
parts.append(box('bench', BENCH[0], BENCH[1], BENCH[2], BENCH[3], BENCH[4], BENCH[5], BRASS))
parts.append(box('bench-foot', BENCH[0] - 0.12, BENCH[1] + 0.12, 0.0, 0.05, BENCH[4] - 0.12, BENCH[5] + 0.12, BRASS2))
# the back wall, as the hall's: fins, frieze, coping, one opening
for s in (-1, 1):
    a, b = (GW, WALL_HALF) if s > 0 else (-WALL_HALF, -GW)
    parts.append(box('wall', a, b, 0, WALL_H, WALL_Z - 1.4, WALL_Z, BRASS))
    for k in range(6):
        x = s * (1.35 + k * 2.6)
        parts.append(box('fin', x - 0.18, x + 0.18, 0.1, FZ0, WALL_Z, WALL_Z + 0.42, BRASS2 if k else BRASS))
parts.append(box('lintel', -GW, GW, GH, WALL_H, WALL_Z - 1.4, WALL_Z, BRASS, keep_bottom=True))
parts.append(box('frieze', -WALL_HALF, WALL_HALF, FZ0, WALL_H, WALL_Z, WALL_Z + 0.5, BRASS, keep_bottom=True))
parts.append(box('coping', -WALL_HALF, WALL_HALF, WALL_H, WALL_H + 0.22, WALL_Z - 1.5, WALL_Z + 0.62, INK, keep_bottom=True))
# the side walls
for s in (-1, 1):
    x0, x1 = (SIDE_X, SIDE_X + 1.0) if s > 0 else (-SIDE_X - 1.0, -SIDE_X)
    parts.append(box('side', x0, x1, 0, WALL_H, WALL_Z, SIDE_Z1, BRASS))
    for k in range(8):
        z = WALL_Z + 1.5 + k * 2.6
        fx0, fx1 = (SIDE_X - 0.42, SIDE_X) if s > 0 else (-SIDE_X, -SIDE_X + 0.42)
        parts.append(box('sfin', fx0, fx1, 0.1, FZ0, z - 0.18, z + 0.18, BRASS2))
    cx0, cx1 = (SIDE_X - 0.5, SIDE_X + 1.1) if s > 0 else (-SIDE_X - 1.1, -SIDE_X + 0.5)
    parts.append(box('sfrieze', cx0, cx1, FZ0, WALL_H, WALL_Z + 0.5, SIDE_Z1, BRASS, keep_bottom=True))

def spot(loc, aim, watts, size_deg, blend=1.0, rgb=(1.0, 0.86, 0.67), soft=0.12):
    """A spot given in three.js coordinates."""
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(size_deg); d.spot_blend = blend
    d.color = rgb; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o)
    L = mathutils.Vector((loc[0], -loc[2], loc[1])); A = mathutils.Vector((aim[0], -aim[2], aim[1]))
    o.location = L; o.rotation_euler = (A - L).to_track_quat('-Z', 'Y').to_euler(); return o

fall = lambda x: 0.14 + 0.86 * math.exp(-(x / 7.5) ** 2)
for s in (-1, 1):                                                         # washers under the back wall's frieze: pools up the wall, as in the hall
    for k in range(6):
        x = s * (1.35 + 1.3 + k * 2.6)
        spot((x, FZ0 - 0.06, WALL_Z + 0.3), (x, 0, WALL_Z - 0.12), 120 * fall(x), 96, 0.9)
    for k in range(8):                                                    # and under the side walls'
        z = WALL_Z + 1.5 + 1.3 + k * 2.6
        spot((s * (SIDE_X - 0.3), FZ0 - 0.06, z), (s * (SIDE_X + 0.12), 0, z), 40, 96, 0.9)
spot((0, FZ0 - 0.06, WALL_Z + 0.3), (0, 0, WALL_Z - 0.5), 150, 80, 0.9)   # over the opening
for x in (-6, 0, 6):
    spot((x, 9.0, WALL_Z + 9.5), (x * 0.6, 6.4, WALL_Z), 520 if x == 0 else 300, 26, 1.0, soft=0.4)   # the inscription
# the ring: two keys from above in front (steep, so what misses the ring falls on the floor, not on the wall), a rim from behind
for x in (-3.6, 3.6):
    spot((x, 9.8, 4.4), (0, RING_Y + 0.2, 0), 2700, 40, 1.0, soft=0.45)
spot((0, 9.0, -4.2), (0, RING_Y + 0.5, 0), 900, 56, 1.0, soft=0.5)
for k in range(9):                                                        # a lamp over each place on the bench
    x = (k - 4) * 1.3
    spot((x, 3.4, 2.75), (x, 0, 2.3), 55, 78, 1.0, soft=0.08)
# green: inside the ring, in the opening
hoop('glow-ring', RING_R0 - 0.105, RING_R0 - 0.085, RING_D - 0.02, GREEN_RING, seg=72)
box('glow-th', -GW + 0.05, GW - 0.05, 0.015, 0.03, WALL_Z - 1.32, WALL_Z - 0.08, GREEN, keep_bottom=True)
for s in (-1, 1):
    box('glow-j', min(s * (GW - 0.03), s * (GW - 0.012)), max(s * (GW - 0.03), s * (GW - 0.012)), 0.1, GH - 0.1, WALL_Z - 1.3, WALL_Z - 0.1, GREEN, keep_bottom=True)

# the floor the room's light falls on
bm = bmesh.new()
fx0, fx1, fz0, fz1 = FLOOR
vs = [bm.verts.new((x, -z, 0.0)) for x, z in ((fx0, fz1), (fx1, fz1), (fx1, fz0), (fx0, fz0))]
bm.faces.new(vs); bm.normal_update()
floor = obj('floor', bm, GREY)
uvl = floor.data.uv_layers.new(name='lm')
for poly in floor.data.polygons:
    for li in poly.loop_indices:
        co = floor.data.vertices[floor.data.loops[li].vertex_index].co
        uvl.data[li].uv = ((co.x - fx0) / (fx1 - fx0), (-co.y - fz0) / (fz1 - fz0))      # u along x, v along three's z

for o in bpy.data.objects: o.select_set(False)
for o in parts: o.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
room = bpy.context.view_layer.objects.active; room.name = 'chamber'
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0025)
bpy.ops.object.mode_set(mode='OBJECT')
print('UNWRAPPED', round(time.time() - T0, 1), 's', flush=True)

# geometry first (it does not depend on the bake): indexed, quantised
me = room.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
index, verts, idx = {}, [], []
for tri in me.loop_triangles:
    mi = me.polygons[tri.polygon_index].material_index + 1
    for li in tri.loops:
        vi = me.loops[li].vertex_index; u = uv[li].uv
        key = (vi, round(u.x * 32767), round(u.y * 32767), mi)
        k = index.get(key)
        if k is None:
            c = me.vertices[vi].co
            k = index[key] = len(verts); verts.append((round(c.x * 1000), round(c.z * 1000), round(-c.y * 1000), key[1], key[2], mi))
        idx.append(k)
assert len(verts) < 65536, len(verts)
with open(os.path.join(OUT, 'chamber.bin'), 'wb') as f:
    f.write(struct.pack('<II', len(verts), len(idx)))
    for v in verts: f.write(struct.pack('<6h', *v))
    f.write(struct.pack('<%dH' % len(idx), *idx))
print('WROTE chamber.bin', len(verts), 'vertices', len(idx) // 3, 'triangles', os.path.getsize(os.path.join(OUT, 'chamber.bin')), 'bytes', flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'chamber.blend'))
if GEO_ONLY: print('DONE (geometry only)', flush=True); sys.exit(0)

def bake(ob, name, res, passes, spp):
    scene.cycles.samples = spp
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, margin=6, use_clear=True)
    px = np.empty(res * res * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(res, res, 4)[:, :, :3]
    np.save(os.path.join(WORK, name + '.npy'), px.astype(np.float16))
    print('BAKED', name, res, spp, 'spp', round(time.time() - T0, 1), 's', flush=True)
    return px

bake(floor, 'chamber-floor', 512, {'DIRECT', 'INDIRECT'}, max(SPP, 48))
bake(room, 'chamber-lm', RES, {'DIRECT', 'INDIRECT', 'COLOR'}, SPP)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'chamber.blend'))
print('DONE', round(time.time() - T0, 1), 's', flush=True)
