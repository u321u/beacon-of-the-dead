"""Perk machines v3: eight separate machines, one per perk, each with its own shape, paint and details.

Run ONE machine per Blender process (keeps memory low; a small per-machine texture bake, NOT the level lighting bake):
    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/blender/make_perk_machines.py -- <perk> [--size 1024] [--samples 24]
perk: ironhide quickhands hammerfall secondwind deadeye longstride blastproof packmule

Writes public/models/props/perk_<perk>.glb and tools/blender/perk_machines/<perk>.blend.
Every painted / metal / wood / canvas part is baked into one texture set per machine (base colour, ORM = AO + roughness
+ metalness, tangent normal) on one UV atlas, so the procedural paint wear, chipped edges, grime, wood grain and
stencils survive into the game. Parts the game drives keep their own materials:
  kiosk_surface  everything baked (one material)          kiosk_glow  vials / neon / lamps (perk glow, power on/off)
  kiosk_pane     window glass                              kiosk_sign  label face (0..1 UVs; the game draws the perk name)
Nodes named anim_spin_<axis>_<rad/s x100>__* or anim_bob_<axis>_<cm>_<Hz x100>__* are moving parts the game animates
once the power is on. Footprint matches the old kiosk: 1.2 m wide, 0.9 m deep, base at 0, front facing +Z in game
(Blender: X width, -Y front, Z up).
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'public', 'models', 'props')
SRC = os.path.join(ROOT, 'tools', 'blender', 'perk_machines'); os.makedirs(SRC, exist_ok=True)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PID = argv[0]
opt = lambda k, d: type(d)(argv[argv.index(k) + 1]) if k in argv else d
SIZE = opt('--size', 1024); SAMPLES = opt('--samples', 24)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
PARTS, CUTTERS = [], []
PIV = {}   # anim key -> pivot (spin centre); default: the part's bounds centre
R = math.radians

# =====================================================================================================================
# materials: procedural (Cycles) so they can be baked; SRC_SOCK keeps the sockets that feed colour / roughness / metal
# =====================================================================================================================
SRC_SOCK = {}

class NT:
    def __init__(s, m): s.t = m.node_tree; s.n = s.t.nodes; s.l = s.t.links
    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.l.new(v, sock)
        elif isinstance(v, (tuple, list)): sock.default_value = tuple(v) + ((1.0,) if len(v) == 3 and len(sock.default_value) == 4 else ())
        else: sock.default_value = v
    def math(s, op, a, b=0.0, clamp=False):
        n = s.n.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp; s.set(n.inputs[0], a); s.set(n.inputs[1], b); return n.outputs[0]
    def mixc(s, f, a, b, blend='MIX'):
        n = s.n.new('ShaderNodeMixRGB'); n.blend_type = blend; s.set(n.inputs[0], f); s.set(n.inputs[1], a); s.set(n.inputs[2], b); return n.outputs[0]
    def mixf(s, f, a, b): return s.math('ADD', a, s.math('MULTIPLY', s.math('SUBTRACT', b, a), f))
    def vmul(s, v, k):
        n = s.n.new('ShaderNodeVectorMath'); n.operation = 'MULTIPLY'; s.set(n.inputs[0], v); n.inputs[1].default_value = k; return n.outputs[0]
    def noise(s, v, scale, detail=4.0, rough=0.55, dist=0.0):
        n = s.n.new('ShaderNodeTexNoise'); s.set(n.inputs['Vector'], v); n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = dist; return n.outputs['Factor']
    def xyz(s, v):
        n = s.n.new('ShaderNodeSeparateXYZ'); s.set(n.inputs[0], v); return n.outputs
    def smooth(s, x, a, b):   # 0..1 ramp of x between a and b
        return s.math('MULTIPLY', s.math('SUBTRACT', x, a), 1.0 / (b - a), clamp=True)

def pmat(name, base, rough, metal, wear=0.0, bare=(0.5, 0.5, 0.52), grime=0.45, bump='peel', bstr=1.0, pattern=None, role='surface', dust=0.55, rust=None):
    """painted / bare surface: chipped edges (to `bare` metal), crevice grime + drip streaks, mottling, micro bump"""
    m = bpy.data.materials.new(name); m.use_nodes = True; m['role'] = role
    g = NT(m); bsdf = g.n['Principled BSDF']
    co = g.n.new('ShaderNodeTexCoord').outputs['Object']; geo = g.n.new('ShaderNodeNewGeometry').outputs['Normal']
    bev = g.n.new('ShaderNodeBevel'); bev.samples = 8; bev.inputs['Radius'].default_value = 0.018
    dot = g.n.new('ShaderNodeVectorMath'); dot.operation = 'DOT_PRODUCT'; g.set(dot.inputs[0], bev.outputs['Normal']); g.set(dot.inputs[1], geo)
    edge = g.math('MULTIPLY', g.math('SUBTRACT', 1.0, dot.outputs['Value']), 7.0, clamp=True)
    n_chip = g.noise(co, 16, 8, 0.65); n_big = g.noise(co, 2.5, 3, 0.5)
    chips = g.smooth(g.math('ADD', g.math('MULTIPLY', edge, 1.4), g.math('MULTIPLY', g.math('SUBTRACT', n_chip, 0.5), 1.5)), 0.5, 0.6)
    # fine scratches: thin random lines through the paint, only where a second noise allows
    n_scr = g.noise(g.vmul(co, (2.0, 2.0, 2.0)), 9.0, 2, 0.5, 2.5)
    scr = g.math('MULTIPLY', g.math('SUBTRACT', 1.0, g.smooth(g.math('ABSOLUTE', g.math('SUBTRACT', n_scr, 0.5)), 0.0, 0.006)), g.smooth(g.noise(co, 4, 2), 0.55, 0.65))
    chips = g.math('MULTIPLY', g.math('MAXIMUM', chips, g.math('MULTIPLY', scr, 0.8)), wear)
    ao = g.n.new('ShaderNodeAmbientOcclusion'); ao.inputs['Distance'].default_value = 0.07; ao.samples = 8
    streak = g.noise(g.vmul(co, (14, 14, 1.4)), 1.0, 3, 0.5)
    grimeF = g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', 1.0, ao.outputs['AO']), 1.8),
                                       g.math('MULTIPLY', g.smooth(streak, 0.56, 0.75), 0.35)), grime, clamp=True)
    # base colour (pattern optional), mottled, chipped, grimed
    col = pattern(g, co) if pattern else base
    col = g.mixc(1.0, col, g.math('ADD', 0.9, g.math('MULTIPLY', n_big, 0.2)), 'MULTIPLY')
    col = g.mixc(chips, col, bare)
    col = g.mixc(g.math('MULTIPLY', grimeF, 0.7), col, (0.045, 0.04, 0.035))
    rust = wear * 0.5 if rust is None else rust
    dustF = g.math('MULTIPLY', g.math('MULTIPLY', g.smooth(g.xyz(geo)[2], 0.55, 0.92), g.math('ADD', 0.4, g.noise(co, 7, 3))), dust, clamp=True)
    rustF = g.math('MULTIPLY', g.math('MULTIPLY', g.smooth(streak, 0.6, 0.78), g.smooth(g.noise(co, 3, 2), 0.45, 0.6)), rust, clamp=True)
    col = g.mixc(rustF, col, (0.2, 0.075, 0.025)); col = g.mixc(g.math('MULTIPLY', dustF, 0.6), col, (0.3, 0.27, 0.23))
    rgh = g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', n_big, 0.5), 0.16))
    rgh = g.mixf(chips, rgh, 0.32); rgh = g.math('ADD', g.math('ADD', rgh, g.math('MULTIPLY', grimeF, 0.25)), g.math('MULTIPLY', g.math('ADD', dustF, rustF), 0.35), clamp=True)
    mtl = g.mixf(chips, metal, 1.0); mtl = g.math('MULTIPLY', mtl, g.math('SUBTRACT', 1.0, g.math('ADD', g.math('MULTIPLY', grimeF, 0.4), g.math('ADD', dustF, rustF))), clamp=True)
    # micro surface
    if bump == 'peel': h = g.math('MULTIPLY', g.noise(co, 260, 2, 0.5), 0.35)
    elif bump == 'brushed': h = g.math('MULTIPLY', g.noise(g.vmul(co, (2, 2, 700)), 1.0, 2, 0.5), 0.5)
    elif bump == 'cast': h = g.math('MULTIPLY', g.noise(co, 55, 6, 0.6), 0.8)
    elif bump == 'stipple':
        vo = g.n.new('ShaderNodeTexVoronoi'); g.set(vo.inputs['Vector'], co); vo.inputs['Scale'].default_value = 320; h = g.math('MULTIPLY', vo.outputs['Distance'], 0.7)
    elif bump == 'fabric':
        x = g.xyz(co); wv = g.math('MULTIPLY', g.math('SINE', g.math('MULTIPLY', g.math('ADD', x[0], x[1]), 900)), g.math('SINE', g.math('MULTIPLY', x[2], 900)))
        h = g.math('ADD', g.math('MULTIPLY', wv, 0.4), g.math('MULTIPLY', g.noise(co, 40, 3), 0.4))
    elif bump == 'wood':
        h = g.math('ADD', g.math('MULTIPLY', g.noise(g.vmul(co, (60, 60, 3)), 1.0, 4, 0.6), 0.8), g.math('MULTIPLY', g.noise(co, 200, 2), 0.2))
    else: h = 0.0
    h = g.math('SUBTRACT', h, g.math('MULTIPLY', chips, 0.6))           # paint thickness step at the chips
    bp = g.n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = min(1.0, 0.55 * bstr); bp.inputs['Distance'].default_value = 0.0012
    g.set(bp.inputs['Height'], h); g.set(bsdf.inputs['Normal'], bp.outputs['Normal'])
    g.set(bsdf.inputs['Base Color'], col); g.set(bsdf.inputs['Roughness'], rgh); g.set(bsdf.inputs['Metallic'], mtl)
    SRC_SOCK[m.name] = (col, rgh, mtl); return m

def plain(name, role, color, rough=0.3, metal=0.0, alpha=1.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; m['role'] = role; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 0.0
    if alpha < 1: b.inputs['Alpha'].default_value = alpha; m.surface_render_method = 'BLENDED'
    return m

# patterns (object-space metres)
def hazard(k=7.0, a=(0.75, 0.5, 0.03), b=(0.025, 0.022, 0.02)):
    def f(g, co):
        x = g.xyz(co); s = g.math('FRACT', g.math('MULTIPLY', g.math('ADD', g.math('ADD', x[0], x[1]), x[2]), k)); return g.mixc(g.math('GREATER_THAN', s, 0.5), a, b)
    return f
def wood(a=(0.30, 0.17, 0.08), b=(0.13, 0.065, 0.03)):
    def f(g, co):
        grain = g.noise(g.vmul(co, (40, 40, 2.5)), 1.0, 5, 0.6, 1.5); x = g.xyz(co)
        plank = g.math('FRACT', g.math('MULTIPLY', x[2], 1 / 0.13))
        seam = g.math('LESS_THAN', plank, 0.04)
        c = g.mixc(grain, a, b); return g.mixc(seam, c, (0.04, 0.025, 0.015))
    return f
def speedlines(a, b, k=6.0):
    def f(g, co):
        x = g.xyz(co); s = g.math('FRACT', g.math('MULTIPLY', g.math('ADD', x[2], g.math('MULTIPLY', x[1], 0.9)), k))
        side = g.math('GREATER_THAN', g.math('ABSOLUTE', g.xyz(g.n.new('ShaderNodeNewGeometry').outputs['Normal'])[0]), 0.6)
        return g.mixc(g.math('MULTIPLY', g.math('MULTIPLY', g.math('GREATER_THAN', s, 0.78), g.math('LESS_THAN', x[2], 1.9)), side), a, b)
    return f
def band(z0, z1, a, b):
    def f(g, co):
        z = g.xyz(co)[2]; return g.mixc(g.math('MULTIPLY', g.math('GREATER_THAN', z, z0), g.math('LESS_THAN', z, z1)), a, b)
    return f

# shared materials (every machine)
GLOW = plain('kiosk_glow', 'glow', (0.02, 0.02, 0.02), 0.12, 0.2, emit=(1, 1, 1))
PANE = plain('kiosk_pane', 'pane', (0.5, 0.56, 0.62), 0.04, 0.9, alpha=0.18)
SIGN = plain('kiosk_sign', 'sign', (0.9, 0.9, 0.9), 0.5)
CHROME = pmat('chrome', (0.8, 0.8, 0.82), 0.14, 1.0, grime=0.25, bump='brushed', bstr=0.5)
STEEL = pmat('steel', (0.42, 0.43, 0.45), 0.36, 1.0, grime=0.5, bump='brushed')
DARK = pmat('dark', (0.03, 0.03, 0.034), 0.55, 0.3, wear=0.35, bump='stipple', bstr=0.8)
RUBBER = pmat('rubber', (0.018, 0.018, 0.018), 0.85, 0.0, grime=0.3, bump='stipple', bstr=0.6)
VOID = pmat('void', (0.006, 0.006, 0.006), 0.95, 0.0, grime=0.0, bump=None)
BRASS = pmat('brass', (0.78, 0.56, 0.26), 0.26, 1.0, grime=0.6, bump='brushed', bstr=0.5)
COPPER = pmat('copper', (0.72, 0.34, 0.18), 0.3, 1.0, grime=0.7, bump='cast', bstr=0.5)
CREAM = pmat('dialface', (0.82, 0.78, 0.66), 0.45, 0.0, grime=0.3, bump=None)

# =====================================================================================================================
# geometry helpers (all built in place; objects stay at the origin unless animated)
# =====================================================================================================================
def _obj(me, mat, bev=0.0, segs=2, anim='', name='p'):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(mat)
    o['anim'] = anim or ''; o['bev'] = (bev, segs)
    if bev > 0: _bevel(o, bev, segs)
    PARTS.append(o); return o
def _bevel(o, w, segs):
    md = o.modifiers.new('bv', 'BEVEL'); md.width = w; md.segments = segs; md.limit_method = 'ANGLE'; md.angle_limit = R(30)
def _fin(bm, mat, bev, segs, loc, rot, anim):
    if rot: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler([R(a) for a in rot]).to_matrix())
    bmesh.ops.translate(bm, vec=loc, verts=bm.verts)
    me = bpy.data.meshes.new('m'); bm.to_mesh(me); bm.free(); return _obj(me, mat, bev, segs, anim)

def box(w, d, h, loc, mat, bev=0.0, segs=2, rot=None, anim=''):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
    return _fin(bm, mat, bev, segs, loc, rot, anim)

AXR = {'Z': None, 'F': (90, 0, 0), 'B': (-90, 0, 0), 'X': (0, 90, 0), '-X': (0, -90, 0)}   # F = towards the front (-Y)
def lathe(prof, loc, mat, seg=24, axis='Z', bev=0.0, segs=2, rot=None, anim='', cap=True, loop=False):
    """prof: [(radius, height)] revolved about the local axis (Z up, F = pointing out of the front)"""
    bm = bmesh.new(); rings = []
    for r, z in prof:
        rings.append([bm.verts.new((0, 0, z))] if r < 1e-6 else [bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    pairs = list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if loop else [])
    if loop: cap = False
    for a, b in pairs:
        if len(a) == 1 and len(b) == 1: continue
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1: bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap and len(rings[0]) > 1: bm.faces.new(list(reversed(rings[0])))
    if cap and len(rings[-1]) > 1: bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if AXR[axis]: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler([R(a) for a in AXR[axis]]).to_matrix())
    return _fin(bm, mat, bev, segs, loc, rot, anim)

def cyl(r, h, loc, mat, seg=24, axis='Z', bev=0.0, segs=2, r2=None, rot=None, anim=''):
    return lathe([(r, -h / 2), (r if r2 is None else r2, h / 2)], loc, mat, seg, axis, bev, segs, rot, anim)

def sphere(r, loc, mat, seg=24, rings=12, scale=(1, 1, 1), anim='', z0=-1.0):
    prof = [(r * math.sin(math.acos(max(-1, min(1, t)))), r * t) for t in np.linspace(z0, 1, rings + 1)]
    o = lathe(prof, (0, 0, 0), mat, seg, anim=anim, cap=z0 > -1)
    for v in o.data.vertices: v.co = Vector((v.co.x * scale[0] + loc[0], v.co.y * scale[1] + loc[1], v.co.z * scale[2] + loc[2]))
    return o

def torus(Rr, r, loc, mat, axis='Z', segM=40, segm=10, rot=None, anim='', arc=1.0):
    bm = bmesh.new(); rings = []; n = segM if arc >= 1 else segM + 1
    for i in range(n):
        a = 2 * math.pi * arc * i / segM; c = Vector((math.cos(a), math.sin(a), 0))
        rings.append([bm.verts.new(c * (Rr + r * math.cos(2 * math.pi * k / segm)) + Vector((0, 0, r * math.sin(2 * math.pi * k / segm)))) for k in range(segm)])
    for i in range(n if arc >= 1 else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(segm): bm.faces.new((a[k], b[k], b[(k + 1) % segm], a[(k + 1) % segm]))
    if arc < 1: bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if AXR[axis]: bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Euler([R(a) for a in AXR[axis]]).to_matrix())
    return _fin(bm, mat, 0, 0, loc, rot, anim)

def prism(pts, depth, loc, mat, plane='XZ', bev=0.0, segs=2, rot=None, anim=''):
    """2D outline (u, v) extruded by depth. XZ: faces the front (extruded along Y); YZ: side profile (along X); XY: top"""
    bm = bmesh.new(); m = {'XZ': lambda u, v, t: (u, t, v), 'YZ': lambda u, v, t: (t, u, v), 'XY': lambda u, v, t: (u, v, t)}[plane]
    lo = [bm.verts.new(m(u, v, -depth / 2)) for u, v in pts]; hi = [bm.verts.new(m(u, v, depth / 2)) for u, v in pts]
    bm.faces.new(lo); bm.faces.new(list(reversed(hi)))
    for i in range(len(pts)):
        j = (i + 1) % len(pts); bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _fin(bm, mat, bev, segs, loc, rot, anim)

def tube(pts, r, mat, smooth=True, res=8, anim='', ring=8):
    cu = bpy.data.curves.new('c', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = max(1, ring // 4 - 1); cu.resolution_u = res; cu.use_fill_caps = True
    if smooth:
        sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
        for bp, p in zip(sp.bezier_points, pts): bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    else:
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        for pt, p in zip(sp.points, pts): pt.co = (*p, 1)
    tmp = bpy.data.objects.new('c', cu); sc.collection.objects.link(tmp); dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg)); bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.materials.clear(); o = _obj(me, mat, 0, 0, anim)
    for p in o.data.polygons: p.use_smooth = True
    return o

def helix(c, r, z0, z1, turns, wire, mat, axis_pts=None):
    pts = [(c[0] + r * math.cos(2 * math.pi * turns * t), c[1] + r * math.sin(2 * math.pi * turns * t), z0 + (z1 - z0) * t) for t in np.linspace(0, 1, int(turns * 12) + 2)]
    return tube(pts, wire, mat, smooth=False)

def cut(target, cutter):
    """boolean-subtract cutter from target (after its bevel: a crisp rim that a frame or bezel covers)"""
    PARTS.remove(cutter); CUTTERS.append(cutter); cutter.hide_render = True; cutter.display_type = 'WIRE'
    md = target.modifiers.new('cut', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = cutter; md.solver = 'EXACT'
    return target

def rivets(pts, mat, r=0.011, face='F'):
    """dome-head rivets / bolts sitting on a surface facing `face`"""
    for p in pts: sphere(r, (0, 0, 0), mat, 10, 3, z0=0.0) and _orient(PARTS[-1], p, face)
def _orient(o, p, face):
    rot = {'F': Euler((R(90), 0, 0)), 'B': Euler((R(-90), 0, 0)), 'X': Euler((0, R(90), 0)), '-X': Euler((0, R(-90), 0)), 'Z': Euler((0, 0, 0))}[face].to_matrix().to_4x4()
    o.data.transform(rot); o.data.transform(Matrix.Translation(p)); return True
def hexbolt(p, mat, r=0.016, face='F', h=0.012):
    cyl(r, h, (0, 0, 0), mat, 6, 'Z', bev=0.002); _orient(PARTS[-1], Vector(p), face)
def screw(p, mat, r=0.009, face='F'):
    sphere(r, (0, 0, 0), mat, 12, 3, scale=(1, 1, 0.5), z0=0.0); _orient(PARTS[-1], Vector(p), face)
    box(r * 1.6, r * 0.35, r * 0.6, (0, 0, 0), VOID); _orient(PARTS[-1], Vector(p) + Vector({'F': (0, -r * 0.4, 0), 'B': (0, r * 0.4, 0), 'X': (r * 0.4, 0, 0), '-X': (-r * 0.4, 0, 0), 'Z': (0, 0, r * 0.4)}[face]), 'Z')
def ring_pts(c, r, n, face='F', a0=0.0):
    out = []
    for i in range(n):
        a = a0 + 2 * math.pi * i / n; u, v = r * math.cos(a), r * math.sin(a)
        out.append(Vector((c[0] + u, c[1], c[2] + v)) if face in ('F', 'B') else Vector((c[0], c[1] + u, c[2] + v)) if face in ('X', '-X') else Vector((c[0] + u, c[1] + v, c[2])))
    return out
def line_pts(a, b, n): return [Vector(a).lerp(Vector(b), t) for t in np.linspace(0, 1, n)]

def sign(cx, cz, w, y, frame=None, tilt=0.0):
    """the label face: 3.2:1 plane with 0..1 UVs (the game draws the perk name on it), on a framed backing"""
    h = w / 3.2; bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    vs = [bm.verts.new((x, 0, z)) for x, z in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    f = bm.faces.new(vs)
    for l, t in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): l[uv].uv = t
    if f.normal.y > 0: f.normal_flip()
    o = _fin(bm, SIGN, 0, 0, (cx, y, cz), (tilt, 0, 0), ''); o['keepuv'] = 1
    if frame:
        box(w + 0.05, 0.03, h + 0.05, (cx, y + 0.016, cz), frame, bev=0.008, rot=(tilt, 0, 0))
        if not tilt:
            for sx in (-1, 1):
                for sz in (-1, 1): screw((cx + sx * (w / 2 + 0.012), y - 0.001, cz + sz * (h / 2 + 0.012)), STEEL, 0.006)
    return o

STENCIL = pmat('stencil', (0.018, 0.017, 0.016), 0.7, 0.0, wear=0.6, bare=(0.3, 0.3, 0.3), grime=0.3, bump=None, dust=0.2)
STENCIL_W = pmat('stencil_w', (0.75, 0.73, 0.68), 0.65, 0.0, wear=0.6, bare=(0.2, 0.2, 0.2), grime=0.3, bump=None, dust=0.2)
DECAL_Y = pmat('decal_yellow', (0.75, 0.52, 0.03), 0.5, 0.0, wear=0.5, grime=0.4, bump=None)
def text(s_, loc, size, mat, face='F', depth=0.0025):
    """stencilled / raised lettering as real geometry (Blender's built-in font), lying on a face"""
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s_; cu.size = size; cu.extrude = depth / 2; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    tmp = bpy.data.objects.new('t', cu); sc.collection.objects.link(tmp); dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg)); bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.materials.clear(); o = _obj(me, mat)
    rot = {'F': Euler((R(90), 0, 0)), 'X': Euler((R(90), 0, R(90))), '-X': Euler((R(90), 0, R(-90))), 'B': Euler((R(90), 0, R(180)))}[face]
    o.data.transform(rot.to_matrix().to_4x4()); o.data.transform(Matrix.Translation(loc)); return o
def warn(loc, size, face='F'):
    """yellow warning triangle with a black border and exclamation mark"""
    n = {'F': Vector((0, -1, 0)), 'X': Vector((1, 0, 0)), '-X': Vector((-1, 0, 0))}[face]; L = Vector(loc)
    tri = [(-size / 2, -size * 0.43), (size / 2, -size * 0.43), (0, size * 0.43)]
    for k, (mat, sc_) in enumerate(((STENCIL, 1.0), (DECAL_Y, 0.8))):
        o = prism([(u * sc_, v * sc_) for u, v in tri], 0.003, (0, 0, 0), mat)
        if face != 'F': o.data.transform(Matrix.Rotation(R(90 if face == 'X' else -90), 4, 'Z'))
        o.data.transform(Matrix.Translation(L + n * (0.0015 + k * 0.002)))
    text('!', L + n * 0.0055 - Vector((0, 0, size * 0.06)), size * 0.55, STENCIL, face, 0.002)
def cable(pts, r=0.011, clamps=()):
    """rubber cable with steel P-clips at the given points"""
    tube(pts, r, RUBBER)
    for c in clamps: box(r * 3.2, r * 3.2, r * 2.4, c, STEEL, bev=0.002)

def vial(x, y, z, h, r, cap=None, style=0):
    """glass vial (glow) with a cap; style 1 = round flask, 2 = cartridge/shell"""
    if style == 1: prof = [(0, 0), (r * 0.7, 0), (r * 1.15, h * 0.25), (r * 1.1, h * 0.5), (r * 0.45, h * 0.72), (r * 0.42, h * 0.95), (0, h * 0.95)]
    elif style == 2: prof = [(0, 0), (r, 0), (r, h * 0.7), (r * 0.8, h * 0.85), (r * 0.35, h), (0, h)]
    else: prof = [(0, 0), (r * 0.9, 0), (r, h * 0.04), (r, h * 0.7), (r * 0.6, h * 0.8), (r * 0.42, h * 0.84), (r * 0.42, h * 0.95), (0, h * 0.95)]
    lathe(prof, (x, y, z), GLOW, 16)
    if cap is not None:
        if style == 2: cyl(r * 1.08, h * 0.22, (x, y, z + h * 0.11), cap, 16, bev=0.002)   # brass case
        else: cyl(r * 0.5, h * 0.12, (x, y, z + h * 0.97), cap, 12, bev=0.002)

def display(cx, cz, w, h, yf, depth, body, rows, cols, frame, shelf, vr=0.03, vh=0.16, style=0, cap=None, round_=False, back=None):
    """recessed window cut into `body`: dark interior, backlight strip, shelves of vials, framed glass pane"""
    if round_: cutter = cyl(w / 2, depth * 2, (cx, yf, cz), VOID, 40, 'F')
    else: cutter = box(w, depth * 2, h, (cx, yf, cz), VOID)
    cut(body, cutter)
    yb = yf + depth                                   # back wall of the recess
    if round_: cyl(w / 2 + 0.002, 0.01, (cx, yb - 0.004, cz), back or DARK, 40, 'F')
    else: box(w + 0.004, 0.01, h + 0.004, (cx, yb - 0.004, cz), back or DARK)
    hh = h if not round_ else w * 0.8
    box(w * 0.86, 0.012, 0.012, (cx, yb - 0.02, cz + hh / 2 - 0.03), GLOW)            # backlight strip
    for rI in range(rows):
        z = cz - hh / 2 + 0.06 + rI * (hh - 0.08) / rows
        sw = w * (0.92 if not round_ else math.sqrt(max(0.05, 1 - ((z - cz) / (w / 2)) ** 2)) * 0.9)
        box(sw, depth * 0.8, 0.014, (cx, yf + depth * 0.5, z), shelf, bev=0.003)
        n = cols if not round_ else max(1, int(round(cols * sw / (w * 0.9))))
        for i in range(n):
            x = cx - sw / 2 + sw * (i + 0.5) / n
            vial(x, yf + depth * 0.5, z + 0.007, min(vh, (hh - 0.08) / rows - 0.03), vr, cap, style)
    if round_: torus(w / 2 + 0.01, 0.022, (cx, yf - 0.012, cz), frame, 'F', 48, 10)
    else:
        for (fw, fh, x, z) in ((w + 0.08, 0.04, cx, cz + h / 2 + 0.02), (w + 0.08, 0.04, cx, cz - h / 2 - 0.02), (0.04, h, cx - w / 2 - 0.02, cz), (0.04, h, cx + w / 2 + 0.02, cz)):
            box(fw, 0.03, fh, (x, yf - 0.012, z), frame, bev=0.006)
        for sx in (-1, 1):
            for sz in (-1, 1): screw((cx + sx * (w / 2 + 0.02), yf - 0.028, cz + sz * (h / 2 + 0.02)), STEEL, 0.007)
    if round_: cyl(w / 2, 0.004, (cx, yf - 0.006, cz), PANE, 40, 'F')
    else: box(w, 0.004, h, (cx, yf - 0.006, cz), PANE)

def coin_unit(x, z, yf, plate=CHROME):
    box(0.16, 0.03, 0.26, (x, yf - 0.012, z), plate, bev=0.008)
    box(0.018, 0.04, 0.06, (x, yf - 0.02, z + 0.07), VOID)
    for i, dz in enumerate((-0.02, -0.075)): cyl(0.02, 0.02, (x, yf - 0.03, z + dz), GLOW, 16, 'F')
    for sx in (-0.06, 0.06):
        for sz in (-0.11, 0.11): screw((x + sx, yf - 0.028, z + sz), STEEL, 0.006)

def tray(x, z, yf, w, mat):
    box(w, 0.06, 0.2, (x, yf - 0.02, z), mat, bev=0.012)
    box(w - 0.08, 0.06, 0.12, (x, yf - 0.04, z - 0.01), VOID)
    box(w - 0.06, 0.012, 0.05, (x, yf - 0.06, z + 0.04), mat, bev=0.003, rot=(-25, 0, 0))   # flap
    for sx in (-1, 1): screw((x + sx * (w / 2 - 0.022), yf - 0.051, z - 0.07), STEEL, 0.006)

def gauge(c, r, face, bezel, needle_a=40):
    ax = {'F': 'F', 'X': 'X', '-X': '-X'}[face]
    off = {'F': Vector((0, -1, 0)), 'X': Vector((1, 0, 0)), '-X': Vector((-1, 0, 0))}[face]
    c = Vector(c); cyl(r, 0.03, c + off * 0.015, bezel, 32, ax, bev=0.004)
    cyl(r * 0.86, 0.004, c + off * 0.031, CREAM, 32, ax)
    for i in range(9):   # tick marks along a 270 degree sweep
        a = R(-135 + i * 33.75); u, v = math.sin(a) * r * 0.7, math.cos(a) * r * 0.7
        p = c + off * 0.034 + (Vector((u, 0, v)) if face == 'F' else Vector((0, u * (1 if face == 'X' else -1), v)))
        box(r * 0.06 if face == 'F' else 0.004, 0.004 if face == 'F' else r * 0.06, r * 0.16, p, VOID, rot=(0, R(0), 0))
        if face == 'F': PARTS[-1].data.transform(Matrix.Translation(-p)); PARTS[-1].data.transform(Matrix.Rotation(a, 4, 'Y')); PARTS[-1].data.transform(Matrix.Translation(p))
    nd = box(r * 0.05, 0.004, r * 0.7, (0, 0, 0), VOID)
    nd.data.transform(Matrix.Translation((0, 0, r * 0.3))); nd.data.transform(Matrix.Rotation(R(needle_a), 4, 'Y'))
    if face != 'F': nd.data.transform(Matrix.Rotation(R(90 if face == 'X' else -90), 4, 'Z'))
    nd.data.transform(Matrix.Translation(c + off * 0.036))
    cyl(r * 0.1, 0.01, c + off * 0.036, bezel, 12, ax)
    torus(r * 0.93, r * 0.07, c + off * 0.03, bezel, ax, 32, 8)

def feet(mat, xs=(-0.5, 0.5), ys=(-0.34, 0.34)):
    for x in xs:
        for y in ys: cyl(0.045, 0.04, (x, y, 0.02), mat, 16, bev=0.006)

# =====================================================================================================================
# the eight machines
# =====================================================================================================================
def ironhide():
    """IRONHIDE: armoured bulwark. Oxblood plate cabinet, riveted gunmetal armour, caged blood-red serum, shield crest."""
    RED = pmat('paint_red', (0.19, 0.018, 0.014), 0.45, 0.15, wear=0.8, bare=(0.45, 0.45, 0.46), grime=0.7)
    GUN = pmat('gunmetal', (0.11, 0.115, 0.12), 0.42, 0.9, wear=0.4, bare=(0.55, 0.55, 0.57), grime=0.6, bump='cast')
    HAZ = pmat('hazard', (0.7, 0.5, 0.05), 0.55, 0.1, wear=0.8, grime=0.7, pattern=hazard(6.0))
    box(1.2, 0.9, 0.16, (0, 0, 0.08), HAZ, bev=0.02)
    box(1.21, 0.91, 0.02, (0, 0, 0.165), GLOW)
    body = box(1.04, 0.76, 2.0, (0, 0, 1.17), RED, bev=0.03, segs=3)
    display(0, 1.38, 0.56, 0.86, -0.38, 0.11, body, 3, 3, GUN, STEEL, vr=0.038, vh=0.2, style=1, cap=BRASS)
    for i in range(7): cyl(0.011, 0.92, (-0.24 + i * 0.08, -0.405, 1.38), STEEL, 10)                   # protective cage
    for z in (1.0, 1.38, 1.76): box(0.62, 0.025, 0.035, (0, -0.415, z), GUN, bev=0.005)
    # lower glacis plate, sloped, riveted
    prism([(-0.47, 0.18), (-0.39, 0.18), (-0.39, 0.86), (-0.42, 0.86)], 1.1, (0, 0, 0), GUN, 'YZ', bev=0.008)
    rivets([(x, -0.425, 0.8) for x in np.linspace(-0.5, 0.5, 11)] + [(x, -0.46, 0.3) for x in np.linspace(-0.5, 0.5, 11)], BRASS, 0.012)
    tray(0, 0.52, -0.43, 0.5, STEEL); coin_unit(0.37, 0.56, -0.44, STEEL)
    # side armour slabs + shoulder plates
    for sx in (-1, 1):
        box(0.05, 0.7, 1.6, (sx * 0.545, 0, 1.2), GUN, bev=0.012, segs=2)
        rivets([(sx * 0.571, y, z) for y in (-0.31, 0.31) for z in np.linspace(0.45, 1.95, 8)], BRASS, 0.011, 'X' if sx > 0 else '-X')
        for i in range(5): box(0.025, 0.5, 0.035, (sx * 0.575, 0.05, 0.55 + i * 0.07), VOID)   # side vents
    # riveted armour collar under the crown, and front panel seams with screws
    box(1.07, 0.79, 0.1, (0, 0, 2.1), GUN, bev=0.012)
    rivets([(x, -0.395, 2.1) for x in np.linspace(-0.48, 0.48, 13)], BRASS, 0.01)
    for z in (0.9, 1.88): box(1.0, 0.006, 0.006, (0, -0.381, z), VOID)
    for x in (-0.47, 0.47):
        for z in (0.95, 1.83): screw((x, -0.381, z), STEEL, 0.008)
    # armour meter tube left of the window
    for z in (0.98, 1.78): cyl(0.04, 0.05, (-0.42, -0.41, z), STEEL, 16, bev=0.006)
    cyl(0.026, 0.75, (-0.42, -0.41, 1.38), GLOW, 16)
    for z in np.linspace(1.05, 1.7, 6): box(0.03, 0.01, 0.006, (-0.375, -0.385, z), VOID)
    # crown with sign
    box(1.12, 0.84, 0.36, (0, 0, 2.36), GUN, bev=0.03, segs=2)
    sign(0, 2.36, 0.94, -0.425, frame=STEEL)
    for x in (-0.53, 0.53):
        for z in (2.22, 2.5): hexbolt((x, -0.42, z), BRASS, 0.016)
    # shield crest on top: steel rim shield, red field, glowing cross
    out = [(-0.2, 0.17), (0.2, 0.17), (0.2, -0.02), (0.15, -0.13), (0.07, -0.2), (0, -0.23), (-0.07, -0.2), (-0.15, -0.13), (-0.2, -0.02)]
    prism(out, 0.06, (0, -0.06, 2.78), GUN, bev=0.01)
    prism([(u * 0.82, v * 0.82 + 0.005) for u, v in out], 0.03, (0, -0.1, 2.78), RED, bev=0.006)
    for dz in (0.07, 0.0, -0.07): prism([(-0.11, 0.03 + dz), (0, -0.015 + dz), (0.11, 0.03 + dz), (0.11, 0.0 + dz), (0, -0.045 + dz), (-0.11, 0.0 + dz)], 0.02, (0, -0.122, 2.78), GLOW)   # armour chevrons
    box(0.12, 0.12, 0.06, (0, 0, 2.57), GUN, bev=0.01)
    # rear: two vertical pipes into the crown
    for x in (-0.3, 0.3): tube([(x, 0.39, 0.2), (x, 0.44, 0.4), (x, 0.44, 2.1), (x, 0.36, 2.3)], 0.03, STEEL)

def quickhands():
    """QUICKHANDS: speedloader. Racing-green capsule, revolving six-shot drum window, stopwatch crown, side mag racks."""
    GRN = pmat('paint_green', (0.012, 0.14, 0.05), 0.24, 0.2, wear=0.45, bare=(0.6, 0.6, 0.62), grime=0.4)
    BLK = pmat('enamel_black', (0.02, 0.02, 0.022), 0.3, 0.2, wear=0.3, grime=0.3)
    box(1.16, 0.86, 0.12, (0, 0, 0.06), BLK, bev=0.03, segs=3); box(1.17, 0.87, 0.02, (0, 0, 0.125), CHROME, bev=0.006)
    body = box(1.0, 0.74, 1.95, (0, 0, 1.11), GRN, bev=0.14, segs=6)
    for z in (0.5, 0.56, 1.84): box(1.012, 0.752, 0.025, (0, 0, z), CHROME, bev=0.01, segs=2)            # wrap bands
    # revolving drum: porthole cut into the cabinet; a six-chamber cylinder with glowing rounds that turns
    cut(body, cyl(0.31, 0.3, (0, -0.37, 1.2), VOID, 48, 'F'))
    cyl(0.312, 0.01, (0, -0.25, 1.2), DARK, 48, 'F')
    A = 'anim_spin_y_90'; PIV[A] = (0, -0.31, 1.2)
    lathe([(0.27, 0), (0.28, 0.01), (0.28, 0.13), (0.27, 0.14)], (0, -0.24, 1.2), STEEL, 48, 'F', anim=A)
    cyl(0.07, 0.17, (0, -0.32, 1.2), CHROME, 24, 'F', bev=0.006, anim=A)
    for i in range(6):
        a = 2 * math.pi * i / 6; x, z = math.cos(a) * 0.17, 1.2 + math.sin(a) * 0.17
        cyl(0.072, 0.012, (x, -0.385, z), BRASS, 24, 'F', bev=0.003, anim=A)       # case rim
        cyl(0.052, 0.014, (x, -0.392, z), GLOW, 20, 'F', anim=A)                     # glowing primer face
        a2 = a + math.pi / 6; box(0.03, 0.02, 0.07, (math.cos(a2) * 0.25, -0.385, 1.2 + math.sin(a2) * 0.25), STEEL, rot=(0, -math.degrees(a2) + 90, 0), anim=A)
    torus(0.32, 0.03, (0, -0.39, 1.2), CHROME, 'F', 64, 12)
    cyl(0.31, 0.004, (0, -0.41, 1.2), PANE, 48, 'F')
    # shell rack: five standing shells in a slim window under the drum
    display(0, 0.72, 0.6, 0.2, -0.37, 0.09, body, 1, 5, CHROME, BLK, vr=0.025, vh=0.13, style=2, cap=BRASS)
    tray(-0.12, 0.3, -0.37, 0.42, CHROME); coin_unit(0.32, 0.3, -0.37)
    # side magazine racks
    for sx in (-1, 1):
        box(0.03, 0.06, 1.2, (sx * 0.515, -0.18, 1.15), CHROME, bev=0.008); box(0.03, 0.06, 1.2, (sx * 0.515, 0.18, 1.15), CHROME, bev=0.008)
        for i in range(4):
            z = 0.7 + i * 0.28
            prism([(-0.13, -0.11), (0.13, -0.11), (0.14, 0.11), (-0.1, 0.11)], 0.05, (sx * 0.545, 0, z), BLK, 'YZ', bev=0.006)
            for k in range(4): box(0.054, 0.2, 0.008, (sx * 0.545, 0, z - 0.06 + k * 0.035), CHROME)
            cyl(0.016, 0.03, (sx * 0.545, -0.12, z + 0.1), BRASS, 12, 'X')
    # stopwatch crown: chrome case, cream dial, ticking second hand, winding stem and pushers
    box(0.7, 0.36, 0.1, (0, 0, 2.13), CHROME, bev=0.02)
    sign(0, 2.29, 0.78, -0.2, frame=BLK)
    box(0.84, 0.36, 0.3, (0, 0, 2.29), BLK, bev=0.03)
    lathe([(0, -0.07), (0.3, -0.07), (0.33, -0.04), (0.33, 0.04), (0.3, 0.07), (0, 0.07)], (0, 0.03, 2.78), CHROME, 64, 'F', bev=0.0)
    cyl(0.28, 0.01, (0, -0.045, 2.78), CREAM, 64, 'F')
    for i in range(12):
        a = 2 * math.pi * i / 12; box(0.012, 0.006, 0.05 if i % 3 == 0 else 0.03, (math.sin(a) * 0.235, -0.052, 2.78 + math.cos(a) * 0.235), VOID, rot=(0, -math.degrees(a), 0))
    box(0.014, 0.006, 0.17, (0.0, -0.056, 2.78 + 0.07), VOID, rot=(0, -30, 0))                    # minute hand
    S = 'anim_spin_y_250'; PIV[S] = (0, -0.062, 2.78)
    box(0.008, 0.006, 0.24, (0, -0.062, 2.78 + 0.08), GLOW, anim=S)                               # glowing sweep hand
    cyl(0.018, 0.012, (0, -0.064, 2.78), CHROME, 16, 'F')
    torus(0.31, 0.02, (0, -0.06, 2.78), CHROME, 'F', 64, 10)
    cyl(0.29, 0.004, (0, -0.07, 2.78), PANE, 48, 'F')
    cyl(0.03, 0.06, (0, 0.03, 3.13), CHROME, 16); cyl(0.05, 0.05, (0, 0.03, 3.18), CHROME, 24, bev=0.006); torus(0.05, 0.012, (0, 0.03, 3.235), CHROME)
    for sx in (-1, 1): cyl(0.025, 0.07, (sx * 0.24, 0.03, 3.03), CHROME, 16, rot=(0, sx * 40, 0)); cyl(0.034, 0.03, (sx * 0.265, 0.03, 3.06), CHROME, 16, rot=(0, sx * 40, 0), bev=0.004)
    box(0.12, 0.2, 0.22, (0, 0.03, 2.5), BLK, bev=0.02)

def hammerfall():
    """HAMMERFALL: drop forge. Safety-orange press columns on an anvil base, a pneumatic hammer pumping on top."""
    ORG = pmat('paint_orange', (0.62, 0.22, 0.012), 0.48, 0.15, wear=0.8, bare=(0.35, 0.35, 0.36), grime=0.8)
    BLK = pmat('black_steel', (0.035, 0.035, 0.038), 0.5, 0.75, wear=0.45, bare=(0.5, 0.5, 0.5), grime=0.6, bump='cast')
    HAZ = pmat('hazard', (0.7, 0.5, 0.05), 0.55, 0.1, wear=0.8, grime=0.8, pattern=hazard(7.0))
    # anvil base
    prism([(-0.45, 0), (0.45, 0), (0.45, 0.06), (0.4, 0.12), (0.4, 0.3), (0.43, 0.36), (-0.43, 0.36), (-0.4, 0.3), (-0.4, 0.12), (-0.45, 0.06)], 1.2, (0, 0, 0), BLK, 'YZ', bev=0.01)
    box(1.205, 0.82, 0.06, (0, 0, 0.21), HAZ, bev=0.005)
    # press columns with cooling fins and piston rods
    for sx in (-1, 1):
        col = box(0.26, 0.6, 1.95, (sx * 0.47, 0, 1.33), ORG, bev=0.025, segs=3)
        for i in range(10): box(0.29, 0.5, 0.02, (sx * 0.47, 0.03, 0.55 + i * 0.09), BLK, bev=0.004)
        for z in (0.45, 1.5, 2.2): box(0.1, 0.08, 0.06, (sx * 0.545, -0.33, z), BLK, bev=0.008)
        cyl(0.028, 1.75, (sx * 0.545, -0.36, 1.33), CHROME, 20)
        cyl(0.045, 0.45, (sx * 0.545, -0.36, 0.72), BLK, 20, bev=0.006)
        rivets([(sx * (0.47 + 0.135), -0.27, z) for z in np.linspace(0.45, 2.2, 8)], BLK, 0.011, 'X' if sx > 0 else '-X')
    # middle housing between the columns with the vial window
    mid = box(0.68, 0.5, 1.95, (0, 0.04, 1.33), BLK, bev=0.015)
    display(0, 1.35, 0.5, 0.78, -0.21, 0.1, mid, 3, 3, ORG, CHROME, vr=0.032, vh=0.17, cap=BLK)
    tray(0, 0.62, -0.21, 0.4, CHROME); coin_unit(0.45, 0.95, -0.3, CHROME)
    gauge((0.43, -0.3, 2.0), 0.075, 'F', BRASS, 70)
    gauge((-0.43, -0.3, 2.0), 0.075, 'F', BRASS, -20)
    # crosshead beam with the sign, hazard beacons
    box(1.2, 0.72, 0.36, (0, 0, 2.48), ORG, bev=0.03, segs=3)
    box(1.21, 0.73, 0.05, (0, 0, 2.31), HAZ, bev=0.006)
    sign(0, 2.5, 0.9, -0.365, frame=BLK)
    for sx in (-1, 1):
        cyl(0.06, 0.03, (sx * 0.5, 0.2, 2.68), BLK, 20); sphere(0.055, (sx * 0.5, 0.2, 2.7), GLOW, 16, 8, z0=0.0)
        for a in range(4): box(0.008, 0.008, 0.07, (sx * 0.5 + 0.055 * math.cos(a * math.pi / 2), 0.2 + 0.055 * math.sin(a * math.pi / 2), 2.73), BLK)
        torus(0.058, 0.006, (sx * 0.5, 0.2, 2.765), BLK, 'Z', 20, 6)
    # pneumatic hammer: cylinder housing, chrome ram, hammer head pumping on a strike plate
    box(0.36, 0.36, 0.04, (0, -0.02, 2.68), BLK, bev=0.008)
    cyl(0.13, 0.42, (0, -0.02, 3.12), ORG, 32, bev=0.012)
    for z in (2.95, 3.12, 3.29): torus(0.135, 0.014, (0, -0.02, z), BLK)
    cyl(0.16, 0.05, (0, -0.02, 3.35), BLK, 32, bev=0.01)
    B = 'anim_bob_z_6_90'
    cyl(0.035, 0.22, (0, -0.02, 2.86), CHROME, 20, anim=B)
    box(0.34, 0.22, 0.14, (0, -0.02, 2.77), BLK, bev=0.02, segs=3, anim=B)
    box(0.36, 0.06, 0.03, (0, -0.135, 2.77), GLOW, anim=B)
    # copper air lines and exhaust stacks
    for sx in (-1, 1):
        tube([(sx * 0.12, -0.02, 3.25), (sx * 0.32, 0.1, 3.25), (sx * 0.45, 0.2, 2.9), (sx * 0.47, 0.32, 2.68)], 0.022, COPPER)
        cyl(0.05, 0.5, (sx * 0.3, 0.3, 2.9), BLK, 20, bev=0.006); cyl(0.065, 0.05, (sx * 0.3, 0.3, 3.15), BLK, 20, bev=0.008)
    tube([(0.47, 0.32, 0.4), (0.62 - 0.05, 0.36, 0.8), (0.58, 0.36, 1.8), (0.5, 0.3, 2.3)], 0.02, COPPER)

def secondwind():
    """SECOND WIND: field resuscitator. White enamel clinic cabinet on casters, oxygen tanks, pumping bellows dome, ECG."""
    WHT = pmat('enamel_white', (0.72, 0.74, 0.74), 0.32, 0.05, wear=0.5, bare=(0.08, 0.08, 0.09), grime=0.55)
    BLU = pmat('paint_blue', (0.02, 0.09, 0.32), 0.3, 0.1, wear=0.5, bare=(0.6, 0.6, 0.62), grime=0.4)
    # chassis on casters
    box(1.1, 0.8, 0.06, (0, 0, 0.2), CHROME, bev=0.01)
    for x in (-0.45, 0.45):
        for y in (-0.3, 0.3):
            cyl(0.02, 0.06, (x, y, 0.15), CHROME, 12); box(0.05, 0.09, 0.07, (x, y, 0.1), CHROME, bev=0.008); cyl(0.065, 0.04, (x, y, 0.07), RUBBER, 24, 'X', bev=0.01)
    body = box(0.82, 0.72, 1.86, (0, 0, 1.16), WHT, bev=0.08, segs=4)
    box(0.832, 0.732, 0.12, (0, 0, 0.95), BLU, bev=0.03, segs=2)
    display(0, 1.48, 0.46, 0.62, -0.36, 0.1, body, 2, 3, CHROME, CHROME, vr=0.034, vh=0.2, style=1, cap=BLU)
    # ECG monitor
    box(0.26, 0.05, 0.18, (-0.12, -0.37, 0.72), DARK, bev=0.015)
    pts = [(-0.11, 0), (-0.05, 0), (-0.035, 0.04), (-0.02, -0.06), (0.0, 0.07), (0.015, 0), (0.11, 0)]
    for (a, b) in zip(pts, pts[1:]): tube([(-0.12 + a[0], -0.397, 0.72 + a[1]), (-0.12 + b[0], -0.397, 0.72 + b[1])], 0.004, GLOW, smooth=False, ring=4)
    tray(0, 0.45, -0.36, 0.44, CHROME); coin_unit(0.2, 0.72, -0.36)
    # oxygen tanks either side on brackets, valves, gauges, hoses into the cabinet
    for sx in (-1, 1):
        x = sx * 0.5; y = 0.05
        lathe([(0, 0.23), (0.09, 0.23), (0.1, 0.28), (0.1, 1.33), (0.08, 1.41), (0.035, 1.45), (0, 1.45)], (x, y, 0), WHT if sx < 0 else BLU, 32)
        cyl(0.103, 0.1, (x, y, 1.22), BLU if sx < 0 else WHT, 32)
        for z in (0.5, 1.05):
            torus(0.104, 0.012, (x, y, z), CHROME, 'Z', 32, 6); box(0.08, 0.05, 0.03, (sx * 0.42, y, z), CHROME, bev=0.006)
        cyl(0.028, 0.08, (x, y, 1.48), BRASS, 16); cyl(0.02, 0.05, (x + sx * 0.04, y, 1.5), BRASS, 12, 'X'); cyl(0.04, 0.012, (x, y, 1.53), CHROME, 16, bev=0.003)
        gauge((x, y - 0.03, 1.58), 0.04, 'F', CHROME, 30 * sx)
        tube([(x + sx * 0.06, y, 1.5), (x + sx * 0.08, y - 0.08, 1.68), (sx * 0.45, -0.05, 1.9), (sx * 0.4, -0.1, 1.95)], 0.013, RUBBER)
    # defib paddles hung at the front corners with coiled leads
    for sx in (-1, 1):
        x = sx * 0.5
        box(0.12, 0.03, 0.2, (x, -0.25, 1.62), DARK, bev=0.01); box(0.05, 0.035, 0.12, (x, -0.27, 1.78), RUBBER, bev=0.01)
        box(0.13, 0.01, 0.04, (x, -0.235, 1.515), CHROME); box(0.1, 0.03, 0.03, (sx * 0.44, -0.25, 1.74), CHROME, bev=0.005)
        helix((x, -0.25), 0.022, 1.02, 1.51, 7, 0.006, RUBBER)
    # crown: the sign, cross roundels (in blue), the bellows dome
    box(0.86, 0.76, 0.3, (0, 0, 2.2), BLU, bev=0.06, segs=3)
    sign(0, 2.2, 0.74, -0.385, frame=CHROME)
    cyl(0.2, 0.03, (0.0, -0.03, 2.37), CHROME, 40, bev=0.006)
    lathe([(0.15, 0.0), (0.15, 0.02)] + [(0.128 if k % 2 else 0.15, 0.02 + k * 0.02) for k in range(1, 10)] + [(0.15, 0.2), (0.0, 0.2)], (0, -0.03, 2.38), RUBBER, 32)
    B = 'anim_bob_z_3_50'
    cyl(0.155, 0.03, (0, -0.03, 2.6), CHROME, 32, bev=0.006, anim=B); cyl(0.03, 0.04, (0, -0.03, 2.63), CHROME, 12, anim=B)
    sphere(0.2, (0, -0.03, 2.385), PANE, 32, 12, scale=(1, 1, 1.45), z0=0.0)
    torus(0.2, 0.014, (0, -0.03, 2.385), CHROME, 'Z', 48, 8)
    for sx in (-1, 1):
        cyl(0.12, 0.025, (sx * 0.31, -0.33, 2.55), WHT, 32, 'F', bev=0.006); torus(0.12, 0.012, (sx * 0.31, -0.345, 2.55), BLU, 'F', 32, 8)
        prism([(-0.022, 0.075), (0.022, 0.075), (0.022, 0.022), (0.075, 0.022), (0.075, -0.022), (0.022, -0.022), (0.022, -0.075), (-0.022, -0.075), (-0.022, -0.022), (-0.075, -0.022), (-0.075, 0.022), (-0.022, 0.022)], 0.02, (sx * 0.31, -0.35, 2.55), GLOW)
        box(0.04, 0.06, 0.12, (sx * 0.31, -0.3, 2.4), WHT, bev=0.01)

def deadeye():
    """STEADY EYE: rangefinder. Cream and brass art-deco cabinet, iris porthole with a reticle, a sweeping brass scope."""
    CRM = pmat('enamel_cream', (0.62, 0.56, 0.42), 0.36, 0.05, wear=0.45, bare=(0.55, 0.5, 0.4), grime=0.5)
    LTH = pmat('leather', (0.028, 0.022, 0.02), 0.62, 0.0, grime=0.3, bump='stipple', bstr=1.4)
    # stepped deco plinth and body
    box(1.2, 0.88, 0.1, (0, 0, 0.05), LTH, bev=0.015); box(1.12, 0.82, 0.08, (0, 0, 0.14), BRASS, bev=0.012)
    body = box(1.02, 0.74, 1.62, (0, 0, 0.99), CRM, bev=0.035, segs=3)
    box(0.9, 0.66, 0.42, (0, 0, 2.0), CRM, bev=0.03, segs=3)
    for sx in (-1, 1):   # brass fluting down the front corners
        for k in range(3): cyl(0.014, 1.55, (sx * (0.47 - k * 0.032), -0.375, 0.99), BRASS, 12)
        gauge((sx * 0.515, -0.08, 1.45), 0.1, 'X' if sx > 0 else '-X', BRASS, 20 * sx)
        for z in (0.9, 1.1): cyl(0.03, 0.03, (sx * 0.525, 0.18, z), BRASS, 24, 'X' if sx > 0 else '-X', bev=0.004)
    box(0.84, 0.03, 0.5, (0, -0.375, 0.48), LTH, bev=0.01)
    rivets([(x, -0.392, z) for x in (-0.39, 0.39) for z in np.linspace(0.27, 0.69, 5)] + [(x, -0.392, z) for z in (0.25, 0.71) for x in np.linspace(-0.3, 0.3, 6)], BRASS, 0.009)
    tray(0, 0.5, -0.39, 0.46, BRASS); coin_unit(0.3, 0.85, -0.37, BRASS)
    # iris porthole: round vial window, stepped brass bezel, aperture blades, crosshair
    display(0, 1.28, 0.56, 0.56, -0.37, 0.12, body, 3, 3, BRASS, BRASS, vr=0.03, vh=0.13, round_=True, cap=BRASS, style=0)
    lathe([(0.3, 0), (0.36, 0), (0.36, 0.02), (0.33, 0.04), (0.3, 0.04)], (0, -0.375, 1.28), BRASS, 64, 'F', loop=True)
    for i in range(10):   # iris aperture blades around the rim of the window
        o = prism([(0.2, -0.03), (0.285, -0.03), (0.285, 0.13), (0.175, 0.075)], 0.006, (0, 0, 0), DARK)
        o.data.transform(Matrix.Rotation(2 * math.pi * i / 10, 4, 'Y')); o.data.transform(Matrix.Translation((0, -0.392, 1.28)))
    for (w, h) in ((0.46, 0.006), (0.006, 0.46)): box(w, 0.004, h, (0, -0.401, 1.28), GLOW)
    torus(0.07, 0.004, (0, -0.401, 1.28), GLOW, 'F', 32, 4)
    for i in range(16):
        o = box(0.004, 0.004, 0.02 if i % 4 else 0.035, (0, 0, 0.2), GLOW)
        o.data.transform(Matrix.Rotation(2 * math.pi * i / 16, 4, 'Y')); o.data.transform(Matrix.Translation((0, -0.401, 1.28)))
    # crown band with the sign
    box(1.04, 0.78, 0.06, (0, 0, 1.83), BRASS, bev=0.01)
    sign(0, 2.02, 0.8, -0.335, frame=BRASS)
    box(0.96, 0.7, 0.04, (0, 0, 2.23), BRASS, bev=0.008)
    # scope on a turntable yoke, sweeping slowly
    A = 'anim_spin_z_25'; PIV[A] = (0, 0, 2.3)
    cyl(0.2, 0.05, (0, 0, 2.27), LTH, 40, bev=0.01)
    cyl(0.16, 0.04, (0, 0, 2.32), BRASS, 40, bev=0.008, anim=A)
    for sx in (-1, 1): prism([(-0.07, 0), (0.07, 0), (0.045, 0.32), (-0.045, 0.32)], 0.03, (sx * 0.175, 0, 2.34), BRASS, 'YZ', bev=0.006, anim=A)
    T = (0, 0, 2.66); tilt = 8
    def sc_(prof, y0, mat, seg=40):
        o = lathe(prof, (0, 0, 0), mat, seg, 'F', anim=A); o.data.transform(Matrix.Translation((0, y0, 0))); o.data.transform(Matrix.Scale(1.3, 4)); o.data.transform(Matrix.Rotation(R(tilt), 4, 'X')); o.data.transform(Matrix.Translation(T)); return o
    sc_([(0.0, -0.32), (0.07, -0.32), (0.075, -0.3), (0.075, 0.2), (0.11, 0.3), (0.13, 0.36), (0.13, 0.4), (0.0, 0.4)], 0, LTH)
    sc_([(0.095, 0.0), (0.095, 0.03)], 0.0, BRASS); sc_([(0.08, 0.0), (0.08, 0.03)], -0.2, BRASS); sc_([(0.135, 0.0), (0.135, 0.03)], -0.36, BRASS)
    sc_([(0.0, -0.3), (0.06, -0.3), (0.075, -0.36), (0.075, -0.42), (0.0, -0.42)], 0.0, BRASS)
    sc_([(0.0, 0.0), (0.115, 0.0), (0.115, 0.004), (0.0, 0.004)], -0.405, GLOW)        # objective lens glow (front)
    cyl(0.038, 0.07, (0, -0.02, 2.785), BRASS, 16, bev=0.004, anim=A); cyl(0.045, 0.035, (0, -0.02, 2.83), BRASS, 24, bev=0.004, anim=A)
    cyl(0.038, 0.07, (0.13, -0.02, 2.66), BRASS, 16, 'X', bev=0.004, anim=A)
    for sx in (-1, 1): cyl(0.04, 0.025, (sx * 0.16, 0, 2.66), BRASS, 16, 'X', anim=A)
    cyl(0.02, 0.36, (0, 0, 2.66), BRASS, 12, 'X', anim=A)

def longstride():
    """LONGSTRIDE: streamliner. Gloss chrome-yellow teardrop body with black speed lines, headlamp nose, turbine intake."""
    YEL = pmat('paint_yellow', (0.8, 0.5, 0.0), 0.2, 0.15, wear=0.35, bare=(0.6, 0.6, 0.62), grime=0.35, pattern=speedlines((0.8, 0.5, 0.0), (0.015, 0.015, 0.016), 5.0))
    BLK = pmat('gloss_black', (0.015, 0.015, 0.016), 0.18, 0.2, wear=0.3, grime=0.3)
    box(1.16, 0.86, 0.1, (0, 0, 0.05), BLK, bev=0.03, segs=3)
    # teardrop side profile, extruded across the width
    prof = [(-0.4, 0.1), (0.4, 0.1), (0.4, 1.4)]
    for t in np.linspace(0, 1, 9)[1:]:   # swept back, rounding over to the nose
        a = t * math.pi * 0.95; prof.append((0.4 - 0.05 * t - 0.55 * (1 - math.cos(a)) / 2 + 0.0, 1.4 + 1.1 * math.sin(a * 0.55) / math.sin(math.pi * 0.95 * 0.55)))
    prof += [(-0.38, 2.47), (-0.44, 2.36), (-0.43, 2.24), (-0.4, 2.16)]
    body = prism(prof, 1.0, (0, 0, 0), YEL, 'YZ', bev=0.07, segs=5)
    for sx in (-1, 1):   # chrome speed bands wrapping the sides, swept back fins
        for k, z in enumerate((0.34, 0.42, 0.5)): box(0.012, 0.8 - k * 0.1, 0.018, (sx * 0.505, 0.0 + k * 0.05, z), CHROME, bev=0.004)
        prism([(0.05, 0.3), (0.42, 0.4), (0.46, 1.5), (0.3, 1.3), (0.15, 0.6)], 0.035, (sx * 0.52, 0, 0), BLK, 'YZ', bev=0.008)
        tube([(sx * 0.541, 0.05, 0.3), (sx * 0.541, 0.15, 0.6), (sx * 0.541, 0.3, 1.3)], 0.007, GLOW, smooth=False)
    # tall slim window
    display(0, 1.45, 0.42, 0.72, -0.4, 0.1, body, 3, 2, CHROME, CHROME, vr=0.034, vh=0.17, style=1, cap=BLK)
    # turbine intake: a chrome bell with a fan that spins up when powered
    cut(body, cyl(0.2, 0.3, (0, -0.4, 0.72), VOID, 40, 'F'))
    cyl(0.205, 0.01, (0, -0.27, 0.72), DARK, 40, 'F')
    lathe([(0.24, 0.0), (0.2, 0.06), (0.19, 0.1), (0.205, 0.1), (0.25, 0.03), (0.26, 0.0)], (0, -0.42, 0.72), CHROME, 48, 'B', loop=True)
    A = 'anim_spin_y_600'; PIV[A] = (0, -0.34, 0.72)
    cyl(0.05, 0.12, (0, -0.33, 0.72), CHROME, 24, 'F', anim=A); sphere(0.05, (0, -0.39, 0.72), CHROME, 16, 6, anim=A)
    for i in range(9):
        a = 360 * i / 9; box(0.15, 0.006, 0.05, (0, 0, 0), DARK, anim=A)
        o = PARTS[-1]; o.data.transform(Matrix.Rotation(R(30), 4, 'X')); o.data.transform(Matrix.Translation((0.1, 0, 0))); o.data.transform(Matrix.Rotation(R(a), 4, 'Y')); o.data.transform(Matrix.Translation((0, -0.34, 0.72)))
    tray(0, 0.3, -0.41, 0.46, CHROME); coin_unit(0.34, 0.72, -0.4)
    # winged emblem on the nose, the sign under it, headlamp
    sign(0, 2.0, 0.74, -0.405, frame=BLK)
    # front trim: chrome edge beading, a band between window and intake, a speedometer
    for sx in (-1, 1): cyl(0.012, 1.95, (sx * 0.47, -0.402, 1.14), CHROME, 12)
    box(0.9, 0.012, 0.02, (0, -0.404, 1.0), CHROME, bev=0.004)
    gauge((-0.34, -0.4, 0.72), 0.07, 'F', CHROME, 75)
    rivets([(sx * 0.44, -0.4, z) for sx in (-1, 1) for z in np.linspace(0.25, 1.95, 9)], CHROME, 0.008)
    for sx in (-1, 1):
        prism([(0, 0), (sx * 0.3, 0.06), (sx * 0.36, 0.11), (sx * 0.2, 0.08), (sx * 0.28, 0.13), (sx * 0.12, 0.1), (sx * 0.16, 0.14), (0, 0.08)][::sx], 0.02, (0, -0.44, 2.2), CHROME, bev=0.003)
    cyl(0.06, 0.03, (0, -0.445, 2.25), BLK, 24, 'F', bev=0.006); cyl(0.045, 0.01, (0, -0.46, 2.25), GLOW, 24, 'F')
    lathe([(0.0, 0.0), (0.1, 0.0), (0.11, 0.04), (0.1, 0.06), (0.0, 0.06)], (0, -0.16, 2.57), CHROME, 32, 'F')
    cyl(0.085, 0.01, (0, -0.225, 2.57), GLOW, 32, 'F')
    torus(0.1, 0.01, (0, -0.226, 2.57), CHROME, 'F', 32, 6)

def blastproof():
    """BLASTPROOF: blast vault. Squat purple armour box, round vault door with a turning wheel, banded containment sphere."""
    PUR = pmat('paint_purple', (0.07, 0.035, 0.11), 0.45, 0.25, wear=0.6, bare=(0.45, 0.45, 0.47), grime=0.6, bump='cast', bstr=0.6)
    BLK = pmat('black_steel', (0.03, 0.03, 0.034), 0.45, 0.8, wear=0.4, grime=0.6, bump='cast')
    HAZ = pmat('hazard', (0.7, 0.5, 0.05), 0.55, 0.1, wear=0.8, grime=0.7, pattern=hazard(8.0))
    box(1.2, 0.9, 0.14, (0, 0, 0.07), HAZ, bev=0.02)
    body = box(1.14, 0.84, 1.66, (0, 0, 0.97), PUR, bev=0.1, segs=4)
    for sx in (-1, 1):   # bolted side blast plates
        box(0.04, 0.6, 1.2, (sx * 0.575, 0, 0.97), BLK, bev=0.012)
        for y in (-0.26, 0.26):
            for z in np.linspace(0.45, 1.5, 5): hexbolt((sx * 0.6, y, z), BRASS, 0.016, 'X' if sx > 0 else '-X')
    # vault door: stepped round door, hinges, locking bolts, porthole with vials, spoked wheel that turns
    lathe([(0.17, 0.0), (0.44, 0.0), (0.44, 0.04), (0.41, 0.06), (0.38, 0.06), (0.36, 0.08), (0.2, 0.08), (0.17, 0.06)], (0, -0.41, 1.04), BLK, 64, 'F', loop=True)
    cut(body, cyl(0.17, 0.3, (0, -0.42, 1.04), VOID, 40, 'F'))
    cyl(0.172, 0.01, (0, -0.31, 1.04), DARK, 40, 'F'); box(0.24, 0.012, 0.012, (0, -0.32, 1.13), GLOW)
    for k in range(2):
        z = 0.95 + k * 0.12; box(0.26, 0.08, 0.012, (0, -0.36, z), CHROME)
        for i in range(3): vial(-0.07 + i * 0.07, -0.36, z + 0.006, 0.1, 0.022, BRASS, 1)
    torus(0.19, 0.025, (0, -0.495, 1.04), CHROME, 'F', 48, 10); cyl(0.17, 0.004, (0, -0.49, 1.04), PANE, 40, 'F')
    W = 'anim_spin_y_30'; PIV[W] = (0, -0.53, 1.04)
    torus(0.3, 0.022, (0, -0.53, 1.04), CHROME, 'F', 64, 10, anim=W)
    for i in range(4):
        a = R(45 + 90 * i); cyl(0.014, 0.11, (math.cos(a) * 0.245, -0.52, 1.04 + math.sin(a) * 0.245), CHROME, 10, 'X', rot=(0, -math.degrees(a), 0), anim=W)
        sphere(0.026, (math.cos(a) * 0.3, -0.53, 1.04 + math.sin(a) * 0.3), BLK, 12, 6, anim=W)
    for z in (0.8, 1.28):
        cyl(0.05, 0.12, (-0.46, -0.44, z), BLK, 24, bev=0.008); cyl(0.018, 0.16, (-0.46, -0.44, z), CHROME, 12)
        box(0.12, 0.05, 0.08, (-0.38, -0.445, z), BLK, bev=0.008)
    for a in (-30, 0, 30):
        cyl(0.025, 0.16, (0.44 * math.cos(R(a)) + 0.02, -0.44, 1.04 + 0.44 * math.sin(R(a))), CHROME, 12, 'X')
    rivets(ring_pts((0, -0.47, 1.04), 0.4, 20, 'F', R(9)), BRASS, 0.012)
    tray(0, 0.36, -0.43, 0.44, BLK); coin_unit(0.44, 0.4, -0.43, CHROME)
    # sign band above the door
    sign(0, 1.66, 0.72, -0.43, frame=BLK)
    # containment sphere in a cradle, glowing equator, straps, relief valves
    box(0.7, 0.6, 0.08, (0, 0, 1.84), BLK, bev=0.015)
    for sx in (-1, 1):
        for sy in (-1, 1): box(0.05, 0.05, 0.3, (sx * 0.22, sy * 0.18, 1.98), BLK, bev=0.008, rot=(sy * 15, -sx * 15, 0))
    sphere(0.33, (0, 0, 2.3), PUR, 48, 20)
    torus(0.335, 0.022, (0, 0, 2.3), BLK, 'Z', 64, 10)
    torus(0.332, 0.008, (0, 0, 2.33), GLOW, 'Z', 64, 6)
    for ang in (0, 90): torus(0.335, 0.018, (0, 0, 2.3), BLK, 'F', 64, 8, rot=(0, 0, ang))
    for ang in (45, 135, 225, 315): hexbolt((math.cos(R(ang)) * 0.34, math.sin(R(ang)) * 0.34, 2.3), BRASS, 0.018, 'Z')
    cyl(0.06, 0.06, (0, 0, 2.64), BLK, 24, bev=0.008); cyl(0.03, 0.08, (0, 0, 2.7), CHROME, 16); cyl(0.05, 0.02, (0, 0, 2.75), GLOW, 24)
    for sx in (-1, 1):
        cyl(0.025, 0.12, (sx * 0.45, 0.25, 1.86), CHROME, 12); cyl(0.045, 0.04, (sx * 0.45, 0.25, 1.94), BLK, 16, bev=0.006)
        sphere(0.06, (sx * 0.44, -0.3, 1.8), GLOW, 16, 8, z0=0.0); torus(0.062, 0.008, (sx * 0.44, -0.3, 1.83), BLK, 'Z', 20, 6)

def packmule():
    """PACK MULE: quartermaster's locker. Weathered teal locker on a wooden ammo crate, rifle rack, canvas pack and bedroll."""
    TEA = pmat('paint_teal', (0.03, 0.14, 0.11), 0.6, 0.2, wear=0.75, bare=(0.4, 0.4, 0.42), grime=0.7)
    WOOD = pmat('wood', (0.3, 0.17, 0.08), 0.7, 0.0, grime=0.6, bump='wood', pattern=wood())
    CAN = pmat('canvas', (0.3, 0.26, 0.16), 0.9, 0.0, grime=0.6, bump='fabric', bstr=1.2)
    OD = pmat('olive', (0.1, 0.11, 0.05), 0.75, 0.0, grime=0.5, bump='fabric', bstr=1.0)
    # wooden ammo crate base, steel corners, rope handles
    box(1.2, 0.88, 0.42, (0, 0, 0.21), WOOD, bev=0.012)
    for x in (-0.59, 0.59):
        for y in (-0.43, 0.43): box(0.05, 0.05, 0.43, (x, y, 0.215), STEEL, bev=0.006)
    for z in (0.06, 0.36): box(1.212, 0.892, 0.04, (0, 0, z), STEEL, bev=0.006)
    for sx in (-1, 1): torus(0.07, 0.012, (sx * 0.6, 0, 0.27), CAN, 'Z', 24, 6, arc=0.5, rot=(0, 0, -90 * sx))
    # locker with door seams, louvres, hasp
    body = box(1.0, 0.72, 1.74, (0, 0, 1.29), TEA, bev=0.02, segs=2)
    box(0.006, 0.01, 0.62, (0, -0.362, 0.75), VOID)
    for sx in (-1, 1):
        for i in range(5): box(0.36, 0.03, 0.02, (sx * 0.24, -0.37, 0.48 + i * 0.032), TEA, bev=0.004, rot=(30, 0, 0))
        for z in (0.7, 1.9): box(0.04, 0.03, 0.12, (sx * 0.47, -0.37, z), STEEL, bev=0.006); cyl(0.012, 0.13, (sx * 0.47, -0.385, z), STEEL, 10)
    box(0.04, 0.03, 0.12, (0.05, -0.375, 1.0), STEEL, bev=0.006); torus(0.03, 0.008, (0.0, -0.39, 0.98), STEEL, 'X', 16, 6)
    box(0.06, 0.03, 0.07, (0.0, -0.40, 0.93), BRASS, bev=0.008)
    display(0, 1.34, 0.6, 0.56, -0.36, 0.1, body, 2, 3, STEEL, STEEL, vr=0.036, vh=0.19, style=1, cap=OD)
    tray(-0.18, 0.78, -0.37, 0.4, STEEL); coin_unit(0.3, 0.8, -0.36, STEEL)
    # chevron rank badge (the third slot) and the sign
    for k in range(3):
        prism([(-0.12, 0), (0, 0.07), (0.12, 0), (0.12, 0.035), (0, 0.105), (-0.12, 0.035)], 0.015, (0, -0.367, 1.7 + k * 0.045), GLOW)
    sign(0, 2.03, 0.8, -0.37, frame=STEEL)
    box(1.02, 0.74, 0.06, (0, 0, 2.18), STEEL, bev=0.01)
    # rifle rack down the right side: three long guns in brackets
    for k in range(3):
        y = -0.2 + k * 0.2; x = 0.535
        prism([(-0.03, 0.6), (0.03, 0.6), (0.035, 0.95), (0.02, 1.0), (0.02, 1.55), (0.012, 1.9), (-0.012, 1.9), (-0.02, 1.55), (-0.045, 1.2), (-0.03, 1.0), (-0.05, 0.95), (-0.04, 0.6)], 0.035, (x, y, 0), DARK, 'YZ', bev=0.004)
        prism([(-0.04, 0.6), (0.03, 0.6), (0.035, 0.95), (-0.05, 0.95)], 0.04, (x, y, 0), WOOD, 'YZ', bev=0.006)
        box(0.025, 0.03, 0.08, (x, y + 0.04, 1.12), DARK)
    for z in (0.65, 1.5): box(0.06, 0.66, 0.04, (0.515, 0, z), STEEL, bev=0.006)
    # canvas pack hung on the left side, with straps and buckles
    box(0.12, 0.5, 0.62, (-0.56, 0, 1.38), CAN, bev=0.05, segs=4)
    box(0.06, 0.34, 0.2, (-0.6, -0.02, 1.2), OD, bev=0.025, segs=3)
    for y in (-0.12, 0.12):
        box(0.13, 0.04, 0.66, (-0.562, y, 1.38), OD); box(0.018, 0.05, 0.04, (-0.628, y, 1.52), BRASS, bev=0.004)
    # backpack frame on top with a rolled bedroll
    for sx in (-1, 1): tube([(sx * 0.4, 0.3, 2.2), (sx * 0.42, 0.3, 2.5), (sx * 0.42, 0.1, 2.62), (sx * 0.42, -0.1, 2.62)], 0.018, STEEL)
    tube([(-0.42, 0.3, 2.5), (0.42, 0.3, 2.5)], 0.016, STEEL, smooth=False)
    cyl(0.16, 0.86, (0, 0.1, 2.38), OD, 32, 'X', bev=0.04, segs=3)
    for sx in (-0.28, 0.28): torus(0.165, 0.012, (sx, 0.1, 2.38), CAN, 'X', 32, 6); box(0.03, 0.03, 0.04, (sx, -0.07, 2.38), BRASS, bev=0.004)
    box(0.5, 0.3, 0.24, (0, 0.1, 2.66), CAN, bev=0.08, segs=4)
    # dog tags on a chain off the hasp
    box(0.035, 0.004, 0.055, (0.05, -0.395, 0.86), CHROME, bev=0.004); box(0.035, 0.004, 0.055, (0.07, -0.398, 0.84), CHROME, bev=0.004, rot=(0, 12, 0))

BUILD = {'ironhide': ironhide, 'quickhands': quickhands, 'hammerfall': hammerfall, 'secondwind': secondwind,
         'deadeye': deadeye, 'longstride': longstride, 'blastproof': blastproof, 'packmule': packmule}
def x_ironhide():
    for sx in (-1, 1):
        text('IH-01  BULWARK', (sx * 0.562, 0, 2.36), 0.055, STENCIL_W, 'X' if sx > 0 else '-X')
        warn((sx * 0.572, 0.0, 1.42), 0.16, 'X' if sx > 0 else '-X')
    cable([(0.42, 0.42, 2.3), (0.5, 0.45, 1.6), (0.52, 0.46, 0.5), (0.62, 0.62, 0.02)], 0.014, [(0.5, 0.45, 1.6), (0.515, 0.46, 0.9)])
    for z in (1.0, 1.4, 1.8): screw((-0.47, -0.381, z), STEEL, 0.007)
def x_quickhands():
    for p in ring_pts((0, -0.372, 1.2), 0.355, 12, 'F', R(15)): screw(tuple(p), CHROME, 0.007)
    for sx in (-1, 1): text('QH-6', (sx * 0.421, 0, 2.29), 0.07, CHROME, 'X' if sx > 0 else '-X')
    text('SPEED  LOADER', (0, -0.372, 0.47), 0.04, CHROME)
    cable([(-0.35, 0.37, 1.9), (-0.42, 0.42, 1.2), (-0.45, 0.45, 0.3), (-0.55, 0.6, 0.02)], 0.012, [(-0.42, 0.42, 1.2)])
def x_hammerfall():
    for sx in (-1, 1):
        text('HF-50', (sx * 0.43, -0.302, 1.25), 0.06, STENCIL)
        warn((sx * 0.43, -0.301, 1.55), 0.14)
        tube([(sx * 0.545, -0.36, 1.98), (sx * 0.45, -0.33, 2.15), (sx * 0.36, -0.24, 2.25)], 0.012, RUBBER)
    text('KEEP HANDS CLEAR', (0, -0.215, 0.82), 0.032, DECAL_Y)
def x_secondwind():
    for sx in (-1, 1): text('O2', (sx * 0.5, -0.051, 0.85), 0.07, STENCIL_W if sx > 0 else STENCIL)
    text('FIELD  RESUSCITATOR', (0, -0.367, 0.95), 0.05, STENCIL_W)
    for sx in (-1, 1): text('DEFIB', (sx * 0.5, -0.268, 1.47), 0.03, STENCIL_W)
    cable([(0.3, 0.37, 1.6), (0.38, 0.42, 0.9), (0.4, 0.45, 0.24)], 0.012, [(0.38, 0.42, 0.9)])
def x_deadeye():
    for sx in (-1, 1): text('SE-3  RANGEFINDER', (sx * 0.451, 0, 2.0), 0.045, BRASS, 'X' if sx > 0 else '-X')
    box(0.3, 0.006, 0.06, (0, -0.393, 0.66), BRASS, bev=0.002); text('CALIBRATED', (0, -0.397, 0.66), 0.028, STENCIL)
    for sx in (-1, 1): screw((sx * 0.135, -0.397, 0.66), BRASS, 0.005)
    cable([(-0.3, 0.37, 1.7), (-0.4, 0.42, 1.0), (-0.42, 0.45, 0.12)], 0.011, [(-0.4, 0.42, 1.0)])
def x_longstride():
    for sx in (-1, 1): text('LS-88', (sx * 0.502, 0.12, 1.72), 0.09, CHROME, 'X' if sx > 0 else '-X')
    for x in (-0.36, 0.36):
        for z in (0.32, 1.05): screw((x, -0.402, z), CHROME, 0.007)
    cable([(0.3, 0.4, 1.4), (0.35, 0.45, 0.6), (0.4, 0.5, 0.12)], 0.012, [(0.35, 0.45, 0.6)])
def x_blastproof():
    for sx in (-1, 1):
        warn((sx * 0.597, 0.0, 1.02), 0.16, 'X' if sx > 0 else '-X')
        text('PRESSURE', (sx * 0.597, 0.0, 0.84), 0.04, STENCIL_W, 'X' if sx > 0 else '-X')
    text('BP-9  CONTAINMENT', (0, -0.422, 1.53), 0.038, STENCIL_W)
    cable([(0.35, 0.43, 1.6), (0.45, 0.47, 0.9), (0.5, 0.5, 0.14)], 0.016, [(0.45, 0.47, 0.9)])
def x_packmule():
    text('SUPPLY  CRATE  07', (0, -0.442, 0.21), 0.07, STENCIL)
    for sx in (-1, 1): text('LB-3', (sx * 0.602, 0.25, 0.2), 0.07, STENCIL, 'X' if sx > 0 else '-X')
    for x in (-0.47, 0.47):
        for z in (1.0, 2.1): screw((x, -0.362, z), STEEL, 0.007)
BUILD[PID]()
globals()['x_' + PID]()
print('FONT', [f.name + ':' + f.filepath for f in bpy.data.fonts])

# =====================================================================================================================
# finish: apply modifiers, normals, join per role, atlas UVs, bake, export
# =====================================================================================================================
dg = bpy.context.evaluated_depsgraph_get()
for o in PARTS:
    if o.modifiers:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
for c in CUTTERS: bpy.data.objects.remove(c)
SHARP = R(40)
for o in PARTS:
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    for f in bm.faces: f.smooth = True
    for e in bm.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > SHARP) and len(e.link_faces) == 2
    bm.to_mesh(o.data); bm.free()

def role(o): return o.data.materials[0].get('role', 'surface')
groups = {}
for o in PARTS: groups.setdefault((o['anim'], role(o)), []).append(o)
for key in {o['anim'] for o in PARTS if o['anim']} - set(PIV):   # default pivot: bounds centre of the moving part
    vs = np.array([v.co[:] for o in PARTS if o['anim'] == key for v in o.data.vertices]); PIV[key] = tuple((vs.min(0) + vs.max(0)) / 2)
FINAL = []
for (anim, rl), objs in groups.items():
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = (anim + '__' + rl[0]) if anim else {'surface': 'body', 'glow': 'glow', 'pane': 'pane', 'sign': 'sign'}[rl]
    if rl in ('surface', 'glow'):
        m = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); m.keep_sharp = True; m.weight = 50; m.mode = 'FACE_AREA'
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='wn')
    if anim:   # node origin at the pivot so the game can spin / bob it in place (every half of one key shares it)
        p = Vector(PIV[anim]); o.data.transform(Matrix.Translation(-p)); o.location = p
    FINAL.append((o, rl))

bake_objs = [o for o, rl in FINAL if rl == 'surface']
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o, _ in FINAL)

# ---- atlas UVs over every baked part --------------------------------------------------------------------------------
for o in bake_objs:
    while o.data.uv_layers: o.data.uv_layers.remove(o.data.uv_layers[0])
    o.data.uv_layers.new(name='UVMap')
bpy.ops.object.select_all(action='DESELECT')
for o in bake_objs: o.select_set(True)
bpy.context.view_layer.objects.active = bake_objs[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=R(60), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
bpy.ops.object.mode_set(mode='OBJECT')

# ---- bake ------------------------------------------------------------------------------------------------------------
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = False
sc.render.bake.margin = 6; sc.render.bake.margin_type = 'EXTEND'
sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = 0.18
for o, rl in FINAL:
    if rl == 'pane': o.hide_render = True
img = bpy.data.images.new('bake', SIZE, SIZE, alpha=False, float_buffer=True)
mats = {s.material for o in bake_objs for s in o.material_slots if s.material}
saved = {}
for mt in mats:
    nt = mt.node_tree; tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
    for n in nt.nodes: n.select = False
    tn.select = True; nt.nodes.active = tn
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); saved[mt.name] = (out, out.inputs['Surface'].links[0].from_socket, [tn])
def grab():
    a = np.empty(SIZE * SIZE * 4, dtype=np.float32); img.pixels.foreach_get(a); return a.reshape(SIZE, SIZE, 4)[:, :, :3].copy()
def emit_from(which):
    for mt in mats:
        nt = mt.node_tree; out, _, extra = saved[mt.name]; col, rgh, mtl = SRC_SOCK[mt.name]
        em = nt.nodes.new('ShaderNodeEmission'); extra.append(em); em.inputs['Strength'].default_value = 1.0
        if which == 'col': (nt.links.new(col, em.inputs['Color']) if isinstance(col, bpy.types.NodeSocket) else em.inputs['Color'].__setattr__('default_value', (*col, 1)))
        else:
            cc = nt.nodes.new('ShaderNodeCombineColor'); extra.append(cc)
            for i, s in ((0, rgh), (1, mtl)):
                if isinstance(s, bpy.types.NodeSocket): nt.links.new(s, cc.inputs[i])
                else: cc.inputs[i].default_value = s
            nt.links.new(cc.outputs[0], em.inputs['Color'])
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
def restore():
    for mt in mats:
        nt = mt.node_tree; out, src, extra = saved[mt.name]; nt.links.new(src, out.inputs['Surface'])
        for n in extra[1:]: nt.nodes.remove(n)
        del extra[1:]
bpy.ops.object.select_all(action='DESELECT')
for o in bake_objs: o.select_set(True)
bpy.context.view_layer.objects.active = bake_objs[0]
emit_from('col'); bpy.ops.object.bake(type='EMIT', use_clear=True); albedo = grab(); restore()
emit_from('rm'); bpy.ops.object.bake(type='EMIT', use_clear=True); rm = grab(); restore()
sc.cycles.samples = max(32, SAMPLES * 2); bpy.ops.object.bake(type='AO', use_clear=True); ao = grab()[:, :, 0]
sc.cycles.samples = 4; sc.render.bake.normal_space = 'TANGENT'; bpy.ops.object.bake(type='NORMAL', use_clear=True); nrm = grab()

def lin2srgb(x): x = np.clip(x, 0, 1); return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)
def save(name, rgb, colorspace):
    im = bpy.data.images.new(name, SIZE, SIZE, alpha=False); im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.dstack([np.clip(rgb, 0, 1), np.ones((SIZE, SIZE, 1))]).astype(np.float32).ravel())
    path = os.path.join(SRC, f'{PID}_{name}.webp'); im.filepath_raw = path; im.file_format = 'WEBP'
    try: im.save(quality=90)
    except TypeError: im.save()
    return path
p_col = save('col', lin2srgb(albedo), 'sRGB')
p_orm = save('orm', np.dstack([0.2 + 0.8 * ao, np.clip(rm[:, :, 0], 0.04, 1), np.clip(rm[:, :, 1], 0, 1)]), 'Non-Color')
p_nrm = save('nrm', nrm, 'Non-Color')

# ---- one baked material on every surface part, then export ---------------------------------------------------------
fm = bpy.data.materials.new('kiosk_surface'); nt = fm.node_tree; b = nt.nodes['Principled BSDF']
for m_ in (fm, GLOW, SIGN): m_.use_backface_culling = True   # glTF doubleSided: false (closed meshes)
def tex(path, cs):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(path); t.image.colorspace_settings.name = cs; return t
tc = tex(p_col, 'sRGB'); to = tex(p_orm, 'Non-Color'); tnm = tex(p_nrm, 'Non-Color')
nt.links.new(tc.outputs['Color'], b.inputs['Base Color'])
sp = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(to.outputs['Color'], sp.inputs['Color'])
nt.links.new(sp.outputs['Green'], b.inputs['Roughness']); nt.links.new(sp.outputs['Blue'], b.inputs['Metallic'])
nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tnm.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
for o in bake_objs:
    o.data.materials.clear(); o.data.materials.append(fm)
    idx = np.zeros(len(o.data.polygons), dtype=np.int32); o.data.polygons.foreach_set('material_index', idx)
for o, rl in FINAL: o.hide_render = False
out_glb = os.path.join(OUT, f'perk_{PID}.glb')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', use_selection=False, export_apply=True, export_yup=True,
                          export_texcoords=True, export_normals=True, export_tangents=False, export_materials='EXPORT',
                          export_image_format='AUTO', export_animations=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, f'{PID}.blend'))
print('PERK_OK', PID, 'tris', tris, 'parts', len(PARTS), 'objects', [o.name for o, _ in FINAL], 'glb KB', os.path.getsize(out_glb) // 1024,
      'AO mean %.2f' % ao.mean())
