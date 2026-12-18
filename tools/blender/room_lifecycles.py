"""The works (Lifecycles): the pieces that stand on the live track of the machine hall. Geometry + baked light.

Four pieces of the same building as tools/blender/works.py (same materials, same lamps), each under its own lamp:

    gantry   a station of the track: two brass posts on stone feet, a deep-brass lintel, the lamp under it
    hoop     the Approve station: a brass ring the action passes through, in a stone cradle
    sled     the carriage that carries one action along the rail
    stele    the marker at the head of a track (its class and its status are printed on it by the page)

    <out>/<piece>.bin     non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/<piece>.png    the piece's baked light (diffuse direct + indirect x colour), sRGB, normalised to itself
    <work>/refs.json      each piece's reference white (the page multiplies it back, so the four share one exposure)

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_lifecycles.py -- <out abs> <work abs> [res] [samples]

Then tools/blender/room_lifecycles_atlas.py tiles the four PNGs into assets/room-lifecycles/lm.webp (2 x 2).
Materials: 0 brass, 1 deep brass, 2 stone, 3 dark metal, 4 ink. 1 = 1 m; a piece's front looks to -y here, +z in three.js;
the rail runs along y here.
"""
import bpy, bmesh, sys, math, os, struct, json
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 512
SPP = int(argv[3]) if len(argv) > 3 else 48
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)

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

# as works.py: the bake carries colour x light; stone and dark metal are baked lighter than they are
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.36, 0.34), 0.8),
        mat('dark', (0.30, 0.32, 0.30), 0.5), mat('ink', (0.05, 0.06, 0.055))]
BRASS, BRASS2, STONE, DARK, INK = range(5)
GROUND = mat('ground', (0.05, 0.055, 0.05), 0.4)
REFS = {}

def mesh_ob(name, bm, m):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    me.materials.append(MATS[m] if isinstance(m, int) else m)
    return ob

def box(name, x0, x1, y0, y1, z0, z1, m, drop='z-'):
    """A box; `drop` lists the faces nobody sees (x- x+ y- y+ z- z+)."""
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
    return mesh_ob(name, bm, m)

def ring(name, cx, cz, r0, r1, y0, y1, seg, m):
    """A ring of rectangular section standing across the rail (in the x-z plane)."""
    bm = bmesh.new(); vs = []
    for k in range(seg):
        a = 2 * math.pi * k / seg; c, s = math.cos(a), math.sin(a)
        vs.append([bm.verts.new((cx + r * c, y, cz + r * s)) for (r, y) in ((r0, y0), (r1, y0), (r1, y1), (r0, y1))])
    for k in range(seg):
        a, b = vs[k], vs[(k + 1) % seg]
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return mesh_ob(name, bm, m)

def spot(loc, aim, watts, size_deg, blend=1.0, rgb=(1.0, 0.86, 0.67), soft=0.12):
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(size_deg); d.spot_blend = blend
    d.color = rgb; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o); o.location = loc
    v = mathutils.Vector((aim[0] - loc[0], aim[1] - loc[1], aim[2] - loc[2]))
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

def join(parts, name):
    for o in bpy.data.objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name
    return ob

def unwrap(ob):
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.012)
    bpy.ops.object.mode_set(mode='OBJECT')

def bake(ob, name, res):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'}, margin=8, use_clear=True)
    px = np.empty(res * res * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(res, res, 4)[:, :, :3]
    lum = px.max(axis=2); ref = float(np.percentile(lum[lum > 1e-5], 99.2)) if (lum > 1e-5).any() else 1.0
    v = np.clip(px / ref, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    out = np.ones((res, res, 4), dtype=np.float32); out[:, :, :3] = v
    im = bpy.data.images.new(name + '8', res, res, alpha=False)
    im.pixels.foreach_set(out.ravel()); im.filepath_raw = os.path.join(WORK, name + '.png'); im.file_format = 'PNG'; im.save()
    REFS[name] = ref
    print('WROTE', name, 'ref', ref, flush=True)

def export(ob, name, dx):
    me = ob.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
    ids = [MATS.index(m) if m in MATS else 0 for m in me.materials]
    buf = []
    for tri in me.loop_triangles:
        mid = ids[tri.material_index]
        for li in tri.loops:
            c = me.vertices[me.loops[li].vertex_index].co; u = uv[li].uv
            buf += [c.x - dx, c.z, -c.y, u.x, u.y, float(mid)]
    with open(os.path.join(OUT, name + '.bin'), 'wb') as f:
        f.write(struct.pack('<f', len(buf) // 6)); f.write(struct.pack('<%df' % len(buf), *buf))
    print('WROTE', name + '.bin', len(buf) // 6, 'vertices', flush=True)

def piece(name, cx, parts, lights):
    ob = join(parts, name); lights()
    box('ground', cx - 14, cx + 14, -14, 14, -0.02, 0.0, GROUND, 'x- x+ y- y+ z-')
    unwrap(ob); export(ob, name, cx); bake(ob, name, RES)

# ------------------------------------------------------------------ a station of the track
def gantry(cx):
    p = []
    for s in (-1, 1):
        a, b = sorted((cx + s * 0.97, cx + s * 1.33))
        p.append(box('foot', a, b, -0.22, 0.22, 0, 0.14, STONE))
        a, b = sorted((cx + s * 1.08, cx + s * 1.22))
        p.append(box('post', a, b, -0.09, 0.09, 0.14, 2.86, BRASS, 'z- z+'))
        a, b = sorted((cx + s * 0.90, cx + s * 1.08))
        p.append(box('knee', a, b, -0.07, 0.07, 2.62, 2.86, BRASS2, 'z+'))
        a, b = sorted((cx + s * 1.06, cx + s * 1.24))
        p.append(box('collar', a, b, -0.11, 0.11, 0.14, 0.2, BRASS2, 'z-'))
    p.append(box('lintel', cx - 1.36, cx + 1.36, -0.15, 0.15, 2.86, 3.14, BRASS2, ''))
    p.append(box('cap', cx - 1.42, cx + 1.42, -0.19, 0.19, 3.14, 3.19, BRASS, ''))
    p.append(box('lamp', cx - 0.55, cx + 0.55, -0.06, 0.06, 2.79, 2.86, DARK, 'z+'))
    return p
def gantry_lights(cx):
    spot((cx, 0, 2.74), (cx, 0, 0), 70, 124, 0.9)                         # the lamp under the lintel
    for s in (-1, 1): spot((cx + s * 1.15, -0.55, 0.05), (cx + s * 1.15, -0.02, 2.9), 12, 70, 0.9)   # an uplight at each foot
    spot((cx, -1.7, 0.5), (cx, -0.15, 3.0), 22, 64, 0.9)                  # and one for the name on the lintel
piece('gantry', 0, gantry(0), lambda: gantry_lights(0))

# ------------------------------------------------------------------ the Approve station: a ring in a cradle
def hoop(cx):
    p = [ring('ring', cx, 1.34, 1.0, 1.14, -0.09, 0.09, 40, BRASS)]
    for k in range(12):
        a = 2 * math.pi * (k + 0.5) / 12; x, z = cx + 1.07 * math.cos(a), 1.34 + 1.07 * math.sin(a)
        p.append(box('stud', x - 0.03, x + 0.03, -0.12, -0.09, z - 0.03, z + 0.03, BRASS2, 'y+'))
    for s in (-1, 1):
        a, b = sorted((cx + s * 0.28, cx + s * 0.86))
        p.append(box('cradle', a, b, -0.3, 0.3, 0, 0.3, STONE))
        a, b = sorted((cx + s * 0.34, cx + s * 0.8))
        p.append(box('shoe', a, b, -0.13, 0.13, 0.3, 0.36, BRASS2, 'z-'))
    return p
def hoop_lights(cx):
    spot((cx, -0.25, 3.7), (cx, 0, 1.3), 90, 80, 0.9)
    for s in (-1, 1): spot((cx + s * 0.9, -0.7, 0.05), (cx + s * 0.7, -0.05, 2.2), 14, 80, 0.9)
piece('hoop', 200, hoop(200), lambda: hoop_lights(200))

# ------------------------------------------------------------------ the carriage
def sled(cx):
    p = [box('base', cx - 0.26, cx + 0.26, -0.2, 0.2, 0.05, 0.085, BRASS, ''),
         box('nose', cx - 0.2, cx + 0.2, -0.26, -0.2, 0.05, 0.075, BRASS2, 'y+')]
    for s in (-1, 1):
        a, b = sorted((cx + s * 0.16, cx + s * 0.22))
        p.append(box('runner', a, b, -0.24, 0.24, 0, 0.05, DARK))
        a, b = sorted((cx + s * 0.17, cx + s * 0.2))
        p.append(box('clip', a, b, -0.02, 0.02, 0.085, 0.4, BRASS2, 'z-'))
    p.append(box('bar', cx - 0.2, cx + 0.2, -0.015, 0.015, 0.085, 0.11, BRASS2, 'z-'))
    return p
piece('sled', 400, sled(400), lambda: spot((400, -0.3, 2.6), (400, 0, 0.1), 40, 60, 0.85))

# ------------------------------------------------------------------ the marker at the head of a track
def stele(cx):
    return [box('foot', cx - 0.58, cx + 0.58, -0.2, 0.2, 0, 0.12, STONE),
            box('slab', cx - 0.5, cx + 0.5, -0.05, 0.05, 0.12, 1.42, BRASS, 'z- z+'),
            box('cap', cx - 0.54, cx + 0.54, -0.07, 0.07, 1.42, 1.48, BRASS2, '')]
def stele_lights(cx):
    spot((cx, -0.8, 0.05), (cx, -0.05, 0.95), 16, 84, 0.9)
    spot((cx, -0.4, 3.0), (cx, 0, 0.7), 26, 60, 0.9)
piece('stele', 600, stele(600), lambda: stele_lights(600))

with open(os.path.join(WORK, 'refs.json'), 'w') as f: json.dump(REFS, f, indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room-lifecycles.blend'))
print('DONE', json.dumps(REFS), flush=True)
