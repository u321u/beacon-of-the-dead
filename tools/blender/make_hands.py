"""First-person hands (Manny, 2026-12-07: "remake the hand holding the gun into Blender") -> public/models/weapons/arms.glb
A real hand (CC0 MakeHuman body) in a worn fingerless leather glove: stitched hems, knuckle pad, palm patch, wrist strap with
a buckle; bare fingertips with nails, bare forearm, rolled canvas sleeve. One hand is modelled and baked once (arm textures are
shared), then bent onto every gun by make_arms.py's grip solver (each finger curls until it meets the real gun).
    blender -b --factory-startup --python tools/blender/make_hands.py -- --stage look|pose|full --out dir [--ids a,b] [--tris n]
look: renders of the glove. pose: solve + preview renders, no bake. full: bake and export."""
import os, sys, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

# make_arms.py's solver, without its main block (it resets the scene, so it goes first)
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = open(os.path.join(HERE, 'make_arms.py'), encoding='utf-8').read().split('# ---------------------------------------------------------------- main')[0]
SRC = SRC.replace('range(0, 91, 10)', 'range(15, 76, 10)').replace('range(-20, 81, 10)', 'range(20, 81, 10)').replace('C.hits(w[:2], 0.0) or C.hits(w[2:], 0.0012)', 'C.hits(w[:2], 0.0018) or C.hits(w[2:], 0.003)')   # a thumb that stays on its own hand
AR = {'__file__': os.path.join(HERE, 'make_arms.py'), '__name__': 'arms'}; _argv, sys.argv = sys.argv, ['x']; exec(compile(SRC, 'make_arms.py', 'exec'), AR); sys.argv = _argv
import mhlib as H, make_hank_mh as K, charlib as C
from make_hank_mh import Mat, make_mesh, loop_uv, add_uv, F32, log
from make_scientist import mesh_from_bm, set_attr, noise, ss, pos

STAGE = K.arg('--stage', 'look'); OUT = K.OUT = os.path.abspath(K.arg('--out', '.')); TRIS = int(K.arg('--tris', 5200)); SIZE = int(K.arg('--size', 2048))
IDS = K.arg('--ids', 'pistol,revolver,smg,ar,dmr,lmg,sg,coach').split(','); V = Vector
GLOVE = 0.0015   # leather thickness
sm = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))

for g, kw in {'sg': dict(pitch=34, beta=20, r=0.03), 'coach': dict(pitch=34, beta=20, r=0.03)}.items(): AR['LG'][g].update(kw)

# ------------------------------------------------------------------ the hand, in the solver's frame
BONES = ['fore', 'hand'] + [f'f{i}{k}' for i in range(5) for k in range(3)]   # f0 thumb, f1 index .. f4 pinky
def load_hand():
    """right hand + forearm of a fit man: wrist at 0, +Y to the fingers, +Z the back of the hand, thumb on -X"""
    Vx, VT, F, FT, G = H.read_obj(os.path.join(H.D, 'base.obj'))
    M = H.morph(Vx, {'caucasian': 1.0}, {'young': 0.6, 'old': 0.4}, {'averagemuscle': 0.5, 'maxmuscle': 0.5}, {'averageweight': 1.0}); groups = {}
    for f, g in zip(F, G): groups.setdefault(g, []).append(f)
    P = H.to_blender(M); J = H.joints(P, groups); o = J['r-hand']; n = lambda v: v / np.linalg.norm(v)
    Y = n(J['r-finger-3-1'] - o); X = J['r-finger-5-1'] - J['r-finger-2-1']; X = n(X - Y * (X @ Y)); Z = np.cross(X, Y); R = np.stack([X, Y, Z]); k = 0.104 / np.linalg.norm(J['r-finger-3-1'] - o)
    Q = (P - o) @ R.T * k; J = {a[2:]: (np.asarray(p) - o) @ R.T * k for a, p in J.items() if a.startswith('r-')}; 
    for i in range(2, 6): a, b = J[f'finger-{i}-1'], J[f'finger-{i}-2']; J[f'finger-{i}-1'] = a - 0.017 * n(0.6 * n(b - a) + 0.4 * n(a))   # MakeHuman's first finger joint sits past the real knuckle
    J['finger-1-1'] = J['finger-1-1'] + np.array([0.002, -0.018, -0.008]); e = J['elbow']; ax = n(-e); L = np.linalg.norm(e)
    s = Q @ ax; near = (s > -0.64 * L) & (np.linalg.norm(Q - np.outer(s, ax), axis=1) < 0.13) & (s < 0.25)
    fs = [i for i, g in enumerate(G) if g == 'body' and near[F[i]].all()]
    comp = {}   # keep only the piece that holds the fingers
    def find(a):
        while comp.setdefault(a, a) != a: a = comp[a]
        return a
    for i in fs:
        r = find(F[i][0])
        for v in F[i][1:]: comp[find(v)] = r
    tip = min((v for i in fs for v in F[i]), key=lambda v: np.linalg.norm(Q[v] - J['finger-3-4'])); r = find(tip); fs = [i for i in fs if find(F[i][0]) == r]
    vi = np.unique(np.concatenate([F[i] for i in fs])); faces = [[int(np.searchsorted(vi, v)) for v in F[i]] for i in fs]
    uv = np.concatenate([VT[np.array(FT[i])] for i in fs]); return Q[vi], faces, uv, J

def segs(J): return {f'f{i}{k}': (J[f'finger-{i + 1}-{k + 1}'], J[f'finger-{i + 1}-{k + 2}']) for i in range(5) for k in range(3)}

def weigh(o, J):
    """bone-heat weights, kept as vertex groups (they survive subdivision and decimation)"""
    B = {'fore': (J['elbow'], J['hand']), 'hand': (J['hand'], J['finger-3-1']), **segs(J)}
    arm = bpy.data.armatures.new('hb'); ao = bpy.data.objects.new('hb', arm); bpy.context.scene.collection.objects.link(ao); bpy.ops.object.select_all(action='DESELECT')
    ao.select_set(True); bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode='EDIT')
    for n in BONES: b = arm.edit_bones.new(n); b.head = V(B[n][0]); b.tail = V(B[n][1])
    bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active = ao
    o.data.transform(Matrix.Scale(10, 4)); arm.transform(Matrix.Scale(10, 4)); bpy.ops.object.parent_set(type='ARMATURE_AUTO'); o.data.transform(Matrix.Scale(0.1, 4))
    o.parent = None; o.modifiers.clear(); bpy.data.objects.remove(ao); log('hand weights: %d unweighted' % sum(not v.groups for v in o.data.vertices))

def weights(o):
    W = np.zeros((len(o.data.vertices), len(BONES)), F32); gi = {g.index: BONES.index(g.name) for g in o.vertex_groups}
    for v in o.data.vertices:
        for e in v.groups: W[v.index, gi[e.group]] = e.weight
    s = W.sum(1); W[s < 1e-6, 0] = 1; return W / np.maximum(W.sum(1, keepdims=True), 1e-6)

def co(o): a = np.empty(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3).astype(float)
def nrm(o): a = np.empty(len(o.data.vertices) * 3, F32); o.data.vertices.foreach_get('normal', a); return a.reshape(-1, 3).astype(float)
def put(o, P): o.data.vertices.foreach_set('co', np.asarray(P, F32).ravel()); o.data.update()
def dense(base, name, lv):
    o = base.copy(); o.data = base.data.copy(); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('s', 'SUBSURF'); m.levels = m.render_levels = lv
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me; o.name = name
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); return o

CUT = {0: (1, 0.5), 1: (0, 0.78), 2: (0, 0.78), 3: (0, 0.78), 4: (0, 0.8)}   # where each finger's leather ends: (segment, share of it)
CUFF, STRAP = -0.05, -0.022
def leather(P, W, J):
    """signed cover in metres: how far inside the glove's edge each point lies (< 0: bare skin)"""
    S_ = segs(J); d = P[:, 1] - CUFF
    for i, (k, t) in CUT.items():
        a, b = S_[f'f{i}{k}']; ax = (b - a) / np.linalg.norm(b - a); e = np.linalg.norm(b - a) * t - (P - a) @ ax
        mine = W[:, 2 + i * 3 + k:5 + i * 3].sum(1) > 0.35; d = np.where(mine, np.minimum(d, e), d)
    return d
def pad(P, J):
    """raised knuckle pad on the back of the hand: 1 inside, 0 outside"""
    y = 0.082 - 5.0 * P[:, 0] ** 2; q = np.maximum(np.abs(P[:, 0]) - 0.031, 0) ** 2 + np.maximum(np.abs(P[:, 1] - y) - 0.007, 0) ** 2
    return sm(0.0055, 0.0045, np.sqrt(q)) * (P[:, 2] > 0.001)
def patch(P):
    """second layer of leather over the heel and the palm"""
    q = np.maximum(np.abs(P[:, 0] - 0.004) - 0.02, 0) ** 2 + np.maximum(np.abs(P[:, 1] - 0.045) - 0.024, 0) ** 2
    return sm(0.0075, 0.0065, np.sqrt(q)) * (P[:, 2] < -0.002)
def strap(P): return sm(0.0098, 0.0088, np.abs(P[:, 1] - STRAP))
def offset(P, W, J):
    d = leather(P, W, J); hem = sm(0.0042, 0.0028, d); g = sm(0.0, 0.0007, d)
    return g * (GLOVE + 0.0006 * hem + 0.0011 * pad(P, J) + 0.0006 * patch(P) + 0.0014 * strap(P)), g

# ------------------------------------------------------------------ materials
def skin():
    M = Mat('skin'); t = M.img(os.path.join(H.PACK, 'skins', 'middleage_caucasian_male', 'middleage_lightskinned_male_diffuse.png')); c = M.mix(0.6, t.outputs['Color'], (0.24, 0.125, 0.075))
    c = M.mix(M.math('MULTIPLY', ss(M, 0.35, 0.75, noise(M, 45.0, 8.0, 0.7)), 0.55), c, (0.1, 0.06, 0.04)); c = M.mix(M.math('MULTIPLY', ss(M, 0.52, 0.75, noise(M, 190.0, 6.0, 0.7)), 0.5), c, (0.06, 0.04, 0.03))
    vo = M.node('ShaderNodeTexVoronoi', i_Scale=900.0); vo.feature = 'DISTANCE_TO_EDGE'; M.link(M.node('ShaderNodeTexCoord').outputs['Object'], vo.inputs['Vector'])
    h = M.math('ADD', M.math('MULTIPLY', ss(M, 0.0, 0.12, vo.outputs['Distance']), 0.5), noise(M, 420.0, 4.0)); b = M.node('ShaderNodeBump', i_Strength=0.5, i_Distance=0.0004); M.link(h, b.inputs['Height'])
    return M.finish(c, M.math('ADD', 0.48, M.math('MULTIPLY', noise(M, 90.0, 4.0), 0.2)), 0.0, b.outputs[0])
def hide(name, base, dark):
    """worn leather: grain, creases, rubbed edges (attribute `rub`), ground-in dirt"""
    M = Mat(name); a = M.node('ShaderNodeAttribute', attribute_name='rub').outputs['Fac']; c = M.mix(ss(M, 0.35, 0.65, noise(M, 38.0, 6.0)), dark, base); c = M.mix(M.math('MULTIPLY', a, 0.6), c, tuple(min(1, x * 2.1) for x in base))
    vo = M.node('ShaderNodeTexVoronoi', i_Scale=620.0); vo.feature = 'DISTANCE_TO_EDGE'; M.link(M.node('ShaderNodeTexCoord').outputs['Object'], vo.inputs['Vector']); gr = ss(M, 0.0, 0.14, vo.outputs['Distance'])
    cr = ss(M, 0.0, 0.07, M.math('ADD', M.math('ABSOLUTE', M.math('SUBTRACT', noise(M, 130.0, 2.0, 0.5), 0.5)), M.math('MULTIPLY', ss(M, 0.6, 0.42, noise(M, 30.0, 3.0)), 0.07))); c = M.mix(M.math('MULTIPLY', M.math('SUBTRACT', 1.0, cr), 0.35), c, tuple(x * 0.35 for x in dark))
    c = M.mix(M.math('MULTIPLY', ss(M, 0.42, 0.7, noise(M, 50.0, 8.0, 0.7)), 0.6), c, (0.035, 0.025, 0.018)); h = M.math('ADD', M.math('MULTIPLY', gr, 0.35), cr)
    b = M.node('ShaderNodeBump', i_Strength=0.75, i_Distance=0.0006); M.link(h, b.inputs['Height']); return M.finish(c, M.math('ADD', 0.5, M.math('MULTIPLY', noise(M, 60.0, 4.0), 0.35)), 0.0, b.outputs[0])
def canvas():
    """olive work-jacket twill"""
    M = Mat('canvas'); u = M.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0]; s = M.node('ShaderNodeSeparateXYZ'); M.link(u, s.inputs[0]); X, Y = s.outputs[0], s.outputs[1]
    w = M.math('SINE', M.math('MULTIPLY', M.math('ADD', X, M.math('MULTIPLY', Y, 0.55)), 6283.0 / 1.5)); thr = M.math('SINE', M.math('MULTIPLY', Y, 6283.0 / 0.9)); h = M.math('ADD', M.math('MULTIPLY', w, 0.5), M.math('MULTIPLY', thr, 0.25))
    c = M.mix(ss(M, 0.35, 0.65, noise(M, 20.0, 6.0)), (0.062, 0.062, 0.038), (0.115, 0.112, 0.07)); c = M.mix(M.math('MULTIPLY', ss(M, -0.4, 0.75, h), 0.35), c, (0.2, 0.19, 0.13)); a = M.node('ShaderNodeAttribute', attribute_name='rub').outputs['Fac']
    c = M.mix(M.math('MULTIPLY', a, 0.5), c, (0.27, 0.25, 0.17)); c = M.mix(M.math('MULTIPLY', ss(M, 0.42, 0.72, noise(M, 26.0, 8.0, 0.7)), 0.7), c, (0.035, 0.028, 0.02))
    b = M.node('ShaderNodeBump', i_Strength=0.6, i_Distance=0.0005); M.link(h, b.inputs['Height']); return M.finish(c, 0.92, 0.0, b.outputs[0])
def plain(name, col, rough, metal=0.0):
    M = Mat(name); return M.finish(M.mix(M.math('MULTIPLY', ss(M, 0.45, 0.65, noise(M, 300.0, 4.0)), 0.6), col, tuple(x * 0.35 for x in col)), rough, metal)

# ------------------------------------------------------------------ stitches: little threads laid on the real surface
def stitches(name, lines, bvh, mat, gap=0.0034, length=0.0023, r=0.00034):
    bm = bmesh.new(); n = 0
    for pts, push in lines:   # pts: 3-D guide points, push(p) -> direction to drop onto the surface
        L = [0.0]
        for a, b in zip(pts, pts[1:]): L.append(L[-1] + (V(b) - V(a)).length)
        for s in np.arange(0.5 * gap, L[-1], gap):
            q = []
            for x in (s - length / 2, s + length / 2):
                i = int(np.clip(np.searchsorted(L, x) - 1, 0, len(L) - 2)); t = (x - L[i]) / max(1e-9, L[i + 1] - L[i]); p = V(pts[i]).lerp(V(pts[i + 1]), t); d = V(push(p)).normalized()
                h = bvh.ray_cast(p - d * 0.05, d, 0.1)
                if h[0] is None: break
                q.append((h[0], h[1]))
            if len(q) < 2 or (q[0][0] - q[1][0]).length > length * 2.2: continue
            a, b = (w[0] + w[1] * r * 0.45 for w in q); up = (q[0][1] + q[1][1]).normalized(); ax = (b - a).normalized(); m = Matrix((ax.cross(up), ax, up)).transposed().to_4x4(); m.translation = (a + b) / 2
            bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=1.0, matrix=m @ Matrix.Diagonal((r, (b - a).length / 2, r, 1))); n += 1
    log('%s: %d stitches' % (name, n)); return mesh_from_bm(name, bm, mat)

def ring(c, ax, r, n=72):
    ax = V(ax).normalized(); u = ax.orthogonal().normalized(); w = ax.cross(u); return [tuple(V(c) + u * r * math.cos(2 * math.pi * i / n) + w * r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]

def build_glove(base, J):
    """the high-detail hand: skin, glove, strap, buckle, stitching"""
    sk = dense(base, 'hi_skin', 3); sk.data.materials.clear(); sk.data.materials.append(skin().m)
    gl = dense(base, 'hi_glove', 4); P, N, W = co(gl), nrm(gl), weights(gl); off, g = offset(P, W, J); d = leather(P, W, J); pd = pad(P, J)
    # soft folds where the leather bunches: across the back of the hand, behind the knuckles, at the wrist
    f = np.sin(P[:, 1] * 620 + 2.4 * np.sin(P[:, 0] * 130 + 1.0) + 1.3 * np.sin(P[:, 2] * 210)) * np.sin(P[:, 0] * 95 + P[:, 1] * 60); off += g * 0.00038 * f * (1 - pd) * sm(0.002, 0.008, d)
    put(gl, P + N * off[:, None]); edge = lambda m: np.exp(-((m - 0.5) / 0.22) ** 2); set_attr(gl, 'rub', np.clip(sm(0.0035, 0.0, d) + 0.8 * edge(pd) + 0.4 * edge(patch(P)) + 0.5 * pd, 0, 1) * g)
    bm = bmesh.new(); bm.from_mesh(gl.data); bm.verts.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(d < 0.0002)[0]], context='VERTS'); bm.to_mesh(gl.data); bm.free()
    gl.data.materials.clear(); lea = hide('leather', (0.165, 0.082, 0.036), (0.085, 0.042, 0.02)); drk = hide('leather2', (0.07, 0.05, 0.036), (0.035, 0.025, 0.019)); gl.data.materials.append(lea.m); gl.data.materials.append(drk.m)
    c = np.empty(len(gl.data.polygons) * 3, F32); gl.data.polygons.foreach_get('center', c); c = c.reshape(-1, 3).astype(float); gl.data.polygons.foreach_set('material_index', ((pad(c, J) > 0.5) | (patch(c) > 0.5) | (strap(c) > 0.5)).astype(np.int32)); gl.data.update()
    dg = bpy.context.evaluated_depsgraph_get(); bvh = BVHTree.FromObject(gl, dg); S_ = segs(J); lines = []
    for i, (k, t) in CUT.items():
        a, b = (V(x) for x in S_[f'f{i}{k}']); ax = (b - a).normalized(); ce = a.lerp(b, t) - ax * 0.0031; lines.append((ring(ce, ax, 0.016), lambda p, ce=ce: ce - p))
    ce = V((0, CUFF + 0.0034, 0)); lines.append((ring(ce, (0, 1, 0), 0.05, 120), lambda p, ce=ce: ce - p))
    for y in (STRAP - 0.0072, STRAP + 0.0072): ce = V((0, y, 0)); lines.append((ring(ce, (0, 1, 0), 0.05, 120), lambda p, ce=ce: ce - p))
    dn, up = (lambda p: (0, 0, -1)), (lambda p: (0, 0, 1)); arc = lambda x, y: 0.082 - 5.0 * x * x + y
    xs = np.linspace(-0.032, 0.032, 40); lines += [([(x, arc(x, 0.0092), 0) for x in xs], dn), ([(x, arc(x, -0.0092), 0) for x in xs], dn)] + [([(s, arc(s, y), 0) for y in (-0.008, 0.008)], dn) for s in (-0.0332, 0.0332)]
    for x in (-0.019, 0.0005, 0.019): lines += [([(x * (0.62 + 0.38 * t) + s * 0.0011, 0.012 + 0.046 * t, 0) for t in np.linspace(0, 1, 12)], dn) for s in (-1, 1)]   # the three darts, double-stitched
    q = [(-0.02, 0.0165), (0.028, 0.0165), (0.0285, 0.0735), (-0.0205, 0.0735), (-0.0205, 0.0165)]; lines.append(([(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0) for a, b in zip(q, q[1:]) for t in np.linspace(0, 1, 20)], up))
    st = stitches('hi_stitch', lines, bvh, plain('thread', (0.42, 0.33, 0.2), 0.8).m)
    # a small steel buckle on the strap, on the back of the wrist
    h = bvh.ray_cast(V((0.006, STRAP, 0.06)), V((0, 0, -1))); bm = bmesh.new(); w, l, r = 0.0075, 0.0112, 0.0011; cs = [(-w, -l), (w, -l), (w, l), (-w, l)]
    for (x0, y0), (x1, y1) in list(zip(cs, cs[1:] + cs[:1])) + [((0, -l), (0, l))]:
        a, b = V((x0, y0, 0)), V((x1, y1, 0)); m = (b - a).to_track_quat('Z', 'X').to_matrix().to_4x4(); m.translation = (a + b) / 2; bmesh.ops.create_cone(bm, segments=14, radius1=r, radius2=r, depth=(b - a).length + r, cap_ends=True, matrix=m)
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r, matrix=Matrix.Translation(a))
    ny = (V((0, 1, 0)) - h[1] * h[1].y).normalized(); R = Matrix((ny.cross(h[1]), ny, h[1])).transposed().to_4x4(); R.translation = h[0] + h[1] * 0.0004; bm.transform(R); bk = mesh_from_bm('hi_buckle', bm, plain('steel', (0.42, 0.4, 0.36), 0.38, 1.0).m)
    return [sk, gl, st, bk]

def low_hand(base, J):
    """the game hand: one skin with the glove's thickness in it, the body's own UV islands, weights kept"""
    o = dense(base, 'hand', 2); P, N, W = co(o), nrm(o), weights(o); put(o, P + N * offset(P, W, J)[0][:, None]); n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = TRIS / n; m.use_collapse_triangulate = True; dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=0.006, rotate=True); bpy.ops.object.mode_set(mode='OBJECT')
    log('game hand: %d tris' % len(me.polygons)); return o

# ------------------------------------------------------------------ rolled sleeve (export frame: +Z to the elbow)
def sleeve_pt(a, z, fine):
    rolls = [(0.112, 0.0115), (0.133, 0.0105), (0.152, 0.009)]; r = 0.0395 + 0.055 * max(0.0, z - 0.1) * 0.75
    for c, w in rolls: r += 0.0085 * math.exp(-((z - c + 0.003 * math.sin(a * 2 + c * 90)) / w) ** 4)
    if z < 0.103: r -= (0.103 - z) * 0.9
    n = AR['noise'].noise; k = sm(0.155, 0.19, z); p = V((math.cos(a) * 1.3, math.sin(a) * 1.3, z * 16)); r += float(k) * (0.0055 * n(p) + 0.0035 * math.sin(z * 150 + 2.2 * math.sin(a + 0.6) + 3 * n(p * 0.7)) * (0.6 + 0.4 * math.sin(a * 2 + 1)))
    if fine: r += 0.0009 * n(V((math.cos(a) * 5, math.sin(a) * 5, z * 60))) + 0.0006 * math.sin(a * 23 + 9 * n(p)) * math.exp(-((z - 0.13) / 0.03) ** 2)
    return V((math.cos(a) * r, math.sin(a) * r * 0.86, z))
def sleeve(name, na, nz, fine):
    zs = [0.1 + 0.34 * (i / (nz - 1)) ** 1.35 for i in range(nz)]; bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap'); rows = [[bm.verts.new(sleeve_pt(2 * math.pi * i / na, z, fine)) for i in range(na)] for z in zs]
    sc = (lambda i, z: (i / na * 0.28, z)) if fine else (lambda i, z: (0.004 + 0.992 * i / na, 0.07 + 0.926 * ((z - 0.1) / 0.34) ** 0.75))   # fine: metres for the weave; game: fills the map, rolls get more of it
    def quad(vs, q):
        f = bm.faces.new(vs)
        for lp, t in zip(f.loops, q): lp[uvl].uv = t
    for (r0, z0), (r1, z1) in zip(zip(rows, zs), list(zip(rows, zs))[1:]):
        for i in range(na): j = (i + 1) % na; quad((r0[i], r0[j], r1[j], r1[i]), (sc(i, z0), sc(i + 1, z0), sc(i + 1, z1), sc(i, z1)))
    inn = [bm.verts.new((v.co.x * 0.72, v.co.y * 0.72, 0.112)) for v in rows[0]]   # the mouth of the sleeve turns inward
    for i in range(na): j = (i + 1) % na; quad((inn[i], inn[j], rows[0][j], rows[0][i]), ((i / na * 0.28, 0.085), ((i + 1) / na * 0.28, 0.085), sc(i + 1, 0.1), sc(i, 0.1)) if fine else ((0.004 + 0.992 * i / na, 0.006), (0.004 + 0.992 * (i + 1) / na, 0.006), sc(i + 1, 0.1), sc(i, 0.1)))
    end = bm.verts.new((0, 0, zs[-1] + 0.02)); t = sc(0, zs[-1])
    for i in range(na): quad((rows[-1][i], rows[-1][(i + 1) % na], end), (sc(i, zs[-1]), sc(i + 1, zs[-1]), sc(i + 0.5, zs[-1])))   # closed at the elbow: a swing can bring it past the lens
    o = mesh_from_bm(name, bm, None); f = o.data.polygons[na * 10]
    if f.normal.x * f.center.x + f.normal.y * f.center.y < 0: o.data.flip_normals()   # an open tube: make sure it faces out
    return o
def sleeves():
    hi = sleeve('hi_sleeve', 640, 640, True); P = co(hi); a = np.arctan2(P[:, 1] / 0.86, P[:, 0]); r = np.hypot(P[:, 0], P[:, 1] / 0.86); ave = 0.0395 + 0.04 * np.maximum(0, P[:, 2] - 0.1); set_attr(hi, 'rub', np.clip((r - ave - 0.0062) / 0.004, 0, 1) * (P[:, 2] < 0.17))
    hi.data.materials.append(canvas().m); bvh = BVHTree.FromObject(hi, bpy.context.evaluated_depsgraph_get()); cyl = lambda z: ring((0, 0, z), (0, 0, 1), 0.09, 200)
    L = [(cyl(z), lambda p: (-p.x, -p.y, 0)) for z in (0.1165, 0.1185)] + [([(math.cos(b) * 0.09, math.sin(b) * 0.09, z) for z in np.linspace(0.165, 0.43, 60)], lambda p: (-p.x, -p.y, 0)) for b in (1.95, 2.0)]
    return hi, stitches('hi_sleevest', L, bvh, plain('thread2', (0.3, 0.28, 0.18), 0.85).m, 0.0036, 0.0025, 0.00036), sleeve('sleeve_r', 40, 34, False)

# ------------------------------------------------------------------ bend the hand onto a gun
def fit_solver(P, W, J):
    """teach the solver this hand: joints, bone lengths, thickness with the glove on, palm surface"""
    S_ = segs(J); lab = W.argmax(1); t = BVHTree.FromPolygons([V(p) for p in P[0]], P[1]) if isinstance(P, tuple) else None; F_ = []
    def rad(b, glove):
        a, c = S_[b]; ax = (c - a) / np.linalg.norm(c - a); q = P[0][lab == BONES.index(b)] - a; s = q @ ax / np.linalg.norm(c - a); q = q[(s > 0.4) & (s < 0.75)]; q = q - np.outer(q @ ax, ax); return min(float(np.median(np.linalg.norm(q, axis=1))) * 0.85, (0.0086, 0.008, 0.0074)[int(b[2])] + 0.002 * (b[1] == '0'))   # mid-bone; flesh gives, and bend()'s lift takes the rest
    for i in range(1, 5):
        a, b = S_[f'f{i}0']; d = b - a; L = [np.linalg.norm(S_[f'f{i}{k}'][1] - S_[f'f{i}{k}'][0]) for k in range(3)]; L[2] *= 0.86; log(b'finger'.decode(), i, [round(x * 1000) for x in L]); F_.append((V(a), tuple(L), tuple(rad(f'f{i}{k}', k == 0) for k in range(3)), math.degrees(math.atan2(d[0], d[1])) * 0.6))
    L = [np.linalg.norm(S_[f'f0{k}'][1] - S_[f'f0{k}'][0]) for k in range(3)]; L[2] *= 0.86; r = [rad(f'f0{k}', True) for k in range(3)]; r[0] = min(r[0], 0.013)
    AR['FINGERS'][:] = F_; AR['THUMB'] = (V(S_['f00'][0]), tuple(L), tuple(r)); pts = []
    for p in AR['PALM_PTS'][:20]:
        h = t.ray_cast(V((p.x, p.y, -0.1)), V((0, 0, 1)))
        if h[0]: pts.append(V((p.x, p.y, max(h[0].z + 0.002, -0.0165 if p.x > -0.02 else -0.0135))))   # the fleshy pads give way round a grip
    AR['PALM_PTS'][:] = pts + [f[0] + V((0, 0.006, -f[2][0])) for f in F_]; log('solver hand: finger radii mm', [[round(x * 1000, 1) for x in f[2]] for f in F_], 'thumb', [round(x * 1000, 1) for x in r], 'palm z mm', [round(p.z * 1000) for p in pts][::4])

def basis(d, p):
    d = V(d).normalized(); p = V(p); p = (p - d * p.dot(d)).normalized(); return Matrix((d, p, d.cross(p))).transposed()
def bend(P, W, J, hand, Fobj, angs, spl, thumb):
    """skin the modelled hand to the solver's pose; result in the export frame (wrist at 0, forearm +Z, palm down), right-handed"""
    L = Fobj.inverted() @ hand.H
    if hand.left: L = AR['MX'] @ L @ AR['MX']   # the left hand is this right hand mirrored
    S_ = segs(J); X = [None] * len(BONES); e = V(J['elbow']); X[0] = (-e).rotation_difference(V((0, 1, 0))).to_matrix().to_4x4(); X[1] = L.copy()
    for i in range(5):
        fr = AR['thumb_segs'](V(thumb[0]), V(thumb[1]), thumb[2]) if i == 0 else AR['finger_segs'](*AR['FINGERS'][i - 1][:3], AR['FINGERS'][i - 1][3] + spl[i - 1], angs[i - 1]); at = V(S_[f'f{i}0'][0])
        for k in range(3):
            a, b = (V(x) for x in S_[f'f{i}{k}']); rp = V((0.6, 0, -1)) if i == 0 else V((0, 0, -1)); R = basis(fr[k][3], fr[k][4]) @ basis(b - a, rp).transposed(); m = R.to_4x4(); m.translation = at - R @ a; X[2 + i * 3 + k] = L @ m; at = at + R @ (b - a)
    M = np.array([np.array(x) for x in X]); h = np.c_[P, np.ones(len(P))]; lin = np.einsum('vb,bij,vj->vi', W, M, h)[:, :3]
    # half linear, half dual-quaternion blending: bent knuckles keep their volume without ballooning
    Q0 = [x.to_quaternion() for x in X]; ref = X[1].to_quaternion(); Q0 = [q if q.dot(ref) >= 0 else -q for q in Q0]; q0 = np.array([list(q) for q in Q0]); qd = []
    for q, x in zip(Q0, X): t = x.translation; w = type(q)((0, t.x, t.y, t.z)) @ q; qd.append([c * 0.5 for c in w])
    sg = np.sign(np.einsum('vi,bi->vb', q0[W.argmax(1)], q0)); Ws = W * np.where(sg == 0, 1, sg); r, d = Ws @ q0, Ws @ np.array(qd); n = np.linalg.norm(r, axis=1, keepdims=True); r /= n; d /= n
    rw, rv, dw, dv = r[:, :1], r[:, 1:], d[:, :1], d[:, 1:]; dq = P + 2 * np.cross(rv, np.cross(rv, P) + rw * P) + 2 * (rw * dv - dw * rv + np.cross(rv, dv)); out = 0.5 * (lin + dq); return np.stack([out[:, 0], out[:, 2], -out[:, 1]], 1)

def posed(low, P, W, J, mat):
    def build_hand(name, hand, Fobj, angs, spl, thumb):
        q = bend(P, W, J, hand, Fobj, angs, spl, thumb); me = low.data.copy(); me.name = name; o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        if hand.left: q = q * np.array([-1, 1, 1])
        C_ = AR.get('GUN')
        if C_ is not None:   # a fingertip pressed into the gun: lift the skin to just above its surface (up to 4 mm)
            X = Fobj @ AR['MEXP_INV']; Xi = X.inverted(); k = 0
            for i in np.nonzero(W[:, 0] < 0.5)[0]:
                w = X @ V(q[i]); loc, n, _, dist = C_.bvh.find_nearest(w)
                if loc is not None and dist < 0.006 and (w - loc).dot(n) < 0: q[i] = Xi @ (loc + n * 0.0002); k += 1
            log('%s: %d vertices lifted off the gun' % (name, k))
        put(o, q)
        if hand.left: me.flip_normals()
        me.materials.clear(); me.materials.append(mat); o.vertex_groups.clear(); return o
    return build_hand

def textures(maps, name, big):
    half = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, 3).mean((1, 3)).astype(F32); ao = 0.45 + 0.55 * np.clip(maps['ao'], 0, 1) ** 0.8; f = os.path.join(OUT, name)
    c = C.save_img(C.lin2srgb(maps['col'] * ao[:, :, None]), f + '_col.webp', 'sRGB', 90); n = C.save_img(maps['nrm'], f + '_nrm.webp', 'Non-Color', 92); r = C.save_img(half(np.dstack([np.ones_like(ao), np.clip(maps['rm'][:, :, 0], 0.05, 1), np.clip(maps['rm'][:, :, 1], 0, 1)])), f + '_orm.webp', 'Non-Color')
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
    def tex(p, cs): t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = cs; return t
    nt.links.new(tex(c, 'sRGB').outputs['Color'], b.inputs['Base Color']); s = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(tex(r, 'Non-Color').outputs['Color'], s.inputs[0]); nt.links.new(s.outputs['Green'], b.inputs['Roughness']); nt.links.new(s.outputs['Blue'], b.inputs['Metallic'])
    q = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex(n, 'Non-Color').outputs['Color'], q.inputs['Color']); nt.links.new(q.outputs[0], b.inputs['Normal']); m.use_backface_culling = True; return m

def main():
    P0, faces, uv, J = load_hand(); log('hand: %d verts, %d faces' % (len(P0), len(faces)), {k: [round(float(x) * 1000) for x in J[k]] for k in ('elbow', 'finger-1-1', 'finger-2-1', 'finger-5-1', 'finger-3-4')})
    base = make_mesh('base', P0, faces); add_uv(base, 'UVMap', uv); weigh(base, J); hi = build_glove(base, J) if STAGE != 'pose' else []; low = low_hand(base, J); base.hide_render = True; hs, hst, ls = sleeves() if STAGE != 'pose' else (None, None, sleeve('sleeve_r', 40, 34, False))
    if STAGE == 'look':
        low.hide_render = ls.hide_render = True; X = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
        for o in (hs, hst): o.matrix_world = X
        C.VIEWS.update(top=((-0.1, -0.06, 0.62), (0, 0.04, 0), 60, (900, 900)), palm=((0.06, 0.1, -0.6), (0, 0.04, 0), 60, (900, 900)), close=((-0.12, 0.2, 0.2), (0, 0.06, 0), 60, (900, 900)), slv=((-0.28, -0.1, 0.34), (0, -0.12, 0), 55, (900, 900)))
        K.render(os.path.join(OUT, 'hands_look'), ['top', 'palm', 'close', 'slv']); return
    if STAGE == 'full':
        C.BAKE_CAGE, C.BAKE_RAY = 0.0022, 0.006
        for o in (hs, hst): o.hide_render = True
        mh = textures(K.bake_all(low, hi, SIZE, 16), 'arm_hand', True)
        for o in hi: o.hide_render = True
        C.BAKE_CAGE, C.BAKE_RAY = 0.004, 0.012; ms = textures(K.bake_all(ls, [hs, hst], SIZE // 2, 16), 'arm_sleeve', False)
    else: mh = AR['material']('glovePreview', (0.6, 0.45, 0.33)); ms = AR['material']('sleevePreview', (0.35, 0.36, 0.25))
    for o in [x for x in hi + [hs, hst, base] if x]: bpy.data.objects.remove(o)
    P, W = co(low), weights(low); fit_solver((P, [list(p.vertices) for p in low.data.polygons]), W, J); low.hide_render = True
    for m in (low, ls):
        for a in ('visible_diffuse', 'visible_glossy', 'visible_shadow', 'visible_transmission', 'visible_volume_scatter'): setattr(m, a, True)
    ls.data.materials.clear(); ls.data.materials.append(ms); sl = ls.copy(); sl.data = ls.data.copy(); sl.name = 'sleeve_l'; bpy.context.scene.collection.objects.link(sl); sl.data.transform(Matrix.Diagonal((-1, 1, 1, 1))); sl.data.flip_normals()
    AR['build_hand'] = posed(low, P, W, J, mh); poses, keep = {}, []; cam = AR['setup_render']() if K.arg('--preview') else None
    for id in IDS:
        gobjs, gm = AR['import_gun'](id); AR['GUN'] = AR['Contact'](gm); ro, lo, Mr, Ml = AR['solve'](id, gm)
        for o, M in ((ro, Mr), (lo, Ml)): q = M.to_quaternion(); t = M.translation; poses.setdefault(id, {})['r' if o is ro else 'l'] = [round(x, 5) for x in (t.x, t.y, t.z, q.x, q.y, q.z, q.w)]
        if cam:
            AR['PREVIEW'] = OUT; ro.matrix_world = ls.matrix_world = Mr; lo.matrix_world = sl.matrix_world = Ml; AR['preview'](id, gobjs + [ls, sl, ro, lo], cam)
            for o in (ro, lo, ls, sl): o.matrix_world = Matrix.Identity(4)
        for o in gobjs: bpy.data.objects.remove(o, do_unlink=True)
        keep += [ro, lo]; ro.hide_render = lo.hide_render = True
    AR['GUN'] = None; keep.append(AR['free_pose'](True)); ls['poses'] = json.dumps(poses)
    if STAGE != 'full': return
    bpy.ops.object.select_all(action='DESELECT')
    for o in keep + [ls, sl]: o.hide_render = False; o.select_set(True)
    f = os.path.join(K.ROOT, 'public', 'models', 'weapons', 'arms.glb'); bpy.ops.export_scene.gltf(filepath=f, export_format='GLB', use_selection=True, export_yup=False, export_extras=True, export_apply=False, export_animations=False, export_skins=False, export_image_format='AUTO')
    log('EXPORTED %d KB, %d hands' % (os.path.getsize(f) // 1024, len(keep)))

main()
