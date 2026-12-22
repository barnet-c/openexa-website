"""The rooms behind the Execution Council's hall: the boundary wall, the wings and the machines. Geometry + baked light.

Four repeating pieces of the same building, each baked with its neighbours standing beside it, so a row of copies
joins without a seam:

    portal   one bay of the boundary: dark stone, a brass-cased opening lit green from inside its jambs
    solid    the same bay without an opening (the boundary runs on to both sides)
    wing     one bay of the side walls of the rooms behind the hall: brass wall, fin, frieze, warm washers
    module   one machine of the execution hall: a press on four brass columns, its lamp under the yoke

    <out>/<piece>.bin     non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/<piece>.png    the piece's baked light (diffuse direct + indirect x colour), sRGB, normalised to itself
    <work>/works.blend, <piece>.npy

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/works.py -- <out abs> <work abs> [res] [samples] [pieces]

Then tools/blender/works_atlas.py tiles the four PNGs into assets/world/works-lm.webp (2 x 2). Materials: 0 brass,
1 deep brass, 2 stone, 3 dark metal, 4 ink. World units 1 = 1 m; a piece's front looks to -y here, +z in three.js.
"""
import bpy, bmesh, sys, math, os, struct
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 1024
SPP = int(argv[3]) if len(argv) > 3 else 64
ONLY = argv[4].split(',') if len(argv) > 4 else None      # rebuild just these pieces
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

def emit(name, rgb, k):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (*rgb, 1); e.inputs[1].default_value = k
    nt.links.new(e.outputs[0], o.inputs[0]); return m

# the bake carries colour x light; stone and dark metal are baked lighter than they are and taken down on the page,
# so their darks keep their steps in eight bits
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.36, 0.34), 0.8),
        mat('dark', (0.30, 0.32, 0.30), 0.5), mat('ink', (0.05, 0.06, 0.055))]
BRASS, BRASS2, STONE, DARK, INK = range(5)
GREEN = emit('green', (0.31, 0.80, 0.58), 7.0)
GROUND = mat('ground', (0.05, 0.055, 0.05), 0.4)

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
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    me.materials.append(MATS[m] if isinstance(m, int) else m)
    return ob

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
    np.save(os.path.join(WORK, name + '.npy'), px.astype(np.float16))
    lum = px.max(axis=2); ref = float(np.percentile(lum[lum > 1e-5], 99.2)) if (lum > 1e-5).any() else 1.0
    v = np.clip(px / ref, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1 / 2.4) - 0.055)
    out = np.ones((res, res, 4), dtype=np.float32); out[:, :, :3] = v
    im = bpy.data.images.new(name + '8', res, res, alpha=False)
    im.pixels.foreach_set(out.ravel()); im.filepath_raw = os.path.join(WORK, name + '.png'); im.file_format = 'PNG'; im.save()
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

def piece(name, cx, build, lights, n=1):
    """Build the piece at cx with n neighbours on each side, bake the middle one, export it at the origin."""
    if ONLY and name not in ONLY: return
    mid = None
    for k in range(-n, n + 1):
        ob = join(build(k), name if k == 0 else name + '-nb')
        if k == 0: mid = ob
        lights(k)
    box('ground', cx - 14, cx + 14, -14, 14, -0.02, 0.0, GROUND, 'x- x+ y- y+ z-')
    unwrap(mid); export(mid, name, cx); bake(mid, name, RES)

# ------------------------------------------------------------------ the boundary: stone, 7 m, an opening per lane
BW, BH, BT = 3.0, 7.0, 0.5            # a bay's width, the wall's height, half its thickness
OW, OH = 0.44, 2.56                   # the opening in the stone: half width, height (the brass casing stands inside it)

def bay(cx, portal):
    p = []
    if portal:
        p.append(box('pier', cx - BW / 2, cx - OW, -BT, BT, 0, BH, STONE, 'x- x+ z-'))
        p.append(box('pier', cx + OW, cx + BW / 2, -BT, BT, 0, BH, STONE, 'x- x+ z-'))
        p.append(box('lintel', cx - OW, cx + OW, -BT, BT, OH, BH, STONE, 'x- x+ z-'))
        for s in (-1, 1):
            a, b = sorted((cx + s * 0.38, cx + s * 0.58))
            p.append(box('jamb', a, b, -BT - 0.07, BT + 0.07, 0, OH + 0.12, BRASS, 'z-'))
            a, b = sorted((cx + s * 0.58, cx + s * BW / 2))
            p.append(box('skirt', a, b, -BT - 0.04, -BT, 0, 0.14, BRASS2, 'x- x+ y+ z-'))
        p.append(box('head', cx - 0.38, cx + 0.38, -BT - 0.07, BT + 0.07, OH - 0.06, OH + 0.12, BRASS, 'x- x+'))
        p.append(box('sill', cx - 0.38, cx + 0.38, -BT - 0.07, BT + 0.07, 0, 0.02, BRASS, 'x- x+ y- y+ z-'))
    else:
        p.append(box('wall', cx - BW / 2, cx + BW / 2, -BT, BT, 0, BH, STONE, 'x- x+ z-'))
        p.append(box('skirt', cx - BW / 2, cx + BW / 2, -BT - 0.04, -BT, 0, 0.14, BRASS2, 'x- x+ y+ z-'))
    p.append(box('band', cx - BW / 2, cx + BW / 2, -BT - 0.03, -BT, 3.62, 3.74, BRASS2, 'x- x+ y+'))
    return p

def bay_lights(cx, portal):
    # an uplight at each edge of the bay, on both faces; the lamp on a shared edge is two half lamps, one from each bay
    for s in (-1, 1):
        spot((cx + s * BW / 2, -BT - 0.5, 0.06), (cx + s * BW / 2, -BT + 0.05, 6.5), 60, 100, 0.9)
        spot((cx + s * BW / 2, BT + 0.5, 0.06), (cx + s * BW / 2, BT - 0.05, 6.5), 18, 100, 0.9)
    if portal:
        for s in (-1, 1):
            a, b = sorted((cx + s * 0.365, cx + s * 0.379))
            box('glow', a, b, -BT + 0.08, BT - 0.08, 0.1, OH - 0.2, GREEN, '')

piece('portal', 0, lambda k: bay(k * BW, True), lambda k: bay_lights(k * BW, True))
piece('solid', 200, lambda k: bay(200 + k * BW, False), lambda k: bay_lights(200 + k * BW, False))

# ------------------------------------------------------------------ the wings: the hall's own wall, turned along the rooms
WW = 2.6
def wing(cx):
    return [box('wall', cx - WW / 2, cx + WW / 2, 0, 0.6, 0, 6.2, BRASS, 'x- x+ y+ z-'),
            box('fin', cx - 0.18, cx + 0.18, -0.42, 0, 0.1, 4.9, BRASS2, 'y+ z-'),
            box('frieze', cx - WW / 2, cx + WW / 2, -0.5, 0, 4.9, 6.2, BRASS, 'x- x+ y+'),
            box('plinth', cx - WW / 2, cx + WW / 2, -0.9, 0.0, 0, 0.1, BRASS2, 'x- x+ y+ z-'),
            box('coping', cx - WW / 2, cx + WW / 2, -0.62, 0.72, 6.2, 6.42, INK, 'x- x+')]
def wing_lights(cx):
    for s in (-1, 1): spot((cx + s * WW / 2, -0.30, 4.84), (cx + s * WW / 2, 0.12, 0), 34, 96, 0.9)
piece('wing', 400, lambda k: wing(400 + k * WW), lambda k: wing_lights(400 + k * WW))

# ------------------------------------------------------------------ a machine of the execution hall
# 21 Dec 2026: a press. Four brass columns stand on the machine's bed and carry a yoke with the lamp under it. The head
# that comes down between them, once for each action, moves, so the page draws it itself (world.js).
def module(cx):
    p = [box('plinth', cx - 0.88, cx + 0.88, -0.62, 0.62, 0, 0.05, DARK),
         box('body', cx - 0.75, cx + 0.75, -0.5, 0.5, 0.05, 0.5, DARK, 'z- z+'),
         box('belt', cx - 0.762, cx + 0.762, -0.512, 0.512, 0.25, 0.29, BRASS2, ''),
         box('plate', cx - 0.75, cx + 0.75, -0.5, 0.5, 0.5, 0.53, BRASS),
         box('anvil', cx - 0.36, cx + 0.36, -0.22, 0.22, 0.53, 0.60, DARK),
         box('yoke', cx - 0.76, cx + 0.76, -0.46, 0.46, 1.62, 1.80, DARK, ''),
         box('yoke-trim', cx - 0.768, cx + 0.768, -0.468, 0.468, 1.655, 1.685, BRASS, ''),
         box('yoke-cap', cx - 0.46, cx + 0.46, -0.05, 0.05, 1.80, 1.812, BRASS)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = cx + sx * 0.645, sy * 0.37
            p.append(box('column', x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.53, 1.62, BRASS, 'z- z+'))
            p.append(box('foot', x - 0.065, x + 0.065, y - 0.065, y + 0.065, 0.53, 0.575, BRASS2))
    return p
def module_lights(cx):
    for sx in (-0.42, 0.42): spot((cx + sx, -0.12, 1.60), (cx + sx * 0.8, 0, 0.5), 15, 120, 0.9, soft=0.09)     # the lamp under the yoke
    spot((cx - 0.8, -3.4, 5.2), (cx, 0, 1.2), 46, 40, 1.0, soft=0.5)                                                # and what falls from the hall on its top and front
piece('module', 600, lambda k: module(600), lambda k: module_lights(600), n=0)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'works.blend'))
print('DONE', flush=True)
