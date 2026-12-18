"""The evidence room of the Proof page (site/evidence.html): geometry and baked light.

A room of the Execution Council's building: the hall's own brass wall (fins, frieze, warm washers) behind one long brass
table under a row of pendant lamps. On the table, left to right: ten plates, one per session of Lifecycle 01; three
feet for the three records of each session; a tray for the cost blocks. What stands on them (the session stacks, the
record leaves, the cost blocks) is drawn live by site/assets/js/room-proof.js; here they only cast their light and
shadow into the bake.

Two steps. Under Blender it builds the room, lights it and bakes with Cycles:

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_proof.py -- <out abs> <work abs> [res] [samples]

    <out>/wall.bin, table.bin   non-indexed triangles, y-up (Float32: count, then x y z u v material each)
    <work>/wall.npy, table.npy, floor.npy   the float bakes (diffuse direct + indirect x colour; the floor without colour)
    <work>/room_proof.blend

Under plain Python it develops the float bakes into the 8-bit maps the page loads:

    python -X utf8 tools/blender/room_proof.py --tone <work abs> <out abs>

    <out>/room-wall.webp, room-table.webp (1024 each, blurred a little against the bake's grain), room-floor.webp (512, blurred)

Materials: 0 brass, 1 deep brass, 2 dark metal, 3 ink. World units 1 = 1 m, floor at 0; the table runs along x, its
front looks to -y here (+z in three.js). The constants are repeated in room-proof.js.
"""
import sys, os, math, struct

WALL_Y, WX0, WX1, H, FZ0 = 2.6, -18.0, 32.0, 6.2, 4.9      # the wall's face, its ends, its height, where the frieze starts
TX0, TX1, TD, TOP = -5.0, 21.0, 0.8, 0.92                  # the table: its ends, half depth, the height of its top
NS, SX0, SSTEP = 10, -2.79, 0.62                           # sessions: how many, the first one's x, the step
DOCS = (7.0, 8.3, 9.6)                                     # the three records
TRAY = (12.7, 19.3)                                        # the cost blocks
LAMP0, LAMPSTEP, NLAMP, LAMPZ = -4.35, 1.3, 20, 3.0        # the pendant lamps over the table

if '--tone' in sys.argv:
    import subprocess
    import numpy as np
    from PIL import Image
    i = sys.argv.index('--tone'); work, out = sys.argv[i + 1], sys.argv[i + 2]
    srgb = lambda v: np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)

    def develop(name, ref, to, blur=0, w=None, q=82):
        px = np.load(os.path.join(work, name + '.npy')).astype(np.float32)[::-1]     # Blender's rows run bottom-up
        v = px / ref
        v = v / np.maximum(v.max(axis=2, keepdims=True), 1.0)                        # clip, hue kept
        png = os.path.join(work, to + '.png'); Image.fromarray((srgb(v) * 255 + 0.5).astype(np.uint8), 'RGB').save(png)
        vf = (['gblur=sigma=%g' % blur] if blur else []) + (['scale=%d:-1:flags=lanczos' % w] if w else [])
        subprocess.check_call(['ffmpeg', '-loglevel', 'error', '-y', '-i', png] + (['-vf', ','.join(vf)] if vf else []) + ['-quality', str(q), os.path.join(out, to + '.webp')])
        print(to, 'ref %.5f' % ref, os.path.getsize(os.path.join(out, to + '.webp')), 'bytes')

    def warm_ref(name, pct):
        lm = np.load(os.path.join(work, name + '.npy')).astype(np.float32)
        wm = lm[(lm[:, :, 0] > lm[:, :, 1] * 1.15) & (lm.max(axis=2) > 1e-4)]         # brass only: the stacks' green cannot set the exposure
        return float(np.percentile(wm.max(axis=1), pct))

    rw, rt = warm_ref('wall', 99.2), warm_ref('table', 99.5)
    develop('wall', rw, 'room-wall', blur=1.8); develop('table', rt, 'room-table', blur=0.8)
    fl = np.load(os.path.join(work, 'floor.npy')).astype(np.float32)
    rf = float(np.percentile(fl.max(axis=2), 99.0)); develop('floor', rf, 'room-floor', blur=2.0)
    print('REFS wall %.5f table %.5f floor %.5f  (room-proof.js: wall gain = wall/table = %.4f)' % (rw, rt, rf, rw / rt))
    sys.exit(0)

import bpy, bmesh
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 1024
SPP = int(argv[3]) if len(argv) > 3 else 80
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

# the hall's own colours (tools/blender/hall.py, works.py); dark metal is baked lighter than it is and taken down on the page
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('dark', (0.30, 0.32, 0.30), 0.5), mat('ink', (0.05, 0.06, 0.055))]
BRASS, BRASS2, DARK, INK = range(4)
GREEN = emit('green', (0.31, 0.80, 0.58), 1.6)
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

def unwrap(ob, margin):
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')

def bake(ob, name, res, passes, margin=8):
    img = bpy.data.images.new(name, res, res, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter=passes, margin=margin, use_clear=True)
    px = np.empty(res * res * 4, dtype=np.float32); img.pixels.foreach_get(px)
    px = px.reshape(res, res, 4)[:, :, :3]
    np.save(os.path.join(WORK, name + '.npy'), px.astype(np.float16))
    lum = px.max(axis=2); print('BAKED', name, res, 'p50 %.4f p99 %.4f' % (float(np.percentile(lum[lum > 1e-5], 50)), float(np.percentile(lum[lum > 1e-5], 99))), flush=True)

def export(ob, name):
    me = ob.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data
    ids = [MATS.index(m) if m in MATS else 0 for m in me.materials]
    buf = []
    for tri in me.loop_triangles:
        mid = ids[tri.material_index]
        for li in tri.loops:
            c = me.vertices[me.loops[li].vertex_index].co; u = uv[li].uv
            buf += [c.x, c.z, -c.y, u.x, u.y, float(mid)]
    with open(os.path.join(OUT, name + '.bin'), 'wb') as f:
        f.write(struct.pack('<f', len(buf) // 6)); f.write(struct.pack('<%df' % len(buf), *buf))
    print('WROTE', name + '.bin', len(buf) // 6, 'vertices', flush=True)

# ------------------------------------------------------------------ the wall: the hall's own, in five lengths (so its light map packs)
wall = []
SEG = (WX1 - WX0) / 5
for k in range(5):
    a, b = WX0 + k * SEG, WX0 + (k + 1) * SEG
    wall += [box('wall', a, b, WALL_Y, WALL_Y + 0.6, 0, H, BRASS, 'x- x+ y+ z-'),
             box('frieze', a, b, WALL_Y - 0.5, WALL_Y, FZ0, H, BRASS, 'x- x+ y+'),
             box('plinth', a, b, WALL_Y - 0.9, WALL_Y, 0, 0.1, BRASS2, 'x- x+ y+ z-'),
             box('coping', a, b, WALL_Y - 0.62, WALL_Y + 0.72, H, H + 0.22, INK, 'x- x+')]
FINS = [1.3 + 2.6 * k for k in range(-7, 12)]
for x in FINS: wall.append(box('fin', x - 0.18, x + 0.18, WALL_Y - 0.42, WALL_Y, 0.1, FZ0, BRASS2, 'y+ z-'))
for k in range(-6, 13):                                                       # a washer in every bay, under the frieze
    x = 2.6 * k
    spot((x, WALL_Y - 0.30, FZ0 - 0.06), (x, WALL_Y + 0.12, 0), 46, 96, 0.9)
for x in (-7.0, 0.0, 7.0):                                                    # the inscription over the sessions
    spot((x, -9.0, 9.0), (x * 0.55, WALL_Y, 5.5), 1100 if x == 0 else 700, 30, 1.0, soft=0.4)

# ------------------------------------------------------------------ the table and what is fixed to it
table = []
TSEG = (TX1 - TX0) / 5
for k in range(5):
    a, b = TX0 + k * TSEG, TX0 + (k + 1) * TSEG
    table += [box('top', a, b, -TD, TD, TOP - 0.06, TOP, BRASS, ('x+ ' if k < 4 else '') + ('x- ' if k else '') + 'z-'),
              box('apron', max(a, TX0 + 0.08), min(b, TX1 - 0.08), -TD + 0.06, TD - 0.06, 0.70, TOP - 0.06, BRASS2, ('x+ ' if k < 4 else '') + ('x- ' if k else '') + 'z+ z-'),
              box('rail', max(a, TX0 + 0.6), min(b, TX1 - 0.6), -0.04, 0.04, 0.16, 0.22, BRASS2, 'x- x+ z-')]
for k in range(9):
    x = TX0 + 0.6 + 3.1 * k
    table.append(box('leg', x - 0.07, x + 0.07, -0.62, 0.62, 0, 0.70, DARK, 'z+ z-'))
for i in range(NS):                                                           # a plate for each session
    x = SX0 + i * SSTEP
    table.append(box('plate', x - 0.25, x + 0.25, -0.66, 0.34, TOP, TOP + 0.012, BRASS2, 'z-'))
    box('stack', x - 0.07, x + 0.07, 0.06, 0.20, TOP + 0.02, TOP + 0.02 + 0.9, GREEN, '')          # casts its green; drawn live
for x in DOCS:                                                                # a foot for each of the three records
    table.append(box('foot', x - 0.5, x + 0.5, -0.22, 0.22, TOP, TOP + 0.05, BRASS2, 'z-'))
    box('leaf', x - 0.45, x + 0.45, -0.03, 0.03, TOP + 0.05, TOP + 0.05 + 1.17, MATS[BRASS], '')   # casts its shadow; drawn live
table.append(box('tray', TRAY[0], TRAY[1], -0.66, 0.62, TOP, TOP + 0.012, BRASS2, 'z-'))
for k in range(NLAMP):                                                        # the pendant lamps
    x = LAMP0 + k * LAMPSTEP
    spot((x, 0.0, LAMPZ), (x, 0.0, 0.0), 150, 58, 0.85, soft=0.2)

floor = box('floor', WX0, WX1, -14.0, 6.0, -0.01, 0.0, GROUND, 'x- x+ y- y+ z-')
uvl = floor.data.uv_layers.new(name='lm')
for poly in floor.data.polygons:
    for li in poly.loop_indices:
        co = floor.data.vertices[floor.data.loops[li].vertex_index].co
        uvl.data[li].uv = ((co.x - WX0) / (WX1 - WX0), (co.y + 14.0) / 20.0)

wall = join(wall, 'wall'); table = join(table, 'table')
unwrap(wall, 0.004); unwrap(table, 0.006)
export(wall, 'wall'); export(table, 'table')                                  # geometry first (it does not depend on the bake)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room_proof.blend'))

bake(table, 'table', RES, {'DIRECT', 'INDIRECT', 'COLOR'})
bake(wall, 'wall', RES, {'DIRECT', 'INDIRECT', 'COLOR'})
bake(floor, 'floor', RES // 2, {'DIRECT', 'INDIRECT'})
print('DONE', flush=True)
