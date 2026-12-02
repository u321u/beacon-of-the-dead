"""kitlib: shared Blender toolkit for the game's baked hard-surface props (extracted from make_perk_machines.py).
Import it first thing (it resets the scene), build with its helpers (box / cyl / lathe / torus / prism / tube / text ...
all in Blender space: X width, -Y = game front, Z up), then call finish(tag, out_glb, src_dir, size, samples):
modifiers applied, normals cleaned, parts joined per role (surface / glow / pane / sign, plus anim_* keys), one UV
atlas, Cycles bake of colour + ORM + normal, one baked 'kiosk_surface' material, GLB export.
Materials whose role is 'glow' export as 'kiosk_glow' (the game swaps in its own glow material by that name).
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Euler, Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
PARTS, CUTTERS = [], []
PIV = {}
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



def finish(tag, out_glb, src_dir, SIZE=1024, SAMPLES=24):
    global PARTS
    os.makedirs(src_dir, exist_ok=True)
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
        path = os.path.join(src_dir, f'{tag}_{name}.webp'); im.filepath_raw = path; im.file_format = 'WEBP'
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
    pass
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(filepath=out_glb, export_format='GLB', use_selection=False, export_apply=True, export_yup=True,
                              export_texcoords=True, export_normals=True, export_tangents=False, export_materials='EXPORT',
                              export_image_format='AUTO', export_animations=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(src_dir, f'{tag}.blend'))
    print('KIT_OK', tag, 'tris', tris, 'parts', len(PARTS), 'objects', [o.name for o, _ in FINAL], 'glb KB', os.path.getsize(out_glb) // 1024,
          'AO mean %.2f' % ao.mean())
    return out_glb
