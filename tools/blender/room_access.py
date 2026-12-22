"""Request access's door: the Execution Council's gate, close, modelled and its light baked.

The gate and three bays of the hall's wall on each side, with what a close look needs: three brass ribs through the
opening, a sill, panel joints, a kick band.

    <out>/door.bin       non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/door.npy      its baked light (diffuse direct + indirect x colour), float
    <work>/room_access.blend

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_access.py -- <out abs> <work abs> [all] [samples]

Then `python -X utf8 tools/blender/room_company_tone.py <work> <out> door` develops the .npy into <out>/door-lm.webp.
Materials: 0 brass, 1 deep brass, 2 stone, 3 dark metal, 4 ink. World units 1 = 1 m; its front looks to -y here, +z in
three.js. The hall's own numbers (H, T, GW, GH, FZ0, fins) are tools/blender/hall.py's.
"""
import bpy, bmesh, sys, math, os, struct, json, time
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
ONLY = None if len(argv) < 3 or argv[2] == 'all' else set(argv[2].split(','))
SPP = int(argv[3]) if len(argv) > 3 else 64
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)
T0 = time.time()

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

# as works.py: stone and dark metal are baked lighter than they are and taken down on the page
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.36, 0.34), 0.8),
        mat('dark', (0.30, 0.32, 0.30), 0.5), mat('ink', (0.05, 0.06, 0.055))]
BRASS, BRASS2, STONE, DARK, INK = range(5)
GREEN = emit('green', (0.31, 0.80, 0.58), 8.0)
WARM = emit('warm', (1.0, 0.78, 0.5), 3.0)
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

def only(tags):
    """The faces to drop, given the ones to keep."""
    return ' '.join(t for t in ('x-', 'x+', 'y-', 'y+', 'z-', 'z+') if t not in tags.split())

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
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode='OBJECT')

REFS = {}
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
    lum = px.max(axis=2); REFS[name] = float(np.percentile(lum[lum > 1e-5], 99.2)) if (lum > 1e-5).any() else 1.0
    print('BAKED', name, res, 'ref', REFS[name], 'at', round(time.time() - T0), 's', flush=True)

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

def piece(name, cx, build, lights, n=1, res=1024):
    """Build the piece at cx with n neighbours on each side, bake the middle one, export it at the origin."""
    if ONLY and name not in ONLY: return
    mid = None
    for k in range(-n, n + 1):
        ob = join(build(k), name if k == 0 else name + '-nb')
        if k == 0: mid = ob
        lights(k)
    box('ground', cx - 30, cx + 30, -30, 30, -0.02, 0.0, GROUND, 'x- x+ y- y+ z-')
    unwrap(mid); export(mid, name, cx); bake(mid, name, res)

# ------------------------------------------------------------------ the gate, close (the hall's own wall: hall.py)
H, T, GW, GH, FZ0 = 6.2, 1.4, 1.15, 3.7, 4.9
FIN0, FSTEP = 1.35, 2.6
DHALF = FIN0 + 2 * FSTEP + 1.3        # three bays each side: 7.85

def door(cx):
    p = []
    for s in (-1, 1):
        a, b = sorted((cx + s * GW, cx + s * DHALF))
        p.append(box('wall', a, b, 0, T, 0, H, BRASS, 'y+ z- z+ ' + ('x+' if s > 0 else 'x-')))
        p.append(box('plinth', a, b, -0.9, 0, 0, 0.1, BRASS2, 'y+ z- ' + ('x+' if s > 0 else 'x-')))
        for k in range(3):
            x = cx + s * (FIN0 + k * FSTEP)
            p.append(box('fin', x - 0.18, x + 0.18, -0.42, 0, 0.1, FZ0, BRASS2 if k else BRASS, 'y+ z- z+'))
            # each bay: a kick band and two joints across its panel
            x0, x1 = sorted((x + s * 0.18, x + s * (FSTEP - 0.18) if k < 2 else cx + s * DHALF))
            p.append(box('kick', x0, x1, -0.03, 0, 0.1, 0.36, BRASS2, only('y- z+')))
            for zc in (1.74, 3.32):
                p.append(box('joint', x0, x1, -0.004, 0, zc - 0.011, zc + 0.011, INK, only('y-')))
        # three ribs through the opening: a frame at its mouth, one in its depth, one at the back
        for y0 in (0.0, 0.62, 1.26):
            a, b = sorted((cx + s * (GW - 0.055), cx + s * GW))
            p.append(box('rib', a, b, y0, y0 + 0.14, 0.02, GH, BRASS, 'z- z+ ' + ('x+' if s > 0 else 'x-')))
    for y0 in (0.0, 0.62, 1.26):
        p.append(box('ribh', cx - GW + 0.055, cx + GW - 0.055, y0, y0 + 0.14, GH - 0.055, GH, BRASS, 'x- x+ z+'))
    p.append(box('lintel', cx - GW, cx + GW, 0, T, GH, H, BRASS, 'x- x+ y+ z+'))
    p.append(box('frieze', cx - DHALF, cx + DHALF, -0.5, 0, FZ0, H, BRASS, 'x- x+ y+ z+'))
    p.append(box('coping', cx - DHALF, cx + DHALF, -0.62, T + 0.12, H, H + 0.22, INK, 'x- x+ y+'))
    p.append(box('sill', cx - GW, cx + GW, -0.34, T, 0, 0.024, BRASS, 'x- x+ y+ z-'))
    return p

fall = lambda x: 0.10 + 0.90 * math.exp(-(x / 8.5) ** 2)
def door_lights(cx):
    for s in (-1, 1):
        for k in range(3):
            x = s * (FIN0 + FSTEP * 0.5 + k * FSTEP)
            spot((cx + x, -0.30, FZ0 - 0.06), (cx + x, 0.12, 0), 170 * fall(x), 96, 0.9)
        for y0, y1 in ((0.17, 0.59), (0.79, 1.23)):               # green from inside the jambs, between the ribs
            a, b = sorted((cx + s * (GW - 0.03), cx + s * (GW - 0.012)))
            box('glowj', a, b, y0, y1, 0.1, GH - 0.14, GREEN, '')
    spot((cx, -0.30, FZ0 - 0.06), (cx, 0.5, 0), 260, 80, 0.9)       # over the gate
    box('glow', cx - GW + 0.08, cx + GW - 0.08, 0.2, T - 0.08, 0.03, 0.045, GREEN, '')   # the threshold

piece('door', 0, lambda k: door(0), lambda k: door_lights(0), n=0, res=1024)

with open(os.path.join(WORK, 'refs-%s.json' % ('all' if not ONLY else '-'.join(sorted(ONLY)))), 'w') as f: json.dump(REFS, f)
try: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room_access.blend'))
except Exception as e: print('blend not saved', e)
print('DONE', round(time.time() - T0), 's', flush=True)
