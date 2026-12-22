"""The evidence wall of the Proof page (site/evidence.html): geometry and baked light.

The hall's brass wall (the Home's: fins, frieze, washers), in two bays that site/assets/js/room-proof.js repeats:

  slot    a bay of the record: a tall opening cased in brass, where the light of one session stands. A brass rail crosses
          it at the floor of the record (10 bps); the page draws the light itself, by the record.
  plain   the same bay with its panel whole: the wall behind the three documents and the cost index.

Two steps. Under Blender it builds both, lights them between their neighbours and bakes three lights apart, each with a
white surface, so the page can set them one by one:

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_proof.py -- <out abs> <work abs> [res] [samples]

    <out>/bays.bin        both bays, y-up, x across the bay from its middle (Float32: vertices of slot, of plain, then x y z u v material each)
    <work>/<bay>-<light>.npy

Under plain Python it packs the lights into the one picture the page loads (left half slot, right half plain):

    python -X utf8 tools/blender/room_proof.py --tone <work abs> <out abs>

    <out>/room-bays.webp   red: the washers under the frieze; green: the openings' own light; blue: a trough of light along the wall's foot

Materials: 0 brass, 1 deep brass. World units 1 = 1 m; the floor is y = 0, where the record's scale starts. The constants are repeated in room-proof.js.
"""
import sys, os, math, struct

P, SW, DEPTH = 1.5, 0.27, 0.42                  # a bay's width, half the opening, how deep it stands
LINE, STOP, FR0, FR1 = 3.4, 6.3, 6.62, 7.5      # the floor of the record (10 bps), the opening's top, the frieze
FIN, FINZ = 0.07, 0.2                           # half a fin, how far it stands out
LIGHTS = ('wash', 'open', 'trough')

if '--tone' in sys.argv:
    import subprocess
    import numpy as np
    from PIL import Image
    i = sys.argv.index('--tone'); work, out = sys.argv[i + 1], sys.argv[i + 2]
    srgb = lambda v: np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(np.clip(v, 0, 1), 1 / 2.4) - 0.055)
    halves, refs = [], {}
    lum = {(b, l): np.load(os.path.join(work, '%s-%s.npy' % (b, l))).astype(np.float32).max(axis=2)[::-1] for b in ('slot', 'plain') for l in LIGHTS if os.path.exists(os.path.join(work, '%s-%s.npy' % (b, l)))}
    for l in LIGHTS:
        v = np.concatenate([m[m > 1e-4].ravel() for (b, k), m in lum.items() if k == l]); refs[l] = float(np.percentile(v, 99.3))
    for b in ('slot', 'plain'):
        n = lum[(b, 'wash')].shape[0]
        halves.append(np.stack([srgb(np.clip(lum.get((b, l), np.zeros((n, n), np.float32)) / refs[l], 0, 1)) for l in LIGHTS], axis=2))
    png = os.path.join(work, 'room-bays.png'); Image.fromarray((np.concatenate(halves, axis=1) * 255 + 0.5).astype(np.uint8), 'RGB').save(png)
    subprocess.check_call(['ffmpeg', '-loglevel', 'error', '-y', '-i', png, '-vf', 'gblur=sigma=0.8', '-quality', '84', os.path.join(out, 'room-bays.webp')])
    print('REFS', refs, os.path.getsize(os.path.join(out, 'room-bays.webp')), 'bytes')
    sys.exit(0)

import bpy, bmesh
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 768
SPP = int(argv[3]) if len(argv) > 3 else 96
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = SPP
try: scene.cycles.use_denoising = True
except Exception: pass
scene.cycles.max_bounces = 5
world = bpy.data.worlds.new('w'); scene.world = world
world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

def mat(name, rgb, rough=0.6):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    return m

def emit(name, k):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new('ShaderNodeEmission'); o = nt.nodes.new('ShaderNodeOutputMaterial')
    e.inputs[1].default_value = k; nt.links.new(e.outputs[0], o.inputs[0]); return m

MATS = [mat('brass', (0.6, 0.6, 0.6)), mat('brass-deep', (0.45, 0.45, 0.45))]
BRASS, DEEP = range(2)
GROUND = mat('ground', (0.08, 0.08, 0.08), 0.4)      # in the bake for its bounce; the page draws its own floor

def quad(parts, pts, m):
    """Four corners in the page's axes (x across, y up, z to the reader), counter-clockwise from the side it is seen from."""
    parts.append((pts, m))

def box(parts, x0, x1, y0, y1, z0, z1, m, faces):
    F = {'f': [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 'l': [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)],
         'r': [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], 't': [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)],
         'b': [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]}
    for f in faces: quad(parts, F[f], m)

def bay(slot):
    """One bay, its middle at x = 0. The faces nobody sees are left out."""
    p, h = [], P / 2
    for sd in (-1, 1):                                                   # half a fin at each side, two steps deep
        a, b = sorted((sd * h, sd * (h - FIN))); box(p, a, b, 0, FR0, 0, FINZ, DEEP, 'f' + ('r' if sd < 0 else 'l'))
        a, b = sorted((sd * (h - FIN), sd * (h - 2 * FIN))); box(p, a, b, 0, FR0, 0, FINZ * 0.45, BRASS, 'f' + ('r' if sd < 0 else 'l'))
    w = h - 2 * FIN
    if slot:
        c = SW + 0.05
        for sd in (-1, 1):
            a, b = sorted((sd * w, sd * c)); quad(p, [(a, 0, 0), (b, 0, 0), (b, STOP + 0.05, 0), (a, STOP + 0.05, 0)], BRASS)                       # the panel beside the opening
            a, b = sorted((sd * c, sd * SW)); box(p, a, b, 0, STOP, 0, 0.07, DEEP, 'flr')                                                           # its casing
            x = sd * SW; r = [(x, 0, 0.07), (x, 0, -DEPTH), (x, STOP, -DEPTH), (x, STOP, 0.07)]; quad(p, r if sd < 0 else r[::-1], BRASS)               # its cheek
        box(p, -c, c, STOP, STOP + 0.05, 0, 0.07, DEEP, 'fb')
        quad(p, [(-w, STOP + 0.05, 0), (w, STOP + 0.05, 0), (w, FR0, 0), (-w, FR0, 0)], BRASS)
        quad(p, [(-SW, STOP, -DEPTH), (SW, STOP, -DEPTH), (SW, STOP, 0.07), (-SW, STOP, 0.07)], BRASS)
        box(p, -h, h, LINE, LINE + 0.07, 0.07, 0.27, DEEP, 'ftb')                                                                               # the rail: its foot is the floor of the record
    else:
        for k in range(4): a, b = FR0 * k / 4, FR0 * (k + 1) / 4; quad(p, [(-w, a, 0), (w, a, 0), (w, b, 0), (-w, b, 0)], BRASS)
    box(p, -h, h, FR0, FR1, 0, 0.42, BRASS, 'ftb')                                                                                              # the frieze
    return p

def make(parts, name, dx=0.0):
    me = bpy.data.meshes.new(name); vs, fs = [], []
    for pts, m in parts: fs.append(tuple(range(len(vs), len(vs) + 4))); vs += [(x + dx, -z, y) for x, y, z in pts]
    me.from_pydata(vs, [], fs)
    for m in MATS: me.materials.append(m)
    for f, (pts, m) in zip(me.polygons, parts): f.material_index = m
    me.update(); ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob); return ob

def spot(loc, aim, watts, deg, blend=0.9, soft=0.06):
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(deg); d.spot_blend = blend; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o); o.location = (loc[0], -loc[2], loc[1])
    v = mathutils.Vector((aim[0] - loc[0], -(aim[2] - loc[2]), aim[1] - loc[1])); o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

def area(loc, aim, sx, sy, watts):
    d = bpy.data.lights.new('a', 'AREA'); d.shape = 'RECTANGLE'; d.size = sx; d.size_y = sy; d.energy = watts
    o = bpy.data.objects.new('a', d); scene.collection.objects.link(o); o.location = (loc[0], -loc[2], loc[1])
    v = mathutils.Vector((aim[0] - loc[0], -(aim[2] - loc[2]), aim[1] - loc[1])); o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

def unwrap(ob):
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.006); bpy.ops.object.mode_set(mode='OBJECT')

def bake(ob, name):
    img = bpy.data.images.new(name, RES, RES, alpha=False, float_buffer=True)
    for m in ob.data.materials:
        n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; m.node_tree.nodes.active = n
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=8, use_clear=True)
    px = np.empty(RES * RES * 4, dtype=np.float32); img.pixels.foreach_get(px)
    np.save(os.path.join(WORK, name + '.npy'), px.reshape(RES, RES, 4)[:, :, :3].astype(np.float16)); print('BAKED', name, flush=True)

data = []
for kind in ('slot', 'plain'):
    slot = kind == 'slot'
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    ob = make(bay(slot), kind); unwrap(ob)
    for k in (-2, -1, 1, 2): make(bay(slot), 'n', k * P)
    gm = bpy.data.meshes.new('ground'); gm.from_pydata([(-9, 1, 0), (-9, -9, 0), (9, -9, 0), (9, 1, 0)], [], [(0, 1, 2, 3)]); gm.materials.append(GROUND); scene.collection.objects.link(bpy.data.objects.new('ground', gm))
    me = ob.data; uv = me.uv_layers.active.data; buf = []
    for f in me.polygons:
        ix = list(f.loop_indices)
        for li in (ix[0], ix[1], ix[2], ix[0], ix[2], ix[3]):
            c = me.vertices[me.loops[li].vertex_index].co; q = uv[li].uv; buf += [c.x, c.z, -c.y, q.x, q.y, float(f.material_index)]
    data.append(buf)
    lights = {'wash': [spot((k * P, FR0 - 0.05, 0.3), (k * P, 0, -0.06 if not slot else 0.02), 40, 84) for k in range(-2, 3)] if not slot else [spot((k * P + sd * 0.5, FR0 - 0.04, 0.24), (k * P + sd * 0.5, 0, 0.0), 14, 70) for k in range(-2, 3) for sd in (-1, 1)],
              'trough': [area((0, 0.03, 0.62), (0, 3.0, -0.1), P * 5, 0.08, 30)], 'open': []}
    if slot:
        for k in range(-2, 3):                                          # the light in each opening: whole up to the rail, going out above it
            for j in range(8):
                a, b = STOP * j / 8, STOP * (j + 1) / 8; e = 1.0 if b <= LINE + 0.4 else max(0.12, 1 - (a - LINE) / 2.6)
                x, pts = k * P, None; pts = [(x - SW + 0.01, a, -DEPTH + 0.02), (x + SW - 0.01, a, -DEPTH + 0.02), (x + SW - 0.01, b, -DEPTH + 0.02), (x - SW + 0.01, b, -DEPTH + 0.02)]
                m2 = bpy.data.meshes.new('g'); m2.from_pydata([(X, -Zz, Y) for X, Y, Zz in pts], [], [(0, 1, 2, 3)]); m2.materials.append(emit('g', 3.0 * e)); g = bpy.data.objects.new('g', m2); scene.collection.objects.link(g); lights['open'].append(g)
    for l in LIGHTS:
        if not lights[l]: continue
        for kk, obs in lights.items():
            for o in obs: o.hide_render = kk != l
        bake(ob, '%s-%s' % (kind, l))
with open(os.path.join(OUT, 'bays.bin'), 'wb') as f:
    f.write(struct.pack('<ff', len(data[0]) // 6, len(data[1]) // 6)); [f.write(struct.pack('<%df' % len(b), *b)) for b in data]
print('WROTE bays.bin', len(data[0]) // 6, len(data[1]) // 6, 'DONE', flush=True)
