"""Security Architecture's room: the building in section. Geometry + baked light for site/assets/js/room-arch.js.

Eight floors of one building, cut open on its front: the four layers that decide above (01 signal intelligence,
02 the model layer, 03 domain-specific agents, 04 the Execution Council), the stone boundary with its five
brass-cased openings, the four that execute below (05 routing, 06 execution, 07 MCP server, 08 authentication),
and at the right end a shaft for the record, which runs past them all. The same brass, fins, frieze and washers
as the Council's hall (tools/blender/hall.py); every floor is lit the way the hall is.

    <out>/arch.bin         quads, y-up, millimetres (Uint32 quad count, then Int16 x y z u v material, 4 per quad)
    <work>/arch-lm.npy     the baked light (diffuse direct + indirect x colour), float; room_arch_tone.py develops it
    <work>/room-arch.blend

    "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b -P tools/blender/room_arch.py -- <out abs> <work abs> [res] [samples]

Materials: 0 brass, 1 deep brass, 2 stone, 3 dark metal, 4 ink (not baked), 5 floor, 6 brass plates (08's wall).
The front (the cut) looks to -y here, +z in three.js. The constants are repeated in room-arch.js.
"""
import bpy, bmesh, sys, math, os, struct
import mathutils
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, WORK = argv[0], argv[1]
RES = int(argv[2]) if len(argv) > 2 else 2048
SPP = int(argv[3]) if len(argv) > 3 else 64
os.makedirs(OUT, exist_ok=True); os.makedirs(WORK, exist_ok=True)

HW, D, FH, ST = 12.0, 13.0, 3.6, 0.3          # half width, depth, floor to floor, a slab's thickness
CLEAR = FH - ST
LANES = [-6.0, -3.0, 0.0, 3.0, 6.0]           # where a proposal comes down the cut
Z = {8: 0.0, 7: 3.6, 6: 7.2, 5: 10.8, 4: 16.0, 3: 19.6, 2: 23.2, 1: 26.8}
B0, B1 = 14.4, 16.0                           # the boundary, in stone
TOP = 30.5
SX0, SX1 = 12.3, 14.6                         # the record's shaft
FINS = [-10.8 + 2.4 * k for k in range(10)]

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

# stone, dark metal and the floor are baked lighter than they are and taken down on the page (their darks keep steps)
MATS = [mat('brass', (0.80, 0.55, 0.20)), mat('brass-deep', (0.62, 0.41, 0.14)), mat('stone', (0.34, 0.36, 0.34), 0.8),
        mat('dark', (0.30, 0.32, 0.30), 0.5), mat('ink', (0.03, 0.04, 0.035)), mat('floor', (0.42, 0.44, 0.42), 0.45),
        mat('plates', (0.74, 0.50, 0.18))]
BRASS, BRASS2, STONE, DARK, INK, FLOOR, PLATES = range(7)
GREEN = emit('green', (0.31, 0.80, 0.58), 6.0)

baked, plain = [], []

def box(x0, x1, y0, y1, z0, z1, m, drop='z-', bake=True):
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
    me = bpy.data.meshes.new('b'); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('b', me); scene.collection.objects.link(ob)
    me.materials.append(MATS[m] if isinstance(m, int) else m)
    if isinstance(m, int): (baked if bake else plain).append(ob)
    return ob

ALL = 'x- x+ y- y+ z- z+'
def face(tag, x0, x1, y0, y1, z0, z1, m, bake=True):
    """One face of the box x0..z1: the one that looks to `tag`."""
    return box(x0, x1, y0, y1, z0, z1, m, ' '.join(t for t in ALL.split() if t != tag), bake)

def spot(loc, aim, watts, size_deg, blend=1.0, rgb=(1.0, 0.86, 0.67), soft=0.12):
    d = bpy.data.lights.new('s', 'SPOT'); d.energy = watts; d.spot_size = math.radians(size_deg); d.spot_blend = blend
    d.color = rgb; d.shadow_soft_size = soft
    o = bpy.data.objects.new('s', d); scene.collection.objects.link(o); o.location = loc
    v = mathutils.Vector((aim[0] - loc[0], aim[1] - loc[1], aim[2] - loc[2]))
    o.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler(); return o

def pendant(x, y, z0, watts=90, size=84, h=2.95):
    spot((x, y, z0 + h), (x, y, z0), watts, size, 0.85)

def segments(cuts, a, b):
    """The stretches of a..b left between the cuts (pairs)."""
    out, at = [], a
    for c0, c1 in cuts:
        out.append((at, c0)); at = c1
    out.append((at, b)); return out

# ------------------------------------------------------------------ the shell: slabs, walls, the cut
def slab_edge(z0, z1, notch):
    """A slab's cut face, with a brass nosing; `notch`: a brass-lined slot at each lane, for what comes down."""
    cuts = [(x - 0.22, x + 0.22) for x in LANES] if notch else []
    for a, b in segments(cuts, -HW, HW):
        face('y-', a, b, 0, 0.3, z0, z1, STONE)
        face('y-', a, b, -0.012, 0.3, z1 - 0.045, z1, BRASS)
    for x in LANES if notch else []:
        face('x+', x - 0.4, x - 0.22, 0, 0.5, z0, z1, BRASS)
        face('x-', x + 0.22, x + 0.4, 0, 0.5, z0, z1, BRASS)
        face('y-', x - 0.22, x + 0.22, 0.5, 0.6, z0, z1, BRASS2)

def back_wall(z0, m=BRASS):
    face('y-', -HW, HW, D, D + 0.3, z0, z0 + CLEAR, m)
    for x in FINS: box(x - 0.14, x + 0.14, D - 0.4, D, z0 + 0.06, z0 + 2.7, BRASS2, 'y+ z- z+')
    box(-HW, HW, D - 0.46, D, z0 + 2.7, z0 + CLEAR, BRASS, 'x- x+ y+ z+')
    for k in range(9):
        x = -9.6 + 2.4 * k
        spot((x, D - 0.30, z0 + 2.64), (x, D + 0.12, z0), 46, 96, 0.9)

def council_wall(z0):
    """04's far wall is the Council's hall: the same wall, fins, frieze and one gate, lit green inside its jambs."""
    Y = D - 1.3; GW, GH = 1.0, 2.45
    for a, b in ((-HW, -GW), (GW, HW)): face('y-', a, b, Y, D, z0, z0 + CLEAR, BRASS)
    face('y-', -GW, GW, Y, D, z0 + GH, z0 + CLEAR, BRASS)
    face('x+', -GW - 0.3, -GW, Y, D, z0, z0 + GH, BRASS); face('x-', GW, GW + 0.3, Y, D, z0, z0 + GH, BRASS)
    face('z-', -GW, GW, Y, D, z0 + GH, z0 + GH + 0.2, BRASS)
    face('y-', -GW, GW, D, D + 0.2, z0, z0 + GH, INK, bake=False)
    for x in FINS:
        if abs(x) > 1.3: box(x - 0.14, x + 0.14, Y - 0.4, Y, z0 + 0.06, z0 + 2.7, BRASS2, 'y+ z- z+')
    for s in (-1, 1): box(min(s * 1.06, s * 1.34), max(s * 1.06, s * 1.34), Y - 0.4, Y, z0 + 0.06, z0 + 2.7, BRASS, 'y+ z- z+')
    box(-HW, HW, Y - 0.46, Y, z0 + 2.7, z0 + CLEAR, BRASS, 'x- x+ y+ z+')
    for k in range(9):
        x = -9.6 + 2.4 * k
        if abs(x) > 0.5: spot((x, Y - 0.30, z0 + 2.64), (x, Y + 0.12, z0), 60 * (0.25 + 0.75 * math.exp(-(x / 7.0) ** 2)), 96, 0.9)
    spot((0, Y - 0.34, z0 + 2.64), (0, Y + 0.4, z0), 90, 80, 0.9)
    for s in (-1, 1): box(min(s * (GW - 0.03), s * (GW - 0.012)), max(s * (GW - 0.03), s * (GW - 0.012)), Y + 0.1, D - 0.1, z0 + 0.1, z0 + GH - 0.1, GREEN, '')
    box(-GW + 0.05, GW - 0.05, Y + 0.08, D - 0.08, z0 + 0.015, z0 + 0.03, GREEN, '')

for n, z0 in Z.items():
    face('z+', -HW, HW, 0, D, z0 - 0.1, z0 + (0.03 if n == 8 else 0.0), FLOOR)
    face('z-', -HW, HW, 0, D, z0 + CLEAR, z0 + CLEAR + 0.1, INK, bake=False)
    face('x+', -HW - 0.3, -HW, 0, D, z0, z0 + CLEAR, STONE)
    face('x-', HW, HW + 0.3, 0, D, z0, z0 + CLEAR, STONE)
    if n == 4: council_wall(z0)
    else: back_wall(z0, PLATES if n == 8 else BRASS)
    if n not in (8, 4): slab_edge(z0 - ST, z0, n in (7, 6, 5, 3))
slab_edge(Z[1] + CLEAR, TOP, False)
# the cut through the side walls, the building's outside, its roof
face('y-', -HW - 0.3, -HW, 0, 0.3, 0, TOP, STONE); face('y-', HW, SX0, 0, 0.3, 0, TOP, STONE); face('y-', SX1, SX1 + 0.3, 0, 0.3, 0, TOP, STONE)
face('x-', -HW - 0.3, -HW, 0, D + 0.3, 0, TOP, STONE); face('x+', SX1, SX1 + 0.3, 0, D + 0.3, 0, TOP, STONE)
face('z+', -HW - 0.3, SX1 + 0.3, 0, D + 0.3, TOP - 0.1, TOP, INK, bake=False)
# the record's shaft: one tall niche, open to the front
face('y-', SX0, SX1, 1.7, 1.9, 0, TOP, BRASS2); face('x+', SX0 - 0.1, SX0, 0, 1.7, 0, TOP, STONE); face('x-', SX1, SX1 + 0.1, 0, 1.7, 0, TOP, STONE)
for n, z0 in Z.items(): spot(((SX0 + SX1) / 2, 0.25, z0 + 3.3), ((SX0 + SX1) / 2, 1.6, z0 + 0.4), 70, 70, 0.9)
spot(((SX0 + SX1) / 2, 0.25, B1), ((SX0 + SX1) / 2, 1.6, B0 - 0.4), 40, 70, 0.9)

# ------------------------------------------------------------------ the boundary: stone, five brass-cased openings cut by the section
OW, OD = 0.42, 0.95
for a, b in segments([(x - OW - 0.16, x + OW + 0.16) for x in LANES], -HW, HW):
    face('y-', a, b, 0, 0.3, B0, B1, STONE)
    face('y-', a, b, -0.012, 0.3, B1 - 0.045, B1, BRASS)
for x in LANES:
    for s in (-1, 1):
        a, b = sorted((x + s * OW, x + s * (OW + 0.16)))
        box(a, b, -0.06, OD, B0 - 0.1, B1 + 0.1, BRASS, 'y+')
    face('y-', x - OW, x + OW, OD, OD + 0.1, B0 - 0.1, B1 + 0.1, BRASS2)
    for s in (-1, 1):
        a, b = sorted((x + s * (OW - 0.03), x + s * (OW - 0.012)))
        box(a, b, 0.08, OD - 0.08, B0 + 0.05, B1 - 0.05, GREEN, '')

# ------------------------------------------------------------------ what stands on each floor
z0 = Z[1]                                      # 01 signal intelligence: a row of receivers on a long bench
box(-10.6, 10.6, 5.4, 6.6, z0, z0 + 0.34, DARK, 'z- y+')
for k in range(11):
    x = -10.0 + 2.0 * k
    box(x - 0.04, x + 0.04, 5.65, 6.35, z0 + 0.34, z0 + 2.5, BRASS, 'z-')
for x in (-8, -4, 0, 4, 8): pendant(x, 5.2, z0, 80)

z0 = Z[2]                                      # 02 the model layer: one body, under its own lamps
box(-2.7, 2.7, 4.3, 8.9, z0, z0 + 0.12, DARK, 'z- y+')
box(-2.2, 2.2, 4.8, 8.4, z0 + 0.12, z0 + 2.3, DARK, 'z- z+ y+')
for zz in (0.72, 1.62): box(-2.215, 2.215, 4.785, 8.4, z0 + zz, z0 + zz + 0.07, BRASS2, 'y+ z- z+')
box(-2.2, 2.2, 4.8, 8.4, z0 + 2.3, z0 + 2.36, BRASS, 'z- y+')
for x in (-1.2, 1.2): pendant(x, 6.4, z0, 120, 70)
spot((0, 1.2, z0 + 3.1), (0, 4.8, z0 + 1.1), 240, 52, 0.9)
for x in (-8.4, 8.4): pendant(x, 6.5, z0, 36)

z0 = Z[3]                                      # 03 domain-specific agents: the floor is theirs (they are lights, drawn live)
for x in (-9, -3, 3, 9): pendant(x, 6.5, z0, 34)

z0 = Z[4]                                      # 04 the Execution Council: its hall is the far wall
pendant(0, D - 3.0, z0, 60, 70)

z0 = Z[5]                                      # 05 routing: junctions the rails run between
JUNC = [(-7.5, 4.0), (-1.5, 4.0), (4.5, 4.0), (-4.5, 8.0), (1.5, 8.0), (7.5, 8.0)]
for x, y in JUNC:
    box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, z0, z0 + 0.4, DARK, 'z- z+')
    box(x - 0.5, x + 0.5, y - 0.5, y + 0.5, z0 + 0.4, z0 + 0.44, BRASS, 'z-')
    pendant(x, y, z0, 70, 78)

z0 = Z[6]                                      # 06 execution: the machines, each under its lamp
for x in LANES:
    for y in (2.6, 6.4, 10.2):
        cx = x + 1.2
        box(cx - 0.75, cx + 0.75, y - 0.5, y + 0.5, z0, z0 + 0.5, DARK, 'z- z+ y+')
        box(cx - 0.75, cx + 0.75, y - 0.5, y + 0.5, z0 + 0.5, z0 + 0.53, BRASS, 'z- y+')
        box(cx - 0.5, cx + 0.5, y - 0.22, y + 0.36, z0 + 0.53, z0 + 0.66, DARK, 'z- y+')
        spot((cx, y - 0.2, z0 + 2.7), (cx, y, z0 + 0.5), 60, 78, 0.85)

z0 = Z[7]                                      # 07 MCP server: a dedicated bay for each, a wall between any two
for x in (-7.5, -4.5, -1.5, 1.5, 4.5, 7.5): box(x - 0.09, x + 0.09, 3.0, D, z0, z0 + CLEAR, STONE, 'y+ z- z+')
for x in LANES:
    box(x - 0.8, x + 0.8, 5.0, 6.4, z0, z0 + 2.3, DARK, 'z- y+')
    box(x - 0.9, x + 0.9, 4.93, 5.0, z0 + 2.3, z0 + 2.42, BRASS, 'y+ x- x+')
    for s in (-1, 1):
        a, b = sorted((x + s * 0.9, x + s * 0.83))
        box(a, b, 4.93, 5.0, z0, z0 + 2.3, BRASS, 'y+ z- z+')
    pendant(x, 4.1, z0, 80, 70)

z0 = Z[8]                                      # 08 authentication: a gate on every lane
for x in LANES:
    for s in (-1, 1):
        a, b = sorted((x + s * 0.62, x + s * 0.46))
        box(a, b, 2.2, 2.5, 0.03, 1.25, BRASS, 'z-')
    pendant(x, 2.3, z0, 64, 70)

# ------------------------------------------------------------------ join, unwrap, export, bake
def join(parts, name):
    for o in bpy.data.objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; ob.name = name
    return ob

room = join(baked, 'room'); ink = join(plain, 'ink')
for o in bpy.data.objects: o.select_set(False)
room.select_set(True); bpy.context.view_layer.objects.active = room
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002)
bpy.ops.object.mode_set(mode='OBJECT')

def quads(ob, with_uv):
    me = ob.data; uv = me.uv_layers.active.data if with_uv else None
    ids = [MATS.index(m) if m in MATS else 0 for m in me.materials]
    out = []
    for p in me.polygons:
        if len(p.loop_indices) != 4: raise SystemExit('not a quad')
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co; u = uv[li].uv if uv else (0.0, 0.0)
            out += [round(c.x * 1000), round(c.z * 1000), round(-c.y * 1000), round(min(max(u[0], 0), 1) * 32767), round(min(max(u[1], 0), 1) * 32767), ids[p.material_index]]
    return out

buf = quads(room, True) + quads(ink, False)
with open(os.path.join(OUT, 'arch.bin'), 'wb') as f:
    f.write(struct.pack('<I', len(buf) // 24)); f.write(struct.pack('<%dh' % len(buf), *buf))
print('WROTE arch.bin', len(buf) // 24, 'quads', os.path.getsize(os.path.join(OUT, 'arch.bin')), 'bytes', flush=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, 'room-arch.blend'))

if SPP > 0:
    img = bpy.data.images.new('arch-lm', RES, RES, alpha=False, float_buffer=True)
    for m in room.data.materials:
        nd = m.node_tree.nodes.new('ShaderNodeTexImage'); nd.image = img; m.node_tree.nodes.active = nd
    for o in bpy.data.objects: o.select_set(False)
    room.select_set(True); bpy.context.view_layer.objects.active = room
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT', 'COLOR'}, margin=6, use_clear=True)
    px = np.empty(RES * RES * 4, dtype=np.float32); img.pixels.foreach_get(px)
    np.save(os.path.join(WORK, 'arch-lm.npy'), px.reshape(RES, RES, 4)[:, :, :3].astype(np.float16))
    print('WROTE arch-lm.npy', flush=True)
print('DONE', flush=True)
